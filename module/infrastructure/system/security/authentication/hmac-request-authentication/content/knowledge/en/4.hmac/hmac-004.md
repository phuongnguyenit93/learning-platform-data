# Message input: Which bytes does HMAC actually sign?

## 1. What is message input?

In HMAC, the **message input** is the **byte sequence** passed into the algorithm alongside the secret key. When choosing HMAC-SHA256:

```text
signatureBytes = HMAC-SHA256(secretKeyBytes, messageBytes)
```

The algorithm does not know whether `messageBytes` is JSON, an HTTP path, a header, or a multi-line string. It only processes bytes. Two sides using **the same key but differing by a single input byte** will almost certainly obtain two different MACs. Conversely, if an important piece of information is **not included in the message input**, HMAC does not protect it.

This lesson belongs to the **HMAC** chapter of module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`. The module scope is designing **HTTP request authentication using HMAC with a shared secret and a canonical request**, which may include method, URI, headers, and body per the signing contract; followed by signature verification, replay protection with timestamp/nonce, key rotation, and testing through proxies/gateways. Specifically, the **Message input** lesson answers three questions:

1. **What data should be signed?** Which components of an HTTP request determine server behavior?
2. **How is data converted into bytes?** Do client and server build the exact same message, in the same order, with the same encoding?
3. **How do we ensure the processed data matches the signed data?** Does any HTTP layer, gateway, or framework alter the representation before or after verification?

For example, if a client builds:

```text
message = UTF8("POST\n/v1/payments\n100000")
mac     = HMAC-SHA256(K, message)
```

then only the method, path, and the string `100000` are protected inputs. This signing approach is **insufficient** for a real payment request: the recipient account, currency, query string, content type, and many business attributes may all remain unbound to the MAC.

## 2. Distinguishing message, key, digest, and signature

| Component | Role | Included in message input? |
| --- | --- | --- |
| **Secret key** | Symmetric secret key used to compute HMAC. | **No**: the key is an independent parameter of HMAC; do not concatenate the secret into the message. |
| **Message bytes** | Authenticated data encoded per the signing contract. | **This is the input** that both sides must reproduce identically. |
| **Body digest** | Value of `SHA-256(bodyBytes)`; condenses the body into a fixed-length string for inclusion in the canonical message. | **Yes, if specified by the contract**; the server must compute the digest itself from the received body bytes. |
| **HMAC output** | 32-byte MAC for HMAC-SHA256. | Do not place the MAC inside the message being signed; the MAC is sent for the receiver to verify. |
| **Signature encoding** | E.g., 64 lowercase hex characters or Base64 of the 32-byte MAC. | It is how the **MAC is transported**, not a method for building message input. |
| **Key ID** | Indicates which secret the server should use. | **Should be signed** to prevent undetected tampering with the key-selection context. |

Structurally, HMAC-SHA256 is defined from SHA-256 via two keyed hash operations:

```text
HMAC(K, m) = H((K' XOR opad) || H((K' XOR ipad) || m))
```

Here `m` is the **message input**; `K'` is the key processed to match SHA-256's block size. Applications typically **do not implement** this formula themselves and instead call a vetted library, such as Java's `Mac.getInstance("HmacSHA256")`. What the application must design carefully is how `m` is constructed.

HMAC provides **integrity and verification that the signer knows the secret** for the covered components. HMAC **does not encrypt content**, **does not automatically prevent replay**, and **does not replace authorization**. HTTPS/TLS is still required for transport confidentiality and server authentication.

## 3. From HTTP request to canonical message

An HTTP request does not inherently provide a single, stable byte sequence across all clients, frameworks, and proxies. For example, HTTP/1.1 and HTTP/2 have different framing and header representations; gateways may also rewrite paths, queries, compress, decompress, or normalize headers. Therefore, you should define a **canonical request**: a structured representation of the signed components.

```mermaid
flowchart TD
    A["HTTP request: method, target, headers, body"] --> B["Select fields per signing contract"]
    B --> C["Extract raw path/query and specified header values"]
    B --> D["Extract actual body bytes being processed"]
    D --> E["SHA-256(bodyBytes)"]
    C --> F["Assemble canonical message in a versioned format"]
    E --> F
    F --> G["UTF-8 canonical message → messageBytes"]
    G --> H["HMAC-SHA256(secret, messageBytes)"]
    H --> I["Encode MAC: hex/Base64 for transmission"]
```

The **signing contract** must be part of the protocol between client and server, never implicitly inferred from how a framework formats `toString()`. Both sides must agree on:

- **Signed fields:** HTTP method, scheme/authority or audience, path/query, headers affecting semantics, body digest, timestamp, nonce, key ID.
- **Order and structure:** where each field appears; how missing vs. empty values differ; a clear version and delimiter.
- **Encoding:** UTF-8 for the canonical string; whether digest and MAC use hex or Base64; whether casing is significant.
- **Canonicalization:** whether raw path or decoded path is used; whether query params are sorted or kept in order; how percent-encoding, whitespace, and duplicate headers are handled.
- **Verification boundary:** body bytes before/after decompression; which party performs signing/verification when an API gateway is present; which request the application executes.

### Choosing message components

| HTTP component | Why it usually needs signing | Example if omitted |
| --- | --- | --- |
| Method | Changes operation type, e.g., `GET` → `DELETE`. | Same URI but different action. |
| Path | Identifies the API and resource. | `/accounts/A` → `/accounts/B`. |
| Query | Can alter filters, mode, currency, or business logic. | `?currency=VND` → `?currency=USD`. |
| Authority/audience | Binds the signature to the intended service/host/environment. | Reusing a staging signature in production when two environments share a secret. |
| Content-Type and related headers | Governs how the payload/tenant/context is interpreted. | Same bytes interpreted differently by the handler. |
| Body bytes or digest | Protects the payload sent to the API. | Changing `amount` or `account`. |
| Timestamp + nonce | Binds anti-replay metadata to the signature. | Replacing nonce/timestamp without re-signing. |
| Key ID and signing version | Binds key-selection context and format. | Shifting key ID/algorithm/version into another context. |

You do not necessarily need to sign **every** HTTP header. Some headers legitimately change through proxies, such as `Connection`, `Transfer-Encoding`, or `Content-Length`. Only fields in the contract are protected by HMAC; unsigned fields must be reviewed for security impact or protected by other controls.

## 4. Illustrative signing contract: HMAC-REQUEST-V1

Consider a payment request:

```http
POST /v1/payments?currency=VND&mode=instant HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: merchant-key-2026-11
X-Timestamp: 2026-11-28T02:05:00Z
X-Nonce: 8pwG5Qj0S5hGQH2F8OZTKA
X-Signature: <64 lowercase hex characters>

{"account":"A123","amount":100000}
```

This is a **self-defined illustrative contract**, not a default format for HTTP or all APIs. `X-Signature` carries the final signing output and **must not** be included in the message input to avoid a circular dependency.

Suppose version `HMAC-REQUEST-V1` specifies:

1. `POST` is the uppercase method; `/v1/payments?currency=VND&mode=instant` is the **raw request target**: raw path concatenated with `?` and raw query in the order received. Do not decode/re-encode or auto-sort query parameters.
2. `https://api.example.test` is the **allowed origin** determined by client configuration and trusted server routing; if authority is signed, it must be verified to match the actual service handling the request.
3. `Content-Type` is allowed to be strictly `application/json` with **one** value. `X-Key-Id`, `X-Timestamp`, and `X-Nonce` are likewise single-valued headers with constrained syntax.
4. `bodyBytes` are the payload bytes after HTTP transfer framing is stripped, **before JSON parsing or content modification**. SHA-256 is applied directly to these bytes; the digest is signed as **64 lowercase hex characters**. The server hashes the received body itself.
5. Every canonical line is UTF-8, joined by a line feed `LF` (`0A` byte), with **no trailing `LF`**. Signed header names are lowercase. Use the prefix `HMAC-REQUEST-V1` to fix the format version.
6. Canonical fields are syntax-validated so they cannot contain `CR`, `LF`, or control characters that break structure; reject ambiguous requests such as duplicate signed headers. The HMAC key is looked up by key ID from a trusted key store, never taken from the request.

Under this contract, the message *prior to UTF-8 encoding* is:

```text
HMAC-REQUEST-V1
POST
https://api.example.test
/v1/payments?currency=VND&mode=instant
content-type:application/json
x-key-id:merchant-key-2026-11
x-timestamp:2026-11-28T02:05:00Z
x-nonce:8pwG5Qj0S5hGQH2F8OZTKA
<64 lowercase hex chars of SHA-256(bodyBytes)>
```

The last line is a **digest placeholder**, not a literal string with `<`/`>` in a real message. `signature = hex(HMAC-SHA256(secret, UTF8(canonical)))`.

### Delimiter unambiguity

A format like `method + path + body` without explicit lengths or clear delimiters can produce the **exact same concatenated string** from two different sets of inputs:

```text
("ab", "c")  → "abc"
("a", "bc")  → "abc"
```

Adding `LF` between fields solves this example **only if** fields cannot contain `LF` or the contract defines standard escaping/length-prefixing. If a header value were allowed to contain newlines, the concatenated string could become ambiguous again. Additionally, you must distinguish an **absent** field from a **present but empty** field if the server treats the two cases differently.

The practical solution is a strict schema: fixed field count, fixed ordering, constrained field syntax, and a parser that rejects ambiguous values. Length-prefixed formats or HTTP signing standards can be used when extensibility is required, though both sides must still agree on a specific version.

## 5. Byte-level: tiny changes produce a different signature

Several pairs look similar yet have **different input bytes**:

| Two representations | Difference to note |
| --- | --- |
| `{"a":1}` vs. `{ "a": 1 }` | Added spaces in JSON; when signing raw body bytes, the digest differs. |
| `{"a":1,"b":2}` vs. `{"b":2,"a":1}` | Different JSON key order; semantically equivalent objects, but different bytes. |
| `?a=1&b=2` vs. `?b=2&a=1` | Different query order; some servers also handle repeated params in order. |
| `/files/a%2Fb` vs. `/files/a%2fb` | Different percent-encoding bytes; a router may decode them identically. |
| `/café` (UTF-8) vs. percent-encoded form | Using raw target vs. decoded path produces different bytes. |
| `Content-Type: application/json` vs. `application/json; charset=utf-8` | Different header value; may alter parsing behavior. |
| String ending with `LF` vs. no trailing `LF` | Differs by 1 byte (`0A`), producing a different MAC. |
| UTF-8 vs. UTF-16LE for the same string | Different bytes; both client and server must fix UTF-8. |

For Unicode, the same visually displayed word can have multiple normalization forms (e.g., an accented character encoded as a single code point vs. a base character + combining mark). When **signing raw body bytes**, the two forms are two distinct messages. Never let the client normalize one way while the server normalizes another. If a problem genuinely requires canonical JSON/Unicode, you must publish **a single canonicalization scheme enforced and tested by both sides**, then sign that exact representation.

**Do not hash a parsed and re-serialized body** unless the signing contract explicitly specifies full canonical JSON rules. With raw body signing, the server must use the exact bytes received and ensure the business handler processes those exact bytes (or an unaltered snapshot).

### Empty body and absent body

The contract must also handle requests without a payload. Under the option of always signing the body digest:

```text
SHA-256(empty byte array)
= e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
```

If the application distinguishes `no body` from `Content-Length: 0`, the contract must specify that distinction. Under the sample contract, both cases have a 0-length `bodyBytes` unless the HTTP adapter intentionally includes another signed component.

## 6. Java 17+ example: building message bytes, signing, and verifying

The code below demonstrates the **message input construction point** decoupled from an HTTP framework. The server must draw parameters from the **actual received request**, never using a canonical string sent by the client. The HTTP adapter layer must reject duplicate signed headers, CR/LF injection, abnormal paths, oversized bodies, and any request version violating the contract before calling this code.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacMessageInputDemo {
    private static final HexFormat HEX = HexFormat.of();

    // Parameters must be a snapshot from the request, per contract.
    public static byte[] messageBytes(
            String method,
            String origin,
            String rawTarget,
            String contentType,
            String keyId,
            String timestamp,
            String nonce,
            byte[] bodyBytes) throws GeneralSecurityException {

        if (!"POST".equals(method)
                || !"https://api.example.test".equals(origin)
                || rawTarget == null || !rawTarget.startsWith("/")
                || !isVisibleAscii(rawTarget)
                || rawTarget.contains("#")
                || !"application/json".equals(contentType)
                || keyId == null || !keyId.matches("[A-Za-z0-9._-]{1,128}")
                || timestamp == null
                || !timestamp.matches("\\d{4}-\\d{2}-\\d{2}T\\d{2}:\\d{2}:\\d{2}Z")
                || nonce == null || !nonce.matches("[A-Za-z0-9_-]{16,128}")
                || bodyBytes == null) {
            throw new IllegalArgumentException("Invalid canonical request fields");
        }

        byte[] bodyDigest = MessageDigest.getInstance("SHA-256")
                .digest(bodyBytes);
        String canonical = String.join("\n",
                "HMAC-REQUEST-V1",
                method,
                origin,
                rawTarget,
                "content-type:" + contentType,
                "x-key-id:" + keyId,
                "x-timestamp:" + timestamp,
                "x-nonce:" + nonce,
                HEX.formatHex(bodyDigest));
        // The canonical string is UTF-8 encoded, with no trailing LF.
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static boolean isVisibleAscii(String text) {
        for (int i = 0; i < text.length(); i++) {
            char c = text.charAt(i);
            if (c < 0x21 || c > 0x7E) {
                return false; // Disallow spaces, CR, LF, control chars, or raw non-ASCII
            }
        }
        return true;
    }

    public static byte[] sign(byte[] secret, byte[] messageBytes)
            throws GeneralSecurityException {
        Mac hmac = Mac.getInstance("HmacSHA256");
        hmac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return hmac.doFinal(messageBytes);
    }

    public static boolean verify(
            byte[] secret, byte[] messageBytes, String suppliedHex)
            throws GeneralSecurityException {
        if (suppliedHex == null || !suppliedHex.matches("[0-9a-f]{64}")) {
            return false;
        }
        byte[] expected = sign(secret, messageBytes);
        byte[] supplied = HEX.parseHex(suppliedHex);
        return MessageDigest.isEqual(expected, supplied);
    }

    public static void main(String[] args) throws Exception {
        // Fixed key ONLY for demo data, never for real use.
        byte[] demoSecret = HEX.parseHex(
                "000102030405060708090a0b0c0d0e0f"
              + "101112131415161718191a1b1c1d1e1f");
        byte[] originalBody = "{\"account\":\"A123\",\"amount\":100000}"
                .getBytes(StandardCharsets.UTF_8);

        byte[] originalMessage = messageBytes(
                "POST",
                "https://api.example.test",
                "/v1/payments?currency=VND&mode=instant",
                "application/json",
                "merchant-key-2026-11",
                "2026-11-28T02:05:00Z",
                "8pwG5Qj0S5hGQH2F8OZTKA",
                originalBody);
        String signature = HEX.formatHex(sign(demoSecret, originalMessage));

        System.out.println("Message bytes: " + originalMessage.length);
        System.out.println("Valid: " + verify(
                demoSecret, originalMessage, signature)); // true

        byte[] changedBody = "{\"account\":\"A123\",\"amount\":900000}"
                .getBytes(StandardCharsets.UTF_8);
        byte[] changedMessage = messageBytes(
                "POST",
                "https://api.example.test",
                "/v1/payments?currency=VND&mode=instant",
                "application/json",
                "merchant-key-2026-11",
                "2026-11-28T02:05:00Z",
                "8pwG5Qj0S5hGQH2F8OZTKA",
                changedBody);
        System.out.println("Changed body valid: " + verify(
                demoSecret, changedMessage, signature)); // false
    }
}
```

The code above is intentionally minimal to isolate **message construction**. In a real system, HTTP checks must be stricter: validate percent-encoding, allowed routes, duplicate queries/headers, actually parseable canonical timestamps, active key IDs, and body size/type. The `rawTarget` value must come from an HTTP stack API that preserves the signed form; for instance, `URI.getRawPath()` and `URI.getRawQuery()` can help on the client side, but must be tested when frameworks/proxies decode URLs. Additionally, the body must remain immutable after verification or the handler must process the exact verified byte snapshot.

To test the HMAC-SHA256 primitive in isolation (distinct from testing canonical formatting), test vector **RFC 4231, case 1** uses a 20-byte key of `0x0b` and the ASCII message `Hi There`:

```text
HMAC-SHA256 = b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7
```

If the library produces the right HMAC for the test vector yet real requests still fail with a signature mismatch, the cause almost always lies in **message bytes, the contract, or the HTTP path**, not in the HMAC algorithm.

## 7. Verification: the receiver must recompute message input

Recommended server flow:

1. **Validate incoming HTTP:** enforce body size limits, validate method/target syntax, reject duplicate signed headers or headers with inconsistent interpretations. Never re-parse the body and hash the re-serialized version.
2. **Determine service scope:** look up the key ID in a trusted credential store and check key validity, audience, and allowed routes; keys from other environments/tenants must be rejected.
3. **Independently build canonical message:** take the method, raw target, defined headers, and `SHA-256(bodyBytes)` **from the request received by the server**. Never trust unverified `messageBytes` or `bodyHash` supplied by the client as source of truth.
4. **Compute HMAC:** use the corresponding secret, compare the properly formatted MAC using a timing-leak-resistant function such as `MessageDigest.isEqual`. Reject on mismatch.
5. **Check replay protection:** timestamp must fall within the allowed window; the nonce is signed and must be recorded using an **atomic insert-if-absent** operation in a shared store once the signature is valid.
6. **Authorization and execution:** signature verification is only authentication; proceed to check permissions for the action/resource, then process the **exact verified body and target**.

For example, the server may receive a previously seen nonce when a client resends an intact request. **Message input and HMAC are still valid**, yet the **replay check must reject it**. If a request is intercepted and forwarded ahead of the original request, a nonce store generally only accepts whichever arrives first; hence TLS channel protection and server authentication remain necessary to mitigate relay scenarios.

A multi-instance system needs a shared nonce store with atomic operations; keeping nonces in each node's local memory permits replay against other nodes.

### Are timestamp and nonce signed or only checked?

**Both must be done.** If the nonce or timestamp is not in the message input, an attacker can alter them without breaking the HMAC. If they are in the message input but the server **does not verify** the timestamp window or previously used values, a verbatim request can still be replayed. You might specify a maximum skew of ±5 minutes and a nonce TTL long enough to cover the entire acceptance period, though exact values depend on system requirements.

## 8. How do proxies/gateways alter message input?

In deployment:

```text
Client
  ── TLS ──> API Gateway
               ├─ rewrite URL?
               ├─ normalize header?
               ├─ decompress payload?
               └─ forward ──> Backend verifier / handler
```

The server must establish a clear **signing boundary**: whether the canonical request is verified at the gateway or backend, ensuring the signed data matches what the application executes. Common failure modes:

- **Path/query rewrite:** client signs `/v1/files/a%2Fb`, proxy turns it into `/v1/files/a/b`; or proxy reorders query params. The MAC may differ even if the app considers both paths equivalent.
- **Header normalization:** client signs `Content-Type` with whitespace/parameters, while the gateway normalizes it differently. When signing multiple headers, define exact value-extraction rules; never trust client-supplied `X-Forwarded-Host`.
- **Compression/encoding:** client signs a compressed body while backend hashes the decompressed body, or vice versa. Both sides must agree on the payload bytes at the signing and processing points.
- **HTTP/1.1 vs. HTTP/2:** framing and method/path/header representations differ, yet the canonical message must match per contract.
- **Authority mismatch:** client signs one hostname/tenant, while gateway routes to another service. The server must check that the signed origin/audience **matches trusted routing**, not just a caller-provided string.

Never fix mismatches by **dropping the body, URI, or important headers from message input**. Fix the contract and adapters so both sides produce identical canonical bytes, or move verification to an appropriate boundary and forward the authentication result over a protected channel with trusted authorization.

## 9. Essential tests

Create a **golden fixture** containing a sample HTTP request, body bytes, full canonical string, expected MAC, and key ID. Validate the same fixture across client, gateway, and backend; combine with tests that mutate **one field at a time**:

| Case | Expected result |
| --- | --- |
| Same key, same canonical message bytes, HMAC-SHA256 algorithm. | Produces identical 32-byte MAC; verification succeeds. |
| Body differs by one byte, even adding a space in JSON. | Body digest and MAC change; old signature fails. |
| Method, path, query, query order, or signed authority changed. | Old signature fails or request is rejected before verification. |
| Signed `Content-Type`, key ID, timestamp, or nonce altered. | Old signature fails. |
| Header outside the signing contract modified. | MAC **may remain valid**; review whether the header affects business logic or security. |
| Input contains CR/LF, duplicate signed headers, or invalid raw target. | Parser/adapter rejects ambiguous request. |
| One version has trailing `LF` on canonical message, another does not. | Different MAC: catches byte-concatenation mismatch. |
| Client uses hex, server expects Base64; or disallowed uppercase hex. | Rejected on signature format; encoding must match. |
| Client signs JSON before serializing, server hashes received body bytes. | May produce MAC mismatch; sign the actually transmitted bytes. |
| Gateway decompresses/transcodes or rewrites URL before verifier. | End-to-end fixture through gateway detects signed vs. processed byte drift. |
| Expired timestamp or reused nonce, even with valid MAC. | Replay protection rejects. |
| Key rotation: revoked key ID or wrong scope. | Rejected; never blindly try all keys. |
| Valid MAC but client lacks permission for the operation. | Authorization rejects. |

When investigating `401 Invalid signature`, log **canonical version, key ID, error category, request ID, and body digest/length if data policy permits**; never log shared secrets or sensitive tokens. You may compare canonical strings in a controlled test environment, but avoid writing sensitive bodies to production logs.

### Applied exercise

Given a request with a JSON body and a valid signature, step through:

1. Change `"amount":100000` to `"amount":100001`, recompute the digest, and test the old signature.
2. Swap the order of two query parameters without re-signing.
3. Pass the body through middleware that parses and re-serializes with extra whitespace, then compare input bytes on both sides.
4. Send the exact same request twice within the timestamp window to observe HMAC and nonce store results separately.
5. Route the request through a proxy with path rewriting and record exactly which field changes before reaching the verifier.

For each task, document: **input bytes**, canonical string, MAC, replay/authorization outcome, and the exact reason for acceptance or rejection. Never look only at the final HTTP status code.

## 10. Message input design checklist

- [ ] Signing contract specifies exact protected fields, version, order, encoding, and delimiters; avoids ambiguous concatenation.
- [ ] Method, URI/path/query, service/audience, semantically significant headers, and body are signed or bound by equivalent security controls.
- [ ] Secret key is an independent parameter to HMAC; key ID is validated and key scope/rotation are controlled.
- [ ] Body hash is computed on the exact bytes processed by the server; empty body, encoding, compression, and JSON normalization are explicitly defined.
- [ ] Server reconstructs message input from the received request and compares signatures with a timing-safe function; fails closed on errors.
- [ ] Timestamp/nonce are signed fields checked for replay via a shared, atomic nonce store.
- [ ] Adapter/gateway rejects duplicate headers, CR/LF injection, invalid request-targets, and untrusted forwarding metadata.
- [ ] Golden fixtures and negative tests cover URI, headers, body, proxy rewrites, encoding, replay, key rotation, and authorization.

**Key point:** The security of HMAC request authentication depends heavily on **selecting the right data and converting it into the exact same byte sequence on both client and server**. HMAC cannot detect changes to data omitted from the message input, and a valid MAC alone does not prove a request is fresh or the caller is authorized. Canonical request, end-to-end HTTP rules, replay protection, and authorization must work together consistently.
