# Redirect Loops and Applications Receiving the Wrong Protocol or Domain

An application behind Nginx can continuously redirect between HTTP and HTTPS, between `www` and the apex domain, or generate absolute URLs pointing to an internal hostname. Users encounter "too many redirects" errors, repeating login pages, or links pointing to the wrong domain. These errors typically occur when multiple layers issue redirects or the application does not know which protocol and hostname the client's original request used.

In a reverse proxy architecture, the application usually sees only the connection from Nginx. If a client connects via HTTPS yet Nginx proxies to the application over HTTP, the application may mistake the original request for HTTP and keep redirecting to HTTPS. If TLS is terminated at a load balancer in front of Nginx, Nginx's **$scheme** variable may remain **http** even though the client used HTTPS. Similarly, if Nginx sends an internal **Host** or fails to forward the public hostname, the application may generate redirects to the wrong domain.

To resolve this cleanly, map out the request path, identify where TLS terminates, normalize `Host` and forwarded headers, configure the application to trust the right proxies, and inspect every `Location` header in the redirect chain. This lesson guides you through diagnosing and fixing these issues in Nginx and backing applications.

## 1. Why Do Proxies Cause Redirect Loops?

A redirect is a `3xx` response carrying a **Location** header instructing the client to request a different URL. A redirect loop occurs when components bounce requests back and forth without ever reaching a stable destination.

Example:

~~~text
Browser --HTTPS--> Load Balancer --HTTP--> Nginx --HTTP--> Application
   ^                                                  |
   |                                                  |
   +---------------- 302 Location: https://... ------+
~~~

The client already used HTTPS externally, yet the application sees only HTTP from the proxy. The application concludes the request is insecure and redirects to HTTPS. The client re-sends HTTPS to the load balancer; the load balancer again forwards HTTP inward; the application redirects again. The cycle repeats.

Common causes:

- TLS terminates at the load balancer, so Nginx or the application sees only HTTP.
- Nginx terminates TLS yet fails to send **X-Forwarded-Proto** to the application.
- The application is not configured to trust forwarded headers from valid proxies.
- Both Nginx and the application enforce HTTP-to-HTTPS redirects without agreeing on external protocol state.
- Multiple layers canonicalize hostnames inconsistently, e.g., `www` to apex and apex back to `www`.
- `Host` or forwarded host headers are not forwarded properly.
- The application constructs absolute URLs from an internal hostname or internal port.
- Auth cookies are not sent back due to mismatched `Domain`, `Path`, `Secure`, or `SameSite` attributes; the app assumes the user is unauthenticated and loops back to login.
- Application redirects are rewritten improperly by Nginx via **proxy_redirect**.
- Browsers cache `301`/`308` redirects or HSTS, causing test results to differ from fresh requests.

## 2. Identifying TLS Architecture and Request Path

Before editing configurations, identify which component accepts HTTPS connections and where TLS is decrypted.

### 2.1. Nginx Terminates TLS Directly

~~~text
Client --HTTPS--> Nginx --HTTP--> Application
~~~

Nginx accepts the HTTPS connection. Inside the TLS server block, **$scheme** is **https**. When proxying to the application over HTTP, Nginx must convey the public protocol details:

~~~nginx
location / {
    proxy_pass http://app_backend;

    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header X-Forwarded-Port $server_port;
}
~~~

The application must be configured to trust forwarded headers sent by Nginx from a trusted source. Upon receiving **X-Forwarded-Proto: https**, the app can emit HTTPS URLs, mark cookies `Secure`, and avoid redirecting to HTTPS again.

If Nginx also serves HTTP on port 80, redirect HTTP to HTTPS at Nginx using a fixed canonical hostname:

~~~nginx
server {
    listen 80;
    server_name app.example.com;

    return 301 https://app.example.com$request_uri;
}
~~~

Use the hostname defined for the virtual host. Do not reflect an arbitrary `Host` into `Location` without an allowlist and `Host` header validation; doing so creates open redirects or poisoned URLs.

### 2.2. Load Balancer Terminates TLS Before Nginx

~~~text
Client --HTTPS--> Load Balancer --HTTP--> Nginx --HTTP--> Application
~~~

This setup easily triggers redirect loops. The connection from the load balancer to Nginx is HTTP, so **$scheme** at Nginx is **http**, even though the external client used HTTPS.

The load balancer should:

1. Strip or overwrite client-supplied forwarded headers.
2. Emit a trusted **X-Forwarded-Proto** value, typically **https** or **http** matching the external connection.
3. Pass the public hostname via `Host` or **X-Forwarded-Host** per design.
4. Permit only valid load balancer sources to reach Nginx's internal listener.

Nginx can forward the external protocol already validated by the load balancer:

~~~nginx
location / {
    proxy_pass http://app_backend;

    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Host $host;
    proxy_set_header X-Forwarded-Proto $http_x_forwarded_proto;
    proxy_set_header X-Forwarded-Port $http_x_forwarded_port;
}
~~~

This configuration is safe only when Nginx accepts traffic exclusively from trusted load balancers and the load balancer always overwrites incoming headers with values it determines. If clients can connect directly to Nginx and inject **X-Forwarded-Proto: https**, they can spoof the external scheme.

This example assumes the load balancer preserves the public hostname in `Host`. If the load balancer replaces `Host` with an internal hostname while placing the public hostname in `X-Forwarded-Host`, Nginx must forward the validated `X-Forwarded-Host` value rather than using **$host**. Do this only when the load balancer strips client-supplied values and hostnames are constrained to an allowlist of valid domains.

If serving a single fixed HTTPS hostname and the load balancer always terminates TLS, you can set explicit public values such as **X-Forwarded-Proto https** and **X-Forwarded-Port 443**. Do not hardcode these if the same listener accepts both external HTTP and HTTPS.

### 2.3. Load Balancer Terminates TLS and Connects via HTTPS to Nginx

~~~text
Client --HTTPS--> Load Balancer --HTTPS--> Nginx --HTTP--> Application
~~~

Here Nginx also receives HTTPS, so **$scheme** is typically **https**. However, verify whether the load balancer preserves the hostname, SNI, and forwarded headers as designed. If the load balancer uses HTTPS to Nginx with an internal hostname, **$host** or **$server_name** may not be the public hostname.

Even when both legs are encrypted with TLS, the application still needs to know the public URL the client used. Forwarded host and port must reflect the public endpoint, not Nginx's internal address.

### 2.4. Diagramming Before Fixing

Document each hop explicitly:

| Hop | Protocol | Visible Hostname/Port | Component Setting Forwarded Headers |
|---|---|---|---|
| Client → Edge | HTTP or HTTPS | Public domain | Clients may send untrusted headers |
| Edge → Nginx | HTTP or HTTPS | Host/SNI per edge config | Load balancer must sanitize |
| Nginx → App | HTTP or HTTPS | Host sent by Nginx | Nginx forwards validated values |
| App → Client | 3xx response or content | Location built by app or Nginx | Inspect redirect origin |

Do not infer the external protocol from the protocol between Nginx and the upstream. Two legs can use different protocols.

## 3. Distinguishing Host and Scheme Variables in Nginx

These variables have distinct meanings. Using the wrong variable is a common reason applications receive the wrong domain or port.

| Variable | Meaning |
|---|---|
| **$scheme** | Protocol of the current connection to Nginx: `http` or `https` |
| **$host** | Host determined by Nginx from request line/`Host` header or matching server name; normally omits port |
| **$http_host** | Raw `Host` header value from client, typically preserving port if sent |
| **$server_name** | Name of the server block selected by Nginx config |
| **$server_port** | Local port the request connected to on Nginx |
| **$request_uri** | Original URI including query string |
| **$uri** | Current normalized URI without query string |
| **$http_x_forwarded_proto** | `X-Forwarded-Proto` value received from the prior hop |
| **$http_x_forwarded_host** | `X-Forwarded-Host` value received from the prior hop |
| **$http_x_forwarded_port** | `X-Forwarded-Port` value received from the prior hop |

### 3.1. Forwarding Host Correctly

By default, Nginx proxying to an upstream can send `Host` matching the upstream name in **proxy_pass**. If the application needs the public hostname, declare it explicitly:

~~~nginx
proxy_set_header Host $host;
proxy_set_header X-Forwarded-Host $host;
~~~

**$host** usually fits when Nginx already selected the right virtual host and hostnames are constrained by `server_name`. **$http_host** preserves the raw incoming `Host` header, including any port; use it only if the app genuinely needs it and `Host` is validated.

If the application serves a single canonical domain, you can set a fixed `Host`:

~~~nginx
proxy_set_header Host app.example.com;
proxy_set_header X-Forwarded-Host app.example.com;
~~~

This avoids trusting arbitrary client `Host` values. With multiple valid domains, use separate virtual hosts or an explicit allowlist mapping.

### 3.2. Forwarding Protocol Correctly

When Nginx receives HTTPS directly:

~~~nginx
proxy_set_header X-Forwarded-Proto $scheme;
~~~

When Nginx receives HTTP from a TLS-terminating load balancer, **$scheme** does not represent the client's protocol. Instead, forward the `X-Forwarded-Proto` validated by the load balancer, or set a fixed value if the listener serves only one external protocol.

Never blindly trust **$http_x_forwarded_proto** from arbitrary internet clients. Forwarded headers are untrusted input unless overwritten and enforced at a trust boundary.

### 3.3. Watch proxy_set_header Inheritance Rules

**proxy_set_header** directives inherit from an enclosing block only if the current block declares no `proxy_set_header` directives at all. For instance, if shared `http`-level config defines `Host`, `X-Forwarded-Proto`, and `X-Forwarded-For`, yet one `location` adds a custom `proxy_set_header`, all parent-level headers stop inheriting into that location.

To keep applications from missing `Host` or scheme on specific routes, place the complete proxy header set in a shared snippet and include it consistently across all proxied locations. Whenever adding a directive, check the merged config with **nginx -T**.

## 4. Standardizing Forwarded Headers and Trust Boundaries

Forwarded headers inform the application about the request before it traversed proxies. They are security-safe only when the application knows which proxies are allowed to supply them.

### 4.1. Standard Header Set

~~~nginx
proxy_set_header Host $host;
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
proxy_set_header X-Forwarded-Host $host;
proxy_set_header X-Forwarded-Proto $scheme;
~~~

- **Host:** hostname the application sees as the request host.
- **X-Real-IP:** client address currently identified by Nginx.
- **X-Forwarded-For:** chain of proxy addresses.
- **X-Forwarded-Host:** original public hostname.
- **X-Forwarded-Proto:** original public protocol.

This example fits when Nginx terminates TLS directly and `$remote_addr` reflects the source to record. When Nginx sits behind a load balancer, adjust IP and proto handling per your trust boundary.

### 4.2. Never Trust Client-Supplied Headers

A client can send:

~~~http
X-Forwarded-Proto: https
X-Forwarded-Host: attacker.example
X-Forwarded-For: 203.0.113.10
~~~

If Nginx passes these through without verifying the source, the application may generate absolute URLs pointing to an attacker-controlled domain, treat HTTP requests as HTTPS, or record spoofed client IPs.

Safe design:

1. Allow only identified proxies/load balancers to reach internal listeners.
2. At the edge proxy, strip client-supplied forwarded headers and regenerate clean values.
3. Nginx trusts values only from upstream proxies inside the trust boundary.
4. Nginx sends a consistent header set to the application.
5. The application enables trust proxy only for exact hops or proxy IP ranges.
6. Validate `Host` against an allowlist at both Nginx and the application.

Do not widen trust proxy settings indiscriminately just to fix a redirect loop. When an app trusts every proxy or forwarded header, clients can spoof scheme, host, and IP.

### 4.3. X-Forwarded-For and Real IP Are Separate Concerns

Behind a load balancer, **$remote_addr** is typically the load balancer's IP. To extract the client IP, configure the Real IP module with trusted proxy sources:

~~~nginx
http {
    set_real_ip_from 10.20.0.0/16;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;
}
~~~

Replace the example CIDR with actual proxy addresses. Do not trust an entire private network if untrusted workloads share it. Configuring real IP does not resolve `X-Forwarded-Proto`; handle and verify both header types separately.

In a setup behind a load balancer, **$proxy_add_x_forwarded_for** appends **$remote_addr** to the incoming `X-Forwarded-For` string. Without the Real IP module configured, the appended address is typically the load balancer's address; with Real IP configured, it may be the client address. The application must trust the right proxy chain instead of picking an element based on flawed hop-count assumptions.

## 5. Sample Configurations by Architecture

### 5.1. Nginx Terminates TLS and Proxies HTTP to Application

~~~nginx
upstream app_backend {
    server 127.0.0.1:8080;
}

server {
    listen 80;
    server_name app.example.com;

    return 301 https://app.example.com$request_uri;
}

server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /etc/nginx/tls/app.example.com.crt;
    ssl_certificate_key /etc/nginx/tls/app.example.com.key;

    location / {
        proxy_pass http://app_backend;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Port $server_port;
    }
}
~~~

In this configuration, Nginx receives HTTPS directly on port 443, so **$scheme** is `https`. The application receives the public `Host` and `X-Forwarded-Proto=https` even though the internal Nginx-to-app leg uses HTTP.

### 5.2. Load Balancer Terminates TLS, Nginx Receives Internal HTTP

The following assumes listener 8080 only accepts connections from a trusted load balancer, and that the load balancer strips client headers and sets `X-Forwarded-Proto` and `X-Forwarded-Host`:

~~~nginx
map $http_x_forwarded_proto $external_scheme {
    default $scheme;
    http    http;
    https   https;
}

upstream app_backend {
    server 10.0.0.21:8080;
    server 10.0.0.22:8080;
}

server {
    listen 10.0.0.10:8080;
    server_name app.example.com;

    if ($external_scheme = http) {
        return 301 https://app.example.com$request_uri;
    }

    location / {
        proxy_pass http://app_backend;

        proxy_set_header Host app.example.com;
        proxy_set_header X-Forwarded-Host app.example.com;
        proxy_set_header X-Forwarded-Proto $external_scheme;
        proxy_set_header X-Forwarded-Port 443;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
~~~

This example serves a single canonical domain over public HTTPS only. An **if** with **return** is a clean usage for issuing redirects; avoid expanding into complex rewrite branches inside locations.

Use this pattern only when the internal listener is restricted via firewall/security group/NetworkPolicy to the load balancer. If clients can reach the listener directly and send `X-Forwarded-Proto=https`, **$external_scheme** can be spoofed. If the load balancer does not set forwarded proto, fix the edge config before trusting it.

### 5.3. Nginx Receiving Traffic for Multiple Hostnames

If multiple hostnames are permitted, declare separate server blocks and reject unlisted `Host` values. Example with one primary domain and one alias on HTTP:

~~~nginx
server {
    listen 80;
    server_name www.example.com;
    return 301 https://app.example.com$request_uri;
}

server {
    listen 80;
    server_name app.example.com;
    return 301 https://app.example.com$request_uri;
}

server {
    listen 80 default_server;
    server_name _;
    return 444;
}
~~~

For HTTPS, configure matching server blocks and valid certificates for each alias hostname because TLS handshakes occur before HTTP redirects. Use a default server to handle undeclared `Host` headers; never reflect arbitrary client-sent hostnames into `Location`.

## 6. Distinguishing Nginx Redirects from Application Redirects

A redirect chain can be produced by multiple layers. Determine where `301`/`302`/`307`/`308` responses originate before making edits.

### 6.1. Nginx-Generated Redirects

Directives such as:

~~~nginx
return 301 https://app.example.com$request_uri;
rewrite ^ https://app.example.com$request_uri permanent;
~~~

or redirects inside server blocks can emit `Location` before requests ever reach the upstream.

Check:

- Selected `server_name` and listener.
- HTTP/HTTPS of the incoming connection to Nginx.
- Redirect conditions.
- Host and port in `Location`.
- Whether a fronting load balancer already terminated TLS.
- Whether two layers both redirect scheme or canonical host.

If TLS terminates at a load balancer, Nginx redirects relying on **$scheme** will always see HTTP. Use the validated forwarded proto or let the load balancer manage redirects.

### 6.2. Application-Generated Redirects

Applications usually redirect when:

- The request is not recognized as secure.
- The host is missing from allowed hosts.
- The public/canonical base URL is misconfigured.
- Session cookies are not sent back.
- Authentication middleware fails to recognize the session.
- A route enforces trailing slashes or a canonical domain.
- SSO callback URLs mismatch the registered scheme/host.

If the app generates **Location: http://app.internal:8080/login**, check its public URL setting, forwarded headers, and trusted proxy settings. Fix URL generation so the app knows its public endpoint rather than rewriting every response in Nginx.

### 6.3. What Does proxy_redirect Do?

**proxy_redirect** rewrites **Location** and **Refresh** headers inside upstream responses according to configured rules. It does not change the `Host` or scheme of the request sent to the application.

Example where a legacy app returns:

~~~http
Location: http://app.internal:8080/login
~~~

You can apply a specific rule:

~~~nginx
location / {
    proxy_pass http://app_backend;
    proxy_redirect http://app.internal:8080/ https://app.example.com/;
}
~~~

This is a compatibility workaround for legacy apps whose public URL cannot be fixed immediately. Prefer fixing the application to emit proper `Location` headers itself. Use **proxy_redirect off** only once you have confirmed the upstream always emits valid URLs and needs no Nginx `Location` rewriting.

Do not use `proxy_redirect` to mask an app receiving the wrong `X-Forwarded-Proto` or `Host`; other URLs embedded in HTML, emails, JSON, or cookies will still be wrong.

## 7. Wrong Hostname, Canonical Domains, and Virtual Host Selection

### 7.1. Host and SNI Can Mismatch

With HTTPS, the TLS handshake uses SNI so the client specifies a hostname before sending HTTP requests. Afterward, the HTTP `Host` header selects the virtual host at the HTTP layer. If SNI and `Host` mismatch, Nginx may pick a different certificate or server block than expected.

Check:

- `server_name` on each virtual host.
- Certificate SAN/CN matching the hostname.
- SNI sent by the client.
- `Host` header after TLS handshake.
- Default server of that address/port.
- Whether the load balancer preserves `Host` or swaps in an internal hostname.

### 7.2. Using a Fixed Canonical Hostname

Suppose the app has only one primary domain **app.example.com**. All aliases should redirect to this domain:

~~~nginx
server {
    listen 80;
    server_name www.example.com app.example.com;
    return 301 https://app.example.com$request_uri;
}
~~~

If this server block handles `app.example.com` on port 80 as well, the redirect is valid. For HTTPS, add matching server blocks and certificates for aliases. Never redirect an unvalidated hostname to a domain taken directly from the `Host` header.

### 7.3. Host Allowlists in the Application

Many frameworks enforce allowed hosts or trusted hosts. List valid domains explicitly. Nginx's `server_name` selects virtual hosts, yet does not replace app-level validation if the app can be reached via another path.

When the app generates password reset links, SSO callbacks, or absolute URLs, the hostname must come from a canonical config or validated `Host`. Reading an arbitrary `Host` header allows attackers to poison password reset links toward an attacker domain.

## 8. Redirect Loops Caused by Cookies and Sessions

Not every login loop is HTTP/HTTPS-related. An application can redirect back to login because the browser does not send the session cookie on the next request.

Inspect cookie attributes:

- **Domain:** is the cookie sent for the current hostname?
- **Path:** does the path scope cover required routes?
- **Secure:** browsers send `Secure` cookies only over HTTPS; does the app recognize external requests as HTTPS to emit this flag properly?
- **SameSite:** is the cookie sent during cross-site SSO navigation flows?
- **Expires/Max-Age:** did the cookie expire or get overwritten immediately after issuance?
- **Duplicate cookies:** do same-named cookies with differing `Domain`/`Path` cause the app to read the wrong one?

When TLS terminates at a proxy, the app must trust the right forwarded proto to classify requests as secure. Otherwise, frameworks may omit `Secure` cookies or issue incorrect redirects. Never strip `Secure` or downgrade `SameSite` just to stop a login loop; fix proxy recognition and cookie configuration to match the actual login flow.

Use browser developer tools to confirm whether cookies are set and sent back. Never copy session values or tokens into tickets/logs.

## 9. Diagnosing a Redirect Chain

### 9.1. Inspecting Each Location Response

Use `curl` to inspect the first response without following redirects:

~~~bash
curl -sS -D - -o /dev/null --max-redirs 0 \
  https://app.example.com/login
~~~

Follow the full chain:

~~~bash
curl -sS -L -D - -o /dev/null --max-redirs 10 \
  https://app.example.com/login
~~~

Inspect every hop:

- Status 301, 302, 303, 307, or 308.
- `Location` header.
- Hostname, scheme, port, and path of the next URL.
- Does the exact same URL repeat?
- Does it bounce between HTTP and HTTPS?
- Does it bounce between `www` and the apex domain?
- Does it loop between login and callback?

Use `GET` as shown because `HEAD` can take different code paths than real requests. If the issue happens only after logging in, reproduce using a test browser profile with a synthetic session cookie or authorized test account.

### 9.2. Comparing Public Edge with Nginx Origin

If Nginx terminates TLS directly, test origin using `--resolve` to preserve hostname and SNI:

~~~bash
curl -sS -D - -o /dev/null \
  --resolve app.example.com:443:203.0.113.20 \
  https://app.example.com/login
~~~

The IP address here is a placeholder. Use your staging or authorized origin IP. Never skip TLS verification in routine tests.

If a load balancer terminates TLS and Nginx receives only internal HTTP, test from an authorized test network sending the exact `Host` and forwarded proto headers the load balancer emits. Never expose internal listeners to the internet to run tests.

### 9.3. Using Browser Developer Tools

In the Network tab:

1. Enable **Preserve log** to keep all requests across the redirect chain.
2. Inspect status and `Location` of every response.
3. Check whether request URLs change scheme/host/port.
4. Check whether `Cookie` request headers carry the session cookie.
5. Check whether `Set-Cookie` responses have proper `Domain`, `Path`, `Secure`, and `SameSite`.
6. Record request IDs and cross-reference server logs.

Browsers cache HSTS and permanent redirects. An earlier `301` redirect can skew subsequent tests. Use a fresh test profile or clear site data for that origin in your test environment to distinguish browser caching from live server redirects.

HSTS can silently upgrade HTTP to HTTPS inside the browser before any HTTP packet leaves the network. In that case, Nginx does not record an HTTP request followed by a redirect. Compare `curl` with a clean browser profile to determine where scheme changes originate.

## 10. Logging to See What the App Receives and What Nginx Returns

A diagnostic log should record scheme, host, server block, forwarded proto/host, and `Location` returned by Nginx or upstream. Never log `Authorization` or `Cookie`.

Example:

~~~nginx
log_format redirect_diag escape=json
    '{"time":"$time_iso8601",'
    '"request_id":"$request_id",'
    '"host":"$host",'
    '"http_host":"$http_host",'
    '"server_name":"$server_name",'
    '"scheme":"$scheme",'
    '"forwarded_proto":"$http_x_forwarded_proto",'
    '"forwarded_host":"$http_x_forwarded_host",'
    '"status":"$status",'
    '"location":"$sent_http_location",'
    '"upstream_location":"$upstream_http_location",'
    '"upstream_addr":"$upstream_addr",'
    '"upstream_status":"$upstream_status",'
    '"uri":"$uri"}';

access_log /var/log/nginx/redirect-diag.log redirect_diag;
~~~

Useful fields:

- **scheme:** protocol of the leg connecting to Nginx.
- **forwarded_proto:** protocol declared by the preceding hop.
- **host/http_host:** hostname resolved by Nginx and raw `Host` header.
- **server_name:** selected server block.
- **location:** `Location` header sent by Nginx to the client.
- **upstream_location:** `Location` header sent by upstream to Nginx.
- **upstream_status/address:** which upstream returned the response and its status.
- **request_id:** ID to correlate related logs.

Use **escape=json** to escape values cleanly in JSON logs. `$uri` is chosen to avoid logging query strings that may contain tokens or personal data. If query inspection is necessary, use synthetic data in staging.

If **upstream_location** differs from **location**, inspect `proxy_redirect` or another response-rewriting layer. If both point to the wrong URL, fix the upstream/app or forwarded headers.

## 11. Configuring the Application to Trust the Right Proxies

Nginx may send exact forwarded headers yet the application ignores them unless proxy trust is enabled. Configuration varies by framework.

Example with Express:

~~~javascript
// Trust exactly one proxy hop when architecture actually has one trusted proxy.
app.set('trust proxy', 1);
~~~

Do not set `trust proxy` to `true` carelessly if the app can accept direct client connections or variable hop counts. Configure exact hop counts or proxy IP ranges matching your deployment topology.

With Django, a common setting when a proxy terminates TLS in front:

~~~python
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
ALLOWED_HOSTS = ["app.example.com"]
~~~

The application should trust this header only when requests arrive from controlled proxies that always overwrite incoming values. Check host forwarding settings as well if the app generates absolute URLs from forwarded hosts.

If Django needs **X-Forwarded-Host** to identify the public host, you may need **USE_X_FORWARDED_HOST = True** paired with strict **ALLOWED_HOSTS**. Enable only when trusted proxies overwrite this header; otherwise, spoofed client `Host` values can poison URLs emitted by the application.

For other frameworks, look up equivalent settings for:

- Trusted proxies or proxy hop count.
- Secure request detection.
- Forwarded host.
- Allowed hosts.
- Public/base URL.
- Cookie `Secure`, `SameSite`, and domain.

Never trust proxies across an entire network without verifying request sources. Never leave backends directly reachable by clients while the app trusts all forwarded headers.

## 12. Common Configuration Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using `$scheme` when TLS terminated at LB | Nginx sends `X-Forwarded-Proto: http` despite HTTPS client | Use LB-validated forwarded proto |
| Omitting `X-Forwarded-Proto` | App assumes HTTP and loops redirecting to HTTPS | Forward public scheme and configure proxy trust properly |
| Trusting client-supplied `X-Forwarded-Proto` | Clients can spoof scheme | Edge proxy strips and rewrites header; restrict ingress to Nginx |
| Not sending public `Host` | App redirects to internal hostname | Send proper `Host`/`X-Forwarded-Host` or configure canonical URL |
| Unvalidated `$http_host` | Can reflect arbitrary hostname/port | Use `$host`, fixed `Host`, or allowlist |
| Multiple layers redirecting HTTPS | Creates redirect loops or conflicting rules | Designate one canonical redirect layer and share scheme state |
| `www` redirects to apex while app redirects back | Hostname loop | Align canonical domain across DNS, Nginx, and app |
| App does not trust proxy | `Secure` cookies or absolute URLs break | Configure trusted proxies matching actual hops/IPs |
| Isolated `proxy_set_header` inside location | Parent-level headers stop inheriting | Include the complete proxy header snippet consistently |
| Broad `proxy_redirect` workaround | Masks root cause and can corrupt valid `Location` headers | Fix public URL/forwarded headers; rewrite specific rules only if needed |
| Mismatched cookie `Secure`/`Domain`/`Path` | Sessions not sent back, login loop | Inspect `Set-Cookie` and browser requests |
| Browser caches old `301`/HSTS | Tests do not reflect current config | Use `curl` or a clean test browser profile |

## 13. Step-by-Step Troubleshooting Workflow

When receiving reports of "too many redirects" or wrong domain/protocol URLs:

1. Collect the initial URL, browser, timestamp, request ID, and environment.
2. Trace redirects with `curl`, recording every status and `Location`.
3. Determine which hop terminates TLS: CDN, load balancer, Nginx, or application.
4. Diagram protocol and hostname across each hop.
5. Cross-reference `$scheme`, `$host`, `$server_name`, and forwarded headers in Nginx logs.
6. Determine whether redirects are generated by Nginx or the upstream.
7. Check `Host`, `X-Forwarded-Host`, `X-Forwarded-Proto`, and port received by the app.
8. Check framework proxy trust, allowed hosts, and public/base URL settings.
9. Verify whether session cookies are set and returned over the active domain/protocol.
10. Inspect `proxy_redirect` and redirect rules in LB, Nginx, and app.
11. Fix one layer at a time in staging.
12. Test HTTP/HTTPS, apex/alias domains, login/SSO, and API routes.
13. Post-deploy, monitor redirect counts, `3xx` rates, request IDs, and logs across all hops.

## 14. Hands-On Exercise: Fixing a Redirect Loop When TLS Terminates at the Load Balancer

**Scenario:** Clients access **https://app.example.com**. The load balancer terminates TLS and forwards HTTP to Nginx on internal port 8080. Nginx proxies HTTP to the application. The app keeps redirecting to HTTPS because it thinks requests arrived via HTTP.

**Steps:**

1. Diagram the connection path and confirm TLS terminates at the load balancer.
2. Confirm the load balancer strips client `X-Forwarded-Proto` and sets `https` for external HTTPS requests.
3. Restrict Nginx listener 8080 to accept traffic only from the load balancer.
4. Configure Nginx to read forwarded proto from the trusted load balancer.
5. Forward `Host`, `X-Forwarded-Host`, `X-Forwarded-Proto`, and `X-Forwarded-Port` with accurate public values.
6. Configure the app to trust only the proxy network/hop count actually present.
7. Set canonical public URL and allowed host to `app.example.com`.
8. Send a request via the load balancer and confirm the app sees scheme `https` and host `app.example.com`.
9. Run `curl -L` to verify the redirect chain terminates cleanly at the destination without looping.
10. Inspect `Set-Cookie` for appropriate `Secure`, `Domain`, `Path`, and `SameSite` flags.
11. Test external HTTP to confirm only a single redirect to HTTPS occurs.
12. Inspect Nginx and application logs to confirm clients cannot spoof forwarded headers.

Example Nginx config in staging:

~~~nginx
map $http_x_forwarded_proto $external_scheme {
    default $scheme;
    http    http;
    https   https;
}

upstream app_backend {
    server 10.0.0.21:8080;
}

server {
    listen 10.0.0.10:8080;
    server_name app.example.com;

    if ($external_scheme = http) {
        return 301 https://app.example.com$request_uri;
    }

    location / {
        proxy_pass http://app_backend;

        proxy_set_header Host app.example.com;
        proxy_set_header X-Forwarded-Host app.example.com;
        proxy_set_header X-Forwarded-Proto $external_scheme;
        proxy_set_header X-Forwarded-Port 443;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
~~~

This example assumes the load balancer always overwrites `X-Forwarded-Proto`, emits only `http` or `https`, and is the sole source permitted to connect to the listener. If those guarantees do not hold, do not use forwarded headers for redirects until the trust boundary is fixed.

**Completion Criteria:**

- Identify which component terminates TLS.
- Explain why `$scheme` can differ from the client's protocol.
- Distinguish `$host`, `$http_host`, `$server_name`, and forwarded host.
- Configure accurate `Host` and `X-Forwarded-Proto` for the application.
- Trust forwarded headers only from verified proxies.
- Distinguish Nginx redirects from upstream redirects.
- Understand the role and limits of `proxy_redirect`.
- Inspect cookies/sessions during login redirect loops.
- Use `curl` and logs to trace every `Location` response.
- Verify canonical domain, HTTP/HTTPS, and login after fixing.

## 15. Self-Check Questions

1. Why might Nginx see `$scheme` as `http` while the client uses HTTPS?
2. How does a redirect loop occur when TLS terminates at a load balancer?
3. What are the differences between `$host`, `$http_host`, and `$server_name`?
4. When should you send `X-Forwarded-Proto $scheme`?
5. When must you forward `$http_x_forwarded_proto` from a load balancer?
6. Why must you never trust `X-Forwarded-Proto` sent by internet clients?
7. How do `Host` and `X-Forwarded-Host` affect absolute URLs generated inside applications?
8. Which part of a response does `proxy_redirect` modify, and which part of a request does it leave untouched?
9. Why can declaring `proxy_set_header` in one `location` drop inherited headers?
10. How can cookie `Secure`, `Domain`, `Path`, and `SameSite` attributes cause login loops?
11. How do you tell an Nginx redirect apart from an application redirect?
12. Why must you inspect both TLS SNI and HTTP `Host` when investigating wrong-domain issues?
13. Which fields should be logged in access logs to investigate redirects without exposing tokens/cookies?

A redirect loop usually stems from proxy layers and applications disagreeing on public hostname or protocol. Identify TLS termination, sanitize forwarded headers at the trust boundary, configure the application to trust the right proxies, and choose a single canonical redirect owner. Trace every `Location` response via `curl`, browser tools, and logs to confirm the final request lands on the right domain, scheme, and preserved login state.
