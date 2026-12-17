# Separating Public, Internal, and Testing Virtual Hosts in Nginx

## 1. Context and objectives

Within a single system, Nginx can simultaneously serve a customer-facing website, a staff-only administration interface, and a testing endpoint for operators. All three may use HTTP, `server`, `location`, and `proxy_pass`, yet **permitted callers, listening addresses, and security policies are not the same**.

Example:

- **Public:** `app.example.com` for customers on the Internet, using HTTPS and forwarding to the application at `127.0.0.1:3000`.
- **Internal:** `admin.int.example.net` accessible only via private network or VPN, using HTTPS and forwarding to the admin backend at `127.0.0.1:3001`.
- **Testing:** `test.local` exposed only on the Nginx host's loopback, used for health verification or testing a backend at `127.0.0.1:3002`.

This lesson belongs to the **Virtual host** chapter of the **NETWORK_PROXY_NGINX** module. The knowledge applies when using Nginx as a web server and reverse proxy with multiple `location` blocks, `upstream`, and load balancing. These separation principles are also needed when adding TLS/HTTPS, caching, WebSocket, gRPC, access control, rate limiting, logging, and troubleshooting.

Lesson objectives:

1. Distinguish **access scope** from **virtual host name**.
2. Understand how Nginx picks a `server` by address/port, SNI, and `Host`.
3. Design three virtual host scopes: public, private, and test.
4. Write practical configurations, test with `curl`, and verify whether connection paths are genuinely restricted.
5. Avoid mistakes that accidentally expose admin interfaces or test endpoints to the Internet.

All domains, addresses, and backend services in this lesson are examples. `203.0.113.10` and `10.20.0.10` are illustrative addresses; use actual environment addresses when deploying.

## 2. Virtual hosts select processing, not a security boundary by themselves

One Nginx instance can accept many HTTP requests on the same IP and port, then use host names to pick the matching `server` block. However, **once a client can connect to Nginx's port, the client can send any arbitrary `Host` value**. Therefore:

> Simply setting `server_name admin.int.example.net;` or omitting a public DNS record **is not enough to protect** an administration interface.

View the system in three layers:

| Layer | Question to answer | Appropriate controls |
| --- | --- | --- |
| **Network connectivity** | Who can reach the IP address and port? | Bind `listen` address, firewall, security group, routing, VPN/private network |
| **Virtual host selection** | Which `server` block will the request enter? | `listen`, `default_server`, `server_name`, TLS SNI, HTTP `Host` or `:authority` |
| **Application access rights** | Which resources is the client allowed to use? | `allow`/`deny`, authentication, mTLS, backend authorization, rate limit |

A solid configuration typically combines layers: **private interface + firewall/VPN + authentication**, or **loopback-only + host access permissions** for test endpoints. Domain names are part of routing, not a replacement for network controls.

### Target architecture diagram

```mermaid
flowchart TB
    PUB["Internet users"]
    VPN["Operators over VPN"]
    HOST["Operator on Nginx host"]
    FW["Firewall / security group"]
    N["Nginx: three listen endpoints"]
    P["Public: 0.0.0.0:443<br/>app.example.com"]
    I["Private: 10.20.0.10:8443<br/>admin.int.example.net"]
    T["Test: 127.0.0.1:18080<br/>test.local"]
    B1["App backend: 127.0.0.1:3000"]
    B2["Admin backend: 127.0.0.1:3001"]
    B3["Test backend: 127.0.0.1:3002"]

    PUB --> FW --> N --> P --> B1
    VPN --> FW --> N --> I --> B2
    HOST --> T --> B3
```

The diagram depicts **a single Nginx host** having both a public IP and a private IP. In real deployments, the public IP may live on a load balancer or NAT; in that case, verify which destination IP the Nginx machine actually owns before configuring `listen`. Do not configure `listen 203.0.113.10:443` if the public IP exists only on an upstream load balancer.

## 3. In what order does Nginx pick virtual hosts?

To understand how to isolate the three scopes, master the `server` selection mechanism.

### Step 1 — Connect to an IP address and port

Suppose Nginx has:

```nginx
server {
    listen 80;
    server_name app.example.com;
}

server {
    listen 127.0.0.1:18080;
    server_name test.local;
}
```

Internet clients can try `app.example.com:80` if the network permits. However, they cannot directly connect to the `127.0.0.1:18080` listener **from another machine** under normal networking models: loopback exists only within the Nginx host's own network namespace.

Conversely, `listen 18080;` usually means listening on the IPv4 wildcard address for that port, increasing the risk of exposing a test endpoint if the firewall allows it.

### Step 2 — Select virtual host within the matching address/port group

When multiple `server` blocks share an address/port pair, Nginx uses the host name to select the matching configuration. In HTTP/1.1, the name typically appears in the `Host` header; in HTTP/2 and HTTP/3, the corresponding info is usually in `:authority`.

```nginx
server {
    listen 80;
    server_name app.example.com;
    return 200 "app\n";
}

server {
    listen 80;
    server_name docs.example.com;
    return 200 "docs\n";
}
```

Two domain names can point to one IP yet be served by two separate virtual hosts.

**`server_name _;` is not special wildcard syntax.** It is just a name unlikely to be used by clients. A `server` handles unmatched requests because it is the **default server** of that address/port pair, not because `_` automatically matches every name.

### Step 3 — Handle unmatched names with `default_server`

```nginx
server {
    listen 80 default_server;
    server_name _;
    return 444;
}
```

`default_server` is determined **per listening address/port**, not "default for all of Nginx." If `default_server` is omitted, the first `server` block for that address/port is usually default. Code `444` is an Nginx-specific status that closes the connection without sending a normal HTTP response; `curl` may show "Empty reply from server."

A default configuration reduces the chance of unknown hosts accidentally entering a real app, yet **is not a firewall**. A client can still send `Host: app.example.com` to enter the public virtual host if able to connect to its port.

### TLS SNI arrives before HTTP Host

With HTTPS, Nginx must process the TLS handshake before an HTTP request exists:

```text
Client --> TCP to IP:443
       --> TLS ClientHello (SNI: app.example.com)
       --> Nginx selects available certificate / TLS params
       --> TLS connection established
       --> HTTP request (Host / :authority)
       --> Nginx selects HTTP processing
```

SNI helps pick the certificate across configurations sharing an address/port. `Host`/`:authority` serves HTTP-layer selection and checks afterward. The two names can differ; Nginx and proxy layers may reject or process them according to actual policies and protocols.

Therefore, testing HTTPS by changing only the `Host` header can test the wrong TLS scenario. To specify an IP while keeping the exact hostname for testing both SNI and Host, use `curl --resolve`.

## 4. Design matrix for the three access scopes

Before writing Nginx config, clearly state each virtual host's purpose:

| Criterion | Public | Internal | Testing |
| --- | --- | --- | --- |
| Example hostname | `app.example.com` | `admin.int.example.net` | `test.local` |
| Listener | `0.0.0.0:443` or actual public address | `10.20.0.10:8443` on private NIC/IP | `127.0.0.1:18080` |
| DNS | Public DNS | Private/VPN DNS, if any | No public DNS needed; use `--resolve`/local hosts |
| Audience | Internet users | Staff/ops on permitted network | Process/operator on the Nginx host itself |
| TLS | Mandatory for public sites with real data | Recommended, especially with login | Plain HTTP OK on loopback for lab; TLS if over network |
| Primary protection | Firewall/ingress, TLS, app authentication | Private network, firewall, auth/mTLS | Loopback bind, host access restrictions |
| Backend | `127.0.0.1:3000` | `127.0.0.1:3001` | `127.0.0.1:3002` |
| Logging | Access/error logs for public traffic | Admin access logs and audit per policy | Minimal logging, no leaked secrets/debug info |
| Caching | Safe public content can be cached | Avoid shared caching of user-specific data | Usually disabled to avoid masking real state |

**Lacking public DNS** only makes a domain harder to discover automatically. If an internal listener still listens on a public IP, outsiders can reach it by IP and chosen `Host`/SNI. True isolation requires checking **destination address, routing, and firewall**.

## 5. Preparing the lab environment

Assume Nginx runs **directly on a Linux machine** with:

- An interface/port serving public requests via an environment-assigned IP.
- A private address `10.20.0.10` actually assigned to the machine; VPN or internal network can reach this IP.
- Public backend listening at `127.0.0.1:3000`; admin backend at `127.0.0.1:3001`; test backend at `127.0.0.1:3002`.
- Valid certificates and private keys for `app.example.com` and `admin.int.example.net` prepared at the paths used in configuration.

Before running the configuration, replace private addresses, hostnames, certificate files, and backend ports to match the actual system. Examples use certificate paths like `/etc/ssl/nginx/...` and require those files to exist before running `nginx -t`.

### Check whether the host owns the internal IP

```bash
ip -br addr
sudo ss -lntp
```

If the machine lacks `10.20.0.10` while configuring `listen 10.20.0.10:8443;`, Nginx may fail to bind the socket. When private networks belong to containers, pods, or load balancers, design the bind for **the network namespace running Nginx**, rather than copying another system's IP.

### Recommended network policies

- TCP 80/443 from the Internet to the public endpoint, depending on certificate issuance and redirect policy.
- TCP 8443 to the **private IP** only from permitted VPN/admin network ranges.
- Never expose TCP 18080 on a public IP; loopback bind suffices to limit to the host in normal cases.
- Backends 3000/3001/3002 listen only on loopback or private backend networks; never open directly to the Internet.

If using IPv6, design `listen [::]:...`, `AAAA` DNS, and IPv6 firewall rules separately. Omitting IPv6 can leave an access path differing from IPv4 policy.

## 6. Configuring the public virtual host

In the example, the public host serves `https://app.example.com` and reverse proxies to the app backend. The `server` blocks belong in the `http` context (e.g., `conf.d/public.conf` included by `nginx.conf`).

```nginx
# HTTP requests with valid hostname are redirected to HTTPS.
server {
    listen 80;
    server_name app.example.com;

    return 301 https://app.example.com$request_uri;
}

# Public website.
server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /etc/ssl/nginx/app-fullchain.pem;
    ssl_certificate_key /etc/ssl/nginx/app-privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;

    access_log /var/log/nginx/app-access.log;
    error_log  /var/log/nginx/app-error.log warn;

    location / {
        proxy_pass http://127.0.0.1:3000;
        proxy_http_version 1.1;

        proxy_set_header Host              $host;
        proxy_set_header X-Real-IP         $remote_addr;
        proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_connect_timeout 5s;
        proxy_read_timeout 60s;
    }
}
```

Explanation:

1. `server_name app.example.com` selects the virtual host when the request carries a matching name in the listener group.
2. HTTPS has a certificate covering `app.example.com`, with valid CA chain and validity dates.
3. `proxy_pass` points to the backend listening on the loopback of **the Nginx machine itself**.
4. `X-Forwarded-*` headers pass original context to the backend; the backend should only trust them when configured to trust this reverse proxy.
5. `access_log` and `error_log` separate public website diagnostics from other hosts.

If Nginx sits behind a CDN/load balancer, `$remote_addr` may be the upstream proxy's IP, and `$scheme` may be HTTP on the internal hop. Design real IP/trusted proxy and pass accurate scheme at **the trust boundary**, avoiding accepting arbitrary client-forged headers.

### Catching unknown hostnames on public ports

You can add a default HTTP block:

```nginx
server {
    listen 80 default_server;
    server_name _;
    return 444;
}
```

For HTTPS, TLS runs before `Host` is processed. On Nginx versions supporting `ssl_reject_handshake`, you can design a default TLS server rejecting handshakes for unwanted SNIs:

```nginx
# Use only when Nginx supports ssl_reject_handshake (from 1.19.4).
server {
    listen 443 ssl default_server;
    ssl_reject_handshake on;
}
```

Do not include this option if your Nginx version lacks support, as `nginx -t` will fail. In systems with multiple valid HTTPS domains sharing port 443, design the default and per-`server` certificates consistently; TLS fallback does not replace authentication or network-level access blocking.

## 7. Configuring the internal virtual host: network and permission boundaries

The example below is for an admin interface accessible only via private IP `10.20.0.10` port `8443`. Choosing a dedicated port simplifies firewall rules and makes verifying non-overlap with public services easier.

```nginx
server {
    listen 10.20.0.10:8443 ssl;
    server_name admin.int.example.net;

    ssl_certificate     /etc/ssl/nginx/admin-fullchain.pem;
    ssl_certificate_key /etc/ssl/nginx/admin-privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;

    access_log /var/log/nginx/admin-access.log;
    error_log  /var/log/nginx/admin-error.log warn;

    location / {
        # Only permitted private/VPN ranges.
        satisfy all;
        allow 10.20.0.0/16;
        allow 10.30.0.0/16;
        deny all;

        # Add HTTP Basic auth over TLS for lab.
        auth_basic "Nginx internal administration";
        auth_basic_user_file /etc/nginx/auth/admin.htpasswd;

        proxy_pass http://127.0.0.1:3001;
        proxy_set_header Host              $host;
        proxy_set_header X-Real-IP         $remote_addr;
        proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Three-layer explanation:

- **`listen 10.20.0.10:8443 ssl;`:** Nginx binds the socket only on that private address, if assigned to the machine. This is a listener-level barrier, distinct from `server_name`.
- **Firewall/VPN:** only open paths to the private IP/port from trusted sources. `allow`/`deny` in Nginx inspects **the IP Nginx observes**; behind an intermediate proxy/load balancer, this IP can be the proxy's IP rather than the end client's IP.
- **`auth_basic`:** requires a valid password; `admin.htpasswd` must exist and be readable by Nginx. With `satisfy all;`, both IP restriction and authentication must succeed.

HTTP Basic sends credentials decodable from a header, so only use it over trusted HTTPS. In production systems, use SSO/OIDC, mTLS, or administrative authentication appropriate to your infrastructure and access policy. Authentication at Nginx does not replace granular authorization at the backend.

**Note:** the example protects only `location /` per the config above. If adding new `location` blocks (such as `/api/` or `/debug/`), verify their access controls accordingly. A more specific `location` with its own rules can inadvertently override intended protections if config structure is inconsistent.

### Internal DNS and certificates

`admin.int.example.net` should resolve via private DNS or VPN name distribution to `10.20.0.10`. The TLS certificate must still cover the hostname in SAN, even with an internal CA; clients must trust that CA.

Do not reuse a certificate issued "for the public IP" to serve `admin.int.example.net` if its SAN lacks that name. Conversely, having a valid certificate **does not prove** the client is authorized to access the admin interface.

If the organization has only a public IP on the machine and no genuine private address, change the architecture: VPN/zero-trust ingress, bastion, private load balancer, or source-restricted firewall. Never move an internal listener onto `listen 8443;` and rely on `server_name` thinking it is secure.

## 8. Configuring the testing virtual host: loopback-only listening

A test endpoint confirms Nginx is running, verifies routing to a backend, or tests config changes directly on the host. It must not accidentally become an auth bypass or leak diagnostic information.

```nginx
server {
    listen 127.0.0.1:18080;
    server_name test.local;

    access_log /var/log/nginx/test-access.log;
    error_log  /var/log/nginx/test-error.log warn;

    # Minimal test endpoint, disclosing no version/secrets.
    location = /_health {
        access_log off;
        default_type text/plain;
        return 200 "ok\n";
    }

    # Backend test path reachable only via loopback.
    location / {
        proxy_pass http://127.0.0.1:3002;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Key points:

- `127.0.0.1` is the loopback address **of the network namespace where Nginx runs**. Do not use `listen 18080;` if the goal is loopback-only.
- `/_health` responds directly from Nginx, proving Nginx can handle requests on this listener; **it does not prove backend 3002 is healthy**.
- `location /` passes through to backend 3002, letting you test the reverse proxy path. If you want a backend healthcheck, design a separate endpoint with clear semantics.
- `test.local` is just a name for virtual host selection; no public DNS record is needed.

### Distinguishing host loopback from container loopback

In Docker, `127.0.0.1:18080` inside a container is **the container's** loopback, not the host machine's loopback. Docker's `127.0.0.1:18080:18080` mapping publishes to local host ports, yet the listener inside the container must be compatible with Docker's NAT/port forwarding. Hence the example above assumes Nginx running directly on the host.

When running Nginx in a container, to expose a test endpoint only to the host, Nginx can listen on an appropriate container interface, publish the port **only on the host's `127.0.0.1`**, and apply matching network policies. Verify empirically because bridge networking, host networking, and orchestrators behave differently.

### When should a separate test host be used?

Some apps need to test a new release by hostname/route before switching public DNS. You can put `preview.example.test` on a private network or loopback, separate the staging backend, and configure dedicated logs. The same rules still apply: do not treat an obscure hostname as making staging safe if exposed publicly, and keep real data/secrets out of test pages.

## 9. Practice testing each virtual host with curl

The commands below use exact hostnames to verify routing. Run only in authorized environments; replace addresses and CA paths with real system values.

### 9.1 Testing the public host

Check DNS:

```bash
dig +short app.example.com A
dig +short app.example.com AAAA
```

If DNS is not yet pointed properly but you know the HTTPS ingress IP, test with:

```bash
curl -Iv --resolve app.example.com:443:203.0.113.10 \
  https://app.example.com/
```

`--resolve` lets you connect to the specified IP while keeping `app.example.com` in the URL to verify TLS/SNI certificate and HTTP Host. `203.0.113.10` is an illustrative IP; do not use it as a live service IP.

If the system uses a load balancer/CDN, the IP in `--resolve` must be **the architecture's entry endpoint**, not a backend IP by default.

Verify HTTP redirect:

```bash
curl -I http://app.example.com/
```

Expect `301` redirecting to HTTPS when port 80 is open and the request matches the hostname. If the client cannot reach port 80, no redirect is received even with `return 301` in Nginx.

### 9.2 Testing the internal host from VPN/private network

From a machine on a network with a route to `10.20.0.10:8443`:

```bash
curl -Iv \
  --resolve admin.int.example.net:8443:10.20.0.10 \
  https://admin.int.example.net:8443/
```

If the certificate is issued by an internal CA not yet trusted by the OS, pass `--cacert` with the appropriate CA file:

```bash
curl -Iv \
  --cacert /path/to/internal-ca.pem \
  --resolve admin.int.example.net:8443:10.20.0.10 \
  https://admin.int.example.net:8443/
```

If network access is permitted but credentials are not provided, the request can receive `401 Unauthorized` from HTTP Basic; this signals **the network/TLS layer worked and the auth layer is enforcing**, not a backend failure.

To test authentication policies, only use authorized lab accounts. Avoid placing real passwords directly in commands saved to shell history, logs, or shared docs.

Testing **from a network outside the VPN/private route** must show inability to establish a connection to `10.20.0.10:8443` or firewall blocking. If the admin interface opens from the Internet, even behind a password prompt, revisit network isolation requirements before considering deployment complete.

### 9.3 Testing the test host on the Nginx machine itself

```bash
curl -i \
  --resolve test.local:18080:127.0.0.1 \
  http://test.local:18080/_health

curl -i \
  --resolve test.local:18080:127.0.0.1 \
  http://test.local:18080/
```

The first request should return `200` and body `ok` if Nginx is configured properly. The second depends on backend 3002.

Inspect listeners on the machine:

```bash
sudo ss -lntp | grep -E ':(80|443|8443|18080)\b'
```

Expected:

- 80/443 listening on addresses designated for public.
- 8443 only on private IP `10.20.0.10`.
- 18080 only on `127.0.0.1`.

Do not rely solely on `ss`: combine with firewall inspection and connection tests from external networks to confirm true isolation.

### 9.4 Do not confuse testing HTTP Host with HTTPS SNI

A test such as:

```bash
curl -k -H 'Host: admin.int.example.net' https://203.0.113.10/
```

is **not** a complete test for the admin TLS vhost: depending on URL/IP usage, the client may not send the corresponding SNI; `-k` also skips certificate checks. This easily masks misconfigurations and fails to test how real users connect.

Prefer real-hostname URLs with `--resolve` and proper CA, then observe HTTP status, certificate subject/SAN, routing, and logs.

## 10. Verifying boundaries with a test matrix

A test matrix avoids cases where "the page still opens" yet violates access scope:

| Connection source | Target | Expected result | Why |
| --- | --- | --- | --- |
| Internet | `app.example.com:443` | Valid HTTPS response | Public permitted |
| Internet | `10.20.0.10:8443` | No route to private IP or blocked | Private listener + network/VPN |
| Internet | Public IP port 8443 | Blocked or no listener | Admin not published publicly |
| VPN/admin network | `admin.int.example.net:8443` | Valid TLS, then auth/permissions | Only authorized network and user enter |
| VPN without credentials | Admin host | `401` or policy rejection | Auth independent of network |
| On Nginx host itself | `127.0.0.1:18080/_health` | `200 ok` | Local test works |
| External machine | Nginx IP port 18080 | Cannot connect | Loopback-bound only |
| Any source to public | Unconfigured hostname | Rejected or hits intentional default site | Explicit default server |

**Testing from multiple locations** is mandatory to prove private/test scopes are not exposed. A single `curl` run on the Nginx machine cannot replace tests from the Internet or from a VPN client.

If using an external reverse proxy layer, test through both public and real private paths; testing Nginx directly may miss a misconfigured route on the load balancer.

## 11. Separating logging, caching, rate limiting, and permissions

Separating listeners and backends is not enough to prevent operational data leaks. Policies must be set per host.

### Logging

Separate `access_log` files track whether requests hit the right host:

```nginx
# Placed inside each respective server:
access_log /var/log/nginx/app-access.log;
access_log /var/log/nginx/admin-access.log;
access_log /var/log/nginx/test-access.log;
```

In real deployments, each line appears only in its respective context; the example shows three options to compare—do not put all three `access_log` lines in one `server`.

- For public hosts, record status, processing time, upstream, and diagnostic details.
- For admin hosts, log adequately to investigate unauthorized access without indiscriminately recording cookies, passwords, tokens, or sensitive data.
- For test hosts, access logging can be disabled on `/_health` to cut noise while keeping critical error visibility.

Use `$server_name`, `$host`, and `$server_port` in logs to distinguish **the actual handling virtual host** from client-supplied hostnames; never treat `$host` alone as proof of right vhost selection or authenticated source.

### Caching and sensitive data

Public hosts can apply `proxy_cache` to images and public content. Internal hosts may serve personal dashboards, sessions, and admin data; never use shared cache keys lacking auth context for such responses.

Example policy avoiding caching responses with cookies/tokens:

```nginx
# Only part of a policy for a caching-enabled location.
proxy_cache_bypass $http_authorization $http_cookie;
proxy_no_cache    $http_authorization $http_cookie;
```

These two directives do not automatically make an entire app safe to cache; evaluate upstream headers, keys, routes, user permissions, and data volatility.

### Rate limiting

Public hosts typically need request rate limits per IP or trusted identifier to protect backends. Admin hosts may need stricter policies combining authentication/mTLS and session controls. Test hosts may only need loopback restriction.

```nginx
# In http context:
limit_req_zone $binary_remote_addr zone=public_per_ip:10m rate=20r/s;

# In public server location:
limit_req zone=public_per_ip burst=40 nodelay;
limit_req_status 429;
```

Do not copy public `limit_req_zone` and rules across all hosts without considering VPN traffic aggregated behind one NAT IP. If all staff appear under one IP, limiting by `$binary_remote_addr` can cause false blocks.

### Reverse proxy headers and client identity

Across multiple proxy layers, backends may use `X-Forwarded-For` or `X-Forwarded-Proto`. Trust original IP/protocol info only from clearly identified and trusted proxies. Otherwise, clients can forge headers impersonating internal users.

To enforce access controls on real client IPs behind a load balancer, configure `set_real_ip_from`, `real_ip_header`, and the proxy chain accurately; **never set `set_real_ip_from 0.0.0.0/0;`** as a quick fix for a log or ACL issue.

## 12. Multi-tier and container deployment scenarios

### Public ingress in front of Nginx

```text
Internet -> CDN/LB :443 -> Nginx public listener -> app backend
                            |
VPN ----> private LB/VPN -> Nginx internal listener -> admin backend
Operator local ---------> Nginx loopback listener -> test backend
```

With a CDN/load balancer, public DNS may point to the LB while Nginx owns only private IPs behind it. Therefore, `listen` addresses must reflect **Nginx's destination addresses**, while the LB's firewall enforces entry restrictions.

If the LB exposes only the public host yet accidentally configures a route to the admin backend, having `server_name admin.int.example.net` and private DNS on Nginx is insufficient. Control rules across LB, Nginx, and backend.

### Nginx inside containers

In Docker Compose or Kubernetes, a container's `127.0.0.1` is loopback inside its namespace, while backend services are typically reached via service DNS (e.g., `http://api:3000`). Binding Nginx to private IP `10.20.0.10` is meaningful only if that IP exists **in the namespace Nginx uses**.

With containers, scope separation usually combines:

- Ingress/published ports dedicated only to public hosts.
- Internal services and network policies permitting only trusted sources.
- Test/metrics endpoints excluded from public ingress; use controlled port-forward or operator-only access methods.
- Authentication and authorization in the admin application/identity provider.

**Do not assume three `server` blocks in one file create three separate networks.** Network isolation is determined by networking layers and how services are exposed.

## 13. Diagnosing common errors

| Symptom | Possible cause | How to verify |
| --- | --- | --- |
| Accessing public IP shows admin content | Admin listener/vhost accidentally on public port, wrong LB route, or wrong default server | `nginx -T`, `ss -lntp`, ingress routes, test `Host`/SNI |
| `admin.int.example.net` fails to resolve | Private/VPN DNS unconfigured or client uses public DNS | `dig` from VPN client, `curl --resolve` |
| `curl` from VPN times out to 8443 | VPN route, firewall, or Nginx did not bind private IP | `ip addr`, `ss -lntp`, firewall, TCP test |
| `nginx -t` reports `bind() ... cannot assign requested address` | Address in `listen` not present on host/namespace | Check actual IPs, NAT/container networking |
| Admin returns `401` | Unauthenticated or wrong Basic Auth credentials | Check `auth_basic`, htpasswd file, safe logs |
| Admin returns `403` | IP ACL denied or app permission denied | Check `allow`/`deny`, IP observed by Nginx, logs |
| HTTPS displays another host's certificate | Wrong SNI, default TLS server, DNS/IP, or cert config | `curl -Iv --resolve ...`, SAN, chain, cert files |
| Test host reachable from Internet | Listener uses wildcard, port published, or firewall misopened | `ss`, port mapping, test from external network |
| `/_health` returns `200` yet backend is broken | Endpoint tests only Nginx, does not call backend | Call proxied route, observe `502`/`504` and backend |
| `404` despite matching `server_name` | Request enters different `location`, URI rewrite, missing backend route | `nginx -T`, access log, `location`/`proxy_pass` |
| `502 Bad Gateway` on one host | Target backend wrong IP/port/protocol or stopped | `proxy_pass`, logs, curl to backend from Nginx environment |
| Config edited yet old host still served | Nginx not validly reloaded, different included file, stale LB route | `nginx -t`, `nginx -T`, reload, check ingress path |

A helpful troubleshooting order is: **DNS → IP/port/route → TLS/SNI → virtual host/Host → ACL/auth → location → upstream → application**. Conclude each step only with a test suited to that exact layer.

### Configuration verification commands

```bash
sudo nginx -t
sudo nginx -T
sudo ss -lntp
```

Only reload via service manager after config validation passes:

```bash
sudo systemctl reload nginx
```

`nginx -T` can print internal paths and sensitive config values; store output per governance policies rather than posting publicly.

## 14. Pre-production checklist

A deployment is properly separated when it simultaneously meets:

1. **Public:** public domains reach the right IP/ingress; HTTPS has valid certificates; requests reach the public backend; unmatched hosts follow policy.
2. **Internal:** accessible only via approved network/VPN; listener binds the private IP, firewall restricts sources; admin auth and authorization work; internal certs are trusted by clients.
3. **Test:** test listener opened only to required scope; no public secret/debug endpoints; clear logging and test endpoints.
4. **Backends:** not directly open to Internet if meant to be Nginx-proxied; each host points to the right backend/port/protocol.
5. **TLS and Host:** tested with real-hostname URLs and `--resolve` as needed; certificate/SNI and HTTP routing verified separately.
6. **Monitoring:** separate logs identify wrong-host requests, upstream failures, ACL denials, and rejected connections.
7. **Multi-source testing:** at least one Internet client, one VPN client, and one check directly on the Nginx host to verify network boundaries.

Never treat "page works from internal machine" as deployment completion. Always test cases that **ought to be denied access**.

## 15. Practice exercises and check questions

**Exercise 1 — Reading listeners.** An Nginx has two configs:

```nginx
server { listen 8080; server_name internal.example.test; }
server { listen 127.0.0.1:18080; server_name test.local; }
```

Which design risks external network access if the firewall allows it? Why?

*Suggested answer:* `listen 8080;` normally opens an IPv4 wildcard and can accept connections on the machine's network interfaces. `listen 127.0.0.1:18080;` is restricted to loopback in that namespace.

**Exercise 2 — Is DNS a firewall?** Admin only has a private DNS record, yet Nginx listens on `0.0.0.0:8443` with firewall opening 8443 from the Internet. Is admin protected by private DNS?

*Suggested answer:* No. Clients can still connect to the public IP and supply host/SNI themselves; block at network/ingress and enforce authentication.

**Exercise 3 — SNI and Host.** On one IP, `app.example.com` and `docs.example.com` use two certificates. Is changing only the `Host` header when calling an IP-based HTTPS URL enough to check `docs.example.com`'s certificate?

*Suggested answer:* No. TLS SNI is sent before HTTP Host. Use `https://docs.example.com/` with `--resolve docs.example.com:443:<IP>` to preserve SNI/Host and validate the certificate.

**Exercise 4 — HTTP 401 from VPN.** A client reaches `admin.int.example.net:8443` with a valid certificate, yet Nginx returns 401. Is this a routing/TLS bug?

*Suggested answer:* Not necessarily. 401 can be the expected result when `auth_basic` requires authentication; check credentials and logs.

**Exercise 5 — Healthcheck.** `/_health` returns `200 ok` via `return 200`. Does this prove backend 3002 is healthy?

*Suggested answer:* No. This only tests the Nginx layer. Design a separate backend check and clarify what it verifies.

**Exercise 6 — Container namespaces.** Nginx runs in one container, backend in another. `proxy_pass http://127.0.0.1:3000;` fails to connect. Common cause?

*Suggested answer:* Loopback belongs to the Nginx container itself. Call the backend via service DNS and port on a shared network, or intentionally configure host networking.

**Exercise 7 — Reviewing permissions.** An internal server blocks unknown IPs and requires a password in `location /`, then someone adds `location /debug/` with `return 200`. What must be verified?

*Suggested answer:* Do auth/ACL rules apply to `/debug/`, or does the new location bypass them? Check inheritance, protection rules at server or per-location levels, and ensure debug reveals no sensitive data.

## 16. Conclusion

Separating public, internal, and testing virtual hosts begins by **distinguishing host names from network scope**. `server_name` helps Nginx choose HTTP processing; `listen` decides the receiving socket; DNS helps clients find addresses; TLS secures connections and selects certificates; firewall/VPN together with authentication create real access boundaries.

One system can host three `server` blocks in the same Nginx, yet each `server` must clearly define **who may connect**, **via which IP/port**, **which domain and certificate**, **which location rules handle it**, and **which backend receives the request**. Designing and testing around these questions prevents leaking internal dashboards, test endpoints, and admin data as a reverse proxy system grows.

### Official references

- [NGINX — How nginx processes a request](https://nginx.org/en/docs/http/request_processing.html): default server selection, hostname, and virtual hosts.
- [NGINX — Server names](https://nginx.org/en/docs/http/server_names.html): `server_name` syntax and matching order.
- [NGINX — Configuring HTTPS servers](https://nginx.org/en/docs/http/configuring_https_servers.html): TLS, SNI, and certificates.
- [NGINX — Core HTTP module](https://nginx.org/en/docs/http/ngx_http_core_module.html): `listen`, `location`, `return`.
- [NGINX — Access module](https://nginx.org/en/docs/http/ngx_http_access_module.html): `allow` and `deny`.
- [NGINX — Auth basic module](https://nginx.org/en/docs/http/ngx_http_auth_basic_module.html): protecting routes with HTTP Basic.
