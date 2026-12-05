# Allowed Origins and Exact Matching

## Learning Objectives

In the **CORS** topic of the `SPRING_SECURITY_HTTP_PROTECTION` module, one of an API's most important decisions is **which origin's JavaScript is allowed to read cross-origin responses**. Spring Security helps integrate this decision into HTTP and browser defense layers alongside authentication, authorization, CSRF protection, security headers, CSP, HSTS, HTTP firewall, and session protection. This lesson focuses on identifying, matching, and configuring the set of allowed origins for both Servlet and Reactive applications.

After this lesson, you will be able to:

1. Determine the origin of a URL by **scheme, host, and port**.
2. Accurately predict which two addresses share the same origin and which are cross-origin.
3. Explain how `Origin` in the request and `Access-Control-Allow-Origin` in the response work.
4. Distinguish an explicit allowlist, the `*` wildcard, and Spring's subdomain patterns.
5. Configure, test, and diagnose origin-matching issues with Spring Security Servlet and WebFlux.

Running examples: the primary frontend at `https://app.example`, the admin frontend at `https://admin.example`, the API at `https://api.example`, and an untrusted site at `https://evil.example`. The `.example` addresses are for illustration only.

## 1. An origin is defined by three components

**Origin = scheme + host + port.**

For the URL `https://app.example:8443/dashboard?tab=orders#today`:

| Component | Value | Participates in determining origin? |
| --- | --- | --- |
| Scheme | `https` | Yes |
| Host | `app.example` | Yes |
| Port | `8443` | Yes |
| Path | `/dashboard` | No |
| Query | `tab=orders` | No |
| Fragment | `today` | No |

Origin does not include the path. JavaScript running at `https://app.example/dashboard` and `https://app.example/settings` shares the same origin if both use the same scheme, host, and port.

In HTTP, the default port is **80**; in HTTPS, it is **443**. Specifying or omitting the default port does not create a different origin. Browsers typically serialize origins in canonical form and omit the default port when setting the `Origin` header.

| Address A | Address B | Same origin? | Explanation |
| --- | --- | --- | --- |
| `https://app.example` | `https://app.example:443` | Yes | Same HTTPS, default port |
| `http://app.example` | `http://app.example:80` | Yes | Same HTTP, default port |
| `https://app.example` | `https://app.example:8443` | No | Different port |
| `http://app.example` | `https://app.example` | No | Different scheme |
| `https://app.example` | `https://api.example` | No | Different host |
| `https://app.example/a` | `https://app.example/b` | Yes | Only path differs |
| `http://localhost:3000` | `http://localhost:5173` | No | Different port |
| `http://localhost:5173` | `http://127.0.0.1:5173` | No | Different host |

Deploying an API on the same physical server does not automatically make origins match. `localhost` and `127.0.0.1` are also different hosts, even though they normally point to the same development machine.

**Cross-origin vs. cross-site:** `https://app.example` and `https://api.example` are cross-origin because their hosts differ, yet they are usually same-site under cookie evaluation rules. CORS evaluates *origin*, while cookie `SameSite` evaluates *site*. Do not assume two subdomains of the same organization will let the browser read each other's responses.

## 2. Origin in a CORS request is the calling page's origin

JavaScript on `https://app.example` calls the API at `https://api.example`:

~~~javascript
const response = await fetch("https://api.example/api/products");
const products = await response.json();
~~~

The browser can send:

~~~http
GET /api/products HTTP/1.1
Host: api.example
Origin: https://app.example
Accept: */*
~~~

Read the meaning accurately:

- `Host: api.example` is the host of the **target API**.
- `Origin: https://app.example` is the origin of the **page context initiating the request**.
- It is the calling page's origin that the API checks against its allowlist.

If the server allows this origin, the response may be:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: https://app.example
Vary: Origin

[{"id":10,"name":"Mouse"}]
~~~

The browser matches the CORS permission in the response. If all other conditions are satisfied, the frontend receives the response for processing.

If instead the response is:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: https://admin.example

[{"id":10,"name":"Mouse"}]
~~~

`https://admin.example` does **not** match the calling page's origin `https://app.example`. Even though the API may have returned HTTP 200, JavaScript at `app.example` cannot read the body because the CORS check failed.

**Key distinction:** browser CORS decides whether JavaScript can **read the response**; it does not replace authentication, authorization, or block all requests from reaching the server.

## 3. Match origins exactly; avoid substring matching

A typical allowlist might contain:

~~~text
https://app.example
https://admin.example
~~~

Only the listed origins are granted CORS permission under this configuration. The following addresses are **not** equivalent to `https://app.example`:

- `http://app.example` — different scheme.
- `https://app.example:8443` — different port.
- `https://login.app.example` — different host.
- `https://app.example.attacker.test` — completely different host, even though it starts with the string `app.example`.
- `https://evil-app.example` — different host, even though it contains a familiar substring.
- `https://api.example` — this is the API's origin, not the frontend's origin.
- `https://other.example` — not on the allowlist.

This is a dangerous implementation mistake:

~~~java
// WRONG: a hostname controlled by a third party can contain the substring "app.example".
boolean allow = origin.contains("app.example");

// WRONG: https://app.example.attacker.test also starts with the same prefix.
boolean allowPrefix = origin.startsWith("https://app.example");
~~~

Both checks ignore hostname label boundaries or unusual URL cases. Do not build CORS checks using `contains`, `startsWith`, or custom partial domain matching. Use Spring Framework's CORS components and canonical origin values.

**Origin configuration must not contain paths:** strings like `https://app.example/login` or `https://app.example/` are not canonical origin representations for an allowlist. Putting login paths or SPA routes into CORS configuration confuses URLs with origins.

### Do not combine multiple origins into one header

The following response does not validly permit two frontends:

~~~http
Access-Control-Allow-Origin: https://app.example, https://admin.example
~~~

`Access-Control-Allow-Origin` must be **a single specific origin** or `*` when valid; it is not a comma-separated list. If the API trusts both frontends, the server matches `Origin` on each request and returns a single corresponding value:

~~~http
# Request from app.example
Access-Control-Allow-Origin: https://app.example
Vary: Origin
~~~

~~~http
# Request from admin.example
Access-Control-Allow-Origin: https://admin.example
Vary: Origin
~~~

`Vary: Origin` tells intermediate caches that the response or CORS headers may depend on the request's `Origin` header. If a cache reuses a response across origins without distinguishing them, the frontend can experience hard-to-reproduce errors.

## 4. Allowed origins, wildcards, and Spring patterns

There are three distinct mechanisms to tell apart:

| Configuration style | Meaning | Suitable when |
| --- | --- | --- |
| `allowedOrigins` with specific origins | Allows only the listed origins | Number of frontends is known ahead of time and stable |
| `Access-Control-Allow-Origin: *` header | Allows any origin to read the response under valid wildcard conditions | Public API, not using cross-origin credentials mode |
| `allowedOriginPatterns` in Spring | Matches the origin against server-defined patterns and returns the specific matched origin | Many frontends following a trustworthy hostname convention |

### 4.1. Specific allowed origins

~~~java
CorsConfiguration cors = new CorsConfiguration();
cors.setAllowedOrigins(List.of(
    "https://app.example",
    "https://admin.example"
));
~~~

With this configuration:

- A request with `Origin: https://app.example` can be permitted.
- A request with `Origin: https://admin.example` can be permitted.
- A request with `Origin: https://evil.example` is rejected under CORS policy.

This is the easiest option to audit when there are only a few trusted origins.

### 4.2. `*` is not a subdomain wildcard in the response

The following line is **not** a way to allow all subdomains of `example.com`:

~~~http
Access-Control-Allow-Origin: https://*.example.com
~~~

In the `Access-Control-Allow-Origin` response header, `*` is only valid as a full wildcard value, not as part of a hostname. Browsers do not understand forms like `https://*.example.com` in this header.

With a CORS response containing `Access-Control-Allow-Origin: *`, the browser can grant read access to any origin when the request meets the corresponding conditions, but it **will not** accept this wildcard for requests with `credentials: "include"`.

### 4.3. Allowed origin patterns in Spring

If there are many genuinely trusted subdomains, Spring Framework supports:

~~~java
CorsConfiguration cors = new CorsConfiguration();
cors.setAllowedOriginPatterns(List.of(
    "https://*.trusted.example"
));
~~~

When a request from `https://team.trusted.example` matches the pattern, Spring responds with the specific origin:

~~~http
Access-Control-Allow-Origin: https://team.trusted.example
Vary: Origin
~~~

Spring also supports port patterns, such as `https://*.trusted.example:[8080,8081]`. Pattern syntax is a **server-side matching rule**, not syntax to copy verbatim into `Access-Control-Allow-Origin`.

**Trust-scope warning:** patterns cover more origins than an explicit allowlist. If users can create their own subdomains, or if unmanaged DNS records are at risk of subdomain takeover, an untrusted subdomain can match the pattern. For sensitive APIs, prefer explicit individual origins and only open a pattern when strict subdomain governance is in place.

### 4.4. Working with credentials

When the frontend uses session cookies or needs to send cross-origin credentials:

~~~javascript
const response = await fetch("https://api.example/api/me", {
  credentials: "include"
});
~~~

For the browser to let JavaScript read the response, the API needs to return the corresponding CORS permissions:

~~~http
Access-Control-Allow-Origin: https://app.example
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

`Access-Control-Allow-Origin: *` does not work with `credentials: "include"`, even if `Access-Control-Allow-Credentials: true` is present. In Spring, combining `setAllowedOrigins(List.of("*"))` with `setAllowCredentials(true)` is an invalid configuration that the framework may reject.

`allowedOriginPatterns` can be used with `allowCredentials(true)` because Spring returns the specific matched origin. However, that **does not make an overly broad pattern safe**.

Whether cookies are actually sent still depends on `credentials`, `SameSite`, `Secure`, domain/path, and browser cookie policy. Enabling credentials does not automatically trigger a preflight.

## 5. Special cases of the Origin header

### 5.1. `Origin: null`

Certain contexts have an *opaque origin*, such as some sandboxed documents or `file:` contents, represented by the literal text value `null`:

~~~http
Origin: null
~~~

This is **not** a frontend with a verified hostname. Do not add `null` to your allowlist by default just to test a local HTML page. Run development pages over HTTP(S) at an explicit origin, such as `http://localhost:5173`.

Distinguish between the header being completely **absent** and the header having the string value `"null"`. The two cases are not equivalent.

### 5.2. Missing Origin header

Some requests do not carry `Origin`: non-browser requests, same-origin requests, or situations outside standard CORS checks. The server must not treat "no Origin" as proof that the caller is trustworthy.

An API must always enforce authentication, authorization, and appropriate HTTP protection layers.

### 5.3. Origin can be spoofed from curl

~~~bash
curl -i "https://api.example/api/profile" \
  -H "Origin: https://app.example"
~~~

A non-browser client can set `Origin` arbitrarily. Spring may return CORS headers for that origin, but this **does not authenticate identity** or authorize reading protected data. CORS is a mechanism between the browser and the server; curl does not enforce SOP/CORS like a browser.

### 5.4. Why not use Origin as the sole CSRF check?

The `Origin` header can be useful in a strategy for verifying the source of state-changing requests, but a **CORS allowlist** does not prevent CSRF on its own. Certain cross-site requests can reach the API without a preflight; JavaScript being unable to read the response does not mean the state-changing side effect was prevented.

Spring Security must continue enforcing CSRF protection tailored to how the application uses session cookies, tokens, and state-changing operations.

## 6. Applying this in Spring Security Servlet

In a Spring MVC and Spring Security application, create a `CorsConfigurationSource` and integrate it via `HttpSecurity.cors`:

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
class ServletSecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
            .cors(Customizer.withDefaults())
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .build();
    }

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of(
            "https://app.example",
            "https://admin.example"
        ));
        cors.setAllowedMethods(List.of("GET", "POST", "PUT"));
        cors.setAllowedHeaders(List.of("Authorization", "Content-Type"));
        cors.setExposedHeaders(List.of("X-Request-Id"));
        cors.setMaxAge(600L);

        // Only enable when reading responses from requests with credentials is needed.
        cors.setAllowCredentials(true);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
~~~

Key points to read accurately:

- `allowedOrigins` lists **frontend origins**, not the API's origin.
- `allowedMethods` and `allowedHeaders` are CORS permissions for methods/request headers; they do **not** grant endpoint authorization.
- `setAllowCredentials(true)` must be evaluated against the application's session/cookie or credentials model. Do not enable it indiscriminately if unused.
- `/api/**` is the path pattern on the server to which this CORS policy applies; it is not an origin component.
- `http.cors(Customizer.withDefaults())` integrates CORS handling into Spring Security, allowing preflights to be handled before filters that require authentication, since preflights do not carry cookies/tokens like actual requests.
- `anyRequest().authenticated()` still requires authentication; this snippet does not yet configure a specific resource server, session login, or authorization rules.

When deploying across multiple environments, only include `http://localhost:5173` in dev if needed; avoid keeping localhost or test environments in the production allowlist.

If the API genuinely uses session cookies, build dedicated session and CSRF protection. Do not assume that every request from an allowed origin is already authenticated or authorized to modify data.

## 7. Equivalent configuration for Spring Security Reactive / WebFlux

On WebFlux, use `ServerHttpSecurity`, `SecurityWebFilterChain`, and `UrlBasedCorsConfigurationSource` from the reactive package:

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
class ReactiveSecurityConfiguration {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of(
            "https://app.example",
            "https://admin.example"
        ));
        cors.setAllowedMethods(List.of("GET", "POST", "PUT"));
        cors.setAllowedHeaders(List.of("Authorization", "Content-Type"));
        cors.setAllowCredentials(true);
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);

        return http
            .cors(spec -> spec.configurationSource(source))
            .authorizeExchange(auth -> auth
                .anyExchange().authenticated())
            .build();
    }
}
~~~

Origin rules in reactive and servlet have the same semantics. They differ in filter/security chain types. When using `CorsWebFilter` or configuring CORS at the WebFlux handler level, control execution order relative to the security chain and avoid duplicating CORS rules across multiple layers.

**General principle:** preflights must be handled appropriately before authentication blocks OPTIONS; the actual request afterward must still pass authentication, authorization, CSRF, and corresponding defense layers.

## 8. Testing exact origin matching

### 8.1. Matrix of valid and invalid origins

Suppose the API allows the two origins `https://app.example` and `https://admin.example`:

| Request Origin | Expected decision | Reason |
| --- | --- | --- |
| `https://app.example` | Allow | Matches allowlist |
| `https://admin.example` | Allow | Matches allowlist |
| `http://app.example` | Reject | Different scheme |
| `https://app.example:8443` | Reject | Different port |
| `https://app.example.attacker.test` | Reject | Look-alike spoofed host |
| `https://login.app.example` | Reject | Different subdomain, not listed |
| `https://evil.example` | Reject | Unrecognized origin |
| `http://localhost:5173` | Reject in production | Dev origin not in allowlist |
| `null` | Reject | Do not grant permissions to opaque origin |

Note: depending on the filter, a request from a disallowed origin may receive HTTP 403 or a response without CORS headers, but in the browser the key outcome is **no permission to read**. If the request requires a preflight, a rejected preflight prevents the browser from sending the main request.

### 8.2. Checking actual requests with curl

~~~bash
# Valid origin:
curl -i "https://api.example/api/products" \
  -H "Origin: https://app.example"

# Look-alike spoofed origin:
curl -i "https://api.example/api/products" \
  -H "Origin: https://app.example.attacker.test"

# Same host but different scheme:
curl -i "https://api.example/api/products" \
  -H "Origin: http://app.example"
~~~

Replace the example domains with your real application addresses before running. Curl is a tool for inspecting HTTP headers, not a browser; do not treat curl's ability to read the body as proof that CORS works properly.

### 8.3. Checking preflight

~~~bash
curl -i -X OPTIONS "https://api.example/api/orders" \
  -H "Origin: https://app.example" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: authorization, content-type"
~~~

With a valid origin and method/headers, the response may look like:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example
Access-Control-Allow-Methods: GET,POST,PUT
Access-Control-Allow-Headers: Authorization,Content-Type
Access-Control-Allow-Credentials: true
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
~~~

Change `Origin` to `https://evil.example` and verify the preflight is rejected. Spring CORS may return `403 Invalid CORS request`. Even when preflight succeeds, the actual response must also carry appropriate CORS headers for JavaScript to read it.

### 8.4. Servlet testing example with MockMvc

Once the sample application has configured CORS per section 6, you can write integration tests:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.options;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class CorsOriginIntegrationTest {

    @Autowired
    MockMvc mvc;

    @Test
    void allowsTrustedOrigin() throws Exception {
        mvc.perform(options("/api/orders")
                .header("Origin", "https://app.example")
                .header("Access-Control-Request-Method", "POST")
                .header("Access-Control-Request-Headers",
                    "authorization,content-type"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Access-Control-Allow-Origin", "https://app.example"));
    }

    @Test
    void rejectsOtherOrigin() throws Exception {
        mvc.perform(options("/api/orders")
                .header("Origin", "https://evil.example")
                .header("Access-Control-Request-Method", "POST"))
            .andExpect(status().isForbidden());
    }
}
~~~

This is a **test template** based on the corresponding Spring Boot configuration and dependencies, not a test already run against a specific application. For WebFlux, use `WebTestClient` to send similar `Origin` and `Access-Control-Request-Method` headers, then assert the response.

## 9. Diagnosing deployment issues

| Symptom | Possibilities to check | Action |
| --- | --- | --- |
| Works in dev, fails in production | Production frontend origin not added | Check the actual `Origin` in DevTools and environment config |
| Only HTTPS works or vice versa | Mixing up `http` and `https` | Compare schemes; avoid loosening the allowlist automatically |
| Fails when dev server changes port | Origin has a new port | Update the exact origin in the dev environment |
| Admin frontend is blocked | `https://admin.example` not allowed yet | Verify trust permissions, then add the exact origin |
| Preflight OPTIONS gets 401/403 | Authentication or proxy blocks OPTIONS before CORS | Check filter ordering, routes, and OPTIONS response |
| Preflight succeeds but actual response fails CORS | Actual response lacks or has wrong `Allow-Origin` | Inspect the final HTTP response, including 401/403/500 errors |
| Response contains multiple `Access-Control-Allow-Origin` headers | App and gateway both inject the header | Choose a single layer responsible for CORS policy |
| Request with credentials uses `*` | Wildcard invalid in credentials mode | Return specific origin and `Allow-Credentials: true` when needed |
| Intermittent failures through cache/CDN | Cache does not distinguish Origin | Check `Vary: Origin` and cache variants |
| Page opened from local file sends `Origin: null` | Opaque origin | Use a local HTTP server; do not indiscriminately allow `null` |

Behind a reverse proxy or TLS termination, the browser may reach the frontend over HTTPS while the internal backend receives HTTP. The origin to check is **the frontend page's origin as seen by the browser**, not the internal backend address. If a CDN/gateway alters headers or injects duplicate CORS headers, Spring configuration in the downstream service may be correct while the frontend still fails.

## 10. Applied questions

**Scenario A.** The frontend runs at `https://app.example:443`. The allowlist contains `https://app.example`. Are these the same origin?

**Answer:** Yes. HTTPS uses default port 443, and browsers typically serialize it as `https://app.example`.

**Scenario B.** The API allows `https://app.example`. Would a page at `https://app.example.attacker.test` pass the check if the backend used `origin.startsWith("https://app.example")`?

**Answer:** Yes, there is a risk. Prefix matching ignores hostname boundaries, so replace it with Spring's standard origin allowlist mechanism.

**Scenario C.** You want to allow both the main app and admin frontends. Can the response contain `Access-Control-Allow-Origin: https://app.example, https://admin.example`?

**Answer:** No. The server must match each request and return **one** specific origin. Use `setAllowedOrigins(List.of(...))`.

**Scenario D.** You configured `allowedOriginPatterns("https://*.trusted.example")`. Could the response header be `Access-Control-Allow-Origin: https://*.trusted.example`?

**Answer:** No. The pattern is evaluated on the server. When matched, Spring returns the actual accepted origin value, such as `https://team.trusted.example`.

**Scenario E.** The API returns `Access-Control-Allow-Origin: *` and `Access-Control-Allow-Credentials: true`. Can a frontend calling with `credentials: "include"` read the data?

**Answer:** No. Under that credentials mode, wildcards are disallowed. Return a specific trusted origin along with `Access-Control-Allow-Credentials: true`.

**Scenario F.** Sending `curl` with `Origin: https://app.example` returns private user data. Can `Origin` therefore replace authentication?

**Answer:** No. `curl` can spoof `Origin`; the API must authenticate and authorize every request. If an unauthorized client can read data, that is an API protection bug, not something fixed by CORS alone.

---

**Remember:** A page's origin is determined by **scheme, host, and port**. To grant cross-origin response read access, Spring Security must match `Origin` strictly against a trusted list and return **one** valid `Access-Control-Allow-Origin` value. Wildcards and patterns must be used accurately; never equate CORS permissions with authentication, authorization, CSRF, or cookie policies.
