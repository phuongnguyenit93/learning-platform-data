# Distinguishing root and alias When Mapping URIs to Files

## 1. The Problem: A URL Is Not a Path on Disk

In the **Static Content** chapter of the **NETWORK_PROXY_NGINX** module, learners practice configuring Nginx as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS. The module extends into caching, WebSocket, gRPC, access control, rate limiting, logging, and troubleshooting errors in front of the backend. When serving static content, Nginx must translate the URI requested by a client into a file path on the filesystem.

For example, a client requests:

```http
GET /assets/css/site.css HTTP/1.1
Host: www.example.test
```

Nginx needs to know which file corresponds to that URI, such as:

```text
/srv/www/site/assets/css/site.css
```

Two directives commonly used for this mapping are `root` and `alias`. Both specify a filesystem location, but their path concatenation rules differ:

- `root` appends the URI to the declared root directory.
- `alias` replaces the URI segment matching the `location` prefix with the declared path.

Misunderstanding these two rules easily leads to 404s, pointing to the wrong directory, unintended file exposure, or another regex `location` taking precedence over the request.

After this lesson, you will be able to:

1. Explain how Nginx translates a URI into a file path.
2. Distinguish `root`'s URI-appending rule from `alias`'s prefix-replacement rule.
3. Compute the exact filesystem path for a specific request.
4. Choose the right directive for the document root, assets, media, and directories outside the web root.
5. Write safe prefix and regex `location` blocks and understand location selection order.
6. Handle trailing `/` characters, `try_files`, `index`, and internal redirects.
7. Use Nginx variables and logs to diagnose actual resolved paths.
8. Control access permissions, symlinks, directory listings, and file-mapping errors.

> **Scope:** Addresses, hostnames, and directories in these examples are illustrative data for a lab environment; replace them with the paths and hostnames of the system you manage.

## 2. URI-to-Filesystem Mapping Model

### 2.1. URI and File Path Are Two Different Concepts

A URI is the path portion of an HTTP request, such as `/images/logo.png`. A filesystem path is the file location seen by the operating system, such as `/srv/media/logo.png`.

A URI does not inherently contain server directory information. Nginx determines how to map it based on:

- The `server` selected by address, port, and hostname.
- The `location` matching the URI after normalization.
- The effective `root` or `alias` in that context.
- Internal operations such as rewrites, `try_files`, `index`, or internal redirects.
- File read permissions and operating system filesystem rules.

```mermaid
flowchart TD
    A["HTTP request: /assets/css/site.css"] --> B["Select virtual server"]
    B --> C["Normalize URI and select location"]
    C --> D{"Mapping directive"}
    D -->|"root"| E["root directory + URI"]
    D -->|"alias"| F["Replace location prefix with alias path"]
    E --> G["Filesystem path"]
    F --> G
    G --> H{"File exists and Nginx is permitted to read?"}
    H -->|Yes| I["Return static content"]
    H -->|No| J["404 or filesystem error"]
```

### 2.2. The root Rule

Syntax:

```nginx
root path;
```

`root` can be placed in the `http`, `server`, or `location` context. Nginx appends the URI to the `root` value to form the file path. Example:

```nginx
server {
    listen 8080;
    server_name www.example.test;

    root /srv/www/site;

    location / {
        try_files $uri $uri/ =404;
    }
}
```

For the request:

```text
/assets/css/site.css
```

Nginx looks for the file:

```text
/srv/www/site/assets/css/site.css
```

Easy-to-remember formula:

```text
filesystem path = root path + request URI
```

In the case above:

```text
/srv/www/site + /assets/css/site.css
= /srv/www/site/assets/css/site.css
```

`root` preserves the entire URI when appending to the directory. Therefore, the `assets` directory still appears in the file path.

### 2.3. The alias Rule

Syntax:

```nginx
alias path;
```

`alias` is used inside the `location` context. For a prefix location, Nginx replaces the part of the URI matching the location prefix with the alias path, then appends the remaining URI portion.

Example:

```nginx
location /assets/ {
    alias /srv/cdn-files/;
}
```

Request:

```text
/assets/css/site.css
```

The location-matched part is:

```text
/assets/
```

The remaining part is:

```text
css/site.css
```

Nginx replaces the `/assets/` prefix with `/srv/cdn-files/`, so the file to read is:

```text
/srv/cdn-files/css/site.css
```

Formula:

```text
filesystem path = alias path + remaining URI after location prefix
```

### 2.4. Direct Comparison for the Same URI

Assume the request is always `/assets/css/site.css`:

| Configuration | Filesystem Path |
| --- | --- |
| `root /srv/www/site;` | `/srv/www/site/assets/css/site.css` |
| `alias /srv/cdn-files/;` in `location /assets/` | `/srv/cdn-files/css/site.css` |

Diagram:

```text
URI: /assets/css/site.css

root /srv/www/site
     + /assets/css/site.css
     = /srv/www/site/assets/css/site.css

location /assets/ + alias /srv/cdn-files/
     /assets/  -> /srv/cdn-files/
     css/site.css is appended
     = /srv/cdn-files/css/site.css
```

This is the core difference. Do not choose a directive out of an intuition that `root` is the "main directory" and `alias` is a "secondary directory"; calculate the concrete target path.

## 3. When Should You Use root vs. alias?

### 3.1. Use root for the Website Document Root

If the directory structure on disk mirrors the website's URIs directly, `root` is usually simple and easy to maintain:

```text
/srv/www/site/
├── index.html
├── about/
│   └── index.html
├── assets/
│   ├── css/
│   │   └── site.css
│   └── js/
│       └── app.js
└── images/
    └── logo.png
```

Configuration:

```nginx
server {
    listen 8080;
    server_name www.example.test;

    root /srv/www/site;
    index index.html;

    location / {
        try_files $uri $uri/ =404;
    }
}
```

Mapping:

| URI | File |
| --- | --- |
| `/` | `/srv/www/site/index.html` |
| `/about/` | `/srv/www/site/about/index.html` |
| `/assets/css/site.css` | `/srv/www/site/assets/css/site.css` |
| `/images/logo.png` | `/srv/www/site/images/logo.png` |

For a document root, the URI and directory tree share the same structure, so `root` avoids writing multiple `alias` rules.

### 3.2. Use alias When URLs and Physical Directories Differ

An application may expose the URI `/media/` publicly while storing files at `/mnt/storage/user-media/`, outside the document root:

```text
/srv/www/site/
└── index.html

/mnt/storage/user-media/
├── avatar/
│   └── user-42.png
└── documents/
    └── brochure.pdf
```

Configuration:

```nginx
server {
    listen 8080;
    server_name www.example.test;

    root /srv/www/site;

    location /media/ {
        alias /mnt/storage/user-media/;
    }
}
```

Mapping:

| URI | File |
| --- | --- |
| `/media/avatar/user-42.png` | `/mnt/storage/user-media/avatar/user-42.png` |
| `/media/documents/brochure.pdf` | `/mnt/storage/user-media/documents/brochure.pdf` |

Here `alias` is appropriate because the URL prefix `/media/` is replaced by the physical directory `/mnt/storage/user-media/`.

### 3.3. Use root for a Prefix That Retains the Directory Name

If you want `/media/` to map to a `media` subdirectory inside a web root, use `root`:

```nginx
server {
    root /srv/www/site;

    location /media/ {
        # Inherits root from server.
    }
}
```

The request `/media/avatar/user-42.png` will look up:

```text
/srv/www/site/media/avatar/user-42.png
```

Using `alias /srv/www/site/media/;` in the same location also yields:

```text
/srv/www/site/media/avatar/user-42.png
```

The two configurations happen to produce the same result in this example, but the calculation differs. If you rename the URI prefix to `/uploads/`, `root` still appends `uploads`; `alias` still replaces the prefix with the specified directory.

### 3.4. Decision Table

| Scenario | Typically Appropriate Choice | Reason |
| --- | --- | --- |
| Entire website resides under one document root | `root` | URIs mirror the directory structure |
| URI prefix needs to point to a differently named physical directory | `alias` | Replaces URL prefix with storage path |
| Subdirectory has the same name as the URI | `root` is usually simpler | No prefix replacement needed |
| Regex location with capture groups in the path | `alias` with captures | Can construct the path from matched parts |
| SPA needing fallback to `index.html` in document root | `root` + `try_files` | Common, easy-to-understand pattern |
| Private files outside the document root | `alias` combined with `internal` or authorization mechanism | Does not expose directory directly |

## 4. Trailing Slashes in Paths

The trailing `/` on `location` and `alias` is critical when mapping directories.

### 4.1. Matching Pairs of Slashes

Clear configuration:

```nginx
location /images/ {
    alias /srv/data/images/;
}
```

Request:

```text
/images/photo.jpg
```

Result:

```text
/srv/data/images/photo.jpg
```

The `/images/` prefix is replaced with `/srv/data/images/`; the remaining part is `photo.jpg`.

### 4.2. Missing Slash in the alias Path

Error-prone example:

```nginx
location /images/ {
    alias /srv/data/images;
}
```

When appending the remaining URI portion, the path can be concatenated into:

```text
/srv/data/imagesphoto.jpg
```

Therefore, when mapping a directory with a prefix location, put a trailing `/` on both the location and the alias path:

```nginx
location /images/ {
    alias /srv/data/images/;
}
```

Do not apply this rule mechanically to an alias pointing to a specific file or a regex alias; recalculate the replaced prefix and the appended capture groups.

### 4.3. Handling URIs Without a Trailing Slash

With:

```nginx
location /images/ {
    alias /srv/data/images/;
}
```

the request `/images/photo.jpg` matches as expected. The request `/images` without a trailing slash is not the same URI as `/images/`. If you want a canonical URL with a trailing slash, handle it explicitly:

```nginx
location = /images {
    return 301 /images/;
}

location /images/ {
    alias /srv/data/images/;
}
```

Nginx's automatic trailing-slash redirect rule applies in certain prefix locations ending with a slash when using proxy/FastCGI/gRPC directives; do not rely on that behavior in place of explicit URL rules for a static alias directory.

### 4.4. Avoiding Overly Broad Prefixes

The configuration:

```nginx
location /images {
    alias /srv/data/images/;
}
```

has a prefix that can also match URIs like `/images-old/file.txt`, depending on location selection and competing locations. For URL directories, prefer a prefix with a slash:

```nginx
location /images/ {
    alias /srv/data/images/;
}
```

and declare an exact location for `/images` if a redirect or separate response is needed.

## 5. Location Selection Order Directly Affects root and alias

### 5.1. How Does Nginx Select a Location?

A request can match multiple locations. General rules:

1. Exact locations `location = /path` have the highest priority.
2. Nginx finds the longest matching prefix location.
3. If the longest prefix has `^~`, Nginx skips evaluating subsequent regex locations.
4. If `^~` is absent, Nginx evaluates regex locations in declaration order; the first match is selected.
5. If no regex matches, the longest prefix location is used.

Consequently, a request for `/images/logo.png` can enter a regex location handling `.png` instead of the `/images/` alias prefix if the regex matches and the prefix lacks `^~`.

### 5.2. A Regex Location Can Override a Prefix alias

Example:

```nginx
server {
    root /srv/www/site;

    location /images/ {
        alias /srv/cdn/images/;
    }

    location ~* \.(png|jpg|jpeg)$ {
        root /srv/fallback;
    }
}
```

The request `/images/logo.png` may be handled by the regex location. In that case, the path will be based on `root /srv/fallback` instead of `alias /srv/cdn/images/`.

If you want the entire `/images/` prefix to be handled by that location before regexes, use `^~`:

```nginx
location ^~ /images/ {
    alias /srv/cdn/images/;
}
```

`^~` stops regex location evaluation once this prefix is chosen. Use it only when you truly want that prefix to own every URI beneath it.

### 5.3. Regex Locations and Capture Groups with alias

When a URI has a structure requiring part of it to be extracted to build the path, a regex location can use captures:

```nginx
location ~ ^/avatars/(?<user_id>[0-9]+)/(?<file_name>[^/]+\.(?:png|jpg|jpeg))$ {
    alias /srv/avatar-store/$user_id/$file_name;
}
```

Request:

```text
/avatars/42/profile.png
```

captures:

- `user_id = 42`
- `file_name = profile.png`

Resulting path:

```text
/srv/avatar-store/42/profile.png
```

When using a regex location with `alias`, you must reference capture groups in the alias value. Do not write a static alias assuming Nginx will automatically strip the regex-matched URI portion as it does with a prefix location.

The regex should disallow `/` inside individual components if the design only permits one directory level. Also restrict characters and ID formats according to the application's specification rather than accepting arbitrary strings.

## 6. Combining root/alias with try_files and index

### 6.1. try_files with root

`try_files` checks sequentially whether files or directories exist under the active `root`/`alias`. Typical website example:

```nginx
server {
    root /srv/www/site;
    index index.html;

    location / {
        try_files $uri $uri/ =404;
    }
}
```

- `$uri`: checks for a file matching the URI.
- `$uri/`: checks for a directory matching the URI.
- `=404`: if no candidate exists, returns 404.

For an SPA, the fallback can be an internal URI:

```nginx
location / {
    try_files $uri $uri/ /index.html;
}
```

If `/settings/profile` has no physical file, Nginx internally redirects to `/index.html`. This is a fallback URI, not an absolute filesystem path.

Separate APIs from the SPA fallback so API errors do not return HTML:

```nginx
location ^~ /api/ {
    proxy_pass http://app_backend;
}

location / {
    try_files $uri $uri/ /index.html;
}
```

### 6.2. try_files Inside an alias Location

Example of an image directory outside the document root:

```nginx
location /images/ {
    alias /srv/cdn/images/;
    try_files $uri =404;
}
```

Candidate paths are evaluated against the current location's `alias` mapping. Do not manually prepend the `/images/` prefix onto the alias path again. When testing, check an existing file, a missing file, and multi-level nested URIs to confirm actual filesystem behavior.

In complex configurations involving regexes, rewrites, or variables, `try_files` can become hard to read. If the goal is solely serving static files, keep mapping rules simple and use `=404` when no fallback is needed.

### 6.3. index and Internal Redirects

Example:

```nginx
server {
    root /srv/www/site;
    index index.html;

    location / {
        try_files $uri $uri/ =404;
    }
}
```

When a client requests `/docs/`, Nginx looks up the directory `/srv/www/site/docs/`. If an index file is found, the index module can perform an internal redirect to the index URI, e.g., `/docs/index.html`; the request is then processed again against the matching location.

This matters when multiple locations have different `root` or `alias` values. Do not calculate the path solely for the initial URI; also check the URI after the internal redirect.

### 6.4. autoindex Is Not index

`index` specifies the index filename to search for inside a directory, such as `index.html`. `autoindex on` generates a directory listing when no index file is found. By default, `autoindex` is usually off.

Do not enable directory listing on directories holding user data or deployment files unless intentionally required. If you only want to serve explicitly named files, set:

```nginx
location /downloads/ {
    alias /srv/downloads/;
    autoindex off;
}
```

## 7. Variables That Help Inspect Resolved Paths

Nginx provides several useful variables:

| Variable | Meaning |
| --- | --- |
| `$uri` | Current normalized URI, which may change via rewrite/internal redirect |
| `$request_uri` | Original URI sent by the client, including query string |
| `$document_root` | `root` or `alias` value applicable to the current request |
| `$request_filename` | Filesystem path corresponding to the current request under `root`/`alias` |
| `$realpath_root` | `root` path with symbolic links resolved |

During debugging, `$request_filename` is especially helpful because it shows which file Nginx is computing.

Log example:

```nginx
log_format static_path
    '$remote_addr "$request" '
    'uri="$uri" request_uri="$request_uri" '
    'document_root="$document_root" '
    'request_filename="$request_filename" '
    'status=$status';

server {
    listen 8080;
    server_name static.example.test;

    root /srv/www/site;
    access_log /var/log/nginx/static-path.log static_path;

    location /images/ {
        alias /srv/cdn/images/;
    }
}
```

When `/images/logo.png` arrives, the log lets you compare the URI and the file path Nginx calculated. If `$request_filename` is right but the status is 404, verify that the file truly exists and check permissions. If the path is wrong, check the selected location, active `root`/`alias`, and trailing slashes.

Do not log overly detailed path information on every production request if log volume is high or paths expose internal layout. Use path debug logging during troubleshooting and protect log file read permissions.

## 8. Access Permissions and Filesystem Safety

### 8.1. root and alias Do Not Restrict Read Permissions by Themselves

`root` and `alias` only define how URIs map. They do not grant user authorization and do not replace access control. The Nginx worker must have traverse permission on parent directories and read permission on the target file.

If a file exists but Nginx lacks read permission, `Permission denied` appears in the error log rather than a typical 404. Inspect owner, group, mode, ACLs, SELinux/AppArmor, and the worker user's permissions.

### 8.2. Do Not Map Sensitive Directories to Public URLs

Avoid setting an alias to directories containing:

- Configuration files and secrets.
- Private keys, tokens, credentials.
- Database backups or dumps.
- Source code and environment files.
- Temporary files or unvalidated uploads.
- Private user data without authorization checks.

Unsafe example:

```nginx
location / {
    alias /srv/application/;
}
```

If `/srv/application/` contains both source code and runtime configuration, request URIs can expose non-public files. Create a dedicated `public` directory containing only distributable assets.

### 8.3. Symlinks and Subdirectories

A path beneath the web root can still point elsewhere via a symbolic link. URI normalization prevents certain `..` traversal forms, but it does not turn `root`/`alias` into an absolute filesystem sandbox.

Consider `disable_symlinks` based on your deployment model:

```nginx
location /public-files/ {
    alias /srv/public-files/;
    disable_symlinks on;
}
```

This directive has performance implications, and symlink handling depends on filesystem/permissions. Enable it only after reviewing application requirements and Nginx documentation; do not treat it as a replacement for least-privilege filesystem permissions.

### 8.4. User-Controlled Filenames

If users upload files and filenames are used to build URLs, do not concatenate arbitrary user input into alias variables or filesystem paths. Instead:

- Generate safe server-side storage names, such as UUIDs.
- Normalize and validate IDs/paths against an allowlist.
- Reject `/`, `..`, or unexpected separators in name components.
- Store metadata and ownership in the application.
- Check authorization before issuing URLs or performing internal redirects.
- Never trust the `Host` header, query string, or arbitrary headers as file paths.

### 8.5. Serving Private Files via an internal Location

You can use `internal` so only Nginx internal requests can enter a location, for example via `X-Accel-Redirect` emitted by an authenticated backend:

```nginx
location /_protected_files/ {
    internal;
    alias /srv/private-files/;
}
```

The backend verifies the user and access rights first, then returns an internal redirect header to the appropriate internal URI. Clients cannot call the `internal` location directly. Restrict which backends may emit that header and never let users choose internal URIs.

This is an integration pattern; adding `internal` alone does not create a complete authorization system. Access rights must still be verified in the application before issuing the file.

## 9. Caching and Headers for Static Content

Once files are mapped correctly, configure caching for assets. Example:

```nginx
location ^~ /assets/ {
    alias /srv/cdn-assets/;

    expires 7d;
    add_header X-Content-Type-Options nosniff always;
}
```

`expires 7d` produces cache expiration headers for clients. For files with immutable hashes/versions in their filenames, longer caching can be used:

```nginx
location ^~ /assets/ {
    alias /srv/cdn-assets/;

    add_header Cache-Control "public, max-age=31536000, immutable" always;
}
```

Use `immutable` only when the URL changes whenever content changes, such as `app.a1b2c3.js`. If the URL is always `/assets/app.js` and the file is overwritten in place, a one-year cache can leave clients holding stale versions.

`expires` and `add_header Cache-Control` both affect cache headers. Inspect actual responses to avoid duplicate or conflicting `Cache-Control` values. Also verify `add_header` inheritance rules: child locations declaring their own headers can drop parent headers according to the running Nginx version's inheritance behavior.

Caching cannot fix wrong path mapping. First verify that the URI returns the right file, appropriate MIME type, and proper access permissions.

## 10. Common root/alias Pitfalls

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Request `/assets/app.js` looks up `/srv/www/assets/app.js` instead of `/srv/cdn/app.js` | Used `root` when prefix replacement was intended | Use `alias` with the appropriate prefix location |
| Request `/images/a.png` resolves to a malformed concatenated path | Mismatched trailing slashes between prefix and alias path | Compute remaining URI and normalize trailing slashes |
| File exists but returns 404 | Another location selected, wrong path, missing file, or unreadable by Nginx | Log `$request_filename`, check error log, filesystem permissions |
| Alias works for one URI but fails for another | Overly broad prefix or competing regex location | Review location order, use `^~` if needed |
| `.png` file from alias directory is searched under a different root | Extension-matching regex location selected first | Use `^~` on prefix or adjust regex ordering |
| Directory URI returns 403/404 | Missing index, directory permissions, or `autoindex` off | Check index, permissions, and listing policy |
| SPA returns 404 on route refresh | Missing `index.html` fallback | Use `try_files` with an internal URI fallback |
| SPA returns HTML for API 404 | API fell into SPA fallback location | Separate `/api/` location from SPA location |
| `try_files` checks the wrong file | Path evaluated under unexpected `root`/`alias` | Verify selected location and `$request_filename` |
| Regex alias builds wrong path | Missing captures or capture allows slashes | Define explicit captures and constrain each component |
| File returns 403 Permission denied | Worker lacks traverse/read permission or blocked by MAC policy | Check owner/group/mode/ACL/SELinux/AppArmor |
| Private file is directly accessible | Public alias points to private directory | Separate public/private directories, use authorization and `internal` |
| Stale content still served | Long cache TTL on unversioned URLs | Use filename fingerprints or shorten TTL / revalidate |
| `nginx -t` passes but requests serve wrong files | Valid syntax but flawed mapping/location logic | Send real requests and inspect `$request_filename` |

## 11. Lab: Comparing root and alias on One Nginx Instance

This lab creates two differently structured directories and serves their contents via two URI prefixes. Run only in a test environment on a dedicated port.

### 11.1. Create the File Structure

In the Linux lab:

```bash
sudo mkdir -p /tmp/nginx-root-alias-lab/site/assets
sudo mkdir -p /tmp/nginx-root-alias-lab/cdn

printf 'served by root\n' | sudo tee /tmp/nginx-root-alias-lab/site/assets/root.txt
printf 'served by alias\n' | sudo tee /tmp/nginx-root-alias-lab/cdn/alias.txt
```

Directory tree:

```text
/tmp/nginx-root-alias-lab/
├── site/
│   └── assets/
│       └── root.txt
└── cdn/
    └── alias.txt
```

### 11.2. Lab Nginx Configuration

Create an isolated configuration file `/tmp/nginx-root-alias-lab.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-root-alias-lab.pid;
error_log /tmp/nginx-root-alias-lab-error.log info;

events {
    worker_connections 256;
}

http {
    log_format path_lab
        '$request status=$status uri="$uri" '
        'root="$document_root" file="$request_filename"';

    access_log /tmp/nginx-root-alias-lab-access.log path_lab;

    server {
        listen 127.0.0.1:18081;
        server_name localhost;

        root /tmp/nginx-root-alias-lab/site;

        location /assets/ {
            # root appends the full URI to site.
        }

        location /cdn/ {
            alias /tmp/nginx-root-alias-lab/cdn/;
        }
    }
}
```

This is a standalone `main`-level config for the lab. If your running Nginx already has `events` and `http`, do not paste those two blocks directly into the active config. PID, logs, and port must remain separate.

Validate and start:

```bash
sudo nginx -t -c /tmp/nginx-root-alias-lab.conf
sudo nginx -c /tmp/nginx-root-alias-lab.conf
```

### 11.3. Send Test Requests

Test the `root` path:

```bash
curl -i http://127.0.0.1:18081/assets/root.txt
```

Expected output is `served by root`. Nginx maps:

```text
URI:  /assets/root.txt
root: /tmp/nginx-root-alias-lab/site
file: /tmp/nginx-root-alias-lab/site/assets/root.txt
```

Test the `alias` path:

```bash
curl -i http://127.0.0.1:18081/cdn/alias.txt
```

Expected output is `served by alias`. Nginx maps:

```text
URI:   /cdn/alias.txt
alias: /tmp/nginx-root-alias-lab/cdn/
file:  /tmp/nginx-root-alias-lab/cdn/alias.txt
```

### 11.4. Inspect Paths in the Access Log

Read logs:

```bash
tail -n 20 /tmp/nginx-root-alias-lab-access.log
tail -n 20 /tmp/nginx-root-alias-lab-error.log
```

Compare `$document_root` and `$request_filename`. Then temporarily change `root` to `/tmp/nginx-root-alias-lab/cdn` while keeping the URI `/cdn/alias.txt`; predict that Nginx will look for the file under `cdn/cdn/alias.txt`. Restore the configuration after observing.

### 11.5. Test Slash Errors and Regex Locations

In the lab, test two separate changes:

1. Remove the trailing slash from the alias path, resend the request, and read `$request_filename`.
2. Add a regex location for `.txt` with a different `root`, resend `/assets/root.txt`, and observe how the regex can take precedence over the prefix location.

After each edit, run `nginx -t` before reloading the lab instance. Restore the original configuration before finishing.

### 11.6. Stop the Lab Instance

```bash
sudo nginx -s quit -c /tmp/nginx-root-alias-lab.conf
```

Do not use `systemctl restart nginx` to stop a lab instance with a separate PID.

## 12. Practice Exercises

### Exercise A — Computing a Path with root

Configuration:

```nginx
server {
    root /var/www/app;

    location /static/ {
        # No separate root declared.
    }
}
```

Client requests `/static/img/logo.svg`.

**Question:** Where does Nginx look for the file?

**Answer:** `/var/www/app/static/img/logo.svg`, because `root` appends the entire URI to the inherited document root.

### Exercise B — Computing a Path with alias

Configuration:

```nginx
location /static/ {
    alias /opt/cdn/;
}
```

Client requests `/static/img/logo.svg`.

**Question:** Where does Nginx look for the file?

**Answer:** `/opt/cdn/img/logo.svg`, because the `/static/` prefix is replaced with `/opt/cdn/`.

### Exercise C — Choosing a Directive for a Directory Outside the Web Root

A website has document root `/srv/www/site`, while user files are stored at `/mnt/user-files/`. The desired URL is `/files/<id>.pdf`.

**Task:** Write an appropriate location and state the security requirements.

**Suggested answer:**

```nginx
location /files/ {
    alias /mnt/user-files/;
    autoindex off;
}
```

User authorization must be verified before issuing URLs, or use `internal`/`X-Accel-Redirect` if the files are private. Ensure the storage directory does not contain other files intended to remain non-public.

### Exercise D — Detecting a Regex Location Overriding alias

Configuration:

```nginx
location /images/ {
    alias /srv/cdn/images/;
}

location ~* \.(png|jpg)$ {
    root /srv/www;
}
```

Client requests `/images/logo.png`.

**Question:** Why might the file be looked up under `/srv/www/images/logo.png`? How do you fix it if `alias` should always handle this prefix?

**Answer:** The regex location matches the extension and can be chosen after the longest prefix location. Use `location ^~ /images/` to prevent regex locations from competing for URIs under this prefix.

### Exercise E — Regex alias with Captures

The URI format is `/avatars/42/profile.png`, and files are stored at `/srv/avatar-store/42/profile.png`.

**Task:** Write a regex location and `alias` using capture groups.

**Answer:**

```nginx
location ~ ^/avatars/(?<user_id>[0-9]+)/(?<file_name>[^/]+\.(?:png|jpg))$ {
    alias /srv/avatar-store/$user_id/$file_name;
}
```

Constrain the ID and filename, and prevent captures from matching arbitrary slashes.

### Exercise F — SPA and API

An SPA has document root `/srv/www/app`. The route `/settings/profile` must fall back to `index.html`, but `/api/unknown` must return a real API error.

**Suggested answer:**

```nginx
location ^~ /api/ {
    proxy_pass http://api_backend;
}

location / {
    root /srv/www/app;
    try_files $uri $uri/ /index.html;
}
```

The API is separated from the SPA fallback so API responses are not replaced with HTML.

### Exercise G — Finding the Cause of a 404

The access log shows:

```text
uri="/media/photo.jpg"
document_root="/srv/www"
request_filename="/srv/www/media/photo.jpg"
status=404
```

However, the actual file resides at `/mnt/media/photo.jpg`.

**Question:** What needs to be changed?

**Answer:** If `/media/` should map directly to `/mnt/media/`, use:

```nginx
location /media/ {
    alias /mnt/media/;
}
```

Then verify which location is actually selected and re-check `$request_filename`.

## 13. Pre-Production Checklist for Static Content

- [ ] Public URIs and expected filesystem paths are identified for every location.
- [ ] `root` is used when appending the full URI to the document root.
- [ ] `alias` is used when replacing the location prefix with another physical directory/file.
- [ ] Representative URIs have been calculated and verified against `$request_filename`.
- [ ] Prefix locations and alias paths have matching trailing slashes when mapping directories.
- [ ] URIs with and without trailing slashes are handled according to the desired canonical URL.
- [ ] Selection order of exact, prefix, `^~`, and regex locations has been reviewed.
- [ ] Regex aliases reference capture groups accurately and constrain each path component.
- [ ] `try_files` fallbacks use the intended file, directory, internal URI, or status code.
- [ ] APIs are separated from SPA fallbacks, and internal redirects/`index` behavior have been checked.
- [ ] Directory listing (`autoindex`) is enabled only intentionally.
- [ ] Public directories contain no secrets, source code, backups, or private files.
- [ ] Least-privilege traverse/read permissions are configured for the Nginx worker.
- [ ] Symlinks and uploaded filenames follow filesystem security policies.
- [ ] Private files enforce application authorization; `internal` is used only in controlled internal flows.
- [ ] Cache TTL matches URL versioning/fingerprinting; `immutable` is used only for URL-immutable content.
- [ ] Access and error logs provide sufficient diagnostics without exposing sensitive data.
- [ ] Tested existing files, missing files, directories, competing regexes, and permission denials.
- [ ] `nginx -t` succeeds before reload and real requests are verified after changes.

---

### Key Takeaways

`root` **appends the entire URI** to the declared directory. `alias` **replaces the part of the URI matching the location** with the declared path and appends the remainder. With `location /assets/`, `root /srv/www;` looks up `/srv/www/assets/file.css`, while `alias /srv/cdn/;` looks up `/srv/cdn/file.css`.

To map accurately, consider the URI, the actual selected location, trailing slashes, capture groups, `try_files`, and internal redirects together. Use `$request_filename` to verify the path Nginx computes. Finally, remember that `root`/`alias` only handle path mapping: read permissions, authorization, symlinks, directory listings, and isolating private data from the web root must still be designed separately.
