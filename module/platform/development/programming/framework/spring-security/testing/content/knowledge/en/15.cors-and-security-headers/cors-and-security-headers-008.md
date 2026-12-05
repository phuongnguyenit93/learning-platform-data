# Verifying Security Headers Against the Configured Policy

> **Chapter:** CORS and Security Headers  
> **Module:** SPRING_SECURITY_TESTING — verifying authentication, authorization, and real HTTP protection using `spring-security-test` on Servlet and Reactive applications.

## 1. Why Must We Test Security Response Headers?

A Spring Security application can authenticate and authorize properly yet still return responses missing essential protective headers. If an HTML response lacks an appropriate Content Security Policy (CSP), the attack surface from untrusted scripts increases. If an admin page can be embedded in a frame by another website, users may face clickjacking. If sensitive responses are cached improperly, personal data can remain in shared caches.

Spring Security provides mechanisms to write security headers to responses. Some basic headers are enabled by default; specific policies such as CSP, Referrer-Policy, or Permissions-Policy usually require application-level configuration. Configuring the writers is not enough: you must verify actual responses through the filter chain, on both success and error responses.

In the **SPRING_SECURITY_TESTING** module, this lesson guides you through verifying security headers using **MockMvc** for Servlet and **WebTestClient** for Reactive, while distinguishing server-side verification from browser policy enforcement.

After this lesson, you will be able to:

- Identify common security response headers and their purposes.
- Distinguish headers enabled by default in Spring Security from headers requiring configuration.
- Write assertions for header values and CSP directives.
- Verify HSTS under proper HTTPS conditions and headers on 401/403 responses.
- Detect missing, overwritten, or inconsistent headers across SecurityFilterChains.

## 2. Common Security Headers

| Header | Purpose | What to verify |
| --- | --- | --- |
| `X-Content-Type-Options` | Prevents browser MIME sniffing in inappropriate cases | `nosniff` |
| `X-Frame-Options` | Restricts embedding the page in a frame/iframe | `DENY` or `SAMEORIGIN` per policy |
| `Content-Security-Policy` | Restricts sources for scripts, styles, images, frames, and resources | `default-src`, `script-src`, `object-src`, `frame-ancestors` |
| `Strict-Transport-Security` | Instructs the browser to use HTTPS for subsequent visits | `max-age`, `includeSubDomains`, `preload` if used |
| `Referrer-Policy` | Controls URL information sent via Referer | e.g., `strict-origin-when-cross-origin` |
| `Permissions-Policy` | Restricts browser features like camera, microphone, geolocation | List of enabled/disabled features |
| `Cache-Control` | Controls response caching, especially for private data | `no-store` or appropriate cache policy |
| `Cross-Origin-Opener-Policy` | Isolates the browsing context in certain cross-origin situations | e.g., `same-origin` if compatible |
| `Cross-Origin-Resource-Policy` | Controls loading of resources from other sites/origins | `same-origin`, `same-site`, or `cross-origin` |

Not every header suits every application. `Cross-Origin-Opener-Policy: same-origin` can break OAuth popups or payment windows; `Cross-Origin-Resource-Policy: same-origin` can block embedding images from another site. Enable them only after understanding integration flows and testing in a browser.

## 3. Default Headers vs. Configured Headers

Spring Security adds several default security headers when using the default headers configuration. Common defaults include:

- `Cache-Control` with a policy that avoids caching sensitive content.
- `X-Content-Type-Options: nosniff`.
- `X-Frame-Options` per Spring Security's default mode.
- `Strict-Transport-Security` when the request is considered HTTPS/secure.
- `X-XSS-Protection` in versions that include its writer; this is a legacy mechanism and does not replace CSP.

Headers such as **Content-Security-Policy**, **Referrer-Policy**, or **Permissions-Policy** must be configured per application policy. Do not assume that merely enabling Spring Security gives you a proper CSP.

Spring Security allows configuration through the `HttpSecurity.headers(...)` DSL in Servlet and `ServerHttpSecurity.headers(...)` in Reactive. You can keep the defaults and add required policies, or disable a specific writer when there is a clear reason. Avoid disabling all headers just to work around a single header.

### 3.1. Sample policy

Suppose an application has an admin portal and an API:

- Disallow other sites from embedding the application: `X-Frame-Options: DENY` and CSP `frame-ancestors 'none'`.
- Block MIME sniffing: `X-Content-Type-Options: nosniff`.
- Load resources only from the application's origin as a baseline CSP.
- Allow form submissions only to the same origin.
- Disallow embedded plugins/objects: `object-src 'none'`.
- Use `Referrer-Policy: strict-origin-when-cross-origin`.
- Use HSTS over HTTPS with `max-age=31536000`; only enable `includeSubDomains` when every relevant subdomain is ready for HTTPS.
- Disable camera, microphone, and geolocation if the application does not need them.

Sample CSP:

~~~http
Content-Security-Policy: default-src 'self'; base-uri 'self'; object-src 'none'; frame-ancestors 'none'; form-action 'self'
~~~

This is an illustrative starter policy, not a complete policy for every SPA. Applications may need specific script/style, API, font, or image sources, or nonces/hashes. Design CSP around actual resources and inspect the browser Console before enforcing in production.

## 4. Configuring Security Headers in Servlet

Example using Spring Security's DSL to retain default headers and add CSP, Referrer-Policy, frame policy, HSTS, and Permissions-Policy:

~~~java
import static org.springframework.security.config.Customizer.withDefaults;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.header.writers.StaticHeadersWriter;
import org.springframework.security.web.header.writers.ReferrerPolicyHeaderWriter.ReferrerPolicy;

@Configuration
class ServletSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .headers(headers -> headers
                .contentTypeOptions(withDefaults())
                .frameOptions(frame -> frame.deny())
                .contentSecurityPolicy(csp -> csp.policyDirectives(
                    "default-src 'self'; " +
                    "base-uri 'self'; " +
                    "object-src 'none'; " +
                    "frame-ancestors 'none'; " +
                    "form-action 'self'"))
                .referrerPolicy(referrer -> referrer
                    .policy(ReferrerPolicy.STRICT_ORIGIN_WHEN_CROSS_ORIGIN))
                .httpStrictTransportSecurity(hsts -> hsts
                    .maxAgeInSeconds(31536000)
                    .includeSubDomains(false))
                .addHeaderWriter(new StaticHeadersWriter(
                    "Permissions-Policy",
                    "camera=(), microphone=(), geolocation=()"))
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/admin/**").authenticated()
                .anyRequest().permitAll())
            .build();
    }
}
~~~

Key points to note:

1. `contentTypeOptions` writes `X-Content-Type-Options: nosniff`.
2. `frameOptions(frame -> frame.deny())` tells browsers not to embed the page in a frame.
3. `contentSecurityPolicy` configures CSP enforcement; the browser is what enforces the directives.
4. `referrerPolicy` restricts referrer information.
5. HSTS is written only on secure/HTTPS requests per the writer's mechanism; plain HTTP tests will not see this header.
6. `StaticHeadersWriter` adds Permissions-Policy with a static value. If the policy varies by endpoint, design an appropriate writer/filter.

HSTS `includeSubDomains` is set to false in the example. Only set it to true when every subdomain within the domain's scope reliably supports HTTPS. `preload` is also a separate deployment decision—never enable it just to make a test pass.

## 5. Testing Servlet with MockMvc

### 5.1. Checking headers on success responses

Use `@SpringBootTest` and `@AutoConfigureMockMvc` so requests traverse the application's real filter chain:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class SecurityHeadersTests {

    @Autowired
    MockMvc mvc;

    @Test
    void publicResponseCoSecurityHeaders() throws Exception {
        mvc.perform(get("/public"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "X-Content-Type-Options", "nosniff"))
            .andExpect(header().string(
                "X-Frame-Options", "DENY"))
            .andExpect(header().string(
                "Content-Security-Policy",
                containsString("object-src 'none'")))
            .andExpect(header().string(
                "Referrer-Policy",
                "strict-origin-when-cross-origin"))
            .andExpect(header().string(
                "Permissions-Policy",
                containsString("camera=()")));
    }
}
~~~

The test assumes a `/public` endpoint exists and returns success. When applying this to a real project, replace it with an existing public endpoint. Assertions must reflect the application's agreed policy rather than copying sample values verbatim if the application needs a different CSP.

### 5.2. HSTS must be tested with an HTTPS request

HSTS only applies when the server receives a secure request. With MockMvc, you can mark a request as secure:

~~~java
@Test
void hstsDuocGhiChoSecureRequest() throws Exception {
    mvc.perform(get("/public").secure(true))
        .andExpect(status().isOk())
        .andExpect(header().string(
            "Strict-Transport-Security",
            containsString("max-age=31536000")));
}
~~~

A plain HTTP test should not demand HSTS. In production with TLS termination at a reverse proxy, verify the application recognizes the original request as HTTPS through trustworthy forwarded-headers configuration, and also verify the final response through the proxy.

### 5.3. Headers must appear on appropriate error responses

Security headers matter on 401/403 responses as well. Example for an endpoint requiring login:

~~~java
@Test
void unauthorizedResponseVanCoSecurityHeaders() throws Exception {
    mvc.perform(get("/admin/reports"))
        .andExpect(status().isUnauthorized())
        .andExpect(header().string(
            "X-Content-Type-Options", "nosniff"))
        .andExpect(header().string(
            "X-Frame-Options", "DENY"));
}
~~~

The `401` expectation assumes the application uses an entry point returning 401 (such as HTTP Basic). With form login, you may receive a 302 redirect. Keep the security header assertions on the actual response and choose the status matching your authentication mechanism.

### 5.4. Checking CSP per directive

~~~java
@Test
void cspCoCacDirectiveBatBuoc() throws Exception {
    mvc.perform(get("/public"))
        .andExpect(status().isOk())
        .andExpect(header().string(
            "Content-Security-Policy",
            containsString("default-src 'self'")))
        .andExpect(header().string(
            "Content-Security-Policy",
            containsString("object-src 'none'")))
        .andExpect(header().string(
            "Content-Security-Policy",
            containsString("frame-ancestors 'none'")));
}
~~~

You can check directives with separate assertions so a test failure clearly states which policy directive is missing. If CSP is generated dynamically with a nonce, do not compare the entire header string to a fixed literal; assert the static directives and the nonce format separately.

## 6. Reactive Configuration and Testing

With WebFlux, Spring Security configures security headers via `ServerHttpSecurity.headers(...)`. Example for the core headers:

~~~java
import java.time.Duration;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.header.XFrameOptionsServerHttpHeadersWriter;

@Configuration
@EnableWebFluxSecurity
class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .headers(headers -> headers
                .contentTypeOptions(Customizer.withDefaults())
                .frameOptions(frame -> frame
                    .mode(XFrameOptionsServerHttpHeadersWriter.Mode.DENY))
                .contentSecurityPolicy(csp -> csp.policyDirectives(
                    "default-src 'self'; object-src 'none'; " +
                    "frame-ancestors 'none'; base-uri 'self'"))
                .hsts(hsts -> hsts
                    .maxAge(Duration.ofDays(365))
                    .includeSubdomains(false))
            )
            .authorizeExchange(auth -> auth
                .pathMatchers("/admin/**").authenticated()
                .anyExchange().permitAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
~~~

The header configuration API can differ slightly across Spring Security versions. Use your project's Spring Security version as the reference when applying this. If a version lacks a specific writer or method, add the header via the corresponding `ServerHttpHeadersWriter` mechanism and still test the final response.

Testing with WebTestClient:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest
@AutoConfigureWebTestClient
class ReactiveSecurityHeadersTests {

    @Autowired
    WebTestClient client;

    @Test
    void responseCoSecurityHeaders() {
        client.get().uri("/public")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueEquals(
                "X-Content-Type-Options", "nosniff")
            .expectHeader().valueEquals(
                "X-Frame-Options", "DENY")
            .expectHeader().valueMatches(
                "Content-Security-Policy",
                ".*object-src 'none'.*");
    }

    @Test
    void response401VanCoHeaderBaoVe() {
        client.get().uri("/admin/reports")
            .exchange()
            .expectStatus().isUnauthorized()
            .expectHeader().valueEquals(
                "X-Content-Type-Options", "nosniff")
            .expectHeader().valueEquals(
                "X-Frame-Options", "DENY");
    }
}
~~~

HSTS tests must run against a request/server considered HTTPS. If WebTestClient bound directly to an application context does not construct a secure request, do not blindly force the HSTS assertion above. Use an HTTPS test server or configure a secure request appropriately for your framework version; then verify the response over a TLS endpoint.

## 7. Checking Headers by Response Type and Endpoint

Do not test only a single endpoint. Headers can differ by route, filter chain, or responses produced by other components.

| Response group | Headers to check | Notes |
| --- | --- | --- |
| Public pages | nosniff, frame, CSP, Referrer-Policy | Application baseline |
| JSON APIs | nosniff, appropriate cache policy | CSP is generally more meaningful for HTML |
| Admin pages | Strict CSP, frame deny, no-store if sensitive data | Verify 401/403 as well |
| HTTPS responses | HSTS | Do not demand on non-secure HTTP |
| Static resources | nosniff, cache policy, appropriate CSP | Versioned assets may have separate caching |
| File downloads | nosniff, Content-Disposition, cache policy | Do not rely solely on CSP |
| Error responses | Baseline security headers | Exception handlers/custom responses may take a different path |

Security headers are typically written by filters, so they can appear even when a controller is not invoked. However, responses generated by a reverse proxy, CDN, servlet container, or error handler outside Spring may not pass through the same filter chain. Test all important response paths.

## 8. Things to Be Careful About When Testing

### 8.1. CSP is a semantic policy, not an arbitrary string

A test checking that the CSP header contains `default-src 'self'` only proves that directive is present in the response. It does not prove the overall policy lacks conflicting directives or dangerous sources. Review:

- `script-src`: JavaScript sources; consider nonces/hashes instead of `unsafe-inline`.
- `style-src`: CSS sources; some frameworks involve inline styles.
- `img-src`: image sources, which may need `data:` or a CDN.
- `connect-src`: APIs, WebSockets, or telemetry.
- `object-src 'none'`: disables plugins/objects.
- `frame-ancestors`: controls who can embed the page.
- `base-uri` and `form-action`: restrict base URLs and form targets.

CSP can first be rolled out in `Content-Security-Policy-Report-Only` mode to collect violations before enabling enforcement. Tests must distinguish the report-only header from the enforcement header; one does not substitute for the other.

### 8.2. HSTS only takes effect when the browser receives it over HTTPS

HSTS is stored by browsers only when received over a secure connection. MockMvc tests using `.secure(true)` check the Servlet-layer request condition without performing a TLS handshake. Testing through an HTTPS server or gateway verifies the real TLS path. Never emit HSTS on HTTP responses just to satisfy an assertion.

### 8.3. X-Frame-Options and frame-ancestors

`X-Frame-Options` commonly uses `DENY` or `SAMEORIGIN`. CSP `frame-ancestors` allows finer-grained policies. If setting both, keep them consistent; modern browsers generally prioritize CSP `frame-ancestors` when supported. Do not test this header solely on a JSON API endpoint if the goal is preventing clickjacking on sensitive HTML pages.

### 8.4. Security headers may differ by content type

An HTML page's CSP does not necessarily apply identically to a JSON API or a file download. You can use per-endpoint policies, provided you verify no gap is left on sensitive paths. With multiple SecurityFilterChains, ensure each chain has appropriate header writers; only the first chain matching the request executes.

### 8.5. Do not rely on legacy X-XSS-Protection

`X-XSS-Protection` is a legacy mechanism, does not replace CSP, and should not be treated as a modern XSS defense. Policies should focus on output encoding, sanitization, template safety, and a properly designed CSP.

## 9. Suggested Test Matrix

| ID | Request | Assertion |
| --- | --- | --- |
| HDR-01 | GET public page | nosniff, frame, CSP, Referrer-Policy |
| HDR-02 | Authenticated GET admin page | Required CSP and frame policy |
| HDR-03 | Unauthenticated GET admin page | Appropriate 401/redirect and security headers still present |
| HDR-04 | HTTPS request | HSTS has expected max-age and includeSubDomains |
| HDR-05 | JSON API | nosniff and required cache policy |
| HDR-06 | File download | nosniff, Content-Disposition, and cache policy |
| HDR-07 | CSP | All mandatory directives present, no forbidden directives appear |
| HDR-08 | Permissions-Policy | Unused browser features are restricted |
| HDR-09 | 403 response | Baseline headers not lost when authorization denies |
| HDR-10 | Multiple SecurityFilterChains | Header policy of the selected chain matches the path |

Include at least one test verifying **exact values** for simple headers, one checking **mandatory directives** for CSP, one HSTS test over HTTPS, and one error-response test.

## 10. Diagnosing Test Failures

| Symptom | Possible cause | How to investigate |
| --- | --- | --- |
| All security headers missing | Filter chain did not run, headers disabled, or proxy generated response | Confirm MockMvc/WebTestClient includes security filters |
| Missing HSTS | Request not seen as secure; TLS terminated at proxy with wrong forwarded headers | Test HTTPS and inspect proxy config |
| Missing CSP | CSP writer not configured or route hit a different chain | Check chain matchers and headers DSL |
| Two CSP headers | Multiple filters/proxies emitting policies | Check header writers in app and gateway |
| CSP blocks legitimate script | Policy missing source, nonce/hash, or directive | Check browser Console/Report-Only |
| Iframe blocked despite needed embed | X-Frame-Options DENY or frame-ancestors omits parent | Review integration requirements and parent allowlist |
| Permissions-Policy missing | Writer not added or gateway stripped header | Inspect end-of-route response |
| Wrong Cache-Control | Default header or another filter overwrote it | Check cache writer and endpoint policy |
| Headers present on 200 but missing on 401/403 | Error response takes a different handling path | Test error paths and exception handling |

MockMvc/WebTestClient verify the headers returned by the application. Browser E2E tests are needed when confirming that CSP, HSTS, frame policies, or Permissions-Policy are enforced by browsers as expected. For HSTS, a real HTTPS environment is required; for CSP, observe the Console or report endpoint to detect runtime violations.

## 11. Practice Exercise and Completion Criteria

An application has `/admin/reports` and API `/api/reports`. The team requires:

- `X-Content-Type-Options: nosniff`.
- `X-Frame-Options: DENY` for the admin page.
- CSP with `default-src 'self'`, `object-src 'none'`, and `frame-ancestors 'none'`.
- `Referrer-Policy: strict-origin-when-cross-origin`.
- HSTS `max-age=31536000` over HTTPS.
- Permissions-Policy disabling camera, microphone, and geolocation.
- Sensitive admin responses not cached per the agreed policy.

Perform the following:

1. Configure header writers in Spring Security Servlet or Reactive matching your project version.
2. Write MockMvc/WebTestClient tests for 200 responses and 401/403 responses.
3. Assert each header with specific values or directives; do not check existence alone.
4. Mark requests secure when testing HSTS; add real HTTPS testing if the system uses TLS termination.
5. Verify the policy across all SecurityFilterChains applying to the relevant pages/APIs.
6. If CSP uses nonces/hashes or multiple resource origins, test the static parts and verify runtime behavior in a browser.
7. If a gateway/CDN adds or strips headers, inspect the end-of-route response.

**Completion criteria:** the test suite proves responses actually contain the security headers matching the configured policy, including error responses and HTTPS requests; CSP is checked by directive, HSTS is tested under proper secure conditions, and other headers are not inadvertently overwritten by filters or proxies.

**Key takeaway:** enabling header writers is only the configuration step. Only by testing through the real filter chain and verifying exact values across multiple response types do you have evidence the application emits the protective policy your team requires.
