# Mutated body: payload integrity in HMAC HTTP authentication

## 1. What does a mutated body mean?

A **mutated body** is a situation where the payload bytes the client used to **compute the signature** differ from the bytes the server **verifies or processes**. Under a signing contract that protects the body, changing even a single byte alters the body digest and normally invalidates the old HMAC signature.

This lesson belongs to the **Body canonicalization** chapter of module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`. The module covers authenticating HTTP requests via **HMAC with a shared secret** and a **canonical request** containing method, URI, headers, or body per contract; practicing signature verification, timestamp/nonce replay protection, key rotation, proxy/gateway testing, and distinguishing **authentication** from **authorization**.

Example payment request:

```http
POST /v1/payments HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: merchant-2026-11
X-Signature-Version: hmac-body-v1
X-Timestamp: 2026-11-28T02:05:00Z
X-Nonce: LV8sJq0U5E9ymx3VrdtKfA
X-Signature: <64 lowercase hex characters>

{"account":"A123","amount":100000}
```

The client signed a request with `amount=100000`. If the body is altered to `amount=900000`, gains a trailing newline, or middleware re-serializes JSON, the **payload bytes** seen by the server may differ. When the contract includes the body in the signed material, the server must **reject the old signature**. Conversely, if the contract signs only method and path **omitting the body**, HMAC cannot detect body tampering.

HMAC authenticates only **the bytes actually fed into the MAC computation**, not the entire HTTP request automatically. This lesson focuses on answering: *which body bytes are signed*, *which transformations are allowed*, and *how the handler processes the exact verified body*.

## 2. Body hash, canonical request, and MAC

A common contract hashes the body first and places the digest into the canonical message:

```text
bodyBytes      = payload bytes per contract
bodyDigest     = SHA-256(bodyBytes)
bodyDigestHex  = lowercaseHex(bodyDigest)
canonicalBytes = UTF8(method + LF + target + LF + signedHeaders
                      + LF + bodyDigestHex + ...)
macBytes       = HMAC-SHA256(sharedSecret, canonicalBytes)
signatureHex   = lowercaseHex(macBytes)
```

**`SHA-256(bodyBytes)` is an unkeyed hash**, not an HMAC. Anyone can recompute SHA-256 when the body changes. The digest is protected only when it is part of **`canonicalBytes` signed by HMAC**. Even if the client sends an `X-Body-Digest` header, the server must still hash the **actually received body** itself; it cannot blindly trust a client-declared digest.

These two JSON payloads have identical business meaning yet **different UTF-8 bytes**:

```json
{"account":"A123","amount":100000}
```

```json
{ "amount": 100000, "account": "A123" }
```

With **raw-body signing**, different whitespace and property order change the digest. Reusing the old signature produces a signature mismatch—the **expected result per contract**, not a cryptographic failure.

| Component | Role | Does not automatically guarantee |
| --- | --- | --- |
| `SHA-256(bodyBytes)` | Condenses payload bytes into a 32-byte digest. | Does not authenticate caller because there is no secret. |
| `HMAC-SHA256(secret, canonicalBytes)` | Binds body digest and signed fields to the shared secret. | Does not protect fields omitted from canonical; does not prevent replay on its own. |
| `X-Signature` | Transmits MAC result for server comparison. | Not a field included inside canonical itself. |
| Authorization | Verifies caller has permission on resource. | Cannot be inferred solely from a valid signature. |

Independent SHA-256 test vectors:

```text
SHA-256(empty byte array):
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855

SHA-256(UTF-8 bytes of "abc"):
ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad
```

## 3. Signing bytes at the proper HTTP boundary

HTTP involves multiple packaging and transformation layers:

```text
Client serializes payload
       |
       v
HTTP transport (chunked / HTTP/2 DATA frames)
       |
       v
Ingress / gateway (may rewrite or decompress)
       |
       v
HTTP adapter -> body snapshot -> HMAC verifier
                     +-------> business handler
```

This lesson adopts a **concrete illustrative contract**:

> **`bodyBytes` are the payload bytes after stripping HTTP transfer framing, prior to JSON parsing, charset conversion, or content transformation; the profile rejects `Content-Encoding`.**

**Transfer framing** (such as varying chunk splits in HTTP/1.1) can change while **payload bytes after unframing stay identical**: the digest must then remain identical. By contrast, `Content-Encoding: gzip` converts content into **compressed bytes**; post-decompression bytes normally differ from compressed bytes. One side signing pre-decompression while the other hashes post-decompression yields different MACs.

| Layer | Example | Contract rule |
| --- | --- | --- |
| Transfer framing | Chunked or HTTP/2 DATA frames. | Strip framing before hashing; do not sign chunk boundaries. |
| `Content-Encoding` | `gzip`/`br`. | Unsupported in this profile; reject instead of silently decompressing. |
| `Content-Type` | `application/json`. | Enforce one signed value and consistent parser. |
| Charset | UTF-8/UTF-16 or BOM. | Sign raw bytes prior to decoding; accept only declared encoding. |
| JSON serializer | Reordered keys, spacing, or escapes. | Never parse and re-serialize before hashing. |
| Handler | Reads HTTP request payload. | Use the **exact verified snapshot**, never a second body source. |

If an API needs to accept compressed bodies, publish a **versioned signature profile** clearly stating whether compressed or decompressed bytes are signed, signing `Content-Encoding`, bounding compressed/decompressed data, and ensuring the handler receives no different form. Never work around a mismatch by **dropping the body digest**.

## 4. Scenarios that mutate the body

| Scenario | Bytes or semantics changed? | Proper verification |
| --- | --- | --- |
| Change `amount` from `100000` to `900000`. | Changes bytes and business impact. | Digest differs; old HMAC must fail. |
| Add whitespace, `LF`/`CRLF` newline, or UTF-8 BOM. | Changes raw bytes, even if a parser ignores them. | Golden fixtures must store **bytes/hex**, not just parsed JSON. |
| Reorder JSON keys or pretty-print. | May represent same logical object yet bytes differ. | Client signs **final outgoing bytes**; server does not auto-fix. |
| Transcode charset UTF-8 → UTF-16. | Bytes differ; parser may interpret differently. | Verify before charset conversion; enforce encoding policy. |
| Gateway decompresses gzip. | Compressed and decompressed bytes differ. | Block `Content-Encoding` in this profile or define a new profile with explicit rules. |
| Middleware drains request stream before verifier. | Verifier may see empty bytes or missing data. | Capture body once, supply exact snapshot to both verifier and handler. |
| Form-urlencoded swaps `%20` for `+`. | May share logical value yet differ in raw bytes. | Sign raw form bytes or use a versioned canonical form. |
| Multipart rebuilt with a different boundary. | Boundary, CRLF, and part ordering change bytes. | Sign raw multipart bytes and preserve snapshot, or publish canonical multipart profile. |
| Body truncated or padded due to bad framing. | Received payload differs from signed data. | HTTP parser rejects ambiguous framing before HMAC. |
| Middleware mutates values **after HMAC verification**. | Handler uses a body differing from signed bytes. | Enforce TOCTOU-safe snapshot and forbid off-policy transforms. |

### Semantically identical JSON does not guarantee identical handling

These two strings:

```json
{"value":1}
```

```json
{"value":1.0}
```

may be treated by an application as nearly equivalent, yet differ in bytes and potentially in numeric type or precision after parsing. An even more ambiguous case:

```json
{"role":"user","role":"admin"}
```

Different JSON parsers may take the first property, last property, or reject duplicates. **HMAC over raw bytes can still be completely valid** for a semantically ambiguous body. Therefore, business validation must use **a parser with an explicit policy**, rejecting duplicate keys and invalid data where needed rather than assuming "valid MAC = safe JSON."

If two equivalent JSON representations must share the same signature, choose and publish a **dedicated JSON canonicalization scheme** (e.g., evaluate JCS, RFC 8785 where suitable), including rules for Unicode, numbers, duplicate keys, and encoding. You cannot call `Map.toString()` or serialize with an arbitrary library and assume it is cross-language canonical JSON.

## 5. Illustrative signing contract `HMAC-BODY-V1`

Assume an endpoint accepting only `POST /v1/payments` with a JSON body and no content compression:

```http
POST /v1/payments HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: merchant-2026-11
X-Signature-Version: hmac-body-v1
X-Timestamp: 2026-11-28T02:05:00Z
X-Nonce: LV8sJq0U5E9ymx3VrdtKfA
X-Signature: <64 lowercase hex characters>

{"account":"A123","amount":100000}
```

**`hmac-body-v1` is a mutually defined lesson contract**, not a default HTTP standard. Fixed rules:

1. **Method/target:** `POST`, raw target `/v1/payments`. The client signs the request target it actually sends; the server reconstructs it from the received request at the verification boundary.
2. **Trusted audience:** `https://api.example.test` comes from routing/ingress configuration and is matched against the credential. Never blindly trust client-supplied `Host` or `X-Forwarded-Host`.
3. **Signed `Content-Type`:** exactly one `Content-Type: application/json` in published format. `Content-Encoding` is unsupported. Adapter must reject duplicate signed headers, CR/LF, and ambiguous HTTP framing.
4. **Body:** UTF-8 JSON payload from 1 byte to 1 MiB in the example; SHA-256 is computed over body bytes **after stripping transfer framing, before parsing**. Handler uses **that exact snapshot**.
5. **Body digest:** `lowercaseHex(SHA-256(bodyBytes))` as a 64-character string in canonical; never use a client-declared hash instead of recomputing over actual body bytes.
6. **Key/version:** `X-Key-Id` and `X-Signature-Version` are both in canonical; server picks only one allowed secret/`HmacSHA256` algorithm for the route/tenant. No fallback on MAC failure.
7. **Timestamp/nonce:** sign both; second-precision UTC timestamp and random unpadded base64url nonce. Server **must** validate freshness and uniqueness after HMAC verification.
8. **Signature carrier:** `X-Signature` carries full **32-byte** HMAC-SHA256 encoded as **64 lowercase hex characters**; do not include the signature itself in canonical.
9. **Byte encoding:** canonical lines joined by **LF (`0A`)**, UTF-8 encoded, **no trailing LF**. Header names in canonical are lowercase.

Canonical message of the request:

```text
HMAC-BODY-V1
POST
https://api.example.test
/v1/payments
content-type:application/json
x-key-id:merchant-2026-11
x-signature-version:hmac-body-v1
x-timestamp:2026-11-28T02:05:00Z
x-nonce:LV8sJq0U5E9ymx3VrdtKfA
<64 lowercase hex characters of SHA-256(bodyBytes)>
```

The last line is a **placeholder** to be replaced with the actual digest (never sign `<`/`>`). Signature:

```text
canonicalBytes = UTF8(canonicalRequest)
macBytes       = HMAC-SHA256(sharedSecret, canonicalBytes)
signatureHex   = lowercaseHex(macBytes)
```

Changing even one body byte alters the **final digest line**, causing the old MAC to mismatch. Method/target and other signed headers are also bound, preventing a payment POST signature from being reused on another request merely by editing the URL.

## 6. Do not sign one body and send another

**Correct order** on the client:

1. Construct business data and serialize **once** into the final outgoing bytes.
2. Determine method, raw URI/target, signed header values, timestamp, and nonce.
3. Compute SHA-256 over **those exact body bytes**, build canonical message, and compute HMAC.
4. Send the **exact same body byte array** and headers used during signing, without modifying payload after `Mac.doFinal`.

Error-prone code:

```java
// Unsafe for interoperability:
byte[] bytesToSign = jsonLibraryA.serialize(payload);
String signature = sign(bytesToSign);
httpClient.sendJson(payload); // May serialize differently from signed bytes.
```

Principled approach:

```java
byte[] bodyBytes = serializeOnce(payload);
String signature = sign(bodyBytes);
httpClient.sendBytes(bodyBytes); // Signed snapshot.
```

If you need to add a field, change an amount, change charset, reformat JSON, or gzip after signing, **recompute digest and signature** under the appropriate profile. The same applies server-side: never verify over bytes A while letting the business handler process bytes B.

## 7. Java 17+: demonstrating body-tampering detection

The following snippet is a **standalone** Java 17 program comparing three cases: original body, body with modified business value, and JSON body with modified formatting. It uses `MessageDigest.getInstance("SHA-256")` for the body and JCA `Mac.getInstance("HmacSHA256")` for the canonical request, comparing MACs with `MessageDigest.isEqual`.

**Intentional scope:** the demo class focuses on **body integrity**; it verifies version/key scope and signature, yet **does not implement timestamp freshness, nonce store, HTTP header parser, or authorization**. Later sections cover those controls. Timestamp and key data in `main` are for repeatable testing only, **not how production keys/timestamps are generated**.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.HexFormat;
import java.util.Set;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class BodyMutationDemo {
    private static final HexFormat HEX = HexFormat.of();
    private static final String VERSION = "hmac-body-v1";
    private static final String ORIGIN = "https://api.example.test";
    private static final String TARGET = "/v1/payments";

    // Byte array cloned on creation and retrieval:
    // prevents callers from mutating the snapshot after signing.
    public record Request(
            String method, String rawTarget, String trustedOrigin,
            String contentType, String keyId, String version,
            String timestamp, String nonce, byte[] body,
            String signatureHex) {
        public Request {
            body = body == null ? null : body.clone();
        }
        @Override
        public byte[] body() {
            return body == null ? null : body.clone();
        }
    }

    public record Credential(
            String keyId, byte[] secret, boolean active,
            String audience, Set<String> allowedVersions) {
        public Credential {
            secret = secret == null ? null : secret.clone();
        }
        @Override
        public byte[] secret() {
            return secret == null ? null : secret.clone();
        }
    }

    public static String sha256Hex(byte[] body)
            throws GeneralSecurityException {
        return HEX.formatHex(
                MessageDigest.getInstance("SHA-256").digest(body));
    }

    public static byte[] canonicalBytes(Request r)
            throws GeneralSecurityException {
        String message = String.join("\n",
                "HMAC-BODY-V1",
                r.method(),
                ORIGIN,
                r.rawTarget(),
                "content-type:" + r.contentType(),
                "x-key-id:" + r.keyId(),
                "x-signature-version:" + r.version(),
                "x-timestamp:" + r.timestamp(),
                "x-nonce:" + r.nonce(),
                sha256Hex(r.body()));
        return message.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] computeMac(byte[] secret, Request r)
            throws GeneralSecurityException {
        // Algorithm determined solely by server profile.
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(canonicalBytes(r));
    }

    public static Request signForDemo(Request r, byte[] secret)
            throws GeneralSecurityException {
        String signature = HEX.formatHex(computeMac(secret, r));
        return new Request(r.method(), r.rawTarget(), r.trustedOrigin(),
                r.contentType(), r.keyId(), r.version(),
                r.timestamp(), r.nonce(), r.body(), signature);
    }

    public static boolean verifyMacOnly(Request r, Credential key)
            throws GeneralSecurityException {
        if (r == null || key == null || r.method() == null
                || r.rawTarget() == null || r.trustedOrigin() == null
                || r.contentType() == null || r.keyId() == null
                || r.version() == null || r.timestamp() == null
                || r.nonce() == null || r.body() == null
                || r.signatureHex() == null) return false;

        // Contract preconditions outside HMAC:
        if (!"POST".equals(r.method())
                || !TARGET.equals(r.rawTarget())
                || !ORIGIN.equals(r.trustedOrigin())
                || !"application/json".equals(r.contentType())
                || !VERSION.equals(r.version())
                || !r.keyId().equals(key.keyId())
                || !key.active()
                || !ORIGIN.equals(key.audience())
                || key.allowedVersions() == null
                || !key.allowedVersions().contains(VERSION)
                || key.secret() == null || key.secret().length < 32
                || r.body().length == 0 || r.body().length > 1_048_576
                || !r.nonce().matches("[A-Za-z0-9_-]{22,128}")
                || !r.signatureHex().matches("[0-9a-f]{64}")) {
            return false;
        }
        try {
            Instant.parse(r.timestamp()); // Demo checks parse syntax only.
        } catch (DateTimeParseException invalid) {
            return false;
        }

        byte[] supplied = HEX.parseHex(r.signatureHex());
        byte[] expected = computeMac(key.secret(), r);
        return MessageDigest.isEqual(expected, supplied);
    }

    public static Request replaceBody(Request original, byte[] changed) {
        return new Request(original.method(), original.rawTarget(),
                original.trustedOrigin(), original.contentType(),
                original.keyId(), original.version(), original.timestamp(),
                original.nonce(), changed, original.signatureHex());
    }

    public static void main(String[] args) throws Exception {
        // FIXED TEST KEY: never use in production.
        byte[] testSecret = new byte[32];
        for (int i = 0; i < testSecret.length; i++) {
            testSecret[i] = (byte) (i + 1);
        }
        Credential key = new Credential("merchant-2026-11",
                testSecret, true, ORIGIN, Set.of(VERSION));

        byte[] original = (
                "{\"account\":\"A123\",\"amount\":100000}")
                .getBytes(StandardCharsets.UTF_8);
        Request unsigned = new Request("POST", TARGET, ORIGIN,
                "application/json", key.keyId(), VERSION,
                "2026-11-28T02:05:00Z", "LV8sJq0U5E9ymx3VrdtKfA",
                original, "");
        Request signed = signForDemo(unsigned, testSecret);

        byte[] changedAmount = (
                "{\"account\":\"A123\",\"amount\":900000}")
                .getBytes(StandardCharsets.UTF_8);
        byte[] sameMeaningDifferentBytes = (
                "{ \"amount\": 100000, \"account\": \"A123\" }")
                .getBytes(StandardCharsets.UTF_8);

        Request changed = replaceBody(signed, changedAmount);
        Request formatted = replaceBody(signed, sameMeaningDifferentBytes);

        System.out.println("Original MAC valid: "
                + verifyMacOnly(signed, key));        // true
        System.out.println("Modified amount valid: "
                + verifyMacOnly(changed, key));       // false
        System.out.println("Reformatted JSON valid: "
                + verifyMacOnly(formatted, key));     // false
        System.out.println("Original body digest: "
                + sha256Hex(original));
        System.out.println("Modified body digest: "
                + sha256Hex(changedAmount));
    }
}
```

In the demo, a new `Request` created via `replaceBody` keeps the **old body's signature**. That tests the exact condition where a body was altered in transit; the verifier computes the new digest, builds new canonical bytes, and returns `false`.

**Never use `verifyMacOnly` as production middleware:** it does not check timestamp windows, claim nonces, or handle parser/duplicate headers, key management, authorization, or ingress body sizing. Production must include the controls detailed in the following sections. `MessageDigest.isEqual` avoids comparing MACs with `String.equals`, yet HTTP handling, credential lookup, and rate limiting must also be securely designed.

### What if the body is changed and re-signed with a valid secret?

If a caller **holds a valid shared secret** and intentionally changes `amount` from 100000 to 900000 **before signing**, the new MAC will still succeed. That is not an HMAC bug: HMAC verifies **the request was genuinely produced by someone holding the secret**, not whether the amount is valid or whether the caller is authorized. The server still needs **authorization, payment limits, business validation, and auditing**.

## 8. Streamed request bodies: hash and snapshot exactly once

In web servers, the request body is often a one-way `InputStream`. A common pitfall:

```java
// Flawed if stream does not support reset:
byte[] digest = sha256(requestInputStream);
byte[] handlerBytes = requestInputStream.readAllBytes(); // May be empty!
```

Here verifier and handler no longer observe the same body. For small bounded payloads, **capture once, hash simultaneously, and pass that exact snapshot to the handler**:

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;

public final class BodyCapture {
    public record BodySnapshot(byte[] bytes, byte[] sha256) {
        public BodySnapshot {
            bytes = bytes.clone();
            sha256 = sha256.clone();
        }
        @Override public byte[] bytes() { return bytes.clone(); }
        @Override public byte[] sha256() { return sha256.clone(); }
    }

    public static BodySnapshot readBodyOnce(InputStream input, int maxBytes)
            throws IOException, GeneralSecurityException {
        if (maxBytes < 0) throw new IllegalArgumentException("maxBytes");
        MessageDigest sha256 = MessageDigest.getInstance("SHA-256");
        ByteArrayOutputStream saved = new ByteArrayOutputStream();
        byte[] chunk = new byte[8192];
        int count;
        while ((count = input.read(chunk)) != -1) {
            if (count > maxBytes - saved.size()) {
                throw new IOException("Body exceeds limit");
            }
            saved.write(chunk, 0, count);
            sha256.update(chunk, 0, count);
        }
        return new BodySnapshot(saved.toByteArray(), sha256.digest());
    }
}
```

`sha256.update` and `saved.write` receive **the exact same byte chunks**, not decoded/reformatted data. After HMAC and replay checks pass, the handler parses **`BodySnapshot.bytes()`** under the same policy. For large bodies, do not buffer unboundedly in RAM: use protected temporary storage or bounded streaming-to-durable-buffer, verify everything before side effects, and replay **the exact frozen bytes** to the handler.

**Never perform partial business processing before reading and verifying the full stream.** For example, do not insert CSV rows into a database while computing HMAC at the end: if the signature fails, business effects have already occurred. Enforce byte limits, timeouts, backpressure, and protect against decompression bombs or infinite streams.

## 9. Proxies/gateways and TOCTOU bugs: verified body is not the processed body

**TOCTOU (Time-of-check to time-of-use)** in this context is the gap between **checking HMAC on body A** and **the application consuming body B**. If a transformation happens in between, a valid signature on A **does not prove** B is authenticated content.

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway / proxy
    participant V as HMAC verifier
    participant H as Business handler

    C->>G: POST + raw body + signed headers
    Note over G: Any rewrite/decompress?
    G->>V: Request + body snapshot
    V->>V: SHA-256(body) + canonical request + HMAC
    alt Invalid signature
        V-->>C: Reject
    else Valid signature
        V->>V: Timestamp + atomic nonce claim
        V->>H: Verified identity + SAME body snapshot
        H->>H: JSON parse + authorization + business rules
        H-->>C: Response
    end
```

Required principles:

- If the **gateway verifies HMAC before modifying the body**, the gateway must define clearly which content is verified and forward only trusted identity/context to the backend. The backend must block direct access and self-declared `X-Authenticated-Client` headers.
- If the **backend verifies HMAC**, the gateway must not silently transform the raw body in an off-contract way; otherwise the system needs a signing version over a **logical representation** canonicalized identically on both sides.
- The request parser must handle **framing, `Content-Length`/`Transfer-Encoding`, duplicate headers, `Content-Encoding`, and size** before the verifier trusts the body snapshot. HMAC does not replace HTTP request smuggling/desync checks.
- The **verified snapshot** must be immutable or protected from tampering. In Java, `byte[]` arrays are mutable; across layers or threads, use copies/immutable wrappers or equivalent safeguards, never exposing mutable references.
- The handler must not re-read an exhausted `InputStream` or a body re-serialized by the framework into new bytes; if a JSON object is needed, parse from **the exact verified snapshot** and apply schema validation.
- Never use an Internet-sent `X-Original-Body-Hash` header as "proof" of the original body unless the gateway binds it via a trusted channel and signed data.

### Concrete example: gateway decompresses before verifier runs

```text
Client:
  Content-Encoding: gzip
  body bytes = gzip(JSON)
  signs SHA-256(gzip(JSON))

Gateway:
  decompresses -> JSON bytes

Backend:
  computes SHA-256(JSON) -> differs from client-signed digest
```

This is a **contract/signing-boundary mismatch**, not something to fix by ignoring the digest or verifying against a self-declared hash. Under this lesson's `hmac-body-v1`, requests carrying `Content-Encoding` must be rejected immediately. To support gzip, publish a new profile and test end-to-end at the exact compression/decompression points.

### Tracking errors without leaking data

Useful metrics include signature version, route, whether `Content-Encoding` was allowed, body size, mismatch type (canonical, MAC, timestamp, nonce), gateway hop, and SDK version. **Never log shared secrets, full raw signatures, or sensitive bodies.** To compare bytes between client and gateway, use **non-sensitive test fixtures** with digest/hex bytes and diagnostic tools in controlled test environments.

## 10. HMAC body integrity does not replace replay, key policy, or authorization

Suppose the body and all signed headers are **unchanged** when resent:

```text
same bodyBytes -> same bodyDigest
same canonical fields -> same canonicalBytes
same secret -> same valid HMAC
```

HMAC itself **cannot detect that a valid request has been replayed**. Therefore, `X-Timestamp` and `X-Nonce` must **be signed** and **independently checked** by the server:

1. **Timestamp freshness:** parse exact UTC/format, check time window (e.g., ±5 minutes), and synchronize node clocks.
2. **Nonce uniqueness:** generate a strong random nonce on the client; server uses **atomic insert-if-absent** for `(keyId, nonce)` in shared storage. If the nonce already exists, reject even when HMAC passes.
3. **TTL:** with a ±5-minute window, a nonce accepted at a 5-minute-future timestamp can remain valid for nearly 10 minutes from first receipt; choose a TTL over 10 minutes (e.g., 11 minutes) with a safety margin and consistent clock-skew policy.
4. **Order:** claim nonce only after HMAC passes so invalid-MAC requests cannot easily exhaust the nonce store. If the nonce store or secret store fails, **fail closed**, never defaulting to accept.

Replay protection also does not prove the request is authorized. A client holding a valid secret can **re-sign a new body**; HMAC confirms the request came from that client, yet whether `amount=900000` is permitted is **business validation and authorization**.

**Key rotation and signature version:**

- `X-Key-Id` selects the credential from a trusted store; check active/revoked status, tenant, audience, service/route scope, and allowed signing versions.
- Old and new keys may overlap during transition, yet **each request uses exactly one key ID**. Never try every secret or HMAC algorithm until one matches.
- Switching from raw-body signing to canonical JSON signing or adding gzip support **is a signing-contract change**: it requires a new signature version and corresponding golden fixtures; rotating secrets alone does not fix canonicalization mismatches.
- If a secret is compromised, revoke/rotate the key immediately; never treat changing the body digest algorithm as a substitute.
- HTTPS/TLS remains required for transport confidentiality and server identity verification; HMAC **does not encrypt payloads**.

## 11. Test matrix for mutated bodies

A **golden fixture** suite should store test secrets, method, raw target, signed headers, **body bytes in hex or test binary files**, body SHA-256, canonical UTF-8 bytes, expected HMAC, and verification results. Avoid storing only parsed JSON objects, which lose whitespace, BOM, or encoding evidence.

| Test case | Expected result |
| --- | --- |
| Original request, active key, complete headers, exact body, fresh nonce. | Valid MAC, freshness/replay pass; proceeds to authorization. |
| Change `amount=100000` to `900000`, keep MAC. | **Reject** because body digest and canonical bytes change. |
| Append a space, newline, or CRLF after JSON, keep MAC. | **Reject** under raw-body contract, even if JSON parses identically. |
| Reorder keys or pretty-print JSON, keep MAC. | **Reject** because body bytes differ. |
| Compute hash from parsed-and-re-serialized JSON instead of sent body. | Signature mismatch; fix client/verifier to use snapshot bytes. |
| Client signs UTF-8 yet HTTP library sends UTF-16 or adds BOM. | Signature mismatch or rejected by charset policy. |
| Bodyless request to endpoint requiring non-empty JSON. | Rejected by profile/body-size validation. |
| Body exceeding 1 MiB per demo limit. | Rejected before exhausting resources or causing side effects. |
| HTTP/1.1 chunked with different chunk sizes, identical payload bytes. | **Same body digest** after dechunking; HMAC can succeed. |
| Gzip body sent to profile disallowing `Content-Encoding`. | Rejected per contract; never auto-decompress to rescue signature. |
| Gateway decompresses or rewrites JSON before backend verifier. | Test detects mismatch; re-align sign/verify boundaries. |
| Multipart with new boundary yet equivalent logical part content. | Raw bytes differ; old HMAC mismatches. |
| Body stream already drained by middleware, handler sees empty. | Test catches snapshot loss; capture/verify/replay exact bytes. |
| Verify HMAC on bytes A while handler processes bytes B. | **Disallowed**; integration test prevents TOCTOU. |
| JSON with duplicate keys; parser A takes first, parser B takes last. | Reject ambiguous schema or enforce identical tested parser semantics. |
| `Content-Type` changed, or a signed header appears twice. | Signature fails or parser rejects ambiguous headers. |
| Alter method, URI, key ID, or signature version while keeping body/MAC. | Rejected by canonical MAC or key/profile/route policy. |
| Valid MAC yet expired timestamp or reused nonce. | Replay protection rejects. |
| Valid MAC yet revoked key or wrong service/tenant. | Credential policy rejects. |
| Valid MAC, fresh nonce, yet caller lacks permission to create transaction. | **Authorization rejects**. |

### Practice exercises

1. Run `BodyMutationDemo`: record the original body's digest, the modified-amount body's digest, and `verifyMacOnly` results for all three cases.
2. Append exactly **one `0A` byte** at the end of the JSON body and explain why a JSON parser may still accept it while the old MAC fails.
3. Pretty-print JSON **after signing**; fix the client to serialize once and send the exact signed byte array.
4. Send the same payload bytes over HTTP/1.1 chunked with two different chunk splits; compare SHA-256 at the post-unframing boundary.
5. Simulate a gateway decompressing gzip before the backend hashes; explain why `SHA-256(gzip(JSON))` and `SHA-256(JSON)` mismatch, and propose a versioned contract if gzip is required.
6. Have the handler re-read `InputStream` after the verifier; observe the empty body. Replace with single-capture snapshotting and pass that snapshot to the handler.
7. Replay a valid-MAC request with the same nonce. Explain why **integrity** passes while **replay check** must fail.
8. Re-sign a body with a high `amount` using the client's valid key, then apply permission and limit policies; distinguish a **valid signature** from an **authorized transaction**.

## 12. Secure implementation checklist

- [ ] Signing contract has an explicit **signature version**, specifying at which boundary body bytes are taken, hash algorithm, digest encoding, canonical schema, and MAC algorithm.
- [ ] Protect method, raw target/URI, trusted audience, signed headers, and **body digest**, rather than signing only the hash without request context.
- [ ] Server independently hashes **actually received body bytes**, never trusting caller-declared digests and never parsing/re-serializing before hashing under raw-body contracts.
- [ ] Distinguish HTTP transfer framing from content compression; specify `Content-Encoding`, `Content-Type`, charset, BOM, JSON schema, and empty bodies.
- [ ] Client **serializes once and sends exact signed bytes**; HTTP middleware must not alter the body after signing.
- [ ] Server captures **one bounded snapshot**, verifies everything prior to business execution; handler uses that exact snapshot without off-contract decoding/transforms.
- [ ] Guard against TOCTOU using immutable snapshots/copies or secure storage; never reuse an exhausted stream.
- [ ] HTTP ingress consistently handles size limits, timeouts, ambiguous framing, duplicate signed headers, and proxy rewrites.
- [ ] For gzip, multipart, canonical JSON, or special streaming, define **separate profiles** and test client, gateway, verifier, and handler with golden byte fixtures.
- [ ] HMAC is compared bytewise with an appropriate function; key ID/version are allowlisted, with key rotation, revocation, and scope enforced.
- [ ] Timestamp and nonce are both signed, checked for freshness, and atomically claimed in shared storage, failing closed on security-dependency failure.
- [ ] After HMAC authentication, enforce authorization, business validation, appropriate idempotency, and server-verifying HTTPS/TLS.

**Key takeaway:** When a **body is mutated**, HMAC detects the change only if **the exact body bytes or their digest are inside the signed canonical request**, and the server recomputes the digest from **the same byte snapshot the handler will consume**. JSON whitespace, charsets, compression, stream consumption, or gateway rewrites can all alter bytes even when business semantics appear unchanged. A versioned signing contract, clear body boundaries, TOCTOU controls, and end-to-end testing are the foundation of integrity protection; replay, key policy, and authorization must still be verified independently.
