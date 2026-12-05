# Origin Consists of Scheme, Host, and Port

## Lesson Objectives

After this lesson, you can:

- Identify the origin of a URL using the three components **scheme, host, and port**; recognize which parts of a URL do not change the origin.
- Distinguish **same-origin**, **cross-origin**, and **same-site** through practical scenarios.
- Explain why **Same-Origin Policy (SOP)**, **CORS**, **CSRF**, and cookies are related yet solve different problems.
- Apply an understanding of origin to configure CORS in Spring Security (Servlet and Reactive), inspect preflight requests, and troubleshoot browser errors.

## 1. What Is an Origin?

For regular HTTP/HTTPS URLs, an **origin** is the tuple:

**Origin = (scheme, host, port)**

Consider the address:

~~~text
https://shop.example.com:8443/orders/42?view=full#payment
└─┬─┘   └──────┬──────┘ └┬─┘└────────────┬──────────────┘
scheme        host       port      path, query, fragment
~~~

| Component | Value in example | Meaning for origin |
| --- | --- | --- |
| **Scheme** | https | Protocol or URL scheme; http and https produce two different origins. |
| **Host** | shop.example.com | Domain name or IP address that the URL points to. |
| **Port** | 8443 | Service port; a different port means a different origin. |
| Path | /orders/42 | Does not participate in determining the origin. |
| Query | view=full | Does not participate in determining the origin. |
| Fragment | payment | Does not participate in determining the origin; fragments are also not sent in HTTP requests. |

Therefore, the origin of the URL above is **https://shop.example.com:8443**. Two resources at different paths can still belong to the same origin.

### Default Ports and Normalization

For HTTP, the default port is **80**; for HTTPS, the default port is **443**. Browsers normalize default ports when determining and representing an origin:

~~~text
http://example.com           ≡ http://example.com:80
https://example.com          ≡ https://example.com:443
https://example.com:8443     ≠ https://example.com
~~~

The host name in an HTTP/HTTPS URL is case-insensitive after normalization: **APP.example.com** and **app.example.com** are the same host. However, **localhost**, **127.0.0.1**, and **[::1]** are still different hosts, even if they all point to your machine. Do not infer same-origin just because two domain names resolve to the same IP address.

In JavaScript running in a browser, you can observe the origin as follows:

~~~javascript
console.log(window.location.origin);
// Example: "https://shop.example.com:8443"

console.log(new URL("https://api.example.com/v1/users").origin);
// "https://api.example.com"

console.log(new URL("https://example.com:443/a").origin);
// "https://example.com": the default HTTPS port is omitted
~~~

**Scope note:** The three-component formula is the model for standard HTTP/HTTPS. Cases such as data: URLs, documents inside specially sandboxed iframes, or certain file: contexts can have an **opaque origin** (an origin that cannot be represented by the familiar HTTP/HTTPS tuple). Do not assume every URL string has an origin that can be compared simply by string slicing.

## 2. When Do Two URLs Have the Same Origin?

Suppose the current page is loaded from:

**https://app.example.com:443/dashboard**

| Accessed URL | Same-origin? | Reason |
| --- | --- | --- |
| https://app.example.com/profile | **Yes** | Same scheme, host, and default HTTPS port; a different path has no effect. |
| https://APP.example.com:443/api/me | **Yes** | Host is case-insensitive; port is still 443. |
| https://app.example.com:8443/profile | **No** | Port 8443 differs from port 443. |
| http://app.example.com/profile | **No** | Scheme http differs from https. |
| https://api.example.com/profile | **No** | Different subdomain means a different host. |
| https://example.com/profile | **No** | Apex host differs from app.example.com. |
| https://app.example.com.evil.test/profile | **No** | This is a completely different host, even though it contains the string app.example.com. |
| https://app.example.com/profile?tab=security#top | **Yes** | Query and fragment do not change the origin. |
| https://127.0.0.1:443/profile | **No** | An IP address is not the host app.example.com. |

The check is essentially a **component-by-component comparison after browser normalization**, not checking whether two URLs share a prefix, IP address, or organization name.

A frontend application at **http://localhost:3000** calling an API at **http://localhost:8080** is **cross-origin** even though both run on the same machine. This is a common situation when developing with Spring Boot and an SPA (React, Vue, or Angular).

## 3. Origin Differs from Site and Cookie Scope

Three concepts are often confused:

| Concept | What does it evaluate? | Example |
| --- | --- | --- |
| **Origin** | Scheme + host + port; the basis of the Same-Origin Policy and CORS. | https://app.example.com and https://api.example.com have different origins. |
| **Site** | In modern *schemeful same-site* evaluation, consists of scheme and registrable domain (based on the Public Suffix List); ignores port. | https://app.example.com and https://api.example.com are typically same-site under example.com. |
| **Cookie scope** | Separate rules such as Domain, Path, Secure, SameSite, HttpOnly, and other cookie attributes. | A cookie with Domain=example.com can match multiple subdomains; a host-only cookie does not. |

Example:

~~~text
https://app.example.com  ──────┐
                               ├── same-site (typically both under example.com)
https://api.example.com  ──────┘
        However: CROSS-ORIGIN because the hosts differ.

http://app.example.com
https://app.example.com  ─────── CROSS-ORIGIN because the schemes differ.
                                With schemeful same-site, also different sites.
~~~

**Same-site does not mean same-origin.** The SameSite cookie attribute is based on site context, whereas CORS is based on origin. A cookie can be sent in a cross-origin request if cookie rules, request type, and credentials mode permit it. Conversely, a same-origin request does not necessarily send every cookie if Domain, Path, or other attributes do not match.

Do not treat cookie Domain, SameSite, or CORS as alternative ways of writing a single policy; each mechanism controls a different part of browser behavior.

## 4. What Does the Same-Origin Policy Protect?

The **Same-Origin Policy (SOP)** is a core browser policy that restricts how code running from one origin can interact with data belonging to another origin. A typical goal is to prevent JavaScript on an untrusted page from reading private content from another website where the user is logged in.

Suppose a user is logged in at **https://bank.example**, then opens **https://evil.test**. Scripts on evil.test cannot freely read the DOM or response body from bank.example simply because the user is logged in.

However, SOP **does not forbid all cross-origin requests**:

- Browsers still allow many forms of cross-origin embedding or navigation such as links, images, forms, and other resources under their own rules.
- JavaScript can initiate cross-origin fetch requests, but reading the response depends on SOP and **CORS**; some requests require a preflight before sending the actual request.
- The browser blocking JavaScript from **reading the response** does not mean the server **never received the request**. This is why SOP/CORS alone cannot solve CSRF.

Example of a page running on **https://app.example.com**:

~~~javascript
// Same origin as the page: CORS is not needed.
await fetch("/api/profile");

// Different origin because the host differs: the browser applies CORS
// if JavaScript needs to access the response.
await fetch("https://api.example.com/profile");
~~~

When active communication between two cross-origin windows or iframes is needed, **window.postMessage** can be used, but you must verify the sender's origin and specify a trusted target:

~~~javascript
// Message receiver:
window.addEventListener("message", (event) => {
  if (event.origin !== "https://app.example.com") return;
  // Only process message structure and content that have been validated.
});

// Message sender: send only to a specific known origin.
// iframe.contentWindow.postMessage(payload, "https://app.example.com");
~~~

Do not trust an origin just because it contains a similar domain substring. When sending sensitive data, avoid using target origin "*" because any origin of the receiving window could receive the message.

## 5. CORS: Allowing Cross-Origin Response Reads by Server Policy

**Cross-Origin Resource Sharing (CORS)** is an HTTP header-based mechanism for a server to inform the browser which origins are allowed to read responses through APIs such as fetch.

For example, a frontend hosted at **https://app.example.com** requests an API at **https://api.example.com**:

~~~http
GET /api/products HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
~~~

If the server allows this origin, the response may contain:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
Content-Type: application/json

{"items":[]}
~~~

The browser compares the request's Origin against the response headers to decide whether JavaScript can read the data. **The Origin header contains scheme, host, and port**, without path or query. This header may be absent in certain types of requests; do not assume it is always present.

### Preflight Requests

For certain cross-origin requests, the browser sends an **OPTIONS preflight** first. For instance, a POST with Content-Type: application/json and an X-CSRF-TOKEN header typically requires a preflight:

~~~http
OPTIONS /api/orders HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
~~~

A server that accepts the policy may return:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET, POST
Access-Control-Allow-Headers: Content-Type, X-CSRF-TOKEN
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

The browser only proceeds under CORS rules if the preflight result matches. **Preflight does not mean user authentication**, does not guarantee that the caller code is trustworthy, and does not replace server-side authorization checks.

### Credentials and Dangerous Misconfigurations

When a cross-origin frontend needs to send cookies/sessions in fetch, it usually must use the appropriate credentials option and the server must return a CORS policy allowing credentials:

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

The snippet above assumes the variable csrfToken has been legitimately obtained from the application. Cookies are still sent only when cookie rules and browser policies permit; setting credentials: "include" does not bypass SameSite or other cookie restrictions.

**Do not combine** Access-Control-Allow-Origin: * with Access-Control-Allow-Credentials: true for credentialed requests: browsers reject this combination. Also avoid blindly reflecting any client-supplied Origin while allowing credentials, as that can let untrusted websites read authenticated data.

If CORS responses depend on the request's Origin, consider the **Vary: Origin** header so intermediate caches do not mistakenly reuse CORS responses across origins.

> **Security boundary:** CORS is enforced by the browser. curl, backend scripts, or non-browser applications can send HTTP requests directly and are not prevented by SOP/CORS from reading responses. APIs must still perform authentication, authorization, and input validation as usual.

## 6. Origin, CORS, and CSRF in Spring Security

This is a critical distinction for the HTTP protection module:

- **SOP** restricts one origin from reading data of another origin in the browser.
- **CORS** is a policy that selectively opens cross-origin response access.
- **CSRF** exploits a logged-in user's browser to perform unintended state-changing requests, typically via credentials automatically attached to requests such as cookies.
- **SameSite cookies**, **CSRF tokens**, and where appropriate **Origin/Referer checks** can help defend against CSRF. Configuring CORS alone is not enough to prevent CSRF.

For example, an HTML form on another website can cause the browser to send a POST to an endpoint using a session cookie if cookie rules allow. CORS may stop that website's script from reading the result, but it will not necessarily prevent the side effects of the POST. For Spring Security applications using sessions/cookies, keep and integrate appropriate CSRF protection for state-changing operations.

### 6.1. Servlet Configuration Example (Spring Security 6.x)

An API intended to be called from the frontend application **https://app.example.com** can use a specific CORS configuration instead of opening all origins:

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
class SecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
                .cors(Customizer.withDefaults())
                .authorizeHttpRequests(auth -> auth.anyRequest().authenticated())
                .build();
        // Default CSRF protection is preserved.
    }

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.com"));
        cors.setAllowedMethods(List.of("GET", "POST"));
        cors.setAllowedHeaders(
                List.of("Content-Type", "Authorization", "X-CSRF-TOKEN"));
        cors.setAllowCredentials(true);

        UrlBasedCorsConfigurationSource source =
                new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
~~~

Key takeaways:

1. The origin in allowedOrigins is **https://app.example.com**, not a page URL like https://app.example.com/dashboard; paths are not part of an origin.
2. With the source registered for /api/**, endpoints on other paths do not automatically receive the same CORS policy.
3. The POST method only passes the **CORS check** if allowed; the request can still be blocked by authentication, authorization, or CSRF.
4. Spring Security needs to process CORS **before security authentication steps that might reject a preflight**, since preflight requests usually do not carry session cookies. Integrating cors into the security filter chain handles this requirement.

If you use a different authentication model, allowed headers, credentials, cookies, and CSRF configuration must be adjusted to match how your system actually works. The example above illustrates origin policy, not a complete security configuration for every application.

### 6.2. Reactive Configuration Example (Spring WebFlux)

In the Reactive stack, use APIs from the **org.springframework.web.cors.reactive** package for CorsConfigurationSource and UrlBasedCorsConfigurationSource:

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.CorsConfigurationSource;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
                .cors(cors -> cors.configurationSource(corsConfigurationSource()))
                .authorizeExchange(auth -> auth.anyExchange().authenticated())
                .build();
    }

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.com"));
        cors.setAllowedMethods(List.of("GET", "POST"));
        cors.setAllowedHeaders(
                List.of("Content-Type", "Authorization", "X-CSRF-TOKEN"));
        cors.setAllowCredentials(true);

        UrlBasedCorsConfigurationSource source =
                new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
~~~

From the browser's perspective, origin determination is the same in Servlet and WebFlux. The difference lies in the configuration API and request processing chain in Spring Security; do not mix up the Servlet and Reactive CorsConfigurationSource packages.

## 7. Diagnosing Cross-Origin Errors by Root Cause

A familiar error in DevTools is:

~~~text
Access to fetch at 'https://localhost:8443/api/data'
from origin 'http://localhost:3000' has been blocked by CORS policy.
~~~

First, compare **all three components**:

~~~text
Frontend: http://localhost:3000
API:      https://localhost:8443
          ^^^^              ^^^^
          different scheme  different port
~~~

Practical inspection checklist:

1. Open **DevTools → Network**, filter for the failing request, and inspect the target URL, Request Headers, and Origin.
2. If there is an **OPTIONS** request, check whether the preflight returned an appropriate 2xx or got 401/403/redirect; compare Access-Control-Request-Method/Headers with the server's allowed headers.
3. Verify whether Access-Control-Allow-Origin matches the **exact origin** of the frontend; if credentials are used, also check Access-Control-Allow-Credentials and how cookies are sent.
4. If the actual request reached the server but returned 401/403, inspect **authentication, authorization, and CSRF** in addition to CORS; a 403 error is not automatically a CORS error.
5. Check whether a reverse proxy or gateway adds/removes/duplicates CORS headers, alters scheme/host/port, or redirects to another origin. Only trust Forwarded/X-Forwarded-* when coming from a proxy configured as trusted.

You can inspect the preflight response at the HTTP level using the command:

~~~bash
curl -i -X OPTIONS "http://localhost:8080/api/orders" \
  -H "Origin: https://app.example.com" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: content-type,x-csrf-token"
~~~

If running on PowerShell, use **curl.exe** to avoid the curl alias pointing to another PowerShell cmdlet. The command above only lets you **observe how the server returns headers**; curl does not enforce SOP/CORS like a browser. Also test with an Origin not on the allowed list to confirm the server does not grant access by mistake.

### Common Pitfalls

| Pitfall | Consequence | Correct Approach |
| --- | --- | --- |
| Comparing only host, ignoring scheme and port. | Assuming HTTP/HTTPS or two different ports are same-origin. | Compare all normalized scheme, host, and port components. |
| Configuring an origin with a path: https://app.example.com/home. | Does not match the browser's Origin header. | Specify https://app.example.com. |
| Using * and enabling credentials. | The browser refuses to read credentialed responses. | Specify trusted origins explicitly. |
| Opening CORS to all origins upon seeing 403. | Increases data exposure risk or masks the real error. | Determine whether 403 comes from CORS, CSRF, or authorization. |
| Believing CORS blocks all malicious requests. | Leaves gaps for CSRF and non-browser HTTP clients. | Combine CSRF protection, authentication, authorization, and input validation. |
| Allowing Origin: null as a trusted internal origin. | May accidentally trust opaque-origin documents. | Support that case only with a clear requirement and separate risk assessment. |

## 8. Scenario Exercises

**Scenario A — Same machine, different port.** The frontend runs at http://localhost:5173 and the Spring Boot API at http://localhost:8080. Are they same-origin? What needs to be checked when calling fetch from the frontend?

**Answer:** No, because port 5173 differs from 8080. If the frontend calls the API directly cross-origin from the browser, the API needs an appropriate CORS policy; the request is still subject to the corresponding authentication and CSRF rules.

**Scenario B — Same domain, different protocol.** An application migrates from http://portal.example.com to https://portal.example.com. Are the two origins the same? How does HSTS help?

**Answer:** No, because the schemes differ. HSTS instructs the browser to prefer HTTPS for a host where the policy applies, helping limit insecure HTTP connections; it does **not** make HTTP and HTTPS the same origin.

**Scenario C — Same site, different origin.** The page https://app.example.com calls https://api.example.com with a login cookie. Are the two addresses same-site and same-origin? Does enabling CORS guarantee the cookie is sent?

**Answer:** Typically same-site under example.com according to schemeful site rules, but different origins because the hosts differ. CORS must allow the specific origin and credentials if authenticated responses need to be read; whether the cookie is sent also depends on fetch credentials, cookie Domain/Path/Secure/SameSite attributes, and browser rules.

**Scenario D — Form on an unfamiliar website.** An external website submits a POST form to a money transfer endpoint that uses a session cookie. That website is not allowed by CORS. Can you conclude the endpoint has no CSRF risk?

**Answer:** No. Submitting a form and reading the result are two separate things. If the cookie is sent and the endpoint does not validate CSRF or other appropriate protections, the action can still happen even though JavaScript on the external site cannot read the response.

**Scenario E — Spoofed Origin.** A non-browser HTTP client manually sends Origin: https://app.example.com to the API. Should the server treat this Origin as proof that the client is validly logged in?

**Answer:** No. The Origin header is not authentication information; non-browser clients can set headers themselves. Perform authentication and authorization independently of CORS.

## 9. Takeaways

- For standard HTTP/HTTPS: **Origin = scheme + host + port**. Path, query, and fragment do not participate in the comparison.
- **Different scheme, different host, or different port ⇒ different origin**. Default ports are normalized during comparison.
- **Same-origin** differs from **same-site**; SameSite cookies and CORS control different aspects.
- **SOP** restricts access across origins; **CORS** permits controlled cross-origin access as decided by the server.
- **CORS does not replace CSRF protection, authentication, or authorization**. This is the foundation for consistently implementing the HTTP protection layer in Spring Security across both Servlet and Reactive stacks.
