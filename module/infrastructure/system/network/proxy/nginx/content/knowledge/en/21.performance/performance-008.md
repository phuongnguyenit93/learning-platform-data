# gzip_static, Precompressed Files, and the Brotli Module When Installed

In the **NETWORK_PROXY_NGINX** module, Nginx can reduce the volume of data transmitted to browsers by serving precompressed representations. Instead of recompressing content on every request, deployment pipelines can prebuild compressed files such as `app.js.gz` or `app.js.br` during the build step, letting Nginx choose the representation matching client capabilities.

The **`gzip_static`** directive belongs to Nginx's HTTP module and enables serving pre-generated gzip files. When the module is present and enabled, requests to `/assets/app.js` can be served from `app.js.gz` if the client advertises gzip support. Nginx still returns the original resource's MIME type while sending `Content-Encoding: gzip` so the client decompresses it properly.

For Brotli, some distributions or custom builds provide an add-on module such as `ngx_brotli`. This module can support serving precompressed `.br` files via `brotli_static` or dynamically compressing responses via the `brotli on` filter directive. Availability, module names, and loading mechanisms depend on your package/build; do not assume every Nginx binary includes Brotli.

Static compression is especially useful for CSS, JavaScript, JSON, SVG, HTML, and public assets produced in a build pipeline. This shifts compression cost to build/deploy time, cuts runtime CPU, and yields smaller responses. However, original and compressed files must stay synchronized, encoding must be negotiated cleanly, cache headers must be right, and already-compressed data must not be recompressed.

This lesson focuses on **gzip_static, precompressed artifacts, Brotli when the module is installed, content negotiation, and testing live responses**. The material ties into web server performance, static content, caching, MIME types, TLS/HTTPS, logging, and safe deployment.

After this lesson, you will be able to:

- Explain benefits and limits of static vs. dynamic compression.
- Check whether Nginx supports `gzip_static`.
- Configure `gzip_static on` and understand how it differs from `always`.
- Generate and deploy `.gz` files synchronized with source files.
- Explain `Accept-Encoding`, `Content-Encoding`, and `Vary: Accept-Encoding`.
- Recognize the role of `gzip_vary`.
- Distinguish static Brotli from dynamic Brotli compression.
- Check and load Brotli modules if provided by your package/build.
- Choose appropriate MIME types, compression levels, and assets to compress.
- Avoid stale compressed artifacts, double compression, and wrong cache variants.
- Test with `curl`, inspect response headers, and verify logs.
- Build a lab serving original, gzip, and Brotli assets to compare negotiation.

## 1. Why Serve Precompressed Files?

JavaScript, CSS, or JSON files can contain many repeated strings, whitespace, and compressible text structures. Gzip and Brotli exploit that redundancy to reduce bytes sent over the wire.

For example, a 600 KB JavaScript bundle may shrink to roughly 150 KB with gzip or less with Brotli, depending on content. Actual figures depend on the file, compression level, and algorithm; do not rely on a single fixed ratio for every application.

### 1.1. Dynamic Compression vs. Static Compression

| Approach | When Compressed? | Runtime CPU | Artifact Requirements |
|---|---|---:|---|
| Dynamic gzip | When Nginx handles the response | Yes | Original file |
| Static gzip | Before deploy/build | Very low when serving precompressed files | Original file and `.gz` file |
| Dynamic Brotli | When filter processes the response | Yes, depends on quality level | Original file |
| Static Brotli | Before deploy/build | Very low when serving precompressed files | Original file and `.br` file |

Static compression fits assets that rarely change between requests. Nginx only needs to look up the right representation and read the precompressed file from disk. Compression CPU is spent inside the build pipeline, where resources and timing are controlled.

### 1.2. gzip_static Serving Flow

```mermaid
sequenceDiagram
    participant C as Browser
    participant N as Nginx
    participant F as Filesystem
    C->>N: GET /assets/app.js<br/>Accept-Encoding: gzip
    N->>F: Check app.js.gz
    alt .gz file exists
        F-->>N: Read app.js.gz
        N-->>C: 200 Content-Encoding: gzip
    else .gz file does not exist
        N->>F: Read app.js
        F-->>N: Original file
        N-->>C: Original file or dynamic gzip if enabled
    end
```

Nginx selects the representation based on request headers and configuration. The browser decodes the payload according to `Content-Encoding`; the application receives the original content after decoding.

### 1.3. Why Build-Time Compression Reduces Load

With dynamic compression, each cache miss or compressible request consumes CPU to build the compressed representation. With precompressed files:

- The build pipeline compresses the file once per artifact version.
- Nginx reads the compressed file and transmits it.
- Multiple workers can serve the same artifact without repeating compression work.
- Compressed artifact sizes and hashes can be verified before deployment.
- More runtime CPU remains available for connections, TLS, and request handling.

If content changes continuously or is dynamically generated per user, precompression is not always suitable. In those cases, evaluate dynamic compression or leaving the response uncompressed.

## 2. HTTP Content Negotiation

Clients announce supported content codings via the `Accept-Encoding` request header.

Example:

```http
GET /assets/app.js HTTP/1.1
Host: www.example.test
Accept-Encoding: gzip, br
```

The server picks a suitable representation and tells the client which encoding was used via the `Content-Encoding` response header.

### 2.1. Accept-Encoding

Common values:

| Request Header | Meaning |
|---|---|
| `Accept-Encoding: gzip` | Client accepts gzip |
| `Accept-Encoding: br` | Client accepts Brotli |
| `Accept-Encoding: gzip, br` | Client accepts both |
| `Accept-Encoding: gzip;q=1, br;q=0.8` | Client prefers gzip based on quality value |
| `Accept-Encoding: identity` | Client requests an unencoded representation |
| `Accept-Encoding: *` | Client accepts unlisted content codings per HTTP rules |
| Missing header | No encoding support advertised in the request |

Quality values from 0 to 1 indicate preference/acceptance. `q=0` means the client does not accept that coding.

Never assume all clients send the same header. Browsers, bots, health checkers, and HTTP clients send varying `Accept-Encoding` headers.

### 2.2. Content-Encoding

When Nginx serves `app.js.gz` for `/assets/app.js`, the response typically contains:

```http
HTTP/1.1 200 OK
Content-Type: application/javascript
Content-Encoding: gzip
```

`Content-Type` describes the original content type. `Content-Encoding` describes how the representation is encoded on the wire. The browser decodes gzip before passing the script to the JavaScript engine.

With Brotli:

```http
HTTP/1.1 200 OK
Content-Type: application/javascript
Content-Encoding: br
```

Never set `Content-Type` to `application/gzip` or `application/octet-stream` simply because the file on disk ends in `.gz`. Nginx's static compression module serves the compressed representation of the original URI and must keep the proper MIME type.

### 2.3. Identity Representation

If a client accepts neither gzip nor Brotli, Nginx should serve the original file when configuration and files permit. Do not force every client to receive a compressed representation.

The `gzip_static always` directive has different semantics: it serves an existing gzip file regardless of whether the client sent an `Accept-Encoding` supporting gzip. Use it only when every downstream client definitely supports that encoding; otherwise, clients may fail to decode the response.

### 2.4. Vary: Accept-Encoding

One URL can return multiple representations:

- Uncompressed.
- Gzip.
- Brotli.

Shared caches or CDNs need to know which request headers affect the response. The header:

```http
Vary: Accept-Encoding
```

informs caches to distinguish representations based on `Accept-Encoding` under HTTP caching semantics.

With Nginx's gzip module, you can enable:

```nginx
gzip_vary on;
```

This allows adding `Vary: Accept-Encoding` when `gzip`, `gzip_static`, or `gunzip` is active. With external Brotli modules, verify module behavior and live responses to ensure caching layers separate encoding variants. Avoid adding duplicate `Vary` headers or overwriting another `Vary` header emitted by a backend.

## 3. What Is gzip_static?

`ngx_http_gzip_static_module` is an HTTP module enabling Nginx to send prebuilt gzip files instead of original files when clients support gzip.

Primary directive:

```nginx
gzip_static on;
```

- Default: `off`.
- Context: `http`, `server`, `location`.
- Module is not built by default in every binary.
- Typical build option: `--with-http_gzip_static_module`.
- The module looks for a compressed file with a `.gz` suffix matching the current URI/file.

### 3.1. Mapping Example

Filesystem:

```text
/srv/www/site/
└── assets/
    ├── app.js
    └── app.js.gz
```

Client request:

```http
GET /assets/app.js
Accept-Encoding: gzip
```

Nginx checks for the corresponding `app.js.gz` file. If it exists and the client accepts gzip, Nginx serves the compressed file. The external URL remains `/assets/app.js`.

### 3.2. Minimal Configuration

```nginx
http {
    gzip_static on;
    gzip_vary on;

    server {
        listen 80;
        server_name www.example.test;
        root /srv/www/site;

        location /assets/ {
            try_files $uri =404;
        }
    }
}
```

`gzip_static` can be configured in `http`/`server`/`location`. This example assumes the module is compiled into the binary or loaded dynamically by the package.

### 3.3. on vs. always

| Value | Behavior |
|---|---|
| `gzip_static off` | Do not serve prebuilt `.gz` files |
| `gzip_static on` | Serve `.gz` files only when the client accepts gzip |
| `gzip_static always` | Serve `.gz` files regardless of `Accept-Encoding` |

In standard web deployments, `on` is the safe choice. `always` can send undecodable compressed bytes to clients that do not support gzip. Do not use `always` on endpoints with diverse clients unless encoding support is strictly controlled.

### 3.4. gzip_static Does Not Generate `.gz` Files

The module only serves files that already exist. It does not invoke the `gzip` command, does not generate artifacts automatically, and does not refresh compressed files when sources change.

The build/deploy pipeline is responsible for creating the file pair:

```text
app.js
app.js.gz
```

If the original file is updated while `.gz` remains stale, gzip-capable clients receive different content from non-gzip clients. That is a serious release-consistency bug.

## 4. Inspecting the gzip_static Module

### 4.1. View Version and Configure Arguments

```bash
nginx -v
nginx -V 2>&1
```

Look for the option:

```text
--with-http_gzip_static_module
```

If present, the module may be compiled into the binary. If absent, check whether your package provides the corresponding dynamic module.

### 4.2. Inspect Running Configuration

```bash
nginx -T
```

Look for:

- `load_module` if loaded dynamically.
- `gzip_static` in the proper context.
- `root` or `alias`.
- The `location` handling asset URIs.
- Related gzip directives.

`nginx -T` output may contain internal hostnames, paths, tokens, or sensitive data. Share only within trusted scopes and redact secrets before sending externally.

### 4.3. Dynamic Module

Some packages ship the gzip static module as a dynamic module. If so, load it in the main context before `events`/`http` blocks:

```nginx
load_module modules/ngx_http_gzip_static_module.so;

events {
    worker_connections 1024;
}

http {
    gzip_static on;
}
```

The path is an example; use the path supplied by your package. Never place `load_module` inside `http` or `server`. Exact filenames and availability depend on your distribution.

### 4.4. `unknown directive` Error

If Nginx reports:

```text
unknown directive "gzip_static"
```

the cause is typically that the module was not built/loaded or you are testing a different binary from the one run by the service.

Do not "fix" it by deleting the directive if the goal is serving precompressed files. Identify the package/binary, build options, and module path first.

## 5. Creating Precompressed Gzip Files

### 5.1. Generating Artifacts with gzip

For a JavaScript file:

```bash
gzip -n -9 -c app.js > app.js.gz
```

Meaning:

- `-c` writes compressed bytes to stdout.
- `-9` selects high compression; uses more build CPU while potentially shrinking size.
- `-n` omits original filename and timestamp from the gzip header, producing more reproducible artifacts across builds with identical content.

Keep the original file:

```text
app.js
app.js.gz
```

Do not run `gzip` directly in-place on the original file if you want to keep the source, as default `gzip` usage replaces the source file with the compressed one.

### 5.2. Validating Gzip Artifacts

Check integrity:

```bash
gzip -t app.js.gz
```

Decompress to stdout and compare:

```bash
gzip -dc app.js.gz | cmp - app.js
```

If `cmp` prints nothing and exits with 0, decompressed contents match the original file.

Compare sizes:

```bash
wc -c app.js app.js.gz
```

Not every file compresses smaller. JPEG, PNG, WebP, AVIF, MP4, ZIP, and PDF files may already be compressed internally; re-gzipping can save almost nothing or enlarge the file.

### 5.3. Choosing Compression Levels

Higher levels typically raise build CPU time for modest extra size reductions. In build pipelines, high levels may be acceptable if build duration stays reasonable. For frequent CI builds and huge bundles, moderate levels may offer a better balance.

Measure both:

- Build duration.
- Artifact size.
- Byte reduction percentage.
- Actual serving speed.
- Storage and CDN transfer costs.

Never optimize on a single sample file and generalize the conclusion to the entire asset set.

### 5.4. Compressing Multiple Assets

Example build shell snippet:

```bash
find dist/assets -type f \( -name '*.js' -o -name '*.css' -o -name '*.json' -o -name '*.svg' \) -print0 |
while IFS= read -r -d '' file; do
    gzip -n -6 -c "$file" > "$file.gz"
done
```

This is a Bash example. Inspect the file list and artifacts after building. Avoid recompressing files already ending in `.gz`/`.br` or inherently compressed formats.

### 5.5. Building Artifacts in the Same Release

A release should contain sources and compressed variants built from the same build:

```text
release-2026-12-06/
├── index.html
└── assets/
    ├── app.7c21a9.js
    ├── app.7c21a9.js.gz
    ├── app.7c21a9.js.br
    ├── app.91b3c2.css
    ├── app.91b3c2.css.gz
    └── app.91b3c2.css.br
```

Never copy compressed files from an older release into a new release if sources changed. Build all artifacts in a staging directory, verify hashes/decompression, and publish the whole release atomically or switch a release symlink.

## 6. Brotli: When the Module Is Installed

Brotli is a compression algorithm designed for web content. Many clients advertise `br` in `Accept-Encoding`. Depending on your Nginx distribution, Brotli may be provided by an add-on package/module, commonly the `ngx_brotli` project.

Not every Nginx build includes Brotli. Verify binary, module path, and version compatibility before using its directives.

### 6.1. Two Separate Capabilities

| Directive | Function |
|---|---|
| `brotli on` | Dynamically compress responses via the Brotli filter |
| `brotli_static on` | Look up and serve precompressed `.br` files |
| `brotli_comp_level` | Set quality/compression level for dynamic compression |
| `brotli_types` | Select MIME types for dynamic compression |
| `brotli_min_length` | Minimum size for dynamic compression |

Exact directive names and capabilities depend on the installed module. Read documentation for your specific version/package before applying.

### 6.2. Static Brotli

When the static module is available and `.br` files exist:

```nginx
brotli_static on;
```

Nginx can serve `app.js.br` when the client accepts Brotli. Nginx keeps the external URI `/assets/app.js` and sends `Content-Encoding: br`.

### 6.3. Dynamic Brotli

When the filter module is installed:

```nginx
brotli on;
brotli_comp_level 5;
brotli_types
    text/plain
    text/css
    application/javascript
    application/json
    application/xml
    image/svg+xml;
```

Nginx compresses responses dynamically via the module. Higher quality levels typically cost more CPU. For static content, precompression at build time avoids per-request compression cost.

### 6.4. Static and Dynamic Fallback

A configuration can enable both static and dynamic:

```nginx
brotli on;
brotli_static on;
```

The idea is to use prebuilt `.br` artifacts when present; if missing, the filter can dynamically compress responses matching configured types. Exact behavior depends on module/version and filter chains; test live with both an asset having `.br` and one without.

### 6.5. Loading Dynamic Brotli Modules

Some builds require loading separate filter and static modules:

```nginx
load_module modules/ngx_http_brotli_filter_module.so;
load_module modules/ngx_http_brotli_static_module.so;

events {
    worker_connections 1024;
}

http {
    brotli on;
    brotli_static on;
}
```

Filenames are common examples only. Packages may use different names/paths or compile the modules statically. Never copy module names from another host without verifying file presence and compatibility.

### 6.6. Checking the Brotli Module

Use:

```bash
nginx -V 2>&1
nginx -T
```

Check module files in the package's modules directory and `load_module` lines. You may need to query the package manager to verify installed module packages.

If Nginx reports `unknown directive "brotli_static"` or `unknown directive "brotli"`, the corresponding module is not loaded or absent from the binary. Do not enable directives before verifying.

### 6.7. Version Compatibility

Dynamic modules must match the running Nginx binary and the package's ABI build options. Modules compiled for a different version or package may fail to load.

When upgrading Nginx:

- Check the corresponding Brotli package.
- Build/install modules compatible with the new binary.
- Verify module paths and ABI.
- Run `nginx -t`.
- Reload during a monitored deployment window.
- Verify `br`/`gzip` responses and error logs.

## 7. Configuring Gzip and Brotli Together

A site may want to serve Brotli to clients supporting `br`, gzip to clients supporting only `gzip`, and identity to clients accepting neither.

Illustrative skeleton:

```nginx
http {
    gzip on;
    gzip_static on;
    gzip_vary on;
    gzip_min_length 1024;
    gzip_comp_level 5;
    gzip_types
        text/plain
        text/css
        application/javascript
        application/json
        application/xml
        image/svg+xml;

    # Add these directives only if the Brotli module is installed.
    brotli on;
    brotli_static on;
    brotli_comp_level 5;
    brotli_types
        text/plain
        text/css
        application/javascript
        application/json
        application/xml
        image/svg+xml;
}
```

This is an illustrative skeleton, not a config to copy verbatim into every binary. If the Brotli module is absent, `brotli` directives will cause Nginx config tests to fail. Separate include files or templates per environment capabilities.

### 7.1. Do Not Assume Identical Algorithm Precedence Across All Builds

When both gzip and Brotli modules are installed, coding selection depends on `Accept-Encoding`, module/filter behavior, and version. Do not assume enabling both guarantees Nginx always picks Brotli whenever a client advertises `br`.

Test with multiple request headers:

- `Accept-Encoding: br`
- `Accept-Encoding: gzip`
- `Accept-Encoding: br, gzip`
- `Accept-Encoding: gzip;q=1, br;q=0.5`
- `Accept-Encoding: identity`

Inspect `Content-Encoding` and the actual body to verify selection. If a CDN sits in front, verify its cache key/`Vary` handling and edge responses too.

### 7.2. Avoid Double Compression

If a backend already returns responses with `Content-Encoding: gzip` or `br`, do not apply another compression layer improperly. Nginx compression filters and proxy behavior follow specific rules for headers/encodings; inspect upstream responses and filter config.

Never manually set `Content-Encoding` to `gzip` for an uncompressed file, or `br` for a non-Brotli stream. Clients will attempt to decode the wrong bytes and fail.

### 7.3. Do Not Compress Every MIME Type

Prioritize compressible text content:

- HTML.
- CSS.
- JavaScript.
- JSON.
- XML.
- SVG.
- `text/plain`.

Do not recompress by default:

- JPEG, PNG, WebP, AVIF.
- MP4, WebM.
- ZIP, gzip, Brotli.
- PDF or internally compressed formats, unless measurements prove gains.

Recompression raises CPU and can sometimes inflate sizes. Check content via MIME type rather than relying solely on extensions.

## 8. MIME Type, Content-Encoding, and Vary

These are three distinct parts of a response:

| Header | Question Answered | Example |
|---|---|---|
| `Content-Type` | What is the original content type? | `application/javascript` |
| `Content-Encoding` | How is the representation encoded? | `gzip` or `br` |
| `Vary` | Which request header changes the response? | `Accept-Encoding` |

### 8.1. MIME Type Comes from the Original URI

When `/assets/app.js` is served from `app.js.gz`, the response still requires a JavaScript MIME type. Returning `application/gzip` can cause browsers/clients to mishandle script execution.

Nginx resolves MIME mappings from the original URI; keep the original file and configure `types` properly.

### 8.2. Content-Encoding Must Match Bytes

- `.gz` file → `Content-Encoding: gzip`.
- `.br` file → `Content-Encoding: br`.
- Original file → no compression `Content-Encoding`, unless upstream/filters encoded it.

If a `.gz` file is renamed to `.br` without re-encoding, Nginx will claim `br` while sending gzip bytes; clients will fail decoding.

### 8.3. Vary for Shared Caches

When the same URI returns gzip and identity, caches must differentiate them. For gzip, enable `gzip_vary on` to emit the proper `Vary` when `gzip`/`gzip_static` runs.

For Brotli modules, verify that responses include `Vary: Accept-Encoding` per your implementation/package. If a CDN or cache sits in front of Nginx, check how that cache honors `Vary`. Never strip `Vary` in proxy/cache tiers.

### 8.4. ETag and Compressed Variants

When Nginx serves multiple representations of the same resource, validators must carry accurate semantics for the transmitted representation. Do not assume the original file's `ETag` accurately represents compressed variants in every configuration. Inspect response headers, caching behavior, and conditional requests through Nginx.

## 9. root, alias, and Compressed File Locations

Nginx must find the `.gz` or `.br` file matching the URI. `root`/`alias` controls the filesystem path.

### 9.1. With root

```nginx
server {
    root /srv/www/site;

    location /assets/ {
        gzip_static on;
    }
}
```

A request for `/assets/app.js` maps the original file to:

```text
/srv/www/site/assets/app.js
```

The matching gzip file sits beside the source:

```text
/srv/www/site/assets/app.js.gz
```

Brotli variant:

```text
/srv/www/site/assets/app.js.br
```

### 9.2. With alias

```nginx
location /downloads/ {
    alias /srv/archive/;
    gzip_static on;
}
```

A request for `/downloads/manual.txt` maps via `alias` to `/srv/archive/manual.txt`. Compressed artifacts must sit beside the original file along the actual resolved path used by the module.

`alias` and regex locations have distinct mapping rules. With complex `alias` setups, test using a small file, inspect `Content-Encoding`, and log paths rather than inferring from `root` behavior.

### 9.3. Filesystem Permissions

Nginx workers need read access to both original files and compressed artifacts. If a `.gz` file exists but workers lack read permissions, requests may fail or fall back depending on module behavior.

Check:

```bash
namei -l /srv/www/site/assets/app.js
ls -l /srv/www/site/assets/app.js*
```

Never use `chmod 777`. Grant least-privilege read access to the service account and parent directories.

## 10. Caching, CDNs, and Versioning

Precompressed files create multiple representations for the same URL. Caching layers must separate encodings and versions.

### 10.1. Caching by Accept-Encoding

When responses include:

```http
Vary: Accept-Encoding
```

HTTP shared caches know responses can vary by that header. This prevents returning gzip bytes to identity-only clients or `br` bytes to clients lacking Brotli support.

Never strip `Vary` at a CDN or reverse proxy if the cache stores multiple encoding variants under one URL.

### 10.2. Versioned Asset URLs

Content-hashed filenames enable long cache lifetimes:

```text
app.7c21a9.js
app.7c21a9.js.gz
app.7c21a9.js.br
```

When source changes, the build generates a new URL. Long cache policies work safely for hashed URLs because content is never overwritten at the same name.

### 10.3. Synchronizing Source and Compressed Artifacts

Deployments must never update source files first and `.gz`/`.br` files later if requests can arrive in between. Different users could receive mismatched versions.

Safe approach:

1. Build all source and compressed variants in a staging directory.
2. Verify gzip integrity, Brotli decoding, and hashes.
3. Ensure original/compressed files share the same release identifier.
4. Publish the entire release atomically or switch a release symlink.
5. Keep older releases briefly for in-flight requests and rollback.
6. Monitor 404s, decode errors, and cache status after deploying.

### 10.4. Purging and Invalidation

If asset URLs are unversioned and overwritten, browsers/CDNs may keep serving stale representations. Use appropriate TTLs, purge/invalidation, or versioned URLs.

Do not assume Nginx OSS includes built-in cache purging for every setup. Purging capabilities depend on edition/modules/packages; check your actual tooling.

## 11. Performance and Choosing Compression Levels

Compression cuts bytes at the cost of CPU or build time. Selections must balance:

- Response size.
- Build/runtime CPU.
- Latency before the first byte is sent.
- Concurrent request volume.
- Egress/CDN bandwidth costs.
- Reusability of compressed artifacts.
- Content types and change frequency.

### 11.1. Static Compression for Fingerprinted Assets

Content-hashed CSS/JS assets are usually ideal candidates:

- Sources rarely change after build.
- New URLs are generated whenever content changes.
- Compressed once in CI.
- CDNs can cache long-term.
- Nginx avoids recompressing per request.

### 11.2. Brotli Quality Levels

Brotli quality ranges depend on the specific module/build; common `ngx_brotli` builds accept 0 to 11. Higher levels yield smaller files at longer build times. For precompression, high quality is viable if build times stay acceptable.

For dynamic Brotli, high quality increases runtime CPU. Use moderate levels and benchmark. Never apply one quality setting blindly to every response without measuring.

### 11.3. Small Files

Compressing tiny files may yield no net gain after header/protocol overhead. Some modules support minimum lengths for dynamic compression. For precompressed assets, pipelines can skip writing compressed variants if the compressed file isn't meaningfully smaller than the source.

### 11.4. Measure Instead of Guessing

You can compare:

```bash
wc -c dist/assets/app.js
wc -c dist/assets/app.js.gz
wc -c dist/assets/app.js.br
```

Compute ratios:

```text
ratio = compressed_size / original_size
saving_percent = (1 - ratio) * 100
```

Measure each asset category separately. Never aggregate images, fonts, videos, and JavaScript into one combined ratio.

## 12. Security and Reliability

### 12.1. Do Not Trust Compressed Artifacts from Uncontrolled Sources

`.gz`/`.br` files are deployed artifacts. If a pipeline generates artifacts from tampered sources, Nginx serves that content as valid assets.

Use trusted build pipelines, artifact signing/checksums, and restricted write permissions on deployment directories.

### 12.2. Do Not Confuse Encoding with Encryption

Gzip and Brotli only compress data. They do not encrypt secrets. HTTPS/TLS protects data in transit; gzip/br do not replace TLS.

### 12.3. Compressing Secrets and Compression Side Channels

Compressing responses containing secrets alongside attacker-controlled data can create side-channel risks in certain models where an attacker measures compressed response sizes to infer secrets.

Be especially cautious with dynamic responses containing tokens/CSRF secrets plus reflected input. Avoid broad compression on sensitive responses without assessing the threat model. Public static assets carrying no secrets typically avoid this issue.

### 12.4. Do Not Serve Compressed Files as Raw Content

Let the module select `.gz`/`.br` when clients advertise support. If you need to prevent clients from requesting `.gz` or `.br` URIs directly, add an appropriate location policy on asset paths. Do not block legitimate archive downloads if the site intentionally serves `.gz`/`.br` downloads.

### 12.5. Avoid Path Traversal and Symlinks Outside Document Root

Use standard `root`/`alias` rules, keep artifacts in system-managed deploy directories, and never let untrusted users write into asset trees. Verify symlink policies and filesystem permissions.

## 13. Logging and Testing Responses

Verify Nginx actually serves the right representation rather than merely checking that compressed files exist on disk.

### 13.1. Curl with Gzip

```bash
curl -sS -D - -o /dev/null \
  -H 'Accept-Encoding: gzip' \
  http://127.0.0.1:18080/assets/app.js
```

Expected:

```http
HTTP/1.1 200 OK
Content-Type: application/javascript
Content-Encoding: gzip
Vary: Accept-Encoding
```

Actual headers may also include `Date`, `Server`, `ETag`, `Last-Modified`, and `Cache-Control`. What matters is that `Content-Encoding` and MIME type are correct.

### 13.2. Curl with Brotli

```bash
curl -sS -D - -o /dev/null \
  -H 'Accept-Encoding: br' \
  http://127.0.0.1:18080/assets/app.js
```

If the Brotli static module is available and `.br` exists, expect `Content-Encoding: br`. If the module isn't installed or the artifact is missing, the response may be gzip/identity depending on config and negotiation; never assume Brotli works just because the request succeeded without error.

### 13.3. Client Rejecting Compression

```bash
curl -sS -D - -o /dev/null \
  -H 'Accept-Encoding: identity' \
  http://127.0.0.1:18080/assets/app.js
```

Expect an identity representation if config permits and `always` is not forcing gzip.

### 13.4. Inspecting Decoded Response Bodies

Curl automatically decodes content encodings in some modes with `--compressed`. To inspect headers and body:

```bash
curl --compressed -sS \
  -H 'Accept-Encoding: gzip, br' \
  http://127.0.0.1:18080/assets/app.js
```

Note `--compressed` tells curl to advertise and decode encodings supported by your curl build. Curl's Brotli support depends on how it was built. Run `curl -V` to inspect features and use an appropriate Brotli-capable client if curl lacks `br` support.

### 13.5. Verifying Response Headers

Do not check status 200 alone. Confirm:

- `Content-Type` matches the original MIME type.
- `Content-Encoding` matches the bytes.
- `Vary: Accept-Encoding` is present when needed.
- `Content-Length`, if present, describes the transmitted representation.
- `ETag`/`Last-Modified`/cache headers match the release.
- Clients decode the body into valid original content.

### 13.6. Error Logs

Common errors include:

- Missing `.gz`/`.br` files.
- Permission denied opening artifacts.
- Unloaded modules.
- Binary-incompatible modules.
- Wrong MIME types.
- Caches/CDNs serving mismatched variants.
- Truncated/corrupt compressed files.

Cross-check error logs with the filesystem and response headers. Do not log full sensitive request headers just to debug encoding.

## 14. Reference Configuration for Static Assets

Example of static gzip with dynamic gzip fallback:

```nginx
http {
    gzip on;
    gzip_static on;
    gzip_vary on;
    gzip_min_length 1024;
    gzip_comp_level 5;
    gzip_types
        text/plain
        text/css
        application/javascript
        application/json
        application/xml
        image/svg+xml;

    server {
        listen 80;
        server_name www.example.test;
        root /srv/www/site;

        location ^~ /assets/ {
            try_files $uri =404;
            expires 1y;
            add_header Cache-Control "public, immutable";
        }
    }
}
```

In this example, asset URLs are versioned and `.gz` files are generated during build. If `.gz` is absent, the gzip filter can dynamically compress enabled MIME types. For fingerprinted assets, prioritize having precompressed artifacts present to reduce runtime CPU.

### 14.1. Adding Brotli When the Module Is Installed

Only when the Brotli module is loaded, you can add:

```nginx
http {
    brotli on;
    brotli_static on;
    brotli_comp_level 5;
    brotli_types
        text/plain
        text/css
        application/javascript
        application/json
        application/xml
        image/svg+xml;
}
```

Place these directives in contexts supported by the module. Verify exact syntax against your module package. Do not add them to shared configs if staging/production hosts use binaries lacking Brotli.

### 14.2. Splitting Includes by Module Capability

Organize configs by package/build:

```text
conf.d/
├── static-assets.conf
├── gzip-static.conf
└── brotli-static.conf
```

Include `brotli-static.conf` only on hosts with the module installed/loaded. Shared configs can retain `gzip_static` if binaries support that module. Run `nginx -t` after every edit.

### 14.3. Cache Policy for Fingerprinted Assets

For content-hashed URLs:

```nginx
location ^~ /assets/ {
    try_files $uri =404;
    expires 1y;
    add_header Cache-Control "public, immutable";
}
```

Only use long TTLs when deployments mint new URLs whenever content changes. If URLs are unversioned, long TTLs can trap clients on stale files.

## 15. Lab: gzip_static and Static Brotli If Module Is Installed

This lab creates a sample text/JavaScript file, generates `.gz` and `.br` files, and configures Nginx to serve precompressed assets. Brotli is optional depending on installed modules.

**Requirements:** Linux lab with Nginx supporting `gzip_static`, the `gzip` command, and `curl`; optionally install Brotli CLI/module in an isolated lab environment if desired. Use loopback port 18080 and `/tmp/nginx-compression-lab`. Do not touch production PIDs, ports, or web roots.

### 15.1. Create the Original File

```bash
mkdir -p /tmp/nginx-compression-lab/www/assets
mkdir -p /tmp/nginx-compression-lab/logs

cat > /tmp/nginx-compression-lab/www/assets/app.js <<'EOF'
function renderCatalog(items) {
  const title = "Public catalog";
  return title + ": " + items.join(", ");
}

const items = [
  "keyboard",
  "mouse",
  "monitor",
  "headset",
  "webcam"
];

console.log(renderCatalog(items));
EOF
```

The sample file is small for readability. Substitute a larger bundle if measuring compression ratios.

### 15.2. Create the Gzip Artifact

```bash
cd /tmp/nginx-compression-lab/www/assets
gzip -n -9 -c app.js > app.js.gz
gzip -t app.js.gz
gzip -dc app.js.gz | cmp - app.js
```

If checks succeed, the compressed file decompresses identically to the source.

### 15.3. Create the Brotli Artifact If CLI Is Available

Check:

```bash
brotli --version
```

If the CLI is present:

```bash
brotli -q 5 -f app.js -o app.js.br
brotli -d -c app.js.br | cmp - app.js
```

If the Brotli CLI is absent, skip the `.br` artifact or install the package in a managed lab environment. Never pull unverified binaries/modules into production.

### 15.4. Inspect Nginx Modules

```bash
nginx -V 2>&1
nginx -T
```

Confirm `gzip_static` is built/loaded. If using Brotli, verify filter/static modules are loaded.

### 15.5. Configure Nginx gzip_static

Save `/tmp/nginx-compression-lab/nginx.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-compression-lab/nginx.pid;
error_log /tmp/nginx-compression-lab/logs/error.log notice;

events {
    worker_connections 512;
}

http {
    gzip_static on;
    gzip_vary on;

    log_format compression_lab
        'request="$request" '
        'status=$status '
        'encoding="$sent_http_content_encoding" '
        'type="$sent_http_content_type" '
        'file="$request_filename"';

    access_log /tmp/nginx-compression-lab/logs/access.log compression_lab;

    server {
        listen 127.0.0.1:18080;
        server_name compression-lab.local;
        root /tmp/nginx-compression-lab/www;

        location ^~ /assets/ {
            try_files $uri =404;
            add_header Cache-Control "public, max-age=60";
        }
    }
}
```

If `gzip_static` is a dynamic module, add the proper `load_module` line at the top with its actual path. Do not add Brotli directives to this file unless the module is loaded.

### 15.6. Validate and Start

```bash
nginx -t \
  -c /tmp/nginx-compression-lab/nginx.conf \
  -p /tmp/nginx-compression-lab/
```

If valid and the loopback port is free:

```bash
nginx \
  -c /tmp/nginx-compression-lab/nginx.conf \
  -p /tmp/nginx-compression-lab/
```

Use the lab's config and prefix for all actions. Never touch production Nginx.

### 15.7. Request with Gzip

```bash
curl -sS -D - -o /dev/null \
  -H 'Accept-Encoding: gzip' \
  http://127.0.0.1:18080/assets/app.js
```

Expected:

- HTTP 200.
- `Content-Type` is `application/javascript`.
- `Content-Encoding` is `gzip`.
- `Vary: Accept-Encoding` is present if `gzip_vary` is active.
- Nginx served `app.js.gz`.

### 15.8. Identity Request

```bash
curl -sS -D - -o /dev/null \
  -H 'Accept-Encoding: identity' \
  http://127.0.0.1:18080/assets/app.js
```

Expect the original file to be served with no gzip `Content-Encoding`. If the response is still gzipped, check for `gzip_static always`, dynamic gzip policy, or an upstream/fronting proxy compressing it.

### 15.9. Verify Decoded Body

```bash
curl --compressed -sS \
  -H 'Accept-Encoding: gzip' \
  http://127.0.0.1:18080/assets/app.js
```

Displayed output must match the original `app.js`.

### 15.10. Brotli Request If Module Is Installed

If `app.js.br` exists and the Brotli static module is loaded:

```bash
curl -sS -D - -o /dev/null \
  -H 'Accept-Encoding: br' \
  http://127.0.0.1:18080/assets/app.js
```

Expect `Content-Encoding: br`. If absent, check module loading, `brotli_static`, artifact path, and error logs. If your curl build lacks Brotli decoding, you can still inspect response headers via curl, and use a Brotli-aware client to check the body.

### 15.11. Test Missing Compressed File

Temporarily move the lab gzip file:

```bash
mv app.js.gz app.js.gz.disabled
```

Resend the gzip request. If dynamic gzip filter is enabled, Nginx may dynamically compress the source; otherwise, the response may be identity. Restore the file:

```bash
mv app.js.gz.disabled app.js.gz
```

Never perform this on a live production release.

### 15.12. Read Logs and File Sizes

```bash
tail -n 30 /tmp/nginx-compression-lab/logs/access.log
wc -c /tmp/nginx-compression-lab/www/assets/app.js*
```

Cross-check `Content-Encoding`, `Content-Type`, and file sizes. Access logs show the sent encoding via `$sent_http_content_encoding`.

### 15.13. Stop the Lab

```bash
nginx -s quit \
  -c /tmp/nginx-compression-lab/nginx.conf \
  -p /tmp/nginx-compression-lab/
```

Confirm the lab Nginx stopped before removing the directory. Never run the default stop command against production Nginx.

## 16. Common Issues and Diagnostics

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| `gzip_static` not working | Module not built/loaded or directive disabled | `nginx -V`, `nginx -T`, error log |
| Nginx reports `unknown directive "gzip_static"` | `gzip_static` module absent | Build options or dynamic module package |
| Gzip request gets identity | Client didn't send gzip, missing `.gz`, or wrong path | `Accept-Encoding`, `root`/`alias`, filesystem |
| Non-gzip client receives compressed bytes | `gzip_static always` used | Switch to `on` or verify all clients support it |
| Brotli directive unknown | Brotli module not loaded | Module package, `load_module`, ABI |
| `br` request lacks `Content-Encoding: br` | Module/artifact/negotiation mismatch | `Accept-Encoding`, `brotli_static`, `.br` file |
| MIME type is `application/gzip` | Direct request to `.gz` URI instead of original URI | Request URL, `location`, `Content-Type` |
| Browser reports decode error | `Content-Encoding` mismatches bytes or corrupt artifact | `gzip -t`, Brotli decode, response headers |
| Some clients get stale assets | `.gz`/`.br` out of sync with source or stale cache | Build artifact hashes, release atomicity, CDN cache |
| CDN serves gzip to `br`/identity-only clients | Missing `Vary` or cache ignores `Vary` | `gzip_vary`, Brotli module headers, CDN cache key |
| Response double-compressed | Upstream already encoded or wrong filter chain | Upstream headers, `Content-Encoding`, filter config |
| Compression spikes CPU | Dynamic compression/excessive quality | Compression level, static artifacts, metrics |
| Compressed file larger than original | Content already compressed or tiny file | Measure ratios, exclude asset from compression |
| File exists on disk, Nginx cannot read it | Permissions/path/symlinks | `namei`, `ls -l`, worker user |
| Brotli module fails to load after upgrade | Incompatible module ABI/package | Nginx version, module package, build flags |
| Cache variants mix up | Missing `Vary` or proxy/CDN ignores it | Response headers and cache configuration |

### 16.1. Ordered Diagnostics

1. Confirm client sends proper `Accept-Encoding`.
2. Check whether binary/modules support `gzip_static` or Brotli.
3. Verify directives inside the matched context.
4. Determine paths of source and compressed files.
5. Check worker read permissions on artifacts.
6. Confirm `Content-Encoding` and `Content-Type`.
7. Confirm `Vary: Accept-Encoding`.
8. Confirm compressed files decode cleanly and match source.
9. Check caches/CDNs if responses differ across clients.
10. Measure CPU/bytes before and after to verify net gains.

### 16.2. Validate Modules Before Reloading

Always run:

```bash
nginx -t
```

If Brotli directives are added without the module loaded, the config test fails. Never reload when tests fail. Restore a valid config or install/load the proper module first.

## 17. Applied Exercises with Answers

### Exercise 1. What Does `gzip_static` Do?

Nginx receives a request for `/assets/app.js` and the client sends `Accept-Encoding: gzip`. `app.js.gz` exists. What does `gzip_static on` do?

**Answer:** Nginx serves the precompressed `app.js.gz` for URI `app.js` and sends `Content-Encoding: gzip`. The client decodes the representation.

### Exercise 2. Does `gzip_static` Compress on Its Own?

If `.gz` does not exist yet, does `gzip_static` generate it automatically?

**Answer:** No. The module only checks/serves pre-existing artifacts. A build pipeline must create `.gz` files; if dynamic `gzip` is enabled, the filter may compress source as a fallback.

### Exercise 3. `on` vs. `always`

What is the difference between `gzip_static on` and `gzip_static always`?

**Answer:** `on` serves compressed files only when the client accepts gzip. `always` serves gzip files regardless of `Accept-Encoding`; unsupported clients may fail to decode them.

### Exercise 4. `Content-Type`

Nginx serves `app.js.gz` for URI `app.js`. What should `Content-Type` be?

**Answer:** `application/javascript` matching the original resource. `Content-Encoding` is `gzip`; never change `Content-Type` to `application/gzip`.

### Exercise 5. `Content-Encoding`

A `.br` file is served to the client. What is the encoding header?

**Answer:** `Content-Encoding: br`. The header must match the actual byte format.

### Exercise 6. `Vary`

Why do gzip and identity responses require `Vary: Accept-Encoding`?

**Answer:** Shared caches/CDNs need to distinguish representations by request header so they do not serve gzip bytes to unsupported clients or mix variants.

### Exercise 7. `gzip_vary`

What is the `gzip_vary on` directive used for?

**Answer:** Allows Nginx to add `Vary: Accept-Encoding` when `gzip`, `gzip_static`, or `gunzip` is active.

### Exercise 8. Brotli Module

Does every Nginx binary include the `brotli_static` directive?

**Answer:** No. Brotli is typically provided by an add-on module/package. Check build options, `load_module`, and version compatibility.

### Exercise 9. Static vs. Dynamic Brotli

How do `brotli_static` and `brotli on` differ?

**Answer:** `brotli_static` serves prebuilt `.br` files; `brotli on` enables dynamic response compression via the module filter.

### Exercise 10. New Source, Stale Gzip

You deploy a new `app.js` while leaving an old `app.js.gz`. Can gzip and identity clients receive different content?

**Answer:** Yes. Both representations are out of sync. Build and publish both source and compressed variants together in the same release.

### Exercise 11. JPEG Resources

Should a JPEG file be gzipped again?

**Answer:** Usually no. JPEG is already compressed internally; gzip typically saves almost nothing or inflates size while spending CPU/build time.

### Exercise 12. `Accept-Encoding` q-Value

A client sends `Accept-Encoding: gzip;q=1, br;q=0`. May Brotli be sent?

**Answer:** No. `q=0` indicates the client rejects `br`. The server must select another accepted coding or identity per negotiation.

### Exercise 13. Dynamic Brotli Level

Does raising the Brotli quality level always make requests faster?

**Answer:** No. It may shrink bytes yet increase dynamic compression CPU/time. For static assets, precompressing in the build shifts cost off runtime.

### Exercise 14. Unknown `gzip_static` Directive

Nginx reports `unknown directive "gzip_static"`. What should you check?

**Answer:** `nginx -V`, dynamic module package, `load_module`, and which binary the service actually executes.

### Exercise 15. Double Compression

The upstream already sent `Content-Encoding: gzip`, and Nginx tries to compress the response again. What is the risk?

**Answer:** Incorrect encoding/filter behavior or needless recompression. Check upstream headers and filter chains; never manually attach a misleading `Content-Encoding`.

### Exercise 16. `Content-Encoding: br` with Gzip Bytes

What happens on the client?

**Answer:** The client tries to decode the bytes as Brotli while the payload is gzip, causing a decode error. Headers must match artifact formats.

### Exercise 17. Cache HIT with Wrong Encoding

A CDN serves a gzip representation to a client sending only `identity`. What is a common cause?

**Answer:** The cache failed to separate `Accept-Encoding`, `Vary` was missing/stripped, or the CDN ignores `Vary`. Inspect edge responses and cache keys.

### Exercise 18. Compression and TLS

Do Gzip/Brotli replace HTTPS?

**Answer:** No. Gzip/Brotli only compress; TLS encrypts and authenticates connections. They solve completely different problems.

## 18. Deployment Checklist

### Modules and Configuration

- [ ] Inspected Nginx binary/version using `nginx -V`.
- [ ] `gzip_static` module is built in or dynamically loaded.
- [ ] Brotli directives are used only when the corresponding module is present.
- [ ] Dynamic modules are compatible with the current binary and package.
- [ ] `gzip_static on` selected for standard client negotiation.
- [ ] Avoided `always` unless every client is controlled.
- [ ] `gzip_vary on` enabled when using gzip/static gzip.
- [ ] Brotli responses verified for `Vary: Accept-Encoding`.

### Build Artifacts

- [ ] `.gz`/`.br` files built from the exact release sources.
- [ ] Source and compressed variants published together.
- [ ] `gzip -t` and decompression comparisons succeeded.
- [ ] Brotli artifacts decoded and compared against source.
- [ ] Compressed files are not pointlessly larger than sources.
- [ ] Asset URLs include content hashes/versions for long caching.
- [ ] Pipeline skips recompressing inherently compressed formats.

### HTTP Responses

- [ ] `Accept-Encoding` negotiates properly.
- [ ] `Content-Encoding` matches compressed bytes.
- [ ] `Content-Type` stays the original resource's MIME type.
- [ ] `Vary` separates encoding variants.
- [ ] Identity clients receive uncompressed representations appropriately.
- [ ] No double compression occurs.
- [ ] `ETag`/`Last-Modified`/cache headers suit variants.

### Operations and Security

- [ ] Workers have read permission on both source and compressed files.
- [ ] Artifacts originate from trusted pipelines with integrity checks.
- [ ] Releases update atomically to avoid source/compressed mismatches.
- [ ] CDNs/shared caches honor `Vary`.
- [ ] Compression side-channels evaluated for responses with secrets and attacker-controlled input.
- [ ] HTTPS/TLS configured independently.
- [ ] Ran `nginx -t` and checked error logs after reload.

### Testing and Measurement

- [ ] Tested gzip, `br`, and identity with appropriate clients.
- [ ] Confirmed `Content-Encoding` and `Content-Type`.
- [ ] Confirmed `Vary: Accept-Encoding`.
- [ ] Verified decoded body matches source.
- [ ] Measured source/gzip/br file sizes.
- [ ] Measured CPU and latency if using dynamic compression.
- [ ] Checked CDN/cache variants post-deploy.
- [ ] Tested rollback if compressed artifacts fail.

## 19. Summary

`gzip_static` lets Nginx serve prebuilt gzip files instead of compressing content per request. `app.js.gz` serves URI `app.js` when clients accept gzip; Nginx sends `Content-Encoding: gzip` while preserving the original resource's `Content-Type`. Compressed files must be built, verified, and deployed atomically alongside their sources.

Brotli can serve static `.br` files or compress responses dynamically when the corresponding module is installed. It is not included in every Nginx binary; check packages, build options, `load_module`, and version compatibility. When both gzip and Brotli are active, test content negotiation rather than assuming one algorithm always takes precedence.

Caching layers must distinguish representations by `Accept-Encoding` via `Vary`. Verify `Content-Type`, `Content-Encoding`, `Vary`, file integrity, filesystem permissions, and release consistency. Precompression cuts runtime CPU and transfer bytes, yet effectiveness must be measured per asset group; recompressing already-compressed content or serving stale artifacts degrades both performance and correctness.

## References

- [NGINX — ngx_http_gzip_static_module](https://nginx.org/en/docs/http/ngx_http_gzip_static_module.html)
- [NGINX — ngx_http_gzip_module](https://nginx.org/en/docs/http/ngx_http_gzip_module.html)
- [NGINX — ngx_http_core_module: types](https://nginx.org/en/docs/http/ngx_http_core_module.html#types)
- [Google — Brotli: A general-purpose data compressor](https://github.com/google/brotli)
- [ngx_brotli — NGINX Brotli module](https://github.com/google/ngx_brotli)
- [RFC 9110 — HTTP Semantics: Content Codings](https://www.rfc-editor.org/rfc/rfc9110)
- [RFC 9111 — HTTP Caching and Vary](https://www.rfc-editor.org/rfc/rfc9111)