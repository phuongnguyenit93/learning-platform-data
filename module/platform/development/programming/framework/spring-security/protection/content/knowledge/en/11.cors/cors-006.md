# Allowed Origin Patterns and Expanded Trust Scope

## 1. Objective and context

In the **SPRING_SECURITY_HTTP_PROTECTION** module, CORS is one of Spring Security's HTTP and browser defense layers. When an API must serve multiple cross-origin frontends, development teams often want a concise configuration, such as allowing all subdomains under a domain. Spring Framework provides `CorsConfiguration#setAllowedOriginPatterns` to express this requirement.

More important than syntax is that **every origin matching the pattern is allowed to let JavaScript at that origin read the API's CORS responses**. If the API uses session cookies, read permissions may apply to a logged-in user's data. Therefore, widening a pattern also **widens the trust boundary**.

After this lesson, you will be able to:

1. Distinguish `allowedOrigins`, `allowedOriginPatterns`, and the `Access-Control-Allow-Origin` header.
2. Understand how Spring patterns match scheme, hostname, and port; know cases that typically match or fail to match.
3. Explain why Spring technically supports patterns with credentials, yet broad patterns can still cause data exposure.
4. Assess real risk sources: user-created subdomains, third-party hosting, subdomain takeover, XSS, test domains, and DNS changes.
5. Integrate Servlet and Reactive CORS; test both allowed and rejected cases with preflights, browsers, and integration tests.
6. Design allowlists by environment, tenant, and trust level, while maintaining authentication, authorization, CSRF, and session protections.

The `.example.com` and `.test` hostnames below are hypothetical examples. Replace them with your organization's real origins in production deployments.

## 2. Recap: CORS grants read permission to an origin

An **origin** is the triple *scheme + host + port*. For example, these two addresses:

- `https://app.example.com`
- `https://app.example.com:8443`

are two different origins because their ports differ. Meanwhile, `https://app.example.com/dashboard` and `https://app.example.com/profile` share the same origin; the path does not participate in identifying an origin.

JavaScript running on `https://team.ui.example.com` sends:

~~~http
GET /api/me HTTP/1.1
Host: api.example.com
Origin: https://team.ui.example.com
~~~

The server should let JavaScript read the response only when that origin belongs to the set trusted under CORS policy. The response may be:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: https://team.ui.example.com
Vary: Origin

{"userId":42,"displayName":"Lan"}
~~~

`Access-Control-Allow-Origin` is a header **the server returns to the browser**. Its value must be a specific allowed origin or `*` when CORS wildcard rules permit it. A pattern such as `https://*.ui.example.com` is not a valid value for the browser to expand on its own in the response header.

CORS does not replace authentication or authorization: a page permitted to read a response only receives data for a request already authenticated and authorized by the API. Conversely, a client like `curl` can set `Origin` arbitrarily and is not governed by browser SOP; the API must still enforce access controls.

## 3. Three easily confused mechanisms

| Component | Where configured / appears | Meaning |
| --- | --- | --- |
| `setAllowedOrigins(List.of("https://app.example.com"))` | Spring Framework configuration | Allows explicitly listed origins |
| `setAllowedOriginPatterns(List.of("https://*.ui.example.com"))` | Spring Framework configuration | Allows origins **matching the pattern** |
| `Access-Control-Allow-Origin: https://a.ui.example.com` | HTTP response from API | Allows the browser at this exact origin to read the response if other conditions pass |
| `Access-Control-Allow-Origin: *` | HTTP response from API | Full wildcard, valid only in corresponding CORS cases |

Example:

~~~java
import java.util.List;
import org.springframework.web.cors.CorsConfiguration;

CorsConfiguration cors = new CorsConfiguration();

cors.setAllowedOriginPatterns(List.of(
    "https://*.ui.example.com"
));
~~~

When a valid request carries `Origin: https://team.ui.example.com`, Spring checks this origin against the pattern; if it matches, Spring normally emits the **specific origin** in the response:

~~~http
Access-Control-Allow-Origin: https://team.ui.example.com
Vary: Origin
~~~

Spring **does not** emit:

~~~http
# Not a valid response per CORS syntax:
Access-Control-Allow-Origin: https://*.ui.example.com
~~~

Key distinction: **a pattern is only how the server decides which origins are accepted**; the browser evaluates the `Access-Control-Allow-Origin` value returned by the server, without re-running Spring's pattern algorithm.

## 4. `allowedOriginPatterns` syntax in Spring

Spring Framework supports origin patterns with `*` in the hostname portion and a port list after a colon inside square brackets. Typical examples:

~~~java
CorsConfiguration cors = new CorsConfiguration();

// Allows a frontend domain with matching subdomains.
cors.setAllowedOriginPatterns(List.of(
    "https://*.ui.example.com"
));
~~~

~~~java
// Example of specific ports for a controlled development environment.
cors.setAllowedOriginPatterns(List.of(
    "https://*.ui.example.com:[8443,9443]"
));
~~~

~~~java
// Allows all ports on hostnames matching the pattern.
// Only use when genuinely justified and the expanded scope has been assessed.
cors.setAllowedOriginPatterns(List.of(
    "https://*.ui.example.com:[*]"
));
~~~

Points to remember:

- **Scheme:** `https://...` does not automatically allow `http://...`. Opening HTTP for testing convenience can introduce deployment risk.
- **Host:** wildcards in patterns are applied by Spring when matching origins. Do not assume `*` can only match a single subdomain level; test multi-label hostnames like `a.b.ui.example.com` if your DNS model can produce them.
- **Port:** an origin with a non-default port is a different origin. Specify the exact list of ports browsers may send. A wildcard port opens a broader scope than an explicit port list.
- **Path:** `/login` or `/api` is not part of an origin and must not be placed in an origin pattern. API paths are restricted separately by registering `CorsConfiguration` on `/api/**`.
- **The `*` value:** `setAllowedOriginPatterns(List.of("*"))` means allowing **every origin** under Spring's pattern mechanism, not "all trusted subdomains."
- **Not regex:** do not pass Java regular expressions such as `^https://.*\\.example\\.com$` assuming Spring interprets them as regex syntax.

A broad `allowedOriginPatterns` can match more origins than expected. Test the actual policy against the exact Spring version you deploy before considering a pattern safe.

### 4.1. Concrete comparison table

Suppose:

~~~java
cors.setAllowedOriginPatterns(List.of(
    "https://*.ui.example.com"
));
~~~

With Spring's typical hostname pattern behavior, scenarios to test include:

| Origin sent to API | Expected result | Reason |
| --- | --- | --- |
| `https://team.ui.example.com` | Matches | Subdomain matches pattern |
| `https://admin.ui.example.com` | Matches | Another subdomain in the same scope |
| `https://a.b.ui.example.com` | May match | `*` in Spring can span multiple characters; test multi-level hostnames |
| `https://ui.example.com` | Does not match `*.ui.example.com` | Pattern requires a dot and subdomain prefix |
| `http://team.ui.example.com` | Does not match | Different scheme |
| `https://team.ui.example.com:8443` | Does not match pattern without port 8443 | Different port |
| `https://team.ui.example.com.evil.test` | Does not match | Wrong hostname suffix |
| `https://evil.test` | Does not match | Host out of scope |

Note: **syntactically matching a pattern does not mean that frontend is trustworthy**. The `admin.ui.example.com` row is only safe when that hostname is actually controlled by a trusted operations team; every matched origin receives corresponding CORS read privileges.

If you also need to allow the apex/root hostname `https://ui.example.com`, configure it separately and intentionally rather than assuming `*` covers the base hostname.

### 4.2. Can specific origins and patterns be combined?

Spring lets you configure allowed origin sources as needed, but doing so **expands the accepted origin set**. Avoid adding a broad pattern alongside a specific allowlist without realizing it can undermine the allowlist.

Example:

~~~java
CorsConfiguration cors = new CorsConfiguration();

cors.setAllowedOrigins(List.of(
    "https://app.example.com"
));
cors.setAllowedOriginPatterns(List.of(
    "https://*.ui.example.com"
));
~~~

This policy can accept both the specific origin `https://app.example.com` **and** origins matching `https://*.ui.example.com`. Treat both sets as the API's trust scope during review; do not read only the explicit list and overlook the pattern.

## 5. Patterns with credentials: technically valid, trust-risky

Spring Framework lets `allowedOriginPatterns` combine with `allowCredentials(true)`. When an origin matches the pattern, Spring returns the **specific origin value**, satisfying the browser rule that forbids `Access-Control-Allow-Origin: *` for `credentials: "include"` requests.

Example:

~~~java
CorsConfiguration cors = new CorsConfiguration();
cors.setAllowedOriginPatterns(List.of(
    "https://*.ui.example.com"
));
cors.setAllowCredentials(true);
~~~

A page at `https://team.ui.example.com` can send:

~~~javascript
const response = await fetch("https://api.example.com/api/me", {
  credentials: "include"
});
const profile = await response.json();
~~~

The server can respond:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://team.ui.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
Content-Type: application/json

{"userId":42,"email":"lan@example.com"}
~~~

If the cookie is sent by the browser, the user is logged in, and all CORS conditions pass, JavaScript from `team.ui.example.com` can read personal data.

**This is a significant permission:** with `allowCredentials(true)`, every origin matching the pattern can become a reader of user data backed by session cookies. Therefore, the pattern must reflect **the set of trusted applications**, not "every DNS record under the company domain."

### 5.1. Why is `allowedOrigins("*")` different from `allowedOriginPatterns("*")`?

The following two configurations look similar yet differ in how Spring builds the response:

~~~java
// CORS wildcard in allowedOrigins + credentials:
cors.setAllowedOrigins(List.of("*"));
cors.setAllowCredentials(true); // Not a valid combination.
~~~

~~~java
// Pattern wildcard + credentials:
cors.setAllowedOriginPatterns(List.of("*"));
cors.setAllowCredentials(true); // Syntactically accepted by Spring.
~~~

In the first case, Spring does not permit combining origin wildcard `*` and credentials that way. In the second case, Spring can reflect **the specific origin matched by pattern `*`** into the response and send `Access-Control-Allow-Credentials: true`.

The second combination is **extremely broad**: any origin at all can be echoed back as permitted to read responses containing credentials. Just because it is syntactically valid for the browser does not mean it is safe in an application with session cookies or private data.

### 5.2. Distinguishing Fetch mode from whether cookies are actually sent

`credentials: "include"` makes the browser apply the CORS check for that credentials mode. The browser may still **withhold cookies** due to `SameSite`, `Secure`, domain/path, or third-party cookie policy. The absence of `Cookie` in the request **does not make** `Access-Control-Allow-Origin: *` valid for `include` mode.

If the backend uses a bearer token set manually by the frontend via `Authorization`, you must still check preflight for this header and validate the token on the API. Having a token does not make an origin automatically trustworthy; a malicious frontend can exploit any place where the backend or browser exposes access, especially if a cookie authentication path also exists.

## 6. Attack scenario: user-controlled subdomain granted access by pattern

Suppose an organization has:

- An API authenticated with session cookies: `https://api.example.com`.
- The official frontend: `https://app.example.com`.
- A service letting customers create custom HTML/JavaScript pages: `https://customer-123.ui.example.com`.

The development team configures:

~~~java
cors.setAllowedOriginPatterns(List.of(
    "https://*.ui.example.com"
));
cors.setAllowCredentials(true);
~~~

An attacker legitimately registers a subdomain `attacker.ui.example.com` on the page-builder service. A user who is logged into the API also visits that page. If the browser allows sending the API cookie in this context and the API returns session-backed data, JavaScript on the attacker's page can execute:

~~~javascript
const response = await fetch("https://api.example.com/api/me", {
  credentials: "include"
});
const profile = await response.json();

// The attacker can use data that the browser allowed JavaScript to read.
console.log(profile);
~~~

The browser sends:

~~~http
GET /api/me HTTP/1.1
Host: api.example.com
Origin: https://attacker.ui.example.com
Cookie: SESSION=<session-cookie-if-allowed>
~~~

If Spring allows this origin via the pattern:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://attacker.ui.example.com
Access-Control-Allow-Credentials: true

{"userId":42,"email":"lan@example.com"}
~~~

JavaScript on the attacker-controlled subdomain can read the user's data. **No `Origin` header spoofing in the browser is needed**: the attacker is running code on an actual origin matching the pattern.

### 6.1. Why SameSite may not save this configuration

`https://attacker.ui.example.com` and `https://api.example.com` are **cross-origin**, yet under standard cookie policy they remain **same-site**: same HTTPS scheme and registrable domain `example.com`.

Consequently, a `SameSite=Lax` or `SameSite=Strict` session cookie for the API can still be sent on qualifying same-site requests if Fetch uses `credentials: "include"` and other cookie conditions pass. `SameSite` does not distinguish the official frontend from a dangerous subdomain on the same site.

This is why the **CORS allowlist** must govern where JavaScript can read data; relying solely on the `SameSite` attribute is not enough to compensate for an overly broad pattern.

### 6.2. What if the API requires tokens and authorization?

Authentication and authorization remain essential; if a request lacks valid credentials, the API must reject it. However, do not assume this eliminates all CORS risks: the application might have session cookies, a legacy cookie-authenticated endpoint, or response information an attacker can read whenever the browser attaches credentials automatically. On an authenticated application, CORS still determines which frontends the browser shares data with.

**Appropriate mitigation:** isolate subdomains where users can host JavaScript away from the trusted frontend set; use a separate hostname or site for untrusted content, and allowlist explicit origins for sensitive APIs.

## 7. Real-world sources of expanded trust scope

A hostname pattern cannot determine **who controls the JavaScript content** at each origin. All of the following cases require review:

| Situation | Why can a pattern be dangerous? | How to control |
| --- | --- | --- |
| User-generated subdomains | Users can upload their own JavaScript on an origin matching the pattern | Isolate untrusted hosting domains; avoid covering them with a credentialed pattern |
| Subdomain takeover | A DNS `CNAME` points to an abandoned or unclaimed third-party service | Inventory DNS, remove dangling records, govern claiming rights |
| Per-branch hosting/previews | Preview builds contain unreviewed code yet match the wildcard | Separate environments; restrict access and origins |
| Vendor-operated subdomains | Third parties control content or security posture | Add origins to the allowlist only after review and access governance |
| XSS on a subdomain | Injected script can leverage that origin's CORS privileges | Fix XSS, enforce appropriate CSP, minimize origins with read rights |
| Staging/dev environments | Test apps have looser controls than production | Use separate allowlists, APIs, and sessions per environment |
| Wildcard ports | Services on other ports on the host may receive unintended access | Declare exact ports or avoid wildcard ports |
| Ownership/DNS changes | A once-trusted hostname may change operators | Review origins periodically and when retiring services |

**TLS is not enough to prove a frontend is trustworthy:** a subdomain with a valid HTTPS certificate can still serve customer-controlled content. Likewise, sharing a registrable domain does not imply equal trust or the same application owner.

### 7.1. Do not use naive string checks instead of Spring CORS

Two wrong examples:

~~~java
// WRONG: attacker.example.com.evil.test can slip through if checking substrings only.
boolean allowed = origin.contains("example.com");

// WRONG: https://app.example.com.attacker.test starts with the same prefix.
boolean allowedByPrefix =
    origin.startsWith("https://app.example.com");
~~~

Besides failing to validate the full hostname, this approach easily misses scheme, port, `Origin: null`, and malformed origins. Use an explicit origin list or the framework's pattern mechanism, combined with assessing **actual ownership and trust level** of each host group.

## 8. Designing safer policies for multiple frontends

The right approach depends on the scope and provenance of the frontends:

| Need | Suitable choice | What to avoid |
| --- | --- | --- |
| A few fixed production frontends | `allowedOrigins` with an exact list | Opening wildcards just to avoid managing a few addresses |
| Many internal frontends controlled by one team | Pattern scoped to a strictly governed namespace | Putting preview/user-content hosts in the same namespace |
| Multi-tenant apps with custom domains | Registry of tenant-verified origins, controlled dynamic allowlist | Taking every `Origin` value and reflecting it unconditionally |
| Local development | Localhost origin with exact port in dev config | Opening all localhost ports in production |
| Public API, no credentials | Consider CORS wildcard when truly public access is intended | Using wildcards for personalized data |
| Admin API or sensitive data | Explicit origins, strict sessions and authorization | Patterns covering every organizational subdomain |

### 8.1. Example of a finite internal frontend set

Instead of a pattern:

~~~java
CorsConfiguration cors = new CorsConfiguration();
cors.setAllowedOrigins(List.of(
    "https://app.example.com",
    "https://admin.example.com",
    "https://reports.example.com"
));
cors.setAllowCredentials(true);
~~~

Even if a few frontends are added later, an explicit allowlist remains easy to audit: each new origin needs a justification and an operational owner.

### 8.2. When a pattern is unavoidable

Suppose all trusted frontends are deployed exclusively in the `*.internal-ui.example.com` namespace managed by a dedicated team. If DNS/hosting governance guarantees no outside party controls any subdomain, you may consider:

~~~java
CorsConfiguration cors = new CorsConfiguration();
cors.setAllowedOriginPatterns(List.of(
    "https://*.internal-ui.example.com"
));
cors.setAllowCredentials(true);
~~~

Practical conditions must accompany this:

1. Never allow users, tenants, or partners to place JavaScript at a matching origin.
2. Govern DNS, certificate, and application lifecycles to prevent subdomain takeover.
3. Enforce HTTPS; do not open `http://` unnecessarily.
4. Restrict ports, environments, and API paths to exactly where the policy applies.
5. Test untrusted origins and update configuration whenever hosting models change.
6. Keep authentication, authorization, and CSRF enforced on actual requests.

**The security boundary is not whether the pattern name looks neat, but the set of applications that can actually match the pattern and execute JavaScript.**

### 8.3. Multiple tenants with custom domains

In a multi-tenant application, frontends may exist at `https://store-one.customer.test` and `https://store-two.partner.test`. A broad pattern like `https://*` does not verify that a domain belongs to a valid tenant. A stronger design:

- The tenant registers its exact origin, the server **verifies control of the origin** via an independent process, and stores it in a trusted registry.
- The CORS policy looks up the origin in the approved registry rather than reflecting arbitrary `Origin` headers.
- User identity or tokens must still map to a tenant authorized to access the data. **CORS does not replace tenant access control**.
- Allow credentials only when genuinely needed; if using cookies across sites, evaluate `SameSite=None; Secure`, third-party cookie policies, and CSRF risks.
- Revoke the origin when a tenant cancels, switches domains, or loses domain control.

In Spring, you can implement a `CorsConfigurationSource` returning per-path/per-request configuration backed by a controlled registry. Never query data and grant broad permissions based solely on a client-supplied hostname. Tenant and domain verification is an operational system responsibility, not something `allowedOriginPatterns` provides on its own.

## 9. Spring Security Servlet configuration

With Spring MVC + Spring Security, register a `CorsConfigurationSource` and enable `http.cors(...)` so preflights are handled early enough:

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

        // Only use a pattern if the entire namespace is governed reliably.
        cors.setAllowedOriginPatterns(List.of(
            "https://*.internal-ui.example.com"
        ));
        cors.setAllowedMethods(List.of("GET", "POST", "PUT"));
        cors.setAllowedHeaders(List.of(
            "Authorization", "Content-Type", "X-CSRF-TOKEN"
        ));
        cors.setExposedHeaders(List.of("X-Request-Id"));
        cors.setAllowCredentials(true);
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
~~~

**Meaning:**

- `allowedOriginPatterns` defines the set of frontend origins; not the API's domain name.
- `setAllowCredentials(true)` enables CORS responses for the corresponding credentials mode; it does not create cookies or authenticate sessions.
- `allowedMethods`/`allowedHeaders` are used when the browser performs a preflight, such as for `PUT` or `Content-Type: application/json`.
- `registerCorsConfiguration("/api/**", cors)` applies the policy to **API paths**, independent of the origin pattern.
- `http.cors(Customizer.withDefaults())` allows preflights to be processed before filters requiring authentication would reject `OPTIONS` for missing cookies.
- `anyRequest().authenticated()` protects actual requests. The example does not yet configure a login/token mechanism; real projects must add authentication, authorization, CSRF, and session protections.

If the application already configures CORS in Spring MVC via `@CrossOrigin` or `WebMvcConfigurer`, avoid settings that conflict with Security configuration or gateways. Do not enable multiple layers that automatically reflect origins and produce duplicate CORS headers on the response.

## 10. Spring Security Reactive / WebFlux configuration

In Spring WebFlux, use `ServerHttpSecurity` and `SecurityWebFilterChain` with the reactive CORS source:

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
        cors.setAllowedOriginPatterns(List.of(
            "https://*.internal-ui.example.com"
        ));
        cors.setAllowedMethods(List.of("GET", "POST", "PUT"));
        cors.setAllowedHeaders(List.of(
            "Authorization", "Content-Type", "X-CSRF-TOKEN"
        ));
        cors.setExposedHeaders(List.of("X-Request-Id"));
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

The meaning of the pattern and returned headers is the same as in Servlet. The difference lies in the pipeline and `org.springframework.web.cors.reactive` components. If using a standalone `CorsWebFilter`, control its ordering relative to Spring Security and avoid multiple filters injecting `Access-Control-Allow-Origin`.

Both Servlet and Reactive must handle **OPTIONS preflights** appropriately before authentication mechanisms fail them for lacking cookies/tokens. At the same time, actual requests must still go through authentication, authorization, and CSRF protection appropriate for the application type. A CORS pattern does not grant endpoint authorization.

## 11. Testing both positive and negative cases

A pattern configuration is only verified when both **matching origins** and **untrusted origins** have been tested. Testing only that the official frontend works is insufficient.

### 11.1. Practical matrix

Suppose only `https://*.internal-ui.example.com`, `allowCredentials(true)`, and `GET`/`POST`/`PUT` are configured.

| Frontend origin | Expected result | Reason |
| --- | --- | --- |
| `https://app.internal-ui.example.com` | Allow | Matches hostname pattern |
| `https://reports.internal-ui.example.com` | Allow | Matches hostname pattern |
| `https://internal-ui.example.com` | Does not match if only `*.internal-ui.example.com` is configured | Missing subdomain prefix before dot |
| `http://app.internal-ui.example.com` | Reject | Wrong scheme |
| `https://app.internal-ui.example.com:8443` | Reject if this port is not declared | Wrong port |
| `https://app.internal-ui.example.com.evil.test` | Reject | Hostname out of scope |
| `https://evil.test` | Reject | Origin not in policy |
| `https://user-upload.example.com` | Reject | Keeps user-controlled zone separate from trusted namespace |
| `null` | Reject | Opaque origin is not permitted |

Even when `https://reports.internal-ui.example.com` matches, verify that the application at this host is sufficiently trustworthy. If it allows uploading HTML with scripts, that is a **trust-model** issue, not a bug in the matching algorithm.

### 11.2. Testing actual requests with curl

~~~bash
# Origin matching pattern:
curl -i "https://api.example.com/api/me" \
  -H "Origin: https://app.internal-ui.example.com"

# Origin with different scheme:
curl -i "https://api.example.com/api/me" \
  -H "Origin: http://app.internal-ui.example.com"

# Look-alike spoofed host:
curl -i "https://api.example.com/api/me" \
  -H "Origin: https://app.internal-ui.example.com.evil.test"
~~~

When the origin matches, the CORS response may return:

~~~http
Access-Control-Allow-Origin: https://app.internal-ui.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

When the origin is disallowed, do not guess policy solely from HTTP 200/403: inspect whether the response includes a matching `Access-Control-Allow-Origin`. Spring CORS commonly returns `403 Invalid CORS request` for invalid CORS requests, though gateways/filters may alter the symptom.

`curl` does not enforce SOP/CORS like a browser. If the API authenticates requests, `curl` without a valid session may receive 401/403; that is an authentication check and does not replace verifying origin matching on preflights.

### 11.3. Testing preflight with expected credentials mode

Suppose the frontend sends a JSON `PUT` with `X-CSRF-TOKEN`, so the browser sends a preflight:

~~~bash
curl -i -X OPTIONS "https://api.example.com/api/profile" \
  -H "Origin: https://app.internal-ui.example.com" \
  -H "Access-Control-Request-Method: PUT" \
  -H "Access-Control-Request-Headers: content-type,x-csrf-token"
~~~

A valid response may include:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.internal-ui.example.com
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET,POST,PUT
Access-Control-Allow-Headers: Content-Type,X-CSRF-TOKEN
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
~~~

Retry with `Origin: https://evil.test` and verify the preflight is rejected. In a browser, a rejected preflight means the actual `PUT` is not sent. Conversely, for requests not needing a preflight, the server may already receive the actual request before the browser blocks JavaScript from reading the response.

### 11.4. Servlet testing example via MockMvc

With Spring Boot and Spring Security configured per section 9:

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
class CorsPatternIntegrationTest {

    @Autowired
    MockMvc mvc;

    @Test
    void permitsControlledSubdomain() throws Exception {
        mvc.perform(options("/api/profile")
                .header("Origin", "https://app.internal-ui.example.com")
                .header("Access-Control-Request-Method", "PUT")
                .header("Access-Control-Request-Headers",
                    "content-type,x-csrf-token"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Access-Control-Allow-Origin",
                "https://app.internal-ui.example.com"))
            .andExpect(header().string(
                "Access-Control-Allow-Credentials", "true"));
    }

    @Test
    void rejectsUntrustedOrigin() throws Exception {
        mvc.perform(options("/api/profile")
                .header("Origin", "https://evil.test")
                .header("Access-Control-Request-Method", "PUT"))
            .andExpect(status().isForbidden());
    }

    @Test
    void rejectsHostnameWithUntrustedSuffix() throws Exception {
        mvc.perform(options("/api/profile")
                .header("Origin",
                    "https://app.internal-ui.example.com.evil.test")
                .header("Access-Control-Request-Method", "PUT"))
            .andExpect(status().isForbidden());
    }
}
~~~

This is a test template illustrating the desired behavior of the example configuration, **not executed test results**. When using different Spring versions or custom gateways, adjust exact HTTP status expectations, but always assert that CORS read access is denied for out-of-policy origins.

With WebFlux, use `WebTestClient` with `Origin`, `Access-Control-Request-Method`, and `Access-Control-Request-Headers`, verifying CORS responses on the actual `SecurityWebFilterChain`.

## 12. Diagnosing deployment conflicts

| Symptom | What to investigate | How to verify |
| --- | --- | --- |
| Frontend on a new subdomain fails | Pattern missing namespace, scheme, or port | Inspect actual `Origin` and Spring configuration |
| Root subdomain is rejected | Pattern `*.example.com` does not necessarily include the apex hostname | Add the exact root origin if needed and trusted |
| Local dev uses `http` while pattern only allows `https` | Scheme mismatch | Separate dev config; avoid loosening production |
| A user-upload subdomain can read session data | Pattern is broader than the trust boundary | Narrow/remove that origin and audit data access |
| `allowCredentials(true)` + `allowedOrigins("*")` throws error | Invalid wildcard combination | Use explicit `allowedOrigins`; do not bypass with pattern `*` |
| Browser complains about wildcard with credentials | Server/proxy returns `Access-Control-Allow-Origin: *` | Ensure specific origin and `Allow-Credentials: true` |
| OPTIONS gets 401/403 | Security filter or gateway blocks preflight before CORS | Check CORS placement in Servlet/Reactive and proxy |
| Preflight allowed yet frontend still errors | Actual response or error response lacks CORS permissions | Check `Allow-Origin` and `Allow-Credentials` on actual response |
| Some origins fail intermittently behind CDN | Cache lacks `Vary: Origin`, mixing responses across origins | Check cache key and Vary headers |
| Duplicate CORS headers, browser rejects | MVC/Security/gateway all write `Allow-Origin` | Establish one consistent policy and single responsible layer |
| CORS valid yet browser does not send cookies | `SameSite`, `Secure`, Fetch credentials mode, cookie policy | Inspect DevTools Cookies and actual request |
| API returns 403 despite valid origin | Authentication, authorization, CSRF, or endpoint policy | Inspect logs/security chain for the actual request |

In systems with a reverse proxy and TLS termination, configure origins according to **the URL seen by the browser**, rather than the service's internal hostname. The backend receiving internal HTTP does not authorize `http://frontend` and does not change the real page's origin.

## 13. Pre-production pattern review checklist

- [ ] Every origin matching the pattern is genuinely operated by trusted teams or subject to equivalent controls.
- [ ] Subdomains allowing user/tenant JavaScript uploads, previews, staging, and third-party hosting have been audited.
- [ ] DNS inventory and safeguards against subdomain takeover after service retirement are in place.
- [ ] Scheme and ports are restricted to actual needs; wildcard ports are not used merely for dev convenience.
- [ ] Patterns do not unintentionally cover root hostnames, deep subdomains, or untrusted zones.
- [ ] `allowedOriginPatterns("*")` is not used with credentials for APIs carrying private data.
- [ ] Responses return one specific matched origin, never the raw pattern; `Vary: Origin` is handled where needed.
- [ ] A test matrix covers valid, invalid, look-alike origins, and `Origin: null`.
- [ ] Both preflights and actual responses carry appropriate CORS permissions; proxies do not inject duplicate headers.
- [ ] Session cookies, CSRF, authentication, and authorization are tested independently of CORS.
- [ ] The trusted origin set is re-audited whenever frontends/domains are added, migrated, or retired.

## 14. Applied questions

**Scenario 1.** API configures `allowedOriginPatterns("https://*.ui.example.com")`. A request from `https://team.ui.example.com` is accepted. What should the response return for `Access-Control-Allow-Origin`?

**Answer:** Return the **specific origin** `https://team.ui.example.com`. Never return raw `https://*.ui.example.com`, because browsers do not support hostname wildcards in that response header.

**Scenario 2.** Can `allowCredentials(true)` be enabled together with `allowedOriginPatterns("*")` if Spring allows it to run?

**Answer:** The combination may be technically valid, yet it allows every origin to be echoed specifically and read responses in credentials mode if other conditions pass. For APIs with login sessions or personal data, this trust scope is far too broad.

**Scenario 3.** The company owns `example.com`, yet customers author HTML/JavaScript at `https://customer.ui.example.com`. Should `https://*.ui.example.com` be used by default for the session API?

**Answer:** No. Any customer-controlled origin matching the pattern could receive CORS read permissions. Isolate untrusted namespaces and grant permissions only to frontends actually controlled by the organization.

**Scenario 4.** A site at `https://attacker.ui.example.com` and API `https://api.example.com` are cross-origin yet usually same-site. Is a `SameSite=Lax` cookie guaranteed to block that site's requests?

**Answer:** No. Both share the same site under cookie policy in an HTTPS context, so a `Lax` cookie can be sent if other conditions pass. CORS must maintain the boundary between trusted and untrusted origins.

**Scenario 5.** The API permits `https://*.internal-ui.example.com`, yet a new preview build runs at `http://preview.internal-ui.example.com:5173`. Should a full `*` pattern be added for speed?

**Answer:** No. That is a different origin in scheme and port. If truly needed, add the specific origin to **dev/staging** configuration, or separate environments, rather than opening all origins in production.

**Scenario 6.** A `PUT` preflight with `Origin: https://evil.test` is rejected. Can we conclude the API will never receive any requests from that origin?

**Answer:** No. A rejected preflight stops the browser from sending **this flow's actual PUT**. Requests not needing a preflight or non-browser clients can still reach the API. Authentication, authorization, and CSRF continue protecting the server.

**Scenario 7.** A tenant has a custom domain and registers a new `Origin`. Is simply accepting the request's `Origin` and echoing it back enough?

**Answer:** No. You need a registry of origins with verified domain control, grant/revocation mechanisms, and tenant validation. Reflecting `Origin` arbitrarily allows any website to receive CORS read permissions.

---

**Remember:** `allowedOriginPatterns` is a tool to **expand the accepted origin set** by pattern; it does not check who controls JavaScript at those origins. When combined with `allowCredentials(true)`, every matching origin can be granted permission to read responses using the user's session. Prefer explicit allowlists for sensitive APIs, govern subdomain namespaces, test rejected origins, and maintain authentication, authorization, CSRF, and session protections across Servlet and Reactive.
