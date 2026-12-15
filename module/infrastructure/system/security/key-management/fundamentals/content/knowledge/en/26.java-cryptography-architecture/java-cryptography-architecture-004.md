# MessageDigest

MessageDigest is the API in the Java Cryptography Architecture (JCA) used to compute cryptographic hash values from data. A hash value has a fixed length determined by the algorithm, represents the input content, and is typically used for integrity checks, creating data fingerprints, or serving as a building block in cryptographic protocols.

In the SECURITY_KEY_MANAGEMENT_FUNDAMENTALS module, MessageDigest helps explain how Java applications handle cryptographic data and distinguishes hash functions from encryption, MACs, and digital signatures. A hash is not a secret key and cannot be decrypted back to the original data. However, choosing the wrong algorithm or using hashes for the wrong purpose can undermine the security guarantees a system requires.

## 1. What is a Cryptographic Hash Function?

A cryptographic hash function takes an input of arbitrary length and produces a fixed-length output called a digest or hash value. For example, SHA-256 always produces 256 bits (32 bytes), whether the input is a short word or a multi-gigabyte file.

A good cryptographic hash function typically exhibits these properties:

- **Determinism:** the same byte sequence input always produces the same digest.
- **One-wayness:** from a digest, it is computationally infeasible to recover the original input.
- **Collision resistance:** it is computationally infeasible to find two different inputs that produce the same digest.
- **Second-preimage resistance:** given one input, it is computationally infeasible to find a different input with the same digest.
- **Preimage resistance:** given a digest, it is computationally infeasible to find an input that produces that digest.
- **Avalanche effect:** a small change in input causes a large, unpredictable change in the digest.

A digest is not ciphertext. There is no decryption key to recover data from a hash. Nor should a digest be treated as proof of sender authenticity unless a secret key or digital signature protects it.

Hashing also does not hide low-entropy data with few possible choices. If the input is a predictable value such as a PIN or a common word, an attacker can test candidates, compute their hashes, and compare. This is one reason not to use MessageDigest directly to store passwords.

## 2. Collision, Preimage, and Security Bounds

The three preimage and collision properties address different problems:

| Property | Attacker's Problem | Meaning |
|---|---|---|
| Preimage resistance | Given digest H, find data x such that hash(x) = H | Prevents reversing data from a digest |
| Second-preimage resistance | Given data x, find y != x such that hash(y) = hash(x) | Prevents replacing known data with different data having the same hash |
| Collision resistance | Independently find two distinct inputs x and y such that hash(x) = hash(y) | Prevents pre-creating two different contents with the same digest |

For an ideal hash function with an n-bit output, finding a collision via random search has complexity roughly 2^(n/2) due to the birthday paradox. Finding a preimage has complexity roughly 2^n. This is an ideal model; structural weaknesses in an algorithm can make the practical cost much lower.

For example, SHA-256 has a 256-bit output, so its ideal collision resistance is around 128 bits. MD5 and SHA-1 have practical collision attacks, so they should not be used for digital signatures, certificates, or new security purposes. A legacy system might still need to read SHA-1 digests for compatibility, but a replacement plan is required.

## 3. Common Algorithms

| Algorithm | Digest Length | Evaluation and Usage |
|---|---:|---|
| MD5 | 128 bits | Broken for collision resistance; use only for compatibility or detecting accidental corruption in non-adversarial contexts |
| SHA-1 | 160 bits | No longer suitable where collision resistance is required |
| SHA-256 | 256 bits | Common choice for integrity checks and as a component of modern cryptographic mechanisms |
| SHA-384 | 384 bits | Member of SHA-2, often chosen when higher security margin or matching cipher suite compatibility is needed |
| SHA-512 | 512 bits | Member of SHA-2, longer output; performance depends on platform and provider |
| SHA3-256 | 256 bits | Member of SHA-3, sponge construction distinct from SHA-2; used when policy or system selects SHA-3 |

In new applications, SHA-256 is a reasonable default for many data hashing scenarios. SHA-384, SHA-512, or SHA3-256 may be appropriate depending on compatibility requirements, policy, and performance. Do not choose an algorithm solely for a longer digest; evaluate the threat model and platform support.

The algorithm names supported by JCA depend on the JDK and installed providers. SHA-3 is standardized in modern Java versions, but applications should still check algorithm availability in the runtime environment rather than assuming all providers are identical.

## 4. MessageDigest in the Java Cryptography Architecture

JCA provides a unified API layer for cryptographic services. Applications call the API by service name and algorithm; providers supply the concrete implementation. For hashing, the central class is java.security.MessageDigest.

~~~mermaid
flowchart TD
    A[Java Application] --> B[MessageDigest API]
    B --> C[Provider selection]
    C --> D[Provider A: SHA-256]
    C --> E[Provider B: SHA3-256]
    D --> F[Digest bytes]
    E --> F
~~~

Applications create an instance with getInstance, for example:

~~~java
MessageDigest digest = MessageDigest.getInstance("SHA-256");
~~~

JCA locates a provider supporting the requested algorithm. If no matching algorithm is available, the method throws NoSuchAlgorithmException. You can inspect the selected provider with getProvider and the algorithm name with getAlgorithm. In environments with compliance or cryptographic certification requirements, configure providers per organizational policy and test against the exact production configuration.

Do not implement SHA-256 or other hash algorithms in application code. Use implementations supplied by the platform or a trusted provider.

## 5. Computing a Digest for Small Data

For data already in memory, convert strings to bytes using an explicit charset and then call digest:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public class HashText {
    public static void main(String[] args) throws NoSuchAlgorithmException {
        String message = "Java Cryptography Architecture";
        byte[] input = message.getBytes(StandardCharsets.UTF_8);

        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        byte[] hash = digest.digest(input);

        System.out.println(HexFormat.of().formatHex(hash));
    }
}
~~~

The HashText example uses HexFormat, an API introduced in Java 17. On older JDKs, use an appropriate library or helper function to convert bytes to hexadecimal.

Do not rely on the machine's default charset to convert strings to bytes. The same character string can encode to different bytes if charsets differ; UTF-8 is the common choice and must be standardized consistently across systems.

The SHA-256 hash of the ASCII/UTF-8 byte sequence "abc" is:

~~~text
ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad
~~~

This is a useful test vector to verify API calls and digest representation. When comparing results across systems, ensure inputs are byte-for-byte identical, including encoding, Unicode normalization, line endings, and whitespace.

## 6. Processing Data Incrementally

MessageDigest supports update to accept data in chunks. This approach fits large files or network streams because the application does not need to load all data into memory.

~~~java
import java.io.InputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

public class HashFile {
    public static byte[] sha256(Path path)
            throws IOException, NoSuchAlgorithmException {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        byte[] buffer = new byte[8192];

        try (InputStream input = Files.newInputStream(path)) {
            int count;
            while ((count = input.read(buffer)) != -1) {
                digest.update(buffer, 0, count);
            }
        }

        return digest.digest();
    }
}
~~~

The stream is processed sequentially: on each read, only the actual bytes received are passed to update. At the end of the stream, digest() returns the final digest. Buffer size affects I/O and memory performance, but does not change the hash result.

Another option is DigestInputStream, which wraps an InputStream and automatically updates a MessageDigest as data is read. Either way, you must read the entire stream to hash the full content. Stopping early produces a digest of only the portion read.

## 7. Lifecycle of a MessageDigest Object

Key methods:

| Method | Function |
|---|---|
| getInstance(algorithm) | Creates an instance for the requested algorithm |
| update(byte) / update(byte[]) | Feeds bytes into the data being hashed |
| update(buffer, offset, length) | Feeds a slice of a byte array |
| digest() | Finalizes the operation and returns the digest |
| digest(input) | Hashes the supplied data and returns the digest |
| reset() | Resets the object to its initial state |
| getDigestLength() | Returns the digest length in bytes, if supplied by the provider |
| getAlgorithm() | Returns the algorithm name |
| getProvider() | Returns the provider supplying the implementation |

After calling digest(), the MessageDigest object is reset to its initial state per the API contract. The object can be reused for another message, provided data from different messages is never mixed.

MessageDigest is not designed for multiple threads calling update/digest concurrently on the same instance without synchronization. The simple and safe approach is to create a separate instance per operation or per thread. Do not share an active hashing instance across concurrent requests.

## 8. Comparing Digests Safely

To check whether a file matches an expected digest, compute the digest from the received data and compare it against a digest obtained from a trusted source. The snippet below is illustrative; the application must supply functions to load the reference digest and compute the file's digest.

~~~java
import java.security.MessageDigest;

byte[] expectedDigest = loadExpectedDigest();
byte[] actualDigest = calculateDigest(file);

boolean matches = MessageDigest.isEqual(
        expectedDigest,
        actualDigest);

if (!matches) {
    throw new SecurityException("Digest mismatch");
}
~~~

MessageDigest.isEqual is provided to compare two digest arrays in a manner suitable for cryptographic data. Avoid using the == operator on byte[] because it compares object references rather than contents. Also avoid writing custom loops that return immediately at the first differing byte when comparing secret-derived values.

More importantly, the expected digest must come from a trusted source. If an attacker can replace both the file and the digest file, they can recompute the hash and make the comparison succeed. A hash does not inherently authenticate the data's creator.

## 9. How Do Hash, HMAC, and Digital Signatures Differ?

These mechanisms may all involve hash functions, but they provide different guarantees:

| Mechanism | Uses Secret Key? | Primary Guarantee | Java API |
|---|---:|---|---|
| MessageDigest | No | Produces a digest to identify content and support tamper checks when the digest is independently protected | MessageDigest |
| HMAC | Yes, shared secret key | Integrity and message authentication among parties sharing the key | javax.crypto.Mac |
| Digital signature | Yes, private signing key and public verification key | Integrity, signer authentication, and public verifiability | java.security.Signature |

If you need to authenticate messages between two services sharing a secret, use HMAC-SHA-256 instead of sending only a hash. If third parties need to verify the signer without knowing a private key, use digital signatures with appropriate private keys and certificates. Do not treat MessageDigest as if it were a MAC or signature.

Example of HMAC using the Mac API (the snippet assumes secretKey and messageBytes were created or loaded from an appropriate source):

~~~java
Mac mac = Mac.getInstance("HmacSHA256");
mac.init(secretKey);
byte[] tag = mac.doFinal(messageBytes);
~~~

HMAC keys must be generated, stored, distributed, and rotated according to key management policy. Never embed secret keys directly in source code.

## 10. MessageDigest Is Unsuitable for Password Hashing

Do not store passwords by calling SHA-256 once and saving the digest. General-purpose cryptographic hash functions are designed to execute fast; this benefits integrity checks but is harmful when protecting passwords against offline guessing attacks.

To store passwords, use a dedicated password hashing/KDF function with a unique per-password salt and tunable computational cost, such as Argon2id, scrypt, bcrypt, or PBKDF2 with policy-compliant parameters. In Java, PBKDF2 can be accessed via SecretKeyFactory with the PBKDF2WithHmacSHA256 algorithm. Libraries and platforms may additionally provide Argon2id or scrypt.

A salt is not a password or secret key; it is a unique random value per record to prevent precomputed lookup tables (rainbow tables) and to stop identical passwords from producing identical digests. Store the salt and KDF parameters alongside the verifier so the password can be verified at login. A pepper, if used, is an additional secret that must be protected separately.

Do not invent a custom password KDF by looping SHA-256 repeatedly. Use dedicated algorithms and maintained libraries.

## 11. Common Mistakes When Using MessageDigest

| Mistake | Consequence | Remediation |
|---|---|---|
| Using MD5 or SHA-1 for signatures or authentication | No longer provides required collision resistance | Migrate to SHA-256 or stronger per policy |
| Hashing strings using the default charset | Results differ across environments | Specify UTF-8 or an agreed encoding |
| Hashing only part of a file | Digest represents only partial data | Read until EOF and check I/O errors |
| Comparing byte[] with == | Compares references rather than contents | Use MessageDigest.isEqual |
| Using an unkeyed hash for source authentication | Attacker can alter both data and digest | Use HMAC or digital signatures |
| Using SHA-256 directly for passwords | Offline password guessing can run very fast | Use a password hashing/KDF scheme with salt and appropriate cost |
| Sharing a single instance across threads | Update state can be interleaved | Use a separate instance per operation/thread |
| Relying solely on algorithm name without checking provider | May run with an unexpected provider or configuration | Inspect provider and runtime policies |

## 12. Application Usage Checklist

- [ ] Choose a still-secure algorithm, typically SHA-256 or stronger per policy.
- [ ] Use MessageDigest from JCA instead of implementing hash algorithms manually.
- [ ] Convert data to bytes using a clearly specified charset, typically UTF-8.
- [ ] For large data, use chunked update calls and read the entire stream.
- [ ] Do not share a MessageDigest instance across concurrent operations.
- [ ] Compare digests using MessageDigest.isEqual when cryptographic comparison is needed.
- [ ] Obtain reference digests from a trusted source; use HMAC or digital signatures if source authentication is needed.
- [ ] Do not use general-purpose MessageDigest for storing passwords.
- [ ] Verify algorithms and providers in the actual deployment environment.
- [ ] Document the algorithm, encoding, and data normalization rules so systems produce matching digests.

MessageDigest is a foundational tool for generating hashes in Java, but a digest is only meaningful when the algorithm, data representation, and reference source are properly defined. When designing data protection, choose the right mechanism: MessageDigest for digests, HMAC for shared-key authentication, digital signatures for public verification, and dedicated KDFs for passwords.
