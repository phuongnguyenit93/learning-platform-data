# Rejecting Invalid Requests: Fail-Closed Design for HTTP HMAC Verifiers

> **Chapter:** Verifying Requests  
> **Lesson:** Rejecting Invalid Requests  
> **Scope:** Authenticating HTTP requests using **HMAC** with a shared secret and a canonical request containing method, URI, signed headers, and/or body. The focus is **when, why, and how the server must reject** requests with missing data, bad signatures, bad canonicalization, expired timestamps, replays, or invalid credentials—while distinguishing **authentication** from **authorization**, operating across gateways/proxies, and testing in Java 17+.

## 1. "Rejecting Invalid Requests" Is a Security Property, Not Just an HTTP Error Code

A client might send:

```http
POST /v1/payments?orderId=42&currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: merchant-42-k2
X-Timestamp: 1795800000
X-Nonce: 8b3d47ad5a6e4c97a0cf3183c95da0e1
X-Signature: v1=<BASE64URL_HMAC_TAG>

{"amount":100000}
```

To accept this request, the server must not merely check that `X-Signature` is present. It must prove:

1. The request was parsed **unambiguously**, with method, URI, headers, and body conforming to a supported contract.
2. `X-Key-Id` maps to a **permitted credential** in the server-side registry.
3. The signature has an **accepted format**, decoding to the exact expected tag byte count.
4. The server **reconstructed** the canonical request itself from actual received data at the verification point.
5. HMAC computed with the **exact secret** over the **exact bytesToSign** matches the received tag.
6. The timestamp lies within the allowed time window, the nonce has not been spent, and marking the nonce is **atomic**.
7. The authenticated principal actually **has permission** to execute the action on the target tenant/resource.

If any required condition is unmet, the system must **reject at the appropriate layer** and **execute zero business side effects**.

**Fail closed** means that whenever full verification cannot complete, the default outcome is **deny**. Specifically, key-store outages, HMAC provider errors, a gateway stripping the signature, or an unreachable nonce store are **never** reasons to let a request pass.

### Lesson Objectives

After studying this lesson, you will be able to identify:

- Which invalid request categories must be **rejected** vs. which may **authenticate cleanly yet be denied by authorization**.
- Proper check ordering: parse → credential → canonical/HMAC → freshness → atomic nonce → authorization.
- How to reject duplicate headers, ambiguous URIs/queries, tampered bodies, non-canonical Base64URL, bad tags, revoked keys, and replays.
- How to avoid inadvertently leaking key existence, secrets, or internal state via responses/logs.
- How to write Java 17+ tests, negative tests, and realistic integration tests across load balancers and proxies/gateways.

## 2. Classifying "Invalid Requests": Never Lump Everything into "Bad HMAC"

| Category | Examples | Decision |
| --- | --- | --- |
| **Malformed request** | Missing required header, duplicate `X-Signature`, CR/LF injection, non-canonical URI, body over quota. | Reject before or during contract parsing; no business execution. |
| **Malformed signature** | Wrong prefix, padded Base64URL outside contract, wrong tag length. | Reject; never try alternative codecs/algorithms. |
| **Unknown credential** | Non-existent `X-Key-Id`, belongs to another environment. | Authentication failure; never use client-supplied secrets. |
| **Disabled/revoked/expired credential** | Previously valid key that has been revoked. | Authentication failure even if HMAC with old secret matches. |
| **Bad signature** | Server HMAC differs from received tag. | Authentication failure; do not claim nonce, do not process. |
| **Stale/future timestamp** | Timestamp outside freshness window or wrong units. | Reject per freshness policy. |
| **Replay** | Valid HMAC request yet `(keyId, nonce)` already claimed. | Reject replay; do not execute side effect again. |
| **Verification infrastructure unavailable** | Secret store, JCA provider, or shared nonce store fails. | **Fail closed**; operational error, never allow. |
| **Authenticated but unauthorized** | Merchant A validly signs POST to merchant B's resource. | **Authorization deny**, not an HMAC algorithm error. |
| **Business/idempotency conflict** | Two retries with fresh nonces, same idempotency key, different payloads. | Reject per idempotency/business policy, after authentication. |

**Syntax errors**, **bad signatures**, **expiration**, **replays**, **missing permissions**, and **infrastructure outages** are not the same root cause. You may return a fairly generic external message to limit information leakage, while internally classifying finely enough for testing, alerting, and investigation.

## 3. Threat Model: What Can an Attacker Alter?

In the shared-secret HMAC model:

- An attacker without the secret can **send forged requests**, alter method/path/query/headers/body, copy signatures, and modify metadata outside the signed scope.
- An attacker can **replay an observed request verbatim** if they capture a matching request/tag pair.
- An attacker can exploit parsing differences across **gateway → verifier → business handler**: one layer reads the first parameter while another reads the last; one decodes `%2F` while another leaves it literal.
- An attacker can probe **duplicate headers**, malformed signatures, huge timestamps, oversized bodies, or request floods to cause DoS.
- A client **already holding a valid secret** can still submit over-privileged requests; HMAC does not replace authorization.
- If a secret leaks, an attacker can compute valid HMACs; then you must **revoke/rotate**, rather than hoping canonicalization saves you.

**Protection boundary:** HMAC protects **strictly the bytes included in the signing input** and proves secret usage rights. Every field influencing routing, principal/tenant, parser behavior, action, and payload must be signed **or** pinned by another trusted layer with clear guarantees and bounds.

### Counterexamples Worth Checking

**Alter body while keeping tag:**

```text
Client signs:   {"amount":100000}
Attacker sends: {"amount":900000}
```

If SHA-256 of the raw body lies inside the HMAC-covered canonical request, the old tag must fail.

**Keep tag while switching endpoint:**

```text
POST /v1/payments?orderId=42
POST /v1/refunds?orderId=42
```

If method/path/query are signed properly, a tag for the first request must never be accepted for the second.

**Parameter pollution:**

```text
?to=alice&to=bob
```

If the verifier signs `to=alice` while the handler uses `to=bob`, the HMAC could match **different content** than the application executes. Reject duplicates or enforce **the exact same verified parser/multimap** end-to-end.

## 4. Illustrative Contract `VERIFY-REJECT-V1`

To demonstrate concrete rejection reasons and write reproducible tests, we define a very narrow **custom signing contract** for a test payment endpoint.

**Note:** This is an **internal illustrative contract**, not a universal HTTP HMAC standard and not automatically compatible with **RFC 9421 HTTP Message Signatures**.

### 4.1. Valid Scope

| Component | `VERIFY-REJECT-V1` Rule |
| --- | --- |
| Method | **Exact `POST`**; never call `toUpperCase()` because HTTP methods are case-sensitive. |
| Scheme and authority | HTTPS to `api.example.test`; fixed authority for test environment. Real multi-host endpoints must sign/verify host and port per contract. |
| Path | `/v1/payments`, no aliases, encoded slashes, dot segments, or untrusted rewrites. |
| Canonical query | `currency=VND&orderId=42`, two required keys, no duplicates; production parsers must check raw query and encoding. |
| Content-Type | Exact `application/json`; reject missing/duplicate/out-of-policy values. |
| Idempotency-Key | Required; single value within signed set; allowed chars `A-Z a-z 0-9 . _ -` with bounded length. |
| Key ID | Single `X-Key-Id` matching bounded grammar; maps to exact credential in registry. |
| Timestamp | `X-Timestamp` is decimal epoch **seconds**, 10–11 digits, signed. |
| Nonce | `X-Nonce` is **32 lowercase hex chars** (16 CSPRNG bytes) and signed. |
| Body | SHA-256 of **raw body bytes** at verification point, capped at **64 KiB** in this example. |
| HTTP headers | Case-insensitive names; example rejects **all duplicate headers** in the adapter for simplicity. Broader contracts may allow specific list-valued headers with proper parsers. |
| Signature | `X-Signature: v1=<43 unpadded Base64URL chars>`; full 32-byte HMAC-SHA256 tag. |
| Freshness | `signedTimestamp` within **±300 seconds** of server clock. |
| Replay key | `(keyId, nonce)`, claimed **atomically** after signature verifies. |
| Credential | Exact key ID, ACTIVE, unexpired/unrevoked, matching tenant/environment. |
| Authorization | Checked separately against credential's principal and target resource/action. |

**Some constraints are pedagogical policies, not HTTP requirements:** e.g., accepting only one fixed query, rejecting every duplicate header, and accepting only `application/json`. Real APIs need broader contracts yet **must never weaken consistency between verifier and backend**.

### 4.2. Signed Canonical Request

Example:

```http
POST /v1/payments?currency=VND&orderId=42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: payment-42
X-Key-Id: merchant-test-k1
X-Timestamp: 1795800000
X-Nonce: 8b3d47ad5a6e4c97a0cf3183c95da0e1
X-Signature: v1=<BASE64URL_TAG>

{"amount":100000}
```

Canonical lines:

```text
POST
api.example.test
/v1/payments
currency=VND&orderId=42
content-type:application/json
idempotency-key:payment-42
x-key-id:merchant-test-k1
x-nonce:8b3d47ad5a6e4c97a0cf3183c95da0e1
x-timestamp:1795800000
content-type;idempotency-key;x-key-id;x-nonce;x-timestamp
<SHA256_OF_EXACT_RAW_BODY_BYTES_AS_LOWERCASE_HEX>
```

`<...>` is a placeholder, **not** a precomputed digest. The last line must be **64 lowercase hex characters** over the exact bytes `{"amount":100000}`, with no trailing newline. Lines are joined by **LF** (`\n`); **no trailing LF** on the entire string.

```text
canonicalRequest = joinLF(fields above)

bytesToSign =
    UTF8("HMAC-SHA256/VERIFY-REJECT-V1\n" + canonicalRequest)

tagBytes =
    HMAC-SHA256(secretBytes, bytesToSign)

X-Signature =
    "v1=" + Base64URLWithoutPadding(tagBytes)
```

`X-Signature` name and output tag are **excluded** from HMAC input to avoid circular dependency. Conversely, **key ID, timestamp, nonce, and idempotency key** are all bound by the signature.

## 5. Check Ordering: Reject Early Without Creating Bypass Paths

Illustrative pipeline:

```mermaid
flowchart TD
    A["Receive HTTP request at trust boundary"] --> B{"Valid syntax/limits/framing/no duplicate headers?"}
    B -->|No| R1["Reject: malformed"]
    B -->|Yes| C{"Canonical method, URI, signed metadata?"}
    C -->|No| R2["Reject: contract violation"]
    C -->|Yes| D{"Valid signature format and key ID?"}
    D -->|No| R3["Reject: authn/format"]
    D -->|Yes| E{"Credential ACTIVE, permitted for protocol?"}
    E -->|No| R4["Reject: authn"]
    E -->|Yes| F["Build canonical request itself + expected HMAC tag"]
    F --> G{"Tag matches byte-for-byte?"}
    G -->|No| R5["Reject: bad signature"]
    G -->|Yes| H{"Timestamp still valid?"}
    H -->|No| R6["Reject: stale/future"]
    H -->|Yes| I{"Atomic nonce claim succeeds?"}
    I -->|Duplicate nonce| R7["Reject: replay"]
    I -->|Store error| R8["Fail closed: unavailable"]
    I -->|Yes| J{"Principal has permission?"}
    J -->|No| R9["Deny: authorization"]
    J -->|Yes| K["Proceed to business/idempotency layer"]
```

**No single ordering fits every architecture.** Timestamp grammar and freshness can be checked **before** HMAC to reduce CPU load, provided external responses do not leak a dangerous oracle and **nonces are strictly never claimed before HMAC succeeds**. The verifier example below validates grammar first, **HMAC before freshness**, and then claims the nonce to keep each stage distinct.

### Rules That Must Never Be Reordered

- **Never forward requests to business handlers before authentication/authorization completes.**
- **Never record nonces before proving the signature is valid**: attackers could submit forged tags carrying real client nonces to "occupy" them (logical DoS).
- **Never treat a client-declared key ID as a principal** before HMAC and credential policy pass.
- **Never select a secret by trying every key** until a tag matches; look up key ID in a trusted registry.
- **Never accept requests when nonce/secret stores are unavailable** simply because HMAC passed elsewhere.
- **Never trust a client-sent canonical string**; the server must reconstruct it from the actual received request.
- **Never use one parser for verification and another for business logic** if they could disagree on method/path/query/Content-Type/body.

## 6. Rejecting Malformed Requests Before Computing HMAC

### 6.1. Ambiguous Method and URI

A verifier must not proceed if:

- Method is outside the allowlist or has wrong casing (`post` instead of `POST`).
- Path/URI contains encoded slashes `%2F`, dot segments `..`, repeated slashes, malformed percent-encoding, or out-of-contract double decoding.
- Query contains duplicate keys `?role=user&role=admin` when the API expects a single value.
- Query lacks `=` or has empty parameters interpreted inconsistently by backend/parsers.
- Host/authority was altered or belongs to a disallowed environment/tenant.

**Never "fix" via unconditional normalization.** For instance, decoding `%2F` into `/` before signing could make the verifier sign one route while the router executes another.

### 6.2. Missing, Duplicate, or Grammar-Invalid Headers

```http
X-Key-Id: merchant-test-k1
x-key-id: merchant-other-k2
```

These two lines are **the same HTTP header name** (case-insensitive). Verification must never take the first value while the business framework takes the last.

Likewise:

```http
X-Signature: v1=<tagA>
X-Signature: v1=<tagB>
```

For single-valued security fields, the cleanly testable rule is **reject duplicates**, rather than picking silently or comma-joining. For Content-Type, some proxies merge multiple fields into an ambiguous string; detect and reject before information is lost.

**Checks needed:** header names/values for CR/LF, control characters, non-canonical whitespace, size limits, out-of-grammar Unicode, list-valued parsing, and occurrence counts.

**Important:** Many HTTP frameworks expose only `getFirst(name)`, which **does not prove** the raw request lacked duplicate headers. A trusted adapter or gateway must count occurrences before picking a value. If an intermediary merges headers and loses occurrence data, check at **ingress prior to the merge point**.

### 6.3. Incomplete or Oversized Bodies

The server must reject or abort verification when:

- Body exceeds quota or arrives slower than transfer timeouts.
- Stream truncates mid-transfer, fails decoding, or differs from signed `Content-Encoding`.
- JSON body is invalid or violates the business schema.
- `Content-Type` was altered, causing the handler to select a different parser than signed metadata indicated.
- Request was verified over body bytes A yet middleware mutated them into body bytes B before the handler.

With raw-body binding, `SHA-256` must be computed over the **exact bytes** at the verification point—never call `toString()` on a JSON object and hash that. HTTP chunk transfer framing is not part of the hashed content; content codings like gzip must explicitly define **pre- or post-decompression hashing**.

## 7. Rejecting Malformed Encoded Signatures Before Comparing Tags

HMAC-SHA256 produces **32 raw bytes**; the illustrative custom contract sends:

```text
X-Signature: v1=<43 unpadded Base64URL chars>
```

Cases that must be rejected:

| Input | Why Reject? |
| --- | --- |
| Missing `X-Signature` | Missing authentication proof. |
| `v2=...` when only v1 is supported | Disallowed protocol/version. |
| `V1=...` | Prefix fails exact grammar. |
| Standard Base64 with `+` or `/` | Outside specified Base64URL alphabet. |
| Trailing `=` padding | Violates no-padding contract. |
| Fewer or more than 43 tag chars | Wrong full-tag text size. |
| Decodes to != 32 bytes | Wrong raw HMAC-SHA256 tag length. |
| Noncanonical pad bits | Multiple strings can decode to identical bytes. |
| Contains tab, CR/LF, space, or comma | Invalid grammar, header ambiguity/injection risk. |
| Two signature headers | No single trustworthy value to verify. |

**Regex alone is insufficient:** for a 32-byte raw tag, the final Base64URL character carries implicit pad bits. After decoding, **re-encode with unpadded Base64URL** and require an **exact** match with the original text.

```java
// Pseudocode for steps in the signature parser:
requireExactlyOne("X-Signature");
requireMatches("v1=[A-Za-z0-9_-]{43}");
byte[] supplied = Base64.getUrlDecoder().decode(encoded);
require(supplied.length == 32);
require(encoded.equals(
    Base64.getUrlEncoder().withoutPadding().encodeToString(supplied)));
```

**Never use `new String(tagBytes)`** to compare signatures: tags are binary data, not UTF-8. The server must decode to `byte[]` and compare against `expectedTag` via `MessageDigest.isEqual(expected, supplied)`. Never auto-try hex, padded Base64, and Base64URL within v1 "until one matches".

## 8. Bad Credentials: Key ID Is Not Proof of Identity

A request might declare:

```http
X-Key-Id: merchant-test-k1
```

That line is merely a **caller-sent identifier**. The server must look up `keyId` in a trusted credential registry to obtain:

- The **exact** secret bytes or HSM/key handle for the client.
- The credential's real principal/tenant.
- Status: `ACTIVE`, `REVOKED`, `DISABLED`, `EXPIRED`.
- Validity bounds `notBefore` / `notAfter` and environment (staging/production).
- Signing protocol/algorithm/version permitted by credential and endpoint.

**Reject** if the key does not exist, is revoked, belongs to another environment, or is unauthorized for the current protocol version. **Never accept a shared secret from the HTTP request** for verification; attackers would pick their own secret and sign anything.

### Never Try All Keys

Wrong:

```text
for every old/new secret in database:
    if HMAC(secret, request) == tag:
        accept
```

This allows revoked or cross-tenant keys to verify improperly, masks key ID bugs, and hinders auditing.

Right: validate key ID → look up **one deterministic credential** → check state → compute HMAC → assign principal **after verification succeeds**.

### Key Rotation

When a client switches from `merchant-42-k2` to `merchant-42-k3`:

- During a **policy-permitted** overlap, each request still binds to **one key ID and one secret**.
- Expired/revoked k2 must be rejected even if HMAC under k2 computes validly.
- Rotating keys need not change v1 signature encoding/canonical contract.
- Java `Mac.reset()` **does not change the key**; call `Mac.init(newKey)` or instantiate a new `Mac`.

HTTP responses can return a unified generic authentication error for unknown/revoked/bad signature without exposing registry state to unauthenticated callers.

## 9. Rejecting Mismatched HMACs and Guarding Against Timing Leaks

The server must reconstruct:

```text
canonicalRequest = canonicalize(
    receivedMethod,
    receivedAuthority,
    receivedPath,
    receivedQuery,
    receivedSignedHeaders,
    SHA256(receivedRawBodyBytes)
)

bytesToSign =
    UTF8("HMAC-SHA256/VERIFY-REJECT-V1\n" + canonicalRequest)

expected = HMAC-SHA256(selectedSecret, bytesToSign)

if (!MessageDigest.isEqual(expected, suppliedTag)) {
    rejectAuthentication();
}
```

Common causes of mismatched tags:

- Client signed `POST`, server sees `GET`.
- Client signed raw path with prefix, gateway stripped prefix before verifier.
- Client/server sort queries differently or lose duplicate keys.
- Canonical header name differs or `Content-Type` was altered.
- Client signed JSON prior to serialization; actual body added a newline or changed field order.
- Client hashed gzip bytes, server hashed decompressed bytes.
- Client used UTF-8 while server used another charset or CRLF instead of LF.
- Key ID text matches yet secret bytes differ (e.g., forgot to Base64-decode secret).
- HMAC tag was truncated or signature encoding violates contract.

`MessageDigest.isEqual` avoids byte comparison via a custom loop that exits on the first differing byte. Even so, **never claim the entire HTTP endpoint is constant-time**: parsing, lookup, freshness, and infrastructure failures still leak timing differences. Use uniform external responses where appropriate, rate limiting, and brute-force monitoring.

**Never use string comparison `expectedBase64Url.equals(receivedText)` as a substitute for decoding and canonical checks.** Contracts should lock one text representation and then compare **raw tag bytes**.

## 10. Bad Timestamp and Repeated Nonce: Valid HMAC Must Still Reject

### 10.1. Timestamp

`X-Timestamp` must:

- Have explicit syntax: e.g., unsigned ASCII decimal epoch seconds.
- Appear inside signed headers so an attacker **cannot alter it** while keeping the tag.
- Fall inside the freshness window at server verification time.
- Never confuse milliseconds with seconds; reject `NaN`, plus/minus signs, spaces, overflow, or huge strings.
- Rely on a trusted server clock with clock-skew monitoring.

Example policy:

```text
abs(serverNowSeconds - signedTimestampSeconds) <= 300
```

**Expressed this way for clarity only.** In code, guard against overflow on unbounded numeric types; use bounded grammar and safe range checks.

For timestamps too old or too far in the future, the server **rejects** even with a valid HMAC. Never pull timestamps into the present to make them pass.

### 10.2. Single-Use Nonce

`X-Nonce` must be **signed**, have high entropy (e.g., 16 CSPRNG bytes for random-nonce schemes), and be verified unused **within the appropriate credential scope**.

Do not do:

```java
// Wrong: two concurrent requests can both observe false.
if (!cache.contains(nonce)) {
    cache.put(nonce, true);
    accept();
}
```

Instead use an **atomic insert-if-absent** operation on a store shared across instances, such as a database transaction/conditional insert or Redis `SET key value NX EX ...` with a properly calculated TTL.

**Claim the nonce only after HMAC passes.** If attackers could record nonces using invalid tags, they could exhaust legitimate client nonces without knowing the secret.

### 10.3. How Long Must Nonce TTL Last?

With a symmetric `±300 second` acceptance window, a timestamp `T` may be accepted across:

```text
serverNow ∈ [T - 300, T + 300]
```

If the nonce is claimed at the earliest instant `T-300`, the remaining time until timestamp expiry is nearly **600 seconds**, not 300 seconds.

A straightforward rule is storing the nonce until at least:

```text
expiresAt = signedTimestamp + allowedFutureSkew + safetyMargin
```

aligned with policy, server time, and an explicit cleanup strategy. Never set a fixed TTL shorter than the remaining acceptance duration for early-arriving timestamps. Across multiple regions/instances, verify clock consistency and store guarantees.

### 10.4. Nonce Store Failures

If the shared nonce store loses connectivity:

- **Never** bypass simply because the signature matches.
- **Never** fall back to a per-instance in-memory cache if doing so breaks multi-instance replay guarantees.
- Return a temporary service error (e.g., 503) per policy, and **never execute the request**.

## 11. Java 17+: Standalone Fail-Closed Verifier and Rejection Cases

The example below illustrates a verifier with **intentionally narrow scope** for `VERIFY-REJECT-V1`. It uses JDK 17 with zero external libraries.

Highlights:

1. **Simulated HTTP adapter** retains every header occurrence via `List<Field>` rather than a duplicate-dropping `Map<String,String>`.
2. Validates input bounds, method/authority/path/query, and signed metadata.
3. Strictly parses Base64URL, checks exact 32-byte tag, and enforces canonical re-encoding.
4. Registry selects the right secret and principal; missing/inactive keys are rejected.
5. Server reconstructs canonical request, computes HMAC, and compares raw tag bytes.
6. Timestamp checked within ±300 seconds using an injectable `Clock` for testing.
7. **Atomic** nonce claim via `ConcurrentHashMap.compute` (for **single-process** illustration only).
8. Distinguishes `BAD_REQUEST`, `UNAUTHENTICATED`, `STALE`, `REPLAY`, `FORBIDDEN`, and `UNAVAILABLE`.
9. Tests valid request, replay, tampered body, duplicate signature, expired timestamp, revoked key, insufficient permissions, and nonce store outage.

**Limitations:** This code is **not** a Spring Filter, servlet filter, or production gateway. It assumes ingress already supplied raw body bytes and exact header occurrences; route/query/headers are intentionally pinned for the fixture. `ConcurrentHashMap` cannot replace shared multi-instance Redis/DB; the demo also does not purge expired nonces.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Base64;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.function.Predicate;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class RejectInvalidHmacRequestDemo {
    private static final HexFormat HEX = HexFormat.of();
    private static final long SKEW_SECONDS = 300L;
    private static final String PREFIX =
            "HMAC-SHA256/VERIFY-REJECT-V1\n";
    private static final String SIGNED_NAMES =
            "content-type;idempotency-key;x-key-id;x-nonce;x-timestamp";

    private RejectInvalidHmacRequestDemo() {}

    record Field(String name, String value) {}

    // Snapshot holds a copy of body. On real HTTP enforce byte limits
    // BEFORE buffering the entire request.
    record Request(String method, String authority,
                   String rawPath, String rawQuery,
                   List<Field> fields, byte[] rawBody) {
        Request {
            Objects.requireNonNull(method);
            Objects.requireNonNull(authority);
            Objects.requireNonNull(rawPath);
            Objects.requireNonNull(rawQuery);
            fields = List.copyOf(fields);
            rawBody = rawBody.clone();
        }

        @Override
        public byte[] rawBody() {
            return rawBody.clone();
        }
    }

    record Credential(String principal, byte[] secret, boolean active) {
        Credential {
            Objects.requireNonNull(principal);
            secret = secret.clone();
        }

        @Override
        public byte[] secret() {
            return secret.clone();
        }
    }

    enum Decision {
        ACCEPT,
        BAD_REQUEST,
        UNAUTHENTICATED,
        STALE,
        REPLAY,
        FORBIDDEN,
        UNAVAILABLE
    }

    record Outcome(Decision decision, String principal) {}

    static final class BadInput extends RuntimeException {}

    interface NonceStore {
        boolean claim(String key, long expiresAt, long now);
    }

    // FOR SINGLE-JVM TESTING ONLY. Production needs shared store
    // + atomic claim + TTL cleanup across all instances.
    static final class LocalNonceStore implements NonceStore {
        private final ConcurrentHashMap<String, Long> seen =
                new ConcurrentHashMap<>();

        @Override
        public boolean claim(String key, long expiresAt, long now) {
            if (expiresAt <= now) return false;
            AtomicBoolean acquired = new AtomicBoolean(false);
            seen.compute(key, (k, previousExpiry) -> {
                if (previousExpiry == null || previousExpiry <= now) {
                    acquired.set(true);
                    return expiresAt;
                }
                return previousExpiry;
            });
            return acquired.get();
        }
    }

    // A real adapter must detect duplicates before the gateway or
    // HTTP framework loses occurrence count information.
    private static Map<String, String> singleHeaders(List<Field> fields) {
        if (fields == null || fields.size() > 32) throw new BadInput();
        Map<String, String> result = new HashMap<>();
        for (Field field : fields) {
            if (field == null || field.name() == null
                    || field.value() == null
                    || !field.name().matches("[A-Za-z0-9-]{1,64}")
                    || field.value().length() > 256
                    || !field.value().equals(field.value().strip())) {
                throw new BadInput();
            }
            for (int i = 0; i < field.value().length(); i++) {
                char c = field.value().charAt(i);
                if (c < 0x20 || c == 0x7F) throw new BadInput();
            }
            String lower = field.name().toLowerCase(Locale.ROOT);
            if (result.putIfAbsent(lower, field.value()) != null) {
                throw new BadInput(); // Reject duplicate field names.
            }
        }
        return result;
    }

    private static String required(
            Map<String, String> fields, String name) {
        String value = fields.get(name);
        if (value == null || value.isEmpty()) throw new BadInput();
        return value;
    }

    private static void validate(
            Request r, Map<String, String> h) {
        if (!"POST".equals(r.method())
                || !"api.example.test".equals(r.authority())
                || !"/v1/payments".equals(r.rawPath())
                || !"currency=VND&orderId=42".equals(r.rawQuery())
                || r.rawBody().length > 64 * 1024) {
            throw new BadInput();
        }
        if (!"application/json".equals(required(h, "content-type"))
                || !required(h, "idempotency-key")
                        .matches("[A-Za-z0-9._-]{1,64}")
                || !required(h, "x-key-id")
                        .matches("[A-Za-z0-9._-]{1,64}")
                || !required(h, "x-timestamp")
                        .matches("[0-9]{10,11}")
                || !required(h, "x-nonce")
                        .matches("[0-9a-f]{32}")) {
            throw new BadInput();
        }
    }

    private static byte[] decodeTag(String wireValue) {
        if (!wireValue.matches("v1=[A-Za-z0-9_-]{43}")) {
            throw new BadInput();
        }
        String encoded = wireValue.substring(3);
        final byte[] tag;
        try {
            tag = Base64.getUrlDecoder().decode(encoded);
        } catch (IllegalArgumentException invalid) {
            throw new BadInput();
        }
        if (tag.length != 32
                || !encoded.equals(Base64.getUrlEncoder()
                        .withoutPadding().encodeToString(tag))) {
            throw new BadInput();
        }
        return tag;
    }

    private static String canonical(
            Request request, Map<String, String> h)
            throws GeneralSecurityException {
        String bodyHash = HEX.formatHex(MessageDigest
                .getInstance("SHA-256")
                .digest(request.rawBody()));
        return String.join("\n",
                "POST",
                "api.example.test",
                request.rawPath(),
                request.rawQuery(),
                "content-type:" + required(h, "content-type"),
                "idempotency-key:" + required(h, "idempotency-key"),
                "x-key-id:" + required(h, "x-key-id"),
                "x-nonce:" + required(h, "x-nonce"),
                "x-timestamp:" + required(h, "x-timestamp"),
                SIGNED_NAMES,
                bodyHash);
    }

    private static byte[] hmacSha256(byte[] secret, byte[] signedBytes)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(signedBytes);
    }

    private static byte[] expectedTag(
            Request request, Map<String, String> h, byte[] secret)
            throws GeneralSecurityException {
        byte[] signingBytes = (PREFIX + canonical(request, h))
                .getBytes(StandardCharsets.UTF_8);
        return hmacSha256(secret, signingBytes);
    }

    public static Outcome verify(
            Request request,
            Map<String, Credential> credentials,
            NonceStore nonceStore,
            Clock clock,
            Predicate<String> authorization) {
        try {
            Map<String, String> h = singleHeaders(request.fields());
            validate(request, h);
            byte[] suppliedTag = decodeTag(required(h, "x-signature"));
            String keyId = required(h, "x-key-id");

            Credential credential = credentials.get(keyId);
            if (credential == null || !credential.active()) {
                return new Outcome(Decision.UNAUTHENTICATED, null);
            }

            byte[] expected = expectedTag(
                    request, h, credential.secret());
            if (!MessageDigest.isEqual(expected, suppliedTag)) {
                return new Outcome(Decision.UNAUTHENTICATED, null);
            }

            long signedAt = Long.parseLong(
                    required(h, "x-timestamp"));
            long now = clock.instant().getEpochSecond();
            if (signedAt < now - SKEW_SECONDS
                    || signedAt > now + SKEW_SECONDS) {
                return new Outcome(Decision.STALE, null);
            }

            // Claim nonce ONLY AFTER tag is valid and timestamp passes.
            // 60s buffer beyond +300 window reduces clock skew failures.
            long expiresAt = signedAt + SKEW_SECONDS + 60L;
            if (!nonceStore.claim(
                    keyId + ":" + required(h, "x-nonce"),
                    expiresAt, now)) {
                return new Outcome(Decision.REPLAY, null);
            }

            // Principal comes from verified credential,
            // never from caller-declared query/body.
            if (!authorization.test(credential.principal())) {
                return new Outcome(Decision.FORBIDDEN, null);
            }
            return new Outcome(Decision.ACCEPT,
                    credential.principal());
        } catch (BadInput invalid) {
            return new Outcome(Decision.BAD_REQUEST, null);
        } catch (GeneralSecurityException unavailable) {
            // HMAC provider/configuration fault: fail closed.
            return new Outcome(Decision.UNAVAILABLE, null);
        } catch (RuntimeException unavailable) {
            // Nonce/credential store or unexpected infra fault:
            // never fall back to accept.
            return new Outcome(Decision.UNAVAILABLE, null);
        }
    }

    private static Request addSignature(
            Request unsigned, byte[] testKey)
            throws GeneralSecurityException {
        Map<String, String> h = singleHeaders(unsigned.fields());
        validate(unsigned, h);
        byte[] tag = expectedTag(unsigned, h, testKey);
        String wire = "v1=" + Base64.getUrlEncoder()
                .withoutPadding().encodeToString(tag);

        List<Field> withTag = new ArrayList<>(unsigned.fields());
        withTag.add(new Field("X-Signature", wire));
        return new Request(unsigned.method(), unsigned.authority(),
                unsigned.rawPath(), unsigned.rawQuery(),
                withTag, unsigned.rawBody());
    }

    private static Request withBody(Request r, byte[] body) {
        return new Request(r.method(), r.authority(),
                r.rawPath(), r.rawQuery(), r.fields(), body);
    }

    private static Request withField(
            Request r, String name, String replacement) {
        List<Field> changed = new ArrayList<>();
        for (Field old : r.fields()) {
            changed.add(old.name().equalsIgnoreCase(name)
                    ? new Field(old.name(), replacement)
                    : old);
        }
        return new Request(r.method(), r.authority(),
                r.rawPath(), r.rawQuery(),
                changed, r.rawBody());
    }

    private static void expect(
            Decision actual, Decision expected) {
        if (actual != expected) {
            throw new AssertionError(
                    "Expected " + expected + ", got " + actual);
        }
    }

    public static void main(String[] args) throws Exception {
        byte[] secret = HEX.parseHex(
                "000102030405060708090a0b0c0d0e0f"
              + "101112131415161718191a1b1c1d1e1f");
        String keyId = "merchant-test-k1";
        Map<String, Credential> registry = Map.of(
                keyId, new Credential("merchant-test", secret, true));
        Clock fixed = Clock.fixed(
                Instant.ofEpochSecond(1795800000L), ZoneOffset.UTC);

        Request unsigned = new Request(
                "POST", "api.example.test",
                "/v1/payments", "currency=VND&orderId=42",
                List.of(
                        new Field("Content-Type", "application/json"),
                        new Field("Idempotency-Key", "payment-42"),
                        new Field("X-Key-Id", keyId),
                        new Field("X-Timestamp", "1795800000"),
                        new Field("X-Nonce",
                                "8b3d47ad5a6e4c97a0cf3183c95da0e1")
                ),
                "{\"amount\":100000}".getBytes(StandardCharsets.UTF_8)
        );
        Request valid = addSignature(unsigned, secret);
        LocalNonceStore store = new LocalNonceStore();

        expect(verify(valid, registry, store, fixed, p -> true)
                .decision(), Decision.ACCEPT);

        // Same valid tag + same nonce: replay MUST be rejected.
        expect(verify(valid, registry, store, fixed, p -> true)
                .decision(), Decision.REPLAY);

        // Body changed with old tag: bad signature, not replay.
        Request badBody = withBody(valid,
                "{\"amount\":900000}"
                    .getBytes(StandardCharsets.UTF_8));
        expect(verify(badBody, registry, store, fixed, p -> true)
                .decision(), Decision.UNAUTHENTICATED);

        // Duplicate header (case-insensitive) is malformed.
        List<Field> repeated = new ArrayList<>(valid.fields());
        repeated.add(new Field("x-signature",
                singleHeaders(valid.fields()).get("x-signature")));
        Request duplicate = new Request(valid.method(),
                valid.authority(), valid.rawPath(), valid.rawQuery(),
                repeated, valid.rawBody());
        expect(verify(duplicate, registry, store, fixed, p -> true)
                .decision(), Decision.BAD_REQUEST);

        // Unsupported signature version must not downgrade.
        Request version2 = withField(valid, "X-Signature",
                "v2=" + singleHeaders(valid.fields())
                        .get("x-signature").substring(3));
        expect(verify(version2, registry, store, fixed, p -> true)
                .decision(), Decision.BAD_REQUEST);

        // Old timestamp but otherwise correctly signed.
        Request oldUnsigned = withField(
                unsigned, "X-Timestamp", "1795799600");
        Request oldSigned = addSignature(oldUnsigned, secret);
        expect(verify(oldSigned, registry, new LocalNonceStore(),
                    fixed, p -> true)
                .decision(), Decision.STALE);

        // Same tag under revoked credential: reject.
        Map<String, Credential> revoked = Map.of(
                keyId, new Credential("merchant-test", secret, false));
        expect(verify(valid, revoked, new LocalNonceStore(),
                    fixed, p -> true)
                .decision(), Decision.UNAUTHENTICATED);

        // Authn succeeds, but authorization can still deny.
        expect(verify(valid, registry, new LocalNonceStore(),
                    fixed, p -> false)
                .decision(), Decision.FORBIDDEN);

        // Replay store unavailable: never silently accept.
        NonceStore brokenStore = (k, expiry, now) -> {
            throw new IllegalStateException("Test store unavailable");
        };
        expect(verify(valid, registry, brokenStore, fixed, p -> true)
                .decision(), Decision.UNAVAILABLE);

        System.out.println("PASS: HMAC reject decisions verified");
    }
}
```

Run with Java 17+ (assuming saved under the matching class name):

```bash
javac RejectInvalidHmacRequestDemo.java
java RejectInvalidHmacRequestDemo
```

**What the example has and does not have:**

- Has **rule-based rejection**, HMAC byte comparison, strict signature parsing, credential ACTIVE check, freshness, replay claim, and an authorization hook.
- Lacks a real HTTP server, real proxy, TLS handling, raw HTTP field parser, multi-tenant scopes, secret manager, DB/Redis nonce store, JSON schema validator, or idempotency transactions.
- `LocalNonceStore` is atomic only within **one JVM** and retains entries until process exit; production requires TTL cleanup and atomic claims across all instances.
- `Request` clones the body to limit post-capture byte mutation; the code still assumes the HTTP adapter supplied exact raw body bytes and field occurrences.
- `credentials` passed in tests is a map; production must use a trusted registry and **fail closed on registry errors**, never treating an empty map caused by connection failures as "unknown key" and misclassifying system health.
- `authorization` is an illustrative hook. Real authorization requires principal, action, resource/tenant, and business conditions—not just a predicate on principal name.
- Does not accept or check `Content-Encoding` because the endpoint supports only uncompressed JSON; ingress must reject out-of-contract content codings **before** mutating the body, or verification may run over the wrong representation.

**Key takeaway for real implementation:** `verify` catches `RuntimeException` to demonstrate fail-closed behavior. Production must classify/log internal reasons cleanly and **never mask programming bugs or return success responses**; do not turn runtime errors into credential-invalid just so "everything returns 401".

## 12. Multi-Instance Testing: Replay Is Only One Part of the Pipeline

Nonce store testing must verify **atomicity** and shared scope:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Verifier instance A
    participant B as Verifier instance B
    participant S as Shared nonce store
    C->>A: Signed request, nonce=N
    C->>B: Same request, nonce=N
    A->>A: Valid HMAC
    B->>B: Valid HMAC
    A->>S: Claim keyId:N (atomic)
    B->>S: Claim keyId:N (atomic)
    S-->>A: Claimed
    S-->>B: Already exists
    A->>A: Proceed to authorization
    B->>B: Reject replay
```

Never check nonces in two separate `get → put` steps. If the same nonce reaches two nodes and both observe "not found", both can accept.

**Production reality:** Use Redis/DB with atomic conditional writes and proper TTLs. Test failure modes: claim timeouts, network partitions, replica lag, key expiration, rollbacks, and failovers; never rely on an eventually consistent cache for single-use enforcement.

### Retrying POST Does Not Mean Replaying Is Valid

A processed payment POST whose response was lost can be retried by the client using:

- **Fresh nonce/timestamp/signature**.
- **The same signed `Idempotency-Key`**, with matching business fingerprint.
- An atomic business idempotency store returning the completed result or corresponding status, **without creating a second payment**.

If the client reuses the **exact old request**, replay control must reject it. If the client creates a **new request with a fresh nonce** for the same action, HMAC/replay allows it through; **idempotency** is the layer preventing duplicate effects.

## 13. Wrongful Rejections at Gateways and Proxies: Checking Trust Boundaries

A valid request can traverse multiple hops:

```mermaid
flowchart LR
    C["Client signs HMAC"] --> G["Load balancer / API gateway"]
    G --> V["HMAC verifier"]
    V --> R["Credential registry"]
    V --> N["Nonce store"]
    V --> A["Authorization"]
    A --> B["Business handler"]
```

Mutations to test:

| Scenario | Risk | Safe Outcome |
| --- | --- | --- |
| Gateway strips `X-Signature` | Server lacks proof. | Reject, no default "trusted internal bypass". |
| Gateway merges duplicate auth headers | Verifier loses info, handler may pick a different value. | Reject at ingress holding raw occurrences. |
| Gateway rewrites `/public/v1/payments` → `/v1/payments` | Client/server canonical paths differ. | Lock verification before rewrite or trusted logical path per contract. |
| Proxy alters `Host` or `:authority` | Request could switch service/tenant. | Sign/pin trusted authority; reject mismatches. |
| Proxy sorts query, decodes `%2F`, or handles duplicates | URI signed by verifier differs from URI run by router. | Reject ambiguity, verify end-to-end semantic alignment. |
| Client injects `X-Original-URI` or `X-Authenticated-Client` | Backend trusts spoofed metadata. | Gateway strips/overwrites at trust boundary; protect internal channel. |
| Proxy auto-decompresses/re-encodes body | Raw body SHA-256 differs or backend uses different payload. | Verify at exact signed boundary or fail closed; never drop body digest. |
| HTTP/1.1 ↔ HTTP/2 | Header names, request targets, transfer framing differ in form. | Sign **canonicalized semantic components**, never raw framing. |
| Direct backend access bypassing gateway | Bypasses HMAC/authorization. | Block with network ACLs and internal auth. |
| Verifier fails and gateway "falls back to allow" | Authentication layer lost. | Never let unverified requests proceed. |

### Two Valid Architectures with Distinct Conditions

**Gateway verifies before rewrite:** the gateway holds the raw signed data, verifies HMAC, and establishes the principal on a trusted internal channel; the backend must be unreachable directly from the Internet. Identity propagation must be protected (mTLS, trusted service boundary, or equivalent).

**Service verifies behind gateway:** the gateway must preserve signed parts verbatim or forward a **source-authenticated representation of the original request** per contract. The service **never trusts** `X-Forwarded-*`, `X-Original-URI`, or `X-Authenticated-Client` if they could originate from the client.

**Never "fix" mismatches by removing method, path, query, headers, or body from signing** when they affect permissions and business behavior.

## 14. HTTP Status, Error Bodies, and Preventing Information Leaks

An internal decision need not map one-to-one to a public HTTP status code. Example policy:

| Condition | Internal Decision | Applicable HTTP Response |
| --- | --- | --- |
| Bad framing/field syntax, duplicate header, oversized body. | `BAD_REQUEST` / `PAYLOAD_TOO_LARGE` | **400**, **413**, or appropriate 4xx. |
| Missing/malformed signature, invalid key, HMAC mismatch. | `UNAUTHENTICATED` | Typically **401** per API contract. |
| Expired timestamp or reused nonce. | `STALE` / `REPLAY` | May use **401**/generic auth error to avoid leaking details; choose consistently. |
| Valid credential tag yet principal unauthorized. | `FORBIDDEN` | Typically **403**. |
| Duplicate idempotency key with different business payload. | `IDEMPOTENCY_CONFLICT` | May return **409** per contract. |
| Rate limiting/throttling. | `RATE_LIMITED` | **429** and appropriate retry policy. |
| Secret store/nonce store/provider unavailable. | `UNAVAILABLE` | **503** or suitable service error, **never allow**. |

**Note on 401:** HTTP `401 Unauthorized` ties into the `WWW-Authenticate` challenge mechanism under the HTTP authentication framework. For a custom HMAC scheme, an API must specify how challenges interact or select responses per architecture/gateway; **never assume every `X-Signature` scheme automatically complies with an HTTP authentication challenge standard**.

An external response should avoid leaking internals:

```json
{
  "error": "request_not_authenticated",
  "requestId": "req-test-0142"
}
```

This is an **illustrative** JSON response, not a mandatory schema.

Never return details to an attacker such as:

- "Key `merchant-42-k2` exists and expires tomorrow."
- "Signature matched except for the last three bytes."
- Secret, full bytesToSign, raw payment body, or real tag.
- Contents from the credential registry, nonce store, or authorization system.

**Internal logging:** classify as `malformed`, `bad_signature`, `unknown_or_inactive_key`, `stale`, `replay`, `forbidden`, `upstream_unavailable` with correlation ID and minimized metadata. Log access controls, masking auth headers, and retention policies are also security controls.

## 15. Rejected Request Test Matrix

Run tests at three levels: **unit verifier**, **HTTP integration**, and **end-to-end through real gateways/proxies**. Unusual body/query cases must run in **authorized** test environments, never with production credentials.

| # | Test Case | Expected Decision/Outcome |
| --- | --- | --- |
| 1 | Valid POST, ACTIVE credential, valid tag, fresh nonce, authorized principal. | Accept to business handler. |
| 2 | Missing `X-Signature`. | Reject, zero operations executed. |
| 3 | Two `X-Signature` headers, including differing field-name casing. | Reject duplicate. |
| 4 | Two differing `X-Key-Id` headers. | Reject duplicate, never pick first/last. |
| 5 | Header containing CR/LF or out-of-contract control chars. | Reject syntax/header injection. |
| 6 | Signature with unsupported `v2=` prefix. | Reject version, no fallback. |
| 7 | Standard Base64 signature containing `+` or `/`. | Reject non-Base64URL encoding. |
| 8 | Signature with `=` padding added. | Reject unpadded grammar violation. |
| 9 | Signature short/long by one char. | Reject length. |
| 10 | Signature with noncanonical pad bits accepted by lax decoders. | Reject via canonical re-encode. |
| 11 | Flip one char in HMAC tag while staying valid Base64URL. | Reject authentication. |
| 12 | Non-existent Key ID. | Reject authentication, never disclose key existence. |
| 13 | Key ID belonging to another tenant or environment. | Reject credential policy. |
| 14 | Revoked/expired/disabled key. | Reject even if HMAC with old secret matches. |
| 15 | Secret B used with Key ID A. | Reject HMAC/key mismatch. |
| 16 | Secret used as UTF-8 text of un-decoded Base64 string. | Tag differs from golden fixture, reject. |
| 17 | Client uses algorithm other than HmacSHA256. | Reject, no downgrade. |
| 18 | Client sends `GET` method using `POST` tag. | Reject because method is signed. |
| 19 | Client sends `post` method differing from exact allowlist. | Reject unsupported method. |
| 20 | Swap path `/v1/payments` to `/v1/refunds`. | Reject contract/signature. |
| 21 | Swap query `orderId=42` to `orderId=99`. | Reject signature. |
| 22 | Query `orderId=42&orderId=99`. | Reject duplicate/ambiguity. |
| 23 | Query with `%2F`, `%252F`, or out-of-contract encoding ambiguity. | Reject canonicalization. |
| 24 | Switch `Content-Type` from JSON to form. | Reject policy/signature. |
| 25 | JSON body alters `amount` while keeping tag. | Reject HMAC. |
| 26 | Body adds space, LF, CRLF, or BOM. | Reject raw-body mismatch. |
| 27 | Semantically equal JSON with different field order, keeping old tag. | Reject raw-body mismatch. |
| 28 | Truncated, over-quota, or decode-failing body stream. | Reject, never execute partial body. |
| 29 | Request lacks body while digest was signed for another body. | Reject. |
| 30 | Timestamp expressed in milliseconds. | Reject grammar/freshness. |
| 31 | Non-numeric or overflowing timestamp. | Reject syntax. |
| 32 | Timestamp 1 second older than window. | Reject freshness even with valid tag. |
| 33 | Timestamp too far in future. | Reject freshness even with valid tag. |
| 34 | Timestamp altered without recomputing tag. | Reject HMAC. |
| 35 | Nonce altered without recomputing tag. | Reject HMAC. |
| 36 | Valid HMAC yet duplicate nonce. | Reject replay. |
| 37 | Two verifier instances claim same nonce concurrently. | Only one claim succeeds. |
| 38 | Nonce store fails or times out. | Fail closed, never bypass replay protection. |
| 39 | Secret store/HMAC provider fails. | Fail closed, never "accept unsigned". |
| 40 | Gateway strips signature or alters signed header. | Reject, no fallback. |
| 41 | Gateway rewrites host/path/query prior to verifier. | Verify only contract-compliant data; mismatches fail closed. |
| 42 | Proxy reserializes JSON or decompresses body. | Detect body mismatch/incompatible verification point. |
| 43 | Client sends spoofed `X-Authenticated-Client`. | Header stripped/overwritten, never determines principal. |
| 44 | Direct backend access bypassing gateway. | Blocked via internal network/auth. |
| 45 | Client A validly signs request to resource B. | Authentication may pass; authorization denies. |
| 46 | POST retried with fresh nonce, same idempotency key/body. | Does not execute business side effect twice. |
| 47 | Retry with same idempotency key yet different body. | Idempotency conflict per contract. |
| 48 | High-rate flood of forged requests. | Rate limits/size bounds protect resources, never bypass auth. |
| 49 | Replay nonce right near TTL boundary at end of freshness window. | Still rejected if nonce claimed and request remains valid. |
| 50 | HTTP/1.1 translated to HTTP/2 through gateway. | Canonical semantic data preserved; valid requests pass, invalid still reject. |

### Writing Useful Assertions

Do not merely assert HTTP 401. Also verify:

- **Zero side effects**: DB writes no payment, emits no events, sends no messages.
- **No nonce claim** on bad tags; nonces are claimed only after signature and freshness pass.
- **No bypass** if secret store/nonce store fails.
- **No principal assigned** prior to credential and signature verification.
- **No secret leaks** in logs/errors.
- **Never turn authn fail into authz allow** during middleware exception handling.
- **Never accept an already-spent request** on another cluster node.

## 16. Troubleshooting: Why Did the Server Reject a "Valid-Looking" Request?

When a client reports "I signed with HMAC-SHA256 and still got 401", compare **non-sensitive fixtures** and diagnose in order:

```text
01. API signing protocol version/algorithm policy
02. Credential keyId -> right secret bytes, credential status
03. Wire method vs. handler-executed method
04. Authority/host before and after gateway
05. Raw path, encoded path, dot segments, prefix rewrites
06. Raw query, duplicate semantics, canonical query
07. List of signed header names and all field occurrences
08. Content-Type, Idempotency-Key, Timestamp, Nonce
09. Raw body length/bytes, SHA-256 body digest
10. JSON serialization, Content-Encoding, proxy transforms
11. Canonical request bytes: UTF-8, LF, no trailing LF
12. String-to-sign prefix/version and bytes
13. Raw HMAC-SHA256 expected/provided tags, exact 32 bytes
14. Base64URL grammar, padding/pad bits, X-Signature field
15. Freshness window, server clock, atomic nonce store/TTL
16. Authenticated principal, resource/tenant, and authorization
17. Idempotency key/body fingerprint if POST retry
```

**Interpreting results:**

| Observation | First Suspect |
| --- | --- |
| SHA-256/HMAC known-answer test fails | JCA algorithm/provider, secret bytes, crypto code. |
| Client and server raw HMAC tags differ | Secret or **bytesToSign** mismatch. |
| Raw tags match yet server rejects | Credential status, timestamp, nonce, encoding/parser policy, or authorization. |
| Direct call passes yet fails through gateway | URI/header/body rewrite, trusted-header config, or verification point. |
| HMAC passes yet POST executes twice | Replay/nonce store, retry/idempotency, or transaction concurrency. |
| Request has valid tag yet writes to wrong tenant | Authorization and parser/routing differential; not "HMAC granted permission". |

**Never fix bugs by shrinking what is signed**, disabling nonce checks, or allowing every key. Fix canonicalization, byte provenance, contracts, trust boundaries, or credential policies.

## 17. Practicing Designing Invalid-Request Rejection

### Exercise A: Distinguishing Rejection Causes

A payment API receives four requests:

1. Invalid characters in `X-Signature` with valid timestamp/nonce.
2. Valid signature, timestamp 10 seconds older than window.
3. Valid signature, in-window timestamp, already-claimed nonce.
4. Valid signature, fresh nonce, yet merchant A POSTs to merchant B's resource.

**Requirement:** name the rejection layer, whether the nonce is claimed, and any side effects. **Expected outcome:** (1) authentication reject, **no claim**; (2) stale reject, **no claim**; (3) replay reject; (4) authorization deny, zero business execution. Whether nonces are claimed before or after authorization follows explicit policy; in the demo, nonces are claimed before authorization.

### Exercise B: Concurrency Testing Across Two Nodes

Send two HTTP POSTs with the **exact same key ID, timestamp, nonce, and valid HMAC** concurrently through two instances.

**Pass criteria:** only one request claims the nonce; if a request fails authorization, neither executes beyond its permissions. Use a shared atomic store rather than per-node `ConcurrentHashMap`.

### Exercise C: Testing Gateways and Parser Differentials

Send simulated requests with duplicate query `?to=alice&to=bob`, encoded slashes, and duplicate `X-Key-Id`. Compare data signed by the verifier with routes/parameters consumed by the business parser.

**Pass criteria:** zero ambiguous requests accepted; ingress/verifier and backend share the exact same interpretation of verified data; never trust caller-declared original-URI or principal headers.

## 18. Self-Check Questions

**Q1.** Why is a request carrying an `X-Signature` header not yet considered authenticated?

*Answer:* The header is merely a caller-supplied value. The server must strictly parse, select the secret from the registry, reconstruct signing input, and verify HMAC alongside credential state, freshness, and replay.

**Q2.** Should the nonce be claimed before computing HMAC to save CPU?

*Answer:* No. An attacker could submit forged tags carrying legitimate user nonces, occupying them without any proof of authentication.

**Q3.** If a client sends two differing `X-Key-Id` headers, should the server pick first or last?

*Answer:* Under a single-valued contract, **reject duplicates**. Picking first/last can diverge from proxy/framework behavior and cause credential confusion.

**Q4.** If HMAC is valid over the body, is changing `Content-Type` dangerous?

*Answer:* Yes, if the backend picks its parser based on Content-Type. Headers affecting body interpretation must be signed or reliably pinned; a raw body digest alone does not bind parser metadata.

**Q5.** Why is a secret store outage never a reason to let a request pass?

*Answer:* Because the server cannot prove the caller possesses the credential. Failing closed means rejecting or returning a temporary error, never skipping authentication.

**Q6.** With a 300-second nonce TTL and a ±300-second freshness window, is it always sufficient?

*Answer:* No. A future timestamp can remain valid for nearly 600 seconds from earliest receipt. TTL must cover the entire interval during which the request stays acceptable, plus a reasonable margin.

**Q7.** Does `MessageDigest.isEqual` make an HTTP endpoint completely constant-time?

*Answer:* No. It is a raw-tag comparison primitive reducing timing leaks during comparison; lookup, parsing, authorization, and networking can still create timing differences.

**Q8.** A key is revoked yet the HMAC signature still matches the old secret: accept?

*Answer:* No. Credential status is a requirement independent of HMAC's mathematical validity.

**Q9.** How should a valid-HMAC request from merchant A targeting merchant B's resource be handled?

*Answer:* Authentication may succeed, yet authorization must check principal A against resource B and **deny if unauthorized**.

**Q10.** If a gateway rewriting paths causes signature mismatches, should the path be dropped from the canonical request?

*Answer:* No. Align the verification point or a canonical logical path across the trust boundary; omitting the path weakens binding the signature to the resource/endpoint.

**Q11.** If a signature is bad and the server returns `UNAVAILABLE`, does that mean the request was authenticated?

*Answer:* No. `UNAVAILABLE` indicates an inability to verify and must still **fail closed**, assigning no principal and executing no business logic.

**Q12.** Do a valid HMAC and a fresh nonce guarantee a POST will not create a duplicate payment?

*Answer:* No. Anti-replay stops resending old requests; retries with fresh nonces require an **idempotency store/transaction policy** to prevent duplicate business effects.

---

## References

- [RFC 2104 – HMAC: Keyed-Hashing for Message Authentication](https://www.rfc-editor.org/rfc/rfc2104): HMAC and properties of keyed MACs.
- [RFC 4231 – Test Vectors for HMAC-SHA-224/256/384/512](https://www.rfc-editor.org/rfc/rfc4231): independent test vectors for HMAC-SHA256.
- [RFC 3986 – URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): path, query, and percent-encoding.
- [RFC 4648 – The Base16, Base32, and Base64 Data Encodings](https://www.rfc-editor.org/rfc/rfc4648): Base64URL, padding, and canonical encoding.
- [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): method semantics, fields, status codes, and authentication.
- [RFC 9112 – HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): HTTP message framing and request parsing.
- [RFC 9421 – HTTP Message Signatures](https://www.rfc-editor.org/rfc/rfc9421): standard signature base and covered components; differs from custom `VERIFY-REJECT-V1` in this lesson.
- [RFC 9530 – Digest Fields](https://www.rfc-editor.org/rfc/rfc9530): HTTP content and representation digests.
- [Oracle Java SE 17 – `javax.crypto.Mac`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/crypto/Mac.html): HMAC API.
- [Oracle Java SE 17 – `MessageDigest.isEqual`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/MessageDigest.html): tag byte comparison.
- [Oracle Java SE 17 – `Base64`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Base64.html): strict signature codec.
- [Oracle Java SE 17 – `ConcurrentHashMap`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): single-JVM atomic `compute` example, not a substitute for production shared stores.

**Key takeaway:** A secure HMAC verifier must **reject every request it cannot verify completely**: ambiguous HTTP data, malformed signatures/bytes, revoked credentials, mismatched canonical request/HMAC, out-of-window timestamps, spent nonces, or unavailable verification infrastructure. **Never claim a nonce before valid HMAC, never allow requests on verification failures, and never confuse authentication with authorization.** Even after tags match, replay protection, authorization, and idempotency must still be enforced; across proxies/gateways, the data signed by the verifier must be the **exact request executed by the backend**.
