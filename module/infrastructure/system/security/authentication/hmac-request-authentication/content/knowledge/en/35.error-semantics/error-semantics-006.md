# Invalid Timestamp in HTTP Request Authentication with HMAC

## 1. Context and Objectives

Within the **Error semantics** chapter, the **Invalid timestamp** lesson explains how to detect, reject, and represent errors related to HTTP request timestamps when authenticating with **HMAC and a shared secret**. A request with a cryptographically correct signature must still be rejected if its timestamp is too old, exceeds the future skew limit, or fails to follow the signing contract. HMAC protects the integrity of signed fields; **timestamps only bound the acceptance window**, while full replay protection also requires a **nonce and an atomic recording store**.

This lesson belongs to the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module: the client computes a signature over a **canonical request** per an agreed contract (method, URI, selected headers, and/or body); the server verifies the signature, guards against replay via timestamp/nonce, manages key rotation, tests behavior across proxies/gateways, and separates **authentication** from **authorization**.

After completing this lesson, learners should be able to:

- Distinguish **missing**, **malformed**, **wrong unit/timezone**, **expired**, and **too-far-in-future** timestamps.
- Understand why the timestamp must be included in the signed data and validated against the **server clock** with clear acceptance boundaries.
- Design a timestamp contract that can be canonicalized and tested consistently across client, gateway, and backend.
- Determine consistent HTTP responses, especially the boundaries among `401`, `400`, `403`, and infrastructure errors such as `503`.
- Combine timestamp checking, HMAC, nonce, key lifecycle, and authorization in the proper sequence.
- Write unit/integration tests with a controllable `Clock`, covering exact boundary instants, clock skew, and replayed requests.
- Implement logging, metrics, and client error guidance without disclosing information about secrets or credential state.

**Scope:** examples focus on Java and Spring Security; the same principles apply across Spring MVC/Servlet and Spring WebFlux, though filter and security-context APIs differ.

## 2. Why Valid HMAC Alone Is Not Enough

Suppose a client sends `POST /api/payments` with a body, nonce, and timestamp, signing everything under the HMAC contract. The server receives the request and recomputes the MAC with a valid shared secret. Without time bounds or nonce checks, anyone holding a copy of that signed request could replay it an hour later, a day later, or within the same second; the MAC would still match because the bytes did not change.

Example request using application headers:

```http
POST /api/payments HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: partner-a
X-Key-Id: key-2026-11
X-Timestamp: 2026-11-28T03:00:00Z
X-Nonce: 5c6504fa-f0f3-4bcf-b654-1beb2b4b57f5
X-Signature: <Base64 HMAC>

{"orderId":"O-100","amount":250000}
```

An *illustrative* `HMAC-V1` contract might sign:

```text
HMAC-V1
POST
/api/payments
host:api.example.test
content-type:application/json
x-client-id:partner-a
x-key-id:key-2026-11
x-timestamp:2026-11-28T03:00:00Z
x-nonce:5c6504fa-f0f3-4bcf-b654-1beb2b4b57f5
body-sha256:<SHA-256 hex of body bytes per contract>
```

In this example, the client computes:

```text
tag = HMAC_SHA256(
    sharedSecretForKeyId,
    UTF8(canonicalRequest)
)
X-Signature = Base64(tag)
```

This is a **system-defined format**, not a built-in Spring Security HMAC format. Client ID, key ID, timestamp, and nonce must all be bound by the MAC. If the timestamp is excluded from the signed payload, a third party can alter the claimed send time of a valid request without invalidating the signature, defeating freshness protection.

Even when the timestamp **is signed**, allowing a five-minute window still leaves a window to replay **the exact same request**. Therefore, treat these two questions as independent:

1. **Freshness:** does the timestamp fall within the server's permitted time window?
2. **Uniqueness:** has the nonce tied to this client/key already been used during that window?

Only when signature, freshness, and uniqueness all succeed does the request qualify to become an authenticated `Authentication`.

## 3. Clearly Defining “Invalid Timestamp”

There is no single default timestamp interpretation across all HMAC APIs. The signing contract must explicitly state the representation and validation rules. Common failure categories include:

| Category | Example | Explanation |
| --- | --- | --- |
| Missing timestamp | No `X-Timestamp` | Server cannot verify the signed send time. |
| Empty/malformed value | `X-Timestamp: abc` or blank string | Fails to parse under the published grammar. |
| Non-existent calendar date | `2026-02-30T10:00:00Z` | Invalid calendar date, despite looking like ISO 8601. |
| Disallowed timezone/offset | `2026-11-28T10:00:00+07:00` when contract only allows `Z` suffix | May represent the same instant, but not the same canonical representation. |
| Wrong precision | `2026-11-28T03:00:00.123Z` when contract accepts whole seconds only | Valid under another standard, yet **invalid under the active contract**. |
| Wrong unit | `1795834800000` (milliseconds) when contract expects epoch seconds | If a parser mistakenly accepts it, the resolved time will be wildly wrong. |
| Too old / expired | Request sent too long ago relative to server clock | Outside acceptance interval; even a valid signature must be rejected. |
| Too far in the future | Timestamp exceeds positive clock-skew limit | Could result from a fast client clock, misconfiguration, or forged request. |
| Duplicate or ambiguous header | Two different `X-Timestamp` headers, comma-joined values | Different hops may pick different values, causing canonicalization drift. |
| Timestamp altered after signing | A proxy or other party modifies `X-Timestamp` | MAC must fail if timestamp is inside signed data. |
| Cross-node clock desynchronization | Same request accepted by node A, rejected by node B near boundary | Different backend clocks or policies; monitor clock drift. |

In this lesson, we choose a simple contract:

- Required header: `X-Timestamp`, **exact single value**.
- Format: UTC, strictly `yyyy-MM-dd'T'HH:mm:ss'Z'`, e.g., `2026-11-28T03:00:00Z`.
- Whole seconds only; reject milliseconds, `+07:00` offsets, extra whitespace, newlines, or comma-containing values.
- The timestamp enters the canonical string as the **exact contract-accepted string**, after clearly specified header reading/normalization.
- Validation window against UTC server clock: at most **5 minutes in the past** and **30 seconds in the future**.
- Boundaries are **inclusive**, meaning instants equal to `now - 5 minutes` or `now + 30 seconds` still pass freshness.

These parameters are **design examples** only. Production services must choose them based on network latency, clock discipline, operational load, threat model, and client contracts. Changing the format or acceptance thresholds after launch must be treated as an API/security contract change.

## 4. Time Window and Acceptance Boundaries

Let `t_s` be the signed timestamp and `t_now` be the verifier's clock, with:

- `maxPast = 300 seconds`.
- `maxFuture = 30 seconds`.

Freshness condition:

```text
(t_now - maxPast) <= t_s <= (t_now + maxFuture)
```

Illustrative diagram at verification time `2026-11-28T03:00:00Z`:

```mermaid
flowchart LR
    A["02:54:59Z<br/>EXPIRED"] --> B["02:55:00Z<br/>PASS at boundary"]
    B --> C["03:00:00Z<br/>PASS at now"]
    C --> D["03:00:30Z<br/>PASS at boundary"]
    D --> E["03:00:31Z<br/>FUTURE"]
```

If a viewer does not render HTML inside diagram labels, read the same milestones in this equivalent table:

| Signed Timestamp | Relative to `now = 03:00:00Z` | Freshness Outcome |
| --- | --- | --- |
| `02:54:59Z` | 301 seconds old | `EXPIRED` |
| `02:55:00Z` | Exactly 300 seconds old | `VALID` |
| `02:59:59Z` | 1 second old | `VALID` |
| `03:00:00Z` | Equal to verifier clock | `VALID` |
| `03:00:30Z` | Exactly 30 seconds ahead | `VALID` |
| `03:00:31Z` | 31 seconds ahead | `TOO_FAR_IN_FUTURE` |

Under this policy, slightly future timestamps are accepted to tolerate client clocks running faster than the server clock. **Allowing near-future timestamps does not mean any future timestamp is valid.** The future allowance should be small, measurable, and operationally justified.

Points to keep in mind:

- Compare using `Instant` in UTC; avoid host display timezones. `LocalDateTime.now()` lacks instant context without a timezone and breaks easily across regions.
- Do not blindly use `Math.abs(now - timestamp) <= window` when you need an **asymmetric window** (5 minutes past, 30 seconds future).
- Never skip future checks merely because past timestamps are bounded.
- Lock down `<`/`>` vs. `<=`/`>=` in the contract and test exact boundaries. Watch out for sub-second nanosecond differences when `now` has nanos while timestamps only have seconds.
- When timestamps are signed in seconds, clients must know the truncation/rounding rule. The verifier should compare via `Instant` rather than accidentally truncating `now` to minutes or coercing timestamps to local time.

## 5. Mapping Errors to HTTP Responses

The timestamp is part of an **HMAC request's credentials**. In an API defining the timestamp as mandatory for authentication, a malformed, missing, expired, or too-far-future timestamp is normally returned as an **authentication failure**, such as `401 Unauthorized`, with a uniform public message.

| Scenario | Detection Layer | Illustrative Response |
| --- | --- | --- |
| Missing or malformed `X-Timestamp` required by HMAC scheme | Authentication filter/verifier | `401 Unauthorized` |
| Timestamp outside allowed window | Authentication verifier | `401 Unauthorized` |
| Timestamp altered, causing MAC mismatch | Authentication verifier | `401 Unauthorized` |
| Wrong HMAC signature, revoked key, reused nonce | Authentication verifier | `401 Unauthorized` |
| Authenticated request, principal lacks permission | Authorization filter/policy | `403 Forbidden` |
| Non-credential HTTP/JSON syntax error | HTTP/MVC/WebFlux decoder, validation | `400 Bad Request` per API contract |
| Body exceeds limit | Gateway/body reader | `413 Content Too Large` |
| Replay store unavailable, so anti-replay cannot be ensured | Credential infrastructure | Fail closed; e.g., `503 Service Unavailable` |
| TLS handshake fails before HTTP reaches server | TLS client/gateway | Connection/TLS error, typically no HTTP status |

**401 vs. 400 is not a rigid rule across every system:** if an API documents the timestamp as regular request validation, it might choose `400`. However, when the timestamp is a **mandatory authentication input**, consistently returning `401` without revealing which credential check failed helps clients and operators cleanly separate authentication from business logic. Never return `403` simply because a timestamp expired: the request never authenticated to reach authorization.

Regarding HTTP challenges, an implementation using a standardized `Authorization` scheme should comply with `WWW-Authenticate` rules when returning `401`. If the API uses custom `X-*` headers only, explicitly document its challenge/authentication error mechanism; do not claim a standard `WWW-Authenticate: HMAC` unless the scheme and challenge syntax are defined.

### Example Response That Does Not Disclose Credential Causes

An API can use a Problem Details body or a custom error schema. Illustrative example:

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/problem+json
Cache-Control: no-store
```

```json
{
  "type": "about:blank",
  "title": "Unauthorized",
  "status": 401,
  "detail": "HMAC authentication failed",
  "code": "AUTHENTICATION_FAILED"
}
```

Here, `code` is an **illustrative API extension**, not a mandatory field of every problem-details response. If an API exposes a timestamp-specific error code, weigh the risk of leaking details via differentiated responses. At minimum, never emit expected signatures, shared secrets, key ID existence, or full sensitive canonical requests.

Server-side, **internal** reason codes are still needed for observability, for example:

```text
HMAC_TIMESTAMP_MISSING
HMAC_TIMESTAMP_MALFORMED
HMAC_TIMESTAMP_EXPIRED
HMAC_TIMESTAMP_FUTURE
HMAC_SIGNATURE_INVALID
HMAC_NONCE_REPLAY
HMAC_KEY_REVOKED
HMAC_REPLAY_STORE_UNAVAILABLE
```

Keep internal codes low-cardinality. Never put raw client-supplied timestamps, nonces, or high-cardinality client IDs into metric names. Log request correlation IDs per logging policy and redact sensitive data.

## 6. Ordering Timestamp, Signature, and Nonce Checks

A verifier may check timestamp format and time window **before** computing the HMAC to reject nonsensical requests cheaply, or integrate freshness into a pipeline after key lookup. Whichever optimization order is chosen, security invariants must hold:

1. **Bound inputs before processing:** cap header counts and lengths of timestamp, nonce, signature, key ID, and body. Reject requests with multiple timestamp values or ambiguous folded values.
2. **Parse timestamp per contract:** format, UTC, unit, valid calendar instant. Never silently “fix” formats via `trim()`, timezone inference, or converting milliseconds to seconds unless allowed by contract.
3. **Evaluate freshness using a server `Clock`:** enforce past/future limits and explicit boundary rules.
4. **Look up credentials bound by client/key ID:** use only the shared secret belonging to the authorized principal/tenant, checking key status and validity period. Never scan keys across all tenants.
5. **Build a uniform canonical request and verify the MAC:** timestamp must be signed; hash the body if required by contract. Compare MAC bytes using a timing-leak-resistant operation such as `MessageDigest.isEqual` over properly decoded byte arrays.
6. **Atomically record the nonce after MAC/freshness pass:** only the first valid request carrying that nonce in the client/key namespace succeeds. Store in a store shared across all verifier nodes with a TTL matching the acceptance window.
7. **Create a verified `Authentication`** holding server-sourced principal and authorities; proceed to authorization. Only here can `403` be issued for missing permissions.

Conceptual flow:

```mermaid
flowchart TD
    A["HTTP request + HMAC headers"] --> B{"Single timestamp, valid format?"}
    B -->|No| X["401: authentication failed"]
    B -->|Yes| C{"Within server Clock window?"}
    C -->|No| X
    C -->|Yes| D["Key lookup, canonical request, HMAC verify"]
    D --> E{"MAC and key valid?"}
    E -->|No| X
    E -->|Yes| F["Atomic reserve nonce in shared store"]
    F --> G{"Nonce fresh and store healthy?"}
    G -->|Nonce already used| X
    G -->|Store error| S["Fail closed: infrastructure error, e.g. 503"]
    G -->|Fresh| H["Create authenticated principal"]
    H --> I{"Authorized for endpoint?"}
    I -->|Insufficient permission| J["403 Forbidden"]
    I -->|Permitted| K["Controller/Handler"]
```

**Ordering note:** checking for an expired timestamp before MAC verification is merely an **early-rejection filter**—it does not prove the sender holds the secret. Therefore, never create a principal, claim a valid nonce, grant permissions, or run business logic before the HMAC is actually verified. Even when branches produce different internal reason codes, public responses should remain consistent to reduce key/credential probing via error messages or timing.

## 7. Java Code: Strict Timestamp Checking with `Clock`

The example below uses Java 17+ and **this lesson's policy**: UTC, strict `yyyy-MM-dd'T'HH:mm:ss'Z'` format, no fractional seconds, 5 minutes past, and 30 seconds future. It outputs an **internal** status code that the authenticator maps to the public response.

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeFormatterBuilder;
import java.time.format.DateTimeParseException;
import java.time.format.ResolverStyle;
import java.util.Locale;

enum TimestampIssue {
    VALID,
    MISSING,
    MALFORMED,
    EXPIRED,
    TOO_FAR_IN_FUTURE
}

final class HmacTimestampPolicy {
    private static final Duration MAX_PAST = Duration.ofMinutes(5);
    private static final Duration MAX_FUTURE = Duration.ofSeconds(30);

    // Require UTC Z, whole seconds only; reject non-existent dates.
    private static final DateTimeFormatter FORMAT =
        new DateTimeFormatterBuilder()
            .appendPattern("uuuu-MM-dd'T'HH:mm:ss'Z'")
            .toFormatter(Locale.ROOT)
            .withResolverStyle(ResolverStyle.STRICT);

    private final Clock clock;

    HmacTimestampPolicy(Clock clock) {
        this.clock = clock;
    }

    TimestampIssue check(String rawHeader) {
        if (rawHeader == null) {
            return TimestampIssue.MISSING;
        }
        // Do not auto-trim, convert offsets, parse epoch numbers,
        // or accept commas / multiple timestamps heuristically.
        if (rawHeader.length() != 20) {
            return TimestampIssue.MALFORMED;
        }

        final Instant signedAt;
        try {
            LocalDateTime dateTime =
                LocalDateTime.parse(rawHeader, FORMAT);
            signedAt = dateTime.toInstant(ZoneOffset.UTC);
        } catch (DateTimeParseException error) {
            return TimestampIssue.MALFORMED;
        }

        Instant now = clock.instant();
        if (signedAt.isBefore(now.minus(MAX_PAST))) {
            return TimestampIssue.EXPIRED;
        }
        if (signedAt.isAfter(now.plus(MAX_FUTURE))) {
            return TimestampIssue.TOO_FAR_IN_FUTURE;
        }

        return TimestampIssue.VALID;
    }
}
```

**Design rationale:**

- `Clock` is injected instead of scattering `Instant.now()`. Production injects `Clock.systemUTC()`; tests inject `Clock.fixed(...)` to remove wall-clock dependency.
- `ResolverStyle.STRICT` rejects impossible calendar dates; here the `Z` suffix is a **mandatory literal** and all timestamps are interpreted in UTC.
- Checking length `20` filters out off-contract formats, though it **does not replace** HTTP-layer header-count and input-size checks. If a container folds multiple headers, delimiter commas will fail the strict format check.
- Using `signedAt.isBefore(now.minus(MAX_PAST))` and `isAfter(now.plus(MAX_FUTURE))` **includes exact boundaries**. If policy changes, update both code and tests together.
- Only dates supported by `Instant` are handled; with a four-digit year contract as shown, any other year string is rejected. Production code should validate input size prior to parsing and never log parser exceptions containing raw untrusted input.

### Integrating into a Filter or Authentication Provider

In Spring Security, the authentication component can apply the policy conceptually as follows:

```java
TimestampIssue issue =
    timestampPolicy.check(singleTimestampHeader);

if (issue != TimestampIssue.VALID) {
    // Emit internal metric with issue.name() if permitted.
    // Never disclose "key exists" or expected MAC to the client.
    throw new BadCredentialsException("Invalid HMAC request");
}

// After format/freshness checks: look up key within client scope,
// build canonical bytes, verify HMAC, and check replay nonce.
// Only when all PASS should an authenticated Authentication be created.
```

`singleTimestampHeader` must come from a check guaranteeing **exactly one header/value**. The snippet omits key lookup, MAC verification, replay store, and security filters—those remain the application's responsibility. Do not mistake `HmacTimestampPolicy` for a built-in Spring Security class.

In **Spring MVC**, you can use a `OncePerRequestFilter` or `AuthenticationProvider` per your chain design. To let `ExceptionTranslationFilter` catch `BadCredentialsException` thrown by a custom filter, the filter must sit downstream of `ExceptionTranslationFilter` and before `AuthorizationFilter`; alternatively, delegate directly to `AuthenticationEntryPoint` at your chosen position.

In **Spring WebFlux**, use `WebFilter`/`AuthenticationWebFilter` paired with `ReactiveAuthenticationManager` and `ReactiveSecurityContextHolder`; never use Servlet's ThreadLocal `SecurityContextHolder` inside a reactive pipeline. Regardless of stack, identical policies for timestamps, signed bytes, and error semantics still apply.

## 8. Why Header Parsing and Canonicalization Must Be Uniform

The timestamp is a **client-supplied HTTP value** that traverses gateways, reverse proxies, and server adapters before becoming a Java string. If different components interpret a value differently, parser ambiguity arises:

- Client signs `2026-11-28T03:00:00Z`; gateway rewrites it to `2026-11-28T10:00:00+07:00`. Both represent the same instant but differ at the byte level; MAC verification must reject if the contract signs the raw canonical timestamp.
- Proxy strips leading/trailing whitespace while the client signed verbatim; standardize trimming rules before signing or reject out-of-grammar values rather than silently repairing them.
- Client sends two `X-Timestamp` headers—one valid and one expired. One layer picks the first, another picks the last or joins them with a comma, producing inconsistent behavior.
- Client sends `1795834800` while server reads milliseconds or vice versa. Never guess units from digit counts when the contract specifies an explicit format.
- Timestamp contains a leap second `23:59:60Z`. Many `java.time` parsers reject literal `60` under strict patterns; agree on a policy rather than silently normalizing.
- URI and body also enter the canonical request. If a proxy alters path/query or transforms the body before the verifier, the signature fails even with a completely valid timestamp. Accurate root-cause classification helps debugging, while public responses should still mask sensitive distinctions.

**Safety rule:** signer and verifier must share a **written**, versioned canonicalization specification with golden test vectors. If offsets or milliseconds are desired, explicitly update the contract and specify **the exact string fed into the MAC**. Two strings parsing to the same `Instant` do not automatically yield the same signature.

### Binding Identity and Keys in the Same Canonical Request

Because a timestamp belongs to an HMAC request signed by **a specific client**, key lookup and replay protection cannot be divorced from identity:

- `X-Client-Id` and `X-Key-Id` must be signed.
- The server looks up `keyId` within a trusted principal/tenant scope; never use an unverified `clientId` header to grant authority.
- If a key has `validFrom`, `validTo`, or `VERIFY_ONLY`/`REVOKED` states, the verifier must enforce explicit key-time/status rules. Request freshness and credential validity are **two separate checks**.
- Revoked keys must be rejected even if the timestamp is within window and the MAC matches the old secret.
- During key rotation, old keys may verify requests during a finite transition window per policy; never stretch the timestamp window merely to accommodate old keys.

## 9. A Valid Timestamp Does Not Replace Nonce Anti-Replay

Suppose the acceptance window is 5 minutes past and 30 seconds future. A request signed at `03:00:00Z` remains fresh until roughly `03:05:00Z`. Within that interval, the exact same request could be replayed across multiple nodes.

The system needs a shared nonce store supporting atomic **insert-if-absent** operations. Conceptual Redis example:

```text
SET replay:<tenant>:<client>:<keyId>:<nonce> 1 NX PX <ttlMillis>
```

`SET NX` must succeed for the nonce to count as unused. Note:

1. Record the nonce **only after** HMAC and timestamp pass verification so forged requests cannot easily exhaust the store.
2. Scope the replay key namespace to the verified credential/client/tenant rather than a bare untrusted client-supplied nonce.
3. Nodes capable of receiving equivalent requests must share the same replay store and key namespace.
4. **TTL must be long enough** that a nonce is never evicted while its timestamp could still be accepted on another node.
5. If the replay store errors on an API mandating anti-replay, **fail closed**. That is an infrastructure failure, not “timestamp expired” or “MAC incorrect”.

### Computing TTL for an Asymmetric Window

If the verifier accepts timestamps up to **30 seconds early**, a request stamped `03:00:30Z` can be accepted at `03:00:00Z` and still remain inside the window at `03:05:30Z`. Hence, a fixed TTL of just **5 minutes** from first receipt can be too short.

A conservative choice for this example is:

```text
ttl >= maxPast + maxFuture + clockMargin
    >= 5 minutes + 30 seconds + operational/clock safety margin
```

When computing TTL dynamically, derive it from the timestamp's acceptance deadline plus a margin for inter-node clock drift. TTL must align with expiry policy, clock skew, key namespace, and storage realities. With `SET NX PX`, ensure `ttlMillis` is positive and policy-capped.

**A nonce is not an idempotency key.** Two requests with the same body but different nonces can both authenticate validly; if an endpoint creates payments or orders, you need a dedicated business idempotency policy to prevent duplicate side effects on retries.

## 10. Boundary Testing Timestamps with JUnit

Do not test freshness using `Thread.sleep(...)` and waiting for wall-clock time to elapse. Such tests are slow and flake under CI load. Inject `Clock` and pin time to a fixed instant.

JUnit 5 example matching `HmacTimestampPolicy`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

final class HmacTimestampPolicyTest {

    private final HmacTimestampPolicy policy =
        new HmacTimestampPolicy(
            Clock.fixed(
                Instant.parse("2026-11-28T03:00:00Z"),
                ZoneOffset.UTC));

    @Test
    void acceptsExactBoundaries() {
        assertEquals(TimestampIssue.VALID,
            policy.check("2026-11-28T02:55:00Z"));
        assertEquals(TimestampIssue.VALID,
            policy.check("2026-11-28T03:00:00Z"));
        assertEquals(TimestampIssue.VALID,
            policy.check("2026-11-28T03:00:30Z"));
    }

    @Test
    void rejectsExpiredAndTooFarFuture() {
        assertEquals(TimestampIssue.EXPIRED,
            policy.check("2026-11-28T02:54:59Z"));
        assertEquals(TimestampIssue.TOO_FAR_IN_FUTURE,
            policy.check("2026-11-28T03:00:31Z"));
    }

    @Test
    void rejectsMissingAndWrongSyntax() {
        assertEquals(TimestampIssue.MISSING,
            policy.check(null));
        assertEquals(TimestampIssue.MALFORMED,
            policy.check(""));
        assertEquals(TimestampIssue.MALFORMED,
            policy.check("2026-02-30T03:00:00Z"));
        assertEquals(TimestampIssue.MALFORMED,
            policy.check("2026-11-28T10:00:00+07:00"));
        assertEquals(TimestampIssue.MALFORMED,
            policy.check("2026-11-28T03:00:00.000Z"));
    }
}
```

This unit test proves **policy time classification only**. It does not prove the signature binds the timestamp, that servlet/reactive filters execute, or that nonces are claimed atomically. Full-request HMAC integration tests are still required.

### Recommended Integration Test Matrix

| Test Case | Input | Expectation |
| --- | --- | --- |
| Happy path | Valid HMAC, timestamp in window, fresh nonce, valid authority | Request reaches handler; business response |
| Missing timestamp | No `X-Timestamp` while other headers sent | No authenticated principal created; authentication failure response |
| Duplicate header | Two `X-Timestamp` values or ambiguous folded value | Rejected per grammar; never picks one arbitrarily |
| Same instant, wrong format | `+00:00` instead of `Z` when contract requires `Z` | Rejected per policy despite representing same instant |
| Milliseconds vs. seconds | Epoch milliseconds instead of UTC format | No heuristic guessing; rejected |
| Expired | Timestamp > 5 minutes behind `now`, MAC validly signed over it | `401` per example contract; handler does not run |
| Future | Timestamp > `now + 30s`, MAC validly signed | `401`; far-future request rejected |
| Exact boundary | Timestamp equals `now - 5m` or `now + 30s` | Passes freshness; still needs MAC + nonce + permission |
| Altered timestamp | Keep old MAC, mutate only `X-Timestamp` | Signature mismatch and rejected |
| Replay | Send identical timestamp/nonce/signature twice inside window | Second call does not enter handler |
| Concurrent replay | Two nodes receive same request nearly simultaneously | At most one passes nonce guard |
| Key rotation | Valid timestamp, but key revoked or expired | Authentication failure per credential policy |
| Authorization | Valid timestamp and HMAC, lacking authority | `403`, proving authentication differs from authorization |
| Proxy/gateway | Headers/URI normalized/rewritten by proxy | Only requests matching contracted canonical bytes pass |
| Replay store unavailable | Valid HMAC + timestamp, store fails | Fail closed; infrastructure error properly classified |

When testing an “expired” request, **actually sign the expired timestamp** with the test signer; generating a signature for the current timestamp and swapping the header to expired only tests MAC mismatch, not expiration enforcement.

Likewise, “future” tests must use a signer holding the fixture shared secret to compute a valid MAC over the future timestamp. Asserting 401 alone is not enough: verify the business controller/service never executes.

## 11. Spring MVC and Spring WebFlux: Testing Real Request Paths

### In Spring MVC

`MockMvc` or HTTP integration tests can submit exact HMAC headers and body bytes. To test the full chain, enable Spring Security in tests with credential fixtures and a stateful replay store. The verifier should receive a `Clock` bean matching the test signer. If a filter reads the body for signing, ensure a wrapper replays the body for `@RequestBody`.

Sketch example:

```java
byte[] body = "{\"sku\":\"P100\"}"
    .getBytes(StandardCharsets.UTF_8);

HttpHeaders signed = testSigner.sign(
    "POST", "/api/orders", body,
    Instant.parse("2026-11-28T02:54:59Z"),
    "nonce-expired-case");

mockMvc.perform(post("/api/orders")
        .headers(signed)
        .contentType(MediaType.APPLICATION_JSON)
        .content(body))
    .andExpect(status().isUnauthorized());
```

`testSigner` is a project helper that signs the exact canonical request, timestamp, nonce, and headers per contract. The snippet assumes the backend `Clock` is fixed at `2026-11-28T03:00:00Z` and no other error breaks the request before timestamp checking.

### In Spring WebFlux

`WebTestClient` submits a signed `byte[]` through the reactive `SecurityWebFilterChain`. Use `bindToApplicationContext(...).apply(springSecurity())` or a live test server client to verify authentication `WebFilter`, codecs, and routing; `bindToController(...)` alone does not prove the HMAC filter executes.

```java
byte[] body = "{\"sku\":\"P100\"}"
    .getBytes(StandardCharsets.UTF_8);

HttpHeaders signed = testSigner.sign(
    "POST", "/api/orders", body,
    Instant.parse("2026-11-28T03:00:31Z"),
    "nonce-future-case");

webTestClient.post()
    .uri("/api/orders")
    .headers(headers -> headers.addAll(signed))
    .bodyValue(body)
    .exchange()
    .expectStatus().isUnauthorized();
```

In WebFlux, the request body is a `Flux<DataBuffer>`. If a custom HMAC `WebFilter` reads the body ahead of the handler, use a bounded cache/decorator so downstream still reads the body; never `block()` on the event loop. A test where timestamp validation passes yet the handler fails to read the body is a **failed integration test**, not a pass.

Neither `MockMvc` nor `WebTestClient.bindToApplicationContext(...)` **replaces** real gateway/ingress testing. When signed URIs/headers/bodies pass through TLS termination or proxy rewrites, run an HTTP integration test along the real deployment path.

## 12. Client/Server Clocks and Operational Issues

Timestamp-based APIs can fail when a client device clock or backend node drifts. Distinguish three skew sources:

1. **Client clock skew:** signer uses an unsynchronized clock or misinterpreted timezone. Symptom: many requests from one client fail as `EXPIRED` or `FUTURE`.
2. **Backend clock skew:** one backend node has a wrong clock, causing the same request to pass or fail intermittently under load balancing. Symptom: failure rates differ markedly per node.
3. **Transit delay:** requests queue or stall at the client, proxy, or backend so verification happens long after signing. Symptom: latency spikes correlate with expired failures.

Use system time synchronization such as NTP/chrony and monitor clock offsets alongside gateway/backend latency. Never widen the timestamp window indefinitely to mask clock bugs. If adjusting window bounds, simultaneously evaluate replay-store TTL, replay surface, and impact on existing clients.

### When a Client Receives 401 Due to Timestamp

Clients implementing HMAC should:

- Verify their clock is synchronized to UTC and emits the **published format**.
- Generate a fresh timestamp and nonce, then **re-sign the entire canonical request**. Never swap only `X-Timestamp` on an old signature.
- Avoid infinite retries. For side-effecting operations (transfers/order creation), use an idempotency key and status lookup when prior responses were lost.
- Never log secrets or sensitive request bodies while debugging timestamps. Log estimated clock skew and safe correlation IDs.
- Do not assume every 401 is a clock problem: revoked keys, bad MACs, or nonce replays can share the same public error.

An HTTP `Date` header from the server can help clients diagnose drift, though unauthenticated headers should not blindly drive sensitive system-clock adjustments. Client HTTPS and trust boundaries remain critical.

## 13. Observability and Error Information Security

Operations should split internal metrics across `MISSING`, `MALFORMED`, `EXPIRED`, and `TOO_FAR_IN_FUTURE`, while returning a stable public error contract to clients.

Telemetry example:

```text
hmac_authentication_failures_total{reason="timestamp_expired"} 12
hmac_authentication_failures_total{reason="timestamp_future"} 3
hmac_authentication_failures_total{reason="signature_invalid"} 9
hmac_authentication_failures_total{reason="nonce_replay"} 2
```

Numbers are illustrative. Slice further by service/node/region with bounded cardinality while tracking system clock drift, replay store latency, and old-key usage during rotation.

Never output secrets, full signatures, raw nonces, full canonical requests containing sensitive data, payment bodies, or credential headers to logs. When logging diagnostic hints for timestamp errors, truncate, sanitize, and redact values per data policy. Prevent log injection via client-supplied headers.

**Timing differences:** vastly different responses or processing times for “missing key”, “valid key but wrong timestamp”, and “wrong signature” can aid enumeration. You do not have to guarantee strictly identical timing for every response, yet you should minimize public discrepancies, avoid responses revealing credential existence, and enforce appropriate rate limits.

## 14. Common Pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Timestamp excluded from signed data | Timestamp can be tampered with while keeping MAC valid. | Sign timestamp, key/client identity, and nonce under the same canonical contract. |
| Checking timestamp without nonce | Valid requests can be replayed repeatedly inside the window. | Use nonces and an atomic replay store across all verifiers. |
| Allowing arbitrary future timestamps | Pre-signed requests remain valid unusually long. | Set an explicit, small `maxFuture` threshold and test it. |
| Accepting any “parseable” format | Canonicalization drift and cross-hop misinterpretation. | Enforce strict versioned grammar; test with golden vectors. |
| Comparing local `LocalDateTime.now()` with UTC | Breaks across timezones or daylight saving changes. | Convert to UTC `Instant` and inject `Clock`. |
| Reading epoch seconds as milliseconds | Timestamp resolves to a completely wrong time. | Publish one unit; never auto-guess. |
| Auto-`trim()`ming or fixing offsets before MAC | Masks input bugs and causes client/server signing drift. | Sign and verify using identical published canonicalization rules. |
| Returning `403` for expired timestamps | Confuses unauthenticated failure with missing permission. | Return authentication failure (`401` per example contract). |
| Returning distinct errors for existing keys/expected signatures | Leaks credential info and aids enumeration. | Uniform public errors; internal telemetry reason codes. |
| Replay store TTL equal only to past window | Entries can expire while future-stamped signatures are still valid. | Include `maxFuture` and clock margin in TTL. |
| Testing expiry by mutating header after signing | 401 may come from bad MAC, leaving freshness untested. | Have the test signer actually sign expired/future timestamps. |
| Using `Thread.sleep()` for boundary tests | Slow, flaky tests tied to CI scheduling. | Use `Clock.fixed` and assert exact boundaries. |
| Gateway rewriting headers/paths/bodies without contract | Signer and verifier compute different canonical bytes. | Test end-to-end through properly configured proxies. |
| Using nonce as business idempotency key | Retries may cause duplicate side effects or semantically wrong blocks. | Design dedicated idempotency for side effects. |

## 15. Design and Review Checklist

- [ ] Timestamp is a mandatory field in the canonical request and protected by the MAC.
- [ ] Grammar, timezone, unit, precision, and header canonicalization rules are clearly published.
- [ ] Missing, empty, malformed, duplicate headers, non-existent calendar dates, future, and expired values are handled per policy.
- [ ] `maxPast` and `maxFuture` have explicit boundaries; use UTC `Clock` rather than host timezone.
- [ ] Authentication failures return consistent public errors; `403` is reserved for authenticated requests lacking permission.
- [ ] MAC signatures are verified using the exact key bound to client/tenant, accounting for key rotation and revoked keys.
- [ ] Both timestamp and nonce are checked; nonces use atomic claims with TTL covering the full window.
- [ ] When the replay store fails, the system fails closed rather than admitting requests.
- [ ] Test signers sign the **exact timestamp under test**, never altering headers post-signing to simulate expiry.
- [ ] Integration tests prove handlers do not execute on invalid timestamps, while valid requests reach handlers.
- [ ] Multi-node environments have synchronized clocks; monitor clock skew, gateway latency, and replay metrics.
- [ ] Gateways/proxies preserve canonical inputs or verify HMAC at the defined trust boundary.
- [ ] Logs, responses, and metrics never leak secrets, full signatures, raw nonces, or sensitive credential states.

## 16. Self-Check Questions

1. How should a request with a valid HMAC but a timestamp 20 minutes old be handled if the past window is 5 minutes?
2. Why does signing the timestamp without a nonce still fail to fully prevent replay?
3. When allowing 30 seconds future skew and 5 minutes past, why can a fixed 5-minute replay TTL be insufficient?
4. Why can `2026-11-28T03:00:00Z` and `2026-11-28T10:00:00+07:00` represent the same instant yet not both be valid under the same canonical contract?
5. Why must we distinguish `401` expired timestamp from `403` insufficient authority?
6. If a test mutates a timestamp to expired while keeping the old MAC, what does a `401` result actually prove?
7. Two backends with 40-second clock skew receive the same request near the boundary; which test catches this?
8. When the nonce store is down, should we skip nonce checking to keep a payment endpoint available?
9. Key is revoked, yet the timestamp is in-window and the MAC matches the old secret: should the request authenticate?
10. When a client receives 401, why can it not merely update the timestamp header and resend the old signature?

**Key takeaway:** An invalid timestamp is an **HMAC request authentication failure** that must be governed by a clear signing grammar and trusted server `Clock`. Even a valid timestamp still requires a matching MAC, an unused nonce, an active key, and separate authorization rules. Returning uniform public errors, testing time boundaries, and validating replay TTL across multiple nodes protect systems against replay and real-world clock drift.
