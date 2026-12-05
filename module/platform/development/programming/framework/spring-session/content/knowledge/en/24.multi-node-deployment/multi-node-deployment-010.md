# TLS Behind Reverse Proxies and Recognizing Secure Request Origins

In production, Spring Session applications typically run behind a reverse proxy or load balancer. The browser opens an HTTPS connection to the proxy; the proxy may terminate TLS and forward the request to the application over HTTP on an internal network. The application then sees an internal HTTP TCP connection even though the user actually connected over HTTPS.

If the application does not properly recognize the information forwarded by the proxy, Spring may generate wrong redirects, treat the request as insecure, or issue session cookies missing the `Secure` attribute. Conversely, if the application trusts every forwarded header without controlling the sender, clients can spoof scheme, host, or IP address. A proper setup combines three layers: a trusted proxy boundary, consistent forwarded-header handling, and secure cookie/session policies.

## 1. TLS Termination and the Application's Perspective

A common architecture:

```mermaid
flowchart LR
    B[Browser] -->|HTTPS| P[Reverse proxy / Load balancer]
    P -->|HTTP on private network| A[Spring application]
    A --> R[(Redis or JDBC session store)]
```

The browser encrypts the request with TLS to the proxy. The proxy decrypts the request and sends HTTP to the application over the internal network. The application may observe:

- `request.getScheme()` as `http`.
- `request.isSecure()` as `false`.
- `request.getServerPort()` as the internal port, such as `8080`.
- Request host/port as the backend address rather than the public domain.

This reflects the final connection hop. If the application uses these raw values to build absolute URLs, redirects, or cookie attributes, the results will not match the original HTTPS connection.

There are two primary deployment models:

1. **TLS termination at the proxy:** the proxy receives HTTPS and forwards HTTP to the app over a controlled internal network. The application relies on forwarded headers from the trusted proxy to learn the external scheme/host.
2. **TLS re-encryption:** the proxy decrypts the external connection and establishes a new TLS connection to the application. The application sees HTTPS on the internal hop; forwarded headers may still be needed to learn the original public host or client details.

TLS termination is not inherently insecure when the proxy-to-app segment sits inside a protected private network, though network risk and security policies must still be evaluated. If the internal network is untrusted or session/authentication data is sensitive, use TLS between the proxy and application, optionally adding mutual TLS for two-way authentication.

## 2. What Information Do Forwarded Headers Carry?

A reverse proxy can send the standard RFC 7239 `Forwarded` header or the common `X-Forwarded-*` headers.

| Header | Typical Meaning |
|---|---|
| `Forwarded` | Can contain `for`, `by`, `host`, and `proto` per hop |
| `X-Forwarded-For` | Client address or chain of addresses through proxies |
| `X-Forwarded-Proto` | External scheme, typically `https` or `http` |
| `X-Forwarded-Host` | Host the client used to reach the application |
| `X-Forwarded-Port` | Public port the client connected to |
| `X-Forwarded-Prefix` | External path prefix if the proxy mounts the app under a sub-path |

For example, an HTTPS request arriving at the proxy may be forwarded as:

```http
Host: app.internal:8080
X-Forwarded-For: 198.51.100.24
X-Forwarded-Proto: https
X-Forwarded-Host: portal.example.com
X-Forwarded-Port: 443
```

Headers are metadata sent by the proxy, not cryptographic proof that the request genuinely came from the proxy. A client can send headers with the exact same names directly. The application must use them only when the network path guarantees requests come from a trusted proxy and the proxy stripped or overwrote any client-supplied values.

## 3. Trust Boundary: Trust Only Authenticated Proxies

This is the most critical rule: forwarded headers are trustworthy only when created or normalized by a proxy under your control.

If the backend is reachable directly from the Internet, an attacker can send:

```http
X-Forwarded-Proto: https
X-Forwarded-Host: attacker.example
X-Forwarded-For: 127.0.0.1
```

If the application trusts these values, an HTTP request can be misclassified as HTTPS, URLs can be built with the attacker's host, and logs can record a spoofed client IP. Depending on how the application uses the forwarded host, risks include open redirects, password-reset links with the wrong domain, IP-check bypasses, or cookies issued under forged context.

Controls to enforce:

1. Allow connections to application ports only from the reverse proxy/load balancer via firewalls, security groups, or network policies.
2. The Internet-edge proxy must strip client-sent forwarded headers and regenerate values from the actual connection it observes.
3. Subsequent internal proxies may only append hops under a defined rule; agree on ordering and trusted proxy counts.
4. Never enable forwarded-header processing on endpoints directly reachable from untrusted networks.
5. Never use `X-Forwarded-For` as the sole authentication factor; IP addresses are only an auxiliary signal and can change across NAT, VPNs, or proxies.

`ForwardedHeaderFilter` and `ForwardedHeaderTransformer` process headers; they do not authenticate the proxy that sent them. The trust boundary must be enforced by network infrastructure and reverse proxy configuration.

## 4. Configuring the Reverse Proxy to Overwrite Headers

Example Nginx configuration at an edge proxy that receives client connections directly:

```nginx
server {
    listen 443 ssl;
    server_name portal.example.com;

    # ssl_certificate and ssl_certificate_key are configured here.

    location / {
        proxy_pass http://spring_app_upstream;
        proxy_set_header Host $host;

        # Overwrite forwarded headers with details observed by the proxy.
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Host $host;
        proxy_set_header X-Forwarded-Port $server_port;
        proxy_set_header X-Forwarded-For $remote_addr;

        # Do not forward an unnormalized Forwarded header.
        proxy_set_header Forwarded "";
    }
}
```

This example assumes an edge proxy directly observing the client's address. If a CDN, WAF, or load balancer sits in front of Nginx, `$remote_addr` will be that previous hop's address. In that setup, configure Nginx trusted real-IP sources to trust only known proxy address ranges, and regenerate headers along the normalized chain. Never configure "trust all sources" to accept IPs from arbitrary client headers.

In multi-proxy topologies, map out the hop sequence and define which proxy may append or overwrite each header. Only the component at the trust edge may accept initial values from the client connection; downstream hops must follow a consistent contract.

If the application is mounted under a prefix—for example, externally `/portal` while the backend serves `/`—the proxy may send `X-Forwarded-Prefix`. Enable prefix handling only if the application needs to build URLs with the public prefix; misconfiguration can duplicate or drop path segments.

## 5. Enabling Forwarded Header Processing in Spring Boot

Spring Boot provides `server.forward-headers-strategy` to choose how forwarded headers are processed. Common values:

| Value | Behavior |
|---|---|
| `none` | Ignores forwarded headers |
| `native` | Uses the running Servlet container or server's native support |
| `framework` | Uses Spring Framework support such as `ForwardedHeaderFilter` for Servlet or `ForwardedHeaderTransformer` for WebFlux |

Example for a Spring MVC/Servlet application using Spring Session:

```yaml
server:
  forward-headers-strategy: framework

spring:
  session:
    timeout: 30m
```

`framework` requires the proxy to send well-formed headers and the application to accept traffic only from trusted proxies. If using `native`, configure and verify how the underlying container processes forwarded headers. Native behavior varies across Tomcat, Jetty, Undertow, and other servers.

Do not configure multiple layers to process the same headers simultaneously if that applies values twice or misinterprets the proxy chain. Pick one clear mechanism, then inspect the actual request values reaching your controllers.

### 5.1. Servlet and ForwardedHeaderFilter

In the Spring Framework Servlet stack, `ForwardedHeaderFilter` wraps requests so APIs for scheme, host, port, secure flag, and remote address reflect forwarded metadata. Spring Boot can register the filter when `server.forward-headers-strategy=framework`.

If an application does not use Boot auto-configuration and registers the filter manually, ensure it runs before components reading request scheme/host, including Spring Security and redirect/cookie handling. Avoid registering the filter twice.

`ForwardedHeaderFilter` offers a `removeOnly` mode that strips forwarded headers without altering the request. This is useful when the application does not trust those headers and wants to prevent downstream components from accidentally consuming them. It does not replace proxy and firewall configuration.

### 5.2. WebFlux and ForwardedHeaderTransformer

In WebFlux, forwarded headers are handled through `ForwardedHeaderTransformer`, not the Servlet `ForwardedHeaderFilter`. When Spring Boot sets `server.forward-headers-strategy=framework`, Boot can configure the appropriate transformer.

Do not add a Servlet filter to a purely reactive WebFlux application. Verify that `ServerHttpRequest` after transformation carries the right scheme, host, and remote address while keeping operations inside the reactive pipeline.

## 6. Impact on `request.isSecure` and Session Cookies

Spring Session issues session IDs via cookies or another resolver. With cookies, the `Secure` attribute instructs the browser to transmit the cookie only over HTTPS. If TLS terminates at the proxy while the application sees internal HTTP, a serializer relying on `request.isSecure()` might omit `Secure` unexpectedly.

With `DefaultCookieSerializer`, `useSecureCookie` can be configured explicitly:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.CookieSerializer;
import org.springframework.session.web.http.DefaultCookieSerializer;

@Configuration
class SessionCookieConfiguration {

    @Bean
    CookieSerializer cookieSerializer() {
        DefaultCookieSerializer serializer = new DefaultCookieSerializer();
        serializer.setCookieName("__Host-SESSION");
        serializer.setCookiePath("/");
        serializer.setUseSecureCookie(true);
        serializer.setUseHttpOnlyCookie(true);
        serializer.setSameSite("Lax");
        // Omit Domain: keeps the cookie host-only.
        return serializer;
    }
}
```

Cookie names prefixed with `__Host-` require `Secure`, `Path=/`, and no `Domain` attribute per browser specifications supporting this prefix. Even if you choose a different cookie name, keep `Secure` and `HttpOnly` enabled for HTTPS production deployments. Configure `SameSite` to fit the application's login and integration flows.

`setUseSecureCookie(true)` forces cookies to be issued with `Secure` even when the backend sees HTTP. This is usually the cleanest option for HTTPS-only production environments. If the application must also serve HTTP in local development, use a separate profile; never weaken production settings for local convenience.

If letting the serializer infer `Secure` from `request.isSecure()`, verify forwarded headers are processed before Spring Session writes the cookie. Do not check YAML alone; inspect the actual `Set-Cookie` header flowing through the proxy.

## 7. Cookies, SameSite, and Authentication Flows

Session cookie attributes should be chosen alongside authentication policies:

| Attribute | Purpose | Typical Setting |
|---|---|---|
| `Secure` | Transmit cookie only over HTTPS | Enabled in production |
| `HttpOnly` | Prevent JavaScript from reading the session cookie via cookie APIs | Enabled for session cookies |
| `SameSite=Lax` | Restricts sending cookies on many cross-site requests | Fits most standard web applications |
| `SameSite=Strict` | Stricter restriction on cross-site cookies | May break inbound links from external sites and login callbacks |
| `SameSite=None` | Allows cookies in cross-site contexts | Requires `Secure` and appropriate CSRF protection |
| `Path` | Limits URL paths receiving the cookie | `/` when the cookie spans the whole application |
| `Domain` | Expands host scope receiving the cookie | Prefer omitting for host-only when possible |

If using OAuth2/OIDC login redirecting through an identity provider, test real callbacks before choosing `SameSite=Strict`. If a flow requires cookies in a cross-site context, `SameSite=None; Secure` and matching CSRF settings may be needed. Do not weaken `SameSite` globally just to fix an unanalyzed callback issue.

`Secure` protects the cookie in transit between the browser and server over HTTPS; it does not encrypt session data in Redis/JDBC and does not protect the proxy-to-app leg if that leg uses HTTP over an untrusted network.

## 8. Spring Security and HTTPS Redirects

Spring Security can require requests to use HTTPS. Example with modern Spring Security on Servlet:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class WebSecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http.requiresChannel(channel ->
                channel.anyRequest().requiresSecure());
        return http.build();
    }
}
```

If the application sits behind a TLS-terminating proxy without processing forwarded headers, Spring Security can see HTTP and redirect endlessly to HTTPS even though the browser is already using HTTPS. This is a common redirect loop.

To fix it:

1. The proxy must set `X-Forwarded-Proto` or `Forwarded: proto=https` matching the external connection.
2. The application must handle forwarded headers using one consistent strategy.
3. The backend accepts requests only from trusted proxies.
4. Verify `request.isSecure()` or request scheme after the filter/transformer executes.
5. Test external HTTP-to-HTTPS redirects and HTTPS requests through the proxy to confirm no loop occurs.

HSTS can be enabled on the reverse proxy or via Spring Security response headers. When TLS terminates at the proxy, configuring HSTS at the edge is often convenient because the proxy controls public responses. Enable `includeSubDomains` only when all relevant subdomains support HTTPS; an overly broad HSTS policy can break access to unready hosts.

## 9. Host Headers and Building Absolute URLs

Forwarded host affects URLs generated by the application, such as post-login redirects, confirmation links, or password-reset links. If the application trusts `X-Forwarded-Host` from untrusted clients, attackers can trick the application into generating links pointing to an attacker-controlled domain.

Safeguards:

- Have the proxy overwrite `Host`/`X-Forwarded-Host` with the routed, allowed host.
- Maintain a public domain allowlist inside the application for sensitive URLs such as password resets or verification emails.
- Never build security-sensitive emailed links from an unvalidated request host.
- Check `X-Forwarded-Prefix` if the proxy mounts under a path; avoid broken redirects or path traversal from untrusted prefixes.
- Never allow arbitrary hosts simply because a forwarded-header strategy is enabled.

## 10. Identifying Client Addresses Through Multiple Proxies

`X-Forwarded-For` can hold multiple addresses appended by successive proxies. Example:

```http
X-Forwarded-For: 198.51.100.24, 203.0.113.10
```

The first address can be the original client and later entries intermediate proxies, but only when the chain is constructed by trusted proxies following known rules. If a client can send the initial header unchecked, the first value can be forged.

Do not blindly take the first element of `X-Forwarded-For` as the client IP in all cases. Configure trusted proxy ranges/hop counts in the component parsing the chain. If using native container support or an IP-resolution library, verify exact selection rules and which proxies are trusted.

Client addresses behind proxies are useful for auditing, rate limiting, and troubleshooting, yet never replace user authentication. Legitimate users can change IPs via mobile networks, VPNs, or NAT; a single IP can also represent many users.

## 11. TLS Between the Proxy and Application

If the proxy sends HTTP to the application, the internal path must stay within a controlled network boundary. When traffic traverses multiple subnets, clusters, or cloud accounts, consider TLS re-encryption to protect session and authentication data on the internal hop.

With TLS re-encryption:

- The proxy verifies the backend certificate to prevent connecting to the wrong server.
- The backend can verify the proxy's client certificate if using mTLS.
- Certificate rotation must run before existing certificates expire.
- Health checks and readiness probes must use the matching scheme/certificate policy.
- Forwarded headers are still needed if the application needs the public scheme/host or original client IP.

Never treat an internal HTTPS connection as a reason to trust arbitrary forwarded headers. Direct clients or compromised workloads can still send spoofed headers if the network and proxy do not restrict origins.

## 12. Environment-Specific Configuration

Separate production, staging, and local configurations to avoid sharing cookie/TLS policies across distinct environments.

Example production configuration:

```yaml
server:
  forward-headers-strategy: framework

spring:
  session:
    timeout: 30m
```

In production, the reverse proxy must overwrite forwarded headers and the backend must accept traffic only from the proxy. The cookie serializer can explicitly enforce `Secure=true`.

Example local environment without TLS termination:

```yaml
server:
  forward-headers-strategy: none
```

If running HTTPS directly locally, keep `Secure` cookies enabled. If local development uses plain HTTP, configure a development-only cookie profile; never carry that setting into production profiles. In staging, mirror the production proxy and TLS architecture closely to catch redirect loops or missing `Secure` flags before release.

## 13. Testing Forwarded Headers and Session Cookies

Tests should pass through a real reverse proxy or equivalent test proxy, not merely hit the application directly. Key test cases:

1. **HTTPS termination:** send an HTTPS request to the proxy and verify the app observes `https` scheme and `isSecure() == true`.
2. **Secure cookie:** create a session via the proxy and verify `Set-Cookie` contains `Secure`, `HttpOnly`, `SameSite`, and the expected `Path`.
3. **External HTTP request:** verify the proxy redirects HTTP to HTTPS or the app enforces secure-channel rules as designed.
4. **Redirects:** verify login, logout, and OAuth2 callbacks do not create redirect loops or leak internal backend URLs.
5. **Host spoofing:** send a forged `X-Forwarded-Host` from the client; verify the proxy overwrites it and the app never emits links using the forged host.
6. **Proto spoofing:** send `X-Forwarded-Proto: https` over an HTTP connection; verify the proxy normalizes it to the real scheme.
7. **IP spoofing:** send a forged `X-Forwarded-For`; verify the app trusts only the proxy-normalized chain.
8. **Direct backend access:** attempt connecting straight to the app from an unauthorized network; firewall/network policies must reject it.
9. **Multi-hop proxy:** test proxy chains with configured hop counts and trusted ranges.
10. **WebFlux:** if using the reactive stack, verify `ForwardedHeaderTransformer` applies scheme/host accurately with no stray Servlet filter.
11. **Cookie logout:** verify the cookie is cleared with matching `Path`/`Domain` and attributes.
12. **Rolling deployment:** confirm every node emits identical cookies and redirects while alternating requests through the load balancer.

In tests, record the normalized scheme, secure flag, host, and remote address. Redact cookies/session IDs from logs and test reports. Never store raw headers containing credentials in CI artifacts.

## 14. Common Issues and Troubleshooting

| Symptom | Possible Cause | What to Check |
|---|---|---|
| Session cookie lacks `Secure` | Backend sees HTTP and serializer infers from `isSecure()` | Check forwarded strategy, filter order, and `Set-Cookie`; consider `Secure=true` in production |
| Infinite HTTPS redirect loop | Spring Security sees HTTP scheme on the backend | Check `X-Forwarded-Proto`, proxy overwrite rules, and framework/native strategy |
| Redirect points to internal host | `Host`/forwarded host not forwarded properly | Configure proxy host headers and inspect generated URLs |
| Client spoofs IP address | App trusts `X-Forwarded-For` from untrusted sources | Block direct backend access, normalize headers at edge, and configure trusted proxies |
| Password reset URL contains rogue domain | App blindly trusts `X-Forwarded-Host` | Enforce a public domain allowlist and proxy host overwriting |
| `request.isSecure()` differs across nodes | Instances use different strategies or proxy configs | Sync configuration and inspect processed requests across every node |
| Cookie omitted in OAuth2 callback | Unsuitable `SameSite` or wrong domain/path | Inspect callback flow, `SameSite`, and cookie scope |
| WebFlux ignores forwarded scheme | Registered only a Servlet filter or transformer not enabled | Use `ForwardedHeaderTransformer`/Boot framework strategy |
| Headers applied twice | Both native container and framework filter process the same headers | Pick one strategy and verify container config |

## 15. Deployment Principles

- Clarify whether TLS terminates at the proxy or re-encrypts; protect the proxy-to-app hop according to network trust.
- Trust forwarded headers only from trusted proxies; filters/transformers do not authenticate header senders.
- Edge proxies must strip or overwrite client-supplied `Forwarded`/`X-Forwarded-*` values.
- Block direct access to the backend from untrusted networks.
- Choose one handling mechanism: `server.forward-headers-strategy=none`, `native`, or `framework`; avoid duplicate processing.
- Use `ForwardedHeaderFilter` for Servlet and `ForwardedHeaderTransformer` for WebFlux when using the `framework` strategy.
- Enable `Secure` and `HttpOnly` on production session cookies; configure `SameSite` to fit authentication flows.
- Verify redirects, absolute URLs, host, and client IP after proxy headers are normalized.
- Never rely on forwarded IP as the sole authentication check; never build sensitive links from arbitrary hosts.
- Test HTTPS through the proxy, header spoofing, cookie flags, redirects, multi-hop chains, and every node behind the load balancer.
