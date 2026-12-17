# Serving Internal Content via internal and X-Accel-Redirect

An application has reports, invoices, or attachments that only logged-in users may download. If the application reads each file itself and streams all bytes through application workers, large downloads consume application resources and increase latency. Nginx can take over file delivery after the application authenticates the user and decides which file may be downloaded.

The standard mechanism is an **internal location combined with the `X-Accel-Redirect` header**. The application returns an internal URI in a response header. Nginx performs an internal redirect to a location marked `internal`, maps that URI to a file on disk, and serves the file directly. The user remains on the original download URL; the internal URI and filesystem path never need to be exposed publicly.

This lesson belongs to the **Static Content** chapter of the `NETWORK_PROXY_NGINX` module. The module practices using Nginx as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS; content extends into caching, WebSocket, gRPC, access control, rate limiting, logging, and troubleshooting errors in front of backends. The focus here is **how to protect static files in private storage, use `internal` to restrict access paths, and use `X-Accel-Redirect` so Nginx sends files after the backend grants permission**.

After learning, you will be able to:

- Explain internal requests and internal redirects in Nginx.
- Distinguish `internal` from user authentication/authorization mechanisms.
- Describe the flow where the application returns `X-Accel-Redirect` and Nginx serves the file.
- Configure an internal `location` using `alias` or `root`.
- Distinguish internal URIs from filesystem paths.
- Design safe file ID mapping and prevent path traversal.
- Control `Content-Type`, `Content-Disposition`, caching, rate limits, and byte ranges.
- Check file read permissions, symlinks, SELinux/AppArmor, and direct access controls.
- Observe internal redirects via access/error logs and test with `curl`.
- Build a private file download lab where the application does not stream file contents itself.

## 1. The Private File Serving Problem

Suppose an application exposes a public URL:

```text
GET https://files.example.test/download/INV-2026-0042
```

A user requests downloading invoice `INV-2026-0042`. The application must check:

1. Is the user authenticated?
2. Is the user authorized to view this invoice?
3. Does the invoice exist and is it in a downloadable state?
4. Where does the corresponding physical file live in private storage?
5. What filename, content type, and cache policy should be sent to the client?

If valid, the application can return a response like:

```http
HTTP/1.1 200 OK
X-Accel-Redirect: /_protected/invoices/2026/INV-2026-0042.pdf
Content-Type: application/pdf
Content-Disposition: attachment; filename="invoice-0042.pdf"
Cache-Control: private, no-store
```

Nginx receives `X-Accel-Redirect`, switches the request internally to `/_protected/invoices/2026/INV-2026-0042.pdf`, and locates the file in the configured storage directory. The application only decides permissions and which file to serve; Nginx performs the file byte transfer.

### 1.1. Overall Processing Flow

```mermaid
sequenceDiagram
    participant U as User
    participant N as Nginx
    participant A as Application
    participant F as Private file storage
    U->>N: GET /download/INV-2026-0042
    N->>A: Proxy request + authentication info
    A->>A: Authenticate and check file permissions
    A->>A: Look up ID to controlled storage path
    A-->>N: 200 + X-Accel-Redirect: /_protected/...
    Note over N: Internal redirect to internal location
    N->>F: Open file in storage root
    F-->>N: File bytes
    N-->>U: File response
```

Users must not call internal URIs directly. They only call the public endpoint `/download/...`; the backend decides whether to emit `X-Accel-Redirect`.

### 1.2. Why Not Keep Private Directories Inside the Web Root?

If sensitive files sit beneath the public document root, users can guess URLs and download files without going through the application's authorization step.

Example path that should not be public:

```text
/var/www/html/private/invoices/INV-2026-0042.pdf
```

Instead, place files outside the document root:

```text
/srv/app-private/invoices/2026/INV-2026-0042.pdf
```

The Nginx worker has read permission on this storage area, while public URLs do not map to it directly. The internal location serves solely as a configured internal access path after the application grants access.

### 1.3. Components Have Distinct Responsibilities

| Component | Responsibility |
| --- | --- |
| Application | Authenticates, authorizes, looks up file IDs, and decides which file may be downloaded |
| `X-Accel-Redirect` header | Instructs Nginx to internally redirect to the target URI |
| `location` with `internal` | Allows only internal requests to enter the file-serving area |
| `alias` or `root` | Maps the URI to a filesystem path |
| Nginx static file handler | Reads and transfers files, supporting appropriate HTTP behaviors |
| Filesystem/OS | Enforces read permissions, directory traverse permissions, and file integrity |

No component fully replaces the responsibility of another. `internal` does not authenticate users, and placing files outside the web root does not guarantee the backend checked permissions properly.

## 2. Internal Requests and the internal Directive

The `internal` directive may only be placed inside a `location` of the HTTP core module:

```nginx
location /_protected/ {
    internal;
}
```

When an external client sends a direct request to a URI matching this location, Nginx returns **404 Not Found**. For internal requests, Nginx permits processing that location.

Sources that generate internal requests include:

- Requests internally redirected by `error_page`.
- Requests handled via `index`, `random_index`, or `try_files`.
- Requests redirected by the `rewrite` directive.
- Requests redirected by the `X-Accel-Redirect` header from an upstream.
- Certain internal subrequests such as `auth_request`, `mirror`, SSI, or related modules.

Therefore, `internal` does not mean "accessible only by backend A." It means "clients cannot reach this location with an external HTTP request; Nginx's internal redirect mechanisms can enter it."

### 2.1. Direct Access Is Denied

Given:

```nginx
location /_protected/ {
    internal;
    alias /srv/app-private/;
}
```

Client sends:

```bash
curl -i https://files.example.test/_protected/invoices/2026/INV-2026-0042.pdf
```

Expected result:

```http
HTTP/1.1 404 Not Found
```

The 404 here is intentional so the file access path is not disclosed. It does not indicate whether the file exists; external requests are rejected before using the file-serving location.

### 2.2. An Internal Redirect Is Not an HTTP Redirect

Internal redirects occur inside Nginx. Browsers do not receive `301`, `302`, `307`, or `308` responses changing the URL.

| Characteristic | Internal Redirect | HTTP Redirect |
| --- | --- | --- |
| Who performs it? | Nginx inside request processing | Client/browser per response |
| Typical header | `X-Accel-Redirect` from upstream | `Location` |
| Does browser change URL? | No | May change URL per status code |
| Does client send a new request? | No extra round trip to a different URL | Sends a new request to the target URL |
| Can it enter `location internal`? | Yes | External requests to internal URIs still get 404 |

For example, `X-Accel-Redirect: /_protected/file.pdf` does not make the browser show `/_protected/file.pdf`. The browser remains on the original public URL such as `/download/INV-2026-0042`.

### 2.3. Internal Redirect Loop Limits

Nginx caps the number of internal redirects per request; exceeding the limit terminates the request with 500. This prevents configurations from bouncing infinitely between locations.

Common causes of loops:

- Backend always returns the same `X-Accel-Redirect` pointing to a location that proxies back to that backend.
- `error_page` redirects to a URI that keeps triggering the same error.
- `try_files` and `rewrite` bounce requests back and forth between locations.
- An internal location proxies to an upstream that emits a wrong redirect.

When encountering 500 with an internal redirection cycle error in the error log, trace the URI/location chain to locate the cycle.

## 3. How Does X-Accel-Redirect Work?

`X-Accel-Redirect` is a special response header handled by the Nginx HTTP proxy module from upstreams. The header value is the **target URI for an internal redirect**, not a filesystem path and not a public URL.

Example:

```http
X-Accel-Redirect: /_protected/reports/2026/report-01.pdf
```

Nginx uses that URI to match a location. If the location has `internal`, the internal request is allowed to proceed. Then `alias` or `root` resolves the file on disk.

### 3.1. X-Accel-Redirect Is Handled by Default

With the HTTP proxy module, Nginx processes `X-Accel-Redirect` from upstreams by default. `X-Accel-*` headers are not forwarded out to clients by default.

The `proxy_ignore_headers` directive can disable processing of special headers:

```nginx
location /legacy-download/ {
    proxy_pass http://application;

    # Do not process X-Accel-Redirect from this upstream.
    proxy_ignore_headers X-Accel-Redirect;
}
```

Use this only when that endpoint must not trigger internal redirects or when policy requires disabling it. Never add this directive to a location serving files via `X-Accel-Redirect`, as it will cause Nginx to ignore the internal redirect instruction.

Distinguish:

- `proxy_ignore_headers X-Accel-Redirect;` disables Nginx interpreting the header to perform an internal redirect.
- `proxy_hide_header` controls which response headers are stripped before sending to the client; `X-Accel-*` headers are already hidden by default.
- `proxy_pass_header` allows forwarding a normally hidden header; it is not needed for Nginx to process `X-Accel-Redirect`.

### 3.2. Header Value Must Be an Internal URI

Correct:

```http
X-Accel-Redirect: /_protected/reports/report-01.pdf
```

Incorrect for this mechanism:

```http
X-Accel-Redirect: /srv/app-private/reports/report-01.pdf
```

The second line is a filesystem path, not a URI. Nginx treats the header value as a URI for location matching, not as a command to open an arbitrary absolute path on disk.

Never put a full URL such as `https://files.example.test/...` into this header. Use an internal URI starting with `/` that is mapped in Nginx configuration.

### 3.3. X-Accel-Redirect Is Not an Authorization Mechanism

Nginx does not know which user is allowed to download an invoice or report. The backend must authenticate and check permissions before returning the header.

If the backend returns `X-Accel-Redirect` for an unauthorized file, Nginx will serve that file per configuration. If an untrusted upstream can set this header, it could direct Nginx to access other internal URIs permitted by Nginx.

Therefore:

- Trust only upstreams authorized to issue file paths.
- Never blindly copy client-sent headers into response headers.
- Never let users choose internal URIs or filesystem paths.
- Enforce per-file authorization in the application before emitting the header.
- Restrict which internal locations an upstream can reach.
- Separate upstreams/locations when multiple applications have different trust levels.

## 4. Mapping URIs to Files Using alias and root

After internally redirecting to the target URI, Nginx must determine the actual path on the filesystem. Two common directives are `alias` and `root`.

### 4.1. alias Replaces the Location-Matched URI Portion

Example:

```nginx
location /_protected/ {
    internal;
    alias /srv/app-private/;
}
```

Internal URI:

```text
/_protected/invoices/2026/INV-2026-0042.pdf
```

Maps to:

```text
/srv/app-private/invoices/2026/INV-2026-0042.pdf
```

Nginx strips the `/_protected/` prefix matched by the location and appends the remainder to the alias path. Thus, trailing slashes on the location and alias must be designed consistently.

### 4.2. root Appends the URI to the Document Root

If using:

```nginx
location /_protected/ {
    internal;
    root /srv/app-private;
}
```

URI:

```text
/_protected/invoices/2026/INV-2026-0042.pdf
```

Maps to:

```text
/srv/app-private/_protected/invoices/2026/INV-2026-0042.pdf
```

`root` appends the entire URI to the root path. If you want to omit the `/_protected/` prefix from the filesystem path, `alias` is usually clearer.

### 4.3. Comparing alias and root

| Directive | Path Construction | Example URI | File Looked Up |
| --- | --- | --- | --- |
| `alias /srv/app-private/;` | Replaces location prefix with alias path | `/_protected/a/b.pdf` | `/srv/app-private/a/b.pdf` |
| `root /srv/app-private;` | Appends full URI to root path | `/_protected/a/b.pdf` | `/srv/app-private/_protected/a/b.pdf` |

Never reuse the same mapping example for both directives without accounting for the URI prefix; doing so easily creates duplicate path segments or points to the wrong directory.

### 4.4. Trailing Slashes on location and alias

Typical configuration:

```nginx
location /_protected/ {
    internal;
    alias /srv/app-private/;
}
```

When a prefix location ends with a trailing slash, `alias` should also end with a trailing slash so the remaining URI is appended cleanly. If the location lacks a trailing slash or uses a regex location, alias rules differ; verify the specific configuration and `$request_filename` in a test environment.

### 4.5. Named Locations Can Serve Other Internal Redirects

Nginx also supports named locations, such as `@private_file`, often used in `error_page` or internal flows. However, `X-Accel-Redirect` operates on URIs; for serving files, using an explicit URI like `/_protected/...` is easier to inspect and less error-prone.

## 5. Designing Safe Internal URIs

Never let clients send arbitrary filenames and concatenate them straight into `X-Accel-Redirect`. Use business IDs or opaque tokens and have the application look up controlled file records.

### 5.1. Mapping IDs to Storage Paths

Example application flow:

```text
Client request:
  /download/INV-2026-0042

Application:
  1. Authenticate session/token.
  2. Look up invoice by ID.
  3. Verify user has read permission for invoice.
  4. Retrieve storage_key stored in database.
  5. Construct internal URI from validated storage_key.
  6. Return X-Accel-Redirect.
```

Example final header:

```http
X-Accel-Redirect: /_protected/invoices/2026/INV-2026-0042.pdf
```

IDs do not have to match filenames. The application can use UUIDs or separate storage identifiers mapped to internal object keys. Never rely on sequential IDs as security; authorization must still be checked for every request.

### 5.2. Never Concatenate User Input Directly into Filesystem Paths

Avoid patterns like:

```python
# Unsafe: filename comes directly from the request.
path = "/srv/app-private/" + request.args["filename"]
```

Without strict validation, input can contain path separators, traversal segments like `..`, encoded characters, or unintended filenames. The result can be reading files outside storage bounds.

Safer approach: look up metadata by ID and retrieve a system-managed storage key:

```python
# Illustrative logic; query function must enforce access permissions.
record = repository.find_file(file_id=request.path_params["file_id"])

if record is None or not policy.can_read(current_user, record):
    return not_found()

storage_key = record.storage_key  # System-generated/stored value
internal_uri = "/_protected/" + storage_key
return Response(
    status=200,
    headers={"X-Accel-Redirect": internal_uri},
)
```

This snippet illustrates the flow only. In real applications, ensure `storage_key` originates from trusted data, is normalized, and cannot resolve outside the permitted prefix.

### 5.3. Checking Path Traversal and URI Normalization

Nginx normalizes URIs during location processing, yet the backend must still validate header values it emits. Do not rely on Nginx's URI normalization as a substitute for application-level validation.

Safeguards:

- Emit URIs only under a fixed internal prefix.
- Use IDs or storage keys looked up from the database.
- Reject paths containing `..`, control characters, or invalid encodings.
- Never allow clients to select filesystem paths or internal URIs.
- Never permit response headers to contain CR/LF or user-controlled values.
- Check symlinks and filesystem permissions if other processes can modify storage.
- Keep private storage outside the web root with no other public locations pointing to it.

### 5.4. Separating File Categories with Multiple Internal Locations

You can separate routes by document category:

```nginx
location /_protected/invoices/ {
    internal;
    alias /srv/app-private/invoices/;
}

location /_protected/avatars/ {
    internal;
    alias /srv/app-private/avatars/;
}

location /_protected/exports/ {
    internal;
    alias /srv/app-private/exports/;
}
```

Each group can have distinct filesystem permissions, cache policies, content types, and rate limits. Backends may only emit URIs belonging to categories they are authorized to serve. Avoid creating one overly broad internal location when upstreams have differing trust levels.

### 5.5. Missing Files and Read Permission Errors

If the internal URI maps to a non-existent file, Nginx returns 404. If the worker lacks read permission on the file or traverse permission on directories, 403 or filesystem errors appear in the error log depending on the situation.

Distinguish:

- 404 because a client called an internal location directly.
- 404 because the file does not exist after an internal redirect.
- 403 because of filesystem permissions or access rules.
- 500 because of an internal redirect loop or handler configuration error.
- 502/504 when failing to receive a valid response from the application before the internal redirect.

Never solve errors by granting broad read permissions across the whole directory tree. Inspect the worker user/group and grant least-privilege permissions.

## 6. Complete Nginx Configuration for Protected Downloads

A typical configuration has three parts:

1. Application upstream receiving public URLs and checking authorization.
2. Public location proxying requests to the application.
3. Internal location mapping backend-issued URIs to files on disk.

Example:

```nginx
http {
    upstream file_application {
        server 127.0.0.1:8080;
    }

    server {
        listen 443 ssl;
        server_name files.example.test;

        ssl_certificate     /etc/nginx/certs/files-fullchain.pem;
        ssl_certificate_key /etc/nginx/certs/files-privkey.pem;

        # Public endpoint: application authenticates and selects file.
        location /download/ {
            proxy_pass http://file_application;

            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_connect_timeout 3s;
            proxy_read_timeout 30s;
        }

        # This URI may only be reached via internal redirect.
        location /_protected/ {
            internal;
            alias /srv/app-private/;

            sendfile on;
            default_type application/octet-stream;
        }
    }
}
```

Suppose the backend returns:

```http
X-Accel-Redirect: /_protected/invoices/2026/INV-2026-0042.pdf
Content-Type: application/pdf
Content-Disposition: attachment; filename="invoice-0042.pdf"
Cache-Control: private, no-store
```

Nginx maps the URI to:

```text
/srv/app-private/invoices/2026/INV-2026-0042.pdf
```

and delivers the file to the client. The client stays on `/download/...`; it never needs to know internal URIs or storage roots.

### 6.1. Why Does proxy_pass Have No URI Suffix?

In the example:

```nginx
location /download/ {
    proxy_pass http://file_application;
}
```

`proxy_pass` has no URI portion after the hostname, so Nginx passes the request URI to the upstream in its original form (after Nginx URI processing rules). The backend receives `/download/INV-2026-0042` and uses that route to authorize.

If written as `proxy_pass http://file_application/;`, the trailing `/` changes how Nginx replaces the location prefix in upstream requests. Understand `proxy_pass` URI rules before adding a trailing slash.

### 6.2. Separating Public Routes and Internal Routes

Two locations must remain clearly distinct:

```nginx
location /download/ {
    proxy_pass http://file_application;
}

location /_protected/ {
    internal;
    alias /srv/app-private/;
}
```

- `/download/` is the endpoint users call; it goes through application authorization.
- `/_protected/` is the internal URI the backend instructs Nginx to serve once authorized.
- Never create another public location using `root` or `alias` pointing to `/srv/app-private/`.
- Never allow the backend to return URIs outside the designed internal prefix.

### 6.3. Multiple Applications and Trust Boundaries

When multiple upstreams exist, do not assume every upstream should be able to emit `X-Accel-Redirect` to every file area. Partition areas by location and storage root:

```nginx
location /_protected/billing/ {
    internal;
    alias /srv/private-billing/;
}

location /_protected/hr/ {
    internal;
    alias /srv/private-hr/;
}
```

The billing backend may only emit URIs in the billing area; the HR backend may only issue URIs in the HR area. Separating routes does not validate headers by itself, but it limits blast radius when upstream configurations and header permissions are managed separately.

## 7. Response Headers, Caching, and Rate Limiting

After Nginx performs the internal redirect, the file response still needs proper metadata so the browser displays or downloads it correctly.

### 7.1. Content-Type and Content-Disposition

`Content-Type` describes the content type:

```http
Content-Type: application/pdf
```

`Content-Disposition` controls how the browser handles the file:

```http
Content-Disposition: attachment; filename="invoice-0042.pdf"
```

- `attachment` instructs the browser to download the file instead of preferring inline display.
- `inline` allows the browser to render it if the content type is supported.
- `filename` is the suggested download filename.

Filenames should be generated or sanitized by the backend from trusted metadata. Never insert raw client-supplied names into the header; strip CR/LF, path separators, and control characters to prevent response header injection.

If no `Content-Type` comes from the upstream, Nginx infers the MIME type from the `types` table or uses `default_type`. For sensitive content or user-uploaded files, `application/octet-stream` can be chosen to keep browsers from interpreting it as active content; the decision depends on file types and product requirements.

### 7.2. Caching for Private Files

For documents containing user data, backends typically return:

```http
Cache-Control: private, no-store
```

Meaning:

- `private`: response is intended only for the user's private cache, not shared caches.
- `no-store`: caches must not store the response per HTTP caching policy.

Never turn on public proxy caching for protected downloads just because static files are normally cacheable. If caching is needed, design cache keys tied properly to identity/authorization, purge policies, and guard against one user receiving another user's file.

The Nginx proxy module also interprets `X-Accel-Expires`, `Expires`, and `Cache-Control` from upstreams for caching when `proxy_cache` is configured. You can disable handling of certain headers with `proxy_ignore_headers`, but understand the impact across the entire endpoint.

### 7.3. X-Accel-Limit-Rate

Applications can emit `X-Accel-Limit-Rate` to ask Nginx to throttle response transfer speed:

```http
X-Accel-Limit-Rate: 262144
```

The value is in bytes per second; the example corresponds to roughly 256 KiB/s. This can be helpful when enforcing quotas or throttling specific file types.

Never let users decide the rate-limit header. The backend must choose values by policy, while also tracking concurrent downloads and aggregate bandwidth so per-request throttling does not still exceed system capacity.

### 7.4. Byte Ranges and Download Resumption

Nginx's static file handler supports byte ranges for static files. Clients can request a chunk:

```http
Range: bytes=0-1023
```

A successful range response typically includes:

```http
HTTP/1.1 206 Partial Content
Accept-Ranges: bytes
Content-Range: bytes 0-1023/500000
```

Byte ranges allow browsers to resume or fetch chunks when supported by clients. However, if a file can be overwritten while a client downloads multiple parts, different ranges might come from different file versions. For files requiring strict integrity, use immutable names/versions, `ETag`, or `Last-Modified` so clients can verify representations.

### 7.5. HEAD Requests

HTTP `HEAD` requests response metadata without sending the response body. Nginx's static handler can return headers such as `Content-Length`, `Last-Modified`, and `ETag` without transferring the entire file.

The public application endpoint must also support `HEAD` if clients check metadata on download URLs. The lab below demonstrates both `GET` and `HEAD`; the backend must still enforce authorization before emitting `X-Accel-Redirect`.

## 8. Hardening Private Storage

Protected downloads require defense in depth across application authorization, URI routing, filesystem permissions, and response policies.

### 8.1. Place Storage Outside the Document Root

Example:

```text
Public web root:
  /var/www/files-site/public/

Private storage:
  /srv/app-private/
    invoices/
    avatars/
    exports/
```

Never create symlinks from the public web root into private storage. Never declare another public location with `root` or `alias` pointing into the same private directory. Inspect the default virtual host and all other server blocks to prevent unintended exposure.

### 8.2. Nginx Worker Read Permissions

The Nginx worker needs:

- Traverse (`execute`) permission on parent directories.
- `read` permission on served files.
- No write permission on storage if Nginx only serves downloads.

For example, on Linux, directories can belong to a dedicated group of which the worker is a member; permissions should be least-privilege. Never use `chmod -R 777` to resolve 403 errors.

If SELinux or AppArmor is active, valid Unix permissions alone may not suffice. Check OS security policies/contexts and audit logs. Mounted volumes/containers also require matching permissions and labels.

### 8.3. Controlling Symlinks

If storage may contain symlinks created by applications or users, assess the risk of symlinks pointing outside the private root. Nginx provides `disable_symlinks` in the HTTP core module; example:

```nginx
location /_protected/ {
    internal;
    alias /srv/app-private/;

    disable_symlinks if_not_owner from=/srv/app-private;
}
```

This directive must be tested against your OS, filesystem, and deployment setup. It can add file-check overhead and does not replace preventing applications from creating unsafe symlinks. If symlinks are unnecessary, filesystem policies disallowing symlink creation inside storage are simpler to enforce.

### 8.4. Do Not Leak Sensitive Information in Responses

Inspect response headers:

- Never expose filesystem paths such as `/srv/app-private/...`.
- Never embed access tokens, session IDs, or personal data in filenames.
- Never allow `X-Accel-Redirect` to be forwarded out to clients as a regular header.
- Set `Cache-Control: private, no-store` on files that must stay private.
- Set `Content-Disposition` with sanitized filenames.
- Avoid error messages that overly distinguish "file does not exist" from "user lacks permission" when ID enumeration is a risk.

Never log `Authorization`, `Cookie`, or tokens in access logs. For correlation, use a request ID instead of logging credentials.

### 8.5. Every Download Method Must Pass Authorization

The application must verify permissions for every request, including:

- `GET` downloading the file.
- `HEAD` fetching metadata.
- `Range` requests fetching partial content.
- Retries or resume requests after client disconnects.

Never hand long-lived internal URIs to clients and let them call them directly; internal URIs are strictly an intra-request Nginx mechanism. If a product requires time-limited signed URLs, that is a separate authorization design requiring dedicated tokens, expiration, and replay controls.

### 8.6. Be Careful When Multiple Upstreams Can Emit X-Accel-Redirect

Nginx processes `X-Accel-Redirect` from upstreams in the proxy module. If an application only returns JSON yet might return arbitrary headers, consider disabling header processing in that location:

```nginx
location /api/ {
    proxy_pass http://general_api;
    proxy_ignore_headers X-Accel-Redirect;
}
```

Retain `X-Accel` processing only on endpoints/upstreams designed to issue file redirects. This is a critical trust boundary when multiple services share an Nginx instance.

## 9. Logging and Diagnosing Internal Redirects

A protected download has at least two phases: the request to the application upstream and the internal redirect to the file. Logs should help distinguish the original URL from the current URI after Nginx redirects internally.

Example:

```nginx
log_format protected_download
    'time="$time_iso8601" '
    'request_id="$request_id" '
    'remote="$remote_addr" '
    'request="$request" '
    'request_uri="$request_uri" '
    'uri="$uri" '
    'filename="$request_filename" '
    'status=$status '
    'upstream="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_time="$upstream_response_time" '
    'request_time="$request_time" '
    'bytes=$body_bytes_sent '
    'type="$sent_http_content_type"';

access_log /var/log/nginx/protected-download.log protected_download;
error_log  /var/log/nginx/error.log warn;
```

Useful variables:

| Variable | Meaning |
| --- | --- |
| `$request_uri` | Original request URI, including query string |
| `$uri` | Current normalized URI; may change after internal redirect |
| `$request_filename` | Filesystem path matching the current URI per `root`/`alias` |
| `$upstream_addr` | Upstream address contacted |
| `$upstream_status` | HTTP status from upstream |
| `$upstream_response_time` | Upstream response time |
| `$request_time` | Total request processing time |
| `$body_bytes_sent` | Body bytes sent to client |
| `$sent_http_content_type` | `Content-Type` sent to client |
| `$request_id` | Request ID correlating Nginx logs with application logs |

`$request_uri` shows which endpoint the client called; `$uri` can reflect the internal URI after redirect. Depending on log timing and Nginx version, correlate with error logs and upstream logs to confirm the exact execution path. Never log `$http_authorization` or cookies.

### 9.1. Signals to Check

- 404 when calling the internal URI directly: `internal` is blocking as designed.
- 404 after calling a valid download endpoint: check the URI returned by the backend, alias mapping, and whether the file exists.
- 403: check filesystem permissions, directory traverse permissions, SELinux/AppArmor, and access rules.
- 500 with internal redirection cycle: check the X-Accel URI and `rewrite`/`error_page` chains.
- 502: application upstream failed to return a valid response or connection failed.
- 504: application did not respond within timeout.
- Response returns JSON/HTML instead of file: verify the backend emitted the exact `X-Accel-Redirect` header and Nginx did not ignore it via `proxy_ignore_headers`.
- Response exposes internal URI or filesystem path: review header forwarding and upstream configuration.

### 9.2. Observing File Download Performance

Track:

- Upstream authorization duration.
- Total request time.
- Bytes sent and transfer rate.
- Concurrent downloads and file size distribution.
- Rates of 401/403/404/5xx.
- Client disconnect rates mid-download.
- Access log volume and write throughput.
- Disk I/O, page cache, file descriptors, and network throughput.

The goal is identifying which stage is slow: application permission checks, filesystem reads, or file transfer from Nginx to clients.

## 10. Lab: Protected Downloads with Python and Nginx

This lab builds a small HTTP application on loopback. The application checks a bearer token and maps ID `demo` to a fixed internal URI. Nginx proxies requests to the application; upon receiving `X-Accel-Redirect`, Nginx serves the file from private storage.

The lab uses local HTTP to focus on the internal redirect flow. Never expose listeners to public networks or use sample tokens in production.

### 10.1. Prepare the Private File

On a Linux machine with Nginx and Python 3:

```bash
sudo mkdir -p /srv/app-private/demo
printf 'This is a private file.\n' | sudo tee /srv/app-private/demo/hello.txt >/dev/null
```

Determine the Nginx worker's user/group from Nginx config and running processes. Grant directory traverse and file read permissions to that user/group. For example, if workers belong to `www-data`:

```bash
sudo chgrp -R www-data /srv/app-private
sudo chmod 750 /srv/app-private /srv/app-private/demo
sudo chmod 640 /srv/app-private/demo/hello.txt
```

Group names depend on the distribution; replace `www-data` with the actual group. Never grant write permissions to Nginx workers when only file serving is required.

### 10.2. Create the Authorization Application

Create `file_app.py` in the lab directory:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

FILES = {
    "/download/demo": "/_protected/demo/hello.txt",
}
LAB_TOKEN = "lab-token"


class DownloadHandler(BaseHTTPRequestHandler):
    def handle_download(self, send_body):
        if self.headers.get("Authorization") != f"Bearer {LAB_TOKEN}":
            self.send_response(401)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            if send_body:
                self.wfile.write(b"Unauthorized\n")
            return

        request_path = urlsplit(self.path).path
        internal_uri = FILES.get(request_path)

        if internal_uri is None:
            self.send_response(404)
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            if send_body:
                self.wfile.write(b"Not found\n")
            return

        # Only emit URIs looked up from the allowlist above.
        self.send_response(200)
        self.send_header("X-Accel-Redirect", internal_uri)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header(
            "Content-Disposition",
            'attachment; filename="hello.txt"',
        )
        self.send_header("Cache-Control", "private, no-store")
        self.end_headers()

    def do_GET(self):
        self.handle_download(send_body=True)

    def do_HEAD(self):
        self.handle_download(send_body=False)


server = ThreadingHTTPServer(("127.0.0.1", 18080), DownloadHandler)
print("Lab application listening on 127.0.0.1:18080")
server.serve_forever()
```

The application permits only a single sample ID. The hardcoded token is solely for this lab; real applications must use proper authentication, sessions/tokens, and authorization policies. The allowlist illustrates that clients cannot pass arbitrary filesystem paths.

Run the application:

```bash
python3 file_app.py
```

### 10.3. Create a Standalone Nginx Configuration for the Lab

Create `nginx-lab` and a log directory:

```bash
mkdir -p nginx-lab/logs
```

Create `nginx-lab/nginx.conf`:

```nginx
worker_processes 1;
pid logs/nginx.pid;
error_log logs/error.log info;

events {
    worker_connections 128;
}

http {
    log_format lab_download
        'request="$request" request_uri="$request_uri" uri="$uri" '
        'filename="$request_filename" status=$status '
        'upstream="$upstream_addr" upstream_status="$upstream_status" '
        'request_time=$request_time bytes=$body_bytes_sent';

    access_log logs/access.log lab_download;
    sendfile on;

    upstream file_application {
        server 127.0.0.1:18080;
    }

    server {
        listen 127.0.0.1:18081;
        server_name localhost;

        location /download/ {
            proxy_pass http://file_application;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_connect_timeout 2s;
            proxy_read_timeout 10s;
        }

        location /_protected/ {
            internal;
            alias /srv/app-private/;
            default_type application/octet-stream;
        }
    }
}
```

The listener binds only `127.0.0.1:18081`; the backend binds only `127.0.0.1:18080`. This is a local lab. Production setups need TLS, hostnames, certificates, firewalls, and matching file permissions.

### 10.4. Validate and Start the Lab Instance

From the directory containing `nginx-lab`:

```bash
nginx -p "$PWD/nginx-lab/" -c nginx.conf -t
nginx -p "$PWD/nginx-lab/" -c nginx.conf
```

If the Nginx binary requires an absolute path for prefix, pass the absolute path to `nginx-lab`. Do not reload a running production instance; the commands above start a separate lab instance with its own PID and logs.

### 10.5. Valid Request: Download File

```bash
curl -i \
  -H 'Authorization: Bearer lab-token' \
  http://127.0.0.1:18081/download/demo
```

Expected results:

- HTTP status `200 OK`.
- Body `This is a private file.`.
- `Content-Type` and `Content-Disposition` matching the application response.
- `Cache-Control: private, no-store`.
- Client never needs to know `/_protected/...`.

Nginx processed `X-Accel-Redirect` and read the file from `/srv/app-private/demo/hello.txt`.

### 10.6. Missing Token: Application Denies

```bash
curl -i http://127.0.0.1:18081/download/demo
```

Expected result is `401 Unauthorized`. The backend does not emit `X-Accel-Redirect`, so Nginx never accesses the file.

### 10.7. Calling the Internal URI Directly: Nginx Blocks

```bash
curl -i http://127.0.0.1:18081/_protected/demo/hello.txt
```

Expected result is `404 Not Found`. This is the key verification confirming the internal location cannot be requested directly by clients.

### 10.8. ID Not in Allowlist

```bash
curl -i \
  -H 'Authorization: Bearer lab-token' \
  http://127.0.0.1:18081/download/unknown
```

The application returns `404 Not Found` because the ID is not in the mapping. Nginx receives no internal URI for any other file.

### 10.9. Test HEAD and Range

HEAD:

```bash
curl -I \
  -H 'Authorization: Bearer lab-token' \
  http://127.0.0.1:18081/download/demo
```

Range:

```bash
curl -i \
  -H 'Authorization: Bearer lab-token' \
  -H 'Range: bytes=0-4' \
  http://127.0.0.1:18081/download/demo
```

For the sample file, `Range: bytes=0-4` requests the first 5 bytes. When processed as a valid range request, Nginx can return `206 Partial Content` and `Content-Range`. The backend still verifies the token before returning the internal redirect.

### 10.10. Read Access Log and Error Log

```bash
tail -f nginx-lab/logs/access.log
```

```bash
tail -f nginx-lab/logs/error.log
```

Compare the original request URI, post-redirect URI, request filename, upstream status, timings, and byte counts. When calling the internal URI directly, the access log shows 404; when calling the valid endpoint, the upstream returns 200 and Nginx serves the file.

### 10.11. Stop the Lab Instance

Stop the lab Nginx instance with:

```bash
nginx -p "$PWD/nginx-lab/" -c nginx.conf -s quit
```

Stop the Python server with `Ctrl+C` in its terminal. Delete the lab directory and sample files when no longer needed; verify exact paths before deleting.

## 11. Common Errors and How to Handle Them

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Client calling internal URI gets 404 | `internal` directive is working properly | Check whether client is calling the public endpoint instead of the internal URI |
| Public endpoint returns application response instead of file | Backend did not send `X-Accel-Redirect`, wrong header, or ignored via `proxy_ignore_headers` | Inspect upstream response/headers and proxy location config |
| Public endpoint returns 404 | ID missing, backend denied, or file missing after internal redirect | Check ID, header URI, alias mapping, and filesystem |
| 403 after internal redirect | Worker lacks file read/directory traverse permission or OS policy blocks | Check owner/group/mode, SELinux/AppArmor, and error log |
| 500 with internal redirection cycle | Header points back to proxy route or `rewrite`/`error_page` loops | Trace URI/location chain and break the loop |
| 502 Bad Gateway | Nginx cannot connect to application or upstream returned invalid response | Check backend listener, upstream address, and error log |
| 504 Gateway Timeout | Application took too long to authorize/look up file or upstream hung | Check `proxy_connect_timeout`, `proxy_read_timeout`, and backend latency |
| Wrong file contents returned | Wrong `alias`/`root` mapping or header URI points to wrong file | Check `$request_filename`, URI, and actual path |
| Browser displays PDF instead of downloading | `Content-Disposition` missing or set to `inline` | Check response headers from the application |
| Browser downloads file with strange name | Wrong filename header or unsafe characters | Generate filename from trusted metadata and check encoding |
| Response may be cached unintentionally | Missing `Cache-Control` or misconfigured proxy cache | Check `Cache-Control`, `X-Accel-Expires`, and proxy cache policy |
| Range request returns 200 instead of 206 | Client did not send `Range`, static handler did not handle range, or upstream handled response | Check request headers, internal redirect, and `Content-Range` |
| HEAD returns 501 | Application does not support `HEAD` on public endpoint | Implement `HEAD` and enforce the same authorization as `GET` |
| `X-Accel-Redirect` exposed to client | Header manually passed through or another gateway altered response | Check `proxy_pass_header`/`proxy_hide_header` and response path |
| File exists yet Nginx reports permission denied | Parent directory traverse permissions, mount, SELinux/AppArmor, or symlink policy | Check Nginx error log and OS audit logs |
| Only certain files fail | Wrong storage key, unexpected URI encoding, or symlink | Check DB record, normalized URI, alias, and file metadata |
| File remains downloadable after logout | Client/shared cache or authorization skipped on some requests | Check cache headers, cookies/tokens, and all methods/Range routes |
| Unrelated API upstream can access private files | Untrusted upstream allowed to emit `X-Accel-Redirect` | Restrict trust boundary and apply `proxy_ignore_headers` where unneeded |
| File modified while client downloads ranges | Storage key points to a mutable file | Use immutable object/versions and validators like `ETag`/`Last-Modified` |

### 11.1. Investigation Sequence

1. Call the public endpoint and confirm the request reaches the right virtual host.
2. Verify the application authenticates successfully and emits the proper `X-Accel-Redirect`.
3. Confirm the header URI falls under the expected internal prefix.
4. Check that the location has `internal` and `alias`/`root` maps accurately.
5. Verify the file exists, the worker has read permission, and OS policies permit access.
6. Inspect `$request_uri`, `$uri`, `$request_filename`, `$upstream_status`, and the error log.
7. Check response headers, cache policy, `Range`, and `Content-Disposition`.
8. Call the internal URI directly from a client to verify Nginx still returns 404.

Never bypass authorization just to "test whether a file is readable" in a real environment. Check filesystem permissions as the Nginx worker user or test with a non-sensitive lab file.

## 12. Production Deployment Checklist

1. **Storage:** store private files outside the document root with no public alias or symlinks pointing there.
2. **Authorization:** backend authenticates the user and checks per-file read permission on every request.
3. **ID mapping:** look up file IDs/opaque tokens from trusted metadata; never accept filesystem paths from clients.
4. **Internal URI:** emit URIs only under a fixed prefix, such as `/_protected/`.
5. **Internal location:** place `internal;` on every location serving private files.
6. **Path mapping:** verify exact `alias`/`root`, trailing slashes, and `$request_filename`.
7. **Upstream trust:** permit only trusted backends to emit `X-Accel-Redirect`; consider `proxy_ignore_headers` on other endpoints.
8. **Filesystem:** grant least-privilege traverse/read permissions to workers; avoid write permissions unless needed.
9. **Symlinks:** control symlink creation and evaluate `disable_symlinks` where appropriate.
10. **Headers:** set `Content-Type`, `Content-Disposition`, and sanitized filenames.
11. **Caching:** choose `Cache-Control` per data sensitivity; avoid shared caches unless keys/authorization are verified safe.
12. **Range/HEAD:** ensure `GET`, `HEAD`, `Range`, and resume requests all pass authorization.
13. **Rate limiting:** use `X-Accel-Limit-Rate` or appropriate limits if bandwidth throttling is needed.
14. **Logging:** log request ID, original URI, current URI, filename, upstream status, request time, and bytes; never log tokens.
15. **Error handling:** distinguish 401/403/404/500/502/504 and prevent internal redirect cycles.
16. **Testing:** verify direct internal URIs return 404, unauthenticated requests are denied, and valid requests download the exact file.
17. **Performance:** measure disk I/O, `sendfile`, network throughput, download concurrency, and file descriptors.
18. **Operations:** validate configs with `nginx -t`, review `nginx -T`, deploy to staging, and verify rollback.
19. **Multiple services:** separate internal prefixes/storage roots along trust boundaries when multiple applications exist.
20. **File lifecycle:** manage versions, deletion, retention, and access revocation when documents are withdrawn.

## 13. Practice Exercises with Answers

**Question 1.** What does the `internal` directive do?

**Answer:** It restricts a location so only Nginx internal requests can enter it. Clients calling that URI directly receive 404 Not Found.

**Question 2.** Does `internal` authenticate logged-in users by itself?

**Answer:** No. The backend must authenticate the user and verify file read permission before returning `X-Accel-Redirect`.

**Question 3.** Is the value of `X-Accel-Redirect` a filesystem path or a URI?

**Answer:** It is an internal URI for Nginx to perform an internal redirect, e.g., `/_protected/reports/a.pdf`. Nginx uses location matching and `alias`/`root` to resolve the file.

**Question 4.** Why does the browser still display `/download/42` after the file is served?

**Answer:** `X-Accel-Redirect` triggers an internal redirect inside Nginx, not an HTTP redirect returning `Location` for the browser to issue a new request.

**Question 5.** What is the difference between `alias` and `root`?

**Answer:** `alias` replaces the location-matched URI portion with the alias path; `root` appends the full URI to the root path.

**Question 6.** With location `/_protected/` and `alias /srv/app-private/`, what path does `/_protected/a.pdf` map to?

**Answer:** `/srv/app-private/a.pdf`.

**Question 7.** If using `root /srv/app-private` for the same URI, where is the file looked up?

**Answer:** `/srv/app-private/_protected/a.pdf`, because `root` appends the entire URI to the root path.

**Question 8.** What does `proxy_ignore_headers X-Accel-Redirect;` do?

**Answer:** It disables Nginx's processing of `X-Accel-Redirect` for internal redirects. Never put it on endpoints that rely on this mechanism.

**Question 9.** Why should you never concatenate a `filename` query parameter directly into the internal URI?

**Answer:** User input may include path traversal, encoded characters, or filenames outside the permitted area. Look up IDs in trusted metadata and enforce authorization.

**Question 10.** If a file exists yet Nginx returns 403, what should be checked?

**Answer:** File read permissions, parent directory traverse permissions, worker user/group, mount permissions, SELinux/AppArmor, and symlink policy.

**Question 11.** What are the units of `X-Accel-Limit-Rate: 262144`?

**Answer:** Bytes per second, roughly equivalent to 256 KiB/s.

**Question 12.** Which header tells the browser to download the file instead of preferring inline display?

**Answer:** `Content-Disposition: attachment; filename="..."`.

**Question 13.** Why do protected downloads typically return `Cache-Control: private, no-store`?

**Answer:** To prevent shared caches or browsers from storing responses containing private data. Specific policies must match security and product requirements.

**Question 14.** When a client sends a `Range` request, does authorization still need to run?

**Answer:** Yes. Every request, including `Range` and resume requests, must go through authorization checks.

**Question 15.** Which variables can access logs use to compare the original URI and post-redirect URI?

**Answer:** `$request_uri` retains the original request URI; `$uri` is the current URI and may change after an internal redirect.

**Question 16.** An unrelated API upstream returns `X-Accel-Redirect`. How should this be handled?

**Answer:** Do not allow that upstream to trigger internal redirects; apply `proxy_ignore_headers X-Accel-Redirect` on appropriate endpoints and isolate trust boundaries.

## 14. Operational Summary

The protected download flow can be summarized as:

```text
Client
  |
  | GET /download/<file-id>
  v
Nginx public location
  |
  | proxy_pass
  v
Application
  |
  | Authenticate + authorize + resolve trusted file ID
  | X-Accel-Redirect: /_protected/<storage-key>
  v
Nginx internal redirect
  |
  | internal location + alias/root
  v
Private filesystem
  |
  | file bytes
  v
Client
```

Three boundaries to keep clear:

- **Authorization belongs to the application:** only the backend knows whether a user may view a document.
- **Internal URIs belong to Nginx:** `internal` blocks direct client calls to the location; `X-Accel-Redirect` transfers requests there.
- **Read access belongs to the filesystem/OS:** workers can only read files the operating system permits.

**Conclusion:** `X-Accel-Redirect` allows the application to decide access rights and target files while Nginx performs an internal redirect to serve files from private storage. Combined with `internal`, `alias`/`root`, least-privilege filesystem permissions, appropriate response headers, and layered logging, systems can deliver large files efficiently without exposing storage paths. Security still depends on backend authorization and ensuring only trusted upstreams can issue internal URIs.

## References

- [Nginx — ngx_http_core_module: internal, root, alias](https://nginx.org/en/docs/http/ngx_http_core_module.html)
- [Nginx — ngx_http_proxy_module: X-Accel-Redirect and proxy_ignore_headers](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
- [Nginx — ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html)
- [Nginx — ngx_http_headers_module](https://nginx.org/en/docs/http/ngx_http_headers_module.html)
- [Nginx — How nginx processes a request](https://nginx.org/en/docs/http/request_processing.html)
- [Nginx — Serving static content](https://nginx.org/en/docs/beginners_guide.html#static)
