# SameSite, Cross-Site Requests, and Requirements for Using SameSite=None

Session cookies usually carry a session ID for the browser to send back on subsequent requests. When an application is opened from another website, embedded in an iframe, or calls an API on a different domain, the browser may withhold the session cookie even if the cookie is still valid. The `SameSite` attribute controls whether a cookie is sent in same-site or cross-site contexts, directly impacting login, SSO, iframe integrations, and API requests.

Spring Session allows configuring this attribute through `CookieSerializer`. This lesson explains how to distinguish site from origin, the meaning of `Strict`, `Lax`, and `None`, the security requirements of `SameSite=None`, how to configure it in Spring Session, and how to verify it in the browser. It also clarifies the relationship among SameSite, CORS, and CSRF to avoid using `None` more broadly than necessary.

## 1. Site and Origin Are Two Different Concepts

To understand SameSite, first distinguish *site* from *origin*.

- **Origin** consists of scheme, hostname, and port. For example, `https://app.example.com:8443` and `https://api.example.com` are two different origins because their hostnames and ports differ.
- **Site** in how browsers evaluate SameSite is typically based on scheme and registrable domain (eTLD+1), ignoring port. Thus `https://app.example.com` and `https://api.example.com` are usually same-site, yet still cross-origin.

Examples:

| First URL | Second URL | Site Relationship | Origin Relationship |
| --- | --- | --- | --- |
| `https://app.example.com` | `https://api.example.com` | Same-site | Cross-origin |
| `https://app.example.com` | `https://app.example.com:8443` | Same-site | Cross-origin due to different port |
| `https://shop.example.com` | `https://other-company.net` | Cross-site | Cross-origin |
| `https://example.com` | `http://example.com` | Cross-site under schemeful same-site | Cross-origin |

Modern browsers apply the concept of schemeful same-site: differing HTTP/HTTPS schemes can make two URLs cross-site even when their hostnames share the same registrable domain. You should not look only at the domain portion to determine whether a cookie will be sent.

A common point of confusion: a request to an API on another subdomain can be cross-origin yet still same-site. SameSite does not replace CORS policy. CORS determines which origins' JavaScript is allowed to read the response; SameSite determines whether the cookie is sent based on site context.

## 2. The Three SameSite Values

The `SameSite` attribute typically has three main values:

| Value | How the Browser Sends the Cookie | Common Use Cases |
| --- | --- | --- |
| `Strict` | Sent only in same-site contexts; the cookie is usually absent on the initial request initiated from another website | Applications prioritizing maximum restriction on sending cookies via cross-site navigation |
| `Lax` | Sent in same-site contexts and generally allows safe top-level navigations from another site, commonly GET; not sent in most cross-site subresource, iframe, or POST requests | Default choice suitable for many traditional web applications |
| `None` | Allows the cookie to be sent in cross-site contexts if other cookie conditions are met | Iframe integrations, cross-site requests, or callbacks needing cookies on POST |

### 2.1. `SameSite=Strict`

`Strict` restricts the cookie from being sent when the user navigates from another website into the application. For example, a user on `news.example.net` clicks a link to `https://bank.example.com`; the initial navigation request may not carry the `Strict` session cookie. Once the user is on the bank's site, subsequent same-site requests can send the cookie normally.

This value reduces the CSRF attack surface via cross-site navigation, but it can disrupt login flows or navigation from emails, external links, and identity providers. Test real access flows before choosing it.

### 2.2. `SameSite=Lax`

`Lax` is a balanced option typically suited for web application session cookies. The cookie is sent on same-site requests and on certain safe top-level navigations from another site. A GET link from an external website to an application page can normally still carry the cookie.

Conversely, a `Lax` cookie is typically not sent in cross-site iframes, embedded images/scripts from another site, or cross-site POST requests. Consequently, a federated login flow using a POST callback may fail if it expects the previous session cookie.

When `SameSite` is omitted, modern browsers typically apply a default policy similar to `Lax`. Default behavior and certain compatibility exceptions can vary across browser versions; do not rely on omitting the attribute to obtain cross-site behavior.

### 2.3. `SameSite=None`

`None` allows browsers to send cookies in cross-site contexts, such as requests from another website, cross-site iframes, or certain cross-domain authentication flows. The cookie must include the `Secure` attribute in modern browsers:

```http
Set-Cookie: SESSION=...; Path=/; HttpOnly; Secure; SameSite=None
```

`Secure` requires the browser to send the cookie only over HTTPS connections. If `SameSite=None` is issued without `Secure`, many browsers will reject or fail to store the cookie. Therefore, `None` must be deployed with end-to-end HTTPS or a trusted reverse proxy configuration so the application accurately recognizes HTTPS requests.

`SameSite=None` only permits the cookie to participate in cross-site requests under SameSite rules. It does not guarantee the cookie will be sent: third-party cookie blocking policies, privacy modes, user settings, security extensions, and browser policies can still block the cookie.

## 3. When Is `SameSite=None` Actually Needed?

Having different hostnames for frontend and backend does not automatically require `None`. Determine the site relationship, request type, and where the cookie is used.

| Scenario | Typically Appropriate SameSite | Explanation |
| --- | --- | --- |
| Page and API are same-site, differing only by subdomain | `Lax` is usually sufficient | Cross-origin yet same-site; handle CORS/credentials separately if JavaScript calls the API |
| User clicks a GET link from an external website to the application | `Lax` is usually sufficient | Safe top-level navigation is normally permitted |
| Application is embedded in an iframe on another site and needs the session cookie | May require `None; Secure` | Requests inside the iframe are a cross-site context |
| JavaScript calls an API on another site and needs the API's cookie | May require `None; Secure` | Cross-site cookies may need `None`, while Fetch must send credentials and the server must allow CORS with credentials |
| Identity provider POSTs a callback to the application (`form_post`) and the callback needs the session cookie | May require `None; Secure` | Cross-site POSTs usually do not send `Lax` cookies |
| Identity provider performs a top-level GET navigation to the callback | `Lax` usually works | Safe top-level navigation is generally permitted by Lax; must test the exact response mode |

For example, a frontend at `https://portal.customer.com` embeds an admin application at `https://admin.vendor.net` inside an iframe. Cookies from `admin.vendor.net` are used in a cross-site context. If the cookie has `SameSite=Lax`, the browser normally withholds it on iframe requests; the application may repeatedly create new sessions or prompt for login again. `SameSite=None; Secure` may be required, though browser third-party cookie policies must still be verified.

In OAuth/OIDC, the choice depends on how the provider delivers the callback. Top-level GET redirects are usually compatible with `Lax`. Flows using `response_mode=form_post` that send a cross-site POST may require a `None` cookie. Either way, continue validating `state`, `nonce`, PKCE, and appropriate callback protections; SameSite does not replace authentication protocol checks.

## 4. Configuring SameSite in Spring Session

Spring Session uses `CookieSerializer` to create and read session cookies. With `DefaultCookieSerializer`, you can set the cookie name, path, `HttpOnly`, `Secure`, and `SameSite` via Java configuration.

Example cookie configuration for a flow requiring cross-site cookie transmission:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.CookieSerializer;
import org.springframework.session.web.http.DefaultCookieSerializer;

@Configuration
public class SessionCookieConfiguration {

    @Bean
    CookieSerializer cookieSerializer() {
        DefaultCookieSerializer serializer = new DefaultCookieSerializer();
        serializer.setCookieName("SESSION");
        serializer.setCookiePath("/");
        serializer.setUseHttpOnlyCookie(true);
        serializer.setUseSecureCookie(true);
        serializer.setSameSite("None");
        return serializer;
    }
}
```

With this configuration, responses creating session cookies will include the corresponding attributes, with `SameSite=None` paired with `Secure`. Only use `None` if a cross-site flow genuinely requires the cookie; otherwise, keeping `Lax` is usually safer and simpler.

When using Spring Session, cookies are issued by `CookieSerializer`, so inspect the actual serializer configuration. Servlet container cookie properties such as `server.servlet.session.cookie.same-site` may apply to the container's default session; do not assume they automatically replace a Spring Session `CookieSerializer` bean across all Spring Boot versions. After configuring, inspect the actual `Set-Cookie` header to confirm.

### 4.1. Keeping Cookies Safe When Using `None`

When using `SameSite=None`, simultaneously:

- Enable `Secure` so the cookie travels only over HTTPS.
- Keep `HttpOnly` if JavaScript does not need to read the cookie; session IDs should not be directly accessible to scripts.
- Choose the narrowest `Path` and `Domain` that satisfies the application architecture.
- Do not write session IDs or cookie values to logs.
- Verify the reverse proxy sends trusted forwarded headers and the application detects HTTPS requests properly.
- Retain CSRF protection for state-changing operations.

Do not set `Domain=.example.com` merely for convenience in sharing cookies across all subdomains if unnecessary. A broad cookie domain increases the range of hosts that can influence the cookie. For an application needing cookies only for `api.example.com`, a host-only cookie is usually a narrower option.

## 5. SameSite Is Not CORS

A request can be cross-origin yet same-site. For example, a page at `https://app.example.com` calls an API at `https://api.example.com`. This is cross-origin but same-site. A `Lax` cookie may be allowed under SameSite rules, yet the Fetch API by default sends credentials only on same-origin requests. To send cookies in a cross-origin fetch, the client typically needs `credentials: "include"`:

```javascript
fetch("https://api.example.com/account", {
  method: "GET",
  credentials: "include"
});
```

The server needs to return corresponding CORS headers, for example:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

When using credentials, `Access-Control-Allow-Origin` must specify the allowed origin explicitly; you cannot use wildcard `*` together with `Access-Control-Allow-Credentials: true`. Preflight `OPTIONS` requests must also be configured if requests include headers or methods requiring preflight.

These two mechanisms are independent:

- `credentials: "include"` and CORS allow cross-origin requests to use credentials and allow JavaScript to read responses under CORS policy.
- `SameSite` still decides whether the cookie is sent in the current site context.

Consequently, adding CORS headers does not cause a `Lax` cookie to be sent inside a cross-site iframe. Similarly, switching to `SameSite=None` does not solve CORS errors by itself.

## 6. SameSite Does Not Replace CSRF Protection

SameSite is a CSRF risk-reduction layer, not a standalone defense. Several reasons why:

1. `Lax` still allows cookies in top-level navigations using safe methods. A GET endpoint that modifies data can be triggered via an external link.
2. Subdomains belonging to the same site may be considered same-site. If a subdomain is compromised or hosts an untrusted application, `Lax`/`Strict` cookies do not necessarily block requests from that subdomain.
3. Certain flows require `SameSite=None`, causing cookies to be sent in cross-site contexts.
4. Browser behaviors, embedded contexts, and third-party cookie policies can change.

For applications using session cookies for authentication, keep Spring Security's CSRF protection enabled for state-changing requests. Never use GET to perform funds transfers, data deletions, permission updates, or sensitive operations. Use CSRF tokens in forms or headers for unsafe requests, and consider checking `Origin`/`Referer` as fits the application architecture.

Example Spring Security configuration keeping default CSRF protection or configuring a token repository/handler suited to the frontend style:

```java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated()
        );
    // Keep CSRF protection; configure an appropriate token if the frontend uses JavaScript.
    return http.build();
}
```

Do not add `csrf(csrf -> csrf.disable())` simply to resolve cross-site cookie issues. If using `SameSite=None`, re-evaluate the CSRF threat model and verify every state-changing endpoint has an appropriate request-forgery defense.

## 7. Third-Party Cookie Restrictions Can Still Block `SameSite=None`

Browsers may block third-party cookies due to privacy policies, user settings, or private browsing modes. In such cases, a cookie with `SameSite=None; Secure` can still be withheld in iframes or third-party requests. SameSite is a cookie attribute; it cannot override a browser's cookie-blocking policy.

When an embedded application loses its session despite setting `None`, check:

- Does DevTools report the cookie was blocked due to third-party cookie policy?
- Does the cookie have `Secure` and is it issued over HTTPS?
- Are the domain, path, expiration time, and cookie name correct?
- Does the request actually include the cookie in its headers?
- Is the browser blocking third-party cookies or requiring storage access permission?

If the product depends on an embedded experience, consider architectures that do not rely on third-party cookies, such as opening login in top-level navigation, using a same-site backend-for-frontend, or designing platform-appropriate storage/permission mechanisms. Partitioned cookies (`Partitioned`, CHIPS) may suit some embedded use cases, but check browser support, cookie configuration, and framework capabilities before adopting them; they are not a universal replacement for cross-site cookies.

## 8. Testing SameSite in the Browser

`curl` is useful for inspecting `Set-Cookie` headers, but it does not fully simulate browser SameSite and third-party cookie policies. Test in real browsers.

Testing workflow:

1. Open DevTools, go to Network, and run the session-creating flow.
2. Select the response that created the cookie, and check whether the `Set-Cookie` header has the right `SameSite`, `Secure`, `HttpOnly`, `Path`, and `Domain`.
3. Open Application/Storage to see whether the cookie was stored or rejected by the browser. Do not copy cookie values into reports.
4. Trigger the cross-site request or open the iframe under test; select the request in Network and verify whether the cookie was sent.
5. If the cookie was blocked, check the detailed reason in DevTools, especially messages about missing `Secure`, incompatible SameSite, or blocked third-party cookies.
6. Repeat with `Strict`, `Lax`, and `None; Secure` across target browsers and real navigation/POST/iframe flows.

Build a test matrix:

| Context | Result to Verify |
| --- | --- |
| Same-site request | Cookie is sent when valid and path/domain match |
| Top-level GET navigation from another site | `Lax` cookie is sent per browser policy |
| Cross-site POST | `Lax` cookie is not assumed present; verify callbacks use `None` if truly needed |
| Cross-site iframe | `None; Secure` cookie is tested while checking third-party cookie restrictions |
| Cross-origin Fetch | Client uses `credentials: "include"`, CORS allows credentials, and SameSite does not block cookie |
| Logout | Server destroys session and response deletes cookie with exact name, domain, and path |

When testing logout, remember that deleting the cookie in the browser and invalidating the session on the server are two separate operations. If the cookie is deleted without invalidating the session, the session may remain until TTL; if the session is invalidated while the cookie remains in the browser, the next request still sends the old ID, which the server must reject.

## 9. Common Mistakes

- **Changing to `SameSite=None` but forgetting `Secure`:** modern browsers may reject the cookie. Enable HTTPS and configure secure cookies.
- **Assuming cross-origin equals cross-site:** two different subdomains are often still same-site; check scheme and registrable domain.
- **Assuming `None` guarantees cookies are always sent:** third-party cookie restrictions can still block cookies.
- **Configuring only CORS:** CORS does not override SameSite rules and does not automatically send credentials from the Fetch API.
- **Disabling CSRF to handle cross-site requests:** this widens request forgery risk; configure tokens and authentication flows properly instead.
- **Using `Strict` without testing external links/SSO:** the initial navigation request may omit the cookie.
- **Assuming Spring Session always uses container cookie settings:** inspect `CookieSerializer` at runtime and actual `Set-Cookie` headers.
- **Testing only with curl:** curl does not enforce full browser cookie rules; use DevTools and target browsers.

## 10. Checklist for Choosing and Deploying SameSite

Before releasing, confirm:

- [ ] Determined whether frontend/API are same-site or cross-site under schemeful site rules.
- [ ] Distinguished cross-origin from cross-site and configured CORS independently.
- [ ] Chose `Strict`, `Lax`, or `None` based on actual requests.
- [ ] If using `None`, cookie has `Secure` and the application runs over HTTPS.
- [ ] `HttpOnly`, domain, and path are configured following least-privilege principles.
- [ ] Iframe flows, OAuth GET/POST callbacks, and fetch credentials have been tested.
- [ ] CSRF protection remains enabled for state-changing operations.
- [ ] Third-party cookie policies have been checked on target browsers.
- [ ] `Set-Cookie` headers and request `Cookie` headers have been verified via DevTools.
- [ ] Logout invalidates the session on the server and deletes the cookie with matching attributes.

## 11. Self-Check Questions

You have mastered this lesson if you can answer:

- How does a site differ from an origin? Why can two subdomains be cross-origin yet same-site?
- How do `Strict`, `Lax`, and `None` handle top-level navigations, cross-site POSTs, and iframes?
- Why must `SameSite=None` be accompanied by `Secure` in modern browsers?
- Why might `None` still fail to send a cookie when browsers block third-party cookies?
- When does a Spring Session application need to configure `DefaultCookieSerializer`?
- Which different parts do CORS, Fetch credentials, and SameSite control?
- Why is SameSite only a layer of CSRF defense and not a replacement for CSRF tokens?

Choosing the right SameSite setting starts with understanding which site requests come from and the context in which cookies are used. `Lax` usually fits typical web applications; `None; Secure` is for flows that genuinely require cross-site cookies and must be tested alongside HTTPS, CORS, CSRF, and browser third-party cookie policies. In Spring Session, final verification is always inspecting the emitted cookie header and actual cookie behavior in target browsers.
