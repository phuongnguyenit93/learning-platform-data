# `domainNamePattern` and Character Constraints When Deriving Cookie Domains

When a Spring Session application is accessed across multiple subdomains, the session cookie may need to be shared at the parent domain scope. `DefaultCookieSerializer` provides `domainNamePattern` to derive the `Domain` attribute from the request hostname. This configuration is useful for applications such as `app.example.com` and `admin.example.com`, but requires tightly restricting allowed domains, understanding how the regex extracts its match, and checking domain rules accepted by browsers.

`domainNamePattern` only determines the cookie's `Domain` attribute value. It does not generate session IDs, does not change where sessions are stored in Redis/JDBC, and does not grant user permissions. If a wrong domain is derived, the browser may reject the cookie, send the cookie to more servers than intended, or omit the cookie on subsequent requests. Because a session cookie carries session access authority, domain scope must be designed as part of the security boundary.

## 1. Host-Only Cookies vs. Cookies with a Domain Attribute

When a server issues a cookie without a `Domain` attribute, the browser stores it as a host-only cookie. That cookie is sent only to the exact host that issued it. For example, a cookie issued by `app.example.com` will be sent to `app.example.com`, but will not automatically be sent to `admin.example.com`.

When a response includes `Domain=example.com`, the browser can send the cookie to `example.com` and matching subdomains such as `app.example.com` and `admin.example.com`. This enables multiple sub-applications to share a session cookie if they are designed to share sessions.

| Issuance Method | Cookie Transmission Scope |
|---|---|
| Without `Domain` | Only the host that issued the cookie |
| `Domain=example.com` | `example.com` and its valid subdomains |
| `Domain=app.example.com` | That host and its subdomains, not siblings like `admin.example.com` |
| `Domain=other.net` from host `app.example.com` | Rejected by the browser because the domain is neither the current host nor a valid parent domain |

The `Domain` attribute expands cookie scope. An application becomes more exposed if cookies are sent to many subdomains, especially when a subdomain is operated by another system or third party. Expand cookies to a parent domain only when sub-applications genuinely need to share sessions and follow the same security policy.

## 2. How Does `domainNamePattern` Work?

`DefaultCookieSerializer` can configure a fixed domain with `setDomainName(...)` or derive a domain from the hostname with `setDomainNamePattern(...)`. With a pattern, the serializer checks the request's hostname and extracts the domain from capturing group 1 in the regular expression.

For example, an application receives requests at `shop.example.com`, `admin.example.com`, and `example.com`. You can use a pattern allowing hosts under `example.com`:

```java
DefaultCookieSerializer serializer = new DefaultCookieSerializer();
serializer.setDomainNamePattern(
    "^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\\.)*(example\\.com)$"
);
```

Capturing group 1 is `(example\.com)`. For hostname `shop.example.com`, the serializer derives `example.com` and sets `Domain=example.com`. The `(?:...)` part is a non-capturing group used to match subdomain labels without shifting the index of the target capturing group.

Example with two allowed root domains:

```java
serializer.setDomainNamePattern(
    "^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\\.)*(example\\.com|example\\.net)$"
);
```

This pattern permits hostnames belonging to `example.com` or `example.net`; capturing group 1 returns one of those two root domains. In production applications, validate each hostname label carefully and restrict the domain list to domains controlled by your organization.

Illustrative results:

| Request Hostname | Value of Capturing Group 1 | Derived Cookie Domain |
|---|---|---|
| `example.com` | `example.com` | `example.com` |
| `shop.example.com` | `example.com` | `example.com` |
| `admin.eu.example.com` | `example.com` | `example.com` |
| `portal.example.net` | `example.net` | `example.net` |
| `example.org` | No match | `Domain` not set by pattern |

When the pattern does not match, the serializer may omit the `Domain` attribute; the cookie then becomes host-only. This may be desirable safe behavior, but must be tested and understood. Do not assume an unmatched pattern will always fail the request or delete old cookies.

### Why Must Capturing Group 1 Be Used?

The serializer reads the value from the first capturing group. If the pattern has an extra capturing group earlier in the regex, group 1 may return a fragment of the hostname rather than the root domain. Use non-capturing groups `(?:...)` for grouping-only segments, and reserve the first capturing group for the domain value to return.

Example to avoid:

```java
// Group 1 captures only the subdomain; group 2 captures the root domain.
serializer.setDomainNamePattern(
    "^([a-z0-9]+)\\.(example\\.com)$"
);
```

For `shop.example.com`, group 1 is `shop`, not `example.com`. A proper pattern uses a non-capturing group for the subdomain and places the root domain in the first capturing group.

## 3. The Pattern Should Match the Entire Hostname

`domainNamePattern` is a regular expression used to match hostnames. Write the pattern with `^` and `$` to clearly enforce matching the entire hostname. If it only searches for a substring such as `example.com` anywhere, an unauthorized hostname containing that substring could still match accidentally.

Example of an overly broad pattern:

```java
// Unsafe: matches whenever the hostname contains example.com anywhere.
serializer.setDomainNamePattern("(example\\.com)");
```

This pattern does not enforce full hostname boundaries. A host such as `example.com.attacker.net` contains the substring `example.com` without belonging to `example.com`. Use a pattern with start/end anchors and an explicit allowlist.

The pattern must also account for real domain structures. An expression like `\w+\.\w+` is usually too simplistic: it can reject valid hyphens in DNS labels, blindly capture only the last two labels, and mishandle multi-level public suffixes such as `co.uk`. You cannot derive a registrable domain simply by taking the last two labels of every hostname.

## 4. Character Constraints of Hostnames and Cookie Domains

`domainNamePattern` does not automatically truncate hostnames to make a domain valid. The serializer takes the string from the capturing group; the browser then enforces its cookie and hostname rules. Therefore, the pattern must return only a valid domain name, and the application should validate length before issuing the cookie.

For standard DNS domain names, common limits to keep in mind are:

- Each DNS label (the segment between two dots) is at most 63 octets.
- A full domain name has a DNS limit of around 255 octets in wire format; in text form, typically at most 253 ASCII characters excluding a trailing dot.
- Standard hostname labels use ASCII letters, digits, and hyphens; hyphens must not appear at the start or end of a label.
- Domain names should be normalized to lowercase for consistent comparison and configuration.
- Internationalized domain names must be converted to ASCII IDNA/Punycode form when used in cookie protocols and configuration.

These constraints are DNS/hostname rules, not a separate length-limiting feature of `domainNamePattern`. Cookie size limits are a separate concern: browsers and HTTP infrastructure impose limits on total cookie or header size, and exact limits vary. Do not store large payloads in session cookies; Spring Session usually only needs the cookie to carry the session ID.

### Characters to Exclude from the Domain Value

A `Domain` value is a domain name, not a URL. Do not include any of the following in the capturing group:

- Schemes such as `https://` or `http://`.
- Ports such as `:8080`.
- Paths such as `/app` or `/`.
- Wildcard `*` characters to represent subdomains.
- Whitespace, slashes, colons, or control characters.
- Underscores in standard Internet hostnames.

For example, `example.com` is a domain; `https://example.com:8443/app` is a URL and invalid as a `Domain` value. A leading dot such as `.example.com` appeared in older examples, but modern behavior treats leading dots as meaningless; configure domains without a leading dot.

## 5. Enforcing Length Limits Directly in the Regex

You can limit each label's length via regex instead of accepting arbitrary strings. The following example permits only ASCII DNS labels from 1 to 63 characters long, neither starting nor ending with a hyphen; capturing group 1 remains the allowed root domain:

```java
String label = "[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?";
String domainPattern = "^(?:" + label + "\\.)*(example\\.com|example\\.net)$";

DefaultCookieSerializer serializer = new DefaultCookieSerializer();
serializer.setDomainNamePattern(domainPattern);
```

Label length is constrained in the example, though the pattern still does not check the total length of the entire hostname. If the application receives hostnames from multiple sources or has strict requirements, validate both total length and individual labels in a dedicated check before issuing cookies. Do not use overly complex regexes to replace a proven hostname/IDNA validation library.

The pattern above also illustrates only `example.com` and `example.net`. Replace them with the actual domains controlled by your organization. Never replace the allowlist with `.*` or a pattern that blindly takes the last two labels, as that could extend cookies to unintended domains.

## 6. Public Suffixes and Allowed Root Domains

Browsers do not allow an arbitrary website to set cookies on a public suffix such as `com`, `net`, or `co.uk`. A public suffix is the suffix under which users can directly register domain names. For instance, `example.co.uk` is a registrable domain; `co.uk` is a public suffix. If the application derives `co.uk` as the cookie domain, browsers typically reject the cookie or apply public suffix policies.

There is no single "take the last two labels" rule that works for all countries and domain types. For example:

| Hostname | Registrable Domain to Consider | Public Suffix |
|---|---|---|
| `app.example.com` | `example.com` | `com` |
| `shop.example.co.uk` | `example.co.uk` | `co.uk` |
| `portal.example.com.au` | `example.com.au` | `com.au` |

With domain lists of varying structures, the safe approach is usually an explicit allowlist of root domains controlled by the application, or using a Public Suffix List-aware library when registrable domains must be determined dynamically. Never guess root domains by splitting at the last dot or taking the last two segments.

## 7. Complete Configuration with Spring Session

The following example configures cookies for subdomains of two domains controlled by the application. `HttpSessionIdResolver` uses the cookie resolver and `DefaultCookieSerializer` to issue cookies with the domain derived from the hostname:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.CookieHttpSessionIdResolver;
import org.springframework.session.web.http.DefaultCookieSerializer;
import org.springframework.session.web.http.HttpSessionIdResolver;

@Configuration
class SessionCookieConfiguration {

    @Bean
    HttpSessionIdResolver httpSessionIdResolver() {
        CookieHttpSessionIdResolver resolver =
                new CookieHttpSessionIdResolver();

        DefaultCookieSerializer serializer = new DefaultCookieSerializer();
        serializer.setCookieName("APPSESSION");
        serializer.setCookiePath("/");
        serializer.setUseHttpOnlyCookie(true);
        serializer.setUseSecureCookie(true);
        serializer.setSameSite("Lax");
        serializer.setDomainNamePattern(
                "^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\\.)*(example\\.com|example\\.net)$");

        resolver.setCookieSerializer(serializer);
        return resolver;
    }
}
```

This is an illustrative configuration; `example.com` and `example.net` must be replaced with real domains controlled by your organization. `Secure=true` suits HTTPS environments. If the application runs locally over HTTP, configure a separate development profile instead of weakening production protections. `HttpOnly` prevents JavaScript from reading the cookie via standard browser APIs; `SameSite` partially controls how cookies are sent in cross-site contexts.

If `setDomainName(...)` is already configured with a static domain, do not simultaneously rely on `domainNamePattern` to derive a different domain. In `DefaultCookieSerializer`, the static domain may take precedence; pick one clear mechanism and verify behavior for your Spring Session version.

## 8. Hostnames Behind a Reverse Proxy and Host Header Risks

`domainNamePattern` derives the domain from the hostname the application observes on the request. When the application runs behind a load balancer or reverse proxy, that hostname can be influenced by the `Host` header or forwarded host headers. If the proxy forwards client-supplied values without validation, a client can try to make the application issue cookies for another domain.

Measures to apply:

- Configure the reverse proxy to forward only validated hosts belonging to the served domain list.
- Trust `Forwarded` or `X-Forwarded-Host` only from trusted proxies; do not enable forwarded-header processing for arbitrary Internet sources unless the architecture guarantees isolation.
- Use a domain allowlist in the regex so unfamiliar hostnames cannot produce arbitrary cookie domains.
- Test the hostname the Servlet request actually sees through the proxy, rather than testing only direct calls to the application.
- Never log full session cookies or session IDs when investigating domain issues.

A regex allowlist is one limiting layer, not a replacement for proxy configuration and Host header validation. If a hostname is not on the allowed list, prefer leaving the cookie host-only or rejecting the request per the application's host policy.

## 9. Localhost, IP Addresses, and Multiple Unrelated Domains

In development environments, applications often run at `localhost`, `127.0.0.1`, or an internal hostname. These hosts do not have a public parent domain for sharing cookies in the usual way. Do not try to derive `Domain=localhost` or a domain cookie from an IP address; letting the serializer omit `Domain` is usually more appropriate and keeps the cookie host-only.

Two unrelated domains such as `example.com` and `example.net` cannot share a single cookie domain. A pattern can issue the same cookie name separately on each domain, yet the browser still stores cookies scoped per domain. Users do not automatically share cookies across those domains. If single sign-on across multiple domains is needed, use a suitable cross-domain authentication mechanism such as OpenID Connect or an SSO flow rather than trying to stretch the `Domain` attribute.

## 10. Relationship to `__Host-` and `__Secure-` Cookie Prefixes

Modern browsers support cookie prefixes to enforce additional security conditions:

- A cookie whose name starts with `__Secure-` must be issued over a secure connection and include the `Secure` attribute.
- A cookie whose name starts with `__Host-` must have `Secure`, `Path=/`, and must not have a `Domain` attribute.

Because `domainNamePattern` is used to emit the `Domain` attribute, it is incompatible with using a `__Host-` cookie. If you want to use `__Host-APPSESSION`, ensure the serializer does not set a domain, while setting `Secure=true` and `Path=/`. If you need to share cookies across subdomains, use a cookie with an appropriate `Domain` and do not use the `__Host-` prefix.

This is an architectural decision: a host-only cookie with the `__Host-` prefix confines the cookie to a single host; a domain cookie enables subdomain sharing while widening the trust boundary. Choose based on the deployment model and actual security boundaries.

## 11. Deleting Cookies Requires Matching Domain and Path

Cookies are identified by the combination of name, domain, and path. When expiring a cookie, the response must issue a cookie with the same name, an expired lifetime, and a domain/path scope matching the stored cookie. If at login the cookie had `Domain=example.com; Path=/` but at logout only a host-only cookie or a different path is issued, the browser may retain the old cookie.

With `domainNamePattern`, test both issuance and expiration paths. If the application has multiple hostnames, ensure logout requests pass through the matching hostname or implement deletion logic matching the issued domains/paths. Do not issue a broader domain cookie just to try deleting an old cookie; target the exact cookie scope.

If you rename a cookie or change domain/path during deployment, users may still have old cookies in their browsers. Plan a migration or clear old cookies during a compatibility window, while ensuring old sessions expire according to server-side TTL.

## 12. Testing Patterns and Issued Cookies

Do not test the regex in isolation alone. Test `Set-Cookie` responses to see which domain the serializer actually emits and whether browsers accept that scope.

A minimum test matrix should include:

| Input Hostname | Expected Result |
|---|---|
| `example.com` | Domain is `example.com` |
| `shop.example.com` | Domain is `example.com` |
| `admin.eu.example.com` | Domain is `example.com` |
| `portal.example.net` | Domain is `example.net` |
| `example.org` | Domain not set by pattern |
| `example.com.attacker.net` | Domain not set by pattern |
| `localhost` | Domain not set by pattern |
| `127.0.0.1` | Domain not set by pattern |
| Host containing port in misconfigured setup | Must normalize/strip port before matching; never place port into Domain |

In an integration test, send a request with the target hostname and inspect the `Set-Cookie` header:

```java
MvcResult result = mockMvc.perform(get("/session/start")
        .header("Host", "shop.example.com"))
    .andExpect(status().isOk())
    .andReturn();

String setCookie = result.getResponse().getHeader("Set-Cookie");
assertThat(setCookie).contains("Domain=example.com");
assertThat(setCookie).contains("Path=/");
assertThat(setCookie).contains("HttpOnly");
assertThat(setCookie).contains("Secure");
```

This snippet illustrates testing with MockMvc and AssertJ; the endpoint must create a session for the resolver to issue a cookie. MockMvc setup must include Spring Session's filter. Some Servlet test framework versions may normalize or handle the `Host` header differently, so supplement with end-to-end tests through a reverse proxy in staging.

Beyond matching cases, test non-matching patterns, public suffix domains, overly long labels, hostnames with unusual characters, IDNs, logout, and domain/path changes. If tests only assert the regex returns a string without inspecting real headers, serializer configuration or cookie scope bugs may be missed.

## 13. Design Principles

- Use `domainNamePattern` when the application genuinely needs to derive a cookie domain from multiple hostnames.
- Reserve capturing group 1 for the root domain; use non-capturing groups for auxiliary regex segments.
- Anchor the pattern with `^` and `$`, and restrict it to an allowlist of domains controlled by your organization.
- Do not mechanically take the last two labels; account for multi-level public suffixes such as `co.uk`.
- Respect the 63-octet DNS label limit, total hostname length, and character rules; the pattern does not truncate or sanitize strings itself.
- Do not derive domains from untrusted Host/forwarded headers.
- Keep cookies host-only for localhost, IP addresses, and cases where subdomain sharing is unnecessary.
- Check compatibility among `Domain`, `Path`, `Secure`, `HttpOnly`, `SameSite`, and `__Host-`/`__Secure-` prefixes.
- Test `Set-Cookie` for allowed hostnames, rejected hostnames, logout, and proxied environments.

With Spring Session, the cookie only needs to carry the session ID so `SessionRepository` can find data in Redis or JDBC. `domainNamePattern` helps select the appropriate hostname scope for that cookie, provided the captured value is a valid, permitted domain of compliant length. A strict allowlist paired with real cookie testing enables sharing sessions across subdomains without accidentally extending cookie transmission to unintended hosts.
