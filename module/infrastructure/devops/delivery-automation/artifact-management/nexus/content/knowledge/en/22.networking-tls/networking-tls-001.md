# Placing Nexus Behind a Reverse Proxy and Defining the Public URL

## 1. Objectives and Scope

In production, Sonatype Nexus Repository typically runs on an internal network and is exposed externally through a reverse proxy such as NGINX, Apache HTTP Server, or a load balancer. The reverse proxy accepts HTTPS from clients, enforces TLS policy, and then forwards requests to Nexus on an internal application port.

This lesson belongs to the **Networking and TLS** chapter and focuses on **placing Nexus behind a reverse proxy and defining the public URL**. Operators need to design the topology, select a canonical URL, configure the Base URL/context path, forward headers accurately, handle HTTPS termination, Docker routing, SSO callbacks, upload/timeout limits, and verify real clients.

After this lesson, you will be able to distinguish between the public URL, backend URL, and upstream URL; design a reverse proxy for root/subpath deployments; configure TLS and forwarded headers; define the Base URL, application port, and `nexus-context-path`; choose Docker routing; prevent incorrect host redirects, HTTP downgrades, and SSO callback failures; and test Maven, npm, Docker, REST API, UI, and health endpoints.

> **Reference date:** 2026-11-30. Content is based on Sonatype documentation regarding reverse proxies, the runtime environment, Base URL, Docker routing, and SSL. Menus/fields may differ across Nexus One UI, Classic UI, editions, and deployments; verify on your exact build before deploying.

## 2. Topology: client → reverse proxy → Nexus

~~~mermaid
flowchart LR
    C["Browser / Maven / npm / Docker / CI"] -->|"HTTPS :443"| RP["Reverse Proxy / Load Balancer"]
    RP -->|"Internal HTTP :8081"| N["Nexus Repository"]
    N --> BS["Blob Store"]
    N --> DB["Database"]
    N -->|"Outbound HTTPS"| UP["Remote registries / repositories"]
~~~

A reverse proxy can terminate TLS at the edge, centralize certificate management, keep the Nexus application port private, restrict access via DNS/firewall/WAF, standardize URLs over port 443 or path, balance load in licensed HA deployments, and enforce request size/timeout/rate-limit/access-log policies.

Sonatype recommends placing Nexus behind a proxy in many production environments. The proxy must preserve accurate request origin information; otherwise, Nexus may generate redirect URLs or links with the wrong scheme or host.

### 2.1. Three URLs to Distinguish

| Value | Example | Used by |
|---|---|---|
| **Public Base URL** | https://repo.example.com/ | Browser, Maven/npm/Docker/REST clients |
| **Backend URL** | http://nexus01.internal:8081/ | Reverse proxy calling Nexus |
| **Remote Storage URL** | https://repo.maven.apache.org/maven2/ | Nexus Proxy calling upstream |

Do not set the backend URL as the public Base URL. Likewise, do not use the Base URL in place of a Proxy repository's Remote Storage URL.

### 2.2. Standardizing the Public Hostname

Choose a single canonical URL, for example https://repo.example.com/. Decide on public/private DNS, TLS SANs, split-horizon DNS for CI runners, context path (root or /nexus), and single-node/HA topology. Do not create multiple public hostnames pointing to the same Nexus instance without a clear purpose; each additional hostname brings separate certificates, callbacks, token audiences, Docker logins, and troubleshooting overhead.

## 3. Public URL, Base URL, and Context Path

### 3.1. Base URL

The Base URL is the URL Nexus uses to generate external links. It matters when Nexus sits behind a proxy and the application server only sees internal requests such as HTTP or backend hostnames.

Example:

~~~text
Client -> https://repo.example.com/
Proxy  -> http://nexus.internal:8081/
~~~

If Nexus constructs links from the backend request without receiving valid forwarded headers or a Base URL, clients may receive redirects to http://nexus.internal:8081/ instead of https://repo.example.com/.

Sonatype documentation describes the Base URL capability for cases where Nexus is behind a proxy; for releases older than 3.87, configuring the Base URL is required. From newer releases onward, Nexus can rely on forwarded headers when Base URL is not set, but you must still ensure the proxy sends the proper headers and the capability is not disabled.

### 3.2. Configuring the Base URL

In the Nexus UI, locate Settings/Administration → System → Base URL depending on your build's interface. Set the canonical public URL:

~~~text
https://repo.example.com/
~~~

If Nexus is exposed under a subpath:

~~~text
https://repo.example.com/nexus/
~~~

The Base URL must reflect the URL clients actually use, including scheme, hostname, port if not 443, and context path if applicable. After making changes, save the configuration and verify links/redirects from a browser and the REST API.

Do not set the Base URL to a backend URL, node IP, internal-only hostname, or a URL with a non-public port.

### 3.3. Application Context Path

By default, the Nexus context path is `/`. It can be changed in:

~~~text
<data-dir>/etc/nexus.properties
~~~

Example:

~~~properties
nexus-context-path=/nexus
application-port=8081
~~~

After changing the context path, restart Nexus according to your standard procedure. The reverse proxy must also map `/nexus/` accurately to the same backend context path or rewrite consistently per Sonatype guidelines.

**Do not simply change the proxy location to `/nexus` while leaving Nexus running at context `/`** without Sonatype-supported rewriting/configuration. Mismatches typically cause redirect loops, 404s on static assets, broken REST endpoints, or failed SSO callbacks.

### 3.4. Root Path or Subpath?

| Model | Public URL | Assessment |
|---|---|---|
| Root | https://repo.example.com/ | Simplest, minimal rewriting |
| Subpath | https://example.com/nexus/ | Useful when serving multiple apps on the same hostname; requires context path/proxy alignment |
| Subdomain | https://nexus.example.com/ | Clear separation of DNS/TLS/app boundaries |

Prefer root or subdomain whenever possible. Use a subpath only when architecturally justified and after testing all clients and formats.

## 4. Forwarded Headers: Preserving Origin Information

Nexus needs to know which scheme/host/port the client called. The reverse proxy should forward:

| Header | Meaning | Example |
|---|---|---|
| Host | Host header preserved as the public hostname | repo.example.com |
| X-Forwarded-Host | Original public host | repo.example.com |
| X-Forwarded-Proto | Scheme used by the client | https |
| X-Forwarded-Port | Public port | 443 |
| X-Forwarded-For | Client/proxy IP chain | Client IP and proxy chain |
| X-Real-IP | Client IP observed by the proxy | 203.0.113.10 |

Sonatype documentation refers to this capability as **HTTP Forwarded Headers**. When Nexus runs behind a reverse proxy, keep this capability enabled so Nexus uses forwarded headers to determine the request origin. If disabled, Nexus ignores the values sent by the proxy when determining the request source.

### 4.1. Trust Boundary

Forwarded headers are trustworthy only when requests to Nexus are forced through a controlled proxy:

- Block clients from accessing the backend port directly from untrusted networks.
- The reverse proxy must overwrite or normalize forwarded headers received from clients; never pass through raw headers arriving from the Internet.
- If there are multiple proxies/load balancers, define which proxies are trusted and how the IP chain is appended/overwritten.
- Do not use an unverified `X-Forwarded-For` as the sole identifier for security decisions.

If an attacker calls the backend directly and spoofs `X-Forwarded-Proto: https` or `X-Forwarded-Host`, generated URLs can be forged. Firewalls and proxy trust boundaries are mandatory parts of the design.

## 5. HTTPS Termination and TLS Across Hops

### 5.1. TLS Termination at the Reverse Proxy

~~~text
Browser/CLI --HTTPS--> Reverse Proxy --HTTP--> Nexus:8081
~~~

Advantages: public certificates are managed at the proxy/load balancer; certificate renewal and TLS policies are centralized; Nexus focuses on handling repository traffic; the backend can bind solely to a private network.

Risks: the proxy → Nexus hop uses HTTP, so it must reside within a trusted network segment; forwarded headers must be set accurately; Nexus must not emit HTTP links to clients; firewalls must only allow the proxy to call the application port.

### 5.2. TLS Re-encryption or End-to-End TLS

~~~text
Browser/CLI --HTTPS--> Reverse Proxy --HTTPS--> Nexus HTTPS connector
~~~

Choose this option when policy requires encrypting the internal hop as well. The proxy must trust the backend certificate; Nexus must have a valid inbound HTTPS connector/certificate per documentation. Do not use a self-signed certificate without configuring corresponding trust on the proxy.

### 5.3. TLS Passthrough

TLS passthrough allows the proxy/load balancer to forward TLS TCP traffic directly to Nexus without terminating it. Nexus must own the HTTPS connector/certificate, and the proxy only routes using supported capabilities (such as SNI/TCP load balancing).

Do not confuse TLS passthrough with termination. With passthrough, the proxy cannot modify HTTP headers or inspect HTTP paths; forwarded headers cannot be added unless HTTP is decrypted.

### 5.4. Choosing a Model

| Model | When appropriate | Key checks |
|---|---|---|
| Termination + HTTP backend | Private backend, trusted network segment | Firewall, forwarded headers, Base URL |
| Termination + HTTPS backend | Policy requires encryption on both hops | Backend certificate trust, hostname |
| TLS passthrough | Want TLS terminated directly at Nexus | SNI/routing, Nexus cert, no HTTP header edits |

## 6. NGINX Example for Nexus at the Root Path

Reference example for public URL https://repo.example.com/ and Nexus backend http://nexus.internal:8081/:

~~~nginx
server {
    listen 443 ssl;
    server_name repo.example.com;

    ssl_certificate     /etc/nginx/tls/repo.example.com.crt;
    ssl_certificate_key /etc/nginx/tls/repo.example.com.key;

    client_max_body_size 0;
    proxy_read_timeout 300s;
    proxy_send_timeout 300s;
    proxy_connect_timeout 60s;

    location / {
        proxy_pass http://nexus.internal:8081;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Host $host;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port 443;

        proxy_request_buffering off;
    }
}
~~~

This is a reference configuration, not a complete production file. Add HTTP→HTTPS redirects, TLS protocol/cipher policies, access/error logs, HSTS if aligned with policy, rate limits, and security headers according to organizational standards. Test the NGINX config before reloading.

### 6.1. Redirecting HTTP to HTTPS

~~~nginx
server {
    listen 80;
    server_name repo.example.com;
    return 301 https://$host$request_uri;
}
~~~

Do not redirect Docker/CLI requests to an unexpected host/path. Verify the `Location` header in responses.

### 6.2. Subpath Mapping

If the public URL uses `/nexus/`, both NGINX and the Nexus context path must be synchronized. Illustrative example when Nexus is configured with context path `/nexus`:

~~~nginx
location /nexus/ {
    proxy_pass http://nexus.internal:8081/nexus/;
    proxy_http_version 1.1;

    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Host $host;
    proxy_set_header X-Forwarded-Proto https;
    proxy_set_header X-Forwarded-Port 443;
    proxy_request_buffering off;
}
~~~

Pay close attention to trailing slashes in `location` and `proxy_pass`; NGINX URI replacement semantics can alter the path. Before going to production, verify UI static resources, `/service/rest/`, repository paths, redirects, SSO ACS/callbacks, and the Docker API.

## 7. Large Uploads, Buffering, and Timeouts

Artifact uploads can be larger and take longer than typical UI requests. The reverse proxy must support appropriate upload sizes and durations:

- `client_max_body_size`: limits the request body NGINX accepts; `0` disables checking in this directive, though it does not replace quotas/policies at other layers.
- `proxy_request_buffering off`: streams the request body to upstream as it arrives instead of buffering the entire payload first; test according to workload/storage.
- `proxy_read_timeout`: timeout for reading a response from upstream.
- `proxy_send_timeout`: timeout for transmitting a request to upstream.
- `proxy_connect_timeout`: time allowed to establish a connection to Nexus.

Sonatype Docker reverse-proxy examples use longer timeouts than basic UI requests and disable request buffering in certain configurations. Do not blindly copy 300 seconds; measure large artifact uploads, network throughput, backend load, and client/ingress timeouts.

### 7.1. Why Do Uploads Return 413/502/504?

| HTTP status | Common cause | Check |
|---|---|---|
| 413 Request Entity Too Large | Body exceeds NGINX/WAF/load balancer limit | `client_max_body_size`, ingress body-size, WAF policy |
| 502 Bad Gateway | Backend closed connection, wrong upstream, or backend TLS handshake failed | Proxy error log, backend health, DNS/port/certificate |
| 504 Gateway Timeout | Backend or upload exceeded proxy wait time | Per-hop timeouts, Nexus tasks/load, client timeout |

A request may traverse multiple layers (CDN → WAF → LB → NGINX → Nexus). Check the lowest limit across the entire path.

## 8. Docker Registry: Routing Through a Reverse Proxy

Docker clients require registry endpoints following the `/v2/` specification. Nexus supports multiple routing modes to select the corresponding Docker repository.

### 8.1. Routing Modes

| Routing mode | Client address example | Scope |
|---|---|---|
| Path-based | repo.example.com/docker-hosted/my-image:1.0 | Since **3.83**, supported on self-hosted and Cloud; Cloud uses only this mode |
| Subdomain | docker-hosted.repo.example.com/my-image:1.0 | Self-hosted Pro depending on entitlement/configuration |
| Port connector | repo.example.com:18079/my-image:1.0 | Self-hosted; not supported on Cloud |
| Reverse-proxy mapping | docker.example.com → /repository/docker-hosted | Mapped at proxy; no separate connector port needed in Nexus for this use case |

**Use only one routing method at a time** per the Docker documentation. If changing modes, follow the routing method migration procedure, update client configs/DNS/certs, and test tags/manifests.

### 8.2. Path-Based Routing

Path-based routing was introduced **New in 3.83.0**. Docker clients include the repository name in the URL path:

~~~bash
docker login repo.example.com
docker pull repo.example.com/docker-proxy/library/alpine:3.20
docker tag app:1.0 repo.example.com/docker-hosted/team-a/app:1.0
docker push repo.example.com/docker-hosted/team-a/app:1.0
~~~

The exact path depends on routing settings, repository name, and image namespace. The reverse proxy must preserve `/v2/` and URL paths per the Docker Registry API; do not inadvertently strip repository segments.

### 8.3. Reverse-Proxy Mapping

Sonatype describes mapping a public hostname/port to a Docker repository's base path instead of creating multiple connector ports. Example:

~~~text
https://project-push.example.com
    -> http://nexus.internal:8081/repository/docker-hosted-project
~~~

The Docker repository does not need a connector configured when mapping is handled entirely at the reverse proxy. The host/subdomain or port must map clearly to the right repository base path. A wildcard TLS certificate may be needed if using multiple subdomains. Proxy-level mapping can become difficult to manage or debug without a clear inventory. Forwarded Host/Proto/Port headers must match the public endpoint.

### 8.4. Port Connectors

Nexus recommends **limiting to fewer than 20 Docker port connectors** per instance because each connector consumes listening resources. Use reverse-proxy path/host mapping or subdomain connectors instead of adding connectors indefinitely.

The Docker documentation includes a **Select Connector Port** field, introduced in **3.94.0**, to suggest an available port at configuration time. Suggested ports must still be verified against network/firewall rules and are not guaranteed to remain free after the check.

### 8.5. Docker TLS

Docker requires accessing registries over HTTPS with a valid or client-trusted certificate. Sonatype documentation recommends managing SSL via a reverse proxy external to Nexus; Nexus does not enable an HTTPS connector by default because certificate configuration is required.

Avoid instructing clients to use an insecure registry in production. If a lab environment requires HTTP, restrict the network and clearly mark it as a test configuration.

## 9. SAML/OIDC and Reverse Proxies

SSO depends on callback URLs, scheme, hostname, context path, and cookies. The reverse proxy must forward the same context path between the public proxy and the Nexus instance. Sonatype warns that if context paths are inconsistent, SSO host headers may be rejected.

Verify that the SAML Entity ID and ACS URL use the public hostname/scheme; the OIDC Redirect URI matches the public callback URL exactly; Forwarded Host/Proto reflect public HTTPS; cookie `Secure`/`SameSite`/`Domain`/`Path` attributes are appropriate; the reverse proxy does not strip `Set-Cookie`, `Cookie`, query parameters, or POST bodies; and for SAML from 3.89.0-09 onward, the `SAML2_AUTH_REQUEST` cookie is preserved during the browser flow.

Do not register callbacks pointing to the backend http://nexus.internal:8081 when users access the service publicly via https://repo.example.com.

## 10. Reverse Proxy for REST API and Health Checks

The Nexus REST API is typically exposed under the same public Base URL, for example:

~~~text
https://repo.example.com/service/rest/v1/status
~~~

The health endpoint used by the load balancer must be chosen according to Nexus/build documentation and access permissions. Do not expose all actuator/admin/debug endpoints to the Internet just for LB health checks.

Separate liveness (whether the process responds), readiness (whether the node is fit to receive traffic: database/blob store/repository state), and external synthetic checks (testing TLS, DNS, public URL, and a read-only operation from the client network).

Do not use large artifact downloads as health checks; doing so creates unnecessary load and false alarms.

## 11. DNS, Firewall, and Network Segmentation

| Source | Destination | Port | Purpose |
|---|---|---|---|
| Client network/CI | Public proxy/LB | 443 | HTTPS to Nexus |
| Proxy/LB | Nexus application | 8081 or configured port | Internal request forwarding |
| Nexus | Upstream repositories | 443 (typically) | Proxy fetch |
| Nexus | LDAP/IdP | 636/443 per endpoint | Outbound authentication/trust |
| Admin network | Nexus management path | Per policy | Controlled administration |

Do not expose the application port publicly if the reverse proxy is the designated control point. The Nexus backend should only accept traffic from the proxy/load balancer and authorized admin networks.

If the proxy runs on a separate host, use a stable DNS name; avoid hardcoding node IPs in client configs. With HA, the public LB must properly health-check backends and avoid routing to nodes under maintenance.

## 12. End-to-End Public URL Testing

### 12.1. DNS and TLS

~~~bash
nslookup repo.example.com
curl -I https://repo.example.com/
openssl s_client -connect repo.example.com:443 -servername repo.example.com
~~~

Verify that DNS returns the expected endpoint, the certificate has a valid SAN, the chain is trusted, the certificate is not expired, and responses do not redirect to a backend URL.

### 12.2. Checking Forwarded Headers and Base URL

Try logging into the UI, opening repository links, and calling REST endpoints. Response `Location` headers or URLs in payloads must never contain the backend hostname, internal IP, non-public application port, or HTTP scheme when clients use HTTPS.

Verify that the public scheme remains HTTPS and the hostname is canonical.

### 12.3. Client Format Smoke Tests

| Client | Test |
|---|---|
| Maven | Resolve dependencies via Group, test deploy into Hosted test |
| npm | `npm install` via Group, publish a canary package to Hosted |
| Docker | `docker login`, pull via Group, push test image to Hosted |
| PyPI | `pip install`, Twine canary upload |
| APT/Yum | `apt update` or `dnf makecache` via the expected endpoint |
| REST | GET status/repository endpoints according to read permissions |

Run tests using clients located in the same network position as real consumers. Successful UI login does not prove that Docker `/v2/` or Maven deploy routes work properly.

## 13. Troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| Nexus redirects to internal hostname | Wrong Base URL or missing forwarded Host | Set public Base URL, set `Host`/`X-Forwarded-Host` |
| Public HTTPS but links use HTTP | Missing/wrong `X-Forwarded-Proto` or capability disabled | Set `proto=https`, keep HTTP Forwarded Headers enabled |
| URLs include `:8081` | Backend host/port used as origin | Fix forwarded host/port and Base URL |
| UI loads but CSS/JS 404 at `/nexus` | Context path and proxy rewrite mismatch | Align `nexus-context-path`, `location`, and `proxy_pass` |
| SSO callback rejected | ACS/redirect URI uses backend or wrong context path | Use canonical public URL; preserve cookies/body |
| Maven upload returns 413 | Proxy/WAF body-size limit | Increase limit per artifact size policy |
| Large upload returns 504 | Short read/send timeout or slow upstream | Measure per hop, tune timeouts; check Nexus tasks/load |
| Docker `/v2/` returns 404 | Wrong routing mode, path rewrite, or repository connector | Check routing method and proxy mapping |
| Docker login succeeds but push fails | Host/port/path mapping, permissions, or TLS | Check registry URL and repository write privileges |
| Incorrect Docker manifest/blob URLs | Inconsistent proxy rewrite/forwarded headers | Check response headers and Docker reverse proxy rules |
| Too many connectors slow Nexus down | Excessive Docker connectors | Reduce below 20; switch to proxy mapping/path-based |
| Backend TLS handshake fails | Wrong Nexus certificate or proxy trust | Check certificate chain, SAN, truststore |
| Client certificate verify failed | Client does not trust public CA/incomplete chain | Fix certificate chain; do not disable verification |
| Works on LAN but fails outside LAN | Split DNS, proxy path, firewall/NAT | Compare DNS, route, headers, and client URL |
| Wrong forwarded IP | Client header not overwritten by proxy or broken chain | Standardize trust boundary and IP chain |

### 13.1. Hop-by-Hop Debugging

1. **Client → DNS:** are the hostname and IP correct?
2. **Client → TLS endpoint:** are the certificate, SNI, and HTTPS chain valid?
3. **Proxy → Nexus:** is the backend reachable, and are the HTTP status and path correct?
4. **Headers:** do Host/Proto/Port reflect the public origin?
5. **Nexus → repository:** is it routing to the right format/repository with valid permissions?
6. **Response:** do `Location`, download URLs, and Docker manifest/layer URLs use the public URL?

Collect timestamps, client versions, sanitized hostnames/paths, HTTP statuses, proxy access/error logs, and Nexus request logs. Never include bearer tokens, session cookies, or `Authorization` headers in tickets.

## 14. Lab Exercise: Exposing Nexus Over HTTPS

**Scenario:** Self-hosted Nexus runs at `nexus01.internal:8081`. The company wants to publish a single URL https://repo.example.com/ for browsers, Maven, npm, and REST API; Docker needs to pull/push via path-based registry routing.

### Task A — Define the Topology

1. Point DNS `repo.example.com` to the reverse proxy/LB.
2. Terminate TLS at the proxy on port 443 using a client-trusted certificate.
3. Forward proxy traffic to Nexus application port 8081 on the private network.
4. Configure the firewall to block direct client access to the Nexus backend.
5. Set the Nexus Base URL to the public URL; keep HTTP Forwarded Headers enabled.
6. Decide whether the proxy rewrites the context path; this lab selects the root path.

### Task B — Configure the Proxy

1. Configure NGINX `server_name repo.example.com` and the TLS certificate.
2. Forward `Host`, `X-Forwarded-Host`, `X-Forwarded-Proto`, `X-Forwarded-Port`, `X-Real-IP`, and `X-Forwarded-For`.
3. Disable request buffering or tune it to the upload profile.
4. Set body-size/timeouts according to artifact sizes and SLA.
5. Reload NGINX after validating syntax.

### Task C — Docker Path-Based Routing

1. Create test Docker Hosted and Docker Group repositories using path-based routing.
2. Log in with the Docker client using the public host.
3. Pull an image from Group and push a canary image to Hosted.
4. Inspect `/v2/` requests, manifests, and layer URLs.
5. Do not add connector ports if path-based routing is active.

### Task D — Error Verification

| Test | Expected result |
|---|---|
| Access HTTPS UI | Succeeds, valid certificate |
| Post-login redirect | Still uses https://repo.example.com |
| REST status endpoint | Returns response according to permissions |
| Maven resolve | Dependencies download via public URL |
| Large artifact upload | No unexpected 413/504 outside policy |
| Docker pull/push | Correct repository and registry path |
| Direct backend call from client | Blocked by firewall |
| Spoofed `X-Forwarded-Host` from client | Overwritten by proxy, does not affect public origin |

**Completion criteria:** all clients use a single canonical URL, Nexus generates accurate public links, uploads/downloads work through the proxy, Docker routing behaves properly, the backend is not publicly exposed, and logs are sufficient to trace every hop.

## 15. Production Checklist

- [ ] Public canonical URL and DNS are finalized.
- [ ] Public Base URL accurately reflects scheme/host/port/context path.
- [ ] `nexus-context-path` and reverse proxy path are consistent.
- [ ] HTTP Forwarded Headers capability remains enabled.
- [ ] Proxy overwrites forwarded headers from untrusted sources.
- [ ] Backend application port accepts traffic only from proxy/admin networks.
- [ ] HTTPS certificate, SAN, chain, expiry, and renewal are verified.
- [ ] TLS termination/re-encryption/passthrough has clear trust boundaries.
- [ ] Upload body-size, buffering, and timeouts accommodate large artifacts.
- [ ] Docker uses only one routing method; connectors are limited.
- [ ] Docker `/v2/`, manifest/layer URLs, and auth flow have been tested.
- [ ] SAML ACS/OIDC redirect URI use public URLs and cookies are preserved.
- [ ] REST/UI/repository client paths do not redirect to the backend.
- [ ] Health checks do not cause load or expose admin/debug endpoints.
- [ ] DNS, firewall, HA health checks, and split-horizon setups are documented.
- [ ] Proxy access/error logs and Nexus logs have correlated timestamps.
- [ ] Rollback config, certificate renewal process, and change owner are established.

## 16. Official References

1. [Sonatype — Run Behind a Reverse Proxy](https://help.sonatype.com/en/run-behind-a-reverse-proxy.html): TLS termination, forwarding, Base URL, restricted ports, SSO, and HA.
2. [Sonatype — Base URL Capability](https://help.sonatype.com/en/base-url-capability.html): public Base URL and forwarded headers.
3. [Sonatype — Configuring the Runtime Environment](https://help.sonatype.com/en/configuring-the-runtime-environment.html): application port and `nexus-context-path` in `nexus.properties`.
4. [Sonatype — Docker Reverse Proxy Strategies](https://help.sonatype.com/en/docker-repository-reverse-proxy-strategies.html): Docker host/port mapping and reverse proxy examples.
5. [Sonatype — Docker Registry](https://help.sonatype.com/en/docker-registry.html): path-based routing since 3.83, port/subdomain connectors, and SSL.
6. [Sonatype — Configuring SSL](https://help.sonatype.com/en/configuring-ssl.html): inbound/outbound TLS and Jetty 12 since 3.81.
7. [Sonatype — HTTP Request and Proxy Settings](https://help.sonatype.com/en/http-request-and-proxy-settings.html): Nexus outbound proxy and timeouts.
8. [Sonatype — High Availability Deployments](https://help.sonatype.com/en/high-availability-deployments.html): load balancing and HA topology.

**Key takeaway:** the reverse proxy is the public entry point; the Nexus application port stays on the internal network. Choose one canonical URL, synchronize Base URL/context path, keep HTTP Forwarded Headers enabled, and trust headers only from controlled proxies. Docker requires its own routing mode and only one mode may be active at a time. Always test HTTPS, redirects, SSO, REST, large uploads, Docker `/v2/`, and download URLs from a real client's perspective before cutover.