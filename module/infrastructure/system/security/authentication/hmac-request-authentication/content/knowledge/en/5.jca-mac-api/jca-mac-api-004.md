# Mac.update in Java: Incrementally Updating HMAC Data

In Java, `javax.crypto.Mac` is an API in the **Java Cryptography Architecture (JCA/JCE)** for computing a **Message Authentication Code (MAC)** using a secret key. With the `HmacSHA256` algorithm, `Mac` uses SHA-256 inside HMAC, but the output is a **keyed** authentication code, unlike the unkeyed SHA-256 of `MessageDigest`.

The **`Mac.update(...)`** method feeds additional bytes into the ongoing HMAC state. It lets you process a message in multiple parts without concatenating them into a single large byte array. This is an essential skill when building **HMAC request authentication**: the client and verifier must compute the same signature from a **canonical request** consisting of method, URI, signed headers, and body digest according to an agreed contract.

This lesson belongs to the **JCA Mac API** chapter of module **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION**. It focuses on using `Mac.update` with the proper lifecycle and exact bytes, while situating it within request authentication, timestamp/nonce replay protection, key rotation, proxy/gateway handling, and the distinction between authentication and authorization.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain the differences among `Mac.init`, `Mac.update`, `Mac.doFinal`, and `Mac.reset`.
2. Use all four `update` input forms: single byte, full byte array, array slice, and `ByteBuffer`.
3. Demonstrate that consecutive `update` calls are equivalent to passing the concatenated byte sequence once, provided byte order and boundaries remain unchanged.
4. Write Java 17 code to compute HMAC-SHA256 for a line-by-line canonical request, compare signatures, and verify against a public test vector.
5. Avoid state, charset, delimiter, body byte, thread-safety, and gateway pitfalls that cause signature mismatches.

## 2. Mac Object Lifecycle

~~~mermaid
flowchart TD
    A["Mac.getInstance(\"HmacSHA256\")"] --> B["Mac.init(secretKey)"]
    B --> C["Mac.update(chunk 1)"]
    C --> D["Mac.update(chunk 2, ...)"]
    D --> E["Mac.doFinal(): MAC bytes"]
    E --> F{"Sign next message?"}
    F -->|Yes, same key| C
    F -->|Change key| B
    F -->|No| G["Done using"]
~~~

~~~java
Mac mac = Mac.getInstance("HmacSHA256");
mac.init(new SecretKeySpec(secretBytes, "HmacSHA256"));
mac.update(part1);
mac.update(part2);
byte[] tag = mac.doFinal();
~~~

Key points to remember:

| API | Meaning | Effect on State |
| --- | --- | --- |
| `Mac.getInstance("HmacSHA256")` | Selects appropriate algorithm/provider | Creates an object **without an initialized key**. |
| `mac.init(secretKey)` | Configures the HMAC key; can re-initialize with another key | Prepares initial state for a message. |
| `mac.update(bytes)` | Feeds additional bytes into the ongoing HMAC message | Does **not** return a signature yet; may be called multiple times. |
| `mac.doFinal()` | Finalizes HMAC over all fed bytes | Returns MAC bytes, then resets object to the state after the most recent `init`. |
| `mac.reset()` | Discards fed data and returns to the post-`init` state | **Keeps** the configured key; does not erase the key from memory. |
| `mac.getMacLength()` | MAC output length in bytes | For standard HmacSHA256, **32 bytes**. |

**Crucial example:** calling `mac.update(A)`, `mac.update(B)`, then `mac.doFinal()` produces the HMAC of **A concatenated with B**. If you call `doFinal()` right after A, and then call `update(B)` and `doFinal()`, those are **two independent messages**, no longer `HMAC(A || B)`. `doFinal` is also not encryption; the output can be represented as Base64 or hex for header transmission.

In practice, create **one separate `Mac` per signing operation** or use clear instance management. `Mac` is stateful; never assume a single instance is safe when multiple threads call `update` concurrently. Sharing an instance across concurrent requests easily mixes bytes across requests, producing wrong signatures or hard-to-reproduce failures.

## 3. Four Overloads of Mac.update

Java provides the following ways to feed bytes:

| Method | Data Fed into HMAC | When to Use? |
| --- | --- | --- |
| `update(byte input)` | Exactly one byte | Adding an exact delimiter such as LF (`0x0A`). |
| `update(byte[] input)` | All bytes in the array | Small message already available in a byte array. |
| `update(byte[] input, int offset, int len)` | `len` bytes starting at index `offset` | Using the actual chunk read from a buffer, avoiding trailing unused buffer space. |
| `update(ByteBuffer input)` | Bytes from `position()` up to `limit()` | Data in NIO/direct buffers; position advances to limit. |

### 3.1. Feeding a Single Byte

~~~java
mac.update("POST".getBytes(StandardCharsets.UTF_8));
mac.update((byte) '\n');  // Exactly one LF byte
mac.update("/v1/payments".getBytes(StandardCharsets.UTF_8));
~~~

This produces the byte sequence equivalent to `UTF8("POST\n/v1/payments")`. If the signing contract specifies LF, do not substitute `System.lineSeparator()`: on Windows, the default line separator is CRLF (two bytes `0D 0A`), which differs from LF (`0A`). Even one different byte changes the signature completely.

### 3.2. Feeding a Full Array

~~~java
byte[] canonicalBytes =
    "POST\n/v1/payments".getBytes(StandardCharsets.UTF_8);
mac.update(canonicalBytes);
byte[] tag = mac.doFinal();
~~~

Never call `String.getBytes()` without specifying a charset. An HTTP signing contract must declare how text is converted to bytes, typically UTF-8. Strings that look identical can produce different bytes if Unicode normalization or encoding differs on either side.

### 3.3. Feeding a Slice of an Array: offset and len

~~~java
byte[] buffer = "XXPOSTYY".getBytes(StandardCharsets.UTF_8);
mac.update(buffer, 2, 4); // Feeds only the four bytes "POST"
~~~

**`offset` is the starting index and `len` is the byte count**, not the ending index. For instance, `update(buffer, 2, 4)` selects indices 2, 3, 4, and 5. With a reusable stream-reading buffer, you must pass **the actual number of bytes just read** to avoid accidentally signing leftover bytes from a previous read.

~~~java
byte[] chunk = new byte[8192];
int n;
while ((n = inputStream.read(chunk)) != -1) {
    if (n > 0) {
        mac.update(chunk, 0, n);
    }
}
byte[] tag = mac.doFinal();
~~~

This stream-reading loop depicts a protocol that **HMACs the entire byte stream directly**. In an HTTP signing contract where the body is represented by `SHA-256(body)` in the canonical request, reading the body should use **`MessageDigest.update(chunk, 0, n)`**, finalize with `digest()`, and then feed the **body hash string** into `Mac.update` along with the other canonical fields. Do not accidentally HMAC both the raw body and the body hash if the contract does not ask for both.

### 3.4. Feeding a ByteBuffer

~~~java
byte[] data = "POST\n/v1/payments"
    .getBytes(StandardCharsets.UTF_8);
ByteBuffer buffer = ByteBuffer.wrap(data);

mac.update(buffer);
// After update: buffer.position() == buffer.limit().
byte[] tag = mac.doFinal();
~~~

`Mac.update(ByteBuffer)` consumes the **remaining bytes** (`remaining()`), starting at the current `position()` and ending before `limit()`. It mutates the buffer's **position**, so you cannot assume a second `update(buffer)` call will feed the same data again; once `position` equals `limit`, zero bytes remain.

If another component still needs to read from the original position, create a view with an independent position:

~~~java
ByteBuffer source = ByteBuffer.wrap(data); // Initial position is 0.
ByteBuffer forMac = source.asReadOnlyBuffer();
mac.update(forMac); // Consumes forMac's position.
// source's position remains 0, unaffected by this update.
~~~

A `ByteBuffer` may be a heap buffer or a direct buffer. What matters is **position/limit**, not where the memory resides. When a buffer has just been written into, you generally must call `flip()` to switch from write mode to read mode. Never call `update` on a buffer at the wrong position and then conclude HMAC is non-deterministic.

## 4. Chunking Property: One Message, Multiple Updates

Let the message bytes be `m = A || B || C`:

~~~text
mac.init(key)
mac.update(A)
mac.update(B)
mac.update(C)
tag1 = mac.doFinal()

mac.init(key)
mac.update(A || B || C)
tag2 = mac.doFinal()

tag1 == tag2
~~~

This property is very useful: a canonical request can be signed line by line; a body can be hashed chunk by chunk; there is no need to copy everything into one huge buffer just to invoke the API. However, **`update` does not remember boundaries between parts**. For example, consider these fields:

~~~text
["ab", "c"]  -> bytes abc
["a", "bc"]  -> bytes abc
~~~

If you only feed each field's bytes consecutively, both lists produce the **same MAC** because the message bytes are identical. To bind structure, the signing contract must define an unambiguous delimiter (and how to escape/validate it), or a length-prefixed/uniquely encoded structure.

For a canonical request using LF between lines, a safe implementation is:

~~~java
for (int i = 0; i < fields.length; i++) {
    if (i != 0) {
        mac.update((byte) '\n');
    }
    mac.update(fields[i].getBytes(StandardCharsets.UTF_8));
}
byte[] tag = mac.doFinal();
~~~

Then `String.join("\n", fields).getBytes(UTF_8)` and the sequence of `update` calls above produce the **exact same byte sequence** as long as all fields are valid and contain no embedded LF. You must check and reject CR/LF inside signed header values to prevent boundary ambiguity.

## 5. HTTP Request HMAC Example: Updating Canonical Lines

Consider a request sent to a payment service:

~~~http
POST /v1/payments?currency=VND&dryRun=true HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"orderId":"ord-123","amount":50000}
~~~

The example below uses a **custom `HMAC-V1` signing contract purely for learning**, and is not guaranteed to match any real API provider's contract. Both parties must agree on:

| Canonical Field | Rule in Example | Purpose |
| --- | --- | --- |
| HMAC-V1 | First-line version marker | Prevents format confusion when upgrading the contract. |
| Method | `POST`, uppercase ASCII | Prevents changing HTTP method while keeping the signature. |
| Request target | Raw path + raw query matching the wire request | Binds URI, query order, and business parameters. |
| audience | `payments-api` | Binds the intended target service, preventing cross-service replay when the verifier checks audience. |
| x-client-id | `partner-42` | Identifies the client for key lookup and policy enforcement. |
| x-key-id | Provisioned key version ID | Lets the verifier pick the exact secret and handle key rotation. |
| x-timestamp | Unix epoch seconds | Bounds request lifetime on the server. |
| x-nonce | 16 random bytes in hex | Enables replay detection if the verifier records nonces. |
| content-type | `application/json` | Binds body interpretation. |
| x-content-sha256 | Lowercase hex of SHA-256 over body bytes | Binds body content into the HMAC. |

The canonical request is a sequence of **LF (`0A`)** lines with **no** trailing LF:

~~~text
HMAC-V1
POST
/v1/payments?currency=VND&dryRun=true
audience:payments-api
x-client-id:partner-42
x-key-id:<key-id>
x-timestamp:<epoch-seconds>
x-nonce:<32-lowercase-hex-characters>
content-type:application/json
x-content-sha256:<64-lowercase-hex-characters>
~~~

The signature sent via `X-Signature` holds **Base64 of the HMAC-SHA256 over the UTF-8 bytes of the canonical request**. `X-Signature` is absent from the signed data because signing the signature itself would create a circular dependency. The secret is provisioned separately over a secure channel and is **never** sent in the HTTP request.

### 5.1. Complete Java 17 Example

This is a self-contained program that builds a signed request, demonstrating `Mac.update(byte)` and `Mac.update(byte[])`. The program **does not send a real request**; it requires two environment variables: `HMAC_SHARED_SECRET_B64` (Base64 of a random secret from a secret manager, preferably at least 32 bytes) and `HMAC_KEY_ID` (the server-issued key ID).

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Instant;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class MacUpdateRequestExample {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final String CONTENT_TYPE = "application/json";

    public static void main(String[] args) throws Exception {
        URI uri = URI.create(
            "https://api.example.test/v1/payments?currency=VND&dryRun=true"
        );
        byte[] body = "{\"orderId\":\"ord-123\",\"amount\":50000}"
            .getBytes(StandardCharsets.UTF_8);

        String clientId = "partner-42";
        String keyId = requiredEnv("HMAC_KEY_ID");
        byte[] secret = Base64.getDecoder().decode(
            requiredEnv("HMAC_SHARED_SECRET_B64")
        );
        if (secret.length < 32) {
            throw new IllegalArgumentException(
                "Secret should be at least 32 random bytes"
            );
        }

        String timestamp = Long.toString(Instant.now().getEpochSecond());
        String nonce = randomNonce();
        String bodyHash = sha256Hex(body);

        String[] fields = {
            "HMAC-V1",
            "POST",
            rawRequestTarget(uri),
            "audience:payments-api",
            "x-client-id:" + clientId,
            "x-key-id:" + keyId,
            "x-timestamp:" + timestamp,
            "x-nonce:" + nonce,
            "content-type:" + CONTENT_TYPE,
            "x-content-sha256:" + bodyHash
        };

        byte[] tag = signFields(secret, fields);
        String signature = Base64.getEncoder().encodeToString(tag);

        HttpRequest request = HttpRequest.newBuilder(uri)
            .header("Content-Type", CONTENT_TYPE)
            .header("X-Client-Id", clientId)
            .header("X-Key-Id", keyId)
            .header("X-Timestamp", timestamp)
            .header("X-Nonce", nonce)
            .header("X-Content-SHA256", bodyHash)
            .header("X-Signature", signature)
            .POST(HttpRequest.BodyPublishers.ofByteArray(body))
            .build();

        System.out.println("Built HMAC-signed request: " + request.method());
        // Do not log secrets or signatures in real applications.
        // Send request via HttpClient when targeting an appropriate test server.
    }

    static byte[] signFields(byte[] secret, String[] fields)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));

        for (int i = 0; i < fields.length; i++) {
            // This contract forbids CR/LF inside a field.
            if (fields[i].indexOf('\r') >= 0 ||
                fields[i].indexOf('\n') >= 0) {
                throw new IllegalArgumentException(
                    "Canonical field contains CR/LF"
                );
            }
            if (i > 0) {
                mac.update((byte) '\n');  // Delimiter is a single LF byte.
            }
            mac.update(fields[i].getBytes(StandardCharsets.UTF_8));
        }
        return mac.doFinal(); // Returns 32 bytes HMAC-SHA256.
    }

    static String sha256Hex(byte[] body)
            throws GeneralSecurityException {
        byte[] digest = MessageDigest.getInstance("SHA-256").digest(body);
        return HexFormat.of().formatHex(digest);
    }

    static String rawRequestTarget(URI uri) {
        if (uri.getRawFragment() != null) {
            throw new IllegalArgumentException("URI must not contain fragment");
        }
        String path = uri.getRawPath();
        if (path == null || path.isEmpty()) {
            path = "/";
        }
        String query = uri.getRawQuery();
        return path + (query == null ? "" : "?" + query);
    }

    static String randomNonce() {
        byte[] bytes = new byte[16]; // 128 bits
        RANDOM.nextBytes(bytes);
        return HexFormat.of().formatHex(bytes);
    }

    static String requiredEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing environment variable: " + key);
        }
        return value;
    }
}
~~~

Why use `Mac.update` in `signFields`: the algorithm receives the exact canonical byte sequence without having to allocate a single long `String`. Incremental signing does not alter the HMAC compared to calling `mac.doFinal(String.join("\n", fields).getBytes(UTF_8))`, provided every field and delimiter is identical.

**Limitations of the example:** The program constructs from a fixed URL and simple inputs. In production, the client must ensure the **actual raw request target** on the HTTP stack/gateway matches the signed target. Multi-valued headers, whitespace, Unicode, `Content-Encoding`, authority, domain, and any business fields must be specified precisely in the contract. The verifier must not trust pre-built `fields` declared by the client; it must **reconstruct the canonical string itself** from the request received at the trust boundary and verify the running service's audience.

## 6. Verifying Mac.update with a Test Vector

An HTTP-independent way to verify the API is to use the **RFC 4231 HMAC-SHA256 test vector, test case 1**:

- Key: byte `0x0b` repeated **20 times**.
- Message: ASCII string `Hi There`.
- Expected HMAC-SHA256: `b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7`.

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public class MacUpdateVector {
    public static void main(String[] args) throws Exception {
        byte[] key = new byte[20];
        Arrays.fill(key, (byte) 0x0b);
        String expected =
            "b0344c61d8db38535ca8afceaf0bf12b" +
            "881dc200c9833da726e9376c2e32cff7";

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(key, "HmacSHA256"));
        mac.update("Hi ".getBytes(StandardCharsets.US_ASCII));
        mac.update("There".getBytes(StandardCharsets.US_ASCII));
        String actual = HexFormat.of().formatHex(mac.doFinal());

        if (!expected.equals(actual)) {
            throw new AssertionError("HMAC test vector mismatch");
        }
        System.out.println("PASS: HMAC-SHA256 across two updates");
    }
}
~~~

This test proves that splitting `Hi ` + `There` does not alter the message bytes. To further test `update(byte[], offset, len)` or `update(ByteBuffer)`, feed the **exact same** eight ASCII bytes `Hi There` through those overloads and compare tags. Never confuse a public test vector with a production secret.

## 7. Common Issues When Signing HTTP Requests

### 7.1. Signing One Set of Bytes, Sending Another

These two JSON payloads can be equivalent for data processing yet have **different SHA-256 digests**:

~~~json
{"amount":50000,"currency":"VND"}
~~~

~~~json
{
  "currency": "VND",
  "amount": 50000
}
~~~

HMAC does not compare “JSON meaning”; it authenticates the **bytes of the canonical request**. If the contract uses `SHA-256(bodyBytes)`, the client must **serialize the body once**, and use the exact same byte array or preserved stream for both hashing and transmission. Hashing compact JSON and sending a differently formatted whitespace version is a frequent source of signature failures.

For large bodies that cannot be held in RAM, you can compute SHA-256 in chunks with `MessageDigest.update`, and safely spool/store the data so **those exact bytes** are sent. If a stream cannot be re-read, you cannot assume the HTTP client will emit identical bytes after hashing; design a replayable body publisher/stream or a mutually supported streaming/trailer signing protocol.

### 7.2. Canonicalization Mismatches

| Discrepancy | What Happens? | Fix |
| --- | --- | --- |
| CRLF on one side, LF on the other | Canonical bytes and HMAC differ | Fix LF (`0A`) in the contract; never use OS default newline. |
| Trailing LF on one side, none on the other | HMAC mismatch | Explicitly specify presence/absence of final delimiter. |
| Client uses UTF-8, server uses another charset | Bytes differ when non-ASCII characters appear | Encode explicitly as UTF-8 on both sides. |
| Client signs decoded URL, server reads raw URL | `%2F` and `/` may not be equivalent | Agree on raw path/raw query and capture point in the HTTP stack. |
| Gateway rewrites path or sorts query | Server sees a different target than client signed | Verify before rewrite at trusted ingress or preserve original metadata over an authenticated channel. |
| Headers differ in whitespace/case or are duplicated | Sides construct different canonical strings | Specify exact signed headers, normalization, and reject ambiguous inputs. |
| Proxy compresses/decompresses body | Body bytes to hash are altered | Agree on whether encoded or decoded body is hashed at which point. |
| Accepting `X-Forwarded-Host` from any source | Audience and route can be spoofed | Bind audience to the service/verifier; never trust headers from untrusted proxies. |

For **untrusted proxies**, the signature must be rejected if any **signed** field was altered. Trying to drop the path or headers from the canonical request just to get past a gateway can allow an attacker to modify those very fields while keeping the signature valid. Design trust boundaries and the signing contract to preserve the original representation rather than weakening protection scope.

### 7.3. State and API Mistakes

| Mistake | Why Is It Wrong? | Correct Action |
| --- | --- | --- |
| `update` before `init` | Object has no secret yet | Call `init` with an appropriate key before feeding data. |
| `doFinal` after each field | Each call finishes a separate message | Feed **all** parts of one canonical request, then call `doFinal` once. |
| Missing delimiter | Two different field splits produce the same byte sequence | Use a signing contract with unambiguous separators or field lengths. |
| Calling `reset` mid-request | Discards all data fed so far | Only call `reset` when intentionally aborting the message being signed. |
| Reusing one `Mac` across threads | Request data can mix state | One instance per signing operation or per-thread isolation. |
| Reading stream into buffer then calling `update(buffer)` for all 8192 bytes | Signs unread and stale bytes | Use `update(buffer, 0, bytesRead)`. |
| Reusing `ByteBuffer` after `update` | Position has reached limit; next call may feed 0 bytes | Use `duplicate`/`asReadOnlyBuffer` or manage position explicitly. |
| Using `MessageDigest` for a “keyed” signature by concatenating secret | Not standard HMAC; vulnerable to length-extension attacks | Use `Mac.getInstance("HmacSHA256")` and `SecretKeySpec`. |
| Treating Base64 of secret as raw key | Mismatched key bytes between client and verifier | Decode Base64 into secret bytes before `init`. |
| Uncontrolled logging of canonical strings, signatures, or secrets | Can leak sensitive data and material aiding attacks | Log only error codes, request IDs, and necessary safe metadata. |

## 8. Server-Side Signature Verification and Replay Protection

`Mac.update` is also used at the verifier with the **same algorithm** and **same contract**. A reference sequence:

1. **Receive data at a trusted boundary:** from the actual request, extract method, raw request target, signed headers, and body bytes; validate format, reject duplicate/ambiguous fields, and enforce body size and header count limits.
2. **Select the key:** look up the secret using provisioned client ID + key ID; verify the key is active, permitted for the endpoint/audience, and within rotation policy; never try every key blindly until one matches.
3. **Validate timestamp:** parse epoch seconds and enforce the acceptance window, e.g., ±300 seconds per system policy. Clock skew must be monitored; the timestamp must be inside the canonical string.
4. **Recompute body hash:** from the exact body representation required by the contract; compare against any client-sent digest and ensure that digest is also bound by the HMAC.
5. **Rebuild canonical input and compute HMAC:** call `Mac.init`, `Mac.update` in exact field and delimiter order, then `doFinal`. The verifier builds the data itself and never trusts a canonical string supplied by an external caller.
6. **Compare signatures:** Base64-decode `X-Signature`, check its length, and use a byte comparison with relatively constant timing such as `MessageDigest.isEqual(expectedTag, suppliedTag)`. Never use ordinary string comparison for HMACs.
7. **Prevent replay:** only after the HMAC is valid, record the signed nonce using an **atomic insert-if-absent** operation in a store shared across replicas; reject used nonces and set a TTL covering the validity window.
8. **Authorization and side effects:** the authenticated identity must have permission for the specific method, route, tenant, and resource. For payment/creation operations, use an **idempotency key** protected in the signing contract and enforced in the business layer to handle retries safely.

Pseudocode:

~~~java
byte[] expectedTag = signFields(secretForClientAndKeyId, fieldsFromRequest);
byte[] suppliedTag = Base64.getDecoder().decode(signatureHeader);

if (!MessageDigest.isEqual(expectedTag, suppliedTag)) {
    // Reject invalid signature; do not execute business logic.
}
// After other validity checks: atomically claim nonce,
// then authorize and handle idempotency.
~~~

An HMAC signature **does not prevent replay on its own**: an intermediary can resend a valid request verbatim within the allowed window and still have a valid tag. Timestamp and nonce must be **signed** and **enforced by the server**. A retry with a new nonce bypasses replay protection yet can still cause duplicate transactions, so idempotency must be handled separately.

**Authentication vs. authorization:** `Mac.update` helps generate and verify an HMAC proving the caller used the right secret and the signed request was not tampered with. That does not allow the client to operate on arbitrary tenants, accounts, or resources. The backend must still enforce permissions based on the authenticated identity and business policies.

## 9. Lab Exercise and Test Matrix

Create an `HmacSigner` class with a `signFields(secret, fields)` method like the example, an independent `verify` function that rebuilds the canonical string from the request, and unit tests using **test keys**. Do not use production secrets; never log sensitive bodies or secrets.

| Test Case | Input / Operation | Expected Result |
| --- | --- | --- |
| Standard test vector | 20-byte `0x0b` key, message `Hi There` | HMAC-SHA256 matches RFC 4231 hex. |
| Chunking | Single `update(allBytes)` vs. multiple `update(chunks)` | Same tag when concatenated bytes preserve order. |
| Offset/len | Buffer `XXPOSTYY`, `update(buffer, 2, 4)` | Equivalent to signing `POST`. |
| ByteBuffer | Buffer with set position/limit | Only remaining bytes signed; position advances to limit. |
| Delimiter | LF vs. CRLF, with/without final LF | Different tags; verifier accepts only the contract format. |
| Encoding | UTF-8 vs. another charset with Unicode text | Detects differing canonical bytes. |
| State | Call `doFinal` between two chunks | Produces tags for two separate messages, differing from concatenated tag. |
| Reset | `update(A)` then `reset()`, `update(B)` | Tag for B only, using the same key. |
| Body change | Flip one JSON byte after signing | Digest/HMAC mismatch, rejected. |
| Method/URI change | Change POST to DELETE or edit query | Signature mismatch because fields are signed. |
| Key rotation | Old, new, and revoked key IDs | Selects right secret and enforces validity/audience. |
| Replay | Resend same timestamp/nonce; test concurrently across two replicas | Duplicate nonce rejected; at most one claim succeeds. |
| Proxy rewrite | Path rewrite, content encoding change, or header alteration | Must not silently verify against a different representation. |
| Authentication vs. authorization | Valid HMAC but client lacks permission | Authentication succeeds, authorization rejects. |

### Self-Assessment Questions

1. Why are two `Mac.update` calls with A and B equivalent to one call with `A || B`, yet not equivalent to two `doFinal` calls?
2. Does `Mac.update(bytes, offset, len)` take a length or an ending index? How does confusing the two affect the signature?
3. What does `Mac.update(ByteBuffer)` do to the buffer's position? How do you preserve the original position?
4. When a contract signs a body hash, why should you use `MessageDigest.update` to hash the body stream and then `Mac.update` for the canonical request?
5. If a proxy alters the URI after the client signs while leaving the body intact, will the signature detect the change? Under what condition does that answer hold?
6. After a valid signature, why must the server still check the nonce and resource access permissions?

**Key takeaway:** `Mac.update` **only appends bytes to the current HMAC message**; it does not produce per-part signatures. The final signature from `doFinal` depends on **the entire byte sequence, order, and delimiters** updated under the right secret. In HTTP request authentication, security also depends on the canonical request contract, body representation, verification point, timestamp/nonce, key rotation, and authorization.
