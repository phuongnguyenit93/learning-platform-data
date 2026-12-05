# Cookie Name, Domain, Path, and Conditions for the Browser to Send the Same Identifier

Spring Session typically transmits the session ID between the browser and the application using a cookie. When you want multiple applications to receive the same session ID, setting the same cookie name is not enough. The browser only sends a cookie when the request satisfies rules for host/domain, path, scheme, SameSite, expiration, and browser cookie policies. After the cookie is sent, each application must also have access to the same session repository and understand the same data format.

Cookie scope determines **which requests the browser attaches the cookie to**. The Spring Session repository determines **which session data that session ID maps to**. These two layers must be configured compatibly if you want to share sessions across applications, though cookies should not be broadened across multiple applications if they do not share a single trust boundary.

## 1. What Does a Session Cookie Carry?

A session cookie typically contains a name-value pair, for example:

```http
Set-Cookie: SESSION=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

In this example:

- `SESSION` is the cookie name.
- `opaque-session-id` is the session identifier issued by Spring Session.
- `Path=/` allows the cookie to be sent to matching paths on the receiving host.
- `Secure` restricts the cookie to HTTPS requests.
- `HttpOnly` prevents JavaScript from reading the cookie via APIs like `document.cookie`.
- `SameSite=Lax` restricts sending the cookie in certain cross-site contexts.

When a request matches, the browser sends the header:

```http
Cookie: SESSION=opaque-session-id
```

The request `Cookie` header typically contains only the name and value. Attributes such as `Domain`, `Path`, `Secure`, `HttpOnly`, `SameSite`, and expiration are metadata used by the browser to decide whether to send the cookie; they are not sent back as parameters in the `Cookie` header.

A session ID is a bearer credential. Anyone possessing a valid ID may be recognized by the application as the session owner. Therefore, never record cookie values in logs, URLs, analytics, screenshots, or support tickets.

## 2. Cookie Name and Cookie Identification

The cookie name is the name the resolver uses to look up the session ID in a request. Spring Session defaults to `SESSION`, though it can be customized to fit the application or avoid collisions.

The browser can store multiple cookies with the same name if their scopes differ, for example:

| Name | Domain scope | Path | Meaning |
|---|---|---|---|
| `SESSION` | host-only `portal.example.com` | `/` | Cookie sent only to the portal host |
| `SESSION` | `example.com` | `/api` | Domain-wide cookie sent only to `/api` and matching subpaths |
| `SESSION` | `example.com` | `/` | Domain-wide cookie for matching paths on the domain and subdomains |

When multiple cookies with the same name match a single request, the browser may send multiple name-value pairs with the same name in the `Cookie` header. The server framework or resolver may pick a value according to its parsing rules; applications should not rely on ordering to distinguish sessions.

To avoid collisions:

- Use distinct cookie names for independent applications, such as `PORTAL_SESSION` and `ADMIN_SESSION`.
- If you genuinely share a session, standardize the cookie name, domain/path scope, and resolver across all participating applications.
- Delete old cookies using the exact name, Path, and Domain when changing configuration; deleting with the wrong scope can leave the old cookie behind.
- Do not use the same cookie name for multiple independent sessions on the same host and path.

Changing the cookie name only changes how the browser sends the ID. It does not migrate session data and does not turn two separate repositories into a shared store.

## 3. Host-Only Cookies and the Domain Attribute

If `Set-Cookie` omits the `Domain` attribute, the browser creates a host-only cookie. The cookie is sent only to the exact host that issued it, not automatically to subdomains.

Example response from `portal.example.com`:

```http
Set-Cookie: SESSION=abc; Path=/; Secure; HttpOnly; SameSite=Lax
```

The cookie above is host-only for `portal.example.com`. Requests to `api.example.com` do not receive this cookie.

If the response sets:

```http
Set-Cookie: SESSION=abc; Domain=example.com; Path=/; Secure; HttpOnly; SameSite=Lax
```

the cookie can be sent to `example.com` and matching subdomains such as `portal.example.com` and `api.example.com`. The browser checks that the domain attribute domain-matches the host that issued the cookie. A host cannot set a cookie for a domain that is not a valid parent domain of itself.

Key rules:

- Omitting `Domain` creates a host-only cookie; this is usually narrower and safer.
- `Domain=example.com` expands the cookie to matching subdomains of `example.com`.
- `Domain=portal.example.com` can also be sent to subdomains of `portal.example.com`, but not to the sibling `api.example.com`.
- A leading dot like `.example.com` does not produce different semantics in modern browsers; use `example.com`.
- Browsers reject a `Domain` that is a public suffix like `.com` or an equivalent public suffix; you cannot set a cookie for all websites under that suffix.
- You cannot share a cookie between two independent registrable domains like `example.com` and `example.net` by setting `Domain`.

Domain scope is a security decision. When you set `Domain=example.com`, every subdomain can receive that cookie if the request meets the remaining conditions. A compromised subdomain or an application with lower trust can become a risk to the shared session.

## 4. Path Determines Which Request Paths Receive the Cookie

`Path` restricts the request paths to which the browser sends the cookie. For example:

```http
Set-Cookie: SESSION=abc; Domain=example.com; Path=/portal; Secure; HttpOnly
```

The cookie is sent to `/portal` and matching subpaths such as `/portal/account`. It is not sent to `/api` or `/admin`.

Some path matching examples:

| Cookie Path | Request Path | Matches? |
|---|---|---|
| `/` | `/` | Yes |
| `/` | `/orders/42` | Yes |
| `/portal` | `/portal` | Yes |
| `/portal` | `/portal/account` | Yes |
| `/portal` | `/portal-admin` | No, per path segment boundaries |
| `/api` | `/portal/api` | No |

If `Path` is not declared, the browser computes a default path from the URL of the request that issued the cookie. This can cause surprises when an application is mounted under a context path or proxy prefix. With Spring Session, configure the path explicitly to match the intended application scope.

`Path` is not a reliable security boundary between applications on the same host. It controls browser cookie transmission, but does not stop code running on the same origin from accessing other resources or stop an application capable of setting cookies in the same scope. Do not use `Path` in place of host isolation, authorization, or CSRF protection.

## 5. Domain and Path Do Not Distinguish Ports

Cookies are not isolated by TCP port. Two applications running at `https://example.com:8443` and `https://example.com:9443` share the same cookie scope for host/path/scheme and related attributes. If the cookie scope matches, the browser can send the same cookie to both ports.

This matters in development environments and multi-service architectures. Do not assume that running an application on a different port separates session cookies. If isolation is needed, use separate hostnames or carefully designed cookie names/paths; prefer separate hostnames when a security boundary is required.

## 6. Other Conditions Affecting Whether the Browser Sends a Cookie

Domain and Path are only two conditions. The browser also evaluates:

| Condition | Impact |
|---|---|
| `Secure` | Sends cookie only over HTTPS, aside from certain local environment exceptions that should not be relied on in production |
| `SameSite` | Restricts the cookie in same-site/cross-site contexts |
| `Expires` / `Max-Age` | Expired cookies are not sent; session cookies are kept for the browser session |
| Deleted or blocked cookie | Not sent even when domain/path match |
| Third-party cookie policy | The browser may block or partition cookies in certain third-party contexts |
| Fetch/XHR credentials mode | Cross-origin JavaScript requests require enabling credentials on both client and server |
| Partitioning/browser privacy controls | May isolate cookies by top-level site or browser privacy policies |

Because browser policies vary by version and user settings, test across supported browsers. Do not treat the cookie appearing in the Application/Storage tab as proof that it will be sent on every request.

## 7. SameSite and the Same-Site / Cross-Site Concept

`SameSite` controls whether a cookie is sent with a request based on site context. The concept of site differs from origin:

- **Origin** consists of scheme, host, and port.
- **Site** in modern cookie contexts is typically based on scheme and registrable domain (eTLD+1).

For example, `https://portal.example.com` and `https://api.example.com` are two different origins, but are typically same-site because they share the same scheme and registrable domain `example.com`. Therefore, `SameSite=Lax` does not necessarily stop cookies from being sent between these two subdomains; Domain, Path, Secure, and other conditions must still match.

Common values:

| SameSite | General behavior |
|---|---|
| `Strict` | Sent only in same-site contexts; strongly restricts navigations/requests from another site |
| `Lax` | Sent in same-site contexts and certain safe cross-site top-level navigations per browser rules |
| `None` | Allows the cookie in cross-site contexts; modern browsers require `Secure` |

If two applications reside on two different registrable domains, such as `portal.example.com` and `identity.example.net`, a cookie from one domain cannot be set for the browser to send to the other domain. `SameSite=None` does not bypass Domain restrictions and does not guarantee that third-party cookies will be accepted by the browser.

## 8. Cross-Origin Fetch, Credentials, and CORS

Two applications on two subdomains can be same-site yet cross-origin. When JavaScript from `https://portal.example.com` calls `https://api.example.com`, the request is cross-origin. For the browser to send cookies in `fetch`, the client usually needs `credentials: "include"`:

```javascript
fetch("https://api.example.com/profile", {
  method: "GET",
  credentials: "include"
});
```

The API server must configure CORS for the specific origin and allow credentials:

```http
Access-Control-Allow-Origin: https://portal.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

When using credentials, `Access-Control-Allow-Origin: *` is invalid. CORS determines whether JavaScript is allowed to read the response and can affect preflight; it does not override Domain, Path, Secure, SameSite, or third-party cookie policies. Conversely, SameSite allowing a cookie does not mean CORS will allow JavaScript to read the response.

With XHR, set `withCredentials = true` when sending cross-origin cookies. Test both actual requests and preflight requests if the method/headers trigger preflight.

## 9. Configuring Spring Session Cookies with DefaultCookieSerializer

For Servlet applications using Spring Session, `DefaultCookieSerializer` lets you customize cookie name, domain, path, Secure, HttpOnly, and SameSite.

Example of a portal application and an API on trusted subdomains that need to share a cookie:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.CookieSerializer;
import org.springframework.session.web.http.DefaultCookieSerializer;

@Configuration
class SharedSessionCookieConfiguration {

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

This example expands the cookie to `example.com` and matching subdomains. Only use a domain-wide cookie when every subdomain receiving the cookie sits within the same trust boundary. If sharing is unnecessary, omit `setDomainName` to use a host-only cookie.

Example of a host-only cookie you can use:

```java
@Bean
CookieSerializer hostOnlySessionCookieSerializer() {
    DefaultCookieSerializer serializer = new DefaultCookieSerializer();
    serializer.setCookieName("__Host-PORTAL_SESSION");
    serializer.setCookiePath("/");
    serializer.setUseSecureCookie(true);
    serializer.setUseHttpOnlyCookie(true);
    serializer.setSameSite("Lax");
    // Do not call setDomainName: cookie belongs only to the issuing host.
    return serializer;
}
```

The `__Host-` prefix requires `Secure`, `Path=/`, and no `Domain` according to browser prefix rules. Therefore, the `__Host-PORTAL_SESSION` cookie cannot be shared between `portal.example.com` and `api.example.com`. This is a good choice when you want to restrict a cookie to a single host.

`DefaultCookieSerializer` and how Spring Boot detects the serializer bean should be verified against your Spring Session version. Within an application context, there should be only one serializer applied to the corresponding repository's session cookie. For WebFlux applications, cookie resolvers and WebSession configuration have their own APIs; do not copy a Servlet `CookieSerializer` bean directly into the reactive stack.

## 10. DomainNamePattern and Multiple Subdomain Environments

`DefaultCookieSerializer` may support `cookieDomainNamePattern`/domain patterns depending on the version to derive Domain from the request host. This can be convenient when the same application runs across multiple subdomains, but an overly broad regex can produce an unintended cookie domain.

If you use a domain pattern:

- Match only hosts belonging to your defined organizational domain.
- Never reflect an arbitrary host from the request directly into the Domain attribute.
- Test invalid hosts, spoofed hosts, and staging/local environments.
- Do not allow an untrusted tenant or subdomain to widen the cookie to the parent domain.
- Prefer a fixed Domain configuration if there is only one production domain.

Do not use patterns like `.*` or rules that automatically accept any suffix. Forwarded hosts must also be normalized from a trusted proxy before being used as input to domain logic.

## 11. Sharing a Cookie Does Not Mean Sharing Session Data

Suppose `portal.example.com` and `api.example.com` both receive the `SHARED_SESSION` cookie. The two applications can only restore the same session if they both access the same session store and use compatible configurations.

Required conditions:

1. **Same session ID:** the cookie name and resolver must read the same ID value.
2. **Same repository:** both applications must access the same Redis deployment/namespace or the same matching JDBC schema/table.
3. **Same data format:** serializers, converters, classes, and versions must be compatible.
4. **Same timeout semantics:** idle timeout and last-access update behavior must be consistent.
5. **Same security checks:** each application must verify the principal, audience, tenant, and permissions appropriate to its own resources.

If the portal stores sessions in the `portal:sessions` Redis namespace while the API looks in `api:sessions`, the same cookie still results in two separate lookups. If one app uses Java serialization and the other uses JSON, the second app may fail to read attributes. Even if serializers differ and both only need a compatible subset of attributes, this must be explicitly tested.

Sharing sessions also does not automatically create complete Single Sign-On. SSO requires a shared authentication design, login/logout flows, session fixation protection, token/session revocation, and how applications trust identity. Cookies only transport the identifier; the repository supplies the data; each application remains responsible for authorization.

## 12. Risks of Expanding Domain

A domain-wide cookie increases the number of hosts that can receive the session ID. If one subdomain runs an application operated by another team, a legacy system, user-uploaded content, or is vulnerable to takeover, the shared cookie can be exposed or abused.

Before setting `Domain=example.com`, evaluate:

- All existing subdomains and subdomains that may be created in the future.
- DNS record creation and hosting management permissions for each team.
- Whether any subdomain serves untrusted content or allows users to upload files.
- Whether any legacy application uses the same cookie name/path without sharing the same session repository.
- Whether you need to share the entire session or only exchange identity via a narrowly scoped audience token.

If the applications do not share the same level of trust, prefer host-only cookies and use a token exchange/OIDC flow or a purpose-built SSO mechanism. Do not broaden Domain merely to avoid implementing shared authentication properly.

## 13. Cookie Collisions and Configuration Migration

When changing cookie name, Domain, or Path, the browser may retain the old cookie. A cookie is keyed by name, domain/host-only scope, and path; sending a deletion command must match the exact old scope.

For example, the application previously issued:

```http
Set-Cookie: SESSION=old; Domain=example.com; Path=/portal; Max-Age=0; Secure; HttpOnly
```

If the old cookie was created with `Domain=example.com; Path=/portal`, sending a deletion with `Path=/` may fail to remove that cookie. You must know the exact scopes that were previously issued.

When changing configuration:

1. Record the old and new cookie name/domain/path.
2. Issue expired cookies for every old scope that needs cleanup.
3. Time the resolver switch carefully to avoid one node reading only the old cookie name while another reads only the new name unexpectedly.
4. If sessions must be migrated, design a transition period that reads both old and new cookies or plan a forced re-login.
5. Inspect the browser cookie jar to confirm the old duplicate-named cookie is no longer sent.

You cannot delete cookies belonging to another domain or a scope the application lacks permission to set. If an old cookie was created by a different host, that host may need to issue the corresponding cookie deletion response.

## 14. Testing Browser Cookie Transmission Conditions

Testing with `MockMvc` can verify the `Set-Cookie` header, but it does not fully simulate a browser's cookie jar and policies. For cross-application sharing, test with browser automation or a real browser.

Scenarios to include:

1. **Host-only:** log in at `portal.example.com`; verify the cookie is not sent to `api.example.com`.
2. **Parent Domain:** set `Domain=example.com`; verify the cookie is sent to permitted subdomains and not to external domains.
3. **Path:** verify a cookie with `Path=/portal` is sent to `/portal/account` but not to `/api`.
4. **Path boundary:** verify `/portal` does not accidentally match `/portal-admin`.
5. **Port:** run two applications on the same hostname on different ports and confirm cookies are not isolated by port.
6. **Secure:** verify Secure cookies are not sent over plain HTTP.
7. **SameSite:** test top-level navigation, cross-site POST, iframe, and OAuth2 callbacks according to real flows.
8. **Fetch credentials:** verify `credentials: include` alongside the CORS credentials policy for cross-origin APIs.
9. **Third-party restrictions:** check target browsers when the application runs inside an iframe or third-party context.
10. **Duplicate name:** create cookies with the same name under different scopes and verify the server does not pick the wrong session.
11. **Logout/rotation:** verify old cookies are cleared on the exact scope and new session IDs are issued when needed.
12. **Repository sharing:** log in at app A, send the cookie to app B, and verify B reads the permitted shared session attributes.

Do not use real user sessions in tests. Use test domains, dummy accounts, and an isolated cookie jar created for each scenario.

## 15. Common Issues and Troubleshooting

| Symptom | Possible cause | Investigation steps |
|---|---|---|
| Second subdomain does not receive cookie | Cookie is host-only or Domain/Path mismatch | Inspect `Set-Cookie` and the browser cookie jar |
| Cookie sent to too many subdomains | Domain is set to a broad parent domain | Narrow Domain or switch to host-only |
| Cookie not sent to API path | Cookie Path does not match request path | Choose an appropriate Path and verify path matching |
| Two applications read the wrong session | Same name but multiple cookies with different scopes | Use distinct names or standardize on a single scope |
| Identical cookie yet app B does not see session | Different repository/namespace/schema/serializer | Compare backend, namespace, and serializer |
| Cross-origin fetch lacks cookie | Missing `credentials: include`, invalid CORS credentials, or blocked by SameSite/policy | Inspect each layer individually |
| Cookie disappears after config change | Old cookie deleted with wrong Path/Domain or new cookie rejected by browser | Inspect `Set-Cookie` responses and cookie jar |
| `__Host-` cookie is not shared | Prefix requires no Domain and Path=/ | Keep host-only as intended or pick another name if Domain-wide is truly needed |
| Cookie works on HTTPS but not local HTTP | `Secure` attribute is enabled | Use local HTTPS or a separate development profile |
| Another app reads session but permissions mismatch | Sharing session data mistaken for sharing the full authorization policy | Verify audience, tenant, authorities, and permissions in each app |

## 16. Implementation Guidelines

- Cookies are identified by name and scope; multiple cookies with the same name can coexist if Domain/Path differ.
- Omitting `Domain` creates a host-only cookie; only expand to a parent domain when all subdomains receiving the cookie share the same trust level.
- `Path` controls which request paths send the cookie, but is not a security boundary between applications.
- Cookies are not isolated by port; use separate hostnames if isolation is needed.
- `Secure`, `HttpOnly`, `SameSite`, expiration, and third-party policies all affect whether the browser sends a cookie.
- Same-site differs from same-origin; two subdomains can be different origins while still being same-site.
- CORS does not bypass Domain, Path, or SameSite; cross-origin fetch needs credentials and matching CORS policies.
- Configure `DefaultCookieSerializer` consistently; avoid overly broad Domain patterns or reflecting untrusted hosts.
- Sharing a cookie only shares the session ID; applications must also share a compatible repository, namespace, and serializer.
- Sharing sessions does not automatically establish SSO or shared authorization; each application must verify its own access permissions.
- Test using a browser cookie jar across multiple hosts/paths, HTTPS, CORS, logout, and the real repository.
