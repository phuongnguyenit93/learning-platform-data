# SHA3-224, SHA3-256, SHA3-384, and SHA3-512 Hash Functions in Java

## Learning Objectives

After this lesson, you will be able to explain what SHA-3 is and why the four algorithms SHA3-224, SHA3-256, SHA3-384, and SHA3-512 produce different outputs; choose the appropriate variant; use the JDK's built-in `java.security.MessageDigest` API to hash text or data streams; verify results against test vectors; and recognize where a hash value **cannot replace** a message authentication code, digital signature, or password-storage mechanism.

SHA-3 is a family of cryptographic hash functions standardized in **NIST FIPS 202**, based on the **Keccak** design. All four requested algorithms produce fixed-length digests from variable-length inputs. They have been present in the Java Cryptography Architecture (JCA) since **Java 9** and remain standard algorithms in modern JDKs. The standalone example below uses **Java 17+** to take advantage of `HexFormat`; `MessageDigest` with SHA-3 itself does not require Java 17.

## 1. What Does a Cryptographic Hash Function Do?

You can think of a hash function as taking an arbitrary sequence of **bytes** and returning a short sequence of bytes whose length is determined by the algorithm:

```text
Original data -- UTF-8 / bytes --> SHA3-256 --> 32-byte digest --> 64 hex chars
       "abc"               3a985da74fe225b2045c172d6bd390bd...
```

Three properties to understand:

- **Deterministic:** the same algorithm and identical input bytes always yield the same output bytes on any compliant implementation.
- **Cryptographically one-way:** there is no “hash decryption” operation to recover the original message. However, guessable inputs (weak passwords, short PINs) can still be brute-forced.
- **Collision and preimage resistance:** it is computationally infeasible to find two distinct messages with the same digest (collision) or construct a message matching a given digest (preimage). This is computational difficulty, **not a guarantee that collisions do not exist**.

The strong change in output when a small part of the input changes is commonly called the *avalanche effect*. It can be observed in examples, though a few examples do not prove the security of the entire algorithm.

**SHA-3 neither encrypts nor decrypts.** A digest keeps no data secret, carries no key, and does not itself authenticate who created the message. Hashing is suitable for integrity verification when the reference hash is obtained through a trusted channel.

## 2. Comparing the Four SHA-3 Algorithms

In FIPS 202, the four variants use a sponge construction with a 1,600-bit Keccak state; they differ in **rate** (the portion absorbing data per permutation step), **capacity**, and digest bit length.

| JCA Algorithm Name | Digest Length | Bytes | Hex String | Rate `r` (bits/bytes) | Capacity `c` (bits) | Approximate Collision Resistance |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `SHA3-224` | 224 bits | 28 | 56 chars | 1152 / 144 | 448 | 112 bits |
| `SHA3-256` | 256 bits | 32 | 64 chars | 1088 / 136 | 512 | 128 bits |
| `SHA3-384` | 384 bits | 48 | 96 chars | 832 / 104 | 768 | 192 bits |
| `SHA3-512` | 512 bits | 64 | 128 chars | 576 / 72 | 1024 | 256 bits |

For these four variants, `r + c = 1600` and `c = 2 × digest bit length`. Under generic attack models and FIPS 202 strength tables, finding a collision takes roughly `2^(n/2)` operations for an `n`-bit digest, and preimage search takes roughly `2^n` (this guarantee is not always realized if usage, protocol, or system design introduces weaknesses).

**Role of each variant:**

- **SHA3-224:** 28-byte digest, roughly 112-bit collision resistance; useful when a protocol explicitly specifies 224 bits. For new designs requiring 128-bit collision resistance, do not choose 224 merely to save four bytes compared to SHA3-256.
- **SHA3-256:** 32-byte digest, roughly 128-bit collision resistance. This is the common balanced choice for a new protocol **once the SHA-3 family has been chosen**.
- **SHA3-384:** 48-byte digest, suitable when a protocol or security target requires a longer output.
- **SHA3-512:** 64-byte digest, roughly 256-bit collision resistance; used when required by protocol or when greater digest length/security margin is needed. Size and speed may be unfavorable on some platforms, so measure on real workloads.

A 512-bit length **does not mean every application needs SHA3-512**. Selection must consider protocol specifications, security requirements, compatibility, data size, and peer capabilities. Never rename or substitute a prescribed algorithm on your own: digests from different algorithms will not match, even if their lengths match.

## 3. The SHA-3 Sponge Mechanism: Understanding Enough to Use It Correctly

SHA-3 is based on the *sponge* construction:

```text
Byte message
      |
      v
[Domain separation + SHA-3 standard padding]
      |
      v
[Absorb]  -- ingest blocks up to r bits into the 1600-bit Keccak state
      |
      v
[Keccak-f[1600]] -- permute state through rounds
      |
      v
[Squeeze] -- extract fixed output bits: 224 / 256 / 384 / 512
      |
      v
Digest
```

Across the four variants, a larger **capacity** yields a smaller **rate**: from 144 bytes for SHA3-224 down to 72 bytes for SHA3-512. This affects how much data is absorbed per permutation, though you cannot assert relative speed across all CPUs/JVMs without benchmarking.

Key takeaway: `SHA3-256` and `SHA3-512` **are not the same hash merely truncated to different lengths**. Each variant has its own sponge parameters. Truncating the first 32 bytes of `SHA3-512(input)` will **not** produce `SHA3-256(input)`.

**Distinguishing commonly confused algorithm names:**

1. `SHA3-256` differs from `SHA-256`: SHA-256 belongs to **SHA-2/FIPS 180**, while SHA3-256 belongs to **SHA-3/FIPS 202**. Both return 256 bits, but they are incompatible.
2. `SHA3-256` also differs from **Keccak-256** as used by convention in some blockchain ecosystems, because the SHA-3 standard applies different domain separation and padding rules. When a service specifies “Keccak-256”, you cannot call `MessageDigest.getInstance("SHA3-256")` and expect matching output.
3. `SHA3-256` differs from `SHAKE256`. SHAKE is an XOF (*extendable-output function*) family also in FIPS 202, with different output-length semantics and domain separation. Never swap them merely because both contain “256”.

In Java programming, **you should never implement permutation, padding, or bit ordering yourself**. To avoid subtle cryptographic bugs, use algorithms provided by a trusted JCA provider and verify against test vectors.

## 4. Modern Java API: `MessageDigest`

Java exposes all four algorithm names via `java.security.MessageDigest`:

```java
MessageDigest digest = MessageDigest.getInstance("SHA3-256");
byte[] output = digest.digest("abc".getBytes(StandardCharsets.UTF_8));
String hex = HexFormat.of().formatHex(output);
```

This is a **snippet**: in a Java file, you must import `java.security.MessageDigest`, `java.nio.charset.StandardCharsets`, and `java.util.HexFormat`; `getInstance` can throw `NoSuchAlgorithmException`. `HexFormat` has been available since Java 17.

Core operations:

| API | Purpose and Key Notes |
| --- | --- |
| `MessageDigest.getInstance("SHA3-224")` | Obtain an implementation from registered providers. Avoid hardcoding a provider name without a specific reason. |
| `digest(byte[])` | Hash the entire input byte array at once and finalize. Returns `byte[]`, **not a hex string**. |
| `update(byte[])` or `update(byte[], offset, length)` | Feed bytes incrementally in exact order, useful for large or chunked data. |
| `digest()` | Finalize after `update(...)` calls, return the digest, and reset the instance to its initial state. |
| `reset()` | Discard accumulated data to cancel the current computation and restart from scratch. |
| `getDigestLength()` | Digest length in bytes reported by the provider; some implementations may return 0, so check actual array length as well. |
| `MessageDigest.isEqual(byte[], byte[])` | Dedicated API for comparing digest arrays. When comparing secret authentication values, use this instead of ordinary hex-string comparison. |

**SHA-3 input is bytes, not “characters” or “filenames”.** Therefore, two programs hashing the same text must agree on character encoding. For Unicode, call `getBytes(StandardCharsets.UTF_8)` (or the byte encoding specified by the protocol) instead of relying on `Charset.defaultCharset()`. For example, `"abc"` in UTF-8 is three bytes: `61 62 63` (hex).

Treat each `MessageDigest` object as the **mutable state for a single hash pass**. Do not share one instance across concurrent threads calling `update`; create a separate instance per calculation or per thread with a clear lifecycle. Once `digest()` is called, the state is reset: if you want to hash additional data **appended to the previous message**, you must feed all data again or keep an unfinalized instance.

## 5. Standalone Java 17+ Example: All Four SHA-3 Variants, Test Vector, and Stream Hashing

This example computes digests of the ASCII string `"abc"` using all four algorithms, checks lengths, compares against the standard SHA3-256 vector, compares incremental `update` against `digest(byte[])`, demonstrates automatic reset, checks changed input, and hashes a file using an 8 KiB stream buffer.

Save as **`Sha3DigestDemo.java`**:

```java
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.HexFormat;

public final class Sha3DigestDemo {
    private static final String[] ALGORITHMS = {
            "SHA3-224", "SHA3-256", "SHA3-384", "SHA3-512"
    };
    private static final int[] EXPECTED_BYTES = {28, 32, 48, 64};
    private static final String SHA3_256_ABC =
            "3a985da74fe225b2045c172d6bd390bd"
            + "855f086e3e9d525b46bfe24511431532";

    private static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    private static byte[] hashFile(Path path, String algorithm) throws Exception {
        MessageDigest digest = MessageDigest.getInstance(algorithm);
        try (InputStream input = Files.newInputStream(path)) {
            byte[] buffer = new byte[8192];
            int length;
            while ((length = input.read(buffer)) != -1) {
                digest.update(buffer, 0, length);
            }
        }
        return digest.digest();
    }

    public static void main(String[] args) throws Exception {
        byte[] message = "abc".getBytes(StandardCharsets.UTF_8);

        for (int i = 0; i < ALGORITHMS.length; i++) {
            MessageDigest digest = MessageDigest.getInstance(ALGORITHMS[i]);
            byte[] result = digest.digest(message);
            check(result.length == EXPECTED_BYTES[i], "Wrong digest length");
            System.out.println(ALGORITHMS[i] + " (" + result.length
                    + " bytes): " + HexFormat.of().formatHex(result));
        }

        byte[] expected = HexFormat.of().parseHex(SHA3_256_ABC);
        byte[] oneShot = MessageDigest.getInstance("SHA3-256").digest(message);
        check(MessageDigest.isEqual(expected, oneShot), "SHA3-256 test vector");
        System.out.println("PASS published SHA3-256 abc vector");

        MessageDigest incremental = MessageDigest.getInstance("SHA3-256");
        incremental.update((byte) 'a');
        incremental.update("bc".getBytes(StandardCharsets.UTF_8));
        check(MessageDigest.isEqual(oneShot, incremental.digest()),
                "Incremental hashing differs from one-shot");
        System.out.println("PASS incremental equals one-shot");

        MessageDigest reusable = MessageDigest.getInstance("SHA3-256");
        check(MessageDigest.isEqual(reusable.digest(message),
                reusable.digest(message)), "digest() must reset state");
        System.out.println("PASS digest automatically resets state");

        byte[] altered = "abd".getBytes(StandardCharsets.UTF_8);
        check(!MessageDigest.isEqual(oneShot,
                MessageDigest.getInstance("SHA3-256").digest(altered)),
                "Different sample messages unexpectedly equal");
        System.out.println("PASS changed input changes sample digest");

        Path temp = Files.createTempFile("sha3-demo-", ".txt");
        try {
            Files.write(temp, message);
            check(MessageDigest.isEqual(oneShot,
                    hashFile(temp, "SHA3-256")), "File hash mismatch");
            System.out.println("PASS streamed file equals in-memory digest");
        } finally {
            Files.deleteIfExists(temp);
        }
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 --release 17 Sha3DigestDemo.java
java Sha3DigestDemo
```

Stdout (full hex strings, unabbreviated):

```text
SHA3-224 (28 bytes): e642824c3f8cf24ad09234ee7d3c766fc9a3a5168d0c94ad73b46fdf
SHA3-256 (32 bytes): 3a985da74fe225b2045c172d6bd390bd855f086e3e9d525b46bfe24511431532
SHA3-384 (48 bytes): ec01498288516fc926459f58e2c6ad8df9b473cb0fc08c2596da7cf0e49be4b298d88cea927ac7f539f1edf228376d25
SHA3-512 (64 bytes): b751850b1a57168a5693cd924b6b096e08f621827444f70d884f5d0240d2712e10e116e9192af3c91a7ec57647e3934057340b4cf408d5a56592f8274eec53f0
PASS published SHA3-256 abc vector
PASS incremental equals one-shot
PASS digest automatically resets state
PASS changed input changes sample digest
PASS streamed file equals in-memory digest
```

**Explanation of results:**

1. All four standard names go through the same `getInstance` API and yield digests of 28, 32, 48, and 64 bytes respectively. `HexFormat.of()` produces lowercase hex strings where each byte becomes two characters.
2. The `SHA3-256("abc")` test vector is compared against a known hex string independent of the current run. This tests algorithm correctness; if you only compare two calls to the same provider, a consistently broken implementation could still pass.
3. `update('a')` followed by `update("bc")` must equal a one-shot hash of `"abc"`. Splitting the message into chunks must **not** alter the digest as long as byte order is preserved.
4. Two consecutive `reusable.digest(message)` calls return the same result because `digest` finalizes and resets the state. If you want to hash `"abcabc"`, you cannot assume the second call appends to the first.
5. Testing `"abd"` producing a different digest from `"abc"` is an illustrative negative test, not a mathematical proof that collisions are impossible.
6. The fixture file is created in and deleted from a temporary directory. Data is read via `InputStream` in byte-array chunks so the entire file need not be loaded into RAM. In applications, `hashFile(path, "SHA3-256")` can be used with validated file paths.

**These sample values are all standard SHA-3 outputs for the three bytes `0x61 0x62 0x63`; they are neither SHA-2 nor Keccak-256.** If another tool produces different output, check the algorithm name and input bytes before suspecting the provider.

## 6. Applying SHA-3 to File and Data Integrity Checks

Suppose you receive `release.zip` together with a digest published by the issuer over a **trusted channel**. The verification flow is:

```text
Trusted source
   └─ algorithm "SHA3-256", reference digest in hex
                     |
File release.zip ─ read bytes via stream ─ SHA3-256
                     |
              Compare 32-byte digests
                     |
               Match / mismatch
```

A hash value should be stored alongside its **algorithm name**. An internal manifest design might specify:

```text
algorithm: SHA3-256
encoding: lowercase-hex
file: release.zip
sha3: <64 hex chars taken from the digest of that file>
```

The line starting with `<` only describes the field placeholder in the **format example**, not an actual file digest. In real implementations, the schema must require exactly 64 hex characters for SHA3-256, enforce case rules when specified by the protocol, and reject substituting another algorithm merely because a string happens to have the same length.

When comparing:

- Parse the **trusted** hex digest into `byte[]` with `HexFormat.of().parseHex(...)`, check its length, and compare against the computed digest using `MessageDigest.isEqual(...)`.
- Compute over raw bytes; do not read binary files as `String` or normalize line endings automatically.
- The same path can be modified between read time and use time; in critical systems, bind to a trusted snapshot/descriptor or ensure the file cannot change between those two points.
- Log the algorithm name, schema version, digest source, and mismatches in a structured manner; do not log unnecessary sensitive data.

**A hash does not guarantee origin.** If an attacker modifies both the file and the digest placed beside it, comparison will still “match”. To defend against deliberate tampering, use a **digital signature** from the publisher or a **MAC/HMAC** with a secret key (following the agreed algorithm and key-management contract), and verify it before trusting the data. A digital signature is not equivalent to hashing and posting a public digest.

## 7. Algorithm Selection and Security in New Applications

### When `SHA3-256` Is a Sound Choice

Choose `SHA3-256` when your protocol, system, or algorithm-diversity requirement mandates SHA-3 with a 256-bit digest and roughly 128-bit collision resistance. Examples include fingerprinting immutable objects, verifying integrity against authenticated digests, serving as a component in a signing workflow, or content addressing under a carefully designed protocol.

**Do not assume SHA-3 is a mandatory upgrade over SHA-2.** Both SHA-2 and SHA-3 remain used in modern systems; SHA-3 uses a different cryptographic construction. When interacting with an API that requires `SHA-256`, switching to `SHA3-256` breaks compatibility. Even when both emit 256 bits, the algorithm name is a **mandatory** part of the communication contract.

### Cases Where a Raw SHA-3 Digest Must Not Be Used Directly

- **Passwords:** never store plain `SHA3-256(password)` or `SHA3-512(password)`. Fast cryptographic hashes lack per-account salts and tunable work factors. For new designs, use a dedicated password-hashing scheme such as **Argon2id**, or a platform/policy-appropriate option like **scrypt/PBKDF2** with a unique random salt and managed cost parameters; keep stored formats parameterized for future upgrades.
- **Message authentication:** a bare `SHA3-256(data)` digest does not identify the sender. Use HMAC or a MAC with an agreed algorithm; never construct ad-hoc `hash(secret + message)` schemes as a substitute for a MAC protocol. Some providers support `HmacSHA3-256`, but always verify standard algorithm names/provider support and real interoperability requirements before selecting it.
- **Data encryption:** SHA-3 cannot recover plaintext. When confidentiality and integrity are needed, choose an appropriate authenticated encryption mechanism such as **AES-GCM** and manage nonces/keys properly; a hash is only a component if specified by a protocol.
- **Randomness or secret tokens:** hashing a predictable value does not turn it into good entropy. Generate random values with an appropriate `SecureRandom` and manage keys/tokens per policy.
- **Copy protection or access control:** identical hashes do not prove a caller is authorized. Access rights must be enforced in dedicated authentication/authorization layers.

### Byte Conventions and Multi-System Interoperability

Visually identical text can have different bytes due to UTF-8 vs. UTF-16, Unicode normalization (NFC/NFD), `LF` vs. `CRLF` line endings, leading/trailing whitespace, or JSON serialization order. Hashes match only when the **input byte sequences match identically**. When designing signatures or protocols for structured text, define canonicalization (if needed) **before the hash step**, and apply it consistently on all sides. Never trim, lowercase, or alter data arbitrarily just to “make the hash match”.

For example, hashing `"abc\n"` differs from hashing `"abc"`. If a downloaded file differs by a single byte due to line-ending translation, SHA-3 produces a different digest even though an editor displays them nearly identically.

## 8. Multi-Level SHA-3 Testing

A test suite should verify **standard algorithm behavior**, **input data**, **stream boundaries**, and **protocol contracts**. Reference matrix:

| Case | Data / Setup | Appropriate Assertion |
| --- | --- | --- |
| Known-answer test (KAT) | Three UTF-8 bytes `"abc"` | All four digests must match the test vectors in the stdout above, not just length. |
| Empty message | Byte array `new byte[0]` | Result equals the standard vector for empty input; do not assume empty hash is all zero bytes. |
| Digest lengths | Four standard names | 28/32/48/64 bytes respectively; 56/64/96/128 lowercase hex characters. |
| Streaming | Same bytes fed via one-shot vs. multiple `update` calls | Digests match regardless of chunk boundaries as long as byte order is preserved. |
| Rate boundaries | Data sizes around `r - 1`, `r`, and `r + 1` bytes; e.g., SHA3-256: 135/136/137 | Chunked hash equals one-shot; catches padding/buffering bugs against independent reference vectors. |
| Unicode documents | Vietnamese diacritics, emoji, combining marks | Hash computed over the specified encoding/normalization matches reference bytes. |
| Digest state | `update`, `digest`, `reset`, consecutive runs | No state leakage between messages after finalization; no accidental concatenation. |
| Altered input | `"abc"` and `"abd"` | Different digests for the two test samples, while recognizing this does not prove collision resistance. |
| Incompatibility | `SHA-256`/`SHA3-256`/`Keccak-256`/`SHAKE` | Outputs are not interchangeable across different algorithm contracts. |
| Provider/runtime | Supported JDKs, varying provider environments | `MessageDigest.getInstance` resolves the requested algorithm; KATs pass or missing algorithm fails explicitly. |
| Real file scenarios | Large binary files, 0-byte files, modified files | Byte stream hashes accurately; mismatches are handled; I/O errors are not treated as hash mismatches. |

In automated tests, do not hardcode an assumption that the provider will always be named `SUN` across all runtimes. You may log `digest.getProvider().getName()` for diagnostics, while the key PASS condition is **matching standard vectors and adhering to the protocol**.

**Known-answer tests are stronger than checking self-consistency across two runs.** An implementation with endianness, padding, or algorithm-name bugs can still produce consistent but non-standard output. For large payloads, compare against independent vectors or a verified reference implementation rather than using the same provider as its own oracle.

## 9. Common Mistakes and Fixes

| Mistake | Why It Is Wrong | Correct Approach |
| --- | --- | --- |
| Using `"SHA-256"` and calling it SHA-3 | SHA-2 is a different function despite both being 256-bit. | Use `"SHA3-256"` explicitly when the contract specifies SHA-3. |
| Using Keccak-256 to match SHA3-256 | Different domain separation/padding. | Distinguish algorithm identifiers in the protocol and test vectors for each variant. |
| Truncating SHA3-512 output to 32 bytes | Does not produce SHA3-256. | Call `MessageDigest.getInstance("SHA3-256")` directly. |
| Hashing `String.getBytes()` without a charset | Input bytes can vary across environments. | Use `StandardCharsets.UTF_8` or the agreed encoding. |
| Hashing files via `Files.readString(...)` | Decodes text, alters line endings, or corrupts binary data. | Use `InputStream` and update `MessageDigest` directly from bytes. |
| Calling `update` from multiple threads on one digest | Loses message boundaries and byte order. | Give each hash pass its own instance and sequential update chain. |
| Treating a hash beside a file as a digital signature | An attacker can replace both. | Use a trusted digest source / MAC / digital signature per authentication requirements. |
| Storing passwords with raw SHA3-512 | Too fast for password storage and lacks per-account salt/cost. | Use a dedicated password processor with salt and work factor. |
| Testing only `result != null` | Misses wrong algorithm, byte order, padding, and input errors. | Test standard vectors, lengths, streaming, encoding, and I/O errors. |
| Swallowing `NoSuchAlgorithmException`/`IOException` | Can mark verification as succeeded when hashing never completed. | Report contextual errors, abort verification, and handle per policy. |

## 10. Self-Practice Exercises

1. Modify `Sha3DigestDemo` to verify all four `"abc"` vectors against their corresponding hex strings from stdout using `HexFormat.of().parseHex(...)`. The test should fail immediately if any byte differs.
2. Create payloads of exactly 135, 136, and 137 bytes for SHA3-256; hash the same payload in three ways: one-shot, byte-by-byte `update`, and `InputStream`. Why must all results match?
3. Hash the two strings `"xin chào"` and `"xin chào\n"` in UTF-8; compare their digests. Explain the role of newlines and data canonicalization.
4. Suppose `archive.zip` and `archive.zip.sha3` are downloaded from an untrusted server. If both are altered simultaneously, why is a matching digest insufficient to authenticate the file's author? Propose a suitable mechanism.
5. A partner requires `SHA-256`, while your team proposes `SHA3-256` because “both are 256 bits”. What happens if you switch algorithms unilaterally without updating the protocol and both parties?

## Key Takeaways

- **Four standard names in Java:** `SHA3-224`, `SHA3-256`, `SHA3-384`, `SHA3-512`, producing **28, 32, 48, and 64 bytes**.
- SHA-3 uses a Keccak *sponge*, a different design family from SHA-2; SHA-3 variants are not truncations of one another.
- JCA's `MessageDigest` operates on bytes, supporting streaming `update` and `digest`; `HexFormat` formats hex in Java 17+.
- Tests must verify against **independent standard vectors**, checking input bytes/encoding and chunking behavior.
- A hash is not encryption, not a password-storage method, and does not itself provide message authentication.

### Applicable Standard References

- [NIST FIPS 202 — SHA-3 Standard: Permutation-Based Hash and Extendable-Output Functions](https://doi.org/10.6028/NIST.FIPS.202) — defines the four SHA-3 functions, sponge construction, rate/capacity, and security strength; see Section 6 and Appendix A.
- [Java SE 21 — Standard Algorithm Names, MessageDigest](https://docs.oracle.com/en/java/javase/21/docs/specs/security/standard-names.html) — JCA algorithm names and digest lengths.
- [Java SE 21 — `java.security.MessageDigest`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/MessageDigest.html) — lifecycle of `update`, `digest`, `reset`, and `isEqual`.
- [Java SE 21 — `java.util.HexFormat`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/HexFormat.html) — converting between `byte[]` and hex in modern Java.