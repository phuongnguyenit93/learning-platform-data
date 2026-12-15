# Storing EdEC Keys with Appropriate Mechanisms and Access Control in Java 15+

## 1. Objectives

An **EdEC** (Edwards-Curve) key pair used for **EdDSA** consists of a **private key** and a **public key**. Since Java 15+, the two standard options supported by JCA are **Ed25519** and **Ed448**. The private key creates digital signatures; the public key verifies signatures. Generating a key pair with `KeyPairGenerator` is only the first step: in a real system, you must decide **where keys are stored, who can use them, whether the raw key can be exported, and how keys are rotated and revoked**.

This lesson focuses on **storing and controlling access to EdEC keys** — do not confuse writing a `.key` file with secure key management. After this lesson, you will be able to:

1. Distinguish **private keys, public keys, certificates, key aliases/key IDs**, and key encodings.
2. Choose an appropriate storage mechanism: **Java `KeyStore` with `PKCS12`**, OS key stores, **HSM/PKCS#11**, or a **KMS** operated under controlled policies.
3. Know why `KeyStore.PrivateKeyEntry` requires a **private key paired with a certificate chain**, and why a self-signed certificate in an example does not establish trust on its own.
4. Load an Ed25519 key from PKCS12, sign and verify using **JCA `Signature`**, without logging the private key.
5. Design least-privilege access policies, password management, auditing, backup, rotation, revocation, and key-compromise response.
6. Avoid dangerous mistakes: committing unencrypted PKCS#8 into a repository, confusing public and private keys, putting passwords in source/CLI, or treating `verify()==true` as absolute proof of identity.

**Scope:** uses Java SE 15+ and mechanisms still valid in modern JDKs. It does not recommend internal/deprecated mechanisms or deploying new projects on an end-of-life Java 15 runtime. Use a vendor-maintained JDK and select APIs compatible with your environment.

## 2. Understanding EdEC Key Data Properly Before Storing

### 2.1. Private Keys and Public Keys Serve Different Roles

| Object | Role | Must stay secret? | Common handling |
| --- | --- | --- | --- |
| Ed25519/Ed448 `PrivateKey` | **Sign** a message | **Yes** | Store in keystore/KMS/HSM; restrict who can use it; do not export/log needlessly |
| Ed25519/Ed448 `PublicKey` | **Verify** signatures | Not secret | Distribute with origin authentication, pinning, or a trusted certificate chain |
| X.509 `Certificate` | Binds a public key to subject info and issuer signature | Typically public | Must verify trust chain, validity period, policy, and proper identity |
| `alias` / `keyId` | Identifies an entry/key version | Not a private key | Name consistently, track metadata, use when selecting signing/verifying keys |

**EdEC/EdDSA is for digital signatures, not data encryption.** A valid signature ensures a match between the data, signature, and public key used for verification; assigning that public key to a person/organization still relies on your **trust system**.

**Ed25519 is not X25519; Ed448 is not X448.** `Ed25519`/`Ed448` belong to EdDSA; `X25519`/`X448` belong to XDH (key exchange). Never use an EdDSA private key as an XDH key or vice versa. When a protocol requires Ed25519, choose `Signature.getInstance("Ed25519")`, not `"EC"`/ECDSA.

### 2.2. `getEncoded()` Does Not Mean "Protected"

A JCA key may provide `getEncoded()`, yet **encoding format** and **storage security** are two separate concerns.

- `PublicKey.getEncoded()` typically returns DER **SubjectPublicKeyInfo**, and `getFormat()` is usually `"X.509"`. That is public key data, **not** an X.509 certificate.
- `PrivateKey.getEncoded()` typically returns DER **PKCS#8 PrivateKeyInfo** (or `"PKCS#8"` in `getFormat()`). If the data is unencrypted `PrivateKeyInfo`, the file containing it is a **directly exported private key** regardless of `.der`, `.key` extensions or Base64/PEM wrapping.
- A PEM block containing `-----BEGIN PRIVATE KEY-----` can simply be Base64 of an unencrypted key. **Base64 is not encryption**. Even `-----BEGIN ENCRYPTED PRIVATE KEY-----` still requires a strong password, suitable encryption algorithm, and secret-keeping policies.
- With HSMs or non-exportable keys, `getEncoded()` can return **`null`**; that does not render the key useless. You can still sign via the provider if the provider permits.

**Do not treat `getEncoded()` length as the raw seed length.** Ed25519 has a raw private seed per RFC 8032, yet PKCS#8 carries additional structure/metadata. An Ed25519 public key as an encoded point and `X509EncodedKeySpec` are also not the same format. Do not convert by slicing array heads/tails at guessed lengths.

### 2.3. Relevant APIs

- `KeyPairGenerator.getInstance("Ed25519")` or `"Ed448"`: creates keys.
- `java.security.interfaces.EdECPrivateKey` / `EdECPublicKey`: EdEC interfaces. Some keys may disallow exporting secret bytes.
- `KeyFactory.getInstance("Ed25519")`: builds keys from `PKCS8EncodedKeySpec` / `X509EncodedKeySpec` or appropriate EdEC specs.
- `KeyStore.getInstance("PKCS12")`: works with keystores in PKCS#12 format.
- `Signature.getInstance("Ed25519")` / `"Ed448"`: signs and verifies.
- `java.security.cert.Certificate`, `CertPathValidator`, or appropriate trust managers: handle identity/certificates when the trust model requires certificates.

**Note:** a `PublicKey` in DER SPKI does not prove who owns it; a self-signed `Certificate` also does not prove anyone verified the subject's identity.

## 3. Start with a Threat Model

Before choosing a file format, answer:

1. **What is the key used for?** Internal service signing, release signing, document authentication, identity attestation, or testing keys?
2. **Who is authorized to sign?** Only one service account, multiple replicas, an operations engineer, or a hardware device?
3. **Does the key ever need to be exported?** If not, prefer a **non-exportable** mechanism that signs directly inside KMS/HSM.
4. **What is its lifetime?** Temporary test key, multi-month operational key, or long-lived root key?
5. **What is the blast radius?** What happens if the keystore file, password, app server, cloud account, or logs are read without authorization?
6. **What level of auditing, revocation, rotation, and recovery is needed?** Do you need to know exactly which user/service used a given key version?

### No Single Storage Type Fits Every Application

| Mechanism | When Suitable | Advantages | Limitations to Know |
| --- | --- | --- | --- |
| `KeyStore` `PKCS12` file | Java apps, environments with controlled filesystems, governed distribution | Standard, built-in JCA support, private-key entries can be password-protected | If an attacker obtains **file + password**, they can decrypt/export the key; requires ACLs, backups, and password management |
| OS key store / credential store | Desktop/service apps with OS security integration | Can bind permissions to account/device | API/provider and EdEC support vary by OS; do not assume portability |
| HSM / token + PKCS#11 provider | High-value keys needing **non-exportable** policy, in-device signing, and auditing | Root key need not leave device; controlled via token/PIN/role | Requires hardware/provider, operations, backup/HA, policies, and verified Ed25519/Ed448 support |
| Managed KMS / cloud HSM | Multi-node services needing IAM, centralized audit, rotation, and availability | Centralized permissions, lifecycle, logging; many allow signing **without exporting private bytes** | Use only if provider/service supports the exact **Ed25519/Ed448, algorithm, signature, and format** required by the protocol; adds latency/cost/network dependency |
| Properly encrypted raw `PKCS#8` file | Systems requiring standard key exchange with dedicated protection | Easy interoperability with external systems | Must select suitable encryption/KDF, protect files and passwords; **never** treat plain PKCS#8 or PEM as pre-encrypted |

In a production application signing critical messages, a **KMS/HSM with isolated signing permissions** is often worth considering. In a smaller Java app needing a local keystore, `PKCS12` with secure secret delivery, ACLs, and clear rotation procedures is a reasonable approach. Verify **EdDSA availability in the provider**; a keystore named PKCS12 or PKCS11 does not guarantee the signature algorithm is supported.

## 4. `KeyStore` and `PKCS12`: Understanding Entries and Protection Layers

### 4.1. Why Choose PKCS12?

`java.security.KeyStore` is the abstract API for storing/loading cryptographic entries. **`PKCS12`** is a standard type required by Java SE, offering better interoperability than proprietary keystore formats. Specify explicitly:

```java
KeyStore store = KeyStore.getInstance("PKCS12");
```

This is an **illustrative line**, requiring `import java.security.KeyStore` inside a method handling exceptions. The `PKCS12` type identifies the keystore mechanism/format; it **does not automatically create roles, file permissions, or network isolation**.

### 4.2. `PrivateKeyEntry` Holds a Private Key **and a Certificate Chain**

`KeyStore.PrivateKeyEntry` stores a private key and its accompanying **certificate chain**. To call `KeyStore.setKeyEntry(alias, privateKey, password, chain)` with a `PrivateKey`, you normally must supply a **matching certificate chain**, not `null`. You cannot assume the PKCS12 API will accept a bare Ed25519 private key without a certificate as a normal `PrivateKeyEntry`.

A `KeyStore.TrustedCertificateEntry` stores a **trusted certificate** and does **not** hold a private key for signing. `KeyStore.SecretKeyEntry` is for symmetric `SecretKey` objects, **not** for storing an Ed25519 private key in place of `PrivateKeyEntry`.

Three layers must be distinguished:

- **Keystore password:** used to open/check integrity and protect the keystore depending on the provider.
- **Key entry protection:** used when accessing a key entry, e.g., `KeyStore.PasswordProtection`; with some PKCS12 providers, the same password is typically used for both store and key.
- **File/host permissions:** control **who can read the file bytes**; not automatically configured simply because you called `KeyStore.store`.

A keystore password **does not replace** file ACLs, IAM, backup security, or protection against a privileged process running under the same account.

### 4.3. Self-Signed Certificates in Labs Are **Not** Production Certificates

`keytool -genkeypair` can create an Ed25519 pair and a **self-signed** X.509 certificate solely to populate a `PrivateKeyEntry` for experimentation. That certificate has not had its identity verified by a trusted CA; therefore:

- `entry.getCertificate().getPublicKey()` supplies the right public key to check **the signature just created in the lab**.
- `Signature.verify(...) == true` only proves the signature matches the **supplied public key** and the signed message bytes.
- It **does not verify** the CN name, owner, role, or any external identity.
- For production, you must have a **trust model**: certificate path validation (when using PKI), key pinning with trusted distribution, or a key registry mapping `keyId` to valid public keys. When using certificates, check validity, appropriate key usage/policy, and revocation status per protocol requirements.

**Never automatically import arbitrary self-signed certificates into a shared truststore and treat them as trusted.**

## 5. Runnable Java 15+ Example: Creating PKCS12 Ed25519, Opening, and Signing

The example uses **only the JDK's `keytool` utility and Java SE standard library**. It creates a keystore file for learning purposes, uses `Console.readPassword` to avoid placing passwords in **source code** or command-line arguments, retrieves `PrivateKeyEntry`, and signs/verifies a message. It does not print private keys, passwords, or signature data.

### 5.1. Creating the Keystore with `keytool`

In a **dedicated test directory**, run with a JDK supporting Ed25519 (Java 15+):

```bash
keytool -genkeypair -alias app-signing -keyalg Ed25519 -sigalg Ed25519 -storetype PKCS12 -keystore demo-ed25519.p12 -dname "CN=Learning Only" -validity 30
```

`keytool` prompts for the keystore password **interactively**; use a dedicated test password strong enough for the tool to accept. **Do not pass `-storepass YOUR_REAL_PASSWORD` or `-keypass YOUR_REAL_PASSWORD` on the command line/in scripts**: passwords can leak into shell history, process listings, CI logs, and recordings.

The command above creates a `PKCS12` file containing entry alias `app-signing` with:

- An **Ed25519 private key**.
- A corresponding **self-signed X.509 certificate**, valid for e.g. 30 days.
- Protection parameters chosen by the current provider/`keytool`. Verify compatibility/algorithms if transferring the file to a different runtime.

**Do not use this test file as a production identity.** The certificate's purpose here is to provide a `PrivateKeyEntry` and corresponding public key for direct verification.

After creation, only the appropriate user/process should have read access to the file. On Unix systems, you can restrict permissions to the owning user:

```bash
chmod 600 demo-ed25519.p12
```

`chmod` applies only on systems/volumes with POSIX permission semantics. On Windows, configure **NTFS ACLs** for the account running the application. File permissions are **one layer of defense**, not a replacement for passwords or protection against a process with equivalent privileges.

### 5.2. File `EdECKeyStoreDemo.java`

Create the file in the same directory as `demo-ed25519.p12`:

```java
import java.io.Console;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.Signature;
import java.util.Arrays;

public class EdECKeyStoreDemo {
    public static void main(String[] args) throws Exception {
        Console console = System.console();
        if (console == null) {
            throw new IllegalStateException(
                    "Run this program from an interactive terminal");
        }

        char[] password = console.readPassword("PKCS12 password: ");
        if (password == null || password.length == 0) {
            throw new IllegalArgumentException("Password is required");
        }

        try {
            KeyStore store = KeyStore.getInstance("PKCS12");
            try (InputStream in = Files.newInputStream(
                    Path.of("demo-ed25519.p12"))) {
                store.load(in, password);
            }

            if (!store.entryInstanceOf(
                    "app-signing", KeyStore.PrivateKeyEntry.class)) {
                throw new IllegalStateException("Missing private-key entry");
            }

            KeyStore.PasswordProtection protection =
                    new KeyStore.PasswordProtection(password);
            KeyStore.PrivateKeyEntry entry;
            try {
                entry = (KeyStore.PrivateKeyEntry) store.getEntry(
                        "app-signing", protection);
            } finally {
                protection.destroy();
            }

            byte[] data = "Hello EdEC".getBytes(StandardCharsets.UTF_8);
            Signature signer = Signature.getInstance("Ed25519");
            signer.initSign(entry.getPrivateKey());
            signer.update(data);
            byte[] signature = signer.sign();

            Signature verifier = Signature.getInstance("Ed25519");
            verifier.initVerify(entry.getCertificate().getPublicKey());
            verifier.update(data);
            boolean verified = verifier.verify(signature);

            verifier.initVerify(entry.getCertificate().getPublicKey());
            verifier.update("tampered".getBytes(StandardCharsets.UTF_8));
            boolean tamperedVerified = verifier.verify(signature);

            System.out.println("entryPresent=true");
            System.out.println("certificatePresent="
                    + (entry.getCertificate() != null));
            System.out.println("signatureLength=" + signature.length);
            System.out.println("verified=" + verified);
            System.out.println("tamperedVerified=" + tamperedVerified);
        } finally {
            Arrays.fill(password, '\0');
        }
    }
}
```

### 5.3. Compiling and Running

Use a modern JDK supporting `--release 15`, such as JDK 21 or newer supporting this target:

```bash
javac --release 15 -encoding UTF-8 EdECKeyStoreDemo.java
java EdECKeyStoreDemo
```

When Java displays the `PKCS12 password:` prompt, enter the **exact password chosen when running `keytool`**. Password input is not echoed to the screen.

**After the password prompt**, with a JDK/provider supporting Ed25519, the program prints exact output:

```text
entryPresent=true
certificatePresent=true
signatureLength=64
verified=true
tamperedVerified=false
```

This output has been tested with an Ed25519 keystore created by `keytool` and code compiled at `--release 15`. Key or signature values are not printed because they are unnecessary to confirm success and should not enter logs. The pure Ed25519 signature length is **64 bytes**.

If run from an IDE or environment without an **interactive console**, `System.console()` may return `null`. In that case, the example intentionally reports an error; run from a console-capable terminal. In server/CI applications, **do not use interactive prompts**: integrate a secure secret source with access policies, such as a secret manager/KMS, provider security callback, or an organization-approved secret delivery mechanism.

### 5.4. Step-by-Step Through the Code

1. `Console.readPassword` reads the password as a `char[]`, avoiding password literals in source files and passing via CLI arguments. The `char[]` can be cleared after use, though **that does not guarantee wiping every secret copy in memory/native providers**.
2. `KeyStore.getInstance("PKCS12")` selects the standard keystore format; `store.load(in, password)` opens the file. Wrong passwords or corrupted files are reported via appropriate exceptions.
3. `entryInstanceOf(..., PrivateKeyEntry.class)` confirms the alias is indeed a private-key entry, not a certificate-only entry or nonexistent alias.
4. `PasswordProtection` supplies the password when calling `getEntry`. `protection.destroy()` clears the protection object's password copy in `finally`.
5. `entry.getPrivateKey()` supplies the `PrivateKey` to the `Signature` provider. The code **does not** call `getEncoded()` to export private bytes, and does not save the private key to another file/log.
6. `entry.getCertificate().getPublicKey()` obtains the corresponding public key from the entry's certificate; used for verification, **without** evaluating certificate trustworthiness itself.
7. `Signature.getInstance("Ed25519")` signs the exact UTF-8 encoded `"Hello EdEC"` bytes; the same public key verifies successfully.
8. When changing the data to `"tampered"` while keeping the old signature, `verify` returns `false`. This is a basic integrity check.
9. `Arrays.fill(password, '\0')` reduces how long the password lingers in an application-controlled Java array, but does not replace encryption, ACLs, or OS-level secrets.

**Do not hardcode passwords for deployment.** This article uses manual entry to keep the example self-contained without putting secrets on the command line. In production, even a strong password is insufficient if the account running the app can read both the keystore and password storage, or if malware runs inside the same process.

## 6. PKCS12 Is Not a Non-Exportable Key

A PKCS12 keystore file encrypts private keys for **protection at rest**. However, once loaded successfully with a password, the application/provider may hold the private key in memory and may be able to export it depending on key type. Therefore:

- A copied `.p12` file does not necessarily result in immediate private key compromise if password protection and algorithms are sufficiently strong, yet it remains **an incident requiring investigation**.
- If **both the keystore file and the password are exposed**, an attacker can recover the private key and forge signatures.
- Restricting file read permissions alone is **insufficient** if any process under the same account can arbitrarily ask the application to sign.
- For **non-exportable** needs, consider an HSM/KMS offering `sign` permission without exporting raw private keys. Note that "non-exportable" does not automatically stop an attacker from **abusing the signing API** if they gain permission to call it.

If generating an Ed25519 key pair directly in Java with `KeyPairGenerator`, placing the `PrivateKey` into a `KeyStore.PrivateKeyEntry` requires a **matching certificate chain**; you cannot simply call `setKeyEntry(alias, privateKey, password, null)` and expect every provider to store it. If the system does not use PKI/certificates and needs non-exportable keys, an EdDSA-capable KMS/HSM or dedicated keystore may be a better fit.

## 7. Storing Public Keys and Key Identifiers

Public keys are not secrets like private keys, yet **the origin of a public key is critical**. If an attacker swaps the public key in the verifier's configuration, they can sign with their own private key and make `verify` succeed against the fake public key.

### 7.1. Public Key DER SPKI

For exportable public keys, `PublicKey.getEncoded()` typically yields DER **SubjectPublicKeyInfo**. To restore from that representation:

```java
import java.security.KeyFactory;
import java.security.PublicKey;
import java.security.spec.X509EncodedKeySpec;

// Illustrative snippet inside a method, where spkiBytes is valid DER:
PublicKey publicKey = KeyFactory.getInstance("Ed25519")
        .generatePublic(new X509EncodedKeySpec(spkiBytes));
```

The snippet above is **not standalone** because `spkiBytes` must be supplied from real data with an established trust boundary. It only converts **encoding to key object**, without verifying ownership.

For distribution, DER bytes can be Base64-encoded as a **public key** PEM and stored alongside `keyId`, curve, and version metadata. Do not confuse an X.509 **SPKI** public key with an **X.509 Certificate**. When using certificates, calling `Certificate.getPublicKey()` also **does not** automatically perform `CertPathValidator` or trust checks.

### 7.2. Key ID, Versioning, and Rotation

A signature in a multi-version key system should carry an appropriate identifier (e.g. `keyId="sign-2026-11"`) and protocol metadata:

- When **signing**, select the active private key; include `keyId`/curve/mode in the signed data structure or message per the protocol's anti-substitution/key-confusion rules.
- When **verifying**, use the controlled `keyId` to select the corresponding **trusted public key**, then check the signature over the exact bytes.
- When **rotating**, create a new key; switch writers to the new key and retain old public keys long enough to verify historical data per policy.
- When **revoking**, stop signing with the suspected key, decide how to handle prior signatures (signing time, trust, revocation, auditing, and legal/business requirements).
- If long-term signatures are required, design additional evidence of **signing time, identity, and certificate status**; Ed25519 `verify` alone does not provide those features.

**Do not use a fixed alias `app-signing` to overwrite/delete old entries in production** if the application still needs to verify signatures issued under older keys. Design proper versioning and retention policies.

## 8. HSM, PKCS#11, KMS: When Private Bytes Should Not Enter the JVM

### 8.1. HSM/PKCS#11

**PKCS#11** is a standard interface for cryptographic tokens and modules. The JDK supports provider integration for applicable setups, yet **not every device/token/provider supports Ed25519 or Ed448**.

Common authorization models:

- Private keys are **generated directly inside the device**, flagged **non-extractable** with a signing policy.
- Applications use an identity/role/token/PIN or another authentication mechanism for access.
- JCA `Signature` can work with a provider-supplied private key object **if** the provider supports the algorithm. For some vendors, a dedicated SDK/API is needed rather than assuming portable JCA.
- Auditing, rate limits, dual control, and platform backup/HA are configured.

**Never call `privateKey.getEncoded()` to "back up" a non-exportable key.** If it returns `null`, that may be intentional security design. Use **HSM-supported** backup/replication/key-recovery procedures if needed.

### 8.2. Managed KMS

In a **KMS** model, applications typically send a digest/message in a prescribed API format, ask the service to **sign using a key ID**, and receive a signature. However, you cannot assume every KMS supports Ed25519/Ed448, or that every API accepts the same bytes or outputs the same encoding. Verify:

- Does the provider truly support **Ed25519/Ed448**? Is that algorithm allowed under policy/FIPS mode?
- Does the signing API accept a **raw message** or a **prehashed digest**? Pure EdDSA and prehash **are not the same**.
- Is the signature output as an **RFC 8032 raw signature** or another container format?
- Verify/trust APIs, public-key format, curve ID, and size limits?
- IAM/service identity, key state, rate limits, audit logging, HA, region, and deletion/rotation policies?
- Are the application's service credentials protected better than writing private bytes to a file?

**Permission to call KMS Sign is a sensitive privilege:** even though the private key is non-exportable, an attacker with signing permission can still create unauthorized signatures. Apply least privilege per workload and monitor signing request volume and patterns.

## 9. Access Control Must Be Designed in Layers

| Layer | What to control? | Practical examples |
| --- | --- | --- |
| **Key administration** | Who can create/delete/rotate/disable keys and change policies? | Separate key admins from signing services; audit config changes |
| **Key usage** | Who can invoke `Sign` and under what conditions? | Least-privilege roles, only required workloads, strong authentication |
| **File/host** | Who can read/copy/modify `.p12`, backups, and process memory? | OS ACLs, dedicated service accounts, filesystem hardening, limit root/admin |
| **Passwords/secrets** | How are secrets delivered into the app? | Console for labs, secret manager/secure callback for servers; no hardcoding, no source/args |
| **Runtime** | Who can run code in the same process or attach/debug? | Restrict shell access, debug/heap dumps, monitoring agents, and deployment privileges |
| **Protocol** | Who can request signing which messages? | Business-level authorization, domain separation, payload checks, limits/rate limiting |
| **Monitoring** | Can misuse/unauthorized reads be detected? | Audit alias/key ID, actor, timestamp, action, outcome; never log raw secrets |
| **Recovery** | What to do upon key loss/compromise? | Encrypted backups, restore drills, rotation/revocation playbooks |

**Separate "reading key files" from "authorization to request a signature."** For example, an internal API must not blindly sign arbitrary bytes sent by an unauthorized client simply because the service has access to the `PrivateKey`.

In *multi-tenant* systems, isolate keys/aliases or policies per tenant and verify authorization before selecting a key ID. Never use a client-supplied alias directly without validating/restricting against an allowlist.

## 10. Lifecycle Management: Creation, Distribution, Rotation, Revocation, Backup

### Phase 1 — Key Creation

- Use the provider's cryptographic randomness source; `KeyPairGenerator.getInstance("Ed25519")` is the JCA choice when exportable keys are needed.
- Prefer generating keys **inside an HSM/KMS** if non-exportability is required.
- Record metadata: owner, purpose, algorithm, curve, key ID, activation/expiration dates, consuming systems, and policy.

### Phase 2 — Storage and Authorization

- PKCS12: protect passwords, file permissions, backup locations, process privileges, and secret injection.
- HSM/KMS: separate signing roles, admin roles, key export policies, and auditing.
- Do not distribute private keys across many servers if a centralized signing service or better workload-scoped authorization is viable.

### Phase 3 — Usage

- Authorize callers before signing; enforce format allowlists or domain separation if required by the protocol.
- Ensure **exact message bytes**, UTF-8/canonicalization encoding, and EdDSA mode match between signer and verifier.
- Never log private keys, raw private encodings, passwords, session PINs, or sensitive data.
- Audit **key IDs and access decisions**, never raw secrets.

### Phase 4 — Rotation and Revocation

- Create a new key ID rather than silently overwriting the active key.
- Distribute the new public key with authentication; switch writers to the new key.
- Retain old public keys to verify historical data during the retention window per policy.
- Upon suspected private key compromise, **stop signing**, disable/revoke the key, investigate unauthorized usage, issue a new key, and evaluate whether previously issued signatures remain trustworthy.

### Phase 5 — Backup, Restore, and Destruction

- Backups must be encrypted with minimal access; restores must be tested, not merely assumed sufficient because a backup file exists.
- With non-exportable HSMs, establish vendor-supported backup/HA or a key-loss plan; do not assume raw private bytes can be exported.
- When deleting keys, account for caches, snapshots, backups, replicas, and any previously exported copies.
- Deleting a file or overwriting a byte array **does not guarantee** secure erasure of all copies on SSDs, JVM heap, swap, or cloud snapshots; follow storage and encryption-at-rest policies.

## 11. Common Mistakes and Fixes

| Mistake | Risk | Right approach |
| --- | --- | --- |
| Storing `privateKey.getEncoded()` in `.txt`, Git, or plaintext databases | Full private key compromise | Encrypted KeyStore with ACLs or HSM/KMS; do not export needlessly |
| Treating Base64/PEM as encryption | Anyone with the file gets the raw secret | Distinguish encoding from encryption; use protected containers |
| Passing `-storepass real-password` on production command lines | Secret leaks via shell history/logs/process args | Prompt, secure callback, secret manager, or provider-specific protected path |
| Setting a `.p12` password without restricting file permissions | Other processes can copy the file for offline attacks | Restrict ACLs and protect passwords/backups |
| Treating a `keytool` self-signed certificate as production identity | Anyone can self-sign a cert | Validate trust chain/pinning/registry per policy |
| Treating `verify() == true` as sender authentication | Only proves signature matches the supplied public key | Authenticate public key origin, permissions, and key ID |
| Using `KeyStore.TrustedCertificateEntry` to retrieve a private key | That entry holds no private key | Use `PrivateKeyEntry` and certificate chain |
| `setKeyEntry(alias, privateKey, password, null)` | Missing certificate chain for private-key entry | Supply matching certificate chain or choose a different store |
| Confusing `X509EncodedKeySpec` with a certificate | Lacks CA/chain/trust info | Distinguish SPKI public key from certificate |
| Assuming every EdEC key has `getEncoded()` | HSM/provider may return `null` | Sign through the provider; do not rely on export |
| Assuming non-exportable KMS cannot be abused | Attackers can still call Sign if authorized | Restrict service identity, authorization, auditing, rate limits |
| Mixing Ed25519 with X25519 | Signature and key agreement algorithms differ | Keep right key/curve types and protocols |
| Signing data after verifier normalizes differently | Signatures fail to match | Define a single canonical byte representation |
| Rotating only the private key without updating public keys/IDs | Cannot verify old data or confuses keys | Version key IDs and publish trusted public keys |
| Keeping passwords in `String`/heap dumps/logs | Leaves multiple hard-to-erase secret copies | Minimize lifetime, use `char[]`/secret APIs when possible; harden runtime |

## 12. Java/API Errors to Recognize

| Error | Likely Cause | Resolution |
| --- | --- | --- |
| `IOException` in `KeyStore.load` | Wrong password, corrupted keystore data, I/O, or integrity check failure | Check path, matching type/password, and backups; never print passwords |
| `KeyStoreException` | Keystore not loaded, invalid entry/provider type, or operation failure | Check `getInstance("PKCS12")`, `load` state, alias, and provider |
| `UnrecoverableKeyException` / `UnrecoverableEntryException` | Wrong entry protection password or unrecoverable entry | Determine entry-specific password mechanism and recover via valid process |
| `NoSuchAlgorithmException` | Provider lacks EdDSA/Ed25519/Ed448 or corresponding protection mechanism | Check JDK/provider/security policy; do not silently switch algorithms |
| `CertificateException` | Invalid certificate during load/store or parsing | Check certificate chain and format; handle via proper PKI |
| `InvalidKeyException` | Key incompatible with `Signature` or unauthorized | Use matching Ed25519/Ed448 and provider |
| `SignatureException` | Signing/verifying engine encountered invalid data/state | Check `initSign/initVerify → update → sign/verify` sequence and signature encoding |
| `verify() == false` | Signature/message/public key mismatch | Check bytes, curve, key ID, EdDSA parameters, and key origin |
| `System.console() == null` | Running in IDE, script/pipe, or non-interactive environment | Use a terminal for the example; use proper secret delivery on servers |
| `null` from `getEncoded()` | Key is non-exportable per provider | Do not force export; use provider-supported signing handle/API |
| Missing alias, returns `null` | Wrong entry name or keystore lacks the key | Check `containsAlias` / `entryInstanceOf` before using |
| Untrusted certificate | `keytool`-created file is self-signed or chain unverified | Perform proper trust validation; never ignore certificate errors |

If an application enforces signatures, **failing to recover a key or validate trust must be an explicit error**; never catch all `GeneralSecurityException` exceptions and default to `true`, or silently fall back to an unauthorized key.

## 13. Pre-Production Checklist for EdEC Keys

- [ ] Do the algorithm and protocol properly specify `Ed25519` or `Ed448` (without confusing XDH/ECDSA)?
- [ ] Does the private key need to be **non-exportable**, or is a PKCS12 file sufficient protection?
- [ ] If using PKCS12, is it stored as a `PrivateKeyEntry` with an appropriate certificate chain, strong password, ACLs, and protected backups?
- [ ] If using HSM/KMS, does the provider **genuinely support the required EdDSA curve, signature format, and mode**?
- [ ] Are passwords/credentials delivered through secure channels, never hardcoded or placed in process args/logs?
- [ ] Are signing permissions, key creation/deletion, grant administration, and recovery permissions separated?
- [ ] Is business-level authorization enforced before a service signs messages for callers?
- [ ] Are public keys **distributed and bound to identity/key ID via a trusted mechanism**, rather than fetched from client-chosen locations?
- [ ] Does the system have policies for rotation, revocation, old public key retention, and private-key compromise response?
- [ ] Do audit logs capture actor/action/key ID and outcome **without** private keys/passwords?
- [ ] Have keystore/backup restores been tested in an isolated environment, and target JVM/provider support verified?
- [ ] Are there tests for **valid signing**, **valid verification**, **altered message verifying false**, wrong alias/password, and missing certificate?
- [ ] Are policies in place for heap dumps, debug access, snapshots, secret exposure, and cleanup?
- [ ] When using a self-signed certificate in labs, is **test signature validity** clearly separated from **production identity trust**?

## 14. Official Documentation and Standards

- **Java SE 15 — `java.security.KeyStore`**, `PrivateKeyEntry`, `PasswordProtection`, `getEntry`, `load`, and `store`: https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/security/KeyStore.html
- **Modern Java SE — `KeyStore` and private-key entry protection:** https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/KeyStore.html
- **Java SE 15 — `keytool`**, `-genkeypair`, `-storetype`, certificate chains, and password handling: https://docs.oracle.com/en/java/javase/15/docs/specs/man/keytool.html
- **Java SE 15 — Java Security Overview**, key/certificate storage mechanisms: https://docs.oracle.com/en/java/javase/15/security/java-security-overview1.html
- **Modern Java SE — JCA Reference Guide**, keystores, providers, and API selection: https://docs.oracle.com/en/java/javase/25/security/java-cryptography-architecture-jca-reference-guide.html
- **Java SE 15 — `Signature`**, signature verification: https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/security/Signature.html
- **Java SE 15 — `EdECPrivateKey` and `EdECPublicKey`**, Edwards-Curve key interfaces: https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/security/interfaces/EdECPrivateKey.html and https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/security/interfaces/EdECPublicKey.html
- **Java SE 15 — `PKCS8EncodedKeySpec` / `X509EncodedKeySpec`**, encoding formats: https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/security/spec/PKCS8EncodedKeySpec.html and https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/security/spec/X509EncodedKeySpec.html
- **OpenJDK JEP 339 — Edwards-Curve Digital Signature Algorithm**, official feature since Java 15: https://openjdk.org/jeps/339
- **RFC 8032 — EdDSA**, Ed25519 and Ed448 parameters: https://www.rfc-editor.org/rfc/rfc8032

**Conclusion:** Storing EdEC keys securely is not just choosing a file format. `PKCS12` + file permissions + password management is a standard storage path for Java applications; when non-exportable private keys, centralized signing control, and strong auditing are needed, consider an HSM/KMS that truly supports EdDSA. Regardless of the mechanism, **key usage permissions, public key identity, rotation, backups, and compromise-response plans** must be designed explicitly. All principles and APIs in this article remain applicable to modern Java.