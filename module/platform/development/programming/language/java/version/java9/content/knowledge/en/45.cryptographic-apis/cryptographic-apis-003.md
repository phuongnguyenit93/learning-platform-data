# MessageDigest: Input Data and Output Representation in Java

## 1. Objectives

`java.security.MessageDigest` belongs to the Java Cryptography Architecture (JCA) and provides **cryptographic message digest** functionality. A hash function takes a sequence of **bytes** of arbitrary length as input and produces a `byte[]` output of fixed length determined by the algorithm.

After this lesson, you will be able to:

- Choose `SHA-256`, `SHA-512`, or `SHA3-256` for appropriate modern hashing scenarios.
- Know exactly what data is fed into `MessageDigest` when the input is a Unicode string, binary file, Base64, or hex.
- Use `getInstance`, `update`, `digest`, and `reset` with the proper lifecycle; hash chunked data and read streams.
- Distinguish **binary digests**, **hex strings**, and **Base64 strings**, and convert between them without corrupting bytes.
- Write tests using standard test vectors and understand the security boundaries of an unkeyed hash.

**Java versions:** `MessageDigest` and SHA-2/SHA-3 algorithms continue to be used in modern Java. `SHA3-256` has been built into the Java platform since Java 9. The sample program uses `HexFormat` (an API added in Java 17) and therefore requires **JDK 17+**. This lesson focuses on APIs and usage patterns that remain appropriate today.

## 2. What Is Cryptographic Hashing?

Processing model:

```text
Original message
   |
   v
Exact byte sequence (byte[])
   |
   v
MessageDigest "SHA-256"
   |
   v
32-byte digest ────> 64 lowercase hex characters
   |
   +───────────────> 44 standard Base64 characters (with padding)
```

Properties to understand:

- **Determinism:** given the same algorithm and the same byte sequence, the digest is identical regardless of whether bytes are fed all at once or in multiple chunks.
- **One-way:** there is no “decryption” of a digest to recover the original message. A hash is neither symmetric encryption nor reversible compression.
- **Fixed length:** `SHA-256` produces 32 bytes; `SHA-512` produces 64 bytes; `SHA3-256` produces 32 bytes.
- **Collision resistance:** modern algorithms aim to make finding two messages with the same hash computationally infeasible. There is no mathematical guarantee that any two arbitrary inputs always have distinct hashes.
- **No sender authentication:** if an adversary can alter both the data and the reference hash string, a plain hash comparison will not detect forgery. Message authentication requires a **keyed HMAC** (`javax.crypto.Mac`), a digital signature, or an authenticated hash source.
- **Not for storing passwords:** SHA-256 is a fast hash. Password storage requires an appropriate password-hashing/KDF scheme with a salt and managed computational cost (such as Argon2id, scrypt, or PBKDF2 when appropriate).

Examples of proper use: generating a SHA-256 checksum for a release file and verifying a downloaded file against a trusted checksum; generating content-addressable keys for byte payloads in a store; checking consistency of a data pipeline where the reference hash is protected.

## 3. Algorithms and MessageDigest Lifecycle

### Commonly Used Algorithms

| Name Passed to `getInstance` | Output Length | Hex Length Without Delimiters | Characteristics |
| --- | --- | --- | --- |
| `"SHA-256"` | 32 bytes = 256 bits | 64 chars | SHA-2 family, widely used for modern security fingerprints/checksums |
| `"SHA-512"` | 64 bytes = 512 bits | 128 chars | SHA-2 family, larger output size |
| `"SHA3-256"` | 32 bytes = 256 bits | 64 chars | SHA-3 family, distinct from SHA-256 despite having the same length |

Do not infer an algorithm from the number of hex characters: both `SHA-256` and `SHA3-256` are 64 hex characters long, yet their digests are incompatible. Always store the **algorithm name** alongside the digest in metadata or communication contracts.

### API and State

```java
MessageDigest digest = MessageDigest.getInstance("SHA-256");
digest.update(part1);
digest.update(part2);
byte[] hash = digest.digest();
```

This is an **illustrative snippet**, assuming `part1` and `part2` are already `byte[]` and the enclosing method handles `NoSuchAlgorithmException`.

| API | Purpose | Pitfalls |
| --- | --- | --- |
| `getInstance(String algorithm)` | Create a digest instance from a JCA provider supporting the algorithm | May throw `NoSuchAlgorithmException` if unsupported or restricted by configuration |
| `update(byte[])` | Feed an entire byte array | The order of calls determines the message being hashed |
| `update(byte[], offset, length)` | Feed an exact slice of an array | Essential for buffers read from files/streams |
| `update(ByteBuffer)` | Feed remaining bytes from `position` to `limit` | Afterward, `position` advances to `limit`; avoid accidentally hashing the same buffer region again |
| `digest()` | Finalize hashing of fed chunks and return `byte[]` | **Automatically resets** state so a new message can be hashed |
| `digest(byte[] input)` | Feed `input` and finalize | Equivalent to `update(input)` + `digest()` when the object is in its initial state |
| `reset()` | Discard accumulated input state | No need to call immediately after `digest()` |
| `MessageDigest.isEqual(a,b)` | Compare two digests in byte form | Decode hex/Base64 back to bytes before comparing |

The lifecycle for one message is **create → feed data (0 or more times) → digest → auto-reset**. If you call `digest()` and then call `digest()` again without calling `update`, the second call returns the hash of the **empty message**, not the previous result. To reuse a result, store the returned `byte[]`.

A `MessageDigest` object **holds mutable state**; never share a single instance across concurrent tasks. Use a dedicated instance per request/thread. `getDigestLength()` may return 0 if a provider does not report length upfront; to determine the actual result size, inspect `hash.length`.

Do not silently switch to a weaker algorithm if `getInstance` fails. In restricted runtimes or providers, validate required algorithms at startup and report configuration errors clearly.

## 4. Input Data: What Is Actually Being Hashed?

`MessageDigest` accepts only bytes. The most critical part in a multi-language or multi-service system is the **rule that converts source data into the exact same byte sequence**.

### 4.1. From String to Bytes: Pin UTF-8

```java
byte[] data = "Xin chào".getBytes(StandardCharsets.UTF_8);
byte[] hash = MessageDigest.getInstance("SHA-256").digest(data);
```

This illustrative snippet uses `java.nio.charset.StandardCharsets` and `java.security.MessageDigest`, and must sit inside a method handling checked exceptions. Whenever the same data is hashed across multiple machines, always specify the charset explicitly; avoid parameterless `getBytes()` if the contract specifies UTF-8.

For example, `"abc"` in UTF-8 consists of three bytes `61 62 63`. However, `String.length()` in Java counts UTF-16 code units, not bytes. A Vietnamese character or emoji can span multiple UTF-8 bytes. **A digest depends on byte count and byte values, not the visual appearance of a string.**

### 4.2. Different Bytes Mean Different Input

Common examples that easily cause checksum mismatches:

- `"abc"` vs. `"abc\n"` (an extra newline character).
- LF (`\n`) vs. CRLF (`\r\n`); identical text visually, different line-ending bytes.
- The character `é` as single code point `U+00E9` vs. `e` + combining acute accent `U+0301`; visually similar, different bytes.
- UTF-8 vs. UTF-16LE; UTF-8 with vs. without a byte-order mark (BOM).
- Two JSON documents representing the same object with different field ordering, whitespace, or escaping.
- Text with trailing spaces or a trailing newline at end of file.

If a protocol must treat such Unicode variations as equivalent, **define canonicalization** (for example, NFC normalization via `java.text.Normalizer`) before byte encoding, and apply it identically on both sides. Never automatically normalize binary files or already-signed payloads, as that alters the protected message.

### 4.3. Binary Files, Base64, and Hex

- **Files:** Hash the exact bytes read through `InputStream` or `Files.newInputStream`. Even for the same image, a PNG file differs from a JPEG file, and differing file metadata typically changes the file checksum.
- **Base64:** If the string `"SGVsbG8="` carries binary data to verify, call `Base64.getDecoder().decode(...)` and hash the resulting bytes (representing `Hello`). Hashing the Base64 characters directly hashes **a different message**.
- **Hex:** `HexFormat.of().parseHex(hexText)` recovers the bytes represented by a hex string; `hexText.getBytes(UTF_8)` instead produces the ASCII bytes of the characters `0-9a-f`.
- **JSON/objects:** To hash a logical object consistently across systems, first lock down serialization/canonicalization. `MessageDigest` does not canonicalize JSON on its own.

Debugging rule: **print or inspect input bytes as hex in test environments**; never rely on two strings “looking identical” to the human eye.

## 5. Output Formats: Binary, Hex, Base64

`digest()` returns `byte[]`. Convert it to text only when storing or exchanging it in a text field.

| Representation | Java API | For SHA-256 | Notes |
| --- | --- | --- | --- |
| Raw bytes | `digest.digest(input)` | 32 bytes | Best for internal comparison or binary storage |
| Lowercase hex | `HexFormat.of().formatHex(hash)` | 64 chars | Exactly 2 chars per byte, including `00` bytes |
| Standard Base64 | `Base64.getEncoder().encodeToString(hash)` | 44 chars including `=` padding | Standard alphabet, convenient for text |
| URL-safe Base64, unpadded | `Base64.getUrlEncoder().withoutPadding().encodeToString(hash)` | 43 chars | Intended for protocols needing URL-safe form |

`HexFormat` was introduced in Java 17 and is immutable and safe to reuse. `HexFormat.of()` generates lowercase hex without delimiters. `HexFormat.of().parseHex(text)` converts valid hex back to bytes and rejects malformed input. `HexFormat.of().withUpperCase()` or `HexFormat.ofDelimiter(":")` changes display formatting without changing the underlying bytes.

**Hex/Base64 are not hash algorithms.** Formatting 32 SHA-256 bytes as 64 hex characters does not turn it into a 64-byte digest. If a recipient requires URL-safe Base64, use the matching encoder rather than rewriting alphabets or padding with string replacements.

**Do not** use `new String(hashBytes, StandardCharsets.UTF_8)` to display a digest: 32 hash bytes are not guaranteed to form valid UTF-8. `Arrays.toString(hash)` is only a debug representation of signed byte integers, not hex. When comparing, decode text representations back to `byte[]` first.

## 6. Standalone Java 17+ Program

The following example verifies a message end-to-end: one-shot hashing, multi-part hashing, stream hashing, hex encoding/decoding, and comparing SHA-256 against SHA3-256. The input `"abc"` is used because it has **well-known, invariant test vectors**.

Save the complete code as `DigestDemo.java`:

```java
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;

public class DigestDemo {
    public static void main(String[] args) throws Exception {
        byte[] input = "abc".getBytes(StandardCharsets.UTF_8);
        MessageDigest sha256 = MessageDigest.getInstance("SHA-256");
        byte[] result = sha256.digest(input);

        HexFormat hex = HexFormat.of();
        String digestHex = hex.formatHex(result);
        String digestBase64 = Base64.getEncoder().encodeToString(result);
        System.out.println("SHA-256 (hex): " + digestHex);
        System.out.println("SHA-256 (Base64): " + digestBase64);
        System.out.println("Bytes in digest: " + result.length);

        MessageDigest piecewise = MessageDigest.getInstance("SHA-256");
        piecewise.update("a".getBytes(StandardCharsets.UTF_8));
        piecewise.update("bc".getBytes(StandardCharsets.UTF_8));
        byte[] byPieces = piecewise.digest();

        byte[] byStream;
        try (InputStream in = new ByteArrayInputStream(input)) {
            byStream = hashStream(in);
        }
        System.out.println("Chunks match: " + MessageDigest.isEqual(result, byPieces));
        System.out.println("Stream matches: " + MessageDigest.isEqual(result, byStream));
        System.out.println("Hex decodes: "
                + MessageDigest.isEqual(result, hex.parseHex(digestHex)));

        byte[] sha3 = MessageDigest.getInstance("SHA3-256").digest(input);
        System.out.println("SHA3-256 (hex): " + hex.formatHex(sha3));
    }

    static byte[] hashStream(InputStream in) throws Exception {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        byte[] buffer = new byte[8192];
        int n;
        while ((n = in.read(buffer)) != -1) {
            if (n > 0) {
                digest.update(buffer, 0, n);
            }
        }
        return digest.digest();
    }
}
```

Run in the directory containing the source file:

```bash
javac -encoding UTF-8 DigestDemo.java
java DigestDemo
```

**Exact stdout** on a JDK with providers supporting both algorithms:

```text
SHA-256 (hex): ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad
SHA-256 (Base64): ungWv48Bz+pBQUDeXa4iI7ADYaOWF3qctBD/YfIAFa0=
Bytes in digest: 32
Chunks match: true
Stream matches: true
Hex decodes: true
SHA3-256 (hex): 3a985da74fe225b2045c172d6bd390bd855f086e3e9d525b46bfe24511431532
```

**Meaning of the output:**

1. `SHA-256 (hex)` is the 32-byte hash of the exact three UTF-8 bytes `61 62 63`.
2. `SHA-256 (Base64)` is merely another display format of the **same 32 bytes**; `Bytes in digest: 32` confirms the binary length.
3. `Chunks match: true` confirms that `update("a") + update("bc") + digest()` produces the same hash as `digest("abc")`. Chunk boundaries are not part of the message content.
4. `Stream matches: true` confirms that bytes read via `InputStream` match and yield the same result.
5. `Hex decodes: true` confirms hex encoding preserves leading bytes and length.
6. `SHA3-256` also outputs 32 bytes, but uses a different algorithm, so its hex differs from `SHA-256`.

`try-with-resources` closes the input stream. `hashStream` feeds the exact `n` bytes actually read on each iteration; on standard streams, `read` returns `-1` at EOF. Each pass creates an independent `MessageDigest` to avoid mixing state across messages.

The example uses `throws Exception` on `main` for brevity. In real applications, distinguish `NoSuchAlgorithmException` (runtime/provider) from `IOException` (I/O), never swallow exceptions, and never compute a checksum from partially read data.

## 7. Streaming Large Files

When the input is an actual file, use `Files.newInputStream` instead of `ByteArrayInputStream`. The **illustrative snippet below for the same `DigestDemo` class** requires importing `java.nio.file.Files` and `java.nio.file.Path`, and `release.zip` must exist:

```java
try (InputStream in = Files.newInputStream(Path.of("release.zip"))) {
    byte[] checksum = hashStream(in);
    String hexChecksum = HexFormat.of().formatHex(checksum);
    System.out.println(hexChecksum);
}
```

Never pass `buffer.length` to `update` on every iteration. If the buffer has 8192 slots but the final read returns only 150 bytes, you must call `update(buffer, 0, 150)`. Hashing the entire buffer would accidentally include leftover or stale bytes.

To hash large files, you **do not need** `Files.readAllBytes(path)`, which loads the entire file into RAM; chunked updates operate in constant memory. If a file is modified while being read, the hash reflects only the byte sequence actually returned by the stream; use an immutable artifact or snapshot when release workflows require reproducible results.

A checksum only detects changes relative to a **trusted reference hash**. A file and checksum coming from the same attacker-controlled source do not guarantee origin or authenticity.

## 8. Receiving and Comparing External Checksums

Suppose a protocol provides the SHA-256 hex for `"abc"`. After receiving it and validating its format, decode it to bytes:

```java
String expectedHex =
        "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad";
byte[] expected = HexFormat.of().parseHex(expectedHex);

byte[] actual = MessageDigest.getInstance("SHA-256")
        .digest("abc".getBytes(StandardCharsets.UTF_8));

boolean matches = MessageDigest.isEqual(expected, actual); // true
```

This snippet needs the same imports and checked-exception handling as above and is not standalone. `HexFormat.parseHex` throws `IllegalArgumentException` on invalid hex; the system must reject malformed checksums. Also verify both the algorithm and expected byte count (32 for SHA-256) to avoid mistakenly accepting different digest types.

`MessageDigest.isEqual(byte[], byte[])` compares digest bytes directly and is designed to reduce content-dependent timing differences. Even so, **comparing with `isEqual` does not turn an unkeyed hash into proof of authenticity**. If an adversary can alter both data and digest, use `Mac.getInstance("HmacSHA256")` with a protected secret key or a digital signature; those are authentication mechanisms distinct from `MessageDigest`.

## 9. How to Test Effectively

| Test Case | What to Assert |
| --- | --- |
| `SHA-256("abc")` | Hex must equal `ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad` |
| `SHA3-256("abc")` | Hex must equal `3a985da74fe225b2045c172d6bd390bd855f086e3e9d525b46bfe24511431532` |
| One-shot vs. multiple `update` calls | Splitting the same byte sequence at various positions produces equal digests |
| Byte stream vs. byte array | Hashes match when all bytes are read in order |
| Unicode strings | Charset is specified; input bytes and test vectors align with partner services |
| `"abc"` vs. `"abc\n"` | Clearly distinguish that the two strings have different bytes; any newline normalization must be specified |
| Hex/Base64 encode → decode | Round-trip matches the entire original `byte[]`; no `00` bytes lost |
| Empty file, large file, short reads | Hash includes only actual bytes read; independent of buffer size |
| Reusing instance after `digest` | Previous message data is not concatenated into the next message |
| Invalid hex / unsupported algorithm | Appropriate error is raised; no silent fallback |
| I/O failure mid-read | Incomplete stream data is never accepted as a valid full-file hash |

You can add the following JUnit 5 class to the test source set of a project configured with JUnit Jupiter. **This is a JUnit test without `main` and must be run via JUnit Platform/Gradle or an IDE.**

```java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.HexFormat;
import org.junit.jupiter.api.Test;

class DigestContractTest {
    @Test
    void sha256KnownAnswer() throws Exception {
        byte[] input = "abc".getBytes(StandardCharsets.UTF_8);
        byte[] actual = MessageDigest.getInstance("SHA-256").digest(input);

        assertEquals(
                "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
                HexFormat.of().formatHex(actual)
        );
        assertEquals(32, actual.length);
    }

    @Test
    void incrementalAndHexRoundTrip() throws Exception {
        byte[] full = MessageDigest.getInstance("SHA-256")
                .digest("abc".getBytes(StandardCharsets.UTF_8));

        MessageDigest parts = MessageDigest.getInstance("SHA-256");
        parts.update("a".getBytes(StandardCharsets.UTF_8));
        parts.update("bc".getBytes(StandardCharsets.UTF_8));
        byte[] split = parts.digest();

        assertArrayEquals(full, split);
        assertArrayEquals(
                full, HexFormat.of().parseHex(HexFormat.of().formatHex(full))
        );
    }
}
```

Both assertion groups protect both **byte extraction** and the **update/digest lifecycle**. A test checking only a 64-character hex length would fail to catch choosing the wrong algorithm or hashing `"abc\n"` by mistake.

## 10. Common Errors and Remedies

| Error | Cause | Fix |
| --- | --- | --- |
| Different machines produce different hashes for “identical” text | Differing charset, BOM, LF/CRLF, or Unicode normalization | Print input bytes in test environments; standardize on UTF-8 and canonicalization |
| Hash of Base64 mismatches original file checksum | Hashing Base64 text instead of decoded bytes | Call `Base64.getDecoder().decode` before hashing binary data |
| File hash wrong on final chunk | `update(buffer)` feeds unused buffer tail | Call `update(buffer, 0, n)` with the actual read count `n` |
| Hex result drops leading zeros | Converting byte arrays via integers or formatting fewer than 2 chars per byte | Use `HexFormat.of().formatHex` |
| Digest turns into garbled characters or `�` | Coercing `byte[]` to a UTF-8 `String` | Use hex/Base64 for display; byte arrays for computation |
| Second `digest` call returns a different result | `digest` resets state; second call hashes empty message | Save the first result; explicitly feed new data |
| Concurrent request hashes are erratic | Sharing one mutable `MessageDigest` instance | Give each task its own instance |
| Test passes with 64 hex chars despite wrong data | Checking length instead of expected digest | Use known-answer vectors and fixed input bytes |
| Using checksum to prove sender | Hash contains no secret key | Use HMAC/signature or a trusted checksum reference channel |
| Using raw SHA-256 to store passwords | Fast hash allows rapid password guessing | Use a password KDF with salt/work factor per current security standards |
| Ignoring I/O exceptions during reads | Digest computed over an incomplete file | Finalize/record only after the stream completes successfully |
| Falling back automatically when provider lacks algorithm | Breaks protocol and may weaken security | Fail explicitly; inspect configuration and supported algorithms |

## 11. Implementation Checklist

- [ ] Algorithm is specified by standard JCA name, matching purpose and environment.
- [ ] Exact message bytes are defined; for text, agreed charset and normalization rules are applied.
- [ ] For large files, stream in chunks using actual read count `n` rather than loading the entire file into RAM unnecessarily.
- [ ] Each task uses its own `MessageDigest` instance; `digest` is called only after all data is fed.
- [ ] Binary results are represented consistently in hex or Base64; encoding/decoding loses no bytes.
- [ ] When comparing, parse the string and verify algorithm/length first; compare digest bytes.
- [ ] Trust reference checksums only over a trusted channel; use HMAC/signatures when authentication is needed.
- [ ] Never use plain SHA-256/SHA-3 to store passwords.
- [ ] Include known-answer vectors, chunking, Unicode, empty/large files, and I/O failure tests.

## 12. Review Questions

1. Why do `"abc"` and `"abc\n"` have different SHA-256 hashes?
2. Which bytes are hashed when calling `update(buffer, 0, 120)`?
3. After calling `digest()`, if you call `digest()` again without feeding bytes, what data is hashed?
4. How many characters do 32 SHA-256 bytes take in hex and in standard Base64?
5. Given a Base64 string representing image bytes, why does hashing the Base64 string differ from hashing the image file?
6. If a downloaded file matches a hash published on the same untrusted website, is the author verified?
7. When should you use `MessageDigest`, and when do you need `Mac` or a digital signature?

**Suggested answers:** (1) Differing newline byte; (2) the exact 120 bytes starting at index 0; (3) the empty message because `digest` resets state; (4) 64 hex characters, 44 Base64 characters with padding; (5) different input byte sequences; (6) no, a trusted hash source or cryptographic authentication is required; (7) hash for fingerprints/checksums, HMAC/signatures when tamper-resistant origin verification is required.

## References

- [Oracle Java SE 21: MessageDigest](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/MessageDigest.html)
- [Oracle Java SE 21: HexFormat](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/HexFormat.html)
- [Oracle Java SE 21: Base64](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Base64.html)
- [Oracle Java SE 21: Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/21/docs/specs/security/standard-names.html)
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)

A reliable digest check starts with **well-defined input bytes**, followed by algorithm selection, update lifecycle, output encoding, and the trust model of the reference checksum.