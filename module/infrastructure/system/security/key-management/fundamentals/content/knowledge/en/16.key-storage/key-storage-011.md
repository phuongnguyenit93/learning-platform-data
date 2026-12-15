# Never Store Keys in Source Code

## 1. Principle: Source Code Is Not a Vault for Secret Key Material

**Never store keys in source code** means **never embedding secret key material into source code, committed configurations, resources bundled inside applications, or distributed artifacts**. An application should never depend on "nobody reading the source code" to keep AES keys, HMAC secrets, private signing keys, DEKs, KEKs, or cryptographic seeds safe.

For example, if a Java application contains:

```java
// ANTI-PATTERN - the string below is a placeholder only, not a real key.
private static final String AES_KEY_BASE64 = "<embedded-secret-key>";
```

then anyone able to read the repository, compiled class files, artifact copies, container images, or a suitable config dump can extract the secret. Even when a repository is private, developer privileges, CI robots, backups, mirrors, and handoffs often expand the circle of code readers well beyond authorized key custodians.

An exposed private or symmetric key can compromise **previously encrypted data**, not only requests processed after exposure. Deleting a line of code and shipping a new build **does not revoke** already-copied material.

This lesson belongs to the **Key storage** chapter of the `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS` module. The module covers the key lifecycle from **generation, provisioning, storage, usage, and rotation to revocation and destruction**, connecting symmetric/asymmetric cryptography, digital signatures, **KMS/HSM**, envelope encryption, IAM, and auditing. Not hardcoding keys is a foundational input control enabling all of these protections to work.

### Learning Objectives

After this lesson, you will be able to:

1. Identify which **secret key material** must never appear in source—even encoded, split, compressed, or encrypted under another hardcoded password.
2. Distinguish **public keys, certificates, and key IDs/aliases** from **private keys, DEKs, KEKs, HMAC secrets, and seeds**.
3. Explain why **Git history, CI/CD logs, container images, mobile binaries, Java bytecode, and backups** leak secrets even after current files are cleaned.
4. Select **KMS/HSM, secret managers, encrypted keystores, or managed identities** according to the threat model.
5. Use **workload identity and IAM** to eliminate distributing raw keys to applications.
6. Design **DEK–KEK envelope encryption** so high-impact keys stay out of code.
7. Build a Java 17 example using a **`KeyProvider` abstraction**, generating demo keys via CSPRNG and describing production KMS integration.
8. Configure **secret scanning** in IDEs, pre-commit hooks, CI, and repositories, while understanding each tool's limits.
9. Write an **incident response** runbook for keys exposed via Git, artifacts, logs, or user devices.
10. Verify rotation, revocation, backup/DR, auditing, and key destruction without creating extra secret copies.

## 2. Which Values Count as Secret Keys?

Do not treat `key` as merely a variable named `KEY`. Many kinds of cryptographic material and capabilities require protection.

| Value | Secret? | Impact If Exposed or Modified |
| --- | --- | --- |
| **AES symmetric key / DEK** | **Yes** | Decrypts related ciphertexts; can forge ciphertexts if authentication design is flawed or attackers misuse keys |
| **KEK / master wrapping key** | **Yes** | Can unwrap many DEKs; wide blast radius |
| **Private signing key** (Ed25519, ECDSA, RSA-PSS) | **Yes** | Forges signatures on messages, tokens, releases, or documents |
| **HMAC/MAC shared secret** | **Yes** | Generates valid MACs; verifiers knowing raw secrets can generally create tags |
| **Private KEM/decapsulation key** | **Yes** | Decapsulates shared secrets in corresponding protocols |
| **DRBG seed / RNG secret state** | **Yes or sensitive** | Can compromise derived keys/tokens; scope depends on source and design |
| **Password pepper** | **Yes** | Undermines protection of password verifiers |
| **Private TLS certificate key** | **Yes** | Impersonates endpoints/signatures per protocol and trust |
| **Opaque session/reset/API token** | **Yes while valid** | Grants access or impersonation when used as a bearer capability |
| **Public verification key** | Usually **no** | Non-secret, yet mapping/trust must prevent substitution |
| **Public X.509 certificate** | Usually **no** | Publishable; must verify source, validity, chain, and revocation |
| **Key ID, alias, version, KMS ARN/reference** | Usually **no** | Safe in config, yet does not grant access; may still expose topology |
| **Nonce/IV, password salt, AEAD tag** | Usually **no** | Requires correctness/integrity/uniqueness per protocol; not treated as keys |

**Deciding criterion:** whether the value grants a **secret capability**. A password, seed, raw key, or credential—even named `configToken` or `salt2`—must be managed as a secret whenever its nature is secret.

### 2.1. Can Public Keys Reside in Code?

A **public key** or certificate pin may be embedded in an application when the protocol requires a **stable trust anchor/pin** paired with processes for updates, verification, rotation, expiry, and provenance control.

However:

- Public keys **need not be secret**, yet **arbitrary attacker-swapped public keys must never be trusted**.
- Changing a trust anchor/pin may require app updates; that is a lifecycle issue, not a secret leak.
- Never place the **private key** beside the public key in the same package.
- For JWTs, verifiers need only **trusted public verification keys/JWKS**, never the private signing key.
- In KEM systems, senders hold only public encapsulation keys; private decapsulation keys reside solely at recipients.

Thus, the rule is not "forbid every string containing the word key," but **keep secrets out of source/binaries and protect the authenticity of critical public data**.

### 2.2. Key References Differ from Key Material

A safer configuration example holds a **reference to a managed resource**, with zero raw secrets:

```yaml
crypto:
  environment: production
  kekReference: "billing/prod/invoice-kek"
  defaultKeyVersionPolicy: "current-approved"
  contentAlgorithm: "AES-256-GCM"
  aadSchemaVersion: 2
```

This is **metadata**, not an AES key. The app still needs authenticated workload identity, KMS IAM permissions for the exact key/operation, and business authorization. Knowing `kekReference` **never confers `Decrypt` permission**.

## 3. Why Are Hardcoded Keys Dangerous Even in Private Repositories?

The propagation path of a committed secret reaches far wider than its author expects.

```mermaid
flowchart TD
    A["Developer puts secret in source"] --> G["Git commit/history"]
    G --> C["Clones, forks, mirrors, backups"]
    G --> CI["CI/CD builds & caches"]
    CI --> AR["JAR/WAR, container images, mobile binaries"]
    AR --> SV["Servers, devices, third-party analysis"]
    G --> PR["Pull requests, code search, reviews"]
    CI --> LG["Logs, diagnostics, artifacts"]
    C --> EX["Users beyond key custodians"]
    AR --> EX
    PR --> EX
    LG --> EX
```

Even after deleting the secret from the main branch, copies can persist in:

- **Git history** and prior clones.
- **Pull request diffs**, review notifications, commit emails, issue trackers.
- **CI/CD caches**, build logs, uploaded artifacts, container image layers.
- **Java `.class` bytecode**, constant pools, resource files packed inside JARs.
- **Container registries**, older image tags, deployment rollbacks.
- **Backups/snapshots** of developer workstations, build runners, servers.
- **Crash dumps, heap dumps, telemetry, error reports** after apps load keys.
- **Mobile/desktop binaries** on user devices; anyone controlling the endpoint can inspect the app.

**A private repository is access control for source code, not a key vault.** Anyone permitted to review code does not automatically require production KEKs or private signing keys.

### 3.1. Hardcoded Values Leak via Java Bytecode

Java `static final String` literals live inside class-file constant pools. Obfuscation raises analysis effort yet **never creates a trustworthy security boundary** for secrets the app itself must decode/use.

Clever variants are equally unsafe:

```java
// ANTI-PATTERN - values are placeholders for illustration only.
String keyText = "<secret-part-A>" + "<secret-part-B>";

byte[] keyBytes = java.util.Base64.getDecoder()
        .decode("<secret-key-base64>");

String password = new StringBuilder()
        .append("<embedded-password>")
        .toString();
```

Whether splitting strings, encoding in Base64 or hex, shuffling byte order, or XORing against a constant, **if the software has everything needed to reconstruct the key**, analysts of that software can generally reconstruct it too.

### 3.2. "Removed Key from Current Source" Is Not Remediation

A commit removing a literal **stops future release leaks**, yet never invalidates already-exposed keys. Once committed, assume a secret **may have been accessed and copied** through irrevocable history and distributions.

Proper remediation requires **rotating or revoking the secret**, updating consumers, assessing historical data, and handling copies. Rewriting Git history narrows future exposure—it **never replaces key rotation**.

## 4. Anti-Patterns to Spot in Code and Configuration

### 4.1. Embedding Raw Symmetric Keys in Java

```java
// WRONG: Illustrative placeholder only; never place real secrets in tutorials.
private static final String SECRET_AES_KEY =
        "<real-aes-key-would-be-hardcoded-here>";
```

Risk: reading source/JAR exposes the AES key; lacks owners, automatic versioning/rotation, and operation limits. Sharing one key across all tenants widens impact even further.

### 4.2. Embedding Private Signing Keys in Resources

```text
src/main/resources/
  application.yml
  jwt-private-key.pem   # ANTI-PATTERN
  production-secrets.json
```

A `.pem` or keystore placed on the classpath gets bundled into JARs/WARs/images. If it is a production private key, every consumer of the artifact can extract the material even when the repo is private.

Never confuse `public-cert.pem` with `private-key.pem`; **public certificates** are not private signing keys.

### 4.3. Putting Base64 Keys in YAML or Properties

```yaml
# WRONG - illustrative example only; contains no real secrets.
crypto:
  aesKey: "<base64-encoded-secret>"
  keystorePassword: "<password-copied-from-local-machine>"
  privateKey: "<pem-private-key-as-string>"
```

Base64, hex, and URL encoding are representations; **they do not encrypt contents**.

### 4.4. "Encrypting" Secrets Using a Key Also Stored in Source

Suppose an app stores KEK ciphertext alongside the **password/unwrapping key** in the binary. Anyone reading the artifact gets both ciphertext and unwrapping logic, so this **creates no independent trust boundary**.

Placing the second key in an environment variable managed by the same admins and pipeline improves distribution slightly, yet you must evaluate **who holds read permissions and can obtain both**. Sound design requires a **root of trust/secret delivery** outside source/artifact distribution paths.

### 4.5. Deriving Keys from Predictable Values in Source

```java
// WRONG for cryptographic keys:
byte[] seed = "invoice-prod-fixed-seed"
        .getBytes(java.nio.charset.StandardCharsets.UTF_8);

// Never use fixed/predictable seeds to create DEKs/KEKs.
```

Programmatic seeds only alter formatting without adding entropy. The hash of a constant remains a predictable constant.

**Key generation must use an approved CSPRNG/KMS/HSM**, never homemade seeds from timestamps, hostnames, configs, or low-entropy passwords.

### 4.6. Committing `.env` Files or Keys in Test Fixtures

```text
.env.production         # secret file must never be committed
src/test/resources/real-service-account.json
local-backup/keystore.p12
terraform.tfstate       # may contain secret material per resource/provider
```

`.env` files provide safety only when **never committed, broadly distributed, or packaged in artifacts**, while host, CI/CD, and secret-delivery permissions remain restricted. `.gitignore` does not remove files already tracked by Git from history.

**Test keys** may sit in public fixtures only when guaranteed to be dummy samples unused in real systems. Never copy production keys "just to test conveniently," and never assume strings under `src/test` are automatically harmless.

## 5. Alternative Storage Mechanisms: Choose by Capability and Scope

No single storage option fits every key. Select based on **sensitivity, usage privileges, export restrictions, backups, latency, and compliance**.

| Storage / Usage Mechanism | Benefits | Limitations / Risks | Best-Fit Purpose |
| --- | --- | --- | --- |
| **KMS managed key** | KEK/master keys governed by resource ID, IAM, auditing, rotation | `Decrypt`/`Sign` grants can be abused; provider/API limits | KEKs, wrapping, certain signing keys |
| **HSM / HSM cluster** | Keeps private material non-exportable with hardware boundary and quorum | Operations, backup/HA, firmware/PKCS#11, key ceremonies | Root, CA, high-value signing/KEKs |
| **Secret manager** | Secret versions, IAM, auditing, workload-scoped delivery | Apps often receive **raw secrets**; still must guard memory/logs | API secrets, webhook HMACs, keystore passwords |
| **Encrypted keystore** | Password-protected files, JCA/PKCS12 integration | Files can be copied; passwords/ACLs/process memory are weak points | Specialized workloads, local/dev |
| **OS/platform keystore** | OS access integration or hardware-backed keystore per platform | Varies by OS/device; complicates migration/backups | Device-bound/application keys |
| **Workload identity + KMS API** | Eliminates static cloud tokens; scoped by service | Misconfigured IAM still permits capability abuse | Production services using KEKs or private signing keys |
| **Secrets mounted as protected files** | Eliminates hardcoding; can restrict file permissions | Volumes, ACLs, agents, backups/rotation need monitoring | Runtimes requiring raw secrets by contract |
| **Environment variables** | Separates source from artifacts when injected cleanly | Leaks via debug/process/env dumps, child processes, CI logs | Only when evaluated suitable with compensating controls |

### 5.1. Difference Between "Not in Source" and "Hidden from the App"

Two protection tiers:

- **Tier 1 — Externalize secrets:** the app fetches raw keys from a secret manager or protected file. Secrets **leave source code**, yet exist in process memory and can be copied if the process is compromised.
- **Tier 2 — Keep master/private keys non-exportable:** the app uses only **KMS/HSM key references + cryptographic APIs**. High-impact key material never leaves via raw-byte APIs. Still, attackers holding `Sign`/`Decrypt` rights can abuse APIs.

Match protection to your security goal; never claim an ordinary secret manager equals an HSM.

### 5.2. Can Key IDs Live in Code?

**Yes**, because key IDs/resource references are typically **non-secret**. Still, configure them **per environment** under change control and policy reviews to prevent pointing at the wrong production key, version, or tenant.

Every call must enforce **authenticated workload identity** and **IAM**—never assume hiding a key ID string stops unauthorized KMS invocations.

### 5.3. A File Outside Git Is Not Automatically Safe

A secret file mounted with overly broad permissions (`world-readable`), baked into container images, captured in snapshots, or uploaded in CI artifacts still leaks. Protect the **file's entire lifecycle**: creation, injection, reads, rotation, backups, logging, and deletion.

## 6. Recommended Design: Workload Identity → KMS/HSM

For high-impact keys such as **KEKs** or **private signing keys**, the recommended architecture uses **workload identity** to call a key management service rather than putting raw keys in source.

```mermaid
sequenceDiagram
    participant C as Business service
    participant I as Identity provider
    participant K as KMS/HSM
    participant D as Data storage
    C->>I: Authenticate workload / short-lived credential
    I-->>C: Authorized identity (not raw KEK)
    C->>K: Request Wrap/Sign/Decrypt with key reference
    K->>K: IAM + key policy + key state checks
    K-->>C: Cryptographic result (per API contract)
    C->>D: Save ciphertext/wrapped DEK or signature
```

Design requirements:

1. **Dedicated workload identity** per service and environment; avoid broad shared accounts.
2. **Least privilege** by key resource, operation, tenant/context, and duration.
3. **Explicit key purpose**: `Encrypt`/`Decrypt` differs from `Sign`/`Verify`, `Wrap`/`Unwrap`, `GenerateMac`/`VerifyMac`, or `Decapsulate`.
4. **Policy-compliant key type/algorithm**: never reuse identical material arbitrarily across AES and HMAC.
5. **Auditing** across KMS and app/broker without logging plaintext/private keys.
6. **Rotation/legacy versions** coordinated across consumers and ciphertext history.
7. **Retries/timeouts/availability** without falling back to hardcoded keys when KMS is unavailable.
8. **Business authorization** before decryption or returning data; KMS IAM never replaces object permissions.

### 6.1. When KMS Returns a Plaintext DEK

KMS APIs like **`GenerateDataKey`** return a **temporary plaintext DEK** plus an encrypted/wrapped DEK; this is a valid envelope-encryption design when properly protected.

Critical invariants:

- **The KEK remains inside KMS/HSM** per provider contract.
- Plaintext DEKs live only long enough to encrypt/decrypt and **never enter source, logs, metrics, or durable plaintext storage**.
- Persistent storage holds only **ciphertext, wrapped DEKs, and formatted/protected metadata**.
- Memory controls, bounds, logging hygiene, and process isolation are enforced.

**A non-exportable KEK does not mean plaintext DEKs never enter the application.** Describe material paths accurately.

## 7. Envelope Encryption Eliminates Hardcoding KEKs

A familiar pattern:

```mermaid
flowchart LR
    P["Invoice data"] --> E["AES-GCM encrypt with DEK"]
    R["CSPRNG/KMS generates DEK"] --> E
    K["Non-exportable KEK in KMS/HSM"] --> W["Wrap/Encrypt DEK"]
    R --> W
    E --> C["Ciphertext + nonce + tag"]
    W --> D["Wrapped DEK + KEK key ID/version"]
    C --> S["Storage/backup"]
    D --> S
    IAM["IAM + workload identity"] -.-> K
```

**DEK** is the secret encrypting payloads; **KEK** protects DEKs. Instead of embedding `byte[] MASTER_KEY` in code, services store a **KEK reference** and let KMS/HSM perform authorized wrapping/unwrapping.

### 7.1. Components to Record in the Envelope

Illustrative JSON schema (values inside `<...>` are placeholders only):

```json
{
  "formatVersion": 2,
  "contentCipher": "AES-256-GCM",
  "keyReference": "billing/prod/invoice-kek",
  "keyVersion": "v5",
  "wrappedDek": "<base64url-wrapped-dek>",
  "nonce": "<base64url-96-bit-nonce>",
  "ciphertextAndTag": "<base64url-ciphertext-tag>",
  "aadSchemaVersion": 1,
  "tenantId": "tenant-01",
  "objectId": "invoice-42"
}
```

Real envelopes must bind **tenant, object, key ID/version, algorithm, and format version** via properly designed AAD and/or wrapping contexts. Never let clients swap `keyReference` to decrypt another tenant's data.

### 7.2. Nonces Are Not Secrets, Yet AES-GCM Forbids Reuse

AES-GCM typically uses a 96-bit nonce. Nonces sit publicly alongside ciphertexts, yet **never reuse a nonce with the same AES-GCM key**. Random nonces carry collision probabilities; high-volume systems need explicit uniqueness strategies and usage bounds.

Moving KEK storage to KMS will not rescue a system generating fixed GCM nonces or dropping authentication tags.

### 7.3. Rotation Differs from Rewrapping and Re-encryption

- **Rotate KEK:** new key version wraps DEKs for new data.
- **Rewrap DEK:** re-wraps an existing DEK from KEK v4 to v5 **without changing the DEK itself**.
- **Re-encrypt with new DEK:** re-encrypts payloads when DEKs are exposed/weak or policy requires.
- **Retire old KEK:** stops new wraps while optionally retaining `Unwrap` for historical data/backups.
- **Destroy KEK:** only when no required dependencies remain and provider approval/evidence exists.

An exposed DEK does not become secret again by rewrapping it under a new KEK.

## 8. Java 17: Decoupling Application Code from Key Sources

The key pattern is having applications **depend on a key-provisioning/cryptographic capability interface**, keeping literal keys and ad hoc secret-loading code out of business logic.

A production application separates:

- **Business service:** handles requests/responses and data authorization; knows no raw KEKs.
- **Crypto adapter:** maps operations to KMS/HSM under trusted policy.
- **Key registry/config:** holds key IDs/versions, purposes, algorithms, regions; **no raw keys**.
- **IAM:** workload identities authorized for exact APIs.
- **Auditing:** actor/key-version events without logging secrets.

### 8.1. Standalone Java 17 Demo: Keys Generated Only at Runtime

This demo creates an **ephemeral AES-256 DEK** using `KeyGenerator` and `SecureRandom`. **No raw AES key is hardcoded.** It illustrates AES-GCM with AAD, tamper checks, and a `KeyProvider` decoupling key acquisition from business code.

This demo **is not a KMS integration**: the key lives strictly in one process and **must never encrypt data intended to survive restarts**. Production swaps the provider for a KMS/HSM or protected key-delivery mechanism with proper versioning and backups.

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class NoHardcodedKeyDemo {
    private static final SecureRandom RNG = new SecureRandom();
    private static final int GCM_TAG_BITS = 128;
    private static final int NONCE_BYTES = 12;

    interface KeyProvider {
        SecretKey currentDemoKey() throws Exception;
    }

    static final class EphemeralDemoKeyProvider implements KeyProvider {
        private final SecretKey key;

        EphemeralDemoKeyProvider() throws Exception {
            KeyGenerator generator = KeyGenerator.getInstance("AES");
            generator.init(256, RNG);
            key = generator.generateKey();
        }

        public SecretKey currentDemoKey() {
            return key; // Generated by CSPRNG, NEVER from source.
        }
    }

    record Envelope(byte[] nonce, byte[] ciphertextAndTag) {}

    static Envelope encrypt(
        SecretKey key, byte[] plaintext, byte[] aad
    ) throws Exception {
        byte[] nonce = new byte[NONCE_BYTES];
        RNG.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
            Cipher.ENCRYPT_MODE,
            key,
            new GCMParameterSpec(GCM_TAG_BITS, nonce)
        );
        cipher.updateAAD(aad);
        return new Envelope(nonce, cipher.doFinal(plaintext));
    }

    static byte[] decrypt(
        SecretKey key, Envelope envelope, byte[] aad
    ) throws Exception {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
            Cipher.DECRYPT_MODE,
            key,
            new GCMParameterSpec(GCM_TAG_BITS, envelope.nonce())
        );
        cipher.updateAAD(aad);
        return cipher.doFinal(envelope.ciphertextAndTag());
    }

    public static void main(String[] args) throws Exception {
        KeyProvider keys = new EphemeralDemoKeyProvider();

        byte[] plaintext =
            "invoice=INV-42;amount=1000"
                .getBytes(StandardCharsets.UTF_8);
        byte[] aad =
            "tenant=tenant-01;object=INV-42;format=v1"
                .getBytes(StandardCharsets.UTF_8);

        Envelope envelope = encrypt(
            keys.currentDemoKey(), plaintext, aad
        );
        byte[] recovered = decrypt(
            keys.currentDemoKey(), envelope, aad
        );

        System.out.println(
            "Decrypt matches: "
            + MessageDigest.isEqual(plaintext, recovered)
        );

        byte[] tampered = envelope.ciphertextAndTag().clone();
        tampered[0] ^= 1;
        boolean rejected = false;
        try {
            decrypt(
                keys.currentDemoKey(),
                new Envelope(envelope.nonce().clone(), tampered),
                aad
            );
        } catch (AEADBadTagException expected) {
            rejected = true;
        }
        System.out.println("Tampering rejected: " + rejected);

        // Never print, encode, log, or persist raw keys here.
    }
}
```

Run with JDK 17+ and an AES-256-GCM provider:

```bash
javac NoHardcodedKeyDemo.java
java NoHardcodedKeyDemo
```

Expected output:

```text
Decrypt matches: true
Tampering rejected: true
```

### 8.2. Takeaways from the Demo

1. `KeyGenerator` creates keys from CSPRNG/provider entropy, **not from source literals**.
2. `KeyProvider` creates a **swappable boundary** for key storage/retrieval.
3. Business logic embeds no production key extractable from bytecode.
4. AES-GCM uses nonces, AAD, authentication tags, and tamper verification.
5. The demo key is process-ephemeral: **not durable**, unbacked, unable to decrypt across restarts.
6. Non-exportable KMS/HSM keys need not appear as byte-backed Java `SecretKey` instances; production providers may expose key handles, SDK calls, or provider-backed `Signature`/`Cipher`.
7. Random 96-bit nonces are illustrative only; production requires strategies/usage bounds guaranteeing nonce uniqueness.
8. The demo omits input size limits, object authorization, auditing, and key versioning—**never copy verbatim into production as a complete crypto framework**.

### 8.3. Never Pretend `System.getenv()` Completely Solves the Problem

Another anti-pattern is merely moving a literal key into an environment variable:

```java
// STILL A RAW KEY IN PROCESS; only changed delivery location.
String rawKey = System.getenv("APP_AES_KEY");
```

When injected securely, env vars **separate secrets from source**, yet still demand controls over who sets env vars, who reads deployment configs, process dumps, child processes, CI logs, rotation, and secret access. Never mistake an env var for "non-exportability."

For **high-value KEKs or signing keys**, keep private/master material in KMS/HSM and let apps use **workload identity + cryptographic APIs**.

## 9. Java/KMS Production: Hold Key References, Not Raw KEKs

Never take a pseudo-SDK snippet as a universal API across providers. Providers differ in **method names, key types, authorization, rotation, and response formats**.

Conceptual pseudocode:

```text
function encryptInvoice(authenticatedCaller, invoice):
    authorizeWrite(authenticatedCaller, invoice.tenant, invoice.id)

    keyRef = trustedRegistry.currentKekFor(invoice.tenant)
    requireApprovedKeyPurpose(keyRef, "invoice-dek-wrapping")

    // KMS/crypto provider enforces KEK custody and IAM:
    response = kms.generateDataKey(
        keyRef, authenticatedEncryptionContext(invoice)
    )

    dek = response.plaintextDekOrHandle  // May briefly expose DEK per API.
    wrappedDek = response.encryptedDek

    nonce = nextNonceUnderApprovedGcmPolicy(dek)
    ciphertext = aesGcmEncrypt(
        dek, invoice.contents, nonce,
        canonicalAad(invoice.tenant, invoice.id, keyRef)
    )
    safelyReleaseTemporaryDekWhereSupported(dek)

    storeEnvelope(
        ciphertext, nonce, wrappedDek,
        keyRef.id, keyRef.version, aadFormatVersion
    )
```

```text
function decryptInvoice(authenticatedCaller, envelope):
    authorizeRead(
        authenticatedCaller,
        envelope.tenant, envelope.objectId
    )

    keyRef = trustedRegistry.resolveExactVersion(
        envelope.keyId, envelope.keyVersion
    )
    requireKeyAllowedForRead(keyRef, authenticatedCaller)

    dek = kms.unwrapDataKey(
        keyRef, envelope.wrappedDek,
        authenticatedEncryptionContext(envelope)
    )
    plaintext = aesGcmDecryptAndVerify(
        dek, envelope.ciphertextAndTag, envelope.nonce,
        canonicalAad(envelope.tenant, envelope.objectId, keyRef)
    )
    safelyReleaseTemporaryDekWhereSupported(dek)
    return plaintext
```

**Production implementation requirements:**

- `trustedRegistry` must be governed by **trusted configuration sources**, never trusting client-supplied key IDs/tenants to bypass permissions.
- KMS IAM verifies **exact workload identity** and scope.
- Provider contracts determine whether `GenerateDataKey`, `Encrypt`/`Decrypt`, `Wrap`/`Unwrap`, or other APIs exist.
- AAD/encryption context must bind metadata with canonical encoding to prevent ambiguity.
- Data authorization is **independent** of KMS authorization.
- KMS responses may carry plaintext DEKs; enforce memory and logging safety.
- Support key versioning, rotation overlap, backup/DR, and auditing.

## 10. Workload Identity: Never Embed Cloud Credentials to Call KMS

Even when KEKs reside in KMS, hardcoding **cloud API keys or service-account JSON** to call KMS merely trades "leaked KEK" for "leaked credential holding permission to use the KEK."

Safer patterns:

- Use platform **workload identities / service identities** and **short-lived credentials** where supported.
- Separate principals by service, tenant/scope, region, and production/staging.
- Never place long-lived access keys in Git, Dockerfiles, plaintext Kubernetes manifests, or local test packages.
- Constrain `Encrypt`/`Decrypt`/`Wrap`/`Unwrap`/`Sign`/`VerifyMac`/`GenerateMac` strictly by purpose.
- Separate `CreateKey`, `SetKeyPolicy`, `ScheduleDeletion`, and audit administration.
- Audit key operations without logging plaintext/secrets.

### 10.1. Least Privilege by Operation

| Service / Principal | May Need | Should Not Have by Default |
| --- | --- | --- |
| `invoice-writer` | `Wrap`/`Encrypt` DEKs for target tenant | Decrypt whole archives, sign JWTs, destroy keys |
| `invoice-reader` | `Unwrap`/`Decrypt` authorized data | Edit key policies, decrypt other tenants |
| `auth-issuer` | `Sign` with specific private signing key | Export private keys, arbitrarily alter trusted JWKS |
| `api-gateway` | `Verify` with trusted public keys | Private `Sign` permission |
| `backup-restore` | Time-bounded approved `Unwrap`/`Decrypt` | Standing unaudited production access |
| `key-administrator` | Rotate/disable per workflow | Arbitrarily read raw DEKs or keystore passwords |
| `auditor` | `List`/`Describe` metadata and audits | `Decrypt`/`Sign`/`Destroy` |

**Never assume providers share identical operation names**; the table expresses business privileges. Map and test against real IAM verbs and key policies.

### 10.2. Non-Exportable Keys Can Still Be Abused

A compromised service holding `Sign` can mint signatures through the HSM without ever exporting the private key. Likewise, `Decrypt` returns DEKs/plaintext per API, exposing data if app authorization is weak.

Keeping secrets out of source is **one defense layer**—it never replaces privilege separation, rate limits, signed-content policies, object authorization, and anomaly monitoring.

## 11. Secret Managers, Environment Variables, and Mounted Files

When an application **must consume raw secrets** (e.g., a partner-compatible webhook HMAC secret), use a secret manager or secure runtime injection instead of hardcoding.

### 11.1. Fetching Secrets at Runtime

Conceptual flow:

```mermaid
sequenceDiagram
    participant A as Application
    participant I as Workload identity
    participant S as Secret manager
    A->>I: Authenticate workload
    I-->>A: Authenticated identity
    A->>S: Read approved secret version
    S-->>A: Secret bytes via protected channel
    A->>A: Use secret, limit lifetime, no logging
```

Key points:

- **Secret IDs/references** may sit in configs, while **secret values never live in code**.
- Secret managers require IAM, TLS/transport protection, auditing, and rotation policies.
- If apps cache secrets, govern **lifetimes, eviction, version updates, and stale-value handling**.
- When rotating HMAC keys, senders and receivers require a **bounded overlap window** and explicit version checks.
- Fetching from a secret manager does not stop raw bytes from **entering process memory**.

### 11.2. Are Environment Variables Truly "Secure"?

Runtimes can inject secrets via env vars, yet **env values** frequently appear in:

- Debugging output, error reports, diagnostics, or CI configs.
- Child processes and OS process inspection where permissions allow.
- `container inspect` or misconfigured deployment tooling.
- Startup logs dumping the full environment.

Never treat env vars as a vault. If used, protect **injection sources, runner/host access, logging, and rotation**. For highly sensitive secrets, consider **protected file/IPC/identity-based APIs** with tighter boundaries.

### 11.3. Kubernetes Secrets Do Not Replace Threat Modeling

A Kubernetes `Secret` distributes data via cluster APIs. Keeping it **out of Git** helps, yet you must evaluate **control-plane/etcd encryption at rest**, RBAC, etcd backups, pod/service-account access, mount permissions, and runtime exposure.

Committing a manifest with raw secret values still puts secrets into source control despite the resource being named `Secret`. Use vetted **external secrets / secret controllers** and workload identities where suitable; never assume clusters enable all protections by default.

### 11.4. Java Heap and Key Bytes

- Avoid putting secrets in `String` when `byte[]`/`char[]` or key handles work with the API.
- Never log `SecretKey.getEncoded()`, HMAC keys, passwords, or JWT private material.
- Never serialize secrets casually into caches, sessions, or exceptions.
- Clear app-owned byte arrays when finished, remembering **`Arrays.fill` does not prove every copy in JVM/native/provider memory was zeroized**.
- Restrict production heap dumps, debuggers, crash reports, profilers, and operator access.
- Keep secrets out of tracing attributes, monitoring labels, and analytics events.

## 12. Secret Scanning: Catching Keys Before Commit and After Release

Sound defense layers **multiple stages** of secret detection:

```mermaid
flowchart LR
    D["Developer/IDE"] --> P["Pre-commit scan"]
    P --> PR["PR / CI secret scan"]
    PR --> G["Protected branch & review"]
    G --> AR["Build artifact/image scan"]
    AR --> DEP["Runtime/telemetry controls"]
    H["Repository history, forks, old artifacts"] --> IR["Leak triage/rotation"]
    PR --> IR
    DEP --> IR
```

### 12.1. Where to Scan

- Java source, Kotlin, YAML, properties, JSON, shell scripts.
- `.env` and secret files accidentally tracked by Git.
- PEM/PKCS#8 private key headers, keystores, and service-account JSONs.
- CI workflows, deployment manifests, Helm values, IaC source, and state artifacts.
- Test fixtures; copying real keys into `src/test` is a frequent mistake.
- Git commit history, release tags, branches, and accessible forks/mirrors.
- JAR/WAR archives, container image layers, mobile binaries, build logs, and backup artifacts.

**Not every key-like string is a real secret**, so scanners need triage workflows for false positives. Conversely, scanners miss secrets that are split, custom-encoded, whitespace-padded, obfuscated, or packed inside binaries.

### 12.2. Quick Checks in Git

These commands illustrate **manual inspection** only; they **do not replace dedicated secret scanners** and must never print or spread real secrets into public logs.

```bash
# List files currently tracked by Git.
git ls-files

# Locate variable names warranting review
# (matches do not prove every hit is a real secret).
git grep -n -I -E 'private.?key|secret.?key|keystore.?password|api.?token'

# Inspect commit history of a known file.
git log --oneline -- path/to/application.yml
```

If a raw key is found, **never paste the raw value** into issues, emails, chats, or tickets. Record only **secret type, safe key ID/fingerprint, location, and commit reference**, routed to authorized owners.

Use scanners combining **patterns + entropy heuristics + provider-specific validation** at pre-commit and CI, while restricting access to scanner outputs since scanners view the very secrets being protected.

### 12.3. CI Blocking Rules

A policy can enforce:

1. **Fail builds** whenever new private keys or production secrets appear untriaged.
2. Scan full source and **distributed artifacts**, not just PR diffs.
3. Require allowlist entries with **owner, reason, and expiry**—forbid broad regex ignores.
4. Never echo scanned raw secrets to console logs, Slack, or issue bots.
5. Classify test dummies, public keys, certificates, and false positives cleanly.
6. Track **secrets previously seen in history** and their rotation status.
7. Never hardcode scanner tokens in source or grant scanners excessive permissions.

### 12.4. `.gitignore` Is Necessary Yet Insufficient

Example ignores for local files:

```gitignore
.env
.env.*
*.p12
*.pfx
*.key
local-secrets/
!example.env
```

Patterns may need valid exceptions (e.g., `public.key`) tailored per repo. **`.gitignore` affects only untracked files**—it never erases already-committed secrets, stops `git add -f`, or catches strings inside other files.

`example.env` must contain **variable names and non-real placeholders only**. Never commit production credentials into an example file assuming the word `example` makes it safe.

## 13. If a Key Was Committed: Treat It as a Potential Incident

When raw secrets surface in source or Git history, **prioritize cutting off abuse first**, then clean up copies. Never spend hours rewriting Git history while an exposed key/token remains active.

### 13.1. Prioritized Runbook

1. **Rapid confirmation:** real key or dummy fixture? Which environment, and is it active? Never copy raw bytes elsewhere to ask.
2. **Classify the secret:** DEK, KEK, HMAC, private signing key, API token, cloud credential, or seed? Each revokes differently.
3. **Restrict access and contain:** lock down compromised principals and block artifact/image downloads where feasible without causing abrupt data loss.
4. **Preserve evidence:** file/commit location, introduction time, read permissions, access logs, related images/tags; protect chain of custody.
5. **Mint new material/credentials** via policy-approved CSPRNG/KMS/HSM with least-privilege IAM.
6. **Roll out consumer migration:** switch apps and partners to new keys/tokens; maintain historical read/verify compatibility where needed.
7. **Revoke/distrust/rotate** old keys per type and scope; do not delete decryption material immediately if retention requires it.
8. **Assess impacted data:** ciphertexts, tokens, signatures, wrapped DEKs, backups, and potentially exfiltrated plaintext.
9. **Purge secrets from source/artifacts/history** per approved process—covering mirrors/forks/backups where feasible without destroying forensic evidence.
10. **Verify remediation:** scanners pass, old credentials fail in target scopes, IAM reviewed, audits clear of anomalies.
11. **Postmortem:** root cause, exposure window, impact, preventive controls, and remediation owners.

A key committed to a public repository must be assumed **externally read**, without waiting for proof of theft. For private repos, still audit **read permissions and copies** rather than assuming zero exposure.

### 13.2. Rewriting Git History: Helpful Yet Insufficient

History cleanup via approved tools and repo-owner coordination may be required. Rewriting history:

- Alters commit hashes, impacting branches, PRs, forks, and clones.
- Cannot revoke already-downloaded copies.
- Can break audit links; preserve evidence securely beforehand.
- Requires notifying teams, purging caches/artifacts, rotating keys, and re-verifying.
- Never replaces **credential revocation, key rotation, or re-encryption**.

**Never run destructive history-rewrite commands on production repositories without an approved, verified plan.**

### 13.3. Distinguish Key Rotation from Compromised Access Credentials

If a **cloud access token** was committed, start by revoking the token and auditing IAM/operations. If **raw KEK bytes** were committed, migrate wrapped DEKs and assess data decryptability. If a **private signing key** was committed, update verifier trust in addition to generating a new key.

Each asset demands its own runbook; `git rm` or changing a password never solves every secret type uniformly.

## 14. Handling Compromises Across Different Key Types

| Exposed Material | What Adversaries Can Do | Primary Remediation |
| --- | --- | --- |
| **AES DEK** | Decrypt DEK-encrypted data given ciphertexts; forge tags/ciphertexts under key | Re-encrypt with fresh DEK as needed; review copies/backups and accessed data |
| **KEK** | Unwrap many DEKs given wrapped DEKs and context | Contain, rotate KEK, evaluate rewrap/re-encryption, blast radius, and key copies |
| **Private signing key** | Forge signatures verifiers may accept | Generate new key, switch signers, revoke/distrust old key per protocol, update verifiers/JWKS/certs |
| **HMAC shared secret** | Forge tags and spoof/alter messages per threat model | Rotate shared secret, update producers/verifiers, enforce bounded version overlap |
| **Private decapsulation key** | Decapsulate shared secrets from matching ciphertexts | Rotate/migrate KEM and envelopes; evaluate archival ciphertexts and trust |
| **Cloud credential with KMS grants** | Invoke `Encrypt`/`Decrypt`/`Sign` per granted rights | Revoke credential, audit operation logs, tighten IAM, assess key impact |
| **Password/pepper** | Facilitates offline attacks on password verifiers | Plan verifier scheme rotation/migration, protect accounts, monitor abuse |
| **Public verification key** | Public key itself is normally non-secret | Verify **authenticity/trust binding**; exposure alone does not force private-key rotation |

### 14.1. An Exposed DEK Is Not "Cured" by a New KEK

**Rewrapping** re-encrypts a DEK under a new KEK. If adversaries already possess the raw DEK, they can still decrypt previously captured ciphertexts. Restoring future confidentiality requires a **new DEK and data re-encryption**, alongside assessing already-exposed data.

### 14.2. Destroying a Private Signing Key Does Not Invalidate Old Signatures

An exposed private signing key lets attackers mint forged signatures. After destroying the key in KMS, the old **public key** still validates signatures created with that private key. Update **issuers/JWKS/certificate trust/revocation**, token lifetimes, caches, and verifiers.

### 14.3. HMAC Has No Secret-Independent Verifier

If a webhook consumer holds the raw HMAC secret, it **can generate MACs**. Never document "verifier has verify-only capability" unless using KMS/HSM APIs that separate permissions **without exporting key bytes** while provider/IAM enforce that split.

## 15. Layered Controls: Git, CI/CD, Containers, and Client Apps

### 15.1. Repositories and Code Review

- Prohibit committing raw production keys, service credentials, and unmanaged keystores.
- Review changes to IAM, KMS resource IDs, cryptographic algorithms, and secret delivery.
- Run secret scanners pre-commit and in PR/CI pipelines.
- Assign owners to triage false positives and trigger rotation on real leaks.
- Scan history, branches, and release tags within authorized scope.

### 15.2. CI/CD Runners

Secrets injected into CI can leak via `set -x`, verbose logs, test failures, or untrusted scripts. Enforce:

- Least-privilege short-lived identities/tokens.
- Separation of production deployment secrets from untrusted PR builds.
- Never handing signing private keys directly to pipelines when HSM signing services apply.
- Restrictions on artifacts, caches, logs, and download rights.
- Distinction between **runtime-only secret injection** and baking secrets into image layers.

### 15.3. Container Images and Dockerfiles

**Anti-pattern:** putting a secret into `ARG`, `ENV`, or `COPY`, building image layers, and pushing to a registry. Deleting the file in a subsequent layer leaves secret bytes intact inside prior image layers/history depending on build pipelines.

Use **runtime identities + KMS/secret managers**, or vetted build-secret mounts when build-time secrets are truly unavoidable. Never ship production private keys inside container images.

### 15.4. Mobile / Desktop Applications

Any secret **shared across all clients** inside a mobile/desktop binary must be considered **extractable** by anyone controlling a device via binary analysis, instrumentation, or runtime hooking. Obfuscation, split strings, and native libraries raise analysis cost yet never create a non-exportable server key.

Better architectures:

- Keep **server signing/KEK/API secrets** on backends or in KMS/HSM.
- Embed only **public keys** in clients for verification or key encapsulation.
- Use **per-device/per-user keys** inside platform keystores/secure enclaves where appropriate, with enrollment and attestation per threat model.
- Issue scoped, expiring tokens instead of permanent shared credentials.
- Enforce backend authorization; never treat an in-app "API key" as your primary security gate.

## 16. Backup, Restore, and Key Lifecycle After Removing Keys from Source

Moving secrets out of code does not remove **backup and recovery** responsibilities. A system holding ciphertexts after losing its KEK faces unrecoverable data loss.

### 16.1. Metadata to Govern

```yaml
keyId: billing/prod/invoice-kek
keyVersion: v5
owner: billing-security
keyType: symmetric
algorithmFamily: AES
purpose: invoice-dek-wrapping
provider: managed-kms
origin: provider-generated
exportability: non-exportable
state: ACTIVE_FOR_NEW_USE
secretValueStoredInSource: false
allowedOperations:
  - Wrap
  - Unwrap
serviceConsumers:
  - invoice-writer
  - invoice-reader
  - backup-restore
dependencyInventoryRef: invoice-wrapped-deks-v5
backupRestoreEvidenceRef: dr-restore-test-2026-11
policyRef: key-policy-v4
```

This is an **illustrative inventory schema**, not automatic proof keys stay out of source. `secretValueStoredInSource: false` must be **verified** across repositories, artifacts, scanners, and runtime architecture—never trusted on self-declaration alone.

### 16.2. Data Backups Must Match Key Versions

For envelope encryption:

- Live records may rewrap to KEK v5 while last year's snapshots stay wrapped under v3/v4.
- If backups remain within retention, preserve paths to **unwrap exact historical versions**.
- Restore drills must test ciphertexts, wrapped DEKs, key IDs/versions, regions, IAM, formats, and AAD.
- Never stash raw KEKs next to ciphertext backups for convenience.
- Never destroy older versions while unresolved **data dependencies** remain.

### 16.3. Zeroization and Destruction Differ from Deleting Source

- Deleting literals from code: stops **future releases** from shipping the secret.
- Revoking IAM: blocks an **identity** from exercising capabilities in scope.
- Disabling a key: blocks **provider operations** while material typically persists.
- Rotating/re-encrypting: replaces key material for target uses or datasets.
- Destroying key material: eliminates **material within a defined scope** once retention/legal holds clear with evidence.
- Crypto-erasure: encrypted data becomes infeasibly decryptable once **all necessary recovery secrets** are eliminated under valid cryptographic assumptions.

Never cite `rm`, deleting Git tags, or `Arrays.fill(...)` as proof every copy vanished from SSDs, VM snapshots, backups, JVM memory, or partner systems.

## 17. Auditing and Monitoring: Proving Keys Are Absent from Source

Policies must not merely state "no hardcoded secrets"—they require independent **verification evidence**.

| Control | Evidence Source | What to Verify |
| --- | --- | --- |
| **Source scanning** | PR/CI scans and repo history | Scanner covers right repos, branches, artifacts, and review periods |
| **Key inventory** | Key registry + KMS/HSM metadata | Origin, owner, purpose, consumers, exportability |
| **Runtime identity** | IAM grants, workload auth logs | No hidden static credentials inside binaries |
| **KMS usage** | Provider audit logs | Actor, key ID/version, operation, region, outcome |
| **Secret manager** | Access policies, read events | Who can retrieve plaintext secrets; auditing/rotation active |
| **CI/CD artifacts** | Image/artifact scans, build configs | Zero keys packaged in JARs/containers/layers |
| **Rotation evidence** | Change tickets, key versions, consumer rollouts | Exposed keys replaced/distrusted promptly |
| **Backup/DR** | Restore tests, dependency inventory | No data loss when retiring old keys |
| **Incident history** | Tickets, timelines, revocations, scope | Every exposed key has documented remediation/owner |

### 17.1. Useful Event Example

```yaml
event: "key.material.exposure.detected"
detectedAt: "2026-11-28T04:00:00Z"
findingId: "KEY-LEAK-042"
locationType: "git-history"
repositoryRef: "internal-repo-3"
pathRef: "src/main/resources/legacy-crypto.yml"
secretClass: "symmetric-kek"
keyReference: "billing/prod/invoice-kek:v2"
rawSecretIncludedInEvent: false
owner: "billing-security"
action: "triage-and-rotation"
```

**Illustrative internal log sample only.** Finding reports must exclude raw keys, private PEM bodies, full credentials, and unnecessary ciphertexts/PII. Paths and key IDs can still be sensitive, so protect audit stores too.

### 17.2. Evaluating Scanner Coverage

A clean scanner report **does not prove all keys are safe** if:

- Scans check only current diffs, skipping Git history.
- Binary files or build artifacts go unscanned.
- Scanners lack access to relevant repos, branches, or forks.
- Secrets are split, encoded, or stored in CI settings/logs.
- KMS secrets are fetched and **logged at runtime** instead of sitting in source.
- Broad allowlists suppress real patterns.

Auditors should document **scope, timing, policy versions, scanned sources, and false-negative limits**. Combine architectural reviews and runtime telemetry rather than trusting a "green CI check" alone.

## 18. Case Study: Invoice KEK Embedded in a Java Application

### 18.1. Context

`invoice-platform` runs two microservices:

- `invoice-writer` encrypts invoices with AES-GCM.
- `invoice-reader` decrypts invoices for authorized users.

The legacy system used a **static KEK** to protect DEKs. Developers placed the KEK in `application.yml` so both services ran without calling KMS. That file was committed to Git and packaged into JARs and container images.

### 18.2. Flawed Design Pattern

```text
application.yml:
    kekBase64 = <embedded-production-key>

invoice-writer.jar:
    resources/application.yml contains raw KEK

invoice-reader.jar:
    resources/application.yml contains raw KEK

backup:
    ciphertext + JARs + old image layers
```

Consequences:

1. Developers/CI principals obtain the KEK without KMS privileges.
2. Anyone reading artifacts with the KEK and wrapped DEKs can unwrap many DEKs.
3. No visibility into who copied the bytes over the years.
4. No separated key versioning across ciphertexts/backups.
5. Removing the literal from `main` fails to revoke older builds.
6. If DEKs leaked, rotating only the KEK fails to protect affected data.

### 18.3. Improved Design

```mermaid
flowchart TD
    CI["CI/CD build: zero KEK"] --> IMG["JAR/container holds no secrets"]
    WI["Workload identity: invoice-writer"] --> K["KMS KEK v5"]
    RI["Workload identity: invoice-reader"] --> K
    WI --> E["AES-GCM with fresh DEK"]
    K --> W["Wrap/Unwrap DEK per policy"]
    E --> DB["Ciphertext storage"]
    W --> DB
    R["Key inventory + audit"] -.-> K
    DR["Backup/DR test"] -.-> DB
```

Remediation runbook:

1. Detect and **treat the legacy KEK as potentially exposed**.
2. Inventory all services, JAR/image tags, Git revisions, data, wrapped DEKs, and dependent backups.
3. Provision a fresh KEK in KMS/HSM, non-exportable where supported.
4. Create dedicated workload identities and least-privilege IAM for writer, reader, and DR.
5. Update apps to resolve **key ID/version** from a trusted registry; purge raw KEKs from code.
6. Switch writer to the new key for wrapped DEKs; maintain historical read paths via controlled migration.
7. If only the old KEK risked exposure, evaluate rewrapping; if DEKs/plaintext leaked too, consider **re-encrypting with new DEKs**.
8. Reconcile live databases, backups, snapshots, and external consumers; run restore tests.
9. Revoke/manage the old key per policy without destroying it while retention requires reading backups.
10. Clean secrets from source/artifacts/history per workflow—never equating cleanup with rotation.
11. Run negative IAM tests, scan artifacts, audit logging, and assign audit/ownership accountability.

### 18.4. Questions Auditors Must Answer

- Which commits/artifacts ever held the KEK, and who had read access?
- Do writer/reader builds still embed or log raw keys?
- Does KMS/HSM truly hold the new key, and are apps blocked from exporting raw KEKs?
- How long do records and backups still rely on the old KEK?
- Does exposed data require re-encryption, notifications, or compliance actions?
- Are **`Sign`/`Decrypt`/`Wrap` operations** gated by separate IAM, business authorization, and audits?
- Are scan, restore, migration, and final key-state results independently verifiable?

## 19. Case Study: Private Signing Key in a Mobile App

### 19.1. Scenario

A team wants to embed a **request-signing private key** inside an Android/iOS app so every client signs requests identically to a server. This design **cannot reliably keep a shared private key secret** from anyone controlling a device: binaries, instrumentation, and runtime hooking can extract or abuse the key.

Risks:

- One leaked private key lets attackers forge signatures for **every client** sharing it.
- Obfuscation merely slows analysis; it never yields a non-exportable server key.
- Key rotation forces app releases and waiting on user updates.
- Servers cannot distinguish individual clients sharing one secret.

### 19.2. Better Architecture

- Keep **server signing/KEK/API secrets** in KMS/HSM on the backend; deliver public verification keys to clients where needed.
- For device identity, evaluate **per-device key pairs** generated in platform keystores/secure enclaves with enrollment and attestation per threat model.
- For authentication, use scoped, expiring, renewable, revocable protocols/tokens instead of embedded shared private keys.
- Backend API authorization must verify **user/device identity**, never trusting a binary-embedded "secret API key" as sole gatekeeper.

**Public key pins** are integrity-protected public config; **shared private signing keys** do not belong in client binaries.

## 20. Common Misconceptions and Mistakes

| Misconception | Consequence | Proper Practice |
| --- | --- | --- |
| "Private repo, so putting the KEK in code is safe." | Developers/CI/backups all read code. | Use KMS/HSM/secret managers; enforce least privilege. |
| "Converting the key to Base64/hex encrypts it." | Instantly reversible encoding. | Keep raw material out of code and resources. |
| "Splitting the key across 3 Strings is enough." | Binaries still hold all pieces to reassemble. | Separate secret storage and trust boundaries. |
| "Obfuscating Java `.class` keeps keys safe." | Runtime must reconstruct keys; reverse-engineerable. | Non-exportable keys or server-side capabilities. |
| "Deleting the secret from the latest commit revokes it." | Git history and artifacts retain old copies. | Rotate/revoke + clean up copies. |
| "`.gitignore` removes already-tracked secrets." | History stays intact; files can still be force-added. | Triage history and key exposure. |
| "Secret KMS references replace IAM." | Key IDs are not credentials. | Authenticate workloads and authorize operations. |
| "Putting raw KEK in env vars makes it non-exportable." | Env vars leak; apps still hold raw bytes. | Use secure delivery or KMS/HSM APIs. |
| "Kubernetes Secrets solve all risks by default." | RBAC/etcd/backups/pod access may be misconfigured. | Cluster encryption, configs, and access controls. |
| "Secret managers never hand secrets to apps." | Many APIs deliver raw bytes to callers. | Guard memory, logs, IAM, and rotation. |
| "Non-exportable HSM keys cannot be abused." | Attackers holding `Sign`/`Decrypt` abuse APIs. | Enforce IAM, business policies, and audits. |
| "One KEK across all tenants is convenient." | Large blast radius; hard tenant separation. | Choose key granularity by risk model. |
| "Rotating KEK cures exposed DEKs." | Rewrapping leaves DEK unchanged. | Re-encrypt with fresh DEKs as needed. |
| "Destroying leaked signing private key stops fake tokens." | Verifiers may still trust old public key. | Separate revocation/trust/JWKS updates. |
| "Embedding API token in mobile binary removes backend need." | Device controllers extract or replay tokens. | Per-device identity, server checks, expiring tokens. |
| "Passing CI scan means zero secrets remain." | Misses history, binaries, obfuscation, runtime logs. | Multi-layer scanning + audits. |
| "Backups need no keys if ciphertexts remain." | Loss of KEK renders backups unreadable. | Track key-version dependencies; run restore drills. |
| "Deleting a KMS alias means key is Destroyed." | Key material can still survive. | Verify authoritative provider state and copy inventory. |
| "Having public verification keys in source leaks private keys." | Public keys are non-secret; need integrity/trust. | Distinguish secret material from public material. |
| "Deleting a key file from SSD guarantees zeroization." | Snapshots, journals, wear leveling, backups retain bytes. | Media sanitization/cryptographic erasure per policy. |

## 21. Testing Matrix for No-Hardcoded-Keys Policies

| Test | Scenario | Expected Outcome |
| --- | --- | --- |
| **Source scan** | Developer commits simulated private-key literal | CI blocks or flags triage without logging raw value. |
| **Git history** | Secret existed in an older commit | Caught by history/exposure runbook, not HEAD-only scans. |
| **Resource packaging** | `src/main/resources` holds a private key | Artifact scan catches and fails build. |
| **Docker layer** | Secret `COPY`'d then removed in a later layer | Layer/history scan detects; image blocked from release. |
| **Java bytecode** | Secret split across static constants | Architecture/source review catches beyond naive scanners. |
| **Secret delivery** | Secret manager unavailable | Fails closed; never falls back to hardcoded keys. |
| **IAM** | Writer holds `Wrap` yet attempts `Unwrap` | Denied by KMS/app policy. |
| **Tenant isolation** | Tenant A requests Tenant B's key/ciphertext | Denied by object auth and key context. |
| **Signing keys** | Verifier requests `Sign` permission | Denied; uses public verification key only. |
| **Non-exportability** | App attempts to export HSM private key | Provider/IAM denies and audits. |
| **GCM integrity** | Ciphertext/tag/AAD tampered | Authenticated decryption fails. |
| **GCM nonce** | Nonce repeated under the same DEK | Policy checks/monitoring detect and mitigate collision risk. |
| **Rotation** | KEK v5 active yet writer still uses v4 | Cutover gate fails; producer fixed and old new-use blocked. |
| **Legacy reads** | Backups contain DEKs wrapped under KEK v3 | Valid restore/unwrap path preserved within retention. |
| **Leaked DEK** | Old DEK exposed, only rewrapped under new KEK | Flagged insufficient; re-encryption evaluated. |
| **Leaked signer** | Old private key exposed while verifiers still trust it | Trust/revocation updated, not merely KMS key destruction. |
| **Env dumping** | Service prints full environment to logs | Blocked by tests/monitors; privileges tightened and rotated if leaked. |
| **Client binaries** | Mobile app contains shared private key/token | Blocked pre-release; redesigned to server/per-device keys. |
| **Auditing** | Key event includes raw DEK/private key | Fails security hygiene; treated as exposure. |
| **Key destruction** | Ticket asks to destroy version with data dependencies | Blocked/deferred by policy requiring restore evidence. |
| **Compromise** | Credential leaked via source | Revoked/rotated; logs, usage, and all copies assessed. |
| **Negative tests** | KMS outage, wrong key/version, missing IAM | Never falls back to binary keys; fails closed. |

## 22. Production Checklist: Keeping Keys Out of Source Code

1. **Secret inventory:** identified AES/DEKs/KEKs, HMACs, private keys, peppers, KEM keys, and credentials that are genuinely secret?
2. **Source:** code, configs, YAML, JSON, properties, tests, and resources free of raw production keys?
3. **History:** scanned Git history/branches/tags/PR diffs within scope and tracked previously exposed secrets?
4. **Artifacts:** JARs/WARs, container layers, mobile binaries, and CI outputs free of packaged secrets?
5. **No pseudo-obfuscation:** no Base64/XOR/split strings or hardcoded decryption keys disguising secrets?
6. **Root of trust:** critical KEKs/master/signing keys kept in KMS/HSM or appropriate managed boundaries?
7. **Secret managers:** where apps require raw secrets, are IAM, TLS, auditing, rotation, and memory hygiene enforced?
8. **Identity:** workloads use short-lived authenticated principals without embedded cloud access keys/service-account JSON?
9. **Least privilege:** `Encrypt`/`Decrypt`/`Sign`/`Wrap`/`Unwrap` separated by service, purpose, tenant, and environment?
10. **Data authorization:** KMS grants alone are insufficient—object permissions verified prior to decryption/plaintext release?
11. **Non-exportability:** restrictions on exporting private/KEK material genuinely enforced by provider/HSM?
12. **Java:** zero `static final` secrets; key generation uses CSPRNG and key access goes through abstractions/providers?
13. **Envelope encryption:** zero raw KEKs in DB/source; wrapped DEKs and metadata/versions persisted properly?
14. **AEAD:** nonce uniqueness, AAD binding, authentication tags, and usage caps designed?
15. **Key granularity:** no single key protects more tenants/datasets than the threat model allows?
16. **Key inventory:** owners, key IDs/versions, origins, providers, usages, consumers, and dependencies tracked?
17. **Secret scanning:** IDE/pre-commit/CI/history/artifact scans and owned triage workflows never log raw findings?
18. **CI/CD:** runners, PR builds, deployment secrets, and caches/logs segregated and leak-protected?
19. **Host/runtime:** env vars, mounted files, heap dumps, process logs, crash reports, and backups secured?
20. **Rotation:** plans cover consumer cutovers, key versions, legacy decrypt/verify, and audits?
21. **Exposure response:** if a key hit Git, are revocation/rotation, rewrap/re-encryption, and historical impact evaluated?
22. **Backup/DR:** can data within retention still restore with key rings/versions preserved post-rotation?
23. **Destruction:** never destroy KEKs solely from low recent use; verify dependency inventory, legal holds, approvals, and final states?
24. **Public keys:** certificates/JWKS/pins distributed authentically with replacement plans, though non-secret?
25. **Auditing:** verifiable evidence covers key custody, IAM, operations, policies, scans, and incidents without raw secrets?
26. **Testing:** verified wrong principals, wrong keys, tenant mismatches, tampered ciphertexts, KMS outages, and recovery paths?

**Key takeaway:** **"Never store keys in source code"** separates **readable, distributable code** from **secret key material requiring independent protection and lifecycles**. Avoiding hardcoding goes well beyond deleting literals—it requires addressing Git history, CI/CD, artifacts, secret delivery, runtime privileges, and affected data if keys ever leaked. For critical systems, keep **KEKs and private signing keys in KMS/HSM** where appropriate, issue **least-privilege workload identities/IAM**, manage **DEKs/KEKs via envelope encryption**, audit usage, and prepare rotation, backup/DR, revocation, and destruction. Even a key absent from source can be abused via APIs; real security comes from **governing material, usage authority, dependent data, and operational evidence**.
