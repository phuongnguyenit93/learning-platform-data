# Signing and Verification Flow for HTTP Requests with HMAC: End-to-End Summary from Client to Backend

## 1. The Big Picture

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, we build an **authentication mechanism for HTTP requests** using HMAC with a **shared secret**. The client and server agree on a **canonical request** comprising the method, URI/query, headers, and/or body according to a signing contract. The client uses the secret to generate a **MAC**; the server locates the exact key version, reconstructs **those exact bytes**, computes the MAC, and verifies the signature. Next, the server must check the timestamp/nonce to **prevent replay**, manage key rotation, interact properly with proxies/gateways, and separate **authentication** from **authorization**.

The **Signing and Verification Flow** lesson in the **HMAC Authentication Summary** chapter pulls those pieces together into **an end-to-end workflow that can be implemented, operated, and tested**. The emphasis is not merely on calling `Mac.getInstance("HmacSHA256")`, but on ensuring every layer—from the HTTP parser, canonicalizer, credential registry, and nonce store to the security filter—enforces **a single security contract**.

**Learning outcomes:**

- Explain the client sequence **prepare HTTP bytes → canonicalize → sign → send** and server sequence **parse → select key → canonicalize → verify → freshness → authorize**.
- Distinguish **key ID**, **shared secret**, **signature**, **canonical bytes**, **timestamp**, **nonce**, **principal**, and **authority**.
- Identify which data **is protected by the MAC** and what HMAC **does not protect by itself**.
- Build illustrative Java signers and verifiers using HMAC-SHA-256, body hashing, Base64, and `MessageDigest.isEqual`.
- Design anti-replay using timestamp + **atomic nonce claim** with proper TTL/consistency.
- Recognize failures caused by gateway rewrites, key rotation, body serializers, header ambiguity, and retries.
- Build positive/negative tests, contract vectors, and verifiable incident response steps.

> **Core takeaway:** HMAC authenticates **an exact message under a valid key**. It does not by itself guarantee that the message is fresh, authorized to perform the action, confidential in transit, or unaltered by proxies.

## 2. From Mathematical HMAC to an HTTP Request

Given secret key `K` and message bytes `M`:

```text
tag = HMAC-SHA-256(K, M)
```

Here `M` is the **canonical request bytes** defined by the application contract, not a Java `HttpServletRequest` object or an arbitrarily serialized JSON string. HMAC-SHA-256 produces **32 bytes**, which can be represented in Base64 for inclusion in an HTTP header. **Base64 only encodes bytes; it adds no security.**

To verify:

```text
expected = HMAC-SHA-256(key_from_registry, canonical_bytes_from_request)
received = Base64Decode(X-Signature)

accept_MAC = constant_time_equal(expected, received)
```

When `accept_MAC=true` and the key is still valid, the server has proof the request was created by **a party knowing the corresponding shared secret**. Because the secret is **symmetric**, any party knowing the same secret can compute the MAC; do not confuse it with **asymmetric digital signatures that provide non-repudiation**. HMAC protects the integrity of **signed** fields, but does not encrypt the request and does not replace TLS/HTTPS.

| Component | Function | Is It Secret? |
| --- | --- | --- |
| `keyId` | Selects the exact key version in the registry | Usually no, but must be validated |
| `sharedSecret` | Input key material for HMAC | **Yes; never put in source/logs/tickets** |
| `canonicalBytes` | Exact representation of signed data | May contain sensitive metadata/body; do not log carelessly |
| `signature`/MAC | Proof over message and secret | Should not log raw MAC or treat it as identity |
| `timestamp` | Bounds acceptance window | Not secret; must be signed |
| `nonce` | Identifies one attempt, prevents replay | Not a password; must be signed and uniqueness-checked |
| `verifiedClientId` | Authenticated identity from key registry | **Trust only after MAC + freshness succeed** |
| `authorities` | Permissions to invoke routes/resources | Server-determined, never taken from self-declared headers |

## 3. A Complete Signing and Verification Flow

```mermaid
sequenceDiagram
    autonumber
    participant C as HMAC client / SDK
    participant G as API gateway
    participant F as Spring HMAC verifier
    participant K as Key registry + secret provider
    participant N as Atomic nonce store
    participant A as Authorization / handler
    C->>C: Build exact method, URI, headers, body bytes
    C->>C: New signed timestamp and nonce; SHA-256(body)
    C->>C: Canonical bytes; MAC = HMAC(secret, bytes)
    C->>G: HTTPS request + key ID, signature, timestamp, nonce
    G->>F: Forward signed representation according to contract
    F->>F: Strict parse and reject ambiguity
    F->>K: Resolve declared key ID and lifecycle policy
    K-->>F: One allowed key version / usable MAC key
    F->>F: Rebuild canonical bytes from actual HTTP request
    F->>F: Decode, calculate and compare MAC
    F->>F: Check signed timestamp freshness
    F->>N: Claim verified-client nonce atomically
    N-->>F: Claimed / already used / dependency error
    F->>A: Authenticated principal + server-side authorities
    A->>A: Check permission, tenant, idempotency, business rules
    A-->>C: Authorized HTTP response
```

The branch above depicts a **successful request**. At any verification step, if sufficient security proof is lacking, the request must **stop before any handler with side effects**. `X-Key-Id` is read before MAC only to *select a candidate key*; it does not yet prove which client is calling.

### 3.1. Who Decides Which Step?

| Step | Source of Truth | Outcome |
| --- | --- | --- |
| Select signing profile | Provisioned client credential config | Key ID, key version, canonical contract, matching secret |
| Build canonical request on client | Protocol spec and **actual HTTP request to be sent** | Deterministic UTF-8 bytes |
| Receive/forward request | TLS/gateway trust boundary | Does not alter signed fields outside contract |
| Look up key | **Server-side registry** | Secret/key material, client/tenant mapping, state, algorithm |
| Verify MAC | Server canonicalizer + JCA provider | MAC comparison for a single key version |
| Check freshness | Server clock and atomic nonce store | Rejects expired requests / used nonces |
| Create `Authentication` | Spring Security after all checks | Verified principal from registry |
| Authorize | Server authorization policy + resource ownership | Allow/deny route/tenant |

## 4. Canonical Contract Specification for the Running Example

To avoid "both sides claim they signed the request yet get different MACs," this lesson uses a **hypothetical HMAC-REQ-V1** contract solely for order-creation requests:

```http
POST /integrations/orders?source=partner HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: order-op-17
X-Hmac-Version: hmac-req-v1
X-Key-Id: fulfillment-2026b
X-Timestamp: 2026-11-28T03:15:00Z
X-Nonce: a1b2c3d4-example-nonce
X-Body-SHA256: <64 lowercase hex>
X-Signature: <Base64 of 32-byte HMAC>

{"orderId":"O-17","amount":125000}
```

**Values in angle brackets are placeholders**, not a valid request that can be sent verbatim. The illustrative nonce also does not represent production-grade entropy. In real requests, the client must use a CSPRNG-generated nonce and a signature computed from the **actual body bytes**.

### 4.1. Exactly What Is Signed

For this example, the canonical text has the structure:

```text
HMAC-REQ-V1
POST
/integrations/orders?source=partner
content-type:application/json
idempotency-key:order-op-17
x-body-sha256:<64 lowercase hex of raw body bytes>
x-key-id:fulfillment-2026b
x-nonce:<signed nonce>
x-timestamp:2026-11-28T03:15:00Z
```

**Hypothetical byte-level rules:**

- Each line is separated by exactly **LF `0x0A`**; **no trailing LF**; the whole string is UTF-8 encoded.
- `HMAC-REQ-V1` is the **domain/version prefix**; HTTP header `X-Hmac-Version` must appear exactly once with the exact value `hmac-req-v1`. This header is **indirectly bound** via the prefix and validation.
- Method `POST` must match the actual request; never convert to `GET` to recompute.
- The URI line is **raw path + raw query** preserved at the verification point, without automatically decoding `%2F`, sorting query parameters, or normalizing `/` characters. This example contract requires the gateway **not to rewrite the signed request-target** before backend verification.
- Signed headers use canonical lowercase names, appear in the **exact fixed order above**, and must be **single-valued**; the parser rejects duplicates, CR/LF injection, and invalid OWS.
- `Content-Type` in this example must be exact `application/json`, without implicitly accepting charset parameters.
- `X-Body-SHA256` contains **lowercase hex** SHA-256 of the **raw HTTP body bytes**; the server **recomputes the digest** from the received body before canonicalizing.
- `Idempotency-Key` is a signed header for side-effecting requests; an attacker cannot alter the operation ID while keeping the MAC valid.
- `X-Key-Id`, `X-Nonce`, and `X-Timestamp` are included in the signed data to prevent header swapping.
- `X-Signature` is the MAC result and is **not** included in the canonical input.
- `Host`, `Connection`, `Content-Length`, and transport framing are not signed in this **example contract**; this is not advice to omit them in all designs.

**Crucial note:** if a real API uses a different canonical contract, you must follow **the exact published contract**. Never copy this example into a live protocol and assume compatibility. For GET, PUT, multipart, content-encoding, or streaming bodies, separate specifications and golden vectors are required.

### 4.2. What Does a Single Byte Difference Mean?

```text
Client signs path:  /integrations/orders?b=2&a=1
Server uses:        /integrations/orders?a=1&b=2

Client signs body:  {"orderId":"O-17","amount":125000}
Server serializes:  {"amount":125000,"orderId":"O-17"}
```

These pairs may share the same business meaning, but their **bytes differ**. If the contract protects raw query or raw body bytes, the MAC must differ. This is a **desired security property**, not a bug to fix by removing the query or body from the signature.

## 5. In What Order Does the Client Sign a Request?

A signer workflow should follow **10 steps**:

1. **Select an ACTIVE profile** from provisioned configuration/secret provider: key ID, secret version, algorithm, and canonical contract; never switch randomly based on error responses.
2. **Freeze request intent**: HTTP method, raw path/query, signed header values, and business idempotency key.
3. **Serialize payload once** into the `byte[]` to be sent. Do not sign a JSON object and then let the HTTP client serialize it a second time with different field order or charset.
4. **Compute SHA-256 over the exact body bytes**, encoding the digest as lowercase hex.
5. **Obtain UTC timestamp** from the client clock per contract precision; do not rely on guessed server time.
6. **Generate a fresh nonce** via CSPRNG for the current attempt. Never use `System.currentTimeMillis()`, fixed counters, or collision-prone request IDs as entropy instead of a nonce.
7. **Construct canonical bytes** from the exact values being sent, in the exact version and order.
8. **Compute HMAC** with the shared secret for the **exact key ID**; encode the MAC per agreement, e.g., standard Base64 over the 32-byte output.
9. **Attach auth headers and send the request** over HTTPS; do not alter method, path/query, signed headers, or body bytes after signing.
10. **Handle response/retry**: if a new HTTP attempt is needed, generate a fresh timestamp/nonce/MAC per contract; retain the business idempotency key for the same intent if supported by the API.

**Why is an idempotency key needed?** A nonce prevents re-accepting the same signed message, whereas a business idempotency key prevents processing the same business intent twice when the client **re-signs** after a timeout. These are two separate mechanisms.

### 5.1. Common Client Mistakes

| Signer Mistake | Consequence | How to Detect |
| --- | --- | --- |
| Signing a Java `String` then sending bytes in another charset | Digest/MAC mismatch | Contract vector on exact bytes |
| Hashing JSON first, then serializer changes field order/whitespace | Body digest differs | Byte-level assertion |
| Signing pre-gateway URI while backend uses post-rewrite URI | MAC mismatch | E2E through gateway |
| Signing with key A while header declares key B | MAC/key binding fails | Wrong-key negative test |
| Deriving nonce from timestamp or reusing across retries | Replay/entropy weakness | Load/retry tests |
| Modifying `Idempotency-Key` in an HTTP interceptor after signing | MAC mismatch or business integrity gap | Signed-header tampering test |
| Using Base64URL instead of standard Base64 | Decoder rejects | Known vectors/encoding test |
| Hard-coding shared secret in public SDK | Credential extractable | Secret scan/threat model |
| Downgrading to v1 on `401` to retry | Downgrade/key confusion | No-fallback tests and audit |

## 6. In What Order Does the Server Verify?

Typical workflow at the **authentication boundary**:

```mermaid
flowchart TD
    A["Incoming HTTP request"] --> B["Size + syntax validation\nsingle-value HMAC headers"]
    B --> C["Parse contract version and key ID\nserver allowlist + key status"]
    C --> D["Read actual method/URI/headers/body\nrebuild canonical bytes"]
    D --> E["Decode supplied MAC\ncompute expected MAC with one key"]
    E --> F{"MessageDigest.isEqual?"}
    F -- "No" --> X["401; no principal / no handler"]
    F -- "Yes" --> G{"Signed timestamp valid?"}
    G -- "No" --> X
    G -- "Yes" --> H{"Atomic nonce claim?"}
    H -- "Already used" --> X
    H -- "Store unavailable" --> Y["Fail closed; server error, no handler"]
    H -- "Claimed" --> I["Verified principal + authorities\nfrom trusted server policy"]
    I --> J{"Authorized route + tenant?"}
    J -- "No" --> Z["403 / 404 by policy"]
    J -- "Yes" --> K["Business handler\nidempotency + side effect"]
```

Format/size checks or **untrusted** timestamp checks can run early to save CPU; however, **never treat any header as having proven the client** before a valid MAC. In particular, never claim a nonce for a self-declared `clientId` **before MAC verification**: an attacker could send bogus nonces to "burn" legitimate client requests.

### 6.1. Verifier Checklist

1. Validate request method/path, body/header limits, and that the canonical contract version is **server-allowed**.
2. Require exactly one `X-Key-Id`, `X-Timestamp`, `X-Nonce`, `X-Signature`, and required signed headers; reject duplicates, empty values, or invalid Unicode/control characters.
3. Select **one** key version by key ID from the registry; check algorithm, `ACTIVE/RETIRING` status, `notBefore`/`acceptedUntil`, and client/tenant policy.
4. Compute body digest from **actual bytes**; do not trust `X-Body-SHA256` as an unverified independent check.
5. Build canonical bytes per contract and **compute expected HMAC**. Wrong MAC → reject; **do not try other secrets/contracts**.
6. Parse the MAC-protected timestamp, check server clock/skew, then atomically claim the nonce.
7. Only when MAC, key state, timestamp, and nonce succeed, create `Authentication` and authorities from server policy.
8. Proceed to authorization and ownership checks; never use HMAC to auto-grant `ORDER_CREATE` or skip tenant checks.
9. When a dependency fails, **fail closed**; do not create a principal and do not invoke the handler.
10. Emit audits/metrics using bounded reason codes; never log secrets, raw signatures, or sensitive bodies.

### 6.2. Key ID Is a Hint, Not a Credential

```text
X-Key-Id: fulfillment-2026b
```

That value is sent by the caller and can be **forged**. The registry must know which verified client owns this ID, along with its algorithm, key version, and state. Only when the MAC comparison succeeds and freshness is valid is the request authenticated as the **registry-recorded identity**, not a client self-declared by header.

**Critical bug:** `SecurityContextHolder.getContext().setAuthentication(...)` solely because `X-Key-Id` exists. That is an authentication bypass.

## 7. A Shared Java Helper for Signer and Verifier

The following example uses **Java 17**, `HmacSHA256`, and the **illustrative HMAC-REQ-V1** contract defined above. Inputs must be validated by a parser or SDK beforehand; the helper focuses on building canonical bytes and computing/comparing the MAC.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

public final class HmacRequestV1 {
    private HmacRequestV1() {}

    public static String bodySha256(byte[] exactBodyBytes)
            throws GeneralSecurityException {
        byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(exactBodyBytes);
        return HexFormat.of().formatHex(digest);
    }

    public static byte[] canonicalPost(
            String rawTarget,
            String idempotencyKey,
            String bodyDigestHex,
            String keyId,
            String nonce,
            String timestamp) {
        // Example for POST JSON; inputs already passed strict parser.
        String canonical = String.join("\n",
                "HMAC-REQ-V1",
                "POST",
                rawTarget,
                "content-type:application/json",
                "idempotency-key:" + idempotencyKey,
                "x-body-sha256:" + bodyDigestHex,
                "x-key-id:" + keyId,
                "x-nonce:" + nonce,
                "x-timestamp:" + timestamp);
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    public static byte[] hmacSha256(
            SecretKey secret, byte[] canonicalBytes)
            throws GeneralSecurityException {
        // Mac is stateful: create a fresh instance per attempt/verification.
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(secret);
        return mac.doFinal(canonicalBytes);
    }

    public static String signBase64(
            SecretKey secret, byte[] canonicalBytes)
            throws GeneralSecurityException {
        return Base64.getEncoder().encodeToString(
                hmacSha256(secret, canonicalBytes));
    }

    public static boolean matchesBase64(
            SecretKey secret,
            byte[] canonicalBytes,
            String receivedSignature)
            throws GeneralSecurityException {
        if (receivedSignature == null
                || receivedSignature.length() > 256) return false;

        final byte[] received;
        try {
            received = Base64.getDecoder().decode(receivedSignature);
        } catch (IllegalArgumentException ex) {
            return false;
        }
        if (received.length != 32) return false;

        byte[] expected = hmacSha256(secret, canonicalBytes);
        return MessageDigest.isEqual(expected, received);
    }
}
```

**What this example gets right:** fixed canonical order, UTF-8 + LF, body digest from raw bytes, per-call `Mac` instance, Base64 signature, and MAC byte comparison via `MessageDigest.isEqual`. It **does not by itself** handle HTTP parsing, version policy, key lifecycle, timestamp/nonce, dependency handling, streaming bodies, or Spring authorization; do not copy this helper verbatim and treat it as a complete authenticator.

### 7.1. Test Suites Must Be Separate Despite a Shared Helper

If client and server both call a canonicalize function with **the same bug**, unit tests comparing signer against verifier can still pass "green." You need **independent golden vectors**: expected canonical bytes (hex), test key, expected MAC bytes, and request mutation cases. When changing HTTP libraries or gateways, run tests on **real HTTP requests**, not just strings from the helper.

## 8. Java Client Signer: Generating Timestamp, Nonce, Signature, and Freezing Bytes

An illustrative Java signer:

```java
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.temporal.ChronoUnit;
import java.util.Base64;
import javax.crypto.SecretKey;

public final class HmacPostSigner {
    public record Credential(String keyId, SecretKey secret) {}

    public record SignedFields(
            String keyId,
            String timestamp,
            String nonce,
            String bodyDigestHex,
            String signatureBase64) {}

    private final Clock clock;
    private final SecureRandom random;

    public HmacPostSigner(Clock clock, SecureRandom random) {
        this.clock = clock;
        this.random = random;
    }

    public SignedFields sign(
            Credential credential,
            String rawTarget,
            String idempotencyKey,
            byte[] exactBodyBytes) throws GeneralSecurityException {

        String timestamp = clock.instant()
                .truncatedTo(ChronoUnit.SECONDS).toString();

        byte[] nonceBytes = new byte[18];  // 144 random bits
        random.nextBytes(nonceBytes);
        String nonce = Base64.getUrlEncoder()
                .withoutPadding().encodeToString(nonceBytes);

        String digest = HmacRequestV1.bodySha256(exactBodyBytes);
        byte[] canonical = HmacRequestV1.canonicalPost(
                rawTarget,
                idempotencyKey,
                digest,
                credential.keyId(),
                nonce,
                timestamp);
        String signature = HmacRequestV1.signBase64(
                credential.secret(), canonical);

        return new SignedFields(
                credential.keyId(), timestamp,
                nonce, digest, signature);
    }
}
```

**Usage:** the SDK must add exact `X-Hmac-Version: hmac-req-v1`, `Content-Type: application/json`, and `Idempotency-Key`, then attach `SignedFields` to `X-Key-Id`, `X-Timestamp`, `X-Nonce`, `X-Body-SHA256`, `X-Signature`, and transmit the **exact `exactBodyBytes`** along with the signed `rawTarget`.

`Credential` must come from a provisioning/secret management system; never hard-code production secrets in Java, and never distribute a shared secret in public mobile/browser clients. `SecretKey` may be a non-exportable key backed by a provider. This example does not yet validate URL, key ID, idempotency syntax, or nulls; production code must add those checks before signing.

A **144-bit random** nonce is an illustrative high-entropy choice; the server must validate the unpadded Base64URL format and uniqueness policy, rather than treating string length as sufficient proof if the client RNG is broken.

## 9. Java Verifier: One Key and One Contract

In the following example, abstractions `HmacKeyRegistry`, `HmacKeyProvider`, `NonceStore`, `VerifiedPrincipal`, and `SignedPostEvidence` are application-defined. They are **not built-in Spring Security APIs**; the code demonstrates the critical checks for learners to implement with the appropriate framework.

```java
import java.security.GeneralSecurityException;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import javax.crypto.SecretKey;
import org.springframework.security.authentication.BadCredentialsException;

public final class StrictPostHmacVerifier {
    private static final Duration ALLOWED_SKEW =
            Duration.ofMinutes(5); // contract assumption

    private final HmacKeyRegistry registry;
    private final HmacKeyProvider keys;
    private final NonceStore nonces;
    private final Clock clock;

    public StrictPostHmacVerifier(
            HmacKeyRegistry registry,
            HmacKeyProvider keys,
            NonceStore nonces,
            Clock clock) {
        this.registry = registry;
        this.keys = keys;
        this.nonces = nonces;
        this.clock = clock;
    }

    public VerifiedPrincipal verify(SignedPostEvidence request) {
        // HTTP boundary already rejected duplicate/missing/malformed headers.
        // contractVersion must be exactly hmac-req-v1.
        if (!"hmac-req-v1".equals(request.contractVersion())) {
            throw new BadCredentialsException("Invalid HMAC credentials");
        }

        Instant now = clock.instant();
        var key = registry.findById(request.keyId())
                .orElseThrow(() -> new BadCredentialsException(
                        "Invalid HMAC credentials"));

        if (!key.isAllowedAt(now)
                || !"HmacSHA256".equals(key.algorithm())
                || !key.acceptsContract("HMAC-REQ-V1")) {
            throw new BadCredentialsException("Invalid HMAC credentials");
        }

        final String digest;
        try {
            digest = HmacRequestV1.bodySha256(request.exactBody());
        } catch (GeneralSecurityException ex) {
            throw new HmacInfrastructureException(
                    "SHA-256 provider unavailable", ex);
        }
        // Header digest and actual body must match exact encoding.
        if (!digest.equals(request.bodyDigestHex())) {
            throw new BadCredentialsException("Invalid HMAC credentials");
        }

        byte[] canonical = HmacRequestV1.canonicalPost(
                request.rawTarget(), request.idempotencyKey(),
                digest, request.keyId(), request.nonce(),
                request.timestampText());
        try {
            SecretKey secret = keys.load(key.secretRef());
            if (!HmacRequestV1.matchesBase64(
                    secret, canonical, request.signatureBase64())) {
                throw new BadCredentialsException(
                        "Invalid HMAC credentials");
            }
        } catch (GeneralSecurityException ex) {
            throw new HmacInfrastructureException(
                    "HMAC key/crypto provider unavailable", ex);
        }

        // Validate exact timestamp representation in HTTP parser.
        Instant ts = request.signedTimestamp();
        if (ts.isBefore(now.minus(ALLOWED_SKEW))
                || ts.isAfter(now.plus(ALLOWED_SKEW))) {
            throw new BadCredentialsException("Invalid HMAC credentials");
        }

        Instant expiresAt = ts.plus(ALLOWED_SKEW)
                .plusSeconds(30); // illustrative margin
        boolean claimed = nonces.claimAtomically(
                key.verifiedClientId(), request.nonce(), expiresAt);
        if (!claimed) {
            throw new BadCredentialsException("Invalid HMAC credentials");
        }
        // Dependency exception from nonces must propagate to fail-closed 5xx.

        return new VerifiedPrincipal(
                key.verifiedClientId(), key.tenantId());
    }
}
```

**Conditions for safely implementing this snippet:**

- `SignedPostEvidence` must be constructed from the **real HTTP request** after a strict parser: exact POST method, trusted `rawTarget`, single-valued signed headers, bounded body bytes, and exact 64-character lowercase hex digest.
- `request.timestampText()` and `request.signedTimestamp()` must be checked for **exact representational match**. For example, parse with `Instant.parse` and then require `instant.truncatedTo(SECONDS).toString().equals(timestampText)`; do not accept an arbitrary timestamp that parses to the same `Instant` in a non-contract canonical form.
- `nonce` must pass format/entropy contract validation; reject newlines, control characters, or overlong keys that could corrupt the replay namespace.
- `HmacKeyRegistry` returns metadata only for a validated key ID; `key.isAllowedAt(now)` blocks `PREPARED/REVOKED`, `acceptedUntil`/cutoff, and suite/client policy mismatches.
- `HmacKeyProvider` must never return `null` or fall back to a default secret; provider/registry failures must map to **infrastructure errors**, never pass through. If the underlying API supports HSM/non-exportable keys, the adapter must use the appropriate provider.
- `NonceStore.claimAtomically` must perform **atomic insert-if-absent** on the defined namespace; store errors/timeouts must throw an **exception**, never return `true`. An implementation returning `null`/unknown must fail closed.
- `VerifiedPrincipal` appears only after MAC + freshness + claim succeed. Authorities and tenant permissions must still be checked separately by server policy.
- When extending the API with GET or multiple versions, use **explicit per-version canonicalizers and key bindings**, never "fix" the helper by trying alternative formats until one passes.

### 9.1. Subtle Point: Compare MAC Only Against the Declared Secret

Never write:

```java
// WRONG: trying every secret or algorithm as a fallback.
for (SecretKey candidate : allClientKeys) {
    if (verifyMac(candidate, request)) {
        return authenticatedClient;
    }
}
```

Correctly: `request.keyId()` selects **one** key entry via the registry, then checks status, version, algorithm, and MAC. If key A fails even though secret B would match, it must reject rather than guessing another identity or key version. During key rotation, **two key IDs may be valid within the overlap window**, but that does **not** mean trying both for the same request.

## 10. Anti-Replay: Timestamp and Nonce Must Work Together

HMAC verifies only integrity and possession of the secret. A properly signed request **can still be replayed** verbatim within the time window if the server does not remember having processed it.

### 10.1. Timestamp Bounds Time, Does Not Prove Uniqueness

An example contract:

```text
accepted if:
  serverNow - 5 minutes <= signedTimestamp
  signedTimestamp <= serverNow + 5 minutes
```

`5 minutes` is merely a hypothetical parameter. The server uses a **trusted clock**, controls skew via NTP, and runs boundary tests. Never widen the window indefinitely just to reduce `401`s. The timestamp must be in the canonical input; if an attacker can alter it without changing the MAC, the signing contract is missing a critical field.

### 10.2. Nonce: A Single-Use Value Within Contract Scope

When the same verified client resends the same nonce, the server must reject if the contract requires per-client uniqueness.

```text
replayScope = (verifiedClientId, signedNonce)
atomic_claim(replayScope, expiresAt)

claim first time  -> success
claim again       -> replay / 401
store unavailable -> fail closed / server error
```

A per-pod local cache or separate `GET` then `SET` operations do not guarantee atomicity. For example, Redis `SET key value NX PX ttl` may be a necessary primitive in a consistent topology, but **cluster replication/failover/multi-region** behavior must be evaluated; "using Redis" does not automatically prove global uniqueness.

**TTL must cover the entire period during which the signed timestamp remains acceptable.** With a symmetric ±5-minute window, a request can arrive early and be replayed late; if the marker is created on first claim, a conservative TTL is near **10 minutes + margin**, not just 5 minutes. Alternatively, compute expiry as `signedTimestamp + allowedSkew + safetyMargin`. When the store times out and it is unknown whether the marker was written, never default to allowing.

### 10.3. Key Rotation Must Not Reset Replay History

When the same client holds `key-2026a` and `key-2026b`, keying the namespace by `keyId + nonce` can inadvertently allow the same nonce to be claimed twice across key versions. If the contract requires uniqueness per **verified client**, the replay key must be scoped by client/nonce (and appropriate domain), not partitioned by key ID.

To store an opaque nonce reference, you can compute a separate HMAC over an unambiguous encoding of `verifiedClientId + nonce` using a **replay-namespace key distinct from** the HTTP signing shared secret. Never use raw nonces as metric labels and never store raw secrets in the nonce store.

## 11. Retries and Idempotency: Two Independent Mechanisms

```text
First attempt:
  POST /integrations/orders
  X-Nonce=N1, X-Timestamp=T1, X-Signature=MAC1
  Idempotency-Key=order-op-17
  -> HMAC valid, nonce claimed, order committed
  -> response lost

Incorrect replay retry:
  same nonce N1, timestamp T1, signature MAC1
  -> 401 NONCE_REPLAY

New signed retry:
  X-Nonce=N2, X-Timestamp=T2, X-Signature=MAC2
  Idempotency-Key=order-op-17  (signed again)
  -> HMAC valid, idempotency layer returns previous result
```

A nonce is a **security property of an HTTP attempt**. An idempotency key is a **property of business intent**. If an endpoint lacks reliable idempotency/lookup guarantees, the client **must not automatically resend POST** after a timeout as if there were no side effects; it must check transaction state or reconcile.

The server must ensure `Idempotency-Key`/operation ID is bound to identity and payload per contract using an atomic business constraint or ledger. In this lesson's example, that header is **signed in the canonical request** so a third party cannot modify it while keeping the MAC valid.

## 12. Key Lifecycle and Secret Rotation in the Verification Flow

```mermaid
flowchart LR
    P["PREPARED"] --> A["ACTIVE"]
    A --> R["RETIRING\nbounded overlap"]
    R --> V["REVOKED"]
    A -. "Emergency compromise" .-> V
```

| Key State | Server Verifies? | Meaning |
| --- | --- | --- |
| `PREPARED` | No | Provisioned but not yet activated |
| `ACTIVE` | Yes, within effective window | Currently in use |
| `RETIRING` | Bounded, before cutoff if policy permits | Overlap for client cutover |
| `REVOKED` | **No**, even if MAC is mathematically valid | Credential no longer trusted |

One key ID should map to **exactly one secret version**, one algorithm suite, and one client/tenant mapping. A new key must contain a genuinely different secret generated from a proper random source and provisioned via a secret manager/protected channel; never hard-code secrets into JARs, Docker images, CI, or public apps.

**Cutoffs use the server clock**, not the client-declared `X-Timestamp`, to extend acceptance time. If a key registry/cache or gateway has not yet updated a revocation state, a node might still accept an old key: invalidate/version policies and **actively test that a valid old MAC is rejected** across every ingress.

Scheduled rotation may allow a bounded overlap. When secret exposure is suspected, trigger incident response and revoke immediately as needed; never extend overlap by default just to keep traffic green. Never fall back to a revoked key when a new provider experiences errors.

## 13. Gateway/Proxy: The Same Request at Two Points Can Have Different Bytes

```text
Client signs:
  POST /public-api/orders?b=2&a=1

Gateway forwards:
  POST /internal/orders?b=2&a=1

Backend verifier signs received /internal/orders...
  -> MAC mismatch for an honest client
```

There are two viable design patterns; choose one:

1. **Verify at the gateway before rewrite**, while it still holds the external request-target; forward the verified identity over a **protected internal channel**, e.g., an authenticated service-to-service channel and scoped, expiring internal assertion. The gateway must scrub self-declared identity headers from the Internet; the backend still checks authorization.
2. **Verify at the backend**, ensuring the gateway does not alter signed representations or uses a clearly designed and verified **trusted forwarded representation**. Never trust `X-Original-URI`/`X-Forwarded-*` attached by an Internet caller.

The running Java example uses **backend verification without rewriting** signed components. In another infrastructure, you must update the **signing contract** and test client, gateway, and backend together, rather than using one canonical string across multiple trust boundaries.

### 13.1. Headers, HTTP/2/3, and Body

- HTTP header names are **case-insensitive**; the canonicalizer may lowercase field names, yet must still reject duplicate credential headers and request-smuggling/ambiguity cases.
- `Connection` and hop-by-hop headers may be stripped by proxies, even if an attacker tries naming `X-Signature` inside `Connection`. Avoid signing framing fields like `Transfer-Encoding` or connection-specific fields across multiple hops.
- HTTP/2 pseudo-headers `:method`, `:path`, `:authority` and HTTP/3 framing differ from HTTP/1.1. Across protocol translation, preserve the semantics of the **signed method/target/body** per contract.
- A gateway may decompress, transcode charsets, alter `Content-Type`, or re-stringify JSON; if the body digest computed over raw bytes differs, the MAC must fail.
- If a proxy sends a verified internal identity assertion, it is **its own protocol**—never take a raw `X-Verified-Client` header from the Internet as truth.

## 14. Spring Security: Authentication First, Authorization Second

A proper Spring MVC pipeline:

```text
OncePerRequestFilter / custom AuthenticationFilter
   -> parse signed HTTP evidence
   -> AuthenticationManager / AuthenticationProvider
   -> HMAC verification + timestamp/atomic nonce
   -> create authenticated Authentication
   -> SecurityContextHolder
   -> AuthorizationFilter / @PreAuthorize / business ownership
   -> controller
```

In **Spring MVC**, `OncePerRequestFilter` only prevents the filter from running redundantly across certain dispatcher contexts; it **does not** prevent replay across separate HTTP requests. Replay protection lives in the **shared nonce store**. Clear the security context on authentication failure and prevent controllers from running before verification.

In **Spring WebFlux**, use `AuthenticationWebFilter`/`ReactiveAuthenticationManager` and `ReactiveSecurityContextHolder`. Key lookup, body hashing, MAC verification, and atomic nonce claims must be **composed into the reactive chain**, never calling `block()` on the event loop or manually calling `subscribe()` and letting downstream run before auth completes. If reading `Flux<DataBuffer>` to hash the body, ensure buffers are replayed and released properly so the handler still receives the exact bytes.

| Outcome | Authentication | Authorization | Typical HTTP |
| --- | --- | --- | --- |
| Wrong/unknown key ID, revoked key, bad MAC | Failed | Does not run | `401 Unauthorized` |
| Invalid timestamp / nonce replay | Failed | Does not run | `401` |
| Invalid/duplicate HTTP authentication headers | Rejected at parser/credential boundary | Does not run | `400` or `401` per contract |
| Key/nonce provider unavailable | Did not complete | Does not run | Server error, typically `503` |
| Valid HMAC, missing `ORDER_CREATE` | Succeeded | Denied | `403 Forbidden` |
| Valid HMAC, wrong tenant | Succeeded | Denied/existence hidden | `403`/`404` per policy |
| Valid HMAC + permissions + ownership | Succeeded | Allowed | Business response |

`401` must include an appropriate `WWW-Authenticate` challenge matching the published authentication scheme. If the API defines a custom `HMAC` scheme, specify the challenge; do not return `Bearer` on an HMAC-only endpoint. Public errors should avoid revealing whether a key exists; detailed reasons belong only in authorized audit logs.

### 14.1. Do Not Confuse Principal With Key ID

Wrong:

```java
// WRONG: header has not proven identity.
String clientId = request.getHeader("X-Key-Id");
Authentication auth = markAuthenticated(clientId);
```

Architecturally sound: create `Authentication` only after the MAC has been verified against the secret of a **valid, active key**, timestamp/nonce succeed, and the registry supplies the verified client/tenant. Authorities are granted from **server policy**, not from a caller-supplied `X-Roles` header.

## 15. Decision Tree for Diagnosing HMAC Failures

```mermaid
flowchart TD
    A["Request failed"] --> B{"HTTP status?"}
    B -- "400" --> C["Syntax, size, duplicate header, proxy framing"]
    B -- "401" --> D{"Internal reason?"}
    D -- "MAC_MISMATCH" --> E["Canonical bytes, key/secret pair, body, gateway"]
    D -- "KEY_UNUSABLE" --> F["Key ID, lifecycle, propagation, cutoff"]
    D -- "TIMESTAMP_INVALID" --> G["Clock, precision, skew, parsing"]
    D -- "NONCE_REPLAY" --> H["Retry, atomic nonce, TTL, multi-region"]
    B -- "403" --> I["Verified principal, authorities, tenant ownership"]
    B -- "503" --> J["Key registry, secret provider, nonce store health"]
```

**A `401` does not automatically mean the MAC was wrong.** If the timestamp is invalid, the secret may be completely correct; if the key is revoked, a valid old MAC must still be rejected. When debugging, log **reason enums** and controlled correlation IDs—never return the expected MAC or shared secret to the client.

### 15.1. If the `MAC_MISMATCH` Rate Spikes

Check in order: does signer key version match the header ID → canonical contract/version → raw path/query and percent-encoding → signed header values/duplicates → body digest from **exact transmitted bytes** → gateway rewrite → Base64 variant. Use test vectors **containing no real secrets** to compare each layer. Never "fix" by dropping URI/body from the MAC or allowing fallbacks.

### 15.2. If `NONCE_REPLAY` Spikes

Distinguish SDK retries of the exact signed request, gateway POST retries after timeout, attacker message replays, broken nonce collision/entropy, and store consistency issues. Many `401 NONCE_REPLAY` responses may indicate the guard is working; check **duplicate-nonce auth successes** and duplicate business side effects to determine real impact.

### 15.3. If `503` Spikes

Check key registry/secret manager/nonce store availability, clocks, network/TLS, service accounts, and resource pressure. You must **fail closed** when unsure whether a nonce was claimed; never switch to "skip HMAC for 30 seconds." Review client retry/backoff and idempotency; never wipe nonce history just to reduce errors.

## 16. End-to-End Testing: Minimal Matrix

| # | Scenario | Expected HTTP | Additional Assertions |
| --- | --- | --- | --- |
| 1 | Valid MAC, ACTIVE key, valid timestamp, fresh nonce | `2xx` per API | Principal/tenant/authority accurate |
| 2 | Change method after signing | `401` | No controller side effect |
| 3 | Change raw URI/query after signing | `401` | No loose canonicalization |
| 4 | Change body byte or digest after signing | `401` | No order created |
| 5 | Change signed header `Idempotency-Key` | `401` | Cannot alter operation ID outside MAC |
| 6 | Change `X-Key-Id` after signing | `401` | Does not try other secrets |
| 7 | Non-existent key ID | `401` | No enumeration leak |
| 8 | Key PREPARED or REVOKED even with valid MAC | `401` | Policy blocks before side effect |
| 9 | Duplicate/empty/malformed HMAC header | Reject | No arbitrary first/last selection |
| 10 | Signature wrong encoding/length | `401` | No non-standard string comparison |
| 11 | Timestamp expired or too far in future | `401` | Server clock and signed field |
| 12 | Resend exact request with claimed nonce | `401` on repeat | Exactly one side effect |
| 13 | Concurrent replay across two instances | At most one claim succeeds | Real atomic store |
| 14 | Replay during key rotation A/B | Per client uniqueness scope | History not reset by key change |
| 15 | Nonce store/secret provider timeout | Server error, typically `503` | Fail closed, no controller |
| 16 | Client has valid MAC but lacks `ORDER_CREATE` | `403` | Authorities from server |
| 17 | Client has valid MAC but wrong tenant | `403`/`404` | No tenant data leakage |
| 18 | Gateway rewrites signed path/body | Reject or verify per approved alternate contract | Signed fields not dropped |
| 19 | HTTP/1.1 ↔ HTTP/2/3 if supported | Semantics match contract | Do not sign hop-by-hop framing |
| 20 | Old key after cutoff across every region | `401` with valid old MAC | Cache/policy propagation sound |
| 21 | Newly signed retry, same business idempotency key | HMAC valid | No duplicated business effect |
| 22 | Gateway forged `X-Verified-Client` | Reject/strip header | No identity bypass |

**Critical rule:** a negative test showing only `401` is insufficient if the baseline request also fails. Every test requires a **positive control** with a valid test key, fresh timestamp/nonce, consistent raw body bytes, and proper permissions. Tests **must not call real production code** directly from reading material alone; learners must implement and test in an isolated project.

### 16.1. What Should a Golden Vector Contain?

```yaml
caseId: hmac-req-v1-post-valid
contractVersion: HMAC-REQ-V1
method: POST
rawTarget: /integrations/orders?source=partner
contentType: application/json
idempotencyKey: order-op-17
keyId: fulfillment-test-v1
timestamp: "2026-11-28T03:15:00Z"
nonce: "test-only-nonce-with-explicit-format"
bodyUtf8: '{"orderId":"O-17","amount":125000}'
bodyDigestHex: "<computed-64-hex>"
canonicalBytesHex: "<independently-reviewed-hex>"
expectedMacBase64: "<independently-computed-test-mac>"
expectedStatus: AUTHENTICATED
```

This is a **template**, not a computed vector. Learners must populate the actual bytes/digest/MAC using a **test-only dummy secret** via an independent computation, and then use it as a reference across Java, JavaScript/Python, and the backend. Never put production secrets or raw customer requests into fixtures.

## 17. JUnit and Spring Tests: Two Levels of Verification

### 17.1. Unit Test for Canonicalizer and HMAC Bytes

```java
import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import org.junit.jupiter.api.Test;

class HmacRequestV1Test {
    @Test
    void canonicalBytesStableAndSensitiveToKeyId() throws Exception {
        byte[] body = "{\"orderId\":\"O-17\",\"amount\":125000}"
                .getBytes(StandardCharsets.UTF_8);
        String digest = HmacRequestV1.bodySha256(body);

        byte[] a = HmacRequestV1.canonicalPost(
                "/integrations/orders?source=partner",
                "order-op-17", digest, "key-a",
                "abcdefghijklmnopqrstuvwx", "2026-11-28T03:15:00Z");
        byte[] same = HmacRequestV1.canonicalPost(
                "/integrations/orders?source=partner",
                "order-op-17", digest, "key-a",
                "abcdefghijklmnopqrstuvwx", "2026-11-28T03:15:00Z");
        byte[] swappedKey = HmacRequestV1.canonicalPost(
                "/integrations/orders?source=partner",
                "order-op-17", digest, "key-b",
                "abcdefghijklmnopqrstuvwx", "2026-11-28T03:15:00Z");

        assertArrayEquals(a, same);
        assertFalse(Arrays.equals(a, swappedKey));
    }
}
```

This test verifies **determinism and sensitivity to one signed field**; it does not replace independent golden vectors or HTTP integration tests.

### 17.2. MVC: Going Through the Real Security Filter

```java
@SpringBootTest
@AutoConfigureMockMvc(addFilters = true)
class HmacMvcFlowTest {
    @Autowired MockMvc mockMvc;

    @Test
    void replayOfValidSignedPostIsRejected() throws Exception {
        // Fixtures: test-only active key, Clock.fixed,
        // fresh shared nonce store, real HMAC security filter.
        SignedPost signed = testSigner.validPost(
                "/integrations/orders",
                "order-op-17",
                "nonce-test-with-valid-format");

        mockMvc.perform(post("/integrations/orders")
                .headers(signed.headers())
                .content(signed.body()))
            .andExpect(status().isCreated());

        mockMvc.perform(post("/integrations/orders")
                .headers(signed.headers())
                .content(signed.body()))
            .andExpect(status().isUnauthorized());

        // Assert: exactly 1 order/business event, audit NONCE_REPLAY.
    }
}
```

`SignedPost`, `testSigner`, and the test fixtures are **application abstractions you must build**, not default Spring classes. The test must produce a **valid MAC** for the first request, otherwise both requests return `401` and fail to prove replay defense. Use a test key distinct from production, a fixed clock, and a nonce store isolated between tests; if the API returns `200` instead of `201`, adjust the assertion to match the business contract.

### 17.3. WebFlux: Verification Completes Before Handler Runs

`WebTestClient` tests must verify the v1 positive path, body digest, wrong key, nonce replay, revoked key, dependency timeout, and cross-tenant isolation. Use the real `SecurityWebFilterChain`/`ReactiveAuthenticationManager`; when the reactive nonce store returns an error, the request must stop rather than using `onErrorReturn(true)` and emitting a principal. To test duplicate headers at the wire level, ensure the HTTP client/gateway does not automatically merge/normalize inputs and hide the case under test.

## 18. Security Logging and Observability for the Signing/Verification Flow

An audit event might look like:

```json
{
  "event": "hmac.auth.failure",
  "serverTimeUtc": "2026-11-28T03:15:18Z",
  "requestId": "req-demo-017",
  "route": "orders.create",
  "stage": "freshness",
  "reason": "NONCE_REPLAY",
  "verifiedClientRef": null,
  "policyVersion": "policy-2026b",
  "status": 401
}
```

In a real system, if MAC and key status were already verified before nonce replay, the audit event may record a **MAC-verified client reference** with an appropriate **trust level**, without confusing it with **completed authentication**. `verifiedClientRef: null` is a conservative choice if the schema does not support such trust levels.

Sensible metrics include: `hmac_auth_attempts_total`, `hmac_auth_failures_total` with bounded reason, `hmac_nonce_claims_total`, `hmac_auth_dependency_errors_total`, and `hmac_auth_verification_seconds`. Use bounded labels such as `service`, `route template`, `outcome`, `reason`, `contract version`, and `environment`.

**Never log or attach metric labels** with shared secrets, raw signatures, raw nonces, raw URIs/queries containing sensitive data, full bodies, or high-cardinality client IDs. When tracing a specific client is needed, use access-controlled audits keyed by verified reference with appropriate retention.

### 18.1. Distinguishing Three Error Types on Dashboards

| Signal | Correct Interpretation |
| --- | --- |
| `mac_mismatch` | Header/body/canonical/key may not match; **do not** auto-try old keys |
| `nonce_replay` | Repeated message blocked; does not prove side effects were duplicated |
| `dependency_error` | Insufficient data to authenticate; **fail closed** instead of treating as client MAC error |
| `authz_denied` | Identity authenticated but lacks permission; do not rotate secrets needlessly |

Never conclude the system is healthy just because there are zero `nonce_replay` events: alerts or scrapes may be missing data, or nonce checking may have been accidentally disabled. Run negative probes and alert on target down / no data.

## 19. Threat Model: What Does HMAC Solve, and What Does It Not Solve?

| Risk | How Does HMAC Help? | Mandatory Additional Control |
| --- | --- | --- |
| Body/method/URI altered after signing | MAC must differ if those fields are in canonical request | Include sufficient signed fields and validate parser |
| Caller lacks secret but spoofs key ID | Cannot compute valid MAC for key | Registry binding, do not create principal early |
| Exact replay of signed message | **Plain HMAC does not block** | Timestamp + atomic nonce + TTL |
| Shared secret leaked | Attacker can forge **new valid MACs** | Secret manager, rotation/revocation, incident response |
| Gateway rewrites signed URI | MAC mismatch or broken trust boundary | Verify at right point, protected forwarding |
| Authenticated client calls unauthorized route | HMAC does not grant permissions | Authorization/tenant ownership |
| Request content exposed in transit | HMAC does not encrypt content | HTTPS/TLS |
| DoS via malformed/oversized requests | HMAC does not limit resources | Size limits, rate limits, bounded parsing |
| Old key revoked yet pod still caches it | HMAC still computes valid for old key | Server key lifecycle policy, propagation/cutoff |
| Nonce store loses connectivity | Cannot confirm uniqueness | Fail closed, HA/consistency, recovery plan |

**HMAC is one layer of defense** for integrations among parties able to manage a shared secret. For public JavaScript running in a browser or mobile apps with secrets embedded in packages, the secret cannot be assumed confidential; use an identity model suited for public clients, never hard-coding one shared secret across all installations.

## 20. Implementation Checklist From Zero to Production

| Phase | Required Deliverables | Acceptance Evidence |
| --- | --- | --- |
| Contract | Lock method/raw URI/signed headers/body bytes, LF/encoding, version | Independent golden vectors |
| Credential | Key ID/version/algorithm/client/tenant map, status, secret storage | No hard-coding; rotation tests |
| Signer | Single body serialization, fresh timestamp/nonce, HMAC-SHA-256/Base64 | Client golden + tamper tests |
| Verifier | Strict parse, single key/contract, digest, MAC compare | Wrong key/malformed/negative tests |
| Freshness | Signed time, atomic nonce scope/TTL, multi-instance | Replay/concurrency/failover tests |
| Spring | Auth context post-verify, authorities from server | MockMvc/WebTestClient positive + `403` |
| Gateway | Preserve signed representation/trusted boundary | E2E proxy H1/H2 and rewrite tests |
| Operations | Registry/nonce store fail closed, logging/metrics, runbook | Dependency fault injection |
| Migration | Canary clients, bounded overlap, cutoff/revocation | Old valid MAC `401` after cutoff |
| Business | Idempotency/tenant ownership, no duplicate side effects | Orders/ledger invariants |
| Privacy | No secret/raw MAC/body leakage in logs/CI | Redaction/artifact scans |

Do not treat "signer and verifier unit tests compute the same HMAC" as a production criterion. The most critical risks typically reside at the **HTTP boundary, nonce store infrastructure, key policy, gateway, and authorization**.

## 21. Capstone Exercise: One HTTP Request Through All Layers

**Simulated context:**

- `partner-reporting`, `tenant-a`, has only `ORDER_READ`.
- `partner-fulfillment`, `tenant-b`, has `ORDER_READ` and `ORDER_CREATE`.
- `POST /integrations/orders` requires `ORDER_CREATE` and uses idempotency.
- `GET /integrations/orders/{id}` requires `ORDER_READ` and ownership checks.
- Gateway does not rewrite the signed target; key registry has `fulfillment-2026a` RETIRING and `fulfillment-2026b` ACTIVE.

**Steps:**

1. Lock contract V1 for POST: method, raw query, signed Content-Type, Idempotency-Key, body digest, key ID, nonce, and timestamp.
2. Generate **two independent dummy secrets** from a random source for keys A/B in the test registry; never commit real secrets.
3. Implement the client signer using a single body `byte[]`, `Clock`, `SecureRandom`, and `HmacRequestV1`.
4. Build fixtures with expected canonical bytes and independently computed MACs; verify byte-level compatibility.
5. Build the server verifier selecting exact key ID, key lifecycle, secret provider, and `MessageDigest.isEqual`.
6. Add timestamp freshness and an atomic nonce store; simulate concurrent requests with the same nonce across two instances.
7. Integrate Spring MVC or WebFlux security chain; create principal only when all checks pass.
8. Run positive POST for fulfillment, negative POST `403` for reporting, and cross-tenant GET `403/404`.
9. Replay the exact signed POST, assert `401` replay and **no extra order**; retry newly signed keeping the idempotency key and assert no extra business effect.
10. Attempt tampering with each signed field (method, query, header, body, key ID, timestamp); verify zero side effects.
11. Simulate nonce store timeout / registry outage: must fail closed and return the appropriate server error.
12. Run E2E through gateway, switch HTTP protocol/framing if supported, and test forwarded-header spoofing.
13. Advance `Clock.fixed` past the key cutoff; assert **valid** MAC A is rejected while key B continues succeeding.
14. Write runbooks for `MAC_MISMATCH`, `NONCE_REPLAY`, `401/403/503`, and credential compromise.

**Acceptance question:** for a single signed request, from the moment the client prepares the body until the Spring controller is invoked, can we point to **exactly which data was authenticated, which key was allowed, which nonce was claimed, and which permissions the principal holds**? If not, the design still has a gap.

## 22. Ten Self-Check Questions

**1. Can we sign an arbitrary "POST + URL + JSON" string?** No. Client/server must follow the **exact same byte-level canonical contract**, including ordering, encoding, signed fields, and request representation.

**2. Why must SHA-256 be computed over raw body bytes?** Because JSON can be serialized in multiple ways; the signature must bind the exact bytes received by the server.

**3. Is Key ID a client identity?** No. It is a lookup hint; the principal is established only after the key is permitted by policy and MAC/freshness pass.

**4. Will changing `X-Key-Id` after signing without changing the MAC be accepted?** No. Key ID is signed, and the verifier uses only the secret matching that exact ID.

**5. Why must `MessageDigest.isEqual` be used?** To compare MAC bytes using a primitive better suited than standard string comparison; pair it with strict decoding and MAC length checks.

**6. Does a valid HMAC prevent replay?** No. You need a signed timestamp, nonce, and atomic claim within a protected window.

**7. When retrying a POST after a timeout, should the exact same signed request be resent?** Not when nonces are single-use; sign a fresh attempt and use business idempotency/reconciliation.

**8. When the nonce store times out, can the nonce check be skipped temporarily?** No. You must fail closed and never let handlers run when uniqueness is unknown.

**9. What should be returned if HMAC is valid but the reporting client calls the order-creation POST?** `403` via authorization, rather than auto-granting `ORDER_CREATE` just because the MAC is valid.

**10. Why is testing through the gateway critical even if MAC unit tests pass?** The gateway can rewrite URI/query, headers, or body, or change HTTP protocols—altering canonical bytes—and can introduce trust bypasses if identity forwarding is insecure.

## 23. Key Takeaways

**A secure HMAC signing and verification flow is a linked chain of controls, not an isolated cryptographic calculation.** The client must prepare the **exact bytes to be transmitted**, construct the canonical request per spec, use the secret of a valid key version, sign timestamp/nonce, and transmit the MAC with the request. The server must parse strictly, select **one** policy-allowed key and **one** policy-allowed contract, rebuild canonical bytes from the real HTTP request, compare the full MAC, verify freshness, and atomically claim the nonce **before creating the principal**.

After authentication, Spring Security must still enforce **authorization/tenant ownership**, and the business layer needs **idempotency** to handle legitimate retries. Gateways/proxies must preserve signed components or verify at a designed trust boundary; key rotation requires cutoffs without falling back to old secrets. When the credential or nonce store is unavailable, the system must **fail closed**.

Prove this flow with **golden vectors, tampering tests, replay concurrency, key revocation, MVC/WebFlux integration, gateway E2E, and audit/metrics**. Only when every step is connected by the same contract and testing evidence does a valid HMAC signature become **a reliable HTTP request authentication mechanism in real operations**.
