# Independently Verified Webhooks and the Browser Boundary

> **Chapter:** CSRF Protection Scope  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser protection layers in Spring Security, from CSRF, CORS, security headers, CSP, and HSTS to the HTTP firewall and sessions across both Servlet and Reactive stacks.  
> **Topic:** Why webhooks can be exempted from CSRF tokens, the conditions that justify an exemption, and how to maintain a safe boundary against browser-originated requests.

## 1. Learning Objectives

By the end of this lesson, you will be able to:

1. Explain the difference between **browser-based CSRF** and **webhook requests sent by partner servers**.
2. Define a webhook contract covering method, route, sender verification, signed payload, timestamp, replay protection, and duplicate handling.
3. Configure CSRF exemptions for **exact POST and exact path** in Spring Security Servlet and WebFlux while keeping cookie-based browser APIs protected.
4. Verify HMAC over the **raw request body** in Servlet examples, and understand single-read body handling in Reactive streams.
5. Identify misconceptions regarding CORS, SameSite, Origin, IP allowlists, `permitAll`, session cookie fallback, and security chains.
6. Design tests proving valid webhooks are accepted, forged webhooks are rejected, and forms/browser APIs still undergo CSRF validation.

## 2. Two Threat Models to Keep Separate

**CSRF (Cross-Site Request Forgery)** occurs when an attacker-controlled page causes a **user's browser** to send a request to your application where the browser automatically attaches a session cookie or similar credential. If the request mutates state without verifying user intent, the application may execute an unauthorized action.

By contrast, a **webhook** is an HTTP endpoint designed for an **external server** to push events to your application server, such as payment success notifications, order status updates, or SaaS job outcomes. A standard webhook has no user login session and does not treat browser cookies as authentication proof. It must carry its **own verification mechanism**, such as an HMAC signature, asymmetric signature, mTLS, or an equivalent source-authenticating mechanism per the provider's contract.

| Criterion | Web Endpoint Using Session Cookies | Server-to-Server Webhook |
|---|---|---|
| Who initiates the request? | User's browser | Event provider's server |
| Primary credentials | Session cookie, JWT cookie, or auto-sent Basic auth | Payload signature, mTLS, or machine-to-machine credentials |
| Threat to counter | Attacker exploiting browser-auto-attached cookies | Source spoofing, payload tampering, replay, or duplicate event delivery |
| Primary defense for POST operations | CSRF token, authentication, and authorization | Request verification, replay protection, source binding, and business checks |
| Eligible for CSRF token exemption? | Usually **no** if browser auto-attaches credentials | **Yes**, once the machine-to-machine contract is implemented and verified |
| Role of CORS | Restricts cross-origin script reading/sending of certain requests | Does not authenticate the webhook-sending server |
| Role of SameSite cookies | Reduces some cross-site cookie inclusion paths | Not a webhook verification mechanism |

Exempting a webhook from CSRF **does not** mean the webhook is an "unsecured" endpoint. Signature verification, freshness, replay protection, event authorization, and business impact bounds form the barrier that replaces browser CSRF tokens.

### 2.1. Why Can a Malicious Page Still Call a Webhook URL?

Suppose an attacker's website auto-submits a form:

```html
<form method="POST" action="https://shop.example/integrations/payment-events">
  <input name="orderId" value="42">
  <input name="status" value="PAID">
</form>
<script>document.forms[0].submit();</script>
```

A browser can send the HTTP request depending on browser policies and the target. CORS is not a blanket filter blocking every cross-site form POST. However, if the server **verifies a valid signature over the actual body** before updating the order, the forged form submission is rejected. An attacker cannot forge a valid signature without knowing the key or having the provider's signing capability.

A CSRF-exempt webhook endpoint that only checks `orderId` and `status` from the request body has a critical spoofing vulnerability. **A CSRF exemption is safe only when webhook verification actually runs and has no shortcuts.**

### 2.2. Wrong Boundary: Sharing Endpoints Between Webhooks and Browser APIs

Example to avoid:

- `POST /api/payments/update` accepts both forms from an admin dashboard authenticated by session cookie and payment events from an external provider;
- `csrf.ignoringRequestMatchers("/api/payments/**")` is configured "so the webhook works";
- the controller accepts **either** a valid webhook signature **or** a logged-in user session.

Here, the same CSRF exemption covers the **cookie-authenticated branch**, creating a CSRF vulnerability. A cleaner design:

- `POST /integrations/payment-events`: webhook relying strictly on provider signatures/credentials;
- `POST /admin/payments/{id}/adjust`: admin operation using session cookies, **requiring a CSRF token** and admin privileges;
- the two endpoints can share a downstream business service if needed, but HTTP-boundary authentication must stay separate.

## 3. Webhook Verification Contract: What to Lock Down Before Configuring

Before writing `ignoringRequestMatchers`, document the partner contract:

| Component | Questions to Answer |
|---|---|
| Method and path | Strictly `POST /integrations/payment-events`, or other methods/routes as well? |
| Event source | Which providers/tenants are allowed to send? How are they identified? |
| Verification method | Shared-secret HMAC, public-key signature, mTLS, or another signing protocol? |
| Signed input | Raw body, timestamp, HTTP method, path, event ID, or a canonical string per sender docs? |
| Headers | Header names for signature, timestamp, key ID, event ID; Base64 or hex encoding? |
| Freshness | Allowed timestamp window; how is clock skew handled? |
| Replay protection | Event ID/nonce, persistent storage with unique constraint, retention period? |
| Duplicate handling | How should redelivered legitimate events be processed idempotently? |
| Business authorization | Does the event belong to the right tenant, order, merchant, and valid state? |
| Disallowed authentication | Browser session cookies, JWT cookies, or Basic fallback? |
| Response to provider | When to return 2xx vs. 4xx/5xx, and what are the sender's retry rules? |
| Operations | Key rotation, signature/replay error metrics, secret-free audit logs, upgrade testing? |

**There is no single HMAC standard across all webhooks.** Some services sign the raw body, some sign timestamp plus body, and some use asymmetric keys or structured header formats. In the examples below, we **define an illustrative contract** to explain the mechanics; in real integrations, always follow the provider's official protocol.

### 3.1. Illustrative Contract for This Lesson

Suppose the provider sends:

```http
POST /integrations/payment-events HTTP/1.1
Host: shop.example
Content-Type: application/json
X-Hook-Timestamp: 1795665600
X-Hook-Event-Id: evt_9c1
X-Hook-Signature: <Base64 HMAC-SHA256>

{"id":"evt_9c1","type":"payment.completed","orderId":"ord_42"}
```

Convention for this example:

```text
signedBytes = ASCII(X-Hook-Timestamp) || ASCII(".") || rawRequestBody
signature   = Base64(HMAC-SHA256(secret, signedBytes))
```

The server must:

1. Validate method, path, request size limits, and header schema.
2. Check that the timestamp is sufficiently fresh relative to server time—for example, no more than 5 minutes in the past and 1 minute in the future (thresholds are illustrative and depend on the sender).
3. Recompute HMAC over the **exact body bytes received**, without parsing JSON and re-serializing it.
4. Compare signature bytes in a timing-leak-resistant way, using the key provisioned for the right provider/tenant.
5. Only after signature validation passes, parse the event and check event ID, tenant, order, state, and replay protection.
6. Process idempotently, persisting the result durably before returning a success response.

A valid signature proves the request was produced by a party holding the corresponding secret/key and that the signed content was not altered. It **does not by itself prove** the business transaction is valid, does not stop replays on its own, and cannot save the system if the secret is leaked.

## 4. Request Processing Flow: CSRF Exemption First, Dedicated Verification Next

```mermaid
flowchart TD
    A["Incoming HTTP request"] --> B{"Matches exact POST webhook endpoint?"}
    B -- "No" --> C["Standard security chain: CSRF if unsafe method"]
    B -- "Yes" --> D["Skip CSRF token requirement for webhook request"]
    D --> E{"Are method, headers, and body size valid?"}
    E -- "No" --> X["Reject; no state changes"]
    E -- "Yes" --> F{"Is signature over raw body valid?"}
    F -- "No" --> X
    F -- "Yes" --> G{"Are timestamp and replay rules valid?"}
    G -- "No" --> X
    G -- "Yes" --> H{"Does event match valid tenant/order and permissions?"}
    H -- "No" --> X
    H -- "Yes" --> I["Persist and process idempotently"]
    I --> J["Return status code per retry contract"]
```

This diagram shows **logical processing rules**, not necessarily the exact filter call order in every framework: some steps like header checks, authentication, authorization, or the HTTP firewall may run earlier depending on the security chain. The mandatory safety invariant is **never execute business side effects before the request is fully verified**.

### 4.1. CSRF Exemption Is Not `permitAll`

These are two separate decisions:

- **CSRF:** Must the request prove a session/browser CSRF token?
- **Authorization:** Does the security chain let the request reach application code to verify the signature?

If the webhook has no Spring Security principal and is verified by signature inside a controller/service, you usually must permit the request to reach the verification point—for example, a `permitAll` rule on **that exact POST endpoint**. Then the controller/service **must** verify the signature and reject before any side effects if verification fails. `permitAll` does not make the webhook safe by itself.

If the signature is verified in a custom authentication filter that establishes a principal with appropriate authorities, authorization can require that principal; either way, never create a path where "no signature, but has a session cookie" still gets processed.

## 5. Spring Security Servlet: Exempt Exact Endpoint, Keep Browser CSRF

In Spring MVC/Servlet, `CsrfFilter` evaluates rules in `HttpSecurity`. The following example assumes the application maps `DispatcherServlet` at `/` so `getServletPath()` returns the internal route as shown.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.util.matcher.RequestMatcher;

@Configuration
class SecurityConfig {

    @Bean
    SecurityFilterChain applicationSecurity(HttpSecurity http) throws Exception {
        RequestMatcher paymentWebhookPost = request ->
            "POST".equals(request.getMethod())
                && "/integrations/payment-events".equals(
                    request.getServletPath());

        http
            .csrf(csrf -> csrf
                .ignoringRequestMatchers(paymentWebhookPost))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(paymentWebhookPost).permitAll()
                .anyRequest().authenticated());

        return http.build();
    }
}
```

The condition `method == POST AND path == /integrations/payment-events` implies:

| Request | CSRF Token Required by Default? | Reason |
|---|---|---|
| `POST /integrations/payment-events` | No | Matches webhook exemption |
| `PUT /integrations/payment-events` | Yes | Method is not POST |
| `POST /integrations/payment-events/test` | Yes | Path differs |
| `POST /integrations/payment-events-extra` | Yes | Path differs |
| `POST /orders` | Yes | Standard web endpoint |
| `PATCH /account/email` | Yes | Unrelated to webhook |
| `GET /integrations/payment-events` | No | GET is safe under method rules, **not** due to the webhook exemption |

`permitAll` on the callback POST only opens the door for the application to receive and verify the signature. Requests with invalid signatures **must be rejected** by the webhook verifier.

Avoid the following configurations if your application handles cookie-authenticated browser requests:

```java
// Broader than the provider contract:
http.csrf(csrf -> csrf.ignoringRequestMatchers("/integrations/**"));

// Can strip protection from cookie-authenticated APIs:
http.csrf(csrf -> csrf.ignoringRequestMatchers("/api/**"));

// Disables CSRF checks across the entire chain:
http.csrf(csrf -> csrf.disable());
```

These examples illustrate configurations **not to use** on a mixed chain. When using a context path, custom servlet mapping, or proxy rewrites, align the matcher with the **path the application actually receives** and re-test in that deployment topology.

### 5.1. Verifying HMAC Over the Raw Body in Java

Below is a verifier implementing the **illustrative contract in section 3.1**. It receives key bytes from secure configuration, uses a `Clock` for testability, checks the timestamp, and compares signatures over the raw body.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class PaymentWebhookVerifier {
    private static final long MAX_PAST_SECONDS = 300L;
    private static final long MAX_FUTURE_SECONDS = 60L;

    private final SecretKeySpec secretKey;
    private final Clock clock;

    public PaymentWebhookVerifier(byte[] secret, Clock clock) {
        this.secretKey = new SecretKeySpec(
            secret.clone(), "HmacSHA256");
        this.clock = clock;
    }

    public boolean verify(
            byte[] rawBody,
            String timestampHeader,
            String signatureHeader) {

        if (rawBody == null
                || timestampHeader == null
                || signatureHeader == null) {
            return false;
        }

        final long issuedAt;
        final byte[] suppliedSignature;
        try {
            issuedAt = Long.parseLong(timestampHeader);
            suppliedSignature =
                Base64.getDecoder().decode(signatureHeader);
        } catch (IllegalArgumentException ex) {
            return false;
        }

        long now = clock.instant().getEpochSecond();
        if (issuedAt < now - MAX_PAST_SECONDS
                || issuedAt > now + MAX_FUTURE_SECONDS) {
            return false;
        }

        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(secretKey);
            mac.update(
                timestampHeader.getBytes(StandardCharsets.US_ASCII));
            mac.update((byte) '.');
            byte[] expectedSignature = mac.doFinal(rawBody);

            return MessageDigest.isEqual(
                expectedSignature, suppliedSignature);
        } catch (GeneralSecurityException ex) {
            throw new IllegalStateException(
                "Unable to verify payment webhook", ex);
        }
    }
}
```

Details you must not overlook:

- **The signature is computed from raw bytes.** If JSON is parsed and re-serialized, field order, whitespace, or escaping may change and break verification.
- **Never hard-code secrets** in source code. Load them from a secret manager/secure configuration with proper access control and rotation.
- `MessageDigest.isEqual` compares bytes without relying on naive string comparison. Base64 values must be decoded according to the contract format.
- **Timestamp checks alone do not stop replay**: the same valid request can be re-sent within the time window. You need an anti-replay and idempotency layer in business handling.
- This example uses a single secret. When integrating multiple providers, select the secret using **trusted source config and a verified key ID**, never blindly trusting an unverified tenant name from the request.
- Production pipelines must enforce request body and header size limits and validate timestamp length/format, rejecting oversized payloads before unbounded allocation.
- Some providers require signing method, path, or IDs as well; adjust the signed byte sequence to match **their official specification**.

### 5.2. Controller Verifying the Signature Before Processing

Illustrative call flow. `PaymentEventService` must validate event ID, tenant, and order state, enforcing anti-replay and idempotency before modifying data.

```java
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

@RestController
class PaymentWebhookController {

    private final PaymentWebhookVerifier verifier;
    private final PaymentEventService eventService;

    PaymentWebhookController(
            PaymentWebhookVerifier verifier,
            PaymentEventService eventService) {
        this.verifier = verifier;
        this.eventService = eventService;
    }

    @PostMapping("/integrations/payment-events")
    ResponseEntity<Void> receive(
            @RequestBody byte[] rawBody,
            @RequestHeader("X-Hook-Timestamp") String timestamp,
            @RequestHeader("X-Hook-Signature") String signature) {

        if (!verifier.verify(rawBody, timestamp, signature)) {
            throw new ResponseStatusException(
                HttpStatus.UNAUTHORIZED, "Invalid webhook signature");
        }

        // Parse and update only after signature verification passes.
        eventService.acceptVerifiedEvent(rawBody);

        return ResponseEntity.noContent().build();
    }
}
```

In this example, the controller must not process the event payload just because the client holds a session cookie or passed `permitAll`. When receiving requests behind a proxy, verify that the proxy preserves the exact body bytes expected by the signing contract. Never log secrets, raw bearer tokens, or full sensitive payloads during debugging.

## 6. Reactive WebFlux: Equivalent Boundary, Different API from Servlet

WebFlux uses `CsrfWebFilter` and `SecurityWebFilterChain`. `ServerWebExchangeMatcher` determines whether each request requires CSRF. One way to express a narrow exemption is preserving all unsafe methods while excluding only the exact POST webhook:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.util.matcher.ServerWebExchangeMatcher;

@Bean
SecurityWebFilterChain webFluxSecurity(ServerHttpSecurity http) {
    ServerWebExchangeMatcher requireCsrf = exchange -> {
        HttpMethod method = exchange.getRequest().getMethod();
        String path = exchange.getRequest()
            .getPath().pathWithinApplication().value();

        boolean safeMethod =
            method == HttpMethod.GET
                || method == HttpMethod.HEAD
                || method == HttpMethod.OPTIONS
                || method == HttpMethod.TRACE;

        boolean paymentWebhookPost =
            method == HttpMethod.POST
                && "/integrations/payment-events".equals(path);

        return !safeMethod && !paymentWebhookPost
            ? ServerWebExchangeMatcher.MatchResult.match()
            : ServerWebExchangeMatcher.MatchResult.notMatch();
    };

    http
        .csrf(csrf -> csrf
            .requireCsrfProtectionMatcher(requireCsrf))
        .authorizeExchange(auth -> auth
            .pathMatchers(
                HttpMethod.POST, "/integrations/payment-events")
                .permitAll()
            .anyExchange().authenticated());

    return http.build();
}
```

**Difference from Servlet:** the WebFlux configuration above replaces the CSRF requirement matcher with `unsafeMethod AND NOT exactWebhook`. Do not copy Servlet's `RequestMatcher` or `ignoringRequestMatchers` onto `ServerHttpSecurity` expecting identical APIs.

In a WebFlux handler, the body is a stream that can only be consumed once properly. You can read the body as `Mono<byte[]>` in the controller, verify the signature before parsing JSON, and invoke the reactive service:

```java
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import reactor.core.publisher.Mono;

@RestController
class ReactivePaymentWebhookController {

    private final PaymentWebhookVerifier verifier;
    private final ReactivePaymentEventService eventService;

    ReactivePaymentWebhookController(
            PaymentWebhookVerifier verifier,
            ReactivePaymentEventService eventService) {
        this.verifier = verifier;
        this.eventService = eventService;
    }

    @PostMapping("/integrations/payment-events")
    Mono<ResponseEntity<Void>> receive(
            @RequestBody Mono<byte[]> body,
            @RequestHeader("X-Hook-Timestamp") String timestamp,
            @RequestHeader("X-Hook-Signature") String signature) {

        return body.flatMap(rawBody -> {
            if (!verifier.verify(rawBody, timestamp, signature)) {
                return Mono.error(new ResponseStatusException(
                    HttpStatus.UNAUTHORIZED, "Invalid signature"));
            }

            // Parse and process event only after verification succeeds.
            return eventService.acceptVerifiedEvent(rawBody)
                .thenReturn(ResponseEntity.noContent().build());
        });
    }
}
```

`ReactivePaymentEventService.acceptVerifiedEvent` is assumed to return `Mono<Void>`. This example shows only the pipeline; a real project needs verifier/service beans and body size limits. When webhook payloads are large or crypto work is CPU-intensive, evaluate resource bounds and appropriate schedulers; do not casually read the body in a `WebFilter` expecting the controller to read it again without a safe caching mechanism.

In either Servlet or Reactive stacks, if the webhook endpoint sits among multiple security chains, verify **which chain actually receives the request** and check that chain's matchers. A chain serving cookie-based browsers must still enforce CSRF; a webhook chain can handle callbacks separately provided it verifies sender authenticity.

## 7. How Do Replay Protection and Deduplication Differ from CSRF?

Even trustworthy webhooks **can be redelivered** when a provider fails to receive a 2xx response, your app times out, or the network drops. Attackers can also replay an intercepted valid request if the system only checks signatures.

Three distinct problems to separate:

| Problem | Countermeasure |
|---|---|
| Attacker tampers with body or forges an event | HMAC/PKI signature over payload per contract |
| Attacker replays a still-valid signed request | Timestamp + event ID/nonce + persistent replay store |
| Provider delivers the same valid event multiple times | Idempotent processing, order state machine, and appropriate retry responses |

### 7.1. Why Is Timestamp Validation Alone Insufficient?

Suppose the validity window is 5 minutes. A request with a valid signature and a timestamp from 30 seconds ago remains valid on the second or tenth delivery. If every receipt of `payment.completed` credits a wallet or decrements inventory, the system breaks even though both HMAC and timestamp are valid.

Common solution: the provider assigns a **unique event ID**. The server verifies the signature first, then records `(provider, eventId)` with a unique constraint. Event handling and state updates should be coordinated via a database transaction or reliable inbox pattern to prevent concurrent workers from processing the same event twice.

```sql
CREATE TABLE received_webhook_events (
    provider      VARCHAR(80) NOT NULL,
    event_id      VARCHAR(160) NOT NULL,
    received_at   TIMESTAMP NOT NULL,
    PRIMARY KEY (provider, event_id)
);
```

This table illustrates only the uniqueness constraint. How **atomicity** is achieved depends on your architecture:

- For synchronous processing, insert the event ID and update business state within the same transaction when possible.
- If enqueueing to a message broker, durably persist the verified payload and event ID before acking; downstream workers enforce state/idempotency rules.
- Never rely on an untransacted `if (!exists) insert` check, as two concurrent requests can pass the check and both process the event.
- Previously processed duplicate events can usually return a success response per the provider's retry contract, while **never repeating side effects**.
- Event ID retention must cover the real replay/retry window; purging too early reopens the window for duplicate processing.

### 7.2. Business Protection After Signature Verification

A validly signed request can still contain:

- An event belonging to a different merchant/tenant.
- A nonexistent order ID or an order not belonging to the verified provider.
- A backward state transition from `PAID` to `PENDING` caused by out-of-order delivery.
- An amount or currency mismatch against the order.
- An event type outside the allowed set.
- Malformed or oversized data causing excessive resource consumption.

Therefore, **sender authentication** and **resource authorization** are separate checks. For payments, cross-check transaction ID, merchant, amount/currency, and the order state machine; for high-sensitivity flows, consider server-to-server reconciliation with the provider.

## 8. Where Do CORS, SameSite, Origin, and Security Headers Fit?

Browser defense mechanisms remain vital for the web portion of your system, but they **do not replace webhook verification**:

- **CORS:** governs whether cross-origin scripts can read responses or send certain preflighted requests. Partner servers are not constrained by browser CORS. You do not need `Access-Control-Allow-Origin: *` on a webhook endpoint just so server-to-server calls succeed.
- **SameSite cookies:** reduce some cross-site cookie transmissions, yet standard webhooks do not rely on browser cookies; browser routes that mutate state still need CSRF protection.
- **Origin/Referer:** useful as a defensive signal for browser requests in certain architectures, but can be absent on server-to-server calls and is not a cryptographic webhook signature.
- **CSP:** mitigates certain content loading/execution risks on web pages; does not authenticate webhooks.
- **HSTS and HTTPS/TLS:** protect transport integrity and reduce interception risks; they do not prove a POST to your webhook URL genuinely came from the provider.
- **HTTP firewall:** blocks malformed/non-standard request paths; does not verify signatures or stop structurally valid replays.
- **Authentication/authorization and sessions:** must define which paths allow cookie/browser principals. Never fall back from failed signature verification to a session cookie.

For browser endpoints, these layers work together to protect users. For webhooks, the cornerstone is an **independently verified machine-to-machine principal** that never inherits browser session privileges.

## 9. Testing the Webhook–Browser Boundary

A solid test suite must answer all three questions:

1. Can a valid webhook **be invoked** without a CSRF token?
2. Is a forged or replayed webhook **blocked before any side effects**?
3. Do session-based browser endpoints still **require a CSRF token**?

### 9.1. Mandatory Test Matrix

| Request | What to Verify |
|---|---|
| `POST /integrations/payment-events`, valid signature, no CSRF token | Passes signature check and processes event once |
| Same POST, missing signature | Rejected; order state unchanged |
| Same POST, invalid signature | Rejected |
| Same POST, body modified after signing | Rejected |
| Same POST, expired or unreasonably future timestamp | Rejected |
| Same POST, already-processed event ID | No duplicate side effect; response matches retry contract |
| Same POST, valid signature but wrong tenant/order | Rejected by business validation |
| `PUT /integrations/payment-events`, no CSRF token | Outside POST exemption; still subject to default CSRF |
| `POST /integrations/payment-events/test`, no token | Outside exact-path exemption |
| `POST /account/email`, valid session, no CSRF token | Blocked by CSRF |
| `POST /account/email`, valid session, invalid token | Blocked by CSRF |
| `POST /account/email`, valid session, valid token | Proceeds to authentication/authorization/business logic |
| Webhook POST with session cookie only, no signature | **Rejected**; cookie never bypasses signature verification |
| Webhook with invalid signature plus valid cookie | **Rejected**; no fallback to session |
| Webhook behind different proxy/context path | Internal path still matches the defined exemption accurately |

Verify both *the final outcome and the rejection source*. A 403 can originate from CSRF, authorization, or signature logic; never infer the root cause from the HTTP status code alone.

### 9.2. MockMvc Testing Example

The tests below assume `SecurityFilterChain` is wired into MockMvc and the controller verifies signatures as in section 5.2. The browser test includes a test user so the request is not rejected for missing authentication before CSRF runs.

```java
import static java.nio.charset.StandardCharsets.UTF_8;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void browserPostWithoutCsrfIsRejected() throws Exception {
    mockMvc.perform(post("/account/email")
            .with(user("alice"))
            .contentType("application/json")
            .content("{\"email\":\"new@example.test\"}"))
        .andExpect(status().isForbidden());
}

@Test
void forgedWebhookCannotChangeState() throws Exception {
    mockMvc.perform(post("/integrations/payment-events")
            .contentType("application/json")
            .content("{}".getBytes(UTF_8))
            .header("X-Hook-Timestamp", "1795665600")
            .header("X-Hook-Signature", "bad-signature"))
        .andExpect(status().isUnauthorized());
}

@Test
void differentMethodIsNotExempt() throws Exception {
    mockMvc.perform(put("/integrations/payment-events")
            .with(user("alice")))
        .andExpect(status().isForbidden());
}
```

These examples assume matching web endpoints and test user authorities. Real test suites also need a webhook signed with a **valid test secret**, a timestamp aligned with a mocked `Clock`, and a fresh event ID, asserting the response and **exactly one** state change. To test body tampering, sign body A and send body B to prove the signature binds the payload.

If using a fixed timestamp as shown in the invalid-signature test, a 401 could actually come from an expired timestamp; to test **specifically the invalid-signature branch**, use a mocked `Clock` or generate a current timestamp in the fixture. Separating unit tests per failure mode helps isolate defects.

### 9.3. WebFlux Testing Example with WebTestClient

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

@Test
void reactiveBrowserPostStillRequiresCsrf() {
    webTestClient.mutateWith(mockUser("alice"))
        .post().uri("/account/email")
        .bodyValue("{\"email\":\"new@example.test\"}")
        .exchange()
        .expectStatus().isForbidden();
}

@Test
void reactiveWebhookWithoutValidSignatureIsRejected() {
    webTestClient.post()
        .uri("/integrations/payment-events")
        .header("X-Hook-Timestamp", "1795665600")
        .header("X-Hook-Signature", "bad-signature")
        .bodyValue("{}")
        .exchange()
        .expectStatus().isUnauthorized();
}
```

Positive tests work similarly: supply a body and valid signature from test fixtures without a CSRF token, ensuring the service runs only once. Add tests for lookalike paths or PUT requests to confirm `ServerWebExchangeMatcher` does not over-exempt.

**How to read results:** a tokenless webhook with an invalid signature returning 401 is a good sign **only when** the signature verification branch actually ran. Getting 403 due to CSRF means the exemption probably didn't match; getting 2xx despite a bad signature is a critical bug. Inspect controlled logs/tracing and data state to confirm.

## 10. Common Implementation Mistakes

### Mistake 1 — Treating Webhooks as Unverified Public Endpoints

`permitAll` plus disabling CSRF allows any POST to reach the controller. If the controller updates orders from unsigned JSON, attackers can forge events.

**Fix:** enforce the verifier before any side effects, check resource authorization, and test invalid signatures.

### Mistake 2 — Signing Re-Serialized JSON After Parsing

Whitespace, key ordering, Unicode escaping, or line endings can alter bytes. Computing HMAC over a reconstructed representation can reject real webhooks or violate the signing contract.

**Fix:** use the exact raw body per the contract; do not invent your own canonicalization.

### Mistake 3 — Checking Only Header Presence

Seeing `X-Hook-Signature` does not mean the signature is valid. Input is still client-supplied.

**Fix:** decode the signature, recompute the MAC with the managed key, and compare securely.

### Mistake 4 — Relying Solely on Timestamps for Replay Protection

Within a multi-minute window, a signed request can still be replayed repeatedly.

**Fix:** use event ID/nonce with persistent storage and a unique constraint; implement idempotent business state handling.

### Mistake 5 — Exempting All of `/api/**` or `/hooks/**`

Wildcards accidentally cover cookie-authenticated browser endpoints, admin routes, or newly added endpoints.

**Fix:** match **exact method + route**; separate routes/chains by client type and authentication mechanism.

### Mistake 6 — Allowing Session Cookie Authentication Fallback

A webhook with an invalid signature still succeeds under a logged-in user's session privileges; this is a severe vulnerability once CSRF is exempted.

**Fix:** accept only the partner verification mechanism on webhooks; separate routes and never fall back to cookies.

### Mistake 7 — Confusing CORS, IP Allowlists, or SameSite with Webhook Authentication

CORS is a browser policy, IPs can be proxied/NATed or change, and SameSite governs browser cookies.

**Fix:** verify signatures/mTLS per contract; use other layers only as supplementary controls where appropriate.

### Mistake 8 — Ignoring Filter and Security Chain Ordering

A broad preceding chain captures requests first, routing webhooks into the wrong chain; 403s may stem from CSRF, the HTTP firewall, or authorization.

**Fix:** audit `securityMatcher`/`SecurityWebFilterChain`, post-proxy paths, filter logs, and run integration tests through the full security stack.

### Mistake 9 — Acknowledging or Failing Improperly on Event Persistence

The service processes successfully but returns 5xx causing retries; or acks 2xx before durably persisting the event, causing data loss.

**Fix:** design transactions/inboxes, idempotency, and acks around the agreed retry semantics; durably persist state before returning success.

### Mistake 10 — Logging Keys or Signing Material

Logging raw bodies, secrets, signatures, bearer tokens, or user data increases exposure risk and aids replay attacks.

**Fix:** log only minimal operational metadata, redact sensitive fields, enforce key rotation, and apply least-privilege key access.

## 11. Scenario Exercise

A system has:

- `POST /api/orders/pay`: browser sends a session cookie to initiate payment.
- `POST /api/payments/confirm`: called both by an admin dashboard with cookies and by a payment gateway callback.
- `POST /webhooks/payments`: the payment gateway can also send HMAC-signed events here.
- `GET /admin/orders/reconcile`: a GET path that **actually** triggers state synchronization with the provider.

The development team plans to exempt `/api/payments/**` and `/webhooks/**` from CSRF to fix 403 errors.

**Task:** Identify the risks and design a safe event-ingestion architecture.

**Answer Analysis:**

1. `POST /api/orders/pay` is called by browsers with cookies and **requires a CSRF token**, along with authentication/authorization and order ownership checks.
2. `POST /api/payments/confirm` **must not share** a cookie-session flow and a machine-to-machine callback under a blanket CSRF exemption. Move the admin action to its own CSRF-protected route, and route webhooks to a dedicated signature-verified endpoint.
3. Exempt only `POST /webhooks/payments` once the HMAC contract is verified before business processing. Do not exempt all of `/webhooks/**` just because that folder usually holds webhooks.
4. `GET /admin/orders/reconcile` violates HTTP semantics because it mutates state; convert it to a POST protected by CSRF and admin authorization.
5. Add tests proving: browser POSTs without tokens are blocked; webhooks without signatures are rejected; valid HMACs process once; replays do not repeat side effects; and lookalike paths do not match the exemption.
6. When deploying behind a proxy, re-verify the exact path matched by filters and the security chain ordering.

## 12. Review Checklist for CSRF-Exempt Webhooks

- [ ] Server-to-server webhooks are separated from endpoints called by browsers using sessions/cookies.
- [ ] CSRF exemptions match only exact **method + path**; broad wildcards are avoided without a matching contract.
- [ ] No fallback authentication via cookies, JWT cookies, or browser HTTP Basic exists on webhook endpoints.
- [ ] Provider-aligned source authentication is enforced: HMAC/PKI/mTLS or equivalent contract.
- [ ] Signatures are verified over the **exact bytes/data** signed by the provider, without parse-and-reserialize mismatches.
- [ ] Timestamp validation and clock-skew handling match the specification.
- [ ] Replay protection via event ID/nonce or equivalent is implemented, with idempotent duplicate handling.
- [ ] Tenant, order, amount/currency, event type, and valid state transitions are checked before writing data.
- [ ] Request body size, schema, timeouts, and processing resources are bounded.
- [ ] Secrets are managed and rotated securely, never hard-coded in source or written to logs.
- [ ] Tests cover valid webhooks, missing signatures, invalid signatures, tampered bodies, bad timestamps, and replays.
- [ ] Tests cover browser POSTs with session cookies and missing/invalid/valid CSRF tokens.
- [ ] Different methods/paths and URLs behind reverse proxies or custom servlet mappings are tested when applicable.
- [ ] Correct filter chains are verified in both Servlet and WebFlux; exact 401/403 sources are identified.
- [ ] Independent roles of CORS, SameSite, CSP, HSTS, HTTP firewall, and authorization are respected.

**Remember:** A webhook can be exempted from CSRF **because it is independently authenticated as a machine-to-machine request, not because it carries the name "webhook."** The safe boundary requires **exact method, exact path, no browser session usage, signature verification, and replay prevention before any state change**. Keep CSRF enabled for all browser actions using auto-sent credentials, and test both sides of that boundary.
