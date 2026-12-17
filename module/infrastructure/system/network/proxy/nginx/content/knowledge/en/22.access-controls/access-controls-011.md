# Blocking Hidden Files, Config Backups, and Non-Public Directories

## 1. Why Block Sensitive Files and Directories?

A web root typically contains HTML, CSS, JavaScript, images, and resources authorized for public access. During development or deployment, that same directory can accidentally accumulate:

- Hidden files such as `.env`, `.git/config`, `.htpasswd`, or `.DS_Store`.
- Copies left by editors or deployment tools such as `config.php.bak`, `settings.yml.old`, `index.html~`, `.index.html.swp`.
- Configuration files, logs, database dumps, private keys, and credential files.
- Internal directories such as `backup/`, `private/`, `secrets/`, `logs/`, or source-control directories.
- Source code or include files the server is not configured to execute properly.

If Nginx serves these files directly, visitors can download them over HTTP simply by knowing or guessing the URL. A `.env` file can contain database passwords, API tokens, or secret keys; `.git` can expose commit history and source code; configuration backups can contain old credentials.

Nginx can block requests by URI using `location` rules and `return`/`deny`. However, the strongest defense begins with filesystem layout: place only public assets inside the document root, keep secrets and deployment artifacts outside the web root, and use Nginx as an additional defense layer.

```mermaid
flowchart TD
    Q["HTTP request to a path"]
    L["Nginx selects location by URI"]
    H{"Does URI contain hidden file,<br/>backup, or private directory?"}
    B["Block request<br/>403 or 404"]
    P["Check public file<br/>root / alias / try_files"]
    F{"Does file exist and<br/>is it permitted to serve?"}
    R["Return public resource"]
    N["Return 404"]
    Q --> L --> H
    H -->|Yes| B
    H -->|No| P --> F
    F -->|Yes| R
    F -->|No| N
```

This lesson belongs to the **Access Controls** chapter of the **NETWORK_PROXY_NGINX** module. The module practices Nginx as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS; extending to caching, WebSocket, gRPC, access control, rate limiting, logging, and troubleshooting errors in front of backends.

**Learning objectives:**

- Identify hidden files, config backups, temporary files, logs, dumps, and internal directories at risk of exposure.
- Write `location` rules to block sensitive URI groups.
- Understand location selection order and why blocking rules must precede regex rules serving static assets.
- Handle scoped exceptions for ACME challenges under `.well-known/acme-challenge/`.
- Prevent `root`, `alias`, symlinks, or PHP configs from exposing unintended files.
- Verify using `curl`, `nginx -T`, access logs, and a test URI suite.

## 2. Types of Files and Directories to Protect

No single extension list fits every application. Build an inventory based on the website's technology stack and build/deploy workflow.

| Group | Example URI/Filename | Risk if Public |
| --- | --- | --- |
| Environment/config | `.env`, `.env.production`, `config.php.bak` | Leaks passwords, tokens, connection strings |
| Source control | `.git/`, `.svn/`, `.hg/` | Leaks source code, commit history, internal metadata |
| Editor backup | `index.html~`, `config.swp`, `settings.old` | Leaks pre/post-edit contents |
| Backup archive | `site.zip`, `database.sql.gz`, `backup.tar` | Leaks entire codebase or data |
| Config and logs | `nginx.conf`, `app.ini`, `debug.log` | Leaks system layout, paths, errors, or secrets |
| Database dump | `dump.sql`, `users.sqlite`, `snapshot.db` | Leaks user data and operational data |
| Private key | `server.key`, `id_rsa`, `bundle.p12` | May allow service impersonation or decryption if key remains valid |
| Auth files | `.htpasswd`, `authorized_keys` | Leaks auth metadata or access configs |
| Internal folders | `backup/`, `private/`, `secrets/`, `logs/` | Leaks internal docs, files, and logs |

### Not Every File with a Config Extension Is Sensitive

A website might intentionally publish UI configuration JSON or documentation YAML. Therefore, extension-blocking rules must align with actual content. Files holding secrets, database dumps, private keys, and config backups belong outside the web root; Nginx rules act only as a safety net if someone accidentally drops them into a public directory.

Similarly, a directory named `private` or `logs` might be a legitimate route in an application. Add directory names to the blocklist only after confirming they never need public exposure.

## 3. How Nginx Selects Locations and Its Impact on Blocking Rules

Nginx does not apply all `location` blocks simultaneously. For a given URI, Nginx locates the matching block through these main steps:

1. Check exact matches `location = /path`; if matched, use immediately.
2. Find the longest prefix location.
3. If the longest prefix carries `^~`, Nginx skips regex locations.
4. Without `^~`, Nginx evaluates regex locations in declaration order and picks the first match.
5. If no regex matches, use the selected prefix location.

This rule matters because websites often include regexes serving static files:

```nginx
location ~* \.(?:css|js|png|jpg|svg|woff2)$ {
    expires 30d;
}
```

If a hidden-file blocking rule is placed after this regex, a URI like `/assets/.debug.js` matches the static-asset regex first and gets served. Hence blocking regexes must precede general asset-serving regexes.

### Caution with the `^~` Prefix

Example:

```nginx
location ^~ /assets/ {
    expires 30d;
}
```

The `^~` prefix tells Nginx to skip regex locations. Consequently, regex rules blocking `.env` or backup files will not be evaluated for URIs under `/assets/`.

If using `^~`, ensure that prefix contains only controlled content or incorporate equivalent blocking rules into the location design. Never place secrets, source backups, or untrusted uploads inside an assets directory exempted from regex matching.

### Exact Locations Also Require Review

An exact location like `location = /.env { ... }` takes precedence over regexes. Never inadvertently define an exact/prefix location for a sensitive URI that serves files inside it. Run `nginx -T` to inspect the full included configuration.

## 4. Blocking Dotfiles and Hidden Directories

A common rule to block URIs containing any path segment starting with a dot:

```nginx
location ~ /\.(?!well-known/acme-challenge/) {
    deny all;
}
```

Regex explanation:

- `~` instructs Nginx to match the URI using a case-sensitive regular expression.
- `/\.` locates a dot starting a path segment after a slash.
- `(?!well-known/acme-challenge/)` is a negative lookahead: excludes the specified ACME challenge prefix from the block rule.
- `deny all;` rejects all client addresses when the URI matches, typically returning HTTP 403.

This rule blocks examples like:

- `/.env` and `/.env.production`.
- `/.git/config`, `/.svn/entries`, and `/.hg/store/`.
- `/assets/.secret.js`.
- `/images/private/.source.psd`.
- `/folder/.htpasswd`.

It also blocks hidden segments nested deep inside the path, not only dotfiles at the URI root.

### ACME Challenge Exception

Some certificate issuance workflows use HTTP-01 challenges under `/.well-known/acme-challenge/<token>`. Blocking every URI starting with a dot can break domain validation.

The expression above excludes only the `/.well-known/acme-challenge/` prefix. You can configure a location serving challenge tokens from a dedicated directory:

```nginx
location /.well-known/acme-challenge/ {
    root /var/www/acme;
    default_type text/plain;
    try_files $uri =404;
}
```

With `root /var/www/acme`, the challenge URI maps to `/var/www/acme/.well-known/acme-challenge/`. Store only ACME-client-generated challenge tokens in this directory tree; never use it to host website files, uploads, or backups.

Do not use the `^~` prefix on this exception if you want other protective regexes to still be evaluated. The dotfile rule above already excludes the exact challenge prefix; regexes blocking backups/private keys can still follow and apply to that path.

If HTTP-01 challenges are unused, remove the `well-known` exception and block all dotfiles.

## 5. Blocking Config Backups and Temporary Files

Editors and deployment operations often leave behind files with suffixes like `~`, `.bak`, `.old`, `.orig`, `.save`, `.swp`, or `.tmp`. These files can hold old secrets or source code.

Example blocking common backup extensions:

```nginx
location ~* \.(?:bak|backup|old|orig|save|swp|swo|tmp|temp|sql|dump|sqlite|db|conf|ini|log|zip|7z|rar|tar|tgz)(?:\.(?:gz|bz2|xz))?(?:$|~)$ {
    deny all;
}
```

This rule blocks files ending with the listed extensions, including forms like `nginx.conf~` or `database.sql.bak`. `~*` performs case-insensitive matching.

Some editors create backup files ending solely with a tilde without a separate extension, such as `index.html~`. Add a rule:

```nginx
location ~* (?:~|\.sw[opx])$ {
    deny all;
}
```

Editor suffixes can be merged into one regex if desired. Splitting into two locations makes blocked file groups easier for readers to spot. If merged, ensure the new regex still precedes static-asset-serving regexes.

### Blocking Private Key and Credential Files

Private key or keystore files do not belong inside the document root. Add an extension-based blocking layer:

```nginx
location ~* \.(?:pem|key|p12|pfx|jks|keystore)$ {
    deny all;
}
```

Some sensitive files lack distinctive extensions or have specific filenames. Block them explicitly:

```nginx
location ~* (?:^|/)(?:wp-config\.php|config\.php|database\.ya?ml|secrets?\.(?:json|ya?ml)|authorized_keys|id_(?:rsa|ed25519))$ {
    deny all;
}
```

This list illustrates systems with those filenames. Add or remove entries to fit your framework and application naming; avoid accidentally blocking valid public files.

## 6. Blocking Internal Directories and Directory Listings

Even after blocking dotfiles and backup suffixes, some internal directories do not begin with a dot—for example `backup/`, `private/`, `secrets/`, `logs/`, or `tmp/`.

Block these segments anywhere in the URI:

```nginx
location ~* /(?:backup|backups|private|secrets|logs|tmp)(?:/|$) {
    deny all;
}
```

This rule blocks both `/backup/file.zip` and `/uploads/private/document.pdf`. The trailing slash or end-of-string assertion avoids falsely blocking words containing the directory name, such as `/backup-tools/`.

If the website has a valid public directory matching one of these names, replace the list with exact paths or reorganize the document root. Never add broad directory names to production without auditing application URIs.

Nginx disables directory listing by default. You can state it explicitly:

```nginx
autoindex off;
```

`autoindex off` stops Nginx from generating directory listings when no index file is found. It does not prevent users from downloading a file if they know its direct URL. Thus, turning directory listing off does not replace ACLs or sensitive-file blocking rules.

## 7. Combined Configuration for a Static Web Server

The following example places blocking rules at the top of the server block, before static-asset regexes. Sensitive URIs return 403; nonexistent URIs return 404.

```nginx
server {
    listen 8080;
    server_name static.example.test;
    root /srv/www/public;

    autoindex off;

    # 1. Block all hidden segments except ACME HTTP-01 challenge.
    location ~ /\.(?!well-known/acme-challenge/) {
        deny all;
    }

    # 2. Block internal directories.
    location ~* /(?:backup|backups|private|secrets|logs|tmp)(?:/|$) {
        deny all;
    }

    # 3. Block config, dump, and backup files by extension.
location ~* \.(?:bak|backup|old|orig|save|swp|swo|tmp|temp|sql|dump|sqlite|db|conf|ini|log|zip|7z|rar|tar|tgz)(?:\.(?:gz|bz2|xz))?(?:$|~)$ {
        deny all;
    }

    # 4. Block editor backup suffixes without extensions.
    location ~* (?:~|\.sw[opx])$ {
        deny all;
    }

    # 5. Block private keys and keystores.
    location ~* \.(?:pem|key|p12|pfx|jks|keystore)$ {
        deny all;
    }

    # 6. Block known sensitive config filenames.
    location ~* (?:^|/)(?:wp-config\.php|config\.php|database\.ya?ml|secrets?\.(?:json|ya?ml)|authorized_keys|id_(?:rsa|ed25519))$ {
        deny all;
    }

    # 7. Serve ACME challenge from a dedicated directory.
    location /.well-known/acme-challenge/ {
        root /var/www/acme;
        default_type text/plain;
        try_files $uri =404;
    }

    # 8. Static-asset regexes must come after blocking regexes.
    location ~* \.(?:css|js|png|jpg|jpeg|svg|webp|woff2)$ {
        expires 30d;
        try_files $uri =404;
    }

    location / {
        try_files $uri $uri/ =404;
    }
}
```

Regex locations are evaluated in declaration order; blocking rules sit ahead of static-asset regexes. The prefix location for ACME challenges omits `^~` so other blocking regexes remain active. The dotfile regex itself skips the exact challenge prefix.

In real configurations, integrate existing application locations into the server block and verify no other regex/exact/prefix location precedes or uses `^~` to bypass protective rules. If PHP, FastCGI, uploads, or aliases are present, audit those paths separately.

### Choosing 403 or 404?

`deny all` typically returns 403 Forbidden. To conceal whether a file exists, you can use `return 404;` inside blocking locations:

```nginx
location ~ /\.(?!well-known/acme-challenge/) {
    return 404;
}
```

Both block access. Choose one approach consistently with logging and site policy; 404 does not replace removing secrets from the document root.

## 8. root, alias, and Document Root

Nginx maps URIs to the filesystem via `root` or `alias`. The two directives construct paths differently:

- `root` appends the URI onto the root path.
- `alias` replaces the location-matched URI prefix with the alias path.

Example:

```nginx
server {
    root /srv/www/public;

    location /downloads/ {
        alias /srv/files/public-downloads/;
    }
}
```

A request for `/downloads/report.pdf` maps to `/srv/files/public-downloads/report.pdf`. That file may reside outside `/srv/www/public` yet still be served by Nginx through the alias.

Therefore, checking the document root alone is insufficient. Audit every location with `alias`, distinct `root` directives, `try_files`, and internal redirects to determine which physical files are externally reachable.

### Never Map a Private Directory to a Public URI

Avoid configurations like:

```nginx
location /files/ {
    alias /srv/app/private/;
}
```

when the physical directory holds private data. Naming the URI `/files/` or disabling directory listing does not make its contents private.

Prefer storing sensitive files outside paths Nginx can serve. When an application needs to serve authorized files, use an internal redirect mechanism such as `X-Accel-Redirect` pointing to an `internal` location after the backend checks permissions before emitting the header.

## 9. Upload Files, Symlinks, and Dynamic Source Code

### Upload Directory

User-uploaded files are untrusted data. Never allow arbitrary uploads into directories housing application source code or configurations.

Key principles:

- Store uploaded files outside the document root if direct public serving is unneeded.
- When public serving is required, use a dedicated directory and allowlist permitted file types/extensions.
- Never let clients dictate filesystem paths or filenames directly.
- Validate file types and contents in the application; extensions do not prove MIME type or safety.
- Block dotfiles, backups, and private keys inside upload areas just like other locations.

If using `alias` to serve uploads, inspect URI mapping and regex locations that could be skipped by `^~` prefixes.

### Symlinks

A symlink inside the document root can point to files outside the public directory. Depending on policy, consider the directive:

```nginx
server {
    disable_symlinks on;
}
```

`disable_symlinks on` instructs Nginx to inspect path components when opening files and reject paths traversing symlinks per platform support. It can add filesystem-check overhead; evaluate on your OS and directory layout before enabling broadly.

Filesystem configuration still requires proper owner/group permissions and preventing deployment processes from dropping arbitrary symlinks into the document root. Never treat this directive as a substitute for separating secrets from the web root.

### PHP or Script Source

If Nginx forwards PHP to FastCGI, audit PHP location configs and restrict valid script paths. Misconfigured FastCGI or unintended fallbacks can cause source code to be served as static files.

For example, if a site does not run PHP and has no reason to expose PHP files:

```nginx
location ~* \.(?:php|phtml|phar)$ {
    return 404;
}
```

If the application runs PHP, do not apply that rule server-wide. Ensure the PHP handler executes only valid scripts, uses proper `try_files`/`SCRIPT_FILENAME`, and blocks config/backup files before the PHP handler regex.

## 10. Testing Sensitive URIs

After configuring, test both existing files and nonexistent paths. For instance, create a test file set in staging:

```text
/srv/www/public/index.html
/srv/www/public/.env
/srv/www/public/.git/config
/srv/www/public/config.php.bak
/srv/www/public/index.html~
/srv/www/public/database.sql
/srv/www/public/server.key
/srv/www/public/backup/archive.zip
/srv/www/public/private/report.pdf
/srv/www/public/assets/app.js
/srv/www/public/.well-known/acme-challenge/test-token
```

Expected:

| URI | Result | Reason |
| --- | --- | --- |
| `/` or `/index.html` | 200 if file exists | Public asset |
| `/.env` | 403 | Dotfile |
| `/.git/config` | 403 | Hidden directory |
| `/config.php.bak` | 403 | Backup extension |
| `/index.html~` | 403 | Editor backup suffix |
| `/database.sql` | 403 | Database dump |
| `/server.key` | 403 | Private key |
| `/backup/archive.zip` | 403 | Internal directory |
| `/private/report.pdf` | 403 | Internal directory |
| `/assets/app.js` | 200 if exists | Valid static asset |
| `/.well-known/acme-challenge/test-token` | 200 if token exists | ACME challenge exception |

If using `return 404` instead of `deny all`, blocked URIs return 404 rather than 403. Never test solely with nonexistent URLs; create real dummy files in staging to prove Nginx refuses to serve them.

### Testing Status and Headers with curl

```bash
curl -i http://127.0.0.1:8080/
curl -i http://127.0.0.1:8080/.env
curl -i http://127.0.0.1:8080/.git/config
curl -i http://127.0.0.1:8080/config.php.bak
curl -i http://127.0.0.1:8080/index.html~
curl -i http://127.0.0.1:8080/database.sql
curl -i http://127.0.0.1:8080/server.key
curl -i http://127.0.0.1:8080/backup/archive.zip
curl -i http://127.0.0.1:8080/assets/app.js
curl -i http://127.0.0.1:8080/.well-known/acme-challenge/test-token
```

Use `-I` when inspecting headers only, yet `-i` helps verify no file body is returned. In labs, use dummy content, never real secrets.

## 11. Common Troubleshooting

| Symptom | Possible Cause | Inspection and Resolution |
| --- | --- | --- |
| `/.env` still returns 200 | Blocking regex placed after static-asset regex or skipped by `^~` | Check regex order and prefix locations; place blocking rules before serving regexes |
| `/.git/config` returns 200 | Rule checks only leading dotfile or misses nested segments | Use regex matching `/.` in any segment |
| `config.php.bak` still downloadable | Backup suffix unblocked or regex covers `.bak` yet misses `.conf~` | Check extensions and editor suffixes; add matching rules |
| `index.html~` still public | No rule for trailing `~` | Add `~$` suffix regex |
| Files in `/backup/` still accessible | Only dotfiles blocked, plain directory names missed | Add verified internal segment list |
| ACME HTTP-01 challenge returns 403 | Dotfile rule blocks `.well-known` too | Add exact `/.well-known/acme-challenge/` exception and token location |
| Files in ACME path still blocked | Another backup/private-key regex matches or wrong `root`/`try_files` | Check each regex and physical file |
| Files under `/assets/` not blocked | Prefix `^~ /assets/` skips protective regexes | Remove `^~` if unneeded or add protections inside prefix design |
| Directory listing still visible | `autoindex on` in another context or separate location | Check `nginx -T`; place `autoindex off` in right context |
| Files outside web root still downloadable | Another location uses `alias` or different `root` mapping there | Audit all `root`/`alias` and internal redirects |
| PHP source downloaded | Missing/wrong PHP handler or different regex location selected | Check FastCGI config, regex order, and block scripts if PHP unused |
| Symlinks expose files outside root | Document root contains symlinks to sensitive directories | Remove symlinks, separate secrets from web root, consider `disable_symlinks` |
| Rules block valid public files | Extension regex or directory name list too broad | Narrow allowlist/denylist per app content; run regression tests |
| `nginx -t` reports duplicate location or context error | Snippet included multiple times or directive in wrong context | Check `nginx -T`, includes, and directive placement |

### Isolation Sequence

1. Confirm the request enters the right virtual host and server block.
2. Run `nginx -T` to inspect location order after includes.
3. Determine which exact/prefix/regex location is actually selected; watch for `^~`.
4. Check normalized URI, `root`/`alias`, and corresponding physical file.
5. Test with real dummy files in staging; inspect status, body, and access logs.
6. Run `nginx -t`, reload, and repeat all tests.
7. Remove test files, backups, and secrets from the document root; never rely solely on blocking rules.

## 12. Self-Check Exercises and Suggested Answers

**Exercise 1.** Why is `autoindex off` insufficient to protect a `.env` file?

*Hint:* It only disables automatic directory listings. Knowing the direct URL without a blocking rule still lets clients download the file.

**Exercise 2.** What does `location ~ /\.(?!well-known/acme-challenge/) { deny all; }` block?

*Hint:* Blocks URIs containing any path segment starting with a dot, except the specified ACME HTTP-01 challenge prefix.

**Exercise 3.** Why must the dotfile blocking rule precede regexes serving `.js`/`.css`?

*Hint:* Nginx picks the first matching regex location. A static-asset regex placed first can match a URI containing a dotfile before the protective rule runs.

**Exercise 4.** How does prefix `location ^~ /assets/` affect regexes blocking hidden files?

*Hint:* `^~` tells Nginx to skip regex locations for that prefix; dotfile rules may never be evaluated.

**Exercise 5.** Does a regex blocking only `.bak` block `index.html~`?

*Hint:* No. A separate rule for trailing `~` or merging it into the backup regex is needed.

**Exercise 6.** Why block `backup/` directories even when dotfiles are already blocked?

*Hint:* `backup` does not begin with a dot, so it does not match dotfile regexes.

**Exercise 7.** When is the `.well-known/acme-challenge/` exception needed?

*Hint:* When using ACME HTTP-01 to prove domain control via tokens served over HTTP.

**Exercise 8.** Can `alias` expose files outside the document root?

*Hint:* Yes. `alias` maps a URI to a separate filesystem path, so every `alias` and its access rights must be audited.

**Exercise 9.** Why must private keys stay outside the web root even with a regex blocking `.key`?

*Hint:* Rules can be altered, bypassed by another location, or miss an extension; separating secrets from the public filesystem eliminates the root risk.

**Exercise 10.** What problem does `disable_symlinks on` address?

*Hint:* Instructs Nginx to refuse opening paths through symlinks per platform support; filesystem management and deployment permissions are still required.

**Exercise 11.** What can happen if a PHP handler fails to run?

*Hint:* Nginx can return PHP source as static files if location/fallback configs are wrong. Check FastCGI and restrict valid scripts.

**Exercise 12.** Why test with real dummy files in staging?

*Hint:* A nonexistent URL returning 404 does not prove blocking rules protect sensitive files. You must verify real files remain blocked.

## 13. Deployment Checklist and Conclusion

- [ ] Place only public assets inside the document root; keep secrets, backups, and database dumps outside.
- [ ] Block all dotfiles/hidden directories, opening only an ACME challenge exception if genuinely required.
- [ ] Block editor backup suffixes such as `~`, `.swp`, `.swo`, `.bak`, `.old`, `.orig`, `.save`.
- [ ] Block config files, logs, database dumps, private keys, and keystores per application needs.
- [ ] Block internal directories like `backup`/`private`/`secrets`/`logs`/`tmp` after verifying valid URIs.
- [ ] Place protective regexes before static-asset regexes; audit exact locations and `^~` prefixes.
- [ ] Keep ACME challenges in a dedicated token-only directory, never as a general public folder.
- [ ] Audit `root`, `alias`, upload directories, PHP/FastCGI, and symlinks.
- [ ] Keep `autoindex off`, yet never treat it as a barrier against direct file downloads.
- [ ] Run `nginx -T` to audit included configs and `nginx -t` before reloading.
- [ ] Test with real dummy files in staging and verify status/body with curl.
- [ ] Delete secrets/backups from the document root and re-verify after every deployment.

**Conclusion:** Nginx can block URIs to hidden files, config backups, private keys, and internal directories using properly ordered regex locations. Dotfile rules must coordinate with ACME challenge exceptions when needed; blocking regexes must precede static-asset regexes and must not be bypassed by `^~` prefixes. `autoindex off` disables only directory listings, whereas `root`, `alias`, PHP handlers, and symlinks can all open alternative paths to the filesystem. Keep secrets and backups outside the document root, use Nginx as a supplemental defense layer, and verify with real dummy files before deploying.

### Official References

- [NGINX — ngx_http_core_module: location](https://nginx.org/en/docs/http/ngx_http_core_module.html#location): rules for selecting exact, prefix, and regex locations.
- [NGINX — ngx_http_core_module: root](https://nginx.org/en/docs/http/ngx_http_core_module.html#root): mapping URIs to the filesystem.
- [NGINX — ngx_http_core_module: alias](https://nginx.org/en/docs/http/ngx_http_core_module.html#alias): mapping URIs via alias paths.
- [NGINX — ngx_http_autoindex_module](https://nginx.org/en/docs/http/ngx_http_autoindex_module.html): automatic directory listings.
- [NGINX — ngx_http_core_module: disable_symlinks](https://nginx.org/en/docs/http/ngx_http_core_module.html#disable_symlinks): controlling file opening across symlinks.
- [Let's Encrypt — Challenge Types](https://letsencrypt.org/docs/challenge-types/): ACME HTTP-01 and challenge paths.
- [OWASP — Web Security Testing Guide: Review Webserver Metafiles for Information Leakage](https://owasp.org/www-project-web-security-testing-guide/): auditing metadata files and leaked information.
- [OWASP — File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html): safely storing and serving uploaded files.
