# Reverse Proxies, HTTPS Information, and Trusted Header Sources

In production environments, a Spring application usually does not terminate HTTPS connections directly from browsers. A reverse proxy or load balancer receives the TLS connection and forwards the request to the application over an internal network. As a result, the application may receive an HTTP connection even though the external user is connecting over HTTPS. If Spring does not know the original request was HTTPS, the application may generate redirects with the wrong scheme or issue session cookies missing the `Secure` attribute.

Reverse proxies typically pass original connection details through headers such as `Forwarded` or `X-Forwarded-Proto`. Spring Boot can process these headers via Servlet container mechanisms or a framework filter. However, forwarded headers are trustworthy only when they originate from a proxy controlled by the system. If the application blindly trusts headers sent by arbitrary clients, an attacker can spoof the scheme, host, or source address and subvert security decisions.

## 1. Why Does the Application Need to Know the Original Request Was HTTPS?

A request can travel through several hops:

1. The browser opens an HTTPS connection to the reverse proxy's public port.
2. The proxy decrypts TLS and forwards the request to the Spring application over HTTP on a private network.
3. The application receives an HTTP connection and, without additional information, sees `request.isSecure()` as `false`, the scheme as `http`, and the port potentially as an internal port.

At the application layer, request values can be used to decide many behaviors:

- Whether the session cookie is issued with the `Secure` attribute.
- Whether absolute redirects are constructed with `https://` or `http://`.
- Which host and port are used for callback URLs, email verification links, or URLs generated in responses.
- Whether certain security mechanisms treat the request as a secure connection.
- Which scheme, host, or client address is recorded in logs, audits, and telemetry.

If the application sees only internal HTTP, it may issue session cookies without `Secure`, allowing the browser to send cookies over HTTP connections if an accessible path exists. The application may also generate redirects back to HTTP, causing redirect loops with the proxy or weakening protection when users follow those links.

`Secure` on a cookie instructs the browser to send the cookie only over a secure connection according to browser rules. This attribute protects cookie transport on the client side; it does not replace TLS, does not encrypt session data in Redis/JDBC, and does not authenticate the proxy. The application still needs TLS configured for external connections and internal network protection between the proxy and backend according to the deployment model.

## 2. Common Forwarded Headers

There are two common header families for describing the original request.

| Header | Typical Information Carried | Example |
| --- | --- | --- |
| `Forwarded` | Standardized by RFC 7239; can carry `for`, `by`, `host`, `proto` | `Forwarded: for=203.0.113.8;proto=https;host=portal.example.com` |
| `X-Forwarded-Proto` | Scheme of the external connection | `https` |
| `X-Forwarded-Host` | Host the client used when calling the proxy | `portal.example.com` |
| `X-Forwarded-Port` | Public port | `443` |
| `X-Forwarded-For` | Client address and potentially proxies in the chain | `203.0.113.8` |
| `X-Forwarded-Prefix` | Public prefix added or stripped by the proxy | `/portal` |

`Forwarded` is the standardized header; `X-Forwarded-*` headers are widely adopted conventions. The system should standardize which format proxies emit and which format the application processes. Avoid having multiple proxy layers emit conflicting values without a clear rule for selecting the trusted element.

For example, a proxy may send:

```http
X-Forwarded-Proto: https
X-Forwarded-Host: portal.example.com
X-Forwarded-Port: 443
X-Forwarded-For: 203.0.113.8
```

Once the headers are processed properly, the application can see the request as if it were sent directly to `https://portal.example.com`, even though the TCP connection between the proxy and the application is HTTP. Servlet APIs such as `getScheme()`, `isSecure()`, `getServerName()`, and `getServerPort()` can reflect the public details confirmed by the proxy.

Do not use `X-Forwarded-For` as user identity. It only describes network addresses along a proxy chain and can be spoofed if the trust boundary is not established properly. User authentication must still rely on the application's authentication mechanisms.

## 3. Establishing a Trust Boundary at the Reverse Proxy

The application should trust forwarded headers only when written or verified by a proxy inside the trust boundary. There are two foundational requirements:

1. External clients must not be able to dictate forwarded values that the backend trusts.
2. The backend must accept requests only from authorized proxies, or have an appropriate proxy/backend connection authentication mechanism.

With a single edge proxy model, the proxy should strip client-supplied forwarded headers and write the values it observes itself. Illustrative Nginx configuration example:

```nginx
location / {
    proxy_pass http://spring_app;

    # Rewrite with the information the proxy actually observes.
    proxy_set_header Host              $host;
    proxy_set_header X-Forwarded-Host   $host;
    proxy_set_header X-Forwarded-Proto  $scheme;
    proxy_set_header X-Forwarded-Port   $server_port;
    proxy_set_header X-Forwarded-For    $remote_addr;
}
```

This is an example for a single trusted edge proxy. If there is a CDN, ingress controller, or multiple reverse proxies in series, design appropriate rules for appending/overwriting the `X-Forwarded-For` and `Forwarded` chains. Do not copy a single-proxy configuration verbatim into a multi-hop architecture without defining which proxy is permitted to supply each piece of information.

At the deployment network layer, restrict direct access to backend ports. If users can call the application directly without going through the proxy, they can send forged forwarded headers. Use security groups, firewalls, network policies, private subnets, or mutual TLS so only authorized proxies can connect to the backend. Hiding the backend port from public DNS is not enough if that port remains reachable from untrusted networks.

If an edge proxy forwards values from an upstream proxy, accept only managed hops and explicitly define the count or list of trusted proxies. A header containing multiple addresses does not by itself prove the first element is the real client. When investigating, compare proxy configuration, network path, and logs at each hop.

## 4. Configuring Forwarded Headers in Spring Boot

Spring Boot provides the `server.forward-headers-strategy` property to choose how forwarded information is handled for Servlet applications. Main options:

| Value | How It Works | When to Use |
| --- | --- | --- |
| `NONE` | Applies no Boot forwarded-header processing | Backend is not behind a proxy or does not trust forwarded headers |
| `NATIVE` | Uses Servlet container support | Container has suitable native support, such as Tomcat `RemoteIpValve` |
| `FRAMEWORK` | Uses Spring Framework's mechanism, typically via `ForwardedHeaderFilter` | Want forwarded headers handled at the framework layer |

Example configuration:

```properties
# Choose one forwarded headers processing strategy
server.forward-headers-strategy=framework
```

With `FRAMEWORK`, `ForwardedHeaderFilter` wraps the request so downstream components see the forwarded scheme, host, port, and related info. The filter must run early enough so components relying on `request.isSecure()` or public URLs receive the right values.

With `NATIVE`, the Servlet container processes forwarded information. Tomcat can use `RemoteIpValve` to update remote address, scheme, port, and secure status based on configured headers. Jetty and Undertow have their own mechanisms depending on version. Check the documentation for the running container and verify trusted proxies are declared accurately.

Choose one authoritative mechanism for processing forwarded headers. Do not arbitrarily enable both native and framework processing simultaneously, as two layers may interpret headers or mutate the request twice. If the deployment environment supplies platform defaults, verify the effective value rather than assuming every environment uses `NONE`.

In Spring Framework, `ForwardedHeaderFilter` handles both the standard `Forwarded` header and supported `X-Forwarded-*` headers. This filter does not create a network trust boundary on its own. If the application accepts requests from untrusted sources, headers can be spoofed before the filter runs. Therefore, proxy configuration and network restrictions remain mandatory.

## 5. Relationship Between request.isSecure() and Session Cookies

Spring Session uses `HttpSessionIdResolver` to determine how to read the session ID from requests and send the ID in responses. With the default cookie resolver, session IDs are exchanged via cookies. `DefaultCookieSerializer` controls cookie attributes such as name, path, domain, `HttpOnly`, `Secure`, `SameSite`, and lifetime.

In `DefaultCookieSerializer`, if `useSecureCookie` is not hardcoded, the serializer may rely on the request's secure status to decide whether to add the `Secure` attribute. Hence, when TLS terminates at the proxy, forwarded headers must be processed properly before Spring Session writes the cookie. If the application sees the internal request as HTTP, the cookie may lack `Secure` even though the external browser uses HTTPS.

You can configure cookies to always use `Secure` in production:

```properties
server.servlet.session.cookie.name=SESSION
server.servlet.session.cookie.http-only=true
server.servlet.session.cookie.secure=true
server.servlet.session.cookie.same-site=lax
```

`server.servlet.session.cookie.secure=true` forces the Servlet session cookie to be marked `Secure`. If configuring `DefaultCookieSerializer` directly, you can call `setUseSecureCookie(true)` per the API of your version. Avoid conflicting Servlet and Spring Session cookie configurations; verify clearly which serializer is actually issuing the cookie.

Example Java serializer configuration when the application uses Spring Session cookies:

```java
@Bean
DefaultCookieSerializer cookieSerializer() {
    DefaultCookieSerializer serializer = new DefaultCookieSerializer();
    serializer.setCookieName("SESSION");
    serializer.setUseHttpOnlyCookie(true);
    serializer.setUseSecureCookie(true);
    serializer.setSameSite("Lax");
    return serializer;
}
```

APIs and how Boot auto-configures the serializer can differ by version and repository type. If using a custom bean, verify that Spring Session actually uses that bean. Do not conclude cookies are secure solely because a `DefaultCookieSerializer` bean exists in the context.

`SameSite` and `Secure` address different concerns. `SameSite=Lax` is usually appropriate for standard web navigation. If a cross-domain authentication flow requires `SameSite=None`, the cookie must have `Secure` per modern browser rules; simultaneously review CSRF, CORS, and callback flows. `HttpOnly` prevents JavaScript from reading the cookie, but does not stop malicious scripts in the browser from sending same-origin requests.

## 6. Host, Redirects, and Cookie Path Behind a Proxy

Beyond scheme, the public host and prefix may also differ from what the backend sees. For example, a proxy receives `/portal/orders` and forwards it to the backend under `/orders`. If the application does not receive the public prefix, redirects or generated URLs may omit `/portal`.

`X-Forwarded-Host`, `X-Forwarded-Port`, and `X-Forwarded-Prefix` can help the framework or container reconstruct the public address. Use them only if the proxy is responsible for writing those values and the application trusts the right proxy. For cookies, `Path` and `Domain` must match the URL visited by the browser. A cookie with an overly narrow path or wrong domain may not be sent on the next request, causing the application to repeatedly create new sessions.

Do not use a client-supplied host to construct sensitive absolute links such as password reset URLs, callback URLs, or email verification links. If forwarded host is unprotected, an attacker can generate links containing their own domain and trick recipients. For critical URLs, use an explicitly configured public base URL or validate the host against an allowlist.

If the proxy forwards `X-Forwarded-Prefix`, confirm the framework/container handles the prefix properly and the intended cookie path is still emitted. Do not manually prepend the prefix at multiple layers simultaneously, which can produce duplicated paths such as `/portal/portal/...`.

## 7. HSTS, TLS Between Hops, and Protecting the Session ID

HTTPS on the browser-to-proxy leg protects cookies over public networks. The proxy-to-backend connection also needs protection commensurate with the environment's sensitivity. On shared internal networks or where interception is a risk, consider internal TLS or mutual TLS to prevent third parties from eavesdropping or impersonating the proxy.

HTTP Strict Transport Security (HSTS) is a header emitted by the application or proxy so browsers prefer HTTPS for the domain for a declared duration. If TLS terminates at the proxy, decide which layer emits HSTS and ensure the header is sent only over valid HTTPS connections. HSTS does not replace the cookie's `Secure` attribute and does not make forwarded headers trustworthy.

A session ID is a bearer credential: anyone holding a valid ID may be treated as the session owner. Therefore:

- Transmit session cookies only over HTTPS in production.
- Set `HttpOnly`, `Secure`, and `SameSite` according to application flows.
- Never put session IDs into URLs, query strings, or logs.
- Never let clients dictate the scheme/host the backend trusts via forwarded headers.
- Restrict direct access to the backend and use controlled proxies.
- Rotate the session ID after authentication and invalidate sessions on logout or when revocation is required.

## 8. End-to-End Deployment Configuration Example

Suppose the browser visits `https://portal.example.com`, Nginx terminates TLS and proxies requests to Spring Boot on a private network. A typical configuration aligns three parts:

**At the proxy:** overwrite forwarded headers with information observed by the proxy; never pass through raw client-supplied values unchanged. Restrict backend ports so only authorized proxies can connect.

**At Spring Boot:** select one forwarded-header processing strategy suited to the container:

```properties
server.forward-headers-strategy=framework

server.servlet.session.cookie.name=SESSION
server.servlet.session.cookie.http-only=true
server.servlet.session.cookie.secure=true
server.servlet.session.cookie.same-site=lax
```

**At Spring Session:** verify the active cookie serializer and that the session repository is Redis or JDBC as configured. Do not create redundant serializers or filters if Boot already configures them properly. Inspect actual responses to confirm cookies carry `Secure`, `HttpOnly`, `SameSite`, and the expected path/domain.

After deployment, requests reaching the application should show `request.getScheme()` as `https`, `request.isSecure()` as `true`, and host/port reflecting the public address if downstream components need them. These values are trustworthy only when the application accepts requests from a verified proxy and the proxy rewrites headers accurately.

## 9. Testing and Diagnostics

Do not test solely by calling the backend endpoint directly. Test through the exact production path: browser or HTTP client → proxy → application. Important scenarios include:

| Scenario | What to Verify |
| --- | --- |
| HTTPS access through proxy | Backend receives a secure request after forwarded headers are processed |
| Proxy forwards HTTPS to HTTP backend | Session cookie still has `Secure` |
| Send request with forged `X-Forwarded-Proto: http` header from client | Edge proxy overwrites or strips it; backend does not trust forged value |
| Send conflicting `Forwarded` and `X-Forwarded-*` headers | Unified processing configuration, no unexpected interpretation |
| Post-login redirect | Scheme, host, port, and prefix match the public address |
| Cookie path/domain | Browser sends cookie on the next request |
| Direct backend call from untrusted network | Connection is blocked or cannot spoof a trusted proxy |
| Multiple proxies in series | Only authorized hops influence request metadata |

You can inspect responses with HTTP tools or the browser Network tab. Examine `Set-Cookie` and verify attributes rather than just checking the cookie name. Verify the next request sends that cookie and the application restores the same session.

When debugging is needed, temporarily log `scheme`, `isSecure`, host, port, and remote address after forwarded-header processing. Never log the session cookie value. Compare proxy logs with backend logs to identify at which layer headers were dropped, overwritten, or overly trusted. If using Tomcat native processing, check `RemoteIpValve` configuration and the internal/trusted proxies list; if using `FRAMEWORK`, verify the filter is registered and runs before components creating redirects/cookies.

## 10. Common Errors

**Session cookie lacks `Secure` even though the browser uses HTTPS.** The backend may be seeing the request as HTTP. Check whether the proxy sends `X-Forwarded-Proto: https` or `Forwarded: proto=https`, Boot's forwarded-headers strategy, filter order, and serializer configuration. In production, you can force `secure=true` to protect cookies even if scheme detection fails; still fix forwarded processing so redirects and other API requests accurately reflect HTTPS.

**Redirects revert to HTTP or create loops.** The application is not recognizing the public scheme correctly or the proxy has inconsistent redirect rules. Check `request.isSecure()`, the scheme after forwarded-header processing, and redirect logic in the proxy. Do not fix this by trusting arbitrary client-sent headers.

**Host or callback URL shows an unexpected domain.** Check whether `Host` and `X-Forwarded-Host` can be controlled by clients. Configure a host allowlist or fixed public base URL for sensitive links; configure the proxy to rewrite forwarded host.

**Application works behind load balancer but fails when called directly.** The backend may be trusting forwarded headers that only the proxy should supply. Block direct access to the backend; if development environments need direct calls, use a separate configuration with an explicit trust policy.

**Cookie is sent with the wrong path or domain.** Inspect `X-Forwarded-Prefix`, context path, `CookieSerializer`, `Path`, and `Domain`. Ensure the proxy does not append the prefix multiple times and that the cookie matches the public URL.

**Client address in logs is wrong or easily spoofed.** Review the proxy chain and `X-Forwarded-For` handling. Trust only addresses appended by proxies in the trusted list; never use incoming header values as proof of identity.

## 11. Pre-Production Checklist

- Clearly identify which proxy terminates TLS and which network carries proxy-to-backend requests.
- Allow only trusted proxies to connect to the backend; strip or overwrite client-supplied forwarded headers.
- Choose exactly one forwarded-headers processing mechanism: `NONE`, `NATIVE`, or `FRAMEWORK`.
- Confirm `request.isSecure()`, scheme, host, and port reflect the public address after processing.
- Enforce `Secure` and `HttpOnly` on session cookies; select appropriate `SameSite`, `Path`, and `Domain`.
- Test `Set-Cookie`, redirects, callback URLs, cookie paths, and subsequent requests through the proxy.
- Test forged headers, conflicting headers, and direct calls to the backend.
- Do not write session IDs or full cookies to logs; protect the proxy/backend leg per environment requirements.

When the proxy, trust boundary, and Spring Boot are configured consistently, the application accurately recognizes that original requests used HTTPS and issues secure session cookies. This allows Spring Session to continue managing centralized sessions via Redis or JDBC regardless of whether TLS terminates at the application or at the reverse proxy.
