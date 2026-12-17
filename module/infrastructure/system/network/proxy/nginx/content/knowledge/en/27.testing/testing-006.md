# Testing Forwarded Headers and Client IP Spoofing

## 1. Why Must Forwarded Headers Be Tested?

In the **Testing** chapter of the **NETWORK_PROXY_NGINX** module, learners practice configuring Nginx as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS. The module's scope also extends to caching, WebSocket, gRPC, access control, rate limiting, logging, and diagnosing errors before backends.

When requests traverse a load balancer, CDN, or reverse proxy, Nginx usually sees the IP address of the immediately preceding hop. Backends behind Nginx likewise see only Nginx's address. Proxies can forward information about the original client using headers such as:

- `X-Forwarded-For`: list of IP addresses along the proxy chain.
- `X-Real-IP`: a single client address by convention of certain proxies.
- `X-Forwarded-Proto`: client-side scheme, typically `http` or `https`.
- `X-Forwarded-Host`: host used by the client.
- `Forwarded`: standardized header in RFC 7239, which can carry `for`, `by`, `host`, and `proto`.

These headers are HTTP data. Clients can craft and send them directly, so values in a header do not prove the address is the real IP. If Nginx or the application trusts every `X-Forwarded-For` value, users can spoof addresses, evade request rate limits, bypass allow/deny rules, corrupt audit logs, or mislead incident investigations.

This lesson builds a testing workflow to determine:

1. Whether Nginx receives connections directly from clients or from proxies.
2. Which proxies are authorized to supply replacement client addresses.
3. Whether Nginx selects the right address in a multi-proxy chain.
4. Whether forged headers from untrusted sources are ignored.
5. Whether headers forwarded to the backend are normalized.
6. Whether applications, rate limits, access controls, and logs use the verified address.

The overarching principle is to trust replacement addresses only when forwarded by authenticated proxies explicitly declared in configuration. Headers sent directly by clients must be treated as spoofable data.

## 2. Understanding Forwarded Headers

### 2.1. X-Forwarded-For

`X-Forwarded-For` (XFF) is a widely used header for passing client addresses across proxies. A value can hold multiple addresses separated by commas:

```http
X-Forwarded-For: 198.51.100.77, 192.0.2.10, 192.0.2.20
```

In a properly configured proxy chain, addresses are usually appended from left to right:

- The initial client address is on the left.
- Intermediate proxies follow.
- The proxy closest to the receiving server is usually on the right.

This is only a proxy-chain convention. A client can send a forged header with similar contents. You cannot look only at the leftmost entry and conclude it is the real client.

For example, a client whose real address is 203.0.113.50 connects directly and sends:

```http
GET / HTTP/1.1
Host: example.test
X-Forwarded-For: 198.51.100.77
```

If Nginx receives the TCP connection directly from 203.0.113.50, that address is the network identity Nginx observes. The value 198.51.100.77 in the header is client-supplied data and can be completely fabricated.

### 2.2. X-Real-IP

`X-Real-IP` typically carries a single IP address:

```http
X-Real-IP: 203.0.113.50
```

This header can also be sent directly by clients. Use it as a replacement source only when the request arrives from a trusted proxy configured to overwrite client-supplied values.

The Nginx Real IP module defaults to `X-Real-IP` if no other `real_ip_header` is declared. In production configs, explicitly declare the trusted header to avoid relying on defaults.

### 2.3. X-Forwarded-Proto and X-Forwarded-Host

`X-Forwarded-Proto` typically indicates the client-facing protocol:

```http
X-Forwarded-Proto: https
```

`X-Forwarded-Host` typically carries the hostname accessed by the client:

```http
X-Forwarded-Host: app.example.test
```

These values can also be spoofed. If Nginx terminates TLS directly, `$scheme` reflects the protocol Nginx received. If a load balancer terminates TLS and sends internal HTTP to Nginx, `$scheme` at Nginx will be `http` even though the client used HTTPS.

In TLS-offload architectures, accept proto/host only from trusted load balancers and ensure the load balancer overwrites incoming headers. Never blindly copy `$http_x_forwarded_proto` or `$http_x_forwarded_host` from arbitrary requests.

### 2.4. Forwarded per RFC 7239

RFC 7239 defines the `Forwarded` header with parameters such as `for`, `by`, `host`, and `proto`:

```http
Forwarded: for=203.0.113.50;proto=https;host=app.example.test
```

For IPv6, the `for` value must be represented using the RFC's node syntax, for example:

```http
Forwarded: for="[2001:db8::50]";proto=https
```

`Forwarded` is more standardized than `X-Forwarded-*`, yet it is still not inherently trustworthy. The RFC explicitly notes that clients or intermediate proxies can alter this header. Using it safely requires identifying trusted proxies and protecting transport between hops.

The Nginx Real IP module does not parse RFC 7239 `for=` parameters. The `real_ip_header` directive expects a field containing addresses in the format the module supports; do not set `real_ip_header Forwarded` expecting Nginx to automatically extract `for=...`. If the system requires RFC 7239, have a trusted proxy normalize it into a header Nginx supports or process it with a standards-compliant RFC 7239 parser.

### 2.5. No Header Authenticates the Sender by Itself

All of the following headers can be injected by clients if the ingress does not strip or overwrite them:

| Header | Contents | Risk if trusted directly |
| --- | --- | --- |
| `X-Forwarded-For` | IP chain | IP spoofing, bypassing rate limits/ACLs |
| `X-Real-IP` | Single IP | Spoofing client source |
| `X-Forwarded-Proto` | http/https | Wrong redirects, absolute URLs, or cookie policies |
| `X-Forwarded-Host` | Original host | Host header poisoning, generating malicious links |
| `X-Forwarded-Port` | Original port | Generating wrong URLs or redirects |
| `Forwarded` | Proxy parameter chain | Spoofing chains and exposing network structure |

## 3. Trust Model Between Client, Proxy, and Nginx

### 3.1. Trust Boundary

A common architecture:

```mermaid
flowchart LR
    C["Untrusted client"] --> P["Trusted load balancer / proxy"]
    P --> N["Nginx Real IP"]
    N --> A["Backend application"]
    N -. "Logging, rate limit, ACL" .-> O["Observability / Security"]
```

The load balancer is the component observing the client's TCP source. It must strip or overwrite client-injectable headers, then generate forwarded headers per agreed policy.

Nginx accepts a replacement address only when the current TCP peer belongs to the trusted proxy list. Nginx can then use the verified address for logging, rate limiting, allow/deny rules, and headers sent to backends.

Backends should accept traffic only from Nginx and rely on headers normalized by Nginx. If backends remain directly reachable from the Internet, users can bypass the entire trust boundary at Nginx.

### 3.2. Distinguishing Socket Peer from Client Address

Nginx provides two key variables:

| Variable | Meaning |
| --- | --- |
| `$remote_addr` | Current client address; can be replaced by Real IP module from a trusted proxy |
| `$realip_remote_addr` | Original peer address from which Nginx received the TCP connection prior to replacement |

For example, Nginx receives a TCP connection from load balancer 192.0.2.10 and the header contains client 203.0.113.50:

- `$remote_addr` after Real IP processing: `203.0.113.50`.
- `$realip_remote_addr`: `192.0.2.10`.

Keeping both values distinguishes the end user from the proxy that connected to Nginx. During incident investigation, log both the verified address and the original peer; avoid logging entire untrusted headers in production unless specifically needed.

### 3.3. Trust Lists Must Reflect Actual Source Addresses

Declare only the addresses or CIDRs of proxies that actually connect to Nginx:

```nginx
set_real_ip_from 192.0.2.10;
set_real_ip_from 10.20.0.0/24;
set_real_ip_from 2001:db8:100::/48;
```

These addresses are documentation ranges. Replace them with the real egress addresses of your load balancers or reverse proxies.

Never declare the entire Internet as a trusted proxy:

```nginx
# Do not use in production:
set_real_ip_from 0.0.0.0/0;
set_real_ip_from ::/0;
```

If every source is trusted, any client can send forged headers and trick Nginx into replacing the client address with fabricated data. `set_real_ip_from unix:` also trusts all UNIX-domain sockets; use it only if every process with socket access sits within a controlled trust boundary.

### 3.4. Protecting Direct Access Paths to the Origin

If the architecture requires all requests to traverse a CDN or load balancer, restrict direct connections to the origin using firewalls, security groups, private networks, or infrastructure ACLs. The Real IP list only determines which peers may supply replacement addresses; it does not by itself block clients from connecting directly to Nginx.

If the origin remains public, clients can bypass WAFs, bot controls, or rate limits at the front proxy. In that scenario, direct requests must be treated as a separate ingress and their headers must not be trusted.

## 4. Configuring ngx_http_realip_module

### 4.1. Checking the Module

`ngx_http_realip_module` replaces the client address from a specified header. This module is not built by default in every Nginx binary; it requires building with:

```text
--with-http_realip_module
```

Check:

```bash
nginx -V 2>&1
```

Look for `--with-http_realip_module` in configure arguments. If absent, use a package/build containing the module or rebuild Nginx per your deployment process.

### 4.2. Three Core Directives

| Directive | Role |
| --- | --- |
| `set_real_ip_from` | Declares trusted proxy IP/CIDR |
| `real_ip_header` | Selects header holding replacement address |
| `real_ip_recursive` | Determines how to find the last untrusted address in a chain |

Basic configuration:

```nginx
http {
    set_real_ip_from 192.0.2.10;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;
}
```

`set_real_ip_from` accepts an address, CIDR, or `unix:`. Both IPv4 and IPv6 are supported. `real_ip_header` defaults to `X-Real-IP`; when using XFF, explicitly specify `X-Forwarded-For`.

### 4.3. real_ip_recursive off vs. on

By default, `real_ip_recursive` is `off`.

- When `off`, if the peer connecting to Nginx is in the trust list, Nginx replaces the address with the last address in the header.
- When `on`, Nginx walks the header chain from right to left, skipping addresses in the trust list and picking the last untrusted address.

For example, the peer connecting to Nginx is proxy B (192.0.2.20). Received header:

```http
X-Forwarded-For: 203.0.113.50, 192.0.2.10
```

Suppose both proxy A (192.0.2.10) and proxy B (192.0.2.20) are trusted:

- `real_ip_recursive off` picks the last address in the header: `192.0.2.10`.
- `real_ip_recursive on` skips `192.0.2.10` because it is a trusted proxy, then picks `203.0.113.50` as the last untrusted address.

This handles multi-proxy chains when each proxy in the chain is controlled and follows consistent header-writing rules. If only one proxy sits in front of Nginx and writes a single verified client address, both modes may yield the same result.

### 4.4. The Trust List Must Include Intermediate Proxies

Given the chain:

```text
Client 203.0.113.50
  -> Proxy A 192.0.2.10
  -> Proxy B 192.0.2.20
  -> Nginx
```

Proxy A must initialize XFF from the client address it observes, discarding any spoofed prefix sent by the client. Proxy B appends Proxy A's address to the end of the chain. Nginx receives the TCP connection from Proxy B.

Nginx must trust Proxy B and the intermediate proxies recorded in the chain. If an intermediate proxy is missing from the trust list, the recursive algorithm can stop at that proxy's address and pick the wrong client address. Conversely, mistakenly trusting a network range containing uncontrolled clients allows clients to spoof that part of the chain.

### 4.5. Do Not Trust Headers If the Peer Is Untrusted

The Real IP module replaces the address only when the peer connecting to Nginx matches an address in the trust list. If a client connects directly from an address outside the list, client-sent XFF or X-Real-IP values do not modify `$remote_addr`.

This is the core property preventing IP spoofing: trust the peer first, then interpret headers.

## 5. Normalizing Headers When Proxying to Backends

### 5.1. Overwriting Incoming Headers

At a direct ingress, Nginx can reset headers using values it directly observes:

```nginx
location / {
    proxy_pass http://app_backend;

    proxy_set_header Host $server_name;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $remote_addr;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header X-Forwarded-Host $server_name;
    proxy_set_header X-Forwarded-Port $server_port;

    proxy_set_header Forwarded "";
}
```

This configuration applies when Nginx is the final trust boundary before the backend. `$remote_addr` is already the verified client address; setting XFF to that value strips any client-injected spoofed prefix.

`proxy_set_header Forwarded ""` instructs Nginx not to forward any client-sent `Forwarded` header to the backend. If the application needs RFC 7239, generate a normalized header using a component that understands RFC syntax and IPv6/escaping rules.

### 5.2. Nginx Behind a Trusted Load Balancer

When Nginx receives requests from a load balancer, declare trusted peers and enable Real IP:

```nginx
http {
    set_real_ip_from 192.0.2.10;
    set_real_ip_from 2001:db8:100::10;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    upstream app_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 8080;
        server_name app.internal;

        location / {
            proxy_pass http://app_backend;

            proxy_set_header Host $server_name;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $remote_addr;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Forwarded-Host $server_name;
            proxy_set_header X-Proxy-Peer-IP $realip_remote_addr;
            proxy_set_header Forwarded "";
        }
    }
}
```

Proxy addresses in the example are documentation ranges. With this config, Nginx verifies the peer via TCP source, computes the client address from XFF, and sends a normalized XFF value to the backend. The `X-Proxy-Peer-IP` header preserves the proxy address that connected directly to Nginx for internal diagnostics.

In practice, restrict port 8080 so only the load balancer can connect. If clients can reach this listener directly, forged headers from other sources won't be trusted by the Real IP module, yet clients could still reach the origin unless blocked by a firewall.

In the example, `$server_port` is the internal listener port 8080. If the load balancer terminates TLS on external port 443 and forwards HTTP to Nginx on 8080, do not use `$server_port` as the public port. Use a fixed public port or a value sent by the trusted load balancer and validated by Nginx against the peer, similar to normalizing `X-Forwarded-Proto`.

### 5.3. Why proxy_add_x_forwarded_for Can Be Dangerous

The `$proxy_add_x_forwarded_for` variable builds its value by appending `$remote_addr` to the incoming XFF header, separated by a comma. If a client directly sends:

```http
X-Forwarded-For: 198.51.100.77
```

while the true TCP source is `203.0.113.50`, Nginx can send to the backend:

```http
X-Forwarded-For: 198.51.100.77, 203.0.113.50
```

The forged value remains on the left. If the backend or middleware trusts the leftmost address, the sender can spoof their IP.

Use `$proxy_add_x_forwarded_for` only when the incoming chain has been sanitized by a trusted proxy and the backend parses the chain right-to-left using an explicit trust list. At a simple public ingress, overwriting XFF with `$remote_addr` is usually easier to audit.

Once the Real IP module replaces `$remote_addr` with the client address, `$proxy_add_x_forwarded_for` appends that replaced address. It no longer necessarily represents the original socket peer; use `$realip_remote_addr` if you need to record the peer directly connected to Nginx.

### 5.4. Watch Out for proxy_set_header Inheritance

`proxy_set_header` directives in a child context are inherited from a parent level only if the child context declares no `proxy_set_header` directives at all. If a location adds one custom header, headers configured at the `server` level may stop being inherited as intended.

For example, if header normalization lives at the `server` level but a location adds `proxy_set_header X-Debug test;`, re-verify the full header list inside that location. You can use a shared include file to keep settings consistent, ensuring the include contains all required headers and sits in the right context.

### 5.5. Do Not Trust Proto and Host from Arbitrary Clients

If Nginx terminates TLS directly, `$scheme` can be used to set `X-Forwarded-Proto`. If TLS terminates at a load balancer, Nginx sees the LB → Nginx hop protocol, typically internal HTTP. In that case, use only the proto validated and overwritten by the LB.

Example accepting proto only from a specific LB:

Declare the `map` directive in the `http` context:

```nginx
map "$realip_remote_addr:$http_x_forwarded_proto" $client_scheme {
    default                  $scheme;
    "192.0.2.10:http"        http;
    "192.0.2.10:https"       https;
}
```

Then:

```nginx
proxy_set_header X-Forwarded-Proto $client_scheme;
```

The map example applies only when peer `192.0.2.10` is truly the sole trusted LB for that listener and overwrites the header. With multiple LBs, list each address/CIDR and validate proto values. For Host, use a defined server name or explicit host allowlist; never reflect arbitrary client Host headers to the backend.

## 6. PROXY Protocol Differs from HTTP Forwarded Headers

### 6.1. PROXY Protocol Is Connection-Layer Metadata

The PROXY protocol is sent by a load balancer before application data to convey source/destination addresses. It is not an HTTP header like XFF. Nginx must enable the `proxy_protocol` parameter on the listener before reading this metadata.

Example HTTP listener receiving TLS after a PROXY preamble:

```nginx
http {
    set_real_ip_from 192.0.2.10;
    real_ip_header proxy_protocol;

    server {
        listen 443 ssl proxy_protocol;
        server_name app.example.test;

        ssl_certificate     /etc/nginx/tls/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/privkey.pem;

        location / {
            proxy_pass http://app_backend;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $remote_addr;
        }
    }
}
```

The load balancer must be configured to send the PROXY protocol and the connection source must match the trust list. A listener expecting a PROXY preamble will not treat direct TLS/HTTP clients lacking the preamble as normal connections.

### 6.2. PROXY Protocol Has No Built-In Cryptographic Authentication

PROXY protocol conveys connection metadata, yet the preamble itself does not replace peer authentication or transport encryption. Permit only controlled load balancers to reach that listener; use private networks/firewalls and TLS or mTLS between hops if the architecture requires it.

PROXY protocol has text-based version 1 and binary version 2. The load balancer and Nginx listener must agree on which protocol is sent/received. A listener with `proxy_protocol` enabled expects the preamble before TLS/HTTP bytes; do not share that listener with direct clients that do not send a PROXY header.

### 6.3. Stream Real IP Module

For the stream module, a separate Real IP module uses PROXY protocol:

```nginx
stream {
    server {
        listen 9000 proxy_protocol;

        set_real_ip_from 192.0.2.10;

        proxy_pass tcp_backend;
    }
}
```

`ngx_stream_realip_module` does not parse `X-Forwarded-For`. It uses the address in the PROXY protocol header, requires building with `--with-stream_realip_module`, and requires `proxy_protocol` on the listener. Do not confuse the stream module with `ngx_http_realip_module`.

## 7. Matrix-Based IP Spoofing Testing

### 7.1. Scenarios to Test

| Scenario | TCP peer | Incoming header | Expected outcome |
| --- | --- | --- | --- |
| Direct client, no XFF | Untrusted | None | `$remote_addr` equals TCP peer |
| Direct client, forged XFF | Untrusted | XFF contains forged IP | Header does not alter `$remote_addr` |
| Direct client, forged X-Real-IP | Untrusted | X-Real-IP contains forged IP | Header does not alter `$remote_addr` |
| Trusted proxy, single client IP | In trust list | XFF contains client IP | `$remote_addr` equals IP sent by proxy |
| Trusted proxy, multi-hop | In trust list | XFF contains client and intermediate proxy | `recursive on` picks last untrusted address |
| Trusted proxy, missing XFF | In trust list | None | Nginx knows only proxy peer address |
| Proxy not in trust list | Untrusted | XFF has forged IP | Nginx keeps TCP peer |

### 7.2. Signs of a Successful Test

Do not inspect response status alone. Observe simultaneously:

- `$remote_addr` in Nginx access logs.
- `$realip_remote_addr` to confirm the original peer.
- Actual `X-Real-IP` and `X-Forwarded-For` received by the backend.
- Whether forged `Forwarded` headers were stripped.
- Rate-limit or ACL outcomes when they depend on client IP.
- Error logs when headers are malformed or modules are missing.

A spoofing defense test passes when forged values fail to alter the verified client address and are not forwarded intact to the backend.

## 8. Lab: Testing Headers from Trusted and Untrusted Clients

This lab sets up Nginx on loopback, a Python backend merely echoing headers, and two loopback source addresses representing proxies. Run locally on Linux. Addresses `127.0.0.2`, `127.0.0.3`, and `127.0.0.4` are for the lab only; never put loopback ranges into production trust lists.

On Linux, loopback typically routes `127.0.0.0/8`. Check first with `ip addr show lo`. If curl cannot bind secondary source addresses, temporarily add lab source addresses and remove them after stopping:

```bash
sudo ip addr add 127.0.0.2/8 dev lo
sudo ip addr add 127.0.0.3/8 dev lo
sudo ip addr add 127.0.0.4/8 dev lo
```

After completing the lab:

```bash
sudo ip addr del 127.0.0.2/8 dev lo
sudo ip addr del 127.0.0.3/8 dev lo
sudo ip addr del 127.0.0.4/8 dev lo
```

Add addresses only if not already configured; remove only the ones you explicitly added for the lab.

### 8.1. Creating the Directory

```bash
mkdir -p /tmp/nginx-forwarded-lab/logs
cd /tmp/nginx-forwarded-lab
```

### 8.2. Creating the Header Echo Backend

Create `backend.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json

HEADER_NAMES = [
    "Host",
    "X-Real-IP",
    "X-Forwarded-For",
    "X-Forwarded-Proto",
    "X-Forwarded-Host",
    "X-Forwarded-Port",
    "X-Proxy-Peer-IP",
    "Forwarded",
]

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        received = {
            name: self.headers.get(name)
            for name in HEADER_NAMES
        }

        payload = json.dumps({
            "backend_peer": self.client_address[0],
            "path": self.path,
            "received_headers": received,
        }, ensure_ascii=False, indent=2).encode("utf-8")

        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, fmt, *args):
        print(fmt % args)

if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 19092), Handler)
    print("header echo backend listening on 127.0.0.1:19092")
    server.serve_forever()
```

The backend binds only to loopback. It echoes back the headers Nginx sends so learners can see the normalized result. Run in a separate terminal:

```bash
python3 backend.py
```

### 8.3. Creating the Nginx Configuration

Create `/tmp/nginx-forwarded-lab/nginx.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-forwarded-lab/nginx.pid;
error_log /tmp/nginx-forwarded-lab/logs/error.log info;

events {
    worker_connections 128;
}

http {
    # Use these loopback addresses only in the lab.
    set_real_ip_from 127.0.0.2;
    set_real_ip_from 127.0.0.3;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    log_format realip_lab escape=json
        '{"time":"$time_iso8601",'
        '"peer":"$realip_remote_addr",'
        '"client":"$remote_addr",'
        '"xff_received":"$http_x_forwarded_for",'
        '"status":$status}';

    access_log /tmp/nginx-forwarded-lab/logs/access.json realip_lab;

    server {
        listen 127.0.0.1:18092;
        server_name localhost;

        location /echo {
            proxy_pass http://127.0.0.1:19092;

            # Overwrite client-sent headers with Nginx-verified values.
            proxy_set_header Host $server_name;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $remote_addr;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Forwarded-Host $server_name;
            proxy_set_header X-Forwarded-Port $server_port;
            proxy_set_header X-Proxy-Peer-IP $realip_remote_addr;

            # Do not forward raw Forwarded header sent by client.
            proxy_set_header Forwarded "";
        }
    }
}
```

The lab access log records incoming XFF so you can see forged values. Do not copy this raw header logging to production unless necessary, with restricted access and data controls.

### 8.4. Checking and Starting Nginx

```bash
nginx -V 2>&1
nginx -t -c /tmp/nginx-forwarded-lab/nginx.conf
nginx -c /tmp/nginx-forwarded-lab/nginx.conf
```

If Nginx reports unrecognized Real IP directives, check the `--with-http_realip_module` build option. Ensure ports 18092 and 19092 are not used by other processes.

### 8.5. Test 1 — Direct Client Sends Forged XFF

Simulate an untrusted client at `127.0.0.4`:

```bash
curl --interface 127.0.0.4 -sS \
  -H 'X-Forwarded-For: 198.51.100.66' \
  -H 'X-Real-IP: 203.0.113.66' \
  -H 'Forwarded: for=203.0.113.66;proto=https' \
  http://127.0.0.1:18092/echo
```

Expected results in backend JSON:

- `backend_peer` is `127.0.0.1` because the backend receives the TCP connection from Nginx.
- `X-Real-IP` is `127.0.0.4`.
- `X-Forwarded-For` is `127.0.0.4`.
- `X-Proxy-Peer-IP` is `127.0.0.4`.
- `Forwarded` is absent because Nginx stripped the incoming header.

Nginx does not trust `127.0.0.4` because it is outside the trust list. Both forged headers fail to alter `$remote_addr`. XFF sent to the backend has been overwritten with the address Nginx observed.

### 8.6. Test 2 — Trusted Proxy Sends One Client IP

Simulate a connection to Nginx from peer `127.0.0.2`, which is declared trusted:

```bash
curl --interface 127.0.0.2 -sS \
  -H 'X-Forwarded-For: 198.51.100.77' \
  http://127.0.0.1:18092/echo
```

Expected results:

- `$realip_remote_addr` is `127.0.0.2`.
- `$remote_addr` is `198.51.100.77`.
- Backend receives `X-Real-IP` and `X-Forwarded-For` as `198.51.100.77`.
- Backend receives `X-Proxy-Peer-IP` as `127.0.0.2`.

The lab simulates a proxy by binding curl's source to a trusted address. In production, only the real load balancer may use that source address and must overwrite XFF per policy.

### 8.7. Test 3 — Chain with an Intermediate Proxy

Simulate XFF containing the client on the left and an intermediate proxy on the right:

```bash
curl --interface 127.0.0.2 -sS \
  -H 'X-Forwarded-For: 198.51.100.77, 127.0.0.3' \
  http://127.0.0.1:18092/echo
```

With `real_ip_recursive on` and trust list containing both `127.0.0.2` and `127.0.0.3`, Nginx skips intermediate proxy `127.0.0.3` and selects `198.51.100.77`.

The backend must receive:

```text
X-Real-IP: 198.51.100.77
X-Forwarded-For: 198.51.100.77
X-Proxy-Peer-IP: 127.0.0.2
```

### 8.8. Test 4 — Comparing recursive off

Change only the lab configuration:

```bash
sed -i 's/real_ip_recursive on;/real_ip_recursive off;/' \
  /tmp/nginx-forwarded-lab/nginx.conf
nginx -t -c /tmp/nginx-forwarded-lab/nginx.conf
nginx -c /tmp/nginx-forwarded-lab/nginx.conf -s reload
```

Resend the chained request from Test 3. With `recursive off`, Nginx picks the last address in the header, `127.0.0.3`. That is the intermediate proxy's address, not the original client.

Restore `recursive on` after comparing:

```bash
sed -i 's/real_ip_recursive off;/real_ip_recursive on;/' \
  /tmp/nginx-forwarded-lab/nginx.conf
nginx -t -c /tmp/nginx-forwarded-lab/nginx.conf
nginx -c /tmp/nginx-forwarded-lab/nginx.conf -s reload
```

### 8.9. Test 5 — Trusted Proxy Sends No XFF

Send a request from peer `127.0.0.2` without XFF:

```bash
curl --interface 127.0.0.2 -sS \
  http://127.0.0.1:18092/echo
```

Nginx has no data to recover the original client address, so `$remote_addr` remains `127.0.0.2`. You cannot deduce the true client solely from the peer being a load balancer. Fix the load balancer configuration to send valid headers, while ensuring only trusted proxies can reach the listener.

### 8.10. Inspecting Logs

```bash
tail -n 20 /tmp/nginx-forwarded-lab/logs/access.json
tail -n 30 /tmp/nginx-forwarded-lab/logs/error.log
```

Compare the `peer` and `client` fields:

- `peer` is the initial connection address.
- `client` is the address after Real IP module processing.

For untrusted direct clients, both values match. For trusted proxies with valid XFF, the two values differ.

### 8.11. Stopping the Lab

```bash
nginx -c /tmp/nginx-forwarded-lab/nginx.conf -s quit
```

Stop the Python backend with Ctrl+C. Delete the lab directory only after confirming both processes have stopped and the data is no longer needed.

## 9. Testing Rate Limiting and Access Control

### 9.1. Using Verified Addresses as the Rate-Limit Key

Once the trust boundary is properly configured, you can use `$binary_remote_addr` to key rate limits by client address:

```nginx
http {
    limit_req_zone $binary_remote_addr zone=per_client:10m rate=10r/s;

    server {
        location /api/ {
            limit_req zone=per_client burst=20 nodelay;
            proxy_pass http://api_backend;
        }
    }
}
```

`$binary_remote_addr` is based on Nginx's current client address. When the Real IP module is active, it uses the replaced address. Never use `$http_x_forwarded_for` directly as a key because clients can vary its value to create arbitrary fake keys.

### 9.2. Testing allow/deny

IP access control rules must also use the verified address:

```nginx
location /internal/ {
    allow 198.51.100.0/24;
    deny all;

    proxy_pass http://internal_backend;
}
```

The network range above is an example only. If Nginx receives requests from a trusted proxy, confirm `$remote_addr` is replaced properly before `allow`/`deny` runs. If clients can access the origin directly, test both direct paths and proxied paths.

### 9.3. Testing Rate-Limit Evasion with Forged Headers

Send multiple requests with changing XFF from the same untrusted TCP source. When rate limiting uses `$binary_remote_addr` behind Real IP, all requests count toward the same client source. If the key uses raw `$http_x_forwarded_for`, each forged value creates a separate key and breaks the policy.

### 9.4. Backends Should Trust Only Nginx

If the backend supports trust-proxy settings, configure it to trust headers only from Nginx or identified internal proxies. Never enable "trust all proxies" in a framework if the application can receive direct client requests.

Check:
- Backend accepts connections only from Nginx via firewall/private network.
- IP headers are overwritten by Nginx.
- Framework trusts only the declared hop count or proxy ranges.
- No alternate access path bypasses Nginx.
- Backend logs record socket peer and verified client address when needed for investigations.

## 10. Testing IPv4, IPv6, and Multiple Formats

### 10.1. IPv4 and IPv6

The trust list can hold IPv4, IPv6, and CIDRs:

```nginx
set_real_ip_from 192.0.2.10;
set_real_ip_from 192.0.2.0/24;
set_real_ip_from 2001:db8:100::10;
set_real_ip_from 2001:db8:100::/48;
```

Test IPv6 clients through IPv6 proxies and confirm address formatting is preserved. Never split IPv6 strings by colons to extract ports; IPv6 addresses contain multiple colons and require proper address parsing.

### 10.2. Addresses with Ports

The Real IP module can replace both address and port if the header includes a port in RFC 3986-compliant syntax. Test behavior on your Nginx version if logs or applications depend on client ports.

Do not use ad-hoc strings like `2001:db8::1:443` to separate address and port because that notation is ambiguous. Use bracketed IPv6 format whenever specifying a port.

### 10.3. Multiple XFF Headers

A request may contain multiple XFF header fields or one field with multiple addresses. Inspect the entire chain sent by actual proxies, append order, and whether each proxy overwrites client-sent headers.

Never assume all CDNs, load balancers, and frameworks treat multiple headers identically. Use packet captures or per-hop access logs in a test environment to verify.

## 11. Common Configuration Mistakes

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Nginx always logs load balancer IP | Real IP disabled or missing trusted peer | Check module, `set_real_ip_from`, and `real_ip_header` |
| Nginx accepts client-sent IP | Trust CIDR too broad or origin reachable from fake trusted source | Check trust list and firewall |
| Multi-hop picks intermediate proxy IP | `real_ip_recursive off` or missing intermediate proxy in trust | Check XFF order and trust list |
| Client IP wrong after adding CDN | CDN appends/overwrites XFF differently than assumed | Inspect actual headers between hops |
| Backend sees XFF with weird prefix | Nginx uses `proxy_add_x_forwarded_for` with unsanitized incoming XFF | Overwrite XFF with `$remote_addr` or normalize chain |
| X-Real-IP differs from XFF | Two headers processed at different proxies | Standardize on one IP source at ingress |
| Backend receives forged Forwarded | Original header not stripped or normalized | Use `proxy_set_header Forwarded ""` if unused |
| HTTPS detected as HTTP | TLS terminates at LB, Nginx uses internal `$scheme` | Trust proto only from authenticated LB |
| Header not overwritten in one location | `proxy_set_header` in child context breaks inheritance | Inspect all directives in that location |
| nginx reports unknown directive | Real IP module not built/loaded | Check `nginx -V` or package |
| IP ACL blocks wrong clients | Address evaluated pre/post proxy differently than expected | Compare `remote_addr` and `realip_remote_addr` |
| Rate limit bypassed | Key uses raw forwarded header or origin bypass | Use `binary_remote_addr` after trust and block bypass |

## 12. Investigation Workflow for Suspected IP Spoofing

1. Identify the actual TCP peer address from Nginx logs or packet captures.
2. Check whether the peer is in the trust list.
3. Record incoming XFF and proxy ordering in the test environment.
4. Compare `$remote_addr` with `$realip_remote_addr`.
5. Check `real_ip_recursive` and each intermediate proxy's CIDR.
6. Check whether the proxy closest to the client strips/overwrites client-sent XFF.
7. Inspect headers Nginx sends to the backend after normalization.
8. Check whether the backend framework trusts all proxies.
9. Verify rate limits, `allow`/`deny`, and audit logs use the verified IP.
10. Verify whether the origin can be reached directly bypassing proxies.
11. Check IPv4, IPv6, ports, and multiple XFF headers if used.
12. Save sample requests, relevant configs, and test results to reproduce.

Do not conclude IP spoofing solely because XFF differs from the TCP peer. For proxied requests, the two addresses naturally differ. Determine which proxy produced the header and whether that peer is trusted.

## 13. Practice Exercises

### Exercise A — Forged Header from Direct Client

Nginx receives TCP source `203.0.113.50` and XFF `198.51.100.77`. The source is not in the trust list.

**Answer:** `$remote_addr` must remain `203.0.113.50`. XFF must not replace the client address. If proxying to a backend, overwrite XFF with the verified address.

### Exercise B — Single Trusted Proxy

Nginx receives TCP source `192.0.2.10`, a trusted proxy, and XFF `203.0.113.50`.

**Answer:** The Real IP module can replace `$remote_addr` with `203.0.113.50`; `$realip_remote_addr` retains `192.0.2.10`.

### Exercise C — Two Intermediate Proxies

Nginx receives from proxy B `192.0.2.20`. XFF is `203.0.113.50, 192.0.2.10`. Both proxy A and B are trusted.

**Answer:** With `real_ip_recursive on`, Nginx skips proxy A at the right end of the chain and picks `203.0.113.50`. With `off`, Nginx picks the last address `192.0.2.10`.

### Exercise D — Why Is proxy_add_x_forwarded_for Insufficiently Safe?

A client sends a forged XFF; Nginx appends `remote_addr` and forwards the whole string to the backend.

**Answer:** The forged address remains in the chain. If the backend trusts the first element, it can be tricked. Sanitize headers at the ingress and align how the backend parses proxy chains.

### Exercise E — HTTPS Detected as HTTP

A load balancer terminates TLS, then forwards HTTP to Nginx. Nginx sends `X-Forwarded-Proto` as `$scheme`.

**Answer:** Nginx sees the LB → Nginx hop as HTTP and sends `http`. Use only the proto overwritten by the trusted load balancer and accept it only from that peer.

### Exercise F — Forwarded Not Recognized by Real IP Module

Configured `real_ip_header Forwarded` while the header is `Forwarded: for=203.0.113.50;proto=https`.

**Answer:** The Real IP module does not parse RFC 7239 parameters. Use XFF or PROXY protocol in a trusted configuration, or convert the header in a component that parses RFC 7239 properly.

### Exercise G — Origin Directly Reachable

A CDN is a trusted proxy, yet the Nginx origin still exposes public ports.

**Answer:** Clients can bypass the CDN and its controls. Restrict connection sources to the origin with firewalls/private networks and test direct access paths as well.

## 14. Testing and Deployment Checklist

- [ ] Accurately identified which proxies connect to Nginx.
- [ ] Verified the Real IP module is present in the build.
- [ ] Declared only real egress IPs/CIDRs of trusted proxies.
- [ ] Did not trust all IPv4/IPv6 or all UNIX sockets without a controlled boundary.
- [ ] Explicitly declared `real_ip_header`.
- [ ] Chose `real_ip_recursive` matching topology and header ordering.
- [ ] Understood the difference between `$remote_addr` and `$realip_remote_addr`.
- [ ] First proxy strips/overwrites client-sent headers.
- [ ] Intermediate proxies append following a tested convention.
- [ ] Headers sent to backends are normalized and overwritten in the right locations.
- [ ] Checked `proxy_set_header` inheritance in child contexts.
- [ ] Raw `Forwarded` is stripped if the backend does not use RFC 7239.
- [ ] Proto/host/port are accepted only from trusted, verified proxies.
- [ ] Backends trust only allowlisted Nginx/proxies.
- [ ] Backends have no public path bypassing the trust boundary.
- [ ] Rate limits use verified addresses such as `$binary_remote_addr`.
- [ ] `allow`/`deny` uses verified addresses.
- [ ] Tested direct clients sending forged XFF/X-Real-IP/Forwarded.
- [ ] Tested single trusted proxy and multiple intermediate proxies.
- [ ] Tested `recursive on/off` and requests missing XFF.
- [ ] Tested IPv4, IPv6, ports, and multiple headers if used.
- [ ] Tested PROXY protocol separately if used by the load balancer.
- [ ] Access logs distinguish client address from peer address.
- [ ] Avoided logging entire untrusted forwarded headers in production unnecessarily.
- [ ] Validated config with `nginx -t` and verified headers at the backend.

## 15. References

- [NGINX ngx_http_realip_module](https://nginx.org/en/docs/http/ngx_http_realip_module.html) — `set_real_ip_from`, `real_ip_header`, `real_ip_recursive`, and remote address variables.
- [NGINX ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html) — `proxy_set_header`, `proxy_add_x_forwarded_for`, header inheritance, and stripping headers with empty values.
- [NGINX ngx_stream_realip_module](https://nginx.org/en/docs/stream/ngx_stream_realip_module.html) — Real IP for stream based on PROXY protocol.
- [RFC 7239: Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239.html) — `Forwarded` syntax, proxy chains, and integrity considerations.
- [MDN: X-Forwarded-For](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/X-Forwarded-For) — interpreting XFF chains and risks of untrusted addresses.

---

### Key Takeaways

Forwarded headers do not authenticate the client address on their own. Nginx should replace `$remote_addr` only when the current TCP peer belongs to the trust list and headers are generated by controlled proxies. `real_ip_recursive on` skips trusted intermediate proxies and picks the last untrusted address in the chain.

Once verified, normalize headers sent to backends using the selected address. Do not preserve client-supplied XFF prefixes without a clear trust-chain process. Protect the origin against direct access, test IPv4/IPv6 and multi-hop chains, and confirm the same verified address is used in logs, rate limits, access control, and applications.
