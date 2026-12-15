# Signature

In the Java Cryptography Architecture (JCA), the **java.security.Signature** class provides the API to create and verify digital signatures. One party uses a private key to sign data; the recipient uses the corresponding public key to verify the signature. If the data has been modified, the signature is invalid, or the public key does not match the pair, verification fails.

Digital signatures are commonly used for key-level message origin authentication, detecting data modification, and supporting auditing. A signature does not encrypt the content, does not by itself prove who the signer is, does not inherently prevent replay of a valid message, and does not replace application-layer identity or authorization checks.

This lesson places the Signature API within the JCA architecture and explains algorithm selection, sign/verify state management, input data preparation, signature formats, keystore/HSM integration, and security testing. The examples use Java 17.

## 1. Objectives and Scope

After this lesson, you should be able to:

- Explain the role of digital signatures and the differences between Signature, MessageDigest, and MAC.
- Describe how JCA routes Signature calls to a provider via the SPI.
- Properly use the getInstance, initSign, update, sign, initVerify, and verify lifecycle.
- Choose RSA-PSS, ECDSA, or Ed25519 based on security and interoperability requirements.
- Construct deterministic input data, avoiding canonicalization bugs and field-boundary ambiguity.
- Verify signatures alongside the identity and trust status of the public key.
- Keep private keys inside a KeyStore, HSM, or key management service.
- Handle detached signatures, large data, verification failures, replay, and interoperability formats.
- Design tests for modified data, wrong keys, wrong parameters, and wrong context.

The primary scope is asymmetric digital signatures in JCA. This lesson does not replace knowledge of protocol design, PKI, certificate path validation, key lifecycle management, or authorization policy. Those components determine which public keys are trusted and which signatures are permitted.

## 2. What Problem Does a Digital Signature Solve?

A digital signature is generated from data and a private key. A verifier uses the corresponding public key to check whether the signature matches the data.

Three properties are typically expected:

- **Integrity:** modifying the data after signing causes verification to fail.
- **Authentication at key level:** a valid signature indicates the signature was created by the party holding the corresponding private key, assuming the algorithm and key are secure.
- **Evidence:** the signature and data can be retained for later inspection, provided the system preserves sufficient information about the public key, algorithm, timestamp, and trust policy.

Do not extrapolate these properties into broader conclusions. A valid signature does not by itself prove that only one individual controls the private key, that the person read the content, that the signing timestamp is accurate, or that the content has not been replayed.

### Example

An invoice-issuing service signs invoice content using the organization's private key. The receiving system can use the authenticated public key to verify the signature. If a field such as the total amount or customer ID is altered, the signature becomes invalid.

To conclude that the invoice was genuinely issued by the organization, the recipient must also know which organization owns that public key, whether it was issued for invoice signing, whether the certificate is valid, and whether the key was revoked at the relevant time.

## 3. Signature, MessageDigest, and MAC

These three mechanisms often appear together but solve different problems.

| Mechanism | Inputs | Secret Required | Who Can Verify? | Purpose |
|---|---|---|---|---|
| MessageDigest | Data | No | Anyone who recomputes the digest | Data fingerprinting, tamper detection when the digest is independently protected |
| MAC, e.g., HmacSHA256 | Data and shared secret key | Secret key | Any party holding the secret key | Message authentication between parties sharing a secret |
| Signature | Data and private key | Private key to sign | Any party with the corresponding public key | Signature authentication using an asymmetric key mechanism |

A plain digest does not authenticate origin. An attacker who modifies data can also recompute the digest if the digest is unprotected.

A MAC is appropriate when parties mutually trust each other and share a single secret. Because every party holding the MAC key can generate a MAC, a MAC does not provide public verifiability.

Digital signatures allow the signer to keep the private key while distributing the public key to many verifiers. This is why signatures are used for documents, software, certificates, tokens, and messages requiring independent verification.

In Java:

- **MessageDigest** provides digests such as SHA-256.
- **Mac** provides MACs such as HmacSHA256.
- **Signature** provides signature algorithms such as SHA256withRSA, SHA256withECDSA, RSASSA-PSS, and Ed25519.

Do not use Signature as a substitute for encryption. Encryption protects confidentiality; signatures protect integrity and key-level authentication. A protocol may require both, but the ordering and data binding must be designed explicitly.

## 4. Where Does Signature Fit in JCA?

JCA provides a unified API layer for cryptographic services. Applications call facade classes such as Signature, KeyPairGenerator, KeyStore, or Cipher. Providers supply algorithm implementations through corresponding SPIs.

~~~~mermaid
flowchart TB
    APP[Java Application]
    API[java.security.Signature]
    SPI[SignatureSpi]
    P1[Software provider]
    P2[HSM or PKCS 11 provider]
    KEY[Private key / Public key]
    APP --> API
    API --> SPI
    SPI --> P1
    SPI --> P2
    P1 --> KEY
    P2 --> KEY
~~~~

The application does not need to implement RSA, ECDSA, or Ed25519 itself. It requests an algorithm name via Signature.getInstance; JCA finds a provider supporting that service according to the configured provider order or an explicitly specified provider.

A provider may perform signing in software, inside an HSM, on a smart card, or via a cryptographic service. For non-exportable private keys, the provider can accept a PrivateKey object representing a key inside the device and forward the signing request to that device.

### Key Components

| Component | Role |
|---|---|
| Signature | Facade API used by the application |
| SignatureSpi | Provider implementation contract for the Signature service |
| Provider | Registers algorithms and implementation classes |
| PrivateKey | Key used to create a signature |
| PublicKey | Key used to verify a signature |
| KeyPairGenerator | Generates a new key pair |
| KeyStore | Stores or references keys and certificates depending on keystore/provider type |
| SecureRandom | Supplies cryptographic randomness when needed by the algorithm or provider |

### Discovering Providers

~~~~java
import java.security.Provider;
import java.security.Security;
public class SignatureProviders {
    public static void main(String[] args) {
        for (Provider provider : Security.getProviders()) {
            System.out.println(provider.getName()
                    + " " + provider.getVersionStr());

            for (Provider.Service service : provider.getServices()) {
                if ("Signature".equalsIgnoreCase(service.getType())) {
                    System.out.println("  " + service.getAlgorithm());
                }
            }
        }
    }
}
~~~~

The list of providers and algorithms varies by JDK, operating system, security configuration, and added libraries. Having an algorithm in standard naming does not mean every provider supports it.

In production, confirm the actual provider, version, deployment policy, FIPS mode if applicable, and HSM compatibility. Do not select a provider by name alone or assume all Java environments share the same list.

## 5. Lifecycle of a Signature Object

Signature is a stateful object. A typical signing or verification cycle consists of these steps:

~~~~mermaid
stateDiagram-v2
    [*] --> Uninitialized
    Uninitialized --> Signing: initSign(privateKey)
    Signing --> Signing: update(data)
    Signing --> Signing: sign()
    Uninitialized --> Verifying: initVerify(publicKey)
    Verifying --> Verifying: update(data)
    Verifying --> Verifying: verify(signature)
    Signing --> Signing: initSign(newKey)
    Verifying --> Verifying: initVerify(newKey)
~~~~

Commonly used methods:

| Method | Function |
|---|---|
| Signature.getInstance(algorithm) | Obtains an implementation for the algorithm |
| initSign(privateKey) | Prepares the object for signing |
| initSign(privateKey, random) | Initializes signing with a supplied random source |
| update(data) | Feeds bytes into the signing or verification operation |
| sign() | Finalizes signing and returns signature bytes |
| initVerify(publicKey) | Prepares the object for verification |
| verify(signatureBytes) | Verifies the signature against the updated data |
| setParameter(params) | Configures algorithm parameters when supported by the algorithm |

At any given time, a Signature object is in either signing mode or verification mode. Do not call update before appropriate initialization. The bytes fed into update during signing and verification must match byte for byte in the exact same order.

Although some implementations may return the object to a reusable state after sign or verify, applications should call initSign or initVerify for every new operation. This keeps message boundaries clear and avoids depending on provider-specific state details.

Do not share a Signature instance concurrently across multiple threads. The object holds in-progress data state and is not thread-safe. Create a separate instance per operation or manage instances safely per thread.

## 6. Minimal Signing and Verification Flow

The example below uses Ed25519. This algorithm is supported in modern JDKs, including Java 17 with an appropriate provider. Ed25519 performs its internal hashing step; applications do not pass a precomputed digest into Signature.

~~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.Signature;
import java.util.Base64;

public class Ed25519Basics {
    public static void main(String[] args) throws GeneralSecurityException {
        byte[] message = "invoice:INV-2026-0042;amount:125000"
                .getBytes(StandardCharsets.UTF_8);

        KeyPairGenerator generator = KeyPairGenerator.getInstance("Ed25519");
        KeyPair keyPair = generator.generateKeyPair();

        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(keyPair.getPrivate());
        signer.update(message);
        byte[] signatureBytes = signer.sign();

        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(keyPair.getPublic());
        verifier.update(message);
        boolean valid = verifier.verify(signatureBytes);

        System.out.println("Signature: "
                + Base64.getEncoder().encodeToString(signatureBytes));
        System.out.println("Valid: " + valid);

        if (!valid) {
            throw new SecurityException("Signature verification failed");
        }
    }
}
~~~~

The example generates a key pair in memory to illustrate the API. Real applications must load the public key from an authenticated source and obtain the private key from a keystore, HSM, or controlled signing service. Never generate a new key pair each time a production message is verified.

### Order of Operations

1. Determine the exact bytes to be signed.
2. Select the algorithm per approved policy.
3. Obtain the private key appropriate for the signing purpose.
4. Create Signature and call initSign.
5. Call update with all bytes in exact order.
6. Call sign to obtain the signature bytes.
7. Store the signature alongside required metadata.
8. The verifier obtains the authenticated public key.
9. Initialize Signature via initVerify.
10. Feed the exact signed bytes into update and call verify.

Signatures are computed over bytes, not over the abstract concept of a "Java object." If two sides serialize the same object with different field ordering, encodings, or formats, they can produce different bytes and verification will fail.

## 7. Preparing Data Before Signing

This is one of the most error-prone parts of integrating signatures. Signature does not know the semantic meaning of data; it only processes the byte sequence passed into update.

### Use a Deterministic Encoding

Do not rely on the machine's default charset:

~~~~java
byte[] data = text.getBytes(StandardCharsets.UTF_8);
~~~~

If the signer uses UTF-8 while the verifier uses the OS default charset, the same displayed string can yield different bytes.

### Canonicalization for Structured Data

JSON, XML, and document formats can represent the same logical content in multiple ways. For example, two JSON objects may have different field orders yet identical meaning. Signing raw JSON means field ordering, whitespace, escaping, and number representation can alter the signature.

There are two options:

- Sign the exact byte sequence that is stored and transmitted, and verify against that exact byte sequence.
- Normalize the data using an agreed canonicalization scheme before signing and verifying.

Do not invent ad-hoc canonicalization rules. For JSON, consider JSON Canonicalization Scheme (RFC 8785); for XML, use XML Signature with appropriate canonicalization, paying attention to namespaces and transforms. Do not arbitrarily parse and re-serialize before verifying.

### Avoid Ambiguity When Concatenating Fields

Suppose an application signs two fields, tenant and payload, by string concatenation:

- tenant = ab, payload = c
- tenant = a, payload = bc

Both produce the string abc. The signature cannot distinguish field boundaries if the input does not encode boundaries.

Use length-prefixed encoding, a schema-backed binary format, or canonical serialization. Also include business context in the signed data: purpose, tenant, audience, format version, and message identifier.

### Domain Separation

A system may use the same key to sign multiple types of data. If data from two protocols share the same byte representation, a signature from one protocol could be misused in the other. Prepending a fixed domain tag to the signed data helps separate purposes.

Example:

~~~~text
MYBUSINESS-SHOP|SIGNATURE|PAYMENT-AUTHORIZATION|V1
~~~~

The domain tag must be defined by the protocol and kept stable. Do not allow senders to arbitrarily choose a domain tag or purpose and have the recipient trust that value without policy enforcement.

## 8. Java 17 Example: Context-Bound Signing and Tamper Detection

The example below uses Ed25519 and length-prefixing for fields. The signed data is bound to domain, purpose, and tenant. When payload or tenant changes, verification with the old signature must fail.

~~~~java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.Signature;

public final class ContextBoundSignatureDemo {
    private static final byte[] DOMAIN =
            "MYBUSINESS-SHOP-SIGNATURE-V1"
                    .getBytes(StandardCharsets.UTF_8);

    private static byte[] field(String value) {
        return value.getBytes(StandardCharsets.UTF_8);
    }

    private static void writeField(
            DataOutputStream output,
            byte[] value
    ) throws IOException {
        output.writeInt(value.length);
        output.write(value);
    }

    private static byte[] signingInput(
            String purpose,
            String tenantId,
            String payload
    ) throws IOException {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();

        try (DataOutputStream output = new DataOutputStream(buffer)) {
            writeField(output, DOMAIN);
            writeField(output, field(purpose));
            writeField(output, field(tenantId));
            writeField(output, field(payload));
        }

        return buffer.toByteArray();
    }

    private static boolean verify(
            java.security.PublicKey publicKey,
            byte[] input,
            byte[] signatureBytes
    ) throws GeneralSecurityException {
        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(publicKey);
        verifier.update(input);
        return verifier.verify(signatureBytes);
    }

    public static void main(String[] args)
            throws GeneralSecurityException, IOException {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("Ed25519");
        KeyPair keyPair = generator.generateKeyPair();

        byte[] originalInput = signingInput(
                "payment-authorization",
                "tenant-42",
                "paymentId=PAY-1007;amount=125000;currency=VND"
        );

        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(keyPair.getPrivate());
        signer.update(originalInput);
        byte[] signatureBytes = signer.sign();

        boolean originalValid = verify(
                keyPair.getPublic(),
                originalInput,
                signatureBytes
        );

        byte[] changedAmount = signingInput(
                "payment-authorization",
                "tenant-42",
                "paymentId=PAY-1007;amount=925000;currency=VND"
        );

        boolean changedAmountValid = verify(
                keyPair.getPublic(),
                changedAmount,
                signatureBytes
        );

        byte[] wrongTenant = signingInput(
                "payment-authorization",
                "tenant-99",
                "paymentId=PAY-1007;amount=125000;currency=VND"
        );

        boolean wrongTenantValid = verify(
                keyPair.getPublic(),
                wrongTenant,
                signatureBytes
        );

        System.out.println("Original valid: " + originalValid);
        System.out.println("Changed amount valid: " + changedAmountValid);
        System.out.println("Wrong tenant valid: " + wrongTenantValid);

        if (!originalValid || changedAmountValid || wrongTenantValid) {
            throw new SecurityException("Unexpected signature result");
        }
    }
}
~~~~

Expected output:

~~~~text
Original valid: true
Changed amount valid: false
Wrong tenant valid: false
~~~~

This illustrates how to construct structured signing input. In real systems, the payload must use a well-defined schema and encoding; fields such as amount need canonical numeric representation, currency must have valid values, tenant must be bound to an authenticated identity, and paymentId must enforce uniqueness rules.

Domain separation and signatures do not automatically validate transaction state. The server must still verify authorization, payment state, expiration, and whether the message has already been processed.

## 9. Selecting a Signature Algorithm

Algorithms must be selected based on security requirements, system longevity, platform, provider, and interoperability protocol.

| JCA Algorithm | Cryptographic Family | Characteristics | When to Use |
|---|---|---|---|
| RSASSA-PSS | RSA | Probabilistic padding, configurable digest, MGF, and salt length | Suitable choice for new RSA designs when supported by all parties |
| SHA256withRSA | RSA PKCS#1 v1.5 | Broad compatibility, common format | Legacy systems or protocols explicitly requiring it |
| SHA256withECDSA | ECDSA | Relatively compact signatures, based on elliptic curves | Systems needing compact signatures where the provider supports the chosen curve |
| Ed25519 | Edwards-curve signature | Compact signature, simple API, no separate digest selection required | New systems when platform and policy permit |

Do not use MD5 or SHA-1 for new signature designs. Avoid DSA and older algorithms no longer aligned with current policy. Never use raw RSA or custom algorithms composed from cryptographic primitives by application code.

### RSA-PSS

RSA-PSS is recommended for new RSA signatures. PSS uses parameters including:

- Message digest, such as SHA-256.
- Mask Generation Function, typically MGF1.
- MGF1 digest.
- Salt length.
- Trailer field.

Both parties must agree on the exact parameters. Do not simply specify "RSA-PSS" and let each side choose different defaults.

### ECDSA

ECDSA requires an agreed curve with an appropriate security level. Common choices include NIST P-256 and P-384. In Java, keys can be generated using KeyPairGenerator with ECGenParameterSpec.

ECDSA signatures rely on a cryptographic nonce during signing. Reusing or generating weak nonces can leak the private key. Let a vetted provider handle nonce generation; never implement ECDSA signing manually.

### Ed25519

Ed25519 has a simple API: use the algorithm name Ed25519 for both signing and verification. Applications do not prepend SHA-256 to the algorithm name and do not pre-hash data before calling update.

Ed25519 is not supported by every compliance regime or HSM. Verify FIPS requirements, providers, partner protocols, and key storage capabilities before deciding.

### RSA PKCS#1 v1.5

SHA256withRSA uses RSA with PKCS#1 v1.5 signature padding. It offers high compatibility, but for new protocols prefer RSA-PSS if all parties support it and policy allows. Do not confuse RSA PKCS#1 v1.5 signature padding with RSA encryption padding.

## 10. Explicit RSA-PSS Configuration in Java

PSS requires identical configuration before signing and verification. The example below selects SHA-256, MGF1 with SHA-256, a 32-byte salt length, and trailer field 1.

~~~~java
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.Signature;
import java.security.spec.MGF1ParameterSpec;
import java.security.spec.PSSParameterSpec;

public class RsaPssSignatureDemo {
    private static PSSParameterSpec pssParameters() {
        return new PSSParameterSpec(
                "SHA-256",
                "MGF1",
                MGF1ParameterSpec.SHA256,
                32,
                1
        );
    }

    private static Signature newPssSignature()
            throws GeneralSecurityException {
        Signature signature = Signature.getInstance("RSASSA-PSS");
        signature.setParameter(pssParameters());
        return signature;
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("RSA");
        generator.initialize(3072);
        KeyPair keyPair = generator.generateKeyPair();

        byte[] message = "contract-version=7"
                .getBytes(java.nio.charset.StandardCharsets.UTF_8);

        Signature signer = newPssSignature();
        signer.initSign(keyPair.getPrivate());
        signer.update(message);
        byte[] signatureBytes = signer.sign();

        Signature verifier = newPssSignature();
        verifier.initVerify(keyPair.getPublic());
        verifier.update(message);

        if (!verifier.verify(signatureBytes)) {
            throw new SecurityException("RSA-PSS signature is invalid");
        }

        System.out.println("RSA-PSS verification succeeded");
    }
}
~~~~

Providers may impose restrictions on parameters or configuration order. If a provider requires setting parameters at a different stage, follow provider documentation and test on the exact production JDK/provider. Do not omit parameters simply to make compatibility errors disappear.

## 11. Generating Key Pairs for ECDSA

Example generating an EC key pair using named curve P-256:

~~~~java
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.spec.ECGenParameterSpec;

public class EcdsaKeyGeneration {
    public static KeyPair generate() throws GeneralSecurityException {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("EC");
        generator.initialize(new ECGenParameterSpec("secp256r1"));
        return generator.generateKeyPair();
    }
}
~~~~

The curve name must be supported by the provider and agreed upon with the verifier. Do not invent custom curve parameters for production systems. Record algorithm and curve metadata in the key inventory so verification, rotation, and migration remain controlled.

## 12. Do Not Double-Hash

Names such as SHA256withRSA and SHA256withECDSA already include SHA-256 hashing inside the signature algorithm. When calling Signature.update, pass the original protocol data.

Correct flow:

~~~~text
message bytes
    -> SHA-256 inside the signature algorithm
    -> RSA/ECDSA signature operation
    -> signature bytes
~~~~

A common mistake is computing SHA-256 first and then passing the digest into SHA256withRSA. That causes the algorithm to hash the digest a second time. A verifier could reproduce the same mistake, but the signature no longer matches the intended protocol semantics and will not interoperate with systems signing the original data.

If a protocol requires signing a precomputed digest, use an API/algorithm explicitly designed for that purpose, agree on the DigestInfo or prehash variant format, and strictly validate the input. Never alter algorithm names to simulate it.

With Ed25519, do not pass a SHA-256 digest in place of the message unless the protocol explicitly specifies a supported prehash variant. Ed25519 and Ed25519ph are distinct usages.

## 13. Detached Signatures and Metadata

A signature can be stored separately from the payload. This detached signature model is common in artifact signing, documents, and APIs.

An envelope might contain:

~~~~json
{
  "format": "signature-envelope-v1",
  "algorithm": "Ed25519",
  "keyId": "payments-signing-2026-01",
  "purpose": "payment-authorization",
  "contentType": "application/vnd.example.payment+json",
  "signature": "BASE64_SIGNATURE_BYTES"
}
~~~~

The payload is stored or transmitted separately. The recipient uses keyId to look up the public key in a trusted registry, verifies that the algorithm is in the allowlist for that purpose, reconstructs the signing input, and verifies the signature.

Metadata such as format version, algorithm, keyId, purpose, content type, tenant, and audience should be bound into the signed data or protected by an independent trust policy. If metadata can be tampered with undetected, the system risks selecting the wrong key, wrong algorithm, or wrong context.

Do not let untrusted data arbitrarily dictate which algorithm to use. The verifier must enforce a policy allowlist, look up keyId in a governed registry, and reject deprecated algorithms. Avoid trying multiple algorithms or multiple keys sequentially until one verification succeeds.

## 14. Verifying a Signature Does Not Mean Trusting the Public Key

verify returning true only proves the signature is valid for the supplied data and public key. It does not confirm that the public key belongs to the right organization or sender.

A complete verification workflow typically includes:

1. Determining the expected signer identity from configuration or an authenticated protocol.
2. Looking up the public key by keyId in a trusted registry.
3. If the public key comes from a certificate, validating the certificate path to a trust anchor.
4. Checking validity period, key usage, extended key usage, policy, and revocation status as required.
5. Checking that the key is authorized to sign that content type and tenant/purpose.
6. Verifying the signature over the exact bytes.
7. Checking freshness, expiry, nonce, or replay state.
8. Recording required audit evidence.

For X.509 certificates, KeyUsage typically needs the digitalSignature bit for signing. ExtendedKeyUsage and certificate policies may further constrain usage. Never assume every public key in a certificate is authorized to sign all types of data.

If public keys are pinned directly, enrollment, replacement, revocation, and pin distribution procedures must be managed. A public key file without trusted provenance is insufficient to authenticate a signer's identity.

## 15. Replay Protection and Context Binding

A valid signature can be re-sent. For example, a signed payment order could be replayed multiple times by an attacker if the server does not track state.

To mitigate replay, the protocol should sign relevant fields such as:

- Purpose or action type.
- Tenant or account scope.
- Audience or target service.
- Unique message ID.
- Issued-at and expiry.
- Nonce or sequence number.
- Schema/protocol version.

The recipient must validate these fields against policy and store processed state if once-only delivery is required. Including a timestamp in the payload is not enough: the server must validate the time window and clock skew; including a nonce in the payload is likewise insufficient if the server does not store or check used nonces.

Digital signatures do not inherently create a trusted timestamp. If proof of signature existence at a point in time is required, use a trusted timestamping mechanism or appropriately protected audit logs.

## 16. Handling Large Data via Streaming Updates

Signature supports multiple update calls. There is no need to load an entire file into memory before signing or verifying.

~~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.GeneralSecurityException;
import java.security.PrivateKey;
import java.security.Signature;

public class StreamingFileSigner {
    public static byte[] signFile(
            Path file,
            PrivateKey privateKey
    ) throws IOException, GeneralSecurityException {
        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(privateKey);

        byte[] buffer = new byte[8192];

        try (InputStream input = Files.newInputStream(file)) {
            int count;
            while ((count = input.read(buffer)) != -1) {
                signer.update(buffer, 0, count);
            }
        }

        return signer.sign();
    }
}
~~~~

The verifier reads the exact same file byte sequence and calls update in the same order. If the file can change while being read or between signing and storing the signature, take a snapshot or ensure content immutability across the entire operation.

For container formats such as ZIP, PDF, or software packages, define precisely whether the entire raw file bytes are signed or a normalized logical representation is signed. If signing the compressed archive, metadata or entry-order changes alter the signature; if signing extracted contents, the protocol must explicitly define how filenames, paths, permissions, and metadata are handled.

## 17. Signature Formats: DER and IEEE P1363

Signature returns a byte array. Byte encoding depends on the algorithm and provider.

| Algorithm | Common Format |
|---|---|
| RSA | Byte sequence matching the modulus length |
| Ed25519 | 64-byte signature |
| ECDSA in common JCA providers | ASN.1 DER encoding of the integer pair r and s |

Some protocols require ECDSA in IEEE P1363 format, where r and s are concatenated at fixed lengths. For example, JOSE ES256 requires P1363 format for P-256, whereas Signature with SHA256withECDSA typically returns DER encoding.

This is a common interoperability failure: a mathematically valid signature is rejected by the recipient because of format mismatch. Use a protocol library with tested conversion support. Do not slice DER bytes at fixed offsets; a DER INTEGER may have a leading 0x00 byte to encode a positive integer and variable length.

Never assume all signatures share the same length. Validate format per algorithm and protocol, and enforce input size limits before parsing external signatures.

## 18. Storing and Protecting Private Keys

The private key is the most sensitive asset in the signing workflow. If an attacker obtains the private key, they can forge valid-looking signatures until the key is revoked or replaced and verifiers update their policies.

Storage options:

- **PKCS12 KeyStore:** suitable for some Java applications that need to store a private key and certificate chain protected by a password.
- **HSM or smart card:** the private key can be non-exportable; the provider executes signing inside the device.
- **Remote signing service:** the application sends authenticated signing requests to a key management service; the service enforces policy and auditing.
- **Cloud KMS:** verify whether the service supports asymmetric signing, the algorithm, output format, and corresponding provider/API.

Do not log private keys, passwords, PINs, or access tokens. Never place private keys in source code, config files, container images, or long-lived environment variables when more appropriate key management options exist.

### Loading a Private Key from a PKCS12 KeyStore

The example below illustrates retrieving a private key and certificate from a keystore with granted access. Passwords are obtained from a secret provider at runtime; the example represents them as parameters.

~~~~java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.Key;
import java.security.KeyStore;
import java.security.PrivateKey;
import java.security.cert.Certificate;

public class LoadSigningKey {
    public static PrivateKey load(
            Path path,
            char[] storePassword,
            char[] keyPassword,
            String alias
    ) throws Exception {
        KeyStore keyStore = KeyStore.getInstance("PKCS12");

        try (InputStream input = Files.newInputStream(path)) {
            keyStore.load(input, storePassword);
        }

        Key key = keyStore.getKey(alias, keyPassword);
        if (!(key instanceof PrivateKey privateKey)) {
            throw new SecurityException("Alias does not contain a private key");
        }

        Certificate certificate = keyStore.getCertificate(alias);
        if (certificate == null) {
            throw new SecurityException("Signing certificate is missing");
        }

        return privateKey;
    }
}
~~~~

This code does not validate the certificate path or usage constraints. Applications must perform trust and policy checks before using a certificate/public key. After using password char arrays, zero out application-owned copies when possible; clearing does not guarantee every runtime copy has vanished.

For HSMs, key retrieval may return a handle object rather than raw key bytes. Do not force exporting or translating that object to another provider if unsupported.

## 19. Signing with an HSM or External Provider

JCA enables applications to use Signature without knowing hardware details. A provider can connect to an HSM via PKCS#11 or a proprietary mechanism.

General flow:

~~~~mermaid
sequenceDiagram
    participant A as Java application
    participant J as JCA Signature
    participant P as HSM provider
    participant H as HSM
    A->>J: getInstance + initSign(key handle)
    J->>P: SignatureSpi operation
    P->>H: Sign data or digest per policy
    H-->>P: Signature bytes
    P-->>J: Signature bytes
    J-->>A: sign() result
~~~~

Some providers require installing the provider, configuring slot/token, logging into a session, and retrieving the private key by alias. Exact details depend on the vendor and cannot be replaced by a single generic configuration for all HSMs.

Required controls:

- Private keys are generated or imported per policy and kept non-exportable if required.
- Only authorized service accounts may sign with the specific key and purpose.
- Role separation, dual control, or approval workflows exist for sensitive keys.
- Audit logs capture key identifier, operation, caller, timestamp, and outcome per policy.
- Rate limits, concurrency bounds, and timeouts prevent exhausting HSM sessions.
- Provider, device, network, and quota errors are monitored.
- Contingency, recovery, and key rotation plans are in place.
- Never silently fall back to a software private key when the HSM fails.

When using an external provider, confirm the provider is properly registered and Signature.getInstance actually selects it. Do not rely merely on the application having loaded a PKCS#11 library.

## 20. Common Errors and Handling

| Symptom | Common Cause | Troubleshooting |
|---|---|---|
| verify returns false | Payload bytes differ from signing time or wrong public key | Compare diagnostic hashes, encoding, serialization, and keyId |
| InvalidKeyException | Wrong key type or key does not support the algorithm | Check key algorithm, curve, modulus, and provider |
| NoSuchAlgorithmException | Provider does not support the algorithm name | Check installed providers and algorithms |
| InvalidAlgorithmParameterException | PSS/EC parameters invalid or unsupported | Match parameters on both sides and check provider docs |
| SignatureException | Invalid data, state, or signature | Verify init/update/sign/verify order and input format |
| ECDSA verify fails across systems | DER vs. P1363 mismatch | Confirm protocol encoding and use a standard converter |
| RSA-PSS verify fails | Digest, MGF digest, salt length, or trailer differs | Explicitly configure identical PSSParameterSpec |
| HSM signing fails | Slot, token, session, permissions, or quota | Inspect provider logs, HSM audit logs, and key usage policy |
| Signature valid but wrong signer | Public key unverified or keyId swapped | Check certificate chain, pinning, and key registry |
| Valid message processed multiple times | Missing replay controls | Check nonce, message ID, expiry, and idempotency store |

Do not collapse every error into "signature invalid" and discard operational details. Distinguish invalid signatures from provider errors, key access errors, parameter errors, and format errors. At the same time, do not expose sensitive key-system internals in public APIs if doing so aids key or configuration enumeration.

## 21. Testing Signatures

A test suite must cover both valid paths and rejection cases.

| Test Case | Change | Expected Result |
|---|---|---|
| Valid signature | Exact bytes, exact public key | verify succeeds |
| Modified payload | Flip one byte after signing | verify fails |
| Wrong public key | Use a different key pair | verify fails |
| Wrong tenant | Change tenant in signing input | verify fails |
| Wrong purpose | Change domain/purpose | verify fails |
| Wrong algorithm | Select algorithm outside allowlist | Reject before verifying |
| Wrong PSS salt length | Parameter differs from policy | Reject or verify fails |
| Wrong MGF digest | MGF1 uses a different digest | Verify fails |
| Truncated signature | Missing signature bytes | Verify fails or format error raised |
| Oversized signature | Input exceeds limit | Reject before processing |
| Malformed DER | Invalid ASN.1 encoding | Reject |
| ECDSA DER/P1363 mismatch | Wrong representation used | Reject or convert per protocol |
| Replay | Resend processed message ID/nonce | Reject per policy |
| Expired | issued-at/expiry outside allowed window | Reject |
| Revoked public key | Certificate/key status no longer valid | Reject per trust policy |
| Provider unavailable | HSM/provider down | Report operational error; no weaker fallback |

### Property and Interoperability Tests

- Sign and verify with the same provider.
- Sign with provider A and verify with provider B if production requires interoperability.
- Test multiple payload sizes, including large payloads.
- Test bytes with Unicode, newlines, null bytes, and binary data.
- Test canonicalization across implementations.
- Test certificate chains, key usage, and key rotation.
- Test provider timeouts and HSM session exhaustion.
- Test concurrency to ensure Signature instances are never improperly shared.

Never use production private keys in unit tests. Generate dedicated test keys and label them clearly; test fixtures must never enter production environments.

## 22. Usage Scenarios

### Software Artifact Signing

The build pipeline signs artifact hashes or contents with a centrally managed private key. Deployment systems verify the signature, signer, key usage, version, and policy before installation. Signatures do not replace build provenance checks or vulnerability scanning.

### Webhooks

Providers sign the request body or a signing input containing timestamp, method, path, and body digest. Recipients verify the signature using an authenticated public key, validate the timestamp within an allowed window, and prevent duplicate processing via event ID. Signing only the body without binding endpoint or timestamp can let valid requests be replayed in another context.

### Electronic Documents

The system signs a defined representation of the document and stores a detached signature alongside a certificate or key reference. For long-term verification, retain evidence of the certificate chain, revocation status, timestamp, and policy in effect at signing time.

### Internal Services

One service signs event messages using a private key in an HSM. Consumers fetch the public key from a trusted registry and verify purpose, tenant, event ID, and schema version. Authorization of the sending service must still be checked separately.

## 23. Signing Key Lifecycle and Compromise Response

Signing keys must be managed according to intended use, operational lifetime, and blast radius.

A baseline management workflow:

1. Define owner, purpose, algorithm, signer scope, and validity period.
2. Generate the key pair inside an HSM or controlled environment.
3. Register the public key, certificate, keyId, and policy in the registry.
4. Distribute the public key or certificate over a trusted channel.
5. Grant signing permissions only to responsible workloads or operators.
6. Monitor operations, errors, frequency, and anomalies.
7. Rotate keys according to cryptoperiod or policy requirements.
8. Retain old public keys to verify historical signatures when needed and permitted by policy.
9. Upon suspected compromise, isolate signing access, assess scope, and revoke/rotate keys per the incident plan.
10. Preserve audit evidence and update the registry so verifiers enforce the new state.

Do not delete an old public key immediately when its private key is replaced if the system must verify historical signatures. However, if a key is compromised, signatures created during the exposure window must be evaluated using trusted timestamps, audit trails, and business policy. A mathematically valid signature does not prove it was created before the key was compromised.

## 24. Security Principles to Uphold

- Only use algorithms and parameters on the system's allowlist.
- Never implement cryptographic signature primitives or algorithms manually.
- Do not use SHA-1/MD5 for new signatures.
- Prefer RSA-PSS when RSA is needed for new protocols.
- Use standard provider-supported curves for ECDSA.
- Use Ed25519 when supported by policy, providers, and partners.
- Sign bytes with defined encoding and canonicalization.
- Bind purpose, tenant, audience, version, and message identity into the signing input.
- Authenticate the public key independently from the verify call.
- Prevent replay using nonces, expiration, message IDs, and receiver-side state.
- Protect private keys with a keystore/HSM/remote signing service.
- Do not share Signature instances across threads.
- Do not fall back to weaker algorithms or other keys when a provider fails.
- Enforce size limits on signatures and payloads before parsing or processing.
- Maintain controlled audit logs without recording private keys or sensitive data.

## 25. Self-Check Questions

**1. What is Signature in JCA used for?**

Creating and verifying digital signatures over data using a private key/public key pair.

**2. How does Signature differ from MessageDigest?**

MessageDigest creates an unkeyed digest. Signature creates a signature with a private key and verifies with a public key.

**3. How does Signature differ from MAC?**

MAC uses a shared secret key; signatures use a private key to sign and a public key to verify.

**4. Which method initializes signing mode?**

initSign(privateKey).

**5. What type of input does update() accept?**

Bytes of the data to sign or verify. Both parties must feed the exact same byte sequence and order.

**6. What does verify() returning false mean?**

The signature is invalid for the supplied data and public key. Operational or format errors may also throw exceptions.

**7. Does a digital signature encrypt the payload?**

No. Signatures do not provide confidentiality.

**8. Why shouldn't you hash with SHA-256 first and then use SHA256withRSA?**

Because SHA256withRSA already hashes data internally; doing so causes unintended double hashing against protocol expectations.

**9. Why is authenticating the public key necessary?**

Because a successful verify only proves the signature matches the supplied key; it does not prove the key belongs to the expected signer.

**10. Which parameters must RSA-PSS agree on?**

Digest, MGF, MGF digest, salt length, and trailer field.

**11. Does Ed25519 need SHA-256 in the Signature name?**

No. Use the algorithm Ed25519; do not pre-hash the data manually.

**12. Why can JSON verification fail even when two objects have the same meaning?**

Because field order, whitespace, escaping, or number formatting can produce different bytes.

**13. Why use length-prefixing or canonical serialization?**

To unambiguously delimit field boundaries and create a unique signing input, avoiding concatenation ambiguity.

**14. Does a valid signature prevent replay?**

No. The protocol needs nonces, message IDs, expiration, sequence numbers, or duplicate-processing state.

**15. Which protocols might ECDSA in JCA be incompatible with?**

Protocols expecting IEEE P1363 while the provider returns ASN.1 DER, or vice versa.

**16. Should a Signature instance be shared across multiple threads?**

No. The instance is stateful and not thread-safe.

**17. What does an HSM protect?**

An HSM can retain non-exportable private keys and perform signing inside the device while enforcing permissions and auditing per configuration.

**18. Does a successful verify() prove the signer is a specific individual?**

No. Enrollment, key protection, identity binding, and auditing are required to associate a key with an identity.

**19. When rotating a signing key, should old public keys be kept?**

They may need to be retained to verify historical signatures per retention and trust policy; compromise/revocation status must be handled separately.

**20. If an HSM is unavailable, should the application silently switch to a weaker software key?**

No. Report the error and follow an approved availability plan rather than silently downgrading security.

## 26. References

- Java SE 17 API — java.security.Signature: APIs for signing, verification, updating data, and configuring parameters.
- Java Security Standard Algorithm Names: standard names for Signature, KeyPairGenerator, and algorithms.
- Java Cryptography Architecture (JCA) Reference Guide: providers, SPIs, and cryptographic service architecture.
- RFC 8017 — PKCS #1: RSA Cryptography Specifications, including RSASSA-PSS.
- RFC 8032 — Edwards-Curve Digital Signature Algorithm (EdDSA), including Ed25519.
- RFC 8785 — JSON Canonicalization Scheme (JCS).
- RFC 9421 — HTTP Message Signatures.
- Documentation for the specific deployed provider/HSM, including supported algorithms, signature formats, sessions, policies, and operational limits.
