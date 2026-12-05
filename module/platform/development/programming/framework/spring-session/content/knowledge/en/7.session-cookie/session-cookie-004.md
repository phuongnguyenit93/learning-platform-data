# Path, Domain, Host-Only, and Browser Cookie Transmission Scope

Spring Session identifies a session using a session ID typically transmitted via a cookie. A browser does not send every cookie on every request: it checks host, path, protocol, expiration, and cookie policies before adding the cookie to the Cookie header. Therefore, Path and Domain configuration determines which requests can carry the session ID to the application.

Cookie scope directly affects whether the application can look up the session again. A cookie that is too narrow may not be sent to endpoints that need the session. A cookie that is too broad can cause the session ID to be sent to applications or subdomains that should not access it. With Spring Session, choose a scope that matches the hostname and context path the browser actually uses.

## 1. How Does the Browser Decide to Send a Cookie?

When the server creates a cookie, the response usually contains a Set-Cookie header. The browser stores the cookie along with attributes such as name, value, host/domain, path, expiration, Secure, HttpOnly, and SameSite. On subsequent requests, the browser selects matching cookies and sends them in the Cookie header.

Example response:

~~~http
HTTP/1.1 200 OK
Set-Cookie: SESSION=abc123; Path=/shop; Secure; HttpOnly; SameSite=Lax
~~~

When the browser sends a request to https://shop.example.com/shop/cart, the SESSION cookie can be sent because the host and path match, the connection uses HTTPS, and the SameSite policy permits that request. A request to https://shop.example.com/api/orders does not match Path=/shop, so the browser does not send this cookie.

The main conditions include:

1. The request host must match the cookie's host/domain scope.
2. The request path must match the cookie's Path.
3. A cookie with Secure is sent only over a secure connection, typically HTTPS.
4. The cookie must not be expired or deleted.
5. The SameSite policy and browser-specific rules must allow sending the cookie in that request context.

HttpOnly controls JavaScript access to the cookie; this attribute does not prevent the browser from sending the cookie in HTTP requests. Secure controls the transport protocol. SameSite partially controls sending cookies in cross-site contexts. These attributes serve different roles from Path and Domain.

## 2. What Is a Host-Only Cookie?

A cookie is host-only when the server creates the cookie without a Domain attribute. The browser sends that cookie only to the exact host that set it. A cookie created by shop.example.com will be sent to shop.example.com, but will not automatically be sent to api.example.com, admin.example.com, or example.com.

Example:

~~~http
Set-Cookie: SESSION=abc123; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

The header above has no Domain, so the cookie is host-only. This is usually the appropriate choice when an application runs on a single hostname and has no need to share session cookies with other subdomains.

Host-only helps restrict where the session ID is sent. If an application runs only at shop.example.com, omitting Domain avoids sending that cookie to subdomains such as blog.example.com or support.example.com.

Note: host-only does not mean the cookie is restricted to a single port. Cookies are not isolated by port. HTTP services running on shop.example.com:443 and shop.example.com:8443 can fall under the same cookie host scope; other attributes such as Secure, Path, and browser policies still apply.

## 3. Domain Cookies and Domain Matching

If the server declares a Domain attribute, the browser can send the cookie to the host that set it and to subdomains matching that domain. For example, an application at shop.example.com issues:

~~~http
Set-Cookie: SESSION=abc123; Domain=example.com; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

The cookie can be sent to:

- example.com
- shop.example.com
- api.example.com
- admin.example.com
- a.b.example.com

The cookie is not sent to other-example.com or example.net, because those hosts do not match the domain example.com.

Browsers check the domain according to the domain-match rule: the host must equal the cookie domain or end with the cookie domain at an appropriate dot boundary. Thus badexample.com does not match example.com, whereas api.example.com can match.

A few points to remember:

- Domain=example.com expands scope to matching subdomains.
- A leading dot such as .example.com is ignored by modern browsers; it does not create a different domain mode.
- A server cannot set a cookie for a domain that is not the current domain or a valid parent domain of it.
- Browsers reject invalid Domains, such as public suffixes like com or co.uk.
- The Domain attribute does not include a port.

Configure Domain only when there is a need to share cookies across multiple hosts. A broad Domain cookie can cause the session ID to be sent to subdomains operated by another team or subdomains with weaker security configurations. If a subdomain is compromised or hosts an untrusted application, a wide cookie scope increases the impact of an incident.

## 4. Comparing Host-Only and Domain Cookies

Suppose the application creates a cookie from shop.example.com:

| Request host | Without Domain (host-only) | Domain=example.com |
| --- | --- | --- |
| example.com | Not sent | Sent |
| shop.example.com | Sent | Sent |
| api.example.com | Not sent | Sent |
| admin.example.com | Not sent | Sent |
| example.net | Not sent | Not sent |
| badexample.com | Not sent | Not sent |

For Spring Session applications, host-only is usually the safe starting point when an application is served on a single hostname. Switch to a Domain cookie only when the architecture genuinely requires subdomains to receive the same session ID and those subdomains belong to the same trust boundary.

Sharing a cookie across subdomains does not automatically share session data. Applications receiving the same cookie still need compatible configurations and access to the same repository if they need to use the same session. Conversely, two applications sharing Redis but using host-only cookies on different hosts still might not receive the same session ID from the browser.

## 5. Path Cookies and Path Matching

The Path attribute restricts the request paths to which the browser will send the cookie. Example:

~~~http
Set-Cookie: SESSION=abc123; Path=/shop; Secure; HttpOnly; SameSite=Lax
~~~

This cookie is sent to /shop, /shop/, /shop/cart, and /shop/orders/123. It is not sent to /api, /admin, or /shopping.

The path-match rules can be understood as follows:

- If the request path equals the cookie path, it matches.
- If the request path starts with the cookie path and the next character is /, it matches.
- If the cookie path does not end with /, a prefix that only matches part of a directory name is not enough to match.

| Cookie Path | Request path | Matches? |
| --- | --- | --- |
| / | /shop/cart | Yes |
| /shop | /shop | Yes |
| /shop | /shop/cart | Yes |
| /shop | /shopping | No |
| /shop/ | /shop/cart | Yes |
| /shop/ | /shop | No |
| /api | /api/orders | Yes |
| /api | /shop/cart | No |

If Path is not declared, the browser computes a default-path based on the path of the request that created the cookie. For example, a cookie created from a /shop/cart/add request may receive default-path /shop/cart. The default path depends on the request URL at issuance time, so you should not rely on it when the application has an explicit endpoint structure. Setting Path explicitly makes behavior much more predictable.

Path=/ means the cookie is sent to all paths on matching hosts. Path=/shop limits the cookie to the /shop area of that host. If the same host serves multiple applications at different context paths, a narrow Path can avoid sending one application's session cookie to another application's endpoints.

### Path Is Not a Security Boundary

Do not use Path to isolate applications as if they were on independent origins. Applications on the same host can still pose interaction risks via same-origin JavaScript, server configuration, redirects, or application bugs. Path primarily controls whether the browser automatically sends cookies based on URL; it does not replace authentication, authorization, HttpOnly, Secure, or separating applications onto distinct hostnames when a security boundary is needed.

If two applications on the same host use the same cookie name with different Paths, the browser can store both cookies and send multiple pairs with the same name in a request matching both paths. The server may behave unexpectedly when duplicate cookie names are present. Use distinct cookie names or design consistent Paths, avoiding reliance on the ordering of duplicate cookie names.

## 6. Combining Domain and Path

Domain and Path are evaluated together. Domain determines which hosts can receive the cookie; Path determines which paths on those hosts can receive the cookie.

Example:

~~~http
Set-Cookie: SESSION=abc123; Domain=example.com; Path=/shop; Secure; HttpOnly; SameSite=Lax
~~~

The cookie can be sent to /shop on example.com, shop.example.com, or api.example.com, provided the request meets the remaining conditions. It is not sent to /admin on those hosts, nor is it sent to other.example.net.

Example matrix:

| Request URL | Domain matches? | Path matches? | Cookie sent? |
| --- | --- | --- | --- |
| https://shop.example.com/shop/cart | Yes | Yes | Yes |
| https://api.example.com/shop/items | Yes | Yes | Yes |
| https://admin.example.com/admin | Yes | No | No |
| https://example.com/shop | Yes | Yes | Yes |
| https://other.example.net/shop | No | Yes | No |

If a host-only cookie is created at shop.example.com with Path=/shop, only URLs with the exact host shop.example.com and a matching path receive the cookie.

## 7. Configuring Path and Domain in Spring Session

In Servlet applications using Spring Session, you can configure cookies with a CookieSerializer bean. DefaultCookieSerializer lets you set the cookie name, Path, Domain, and related attributes.

### Host-only Case

If the application runs only at shop.example.com and is deployed under context path /shop, you can configure:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.CookieSerializer;
import org.springframework.session.web.http.DefaultCookieSerializer;

@Configuration
class SessionCookieConfiguration {

    @Bean
    CookieSerializer cookieSerializer() {
        DefaultCookieSerializer serializer = new DefaultCookieSerializer();
        serializer.setCookieName("SHOPSESSION");
        serializer.setCookiePath("/shop");
        serializer.setUseHttpOnlyCookie(true);
        serializer.setUseSecureCookie(true);
        serializer.setSameSite("Lax");
        // Do not call setDomainName(): the cookie is host-only.
        return serializer;
    }
}
~~~

Because Domain is not set, the cookie is restricted to the issuing host. Path=/shop limits the cookie to requests with matching paths. If the application runs at the root context, choose an appropriate Path such as /. If the application sits behind a reverse proxy and the external URL differs from the internal context path, configure according to the URL seen by the browser and test through the proxy.

### Case Where Cookie Sharing Across Subdomains Is Needed

Set Domain only when multiple subdomains genuinely need the same session ID and share a trust boundary:

~~~java
@Bean
CookieSerializer sharedSessionCookieSerializer() {
    DefaultCookieSerializer serializer = new DefaultCookieSerializer();
    serializer.setCookieName("SHAREDSESSION");
    serializer.setCookiePath("/");
    serializer.setDomainName("example.com");
    serializer.setUseHttpOnlyCookie(true);
    serializer.setUseSecureCookie(true);
    serializer.setSameSite("Lax");
    return serializer;
}
~~~

With this configuration, the cookie is issued with Domain example.com and can be sent to matching subdomains. All hosts that need to use the same session must connect to a shared repository, use compatible namespaces, and handle authentication consistently. If you only want the cookie used for one host, omit the setDomainName() call.

Do not set Domain to a parent domain simply because applications belong to the same organization or DNS zone. Each subdomain may have different operating teams, lifecycles, and trust levels. Widening the cookie domain can cause the session ID to be sent to more systems than intended.

## 8. Cookies by Context Path and Multiple Applications on the Same Host

Suppose one server serves two applications:

- Storefront application at https://example.com/shop
- Admin application at https://example.com/admin

If both use a cookie named SESSION and Path /, the browser can send that cookie to both applications. If each application has its own repository, the other application may fail to find the session or overwrite the cookie when issuing a new session.

This can be handled by:

1. Using distinct cookie names, such as SHOPSESSION and ADMINSESSION.
2. Choosing corresponding Paths such as /shop and /admin if the architecture permits.
3. Separating hosts into shop.example.com and admin.example.com when a clearer host boundary is needed.
4. Sharing Domain and session repository only if the two applications are designed to share the same identity and session state.

Do not assume Path completely replaces separating hostnames. Path is useful for limiting which requests receive a cookie, but the same host is still the same origin for many browser security mechanisms.

## 9. Deleting or Modifying Cookies When Changing Scope

Browsers identify cookies by name, domain, and path. When deleting a cookie, the response needs to issue a cookie with the same name, an expired lifetime, and a scope matching the old cookie. If the old cookie was created with Domain=example.com; Path=/shop, deleting only a host-only cookie or using Path=/ may fail to remove the old entry.

Example of deleting a cookie with the matching scope:

~~~http
Set-Cookie: SESSION=; Domain=example.com; Path=/shop; Max-Age=0; Secure; HttpOnly; SameSite=Lax
~~~

When changing from host-only to a Domain cookie or changing Path, the browser may keep the old cookie alongside the new cookie. During migration:

- Issue the new cookie with the chosen scope.
- Delete the old cookie using the exact old name and scope.
- Inspect the request Cookie header to detect cases with multiple cookies sharing the same name.
- Consider forcing re-login if session IDs cannot be migrated safely.

When using Spring Session, ensure the cookie-deletion configuration in the logout flow is compatible with the active CookieSerializer. If you changed the name, Path, or Domain, inspect the logout response and confirm the old cookie actually disappears from the browser's cookie jar.

## 10. Testing Cookie Scope

Test with a real browser or an HTTP client that manages cookies. In Developer Tools, open the Application/Storage tab to inspect stored cookies and their Domain, Path, Secure, HttpOnly, and SameSite columns. In the Network tab, inspect Set-Cookie on responses and Cookie on subsequent requests.

With curl, you can save cookies to a cookie jar and resend them:

~~~bash
curl -i -c cookies.txt https://shop.example.com/shop
curl -i -b cookies.txt https://shop.example.com/shop/cart
curl -i -b cookies.txt https://shop.example.com/api
curl -i -b cookies.txt https://api.example.com/shop
~~~

These commands produce meaningful results only when the hostname points to an accessible test environment with valid TLS certificates. Observe the request Cookie header or use verbose mode to verify which URLs receive the cookie. Do not share the cookie jar because it may contain a valid session ID.

A test suite should include:

| Case | Result to Verify |
| --- | --- |
| Host-only at shop.example.com | Cookie is sent to the exact host |
| Request to api.example.com with host-only cookie | Cookie is not sent |
| Domain cookie example.com | Cookie is sent to matching subdomains |
| Request path /shop/cart with Path /shop | Cookie is sent |
| Request path /shopping with Path /shop | Cookie is not sent |
| Path / | Cookie matches all paths on matching host/domain |
| HTTP with Secure cookie | Browser does not send cookie |
| Logout | Cookie with old scope is deleted and session is invalidated |

Test further through the reverse proxy if the application is exposed under a hostname or context path different from internal configuration. Specifically inspect the cookie Path in responses after proxy URL rewriting. A configuration that works directly on localhost is not guaranteed to work through the production domain.

## 11. Common Errors and Troubleshooting

| Symptom | Possible Cause | Where to Check |
| --- | --- | --- |
| Login succeeds but next request loses session | Cookie Path does not match next endpoint | Inspect Path in Set-Cookie and request URL |
| Subdomain does not receive cookie | Cookie is host-only or Domain does not cover subdomain | Check whether a Domain cookie is needed |
| Cookie is sent to unrelated application | Domain is too broad or Path is / on the same host | Narrow Domain/Path, separate cookie names or hostnames |
| Two cookies exist with the same name | Application changed Path/Domain without deleting old cookie | Inspect cookie jar and delete with old scope |
| Cookie does not appear on local HTTP | Cookie has Secure attribute | Use HTTPS or separate local configuration |
| Application behind proxy does not receive session | External path/host differs from application configuration | Inspect response headers and public URL through proxy |

When investigating, do not check only whether the cookie exists in the browser. Check all three points: what scope the server issued in Set-Cookie, which cookies the browser stored, and what Cookie header the request actually sent. Then confirm the Spring Session instance receiving that ID can read the session from the repository.

## 12. Scope Selection Guidelines

- Prefer host-only by omitting Domain when only a single hostname needs the session.
- Set Domain to a parent domain only when subdomains need to share cookies and belong to the same trust boundary.
- Choose Path according to the application's public path; use / when the cookie is genuinely needed for all endpoints on the host.
- Do not treat Path as an authorization mechanism or security boundary.
- Use distinct cookie names if multiple applications on the same host have independent sessions.
- When changing Path or Domain, delete old cookies using the exact old name and scope.
- Test hostname, subdomains, context path, HTTPS, and logout flows through the reverse proxy.

Domain determines which hosts can receive a cookie; omitting it makes the cookie host-only so it is sent only to the issuing host. Path determines which request paths on a matching host can receive the cookie. Choosing both attributes to match the Spring Session architecture ensures browsers send the session ID to the right application, limits cookie exposure, and prevents session loss when requests cross multiple endpoints or subdomains.
