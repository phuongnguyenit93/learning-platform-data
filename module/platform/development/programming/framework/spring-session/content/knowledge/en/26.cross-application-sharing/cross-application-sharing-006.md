# Subdomain, Site, Origin, and the Limits of the Cookie Mechanism

Spring Session typically identifies a session via a session ID sent in a cookie. When multiple applications run on subdomains, development teams may want to share a cookie so users logged into one application remain recognized in another. This capability depends on how the browser defines host, domain, site, and origin; these concepts are related, yet not identical.

A cookie can be broadened to subdomains under the same parent domain using the `Domain` attribute, but a cookie cannot be set for another independent registrable domain. `SameSite=None` likewise does not bypass domain boundaries, third-party cookie blocking policies, or browser partitioning mechanisms. Even when the browser sends the same cookie to two applications, those two applications can only read the same session if they share a session repository and a compatible serializer.

## 1. Distinguishing Host, Domain, Site, and Origin

The following concepts answer different questions:

| Concept | Core components | Used to decide |
|---|---|---|
| Host | Hostname in the URL, e.g., `portal.example.com` | Which server the request goes to; which host a host-only cookie is bound to |
| Cookie domain | Host-only or domain specified in `Domain` | Which hosts the browser sends the cookie to |
| Site | Scheme and registrable domain under modern same-site rules | Same-site/cross-site context for `SameSite` and certain browser policies |
| Origin | Scheme, host, and port | Same-origin policy, CORS, and cross-origin access permissions |
| Registrable domain | Domain registrable under the Public Suffix List, often called eTLD+1 | Primary domain boundary for determining site and cookie sharing scope |

Examples with HTTPS:

- `https://portal.example.com` and `https://api.example.com` are two different origins because their hosts differ.
- The two hosts above are typically same-site because they share the `https` scheme and registrable domain `example.com`.
- `https://portal.example.com` and `https://portal.example.net` are cross-site and cross-origin.
- `http://portal.example.com` and `https://api.example.com` differ in scheme; modern browsers apply schemeful same-site, so they are treated as cross-site.
- `https://portal.example.com:8443` and `https://portal.example.com:9443` are different origins because their ports differ, yet port does not create a separate cookie scope and does not make them two different sites.

Therefore, saying "two applications are on the same domain" is imprecise. Clarify whether they share a host, registrable domain, site, or origin depending on the problem being solved.

## 2. Registrable Domain and the Public Suffix List

A registrable domain is not simply the last two labels of a hostname. Browsers rely on the Public Suffix List to know which portion is a public suffix and which portion can be independently registered.

Examples:

| Host | Public suffix | Registrable domain |
|---|---|---|
| `portal.example.com` | `com` | `example.com` |
| `api.example.com` | `com` | `example.com` |
| `shop.example.co.uk` | `co.uk` | `example.co.uk` |
| `login.example.net` | `net` | `example.net` |

`portal.example.com` and `api.example.com` share the registrable domain `example.com`. However, `example.com` and `example.net` are two independent registrable domains.

This affects both `SameSite` and cookie `Domain`. An application at `portal.example.com` can issue a cookie with `Domain=example.com` so the cookie is sent to matching hosts under `example.com`. It cannot issue a cookie with `Domain=example.net`. Browsers also reject cookies set on a public suffix like `com` or `co.uk`, because doing so would allow one website to set cookies affecting many unrelated websites.

Do not attempt to determine the registrable domain by splitting hostname strings manually. For multi-level domains such as `example.co.uk`, string splitting easily yields wrong results. Use a library or up-to-date Public Suffix List data if your application genuinely needs to analyze sites/domains.

## 3. Host-Only Cookies vs. Domain-Wide Cookies

If a `Set-Cookie` response omits the `Domain` attribute, the browser creates a host-only cookie. The cookie is sent only to the exact host that issued it.

Example response from `portal.example.com`:

```http
Set-Cookie: PORTAL_SESSION=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

This cookie is sent to `portal.example.com`, not automatically to `api.example.com`.

If the application issues:

```http
Set-Cookie: SHARED_SESSION=opaque-id; Domain=example.com; Path=/; Secure; HttpOnly; SameSite=Lax
```

the browser can send the cookie to `example.com` and matching subdomains such as `portal.example.com` and `api.example.com`. The issuing host must domain-match the Domain attribute; it cannot set a cookie for an unrelated parent domain or a public suffix.

Key rules to remember:

- Omitting `Domain` creates a host-only cookie; this is a good scope-limiting default when sharing is not needed.
- `Domain=example.com` covers that domain and matching subdomains.
- `Domain=portal.example.com` does not cover sibling `api.example.com`.
- A leading dot like `.example.com` makes no difference in modern handling; use `example.com`.
- Cookies are not scoped by port.
- `Path` filters request paths, yet does not replace host-based security boundaries.

A domain-wide cookie enables sharing a session ID across subdomains, yet every subdomain in that scope becomes a destination to which the browser can send the bearer credential. Only use it when those subdomains share a single trust boundary.

## 4. Same-Site Does Not Mean Same-Origin

Two URLs can be same-site yet cross-origin. For example:

```text
https://portal.example.com  -> origin A
https://api.example.com     -> origin B
```

They have different hosts and therefore different origins. The browser enforces the same-origin policy and CORS when JavaScript from the portal calls the API. However, they are typically same-site because their scheme and registrable domain match.

Consequences:

- `SameSite=Lax` or `SameSite=Strict` does not necessarily block cookies from being sent between two same-site subdomains; the cookie still needs matching domain/path.
- JavaScript from the portal calling the API is still cross-origin and needs a matching CORS policy to read responses.
- Cross-origin `fetch` needs client-side credentials configured if requests must carry cookies.
- CORS does not allow a cookie to bypass Domain, Path, Secure, or SameSite.

Conversely, two URLs can be same-origin while requests remain subject to standard cookie conditions such as Path, Secure, and expiration. Origin governs resource access permissions; cookie scope is a separate mechanism.

## 5. Schemeful Same-Site and HTTP/HTTPS Impact

Modern browsers enforce schemeful same-site: the scheme is part of the site. Thus, `http://portal.example.com` and `https://api.example.com` are not considered same-site merely for sharing a registrable domain.

This matters in environments with a legacy HTTP subdomain and a newer HTTPS application. A `SameSite=Lax` cookie may be withheld on certain requests between these two contexts because they are cross-site under schemeful same-site. A `Secure` cookie is also sent only over HTTPS.

The proper fix is usually standardizing all involved applications onto HTTPS and configuring reverse proxy/forwarded headers accurately. Do not downgrade `SameSite` or drop `Secure` just to mask an inconsistent TLS setup.

## 6. SameSite Strict, Lax, and None

`SameSite` controls whether the browser sends a cookie in certain cross-site contexts. It does not determine which hosts own the cookie and does not alter the registrable domain.

| Value | General behavior | Common scenarios to consider |
|---|---|---|
| `Strict` | Restricts cookies in cross-site contexts | Applications wanting maximum cookie restriction when users arrive from another site |
| `Lax` | Allows cookies in same-site contexts and certain safe cross-site top-level navigations | Most typical web applications |
| `None` | Allows sending cookies in cross-site contexts if other conditions are satisfied | Certain cross-site integrations or iframes requiring cookies |

Modern browsers require `SameSite=None` cookies to have `Secure`. However, `SameSite=None; Secure` does not guarantee third-party cookies will be sent: browsers may block third-party cookies or apply partitioning based on privacy policies.

If `SameSite` is omitted, browsers may apply their own default; many modern browsers default to behavior close to Lax. Do not rely on defaults because behavior varies across browsers/versions. Emit the attribute explicitly per application requirements.

## 7. Third-Party Cookies and Limitations When Embedding Applications

A cookie can be treated as third-party on a request when the site of the loaded resource differs from the currently open top-level site. For instance, the user is visiting `https://news.example.net` and the page embeds an iframe from `https://portal.example.com`.

In this scenario, `portal.example.com`'s cookie is used in a third-party context. Even if issued with `SameSite=None; Secure`, the browser can still block or restrict the cookie due to user settings, privacy modes, enterprise policies, or browser updates.

Therefore:

- Do not design critical authentication around relying solely on third-party cookies inside an iframe.
- Test across your supported browsers/versions with third-party cookie blocking enabled.
- Consider a top-level redirect to the authentication application to establish a session in a first-party context.
- If running an embedded app, explicitly design a fallback when cookies are blocked.

Third-party cookie policy is a layer independent of Domain and SameSite. Setting `Domain=example.com` will not get `example.com`'s cookie sent when the browser blocks third-party cookies in the active context.

## 8. Partitioned Cookies and Sharing Limitations

Some browsers support partitioned cookies (e.g., the `Partitioned` attribute associated with CHIPS). A partitioned cookie is stored inside a partition keyed to the top-level site. This lets an embedded service maintain separate cookies per embedding site.

Partitioning solves a different problem from sharing one session across multiple sites:

- A partitioned cookie on `news.example.net` is not automatically the same cookie on `shop.example.org`.
- Cookie storage is isolated by top-level site, so do not use it as a global session ID across different-site applications.
- Partitioned cookies do not replace a shared session repository and do not turn two registrable domains into the same site.
- Browser support and policies must be verified empirically.

If your applications require a unified login identity across multiple sites, use an inter-application authentication protocol like OpenID Connect rather than relying on partitioned cookies to share sessions.

## 9. CORS and Fetch Across Subdomains

`https://portal.example.com` calling `https://api.example.com` is cross-origin even though typically same-site. If JavaScript must send cookies, enable credentials:

```javascript
fetch("https://api.example.com/profile", {
  method: "GET",
  credentials: "include"
});
```

The API must return CORS headers for the specific origin:

```http
Access-Control-Allow-Origin: https://portal.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

When using credentials, you cannot set `Access-Control-Allow-Origin: *`. The server must allow the exact origin and handle preflight if the request uses a non-simple method or header.

Analyze each layer independently:

1. Domain/host determines which hosts the cookie can be sent to.
2. Path determines which request paths match.
3. Secure determines whether the cookie can be sent over plain HTTP.
4. SameSite and browser privacy policy determine whether the site context permits sending the cookie.
5. Fetch credentials mode determines whether JavaScript requests credentials to be sent.
6. CORS determines whether JavaScript is permitted to read the cross-origin response.

If one layer fails, enabling CORS cannot fix a Domain mismatch or a cookie blocked by SameSite. Similarly, a cookie being sent does not mean JavaScript is permitted to read the response.

## 10. Cookie Sharing Does Not Automatically Create SSO

Suppose the portal and API both receive the `SHARED_SESSION` cookie. That only supplies the same session ID to both applications. To actually read the same session, both must:

- Use the same Redis deployment/namespace or the same matching JDBC database/schema.
- Use the same session ID resolver and cookie name.
- Use serializers/converters compatible with every attribute the applications need to read.
- Align idle timeouts and last-access time update behavior.
- Have compatible principal classes, Spring Security modules, and data models.
- Clearly define which application may trust the session and which attributes are shared.

If the portal uses the `portal:sessions` Redis namespace while the API uses `api:sessions`, the same cookie still will not help the API locate the data. If the two apps use different serializers, the API may fail to deserialize `SecurityContext` or custom principals.

Sharing sessions does not automatically solve authorization. The API must verify permissions, tenant, audience, and access scope for each request. Do not allow a lower-trust application to read all session attributes of an administrative application merely because they share a session ID.

## 11. Security Limits of Domain-Wide Cookies

A cookie with `Domain=example.com` is sent to matching subdomains. This expands where the bearer credential is delivered. A subdomain takeover, DNS misconfiguration, or untrusted content on a subdomain can elevate the risk of session exposure.

Before sharing cookies across subdomains, evaluate:

- How many subdomains exist and who manages each subdomain?
- Are any subdomains user-, partner-, or tenant-created?
- Do any hosts serve untrusted file uploads or arbitrary HTML content?
- Do any legacy systems use the same cookie name with a different repository?
- Do the applications share the same security posture and release lifecycle?
- Can host-only cookies combined with OIDC/token exchange be used instead of a domain-wide cookie?

`Path` is not a strong security boundary. CORS also does not prevent requests from reaching the server; it primarily controls whether scripts can read responses. `SameSite` is not enough to protect against CSRF between same-site subdomains if a sibling subdomain is compromised. Applications using cookie authentication still require CSRF tokens, policy-appropriate `Origin`/`Referer` checks, and server-side authorization.

## 12. Configuring Spring Session for Subdomain Sharing

For Servlet applications, `DefaultCookieSerializer` lets you configure cookie name, Domain, Path, Secure, HttpOnly, and SameSite. Example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.CookieSerializer;
import org.springframework.session.web.http.DefaultCookieSerializer;

@Configuration
class SharedSubdomainSessionCookieConfiguration {

    @Bean
    CookieSerializer cookieSerializer() {
        DefaultCookieSerializer serializer = new DefaultCookieSerializer();
        serializer.setCookieName("SHARED_SESSION");
        serializer.setDomainName("example.com");
        serializer.setCookiePath("/");
        serializer.setUseSecureCookie(true);
        serializer.setUseHttpOnlyCookie(true);
        serializer.setSameSite("Lax");
        return serializer;
    }
}
```

This example is only appropriate when subdomains belong to the same trust boundary and genuinely need the same cookie. In production, HTTPS must be used; if TLS terminates at a reverse proxy, forwarded headers and cookie serializer settings must align so cookies are issued with the right attributes.

If subdomain sharing is not needed, omit `setDomainName` to produce a host-only cookie. You can use the `__Host-` cookie prefix with `Secure`, `Path=/`, and no `Domain` so the browser enforces stricter host-only binding. A `__Host-` cookie cannot be used to share the same cookie across sibling subdomains.

With WebFlux, Spring Session uses `WebSessionIdResolver` and `CookieWebSessionIdResolver` rather than Servlet `DefaultCookieSerializer` directly. Cookie configuration must follow the reactive stack's API.

## 13. When Applications Live on Different Registrable Domains

For example, `portal.example.com` and `identity.example.net` are two different sites. No `Domain` attribute allows the portal to set a cookie for the browser to send to `identity.example.net`. `SameSite=None` only changes cookie sending rules in cross-site contexts; it does not change which domain owns the cookie.

The appropriate solution is usually OpenID Connect or an equivalent SSO protocol:

1. The user accesses application A without a local session.
2. Application A redirects the browser to the authorization server on the authentication domain.
3. The authorization server uses its own domain's first-party cookie to recognize the user.
4. After authentication, the authorization server returns an authorization code to application A's callback.
5. Application A exchanges the code on the back channel, validates the token, and creates a local session using Spring Session.
6. Application B executes a similar flow; the authorization server recognizes its session in a first-party context and issues a separate code/token for B.

Each application keeps its own host-only session cookie. SSO is provided by the authentication protocol and authorization server, not by sharing a cookie across two registrable domains.

Never place application A's session ID in a URL to pass it to B. URLs can appear in browser history, referrers, proxy logs, and analytics. Use the authorization code flow with PKCE for public clients and appropriate token exchange/back-channel mechanisms.

## 14. Testing Subdomain, Site, and Origin Behavior

Unit testing `Set-Cookie` headers is not enough. Test with a browser cookie jar across real hosts or a test environment configured with corresponding domains.

Scenarios to include:

1. **Host-only:** log in at `portal.example.com`; verify the cookie is not sent to `api.example.com`.
2. **Parent Domain:** issue `Domain=example.com`; verify the cookie is sent to matching subdomains.
3. **Independent domains:** verify `example.com` cookies are not sent to `example.net`.
4. **Public suffix:** verify browsers reject an invalid `Domain` such as a public suffix.
5. **Same-site cross-origin:** call the API from the portal on the same site and verify matching CORS/credentials are required.
6. **Schemeful same-site:** test an HTTP subdomain calling an HTTPS subdomain and verify cookie handling under SameSite/Secure policies.
7. **Different ports:** verify cookies are not isolated by port despite differing origins.
8. **SameSite:** test Strict, Lax, and None with top-level navigation, cross-site POST, and iframes.
9. **Third-party blocking:** enable third-party cookie blocking and verify fallbacks work.
10. **Partitioned cookie:** verify partitioned cookies across two top-level sites are not mistaken for a single global session.
11. **CORS:** test `credentials: include`, exact allowed origin, allow credentials, and preflight.
12. **CSRF:** test state-changing requests originating from an untrusted sibling subdomain.
13. **Repository sharing:** verify two applications using the same cookie can read the permitted shared session attributes from the same backend.
14. **Logout:** log out at application A and verify session revocation/closure in application B per the event or revocation design.

Test across supported browsers/versions because third-party cookie and partitioning policies evolve. Use dummy accounts, test domains, and isolated cookie jars; never place production cookies in test reports.

## 15. Common Issues and Troubleshooting

| Symptom | Possible cause | Investigation steps |
|---|---|---|
| Sibling subdomain does not receive cookie | Cookie is host-only or Domain is restricted to issuing subdomain | Inspect `Set-Cookie` and the Domain attribute |
| Cookie does not cross two independent domains | Domain attribute cannot cross registrable-domain boundaries | Use OIDC/SSO instead of trying to widen Domain |
| `SameSite=None` yet iframe still lacks cookie | Browser blocks third-party cookies or applies partitioning | Check browser policy and design a top-level redirect/fallback |
| Same site yet JavaScript cannot read API response | Subdomains are cross-origin and CORS is misconfigured | Configure exact origin, credentials, and preflight |
| Cookie not sent between HTTP and HTTPS subdomains | Schemeful same-site and/or Secure attribute | Standardize on HTTPS and inspect SameSite/Secure |
| Cookie sent to unexpected subdomains | Domain-wide cookie scope is too broad | Switch to host-only or tighten domain architecture |
| App B receives cookie but cannot find session | Different repository/namespace or incompatible serializer | Compare both apps' session stores and serializers |
| CSRF from sibling subdomain succeeds | Same-site means SameSite does not block it; missing CSRF/Origin validation | Add CSRF tokens and allowlist-based Origin checks |
| Different ports still receive the same cookie | Cookies are not partitioned by port | Use distinct hostnames if isolation is needed |
| Old cookie still sent after changes | Same cookie name, old scope not cleared properly | Expire the cookie using the exact old Domain and Path |

## 16. Implementation Guidelines

- Host, cookie domain, site, and origin are distinct concepts; identify the right boundary before configuring.
- Modern sites account for both scheme and registrable domain; origins comprise scheme, host, and port.
- Host-only cookies are sent only to the issuing host; `Domain=example.com` can expand to matching subdomains.
- Neither `Domain` nor `SameSite=None` can share cookies across independent registrable domains.
- Cookies are not isolated by port; `Path` only filters paths and is not a security boundary.
- `SameSite`, `Secure`, third-party cookie policies, and partitioning can all prevent a cookie from being sent even when Domain/Path match.
- Two same-site subdomains can still be cross-origin; cross-origin fetches require credentials and exact CORS policies.
- Sharing a cookie only shares the session ID; applications must also share a compatible repository, namespace, serializer, and timeout.
- Domain-wide cookies expose a bearer credential across multiple subdomains; use only within the same trust boundary and keep CSRF protection enabled.
- Across different sites, use OIDC/SSO and local sessions rather than attempting to share cookies.
- Test using a browser cookie jar across multiple hosts, schemes, origins, iframes, CORS, logout, and browser privacy settings.
