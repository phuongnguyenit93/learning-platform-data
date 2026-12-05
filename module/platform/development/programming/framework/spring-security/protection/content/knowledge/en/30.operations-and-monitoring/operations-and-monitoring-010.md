# Managing Per-Endpoint Exceptions and Reviewing When Architecture Changes

## 1. Lesson Objectives and Operational Context

In a system protected by **Spring Security HTTP Protection**, certain endpoints have requirements differing from the default security policy: a third-party webhook cannot send a CSRF token, an embedded page needs a specific `frame-ancestors` source, an API is called by a cross-origin frontend, or a legacy route must support an older URL format. These cases create **policy exceptions**: deliberate decisions to adjust one specific piece of protection within a verified boundary.

This lesson belongs to the **Operations and Monitoring** chapter of the `SPRING_SECURITY_HTTP_PROTECTION` module. Its goal is to turn each exception from an easily forgotten config line into an operational commitment with an **owner, rationale, bounds, compensating controls, test evidence, expiry, and review triggers**. Scope covers Servlet and Reactive, spanning CSRF, CORS, security headers, CSP, HSTS, HTTP firewalls, sessions, cookies, and proxy/gateway paths.

After completing this lesson, you will be able to:

1. Distinguish a **policy exception** from `RequestRejectedException`, `AccessDeniedException`, or controller runtime errors.
2. Author an exception record keyed by **endpoint + method + client/credential + control + deployment conditions**, understanding why "ignore `/api/**`" is overly broad.
3. Configure exact CSRF exceptions in Spring Security Servlet and Reactive while keeping authentication, authorization, and webhook signature checks intact.
4. Identify which controls can be scoped to an endpoint versus controls scoped to **host, browser, proxy, or the entire `FilterChainProxy`** that cannot be narrowed via a `requestMatcher`.
5. Design positive/negative tests, drift monitoring, expired-exception handling, and post-architecture-change reviews.
6. Trace an endpoint through ingress, TLS termination, route rewrites, filter chains, MVC/WebFlux handlers, and real browsers to verify whether an exception still holds.

Java examples use **Java 17+, Spring Boot 3.x, Spring Security 6.x**, primarily `jakarta.servlet` and lambda DSLs. When upgrading to Spring Security 7.x, re-check matchers and replaced APIs; the scope analysis and testing principles still apply. `*.example` addresses in this lesson are illustrative names.

## 2. What Does "Exception" Mean Here?

The same word maps to three distinct concepts:

| Concept | Example | Responsible Party | What Must Be Verified |
| --- | --- | --- | --- |
| **Approved security exception** | `POST /integrations/acme/events` skips CSRF because it uses HMAC over the raw body | API owner, security owner, operators | Only that exact POST/path skips CSRF; invalid signatures are still rejected |
| **Runtime exception** | `RequestRejectedException`, `AccessDeniedException`, missing/invalid CSRF token | Framework, filters, error handlers | 400/401/403 per config and telemetry showing accurate cause |
| **Emergency incident exception** | Temporary CSP adjustment for a portal after a broken deploy | On-call, emergency approver | Time-boxed, rollback-ready, followed by post-incident review |

A policy exception **never means** bypassing all of Spring Security, nor does it mean requests are unconditionally allowed. For example, `csrf.ignoringRequestMatchers(webhookMatcher)` skips only CSRF validation for matching requests; those requests still traverse the firewall, remaining filters, controllers, and app-enforced HMAC checks. Conversely, `permitAll()` is solely an authorization decision and **does not turn off CSRF**.

Because runtime exceptions flow through different handlers, statuses like HTTP 400, 401, 403, or 404 alone do not prove a policy exception behaves properly. Operations needs traces distinguishing **matching rules**, **rejecting mechanisms**, and the **final handler processing the request**.

## 3. The Actual Policy Decision Path

Evaluating an exception starts with the request the application actually receives. The URL sent by a client can differ from the URL matched inside Spring Security.

```mermaid
flowchart TD
    A["Client: browser / mobile / machine"] --> B["CDN / WAF / API gateway"]
    B --> C["Reverse proxy, TLS termination, route rewrite"]
    C --> D["Servlet container / Reactor Netty"]
    D --> E{"Security entry point"}
    E --> F["Servlet: FilterChainProxy + HttpFirewall"]
    E --> G["Reactive: WebFilterChainProxy"]
    F --> H["Select SecurityFilterChain"]
    G --> I["Select SecurityWebFilterChain"]
    H --> J["CSRF, CORS, authn, authz, headers, session"]
    I --> J
    J --> K["MVC handler / WebFlux handler"]
    K --> L["Business checks: signature, ownership, idempotency"]
    L --> M["Response via proxy and browser"]
    N["Exception registry"] -. "scope / evidence / expiry" .-> H
    N -. "scope / evidence / expiry" .-> I
    N -. "review ingress / client / cookie" .-> B
```

Five boundaries that frequently cause bugs:

- **External URL vs internal path:** the gateway may translate `/v2/vendor/callback` on the internet into `/integrations/acme/events` inside the app. If the exception record captures only one of them, nobody notices when a route change shifts the exemption onto another API.
- **One route with multiple HTTP methods:** `GET /orders/123` reads data; `POST /orders/123` mutates state. In Spring Security, matchers must often combine method and path to scope an exception accurately.
- **One path with multiple client types:** browsers authenticate via cookies, mobile apps via Bearer tokens, webhooks via HMAC. CSRF risk depends on **browser auto-sent credentials**; you cannot rely solely on `/api` path names or the word "stateless".
- **Multiple security chains in one app:** `FilterChainProxy` picks the first matching chain per `@Order`; inside a chain, authorization `requestMatchers` do not alter `securityMatcher` scope. If no chain matches, requests can miss Spring Security protection.
- **Policies broader than an endpoint:** HSTS is cached per host by browsers; `StrictHttpFirewall` runs before Servlet security chain selection; cookie `Domain`/`Path` and proxy policies likewise do not shrink to a single controller.

Practical consequence: an exception record must capture **both the business endpoint name and the request's technical identity** after every routing hop.

## 4. Establishing a Baseline Before Granting Exceptions

You cannot audit an "exception" without knowing the default policy. Map the application's baseline layer by layer:

| Layer | Suggested Baseline | Exceptions Worth Considering | Invalid Assumptions to Avoid |
| --- | --- | --- | --- |
| Authentication & authorization | Allow only with valid identity and permissions; enforce resource ownership in services | Controlled public routes, HMAC/mTLS-authenticated webhooks | `permitAll` does not mean authenticated |
| Servlet/Reactive CSRF | Protect unsafe requests using ambient browser-sent credentials | Machine webhooks genuinely free of ambient browser credentials, with independent auth | "REST", "JSON", or "JWT" does not prove safety if cookies remain accepted |
| CORS | Allow only origins, methods, and headers in the frontend contract | Adding a verified origin for a specific resource | CORS does not block non-browser clients and never replaces authorization |
| CSP / frame control | Restrictive CSP for scripts, styles, objects, embedding; matching `X-Frame-Options` | Embedding a report inside a trusted portal; nonces/hashes for scripts | CSP Report-Only does not enforce; `X-Frame-Options: DENY` still clashes with iframes |
| HSTS and TLS | HTTPS, HSTS on HTTPS after host/subdomain audit | Planned host/deployment policy transitions | HSTS has no per-URL-path exception once cached by browsers |
| HTTP firewall | Keep `StrictHttpFirewall` and standard path/method rules | Very rare loosening only after matcher/proxy analysis | Modifying `StrictHttpFirewall` affects the entire `FilterChainProxy`, not one controller |
| Sessions/cookies | Fixation protection, matching `Secure`/`HttpOnly`/`SameSite`, logout/invalidation | One client class using stateless auth on an API region | Stateless on one chain does not clear sessions/cookies issued by the app, proxy, or another chain |
| Monitoring | Auditing, error attribution, bounded metric cardinality | Sampling or threshold tuning by endpoint and sensitivity | Falling 403 counts alone do not prove improved security |

"Baseline" must be interpreted along **credential and data paths**, not as a rigid config ignoring context. For instance, browser forms retain CSRF; server-to-server HMAC calls may skip CSRF yet **require signatures, timestamps, replay protection, and business-layer authorization**.

### Questions Before Loosening Any Control

1. Does the request originate from a browser, mobile app, batch job, or server-to-server caller? Which credentials does the receiver actually trust?
2. Can the client be updated to satisfy the baseline instead of creating an exception (e.g., adding CSRF tokens to an SPA cookie session, fixing routes, replacing inline scripts with nonces/hashes)?
3. Does the exception force widening **paths, hosts, methods, origins, credentials, or filter chains** beyond the initial scope?
4. Who owns the compensating controls — webhook signatures, object-level authorization, rate limits, replay windows, audits?
5. Do tests prove both that legitimate requests succeed **and** near-miss variants remain blocked?
6. When ingress moves, SSO changes, origins are added, or frameworks upgrade, who is notified to re-review?

## 5. Identifying Endpoints Tightly Enough to Govern Exceptions

A record containing only `"/api/**"` fails in practice. Treat an exception as a tuple of conditions:

```text
ExceptionScope =
  service + environment + entrypoint/host
  + externalRoute + effectiveApplicationPath
  + HTTP method(s) + dispatcher/transport
  + client type + authentication mechanism
  + precise control + allowed deviation + compensating controls
```

For instance, "exempt CSRF on `POST https://hooks.example.com/v2/acme/events`" still omits where the gateway maps it, whether cookies are accepted on that host, whether it enters a web-session chain, or whether rewrites alter the path. Multi-tenant architectures may also require namespace, tenant-routing rules, application context paths, and version identifiers.

One endpoint **can** hold multiple distinct exceptions, each with its own ID: a webhook CSRF exemption, a frontend-route CORS entry, or a report-page `frame-ancestors` entry. Never merge them into one `legacyMode=true` switch.

### Sample Exception Record (Governance Metadata, Not Spring Configuration)

```yaml
id: SEC-EX-014
service: SPRING_SECURITY_HTTP_PROTECTION
state: approved
owner_team: payment-integrations
security_reviewer: appsec-owner
environment: production
endpoint:
  public_host: hooks.example.com
  external_path: /v2/acme/events
  effective_path: /integrations/acme/events
  methods: [POST]
  client: acme-webhook-sender
  credentials: "HMAC signature over raw request body"
control:
  name: csrf
  deviation: "Ignore CSRF only for exact POST effective_path"
  baseline: "CSRF required for unsafe browser requests"
reason: "Third-party webhook cannot provide the application's CSRF token"
threats:
  - "Unauthenticated forged callback"
  - "Replay of signed event"
  - "Route rewrite causing another endpoint to match"
compensating_controls:
  - "Verify timestamp and signature before every side effect"
  - "Deduplicate event ID and reject out-of-window events"
  - "Keep firewall, size limit, rate limit, and service-level authz"
evidence:
  positive_test: "WEBHOOK-001 valid signed callback is accepted"
  negative_tests:
    - "WEBHOOK-002 invalid signature is rejected"
    - "POLICY-003 nearby paths still require CSRF"
    - "POLICY-004 PUT on same path still requires CSRF"
  ingress_trace: "Route mapping reviewed in deployment PR"
review:
  approved_on: 2026-11-01
  review_due: 2027-02-01
  triggers:
    - "Gateway route rewrite or host change"
    - "Authentication or cookie/session behavior change"
    - "New API version, method, or client"
rollback:
  owner: payment-integrations
  action: "Remove only the webhook CSRF ignore matcher"
```

Dates and IDs in the YAML above are **illustrative examples** and do not represent a real approved exception. Records can live in a separate governance workflow, provided they link to config commits, CI tests, and route documentation. Keep records specific enough to audit while never storing credentials/secrets, HMAC keys, or raw authorization tokens inside them.

## 6. Lifecycle of an Exception

```mermaid
stateDiagram-v2
    [*] --> Proposed
    Proposed --> RiskReviewed: Threat model + owner + scope
    RiskReviewed --> Rejected: Insufficient rationale / mitigation
    RiskReviewed --> Approved: Time-bound approval
    Approved --> Implemented: Config + tests + observability
    Implemented --> Active: Deploy, ingress/browser tests
    Active --> ReviewRequired: Expiry / arch change / anomaly
    ReviewRequired --> Active: Re-verified and approved
    ReviewRequired --> Suspended: No longer safe
    Active --> Retired: No longer needed
    Suspended --> Retired: Close exception
    Rejected --> [*]
    Retired --> [*]
```

**Who does what?**

| Role | Minimum Responsibilities |
| --- | --- |
| Endpoint owner | Articulates need, proves real client/credential behavior, maintains inventory, and explains compensating controls |
| Security reviewer | Validates threat model, minimal scope, review deadline, and acceptance criteria |
| Config author | Places rule in the right matcher/chain, preserves fallbacks, adds positive/negative tests, documents changes |
| Platform/ingress owner | Confirms external-to-internal routing, header forwarding, host/TLS, and path normalization |
| QA/SRE | Monitors metrics/errors by reason, runs production-like path checks, ensures rollback readiness |
| Incident commander/on-call | Suspends exception or rolls back on drift; schedules post-incident review |

**Expiration rule:** expiration does not mean auto-deleting a production rule overnight without a client migration plan, nor does it mean leaving it treated as approved indefinitely. Mark it `review_required`/`expired`, block scope expansion, set a clear remediation deadline, and decide whether to renew with bounds or retire. For high-risk exceptions, enforce release gates and incident rollbacks.

Re-evaluating on architectural change triggers is mandatory even before the scheduled review date. "Approved last year" does not prove this year's request path still matches what was signed off.

## 7. Classifying Exceptions by Isolation Capability

| Scenario | Scoping Capability | Preferred Approach |
| --- | --- | --- |
| Skip CSRF for one webhook | **Per-request** via `ignoringRequestMatchers` (Servlet) or CSRF requirement matcher (Reactive) | Combine exact method + path; authenticate sender independently |
| Dedicated CORS for frontend | **Per-path/resource + origin/method/header** with granular CORS config | `CorsConfigurationSource` / WebFlux `CorsConfiguration`; test preflight and actual response |
| Public endpoint authorization | **Per-matcher inside chain** | Targeted `permitAll`, verifying every service action enforces needed permissions |
| CSP allowing embedded report page | **Per-response or security chain**, subject to browser limits | CSP `frame-ancestors` exact origin; check `X-Frame-Options` and cookies |
| HSTS | **Per-host/subdomain**, cached by browser | Align hosts/deployments; never assume one path escapes HSTS |
| `StrictHttpFirewall` allowing semicolons/encoded URLs | **Entire `HttpFirewall` instance** of `FilterChainProxy` in standard apps | Normalize URL contracts; loosen only after system-wide risk review |
| Cookie `Secure`/`HttpOnly`/`SameSite` | **Per-cookie and `Domain`/`Path` scope**, not directly by MVC matcher | Choose cookie strategy/resolver and clear issuer ownership |
| Stateless sessions on an API | **Per security chain**, though app/container may still emit cookies | Test `Set-Cookie`, app-created sessions, auth modes, and logout/revocation |
| Security headers across response types | **Per chain or request-matched header writer**; proxies may overwrite | Inspect live headers across 200, 3xx, 401, 403, 404, 5xx |

You can define multiple security chains to separate policies, yet that **does not prove** every control is isolated: the firewall runs ahead of chain selection; HSTS applies per host; browsers cache CSP/HTTP responses per cache rules. Evaluate every exception at **the layer owning that control**.

## 8. Running Case Study: HMAC Webhook Requiring CSRF Exemption

Suppose a service handles three request groups:

- Staff browsers use cookie sessions to update data at `POST /admin/settings`.
- Acme's service sends `POST /integrations/acme/events` from its servers with a timestamped HMAC over the **raw request body**; Acme has no app CSRF token.
- Internal APIs receive requests under `/api/**` requiring standard user/token auth.

Target policy:

| Request | CSRF | Authorization | Additional Checks |
| --- | --- | --- | --- |
| `POST /integrations/acme/events` | Exempted under ID `SEC-EX-014` | Public at Spring authz layer so webhook needs no user session | **Mandatory** HMAC/timestamp/replay/idempotency before side effects |
| `PUT /integrations/acme/events` | Keep default | Must authenticate; may return 405 if reaching MVC | Must not inherit POST exemption |
| `POST /integrations/acme/events/extra` | Keep default | Must authenticate | Must not inherit prefix exemption |
| `POST /admin/settings` | Token required | Admin role only | Business authorization behind Spring Security |
| `GET /admin/settings` | No token required by default method | Admin role only | Read request; performs no state mutation |

### Servlet Configuration Scoped to Exact Method and Path

The example below uses **`Spring Security 6.x`'s `MvcRequestMatcher`** with `HandlerMappingIntrospector` from the same Spring MVC context. For Security 7.x, check the migration guide for the corresponding matcher such as `PathPatternRequestMatcher`; avoid copying an untested 6.x config into a newer major version.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.servlet.util.matcher.MvcRequestMatcher;
import org.springframework.security.web.util.matcher.RequestMatcher;
import org.springframework.web.servlet.handler.HandlerMappingIntrospector;

import static org.springframework.security.config.Customizer.withDefaults;

@Configuration(proxyBeanMethods = false)
@EnableWebSecurity
public class EndpointSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(
        HttpSecurity http,
        HandlerMappingIntrospector introspector
    ) throws Exception {
        MvcRequestMatcher.Builder mvc =
            new MvcRequestMatcher.Builder(introspector);

        // SEC-EX-014: strictly POST /integrations/acme/events
        RequestMatcher signedWebhookPost =
            mvc.pattern(HttpMethod.POST, "/integrations/acme/events");

        http
            .csrf(csrf -> csrf
                .ignoringRequestMatchers(signedWebhookPost)
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(signedWebhookPost).permitAll()
                .requestMatchers("/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated()
            )
            .httpBasic(withDefaults());

        return http.build();
    }
}
```

**Scope of example:** a Spring MVC app with `DispatcherServlet` mapped at root, no custom servlet path, and a single `SecurityFilterChain` guarding all requests. With multiple servlets, non-root context paths, forwarding, or multiple security chains, verify the exact path seen by the matcher. `MvcRequestMatcher` matches using Spring MVC semantics and does not replace container/ingress normalization reviews.

Notable points:

1. `ignoringRequestMatchers(signedWebhookPost)` affects **CSRF only**; it does not disable the filter or token checks for `POST /admin/settings`.
2. `requestMatchers(signedWebhookPost).permitAll()` avoids requiring an HTTP Basic user session for the webhook sender; **the webhook itself must verify signatures**. Forgetting HMAC turns it into an unauthenticated state-mutating endpoint.
3. `requestMatchers("/admin/**").hasRole("ADMIN")` must precede `anyRequest()`; services must also enforce object/tenant permissions where applicable.
4. `httpBasic` only illustrates authentication on other requests; production apps may use form login, OIDC, or OAuth2 resource servers.
5. For endpoints mutating state on GET or custom methods, default CSRF is insufficient: fix the HTTP/unsafe-method contract and add tests rather than assuming "GET is always safe" if business code mutates state.

### Authenticating the Webhook Before Processing Events

No CSRF token **does not mean** no authentication. Minimal controller boundary below (`signatureVerifier` and `commands` require real implementations):

```java
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RestController;

@RestController
class AcmeWebhookController {
    private final AcmeSignatureVerifier signatureVerifier;
    private final AcmeEventCommands commands;

    AcmeWebhookController(
        AcmeSignatureVerifier signatureVerifier,
        AcmeEventCommands commands
    ) {
        this.signatureVerifier = signatureVerifier;
        this.commands = commands;
    }

    @PostMapping(path = "/integrations/acme/events",
                 consumes = "application/json")
    ResponseEntity<Void> receive(
        @RequestHeader(name = "X-Acme-Timestamp", required = false)
        String timestamp,
        @RequestHeader(name = "X-Acme-Signature", required = false)
        String signature,
        @RequestBody byte[] rawBody
    ) {
        if (timestamp == null || signature == null
                || !signatureVerifier.verify(timestamp, signature, rawBody)) {
            return ResponseEntity.status(HttpStatus.UNAUTHORIZED).build();
        }
        commands.processOnce(rawBody);
        return ResponseEntity.noContent().build();
    }
}

interface AcmeSignatureVerifier {
    boolean verify(String timestamp, String signature, byte[] rawBody);
}

interface AcmeEventCommands {
    void processOnce(byte[] rawBody);
}
```

`verify` must validate signatures over **raw bytes** using constant-time comparison, check timestamps within a tight window, look up keys per sender, never trust unsigned timestamps, and block event replays. `processOnce` must enforce storage-layer idempotency keyed by verified event ID. Body-size caps, timeouts, rate limits, and post-parse data authorization remain mandatory. Putting verification in the controller keeps the example readable; with multiple endpoints, centralize enforcement in a filter/middleware or dedicated component tested against omissions when adding handlers.

**Never log secrets or raw bodies containing sensitive data** to prove HMAC ran. Log only request IDs, normalized vendor IDs, verification outcomes, generic error codes, and the applied policy.

## 9. Servlet Testing: Exception Tightly Scoped and Baseline Intact

The highest-value assertions are:

- **Positive exception:** webhook POST does not get 403 for missing CSRF (while still requiring signature verification in separate business tests).
- **Adjacent negative:** changing method/path or hitting admin routes is still blocked by CSRF.
- **Protected positive:** admin requests with right principal and valid CSRF token succeed.
- **Unauthorized negative:** without admin privileges, valid `csrf()` still fails authorization.
- **Controller assertions:** invalid-signature webhook tests never invoke the service; CSRF-rejected tests never touch the controller.

The `@WebMvcTest` example below is a **probe for CSRF/authorization scope** using a test controller returning 204. A probe controller does not replace HMAC verification tests on the real `AcmeWebhookController`.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.servlet.util.matcher.MvcRequestMatcher;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.servlet.handler.HandlerMappingIntrospector;

import static org.springframework.security.config.Customizer.withDefaults;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@WebMvcTest(controllers = EndpointExceptionMvcTest.ProbeController.class)
@AutoConfigureMockMvc(addFilters = true)
@Import(EndpointSecurityConfig.class)
class EndpointExceptionMvcTest {
    @Autowired MockMvc mvc;

    @Test
    void exactWebhookPostCanPassCsrfFilterWithoutToken() throws Exception {
        mvc.perform(post("/integrations/acme/events"))
            .andExpect(status().isNoContent());
    }

    @Test
    void nearbyPathStillNeedsCsrf() throws Exception {
        mvc.perform(post("/integrations/acme/events/extra")
                .with(user("alice").roles("ADMIN")))
            .andExpect(status().isForbidden());
    }

    @Test
    void putToWebhookPathStillNeedsCsrf() throws Exception {
        mvc.perform(put("/integrations/acme/events")
                .with(user("alice").roles("ADMIN")))
            .andExpect(status().isForbidden());
    }

    @Test
    void adminPostWithoutCsrfIsForbidden() throws Exception {
        mvc.perform(post("/admin/settings")
                .with(user("alice").roles("ADMIN")))
            .andExpect(status().isForbidden());
    }

    @Test
    void adminPostWithCsrfAndRoleIsAllowed() throws Exception {
        mvc.perform(post("/admin/settings")
                .with(user("alice").roles("ADMIN")).with(csrf()))
            .andExpect(status().isNoContent());
    }

    @Test
    void validCsrfDoesNotGrantAdminRole() throws Exception {
        mvc.perform(post("/admin/settings")
                .with(user("bob").roles("USER")).with(csrf()))
            .andExpect(status().isForbidden());
    }

    @RestController
    static class ProbeController {
        @PostMapping("/integrations/acme/events")
        org.springframework.http.ResponseEntity<Void> webhook() {
            return org.springframework.http.ResponseEntity.noContent().build();
        }

        @PostMapping("/admin/settings")
        org.springframework.http.ResponseEntity<Void> admin() {
            return org.springframework.http.ResponseEntity.noContent().build();
        }
    }
}
```

Test dependencies require `spring-boot-starter-test` and `spring-security-test` in test scope, plus `spring-boot-starter-web` and `spring-boot-starter-security` for the app. To test independently of other production code, place `EndpointSecurityConfig` in `@TestConfiguration` or import production config with matching dependencies.

Never set `addFilters = false`, which renders CSRF assertions meaningless. Add dedicated `AcmeWebhookController` tests: missing/wrong/expired signature → 401 with **zero calls to `commands`**; valid → 204 processed once; replayed processed event → zero second side effect.

### Matcher Matrix Tests to Prevent Accidental Scope Creep

| Test ID | Method + Effective Path | Principal | CSRF Token | Expected Outcome |
| --- | --- | --- | --- | --- |
| POLICY-001 | `POST /integrations/acme/events` | Anonymous | No | Passes `CsrfFilter`; enters HMAC verification |
| POLICY-002 | `PUT /integrations/acme/events` | Authenticated | No | 403 CSRF before controller |
| POLICY-003 | `POST /integrations/acme/events/extra` | Authenticated | No | 403 CSRF before controller |
| POLICY-004 | `POST /integrations/acme/events-old` | Authenticated | No | 403 CSRF before controller |
| POLICY-005 | `POST /admin/settings` | Role ADMIN | No | 403 CSRF |
| POLICY-006 | `POST /admin/settings` | Role ADMIN | Yes | Handled by controller |
| POLICY-007 | `POST /admin/settings` | Role USER | Yes | 403 authorization |
| POLICY-008 | `POST /integrations/acme/events` | Anonymous | No | Bad HMAC → 401 from verifier |
| POLICY-009 | `POST /integrations/acme/events` | Anonymous | No | Valid HMAC replay → denied / no repeat side effect |
| POLICY-010 | `GET /integrations/acme/events` | Anonymous | No | Not exempted from authz since rule covers POST only |

For `//`, `%2F`, `;`, dot segments, and case variations, confirm how the container and `StrictHttpFirewall` normalize them before evaluating matchers. Never expect a "right" 403 if the request never reached `CsrfFilter`.

## 10. CORS Exceptions: Scope to Resource and Origin, Never Turn into "Public API"

CORS is a mechanism **browsers** evaluate from response headers to decide whether JavaScript on another origin can read responses. A server-to-server webhook **does not need CORS**; adding `Access-Control-Allow-Origin: *` to a webhook adds zero HMAC security. Conversely, a browser API endpoint may need a specific origin while keeping authentication and authorization independent.

Suppose a frontend at `https://reports.example.com` is permitted to call `GET /api/reports/**`. On Servlet, register a `CorsConfigurationSource` and enable `http.cors(withDefaults())` on that chain:

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration(proxyBeanMethods = false)
class ReportsCorsConfig {
    @Bean
    UrlBasedCorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://reports.example.com"));
        cors.setAllowedMethods(List.of("GET"));
        cors.setAllowedHeaders(List.of("Authorization", "Content-Type"));
        cors.setAllowCredentials(false);
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/reports/**", cors);
        return source;
    }
}

// In the SecurityFilterChain of an API requiring CORS:
// http.cors(org.springframework.security.config.Customizer.withDefaults());
```

This config is **specifically for the browser report API**; do not apply it to the earlier webhook. With multiple `CorsConfigurationSource`s, multiple filter chains, or global MVC CORS mappings, specify the exact source used by Spring Security and verify routes. Behind a proxy, test the actual URI after rewrites; if the gateway emits CORS headers, the gateway is the source of truth rather than Java config.

`allowCredentials(false)` suits examples not using cross-origin cookies. If browsers genuinely require credentials, allow only explicit origins, evaluate `SameSite=None; Secure` and session/CSRF, and never pair wildcard origins with credentials. Browser JS may send preflights without **session cookies**, so CORS must run before authentication. Permitting preflight does not authorize actual API access.

**Minimum test set for a CORS exception:**

```java
// Application with http.cors(withDefaults()) enabled using the source above.
mvc.perform(options("/api/reports/summary")
        .header("Origin", "https://reports.example.com")
        .header("Access-Control-Request-Method", "GET"))
    .andExpect(status().isOk())
    .andExpect(header().string("Access-Control-Allow-Origin",
                               "https://reports.example.com"));

mvc.perform(options("/api/reports/summary")
        .header("Origin", "https://untrusted.example.com")
        .header("Access-Control-Request-Method", "GET"))
    .andExpect(status().isForbidden());

mvc.perform(options("/api/private/admin")
        .header("Origin", "https://reports.example.com")
        .header("Access-Control-Request-Method", "POST"))
    .andExpect(status().isForbidden());
```

These are **illustrative assertions inside a `MockMvc` test importing `options`, `header`, and `status`**. Getting 403 assumes the CORS filter rejects unconfigured requests as described; if ingress answers `OPTIONS` instead of the app, test at ingress. Add actual `GET` requests carrying `Origin` + Bearer/credentials confirming authentication remains enforced. Browser `fetch` tests also matter because `MockMvc` does not enforce browser response-read blocking.

Review triggers: adding an SPA domain, changing HTTPS ports, adding vanity domains, multi-tenant subdomains, switching BFF from same-origin to cross-origin, proxies adding/overwriting `Vary: Origin`, changing credentials mode, or adding caches/CDNs. Any of these can turn a previously harmless origin into a receiver of cookies or sensitive data.

## 11. CSP, Frame Embedding, and Security Header Exceptions

Real-world case: report page `/embedded/reports/**` must render inside an iframe on portal `https://portal.example.com`, while other pages forbid framing. In Spring Security Servlet, use **two security chains** when zones separate cleanly.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

import static org.springframework.security.config.Customizer.withDefaults;

@Configuration(proxyBeanMethods = false)
class FramePolicyConfig {

    @Bean
    @Order(1)
    SecurityFilterChain embeddedReport(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/embedded/reports/**")
            .authorizeHttpRequests(auth ->
                auth.anyRequest().hasRole("REPORT_VIEWER"))
            .headers(headers -> headers
                .frameOptions(frame -> frame.disable())
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "default-src 'self'; object-src 'none'; " +
                        "base-uri 'self'; " +
                        "frame-ancestors https://portal.example.com"
                    )
                )
            );
        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain mainSite(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth ->
                auth.anyRequest().authenticated())
            .formLogin(withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "default-src 'self'; object-src 'none'; " +
                        "base-uri 'self'; frame-ancestors 'none'"
                    )
                )
            );
        return http.build();
    }
}
```

This is an **alternative config for report embedding** — do not merge verbatim with `EndpointSecurityConfig` from section 8 because it introduces competing chains and a different login policy. When combining patterns into one app, rebuild `@Order` and permission tables across **all** paths.

Why are additional checks still needed beyond `frame-ancestors`?

- Spring Security sends `X-Frame-Options: DENY` by default. Cross-origin embedding requires disabling that header **only in the embedded scope** while enforcing `Content-Security-Policy: frame-ancestors ...`. Older browsers vary in CSP support; test against browser support targets.
- `frame-ancestors` on the **embedded page's response** differs from `frame-src` or `child-src` on the parent page. The parent page's CSP might also block framing; verify both sides.
- Users must authenticate validly into the report. Cross-site iframes with cookies face `SameSite` and third-party cookie restrictions; changing cookies for iframes requires reviewing CSRF, fixation, and session expiry.
- Never loosen `script-src` to `'unsafe-inline'` or `*` when an iframe breaks. For legacy scripts, use nonces/hashes and `Content-Security-Policy-Report-Only` to collect violations before enforcing.
- `headers()` runs inside the security chain. Error pages, redirects, proxy-returned responses, or static responses bypassing the chain may carry different headers. Inspect headers on **200, 302, 401, 403, and error routes**.

Other headers like `X-Content-Type-Options`, `Referrer-Policy`, `Cache-Control`, and `Permissions-Policy` need clear writer/response ownership to avoid conflicting values from proxy and app. Never create an exception by disabling **all** of `http.headers()` when only one page needs a `frame-ancestors` change.

### HSTS: Counterexample to "Per-Endpoint Exceptions"

Suppose `https://app.example.com/private` needs HSTS while `https://app.example.com/legacy` must run over HTTP. Once browsers receive `Strict-Transport-Security` from that host, HSTS covers **the entire host**; `/legacy` cannot opt out via MVC rules or security matchers. `includeSubDomains` and `preload` widen scope further. Valid solutions include migrating legacy to HTTPS, moving it to a separate assessed host, or revising the migration plan; "`hsts().disable()` on `/legacy`" inside a chain does not clear HSTS cached by browsers for that host.

**CSP/HSTS review triggers:** changing CDNs/hosts, frontend builds adding new scripts/styles, changing OIDC login redirects, adding sandboxed iframes, enabling preload, changing certificates/TLS termination, adding third-party portals, or changing error-page serving. Any of these can exceed the original endpoint boundary.

## 12. HTTP Firewall and Exceptions That Cannot Fit Inside One Request Matcher

On Servlet, `StrictHttpFirewall` runs in `FilterChainProxy` **before** `SecurityFilterChain` selection. It rejects disallowed methods, unnormalized URLs, semicolons, encoded slashes/backslashes, and certain anomalous headers/parameters with `RequestRejectedException`.

If a legacy endpoint requires `;` matrix variables, `StrictHttpFirewall#setAllowSemicolon(true)` relaxes firewall behavior across the **entire firewall instance**, typically every request entering `FilterChainProxy`. Putting `securityMatcher("/legacy/**")` or `csrf.ignoringRequestMatchers(...)` does not contain that impact. The snippet below **must be evaluated before deciding**, not enabled casually:

```java
// The following config applies to the entire StrictHttpFirewall instance,
// NOT only to /legacy/**:
StrictHttpFirewall firewall = new StrictHttpFirewall();
firewall.setAllowSemicolon(true);
web.httpFirewall(firewall);
```

Safer alternatives are fixing the legacy URL contract, escaping data in validated query/body fields, or isolating the route onto a separate boundary with its own firewall/ingress after threat modeling. If global relaxation is forced, the exception record must state **blast radius = entire application** and include regression tests proving no authorization bypass arises from matcher vs container path interpretation differences.

`HttpStatusRequestRejectedHandler` can customize the response for `RequestRejectedException` (e.g., 400), yet **does not grant exceptions** for firewall-rejected requests. Standard MVC `@ControllerAdvice` cannot catch exceptions ahead of `DispatcherServlet`; instrument/log at the proper layer.

Another note: `web.ignoring().requestMatchers(...)` creates an empty chain bypassing Spring Security protections, stripping authentication, CSRF, and header writers on that route. The firewall may still run if entering `FilterChainProxy`, yet never use `web.ignoring` as a shortcut to allowlist public endpoints. For public resources, prefer `permitAll` while verifying remaining protection layers.

## 13. Session, Cookie, and Credential Exceptions

Changing client authentication can invalidate a previously sound CSRF exemption. Consider `POST /api/orders`:

| Stage | Client / Credential | Risk and Decision |
| --- | --- | --- |
| Initial | Mobile app sends Bearer token in `Authorization`; server rejects cookies/sessions on route | Eligible to evaluate CSRF exemption after confirming no auto-sent credentials |
| After adding SPA | Browser sends Bearer token in header from JS, yet app also enables cookie-based form login | Must check whether the route accepts session cookies; if so, re-evaluate CSRF |
| After moving to BFF | SPA uses same-origin session cookie; backend mutates state | CSRF required by default, even though the route is still `/api/orders` |
| When changing OAuth/OIDC | Gateway converts ID token, session, or Bearer into an app principal | Re-evaluate trust boundary, session fixation, `SameSite`, logout/revocation, and real CSRF |

Points never to conflate:

- `SessionCreationPolicy.STATELESS` on a Servlet security chain means **Spring Security does not read or save `SecurityContext` in `HttpSession`**; it does not stop every controller, filter, framework, or proxy from creating sessions/cookies.
- `CookieCsrfTokenRepository` stores CSRF tokens; it does not exempt CSRF. For SPAs, check deferred tokens, XOR/BREACH masking, and post-login/logout token refreshes per Spring Security version; never add a bypass simply because the frontend has not fetched a token yet.
- `SameSite=Lax` or `Strict` narrows cross-site cookie sending, yet still requires analyzing same-site subdomains, HTTP methods, OAuth redirects, and CSRF requirements. `SameSite=None; Secure` broadens cross-site sending and demands stricter review.
- `Secure`, `HttpOnly`, `Domain`, and `Path` belong to whoever emits the cookie; multiple layers (Servlet container, Spring Session, custom responses, remember-me, reverse proxy) can emit cookies concurrently.
- CSRF rejection never replaces object/tenant authorization. A principal with a valid cookie must still be blocked from modifying another tenant's resources.

**Whenever adding cookies or changing auth flows:** mark every related CSRF exception `review_required`, and re-run browser tests across login/logout, cross-site/cross-origin, session expiry, and `Origin`/`Referer` header variations per policy.

## 14. Reactive: Same Policy Equivalence Using Separate APIs

WebFlux uses `ServerHttpSecurity`, `SecurityWebFilterChain`, and `ServerWebExchangeMatcher`; never directly use `HttpSecurity`, `MvcRequestMatcher`, Servlet `CsrfFilter`, or `WebSecurityCustomizer`.

In Reactive, to exempt one webhook from CSRF **while keeping default CSRF for all other unsafe methods**, combine the default matcher with the negation of the exact webhook path/method:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.csrf.CsrfWebFilter;
import org.springframework.security.web.server.util.matcher.AndServerWebExchangeMatcher;
import org.springframework.security.web.server.util.matcher.NegatedServerWebExchangeMatcher;
import org.springframework.security.web.server.util.matcher.PathPatternParserServerWebExchangeMatcher;
import org.springframework.security.web.server.util.matcher.ServerWebExchangeMatcher;

import static org.springframework.security.config.Customizer.withDefaults;

@Configuration(proxyBeanMethods = false)
@EnableWebFluxSecurity
class ReactiveEndpointSecurityConfig {
    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        ServerWebExchangeMatcher webhookPost =
            new PathPatternParserServerWebExchangeMatcher(
                "/integrations/acme/events", HttpMethod.POST);

        ServerWebExchangeMatcher csrfRequired =
            new AndServerWebExchangeMatcher(
                CsrfWebFilter.DEFAULT_CSRF_MATCHER,
                new NegatedServerWebExchangeMatcher(webhookPost)
            );

        return http
            .csrf(csrf -> csrf
                .requireCsrfProtectionMatcher(csrfRequired)
            )
            .authorizeExchange(auth -> auth
                .matchers(webhookPost).permitAll()
                .pathMatchers("/admin/**").hasRole("ADMIN")
                .anyExchange().authenticated()
            )
            .httpBasic(withDefaults())
            .build();
    }
}
```

**Why use AND?** Configuring only a negated webhook matcher would accidentally require CSRF tokens on every GET/HEAD/OPTIONS request. `CsrfWebFilter.DEFAULT_CSRF_MATCHER` preserves unsafe-method protection while `NegatedServerWebExchangeMatcher` excludes only the approved webhook. When upgrading Spring Security versions, re-check the default matcher and `OPTIONS`/`TRACE` behavior.

In WebFlux, the webhook controller must still verify HMAC before side effects just like Servlet; reading the raw body uses a `DataBuffer` stream that must be bounded in size without duplicate subscriptions/buffering or blocking the event loop on unsuitable I/O. Valid HMAC never replaces object-level authorization or idempotency.

**Example assertions with `WebTestClient` bound to the WebFlux app and `spring-security-test`:**

```java
// Webhook probe controller: POST routes validly without requiring CSRF.
webTestClient.post().uri("/integrations/acme/events")
    .exchange()
    .expectStatus().isNoContent();

// Admin route still requires CSRF even when principal has ROLE_ADMIN.
webTestClient.mutateWith(mockUser("alice").roles("ADMIN"))
    .post().uri("/admin/settings")
    .exchange()
    .expectStatus().isForbidden();

// With CSRF token and right role, the admin controller is reached.
webTestClient.mutateWith(mockUser("alice").roles("ADMIN"))
    .mutateWith(csrf())
    .post().uri("/admin/settings")
    .exchange()
    .expectStatus().isNoContent();
```

These are illustrative test-body snippets requiring `SecurityMockServerConfigurers.mockUser`, `SecurityMockServerConfigurers.csrf`, Spring Security-wired `WebTestClient`, and the probe controller. Production tests must add adjacent method/path cases and signature checks. WebFlux does not auto-inherit Servlet exceptions; when migrating, maintain parallel inventories and test against the same requirements matrix.

## 15. Moving from One Chain to Multiple Chains

A common refactor splits API and UI into two `SecurityFilterChain`s. Bugs can slip in even when a single CSRF matcher looks fine: the first chain grabs `/api/**` without the webhook exception, a catch-all chain is omitted, or Spring Security-provided endpoints (`/login`, `/logout`) stop working because their URLs fall outside the chain's scope.

Example layering:

```text
1. @Order(1): /integrations/**  => machine callbacks, HMAC, no user session
2. @Order(2): /api/**           => bearer authentication, object authorization
3. @Order(3): catch-all         => browser session, CSRF, form/OIDC login
```

Mandatory review checklist:

- Each request hits only the **first matching chain**; later chains never add filters afterward. Each chain must declare its own complete policies and providers.
- `securityMatcher(...)` controls **whether the chain applies**, while `requestMatchers(...)` inside authorization controls access **within that chain**. Never conflate both meanings of "matcher".
- Changing `@Order` can flip an endpoint from form login to Bearer auth or drop CSRF/headers. Tests must verify chain selection via observable behavior and test tracing.
- Every ingress path must fall under at least one protective chain or be explicitly and documentedly excluded; a catch-all chain prevents gaps on new routes.
- Security-filter-generated endpoints like login/logout must live inside a matching-scope chain. Exempting a route from CSRF does not auto-create a controller/handler.
- Inspect `ERROR`, `FORWARD`, `ASYNC` dispatches and custom Servlet registrations separately whenever servlet mappings or dispatcher types change.

When an organization runs both Servlet and WebFlux services, never copy `HttpSecurity` into WebFlux or vice versa. Translate the **exception contract** into the matching framework's matchers and prove parity with tests.

## 16. Events That Mandate Reviewing Exceptions

Every exception was approved for "the architecture at approval time". You need two triggers: **periodic expiry** and **immediate triggers when underlying conditions shift**. A 90-day calendar alone is insufficient if ingress changed yesterday.

| Change Category | Examples | Risk to Exception | Evidence to Re-Gather |
| --- | --- | --- | --- |
| Public route / API version | `/v1/webhook` → `/v2/webhook`, added alias routes | Old matcher misses or broad rule leaks onto new route | External → internal mapping, methods, versions, route owner |
| Gateway, ingress, CDN | Strip prefix, path rewrite, added WAF, moved TLS termination | URL, `Host`, protocol, and app status/headers shift | Gateway config, ingress traces, raw request tests |
| Servlet/WebFlux migration | MVC → WebFlux or moving endpoints across services | `RequestMatcher`/`ServerWebExchangeMatcher`, CSRF repository, and ordering change | Security chain inventory and parity tests across both stacks |
| Security framework upgrade | Spring Security 6.x → 7.x, switching matcher classes | Path/method matching, filter order, default headers/CSRF behavior shift | Migration guide, before/after tests, dependency versions |
| Authentication/SSO/BFF | Adding cookie sessions, form login, OIDC, resource server | Browsers may auto-send credentials to previously machine-only routes | Browser flows, cookie jar, session creation tests |
| CORS / client origins | SPA changes domain/port/scheme, embedded app added | Origin allowlist stale; cross-origin credentials change | Preflights, actual responses, browser security console |
| Cookie strategy | Adding Spring Session, `SameSite=None`, changing `Domain`/`Path` | CSRF/session or cookie scope widens | `Set-Cookie` on login, refresh, logout, errors |
| CSP, scripts, iframes | New portal iframe, new CDN scripts, Report-Only → enforce | Broken frames, CSP bypass, or widened trust sources | CSP responses, violation reports, browser E2E |
| TLS/HSTS | Host change, `includeSubDomains`, preload, HTTPS redirects | Broad host-level HSTS impact; forwarded-scheme loops | Live HTTPS/HTTP, forwarded headers, host/subdomain tests |
| HTTP routing/methods | Adding `PATCH`/`DELETE`, matrix vars, encoded URLs | CSRF/firewall rules lag behind new methods/paths | Invalid/normalized request tests, firewall rejection logs |
| Caching / proxy headers | CDN caches 200/403 or alters header writers | Security headers, CORS `Vary`, or personalized responses break | Hop-by-hop response and cache-key checks |
| Deployment topology | Monolith → microservices, mesh, canary/blue-green | Split traffic runs divergent policies; direct-to-origin bypasses | Per-version/route tests, service-to-service authz |
| API ownership / tenant model | Team handoff, wildcard tenant hosts added | Resource scope or access level changes | Ownership rules, tenant tests, fresh approval |
| Detection / incidents | Sudden 403/400/signature-failure/CSP-violation spikes | Bot/attack or false positives masking real bugs | Audits by reason, safe samples, investigation |
| Endpoint lifecycle | Deprecated/removed, webhook partner changed | Orphaned exemptions persist and get reused on new routes | API catalog, route scans, retirement decisions |

**Key invariant:** keeping the same business endpoint name does not preserve the same security boundary. After any architectural change, re-verify **who sends requests, which credentials are trusted, the actual URL matched, which controls run, and what browsers observe**.

## 17. Impact Analysis on Architecture Changes: Before vs After

Suppose the system initially receives Acme webhooks at:

```text
Before:
  Internet -> hooks.example.com/v2/acme/events
           -> gateway strip/rewrite
           -> payments-service: POST /integrations/acme/events
  Credential: HMAC only
  CSRF exception: exact POST effective path
  Owner: payment-integrations
```

After a gateway consolidation, frontend puts the browser SPA on `app.example.com` and routes the webhook onto a new path inside the shared app:

```text
After (proposed):
  Internet -> app.example.com/api/external/acme/events
           -> gateway rewrite
           -> payments-service: POST /integrations/acme/events
  App session cookie added on app.example.com
  A new /api/external/** route shares ingress/auth filters
```

Never decide to toggle CSRF blindly from the host change alone. If **HMAC remains mandatory** and cookies never substitute for HMAC, keeping the CSRF exemption may still be valid. Yet you must check whether new code introduces a shortcut like "skip signature if session exists", whether the gateway strips signature headers, and whether the new route hits a different handler or authorization rule.

Comparison record:

| Item | Before | After | Decision |
| --- | --- | --- | --- |
| Public host/path | `hooks.example.com/v2/acme/events` | `app.example.com/api/external/acme/events` | Update inventory; confirm no unintended aliases |
| Effective application path | `/integrations/acme/events` | Must measure from real requests | Keep matcher only if effective path is unchanged |
| HTTP methods | `POST` | Gateway may expose `OPTIONS`/`PUT` | Reject out-of-contract methods; test explicitly |
| Trusted credential | HMAC sender | HMAC + session cookies may be present | Guarantee mandatory HMAC; sessions never bypass |
| CSRF exception | Exact `POST` | No fresh evidence yet | Hold in `review_required` until tests pass |
| CORS | Unneeded for machine sender | SPA might reach endpoint | CORS never replaces HMAC; if frontend calls it, review business logic |
| Ingress / WAF / firewall | Dedicated route | Shared ingress | Verify forwarding, path normalization, size limits, rule overlap |
| Metrics/alerts | By old route | Labels/route IDs changed | Update dashboards so events aren't lost |
| Rollback | Old route/gateway | Blue-green or revert rewrite | Rehearse rollback and compare policies across versions |

**Valid review outcomes** include "renew exception after updating evidence" or "narrow/retire exception". Never treat keeping the same line of Java code as "no change": the boundary shifted even if the matcher text stayed identical.

### Decision Tree for Architectural Reviews

```mermaid
flowchart TD
    A["Architecture or route changed"] --> B{"Is the exception still needed?"}
    B -- No --> R["Schedule retirement, remove rule + add test"]
    B -- Yes --> C{"Did scope/credential/client/owner change?"}
    C -- No --> D["Re-run regression + refresh evidence"]
    C -- Yes --> E["Re-threat-model + assess blast radius"]
    E --> F{"Can we meet baseline instead?"}
    F -- Yes --> G["Update client/config to remove exception"]
    F -- No --> H["Minimize scope + compensating controls + approval"]
    D --> I["Deploy behind gates"]
    G --> I
    H --> I
    I --> J["Live smoke test + monitor + update review date"]
```

## 18. Post-Change Review Workflow: From Ticket to Production

A workflow suited to sprints or change requests:

1. **Discover impacted exceptions.** Query exceptions whose routes, hosts, security chains, controls, cookies, session stores, trusted proxies, or clients touch the change. Do not grep Java files only — exceptions can live in Spring config, ingress, CDN, gateway, or Helm manifests.
2. **Compare reality against the record.** Update external URLs, effective routes, methods, auth mechanisms, session cookies, dispatchers/stacks, response headers, and decision sources. Confirm the exact filter chain applied.
3. **Re-run the threat model.** Check auto-sent credentials, preflight/CORS, CSRF, CSP framing, HSTS, normalized URLs, role/tenant authorization, caching, and side effects. Estimate impact beyond intended scope.
4. **Pick the smallest change.** Prefer bringing clients to baseline; otherwise build the narrowest matcher with verifiable compensating controls. Never use global disables to fix one route.
5. **Update tests alongside config.** Include positive valid-flow tests, negative tests on adjacent paths/methods/origins, bad-credential tests, browser/ingress tests, and empty-chain guards.
6. **Approve on concrete evidence.** Endpoint owner and reviewer sign off on scope and expiry; for host/proxy changes, the platform owner confirms the live route. Security reviews must inspect both rule diffs **and** test diffs.
7. **Roll out observably.** Canary where available, smoke-test valid and invalid requests, compare pre/post baseline metrics, and record release ID and rollback steps.
8. **Close the loop and maintain.** Update the exception registry, API docs, and review calendar; when retiring old rules, delete them and add regression tests preventing reintroduction.

**Acceptance criteria:** not merely "the build is green", but that the exception stays within approved scope, out-of-scope requests fail at the right layer, and legitimate traffic survives the infrastructure change.

### Mandatory Questions in Pull Requests

| Group | Review Questions |
| --- | --- |
| Scope | Is the matcher bounded to exact method/path/chain? Affected by `contextPath`, servlet mappings, path rewrites, casing, or trailing slashes? |
| Trust | Who issues credentials? Are sessions/cookies/remember-me present? Checked for backdoors via gateway identity forwarding? |
| Defense in depth | Do unexempted controls remain active? Any fallback chain? Service-layer owner authorization intact? |
| Error semantics | Are 400/401/403/404 attributed accurately? Do bodies/error pages leak secrets or drop headers? |
| Deployment | Are TLS/HSTS, CSP, CORS, cookies, and caching tested behind the proxy? Any cross-host/tenant impact? |
| Governance | Are exception ID, rationale, owner, expiry, test evidence, rollout, and rollback complete? |

If your repo supports policy-as-code checks, automatically flag exceptions lacking ID/owner/review date, overly broad path wildcards, or unreviewed `csrf().disable()` edits. Never treat linters as the sole approval gate: **whether CORS/CSRF is valid depends on live clients and credentials**, which static Java linters cannot infer.

## 19. Regression Testing Strategy After Architectural Changes

Never rely on one test layer alone. Match each layer to its concrete evidence:

| Layer | What It Verifies | Limitations |
| --- | --- | --- |
| Matcher/policy unit tests | Exact method/path, negative prefix/suffix, safe/unsafe methods, active exception enum | Blind to ingress and browser behavior |
| `MockMvc`/`WebTestClient` | Security filter chains, CSRF, authorization, CORS headers, CSP/security headers, mocked sessions | Does not fully model containers, proxies, or browsers |
| Embedded HTTP container | Encoded URLs, `Host`/context path, auth cookies, status + headers, body sizes, real `Set-Cookie` | Lacks CDN, WAF, and live ingress |
| Staging through gateway | Rewrites, WAF, forwarded headers, TLS termination, error responses, cache keys | May differ from production edge |
| Browser E2E | CORS enforcement, CSRF token lifecycle, iframes/CSP, `SameSite`/cookie rules, HSTS state | Affected by caches, extensions, browser versions; needs clean profiles |
| Production canary/synthetic | Allowed flows, bad-signature rejections, metrics/alerts, rollback readiness | Must control test data and avoid real side effects |

### Standardize a Matrix of Negative Cases

For a "CSRF-exempt POST webhook" exception, write at least:

1. Exact POST path, valid signature, fresh timestamp → succeeds once.
2. Exact POST path, missing/bad signature → 401/403 per contract; **zero side effects**.
3. Exact POST path, expired timestamp or replayed event → rejected or idempotently ignored per contract; zero repeat side effects.
4. `PUT`/`PATCH`/`DELETE` on the same path without CSRF → 403 once reaching `CsrfFilter`.
5. POST on prefix/suffix variant paths without CSRF → 403 under the default chain.
6. Admin POST with right role yet no CSRF → 403; with CSRF → passes filter and obeys role rules.
7. Admin POST with CSRF yet wrong role → 403 authorization.
8. Requests with semicolons/encoded slashes/dot-segments → blocked by `StrictHttpFirewall` or ingress per design; never routed into the webhook handler.
9. Requests via path aliases or gateway rewrites → match exact effective path; never drop into a different chain.
10. Requests carrying a session cookie on a shared host → never substitute for HMAC or service permissions.
11. CORS preflight from an unlisted origin → receives no authorizing headers; actual requests still require auth.
12. Webhook errors/redirects → response headers never accidentally loosen CSP/CORS; raw bodies never logged.

### Critical Assertion: Status Codes Alone Are Insufficient

To prove an unauthorized request never sneaks past the security chain, **combine**:

- HTTP status and response headers per contract.
- `MvcResult.getHandler()` / controller invocation counts, or mock service interaction checks.
- Logs carrying request correlation IDs and denial reasons emitted by **the right layer**.
- Zero side effects in databases or message queues.
- No unintended response cookies/tokens; no cross-origin data leaks.

For instance, a tokenless request returning 403 from business validation **does not prove `CsrfFilter` blocked it**. Before signing off, verify the registered chain, retry with user/role + `csrf()`, and inspect handler invocations.

## 20. Verifying Through Real HTTP, Proxies, and Browsers

Run the commands below only in authorized local/staging environments against test endpoints. Substitute real environment hostnames; commands are path/response probes rather than asserting identical status codes across every setup.

```bash
# Webhook contract: raw POST without CSRF token.
# Missing HMAC so illustrative handler must return 401.
curl -i --request POST \
  'https://hooks.example.com/v2/acme/events' \
  --header 'Content-Type: application/json' \
  --data-binary '{"eventId":"e-001","type":"payment.captured"}'

# Adding alias/prefix or changing HTTP method must not inherit the exception.
curl -i --request PUT \
  'https://hooks.example.com/v2/acme/events' \
  --header 'Content-Type: application/json' \
  --data-binary '{}'

# Test encoded path without client-side auto-normalization.
curl --path-as-is -i \
  'https://hooks.example.com/v2/acme%2Fevents'

# CORS preflight for a separate browser route; check status/ACAO/ACAM/Vary.
curl -i --request OPTIONS \
  'https://api.example.com/api/reports/summary' \
  --header 'Origin: https://reports.example.com' \
  --header 'Access-Control-Request-Method: GET'

# Negative check: unknown origin must not get CORS read access.
curl -i --request OPTIONS \
  'https://api.example.com/api/reports/summary' \
  --header 'Origin: https://untrusted.example.com' \
  --header 'Access-Control-Request-Method: GET'
```

Note: in a differently configured staging environment, `PUT` might be rejected with 405 by the gateway before reaching CSRF, or an encoded path might get 400 from the container before Spring. That proves **ingress protection**, not Spring CSRF behavior. Compare rejection sources and effective routing rather than mechanically tweaking expected status codes to make tests pass.

**In real browsers**, test flows `curl` cannot verify: cross-origin fetches with `credentials: "include"` where needed, `SameSite`/third-party cookie restrictions, CSP violation reports, iframes from allowed vs disallowed origins, and browser-cached HSTS. Test both a fresh cache-free profile and a profile that previously visited the domain, since HSTS/cookies/caches alter results.

### What to Measure at Each Hop

| Hop | What to Observe |
| --- | --- |
| Client → CDN/WAF | Scheme, `Host`, raw URI, method, `Origin`, `Content-Type`; secret-free request ID |
| CDN/WAF → gateway | Route ID, rewrite target, TLS termination, edge-generated responses |
| Gateway → app | Effective path, trusted forwarded headers, `servletPath`/`contextPath`, security chain |
| App security → handler | CSRF/authn/authz/filter decisions, rejection reasons, request-matcher results |
| App → gateway → client | Status, `Set-Cookie`, `Content-Security-Policy`, `Strict-Transport-Security`, CORS headers, cache directives |

Never write raw `Authorization`/`Cookie`, signatures, CSRF tokens, request bodies, or user-data-bearing queries into traces. For specific errors, reproduce with synthetic data and correlation IDs.

## 21. Telemetry: How to Know Exceptions Still Work Properly

Monitor **both directions**: valid requests falsely blocked and unauthorized requests slipping through. An aggregate 4xx dashboard is insufficient — when an exception widens accidentally, 403 rates drop while risk climbs.

| Signal | Meaning | Action |
| --- | --- | --- |
| `exception_match_count` by exception ID | Requests hitting exception scope | Abnormal spike → check clients, alias routes, and traffic shifts |
| `signature_invalid_count` / replay rejections | HMAC/timestamp/replay failures | Correlate with vendor deploys, clock skew, key rotation, and probing |
| `csrf_denied_count` by route template | Unsafe requests denied by CSRF | Separate token-lifecycle bugs from attacks |
| `cors_preflight_denied_count` | Cross-origin preflights denied | Check origin, method, headers, and gateway |
| `request_rejected_count` by reason group | Firewall blocking anomalous URLs/methods | Separate parser/proxy changes from suspicious traffic |
| `csp_violation_count` (sampled) | Browser CSP violations | Correlate with frontend releases, script sources, and frames |
| `security_header_missing_count` from probes | Responses missing required headers | Check chains, response owners, proxies, and error pages |
| `active_exception_aging` | Exceptions overdue for review or unowned | Trigger review; never treat expired as approved |
| `policy_route_mismatch_count` | Live external → internal mapping differs from record | Priority check for shifted security boundary |

Metric names are **illustrative suggestions**, not default Spring Security series. Micrometer Observations or security events help partially, yet tagging `exception_id` and HMAC outcomes requires instrumentation at the exact decision point.

Example **secret-free** audit event:

```json
{
  "timestamp": "2026-11-26T08:25:00Z",
  "request_id": "trace-42",
  "service": "payments-service",
  "route_id": "acme-webhook-v2",
  "exception_id": "SEC-EX-014",
  "control": "csrf",
  "event": "webhook.signature_rejected",
  "decision": "deny",
  "reason_class": "invalid_signature",
  "deployment": "release-2026-11-26"
}
```

Never confuse **matcher matched** with **request accepted**. A request matching a CSRF exception can still be denied by HMAC or authorization. If instrumenting inside `RequestMatcher.matches()`, avoid counting multiple times since CSRF and authorization may both invoke the matcher; prefer emitting events at the actual decision point linked via trace ID.

Never use raw paths containing user/tenant IDs, signatures, cookies, tokens, sensitive queries, or client event IDs as metric labels. Use route templates and a small label set: `exception_id`, `control`, `decision`, `reason_class`, and version. CSP reports can be incomplete, spoofed, or sensitive — bound size, rate-limit, and sample them.

A request hitting an unexpected endpoint after a rewrite and returning HTTP 200 does not mean things are healthy. To catch silent over-permissiveness, run safe synthetic probes confirming unlisted origins get no CORS access, admin POSTs still require CSRF, malformed URLs fail the firewall, and non-embedded pages keep frame restrictions.

## 22. Incident Handling and Tracing Per-Endpoint Exceptions

During an incident, identify which layer emitted the behavior before changing security config. Never disable filters globally to fix an uninvestigated 403.

```mermaid
flowchart TD
    A["Behavior changed after release"] --> B["Identify trace ID and route"]
    B --> C{"Where did response originate?"}
    C -- Proxy/WAF/container --> D["Compare gateway rewrite, TLS, and raw URI"]
    C -- Spring Security --> E["Compare chain, CSRF, authn/authz, firewall"]
    C -- Controller/service --> F["Compare HMAC, data permissions, handler"]
    D --> G["Reconcile against exception registry"]
    E --> G
    F --> G
    G --> H{"Unintended protection loosening?"}
    H -- Yes --> I["Narrow scope, lock route, or rollback"]
    H -- No --> J["Fix at true layer and re-test"]
    I --> K["Negative/positive tests, canary, update review"]
    J --> K
```

| Symptom | What to Check | What Not to Do Immediately |
| --- | --- | --- |
| Webhook 204 → 403 | Did gateway change effective path? Did CSRF chain/matcher change? | Disable CSRF across the entire API |
| Webhook returns 401 | Raw body, timestamp, signature, key rotation, clock skew | Bypass HMAC verification |
| SPA POST returns 403 | CSRF token lifecycle, session cookies, authentication, `Origin` | Exempt `/api/**` just to get UI working |
| `OPTIONS` preflight gets 403 | CORS before authentication; right origin/method/headers? | Set `permitAll("/**")` across all routes |
| Iframe blocked by browser | CSP `frame-ancestors`, XFO, parent policy, `SameSite` | Turn off CSP/XFO site-wide |
| Firewall rejections spike | Encoding, semicolons, path normalization, container | Relax `StrictHttpFirewall` without blast-radius review |
| 404/405 instead of 403 | Route mapping, proxy response, `servletPath`, chain match | Change test expectations just to "pass" |
| Cross-tenant data leak | Object authorization, trusted identity headers, caching | Trust CSRF/CORS to replace authorization |

If an exception is suspected of widening beyond scope, consider rolling back the rule, temporarily blocking the route at ingress, or enforcing stricter auth per incident authority. Afterward, prove bad requests are blocked **and** valid clients recover. Removing a rule does not undo prior side effects; investigate and remediate affected data.

Every initial runbook must answer: which endpoint and exception ID? Which layer emitted the response? What changed in the latest deploy (client, auth, route, proxy, framework, CSP/CORS)? Is the control scoped to request, chain, host, or entire firewall? What is the smallest fix, rollback, and verification test? Who updates the review?

## 23. Anti-Patterns That Quietly Erode Security

### A. "All REST APIs Need No CSRF"

```java
// Overly broad if /api/** still accepts browser session cookies:
http.csrf(csrf -> csrf.ignoringRequestMatchers("/api/**"));
```

`/api/**` may have accepted only Bearer tokens initially, then gained cookies when an SPA/BFF was added later. Verify real credentials, enforce custom-header tokens or retain CSRF. Wildcards never prove exception bounds.

### B. "Once CSRF Is Skipped, HMAC Isn't Needed"

Lacking a CSRF token is simply a property of machine-to-machine webhooks. With `permitAll` and zero HMAC/mTLS in the controller, anyone on the internet can trigger side effects. Always verify signatures, timestamps, replay protection, and idempotency before business processing.

### C. "CORS Allowed Origin Means Authorization"

CORS only governs whether browser JS can read cross-origin responses. Different users on the same origin still need authentication, authorization, and object-level ownership; curl and server-to-server callers ignore browser CORS completely.

### D. "Disabling HSTS in a Legacy Chain Is Enough"

Once browsers cache HSTS for a host, every path on that host is affected; proxies/CDNs may also emit HSTS. Design at the host, TLS, and endpoint-migration levels.

### E. "Moving Legacy to Its Own Security Chain Isolates the Firewall"

`FilterChainProxy` runs `HttpFirewall` before selecting a `SecurityFilterChain`. Enabling `setAllowSemicolon(true)` on a shared firewall relaxes it application-wide, not just on one path.

### F. "A 403 Response Proves CSRF Is Active"

An HTTP 403 can come from CORS, authorization, HMAC, WAF, proxies, or business validation. Tests must prove the rejection source and that endpoints/services are not invoked when CSRF should block.

### G. "Once Approved, No Review Needed Until Expiry"

Adding an API version, changing ingress rewrites, swapping SSO/cookies, or migrating Servlet to WebFlux alters boundaries. Re-review immediately because prior approval conditions may no longer hold.

### H. "Skip Security Filters so Static/Public Endpoints Run Faster"

`web.ignoring` drops header writers, authentication, CSRF, and other security filters. For public resources, prefer `permitAll` while checking shared defenses; for CDN-served content, enforce a separate edge baseline.

## 24. Post-Review Decision Record

Keep records concise, highlighting the change, evidence, and accountable owners. This is an **illustrative** template, not a real approval record:

```text
Exception ID: SEC-EX-014
Trigger: Gateway route rewrite, release ABC
Decision: RENEW_WITH_CHANGE
Owner: payment-integrations
Scope:
  Public  POST hooks.example.com/v3/acme/events
  Private POST /integrations/acme/events
Controls:
  CSRF: ignored only on exact private POST
  HMAC: required on every callback, raw body + timestamp verified
  Authentication: session cookie never substitutes HMAC
  Authorization: service permission checked before side effect
Evidence:
  policy-matcher tests: PASS
  signature/replay tests: PASS
  ingress mapping: VERIFIED
  browser cookie test: VERIFIED
  unauthorized negative probe: PASS
  rollback dry run: VERIFIED
Reviewer: appsec-owner
Next review: [date defined by exception policy]
```

Review outcomes can be `RENEW`, `RENEW_WITH_CHANGE`, `REDUCE_SCOPE`, `REJECT`, `SUSPEND`, or `RETIRE`. Emergency exceptions still require an approver, temporary mitigations, a short expiry, and a rollback plan. On retirement, remove both the matcher and registry entry, and add a regression test proving the endpoint no longer inherits the old bypass.

## 25. Pre- and Post-Release Checklists

### Before Approval

- [ ] Exception ID, service name, endpoint owner, reviewer, and review date recorded.
- [ ] External URL, effective path, method, client type, credentials, and environment documented.
- [ ] **Relaxed control** identified alongside all controls that must remain enforced.
- [ ] Compensating controls have an owner and tests that fail if those controls are removed.
- [ ] Scope does not spill across chains, hosts, or firewalls unexpectedly.
- [ ] Ingress/TLS/forwarded headers, sessions/cookies, CORS/CSP/HSTS, and route owners checked.
- [ ] Option to fix the client to meet baseline explored, or technical blocker documented.

### In CI and Staging

- [ ] Positive tests for valid flows and negative boundary tests on adjacent variants pass.
- [ ] Matcher tested across methods, paths, trailing slashes, casing, aliases, and versions.
- [ ] Security chains registered in the right order with a fallback chain.
- [ ] 400/401/403/404 attributed to true sources; status codes alone not treated as proof.
- [ ] HMAC/mTLS, authorization, and idempotency verified prior to side effects.
- [ ] Browser tests cover CORS, CSP/framing, and `SameSite`/sessions where applicable.
- [ ] Real HTTP tests through ingress confirm raw URIs and effective application paths.
- [ ] Headers/cookies on errors/redirects, HTTPS/HSTS, and caching still meet baseline.

### In Production Operations

- [ ] Monitoring and synthetic probes distinguish routes, exception IDs, and outcomes.
- [ ] Metrics/logs leak zero secrets, tokens, cookies, or user data.
- [ ] Canaries reject out-of-scope requests without breaking valid clients.
- [ ] Registry tracks version, evidence, reviewer, expiry, and rollback steps.
- [ ] Relevant route/client/auth/proxy/framework changes automatically trigger reviews.
- [ ] Unneeded exceptions have retirement plans and tests blocking reintroduction.

## 26. Practice Exercise: Migrating Ingress Without Policy Drift

**Context:** A Spring MVC app uses session cookies for `/admin/**` and HMAC for `POST /integrations/acme/events`. Platform is moving the public webhook to `https://app.example.com/api/partners/acme/events`. Simultaneously, frontend wants to embed `/embedded/reports/summary` inside an iframe from `https://portal.example.com`. Someone suggests turning off CSP and CSRF app-wide to "cut down 403s".

**Tasks:**

1. Author exception records `SEC-EX-014` for the webhook and `SEC-EX-015` for frame embedding, specifying separate scopes without shared wildcards.
2. Prove the webhook request after gateway rewrite hits the expected effective path. Write tests for exact POST, suffix POST, PUT on the same path, missing/bad HMAC, and replays.
3. Configure `frame-ancestors https://portal.example.com` solely for the embedded report page while keeping framing restricted on all other routes.
4. Verify `SameSite`, `Secure`, CSRF, and authentication when the report is embedded cross-site; explain the risks of switching cookies to `SameSite=None`.
5. Identify whether app or gateway emits HSTS, its host scope, and how to test it in a browser.
6. Build a 10–15 request matrix run against both `MockMvc` and staging ingress, recording which layer emits 400/401/403/404 for each request.
7. Design telemetry for invalid signatures/replays, out-of-scope CSRF denials, CSP violations, and route mismatches; assign owners and review triggers.
8. Design independent rollbacks for the gateway rewrite and CSP framing policy, stating how each proves baseline restoration.

**Completion criteria:** a reviewer can inspect the exception records and test evidence to confirm only the approved boundary was relaxed, HMAC/authorization stayed intact, browsers remain protected, and no route fell outside security chains after the ingress change.

### Self-Check Questions

1. **Why doesn't `permitAll` waive CSRF?** Authorization and CSRF are separate decisions and filters.
2. **Why can exempting CSRF on `/api/**` be dangerous?** APIs can receive browser session cookies, especially once an SPA/BFF is added.
3. **Can HSTS be exempted solely for `/legacy` on the same host?** No, per browser HSTS caching; adjust at host/TLS level.
4. **Why doesn't a separate security chain isolate `StrictHttpFirewall`?** Because the firewall runs ahead of chain selection in `FilterChainProxy`.
5. **Does a 200 preflight prove browsers are authorized to read data?** No; actual requests still go through authn/authz and data-ownership checks.
6. **Is a review needed if only proxy rewrites change while Java code stays untouched?** Yes; effective paths, clients, cookies, and auth trust boundaries can all change.
7. **What tests are mandatory for a webhook exception?** Exact POST + valid HMAC works; invalid signature/replay has zero side effects; other methods/paths remain under baseline.
8. **What does HTTP 403 prove?** Only that the request was rejected; you must still identify which layer emitted the status.
9. **When should an exception be retired?** When the endpoint is decommissioned, the client meets baseline, or new architecture removes the need for a bypass.
10. **Who confirms a review is complete?** Governance owners/reviewers once risk assessment, evidence, review date, and rollback plan are in place.

## 27. References

- [Spring Security – Java Configuration, Multiple `HttpSecurity` and `securityMatcher`](https://docs.spring.io/spring-security/reference/servlet/configuration/java.html)
- [Spring Security – Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
- [Spring Security – Servlet CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html)
- [Spring Security – Servlet HTTP Security Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html)
- [Spring Security – Servlet HttpFirewall](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html)
- [Spring Security – WebFlux Security](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html)
- [Spring Security – Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html)
- [Spring Security – Reactive CORS](https://docs.spring.io/spring-security/reference/reactive/integrations/cors.html)
- [OWASP – CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Request_Forgery_Prevention_Cheat_Sheet.html)
- [OWASP – Content Security Policy Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Content_Security_Policy_Cheat_Sheet.html)

A per-endpoint exception is a **verifiable contract** binding route, client, control, owner, and environment. That contract can change even when Java code stays untouched. Managing it safely requires scoping at the right layer, testing both what is permitted and what must fail, monitoring production, and re-reviewing immediately whenever trust boundaries shift.
