# pH7Builder I18N - Internationalization Pack

pH7Builder Internationalization package. To add new languages to your social dating website using **pH7Builder** (formerly known as pH7CMS).

### Available Languages
*(not 100% completed)*

* **Brazilian Portuguese** (Português)
* **German** (Deutsch)
* **Dutch** (Nederlands)
* **French** (Français)
* **Canadian French** (Français canadien)
* **Italian** (Italiano)
* **Spanish** (Español)
* **Indonesian** (bahasa Indonesia)
* **Hebrew** (עִברִית)
* **Lao** (ພາສາລາວ)


**Feel free to contribute by translating the files and adding new languages. Fork the repo, add your changes, commit them and create a pull request.**


If you want to translate new languages, start with `global.pot` Gettext file. You can use software such as [Poedit](http://poedit.net/) to make the translation much easier.

Run `msgfmt --check -o global.mo global.po` from the locale's `LC_MESSAGES/` directory and commit both files. Keep placeholders such as `%site_name%`, `%0%` and `%n%` intact, and preserve the source plural entries. Ask a fluent speaker to review new translations before submitting them.


## How to Install Those Languages?

1. Copy only the directory for the language you want, such as `_protected/app/langs/lo_LA/`, to the matching `app/langs/` directory in your protected pH7Builder installation. Transfer the `.mo` file in binary mode if you use FTP.
2. If the pack includes distinct translated routes that you want to use, copy that language's XML file, such as `fr.xml`, into `app/configs/routes/`. Otherwise pH7Builder uses the default routes. Leave the core English language and route files in place.

The legacy `pH7CMSLangs.sql` script changes database tables and adds records for several languages. Installing a locale directory does not require running that script.


## Troubleshooting

If it doesn't work even if Gettext is installed on your server, it means the locale (language) you want to install is not available on your server/web hosting. You will have to install it or contact your host to install the locale (language) you want to use for your site.

For Debian-based OS (such as Ubuntu and Linux Mint), please have a look here -> [how to install a new locale](https://github.com/pH7Software/pH7CMS-Test-Gettext-Lang#how-to-install-the-missing-locale-language-on-my-server).


## Official Website

**[PHP Dating Script](http://ph7builder.com)**


## The Author

[Pierre-Henry Soria](https://ph7.me) 👋


## Contact

You can send email for any suggestion or question at: *hello {AT} ph7builder {D0T} com*


## License

License: [General Public License 3](https://www.gnu.org/licenses/gpl-3.0.html) or newer;
