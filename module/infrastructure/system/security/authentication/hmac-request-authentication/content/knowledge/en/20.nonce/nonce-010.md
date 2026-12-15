# Testing Nonces

## 1. What Does Nonce Testing Prove?

An HTTP request can carry a **valid HMAC** and still should never be executed a second time. When an attacker copies the exact method, URI, headers, body, and signature of a previously sent request, the server recomputes the exact same HMAC tag. If the system verifies only the signature, that copy leads to a **replay attack**—especially dangerous for payments, order creation, permission changes, or fund transfers.

In module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`, requests are signed using a shared secret over a **canonical request** containing method, URI, signed headers, and body digest; the server verifies HMAC, checks timestamp/nonce, manages key rotation, traverses gateways/proxies, and separates authentication from authorization. The **Testing Nonces** lesson in the **Nonce** chapter focuses on building **test evidence** that anti-replay protection genuinely works across the distributed system, not merely inside a single Java class.

Suppose an API accepts:

```http
POST /v1/payments?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: merchant-42
X-Key-Id: key-2026-b
X-Timestamp: 1790000015
X-Nonce: AAECAwQFBgcICQoLDA0ODw
X-Idempotency-Key: payment-701
X-Signature: <base64url-hmac-sha256>

{"paymentId":"p-701","amount":120000}
```

`X-Nonce` is a unique value per request. It enters the **signed input**, and the server must record its first use once HMAC and timestamp pass. Any subsequent reuse of that nonce within the defined scope must be rejected.

**Core point of this lesson:** testing nonces is not just writing `assert nonce1 != nonce2`. You must verify **where nonces are generated, whether nonces are signed, how replay storage keys are scoped, whether inserts are atomic, whether TTL covers the entire window, whether failure policy fails closed, and whether multiple replicas behave consistently**.

Learning objectives:

- Write **security invariants** for nonces: uniqueness, unpredictability, format validity, signed binding, post-MAC claiming, and retention past window end.
- Generate **128-bit nonces via CSPRNG** and encode them in unpadded Base64url into **22 ASCII characters**; distinguish fixed test fixtures from production nonces.
- Test duplicate headers, noncanonical encoding, signed nonce tampering, verbatim request replay, and nonce reuse with a **newly re-signed request**.
- Build an **atomic insert-if-absent** `NonceStore.claim` and test races across dozens of concurrent requests and multiple verifiers.
- Verify **namespacing by environment + verified client**, avoiding accidentally resetting replay protection across key rotation.
- Compute TTLs for **asymmetric** timestamp windows (300 seconds past, 30 seconds future) plus safety margin.
- Distinguish replay rejection, business idempotency, key compromise, and authorization failure.
- Build a Java 17 lab with injectable `Clock`, independent cryptographic test vectors, concurrency tests, and prioritized hands-on exercises.

## 2. Where Do Nonces Sit in the Threat Model?

### 2.1. Nonces are neither secrets nor signatures

A nonce (*number used once*) is a value marking **one-time use**. In HMAC request protocols, nonces normally need not be secret, yet must be **unpredictable** and have negligible collision odds.

| Component | Role | Enough Against Replay Alone? |
| --- | --- | --- |
| HMAC-SHA256 tag | Proves request bytes tie to shared secret | **No**, copies carry identical tags |
| Signed timestamp | Limits how long a request can be valid | **No**, replays inside the window still pass |
| Signed nonce + atomic replay store | Blocks reusing a nonce within policy scope | **Yes**, when TTL/scope/atomicity are right |
| Signed idempotency key | Prevents business logic repeating one logical action | **Distinct from nonce**; supports safe retries |
| Authorization | Verifies principal is permitted for action/resource | Does not replace nonces or HMAC |
| TLS | Protects against eavesdropping/tampering on the wire | Does not replace application-level replay state |

A nonce is not a password; nonces alone cannot authenticate anything. Requests with regex-valid `X-Nonce` yet bad HMAC **must never be claimed**, or attackers could fill the replay store or pre-occupy real clients' nonces.

### 2.2. Invariants to turn into tests

A production system should enforce at least eight invariants:

1. **Proper generation:** clients generate nonces with a CSPRNG and adequate entropy—never public counters, plain timestamps, or predictably seeded `Random`.
2. **Proper parsing:** the HTTP parser supplies **one** signed `X-Nonce`; case-variant duplicates, CR/LF, or noncanonical encodings are rejected.
3. **Proper signing:** the exact nonce used for claiming enters the canonical HMAC input; altering the nonce while keeping the old tag fails verification.
4. **Proper claim timing:** replay state is recorded only after **valid MAC and in-window timestamp**.
5. **Atomic claiming:** for an active replay key, **at most one** claim succeeds, even across multiple threads/replicas.
6. **Proper scope:** reusing a nonce by one verified client across its key IDs in the same environment is rejected; distinct clients can share a nonce without false positives if policy allows.
7. **Sufficient retention:** replay records outlive the **final moment** a request's timestamp can still be accepted, including future skew and margin.
8. **Fail-closed:** if the server cannot verify a nonce is unused, sensitive requests must not execute.

Never conflate "at most one claim" with "guaranteed one successful business execution": a service may crash **after claiming yet before committing the transaction**. Retries require **re-signed fresh nonces** and **stable idempotency keys**, never letting old nonces pass.

### 2.3. Three replay types to test separately

**R1 — Verbatim request replay:**

```text
POST /v1/payments + timestamp T + nonce N + body B + tag S
                         ↓ exact copy
POST /v1/payments + timestamp T + nonce N + body B + tag S
```

HMAC matches on both; the nonce store must reject the copy after the initial claim.

**R2 — Re-signing new content while keeping the old nonce:**

```text
Request 1: nonce N, amount=120000, HMAC S1 -> claimed N
Request 2: nonce N, amount=130000, HMAC S2 -> must reject nonce N
```

Both MACs can be valid. Comparing only full signatures or request hashes to detect replay is insufficient: if policy requires one-time nonces per client, the **same N must not be reused on another request**.

**R3 — Replay across two keys/replicas:**

```text
Verifier A: client=merchant-42, keyId=key-2026-a, nonce=N
Verifier B: client=merchant-42, keyId=key-2026-b, nonce=N
```

Keying replay by `(clientId,keyId,nonce)` lets key rotation open two namespaces for the same principal. This lesson's illustrative contract uses `(environment,verifiedClientId,nonce)`; tests must catch old nonces sneaking through when keys change.

## 3. Nonce Generator: Randomness, Format, and Testing

### 3.1. Generating 128 bits with `SecureRandom`

A random **16-byte = 128-bit** nonce spans `2^128` values, fitting many APIs when the generator is sound and unbiased. We pick **unpadded** Base64url to transport cleanly in HTTP headers.

```java
import java.security.SecureRandom;
import java.util.Base64;

public final class NonceGeneratorV1 {
    private static final SecureRandom RANDOM = new SecureRandom();

    private NonceGeneratorV1() {}

    public static String newNonce() {
        byte[] bytes = new byte[16];
        RANDOM.nextBytes(bytes);
        return Base64.getUrlEncoder().withoutPadding()
            .encodeToString(bytes);
    }

    public static void main(String[] args) {
        String nonce = newNonce();
        if (nonce.length() != 22) {
            throw new AssertionError("Unexpected nonce encoding length");
        }
        System.out.println(nonce); // Log in lab only, not broadly.
    }
}
```

**Never use:**

```java
// Never use insufficiently secure generators for anti-replay nonces.
String nonce = Long.toString(System.currentTimeMillis());
String nonce = String.valueOf(new java.util.Random().nextLong());
String nonce = "0000000000000000000000";
```

Systems can use counters **if** the protocol designs stateful monotonic collision-free counters bound properly to credentials/initialization; however, counters are predictable and error-prone across resets and horizontal scaling. In this lesson, a **128-bit random nonce policy** minimizes collisions and simplifies SDK interoperability.

### 3.2. Why do 16 bytes become 22 characters?

Base64 encodes 3 bytes into 4 characters. For 16 bytes:

```text
Raw nonce: 16 bytes = 128 bits
Padded Base64 length = 4 * ceil(16/3) = 24 characters
16 mod 3 = 1 -> Base64 has two trailing '=' padding chars
Base64url no-padding = 24 - 2 = 22 characters
```

Public fixture of this lesson:

```text
Nonce raw bytes (hex): 000102030405060708090a0b0c0d0e0f
Nonce Base64url no padding: AAECAwQFBgcICQoLDA0ODw
Encoded length: 22
```

**Use this nonce strictly in tests.** Because it is public, it represents zero production entropy. Fixed test vectors validate HMAC and wire formats; real requests require fresh `SecureRandom` values per signing.

### 3.3. Strict nonce validation on the server

Contract V1 specifies nonces are **16 bytes encoded as unpadded Base64url**, not an arbitrary "long enough" string.

Server algorithm:

1. Require exact 22 characters from alphabet `[A-Za-z0-9_-]`.
2. **Reject** `=`, `+`, `/`, whitespace, CR/LF, non-ASCII, or Unicode lookalikes.
3. Base64url-decode to **exactly 16 bytes**.
4. Re-encode with unpadded Base64url and require **exact match** with the input to eliminate noncanonical aliases (unused pad bits).
5. Use those **exact 16 raw bytes** in replay-key derivation or a single canonical representation—never form-decode a second time.

For the fixture nonce ending in `w`, a permissive decoder might decode a variant ending in `x` to the exact same 16 bytes due to unused trailing bits; **the protocol must reject noncanonical aliases**. Never let the verifier and Redis represent the same nonce in two different ways.

```java
import java.util.Base64;

public static byte[] decodeNonceV1(String text) {
    if (text == null || !text.matches("[A-Za-z0-9_-]{22}")) {
        throw new IllegalArgumentException("Invalid nonce format");
    }
    final byte[] raw;
    try {
        raw = Base64.getUrlDecoder().decode(text);
    } catch (IllegalArgumentException malformed) {
        throw new IllegalArgumentException("Malformed nonce", malformed);
    }
    if (raw.length != 16
            || !Base64.getUrlEncoder().withoutPadding()
                .encodeToString(raw).equals(text)) {
        throw new IllegalArgumentException("Noncanonical nonce");
    }
    return raw;
}
```

### 3.4. Should you test "the nonce generator never collides"?

A unit test cannot mathematically prove a random generator will **never** collide, because any finite random generator has non-zero collision odds. Birthday approximation for `n` independent 128-bit nonces:

\[
P(\text{collision}) \approx \frac{n(n-1)}{2^{129}}
\]

At `n = 10^9`, probability is roughly `1.47×10^-21` (assuming genuinely uniform, independent nonces). That probability is tiny, **not zero**.

Useful tests:

- Verify `SecureRandom`, exact byte length, and canonical Base64url format.
- Generate thousands of nonces in smoke tests to catch obvious repeats, yet **never treat "no collisions in test" as proof the CSPRNG is secure**.
- Test for fixed seeds or bad state reuse across restarts/process forks.
- Verify nonces do not leak client ID, timestamp, secrets, or personal data in reversible ways.

If `SecureRandom` or entropy sources are unavailable, never fall back to `Random` just to keep signing sensitive requests.

## 4. Nonces Must Be Signed: Contract `HTTP-HMAC-NONCE-TEST-V1`

To write reproducible tests, this lesson uses the lab-defined contract **`HTTP-HMAC-NONCE-TEST-V1`**; it is not a universal HTTP HMAC standard across products.

### 4.1. Signed components and singleton headers

The lab request is `POST /v1/payments?currency=VND` against authority `api.example.test`, with exact JSON body bytes. Signed headers:

| Header | Fixture Value | Policy |
| --- | --- | --- |
| `Content-Type` | `application/json` | Required, exactly one occurrence |
| `X-Client-Id` | `merchant-42` | Opaque ID, exactly one occurrence |
| `X-Key-Id` | `key-2026-b` | Selects candidate credential, signed |
| `X-Timestamp` | `1790000015` | Canonical Unix epoch seconds |
| `X-Nonce` | `AAECAwQFBgcICQoLDA0ODw` | 22-char Base64url, 16 raw bytes |
| `X-Idempotency-Key` | `payment-701` | Signed; used separately for business logic |
| `X-Signature` | 43-char Base64url tag | Excluded from signed input, yet must validate duplicates/format |

Rules:

1. HTTP header names are ASCII tokens and **case-insensitive**; normalize to lowercase ASCII. Header **values** (nonce, IDs, signature) are **case-sensitive**.
2. Reject missing/duplicate case-insensitive signed fields **before frameworks/proxies coalesce them**. Duplicates with identical values are still rejected.
3. Adapters must handle OWS syntax properly per HTTP version; semantic values in this contract contain no SP/HTAB and must never have CR/LF trimmed away to "fix" input.
4. Timestamp and nonce are **both HMAC inputs**; changing either while keeping the old tag must fail HMAC or validation.
5. External authority comes from trusted ingress, never caller-supplied `X-Forwarded-Host`; raw path/query must be captured consistently at signing and verification boundaries.
6. Body SHA-256 is computed over **exact bytes** after HTTP transfer framing, prior to JSON re-serialization. The fixture contract requires identity content coding.
7. Signature carries the full 32-byte HMAC-SHA256 tag as 43 unpadded Base64url characters; strict decoder enforces canonical re-encoding.
8. Version and line order are fixed; signer/verifier must not append a trailing LF.
9. Key ID only selects a secret **from a trusted credential store**—it does not prove ownership. Principal is assigned only after HMAC, freshness, and nonce claim pass.
10. Any other headers affecting authorization/funding sources/accounts must be signed or guarded at an equivalent trust boundary.

### 4.2. Exact 12-line canonical request

```text
HTTP-HMAC-NONCE-TEST-V1
POST
/v1/payments
currency=VND
authority:api.example.test
content-type:application/json
x-client-id:merchant-42
x-key-id:key-2026-b
x-timestamp:1790000015
x-nonce:AAECAwQFBgcICQoLDA0ODw
x-idempotency-key:payment-701
2bf71af6acc4b2f2420c473cc7176fccc6c9535544458683201a06cdf300cdd3
```

Lines are joined by LF byte `0x0A`, **no trailing LF**, UTF-8 encoded; **304 bytes total**. The last line is lowercase SHA-256 hex of the body:

```json
{"paymentId":"p-701","amount":120000}
```

The JSON body fixture has **no** trailing newline. `X-Signature` is the **output**, omitted from the 12 lines to avoid circularity.

### 4.3. Independent golden HMAC vector

Using the public 32-byte test key `00` through `1f`:

```text
Test key hex:
000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f

Nonce raw bytes:
000102030405060708090a0b0c0d0e0f
Nonce Base64url:
AAECAwQFBgcICQoLDA0ODw

Body SHA-256:
2bf71af6acc4b2f2420c473cc7176fccc6c9535544458683201a06cdf300cdd3

Canonical request: 12 lines, 304 UTF-8 bytes, LF, no trailing LF

Raw HMAC-SHA256 tag hex (32 bytes):
19e5e130a063cf0e2071d6dea2ac8d005a7532c9ad81f496380146d77da04ada

Base64url HMAC tag, no padding (43 characters):
GeXhMKBjzw4gcdbeoqyNAFp1MsmtgfSWOAFG132gSto
```

This golden vector was computed independently via SHA-256/HMAC-SHA256 on the published byte input. Use it strictly to test **canonicalization, HMAC, and encoding**—never treat timestamp `1790000015` as real "current time". Replay/freshness tests use `Clock.fixed` or freshly re-signed timestamps.

**Why test HMAC together with the nonce?** If both signer and verifier accidentally **omit the nonce from canonical bytes**, their implementations still agree with each other. A golden vector containing `x-nonce:...` catches that bug, while tampering tests changing the nonce and keeping the tag must fail.

## 5. Replay Store: Scope, Atomicity, and Lifecycle

### 5.1. Replay key must anchor on the authenticated principal

V1 policy:

```text
replayKey = (environment, verifiedClientId, rawNonceBytes)
```

Where `verifiedClientId` comes from the **verified credential**, not a caller-supplied role/principal. When a client has two ACTIVE key IDs during rotation, **reusing a nonce across those keys is still rejected**.

Fields to omit from the replay key **when nonces are single-use across all requests of a client**:

- `keyId`: splits one nonce across two keys into two entries.
- `HTTP method`: permits reusing a nonce between GET and POST.
- `URI/path`: permits reusing the same nonce on another endpoint.
- `bodyHash` or `signature`: blocks only verbatim replays, failing to block **re-signing a new request with the same nonce**.
- `timestamp`: lets a client re-sign an old nonce with a new timestamp to evade the replay store.

**Scope note:** Another system might scope nonces per access token or key version, provided policy is published and cross-key/cross-tenant tests verify it. No single replay-key tuple fits every protocol.

### 5.2. Atomic claim is mandatory

Concurrent requests require:

```text
claim(principal, nonce):
  if record absent: create with expiry; return SUCCESS
  else: return DUPLICATE

Concurrent calls with same key:
  exactly one SUCCESS, all others DUPLICATE
```

Broken pseudocode:

```text
if (!store.exists(key)) {
    store.set(key, expiration)
    return OK
}
return REPLAY
```

Two replicas can both see "absent" before either calls `set`. That is a **time-of-check/time-of-use race**.

Suitable implementations:

- **Redis**: atomic `SET key value NX PX ttlMilliseconds` or equivalent. Succeeds only if the key did not exist; TTL travels with the write.
- **Relational database**: nonce table with a unique constraint on the replay key and an atomic `INSERT`; conflict means already used—never `SELECT` then `INSERT`.
- **Distributed KV store**: conditional put / compare-and-set linearizable per key, verified under failover semantics.

Whichever technology you choose, verify **consistency** and failover/replication-lag behavior. An "eventually consistent" cache allowing two writers to both accept a nonce breaks the at-most-once invariant.

### 5.3. Nonce claiming must come after MAC and timestamp

```mermaid
flowchart TD
    A["HTTP request arrives at ingress"] --> B{"Valid headers/parser/format?"}
    B -- "No" --> X["Reject"]
    B -- "Yes" --> C["Server-side credential lookup"]
    C --> D{"Key ACTIVE, valid owner/algorithm?"}
    D -- "No" --> X
    D -- "Yes" --> E["Build canonical bytes, compute HMAC"]
    E --> F{"Raw HMAC tag matches?"}
    F -- "No" --> X
    F -- "Yes" --> G{"Signed timestamp inside window?"}
    G -- "No" --> X
    G -- "Yes" --> H["Atomically claim namespace + nonce + expiry"]
    H --> I{"First claim?"}
    I -- "No" --> X
    I -- "Yes" --> J["Verified principal"]
    J --> K{"Action/resource authorization?"}
    K -- "No" --> Z["Deny; nonce remains consumed"]
    K -- "Yes" --> L["Idempotency + business execution"]
```

Rejecting requests with invalid HMACs **must never record replay state**. Claiming before MAC lets a secretless attacker guess or copy nonces from logs and pre-claim them, blocking real requests.

Rejecting timestamps that are too old or too far in the future should **also not claim nonces** in V1. Inside allowed future skew, a too-early request could later become valid as clocks advance; on its first valid receipt, the nonce is claimed.

When authorization fails **after** authn and nonce claim succeed, the nonce stays marked used. Never roll back a nonce solely because of `403`—avoid turning an authenticated request into an endlessly replayable object.

### 5.4. Failure after claiming: never confuse nonces with idempotency

A payment request claims its nonce successfully, then the service crashes before committing. The client resending the exact request (same nonce) is rejected by the replay store. That **does not** tell you whether the payment succeeded or failed.

Retry design:

1. Client keeps **`X-Idempotency-Key: payment-701`** stable for the same intent.
2. Client mints a **new nonce, new timestamp, new HMAC** on retry.
3. Server authenticates the new request and claims the new nonce.
4. Business layer checks the idempotency key bound to principal and request intent/payload. If already completed, it returns the stored result cleanly without **charging twice**.

Nonces ensure **single use of an authentication value**; idempotency ensures **single execution of business effects**. Both layers have distinct duties and need independent tests.

## 6. Nonce TTL: The Most Frequently Missed Test

### 6.1. Asymmetric timestamp window

This lesson's contract accepts:

```text
pastTolerance   = 300 seconds
futureTolerance = 30 seconds
safetyMargin    = 60 seconds

serverNow - 300 <= signedTimestamp <= serverNow + 30
```

Timestamps are canonical decimal **UTC Unix epoch seconds**. These values are illustrative; production must size past/future skew from its threat model and NTP sync posture.

For a request signed at `ts`, the earliest and latest server times at which it can be accepted are:

```text
earliestAcceptedNow = ts - futureTolerance
latestAcceptedNow   = ts + pastTolerance
```

A nonce claimed **at the start** of this span must persist **past the end**. Thus TTL is not merely "300 seconds from claim".

### 6.2. Proper expiration formula

Assume policy adds a 60-second safety margin:

\[
\text{expiresAt}=\text{signedTs}+\text{pastTolerance}+\text{safetyMargin}
\]

\[
\text{ttlAtClaim}=\max(1,\text{expiresAt}-\text{trustedNow})
\]

In production, set expiry explicitly **past the final acceptance point**, with margin for clock skew across replicas/nonce backend, scheduling jitter, and latency. For second-based clocks, if TTL applies in milliseconds, round/pad conservatively.

Fixture:

```text
signedTs        = 1790000015
trustedNow      = 1790000000  (+15 seconds future)
latestAccepted  = 1790000015 + 300 = 1790000315
expiresAt       = 1790000315 + 60  = 1790000375
ttlAtClaim      = 375 seconds

If claimed at earliest edge (now = 1789999985):
ttlAtClaim      = 390 seconds
```

**A fixed 300-second TTL from earliest-edge claim is wrong**: the replay record vanishes at `1790000285` while the signed timestamp remains acceptable until `1790000315`.

### 6.3. TTL and replay state post-expiration

Once server time genuinely passes `ts+pastTolerance`, the request is **too old**. The nonce record may be cleaned up past expiration plus margin; even if an attacker replays the old request then, the timestamp check rejects it.

Never "extend indefinitely" on duplicate attempts: attackers could spam requests to bloat the store. Keep **`expiresAt` tied to the signed timestamp** in V1 rather than refreshing expiration on every replay.

If the shared nonce store drops records early due to restart, eviction, or data-loss failover, **timestamps that are still valid** can be accepted again. That violates anti-replay guarantees; require proper persistence/consistency and test failovers—not merely `SET NX` on one healthy Redis node.

### 6.4. Avoiding replay key collisions and telemetry leakage

Logical key example:

```text
namespace=(env="prod", client="merchant-42")
nonceBytes=(16 bytes)
key=(env, client, nonceBytes)
```

When encoding the tuple into a Redis key string, use **unambiguous encoding** (length-prefixing or canonical serialization) so components can never collide. You may hash/fingerprint the tuple for the key if namespace, cardinality, and collision risk fit; **never write secrets** into Redis keys or logs.

Random nonces aren't strictly secret, yet logging full nonces, signed requests, and signatures aids replay if other layers fail. Log only error codes, trace IDs, bounded key IDs, and protected fingerprints per policy.

## 7. Testing Strategy: Five Separate Layers

Instead of one giant integration test where failures are hard to isolate, split into:

| Layer | Must Prove | Example |
| --- | --- | --- |
| **Generator/codec** | 16 raw bytes, canonical 22-char Base64url, `SecureRandom` | `decode(encode(raw)) == raw` |
| **HMAC binding** | Nonce sits inside signed canonical request | Alter nonce, keep tag → fail |
| **Replay store** | Atomic insert-if-absent + expiry + namespace | Two threads same key → one winner |
| **Verifier pipeline** | Claims only after MAC and freshness; fail-closed | Bad MAC never claims nonce |
| **Distributed integration** | Multiple replicas, gateway, rotation, storage failover | Cross-zone replay still yields one claim |

Every test should assert **both outcome and side effects**: not just "401", but also "nonce store was never called" or "business handler ran at most once".

**Test data should cover:**

- Two clients: `merchant-42` and `merchant-73`.
- Two ACTIVE key IDs for `merchant-42` during rotation, plus one `REVOKED` key.
- One golden fixture nonce and real CSPRNG nonces generated inside tests.
- One `Clock.fixed` and boundary clocks `ts−30`, `ts+300`, and 1 second outside bounds.
- A shared replay store able to test atomicity, TTL, and infrastructure faults; an in-memory mock strictly for unit tests.
- A separate idempotency store / side-effect counter verifying transactions never execute twice.

The next sections provide two Java 17 classes: an illustrative signer/verifier and a single-process atomic nonce store mock. They teach testing patterns yet **do not** replace production Redis/databases/HTTP adapters.

## 8. Java 17: A Verifier Built to Test Nonces in the Right Order

The code below includes a **header validator**, **nonce codec**, **canonicalizer**, **HMAC verifier**, and **replay claimer**. The class accepts `List<Header>` preserving each occurrence, rather than a `Map<String,String>` that could drop duplicates.

This is a Java 17 lab implementation for **one exact route and contract**. Production still needs a trusted HTTP adapter, secret manager, rate limiting, logging/redaction, and real business logic.

### 8.1. Class `NonceHmacVerifierV1`

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.util.ArrayList;
import java.util.Base64;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class NonceHmacVerifierV1 {
    private static final String VERSION = "HTTP-HMAC-NONCE-TEST-V1";
    private static final String ALGORITHM = "HmacSHA256";
    private static final long PAST_SECONDS = 300L;
    private static final long FUTURE_SECONDS = 30L;
    private static final long EXPIRY_MARGIN = 60L;

    private static final List<String> REQUIRED = List.of(
        "content-type", "x-client-id", "x-key-id",
        "x-timestamp", "x-nonce", "x-idempotency-key",
        "x-signature"
    );

    public record Header(String name, String value) {}

    public record Request(
        String method, String rawPath, String rawQuery,
        String trustedAuthority, List<Header> occurrences,
        byte[] exactBodyBytes
    ) {}

    public record SignedFields(
        String contentType, String clientId, String keyId,
        String timestamp, String nonce, String idempotencyKey,
        String signature
    ) {}

    public record Credential(
        String ownerClientId, String keyId, String algorithm,
        boolean active, long notBefore, long expiresAt,
        byte[] sharedSecret
    ) {}

    public record VerifiedPrincipal(String clientId) {}

    public interface CredentialStore {
        Optional<Credential> find(
            String environment, String clientId, String keyId);
    }

    public interface NonceStore {
        // Must be implemented via atomic insert-if-absent in a shared store.
        // Return false if nonce exists; infrastructure errors must fail-closed.
        boolean claim(
            String environment, String verifiedClientId,
            byte[] rawNonce, long expiresAtEpochSeconds);
    }

    private NonceHmacVerifierV1() {}

    private static String lowercaseHttpToken(String name) {
        if (name == null || name.isEmpty() || name.length() > 128) {
            throw new IllegalArgumentException("Bad header name length");
        }
        String punctuation = "!#$%&'*+-.^_`|~";
        StringBuilder out = new StringBuilder();
        for (int i = 0; i < name.length(); i++) {
            char c = name.charAt(i);
            boolean upper = c >= 'A' && c <= 'Z';
            boolean lower = c >= 'a' && c <= 'z';
            boolean digit = c >= '0' && c <= '9';
            if (!upper && !lower && !digit
                    && punctuation.indexOf(c) < 0) {
                throw new IllegalArgumentException("Bad HTTP field token");
            }
            out.append(upper ? (char) (c + 32) : c);
        }
        return out.toString();
    }

    public static SignedFields readSignedFields(
            List<Header> occurrences) {
        if (occurrences == null || occurrences.size() > 100) {
            throw new IllegalArgumentException("Too many headers");
        }
        Map<String, String> values = new HashMap<>();
        for (Header h : occurrences) {
            if (h == null) throw new IllegalArgumentException("Null header");
            String name = lowercaseHttpToken(h.name());
            if (!REQUIRED.contains(name)) continue;

            // Semantic value has already had HTTP framing OWS stripped.
            // Allow visible ASCII only, no SP/HTAB/CR/LF.
            String value = h.value();
            if (value == null || value.isEmpty()
                    || value.length() > 1024) {
                throw new IllegalArgumentException("Bad header value");
            }
            for (int i = 0; i < value.length(); i++) {
                char c = value.charAt(i);
                if (c < 0x21 || c > 0x7e) {
                    throw new IllegalArgumentException(
                        "Control/space in signed header");
                }
            }
            if (values.putIfAbsent(name, value) != null) {
                throw new IllegalArgumentException(
                    "Duplicate signed header: " + name);
            }
        }

        for (String required : REQUIRED) {
            if (!values.containsKey(required)) {
                throw new IllegalArgumentException(
                    "Missing header: " + required);
            }
        }
        if (!"application/json".equals(values.get("content-type"))) {
            throw new IllegalArgumentException("Bad Content-Type");
        }
        for (String name : List.of(
                "x-client-id", "x-key-id", "x-idempotency-key")) {
            if (!values.get(name).matches("[A-Za-z0-9._-]{1,64}")) {
                throw new IllegalArgumentException("Invalid identifier");
            }
        }
        String time = values.get("x-timestamp");
        if (!time.matches("[1-9][0-9]{0,18}")) {
            throw new IllegalArgumentException("Bad timestamp");
        }
        try {
            Long.parseLong(time);
        } catch (NumberFormatException invalid) {
            throw new IllegalArgumentException("Timestamp overflow", invalid);
        }

        // Strict nonce format for 16 random Base64url bytes only.
        strictDecodeNonce(values.get("x-nonce"));

        // Strict signature encoding, full 32-byte HMAC-SHA256.
        strictDecodeTag(values.get("x-signature"));

        return new SignedFields(
            values.get("content-type"),
            values.get("x-client-id"),
            values.get("x-key-id"),
            time,
            values.get("x-nonce"),
            values.get("x-idempotency-key"),
            values.get("x-signature")
        );
    }

    public static byte[] strictDecodeNonce(String nonce) {
        if (nonce == null || !nonce.matches("[A-Za-z0-9_-]{22}")) {
            throw new IllegalArgumentException("Bad 128-bit nonce");
        }
        final byte[] bytes;
        try {
            bytes = Base64.getUrlDecoder().decode(nonce);
        } catch (IllegalArgumentException bad) {
            throw new IllegalArgumentException("Malformed nonce", bad);
        }
        String reencoded = Base64.getUrlEncoder().withoutPadding()
            .encodeToString(bytes);
        if (bytes.length != 16 || !reencoded.equals(nonce)) {
            throw new IllegalArgumentException("Noncanonical nonce");
        }
        return bytes;
    }

    public static byte[] strictDecodeTag(String tag) {
        if (tag == null || !tag.matches("[A-Za-z0-9_-]{43}")) {
            throw new IllegalArgumentException("Bad HMAC tag encoding");
        }
        final byte[] bytes;
        try {
            bytes = Base64.getUrlDecoder().decode(tag);
        } catch (IllegalArgumentException bad) {
            throw new IllegalArgumentException("Malformed HMAC tag", bad);
        }
        String reencoded = Base64.getUrlEncoder().withoutPadding()
            .encodeToString(bytes);
        if (bytes.length != 32 || !reencoded.equals(tag)) {
            throw new IllegalArgumentException("Noncanonical MAC tag");
        }
        return bytes;
    }

    public static byte[] canonicalBytes(
            Request request, SignedFields f)
            throws GeneralSecurityException {
        if (request == null || f == null
                || request.exactBodyBytes() == null
                || request.exactBodyBytes().length > 1_048_576
                || !"POST".equals(request.method())
                || !"/v1/payments".equals(request.rawPath())
                || !"currency=VND".equals(request.rawQuery())
                || !"api.example.test".equals(
                    request.trustedAuthority())) {
            throw new IllegalArgumentException(
                "Unsupported method/URI/body/authority");
        }

        byte[] digest = MessageDigest.getInstance("SHA-256")
            .digest(request.exactBodyBytes());
        String bodyHash = HexFormat.of().formatHex(digest);

        String canonical = String.join("\n",
            VERSION,
            request.method(),
            request.rawPath(),
            request.rawQuery(),
            "authority:" + request.trustedAuthority(),
            "content-type:" + f.contentType(),
            "x-client-id:" + f.clientId(),
            "x-key-id:" + f.keyId(),
            "x-timestamp:" + f.timestamp(),
            "x-nonce:" + f.nonce(),
            "x-idempotency-key:" + f.idempotencyKey(),
            bodyHash
        );
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] computeMac(
            byte[] secret, byte[] canonical)
            throws GeneralSecurityException {
        if (secret == null || secret.length < 32) {
            throw new IllegalStateException(
                "Stored HMAC secret missing or weak");
        }
        Mac mac = Mac.getInstance(ALGORITHM);
        mac.init(new SecretKeySpec(secret, ALGORITHM));
        return mac.doFinal(canonical);
    }

    public static String signForTest(
            Request request, byte[] secret)
            throws GeneralSecurityException {
        SignedFields f = readSignedFields(request.occurrences());
        byte[] input = canonicalBytes(request, f);
        return Base64.getUrlEncoder().withoutPadding()
            .encodeToString(computeMac(secret, input));
    }

    public static Optional<VerifiedPrincipal> verify(
            Request request,
            String environment,
            CredentialStore credentialStore,
            NonceStore nonceStore,
            Clock trustedClock
    ) throws GeneralSecurityException {
        // HTTP ingress must reject duplicates/CRLF/oversize before here.
        SignedFields f = readSignedFields(request.occurrences());
        byte[] receivedTag = strictDecodeTag(f.signature());
        byte[] input = canonicalBytes(request, f);

        // Caller-supplied selectors are NOT YET authenticated.
        Optional<Credential> record = credentialStore.find(
            environment, f.clientId(), f.keyId());
        if (record.isEmpty()) return Optional.empty();

        Credential c = record.get();
        long now = trustedClock.instant().getEpochSecond();
        if (!c.active()
                || !f.clientId().equals(c.ownerClientId())
                || !f.keyId().equals(c.keyId())
                || !ALGORITHM.equals(c.algorithm())
                || now < c.notBefore()
                || now >= c.expiresAt()) {
            return Optional.empty();
        }

        byte[] expectedTag = computeMac(c.sharedSecret(), input);
        if (!MessageDigest.isEqual(expectedTag, receivedTag)) {
            return Optional.empty();
        }

        long signedTs = Long.parseLong(f.timestamp());
        final long oldest, newest, nonceExpiry;
        try {
            oldest = Math.subtractExact(now, PAST_SECONDS);
            newest = Math.addExact(now, FUTURE_SECONDS);
            nonceExpiry = Math.addExact(
                signedTs, PAST_SECONDS + EXPIRY_MARGIN);
        } catch (ArithmeticException overflow) {
            throw new IllegalStateException(
                "Cannot safely evaluate time window", overflow);
        }
        if (signedTs < oldest || signedTs > newest) {
            return Optional.empty();
        }

        // Raw nonce claimed is the EXACT nonce present in MAC input.
        // Omit keyId from namespace because rotation keeps 1 client scope.
        byte[] rawNonce = strictDecodeNonce(f.nonce());

        // Storage exceptions: never catch to skip replay protection.
        if (!nonceStore.claim(
                environment, c.ownerClientId(),
                rawNonce, nonceExpiry)) {
            return Optional.empty();
        }

        // Resource/action not yet authorized. Principal from trusted credential.
        return Optional.of(new VerifiedPrincipal(c.ownerClientId()));
    }
}
```

### 8.2. What needs verification at the HTTP boundary

The class validates only the **occurrences passed by the caller via the adapter**. If a gateway/framework passes a `Map<String,String>` that already merged two `X-Nonce` headers, this class cannot recover them; duplicates must be rejected **before coalescing**.

A production adapter must validate `Host`/authority, `Content-Length`/`Transfer-Encoding` conflicts, body size, signed-header values, canonical URI/query, and middleware ordering. Specifically:

- HTTP parsers may strip syntactic OWS after `:`; the verifier must never call `String.trim()` to swallow CR/LF or spaces inside semantic signed values.
- HTTP/2/3 changes framing/header casing, yet valid equivalent requests must produce identical **canonical components** per contract.
- Never trust caller-supplied `X-Verified-Client` or `X-Original-Nonce` as principal or replay state.
- `Signature` must appear exactly once, encoded as 43 unpadded Base64url chars, canonically re-encoded.
- Real `CredentialStore` implementations must scope by **deployment environment**, owner, and key state; this demo record omits full KMS/cache invalidation.
- Exceptions from JCA/KMS/nonce store are **verification failures**; fail-closed, never let requests through.

### 8.3. Ensuring proper side-effect ordering

Every check in `verify` prior to `nonceStore.claim` either reads data only or computes HMAC. This makes **spy-based** testing clean:

```text
Malformed nonce            -> reject, claimCount = 0
Missing/unknown key        -> reject, claimCount = 0
Bad HMAC                   -> reject, claimCount = 0
Future timestamp too far   -> reject, claimCount = 0
Valid HMAC + valid window  -> claimCount = 1
Second call same nonce     -> claimCount = 2, second claim returns false
```

However, a request that already claimed its nonce can still be rejected by authorization (`403`). In that case, the nonce **remains consumed** and is not rolled back.

## 9. Java 17: Simulating an Atomic Nonce Store in One Process

Using `ConcurrentHashMap.compute` illustrates **one atomic operation per key**. This is a **test double**, not a multi-replica production solution. It lacks background TTL cleanup, persistence/failover, and cannot replace Redis/DBs with consistency guarantees.

```java
import java.time.Clock;
import java.util.Base64;
import java.util.concurrent.ConcurrentHashMap;

public final class InMemoryNonceStoreV1
        implements NonceHmacVerifierV1.NonceStore {

    private record ReplayKey(
        String environment, String clientId, String canonicalNonce) {}

    private record Entry(long expiresAtEpochSeconds) {}

    private final ConcurrentHashMap<ReplayKey, Entry> data =
        new ConcurrentHashMap<>();

    private final Clock clock;

    public InMemoryNonceStoreV1(Clock clock) {
        this.clock = clock;
    }

    @Override
    public boolean claim(
            String environment, String verifiedClientId,
            byte[] rawNonce, long expiresAtEpochSeconds) {
        long now = clock.instant().getEpochSecond();
        if (environment == null || environment.isEmpty()
                || verifiedClientId == null || verifiedClientId.isEmpty()
                || rawNonce == null || rawNonce.length != 16
                || expiresAtEpochSeconds <= now) {
            throw new IllegalStateException(
                "Invalid nonce store inputs or expiry");
        }

        String nonce = Base64.getUrlEncoder().withoutPadding()
            .encodeToString(rawNonce);
        ReplayKey key = new ReplayKey(
            environment, verifiedClientId, nonce
        );

        // candidate is an object created solely by this invocation.
        Entry candidate = new Entry(expiresAtEpochSeconds);
        Entry stored = data.compute(key, (k, current) -> {
            if (current == null
                    || current.expiresAtEpochSeconds() <= now) {
                return candidate;
            }
            return current;
        });

        // Only the one caller whose candidate won stored its exact instance.
        return stored == candidate;
    }
}
```

### 9.1. Why does this simulation catch races?

For a given `ReplayKey`, `ConcurrentHashMap.compute` runs remapping atomically per key within that map/process. Multiple threads racing to claim one nonce:

- One thread sees no active record, writes `candidate`, and returns `true`.
- All other threads see the unexpired record, preserve it, and return `false`.
- Once expired, a new request with a fresh valid timestamp could claim that nonce **after the old window closed**; CSPRNG still minimizes reuse in practice.

Nevertheless, **separate instances hold separate maps that share no state**. Even if a single-JVM concurrency test passes, production can still suffer replays if gateway A and gateway B write nonces to two regional Redis/DB stores lacking required consistency.

### 9.2. Translating principles to Redis or a database

A Redis variant, in pseudocode:

```text
key = stableSerialize(
    environment, verifiedClientId, rawNonceBytes)
expiresAt = signedTimestamp + pastTolerance + margin
ttlMilliseconds = max(1, (expiresAt - trustedNow) * 1000)

SET replay:<namespaced-key> 1 NX PX <ttlMilliseconds>

Reply OK  -> claim success
Reply nil -> nonce previously claimed
Timeout, connection error, unknown write outcome
          -> FAIL-CLOSED, do not execute business logic
```

**Note:** Redis keys and TTLs are **server-constructed values**—never feed arbitrary client strings straight into ambiguous paths/namespaces. Serialize with length-prefixing / canonical binary tuples or hashed tuples under clear rules to prevent cross-tenant/key collisions. Compute TTL with overflow-checked arithmetic plus backend clock margin.

With `SET NX PX`, **record and TTL** must be set in one atomic operation. Splitting `SETNX` and `EXPIRE` into two steps can leave TTL-less records if a process crashes. With relational DBs, use unique constraints/transactions and expiry cleanup; test transaction rollbacks, failovers, and deadlocks/retries.

### 9.3. Never fail-open when unsure whether a claim committed

A request sends `SET NX`, and the Redis connection times out. The operation may actually have succeeded while the reply vanished. The server **cannot know** whether the claim succeeded.

Never assume "probably didn't save, let business logic proceed". For sensitive APIs, **do not execute** on unknown claim outcomes. Clients retry with a **new** nonce and the same idempotency key; the backend preserves business consistency.

Some products need stronger anti-replay architectures if network partitions or multi-region scale prevent globally atomic claims. State those guarantee boundaries explicitly, pick a single replay owner/shard per principal or conditional-write store with matching consistency, and never claim "Redis in two arbitrary regions always gives linearizable claims".

## 10. Java 17: Golden, Replay, and Concurrency Tests

For deterministic tests, use `Clock.fixed`. Never call `Thread.sleep` hoping tests land right on a time boundary.

The test below can be placed in a Java test class in the same package as the classes in Sections 8–9; it pins the exact vector, verifies **first pass, replay fail**, and runs concurrent verifier calls against **one shared in-memory store**.

```java
import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.HexFormat;
import java.util.List;
import java.util.Optional;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicInteger;

public final class NonceReplayChecksV1 {
    private static final String GOLDEN =
        "GeXhMKBjzw4gcdbeoqyNAFp1MsmtgfSWOAFG132gSto";

    private static final Clock NOW = Clock.fixed(
        Instant.ofEpochSecond(1790000000L), ZoneOffset.UTC
    );

    private static byte[] testSecret() {
        return HexFormat.of().parseHex(
            "000102030405060708090a0b0c0d0e0f"
          + "101112131415161718191a1b1c1d1e1f"
        );
    }

    private static NonceHmacVerifierV1.Request fixture() {
        return new NonceHmacVerifierV1.Request(
            "POST", "/v1/payments", "currency=VND",
            "api.example.test",
            List.of(
                new NonceHmacVerifierV1.Header(
                    "Content-Type", "application/json"),
                new NonceHmacVerifierV1.Header(
                    "X-Client-Id", "merchant-42"),
                new NonceHmacVerifierV1.Header(
                    "X-Key-Id", "key-2026-b"),
                new NonceHmacVerifierV1.Header(
                    "X-Timestamp", "1790000015"),
                new NonceHmacVerifierV1.Header(
                    "X-Nonce", "AAECAwQFBgcICQoLDA0ODw"),
                new NonceHmacVerifierV1.Header(
                    "X-Idempotency-Key", "payment-701"),
                new NonceHmacVerifierV1.Header(
                    "X-Signature", GOLDEN)
            ),
            "{\"paymentId\":\"p-701\",\"amount\":120000}"
                .getBytes(StandardCharsets.UTF_8)
        );
    }

    private static NonceHmacVerifierV1.CredentialStore credentials() {
        return (env, client, keyId) ->
            "test".equals(env)
            && "merchant-42".equals(client)
            && "key-2026-b".equals(keyId)
            ? Optional.of(new NonceHmacVerifierV1.Credential(
                "merchant-42", "key-2026-b", "HmacSHA256",
                true, 1789990000L, 1790100000L, testSecret()))
            : Optional.empty();
    }

    private static NonceHmacVerifierV1.Request replaceHeader(
            NonceHmacVerifierV1.Request request,
            String name, String value) {
        List<NonceHmacVerifierV1.Header> changed =
            new ArrayList<>();
        for (NonceHmacVerifierV1.Header h : request.occurrences()) {
            changed.add(new NonceHmacVerifierV1.Header(
                h.name(),
                h.name().equalsIgnoreCase(name) ? value : h.value()
            ));
        }
        return new NonceHmacVerifierV1.Request(
            request.method(), request.rawPath(), request.rawQuery(),
            request.trustedAuthority(), changed, request.exactBodyBytes()
        );
    }

    public static void main(String[] args) throws Exception {
        var request = fixture();

        // Golden MAC: assert independent expected tag, not just roundtrip.
        var fields = NonceHmacVerifierV1.readSignedFields(
            request.occurrences());
        byte[] canonical = NonceHmacVerifierV1.canonicalBytes(
            request, fields);
        if (canonical.length != 304
                || !GOLDEN.equals(NonceHmacVerifierV1.signForTest(
                    request, testSecret()))) {
            throw new AssertionError("Golden HMAC/input mismatch");
        }

        // First attempt accepted; second attempt same nonce rejected as replay.
        var replay = new InMemoryNonceStoreV1(NOW);
        var first = NonceHmacVerifierV1.verify(
            request, "test", credentials(), replay, NOW);
        var second = NonceHmacVerifierV1.verify(
            request, "test", credentials(), replay, NOW);
        if (first.isEmpty() || second.isPresent()) {
            throw new AssertionError("Expected one-time nonce behavior");
        }

        // Bad HMAC must not claim nonce (spy counts side effects).
        AtomicInteger claimCalls = new AtomicInteger();
        var spy = (NonceHmacVerifierV1.NonceStore)
            (env, id, nonce, expiry) -> {
                claimCalls.incrementAndGet();
                return true;
            };
        var badSignature = replaceHeader(
            request, "X-Signature",
            "A" + GOLDEN.substring(1)   // 43 chars, valid format.
        );
        if (NonceHmacVerifierV1.verify(
                badSignature, "test", credentials(), spy, NOW)
                .isPresent() || claimCalls.get() != 0) {
            throw new AssertionError("Bad MAC must not claim nonce");
        }

        // Alter nonce, keep old signature -> HMAC fails.
        var alteredNonce = replaceHeader(
            request, "X-Nonce", "AAECAwQFBgcICQoLDA0ODg");
        if (NonceHmacVerifierV1.verify(
                alteredNonce, "test", credentials(), spy, NOW)
                .isPresent() || claimCalls.get() != 0) {
            throw new AssertionError("Nonce must be signed");
        }

        // Canonical re-encode: change final 'w' to 'x' -> reject.
        try {
            NonceHmacVerifierV1.strictDecodeNonce(
                "AAECAwQFBgcICQoLDA0ODx");
            throw new AssertionError("Noncanonical alias accepted");
        } catch (IllegalArgumentException expected) {
            // Correct: never accept two representations.
        }

        // Concurrency: all claim through ONE shared test store.
        // Does not replace real multi-replica integration tests.
        var shared = new InMemoryNonceStoreV1(NOW);
        ExecutorService workers = Executors.newFixedThreadPool(8);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<Boolean>> futures = new ArrayList<>();
        try {
            for (int i = 0; i < 32; i++) {
                futures.add(workers.submit(() -> {
                    start.await();
                    return NonceHmacVerifierV1.verify(
                        request, "test", credentials(), shared, NOW)
                        .isPresent();
                }));
            }
            start.countDown();

            int accepted = 0;
            for (Future<Boolean> f : futures) {
                if (f.get()) accepted++;
            }
            if (accepted != 1) {
                throw new AssertionError(
                    "Expected exactly one winner, got " + accepted);
            }
        } finally {
            workers.shutdownNow();
        }

        System.out.println("Golden, tamper, replay, race checks OK");
    }
}
```

### 10.1. Does this concurrency test prove multi-region safety?

**Not yet.** The concurrency test uses one `ConcurrentHashMap` inside a single process. It proves only that the **local atomic claim algorithm** avoids check-then-insert races. To prove replay safety across gateways/regions, test across **real replicas sharing a store or equivalent coordination mechanism**, including network partitions and failovers.

Also measure **business side effects**. Even if the verifier returns `true` only once, if retry middleware calls the handler twice, the system still double-processes. Combine assertions:

```text
same scope + same nonce, 32 concurrent requests:
  nonce claim success count = 1
  authenticated request count <= 1
  business effect count <= 1

same business intent, new valid nonce after timeout:
  authentication may pass
  idempotency ensures business effect count still = 1
```

### 10.2. Testing nonce TTL with an injected clock

A separate test can configure:

```text
ts = 1790000015
pastTolerance = 300 seconds
futureTolerance = 30 seconds
margin = 60 seconds

earliest accepted now = 1789999985
expiresAt = 1790000375

Claim at earliest now:
  record must stay valid past ts+300 = 1790000315

At now=1790000315:
  timestamp still valid (inclusive boundary)
  replay must be blocked

At now=1790000316:
  timestamp too old, reject even if store expired record
```

With `Clock.fixed`, the test store can instantiate views at specific instants to assert behavior. Never use `Thread.sleep(390_000)`—both slow and flaky. For production Redis, pair a mock clock at the verifier with a test container whose TTL can be inspected, or configure shortened durations in a **dedicated contract test preserving identical invariants**; never randomly mutate production policy in a test case.

## 11. Integration Tests Across Gateways, Redis, DB, and Rotation

### 11.1. Purpose of the integration layer

Unit tests usually receive a list of headers and a fake store. They **do not** prove the gateway preserves duplicates rather than merging them, that a Redis cluster keeps claims across failovers, that verifiers share synchronized clocks/policies, or that request copies cannot bypass directly to the backend.

```mermaid
sequenceDiagram
    participant C as Test Client
    participant G as Gateway / ingress
    participant A as Verifier A
    participant B as Verifier B
    participant S as Shared nonce store
    participant P as Business / idempotency
    C->>G: Signed request nonce N
    G->>A: Request 1
    G->>B: Request 2 (same N)
    A->>A: Parse + key state + HMAC + timestamp
    B->>B: Parse + key state + HMAC + timestamp
    par Atomic claim
        A->>S: Claim (env, principal, N)
    and
        B->>S: Claim (env, principal, N)
    end
    S-->>A: SUCCESS or DUPLICATE
    S-->>B: DUPLICATE or SUCCESS
    Note over A,B: Exactly one verifier may proceed
    A-->>P: Only winner enters business logic
    B-->>G: Loser gets replay rejection
```

### 11.2. Paths that must be tested

- **HTTP/1.1 and HTTP/2/3**: header names may lowercase, yet semantic nonce values stay untouched; never lowercase nonces because Base64url is case-sensitive.
- **Duplicate `X-Nonce`**: the gateway must reject two occurrences differing in case or matching in value. Having a framework return the first value is not proof it checked duplicates.
- **Signature forwarding**: if ingress verifies, the backend must receive the principal over a trusted internal channel; never trust client-supplied `X-Verified-Client`, and never claim replay twice.
- **Redis/DB failover**: if write outcomes are uncertain or claimed records vanish on replica promotion, the system must never fail-open. Test real RPO/consistency behavior of your storage.
- **Multi-region**: if two regions keep unsynchronized local replay caches, two winners can emerge. Enforce one owner/shard per principal or a conditional-write store with suitable consistency; never rely on eventual replication.
- **Key rotation**: a client holds ACTIVE keys A and B during migration, replay key omits key ID; reusing a nonce across A and B is still rejected.
- **Revocation**: old `REVOKED` keys must not authenticate even when the mathematical HMAC tag matches; never rely on nonce state to substitute for revocation.
- **Rate limiting and exhaustion**: an attacker flooding bad-HMAC requests gets rejected **before claiming**, never filling the nonce store.
- **Clock skew**: gateways A and B skewed in time judge timestamp pass/fail differently; monitor and fail-closed on unhealthy clocks.
- **Idempotency**: retrying with a fresh nonce and the same idempotency key never charges twice.

### 11.3. Testing store semantics matters more than technology labels

A good suite validates the general `NonceStore` contract:

```text
claim(K, expiry) -> SUCCESS if K absent / expired
claim(K, expiry) -> DUPLICATE if K currently exists
concurrent claim(K) -> at most one SUCCESS
claim(K) on storage timeout/unknown -> error, do not run business logic
expiry deletes record only after corresponding timestamp left window
namespace for same client across key rotation -> same K
namespace for distinct tenants -> distinct K
```

For DBs, test unique constraints, transaction isolation, and cleanup/TTL jobs. For Redis, test a single atomic command with TTL plus behavior during failovers, evictions, partitions, and replica promotions. For distributed stores, specify **linearizability per replay key** or an alternative design proving at-most-one.

Never conclude "Redis/DB is safe because 100 test runs saw no race". Combine **storage semantics**, load/concurrency tests, and controlled fault injection in staging.

## 12. "Testing Nonces" Test Matrix

Each case should specify **setup**, **signed request**, **server time**, **credential state**, **authn result**, **claim count**, and **business side effects**. Never assert solely HTTP `401`.

### 12.1. Generator, codec, and signed binding

| Test | Scenario | Expectation |
| --- | --- | --- |
| G01 | Generate nonce via `SecureRandom` | 16 raw bytes; 22-char unpadded Base64url |
| G02 | Raw nonce `00..0f` (fixture) | `AAECAwQFBgcICQoLDA0ODw` |
| G03 | Generate 10,000 nonces in smoke test | No collisions in sample; **not proof of CSPRNG** |
| G04 | Decode valid nonce then re-encode | Identical round-trip raw bytes and text |
| G05 | 21- or 23-character nonce | Reject format |
| G06 | Nonce with `+`, `/`, `=` | Reject under Base64url V1 |
| G07 | Nonce with SP, TAB, CRLF, Unicode | Reject before HMAC |
| G08 | Canonical nonce `...Dw` altered to `...Dx` | Reject unused-bit alias |
| G09 | Raw decode is not 16 bytes | Reject |
| G10 | Nonce built from predictable timestamp/counter | Rejected by tests/static review per policy |
| G11 | Client reuses nonce via retry handler | SDK tests catch reuse |
| G12 | Client spawns multiple threads/processes generating nonces | No deterministic seeds or broken shared counters |
| G13 | Modify `X-Nonce`, keep old HMAC | Verification fails, `claimCount=0` |
| G14 | Re-sign a different request with an old nonce | Valid MAC, yet replay claim rejects |
| G15 | Golden canonical body/HMAC | 12 lines, 304 bytes, tag `GeXhMKBjzw4gcdbeoqyNAFp1MsmtgfSWOAFG132gSto` |
| G16 | `X-Nonce` appears twice (same/different case) | Ingress rejects before coalescing |

### 12.2. Verification order and replay store

| Test | Scenario | Expectation |
| --- | --- | --- |
| P01 | Valid HMAC, time, fresh nonce | **One** claim succeeds |
| P02 | Resend exact request after P01 | Claim duplicate, zero business execution |
| P03 | Missing/unknown client/key ID | `ClaimCount=0` |
| P04 | Bad HMAC with unused nonce | `ClaimCount=0`; nonce unpoisoned |
| P05 | Malformed/noncanonical signature | `ClaimCount=0` |
| P06 | Timestamp too old | `ClaimCount=0` |
| P07 | Timestamp too far in future | `ClaimCount=0` |
| P08 | Key `REVOKED` even with matching tag | `ClaimCount=0`, reject |
| P09 | Multiple requests same nonce in one JVM | At most one winner |
| P10 | Two gateways/replicas same nonce | At most one winner on shared store |
| P11 | 100 concurrent calls same replay key | One claim succeeds, all duplicates rejected |
| P12 | Two distinct nonces from same client | Each nonce can claim once |
| P13 | Same nonce from two distinct verified clients | Two separate namespaces per policy |
| P14 | Same nonce in staging and production | No cross-environment collisions |
| P15 | Same nonce when client rotates key A → key B | Reject reuse for same principal |
| P16 | Reuse nonce on request with different method/path/body | Reject even with valid new MAC |
| P17 | Non-atomic check-then-set store | Negative concurrency test must expose race |
| P18 | Key with ambiguous delimiter | Tuple serialization avoids collisions |
| P19 | Claim succeeds, then `403` authorization | Nonce stays consumed |
| P20 | Claim succeeds, business crashes before commit | Retry requires fresh nonce + idempotency key; never roll back nonce |

### 12.3. TTL, clocks, and storage failures

| Test | Setup | Expectation |
| --- | --- | --- |
| T01 | `ts=1790000015, now=1790000000` | +15s valid, expiry `1790000375` |
| T02 | Earliest claim at `ts−30` | Minimum TTL equivalent to 390s |
| T03 | Claim at `ts+300` (final edge) | 60s margin TTL; record does not vanish instantly |
| T04 | Now = `ts−31` | Future rejected, no claim |
| T05 | Now = `ts+301` | Too-old rejected, no claim |
| T06 | Fixed 300s TTL from future edge | Test catches 30s replay gap |
| T07 | TTL through `ts+300+margin` | Replays blocked across full allowed interval |
| T08 | Timestamp near `Long.MAX_VALUE` or overflowing expiry sum | Reject/fail-closed without wraparound |
| T09 | Redis `SET NX` succeeds yet `EXPIRE` fails (two commands) | Test exposes non-atomic flaw; fix to single command |
| T10 | Replay store temporarily disconnected | Fail-closed, zero business execution |
| T11 | Redis times out after possibly writing | Outcome unknown → zero business execution |
| T12 | Restart/failover drops claimed records | Test detects in-window replay possibility |
| T13 | Eviction prior to expiry | Test/monitoring detects replay-guarantee violation |
| T14 | NTP server clock drift across replicas | Test clock-health and consistent policy |
| T15 | Delayed TTL cleanup past expiry | Prevent unbounded store growth without failing open |
| T16 | Client timestamp in milliseconds instead of seconds | Reject by schema/window; never divide by 1000 automatically |

### 12.4. HTTP/gateway and business logic

| Test | Scenario | Expectation |
| --- | --- | --- |
| I01 | Header name `X-Nonce` changes case over HTTP/2 | Same semantic nonce value |
| I02 | Header nonce value lowercased | MAC mismatch; never normalize value |
| I03 | Gateway merges duplicate `X-Nonce` | Rejected at ingress before merging |
| I04 | Proxy alters method, path, query, or authority | MAC mismatch / boundary verification |
| I05 | Proxy re-serializes JSON body | MAC mismatch if exact body bytes change |
| I06 | Caller injects `X-Original-Nonce` | Never used instead of signed nonce |
| I07 | Caller injects `X-Verified-Client` | No principal spoofing, no backend bypass |
| I08 | Gateway claimed, backend re-claims same nonce | Test catches double-claim; designate single replay owner |
| I09 | Direct backend access bypassing gateway | Blocked or equivalently verified |
| I10 | Service returns 401 replay and 403 scope | Errors classified properly, zero secret leaks |
| I11 | Retry new nonce, same idempotency key | Business effect executes only once |
| I12 | Retry new nonce, same idempotency key, different payload | Idempotency policy rejects conflict |
| I13 | Key rotation, key revoked, stale cache | No replica accepts revoked key |
| I14 | Rate-limit malformed/bad-MAC requests | Never fills store, never bypasses authn |
| I15 | Access logs contain full signature/nonce/secret | Redaction/telemetry policy flags violation |
| I16 | HTTP parser rejects obs-fold/CRLF injection | Never auto-repaired to pass HMAC |

### 12.5. Property-based tests worth adding

Generate randomized inputs checking these invariants:

- For all 16-byte arrays, `decodeNonce(encodeNonce(bytes)) == bytes`; for all accepted nonce strings, re-encoding matches input.
- For any claimed, unexpired `nonce` in a namespace, `claim(sameKey)` always returns duplicate regardless of new request content/tag.
- Across distinct namespaces, sharing raw nonce bytes **never** causes cross-tenant false positives unless product policy intentionally widens scope.
- For any bad-HMAC request, the nonce store **receives zero claim calls**.
- For any out-of-window timestamp request, the nonce store **receives zero claim calls**.
- For any batch of concurrent calls on the same key, successful claims **never exceed 1**.
- For any valid in-window signed timestamp, expiry falls **after** the final instant the timestamp can be accepted.
- For any post-signing mutation of the nonce, the old signature is rejected (barring astronomically negligible mathematical HMAC collision).

Never test randomness by **demanding 100% collision-freedom for arbitrarily large `n`**; that is impossible over a finite space.

## 13. Observability and Error Handling in Real Systems

### 13.1. Error classification that aids debugging without leaking keys

Internal error categories can include:

```text
INVALID_NONCE_FORMAT
NONCANONICAL_NONCE_ENCODING
DUPLICATE_NONCE_HEADER
INVALID_HMAC
TIMESTAMP_OUT_OF_WINDOW
REPLAY_NONCE_ALREADY_CLAIMED
NONCE_STORE_UNAVAILABLE
NONCE_CLAIM_OUTCOME_UNKNOWN
CREDENTIAL_REVOKED
AUTHORIZATION_DENIED
IDEMPOTENCY_CONFLICT
```

Externally, authentication failures are typically grouped per policy (e.g., `401 Unauthorized`); malformed HTTP requests may return `400`, missing permissions `403`, and infrastructure failures an appropriate service status. **Never return full nonces, secrets, credential states, or stack traces** in responses.

### 13.2. Essential metrics

| Metric / Trace | Operational Meaning |
| --- | --- |
| `authn_hmac_failure_total` | Rate of HMAC failures; never claim nonces here |
| `authn_replay_detected_total` | Nonce reuse after valid MAC |
| `nonce_claim_success_total` | Successful claim count |
| `nonce_claim_conflict_total` | Duplicate atomic claim count |
| `nonce_store_error_total` | Fail-closed events on storage errors/timeouts |
| `nonce_claim_latency` | p50/p95/p99 by environment/region, without raw nonce labels |
| `timestamp_future_reject_total` | Client/server clock drift or abuse |
| `nonce_record_ttl_seconds` | Confirms retention spans both future and past edges |
| `key_revocation_lag` | Propagation time of revoked state to all verifiers |
| `idempotency_conflict_total` | Retries sharing key with altered intent |

Avoid putting **raw nonces, unbounded client IDs, or signatures** in metric labels, as that creates high cardinality and leaks request metadata. Log only permitted identifiers and policy-protected fingerprints.

### 13.3. A 401 replay does not prove whether business logic ran

When a client gets a replay rejection, the prior attempt might have:

- Succeeded while the response was lost.
- Failed when the server crashed right after claiming.
- Received `403` after claiming.
- Still been executing on another replica.

Therefore, never treat a "replay rejection" as payment status. Maintain an idempotency record / transaction journal and an authorized status-lookup API. Clients must never assume every replay response means business success or business failure.

## 14. Analyzed Practical Scenarios

### A. "We already checked HMAC—why do we need a nonce?"

The server gets a valid HMAC-SHA256. An attacker copies the payment request and replays it 20 seconds later; the timestamp is still valid and the tag matches.

**Analysis:** HMAC protects request bytes, **not against replay**. An atomic replay store must have claimed the nonce on the first pass and rejected the second. Tests must assert the business layer never charges twice.

### B. "Nonce changed, yet signature stayed the same"

The client signs nonce `N1`, then HTTP middleware generates `N2` and replaces `X-Nonce` before sending while keeping the old signature.

**Analysis:** Because the nonce resides in the canonical request, HMAC must mismatch. Test G13 catches signers/verifiers omitting nonces or middleware sending a different header than signed. Generate nonces **before canonicalization and signing**.

### C. "Both replicas reported the nonce was new"

Gateways A and B both check `exists(K)==false` in Redis, then both call `set(K)` and run business logic.

**Analysis:** This is a **non-atomic check-then-set** race. Use atomic conditional writes with TTL; test with 32–100 concurrent requests and verify **at most one business effect**, not just one success status code.

### D. "Key rotation let an old nonce come back"

During migration, client `merchant-42` holds keys A and B. Attempt 1 uses nonce N with A; attempt 2 reuses N with B and re-signs a valid HMAC.

**Analysis:** Including key ID in the replay key allows both through. V1 policy scopes by `(environment, verifiedClientId, rawNonce)`, so the second attempt must reject. Key rotation must never reset a principal's replay state.

### E. "Redis timed out, yet the request might be legitimate"

After valid HMAC/time window, the verifier sends an atomic claim to Redis and hits a connection timeout; Redis may have written the record.

**Analysis:** This is an **unknown outcome**—never fail-open. Do not execute business logic when claim status is uncertain; the client retries with a fresh nonce and the same idempotency key to keep business behavior consistent.

### F. "Claim before HMAC to save CPU?"

A team proposes marking nonces before computing HMAC to cut MAC work on replayed requests.

**Analysis:** Secretless attackers can send guessed/leaked nonces to fill the store, causing DoS. V1 requires claiming **after valid HMAC and in-window timestamp**. Add rate limits before crypto instead of letting unauthenticated requests mutate replay state.

### G. "A 300-second TTL is enough because the window is 300 seconds"

A request is signed 30 seconds ahead of the server (future skew) and claimed at the early edge. The store sets a 300-second TTL from claim time; the final 30 seconds of valid timestamp life lack a replay record.

**Analysis:** That creates a replay gap. Expiry must derive from **signed timestamp**, reaching `ts + pastTolerance + margin`. Under this policy, an earliest-edge claim must hold the record **roughly 390 seconds**, not 300 seconds.

### H. "Our HTTP framework returns one `X-Nonce`, so there can't be duplicates"

A caller sends `X-Nonce: N1` and `x-nonce: N2`. The framework returns one value from `getHeader()`; the verifier checks N1 while a downstream handler reads N2.

**Analysis:** Field names are case-insensitive; two occurrences are duplicates. Reject at ingress before coalescing. A `Map<String,String>` holding one value **is insufficient proof** the incoming request had only one header.

### I. "Same idempotency key, so just reuse the nonce on retry"

A client sends a payment, hits a network timeout, and auto-resends the exact request with the same nonce. The server returns a replay rejection, leaving the client unsure whether payment ran.

**Analysis:** The nonce store behaved properly—the **retry workflow was incomplete**. The client must retry with a new timestamp/nonce/HMAC while keeping the idempotency key/payload for that intent; the service returns transaction status per idempotency policy without charging again.

### J. "Valid nonce lets us transfer money from another account?"

`merchant-42` has a valid shared secret, fresh CSPRNG nonce, and valid timestamp/HMAC; the body specifies `merchant-73`'s account.

**Analysis:** Authentication and replay checks may pass, yet **authorization must deny** unless the principal holds the required scope/ownership. A nonce is not a permission and never replaces access control.

## 15. Deployment and Sign-Off Checklist for Nonce Testing

- [ ] Clients use a CSPRNG with adequate entropy per contract; never use predictable times/counters as V1 nonces.
- [ ] Nonce is 16 raw bytes → 22 unpadded Base64url chars; server validates alphabet/length/raw bytes/canonical re-encode.
- [ ] Exactly one `X-Nonce` appears; case-insensitive duplicates, header injection, and invalid OWS are caught at ingress before coalescing.
- [ ] Nonce is a **signed** component in the canonical request; changing nonce while keeping old tag never authenticates.
- [ ] Independent golden vectors verify **exact canonical UTF-8 bytes, body digest, and HMAC tag**, not only sign/verify roundtrips.
- [ ] Credential lookup scopes by environment + client + key ID; owner, algorithm, validity, and revocation are checked before issuing principal.
- [ ] **Claim nonces only after valid HMAC and timestamp**; bad MACs, unknown keys, and out-of-window times never write replay state.
- [ ] Replay keys scope by `(environment, verifiedClientId, rawNonce)` or published equivalent; never reset when key IDs change.
- [ ] Claims are **atomic insert-if-absent with expiry**; no check-then-insert or split `SETNX`/`EXPIRE` commands.
- [ ] Under asymmetric timestamp windows, nonce expiry **outlives `signedTs + pastTolerance`** plus margin; never use overly short fixed TTLs from claim time.
- [ ] Multi-threaded tests prove **at most one winner**, and integration tests verify **multi-replica/multi-region** against real backends.
- [ ] Tests cover restarts, failovers, partitions, timeouts/unknown outcomes, and evictions; whenever replay state is unverified, **fail-closed**.
- [ ] Failures in HMAC providers, KMS, credential stores, or nonce stores never bypass authentication.
- [ ] Authorization still enforces scope/action/resource after establishing verified principal; idempotency guards business effects on fresh-nonce retries.
- [ ] HTTP/1.1/2/3, gateways/proxies, raw method/URI, authority, and body transforms are tested so signatures cover the executed request.
- [ ] Never trust caller-supplied `X-Verified-Client` or `X-Original-Nonce`; backends cannot be reached bypassing the ingress verifier.
- [ ] Metrics track replay conflicts, store errors, latency, TTL, and key revocation lag; never log shared secrets, full signatures, or unnecessary raw nonces.
- [ ] Tests cover nonce reuse across **different valid-HMAC requests**, cross-tenant calls, cross-key rotation, and post-claim timeouts.
- [ ] Release sign-off requires PASS across **functionality**, **replay-state atomicity**, and **business side effects**.

**Conclusion:** *Testing nonces* must prove far more than generating collision-resistant strings. In HMAC request authentication, nonces must be **signed, parsed strictly, claimed atomically after valid MAC and timestamp, scoped by verified principal, and retained through window expiration**. For critical transactions, retries require fresh nonces alongside separate idempotency; key rotation, proxies/gateways, storage failovers, and authorization still require independent tests. Only when these invariants hold across both unit tests and distributed infrastructure do nonces reliably prevent request replay.
