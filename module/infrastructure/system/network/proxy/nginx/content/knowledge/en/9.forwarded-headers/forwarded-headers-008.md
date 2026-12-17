# Distinguishing $remote_addr and $realip_remote_addr After IP Restoration

When Nginx sits directly in front of users, the network connection's IP address is usually also the user's address. However, when deployed behind a CDN, load balancer, or other reverse proxies, connections to Nginx originate from **the nearest proxy**. Using that address directly for logging, rate limiting, or access control can cause Nginx to lump thousands of clients into a single address.

The `ngx_http_realip_module` lets Nginx replace **the effective client address** using info from **trusted proxies**. Two critical variables then serve distinct roles:

- **`$remote_addr`:** the **current effective** client address, which may have been replaced by Real IP.
- **`$realip_remote_addr`:** the **original address of the peer connecting to Nginx**, saved when the Real IP module performs replacement.

This is a core topic of the **Headers and Original IP** section in the **NETWORK_PROXY_NGINX** module. Properly understanding both variables supports operating web servers and reverse proxies with virtual hosts, `location`, `upstream`, TLS/HTTPS, caching, WebSocket, gRPC, access control, `limit_req`, and logging. More importantly, it prevents turning a client-controlled HTTP header into fake identity proof.

After this lesson, you will be able to trace IPs across multiple proxies, configure `set_real_ip_from`/`real_ip_header`/`real_ip_recursive`, compare both variables in logs, test XFF spoofing scenarios, and choose IP-forwarding policies to the backend.

## 1. Distinguishing TCP Peer, Forwarded Header, and Effective IP

### 1.1. The IP connecting to Nginx is not necessarily the client IP

Consider the illustrative topology:

~~~mermaid
flowchart LR
    C["Client<br/>198.51.100.23"] --> E["Edge proxy<br/>10.0.0.10"]
    E --> L["Load balancer<br/>10.0.0.20"]
    L --> N["Nginx origin<br/>10.0.0.30"]
    N --> A["Backend"]
~~~

Addresses in the diagram are for example purposes. The Nginx origin accepts connections from **`10.0.0.20`**, not directly from `198.51.100.23`.

Without Real IP:

~~~text
Socket peer:         10.0.0.20
$remote_addr:        10.0.0.20
$realip_remote_addr: no address saved by Real IP from replacement
~~~

At the network layer, `10.0.0.20` is accurate information. Nginx cannot infer clients behind multiple proxy layers on its own without receiving valid supplemental metadata.

### 1.2. The X-Forwarded-For header describes the path

A forwarded header chain might be:

~~~http
X-Forwarded-For: 198.51.100.23, 10.0.0.10
~~~

With the topology above, the first element is the client; the next is the edge proxy. Address `10.0.0.20` is the peer adjacent to Nginx and **need not appear in XFF**, because the load balancer can pass along the header chain it received.

Important: `X-Forwarded-For` is just an **HTTP header**. Internet clients can also write:

~~~http
X-Forwarded-For: 192.0.2.99
~~~

For that reason, **`$http_x_forwarded_for` is untrusted input** until proxy provenance and header-construction rules are verified. It is not synonymous with “real IP”.

### 1.3. When Real IP is properly configured

If Nginx trusts the right proxy hops and picks the client from the XFF chain:

~~~text
Initial TCP peer:         10.0.0.20
Received XFF:             198.51.100.23, 10.0.0.10
$remote_addr after Real IP: 198.51.100.23
$realip_remote_addr:      10.0.0.20
~~~

The address used for Nginx logic switches to the **effective client IP**, while the initial peer address is preserved for auditing. Consequently, with Real IP active, using `$realip_remote_addr` to rate-limit per client is usually a mistake: it could always be the same load balancer IP.

## 2. Glossary of Related Variables

| Variable | Meaning | Points to note |
|---|---|---|
| `$remote_addr` | Current **effective** client address of the request | Initially the network peer; can be updated by Real IP |
| `$realip_remote_addr` | Original address **before Real IP replacement** | Usually the proxy adjacent to Nginx; if no replacement occurred, logs may show `-` |
| `$http_x_forwarded_for` | Content of the `X-Forwarded-For` request header | May contain multiple IPs, forged info, whitespace |
| `$http_x_real_ip` | Content of the `X-Real-IP` request header | Typically a single IP supplied by a proxy; not self-authenticating |
| `$proxy_protocol_addr` | Source address in the **PROXY protocol** preamble | Meaningful only on listeners accepting PROXY protocol |
| `$binary_remote_addr` | Binary representation of the effective client IP | Commonly used as a memory-efficient key for `limit_req_zone` |
| `$remote_port` | Effective source port | Real IP can update it when the source includes a valid port |
| `$realip_remote_port` | Original source port before replacement | Useful when diagnosing connection details |

**Do not conflate:**

- `$remote_addr` **is not always the TCP peer IP** after Real IP operates.
- `$realip_remote_addr` **is not always the Internet end user's IP**; in common topologies, it is the nearest proxy's IP.
- `$http_x_forwarded_for` **does not mean verified IP**.
- `$proxy_protocol_addr` **does not automatically alter `$remote_addr`** without proper Real IP configuration.

When Real IP does not perform replacement for a request, `$realip_remote_addr` having no distinct value does not mean the socket lacked a source address. In that case, `$remote_addr` remains the known effective address.

## 3. Three Important Real IP Directives

The `ngx_http_realip_module` provides these directives in appropriate HTTP contexts such as `http`, `server`, and `location`.

### 3.1. `set_real_ip_from` defines trusted peers

~~~nginx
set_real_ip_from 10.0.0.20;
set_real_ip_from 10.0.0.10;
~~~

These IPs are the managed proxies from the Section 1 model. `set_real_ip_from` specifies **the addresses or ranges of trusted sources authorized to supply IP replacement info**.

CIDRs can also be used when genuinely needed:

~~~nginx
set_real_ip_from 10.0.0.0/24;
set_real_ip_from 2001:db8:100::/64;
~~~

Keep the allowed scope as tight as possible. Do not use:

~~~nginx
# UNSAFE for listeners reachable from the Internet:
set_real_ip_from 0.0.0.0/0;
set_real_ip_from ::/0;
~~~

Trusting all addresses allows untrusted senders to manipulate the effective IP with forged headers. Furthermore, `set_real_ip_from` is not a firewall. Ensure the origin listener accepts connections only from authorized sources via firewalls, security groups, or network policies.

### 3.2. `real_ip_header` selects the address source

Most common:

~~~nginx
real_ip_header X-Forwarded-For;
~~~

A proxy can send a single header:

~~~nginx
real_ip_header X-Real-IP;
~~~

Or a load balancer can use PROXY protocol:

~~~nginx
real_ip_header proxy_protocol;
~~~

Choose one source with a process ensuring accuracy **at the trust boundary**. Do not design configurations assuming Nginx automatically compares and merges XFF, X-Real-IP, and PROXY protocol to pick the “most trustworthy” value.

RFC 7239 `Forwarded` is structured like `for=198.51.100.23;proto=https;host=app.example.test`. It does not share the same format as XFF; never assume the Real IP module will automatically decode the entire RFC 7239 structure to obtain the client IP. If infrastructure passes only `Forwarded`, a trusted, verified normalization mechanism is required.

### 3.3. `real_ip_recursive` selects an IP from an XFF chain

~~~nginx
real_ip_recursive on;
~~~

The default is `off`:

- **`off`:** when the direct peer is in the trusted list, uses **the last** matching address in the configured header chain.
- **`on`:** when the direct peer is trusted, walks the chain from the right and finds **the last address outside the trusted proxy set**.

Example:

~~~text
TCP peer to Nginx:     10.0.0.20
X-Forwarded-For:       198.51.100.23, 10.0.0.10
set_real_ip_from:      10.0.0.20 and 10.0.0.10
~~~

| Mode | `$remote_addr` | `$realip_remote_addr` |
|---|---|---|
| `real_ip_recursive off;` | `10.0.0.10` | `10.0.0.20` |
| `real_ip_recursive on;` | `198.51.100.23` | `10.0.0.20` |

If only `set_real_ip_from 10.0.0.20;` is present **without `10.0.0.10`**, Nginx in recursive mode stops at `10.0.0.10` because that address is not recognized as a trusted proxy.

Enabling `real_ip_recursive on` does not prevent spoofing on its own. Ultimate trust still depends on whether the proxy next to Nginx and preceding trusted proxies **created, sanitized, and forwarded headers properly**.

## 4. Complete Nginx Configuration Example with Logs and Rate Limiting

Example: clients traverse edge `10.0.0.10` and LB `10.0.0.20`; Nginx origin listens on port `8080`; backend API runs at `127.0.0.1:9000`.

~~~nginx
events {
    worker_connections 1024;
}

http {
    # Trusted proxy list, not every Internet host.
    set_real_ip_from 10.0.0.20;
    set_real_ip_from 10.0.0.10;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    # Post Real IP: remote_addr is the effective client IP.
    limit_req_zone $binary_remote_addr zone=per_client:10m rate=5r/s;
    limit_req_status 429;

    log_format realip_audit
        'effective="$remote_addr" peer="$realip_remote_addr" '
        'xff="$http_x_forwarded_for" '
        'host="$host" request="$request" status=$status '
        'upstream="$upstream_addr"';

    server {
        listen 8080;
        server_name api.example.test;

        access_log /var/log/nginx/realip-audit.log realip_audit;

        location = /health {
            default_type text/plain;
            return 200 "ok\n";
        }

        location /api/ {
            limit_req zone=per_client burst=10 nodelay;

            proxy_set_header Host              $host;
            proxy_set_header X-Real-IP         $remote_addr;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Forwarded-For   $remote_addr;

            proxy_pass http://127.0.0.1:9000;
        }
    }
}
~~~

This is a **complete standalone illustrative config**; if your installation already has `events` and `http`, place these directives in their corresponding contexts instead of nesting another `http` block. Log paths, accounts, and directories must have proper permissions; a live backend is needed to test the API endpoint.

**Why use `X-Forwarded-For $remote_addr` in this example:** the Nginx origin is treated as the final IP-verification point before the backend. The backend receives **one effective client IP** instead of an unverified XFF chain. This does not preserve full hop history; hop history can be stored in the origin's logs if needed for tracing. If the application requires hop history, design a separate verifiable rule rather than simply appending a variable.

### 4.1. Illustrative result

The origin connection receives:

~~~http
X-Forwarded-For: 198.51.100.23, 10.0.0.10
~~~

With peer `10.0.0.20` and `real_ip_recursive on`:

~~~text
$remote_addr          = 198.51.100.23
$realip_remote_addr   = 10.0.0.20
$http_x_forwarded_for = 198.51.100.23, 10.0.0.10
~~~

An access log line might look like:

~~~text
effective="198.51.100.23" peer="10.0.0.20" xff="198.51.100.23, 10.0.0.10" host="api.example.test" request="GET /api/items HTTP/1.1" status=200 upstream="127.0.0.1:9000"
~~~

While the backend receives:

~~~http
X-Real-IP: 198.51.100.23
X-Forwarded-For: 198.51.100.23
~~~

Thus, **application-facing** information and **network-audit** information serve different purposes. Keep both in your logging/trust design instead of swapping one variable for the other on impulse.

## 5. Impact of Real IP on Nginx Features

| Feature | Before Real IP restoration | After proper Real IP restoration |
|---|---|---|
| `access_log` using `$remote_addr` | Sees LB/edge IP | Sees effective client IP |
| Logging `$realip_remote_addr` | May be empty if no replacement occurred | Sees initial peer IP, usually the LB |
| `limit_req_zone $binary_remote_addr` | Multiple clients grouped into one LB IP key | Can distinguish clients by Internet IP |
| `allow`/`deny` | Evaluates against proxy IP | Evaluates against effective client IP |
| `geo` and IP-based policies | May misidentify proxy's IP region | Uses restored IP; still limited by VPN/NAT |
| `proxy_set_header X-Real-IP $remote_addr` | Sends proxy IP to backend | Sends chosen client IP |
| `$proxy_add_x_forwarded_for` | Appends current effective IP | **May append the restored client IP**, not the original peer |

An IP address is not an authenticated user identity. Many people can share one IP via NAT or a proxy; one person can switch IPs. For user accounts, API-key quotas, or admin permissions, use proper authentication/authorization beyond IP.

### 5.1. Rate limits lumped under one proxy

An Nginx without Real IP using:

~~~nginx
limit_req_zone $binary_remote_addr zone=rate:10m rate=10r/s;
~~~

If all requests come from `10.0.0.20`, all users behind the LB share **the same key**. They can simultaneously receive 429s. The fix is not raising the rate endlessly; first determine the true client IP source and check forwarded-header trustworthiness.

Once IP is properly restored, `$binary_remote_addr` reflects the effective client IP. Multiple users may still share NAT, so quotas must be sized to fit the product.

### 5.2. IP-based access control

Example administrative endpoint:

~~~nginx
location /admin/ {
    allow 198.51.100.0/24;
    deny all;

    proxy_pass http://127.0.0.1:9000;
}
~~~

If Nginx uses Real IP properly, `allow`/`deny` evaluates against the effective client address. If headers from the Internet are trusted, senders can spoof an allowlisted IP and bypass the filter.

IP allowlisting is only **one defense layer**, not a complete authentication mechanism; combine it with authentication, authorization, and network-path restrictions for administration.

## 6. Pitfall of $proxy_add_x_forwarded_for After Real IP

Common reverse proxy setting:

~~~nginx
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
~~~

`$proxy_add_x_forwarded_for` builds a value from **the received XFF** plus `$remote_addr` at the end, comma-separated. However, once Nginx has run Real IP, `$remote_addr` **may no longer be the original TCP peer**.

Example:

~~~text
Initial TCP peer:         10.0.0.20
XFF before Nginx:         198.51.100.23, 10.0.0.10
$remote_addr after Real IP: 198.51.100.23
~~~

Appending with `$proxy_add_x_forwarded_for` produces:

~~~http
X-Forwarded-For: 198.51.100.23, 10.0.0.10, 198.51.100.23
~~~

The trailing IP just appended is the **restored client IP**, not the load balancer IP `10.0.0.20`. Any backend assuming the last element is always the hop adjacent to the origin will misread this chain.

Therefore, define **each hop's header policy**:

- **Edge directly facing the Internet:** normally strip client-injected XFF and build the header from the real connection IP, e.g. `proxy_set_header X-Forwarded-For $remote_addr;` when the edge does not use Real IP.
- **Managed intermediate proxy:** if `$remote_addr` is unchanged and requests come only from trusted edges, it can append to record the peer it sees.
- **Origin that already restored IP:** forward the verified effective IP to the backend or use a dedicated verifiable proxy-chain format; never assume appending reconstructs physical hops automatically.

You cannot deploy the exact same `proxy_set_header` snippet at every tier without considering which IP `$remote_addr` currently holds at each tier.

## 7. Trust Boundary: Why Not Trust Headers from the Internet?

### 7.1. Testing direct header spoofing

A client at `203.0.113.55` sends:

~~~http
GET /admin/ HTTP/1.1
Host: api.example.test
X-Forwarded-For: 198.51.100.23
~~~

If `203.0.113.55` is **not** declared in `set_real_ip_from`:

~~~text
TCP peer:              203.0.113.55
Client-sent XFF:       198.51.100.23
$remote_addr:          203.0.113.55
$realip_remote_addr:   no new replacement value
~~~

This is the desired safe behavior. Configuring `set_real_ip_from 0.0.0.0/0;` on a public listener allows Real IP to pick the client-spoofed address, impacting access logs, allowlists, rate limits, and backend decisions relying on `X-Real-IP`.

### 7.2. Trusted proxies can still pass untrusted headers

Suppose a client sends forged XFF `192.0.2.99`, while the edge sees real TCP IP `198.51.100.23` and **appends**:

~~~http
X-Forwarded-For: 192.0.2.99, 198.51.100.23
~~~

An Nginx origin with recursive enabled and trusting only downstream proxies will choose **`198.51.100.23`**, the rightmost untrusted address. Yet if the backend application reads **the leftmost address** from raw XFF, it may trust `192.0.2.99`.

The better design is having the edge **overwrite** uncontrolled identity headers, and having downstream layers use the address resolved at the trust boundary. Passing through a trusted proxy does not automatically make every header byte trustworthy.

### 7.3. Origin bypass paths must also be protected

Even when a CDN or LB ensures Real IP info integrity, if the origin still exposes a public address, callers may attempt to reach the origin directly. When the connecting IP is untrusted, Real IP does not replace it—which is good, yet the endpoint can still be reached over the network without other controls.

Combine firewalls, network policies, inter-layer authentication where appropriate, and application authentication. `set_real_ip_from` is a policy for **trusting declared IP sources**, not a policy **permitting only those sources to connect**.

## 8. PROXY Protocol and $proxy_protocol_addr

Some load balancers send source IP info via the **PROXY protocol** at the start of the connection, before HTTP/TLS data. This is not the `X-Forwarded-For` header.

Example inside `http`:

~~~nginx
set_real_ip_from 10.0.0.20;
real_ip_header proxy_protocol;

server {
    listen 8080 proxy_protocol;
    server_name api.example.test;

    location / {
        proxy_set_header X-Real-IP $remote_addr;
        proxy_pass http://127.0.0.1:9000;
    }
}
~~~

Four points to understand:

1. `listen ... proxy_protocol` makes the listener **expect the PROXY protocol preamble**. If the load balancer sends plain HTTP, or a client runs curl directly against that listener, connections fail due to format mismatch.
2. `$proxy_protocol_addr` holds the address declared in the PROXY protocol.
3. When `real_ip_header proxy_protocol` is properly configured and the peer matches `set_real_ip_from`, Nginx sets `$remote_addr` to the PROXY protocol address and stores the original TCP peer in `$realip_remote_addr`.
4. PROXY protocol does not encrypt or authenticate senders by itself. Allow only trusted load balancers to reach the listener; never open it broadly and trust PROXY strings from arbitrary clients.

| Scenario | `$remote_addr` | `$realip_remote_addr` | `$proxy_protocol_addr` |
|---|---|---|---|
| Standard HTTP, no Real IP | TCP peer | May be empty | Empty |
| XFF + successful Real IP | IP from trusted chain | Original TCP peer | Empty if no PROXY |
| PROXY protocol + successful Real IP | PROXY protocol address | Original TCP peer | Address in PROXY |
| PROXY protocol parsed but Real IP not applied | TCP peer | May be empty | Address in PROXY |

Do not assume PROXY protocol, XFF, and `Forwarded` carry the same IP in every topology. Each source has its own data-creation path and trusted list.

## 9. Logging Sufficiently to Audit Client IP

Define `log_format` in `http`:

~~~nginx
log_format ip_trace
    'client="$remote_addr" peer="$realip_remote_addr" '
    'xff="$http_x_forwarded_for" x_real_ip="$http_x_real_ip" '
    'proxy_protocol="$proxy_protocol_addr" '
    'host=$host request="$request" status=$status '
    'upstream="$upstream_addr" upstream_status="$upstream_status" '
    'request_time=$request_time';
~~~

Attach `access_log` in the virtual host to observe:

~~~nginx
access_log /var/log/nginx/ip-trace.log ip_trace;
~~~

Reading the log:

- **`client`:** effective IP after Real IP, which should be the address Nginx policies use.
- **`peer`:** connection IP prior to replacement, usually the direct proxy.
- **`xff`:** header chain arriving at origin for auditing, not verified identity.
- **`proxy_protocol`:** PROXY protocol field if present.
- **`upstream` and `upstream_status`:** distinguish requests rejected by Nginx from requests forwarded to the backend.

For example, seeing:

~~~text
client="198.51.100.23" peer="10.0.0.20" xff="198.51.100.23, 10.0.0.10" status=200 upstream="127.0.0.1:9000"
~~~

signals that IP restoration worked. If you repeatedly see:

~~~text
client="10.0.0.20" peer="-" xff="198.51.100.23, 10.0.0.10" status=429 upstream="-"
~~~

check why Real IP did not restore or read the wrong source, and whether `limit_req` is throttling all clients together under the LB IP. Seeing a public IP inside XFF is not enough to conclude the trust chain is working.

### 9.1. Troubleshooting classification table

| Symptom | Cause to check | Action |
|---|---|---|
| `$remote_addr` is always the load balancer IP | Real IP disabled, peer untrusted, header missing, or wrong header name | Inspect `nginx -T`, check upstream proxy and `set_real_ip_from` |
| `$remote_addr` is an intermediate proxy IP | Recursive off or missing trusted range for preceding hop | Check XFF right-to-left |
| Effective IP controlled by client | Overly broad trusted range, public origin has bypass path | Narrow trust, restrict connectivity |
| `$realip_remote_addr` is LB IP | Real IP restored client IP | Usually the intended behavior |
| `$realip_remote_addr` is `-` | No IP replacement recorded | Check whether Real IP is needed and source is valid |
| Many clients hit 429 simultaneously | Limit keyed on LB IP | Restore IP properly or choose a better quota key |
| Backend receives XFF with duplicate IP | Appended after `$remote_addr` was already replaced | Adjust forwarding convention at origin |
| IPv4 works, IPv6 fails | Missing IPv6 trusted ranges or formatting mismatch | Check CIDRs, IPv6 proxy, and logs |
| PROXY listener fails immediately on connect | Upstream sends plain HTTP without PROXY preamble | Align LB and listener configs |
| Backend returns 502 while IP is accurate | Upstream issue unrelated to Real IP | Read error logs, `$upstream_addr`, and timeouts |

## 10. Repeatable Testing Procedure

### 10.1. Inspect running modules and configuration

~~~bash
nginx -V
sudo nginx -t
sudo nginx -T
~~~

`nginx -V` shows build options and modules; `ngx_http_realip_module` may be absent in some builds. `nginx -t` validates syntax and initialization resources; `nginx -T` dumps the merged config, helpful when directives span multiple included files. Config output can contain sensitive data; share only after review.

If the environment uses systemd and syntax checks pass, run `sudo systemctl reload nginx`. In containers or custom instances, use the reload mechanism for that process.

### 10.2. Test spoofing via an untrusted connection

For example, from localhost when `127.0.0.1` is **not** in `set_real_ip_from`:

~~~bash
curl -i \
  -H 'Host: api.example.test' \
  -H 'X-Forwarded-For: 198.51.100.23' \
  http://127.0.0.1:8080/health
~~~

Expected: `$remote_addr` remains the loopback peer, not the forged address in XFF. Inspect logs, since a `200 ok` response alone does not prove the IP wasn't replaced.

If you intentionally allow loopback as a proxy in a lab, results will differ; never carry test trust settings into production defaults.

### 10.3. Test from a trusted proxy

Send requests through **an actual proxy** in the topology rather than merely adding XFF from an untrusted source. With peer `10.0.0.20` and XFF `198.51.100.23, 10.0.0.10`:

| Test | Trusted config | Recursive | Expected `$remote_addr` | Expected `$realip_remote_addr` |
|---|---|---|---|---|
| Via two proxies | Trust both `10.0.0.20` and `10.0.0.10` | off | `10.0.0.10` | `10.0.0.20` |
| Via two proxies | Trust both | on | `198.51.100.23` | `10.0.0.20` |
| Via two proxies | Trust only `10.0.0.20` | on | `10.0.0.10` | `10.0.0.20` |
| Untrusted direct connection | Do not trust peer | on/off | Actual peer IP | Usually empty/`-` |

Also test a second client, IPv6 cases, and requests with forged XFF headers. When applying `limit_req`, compare 429 behavior and IP keys between two clients. When multiple clients share one public NAT, sharing a key may be **expected per-IP behavior** even if the app desires per-account quotas.

### 10.4. Temporary debug endpoint in a lab

An endpoint strictly for testing:

~~~nginx
location = /debug/identity {
    default_type text/plain;
    return 200 "client=$remote_addr\npeer=$realip_remote_addr\nxff=$http_x_forwarded_for\n";
}
~~~

This endpoint can expose proxy topology and forwarded headers. **Do not expose publicly in production**; restrict access, use internal logs when needed, and remove after testing. Client manipulation of XFF also makes debug output untrustworthy as identity proof.

## 11. Deployment Scenarios Requiring Attention

### 11.1. Nginx facing the Internet directly

If Nginx is the edge directly receiving clients, `$remote_addr` is already the real peer. There is no reason to enable `real_ip_header X-Forwarded-For` and trust the Internet by default. Doing so makes the effective IP less trustworthy.

When a single Nginx serves both an Internet listener and an internal listener behind an LB, separate policies per flow/address and scope trust to the right context.

### 11.2. CDN with proprietary client IP headers

A CDN may provide a dedicated header such as `CF-Connecting-IP`. To use such a header, ensure:

- The origin accepts connections only from managed CDN IP ranges or trusted sources with proper protection.
- CDN IP lists are updated whenever the provider changes them.
- No bypass path allows clients to send a header with the same name directly.
- The header is overwritten/verified by the CDN rather than preserving client-submitted values.

A trustworthy-sounding header name **is not an authentication mechanism**.

### 11.3. IPv6, NAT, and multi-protocol proxies

IPv6 requires its own trusted CIDR list and valid address formatting. NAT can group many users behind a single public IP even when Real IP is configured accurately. WebSocket and gRPC remain affected by effective IP when Nginx enforces access policies, rate limits, and logging; their use of Upgrade or HTTP/2 does not bypass trusted-proxy rules.

### 11.4. Privacy and log protection

IPs, XFF chains, and URLs can be sensitive data. Avoid storing all headers indefinitely by default; enforce retention periods, access controls, avoid logging query strings containing tokens, and redact logs before sharing when needed. `$realip_remote_addr` aids topology auditing, but is no reason to leak internal network layout to clients.

## 12. Operational Checklist and Exercises

Before production rollout, ensure you have **a diagram of all hops**, a minimal trusted-peer list, edge XFF/PROXY protocol generation rules, `real_ip_recursive` policy, spoofing tests, logs comparing both address variables, and confirmation that security/limit endpoints operate on **verified effective IPs**.

Exercises:

1. Client `198.51.100.23` traverses LB `10.0.0.20`; Real IP is disabled. What is `$remote_addr` and why?
2. With peer `10.0.0.20` and XFF `198.51.100.23, 10.0.0.10`, determine `$remote_addr`/`$realip_remote_addr` for recursive `off` and `on` when both proxies are trusted.
3. Why does trusting only `10.0.0.20` without `10.0.0.10` cause recursive `on` to still yield `10.0.0.10`?
4. When is `$realip_remote_addr` more useful than `$remote_addr` for troubleshooting, and when should it not be used as a per-client rate-limit key?
5. An Internet client sends `X-Forwarded-For: 192.0.2.99`. Compare behavior when Nginx does not trust the peer versus misconfiguring `set_real_ip_from 0.0.0.0/0;`.
6. Explain why `$proxy_add_x_forwarded_for` can append the client IP a second time after Real IP modifies `$remote_addr`. Propose a clear way to pass IP to the backend.
7. For `limit_req_zone $binary_remote_addr`, design a test with two clients of different IPs behind the same LB. How do you confirm limits no longer collapse onto the proxy IP?
8. Compare `$http_x_forwarded_for` and `$remote_addr` in terms of data source, verification, and use in access control.
9. A listener enables `proxy_protocol`, yet the LB sends plain HTTP. Why do connections fail, and what must be aligned?
10. When Nginx receives PROXY protocol from an LB with `real_ip_header proxy_protocol;`, how do `$proxy_protocol_addr`, `$remote_addr`, and `$realip_remote_addr` differ?
11. An application reads the leftmost IP in XFF even though the origin restored the IP properly. Describe a client XFF-spoofing scenario at the edge and the allowlist risk.
12. Write a `log_format` including effective IP, original peer, XFF, `$status`, and `$upstream_status`. Use it to distinguish a rate-limit 429 from a backend 502.
13. The system adds another proxy in front of the origin. What updates are needed for trusted CIDRs, header source, appending, and testing?
14. A CDN sends a proprietary client IP header. State the conditions that must hold before using that header to replace `$remote_addr`.
15. Two users behind one shared-NAT public IP still hit shared rate limits after Real IP works accurately. Is this necessarily a Real IP bug? Propose another quota key for authenticated applications.

When documenting lab results, always record **TCP peer IP**, **XFF/address source**, **trusted peers list**, **recursive mode**, **`$remote_addr`**, and **`$realip_remote_addr`** for the same request. Only by correlating all of these facts can you conclude Nginx identifies client IPs accurately without granting identity-spoofing power to untrusted sources.
