# Signing and Verifying EdDSA: Updating Data in Chunks or via ByteBuffer in Java

> **Java 15 Context:** JEP 339 introduced EdDSA (Ed25519/Ed448) to Java. When signing or verifying, an application can pass **a byte array**, **multiple slices of a byte array**, or **the remaining bytes in a ByteBuffer** into `java.security.Signature.update(...)`. Regardless of how many updates are made, the algorithm processes **a single logical message consisting of bytes concatenated in exact order**. This lesson uses official APIs still applicable on modern JDKs; practical examples run on JDK 17+.

## 1. Why Not Always Call `update` Just Once?

A small payload can be signed simply:

~~~java
// Snippet: signer has already called initSign(privateKey).
signer.update(messageBytes);
byte[] signatureBytes = signer.sign();
~~~

However, messages can originate from:

- Large files read via `InputStream` or `FileChannel`.
- A network stream where each `read(...)` returns a different byte count.
- Data already residing in a `ByteBuffer`, such as a Java NIO buffer.
- Multiple structured parts: header, metadata, payload.
- A large array where the application only wants to sign the range `[offset, offset + length)`.

Forcing every case through `Files.readAllBytes(path)` before signing can force the application to allocate a huge array on the heap. The `Signature.update` API allows feeding chunks sequentially **without forcing the caller to concatenate them into a new array first**.

**Boundary to understand:** the ability to call `update` multiple times **does not mean every Ed25519/Ed448 provider uses constant RAM**. Internal memory usage depends on the algorithm and provider, as analyzed later.

## 2. Three Phases of Signature: Initialize, Update, Finish

The Java Cryptography Architecture (JCA) defines the `Signature` lifecycle:

~~~text
SIGN:
Signature.getInstance("Ed25519")
        |
        v
initSign(privateKey)
        |
        +--> update(chunk1)
        +--> update(chunk2)
        +--> update(chunk3)
        |
        v
sign() -> signature byte[] of chunk1 || chunk2 || chunk3

VERIFY:
Signature.getInstance("Ed25519")
        |
        v
initVerify(trustedPublicKey)
        |
        +--> update(part 1)
        +--> update(part 2)
        +--> update(part 3)
        |
        v
verify(signatureBytes) -> true / false / error
~~~

The symbol `||` denotes **byte concatenation without inserting separators**. If the signer feeds:

~~~text
update([A, B])
update([C])
update([D, E])
~~~

then the logical content signed is `[A, B, C, D, E]`. It **does not** automatically include chunk sizes, the number of `update` calls, or file/buffer names.

Therefore, the following are **equivalent in message bytes**:

~~~java
// Illustrative snippet: each group runs on its own Signature
// already initialized via initSign with the same private key.
signature1.update(new byte[] {1, 2, 3, 4, 5});

signature2.update(new byte[] {1, 2});
signature2.update(new byte[] {3});
signature2.update(new byte[] {4, 5});
~~~

When using **pure Ed25519** with the same private key and same byte sequence, the resulting signatures are identical because Ed25519 is deterministic. For other signature algorithms, signatures may differ byte-for-byte due to randomness, **yet still represent the same message for verification**.

**Do not sign each chunk into its own separate signature** unless the protocol explicitly defines a bundle of signatures for multiple independent messages. `update(chunk1); update(chunk2); sign()` produces **one signature for the entire concatenated content**, completely different from `sign(chunk1)` and `sign(chunk2)`.

## 3. Essential Overloads of `Signature.update`

`java.security.Signature` provides four ways to update the message:

| Method | Byte Range Processed | Typical Use Case |
| --- | --- | --- |
| `update(byte b)` | Single byte | Special protocol framing, very small data |
| `update(byte[] data)` | Entire array | Payload already in a byte array |
| `update(byte[] data, int off, int len)` | `data[off]` through `data[off + len - 1]` | Reading files/network into a reused buffer |
| `update(ByteBuffer data)` | `data.remaining()` bytes from `position()` up to `limit()` | Java NIO; heap, direct, or read-only buffers |

These calls are valid only after `Signature` has been initialized with **`initSign` or `initVerify`**. If uninitialized, `SignatureException` may be thrown.

For the array overload with `off` and `len`, invalid arguments (null array, negative offset/length, range exceeding array length) are reported by the API via `IllegalArgumentException`. That is an application bounds-checking bug, not an "invalid signature."

**Rule:** treat `len` as the **byte count of the slice**, not the ending index.

~~~java
byte[] bytes = {10, 20, 30, 40, 50};
// Snippet: signer already called initSign.
signer.update(bytes, 1, 3);  // Signs [20, 30, 40].
// signer.update(bytes, 1, 4); would sign [20, 30, 40, 50].
~~~

The two calls above sign **different messages**. Verification succeeds only when the recipient supplies the exact slice that was signed.

## 4. Updating Multiple Times via `byte[]`: Exact Offset and Bytes Read

Example of signing from an array without allocating per-chunk arrays:

~~~java
// Snippet inside a method handling SignatureException.
// signer has called initSign(privateKey); data already exists.
final int chunkSize = 4096;
for (int offset = 0; offset < data.length; offset += chunkSize) {
    int count = Math.min(chunkSize, data.length - offset);
    signer.update(data, offset, count);
}
byte[] signatureBytes = signer.sign();
~~~

Explanation:

1. `offset` points to the starting byte of the current chunk.
2. `count` is the actual remaining byte count, at most `chunkSize`.
3. The loop preserves **exact order** with no skipped or duplicated bytes.
4. `sign()` is called **once** after all data has been fed.

If the array is empty, the loop skips calling `update`, and `sign()` signs the **empty message** (if accepted by the algorithm/provider, as in the Ed25519 specification). That differs from "initSign not called"; an empty message can be intentional data.

### Common Bug When Reusing a Pre-Allocated Array

~~~java
byte[] buffer = new byte[8192];
int n = input.read(buffer);

// WRONG: may sign unread bytes from earlier reads.
signer.update(buffer);

// RIGHT when n > 0:
signer.update(buffer, 0, n);
~~~

`InputStream.read(buffer)` may return **fewer than `buffer.length` bytes**. The rest of the buffer can hold bytes from an earlier read or default zeros. Passing the whole array into `update` unintentionally includes bytes not belonging to the current input.

When `n == -1`, end-of-stream is reached; **do not** call `update(buffer, 0, -1)`. If `n == 0`, there are no new bytes to sign. The complete read loop appears in the next section.

## 5. `InputStream`: Streaming Data in Chunks Without `readAllBytes`

A pattern still used in modern Java:

~~~java
// Snippet inside a method declaring IOException and SignatureException.
// input is an open InputStream; signer has called initSign(privateKey).
byte[] buffer = new byte[8192];
int count;
while ((count = input.read(buffer)) != -1) {
    if (count > 0) {
        signer.update(buffer, 0, count);
    }
}
byte[] signatureBytes = signer.sign();
~~~

Key points:

- `InputStream.read(byte[])` reports the **actual bytes read**, not "remaining bytes in the entire file."
- Only call `update(buffer, 0, count)` on the portion read.
- Preserve read order; do not drop chunks or insert separators.
- Close the stream with `try-with-resources` where stream ownership resides.
- For files/network, enforce **size limits, timeouts, and error handling** per production requirements.
- If `IOException` occurs mid-read, **do not** proceed with `sign()` and treat a signature over partial content as a valid signature for the complete file.

Example when signing a file:

~~~java
// Illustrative snippet inside a method:
// Path path; PrivateKey privateKey; imports from java.nio.file,
// java.security, and java.io.
Signature signer = Signature.getInstance("Ed25519");
signer.initSign(privateKey);

try (InputStream input = Files.newInputStream(path)) {
    byte[] buffer = new byte[8192];
    int count;
    while ((count = input.read(buffer)) != -1) {
        if (count > 0) {
            signer.update(buffer, 0, count);
        }
    }
}

byte[] signatureBytes = signer.sign();
~~~

In production, account for files modified while reading, access permissions, maximum sizes, and binding the signature to the **exact file version**. Signing bytes just read does not protect other bytes or a version modified afterward.

## 6. ByteBuffer: `position`, `limit`, `capacity`, `remaining`

`ByteBuffer` is a fundamental Java NIO abstraction. To know the exact bytes signed, understand its state cursors:

- **`capacity()`:** maximum capacity of the buffer.
- **`position()`:** index of the next byte to be read/written.
- **`limit()`:** upper bound of bytes currently permitted to be read/written; **excludes** the byte at index `limit`.
- **`remaining()`:** `limit() - position()`.

Suppose a buffer holds:

~~~text
Index:        0    1    2    3    4
Byte:        10   20   30   40   50
                 ^              ^
               position=1     limit=4 (exclusive)

`remaining()` = 4 - 1 = 3
Bytes processed by Signature.update(buffer): [20, 30, 40]
~~~

Given:

~~~java
ByteBuffer buffer = ByteBuffer.wrap(
        new byte[] {10, 20, 30, 40, 50});
buffer.position(1);
buffer.limit(4);

// Illustrative snippet; signer has called initSign(privateKey).
signer.update(buffer);
System.out.println(buffer.position()); // 4
System.out.println(buffer.limit());    // 4
~~~

Per the `Signature.update(ByteBuffer)` Javadoc:

1. Processes only **`data.remaining()` bytes starting at `data.position()`**.
2. When the method **returns normally**, the buffer's `position` equals `limit`.
3. **`limit` is unchanged**.
4. It never automatically adds prefixes/suffixes, bytes skipped before `position`, or bytes beyond `limit`.

When `position == limit`, `remaining() == 0`: an `update(buffer)` call **contributes no new bytes**. Forgetting `flip()` before signing is a particularly common bug.

### State Rule After the Call

~~~text
BEFORE: [prefix | remaining bytes to sign | out-of-range data]
                ^ position               ^ limit

AFTER:  [prefix | bytes just processed   | out-of-range data]
                                         ^ position == limit
~~~

If you want to sign **the same range again**, adjust the position manually or create a **`duplicate()`** rather than passing an already consumed buffer again expecting it to feed all data once more.

## 7. A Newly Written Buffer Needs `flip()` Before Signing

With `ByteBuffer`, after writing with `put`, `position` sits at the **end of the newly written bytes**, while `limit` typically equals `capacity`. Signing immediately at that moment causes `update` to read regions that **are not the data meant to be signed**.

Proper pattern:

~~~java
ByteBuffer buffer = ByteBuffer.allocate(1024);
buffer.put("Hello".getBytes(StandardCharsets.UTF_8));

buffer.flip();            // limit = 5, position = 0
signer.update(buffer);   // processes 5 bytes of "Hello"
~~~

This is an **illustrative snippet**: requires `StandardCharsets` and an initialized `signer`.

- `flip()` switches from writing to reading: `limit = old position`, `position = 0`.
- `clear()` resets the buffer to **writable** mode: `position=0`, `limit=capacity`; **does not wipe physical bytes**.
- `rewind()` sets `position=0` to re-read within the current limit.
- `compact()` retains remaining unread bytes and frees space for further writes; useful in multi-frame network protocols.

**Critical mistake:** calling `clear()` before `Signature.update` thinking the buffer was "cleaned." `clear()` **only changes cursors**, which can make `Signature` update over unwritten space or stale bytes. To sign newly written bytes, use `flip()`.

## 8. Direct, Heap, and Read-Only ByteBuffers

`Signature.update(ByteBuffer)` accepts any `ByteBuffer`. Depending on creation, a buffer can be:

| Buffer Kind | Example | What to Remember |
| --- | --- | --- |
| Heap buffer | `ByteBuffer.wrap(byte[])`, `ByteBuffer.allocate(n)` | Typically backed by a heap array; `position/limit` still govern the signed range |
| Direct buffer | `ByteBuffer.allocateDirect(n)` | Can benefit NIO I/O; **no guarantee** JCA uses zero-copy |
| Read-only buffer | `ByteBuffer.wrap(bytes).asReadOnlyBuffer()` | Can be **read** to sign/verify; cannot `put` into it |
| Slice | `buffer.slice()` | Creates a view starting at the current position with its own cursors; shares backing content |
| Duplicate | `buffer.duplicate()` | Shares content yet has **independent `position/limit`** |

All of these can be passed to `Signature.update(ByteBuffer)` per the API contract when properly initialized and populated. **Do not** call `buffer.array()` to extract bytes first: direct or read-only buffers may deny backing-array access even though `update(ByteBuffer)` handles them directly.

### Want to Preserve the Caller's Cursor? Use `duplicate`

~~~java
// Illustrative snippet: callerBuffer has valid position and limit.
ByteBuffer view = callerBuffer.duplicate();
signer.update(view);

// view.position() == view.limit(), if update succeeds.
// callerBuffer.position() remains as before.
~~~

`duplicate()` has **independent cursors** yet **shared backing bytes**. If another thread overwrites the content during signing, results become inconsistent; `duplicate` does not create an immutable copy of the data.

### Defining a Range with `slice`

~~~java
// Illustrative snippet: original has prefix and suffix bytes.
ByteBuffer original = ByteBuffer.wrap(
        new byte[] {99, 1, 2, 3, 4, 88});

original.position(1);
original.limit(5);

ByteBuffer onlyPayload = original.slice();  // [1,2,3,4]
signer.update(onlyPayload);                 // only the four payload bytes
~~~

`slice()` creates a view over the **remaining bytes** at the moment of the call. The slice's position starts at 0 and its limit equals that range's length. Do not infer that a view makes a copy: content can still be shared with the parent.

## 9. Complete Java Program: Comparing Whole Array, Chunks, InputStream, and ByteBuffer

This example uses **Ed25519** (Java 15+, non-preview) and a fresh key pair per run. The same message bytes are signed via **four update paths**; because pure Ed25519 is deterministic, all four signatures are equal.

Save verbatim as **`EdDsaChunkedUpdateDemo.java`**:

~~~java
import java.io.ByteArrayInputStream;
import java.io.InputStream;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.Signature;
import java.util.Arrays;

public class EdDsaChunkedUpdateDemo {
    private static Signature signer(PrivateKey privateKey)
            throws GeneralSecurityException {
        Signature s = Signature.getInstance("Ed25519");
        s.initSign(privateKey);
        return s;
    }

    private static Signature verifier(PublicKey publicKey)
            throws GeneralSecurityException {
        Signature s = Signature.getInstance("Ed25519");
        s.initVerify(publicKey);
        return s;
    }

    private static byte[] signWhole(PrivateKey key, byte[] data)
            throws GeneralSecurityException {
        Signature s = signer(key);
        s.update(data);
        return s.sign();
    }

    private static byte[] signPieces(
            PrivateKey key, byte[] data, int step)
            throws GeneralSecurityException {
        Signature s = signer(key);
        for (int pos = 0; pos < data.length; pos += step) {
            int length = Math.min(step, data.length - pos);
            s.update(data, pos, length);
        }
        return s.sign();
    }

    private static byte[] signStream(PrivateKey key, byte[] data)
            throws Exception {
        Signature s = signer(key);
        try (InputStream input = new ByteArrayInputStream(data)) {
            byte[] buffer = new byte[7];
            int n;
            while ((n = input.read(buffer)) != -1) {
                if (n > 0) {
                    s.update(buffer, 0, n);
                }
            }
        }
        return s.sign();
    }

    private static boolean verifyPieces(
            PublicKey key, byte[] data, byte[] signature)
            throws GeneralSecurityException {
        Signature s = verifier(key);
        for (int pos = 0; pos < data.length; pos += 3) {
            int length = Math.min(3, data.length - pos);
            s.update(data, pos, length);
        }
        return s.verify(signature);
    }

    public static void main(String[] args) throws Exception {
        KeyPair pair = KeyPairGenerator.getInstance("Ed25519")
                .generateKeyPair();

        byte[] message = "Hóa đơn #42: amount=100 VND\n"
                .getBytes(StandardCharsets.UTF_8);

        byte[] whole = signWhole(pair.getPrivate(), message);
        byte[] pieces = signPieces(pair.getPrivate(), message, 5);
        byte[] streamed = signStream(pair.getPrivate(), message);

        // Direct ByteBuffer with two prefix bytes and two suffix bytes.
        // Only sign the message bytes in the position..limit range.
        ByteBuffer direct = ByteBuffer.allocateDirect(message.length + 4);
        direct.put((byte) 11);
        direct.put((byte) 22);
        direct.put(message);
        direct.put((byte) 33);
        direct.put((byte) 44);
        direct.flip();
        direct.position(2);
        direct.limit(2 + message.length);

        int originalLimit = direct.limit();
        Signature directSigner = signer(pair.getPrivate());
        directSigner.update(direct);
        byte[] viaBuffer = directSigner.sign();

        Signature readOnlyVerifier = verifier(pair.getPublic());
        ByteBuffer readOnly = ByteBuffer.wrap(message)
                .asReadOnlyBuffer();
        readOnlyVerifier.update(readOnly);
        boolean verified = readOnlyVerifier.verify(whole);

        byte[] tampered = message.clone();
        tampered[tampered.length - 2] ^= 1;

        System.out.println("signature bytes: " + whole.length);
        System.out.println("parts equal whole: "
                + Arrays.equals(whole, pieces));
        System.out.println("stream equals whole: "
                + Arrays.equals(whole, streamed));
        System.out.println("buffer equals whole: "
                + Arrays.equals(whole, viaBuffer));
        System.out.println("buffer consumed: "
                + (direct.position() == direct.limit()));
        System.out.println("limit unchanged: "
                + (direct.limit() == originalLimit));
        System.out.println("read-only verified: " + verified);
        System.out.println("chunked verified: "
                + verifyPieces(pair.getPublic(), message, whole));
        System.out.println("tamper rejected: "
                + !verifyPieces(pair.getPublic(), tampered, whole));
    }
}
~~~

### Compile and Run

On **JDK 17+** with a JCA provider supporting Ed25519:

~~~bash
javac EdDsaChunkedUpdateDemo.java
java EdDsaChunkedUpdateDemo
~~~

**Logically deterministic stdout** (the key pair is randomly generated each run, but the boolean checks are verified per the contract and deterministic Ed25519):

~~~text
signature bytes: 64
parts equal whole: true
stream equals whole: true
buffer equals whole: true
buffer consumed: true
limit unchanged: true
read-only verified: true
chunked verified: true
tamper rejected: true
~~~

### Why Does the Program Produce These Results?

1. **Ed25519** generates a 64-byte raw signature.
2. `signWhole` passes the entire `message` into the engine in **one call**.
3. `signPieces` passes the exact same bytes in pieces of at most 5 bytes, in exact order, with nothing added or missing. With the same private key, the signature equals `whole`.
4. `signStream` uses `ByteArrayInputStream` to simulate I/O with a 7-byte buffer. On each read, it passes **`n`**, not the whole buffer, so the signature still equals `whole`.
5. The direct buffer has **two prefix bytes 11,22** and **two suffix bytes 33,44**, but `position=2` and `limit=2+message.length` make `update` consume only the message. Signing prefix/suffix too would prevent the signature from equaling `whole`.
6. After `update` succeeds, `position == limit`, while `limit` remains unchanged.
7. A read-only `ByteBuffer` still works for verification; there is no need to access the underlying array or mutate bytes.
8. On verification, the input is split into **3-byte** pieces, different from the signer's chunk size (**5 bytes**). Different chunking **does not change** the logical message.
9. `tampered` differs from `message` by exactly one bit, so the original signature is invalid for the altered content.

To confirm code/API compatibility with Java 15 (on compilers still supporting `--release 15`):

~~~bash
javac --release 15 EdDsaChunkedUpdateDemo.java
~~~

No preview features or legacy APIs are used. The example keeps everything in one file, has no external data dependencies, and never logs private-key material.

## 10. If You Need to Verify a Large File, Update in Chunks Too

The verification flow mirrors signing, substituting a **trusted public key** for the private key:

~~~java
// Illustrative snippet inside a method handling IOException,
// GeneralSecurityException; Path path, byte[] signatureBytes,
// PublicKey trustedKey already exist.
Signature verifier = Signature.getInstance("Ed25519");
verifier.initVerify(trustedKey);

try (InputStream input = Files.newInputStream(path)) {
    byte[] buffer = new byte[8192];
    int n;
    while ((n = input.read(buffer)) != -1) {
        if (n > 0) {
            verifier.update(buffer, 0, n);
        }
    }
}

boolean valid = verifier.verify(signatureBytes);
~~~

**You must check the entire file** in exact order over the **exact bytes** the signer processed. A valid signature over a prefix of the file **does not** authenticate the whole file; if code accidentally exits the read loop before EOF, it is verifying a **different message**.

If `verify` returns `false` or throws a security exception, **do not accept the file as authenticated content**. Proceed with trusted business logic only after completing full verification, avoiding irreversible actions on unverified content.

### `ByteBuffer` from `FileChannel`

`FileChannel` typically reads into a `ByteBuffer`. One established pattern:

~~~java
// Illustrative snippet; Signature s has called initSign(privateKey),
// Path file exists; requires FileChannel, ByteBuffer, Files imports.
try (FileChannel channel = FileChannel.open(file)) {
    ByteBuffer buf = ByteBuffer.allocateDirect(8192);
    while (channel.read(buf) != -1) {
        buf.flip();              // Limit to bytes just read.
        if (buf.hasRemaining()) {
            s.update(buf);       // Consumes from position to limit.
        }
        buf.clear();             // Prepare to receive a new data chunk.
    }
}
byte[] signature = s.sign();
~~~

Explanation:

- `FileChannel.read(buf)` writes data into the buffer, advancing `position`.
- `flip()` sets `limit` at the end of newly written data and `position=0` for reading.
- `Signature.update(buf)` reads the remaining bytes; **upon success**, `position == limit`.
- `clear()` puts the buffer back into writing state. It **does not** erase bytes in memory; `position/limit` and the `read` return value determine valid data.
- Never sign when the buffer has not been flipped (`flip()`) or cursors were reset improperly.

**Note:** the example uses a normal file channel in sequential blocking reads. For non-blocking channels or complex network models, handle `read()==0`, cancellation, timeouts, and frame boundaries per the I/O contract. Do not assume every channel always returns full block sizes.

## 11. Memory Impact: Chunked Update ≠ Always O(1) Streaming Memory

This point matters especially because this lesson involves **EdDSA**, not just the `Signature` API in general.

### 11.1. The Caller Avoids Allocating a Full-File Array

Using `InputStream` or `FileChannel` with an 8 KiB buffer means the application **does not allocate a `byte[]` as large as the entire file** just to call `update`. That eliminates large-array allocation pressure **at the application layer**.

### 11.2. Yet the Provider May Retain the Entire Message

RFC 8032 specifies **PureEdDSA** (such as pure Ed25519): signing requires computing two sequential hashes that depend on the message. Many implementations must **store the message** or re-read it to complete the signature. A provider may buffer the data passed through `Signature.update` internally.

Consequences:

- Calling `update(buffer, 0, n)` repeatedly **does not guarantee** the provider's heap/native memory stays constant relative to message size.
- `ByteBuffer.allocateDirect` **does not** guarantee zero-copy across JCA; the provider may copy bytes.
- Using `update(ByteBuffer)` instead of `update(byte[])` does not automatically enable the cryptographic algorithm to process a multi-GB file with constant RAM.
- To control the memory footprint when signing very large files, **measure the actual provider**, consult its documentation, and design an appropriate protocol/architecture rather than relying on the overload signature.

### 11.3. Do Not Turn Ed25519 into "Sign SHA-256 of the File" on Your Own

The following pattern is not equivalent to signing the original file:

~~~java
// Snippet illustrating a DIFFERENT design; DO NOT replace the
// original message if the protocol requires signing the message directly.
byte[] sha256 = MessageDigest.getInstance("SHA-256")
        .digest(fileBytes);

Signature signer = Signature.getInstance("Ed25519");
signer.initSign(privateKey);
signer.update(sha256);
byte[] signature = signer.sign();
~~~

The snippet above signs a **32-byte digest**, not `fileBytes` directly. A verifier checking the original file will not be able to verify this signature under the same message contract. If a protocol explicitly defines "signing a digest," it must publish **domain separation, digest algorithm, payload format, and substitution defenses**, and validate on both sides; never silently treat it as `Ed25519ph`.

**Ed25519ph** is a distinct variant defined in RFC 8032, not synonymous with computing `SHA256(message)` and calling `Signature.getInstance("Ed25519")`. For normal tasks, use standard Ed25519 with the protocol-specified message bytes.

## 12. Common Mistakes and Consequences

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling `signer.update(buffer)` after `input.read(buffer)` | Signs stale/unread bytes when bytes read < capacity | Use `update(buffer, 0, count)` |
| Passing an end index as `len` instead of byte count | Signs more or fewer bytes than intended | `len = endExclusive - offset` |
| Ignoring `read()==-1` | Can pass a negative length or mishandle EOF | Exit read loop before calling `update` |
| Forgetting `ByteBuffer.flip()` | Signs wrong bytes or empty data | After writing, call `flip()` to establish the readable range |
| Using `ByteBuffer.clear()` as if erasing content | `clear` only resets cursors; can sign stale data | Use `flip/clear` at the right moment; never assume `clear` wipes |
| Signing `buffer.capacity()` bytes instead of `remaining()` | Includes out-of-range bytes | Rely on `position..limit` |
| Calling `update(buffer)` twice on the same buffer without resetting | Second call adds zero bytes once remaining reaches 0 | Use `duplicate()` or reset range explicitly |
| Creating `ByteBuffer.wrap(bytes,off,len)` assuming `position=0` | Mis-signs due to misunderstanding offset `wrap` API | Check `position/limit` or use `slice()` |
| Calling `array()` on direct/read-only buffers | `UnsupportedOperationException` or `ReadOnlyBufferException` | Pass directly to `Signature.update(ByteBuffer)` |
| Feeding chunks out of order | Signed message has swapped/missing bytes | Preserve ordering and check total byte count |
| Signing each chunk separately with `sign()` while sending one final signature | No single signature over the whole file | `update` all chunks before a single `sign()` |
| Assuming chunk sizes must match between signer and verifier | Causes unnecessary protocol coupling | Only the **concatenated bytes** must match |
| Passing Strings without fixed UTF-8 bytes | Charset/newline/Unicode differences can make verify fail | Standardize encoding and serialization |
| Assuming Ed25519 internal buffer never grows | Can hit OOME on large payloads depending on provider | Measure memory, inspect provider, and design accordingly |
| Using one `Signature` object across threads concurrently | Mixes data/state across multiple messages | Each operation uses its own engine |
| Concluding `verify=true` proves the right partner | Public key could be supplied by an attacker | Authenticate public key via trust policy |
| Allowing a signed yet expired or replayed file | Signature does not inherently guarantee freshness | Check `requestId`/expiry/audience separately |

### Specific Pitfall: `ByteBuffer.wrap(array, offset, length)`

The `wrap(array, offset, length)` API creates a buffer view where **`position` starts at `offset`** and **`limit` is at `offset + length`**, rather than `position=0`. Therefore:

~~~java
byte[] framed = {99, 11, 22, 33, 88};
ByteBuffer view = ByteBuffer.wrap(framed, 1, 3);

// Illustrative snippet:
System.out.println(view.position());  // 1
System.out.println(view.limit());     // 4
System.out.println(view.remaining()); // 3
~~~

When passed to `update(view)`, it properly processes `11,22,33`. However, if code calls `rewind()` beforehand, `position` resets to `0` and lets the **prefix 99** leak into the message. Understand the cursors of any view you create.

## 13. Ordering, Framing, and Protocol-Level Integrity

Suppose an issuer signs:

~~~text
update(header)
update(body)
~~~

Mathematically, that is a signature over `header || body`. Without explicit framing, two different `header/body` pairs can sometimes yield the **exact same concatenated bytes**, for instance:

~~~text
("ab", "c")  -> "abc"
("a", "bc")  -> "abc"
~~~

**A signature does not remember individual `update` call boundaries.** If field boundaries carry security meaning, the application must encode them into the **encoded message** unambiguously:

- Each field's length in a standardized format.
- Message type, version, and domain separator inside the signed bytes.
- Tenant, recipient, amount, currency, timestamp, and `requestId` fields if they affect decisions.
- Exact charset, canonicalization (if needed), and newline rules.
- Size limits, replay protection, and key-usage policy.

Example of a **conceptual** protocol frame:

~~~text
magic/version | headerLength | headerBytes | bodyLength | bodyBytes
~~~

In a real implementation, specify exact endianness, byte width of each length, required fields, ordering, and overflow rules. Do not simply join strings with `|` if fields themselves could contain `|`.

### Do Not Treat Base64 as Part of the Signed Data Unless the Protocol Requires It

The signer might send:

~~~text
payloadBytes + Base64(signatureBytes)
~~~

The recipient must Base64-decode to get the exact signature bytes, and call `update` with the payload bytes themselves. If the recipient verifies against the **Base64 string of the payload** while the sender signed raw payload bytes, both sides are using different messages.

## 14. Error Handling and API State Management

Key errors:

| Error | Phase | Meaning |
| --- | --- | --- |
| `NoSuchAlgorithmException` | `Signature.getInstance("Ed25519")` | No provider supports the algorithm |
| `InvalidKeyException` | `initSign` / `initVerify` | Key is unsuitable for the algorithm or provider |
| `SignatureException` | `update` / `sign` / `verify` | Invalid state or signing/verification failure |
| `IllegalArgumentException` | `update(byte[],off,len)` | Invalid array range |
| `IOException` | `InputStream/FileChannel.read` | Data was not completely read; never treat a partial signature as valid |
| `BufferOverflowException` | Writing into `ByteBuffer` | Insufficient remaining space to `put` all data |
| `ReadOnlyBufferException` | Attempting to write to a read-only buffer | Cannot modify bytes; read only or use another buffer |

When `Signature.sign()` or `verify()` completes normally, Javadoc states the engine resets to its post-initialization state and can be reused with new `update` calls. However, **never accidentally concatenate data from two operations**, especially if an exception happens mid-operation. The safest, easiest-to-audit approach is **a new `Signature` per request** or actively reinitializing and managing state explicitly.

Never catch all exceptions and return `verify=true`. For security-critical data, processing errors must be treated as **verification failed** and reported in a controlled manner.

## 15. Practical Pre-Production Checklist

1. **Choose a concrete algorithm:** `Ed25519` or `Ed448`; confirm provider support and matching key types.
2. **Protect the private key:** do not extract raw bytes just to pass to `update`; use `PrivateKey` with `initSign`.
3. **Bind trusted public keys:** the verifier must know the key belonging to the authorized issuer.
4. **Define exact message bytes:** file bytes, canonical representation, or an agreed protocol frame.
5. **Never sign unread buffer space:** with `InputStream`, always use the returned `count`.
6. **Preserve chunk order:** each byte appears **exactly once** in order.
7. **Bound `ByteBuffer` ranges:** `position..limit`; `flip()` after writing; never confuse with `clear()`.
8. **Never share engine state across threads:** each operation owns an independent `Signature`.
9. **Control I/O errors and data size:** files/networks can abort mid-transfer or exceed limits.
10. **Measure provider memory:** especially Ed25519 on large messages; multiple `update` calls do not guarantee O(1) RAM.
11. **Separate signatures from replay defense:** `nonce`/`requestId`/expiry/authorization are separate business checks.
12. **Test all buffer types:** heap, direct, read-only, slice, duplicate, and non-default `position/limit`.
13. **Test negative cases:** tampered bytes, wrong key, missing/duplicate chunks, wrong offset/length, and truncated data.
14. **Do not mutate data after verification:** processed data must be the exact verified version to avoid TOCTOU.
15. **Test interoperability:** across providers/runtimes using concrete byte fixtures and RFC 8032 test vectors.

## 16. Exercises with Answers

**Exercise 1.** Signer calls `update({1,2})` then `update({3,4,5})`. Verifier calls `update({1,2,3})` then `update({4,5})`. Are they processing the same message?

**Answer:** Yes. Both sides process the byte sequence `[1,2,3,4,5]`. Chunk boundaries are not part of the message.

**Exercise 2.** `input.read(buffer)` returns `42` while the buffer has capacity `8192`. What `len` must be passed to `update(buffer,0,len)`?

**Answer:** `42`, because only the first 42 bytes of the buffer belong to the current read.

**Exercise 3.** A `ByteBuffer` has `position=5` and `limit=12`. How many bytes are updated and what is the position after normal completion?

**Answer:** `remaining=12-5=7` bytes; after `update(ByteBuffer)`, `position=12` and `limit` remains `12`.

**Exercise 4.** Why can calling `buffer.clear()` before `update(buffer)` produce an invalid signature?

**Answer:** `clear()` does not erase bytes; it only sets `position=0` and `limit=capacity`. The updated range could then include stale or invalid data.

**Exercise 5.** How do you sign a `ByteBuffer` without changing the `position` of the caller-owned variable?

**Answer:** Use `ByteBuffer copyView=caller.duplicate()` and then `signer.update(copyView)`. Cursors are independent, though content is shared; concurrent mutation must be avoided.

**Exercise 6.** A file has a 100-byte prefix and a 1000-byte payload; only the payload should be signed. With `update(byte[], off, len)`, is passing `off=100` and `len=1000` right or wrong?

**Answer:** Right, provided the array has at least 1100 bytes and the payload truly occupies that range. `len` is the byte count, not the end index.

**Exercise 7.** A 2 GB file is signed via `InputStream` using an 8 KiB buffer. Can we conclude the Ed25519 provider uses at most 8 KiB of RAM?

**Answer:** No. We only know the caller uses an 8 KiB input buffer. PureEdDSA requires multi-pass message processing and a provider may hold/buffer data internally; you must measure the actual implementation.

**Exercise 8.** Can an Ed25519 signature be signed chunk-by-chunk separately if the recipient only has one final signature?

**Answer:** If the goal is one signature for the entire message, you must call `update` for all chunks and then **`sign()` once**. Signing each chunk separately creates signatures for independent messages.

**Exercise 9.** Modifying one byte of a signed payload and then resetting `ByteBuffer.position` back to 0—does that make the old signature valid?

**Answer:** No. Cursors only decide which bytes are fed to verify; they do not restore modified data back to its original state.

**Exercise 10.** Why must key trust, expiry, and `requestId` still be checked even when `verify(signature)==true`?

**Answer:** `Signature` only verifies data and origin **with respect to the public key**. Whether that public key belongs to the right entity, whether the message is still valid, and whether it is replayed are additional checks.

## 17. Official Sources and Currently Applicable APIs

- **JEP 339 — Edwards-Curve Digital Signature Algorithm, Java 15:** https://openjdk.org/jeps/339
- **Java SE 17 — `java.security.Signature`, `update(byte[])`, `update(byte[],off,len)`, `update(ByteBuffer)`:** https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/Signature.html
- **Java SE 17 — `java.nio.ByteBuffer` (position, limit, flip, clear, duplicate, slice):** https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/ByteBuffer.html
- **Java SE 17 — `java.io.InputStream`:** https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/InputStream.html
- **Java SE 17 — `java.nio.channels.FileChannel`:** https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/FileChannel.html
- **RFC 8032 — Ed25519, Ed448, and message processing requirements of PureEdDSA:** https://www.rfc-editor.org/rfc/rfc8032
- **Oracle Java Security Standard Algorithm Names:** https://docs.oracle.com/en/java/javase/17/docs/specs/security/standard-names.html

**Conclusion:** `Signature.update` can accept **multiple `byte[]` slices or a `ByteBuffer`**, all concatenated in order to form the **exact signed/verified message**. With arrays, use exact `off/len` and the actual bytes read. With `ByteBuffer`, control `position/limit`, `flip()`, and post-update state. Even though the API accepts chunked input, **internal memory usage of an EdDSA provider is not guaranteed to be constant**; test your actual runtime and never equate chunked input with a different signing protocol.
