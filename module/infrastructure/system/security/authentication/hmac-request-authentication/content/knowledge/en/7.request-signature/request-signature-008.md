# Signature Metadata

In HMAC HTTP request authentication, **signature metadata** is the set of accompanying fields on a request that tell the server **which contract the signature was created under, which credential was used, and whether it remains valid in time**. Fields such as `keyId`, protocol version, algorithm, timestamp, nonce, signed header scope, and signature are typically placed in HTTP headers or a well-defined authentication structure.

However, the presence of metadata **does not prove the request is authenticated**. A sender can claim any `keyId`, timestamp, or algorithm name. The server may trust those claims only after **validating structure, looking up a trusted key, reconstructing the canonical request, and verifying HMAC**, followed by freshness/replay and authorization checks.

This lesson belongs to the **Request signature** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The content focuses on designing, transporting, normalizing, and validating signature metadata in a client–server model using a shared secret. The signing contract may cover HTTP method, URI, headers, or body; examples below use HMAC-SHA256 and a concrete metadata layout to clarify the entire flow.

> **Principle:** Signature metadata is caller-supplied data used by the server to **verify** a request. Metadata must be cryptographically bound to the canonical request and checked against **server-managed** policies. Never treat caller-asserted metadata as identity or permissions prior to verification.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **signature metadata** from **signature**, **shared secret**, **canonical request**, and authenticated **principal**.
2. Explain the roles of `keyId`, `signature version`, `algorithm`, `created`, `expires`, `nonce`, `signed headers`, `audience`, and `body digest`.
3. Build a metadata transport contract explicit enough for different HTTP clients/frameworks to produce identical results.
4. Identify which metadata fields must enter the signed string, which are server-derived, and why the signature value itself cannot normally be signed.
5. Design the sequence for parsing, key checks, HMAC computation, timestamp/nonce, key rotation, and authorization.
6. Test metadata when requests pass through proxies/gateways, undergo header modifications, contain duplicate headers, switch algorithms, or are replayed.
7. Write Java code that strictly verifies structured metadata and construct a positive/negative test matrix.

## 2. What Is Signature Metadata?

At the HTTP level, a signed request can be viewed in three logical parts:

~~~text
HTTP request
  ├─ Request data
  │    method, URI, query, business headers, raw body
  ├─ Signature metadata
  │    version, keyId, algorithm policy, created/expires, nonce,
  │    signedHeaders/audience if used by contract
  └─ Signature value
       HMAC-SHA256(secret, canonicalRequestBytes)
~~~

**Request data** specifies the action the server is asked to perform. **Metadata** selects the right contract, credential, and freshness checks. **Signature value** is the cryptographic result computed by the client.

A metadata field can serve two roles:

- **Verification control input**, such as `keyId` used to locate the secret.
- **Content protected by the signature**, such as timestamp, nonce, key ID, and version whenever altering them changes protocol semantics.

This is not contradictory: the server must read certain fields *before* it can verify the signature, yet must treat the read values as **untrusted** until HMAC matches and all other checks pass.

### 2.1. Distinguishing key concepts

| Concept | Nature | Role |
| --- | --- | --- |
| `keyId` | Credential identifier, usually non-secret | Selects the key record and secret for verification |
| Shared secret | Secret key shared between client and verifier | Cryptographic input to HMAC |
| Canonical request | Normalized byte sequence from request and defined metadata | Content protected by HMAC |
| Signature | HMAC tag computed from secret and canonical bytes | Recomputed and compared by receiver |
| Authenticated principal | Trusted identity created by server after successful authentication | Input to authorization |
| Authorization policy | Permissions by principal, action, resource, tenant | Decides whether business logic executes |
| Replay state | Record of previously accepted nonces/requests | Detects replayed old requests |

A syntactically valid `keyId`, or a key record found in the database, **does not equal** a request with a valid signature.

## 3. Common Signature Metadata Fields

| Logical field | Example | Purpose | Security notes |
| --- | --- | --- | --- |
| **Protocol/signature version** | `v1` | Selects canonicalization version and message format | Must be bound into signature; server permits allowed versions only |
| **Key identifier** | `partner-a-k3` | Selects secret and principal mapping on server | Not a secret; exact-match lookup, validate status/intended audience |
| **Algorithm** | `hmac-sha256` | Indicates algorithm supported per contract | Never let client pick arbitrary algorithms or `none` |
| **Created timestamp** | `1790000000` | Bounds request age and aids anti-replay | Specify Unix seconds vs. milliseconds; must be signed |
| **Expiration** | `1790000300` | Explicit expiry deadline of the signature | Must be signed; cap maximum lifetime server-side |
| **Request nonce** | `6bfb21974a08417199273b09ca49a3ec` | Identifies each fresh request | Must be signed; shared store prevents duplicates atomically |
| **Signed headers / components** | `content-type;x-key-id;...` | Declares which HTTP parts are covered | Server must enforce mandatory fields; disallow dropping critical fields |
| **Audience / service identifier** | `orders-api` | Binds request to intended receiving service | Must be signed or bound via trusted contract/key record |
| **Content digest** | `SHA-256(rawBody)` | Binds large bodies into canonical request | Digest alone is unkeyed; secure only inside HMAC |
| **Signature value** | `Base64URL(HMAC bytes)` | Value compared against server-computed tag | Not a long-term secret; exclude this value from signed string |

Not every HMAC protocol uses all fields above. **The exact field set must be fixed by contract**; you cannot mix metadata from two signing styles and expect both sides to verify identically.

### 3.1. Fixed metadata vs. optional metadata

A simple protocol can **fix the algorithm, encoding, and signed components list** inside version `v1`, avoiding sending all three per request. A more flexible protocol may pass `algorithm` or `signedHeaders`, yet **the server must still validate them against an allowlist and a mandatory set**.

For example, letting the caller send:

~~~http
X-Signed-Headers: x-key-id;x-signature-created
~~~

and consequently omitting method, path, or body from the signature is dangerous if omitted fields affect the handler. Metadata is meaningful only when backed by **a minimum verification policy that the client cannot downgrade**.

## 4. A Complete Signature Metadata Contract

To avoid vague examples, this lesson picks **one illustrative contract** with the following decisions:

- Signature protocol: `HMAC-HTTP-V1`.
- Algorithm: **HMAC-SHA256**, fixed in the contract and server-side key record.
- Signature: **32 bytes**, encoded as **unpadded** Base64URL into **43 characters**.
- `created` and `expires`: Unix time integers **in seconds**, ASCII decimal with no leading zeros.
- `nonce`: 16 random bytes, encoded as **32 lowercase hex characters**; unique within credential scope and acceptance window.
- `keyId`: exact ASCII identifier with a defined format.
- Body digest: **SHA-256 of exact raw body bytes**, written as **64 lowercase hex characters**.
- Audience: a stable server-configured service ID `orders-api`.
- Canonical text: UTF-8, lines joined with **LF**, **no trailing LF**.
- Signed fields: method, canonical path, canonical query, audience, content type, key ID, version, created, expires, nonce, and body digest.
- Key status, validity window, permissions, and audience of the credential are looked up from a server-managed key registry.

These choices are **this lesson's illustrative contract**, not a universal default for every HTTP HMAC system.

### 4.1. Illustrative request

~~~http
POST /v1/orders?currency=VND&sku=A%2BB HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Signature-Version: v1
X-Key-Id: partner-a-k3
X-Signature-Created: 1790000000
X-Signature-Expires: 1790000300
X-Signature-Nonce: 6bfb21974a08417199273b09ca49a3ec
X-Signature: <43-character-base64url-tag>

{"sku":"A+B","quantity":2}
~~~

`<43-character-base64url-tag>` is a placeholder; only a client holding the secret can compute the real tag. Timestamps are for illustration only; **do not use this request as live authentication data**.

In this example, the client sends neither `X-Signature-Algorithm` nor `X-Signed-Headers`. Both algorithm and signed component list are **fixed by v1**, eliminating an option easily abused to weaken security.

### 4.2. Signed canonical request

Assuming path/query and `Content-Type` are normalized strictly per contract, the corresponding canonical text is:

~~~text
HMAC-HTTP-V1
POST
/v1/orders
currency=VND&sku=A%2BB
audience:orders-api
content-type:application/json
x-key-id:partner-a-k3
x-signature-version:v1
x-signature-created:1790000000
x-signature-expires:1790000300
x-signature-nonce:6bfb21974a08417199273b09ca49a3ec
body-sha256:<64-lowercase-hex-characters>
~~~

`<64-lowercase-hex-characters>` must be replaced with the actual SHA-256 of the UTF-8 bytes in the example body. The canonical string has **12 lines** and **no trailing newline**. When a contract allows duplicate query names or multi-valued headers, resolution rules must be explicitly defined; never assume all HTTP libraries handle them alike.

Client side computes:

~~~text
rawBodyBytes     = exact bytes used as HTTP body
bodyDigest       = SHA-256(rawBodyBytes)
canonicalBytes   = UTF8(canonicalText)
tagBytes         = HMAC-SHA256(K_mac, canonicalBytes)
signatureHeader  = Base64UrlWithoutPadding(tagBytes)
~~~

Server side must reconstruct **those exact same bytes** from the request received at the chosen verification boundary.

### 4.3. Why must metadata appear in the canonical request?

Suppose an attacker modifies `X-Signature-Expires` to extend validity, or alters `X-Key-Id` to switch to another credential, while keeping `X-Signature` unchanged. Because those fields are signed, canonical bytes change, so HMAC no longer matches.

Likewise, altering `X-Signature-Nonce` to evade the replay store invalidates the tag. If the server permits changing nonce or timestamp **without changing HMAC-protected data**, the anti-replay layer can be bypassed.

**Note the distinction:** `X-Signature` is **compared**, yet normally **not placed inside the canonical text that produces it**, as that creates a circular dependency. All other metadata affecting authentication semantics should be signed. Principal identity and permissions are still drawn from the server-side registry, never from caller-claimed values.

## 5. Version and Algorithm: Preventing Protocol Confusion

### 5.1. What is signature version used for?

An `X-Signature-Version: v1` field should define a sufficiently comprehensive rule set:

1. MAC algorithm and signature encoding format.
2. Mandatory field set included in the canonical request.
3. Field ordering, delimiters, UTF-8, and empty-string handling.
4. Rules for URI, percent-encoding, duplicate queries, duplicate headers, and whitespace.
5. Timestamp, nonce, body digest, and expiration formats.
6. How audience is selected and how credentials bind to verifier policy.

Thus, bumping a version is not merely renaming a header. If `v2` changes URL signing or body digests, client and verifier must upgrade together and test compatibility.

### 5.2. Who chooses the algorithm?

**The server must retain authority over which algorithms are accepted for a credential and version.** A self-asserted header such as:

~~~http
X-Signature-Algorithm: none
~~~

cannot serve as grounds to skip verification. Even if a client sends `hmac-sha1` or a syntactically valid weaker choice, the server must check policy and reject it if unapproved.

If a contract chooses to transmit algorithm metadata, it must **sign that algorithm value** and verify it matches the algorithm configured in the key registry. Still, "signed algorithm" alone is insufficient: someone holding a secret could sign a weaker value, so the server must never automatically accept whatever algorithm the caller picks.

### 5.3. Never guess the algorithm from signature length

HMAC-SHA256 has a full 32-byte tag and HMAC-SHA384 has 48 bytes, yet you should never write:

~~~text
if signatureLength == 32:
    algorithm = HmacSHA256
else if signatureLength == 48:
    algorithm = HmacSHA384
~~~

That conflates "contract selection" with "tag verification," making policy hard to enforce. Proper flow: **version + server-side key record → allowed algorithm → expected tag length/encoding → verify**.

### 5.4. Signed headers is a policy

If a protocol transmits a `signedHeaders` list, each header name must be normalized and the list must have a unique ordering/format. At minimum, the server must enforce policy-defined **mandatory signed components**, disallowing omission of method/path/body digest or freshness metadata.

A safer, easier-to-test approach is **fixing the list in v1**, disallowing per-request caller adjustments. When adding a critical business header, design a protocol version change rather than silently adding a field that clients are not yet signing.

## 6. Key ID Is Lookup Metadata, Not an Authenticated Identity

`X-Key-Id` helps the server pick the secret to recompute HMAC:

~~~mermaid
flowchart LR
    R[Request metadata] --> I[Read keyId]
    I --> K[(Key registry)]
    K --> M[Key record: secretRef, status, principal, audience]
    M --> V[Verify HMAC and freshness]
    V --> P[Trusted principal]
    P --> A[Authorization]
~~~

An example key record:

~~~yaml
keyId: partner-a-k3
principalId: partner-a-service
audience: orders-api
algorithm: HmacSHA256
secretRef: secrets/orders/partner-a/k3
status: ACTIVE
notBefore: "2026-09-01T00:00:00Z"
acceptUntil: "2027-01-01T00:00:00Z"
scope:
  - orders:create
~~~

This represents **server-side** metadata, not data sent directly by the client. `secretRef` references a secret manager rather than containing the real secret.

Correct workflow:

1. Read `keyId` and check syntax/length; allow **a single value only**.
2. Exact-match lookup in the registry within a server-defined namespace.
3. Verify the key record is active, unrevoked, and matches algorithm/version and audience.
4. Retrieve the corresponding secret from a trusted source to compute HMAC.
5. Only when HMAC and freshness/replay pass, create a principal from the key record's `principalId`.
6. Authorize action/resource/tenant against server-side policy.

Never derive a principal from a prefix like `partner-a-` in the key ID, or from caller-supplied headers like `X-User-Id`/`X-Tenant-Id`. A client holding a valid secret may deliberately sign an unauthorized request; a valid MAC does not grant permissions.

## 7. Timestamp, Expiration, and Nonce: Anti-Replay Metadata

HMAC verifies message integrity, yet **a signed request can still be replayed intact**. Signature metadata commonly provides `created`, `expires`, and `nonce` so the server can enforce a separate anti-replay layer.

### 7.1. How are created/expires checked?

Suppose the v1 contract specifies:

~~~text
created = Unix seconds, unsigned decimal integer
expires = Unix seconds, unsigned decimal integer
maxLifetime = 300 seconds
maxFutureSkew = 30 seconds
~~~

The server can require:

~~~text
created <= expires
expires - created <= maxLifetime
created <= serverNow + maxFutureSkew
serverNow <= expires
~~~

Use integer arithmetic avoiding overflow and define explicit boundary behavior. If the contract disallows zero duration, require `created < expires`. The system must check **credential** validity lifetime independently of **request** lifetime: a signature within its 5-minute window is still rejected if the key has been revoked.

For example, if `created` is sent in **milliseconds** while the server expects **seconds**, requests may fail en masse. The contract must specify unit, timezone (Unix epoch is UTC), decimal format, and clock skew policy.

### 7.2. Having a timestamp does not mean replay is prevented

An attacker can resend the request verbatim within the 5-minute window. Signature, created, and expires remain valid. `X-Signature-Nonce` must be recorded safely by the server:

~~~text
replayKey = "hmac:" + audience + ":" + keyId + ":" + nonce

putIfAbsent(replayKey, acceptedUntil)   // atomic
  -> new:  continue processing
  -> seen: reject replay
~~~

**Important conditions:**

- Client generates the nonce with a CSPRNG, e.g., 128 random bits hex-encoded.
- Nonce resides in the canonical request and is protected by HMAC.
- Store must be **shared across verifier instances**, supporting atomic insert-if-absent. Separate read-then-write is vulnerable to race conditions.
- TTL must cover **the entire window during which the request could still be accepted**. With `expires`, compute retention up to the acceptance deadline plus appropriate clock margin; never evict nonces while requests remain valid.
- Never write nonces to the store **before verifying HMAC**, preventing attackers from filling/polluting the store with forged signatures.
- When the replay store loses connectivity, sensitive APIs must enforce a **fail-closed** policy or safely designed alternative, never silently passing all nonces.

### 7.3. Nonce and idempotency solve two different problems

Suppose a client sends `POST /payments`, hits a timeout, and retries:

- Resending **the exact same signed request**: duplicate nonce, replay gate must reject the second copy.
- Creating **a new request with a fresh timestamp/nonce/signature**, yet the same payment command: both can pass the HMAC layer.

Therefore, payment/order transactions require an additional **idempotency key or event ID** bound to the request/principal, paired with durable business-state tracking to prevent duplicate execution. Nonce blocks **replay of a signed request**; idempotency blocks **duplicate business side effects**.

## 8. Signed Headers and Body Digest: Metadata on Protected Scope

### 8.1. You cannot sign "an arbitrary subset" and expect whole-request protection

Suppose the server signs **only the body**:

~~~text
HMAC(secret, SHA256(body))
~~~

If method and path are unsigned, an attacker can keep body/signature and change `POST /v1/orders` to another endpoint that the handler interprets differently. Thus, fields deciding **destination and action** must be protected.

Important parts include:

- HTTP method and target URI.
- Query parameters affecting target, tenant, or business parameters.
- `Content-Type` header if parsing varies by MIME type.
- Key ID, signature version, created/expires, nonce, and audience.
- Body digest of the **exact raw bytes** processed by the handler, or a protocol-defined canonical representation.
- Permission-affecting headers such as tenant, idempotency, delegated user, or routing; preferably derive principal server-side when possible.

### 8.2. Body digest is not a MAC

~~~text
bodyDigest = SHA-256(rawBodyBytes)
mac = HMAC-SHA256(secret, canonicalTextWithBodyDigest)
~~~

An attacker can compute a new SHA-256 for a tampered body themselves. A digest provides keyed integrity only when **placed inside the HMAC-signed canonical request**.

If the body is JSON, these representations convey identical data yet have different bytes:

~~~json
{"sku":"A+B","quantity":2}
~~~

~~~json
{"quantity":2,"sku":"A+B"}
~~~

Therefore, when signing a raw body digest, the client must send the **exact body bytes that were hashed** and the verifier must hash the corresponding bytes at the verification point. Avoid parsing and re-serializing JSON before checking unless the protocol defines a dedicated canonical JSON standard implemented identically on both sides.

### 8.3. Duplicate, missing, or whitespace-altered headers

HTTP header names are case-insensitive, yet frameworks/proxies may handle duplicate values differently. For example:

~~~http
X-Key-Id: partner-a-k3
X-Key-Id: partner-b-k7
~~~

If the verifier picks the first value while routing or principal middleware picks the last, a **parser differential** arises. The simple approach is a contract requiring a single unique value, rejecting duplicate headers and ambiguous representations. Never assume `request.getHeader(name)` catches every duplicate case.

Likewise, `X-Signature-Created` containing both `1790000000` and `1790000300` must be rejected. Never parse "whichever value works" or silently trim/merge if not specified by contract.

## 9. Java 17: Validating Metadata and HMAC-SHA256

For implementation, **separate metadata parsing**, **request canonicalization**, **HMAC verification**, and **authorization** into steps with clear contracts. The example below uses Java JCA to verify a simple `v1` protocol like Section 4.

### 9.1. Reading exactly one header value

The example interface requires the outer HTTP adapter to return **all values** of a header sharing the same name. The adapter must itself detect requests containing mixed-case duplicate names, proxy-merged headers, control characters, or malformed encodings.

~~~java
import java.util.List;

public interface HeaderValues {
    // name is lowercase; adapter must return all values for this header.
    List<String> values(String lowercaseName);
}

public final class SignatureHeaderReader {
    private SignatureHeaderReader() {}

    public static String exactlyOne(
            HeaderValues headers, String lowercaseName) {
        List<String> values = headers.values(lowercaseName);

        if (values == null || values.size() != 1) {
            throw new IllegalArgumentException("Invalid signature metadata");
        }

        String value = values.get(0);
        if (value == null || value.isEmpty()
                || value.indexOf('\r') >= 0 || value.indexOf('\n') >= 0) {
            throw new IllegalArgumentException("Invalid signature metadata");
        }

        return value;
    }
}
~~~

This is an **adapter contract**, not complete wire HTTP parsing. Gateway and backend must enforce identical duplicate-header rules and reject merged values with unclear boundaries. Each field must also be validated against its **own format**, not merely non-emptiness.

### 9.2. Parsing fixed-format metadata

The code below fixes version and syntax for `keyId`, `created/expires`, `nonce`, and signature. It does not look up secrets or read real-time clocks; the caller is responsible for freshness and key registry checks.

~~~java
import java.util.regex.Pattern;

public record SignatureMetadata(
        String version,
        String keyId,
        long created,
        long expires,
        String nonce,
        String signature) {

    private static final Pattern KEY_ID =
            Pattern.compile("[A-Za-z0-9_-]{8,80}");
    private static final Pattern EPOCH =
            Pattern.compile("(0|[1-9][0-9]{0,18})");
    private static final Pattern NONCE =
            Pattern.compile("[0-9a-f]{32}");
    private static final Pattern SIGNATURE =
            Pattern.compile("[A-Za-z0-9_-]{43}");

    public static SignatureMetadata parse(HeaderValues headers) {
        String version = SignatureHeaderReader.exactlyOne(
                headers, "x-signature-version");
        String keyId = SignatureHeaderReader.exactlyOne(
                headers, "x-key-id");
        String created = SignatureHeaderReader.exactlyOne(
                headers, "x-signature-created");
        String expires = SignatureHeaderReader.exactlyOne(
                headers, "x-signature-expires");
        String nonce = SignatureHeaderReader.exactlyOne(
                headers, "x-signature-nonce");
        String signature = SignatureHeaderReader.exactlyOne(
                headers, "x-signature");

        if (!"v1".equals(version)
                || !KEY_ID.matcher(keyId).matches()
                || !EPOCH.matcher(created).matches()
                || !EPOCH.matcher(expires).matches()
                || !NONCE.matcher(nonce).matches()
                || !SIGNATURE.matcher(signature).matches()) {
            throw new IllegalArgumentException("Invalid signature metadata");
        }

        try {
            return new SignatureMetadata(
                    version, keyId,
                    Long.parseLong(created),
                    Long.parseLong(expires),
                    nonce, signature);
        } catch (NumberFormatException invalidTimestamp) {
            throw new IllegalArgumentException(
                    "Invalid signature metadata", invalidTimestamp);
        }
    }
}
~~~

The convention here requires a **lowercase hex nonce** and an unpadded Base64URL signature. For different signature formats, update the version/contract and test suite; never loosen the parser arbitrarily once in production.

### 9.3. Checking time windows and verifying the tag

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

public final class SignatureV1Crypto {
    private SignatureV1Crypto() {}

    public static boolean validTimeWindow(
            SignatureMetadata meta,
            long serverNowSeconds,
            long maxLifetimeSeconds,
            long maxFutureSkewSeconds) {
        long created = meta.created();
        long expires = meta.expires();

        // Restrict Unix seconds to non-negative domain and check subtraction safely.
        if (created < 0 || expires < created
                || maxLifetimeSeconds < 1 || maxFutureSkewSeconds < 0) {
            return false;
        }
        if (expires - created > maxLifetimeSeconds) {
            return false;
        }

        // Rewritten to avoid overflow from adding now + skew.
        if (created > serverNowSeconds
                && created - serverNowSeconds > maxFutureSkewSeconds) {
            return false;
        }

        return serverNowSeconds <= expires;
    }

    public static String sha256BodyHex(byte[] rawBody)
            throws GeneralSecurityException {
        byte[] hash = MessageDigest.getInstance("SHA-256")
                .digest(rawBody);
        return HexFormat.of().formatHex(hash);
    }

    // method/path/query/contentType are already canonicalized per contract.
    // They must not contain LF or CR and must have consistent encoding.
    public static byte[] canonicalBytes(
            SignatureMetadata meta,
            String method,
            String canonicalPath,
            String canonicalQuery,
            String contentType,
            byte[] rawBody) throws GeneralSecurityException {

        String canonical = String.join("\n",
                "HMAC-HTTP-V1",
                method,
                canonicalPath,
                canonicalQuery,
                "audience:orders-api",
                "content-type:" + contentType,
                "x-key-id:" + meta.keyId(),
                "x-signature-version:" + meta.version(),
                "x-signature-created:" + meta.created(),
                "x-signature-expires:" + meta.expires(),
                "x-signature-nonce:" + meta.nonce(),
                "body-sha256:" + sha256BodyHex(rawBody));

        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    public static boolean verifyTag(
            SecretKey hmacKey, byte[] canonicalBytes, String presented)
            throws GeneralSecurityException {

        // 43-char format already validated in metadata parsing step.
        byte[] supplied;
        try {
            supplied = Base64.getUrlDecoder().decode(presented);
        } catch (IllegalArgumentException malformed) {
            return false;
        }

        if (supplied.length != 32
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(supplied).equals(presented)) {
            return false;
        }

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(hmacKey);
        byte[] expected = mac.doFinal(canonicalBytes);

        return MessageDigest.isEqual(expected, supplied);
    }
}
~~~

**Limitations of the Java example:**

- `canonicalBytes` accepts path/query/content type **already normalized by another layer** per signed rules. Those input parameters **must not contain CR/LF**; method and path/query must be validated by a trusted parser.
- `validTimeWindow` illustrates expiry logic in the practical timestamp range. Production systems must enforce supported timestamp bounds, clock sync, time skew policy, and overflow-safe arithmetic if timestamps near `long` limits are allowed. You must also check **key** expiration.
- `verifyTag` only verifies the MAC. It **does not** look up key records, prevent replay, create principals, or check permissions.
- Although the signature is public request data, an attacker can use it for replay; do not automatically log full signatures, nonces, or sensitive requests.
- Exceptions/responses must map to uniform authentication errors; do not return detailed hints about secrets or key ID status externally.

### 9.4. Server integration flow

~~~text
1. Validate request size, method, URI, and header structure
2. Read exactly one set of signature metadata and validate format
3. Map keyId -> key record (secret, principal, status, audience, algorithm)
4. Verify key is valid and contract v1 is permitted for the credential
5. Validate created/expires against server clock and policy
6. Canonicalize the exact method/path/query/headers/body bytes signed by client
7. Compute HMAC-SHA256 and compare against received signature
8. Atomically insert (audience, keyId, nonce) if absent
9. Create trusted principal from key record
10. Authorize principal for action/resource/tenant
11. Enforce idempotency and business validation before execution
~~~

Depending on the system, some preliminary checks may occur before buffering large bodies; however, **never execute business side effects** before full authentication and authorization succeed.

## 10. Metadata During Key Rotation

A client commonly holds **multiple credential versions** during key transition:

~~~text
clientId: partner-a
principalId: partner-a-service

keyId: partner-a-k2  -> secret v2, RETIRING
keyId: partner-a-k3  -> secret v3, ACTIVE
~~~

`X-Key-Id` is the metadata helping the verifier pick **exactly one record**. The process typically consists of:

1. Issue a new `keyId`, new secret, and record with the approved principal/audience.
2. Distribute the secret securely to the client; deploy the new record to all verifiers.
3. Client switches to sending `X-Key-Id: partner-a-k3` and signing with secret v3.
4. Server accepts k2/k3 during a bounded overlap window per each key's status; monitor key ID usage rates.
5. Past the transition window, revoke k2 and invalidate caches across all nodes.
6. On suspected secret compromise, prioritize immediate revocation per incident response; do not maintain a normal overlap window.

**An important change:** If the key ID is updated while the signature is still computed from the old secret, the verifier must reject it. During rotation, **new metadata must be signed with the new canonical request**.

Never rotate secrets under the same `keyId` and ask the server to "try both keys until HMAC matches." That obscures credentials, reduces traceability, and causes cache synchronization bugs.

### 10.1. Key revocation and signature expiration

Do not confuse two distinct expirations:

- `X-Signature-Expires`: a specific request expires.
- `keyRecord.acceptUntil` or status `REVOKED`: the signing credential itself is time-bounded or revoked.

Even if `X-Signature-Expires` has not passed, a request signed by a revoked key **must be rejected per revocation policy**. Key record caches need proper invalidation/TTL, otherwise verifiers may continue accepting retired keys.

## 11. Proxy/Gateway: Metadata Can Be Transformed

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant V as HMAC Verifier
    participant N as Nonce Store
    participant A as Authorization

    C->>G: HTTPS + signature metadata + raw body
    Note over G: May terminate TLS / rewrite request
    G->>V: Forward per contract
    V->>V: Parse metadata, key lookup, canonicalize
    V->>V: Verify signature and freshness
    V->>N: Atomic putIfAbsent(keyId, nonce)
    N-->>V: Fresh or duplicate nonce
    V->>A: Trusted principal + request
    A-->>V: Allow / deny
    V-->>C: HTTP response
~~~

Special scenarios:

| Scenario | Impact on signature metadata | Mitigation |
| --- | --- | --- |
| Gateway drops `X-Key-Id` | Verifier cannot pick the secret | Configure header forwarding and run integration tests |
| Gateway alters `X-Signature-Created` | HMAC fails or freshness interpreted differently | Never alter signed metadata; reject ambiguous headers |
| Gateway merges duplicate headers | Two sides may read different key IDs/nonces | Reject duplicates right at the trusted HTTP boundary |
| Gateway rewrites path/query | Server canonical bytes differ from client | Lock verification point and URI contract; test end-to-end |
| Gateway parses/serializes body | Body hash changes despite equivalent JSON | Sign and verify exact raw bytes or a defined canonical JSON standard |
| Gateway changes `Host` | Internal destination differs from external authority | Bind stable audience or policy-governed authority |
| Gateway retries request | Same nonce may be replayed | Shared replay store; separate business idempotency |
| Gateway forwards principal header | Backend may mistakenly trust caller-claimed data | Gateway strips external identity headers, sets principal over trusted link |
| Regions have skewed key caches | Rotation/revocation yields inconsistent results | Manage credential validity and cross-region cache invalidation |

### 11.1. Verify at the gateway or backend?

- **Verifier at gateway:** gateway validates signature metadata at a unified edge boundary and derives the principal. The backend must trust that principal only over a protected connection/channel from an authenticated gateway. The gateway must strip external Internet-sent `X-Authenticated-Principal` headers before adding the internal header.
- **Verifier at backend:** the canonical contract must describe the request **after permitted proxy transformations**, or the gateway must preserve signed bytes/fields verbatim. Never verify on a URI different from the one the router uses to select the handler.

In both designs, Internet-sent `X-Forwarded-*`/`Forwarded` headers must not be treated as trusted sources by default. Establish an explicit chain of trust from authorized proxies and test ambiguous inputs like `%2F`, duplicate query parameters, duplicate headers, and differing whitespace.

## 12. Distinguishing Signature Authentication from Authorization

Suppose a credential with `keyId = partner-a-k3` maps to principal `partner-a-service` belonging to `tenant-A`. The client validly signs the request:

~~~http
DELETE /v1/tenants/tenant-B/orders/order-912 HTTP/1.1
X-Key-Id: partner-a-k3
X-Signature-Version: v1
X-Signature-Created: 1790000000
X-Signature-Expires: 1790000300
X-Signature-Nonce: 6bfb21974a08417199273b09ca49a3ec
X-Signature: <valid-tag-for-this-request>
~~~

If the client truly holds secret A, HMAC can pass and the fresh timestamp/nonce can also pass. Yet tenant A's principal **does not automatically have permission to delete tenant B's order**.

**Authentication** answers: "Does this request carry a valid signature for a credential and conform to the contract?" **Authorization** answers: "Is that principal allowed to perform this action on this resource in this tenant?" Signature metadata does not replace scopes, RBAC/ABAC, ownership checks, quotas, or business validation.

Even if the client puts `X-Tenant-Id: tenant-B` into metadata and signs it, the fact that "the client could sign tenant-B" **never grants permission for tenant-B**. Server-side policy must decide based on the authenticated principal.

## 13. Common Signature Metadata Design Mistakes

### 13.1. Unsigned metadata

`created`, `expires`, `nonce`, and `keyId` are parsed yet omitted from canonical bytes. Attackers can modify them to alter freshness or secret selection without changing the MAC. Designs must bind all metadata affecting protocol meaning; for instance, Section 4's contract signs all of them.

### 13.2. Accepting request-chosen algorithms

An `X-Signature-Algorithm: none` header or choosing a legacy algorithm can downgrade authentication if the server fails to enforce policy. Lock the algorithm via version/key record; never use caller-sent values directly.

### 13.3. Blindly trusting a signedHeaders list

If the verifier accepts any client-supplied list, a client can sign only the timestamp while omitting body, path, or action. The server must define mandatory components and validate the list against the protocol.

### 13.4. Duplicate headers or multiple decoding paths

Duplicate `X-Key-Id`, headers containing CR/LF, odd Unicode, or two ways to percent-decode URIs can cause verifier and handler to interpret differently. Validate structure and reject ambiguous inputs before signing/verifying.

### 13.5. Signed timestamp without a nonce store

Within the valid window, anyone capturing a signed request can replay it repeatedly. You need a shared atomic replay store with a TTL covering the full acceptance period.

### 13.6. Recording nonces before MAC verification

An attacker lacking the secret can flood millions of fake nonces, exhausting memory or blocking valid requests if namespaces are predictable. Mark a nonce only after the request passes MAC verification and freshness checks.

### 13.7. Signing a body via a serializer different from actual wire bytes

Two semantically equivalent JSON payloads can differ in bytes. Signer and receiver must share the exact raw body representation; test thoroughly with actual middleware/gateways.

### 13.8. Deriving permissions from key ID or self-asserted headers

`keyId` is a credential lookup path; after authentication, obtain principal and permissions from the server-side registry. Never infer permissions from naming prefixes or client-controlled body/header contents.

### 13.9. Leaking metadata and secrets in logs

Key ID, nonce, signature, and signed headers may appear in traces/logs. Even though key ID is usually non-secret, **signatures can be replayed within the time window**, so avoid logging full signed requests and secrets in open logs. Audits should record normalized IDs, error codes, and sufficient investigative detail with proper retention/access controls.

### 13.10. Failing to bind audience

A single credential shared across multiple services can let a request signed for `orders-api` be replayed against `billing-api` if paths and fields share meaning. Bind audience/service ID in the signed contract and server-managed credential metadata; avoid sharing secrets across services unnecessarily.

## 14. Signature Metadata Test Matrix

| Test case | Action | Expected result |
| --- | --- | --- |
| Valid request | Matching version, keyId, timestamp, nonce, body/signature | Valid MAC, fresh; proceeds to authorization |
| Missing version | Omit `X-Signature-Version` | Rejected under v1 |
| Unknown version | Change `v1` to `v9` | Rejected; no blind fallback |
| Non-existent key ID | Syntactically valid ID with no record | Generic authentication error |
| Key ID changed after signing | `partner-a-k3` changed to another ID | Rejected |
| Algorithm downgrade | Add `alg=none` or propose weak MAC | Does not affect policy; rejected if disallowed by contract |
| Wrong timestamp unit | Send milliseconds instead of seconds | Rejected for format/window |
| Future timestamp | `created` exceeds allowed skew | Rejected |
| Lifetime too long | `expires-created > maxLifetime` | Rejected even if MAC is valid |
| Expired | `serverNow > expires` | Rejected |
| Expires altered after signing | Increase expires, keep old signature | Rejected due to MAC mismatch |
| Nonce altered after signing | Change `X-Signature-Nonce` | Rejected due to MAC mismatch |
| Verbatim replay | Send same nonce twice | Only first copy passes replay gate |
| Concurrent replay | Two requests with same nonce hit multiple nodes | At most one passes store atomically |
| Nonce store unavailable | Simulate disconnect | Never safely bypass replay policy |
| Duplicate key ID header | Two `X-Key-Id` headers or differing case | Reject ambiguous input |
| Duplicate signature header | Two `X-Signature` headers | Rejected |
| Wrong signature encoding | Disallowed `=`, non-Base64URL chars | Rejected |
| Wrong signature length | Fewer or more than 32 bytes | Rejected under v1 |
| Body altered | Change one byte in JSON | Rejected by MAC |
| Method/path/query altered | Change signed field | Rejected by MAC |
| Insufficient signed headers | Omit mandatory body/header in client-selectable variant | Rejected per mandatory set |
| Revoked key | Valid MAC with old secret | Rejected due to key status |
| Key rotate overlap | Both k2/k3 have permitted records | Each ID verifies with its own secret |
| Revocation cache | Revoke key in registry and test across nodes | Not accepted past revocation policy window |
| Wrong audience | Orders credential used against billing | Rejected even if MAC computes |
| Gateway rewrite | Proxy alters path/query/body along live route | Verifier/handler share semantics or reject |
| Spoofed principal header | Caller adds `X-Authenticated-Principal: admin` | Does not affect verifier-created principal |
| Valid signature, wrong tenant | Partner A modifies tenant B data | Authentication may pass, authorization denies |
| Business retry | New request, fresh nonce, same event/order ID | Idempotency prevents duplicate execution |

Tests should verify **expected canonical byte sequences**, **selected key ID/algorithm**, **which handler processed the request**, and **authorization outcome**. Testing only `HMAC(secret, text)` in unit tests misses many signature metadata bugs arising in HTTP parsers and proxies.

## 15. Real-World Scenario: Signing Order-Update Callbacks

An e-commerce platform receives callbacks from multiple partners. Each partner holds an HMAC credential; callbacks pass through an API gateway before reaching the order service.

**Scenario A: partner clock is wrong.** The client sends `created` in milliseconds while the server expects seconds. The signature may match if both sides sign that string, yet freshness must reject per contract. Operations needs metrics for `invalid_timestamp` and clock-sync guidance rather than widening the window to days.

**Scenario B: partner swaps version.** An old client signs per v1 yet sets `X-Signature-Version: v2`. The server must select v2 deterministically and MAC fails, or reject because the credential is not allowed to use v2. Never "try every version" to see which matches.

**Scenario C: gateway retries callback.** The second request keeps the same nonce and signature. Because the replay store recorded the nonce on the first attempt, the second is rejected; if the partner retries with a fresh nonce, the body's event ID and idempotency store prevent duplicate updates.

**Scenario D: key rotation.** Partner A switches from `partner-a-k2` to `partner-a-k3`; during overlap both records exist. The verifier picks one key record by key ID, checks status and principal, without probing every secret. Once k2 is revoked, requests using k2 must be rejected even if `expires` has not elapsed.

**Scenario E: cross-tenant escalation.** Partner A has a valid MAC yet the body contains `tenantId=tenant-B`. Server-side principal/tenant authorization denies it. A valid signature protects the integrity of the **request**, not the authority to execute its contents.

## 16. Self-Practice Exercises

### Exercise 1: Contract design

Define an HMAC signing contract for the endpoint:

~~~http
POST /v1/transactions?channel=partner HTTP/1.1
Content-Type: application/json

{"transactionId":"tx-01","amount":120000}
~~~

Specify metadata fields, signature encoding, key/canonical version, query normalization, signed headers, raw body digest, and how the server resolves the principal. Compare two designs: fixed signed components contract vs. client-sent `signedHeaders` list.

### Exercise 2: Anti-replay

Suppose v1 permits a maximum request lifetime of 5 minutes, and client clocks may skew up to 30 seconds ahead of the server. Design `created/expires` validation and replay key TTL calculation so nonces are never evicted while signatures remain acceptable. Explain why per-instance local caches are insufficient in a cluster.

### Exercise 3: Gateway testing

Set up a simulated client → reverse proxy → verifier flow. Sequentially send requests with duplicate queries, `%2F` paths, duplicate `X-Key-Id` headers, JSON bodies with altered whitespace, and retried requests. Record canonical bytes and confirm the final handler never processes a request semantically different from what was verified.

### Exercise 4: Permission checks

A `keyId` belonging to tenant A produces a valid MAC when calling `DELETE /v1/tenants/B/orders/1`. Identify which part **authentication** must verify, which part **authorization** must deny, and which tenant source is treated as the source of truth.

## 17. Signature Metadata Implementation Checklist

- [ ] Specify explicit protocol/version with a consistent canonical request rule set.
- [ ] Key ID is a credential identifier; secret/algorithm/status/audience/principal are managed server-side.
- [ ] Never use caller-chosen algorithms or signed components without an allowlist/enforced policy.
- [ ] Every metadata field has its own header name, format, encoding, length limit, and duplicate rule.
- [ ] Authentication-relevant `created`/`expires`/nonce/key ID/version are bound into HMAC.
- [ ] Signature is compared after decoding/validating exact encoding and tag length; signature value is excluded from canonical bytes.
- [ ] Canonical request covers method, URI, audience, headers, and body digest sufficiently to protect request intent.
- [ ] Timestamp/expiry use uniform units; strong random nonce is stored atomically in a shared store with window-covering TTL.
- [ ] Retries and idempotency are handled independently of anti-replay nonces.
- [ ] Key rotation issues new key IDs with bounded overlap, revocation, and cache invalidation.
- [ ] Gateway, proxy, and handler agree on URI/headers/body; self-asserted principal headers are stripped at trust boundaries.
- [ ] HTTPS/TLS protects connections; logs avoid exposing secrets, sensitive plaintext, or full replayable signed requests.
- [ ] Server-side authorization checks principal/action/resource/tenant before business execution.
- [ ] Positive/negative tests cover version, key ID, time, nonce, encoding, body, proxy, rotation, and permissions.

## 18. Self-Check Questions

1. **Is signature metadata the signature?** No. Metadata describes how to verify and provides context; the signature is the MAC tag computed from secret and canonical bytes.
2. **Does a valid `keyId` mean the client is authenticated?** No. The server must verify the tag with that key ID's secret and check freshness.
3. **Why must `created`, `expires`, and `nonce` be signed?** So that tampering with anti-replay values invalidates the signature.
4. **Why is `X-Signature` itself normally omitted from signing?** Because the signature is the output computed over the canonical request; including the output inside its own input creates a circular dependency.
5. **Can a version bump merely rename `v1` to `v2`?** It should not. Version must bind rule sets, algorithms, encoding, and signed components.
6. **If a client drops `path` from `signedHeaders` and HMAC still passes, is the request safe?** No, if path affects the handler. The server must require signing components relevant to the protection goal.
7. **Why don't timestamp and expiry replace a nonce store?** Because the same signed request can be replayed multiple times before `expires`.
8. **Why isn't signing the body digest enough to prevent cross-tenant fraud?** The body can contain an unauthorized request yet still be validly signed by a client holding a secret. Authorization must check permissions server-side.
9. **Why can proxies cause signature mismatches?** Because proxies alter paths, queries, headers, or raw bodies, yielding canonical bytes different from what the client signed.
10. **How do you update a secret during key rotation without confusion?** Issue a new key ID, store a separate record, migrate the client, monitor overlap, and perform controlled revocation of the old ID.

**Conclusion:** **Signature metadata** identifies the credential, contract, lifetime, nonce, and signed scope of an HTTP request. Proper design requires strict metadata parsing, binding security-relevant parts into the canonical HMAC, keeping algorithm/key policies server-side, preventing replay with an atomic store, and authorizing the principal before business logic. From the mere presence of signature headers alone, the server cannot conclude a request is valid or permitted to execute.
