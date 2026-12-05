# Testing Exemption Matchers Alongside Endpoints That Must Remain Protected

> **Chapter:** Servlet Testing  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defense layers in Spring Security from CSRF, CORS, security headers, CSP, and HSTS to HTTP firewall and session protection; configuring Servlet/Reactive stacks, testing web attack scenarios, and diagnosing deployment conflicts.  
> **Focus:** In `Spring Security Servlet`, a CSRF exemption matcher must **match only its intended scope** without stripping protection from other endpoints. `csrf(csrf -> csrf.ignoringRequestMatchers(...))` only waives CSRF checks for matching requests; it **does not** waive signature verification, HTTP authorization, security headers, firewalls, rate limiting, or data protection. This lesson uses `MockMvc` and controlled comparisons to prove both the *valid exemption* and that *everything else remains protected*.

## 1. Learning Outcomes

After this lesson, learners can:

1. Explain why a CSRF exemption matcher is a **change in protection scope**, not just a "403 fix".
2. Distinguish `csrf().ignoringRequestMatchers(...)`, `csrf().requireCsrfProtectionMatcher(...)`, `http.securityMatcher(...)`, `authorizeHttpRequests().requestMatchers(...)`, and `web.ignoring()`.
3. Design exemptions scoped to **exact HTTP method and exact URL**, such as `POST /webhooks/partner`, rather than accidentally exempting `/webhooks/**`.
4. Verify that a request matching the exemption **needs no CSRF token** yet still must satisfy an appropriate trust mechanism, such as HMAC signatures, timestamps, and anti-replay protection.
5. Verify that private, public `permitAll()`, admin, and login/logout endpoints still require CSRF on unsafe requests in the browser chain.
6. Write negative tests for near-prefix, suffix, trailing slash, other methods, URL rewrites, and overly broad matchers.
7. Distinguish a CSRF 403 from a webhook-signature 401, an authorization 403, and other MVC errors.
8. Ensure `MockMvc` runs the real `springSecurityFilterChain`; use missing/invalid/valid tokens and business side effects as evidence.
9. Understand that `CsrfFilter.DEFAULT_CSRF_MATCHER` skips GET/HEAD/OPTIONS/TRACE by default, and why TRACE can still be rejected by the firewall.
10. Know how to test multiple `SecurityFilterChain`s with `@Order`/first-match and never assume authorization matchers select a security chain.
11. Diagnose URLs behind reverse proxies/context paths/servlet mappings and differences between raw URI matchers and `servletPath`.
12. Evaluate Bearer-header-only APIs, machine-to-machine webhooks, and browser session cookies under their distinct threat models.
13. Add tests for CORS preflights, security headers, `StrictHttpFirewall`, sessions, and cookies to confirm the CSRF exemption did not drop other layers.
14. Understand MockMvc's limits regarding signatures/cookies/TLS/gateways and prepare browser/HTTP integration tests.
15. Build a regression matrix so any change to matchers, filter order, or security chains fails counter-proof tests if protection is inadvertently weakened.

## 2. The Problem: Do Not Turn a Webhook into a Backdoor

A browser app uses `JSESSIONID` for staff and exposes these endpoints:

| Path | Who Uses It? | Trust Mechanism | Desired CSRF |
|---|---|---|---|
| `POST /webhooks/partner` | Partner server, no browser cookies | HMAC signature, timestamp, anti-replay event ID | **CSRF-exempt for exact endpoint + method** |
| `POST /account/profile` | Session-logged-in user | Session + role/owner | **Token required** |
| `POST /public/feedback` | Anonymous browser form | CSRF token on public form + validation/rate limit | **Token required**, despite `permitAll()` |
| `POST /admin/settings` | Administrators | Session + `ROLE_ADMIN` + CSRF | **Token required** |
| `POST /login` | Browser form login | Password/provider + CSRF | **Token required** |
| `POST /logout` | Browser session | Session + CSRF | **Token required** |
| `GET /public/docs` | Anonymous browser | Public authorization, security headers | No *submitted* CSRF needed |
| `POST /webhooks/partner/debug` | Similar-looking path outside the exemption | Separate policy; if in browser chain, CSRF applies | **Must NOT be prefix-exempted** |

Why can the webhook be exempt from CSRF? Because a machine-to-machine HTTP client does not rely on browser-auto-sent credentials and carries its own authentication stronger than a browser CSRF token. **This exemption does not mean the webhook can execute without signature verification.**

An unsafe configuration:

```java
// TOO BROAD if only POST /webhooks/partner needs exemption:
http.csrf(csrf -> csrf
    .ignoringRequestMatchers("/webhooks/**"));
```

This can exempt every HTTP method and endpoint under the prefix, including an admin/debug endpoint added later. Testing only the webhook returning 202 **will not catch** that scope creep; you must test neighboring paths and other browser endpoints.

### 2.1. Threat Model Is a Prerequisite Before Creating an Exemption

CSRF protection is critical whenever browsers auto-attach credentials (session cookies, certain Basic auth). For a webhook accepting only external signatures/secrets, callers have no browser session; browser CSRF tokens do not fit. Yet if that same URL also accepts cookie authentication, mixed trust models reintroduce CSRF risk: **never exempt based solely on path names**.

### 2.2. Goal of This Lesson: Two Testable Claims

1. **Positive claim:** exact `POST /webhooks/partner` is not rejected by the CSRF filter when lacking a CSRF token, yet only a valid signature is accepted.
2. **Counter-proof claim:** outside the exemption matcher, unsafe browser requests are still rejected by CSRF when tokens are missing/invalid, and authentication/authorization rules still hold when tokens are valid.

Both test groups must coexist. Testing only the first group can let `csrf().disable()` across the entire chain slip through.

## 3. Five Matchers/DSLs Commonly Confused

| API | Decision Scope | What Happens When a Request Matches |
|---|---|---|
| `http.securityMatcher("/api/**")` | **Security chain selection** | This chain can be selected; `FilterChainProxy` picks the **first matching chain** |
| `http.authorizeHttpRequests(auth -> auth.requestMatchers(...).permitAll())` | **Authorization inside the selected chain** | Permits through HTTP authorization rules; other security filters still run |
| `http.csrf(csrf -> csrf.ignoringRequestMatchers(...))` | **CSRF exemption inside the chain** | Matching request skips CSRF token check; auth/authz/headers still follow the chain |
| `http.csrf(csrf -> csrf.requireCsrfProtectionMatcher(...))` | **Rule for which requests need CSRF** | Replaces default matcher; a wrong method/path can leak or over-block |
| `web.ignoring().requestMatchers(...)` | **Skips the Spring Security chain for URLs** | Chain security filters/header writers do not run; broader impact than CSRF |

Note that `web.ignoring()` also interacts with chain selection and the firewall differently from `permitAll()`. Never use it as the standard way to exempt a webhook from CSRF.

### 3.1. `securityMatcher` Is Not `authorizeHttpRequests`'s `requestMatchers`

`securityMatcher` decides **whether the entire chain applies**. `requestMatchers` inside `authorizeHttpRequests` only selects **an authorization rule inside the chosen chain**. If a higher-priority API chain catches `/webhooks/partner` with CSRF disabled there, CSRF exemptions declared on a later browser chain **have no effect** on webhook requests.

### 3.2. `permitAll()` Is Not "Skip Filters"

`permitAll()` keeps the HTTP security chain and headers; a public POST can still return 403 from `CsrfFilter` before authorization. Conversely, `csrf().ignoringRequestMatchers(...)` neither returns 200 nor creates an authenticated principal; it only skips CSRF checks for exempted requests.

### 3.3. Exempting CSRF Does Not Exempt Wrong HTTP Methods

If the matcher matches only `POST /webhooks/partner`, a `PUT` to that URL remains under CSRF protection per the default unsafe-method matcher, even if the controller would return 405 upon reaching MVC. Test **exact method boundaries** and avoid overly broad URL patterns in exemptions.

## 4. Servlet Processing Flow with a CSRF Exemption

```mermaid
flowchart TD
    REQ["Request to Servlet app"] --> FIREWALL["HttpFirewall / FilterChainProxy"]
    FIREWALL --> CHAIN{"Which SecurityFilterChain matches first?"}
    CHAIN -- "No matching chain" --> OUT["No Spring chain security filters"]
    CHAIN -- "Matching chain" --> CSRF{"Does CSRF request matcher require a token?"}
    CSRF -- "Safe method or exact exemption" --> AUTH["Authentication / Authorization"]
    CSRF -- "Non-exempt unsafe" --> TOKEN{"Valid submitted token?"}
    TOKEN -- "No" --> REJECT["403 CSRF denial"]
    TOKEN -- "Yes" --> AUTH
    AUTH -- "Insufficient rights" --> LOGIN["302 / 401 / 403 per entry point"]
    AUTH -- "Passes HTTP authz" --> CONTROLLER["Controller, signature/owner validation"]
    CONTROLLER -- "Invalid webhook sig/timestamp" --> DENIED["401 / 409 / 400 per webhook contract"]
    CONTROLLER -- "Valid" --> SUCCESS["2xx + business side effect"]
```

A request passing the firewall and selected chain can still be handled early by CORS or custom filters, so this diagram is a logical view, not a fixed call graph across every version.

**Key takeaway:** exempting CSRF on a webhook does not skip signature verification. If signature checks live only in the controller/service, requests reach them once CSRF is exempted; therefore verify signatures **before side effects**, with missing-signature and bad-signature counter-tests.

## 5. How Safe/Unsafe Method Matchers Combine with Exemptions

Under default `CsrfFilter.DEFAULT_CSRF_MATCHER`, `GET`/`HEAD`/`OPTIONS`/`TRACE` require no submitted token, while `POST`/`PUT`/`PATCH`/`DELETE` typically require tokens on a CSRF-enabled browser chain.

Adding `ignoringRequestMatchers(webhookExemption)` yields the logical policy:

```text
requiresCsrf(request)
    = defaultUnsafeMethod(request) AND NOT webhookExemption(request)
```

This is an explanatory model, not guaranteed internal source code across all Spring Security versions.

| HTTP Method / URL | Default Unsafe? | Matches Webhook Exemption? | CSRF Needed? |
|---|---:|---:|---:|
| `POST /webhooks/partner` | Yes | Yes | **No** |
| `PUT /webhooks/partner` | Yes | No | **Yes** |
| `PATCH /webhooks/partner` | Yes | No | **Yes** |
| `DELETE /webhooks/partner` | Yes | No | **Yes** |
| `POST /webhooks/partner/debug` | Yes | No | **Yes** |
| `POST /webhooks/partner-extra` | Yes | No | **Yes** |
| `POST /account/profile` | Yes | No | **Yes** |
| `POST /public/feedback` | Yes | No | **Yes** |
| `GET /account/profile` | No | No | **No**, still requires permissions |
| `OPTIONS /account/profile` | No | No | **No**, CORS may reject |
| `TRACE /webhooks/partner` | No in default CSRF matcher | No | Not by CSRF, usually rejected by HTTP firewall |

**TRACE note:** Spring Security's `StrictHttpFirewall` typically disallows TRACE even though `CsrfFilter` treats it as safe. Never relax the firewall just to verify the CSRF matcher via HTTP tests.

## 6. Designing an Exemption with Exact Path and Method

One clear illustration uses a `RequestMatcher` checking both HTTP method and `servletPath`:

```java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.security.web.util.matcher.RequestMatcher;

final class WebhookRequestMatchers {

    static final RequestMatcher PARTNER_POST =
        request -> "POST".equals(request.getMethod())
            && "/webhooks/partner".equals(
                request.getServletPath());

    private WebhookRequestMatchers() {}
}
```

When `DispatcherServlet` is mapped normally to `/`, `getServletPath()` reflects the application path such as `/webhooks/partner` after stripping the context path. If an app uses special servlet mappings, path prefixes, or forward/proxy rewrites, semantics can differ. **Never match using `getRequestURI()` with raw string comparisons without accounting for `contextPath`/`servletPath`/`pathInfo`.**

### 6.1. Why Use Exact Matching Instead of `startsWith()`?

Wrong:

```java
// Anti-pattern: /webhooks/partner-extra is also exempted.
RequestMatcher tooBroad = request ->
    "POST".equals(request.getMethod())
    && request.getServletPath()
        .startsWith("/webhooks/partner");
```

Then `POST /webhooks/partner-extra`, `POST /webhooks/partner/debug`, and neighboring paths get exempted unintentionally. No frontend/client secret can fix an overly broad matcher.

### 6.2. Why Lock the HTTP Method?

A path-only exemption exempts PUT/PATCH/DELETE too. If a developer later adds `@DeleteMapping("/webhooks/partner")` for admin use, a path-only exemption strips CSRF from DELETE. Locking the matcher to `POST` fails closed for new methods.

### 6.3. When Using Framework MVC Matchers

Spring Security provides implementations like `MvcRequestMatcher` or PathPattern-based matchers depending on version. With MVC servlet mappings, configure `HandlerMappingIntrospector` or servlet paths properly when required. The goal of this lesson is not picking a single version-invariant matcher class, but testing **HTTP method + request path + chain selection** and verifying near-prefixes are not exempted.

## 7. Sample Servlet SecurityFilterChain: Exempting Only the Webhook

Example browser chain using form login/session, with CSRF exempted **only on the exact webhook POST URL**:

```java
package example.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.util.matcher.RequestMatcher;

@Configuration
@EnableWebSecurity
public class BrowserSecurityConfig {

    private static final RequestMatcher WEBHOOK_POST =
        request -> "POST".equals(request.getMethod())
            && "/webhooks/partner".equals(
                request.getServletPath());

    @Bean
    SecurityFilterChain browser(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.POST,
                    "/webhooks/partner").permitAll()
                .requestMatchers(HttpMethod.GET,
                    "/public/**", "/login", "/csrf")
                    .permitAll()
                .requestMatchers(HttpMethod.POST,
                    "/public/feedback").permitAll()
                .requestMatchers("/admin/**")
                    .hasRole("ADMIN")
                .anyRequest().authenticated())
            .csrf(csrf -> csrf
                .ignoringRequestMatchers(WEBHOOK_POST))
            .formLogin(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp.policyDirectives(
                    "default-src 'self'; object-src 'none'; " +
                    "base-uri 'self'; frame-ancestors 'none'")))
            .build();
    }
}
```

Here the webhook POST has `permitAll()` in **HTTP authorization** because the partner does not log in with a browser session. However, **the controller/service must verify the HMAC signature before processing**, as in `PartnerWebhookVerifier` below. Never treat `permitAll()` as signature authentication.

### 7.1. Three Independent Layers at the Webhook

- **CSRF exemption**: allows an external machine to POST without a browser CSRF token.
- **HTTP authorization rule**: lets requests reach the webhook endpoint (anonymous under the session model).
- **Webhook authenticity policy**: signature, timestamp, event ID, anti-replay, payload limits, and business validation decide whether to accept the event.

If you omit the third layer, an unauthenticated attacker can POST to the webhook and trigger side effects. That is a far worse vulnerability than whether a CSRF-exemption test returns 2xx.

### 7.2. Other Endpoints Remain in the Chain

Because only `csrf().ignoringRequestMatchers(WEBHOOK_POST)` is used, `HeaderWriterFilter`, `AuthorizationFilter`, and other chain security filters still process webhook requests. `StrictHttpFirewall` runs before/at the proxy chain. This is why `web.ignoring()` must not be used to exempt CSRF.

### 7.3. Configuration Above Is a Same-Origin Fixture Without CORS

If the webhook is machine-to-machine, it does not need browser CORS policies. If a cross-origin SPA calls browser endpoints, configure an appropriate `CorsConfigurationSource` on the browser chain; never open wildcard CORS just so webhooks can arrive—server-to-server HTTP clients are not subject to browser CORS enforcement.

## 8. Controller Fixture for Browser Endpoints

To prove other browser endpoints still require CSRF, create a service that records mutations only when the controller actually runs:

```java
package example.web;

public interface ChangeRecorder {
    void profileUpdated(String displayName);
    void feedbackRecorded(String message);
    void adminThemeUpdated(String theme);
    void webhookDelivered(String eventId);
}
```

And the controller:

```java
package example.web;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
class BrowserController {

    private final ChangeRecorder recorder;

    BrowserController(ChangeRecorder recorder) {
        this.recorder = recorder;
    }

    @GetMapping("/account")
    ResponseEntity<String> account() {
        return ResponseEntity.ok("account");
    }

    @PostMapping("/account/profile")
    ResponseEntity<Void> profile(
            @RequestParam String displayName) {
        recorder.profileUpdated(displayName);
        return ResponseEntity.noContent().build();
    }

    @PostMapping("/public/feedback")
    ResponseEntity<Void> feedback(
            @RequestParam String message) {
        recorder.feedbackRecorded(message);
        return ResponseEntity.noContent().build();
    }

    @PostMapping("/admin/settings")
    ResponseEntity<Void> adminSettings(
            @RequestParam String theme) {
        recorder.adminThemeUpdated(theme);
        return ResponseEntity.noContent().build();
    }
}
```

To run the snippets, the application/test context must supply a `ChangeRecorder` bean and scan/import the controller. In tests you can inject a Mockito mock bean and reset interaction history properly. Positive cases expect 204 **only when** this fixture exists and business parameters are valid.

### 8.1. Why Does the Fixture Always Need a Positive Path?

If `POST /account/profile` without a token returns 403, yet `with(csrf())` also returns 403 due to a service/controller or role error, you have not proven the CSRF policy. Tests need negative **and** positive counterparts on the same URL, user, and payload to isolate CSRF from other failures.

### 8.2. Do Not Let Unwired Verification Create False Positives

Calling `verifyNoInteractions(recorder)` on a mock not injected into the controller still passes even if a real implementation handled the request. Run a `with(csrf())` test verifying `recorder.profileUpdated(...)` is called once to confirm bean wiring before trusting negative no-side-effect assertions.
## 9. Webhook Controller: CSRF-Exempt Yet Still Verifies the Sender

A webhook is not an HTML form. Without CSRF tokens, there must be a proper trust mechanism **before** updating databases or queues. Design a controller accepting raw body bytes alongside signature metadata:

```java
package example.web;

import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
class PartnerWebhookController {

    private final PartnerWebhookVerifier verifier;
    private final ChangeRecorder recorder;

    PartnerWebhookController(
            PartnerWebhookVerifier verifier,
            ChangeRecorder recorder) {
        this.verifier = verifier;
        this.recorder = recorder;
    }

    @PostMapping(
        path = "/webhooks/partner",
        consumes = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<Void> partner(
            @RequestHeader(name = "X-Webhook-Id",
                required = false) String eventId,
            @RequestHeader(name = "X-Webhook-Timestamp",
                required = false) String timestamp,
            @RequestHeader(name = "X-Webhook-Signature",
                required = false) String signature,
            @RequestBody byte[] rawBody) {

        // Must reject missing/invalid signature, timestamp/replay
        // BEFORE calling business logic or storing data.
        verifier.verify(eventId, timestamp, signature, rawBody);

        recorder.webhookDelivered(eventId);
        return ResponseEntity.accepted().build();
    }
}
```

Verifier contract:

```java
package example.web;

public interface PartnerWebhookVerifier {
    void verify(
        String eventId,
        String timestamp,
        String signature,
        byte[] rawBody);
}
```

Illustrative HTTP status conventions in the fixture:

- Missing or invalid header/signature: `401 Unauthorized` (explicitly returned by the verifier, not CSRF).
- Timestamp outside accepted window: `401`.
- Replayed Event ID: `409 Conflict` if the app chooses this contract.
- Valid payload, right signature, unseen event ID: `202 Accepted`.
- Wrong `Content-Type`, unreadable body, or header/request validation error: potentially `400`/`415` per MVC/controller/gateway.

These statuses are an **illustrative contract**. Some webhook providers expect `200` even for duplicate events to stop retries; in that case tests follow the product contract while **still guaranteeing zero duplicate processing**.

### 9.1. Why `@RequestBody byte[]` Instead of Deserializing JSON First?

Many webhook providers sign **raw request bytes**. Parsing JSON and re-serializing can alter key order, whitespace, or encoding so the signature no longer matches. The verifier should use the exact canonical signing input defined by the provider (e.g., timestamp + event ID + raw bytes), and only then parse, validate schema, and run business logic.

### 9.2. Signatures Must Cover Anti-Replay Data

A plain HMAC over the body alone without timestamp/event ID can be replayed. Validate the timestamp within a tight window, bind event ID/timestamp with the body in the signed payload, and store idempotency keys atomically with a TTL matching partner retry policies.

### 9.3. Never Substitute Mock JWT Principals for Webhook Signatures

`with(user())` or `with(jwt())` in Spring Security Test creates a test authentication identity. When the webhook's HTTP authorization is `permitAll()` and the real trust model is an HTTP signature, injecting a mock principal **does not** test HMAC/timestamp/replay. Webhook endpoint tests must send protocol headers/payloads and exercise the verifier—never "mock trust" just because CSRF is exempted.

## 10. An HMAC-SHA256 Verifier Checking Timestamps and Replay

This is an educational example using a **lesson-defined convention**: a hex signature prefixed with `v1=` of HMAC-SHA256 over the byte sequence `eventId + "." + timestamp + "." + rawBody`. Real providers may use different canonicalization, versioning, key IDs, or encodings; **always follow the provider's official documentation**.

```java
package example.web;

import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.DateTimeException;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

public final class HmacPartnerWebhookVerifier
        implements PartnerWebhookVerifier {

    private final byte[] secret;
    private final Clock clock;
    private final ReplayGuard replayGuard;

    public HmacPartnerWebhookVerifier(
            byte[] secret, Clock clock, ReplayGuard replayGuard) {
        if (secret == null || secret.length < 32) {
            throw new IllegalArgumentException(
                "Webhook HMAC secret must have sufficient entropy");
        }
        this.secret = secret.clone();
        this.clock = clock;
        this.replayGuard = replayGuard;
    }

    @Override
    public void verify(
            String eventId,
            String timestamp,
            String signature,
            byte[] rawBody) {

        if (eventId == null || eventId.isBlank()
                || eventId.length() > 128
                || timestamp == null
                || signature == null
                || rawBody == null) {
            deny();
        }

        final Instant sent;
        try {
            sent = Instant.ofEpochSecond(
                Long.parseLong(timestamp));
        }
        catch (NumberFormatException | DateTimeException ex) {
            throw unauthorized();
        }

        if (Duration.between(sent, clock.instant())
                .abs().compareTo(Duration.ofMinutes(5)) > 0) {
            deny();
        }

        byte[] submitted;
        try {
            if (!signature.startsWith("v1=")) {
                deny();
            }
            submitted = HexFormat.of()
                .parseHex(signature.substring(3));
        }
        catch (IllegalArgumentException ex) {
            throw unauthorized();
        }

        byte[] expected = hmac(eventId, timestamp, rawBody);
        if (!MessageDigest.isEqual(expected, submitted)) {
            deny();
        }

        // Atomic claim across instances, with TTL in storage:
        if (!replayGuard.claimOnce(
                eventId, sent.plus(Duration.ofMinutes(10)))) {
            throw new ResponseStatusException(
                HttpStatus.CONFLICT, "Duplicate webhook event");
        }
    }

    private byte[] hmac(
            String eventId,
            String timestamp,
            byte[] rawBody) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(secret, "HmacSHA256"));
            mac.update(eventId.getBytes(StandardCharsets.UTF_8));
            mac.update((byte) '.');
            mac.update(timestamp.getBytes(StandardCharsets.UTF_8));
            mac.update((byte) '.');
            mac.update(rawBody);
            return mac.doFinal();
        }
        catch (GeneralSecurityException ex) {
            throw new IllegalStateException(
                "HMAC-SHA256 unavailable", ex);
        }
    }

    private static void deny() {
        throw unauthorized();
    }

    private static ResponseStatusException unauthorized() {
        return new ResponseStatusException(
            HttpStatus.UNAUTHORIZED, "Invalid webhook signature");
    }
}
```

The replay guard abstracts a store recording processed event IDs:

```java
package example.web;

import java.time.Instant;

public interface ReplayGuard {
    // Must return true once per eventId within the
    // corresponding partner/tenant scope, with durable TTL.
    boolean claimOnce(String eventId, Instant expiresAt);
}
```

**Important limitations of this illustrative code:** Production requires key rotation, per-partner identity, secrets stored in a secret manager, body size limits, timestamp/clock-drift policies, an atomic durable replay store, and retry/idempotency strategies. Claiming the event ID and recording side effects should coordinate transactionally/via outbox so events are not lost on failure. Never use an in-memory global `HashSet` as a multi-instance production replay guard.

### 10.1. Why Not Compare Signatures Using `String.equals()`?

Comparing signatures with `MessageDigest.isEqual(expected, submitted)` avoids content-dependent early-exit string comparison branches. Constant-time comparison is **only part** of the defense: parsing, message canonicalization, error timing, and secret protection also matter. Never log signatures or sensitive raw bodies just for debugging.

### 10.2. Avoiding Leaking Failure Reasons to Attackers

The snippet returns `Invalid webhook signature` for missing/bad timestamps and signatures alike. Production systems can return a generic 401/403 and log investigation events under a correlation ID **containing zero secrets**; never expose expected signature details or which specific token is missing to untrusted clients.

### 10.3. Replay Guards Should Not Introduce DoS Vectors

Bound event ID length, namespace by partner/tenant, and align TTL with retry policies. Storing unbounded events or claiming before verifying signatures lets attackers exhaust storage or lock legitimate event IDs. The example above verifies signature/timestamp before calling the replay guard to mitigate that risk.

## 11. Preparing Spring Security Test and MockMvc on the Real Execution Path

Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}

tasks.test {
    useJUnitPlatform()
}
```

Spring Boot full-context MockMvc:

```java
@SpringBootTest
@AutoConfigureMockMvc
class CsrfExceptionMatcherTest {

    @Autowired
    MockMvc mvc;
}
```

Spring Boot versions typically integrate Servlet filters from the application context when using `@AutoConfigureMockMvc` (`addFilters=true` by default). With a manual builder:

```java
@SpringBootTest
class ManualMockMvcSecurityTest {

    @Autowired
    WebApplicationContext context;

    MockMvc mvc;

    @BeforeEach
    void setup() {
        mvc = MockMvcBuilders
            .webAppContextSetup(context)
            .apply(springSecurity())
            .build();
    }
}
```

Common imports:

```java
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.context.WebApplicationContext;
import static org.springframework.security.test.web.servlet.setup.SecurityMockMvcConfigurers.springSecurity;
```

### 11.1. Two Setups That Falsely Make "Every URL CSRF-Exempt"

```java
// Do not use for CSRF integration tests:
@AutoConfigureMockMvc(addFilters = false)
```

```java
// Does not automatically include Spring Security filters:
MockMvc mvc = MockMvcBuilders
    .standaloneSetup(controller)
    .build();
```

If the filter chain never runs, any POST reaches the controller regardless of `csrf()`; you **cannot** conclude the exemption matcher is right or that remaining endpoints are protected.

### 11.2. Canary Confirming CSRF Filters Still Exist

Before testing the webhook exemption, verify:

```java
mvc.perform(post("/account/profile")
        .with(user("alice").roles("USER"))
        .param("displayName", "Alice"))
    .andExpect(status().isForbidden());

mvc.perform(post("/account/profile")
        .with(user("alice").roles("USER"))
        .param("displayName", "Alice")
        .with(csrf()))
    .andExpect(status().isNoContent());
```

Only when this pair passes do you have grounds to say **outside the exemption, browser POSTs remain protected by `CsrfFilter`**. If the tokenless test returns 204, check `csrf().disable()`, wrong chain selection, an overly broad matcher, or a filterless builder.

### 11.3. A Single 403 Does Not Prove CSRF

A POST 403 can come from `CorsFilter`, `AuthorizationFilter`, `@PreAuthorize`, or services. Keep a privileged principal/payload and vary **only the CSRF token** to create missing/invalid/valid controls. When needed, verify zero business side effects on negative tests.

## 12. Generating Valid Signatures in Tests Without Production Secrets

Tests below use a fixed **test-only 32-byte key**, fixed clock, and raw JSON body. This key is strictly for test fixtures—never use it in production or copy it into app configs.

Example test-only helper:

```java
static final String EVENT_ID = "event-42";
static final String TIME = "1790000000";
static final byte[] TEST_KEY =
    "0123456789abcdef0123456789abcdef"
        .getBytes(StandardCharsets.UTF_8);

static final String BODY = "{\"kind\":\"invoice.paid\"}";

static String hmacHeader(
        String eventId, String timestamp, byte[] rawBody)
        throws Exception {
    Mac mac = Mac.getInstance("HmacSHA256");
    mac.init(new SecretKeySpec(TEST_KEY, "HmacSHA256"));
    mac.update(eventId.getBytes(StandardCharsets.UTF_8));
    mac.update((byte) '.');
    mac.update(timestamp.getBytes(StandardCharsets.UTF_8));
    mac.update((byte) '.');
    mac.update(rawBody);
    return "v1=" + HexFormat.of().formatHex(mac.doFinal());
}
```

Use a test `Clock.fixed(Instant.ofEpochSecond(1790000000L), ZoneOffset.UTC)` so timestamps remain valid across all test runs without wall-clock flakiness. "Timestamp too old" tests should use `time - 10 minutes` rather than another literal tied to the current date.

Imports:

```java
import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
```

### 12.1. Wiring Test Fixtures into the Spring Context

Example `@TestConfiguration` wiring the real verifier and a **test-only** replay guard:

```java
@TestConfiguration
class WebhookSecurityTestBeans {

    @Bean
    Clock webhookClock() {
        return Clock.fixed(
            Instant.ofEpochSecond(1790000000L),
            ZoneOffset.UTC);
    }

    @Bean
    ReplayGuard replayGuard() {
        Set<String> seen = ConcurrentHashMap.newKeySet();
        return (eventId, expiresAt) -> seen.add(eventId);
    }

    @Bean
    ChangeRecorder changeRecorder() {
        return Mockito.mock(ChangeRecorder.class);
    }

    @Bean
    PartnerWebhookVerifier verifier(
            Clock webhookClock, ReplayGuard replayGuard) {
        return new HmacPartnerWebhookVerifier(
            "0123456789abcdef0123456789abcdef"
                .getBytes(StandardCharsets.UTF_8),
            webhookClock, replayGuard);
    }
}
```

Additional imports:

```java
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.mockito.Mockito;
```

Test classes can use `@Import(WebhookSecurityTestBeans.class)`. The `ChangeRecorder` bean here is a **test-only** Mockito mock; if the application already defines one, adjust test configuration to prevent duplicates or ambiguity. Reset Mockito interaction history between tests when verifying side effects. **The in-memory replay guard here is strictly a fixture**: it has no TTL, is non-persistent, is unsuitable for distributed production, and must be isolated/reset across tests so event IDs never collide accidentally.

### 12.2. Reset State Between Tests to Avoid False 409s

If every test submits the same `event-42` into a replay guard shared across a Spring test context, the second passing test will hit 409 because the event ID was already claimed. Use a unique event ID per test, reset the test store, or isolate verifiers per test.

A test failing from stale replay-guard state does not reflect a broken CSRF matcher. Deterministic fixtures require isolated state and order independence.

## 13. Verifying Webhooks Matching the Exemption Without Signatures Are Still Rejected

Case for **exact** `POST /webhooks/partner`, no CSRF token, no signature:

```java
@Test
void webhookWithoutCsrfAndWithoutSignatureIsUnauthorized()
        throws Exception {
    mvc.perform(post("/webhooks/partner")
            .contentType(MediaType.APPLICATION_JSON)
            .content(BODY))
        .andExpect(status().isUnauthorized());
}
```

Because the request is CSRF-exempt, it reaches the controller/verifier. The verifier rejects the missing `X-Webhook-*` headers, producing 401 per fixture. **If the security filter returns CSRF 403**, the matcher missed or the request hit another chain. **If it returns 202**, webhook authentication was bypassed or the verifier fixture is inactive.

### 13.1. Wrong Signatures Must Also Return 401 with Zero Side Effects

```java
@Test
void wrongSignatureIsDeniedEvenThoughCsrfIsExempt()
        throws Exception {
    mvc.perform(post("/webhooks/partner")
            .contentType(MediaType.APPLICATION_JSON)
            .content(BODY)
            .header("X-Webhook-Id", "bad-sig-event")
            .header("X-Webhook-Timestamp", TIME)
            .header("X-Webhook-Signature",
                "v1=" + "00".repeat(32)))
        .andExpect(status().isUnauthorized());
}
```

If `ChangeRecorder` is a real mock bean in the controller, add `verify(recorder, never()).webhookDelivered(anyString())` afterward. With an invalid signature, the controller executes yet the verifier must block **before** business mutations; that differs from a CSRF denial blocking before the controller.

### 13.2. Valid Signature with an Expired Timestamp Is Still Rejected

```java
@Test
void staleWebhookTimestampIsRejected() throws Exception {
    String stale = Long.toString(
        Long.parseLong(TIME) - 600);
    String eventId = "stale-event";
    byte[] bytes = BODY.getBytes(StandardCharsets.UTF_8);

    mvc.perform(post("/webhooks/partner")
            .contentType(MediaType.APPLICATION_JSON)
            .content(bytes)
            .header("X-Webhook-Id", eventId)
            .header("X-Webhook-Timestamp", stale)
            .header("X-Webhook-Signature",
                hmacHeader(eventId, stale, bytes)))
        .andExpect(status().isUnauthorized());
}
```

Crucial test: the signature is **cryptographically valid**, yet the message expired and must not be processed. A CSRF exemption never provides freshness or replay protection by itself.

## 14. Verifying Valid Webhooks Without CSRF Still Execute

A focused positive test:

```java
@Test
void signedWebhookWithoutCsrfIsAccepted()
        throws Exception {
    String eventId = "valid-event-001";
    byte[] bytes = BODY.getBytes(StandardCharsets.UTF_8);
    String signature = hmacHeader(eventId, TIME, bytes);

    mvc.perform(post("/webhooks/partner")
            .contentType(MediaType.APPLICATION_JSON)
            .content(bytes)
            .header("X-Webhook-Id", eventId)
            .header("X-Webhook-Timestamp", TIME)
            .header("X-Webhook-Signature", signature))
        .andExpect(status().isAccepted());
}
```

No `.with(csrf())` and no CSRF header/parameter. When the verifier accepts signature/timestamp and an unseen event ID, the controller returns 202. This proves **the exemption works** on the request path, yet **does not** prove the exemption applies only to that single URL—test the remaining boundaries next.

### 14.1. Why Not Attach `with(csrf())` to the Positive Webhook Test?

If you add `with(csrf())`, a broken config that **fails to exempt the webhook** still passes because the token is valid. The goal of testing the *exemption* is proving a valid webhook works **without a browser CSRF token**.

### 14.2. Do Not Inject a Mock Principal into Webhook Signature Tests

A real webhook has no session/JWT principal. If a test adds `with(user("root").roles("ADMIN"))`, the request might pass an admin-only HTTP authorization rule even if the signature flow broke. Keep tests anonymous per the threat model, verifying signature headers and side effects.

### 14.3. Replay Test: Accepted Once, Never Processed Twice

```java
@Test
void replayedWebhookEventIsNotProcessedTwice()
        throws Exception {
    String id = "replay-test-unique";
    byte[] bytes = BODY.getBytes(StandardCharsets.UTF_8);
    String sig = hmacHeader(id, TIME, bytes);

    ResultActions first = mvc.perform(post("/webhooks/partner")
        .contentType(MediaType.APPLICATION_JSON)
        .content(bytes)
        .header("X-Webhook-Id", id)
        .header("X-Webhook-Timestamp", TIME)
        .header("X-Webhook-Signature", sig));

    first.andExpect(status().isAccepted());

    mvc.perform(post("/webhooks/partner")
            .contentType(MediaType.APPLICATION_JSON)
            .content(bytes)
            .header("X-Webhook-Id", id)
            .header("X-Webhook-Timestamp", TIME)
            .header("X-Webhook-Signature", sig))
        .andExpect(status().isConflict());
}
```

Here the fixture `ReplayGuard` returns false for seen event IDs; real providers may expect duplicates to return 200/202 idempotently, yet **must never** trigger a second mutation. Verify recorder/service call counts to confirm zero duplicate side effects.

## 15. Near-Prefix Tests: Only the Exact Webhook URL Is CSRF-Exempt

An overly broad matcher easily exempts by accident:

- `/webhooks/partner/debug`
- `/webhooks/partner-extra`
- `/webhooks/partner/`
- `/webhooks/other`

Under the browser fixture, these URLs fall outside the exemption, so **POSTs missing CSRF tokens** must be rejected before MVC returns 404/405, even if no controller defines those routes:

```java
@ParameterizedTest
@ValueSource(strings = {
    "/webhooks/partner/debug",
    "/webhooks/partner-extra",
    "/webhooks/partner/",
    "/webhooks/other"
})
void nearbyPathsAreNotCsrfExempt(String url)
        throws Exception {
    mvc.perform(post(url)
            .with(user("alice").roles("USER"))
            .contentType(MediaType.APPLICATION_JSON)
            .content(BODY))
        .andExpect(status().isForbidden());
}
```

Imports:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
```

### 15.1. Why Does a 403 on an Unmapped URL Still Have Bounded Value?

`CsrfFilter` checks requests before `DispatcherServlet`/handler mapping, so an unmapped URL still returns 403 when missing a token. To avoid mistakenly believing you "tested a business route's protection", add a **real controller** on a CSRF-protected endpoint and a positive test with `with(csrf())` returning 204. Near-prefix tests primarily prove the matcher did not widen.

### 15.2. Valid-Token Control on an Unmapped Near-Prefix

```java
mvc.perform(post("/webhooks/partner-extra")
        .with(user("alice").roles("USER"))
        .with(csrf()))
    .andExpect(status().isNotFound());
```

If no real controller maps that path, MVC returns 404 once CSRF passes. This test has diagnostic value: a tokenless 403 does not mean the route exists. If the app has a catch-all SPA/error controller, status may differ, so match your actual routing contract.

### 15.3. Path Normalization and Firewall Are Separate Tests

Encoded slashes, double slashes, `..` segments, semicolons, `%2F`, or gateway-rewritten URLs can be rejected by the HTTP parser/`StrictHttpFirewall` **before** `CsrfFilter`. Never force all anomalous paths to return CSRF 403; verify they cannot bypass the firewall or normalize unexpectedly into the exempted URL.

## 16. Testing Method Boundaries: POST Exempt, PUT/PATCH/DELETE Not Exempt

The matcher locked `"POST".equals(request.getMethod())`. Other unsafe methods on the same path must still require CSRF if the chain applies:

```java
@Test
void putToWebhookUrlIsNotCsrfExempt() throws Exception {
    mvc.perform(put("/webhooks/partner")
            .with(user("alice").roles("USER")))
        .andExpect(status().isForbidden());
}

@Test
void patchToWebhookUrlIsNotCsrfExempt() throws Exception {
    mvc.perform(patch("/webhooks/partner")
            .with(user("alice").roles("USER")))
        .andExpect(status().isForbidden());
}

@Test
void deleteToWebhookUrlIsNotCsrfExempt() throws Exception {
    mvc.perform(delete("/webhooks/partner")
            .with(user("alice").roles("USER")))
        .andExpect(status().isForbidden());
}
```

However, `GET`/`HEAD`/`OPTIONS` on the webhook URL **require no CSRF by default** because they are *safe methods*, not because of the webhook exemption. Never write "tokenless GET webhook gets CSRF 403" as a scope-locking test; GET may return 302 login or 404 per authorization/MVC, and OPTIONS may be handled by CORS policy.

### 16.1. Never Use `csrf().useInvalidToken()` on GET to Test Exemptions

Safe GETs require no submitted token under the default matcher, so even with a bad token they reach the handler. Test method boundaries using **non-POST unsafe methods**, not GET or OPTIONS.

### 16.2. HEAD/TRACE Have Separate Rules

HEAD may be handled by Spring MVC like its matching GET and require authorization if private; TRACE is usually blocked by `StrictHttpFirewall` before CSRF. Never relax the firewall just to verify "TRACE does not match the exemption".

## 17. Public `permitAll()` Still Requires CSRF Even When Webhooks Are Exempt

Public browser POSTs such as `/public/feedback` have `permitAll()` yet sit outside the CSRF exemption:

```java
@Test
void publicFeedbackWithoutCsrfStillForbidden()
        throws Exception {
    mvc.perform(post("/public/feedback")
            .param("message", "Hello"))
        .andExpect(status().isForbidden());
}

@Test
void publicFeedbackWithValidCsrfIsAllowed()
        throws Exception {
    mvc.perform(post("/public/feedback")
            .param("message", "Hello")
            .with(csrf()))
        .andExpect(status().isNoContent());
}
```

This is a strong regression canary: if someone accidentally changes to `ignoringRequestMatchers("/**")` or `csrf().disable()`, the tokenless public POST runs and the negative test fails.

### 17.1. No Authenticated User Is Needed to Hold a CSRF Token

A browser public feedback form can receive a token when anonymously GETting the form page. `csrf()` in MockMvc generates a valid token for tests without needing a principal. Anti-forgery tokens **never** grant identity.

### 17.2. If a Real Browser Form Lacks a CSRF Token

Do not rush to exempt `/public/feedback`. Inspect whether the GET form has its hidden input, whether the server issues the token/cookie, whether JS/clients submit the right parameter/header, and the session/token lifecycle and Origin/cookie policy. A passing helper test does not prove the real UI submits the token.
## 18. Private Browser POSTs Must Preserve CSRF

For `POST /account/profile` in the browser chain, test *missing, invalid, valid* with identical principal and payload:

```java
@Test
void profileMissingCsrfIsRejected() throws Exception {
    mvc.perform(post("/account/profile")
            .with(user("alice").roles("USER"))
            .param("displayName", "Alice"))
        .andExpect(status().isForbidden());
}

@Test
void profileInvalidCsrfIsRejected() throws Exception {
    mvc.perform(post("/account/profile")
            .with(user("alice").roles("USER"))
            .param("displayName", "Alice")
            .with(csrf().useInvalidToken()))
        .andExpect(status().isForbidden());
}

@Test
void profileValidCsrfCanProceed() throws Exception {
    mvc.perform(post("/account/profile")
            .with(user("alice").roles("USER"))
            .param("displayName", "Alice")
            .with(csrf()))
        .andExpect(status().isNoContent());
}
```

If the missing-token test returns 204, suspect an overly broad CSRF matcher, wrong chain selection, or MockMvc lacking filters. If the valid-token test also returns 403, check roles, controller/service, custom CSRF request handlers, or MVC input binding.

### 18.1. Test Header Tokens If the Frontend Is an SPA

```java
mvc.perform(post("/account/profile")
        .with(user("alice").roles("USER"))
        .param("displayName", "Alice")
        .with(csrf().asHeader()))
    .andExpect(status().isNoContent());
```

Negative `csrf().asHeader().useInvalidToken()` must be rejected. Token headers are typically `X-CSRF-TOKEN` or `X-XSRF-TOKEN` depending on repository; never confuse with `Authorization: Bearer`.

### 18.2. Side Effects Are Strong Evidence

If `ChangeRecorder` is truly injected, after a missing-token 403 you can assert `verify(recorder, never()).profileUpdated(anyString())`; after a valid-token positive case verify `profileUpdated("Alice")` once. Reset mock history between tests. An uninjected mock makes negative verification meaningless.

## 19. Admin Endpoints Still Demand CSRF and `ROLE_ADMIN`

A webhook exemption must never affect `POST /admin/settings`:

```java
@Test
void adminWithoutCsrfIsForbidden() throws Exception {
    mvc.perform(post("/admin/settings")
            .with(user("root").roles("ADMIN"))
            .param("theme", "dark"))
        .andExpect(status().isForbidden());
}

@Test
void userWithValidCsrfStillCannotCallAdmin()
        throws Exception {
    mvc.perform(post("/admin/settings")
            .with(user("alice").roles("USER"))
            .param("theme", "dark")
            .with(csrf()))
        .andExpect(status().isForbidden());
}

@Test
void adminWithValidCsrfCanCallAdmin() throws Exception {
    mvc.perform(post("/admin/settings")
            .with(user("root").roles("ADMIN"))
            .param("theme", "dark")
            .with(csrf()))
        .andExpect(status().isNoContent());
}
```

**Note:** USER + missing CSRF returning 403 does not prove `ROLE_ADMIN` remains intact; CSRF can reject before authorization. To test roles, supply valid CSRF. To test CSRF, use a sufficiently privileged principal. Resource/tenant permissions (IDOR/BOLA) still need dedicated tests with valid CSRF.

## 20. Login/Logout Remain Outside the CSRF Exemption

The webhook matcher matches only `POST /webhooks/partner`; browser form-login and logout are not exempted:

```java
@Test
void loginPostWithoutCsrfIsStillForbidden()
        throws Exception {
    mvc.perform(post("/login")
            .param("username", "alice")
            .param("password", "correct-password"))
        .andExpect(status().isForbidden());
}

@Test
void logoutPostWithoutCsrfIsStillForbidden()
        throws Exception {
    mvc.perform(post("/logout")
            .with(user("alice").roles("USER")))
        .andExpect(status().isForbidden());
}
```

To test real passwords, submit a login POST **with a valid token**, using a test user store/`PasswordEncoder` and checking redirects/sessions. A missing-CSRF 403 on login **does not prove the password is wrong**. Real logout tests must verify the session is preserved on tokenless POSTs and revoked on valid-token POSTs.

### 20.1. Never Fix by Exempting Login or Logout

After login/logout, expected CSRF tokens may be cleared/rotated, especially with `CsrfAuthenticationStrategy` or `CsrfLogoutHandler`. Frontends may need a fresh token. Never add `/login/**` or `/logout/**` to exemptions just to work around stale-token errors.

### 20.2. Safe GET Does Not Mean Public

`GET /account` requires no submitted CSRF token under the default matcher, yet anonymous callers must log in. `GET`/`HEAD`/`OPTIONS`/`TRACE` are treated as safe by the CSRF matcher; TRACE can still be blocked by `StrictHttpFirewall` or Servlet containers. A CSRF exemption is not an authorization exemption.

## 21. Multiple Chains: An Exemption Only Applies Inside the Selected Chain

Spring Security `FilterChainProxy` selects the **first matching security chain**. `http.securityMatcher(...)` selects chain scope; `authorizeHttpRequests().requestMatchers(...)` only selects authorization rules **within that chain**. If the webhook enters a higher-priority API chain instead of the browser chain, the browser chain's CSRF matcher is never evaluated.

### 21.1. Two-Chain Alternative Separating Bearer API and Browser

This is an **alternative configuration approach** to Section 7's single chain; never stack both configs without checking bean ordering.

```java
@Configuration
@EnableWebSecurity
class MultiChainSecurity {

    private static final RequestMatcher WEBHOOK_POST =
        req -> "POST".equals(req.getMethod())
            && "/webhooks/partner".equals(
                req.getServletPath());

    @Bean
    @Order(1)
    SecurityFilterChain bearerApi(HttpSecurity http)
            throws Exception {
        return http
            .securityMatcher("/api/**")
            // Only when the API uses no auto-sent browser credentials.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(s -> s.sessionCreationPolicy(
                SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(a -> a
                .requestMatchers(HttpMethod.POST, "/api/orders")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().authenticated())
            .oauth2ResourceServer(o -> o
                .jwt(Customizer.withDefaults()))
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain browser(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(a -> a
                .requestMatchers(HttpMethod.POST,
                    "/webhooks/partner").permitAll()
                .requestMatchers("/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated())
            .csrf(csrf -> csrf
                .ignoringRequestMatchers(WEBHOOK_POST))
            .formLogin(Customizer.withDefaults())
            .build();
    }
}
```

Requires JWT resource-server dependencies, `JwtDecoder`, and API controllers. It illustrates chain matching without all browser-fixture rules/headers/public endpoints; use Section 7's browser policy for feedback/public-form tests.

### 21.2. Testing Three Distinct Boundaries

```java
// Bearer-only API: needs no CSRF when threat model permits.
mvc.perform(post("/api/orders")
        .with(jwt().authorities(
            new SimpleGrantedAuthority(
                "SCOPE_orders.write")))
        .contentType(MediaType.APPLICATION_JSON)
        .content("{\"sku\":\"book\"}"))
    .andExpect(status().isCreated());

// Private browser: still requires CSRF.
mvc.perform(post("/account/profile")
        .with(user("alice").roles("USER"))
        .param("displayName", "Alice"))
    .andExpect(status().isForbidden());

// Webhook: CSRF-exempt, yet needs valid HMAC.
mvc.perform(post("/webhooks/partner")
        .contentType(MediaType.APPLICATION_JSON)
        .content(BODY))
    .andExpect(status().isUnauthorized());
```

The API positive test needs a handler returning 201; `with(jwt())` mocks authentication without checking JWT signatures/expiry. If a Bearer-less API POST redirects to login instead of returning 401, or a tokenless browser POST returns 204, check `@Order` and `securityMatcher`.

### 21.3. An Overly Broad Chain Can Shadow Later Chains

An `@Order(1)` chain with `securityMatcher("/**")` prevents fallback chains from ever running. Never trust a single `permitAll()`/401 test; test representative URLs for every chain and inspect selected filters in debug logs.

## 22. CSRF Exemption Is Not `web.ignoring()`

| Case | Spring Security Filters Run? | CSRF Filter Demands Token? | Other Layers |
|---|---|---|---|
| Chain with `csrf().ignoringRequestMatchers(WEBHOOK_POST)` | Yes per chain | Not on matching requests | HTTP auth, headers, firewall still apply |
| Chain with `permitAll()`, no exemption | Yes | Yes if unsafe | Public POST can still get CSRF 403 |
| `web.ignoring()` or no matching chain | Chain security filters do not run | No chain `CsrfFilter` | Loses chain HTTP authz/header writers |

Never use `web.ignoring()` to fix a webhook 403. It can strip more defense layers than intended. **Caveat:** Gateways/Servlet containers may still emit some headers or errors on their own even if the Spring Security chain does not run; verify actual response ownership.

### 22.1. Having No Matching Chain Is Also a Bug

If you only define an API chain `securityMatcher("/api/**")` without a browser fallback, `/account/profile` can run with zero HTTP security filters. A missing/valid CSRF canary pair on browser paths catches this gap when the handler executes without a token.

## 23. Context Path, `servletPath`, and Gateway Rewrites

With Section 6's `RequestMatcher`, `request.getServletPath()` is compared exactly to `/webhooks/partner`. Yet the public URL might be `/service/webhooks/partner` when `contextPath="/service"`, or a gateway might rewrite `/incoming/partner` to `/webhooks/partner`.

| Component | Illustrative Value |
|---|---|
| Public URL | `https://app.example.com/service/webhooks/partner` |
| Servlet `contextPath` | `/service` |
| Servlet path | `/webhooks/partner` |
| Request URI | `/service/webhooks/partner` |

Never compare raw `requestURI` against `servletPath` without understanding your system's context path and servlet mapping.

```java
@Test
void exactServletPathCanMatchWithContextPath()
        throws Exception {
    String id = "context-path-event";
    byte[] body = BODY.getBytes(StandardCharsets.UTF_8);

    mvc.perform(post("/service/webhooks/partner")
            .contextPath("/service")
            .servletPath("/webhooks/partner")
            .contentType(MediaType.APPLICATION_JSON)
            .content(body)
            .header("X-Webhook-Id", id)
            .header("X-Webhook-Timestamp", TIME)
            .header("X-Webhook-Signature",
                hmacHeader(id, TIME, body)))
        .andExpect(status().isAccepted());
}
```

This example requires MockMvc/app fixtures with matching servlet mappings/URLs; do not paste into a root-context app lacking `/service` and blame the matcher when it fails. For rewrites/forwards/case sensitivity, add HTTP integration tests through public ingress, not just MockMvc.

### 23.1. Encoded Paths and `StrictHttpFirewall`

Variants with `%2F`, `..`, double slashes, and semicolons can be rejected by the firewall/HTTP parser **before** the CSRF matcher. When testing them, assert zero side effects/non-2xx outcomes; status may be 400/403 or an exception depending on exception handling. Never disable the firewall just to make test URLs "pretty".

## 24. Security Headers and HTTPS Are Still Needed on Exempt Webhooks

Because the webhook stays inside the security chain, configured headers are normally written to controller responses, including 401s from the verifier:

```java
@Test
void webhookErrorKeepsConfiguredSecurityHeaders()
        throws Exception {
    mvc.perform(post("/webhooks/partner")
            .contentType(MediaType.APPLICATION_JSON)
            .content(BODY))
        .andExpect(status().isUnauthorized())
        .andExpect(header().exists(
            "X-Content-Type-Options"))
        .andExpect(header().exists(
            "Content-Security-Policy"));
}
```

Section 7's fixture configures CSP. Having headers on a JSON 401 does not prove browser HTML is CSP-protected, yet serves as a regression check on the chain/header-writing path.

### 24.1. HSTS Requires an HTTPS Request from the App's Perspective

```java
mvc.perform(get("/account")
        .with(user("alice").roles("USER"))
        .secure(true))
    .andExpect(header().exists(
        "Strict-Transport-Security"));
```

`secure(true)` simulates the secure request flag without testing real TLS, reverse proxy forwarded schemes, or browser HSTS caches. Verify public HTTPS ingress and trusted proxy headers. Firewalls/gateways may generate responses before `HeaderWriterFilter` with a different header set.

### 24.2. Cookies/Sessions Must Never Count as Webhook Authentication

If a webhook does not use sessions, a browser cookie must never substitute for a signature. Avoid authentication fallbacks accepting `JSESSIONID` on CSRF-exempt webhooks, as that opens an attack path with auto-sent cookies. Verify a webhook carrying a session cookie **without a signature** is still rejected by the verifier.

## 25. SPA CORS and Webhooks Are Two Separate Matters

Server-to-server webhooks are not subject to browser CORS enforcement. Setting `Access-Control-Allow-Origin: *` does not help partners send webhooks; it can needlessly widen browser access surface. Conversely, a cross-origin SPA using cookies + CSRF headers needs a narrow CORS source and preflight handling:

```http
OPTIONS /account/profile HTTP/1.1
Origin: https://client.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
```

Preflight declares **header names**, without submitting a CSRF token value; the actual POST still needs a valid token per browser CSRF policy.

### 25.1. Sample CORS Allowlist

```java
@Bean
CorsConfigurationSource browserCors() {
    CorsConfiguration cors = new CorsConfiguration();
    cors.setAllowedOrigins(
        List.of("https://client.example.com"));
    cors.setAllowedMethods(
        List.of("GET", "POST", "PUT", "PATCH", "DELETE"));
    cors.setAllowedHeaders(
        List.of("Content-Type", "X-CSRF-TOKEN"));
    cors.setAllowCredentials(true);

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/account/**", cors);
    return source;
}
```

Add `.cors(c -> c.configurationSource(browserCors()))` to the browser chain with imports for `java.util.List` and `org.springframework.web.cors` types. Never use `Access-Control-Allow-Origin: *` with credentialed CORS; cookie `SameSite`/`Secure` and frontend `credentials: "include"` must still align.

### 25.2. Test Preflight and Actual POST Independently

```java
@Test
void preflightCanPassWithoutCsrfToken()
        throws Exception {
    mvc.perform(options("/account/profile")
            .header("Origin", "https://client.example.com")
            .header("Access-Control-Request-Method", "POST")
            .header("Access-Control-Request-Headers",
                "content-type,x-csrf-token"))
        .andExpect(status().isOk());
}

@Test
void actualPostFromAllowedOriginStillNeedsCsrf()
        throws Exception {
    mvc.perform(post("/account/profile")
            .header("Origin", "https://client.example.com")
            .with(user("alice").roles("USER"))
            .param("displayName", "Alice"))
        .andExpect(status().isForbidden());
}
```

Only run the preflight success test once the CORS source is loaded and permits those headers. CORS neither authenticates webhook signatures nor replaces anti-CSRF tokens.
## 26. Regression Suite: Covering Exact Exemptions and Protected Areas

A strong suite must include at least four groups:

1. **Exempt-positive:** exact webhook POST with valid signature and no CSRF token → 202.
2. **Exempt-negative-auth:** exact webhook POST missing/bad HMAC or replayed → 401/409, zero side effects.
3. **Not-exempt-negative:** near-prefix POSTs and PUT/PATCH/DELETE on the same path missing CSRF → 403 in browser chain.
4. **Still-protected:** private/public/admin/login/logout browser POSTs missing CSRF → 403; valid positive cases still succeed.

Below is a contract test skeleton using the fixtures from earlier sections. `PartnerWebhookVerifier`, `ReplayGuard`, and `ChangeRecorder` beans must be provided by app/test config; the test key and fixed clock are test-only.

```java
@SpringBootTest
@AutoConfigureMockMvc
@Import(WebhookSecurityTestBeans.class)
class ExactCsrfExemptionContractTest {

    @Autowired
    MockMvc mvc;

    static final String BODY =
        "{\"kind\":\"invoice.paid\"}";
    static final String TIME = "1790000000";

    @Test
    void webhookMissingSignatureIsNotAccepted()
            throws Exception {
        mvc.perform(post("/webhooks/partner")
                .contentType(MediaType.APPLICATION_JSON)
                .content(BODY))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void privateBrowserPostWithoutCsrfIsDenied()
            throws Exception {
        mvc.perform(post("/account/profile")
                .with(user("alice").roles("USER"))
                .param("displayName", "Alice"))
            .andExpect(status().isForbidden());
    }

    @Test
    void privateBrowserPostWithCsrfCanRun()
            throws Exception {
        mvc.perform(post("/account/profile")
                .with(user("alice").roles("USER"))
                .param("displayName", "Alice")
                .with(csrf()))
            .andExpect(status().isNoContent());
    }

    @Test
    void publicBrowserPostStillNeedsCsrf()
            throws Exception {
        mvc.perform(post("/public/feedback")
                .param("message", "Hi"))
            .andExpect(status().isForbidden());
    }

    @Test
    void adminBrowserPostStillNeedsCsrf()
            throws Exception {
        mvc.perform(post("/admin/settings")
                .with(user("root").roles("ADMIN"))
                .param("theme", "dark"))
            .andExpect(status().isForbidden());
    }

    @Test
    void userWithCsrfDoesNotGetAdminRole()
            throws Exception {
        mvc.perform(post("/admin/settings")
                .with(user("alice").roles("USER"))
                .param("theme", "dark")
                .with(csrf()))
            .andExpect(status().isForbidden());
    }

    @Test
    void nearPrefixCannotSkipCsrf() throws Exception {
        mvc.perform(post("/webhooks/partner-extra")
                .with(user("alice").roles("USER"))
                .contentType(MediaType.APPLICATION_JSON)
                .content(BODY))
            .andExpect(status().isForbidden());
    }

    @Test
    void patchToWebhookUrlCannotSkipCsrf()
            throws Exception {
        mvc.perform(patch("/webhooks/partner")
                .with(user("alice").roles("USER")))
            .andExpect(status().isForbidden());
    }
}
```

Imports:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
```

### 26.1. Conditions to Run Properly

- Section 7's browser chain fixture must load with exact URLs/methods matching the tests.
- `ChangeRecorder` bean exists; positive controller calls return 204 per example.
- Webhook verifier/test clock/replay guard are imported and the webhook endpoint is actually mapped.
- To test valid HMAC webhook signatures, use Section 12's `hmacHeader` helper and a unique event ID per test; the class above shows only the minimal regression skeleton.
- MockMvc must include security filters; `@AutoConfigureMockMvc(addFilters=false)` is unsuitable.
- Do not load both example security configs simultaneously if they create unintended overlapping chains.

### 26.2. Why Include Positive Tests Outside the Exemption?

If all endpoints return 403 due to missing controllers or an always-denying custom filter, negative tests pass falsely. A positive browser POST with valid CSRF must reach the controller/204; a positive signed webhook without CSRF must reach the verifier/202. Controlled pairs confirm **exact scope** rather than an always-denying app.

## 27. Matcher Regression Table by Method and Near-Prefix

Use a parameterized test to cover many variants without repeating code:

```java
static Stream<Arguments> notExemptRequests() {
    return Stream.of(
        Arguments.of(HttpMethod.POST,
            "/webhooks/partner-extra"),
        Arguments.of(HttpMethod.POST,
            "/webhooks/partner/debug"),
        Arguments.of(HttpMethod.POST,
            "/webhooks/partner/"),
        Arguments.of(HttpMethod.POST,
            "/webhooks/other"),
        Arguments.of(HttpMethod.PUT,
            "/webhooks/partner"),
        Arguments.of(HttpMethod.PATCH,
            "/webhooks/partner"),
        Arguments.of(HttpMethod.DELETE,
            "/webhooks/partner"),
        Arguments.of(HttpMethod.POST,
            "/account/profile"),
        Arguments.of(HttpMethod.POST,
            "/public/feedback"),
        Arguments.of(HttpMethod.POST,
            "/admin/settings")
    );
}

@ParameterizedTest
@MethodSource("notExemptRequests")
void otherUnsafeRequestsStillRequireCsrf(
        HttpMethod method, String path) throws Exception {
    mvc.perform(request(method, path)
            .with(user("root").roles("ADMIN")))
        .andExpect(status().isForbidden());
}
```

Imports:

```java
import java.util.stream.Stream;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;
import org.springframework.http.HttpMethod;
```

All cases here are **unsafe methods**; placing GET/HEAD/OPTIONS in this table expecting CSRF 403 would misrepresent the default matcher. This test targets `CsrfFilter` rejecting *before MVC*, so unmapped URLs still return 403; add positive tests on real URLs to prove business routes exist.

### 27.1. When Matchers Use Regex or MVC Patterns

Test escaped characters, case differences, matrix params, trailing slashes, and alternate servlet mappings. However, requests with anomalous encoded paths may be rejected by the firewall before `CsrfFilter`; tests should assert **no 2xx/side effects** rather than hardcoding CSRF 403.

### 27.2. Test Equivalent of "Deny by Default"

The exemption matcher matches **one method + one path**. Any new endpoint added to the browser chain requires CSRF by default if it uses an unsafe method. Adding a new `/webhooks/partner/admin` without updating the matcher will not weaken protection on that new route.

## 28. Mutation Testing: Which Faulty Configs Does the Suite Catch?

An effective technique is intentionally altering config in an **isolated test branch**, running the regression matrix, and reverting immediately afterward:

| Config Mutation | Which Tests Must Fail? | Risk Detected |
|---|---|---|
| `csrf(AbstractHttpConfigurer::disable)` on browser chain | Missing-token tests `/account/profile`, `/public/feedback` | All browser CSRF lost |
| `ignoringRequestMatchers("/**")` | Private/public/admin missing-token tests | App-wide exemption |
| `ignoringRequestMatchers("/webhooks/**")` | Near-prefix `/webhooks/partner/debug`, `/webhooks/other` | Broad prefix exemption |
| Exemption matcher drops method check | Same-path PUT/PATCH/DELETE tests | Other methods exempted |
| Remove `csrf.ignoringRequestMatchers(WEBHOOK_POST)` | Signed webhook without-CSRF positive test | Webhook not exempted as designed |
| `web.ignoring()` for webhook | Security-header checks, signature/controller flow changes | Entire security chain bypassed |
| Change `/admin/**` to `permitAll()` | USER + valid-CSRF test | Role authorization lost |
| Remove or always-accept stub verifier | Unsigned/invalid-HMAC tests and side effects | Webhook accepts untrusted payloads |
| Remove replay guard | Duplicate-event test | Events processed multiple times |
| High-priority chain matching `/**` | Representative URLs per chain | Shadowed chain or missing CSRF |

**Important:** If a missing-token test still returns 403 even when CSRF is disabled, another layer is rejecting (role, CORS, or controller). Fix the test fixture/positive counterpart before claiming the test catches regressions.

## 29. Symptom-Based Troubleshooting When Testing Exemption Matchers

| Symptom | Common Cause | How to Isolate |
|---|---|---|
| Webhook without CSRF returns 403 | Exemption matcher mismatch, wrong chain, authorization, CORS | Check `servletPath`/method/selected chain and signature-bearing positive |
| Unsigned webhook returns 202 | Verifier skipped, always-accept mock stub, controller runs before verify | Check HMAC implementation, signature negative, recorder count |
| Right-signature webhook returns 401 | Header/timestamp/clock mismatch, body canonicalization, wrong key | Use fixed clock, raw body, separate signer/verifier tests |
| Duplicate webhook returns 202 twice | Non-atomic/stateless replay guard or non-idempotent retries | Check event ID state and side effects |
| Signed no-CSRF webhook passes only with `with(csrf())` | Missing exemption or request hit wrong chain | Drop helper and inspect exact matcher |
| Tokenless private browser POST returns 204 | CSRF disabled, overly broad exemption, filters not running | Missing/valid canaries, `FilterChainProxy` |
| Tokenless near-prefix POST returns 202 | `startsWith` or overly broad wildcard matcher | Exact method/path test |
| Near-prefix POST returns 403 despite no route | CSRF filter blocks before MVC | Add valid CSRF to confirm 404 route |
| Tokenless PUT on webhook path returns 405 | Exemption may be too broad, letting it reach MVC | Check `requireCsrfProtectionMatcher` and method-specific exemption |
| Admin USER + valid CSRF returns 204 | `ROLE_ADMIN` rule lost or wrong chain | HTTP authorization/method security test |
| Tokenless login POST redirects instead of 403 | Another chain, overly broad exemption, custom filter/policy | Login CSRF canary + selected chain |
| CORS OPTIONS returns 401/302 | `CorsFilter` not early enough or wrong CORS source | Preflight with Origin/request headers |
| App logs 403 yet browser reports CORS | Missing allow-origin on response or failed preflight | Compare actual/preflight in browser Network |
| Webhook fails only through gateway | Path rewrite, stripped headers, body mutation, TLS/clock | Staging ingress test preserving raw body and correlation ID |
| HSTS header missing on HTTPS | Reverse proxy forwarded scheme/header writer | Check public HTTPS edge response, not just `secure(true)` |
| `web.ignoring()` added and CSP disappears | `HeaderWriterFilter` bypassed | Use CSRF exemption instead of ignoring |
| Signature test passes yet DB updates twice | Race/non-transactional idempotency guard | Replay/transaction/outbox integration |
| POST fails 404/415 instead of 401 | MVC mapping/`Content-Type`/body binding before verifier | Match controller fixture and protocol payload |

### 29.1. Seven-Step Investigation

1. **Actual request:** Are HTTP method, canonicalized path, `contextPath`/`servletPath`, Origin, headers, and body right?
2. **Filter registration:** Does MockMvc include security filters, `FilterChainProxy`, and `HeaderWriterFilter`?
3. **First matching chain:** Did the request enter browser, webhook, or JWT API chain? Which `@Order` wins?
4. **CSRF exemption:** Does the matcher constrain both method and path, without spilling into near-prefixes?
5. **Authentication/authorization:** Which webhook verifier, role, token/session, JWT, and owner checks still apply?
6. **Positive/negative controls:** Signed no-CSRF webhook → 202, unsigned → 401; browser missing CSRF → 403, valid → 204?
7. **Edge/network:** Did gateway rewrites/stripping, CORS preflight, cookies, TLS/forwarded headers, or WAF generate the response before the app?

### 29.2. Controlled Logging

```properties
logging.level.org.springframework.security.web.FilterChainProxy=TRACE
logging.level.org.springframework.security.web.csrf=DEBUG
logging.level.org.springframework.security.web.access=DEBUG
logging.level.org.springframework.security.web.authentication=DEBUG
```

Logger names and messages depend on Spring Security version. Enable temporarily in test/staging with dummy data; never log raw CSRF tokens, webhook signatures, secrets, sensitive request bodies, `JSESSIONID`, JWTs, or passwords. Log correlation ID, method/path, selected chain, boolean signature-valid/CSRF-present, and status.

## 30. Additional Guardrails That Must Not Vanish with a CSRF Exemption

Beyond CSRF/HTTP authorization, a webhook may need:

- **Cryptography:** HMAC with sufficient-entropy keys, key IDs/rotation, constant-time comparison, signing exact raw bytes plus timestamp/event ID.
- **Replay/idempotency:** atomic event ID claim with TTL, per-partner namespace, transaction/outbox, and retry semantics.
- **Input validation:** schema, JSON depth, max body size, accepted `Content-Type`, character encoding, and rejecting unknown event types.
- **Rate limiting/bulkhead:** limits per partner identity (and IP where appropriate), queues/backpressure; IP allowlists are supplemental only.
- **Transport:** TLS, certificate validation (mTLS if needed), reverse proxy trusted headers, HSTS on browser-facing domains.
- **Observability:** correlation IDs, event auditing, zero sensitive tokens/secrets/bodies in logs, rejection metrics.
- **HTTP firewall:** reject anomalous URL normalization or unexpected methods.
- **Domain authorization:** webhooks may only create/update their partner's tenant/resources; a valid signature grants no system-wide privileges.

These mechanisms **differ from CSRF tokens**. Never try to replace all of those policies with `csrf().disable()` or `permitAll()`. Test each condition at its proper boundary.

### 30.1. Cookie-Based Fallback Is a High Risk

If the webhook controller accepts a session cookie or another browser-auto-attached authentication **instead of HMAC**, the CSRF-exempt route becomes vulnerable to cross-site POST abuse. For pure machine-to-machine webhooks, enforce independent partner verification on **every** request, even if a browser cookie is present.

### 30.2. CORS Denial Does Not Replace Signatures

CORS can stop cross-origin JavaScript from reading responses, yet **does not** replace server-side authentication. Many requests can be sent without reading responses, and server-to-server clients ignore browser CORS anyway. Always verify HMAC/replay before side effects.
## 31. Testing Through a Servlet HTTP Server and Gateway

`MockMvc` simulates Servlet requests/responses and invokes test-registered Spring Security filters, without starting an HTTP listener, reverse proxy, or browser. Thus a matcher passing in MockMvc can behave differently in production if public URLs are rewritten, signature headers are stripped by gateways, or bodies are altered.

### 31.1. HTTP Integration Test Skeleton

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class RealWebhookHttpIntegrationTest {
    // HTTP client:
    // 1) POST /webhooks/partner raw JSON + HMAC headers,
    //    no CSRF token -> 202, exactly one side effect.
    // 2) Missing/wrong HMAC -> 401, zero mutations.
    // 3) Duplicate event -> response per idempotency contract.
    // 4) POST /account/profile with session yet missing
    //    CSRF token -> 403.
    // 5) Browser POST with real token in same session -> 204.
}
```

For browser sessions, the HTTP client needs a cookie jar performing login/token issuance before testing a tokenless POST. For HMAC, signer and verifier must use identical raw request bytes; avoid intermediate serializers that unexpectedly reformat payloads.

### 31.2. Passing Through Public Ingress Is a Different Test

If production uses a load balancer/CDN/WAF/API gateway, test via **staging ingress** to verify:

- The rewritten request path still matches the intended matcher.
- No alias like `/external/partner/anything` is inadvertently exempted.
- The HTTP method is not altered or overridden before Spring Security.
- HMAC headers and raw body bytes remain intact without gateway stripping/modification.
- TLS and forwarded schemes match trusted proxy config.
- Body-size limits, timeouts, rate limits, and response caching are appropriate.
- CSRF cookies/sessions still reach the backend for browser forms.
- Edge HTTP firewall and error responses follow policy.

### 31.3. Illustrative curl Commands to Observe Request Shapes

```bash
# An unsigned webhook returns 401 per fixture:
curl -i -X POST https://app.example.com/webhooks/partner \
  -H 'Content-Type: application/json' \
  --data-binary '{"kind":"invoice.paid"}'

# A tokenless browser POST must not mutate data:
curl -i -X POST https://app.example.com/account/profile \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  --data 'displayName=Alice'
```

These commands omit real session cookies, so public-ingress statuses depend on auth/CSRF policy; they only illustrate request shapes and **do not** prove the matcher or HMAC end-to-end. Never place secrets, CSRF tokens, cookies, JWTs, or sensitive bodies in shell history or public CI logs.

### 31.4. Servlet vs. Reactive

WebFlux uses `SecurityWebFilterChain`, `ServerHttpSecurity`, `CsrfWebFilter`, `ServerCsrfTokenRepository`, and `WebTestClient`. The principle of keeping CSRF exemptions narrow while retaining auth/authz is identical, yet never use Servlet `HttpSecurity`/`RequestMatcher`/`MockMvc` as reactive APIs. When testing a module covering both stacks, maintain separate regression suites per runtime stack.

## 32. Matcher Design and Review Checklist Before Merging

Use this checklist before code review/deployment. A CSRF exemption should only be approved with **evidence** for each item:

| Check | Required Evidence |
|---|---|
| Trust model documented | Machine-to-machine webhook uses no browser auto-credentials |
| Narrow scope | `POST` and exact `/webhooks/partner`, no wildcard prefix |
| Clear chain selection | Request enters intended chain via `@Order`/`securityMatcher` |
| Effective webhook HMAC | Positive valid signature and negative missing/invalid signatures |
| Anti-replay | Timestamp window, atomic event ID idempotency store |
| Browser POST keeps CSRF | Missing/invalid 403, valid 204 for private routes |
| Public POST not exempted | Anonymous `permitAll` missing token 403, valid token processed |
| Admin checks both | ADMIN + missing token 403, USER + valid token 403, ADMIN + valid 204 |
| Login/logout closed | Tokenless POSTs still rejected |
| Method boundary locked | PUT/PATCH/DELETE on same webhook URL not CSRF-exempt |
| Near-prefixes tested | `/webhooks/partner-extra`, `/webhooks/partner/debug`, trailing slash |
| Security headers intact | CSP/nosniff/HSTS per response type and HTTPS condition |
| Firewall/proxy right | Encoded/malformed paths cannot bypass matcher |
| Correct CORS owner | Browser preflight and actual requests separated; webhook uses HMAC not CORS |
| Side effects checked | Zero mutations when CSRF/signature/role fails |
| Proper test environment | MockMvc runs filters, config matches production, no `addFilters=false` |
| HTTP ingress coverage | Gateway rewrites/stripping, TLS, cookies, body bytes, and rate limits tested as needed |

### 32.1. Review Rule When Adding New Endpoints

Whenever adding a route under `/webhooks/partner/**` or a new HTTP method, review the matcher with regression tests before merging. Never assume "under the webhook prefix means CSRF-exempt"; new scopes need their own trust model, signature policy, and tests.

### 32.2. Review Rule When Refactoring Security Config

When moving from one browser chain to multiple chains, verify first-match ordering, default fallbacks, and where `csrf().ignoringRequestMatchers(...)` is declared. A well-written matcher placed inside **a chain that never gets selected** does not protect or exempt as intended.

## 33. Practice Exercises

### Exercise A — Exempt Only an Exact POST Path

Create a `RequestMatcher` checking `POST` and `servletPath="/webhooks/partner"`, and pass it to `csrf().ignoringRequestMatchers(...)`. Write a positive tokenless webhook POST reaching the verifier; write negative tokenless PUT/PATCH/DELETE tests on the same URL returning 403.

### Exercise B — Catching an Overly Broad Prefix

Replace the exact matcher with `startsWith("/webhooks/partner")` in a **test-only** branch. Run tokenless `POST /webhooks/partner-extra` and `POST /webhooks/partner/debug`. Which two tests catch the unintended exemption? Restore the exact matcher.

### Exercise C — Catching Wildcard `/webhooks/**`

Try `ignoringRequestMatchers("/webhooks/**")` in a test branch. Add a private `POST /webhooks/admin/resend`; verify tokenless requests do not reach the controller. Explain why wildcards create security debt as endpoints grow.

### Exercise D — `permitAll()` Does Not Exempt CSRF

Set `POST /public/feedback` to `permitAll()`. Test anonymous without CSRF → 403 and anonymous with valid CSRF → 204. Switch to `web.ignoring()` in a test-only branch and observe differences in filter/header behavior; never push this change to production.

### Exercise E — Unsigned Webhooks Are Still Blocked

Use the test HMAC verifier fixture. Webhook POST without CSRF and without `X-Webhook-Signature` → 401; wrong HMAC → 401; valid signature → 202. Never stub the verifier to "always accept" across all three tests.

### Exercise F — Timestamps and Duplicate Events

Use a fixed `Clock`. A valid signature with a stale timestamp must be rejected. Sending the same event ID twice executes the business mutation only once, with duplicate responses per contract. Explain why a valid signature alone is insufficient against replay.

### Exercise G — Raw-Body HMAC

Sign two JSON payloads representing the same object with different whitespace/key order; show their raw-byte HMACs differ. Verify the verifier signs/compares the exact wire bytes without deserializing/re-serializing beforehand.

### Exercise H — Protecting Private POSTs

Use the Alice `POST /account/profile` missing/valid CSRF pair expecting 403/204 and recording calls. If you switch the whole chain to `csrf().disable()`, the negative test must fail.

### Exercise I — Testing Roles Independently of CSRF

Test ADMIN + missing CSRF → 403; USER + valid CSRF → 403; ADMIN + valid CSRF → 204. Document which condition each test verifies.

### Exercise J — Login and Logout

Send tokenless login/logout POSTs → rejected. With valid login, verify authentication; with logout, use a real session to verify tokenless requests do not end the session while valid-token logout succeeds.

### Exercise K — Multiple Security Chains

Configure a Bearer-only `/api/**` chain and a browser fallback. Write three tests: API write-scope JWT, tokenless browser POST, and signed no-CSRF webhook. Swap `@Order`/`securityMatcher` in a test branch to prove the suite catches shadowed chains.

### Exercise L — Context Path and Servlet Mapping

Simulate `contextPath="/service"` and `servletPath="/webhooks/partner"`. Verify external prefixed URIs still match internally. Add near-prefix `/service/webhooks/partner-extra` as non-exempt.

### Exercise M — Encoded Paths and Firewall

Verify URLs with `%2F`, semicolons, double slashes, or `..` are not processed as valid out-of-scope events. If the firewall rejects before CSRF, do not mislabel the outcome as "CSRF matcher denial".

### Exercise N — Security Headers Remain Intact

Send an unsigned webhook POST and verify the 401 still carries configured CSP/nosniff in the browser chain. Use MockMvc `secure(true)` to test HSTS, then check public HTTPS ingress to catch proxy scheme/header issues.

### Exercise O — CORS Does Not Replace Signatures

Create an SPA CORS preflight to a browser endpoint allowing Origin/headers. A tokenless actual POST still gets 403. Machine-to-machine webhooks without an `Origin` still need HMAC; having a CORS-allowed `Origin` does not make signatures valid.

### Exercise P — Regression by Mutation

Disable browser CSRF or use CSRF ignore `/**` in a test-only branch; negative private/public/admin tests must fail. Then remove verifier, replay guard, and `ROLE_ADMIN` one by one, recording which test catches each regression.

### Exercise Q — Multi-Tenant Data

Add a partner/tenant ID to the signature contract; give each partner its own HMAC secret and replay namespace. Verify partner A's signature cannot mutate tenant B's data even through a CSRF-exempt endpoint.

### Exercise R — Auditing Side Effects

Across missing/wrong HMAC, missing browser CSRF, and wrong admin role, verify recorder/repository state remains unchanged. Show how a 403/401 status can mislead if a controller mutates data before returning an error.

### Exercise S — Staging Deployment Exercise

Send a properly signed webhook through public ingress; compare raw bodies, signature headers, path rewrites, HSTS, WAF, and response statuses against MockMvc. Never put real secrets in logs, and check rate/body limits.

## 34. Self-Check Questions

**1. Does `csrf().ignoringRequestMatchers(...)` skip the entire Spring Security chain?**  
No. It waives CSRF checks for matching requests while authentication, authorization, headers, and other chain filters still run.

**2. Is `permitAll()` enough to exempt a webhook from CSRF?**  
No. Authorization permits it, yet `CsrfFilter` still requires a token on POSTs unless exempted by the matcher or a separate chain policy.

**3. Why should an exemption constrain both method and path?**  
To avoid accidentally exempting PUT/PATCH/DELETE or near-prefix URLs, especially when new endpoints are added later.

**4. How do `http.securityMatcher(...)` and `authorizeHttpRequests().requestMatchers(...)` differ?**  
One selects the chain's scope; the other selects an authorization rule inside the already-selected chain.

**5. If a validly signed webhook without CSRF still returns 403, what should you check first?**  
Selected security chain, exact `servletPath`/method, matcher exemption, CORS/firewall, and authorization.

**6. Why shouldn't a positive signed-webhook test call `with(csrf())`?**  
Because the helper masks a broken CSRF exemption: an unexempted webhook still passes if the test supplies a valid token.

**7. What must an unsigned POST to a CSRF-exempt webhook return?**  
Per the fixture, the verifier rejects with 401 and records zero mutations. Status can vary by contract, yet unauthorized events must never be accepted.

**8. Does a valid HMAC signature completely prevent replay attacks?**  
No. You also need timestamp windows, event ID idempotency/replay guards, and atomic storage.

**9. Why sign raw request body bytes?**  
Because re-serializing JSON can change whitespace, encoding, or key order, making the signing input differ from what the provider signed.

**10. How should HMAC signatures be compared?**  
Use `MessageDigest.isEqual` on byte arrays while protecting secrets/key rotation, rather than uncontrolled character-by-character string equality.

**11. Should a tokenless `POST /webhooks/partner-extra` be exempted?**  
No, if the exemption covers only exact `POST /webhooks/partner`.

**12. Why can an unmapped near-prefix URL still return 403?**  
Because `CsrfFilter` blocks before `DispatcherServlet`/handler mapping; a valid-CSRF counterpart reaches 404.

**13. Does PUT on the webhook URL need CSRF under an exact-POST matcher?**  
Yes, if the request enters a CSRF-enabled browser chain under the default unsafe-method matcher.

**14. Can a GET webhook require no CSRF unrelated to the exemption?**  
Yes. GET is normally a safe method under the default matcher; it remains subject to authentication/authorization or the firewall.

**15. Does TRACE being considered safe by the CSRF matcher mean TRACE should be enabled?**  
No. `StrictHttpFirewall`/containers/proxies usually reject TRACE and should never be relaxed just to get a 200.

**16. Is `web.ignoring()` the same as a CSRF exemption?**  
No. It skips many chain security filters, losing headers/authorization; never use it as the normal way to exempt webhooks.

**17. Can a tokenless public `permitAll()` POST return 403?**  
Yes. Public authorization does not replace CSRF protection for unsafe browser requests.

**18. What does USER + valid CSRF to an admin endpoint returning 403 prove?**  
It tests role authorization independently of CSRF; without valid CSRF, 403 can come from `CsrfFilter` before roles.

**19. Does having HSTS/CSP on a webhook 401 mean signatures were verified properly?**  
No. Security headers and signature verification serve different goals; negative/positive HMAC tests are needed.

**20. Why don't server-to-server webhooks need CORS to function?**  
CORS is a browser policy; machine-to-machine HTTP clients are not subject to browser CORS enforcement.

**21. Does a browser CORS preflight 200 replace CSRF on the actual POST?**  
No. OPTIONS declares header names; the actual POST still needs a token, authentication, and permissions when using sessions.

**22. If a Bearer-only API is CSRF-exempt, does that apply to the browser chain?**  
No. Evaluate threat models per credential/chain, ensuring the API never accepts auto-sent browser authentication.

**23. Why can `requestURI` and `servletPath` differ?**  
Due to `contextPath`, servlet mappings, or gateway rewrites; matchers must follow runtime canonical path semantics and be tested through ingress.

**24. Does MockMvc test WAF/gateway rewrites automatically?**  
No. HTTP/staging ingress tests are needed for path normalization, header stripping, TLS, and body modifications.

**25. Why is it suspicious if switching to `csrf().disable()` leaves a negative test returning 403?**  
CORS/roles/controllers may be denying unconditionally, so the 403 never tested CSRF. Positive 2xx counterparts and side-effect checks are needed.

**26. Is `@AutoConfigureMockMvc(addFilters=false)` suitable for testing CSRF exemptions?**  
No. Omitting filters prevents tests from proving CSRF matcher or chain behavior.

**27. How should event IDs be stored for anti-replay?**  
Namespaced by partner, claimed atomically, given a TTL matching retry policies, and coordinated with idempotent business transactions.

**28. Does a CSRF exemption guarantee tenant-level domain authorization?**  
No. Validly signed and CSRF-exempt requests must still be constrained to the right partner, tenant, and resources.

## 35. Architectural Takeaways

- **A CSRF exemption must be proven in both directions**: exact `POST /webhooks/partner` is exempted, while all other unsafe browser endpoints still demand tokens.
- **`csrf().ignoringRequestMatchers(...)` differs from `permitAll()`, `web.ignoring()`, and `securityMatcher()`.** Confusing their scopes can expose an entire chain or render a matcher unreachable.
- **Locking method + exact path** keeps webhook exemptions easy to audit. Test near-prefixes, trailing slashes, and PUT/PATCH/DELETE to catch accidental matcher widening.
- **A CSRF-exempt webhook does not mean anonymous payloads are trusted.** Raw-byte HMAC signatures, timestamps, anti-replay event IDs, payload limits, and tenant authorization must still run before mutations.
- **Never give positive webhook tests the CSRF helper.** Valid signatures without CSRF tokens must still succeed—that is the actual exemption test.
- **Private/public/admin/login/logout browser endpoints must stay protected.** Use missing/valid CSRF pairs to verify; on admin routes, add USER + valid token to test roles independently.
- **Multiple security chains pick the first match.** Know which chain handles each request so `@Order`/`securityMatcher` neither shadows the exemption nor drops browser paths outside filter chains.
- **CORS, security headers, HSTS, firewalls, and sessions are independent layers.** Exempt webhooks should still pass through the security chain with proper headers; machine-to-machine webhooks do not need wide-open CORS.
- **MockMvc must run filters with positive/negative controls.** A single 403/202 status does not prove the matcher is narrow or signatures are verified.
- **Always add HTTP/ingress tests for real deployments** involving context paths, gateway rewrites, WAFs, TLS, body transformations, or multi-instance setups.
