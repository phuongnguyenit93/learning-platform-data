# `Mac.doFinal` in Java JCA: Finalizing HMAC Computations Properly

## 1. Role of `Mac.doFinal`

In the **Java Cryptography Architecture (JCA)**, the `javax.crypto.Mac` class provides an interface for computing a **Message Authentication Code (MAC)**. With `HmacSHA256`, the application supplies a **shared secret** and **message bytes**; the output is a 32-byte MAC. The `Mac.doFinal` method is the step that **completes the MAC computation** for the message fed into the `Mac` object.

This lesson belongs to the **JCA Mac API** chapter of module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`. The module targets HTTP request authentication using HMAC: client and server share a secret; both sides construct a **canonical request** from method, URI, headers, and/or body according to a signing contract; the server recomputes the HMAC to verify, checks timestamp/nonce against replay, supports key rotation, and tests requests passing through proxies/gateways. For **`Mac.doFinal`**, the core objective is knowing precisely which bytes were fed into the calculation, when the calculation finishes, and what state the `Mac` object is in afterward.

```text
secretKeyBytes + canonicalRequestBytes
        |
        v
Mac.getInstance("HmacSHA256")
        |
        v
mac.init(secretKey)
        |
        v
mac.update(...)          [optional: feed message incrementally]
        |
        v
mac.doFinal(...)         [finalize and output MAC]
        |
        v
32-byte HMAC-SHA256  -->  hex or Base64 for HTTP transmission
```

**Distinguish from the start:** `doFinal` does **not** encrypt the request, does **not** check timestamps/nonces, does **not** determine access permissions, and does **not** decide which HTTP data to sign. It only computes a MAC over the message bytes provided. Request authentication further depends on the canonical contract, key selection, result comparison, and server policy.

## 2. Lifecycle of a `Mac` Object

Typical steps:

1. **Select algorithm:** `Mac.getInstance("HmacSHA256")` obtains an implementation from a JCA provider. The algorithm name is agreed upon by both client and server; never let a request downgrade to a weaker algorithm.
2. **Initialize key:** `mac.init(new SecretKeySpec(secretBytes, "HmacSHA256"))`. `secretBytes` must be actual key bytes from a secret manager/key store or protected configuration source.
3. **Feed message:** call `update(...)` one or more times, or use the `doFinal(byte[] input)` overload to supply the final data and finish immediately.
4. **Finalize:** `doFinal()` or its overloads produce the MAC and **automatically reset the object** to the state immediately following the most recent `init`.
5. **Reuse or release:** after `doFinal`, the same object retains its configured **algorithm and initialized key**; the next message starts from an empty message state. To switch keys, you **must call `init` with the new key**.

```mermaid
stateDiagram-v2
    [*] --> Uninitialized: getInstance
    Uninitialized --> Ready: init(key)
    Ready --> Accumulating: update(bytes)
    Ready --> Ready: doFinal(input) / output MAC, auto-reset
    Ready --> Ready: doFinal() / HMAC of empty message, auto-reset
    Accumulating --> Accumulating: update(moreBytes)
    Accumulating --> Ready: doFinal() / output MAC, auto-reset
    Accumulating --> Ready: doFinal(input) / feed input then output MAC, auto-reset
    Ready --> Ready: init(newKey) / switch key
```

**Note on reset:** per the JCA API contract, after a successful `doFinal`, `Mac` resets to the key-initialized state. Therefore:

```java
Mac mac = Mac.getInstance("HmacSHA256");
mac.init(new SecretKeySpec(secretBytes, "HmacSHA256"));

byte[] first = mac.doFinal(messageBytes);
byte[] second = mac.doFinal(messageBytes); // same message, same key
// first and second are identical.

byte[] emptyMac = mac.doFinal(); // HMAC of the empty message!
// emptyMac is NOT the "previous signature".
```

Do not think of `doFinal` as a method to “read back the most recent result.” Once finalized, the previous message's data has been cleared from the object's MAC state. Similarly, calling `reset()` between data chunks discards prior `update` state.

## 3. Three Overloads of `Mac.doFinal`

| API | Data Signed | Result and Use Case |
| --- | --- | --- |
| `byte[] doFinal()` | All bytes fed via `update` since the previous `init`/`reset`/`doFinal`. | Returns a new `byte[]` MAC; suitable for multi-part streaming messages. |
| `byte[] doFinal(byte[] input)` | Previously `update`d bytes **concatenated with** all of `input`. | Appends `input`, finalizes, and returns MAC; convenient when the whole message is in hand. |
| `void doFinal(byte[] output, int outOffset)` | Bytes already fed via `update`; **accepts no new message input**. | Writes MAC into `output` starting at `outOffset`; needs enough room from offset onward. |

All three overloads finish a MAC computation and auto-reset upon success. The output signature is still **raw binary bytes**; to send it in an HTTP header, encode it as a string per the contract (`hex` or `Base64`), never `new String(macBytes, UTF_8)`.

### Option 1: Entire Message Already Available

```java
Mac mac = Mac.getInstance("HmacSHA256");
mac.init(new SecretKeySpec(secretBytes, "HmacSHA256"));
byte[] signature = mac.doFinal(canonicalRequestBytes);
```

If **`update` was never called** since `init` or the previous `doFinal`, this computes the MAC of `canonicalRequestBytes` itself. This is easy to follow and fits many small HTTP requests.

### Option 2: Streaming with `update` then `doFinal()`

```java
mac.update(part1);
mac.update(part2);
byte[] signature = mac.doFinal();
```

The actual message is the byte concatenation `part1 || part2`, **with no automatic delimiter**. If the input is `A || B` and `A`/`B` must remain distinct, the application must place delimiters or length prefixes into the canonical format beforehand. `Mac.update` does not “understand” HTTP structure.

`update(byte[] input, int offset, int len)` fits cases where you have a large buffer and want to feed slices without allocating sub-arrays. `update(ByteBuffer)` is also supported; it consumes bytes from `position` to `limit`, so watch cursor positions when reusing a `ByteBuffer`.

### Option 3: Writing MAC into an Output Buffer

```java
mac.update(canonicalRequestBytes);
byte[] output = new byte[mac.getMacLength() + 4];
mac.doFinal(output, 4);
// The MAC resides in output[4 .. 4 + mac.getMacLength() - 1].
```

`getMacLength()` returns the MAC length in bytes (32 for `HmacSHA256`). If the remaining space from `outOffset` to the end of `output` is insufficient, `doFinal(output, outOffset)` can throw `ShortBufferException`. Negative or invalid offsets must also be checked; do not allocate “roughly sized” buffers.

### Most Common Confusion

```java
mac.update(prefixBytes);
byte[] result = mac.doFinal(messageBytes);
```

Here, the MAC is computed over **`prefixBytes || messageBytes`**, **not** `messageBytes` alone. If `prefixBytes` is leftover data from improperly sharing a `Mac` object across requests or forgetting to finalize in another method, the signature will be wrong. In production code, keep the `Mac` lifecycle explicit and avoid sharing instances across threads.

## 4. Standalone Runnable Java 17+ Example

The following example builds a simple canonical request with precisely defined input bytes. It demonstrates that `doFinal(byte[])`, `update(...)` + `doFinal()`, and `doFinal(output, offset)` yield the exact same result for the **same key and message**. It then alters the body to show the old signature is no longer valid.

**Illustrative signing contract assumptions** (this is not a universal format for all APIs): lines joined by LF (`0A`) in UTF-8 with no trailing LF; raw target preserves query parameter order and percent-encoding; signed headers accept exactly one value containing no CR/LF; body digest is SHA-256 over the **actual transmitted body bytes**; audience `https://api.example.test` is bound to a valid route. Timestamp/nonce values in the fixture are fixed to demonstrate MAC behavior, not replay verification code.

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class MacDoFinalDemo {
    private static final String ALGORITHM = "HmacSHA256";
    private static final HexFormat HEX = HexFormat.of();

    private static Mac newMac(byte[] secret) throws Exception {
        Mac mac = Mac.getInstance(ALGORITHM);
        mac.init(new SecretKeySpec(secret, ALGORITHM));
        return mac;
    }

    private static byte[] canonicalBytes(byte[] body) throws Exception {
        String bodyDigest = HEX.formatHex(
                MessageDigest.getInstance("SHA-256").digest(body));
        String canonical = String.join("\n",
                "HMAC-REQUEST-V1",
                "POST",
                "https://api.example.test",
                "/v1/payments?currency=VND",
                "content-type:application/json",
                "x-key-id:merchant-2026-11",
                "x-timestamp:2026-11-28T02:05:00Z",
                "x-nonce:W2k9cS0A1LxH8pQ4nR7tVg",
                bodyDigest);
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    public static void main(String[] args) throws Exception {
        // Fixed test key only; production uses a random,
        // strong key managed in a secret manager.
        byte[] secret = HEX.parseHex(
                "000102030405060708090a0b0c0d0e0f"
              + "101112131415161718191a1b1c1d1e1f");
        byte[] body = "{\"account\":\"A123\",\"amount\":100000}"
                .getBytes(StandardCharsets.UTF_8);
        byte[] message = canonicalBytes(body);

        Mac mac = newMac(secret);

        // Overload 1: input passed directly to doFinal(byte[]).
        byte[] oneShot = mac.doFinal(message);

        // After doFinal, mac is reset to initialized state with the same key.
        // Overload 2: feed message in two halves, then doFinal().
        int mid = message.length / 2;
        mac.update(message, 0, mid);
        mac.update(message, mid, message.length - mid);
        byte[] streamed = mac.doFinal();
        System.out.println("same MAC: "
                + MessageDigest.isEqual(oneShot, streamed)); // true

        // Overload 3: feed first, then write MAC into output starting at offset = 2.
        mac.update(message);
        byte[] output = new byte[mac.getMacLength() + 2];
        mac.doFinal(output, 2);
        byte[] fromBuffer = Arrays.copyOfRange(
                output, 2, 2 + mac.getMacLength());
        System.out.println("same buffer MAC: "
                + MessageDigest.isEqual(oneShot, fromBuffer)); // true

        // Transmit MAC in header per convention: lowercase hex.
        String signatureHex = HEX.formatHex(oneShot);
        System.out.println("signature = " + signatureHex);

        // Server: rebuild canonical bytes from actual received request,
        // select secret by key ID from trusted key store, then recompute.
        byte[] received = HEX.parseHex(signatureHex);
        byte[] expected = newMac(secret).doFinal(canonicalBytes(body));
        System.out.println("valid = "
                + MessageDigest.isEqual(expected, received)); // true

        // Body changes, digest changes => HMAC over new canonical request differs.
        byte[] modifiedBody = "{\"account\":\"A123\",\"amount\":900000}"
                .getBytes(StandardCharsets.UTF_8);
        byte[] modifiedExpected = newMac(secret)
                .doFinal(canonicalBytes(modifiedBody));
        System.out.println("modified body valid = "
                + MessageDigest.isEqual(modifiedExpected, received)); // false
    }
}
```

The `newMac` method creates a fresh instance to **isolate state between independent verifications**. The example reuses one `Mac` on a single thread to illustrate reset behavior, but request handlers in multi-threaded applications should not store a single system-wide `Mac`. You do not need to call `reset()` right after a successful `doFinal` just to start the next message.

In this example, modifying `amount` also alters the body digest inside the canonical message. If the server simply took `signatureHex` and checked it against the MAC of a **client-supplied canonical string** rather than reconstructing it from the HTTP request, integrity verification would become meaningless. Retain the verified body snapshot and pass that exact data to the business layer.

## 5. Verifying `doFinal` Against a Standard HMAC-SHA256 Vector

Before testing HTTP canonicalization, confirm your JCA call produces the right HMAC independently of HTTP. Per **RFC 4231, test case 1**:

- Key: 20 bytes, each byte equal to `0x0b`.
- Message: ASCII `Hi There` (8 bytes).
- Expected HMAC-SHA256:

```text
b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7
```

Java snippet:

```java
byte[] key = new byte[20];
Arrays.fill(key, (byte) 0x0b);
byte[] message = "Hi There".getBytes(StandardCharsets.US_ASCII);

Mac mac = Mac.getInstance("HmacSHA256");
mac.init(new SecretKeySpec(key, "HmacSHA256"));
String actualHex = HexFormat.of().formatHex(mac.doFinal(message));

String expectedHex =
        "b0344c61d8db38535ca8afceaf0bf12"
      + "b881dc200c9833da726e9376c2e32cff7";
System.out.println(expectedHex.equals(actualHex)); // true
```

If the test vector passes yet client and server still get `Invalid signature`, inspect the **message bytes**, encoding, signing contract version, line order, raw URI, headers, and body digest before suspecting `Mac.doFinal`.

## 6. Related APIs, Errors, and States to Know

| API / Error | When Does It Occur? | Appropriate Handling |
| --- | --- | --- |
| `Mac.getInstance("HmacSHA256")` | Selects implementation from provider; can throw `NoSuchAlgorithmException` if unsupported. | Choose a fixed algorithm checked at startup; never silently downgrade. |
| `mac.init(key)` | Initializes secret; can throw `InvalidKeyException` if key is invalid. | Check configuration and key material from the key management system. |
| `mac.update(...)` | Feeds message bytes in call order; can throw `IllegalStateException` if not initialized. | Call only after `init`; avoid continuing on corrupted state. |
| `mac.doFinal()` | Completes fed message; if nothing was fed, produces MAC of empty message. | Understand auto-reset; do not treat it as reading the old MAC. |
| `mac.doFinal(input)` | **Appends** `input` to current state then completes. | Use on a fresh/reset instance when signing `input` alone. |
| `mac.doFinal(output, offset)` | Writes into existing buffer; can throw `ShortBufferException` if capacity is insufficient. | Allocate at least `mac.getMacLength()` bytes from `offset`. |
| `mac.reset()` | Discards all accumulated bytes and returns to state right after `init`. | Only use when intentionally canceling the message being signed; does not change keys. |
| `mac.getMacLength()` | Returns MAC byte count for active provider/algorithm. | Expect 32 bytes for `HmacSHA256`; hex is 64 chars, Base64 varies by padding. |
| `MessageDigest.isEqual(a, b)` | Compares expected MAC and supplied MAC after format checks. | Prefer an appropriate byte-comparison function over `Arrays.equals` for security tags. |

**`doFinal` is not verification:** the `Mac` library only returns the computed MAC. The server must compare it against the client's signature, decide accept/reject, and strictly **never let a request through when the provider, secret manager, or nonce store fails**. Limit error detail exposed externally to avoid leaking information about key IDs and identities.

### Concurrency and Key Lifecycle Notes

`Mac` holds internal state during `update`; **do not assume it is thread-safe**. Two threads calling `update`/`doFinal` concurrently on one instance can mix bytes or produce unpredictable MACs. The simple strategy is **one separate `Mac` instance per request**, or strictly controlled pooling/thread-local management if benchmarks prove an optimization is needed.

During **key rotation**, the server looks up `X-Key-Id` from the credential store and initializes `Mac` with the corresponding active key. `doFinal`/`reset` only resets message data: it does **not** select a new key. A transition period may accept both old and new keys per policy, but revoked keys must be rejected. Never log secrets or store keys directly in source code.

## 7. From `doFinal` to HTTP Request Verification

A typical server implementation:

```mermaid
sequenceDiagram
    participant Client
    participant Gateway
    participant Server
    participant KeyStore as Secret store
    participant Nonce as Nonce store

    Client->>Client: canonical bytes + Mac.doFinal
    Client->>Gateway: HTTPS request + keyId + timestamp + nonce + signature
    Gateway->>Server: Forward request over trusted connection
    Server->>Server: Parse, validate headers, raw target, body snapshot
    Server->>KeyStore: Lookup keyId and key scope
    KeyStore-->>Server: Active secret
    Server->>Server: Rebuild canonical bytes
    Server->>Server: Mac.init, doFinal, compare MAC
    alt Invalid signature or invalid key
        Server-->>Client: 401 / reject
    else Valid signature
        Server->>Nonce: Check timestamp and atomically claim nonce
        alt Replay or invalid timestamp
            Server-->>Client: Reject
        else Not a replay
            Server->>Server: Authorization + business logic
            Server-->>Client: Result
        end
    end
```

Notes on the flow above:

1. **Method, URI, headers, body:** must be covered per the specific canonical contract. If `Content-Type`, `Host`, `X-Forwarded-Host`, or route affects business semantics, sign/bind them appropriately. `Mac.doFinal` does not select fields for you.
2. **Timestamp and nonce:** must be inside the signed message **and** checked by the server. A valid signature does not automatically stop replaying the exact same request.
3. **Replay store:** use atomic insert-if-absent on shared storage when running multiple server instances. Claim the nonce **after the HMAC validates** so forged requests cannot easily exhaust or occupy nonces.
4. **Proxy/gateway:** can rewrite paths, sort queries, normalize headers, or decompress bodies. Client and verifier must compute from the same specified representation; the data used by business logic must match the signed data.
5. **Key identity:** key ID is a key lookup index, not proof of authorization. After HMAC authentication and replay checks, enforce **authorization** by caller, action, and resource.
6. **Server identity and transport:** the client must validate certificate/hostname over HTTPS; request HMAC primarily authenticates the caller to the server and does not replace TLS server authentication.

If requests traverse a reverse proxy, never fix mismatches by dropping method, body, or path from the canonical message. Pin down the **signing point**, **verification point**, and allowed transformations, and ensure the handler consumes the same verified data.

## 8. Common Implementation Mistakes

**Mistake 1 — Creating `Mac` but forgetting `init`.**

```java
Mac mac = Mac.getInstance("HmacSHA256");
mac.doFinal(messageBytes); // IllegalStateException: not initialized
```

**Mistake 2 — Signing twice by using both `update` and `doFinal(input)`.**

```java
mac.init(new SecretKeySpec(secretBytes, "HmacSHA256"));
mac.update(messageBytes);
byte[] wrong = mac.doFinal(messageBytes); // Signs message || message
```

Pick **one of the two**: `doFinal(messageBytes)` or `update(messageBytes)` followed by `doFinal()`.

**Mistake 3 — Treating the output buffer as input.**

```java
mac.update(messageBytes);
byte[] output = new byte[mac.getMacLength()];
mac.doFinal(output, 0); // output receives the MAC, not the message
```

This snippet is **valid** if `update(messageBytes)` was already called, but `output` is not the payload being signed. `doFinal(output, 0)` writes the result into the buffer.

**Mistake 4 — Using wrong encodings.** `String.getBytes()` without an explicit charset can depend on environment or configuration; `new String(macBytes, UTF_8)` turns MAC bytes into invalid text. Use `UTF_8` explicitly for message bytes, and `HexFormat`/`Base64` for transmitting signatures. Secrets stored as hex/Base64 must be **decoded into key bytes** before `init`; do not use UTF-8 bytes of a hex string as the key unless that is explicitly the key policy.

**Mistake 5 — Trusting a client-supplied canonical string.** The server must never verify an untrusted canonical string declared by the client and assume the actual HTTP request is safe. It must reconstruct the canonical string from the **actual received** method, target, signed headers, and body, and ensure the handler operates on that same data.

**Mistake 6 — Reusing a `Mac` instance concurrently.** `update` calls from request A can interleave with request B, yielding wrong results and hard-to-reproduce bugs. Use a per-request instance and do not hold transient state in a shared singleton.

## 9. Testing Knowledge and `doFinal` Behavior

Maintain **golden test vectors** containing secret bytes, message bytes, expected MAC bytes, and canonical request text. Share the same fixtures across client, gateway, and server rather than only testing a Java instance against itself.

| Test | Expected Result |
| --- | --- |
| RFC 4231 case 1, `doFinal(message)`. | HMAC-SHA256 matches the 32 expected bytes. |
| `doFinal(message)` vs. `update(message); doFinal()`. | Equal given the same key and message bytes. |
| `update(part1); update(part2); doFinal()`. | Equals MAC of `part1 || part2`. |
| `update(part1); doFinal(part2)`. | Equals MAC of `part1 || part2`, not just `part2`. |
| Two consecutive `doFinal(message)` calls on an initialized instance. | Identical MACs due to reset after the first call. |
| Calling `doFinal()` right after `doFinal(message)`. | MAC of the **empty** message, not the previous MAC. |
| `doFinal(output, offset)` with sufficient capacity. | Writes exactly `getMacLength()` bytes at the specified offset. |
| Output buffer too small. | `ShortBufferException` per the API contract. |
| `doFinal` before `init`. | `IllegalStateException`. |
| Modify one byte of signed body or query. | MAC changes; verification of old signature fails. |
| Client and server differ on charset, LF, raw URI, or post-proxy body. | Detects mismatch; align contract and data flow. |
| Valid signature, request replayed with same nonce. | HMAC still validates, but anti-replay layer rejects. |
| Revoked key ID or wrong audience. | Rejected by key management/scope even though MAC math works. |
| Caller authenticates via HMAC but lacks permission. | Authorization rejects. |

### Practice Exercise

Take the `MacDoFinalDemo` example and follow these steps:

1. Print `canonicalBytes.length` and the hex of all canonical bytes. Verify that the `LF` separator is encoded as byte `0A`.
2. Replace `mac.doFinal(message)` with `mac.update(message); mac.doFinal()`; observe that the signature is unchanged.
3. Try `mac.update(message); mac.doFinal(message)` and explain why the output differs.
4. Try `doFinal(output, 1)` on a buffer sized exactly to `getMacLength()`; catch `ShortBufferException`, then allocate `getMacLength() + 1`.
5. Change the raw query `?currency=VND` to `?currency=USD`; have the server recompute the canonical string from the modified request and verify against the original signature.
6. Pass a fixed test fixture through a proxy/gateway to detect whether query, headers, or body were altered before reaching the verifier.

For each test, record the **input bytes**, the `update`/`doFinal` methods called, the hex MAC, the key ID, and the verification outcome. If a signature fails, check canonical bytes before altering the algorithm.

## 10. Checklist for Using `Mac.doFinal` in HTTP Services

- [ ] Use the agreed `HmacSHA256` algorithm and a sufficiently strong random key (typically at least 256 bits for new HMAC-SHA256 keys).
- [ ] `Mac` is initialized via `init` with real key bytes; avoid weak passwords or accidental UTF-8 bytes of hex strings as secrets.
- [ ] Know clearly where `doFinal()`, `doFinal(input)`, and `doFinal(output, offset)` draw message bytes from; do not double-feed via `update`.
- [ ] Rely on automatic reset **after a successful `doFinal`**; never share one `Mac` instance across multiple concurrent requests.
- [ ] Canonical request defines version, signed fields, delimiters, encoding, and rules for raw path/query/headers/body.
- [ ] Hash the body bytes that the server actually processes; the server rebuilds the canonical message independently rather than verifying untrusted input.
- [ ] Transmit the MAC using standardized hex/Base64 and compare MAC bytes with a suitable function; never convert MAC bytes directly to a UTF-8 string.
- [ ] Check timestamp/nonce, key ID, key scope, rotation, gateway transforms, and authorization separately from `doFinal`.
- [ ] Include RFC 4231 vectors, golden fixtures, and negative tests for overloads, reset, replay, and canonical mutations.

**Key takeaway:** `Mac.doFinal` is the boundary that finishes a message in JCA. Its result depends completely on the **initialized key** and the **exact byte sequence fed in**, and the object automatically returns to a ready state with that same key upon completion. For HTTP request authentication, design the canonical message and `Mac` lifecycle explicitly, and handle signature verification, replay protection, and access control in separate steps.
