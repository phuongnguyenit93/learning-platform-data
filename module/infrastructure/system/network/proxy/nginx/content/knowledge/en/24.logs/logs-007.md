# Logging Client IP, Trusted Proxy IP, and Protocol Used

## 1. Why Should Client IP, Proxy IP, and Protocol Be Logged Separately?

When Nginx receives a request directly from a client, the connection's peer address is usually also the client address. However, in architectures with a load balancer, CDN, ingress, or upstream reverse proxy in front, the TCP peer Nginx sees is the intermediate proxy. The proxy may forward the client IP via an HTTP header such as `X-Forwarded-For` or via the PROXY protocol.

If a log records only one IP field without distinguishing its meaning, operators can:
- Mistake the load balancer IP for the end client IP.
- Blindly trust a client-supplied header and record a spoofed address.
- Lose track of whether the original request used HTTP or HTTPS when TLS terminates at the edge proxy.
- Confuse HTTP version (HTTP/1.1, HTTP/2) with TLS version (TLS 1.2, TLS 1.3).
- Mistake PROXY protocol for an application protocol used by the client.

A useful access log should record at least: **effective client address**, **direct connecting peer address**, **scheme at the current hop**, **HTTP version**, and **TLS version if the connection at that hop uses TLS**. For TCP/UDP proxying in Nginx Stream, also log the transport protocol identified by the stream module.

```mermaid
flowchart LR
    C["Client<br/>198.51.100.25"]
    P["Trusted proxy / LB<br/>10.0.0.10"]
    N["Nginx"]
    U["Upstream"]
    C -->|"HTTPS, HTTP/2"| P
    P -->|"HTTP/1.1 + X-Forwarded-For"| N
    N --> U
    N -.-> L["Access log<br/>client_ip + proxy_peer_ip<br/>scheme + HTTP + TLS"]
```

This lesson belongs to the **Logs** chapter of the **NETWORK_PROXY_NGINX** module. The module practices Nginx as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS, extending to caching, WebSockets, gRPC, access control, rate limiting, logging, and troubleshooting errors in front of backends.

**Learning objectives:**

- Distinguish the effective client address from the directly connecting proxy peer address.
- Use the Real IP module with `X-Forwarded-For` or PROXY protocol from trusted sources.
- Log scheme, HTTP version, and TLS version separately.
- Understand differences between protocol information at the edge proxy and downstream Nginx hops.
- Build structured access logs to investigate HTTP requests and TCP/UDP sessions.
- Test logging with direct connections, trusted proxies, and requests with spoofed headers.

## 2. Important Nginx Variables for Addresses and Protocols

Nginx provides distinct variables for connection addresses, HTTP requests, and TLS sessions. Do not merge them into one generic field named `protocol` or `client IP`.

| Variable | Meaning | Usage |
| --- | --- | --- |
| `$remote_addr` | Client address currently used by Nginx | Log direct client IP or IP replaced by Real IP |
| `$remote_port` | Source port of the effective client | Aids correlating sockets and logs |
| `$realip_remote_addr` | Original peer address before Real IP replaced `$remote_addr` | Log IP of the proxy/LB connecting to Nginx |
| `$proxy_protocol_addr` | Client address sent inside PROXY protocol | Log IP passed by proxy at connection layer |
| `$proxy_protocol_port` | Source port passed inside PROXY protocol | Correlate TCP sessions |
| `$scheme` | Request scheme at current Nginx: `http` or `https` | Know whether this hop received HTTP or HTTPS |
| `$server_protocol` | HTTP protocol version of the request, e.g. `HTTP/1.1` or `HTTP/2.0` | Distinguish HTTP/1.x and HTTP/2 |
| `$ssl_protocol` | TLS version negotiated on the TLS connection to current Nginx | Log TLSv1.2, TLSv1.3 when SSL module is active |
| `$ssl_cipher` | Cipher suite of the TLS session at this hop | Investigate compatibility and TLS settings |
| `$http_x_forwarded_proto` | Value of `X-Forwarded-Proto` header carried by the request to Nginx | Log external scheme declared by proxy; trust only from verified sources |
| `$protocol` | In Stream context, transport protocol `TCP` or `UDP` | Log stream session type |
| `$server_addr` | Local address the request connected to | Correlate listeners/interfaces |

`$remote_addr`, `$server_protocol`, and `$scheme` belong to the HTTP context; `$protocol` is a Stream module variable. Do not use `$protocol` to replace `$server_protocol` in HTTP access logs.

### Three Different Questions

- **Who is the client IP?** Use `$remote_addr` after Real IP enforces a proper trust boundary.
- **Who opened the TCP connection directly to Nginx?** Use `$realip_remote_addr` when the Real IP module is present.
- **Which protocol did the request use?** For HTTP, log `$scheme`, `$server_protocol`, and `$ssl_protocol`; for Stream, log `$protocol`.

## 3. Direct Connection: remote_addr Is the Peer Address

If clients connect directly to Nginx with no intermediate proxy and no Real IP rewrite configured, `$remote_addr` is normally the connecting client's IP. Example:

```nginx
http {
    log_format direct_access
        '$remote_addr:$remote_port '
        'scheme=$scheme http=$server_protocol '
        'tls=$ssl_protocol "$request_method $uri" status=$status';

    server {
        listen 8080;
        server_name app.example.test;

        access_log /var/log/nginx/direct-access.log direct_access;

        location / {
            proxy_pass http://app_backend;
        }
    }
}
```

The log shows:
- Client IP/port.
- Whether the request arrived at Nginx over HTTP or HTTPS.
- HTTP version of the request.
- TLS version if this listener actually terminates TLS.

If the server only listens for plain HTTP, the TLS field will be empty. In production log formats, normalize empty values to a hyphen to clearly distinguish them from missing data.

`$remote_addr` is only the trustworthy peer address on direct connections or when trusted proxies are properly configured. If Nginx sits behind an LB, its initial value is usually the LB's IP.

## 4. Obtaining Client IP via X-Forwarded-For from a Trusted Proxy

`X-Forwarded-For` (XFF) usually contains a chain of the client address and proxies that forwarded the request. Nginx does not trust this header automatically. You must declare which proxies are permitted to supply the client address via the Real IP module.

Example trusting only two load balancers:

```nginx
http {
    set_real_ip_from 10.0.0.10;
    set_real_ip_from 10.0.0.11;

    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    server {
        listen 8080;
        server_name app.example.test;

        location / {
            proxy_pass http://app_backend;
        }
    }
}
```

Meaning:

- `set_real_ip_from` declares IPs/CIDRs of proxies allowed to supply the client address.
- `real_ip_header X-Forwarded-For` selects the header containing the address chain.
- `real_ip_recursive on` instructs Nginx to walk past trusted addresses and select the last untrusted address.
- `$remote_addr` after processing holds the effective client address.
- `$realip_remote_addr` preserves the original peer address, typically the LB connecting directly to Nginx.

If `real_ip_recursive` is off, Nginx uses the last address in the header when the connecting peer belongs to a trusted group. When recursive is on, Nginx skips trusted hops and finds the rightmost untrusted address in the chain. Choose the mode based on how your LB writes XFF and the actual number of proxy hops.

### Trust Boundaries Must Be Enforced at the Network Layer

Only declare LB addresses controlled by your organization. Never configure:

```nginx
# Unsafe: every peer is allowed to supply the client address.
set_real_ip_from 0.0.0.0/0;
set_real_ip_from ::/0;
```

If Internet clients can connect directly to Nginx and their peers fall within an overly broad trusted CIDR, clients can set XFF to spoof addresses. Use firewalls/security groups so only real proxies can connect to internal listeners, and ensure edge proxies overwrite or sanitize client-sent XFF headers.

Do not use `$http_x_forwarded_for` as the primary client IP in logs. It is a raw header value; it can contain multiple hops, client-injected values, or untrusted data. Log `$remote_addr` after Real IP processing and log the original peer separately.

## 5. Logging Both Client IP and Proxy Peer IP

When the Real IP module replaces the address, these two fields answer two different questions:

```nginx
log_format proxy_identity
    '$remote_addr client_ip '
    '$realip_remote_addr proxy_peer_ip '
    '"$request_method $uri" status=$status';
```

Illustrative output:

```text
198.51.100.25 client_ip 10.0.0.10 proxy_peer_ip "GET /products" status=200
```

Where:
- `198.51.100.25` is the client IP forwarded by the proxy and determined by the Real IP module.
- `10.0.0.10` is the peer IP that directly opened the connection to Nginx.

If Nginx receives the request directly, the two values may be identical. If the Real IP module is absent, `$realip_remote_addr` is unavailable in that build; log only `$remote_addr` or enable the module properly before referencing the variable.

The Real IP module is not built by default in every binary. Check build options:

```bash
nginx -V 2>&1
```

Look for `--with-http_realip_module`. If missing, install an appropriate package or build Nginx with this module before using HTTP Real IP directives/variables. Do not assume adding directives to config automatically installs the module.

## 6. Logging Addresses When Using PROXY Protocol

Some load balancers pass address metadata at the connection layer via the PROXY protocol. This is not an HTTP header; it is sent on the socket before application data. The Nginx listener must declare `proxy_protocol` to read that metadata.

Example:

```nginx
http {
    server {
        listen 10.0.0.20:8080 proxy_protocol;

        set_real_ip_from 10.0.0.10;
        real_ip_header proxy_protocol;

        access_log /var/log/nginx/proxy-protocol.log proxy_identity;

        location / {
            proxy_pass http://app_backend;
        }
    }
}
```

In this configuration:

- The load balancer has IP `10.0.0.10` and is allowed to connect to the listener.
- PROXY protocol delivers the original client address.
- `real_ip_header proxy_protocol` tells the Real IP module to use that metadata to update `$remote_addr`.
- `$realip_remote_addr` keeps the actual connecting peer, i.e., the load balancer address.
- `$proxy_protocol_addr` and `$proxy_protocol_port` can directly log the client address/port provided by the PROXY header.

If you want to log the address/port from the PROXY header as well, declare the following log format in the `http` context **before the server block** above, then change `access_log` to `access_log /var/log/nginx/proxy-protocol.log proxy_protocol_audit;`:

```nginx
log_format proxy_protocol_audit
    '$remote_addr client_ip '
    '$realip_remote_addr proxy_peer_ip '
    '$proxy_protocol_addr proxy_protocol_client '
    '$proxy_protocol_port proxy_protocol_client_port';
```

**Important:** only enable a PROXY protocol listener for LB sources configured to send the right format, and restrict it with firewalls/security groups. Regular HTTP/TCP clients do not send a PROXY header; direct connections to this listener will fail or be misinterpreted. Never expose this listener publicly to the Internet.

## 7. Distinguishing Scheme, HTTP Version, and TLS Version

These three variables describe three different layers:

| Field | Example | Answers the question |
| --- | --- | --- |
| `$scheme` | `https` | Did the request reach Nginx via HTTP or HTTPS? |
| `$server_protocol` | `HTTP/2.0` | Which HTTP version did the request use? |
| `$ssl_protocol` | `TLSv1.3` | Which version did the TLS session to Nginx negotiate? |

For example, an HTTP/2 request over TLS may be logged as:

```text
scheme=https http=HTTP/2.0 tls=TLSv1.3
```

HTTP/2 is not a TLS version; HTTP/2 can run over TLS. Similarly, HTTP/1.1 can run with or without TLS.

### When TLS Terminates at the Load Balancer

Suppose a client connects over HTTPS to an LB, and the LB forwards the request over HTTP to an Nginx backend:

- At the LB/edge: `$scheme` is `https`; `$ssl_protocol` records the TLS version between client and LB.
- At the Nginx backend: `$scheme` may be `http`; `$ssl_protocol` is empty because the LB → Nginx hop does not use TLS.
- The backend may receive `X-Forwarded-Proto: https` set by the LB; this field describes the external scheme if the header comes from a trusted proxy.
- `$server_protocol` at the backend is the HTTP version the LB used when calling the backend, not necessarily the version the client used to the edge.

At the edge proxy, scheme forwarding configuration can look like:

```nginx
location / {
    proxy_set_header X-Forwarded-For $remote_addr;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_pass http://app_backend;
}
```

The edge proxy must overwrite client-sent headers with values it determines itself. The backend should trust `X-Forwarded-Proto` only if the connection comes from a proxy inside the trust boundary. Do not use that header to conclude TLS was negotiated directly with the backend.

If multiple proxy hops exist, standardize scheme propagation and log at the edge to retain original TLS/HTTP details. Do not expect the backend to reconstruct the TLS version of a connection terminated at the LB.

## 8. Creating a JSON Access Log Recording IP and Protocol

For structured logs, use `log_format` in the `http` context. The `escape=json` attribute escapes special characters inside variables so logs do not break JSON structure.

Example:

```nginx
http {
    map $realip_remote_addr $log_proxy_peer {
        default $realip_remote_addr;
        ""      $remote_addr;
    }

    map $ssl_protocol $log_tls_protocol {
        default $ssl_protocol;
        ""      "-";
    }

    map $http_x_forwarded_proto $log_forwarded_proto {
        default $http_x_forwarded_proto;
        ""      "-";
    }

    log_format client_protocol_json escape=json
        '{'
          '"time":"$time_iso8601",'
          '"client_ip":"$remote_addr",'
          '"proxy_peer_ip":"$log_proxy_peer",'
          '"scheme_to_nginx":"$scheme",'
          '"http_version":"$server_protocol",'
          '"tls_version":"$log_tls_protocol",'
          '"forwarded_proto_header":"$log_forwarded_proto",'
          '"method":"$request_method",'
          '"uri":"$uri",'
          '"status":$status,'
          '"request_time":"$request_time",'
          '"upstream_addr":"$upstream_addr",'
          '"upstream_status":"$upstream_status",'
          '"upstream_response_time":"$upstream_response_time"'
        '}';

    server {
        listen 8080;
        server_name app.example.test;

        access_log /var/log/nginx/access-client-protocol.json client_protocol_json;

        location / {
            proxy_pass http://app_backend;
        }
    }
}
```

Fields:

- `client_ip`: effective IP after Real IP.
- `proxy_peer_ip`: original peer; if there is no separate value, `map` falls back to `$remote_addr`.
- `scheme_to_nginx`: scheme of the current hop.
- `http_version`: HTTP version of the request at the current hop.
- `tls_version`: TLS version of the connection to Nginx; logs `-` when TLS is not used.
- `forwarded_proto_header`: scheme header forwarded by proxy; trusted only if the proxy validated and sanitized headers.
- `uri`: normalized URI without query string, reducing risk of logging tokens/secrets in queries.
- `upstream_*`: backend address, status, and response timings.

`$ssl_protocol` requires the appropriate SSL module; `$realip_remote_addr` requires the Real IP module. If a binary lacks a module, remove the corresponding fields/`map` blocks or install an appropriate binary. `escape=json` is supported since Nginx 1.11.8; check your version if running an older release.

Do not use `$request` or `$request_uri` in security logs if query strings may contain access tokens, reset tokens, emails, or sensitive data. If queries must be investigated, create a separate log with stricter access control and retention.

## 9. Access Log, Error Log, and Inheritance Scope

`log_format` is declared in the `http` context. `access_log` can be placed in `http`, `server`, or `location`. A simple configuration:

```nginx
http {
    log_format compact
        '$remote_addr peer=$realip_remote_addr '
        'scheme=$scheme http=$server_protocol tls=$ssl_protocol '
        '"$request_method $uri" status=$status';

    access_log /var/log/nginx/access.log compact;
    error_log  /var/log/nginx/error.log warn;

    server {
        server_name app.example.test;

        location /admin/ {
            access_log /var/log/nginx/admin-access.log compact;
            proxy_pass http://admin_backend;
        }
    }
}
```

If the current context declares `access_log`, parent `access_log` directives are not inherited in that context. Thus `/admin/` in the example logs to a separate admin file; if you want that request in the general log too, declare both `access_log` directives in the location.

`error_log` serves error diagnostics at levels such as `error`, `warn`, `notice`, `info`, and `debug`. The error log does not use `log_format` to customize individual fields like the access log. Enable `debug` only when the binary supports it and with a plan to protect disk space and sensitive log data.

Maintain clearly named log formats and share them across servers/locations with the same purpose so different virtual hosts do not log addresses/protocols inconsistently.

## 10. Logging TCP/UDP in the Stream Context

HTTP access logs record requests at the application layer. When Nginx proxies TCP or UDP with the Stream module, the appropriate protocol variable is `$protocol`:

- `TCP` for TCP listeners.
- `UDP` for UDP listeners.

Example stream log:

```nginx
stream {
    log_format stream_audit
        '$remote_addr client_ip '
        'protocol=$protocol status=$status '
        'sent=$bytes_sent received=$bytes_received '
        'session_time=$session_time';

    access_log /var/log/nginx/stream-access.log stream_audit;

    server {
        listen 9000;
        proxy_pass 10.0.1.20:9000;
    }

    server {
        listen 9001 udp reuseport;
        proxy_pass 10.0.1.21:9001;
    }
}
```

Here `$protocol` records `TCP` or `UDP`, not `HTTP/1.1` or `TLSv1.3`. `reuseport` helps datagrams from the same client address/port be handled within the same session across multiple workers. `$session_time` measures the stream session duration; for UDP, logs are written per Nginx-managed session lifecycle rather than one line per individual datagram.

In basic Stream logs, `$remote_addr` is the client/peer address Stream received. Only add `$realip_remote_addr` when the Stream Real IP module is built and PROXY protocol is configured to separate client IP from proxy peer.

### Stream Receiving Client IP via PROXY Protocol

If an LB sends PROXY protocol to a Stream listener:

```nginx
stream {
    log_format stream_proxy_audit
        '$remote_addr client_ip '
        '$realip_remote_addr proxy_peer_ip '
        'protocol=$protocol proxy_addr=$proxy_protocol_addr '
        'sent=$bytes_sent received=$bytes_received';

    server {
        listen 10.0.0.20:9000 proxy_protocol;

        set_real_ip_from 10.0.0.10;
        access_log /var/log/nginx/stream-proxy.log stream_proxy_audit;
        proxy_pass 10.0.1.20:9000;
    }
}
```

This requires the Stream module and Stream Real IP module. In Stream, `listen ... proxy_protocol` enables reading the metadata and `set_real_ip_from` defines trusted peers; Stream Real IP does not use the `real_ip_header` directive like the HTTP module. On many builds, these modules are not enabled by default; check `nginx -V`, looking for flags like `--with-stream` and `--with-stream_realip_module`. Trust only specific LB addresses and firewall the listener; PROXY protocol is not safe to accept from arbitrary clients.

## 11. Lab: Logging Client IP, Proxy Peer, and Protocol Across Two Hops

This lab simulates an Nginx front proxy forwarding requests to a backend Nginx. The front proxy overwrites XFF and `X-Forwarded-Proto`; the backend trusts the loopback peer as its proxy. Binding the backend to loopback blocks external network access, but **does not** prevent other processes on the same host from connecting directly and spoofing XFF. Therefore, only trust loopback in an isolated lab; production should use dedicated private proxy addresses, firewalls/security groups, or Unix sockets with controlled permissions.

### Step 1 — Prepare Two Server Blocks

Add the following configuration inside an existing `http` context. Do not create a second `http` block if the configuration file already has one:

```nginx
http {
    map $realip_remote_addr $log_proxy_peer {
        default $realip_remote_addr;
        ""      $remote_addr;
    }

    map $ssl_protocol $log_tls_protocol {
        default $ssl_protocol;
        ""      "-";
    }

    log_format client_audit
        '$remote_addr client_ip '
        '$log_proxy_peer proxy_peer_ip '
        'scheme=$scheme http=$server_protocol tls=$log_tls_protocol '
        'forwarded_proto=$http_x_forwarded_proto '
        '"$request_method $uri" status=$status';

    # Backend: listen on loopback only for lab; other local processes can still connect.
    server {
        listen 127.0.0.1:8080;
        server_name backend-log-lab;

        set_real_ip_from 127.0.0.1;
        real_ip_header X-Forwarded-For;
        real_ip_recursive on;

        access_log /tmp/nginx-backend-audit.log client_audit;

        location / {
            return 200 "backend ok\n";
        }
    }

    # Front: do not trust client-sent XFF; overwrite with peer seen by front.
    server {
        listen 127.0.0.1:8081;
        server_name front-log-lab;

        access_log /tmp/nginx-front-audit.log client_audit;

        location / {
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-For $remote_addr;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_pass http://127.0.0.1:8080;
        }
    }
}
```

If this config is included from inside an existing `http` block, copy only the `map`, `log_format`, and two `server` blocks into the proper context; do not nest another `http` block.

### Step 2 — Validate and Reload

```bash
sudo nginx -t
sudo nginx -T
sudo systemctl reload nginx
```

Verify Nginx listens on loopback ports 8080 and 8081. The backend only binds loopback in this lab; never expose backend ports on public interfaces.

### Step 3 — Send Requests Through the Front Proxy

```bash
curl -i http://127.0.0.1:8081/health
curl -i -H 'X-Forwarded-For: 203.0.113.99' http://127.0.0.1:8081/products
```

The front proxy overwrites XFF with the `$remote_addr` it observes. Therefore, the spoofed header sent by `curl` is not forwarded as a fake client IP. Because the lab listener binds to loopback, client IP in same-host tests is typically `127.0.0.1` or `::1`. To test from another host, switch the listener to a suitable private address and restrict sources with a firewall before sending requests.

### Step 4 — Read Both Access Logs

```bash
tail -f /tmp/nginx-front-audit.log
tail -f /tmp/nginx-backend-audit.log
```

At the front, `client_ip` is the address connecting to the front; `proxy_peer_ip` matches `client_ip` because the front does not perform Real IP rewrites. At the backend, `client_ip` is the address forwarded by the front and resolved by the Real IP module; `proxy_peer_ip` is the loopback address of the front proxy.

With plain HTTP requests in the lab, `scheme` is `http` and TLS version is `-`. If the front had a TLS listener terminating HTTPS, the front log would record `scheme=https` with the negotiated TLS version. The backend would still record `scheme=http`, while `forwarded_proto` would be `https` because the front sets that header.

### Step 5 — Verify Trust Boundary

- Try sending a spoofed XFF to the front and verify the front overwrites the header.
- Only send test requests via the front on port 8081; do not treat loopback as a security boundary between processes on the same host.
- If the backend is reachable from the Internet, fix firewalls/listeners before trusting Real IP.
- Test IPv4 and IPv6 requests if production uses both.
- For PROXY protocol, run a separate lab with a compatible LB/client; do not send arbitrary PROXY headers with HTTP curl.

### Step 6 — Revert

Remove the two lab server blocks and test logs when no longer needed, run `nginx -t`, then reload. Do not keep lab listeners, trust CIDRs, or test log files in production without an operational requirement.

## 12. Diagnosing IP and Protocol Logging Errors

| Symptom | Possible cause | Check and resolution |
| --- | --- | --- |
| Log shows only load balancer IP | Real IP not configured or wrong proxy trust | Check `set_real_ip_from`, `real_ip_header`, firewall, and XFF |
| Clients can spoof IP in logs | Trusting headers from untrusted peers or overly broad CIDR | Narrow trusted CIDR; edge proxy overwrites XFF |
| `client_ip` and `proxy_peer_ip` are identical | Direct connection, Real IP did not rewrite, or no proxy | Check actual architecture and log at the proper hop |
| `$realip_remote_addr` reports unknown variable | Real IP module not compiled | Check `nginx -V` and package/binary |
| `$proxy_protocol_addr` is empty | Listener lacks `proxy_protocol` or LB does not send header | Check `listen ... proxy_protocol` and LB settings |
| Nginx reports errors when clients connect to PROXY listener | Clients send no PROXY header or public listener reached directly | Open listener only to compatible proxies; restrict sources via firewall |
| `scheme=http` yet clients access via HTTPS | TLS terminates at load balancer before Nginx | Log forwarded proto from trusted proxy and log TLS at edge |
| TLS version is a hyphen | Current hop does not use TLS or SSL module/variable absent | Check SSL listener and `nginx -V` |
| HTTP version at backend differs from client | Proxy makes new upstream request with a different HTTP version | Log at edge if initial HTTP version is needed; label each hop clearly |
| HTTP/2 mistakenly logged as TLS 1.2 | Confused `$server_protocol` with `$ssl_protocol` | Log two separate fields |
| `X-Forwarded-Proto` untrusted | Client-supplied header or proxy fails to sanitize | Accept header only from trusted peers; edge overwrites value |
| Stream log lacks TCP/UDP protocol | Using HTTP log format or Stream module disabled | Use `log_format` in `stream` and check `nginx -V` |
| JSON log formatting errors | Not using `escape=json` or unescaped variable content | Use `log_format escape=json` and parse-test |
| Location log missing lines | Child location `access_log` overrides parent config | Declare all `access_log` targets directly in child context |
| Log contains tokens/sensitive queries | Logged `$request` or `$request_uri` | Prefer `$uri` and do not log `Authorization`/cookies/tokens |

### Isolation Sequence

1. Identify whether the log is recorded at the edge, LB, or backend Nginx.
2. Confirm the actual TCP peer and trusted CIDR.
3. Inspect the Real IP module and the header/protocol used to replace the address.
4. Compare `$remote_addr`, `$realip_remote_addr`, and `$proxy_protocol_addr`.
5. Check scheme, HTTP version, TLS version, or Stream protocol in the right context.
6. Inspect `log_format`, `access_log` inheritance, file permissions, and rotation.
7. Run `nginx -t`, reload, and test both direct and trusted-proxy requests.

## 13. Self-Check Exercises and Hints

**Exercise 1.** When Nginx receives a direct request, what address does `$remote_addr` usually represent?

*Hint:* The peer address of the client connection to Nginx.

**Exercise 2.** After the Real IP module replaces `$remote_addr` with the client IP, which variable preserves the original peer address?

*Hint:* `$realip_remote_addr`.

**Exercise 3.** Should `X-Forwarded-For` be used directly as the client IP in logs?

*Hint:* No. It is a raw header that can be spoofed; use the Real IP module and log `$remote_addr` after proxy trust is configured properly.

**Exercise 4.** What does `real_ip_recursive on` do?

*Hint:* When the XFF chain traverses multiple trusted proxies, Nginx finds the last untrusted address rather than blindly picking a value from the header.

**Exercise 5.** Why should `set_real_ip_from 0.0.0.0/0` never be used?

*Hint:* Any peer would be trusted as a proxy and could spoof the client address.

**Exercise 6.** Does `$scheme=https` mean HTTP/2?

*Hint:* No. Scheme describes HTTP/HTTPS; `$server_protocol` records the HTTP version.

**Exercise 7.** How do `$ssl_protocol` and `$server_protocol` differ?

*Hint:* One records the TLS version; the other records the HTTP version.

**Exercise 8.** If TLS terminates at an LB and the LB calls the backend over HTTP, what will the backend see?

*Hint:* `$scheme` may be `http` and `$ssl_protocol` empty; `X-Forwarded-Proto` may be `https` if the LB sets a trusted header.

**Exercise 9.** Is PROXY protocol an HTTP header?

*Hint:* No. It is connection-layer metadata sent before application data.

**Exercise 10.** In the Stream context, which variable logs `TCP` or `UDP`?

*Hint:* `$protocol`.

**Exercise 11.** Why is edge logging required to know the HTTP and TLS versions the client used to the load balancer?

*Hint:* The backend receives a new request created by the proxy; HTTP/TLS on the backend hop may differ from the original client connection.

**Exercise 12.** Why use `$uri` instead of `$request` in security logs?

*Hint:* `$request` can contain query strings and tokens; `$uri` omits the query string.

## 14. Deployment Checklist and Conclusion

- [ ] Identified whether logs are captured at the edge, load balancer, or backend Nginx.
- [ ] Logged `$remote_addr` as the effective client IP after Real IP.
- [ ] Logged `$realip_remote_addr` to see the original proxy peer when supported by the module.
- [ ] Trusted `X-Forwarded-For` only from trusted CIDRs with firewall restrictions on proxies.
- [ ] Ensured edge proxies overwrite/sanitize client-sent XFF.
- [ ] If using PROXY protocol, enabled the proper listener and accepted only from trusted LBs.
- [ ] Logged `$scheme`, `$server_protocol`, and `$ssl_protocol` as three distinct fields.
- [ ] Logged `X-Forwarded-Proto` as proxy metadata, not confused with TLS at the backend.
- [ ] For TCP/UDP, used Stream log format and `$protocol`.
- [ ] Used `escape=json` for JSON logs and avoided logging queries/tokens/`Authorization`.
- [ ] Verified modules with `nginx -V` and loaded config with `nginx -T`.
- [ ] Reviewed `access_log` inheritance, `error_log` level, access permissions, and log retention.
- [ ] Tested direct requests, trusted proxies, spoofed headers, IPv4/IPv6, and TLS termination.

**Conclusion:** Accurate IP logging requires distinguishing the effective client IP from the direct proxy peer. The Real IP module replaces `$remote_addr` only when requests arrive from declared trusted proxies; `$realip_remote_addr` retains the original peer, while PROXY protocol supplies address metadata at the connection layer. Protocols must also be logged per layer: `$scheme` for HTTP/HTTPS, `$server_protocol` for HTTP version, `$ssl_protocol` for TLS version, and `$protocol` for TCP/UDP in Stream. When TLS terminates at a load balancer, the backend only sees the protocol of the LB → Nginx hop; to know what protocol the client used at the edge, log at the edge and trust `X-Forwarded-Proto` only when controlled by the proxy.

### Official References

- [NGINX — ngx_http_realip_module](https://nginx.org/en/docs/http/ngx_http_realip_module.html): trusted proxies, X-Forwarded-For, PROXY protocol, and address variables.
- [NGINX — ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html): `log_format`, `escape=json`, and `access_log`.
- [NGINX — Embedded Variables](https://nginx.org/en/docs/varindex.html): `$remote_addr`, `$scheme`, `$server_protocol`, `$ssl_protocol`, and HTTP variables.
- [NGINX — ngx_stream_core_module](https://nginx.org/en/docs/stream/ngx_stream_core_module.html): Stream logging, TCP/UDP protocol, and PROXY listener.
- [NGINX — ngx_stream_realip_module](https://nginx.org/en/docs/stream/ngx_stream_realip_module.html): Real IP in Stream context.
- [NGINX — ngx_stream_log_module](https://nginx.org/en/docs/stream/ngx_stream_log_module.html): `log_format` and `access_log` for TCP/UDP.
- [HAProxy — The PROXY protocol specification](https://www.haproxy.org/download/2.9/doc/proxy-protocol.txt): address metadata format via PROXY protocol.
