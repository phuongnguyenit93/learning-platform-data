# MIME Types, Charsets, and the Content-Type Header

## 1. Why Do MIME Types and Charsets Matter When Serving Static Content?

Nginx can send the exact same file bytes to a browser, yet how the browser handles the response depends on the accompanying metadata. An `index.html` file must be identified as HTML; CSS files must be identified as stylesheets; JavaScript must carry an appropriate media type; images, fonts, JSON, and downloadable files also require accurate type declarations.

If Nginx serves HTML content with `Content-Type: text/plain`, the browser may display raw source text instead of rendering the page. If CSS or JavaScript is returned with the wrong type while `X-Content-Type-Options: nosniff` is enabled, the browser can block the resource. If Vietnamese text bytes are saved as UTF-8 while the response declares another charset, characters can render garbled.

```mermaid
flowchart LR
    F["File on disk<br/>.html / .css / .js / .png"]
    N["Nginx HTTP module<br/>types + default_type"]
    H["HTTP response<br/>Content-Type"]
    C["Browser / client<br/>interprets representation"]
    F --> N --> H --> C
    CS["Charset module<br/>charset / charset_types"]
    CS --> H
    S["Security header<br/>X-Content-Type-Options: nosniff"]
    S --> H
```

Nginx normally infers media types from the **filename extension** using the `types` table loaded from `mime.types`. The `charset` directive can append a charset parameter to `Content-Type` and, when source and target charsets are configured appropriately, convert between certain text encodings. The `X-Content-Type-Options: nosniff` header instructs browsers to respect the declared type in contexts specified by browser standards.

This lesson belongs to the **Static Content** chapter of the **NETWORK_PROXY_NGINX** module. The module practices using Nginx as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS; extending into caching, WebSocket, gRPC, access control, rate limiting, logging, and troubleshooting errors in front of backends.

**Learning objectives:**

- Explain MIME types/media types, charsets, and `Content-Type`.
- Configure Nginx extension mapping using `types` and `mime.types`.
- Choose an appropriate `default_type` when no mapping matches.
- Add UTF-8 charset to text content types and understand the conversion limits of the charset module.
- Protect responses with `X-Content-Type-Options: nosniff`.
- Inspect response headers and actual file bytes using `curl`, browser DevTools, and OS utilities.

## 2. What Is a MIME Type (Media Type)?

MIME type is the common name for **media type** in HTTP. A media type describes the data format and how clients should interpret the received representation.

General structure:

```text
type/subtype
```

Examples:

- `text/html`: HTML document.
- `text/css`: CSS stylesheet.
- `text/javascript`: JavaScript.
- `application/json`: JSON data.
- `image/svg+xml`: SVG vector image.
- `image/png`: PNG image.
- `application/pdf`: PDF document.
- `application/octet-stream`: generic binary data.

A media type may carry parameters after a semicolon. Example:

```http
Content-Type: text/html; charset=utf-8
```

In this example, `text/html` is the media type and `charset=utf-8` is a parameter indicating the character encoding of the text representation.

Type/subtype names are case-insensitive in HTTP syntax. In practice, use lowercase consistently for readable logs and configs.

### MIME Types Are Not Determined by File Contents Alone

When serving static files, Nginx looks up the filename extension—such as `.css`, `.svg`, or `.pdf`—in its mapping table. It does not inspect every file's magic bytes to guess its format. Therefore:

- Renaming `malware.txt` to `photo.png` does not turn the inner bytes into a PNG image.
- A file with the wrong extension may be sent with the wrong `Content-Type`.
- An extension absent from the `types` table falls back to `default_type`.
- For user-uploaded content, validate the actual format and storage policy in the application; never trust client-provided filenames.

MIME type is descriptive metadata, not proof that the payload is safe or well-formed.

## 3. Content-Type in HTTP Responses

The `Content-Type` header describes the media type of the representation sent in the response. Browsers use it to decide how to interpret the payload within the request's context and browser security policies.

Example:

```http
HTTP/1.1 200 OK
Content-Type: text/css; charset=utf-8
Content-Length: 2480

body { font-family: sans-serif; }
```

For static files, Nginx generates `Content-Type` from the extension mapping and charset configuration. When reverse-proxying to a backend, the backend usually sets the response `Content-Type`; Nginx forwards that header unless configured to modify/hide/override it.

### Accept and Content-Type Answer Two Different Questions

| Header | Direction | Meaning |
| --- | --- | --- |
| `Accept` | Client → server | Which media types the client can handle or prefers |
| `Content-Type` | Server → client | Which media type the current response representation actually has |
| `Content-Encoding` | Server → client | Which content coding was applied, e.g., `gzip` |
| `Content-Disposition` | Server → client | Hint to display inline or download as an attachment |

For example, a client sending `Accept: application/json` does not mean Nginx will automatically convert an HTML file into JSON. Nginx needs explicit content negotiation configuration or the application must pick the right representation. `Content-Type` describes the actual body being sent.

### Content-Type Differs from Content-Encoding

Suppose the server sends a gzip-compressed JavaScript file:

```http
Content-Type: text/javascript
Content-Encoding: gzip
```

`Content-Type` still describes JavaScript. `Content-Encoding` tells the client it must decompress gzip to obtain the representation of that media type. Compression does not change the underlying MIME type.

Never use `Content-Type: gzip` in place of `Content-Encoding: gzip`. Nor should `Content-Encoding` be confused with `Transfer-Encoding`, which relates to HTTP/1.1 message framing.

### A Response Should Have One Consistent Content-Type

Do not emit multiple conflicting `Content-Type` headers on the same response. Multiple `Content-Type` values cause inconsistent client handling and compatibility/security issues. For static files, let `types`, `default_type`, and the charset module generate the header; do not add a second `Content-Type` via `add_header`.

## 4. Common Media Types for Static Content

The table below lists common mappings. The `mime.types` file installed with Nginx can vary by version and package; inspect actual responses rather than assuming every system has an identical list.

| Extension | Common Media Type | Notes |
| --- | --- | --- |
| `.html`, `.htm` | `text/html` | HTML document |
| `.css` | `text/css` | Stylesheet |
| `.js`, `.mjs` | `text/javascript` | JavaScript; `.mjs` typically denotes ES module |
| `.txt` | `text/plain` | Plain text |
| `.xml` | `application/xml` | XML |
| `.json` | `application/json` | JSON; inter-system exchange uses UTF-8 |
| `.svg` | `image/svg+xml` | SVG is an XML-based format |
| `.png` | `image/png` | PNG image |
| `.jpg`, `.jpeg` | `image/jpeg` | JPEG image |
| `.gif` | `image/gif` | GIF image |
| `.webp` | `image/webp` | WebP image |
| `.ico` | `image/vnd.microsoft.icon` | Icon |
| `.pdf` | `application/pdf` | PDF |
| `.wasm` | `application/wasm` | WebAssembly |
| `.woff2` | `font/woff2` | Web font |
| `.mp4` | `video/mp4` | MP4 video |
| `.mp3` | `audio/mpeg` | MPEG audio |
| `.bin` | `application/octet-stream` | Generic binary data |

### Specific Note on JavaScript

RFC 9239 defines `text/javascript` as the current JavaScript media type; `application/javascript` is a legacy alias marked obsolete in the registry. Many OS `mime.types` files still retain the older mapping for compatibility.

When standardizing mappings, inspect the package's `mime.types` file and response headers. Do not add a small `types {}` block at `http` or `server` just to change `.js`, because a `types` directive in a child scope replaces the inherited mapping table for that scope. To adjust only JavaScript, create a dedicated location matching only `.js`/`.mjs`:

```nginx
location ~* \.(?:js|mjs)$ {
    types {
        text/javascript js mjs;
    }
}
```

This location serves only JavaScript, so the narrow mapping table does not affect other extensions. In real configurations, verify `location` ordering and precedence to ensure JavaScript requests actually enter this location.

## 5. How Nginx Maps Extensions Using types and mime.types

The `types` directive belongs to the HTTP core module and can be used in `http`, `server`, and `location`. It maps filename extensions to response MIME types. Extension matching is case-insensitive.

Example:

```nginx
http {
    types {
        text/html       html htm;
        text/css        css;
        text/javascript js mjs;
        application/json json;
        image/svg+xml   svg;
        image/png       png;
        image/jpeg      jpg jpeg;
        application/pdf pdf;
    }
}
```

One media type can map to multiple extensions. For instance, `image/jpeg jpg jpeg;` applies to both `.jpg` and `.jpeg`.

In practice, you do not need to maintain the entire MIME list manually. Nginx ships a pre-built `mime.types` file with a comprehensive mapping table. Common setup:

```nginx
http {
    include /etc/nginx/mime.types;
    default_type application/octet-stream;

    # server blocks...
}
```

The path to `mime.types` depends on the OS and package. Some installations use `conf/mime.types` relative to the Nginx prefix; locate the file installed by your package and avoid duplicate includes if the main config already loads it.

### Inheritance Rules for types

If `types` is not declared at the current level, the mapping from the parent level is inherited. When defining a new `types {}` inside `server` or `location`, do not assume Nginx merges individual lines with the parent's entire table. A narrow table in a child block causes all other extensions to fall back to `default_type` within that scope.

Therefore:

- Load the full `mime.types` table at the `http` level for most static files.
- Use a narrow `types {}` only in a location with a strictly scoped file set.
- If modifying the site-wide MIME table, maintain one complete mapping file and verify all responses after changes.

### types_hash_max_size and types_hash_bucket_size

Nginx stores mappings in a hash table. These two directives tune hash table sizing:

```nginx
http {
    types_hash_max_size 2048;
    types_hash_bucket_size 128;

    include /etc/nginx/mime.types;
}
```

Increase these values only when Nginx emits a warning about types hash size or the mapping table is genuinely large. They do not fix incorrect MIME mappings and do not need to be raised by default for every site.

## 6. default_type: Handling Unmapped Extensions

When an extension is not declared in `types`, Nginx uses `default_type`. Per Nginx documentation, the built-in default is `text/plain`; many static-site configurations set `application/octet-stream` to treat unrecognized files as generic binary data.

Example:

```nginx
http {
    include /etc/nginx/mime.types;
    default_type application/octet-stream;

    server {
        listen 8080;
        server_name _;
        root /srv/www/public;
    }
}
```

If a request hits `/assets/unknown.data` and `.data` has no mapping, the response uses `application/octet-stream`.

### default_type Does Not Override Specific Mappings

When `.css` is mapped to `text/css`, Nginx still returns `text/css`; `default_type` is purely the fallback when no MIME mapping applies.

Never set an entire static site to `default_type text/html;`. Images, CSS, JavaScript, and downloadable files could be tagged with the wrong `Content-Type`.

### Forcing a Download Directory to Binary

Sometimes every file in a location should be sent as binary regardless of extension:

```nginx
location /download/ {
    types { }
    default_type application/octet-stream;
    add_header Content-Disposition "attachment";
}
```

An empty `types { }` disables extension mapping in this location; `default_type` applies to files served there. `Content-Disposition: attachment` hints to clients to download the file instead of rendering it inline. Both mechanisms have distinct roles: `Content-Type` describes the data format, while `Content-Disposition` suggests presentation.

Use this override only on explicit download endpoints. Never apply it to `/assets/`, because browsers require accurate MIME types to load CSS, JavaScript, fonts, and images.

## 7. Charset and Character Encoding

Charset describes how bytes in a text representation map to characters. UTF-8 is the standard choice for HTML, CSS, JavaScript, XML, and modern text data.

Distinguish:

- **Media type:** is the payload HTML, CSS, JavaScript, JSON, or XML?
- **Charset:** which character encoding are the text bytes encoded in?
- **Content-Encoding:** has the representation been compressed/transformed such as `gzip` or `br`?

For instance, `text/html; charset=utf-8` describes HTML with UTF-8 text bytes. JSON exchanged between systems must use UTF-8 per RFC 8259; the `application/json` media type does not define a `charset` parameter. Thus, there is no need to force `charset=utf-8` onto JSON's `Content-Type`.

### Ensuring Actual Bytes and Metadata Agree

For Vietnamese HTML, align all three layers:

1. The file is saved as UTF-8.
2. The HTTP response sends `Content-Type: text/html; charset=utf-8`.
3. The HTML document includes `<meta charset="utf-8">` near the top of `<head>`.

HTML `<meta charset>` does not replace configuring the HTTP response header. For other static assets, verify actual file bytes and the corresponding media type. Only attach charset when the representation is an appropriate text type.

You cannot fix a file saved in the wrong encoding merely by adding `charset utf-8;` in Nginx. When source bytes are not UTF-8, determine the source encoding and convert the file during build/deploy or configure explicit conversion intentionally.

## 8. Configuring charset and charset_types in Nginx

`ngx_http_charset_module` adds a charset to the response `Content-Type` and, when source and destination charsets are configured appropriately, converts content from one charset to another.

Basic directive:

```nginx
server {
    charset utf-8;
}
```

`charset` defaults to `off`. Setting `charset utf-8;` causes Nginx to append `charset=utf-8` to `Content-Type` for responses processed by the charset module.

However, the module does not apply to every MIME type. `charset_types` specifies which media types are processed in addition to `text/html`.

Nginx's default list comprises:

- `text/html`
- `text/xml`
- `text/plain`
- `text/vnd.wap.wml`
- `application/javascript`
- `application/rss+xml`

If a site uses `text/css`, `text/javascript`, or `application/xml`, review the default list and add the needed types. Example:

```nginx
http {
    charset utf-8;
    charset_types
        text/html
        text/css
        text/plain
        text/javascript
        application/xml
        image/svg+xml;
}
```

The special value `*` matches every MIME type. Do not use `charset_types *;` site-wide because images, fonts, PDFs, and binary data are not text requiring a charset.

**Do not add `application/json` solely to force `charset=utf-8`.** Inter-system JSON already requires UTF-8 per RFC 8259; the `application/json` media type defines no charset parameter. For valid UTF-8 JSON, generate JSON files with UTF-8 bytes and keep `Content-Type: application/json`.

### charset Does Not Automatically Convert Every Encoding to UTF-8

`charset utf-8;` alone may only add charset metadata. Byte conversion requires knowing the source charset via `source_charset` and having an appropriate conversion table.

Example where source files are Windows-1251 and should be sent as UTF-8:

```nginx
location /legacy/ {
    charset utf-8;
    source_charset windows-1251;
}
```

In this setup, Nginx knows the source is Windows-1251 and target is UTF-8, so it can convert if the module has the matching conversion table. For new content, normalizing files to UTF-8 at build/deploy without runtime conversion is much more durable.

### source_charset, override_charset, and charset_map Directives

- `source_charset`: declares the response's source charset. If it differs from the target charset set by `charset`, Nginx converts when a matching table is present.
- `override_charset`: defaults to `off`; controls whether responses from upstream/FastCGI/uwsgi/SCGI/gRPC that already carry a charset in `Content-Type` get converted. When enabled, the incoming response's charset acts as the source charset.
- `charset_map`: defines a character code mapping table between two charsets.

Example conversion table:

```nginx
http {
    charset_map koi8-r utf-8 {
        C0 D18E;
        C1 D0B0;
        # A complete table must include the remaining mappings.
    }
}
```

This is a syntax illustration only, not a complete conversion table. Do not invent a partial table with a few characters and assume an entire language converts accurately. Missing mappings cause Nginx to apply character substitution rules, risking data loss.

Important limitations of the charset module:

- Conversion works one-way from server to client.
- Supports conversion between single-byte charsets and between a single-byte charset and UTF-8.
- Not a universal converter for arbitrary encodings.
- Never use it on binary data or source files with unknown encoding.

If an upstream already returns `Content-Type` with a charset, check `override_charset` before expecting Nginx to convert it. Never change charset metadata without converting the underlying bytes accordingly; doing so corrupts how clients decode content.

## 9. Content-Type, Charset, and Security Headers

Nginx generates `Content-Type` for static files from the MIME table. The charset module may append a charset parameter for selected types. Therefore, do not add a duplicate header via `add_header Content-Type ...;`.

Example configuration with a MIME-sniffing protection header:

```nginx
server {
    listen 8080;
    server_name static.example.test;
    root /srv/www/public;

    add_header X-Content-Type-Options nosniff always;
}
```

`X-Content-Type-Options: nosniff` tells browsers not to guess MIME types in specified contexts. For scripts and stylesheets, browsers block loading when the media type is inappropriate. This header reduces risk when handling user-uploaded files or files with mismatched extensions/`Content-Type`.

**nosniff does not fix a wrong MIME type.** If a JavaScript file is served as `text/plain`, enabling `nosniff` causes the browser to block the script; fix the mapping to serve `text/javascript`. Fix MIME types first, then use `nosniff` as a defensive layer.

### add_header Inheritance Rules

By default, parent-level `add_header` directives are inherited only if the child level defines no `add_header` directives of its own. For example, a location adding `Cache-Control` will drop `X-Content-Type-Options` declared at the `server` level.

A safe practice is repeating security headers in locations that declare their own headers:

```nginx
server {
    add_header X-Content-Type-Options nosniff always;

    location /assets/ {
        add_header X-Content-Type-Options nosniff always;
        add_header Cache-Control "public, max-age=31536000, immutable";
    }
}
```

Since Nginx 1.29.3, the `add_header_inherit` directive adjusts inheritance rules; the `merge` parameter merges headers from parent and child scopes. When deploying across multiple Nginx versions, check version compatibility before using newer directives. Never assume older versions support new directives.

### When Should Content-Disposition Be Used?

`Content-Disposition: attachment` prompts browsers to download the response. It is often paired with `application/octet-stream` for generic downloads, though it does not replace `Content-Type`.

For user-uploaded files, consider serving from a separate hostname, using an appropriate `Content-Type` or `octet-stream`, setting `X-Content-Type-Options: nosniff`, and setting `Content-Disposition: attachment` when appropriate. Never assume renaming extensions or adding `attachment` alone makes untrusted content safe.

## 10. Sample Configuration for a Static Site

The following example loads the standard MIME table, chooses binary as the fallback type, adds UTF-8 charset for needed text types, and enables `nosniff`.

```nginx
http {
    include /etc/nginx/mime.types;
    default_type application/octet-stream;

    charset utf-8;
    charset_types
        text/html
        text/css
        text/plain
        text/javascript
        application/javascript
        application/xml
        image/svg+xml;

    server {
        listen 127.0.0.1:8080;
        server_name static.example.test;
        root /srv/www/public;

        add_header X-Content-Type-Options nosniff always;

        location / {
            try_files $uri =404;
        }

        location /download/ {
            types { }
            default_type application/octet-stream;

            # Location defines its own add_header, so repeat the security header.
            add_header X-Content-Type-Options nosniff always;
            add_header Content-Disposition "attachment";
        }
    }
}
```

Explanation:

- `include /etc/nginx/mime.types;` loads extension → media type mappings. Adjust path per package.
- `default_type application/octet-stream;` applies to unmapped extensions.
- `charset utf-8;` appends UTF-8 charset to responses processed by the charset module.
- `charset_types` lists text types to process. Includes `application/javascript` for compatibility with older `mime.types` tables that still use this alias for JS files.
- `X-Content-Type-Options nosniff always` enables MIME-sniffing protection even on error responses.
- `try_files $uri =404;` serves only existing files and returns 404 when missing.
- `types { }` inside `/download/` disables extension mapping for that location; `default_type` becomes the fallback type for files served there.
- `Content-Disposition: attachment` hints download behavior. This header does not replace MIME type.

In an existing system that already has `http {}`, integrate these directives into the existing context rather than creating a second `http` block. Do not include `mime.types` twice if the main configuration already loads it.

## 11. Lab: Verifying MIME Types and Charsets with Nginx

This lab uses Nginx serving files on loopback so learners can inspect exact response headers and bodies. Commands below use Linux shell; if running Nginx in a container, adjust file paths and service commands accordingly.

### Step 1 — Create the Directory Tree and Test Files

```bash
sudo mkdir -p /srv/mime-lab/public/download

sudo tee /srv/mime-lab/public/index.html >/dev/null <<'EOF'
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>MIME and charset lab</title>
  <link rel="stylesheet" href="/style.css">
</head>
<body>
  <h1>Xin chào Việt Nam</h1>
  <p>Testing Content-Type and UTF-8.</p>
  <script src="/app.js"></script>
</body>
</html>
EOF

sudo tee /srv/mime-lab/public/style.css >/dev/null <<'EOF'
body { font-family: sans-serif; }
h1 { color: navy; }
EOF

sudo tee /srv/mime-lab/public/app.js >/dev/null <<'EOF'
console.log("Xin chào từ JavaScript");
EOF

sudo tee /srv/mime-lab/public/data.json >/dev/null <<'EOF'
{"message":"Xin chào","encoding":"UTF-8"}
EOF

sudo tee /srv/mime-lab/public/logo.svg >/dev/null <<'EOF'
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 40">
  <rect width="100" height="40" fill="#245"/>
  <text x="10" y="27" fill="white">SVG</text>
</svg>
EOF

sudo tee /srv/mime-lab/public/unknown.data >/dev/null <<'EOF'
This extension has no MIME mapping in the lab.
EOF

sudo tee /srv/mime-lab/public/download/readme.txt >/dev/null <<'EOF'
This file is served as a generic binary download in this lab.
EOF
```

If creating files in an editor, save HTML, CSS, JavaScript, JSON, and SVG as UTF-8. Avoid accidental encoding conversion when copying between Windows and Linux.

### Step 2 — Configure the Lab Server

Add the following configuration to an included Nginx site. Place `server` inside the `http` context; do not create another `http {}` if the main file already has one. The enclosing `http` block should load `mime.types` and set `default_type application/octet-stream;` as shown in the sample configuration; if absent, add those two directives once inside `http`.

```nginx
server {
    listen 127.0.0.1:8080;
    server_name localhost;

    root /srv/mime-lab/public;

    charset utf-8;
    charset_types
        text/html
        text/css
        text/plain
        text/javascript
        application/javascript
        image/svg+xml;

    add_header X-Content-Type-Options nosniff always;

    location / {
        try_files $uri =404;
    }

    location /download/ {
        types { }
        default_type application/octet-stream;

        add_header X-Content-Type-Options nosniff always;
        add_header Content-Disposition "attachment";
    }
}
```

Ensure port 8080 is free. The listener binds only `127.0.0.1` so the lab is not exposed on external network interfaces.

### Step 3 — Validate Configuration and Reload

```bash
sudo nginx -t
sudo nginx -T
sudo systemctl reload nginx
```

If Nginx does not run via systemd, use your package/container reload command. Reload only when `nginx -t` succeeds.

### Step 4 — Inspect Response Headers

Use `curl` to print headers without dumping the body to the terminal:

```bash
curl -sS -D - -o /dev/null http://127.0.0.1:8080/index.html
curl -sS -D - -o /dev/null http://127.0.0.1:8080/style.css
curl -sS -D - -o /dev/null http://127.0.0.1:8080/app.js
curl -sS -D - -o /dev/null http://127.0.0.1:8080/data.json
curl -sS -D - -o /dev/null http://127.0.0.1:8080/logo.svg
curl -sS -D - -o /dev/null http://127.0.0.1:8080/unknown.data
curl -sS -D - -o /dev/null http://127.0.0.1:8080/download/readme.txt
```

Expected results:

| URL | Expected Content-Type | Notable Headers |
| --- | --- | --- |
| `/index.html` | `text/html; charset=utf-8` | `X-Content-Type-Options: nosniff` |
| `/style.css` | `text/css; charset=utf-8` | `nosniff` |
| `/app.js` | `text/javascript; charset=utf-8` or compatibility alias with charset from `mime.types` | Check package's actual mapping |
| `/data.json` | `application/json` | No charset parameter needed |
| `/logo.svg` | `image/svg+xml; charset=utf-8` if `charset_types` applies | `nosniff` |
| `/unknown.data` | `application/octet-stream` | Fallback type |
| `/download/readme.txt` | `application/octet-stream` | `Content-Disposition: attachment` |

If the package maps `.js` to `application/javascript`, the response may be `application/javascript; charset=utf-8` because the lab config includes the legacy alias in `charset_types`. If the mapping has been standardized to `text/javascript`, the response uses that current media type.

### Step 5 — Verify File Bytes

Headers only describe the representation; inspect the actual source files:

```bash
file -bi /srv/mime-lab/public/index.html
xxd -g 1 -l 80 /srv/mime-lab/public/index.html
iconv -f UTF-8 -t UTF-8 /srv/mime-lab/public/index.html >/dev/null
```

- `file -bi` reports an estimated MIME/charset based on file contents; it is a heuristic inspection tool, not an HTTP metadata source.
- `xxd` prints leading bytes so you can spot BOMs or UTF-8 byte sequences.
- `iconv` with identical source/target encoding helps catch invalid UTF-8 byte sequences; if the command errors, inspect the source file.

In the browser, open Developer Tools → Network → select file → Headers to compare `Content-Type`, charset, status, and actual URL. The Response/Preview tabs verify whether the browser decodes content properly.

### Step 6 — Test Download Behavior and 404 Errors

```bash
curl -sS -D - -o /dev/null http://127.0.0.1:8080/download/readme.txt
curl -sS -D - -o /dev/null http://127.0.0.1:8080/not-found.js
```

Files under `/download/` must include `Content-Disposition: attachment` and generic `Content-Type`. Missing files must return 404. Check headers on both success and error responses to confirm `always` works.

**Lab cleanup:** remove the test site or shut down listener 8080 when finished. Never leave lab directories or test download endpoints exposed on production hosts.

## 12. Diagnosing MIME Type and Charset Issues

| Symptom | Possible Cause | How to Check and Fix |
| --- | --- | --- |
| Browser renders HTML as plain text | `Content-Type` mapped to `text/plain` or `application/octet-stream` | Check response header; fix extension mapping and `mime.types` |
| CSS is ignored when `nosniff` is enabled | CSS served with wrong MIME type, e.g., `text/plain` | Ensure `.css` returns `text/css`; check DevTools Console/Network |
| JavaScript blocked by browser | MIME type is not an accepted JavaScript type | Check `.js`/`.mjs`, `mime.types` mapping, and `Content-Type` |
| Vietnamese text renders garbled | Source bytes and charset header disagree | Inspect real encoding via `file`, `xxd`, `iconv`; normalize files to UTF-8 |
| Added `charset utf-8` yet text remains garbled | `charset` only adds metadata; source is not UTF-8 or needs conversion | Identify source charset; use `source_charset` if supported or convert at build |
| CSS/JS lacks expected charset | MIME type missing from `charset_types` | Check default list and declare needed text types |
| JSON returns `application/octet-stream` | `.json` missing from `types` table | Load `mime.types` or add JSON mapping in proper scope |
| Every file in a location becomes `octet-stream` | Empty `types { }` in location disabled inherited mapping | Use `types { }` only on intentional download endpoints |
| Other files changed MIME after adding `types { }` | Child `types` table replaced parent mapping in that scope | Keep full mapping at parent level or scope location to specific extensions |
| Response contains two `Content-Type` values | `add_header Content-Type` used alongside Nginx/upstream header | Remove manual header; use `types`, `default_type`, `charset` |
| `nosniff` header disappeared in a location | Location defines its own `add_header`, dropping server headers per default rules | Repeat security header or use `add_header_inherit merge` on supported versions |
| `unknown directive "charset"` | Charset module missing from binary or not loaded | Check `nginx -V`, package/modules, and build flags |
| Static file returns 404 | Wrong `root`/`alias`, URI path, or missing file | Run `nginx -T`, check file path and read permissions |
| `application/javascript` appears instead of `text/javascript` | Package `mime.types` retains legacy mapping | Review RFC 9239 and adjust mapping carefully if needed |
| `charset` appended to images/fonts/PDFs | Used `charset_types *;` or listed binary MIME types | List only text media types needing charset |
| Downloaded file renders inline | Only set `application/octet-stream` or wrong `Content-Disposition` | Check both `Content-Type` and `Content-Disposition: attachment` |

### Isolation Sequence

1. Confirm status code and that the URL points to the right file.
2. Inspect exact response headers with `curl -D -` or browser DevTools.
3. Check extension mappings in `mime.types` and `types` across all contexts.
4. Check `default_type` if the extension has no mapping.
5. For character encoding bugs, verify source bytes before altering charset headers.
6. If the response comes from an upstream, check the upstream's `Content-Type` and Nginx's charset/override settings.
7. Run `nginx -t`, reload, and re-verify the response after changes.

Do not modify MIME mappings, charset, and `Content-Encoding` simultaneously before isolating which layer is broken. Each layer describes a different property of the representation.

## 13. Self-Check Exercises and Suggested Answers

**Exercise 1.** `style.css` is returned by Nginx with `Content-Type: text/plain`. Will browsers reliably apply the stylesheet?

*Hint:* You should not expect so. Fix the `.css` mapping to `text/css`; with `nosniff` enabled, browsers block stylesheets with invalid MIME types.

**Exercise 2.** What two things does `Content-Type: text/html; charset=utf-8` indicate?

*Hint:* The representation is HTML and its text bytes are declared as UTF-8.

**Exercise 3.** Does `Content-Encoding: gzip` replace `Content-Type`?

*Hint:* No. `Content-Type` describes the representation format; `Content-Encoding` describes the compression/transformation to decode.

**Exercise 4.** An unmapped `.unknown` file will use which type?

*Hint:* Nginx uses `default_type`; the built-in default is `text/plain` unless overridden in config.

**Exercise 5.** Why should you not set `default_type text/html;` for an entire static site?

*Hint:* Images, CSS, JavaScript, fonts, and binary files would receive the wrong media type.

**Exercise 6.** Can Nginx automatically convert Windows-1252 bytes to UTF-8 using only `charset utf-8;`?

*Hint:* No. You must declare the source charset and use a supported conversion table, or convert files during build/deploy.

**Exercise 7.** Why is adding `charset=utf-8` to `application/json` unnecessary?

*Hint:* JSON exchanged between systems must use UTF-8 per RFC 8259; the `application/json` media type does not define a charset parameter.

**Exercise 8.** With `X-Content-Type-Options: nosniff` enabled, what happens when a JavaScript file is served as `text/plain`?

*Hint:* The browser can block the script due to the invalid MIME type. Fix `Content-Type`; never disable `nosniff` to hide a broken mapping.

**Exercise 9.** A location has `types { }` and `default_type application/octet-stream;`. What happens to a `.txt` file in that location?

*Hint:* Extension mapping is disabled in that location; the response uses `application/octet-stream`.

**Exercise 10.** Why is `add_header Content-Type text/html;` a poor way to fix MIME mappings?

*Hint:* Nginx already generates `Content-Type` from `types`/`default_type` or upstream. Adding a manual header risks duplicate/conflicting headers; fix the underlying mapping instead.

**Exercise 11.** A server declares `charset utf-8;` yet CSS lacks a charset. Which directive should be checked?

*Hint:* Check `charset_types`; `text/css` may need to be listed explicitly.

**Exercise 12.** Why might `nosniff` vanish in a location even though it was set at `server`?

*Hint:* Under default inheritance rules, a location with its own `add_header` does not inherit `add_header` directives from parent levels. Repeat the security header or use `add_header_inherit merge` on supported versions.

**Exercise 13.** A `.js` file is served as `application/javascript`. Does that definitely mean Nginx is broken?

*Hint:* Not necessarily; this is a legacy alias still found in older `mime.types` files. RFC 9239 now prefers `text/javascript`; inspect your mapping version and standardize intentionally.

**Exercise 14.** Does `file -bi index.html` returning UTF-8 prove the browser receives the right charset?

*Hint:* Not yet. That inspects only the local file. You must also inspect the HTTP `Content-Type`/charset response headers and actual HTTP bytes.

**Exercise 15.** An uploaded file named `avatar.png` actually contains HTML bytes. Can you trust the extension to serve `image/png`?

*Hint:* No. The application must verify actual file format and upload policies; client-supplied filenames do not prove safe content.

## 14. Implementation Checklist and Conclusion

- [ ] Loaded the right `mime.types` file and verified real mappings for the site's extensions.
- [ ] Selected an appropriate `default_type` for unknown extensions; avoided forcing the whole site to `text/html`.
- [ ] Checked `types` in `http`, `server`, `location`; remembered child mappings replace inherited mappings.
- [ ] Used current media types for JavaScript and audited legacy aliases in packages.
- [ ] Ensured text file bytes and response charset match, preferring UTF-8.
- [ ] Configured `charset_types` only for text content types; avoided adding charset to images/fonts/PDFs.
- [ ] Avoided forcing charset onto `application/json`; ensured JSON bytes are actually UTF-8.
- [ ] Used `source_charset`, `override_charset`, `charset_map` only when source encoding and conversion limits are known.
- [ ] Let Nginx generate `Content-Type` from `types`/`default_type`; never added duplicate `Content-Type` via `add_header`.
- [ ] Enabled `X-Content-Type-Options: nosniff` and verified `add_header` inheritance across locations.
- [ ] Used `Content-Disposition` for downloads when needed; kept it distinct from MIME type.
- [ ] Inspected headers via `curl`/DevTools and verified file bytes when debugging charset issues.
- [ ] Ran `nginx -t` before reloading and re-verified responses after deployment.

**Conclusion:** MIME type informs the client of the representation's format; charset specifies the character encoding of text bytes; `Content-Encoding` describes compression/transformations applied to the representation. When serving static files, Nginx typically resolves MIME from extensions via `types`/`mime.types`, falls back to `default_type` when unmapped, and can append charsets via the charset module. Proper configuration keeps actual bytes, `Content-Type`, and charset consistent; `nosniff` prevents browsers from guessing types in defined contexts. When diagnosing issues, check response headers, mapping tables, and source bytes in order rather than masking lower-layer mismatches with manual headers.

### Official References

- [NGINX — ngx_http_core_module](https://nginx.org/en/docs/http/ngx_http_core_module.html): `types`, `default_type`, `types_hash_max_size`, and `types_hash_bucket_size`.
- [NGINX — ngx_http_charset_module](https://nginx.org/en/docs/http/ngx_http_charset_module.html): `charset`, `charset_types`, `source_charset`, `override_charset`, and `charset_map`.
- [NGINX — ngx_http_headers_module](https://nginx.org/en/docs/http/ngx_http_headers_module.html): `add_header`, `always`, and header inheritance rules.
- [RFC 9110 — HTTP Semantics, Section 8.3](https://www.rfc-editor.org/rfc/rfc9110.html#section-8.3): `Content-Type`, media types, and charset parameters.
- [RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259.html): UTF-8 requirement for JSON.
- [MDN — Content-Type header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Type): meaning of `Content-Type` and response header examples.
