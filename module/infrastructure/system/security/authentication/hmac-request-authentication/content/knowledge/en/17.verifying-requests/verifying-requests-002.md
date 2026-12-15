# Reading the Key Identifier

## 1. Role of the Key Identifier in HMAC Request Verification

In an HTTP request authentication system using **HMAC with a shared secret**, a single server often serves multiple partners. Each partner may hold multiple secrets during **key rotation**. Before comparing the HMAC, the verifier needs to know **which secret** to use to compute the reference tag. The key identifier is the signal that selects that key record.

Example create-order request:

```http
POST /v1/orders?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: merchant-42
X-Key-Id: key-2026-b
X-Timestamp: 1790000000
X-Nonce: Pe7wTh3d93a4M8_n
X-Signature: <base64url-hmac-sha256>

{"orderId":"o-204","amount":190000}
```

The header `X-Key-Id: key-2026-b` means: **"Look up this key record for the declared client, then verify the signature."** It does **not** prove the sender possesses the secret. An unauthorized party can send the same header if they observe or guess the ID.

The lesson **Reading the Key Identifier** belongs to the *Verifying Requests* chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The full module covers designing HMAC over a **canonical request** containing method, URI, headers/body per contract; replay protection with timestamp/nonce, rotation management, proxy/gateway testing, and distinguishing authentication from authorization. This lesson focuses on **reading, validating, looking up, and binding the key ID into the signature**.

Objectives:

- Distinguish **client ID**, **key ID**, **shared secret**, **key version**, **algorithm**, **HMAC tag**, and **verified principal**.
- Read the key ID from a published HTTP source without being fooled by duplicate headers, casing, whitespace, schema-invalid values, or forged client-supplied headers.
- Look up the secret strictly by **client + key ID + environment**, without taking secrets from the request or trying every key.
- Verify owner, algorithm, validity status, rotation, and revocation.
- Include the exact key ID read in the canonical HMAC input; only after MAC verification check freshness/nonce and emit the principal.
- Write Java 17 code, golden test vectors, integration tests, and practical failure scenarios.

## 2. Reading Metadata Does Not Mean Authenticated

| Concept | Example | Is It Secret? | Purpose |
| --- | --- | --- | --- |
| `clientId` | `merchant-42` | Usually not | Selects the intended partner |
| `keyId` | `key-2026-b` | Usually not | Selects the secret/version record |
| Shared secret | 32 random bytes | **Yes** | Key input to HMAC |
| Key state | `ACTIVE` / `REVOKED` | No | Determines whether the credential may be accepted |
| Algorithm | `HmacSHA256` | No | Primitive dictated by server policy |
| Signature | 32-byte raw HMAC, 43-char Base64url | Not a secret | Tag to be verified |
| Verified principal | `merchant-42` post-authentication | Trusted context | Used for the authorization step |

In Java, `keyId` is just an identifier string, whereas `javax.crypto.spec.SecretKeySpec` wraps the actual **secret bytes**:

```java
String keyId = "key-2026-b";   // Used for lookup
byte[] secret = credential.secret();
Mac mac = Mac.getInstance("HmacSHA256");
mac.init(new SecretKeySpec(secret, "HmacSHA256"));
```

Never use `keyId.getBytes(UTF_8)` as if it were the shared secret; key IDs are predictable and lack the required entropy.

**Never infer the algorithm from the key ID.** A key ID such as `hmac-sha1-old` must never cause the verifier to choose HMAC-SHA1 if policy only permits HMAC-SHA256. The algorithm and secret must reside in a trusted credential record/protocol version.

### 2.1. Does the Key ID Need to Be Secret?

Usually **no**. Key IDs may appear in redacted logs, telemetry, or integration docs. Even so, avoid intentionally exposing lists of valid key IDs, owners, revoked states, or rotation timestamps to outsiders. Such details aid enumeration and reconnaissance.

The secret is what **must be kept confidential**: generated via a CSPRNG, provisioned per client/environment, protected in a secret manager/KMS or vault, never hardcoded, never passed in URLs/headers, and never written to logs.

### 2.2. Why Are Both Client ID and Key ID Needed?

A system might contain:

```text
environment   clientId       keyId         status
production    merchant-42    key-2026-a    RETIRED
production    merchant-42    key-2026-b    ACTIVE
production    merchant-73    key-2026-b    ACTIVE
staging       merchant-42    key-2026-b    ACTIVE
```

Two clients can share the same key ID string if IDs are managed in separate namespaces. Even when globally unique IDs are used, the verifier must still verify owner and environment. Logical lookup key:

```text
(environment, clientId, keyId) -> credential
```

Do not call only `findByKeyId(keyId)` and infer the client from another header, and do not treat whichever key yields a matching tag as proof of identity.

## 3. Source of the Key Identifier: Pick One Protocol, Never Fall Back

### 3.1. Separate Header

This lesson's contract uses:

```http
X-Client-Id: merchant-42
X-Key-Id: key-2026-b
X-Signature: <tag>
```

HTTP header names are **case-insensitive**. `X-Key-Id`, `x-key-id`, and `X-KEY-ID` are the same field name. However, **key ID values are case-sensitive**: `key-2026-b` and `KEY-2026-B` are two different identifiers.

A framework might expose `getHeader("X-Key-Id")` that returns only the first value when a field is repeated. Therefore, you must enforce **exactly one occurrence before the data is merged by the framework/gateway**.

### 3.2. `Authorization` or Query Can Be Used, But Needs Its Own Contract

Another API might use:

```http
Authorization: HMAC-V1 Credential=merchant-42/key-2026-b,Signature=<tag>
```

In that case, there must be a dedicated grammar for `Authorization` (scheme, delimiters, quotes, duplicate attributes, whitespace). You cannot casually call `split(",")` and assume you properly parsed a header with potentially complex syntax.

A signed URL might use `?kid=key-2026-b&expires=...&sig=...`, but must address canonical query formatting, percent-encoding, duplicate `kid`, and the rule for excluding `sig` from signature input.

**This V1 contract reads strictly from `X-Key-Id`.** Never fall back to `Authorization`, query `kid`, cookies, `X-Original-Key-Id`, or `X-Forwarded-Key-Id`. If migration is needed, the protocol version must specify how to parse; never try multiple sources "until verification succeeds".

### 3.3. `kid` in JWT/JWS Is Not the Same Protocol

JWT/JWS also has a `kid` metadata field to select keys; however, its canonical input, key types, trust model, and syntax differ. Never copy a JWT/JWS `kid` parser into an HTTP HMAC request verifier or treat any 43-character string as a JWT simply because it uses Base64url.

## 4. Contract for Reading the Key Identifier: HTTP-HMAC-KEYID-V1

This is an **illustrative contract for this lesson**, not a default standard of Java/JCA or all APIs.

### 4.1. Locking Required Fields and Schema

The system requires the following singleton headers:

```text
Content-Type    -> application/json
X-Client-Id     -> [A-Za-z0-9._-]{1,64}
X-Key-Id        -> [A-Za-z0-9._-]{1,64}
X-Timestamp     -> [1-9][0-9]{0,18} (Unix seconds)
X-Nonce         -> [A-Za-z0-9_-]{16,64}
X-Signature     -> [A-Za-z0-9_-]{43} (Base64url no padding)
```

Rules:

1. The HTTP parser at ingress must validate syntax and size bounds, **preserving all field occurrences** to check for duplicates. Each required field must have **exactly one** occurrence, even when names differ in casing.
2. Field names are checked against ASCII token syntax and normalized to **lowercase ASCII**; never use the default locale to transform names.
3. The HTTP parser handles optional whitespace at the framing layer. The verifier receives the **semantic value with syntactic OWS stripped**; do not trim further automatically. Values containing internal or trailing SP/HTAB after parsing, CR/LF, control characters, or non-schema Unicode must be rejected.
4. IDs must be opaque strings up to 64 characters; reject `/`, `:`, `,`, `=`, wildcards, path traversal, percent-encoding, or control characters.
5. **Never lowercase the value** of key ID/client ID. Changing casing could select a different credential.
6. The signature header carries the full HMAC-SHA256 tag in unpadded Base64url, exactly 43 characters; strict decoding to 32 bytes and re-encoding must match the received string.
7. Both client ID and key ID must appear in the **signed canonical request**, alongside method, URI, signed headers, and body digest.
8. The `HmacSHA256` algorithm is fixed by protocol/credential policy; the caller cannot change it.
9. Missing, duplicate, or schema-invalid: **reject before issuing a verified principal**. Never mutate input to help a signature match.

### 4.2. Requests That Must Be Rejected

| Input | Reason |
| --- | --- |
| Missing `X-Key-Id` | Missing required field |
| `X-Key-Id: key-a` and `x-key-id: key-b` | Case-insensitive duplicate name |
| Two identical `X-Key-Id: key-a` | Still a duplicate, parser disagreement risk |
| `X-Key-Id: key-a,key-b` | Violates singleton schema |
| `X-Key-Id: ../private` | Contains slash/path traversal |
| `X-Key-Id: key a` | Value contains disallowed SP |
| `X-Key-Id: key%2Da` | Outside V1 grammar |
| `X-Key-Id: key-a\u00A0` | Non-ASCII Unicode space |
| 65-character Key ID | Exceeds length limit |
| `X-Key-Id: key-a\r\nX-Role: admin` | CRLF injection, must be blocked at HTTP parser |

**Understanding OWS properly:** a raw line `X-Key-Id:  key-a` may be valid because spaces after `:` are HTTP framing OWS; the HTTP adapter passes the canonical value `key-a`. Never treat a parser-interpreted value as valid if the parser dropped duplicates or accepted unsafe obs-fold.

### 4.3. Key ID Must Never Become a Caller-Controlled Filename or URL

Never do:

```java
// Flawed design: HTTP caller controls the secret lookup path.
String path = "/secrets/" + keyId;
byte[] secret = Files.readAllBytes(Path.of(path));
```

The right approach is for the repository to receive the **validated ID** and look it up via a trusted record/index with internal service authorization. Even if a regex forbids slashes, never rely solely on path-traversal filtering to turn an arbitrary request value into a secret file path.

## 5. Credential Lookup Matching Client, Key, Environment, and Status

Suggested record schema:

| Field | Example | Verification Role |
| --- | --- | --- |
| `environment` | `prod` | Prevents accidentally using a staging secret |
| `clientId` | `merchant-42` | Credential owner |
| `keyId` | `key-2026-b` | Selected key/version |
| `algorithm` | `HmacSHA256` | Decided by server |
| `secretRef` | KMS/vault reference | Secure retrieval of key material |
| `status` | `ACTIVE`/`REVOKED` | Determines acceptance |
| `notBefore`/`expiresAt` | Validity period | Checked against a trusted clock |
| `revokedAt` | Revocation timestamp | Takes precedence to reject if compromised |
| `scopes` | `orders:create` | Authorization after authn |

Workflow:

```text
HTTP request
  -> parse and validate clientId/keyId (still untrusted)
  -> lookup (environment, clientId, keyId)
  -> verify owner, algorithm, active, notBefore/expiry, revoked
  -> build canonical request from real request, including clientId/keyId
  -> strict decode X-Signature and compute HMAC with exact secret
  -> compare raw MAC bytes
  -> check timestamp + atomic nonce claim
  -> VerifiedPrincipal(credential.owner)
  -> authorization by scope, action, resource
```

### 5.1. Do Not Scan/Try-All Secrets

```java
// WRONG: do not iterate over every secret to find a matching signature.
// for (Credential c : allActiveKeys) {
//     if (hmacMatches(c.secret(), request)) return authenticated;
// }
```

This creates a DoS vector as key counts grow, makes it hard to determine which key was used, and risks accepting another client's key or a retired key. If key B is declared but the client signed with secret A, **reject**. Fix key provisioning/distribution on the client rather than falling back to key A.

### 5.2. Proper Key Rotation

```text
merchant-42/key-2026-a -> ACTIVE during controlled transition window
merchant-42/key-2026-b -> ACTIVE, client switches to signing with B

After migration ends:
merchant-42/key-2026-a -> DISABLED/REVOKED per policy
merchant-42/key-2026-b -> ACTIVE
```

When a secret is compromised, the old key must be **REVOKED** across all replicas—never keep a grace period just to avoid disruption. Key IDs may collide across namespaces, but must never cause cross-owner/wrong-record selection.

If gateway A's cache has received the revocation while gateway B still accepts the key, that is a **state propagation** bug, not an encoding or HMAC bug. The design requires TTLs, invalidation, emergency revocation events, and cross-testing across multiple verifiers.

### 5.3. Unknown Keys and Key Enumeration

Input matching the regex that has no matching record must still be rejected. Avoid returning external messages like `key exists but revoked`, `key belongs to merchant-73`, or lists of valid keys. Internally, categorize errors for operations, but keep external responses sufficiently uniform per policy.

DoS is possible if callers probe millions of IDs, driving DB/KMS load. Apply rate limits, header size limits, timeouts, proper indexing, and consider bounded TTL negative caching; never scan all secrets on a lookup miss. `MessageDigest.isEqual` does not make the entire pipeline constant-time; evaluate timing/response information leaks separately.

## 6. Mandatory Binding of the Key ID into Signature Input

If the key ID is only used **before HMAC** to select the secret, many mismatched-key cases will cause a tag mismatch, yet that is insufficient as a clear, auditable contract. Systems may alias one secret under multiple key IDs, copy keys during migration, or route metadata differently. **Explicit binding** ensures the request explicitly signed the declared credential choice.

The `HTTP-HMAC-KEYID-V1` contract uses 11 lines, LF (`0x0A`), UTF-8, **no trailing LF**:

```text
HTTP-HMAC-KEYID-V1
POST
/v1/orders
currency=VND
authority:api.example.test
content-type:application/json
x-client-id:merchant-42
x-key-id:key-2026-b
x-timestamp:1790000000
x-nonce:Pe7wTh3d93a4M8_n
568dabdecc1b7a311117658b7d01d64e1bb6e175f7aa61e8db75ee657d9e14a1
```

The last line is the lowercase hex SHA-256 of the exact body bytes:

```json
{"orderId":"o-204","amount":190000}
```

The key ID serves **two roles**: (1) as an initial **untrusted** selector; (2) becoming **MAC-protected content** alongside the other fields once the signature verifies successfully.

This lab contract accepts only `POST /v1/orders?currency=VND` at `api.example.test` to keep the focus on key ID; production requires full path/query/authority/body and signed header rules. Specifically, method is case-sensitive, raw URI is not auto-decoded/encoded, body hash is computed over exact bytes, and authority comes from trusted ingress rather than a self-declared `X-Forwarded-Host`.

### 6.1. Independent Golden HMAC Test Vector

Using a **public test secret** consisting of bytes `00` through `1f`:

```text
Test secret (32 bytes, hex):
000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f

Canonical input: 11 lines above, 261 UTF-8 bytes
Body SHA-256 (hex):
568dabdecc1b7a311117658b7d01d64e1bb6e175f7aa61e8db75ee657d9e14a1

Expected raw HMAC-SHA256 tag (hex):
89cd8304c9571eaf767aeb49aeca81f5abaeb28105086a63be5b26e12d6ef3d1

Expected Base64url no-padding (43 chars):
ic2DBMlXHq92eutJrsqB9auusoEFCGpjvlsm4S1u89E
```

These values were computed independently using SHA-256/HMAC-SHA256 primitives. **This is a cryptographic fixture, not a request accepted at any time**: timestamp `1790000000` may be expired. End-to-end authn tests require a fresh timestamp/nonce and must be **re-signed**.

### 6.2. Why Doesn't the Signature Header Sign Itself?

`X-Signature` carries the HMAC tag **computed from the canonical request**. Putting its own value into the input creates a circular dependency. Instead, key ID, client ID, timestamp, nonce, and business fields are signed; the signature header undergoes separate schema/duplicate validation, then decoding and raw byte comparison.

## 7. Java 17: Reading Key ID, Selecting Secret, and Verifying HMAC

The code below illustrates three boundaries:

1. **HTTP adapter/parser:** supplies every individual header occurrence before merging, along with method, raw path/query, trusted authority, and exact body bytes.
2. **Credential repository:** looks up the key by `(clientId,keyId)` in the server-selected environment and checks owner, algorithm, and state.
3. **Verifier:** builds the canonical request containing the key ID, computes the HMAC-SHA256 tag, compares raw tags, checks the timestamp, claims the nonce, and finally returns the verified principal.

To stay focused on the topic, the example allows only one specific route and one content type. **This is not a complete HTTP server**; a real deployment must enforce HTTP parsing, full route schemas, body/content codings, authority, and ingress error formatting.

### 7.1. KeyIdVerifierV1 Class

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class KeyIdVerifierV1 {
    private static final String VERSION = "HTTP-HMAC-KEYID-V1";
    private static final String ALGORITHM = "HmacSHA256";
    private static final long FRESHNESS_WINDOW = 300L;

    private static final List<String> REQUIRED = List.of(
        "content-type", "x-client-id", "x-key-id",
        "x-timestamp", "x-nonce", "x-signature"
    );

    public record Header(String name, String value) {}

    public record HttpRequest(
        String method,
        String rawPath,
        String rawQuery,
        String trustedAuthority,
        List<Header> headerOccurrences,
        byte[] bodyBytes
    ) {}

    public record SignedFields(
        String contentType,
        String clientId,
        String keyId,
        String timestamp,
        String nonce,
        String signature
    ) {}

    public record Credential(
        String ownerClientId,
        String keyId,
        String algorithm,
        boolean active,
        byte[] secret
    ) {}

    public record VerifiedPrincipal(String clientId) {}

    // Repository must be scoped by deployment environment;
    // find accesses only trusted store, never caller URLs.
    public interface CredentialRepository {
        Optional<Credential> find(String clientId, String keyId);
    }

    // claim is an atomic operation on shared storage. False = already used.
    // Storage failures must propagate/fail-closed.
    public interface NonceStore {
        boolean claim(String clientId, String nonce, long expiresAtEpoch);
    }

    private KeyIdVerifierV1() {}

    private static String lowerHttpToken(String fieldName) {
        if (fieldName == null || fieldName.isEmpty()
                || fieldName.length() > 128) {
            throw new IllegalArgumentException("Invalid field name length");
        }
        String allowedPunctuation = "!#$%&'*+-.^_`|~";
        StringBuilder out = new StringBuilder(fieldName.length());
        for (int i = 0; i < fieldName.length(); i++) {
            char c = fieldName.charAt(i);
            boolean upper = c >= 'A' && c <= 'Z';
            boolean lower = c >= 'a' && c <= 'z';
            boolean number = c >= '0' && c <= '9';
            if (!upper && !lower && !number
                    && allowedPunctuation.indexOf(c) < 0) {
                throw new IllegalArgumentException("Invalid HTTP token");
            }
            out.append(upper ? (char) (c + 32) : c);
        }
        return out.toString();
    }

    public static SignedFields readSignedFields(List<Header> occurrences) {
        if (occurrences == null || occurrences.size() > 100) {
            throw new IllegalArgumentException("Invalid field list");
        }

        Map<String, String> selected = new HashMap<>();
        for (Header header : occurrences) {
            if (header == null) {
                throw new IllegalArgumentException("Null header");
            }
            String name = lowerHttpToken(header.name());
            if (!REQUIRED.contains(name)) continue;

            String value = header.value();
            if (value == null || value.isEmpty()
                    || value.length() > 1024) {
                throw new IllegalArgumentException("Invalid field value");
            }
            // HTTP adapter already stripped framing OWS; app does not trim further.
            for (int i = 0; i < value.length(); i++) {
                char c = value.charAt(i);
                if (c < 0x21 || c > 0x7E) {
                    throw new IllegalArgumentException(
                        "Signed header must be printable ASCII without SP");
                }
            }
            if (selected.putIfAbsent(name, value) != null) {
                throw new IllegalArgumentException(
                    "Duplicate signed header " + name);
            }
        }

        for (String required : REQUIRED) {
            if (!selected.containsKey(required)) {
                throw new IllegalArgumentException(
                    "Missing signed header " + required);
            }
        }

        String client = selected.get("x-client-id");
        String kid = selected.get("x-key-id");
        String timestamp = selected.get("x-timestamp");
        String nonce = selected.get("x-nonce");
        String signature = selected.get("x-signature");

        if (!client.matches("[A-Za-z0-9._-]{1,64}")
                || !kid.matches("[A-Za-z0-9._-]{1,64}")
                || !timestamp.matches("[1-9][0-9]{0,18}")
                || !nonce.matches("[A-Za-z0-9_-]{16,64}")
                || !signature.matches("[A-Za-z0-9_-]{43}")
                || !"application/json".equals(
                    selected.get("content-type"))) {
            throw new IllegalArgumentException("Signed fields not canonical");
        }
        try {
            Long.parseLong(timestamp);
        } catch (NumberFormatException exception) {
            throw new IllegalArgumentException(
                "Timestamp outside long range", exception);
        }

        return new SignedFields(
            selected.get("content-type"),
            client, kid, timestamp, nonce, signature
        );
    }

    public static byte[] canonicalBytes(
            HttpRequest request, SignedFields fields)
            throws GeneralSecurityException {
        if (request == null || fields == null
                || request.bodyBytes() == null
                || request.bodyBytes().length > 1_048_576) {
            throw new IllegalArgumentException("Missing or oversized body");
        }
        // Route/authority fixed in lab to avoid parser ambiguity.
        if (!"POST".equals(request.method())
                || !"/v1/orders".equals(request.rawPath())
                || !"currency=VND".equals(request.rawQuery())
                || !"api.example.test".equals(
                    request.trustedAuthority())) {
            throw new IllegalArgumentException(
                "Unsupported method/URI/authority");
        }

        String bodySha = HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256")
                .digest(request.bodyBytes())
        );

        String canonical = String.join("\n",
            VERSION,
            request.method(),
            request.rawPath(),
            request.rawQuery(),
            "authority:" + request.trustedAuthority(),
            "content-type:" + fields.contentType(),
            "x-client-id:" + fields.clientId(),
            "x-key-id:" + fields.keyId(),
            "x-timestamp:" + fields.timestamp(),
            "x-nonce:" + fields.nonce(),
            bodySha
        );
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] strictDecodeTag(String text) {
        if (text == null || !text.matches("[A-Za-z0-9_-]{43}")) {
            throw new IllegalArgumentException("Malformed Base64url tag");
        }
        final byte[] result;
        try {
            result = Base64.getUrlDecoder().decode(text);
        } catch (IllegalArgumentException error) {
            throw new IllegalArgumentException("Invalid tag encoding", error);
        }
        if (result.length != 32
                || !Base64.getUrlEncoder().withoutPadding()
                    .encodeToString(result).equals(text)) {
            throw new IllegalArgumentException(
                "Noncanonical Base64url tag");
        }
        return result;
    }

    private static byte[] computeMac(
            byte[] secret, byte[] canonicalBytes)
            throws GeneralSecurityException {
        if (secret == null || secret.length < 32) {
            // Credential misconfiguration: system fails closed.
            throw new IllegalStateException("Invalid stored HMAC secret");
        }
        Mac mac = Mac.getInstance(ALGORITHM);
        mac.init(new SecretKeySpec(secret, ALGORITHM));
        return mac.doFinal(canonicalBytes);
    }

    public static Optional<VerifiedPrincipal> verify(
            HttpRequest request,
            CredentialRepository credentials,
            NonceStore nonces,
            long nowEpochSeconds
    ) throws GeneralSecurityException {
        // Adapter translates malformed input into authentication rejection.
        SignedFields fields =
            readSignedFields(request.headerOccurrences());
        byte[] receivedTag = strictDecodeTag(fields.signature());

        // This is only a lookup using user-controlled selectors.
        Optional<Credential> match =
            credentials.find(fields.clientId(), fields.keyId());
        if (match.isEmpty()) return Optional.empty();

        Credential credential = match.get();
        if (!credential.active()
                || !fields.clientId().equals(credential.ownerClientId())
                || !fields.keyId().equals(credential.keyId())
                || !ALGORITHM.equals(credential.algorithm())) {
            return Optional.empty();
        }

        // Key ID in canonicalBytes is the exact ID used for lookup.
        byte[] expected = computeMac(
            credential.secret(), canonicalBytes(request, fields)
        );
        if (!MessageDigest.isEqual(expected, receivedTag)) {
            return Optional.empty();
        }

        long timestamp = Long.parseLong(fields.timestamp());
        if (timestamp < nowEpochSeconds - FRESHNESS_WINDOW
                || timestamp > nowEpochSeconds + FRESHNESS_WINDOW) {
            return Optional.empty();
        }

        // Never claim nonce before MAC; shared store must be atomic.
        if (!nonces.claim(
                credential.ownerClientId(),
                fields.nonce(),
                timestamp + FRESHNESS_WINDOW + 1)) {
            return Optional.empty();
        }

        // Identity comes from the trusted credential record.
        return Optional.of(
            new VerifiedPrincipal(credential.ownerClientId())
        );
    }
}
```

### 7.2. What Does the Code Accomplish and What Are Its Limits?

The code **does** validate field names/values, reject missing/duplicate signed headers, read `keyId` without changing case, look up the exact `(clientId,keyId)` pair, verify owner/algorithm/active status, build canonical bytes, strictly decode the Base64url tag, compute HMAC, and claim the nonce only after MAC verification.

The code **is not** an HTTP parser layer: `HttpRequest.headerOccurrences()` must still preserve every occurrence. If a gateway coalesced duplicates upstream, this Java helper cannot retroactively detect them. Duplicates must be tested or blocked earlier at ingress.

In production, `CredentialRepository` must also check **environment, notBefore, expiresAt, revokedAt**, and cache state; `NonceStore.claim` needs an atomic operation like Redis `SET NX` with an appropriate TTL, or a properly designed database unique constraint/transaction. The example does not implement authorization; the business layer must check scope/action/resource.

`nowEpochSeconds` is time from a trusted server clock (a clock can be injected in tests). `Mac` holds state and should not be shared across threads via a single static instance; the code creates a new instance. `NoSuchAlgorithmException`/`InvalidKeyException` or credential/nonce backend outages must **fail closed**. Never catch exceptions and emit a principal.

The code never logs secrets and never exposes secrets over HTTP; production must manage secret references, key material, and storage access permissions properly. The `Credential` record holding `byte[]` is illustrative only, not a complete secret zeroization/caching design.

### 7.3. Java 17 Golden-Vector Test

The snippet below runs in a **learning/test environment** without needing an HTTP server. It compares the canonical HMAC against the **independently computed expected tag**. The fixed fixture timestamp is not guaranteed to be valid at runtime, so this test skips freshness checks.

```java
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.HexFormat;
import java.util.List;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

byte[] testSecret = HexFormat.of().parseHex(
    "000102030405060708090a0b0c0d0e0f"
  + "101112131415161718191a1b1c1d1e1f"
);

var request = new KeyIdVerifierV1.HttpRequest(
    "POST",
    "/v1/orders",
    "currency=VND",
    "api.example.test",
    List.of(
        new KeyIdVerifierV1.Header("Content-Type", "application/json"),
        new KeyIdVerifierV1.Header("X-Client-Id", "merchant-42"),
        new KeyIdVerifierV1.Header("X-Key-Id", "key-2026-b"),
        new KeyIdVerifierV1.Header("X-Timestamp", "1790000000"),
        new KeyIdVerifierV1.Header("X-Nonce", "Pe7wTh3d93a4M8_n"),
        new KeyIdVerifierV1.Header(
            "X-Signature",
            "ic2DBMlXHq92eutJrsqB9auusoEFCGpjvlsm4S1u89E")
    ),
    "{\"orderId\":\"o-204\",\"amount\":190000}"
        .getBytes(StandardCharsets.UTF_8)
);

var fields = KeyIdVerifierV1.readSignedFields(
    request.headerOccurrences());
byte[] canonical = KeyIdVerifierV1.canonicalBytes(request, fields);

if (canonical.length != 261) {
    throw new AssertionError("Canonical bytes changed");
}

Mac mac = Mac.getInstance("HmacSHA256");
mac.init(new SecretKeySpec(testSecret, "HmacSHA256"));
String tag = Base64.getUrlEncoder().withoutPadding()
    .encodeToString(mac.doFinal(canonical));

if (!tag.equals("ic2DBMlXHq92eutJrsqB9auusoEFCGpjvlsm4S1u89E")) {
    throw new AssertionError("Golden HMAC mismatch");
}
```

**Do not just test `sign()` followed by `verify()` in the same implementation:** both could omit the key ID field and still pass. Golden tests should pin **body digest, canonical UTF-8 bytes, MAC hex, and Base64url tag**, followed by interoperability tests between the client SDK and the verifier.

## 8. End-to-End Flow from Key ID to Principal

```mermaid
flowchart TD
    A["HTTP request over TLS"] --> B{"HTTP parser: syntax/size/duplicates?"}
    B -- "Invalid" --> R["Reject"]
    B -- "Valid" --> C["Read clientId and keyId per contract"]
    C --> D{"Schema valid?"}
    D -- "No" --> R
    D -- "Yes" --> E["Lookup credential (env, clientId, keyId)"]
    E --> F{"Owner, ACTIVE, algorithm valid?"}
    F -- "No" --> R
    F -- "Yes" --> G["Build canonical request containing exact keyId"]
    G --> H["Decode signature, compute HMAC and compare raw tag"]
    H --> I{"MAC matches?"}
    I -- "No" --> R
    I -- "Yes" --> J{"Signed timestamp within window?"}
    J -- "No" --> R
    J -- "Yes" --> K{"Atomic nonce claim succeeds?"}
    K -- "No" --> R
    K -- "Yes" --> L["Verified principal from credential"]
    L --> M{"Authorization by resource/action/scope?"}
    M -- "No" --> X["403 / deny per policy"]
    M -- "Yes" --> N["Idempotency and business execution"]
```

If the HMAC fails, the key ID remains an unverified selector. If the HMAC succeeds but the key is revoked, the request is still rejected. If both HMAC and freshness succeed yet the principal lacks permission to create an order for a third-party account, that is an **authorization** failure, not a key ID reading error.

**The nonce must be claimed after HMAC:** if an attacker could send an arbitrary `X-Nonce` header and have the nonce store record it without knowing the secret, they could cause a DoS against the legitimate client. The nonce store must be shared across instances, claim atomically, and use a TTL covering the timestamp acceptance window.

## 9. Proxies/Gateways and Common Key Identifier Skew Points

A request may traverse client library → load balancer → API gateway → backend. The following mutations must be tested at the right trust boundary:

| Transformation | Risk | Expected Behavior |
| --- | --- | --- |
| `X-Key-Id` header name casing changes | HTTP/2 mandates lowercase names | Still read the exact semantic field name |
| Key ID **value** is lowercased | Might select a different key | Do not normalize value; reject/mismatch |
| Proxy merges two `X-Key-Id` headers | Loses ability to detect duplicates | Reject at ingress before coalescing |
| Proxy injects a default key ID when missing | Chooses secret on behalf of caller | V1 rejects; support only under a new trusted protocol |
| Caller sends `X-Original-Key-Id` | Spoofs key selector origin | Never use in place of `X-Key-Id` |
| Gateway changes `Host` | Authority/tenant mismatch | Verify at public ingress or use trusted original authority |
| Gateway rewrites method/path/query | Different MAC input | Do not mutate after signing or forward a trusted representation |
| HTTP/1.1 → HTTP/2/3 | Different header names/framing | Sign canonical semantic components, not raw framing |
| Client sends `X-Verified-Client: admin` | Principal spoofing | Gateway strips it; backend trusts only verified internal assertion |
| Two verifiers both claim nonce | Legitimate request treated as replay | Single replay owner or distinct internal protocol |
| One replica has not received key revocation | Accepts revoked secret | Cache invalidation and testing across all replicas |

**Preferred verification point:** public ingress **before** any rewrites affecting method, URI, headers, or body. If the verifier sits at a downstream service, the gateway must forward the exact request representation over a source-authenticated channel, never trusting external caller `X-Forwarded-*` or `X-Original-*` headers.

**Do not pass the principal via self-declared headers.** Once the gateway verifies, the backend receives the identity over mTLS/signed internal assertion/security context or a protected channel; external callers must be blocked from reaching the backend directly to bypass HMAC.

## 10. Error Classification and Key Enumeration Prevention

| State | Example | Handling |
| --- | --- | --- |
| Missing key ID | No `X-Key-Id` | Structural/authn rejection |
| Duplicate | Two `X-Key-Id` with different casing | Reject before picking a value |
| Malformed | `key/../secret`, Unicode, SP, CR/LF | Reject before lookup |
| Unknown | ID matches regex but does not exist | Reject authn, do not leak key list |
| Wrong owner | ID belongs to another tenant | Reject; no cross-tenant lookup |
| Revoked/expired | Record is disallowed | Reject across all verifiers |
| Algorithm mismatch | Credential is not `HmacSHA256` | Fail-closed, no fallback |
| Malformed signature | Non-canonical Base64url | Format rejection |
| Invalid HMAC | Tag mismatch | Authn rejection |
| Stale/replayed | Valid tag but stale timestamp/reused nonce | Freshness/replay rejection |
| Missing permission | Valid principal lacks scope | Authorization rejection, usually `403` |
| Backend unavailable | KMS/secret store/nonce store outage | Fail-closed, appropriate service error |

Avoid returning public responses like `Unknown key ID: key-2026-b`, `This key exists but revoked`, or `Key belongs to merchant-73`. These enable **enumeration**. Externally, return a sufficiently uniform authn failure response; internally, record minimal error codes and metrics per policy without logging secrets.

Rate-limit lookups and signature attempts, index on `(environment,clientId,keyId)`, enforce bounded timeouts/caching, and never scan all secrets. `MessageDigest.isEqual` only helps compare raw tags; it does not make the entire HTTP pipeline constant-time or eliminate all timing side channels.

HTTP status codes depend on the API: `400` for very early malformed HTTP input, `401` for missing/invalid authn, `403` when authenticated but lacking permissions. Verification infrastructure outages should return an appropriate service error, **never bypassing HMAC**.

## 11. Hands-on Lab and Test Matrix

Set up two clients, each with an active key and a revoked key, plus a rotation overlap phase. Use a distinct test secret per key. Configure a gateway and backend with a shared nonce store, measuring both the **rejection point** and HTTP results. Never use production secrets.

### 11.1. Header Parsing

| Test | Input | Expected |
| --- | --- | --- |
| P01 | `X-Key-Id: key-2026-b` | Read exact ID, **do not** assign principal yet |
| P02 | `x-key-id`, `X-KEY-ID` | Same case-insensitive field name |
| P03 | Missing `X-Key-Id` | Reject before lookup |
| P04 | Two `X-Key-Id` with different values | Reject duplicate |
| P05 | Two identical `X-Key-Id` | Still reject duplicate |
| P06 | Two names differing in casing | Reject duplicate |
| P07 | Value `KEY-2026-B` | Do not lowercase to `key-2026-b` |
| P08 | Value `key-a,key-b` | Reject per singleton schema |
| P09 | Value contains `/`, `:`, `=`, or SP | Reject |
| P10 | Value contains Unicode NBSP or CRLF | Parser/validator rejects |
| P11 | 65-char, empty, or null value | Reject |
| P12 | Syntactic OWS in raw HTTP/1.1 | Adapter parses to unified semantic value |
| P13 | `kid` in query when header is missing | V1 rejects, no fallback |
| P14 | Client sends `X-Original-Key-Id` | Not trusted as key selector |

### 11.2. Credential Lookup and Rotation

| Test | Input | Expected |
| --- | --- | --- |
| K01 | Active key matching owner/namespace | Find **exactly one** credential |
| K02 | Non-existent key ID | Authn rejection without revealing existence |
| K03 | Key ID belonging to another client | Reject, no cross-tenant secret selection |
| K04 | Two tenants sharing the same key ID string | No secret mix-up |
| K05 | Revoked key with valid raw HMAC | Reject on all verifiers |
| K06 | Expired key or before notBefore | Reject per policy |
| K07 | Old active key during valid migration | Accept exact old key ID if policy permits |
| K08 | New active key | Accept exact new secret |
| K09 | Request declares key B but signs with secret A | Reject, no try-all |
| K10 | Credential algorithm field violates policy | Fail-closed |
| K11 | Credential store/KMS unavailable | Do not issue principal |
| K12 | One replica cache still `ACTIVE` after revocation | Integration test catches revocation lag |
| K13 | Flooding regex-valid random IDs | Rate limiting and indexing protect lookup |
| K14 | Null/weak secret record | Internal config error, no bypass |

### 11.3. MAC, Replay, and Authorization

| Test | Scenario | Expected |
| --- | --- | --- |
| H01 | Golden fixture in Section 6 | 11 lines, 261 UTF-8 bytes |
| H02 | Exact body hash | `568dabde...9e14a1` |
| H03 | Test secret `00..1f` | Raw HMAC `89cd8304...6ef3d1` |
| H04 | Unpadded Base64url | `ic2DBMlXHq92eutJrsqB9auusoEFCGpjvlsm4S1u89E` |
| H05 | Change `X-Key-Id` while keeping tag | Different lookup or MAC mismatch |
| H06 | Change `X-Client-Id` while keeping tag | Do not assign fake principal |
| H07 | Change method/path/query/body keeping tag | Route rejection or MAC mismatch |
| H08 | Malformed, padded, or duplicate signature | Reject |
| H09 | Stale timestamp despite valid MAC | Freshness rejection |
| H10 | Exact request replay | Nonce already used, reject |
| H11 | Two replicas claiming same nonce | At most one claim succeeds |
| H12 | Nonce store unavailable | Fail-closed |
| H13 | Revoked key with valid MAC | Reject |
| H14 | Valid HMAC but missing `orders:create` | Authn pass, authz `403` |
| H15 | Valid HMAC but different resource owner | Authz reject |
| H16 | Caller asserts `X-Verified-Client: admin` | Never grant admin |
| H17 | JCA provider lacks algorithm support | Fail-closed |
| H18 | Gateway rewrites authority/path | MAC mismatch or verify at right boundary |
| H19 | Backend parser reads different key ID than verifier | Test detects consistency gap |
| H20 | Secret/signature leaked in logs | Redaction/test catches leak |

### 11.4. Property-Based and Interoperability

- Randomly varying **header name casing** must preserve the same semantic key ID when only one occurrence exists.
- Varying **key ID value casing** must be treated as a distinct ID; never merge automatically.
- Duplicates under any casing variation must be rejected before lookup.
- Any ID violating the regex/bounds must be rejected before KMS/secret lookup.
- Credentials in another tenant must never be selected for a request declaring the current client.
- Any `REVOKED` key must be rejected even if the MAC computes cleanly under the old secret.
- Golden vectors should run on the Java SDK and clients in other languages, comparing **canonical bytes and HMAC**, not merely calling sign/verify within the same class.

## 12. Real-World Scenarios with Solutions

### A. "Looking Up the Key ID Means Logged In"

The server receives `X-Client-Id: merchant-42` and `X-Key-Id: key-2026-b`, finds a record, and immediately issues a principal.

**Analysis:** This is an **authentication bypass**. An ID is selector data anyone can send. You must verify key state and confirm the **HMAC actually matches** the canonical request before assigning a verified principal.

### B. Two Clients Use the Same Key Name

Two tenants both provision `key-main`. The service only calls `findByKeyId("key-main")` and occasionally uses the other tenant's secret.

**Analysis:** Scope lookups strictly by `(environment,clientId,keyId)`, verify credential ownership, and bind both client ID and key ID in the MAC input. Never try keys until a tag matches.

### C. Gateway Selects Key A While Backend Selects Key B

A request has `X-Key-Id: key-a` and `x-key-id: key-b`. The gateway takes the first value while the backend takes the last value.

**Analysis:** These are duplicates of the same case-insensitive field name. Reject at ingress **before coalescing**; the backend must never reinterpret an identity already verified by the verifier.

### D. "If Rotation Fails, Just Try Both Old and New Secrets"

The client declares `key-2026-b` but signs with old secret A. The team wants the server to verify against A and B sequentially.

**Analysis:** No. The key ID identifies a single candidate credential. Fix the SDK/key provisioning and migration rollout rather than adding an ambiguous fallback that is hard to audit and increases downgrade risk.

### E. Old Secret Compromised Yet MAC Still Matches

Key A was revoked, and an attacker holding secret A sends a new request with a fresh timestamp/nonce and a valid HMAC.

**Analysis:** Nonces cannot rescue a key compromise. Check `REVOKED` status across all verifiers before accepting; issue a new secret, revoke the old key, and audit past activity.

### F. Valid Key and HMAC Yet Over-Privileged Request

`merchant-42` uses a valid key to place an order against `merchant-73`'s account.

**Analysis:** This is **authorization**. Authentication only proves possession of `merchant-42`'s shared secret; the service must still check scope, owner/resource, and action, denying when unauthorized.

## 13. Key Identifier Reading Implementation Checklist

- [ ] Have **one official source of key ID** per protocol version; never fall back to forwarded headers, cookies, or query params.
- [ ] Header parser validates syntax/size and preserves all **field occurrences** to catch case-insensitive duplicates before merging.
- [ ] `X-Client-Id`, `X-Key-Id`, and `X-Signature` each appear once, with values conforming to an explicit ASCII schema.
- [ ] Distinguish syntactic OWS in the HTTP parser from semantic value; **never lowercase the key ID value**, and never trim CR/LF to let it pass.
- [ ] Treat key ID purely as non-secret metadata, **never as a shared secret**, role, algorithm, or file path.
- [ ] Look up strictly by `(environment,clientId,keyId)`, verifying owner, algorithm, status, validity window, and revocation.
- [ ] Include key ID and client ID **inside the canonical HMAC input** alongside method, URI/query, signed headers, and body digest.
- [ ] Strictly decode the 32-byte Base64url signature and compare raw HMAC tags using `MessageDigest.isEqual`.
- [ ] Never scan/try-all secrets when key ID fails; apply rate limits, cache/indexing, and avoid key enumeration responses.
- [ ] Ensure secrets have sufficient entropy and live in a secret manager; rotations have clear windows and revocations propagate to every replica.
- [ ] Timestamp/nonce are signed; verify freshness and claim nonce **atomically after valid MAC**.
- [ ] Test gateways/proxies/HTTP versions for duplicates, casing, Host rewrites, identity spoofing, and direct-backend bypass.
- [ ] Emit verified principal only after authn; perform **separate authorization** by principal, scope, action, and resource.
- [ ] Fail-closed whenever KMS, JCA provider, credential store, or nonce store is unavailable.
- [ ] Maintain independent tests covering golden canonical bytes/HMAC, cross-tenant lookup, key rotation/revocation, and nonce races.

**Conclusion:** *Reading the key identifier* is the step of **selecting a candidate credential for verification**, not proof of authentication. A secure verifier must **read exactly one ID, validate and look up the key for the right client/environment, bind the ID into the canonical HMAC request, compare raw MAC bytes, and check state/replay** before creating a principal from the trusted credential. Permissions on resources and actions must still be enforced separately in the authorization step.
