# `proxyName`, `proxyPort`, `scheme`, and `secure` in the Right Configuration

When placing Apache Tomcat behind Nginx, Apache HTTP Server, an ingress controller, or a load balancer, the connection Tomcat receives **is not necessarily the same as the connection the user made**. Browsers may connect to `https://shop.example.com:443`, while the proxy terminates TLS and sends plain HTTP to `127.0.0.1:8080`. If Tomcat looks only at the backend connection, the application may generate links with the wrong hostname, redirect to port 8080, mark requests as insecure, or trigger redirect loops.

Tomcat provides four attributes on the HTTP Connector commonly used to describe **the public address of a proxied connection**: `proxyName`, `proxyPort`, `scheme`, and `secure`. These four attributes are related but **not interchangeable**, and none of them establishes TLS, validates forwarding headers, or replaces proxy security configuration. With multiple hostnames or public protocols, the right approach is usually **`RemoteIpValve`** paired with a controlled trust boundary instead of hardcoding one host/port pair for every request.

This lesson examines the exact Servlet API values observed, common deployment topologies, safe scoped configuration examples, testing methods, and confusing production pitfalls.

## 1. Topology with Tomcat behind a reverse proxy

Common pattern:

~~~text
Client
  |
  | HTTPS: https://shop.example.com/cart
  | TLS to port 443
  v
Load balancer / Reverse proxy
  |
  | Internal HTTP: http://127.0.0.1:8080/cart
  | TCP to port 8080
  v
Tomcat HTTP Connector
  |
  v
Engine -> Host -> Context -> Servlet
~~~

Two perspectives exist here:

| Property | Client side | Direct Tomcat view |
|---|---|---|
| Hostname | `shop.example.com` | Usually backend IP/hostname; may receive original `Host` header if forwarded by proxy |
| Port | `443` | `8080` |
| Protocol | `HTTPS` | `HTTP` |
| TLS | Proxy completed the TLS handshake | Proxy → Tomcat connection is not necessarily encrypted |
| Client IP | User's IP | Typically the proxy's IP |
| Request path | `/cart` | Preserved or rewritten depending on proxy configuration |

Tomcat cannot infer everything in the client column from the backend TCP socket alone. The proxy and Connector must agree on **who is responsible** for providing public host, scheme, and port.

**Principle:** configuration must match actual topology—never set `secure=true` merely to mask a redirect bug while the backend port remains directly reachable from untrusted networks.

## 2. What are the four Connector attributes for?

| Attribute | Purpose | Main impact on Servlet API |
|---|---|---|
| `proxyName` | Declares the external server name Tomcat should report | `request.getServerName()` |
| `proxyPort` | Declares the public port Tomcat should report | `request.getServerPort()` |
| `scheme` | Declares the request scheme reported by the Connector | `request.getScheme()`; affects scheme-based URLs/redirects |
| `secure` | Declares the secure-connection flag reported by the Connector | `request.isSecure()`; relates to transport policy and security logic |

These attributes govern **request metadata** and do not directly alter network sockets:

- `port="8080"` is the real listening port of the Connector.
- `proxyPort="443"` is the public port exposed to the application; it **does not** make Tomcat listen on port 443.
- `proxyName="shop.example.com"` is the name reported to the app; it **does not** configure DNS or certificates.
- `scheme="https"` does not enable HTTPS on port 8080.
- `secure="true"` does not encrypt the proxy → Tomcat connection.
- `SSLEnabled="true"` with valid TLS settings is what makes a Connector serve HTTPS directly.

Do not confuse these Connector attributes with a proxy tool's own `proxyName` setting or Catalina's `Host` name.

## 3. How `request.getServerName()` and `getServerPort()` behave

The Servlet API provides:

~~~java
String host = request.getServerName();
int port = request.getServerPort();
~~~

Normally, server name/port are derived from the request and connection per HTTP rules, where `Host` or HTTP/2 `:authority` plays a key role. When a Connector configures `proxyName`/`proxyPort`, Tomcat can apply those overrides in request-facing APIs.

Public access example:

~~~text
https://shop.example.com/cart
~~~

If the backend Connector has:

~~~xml
proxyName="shop.example.com"
proxyPort="443"
~~~

the application typically sees `getServerName() = shop.example.com` and `getServerPort() = 443`, even though the underlying socket connects to `8080`.

**Limitation:** if the same Connector serves both `shop.example.com` and `api.example.com` while `proxyName` is hardcoded to `shop.example.com`, API requests may receive the wrong server name in APIs or URLs built from that value.

## 4. `scheme` and `secure` are not the same attribute

These two expressions must be checked independently:

~~~java
String scheme = request.getScheme();  // "http" or "https"
boolean secure = request.isSecure();  // true or false
~~~

`scheme` is a string describing the protocol in request metadata; `secure` is a boolean security flag exposed by the container. They usually point together toward HTTPS, yet **misconfiguration can create inconsistent states**.

Examples:

| `scheme` | `isSecure` | Practical meaning |
|---|---|---|
| `http` | `false` | Normal for direct HTTP |
| `https` | `true` | Normal for direct HTTPS or trusted TLS termination |
| `https` | `false` | Inconsistent metadata; URLs may look right while security logic breaks |
| `http` | `true` | Inconsistent metadata; fix configuration rather than relying on this state |

Behind a reverse proxy, these values can describe **the client's public connection** if only trusted proxies can reach the Connector. They do not prove the internal hop uses TLS. If the backend can be called directly over HTTP, labeling all requests as `secure` misleads security policies and audits.

## 5. Static example: one HTTPS domain, one Tomcat backend

**Scenario:** every request hitting Connector 8080 comes exclusively from a reverse proxy that verified HTTPS for `shop.example.com:443`; no public HTTP path shares the Connector.

`server.xml` excerpt:

~~~xml
<Connector
    address="127.0.0.1"
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    proxyName="shop.example.com"
    proxyPort="443"
    scheme="https"
    secure="true" />
~~~

Meaning:

- Tomcat listens on **real HTTP** at `127.0.0.1:8080`.
- `proxyName`/`proxyPort` reflect the hostname/port used by clients.
- `scheme`/`secure` reflect the HTTPS connection verified by the proxy.
- The backend Connector **performs no TLS**; only the co-located proxy is expected to connect.

At the Nginx proxy on the same host, an illustrative configuration:

~~~nginx
server {
    listen 443 ssl;
    server_name shop.example.com;

    ssl_certificate     /etc/nginx/tls/shop-chain.pem;
    ssl_certificate_key /etc/nginx/tls/shop.key;

    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_set_header Host shop.example.com;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port 443;
        proxy_set_header X-Forwarded-Host shop.example.com;
        proxy_set_header X-Forwarded-For $remote_addr;
    }
}
~~~

This is an **instructional snippet** lacking full TLS policies, unknown-hostname rejection, timeouts, upstream failover, and production hardening. These headers are **created/overwritten by the proxy**, not trusting raw user-submitted values.

Do not add `RemoteIpValve` just because the proxy emits `X-Forwarded-*` if you intentionally chose static overrides and have no client-IP or multi-host needs: establish a single source of truth first to avoid conflicting metadata.

## 6. Servlet API results in the static example

Suppose a client accesses:

~~~text
https://shop.example.com/orders/42
~~~

The proxy calls backend HTTP port 8080. The application will observe:

| API | Expected value | Reason |
|---|---|---|
| `getScheme()` | `https` | Connector `scheme` |
| `isSecure()` | `true` | Connector `secure` |
| `getServerName()` | `shop.example.com` | Connector `proxyName` |
| `getServerPort()` | `443` | Connector `proxyPort` |
| `getLocalPort()` | Backend port such as `8080` | Socket property received by Tomcat |
| `getRemoteAddr()` | Usually reverse proxy IP | No trusted client-IP processing configured |
| `getContextPath()` | Depends on Context, e.g., `/orders` | Not determined by these four attributes |
| `getRequestURI()` | HTTP path per mapping/rewrite | Prefix is not added or stripped by these four attributes |

`proxyName` and `proxyPort` do not transform URL paths, do not rewrite raw `Host` headers, and do not solve reverse-proxy path rewrites from `/app` to `/`. Separate **public authority/scheme** from **path/mapping**.

## 7. Why does misconfiguration cause redirect loops or broken URLs?

Suppose a framework builds an absolute URL from the Servlet request:

~~~java
String externalUrl = request.getScheme()
    + "://"
    + request.getServerName()
    + ":" + request.getServerPort()
    + request.getContextPath()
    + "/login";
~~~

This is an illustrative snippet omitting default-port elision and encoding rules.

If Tomcat sees `http` and `backend:8080` instead of public details, it may return a redirect:

~~~http
HTTP/1.1 302 Found
Location: http://backend.internal:8080/shop/login
~~~

Consequences:

- The browser attempts to reach an internal hostname unreachable from the Internet.
- The redirect downgrades to HTTP despite the client starting on HTTPS.
- The proxy and application keep forcing HTTPS, causing a redirect loop.
- OAuth/OIDC callbacks, SAML ACS URLs, or email links generate wrong hosts/ports.
- Cookies or CSRF/session policies behave inconsistently when the app sees the wrong scheme.

Fix **the layer responsible for generating URLs/redirects**. Some frameworks have a public base URL config independent of the Servlet API; check that setting as well. Do not try to patch around it by increasing timeouts or disabling HTTPS validation.

## 8. When should you NOT hardcode `proxyName`/`proxyPort`?

Static settings are easy to reason about when a Connector serves **one fixed public address**. They are unsuitable when:

- Multiple hostnames share one Connector (multi-tenant, virtual hosts).
- Clients access both HTTP and HTTPS through the same backend pipeline.
- The public port varies by domain or listener (`443`, `8443`, ...).
- Some requests traverse a public LB while others enter directly from an admin network.
- Each request must preserve the exact `Host` and port validated by the proxy.
- Multiple proxy, ingress, or CDN layers have differing trust boundaries.

For instance, if `shop.example.com` and `api.example.com` share a backend while `proxyName="shop.example.com"` is hardcoded, `api.example.com` will easily emit redirects/links pointing to the shop domain. In that situation, consider `RemoteIpValve` or routing the two domains to **separate Connectors/instances**, depending on architecture.

Do not confuse "adding both hostnames as Catalina Host aliases" with fixing `proxyName`: Catalina `Host` controls application mapping; `proxyName` controls the server name reported by request APIs.

## 9. What are forwarded headers?

Reverse proxies typically communicate client connection metadata via headers:

| Common header | Metadata represented | Warning |
|---|---|---|
| `X-Forwarded-For` | Client/proxy IP chain | Can be spoofed unless edge overwrites or establishes a trusted chain |
| `X-Forwarded-Proto` | Scheme client used at trusted proxy: `http` or `https` | Not inherently trustworthy from the Internet |
| `X-Forwarded-Host` | Public hostname observed/validated by proxy | Can enable Host-header injection if unvalidated |
| `X-Forwarded-Port` | Client's public port | Must be a valid port from a trusted proxy |
| `Forwarded` (RFC 7239) | Standardized syntax for `for`, `proto`, `host`, `by` | Do not assume Tomcat `RemoteIpValve` parses all variants by default |

Header values **are data sent by an HTTP peer**, not TLS proof. If clients can reach Tomcat directly or a proxy passes `X-Forwarded-Proto: https` untouched from the Internet, the application receives false metadata.

A clear **trust boundary** is essential:

1. The edge proxy accepts the client connection.
2. The edge verifies scheme/hostname and strips or overwrites client-declared forwarded headers.
3. Intermediate proxies propagate normalized metadata chains under agreed rules.
4. Tomcat interprets headers only when requests arrive from trusted proxy IPs.
5. Backend Connectors cannot be reached directly from untrusted networks.

## 10. How does `RemoteIpValve` differ from static `proxyName`?

`org.apache.catalina.valves.RemoteIpValve` is a Tomcat Valve that uses forwarding metadata **from proxies configured as trusted** to adjust request metadata during processing. It is commonly used to recover client IP, scheme, port, and optionally hostname.

Comparison:

| Criterion | Connector `proxyName/proxyPort/scheme/secure` | `RemoteIpValve` |
|---|---|---|
| Scope | Fixed values bound to the Connector | Adjusted per request handled by the Valve |
| Multiple public hosts | Poor fit when hosts vary | Handles when proxy forwards valid hosts and `hostHeader` is set |
| Multiple schemes/ports | Poor fit if hardcoded | Consumes per-request normalized metadata |
| Client IP | Not handled | Parses `X-Forwarded-For` along trusted proxy chain |
| Source of truth | Static server config | Proxy headers plus network trust condition |
| Main risk | Forces wrong info across all requests | Trusting spoofed headers / overly broad trusted proxies |

`RemoteIpValve` is one Tomcat option. `RemoteIpFilter` serves a similar role at the application layer; avoid configuring both to reprocess the same headers without checking order and effects. Frameworks can also handle forwarded headers themselves, so define **one unified strategy**.

## 11. `RemoteIpValve` example with a co-located proxy

Suppose a co-located Nginx is the sole upstream proxy in front of Tomcat. Nginx terminates HTTPS, validates the virtual host, and overwrites forwarding headers.

Backend Connector:

~~~xml
<Connector
    address="127.0.0.1"
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000" />
~~~

Place the Valve under the appropriate `Host`/`Engine` structure in `server.xml`:

~~~xml
<Valve
    className="org.apache.catalina.valves.RemoteIpValve"
    remoteIpHeader="x-forwarded-for"
    protocolHeader="x-forwarded-proto"
    protocolHeaderHttpsValue="https"
    hostHeader="x-forwarded-host"
    portHeader="x-forwarded-port"
    internalProxies="127\.0\.0\.1|::1" />
~~~

In this topology:

- The Valve evaluates the proxy chain under the configured policy; `internalProxies` is restricted strictly to loopback.
- `X-Forwarded-Proto` set to `https` by Nginx for public HTTPS causes Tomcat to resolve scheme/secure accordingly.
- `X-Forwarded-Port` carries the public port.
- `X-Forwarded-Host` supplies the public host, which Nginx must verify/overwrite.
- `X-Forwarded-For` is built by the proxy; the Valve walks it relative to the direct hop IP and trusted proxies.

**Note:** this example applies only to a direct proxy over loopback. If Nginx runs on another host, configure the trust regex/CIDR for **the proxy's real IP/subnet** and enforce a firewall. Do not substitute `.*` for convenience: spoofed requests could then corrupt client IP or scheme.

Verify Valve parameter names against your exact Tomcat version; do not treat one example as universal across all branches.

## 12. Example proxy in front of the Valve: sanitizing headers

In the same single-host Nginx/Tomcat setup, the public HTTPS endpoint can declare:

~~~nginx
server {
    listen 443 ssl;
    server_name shop.example.com;

    ssl_certificate     /etc/nginx/tls/shop-chain.pem;
    ssl_certificate_key /etc/nginx/tls/shop.key;

    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_set_header Host shop.example.com;
        proxy_set_header X-Forwarded-Host shop.example.com;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port 443;
        proxy_set_header X-Forwarded-For $remote_addr;
    }
}
~~~

Because this illustrates **one HTTPS virtual host**, forwarded host/scheme/port are pinned rather than taken from client headers. `$remote_addr` reflects the peer IP seen by Nginx; if Nginx itself sits behind a load balancer, that value may be the load balancer's IP and requires a separate trusted real-IP chain.

Nginx also needs configuration rejecting unapproved hosts, valid certificates, and rules preventing proxy bypass directly to the backend. Never pin all proxy configs to fixed values if multiple public hosts/protocols are actually served.

When host/domain varies, the proxy must **validate the host** before copying it into `X-Forwarded-Host`. `$host` or `$http_host` alone does not prove a hostname is allowlisted.

## 13. Multiple proxies in a chain and `X-Forwarded-For`

In practice, you may have CDN → external load balancer → ingress → Tomcat.

~~~text
Client
  |
  v
CDN (public edge)
  |
  v
Load balancer
  |
  v
Ingress / Nginx
  |
  v
Tomcat
~~~

`X-Forwarded-For` can contain a list of IPs. Never assume **the leftmost IP** is the real client, because untrusted hops could have injected values before the proxy saw the request.

Design procedure:

- Identify the **immediate peer** connecting directly to Tomcat.
- Define internal proxies and trusted proxies per policy.
- At the first trust boundary, overwrite or strip client-sent forwarded headers.
- At subsequent proxies, append IP and metadata strictly under an approved consistent rule.
- Configure `RemoteIpValve`'s `internalProxies`/`trustedProxies` with real IPs, avoiding wildcards that trust everyone.
- Test normal requests, valid multi-proxy chains, and forged client headers.

Topology changes (adding a CDN, changing ingress subnets, NAT) may require updating the trusted proxy list. Otherwise, access log addresses and IP-based ACL/rate-limiting logic can break.

## 14. `hostHeader`, `portHeader`, and multiple domains

When one Connector serves both:

~~~text
https://shop.example.com
https://api.example.com
~~~

the proxy can overwrite `X-Forwarded-Host` and `X-Forwarded-Port` with the verified hostname/port per virtual host. `RemoteIpValve` reads `hostHeader` and `portHeader` to update request metadata accordingly on Tomcat versions supporting those parameters.

Do not simultaneously hardcode:

~~~xml
proxyName="shop.example.com"
proxyPort="443"
~~~

across **all** requests when `api.example.com` must be preserved. If the architecture truly has a single public endpoint, static overrides can be simpler and safer than dynamic headers.

Distinguish:

- `X-Forwarded-Host` is metadata about the host forwarded by the proxy.
- HTTP `Host`/`:authority` still governs Catalina `Host`/virtual-host routing.
- TLS SNI selects certificates at the proxy or Tomcat HTTPS Connector—not the same concept as `proxyName`.
- Never build sensitive redirects from un-allowlisted hostnames.

A multi-tenant application should maintain an allowed canonical host list at both proxy and application, especially for password-reset links or OAuth redirect URIs.

## 15. `redirectPort` and `transport-guarantee`: a different mechanism

Tomcat Connectors also have `redirectPort`. This attribute is used when a security constraint requires a confidential transport and the container must redirect to an HTTPS port.

Example HTTP Connector:

~~~xml
<Connector
    port="8080"
    protocol="HTTP/1.1"
    redirectPort="8443" />
~~~

**`redirectPort` does not turn port 8080 into an HTTPS Connector.** It is merely a redirect target parameter for security-constraint scenarios. With TLS termination at the proxy, redirecting to backend `8443` can be completely wrong when the public endpoint is `443`.

If an app is accessed publicly over HTTPS while the Servlet API reports `isSecure() = false`, a security constraint or framework may repeatedly force an upgrade to HTTPS, causing a loop: client enters via HTTPS, proxy sends HTTP, backend demands HTTPS again.

The solution must reflect topology:

- The proxy ensures public requests arrive over HTTPS.
- The backend accepts traffic only from trusted proxies.
- Static Connector metadata or `RemoteIpValve` accurately reflects public scheme/secure status.
- HTTP → HTTPS redirect policy typically lives at the edge, checking `Host` and port.
- Retest `getScheme()/isSecure()` and `Location` URLs across the actual LB path.

**Never fix a loop by setting `secure=true` on a publicly exposed HTTP Connector.** Doing so tricks the container into treating plaintext HTTP requests as secure.

## 16. `request.isSecure`, `Secure` cookies, and authentication policy

A session may use a `JSESSIONID` cookie, and apps/frameworks check transport security when setting cookie attributes or issuing auth redirects. If requests are not recognized as HTTPS, you may encounter:

- Session cookies lacking the `Secure` flag required by policy.
- Login frameworks or CSRF protection making inconsistent decisions.
- Redirect URLs pointing to `http`.
- Broken callbacks or absolute links.

Applications should configure cookies explicitly per policy:

~~~xml
<session-config>
    <cookie-config>
        <http-only>true</http-only>
        <secure>true</secure>
    </cookie-config>
</session-config>
~~~

This requires session cookies to carry the `Secure` flag for HTTPS deployments. `SameSite` may also be needed via `CookieProcessor` or framework settings depending on version and login flow. The `Secure` flag **does not encrypt the session ID** inside the backend; it instructs browsers to send the cookie only over HTTPS.

If the proxy terminates TLS and forwards internal HTTP, secure the proxy → Tomcat hop with appropriate network/ACL isolation or HTTPS re-encryption/mTLS. Never cite `request.isSecure() = true` as evidence that the internal hop is encrypted.

## 17. Servlet API verification of public vs. backend state

You can create a diagnostic Servlet **for staging or behind internal authentication only**, to observe the metadata Tomcat exposes to the application.

~~~java
package com.example.web;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;

@WebServlet("/internal/request-meta")
public class RequestMetaServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws IOException {
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().println(
            "scheme=" + request.getScheme());
        response.getWriter().println(
            "secure=" + request.isSecure());
        response.getWriter().println(
            "serverName=" + request.getServerName());
        response.getWriter().println(
            "serverPort=" + request.getServerPort());
        response.getWriter().println(
            "remoteAddr=" + request.getRemoteAddr());
        response.getWriter().println(
            "localPort=" + request.getLocalPort());
        response.getWriter().println(
            "contextPath=" + request.getContextPath());
    }
}
~~~

This snippet uses Jakarta Servlet, compatible with Tomcat 10.1+; Tomcat 9 uses `javax.servlet`. Such an endpoint **must not be exposed publicly in production**, as it leaks routing, internal network, and topology details. Never print `Cookie`, `Authorization`, or session IDs for debugging.

Example verification output over public HTTPS:

~~~text
scheme=https
secure=true
serverName=shop.example.com
serverPort=443
remoteAddr=203.0.113.25
localPort=8080
contextPath=/shop
~~~

This is **illustrative output** when `RemoteIpValve` receives a valid client IP. With static overrides alone and no source-address handling, `remoteAddr` will remain the proxy IP. `203.0.113.25` is a documentation-range example, not a real client address.

## 18. Decision table: static Connector, `RemoteIpValve`, or direct TLS?

| Architecture | Usually reasonable configuration | Key caveat |
|---|---|---|
| Single public HTTPS hostname → dedicated backend HTTP Connector | Fixed `proxyName`, `proxyPort`, `scheme`, `secure` | Backend must be reachable only from trusted proxy |
| Multiple hostnames/schemes/ports sharing one backend | `RemoteIpValve` and validated forwarded headers | Do not hardcode one hostname/port for all requests |
| Proxy performs TCP/TLS passthrough only | HTTPS Connector handles TLS directly | Tomcat runs real TLS; SNI/certificates live on Tomcat |
| Proxy terminates TLS then uses HTTPS to Tomcat | Backend HTTPS Connector plus trust policy | Separate public-hop metadata from backend-hop TLS |
| App/framework natively handles forwarded headers | One strategy at container **or** framework | Avoid duplicate processing and metadata drift |
| Internal-only HTTP backend, no public HTTPS | Appropriate default HTTP metadata | Never fake HTTPS when no TLS exists |

If you also need real client IPs, `RemoteIpValve` usually fits better than static overrides because it resolves trusted proxy chains. If you only need a canonical address behind one fixed upstream, static config is simpler. Base the choice on topology and hostname variability.

## 19. Errors when combining multiple forwarded-header layers

Some systems combine reverse proxy, `RemoteIpValve`, a Java framework, and a custom Filter reading `X-Forwarded-*`. If each layer transforms metadata once, you may see:

- Hostname overridden differently between Servlet APIs and the framework.
- Port dropped/altered, causing redirects to unreachable endpoints.
- Scheme set to `https` even when ingress received plain HTTP.
- Remote IP picked from a spoofed header.
- `Secure` cookie decisions contradicting login logic.
- Logs recording normalized addresses while app code trusts raw original headers.

Governance principles:

1. Clearly specify which proxy sets/overwrites each header.
2. Designate a single layer in Tomcat/framework to restore request metadata.
3. Avoid using static Connector overrides and dynamic `RemoteIpValve` simultaneously for the same metadata without explicit design and testing.
4. Enforce exact IP trust boundaries—never trust all sources.
5. Retest HTTP redirects, cookies, login callbacks, and access logs after changes.

Never write a custom Servlet Filter that calls `request.getHeader("X-Forwarded-Proto")` and treats the raw header as verified. Clients can attach arbitrary headers unless stripped by the proxy.

## 20. Reverse proxy path rewrites are not solved by the four attributes

Example public URL:

~~~text
https://shop.example.com/store/products
~~~

But Nginx rewrites before forwarding to the backend:

~~~text
http://127.0.0.1:8080/products
~~~

Here `proxyName`, `proxyPort`, `scheme`, and `secure` govern only **name, port, scheme, and secure flag**. They do not make `request.getContextPath()` turn into `/store`.

If the app builds absolute URLs from its backend context path, the `/store` prefix can vanish from redirects or asset links.

The fix belongs in routing design:

- Prefer matching Context paths across proxy and Tomcat when feasible.
- If stripping/adding prefixes is required, configure the framework's public base path or forwarded-prefix support using a vetted mechanism.
- Use headers like `X-Forwarded-Prefix` only when controlled by the proxy and explicitly supported by the framework.
- Verify response `Location`, asset URLs, WebSocket upgrades, and auth callbacks.

Never assume `RemoteIpValve` automatically turns `X-Forwarded-Prefix` into a new Context path.

## 21. Testing after Connector/proxy changes

Basic staging verification workflow:

1. Confirm which proxy, LB, and Tomcat instances actually handle requests.
2. Review `server.xml` and proxy config, verifying the backend is not publicly exposed unintentionally.
3. Run Tomcat configuration check before restarting:

~~~bash
"$CATALINA_HOME/bin/catalina.sh" configtest
~~~

4. Check Nginx config if using Nginx:

~~~bash
nginx -t
~~~

5. Send requests to the real public hostname and path:

~~~bash
curl -sS -D - -o /dev/null \
  https://shop.example.com/shop/health
~~~

6. Call the protected **internal** metadata endpoint to verify `scheme`, `secure`, `serverName`, and `serverPort`.
7. Trigger a login redirect or app-generated absolute URL and inspect the `Location` header.
8. Verify session cookies carry `Secure`, `HttpOnly`, and `Path` per policy.
9. Verify `remoteAddr`/access logs if client IP is needed; compare with proxy logs.
10. Test from other valid public hostnames/schemes/ports if applicable.
11. Test across every node, not just one backend; roll out progressively and watch 4xx/5xx.

**`configtest` checks only syntax/partial structure.** It does not prove forwarded headers are handled safely, public certificates are valid, DNS is accurate, or redirects do not loop. Run HTTP tests across the real proxy chain.

## 22. Testing resilience against forwarded-header spoofing

In authorized staging, try sending client-injected headers:

~~~bash
curl -i \
  -H "X-Forwarded-Proto: http" \
  -H "X-Forwarded-Host: attacker.invalid" \
  -H "X-Forwarded-Port: 12345" \
  https://shop.example.com/shop/health
~~~

Test objective: the public edge must **ignore or overwrite** untrusted headers. Redirect URLs, app metadata, or emails/callbacks must never adopt `attacker.invalid` from the client.

This tests **defenses on a system you operate**, not proof that all incoming headers are benign. Also verify:

- Are unknown `Host` headers in HTTP requests rejected per policy?
- Can external networks reach backend port 8080 directly?
- Does any proxy append client data into `X-Forwarded-For` without prior sanitization?
- Does `RemoteIpValve` trust ranges broader than permitted proxies?
- Does the framework read raw headers instead of container-normalized metadata?

If host injection appears in password-reset links or redirects, fix both edge validation and canonical URL generation in the application.

## 23. Troubleshooting common errors

| Symptom | Common cause | What to check |
|---|---|---|
| Redirects to `http://backend:8080` | Servlet API sees backend host/scheme/port | Static Connector overrides or `RemoteIpValve`, proxy headers |
| Infinite HTTPS redirect loop | Backend reports `isSecure=false` despite public HTTPS | `scheme`, `secure`, `X-Forwarded-Proto`, trust boundary |
| Email links have wrong hostname | Hardcoded `proxyName` in multi-domain setup or wrong host header | `getServerName`, host allowlist, public base URL |
| Links contain `:8080` | `proxyPort`/forwarded port wrong | `getServerPort`, `X-Forwarded-Port` |
| Cookie lacks `Secure` | App/container sees insecure request or missing cookie policy | `isSecure`, `cookie-config`, framework settings |
| Client IP is always the proxy | Only the 4 attributes configured; no forwarded IP handling | `RemoteIpValve`, proxy chain, access logs |
| Client IP can be spoofed | Edge fails to sanitize `X-Forwarded-For`, `trustedProxies` too wide | Firewall, proxy rewrite, `RemoteIpValve` regex/CIDR |
| Wrong hostname on just one node | Connector/proxy configs out of sync across nodes | Inventory, deployment diff, per-node smoke test |
| Public HTTP yet `isSecure=true` | Static metadata misapplied to non-HTTPS traffic | Separate Connectors, close public backend, check policy |
| SSL cert matches yet HTTP hits wrong app | SNI inconsistent with HTTP `Host`/Catalina `Host` | `SSLHostConfig`/SNI, `Host`/`Alias`, proxy host policy |
| URL loses `/store` prefix | Proxy path rewrite, unrelated to the 4 attributes | Context path, rewrite rules, public base path |
| Tomcat fails to start after XML edit | Invalid XML attribute placement/syntax or port conflict | `catalina configtest`, startup logs |
| Changing `X-Forwarded-*` has no effect | `RemoteIpValve` disabled, wrong scope, or untrusted peer | Valve config, immediate peer IP, proxy chain |
| `X-Forwarded-Proto` set to `http` after TLS | Multi-proxy setup where upstream fails to preserve public scheme | Edge header normalization, LB/ingress config |

A common mistake is raising `maxThreads`, changing `redirectPort`, or turning on direct backend HTTPS when only the public metadata is wrong. Diagnose sequentially from **TLS termination → proxy headers → trust boundary → Connector/Valve → Servlet API → framework-generated URLs/redirects**.

## 24. Comprehensive walkthrough: from broken config to right config

**Context:** two Tomcat instances running `/shop` behind a load balancer. Public endpoint is `https://shop.example.com`; the LB terminates TLS and forwards HTTP to each Tomcat on port 8080. The app has `/login`, session cookies, and post-login redirects.

**Initial symptoms:** redirects go to `http://tomcat-a.internal:8080/shop/login`, some cookies lack the `Secure` policy, and users occasionally bounce to another node.

Steps:

1. Identify backend IPs/ports and check whether Tomcat ports are directly exposed.
2. Document TLS termination point, public domain, public port, and proxy chain.
3. Choose one metadata strategy: **static Connector overrides** if all traffic passes through one fixed public endpoint, or **`RemoteIpValve`** if per-request processing is required.
4. If choosing static, configure **both** instances identically with `proxyName=shop.example.com`, `proxyPort=443`, `scheme=https`, `secure=true`.
5. If choosing dynamic, verify the LB overwrites headers and the Valve trusts only the LB/ingress IPs.
6. Deploy to one staging node first; inspect `getServerName`, `getServerPort`, `getScheme`, and `isSecure`.
7. Verify login redirects, `Secure` cookies, callback URLs, `Host` validation, and access logs.
8. Test forged headers at the edge to verify the app rejects arbitrary values.
9. Address sticky sessions/session store **separately**: the four Connector attributes do not create session replication.
10. Roll out in a controlled manner to remaining nodes, monitoring 5xx, redirect loops, failed logins, session drops, and latency.
11. If the change breaks flows, roll back to the approved proxy/Connector config per runbook.
12. Document the trust-boundary diagram so future ingress upgrades do not reintroduce the bug.

**Key lesson:** fixing public request metadata is necessary, but it does not replace load balancing, health checks, sticky sessions, failover, or session persistence. Those are distinct layers in production Tomcat architecture.

## 25. Production checklist

- [ ] TLS termination point and every proxy → Tomcat hop are clearly known.
- [ ] Exact public hostname, scheme, and port are known for every route.
- [ ] Real Connector `port` is never confused with reported `proxyPort`.
- [ ] `scheme=https`/`secure=true` is never mistaken for backend TCP encryption.
- [ ] Static overrides used only if the Connector serves one fixed public identity.
- [ ] Multiple hosts/ports/schemes use a verified dynamic forwarded-headers strategy.
- [ ] Untrusted client `X-Forwarded-*` headers are stripped or overwritten at the edge.
- [ ] `internalProxies`/`trustedProxies` match exact trusted hops, with no wide wildcards.
- [ ] Backend Connector is bound/firewalled with no direct bypass path from the Internet.
- [ ] `RemoteIpValve`/`RemoteIpFilter`/framework do not double-process metadata unintentionally.
- [ ] `getScheme`, `isSecure`, `getServerName`, and `getServerPort` are accurate via public URLs.
- [ ] Redirect `Location` headers and absolute URLs never leak backend hostnames/ports.
- [ ] Cookie `Secure`/`HttpOnly`/`SameSite` and login callbacks tested end-to-end.
- [ ] HTTP security constraints/`redirectPort` behavior does not create redirect loops.
- [ ] `Host`/`Alias`, DNS, SNI, and public domain allowlists are aligned.
- [ ] Reverse proxy path rewrites handled separately without expecting `proxyName` to change Context path.
- [ ] Session affinity/failover tested independently from request metadata.
- [ ] Staging tests cover header spoofing and Host header injection.
- [ ] Config applied uniformly across all Tomcat instances with change logs and rollback.
- [ ] Monitoring tracks 3xx/4xx/5xx, cookie/login errors, forwarding metadata, and proxy drift.

**Conclusion:** `proxyName` and `proxyPort` let applications see the **public hostname/port**; `scheme` and `secure` let applications see the configured **scheme/security flag**. They are very helpful when a backend Connector is used exclusively by trusted proxies for one fixed public endpoint, though they do not enable TLS or recover client IPs. When multiple domains or complex load-balancer chains exist, use a forwarded-headers/`RemoteIpValve` strategy with clear trust boundaries, verify Servlet APIs and real URLs/redirects, and protect backends from direct access.
