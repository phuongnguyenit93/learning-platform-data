# Selecting Index Files and Controlling Directory Listings

## 1. What Content Does Nginx Return When a Client Accesses a Directory?

In the **NETWORK_PROXY_NGINX** module, Nginx is practiced as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, TLS/HTTPS, caching, WebSocket, gRPC, access control, rate limiting, logging, and troubleshooting errors in front of the backend. For a web server serving static files, two decisions directly affect user experience and security: when a client requests a directory, which default file does Nginx choose; and if the directory has no default file, is Nginx allowed to display a file listing or must it deny access?

Nginx handles these two tasks with two HTTP modules:

- **ngx_http_index_module** with the **index** directive: selects an index file in configured order.
- **ngx_http_autoindex_module** with the **autoindex** directive: generates a directory listing when no index file is found and listing is enabled.

Common configuration:

~~~nginx
server {
    listen 8080;
    server_name static.example.test;

    root /srv/www/site;
    index index.html index.htm;

    location / {
        autoindex off;
    }

    location /downloads/ {
        autoindex on;
    }
}
~~~

With this configuration, requests to **/** check **index.html**, then **index.htm** in the document root. Requests to **/downloads/** check for index files in the corresponding directory. If no index is found, Nginx can generate a file listing because this location enables **autoindex on**. Other directories are not automatically listed because **autoindex** defaults to **off**.

### Learning Objectives

After this lesson, you will be able to:

1. Explain how Nginx selects an index file and the search order.
2. Configure multiple index files for a website or per location.
3. Understand the internal redirect that occurs when Nginx finds an index file.
4. Distinguish **index**, **autoindex**, and **try_files**.
5. Map URIs to the filesystem using **root** and **alias**.
6. Enable directory listings selectively using **autoindex**.
7. Choose HTML, XML, or JSON output formats for directory listings.
8. Protect listings and contained files using authentication or allow/deny rules.
9. Identify risks of exposing hidden files, backup files, symlinks, and private content.
10. Verify results using `curl`, logs, and actual Nginx configurations.

## 2. Directory Request Processing Flow

When a client requests a URI ending with a slash, such as **/manual/**, Nginx must determine which directory on the filesystem that URI points to.

Given:

~~~nginx
server {
    root /srv/www/site;
    index index.html index.htm;
}
~~~

The request **GET /manual/** maps to the directory **/srv/www/site/manual/**.

High-level processing flow:

~~~mermaid
flowchart TD
    A["Client requests /manual/"]
    B["Nginx maps URI to directory"]
    C["Index module checks index list"]
    D{"Suitable index file exists?"}
    E["Internal redirect to index file URI"]
    F["Process file under new location"]
    G{"autoindex on?"}
    H["Generate directory listing"]
    I["Return 403 if no index and listing disallowed"]
    A --> B --> C --> D
    D -->|Yes| E --> F
    D -->|No| G
    G -->|Yes| H
    G -->|No| I
~~~

Order of reasoning:

1. Nginx selects the matching virtual server and location.
2. Nginx maps the URI to a filesystem path using **root** or **alias**.
3. For a directory request ending with **/**, the index module checks filenames listed in the **index** directive.
4. If a file is found, Nginx performs an internal redirect to the index file's URI.
5. If no index file is found, the autoindex module can generate a directory listing when enabled.
6. If there is no index and `autoindex` is disabled, directory requests typically end with **403 Forbidden**.

**index** and **autoindex** process directory requests ending with **/**. They are not mechanisms for listing contents for arbitrary URIs.

### 2.1. Why Does the Trailing / Matter?

These requests have different meanings:

~~~text
/manual
/manual/
~~~

**/manual/** explicitly shows the client is requesting a directory resource. The index module and autoindex module handle requests ending with **/**.

When a URI lacks a trailing slash but the corresponding filesystem path is a directory, Nginx typically normalizes the URL by redirecting to the URI with **/** when serving directories. However, locations, rewrites, and proxy directives can affect handling. Verify the status code and `Location` header in a real environment.

Check:

~~~bash
curl -i http://127.0.0.1:8080/manual
curl -i http://127.0.0.1:8080/manual/
~~~

If you receive **301** on the first request, inspect the **Location** header and follow with the URI ending in **/**.

## 3. Selecting Index Files with the index Directive

Directive:

~~~nginx
index index.html;
~~~

Syntax:

~~~nginx
index file ...;
~~~

Characteristics:

- Can be declared in **http**, **server**, or **location**.
- Default value is **index.html**.
- Multiple filenames can be specified.
- Nginx checks files in the exact order listed.
- Filenames may contain variables.
- The last element in the list may be an absolute path.

Example:

~~~nginx
server {
    root /srv/www/site;
    index index.html index.htm default.html;
}
~~~

When a client requests **/docs/**, Nginx checks in order:

1. **/srv/www/site/docs/index.html**
2. If absent, **/srv/www/site/docs/index.htm**
3. If still absent, **/srv/www/site/docs/default.html**

The first matching file is chosen. Nginx does not concatenate multiple index files.

### 3.1. List Order Matters

Suppose a directory contains both:

~~~text
/srv/www/site/manual/index.html
/srv/www/site/manual/index.htm
~~~

and the configuration specifies:

~~~nginx
index index.htm index.html;
~~~

Nginx selects **index.htm** first because it appears first in the list. If **index.html** should be the primary page, place it first:

~~~nginx
index index.html index.htm;
~~~

This ordering is also useful when migrating between default filenames. Delete or update old files after verifying nothing still depends on them.

### 3.2. Declaring index Per Location

You can set a site-wide index and override it in a specific area:

~~~nginx
server {
    root /srv/www/site;
    index index.html;

    location /legacy/ {
        index home.html index.html;
    }

    location /docs/ {
        index index.html index.htm;
    }
}
~~~

Examples:

- **/** uses **index.html**.
- **/legacy/** tries **home.html**, then **index.html**.
- **/docs/** tries **index.html**, then **index.htm**.

Remember inheritance rules: if a location declares its own `index`, that location's index list replaces the parent's in the current scope. Declare every needed filename explicitly rather than assuming parent filenames are appended.

### 3.3. Using Variables in Index Names

Index filenames may include variables. For instance, a website with language-specific landing pages:

~~~nginx
map $http_accept_language $site_language {
    default en;
    ~*^vi vi;
    ~*^en en;
}

server {
    root /srv/www/site;
    index index.$site_language.html index.html;
}
~~~

Nginx tries the mapped language file, then falls back to **index.html**.

Constrain variable values using `map` or an allowlist. Never interpolate raw client-supplied strings into index paths without validation. The goal is choosing among known files, not letting requests dictate arbitrary filesystem paths.

### 3.4. Absolute Path in the index List

The last element of the index list may be an absolute path:

~~~nginx
index index.html index.htm /fallback/index.html;
~~~

If the first two files are not found in the requested directory, Nginx can use the absolute path at the end. This must be tested against your filesystem layout and worker process permissions. Use it only with a clear reason; document-root-relative index configurations are usually easier to maintain.

## 4. Internal Redirect When an Index File Is Found

An important detail: when the index module finds an index file, Nginx performs an **internal redirect**. The request is processed again using the URI of the index file.

Example:

~~~nginx
server {
    root /srv/www/site;
    index index.html;

    location = / {
        # Custom handling for root request.
    }

    location / {
        # Handling for remaining URIs.
    }

    location ~* \.(?:css|js|png|jpg)$ {
        expires 7d;
    }
}
~~~

A client sends **GET /**. Nginx finds **/srv/www/site/index.html**, then performs an internal redirect equivalent to **/index.html**. Nginx selects a matching location again for the new URI. In this example, the URI **/index.html** can match location **/** or an HTML-extension regex location if one exists.

### 4.1. An Internal Redirect Is Not a Browser Redirect

| Mechanism | Who Performs It? | Does the Client Receive a `Location` Header? |
| --- | --- | --- |
| HTTP redirect 301/302 | Nginx instructs the client to visit another URI | Yes |
| Internal redirect | Nginx changes the processed URI internally | Not an HTTP redirect to the client |

With an internal redirect, the client still sends only the original request. Nginx switches to the internal URI on its own to continue processing.

### 4.2. Why Pay Attention to the Location After an Internal Redirect?

If a directory request is protected in one location, but the post-redirect index URI enters a different location, the protection policy might not apply as operators expect.

Example requiring verification:

~~~nginx
server {
    root /srv/www/site;
    index index.html;

    location /private/ {
        auth_basic "Private area";
        auth_basic_user_file /etc/nginx/htpasswd;
    }

    location ~* \.html$ {
        # If this location is selected after an internal redirect,
        # verify whether the authentication policy still applies.
    }
}
~~~

Do not test only the directory URL. Test **/private/**, **/private/index.html**, and a subfile such as **/private/report.pdf** directly. Every access path to the same content must enforce the same policy.

You can place protection at an appropriate `server` level, design prefix locations with `^~` explicitly, or repeat the policy across every location capable of serving that content.

### 4.3. Dynamic Indexes Such as index.php

A PHP website may use:

~~~nginx
index index.php index.html;
~~~

When a request hits a directory containing **index.php**, Nginx internally redirects to the PHP URI. The new URI must be handled by an appropriate PHP/FastCGI location.

Never allow a PHP location to accidentally serve source code if PHP-FPM is down or FastCGI is misconfigured. Test PHP URIs directly, check permissions, and verify error fallbacks. For static-only websites, do not add `index.php` if there is no corresponding PHP handler.

## 5. root and alias: Mapping URIs to the Filesystem

To understand `index` and `autoindex`, you must know where Nginx looks for directories.

### 5.1. root Appends the URI to the Document Root

Configuration:

~~~nginx
server {
    root /srv/www/site;
}
~~~

Nginx constructs paths by appending the URI to the **root** value.

| URI | Filesystem Path |
| --- | --- |
| / | /srv/www/site/ |
| /index.html | /srv/www/site/index.html |
| /manual/ | /srv/www/site/manual/ |
| /manual/index.html | /srv/www/site/manual/index.html |
| /downloads/a.zip | /srv/www/site/downloads/a.zip |

Example:

~~~nginx
location /manual/ {
    root /srv/www/site;
    index index.html;
    autoindex off;
}
~~~

The request **/manual/start.html** maps to **/srv/www/site/manual/start.html**.

### 5.2. alias Replaces the Location-Matched URI Portion

The **alias** directive replaces the part of the URI matching the location with another filesystem path.

~~~nginx
location /downloads/ {
    alias /srv/storage/public-downloads/;
    index index.html;
    autoindex on;
}
~~~

The request **/downloads/manual.zip** is mapped to **/srv/storage/public-downloads/manual.zip**.

Comparison:

| Configuration | Request URI | Path |
| --- | --- | --- |
| `root /srv/www/site;` | /downloads/a.zip | /srv/www/site/downloads/a.zip |
| `alias /srv/storage/files/;` in `location /downloads/` | /downloads/a.zip | /srv/storage/files/a.zip |

With `alias`, the matched **/downloads/** portion is replaced by the alias directory. Keep trailing **/** characters consistent on both the location and alias to avoid unexpected paths.

### 5.3. Do Not Replace root with alias by Guesswork

Use **root** when the filesystem structure mirrors the URI, e.g., URI **/assets/logo.svg** corresponds to **/srv/www/site/assets/logo.svg**.

Use **alias** when a public URI maps to a different directory, e.g., URI **/downloads/manual.zip** corresponds to **/mnt/releases/manual.zip**.

`alias` is declared inside a location. In regex locations, `alias` must specify the complete path and typically requires capture groups. When the URI shares the same prefix as the filesystem path, `root` is usually simpler.

## 6. Distinguishing index, autoindex, and try_files

These three mechanisms are related but solve three different problems:

| Directive | Question It Answers | Behavior |
| --- | --- | --- |
| **index** | When the URI is a directory, which default file is chosen? | Checks filenames in order and internally redirects to the first one found. |
| **autoindex** | If the directory lacks an index file, should a listing be shown? | Generates a directory listing if enabled and the request qualifies. |
| **try_files** | Among candidate paths/files, which exists? If none, what next? | Checks files/directories in order, then serves in current context, internally redirects, or returns a status code. |

### 6.1. try_files Checks Files or Directories

Example:

~~~nginx
location / {
    try_files $uri $uri/ =404;
}
~~~

Nginx checks for a file matching the URI, then checks for a matching directory because the second candidate ends with **/**. If neither exists, it returns **404**.

For an existing directory, processing may continue to the index module and autoindex according to configuration.

### 6.2. SPA Fallback

A single-page application typically uses:

~~~nginx
location / {
    try_files $uri /index.html;
}
~~~

If the URI does not point to an existing file, Nginx internally redirects to **/index.html** so the frontend router can handle it.

Not every application should include **$uri/** in the list:

~~~nginx
location / {
    try_files $uri $uri/ /index.html;
}
~~~

If a real directory exists without an index file, the **$uri/** candidate can cause Nginx to continue processing it as a directory request. With `autoindex` off, the client may receive 403 instead of the SPA fallback. Include the directory check only if the application genuinely needs directory index behavior.

### 6.3. try_files Does Not Replace index

Example:

~~~nginx
location / {
    try_files $uri $uri/ =404;
    index index.html index.htm;
    autoindex off;
}
~~~

**try_files** determines whether a URI exists as a file/directory and where to fall back if it does not. **index** selects the default file when the request targets a directory. **autoindex** decides whether to generate a listing if no index is found.

Do not use one directive expecting it to replace the functions of the other two.

## 7. Enabling and Disabling Directory Listings with autoindex

Directive:

~~~nginx
autoindex on;
~~~

Syntax:

~~~nginx
autoindex on | off;
~~~

Default value:

~~~nginx
autoindex off;
~~~

Can be declared in **http**, **server**, or **location**.

When enabled, Nginx generates a directory listing for directory requests ending in **/** if the index module finds no matching index file.

Example:

~~~nginx
location /public-files/ {
    root /srv/www/site;
    autoindex on;
}
~~~

A request **GET /public-files/**, if the directory has no configured index file, returns a directory listing.

### 7.1. autoindex on Is Not an Upload Tool or File Manager

Directory listings let clients view directory entries and access their URLs. They do not provide uploads, deletion, renaming, content editing, filesystem permission management, or per-file authorization based on application users.

It is simply a way to present a list of available content. If file management is needed, use a dedicated application with proper authentication, authorization, and auditing.

### 7.2. autoindex Is Not Recursive by Default

The listing is generated only for the requested directory. If subdirectories exist, clients can open them with separate requests. Nginx does not automatically build a recursive tree of all directory contents.

### 7.3. autoindex off Does Not Make Files Private

Disabling directory listings only prevents Nginx from generating directory index pages. If a client knows the exact URL of a public file, Nginx can still serve that file.

For example:

~~~nginx
location /downloads/ {
    autoindex off;
}
~~~

does not mean requests to **/downloads/manual.zip** are forbidden. If the file exists and no access rule blocks it, direct requests can still be served.

To protect data, configure access control for both the listing and all child file URLs.

## 8. Directory Listing Formats

Nginx supports the directive:

~~~nginx
autoindex_format html;
~~~

Formats:

| Format | Purpose |
| --- | --- |
| **html** | HTML listing viewable in a browser; the default. |
| **xml** | XML listing for processing or transformation by other systems. |
| **json** | JSON listing for clients/APIs. |
| **jsonp** | JSONP with a callback specified via query argument. |

The **autoindex_format** directive has been available since **Nginx 1.7.9**.

**ngx_http_autoindex_module** is usually built with Nginx, though it can be excluded from the binary via **--without-http_autoindex_module**. If the configuration reports **unknown directive autoindex**, check **nginx -V** and the running package/module; do not confuse a missing module with placing the directive in the wrong context.

Example:

~~~nginx
location /artifact-index/ {
    root /srv/www/site;
    autoindex on;
    autoindex_format json;
}
~~~

When a client accesses a directory without an index, Nginx returns the directory listing in JSON.

### 8.1. JSON Does Not Turn autoindex Into a File Management API

JSON only changes the representation format of the listing. It does not add authentication, pagination, filtering, search, upload, or per-record permissions.

If an application consumes a JSON listing, access control must still be enforced at the location and filesystem layers. Do not let filename, file size, or modification time metadata become an information leak.

### 8.2. JSONP and Callbacks

When using **jsonp**, the callback name is taken from the **callback** query argument. If `callback` is missing or empty, Nginx falls back to JSON.

JSONP is a legacy script-callback mechanism. For new applications, plain JSON is usually easier to control. Enable JSONP only for specific compatibility needs after evaluating how callbacks are handled.

## 9. Adjusting File Size and Time Display

Two additional directives affect only HTML listings.

### 9.1. autoindex_exact_size

~~~nginx
autoindex_exact_size on;
~~~

- Default: **on**.
- **on:** displays exact file sizes in bytes.
- **off:** rounds file sizes to KB, MB, or GB.

Example:

~~~nginx
location /downloads/ {
    autoindex on;
    autoindex_exact_size off;
}
~~~

When a listing has many large files, rounded sizes can be easier to read. If exact byte sizes are needed, keep the default or use a dedicated inventory tool.

### 9.2. autoindex_localtime

~~~nginx
autoindex_localtime off;
~~~

- Default: **off**.
- **off:** timestamps in HTML listings are shown in UTC.
- **on:** timestamps are shown in the Nginx host's local timezone.

Example:

~~~nginx
location /downloads/ {
    autoindex on;
    autoindex_localtime on;
}
~~~

If multiple servers across different timezones serve content, UTC keeps comparisons consistent. If operators work in a single local region, local time can be easier to read.

These two directives do not alter actual filesystem metadata; they only adjust how HTML listings present information.

## 10. Controlling Access to Directory Listings

Directory listings can expose filenames and directories, content organization, build or release names, modification times, file sizes, temporary files, backups, or unpublished documents.

Therefore, enable `autoindex` only for directories approved to be public or already protected by an access policy.

### 10.1. Protecting with HTTP Basic Authentication

Example:

~~~nginx
location /private-downloads/ {
    alias /srv/storage/private-downloads/;

    autoindex on;
    autoindex_format html;

    auth_basic "Private downloads";
    auth_basic_user_file /etc/nginx/htpasswd;
}
~~~

Nginx prompts for a username/password when clients access the directory listing and files within the same location.

The **htpasswd** file stores usernames and hashed/encrypted passwords in a supported format. Generate the file using an appropriate tool such as **htpasswd** from Apache HTTP Server utilities; choose a strong hash algorithm supported by your OS and Nginx.

HTTP Basic Authentication only Base64-encodes credentials in the header; it does not encrypt the transport itself. **Always use HTTPS** when transmitting Basic Authentication over untrusted networks.

### 10.2. Restricting by IP Address

You can allow only an internal network:

~~~nginx
location /internal-files/ {
    alias /srv/storage/internal-files/;

    autoindex on;

    allow 10.20.0.0/16;
    allow 192.0.2.15;
    deny all;
}
~~~

Nginx evaluates `allow`/`deny` rules in order and stops at the first match. In this example:

- Clients in **10.20.0.0/16** are allowed.
- Clients with IP **192.0.2.15** are allowed.
- All other clients are denied.

Ensure Nginx sees the true client IP. If sitting behind a load balancer, **$remote_addr** may be the proxy's IP; configure Real IP / trusted proxy settings only after defining the trust boundary.

### 10.3. Combining IP and Password

By default, access modules require all configured mechanisms to allow access. Example:

~~~nginx
location /restricted/ {
    alias /srv/storage/restricted/;

    autoindex on;

    allow 10.20.0.0/16;
    deny all;

    auth_basic "Restricted files";
    auth_basic_user_file /etc/nginx/htpasswd;
}
~~~

With this configuration, requests must pass both the IP restriction and Basic Authentication.

If **either** mechanism should suffice, Nginx offers the **satisfy any** directive. Use it intentionally because it changes access logic:

~~~nginx
location /restricted/ {
    satisfy any;

    allow 10.20.0.0/16;
    deny all;

    auth_basic "Restricted files";
    auth_basic_user_file /etc/nginx/htpasswd;

    autoindex on;
}
~~~

In this example, clients from the allowlisted network are permitted by IP; clients outside the network must pass password authentication. Test both cases before deployment.

### 10.4. Protecting Both the Listing and Child Files

If you protect only the directory URL while another location serves child files without the same access control, users can bypass the listing page and request the file URL directly.

Example URLs to test:

~~~text
/private-downloads/
/private-downloads/manual.zip
/private-downloads/releases/
/private-downloads/releases/build.tar.gz
~~~

Do not treat a directory listing as a security boundary. Every request for content must be authorized independently according to the actual location and access policy.

## 11. Hiding Sensitive Files and Non-Public Content

A directory listing can accidentally expose:

- **.env**
- **.git/**
- **.svn/**
- **backup.zip**
- **database.sql**
- **config.old**
- **debug.log**
- **dump.sql**
- **credentials.txt**

A rule can block URIs containing a dot-prefixed segment, except intentionally allowed well-known paths:

~~~nginx
location ~ /\.(?!well-known(?:/|$)) {
    deny all;
}
~~~

This is a URI-level protection layer. Check it alongside all prefix and regex locations on the website. A prefix location with the **^~** modifier can prevent subsequent regex locations from being evaluated; therefore, you cannot assume the dotfile rule always applies when priority locations exist.

Safer practices include:

- Keep secrets, backups, and repository metadata out of the document root.
- Store private data in directories outside the web root.
- Use an allowlist of servable file types if needed.
- Protect file-serving locations with auth/allow/deny.
- Test direct file URLs, not just directory listings.

### 11.1. Disabling autoindex Does Not Remove Content from the Web Root

If a directory contains **.env** with `autoindex off`, users can still request **/.env** directly. Disabling listings does not block file requests if location rules and filesystem permissions allow them.

Do not use `autoindex off` as a way to hide sensitive data. Unauthorized data must be placed outside the document root or blocked by access policy.

### 11.2. Worker Process Filesystem Permissions

The Nginx worker needs appropriate permissions to read files and traverse directories:

- Needs **read** permission on files to send contents.
- Needs **execute/search** permission on every parent directory to traverse the path.
- To generate directory listings, the worker typically needs read and execute permissions on the directory.
- Do not grant write permission to the Nginx worker if only static content delivery is required.

If Nginx returns 403 even though the file exists, check owner/group, mode, ACLs, parent directory permissions, and SELinux/AppArmor if enabled.

### 11.3. Symlinks and Limitations of disable_symlinks

The **disable_symlinks** directive can control opening paths containing symbolic links on supported operating systems. However, Nginx documentation notes that the autoindex module currently **ignores disable_symlinks**.

Therefore, if directory listings operate over a tree containing symlinks, do not rely on this directive to guarantee listings will not traverse symlinks. Control the filesystem tree, ownership, storage layout, and publicly exposed paths directly.

## 12. Sample Configuration: Static Website Using Index Only

A public website generally does not need directory listings.

~~~nginx
server {
    listen 8080;
    server_name static.example.test;

    root /srv/www/static-site;
    index index.html index.htm;

    location / {
        autoindex off;
        try_files $uri $uri/ =404;
    }

    location ~ /\.(?!well-known(?:/|$)) {
        deny all;
    }
}
~~~

Expected results:

| Request | Result |
| --- | --- |
| `/` | Returns `index.html` if it exists. |
| `/about/` | Returns the index file of the `about` directory if it exists. |
| `/assets/logo.svg` | Returns the file if it exists. |
| `/missing.html` | 404 if it does not exist. |
| `/empty-directory/` | 403 if the directory exists without an index and `autoindex` is off. |
| `/.env` | Denied by the dotfile location. |

This is a starter configuration. If PHP/FastCGI, upstreams, auth, or other regex locations exist, re-evaluate location matching and internal redirects.

## 13. Sample Configuration: Protected Download Directory

An internal document repository can use `alias` to map a public URL to a dedicated storage directory.

~~~nginx
server {
    listen 443 ssl;
    server_name files.example.com;

    ssl_certificate /etc/nginx/tls/files-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/files-privkey.pem;

    location /downloads/ {
        alias /srv/storage/releases/;

        index index.html;
        autoindex on;
        autoindex_format html;
        autoindex_exact_size off;
        autoindex_localtime off;

        auth_basic "Release downloads";
        auth_basic_user_file /etc/nginx/htpasswd;

        add_header Cache-Control "no-store";
    }

    location ~ /\.(?!well-known(?:/|$)) {
        deny all;
    }
}
~~~

This example:

- Enables listing only at **/downloads/**.
- Serves files from **/srv/storage/releases/**.
- If **index.html** exists, Nginx returns the index instead of a listing.
- If no index exists, Nginx generates an HTML listing.
- Both the listing and files in the location require Basic Authentication.
- Responses include **Cache-Control: no-store** to prevent unintended caching.
- Dotfile paths are blocked by a separate rule; verify location matching to ensure it is not bypassed by another prefix.

Do not enable directory listings on a directory containing arbitrary user data, unvetted uploads, or sensitive backups.

## 14. Sample Configuration: Listing Only One Public Area

If you have a public directory for downloading documents, you can enable listing specifically for it while keeping other areas off:

~~~nginx
server {
    listen 8080;
    server_name downloads.example.test;

    root /srv/www/site;
    index index.html;

    location / {
        autoindex off;
        try_files $uri $uri/ =404;
    }

    location /public-artifacts/ {
        autoindex on;
        autoindex_format html;
        autoindex_exact_size off;
        autoindex_localtime off;

        add_header Cache-Control "no-store";
    }
}
~~~

Only **/public-artifacts/** has listing enabled. Other locations do not automatically expose directory contents.

To restrict by IP:

~~~nginx
location /public-artifacts/ {
    autoindex on;

    allow 198.51.100.0/24;
    deny all;
}
~~~

The IP range in this example is a documentation-only address; replace it with the actual permitted CIDR. Do not trust client-supplied IPs in `X-Forwarded-For` unless upstream proxies are authenticated/trusted.

## 15. Logging and Diagnosing index/autoindex Requests

A basic access log:

~~~nginx
http {
    log_format static_files
        'time=$time_iso8601 '
        'remote=$remote_addr '
        'request="$request" '
        'uri="$uri" '
        'status=$status '
        'bytes=$body_bytes_sent '
        'request_time=$request_time '
        'referer="$http_referer"';

    server {
        listen 8080;
        server_name static.example.test;

        access_log /var/log/nginx/static-files.log static_files;

        root /srv/www/site;
        index index.html index.htm;
    }
}
~~~

Useful variables:

| Variable | Meaning |
| --- | --- |
| **$request** | Original request line sent by the client. |
| **$uri** | Current URI after internal processing/rewrites; may differ from the original URI. |
| **$status** | HTTP status Nginx returned to the client. |
| **$body_bytes_sent** | Number of response body bytes sent, excluding response headers. |
| **$request_time** | Request processing time. |
| **$remote_addr** | Client IP address as seen by Nginx, possibly adjusted by the Real IP module. |
| **$http_referer** | Referer sent by the client, if present. |

If the index module performs an internal redirect, **$uri** at log time may be the index file's URI, while **$request** still reflects the original request. This is a useful way to see which file a directory request resolved to.

### 15.1. Common HTTP Status Codes

| Status | Possible Situation | What to Check |
| ---: | --- | --- |
| 200 | Index file or directory listing returned successfully | Check URI, `index`, and `autoindex`. |
| 301 | Directory URI normalized with trailing `/` or configured redirect | Check `Location` header and follow-up request. |
| 304 | Client cache holds an unchanged representation | Check `ETag`/`Last-Modified` and cache policy. |
| 401 | Basic Authentication requires login or credentials failed | Check `auth_basic` and `htpasswd`. |
| 403 | Directory has no index and `autoindex` is off, or access/permission denied | Check `autoindex`, `allow`/`deny`, auth, and filesystem permissions. |
| 404 | File or directory does not exist, or `try_files` returned 404 | Check `root`/`alias` and actual path. |
| 500 | Internal error or another module/handler fault | Check the error log. |

Do not jump to the conclusion that 403 is always caused by `autoindex off`. It can also stem from a `deny` rule, Basic Authentication, file/directory permissions, SELinux, or location matching.

### 15.2. Inspecting Effective Configuration

~~~bash
# Validate syntax and referenced files.
sudo nginx -t

# Print the full configuration currently loaded by Nginx.
sudo nginx -T

# Reload after validation succeeds.
sudo nginx -s reload
~~~

Use **nginx -T** to inspect the server declaring `root`, the effective `index`, locations enabling `autoindex`, `allow`/`deny` and `auth_basic` rules, regex locations that could match after an internal redirect, and whether included files override expected settings.

Reload only after **nginx -t** passes. In containers, paths and reload commands may differ; run commands against the active serving instance.

## 16. Lab: Selecting Index Files and Enabling Controlled Directory Listings

This lab uses local Nginx and a static directory tree. The commands below assume a Linux environment with permission to create directories under **/srv/www**.

### 16.1. Prepare the Directory Tree

~~~bash
sudo mkdir -p /srv/www/site/manual
sudo mkdir -p /srv/www/site/downloads
sudo mkdir -p /srv/www/site/empty
sudo mkdir -p /srv/storage/private-downloads

printf '<h1>Home page</h1>\n' | sudo tee /srv/www/site/index.html
printf '<h1>Manual home</h1>\n' | sudo tee /srv/www/site/manual/index.html
printf 'Guide file\n' | sudo tee /srv/www/site/manual/guide.txt
printf 'Public artifact\n' | sudo tee /srv/www/site/downloads/build.txt
printf 'Private artifact\n' | sudo tee /srv/storage/private-downloads/internal.zip
~~~

Expected directory tree:

~~~text
/srv/www/site/
├── index.html
├── manual/
│   ├── index.html
│   └── guide.txt
├── downloads/
│   └── build.txt
└── empty/

/srv/storage/private-downloads/
└── internal.zip
~~~

Grant appropriate read permissions to the Nginx worker and traverse permissions on parent directories. Never use broad permissions like 777 to fix permission errors.

### 16.2. Nginx Configuration

~~~nginx
server {
    listen 127.0.0.1:8080;
    server_name localhost;

    root /srv/www/site;
    index index.html index.htm;

    location / {
        autoindex off;
        try_files $uri $uri/ =404;
    }

    location /downloads/ {
        autoindex on;
        autoindex_format html;
        autoindex_exact_size off;
        autoindex_localtime off;
    }

    location /private-downloads/ {
        alias /srv/storage/private-downloads/;

        autoindex on;
        autoindex_format html;

        auth_basic "Lab private downloads";
        auth_basic_user_file /etc/nginx/htpasswd-lab;
    }
}
~~~

In this lab:

- **/** uses the website's index.
- **/manual/** has an index and returns the manual page.
- **/downloads/** lacks an index and displays a listing.
- **/empty/** lacks an index with `autoindex off` and usually returns 403.
- **/private-downloads/** shows a listing after Basic Auth succeeds.

### 16.3. Create the Lab Password File

Use the **htpasswd** utility if Apache HTTP Server utilities are installed:

~~~bash
sudo htpasswd -c /etc/nginx/htpasswd-lab labuser
~~~

The command prompts for a password. The `htpasswd` file stores hashed passwords, not plaintext passwords. Ensure the Nginx worker can read the file while unrelated users have no read/write access.

If the environment lacks `htpasswd`, install the appropriate package for your OS or generate the file with a hash format supported by Nginx. Never use `PLAIN` or unsalted SHA-1 schemes for new passwords.

### 16.4. Verify Configuration

~~~bash
sudo nginx -t
sudo nginx -T
sudo nginx -s reload
~~~

If Nginx runs inside a container, use that container's check/reload command. Do not overwrite production config files for lab exercises.

### 16.5. Test Index Selection

~~~bash
curl -i http://127.0.0.1:8080/
curl -i http://127.0.0.1:8080/manual/
~~~

Expected results:

- **/** returns the HTML of Home page.
- **/manual/** returns the HTML of Manual home.
- No listing appears because an index file exists.

### 16.6. Test autoindex

~~~bash
curl -i http://127.0.0.1:8080/downloads/
~~~

Expected result: status 200 and an HTML listing containing **build.txt**.

Test JSON format using a separate lab location or by temporarily replacing:

~~~nginx
location /downloads/ {
    autoindex on;
    autoindex_format json;
}
~~~

After checking syntax and reloading, requests to **/downloads/** should return a JSON listing.

### 16.7. Test autoindex off

~~~bash
curl -i http://127.0.0.1:8080/empty/
~~~

Expected result: typically **403 Forbidden** because the directory exists without an index and `autoindex` is disabled.

Temporarily change to:

~~~nginx
location /empty/ {
    autoindex on;
}
~~~

After validating/reloading, requests to **/empty/** return an empty listing or a list with no files. Note the difference between an empty directory listing and a forbidden directory listing.

### 16.8. Test Basic Authentication

~~~bash
# Without credentials.
curl -i http://127.0.0.1:8080/private-downloads/

# With lab credentials.
curl -i -u labuser http://127.0.0.1:8080/private-downloads/
~~~

Expected results:

- Without valid credentials: **401 Unauthorized**.
- With valid credentials: the listing or file contents are returned.

This lab uses loopback HTTP. When testing Basic Authentication over a network, use HTTPS.

### 16.9. Test Direct Access to Child Files

~~~bash
curl -i http://127.0.0.1:8080/downloads/build.txt
curl -i http://127.0.0.1:8080/empty/
~~~

Compare:

- **autoindex off** prevents listing the directory.
- Files with direct URLs remain accessible if location rules and filesystem permissions allow it.
- File access must be controlled independently, never relying on whether users can see a listing.

### 16.10. Test Internal Redirect and Location Matching

Add a `log_format` including both **$request** and **$uri**:

~~~nginx
log_format index_lab
    'request="$request" uri="$uri" status=$status';

access_log /var/log/nginx/index-lab.log index_lab;
~~~

Call:

~~~bash
curl -i http://127.0.0.1:8080/manual/
~~~

Inspect the log. The original request is **/manual/**; the current URI at log time may be **/manual/index.html** after the internal redirect.

## 17. Troubleshooting: Common Errors

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Directory request returns 403 | No index found and `autoindex off` | Check `index`, `autoindex`, and error log. |
| Index declared yet still 403 | Wrong filename, wrong `root`/`alias`, or worker cannot read file | Check filesystem path and permissions. |
| Listing does not appear | `autoindex` not enabled, request lacks trailing `/`, or index file exists | Check URI, location, and `index` order. |
| Listing appears in unintended directories | `autoindex` enabled at `http`/`server` level or overly broad location | Use `nginx -T` to find inherited directives. |
| Index works but cache/headers are wrong | Internal redirect selected another location | Check location matching for the index file URI and log `$uri`. |
| Request `/manual` returns 301 | Nginx normalizes directory URI by adding `/` | Check `Location` header and test `/manual/`. |
| Child file accessible even though listing is off | `autoindex off` does not block direct file URLs | Add access control to the location serving files. |
| Alias returns 404 | Wrong URI-to-filesystem mapping, missing or mismatched `/` | Compute alias path after replacing prefix. |
| Root returns wrong directory | `root` appends entire URI to document root | Compare URI against filesystem path. |
| Basic Auth does not prompt | Request entered another location without `auth_basic` | Check location matching and internal redirects. |
| Basic Auth repeatedly returns 401 | Wrong username/password, unsupported hash, or Nginx cannot read file | Check `htpasswd`, error log, and file permissions. |
| Allow/deny blocks legitimate users | Nginx sees proxy IP instead of client IP | Check trusted proxy and Real IP configuration. |
| Dotfile still accessible | Regex location not selected or `^~` prefix skips regexes | Check location ordering/precedence. |
| Symlink leaks data | Autoindex module ignores `disable_symlinks` | Control filesystem and avoid symlinks pointing outside public areas. |
| Nginx reports `unknown directive autoindex` | Build lacks autoindex module | Check `nginx -V` and package/modules. |
| JSON listing does not work | Version older than 1.7.9 or missing module | Check version and `autoindex_format`. |
| SPA route returns 403 instead of `index.html` | `try_files` found a directory via `$uri/` then entered directory handling | Consider omitting `$uri/` if routes do not need directory semantics. |
| PHP index file returns wrong content | Internal redirect did not enter the right PHP handler | Check PHP/FastCGI location and ensure source code is never served. |

### Diagnostic Workflow

1. Record the exact URI, including any trailing **/**.
2. Check the selected virtual server and location.
3. Check **root** or **alias** to determine the filesystem path.
4. Check the **index** list in exact order.
5. Check whether the index file exists and whether the worker can read it.
6. If an index exists, trace the internal redirect and the location for the file URI.
7. If no index exists, check **autoindex on/off**.
8. Verify access controls apply to both listings and direct file URLs.
9. Correlate 403/404/401 with error logs and access logs.
10. Check dotfiles, symlinks, backup files, and parent directory permissions.
11. Run **nginx -t** and **nginx -T** to confirm the effective configuration.
12. After fixing, test directory URLs, direct index URLs, and child file URLs.

## 18. Checklist Before Enabling Directory Listings in Production

### Content

- Enable listings only on approved directories.
- Ensure no secrets, backups, dumps, logs, or temporary files exist in the directory tree.
- Decide whether an index file or a listing is the intended behavior.
- Check subdirectories and contents users could navigate into next.
- Choose HTML/JSON/XML based on actual requirements.

### Access Control

- Define who is permitted to view listings.
- Define who is permitted to download each file.
- Use HTTPS with Basic Authentication.
- Verify `allow`/`deny` and trusted proxies.
- Verify internal redirects do not drop access policies.
- Never treat `autoindex off` as a file protection mechanism.

### Filesystem

- Nginx workers have only the read/traverse permissions required.
- Private data resides outside the document root whenever possible.
- Check symbolic links and ownership.
- Do not grant write permissions to workers unless needed.
- Check for backup files and dotfiles.

### Operations

- Log request URI, status, and timing appropriately.
- Avoid logging sensitive data in filenames or query strings unnecessarily.
- Confirm cache policies for directory listings and private content.
- Monitor unusual spikes in 401/403/404 responses.
- Test after every change to `location`/`index`/`auth`.

## 19. Practice Exercises and Self-Check Questions

### Exercise 1. Selecting Index by Order

A directory contains three files: **index.htm**, **index.html**, **default.html**. Write a configuration so Nginx prioritizes **index.html**, then **index.htm**, and finally **default.html**. Explain the result if all three exist.

### Exercise 2. Finding the Cause of 403

A request to **/manual/** returns 403. Create a checklist:

- Does the directory exist?
- Which index files are configured?
- Does the index file exist and can the worker read it?
- Is `autoindex` enabled?
- Is `allow`/`deny` or auth blocking it?
- Where does `root`/`alias` map to?

### Exercise 3. Comparing root and alias

For the request **/downloads/file.zip**, calculate the filesystem path in two cases:

1. **root /srv/www/site;**
2. **location /downloads/** using **alias /srv/files/**.

Explain why the two resulting paths differ.

### Exercise 4. Protecting a Directory Listing

A release directory contains both public and internal files. Propose a filesystem and location layout so only authorized users can view internal listings or download internal files. Explain why turning off `autoindex` is insufficient.

### Exercise 5. Internal Redirect

A request **/docs/** finds **index.html**. Describe which URI the internal redirect targets and why Nginx must select a matching location again. State the risk if the new location lacks the same access controls.

### Exercise 6. SPA Fallback

An SPA uses:

~~~nginx
try_files $uri $uri/ /index.html;
~~~

An actual directory exists without an index. Explain why the request may enter directory processing instead of falling back. Write an appropriate alternative when the application does not need directory checking.

### Exercise 7. JSON autoindex

Write a configuration so **/artifacts/** returns a JSON listing, rounds file sizes in HTML if switched back to HTML later, and uses UTC timestamps. State explicitly which directives affect only HTML.

### Exercise 8. IP-Based Access Control

A directory listing is intended only for the **10.20.0.0/16** network and one admin IP **192.0.2.10**. Write `allow`/`deny` in the proper order and explain the first-match rule.

### Exercise 9. Hidden Files and Symlinks

A listed directory contains **.env**, **backup.sql**, and a symlink to a directory outside the document root. Explain the layers of control needed. Why not rely solely on `autoindex off` or `disable_symlinks`?

### Self-Check Questions

1. What is the default value of the `index` directive?
2. In what order does Nginx check multiple index filenames?
3. Requests ending with what character are processed by the index module?
4. Does finding an index file trigger an internal redirect?
5. How does an internal redirect differ from an HTTP 301/302?
6. Why should you check the location matching the post-redirect index URI?
7. Is `autoindex` enabled or disabled by default?
8. When does `autoindex` generate a directory listing?
9. Does `autoindex off` block direct file URLs?
10. What formats does `autoindex_format` support?
11. Which format do `autoindex_exact_size` and `autoindex_localtime` affect?
12. How does `root` join a URI onto a path?
13. Which part of a URI does `alias` replace?
14. How can `try_files` test for a directory?
15. Why can adding `$uri/` to an SPA fallback cause unintended behavior?
16. Why must both listings and child file URLs be protected?
17. Does Basic Authentication encrypt credentials in transit?
18. In what order are `allow`/`deny` rules evaluated?
19. Why might Nginx see the load balancer's IP instead of the client's?
20. Why is the fact that the autoindex module ignores `disable_symlinks` important to note?
21. Which filesystem permissions are needed to read a file vs. list a directory?
22. Which scenarios commonly lead to 403, 404, and 401?

## 20. Key Takeaways to Remember

- **index** chooses the default file for directory requests ending with **/**. Nginx checks names in declared order; the default is **index.html**.
- When an index file is found, Nginx performs an **internal redirect** to that file's URI and may select another location to process it.
- **autoindex** generates a directory listing when no index is found and it is enabled. The default value is **off**.
- **autoindex_format** supports HTML, XML, JSON, and JSONP starting in Nginx 1.7.9.
- **autoindex_exact_size** and **autoindex_localtime** only adjust how HTML listings display file sizes and timestamps.
- **root** appends the URI to the document root; **alias** replaces the location-matched URI portion with another path.
- **try_files** checks candidate files/directories and falls back; it does not replace selecting an index or generating listings.
- Turning off `autoindex` disables only directory listings. Direct file URLs remain accessible if access policies permit.
- Protect listings and child files using auth, allow/deny, filesystem permissions, and appropriate storage layout.
- Never place secrets, backups, database dumps, or repository metadata in public areas.
- Inspect symlinks because the autoindex module currently ignores `disable_symlinks`.
- Use **nginx -t**, **nginx -T**, `curl`, and logs to verify locations, internal redirects, filesystem paths, and HTTP status codes.

### Official References

- Nginx — Index module: https://nginx.org/en/docs/http/ngx_http_index_module.html
- Nginx — Autoindex module: https://nginx.org/en/docs/http/ngx_http_autoindex_module.html
- Nginx — Core module (root, alias, try_files, disable_symlinks): https://nginx.org/en/docs/http/ngx_http_core_module.html
- Nginx — How nginx processes a request: https://nginx.org/en/docs/http/request_processing.html
- Nginx — HTTP access module: https://nginx.org/en/docs/http/ngx_http_access_module.html
- Nginx — HTTP Basic Authentication module: https://nginx.org/en/docs/http/ngx_http_auth_basic_module.html
- Nginx — Building nginx from sources: https://nginx.org/en/docs/configure.html

Filesystem paths, hostnames, IPs, and accounts in examples are illustrative only. When deploying, verify against your actual configuration, Nginx worker permissions, location ordering, and the security policy of exposed directories.
