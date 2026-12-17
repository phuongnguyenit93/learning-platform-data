# Using curl to Check Status, Headers, Cookies, and Content

## 1. HTTP Testing with curl

When deploying Nginx as a web server or reverse proxy, you must inspect responses from the client's perspective. A page opening in a browser is not enough to prove the configuration works properly. Nginx might return the wrong status, omit security headers, set cookies with wrong attributes, redirect to the wrong hostname, or send content that does not match `Content-Type`.

curl is a command-line tool that sends requests to a URL and displays responses. It supports HTTP/1.1, HTTP/2, HTTP/3 depending on build version, TLS, proxies, cookies, redirects, uploads, and many other protocols. For Nginx, curl is useful for checking:

- HTTP status codes and redirects.
- Response headers such as `Content-Type`, `Cache-Control`, `Location`, `Set-Cookie`, and security headers.
- Request headers such as `Host`, `Authorization`, `Accept`, and `X-Forwarded-For`.
- Cookie jars and session flows.
- Text, HTML, JSON, downloaded files, or error response content.
- Virtual hosts, locations, reverse proxies, and upstreams.
- TLS certificates, SNI, and protocol negotiation.
- DNS, TCP connect, TLS handshake, TTFB, and total timing.
- Behavior that can be automated in scripts or CI.

This lesson belongs to the **Testing** chapter of the **NETWORK_PROXY_NGINX** module. The module practices Nginx as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS; extending to caching, WebSocket, gRPC, access control, rate limiting, logging, and diagnosing errors before backends.

### Learning Objectives

After this lesson, you will be able to:

1. Send HTTP requests with curl using different methods and request headers.
2. Read status codes, response headers, and response bodies.
3. Distinguish GET, HEAD, POST, PUT, PATCH, DELETE, and OPTIONS during testing.
4. Check JSON, HTML, downloaded files, and error responses.
5. Save, resend, and inspect cookies.
6. Verify redirects, virtual hosts, Host headers, and TLS SNI.
7. Verify cache, CORS, and security headers.
8. Measure request timing and separate connection phases.
9. Write shell assertions with clear exit codes for CI.
10. Spin up a local Nginx lab to repeat checks.

## 2. How Does curl Work?

A basic request:

~~~bash
curl http://127.0.0.1:8080/
~~~

curl parses the URL, connects to the target address, sends the request, receives the response, and writes the body to standard output. If the response includes headers, the command prints only the body by default. Use appropriate options to see more information.

### 2.1. Common Options

| Option | Effect |
| --- | --- |
| -i, --include | Print response headers before body |
| -I, --head | Send a HEAD request and retrieve response headers only |
| -v, --verbose | Display connection details, request headers, and response headers |
| -s, --silent | Mute progress meter and standard messages |
| -S, --show-error | When combined with -s, still display errors |
| -D FILE | Write response headers to a file; use -D - to print to stdout |
| -o FILE | Write response body to a file |
| -O | Save body using filename from URL |
| -w FORMAT | Print metadata such as status code and timing after the request |
| -L, --location | Follow redirects |
| -b, --cookie | Read cookies from a file or send a cookie string |
| -c, --cookie-jar | Write received cookies to a file |
| -H, --header | Add a request header |
| -X, --request | Specify HTTP method |
| --data-binary | Send request body preserving exact bytes |
| --data-urlencode | URL-encode data sent in query or body |
| --connect-timeout | Limit connection establishment time |
| --max-time | Limit total request time |
| --compressed | Advertise compression support and automatically decompress supported responses |

On Windows PowerShell 5.1, `curl` may be an alias for `Invoke-WebRequest`. Use **curl.exe** to invoke the real curl program. Examples below use common curl syntax on Linux/macOS; in PowerShell, substitute `curl.exe` for `curl` when needed.

### 2.2. Viewing Both Headers and Body with -i

~~~bash
curl -i http://127.0.0.1:8080/
~~~

The output looks like:

~~~http
HTTP/1.1 200 OK
Server: nginx
Content-Type: text/html
Content-Length: 42
Connection: keep-alive

<h1>Nginx is running</h1>
~~~

The top section is the status line and response headers. A blank line separates headers from the body. The body may be HTML, JSON, text, binary, or empty.

### 2.3. -I Is Not Identical to GET

~~~bash
curl -I http://127.0.0.1:8080/
~~~

`-I` sends a HEAD request. Per HTTP semantics, the server returns headers similar to GET without sending the response body. However, an application or reverse proxy might handle HEAD differently from GET, or even not support HEAD.

When you need to check the actual response a user receives from GET, use GET with `-i` or separate headers/body using `-D` and `-o`. Do not conclude GET is working based solely on HEAD.

### 2.4. Viewing Details with -v

~~~bash
curl -v https://example.com/
~~~

Verbose output usually shows:

- Resolved IP address.
- TCP connection.
- TLS handshake and certificate verification.
- Sent request line and request headers.
- Received status line and response headers.

Greater-than signs generally indicate outgoing request data; less-than signs indicate response headers; asterisks indicate connection/TLS info. Exact formatting depends on the curl version.

Verbose output can expose Authorization, Cookie, query strings, or sensitive data. Before sharing output in tickets/chats, redact credentials and private information.

### 2.5. Separating Response Headers, Body, and Metadata

~~~bash
curl -sS \
  -D response-headers.txt \
  -o response-body.json \
  -w 'status=%{http_code}\ncontent_type=%{content_type}\nsize=%{size_download}\ntime_total=%{time_total}\n' \
  https://api.example.test/v1/profile
~~~

- `response-headers.txt` holds response headers.
- `response-body.json` holds the body.
- `-w` prints metadata after the request completes.
- `-sS` suppresses extra output while still showing curl errors.

If you use `-D -`, headers are printed to stdout. If the body is also written to stdout, the two parts may interleave; separate them into files or use `-i` when viewing directly.

## 3. Checking HTTP Status Codes

Status codes indicate the result of processing a request in HTTP. With an Nginx reverse proxy, determine whether the status was generated by Nginx, returned by an upstream, or returned by a layer in front of Nginx.

### 3.1. Status Groups

| Group | Meaning | Examples |
| --- | --- | --- |
| 1xx | Informational | 100 Continue, 101 Switching Protocols |
| 2xx | Success | 200 OK, 201 Created, 204 No Content |
| 3xx | Redirect or cache validation | 301, 302, 304, 307, 308 |
| 4xx | Request/client/policy error | 400, 401, 403, 404, 405, 413, 429 |
| 5xx | Server/gateway error | 500, 502, 503, 504 |

A status code does not explain its own root cause. For instance, 502 may be caused by an upstream refusing connections, resetting, returning a malformed response, or DNS/network issues. Cross-check error logs, access logs, and the backend.

### 3.2. Extracting Only the Status Code with -w

~~~bash
curl -sS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8080/healthz
~~~

Example output:

~~~text
200
~~~

`/dev/null` discards the body on Linux/macOS. On Windows, use `NUL` as the output sink:

~~~powershell
curl.exe -sS -o NUL -w "%{http_code}" http://127.0.0.1:8080/healthz
~~~

### 3.3. curl Exit Code and HTTP Status Are Two Different Things

By default, curl can complete successfully at the transport layer even if the server returns 404 or 500. In that case:

- Exit code 0: the request succeeded at the curl/network level.
- HTTP status 404/500: the response at the HTTP layer is an error per application semantics.

Use `--fail` to make curl return a non-zero exit code for HTTP responses of 400 and above. `--fail-with-body` also reports failure while retaining the response body for investigation; this option is available from curl 7.76.0.

~~~bash
curl --fail-with-body -sS https://api.example.test/health
~~~

Do not use exit code 0 to conclude an endpoint returned 2xx without checking the status. Conversely, do not confuse curl exit code 22 with HTTP status code 22.

### 3.4. Checking Multiple Endpoints

~~~bash
for path in /healthz /api/status /missing; do
  printf '%-20s ' "$path"
  curl -sS -o /dev/null -w '%{http_code}\n' "http://127.0.0.1:8080$path"
done
~~~

Example:

~~~text
/healthz             200
/api/status          404
/missing             404
~~~

This is a simple smoke test. For endpoints requiring authentication, send headers/cookies per policy and do not hardcode secrets in scripts.

## 4. Checking Request Headers and Response Headers

Headers affect virtual hosts, content negotiation, caching, authentication, CORS, and proxy behavior. Both client-sent headers and server-returned headers must be verified.

### 4.1. Sending Request Headers with -H

~~~bash
curl -i \
  -H 'Accept: application/json' \
  -H 'X-Test-Client: curl-lab' \
  https://api.example.test/v1/status
~~~

Nginx or upstreams can use headers to pick a representation, enforce policy, or log. Do not send spoofed identity headers like `X-Forwarded-For` in production to bypass access control. When testing RealIP/forwarded headers, use a lab and clearly define which proxies are trusted.

### 4.2. Checking Content-Type and Content-Length

~~~bash
curl -sS -D - -o /dev/null \
  -w 'status=%{http_code}\ncontent_type=%{content_type}\nsize=%{size_download}\n' \
  https://example.test/
~~~

`Content-Type` indicates the media type of the response. Examples:

- `text/html; charset=utf-8`
- `application/json`
- `text/plain`
- `image/png`
- `application/octet-stream`

`Content-Length` is the body size in bytes if sent by the server. For compressed, streaming, or chunked-transfer responses, this header may be absent or may not reflect the uncompressed data size.

### 4.3. Checking Security Headers

Commonly inspected headers:

| Header | Purpose |
| --- | --- |
| Strict-Transport-Security | Instructs browsers to prefer HTTPS for the hostname per policy |
| Content-Security-Policy | Restricts content sources the browser is allowed to load |
| X-Content-Type-Options: nosniff | Prevents certain types of MIME sniffing |
| X-Frame-Options | Controls page embedding in frames on supporting browsers |
| Referrer-Policy | Controls referrer information sent |
| Permissions-Policy | Restricts certain browser features |

Inspect the response:

~~~bash
curl -sS -D - -o /dev/null https://www.example.test/
~~~

Do not merely check whether a header exists. Inspect whether its value matches policy, whether it is duplicated, and whether Nginx and the upstream conflict. For HSTS, enable it only for hostnames serving HTTPS stably and understand the impact of `includeSubDomains`/`preload`.

### 4.4. Checking Duplicate Headers

~~~bash
curl -sS -D - -o /dev/null https://www.example.test/
~~~

A header like `Set-Cookie` can appear multiple times with each line having its own meaning. Some headers can be combined per HTTP rules, though you should not blindly concatenate every header into one string. Pay special attention to headers added by both Nginx and an upstream, such as `Cache-Control` or `Access-Control-Allow-Origin`.

### 4.5. Checking Request Headers Forwarded by Nginx

Create a test upstream that echoes back request headers or logs them. Send:

~~~bash
curl -i \
  -H 'X-Debug-Trace: trace-lab-001' \
  -H 'X-Forwarded-Proto: https' \
  https://app.example.test/debug/headers
~~~

Then inspect which headers the backend received. Do not assume Nginx automatically forwards every header as desired: `proxy_set_header` can override certain headers, and hop-by-hop headers follow special rules.

If Nginx runs behind a load balancer, do not trust `X-Forwarded-For`/`X-Forwarded-Proto` sent directly by clients. Configure trusted proxy ranges and normalize forwarded headers at the edge.

## 5. Checking Response Body and Content

### 5.1. Reading Body Directly

~~~bash
curl -sS https://api.example.test/v1/profile
~~~

Use `-i` if both headers and body are needed:

~~~bash
curl -i https://api.example.test/v1/profile
~~~

### 5.2. Checking JSON

~~~bash
curl -sS \
  -H 'Accept: application/json' \
  https://api.example.test/v1/profile | jq .
~~~

`jq` parses and formats JSON for readability. If JSON is invalid, `jq` exits non-zero. You can write assertions:

~~~bash
curl -fsS https://api.example.test/v1/profile \
  | jq -e '.id == 42 and .role == "learner"'
~~~

`-f` makes curl fail on HTTP 4xx/5xx. `jq -e` exits non-zero if the expression evaluates to false/null or the data fails to parse.

### 5.3. Checking Exact Text Body

~~~bash
curl -fsS http://127.0.0.1:8080/healthz
~~~

If the health endpoint returns `ok`, you can compare the output:

~~~bash
body=$(curl -fsS http://127.0.0.1:8080/healthz)
test "$body" = "ok"
~~~

Shell command substitution strips trailing newlines; if exact byte verification is required, save the body to a file and use an appropriate comparison tool.

### 5.4. Checking HTML Content

~~~bash
curl -fsS https://www.example.test/ \
  | grep -F '<title>Example Portal</title>'
~~~

This is a basic string check, not an HTML parser. HTML can be minified, have attributes reordered, or render content via JavaScript. curl receives only the initial HTML response; it does not execute JavaScript like a browser.

### 5.5. Downloading Files and Checking Size

~~~bash
curl -fS -o report.pdf https://files.example.test/report.pdf
file report.pdf
wc -c report.pdf
~~~

`-o` saves the response body to a file. `-O` uses the filename from the URL. Do not overwrite important files during testing; choose an isolated lab path.

### 5.6. Checking Compression

~~~bash
curl --compressed -sS -D - -o response.txt https://www.example.test/
~~~

`--compressed` asks the server to use a compression encoding supported by curl and automatically decompresses the body. The `Content-Encoding` header may be `gzip` or `br` depending on the build/server. The decompressed body file size differs from the bytes transferred over the network; inspect `size_download` and headers when analyzing.

### 5.7. Empty Body and Status 204

~~~bash
curl -i -X DELETE https://api.example.test/v1/items/42
~~~

A `204 No Content` response has no body. Do not treat an empty body as an error if the status and endpoint contract specify it. For resource-creating POST requests, typically check 201, `Location`, and body per the API contract.

## 6. Checking Cookies and Sessions

Cookies are usually sent by the server in responses via `Set-Cookie` and resent by the client via the `Cookie` request header. With an Nginx reverse proxy, verify that cookies are preserved, domain/path are rewritten properly if configured, and security attributes are not lost.

### 6.1. Viewing Set-Cookie

~~~bash
curl -i https://app.example.test/login
~~~

A response can contain multiple `Set-Cookie` lines. Each line usually sets a separate cookie. Example:

~~~http
Set-Cookie: session_id=lab-value; Path=/; HttpOnly; Secure; SameSite=Lax
Set-Cookie: theme=dark; Path=/; Max-Age=3600; SameSite=Lax
~~~

Common attributes:

- `Secure`: send cookie only over HTTPS.
- `HttpOnly`: browser-side JavaScript cannot read the cookie via `document.cookie`.
- `SameSite`: controls cookie sending in certain cross-site contexts.
- `Path`: restricts paths for which the browser sends the cookie.
- `Domain`: specifies hostnames/subdomains receiving the cookie; host-only if Domain is omitted.
- `Max-Age` or `Expires`: cookie lifetime.

curl can store and resend cookies using its cookie engine, but it does not simulate all browser policies such as SameSite, CORS, or JavaScript.

### 6.2. Saving Cookies to a Cookie Jar

~~~bash
curl -i -c cookies.txt https://app.example.test/login
~~~

`-c` enables the cookie jar and writes cookies returned by the server into `cookies.txt`. This is how you test multi-step sessions without manually copying cookie values.

### 6.3. Resending Cookies from a Cookie Jar

~~~bash
curl -i -b cookies.txt https://app.example.test/account
~~~

`-b` reads cookies from a file and sends those matching the URL according to cookie rules. You can combine `-b` and `-c` to read old cookies and update new ones:

~~~bash
curl -i -b cookies.txt -c cookies.txt https://app.example.test/account
~~~

### 6.4. Testing a Session Flow

A test flow:

1. Call the login endpoint.
2. Save `Set-Cookie` with `-c`.
3. Call a session-protected endpoint with `-b`.
4. Check status and body.
5. Call the logout endpoint.
6. Verify the cookie/session is invalidated per application contract.

Example:

~~~bash
curl -sS -c cookies.txt -o login-body.json \
  -w 'login_status=%{http_code}\n' \
  -X POST \
  -H 'Content-Type: application/json' \
  --data-binary '{"username":"demo","password":"lab-password"}' \
  https://app.example.test/login

curl -sS -b cookies.txt -o account.json \
  -w 'account_status=%{http_code}\n' \
  https://app.example.test/account
~~~

Credentials in the example are lab data only. Do not put real passwords directly in shell history, scripts, or CI logs. Use a secret store or environment variables under proper policy; remember that command-line/process listings can also expose arguments.

### 6.5. Checking Cookie Attributes

Read response headers and verify:

- Session cookies have `HttpOnly` if JavaScript does not need to read them.
- Authentication cookies have `Secure` over HTTPS.
- `SameSite` fits login flows and cross-site integrations.
- `Domain`/`Path` are scoped tightly to the application.
- Expiration lifetime is reasonable.
- Old cookies are cleared via `Set-Cookie` with `Max-Age=0` or a past `Expires` on logout.

Do not inspect only cookie name/value. A cookie with the right value but missing `Secure` or `HttpOnly` can still be a security vulnerability.
## 7. Testing HTTP Methods and Request Bodies

### 7.1. GET and Query Strings

GET is commonly used to read resources. Use `-G` to place data from `--data-urlencode` into the query string:

~~~bash
curl -G \
  --data-urlencode 'q=nginx reverse proxy' \
  --data-urlencode 'page=2' \
  https://search.example.test/api
~~~

curl encodes query values. Avoid manually concatenating strings when parameters contain spaces, `&`, Unicode, or special characters.

### 7.2. POST JSON

~~~bash
curl -i \
  -X POST \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data-binary '{"name":"demo","enabled":true}' \
  https://api.example.test/v1/items
~~~

`Content-Type` describes the media type of the request body. `Accept` describes the response type the client wants. These are two different directions.

Recent curl versions offer `--json` to send JSON and automatically add appropriate JSON headers. If scripts must run across multiple machines, check `curl --version` and option support before using it. `--data-binary` sends exact body bytes; `-d` has its own form-data handling rules.

### 7.3. PUT, PATCH, and DELETE

~~~bash
curl -i -X PUT \
  -H 'Content-Type: application/json' \
  --data-binary '{"name":"updated"}' \
  https://api.example.test/v1/items/42
~~~

~~~bash
curl -i -X PATCH \
  -H 'Content-Type: application/json' \
  --data-binary '{"enabled":false}' \
  https://api.example.test/v1/items/42
~~~

~~~bash
curl -i -X DELETE https://api.example.test/v1/items/42
~~~

`-X` only sets the method string. It does not generate a body, add `Content-Type`, or guarantee the server supports the method. Check the API contract and `405`/`Allow` responses when a method is disallowed.

### 7.4. OPTIONS and Allow

~~~bash
curl -i -X OPTIONS https://api.example.test/v1/items
~~~

The response may include `Allow` listing supported methods. OPTIONS is also used in CORS preflight; when testing CORS, send `Origin` and `Access-Control-Request-Method`/`Headers` as a browser does.

### 7.5. Uploading Bodies

~~~bash
curl -i \
  -X POST \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @sample.bin \
  https://upload.example.test/files
~~~

The `@` character tells curl to read content from a file. For multipart forms:

~~~bash
curl -i \
  -F 'description=lab file' \
  -F 'file=@sample.bin' \
  https://upload.example.test/upload
~~~

When uploading through Nginx, check `client_max_body_size`, request buffering, upstream timeouts, and status 413. Do not send large files or load tests into production systems without authorization.

### 7.6. Request Time Limits

~~~bash
curl -sS \
  --connect-timeout 3 \
  --max-time 15 \
  -o response.txt \
  -w 'status=%{http_code} total=%{time_total}\n' \
  https://api.example.test/slow
~~~

- `--connect-timeout` limits connection establishment time.
- `--max-time` limits the entire transfer.
- On timeout, curl returns a transport error and the status code may be `000` because a complete HTTP response was not received.

Set timeouts according to endpoint type. Short read APIs, large uploads, and long exports do not necessarily use the same limits.

## 8. Testing Redirects

### 8.1. Viewing Location Without Following

~~~bash
curl -i http://example.test/
~~~

If the response is 301 or 302, read `Location` to see the redirect target. This is the first step in verifying HTTP-to-HTTPS or canonical hostname redirects.

### 8.2. Following Redirects with -L

~~~bash
curl -i -L --max-redirs 5 http://example.test/
~~~

`-L` follows redirects; `--max-redirs` caps the number of hops. Use `-D headers.txt` to save headers from each response in the redirect chain.

### 8.3. Distinguishing 301/302 from 307/308

- 301/302 are commonly handled by clients as permanent/temporary redirects; some clients may change POST to GET due to historical compatibility behavior.
- 307/308 preserve the method and request body across redirects per HTTP semantics.
- 301/308 usually indicate permanent redirects; 302/307 usually indicate temporary ones.

When testing POST redirects, do not look only at the final response. Inspect the status and `Location` at each step to confirm method/body are handled properly.

### 8.4. Caution with Credentials When Following Redirects

Do not follow redirects to untrusted hostnames when the request contains `Authorization`, `Cookie`, or sensitive custom headers. Certain custom headers may continue being sent across redirects depending on options and curl version. Verify each `Location` and avoid `-L` on untrusted URLs with credentials.

### 8.5. Checking HTTP-to-HTTPS Redirects

~~~bash
curl -sS -D - -o /dev/null http://app.example.test/
~~~

Verify:

- Is the status 301/308 per policy?
- Does `Location` use the `https` scheme?
- Is the hostname right?
- Are path and query preserved properly?
- Does the redirect create a loop?

Then test the HTTPS destination independently:

~~~bash
curl -i https://app.example.test/
~~~

## 9. Checking Virtual Hosts, Host Headers, and Locations

### 9.1. Host Header Selecting an HTTP Virtual Host

If multiple server blocks listen on the same address/port, Nginx uses `server_name` and `Host` to select the virtual host. You can send `Host` manually:

~~~bash
curl -i \
  -H 'Host: shop.example.test' \
  http://127.0.0.1:8080/
~~~

This command connects to `127.0.0.1` while sending `Host: shop.example.test`. It is suitable for testing HTTP virtual hosts.

### 9.2. Using --resolve to Test Hostname and TLS SNI

For HTTPS, setting only the Host header is insufficient to test SNI. The TLS handshake happens before the HTTP request; SNI comes from the hostname in the URL. Use `--resolve` to map the hostname to an IP while keeping the hostname in the URL:

~~~bash
curl -i \
  --resolve shop.example.test:443:127.0.0.1 \
  https://shop.example.test/
~~~

curl connects to `127.0.0.1`, yet the URL remains `shop.example.test`. Consequently, it sends matching SNI and Host. This is the proper way to test certificates and HTTPS virtual hosts on localhost before public DNS points to the server.

### 9.3. Testing Location Matching

Suppose Nginx has these locations:

~~~nginx
location = /healthz {
    return 200 "ok\n";
}

location ^~ /assets/ {
    root /srv/www;
}

location ~* \.(php|cgi)$ {
    return 403;
}

location /api/ {
    proxy_pass http://api_backend;
}
~~~

Use curl to check each path:

~~~bash
curl -i http://127.0.0.1:8080/healthz
curl -i http://127.0.0.1:8080/assets/app.css
curl -i http://127.0.0.1:8080/test.php
curl -i http://127.0.0.1:8080/api/users
~~~

Each request should be checked against the expected location, status, response headers, and content. If results differ from expectations, inspect `nginx -T` to check the loaded configuration and location matching order.

### 9.4. Verifying Query Strings Do Not Unintentionally Alter Path Routing

~~~bash
curl -i 'http://127.0.0.1:8080/api/users?page=2&sort=name'
~~~

Nginx location matching is primarily based on the normalized URI path, not the query string, when selecting prefix/regex locations. Query strings can still be passed to upstreams and affect application logic. Quote the URL in the shell so `&` is not interpreted as backgrounding.

### 9.5. Checking Whether a Response Comes from Nginx or Upstream

Statuses and bodies can be generated by Nginx via `return`/`deny` or returned by an upstream. Cross-check:

- `Server`/`Location` headers if the system has conventions.
- `X-Request-ID` passed to the upstream.
- Access logs with `upstream_status` and `upstream_addr`.
- Error logs for connect/timeout issues.
- Distinctive bodies from Nginx or the application.

Do not rely solely on the `Server` header to conclude, because that header can be hidden, overwritten, or altered.

## 10. Checking TLS and HTTPS

### 10.1. Default Certificate Verification

~~~bash
curl -v https://app.example.test/
~~~

curl verifies the certificate chain and hostname against its default CA store. If the certificate is invalid, expired, missing intermediates, or mismatched on hostname, curl typically aborts with a TLS error instead of sending the HTTP request.

This is the desired behavior during testing. Do not use verification bypass options as a fix for production certificate errors.

### 10.2. Testing Lab Certificates with a Custom CA

If the lab uses an internal CA, specify the CA bundle:

~~~bash
curl --cacert ./lab-ca.pem -i https://app.example.test/
~~~

`--cacert` supplies the CA used to verify the server certificate. This preserves certificate and hostname verification, making it preferable to skipping verification.

### 10.3. --insecure Only in Isolated Labs

~~~bash
curl -k -i https://127.0.0.1:18443/
~~~

`-k` or `--insecure` skips peer certificate verification, including trust chain and hostname checks. Use it only temporarily in a lab against an identified endpoint. Do not put `-k` into production CI scripts because it masks certificate chain or hostname errors.

### 10.4. Checking TLS Protocol

~~~bash
curl --tlsv1.2 -i https://app.example.test/
~~~

`--tlsv1.2` sets TLS 1.2 as the minimum version; it does not always force the connection to use strictly TLS 1.2. Distinguish minimum TLS version from restricting maximum version; consult the documentation for your curl version when testing a specific protocol range.

### 10.5. Checking HTTP/2 and HTTP/3

~~~bash
curl --http2 -i https://app.example.test/
~~~

~~~bash
curl --http3-only -i https://app.example.test/
~~~

HTTP/2 and HTTP/3 options only work if the curl build includes support for them. Check:

~~~bash
curl --version
~~~

In the output, inspect the `Features` list and TLS backend info. HTTP/3 requires a build with a QUIC/HTTP/3-capable backend; not every preinstalled curl includes it.

### 10.6. Checking Certificate Hostname/SNI Before DNS Updates

~~~bash
curl -v \
  --resolve app.example.test:443:203.0.113.10 \
  https://app.example.test/
~~~

`203.0.113.10` is a documentation example address; replace it with an authorized lab/server IP. Keeping the hostname in the URL allows curl to verify the certificate name and send the right SNI.

## 11. Checking Cache and Conditional Requests

### 11.1. Checking Cache Headers

~~~bash
curl -sS -D - -o /dev/null https://static.example.test/assets/app.js
~~~

Inspect headers:

- `Cache-Control`
- `Expires`
- `ETag`
- `Last-Modified`
- `Age`
- `Vary`
- `X-Cache` or custom debug headers if configured by the system.

`Age` and `X-Cache` are not mandatory; they only appear if a cache layer or application adds those headers.

### 11.2. Conditional Requests with ETag

If the response has an `ETag`:

~~~bash
curl -i -H 'If-None-Match: "asset-v42"' \
  https://static.example.test/assets/app.js
~~~

The server may return `304 Not Modified` if the representation has not changed. 304 has no response body. Use the exact ETag received from the prior response, including quotes as present.

### 11.3. Conditional Requests with Last-Modified

~~~bash
curl -i \
  -H 'If-Modified-Since: Tue, 01 Dec 2026 10:00:00 GMT' \
  https://static.example.test/assets/app.js
~~~

Replace the timestamp with the actual `Last-Modified` value. Check 304 and accompanying headers.

### 11.4. Checking Cache Hit/Miss

Send the same request multiple times:

~~~bash
curl -sS -D - -o /dev/null https://app.example.test/catalog
curl -sS -D - -o /dev/null https://app.example.test/catalog
~~~

Compare `Age`, `X-Cache`, or cache status logs if Nginx is configured with `proxy_cache`. Do not assume the second response must be a HIT: cache key, method, cookies, authorization, `Cache-Control`, bypass/no-cache rules, and cache validity all affect the outcome.

### 11.5. Verifying Cache Does Not Store Private Responses

For endpoints returning personal/session data, inspect `Cache-Control` and cache policies. Responses with `Set-Cookie` or `Authorization` contexts usually need cautious policies. Do not look at headers alone; verify `proxy_cache_bypass`/`proxy_no_cache` and cache keys against the actual configuration.

## 12. Checking CORS and Security Behavior

### 12.1. Checking CORS Preflight

~~~bash
curl -i -X OPTIONS \
  -H 'Origin: https://frontend.example.test' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: content-type,authorization' \
  https://api.example.test/v1/orders
~~~

Inspect response headers such as:

- `Access-Control-Allow-Origin`
- `Access-Control-Allow-Methods`
- `Access-Control-Allow-Headers`
- `Access-Control-Allow-Credentials`
- `Access-Control-Max-Age`
- `Vary: Origin`

If credentials are allowed, `Access-Control-Allow-Origin` cannot use the `*` wildcard under browser CORS rules. It must return a specific allowlisted origin.

### 12.2. curl Does Not Enforce Browser CORS Policy

curl sends requests and prints responses. It does not block JavaScript from reading responses based on CORS like a browser. Therefore, curl helps check whether the server emits the right headers, but does not replace browser integration testing.

### 12.3. Checking Authentication and Authorization

Basic Auth:

~~~bash
curl -i -u demo:lab-password https://secure.example.test/private
~~~

Bearer token:

~~~bash
curl -i \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  https://api.example.test/v1/me
~~~

Do not record real tokens in shell history, terminal transcripts, or CI output. With tokens from a secret store, ensure scripts do not enable verbose/trace modes when credentials are present. Check for 401 on missing/invalid credentials and 403 when authenticated without sufficient permissions per application contract.

### 12.4. Checking Methods and Access Policy

~~~bash
curl -i -X TRACE https://app.example.test/
curl -i -X PUT https://static.example.test/assets/app.js
~~~

If a method is forbidden, check status 405/403 per policy and the `Allow` header if present. Do not run destructive methods like DELETE on production data just to test status; use an isolated fixture/lab.

## 13. WebSocket, gRPC, and Limitations of curl

curl is well-suited for testing HTTP requests/responses, headers, redirects, TLS, and certain handshakes. However, it is not a dedicated tool for every protocol proxied by Nginx.

### 13.1. WebSocket

WebSocket starts with an HTTP handshake carrying `Upgrade`/`Connection` headers in HTTP/1.1. You can observe a handshake via verbose output or send test headers, but testing sessions, frames, ping/pong, and reconnects requires a dedicated WebSocket client.

Suitable tools include `websocat` or `wscat`. For HTTP/2 WebSocket (extended CONNECT), both client and server must support that protocol; do not infer from an HTTP/1.1 handshake.

### 13.2. gRPC

gRPC uses HTTP/2, content type `application/grpc`, and framing/protobuf. curl can inspect low-level HTTP/2 connections or headers, but is not suited to constructing standard protobuf RPCs without manually building frames.

Use `grpcurl` or a protobuf-generated client to invoke methods, send metadata, and inspect gRPC status/trailers. When Nginx uses `grpc_pass`, verify both HTTP status and `grpc-status`/trailers using a dedicated client.

### 13.3. TCP/UDP Stream Proxy

curl does not replace TCP/UDP stream testing tools such as `nc`, `openssl s_client`, or protocol-specific clients. Choose the tool according to the protocol being proxied.
## 14. Measuring Timing and Diagnosing Performance

### 14.1. Printing Timing Fields with -w

~~~bash
curl -sS -o /dev/null \
  -w 'http_code=%{http_code}\nremote_ip=%{remote_ip}\nnamelookup=%{time_namelookup}\nconnect=%{time_connect}\ntls=%{time_appconnect}\nstarttransfer=%{time_starttransfer}\ntotal=%{time_total}\nsize=%{size_download}\n' \
  https://app.example.test/api/status
~~~

Common fields:

| Field | Meaning |
| --- | --- |
| time_namelookup | Time taken for hostname resolution |
| time_connect | Time until TCP connection is established |
| time_appconnect | Time until TLS handshake completes; typically 0 for non-TLS HTTP |
| time_pretransfer | Time right before transfer starts |
| time_starttransfer | Time to first byte (TTFB as measured by curl) |
| time_total | Total transfer duration |
| remote_ip | Server IP curl connected to |
| http_code | HTTP response status |
| size_download | Body bytes downloaded by curl |

`time_*` values are cumulative from the start of the request. To estimate an individual phase, subtract the appropriate milestones. For example, TLS handshake is roughly `time_appconnect` minus `time_connect`; time from post-connect to first byte is roughly `time_starttransfer` minus `time_pretransfer`. These are client-side measurements, not exact internal profiling inside Nginx/backend.

### 14.2. Distinguishing Connect Timeout from Response Timeout

~~~bash
curl -sS \
  --connect-timeout 2 \
  --max-time 10 \
  -w 'status=%{http_code} total=%{time_total}\n' \
  https://api.example.test/slow
~~~

If connection fails, inspect DNS, TCP, firewall, listener, and TLS. If connection succeeds but the request exceeds `max-time`, inspect upstream latency, timeout policies, response streaming, and client/network.

### 14.3. Comparing Direct vs. Through Nginx

If the backend has an endpoint open only in the lab network, measure the backend directly and then through Nginx:

~~~bash
curl -sS -o /dev/null -w 'direct=%{time_total}\n' http://127.0.0.1:9000/health
curl -sS -o /dev/null -w 'proxy=%{time_total}\n' http://127.0.0.1:8080/health
~~~

Differences are not just Nginx overhead. DNS, network namespaces, connection reuse, TLS, buffering, load, and measurement timing can all affect results. Repeat enough times and compare percentiles instead of concluding from a single request.

### 14.4. Connection Reuse

curl can reuse connections when multiple URLs are passed in the same process. If invoked separately each time, processes generally do not share connection caches with the next process. To test connection reuse, pass multiple URLs in one invocation or use an appropriate load-testing tool; inspect verbose output and server logs to verify.

### 14.5. Retries Require Understanding Semantics

curl has `--retry` for certain transient errors and statuses. Do not blindly enable retries on POST or non-idempotent operations: the first request might have been processed by the backend before the response was lost, and retrying can duplicate the operation. For write APIs, use idempotency keys and retry policies defined by the API contract.

## 15. Automating Checks with Shell and CI

### 15.1. Checking Status and Body

~~~bash
#!/usr/bin/env bash
set -eu

BASE_URL=http://127.0.0.1:18080

status="$(curl -sS -o response.txt -w '%{http_code}' "$BASE_URL/healthz")"
test "$status" = "200"
grep -Fxq "ok" response.txt
~~~

The script halts immediately if a command fails. It checks the status independently of curl's exit code and verifies exact body content. To test another environment, set `BASE_URL` to that environment's URL before running.

### 15.2. Simple JSON Schema Check

~~~bash
curl -fsS http://127.0.0.1:18080/profile | jq -e '
  .id == 42 and
  .role == "learner"
'
~~~

If the endpoint breaks its response contract, the test fails. For larger APIs, use a JSON Schema validator or contract tests rather than checking only a few fields.

### 15.3. Checking Headers via File

~~~bash
curl -sS -D headers.txt -o body.txt http://127.0.0.1:18080/profile
grep -qi '^Content-Type: application/json' headers.txt
grep -qi '^Cache-Control: no-store' headers.txt
grep -qi '^Set-Cookie: session_id=' headers.txt
~~~

Header names are case-insensitive. Avoid assuming header ordering; check by expected name and value.

### 15.4. Checking Cookie Jar

~~~bash
rm -f cookies.txt
curl -sS -c cookies.txt -o /dev/null http://127.0.0.1:18080/cookie
test -s cookies.txt
curl -sS -b cookies.txt -o account.txt -w '%{http_code}' http://127.0.0.1:18080/account
~~~

Cookie jars can contain session credentials. Protect the file, do not upload it as a CI artifact or commit it to a repository, and delete it per policy after testing.

### 15.5. Checking Redirects

~~~bash
curl -sS -o /dev/null -D redirect-headers.txt http://127.0.0.1:18080/redirect
grep -qi '^Location: /healthz' redirect-headers.txt
~~~

Then test following the redirect separately:

~~~bash
curl -sS -L -o final-body.txt -w '%{http_code}\n' http://127.0.0.1:18080/redirect
~~~

Separate checking the initial redirect from the final response so chain errors are not missed.

### 15.6. Checking Multiple Conditions Together

A smoke test can verify:

- Nginx config is valid via `nginx -t`.
- Health endpoint returns 200.
- `Content-Type` header is right.
- Cookies have required attributes.
- JSON body contains key fields.
- Redirects go to the right hostname/path.
- HTTPS certificate verifies.
- Upstream does not return 502/504.

Do not expose real credentials in CI output. Mask secrets in the CI system and do not enable `curl -v` in jobs carrying `Authorization`/`Cookie`.

### 15.7. Distinguishing Smoke, Integration, and Load Tests

| Test type | Purpose | Appropriate tool |
| --- | --- | --- |
| Smoke test | Confirm basic endpoints work | curl |
| Functional/API test | Verify methods, bodies, headers, and contracts | curl + jq, Postman/Newman, or test framework |
| Integration test | Verify Nginx ↔ upstream, auth, cookies, caching | curl + backend fixture/container |
| TLS test | Certificates, SNI, protocols/ciphers | curl, openssl s_client |
| Load test | Throughput, concurrency, latency percentiles | k6, wrk, hey, vegeta, or dedicated tools |

curl is suitable for single requests or controlled sequences. Do not use simple curl loops as production benchmarks; they do not generate standardized distributed load and lack full concurrency/latency analysis.
## 16. Lab: Checking Status, Headers, Cookies, and Body on Nginx

This lab creates a local Nginx instance, publishes a port on loopback, and provides endpoints with known responses. It needs no Internet backend or external accounts.

### 16.1. Creating the Directory

~~~bash
mkdir -p nginx-curl-lab
cd nginx-curl-lab
~~~

Create `nginx.conf`:

~~~nginx
worker_processes 1;
pid /tmp/nginx.pid;
error_log stderr warn;

events {
    worker_connections 256;
}

http {
    access_log /dev/stdout;

    server {
        listen 8080 default_server;
        server_name app.example.test;

        add_header X-Lab-Server nginx-curl-lab always;
        add_header X-Content-Type-Options nosniff always;

        location = /healthz {
            default_type text/plain;
            return 200 "ok\n";
        }

        location = /profile {
            default_type application/json;
            add_header X-Lab-Server nginx-curl-lab always;
            add_header X-Content-Type-Options nosniff always;
            add_header Cache-Control "no-store" always;
            add_header Set-Cookie "session_id=lab-session; Path=/; HttpOnly; SameSite=Lax" always;
            return 200 '{"id":42,"role":"learner"}';
        }

        location = /cookie {
            default_type text/plain;
            add_header X-Lab-Server nginx-curl-lab always;
            add_header Set-Cookie "session_id=lab-session; Path=/; HttpOnly; SameSite=Lax" always;
            return 200 "cookie issued\n";
        }

        location = /account {
            default_type text/plain;
            add_header X-Lab-Server nginx-curl-lab always;
            if ($http_cookie = "") {
                return 401 "cookie missing\n";
            }
            return 200 "cookie received\n";
        }

        location = /redirect {
            return 302 /healthz;
        }

        location = /bad {
            default_type application/json;
            return 400 '{"error":"invalid request"}';
        }

        location = /gone {
            return 410 "resource gone\n";
        }

        location = /cache {
            default_type text/plain;
            add_header Cache-Control "public, max-age=60" always;
            add_header ETag '"lab-v1"' always;
            return 200 "cache sample\n";
        }

        location / {
            default_type text/plain;
            return 404 "not found\n";
        }
    }
}
~~~

The `/profile` and `/cookie` endpoints issue cookies for the loopback HTTP lab. Production cookies over HTTPS require `Secure`; do not copy these lab session cookies into real applications.

### 16.2. Creating compose.yaml

~~~yaml
services:
  nginx:
    image: nginx:stable
    container_name: nginx-curl-lab
    ports:
      - "127.0.0.1:18080:8080"
    volumes:
      - "./nginx.conf:/etc/nginx/nginx.conf:ro"
~~~

### 16.3. Checking Configuration and Starting

~~~bash
docker compose config
docker compose up -d
docker compose ps
docker compose exec nginx nginx -t
~~~

If port 18080 is in use, change the host port in `compose.yaml`. The container still listens on port 8080.

### 16.4. Checking Health Status and Body

~~~bash
curl -i http://127.0.0.1:18080/healthz
~~~

Expect status 200, `Content-Type: text/plain`, and body `ok`. Check status alone:

~~~bash
curl -sS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:18080/healthz
~~~

### 16.5. Checking JSON, Headers, and Cookies

~~~bash
curl -i http://127.0.0.1:18080/profile
~~~

Confirm status 200, `Content-Type: application/json`, `Cache-Control: no-store`, `Set-Cookie` with `HttpOnly`/`SameSite=Lax`, and body containing `id` 42 and `role` `learner`.

Parse JSON:

~~~bash
curl -fsS http://127.0.0.1:18080/profile | jq -e '.id == 42 and .role == "learner"'
~~~

### 16.6. Checking the Cookie Jar

~~~bash
curl -i -c cookies.txt http://127.0.0.1:18080/cookie
curl -i -b cookies.txt http://127.0.0.1:18080/account
~~~

This demonstrates cookie persistence on curl's side. The `/account` location only checks whether the request has a `Cookie` header, not actual session authentication or cookie signatures. If the cookie jar is empty or cookies do not match Domain/Path, the endpoint returns 401; if a cookie is present, it returns 200. To test real authorization, use a backend fixture that validates sessions and permissions.
### 16.7. Checking Error Statuses

~~~bash
curl -i http://127.0.0.1:18080/bad
curl -i http://127.0.0.1:18080/gone
curl -i http://127.0.0.1:18080/missing
~~~

Expect 400, 410, and 404 respectively. Compare status with body to verify error response formatting.

### 16.8. Checking Redirects

~~~bash
curl -i http://127.0.0.1:18080/redirect
curl -i -L http://127.0.0.1:18080/redirect
~~~

The first command shows 302 and `Location`. The second follows the redirect to `/healthz` and receives 200.

### 16.9. Checking Virtual Hosts

~~~bash
curl -i \
  --resolve app.example.test:18080:127.0.0.1 \
  http://app.example.test:18080/profile
~~~

The URL contains the hostname `app.example.test`, so curl sends the corresponding `Host`. `--resolve` maps the hostname to loopback solely for this request.

### 16.10. Checking Cache Headers

~~~bash
curl -i http://127.0.0.1:18080/cache
~~~

Expect `Cache-Control: public, max-age=60` and `ETag` `lab-v1`. This endpoint only illustrates headers; it does not implement conditional 304 or proxy cache HIT on its own.

### 16.11. Reading Logs and Cleaning Up the Lab

~~~bash
docker logs --tail=100 nginx-curl-lab
docker compose down
~~~

Access logs show the request URI and status. When integrating a real backend, add request IDs and upstream timing to correlate with curl responses.

## 17. Symptom-Based Troubleshooting

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| curl exit code 0 but HTTP 404 | curl completed transport, server returned HTTP error | Check `%{http_code}`; use `--fail`/`--fail-with-body` |
| Status 000 | No complete HTTP response received | Check DNS, TCP, TLS, timeout, and verbose output |
| Repeated 301/302 | Redirect loop between HTTP/HTTPS or hostnames | Inspect each `Location`, scheme, and forwarded proto |
| 403 even though file exists | Permissions, access rule, or location policy | Check Nginx error log, allow/deny, and filesystem |
| 404 on one hostname | Wrong virtual host or location selected | Check URL Host, `--resolve`, and `nginx -T` |
| 502 | Upstream connection refused/reset or malformed response | Check upstream address, error log, and backend health |
| 504 | Upstream or dependency slower than timeout | Compare `request_time` and `upstream_response_time` |
| Wrong Content-Type | `default_type`, types mapping, or upstream header | Check response headers and location config |
| Cookie not resent | Cookie Domain/Path/Secure mismatches URL or jar didn't save | Check `Set-Cookie` and cookie jar file |
| Duplicate cookies | Both Nginx and upstream add them, or multiple cookies share name/path | Inspect each `Set-Cookie` and `proxy_cookie_*` |
| Certificate verify failed | CA chain, expiry, or hostname mismatch | Use `-v`, `--cacert`, and `--resolve` |
| Right Host but wrong certificate | TLS SNI mismatches hostname | Put hostname in URL with `--resolve` instead of only setting Host header |
| Security headers vanish in a location | `add_header` inheritance or location override | Inspect `nginx -T` and per-location responses |
| JSON parse error | Body is not JSON or error page returned | Check status, `Content-Type`, and raw body |
| curl follows redirect with odd results | Method/body changed or inappropriate headers | Inspect headers, status, and `Location` at each step |
| CORS still fails in browser though curl passes | curl does not enforce browser CORS | Check preflight and test in browser |
| HTTP/2 option does nothing | curl build lacks HTTP/2 support | Check `curl --version` and TLS backend |
| Slow response | DNS, connect, TLS, upstream, or body transfer | Print timing fields and check Nginx/backend logs |

### 17.1. Workflow for Investigating an Unexpected Response

1. Record the URL, method, Host, and timestamp of the request.
2. Run `curl -i` to see status, headers, and body.
3. Run `curl -v` if connection/TLS analysis is needed; redact sensitive data before sharing.
4. Separate headers and body using `-D`/`-o` for exact inspection.
5. Check redirects step-by-step without immediately following if the target is unclear.
6. For HTTPS virtual hosts, use `--resolve` to preserve hostname and SNI.
7. Cross-reference Nginx access/error logs by timestamp/request ID.
8. If reverse-proxied, check upstream status/address/response time.
9. Inspect backend logs or traces.
10. Re-run the test after fixing and save the command/assertion as a regression test.

## 18. curl Testing Checklist

### Request

1. Use the exact URL, method, and query parameters.
2. Send `Accept` and `Content-Type` per the API contract.
3. Use `--data-binary` or `-F` appropriately for the body.
4. Check Host and virtual hosts.
5. Do not spoof forwarded headers outside lab/trusted proxy contexts.

### Response

6. Verify the status code, not just the curl exit code.
7. Check `Content-Type` and body format.
8. Check `Location` and redirect chains.
9. Check cache headers and conditional responses.
10. Check security headers per location.

### Cookies and Security

11. Inspect all `Set-Cookie` headers, not just the first cookie.
12. Verify `Secure`, `HttpOnly`, `SameSite`, `Domain`, `Path`, and expiry.
13. Use a cookie jar for session flows.
14. Do not record credentials in shell history, cookie artifacts, or CI logs.
15. Do not use `-k` to bypass production TLS errors.

### Proxy and Protocol

16. Use `--resolve` to test hostnames/SNI before changing DNS.
17. Cross-reference responses with Nginx access/error logs.
18. Check upstream headers/status/time.
19. Use dedicated clients for WebSocket/gRPC.
20. Verify HTTP/2/HTTP/3 support in the curl build.

### Automation

21. Use `--fail-with-body` when an exit code is needed while keeping the error body.
22. Use `-w` to output structured status/timing.
23. Use `jq` or a validator to check bodies.
24. Bound timeouts and avoid retrying non-idempotent operations.
## 19. Self-Check Questions

**Q1.** Which part of an HTTP response does curl display by default?

**Q2.** How do `-i` and `-I` differ?

**Q3.** When should you use `-v`?

**Q4.** Why does curl exit code 0 not mean the HTTP status is 2xx?

**Q5.** How do `--fail` and `--fail-with-body` differ?

**Q6.** What are `-D`, `-o`, and `-w` used for?

**Q7.** Why does a request's `Content-Type` differ from the `Accept` request header?

**Q8.** Why should you avoid manually concatenating query strings?

**Q9.** Does `-X POST` automatically create a request body?

**Q10.** How does `--data-binary` differ from `-F`?

**Q11.** What are cookie jar flags `-b` and `-c` used for?

**Q12.** Why does curl not replace a browser when testing SameSite/CORS?

**Q13.** What do the `Secure` and `HttpOnly` attributes protect?

**Q14.** Why must 301/302 be tested differently from 307/308 for POST requests?

**Q15.** Why can `-L` pose risks when a request contains custom credential headers?

**Q16.** At what timing do the Host header and TLS SNI differ?

**Q17.** Why is `--resolve` useful when testing HTTPS virtual hosts?

**Q18.** Why should `-k` not be used in production testing?

**Q19.** Which gives more detailed response status checking: `stub_status` or access logs?

**Q20.** Why does 304 have an empty body?

**Q21.** Does curl enforce browser CORS policies itself?

**Q22.** Which tool is suitable for invoking gRPC methods with protobuf?

**Q23.** Which timing fields separate DNS, TCP, TLS, and TTFB?

**Q24.** Why should non-idempotent POST requests not be retried automatically?

**Q25.** What conditions should a good curl smoke test verify?

### Reference Answers

1. Body; headers appear only when using `-i`/`-D`/`-v`.
2. `-i` prints headers together with the body; `-I` sends HEAD and does not fetch the body.
3. When you need to inspect DNS, TCP, TLS, request headers, and response headers.
4. Because by default curl considers HTTP 4xx/5xx responses to be completed transfers.
5. Both signal HTTP errors; `--fail-with-body` retains the response body.
6. `-D` writes headers, `-o` writes body, `-w` prints metadata.
7. `Content-Type` describes the body being sent; `Accept` describes the representation desired.
8. Because special characters may need URL-encoding and the shell may interpret characters.
9. No; `-X` only selects the method.
10. `--data-binary` sends a raw body; `-F` builds a multipart form.
11. `-b` reads/sends cookies; `-c` writes received cookies.
12. curl does not run JavaScript and does not enforce browser cookie/CORS policies.
13. `Secure` restricts sending to HTTPS; `HttpOnly` blocks JavaScript from reading the cookie.
14. 301/302 have compatibility behavior that can change POST to GET; 307/308 preserve method/body.
15. Custom headers can continue being sent across redirects; the destination must be verified.
16. SNI is in the TLS handshake before the HTTP request; Host is inside the HTTP request.
17. It maps the hostname to an IP while keeping the URL hostname for SNI and Host.
18. It skips certificate verification and can hide TLS errors.
19. Access logs can record status per request; `stub_status` lacks a status breakdown.
20. 304 indicates the representation is unchanged and sends no body.
21. No; only browsers enforce CORS.
22. `grpcurl` or a protobuf-generated client.
23. `time_namelookup`, `time_connect`, `time_appconnect`, `time_starttransfer`, and `time_total`.
24. The backend may have already processed the request before the response was lost; retrying can create duplicate operations.
25. Status, headers, body contract, cookies, redirects/TLS, and upstream results.

## 20. References

- [curl man page](https://curl.se/docs/manpage.html) — options for requests, responses, cookies, redirects, and timing.
- [Everything curl](https://everything.curl.dev/) — how curl handles URLs, HTTP, TLS, cookies, and connections.
- [Nginx HTTP Core Module](https://nginx.org/en/docs/http/ngx_http_core_module.html) — server/location, return, headers, and request processing.
- [Nginx Proxy Module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html) — `proxy_pass`, `proxy_set_header`, and upstream response behavior.
- [Nginx SSL Module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html) — TLS, certificates, and SNI.
- [Nginx Headers Module](https://nginx.org/en/docs/http/ngx_http_headers_module.html) — `add_header` and `expires`.
- [MDN HTTP response status codes](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status) — status code semantics.
- [MDN Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie) — cookie attributes and browser behavior.
- [MDN CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS) — preflight and browser CORS enforcement.
- [gRPC over HTTP/2](https://github.com/grpc/grpc/blob/master/doc/PROTOCOL-HTTP2.md) — protocol mapping and trailers.

**Conclusion:** curl lets you verify Nginx from an HTTP client's perspective: status, headers, cookies, body, redirects, hostnames, TLS, and timing. Separate transport exit codes from HTTP status, verify Host/SNI using `--resolve`, use cookie jars for session flows, and write repeatable assertions. For WebSocket/gRPC and browser policies, choose dedicated clients to verify full protocol behavior.
