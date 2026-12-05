# The Site Concept and How It Differs from Origin

## Lesson Objectives

In browser security, **site** and **origin** both describe the scope of a web address but are used for different decisions. After this lesson, you can:

- Determine the **site** of an HTTP/HTTPS URL using **schemeful same-site** evaluation, including scheme and registrable domain.
- Distinguish **same-origin**, **cross-origin**, **same-site**, and **cross-site**, including when subdomains, ports, or protocols differ.
- Explain the role of the **Public Suffix List** in how browsers determine site boundaries.
- Analyze how site affects **SameSite cookies**, **CSRF**, and **Fetch Metadata**, while recognizing why **CORS** is still required for same-site but cross-origin requests.
- Apply these concepts when testing APIs with session cookies in Spring Security on **Servlet** and **Reactive (WebFlux)**.

## 1. Recap of Origin: A Three-Component Boundary

For regular HTTP/HTTPS URLs:

**Origin = (scheme, host, port)**

Example:

~~~text
https://api.example.com:8443/v1/orders?limit=20
^^^^^   ^^^^^^^^^^^^^^^ ^^^^
scheme       host         port

Origin: https://api.example.com:8443
~~~

Two URLs are **same-origin** if their scheme, host, and port match after normalization. The default port is 443 for HTTPS and 80 for HTTP; default ports are typically omitted when representing an origin.

~~~text
https://app.example.com           ≡ https://app.example.com:443
https://app.example.com           ≠ https://app.example.com:8443
https://app.example.com           ≠ https://api.example.com
https://app.example.com           ≠ http://app.example.com
~~~

**Path, query, and fragment are not part of the origin.** The Same-Origin Policy restricts certain read and interaction capabilities across origins, while CORS is the mechanism by which a server allows a browser to read cross-origin responses in a controlled manner.

However, **site** applies a different comparison: different subdomains and ports do not necessarily place two addresses in different sites.

## 2. What Is a Site?

In modern browser **same-site** checks, a site is typically defined as:

**Schemeful site = (scheme, registrable domain)**

Where:

- **Scheme** is the URL's protocol, typically http or https.
- **Registrable domain** is the domain that can be registered, often described by the formula **eTLD+1**: the public suffix (effective top-level domain) plus the one domain label immediately preceding it.
- **Port is not used to distinguish sites.** Different subdomains under the same registrable domain are generally considered same-site.

Consider three URLs:

~~~text
https://app.example.com/dashboard
https://api.example.com:8443/orders
https://cdn.example.com/assets/logo.png

Registrable domain of all three: example.com
Scheme of all three:              https

=> All three belong to site: https://example.com
=> The three URLs can belong to three different origins.
~~~

This does not mean the browser automatically trusts every subdomain of example.com. **Same-site is a classification relationship; it does not imply shared data access rights.**

### 2.1. Why Is the Public Suffix List Needed?

You cannot find the registrable domain by simply taking the last two labels of a hostname.

Example:

| Host | Public suffix | Registrable domain | Schemeful site if using HTTPS |
| --- | --- | --- | --- |
| app.example.com | com | example.com | https://example.com |
| api.example.co.uk | co.uk | example.co.uk | https://example.co.uk |
| shop.example.com.vn | com.vn | example.com.vn | https://example.com.vn |
| news.example.org | org | example.org | https://example.org |

The **Public Suffix List (PSL)** is a list used by browsers and many libraries to separate the public suffix from the domain portion that an entity can register or manage. For **shop.example.co.uk**, the public suffix is **co.uk**, so the registrable domain is **example.co.uk**; taking only the last two labels would mistakenly yield co.uk.

The PSL can also contain **private suffixes** for multi-tenant hosting platforms. For example, when applying the **github.io** entry in the PSL, **alice.github.io** and **bob.github.io** are not treated as same-site merely because both end in github.io. Support for and handling of private suffixes depend on the mechanism, library, and browser; when implementing, use a registrable-domain source that matches the actual environment.

**Do not write security logic like** "take the last two labels of the hostname", nor use suffix string matching to determine trusted sites. Furthermore, the PSL defines domain boundaries; it **does not prove who owns or controls a website**.

### 2.2. Localhost, IP Addresses, and Special Hosts

Not every host has a registrable domain under the PSL. When a registrable domain cannot be determined, browsers apply corresponding **host**-based rules for relevant site comparisons.

Examples with standard HTTP URLs:

~~~text
http://localhost:3000   and http://localhost:8080
=> Same-site (same scheme and localhost host), cross-origin (different port).

http://localhost:3000   and http://127.0.0.1:3000
=> Different hosts, not same-site under standard comparison.

http://127.0.0.1:3000  and http://127.0.0.1:8080
=> Same-site, cross-origin.
~~~

A hostname and an IP address may point to the same machine, yet that does not make them same-origin or same-site. Nor should you assume "same internal network" implies same-site.

## 3. Comparing Site and Origin Through Examples

Suppose the current page is **https://app.example.com/dashboard**, using the default HTTPS port 443.

| Target URL | Relative to page: origin | Relative to page: site | Explanation |
| --- | --- | --- | --- |
| https://app.example.com/account | Same-origin | Same-site | Scheme, host, and port all match; only path changes. |
| https://app.example.com:443/api | Same-origin | Same-site | Default port 443 is equivalent to omitted port. |
| https://app.example.com:8443/api | Cross-origin | Same-site | Port changes; site ignores port. |
| https://api.example.com/api | Cross-origin | Same-site | Host/subdomain changes; registrable domain and scheme match. |
| https://example.com/ | Cross-origin | Same-site | Different host, but same registrable domain example.com. |
| http://app.example.com/api | Cross-origin | Cross-site | Scheme differs; schemeful site includes protocol. |
| https://app.example.net/api | Cross-origin | Cross-site | Different registrable domain. |
| https://app.example.com.evil.test/ | Cross-origin | Cross-site | This is a host under evil.test, not a subdomain of example.com. |

From this table, we can conclude:

- **Same-origin generally implies same-site** in standard HTTP/HTTPS cases.
- **Same-site does not imply same-origin**: two different subdomains or two different ports can still belong to the same site.
- **Cross-site implies cross-origin** in the standard examples here.
- Two URLs with the same hostname but different http/https schemes are **cross-site** under schemeful site evaluation.

### 3.1. Schemeful Same-Site Differs from Older Definitions

The **schemeful same-site** concept treats **http://example.com** and **https://example.com** as two different sites. Some older documentation describes site without considering scheme (schemeless site), which could conclude those two URLs are same-site.

When analyzing SameSite cookies in modern browsers, include the scheme. HSTS can help browsers upgrade connections to HTTPS according to a known policy, but it **does not make http and https the same origin**.

### 3.2. Do Not Confuse Site with Organization, IP Address, or Brand Name

The two domains **shop.example.com** and **api.example.com** are typically same-site, even if deployed on different servers or cloud providers. Conversely, **example.com** and **example.net** are two different sites even if owned by the same company, sharing a wildcard/multi-domain certificate where applicable, or pointing to the same IP address.

A site is a boundary computed by the browser from the URL and domain suffix rules, not the result of identifying a business entity.

## 4. Why Do Browsers Need Both Site and Origin?

The two concepts support different protection mechanisms:

| Mechanism | Key boundary | Primary question |
| --- | --- | --- |
| **Same-Origin Policy (SOP)** | Origin | Can JavaScript from origin A read data/DOM belonging to origin B? |
| **CORS** | Origin | Does the server allow JavaScript from Origin A to read the response of origin B? |
| **SameSite cookie** | Site, plus request context | Is the cookie eligible to be sent when a request occurs from a same-site or cross-site context? |
| **Fetch Metadata: Sec-Fetch-Site** | Origin/site relationship to request context | Was the request initiated in a same-origin, same-site, cross-site, or none context? |
| **CSRF defense** | Multiple signals, not just site | Did the state-changing request genuinely originate from an interaction authorized by the application? |

Example of a single request:

~~~text
Source page:  https://app.example.com/dashboard
Target API:   https://api.example.com/orders

Site relationship:     SAME-SITE
Origin relationship:   CROSS-ORIGIN
~~~

The browser still applies CORS to JavaScript that needs to read the API response, **even though the two addresses are same-site**. On the other hand, SameSite cookies evaluate the request by site context rather than simply asking whether the two hosts are identical.

## 5. Site and SameSite Cookies

Cookies have multiple independent attributes. In this lesson, the most important is **SameSite**, though it must be distinguished from Domain, Path, Secure, and HttpOnly.

### 5.1. The Three SameSite Values

| Attribute | Typical rule | Use case |
| --- | --- | --- |
| **SameSite=Strict** | Sent only in same-site contexts according to the corresponding cookie rules. | Sensitive cookies where the application accepts not sending the cookie when a user arrives from another site. |
| **SameSite=Lax** | Sent in same-site contexts; for cross-site, typically allowed on top-level navigations using safe methods such as GET. | Common balanced setting for many web applications. |
| **SameSite=None** | Not restricted between same-site and cross-site by this attribute; modern browsers require **Secure** alongside it. | Flows requiring cookies in cross-site contexts, still subject to third-party cookie blocking policies. |

Example response setting a session cookie:

~~~http
HTTP/1.1 200 OK
Set-Cookie: session_id=opaque-value; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

When the browser sends a request, a cookie is included only if **all relevant rules** are satisfied. SameSite does not determine whether a cookie is sent independently of Domain, Path, Secure, cookie expiration, or browser policies.

Some browsers default cookies without a declared SameSite attribute to Lax-like handling; temporary compatibility exceptions may exist for newly created cookies. Therefore, for secure applications, set the SameSite policy **explicitly** instead of relying on default behavior or browser-specific exceptions.

### 5.2. Cross-Origin Yet Same-Site: Will the Cookie Be Sent?

Suppose:

~~~text
Frontend: https://app.example.com
API:      https://api.example.com
Cookie:   session_id set by https://api.example.com
~~~

If the cookie is a host-only cookie of **api.example.com** with SameSite=Strict or Lax, the browser can still send it to the API in a request initiated from app.example.com, because both URLs are typically **same-site**. A host-only cookie can be sent **to the API host itself** even though JavaScript on the frontend host cannot read that cookie.

However, the API is still **cross-origin** relative to the frontend. With fetch, the default credentials mode is **same-origin**; a frontend wishing to send cookies to a cross-origin API usually needs to request it explicitly:

~~~javascript
const response = await fetch("https://api.example.com/api/me", {
  credentials: "include"
});

if (!response.ok) {
  throw new Error("Could not read user data");
}

const profile = await response.json();
~~~

For JavaScript to read the response when the request includes credentials, the API must configure CORS appropriately, for example:

~~~http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

**Do not use** Access-Control-Allow-Origin: * with credentialed requests. Also remember that **credentials: "include" does not bypass SameSite**, Domain/Path, Secure, or the browser's cookie-blocking policies.

### 5.3. Domain and Path Differ from Site

A **host-only** cookie (no Domain attribute declared) is bound to the host that set the cookie, e.g. **api.example.com**. A cookie with **Domain=example.com** can be sent to hosts within the example.com scope according to cookie rules, including multiple subdomains.

However, SameSite is still evaluated separately:

~~~http
Set-Cookie: session_id=...; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

~~~http
Set-Cookie: shared_pref=...; Domain=example.com; Path=/; Secure; SameSite=Lax
~~~

The first cookie is only for the host that set it; the second has a broader host scope. Both have SameSite=Lax, yet that does **not** give them the same sending scope.

For sensitive session cookies, prefer narrow host scope whenever possible. Cookies with the **__Host-** prefix also require Secure, Path=/, and no Domain attribute (along with browser acceptance conditions), thereby preventing the cookie from being broadened to subdomains:

~~~http
Set-Cookie: __Host-session=opaque-value; Secure; HttpOnly; Path=/; SameSite=Lax
~~~

Do not confuse **Domain=example.com** with "same-site": one attribute determines **which hosts may receive the cookie**, while the other governs **the context initiating the request**.

### 5.4. Top-Level Page Context and Iframes

For SameSite cookies, the "site of the request" is not always computed solely by comparing the source page URL and target URL. Browsers also consider the **document context**, such as the site of the top-level page and relevant embedded frames. An iframe embedded in an external site may be subject to cross-site restrictions even when JavaScript inside the iframe calls an API on the same domain.

Example:

~~~text
Top-level page: https://external.test
    └── iframe: https://app.example.com
            └── fetch https://api.example.com
~~~

Do not assume a SameSite=Strict cookie will be sent just because app.example.com and api.example.com share the same registrable domain; **the iframe context embedded from external.test** can cause the cookie's same-site evaluation to differ from a same-site top-level page example.

Additionally, SameSite=None; Secure can still be affected by third-party cookie policies, cookie partitioning mechanisms, and browser privacy restrictions. Always test cookie behavior on actual browsers and embedding flows.

## 6. SameSite Helps Mitigate CSRF but Does Not Replace CSRF Tokens

**Cross-Site Request Forgery (CSRF)** occurs when an untrusted website or content causes an authenticated user's browser to send an unintended action to a target application.

For example, a user logs into **https://bank.example**, then visits a malicious page at **https://evil.test**. If a request with side effects is sent along with automatic credentials like a session cookie, the server risks processing the action even though the user did not intend to perform it.

The SameSite attribute can prevent cookies from being included in many **cross-site** requests, thereby reducing the CSRF surface. However, it is **not a complete solution**, because:

1. There are flows that must accept cross-site cookies, such as embedded integrations or cross-domain authentication.
2. **Same-site yet cross-origin** requests can come from a subdomain controlled by an untrusted party.
3. SameSite and cookie delivery also depend on navigation type, HTTP method, embedding context, and browser behavior.
4. Misconfigured endpoints (e.g., using GET for state-changing operations) can still create risk.

For example, an attacker controlling **https://untrusted.example.com** within the same registrable domain could attempt to submit a form to **https://api.example.com/transfer**. For a top-level page, the two origins differ yet are **same-site**, so relying solely on SameSite cookies is insufficient to block that request. SOP/CORS may prevent reading the result, but that **does not guarantee the side-effect request was never sent**.

When protecting an application that uses session cookies:

- Use **CSRF tokens** for state-changing operations and validate the token server-side.
- Maintain authentication/authorization checks on every endpoint, even when requests come from same-site.
- Use SameSite, Secure, and HttpOnly appropriately to harden cookie protection.
- Optionally supplement with **Origin**/**Referer** checks, Fetch Metadata, and policies on accepted request bodies/content types depending on the threat model.
- Do not process dangerous operations via GET, HEAD, or methods intended to be read-only.

**CORS is not a CSRF defense.** CORS primarily governs how JavaScript can read cross-origin responses. A form or other request mechanism can still reach the server even when the browser forbids external code from reading the response.

## 7. Fetch Metadata Indicates Whether a Request Is Same-Site or Cross-Site

Modern browsers can typically send **Sec-Fetch-*** headers so the server understands the context that initiated a request. One useful header is **Sec-Fetch-Site**.

Common values:

| Sec-Fetch-Site | Meaning |
| --- | --- |
| **same-origin** | The initiating context and target belong to the same origin. |
| **same-site** | Different origin, but same site. |
| **cross-site** | The initiating context and target belong to different sites. |
| **none** | A request without a regular initiating site, such as user-initiated direct navigation. |

In the example of a frontend calling an API on a different subdomain:

~~~http
GET /api/me HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Sec-Fetch-Site: same-site
~~~

The **Origin** header indicates the source origin in relevant request contexts; **Sec-Fetch-Site** indicates the **relationship** between source and target. A same-site value **does not mean** same-origin, nor does it **authenticate** the sender.

Fetch Metadata can be used as an additional layer to reject unwanted dangerous **cross-site** requests. However:

- Not all clients/browsers or requests provide the header.
- Non-browser HTTP clients can spoof many headers; this is not an identity credential.
- A policy that only rejects **cross-site** will not automatically block requests from an untrusted **same-site** subdomain.
- Checking Fetch Metadata does not replace CSRF tokens, authentication, authorization, and business validation.

When an application has public endpoints, external links, or third-party integrations, design an appropriate policy rather than mechanically blocking every cross-site request.

## 8. Applying This to Spring Security with Servlet and Reactive

Suppose a system uses:

~~~text
Frontend page:  https://app.example.com
Spring API:     https://api.example.com
Session mechanism: session cookie set by the API
~~~

The two endpoints are **same-site, cross-origin**. The system must handle three things simultaneously:

1. **CORS** allows JavaScript at https://app.example.com to read the API response.
2. **Cookies/sessions** are sent only when cookie scope and credentials mode are compatible.
3. **Spring Security** must still perform authentication, authorization, and CSRF protection for state-changing requests.

### 8.1. Servlet Example (Spring Security 6.x)

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
class ServletSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
                .cors(Customizer.withDefaults())
                .authorizeHttpRequests(auth ->
                        auth.anyRequest().authenticated())
                // Spring Security's default CSRF protection is preserved.
                .build();
    }

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration config = new CorsConfiguration();
        config.setAllowedOrigins(List.of("https://app.example.com"));
        config.setAllowedMethods(List.of("GET", "POST"));
        config.setAllowedHeaders(
                List.of("Content-Type", "X-CSRF-TOKEN"));
        config.setAllowCredentials(true);

        UrlBasedCorsConfigurationSource source =
                new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", config);
        return source;
    }
}
~~~

This configuration illustrates restricting allowed origins and the **/api/** path. In production, declare additional methods and headers according to the API's legitimate needs. For cookie/session-based applications, **keep CSRF protection** for POST and other state-changing operations; you must provide a mechanism to issue and submit CSRF tokens compatible with the frontend.

CORS needs to be processed before filters that might reject an **OPTIONS preflight**, since preflight requests normally do not carry session cookies.

### 8.2. Reactive Example (Spring WebFlux)

With WebFlux, the CORS source APIs live in the **org.springframework.web.cors.reactive** package:

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.CorsConfigurationSource;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
@EnableWebFluxSecurity
class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain springSecurityFilterChain(ServerHttpSecurity http) {
        return http
                .cors(cors -> cors.configurationSource(corsConfigurationSource()))
                .authorizeExchange(auth ->
                        auth.anyExchange().authenticated())
                // Default CSRF protection is preserved.
                .build();
    }

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration config = new CorsConfiguration();
        config.setAllowedOrigins(List.of("https://app.example.com"));
        config.setAllowedMethods(List.of("GET", "POST"));
        config.setAllowedHeaders(
                List.of("Content-Type", "X-CSRF-TOKEN"));
        config.setAllowCredentials(true);

        UrlBasedCorsConfigurationSource source =
                new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", config);
        return source;
    }
}
~~~

**Note:** The two code snippets are configuration examples **for two different stacks**; choose the stack that matches your application. Do not mix up the servlet and reactive CorsConfigurationSource classes. Allowing a specific origin does **not** grant API access if authentication, authorization, or CSRF validation fails.

### 8.3. Common Scenario: Same-Site Yet Still Getting a CORS Error

Frontend sends:

~~~javascript
await fetch("https://api.example.com/api/orders", {
  method: "POST",
  credentials: "include",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-TOKEN": csrfToken
  },
  body: JSON.stringify({ productId: 42 })
});
~~~

The snippet assumes **csrfToken has already been validly issued by the application**. The browser may send an OPTIONS preflight because of the application/json content type and X-CSRF-TOKEN header. One failure scenario is that OPTIONS is rejected by a security filter before CORS responds. DevTools will then report a CORS error even though the app and API are **same-site**.

Diagnostic steps:

1. Check **Network → OPTIONS**, comparing Origin, Access-Control-Request-Method, and Access-Control-Request-Headers against the API's CORS policy.
2. If the preflight receives 401/403 or an unexpected redirect, inspect where CORS is handled in the security filter chain.
3. If the preflight succeeds but POST returns 403, check the CSRF token and permissions; do not assume every 403 is caused by CORS.
4. If the API returns 200 but the frontend cannot read the data, check Access-Control-Allow-Origin and Access-Control-Allow-Credentials.
5. If the backend does not see the cookie, check **credentials: "include"**, Domain, Path, Secure, SameSite, iframe environment, and browser cookie policies.
6. If using a reverse proxy, check the actual URL/Origin used by the browser, as well as scheme/host/port and CORS header settings on the proxy.

You can observe the preflight response from the server with:

~~~bash
curl -i -X OPTIONS "https://api.example.com/api/orders" \
  -H "Origin: https://app.example.com" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: content-type,x-csrf-token"
~~~

The curl command helps **inspect HTTP headers**, but curl **does not enforce SOP or CORS** the way a browser does. On Windows PowerShell, use **curl.exe** if needed to avoid PowerShell's curl alias.

## 9. Security Scenario: Compromised Subdomain

Suppose an organization has three applications:

~~~text
https://app.example.com       (main site)
https://api.example.com       (API requiring session cookies)
https://blog.example.com      (blog operated by a third party)
~~~

Under schemeful site comparison, all three belong to **https://example.com**. However, if the blog allows arbitrary script injection or is compromised, scripts from the blog can issue **same-site yet cross-origin** requests to the API.

This leads to three conclusions:

- **SameSite cookies are not enough** to treat every request from the blog as legitimate: a same-site relationship does not prove two applications share the same trust level.
- **CORS must restrict specific origins**. If you blindly reflect any Origin or allow all subdomains with credentials, the blog could read sensitive responses it should never see.
- **CSRF tokens, authentication, and authorization remain mandatory** for state-changing operations using session cookies. Relying solely on Sec-Fetch-Site: same-site to bypass request validation is also a dangerous decision.

In multi-tenant architectures or setups with subdomains at different trust levels, consider separating untrusted applications into their own **registrable domain**, while narrowing cookie scope with host-only cookies and designing a dedicated CORS policy for the API.

## 10. Self-Check Exercises

### Scenario 1 — Different Port

The page **https://localhost:3000** calls **https://localhost:8443/api**. Are the two URLs same-origin and same-site? If fetch needs to read JSON, is CORS required?

**Suggested answer:** Cross-origin because the ports differ; same-site given the same localhost host and https scheme. Fetch reading a cross-origin response still requires an appropriate CORS configuration.

### Scenario 2 — Different Protocol

The page **http://app.example.com** calls **https://api.example.com**. Are the two URLs same-site under schemeful same-site?

**Suggested answer:** No. Even though they share the registrable domain example.com, the schemes http and https differ, making them cross-site; they are also cross-origin.

### Scenario 3 — Public Suffix

Both hosts **pay.example.co.uk** and **docs.example.co.uk** use HTTPS. Are they same-site? What must you rely on to determine this?

**Suggested answer:** Yes, under standard evaluation: both belong to the registrable domain example.co.uk and share the https scheme. You must recognize co.uk as a public suffix via the PSL rather than mechanically taking the last two labels.

### Scenario 4 — Same-Site Cross-Origin Cookie

Frontend **https://app.example.com** calls API **https://api.example.com** via fetch, using a session cookie that the API set for host api.example.com with SameSite=Strict. Can the cookie be sent, and is setting SameSite=Strict alone enough?

**Suggested answer:** It can be sent in an appropriate same-site context, provided cookie rules and credentials mode allow it. Because it is still cross-origin, fetch needs appropriate credentials and the API needs CORS for credentialed responses. SameSite=Strict does not replace CSRF tokens or authorization checks.

### Scenario 5 — CSRF from a Subdomain

**https://untrusted.example.com** can create a form submitting POST to **https://api.example.com**. Both use HTTPS. Does enabling SameSite=Lax guarantee CSRF protection?

**Suggested answer:** No. This is typically a same-site request even though it is cross-origin. In a cookie-session model, the server must validate a CSRF token or appropriate anti-CSRF measure, while protecting the endpoint with authentication and authorization.

### Scenario 6 — Fetch Metadata

A request arrives at the API with **Sec-Fetch-Site: same-site** and **Origin: https://cms.example.com**, while the API is at **https://api.example.com**. Should you skip CSRF token validation because the header indicates same-site?

**Suggested answer:** No. same-site only indicates the site relationship; it does not confirm the user intentionally performed the action or whether that origin is trustworthy. Evaluate the trust level of cms, and apply CSRF policy and authorization as designed.

## 11. Takeaways

- **Origin = scheme + host + port.** Origin defines the SOP boundary and CORS mechanism.
- **Schemeful site = scheme + registrable domain** for standard HTTP/HTTPS domains; determining the registrable domain relies on the Public Suffix List. For hosts without a registrable domain, apply the appropriate host-based rules.
- **Same-site can still be cross-origin** when subdomains or ports differ. **HTTP and HTTPS are different sites** under schemeful evaluation.
- **SameSite cookies depend on site context** and other cookie conditions; **CORS depends on origin** and governs JavaScript's permission to read responses.
- **Same-site does not mean trustworthy.** A compromised subdomain can share a site with a sensitive API.
- When using Spring Security on **Servlet or Reactive**, combine origin-accurate CORS, appropriate cookie policies, CSRF protection, authentication, and authorization. Clearly distinguish CORS, cookie, CSRF, and permission errors during troubleshooting.
