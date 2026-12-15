# Deprecated Algorithms

In cryptography, an algorithm is **deprecated** when its use for new purposes is discouraged or it is being replaced by a stronger alternative. The algorithm may remain in the JDK, providers, or partner systems for compatibility, yet that does not mean it remains fit for new data.

In the Java Cryptography Architecture (JCA), many older algorithms still appear in provider lists and calls such as `Signature.getInstance` or `Cipher.getInstance` may still instantiate objects. That status merely shows an implementation exists. Applications must still enforce organizational cryptographic policies, restrict algorithms by purpose, validate key sizes and parameters, and plan data and key migrations.

This lesson distinguishes deprecated, weak, legacy, and disabled; explains how Java applies security properties across contexts; and covers algorithm inventorying, allowlist design, migrating legacy signatures and ciphertexts, compatibility management, and downgrade testing. Examples use Java 17.

## 1. Objectives and Scope

After this lesson, readers should be able to:

- Explain why an algorithm remains supported by a provider yet is no longer recommended.
- Distinguish deprecated, legacy, weak, disabled, and prohibited.
- Recognize risks of legacy hashes, signatures, encryption, MACs, KDFs, key exchanges, and key sizes.
- Understand the scope of Java security properties such as `jdk.tls.disabledAlgorithms`, `jdk.certpath.disabledAlgorithms`, and `jdk.jar.disabledAlgorithms`.
- Inspect providers, algorithms, and security properties in real runtimes.
- Design allowlists by operation, protocol, data classification, and timeframe.
- Transition applications to modern algorithms while safely handling historical data.
- Plan re-encryption, re-signing, re-hashing, or re-wrapping suited to each data type.
- Prevent downgrades, weak fallbacks, and algorithm selection driven by untrusted data.
- Establish telemetry, testing, and retirement procedures for legacy algorithms.

The scope covers algorithm management in Java applications and systems using JCA/providers. This lesson does not replace cryptographic standards, compliance policies, or organizational security assessments. An algorithm's security also depends on mode, padding, key size, nonces, usage patterns, and threat model.

## 2. What Is a Deprecated Algorithm?

A deprecated algorithm is one recommended against for one or more purposes. Reasons may include:

- Practical attacks degrade its security margin.
- It no longer meets current minimum security baselines.
- Safer and more widely supported alternatives exist.
- Standards bodies or regulators withdrew recommendations.
- Common implementations are prone to misconfiguration.
- The algorithm no longer fits performance, interoperability, or data lifecycle demands.

The word deprecated carries no single uniform technical meaning across all Java APIs. An algorithm may be deprecated in a standard while implementations remain; a provider may drop an implementation; a runtime may block it in TLS or PKIX; an organization may forbid it under internal policy.

Therefore, specify precisely **which algorithm, which operation, which environment, and when** restrictions apply.

### Example

A legacy application signs files with SHA1withRSA. The JDK may still supply this implementation for verification or compatibility. However, SHA-1 is unsuitable for new digital signatures because practical collision resistance is broken.

A system may continue reading certain historical signatures under controlled archival workflows, yet must not sign new artifacts with SHA1withRSA. Retaining historical verification requires separate policy and evidence covering timestamps, provenance, key status, and archival integrity.

## 3. Distinguishing Deprecated, Legacy, Weak, Disabled, and Prohibited

These terms are frequently conflated. They describe distinct states:

| Term | Practical meaning | Handling |
|---|---|---|
| Deprecated | Discouraged for continued use, typically slated for replacement | Plan migration and stop generating new data with it |
| Legacy | Retained for compatibility or historical data | Restrict scope and maintain only for identified needs |
| Weak | Security level is insufficient for the current threat model | Remove from sensitive operations; change algorithm or parameters |
| Disabled | Blocked by runtime, provider, or policy in a specific context | Operate within enforcement boundaries; never bypass blocks |
| Prohibited | Forbidden by policy or mandatory compliance rules | Do not use within the prohibited scope |

An algorithm can be both legacy and weak. An algorithm disabled in TLS is not necessarily blocked across every JCA API. A deprecated algorithm is not necessarily removed from the JDK.

### Do Not Confuse with the @Deprecated Annotation

Java's `@Deprecated` annotation marks deprecated Java APIs or code elements. It is not a universal marker for cryptographic algorithm names.

For instance, `SHA1withRSA` is an algorithm name registered by providers. You cannot rely on reflection or annotations to determine whether organizational security policy allows it.

Likewise, `Cipher.getInstance("DES")` succeeding does not prove DES is fit for new data. Status must be evaluated against standards, runtimes, providers, and application policies.

## 4. Why Do Older Algorithms Become Risks?

Cryptography has a lifecycle. An algorithm deemed adequate at design time can lose security margin as new attacks emerge, compute capacity grows, or standards evolve.

Common risks:

- **Collision:** two distinct messages produce the same hash, undermining signatures and content identification.
- **Preimage/second-preimage weakness:** weakens resistance against finding a message matching a digest or crafting substitute messages.
- **Key search:** key space is too small, making brute force feasible.
- **Protocol weakness:** algorithm or mode is exploited alongside bad padding, nonce handling, or authentication flaws.
- **Parameter weakness:** insufficient key size, iteration count, curve, or Diffie-Hellman group.
- **Implementation risk:** older algorithms have many insecure deployment and configuration patterns.
- **Lack of support:** modern providers or hardware drop support, creating pressure to re-enable weak configs.
- **Long-term exposure:** data retained for many years may be decrypted in the future if algorithms or keys lack longevity.

Not all flaws look alike. SHA-1 collisions prominently threaten digital signatures and certificates; DES has an inadequate key space; ECB leaks plaintext structure; unauthenticated CBC risks tampering or padding oracles if protocols mishandle errors.

## 5. Algorithm Groups Requiring Review

### Hashes and Signatures

| Algorithm | Points to note | Direction for new designs |
|---|---|---|
| MD2, MD4, MD5 | Obsolete; MD5 has practical collisions | SHA-256 or SHA-384 |
| SHA-1 | Practical collisions demonstrated; do not use for new signatures | SHA-256 or SHA-384 |
| SHA-224 | May fit certain policies, but review ecosystem and security margin | SHA-256 or SHA-384 are often more convenient |
| SHA-256/SHA-384 | Widely adopted choices today when used properly | Select per policy and protocol |
| SHA-3 | Modern hash family | Use where supported by protocols/providers |

For signatures, inspect the signature algorithm, digest, padding, key size, and verification rules. `SHA256withRSA` and `SHA1withRSA` do not share the same security level despite both using RSA.

### Symmetric Encryption

| Algorithm/mode | Risk or status | Remediation |
|---|---|---|
| DES | Key space too small, insecure | Replace with AES |
| RC2, RC4 | Legacy algorithms with severe weaknesses | Do not use for new data |
| 3DES/TDEA | Legacy, slow, and removed from many policies | Plan migration to AES |
| AES-ECB | Mode leaks plaintext patterns and structure | Use AEAD such as AES-GCM |
| AES-CBC | Does not provide built-in authentication | Retain for legacy only with integrity controls and migration |
| AES-GCM | Widely used AEAD | Use unique nonces per key and verify tags |
| ChaCha20-Poly1305 | Modern AEAD | Use where supported by providers/protocols |

AES is a block cipher; ECB, CBC, and GCM are modes of operation. Do not claim "AES is deprecated" simply because an application uses AES-ECB. Pinpoint both the exact primitive and mode.

### MAC, KDF, and Key Exchange

| Group | Examples to review | Remediation |
|---|---|---|
| MAC | HMAC-MD5, HMAC-SHA1 in old protocols | Prefer HmacSHA256 or stronger per policy |
| Password KDF | PBKDF2 with SHA-1 or low iteration counts; outdated bcrypt costs | Increase parameters; use Argon2id/scrypt/PBKDF2 per policy |
| Key derivation | Custom KDFs or plain hashes | Use HKDF or standard KDFs |
| Key agreement | Weak DH groups, outdated curves, or custom parameters | Use policy-approved groups/curves |
| Key size | Overly short RSA/DSA keys, weak EC curves | Enforce policy key size/curve thresholds |

Evaluate HMAC-SHA1 accurately: SHA-1 collision attacks do not translate directly into an identical HMAC attack as in hashed signatures. Still, avoid it by default in new designs; follow current protocol standards and policy.

## 6. Algorithm, Mode, Padding, and Key Size Are Distinct Layers

A cryptographic configuration spans multiple layers:

- Primitive: AES, RSA, EC, SHA-256.
- Mode: GCM, CBC, ECB, CTR.
- Padding or encoding: OAEP, PKCS#1 v1.5, PSS, PKCS5Padding.
- Key size or curve: AES-128/256, RSA-2048/3072, P-256/P-384.
- Parameters: nonce, IV, salt, iteration count, MGF digest, tag length.
- Protocol context: TLS version, certificate policy, message format.

Never judge a configuration solely by primitive name.

Examples:

- AES-256-ECB remains unsuitable even though AES-256 is a strong primitive.
- RSA-4096 with PKCS#1 v1.5 encryption fails modern requirements if a protocol requires OAEP.
- SHA-256 with ECDSA cannot save an ECDSA private key if signing nonces are reused.
- PBKDF2-HMAC-SHA256 with too few iterations remains weak for password storage.
- AES-GCM with duplicate nonces under the same key can cause severe security failures.

A crypto inventory must record the full configuration, never just "AES," "RSA," or "SHA."

## 7. Presence in a Provider Does Not Authorize Usage

JCA/providers supply implementations. Policy determines whether an application may invoke an implementation for a specific operation.

~~~~mermaid
flowchart TD
    A[Application requests algorithm]
    B[Provider has implementation?]
    C[Application policy permits?]
    D[Parameters and key meet thresholds?]
    E[Runtime/context enforces restrictions?]
    F[Execute operation]
    X[Reject and log]
    A --> B
    B -->|No| X
    B -->|Yes| C
    C -->|No| X
    C -->|Yes| D
    D -->|No| X
    D -->|Yes| E
    E -->|Blocked| X
    E -->|Allowed| F
~~~~

Verify these questions independently:

1. Does the provider register the algorithm?
2. Does the application allowlist that algorithm?
3. Do key size and parameters meet policy?
4. Does the runtime block the algorithm in the target context?
5. Is the partner protocol compatible?
6. Is this new data or historical data requiring special handling?

A provider listing is a capability inventory. It is not a security approval list.

## 8. Important Java Security Properties

The JDK provides security properties to restrict algorithms in specific contexts. Common properties:

| Property | Primary scope |
|---|---|
| `jdk.tls.disabledAlgorithms` | Algorithms, protocols, key sizes, or conditions restricted in TLS |
| `jdk.certpath.disabledAlgorithms` | Algorithms and certificate constraints blocked during PKI path validation |
| `jdk.jar.disabledAlgorithms` | Algorithms restricted when verifying signed JARs |
| `jdk.disabled.namedCurves` | Named curves disabled in JDK contexts enforcing this property |

Lists, syntax, and defaults change across JDK versions, security updates, vendors, and deployment configs. Read the exact security configuration file and release notes for your runtime.

Crucial point: these properties have scoped enforcement. For example, an algorithm listed in `jdk.tls.disabledAlgorithms` may be blocked during TLS cipher negotiation or peer authentication, yet you must not assume every direct call to `Signature.getInstance` or `Cipher.getInstance` is automatically blocked.

Never edit properties to make an old connection or signature pass without understanding the blast radius. Changes can weaken every application sharing that runtime.

### Reading Security Properties from Java

~~~~java
import java.security.Security;
import java.util.List;

public class SecurityPropertyReport {
    public static void main(String[] args) {
        List<String> names = List.of(
                "jdk.tls.disabledAlgorithms",
                "jdk.certpath.disabledAlgorithms",
                "jdk.jar.disabledAlgorithms",
                "jdk.disabled.namedCurves"
        );

        for (String name : names) {
            String value = Security.getProperty(name);
            System.out.println(name + " = "
                    + (value == null ? "<not set>" : value));
        }
    }
}
~~~~

Results depend on the active JDK and security config. Collect reports from the exact production container, JVM flags, and runtime image. Results from a developer laptop do not prove production shares the same policy.

## 9. AlgorithmConstraints and Enforcement Scope

Java provides the `java.security.AlgorithmConstraints` interface to evaluate whether an algorithm, key, or parameters are permitted in a given context. Some TLS APIs use constraints to restrict algorithms during handshakes.

AlgorithmConstraints is not a global switch protecting every JCA call automatically. Applications often need dedicated policy wrappers for operations like signing, encryption, decryption, KDFs, or stored data verification.

When designing policy:

- Enforce explicit per-operation allowlists.
- Validate key type and key size.
- Validate parameters such as PSS salt length, GCM tag length, nonces, and KDF iterations.
- Validate protocol versions and peer capabilities.
- Reject operations when no compliant intersection exists.
- Log policy decisions without logging key material or secrets.

Never rely on a flat list of algorithm names to cover all variants. Permitting AES does not permit ECB; permitting RSA does not permit every padding and key size.

## 10. Inspecting Algorithms Offered by Providers

You can enumerate provider services to see what implementations exist in the runtime. This is an inventory step, not an approval step.

~~~~java
import java.security.Provider;
import java.security.Security;

public class ProviderAlgorithmInventory {
    public static void main(String[] args) {
        for (Provider provider : Security.getProviders()) {
            System.out.println("Provider: " + provider.getName()
                    + " " + provider.getVersionStr());

            for (Provider.Service service : provider.getServices()) {
                String type = service.getType();

                if ("Cipher".equalsIgnoreCase(type)
                        || "Signature".equalsIgnoreCase(type)
                        || "MessageDigest".equalsIgnoreCase(type)
                        || "Mac".equalsIgnoreCase(type)
                        || "KeyAgreement".equalsIgnoreCase(type)
                        || "SecretKeyFactory".equalsIgnoreCase(type)) {
                    System.out.println("  " + type + ": "
                            + service.getAlgorithm());
                }
            }
        }
    }
}
~~~~

Notes:

- Providers may register aliases; displayed names may not cover every equivalent name.
- Having an implementation does not guarantee all keys or parameters are supported.
- Providers may be added or reordered at startup.
- HSM providers may expose a different algorithm subset than software providers.
- Record provider name and version in inventory to compare environments.

Never use this enumeration output directly as an automated allowlist. Allowlists must originate from reviewed policy.

## 11. Enforcing Allowlists for New Operations

An application should check policy before asking a provider to run an operation. The example below restricts new signatures to a service allowlist.

~~~~java
import java.security.GeneralSecurityException;
import java.security.PrivateKey;
import java.security.Signature;
import java.util.Locale;
import java.util.Set;

public final class SigningPolicy {
    private static final Set<String> ALLOWED =
            Set.of("ED25519", "RSASSA-PSS");

    private SigningPolicy() {
    }

    public static Signature newSigner(
            String algorithm,
            PrivateKey privateKey
    ) throws GeneralSecurityException {
        String normalized = algorithm.toUpperCase(Locale.ROOT);

        if (!ALLOWED.contains(normalized)) {
            throw new GeneralSecurityException(
                    "Signature algorithm is not approved: " + algorithm
            );
        }

        Signature signature = Signature.getInstance(algorithm);
        signature.initSign(privateKey);
        return signature;
    }
}
~~~~

This gates only the algorithm name. For RSASSA-PSS, the application must also configure consistent `PSSParameterSpec` values and validate key type/size. For Ed25519, confirm provider and environment policy support it.

In production, never take a raw algorithm string from a request and pass it directly to getInstance. Clients should only choose a server-defined protocol version or profile ID; the server maps that profile to approved algorithms and parameters.

### Checking RSA Key Size

~~~~java
import java.security.GeneralSecurityException;
import java.security.interfaces.RSAKey;
import java.security.Key;

public class RsaKeyPolicy {
    public static void requireAtLeast2048Bits(Key key)
            throws GeneralSecurityException {
        if (!(key instanceof RSAKey rsaKey)) {
            throw new GeneralSecurityException("Expected an RSA key");
        }

        int bits = rsaKey.getModulus().bitLength();
        if (bits < 2048) {
            throw new GeneralSecurityException(
                    "RSA key is below the configured minimum"
            );
        }
    }
}
~~~~

The 2048-bit threshold is only a common policy illustration for many current systems. Organizations or long protection windows may mandate higher thresholds. Never substitute this snippet for formal policy, and never evaluate key strength solely by modulus length if other algorithms or parameters are weak.

## 12. Example Selecting Modern Signatures

When generating new signatures, use an approved profile and persist version metadata alongside the data. Ed25519 example:

~~~~java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.Signature;
import java.util.Base64;

public class ApprovedEd25519Signing {
    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator =
                KeyPairGenerator.getInstance("Ed25519");
        KeyPair keyPair = generator.generateKeyPair();

        byte[] message = "artifact-version=12"
                .getBytes(StandardCharsets.UTF_8);

        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(keyPair.getPrivate());
        signer.update(message);

        byte[] signatureBytes = signer.sign();

        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(keyPair.getPublic());
        verifier.update(message);

        if (!verifier.verify(signatureBytes)) {
            throw new SecurityException("Signature verification failed");
        }

        System.out.println(Base64.getEncoder()
                .encodeToString(signatureBytes));
    }
}
~~~~

This example generates an in-memory key pair for illustration. Production must load private keys from KeyStore/HSM or a signing service; public keys must be validated via certificate path, pinning, or governed registries.

Never choose Ed25519 just for concise code. Check FIPS rules, HSM capabilities, partner protocols, JDK/providers, and long-term verification compatibility.

## 13. Legacy Algorithms in Historical Signatures

Signatures created with legacy algorithms pose different problems than new signatures.

For instance, a document archive holds SHA1withRSA signatures from years ago. Verifying them may be necessary for audits or disputes. That requires evaluating:

- When was the signature created, and is there a trusted timestamp?
- Was the signer's certificate valid at signing time?
- Is revocation status evidence available for the relevant time?
- Does the public key have trusted origin and identity binding?
- Has the algorithm been exploited within that data's context?
- Were the content and signature preserved intact?
- Do storage workflows resist substitution, rollback, and tampering?

A SHA-1 signature does not become secure again merely because an application can verify it. Without time and provenance evidence, an attacker could forge a fresh signature with a leaked key or exploit collisions to alter verified content.

### Separating New Signing from Historical Verification

| Operation | Recommended policy |
|---|---|
| Sign new data | Current approved algorithms and parameters only |
| Verify live online transactions | Current profiles only; reject legacy |
| Verify historical archives | Isolated flow, explicit keys/policies, historical evidence, and auditing |
| Import external signatures | Never enable algorithms dynamically from untrusted metadata |
| Transform/upgrade documents | Preserve original artifact; create a new version signed under current profile |

Never broaden online allowlists merely to read archives. If legacy verification is unavoidable, isolate the verifier, scope allowed datasets, keys, and purposes, and set a retirement date.

## 14. Legacy Ciphertexts and Migration to AEAD

Ciphertexts created under older algorithms or modes may require decryption for years. You cannot simply delete old providers or keys while data remains readable.

Typical migration workflow:

1. Identify ciphertext format, algorithm, mode, padding, IV/nonce, tag/MAC, and key version.
2. Locate the old key, storage source, and decryption permissions.
3. Confine legacy decryption to a controlled service/worker with bounded inputs and auditing.
4. Verify integrity if the legacy format includes a MAC or signature.
5. Decrypt inside an isolated environment; never log or emit plaintext to telemetry.
6. Re-encrypt using modern AEAD, e.g., AES-GCM, with a fresh unique nonce under the target key.
7. Bind metadata via AAD: tenant, object ID, schema version, purpose, and key version.
8. Persist the new ciphertext with version markers, update indexes atomically, and verify read-back.
9. Retain legacy copies per approved retention/rollback policy.
10. Retire or destroy legacy keys only after all dependencies, backups, and archives are processed.

For legacy CBC without MACs, decrypted plaintext is unauthenticated. Never treat valid padding as proof the ciphertext was untampered. Migration designs must prevent oracles, avoid leaking detailed errors to senders, and verify integrity independently where trusted evidence exists.

### Versioned Envelope

~~~~json
{
  "formatVersion": 2,
  "algorithm": "AES-256-GCM",
  "keyId": "payments-dek-2026-v2",
  "nonce": "BASE64_NONCE",
  "ciphertext": "BASE64_CIPHERTEXT_AND_TAG",
  "aadVersion": 1
}
~~~~

Envelopes require an explicit schema and version validation prior to decryption. Never let untrusted metadata dictate algorithms or keyIds outside governed registries and allowlists. Reconstruct AAD from authenticated context; do not trust tenant or object IDs solely because they sit inside the envelope.

## 15. Re-encrypt, Re-wrap, and Rotate Are Distinct Tasks

When retiring legacy algorithms or keys, pinpoint the exact operation needed:

| Operation | What changes | When needed |
|---|---|---|
| Re-encrypt | Decrypt data then re-encrypt with a new algorithm/key | Ciphertext uses a deprecated algorithm or mode |
| Re-wrap | Keep DEK/data ciphertext intact; re-wrap DEK under a new KEK | Old KEK needs replacement while DEK and data cipher still meet policy |
| Re-key | Generate fresh key material and move data to the new key | Old key is weak, compromised, or policy requires replacement |
| Re-sign | Generate a new signature over verified content | Signatures need a current approved profile |
| Re-hash password | Upon valid user login, store password hash with new KDF/parameters | Legacy password hashes |
| Re-issue certificate | Issue a new certificate under current algorithms/keys/policy | Legacy certificates or CA profiles |

Re-wrapping does not fix data encryption if the underlying ciphertext still uses DES or AES-ECB. Re-encrypting data does not resolve a compromised private signing key. Each migration must target the right cryptographic layer.

## 16. Legacy Password Hashes and KDF Upgrades

Password hashes generally cannot be "decrypted" for direct conversion. When a user logs in successfully, the application can verify the password with the legacy KDF and recompute it using modern KDFs and parameters.

A password hash record should store:

- KDF name and version.
- Unique, randomly generated salt.
- Cost/iteration/memory/parallelism parameters.
- Hash output.
- Format version.

Upgrade flow:

1. Read the record and identify KDF version from metadata.
2. Verify the password using the exact legacy KDF and parameters.
3. On failure, reject login normally.
4. On success, generate a fresh salt and hash using the current profile.
5. Persist the updated record atomically via transaction/CAS to avoid overwriting concurrent updates.
6. Retire legacy formats per policy and track remaining legacy account counts.

Never raise iteration counts by editing metadata while keeping the old hash bytes. Increasing cost requires recomputing from a user-supplied password or forcing a password reset.

Never store plaintext passwords for batch migration. For dormant accounts that have not logged in, use password reset flows or retain legacy verifiers under a policy-bounded window.

## 17. Legacy Algorithms in KeyStores and PKCS12

Keystores can hold private keys, certificate chains, and protection parameters. An older PKCS12 file may use weaker PBE or MAC algorithms than modern profiles.

Distinguish:

- Algorithm protecting keystore integrity.
- Algorithm protecting private key entries.
- Certificate signature algorithm.
- Public/private key algorithm.
- Algorithm the application uses when signing or encrypting data.

Opening a keystore successfully does not mean every certificate/key inside complies with policy. Conversely, a certificate with an old signature algorithm does not mean the PKCS12 container uses that same algorithm.

Migration workflow:

1. Inventory aliases, entry types, certificate chains, key algorithms, and key usages.
2. Check keystore integrity/PBE parameters and JDK compatibility.
3. Verify certificate trust provenance.
4. Determine which keys are still needed to sign, decrypt, or verify historical data.
5. Create a new keystore under the approved profile.
6. Transfer keys/certificates using controlled tooling with least privilege.
7. Verify aliases, chains, permissions, and operational execution.
8. Run dual-support for a bounded window, monitor errors, then retire the old file.

Never export private keys to temporary files or logs to "migrate quickly." For HSM keys, use HSM-supported migration/backup mechanisms and preserve non-exportability policies.

## 18. TLS and Disabled Algorithms

TLS negotiates protocol versions, cipher suites, signature schemes, key exchange groups, and certificate chains. An algorithm may be excluded from handshakes by JDK security properties or TLS provider policies.

Properties like `jdk.tls.disabledAlgorithms` and `jdk.certpath.disabledAlgorithms` affect different parts of the handshake:

- Outdated protocol versions.
- Weak cipher suites or bulk ciphers.
- Disallowed hashes or signature algorithms.
- RSA key sizes or DH groups below thresholds.
- Removed named curves.
- Certificate paths containing disallowed algorithms or keys.

A connection can fail even when the application targets the right hostname and the trust store holds the CA. Inspect handshake errors, TLS configs, certificate chains, server capabilities, and security properties.

Never fix errors by emptying `jdk.tls.disabledAlgorithms` or enabling obsolete TLS versions globally. If a legacy partner needs temporary support, scope a narrow exception with an owner, endpoint restriction, expiration date, and audit trail. Upgrading the partner endpoint is always preferred.

## 19. Crypto Agility and Protocol Versioning

Crypto agility is the ability to switch algorithms and parameters without rewriting the entire system or losing data readability.

A crypto-agile design requires:

- Versioned formats and protocols.
- Algorithm identifiers in a governed registry/allowlist.
- Unambiguous key identifiers and key versions.
- Precisely defined parameters.
- Migration and retirement rules.
- Time-bounded compatibility mechanisms.
- Test vectors and interoperability tests.
- Auditing and telemetry tracking active algorithm usage.

Never trust a sender to pick arbitrary algorithms via a JSON field. The server must validate algorithm IDs against configured policies for the tenant, purpose, and protocol version.

### Preventing Downgrades

When client and server support multiple profiles, attackers may try forcing both sides onto a weaker profile. Ensure:

- Minimum acceptable versions are enforced.
- Negotiation transcripts are authenticated per protocol design.
- Operations never retry with weaker algorithms after verification errors.
- "Try every algorithm in sequence" is never used as a compatibility fallback.
- Negotiated profiles are logged and policy-violating downgrades are rejected.

Fallback must be an explicit configuration decision, never an automatic reaction to cryptographic errors.

## 20. Roadmap for Retiring Deprecated Algorithms

Migrations should proceed in measurable phases.

~~~~mermaid
flowchart TD
    A[Inventory crypto usage]
    B[Classify risk and data]
    C[Define approved profiles]
    D[Deploy readers/verifiers for new format]
    E[Switch writers to new algorithm]
    F[Migrate stored data and keys]
    G[Measure legacy usage]
    H[Disable legacy operations]
    I[Retire old keys/providers]
    A --> B --> C --> D --> E --> F --> G --> H --> I
~~~~

### Phase 1: Inventory

Locate algorithms across:

- Source code and dependencies.
- Configuration, environment variables, and JVM flags.
- Keystores, trust stores, and certificates.
- Database metadata and ciphertext envelopes.
- Message queues, event archives, and backups.
- TLS endpoints, webhooks, and partner protocols.
- HSM/KMS key policies and signing services.
- Password hash records and signed documents.

Record operation, algorithm, mode, padding, key size, parameters, provider, key ID, data owner, retention, and consumers.

### Phase 2: Classification

Classify each finding by:

- New write vs. historical read.
- Sensitivity and required protection duration.
- Whether re-encryption/re-signing/re-hashing is feasible.
- Whether keys still exist and remain accessible.
- Partner or hardware dependencies.
- Risk of continuing support.
- Retirement deadline.

### Phase 3: Deploy New Readers

Deploy readers/verifiers supporting the new format before switching writers. Verify reading both new and legacy formats per policy. Never expand legacy support beyond the inventoried datasets or endpoints.

### Phase 4: Switch Writers

Switch all new data writes to current profiles. Monitor telemetry to confirm no new operations invoke deprecated algorithms.

### Phase 5: Migrate Data

Re-encrypt, re-wrap, re-sign, or re-hash as appropriate for each data class. Use batching, idempotency, version markers, and compare-and-set to avoid data loss on worker retries or concurrent writes.

### Phase 6: Disable and Retire

Once legacy usage hits zero or sits within approved exceptions, disable old operations. Only after checking backups, archives, restores, and legal holds should you retire keys/providers or purge data per policy.

## 21. Java Migration Example: Allowing Only Current Profiles

The following example maps protocol profiles to permitted algorithms. External inputs supply only a profile ID; the server determines the exact algorithm.

~~~~java
import java.security.GeneralSecurityException;
import java.security.Signature;
import java.util.Map;

public final class SignatureProfileRegistry {
    private static final Map<String, String> APPROVED =
            Map.of(
                    "signature-v2-ed25519", "Ed25519",
                    "signature-v2-rsa-pss", "RSASSA-PSS"
            );

    private SignatureProfileRegistry() {
    }

    public static Signature create(String profileId)
            throws GeneralSecurityException {
        String algorithm = APPROVED.get(profileId);

        if (algorithm == null) {
            throw new GeneralSecurityException(
                    "Unknown or disallowed signature profile"
            );
        }

        return Signature.getInstance(algorithm);
    }
}
~~~~

This snippet omits PSS parameter configuration and key size checks, which are mandatory in a complete profile. Real registries should specify algorithm, parameter set, minimum key size, key purpose, data format version, and lifecycle status.

Never allow requests to pass strings like `SHA1withRSA` to bypass the registry. If a client requests a legacy profile, the server must reject it or route it to an isolated archival verifier governed by separate policy.

## 22. Versioned Ciphertext Migration Example

This example illustrates versioned envelopes and an algorithm allowlist. Legacy decryption should reside in a dedicated migration service; code must never dynamically accept arbitrary algorithms from data.

~~~~java
import java.security.GeneralSecurityException;
import java.util.Map;

public final class CiphertextFormatPolicy {
    private static final Map<Integer, String> APPROVED_NEW_FORMATS =
            Map.of(
                    2, "AES/GCM/NoPadding"
            );

    private CiphertextFormatPolicy() {
    }

    public static String requireNewWriteAlgorithm(int formatVersion)
            throws GeneralSecurityException {
        String algorithm = APPROVED_NEW_FORMATS.get(formatVersion);

        if (algorithm == null) {
            throw new GeneralSecurityException(
                    "Format version is not approved for new writes"
            );
        }

        return algorithm;
    }

    public static void requireReadableVersion(
            int formatVersion,
            boolean archivalMigrationContext
    ) throws GeneralSecurityException {
        if (formatVersion == 2) {
            return;
        }

        if (formatVersion == 1 && archivalMigrationContext) {
            return;
        }

        throw new GeneralSecurityException(
                "Legacy format is not accepted in this context"
        );
    }
}
~~~~

This code is only a policy gate, not an encryption implementation. Production must validate format metadata, key references, AAD, nonces/tags, tenants, and authorization. A boolean flag from a request cannot authorize an archival migration context; authorization must come from server-side service identity and policy.

## 23. Handling Legacy Keys and Key Compromise

Weak algorithms and compromised keys are separate issues:

- A deprecated algorithm may still decrypt legacy data if the key was not exposed and policy permits.
- Key compromise destroys the trustworthiness of ciphertexts, signatures, or MACs even when the algorithm itself remains strong.
- A strong algorithm cannot rescue a low-entropy or leaked key.
- Re-wrapping a DEK does not remediate a compromised DEK.
- Re-signing with a new key does not prove the underlying document was unaltered prior to migration.

When a legacy key is compromised, execute incident response:

1. Identify affected key IDs, providers, operations, and exposure windows.
2. Isolate key usage permissions and block new data creation.
3. Locate dependent ciphertexts, signatures, MACs, backups, and archives.
4. Assess integrity and provenance of historical data.
5. Generate new keys per policy and update the key registry.
6. Re-encrypt or re-sign recoverable data from trusted sources.
7. Revoke certificates or key bindings as appropriate.
8. Preserve evidence, audit trails, and historical disposition decisions.

Do not delete old keys immediately if historical data still requires decryption or verification, unless compromise mandates isolation/destruction per incident policy. Retaining a copy in a strictly controlled recovery zone with narrow access and strict auditing may be necessary.

## 24. Telemetry and Migration Evidence

Retiring old algorithms requires measuring real-world usage.

Useful metrics:

- Operations broken down by algorithm/profile/provider.
- New signings using current profiles.
- Legacy signatures encountered by verifiers.
- Objects/ciphertexts remaining in legacy formats.
- Password hashes still on legacy KDF versions.
- Legacy keys still performing decrypt/unwrap.
- Migration success/failure rates.
- Interoperability errors by partner.
- Requests rejected due to deprecated algorithms or downgrades.
- TLS endpoints still negotiating weak protocols/ciphers.

Logs should record algorithm ID, profile version, log-safe key ID, operation, caller identity, and outcome. Never log raw keys, passwords, secrets, plaintext, or sensitive payloads.

Never close a migration until primary data, replicas, backups, archives, DR restores, and low-traffic consumers have been verified. Thirty days of zero dashboard traffic does not guarantee multi-year archives no longer require decryption.

## 25. Common Mistakes When Retiring Legacy Algorithms

| Symptom | Cause | Remediation |
|---|---|---|
| `getInstance` succeeds but security review rejects | Provider has implementation, yet policy forbids it | Enforce allowlists and validate keys/parameters |
| TLS handshake fails after JDK upgrade | Disabled algorithms or protocol policy changed | Inspect security properties and upgrade peers |
| Archive signature fails verification | Legacy digest/signature or expired/invalid cert chain | Apply archival validation policy and historical evidence |
| Unable to decrypt old data | Legacy key version or provider removed | Restore dependencies and run controlled migration |
| Migration produces unreadable ciphertext | Inconsistent AAD, nonce, tag, or format version | Standardize envelopes and run round-trip tests |
| Legacy password hashes linger | Dormant accounts never logged back in | Use password reset flows or policy deadlines |
| Partner forces weak algorithm | Negotiation allows downgrade | Restrict profiles and reject weak retries |
| HSM lacks new algorithm | Capability or firmware/provider mismatch | Upgrade hardware/provider or design approved alternatives |
| One service still signs with old algorithm | Unupdated config or secret alias | Inventory runtime, deploy policy, and monitor operations |
| Release rollback re-enables old algorithm | Legacy config rolled back with application | Decouple policy controls from app rollbacks and enforce minimum versions |

Never fix failures by globally re-enabling all legacy algorithms. Pinpoint the exact operation, peer, data format, and key dependency before approving an exception.

## 26. Implementation Checklist

### Inventory and Policy

- [ ] Enumerate algorithms across code, configs, protocols, keystores, KMS/HSM, and stored data.
- [ ] Record full primitive, mode, padding, key size, and parameters.
- [ ] Classify deprecated, legacy, weak, disabled, and prohibited items.
- [ ] Assign owner, data classification, and retention for each dependency.
- [ ] Establish per-operation and per-protocol-version allowlists.
- [ ] Set thresholds for key sizes, curves, nonces, tags, and KDF costs.
- [ ] Inspect exact Java security properties on production runtimes.

### Migration

- [ ] New readers are deployed and tested before writers.
- [ ] New writers use current profiles exclusively.
- [ ] Ciphertexts carry explicit format version, key ID, and AAD.
- [ ] Password hashes have migration-on-login or reset plans.
- [ ] Historical signatures are isolated in archival workflows.
- [ ] Re-encrypt, re-wrap, re-sign, and re-key are clearly distinguished.
- [ ] Migrations use batching, idempotency, CAS, and round-trip checks.
- [ ] Rollback plans never re-enable weak algorithms.

### Operations and Retirement

- [ ] Telemetry tracks whether legacy operations persist.
- [ ] Replicas, backups, archives, and DR paths are verified.
- [ ] Partner and HSM/KMS upgrade plans exist.
- [ ] Exceptions have deadlines and owners.
- [ ] Tests prevent downgrades and weak fallbacks.
- [ ] Legacy keys/providers are retired only after dependencies clear.
- [ ] Audit evidence and approval decisions are preserved.

## 27. Self-Check Questions

**1. Does a deprecated algorithm mean the JDK deleted the implementation?**

No. Implementations often remain for compatibility; deprecated signals stopping use for new purposes.

**2. Does `Signature.getInstance("SHA1withRSA")` succeeding prove SHA1withRSA is permitted?**

No. It only shows a provider supplied an implementation. Applications need dedicated policies and runtime enforcement.

**3. How does deprecated differ from disabled?**

Deprecated means discouraged from further use; disabled means blocked within a specific runtime or policy scope.

**4. Why are MD5 and SHA-1 unsuitable for new signatures?**

Collision attacks undermine the binding between a signature and its intended content.

**5. Is AES deprecated merely because an application uses ECB?**

No. AES is the primitive; ECB is the mode. Replace the insecure mode with a suitable AEAD.

**6. Does `jdk.tls.disabledAlgorithms` block every Cipher call in JCA?**

No. That property primarily governs TLS contexts and is not a global allowlist for all JCA operations.

**7. Is a provider inventory a security allowlist?**

No. An inventory catalogs available implementations; allowlists must be approved by policy.

**8. Why check key sizes and parameters beyond algorithm names?**

The same algorithm can be configured with insufficient key lengths or weak parameters.

**9. Can historical SHA-1 signatures still be verified?**

Only under isolated archival policies backed by appropriate provenance and historical evidence; never enable them for new transactions.

**10. Does re-wrapping alter data ciphertext?**

Normally no. Re-wrapping swaps the DEK's protection layer under a new KEK; if the underlying data cipher is weak, re-encryption is required.

**11. Can legacy password hashes be upgraded by renaming the KDF in the database?**

No. You need the user's plaintext password upon successful authentication or a password reset to recompute the hash.

**12. Why avoid re-enabling all weak algorithms when a TLS handshake fails?**

Doing so widens the attack surface for every connection sharing the runtime and can enable downgrades.

**13. Why version ciphertext formats?**

To unambiguously determine the algorithm, parameters, key reference, and decryption/migration path.

**14. Can algorithm metadata sent by a client be trusted directly?**

No. The server must validate profiles against an allowlist and enforce context-specific policy.

**15. When can legacy keys be retired?**

Once all dependencies—primary data, replicas, backups, archives, and DR—are processed or governed by approved exceptions.

**16. How does key compromise differ from a deprecated algorithm?**

Deprecation concerns the primitive/profile; compromise means key secrets or usage rights were exposed. Remediation differs accordingly.

**17. Why deploy new readers before new writers?**

So every consumer can read the new format before new records begin appearing.

**18. What is crypto agility?**

The ability to change algorithms, keys, and parameters per policy without losing data readability or interoperability.

**19. Is falling back to a weaker algorithm after an error safe?**

No. Fallbacks must be explicitly configured and approved; never automatically downgrade on errors.

**20. When is a migration considered complete?**

When writers have transitioned, legacy usage is resolved, data/backups/archives are verified, and legacy operations are disabled per plan.

## 28. References

- Java SE 17 Security Developer's Guide: JCA, providers, security properties, and algorithms.
- Java Cryptography Architecture (JCA) Reference Guide: provider architecture and APIs.
- Java Security Standard Algorithm Names: canonical names for Cipher, Signature, MessageDigest, Mac, and KeyAgreement.
- Java SE 17 `java.security.AlgorithmConstraints`: validating algorithms, keys, and parameters in supported contexts.
- NIST SP 800-131A Rev. 2 — Transitioning the Use of Cryptographic Algorithms and Key Lengths.
- NIST SP 800-57 Part 1 — Recommendation for Key Management.
- NIST SP 800-56A/56B — Recommendation for Pair-Wise Key-Establishment Schemes.
- RFC 8017 — PKCS #1: RSA Cryptography Specifications.
- RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3.
- Documentation from your deployed JDK vendor/provider/HSM, particularly regarding disabled algorithms, key sizes, and compatibility.
