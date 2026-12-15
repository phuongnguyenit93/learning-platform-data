# FIPS Mode

## Learning Objectives

After this lesson, you will be able to:

- Explain FIPS 140 as a cryptographic module evaluation standard and understand what approved mode means in a Java deployment.
- Distinguish FIPS validation of a cryptographic module from an application claiming to be "FIPS compliant."
- Describe how JCA providers, JCE, SecureRandom, JSSE, and HSM/PKCS#11 participate in a Java architecture with FIPS requirements.
- Select the exact validated module, version, operating environment, and security policy.
- Identify permitted algorithms/services, key size limits, parameters, and usage rules in approved mode.
- Configure KeyGenerator, Cipher, and SecureRandom to use an approved provider.
- Manage key lifecycle, TLS, trust stores, backups, auditing, and testing without inadvertently stepping outside the cryptographic boundary.
- Build operational and incident-response checklists when a module leaves approved mode or a provider becomes unavailable.

## 1. What Is FIPS Mode?

FIPS mode is a common term for an operational state in which cryptographic operations are performed using a module evaluated against the FIPS 140 standard and only using services, algorithms, parameters, and configurations permitted in that module's approved mode.

FIPS 140 defines security requirements and evaluation processes for a **cryptographic module**. A module can be an HSM device, cryptographic software, library, firmware, or a combined component. An evaluated module has a defined cryptographic boundary, security policy, version, and concrete operational environment.

In Java applications, FIPS mode is typically implemented by configuring a JCA/JCE provider or PKCS#11 provider that connects to a validated module. The application must invoke the right provider, use approved algorithms, and obey the module's security policy. Some providers feature a dedicated approved-only mode; some deployments rely on an HSM or cryptographic service configured in approved mode.

There is no single standard Java command like `System.setFipsMode(true)` that turns every provider and operation in the JVM into FIPS approved. FIPS mode is a property of the module, configuration, and execution path of cryptographic operations; the application must demonstrate that all in-scope activities flow through approved modules and services.

## 2. What Does FIPS 140 Evaluate?

FIPS 140 is a U.S. standard for cryptographic modules. The current standard in the validation ecosystem is FIPS 140-3; older FIPS 140-2 certifications may still appear in listings or contracts depending on transition status, expiration dates, and applicable program rules.

Evaluation examines more than algorithm names. Depending on level and scope, a module is also assessed on:

- Cryptographic boundary and which components reside inside the module.
- Roles, services, and authentication.
- Key management, key generation, key storage, key zeroization, and key entry/exit.
- Self-tests, integrity tests, and error handling.
- Physical security or software/firmware security depending on module type.
- Operational environment, configuration, and operational guidance.
- Protection of critical security parameters and internal module state.
- Development processes, change control, and security policy documentation.

A validated module does not mean every system using it automatically achieves FIPS compliance. An application can still invoke unapproved algorithms from another provider, export keys outside the boundary, skip self-tests, or run configurations deviating from the security policy.

## 3. FIPS Validation vs. Standardized Algorithms

An algorithm may be described in a FIPS publication or NIST standard, yet that does not mean every implementation of the algorithm resides inside a validated module.

For example:

- AES is specified in FIPS 197. A custom-written AES library does not automatically become a FIPS-validated module.
- The Secure Hash Standard specifies hash functions like SHA-256. Having a SHA-256 function in an application does not prove a module holds a validated implementation.
- HMAC is standardized, yet the module must still provide an implementation and service permitted in its security policy.
- An HSM supporting RSA or AES does not mean every key size, mode, padding, and operation inside that HSM is allowed in approved mode.

Accordingly, distinguish three layers:

| Layer | Question to answer |
|---|---|
| Algorithm standard | In which standard are the algorithm and its usage defined? |
| Module validation | Which validation certificate, version, and boundary cover this specific implementation? |
| System configuration | Does the application actually use the exact module, service, configuration, and environment? |

## 4. Approved Mode and Non-Approved Services

A module may supply multiple services, not all of which are permitted in approved mode. Some providers offer an approved-only mode that rejects unlisted services or expose a service indicator letting callers know whether an operation ran in approved mode.

Depending on the module, behaviors may include:

- Rejecting unapproved algorithms.
- Rejecting non-compliant key sizes or parameters.
- Allowing services only after startup self-tests pass.
- Entering an error state if self-tests or integrity checks fail.
- Offering certain non-approved services that do not count as approved operations.
- Requiring explicit configuration to enable approved-only mode.

Never infer approved status solely because an encryption call succeeded. Verify module state, service indicators if available, logs, configuration, and the exact provider's security policy.

## 5. Cryptographic Boundary

The cryptographic boundary defines the hardware, software, firmware, and components considered inside the validated module. An application calling a Java crypto API does not indicate whether the operation stays inside the boundary.

```mermaid
flowchart TD
    APP[Java application] --> JCA[JCA / JCE API]
    JCA --> FP[FIPS validated provider]
    FP --> B[Cryptographic boundary]
    B --> RNG[Approved DRBG / entropy path]
    B --> OP[Approved key generation and crypto services]
    B --> KM[Key protection and zeroization]
    FP --> AUD[Module status / audit evidence]
    APP --> OUT[Application logic outside boundary]
```

If Java generates a key via a provider outside the boundary and sends it to an HSM, verify whether the import process and key origin satisfy the security policy. If a key is generated inside the HSM yet exported to the JVM in plaintext, protection boundaries may be broken where non-exportability is required.

The boundary also covers entropy sources, DRBGs, key wrapping, backups, self-tests, and APIs moving keys into or out of the module. Read the boundary diagram and security policy in the validation package; never guess the boundary from an application deployment diagram.

## 6. Role of JCA/JCE Providers

Java Cryptography Architecture (JCA) provides APIs and the provider mechanism. Java Cryptography Extension (JCE) supplies APIs such as `Cipher`, `Mac`, `KeyGenerator`, and `SecretKeyFactory`. Providers register implementations for these services.

A Java application may use:

- `SecureRandom` for randomness generation.
- `KeyGenerator` to create symmetric keys.
- `KeyPairGenerator` to create public/private key pairs.
- `Cipher` to encrypt and decrypt.
- `Mac` to generate and verify HMACs.
- `Signature` to sign and verify signatures.
- `MessageDigest` to compute hashes.
- `KeyStore` to access keys and certificates.
- A JSSE provider to execute TLS.

In a FIPS architecture, ensure every in-scope service is supplied by an appropriate provider/module. Selecting a validated provider for `Cipher` while letting `SecureRandom`, `Signature`, TLS, or key storage use implementations outside the boundary can undermine the overall objective.

## 7. Provider Order and Explicit Provider Selection

JCA maintains a provider list and priority order. When calling `getInstance(algorithm)` without specifying a provider, the JVM selects an implementation based on provider order and capability.

In a FIPS environment, relying on default provider order can produce unintended behavior if a standard provider precedes the approved provider.

You can select a provider explicitly:

```java
Provider provider = Security.getProvider(configuredProviderName);
if (provider == null) {
    throw new IllegalStateException("Required crypto provider is unavailable");
}

KeyGenerator generator = KeyGenerator.getInstance("AES", provider);
Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding", provider);
```

`configuredProviderName` must come from controlled configuration matched against validation documentation. This snippet only selects a provider for two services; it does not prove the provider is in approved mode or that the entire application is FIPS compliant.

Never automatically fall back to a default provider when the required provider is unavailable. For sensitive operations, failing closed and raising an operational error is safer than silently switching implementations.

## 8. Module Validation Must Match Version and Environment

A validation certificate applies to a specific module. Elements to verify include:

- Module name and vendor.
- Certificate number and validation status.
- Software version, firmware, or hardware revision.
- Operational environments listed on the certificate.
- Supported operating system, CPU architecture, or HSM model.
- Approved mode and security policy.
- Permitted services, algorithms, and parameters.
- Installation, startup, and operational conditions.

Upgrading the JDK, changing native libraries, updating firmware, altering provider configs, or moving to another cloud instance type can move a system outside the validated environment. Never assume newer versions automatically fall under a previous certificate's scope.

## 9. Common Algorithms and Services in Approved Mode

Exact lists depend on standard version, module validation, security policy, and intended use. The table below is a review guide only and does not replace a module's official permitted service list:

| Category | Common examples | Conditions to verify |
|---|---|---|
| Symmetric encryption | AES | Key size, mode, IV/nonce, tag, service implementation |
| Key wrapping | AES-KW, AES-KWP | Key size, wrapping context, and policy |
| Hash | SHA-256, SHA-384, SHA-512 | Provider, service, and usage purpose |
| MAC | HMAC with SHA-2 | Key size, hash, truncation, and service indicator |
| Asymmetric signature | RSA, ECDSA | Key size, curve, padding, hash, and signing parameters |
| Key agreement | ECDH, DH | Domain parameters, key size, and protocol profile |
| Random generation | DRBG | Approved construction, entropy source, reseed, and module status |
| Password-based functions | PBKDF2 | PRF, iteration count, salt, and use case |

Certain algorithms or modes may be prohibited, restricted, or absent in approved mode even if standard Java providers support them. ChaCha20, RC4, DES, or obsolete primitives should not be chosen merely because a provider recognizes their names. For newer algorithms or algorithms with evolving standard statuses, consult current validation documentation rather than memorized lists.

## 10. Key Size, Parameters, and Algorithm Policy

FIPS mode checks more than algorithm names. An accepted algorithm can still be misused due to non-compliant key sizes, padding, curves, nonces, tag lengths, or protocol parameters.

Examples to check:

- AES key sizes and modes permitted by the module.
- GCM nonce construction, uniqueness, and tag length.
- RSA modulus size, padding scheme, and hash function.
- Appropriate ECDSA curves and hashes.
- HMAC key size, hash, and tag truncation rules.
- DRBG strength, entropy input, and reseed requirements.
- TLS version, cipher suites, signature schemes, and key exchange groups.

Do not build an allowlist solely from transformation names. Match algorithms, parameters, and service combinations against the module's security policy.

## 11. SecureRandom and DRBGs in FIPS Mode

Key and nonce generation depend on randomness sources. In a FIPS architecture, ensure the generator and entropy path reside within an evaluated configuration or one permitted by the security policy.

Points to verify:

- Is the DRBG construction supplied and approved by the module?
- Does the entropy source satisfy module requirements?
- Are startup self-tests and health tests executed?
- Are reseed and prediction resistance configured per policy?
- Does the application inadvertently call `new SecureRandom()` from another provider?
- Is there any fallback path to a standard PRNG when the provider fails?

`SecureRandom.getInstanceStrong()` does not automatically mean FIPS approved. The word `strong` reflects a Java runtime security property, not a validation certificate or approved service indicator.

## 12. Key Generation in an Approved Module

If policy requires keys to be generated inside the cryptographic boundary, use KeyGenerator or KeyPairGenerator from a validated and properly configured provider. With an HSM, keys can be generated directly inside the device and returned as opaque handles.

JCA example:

```java
KeyGenerator generator = KeyGenerator.getInstance("AES", fipsProvider);
generator.init(256, approvedRandom);
SecretKey dataKey = generator.generateKey();
```

In this example, `fipsProvider` and `approvedRandom` must be bootstrapped from approved provider configuration. Approved mode cannot be established simply by naming variables that way. Verify module status, service indicators, and security policy using vendor-provided mechanisms.

If `dataKey.getEncoded()` returns `null`, the key may be opaque/non-exportable. That is often the desired HSM behavior. Do not attempt to export raw keys merely to check length; use provider metadata/APIs or approved test operations.

## 13. AES-GCM in Approved Mode

AES-GCM is a common authenticated encryption mode. Using AES alone is insufficient to claim policy compliance; you must obey the module's requirements for nonces, tags, key sizes, and usage.

Example using pre-configured provider and SecureRandom:

```java
KeyGenerator keyGenerator = KeyGenerator.getInstance("AES", fipsProvider);
keyGenerator.init(256, approvedRandom);
SecretKey key = keyGenerator.generateKey();

byte[] nonce = new byte[12];
approvedRandom.nextBytes(nonce);

Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding", fipsProvider);
cipher.init(Cipher.ENCRYPT_MODE, key,
        new GCMParameterSpec(128, nonce));
cipher.updateAAD(contextBytes);
byte[] ciphertextAndTag = cipher.doFinal(plaintext);
```

This is an API example, not a complete setup for every module. `fipsProvider` and `approvedRandom` are objects initialized from a validated integration; also verify service indicators after operations if supported by the provider.

GCM nonces must be managed so they never repeat under the same key. At high ciphertext volumes, apply nonce constructions and usage limits per policy. AAD must be canonicalized and bound accurately to tenant, object, or purpose. Never reuse a nonce merely because the key resides inside an HSM.

## 14. HSMs and PKCS#11

An HSM is typically chosen when systems require hardware key protection, non-exportability, role separation, quorum, or device-level auditing. Java accesses HSMs through a PKCS#11 provider or a vendor-specific provider.

Integration steps generally include:

1. Verify HSM model/firmware and validation certificate.
2. Read the security policy, identifying approved mode and operational environment.
3. Install the exact versions of the provider and native library.
4. Configure slot/token, login role, sessions, and key attributes.
5. Generate keys inside the HSM with attributes like sensitive/non-extractable when required by policy.
6. Use supported JCA services to execute operations.
7. Verify auditing, HA, backup, restore, and failover.

Not every PKCS#11 operation is permitted in approved mode. A FIPS-certified HSM running in the wrong mode, firmware, or configuration may still fail compliance requirements.

## 15. KeyStore and FIPS Mode

`KeyStore` is an abstraction for storing keys and certificates. Type names like JKS, PKCS12, JCEKS, or PKCS11 do not themselves guarantee storage/retrieval stays within a FIPS-validated boundary.

Check:

- Which provider supplies the KeyStore implementation?
- Do file protection and key wrapping use approved services?
- Does key material leave the boundary in plaintext?
- Does password protection meet policy?
- Are HSM objects referenced by handle or exported to files?
- Do backup and restore fall within the security policy?

A PKCS12 file encrypted with an approved algorithm does not automatically make the whole process FIPS validated. If policy mandates non-exportable keys, software KeyStore files generally do not satisfy that requirement.

## 16. TLS and JSSE

A Java application may call `Cipher` from a FIPS provider while still using the default JSSE provider for TLS. In that case, handshakes may flow through an implementation outside the approved module.

For FIPS requirements in TLS, verify:

- Is the JSSE provider within validation scope?
- Does the TLS implementation use the right cryptographic provider?
- Are protocol versions and cipher suites permitted by security policy?
- Which services handle certificate path validation, signature schemes, and key exchange?
- Does SecureRandom during the TLS handshake come from an approved source?
- Are TLS private keys held and used inside an HSM as required?
- Do session resumption, ticket keys, and key derivation stay within allowed configs?

Configuring `jdk.tls.disabledAlgorithms` or disabling TLS 1.0/1.1 alone does not turn JSSE into a FIPS-validated implementation. Those properties form part of algorithm policy, not validation proof.

## 17. FIPS Mode and Java Security Properties

Java offers multiple security properties to govern providers, disabled algorithms, certificate paths, and TLS. While useful, they do not replace module validation.

Examples:

- `security.provider.N` specifies providers and registration order.
- `jdk.tls.disabledAlgorithms` restricts algorithms/protocols in TLS.
- `jdk.certpath.disabledAlgorithms` restricts algorithms in certificate path validation.
- `crypto.policy` adjusts JCE cryptographic strength limits on relevant JDKs.

Setting `crypto.policy=unlimited` does not enable FIPS mode. Disabling weak algorithms also does not prove module validation. Properties must be managed alongside provider configuration and security policies.

Never edit `java.security` arbitrarily in production runtimes. Changes can shift provider order, route services to unintended implementations, or break TLS/certificate validation.

## 18. FIPS Mode Is Not an Application-Wide Boolean

An application can use multiple providers and subsystems. For instance, `Cipher` might come from provider A, `MessageDigest` from provider B, TLS from JSSE provider C, and key storage from a KeyStore file.

Therefore, FIPS verification must inventory per service:

| Service | What to verify |
|---|---|
| Random generation | DRBG, entropy source, reseed, approved mode |
| Key generation | Provider, algorithm, key size, boundary, and exportability |
| Encryption/decryption | Cipher provider, mode, padding, parameters, service indicator |
| MAC/hash/signature | Provider, algorithm, key/curve/hash parameters |
| Key storage/wrapping | Boundary, wrapping algorithm, key attributes, backup path |
| TLS | JSSE provider, protocol, cipher suite, trust validation, and session key handling |
| Certificate validation | Path provider, algorithm constraints, revocation, and trust store |
| Backup/restore | Approved wrapping, roles, quorum, integrity, and recovery procedures |

## 19. Secure Provider Initialization

Providers can be installed via JCA registration, JVM configuration, vendor libraries, or PKCS#11 configurations. Exact procedures are product-dependent.

Principles:

- Install exact versions of providers and native libraries per security policy.
- Verify providers are registered with exact names.
- Never dynamically add unapproved providers at runtime.
- Pin providers for sensitive services rather than relying on default order.
- Verify provider order after startup.
- Store approved configurations in configuration management.
- Never log credentials, PINs, tokens, or secrets used for HSM login.

## 20. Java Example: Explicit Provider Selection and Fail-Closed

The following example shows requiring a specific provider for key generation and encryption. The provider and SecureRandom must come from a validated integration; vendor-specific bootstrapping should be injected into this class.

```java
import java.security.Provider;
import java.security.SecureRandom;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class ApprovedCryptoOperations {
    private final Provider provider;
    private final SecureRandom approvedRandom;

    public ApprovedCryptoOperations(Provider provider,
                                    SecureRandom approvedRandom) {
        if (provider == null || approvedRandom == null) {
            throw new IllegalArgumentException("Approved crypto dependencies required");
        }
        this.provider = provider;
        this.approvedRandom = approvedRandom;
    }

    public byte[] encrypt(byte[] plaintext, byte[] aad) throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("AES", provider);
        generator.init(256, approvedRandom);
        SecretKey key = generator.generateKey();

        byte[] nonce = new byte[12];
        approvedRandom.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding", provider);
        cipher.init(Cipher.ENCRYPT_MODE, key,
                new GCMParameterSpec(128, nonce));
        cipher.updateAAD(aad);
        byte[] ciphertextAndTag = cipher.doFinal(plaintext);

        // Demo framing only: production must persist key reference,
        // nonce, ciphertext/tag, algorithm version and authenticated context.
        byte[] result = new byte[nonce.length + ciphertextAndTag.length];
        System.arraycopy(nonce, 0, result, 0, nonce.length);
        System.arraycopy(ciphertextAndTag, 0, result, nonce.length,
                ciphertextAndTag.length);
        return result;
    }
}
```

Limitations of this example:

- Provider name alone does not prove module validation or approved mode.
- `approvedRandom` must come from a DRBG/service and entropy path allowed by the security policy.
- Check service indicators or module status via vendor APIs where available.
- The key generated here exists only as an in-memory object; production must store/hold keys per policy, preferably in HSM/KMS where required.
- No large-workload nonce allocation is shown; keys used repeatedly require nonce uniqueness and usage limits.
- Exception handling, auditing, authorization, key versioning, backups, and rotation must be managed.

## 21. Approved Mode and the Key Lifecycle

FIPS mode must be maintained across the entire key lifecycle, not just when invoking `Cipher`.

### Key Generation

Generate keys via approved generators/services. If non-exportable keys are required, generate directly inside the HSM and verify attributes.

### Storage

Keep keys inside the proper cryptographic boundary. If export or wrapping is necessary, use only mechanisms and algorithms permitted by policy.

### Usage

Invoke the exact provider/service and parameters. Never pass raw keys to a provider outside the boundary unless policy permits.

### Rotation

Generate new key versions in approved mode, update writers/readers, and retain old keys until dependencies expire. Rewrap or re-encrypt operations must use permitted services.

### Backup and Recovery

Use secure HSM/KMS backup procedures, quorum, and split knowledge if required by policy. Key backups must not create an unauthorized export path outside the boundary.

### Destruction

Destroy keys per provider semantics, verify replicas/backups, and preserve audit evidence. Zeroization and destruction must follow the module's security policy.

## 22. Access Control, Roles, and Separation of Duties

A FIPS module may offer roles or authentication, yet applications and organizations must still govern who can invoke each operation.

Roles typically requiring separation:

- Security officer: manages security policy and module state.
- Crypto officer/custodian: manages key ceremonies, tokens, and quorum.
- Application operator: runs services without arbitrary key export or destruction rights.
- Auditor: reads logs and evidence without rights to alter keys.
- Key owner/data owner: approves purpose, retention, and data impact.

Enforce least privilege and dual control or M-of-N approvals for sensitive tasks like CA key creation, backup, restore, import/export, and destruction. Never share a single administrative account across everyone.

## 23. Self-Tests and Module Error States

Cryptographic modules may run power-up self-tests, conditional self-tests, integrity checks, or health tests per security policy. If a self-test fails, the module may transition into an error state and block some or all cryptographic services.

Applications should:

- Wait for module startup checks to complete before serving sensitive traffic.
- Check module health/status using vendor APIs or tools.
- Never ignore self-test failures and continue with another provider.
- Alert and preserve logs when a module enters an error state.
- Fail over to another module only if the standby module also meets validation and configuration requirements.
- Practice recovery via runbooks; never blindly reset modules to erase failure traces.

## 24. Entropy and Random Sources in Virtualized Environments

Containers, VMs, autoscaling, and snapshots can affect RNG initialization timing or state. If a module relies on OS or HSM entropy sources, verify those sources fall within the security policy's scope.

Never seed generators with timestamps, process IDs, or application data. Never serialize DRBG states to clone across multiple nodes. Follow module reseed and startup instructions after snapshot/restore.

During mass startups, monitor entropy availability, initialization latency, DRBG errors, and behavior when entropy is unavailable. Never fall back to `Random` or an unapproved PRNG.

## 25. TLS, Certificates, and Trust Stores in FIPS Systems

FIPS validation of a crypto provider does not verify CAs or hostnames for you. Applications must still execute PKIX path validation, hostname verification, purpose checks, algorithm constraints, and revocation per policy.

Trust stores require separate governance: which roots/intermediates are trusted, which certificates are permitted, how trust anchors update, and how revocations are enforced. Never add root certificates merely to make a TLS handshake pass.

If TLS private keys reside in an HSM, verify the JSSE provider can invoke key handles inside the module and that handshakes actually use the right service. Importing a key into an HSM does not automatically prove the TLS stack uses the HSM.

## 26. Logging and Audit Evidence

Audits must prove the module and application ran the right configuration without revealing key material.

Log:

- Provider name/version and module identifier.
- Validation certificate reference and operational environment.
- Approved mode/status at operation time.
- Algorithm, key size, mode, and invoked service.
- Key ID/version, never raw key bytes.
- Actor, role, approval, request ID, and timestamp.
- Self-test, integrity check, error state, and recovery events.
- Key generation, import/export, wrapping, backup, rotation, and destruction.
- Changes to provider order, security properties, and TLS configuration.

Never log PINs, passwords, seeds, DRBG states, private keys, or sensitive plaintext. Audit logs require synchronized timestamps, tamper resistance, and retention independent of the managed keys.

## 27. Testing FIPS Mode

Testing must validate real deployment configurations rather than just verifying code compiles and runs.

| Test category | Checks |
|---|---|
| Module identity | Exact certificate, version, firmware, and operational environment |
| Startup | Self-tests pass and module is in a permitted state |
| Provider | Exact provider selected for each JCA service |
| Approved services | Algorithms/parameters adhere to security policy |
| Negative algorithms | Disallowed services are rejected or marked non-approved |
| Key generation | Keys generated inside the right boundary with correct attributes |
| Random generation | DRBG/entropy path and reseed comply with policy |
| TLS | JSSE, cipher suites, protocols, key exchange, and trust validation comply |
| Key lifecycle | Backup, restore, rotation, revocation, and destruction are controlled |
| Failure handling | Self-test failures/provider outages do not trigger weak fallbacks |
| Audit | Evidence suffices to reconstruct operations and configurations |

Never write tests that check only `provider.getName()` and conclude FIPS PASS. Provider name is just one data point, not validation evidence.

## 28. Common Configuration Mistakes

| Mistake | Why it is dangerous | Remediation |
|---|---|---|
| Merely installing a certified HSM | Application may bypass the HSM or use wrong mode | Verify actual execution path and security policy |
| Using default provider | JVM may select a different implementation | Pin explicit providers for sensitive services |
| Calling `getInstanceStrong()` and claiming FIPS | Strong does not mean validated | Verify DRBG/provider/module |
| Enabling unlimited crypto policy and claiming FIPS | Policy only adjusts strength caps | Verify validation and approved mode separately |
| Using AES with wrong mode/nonce | Algorithm is right, yet parameters can violate policy | Check full service parameters |
| Using default JSSE outside boundary | TLS may run a different crypto implementation | Configure proper JSSE provider and test handshakes |
| Exporting keys from HSM | Can move keys outside the boundary | Use opaque handles or permitted wrapping |
| Provider fallback on HSM failure | Can switch to non-approved services | Fail closed and use approved backup modules |
| Blindly upgrading firmware/JDK | Environment may drift outside validated cert | Manage changes and check validation package |
| Ignoring self-test failures | Module may be in an error state | Halt service and handle per runbook |

## 29. Case Study: Java Payment Service Using an HSM

A payment service must encrypt card data and sign critical business messages. Organizational policy requires a validated cryptographic module, non-exportable KEKs, and auditing of all sensitive operations.

The team deploys an HSM per its approved security policy. Java uses a PKCS#11 provider to generate KEKs and perform wrap/unwrap; the application creates or requests DEKs under an envelope encryption architecture. TLS uses a vetted JSSE integration so private keys and handshakes traverse the right module. Default providers are disallowed as fallbacks for FIPS-scoped operations.

Before production, the team verifies module certificate, firmware, HSM mode, provider version, operational environment, approved services, DRBG, TLS profiles, backup/restore, and auditing. They also run negative tests: invoking disallowed algorithms, passing invalid key sizes, disconnecting the provider, and simulating self-test failures. Every case fails or triggers approved runbook handling.

During rotation, new keys are created inside the HSM, data transitions by version, and old keys are destroyed only after dependencies/backups are resolved. Audits capture key IDs and operation IDs without raw keys.

## 30. Change Management and Maintaining Validation

FIPS is a continuous operational requirement. Assess impact before:

- Upgrading the JDK or switching vendor distributions.
- Upgrading providers, native libraries, or HSM firmware.
- Changing hardware models, VM types, or operating systems.
- Modifying provider order or security properties.
- Changing algorithms, key sizes, modes, or TLS cipher suites.
- Moving keys from software to HSM or vice versa.
- Altering backup, restore, HA, or DR architectures.

Change records should reference affected module certificates, security policies, and environment components. If a change falls outside the validated operational environment, verify with the vendor or compliance program before asserting continued compliance.

## 31. FIPS Mode Deployment Checklist

- [ ] Identify applicable standards and compliance mandates.
- [ ] Select a cryptographic module with appropriate validation.
- [ ] Match certificate number, version, firmware, and operational environment.
- [ ] Read the security policy and confirm approved mode.
- [ ] Map the cryptographic boundary and execution path of every service.
- [ ] Install exact JCA/JCE/JSSE/PKCS#11 providers.
- [ ] Pin providers for sensitive services.
- [ ] Verify DRBG, entropy sources, self-tests, and reseed settings.
- [ ] Verify algorithms, key sizes, parameters, and service indicators.
- [ ] Protect keys inside boundary; prefer non-exportable when policy requires.
- [ ] Verify KeyStore, wrapping, backup, and restore semantics.
- [ ] Verify TLS/JSSE, trust stores, hostnames, and revocation.
- [ ] Enforce role separation, dual control, and auditing.
- [ ] Eliminate silent fallbacks to non-approved providers.
- [ ] Test negative cases, outages, self-test failures, and failovers.
- [ ] Retain validation evidence and approved configurations.
- [ ] Re-evaluate whenever JDK, providers, HSMs, or environments change.

## 32. Self-Check Questions

**1. What does FIPS 140 evaluate?**

It evaluates a cryptographic module across boundary, services, key management, self-tests, roles, and security requirements, not merely algorithm names.

**2. Does an algorithm appearing in a FIPS publication validate every implementation of it?**

No. The specific implementation must reside inside a validated cryptographic module.

**3. Is FIPS mode a standard JVM boolean?**

No. It depends on module, provider, approved mode, configuration, and execution path of cryptographic operations.

**4. What does approved mode mean?**

It is the module state providing services permitted under the module's security policy and validation.

**5. Why inspect the cryptographic boundary?**

To verify whether keys, entropy, algorithms, and operations truly remain inside the protected/evaluated scope.

**6. Is selecting a provider explicitly enough to prove FIPS compliance?**

No. You must also verify module certificate, version, environment, approved mode, and service indicators.

**7. Does `getInstanceStrong()` equate to FIPS approved?**

No. Strong reflects a Java runtime security property, not a validation certificate.

**8. Does `crypto.policy=unlimited` enable FIPS mode?**

No. It adjusts JCE cryptographic strength limits and does not prove module validation.

**9. Why inspect JSSE?**

Because TLS may use a separate provider; a FIPS `Cipher` does not guarantee TLS handshakes traverse an approved module.

**10. Is a FIPS-certified HSM enough on its own?**

No. You must run the exact model/firmware/mode/environment and ensure the application actually invokes the HSM per security policy.

**11. Can an AES service be rejected in approved mode?**

Yes. Key size, mode, nonce, tag, or parameters can violate policy even though the algorithm is AES.

**12. Why avoid falling back to the default provider when an HSM fails?**

The default provider may sit outside the boundary or lack validation; silent fallback breaks compliance controls.

**13. Is KeyStore type PKCS12 automatically FIPS compliant?**

No. Check provider, key protection, wrapping, and boundaries for storage/read operations.

**14. What do non-exportable keys provide?**

They restrict raw keys from leaving the HSM/module, lowering the risk of key material exposure outside the boundary.

**15. How should self-test failures be handled?**

Halt or restrict cryptographic services per policy, preserve audit logs, and follow runbooks; never ignore failures or switch to weak providers.

**16. Does a validated module guarantee the application never calls weak algorithms?**

No. Applications may invoke other providers; control provider selection and test all service paths.

**17. Must compliance be re-evaluated when upgrading JDK/providers?**

Yes. Versions and operational environments can shift outside the validated scope.

**18. Does FIPS validation replace PKI validation?**

No. Certificate paths, hostnames, revocation, and trust policies must still be checked independently.

**19. What should audits record upon key generation?**

Key ID/version, algorithm, provider/module, actor, approval, operation ID, and timestamp; never store raw keys or seeds.

**20. When can a system claim to meet FIPS requirements?**

When modules, versions, environments, approved modes, services, and system configs are verified against applicable compliance requirements with audit evidence.

## 33. Conclusion

FIPS mode in Java results from using the exact validated cryptographic module, exact version and environment, exact approved mode, and services/parameters permitted by security policy. JCA/JCE providers route cryptographic operations, yet selecting a provider does not create validation or guarantee the entire JVM sits inside a cryptographic boundary.

A robust deployment verifies module certificates, providers, SecureRandom/DRBG, key generation, Cipher, TLS/JSSE, KeyStore/HSM, access control, self-tests, backups, rotation, and audits. When providers or modules become unavailable, systems must handle errors per approved policy rather than silently downgrading. FIPS validation is an attribute sustained through continuous configuration and operations, not a one-time application checkbox.
