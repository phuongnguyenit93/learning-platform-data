# Do Not Log Secrets: Protecting Shared Secrets in HTTP HMAC Authentication

An HMAC request may implement the algorithm and canonicalization properly, yet the system still becomes insecure if **the shared secret is written to logs**. For example, a developer enables HTTP client debug mode, passes an entire `Credential` object to a logger, or logs an exception containing connection configuration. Those logs then flow to centralized logging, APM, tracing, support tickets, backups, and teams with far broader read access than secret usage permissions.

With **HMAC request authentication**, anyone holding the shared secret can generate **valid signatures for new requests** while the credential remains valid. Rotating the Key ID, enabling HTTPS, or adding nonces **cannot save a secret that has already leaked**: an attacker with the secret can generate fresh timestamps/nonces and re-sign. Therefore, **never logging secrets** is part of secret management design, not a cosmetic logger preference.

This lesson belongs to the **Secret management** chapter, topic **Do not log secrets**, in module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`. The module designs HTTP request authentication using HMAC with a shared secret and a canonical request signing method, URI, headers, or body per contract; practices signature verification, timestamp/nonce replay protection, key rotation, proxy/gateway testing, and distinguishing **authentication** from **authorization**. This lesson focuses on identifying **all logging and telemetry leak paths**, emitting safe audit records, testing for non-leakage, and responding when leaks occur.

## 1. Learning Objectives

After this lesson, you can:

1. Properly classify **shared secrets**, Key IDs, client IDs, nonces, timestamps, HMAC signatures, raw/canonical requests, bodies, and other tokens by sensitivity.
2. Explain why leaking a shared secret enables **forging new requests**, while leaking an entire signed request enables **replay** while still fresh.
3. Control logging points across **client SDKs, API gateways, Java HTTP filters, service meshes, application loggers, exception handlers, APM/tracing, metrics, CI, and secret managers**.
4. Prefer **typed audit allowlists** and strip sensitive data **before** it reaches the logger, rather than relying solely on regex redaction at the log collector.
5. Design correlation using **server-generated request IDs**, status/reason codes, route codes, policy versions, and **HMAC fingerprints with a dedicated audit key** when grouping credentials.
6. Write a **self-contained Java 17 demo** featuring HMAC-SHA256, signed Key ID/timestamp/nonce/body, a simulated nonce store, a safe audit sink, and tests verifying canary non-leakage.
7. Build a test matrix covering negative/positive paths, debug modes, concurrency, key rotation, error paths, proxies/gateways, and leak incident response.
8. Separate log security from authentication, replay protection, authorization, encryption keys, and retention policies.

## 2. Data Classification: What Must Never Be Logged?

Not every value in HTTP HMAC is a secret. However, **“not a secret” does not mean “safe to log freely.”** Values may be customer identifiers, private data, replay material for attackers, or infrastructure configuration clues.

| Data | Role | Default logging policy |
| --- | --- | --- |
| **Shared HMAC secret bytes** | Key to compute/verify `HmacSHA256`. | **NEVER log** in raw, UTF-8, hex, Base64, JSON, or any representation. |
| Secret manager/KMS credentials, Vault access tokens | Permission to read/use shared secrets. | **Never log**; severity can match leaking the secret itself. |
| Private keys, passwords, API tokens, cookie/session tokens | Other credentials in the same application. | **Never log**. |
| **Full HMAC signature** (`X-Signature`) | MAC of a specific request. | **Do not log by default**; combined with full request it enables replay in window. |
| **Full signed HTTP request** | Method, target, headers, timestamp, nonce, signature, body. | **Never log** full raw request; may contain sensitive data and replay material. |
| Canonical request bytes | Signed input; may contain URI/query/body digest, signed headers. | **Never log raw**; fields may hold PII or identifying details. |
| Raw body / Authorization header / cookies | Business payloads / other credentials. | **Do not log by default**, even though not the HMAC secret. |
| Key ID | Lookup hint, not a cryptographic secret. | Log only when policy permits; prefer **pseudonym/fingerprint**. |
| Nonce | Anti-replay value, not a secret. | No need to log verbatim; prefer fingerprint or `REPLAY` outcome. |
| Signed timestamp | Freshness condition; not a secret. | Prefer logging **clock delta / freshness outcome** over the whole signed tuple. |
| Client ID / tenant ID | Principal metadata; may contain customer info. | Store only in ACL/retention-governed audits or as aliases. |
| Server-generated request ID | Event correlation ID, not a credential. | Generally **allowed** if safely generated and validated. |
| Route code, status enum, policy version, latency | Bounded-value operational metadata. | **Allowed** per schema and retention rules. |

### Distinguishing Secret Leaks from Signed Request Leaks

- **Shared secret leak:** an attacker can sign **new requests** with chosen method, URI, body, timestamp, and nonce, within the credential's validity and authorization scope.
- **Single signature leak:** insufficient by itself to sign arbitrary messages. Even so, logging full signatures is rarely necessary and aids request correlation.
- **Full signed request leak:** an attacker can **replay the exact request** while the timestamp remains fresh if the nonce wasn't claimed, the store has a race/retention bug, or the client uses unsafe retry mechanics.
- **Single nonce or Key ID leak:** cannot forge a valid MAC alone; still aids enumeration, correlation, or customer metadata exposure.

**Practical takeaway:** never build rules that “only mask fields named `password`.” Enforce **data classification**, allowlisted fields, and a threat model covering both **request replay** and **credential forgery**.

## 3. Exposure Surface: Where Do Secrets Travel?

The legitimate path of a shared secret should stay **very short**: ACL-protected secret source → signer/verifier inside trust boundary → JCA `Mac.init(...)`. Logs, tracing, and dashboards **do not sit** on that path.

```mermaid
flowchart LR
    V["Vault / Secret Manager"] --> C["Credential loader"]
    C --> M["JCA Mac.init(secret)"]
    M --> H["HMAC-SHA256 tag"]
    R["HTTP request fields"] --> Q["Canonical bytes"]
    Q --> H

    C -. "RISK: object dump" .-> L["App log"]
    R -. "RISK: request dump" .-> L
    M -. "RISK: exception metadata" .-> L
    L --> A["APM / central log / SIEM / backup"]
    H --> D["Verifier decision"]
    D --> S["Typed allowlisted audit event"]
    S --> A
```

| Source | Common leak pattern | Prevention at the source |
| --- | --- | --- |
| **Startup/config loader** | Dumping full `application.properties`, environment, or secret objects. | Never dump configs; classify secret refs/values and exclude from logging. |
| **Client SDK signer** | Logging credential pairs, signing contexts, request headers. | Log only outcomes, request IDs, and allowed fields; never log shared secrets, MACs, or full requests. |
| **JCA Mac/SecretKeySpec** | Exception handler logs serialized key objects/bytes. | Catch by failure class, emit reason codes; never include secrets in exception text. |
| **HTTP interceptor** | FULL/BODY/TRACE-level request/response logging. | Disable body/header dumps on HMAC routes; allowlist safe metadata. |
| **Gateway/filter** | Request dumps, debug filters, `X-Signature`, `Authorization`. | Redact/drop before capture; never pass raw request objects to loggers. |
| **Framework exception pages** | Stacktraces + request parameters, config state, nested exceptions. | Schema-based exception mappers exposing no config/secrets. |
| **APM/tracing/span events** | Auto-capturing HTTP headers, request bodies, baggage, exception messages. | Enforce attribute allowlists and collector/backend access controls. |
| **MDC/logging context** | Placing `keyId`, tokens, or full requests in ThreadLocal. | Allow only server-generated request IDs; clear MDC at request end, never store secrets. |
| **Metrics** | Credential/raw nonce as labels; crash dumps from cardinality explosions. | Low-cardinality labels: route, outcome, service/region. |
| **CI/test reports** | Printing env vars, full headers/fixtures, failing test stdout. | Use fake secrets, test canaries, masking, and artifact ACLs. |
| **Crash dumps/heap dumps** | Secret bytes in process memory written to disk. | Restrict dumps, encrypt, enforce ACLs/retention; minimize secret lifetime in RAM. |
| **Support tickets/screenshots** | Pasting raw request logs or configs containing secrets. | Use sanitized evidence templates and dedicated escalation paths. |

**Do not inspect only the Java app.** Requests can be recorded at **TLS terminators, API gateways, service meshes, reverse proxies, client HTTP libraries, and tracing exporters**. Simply removing `logger.debug(secret)` from application code still leaves other layers able to leak sensitive data.

## 4. Java Patterns to Avoid

### 4.1. Logging the Shared Secret Directly

```java
// WRONG: secret converted to String and persisted.
byte[] secret = loadSecretFromSecureSource();
logger.info("HMAC secret=" +
        new String(secret, java.nio.charset.StandardCharsets.UTF_8));
```

This bug also allocates a `String` that lingers on the heap with no controlled erasure. **Never** call `new String(secret)` or `Arrays.toString(secret)` for debugging.

### 4.2. Logging Full Credential, Signing Context, or Request Objects

```java
// WRONG: generated toString() or reflective serializers may print secrets.
logger.debug("credential={}", credential);
logger.debug("signingContext={}", signingContext);
logger.debug("request={}", request);
```

This is especially dangerous with auto-generated `toString()`, Lombok `@Data`/`@ToString`, Java `record`s holding a `String secret` component, or JSON serializers reflecting over fields. A `byte[]` in a default Java record `toString` typically prints an object reference instead of raw bytes, **yet never rely on that accident to protect secrets**: custom serializers or debuggers may still print its contents.

### 4.3. Lazy Logger Formatting Still Leaks

```java
// WRONG: whenever DEBUG is enabled, the message hits the sink.
logger.debug("key bytes: {}", hex(secret));

// WRONG: a lambda only defers formatting; it does not make it safe.
julLogger.fine(() -> "secret=" +
        java.util.Base64.getEncoder().encodeToString(secret));
```

Even while a log level is disabled, **passing a secret into a logging call** is risky because config changes, dynamic log agents, or sinks can emit it. The fix is not “wrapping in `isDebugEnabled`” — it is **never passing secrets to loggers at all**.

### 4.4. Exceptions Containing Secrets

```java
// WRONG: both exception text and stacktrace can reach APM/tickets.
throw new IllegalStateException(
        "Cannot verify credential " + credential.secret());

// WRONG: message may include raw HTTP request/config.
logger.error("HMAC failure: {}", requestAsJson, error);
```

Replace with exceptions carrying fixed **error codes and stages**, with zero sensitive values attached:

```java
// CONCEPTUAL PATTERN, not a standalone runnable class.
logger.warn("auth.verify_failed stage={} outcome={} requestId={}",
        "mac_verify", "INVALID_SIGNATURE", trustedRequestId);
return authenticationRejected();
```

When stacktraces are needed for operations, emit only exception types/call stacks from controlled classes; **never blindly log `Throwable.getMessage()`**, `cause`, or `suppressed` when dependencies may embed sensitive data in messages. In production, design errors like `SecretProviderUnavailable` with sanitized exception mapping at the source.

## 5. Allowlist Logging Instead of Relying Only on Regex Redaction

Two common approaches:

- **Blocklist/redaction:** log full objects/requests and regex-replace keys like `secret`, `password`, `Authorization` with `***`.
- **Allowlist/structured auditing:** **construct events solely** from predefined fields: request ID, route code, outcome code, elapsed time, optional credential fingerprint.

**Prefer allowlisting at the source.** Regex is only a **secondary defense** at the appender/collector, because it misses new field names, differing casing, nested JSON, Base64/hex encodings, multi-line strings, escaped Unicode, stacktraces, and values inside URIs/queries/bodies.

### Minimal Audit Schema

```json
{
  "requestId": "req-7d8040",
  "event": "hmac_request_authentication",
  "routeCode": "orders.create",
  "result": "REJECTED",
  "reason": "INVALID_SIGNATURE",
  "credentialRef": "fp-v1:7b54a0...masked",
  "elapsedMs": 4,
  "policyVersion": "HMAC-SHA256-V1"
}
```

This is **illustrative dummy data**, not a user response. The event contains no secrets, no raw Key IDs, no signed timestamps/nonces, no signatures, no raw bodies, and no canonical requests.

**Field design guidelines:**

1. `requestId` should be **server-generated**, never trusting raw `X-Request-Id` from the Internet directly; if client correlation is needed, validate format/length and record in a separate sanitized field.
2. `routeCode` uses a **trusted enum/route template**, never a raw URI query that could carry tokens/PII.
3. `reason` is a **finite enum**, never concatenating exception messages, header values, or secret references.
4. `credentialRef` is a **service-generated** pseudonym/fingerprint with enough entropy and ACLs to prevent reversal or improper linking.
5. `elapsedMs` is measured on monotonic time; contains no customer data.
6. If logging principal/tenant, require an explicit justification and data-access policy, never pulling directly from unauthenticated headers.

### Avoid Correlation via Raw Secrets or Unkeyed SHA-256

Never use `SHA256(secret)` as a public identifier, even when the HMAC secret has high entropy: a static hash creates a permanent tracker, enables offline guessing if any secret is weak, and spreads unnecessarily. Never use bare `SHA256(keyId)` when the Key ID space is small or enumerable. When correlating events is truly required, use **HMAC with a dedicated audit key**, truncated and restricted to authorized contexts:

\[
\mathrm{credentialFp} =
\operatorname{Truncate}_{128}(
  \operatorname{HMAC}_{\mathrm{SHA256}}
  (K_{\mathrm{audit}},\,\mathrm{UTF8}(\text{audience}\parallel\text{keyId})))
\]

In real implementations, serialization of audience/keyId must be **unambiguous** (e.g., length-prefixed) and the audit key must be distinct from **every client shared secret**, with its own rotation, ACL, and retention policies. Fingerprints are **not request signatures** and must never authenticate clients.

### Do Not Turn the Log Pipeline Into a “Shadow Credential Store”

If collectors receive **full requests and raw secrets** and strip them only at the final stage, sensitive data has already crossed networks, buffers, and multiple services. Even if dashboards hide it, log transport, retry queues, staging storage, or crash artifacts may retain originals. Block sensitive data **before events leave the process**, not merely in the UI.

## 6. Secret Lifecycle Management in Java and Secret Managers

**Not logging secrets** is essential but insufficient: secrets still must be generated/provisioned, used, rotated, and revoked properly.

### Minimal Path

```text
Secret manager / HSM / KMS HMAC key
    → credential loader or MAC service (least privilege)
    → HmacSHA256 signing / verification
    → never emit secret to loggers, tracing, HTTP bodies, or metrics
    → revoke/rotate as needed, bound in-memory copy lifetime
```

- **Secret generation:** use a CSPRNG with sufficient length/entropy per policy (e.g., **32 random bytes** for HMAC-SHA256). This is an illustrative provisioning policy, not a JDK `SecretKeySpec` requirement forcing 32 bytes.
- **Secret storage:** inside an ACL- and audit-protected secret manager/HSM/KMS; never commit to Git, bake into Docker images, put in production test fixtures, or share in plaintext YAML.
- **Secret loading:** use a secure credential provider; if HSM/KMS can compute HMACs without exporting keys, evaluate its API capabilities and latency/quotas.
- **Memory:** `byte[]` can be cleared with `Arrays.fill` after use, yet JVM/JCA/libraries may have created **copies**; never promise total heap erasure. `String`s are hard to clear reliably, so avoid creating them from secrets unnecessarily.
- **Rotation:** issue **new key ID + new secret**, overlap per policy, distribute credential pairs atomically, revoke old keys, and never log secrets A/B during transition.
- **Permissions:** services only read/use secrets needed for their audience/tenant; secret caches enforce bounded TTLs and invalidation meeting revocation SLAs.

### Can Key IDs Be Logged?

`X-Key-Id` is a **lookup hint**, not a secret. Yet it can expose partner names, environments, or rotation schedules. In general logs, prefer **approved aliases** or credential fingerprints and avoid high-cardinality raw Key ID metric labels. When exact investigations are necessary, write to a protected audit store rather than flooding general application logs.

### Do Not Log Full Requests When HMAC Verification Fails

When expected MACs mismatch, many developers print:

```text
receivedCanonical=...
expectedHmac=...
suppliedSignature=...
sharedSecret=...
```

That is the wrong debugging approach. Instead log:

```text
requestId=<server-generated>
scheme=HMAC-SHA256-V1
stage=verify_mac
result=INVALID_SIGNATURE
credentialFingerprint=<audit-fp-if-allowed>
bodySizeBucket=1-8KiB
routeCode=orders.create
```

When test vectors are needed, use **fake secrets and non-sensitive payloads in a sandbox**, never exporting production data into artifacts. To diagnose production mismatches, track **violated constraints** as enums, or use keyed fingerprints in authorized audit workflows without exposing raw inputs.

## 7. Controlling Logs in HTTP Clients and Signer SDKs

The client is where the HMAC shared secret meets **requests about to be signed**. Many HTTP libraries include debug modes printing headers/bodies; enabling them in production leaks `X-Signature`, nonces, timestamps, cookies, and bodies.

### Configurations That Frequently Cause Leaks

| Component | Risk when debugging | Control recommendation |
| --- | --- | --- |
| **Java `HttpClient`** and custom instrumentation | Wrappers/interceptors auto-log request headers/bodies; signer contexts hold secrets. | Disable raw request dumps; log only action codes, request IDs, route templates. |
| **OkHttp** logging interceptor | HEADERS/BODY levels record signed headers and payloads. | Never enable verbose levels on production HMAC endpoints; avoid logging bodies/`X-Signature`. |
| **Feign** full logging | Can print request/response headers/bodies. | Use restricted log levels; separate auditing from full HTTP logging. |
| **RestTemplate/WebClient** interceptors | May record bodies and headers post-signing. | Build interceptors extracting only allowlisted metadata; test proxy/client behavior. |
| **Reactor Netty wiretap** | Logs raw transport frames when verbose mode is active. | Lock down log levels and wiretapping in live environments. |
| **SDK retry diagnostics** | Retries log `"send request: " + request` repeatedly, preserving signed tuples. | Log attempt IDs, reason enums, and delays — never dump request objects. |

Behavior varies across library versions, so **verify the exact version you run**. Never rely solely on a log-level name to guarantee bodies are omitted.

### Example: Sending Requests Without Logging Signing Data

```java
// Integration snippet: signer, bodyBytes, and URI follow the contract.
byte[] bodyBytes = jsonSerializer.writeValueAsBytes(orderData);
SigningCredential pair = credentialProvider.currentSnapshot();
String timestamp = clock.instant()
        .truncatedTo(java.time.temporal.ChronoUnit.SECONDS).toString();
String nonce = nonceGenerator.newNonce();

String signature = signer.sign("POST", target, pair.keyId(),
        timestamp, nonce, bodyBytes, pair.secret());

java.net.http.HttpRequest request =
        java.net.http.HttpRequest.newBuilder(uri)
        .header("Content-Type", "application/json")
        .header("X-Key-Id", pair.keyId())
        .header("X-Timestamp", timestamp)
        .header("X-Nonce", nonce)
        .header("X-Signature", signature)
        .POST(java.net.http.HttpRequest.BodyPublishers.ofByteArray(bodyBytes))
        .build();

// Log ONLY app-controlled IDs and minimal state.
logger.info("client.http attemptCreated route=orders.create "
        + "status=SIGNED");
```

`jsonSerializer`, `credentialProvider`, `nonceGenerator`, and `signer` are **hypothetical components**, not built-in JDK APIs. Key takeaways: **the credential pair must be an atomic snapshot**, the body is serialized once, and **neither `pair`, `signature`, `bodyBytes`, nor `request` is logged**.

Retries after timeouts must generate a **fresh timestamp/nonce/signature** per contract while keeping any `Idempotency-Key` unchanged for the same business intent. **Never log full requests to trace retries**: use SDK-generated request/attempt IDs and retry reason enums.

## 8. Controlling Logs at Gateways, Servlets, and APM/Tracing

### Gateways Must Not Turn Signed Requests Into Log Artifacts

```text
Client
  → TLS terminator / CDN
  → API Gateway / WAF
  → Java Servlet / Spring filter
  → HMAC verifier
  → Authorization
  → Backend / business
```

At every layer, ask:

1. Are **request capture** or **wire logs** recording headers/bodies enabled?
2. Does any logger record `X-Key-Id`, `X-Timestamp`, `X-Nonce`, and `X-Signature` **together**?
3. Are `Authorization`, `Cookie`, `Set-Cookie`, or personal data in queries/bodies being logged?
4. Are full exception snapshots, request objects, or trace spans capturing signed data?
5. Does data flow to **third-party observability vendors**, backups, test environments, or support exports?
6. Does every layer enforce an **allowlist at the source**, rather than masking only on dashboards?

Some frameworks ship **request logging filters**, **`CommonsRequestLoggingFilter`**, or verbose header/form dumps. Never enable full payload/header logging on production HMAC endpoints; when observability is needed, use a **dedicated security audit filter** emitting pre-filtered events. Enforce this via configuration tests, because changing a log level during an outage can expose secrets.

### APM, OpenTelemetry, and MDC

- Record only safe span attributes like `http.route` (template), `http.request.method`, status, or allowed internal security outcomes.
- Never attach raw `url.query`, full header maps, bodies, secrets, or canonical requests to span attributes, events, or baggage.
- `MDC` holds only server-generated request/trace IDs and allowlisted metadata. Clear the context at request completion; watch thread pools and async/reactive context propagation.
- Automatically exported `Throwable`s can carry credentials inside messages even if app code never calls a logger directly.
- Sampling **is not** secret protection: even one sampled request can expose secrets completely.

**Important:** if the gateway verifies requests and forwards an authenticated principal to the backend, use only a trusted internal channel and strip client-supplied identity headers. HMAC authentication does not remove the need for authorization by principal, tenant, resource, and scope.

## 9. Controlled Auditing and Debugging Strategy

Instead of dumping “everything signed” on errors, define **a fixed-schema event set** around decision points:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as HTTP ingress
    participant V as HMAC verifier
    participant N as Nonce store
    participant L as Safe audit sink

    C->>G: Signed HTTP request
    G->>G: Parse, reject duplicates/framing errors
    G->>V: Request view (not a log payload)
    V->>V: Exact credential lookup, canonical HMAC
    V->>V: Signed timestamp freshness
    V->>N: Atomically claim signed nonce
    N-->>V: Claimed / exists / unavailable
    V->>L: routeCode, requestId, decision enum, latency, audit key fingerprint
    Note right of L: NO full secret, MAC, raw body, nonce, or request
    V-->>G: Authenticated / Rejected / Unavailable
```

### Audit Rules by Outcome

| Internal outcome | What to log for operations? | What must NEVER be logged? |
| --- | --- | --- |
| `INVALID_CREDENTIAL` | Reason enum, route, verifier ID, count, optional audit fingerprint. | Raw customer-named Key ID, secret reference, or secret. |
| `INVALID_SIGNATURE` | `stage=mac_verify`, outcome, latency, policy version. | Expected MAC, supplied MAC, canonical string, or secret. |
| `NOT_FRESH` | **Bucketed** clock delta, outcome, route. | Complete timestamp+nonce+signature+body tuple. |
| `NONCE_REPLAY` | Claim result `EXISTS`, request ID, route, region, fingerprint if allowed. | Full nonce/raw request and full signature. |
| `REGISTRY_UNAVAILABLE` | Dependency code, region, retry/timeout class, correlation ID. | Provider configs/secrets, sensitive internal URLs, raw exception messages. |
| `NONCE_STORE_UNAVAILABLE` | Store code, fail-closed outcome, aggregate metrics. | Raw replay key containing nonce, credential data. |
| `AUTHENTICATED` | Route, outcome, principal pseudonym if audit requires. | Shared secret, body/signature, raw credential object. |
| `AUTHORIZATION_DENIED` | Resource template, scope policy code, trusted principal pseudonym. | Secrets, body PII, client-supplied identity headers. |

**Never use an `AUTHENTICATED` log to conclude the caller was authorized to act.** It confirms cryptographic authentication + freshness/replay checks; **authorization** still checks method, resource, tenant, and scope. Meanwhile, idempotency handles business intent when a client sends a **valid new attempt** after a timeout.

### When You Must Debug Byte Mismatches

Across heterogeneous languages, bugs commonly hide in whitespace, LF/CRLF, header casing/values, raw URI/query, JSON serialization, and `Content-Encoding`. Use:

- **Non-secret test vectors**: fake secret, sample method/URI, headers, raw body, expected canonical UTF-8 hex, expected HMAC.
- Correlation IDs in audits to compare **protocol versions** and reason enums across gateway/backend.
- **Dedicated-audit-key** fingerprints when comparing production events within authorized boundaries; never distribute raw canonical bytes or secrets.
- Tests traversing the **real proxy/gateway** using sandbox data and dedicated test credentials.

Never ask a client to paste their shared secret into a ticket “so the server team can test HMAC,” as that distributes secrets outside the key management system.

## 10. Java 17: HMAC Verifier Emitting Safe Audits and Non-Leakage Tests

The example below is a **self-contained Java 17 program**, JDK-only. Its primary goal is verifying **secret data never flows to the logger**, even when requests fail or dependencies go down.

The demo uses illustrative contract `HMAC-SHA256-V1`:

| Component | Rule |
| --- | --- |
| Algorithm | `HmacSHA256`, **full 32-byte tag**. |
| Audience | `orders-api-prod`, fixed line in canonical string. |
| Method/target | `POST` and `/v1/orders?channel=partner`. |
| `Content-Type` | `application/json`, no content encoding accepted in demo. |
| `X-Key-Id` | Lowercase ASCII, looks up one ACTIVE credential in registry. |
| `X-Timestamp` | UTC `YYYY-MM-DDTHH:mm:ssZ`, fresh within ±300 seconds. |
| `X-Nonce` | 16 CSPRNG bytes, unpadded Base64URL (22 chars); claimed once. |
| Body | SHA-256 of **raw body bytes**, lowercase hex. |
| Canonical bytes | UTF-8, LF-separated, no trailing LF. |
| `X-Signature` | `v1=` + standard padded Base64 of 32-byte HMAC. |
| Audit | **Only** server request ID, route enum, decision enum, elapsedMs, and credential HMAC fingerprint using a **dedicated audit key**. |

Canonical request:

```text
HMAC-SHA256-V1
orders-api-prod
POST
/v1/orders?channel=partner
content-type:application/json
x-key-id:partner-a-202611
x-timestamp:2026-11-28T02:00:00Z
x-nonce:<NONCE_BASE64URL>
sha256:<LOWERCASE_HEX_SHA256_RAW_BODY>
```

`<...>` are placeholders. The canonical string itself **must never enter the audit log**.

### Full Source Code

Save as `SafeHmacAuditDemo.java`:

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Base64;
import java.util.Collections;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import java.util.logging.Logger;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class SafeHmacAuditDemo {
    private static final String SCHEME = "HMAC-SHA256-V1";
    private static final String AUDIENCE = "orders-api-prod";
    private static final String TARGET = "/v1/orders?channel=partner";
    private static final String TYPE = "application/json";
    private static final String SIG_PREFIX = "v1=";
    private static final String ROUTE = "orders.create";
    private static final long WINDOW_SECONDS = 300;
    private static final long MARGIN_SECONDS = 30;

    private SafeHmacAuditDemo() {}

    public enum Decision {
        AUTHENTICATED, INVALID_REQUEST, INVALID_CREDENTIAL,
        INVALID_SIGNATURE, NOT_FRESH, NONCE_REPLAY, UNAVAILABLE
    }

    public record Outcome(Decision decision, String principal) {
        public Outcome {
            if ((decision == Decision.AUTHENTICATED)
                    != (principal != null)) {
                throw new IllegalArgumentException(
                        "Invalid authentication outcome");
            }
        }
        // Defense in depth: prevent accidental principal disclosure.
        @Override
        public String toString() {
            return "Outcome[decision=" + decision + "]";
        }
    }

    public record Credential(
            String keyId, String principalId, String audience,
            boolean active, byte[] secret) {
        public Credential {
            secret = secret.clone();
        }
        @Override
        public byte[] secret() {
            return secret.clone();
        }
        // Never rely on automatically generated record toString()
        // as a log sanitization policy.
        @Override
        public String toString() {
            return "Credential[REDACTED]";
        }
    }

    public record RequestView(
            String method, String target, String contentType,
            boolean contentEncodingPresent, String keyId,
            String timestamp, String nonce, byte[] body,
            String signature) {
        public RequestView {
            if (body != null) {
                body = body.clone();
            }
        }
        @Override
        public byte[] body() {
            return body == null ? null : body.clone();
        }
        @Override
        public String toString() {
            return "RequestView[REDACTED]";
        }
    }

    public record AuditEvent(
            String requestId, String routeCode, Decision decision,
            String credentialFp, long elapsedMs) {
        // Every field is generated/validated by trusted code:
        // no raw user headers, body, MAC, nonce, or secret.
        public String safeLine() {
            return "event=hmac_auth"
                    + " request_id=" + requestId
                    + " route_code=" + routeCode
                    + " decision=" + decision
                    + " credential_fp=" + credentialFp
                    + " elapsed_ms=" + elapsedMs;
        }
        @Override
        public String toString() {
            return safeLine();
        }
    }

    public interface AuditSink {
        void accept(AuditEvent event);
    }

    /** For isolated test runs only; contains sanitized lines. */
    public static final class MemoryAudit implements AuditSink {
        private final List<String> lines =
                Collections.synchronizedList(new ArrayList<>());

        @Override
        public void accept(AuditEvent event) {
            lines.add(event.safeLine());
        }

        public String snapshot() {
            synchronized (lines) {
                return String.join("\n", lines);
            }
        }

        public int size() {
            synchronized (lines) {
                return lines.size();
            }
        }
    }

    /** Example production-facing adapter for sanitized events. */
    public static final class JulAudit implements AuditSink {
        private final Logger logger =
                Logger.getLogger(SafeHmacAuditDemo.class.getName());

        @Override
        public void accept(AuditEvent event) {
            // No generic request/credential object ever reaches logger.
            logger.info(event.safeLine());
        }
    }

    public static class RegistryUnavailable extends Exception {}
    public static class NonceUnavailable extends Exception {}

    public interface CredentialRegistry {
        Credential find(String keyId) throws RegistryUnavailable;
    }

    public static final class LocalRegistry
            implements CredentialRegistry {
        private final Map<String, Credential> entries;
        private final boolean unavailable;

        public LocalRegistry(
                Map<String, Credential> entries, boolean unavailable) {
            this.entries = Map.copyOf(entries);
            this.unavailable = unavailable;
        }

        @Override
        public Credential find(String keyId)
                throws RegistryUnavailable {
            if (unavailable) {
                throw new RegistryUnavailable();
            }
            return entries.get(keyId);
        }
    }

    public interface NonceStore {
        boolean claimIfAbsent(
                String key, Instant expiry, Instant now)
                throws NonceUnavailable;
    }

    /** One-JVM demo. Production requires shared atomic nonce store. */
    public static final class LocalNonceStore implements NonceStore {
        private final Map<String, Instant> used = new HashMap<>();

        @Override
        public synchronized boolean claimIfAbsent(
                String key, Instant expiry, Instant now) {
            used.entrySet().removeIf(
                    e -> !e.getValue().isAfter(now));
            if (!expiry.isAfter(now) || used.containsKey(key)) {
                return false;
            }
            used.put(key, expiry);
            return true;
        }

        public synchronized int entries() {
            return used.size();
        }
    }

    private static boolean validKeyId(String keyId) {
        return keyId != null
                && keyId.matches("[a-z0-9][a-z0-9._-]{0,63}");
    }

    private static boolean validNonce(String value) {
        if (value == null || value.length() != 22) {
            return false;
        }
        try {
            byte[] bytes = Base64.getUrlDecoder().decode(value);
            return bytes.length == 16
                    && Base64.getUrlEncoder().withoutPadding()
                            .encodeToString(bytes).equals(value);
        } catch (IllegalArgumentException invalid) {
            return false;
        }
    }

    private static Instant parseTimestamp(String text) {
        if (text == null || !text.matches(
                "[0-9]{4}-[0-9]{2}-[0-9]{2}T"
                + "[0-9]{2}:[0-9]{2}:[0-9]{2}Z")) {
            throw new IllegalArgumentException("Bad timestamp format");
        }
        try {
            Instant parsed = Instant.parse(text);
            if (!parsed.toString().equals(text)) {
                throw new IllegalArgumentException(
                        "Timestamp is not canonical");
            }
            return parsed;
        } catch (DateTimeParseException invalid) {
            throw new IllegalArgumentException(
                    "Invalid timestamp value", invalid);
        }
    }

    private static boolean validShape(RequestView r) {
        if (r == null || !"POST".equals(r.method())
                || !TARGET.equals(r.target())
                || !TYPE.equals(r.contentType())
                || r.contentEncodingPresent()
                || !validKeyId(r.keyId())
                || !validNonce(r.nonce())
                || r.body() == null || r.body().length > 8192) {
            return false;
        }
        try {
            parseTimestamp(r.timestamp());
            return true;
        } catch (IllegalArgumentException invalid) {
            return false;
        }
    }

    private static byte[] canonicalBytes(RequestView r)
            throws GeneralSecurityException {
        String digest = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256")
                        .digest(r.body()));
        String canonical = String.join("\n",
                SCHEME, AUDIENCE, r.method(), r.target(),
                "content-type:" + r.contentType(),
                "x-key-id:" + r.keyId(),
                "x-timestamp:" + r.timestamp(),
                "x-nonce:" + r.nonce(),
                "sha256:" + digest);
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] mac(byte[] key, byte[] message)
            throws GeneralSecurityException {
        // 32 bytes is a DEMO provisioning policy, not a JCA rule.
        if (key == null || key.length < 32) {
            throw new GeneralSecurityException(
                    "Invalid HMAC credential configuration");
        }
        Mac instance = Mac.getInstance("HmacSHA256");
        instance.init(new SecretKeySpec(key, "HmacSHA256"));
        return instance.doFinal(message);
    }

    /** Safe to use on decoded full tag bytes, never on strings. */
    private static byte[] decodeSignature(String wire) {
        if (wire == null || wire.length() != 47
                || !wire.startsWith(SIG_PREFIX)) {
            return null;
        }
        String encoded = wire.substring(SIG_PREFIX.length());
        if (!encoded.matches("[A-Za-z0-9+/]{43}=")) {
            return null;
        }
        try {
            byte[] decoded = Base64.getDecoder().decode(encoded);
            return decoded.length == 32
                    && Base64.getEncoder().encodeToString(decoded)
                            .equals(encoded) ? decoded : null;
        } catch (IllegalArgumentException invalid) {
            return null;
        }
    }

    /** HMAC audit key must be independent of every client secret. */
    private static String credentialFingerprint(
            byte[] auditKey, String keyId) {
        if (!validKeyId(keyId)) {
            return "unavailable";
        }
        try {
            // Newline is unambiguous because keyId grammar forbids it;
            // audience is a fixed trusted constant in this demo.
            byte[] data = (AUDIENCE + "\n" + keyId)
                    .getBytes(StandardCharsets.UTF_8);
            byte[] tag = mac(auditKey, data);
            return HexFormat.of().formatHex(
                    Arrays.copyOf(tag, 16));
        } catch (GeneralSecurityException providerUnavailable) {
            // Do not leak the exception text or the key itself.
            return "unavailable";
        }
    }

    private static Outcome finish(
            Decision decision, String principal, String requestId,
            String keyId, long startedNanos,
            byte[] auditKey, AuditSink audit) {
        long elapsedMs = Math.max(0L,
                TimeUnit.NANOSECONDS.toMillis(
                        System.nanoTime() - startedNanos));
        AuditEvent event = new AuditEvent(
                requestId, ROUTE, decision,
                credentialFingerprint(auditKey, keyId), elapsedMs);
        audit.accept(event);
        return new Outcome(decision, principal);
    }

    /**
     * Requires trusted HTTP ingress to reject duplicates, bad framing,
     * smuggling and ambiguous routing BEFORE constructing RequestView.
     */
    public static Outcome verify(
            RequestView request, CredentialRegistry registry,
            NonceStore nonceStore, Clock clock,
            byte[] auditKey, AuditSink audit) {
        long started = System.nanoTime();
        // A server-controlled request ID, never a client header.
        String requestId = UUID.randomUUID().toString();
        String keyId = request == null ? null : request.keyId();

        if (!validShape(request)) {
            return finish(Decision.INVALID_REQUEST, null,
                    requestId, keyId, started, auditKey, audit);
        }

        Credential credential;
        try {
            credential = registry.find(request.keyId());
        } catch (RegistryUnavailable unavailable) {
            return finish(Decision.UNAVAILABLE, null,
                    requestId, keyId, started, auditKey, audit);
        }

        if (credential == null || !credential.active()
                || !AUDIENCE.equals(credential.audience())
                || !request.keyId().equals(credential.keyId())) {
            return finish(Decision.INVALID_CREDENTIAL, null,
                    requestId, keyId, started, auditKey, audit);
        }

        byte[] supplied = decodeSignature(request.signature());
        if (supplied == null) {
            return finish(Decision.INVALID_SIGNATURE, null,
                    requestId, keyId, started, auditKey, audit);
        }

        byte[] keyCopy = credential.secret();
        try {
            byte[] expected = mac(keyCopy, canonicalBytes(request));
            if (!MessageDigest.isEqual(expected, supplied)) {
                return finish(Decision.INVALID_SIGNATURE, null,
                        requestId, keyId, started, auditKey, audit);
            }
        } catch (GeneralSecurityException providerUnavailable) {
            return finish(Decision.UNAVAILABLE, null,
                    requestId, keyId, started, auditKey, audit);
        } finally {
            // Best effort: other JVM/JCA copies may still exist.
            Arrays.fill(keyCopy, (byte) 0);
        }

        Instant now = clock.instant();
        Instant signedTime = parseTimestamp(request.timestamp());
        if (signedTime.isBefore(now.minusSeconds(WINDOW_SECONDS))
                || signedTime.isAfter(now.plusSeconds(WINDOW_SECONDS))) {
            return finish(Decision.NOT_FRESH, null,
                    requestId, keyId, started, auditKey, audit);
        }

        String replayKey = "replay:v1:" + AUDIENCE + ":"
                + credential.keyId() + ":" + request.nonce();
        Instant expiry = signedTime.plusSeconds(
                WINDOW_SECONDS + MARGIN_SECONDS);
        try {
            if (!nonceStore.claimIfAbsent(replayKey, expiry, now)) {
                return finish(Decision.NONCE_REPLAY, null,
                        requestId, keyId, started, auditKey, audit);
            }
        } catch (NonceUnavailable unavailable) {
            return finish(Decision.UNAVAILABLE, null,
                    requestId, keyId, started, auditKey, audit);
        }

        // Only after MAC, freshness and nonce claim is principal trusted.
        return finish(Decision.AUTHENTICATED, credential.principalId(),
                requestId, keyId, started, auditKey, audit);
    }

    private static String nonce(SecureRandom random) {
        byte[] raw = new byte[16];
        random.nextBytes(raw);
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(raw);
    }

    /** Fixture signer. No actual production secret should be used. */
    public static RequestView signForTest(
            Credential credential, String timestamp,
            String nonce, byte[] body)
            throws GeneralSecurityException {
        RequestView unsigned = new RequestView(
                "POST", TARGET, TYPE, false, credential.keyId(),
                timestamp, nonce, body, null);
        if (!validShape(unsigned)) {
            throw new IllegalArgumentException("Invalid test request");
        }
        byte[] keyCopy = credential.secret();
        String signature;
        try {
            signature = SIG_PREFIX + Base64.getEncoder()
                    .encodeToString(mac(keyCopy, canonicalBytes(unsigned)));
        } finally {
            Arrays.fill(keyCopy, (byte) 0);
        }
        return new RequestView(
                unsigned.method(), unsigned.target(),
                unsigned.contentType(), false, unsigned.keyId(),
                unsigned.timestamp(), unsigned.nonce(),
                unsigned.body(), signature);
    }

    private static void expect(Decision want, Outcome actual) {
        if (actual.decision() != want) {
            throw new AssertionError(
                    "Expected " + want + " but got " + actual.decision());
        }
        if (want != Decision.AUTHENTICATED
                && actual.principal() != null) {
            throw new AssertionError("Principal leaked on auth failure");
        }
    }

    private static void requireAbsent(
            String logs, String forbidden, String label) {
        if (forbidden != null && !forbidden.isEmpty()
                && logs.contains(forbidden)) {
            throw new AssertionError(
                    "Sanitized audit contains forbidden " + label);
        }
    }

    public static void main(String[] args) throws Exception {
        // TEST CANARY only. It is NOT a real credential.
        String testSecretCanary =
                "LOCAL_FAKE_HMAC_SECRET_CANARY_2026_NEVER_LOG";
        byte[] testSecret = testSecretCanary
                .getBytes(StandardCharsets.UTF_8);

        // Separate TEST audit key; never reuse a client's HMAC secret.
        byte[] auditKey = new byte[32];
        Arrays.fill(auditKey, (byte) 0x5c);
        Credential active = new Credential(
                "partner-a-202611", "partner-a",
                AUDIENCE, true, testSecret);
        Credential revoked = new Credential(
                "partner-a-revoked", "partner-a",
                AUDIENCE, false, testSecret);
        LocalRegistry registry = new LocalRegistry(
                Map.of(active.keyId(), active,
                        revoked.keyId(), revoked), false);

        LocalNonceStore nonces = new LocalNonceStore();
        MemoryAudit audit = new MemoryAudit();
        Clock fixed = Clock.fixed(
                Instant.parse("2026-11-28T02:00:30Z"), ZoneOffset.UTC);
        SecureRandom random = new SecureRandom();
        String bodyCanary = "PRIVATE_FIXTURE_BODY_MARKER_67291";
        byte[] body = ("{\"note\":\"" + bodyCanary + "\"}")
                .getBytes(StandardCharsets.UTF_8);
        String timestamp = "2026-11-28T02:00:00Z";

        RequestView valid = signForTest(
                active, timestamp, nonce(random), body);
        expect(Decision.AUTHENTICATED,
                verify(valid, registry, nonces, fixed, auditKey, audit));

        // Replay must be rejected and still produce ONLY safe audit.
        expect(Decision.NONCE_REPLAY,
                verify(valid, registry, nonces, fixed, auditKey, audit));

        // Tamper body and nonce while retaining the old signature.
        RequestView tampered = new RequestView(
                valid.method(), valid.target(), valid.contentType(),
                false, valid.keyId(), valid.timestamp(), nonce(random),
                "CHANGED_PRIVATE_BODY_FIXTURE"
                        .getBytes(StandardCharsets.UTF_8),
                valid.signature());
        expect(Decision.INVALID_SIGNATURE,
                verify(tampered, registry, nonces, fixed, auditKey, audit));

        // Unknown key: no fallback, no raw key ID in output.
        RequestView unknown = new RequestView(
                valid.method(), valid.target(), valid.contentType(),
                false, "missing-key", valid.timestamp(), nonce(random),
                valid.body(), valid.signature());
        expect(Decision.INVALID_CREDENTIAL,
                verify(unknown, registry, nonces, fixed, auditKey, audit));

        // Invalid key ID must never be echoed in the audit.
        RequestView malformed = new RequestView(
                valid.method(), valid.target(), valid.contentType(),
                false, "../DO-NOT-LOG-KEY-ID", valid.timestamp(),
                nonce(random), valid.body(), valid.signature());
        expect(Decision.INVALID_REQUEST,
                verify(malformed, registry, nonces, fixed, auditKey, audit));

        // Revoked key: no authentication despite known secret.
        RequestView signedRevoked = signForTest(
                revoked, timestamp, nonce(random), body);
        expect(Decision.INVALID_CREDENTIAL,
                verify(signedRevoked, registry, nonces, fixed,
                        auditKey, audit));

        // Timestamp outside allowed window, full MAC still valid.
        RequestView expired = signForTest(
                active, "2026-11-28T01:55:29Z", nonce(random), body);
        expect(Decision.NOT_FRESH,
                verify(expired, registry, nonces, fixed, auditKey, audit));

        // Secret registry unavailable: fail closed; no exception dump.
        CredentialRegistry offline = keyId -> {
            throw new RegistryUnavailable();
        };
        RequestView fresh = signForTest(
                active, timestamp, nonce(random), body);
        expect(Decision.UNAVAILABLE,
                verify(fresh, offline, nonces, fixed, auditKey, audit));

        // Nonce store unavailable: fail closed; no raw replay key dump.
        NonceStore unavailableStore = (key, until, now) -> {
            throw new NonceUnavailable();
        };
        expect(Decision.UNAVAILABLE,
                verify(fresh, registry, unavailableStore, fixed,
                        auditKey, audit));

        String logs = audit.snapshot();
        if (audit.size() != 9
                || !logs.contains("decision=AUTHENTICATED")
                || !logs.contains("decision=NONCE_REPLAY")
                || !logs.contains("decision=UNAVAILABLE")) {
            throw new AssertionError("Missing safe audit events");
        }

        // Canary checks cover plain text, encodings, wire signature,
        // body, nonce and raw Key ID. These are NOT a complete DLP proof.
        requireAbsent(logs, testSecretCanary, "plain secret");
        requireAbsent(logs,
                Base64.getEncoder().encodeToString(testSecret),
                "base64 secret");
        requireAbsent(logs,
                HexFormat.of().formatHex(testSecret), "hex secret");
        requireAbsent(logs, bodyCanary, "raw body");
        requireAbsent(logs, valid.signature(), "full signature");
        requireAbsent(logs, valid.nonce(), "raw nonce");
        requireAbsent(logs, active.keyId(), "raw key ID");
        requireAbsent(logs, "../DO-NOT-LOG-KEY-ID",
                "malformed credential input");

        // Safe event output only: no raw request, secret or signature.
        System.out.println(logs);
        System.out.println("All safe audit canary checks passed.");
    }
}
```

### Running the Example and Understanding the Output

```text
javac SafeHmacAuditDemo.java
java SafeHmacAuditDemo
```

Audit lines will have **random and machine-dependent** values, looking like:

```text
event=hmac_auth request_id=<server-generated-uuid> route_code=orders.create decision=AUTHENTICATED credential_fp=<audit-hmac-fp> elapsed_ms=<n>
event=hmac_auth request_id=<server-generated-uuid> route_code=orders.create decision=NONCE_REPLAY credential_fp=<audit-hmac-fp> elapsed_ms=<n>
...
All safe audit canary checks passed.
```

This is a **format illustration**, not the exact output of an executed run. Within STEP 4, the code was **authored and reviewed**, not compiled/executed; use JDK 17 in a sandbox environment to verify.

**Lessons from the code:**

- `Credential` and `RequestView` override `toString()` to reduce accidental leaks. **The primary control remains allowlist auditing**, not hoping `toString()` or masking loggers catch everything.
- `verify` uses Key ID solely for credential lookup, then verifies full HMAC bytes, freshness, and nonce before returning a principal. `Outcome` carries no principal on rejection or unavailability.
- `finish` emits **one schema-bound event** with server-generated `requestId`, fixed `routeCode`, outcome enum, and credential fingerprint **HMACed with a dedicated audit key**.
- `MemoryAudit` accepts only `AuditEvent`; there is no overload taking arbitrary `Object`s or full requests/credentials.
- Exceptions `RegistryUnavailable` and `NonceUnavailable` contain no secrets in their messages. Audits record `UNAVAILABLE` rather than serializing exceptions.
- `requireAbsent` scans logs for the canary in multiple forms; **canary checks cannot prove absence of every leak path**, especially if proxy/APM logs sit outside the process.
- `Arrays.fill` only best-effort wipes the app-managed secret copy; JVM/JCA may keep internal copies. It **does not replace a secret manager**.
- `LocalNonceStore` is valid only inside **one demo JVM**; production requires a shared atomic store with safe TTL. The demo **does not demonstrate** replay protection across multiple gateways.
- `JulAudit` illustrates sending **safe events** to a real logger; the demo uses `MemoryAudit` for testing to avoid emitting test credentials to external systems.

## 11. Testing Non-Leakage: Canaries, Negative Paths, and Observability

Testing once on the happy path is insufficient. Secrets usually leak when **errors happen**, when ops enables TRACE, or when another dependency's config changes.

### Controlled Canary Testing

In a **dedicated test environment**, provision a **fake credential with an easily recognizable marker**, such as `LOCAL_FAKE_HMAC_SECRET_CANARY_2026_NEVER_LOG`. Send valid signed requests and error requests, then search for the marker across **all inspectable sinks**:

- Application stdout/stderr and rotated log files.
- API gateway/access/security logs, WAF, CDN/test ingress.
- OpenTelemetry exporters, APM span events/attributes, baggage, and exception events.
- CI/test outputs, JUnit reports, test screenshots, artifacts, and support diagnostics.
- Dead-letter queues, logging buffer/retry queues, and collector staging where authorized.
- Crash diagnostics/heap dumps, per test procedure if the system generates them.

**Never use production secrets as canaries** and never route real secrets through multiple pipelines just to “see if they get logged.”

### Testing Multiple Representations of the Same Secret

A marker can appear as:

```text
plain text:
LOCAL_FAKE_HMAC_SECRET_CANARY_2026_NEVER_LOG

hex:
<HEX_UTF8_OF_TEST_CANARY>

base64:
<BASE64_UTF8_OF_TEST_CANARY>

JSON escaped:
"secret": "LOCAL_FAKE_HMAC_SECRET_CANARY_2026_NEVER_LOG"

array:
[76, 79, 67, ...]   # bytes, illustrative
```

Beyond searching literal markers, have the test harness generate **hex/Base64 of the fake secret** and match those too. Still, pattern-based DLP cannot catch everything: secrets may be split, double-encoded, truncated, obfuscated, or sent to uncollected sinks. Therefore **reviewing data flow at the source remains more important than log search alone**.

### Mandatory Negative Test Scenarios

| Test ID | Scenario | Expected |
| --- | --- | --- |
| `LOG-01` | Valid signed HMAC request. | Audit records outcome and request ID; **no secret/MAC/raw body**. |
| `LOG-02` | Malformed Base64 request signature. | Emits `INVALID_SIGNATURE`; never logs full header/signature. |
| `LOG-03` | Bad MAC after body modification. | Logs neither expected/supplied MAC nor canonical bytes. |
| `LOG-04` | Nonexistent Key ID. | Generic authentication event; no sensitive raw Key ID or secret ref. |
| `LOG-05` | Malformed Key ID with newline/JSON control chars. | Ingress rejects; never logs raw attacker input or allows log injection. |
| `LOG-06` | Credential REVOKED/EXPIRED. | Never logs old secret in errors/stacktraces. |
| `LOG-07` | Registry/secret manager timeout. | Fail closed; event carries dependency reason code, never dumps config/exception containing secrets. |
| `LOG-08` | JCA `InvalidKeyException` or provider unavailable. | Sanitize exception; never log `SecretKeySpec`/key material. |
| `LOG-09` | Nonce replay. | Outcome `NONCE_REPLAY`; never logs raw nonce/full request. |
| `LOG-10` | Nonce store timeout/Redis failover. | Fail closed; never logs raw replay key containing nonce. |
| `LOG-11` | Clock skew/expired timestamp. | Bucketed outcome/offset; never logs enough signed tuple to replay. |
| `LOG-12` | Key rotation A→B in client SDK. | Never logs secrets A/B, credential snapshots, or config diffs. |
| `LOG-13` | Client receives 401 with DEBUG/TRACE enabled. | Debug logs omit request headers/body and secrets. |
| `LOG-14` | API gateway enables access request logging. | Does not capture `X-Signature`, `Authorization`, `Cookie`, or body. |
| `LOG-15` | HTTP/1.1 → HTTP/2/3, proxy header rewrites. | Logs hold only allowlisted route/status; never dump signed headers. |
| `LOG-16` | Spring/HTTP request logging filter accidentally enabled. | Config test catches violation or filter blocks credential capture. |
| `LOG-17` | Exception mapper returns HTTP 500. | Client response and APM omit secrets/canonical requests. |
| `LOG-18` | MDC request context across thread pool. | Server IDs only, properly cleared; no prior request data leaks. |
| `LOG-19` | Metrics exporter across many Key IDs. | Raw key IDs/nonces excluded from labels; no high-cardinality leak. |
| `LOG-20` | Signed request attached to support ticket/export. | Sanitized **before export**; full requests blocked. |
| `LOG-21` | Secret leaks in Java record `toString()` or JSON debug serializer. | Test catches object dumps and redacts at the source. |
| `LOG-22` | Fake secret logged as hex/Base64. | Canary scanner flags violation and fails CI. |
| `LOG-23` | Full signature + nonce + timestamp printed together. | Security policy fails; reduces replay harvesting risk. |
| `LOG-24` | Audit fingerprint uses dedicated key across rotation. | Exposes no raw credentials; links events per version/retention policy. |
| `LOG-25` | Two gateways have differing logging configs. | Both satisfy allowlist; newly deployed instances cannot slip through. |
| `LOG-26` | Authenticated client lacks tenant permission. | Authz denied event carries reason code; no secret or PII logged. |
| `LOG-27` | Idempotency retry with new nonce. | Logs request/attempt IDs; never dumps original signed request. |
| `LOG-28` | Endpoint returns 429/503, SDK retries. | Does not automatically enable full request dumps to debug retries. |
| `LOG-29` | Log collector pipeline/retention changed. | Policy test/approval confirms raw data is never copied to staging. |
| `LOG-30` | Post-revocation review after suspected log leak. | Sufficient audit outcomes remain; no secret retention needed for investigation. |

**Primary oracle:** combined logs/traces for every test contain zero secret canaries, encodings thereof, full signatures, raw body markers, or forbidden values. **Secondary oracle:** business/authentication behavior remains sound (no fail-open, no dropped critical events), policy holds across all instances, and log access has appropriate ACLs.

## 12. Differences Between Application Logs, Access Logs, and Audit Records

| Telemetry type | Purpose | Safe field examples |
| --- | --- | --- |
| **Application log** | Debug component state or errors. | Class/stage enum, request ID, elapsed time, dependency code. |
| **Access log** | HTTP request/response statistics. | Method, **route template**, status, byte-count bucket, server request ID. |
| **Security audit** | Investigate authentication/authorization decisions. | Auth outcome, ACL-governed credential pseudonym, policy version, nonce claim result. |
| **Distributed trace** | Measure latency/service relationships. | Trace ID, span name, route code, latency, status. |
| **Metrics** | Observe large-scale trends. | Counters by route/outcome/region; no raw key IDs. |
| **Special forensic evidence** | Formally approved investigations. | Minimal data, encrypted, ACLs, retention, and chain-of-custody per policy. |

**Never mix purposes.** An audit record may need a verified principal alias, whereas general access logs shared across teams do not need the same identifier. Sensitive forensic snapshots (when permitted) **must never flow through ordinary loggers**.

### Log Injection Is an Independent Risk

Concatenating raw incoming headers into text logs lets attackers inject newlines or forged log lines:

```text
X-Key-Id: partner-a
FAKE severity=INFO auth=accepted
```

Headers containing invalid CR/LF must be blocked at the HTTP parser. Even body/query inputs with valid application-level newlines must never be concatenated directly into messages. Use **schemas with server-controlled field values** and safe JSON encoding via your logging framework; never rely solely on replacing `\n` with spaces.

### Never Let Logs Become an Authentication Source

Never rely on records like `"key=partner-a signed=true"` for backend authentication decisions. Backends must receive a **trusted security context** from the gateway/verifier and still enforce authorization. Logs are not ACLs, credential registries, or nonce stores; they can be delayed, incomplete, and replicated broadly.

## 13. Secret Log Leak Incident: Response Workflow

If a **real** secret is suspected to be in logs, treat it as a potential **credential compromise**, not just a formatting bug.

```mermaid
flowchart TD
    A["Detect marker / credential in logs"] --> B["Confirm source and classify severity"]
    B --> C["Restrict access, halt further spread"]
    C --> D["Preserve evidence per incident process"]
    D --> E["Revoke / rotate exposed credential + secret"]
    E --> F["Check forged requests, nonce/replay, and business effects"]
    F --> G["Purge logs/artifacts per policy and legal hold"]
    G --> H["Fix logging source + redaction/allowlist + CI canary tests"]
    H --> I["Monitor revocation propagation and verify recovery"]
```

### Step 1 — Confirm Real Leak vs. False Positive

- Distinguish **fake test canaries** from production credentials; never paste suspected leaked values into tickets.
- Check where it appeared: stdout, container logs, collectors, APM, support exports, CI artifacts, dumps, backups.
- Estimate the **time window, copy count, affected systems, and groups with read access**.
- Identify which credential owns the secret via **safe registry metadata**, never decoding secrets from logs and spreading them further.

### Step 2 — Containment and Rotation

If a real secret was logged where unauthorized, **stop emission at the source** then rotate/revoke the credential per runbook. Issue a **new Key ID + new secret**, update clients safely, and size any overlap to compromise severity: if genuinely exposed, **do not default to a long overlap**; assess risk and prioritize rapid revocation within operational capacity.

**Deleting the log is not enough.** Copies already shipped to backups, collectors, caches, or user systems may persist. Treat any logged secret as untrusted.

### Step 3 — Impact Assessment

- Inspect requests authenticated with the leaked key during the exposure window, unusual canonical/route patterns, and requests inconsistent with normal client behavior.
- Distinguish **exact request replay** from **forgery using the secret**: an attacker holding the secret can mint fresh nonces/timestamps/signatures, which the nonce store **cannot automatically block**.
- Cross-check authorization, rate limits, tenant boundaries, and business ledgers. A valid HMAC does not prove the true owner acted if the secret was compromised.
- Identify side effects needing reconciliation or compensating actions under authorized workflows.

### Step 4 — Preservation and Controlled Cleanup

Tighten access via ACLs immediately; preserve minimal evidence in a protected incident vault if policy requires; coordinate retention, legal hold, and deletion. Never destroy investigative evidence arbitrarily, nor keep circulating the secret in tickets/chats/screenshots.

Never flush the entire production nonce store to “prevent replays”: losing replay state can **let fresh-window old requests get accepted again**. The defense for leaked secrets is **rotation/revocation**, access controls, and request monitoring — not wiping nonces.

### Step 5 — Fix the Source and Prevent Recurrence

- Remove credential/request logging on both normal and error paths.
- Ban all HTTP request/header/body dumps on production HMAC services.
- Enforce safe audit schemas and secret-safe exception mapping.
- Add canary tests across client, server, gateway, APM exports, and CI.
- Review log read permissions, retention windows, backups, and observability vendors.
- Verify **revocation propagation** across gateways/regions/caches; verify logs show none of the new secrets after remediation.

## 14. Key Rotation, Replay Protection, and Authorization When Secrets Leak

A dangerous misconception is: “Requests still check timestamps and nonces, so even if the secret hit the logs we are safe.”

**False.** With the secret, an attacker can craft:

```text
new timestamp = now
new nonce     = CSPRNG(16 bytes)
new method    = POST
new target    = /v1/orders
new body      = attacker-chosen payload
new signature = HMAC(compromised secret, canonical bytes)
```

While the credential remains ACTIVE, the new request passes HMAC/freshness/nonce checks. Damage then depends on **authorization and business controls** bound to that credential. Enforce **least privilege**, quotas, tenant/resource policies, and fast credential revocation.

| Mechanism | When secret is uncompromised | When secret has leaked |
| --- | --- | --- |
| HMAC-SHA256 | Ensures only secret holders produce MACs for signed fields. | Attacker with secret can also generate valid MACs. |
| Timestamp | Bounds age of signed requests. | Attacker can sign current timestamps. |
| Nonce store | Blocks nonce reuse within window per policy. | Attacker can generate fresh nonces for new requests. |
| Key ID | Selects exact credential/version. | Key ID does not “revoke” old secrets while registry stays ACTIVE. |
| TLS | Protects transport, limiting eavesdropping/tampering on the wire. | Does not erase secrets already written to logs. |
| Authorization | Restricts principal's resources/tenants/scopes. | Still limits blast radius if policies are properly enforced. |
| Revoke/rotate | Transitions credentials and secrets across lifecycle. | **Mandatory control in most leak incidents**, paired with incident response. |

**Connection to idempotency:** if an attacker uses a stolen secret to sign repeated order creations using fresh nonces and distinct idempotency keys, replay protection and per-intent idempotency **cannot stop** distinct intentional requests. Authorization, risk engines, quotas, and business controls remain essential.

## 15. Operational Rules for CI, Secrets Scanning, and Log Pipelines

A policy a repository/team can adopt:

1. **Never commit secrets.** Run scanners across source/configs/artifacts and protect CI secrets; scanners do not replace code review.
2. **Never print environments/configs** (`printenv`, JVM/system property dumps, kube secret manifests) in routine jobs.
3. **Test fixtures use fake secrets only**, clearly marked and managed separately; never copy production credentials into tests.
4. **Static review:** flag `toString`, `logger.*(credential)`, `new String(secret)`, `Base64(secret)`, request dumps, and `Throwable` messages.
5. **Dynamic canaries:** send test requests through error paths and inspect multiple sinks, including raw collection logs prior to dashboard masking.
6. **Observability policy as code:** define header/attribute allowlists and configuration snapshots across gateways, service meshes, APM, and logging agents.
7. **Block uncontrolled DEBUG/TRACE toggles** on HMAC paths; maintain debug runbooks needing no raw requests.
8. **Log access controls:** least privilege, encryption in transit/at rest, retention, export approvals, and anomaly monitoring.
9. **Incident drills:** simulate spotting a test canary in logs to test alerting, revocation, root-cause tracing, and artifact retention/cleanup.
10. **Versioning and rotation:** synchronize Key ID + secret pairs; test that zero secrets emit during provisioning, refresh, or revocation.

### What Does a “Passing” CI Result Look Like?

```text
CANARY_SCAN:       PASS
APP_LOG_SCAN:      PASS
GATEWAY_LOG_SCAN:  PASS
TRACE_EXPORT_SCAN: PASS
ERROR_PATH_SCAN:   PASS
AUTH_NEGATIVE:     PASS
REPLAY_NEGATIVE:   PASS
POLICY_REVIEW:     PASS
```

This is a **sample report**. If CI cannot collect gateway/APM logs, mark them **`NOT_COVERED`**, never report PASS. **Not finding a marker in a handful of log samples** does not prove no other code branch leaks secrets.

## 16. Hands-On Exercises

### Exercise 1 — Logger Accidentally Prints `Credential`

`Credential` is a Java record with field `String secretBase64`. A developer calls `logger.debug("{}", credential)` thinking DEBUG is usually off. What are the risks?

**Hint:** Record `toString()` may print the secret, enabling DEBUG or log collectors may persist it permanently; `String` creates another sensitive heap copy. Never pass credential objects to loggers; emit only allowlisted events and avoid storing secrets in `String`s unnecessarily.

### Exercise 2 — Is a Signature a Secret?

An API logs `X-Signature` without logging the shared secret. Is it completely safe?

**Hint:** No. A signature alone cannot sign arbitrary messages, yet a full signed request (signature + nonce/timestamp + method/target/body) can be replayed while fresh if anti-replay is weak. Never log full signatures or raw requests by default.

### Exercise 3 — Masking Secrets on the Dashboard

The app logs raw requests/configs to the log pipeline, the collector stores the originals, and the dashboard replaces `secret` with `***`. Has “do not log secrets” been satisfied?

**Hint:** No. The secret already traversed buffers/collectors. Strip it **at the source**; downstream masking is only defense-in-depth.

### Exercise 4 — Secret Leaked, Then Nonce TTL Increased

A real secret appeared in APM. Operations increases nonce TTL from 5 minutes to 24 hours, thinking attackers can no longer sign requests. What is wrong?

**Hint:** An attacker with the secret can generate **fresh nonces**, fresh timestamps, and fresh MACs. You need containment, credential rotation/revocation, and impact/authorization review — not merely changing TTLs.

### Exercise 5 — HMAC Fingerprints for Investigation

The audit team wants to group requests by Key ID without logging the Key ID. They propose `SHA256(keyId)`. Why consider HMAC with a dedicated audit key instead?

**Hint:** Key IDs may be predictable, letting bare hashes be enumerated. A dedicated-key HMAC limits reversal while that key is protected. Still enforce ACLs, retention, versioning, and never use fingerprints for authentication.

### Exercise 6 — Registry Disconnect Exception

The secret manager times out; the exception message contains the internal endpoint and credential name. The handler logs the entire `Throwable`. How do you fix it?

**Hint:** Emit `REGISTRY_UNAVAILABLE`/`UNAVAILABLE`, request ID, and dependency category to the safe audit log. Separate sanitized internal diagnostics, never dump raw messages/causes, and fail closed.

### Exercise 7 — Gateway and Application Have Different Logging Policies

The app never logs `X-Signature`, yet the API Gateway captures all headers at `TRACE` and exports to a third-party APM. Is this compliant?

**Hint:** No. Evaluate **all hops** including exporters/buffers; disable full capture or enforce safe allowlists at the gateway, and run canary tests end-to-end across the pipeline.

### Exercise 8 — Authenticated Differs from Authorized

A client has a valid HMAC and fresh nonce, yet lacks scope `orders:create`. Can the verifier log `AUTHENTICATED` while the backend returns `403`?

**Hint:** Yes. Authentication verifies credential/request integrity, while authorization checks method/tenant/resource/scope separately. Audits should record distinct decision codes, logging neither body nor secret in either step.

### Exercise 9 — CI Scanner Reports PASS

A test fake secret does not appear in `application.log`, so the team concludes the entire system never logs secrets. What is missing?

**Hint:** Didn't scan stderr/stdout, proxy/gateway, APM/traces, DEBUG error paths, CI artifacts, crash dumps, or review code/data flows. Canary tests assist detection, **not absolute proof**.

## 17. Deployment Checklist and Conclusion

Before deploying HTTP HMAC request authentication to production:

- [ ] Classify **shared secrets, KMS/Vault tokens, signatures, canonical requests, HTTP bodies, Key IDs, nonces, and PII** under data policy.
- [ ] Never write **secrets** as raw bytes, Strings, hex, Base64, JSON, debug `toString()`, exceptions, metric labels, or trace attributes.
- [ ] Never log **full signed HTTP requests**; avoid logging full `X-Signature`, `Authorization`, cookies, or nonce/timestamp paired with raw bodies.
- [ ] Logging uses **typed allowlist events** instead of dumping objects/HTTP headers/bodies and regex-masking at collectors.
- [ ] Request IDs are server-generated; `routeCode`, `decisionCode`, elapsed time, and policy version are controlled values.
- [ ] When credential correlation is needed, use a **dedicated audit HMAC key** with clear scope and unambiguous serialization; protect audit keys/retention.
- [ ] Exception mappings omit secrets, canonical bytes, expected/supplied MACs, raw provider messages, and `secretRef` from logs and responses.
- [ ] Client SDK signers keep secrets on the shortest signing path; rotation uses atomic `(keyId,secret)` snapshots and never dumps configs.
- [ ] HTTP client interceptors, Feign/OkHttp, Spring filters, WebClient, Netty wiretap, and gateways emit only permitted metadata.
- [ ] APM/tracing/MDC exclude headers/bodies/secrets; never treat sampling, dashboard masking, or disabled log levels as safety guarantees.
- [ ] Collectors, queues, backups, CI artifacts, and support exports enforce access controls, encryption, retention, and zero raw secrets.
- [ ] Secret provisioning uses CSPRNG/secret manager/HSM properly with least-privilege ACLs, rotation/revocation, and explicit cache policies.
- [ ] Verifiers pick the exact ACTIVE credential from Key ID and sign/canonicalize fields per contract; **never log sensitive data just to debug HMAC mismatches**.
- [ ] Timestamps/nonces enforce freshness, atomic shared-store claims, and valid TTLs; **never rely on nonces to mitigate leaked secrets**.
- [ ] Authenticated principals exist only after MAC/freshness/replay checks; method/resource/tenant/scope authorization is enforced independently.
- [ ] Run canary tests across **happy and failure paths**: unknown key, revoked key, bad MAC, expired, replay, store/provider outage, proxy rewrite, retry/rotation.
- [ ] CI scans markers and representations of fake secrets across multiple sinks; missing coverage reports **`NOT_COVERED`**, never PASS.
- [ ] Maintain a log-leak incident runbook: **contain, preserve evidence, revoke/rotate, impact assessment, controlled cleanup, regression tests**.
- [ ] Never put real credentials into tickets/chat for debugging; use fake test vectors and sanitized audit evidence.

**Conclusion:** **Do not log secrets** is a security invariant spanning the entire HTTP HMAC lifecycle — from client signers, secret managers, and Java verifiers to gateways, APM, CI, and operational support. A leaked shared secret allows forging **new valid HMAC requests**; a leaked signature/full signed request creates replay risks. The reliable strategy is **excluding sensitive data from the logging pipeline at the source**, emitting only **typed allowlisted events**, testing with canaries and negative paths, restricting log access, and **revoking/rotating** rapidly on incidents. HMAC, timestamps/nonces, idempotency, and authorization all matter, yet **nothing substitutes for keeping the shared secret confidential**.
