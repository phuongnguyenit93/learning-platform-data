# Trailing Slashes in Paths with alias

## 1. Why Do Trailing Slashes Matter?

Nginx can serve static files from a directory outside a website's document root using the **alias** directive. This configuration is commonly used to map a URL prefix such as **/assets/** to a physical directory such as **/srv/www/static-assets/**.

A common source of errors is the trailing slash of the URI in **location** and the filesystem path in **alias**. With a prefix location ending in a slash, Nginx replaces the matched URI segment with the alias value and appends the remaining URI segment to that path.

Standard example:

```nginx
location /assets/ {
    alias /srv/www/static-assets/;
}
```

Request:

```text
/assets/app.css
```

is mapped to:

```text
/srv/www/static-assets/app.css
```

If `alias` is missing its trailing slash:

```nginx
location /assets/ {
    alias /srv/www/static-assets;
}
```

the remaining URI is **app.css** and is concatenated directly after the alias string, producing the path:

```text
/srv/www/static-assetsapp.css
```

Because that file does not exist, the request usually returns 404. This error is easily mistaken for a missing file or incorrect filesystem permissions.

In the **NETWORK_PROXY_NGINX** module, learners practice configuring Nginx as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS; the static content section addresses how URLs route to the right files on the filesystem. Understanding `alias` enables a virtual host to serve assets from dedicated directories while keeping location rules easy to test and maintain.

This lesson focuses on how Nginx joins a URI with `alias`, choosing consistent trailing slashes, differences between **root** and **alias**, handling directory URLs missing a trailing slash, location ordering, regex captures, access control, and testing resolved paths.

After this lesson, learners will be able to:

1. Explain how Nginx maps a URI to the filesystem using `alias`.
2. Choose consistent trailing slashes between a prefix location and an alias directory.
3. Distinguish `alias` from `root` through the resulting physical paths.
4. Handle directory URLs such as `/assets` and `/assets/` consistently.
5. Understand how prefix, exact match, `^~`, and regex locations affect `alias` selection.
6. Use `alias` with regex captures properly.
7. Diagnose 404/403 responses, read permission errors, and wrong paths.
8. Test configurations using `nginx -t`, `curl`, and logs.

## 2. How Does Nginx Map a URI to a Filesystem Path?

### 2.1. URI and Filesystem Path Are Two Different Things

An HTTP request has a request target, for example:

```text
GET /assets/css/site.css?v=12 HTTP/1.1
Host: static.example.test
```

Where:

- **/assets/css/site.css** is the URI path.
- **v=12** is the query string, not part of the file path.
- **/srv/www/static-assets/css/site.css** is the physical path on the server in the example configuration.

Nginx selects a location based on the normalized URI, then uses **root** or **alias** to determine the file to serve.

### 2.2. alias Replaces the Matched URI Portion

With a prefix location:

```nginx
location /assets/ {
    alias /srv/www/static-assets/;
}
```

Nginx performs the conceptual mapping:

```text
Request URI:       /assets/css/site.css
Location prefix:   /assets/
Remaining part:    css/site.css
Alias directory:   /srv/www/static-assets/
Filesystem path:   /srv/www/static-assets/css/site.css
```

Visualized as:

```text
URI:     /assets/ + css/site.css
Alias:   /srv/www/static-assets/ + css/site.css
                     |
                     v
         /srv/www/static-assets/css/site.css
```

The matched **/assets/** segment is replaced by the alias path. Nginx appends the remaining URI segment to the alias to form the file path.

### 2.3. Trailing Slashes Must Match Consistently

For common directory mappings, use a matching pair:

- Location prefix ends with **/**.
- Alias directory also ends with **/**.

Example:

```nginx
location /images/ {
    alias /data/www/images/;
}
```

The request **/images/logo.svg** is mapped to **/data/www/images/logo.svg**.

The trailing slash of the location is included in the replaced URI portion. The remainder starts immediately with the filename or subdirectory, with no leading slash. Therefore, the alias directory needs to end with a slash so concatenation creates a proper directory boundary.

This is a simple rule of thumb for prefix aliases to directories: **/prefix/** pairs with **/filesystem/directory/**.

### 2.4. Two Common Misconfigurations

**Mistake 1: location has a slash, alias is missing a slash**

```nginx
location /images/ {
    alias /data/www/images;
}
```

The request **/images/logo.svg** can be mapped to:

```text
/data/www/imageslogo.svg
```

**Mistake 2: location lacks a trailing slash**

```nginx
location /images {
    alias /data/www/images/;
}
```

The request **/images/logo.svg** leaves a remainder starting with a slash, which can produce a path with double slashes. On some filesystems, internal double slashes get normalized, but this location also matches URIs like **/images-old/file.css**. That can create unintended mappings.

For public directories, use a prefix with a clear boundary:

```nginx
location /images/ {
    alias /data/www/images/;
}
```

Do not rely on the filesystem normalizing double slashes to hide an inconsistent configuration.

## 3. Differences Between alias and root

Both **root** and **alias** help Nginx locate static files, but they construct paths differently.

### 3.1. root Appends the Entire URI to the Document Root

Example:

```nginx
server {
    root /srv/www/site;

    location /assets/ {
        try_files $uri =404;
    }
}
```

The request **/assets/app.css** is mapped to **/srv/www/site/assets/app.css**.

With `root`, Nginx appends the full URI path to the root directory.

### 3.2. alias Replaces the Matched URI Prefix

Example:

```nginx
server {
    location /assets/ {
        alias /srv/www/static-assets/;
    }
}
```

The same request **/assets/app.css** is mapped to **/srv/www/static-assets/app.css**.

The **/assets/** part is replaced with **/srv/www/static-assets/**. The physical directory does not need to be named `assets`.

### 3.3. Comparison Table

| Criterion | root | alias |
| --- | --- | --- |
| Path construction | Appends full URI path to `root` | Replaces location-matched URI segment with `alias` |
| Example location | /assets/ | /assets/ |
| Configured path | /srv/www/site | /srv/www/static-assets/ |
| URI | /assets/app.css | /assets/app.css |
| Looked-up file | /srv/www/site/assets/app.css | /srv/www/static-assets/app.css |
| When appropriate | URI mirrors directory tree under document root | URL prefix needs to point to a directory with a different name/location |
| Common pitfall | `root` already includes a segment that the URI appends again | Mismatched trailing slashes and prefix boundaries |

### 3.4. When Should You Use root?

If the URL structure and physical directory layout correspond naturally, `root` is usually simpler:

```nginx
server {
    listen 8080;
    server_name site.lab.test;

    root /srv/www/site;

    location / {
        try_files $uri $uri/ =404;
    }
}
```

The URL **/about.html** points to **/srv/www/site/about.html**; the URL **/assets/app.css** points to **/srv/www/site/assets/app.css**.

### 3.5. When Should You Use alias?

If URLs need to stay short or stable while files live in a different directory:

```nginx
location /downloads/ {
    alias /mnt/release-artifacts/;
}
```

The URL **/downloads/v2/client.zip** points to **/mnt/release-artifacts/v2/client.zip**.

`alias` is also useful when separating uploaded files from the web root, separating build-generated assets, or serving a data directory mounted from a separate volume. When files are sensitive, combine with appropriate authentication and access rules.

## 4. Handling URLs Missing a Trailing Slash

### 4.1. /assets and /assets/ Are Two Different URIs

If configured as:

```nginx
location /assets/ {
    alias /srv/www/static-assets/;
}
```

then the prefix location **/assets/** does not match the exact URI **/assets** because that URI lacks a trailing slash.

Do not assume Nginx automatically adds a slash for every alias directory. Nginx's special auto-redirect rule applies to certain locations ending in a slash that handle requests via proxy modules such as `proxy_pass`, `fastcgi_pass`, `uwsgi_pass`, `scgi_pass`, `memcached_pass`, or `grpc_pass`. A static file `alias` should not rely on that redirect rule.

### 4.2. Creating an Exact Location to Redirect

You can define an exact match for the slashless URI:

```nginx
server {
    location = /assets {
        return 308 /assets/$is_args$args;
    }

    location ^~ /assets/ {
        alias /srv/www/static-assets/;
        autoindex off;
    }
}
```

When a client requests **/assets**, Nginx returns a redirect to **/assets/**. Any query string is preserved via **$is_args$args**.

HTTP 308 preserves the request method on redirect. For static resources serving only GET/HEAD, 301 is also commonly used. Choose the redirect status code based on the semantics required by clients and the application. Check your Nginx version if using 308.

### 4.3. Why Use an Exact Match?

The line **location = /assets** matches only the exact URI **/assets**. It does not capture subpaths like **/assets/app.css**.

The directory location **location ^~ /assets/** handles URIs starting with **/assets/**.

| Request | Location | Result |
| --- | --- | --- |
| /assets | Exact match | Redirects to `/assets/` |
| /assets/ | Prefix location | Looks for index or handles directory |
| /assets/app.css | Prefix location | Looks up file in alias directory |
| /assets/css/site.css | Prefix location | Looks up file in subdirectory |
| /assets-old/app.css | Does not match `/assets/` | Goes to another location or returns 404 |

### 4.4. Do Not Use an Unbounded Prefix

The configuration:

```nginx
location /assets {
    alias /srv/www/static-assets/;
}
```

can also match:

- `/assets/app.css`
- `/assets-old/app.css`
- `/assets_backup/data.json`

If the target is the URL directory **/assets/**, a prefix with a slash establishes a clear boundary. For the root URI without a slash, handle it with an exact match.

## 5. How Location Selection Order Affects alias

Nginx does not pick a location simply by line order in the file. Location selection follows exact match, prefix, and regex rules.

### 5.1. Exact Match

A location with an equals sign:

```nginx
location = /assets {
    return 308 /assets/;
}
```

If the URI matches exactly, Nginx selects this location immediately.

### 5.2. Prefix Locations and ^~

Nginx finds the longest matching prefix location. If the longest prefix has **^~**, Nginx skips evaluating regex locations afterward:

```nginx
location ^~ /assets/ {
    alias /srv/www/static-assets/;
}
```

Use **^~** when a static asset prefix must take precedence and not be intercepted by a generic regex location such as **location ~ \.css$** or **location ~ \.php$**.

### 5.3. Regex Locations

If the longest prefix lacks `^~`, Nginx proceeds to check regex locations in declaration order. The first matching regex is selected.

Example:

```nginx
location /assets/ {
    alias /srv/www/static-assets/;
}

location ~* \.css$ {
    expires 1h;
}
```

The request **/assets/app.css** may enter the CSS regex location instead of the alias location because the prefix location lacks **^~**.

If the goal is for all files under **/assets/** to be served by `alias`, configure:

```nginx
location ^~ /assets/ {
    alias /srv/www/static-assets/;
}
```

Exact matches still take precedence before this.

### 5.4. General Rule Table

| Location Type | Example | Role |
| --- | --- | --- |
| Exact | `location = /assets` | Matches one exact URI |
| Prefix | `location /assets/` | Matches URIs starting with the prefix |
| Prefix `^~` | `location ^~ /assets/` | Selects longest prefix and skips subsequent regex checks |
| Case-sensitive regex | `location ~ \.css$` | Matches by regular expression |
| Case-insensitive regex | `location ~* \.jpg$` | Case-insensitive regex match |

### 5.5. Do Not Use ^~ If Regexes Should Process Subfiles

Some systems want a static directory to serve only images while PHP files or special endpoints go through another location. In that case, design the order and patterns explicitly instead of adding **^~** out of habit.

For example, if an alias only serves a specific set of extensions, you can use a dedicated regex alias with captures and test every URI. Location rules must reflect actual routing policy.

## 6. Using alias with Regex Captures

### 6.1. Why Does a Regex alias Need Captures?

With a prefix location, Nginx knows which prefix segment to replace. With a regex location, there is no fixed prefix in the same way. Therefore, `alias` inside a regex location must reference captures to construct the file path.

Example:

```nginx
location ~ ^/avatars/([A-Za-z0-9_-]+\.(?:png|jpe?g|webp))$ {
    alias /srv/www/user-avatars/$1;
}
```

The request **/avatars/alex.png** captures **$1** as **alex.png**, so the file is looked up at **/srv/www/user-avatars/alex.png**.

### 6.2. Allowlisting the Filename Part

The regex in the example above restricts acceptable filename characters and extensions. This avoids passing arbitrary URIs directly into filesystem paths.

Do not use a dynamic alias like:

```nginx
location /files/ {
    alias /srv/private/$arg_path;
}
```

Client-controlled query parameter values can contain unexpected characters or paths. If files must be accessed by ID, map validated IDs through the application or a controlled storage layout rather than concatenating raw input into filesystem paths.

### 6.3. Captures Must Be Referenced Correctly

If a regex has multiple captures, use clear named or numbered captures:

```nginx
location ~ ^/media/([0-9]{4})/([A-Za-z0-9_-]+\.webp)$ {
    alias /srv/media/$1/$2;
}
```

The request **/media/2026/banner.webp** points to **/srv/media/2026/banner.webp**.

The regex should constrain character ranges according to naming conventions. Do not allow captures to match arbitrary slashes unless explicitly required. After modifying a regex, test both valid paths and malformed inputs.

## 7. Alias, index, and try_files

### 7.1. Serving an Index File

If `alias` points to a directory, `index` can be used:

```nginx
location /docs/ {
    alias /srv/documentation/public/;
    index index.html;
}
```

The request **/docs/** can be served using **/srv/documentation/public/index.html**. An internal redirect to the index URI continues through the matching location.

If there is no index file and `autoindex` is off, directory requests can return 403 or a related error depending on configuration and filesystem permissions. Do not turn on directory listing just to hide a missing index error.

### 7.2. try_files for Intentional 404 Responses

You can check file existence before serving:

```nginx
location ^~ /assets/ {
    alias /srv/www/static-assets/;
    try_files $uri =404;
}
```

Inside an alias location, Nginx uses the location's filesystem mapping mechanism to test candidate paths. Verify behavior with **nginx -t** and test requests on your target Nginx version.

When no special fallback is needed, `alias` already returns an error when a file does not exist; `try_files` primarily makes fallback or 404 behavior explicit in the configuration.

### 7.3. try_files and Internal Redirects

A configuration with multiple candidates:

```nginx
location ^~ /assets/ {
    alias /srv/www/static-assets/;
    try_files $uri $uri/ =404;
}
```

Nginx checks the file, then checks the directory, and finally returns 404. When using a directory candidate, understand that `index`/internal redirects can trigger location selection again. Avoid creating a fallback that loops back to the same URI.

### 7.4. Do Not Confuse URIs with Filesystem Paths in try_files

**$uri** is the normalized URI; **$request_filename** is the file path Nginx computes from `root`/`alias` for the current request. During troubleshooting, the two variables serve different purposes.

You can log temporarily:

```nginx
log_format static_path
    'uri="$uri" request_uri="$request_uri" '
    'request_filename="$request_filename" '
    'document_root="$document_root" '
    'status=$status';

access_log /var/log/nginx/static-path.log static_path;
```

Place `log_format` in the **http** context and `access_log` in the appropriate `server`/`location`. Do not leave overly detailed path/debug logging enabled long-term if it exposes internal filesystem layout.

## 8. Filesystem Permissions and Protecting Static Content

### 8.1. The Nginx Worker Must Be Able to Read the File

`alias` can point to directories outside the document root. The Nginx worker process must have:

- Traverse (`x`) permission on every parent directory in the path.
- Read (`r`) permission on the file to serve.
- Read and traverse permissions on a directory if listing or reading index entries requires it.
- Permissions aligned with ACL, SELinux, or AppArmor if the system enforces those controls.

Example:

```bash
namei -l /srv/www/static-assets/css/site.css
stat /srv/www/static-assets/css/site.css
```

`namei -l` displays permissions along each component of the path. Change owner/group/mode only after verifying the actual worker user and filesystem policy.

Do not use `chmod -R 777` to fix 403 errors. That grants unnecessary write permissions and can allow unauthorized modification of static content.

### 8.2. Separating Public Files and Private Files

If `alias` serves public files, point it to a directory containing only content approved for public access:

```nginx
location ^~ /public-files/ {
    alias /srv/app/public-files/;
    autoindex off;
}
```

Never point a public alias at directories containing backups, configs, unvetted uploads, secrets, or temporary files.

### 8.3. internal for Files Served Only via the Application

For files requiring prior application authentication, use an internal location:

```nginx
location ^~ /_protected-files/ {
    internal;
    alias /srv/app/protected-files/;
}
```

Clients cannot request this internal URI directly. The application can return an **X-Accel-Redirect** header pointing to the internal URI after authenticating and authorizing access.

This mechanism requires the backend and Nginx to agree on the internal URI. Never pass arbitrary filenames into `X-Accel-Redirect` without verifying permissions and normalizing paths in the application.

### 8.4. Restricting HTTP Methods

For download-only resources:

```nginx
location ^~ /assets/ {
    alias /srv/www/static-assets/;
    autoindex off;

    limit_except GET HEAD {
        deny all;
    }
}
```

`limit_except` restricts allowed HTTP methods in the location. Test `HEAD`, `GET`, and disallowed methods to verify proper behavior.

### 8.5. Symlinks and Unexpected Paths

If an alias directory contains symlinks, target files can reside outside the intended directory. Evaluate whether a **disable_symlinks** policy is needed, and inspect target ownership/permissions.

Fixed alias paths and least-privilege filesystem permissions are foundational. Do not treat URI normalization as a license to concatenate client-controlled variables into paths.

## 9. Caching for Static Assets

`alias` often serves CSS, JavaScript, images, fonts, or build artifacts. Cache headers help browsers and CDNs avoid redundant downloads.

### 9.1. Caching Versioned Filenames

For example, build files with content hashes:

```text
/assets/app.8a31f2c.css
/assets/main.54b10de.js
```

These can be cached long-term because when content changes, the filename changes as well:

```nginx
location ^~ /assets/ {
    alias /srv/www/static-assets/;
    autoindex off;

    expires 30d;
}
```

Nginx sets `Expires` and `Cache-Control` `max-age` based on the `expires` directive. Use long caching only when assets have versioned/content-hashed URLs and deployments do not overwrite content under the same name.

### 9.2. HTML Files and Manifests Usually Need a Different Policy

HTML usually references new asset filenames after deployment, so caching HTML too long can leave clients holding references to old or deleted assets.

Use a dedicated location:

```nginx
location = /index.html {
    root /srv/www/site;
    expires -1;
}
```

This is an example of a separate cache policy; choose `no-cache`, `no-store`, or a duration matching application requirements. Do not apply a long `expires` globally just because files are served via `alias`.

### 9.3. Do Not Cache Sensitive Files

Do not add `public` or long cache lifetimes to files requiring authentication or containing private data. Cache policies must match access controls and whether caches are shared across users.

## 10. Complete Configuration for an Assets Directory

Example virtual host serving assets from a dedicated directory:

```nginx
server {
    listen 8080;
    server_name static.lab.test;

    location = /assets {
        return 308 /assets/$is_args$args;
    }

    location ^~ /assets/ {
        alias /srv/www/static-assets/;
        autoindex off;
        try_files $uri =404;

        expires 30d;
    }

    location / {
        return 404;
    }
}
```

Key decisions:

- Exact match `/assets` normalizes the URL to `/assets/`.
- Prefix `^~ /assets/` has a clear boundary and will not be hijacked by generic regex locations.
- Alias path ends with a slash matching the location URI.
- `autoindex off` keeps directory listing disabled.
- `try_files` explicitly returns 404 when a file is missing.
- `expires 30d` fits versioned filenames; if files can be overwritten at the same URL, shorten the cache duration or change strategy.

If this file sits in `conf.d` already included within `http`, do not wrap it in another `http` block. The path `/srv/www/static-assets/` must exist and the worker must have read permissions.

## 11. Lab: Testing Trailing Slashes and alias on Linux

This lab creates a small assets directory, configures a loopback Nginx server, and uses `curl` to observe URLs, status codes, and redirects. No external network ports need to be opened.

### 11.1. Lab Diagram

| Component | Value |
| --- | --- |
| Nginx listener | **127.0.0.1:18080** |
| Test host | **static.lab.test** |
| Alias directory | **/srv/static-alias-lab/assets/** |
| CSS file | **/srv/static-alias-lab/assets/css/site.css** |
| Image placeholder file | **/srv/static-alias-lab/assets/img/logo.txt** |

### 11.2. Create Test Files

On Linux:

```bash
sudo mkdir -p /srv/static-alias-lab/assets/css
sudo mkdir -p /srv/static-alias-lab/assets/img

printf 'body { color: navy; }\n' | sudo tee /srv/static-alias-lab/assets/css/site.css
printf 'logo-placeholder\n' | sudo tee /srv/static-alias-lab/assets/img/logo.txt
printf '<h1>Static alias lab</h1>\n' | sudo tee /srv/static-alias-lab/assets/index.html
```

Set minimal read permissions matching the Nginx user/group. For example, if workers belong to group `www-data`:

```bash
sudo chgrp -R www-data /srv/static-alias-lab
sudo chmod 750 /srv/static-alias-lab
sudo chmod 750 /srv/static-alias-lab/assets
sudo chmod 750 /srv/static-alias-lab/assets/css
sudo chmod 750 /srv/static-alias-lab/assets/img
sudo chmod 640 /srv/static-alias-lab/assets/css/site.css
sudo chmod 640 /srv/static-alias-lab/assets/img/logo.txt
sudo chmod 640 /srv/static-alias-lab/assets/index.html
```

Adjust the group name and permissions according to your actual setup. If workers do not belong to `www-data`, pick the actual group rather than copying blindly.

### 11.3. Correct Nginx Configuration

Create an included configuration file inside the `http` context, such as **static-alias-lab.conf**:

```nginx
server {
    listen 127.0.0.1:18080;
    server_name static.lab.test;

    location = /assets {
        return 308 /assets/$is_args$args;
    }

    location ^~ /assets/ {
        alias /srv/static-alias-lab/assets/;
        autoindex off;
        try_files $uri =404;
    }

    location / {
        return 404;
    }
}
```

If your system includes this file elsewhere, structure it so `server` resides inside `http`. Never put an HTTP `server` inside `stream`.

Validate and reload:

```bash
sudo nginx -t
sudo systemctl reload nginx
```

### 11.4. Test a Slashless URL

```bash
curl -i --resolve 'static.lab.test:18080:127.0.0.1' \
  'http://static.lab.test:18080/assets'
```

Expected: status 308 and `Location` header pointing to `/assets/`. If a query string is present, verify it is preserved.

### 11.5. Test Files in the Alias Directory

```bash
curl -i --resolve 'static.lab.test:18080:127.0.0.1' \
  'http://static.lab.test:18080/assets/css/site.css'

curl -i --resolve 'static.lab.test:18080:127.0.0.1' \
  'http://static.lab.test:18080/assets/img/logo.txt'
```

Expected: HTTP 200 and the corresponding file contents. If 404 is returned, inspect the alias path after appending the suffix, filenames, and parent directory permissions.

### 11.6. Test a Missing File

```bash
curl -i --resolve 'static.lab.test:18080:127.0.0.1' \
  'http://static.lab.test:18080/assets/missing.css'
```

Expected: 404. It should not return index contents or a directory listing for a non-existent file when exact static file delivery is required.

### 11.7. Test a Similar Prefix

```bash
curl -i --resolve 'static.lab.test:18080:127.0.0.1' \
  'http://static.lab.test:18080/assets-old/css/site.css'
```

Expected: 404 from the lab's `location /`. The URI `/assets-old/` must not be treated as a child of `/assets/`.

This test helps catch prefix configurations missing a trailing slash like `location /assets`.

### 11.8. Reproduce the Missing-Slash Alias Bug

In the lab environment, temporarily replace:

```nginx
alias /srv/static-alias-lab/assets/;
```

with:

```nginx
alias /srv/static-alias-lab/assets;
```

Test the configuration and call `/assets/css/site.css` again. The concatenated path can become:

```text
/srv/static-alias-lab/assetscss/site.css
```

The request usually returns 404. Read the error log to see the exact file Nginx attempted to open. After the experiment, restore the trailing slash, validate, and reload.

### 11.9. Check Filesystem Permissions

If the concatenated path is right but returns 403 or Nginx logs `permission denied`:

```bash
namei -l /srv/static-alias-lab/assets/css/site.css
stat /srv/static-alias-lab/assets/css/site.css
sudo tail -n 50 /var/log/nginx/error.log
```

Check traverse permissions on each directory, read permission on the file, worker user, ACLs, and SELinux/AppArmor. Fix the exact missing permission and re-test.

### 11.10. Check root for Comparison

Add a parallel directory:

```bash
sudo mkdir -p /srv/static-alias-lab/root-assets
printf 'root mapping\n' | sudo tee /srv/static-alias-lab/root-assets/root.txt
```

Add a location to the server:

```nginx
location ^~ /root-assets/ {
    root /srv/static-alias-lab;
    try_files $uri =404;
}
```

The request `/root-assets/root.txt` is looked up at `/srv/static-alias-lab/root-assets/root.txt`. Compare with `alias /assets/`, where Nginx replaces the URI prefix with the alias directory.

## 12. Common Error Diagnosis

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `/assets/file.css` returns 404 | Alias missing trailing slash, wrong filename, or missing file | Read error log and inspect concatenated path |
| `/assets` returns 404 | `location /assets/` does not match slashless URI | Add an exact location redirect |
| `/assets-old/file.css` is served by mistake | Prefix location uses `/assets` instead of `/assets/` | Check prefix boundaries |
| File exists but returns 403 | Worker lacks traverse/read permission or blocked by SELinux/AppArmor | `namei -l`, error log, ACL/security context |
| CSS/JS goes to PHP regex location | Regex location chosen after normal prefix | Use `^~` or design locations more explicitly |
| Child file fails to map in regex alias | Capture not declared or referenced improperly | Check regex and `$1`, `$2` |
| Directory returns 403 | Missing index and `autoindex` off | Check index and directory permissions |
| Old file remains in browser | Long cache header or unversioned URL | Check `Expires`/`Cache-Control` and deploy naming |
| Alias accidentally exposes private files | Points to directory with sensitive data or lacks access control | Audit alias root, ACLs, `internal`, and permissions |
| `try_files` returns 404 even though file exists | Wrong candidate path, alias mapping, or selected location | Log `$request_filename`, inspect `nginx -T` |
| Request with double slashes behaves differently | URI normalization or `merge_slashes`/location settings | Check `$request_uri`, `$uri`, `merge_slashes` |

### 12.1. 404 Investigation Workflow

1. Record the full URL, method, and `Host`.
2. Identify which location is actually selected.
3. Inspect the trailing slashes on `location` and `alias`.
4. Compute the URI suffix after the prefix.
5. Append the suffix to the alias directory to determine the physical file.
6. Check the file with `stat` and path permissions with `namei -l`.
7. Read the error log to distinguish file-not-found from permission-denied.
8. Re-verify with `curl` after fixing.

### 12.2. Inspecting the Loaded Nginx Configuration

```bash
sudo nginx -t
sudo nginx -T
sudo tail -n 100 /var/log/nginx/error.log
```

`nginx -T` prints the configuration after includes, useful for finding locations defined in other files. Output may contain internal paths or sensitive details; sanitize before sharing.

### 12.3. Logging Paths During Debugging

You can create a temporary `log_format` in `http`:

```nginx
log_format alias_debug
    'uri="$uri" request_uri="$request_uri" '
    'file="$request_filename" status=$status';

access_log /var/log/nginx/alias-debug.log alias_debug;
```

Once the root cause is identified, remove debug logging if no longer needed. Avoid logging sensitive paths where unauthorized users can read them.

## 13. Safety Rules When Using alias

- Use absolute filesystem paths so configurations are easy to audit.
- For directory mapping, pair **/prefix/** with **/absolute/directory/**.
- Handle the slashless root URI with an exact location.
- Use **^~** when a static prefix must beat generic regex locations.
- For regex aliases, use captures that constrain characters and extensions.
- Never concatenate client-sent query parameters or headers directly into an alias path.
- Separate public content from uploads, backups, secrets, and temporary files.
- Keep **autoindex off** unless directory listing is explicitly required.
- Use least-privilege filesystem permissions; never fix errors with **chmod 777**.
- Consider **internal** and `X-Accel-Redirect` for files requiring application authentication.
- Choose `Cache-Control` based on content lifecycle and URL versioning.
- Test slashless URIs, similar prefixes, missing files, regexes, and read permissions after every change.

## 14. Practice Exercises

### Exercise 1 — Computing Alias Paths

Given:

```nginx
location /media/ {
    alias /mnt/content/media/;
}
```

Compute the physical paths for these URIs:

- `/media/photo.jpg`
- `/media/2026/banner.webp`
- `/media/css/site.css`

Explain which prefix is replaced and which suffix is appended.

### Exercise 2 — Finding a Trailing Slash Error

Given:

```nginx
location /assets/ {
    alias /srv/app/assets;
}
```

A request `/assets/app.js` returns 404 even though `/srv/app/assets/app.js` exists. Determine which path Nginx is likely looking up and fix the configuration.

### Exercise 3 — Comparing root and alias

Write two locations serving the same URI `/images/logo.png`: one using `root /srv/site`, one using `alias /srv/static-images/`. State the physical path in each case.

### Exercise 4 — Normalizing Trailing Slashes

Design an exact location for `/downloads` that redirects to `/downloads/`, preserving the query string, and serves subfiles via `alias`.

### Exercise 5 — Location Precedence

There is a site-wide regex location `~* \.css$` and an alias prefix `/assets/`. Explain when the regex is selected and how `^~` changes the outcome.

### Exercise 6 — Regex Alias

Write a location allowing only avatar files whose names consist of letters, digits, hyphens, and underscores, with extensions `png`/`jpg`/`webp`. Use captures to map into `/srv/avatars/`.

### Exercise 7 — Filesystem Permissions

A file exists yet Nginx returns 403. Write the steps to inspect the worker user, parent directory traverse permissions, file read permissions, and OS security policies.

### Exercise 8 — Caching Static Content

Propose cache policies for build files with content hashes and HTML files that change on every deployment. Explain why the same long cache duration should not be used for both.

### Exercise 9 — Regression Testing

Create a `curl` checklist for `/assets`, `/assets/`, an existing file, a missing file, `/assets-old/`, query strings, `HEAD`, and disallowed methods. Note expected status codes and `Location` headers.

### Acceptance Criteria

- Accurately calculate filesystem paths from URIs and `alias`.
- Explain why trailing slashes on prefix locations and alias directories must match consistently.
- Properly distinguish `root` and `alias`.
- Handle slashless URIs using an exact location.
- Understand exact, prefix, `^~`, and regex location precedence.
- Use regex captures safely with `alias`.
- Diagnose 404 and 403 errors using logs and filesystem permissions.
- Never point public aliases at private data.
- Test redirects, file mappings, missing files, and similar prefixes.

## 15. Official References

- [NGINX Core Module — alias](https://nginx.org/en/docs/http/ngx_http_core_module.html#alias): replacing a URI prefix with a filesystem path.
- [NGINX Core Module — root](https://nginx.org/en/docs/http/ngx_http_core_module.html#root): appending a URI to the document root.
- [NGINX Core Module — location](https://nginx.org/en/docs/http/ngx_http_core_module.html#location): exact, prefix, regex, and location selection order.
- [NGINX Core Module — try_files](https://nginx.org/en/docs/http/ngx_http_core_module.html#try_files): checking files under `root`/`alias` and falling back.
- [NGINX Core Module — index](https://nginx.org/en/docs/http/ngx_http_index_module.html#index): index file handling and internal redirects.
- [NGINX Core Module — disable_symlinks](https://nginx.org/en/docs/http/ngx_http_core_module.html#disable_symlinks): controlling access through symbolic links.
- [NGINX Core Module — expires](https://nginx.org/en/docs/http/ngx_http_headers_module.html#expires): setting `Expires` and `Cache-Control` for content.
- [NGINX Internal Redirects](https://nginx.org/en/docs/http/ngx_http_core_module.html#internal): restricting URIs so they are accessible only via internal redirects.
