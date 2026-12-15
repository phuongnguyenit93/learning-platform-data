# Testing Wrong Keys, Corrupted Data, Nonces, and Invalid Certificates in Java

## 1. Purpose of Negative Testing

In application cryptography, testing a single valid encryption/decryption or a valid TLS connection is not enough. The system must also **safely reject** wrong keys, tampered ciphertexts, incorrect nonces, altered metadata, or untrusted certificates.

This lesson focuses on defensive testing for Java Cryptography Architecture (JCA/JCE) and TLS:

- **Wrong keys:** incorrect key, wrong key length, missing key ID, or wrong key version.
- **Corrupted data:** modified or truncated ciphertext, authentication tag, Additional Authenticated Data (AAD), or envelope.
- **Nonces:** verifying length, per-key uniqueness, concurrent allocation, restarts, and avoiding reuse.
- **Certificates:** expired, not-yet-valid, untrusted CA, missing intermediate, invalid signature, SAN hostname mismatch, improper Key Usage/EKU.
- **Rejection behavior:** never returning unauthenticated plaintext, never writing partial data, never skipping checks, and never falling back to weak configurations.

Examples use **`AES/GCM/NoPadding`**, `GCMParameterSpec`, `SecureRandom`, PKIX, and HTTPS hostname verification. These are current Java APIs; examples are Java 8+ compatible and were run on JDK 24. Never use DES/3DES, ECB, MD5, SHA-1, SSLv3, TLS 1.0/1.1, trust-all managers, or disabled hostname verification.

A good test suite includes both **positive controls** (valid inputs must succeed) and **negative cases** (invalid inputs must be rejected). Asserting "an exception occurred" is not enough: you must also verify the system leaks no data, causes no side effects, and accepts no invalid results.

## 2. Classification of Errors to Test

| Category | Example Invalid Input | Expected Result |
| --- | --- | --- |
| Key material | AES key of wrong length | `InvalidKeyException` at cipher initialization |
| Key identity | Key ID absent from KMS/key store | Reject; do not brute-force every key |
| Key correctness | Key of valid length that is not the encrypting key | AEAD tag fails authentication |
| Ciphertext | Bit flipped in ciphertext | `AEADBadTagException` |
| Authentication tag | Modified or truncated tag | Decryption rejected |
| AAD | Tenant ID/record ID/version differs from encryption | Tag invalid |
| Nonce | Decryption nonce differs from encryption nonce | Tag invalid |
| Nonce reuse | Two encryptions under the same key use the same nonce | Caught at nonce-management layer; JCA does not track nonce history |
| Certificate time | Expired / not-yet-valid | Rejected |
| Certificate trust | CA not in trust anchors | PKIX path validation fails |
| Certificate signature | Certificate signature modified | PKIX validation fails |
| Host identity | SAN does not match hostname | TLS handshake fails |
| Certificate usage | EKU/Key Usage unsuited to role | Rejected per path/algorithm policy |

Distinguish **API errors** from **domain/operational errors**. `InvalidKeyException` typically fires immediately during `Cipher.init()` for malformed keys. Conversely, an AES key of valid length with the wrong secret bytes is only detected during tag verification in `doFinal()`.

With GCM, wrong key, ciphertext, tag, nonce, or AAD generally trigger the same authentication failure. Do not return overly specific error details to untrusted callers, as distinguishing causes can create an oracle. The application may emit controlled internal metrics, yet must never log keys, plaintext, tokens, or secrets.

## 3. Background: AES-GCM and Data Authentication

AES-GCM is an **authenticated encryption with associated data (AEAD)** mode: it protects plaintext secrecy while authenticating ciphertext and AAD integrity.

An encryption call:

```java
Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
cipher.init(
    Cipher.ENCRYPT_MODE,
    secretKey,
    new GCMParameterSpec(128, nonce)
);
cipher.updateAAD(aad);
byte[] ciphertextAndTag = cipher.doFinal(plaintext);
```

Components:

- **Key:** secret AES key, typically 128 or 256 bits per policy/provider.
- **Nonce/IV:** unique value within the scope of one key; GCM commonly uses a 96-bit (12-byte) nonce.
- **Tag:** authentication code, e.g., 128 bits; `doFinal()` output typically contains ciphertext followed by the tag.
- **AAD:** unencrypted yet authenticated data, such as version, tenant ID, record ID, or metadata bound to the ciphertext.

AAD is not secret. If AAD changes between encryption and decryption, authentication must fail. AAD is useful to prevent valid ciphertext from being moved into another context, such as copying tenant A's ciphertext into tenant B's record.

### 3.1. Never Process Plaintext Before the Tag Is Verified

With AEAD, the tag is verified upon finishing decryption. When calling `Cipher.update()` incrementally, **never publish or process intermediate plaintext as trusted data** before `doFinal()` completes successfully. For large files/streams, write to an isolated staging area and publish only after authentication succeeds; on failure, delete staged data per policy.

A severe flaw is feeding partial decrypted data into a parser or writing to a database before verifying the final tag. When the tag fails, partial data could already trigger side effects even though the whole message is invalid.

### 3.2. Tags and Replay

This lesson uses `GCMParameterSpec(128, nonce)` for a 128-bit tag. Never shrink tag length to save a few bytes without an explicitly approved design and policy.

GCM **does not automatically prevent replay**. A valid ciphertext can be replayed intact. If business logic requires anti-replay, use sequence numbers, policy-governed timestamps, tracked nonces/message IDs, idempotency keys, or server-side processing state. AAD can bind record IDs/sequences, yet rejecting already-processed messages requires application logic.

## 4. Testing Wrong Keys

Two common wrong-key scenarios:

1. **Structurally invalid key:** e.g., a 15-byte AES key. `Cipher.init()` can throw `InvalidKeyException`.
2. **Valid-format key with wrong secret:** e.g., another AES-128 key used to decrypt ciphertext created under the original key. With GCM, tag verification fails and typically throws `AEADBadTagException`.

Never validate only key length. Two 16-byte keys are still completely different keys.

### 4.1. Key ID and Key Rotation

An encryption envelope should carry `keyId`/version to select the right key from key management (KMS, HSM, or key store). `keyId` is identifying metadata, **not a secret key**.

When `keyId` does not exist:
- Reject per policy.
- Never iterate through every key in the store trying to find one that decrypts.
- Never fall back to a default key.
- Never log keys/secrets.
- Never mutate a client-supplied `keyId` before verifying the envelope.

When rotating keys, retain ability to read old data with old key versions per retention policy while encrypting new data with the current key. Never reuse a reset nonce counter if the underlying key material has not actually changed.

### 4.2. Example 1 — `AeadNegativeTest.java`

This program uses fixed keys **solely for repeatable testing**. Never copy test keys or nonces into production.

```java
import java.util.Arrays;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;
import java.security.InvalidKeyException;

public class AeadNegativeTest {
    static byte[] crypt(
        int mode, byte[] key, byte[] nonce,
        byte[] aad, byte[] input
    ) throws Exception {
        Cipher cipher =
            Cipher.getInstance("AES/GCM/NoPadding");

        cipher.init(
            mode,
            new SecretKeySpec(key, "AES"),
            new GCMParameterSpec(128, nonce)
        );

        cipher.updateAAD(aad);
        return cipher.doFinal(input);
    }

    static boolean rejected(
        byte[] key, byte[] nonce,
        byte[] aad, byte[] ciphertext
    ) throws Exception {
        try {
            crypt(
                Cipher.DECRYPT_MODE,
                key, nonce, aad, ciphertext
            );
            return false;
        } catch (AEADBadTagException expected) {
            return true;
        }
    }

    static byte[] changed(byte[] input, int index) {
        byte[] copy = input.clone();
        copy[index] ^= 1;
        return copy;
    }

    public static void main(String[] args)
            throws Exception {
        byte[] key = new byte[16];
        byte[] wrongKey = new byte[16];
        Arrays.fill(key, (byte) 0x11);
        Arrays.fill(wrongKey, (byte) 0x22);

        byte[] nonce = new byte[12];
        nonce[11] = 1;

        byte[] aad =
            "v1|record=42".getBytes("UTF-8");
        byte[] plaintext =
            "approved payment".getBytes("UTF-8");

        byte[] ciphertext = crypt(
            Cipher.ENCRYPT_MODE,
            key, nonce, aad, plaintext
        );

        byte[] recovered = crypt(
            Cipher.DECRYPT_MODE,
            key, nonce, aad, ciphertext
        );

        System.out.println(
            "roundTrip=" +
            Arrays.equals(plaintext, recovered)
        );
        System.out.println(
            "wrongKeyRejected=" +
            rejected(wrongKey, nonce, aad, ciphertext)
        );
        System.out.println(
            "tamperedCiphertextRejected=" +
            rejected(key, nonce, aad,
                     changed(ciphertext, 0))
        );
        System.out.println(
            "tamperedTagRejected=" +
            rejected(key, nonce, aad,
                     changed(ciphertext, ciphertext.length - 1))
        );
        System.out.println(
            "wrongAadRejected=" +
            rejected(
                key, nonce,
                "v1|record=43".getBytes("UTF-8"),
                ciphertext
            )
        );

        byte[] wrongNonce = nonce.clone();
        wrongNonce[0] = 1;

        System.out.println(
            "wrongNonceRejected=" +
            rejected(key, wrongNonce, aad, ciphertext)
        );
        System.out.println(
            "truncatedTagRejected=" +
            rejected(
                key, nonce, aad,
                Arrays.copyOf(ciphertext, ciphertext.length - 1)
            )
        );

        try {
            Cipher cipher =
                Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(
                Cipher.ENCRYPT_MODE,
                new SecretKeySpec(new byte[15], "AES"),
                new GCMParameterSpec(128, nonce)
            );
            System.out.println(
                "invalidKeyLengthRejected=false"
            );
        } catch (InvalidKeyException expected) {
            System.out.println(
                "invalidKeyLengthRejected=true"
            );
        }
    }
}
```

Run:

```bash
javac AeadNegativeTest.java
java AeadNegativeTest
```

Verified stdout:

```text
roundTrip=true
wrongKeyRejected=true
tamperedCiphertextRejected=true
tamperedTagRejected=true
wrongAadRejected=true
wrongNonceRejected=true
truncatedTagRejected=true
invalidKeyLengthRejected=true
```

Valid data round-trips cleanly; every invalid variant is rejected. The 15-byte key is rejected immediately during initialization, whereas the wrong 16-byte key is caught when authenticating ciphertext/tag.

## 5. Testing Corrupted Data, AAD, and Envelopes

Beyond ciphertext, test metadata that governs how the application interprets data:

- Allowlisted encryption format versions and algorithms.
- `keyId` and key status.
- Whether the nonce is 12 bytes per the active format.
- Whether ciphertext includes the tag and stays within payload limits.
- Whether AAD is built from the exact same canonical encoding on both ends.
- Whether tenant ID, object ID, or schema version can be swapped across records.

Never parse unboundedly sized envelopes before applying input bounds; doing so risks memory exhaustion. Validate structure before fetching keys or allocating large buffers.

### 5.1. Example 2 — `EnvelopeValidationDemo.java`

This is an input structural-validation layer. It does not replace cryptographic tag verification.

```java
import java.util.HashMap;
import java.util.Map;

public class EnvelopeValidationDemo {
    static final int VERSION = 1;
    static final int NONCE_BYTES = 12;
    static final int TAG_BYTES = 16;
    static final int MAX_BYTES = 1024 * 1024;

    static final class Envelope {
        final int version;
        final String keyId;
        final byte[] nonce;
        final byte[] ciphertext;

        Envelope(
            int version, String keyId,
            byte[] nonce, byte[] ciphertext
        ) {
            this.version = version;
            this.keyId = keyId;
            this.nonce = nonce;
            this.ciphertext = ciphertext;
        }
    }

    static void validate(Envelope e) {
        if (e == null)
            throw new IllegalArgumentException("missing envelope");
        if (e.version != VERSION)
            throw new IllegalArgumentException("version");
        if (e.keyId == null || e.keyId.trim().isEmpty())
            throw new IllegalArgumentException("key id");
        if (e.nonce == null || e.nonce.length != NONCE_BYTES)
            throw new IllegalArgumentException("nonce length");
        if (e.ciphertext == null ||
                e.ciphertext.length < TAG_BYTES)
            throw new IllegalArgumentException("ciphertext/tag length");
        if (e.ciphertext.length > MAX_BYTES)
            throw new IllegalArgumentException("ciphertext too large");
    }

    static boolean accepted(Envelope e) {
        try {
            validate(e);
            return true;
        } catch (IllegalArgumentException expected) {
            return false;
        }
    }

    static String resolveKey(
        String keyId, Map<String, String> keyReferences
    ) {
        String keyReference = keyReferences.get(keyId);
        if (keyReference == null)
            throw new SecurityException("unknown key id");
        return keyReference;
    }

    public static void main(String[] args) {
        byte[] nonce = new byte[12];
        byte[] ciphertextAndTag = new byte[32];

        Envelope valid =
            new Envelope(1, "key-v1", nonce, ciphertextAndTag);

        System.out.println("validAccepted=" + accepted(valid));
        System.out.println(
            "unknownVersionRejected=" +
            !accepted(new Envelope(2, "key-v1", nonce, ciphertextAndTag))
        );
        System.out.println(
            "wrongNonceLengthRejected=" +
            !accepted(new Envelope(1, "key-v1", new byte[11],
                                   ciphertextAndTag))
        );
        System.out.println(
            "truncatedTagRejected=" +
            !accepted(new Envelope(1, "key-v1", nonce, new byte[15]))
        );
        System.out.println(
            "emptyKeyIdRejected=" +
            !accepted(new Envelope(1, " ", nonce, ciphertextAndTag))
        );

        Map<String, String> keyReferences = new HashMap<>();
        keyReferences.put("key-v1", "test-key-reference");

        try {
            resolveKey("unknown", keyReferences);
            System.out.println("unknownKeyIdRejected=false");
        } catch (SecurityException expected) {
            System.out.println("unknownKeyIdRejected=true");
        }
    }
}
```

```bash
javac EnvelopeValidationDemo.java
java EnvelopeValidationDemo
```

Stdout:

```text
validAccepted=true
unknownVersionRejected=true
wrongNonceLengthRejected=true
truncatedTagRejected=true
emptyKeyIdRejected=true
unknownKeyIdRejected=true
```

The `Map` in the example holds only a **mock key reference**, not a real secret. In production, resolve `keyId` via KMS/HSM or key store with least-privilege access.

### 5.2. What Context Should AAD Bind?

An AAD example could be a canonical structure containing:

```text
formatVersion | tenantId | recordId | fieldName | schemaVersion
```

If ciphertext from `recordId=42` is copied to `recordId=43`, decryption with the new AAD must fail. If constructing AAD with JSON, specify canonical serialization: field order, charset, escaping, nulls, numbers, and versioning. Both sides must produce the **exact same byte sequence**, not merely visually similar content.

Never put secrets in AAD because AAD is not encrypted. You may include non-secret IDs or metadata that need authentication.

## 6. Nonces in AES-GCM: Per-Key Uniqueness

GCM nonces (IVs) must **never repeat under the same key**. Oracle `Cipher` docs warn that repeating an IV under the same key can enable forgery attacks; NIST SP 800-38D recommends implementations prioritize 96-bit IVs for compatibility, efficiency, and simplicity.

Three things to distinguish:

1. **Wrong nonce on decryption:** a nonce differing from the encryption nonce causes tag verification to fail.
2. **Nonce reuse on encryption:** a serious design flaw; GCM does not detect nonce history automatically.
3. **Ciphertext replay:** re-sending a valid ciphertext verbatim is not nonce reuse; requires application-layer replay protection.

`Cipher.init()` maintains no registry of every previously used nonce. Responsibility for uniqueness rests with the nonce allocator and key lifecycle management.

### 6.1. Two Common Allocation Strategies

**Random nonce:** Use `SecureRandom` to generate 12 bytes. This provides cryptographic randomness, yet uniqueness is probabilistic; per-key usage limits must be enforced and collision probability evaluated per standards/policy. Never write custom PRNGs or seed from timestamps, small counters, or predictable IDs.

**Counter/sequence nonce:** Use a layout such as a 32-bit prefix + 64-bit counter. This can guarantee non-repetition within one key's scope if:
- The prefix is uniquely allocated to each writer/instance sharing the key.
- The counter increments atomically and never wraps.
- State is durably persisted and synchronized across instances.
- Restarts, backup restores, VM rollbacks, and scale-outs cannot roll the counter backward.
- When the counter approaches exhaustion, allocation stops and rotates to genuinely new key material per procedure.

An `AtomicLong` inside one JVM resolves only thread contention within that process; it **does not** guarantee uniqueness across restarts, multiple machines, containers, or restored backups. If using counters, design durable storage/leases/range allocation and test thoroughly.

### 6.2. Example 3 — Testing Multi-Thread Nonce Uniqueness

The program combines a 4-byte prefix and 8-byte counter to create 12-byte nonces. This is a **single-process illustrative model**, not a production allocator for direct use.

```java
import java.nio.ByteBuffer;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;
import java.util.stream.IntStream;

public class NonceUniquenessDemo {
    static final class Sequence {
        final byte[] prefix;
        final AtomicLong next = new AtomicLong();

        Sequence(byte[] prefix) {
            if (prefix.length != 4)
                throw new IllegalArgumentException();
            this.prefix = prefix.clone();
        }

        byte[] next() {
            long value = next.getAndUpdate(
                v -> Math.addExact(v, 1L)
            );
            return ByteBuffer.allocate(12)
                .put(prefix)
                .putLong(value)
                .array();
        }

        long count() {
            return next.get();
        }
    }

    static final class Registry {
        final ConcurrentHashMap<String, Set<String>> seen =
            new ConcurrentHashMap<>();

        boolean register(String keyId, byte[] nonce) {
            return seen.computeIfAbsent(
                keyId,
                ignored -> ConcurrentHashMap.newKeySet()
            ).add(hex(nonce));
        }
    }

    static String hex(byte[] bytes) {
        StringBuilder out = new StringBuilder();
        for (byte b : bytes) {
            out.append(String.format("%02x", b & 0xff));
        }
        return out.toString();
    }

    public static void main(String[] args) {
        Sequence sequence = new Sequence(
            new byte[] { 1, 2, 3, 4 }
        );

        Set<String> generated =
            ConcurrentHashMap.newKeySet();
        AtomicInteger duplicates = new AtomicInteger();

        IntStream.range(0, 4000).parallel().forEach(i -> {
            if (!generated.add(hex(sequence.next()))) {
                duplicates.incrementAndGet();
            }
        });

        Registry registry = new Registry();
        byte[] sample = new byte[12];
        sample[11] = 7;

        boolean first =
            registry.register("key-v1", sample);
        boolean duplicate =
            registry.register("key-v1", sample);
        boolean otherKey =
            registry.register("key-v2", sample);

        System.out.println("generated=" + sequence.count());
        System.out.println("unique=" + generated.size());
        System.out.println(
            "duplicateGenerated=" + duplicates.get()
        );
        System.out.println(
            "nonceLength=" + sequence.next().length
        );
        System.out.println("firstUseAccepted=" + first);
        System.out.println(
            "duplicateSameKeyRejected=" + !duplicate
        );
        System.out.println(
            "sameNonceOtherKeyAccepted=" + otherKey
        );
    }
}
```

```bash
javac NonceUniquenessDemo.java
java NonceUniquenessDemo
```

Verified stdout:

```text
generated=4000
unique=4000
duplicateGenerated=0
nonceLength=12
firstUseAccepted=true
duplicateSameKeyRejected=true
sameNonceOtherKeyAccepted=true
```

The same nonce is accepted under `key-v2` in the registry because GCM uniqueness is scoped **per key**. This holds only when `key-v1` and `key-v2` are genuinely distinct key material; never create two aliases pointing to the same key and treat them as independent namespaces.

**Never use an in-RAM `Registry` as a production solution.** It loses data on restart and is not shared across nodes. The example only shows a test structure capable of catching duplicates within one process.

### 6.3. Nonce Tests Must Cover More Than a Simple Loop

- Concurrent calls from multiple threads.
- Multiple instances sharing one key.
- Mid-run restarts and backup restores.
- VM or container snapshots/rollbacks.
- Key rotation, key aliases, and duplicate key material.
- Counter approaching limits and exhaustion behavior.
- A previously recorded nonce being re-submitted.
- Failure persisting nonce state while encryption succeeded (or vice versa).

If GCM nonce reuse is detected, do not simply delete the duplicate nonce from a registry and continue. Stop using the affected key, assess the scope of encrypted data, and rotate the key per incident procedure. Prior nonce reuse cannot be "undone" by editing a registry.

## 7. Generating Keys and Nonces Safely in Applications

Example generating an AES key with JCA:

```java
import java.security.SecureRandom;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;

// Illustrative snippet:
SecureRandom random = new SecureRandom();

KeyGenerator generator =
    KeyGenerator.getInstance("AES");

generator.init(128, random);

SecretKey key = generator.generateKey();

byte[] nonce = new byte[12];
random.nextBytes(nonce);
```

Never construct keys with `new byte[16]` in production. Zero arrays or fixed keys in tests are strictly for repeatable tests. Never pass predictable seeds to `SecureRandom`.

Random 96-bit nonces are a common strategy if per-key encryption counts are bounded by design and proper collision analysis. For high-throughput systems or strict uniqueness guarantees, use a nonce allocator with durable/independent state across instances. Never assume `SecureRandom` turns a random nonce into a mathematical guarantee of zero collisions.

## 8. Testing X.509 Certificates: Four Separate Verification Layers

A certificate may have valid dates yet remain untrusted; a chain may be trusted yet fail hostname matching. Separate:

1. **Validity period:** `notBefore` and `notAfter` — is the certificate active and unexpired?
2. **Path/trust:** signatures, intermediate chain, trust anchor, and PKIX rules valid?
3. **Purpose/constraints:** Key Usage, Extended Key Usage, Basic Constraints, Name Constraints, and algorithm/key-size policies suited to the role?
4. **Endpoint identity:** does a SAN in the certificate match the hostname/IP the client is connecting to?

`X509Certificate.checkValidity()` checks only the validity period. It **does not** verify chain trust, signature validity, or SAN hostname matching.

### 8.1. Expired and Not-Yet-Valid

Test both boundaries:
- `CertificateExpiredException`: check timestamp is after `notAfter`.
- `CertificateNotYetValidException`: check timestamp is before `notBefore`.
- Current time within the validity window must pass if remaining trust/purpose checks also pass.

For deterministic tests, pass a fixed date outside the fixture's validity range to `checkValidity(Date)`. You do not need to wait weeks for a test certificate to expire naturally.

### 8.2. PKIX Path and Trust Anchors

`CertPathValidator.getInstance("PKIX")` validates a certificate path against `PKIXParameters`, including one or more `TrustAnchor`s. An untrusted CA must cause validation to fail.

A chain typically looks like:

```text
Server/Client leaf certificate
       |
       v
Intermediate CA (possibly multiple tiers)
       |
       v
Root CA (trust anchor in trust store)
```

The root CA is normally configured as a trust anchor; intermediates must be present or discoverable per path-building policy. Missing intermediates can prevent building a chain even when the root resides in the trust store.

Never turn a self-signed leaf certificate into a trust anchor just to make tests pass. If an application has a private PKI, install only the test/internal CA into the appropriately scoped trust store and test chains per the designed trust model.

### 8.3. SAN and Hostname Verification

For HTTPS, the certificate must represent the exact hostname the client connects to. Hostname verification is independent of whether the chain is trusted. Modernize test certificates around **Subject Alternative Name (SAN)**; do not rely on CN-only as a fallback to bypass SAN mismatches.

With `SSLSocket`/`SSLEngine`, require endpoint identification via:

```java
SSLParameters parameters = socket.getSSLParameters();
parameters.setEndpointIdentificationAlgorithm("HTTPS");
socket.setSSLParameters(parameters);
```

With `HttpsURLConnection` or standard HTTP clients, keep default hostname verification enabled. Never install a `HostnameVerifier` that always returns `true`, never install a `TrustManager` accepting all certificates, and never disable chain/hostname checks to "fix" tests.

### 8.4. Signatures, EKU, and Key Usage

A certificate may parse cleanly yet carry an invalid signature. Additionally:
- CA certificates need appropriate Basic Constraints/Key Usage to sign child certificates.
- Server TLS certificates need matching purpose, such as `serverAuth`.
- Client certificates need `clientAuth` if required by policy.
- Key size, signature algorithm, name constraints, and algorithm constraints must align with current policy.

Never check only subject or issuer display text; matching CA display names does not prove valid signatures/chains.

### 8.5. Revocation: OCSP/CRL

If the application requires checking certificate revocation, define the OCSP/CRL policy and failure handling when checking services are unreachable. Test revoked certificates, expired/invalid responses, unreachable responders, and fail-closed/soft-fail policies. Never assume calling `checkValidity()` checks revocation; equally, never switch to soft-fail just to make tests pass.

## 9. Example 4 — Generating Test Certificate Fixtures with `keytool`

To test real PKIX and TLS, create a **test-environment-only** CA, a leaf certificate with SAN `localhost`, and a second unrelated CA. The commands below create PKCS12 keystores, 2048-bit RSA keys, and SHA-256 signatures. The password `changeit` here is strictly a local fixture password, never for production secrets.

Create the test root:

```bash
keytool -genkeypair -alias test-root -keystore root.p12 -storetype PKCS12 -storepass changeit -keypass changeit -keyalg RSA -keysize 2048 -sigalg SHA256withRSA -dname "CN=STEP4 Test Root CA" -validity 3650 -ext BC=ca:true -ext KU=keyCertSign,cRLSign

keytool -exportcert -rfc -alias test-root -keystore root.p12 -storetype PKCS12 -storepass changeit -file root.pem
```

Create the leaf with DNS SAN `localhost` and a CSR:

```bash
keytool -genkeypair -alias localhost -keystore leaf.p12 -storetype PKCS12 -storepass changeit -keypass changeit -keyalg RSA -keysize 2048 -sigalg SHA256withRSA -dname "CN=localhost" -validity 30 -ext BC=ca:false -ext KU=digitalSignature,keyEncipherment -ext EKU=serverAuth -ext SAN=dns:localhost

keytool -certreq -alias localhost -keystore leaf.p12 -storetype PKCS12 -storepass changeit -file leaf.csr -ext SAN=dns:localhost -ext EKU=serverAuth
```

Sign the CSR with the test CA, import CA and leaf chain:

```bash
keytool -gencert -alias test-root -keystore root.p12 -storetype PKCS12 -storepass changeit -infile leaf.csr -outfile leaf.pem -rfc -validity 30 -startdate "-1d" -ext BC=ca:false -ext KU=digitalSignature,keyEncipherment -ext EKU=serverAuth -ext SAN=dns:localhost

keytool -importcert -noprompt -alias test-root-cert -keystore leaf.p12 -storetype PKCS12 -storepass changeit -file root.pem

keytool -importcert -noprompt -alias localhost -keystore leaf.p12 -storetype PKCS12 -storepass changeit -file leaf.pem
```

Create another CA to test untrusted roots:

```bash
keytool -genkeypair -alias other-root -keystore other.p12 -storetype PKCS12 -storepass changeit -keypass changeit -keyalg RSA -keysize 2048 -sigalg SHA256withRSA -dname "CN=Unrelated Test Root CA" -validity 3650 -ext BC=ca:true -ext KU=keyCertSign,cRLSign

keytool -exportcert -rfc -alias other-root -keystore other.p12 -storetype PKCS12 -storepass changeit -file other.pem
```

These fixtures are strictly for testing. Never install `root.pem` into real OS/browser trust stores, never use `changeit` as a production password, and never use test private keys to protect real data.

## 10. Example 5 — PKIX Path, Expired, and Not-Yet-Valid

The program accepts three files: `leaf.pem`, `root.pem`, `other.pem`. `setRevocationEnabled(false)` is solely for deterministic offline testing; production must configure revocation per system policy.

**`CertificatePathDemo.java`**:

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.security.cert.*;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Collections;
import java.util.Date;

public class CertificatePathDemo {
    static X509Certificate load(String path)
            throws Exception {
        CertificateFactory factory =
            CertificateFactory.getInstance("X.509");

        try (InputStream in =
                 Files.newInputStream(Paths.get(path))) {
            return (X509Certificate)
                factory.generateCertificate(in);
        }
    }

    static boolean validates(
        X509Certificate leaf,
        X509Certificate root
    ) throws Exception {
        CertificateFactory factory =
            CertificateFactory.getInstance("X.509");

        CertPath path = factory.generateCertPath(
            Collections.singletonList(leaf)
        );

        PKIXParameters parameters =
            new PKIXParameters(
                Collections.singleton(
                    new TrustAnchor(root, null)
                )
            );

        // Offline test fixture only.
        parameters.setRevocationEnabled(false);

        try {
            CertPathValidator.getInstance("PKIX")
                .validate(path, parameters);
            return true;
        } catch (CertPathValidatorException expected) {
            return false;
        }
    }

    public static void main(String[] args)
            throws Exception {
        X509Certificate leaf = load(args[0]);
        X509Certificate root = load(args[1]);
        X509Certificate other = load(args[2]);

        leaf.checkValidity();
        System.out.println("currentValidity=ACCEPTED");

        try {
            leaf.checkValidity(Date.from(
                Instant.now().minus(400, ChronoUnit.DAYS)
            ));
            System.out.println("notYetValidRejected=false");
        } catch (CertificateNotYetValidException expected) {
            System.out.println("notYetValidRejected=true");
        }

        try {
            leaf.checkValidity(Date.from(
                Instant.now().plus(400, ChronoUnit.DAYS)
            ));
            System.out.println("expiredRejected=false");
        } catch (CertificateExpiredException expected) {
            System.out.println("expiredRejected=true");
        }

        System.out.println(
            "trustedPathAccepted=" + validates(leaf, root)
        );
        System.out.println(
            "untrustedRootRejected=" +
            !validates(leaf, other)
        );
        System.out.println(
            "sanPresent=" +
            leaf.getSubjectAlternativeNames()
                .toString().contains("localhost")
        );
    }
}
```

Run:

```bash
javac CertificatePathDemo.java
java CertificatePathDemo leaf.pem root.pem other.pem
```

Verified stdout:

```text
currentValidity=ACCEPTED
notYetValidRejected=true
expiredRejected=true
trustedPathAccepted=true
untrustedRootRejected=true
sanPresent=true
```

`checkValidity(Date)` tests simulated timestamps; `CertPathValidator` checks the chain against the trust anchor. These two checks serve different goals. `sanPresent` only confirms the fixture contains the `localhost` SAN; **actual hostname verification** is tested via a TLS handshake in the next example.

## 11. Example 6 — A Tampered Certificate Signature Must Be Rejected

An X.509 certificate can parse cleanly yet carry a signature that no longer matches its contents. To test this, flip one bit in the last byte of the DER certificate and ask the PKIX validator to validate against the original CA.

**`TamperedCertificateDemo.java`**:

```java
import java.io.ByteArrayInputStream;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.security.cert.*;
import java.util.Collections;

public class TamperedCertificateDemo {
    static X509Certificate load(String path)
            throws Exception {
        CertificateFactory factory =
            CertificateFactory.getInstance("X.509");

        try (InputStream in =
                 Files.newInputStream(Paths.get(path))) {
            return (X509Certificate)
                factory.generateCertificate(in);
        }
    }

    static boolean valid(
        X509Certificate leaf,
        X509Certificate root
    ) throws Exception {
        CertificateFactory factory =
            CertificateFactory.getInstance("X.509");

        CertPath path = factory.generateCertPath(
            Collections.singletonList(leaf)
        );

        PKIXParameters parameters =
            new PKIXParameters(
                Collections.singleton(
                    new TrustAnchor(root, null)
                )
            );
        parameters.setRevocationEnabled(false);

        try {
            CertPathValidator.getInstance("PKIX")
                .validate(path, parameters);
            return true;
        } catch (CertPathValidatorException expected) {
            return false;
        }
    }

    public static void main(String[] args)
            throws Exception {
        X509Certificate leaf = load(args[0]);
        X509Certificate root = load(args[1]);

        byte[] der = leaf.getEncoded();
        der[der.length - 1] ^= 1;

        X509Certificate altered =
            (X509Certificate)
                CertificateFactory.getInstance("X.509")
                    .generateCertificate(
                        new ByteArrayInputStream(der)
                    );

        System.out.println(
            "originalSignatureAccepted=" +
            valid(leaf, root)
        );
        System.out.println(
            "tamperedSignatureRejected=" +
            !valid(altered, root)
        );
    }
}
```

```bash
javac TamperedCertificateDemo.java
java TamperedCertificateDemo leaf.pem root.pem
```

Stdout:

```text
originalSignatureAccepted=true
tamperedSignatureRejected=true
```

This is an intentional test fixture, not how certificates are modified in real life. In real systems, certificates must be validated via trust chains and policies; never inspect a signature field manually by custom byte comparisons.

## 12. Example 7 — TLS Hostname Verification with a Real SAN

To test SANs, run a local TLS server using the `localhost` leaf certificate, with a client trusting **only the test CA**. The client enables HTTPS endpoint identification:

- Connecting to `localhost`: SAN matches, handshake succeeds.
- Connecting to `127.0.0.1`: the fixture certificate lacks an IP SAN, so the handshake fails even though the chain is trusted.

**`HttpsEndpointTest.java`**:

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.security.KeyStore;
import java.security.SecureRandom;
import java.security.cert.CertificateFactory;
import java.security.cert.X509Certificate;
import java.util.concurrent.atomic.AtomicReference;
import javax.net.ssl.*;

public class HttpsEndpointTest {
    static SSLContext serverContext(String path)
            throws Exception {
        KeyStore keys = KeyStore.getInstance("PKCS12");

        try (InputStream in =
                 Files.newInputStream(Paths.get(path))) {
            keys.load(in, "changeit".toCharArray());
        }

        KeyManagerFactory kmf =
            KeyManagerFactory.getInstance(
                KeyManagerFactory.getDefaultAlgorithm()
            );

        kmf.init(keys, "changeit".toCharArray());

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(
            kmf.getKeyManagers(),
            null,
            new SecureRandom()
        );
        return context;
    }

    static SSLContext clientContext(String rootPath)
            throws Exception {
        CertificateFactory factory =
            CertificateFactory.getInstance("X.509");

        X509Certificate root;
        try (InputStream in =
                 Files.newInputStream(Paths.get(rootPath))) {
            root = (X509Certificate)
                factory.generateCertificate(in);
        }

        KeyStore trust =
            KeyStore.getInstance(KeyStore.getDefaultType());
        trust.load(null, null);
        trust.setCertificateEntry("test-root", root);

        TrustManagerFactory tmf =
            TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm()
            );
        tmf.init(trust);

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(
            null,
            tmf.getTrustManagers(),
            new SecureRandom()
        );
        return context;
    }

    static boolean handshake(
        SSLContext serverContext,
        SSLContext clientContext,
        String host
    ) throws Exception {
        SSLServerSocket server =
            (SSLServerSocket)
                serverContext.getServerSocketFactory()
                    .createServerSocket(0);

        AtomicReference<Exception> serverFailure =
            new AtomicReference<>();

        Thread acceptor = new Thread(() -> {
            try (SSLSocket socket =
                     (SSLSocket) server.accept()) {
                socket.setSoTimeout(5000);
                socket.startHandshake();
            } catch (Exception ex) {
                serverFailure.set(ex);
            }
        });

        acceptor.start();
        boolean accepted;

        try (SSLSocket client =
                 (SSLSocket)
                    clientContext.getSocketFactory()
                        .createSocket(host, server.getLocalPort())) {

            SSLParameters parameters =
                client.getSSLParameters();

            parameters.setEndpointIdentificationAlgorithm("HTTPS");
            client.setSSLParameters(parameters);
            client.startHandshake();
            accepted = true;

        } catch (SSLHandshakeException expected) {
            accepted = false;
        } finally {
            server.close();
        }

        acceptor.join(5000);
        if (acceptor.isAlive())
            throw new IllegalStateException("server timeout");

        if (accepted && serverFailure.get() != null) {
            throw new IllegalStateException(
                "server handshake failed",
                serverFailure.get()
            );
        }

        return accepted;
    }

    public static void main(String[] args)
            throws Exception {
        SSLContext server = serverContext(args[0]);
        SSLContext client = clientContext(args[1]);

        System.out.println(
            "matchingSanAccepted=" +
            handshake(server, client, "localhost")
        );

        System.out.println(
            "mismatchedSanRejected=" +
            !handshake(server, client, "127.0.0.1")
        );
    }
}
```

Run:

```bash
javac HttpsEndpointTest.java
java HttpsEndpointTest leaf.p12 root.pem
```

Verified stdout:

```text
matchingSanAccepted=true
mismatchedSanRejected=true
```

The client uses `TrustManagerFactory` with a trust store holding the test CA and enables `SSLParameters.setEndpointIdentificationAlgorithm("HTTPS")`. There is no trust-all manager and no disabled hostname verification.

If a certificate has `SAN IP:127.0.0.1`, the result for that IP address may differ; tests must match the exact SANs the application intends to support. In production, prefer standard HTTP clients/TLS stacks and keep chain + hostname validation defaults enabled.

## 13. Negative Test Suite for Certificates

| Test Case | Fixture Setup | Assertion |
| --- | --- | --- |
| Valid certificate | Trusted test CA, current leaf, matching SAN | Handshake/PKIX accepts |
| Expired | Fixture `notAfter` in the past | `CertificateExpiredException` or TLS rejection |
| Not yet valid | Fixture `notBefore` in the future | `CertificateNotYetValidException` or TLS rejection |
| Untrusted CA | Trust store lacks root signing leaf | PKIX rejection |
| Missing intermediate | Required intermediate omitted/unavailable | Path building/handshake rejection |
| Tampered signature | Modify DER signature | PKIX rejection |
| Wrong hostname | SAN lacks target hostname | HTTPS endpoint identification rejection |
| Missing SAN | Lacks SAN required by policy | Reject |
| Wrong EKU | Server certificate has only `clientAuth` or vice versa | Reject per path/algorithm policy |
| Wrong Key Usage | Usage flags unsuited to operation | Reject per policy/handshake |
| Weak key / disallowed algorithm | Fixture uses out-of-policy key/algorithm | Algorithm constraints reject |
| Revoked certificate | Test CA issues CRL/OCSP revocation | Reject per revocation policy |
| Revocation service error | OCSP/CRL unreachable | Matches fail-open/soft-fail or fail-closed policy |

An "expired certificate" test does not substitute for a "bad signature" test; the two errors reside at different verification layers. Similarly, a certificate with a trusted chain does not prove its SAN matches.

## 14. Preventing Fake Tests: Fail Closed and Leak Zero Side Effects

When verification fails, an application should:

1. Never return plaintext or decrypted objects.
2. Never update the DB, publish messages, or execute business logic.
3. Never automatically switch to a weak/unauthenticated algorithm.
4. Never bypass certificate validation on handshake failure.
5. Never try random keys until one happens to decrypt.
6. Never leak to callers whether "key," "tag," or "AAD" failed if that creates an oracle.
7. Log minimal internal security events without recording secrets.
8. Maintain metrics separating structural errors, key lookup errors, AEAD authentication failures, and TLS trust errors for operations, without exposing sensitive details in public responses.

For tests involving side effects, use a fake repository/transaction or dedicated test DB to assert state **remains unchanged** after failure. For instance, if the tag fails, row counts, balances, queue messages, and order statuses must stay untouched.

### 14.1. Never Swallow Exceptions

Dangerous patterns:

```java
// Wrong: treats decryption failure as empty data.
try {
    return decrypt(ciphertext);
} catch (Exception ignored) {
    return new byte[0];
}
```

```java
// Wrong: ignores certificate errors.
try {
    socket.startHandshake();
} catch (SSLException ignored) {
    // Still sends sensitive data.
}
```

Return a generic authentication error per application contract, close connections/transactions properly, and never continue using unverified data.

### 14.2. Never Fall Back to Unauthenticated Modes

If an AES-GCM tag fails, never try AES-CBC, ECB, or unauthenticated decryption to "salvage data." Fallback destroys authenticity and can open downgrade attacks. Format versions/algorithm IDs must be checked against an allowlist and bound in metadata/AAD.

## 15. Testing Key Management and Lifecycle

Alongside algorithm tests, test:
- Valid and non-existent key IDs.
- Keys disabled/revoked in KMS.
- Key rotation: old data read with old key versions, new data uses current version.
- Key version tampered in metadata.
- Key store/KMS unreachable.
- Insufficient application permissions to read private/secret keys.
- Backup/restore and disaster recovery not rewinding nonce counters.
- Key deletion/retirement: retained data has a re-encryption/retention strategy.
- Never logging key bytes, passwords, private keys, or raw decrypted payloads.
- Keys used for GCM not shared simultaneously for other purposes without key separation.

Never reuse a key across multiple algorithms/protocols simply because the key size matches. Use key management and domain separation per approved design.

## 16. Testing TLS Against the Deployment Environment

A local unit test does not replace testing TLS configuration in a real environment. The test matrix should cover:
- Policy-permitted TLS versions (typically TLS 1.2/1.3 in current environments).
- Complete certificate chains with proper root/intermediates.
- Hostnames/SANs for every published hostname and endpoint IP.
- Certificate renewal/rotation and overlap between two leaf certificates.
- Mutual TLS: valid/invalid client certificates, `clientAuth` EKU, server-side trust anchors.
- Revocation if required by policy.
- SNI and multiple virtual hosts.
- TLS-terminating proxies/load balancers and the actual certificate the client receives.
- Algorithm constraints, key sizes, signature algorithms, and cipher suites.
- System clock drift causing validity failures.
- Certificate chains missing intermediates after deployment.
- Never disabling hostname verification in HTTP clients or test profiles shared with production.

Never use arbitrary self-signed certificates on production endpoints. For private PKI, install proper root/intermediate CAs in managed trust stores; for public endpoints, use OS/JDK-policy trust anchors.

## 17. Common Pitfalls

1. **Testing only successful encrypt/decrypt:** fails to catch improper rejection of bad inputs. Add negative cases.
2. **Using fixed keys in production:** fixture keys belong strictly in tests. Use `KeyGenerator`/KMS/HSM.
3. **Thinking any 16-byte key is right:** valid length does not prove right key identity.
4. **Swallowing `AEADBadTagException`:** turns corrupted ciphertexts into false valid data.
5. **Returning plaintext from `update` before verifying the tag:** publish only after `doFinal()` succeeds.
6. **Failing to authenticate AAD:** metadata can be swapped across tenants/records.
7. **Comparing tags manually with `Arrays.equals`:** use JCA/provider AEAD, never hand-rolled verification.
8. **Using a fixed nonce for all messages:** GCM requires unique nonces per key.
9. **Assuming `Cipher` detects nonce reuse:** JCA does not track nonce history.
10. **Using `AtomicLong` inside a single JVM only:** restarts/multi-node can duplicate nonces.
11. **Resetting counters after backup restores:** can repeat nonces under the same key.
12. **Changing key ID while keeping identical key material:** creates no new nonce namespace if it is actually the same key.
13. **Confusing nonce mismatch with replay:** GCM tags verify authenticity; replay needs separate state/sequences.
14. **Logging secret keys/nonces/ciphertexts:** increases data-exposure risk.
15. **Calling only `checkValidity` on certificates:** verifies neither trust chains nor hostnames.
16. **Trusting CN instead of SAN:** test SAN against real hostnames/IPs.
17. **Using a trust-all `TrustManager`:** removes CA verification and opens MITM.
18. **Disabling hostname verification to pass tests:** masks SAN mismatch bugs.
19. **Trusting any parseable certificate:** PKIX path validation is required.
20. **Omitting intermediates from server chains:** clients may fail to build trust paths.
21. **Ignoring EKU/Key Usage:** right CA, wrong certificate purpose.
22. **Failing to test system time effects:** clock skew can make certificates appear expired or not-yet-valid.
23. **Assuming revocation is checked by default:** verify explicit OCSP/CRL settings for your runtime.
24. **Putting test certificates into production trust stores:** test trust anchors belong strictly in isolated fixtures.
25. **Falling back to unauthenticated ciphers:** creates downgrade/integrity failures.
26. **Trying every key when `keyId` is wrong:** expands attack surface and hides identity bugs.
27. **Asserting only exceptions:** also assert zero plaintext and zero side effects.
28. **Using random test inputs yet comparing fixed stdout:** use deterministic vectors for unit tests and separate randomness smoke tests.
29. **Keeping shared test CA private keys in repos:** fixture private keys are solely for testing, never production secrets.
30. **Testing only one provider:** record deployed JDK/provider/version and test on it directly.

## 18. Code Review Checklist

1. Is an approved AEAD like AES-GCM/ChaCha20-Poly1305 used per policy?
2. Are keys generated/managed by a secure source?
3. Are key ID/version validated before use?
4. Are invalid key lengths rejected?
5. Is wrong key material caught at the authentication step?
6. Are nonces properly sized and uniquely allocated per key?
7. Is the nonce allocator safe across threads, restarts, and multiple nodes?
8. Does the counter check for overflow and persistence state?
9. Are duplicate nonces and key rotation tested?
10. Does AAD bind tenant/record/version using canonical encoding?
11. Are modified ciphertext/tag/AAD/nonce cases tested?
12. Are truncated ciphertext/tag and invalid envelope versions tested?
13. Is zero plaintext published prior to successful tag verification?
14. Are payload sizes bounded before allocating memory?
15. Do authentication failures fail closed with zero side effects?
16. Are keys, plaintext, secrets, and raw tokens kept out of logs?
17. Are certificate validity dates verified?
18. Does the certificate chain validate a PKIX path to the right trust anchor?
19. Are intermediate certificates complete?
20. Does the SAN match the connected hostname/IP?
21. Is TLS endpoint identification enabled?
22. Do EKU/Key Usage/Basic Constraints match the role?
23. Are algorithms and key sizes checked against current policy?
24. Is OCSP/CRL revocation configured/tested as required?
25. Are trust-all managers, permissive hostname verifiers, and downgrade fallbacks absent?
26. Do negative tests assert data/transactions remain unchanged after failure?
27. Do test fixtures use separate CAs/keys never trusted in production?
28. Are JDK/provider/version documented and integration-tested in a production-like environment?

## 19. Test Matrix for CI and Staging

| Category | Positive Case | Negative Case |
| --- | --- | --- |
| AES-GCM | Matching key/nonce/AAD | Wrong key, wrong nonce, wrong AAD |
| Ciphertext | Unaltered ciphertext | Bit flip, tag flip, truncated tag |
| Envelope | Valid version/key ID/length | Unknown version, empty key ID, wrong nonce length |
| Nonce | Multi-thread unique nonce generation | Same-key duplicate, counter rollback |
| Key lifecycle | Active key version | Missing/retired key ID |
| Certificate dates | Inside validity period | Expired, not-yet-valid |
| PKIX | Chains to trusted CA | Untrusted root, missing intermediate, bad signature |
| TLS identity | SAN matches hostname | Hostname/IP mismatch |
| Certificate purpose | Valid EKU/Key Usage | Unsuited EKU/Key Usage |
| Revocation | Valid status | Revoked, invalid/expired response |
| Application behavior | Valid data processed | Zero plaintext/DB updates/queue publishes on failure |

CI should run deterministic tests with fixed fixtures. Staging should run integration tests against real providers, trust stores, KMS, databases, proxies/load balancers, and TLS configs. Never deploy test CAs/private keys into production environments.

## 20. Review Questions

**1.** What does AES-GCM protect?

**Answer:** Plaintext confidentiality and the integrity/authenticity of both plaintext and AAD.

**2.** What can cause `AEADBadTagException`?

**Answer:** Wrong key, ciphertext, tag, nonce, or AAD; the exact cause is not necessarily distinguishable.

**3.** Where can a 15-byte AES key be rejected?

**Answer:** `Cipher.init()` throwing `InvalidKeyException`.

**4.** Where can a 16-byte AES key with wrong secret bytes fail?

**Answer:** When `doFinal()` verifies the tag.

**5.** Can a GCM nonce repeat under the same key?

**Answer:** No; per-key uniqueness is a critical requirement.

**6.** Does GCM detect nonce reuse automatically?

**Answer:** No; the application must manage nonces.

**7.** What GCM nonce length is commonly recommended?

**Answer:** 96 bits (12 bytes).

**8.** Is AAD encrypted?

**Answer:** No; it is authenticated while remaining in plaintext.

**9.** Why include tenant ID/record ID in AAD?

**Answer:** To bind ciphertext to the right context and prevent swapping data across records/tenants.

**10.** Can a valid ciphertext be replayed?

**Answer:** Yes; replay defense requires application-layer sequence/idempotency/state.

**11.** Is an `AtomicLong` in one process sufficient for production nonce management?

**Answer:** No; uniqueness is needed across restarts and all nodes sharing the key.

**12.** If a duplicate nonce is detected, can you delete the registry entry and continue?

**Answer:** No; assess impact and handle key/incident response per policy.

**13.** What does `X509Certificate.checkValidity()` verify?

**Answer:** `notBefore`/`notAfter` dates; it verifies neither trust chains nor hostnames.

**14.** Which API checks PKIX certificate paths?

**Answer:** `CertPathValidator` with algorithm `"PKIX"` and trust anchors.

**15.** What happens if the root CA is missing from the trust store?

**Answer:** The chain is untrusted and validation must fail.

**16.** Why check SANs?

**Answer:** To ensure certificate identity matches the connected hostname/IP.

**17.** What does `SSLParameters.setEndpointIdentificationAlgorithm("HTTPS")` do?

**Answer:** Requires endpoint identity verification during the TLS handshake.

**18.** Can a certificate with valid dates still be rejected?

**Answer:** Yes; chain, signature, SAN, EKU, Key Usage, or algorithm policy may fail.

**19.** Why avoid a trust-all `TrustManager`?

**Answer:** It skips trust chain validation and opens MITM risk.

**20.** Does PKIX validation automatically guarantee the application's revocation policy?

**Answer:** Do not assume so; verify and configure OCSP/CRL explicitly per policy.

**21.** If the GCM tag fails, may you return plaintext received from an earlier `update` step?

**Answer:** No; publish only after final verification succeeds.

**22.** What else should negative tests assert besides an exception?

**Answer:** Zero plaintext, zero database updates, zero queue publishes, and zero unintended side effects.

## 21. Current Official Documentation and Guidance

- [Oracle Java SE 21 — `Cipher`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/Cipher.html): AES-GCM, AAD, tag verification, `AEADBadTagException`, and per-key non-repeating nonce/IV requirement.
- [Oracle Java SE 21 — `GCMParameterSpec`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/spec/GCMParameterSpec.html): configuring tag length and IV for GCM.
- [Oracle Java SE 21 — `KeyGenerator`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/KeyGenerator.html): generating secret keys with provider and randomness source.
- [Oracle Java SE 21 — `SecureRandom`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/SecureRandom.html): cryptographic random number source.
- [NIST SP 800-38D — GCM and GMAC](https://csrc.nist.gov/pubs/sp/800/38/d/final): authenticated encryption, IV uniqueness, and 96-bit IV recommendation.
- [Oracle Java SE 21 — `X509Certificate`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/cert/X509Certificate.html): `checkValidity`, effective and expiration dates.
- [Oracle Java SE 21 — `CertPathValidator`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/cert/CertPathValidator.html): certification path validation, PKIX, and revocation checkers.
- [Oracle Java SE 21 — `PKIXParameters`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/cert/PKIXParameters.html): trust anchors and PKIX parameters.
- [Oracle Java SE 21 — `SSLParameters`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/net/ssl/SSLParameters.html): endpoint identification in TLS handshakes.
- [Oracle Java SE 21 — `X509ExtendedTrustManager`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/net/ssl/X509ExtendedTrustManager.html): certificate chain and endpoint identity verification.
- [OWASP Transport Layer Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html): current TLS, certificate trust, SAN, hostname, and strong algorithms.

**Takeaway:** A strong cryptographic system must accept valid inputs and consistently reject invalid ones. For AES-GCM, test wrong keys, ciphertexts, tags, nonces, and AADs; manage per-key unique nonces across concurrency/restarts; for X.509, separate validity dates, PKIX trust chains, intended usage, and SAN/hostname checks. Never use trust-all, never ignore verification errors, and always assert that failures leak no plaintext and create no side effects.
