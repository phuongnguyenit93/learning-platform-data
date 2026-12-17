# Testing HTTPS With `curl` and `openssl s_client`

A website opening in a browser does not prove its TLS/HTTPS configuration is right. Browsers may use cached certificates and HSTS state; a CDN may terminate TLS in front of Nginx; another virtual host may be selected via **SNI**; or the HTTPS hop from Nginx to the backend may **skip certificate verification**. When a backend returns 502, operators need to know whether the fault lies in DNS, TCP, the TLS handshake, certificate validation, HTTP routing, or the application itself.

This lesson belongs to the **TLS and HTTPS** chapter of the **NETWORK_PROXY_NGINX** module, where Nginx operates as a web server and reverse proxy with virtual hosts, locations, upstreams, TLS termination, caching, WebSocket, and gRPC. The two core tools are **`curl`** (testing HTTP/HTTPS from a client perspective) and **`openssl s_client`** (inspecting TLS session and certificate details directly). They complement rather than replace each other.

After this lesson, you will be able to:

- Use `curl -v` to separate DNS, TCP connection, certificate verification, HTTP status, redirects, and application payload.
- Use `openssl s_client` with SNI and hostname checking to inspect TLS version, certificate chain, ALPN, and verification errors.
- Verify expiration dates, SANs, intermediate CAs, TLS 1.2/1.3, and HTTP/2 reproducibly.
- Use `--resolve` and `--connect-to` to target a specific origin IP while preserving the URL hostname/SNI.
- Diagnose client → Nginx HTTPS **independently** from Nginx → upstream HTTPS.
- Build a test suite before and after certificate swaps, DNS edits, TLS changes, or backend deploys.

## 1. Before Running Commands: Know Which Segment You Are Testing

### 1.1. HTTPS Involves Multiple Distinct Layers

~~~mermaid
flowchart LR
    C["Client / curl"] -->|"DNS + TCP or QUIC"| E["Edge: CDN / LB / Nginx"]
    E -->|"TLS handshake"| H["Certificate, SNI, TLS, ALPN"]
    H -->|"HTTP request"| N["Nginx server + location"]
    N -->|"HTTP or HTTPS"| U["Upstream backend"]
    U -->|"HTTP response"| N
    N -->|"TLS application data"| C
~~~

Without a CDN, Nginx may serve HTTPS directly. Behind a CDN/load balancer, Internet commands **usually test the CDN/LB's TLS**, not necessarily the origin Nginx's TLS. Likewise, working client → Nginx HTTPS **does not prove** Nginx → backend HTTPS verifies certificates properly.

One access typically traverses:

1. **DNS:** resolves hostname to one or more IPs.
2. **Transport:** TCP to port 443 for HTTP/1.1/HTTP/2 over HTTPS, or QUIC/UDP for HTTP/3.
3. **TLS handshake:** negotiates version, algorithms, verifies certificate, and optionally picks ALPN.
4. **HTTP:** selects virtual host/route, processes request, proxies or serves files, generates status/body.
5. **Close/reuse:** keepalive, session resumption, timeouts, and logging.

If `curl` returns 200, that specific path succeeded—yet it doesn't confirm every other path, client type, IP address, or origin certificate. If the handshake fails, Nginx normally never gets to produce a standard HTTP response.

### 1.2. Easily Confused Names

| Component | Example | Purpose |
|---|---|---|
| Hostname in URL | `app.example.test` | Intended client target; reference for certificate verification |
| Connected IP address | `192.0.2.45` | Host/edge actually accepting connection; shifts with DNS or routing |
| TLS SNI | `app.example.test` | Client advertises target name in TLS handshake so server selects cert/config |
| HTTP `Host` or HTTP/2 `:authority` | `app.example.test` | Helps Nginx/app pick HTTP virtual host, route, or tenant |
| Certificate SAN | `DNS:app.example.test` | Name the certificate was issued for; must match verified hostname |
| ALPN | `h2` or `http/1.1` | Application protocol negotiated inside TLS |
| Upstream SNI | `api.internal.example.test` | TLS name Nginx sends when connecting to an HTTPS backend |

**SNI differs from HTTP Host.** SNI appears during TLS before Nginx reads HTTP headers. A request can carry the right Host yet wrong SNI, yielding the wrong certificate or unexpected virtual host selection. A `listen ... default_server` certificate is also not a universal certificate for all hostnames.

### 1.3. Lab Environment Conventions

Hostnames `app.example.test` and `api.internal.example.test` are examples, not active DNS/certs out of the box. `192.0.2.45` belongs to the documentation IP block, not a live public server. During hands-on tests, use hostnames, IPs, ports, and CAs of **an environment you are authorized to test**. Never expose private keys, tokens, cookies, or secret client certs in public logs or screenshots.

## 2. First HTTPS Check With `curl`

### 2.1. Verbose GET Request With Connection Details

Your first check should keep **curl's default TLS verification enabled**:

~~~bash
curl -v --max-time 15 \
  https://app.example.test/health
~~~

`-v` writes diagnostics to stderr and the response body to stdout. Depending on OS, curl build, and TLS backend, you'll see indicators like:

~~~text
* Host app.example.test:443 was resolved.
*   Trying 192.0.2.45:443...
* Connected to app.example.test (192.0.2.45) port 443
* ALPN: server accepted h2
* SSL connection using TLSv1.3 / ...
* SSL certificate verify ok.
> GET /health HTTP/2
> Host: app.example.test
< HTTP/2 200
< content-type: application/json

{"ok":true}
~~~

This is **illustrative output**, not an exact format guarantee across all curl releases. Read signals in order:

1. **Which IP did the name resolve to?** Are there multiple IPv4/IPv6 addresses?
2. **Did TCP/QUIC reach the right endpoint?** Any timeouts or connection refused?
3. **Did TLS negotiate cleanly?** Version, certificate validation, and ALPN right?
4. **What is the HTTP status?** 200, 301, 401, 502...; any `Location` header?
5. **Does the body match the application contract?** A 200 containing an HTML error page doesn't mean the API is healthy.

`--max-time 15` caps total client-side elapsed time; it does not tell Nginx/backends to finish within 15s nor set a standalone TLS timeout.

### 2.2. Inspecting Response Headers Only

~~~bash
curl -i https://app.example.test/health

curl --silent --show-error -D - -o /dev/null \
  https://app.example.test/health
~~~

- `-i` prints HTTP response headers and body.
- `-D -` writes headers to stdout; `-o /dev/null` discards the body for cleaner output.
- `-I`/`--head` sends **HEAD**, not GET. Some backends handle HEAD differently or reject it; never rely solely on `curl -I` to prove a GET endpoint works.

Example:

~~~bash
curl -I https://app.example.test/
~~~

Useful when only headers on a HEAD-supporting route are needed, yet it may return 405 or differ from GET on APIs.

### 2.3. Extracting Metrics and Exit Codes for Automation

~~~bash
curl --silent --show-error --output /dev/null \
  --write-out 'http=%{http_code} ip=%{remote_ip} verify=%{ssl_verify_result} tls_time=%{time_appconnect} first_byte=%{time_starttransfer} total=%{time_total} version=%{http_version}\n' \
  https://app.example.test/health
~~~

Explanation:

| write-out Variable | Meaning |
|---|---|
| `%{http_code}` | Final HTTP status of the request, if received |
| `%{remote_ip}` | Peer IP curl connected to on that exchange |
| `%{ssl_verify_result}` | TLS cert verification outcome per curl; `0` usually indicates success |
| `%{time_appconnect}` | Time until application/TLS connection phase completes per curl |
| `%{time_starttransfer}` | Time to first byte of response; not solely backend time |
| `%{time_total}` | Total elapsed time from curl's view |
| `%{http_version}` | Actual HTTP version curl used |

`%{http_code}` alone doesn't prove security: an HTTP response can arrive over a `-k` connection that skipped cert checks. In monitoring, check **process exit code**, status, target URL, and TLS verification conditions.

By default, curl can exit `0` even on HTTP 404/503 because a valid HTTP response arrived. To treat HTTP 4xx/5xx as script failures:

~~~bash
curl --fail-with-body --silent --show-error \
  https://app.example.test/health
~~~

`--fail-with-body` exists in newer curl releases; check `curl --version`. `--fail` is an older alternative that drops the error body and has nuances around 401/407. Never confuse curl exit codes with HTTP status codes.

### 2.4. Common `curl` Error Codes

| Symptom | Likely Stage | Next Check |
|---|---|---|
| `curl: (6) Could not resolve host` | Client DNS resolution | Resolver, network, hostname, split-horizon |
| `curl: (7) Failed to connect` | Endpoint TCP connection failure | IP/port, firewall, listener, proxy |
| `curl: (28) Operation timed out` | Timeout in a stage | Inspect `-v`, `--connect-timeout`, backend, LB |
| `curl: (35) SSL connect error` | TLS handshake failed | Protocol/cipher/SNI/TLS alert, error log |
| `curl: (60) SSL certificate problem` | Certificate validation failed | CA chain, SAN/hostname, expiry, trust store |
| HTTP `421` | Server rejected request for wrong origin/connection context | SNI/Host/HTTP/2 authority and virtual host |
| HTTP `502/504` after TLS passes | Gateway/upstream failure or timeout | Nginx error log, upstream TLS, backend |
| HTTP `301/308` | HTTP redirect | Read `Location` and check target URL |

Exact error codes and messages vary across curl builds, TLS backends (OpenSSL, Schannel, Secure Transport...), and platforms. Check `curl --version` to see supported TLS libraries/protocols rather than assuming identical flags everywhere.

## 3. Testing HTTP → HTTPS Redirects

### 3.1. Do Not Auto-Follow Redirects Initially

~~~bash
curl -i http://app.example.test/docs?lang=vi
~~~

Expected on a canonical-HTTPS website:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: https://app.example.test/docs?lang=vi
~~~

Then test the target directly:

~~~bash
curl -i https://app.example.test/docs?lang=vi
~~~

When following the whole chain:

~~~bash
curl -L -v --max-redirs 5 \
  http://app.example.test/docs?lang=vi
~~~

`-L` follows `Location`; `--max-redirs` caps hops to stop loops. 301/302 historically changed POST to GET in many clients; 307/308 require preserving method/body per HTTP semantics if auto-followed, though some clients won't follow or can't replay bodies.

### 3.2. Spotting Redirect Loops

~~~text
http://app.example.test/x
    -> https://app.example.test/x
    -> https://app.example.test/x
    -> ... loops
~~~

Causes:

- Both HTTP and HTTPS virtual hosts redirect to HTTPS unconditionally.
- Nginx behind a TLS terminator sees origin HTTP and keeps redirecting to public HTTPS.
- Nginx canonicalizes `www` → non-`www` while backend canonicalizes back.
- Backend enforces trailing slash `/docs/` while Nginx strips it.
- CDN/browser cached an old permanent redirect.

Behind a CDN or LB, inspect **headers/responses per tier**; working browser HTTPS does not mean origin Nginx receives HTTPS. Never "fix" loops by disabling TLS verification or raising `--max-redirs`.

### 3.3. HSTS Makes Browsers Behave Differently From `curl`

`Strict-Transport-Security` (HSTS) lets browsers remember an HTTPS policy for a hostname. A browser with stored HSTS automatically upgrades HTTP to HTTPS **without sending a plain HTTP request** to the origin. Standard `curl` does not share browser HSTS state (some curl builds have separate HSTS flags).

Hence, seeing browsers "skip HTTP" while `curl http://...` still returns 308 is normal. Never assume Nginx redirects twice just by watching the address bar; inspect DevTools Network logs alongside `curl -v`.

Never enable `includeSubDomains` or `preload` in HSTS before ensuring TLS coverage for all related names; broken HSTS locks browsers out of falling back to HTTP for the duration of `max-age`.

## 4. Testing SNI and Multi-Virtual-Host IPs

### 4.1. Why `curl https://IP` Often Fails to Test the Right Virtual Host

Suppose Nginx configures:

~~~nginx
server {
    listen 443 ssl;
    server_name app.example.test;
    ssl_certificate     /etc/nginx/tls/app.fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/app.key;
}

server {
    listen 443 ssl;
    server_name api.example.test;
    ssl_certificate     /etc/nginx/tls/api.fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/api.key;
}
~~~

Accessing:

~~~bash
curl -v https://192.0.2.45/
~~~

tells curl to verify the certificate against **the IP address in the URL** (with verification on) and likely omits SNI `app.example.test`. Nginx falls back to the listener's default cert or mismatches. That does not mean `app.example.test` is misconfigured.

### 4.2. `--resolve` Tests a Specific IP While Keeping Host and SNI

~~~bash
curl -v \
  --resolve app.example.test:443:192.0.2.45 \
  https://app.example.test/health
~~~

`--resolve` supplies a temporary DNS override inside **curl** for that host+port:

- Network traffic goes to `192.0.2.45:443`.
- URL remains `https://app.example.test/health`.
- TLS SNI and hostname validation check `app.example.test`.
- HTTP Host/authority also uses the URL hostname.

This is ideal for testing an **Nginx origin** before public DNS cutover, or comparing two nodes behind a load balancer. IPs here are documentation examples; substitute your controlled test IPs.

~~~bash
curl -v \
  --resolve app.example.test:443:192.0.2.46 \
  https://app.example.test/health
~~~

If one IP returns the right cert and the other returns the wrong cert, the bug is out-of-sync certs/configs across nodes, not "bad DNS."

### 4.3. `--connect-to` Is Another Option

~~~bash
curl -v \
  --connect-to app.example.test:443:192.0.2.45:443 \
  https://app.example.test/health
~~~

`--connect-to` directs curl to connect to an alternate endpoint while preserving the original URL's Host/SNI logic under normal conditions. Useful when overriding **target host/port** without altering the URL.

Unlike `--resolve` (which overrides local host+port DNS resolution), `--connect-to` maps the destination socket. With configured HTTP proxies, proxy tunnels, or HTTP/3, check your curl version's semantics and `-v` output to verify the actual path taken.

### 4.4. Setting Only the `Host` Header Is Not Enough

Misleading command:

~~~bash
curl -v -H 'Host: app.example.test' \
  https://192.0.2.45/health
~~~

The `Host` header belongs to HTTP, arriving **after the TLS handshake**. It does not instruct curl to validate the certificate against `app.example.test` nor guarantee the right SNI. Expect certificate errors before the server ever sees Host.

To test an HTTPS virtual host by hostname, prefer `--resolve` with the hostname in the URL. Test intentionally mismatched SNI vs. HTTP Host only in labs to verify default-server behavior and statuses like 421.

## 5. Getting Started With `openssl s_client`

`openssl s_client` is a low-level TLS diagnostic tool. It exposes versions, certificates, verification status, SNI, ALPN, and handshake alerts that HTTP clients normally abstract away.

### 5.1. Testing TLS With Explicit SNI

~~~bash
openssl s_client \
  -connect app.example.test:443 \
  -servername app.example.test \
  -showcerts \
  </dev/null
~~~

Flags:

- `-connect host:port`: target network endpoint.
- `-servername name`: SNI so the server picks the matching cert/vhost.
- `-showcerts`: prints all certificates sent by the peer, helpful for inspecting chains.
- `</dev/null`: prevents waiting on interactive keyboard input after connecting (POSIX shells).

In PowerShell, stdin redirection differs from POSIX shells; pipe an empty string or exit interactively as appropriate. This document uses bash/POSIX syntax for clarity.

Sample output:

~~~text
CONNECTED(00000003)
depth=2 ... CN = Example Root CA
verify return:1
depth=1 ... CN = Example Intermediate CA
verify return:1
depth=0 ... CN = app.example.test
verify return:1
...
Certificate chain
 0 s:CN = app.example.test
   i:CN = Example Intermediate CA
 1 s:CN = Example Intermediate CA
   i:CN = Example Root CA
...
Verification: OK
Verify return code: 0 (ok)
~~~

This is illustrative formatting. OpenSSL 3 prints shorter summaries with `-brief`; verbosity varies by build and version.

### 5.2. SNI Is Not Hostname Verification

**`-servername app.example.test` only sends SNI.** It does not verify that the returned certificate actually matches the application hostname. To make this a meaningful certificate check, add:

~~~bash
openssl s_client \
  -connect app.example.test:443 \
  -servername app.example.test \
  -verify_hostname app.example.test \
  -verify_return_error \
  -brief \
  </dev/null
~~~

- `-verify_hostname`: checks the name against certificate SANs/matching rules.
- `-verify_return_error`: exits with error on verification failure instead of continuing the diagnostic handshake despite a bad certificate.
- `-brief`: prints concise output on supporting versions.

With an internal CA:

~~~bash
openssl s_client \
  -connect app.example.test:443 \
  -servername app.example.test \
  -verify_hostname app.example.test \
  -verify_return_error \
  -CAfile /etc/ssl/certs/internal-root-ca.pem \
  -brief \
  </dev/null
~~~

**Never disable verify just because a test fails.** Check whether the server sends all intermediates and whether the client trusts the right CA. For self-signed lab certs, point `-CAfile` to an explicitly approved CA/root, never an arbitrary cert pulled from a broken server.

### 5.3. Checking a Specific IP With Proper SNI

~~~bash
openssl s_client \
  -connect 192.0.2.45:443 \
  -servername app.example.test \
  -verify_hostname app.example.test \
  -verify_return_error \
  -brief \
  </dev/null
~~~

Like `curl --resolve`, this separates **connection IP** `192.0.2.45` from **SNI/verified hostname** `app.example.test`. Very helpful when comparing certificates across cluster nodes or checking the default server.

Omitting `-servername` makes some servers return a different default certificate; never blame a vhost's chain when you simply forgot to pass SNI.

## 6. Inspecting Certificate Chain, SAN, and Validity Dates

### 6.1. Inspecting the First Certificate Sent by the Server

Combine `s_client` with `openssl x509`:

~~~bash
openssl s_client \
  -connect app.example.test:443 \
  -servername app.example.test \
  -showcerts </dev/null 2>/dev/null |
openssl x509 -noout -subject -issuer -dates -ext subjectAltName
~~~

Illustrative output:

~~~text
subject=CN = app.example.test
issuer=CN = Example Intermediate CA
notBefore=Nov 01 00:00:00 2026 GMT
notAfter=Feb 01 23:59:59 2027 GMT
X509v3 Subject Alternative Name:
    DNS:app.example.test, DNS:www.app.example.test
~~~

Key fields:

| Field | Question |
|---|---|
| `subject` | Which entity was the cert issued to? Does not replace SAN hostname |
| `issuer` | Who signed this cert? Is it in a trusted chain? |
| `notBefore` | Has the certificate's validity window begun? |
| `notAfter` | When does the certificate expire? |
| `subjectAltName` (SAN) | Is the accessed hostname listed among valid certificate names? |

`CN=app.example.test` alone will not satisfy modern clients if SAN is missing or wrong. Rely on real verification (`curl` defaults and `s_client -verify_hostname`), not just reading CN.

### 6.2. Checking Remaining Validity

To check if a certificate expires within the next 7 days:

~~~bash
openssl s_client \
  -connect app.example.test:443 \
  -servername app.example.test \
  </dev/null 2>/dev/null |
openssl x509 -noout -checkend 604800
~~~

`604800` is 7 days in seconds. `openssl x509 -checkend` returns non-zero if already expired or expiring within that span. Check the exit code in scripts rather than parsing text alone.

This checks only the extracted leaf's expiry; it **does not verify trust chains or hostnames**. In multi-node clusters, probe every IP/listener since one node might still hold an unrotated cert.

### 6.3. Missing Intermediate CA

Deployments normally configure `fullchain.pem` containing the leaf plus needed intermediates, **without needing to attach the root CA to every response**. Sending only the leaf without intermediates causes:

- Some clients to succeed via cached intermediates or AIA fetching.
- Other `curl`/OpenSSL clients to fail with missing-issuer/chain errors.
- `-showcerts` reveals **which certificates the server actually sends**, though multiple certs alone do not prove a valid chain.

To prove the chain is right, verify the trust path against the CA store/`-CAfile` and hostname rather than counting entries in `Certificate chain`.

### 6.4. Wildcards and SAN

A `*.example.test` certificate normally matches single child labels like `app.example.test`, not `example.test` or multi-label names like `api.dev.example.test`. When moving a virtual host from `app.example.test` to `api.dev.example.test`, verify SANs explicitly instead of assuming the old wildcard covers it.

Literal IP access requires a matching IP-type SAN when clients verify by IP; `DNS:app.example.test` does not validate `https://192.0.2.45/`.

## 7. TLS Versions, Cipher Suites, and ALPN

### 7.1. Testing TLS 1.2 and TLS 1.3

With an OpenSSL build supporting both:

~~~bash
openssl s_client \
  -connect app.example.test:443 \
  -servername app.example.test \
  -tls1_2 -brief </dev/null

openssl s_client \
  -connect app.example.test:443 \
  -servername app.example.test \
  -tls1_3 -brief </dev/null
~~~

Success shows server and test client **can negotiate** that version. Failure may mean the server forbids the protocol, OpenSSL lacks support, ciphers/key-exchange mismatch, or a middlebox interfered; read the specific TLS alert/error.

Testing exact versions in curl:

~~~bash
curl -v --tlsv1.2 --tls-max 1.2 \
  https://app.example.test/health

curl -v --tlsv1.3 --tls-max 1.3 \
  https://app.example.test/health
~~~

In curl, `--tlsv1.2`/`--tlsv1.3` normally set a **minimum**, so add `--tls-max` to pin an exact version. Support depends on curl's TLS library build.

Never re-enable TLS 1.0/1.1 just for one legacy client without an explicit security risk assessment and policy approval. Standard practice prefers TLS 1.2 and TLS 1.3 properly configured.

### 7.2. TLS 1.2 Ciphers Differ From TLS 1.3

When testing cipher suites, OpenSSL takes distinct flags:

~~~bash
# Example testing a TLS 1.2 cipher, if supported by build:
openssl s_client \
  -connect app.example.test:443 \
  -servername app.example.test \
  -tls1_2 \
  -cipher ECDHE-RSA-AES128-GCM-SHA256 \
  -brief </dev/null

# TLS 1.3 uses its own ciphersuite option:
openssl s_client \
  -connect app.example.test:443 \
  -servername app.example.test \
  -tls1_3 \
  -ciphersuites TLS_AES_128_GCM_SHA256 \
  -brief </dev/null
~~~

These are **negotiation probes**, not mandatory cipher lists. If the server uses an ECDSA cert rather than RSA, the TLS 1.2 cipher above won't match; failure there means the probe imposed an incompatible constraint, not that the server is broken.

### 7.3. ALPN and HTTP/2

ALPN lets client and server pick the application protocol over TLS. To test:

~~~bash
openssl s_client \
  -connect app.example.test:443 \
  -servername app.example.test \
  -alpn h2,http/1.1 \
  -brief </dev/null
~~~

Output may show:

~~~text
Protocol version: TLSv1.3
Ciphersuite: TLS_AES_128_GCM_SHA256
ALPN protocol: h2
Peer certificate: CN = app.example.test
Verification: OK
~~~

If the server picks `h2`, both sides negotiated HTTP/2. However, **`openssl s_client` does not automatically speak binary HTTP/2 framing just because ALPN chose `h2`**. HTTP/2 uses binary frames; typing plaintext HTTP/1.1 over an `h2` socket will fail.

Use `curl` to verify real HTTP/2:

~~~bash
curl -v --http2 https://app.example.test/health
~~~

`--http2` asks curl to attempt HTTP/2 when available, yet inspect `-v` or `%{http_version}` to confirm what was actually negotiated; curl can fall back to HTTP/1.1 depending on build. Check:

~~~bash
curl --silent --show-error -o /dev/null \
  -w 'HTTP=%{http_version} status=%{http_code}\n' \
  --http2 https://app.example.test/health
~~~

In Nginx, HTTP/2 syntax changed across versions: modern releases support `http2 on;` in context, whereas older `listen 443 ssl http2;` is deprecated in newer releases. Never copy HTTP/2 directives across Nginx versions without checking `nginx -V` and `nginx -t`.

### 7.4. HTTP/3 Is a Separate Test Track

HTTP/3 uses QUIC/UDP rather than TCP TLS handshakes like `openssl s_client -connect host:443`. A passing TCP `s_client` test verifies TCP TLS only—it **does not verify** HTTP/3 over UDP.

If your curl build supports HTTP/3, test via `curl --http3-only -v https://app.example.test/` and verify actual protocol and UDP reachability; builds vary in support. Never assume an `Alt-Svc: h3=...` header proves HTTP/3 actually works.

## 8. Sending a Real HTTP/1.1 Request With `s_client`

`s_client` does more than display certificates: once the handshake completes without `h2` ALPN, you can send a plaintext HTTP/1.1 request.

~~~bash
printf 'GET /health HTTP/1.1\r\nHost: app.example.test\r\nConnection: close\r\n\r\n' |
openssl s_client \
  -connect app.example.test:443 \
  -servername app.example.test \
  -verify_hostname app.example.test \
  -verify_return_error \
  -quiet
~~~

The sent request is:

~~~http
GET /health HTTP/1.1
Host: app.example.test
Connection: close

~~~

After the handshake, the server responds:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 11

{"ok":true}
~~~

In real shells, HTTP/1.1 requires **CRLF (`\r\n`)** per line plus a blank line ending headers; `printf` generates that cleanly. Adding `Connection: close` prompts the server to close after responding when appropriate.

This cleanly separates **TLS handshake succeeded** from **HTTP route after handshake**. For HTTP/2, compressed bodies, redirects, or cookies, `curl` is generally easier. Even with `-quiet`, stderr may still print verification/error details depending on version.

**Note:** the example sends an unauthenticated read-only GET. Never manually paste production API keys/tokens into `s_client` toward an endpoint whose certificate hasn't been verified.

## 9. Testing TLS With Internal CAs and mTLS

### 9.1. Public CA vs. Private CA

By default, `curl` uses the CA bundle built/configured with the OS. If a backend uses a private CA, supply the trusted CA during testing:

~~~bash
curl -v \
  --cacert /etc/ssl/certs/company-root-ca.pem \
  https://api.internal.example.test/health
~~~

With `s_client`:

~~~bash
openssl s_client \
  -connect api.internal.example.test:443 \
  -servername api.internal.example.test \
  -verify_hostname api.internal.example.test \
  -verify_return_error \
  -CAfile /etc/ssl/certs/company-root-ca.pem \
  -brief </dev/null
~~~

If both fail certificate verification, inspect chain, SAN, and root/intermediate CA. Never slap `-k` on and treat HTTPS as tested.

### 9.2. What Do `curl -k` and `--insecure` Actually Do?

~~~bash
# Temporary lab-only diagnostic to isolate TLS vs. HTTP bugs:
curl -k -v https://app.example.test/health
~~~

`-k` disables certificate verification for that TLS connection. If a request passes only with `-k`, treat it as **a signal to investigate trust or hostname bugs**, not a fix. Traffic is encrypted, yet skipping identity verification leaves clients vulnerable to impersonation.

Never embed `-k` in cron jobs, health checks, or production SDKs just to turn dashboards green. Fix the chain, CA, hostname, and system clock.

### 9.3. mTLS Requires a Client Certificate

In mutual TLS, the server not only presents a certificate to the client; it also verifies a certificate **sent by the client**.

~~~bash
curl -v \
  --cacert /etc/ssl/certs/company-root-ca.pem \
  --cert /path/to/client.crt \
  --key /path/to/client.key \
  https://mtls.example.test/health
~~~

With OpenSSL:

~~~bash
openssl s_client \
  -connect mtls.example.test:443 \
  -servername mtls.example.test \
  -verify_hostname mtls.example.test \
  -verify_return_error \
  -CAfile /etc/ssl/certs/company-root-ca.pem \
  -cert /path/to/client.crt \
  -key /path/to/client.key \
  -brief </dev/null
~~~

Certificate/key paths are placeholders. Keep private keys outside web roots with minimal read permissions and never share them. Some clients use PKCS#12/PFX files, hardware tokens, or OS cert stores, requiring platform-specific flags.

If a server requires mTLS and the client omits its cert, the TLS handshake may abort or the server may reject at HTTP depending on config. Final status alone **is insufficient** to prove client cert verification passed: inspect Nginx config, TLS access logs, and verification results.

### 9.4. Nginx Verifying a Client Certificate

Example HTTPS `server` block:

~~~nginx
server {
    listen 443 ssl;
    server_name mtls.example.test;

    ssl_certificate     /etc/nginx/tls/mtls.fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/mtls.key;

    ssl_client_certificate /etc/nginx/pki/client-ca.pem;
    ssl_verify_client on;
    ssl_verify_depth 2;

    location /health {
        default_type text/plain;
        return 200 "mTLS accepted\n";
    }
}
~~~

`ssl_client_certificate` defines the CA verifying client certs; `ssl_verify_client on` enforces client certs for the whole server block. To restrict only a sensitive API rather than the entire virtual host, design TLS handshakes and HTTP authorization properly; do not expect Nginx to trigger client-cert prompts mid-request **after** the handshake finished based solely on URI.

mTLS verifies certificate identity against CA policy, yet the app must still authorize specific users/services; "holding a valid cert" does not imply unrestricted permissions.

## 10. Sample Nginx Configuration to Match Test Outputs

### 10.1. Edge Nginx Terminating HTTPS and Proxying to an HTTP Backend

Suppose clients call `app.example.test` and the backend listens on `127.0.0.1:9000`. Below are server blocks for an existing `http` context:

~~~nginx
server {
    listen 80;
    server_name app.example.test;

    return 308 https://app.example.test$request_uri;
}

server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/tls/app.fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/app.key;
    ssl_protocols TLSv1.2 TLSv1.3;

    access_log /var/log/nginx/app-access.log;
    error_log  /var/log/nginx/app-error.log warn;

    location = /health {
        default_type application/json;
        return 200 '{"ok":true}';
    }

    location /api/ {
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Request-ID $request_id;

        proxy_connect_timeout 3s;
        proxy_read_timeout 30s;
        proxy_pass http://127.0.0.1:9000;
    }
}
~~~

Explanation:

- HTTP port 80 redirects strictly to the fixed HTTPS hostname.
- `fullchain.pem` must hold leaf plus required intermediates and match the hostname.
- `/health` is generated directly by Nginx: HTTPS + HTTP 200 here **does not prove backend `/api/` is healthy**.
- `/api/` proxies over internal HTTP; client TLS terminates at Nginx, so the backend does not receive HTTPS.
- `X-Forwarded-Proto` tells the backend which scheme Nginx observed. Behind another TLS proxy, define a strict **trust boundary** rather than trusting arbitrary client `X-Forwarded-Proto` headers.

This omits a default HTTPS catch-all server, backup certs, IPv6, HSTS, and full production hardening; it provides enough context to link `curl`/`s_client` commands to the listener.

### 10.2. Testing the Sample Config Layer by Layer

~~~bash
# Check HTTP redirect (when port 80 is reachable):
curl -i http://app.example.test/health

# Check TLS + direct Nginx response:
curl -v https://app.example.test/health

# Check TLS + proxy path to backend:
curl -v https://app.example.test/api/orders

# Verify handshake, certificate, and SNI:
openssl s_client -connect app.example.test:443 \
  -servername app.example.test \
  -verify_hostname app.example.test \
  -verify_return_error -brief </dev/null
~~~

If `/health` returns 200 while `/api/orders` returns 502, inspect **upstream and error logs**, not the public certificate. The client already passed TLS; faults lie in backend TCP, upstream DNS, upstream HTTP/HTTPS, timeouts, or URI mapping.

## 11. Testing HTTPS Between Nginx and Upstream Backends

### 11.1. Two TLS Sessions Require Two Independent Verifications

~~~mermaid
flowchart LR
    C["Client"] -->|"TLS A: app.example.test"| N["Nginx"]
    N -->|"TLS B: api.internal.example.test"| U["Backend"]
    C -->|"Verifies cert A"| N
    N -->|"Verifies cert B if configured"| U
~~~

When using `proxy_pass https://...`, Nginx acts as the **upstream's TLS client**. The public certificate for `app.example.test` **has no direct bearing** on whether Nginx verifies `api.internal.example.test` internally.

### 11.2. Upstream Certificate Verification Config

~~~nginx
location /api/ {
    proxy_pass https://api.internal.example.test:8443;

    proxy_ssl_server_name on;
    proxy_ssl_name api.internal.example.test;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/pki/internal-ca.pem;
    proxy_ssl_verify_depth 2;

    proxy_set_header Host api.internal.example.test;
    proxy_set_header X-Forwarded-Proto $scheme;
}
~~~

- `proxy_ssl_server_name on` lets Nginx send SNI to the HTTPS upstream.
- `proxy_ssl_name` sets the hostname Nginx checks during verification/SNI.
- `proxy_ssl_verify on` **enables backend cert checks**; never assume this is enabled by default.
- `proxy_ssl_trusted_certificate` supplies the CA Nginx trusts to verify the upstream.
- `proxy_set_header Host` sets **HTTP Host**, not SNI/certificate verification.

If internal DNS resolves to the wrong IP, certificate verification prevents connecting to an impostor lacking a valid cert. However, if an attacker obtains a valid cert for that name or compromises the CA, TLS alone won't save you—enforce strict network policies and DNS/CA governance too.

### 11.3. Test From the Nginx Host, Not Only From Your Laptop

From a host/container **sharing Nginx's network namespace or network path**, run:

~~~bash
curl -v \
  --cacert /etc/nginx/pki/internal-ca.pem \
  https://api.internal.example.test:8443/health

openssl s_client \
  -connect api.internal.example.test:8443 \
  -servername api.internal.example.test \
  -verify_hostname api.internal.example.test \
  -verify_return_error \
  -CAfile /etc/nginx/pki/internal-ca.pem \
  -brief </dev/null
~~~

These two checks isolate backend TLS from HTTP proxy settings:

- If `curl`/`s_client` from the Nginx host fails cert checks, inspect CA, SAN, chain, SNI, and clock.
- If TLS passes from the Nginx host yet public clients get 502 on `/api/`, inspect `proxy_pass`, `proxy_ssl_name`, timeouts, routing, Host, and upstream logs.
- If commands pass on a laptop yet fail inside the container, DNS, routing, firewall, or CA bundles differ between environments.

**Never set `proxy_ssl_verify off` as a permanent fix** merely to silence 502s. Doing so removes backend identity checks right when Nginx forwards sensitive internal requests.

### 11.4. mTLS to Upstream

If the backend requires Nginx to present a client certificate, upstream HTTPS also needs:

~~~nginx
proxy_ssl_certificate     /etc/nginx/mtls/client.crt;
proxy_ssl_certificate_key /etc/nginx/mtls/client.key;
~~~

These configure the cert **Nginx presents to the backend**, unlike `ssl_certificate`/`ssl_certificate_key` for **public clients**. Control key permissions, backend CA, and identity policies. Upstream gRPC/WebSocket failures over HTTPS can also stem from mTLS or CA errors before the application handshake starts.

## 12. Logging and Correlating With `curl` and `s_client`

### 12.1. Adding TLS Info to Access Logs

Define `log_format` in `http`:

~~~nginx
log_format tls_audit
    'rid=$request_id host="$host" '
    'sni="$ssl_server_name" tls="$ssl_protocol" cipher="$ssl_cipher" '
    'request="$request" status=$status '
    'upstream="$upstream_addr" upstream_status="$upstream_status" '
    'request_time=$request_time '
    'upstream_connect="$upstream_connect_time"';

server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/tls/app.fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/app.key;

    access_log /var/log/nginx/tls-audit.log tls_audit;

    location /api/ {
        proxy_pass http://127.0.0.1:9000;
    }
}
~~~

`$ssl_protocol`, `$ssl_cipher`, and `$ssl_server_name` record the client-facing TLS session terminated by Nginx. Behind a TLS-terminating CDN, they reflect **the hop arriving at Nginx**, not necessarily the user's outermost TLS session.

| Field | How to Use |
|---|---|
| `$ssl_server_name` | Client TLS SNI; spots missing/wrong SNI |
| `$ssl_protocol` | Actual negotiated TLS version |
| `$ssl_cipher` | Negotiated cipher to verify TLS policy |
| `$status` | HTTP status returned by Nginx |
| `$upstream_addr` | Contacted backend IP:port |
| `$upstream_status` | Upstream status/code; may list retries |
| `$request_id` | Correlates Nginx logs with app logs when forwarded |
| `$request_time` | Total Nginx request duration, not solely TLS handshake |

**TLS handshakes failing before an HTTP request forms may leave zero entries in HTTP access logs.** Check appropriately leveled error logs, CDN/LB logs, or TLS probes; never treat empty access logs as proof no client connected.

### 12.2. Nginx Error Logs Separate Frontend vs. Upstream Failures

Common indicators:

| Indicator | What to Investigate |
|---|---|
| `SSL_do_handshake() failed` | TLS handshake failure at Nginx; check alert, SNI, protocol |
| `no shared cipher` | Client and server share no cipher; check protocol/certificate |
| `certificate verify failed` on upstream | Backend cert chain, hostname, or CA issue |
| `upstream SSL certificate does not match ...` | Upstream verify name differs from SAN/identity |
| `connect() failed (111: Connection refused) while connecting to upstream` | Backend port/service unreachable; not necessarily TLS |
| `upstream timed out ...` | Timeout between Nginx and backend |
| `host not found in upstream` | Static upstream hostname unresolvable on load |
| `no resolver defined to resolve ...` | Runtime variable hostname lacks DNS resolver |

Exact wording, errnos, and levels vary across OS, Nginx version, and context; never treat one exact string as absolute truth.

### 12.3. Avoid Exposing Secrets in Diagnostic Output

`curl -v` can print request headers, cookies, auth credentials, or URL tokens. `nginx -T` can print cert paths, internal endpoints, or poorly embedded secrets. TLS logs can also contain internal domains, IPs, and sensitive paths.

Redact Authorization, Cookie, query tokens, private keys, and internal IPs when sharing diagnostics. Never paste raw private keys or CA private keys into incident reports.

## 13. Symptom Matrix and Fault Isolation

| Symptom | First Suspect | Next Command / Check |
|---|---|---|
| `curl (6)` | Client cannot resolve DNS | `dig`/client resolver; test `--resolve` against known IP |
| `curl (7)` | Port 443 not listening, firewall/routing | `curl -v`, Nginx listener, security groups, LB |
| TLS protocol alert or `curl (35)` | Version/cipher/SNI incompatibility | `openssl s_client -tls1_2/-tls1_3 -servername ...` and error log |
| `curl (60)` missing CA | Wrong chain or trust store | `s_client -showcerts`, `-CAfile`, `curl --cacert` |
| Right CA yet wrong hostname | SAN lacks URL name; SNI/Host mix-up | `s_client -verify_hostname ... -servername ...` |
| Expired/not-yet-valid cert | Missed rotation or clock skew | `openssl x509 -dates`, host clock |
| One IP fails, another passes | Out-of-sync cert/TLS rollout | `curl --resolve hostname:443:IP` per IP |
| TLS works yet HTTP `404` | Host/path/location/backend route | `curl -i`, Nginx server/location, upstream log |
| TLS works yet HTTP `421` | Misdirected request/SNI/authority mismatch | Check `$ssl_server_name`, Host, HTTP/2 connection |
| TLS works yet HTTP `502` | Backend TCP/TLS, DNS, or response error | Nginx error log, `$upstream_addr`, `s_client` to backend |
| HTTPS redirect loops | Conflicting canonical scheme/host across CDN, Nginx, app | `curl -v -L --max-redirs 5`, inspect each `Location` |
| ALPN skips `h2` | HTTP/2 disabled or client/server lack overlap | `s_client -alpn h2,http/1.1`, `curl --http2 -v` |
| HTTP/2 works yet app fails | TLS/ALPN doesn't guarantee healthy backend route | Real GET, backend logs, HTTP status/body |
| WebSocket `wss://` fails handshake | TLS, Upgrade headers, proxy, or backend | Check TLS first, then 101 handshake and proxy |
| gRPC TLS works yet RPC fails | HTTP/2, `grpc-status`/trailers, `grpc_pass`, backend | gRPC client/RPC logs, not just `s_client` |
| No access log on TLS failure | Aborted before HTTP request formed | Nginx error log, CDN/LB logs, and SNI check |

**Effective diagnostic order:** DNS → TCP/QUIC → TLS certificate/protocol → HTTP routing/status → upstream → application payload. Never raise timeouts or disable cert checks before knowing which layer failed.

## 14. Verification Workflow After Swapping Certificates or TLS Config

### 14.1. Pre-Deployment

1. Confirm certificate SANs cover every served hostname and required alias.
2. Check `notBefore`/`notAfter`, intermediate chain, matching private key, and Nginx read permissions.
3. On multi-node setups, sync certificates/configs across all listeners/IPs.
4. Confirm TLS policy (TLS 1.2/1.3, ALPN/HTTP2) matches target clients.
5. Verify Nginx picks the right cert per **SNI** and sets a safe default TLS server policy for unknown hostnames.
6. For HTTPS upstreams, separately verify CA, SAN, `proxy_ssl_verify on`, and connectivity from the Nginx environment.

### 14.2. Post-Deployment

Run a reproducible verification set:

~~~bash
# 1. Config and version:
nginx -V
sudo nginx -t

# 2. Standard GET and TLS verification:
curl -v https://app.example.test/health

# 3. Verify hostname and TLS via OpenSSL:
openssl s_client -connect app.example.test:443 \
  -servername app.example.test \
  -verify_hostname app.example.test \
  -verify_return_error -brief </dev/null

# 4. Verify HTTP redirect:
curl -i http://app.example.test/health

# 5. Verify HTTP/2 if supported:
curl --http2 -v https://app.example.test/health

# 6. Probe a specific origin IP:
curl --resolve app.example.test:443:192.0.2.45 \
  -v https://app.example.test/health
~~~

These are **sample commands**, not assertions that example servers exist. In production, probe only authorized hosts/IPs, covering both IPv4/IPv6 and live traffic endpoints.

### 14.3. Acceptance Criteria

| Item | Pass Criteria |
|---|---|
| TCP/TLS | Clean handshake, policy-compliant version and cipher |
| Hostname | SAN and verification match **URL name** |
| Chain | Trusted CA passes and intermediates are complete |
| Expiry | Certificate unexpired with ample rotation runway |
| SNI | Expected cert served per virtual host/IP |
| ALPN | `h2` or `http/1.1` as intended; verified live, not assumed from config |
| HTTP redirect | Upgrades to canonical hostname/scheme without loops |
| HTTP status/body | Real endpoint returns expected content; Nginx health != backend health |
| HTTPS upstream | Nginx verifies backend cert/identity where required |
| Observability | Logs/metrics capture successes alongside TLS/upstream failures |

Replacing certificates is recurring work with **a future expiration date**: monitor expiry on every endpoint and alert well ahead of time rather than letting users hit `curl (60)` first.

## 15. Practice Exercises and Self-Check Questions

1. Run `curl -v https://app.example.test/`. Classify each output line into DNS, TCP, TLS handshake, certificate verification, ALPN, or HTTP.
2. Why doesn't `curl -I` prove a GET API works? Suggest a command showing GET status/headers without printing the whole body.
3. Compare `curl https://192.0.2.45/`, `curl -H 'Host: app.example.test' https://192.0.2.45/`, and `curl --resolve app.example.test:443:192.0.2.45 https://app.example.test/`. Which preserves proper SNI/hostname verification?
4. A machine hosts two HTTPS virtual hosts sharing one IP. Why can `openssl s_client -connect IP:443` without `-servername` return a different certificate?
5. Is `-servername` alone enough to verify a certificate against a hostname? Explain `-verify_hostname` and `-verify_return_error`.
6. A server sends the leaf without an intermediate. Why might a browser open the site while an OpenSSL/curl client fails chain checks?
7. Using `openssl x509` to check `notBefore`/`notAfter` and SAN, how do you detect whether a cert expires in under 7 days?
8. Why doesn't wildcard `*.example.test` automatically validate `api.dev.example.test`?
9. Compare `openssl s_client -tls1_2` and `-tls1_3`. If one probe fails, can you conclude the server is down? What else must you check?
10. ALPN negotiates `h2`, yet typing a manual HTTP/1.1 request in `s_client` fails. Why? Which tool tests real HTTP/2?
11. Does `curl --http2` guarantee HTTP/2 was negotiated? Verify with `%{http_version}` and verbose output.
12. Explain why client → Nginx HTTPS succeeds yet Nginx returns 502 when `proxy_pass https://backend` faces a bad backend cert.
13. Write an upstream HTTPS config enforcing `proxy_ssl_verify on`, internal CA, SNI, and hostname checks. Highlight the difference between `proxy_set_header Host` and `proxy_ssl_name`.
14. For mTLS, compare `curl --cacert`, `--cert`, and `--key`. Who verifies whom?
15. A browser with HSTS silently upgrades HTTP URLs to HTTPS while `curl` gets 308 from the server. Why don't these two observations contradict?
16. After a DNS change, an HTTPS hostname resolves to two IPs where one serves an old certificate. Propose `curl --resolve` and `s_client -connect IP:443 -servername ...` commands to check each node.
17. Distinguish `curl (6)`, `(7)`, `(35)`, `(60)`, and HTTP 502. Name the layer and next check for each.
18. A TLS connection is rejected before Nginx creates an HTTP request. Why might the HTTP access log be empty? Where else should you look?
19. Design a test matrix for `www.example.test`, `app.example.test`, and `api.example.test` across ports 80/443 covering hostname, SNI, cert, redirect, response, and backend.
20. Design a certificate-replacement checklist with rollback covering version, chain, SAN, expiry, multi-node consistency, ALPN, HTTP checks, and expiry alerting.

During hands-on work, record **original URL**, **connected IP**, **SNI**, **certificate subject/SAN/issuer/expiry**, **verification result**, **TLS version/cipher**, **ALPN**, **HTTP status**, **redirect chain**, and **upstream status**. Keeping layers separated pinpoints whether an HTTPS failure comes from certs, Nginx config, upstream proxies, or backends—instead of masking bugs by disabling TLS checks.
