# Verifying Canonical Strings in HMAC HTTP Request Authentication

> **Chapter:** Canonical request  
> **Lesson:** Verifying the canonical string (*canonical request verification*) before accepting an HMAC signature.  
> **Scope:** HTTP request authentication using a shared secret and a signing contract covering method, URI, headers, or body. This lesson uses Java 17/JCA while addressing timestamp/nonce replay defense, key rotation, proxy/gateway behavior, and the distinction between authentication and authorization.

## 1. Problem Statement: When Is an HMAC Valid?

Suppose a client calls an API:

```http
POST /v1/transfers?mode=commit HTTP/1.1
Host: payments.example.test
Content-Type: application/json
X-Client-Id: billing-service
X-Key-Id: key-2026-11
X-Timestamp: 1795800000
X-Nonce: 7OJVp4AOY2uBV_kH5v85Jw
X-Signature: <hmac-sha256-base64url>

{"transactionId":"t-101","amount":100000,"currency":"VND"}
```

The client constructs a byte sequence representing the agreed request components and computes:

```text
signature = BASE64URL_NO_PADDING(
    HMAC_SHA256(shared_secret, canonical_request_bytes)
)
```

The server must **reconstruct the canonical string from the real HTTP request it is permitted to trust**, select the right key, compute the expected HMAC, and compare it against the received signature. If the client signs `/v1/transfers?mode=commit` while the server reconstructs `/v1/transfers?mode=preview`, the differing byte sequences yield different HMACs.

**Verifying the canonical string** is more than comparing two text strings. It includes:

1. Validating the structure, format, and origin of every signed field.
2. Reconstructing the **exact order and exact bytes** per the signing contract.
3. Computing the MAC over server-reconstructed bytes and comparing it against the client-sent tag.
4. Checking timestamp/nonce for replay protection and enforcing authorization after MAC passes.

The server **must never trust a client-sent `canonicalRequest` string and verify the signature solely on that string** unless it binds that string strictly to the method, target, headers, and body **actually processed**. A validly signed string that fails to match the executed HTTP request creates vulnerabilities for path, query, or tenant substitution.

## 2. Canonical Request Is a Byte Contract

HTTP allows many equivalent or near-equivalent representations: header names are case-insensitive, URIs have percent-encoding, query parameters can be reordered, and JSON allows differing whitespace and field order. HMAC, however, consumes an **exact byte sequence** and knows nothing of HTTP or JSON semantics.

Therefore, client and server must follow a **versioned canonicalization contract**. No single default HTTP canonicalization is universally correct for all APIs.

### 2.1 Illustrative Contract `request-hmac-v1`

Suppose endpoint `POST /v1/transfers` enforces these rules:

| Signed field | Canonical representation | Constraint |
| --- | --- | --- |
| Version | `request-hmac-v1` | Fixed on both sides |
| Audience | `payments-api-prod` | Configured from trusted server state, never arbitrarily read from client headers |
| Method | `POST` | Accept only exact permitted method |
| Request target | Raw path and query, e.g., `/v1/transfers?mode=commit` | Identical representation at signing and verification boundaries; never parse and rebuild arbitrarily |
| Content type | `application/json` | Fixed format for example; variants require explicit rules |
| Client ID | `billing-service` | Bound to server-managed key |
| Key ID | `key-2026-11` | Bound to exact secret, validity, and algorithm |
| Timestamp | Unix epoch seconds as decimal digits | Must be signed, then checked against window |
| Nonce | Unpadded Base64URL of 16 random bytes | Must be signed, then claimed once |
| Body digest | Lowercase hex SHA-256 over raw body bytes | Never parse/re-serialize JSON prior to hashing |

The canonical string is joined in the row order above, with **one LF byte (`0x0A`)** between fields, UTF-8 encoded, and **no trailing LF**:

```text
request-hmac-v1
payments-api-prod
POST
/v1/transfers?mode=commit
application/json
billing-service
key-2026-11
1795800000
7OJVp4AOY2uBV_kH5v85Jw
<sha256-hex-of-raw-body-bytes>
```

The final line shown in the sample is a placeholder; real implementations replace it with the 64-character hex digest of raw body bytes. Under this contract, the signature is computed **over the full UTF-8 bytes of the canonical string**, not over the body alone and not over an implicitly normalized JSON object.

**Important:** This is a practice contract, not a universal HTTP signature standard. If `X-Tenant-Id`, `Host`, `Content-Encoding`, or other metadata affect permissions, routing, or body interpretation, they must additionally be signed or fixed by trusted infrastructure. Alternative canonical encodings like length-prefixing or formal escaping are possible; any approach must guarantee two distinct field tuples cannot collapse into one byte sequence.

### 2.2 Non-Ambiguity Requirement

When joining fields with LF, **CR/LF inside individual fields** must be rejected. Otherwise, a field containing a newline could masquerade as multiple fields and create ambiguity.

Bad example:

```text
contentType = "application/json\nbilling-service"
```

Calling `String.join("\n", ...)` without input validation produces a string whose line origins cannot be distinguished. Therefore:

- Formats for method, raw target, content type, client ID, key ID, timestamp, and nonce must be validated before joining.
- Duplicate authentication header names, headers containing CR/LF, comma-folded values, or unusual whitespace must be handled explicitly—ideally **rejected** if unsupported by the contract.
- Never allow a field to contain the delimiter without formal escaping or length-prefixing.
- The verifier consumes the exact same field set that the business handler uses; any processing-relevant data outside the signature must be controlled at a trust boundary.

## 3. Distinguishing Three Operations: Build, Check, Verify

| Operation | Input | Output | What does it prove? |
| --- | --- | --- | --- |
| **Build canonical** | Request at trust boundary and signing contract | Canonical byte sequence | Fields are represented per a deterministic rule |
| **Check canonical** | Structure, fields, bytes, digest, version, syntax | Contract-valid or rejected | Signing input derives from valid sources and formats |
| **Verify HMAC** | Canonical bytes, shared secret, received signature | MAC matches / mismatches | Tag matches the key and signed bytes |
| **Replay defense** | Signed timestamp, signed nonce, nonce store | Within window and nonce unused? | Request is not accepted repeatedly within protection window |
| **Authorization** | Client identity and target resource/action | Allow / deny business action | Client is permitted to execute the operation |

A syntactically valid **canonical string** can still carry a forged HMAC signature. Conversely, a valid **HMAC signature over an attacker-supplied string** does not prove it matches the request the backend is about to execute.

A common flawed design:

```text
client sends request + X-Canonical-Request + X-Signature
server verifies HMAC(secret, X-Canonical-Request)
server executes actual method/path/body without cross-checking
```

Anyone who captures one valid request can resend the old canonical string and signature while altering the HTTP parts outside what the server verified. To prevent this, the server must **reconstruct canonical bytes from the actually received HTTP fields**; if a protocol ever transmits a separate canonical string, it must strictly match every field against execution data before verifying.

## 4. Canonical Verification Pipeline on the Server

A typical pipeline:

```mermaid
flowchart TD
    A["HTTP request at trust boundary"] --> B["Enforce size limits and reject ambiguous headers/target"]
    B --> C{"Valid method, URI, content-type, field formats?"}
    C -->|No| R["Reject"]
    C -->|Yes| K["Lookup key by client ID + key ID + audience"]
    K --> V{"Key active and matches profile?"}
    V -->|No| R
    V -->|Yes| D["Hash raw body bytes and build canonical bytes"]
    D --> S["HMAC(secret, canonical bytes)"]
    S --> E{"Compare MAC against signature"}
    E -->|Mismatch| R
    E -->|Match| T{"Signed timestamp still valid?"}
    T -->|No| R
    T -->|Yes| N["Claim signed nonce in atomic replay store"]
    N --> U{"Nonce fresh and store responded safely?"}
    U -->|"Duplicate / timeout / unknown"| R
    U -->|Yes| P["Check authorization"]
    P --> X["Execute business logic + idempotency"]
```

### 4.1 Data Sources for Building Canonical Bytes

For every component, the server must know **where the data comes from**:

| Component | Recommended source | Pitfall to avoid |
| --- | --- | --- |
| Method | Method actually received at verification boundary | Using a method self-declared in an unverified header |
| Path/query | Raw request-target at the agreed boundary | Reading a rewritten route or decoded URI when the client signed a different target |
| Headers | Actually received headers after duplicate/casing rules | Trusting self-declared identity headers at an uncleaned gateway |
| Body | Body bytes after transfer framing per contract | Hashing a parser-normalized body or a different copy than business logic consumes |
| Audience | Trusted server/route configuration | Reading audience directly from unbound client data |
| Key | Secret looked up by server via client, key ID, and policy | Treating client ID as authenticated identity before MAC succeeds |

**Raw target** in this illustrative contract is the exact representation at the verification boundary. A Java framework or API may expose only a decoded or normalized URI. If the original bytes were already lost, never "guess back" what the client signed; move the verification point ahead of the transformation or define a dedicated contract for the controlled post-proxy representation.

### 4.2 Byte-Level Checks Instead of "Logical Comparison"

The following differences alter canonical bytes under a raw-target/raw-body contract:

| Signed part | Representation A | Representation B | Effect |
| --- | --- | --- | --- |
| Query | `?a=1&b=2` | `?b=2&a=1` | Different bytes |
| URI encoding | `/a%2Fb` | `/a/b` | Different bytes and possibly different route |
| Trailing slash | `/v1/orders` | `/v1/orders/` | Different bytes |
| Method | `POST` | `PUT` | Different bytes and business semantics |
| Header value | `application/json` | `application/json; charset=utf-8` | Different bytes without normalization rule |
| JSON body | `{"a":1,"b":2}` | `{ "b": 2, "a": 1 }` | Different bytes despite matching parsed data |
| Timestamp | `1795800000` | `01795800000` | Different bytes; contract should restrict format |
| Line ending | LF `\n` | CRLF `\r\n` | Different bytes |

The contract must also specify handling for duplicate query keys (`?role=user&role=admin`), invalid percent-encoding, `+` vs. `%20`, Unicode normalization, and folded headers. A safe default when these variants are unneeded is **consistent rejection**. Where normalization is required, specify a language-independent algorithm with two-sided test vectors; avoid implicit calls like `trim()`, `URLDecoder.decode()`, or arbitrary JSON serialization during verification.

### 4.3 Avoiding Canonicalization Mismatches Across Gateways

A common topology:

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant G as Gateway
    participant V as HMAC verifier
    participant B as Backend
    C->>G: /public/v1/transfers?mode=commit + HMAC
    G->>G: Rewrite /public/v1 -> /v1
    G->>V: /v1/transfers?mode=commit
    V->>V: Build canonical from post-rewrite target
    Note over C,V: Both sides may be signing different raw targets
    V-->>C: HMAC mismatch if contracts diverge
    Note over G,B: Verify before rewrite or sign an explicitly defined post-rewrite representation
```

A gateway may translate HTTP/2 to HTTP/1.1, normalize header names, decompress bodies, or inject metadata. Pinpoint **exactly which hop performs HMAC**. If the verifier runs after a rewrite, client and gateway must share a contract over the **post-rewrite** target; otherwise verify before the rewrite.

Headers like `X-Original-URI` or `X-Forwarded-*` are trustworthy only when the gateway strips externally supplied values, regenerates them from the real request, and transmits internally over a secure link. Never trust values sent by arbitrary external requests.

## 5. Java 17 Practice: Building and Verifying Canonical Bytes

The example below implements a verifier with a **fixed contract** for a money-transfer endpoint. It accepts HTTP values extracted by an adapter at a trusted boundary, validates formats, reconstructs canonical bytes from the real request, computes HMAC-SHA256, and checks the signature. After MAC succeeds, it verifies the timestamp and uses a sample replay store.

For testability, the example uses:

- `POST`, `application/json`, audience `payments-api-prod`; path/query must be printable ASCII starting with `/`.
- Timestamp is 10 decimal digits; nonce is unpadded Base64URL of 16 bytes.
- Body hash is lowercase hex SHA-256 of received body bytes; body capped at 1 MiB.
- MAC is unpadded Base64URL of the full 32-byte HMAC-SHA256 tag.
- The client key is passed by the caller **in demo only**; production needs a key store enforcing client/key ID/audience policy.
- The replay store uses single-JVM memory for illustration and is **unsuitable** for multi-instance production deployments.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class CanonicalCheckDemo {
    private static final String AUDIENCE = "payments-api-prod";
    private static final String MAC_ALGO = "HmacSHA256";
    private static final long WINDOW_SECONDS = 300L;

    // Single-JVM demo; production needs a shared durable replay store.
    private static final Set<String> USED =
            ConcurrentHashMap.newKeySet();

    private CanonicalCheckDemo() {}

    public record Request(
            String method,
            String rawTarget,
            String contentType,
            String clientId,
            String keyId,
            String timestamp,
            String nonce,
            byte[] rawBody) {

        public Request {
            rawBody = rawBody == null ? null : rawBody.clone();
        }

        @Override
        public byte[] rawBody() {
            return rawBody == null ? null : rawBody.clone();
        }
    }

    private static String digestHex(byte[] body)
            throws GeneralSecurityException {
        return HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(body));
    }

    private static boolean validNonce(String value) {
        if (value == null
                || !value.matches("[A-Za-z0-9_-]{22}")) {
            return false;
        }
        try {
            byte[] decoded = Base64.getUrlDecoder().decode(value);
            return decoded.length == 16
                    && Base64.getUrlEncoder().withoutPadding()
                            .encodeToString(decoded).equals(value);
        } catch (IllegalArgumentException malformed) {
            return false;
        }
    }

    private static boolean validRawTarget(String target) {
        if (target == null || target.length() > 2048
                || !target.startsWith("/") || target.contains("#")) {
            return false;
        }
        // Reject whitespace, control characters, and non-ASCII
        // per illustrative contract.
        if (!target.chars().allMatch(
                c -> c >= 0x21 && c <= 0x7e)) {
            return false;
        }
        // Ensure percent-encoding always has two hex digits.
        for (int i = 0; i < target.length(); i++) {
            if (target.charAt(i) == '%') {
                if (i + 2 >= target.length()
                        || Character.digit(target.charAt(i + 1), 16) < 0
                        || Character.digit(target.charAt(i + 2), 16) < 0) {
                    return false;
                }
                i += 2;
            }
        }
        return true;
    }

    private static boolean validRequest(Request r) {
        if (r == null || r.rawBody() == null
                || r.rawBody().length > 1_048_576) {
            return false;
        }
        return "POST".equals(r.method())
                && validRawTarget(r.rawTarget())
                && "application/json".equals(r.contentType())
                && r.clientId() != null
                && r.clientId().matches("[A-Za-z0-9._-]{1,64}")
                && r.keyId() != null
                && r.keyId().matches("[A-Za-z0-9._-]{1,64}")
                && r.timestamp() != null
                && r.timestamp().matches("[0-9]{10}")
                && validNonce(r.nonce());
    }

    // Call only after adapter verifies headers are unique and
    // rawTarget/body match the exact data the backend will process.
    private static byte[] canonicalBytes(Request r)
            throws GeneralSecurityException {
        if (!validRequest(r)) {
            throw new IllegalArgumentException("Invalid request");
        }
        String canonical = String.join("\n",
                "request-hmac-v1",
                AUDIENCE,
                r.method(),
                r.rawTarget(),
                r.contentType(),
                r.clientId(),
                r.keyId(),
                r.timestamp(),
                r.nonce(),
                digestHex(r.rawBody()));
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] hmac(byte[] key, byte[] canonical)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance(MAC_ALGO);
        mac.init(new SecretKeySpec(key, MAC_ALGO));
        return mac.doFinal(canonical);
    }

    private static String signForDemo(byte[] key, Request r)
            throws GeneralSecurityException {
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(hmac(key, canonicalBytes(r)));
    }

    private static boolean verifyAndClaim(
            byte[] resolvedKey,
            Request r,
            String signature,
            Clock clock) throws GeneralSecurityException {
        if (!validRequest(r) || resolvedKey == null
                || resolvedKey.length < 32 || signature == null
                || !signature.matches("[A-Za-z0-9_-]{43}")) {
            return false;
        }

        byte[] supplied;
        try {
            supplied = Base64.getUrlDecoder().decode(signature);
        } catch (IllegalArgumentException malformed) {
            return false;
        }
        if (supplied.length != 32
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(supplied).equals(signature)) {
            return false;
        }

        // Never trust a client-supplied canonical string.
        // Reconstruct from method/target/headers/body the server will use.
        byte[] canonical = canonicalBytes(r);
        byte[] expected = hmac(resolvedKey, canonical);
        if (!MessageDigest.isEqual(expected, supplied)) {
            return false;
        }

        long sentAt = Long.parseLong(r.timestamp());
        long now = clock.instant().getEpochSecond();
        if (sentAt < now - WINDOW_SECONDS
                || sentAt > now + WINDOW_SECONDS) {
            return false;
        }

        // Replay demonstration only: no TTL, no cluster, no DB.
        String namespace =
                AUDIENCE + ":" + r.clientId() + ":" + r.nonce();
        return USED.add(namespace);
    }

    private static String newNonce(SecureRandom rng) {
        byte[] bytes = new byte[16];
        rng.nextBytes(bytes);
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(bytes);
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        SecureRandom rng = new SecureRandom();
        byte[] sharedSecret = new byte[32];
        rng.nextBytes(sharedSecret);

        String now = Long.toString(
                Clock.systemUTC().instant().getEpochSecond());
        byte[] body = (
                "{\"transactionId\":\"t-101\","
                + "\"amount\":100000,\"currency\":\"VND\"}"
        ).getBytes(StandardCharsets.UTF_8);

        Request original = new Request(
                "POST",
                "/v1/transfers?mode=commit",
                "application/json",
                "billing-service", "key-2026-11",
                now, newNonce(rng), body);
        String signature = signForDemo(sharedSecret, original);

        Clock clock = Clock.systemUTC();
        System.out.println("Original: "
                + verifyAndClaim(sharedSecret, original, signature, clock));
        System.out.println("Replay: "
                + verifyAndClaim(sharedSecret, original, signature, clock));

        Request changedTarget = new Request(
                original.method(),
                "/v1/transfers?mode=preview",
                original.contentType(),
                original.clientId(), original.keyId(),
                original.timestamp(), newNonce(rng), original.rawBody());

        // Original signature cannot verify a request with a different target/nonce.
        System.out.println("Changed target: "
                + verifyAndClaim(
                        sharedSecret, changedTarget, signature, clock));

        byte[] changedBody = original.rawBody();
        changedBody[changedBody.length - 2] ^= 1;
        Request modified = new Request(
                original.method(), original.rawTarget(),
                original.contentType(), original.clientId(), original.keyId(),
                original.timestamp(), newNonce(rng), changedBody);
        System.out.println("Changed body: "
                + verifyAndClaim(sharedSecret, modified, signature, clock));
    }
}
```

Save as `CanonicalCheckDemo.java`, then compile and run on JDK 17:

```bash
javac CanonicalCheckDemo.java
java CanonicalCheckDemo
```

Expected output:

```text
Original: true
Replay: false
Changed target: false
Changed body: false
```

Key takeaways from the example:

- The original request with valid HMAC and fresh nonce passes at the demo layer.
- Replaying the **exact request** still has a valid HMAC yet is rejected by the nonce store.
- Altering raw target or body while keeping the original signature changes canonical bytes, so the MAC mismatches.
- `signature` is merely a Base64URL-encoded tag; the system must verify all 32 bytes of HMAC-SHA256, not just prefix or encoding syntax.
- `verifyAndClaim` simulates only the verification core; prior to calling it, the HTTP adapter must reject duplicate headers, ambiguous routes, oversized requests, and disallowed content encodings, and ensure the handler reads the exact verified raw body.
- To prevent modifications between verification and execution (*time-of-check/time-of-use*), pass an immutable payload or verified copy into business processing.

**Critical limitation:** The example uses local memory for nonces; it lacks TTLs, a real key store, active key ID checks, a real HTTP proxy, and authorization. In production, the nonce store must support atomic claiming, share state across instances, enforce TTL covering the timestamp window, and fail closed on timeouts. Never use an HMAC verification boolean as a business authorization decision.

## 6. Checks and Error Handling in Canonical Verification

### 6.1 Distinguishing Format Errors, MAC Errors, and Replay Errors

| Error category | Indicator | Safe decision |
| --- | --- | --- |
| Missing/invalid format | Malformed signature header, missing timestamp/nonce, raw target rule violation | Reject prior to business logic |
| Ambiguous data source | Duplicate headers, unsupported repeated query keys, multiple URI decodings | Reject; never arbitrarily pick one value |
| Invalid key | Key ID does not belong to client, key revoked, or wrong audience | Reject authentication |
| MAC mismatch | Canonical bytes or secret differ from signed version | Reject authentication |
| Invalid timestamp | Outside allowed time window | Reject |
| Duplicate nonce | Same nonce already claimed | Reject replay |
| Replay store failure | Timeout/failover/unknown nonce freshness | **Fail closed**, never run business logic |
| Valid MAC & nonce, missing permission | Client calls another tenant's resource or ungranted operation | Authorization denies |
| Business retry | Fresh nonce yet same operation | Business idempotency prevents duplicate side effects |

The API may record detailed internal error codes for observability, yet external responses must not leak secrets, expected MACs, raw canonical strings containing sensitive data, or replay store topology details.

### 6.2 Key Rotation and Canonical Version

Keys and canonical formats can evolve independently. When rotating a shared secret without changing signing structure, swap `X-Key-Id` while keeping canonical version `request-hmac-v1`. During overlap, the server may permit two active key IDs per client policy; never try every key in the system until one MAC matches.

When changing signing structure—for example, switching from raw target to normalized sorted query—create a **new canonical version** with matching test vectors. Verify v1 requests under v1; never fall back silently to v1 after v2 fails unless client/endpoint policy explicitly permits it. Both version and audience belong in the signed bytes to prevent cross-protocol confusion or cross-environment replay.

Replay nonces should bind to client/audience, preserving replay protection across the window even as key IDs rotate from old to new; never open a gap during rotation.

### 6.3 Replay Store and TTL

Suppose timestamps are accepted within ±300 seconds. A request timestamped 300 seconds in the "future" can remain valid **for up to 600 seconds after earliest acceptance**. Nonce TTL from first claim must cover this entire span plus a clock-skew margin—for instance, 660 seconds given realistic clock and latency assumptions.

Claiming a nonce must be equivalent to an atomic insert-if-absent operation such as Redis:

```text
SET hmac-replay:v1:<audience>:<clientId>:<nonceDigest> 1 NX EX 660
```

An `OK` reply permits proceeding; `nil` indicates prior use; timeouts or errors leave state unknown and must reject. Separate `GET` then `SET` creates a race condition between concurrent requests. Redis single-primary atomic claims **do not guarantee durability across failover**; assess replication, persistence, or stronger durable storage based on business risk.

## 7. Testing Canonical Strings: From Unit Vectors to Gateways

A strong test suite does more than have client and server verify using the same shared library. Establish **fixed test vectors** and independently test HTTP paths:

```text
Test vector contents to store:
- MAC algorithm + canonical contract version
- test key bytes (hex or Base64, never production secrets)
- exact raw method, raw request-target, signed headers, raw body bytes
- exact canonical UTF-8 bytes in hex
- expected body SHA-256 hex
- expected HMAC bytes and signature encoding
```

Share agreed test vectors across languages (Java/Go/Node/Python) to uncover differences in encoding, Unicode, newlines, and header parsing. For JSON bodies, compare **raw bytes** before comparing parsed objects. Test vectors contain **dummy** data and keys so they can be safely shared; never put production secrets in docs, logs, or reports.

### 7.1 Test Matrix

| Scenario | Action | Expectation |
| --- | --- | --- |
| Baseline | Original request, valid key, valid timestamp, fresh nonce | Exact canonical bytes, valid MAC |
| Method altered | `POST` → `PUT`, keep old tag | Rejected |
| Path altered | `/v1/transfers` → `/v1/refunds` | MAC fails |
| Query altered | `mode=commit` → `mode=preview` | MAC fails |
| Query reordered | `?a=1&b=2` → `?b=2&a=1` | MAC differs when signing raw target |
| Duplicate query | Add `?role=user&role=admin` | Reject if unsupported by contract; verify consistent parser |
| Percent-encoding | `%2F` ↔ `/` or `%2f` ↔ `%2F` | Same byte rule or reject; no silent canonicalization |
| Significant header | Change `Content-Type`, tenant, or signed header | MAC fails or policy rejects |
| Duplicate headers | Two `X-Timestamp` or `X-Client-Id` values | Rejected before signing/verifying |
| Body altered | Flip one byte in amount | Body digest and MAC change |
| JSON re-serialized | Alter whitespace/field order for same object | Raw-bytes MAC differs |
| Byte encoding | Replace LF with CRLF or switch charset | MAC fails |
| Body compression | Gateway decompresses body before verifier | Either contract specifies matching bytes or rejects |
| HTTP protocol translation | HTTP/2 `:path` through HTTP/1.1 proxy | Consistent canonical target at trust boundary |
| Gateway path rewrite | `/public/v1` → `/v1` | Verification point/contract explicit; never inconsistent targets |
| Client supplies own canonical string | Alter real request while keeping old `X-Canonical` | Must fail authentication |
| Invalid signature | Bad Base64URL, length != 32 bytes, wrong MAC | Rejected |
| Wrong secret | Key belongs to another client or expired | Rejected |
| Verbatim replay | Resend identical timestamp/nonce/tag | HMAC may pass yet nonce store rejects |
| Replay store outage | Claim times out | Fail closed, never run business logic |
| Concurrent nonces | Two instances receive same nonce | At most one claim succeeds |
| Signed request, missing permission | Client lacks rights on resource | Authorization denies |
| Multiple business retries | Fresh request, fresh nonce, same idempotency key | Does not create two business effects |

### 7.2 Diagnosing Mismatches

When client and server disagree on a MAC, verify layer by layer:

1. Confirm contract version, algorithm, key ID, audience, and active key policy.
2. Compare HTTP method and raw target **at the agreed hop**; inspect percent-encoding, query order, and path rewrites.
3. Compare signed headers: actual values, duplicates, whitespace, content type, and encoding.
4. Compare length and digest of the signed raw body bytes; avoid logging sensitive raw bodies.
5. Compare canonical bytes using a **test vector with dummy secret** or controlled diagnostic digest; verify UTF-8 and LF bytes.
6. Only after canonical bytes match identically should you investigate MAC algorithm, key bytes, Base64URL/hex, and tag comparison.

In production, avoid logging raw canonical requests if they expose client data, nonces, private headers, or body hashes vulnerable to correlation leakage. Use redacted logging/tracing, correlation IDs, internal error codes, and access-controlled diagnostics; never log shared secrets.

## 8. Applied Exercises

**Exercise 1 — Byte comparison:** Given `?page=1&limit=10` and `?limit=10&page=1`, explain why SHA-256 of the raw target and canonical HMAC differ under a raw-bytes contract. If sorting queries before signing, what additional rules are needed for duplicate keys, percent-encoding, whitespace, and character encoding?

**Exercise 2 — JSON:** Take `{"amount":100,"currency":"VND"}` and `{"currency":"VND", "amount":100}`. Compute their byte digests separately and explain why hashes differ even if parsed objects are equivalent. Describe the risk if the server hashes a parsed body while the application consumes a different raw body.

**Exercise 3 — Header ambiguity:** A proxy comma-folds two `X-Tenant-Id` headers while the backend reads only the first value. Why does proper canonicalization on one side still fail to guarantee proper authorization? Propose an ambiguity-rejection policy.

**Exercise 4 — Gateway:** The client signs `/public/v1/transfers`, yet the gateway rewrites it to `/v1/transfers`. Diagram client, gateway, verifier, and backend; choose the right verification point. Explain how to test HTTP/1.1 and HTTP/2.

**Exercise 5 — Replay:** Resend a valid request keeping method, URI, headers, body, and signature intact. Why do canonical and HMAC checks still pass? Design a replay store interface returning `CLAIMED`, `ALREADY_USED`, and `UNAVAILABLE`, with fail-closed error handling.

**Exercise 6 — Version migration:** An API migrates from raw query to sorted canonical query. Design the new version and test vector set. Demonstrate why the server cannot let a client select a weak algorithm or reuse v1 signatures for v2 bypassing policy.

## 9. Self-Check Questions

1. Why must the server reconstruct the canonical string from the real HTTP request instead of trusting a client-sent string?
2. What is the difference between "well-formed canonical string" and "valid HMAC"?
3. What must an LF and UTF-8 contract specify so both sides generate identical bytes?
4. Why can duplicate headers or duplicate query parameters pose risks even when HMAC passes?
5. Under a raw-target contract, are `/a%2Fb` and `/a/b` identical?
6. If a proxy rewrites paths, how can the signature verification point affect the outcome?
7. Why can hashing a re-serialized JSON body cause MAC mismatches?
8. What problem do signed timestamps and nonces solve that HMAC alone does not?
9. What should the system do if the replay store times out after HMAC matches?
10. Why can't a valid HMAC result bypass authorization checks?

**Takeaway:** Verifying a canonical string means validating **the right data sources, right structure, and right bytes used to compute HMAC**. The verifier must reconstruct the canonical request from trusted HTTP components under a versioned signing contract, compare MACs safely, enforce timestamp/nonce replay defense, and authorize business actions. Any differences introduced by URIs, headers, bodies, or proxies must be explicitly specified and tested; whenever verification status is uncertain, reject before executing business logic.
