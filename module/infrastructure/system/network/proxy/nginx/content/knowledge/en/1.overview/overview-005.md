# Relationship Between Nginx and DNS, HTTP, TLS, and Firewalls

When a user visits `https://app.example.com`, Nginx does not work alone. DNS helps the browser find the destination address; the network and firewall determine whether the connection can reach the server; TLS protects the HTTPS session; HTTP carries requests and responses; and Nginx receives the request, selects a virtual host, processes it by `location`, and may forward it to a backend application.

Understanding the boundary of each component is the foundation for configuring Nginx as a **web server** or **reverse proxy**, as well as for finding the true root cause when encountering access, certificate, routing, or backend errors.

## 1. Where Does Nginx Sit in a Request's Journey?

Consider an application running at `127.0.0.1:3000` on a Linux server. Users access the application via the domain `app.example.com`:

```text
User opens https://app.example.com/
               |
               | (1) DNS lookup: app.example.com -> IP address
               v
      Public IP / load balancer IP
               |
               | (2) TCP connection to port 443
               |     Does firewall / security group allow or block?
               v
        Nginx listening on :443
               |
               | (3) TLS handshake, select certificate by SNI
               | (4) Read HTTP request, select server/location
               v
       reverse proxy / web server
               |
               | (5) proxy_pass to 127.0.0.1:3000
               v
          Backend application
               |
               +---- HTTP response ----> Nginx ----> Browser
```

The diagram shows the case where Nginx receives HTTPS directly. If the system has a CDN or load balancer in front, DNS may point to that intermediate layer; the TLS process and firewall rules will depend on where connections are terminated.

Key distinctions:

- **DNS** answers "which address?", usually via `A` (IPv4), `AAAA` (IPv6), or `CNAME` chains. DNS does not define `location` blocks in Nginx.
- **TCP and firewalls** determine "can the connection reach the service port?".
- **TLS** answers "does the remote end have a valid certificate and is the transport encrypted?".
- **HTTP** carries the host name, method, path, headers, and request body.
- **Nginx** uses configuration to decide how to serve static files, redirect, restrict access, log, cache, or forward to one or more upstreams.

The key point: one component working properly does not guarantee the whole chain works properly. Properly resolved DNS can still hit a firewall blocking port 443; valid TLS can still return `502 Bad Gateway` if the backend is unavailable.

## 2. Relationship Between DNS and Nginx

### DNS Brings the Client to an IP; Nginx Handles Requests at That IP

Suppose the administrator sets up:

| Component | Illustrative value | Meaning |
| --- | --- | --- |
| DNS record | `app.example.com A 203.0.113.10` | Returns the target machine's public IPv4 address |
| Optional DNS record | `app.example.com AAAA 2001:db8::10` | Returns IPv6 if the server actually has IPv6 connectivity |
| Nginx `listen` | `443 ssl` | Accepts HTTPS connections on TCP port 443 |
| Nginx `server_name` | `app.example.com` | Selects virtual host configuration by domain name |
| Application | `127.0.0.1:3000` | Internal service forwarded to by Nginx |

`203.0.113.10` and `2001:db8::10` are documentation-only addresses; they must be replaced with real addresses upon deployment.

DNS **does not decide ports 80/443**, does not issue TLS certificates, does not choose `location /api/`, and does not automatically open firewalls. The port is determined by the URL or default protocol: HTTP typically uses 80, HTTPS typically uses 443.

Multiple domains can point to one IP. In that case, Nginx uses `server_name` and the domain name in the request to serve different virtual hosts:

```nginx
# Two illustrative server blocks both listening on port 80.
server {
    listen 80;
    server_name app.example.com;
    location / { return 200 "App host\n"; }
}

server {
    listen 80;
    server_name docs.example.com;
    location / { return 200 "Docs host\n"; }
}
```

With HTTP/1.1, the hostname is usually in the `Host` header; with HTTP/2, the corresponding information is the `:authority` pseudo-header. If no configuration matches, Nginx uses the `default_server` for that address/port pair, or the default server chosen by configuration order.

### Client DNS and Upstream DNS Are Two Separate Matters

Clients must resolve `app.example.com` to reach Nginx. Conversely, Nginx sometimes has to resolve **backend names** if `proxy_pass` or `upstream` configurations use hostnames instead of IPs. Lookup rules and when backend IPs are refreshed depend on the Nginx configuration style; do not assume every request re-queries DNS.

A DNS record's TTL affects how long resolvers can cache the result. When changing an IP, some clients may continue using the old result until the cache expires. Therefore, check both which IP DNS returns and the service on both old and new IPs during cutovers.

## 3. Relationship Between HTTP and Nginx

Nginx is an HTTP server: it reads requests, selects handling configuration, and sends HTTP responses. In its reverse-proxy role, Nginx sits between the client and the backend; the client only needs to know Nginx's address and does not need to connect directly to the application's internal port.

An HTTP request can be pictured as follows:

```http
GET /api/orders?id=42 HTTP/1.1
Host: app.example.com
Accept: application/json
```

Conceptually, Nginx will:

1. Select the `server` group listening on the address/port that accepted the connection; combine with the hostname to pick the virtual host.
2. Evaluate appropriate `location` rules for the URI; precedence among prefixes and regexes depends on `location` syntax.
3. Execute the corresponding action: `return`, `root`/`try_files`, `proxy_pass`, `grpc_pass`, access restrictions, etc.
4. Return a response directly or receive a response from the upstream and send it back to the client.

For example, `location /static/` can read files from disk, while `location /api/` forwards to an application. A reverse-proxy configuration can also declare multiple backend machines in `upstream` to share load. These mechanisms belong to Nginx's HTTP-processing layer; DNS has no awareness of whether a request accesses `/static/logo.svg` or `/api/orders`.

By default, backends typically see Nginx's IP address as the connecting peer; headers like `X-Forwarded-For` and `X-Forwarded-Proto` help convey context from the original request. Backends should only trust headers controlled by trusted reverse proxies, avoiding trusting client-spoofed values as grounds for authentication or authorization.

## 4. Relationship Between TLS/HTTPS and Nginx

**HTTPS is HTTP transported over a connection protected by TLS.** In common deployments, the browser opens a TCP connection to port 443 and performs the TLS handshake **before** sending the HTTP request. Nginx needs a certificate matching the domain and its corresponding private key to serve HTTPS.

### SNI, Certificates, and `Host` Are Not the Same Thing

During the TLS handshake, the browser typically sends **SNI** (Server Name Indication), such as `app.example.com`, so Nginx knows which TLS configuration/certificate to select when multiple websites share an IP/port. After the TLS connection is established, the HTTP request carries `Host` or `:authority`, used for routing at the HTTP layer.

Because of this order, **changing `Host` in a request cannot fix a certificate selection error that happened in the earlier TLS step**. The certificate must be valid, have a valid trust chain, and cover the domain via Subject Alternative Name (SAN). Errors can stem from DNS pointing to the wrong IP, SNI mismatch, an expired certificate, or a missing intermediate certificate.

A TLS certificate is not created simply by adding `listen 443 ssl`. Before enabling HTTPS configuration, the certificate and private key must exist at the declared paths; certificates are typically issued and renewed by a CA through ACME workflows or an organization's certificate management system.

### Where Does TLS Terminate?

```text
(A) TLS termination at Nginx
Client === HTTPS/TLS ===> Nginx ---- HTTP ----> Backend
              encrypted       internal network per design

(B) Encrypted onward to upstream
Client === HTTPS/TLS ===> Nginx === HTTPS/TLS ===> Backend

(C) With CDN or load balancer in front
Client == HTTPS ==> CDN/LB == HTTP or HTTPS ==> Nginx ==> Backend
```

In (A), the **client → Nginx** connection is encrypted while the **Nginx → backend** connection can be plain HTTP. That is a common choice when the backend listens only on loopback on the same machine. If traversing an untrusted network or when inter-host protection is required, consider HTTPS to the upstream and configure upstream certificate verification (`proxy_ssl_verify`, trusted CA, and SNI when needed).

Redirecting HTTP to HTTPS using code `301` or `308` moves users to the secure address; the redirect only occurs **after the client connects to port 80**. If a firewall blocks port 80, HTTP clients will not receive the redirect. Some ACME validation methods, such as HTTP-01, also require traffic to reach port 80 or an appropriate challenge handler.

HSTS should only be enabled after HTTPS and the related domain scope are operating stably, because browsers will remember the requirement to use HTTPS for the configured duration.

## 5. Relationship Between Firewalls and Nginx

Nginx can only handle connections that reach a socket it is listening on. A TCP flow from the Internet may pass through routers/NAT, a load balancer, a cloud provider firewall, and an OS firewall before reaching the Nginx process.

| Connection flow | Common port/protocol | Typical policy |
| --- | --- | --- |
| Client → Nginx (HTTP/redirect) | TCP 80 | Allow if serving HTTP, redirects, or ACME HTTP-01 |
| Client → Nginx (HTTPS) | TCP 443 | Allow if serving HTTPS |
| Nginx → same-host backend | TCP 3000 on `127.0.0.1` | Local only; do not expose publicly |
| Nginx → remote backend | Designated backend port | Allow only from Nginx to backend over private network |
| Nginx/host → DNS resolver | UDP/TCP 53 when needed | Allow per DNS policy and resolver configuration |
| Client → Nginx with HTTP/3 enabled | UDP 443 | Only needed if actually deploying QUIC/HTTP/3 |

For TCP 80/443, all of these must hold simultaneously: matching `listen` config, the Nginx process is actually running, the address is routed to the host, and **every relevant network control layer** allows the connection. When an `AAAA` record exists, test the IPv6 path and IPv6 filters separately; a site can work over IPv4 yet fail over IPv6.

Network firewalls differ from Nginx's `allow`/`deny`, authentication, or `limit_req` mechanisms:

- Network firewalls filter packets/connection flows by address, port, and protocol; a connection can be dropped or rejected before Nginx ever receives a request.
- Nginx can **receive** the request and actively return `403`, `401`, `429`, or another status depending on configuration.
- `502` and `504` usually appear when Nginx has already received the request but hits an issue talking to the upstream; they do not automatically mean an inbound firewall is blocking the client.

If a backend only serves Nginx on the same machine, binding the application to `127.0.0.1:3000` is a useful way to reduce exposure surface. In container, Kubernetes, or multi-host environments, loopback addresses differ per namespace/machine; use the proper backend network address and apply corresponding restriction policies.

## 6. Minimal Configuration Example: DNS → HTTPS → Reverse Proxy

Suppose `app.example.com` is deployed under these conditions:

- DNS `A` points to the real public IPv4 of the Nginx host; if `AAAA` exists, IPv6 must also work.
- Network and host firewalls allow TCP 80, 443; Nginx can bind those ports.
- Backend serves HTTP on `127.0.0.1:3000`.
- Valid certificates already exist at the configured paths below.

Example of two `server` blocks placed inside the `http` context of Nginx configuration:

```nginx
# HTTP: redirect to canonical HTTPS domain.
server {
    listen 80;
    server_name app.example.com;

    return 301 https://app.example.com$request_uri;
}

# HTTPS: terminate TLS and forward to backend.
server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /etc/letsencrypt/live/app.example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/app.example.com/privkey.pem;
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

Meaning along the path:

1. DNS directs the client to the Nginx host's IP address.
2. Port 80 receives HTTP and returns a redirect to `https://app.example.com/...`.
3. Port 443 receives HTTPS; Nginx presents the certificate matching SNI, decrypts TLS, and reads the HTTP request.
4. `server_name app.example.com` and `location /` route the request.
5. `proxy_pass` forwards the request to the backend; `X-Forwarded-Proto` lets the backend know the client used HTTPS externally, if the application is configured to trust the reverse proxy.
6. Nginx receives the response from the backend, writes access/error logs as applicable, and sends the response back to the client over the TLS connection.

**Limitations of the example:** The configuration above assumes Nginx receives connections directly from the Internet and uses only HTTP/1.1 when talking to the backend. It does not yet include dedicated settings for WebSocket, gRPC, caching, load balancing, or sitting behind a CDN/load balancer. Those features must be additionally designed according to the application and infrastructure.

If the server has working IPv6 and DNS publishes `AAAA`, you can add `listen [::]:80;` and `listen [::]:443 ssl;` in the respective blocks, and open the right ports in the IPv6 firewall. Do not publish `AAAA` when infrastructure cannot yet handle that path.

**About configuration placement:** On some distributions, site files live in `sites-available` and are linked into `sites-enabled`; on others, `conf.d` may be used. What matters is that `server` blocks reside inside the `http` context loaded by Nginx. Certificate paths follow Let's Encrypt conventions as an illustration and must be changed if the environment stores them elsewhere.

### From One Backend to Multiple Backends

Nginx can use `upstream` to group targets and distribute load. The `upstream` block is also declared in the `http` context:

```nginx
upstream app_backend {
    server 127.0.0.1:3000;
    server 127.0.0.1:3001;
}

# Inside location / of the HTTPS server:
# proxy_pass http://app_backend;
```

In this example, both backends must actually be running and returning compatible responses. Load balancing does not fix public DNS failures, TLS certificates on port 443, or inbound firewalls: those occur before Nginx chooses a backend.

## 7. Layer-by-Layer Testing to Isolate Errors

Tests should be performed at each boundary, starting from the client side and progressing toward the backend. The following commands are illustrative for Linux; `nslookup` can replace `dig` on systems without `dig` installed.

| Layer to check | Command or action | What to verify |
| --- | --- | --- |
| Public DNS | `dig +short app.example.com A` and `dig +short app.example.com AAAA` | Returned IP matches expected address; if IPv6 exists, IPv6 path works |
| Same-host backend | `curl -I http://127.0.0.1:3000/` | Application responds, or gives enough HTTP response to confirm the service exists |
| Nginx ports on server | `sudo ss -lntp` | Sockets listening on TCP 80/443 on the right addresses |
| Config syntax | `sudo nginx -t` | Configuration and certificate paths are accepted by Nginx |
| HTTP and redirect | `curl -I http://app.example.com/` | Port 80 is reachable and returns the expected redirect |
| Live HTTPS | `curl -Iv https://app.example.com/` | TLS is valid, host matches, and HTTP response is received |
| TLS/SNI handshake | `openssl s_client -connect app.example.com:443 -servername app.example.com -verify_return_error` | Inspect certificate, trust chain, and handshake errors |
| Nginx logs | `sudo tail -n 100 /var/log/nginx/app-error.log` | Find matching messages when errors occur |

To test **a specific IP** directly while keeping the domain name for SNI and HTTP Host checks, use:

```bash
curl -Iv --resolve app.example.com:443:203.0.113.10 https://app.example.com/
```

The command above forces requests for `app.example.com:443` to the illustrative IP, helping separate DNS issues from server-side issues. Replace `203.0.113.10` with the IP under test. Do not use `-k` in standard certificate checks, as it skips certificate validation and can mask real errors.

After configuration changes, the standard workflow is to validate first and then apply:

```bash
sudo nginx -t
sudo systemctl reload nginx
```

`reload` should only run when `nginx -t` succeeds. Firewall, DNS, or certificate-issuance changes have their own workflows and cannot be replaced by reloading Nginx.

### Common Error Matrix

| Symptom | First suspected layer | Verification direction |
| --- | --- | --- |
| `NXDOMAIN` or domain fails to resolve | DNS | Records, zone, nameservers, TTL, and client resolver |
| Hits wrong machine or shows another website | DNS / virtual host | Public IP, `server_name`, `default_server`, and `Host` |
| TCP timeout to 443 | Network / firewall / route | Security group, host firewall, IPv4/IPv6, NAT, and external connectivity |
| `Connection refused` | TCP / process | Is Nginx running and `listen`ing on the right address/port; is a device rejecting? |
| Browser reports invalid certificate | TLS | SNI, SAN, certificate expiry, CA chain, and destination IP |
| HTTP ↔ HTTPS redirect loop | HTTP / proxy headers | Do multiple proxy layers recognize the original protocol and `X-Forwarded-Proto`? |
| `404 Not Found` | Nginx location / backend route | `server_name`, `location`, URI, and application routes |
| `403 Forbidden` | HTTP / access permissions | Nginx rules, file read permissions, backend policy |
| `502 Bad Gateway` | Nginx → upstream | Is backend running, right IP/port, right protocol, and `connect() failed` in logs? |
| `504 Gateway Timeout` | Nginx → upstream | Slow backend, timeouts, blocked Nginx-to-upstream link, or lost response |

Some errors have multiple causes; the matrix gives the **first checkpoint**, not a definitive conclusion. For example, `502` can result from a stopped backend, Nginx misconfigured for HTTPS/HTTP to the upstream, or a TLS error connecting to the upstream; read logs to tell them apart.

If the client cannot establish a connection to Nginx, the access log usually has no matching line. If the access log has the request and an HTTP error code, tracing should start at Nginx configuration and backend connectivity. This is a useful isolation signal, even though logs can be relocated or disabled by configuration.

## 8. Cases with Additional Network Layers

### Nginx Behind a CDN or Load Balancer

Here public DNS may return the CDN/load balancer's address instead of Nginx's address. Clarify:

- Whether TLS terminates at the CDN/load balancer, at Nginx, or at both hops.
- Whether Nginx's firewall allows traffic from the intermediary layer while restricting direct access if needed.
- Which trusted mechanism forwards client IP and original protocol (e.g., `X-Forwarded-For`, `X-Forwarded-Proto`, or PROXY protocol if both ends support it).
- Whether Nginx configures `set_real_ip_from` for the exact trusted proxy ranges before using the forwarded IP for logging, rate limiting, or access control.

Never unconditionally trust an `X-Forwarded-For` header sent by an arbitrary client. If an external proxy does not strip/sanitize headers or Nginx allows direct access, IP information can be spoofed.

### WebSocket, gRPC, and HTTP/3

The foundational relationship between DNS, network path, TLS, and Nginx remains the same, yet upper protocols require matching configuration:

- **WebSocket:** the initial connection uses HTTP Upgrade; a typical reverse proxy must handle `Upgrade`/`Connection` headers and suitable timeouts.
- **gRPC:** typically uses HTTP/2 and `grpc_pass`; do not treat it like plain HTTP/1.1 via `proxy_pass`.
- **HTTP/3:** uses QUIC over **UDP**, typically port 443; requires HTTP/3 support in Nginx, certificates, and a UDP 443 firewall rule alongside existing TCP ports.

These extensions demonstrate that opening the right port alone is not enough: the protocol between Nginx and the backend must match how the application exchanges data.

## 9. Self-Check Exercises

**Scenario 1:** DNS for `app.example.com` points to the right IP, `curl -I http://127.0.0.1:3000` on the server returns `200`, yet external Internet users time out accessing HTTPS. Should you edit `proxy_pass` first?

**Hint:** Not yet. Check external TCP 443 connectivity, firewall/security group, NAT, `listen` state, and, if applicable, the IPv6 path. Requests may not even be reaching Nginx or the backend.

**Scenario 2:** `curl --resolve app.example.com:443:203.0.113.10 https://app.example.com/` works with a valid certificate, but normal access hits a different machine. Which component should you inspect first?

**Hint:** Public DNS, DNS caches, `A`/`AAAA` records, and CDN/load balancer layers. The `--resolve` test shows the path to that specific IP works.

**Scenario 3:** Nginx serves HTTPS normally for static pages, but API requests return `502`. Is the TLS certificate the most likely cause?

**Hint:** Unlikely, because the client already passed TLS to receive an HTTP response from Nginx. Check the backend port, upstream protocol, `proxy_pass` address, and `error_log`.

**Scenario 4:** Users receive the certificate for `docs.example.com` when accessing `app.example.com` on the same IP. Which two domain-name pieces of information must be distinguished?

**Hint:** Check SNI during the TLS handshake and `Host`/`:authority` in HTTP. The certificate is chosen before Nginx reads the HTTP request content.

## 10. Deployment Takeaways

A healthy public Nginx system requires **DNS resolving to the right connection endpoint**, **network paths and firewalls permitting the corresponding protocols/ports**, **TLS presenting a valid certificate** if using HTTPS, **Nginx selecting the right virtual host and `location`**, and **the backend returning a response over the configured connection**. When incidents occur, verifying those boundaries one by one is far more effective than changing multiple settings at once.

This lesson focused on the relationships between layers. As you continue learning virtual hosts, upstreams, load balancing, TLS, caching, WebSocket, gRPC, access control, and logging, always identify **which layer is handling the request** and **which layer might block or transform it** before it reaches the application.
