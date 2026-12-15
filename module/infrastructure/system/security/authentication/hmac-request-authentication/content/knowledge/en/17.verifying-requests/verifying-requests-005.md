# Computing the Expected Signature

The **expected signature** is the signature that **the server recomputes itself** from the received HTTP request, the contracted canonical request, and the trusted shared secret bound to the client's `keyId`. During HMAC verification, the server **does not trust** the signature string sent by the client; it treats that string as the **value to be checked** and independently computes an expected value.

For example, a client sends `X-Signature` with an order-creation request. The verifier reconstructs the method, path, query, signed headers, and digest of the actual received body, retrieves the appropriate secret from the key registry, runs `HMAC-SHA256`, and compares the computed **tag bytes** against the tag bytes decoded from the header. If they differ, the request fails authentication.

This lesson belongs to the **Verifying Requests** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module covers designing HTTP request authentication using HMAC with a shared secret and a canonical request containing method, URI, headers, or body per contract; learners need to understand **expected signature computation**, replay prevention via timestamp/nonce, key rotation lifecycle, proxy/gateway compatibility, and the boundary between authentication and authorization.

> **Core principle:** The expected signature must be computed from the **actual data received at the verification boundary** and the **secret looked up in a trusted store**. Never use a canonical request, secret, algorithm, or "expected hash" supplied by the caller as the source of truth.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **presented signature**, **expected signature**, **canonical request**, and **authenticated principal**.
2. Explain why the verifier must reconstruct canonical bytes itself rather than trusting a client-sent canonical string.
3. Design the `HMAC-VERIFY-V1` contract for method, path, query, signed headers, body digest, encoding, and key ID.
4. Write Java 17 code computing the expected tag via `javax.crypto.Mac` with a secret from the key registry.
5. Validate Base64URL formatting, decode the client signature, and compare the full tag using `MessageDigest.isEqual`.
6. Build a verification sequence checking key status, timestamp, nonce, replay, and authorization.
7. Analyze canonicalization bugs, parser differentials, and gateway rewrites that cause expected ≠ presented.
8. Create test vectors and positive/negative test cases for signer, verifier, rotation, replay, and proxies.

## 2. Presented Signature vs. Expected Signature

An HTTP request may contain:

~~~http
POST /v1/orders/42?dryRun=false HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: partner-a-k3
X-Timestamp: 1790000000
X-Nonce: 6bfb21974a08417199273b09ca49a3ec
X-Signature: <base64url-tag>

{"status":"confirmed"}
~~~

Relevant values:

| Concept | Source | Trusted Immediately on Receipt? |
| --- | --- | --- |
| **Presented signature** | Caller-sent `X-Signature` header | **No**; must validate encoding, decode, and compare |
| **Presented `keyId`** | Caller-sent `X-Key-Id` header | **No**; only a lookup key for the credential record |
| **Shared secret** | Server-side credential store/secret manager | Trusted when store, access control, and lifecycle are protected |
| **Canonical request** | Reconstructed by server from received request per contract | Trusted only after parser/validator ensures no ambiguity |
| **Expected tag** | Server-computed `HMAC(secret, canonicalRequestBytes)` | Authoritative reference value for the chosen key/contract |
| **Authenticated principal** | Credential record after valid MAC | May be used as identity for authorization |
| **Authorization decision** | Server policy over principal, action, resource | Never inferred solely from a matching tag |

Basic check:

~~~text
receivedRequest
    -> parse & validate
    -> canonicalRequestBytes

keyId
    -> trusted key registry
    -> secretBytes + allowed algorithm + audience + status

expectedTagBytes = HMAC-SHA256(secretBytes, canonicalRequestBytes)
suppliedTagBytes = Base64URLDecode(X-Signature)

macMatches = secureBytesEqual(expectedTagBytes, suppliedTagBytes)
~~~

The **expected tag** is a **32-byte** sequence when using full HMAC-SHA256. "Expected signature" sometimes refers to the Base64URL/hex string of those bytes; in verifier code, prefer **comparing tag bytes**, without needing to text-encode the expected tag for comparison.

### 2.1. Recomputing Does Not Mean Copying the Client's Signature

A broken implementation:

~~~text
expectedSignature = request.header("X-Expected-Signature")
return expectedSignature == request.header("X-Signature")
~~~

If both values come from the caller, the comparison provides zero cryptographic guarantee.

Likewise, the server must never use:

~~~text
request.header("X-Secret")
request.header("X-HMAC-Algorithm")
request.header("X-Canonical-Request")
~~~

as trusted data to decide the key, algorithm, or canonical bytes. Protocol metadata may be signed and checked, but **the authority to select algorithm, key record, and canonicalization policy** must stay under server control.

## 3. Trusted Data Sources When Computing the Expected Signature

### 3.1. The Key Registry Is the Source of Secret and Principal

An illustrative record:

~~~yaml
keyId: partner-a-k3
principalId: partner-a-service
audience: orders-api
macAlgorithm: HmacSHA256
encoding: base64url-no-padding
secretRef: secrets/orders/partner-a/k3
status: ACTIVE
notBefore: "2026-09-01T00:00:00Z"
acceptUntil: "2027-01-01T00:00:00Z"
~~~

This example is a **server-side registry record**, not content the client is allowed to self-declare. The verifier must:

- Look up the **exact `keyId`**, without fuzzy matching or picking a key by trying tags.
- Check that the credential exists, is active/within validity, and has not been revoked.
- Confirm the key record allows the service/audience receiving the request.
- Select the right algorithm and encoding **from approved policy/record**.
- Fetch secret bytes from the secret manager under least privilege.
- Push the record's principal into the security context **only after authentication succeeds**.

`X-Key-Id` does not by itself prove the caller is `partner-a-service`. It only states that the caller **is asking** the verifier to use that key record. Proof of possession lies in a valid HMAC under that record's secret.

### 3.2. Secret Must Be Decoded in Its Provisioned Form

If the secret manager stores a 32-byte key as Base64, you must Base64-decode it into bytes before calling JCA `Mac`. If the store keeps the key as hex, you must hex-decode it. Never take the UTF-8 bytes of the **representation string** if the contract defines it as an encoding of a binary key.

~~~text
HexDecode("3031") -> bytes 30 31
UTF8("3031")      -> bytes 33 30 33 31
~~~

Two different byte sequences yield two different expected tags, even when an operator thinks they are using "the same secret string".

Never put secrets into HTTP requests, URLs, responses, or logs. Key IDs are generally not secret; the secret itself is confidential.

### 3.3. The Server Must Select the Algorithm Under Strict Control

Never allow the caller to choose:

~~~http
X-HMAC-Algorithm: none
X-Signature-Encoding: permissive
~~~

and have the verifier switch behavior. If contract `v1` specifies `HmacSHA256` and unpadded Base64URL, the server enforces that exact pair for eligible key records. If a `v2` uses HMAC-SHA384, version/key policy must be explicit and authentication-affecting metadata must be bound—never "try every algorithm until one matches".

## 4. Illustrative Contract HMAC-VERIFY-V1

To build consistent code and a test matrix, this lesson uses a fixed contract for JSON endpoints on the `orders-api` service.

| Component | V1 Rule |
| --- | --- |
| Illustrative endpoint | `POST /v1/orders/{orderId}` |
| MAC algorithm | `HmacSHA256`, **full 32-byte tag** |
| Signature header | `X-Signature`; exactly one value |
| Signature encoding | **Unpadded** Base64URL, 43 characters |
| Key ID | `X-Key-Id`, 1–80 ASCII characters per contract |
| Timestamp | `X-Timestamp`, Unix seconds in canonical decimal form |
| Nonce | `X-Nonce`, 16 random bytes represented as 32 lowercase hex digits |
| Content type | `Content-Type: application/json` |
| Canonical path | `/` or ASCII unreserved segments, no dot segments/trailing slash in this example |
| Canonical query | Unordered unique-key map; `&` separates pairs, `=` separates name/value, ASCII unreserved; sorted by key |
| Audience | `orders-api`, verified by server policy/record |
| Raw body | SHA-256 of **verified body bytes**, 64 lowercase hex chars |
| Canonical text | UTF-8, lines joined by LF, no trailing LF |
| Replay | Timestamp window and shared atomic nonce store |
| Authorization | Principal from credential record, never from caller-declared headers |

**This is a learning contract**, not a universal standard for all HTTP signatures. APIs requiring encoded paths, Unicode URLs, multi-valued queries, or other MIME types must choose an appropriately versioned canonicalization contract and test the corresponding parser.

### 4.1. Canonical Text Consisting of Exactly 10 Lines

~~~text
HMAC-VERIFY-V1
<HTTP_METHOD>
<CANONICAL_PATH>
<CANONICAL_QUERY>
audience:orders-api
content-type:application/json
x-key-id:<KEY_ID>
x-timestamp:<UNIX_SECONDS>
x-nonce:<LOWERCASE_32_HEX>
body-sha256:<LOWERCASE_64_HEX>
~~~

Lines are joined by one LF byte `0x0A` with **no trailing LF**. If the query is absent, **line 4 still exists as an empty line**; never delete that line.

Do not include `X-Signature` inside the canonical text that generates it, since it is the output tag being checked. Conversely, `keyId`, `timestamp`, and `nonce` must be inside the signed message so an attacker cannot modify them while keeping an old tag.

### 4.2. Illustrative Request

~~~http
POST /v1/orders/42?dryRun=false HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: partner-a-k3
X-Timestamp: 1790000000
X-Nonce: 6bfb21974a08417199273b09ca49a3ec
X-Signature: <43-character-base64url-tag>

{"status":"confirmed"}
~~~

After computing SHA-256 of the **raw bytes** `{"status":"confirmed"}`, the server constructs:

~~~text
HMAC-VERIFY-V1
POST
/v1/orders/42
dryRun=false
audience:orders-api
content-type:application/json
x-key-id:partner-a-k3
x-timestamp:1790000000
x-nonce:6bfb21974a08417199273b09ca49a3ec
body-sha256:<actual-64-hex-body-digest>
~~~

`<actual-64-hex-body-digest>` is a placeholder to be replaced with the real digest; it is not a ready-to-use valid signature. The fixed timestamp in the example is sample data for comparison, not a production timestamp.

The server UTF-8 encodes the canonical text and computes:

~~~text
expectedTag = HMAC-SHA256(
    secretBytesFromTrustedKeyRecord,
    UTF8(canonicalRequest)
)

suppliedTag = Base64URLDecode(X-Signature)
validMac    = secureCompare(expectedTag, suppliedTag)
~~~

If the client changes `dryRun=false` to `dryRun=true`, or the server receives different body bytes, **`expectedTag` will differ**. If the client modifies a header outside the canonical contract, the tag may still match; that is the scope limitation of signed fields that must be governed by business semantics.

## 5. The Verifier Must Reconstruct the Canonical Request from the Received HTTP Request

A **dangerous bug** is trusting a caller-sent `X-Canonical-Request` or `X-Body-Hash` string without **re-verifying** that it matches the data the handler will process.

Suppose a client sends:

~~~http
POST /v1/orders/42 HTTP/1.1
X-Body-SHA256: <digest-of-benign-body>
X-Signature: <valid-tag-over-that-digest>

{"status":"refunded"}
~~~

If the server reads `X-Body-SHA256` from the header and inserts it into the canonical request without hashing the **actually received body**, an attacker can keep the old digest while swapping the raw body. The MAC would match the **attacker-declared digest**, while the handler processes a different payload. A contract with a signed body digest must **recompute the digest from the body bytes**, then put that computed digest into the canonical request.

### 5.1. Byte Processing Order and Semantics

~~~mermaid
flowchart TD
    A[HTTP request reaches verifier] --> B[HTTP parser and body boundary]
    B --> C[Validate method/path/query/signed headers]
    B --> D[Capture raw body bytes per contract]
    D --> E[SHA-256 raw body bytes]
    C --> F[Canonical request UTF-8 bytes]
    E --> F
    G[Key ID] --> H[Trusted registry and secret]
    F --> I[Expected HMAC tag]
    H --> I
    I --> J[Compare against presented tag]
~~~

You must define **which bytes** the body digest covers. HTTP/1.1 chunk framing is not part of the body content seen by the application; HTTP/2 transports bodies in DATA frames. If `Content-Encoding` is used, specify whether the digest is taken before or after decompression; if compression is unneeded, reject out-of-allowlist content encodings.

In particular, if the verifier hashes body A while application middleware parses and rewrites it into body B before the handler, a valid HMAC on A does not guarantee the handler executes B as intended. The pipeline must ensure **the handler uses the exact verified data** or undergoes a trusted contract-governed transformation.

### 5.2. Canonical Path and Query

Pairs that must be controlled:

~~~text
/v1/orders/42          vs /v1/orders/42/
/v1/files/a%2Fb        vs /v1/files/a/b
/a/../admin            vs /admin
a=1&b=2                vs b=2&a=1
role=user&role=admin   vs role=admin
q=a%26b                vs q=a&b
~~~

Never auto-decode/normalize until a signature matches. If the verifier treats two representations as identical while the router interprets them differently, a tag could protect **one resource** while the application operates on **another**.

This example contract chooses strict path/query rules and rejects `%` in components to narrow the ambiguity surface. Real systems may adopt different rules, but **client, gateway, verifier, and router must all share the exact same understanding**.

### 5.3. HTTP Header Canonicalization

HTTP header names are **case-insensitive**, so `X-Key-Id` and `x-key-id` have the same name. However, if a caller sends both with different values, one HTTP parser might take the first value while another takes the last or merges them into one field.

The verifier must reject **duplicate or ambiguous** signed headers; the HTTP adapter must retain enough data to detect them. Similarly:

- `Content-Type` must match the exact value per contract.
- `X-Timestamp` must parse with canonical syntax and contain no `+` or ambiguous spaces.
- `X-Nonce` must be exactly 32 lowercase hex characters per V1.
- Values containing CR/LF, obs-fold, or multiple comma-separated values outside the contract must be rejected.
- Signed header names, ordering, and whitespace normalization must be versioned.

## 6. Output of the Expected Signature Computation

### 6.1. HMAC-SHA256 Produces Tag Bytes, Not a String

With Java JCA:

~~~java
Mac mac = Mac.getInstance("HmacSHA256");
mac.init(new SecretKeySpec(secretBytes, "HmacSHA256"));
byte[] expectedTag = mac.doFinal(canonicalBytes);
~~~

`expectedTag` is **32 bytes**. If a protocol uses full HMAC-SHA384, the tag is 48 bytes; HMAC-SHA512 produces 64 bytes. Never infer the algorithm from the client-sent header length; use the algorithm permitted by server policy/key record.

### 6.2. When Should the Expected Tag Be Encoded?

There are two ways people refer to "expected signature":

- **Expected tag bytes:** The raw result from `Mac.doFinal(...)`, best suited for cryptographic comparison.
- **Expected signature text:** Hex or Base64URL of the expected tag; useful for golden tests and debugging tools, but unnecessary in a production verifier.

If the contract uses unpadded Base64URL:

~~~text
HMAC-SHA256 tag: 32 bytes
Signature text: 43 Base64URL chars, no "="
~~~

The server should **decode the presented text into 32 bytes**, then compare expected tag bytes with presented tag bytes. Comparing text strings before normalization/format validation can allow multiple representations or create encoding dependencies.

### 6.3. Never Use an Unkeyed Hash as the Expected Signature

~~~text
WRONG: expected = SHA256(canonicalRequest)
WRONG: expected = SHA256(secret || canonicalRequest)
WRONG: expected = request.header("X-Body-SHA256")
RIGHT: expected = HMAC-SHA256(secretBytes, canonicalRequestBytes)
~~~

SHA-256 of the body is a **digest** binding the payload into the canonical request; it does not replace an HMAC tag. HMAC must use a primitive designed for message authentication rather than ad-hoc string concatenation of SHA-256 and a secret.

## 7. Java 17: Building Canonical Bytes Independently in the Verifier

This code is **self-contained** at the V1 contract level, focusing on the expected signature. It assumes the HTTP adapter already validated framing and supplied **raw path, raw query, exactly one value for each signed header, and raw body bytes**. All values are re-checked against a strict V1 policy.

### 7.1. Input Record and Canonicalizer

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.HexFormat;
import java.util.Map;
import java.util.StringJoiner;
import java.util.TreeMap;
import java.util.regex.Pattern;

public final class VerifierCanonicalV1 {
    public record Input(
            String method,
            String rawPath,
            String rawQuery,
            String contentType,
            String keyId,
            String timestamp,
            String nonce,
            byte[] rawBody) {}

    private static final Pattern PATH =
            Pattern.compile("/|/[A-Za-z0-9._~-]+(?:/[A-Za-z0-9._~-]+)*");
    private static final Pattern NAME =
            Pattern.compile("[A-Za-z0-9._~-]+");
    private static final Pattern VALUE =
            Pattern.compile("[A-Za-z0-9._~-]*");
    private static final Pattern KEY_ID =
            Pattern.compile("[A-Za-z0-9._-]{1,80}");
    private static final Pattern TIMESTAMP =
            Pattern.compile("(0|[1-9][0-9]{0,18})");
    private static final Pattern NONCE =
            Pattern.compile("[0-9a-f]{32}");

    private VerifierCanonicalV1() {}

    private static String canonicalPath(String rawPath) {
        if (rawPath == null || rawPath.length() > 2048 ||
                !PATH.matcher(rawPath).matches()) {
            throw new IllegalArgumentException("Invalid path");
        }

        if (!rawPath.equals("/")) {
            for (String segment : rawPath.substring(1).split("/", -1)) {
                if (segment.equals(".") || segment.equals("..")) {
                    throw new IllegalArgumentException("Invalid path");
                }
            }
        }
        return rawPath;
    }

    private static String canonicalQuery(String rawQuery) {
        if (rawQuery == null) {
            return ""; // Query completely absent.
        }
        if (rawQuery.isEmpty() || rawQuery.length() > 4096) {
            // /path? (present but empty query) is rejected by V1.
            throw new IllegalArgumentException("Invalid query");
        }

        String[] pairs = rawQuery.split("&", -1);
        if (pairs.length > 50) {
            throw new IllegalArgumentException("Too many query pairs");
        }

        Map<String, String> sorted = new TreeMap<>();
        for (String pair : pairs) {
            int eq = pair.indexOf('=');
            if (eq <= 0 || eq != pair.lastIndexOf('=')) {
                throw new IllegalArgumentException("Invalid query");
            }

            String name = pair.substring(0, eq);
            String value = pair.substring(eq + 1);
            if (!NAME.matcher(name).matches()
                    || !VALUE.matcher(value).matches()
                    || sorted.putIfAbsent(name, value) != null) {
                throw new IllegalArgumentException("Invalid query");
            }
        }

        StringJoiner output = new StringJoiner("&");
        for (var pair : sorted.entrySet()) {
            output.add(pair.getKey() + "=" + pair.getValue());
        }
        return output.toString();
    }

    public static byte[] canonicalBytes(Input req)
            throws GeneralSecurityException {
        if (req == null
                || !"POST".equals(req.method())
                || !"application/json".equals(req.contentType())
                || req.keyId() == null
                || !KEY_ID.matcher(req.keyId()).matches()
                || req.timestamp() == null
                || !TIMESTAMP.matcher(req.timestamp()).matches()
                || req.nonce() == null
                || !NONCE.matcher(req.nonce()).matches()
                || req.rawBody() == null
                || req.rawBody().length > 1024 * 1024) {
            throw new IllegalArgumentException("Invalid signed fields");
        }

        String path = canonicalPath(req.rawPath());
        String query = canonicalQuery(req.rawQuery());

        String bodyDigest = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256")
                        .digest(req.rawBody()));

        String text = String.join("\n",
                "HMAC-VERIFY-V1",
                req.method(),
                path,
                query,
                "audience:orders-api",
                "content-type:" + req.contentType(),
                "x-key-id:" + req.keyId(),
                "x-timestamp:" + req.timestamp(),
                "x-nonce:" + req.nonce(),
                "body-sha256:" + bodyDigest);

        return text.getBytes(StandardCharsets.UTF_8);
    }
}
~~~

**Intentional V1 scope:**

- Path contains only ASCII unreserved characters and slash separators, no trailing slash other than root, no encoded slashes/dots, no Unicode.
- Query has unique keys, values may be empty, each pair has exactly one `=`, separated by `&`, sorted by key; no percent-encoding/semicolons/plus supported.
- Content type may only be `application/json`; all signed header values must match exact form, never auto-trimmed.
- Method `POST` is fixed for this lesson; other APIs must add method/route policies and corresponding tests.
- Max 1 MiB body as an **illustrative limit**. The HTTP server/gateway must also enforce size bounds before buffering into RAM.
- Audience `orders-api` is fixed; the verifier validates the matching credential record for this audience.

**Never pass a router-decoded `rawPath` or a duplicate-dropping query map into this function.** The HTTP adapter must capture data at the exact trust boundary before the verifier runs; if a proxy rewrites requests, the signing boundary must be defined and tested separately.

### 7.2. Why Doesn't the Code Accept a Client-Provided Body Hash?

`canonicalBytes` takes **`rawBody` and computes `SHA-256` on the server**. It has no `clientProvidedBodyHash` parameter. Thus an attacker cannot swap the body while keeping the old declared digest in the canonical request.

If a protocol mandates that the client send `X-Content-SHA256`, the verifier must **hash the raw body itself**, confirm the header digest matches the real hash in the fixed format, and bind that value in the signature. Never treat a client-sent digest header as independent proof.

## 8. Java 17: Computing the Expected Tag and Comparing

### 8.1. Computing the Expected HMAC with JCA

~~~java
import java.security.GeneralSecurityException;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class ExpectedHmacSha256 {
    public static final int TAG_LENGTH_BYTES = 32;

    private ExpectedHmacSha256() {}

    public static byte[] calculate(
            byte[] trustedSecret,
            byte[] canonicalBytes) throws GeneralSecurityException {

        if (trustedSecret == null || trustedSecret.length == 0
                || canonicalBytes == null) {
            throw new IllegalArgumentException("Invalid MAC input");
        }

        // Mac is stateful; instantiate per calculation.
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(trustedSecret, "HmacSHA256"));

        byte[] tag = mac.doFinal(canonicalBytes);
        if (tag.length != TAG_LENGTH_BYTES) {
            throw new GeneralSecurityException("Unexpected HMAC length");
        }
        return tag;
    }
}
~~~

`trustedSecret` comes from a credential record selected by key ID, **not from the HTTP request**. When provisioning new credentials, use a high-entropy random secret (e.g., 32 bytes from a CSPRNG). In production, store secrets in a secret manager and avoid debug logs containing key material.

### 8.2. Strict Decode of Presented Signature

V1 contract: full 32-byte HMAC-SHA256, unpadded Base64URL of exactly 43 characters.

~~~java
import java.util.Base64;
import java.util.regex.Pattern;

public final class SignatureEncodingV1 {
    private static final Pattern FORMAT =
            Pattern.compile("[A-Za-z0-9_-]{43}");

    private SignatureEncodingV1() {}

    public static byte[] decode(String presented) {
        if (presented == null || !FORMAT.matcher(presented).matches()) {
            throw new IllegalArgumentException("Invalid signature");
        }

        final byte[] bytes;
        try {
            bytes = Base64.getUrlDecoder().decode(presented);
        } catch (IllegalArgumentException malformed) {
            throw new IllegalArgumentException("Invalid signature", malformed);
        }

        if (bytes.length != ExpectedHmacSha256.TAG_LENGTH_BYTES
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(bytes).equals(presented)) {
            // Block non-canonical strings even if decoder accepts them.
            throw new IllegalArgumentException("Invalid signature");
        }

        return bytes;
    }
}
~~~

Note that tag **length/format** is public contract information; checking it before HMAC leaks no secret. Still, the API should return generic authentication errors and avoid exposing key registry details.

### 8.3. Comparing Two Tag Byte Arrays

~~~java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;

public final class ExpectedSignatureVerifierV1 {
    private ExpectedSignatureVerifierV1() {}

    public static boolean matches(
            byte[] trustedSecret,
            VerifierCanonicalV1.Input received,
            String presentedSignature) throws GeneralSecurityException {

        final byte[] supplied;
        try {
            supplied = SignatureEncodingV1.decode(presentedSignature);
        } catch (IllegalArgumentException invalidFormat) {
            return false;
        }

        byte[] canonical = VerifierCanonicalV1.canonicalBytes(received);
        byte[] expected = ExpectedHmacSha256.calculate(
                trustedSecret, canonical);

        return MessageDigest.isEqual(expected, supplied);
    }
}
~~~

This is the **tag verification step**, not the full authentication middleware. If `matches(...)` returns `true`, the request must still pass credential status, timestamp/nonce, authorization, and business validation checks.

**Why not compare strings?** When the same tag has multiple text representations (e.g., uppercase/lowercase hex or padded/unpadded Base64), string comparison depends heavily on normalization. Under this strict contract, the verifier decodes and then **compares full bytes** using `MessageDigest.isEqual` rather than writing a custom loop that exits early on the first differing byte.

### 8.4. Never Compare Truncated Tags

Wrong approaches:

~~~text
expectedHex.startsWith(presentedHex)
Arrays.equals(expectedTag[0..7], supplied[0..7])
compareFirst16BytesOnly(...)
~~~

This lesson specifies **full-tag HMAC-SHA256**. Any protocol using truncated HMAC requires separate security design/analysis and must publish that version's exact fixed length; never arbitrarily accept a caller-chosen prefix.

### 8.5. Never Infer the Algorithm from Expected Tag Encoding

The server must not do:

~~~text
if len(signature) == 64 -> treat as hex HMAC-SHA256
else if len(signature) == 43 -> treat as Base64URL HMAC-SHA256
else try HMAC-SHA384
~~~

This is **algorithm/encoding confusion**. The algorithm is selected from the contract/key record; signature length is only used to **validate the already chosen format**.

## 9. Proper End-to-End Verification Flow Order

An HMAC verification middleware does more than call `matches(...)`. It must place each check at a security-meaningful stage.

~~~mermaid
flowchart TD
    A[HTTP request] --> B[Validate HTTP framing, limits, and header duplicates]
    B --> C[Parse keyId, timestamp, nonce, signature]
    C --> D[Lookup key record + allowed policy]
    D --> E[Canonicalize real request and hash raw body]
    E --> F[Calculate expected HMAC]
    F --> G{Expected and presented tags match?}
    G -- No --> X[Reject authentication]
    G -- Yes --> H{Timestamp within window?}
    H -- No --> X
    H -- Yes --> I{Atomic nonce insert succeeds?}
    I -- No --> X
    I -- Yes --> J[Principal from trusted credential]
    J --> K{Authorize action/resource/tenant?}
    K -- No --> Y[Reject authorization]
    K -- Yes --> L[Business handler + idempotency]
~~~

Cheap checks like timestamp format, request size, and time window can run **before HMAC** to save load. However, **never claim the nonce in the replay store before the MAC is valid**, because forged requests could pollute the store.

### 9.1. Errors Must Be Classified Properly

| Check | Example Error | Result |
| --- | --- | --- |
| HTTP parser / limits | Conflicting `Content-Length` framing, duplicate headers | Reject before canonicalization |
| Signature format | Invalid Base64URL alphabet, wrong length | No valid presented tag |
| Key lookup | Key ID missing or revoked | No permitted credential |
| Canonicalization | Duplicate query, out-of-contract encoded slash | Reject canonical request |
| HMAC compare | Expected tag differs from presented tag | Authentication failed |
| Freshness | Timestamp too old or too far in future | Request expired/not yet valid |
| Replay | Nonce already seen in window | Duplicate request |
| Authorization | Principal lacks resource permission | HMAC may be valid, yet action is forbidden |
| Business/idempotency | Event already processed, invalid state transition | Handle per business rules |

Externally, the client may receive a generic authentication error across multiple authentication-layer failures; internally, logs can store **safe reason codes** without leaking secrets, full signatures, sensitive raw bodies, or key registry details.

### 9.2. Principal Must Only Be Established After MAC

An anti-pattern:

~~~text
principal = registry.find(keyId).principalId
securityContext.setPrincipal(principal)
checkHmacLater()
~~~

If a downstream filter or handler reads the principal before HMAC completes, a caller who merely **knows a key ID** could temporarily be treated as that credential's owner.

Better:

~~~text
credential = registry.find(keyId)     // not yet authenticated
tagValid = verifyExpectedHmac(...)
if (!tagValid) reject
freshnessAndReplayGate(...)
principal = credential.principalId    // authenticated context
authorize(principal, requestResource)
~~~

Never skip authorization just because expected and presented tags match.

## 10. Timestamp and Nonce Ensure Freshness, Not HMAC

### 10.1. Why Does the Tag Still Match on Replay?

Suppose a signed request is captured verbatim. The attacker resends the exact method, URI, headers, body, and `X-Signature`. With the same secret and canonical bytes:

~~~text
expectedTag = HMAC(K, M)
presentedTag = HMAC(K, M)
expectedTag == presentedTag
~~~

Hence HMAC comparison **still succeeds**. Replay protection is a **separate mandatory condition** if the API disallows request reuse.

### 10.2. Sample Timestamp Policy

Example:

~~~text
X-Timestamp: Unix seconds, canonical decimal
maxPastAge:   300 seconds
futureSkew:    30 seconds
~~~

The server checks:

~~~text
timestamp >= now - 300
timestamp <= now + 30
~~~

Subtraction/comparison can be written to avoid overflow once parsed into a non-negative domain:

~~~java
public static boolean isFresh(
        long timestamp, long now,
        long maxPastAge, long futureSkew) {

    if (timestamp < 0 || now < 0
            || maxPastAge < 0 || futureSkew < 0) {
        return false;
    }

    if (timestamp <= now) {
        return now - timestamp <= maxPastAge;
    }
    return timestamp - now <= futureSkew;
}
~~~

Never use the fixed `1790000000` timestamp from the examples as a current value. In production, use real time, monitor clock drift, and lock down API-specific bounds.

### 10.3. Atomic Nonce Store

After the MAC is valid and timestamp is in-window:

~~~text
namespace = "hmac:" + audience + ":" + keyId
replayKey = namespace + ":" + nonce

atomicPutIfAbsent(replayKey, marker, TTL)
    inserted -> proceed
    exists   -> reject replay
~~~

If multiple verifier instances use local caches, the same nonce could be accepted simultaneously across nodes. A shared store with atomic operations like Redis `SET ... NX EX ...` or an equivalent unique-key/transaction mechanism is required.

The TTL must cover **the entire interval during which that request timestamp could still be accepted**, including future allowance and clock skew handling. Never use non-atomic "read nonce first, write nonce later" logic.

### 10.4. Valid HMAC + Fresh Nonce Still Does Not Guarantee Idempotency

A client may send two requests with **different nonces** for the exact same transaction-creation action. Both have valid signatures and pass the replay gate because their nonces differ.

Business-level idempotency by event ID/order ID or signed `Idempotency-Key` is needed, along with a business store and deduplication logic. Nonces protect against request replay; idempotency protects business side effects when callers retry with newly minted requests.

## 11. Key Rotation and Selecting the Expected Signature

A client may have two credentials during a key transition window:

~~~text
partner-a-k2 -> HmacSHA256, secret v2, RETIRING
partner-a-k3 -> HmacSHA256, secret v3, ACTIVE
~~~

The server must pick the **single record matching the request's key ID**:

~~~text
X-Key-Id = partner-a-k3
  -> lookup k3
  -> check audience/status/lifetime
  -> load secret v3
  -> expected = HMAC(secret v3, canonicalBytes)
~~~

Never "also try" secret v2 if k3 fails; if both key IDs are permitted, **each ID maps strictly to its own secret**.

### 11.1. Consequences of Trying Multiple Secrets

A verifier that tries `k2`, `k3`, and all old versions for the same key ID:

- Confuses which credential actually signed the request.
- Makes revocation unreliable.
- Increases verification cost and risk of timing/oracle leaks from differing outcomes.
- Hides client bugs where key ID changed while the old secret remained in use.
- Creates a "revoked credential can still sign" situation if fallback exists.

For proper rotation, issue a **new key ID** when changing secrets, with explicit states and lifetimes. A bounded overlap may exist per approved policy, never arbitrary fallback.

### 11.2. Changing Algorithms and Contracts

When migrating from `HmacSHA256` to `HmacSHA384`, the expected tag grows from 32 to 48 bytes. Signature encoding, parser length, key record algorithm, and test vectors must also change.

An `HmacSHA384` record must compute expected HMAC-SHA384, **never silently try HMAC-SHA256** just because the presented signature is 43 characters. Algorithm and canonicalization version come from server policy and the record; client-declared metadata may be signed and cross-checked, never authoritative.

### 11.3. What If the Signature Matches Yet the Key Is Revoked?

When a secret is revoked, tags produced by the client can still be **mathematically valid**. Yet the verifier must reject **based on key status** before or after calculation depending on the pipeline; never issue an authenticated principal. This illustrates that **MAC equality is not the entirety of authentication policy**.

## 12. Testing Expected Signature with Known-Answer Vectors

To isolate HMAC primitive bugs from HTTP canonicalization bugs, test JCA directly with a standard test vector.

### 12.1. RFC 4231 — HMAC-SHA256 Test Case 1

~~~text
Key:    20 bytes, every byte is 0x0b
Data:   ASCII "Hi There"
Expected HMAC-SHA256 hex (64 chars):
b0344c61d8db38535ca8afceaf0bf12b
881dc200c9833da726e9376c2e32cff7
~~~

The two hex lines are wrapped **for display only**; join them into one continuous 64-character string.

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.HexFormat;

byte[] key = new byte[20];
Arrays.fill(key, (byte) 0x0b);

byte[] data = "Hi There".getBytes(StandardCharsets.US_ASCII);
byte[] expected = ExpectedHmacSha256.calculate(key, data);

String expectedHex =
        "b0344c61d8db38535ca8afceaf0bf12b"
      + "881dc200c9833da726e9376c2e32cff7";

if (!expectedHex.equals(HexFormat.of().formatHex(expected))) {
    throw new AssertionError("RFC 4231 KAT failed");
}
~~~

This tests the **HMAC primitive** with message `Hi There`, **not** a canonical HTTP request. If this test PASSES while HTTP verification fails, inspect key provisioning, encoding, raw body, and canonical bytes rather than tweaking the HMAC formula.

### 12.2. KAT for the Expected Signature Decoder

Generate signature text from the reference tag:

~~~java
import java.util.Base64;

String signature = Base64.getUrlEncoder().withoutPadding()
        .encodeToString(expected);

if (signature.length() != 43) {
    throw new AssertionError("Wrong Base64URL tag length");
}
byte[] decoded = SignatureEncodingV1.decode(signature);

if (!Arrays.equals(expected, decoded)) {
    throw new AssertionError("Round-trip mismatch");
}
~~~

This test verifies encoding/decoding; real HTTP requests still require canonical request construction, key registry, freshness, and authorization.

## 13. Golden Tests to Pinpoint Expected ≠ Presented Bugs

A **golden fixture** for the client signer and server verifier should store all inputs permissible in a test environment:

~~~text
protocolVersion
keyId
testSecretBytesHex
method
rawPath / canonicalPath
rawQuery / canonicalQuery
signedHeaders: names + canonical values
rawBodyBytes
bodySha256Hex
canonicalText
canonicalBytesHex
expectedTagBytesHex
expectedSignatureBase64Url
~~~

Given the same fixture, both sides must produce:

~~~text
canonicalBytes_client == canonicalBytes_verifier
expectedTag_client == expectedTag_verifier
signature_client == Base64URL(expectedTag_verifier)
~~~

When debugging test failures, compare layer by layer:

1. Are secret bytes identical?
2. Do method/path/query follow the exact same protocol?
3. Do signed headers/metadata match in names/values/order?
4. Is the raw-body SHA-256 identical byte-for-byte?
5. Are the canonical request bytes identical (hex dump)?
6. Do HMAC algorithm/key ID/audience match policy?
7. Are tag bytes identical?
8. Is the signature encoded/decoded under the right version?

Never confuse "strings that look alike" with "identical UTF-8 bytes". CRLF/LF, Unicode NFC/NFD, trailing spaces, and percent-encoding all yield different tags.

### 13.1. Expected Signature Must Be Rebuilt from the Server-Received Request

Do not only test `calculate(secret, canonicalTextFromClient)` where every line was declared by the client. You must test:

~~~text
HTTP client -> gateway -> HTTP adapter -> verifier -> handler
~~~

The verifier must extract signed fields from the **request at the agreed boundary**, reconstruct canonical bytes, compare tags, and the handler must execute the exact verified method/resource/body.

## 14. Reverse Proxies, Gateways, and Parser Differentials

### 14.1. Why Do Two Sides Share a Secret Yet Tags Still Mismatch?

A proxy/gateway may:

- Strip a `/public` prefix before forwarding the path.
- Add/remove trailing slashes or decode `%2F` into slashes.
- Reorder/merge query parameters; handle duplicates differently.
- Change `Host`/authority or translate HTTP/2 ↔ HTTP/1.1.
- Normalize header values, merge duplicate headers, or alter `Content-Type`.
- Parse/reserialize JSON, changing whitespace/key order.
- Decompress the body or alter content encoding.

If the client signs the **pre-transform request** while the backend computes expected over the **post-transform request**, the HMAC fails despite sharing the exact same secret and algorithm.

### 14.2. Two Valid Trust Architectures

**Verifier at gateway:** Verify HMAC on the external request prior to rewrites. Then the gateway passes the trusted principal and request context over a protected internal channel. The backend must block bypass and distrust Internet-declared identity headers. Rules mapping external signed resources to internal handlers must be tightly controlled.

**Verifier at backend:** The gateway must preserve signed fields verbatim or apply a **contract-specified** mapping that client and verifier both reconstruct identically. Never trust caller-sent `X-Original-URI` or `X-Forwarded-Host`; if proxy metadata is used, the proxy must strip client values and secure the path to the verifier.

### 14.3. Example: Prefix Rewrite

~~~text
Client signs:       POST /public/v1/orders/42
Gateway forwards:   POST /v1/orders/42
Backend re-signs:   POST /v1/orders/42
~~~

If the contract signs the external path, the backend's expected tag **differs** from the presented tag. The fix is not trying both paths until one matches, but rather:

- Placing the verifier before rewriting; **or**
- Defining a trusted canonical path mapping applied identically before both signing and verification under an explicit version, proving the router executes the right resource.

### 14.4. Risk of Valid HMAC on One Request Yet Handler Processes Another

More dangerous than a tag mismatch is when the verifier uses the raw path while the router decodes and resolves dot segments differently:

~~~text
Signed raw path:     /v1/tenants/A/%2E%2E/B/orders/42
Router executes:     /v1/tenants/B/orders/42
~~~

A matching MAC on the raw path **does not prove** the authorized resource matches what the handler executes. Parse → canonicalize → route → authorize must agree. In the simple V1 contract, reject percent-encoding and dot-segment ambiguity prior to verification.

## 15. Distinguishing a Valid Expected Signature from Authorization

Consider:

~~~http
DELETE /v1/tenants/tenant-B/orders/42 HTTP/1.1
X-Key-Id: tenant-A-client-k3
X-Timestamp: 1790000000
X-Nonce: 6bfb21974a08417199273b09ca49a3ec
X-Signature: <valid-tag-under-tenant-A-secret>
~~~

A legitimate client A holding a valid secret can compute a **valid** tag for any canonical request it chooses, including a request targeting tenant B's resource.

Distinguish:

| Layer | What Is Proven |
| --- | --- |
| Format validation | Whether the presented tag is syntactically valid |
| Expected HMAC comparison | Request was signed by a party knowing the key record's secret |
| Key policy | Credential is active with matching algorithm/audience/lifetime |
| Timestamp/nonce | Request is fresh and not replayed |
| **Authorization** | Whether principal is allowed to perform the action on this tenant/resource |
| Business validation | Whether state transition, amount, status, and idempotency are valid |

If the key record belongs to tenant A, a matching tag does not authorize deleting tenant B's order. The server must check the registry's principal/scopes against the tenant/resource determined by trusted routing and policy. Never trust self-declared `X-Role` or `X-Tenant-Id` as authorization sources, even if those headers were signed.

## 16. Test Matrix for Computing the Expected Signature

### 16.1. Primitive, Secret, and Encoding

| Test | Action | Expected |
| --- | --- | --- |
| RFC 4231 KAT | Key `0x0b` × 20, data `Hi There` | Expected HMAC-SHA256 matches vector |
| Same K + same M | Compute expected twice | Identical tag bytes |
| Different K | Flip one secret byte, keep M | Old tag fails against new expected |
| Different M | Flip one message byte, keep K | Old tag fails |
| Empty message | Empty canonical bytes in primitive test | HMAC returns full tag, no exception |
| Hex-decoded key vs UTF-8 string | Provision same secret string with different encoding | Tags differ, catches provisioning bug |
| HMAC-SHA256 tag length | Expected `byte[32]` | PASS |
| HMAC-SHA384 record | Tag must be `byte[48]` | Never silently fall back to HMAC-SHA256 |
| Null signature | Missing header | Reject |
| 42-char signature | Missing 1 char | Reject |
| 44-char signature | Extra 1 char | Reject per V1 |
| Standard Base64 `+`/`/` | Sent instead of Base64URL | Reject |
| Base64URL padding `=` | Padding appended | Reject per unpadded V1 |
| Noncanonical Base64URL | Decoder might accept redundant representation | Re-encode check rejects |
| Truncated signature | Decodes to fewer than 32 bytes | Reject |
| Duplicate signature header | Two headers with same name (different casing) | Adapter rejects |
| Partial tag comparison | Prefix-only check | Test catches implementation flaw |

### 16.2. Canonical Request and HTTP Semantics

| Test | Action | Expected |
| --- | --- | --- |
| Valid canonical text | Same method/path/query/header/body | HMAC matches |
| Method tampering | `POST` → `DELETE`, keep tag | HMAC fails or contract rejects |
| Path tampering | `/orders/42` → `/orders/43` | HMAC fails |
| Trailing slash | `/orders` → `/orders/` | V1 rejects non-canonical input |
| Encoded slash | `%2F` in path | V1 rejects |
| Dot segments | `/a/../b` | V1 rejects |
| Query value tampering | `dryRun=false` → `dryRun=true` | HMAC fails |
| Query reorder | `a=1&b=2` and `b=2&a=1` | V1 canonical query matches |
| Duplicate query key | `tenant=A&tenant=B` | V1 rejects |
| Empty query present | `/path?` | V1 rejects; distinct from absent query |
| Signed header tampering | `Content-Type` other than `application/json` | V1 rejects |
| Timestamp tampering | Change `X-Timestamp`, keep tag | HMAC fails |
| Nonce tampering | Change `X-Nonce`, keep tag | HMAC fails |
| Key ID tampering | Change `X-Key-Id`, keep tag | Rejected by record/MAC |
| Body change | Flip one raw JSON byte | Body digest/HMAC fails |
| JSON reserialization | Change key order/whitespace | Digest changes, tag mismatches |
| LF vs CRLF | Change canonical line delimiter | Expected differs |
| Extra trailing LF | Append `0A` byte to canonical text | Expected differs |
| UTF-8 vs other charset | Canonical bytes differ | Expected differs |
| Unsigned telemetry | Change unsigned `User-Agent` | MAC may stay valid; never use for security |
| False body hash header | Declare old digest, send new body | Verifier hashes body itself and rejects |

### 16.3. Policy, Replay, Gateway, and Authorization

| Test | Action | Expected |
| --- | --- | --- |
| Unknown key ID | No record in registry | Reject |
| Revoked key | Valid tag with old secret | Reject on status |
| Wrong audience | Billing credential sent to orders | Reject |
| Algorithm downgrade | Caller requests `none` | Reject |
| Rotation | k2/k3 both valid during overlap | Each key ID uses its own secret |
| Key ID swapped keeping tag | k2 tag with k3 header | Reject |
| Timestamp expired | Valid MAC, outside window | Reject freshness |
| Future timestamp | Exceeds clock skew | Reject |
| Replay sequential | Send same nonce twice | Second request rejected |
| Replay concurrent | Two verifier instances receive same nonce | Atomic store allows at most one |
| Replay store unavailable | Store timeout | Fail-closed for sensitive policy |
| Gateway path rewrite | External path differs from internal path | Shared signing boundary or reject |
| Gateway body rewrite | JSON reserialized | Expected differs, or verify prior to rewrite |
| Proxy changes framing | HTTP/1.1 ↔ HTTP/2 | Body bytes/semantics match contract |
| Host/authority altered | Gateway routes to different service | Audience/routing policy rejects |
| Header parser differential | Duplicate `X-Key-Id` | Reject |
| Authenticated tenant A → tenant B | Valid tag, unauthorized | Authorization rejects |
| Duplicate business request | New request, new nonce, same event | Idempotency handles duplicate effect |

## 17. Real-World Scenario: Expected Tag Differs Despite Valid Secret

A partner reports that the client computed a valid signature, yet the server returns authentication errors when calling the API behind a reverse proxy:

~~~text
External: POST /public/v1/orders/42?dryRun=false
Internal: POST /v1/orders/42?dryRun=false
~~~

The client used `partner-a-k3`'s secret to sign the external canonical path `/public/v1/orders/42`. The backend computed expected HMAC using the internal path `/v1/orders/42`.

**Symptom:** HMAC-SHA256 primitive KAT PASSES on both sides; key/secret match; expected and presented tags still differ.

**Root cause:** Canonical bytes **differ on the path line** due to gateway rewriting, not an HMAC algorithm bug.

**Fix:** Place verification at the gateway before rewriting, or publish an exact versioned path-mapping contract with trusted proxy metadata and verify the final route. Never try a list of prefixes until a tag matches.

**Lesson:** When troubleshooting, compare canonical bytes **before** inspecting tag contents. If message bytes differ, tweaking tag comparison can never produce a secure signature match.

### 17.1. Another Incident: Tag Matches Yet Request Is Rejected

The client resends the exact same request with the same timestamp and nonce. The server computes expected HMAC and sees the **tag matches**, yet the replay store already recorded the nonce from the first attempt.

**Right outcome:** Reject the request as a replay. Never relax replay policy or delete the nonce to make the request "succeed".

If the client needs to retry a business operation, it must follow an explicit retry/idempotency policy, sign a fresh request with a fresh nonce when appropriate, and let the business layer prevent duplicate effects.

## 18. Common Implementation Mistakes

### 18.1. Trusting a Client-Declared Expected Signature

A client can supply the exact same string in two headers and make comparison succeed. There is zero authentication value unless expected is recomputed by the server using a trusted secret.

### 18.2. Looking Up Secrets by Tag Instead of Key ID

Trying every secret in the store until a tag matches creates an oracle, increases load, and confuses principal/key status. Look up the exact key ID, enforce policy, and avoid arbitrary fallback.

### 18.3. Using Caller-Sent Raw Canonical Text

The caller could sign one canonical string while the handler processes different data. The verifier must construct canonical bytes from the actually received HTTP request under a unified parser policy.

### 18.4. Trusting a Body Digest Header Without Hashing the Raw Body

If an attacker alters the body while keeping the declared digest, the verifier would check HMAC over the stale digest while ignoring the payload. Always hash the actual body bytes.

### 18.5. Multi-Decoding Path/Query or Ignoring Duplicate Keys

Verifier and router could pick different resources/parameters. Choose a versioned canonicalization contract, reject ambiguity, or prove equivalence across both layers.

### 18.6. Comparing Signatures as Strings or Prefixes Only

Never use `startsWith`, compare a few hex characters, or allow arbitrary encodings. Pick one format, strict-decode, and compare full tag bytes.

### 18.7. Treating a Valid MAC as Complete Authentication

The credential could be revoked; the timestamp could be expired; the nonce could be reused. Check all states before creating an authenticated principal.

### 18.8. Recording the Nonce Before Verifying

An attacker could send a forged tag carrying a legitimate request's nonce to consume its replay entry. Record the nonce after MAC and freshness checks using an atomic operation.

### 18.9. Using Unsigned Tenant/Role Headers for Authorization

Even when the MAC passes on other signed fields, a caller can inject or alter headers outside HMAC coverage. Identity and permissions must come from the trusted principal and policy.

### 18.10. Trying Multiple Normalizations Until a Signature Passes

This papers over bugs while breaking canonicalization boundaries. Fix the signer/verifier/gateway contract rather than adding an uncontrolled list of fallbacks.

## 19. Hands-on Exercises

### Exercise 1 — Compute Expected Tag from a Known Vector

Use Java 17 to compute HMAC-SHA256 for the 20-byte `0x0b` key and ASCII message `Hi There`. Compare tag bytes with the RFC 4231 vector. Encode the tag in Base64URL and test `SignatureEncodingV1` round-trip decoding.

### Exercise 2 — Build a Verifier for a JSON Request

Take sample request `POST /v1/orders/42?dryRun=false`. Provision a fixed 32-byte test secret in your test. Build canonical bytes from the **request seen by the server**, compute the expected tag with `ExpectedHmacSha256.calculate`, and compare against the presented signature. Flip one byte of the body and verify the old tag is rejected.

### Exercise 3 — Canonicalization Negative Tests

Send `/v1/orders/42/`, `/v1/%2E%2E/admin`, `tenant=A&tenant=B`, and `a=1&&b=2` sequentially. Explain why V1 rejects them **before** treating them as supported canonical requests.

### Exercise 4 — Key Rotation

Create a mock registry with k2 and k3, each having its own secret; client signs with k2 then changes the key ID header to k3. Verifier must pick secret k3 and reject the old tag. Then sign properly with k3 and test a revoked key.

### Exercise 5 — Concurrent Replay

Simulate two verifiers receiving the **exact same signed request** near-simultaneously. Let both compute expected HMAC successfully, then apply a shared atomic nonce gate. Prove at most one request proceeds.

### Exercise 6 — Gateway Rewrite

Configure a gateway rewriting `/public/v1/orders` to `/v1/orders`. Compare canonical paths at client, gateway, and backend, and pick the proper verification point. Also test duplicate HTTP headers and reserialized JSON bodies.

### Exercise 7 — Authentication vs. Authorization

Tenant A's client presents a valid HMAC tag to `/v1/tenants/B/orders/42`. Build a test verifying: valid signature, valid timestamp/nonce, principal is A, yet authorization denies `DELETE` because the resource belongs to B.

## 20. Expected Signature Implementation Checklist

- [ ] Verifier receives the **actual request** at a clear trust boundary; never trust client-declared canonical strings.
- [ ] HTTP parser/gateway checks framing, header duplicates, sizes, content encoding, and ambiguities.
- [ ] Key ID is strictly parsed and looked up as **exactly one permitted server-side record**.
- [ ] MAC algorithm/encoding/version/audience are chosen by server contract and key registry, never caller choice.
- [ ] Shared secret is decoded in its exact storage format, protected in a secret manager, and never logged.
- [ ] Method/path/query/header canonicalization is versioned, backed by unit/golden tests, and aligned with routing.
- [ ] SHA-256 body digest is **recomputed by the server** over exact raw body bytes; never trust a digest header alone.
- [ ] Canonical bytes use UTF-8, LF, exact field order, and no-final-LF per contract.
- [ ] `X-Signature` is parsed as a single value, strict 43-char unpadded Base64URL for full-tag HMAC-SHA256.
- [ ] Verifier computes expected HMAC via `Mac` and compares full tag bytes via `MessageDigest.isEqual`.
- [ ] Never try multiple secrets, algorithms, or normalizations to "rescue" a failing signature.
- [ ] Timestamp/nonce are HMAC-protected; freshness window and clock skew are explicitly checked.
- [ ] Replay store is shared, atomic put-if-absent, with TTL covering the entire validity period of the request.
- [ ] Key rotation/revocation enforce explicit statuses, lifetimes, audits, and accurate cache invalidation.
- [ ] Gateway does not alter signed semantics outside the contract; proxy metadata is trusted only when set by a trusted proxy.
- [ ] Emit principal **after authentication**, enforce authorization by action/resource/tenant before handler.
- [ ] Idempotency protects business logic even when callers retry using fresh nonces.
- [ ] Maintain RFC 4231 KAT, golden canonical bytes, signature format fuzzing, tampering tests, and e2e gateway tests.
- [ ] Logs/responses never leak secrets, full sensitive signed requests, key registry data, or personal body data.

## 21. Self-Check Questions

1. **Where does the expected signature come from?** The server computes it itself using a trusted secret and canonical request bytes from the received request.
2. **Is the presented signature trusted once parsing succeeds?** No; it must be compared against the expected tag and pass all other policy checks.
3. **Can the client's `X-Canonical-Request` be used to compute expected?** Not without verifying it matches the exact request the handler will execute.
4. **Why must the body digest be recomputed on the server?** To detect body tampering while keeping a previously declared header digest unchanged.
5. **How long is an HMAC-SHA256 expected tag?** 32 full bytes; 43 characters in unpadded Base64URL.
6. **Why compare bytes rather than strings?** To eliminate representation differences and use a comparison suitable for cryptographic values.
7. **Should multiple keys be tried until HMAC matches?** No. Key ID must identify a single record/secret under explicit policy.
8. **What if the key is revoked yet the expected tag matches?** Reject because the credential is no longer permitted.
9. **Why can a valid signature still be a replay?** Because the same request/canonical bytes and secret produce the exact same HMAC, requiring timestamp/nonce store checks.
10. **When may a nonce be written to the replay store?** After verifying valid HMAC and passing appropriate freshness checks.
11. **Does a proxy rewriting the path affect the expected signature?** Yes, if the client signed a different representation than the verifier uses.
12. **Does a valid HMAC prove permission to delete another tenant's resource?** No; authorization must evaluate principal and resource.
13. **Why are golden tests of canonical bytes needed?** To separate HMAC primitive bugs from request canonicalization or proxy bugs.
14. **Can the client choose the MAC algorithm itself?** No; it is governed by server contract and key record.
15. **Does changing an unsigned tracing header necessarily change the MAC?** No; only components included in the canonical request are bound by HMAC.
16. **What if a request carries a fresh nonce for an already processed business event?** The replay gate may pass it, so idempotency must block duplicate effects.

## 22. References

- **RFC 2104 — HMAC: Keyed-Hashing for Message Authentication.** HMAC formula and principles.
- **RFC 4231 — Identifiers and Test Vectors for HMAC-SHA-224/256/384/512.** Known-answer tests for HMAC algorithms.
- **NIST FIPS 198-1 — The Keyed-Hash Message Authentication Code (HMAC).** HMAC mechanism reference.
- **RFC 3986 — Uniform Resource Identifier (URI): Generic Syntax.** URI path, query, and percent-encoding foundations.
- **RFC 9110 / RFC 9112 — HTTP Semantics / HTTP/1.1.** Header fields, message semantics, and related parsing.
- **Java SE 17 — `javax.crypto.Mac`, `javax.crypto.spec.SecretKeySpec`, `java.security.MessageDigest`, `java.util.Base64`.** Java APIs for computing expected HMAC and checking tag bytes.

**Conclusion:** **Computing the expected signature is the step where the verifier independently proves that the received request matches an HMAC tag generated with a valid credential's secret.** What matters most is not merely calling `Mac.doFinal`, but selecting a trusted key, accurately reconstructing canonical bytes, hashing the exact raw body, strictly decoding the presented signature, and comparing full tag bytes. Even after the MAC matches, timestamp/nonce, key lifecycle, gateway/router mappings, and authorization must all be verified before executing business logic.
