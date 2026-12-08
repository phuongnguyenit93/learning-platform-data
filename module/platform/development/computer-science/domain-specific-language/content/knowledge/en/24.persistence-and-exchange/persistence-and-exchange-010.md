# Integrity Checking

## 1. Integrity checking in DSL persistence and exchange

A Domain-Specific Language (DSL) typically produces many kinds of artifacts: source files, canonical configurations, schemas, modules, intermediate code, bytecode, execution plans, and input datasets. These artifacts may be saved to disk, committed to version control, packaged, transmitted over networks, or passed between services.

Throughout that lifecycle, data can be corrupted, truncated, unintentionally altered, or replaced by an unexpected version. **Integrity checking** is verifying that data retains its required content and structure relative to a reference state or defined rules.

For example, a DSL pipeline compiled into an artifact:

~~~text
orders.dsl
    |
    v
compiler
    |
    v
orders.plan
    |
    v
package
    |
    v
artifact repository
    |
    v
deployment service
~~~

Integrity checking can run after the compiler writes `orders.plan`, when the package is uploaded to the repository, after the deployment service downloads it, and before the runtime loads the artifact. Each step confirms the received data matches what was generated or published.

Integrity checking helps detect:

- Content altered due to read or write errors.
- Network-transmitted files corrupted or missing bytes.
- Artifacts truncated or reassembled out of order.
- Part of a package not matching its manifest.
- Caches returning data that does not match the key or version.
- Schemas or metadata no longer matching the artifact.
- Content modified after being signed or published, given an appropriate verification mechanism.

Integrity is a crucial property for persistence and exchange, yet does not automatically ensure data is confidential, highly available, or business-valid. A file with a valid checksum can still contain misconfiguration or malicious code if that content was flawed from the start.

## 2. Concepts to distinguish

When designing mechanisms to protect DSL artifacts, distinguish several objectives:

- **Integrity:** data has not been unintentionally or unauthorizedly altered without detection.
- **Authenticity:** confirming data truly originated from a trusted source or principal.
- **Confidentiality:** preventing unauthorized parties from reading content.
- **Availability:** ensuring data can be accessed when needed.
- **Consistency:** replicas or data parts conform to the same state or rules.
- **Validity:** data is well-formatted and satisfies schema or semantic rules.

These properties are related yet do not substitute for one another.

For example, a package whose SHA-256 matches the digest in its manifest is confirmed to match the content described by the manifest. However, if an attacker can modify both the package and the manifest, that comparison does not authenticate the publisher. Digital signatures or MACs are needed to authenticate the manifest.

| Mechanism | Detects accidental errors | Detects intentional tampering | Authenticates source |
|---|---:|---:|---:|
| File size | Limited | No | No |
| Simple checksum | Yes | Unreliable | No |
| CRC | Yes, especially transmission errors | No | No |
| Cryptographic hash | Yes | Only if digest is protected | Not by itself |
| HMAC | Yes | Yes if secret key is kept safe | Authenticates party knowing key |
| Digital signature | Yes | Yes if public key is trusted | Yes, per signing key identity |

## 3. Threat model and trust boundaries

Before choosing algorithms, determine where data can be altered and who can influence it.

### 3.1. Accidental errors

Accidental errors can stem from:

- Failing storage devices or memory.
- Process termination mid-write.
- Lost or corrupted network transmissions.
- Software bugs in serialization or deserialization.
- Chunks assembled out of order.
- Caches or replicas returning stale versions.
- Truncated files due to capacity limits.

Checksums or hashes are usually sufficient to detect many errors of this kind, provided the reference value is stored independently and reliably.

### 3.2. Intentional tampering

An untrusted person or process may modify artifacts, manifests, or metadata. If an attacker can modify both content and digest, ordinary checksums are insufficient.

To resist tampering, authenticate using MACs or digital signatures, while protecting keys and public-key distribution channels.

### 3.3. Trust boundaries

Determine:

- Who builds the artifact?
- Who computes the digest?
- Where is the digest stored?
- Who has permission to modify the manifest?
- Who signs the package?
- Which keys does the runtime trust?
- How many systems does the artifact traverse?
- Can caches and replicas be modified independently?

A digest is only meaningful if the verifier can trust the reference value. Otherwise, an attacker can alter both sides.

## 4. Checksums and hashes

Checksums and hashes both produce a summary value from input data. However, they are designed for different goals.

### 4.1. Checksums

Checksums are usually designed to detect accidental transmission or storage errors at low cost. Some checksums excel at catching error patterns like bit flips or burst errors.

Examples:

- XOR checksum.
- Adler-32.
- CRC-32.
- CRC-32C.

Checksums are not cryptographic authentication mechanisms. An attacker can modify data and recompute the corresponding checksum.

### 4.2. CRC

CRC (Cyclic Redundancy Check) treats data as a polynomial over a binary field and computes the remainder under a chosen generator polynomial. CRC is widely used in transport protocols, storage devices, and file formats.

CRC suits detecting many random transmission errors, especially short error bursts per the polynomial's properties. It is not designed to defend against attackers actively modifying data.

### 4.3. Cryptographic hashes

A cryptographic hash maps arbitrary-length data to a fixed-length digest. A secure algorithm requires properties such as:

- Hardness of finding two different inputs with the same digest (collision resistance).
- Hardness of finding a second input matching a given input's digest (second-preimage resistance).
- Hardness of recovering the input from its digest (preimage resistance).

Common algorithms:

- SHA-256.
- SHA-384.
- SHA-512.
- SHA-3.

Do not use MD5 or SHA-1 for new anti-tampering goals because they have known collision weaknesses. Select algorithms according to security policy and system compatibility requirements.

### 4.4. Digests are not encryption

A hash is a one-way function, not keyed encryption that recovers data. If content confidentiality is needed, use appropriate encryption. If detecting content modification is needed, use protected hashes or cryptographic authentication mechanisms.

## 5. Checking size and metadata

Before computing hashes, systems often check basic properties:

- File size.
- Artifact type.
- Format version.
- Number of records or chunks.
- Logical name and path.
- Creation time or source version.

Size helps catch truncated files or unexpected lengths. However, two different contents can have identical sizes, so size does not replace checksums or hashes.

Metadata must also be protected if it affects how the artifact is interpreted. For instance, the same byte sequence can be interpreted differently depending on encoding, schema version, or compiler target.

## 6. Hashing whole artifacts

For small or medium artifacts, a simple approach is computing a digest over the entire byte sequence.

Package example:

~~~text
artifact: billing.plan
algorithm: SHA-256
digest: 8b...e4
size: 18432
~~~

When receiving the package, the system reads content, recomputes SHA-256, and compares against the reference digest. If they differ, the artifact does not match the published release.

### 6.1. Hashing bytes, not display form

Hashes are computed over byte sequences. If the same text content is encoded in UTF-8 vs. UTF-16, the byte sequences differ and so do the digests.

Similarly, LF vs. CRLF newlines, JSON key order, whitespace, or number serialization can alter bytes. If the goal is verifying the exact released artifact, hashing exact bytes is appropriate. If the goal is comparing logical meaning of two representations, canonicalize before hashing.

### 6.2. Storing digests outside the artifact

Digests can be stored in manifests, metadata repositories, or catalog systems. Protect manifests at the required trust level. If a digest resides in the very same file an attacker can edit at once, it creates no verification boundary.

### 6.3. Safe comparison

When comparing MACs or digests in security contexts, use constant-time comparison functions provided by cryptographic libraries rather than writing loops that stop at the first differing byte. This reduces the risk of timing side-channel leaks.

## 7. Integrity checking in serialization

DSLs often save structures as JSON, YAML, Protobuf, CBOR, or custom binary formats. Serialization turns data structures into bytes; deserialization turns bytes back into structures.

### 7.1. Checking before and after serialization

A workflow can include:

1. Validate in-memory data structures.
2. Serialize using the chosen format and version.
3. Compute digest over serialized bytes.
4. Store or transmit bytes alongside reference metadata.
5. Verify digest upon receipt.
6. Deserialize.
7. Validate schema and semantic invariants after reading.

Hashes confirm bytes match the reference digest; schema validation confirms bytes can be interpreted into valid structures. Both are needed when the goal is an uncorrupted and well-formed artifact.

### 7.2. Non-deterministic serialization

Two serializations of the same logical object can produce different bytes if:

- Field or key ordering is unstable.
- Timestamps or IDs are auto-generated.
- Maps iterate in non-deterministic order.
- Floating-point numbers have multiple representations.
- Whitespace or newlines vary.
- Serializer versions change.

This does not mean hashing is broken. Hashing accurately reflects differing bytes. If stable digests for identical logical content are needed, canonical serialization is required.

### 7.3. Canonicalization

Canonicalization transforms equivalent representations into a standard form before hashing. Rules may include:

- Sorting keys in a defined order.
- Normalizing encoding.
- Standardizing numeric representations.
- Normalizing newlines.
- Stripping fields outside logical content.
- Specifying Unicode handling.
- Sorting elements only when semantics permit.

Never sort lists arbitrarily. If element order carries meaning in the DSL, the canonicalizer must preserve that order.

### 7.4. Canonical format version

Canonicalization is also part of the contract. Record the canonical format version so digests can be recomputed under the exact rules. Changing canonicalization without bumping the version can cause identical logical artifacts to yield different results without an obvious reason.

## 8. Manifests and package verification

A DSL package can contain multiple files:

~~~text
release/
    manifest.json
    workflow.dsl
    schema.json
    modules/
        billing.dsl
        tax.dsl
    compiled/
        billing.plan
~~~

The manifest lists components and their corresponding digests:

~~~json
{
  "formatVersion": 1,
  "files": [
    {
      "path": "workflow.dsl",
      "size": 1204,
      "algorithm": "SHA-256",
      "digest": "..."
    },
    {
      "path": "schema.json",
      "size": 980,
      "algorithm": "SHA-256",
      "digest": "..."
    }
  ]
}
~~~

When verifying a package:

1. Read the manifest and confirm `formatVersion` is supported.
2. Authenticate the manifest if the package carries a signature or MAC.
3. Verify each path lies within valid package boundaries.
4. Verify size and digest of each file.
5. Detect missing files, extra files, or duplicate paths per policy.
6. Validate schemas and dependency relationships across artifacts.
7. Mark the package ready only after all mandatory checks succeed.

### 8.1. Manifests also need integrity

If files are checked solely against digests in a manifest while the manifest itself is unauthenticated, someone modifying the package can swap a file and update its digest. Therefore, protect the manifest with digital signatures, HMAC, or another trusted channel whenever the threat model includes active attackers.

### 8.2. Package paths

Manifests can contain relative paths. When unpacking, prevent path traversal such as `../` or absolute paths that could write outside the target directory. Integrity checks do not replace safe path validation.

### 8.3. Unlisted files

A package may contain files absent from the manifest. Policy should determine whether extra files are rejected. For strictly structured release artifacts, rejecting undeclared files prevents unexpected content.

## 9. HMAC and message authentication

Cryptographic hashes are keyless. Anyone who can alter data can recompute a new digest. **HMAC (Hash-based Message Authentication Code)** combines a cryptographic hash with a secret key to verify integrity and origin among parties knowing the key.

Example:

~~~text
tag = HMAC-SHA-256(secret_key, message)
~~~

The receiver recomputes the HMAC with the same key and compares tags. If they match, data is confirmed to have been produced by a party holding the key, assuming the key has not been compromised.

### 9.1. When is HMAC suitable?

- Two services belong to the same system and share a secret key.
- An artifact passes between components in a trusted relationship.
- Detecting modifications by parties lacking the key is needed.

### 9.2. Limitations of HMAC

- Every party authorized to verify also holds the key to generate HMACs.
- Hard to pinpoint exactly which party in the group created the message.
- Key management and rotation must be designed.
- If the key leaks, an attacker can forge valid tags.

If public verification or proving an artifact was signed by one principal without granting verification parties signing ability is needed, digital signatures are more appropriate.

## 10. Digital signatures for DSL artifacts

Digital signatures use a private key for signing and a public key for verification. The publisher keeps the private key; the runtime or receiver uses a trusted public key to verify.

General workflow:

1. Create package and manifest.
2. Canonicalize the data to be signed.
3. Compute digest or apply standard signing algorithm.
4. Sign with the private key.
5. Distribute package, manifest, and signature.
6. Receiver verifies signature using trusted public key.
7. Check digests and file contents.

### 10.1. What does a signature prove?

A valid signature indicates the data was signed by the private key corresponding to the verifying public key and the checked content matches what was signed.

A signature does not prove:

- Content is business-correct.
- Signer had release authority if the trust store is misconfigured.
- Private key was never compromised.
- Artifact contains no bugs or malware.
- Artifact fits every runtime or schema.

### 10.2. Key IDs and trust stores

Packages should identify a key ID or key reference so verifiers select the right public key. Trust stores must manage:

- Which keys are trusted.
- Key owner or purpose.
- Validity period.
- Revocation status.
- Algorithm policies.
- Rotation rules.

Never trust a public key merely because it is bundled alongside the signature. An attacker can replace package, signature, and public key together.

### 10.3. Signatures and time

If proving signing time is required, use a timestamping service or suitable time-attestation mechanism. Timestamps written by the publisher inside the manifest do not by themselves prove true signing time.

### 10.4. Signing the manifest or individual files?

Signing the manifest protects the file list, paths, sizes, and digests. One signature can thus authenticate the entire package if the manifest covers all content needing protection.

Signing individual files can be helpful when artifacts are distributed independently or verified piecemeal. Systems must avoid omitting critical metadata such as name, version, target, and dependencies.

## 11. Integrity checking during data transmission

When transmitting artifacts over HTTP, message queues, object storage, or custom protocols, integrity can be checked at multiple layers.

### 11.1. Transport integrity

Some transport protocols include error-detection mechanisms at frame, packet, or record layers. TLS also provides data integrity and authentication within the connection session depending on the cipher suite and configuration used.

However, transport integrity protects only within the scope of that connection or protocol. It does not replace checking artifacts after saving to a repository, copying between systems, or retrieving from caches.

### 11.2. Application-level digests

Applications can transmit digests alongside metadata:

~~~text
Content-Length: 18432
Content-Digest: sha-256=:base64-value:
~~~

The receiver computes the digest over the exact designated byte sequence and compares. Follow protocol conventions; do not assume headers or algorithms match automatically across systems.

### 11.3. End-to-end verification

A sound workflow verifies content at both creation and consumption points:

~~~text
Producer
   |
   | serialize + digest
   v
Transfer
   |
   | receive + verify
   v
Storage
   |
   | read + verify
   v
Consumer / Runtime
~~~

Checking at only one hop leaves data vulnerable to changes after that hop. End-to-end verification confirms the artifact reaches the intended consumer with expected content.

### 11.4. Retries and resumption

When transfers are interrupted, clients can resume from an offset or re-download. Verify:

- Starting offset and chunk length.
- Chunk belongs to the right artifact and version.
- No duplicate or missing chunks.
- Correct reassembly order.
- Final digest of the complete artifact matches.

Never treat individual chunk checksums as sufficient proof that the whole file was reassembled in the right order.

## 12. Chunk-level checking

For large files, data can be split into chunks with individual digests:

~~~text
artifact.bin
    |
    +-- chunk 0 -> digest 0
    +-- chunk 1 -> digest 1
    +-- chunk 2 -> digest 2
    +-- chunk 3 -> digest 3
~~~

Benefits:

- Detects corrupted chunks without re-downloading everything.
- Supports parallel transmission.
- Supports resumption.
- Reduces data to re-read when only part changes.

### 12.1. Chunk identity

Each chunk should bind to:

- Artifact ID or content version.
- Index or byte offset.
- Expected size.
- Digest.
- Digest algorithm.

If only digests are stored without trusted indexes or offsets, chunks could be swapped in position without being detected individually.

### 12.2. Whole-file verification

After reassembly, still compute the whole-file digest and compare against the original digest. This checks both ordering and completeness of chunks.

### 12.3. Chunk size

Small chunks enable finer retries and flexible distribution yet increase metadata and request counts. Large chunks reduce overhead yet retransmit more data on failure. Suitable sizing depends on artifact size, network, and storage.

## 13. Merkle trees

A Merkle tree organizes digests of data parts into a tree. Leaves hold chunk hashes; parent nodes hold combined hashes of child hashes per a deterministic rule.

Example:

~~~text
                 Root Hash
                /         \
             H01           H23
            /  \          /  \
          H0    H1      H2    H3
          |     |       |     |
       Chunk0 Chunk1 Chunk2 Chunk3
~~~

One construction:

~~~text
H0 = SHA256(Chunk0)
H1 = SHA256(Chunk1)
H2 = SHA256(Chunk2)
H3 = SHA256(Chunk3)

H01 = SHA256(H0 || H1)
H23 = SHA256(H2 || H3)

Root = SHA256(H01 || H23)
~~~

In real implementations, domain separation or explicit leaf/node encoding is needed to avoid ambiguity between leaf data hashes and internal node hashes. Handling odd leaf counts must also be specified.

### 13.1. Merkle proofs

To prove a chunk belongs to an artifact with a known root hash, the receiver does not need to download the entire tree. It receives the chunk along with sibling hashes along the path from leaf to root. The verifier recomputes nodes up the path and compares with the root.

### 13.2. Applications

Merkle trees are useful when:

- Artifacts are very large.
- Only partial download or verification is needed.
- Multiple replicas or distribution nodes exist.
- Bad chunks must be isolated without exchanging full content.
- Membership proofs are needed for distributed data.

### 13.3. Root hash must be protected

A Merkle proof is only valuable if the root hash is trusted. If an attacker can alter both the tree and the root without a signature or trusted channel, proofs do not authenticate origin.

## 14. Content-addressed storage

Content-addressed storage uses the content digest as the identifier or part of the identifier for an artifact.

Example:

~~~text
objects/
    sha256/
        8b/8b...e4
~~~

When content changes, the digest changes and produces a different object. This supports:

- Detecting duplicate content.
- Caching artifacts by content.
- Reusing immutable objects.
- Verifying objects upon reading.
- Binding packages to exact content versions.

### 14.1. Immutability

Objects identified by digest should be treated as immutable. If content changes, create a new object instead of overwriting at the same address. This simplifies cache and provenance management.

### 14.2. Digests do not replace authorization

Knowing a digest does not mean a user is allowed to read the object. Storage still needs access control, namespaces, and sharing policies.

### 14.3. Collision handling

Systems should not assume collisions are mathematically impossible in an absolute sense. With modern cryptographic hashes, natural collision probability is extremely low, yet storage can verify bytes when an identical digest already exists or have a collision-handling procedure per threat model.

### 14.4. Deduplication

Two packages can reference the same object if their bytes match. This saves space, yet must avoid leaking the existence of content via unprotected APIs, as deduplication behavior can become an information-inference side channel.

## 15. Atomic writes and durability

Checking hashes after writing detects corruption, yet write mechanics must also prevent consumers from seeing incomplete files.

### 15.1. Writing to temporary files

A safe workflow typically:

1. Write full content to a temporary file on the same filesystem.
2. Flush data per durability requirements.
3. Compute and check the temporary file's digest.
4. Rename the temporary file to the official name via an atomic operation if supported by the filesystem.
5. Record completion metadata.

Thus, consumers never read a new target file that is only partially written.

### 15.2. Atomicity and durability differ

- Atomicity ensures changes appear as a single indivisible step to observers per filesystem contracts.
- Durability concerns whether data survives after an operation is acknowledged, even after power or system failures.

Atomic rename does not by itself guarantee content is durably flushed to disk. Durability requirements may need flushing file and directory metadata depending on the platform.

### 15.3. Publish markers

For multi-file packages, write everything to a staging directory, verify it, and then create a marker or rename the directory to mark the release complete. Consumers only accept packages with valid markers.

### 15.4. Do not overwrite artifacts in active use

Running artifacts or ones read by many consumers should be versioned or published immutably. Overwriting content at the same path can cause different consumers to see mixed versions.

## 16. Schema and validity checking after byte verification

A matching digest only confirms bytes match the reference value. It does not prove the artifact has valid structure or semantics.

A validation pipeline can include:

1. Verify signature or HMAC if present.
2. Check size and digest.
3. Check encoding and container format.
4. Parse content.
5. Validate schema version.
6. Resolve dependencies and references.
7. Check semantic constraints.
8. Check compatibility with runtime and backend.
9. Only then allow loading or execution.

For instance, a JSON file may have a valid SHA-256 yet lack a required `image` field. That is a schema error, not an integrity error.

### 16.1. Format version

Artifacts should carry a format version so readers know how to interpret them. Versions should not be guessed solely from filenames or inferred structures.

### 16.2. Schema fingerprints

A fingerprint can be computed for a canonicalized schema and recorded in artifact metadata. Consumers compare fingerprints to know which schema produced the artifact.

Fingerprints catch mismatches, yet schema fingerprints also require authentication if an attacker could alter both schema and metadata.

### 16.3. Dependency integrity

A DSL artifact may reference external modules, plugins, or schemas. The manifest should record versions or content digests of dependencies so builds and deployments are reproducible.

## 17. Integrity checking for caches and replicas

Caches and replicas improve speed and availability, yet can hold stale or corrupted data.

### 17.1. Cache validation

Cache keys should include all factors affecting content:

- Source content hash.
- Compiler version.
- DSL version.
- Schema fingerprint.
- Backend and target.
- Compiler flags.
- Dependency digests.

If a cache key omits a factor, the cache may return a byte-valid artifact that does not match the current input or environment.

### 17.2. Replica comparison

Digests across replicas can be compared to detect divergent copies. When they differ, the system must know which replica has a trusted origin and which version is canonical.

### 17.3. Read repair

A distributed storage system can detect a bad replica and recover from another replica or canonical source. Read repair must rely on version or consensus metadata; never simply pick the majority digest if correlated corruption could exist.

### 17.4. Versions and stale data

A digest verifies specific content, not whether that content is the newest version. Versions, sequence numbers, signed release metadata, or dedicated freshness policies are needed to prevent replaying old artifacts.

## 18. Artifact replay and rollback

An old artifact can have a valid signature and matching digest yet no longer be permitted for use. This is a freshness or anti-rollback issue, distinct from pure integrity.

For example, package `v1` was validly signed, yet `v2` contains a security patch. An attacker could reintroduce `v1` if the runtime only checks signatures.

Mitigations:

- Record monotonic release sequences or versions.
- Maintain a minimum accepted version.
- Sign release metadata including version and timestamp.
- Maintain artifact or key revocation policies.
- Check release status against a trusted source.

Do not rely on local self-reported timestamps inside the artifact to decide newer/older. A status source with appropriate trustworthiness is needed.

## 19. Implementing SHA-256 in Java

Java provides `MessageDigest` for computing cryptographic hashes.

### 19.1. Hashing a byte array

~~~java
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class Digests {
    private Digests() {
    }

    public static String sha256(byte[] content)
            throws NoSuchAlgorithmException {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        byte[] result = digest.digest(content);
        return HexFormat.of().formatHex(result);
    }
}
~~~

`HexFormat` has been available since Java 17. For older Java versions, Base64 or an appropriate hex formatter can be used.

### 19.2. Streaming file hashing

For large files, avoid loading the entire content into memory:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class FileIntegrity {
    private FileIntegrity() {
    }

    public static String sha256(Path path)
            throws IOException, NoSuchAlgorithmException {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        byte[] buffer = new byte[8192];

        try (InputStream input = Files.newInputStream(path)) {
            int count;
            while ((count = input.read(buffer)) != -1) {
                digest.update(buffer, 0, count);
            }
        }

        return HexFormat.of().formatHex(digest.digest());
    }
}
~~~

Because the buffer is fixed-size, memory usage does not grow with file size. If the file can be modified while being read, ensure appropriate snapshots or locks so the digest reflects a consistent version.

### 19.3. Comparing digests

~~~java
import java.security.MessageDigest;
import java.util.HexFormat;

public static boolean matchesSha256(
        byte[] content,
        String expectedHex
) {
    byte[] expected = HexFormat.of().parseHex(expectedHex);
    byte[] actual;

    try {
        actual = MessageDigest.getInstance("SHA-256").digest(content);
    } catch (java.security.NoSuchAlgorithmException e) {
        throw new IllegalStateException(e);
    }

    return MessageDigest.isEqual(expected, actual);
}
~~~

In a real application, validate digest format and permitted algorithms before verifying. Do not let untrusted metadata arbitrarily choose weak algorithms.

## 20. Implementing CRC32C in Java

CRC32C can be used to detect accidental errors in data or transmission frames. It does not authenticate origin and does not resist intentional tampering.

~~~java
import java.util.zip.CRC32C;

public static long crc32c(byte[] content) {
    CRC32C crc = new CRC32C();
    crc.update(content, 0, content.length);
    return crc.getValue();
}
~~~

`CRC32C` has been available since Java 9. When used with a protocol or format specifying CRC, adhere strictly to polynomial, initial value, reflection, final XOR, and byte order rules. Two sides can only compare if using the exact same variant.

## 21. Implementing HMAC in Java

HMAC can authenticate content between components sharing a secret key.

~~~java
import javax.crypto.Mac;
import javax.crypto.SecretKey;
import java.security.GeneralSecurityException;

public static byte[] hmacSha256(
        SecretKey key,
        byte[] message
) throws GeneralSecurityException {
    Mac mac = Mac.getInstance("HmacSHA256");
    mac.init(key);
    return mac.doFinal(message);
}
~~~

Keys must be generated, stored, and distributed using an appropriate secrets management mechanism. Never hard-code keys in source code or commit them to repositories.

When verifying, recompute the tag over the exact byte sequence and use constant-time comparison from the library. HMAC does not provide confidentiality; if content must be kept secret, use separate encryption.

## 22. Digital signatures in Java

Java supports the `Signature` API for signing and verifying with asymmetric key pairs. The example below illustrates Ed25519:

~~~java
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.Signature;

public static byte[] sign(
        PrivateKey privateKey,
        byte[] payload
) throws Exception {
    Signature signature = Signature.getInstance("Ed25519");
    signature.initSign(privateKey);
    signature.update(payload);
    return signature.sign();
}

public static boolean verify(
        PublicKey publicKey,
        byte[] payload,
        byte[] signedValue
) throws Exception {
    Signature signature = Signature.getInstance("Ed25519");
    signature.initVerify(publicKey);
    signature.update(payload);
    return signature.verify(signedValue);
}
~~~

This example focuses strictly on signing and verification operations. Applications must fetch public keys from a trust store, check key IDs, enforce algorithm policies, and verify the exact canonicalized payload. Never accept a public key supplied by the same untrusted source without authenticating it.

## 23. Integrity checking and key management

HMAC and digital signatures depend on keys. Key management is part of integrity design.

### 23.1. Key generation

Keys must be generated using an appropriate cryptographic random source or approved key management workflow. Never derive keys from short passwords or predictable strings.

### 23.2. Key storage

Private keys and HMAC secrets must be stored in a secret manager, HSM, or protected keystore appropriate to the threat model. Restrict read and usage permissions.

### 23.3. Key rotation

When rotating keys:

- Publish the new key ID.
- Update consumers' trust stores.
- Define a grace window accepting both old and new keys.
- Sign new artifacts with the new key.
- Revoke the old key when no longer needed.
- Retain sufficient metadata to verify historical artifacts per policy.

### 23.4. Revocation

If a private key is compromised, there must be a way to revoke or mark it untrusted. The runtime must learn revocation status from a trusted source and define policies for artifacts signed before the compromise time.

### 23.5. Separating signing and verification privileges

Not every service needs signing privileges. One can separate:

- Build service produces artifacts.
- Release service verifies and signs.
- Repository stores immutable artifacts.
- Runtime holds verification-only permissions.

Separation of duties reduces the number of components capable of producing trusted artifacts.

## 24. Integrity for artifacts with multiple dependencies

A DSL module may depend on other modules, plugins, schemas, or runtime libraries. Hashing only the root file is insufficient to determine the entire execution environment.

### 24.1. Dependency locks

A lock manifest can record:

~~~text
module billing@2.4.1
    digest: sha256:...

module tax@1.8.0
    digest: sha256:...

schema orders@5
    digest: sha256:...
~~~

The compiler or runtime loads the exact content matching the digest. If the repository returns different content, verification fails.

### 24.2. Transitive dependencies

Dependencies may depend on other modules. Manifests must cover the entire dependency graph or reference verified sub-manifests. Recording only direct dependencies without locking transitive dependencies can allow build outputs to change.

### 24.3. Build provenance

Can store:

- Source revision.
- Compiler version.
- Schema fingerprint.
- Dependency digests.
- Build configuration.
- Target platform.
- Artifact digest.

This information aids reproducible builds and investigating artifact origins. Provenance must be signed or protected if relied upon for trust decisions.

### 24.4. Reproducible builds

Reproducible builds aim for the same source, toolchain, and configuration to produce identical byte outputs. This enables comparing digests across independent builds.

To achieve reproducibility, control timestamps, file ordering, metadata, compiler versions, dependencies, and non-deterministic sources. Hashing only measures output; it does not make a build reproducible by itself.

## 25. Detecting rollback and replay

An old artifact can still have a valid hash and signature. If a system must accept only the latest version or nothing below a security baseline, freshness must be checked.

Mechanisms:

- Monotonic release counters.
- Minimum version policies.
- Signed release indexes.
- Revocation lists.
- Trusted timestamps.
- Deployment state storing accepted versions.

For instance, the runtime can reject plans with a release sequence lower than the currently deployed version. Provide clear exception workflows for intentional administrator-approved rollbacks.

## 26. Diagnosing integrity failures

When verification fails, messages should be sufficient to identify the artifact and failing step without exposing sensitive data.

A diagnostic can include:

- Artifact ID or logical name.
- Expected digest and actual digest, if permitted to display.
- Hash algorithm.
- Expected and actual size.
- Storage location or download source.
- Chunk index if a chunk-level failure.
- Manifest version.
- Release ID.
- Verification timestamp.
- Correlation ID to locate related logs.

Example:

~~~text
artifact: billing.plan
error: INTEGRITY_DIGEST_MISMATCH
algorithm: SHA-256
expected_size: 18432
actual_size: 18432
expected_digest: 8b...e4
actual_digest: 4a...91
action: artifact rejected
~~~

Even if sizes match while digests differ, data may still have been modified. Never conclude a file is valid merely because size matches.

### 26.1. Do not automatically trust another copy

When one replica fails digest verification, the system can re-download from another source. However, verify the fallback source per trust policy; never accept a copy merely because it carries the same version label.

### 26.2. Quarantine

Invalid artifacts can be moved to a quarantine area for investigation instead of being loaded by the runtime or overwritten immediately. Quarantine needs restricted access and appropriate retention.

### 26.3. Distinguishing integrity errors from validation errors

- Digest mismatch: bytes do not match reference value.
- Signature invalid: signature fails verification.
- Unsupported format: reader does not support format version.
- Schema invalid: structure fails schema validation.
- Semantic invalid: content violates DSL rules.
- Stale artifact: content is valid yet version is unacceptable.

Each error category requires different handling actions.

## 27. Testing integrity mechanisms

Testing must cover valid data, accidental errors, and intentional tampering scenarios.

### 27.1. Round-trip tests

Serialize an artifact, compute digest, save, read back, and confirm the digest matches. Then deserialize and confirm structure matches the original data.

### 27.2. Bit-flip tests

Flip one or more bytes in an artifact and confirm checksums or digests detect the discrepancy.

### 27.3. Truncation tests

Truncate a file shorter than its manifest size and confirm checks fail before runtime use.

### 27.4. Chunk-reordering tests

Swap two chunks that each have valid individual checksums. Whole-file checks or Merkle proofs must catch the incorrect reassembly order.

### 27.5. Manifest tampering tests

Swap an artifact and recompute its digest in the manifest. If the package requires origin authentication, the manifest signature must fail after manifest modification.

### 27.6. Key rotation tests

Verify artifacts signed by the current key, the old key during grace windows, and revoked keys per policy.

### 27.7. Replay tests

Introduce an older validly signed package into deployment and confirm minimum version or release sequence policies handle it properly.

### 27.8. Write-failure tests

Simulate process termination mid-write. Consumers must never observe a partially written artifact as a completed release.

### 27.9. Canonicalization tests

Serialize logically equivalent structures with different key orders or whitespace. If canonicalization is designed to normalize those differences, canonical digests must match; meaningful differences like DSL statement order must remain preserved.

## 28. End-to-end integrity verification workflow for DSLs

An implementation workflow can include:

1. **Identify artifacts.** List sources, schemas, modules, IR, bytecode, and packages to protect.
2. **Define threat model.** Distinguish accidental errors, unauthorized modifications, and stale artifact replay.
3. **Select mechanisms.** CRC/checksum for random errors; hashes for fingerprints; HMAC or digital signatures for authentication.
4. **Standardize serialization.** Specify encoding, canonicalization, and format version if needed.
5. **Create manifests.** Record paths, sizes, digests, algorithms, versions, and dependencies.
6. **Protect manifests.** Sign or authenticate manifests if defending against intentional tampering.
7. **Write artifacts safely.** Use staging, atomic publishing, and proper durability.
8. **Verify on receipt.** Check signatures/MACs, sizes, digests, and chunks.
9. **Verify on read or load.** Do not rely solely on upload-time checks.
10. **Validate structure and semantics.** Parse, schema-check, resolve dependencies, and check compatibility.
11. **Prevent stale and rollback.** Check versions, release sequences, and revocations.
12. **Record provenance.** Link artifacts to sources, compilers, schemas, and dependencies.
13. **Observe and diagnose.** Classify errors, log correlation IDs, and quarantine invalid artifacts.
14. **Test recovery.** Simulate corruption, truncation, tampering, retries, bad replicas, and key rotations.

Not every DSL needs digital signatures, Merkle trees, or content-addressed storage. Select mechanisms based on artifact value, data scale, distribution environment, and actual risks.

## 29. Common pitfalls

### 29.1. Using checksums against attackers

CRC or simple checksums catch accidental errors, yet attackers can recompute them. Use HMAC or digital signatures when authentication is needed.

### 29.2. Trusting digests stored next to unprotected data

If an attacker can alter both artifact and manifest, digests can still match. Protect reference values via signatures, MACs, or an independent trusted source.

### 29.3. Treating hashes as encryption

Hashes do not hide content and cannot be decrypted back. Use encryption if confidentiality is needed.

### 29.4. Hashing text after unintended encoding conversions

Digests must be computed over the agreed byte sequence. If intermediaries silently convert newlines or encodings, results will differ.

### 29.5. Canonicalizing away semantics

Arbitrarily sorting lists or normalizing expressions can alter execution order. Canonicalization must respect DSL semantics.

### 29.6. Checking only on upload

Artifacts can corrupt after storage or during replication. Verify at read boundaries and prior to execution based on risk level.

### 29.7. Checking chunks without checking the whole file

Individually valid chunks can still be reassembled out of order or missing chunks. Verify the entire artifact or Merkle root.

### 29.8. Ignoring manifests and dependencies

Source may remain unchanged while schemas or dependent modules changed. Lock digests of all inputs involved in creating the artifact.

### 29.9. Confusing integrity with freshness

Old artifacts can still have valid hashes and signatures. Use version policies or anti-rollback state when old versions must be rejected.

### 29.10. Using weak algorithms or uncontrolled algorithm metadata

Never let untrusted artifacts arbitrarily choose weak algorithms. Enforce allowlists and algorithm upgrade policies.

### 29.11. Overwriting target files directly

If a process crashes mid-write, consumers may read partial files. Use staging and atomic publishing when supported by the filesystem.

### 29.12. Assuming a valid digest means safe content

Digests do not validate schemas, business logic, permissions, or malware. Validation and execution controls remain necessary.

## 30. Self-check questions

1. What is integrity checking and why is it important for DSL artifacts?
2. Distinguish integrity, authenticity, confidentiality, availability, and validity.
3. How do checksums, CRCs, and cryptographic hashes differ?
4. Why does SHA-256 not authenticate artifact origin by itself?
5. What guarantees does HMAC provide and what are its limitations?
6. What do digital signatures verify? Why must public keys come from a trust store?
7. Why can non-deterministic serialization yield different digests for the same logical structure?
8. What is canonicalization? List rules to specify when canonicalizing DSL artifacts.
9. What information should a manifest hold and why must the manifest itself be protected?
10. Why is end-to-end integrity checking needed instead of relying solely on transport checksums?
11. How do chunk digests and Merkle trees assist transmitting and verifying large files?
12. How does content-addressed storage work? Do digests replace authorization?
13. How do atomic writes differ from durability?
14. Why does a matching digest not prove an artifact is valid in schema and semantics?
15. What metadata do caches and replicas need to avoid serving the wrong artifact?
16. Distinguish integrity from freshness and anti-rollback.
17. Describe the verification workflow for a DSL package containing source, schema, modules, and bytecode before runtime loading.
18. When digest verification fails, how should a system diagnose, quarantine, and recover?
