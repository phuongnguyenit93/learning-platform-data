# Key password

In Java KeyStore, a **key password** is the password or protection credential used when accessing a specific key entry, such as a private key or secret key. Its goal is to control unlocking secret material stored inside the keystore. This concept is commonly mentioned alongside **store password**, the password used when loading or saving the entire keystore, yet the two password types serve different roles and not every provider supports separating them.

For a file-based keystore, the store password may protect the integrity of the container and, depending on format, participate in encrypting key entries. The key password may individually protect each private key or secret key entry. Public certificates generally do not require a key password to read. With an HSM or PKCS#11 token, the credential may be a PIN or login session; do not equate a token PIN with a file keystore's key password.

This lesson belongs to **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, chapter **Java KeyStore**. The content connects password protection with the cryptographic key lifecycle: generation, provisioning, storage, usage, backup, rotation, revocation, and destruction; while also considering private keys, secret keys, certificates/PKI, KMS/HSM, access control, and auditing.

## 1. Why is a key password needed?

A keystore can contain multiple entry types. If an application only needs to read a public certificate, it should not have to unlock a private key. Conversely, when signing data or authenticating TLS using a private key, the system must control who is permitted to use that secret material.

A key password can add an extra layer of protection to an entry:

- Restricts retrieving a private key or secret key to the entry's password.
- Allows entries within the same keystore to have different protection credentials, if supported by the format/provider.
- Reduces impact when someone knows only the store password but not the key entry's password.
- Supports handover or operational workflows where container-opening rights and key-usage rights are managed separately.

Passwords do not replace operating system, IAM, provider, or HSM access controls. If a process is already authorized to use a private key and is running with valid privileges, an attacker who compromises the process can invoke signing or decryption operations without knowing the original password. Therefore, both entry-unlocking permissions and key-usage permissions must be controlled.

## 2. Distinguishing store password, key password, and token PIN

Common terminology:

| Credential | Scope | Usage example |
|---|---|---|
| Store password | Entire file-based keystore or container | Loading the keystore with `KeyStore.load` and writing with `KeyStore.store`. |
| Key password / entry password | A specific key entry | Retrieving a private key via `getKey` or `getEntry`. |
| Token PIN / login credential | Token or HSM access session | Logging into a token via the PKCS#11 provider. |
| Secret manager credential | Identity permitted to retrieve secrets | Application authenticates to the secret manager to obtain the store password or entry password. |
| Recovery credential | Controlled recovery workflow | Unlocking backups or restoring security domains per DR policy. |

In the Java API, the store password is typically passed to `load`/`store`. The key password is passed to `getKey` or `ProtectionParameter` when retrieving an entry. Token PINs are typically passed to the provider when opening a session; semantics depend on the device and provider.

Do not use the same secret string for all purposes merely so the application has fewer settings. If one secret is exposed, sharing widens blast radius and makes it harder for the organization to revoke individual permissions selectively.

## 3. Which entry types does a key password protect?

Java KeyStore defines common entry types:

| Entry | Contains secret material? | Requires key password? |
|---|---|---|
| PrivateKeyEntry | Contains private key and certificate chain | Typically requires entry protection mechanism when retrieving the private key. |
| SecretKeyEntry | Contains symmetric or HMAC secret key | Typically requires entry protection mechanism per provider. |
| TrustedCertificateEntry | Contains only a public certificate | Does not require a key password to read the certificate. |

Certificates and public keys are not secrets. However, adding a certificate to a trust store is a trust decision requiring verification of provenance, fingerprint, issuer, purpose, and CA policy.

For a `PrivateKeyEntry`, the key password protects retrieving the private key. The accompanying certificate chain can usually be read without decrypting the private key. For a `SecretKeyEntry`, behavior depends on the provider and store type; not every format supports storing every kind of secret key.

## 4. Two-password usage flow in Java

In a file-based keystore that supports separate passwords, the flow typically proceeds as follows:

1. The application retrieves the store password from a managed secret source.
2. The application calls `KeyStore.load` to verify and load the container.
3. The application looks up the required alias.
4. When a private key or secret key is needed, the application retrieves the corresponding key password.
5. The application calls `getKey` or `getEntry` with entry protection information.
6. The provider verifies the password and returns a key object if valid.
7. The application performs the cryptographic operation; never write key bytes or passwords to logs.
8. The application clears password arrays it manages and releases resources.

~~~mermaid
flowchart TD
    A["Secret manager / credential source"] --> B["Store password"]
    A --> C["Key password"]
    B --> D["KeyStore.load"]
    D --> E["Loaded keystore"]
    E --> F["Look up alias"]
    C --> G["getKey / getEntry"]
    F --> G
    G --> H["PrivateKey or SecretKey object"]
    H --> I["Sign / decrypt / MAC"]
~~~

This flow describes a file keystore with separate entry passwords. With a PKCS#12 provider requiring a single shared password, the store password and key password may need to be identical. With an HSM, the application may log into the token once and then operate via key handles without passing a key password per entry.

## 5. JKS and key passwords

JKS is Java's historical keystore format. In the traditional JKS model:

- The store password is used to verify keystore integrity.
- Private key entries are individually protected by a key password.
- A single keystore can hold private key entries with different passwords.
- Trusted certificate entries contain no private key and need no key password to read.

Important point: the JKS store password should not be described as a key that encrypts the entire file contents. The traditional JKS mechanism uses the store password for integrity checking, while private key entries are protected with a separate PBE mechanism. Public certificates can be read from the file without unlocking private keys.

JKS is a legacy format. Modern systems generally prefer PKCS#12 when supported by the provider and application. If continuing to use JKS, evaluate the runtime's cryptographic policy, entry protection algorithms, and migration plans.

## 6. PKCS#12 and password differences

PKCS#12 is a standard container capable of holding private keys, certificates, and chains. The container typically uses password-based encryption to protect key material and a MAC to verify integrity.

However, the ability to use a separate password for each private key entry depends on format and provider. With the `SunPKCS12` provider commonly used in OpenJDK/Oracle JDK, the store password and key password are required to be identical; separate key passwords are not supported the way JKS supports them. Other providers or products may behave differently, so check the specific implementation documentation.

| Characteristic | Traditional JKS | PKCS#12 |
|---|---|---|
| Store password | Verifies keystore integrity | Typically participates in content protection and MAC |
| Separate key password | Supported for private key entries | Provider-dependent; `SunPKCS12` typically requires matching the store password |
| Interoperability | Java-centric | Broadly supported across platforms |
| Recommendation | Maintain in a controlled manner for legacy systems | Generally more suitable for new systems |

Do not infer semantics solely from the `.p12` or `.jks` extension. Determine the store type, provider, JDK version, and how the file was created.

## 7. Entry passwords in the Java KeyStore API

The `KeyStore` API provides several important methods:

| API | Purpose | Related password |
|---|---|---|
| `load(InputStream, char[])` | Load keystore | Store password |
| `store(OutputStream, char[])` | Save keystore | Store password |
| `getKey(alias, char[])` | Retrieve key object | Key password per provider |
| `getEntry(alias, ProtectionParameter)` | Retrieve entry via protection mechanism | Entry password or provider mechanism |
| `setKeyEntry(alias, Key, char[], Certificate[])` | Add key entry | Key password per provider |
| `setEntry(alias, Entry, ProtectionParameter)` | Add entry with protection parameter | Entry protection |

Passwords are passed as `char[]` so applications can clear the array after use. This reduces how long secrets stay in application-owned arrays, though it does not guarantee the JVM or provider did not create internal copies.

## 8. Retrieving a private key with getKey

The following example illustrates loading a keystore and retrieving a private key by alias. `passwordProvider` is an application-built abstraction for obtaining secrets from a managed source; it is not a built-in JDK class.

~~~java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.Key;
import java.security.KeyStore;
import java.security.PrivateKey;
import java.util.Arrays;

Path storePath = Path.of("config", "signing-identity.jks");
char[] storePassword = passwordProvider.getStorePassword();

KeyStore keyStore = KeyStore.getInstance("JKS");
try {
    try (InputStream input = Files.newInputStream(storePath)) {
        keyStore.load(input, storePassword);
    }

    String alias = "document-signing";
    if (!keyStore.containsAlias(alias) || !keyStore.isKeyEntry(alias)) {
        throw new IllegalStateException("Private key entry is unavailable");
    }

    char[] keyPassword = passwordProvider.getKeyPassword(alias);
    try {
        Key key = keyStore.getKey(alias, keyPassword);
        if (!(key instanceof PrivateKey privateKey)) {
            throw new IllegalStateException("Entry is not a private key");
        }

        System.out.println("Algorithm: " + privateKey.getAlgorithm());
        // Use privateKey via Signature; do not export or log key bytes.
    } finally {
        Arrays.fill(keyPassword, '\0');
    }
} finally {
    Arrays.fill(storePassword, '\0');
}
~~~

If the alias does not exist, `getKey` may return `null`; if the password is wrong or the key cannot be recovered, the provider may throw `UnrecoverableKeyException`. The application must handle errors explicitly and never silently fall back to another key alias.

Never call `getEncoded()` just for debugging. For non-exportable private keys in an HSM, `getEncoded()` typically returns `null`; the application should pass the provider-supplied key object directly to `Signature` or `Cipher` per device capabilities.

## 9. Using PasswordProtection with getEntry

The Entry API allows passing an explicit protection mechanism:

~~~java
import java.security.KeyStore;
import java.util.Arrays;

char[] entryPassword = passwordProvider.getKeyPassword("document-signing");
KeyStore.PasswordProtection protection =
        new KeyStore.PasswordProtection(entryPassword);

try {
    KeyStore.Entry entry = keyStore.getEntry("document-signing", protection);
    if (!(entry instanceof KeyStore.PrivateKeyEntry privateEntry)) {
        throw new IllegalStateException("Expected PrivateKeyEntry");
    }

    // Use privateEntry.getPrivateKey() for signing operations.
} finally {
    try {
        protection.destroy();
    } finally {
        Arrays.fill(entryPassword, '\0');
    }
}
~~~

`PasswordProtection` implements `ProtectionParameter` and holds password information for entry operations. `destroy()` can throw `DestroyFailedException`; therefore, the example places clearing the application-owned array inside a nested `finally` so it still executes if `destroy()` fails.

For providers supporting other mechanisms, `ProtectionParameter` might not be `PasswordProtection`. An HSM may rely on a login session, token PIN, or device policy. Do not force every backend to use file keystore passwords.

## 10. PasswordProtection and memory limitations

`PasswordProtection` may retain an internal copy of the password inside the object. Calling `destroy()` helps the provider/API clear the copy managed by the object according to the implementation. The application should still clear its own original `char[]` array.

Limitations to understand:

- Java `String` is immutable; its contents cannot be actively overwritten.
- `char[]` arrays can be overwritten, yet copies created by the JVM/provider may persist.
- Garbage collection is not a deterministic zeroization mechanism.
- Heap dumps, crash dumps, or debuggers can expose passwords in memory.
- Clearing a password from an array does not clear a loaded private key or copies managed by the provider.

Therefore, obtain passwords close to the moment of use, limit variable scope, avoid holding them in singletons or long-lived caches, avoid logs/debug dumps, and use an HSM/KMS when appropriate to reduce placing key material in the application heap.

## 11. Creating and saving a key entry with a password

With a file-based keystore and an exportable private key, `setKeyEntry` accepts the private key, key password, and certificate chain:

~~~java
keyStore.setKeyEntry(
        "service-signing",
        privateKey,
        keyPassword,
        certificateChain);
~~~

With a secret key entry, the provider may support `setEntry` with `SecretKeyEntry` and `PasswordProtection`:

~~~java
KeyStore.SecretKeyEntry secretEntry =
        new KeyStore.SecretKeyEntry(secretKey);
KeyStore.PasswordProtection protection =
        new KeyStore.PasswordProtection(entryPassword);

try {
    keyStore.setEntry("data-encryption", secretEntry, protection);
} finally {
    try {
        protection.destroy();
    } finally {
        java.util.Arrays.fill(entryPassword, '\0');
    }
}
~~~

Secret key storage support and entry encryption mechanisms depend on store type/provider. Do not use file-based examples to infer that an HSM allows exporting or importing keys the same way.

## 12. Changing the store password

Changing the store password replaces the container's protection credential. For a file-based keystore, the general workflow is:

1. Verify authorization and back up the current state per policy.
2. Load the keystore with the current store password.
3. Write the keystore to a temporary file using the new store password.
4. Reload the temporary file with the new password to verify.
5. Check aliases, certificates, and required key-entry retrieval operations.
6. Replace the old file with the new file using a safe, rollback-capable mechanism.
7. Update the secret manager/configuration so applications use the new password.
8. Revoke the old password and record an audit entry.

Example:

~~~java
KeyStore keyStore = KeyStore.getInstance("JKS");
try (InputStream input = Files.newInputStream(sourcePath)) {
    keyStore.load(input, oldStorePassword);
}

try (OutputStream output = Files.newOutputStream(tempPath)) {
    keyStore.store(output, newStorePassword);
}
~~~

This snippet only illustrates loading and writing. In real deployments, `tempPath` must have strict filesystem permissions, reside on an appropriate filesystem for atomic moves, and the written file must be reloaded to verify before replacement. Changing the store password does not necessarily change individual entry key passwords, especially in JKS.

## 13. Changing an entry's key password

With JKS and an exportable key entry, the typical workflow is:

1. Load the keystore with the store password.
2. Retrieve the key using the old key password.
3. Retrieve the current certificate chain.
4. Rewrite the entry using the new key password.
5. Save the keystore using the store password.
6. Reload and test retrieving the key with the new password.
7. Update the secret source and revoke the old password.

Illustrative example for a private key in file-based JKS:

~~~java
Key key = keyStore.getKey(alias, oldKeyPassword);
if (!(key instanceof java.security.PrivateKey privateKey)) {
    throw new IllegalStateException("Expected a private key");
}

java.security.cert.Certificate[] chain =
        keyStore.getCertificateChain(alias);
if (chain == null || chain.length == 0) {
    throw new IllegalStateException("Certificate chain is missing");
}

keyStore.setKeyEntry(alias, privateKey, newKeyPassword, chain);

try (OutputStream output = Files.newOutputStream(tempPath)) {
    keyStore.store(output, storePassword);
}
~~~

This operation reads the key and writes the entry back with new protection. It is not suitable for non-exportable HSM keys or providers that forbid exporting/reinserting key objects. With PKCS#12, check the provider; `SunPKCS12` typically uses the same password for both the store and key entries, so changing the key password independently cannot be assumed.

Changing a key password is not rotating cryptographic keys. The private key/secret key material remains the exact same key; only the entry protection mechanism changes. If key material is suspected exposed, changing the password does not resolve the compromise. Replace the key and handle old copies per incident response.

## 14. Using keytool to manage passwords

`keytool` is the JDK command-line tool for managing keystores, certificates, and key pairs. The following commands illustrate file-based keystores. Let `keytool` prompt interactively for passwords rather than placing secrets directly on the command line.

Generate a key pair in JKS:

~~~bash
keytool -genkeypair -alias app-signing -keyalg RSA -keysize 3072 -sigalg SHA256withRSA -dname "CN=App Signing" -validity 365 -keystore app-signing.jks -storetype JKS
~~~

List entries:

~~~bash
keytool -list -v -keystore app-signing.jks -storetype JKS
~~~

Change the store password:

~~~bash
keytool -storepasswd -keystore app-signing.jks -storetype JKS
~~~

Change the key password for an alias:

~~~bash
keytool -keypasswd -alias app-signing -keystore app-signing.jks -storetype JKS
~~~

Rename an alias:

~~~bash
keytool -changealias -alias app-signing -destalias app-signing-v2 -keystore app-signing.jks -storetype JKS
~~~

With PKCS#12, changing a key password separately depends on the provider and is typically not supported by `SunPKCS12` like JKS. Options such as `-storepass`, `-keypass`, or `-new` can take secrets directly; avoid using that form in environments with process listings, shell history, or logs. Consult the help output of the exact JDK version and test on a copy before modifying production keystores.

## 15. Choosing strong passwords

A key password must resist guessing and offline attacks if an attacker obtains the keystore file. Choose passwords per organizational policy and key criticality:

- Use long, random passwords unique to each scope that requires separation.
- Avoid dictionary words, project names, usernames, dates, or predictable patterns.
- Never reuse personal login passwords or CI/CD passwords.
- Never store the password in the same file, directory, or backup as the keystore.
- Use a password manager or secret manager with access controls and auditing.
- Have a replacement workflow when credentials are exposed, personnel change, or permissions are revoked.

The strength of password-based encryption also depends on the key derivation algorithm, salt, iteration count, and provider configuration. A long password cannot compensate for a weak algorithm or outdated PBE parameters. Conversely, a strong algorithm cannot protect a file if the password is an easily guessed string.

## 16. Password-based encryption and protection parameters

For file keystores, a password may be used as input to derive an encryption key or verify integrity. The exact mechanism depends on the format:

- Traditional JKS uses a password-based integrity mechanism and a separate PBE mechanism for private key entries.
- PKCS#12 may use password-based encryption for key bags and a MAC to check integrity.
- Providers may choose algorithms, salts, iteration counts, and encodings by version or configuration.

Salts give each protection instance distinct parameters, reducing the effectiveness of precomputed lookup tables. Iteration counts increase the cost of testing each password guess. However, if a file uses legacy algorithms or low iteration counts, plan a migration to a format/provider with stronger modern mechanisms.

Never invent a custom password-derivation algorithm to re-encrypt a keystore. Use supported formats and providers, keep the JDK updated, review cryptographic configurations, and monitor warnings about weak algorithms.

## 17. A password is not authorization

Key passwords are typically static secrets. They do not reliably identify who is using the key and do not provide full workload context. In multi-application, multi-tenant, or multi-operator environments, add:

- IAM or service identity to authenticate workloads.
- Least privilege to restrict aliases, key IDs, and operations.
- Separation between key-usage permissions and export, delete, or policy-change permissions.
- MFA, dual control, or quorum for sensitive administrative operations.
- Auditing recording principal, key ID, operation, timestamp, and outcome.
- Secret manager policies so only approved workloads can retrieve passwords.

If all applications share one key password, revoking one application can force rotating passwords across all applications. Separating keys, entries, and identities by purpose reduces blast radius.

## 18. Managing passwords in applications and CI/CD

Never commit passwords into source code, Dockerfiles, Kubernetes manifests, properties files, or pipeline YAML. Configurations encoded in Base64 are not a security measure; Base64 is merely encoding.

A sound workflow:

1. The workload authenticates to the secret manager with its own identity.
2. The secret manager checks policy, environment, tenant, and access permissions.
3. The workload receives the password over a protected channel with short lifetime.
4. The application opens the keystore and retrieves the right entry.
5. Passwords are cleared from application-managed arrays after use.
6. The secret manager logs access audits; the application never logs passwords.

In CI/CD, avoid passing passwords via command arguments or environment variables if the platform can expose them in process dumps, diagnostics, or logs. Use secret masking and ephemeral credentials supported by the platform; restrict jobs, runners, and who can view logs.

## 19. HSM, PKCS#11, and PINs

With an HSM or smart card, key usage rights are typically controlled by a token login session. The token PIN authenticates a user or role inside the device; it is not necessarily an encryption password for a key entry as in JKS.

Points to note:

- A PIN may open a session granting access to multiple key objects per policy.
- Providers may cache login sessions or keep sessions open until closed.
- HSMs may support separate roles for user, security officer, or backup operator.
- Repeated wrong PIN attempts can lock the token or trigger device lockout protections.
- Some HSMs require dual control/quorum for backup, restore, or policy modifications.
- Non-exportable keys can be used via handles without returning key bytes to the JVM.

Never write PINs in static configs or logs. Use vendor-supported authentication mechanisms, restrict physical/logical device access, and monitor login failures. If the provider supports callbacks or login managers, prefer those mechanisms per official documentation.

## 20. Load or key-retrieval errors caused by wrong passwords

Errors can surface at different stages:

| Stage | Symptoms | Investigation steps |
|---|---|---|
| `KeyStore.load` | `IOException`, integrity error, or format error | Store type, file, store password, provider, and file integrity. |
| `getKey` | `UnrecoverableKeyException` | Alias, key password, entry type, and provider semantics. |
| `getEntry` | `UnrecoverableEntryException` or protection error | `ProtectionParameter`, password, token login, and entry permissions. |
| `KeyStore.store` | `IOException` or provider error | Store password, output path, filesystem permissions, and backend support. |
| HSM login | Login failed, token locked, or session error | PIN, role, slot, token status, and device policy. |

Do not treat every error as a wrong password. Corrupted files, incompatible providers, unavailable tokens, or missing aliases can produce similar errors. Log categorized error codes, operations, aliases/key IDs, and request IDs; never log passwords or key material.

Never retry passwords repeatedly in an automated loop. That can lock tokens, increase load, or trigger denial of service. Use bounded retries and obey lockout policies.

## 21. Changing passwords and atomicity

When changing a store password or key password, avoid modifying a production file directly while applications are reading it. A safe update workflow should:

1. Verify authorization and approvals.
2. Create a protected backup copy per policy.
3. Load the current file with old credentials.
4. Write the new version to a temporary file with minimal permissions.
5. Reload the temporary file with the new credentials.
6. Verify aliases, certificate chains, and test signing/decryption operations with test data.
7. Synchronize the secret manager and workload configuration under a controlled cutover.
8. Replace the file via atomic move if supported by the filesystem.
9. Monitor old instances, rollback windows, and un-updated copies.
10. Revoke old credentials after confirming no valid consumers remain.

If multiple instances share a keystore, have a rollout strategy so one instance does not use the new password while another still uses the old password. Credential rotation and file deployment need clear versioning or state tracking.

## 22. Backup and password recovery

Backing up a keystore without backing up or having a way to recover passwords renders key entries unusable. Conversely, storing passwords beside backups weakens protection.

Best practices:

- Manage passwords in a secret manager or recovery vault with independent controls.
- Separate read access to keystore backups from read access to passwords.
- Define owners, retention, versioning, and credential rotation workflows.
- Test restoring the keystore together with password retrieval in an isolated environment.
- Audit who accessed passwords and who restored entries.
- Never put passwords into manifests, tickets, or backup logs.

For HSM/KMS, recovery typically relies on backend backup/restore procedures rather than recovering a single PIN. Understand token identity, security domains, quorum, and key backup packages.

## 23. Key password, rotation, and incident response

Changing a key password only alters the entry-unlocking credential. It does not generate a new key and does not change the certificate/public key. Distinguish:

| Action | What changes? | When to use? |
|---|---|---|
| Change store password | Credential protecting container | Store password exposed or scheduled credential rotation. |
| Change key password | Credential protecting one entry | Need to separate or rotate an entry's password per provider capability. |
| Rotate key | Generates new key material | Per cryptoperiod, policy, or to reduce old-key exposure risk. |
| Reissue certificate | Issues a new certificate | Certificate expiring, identity change, or new key pair. |
| Revoke certificate | Changes trust status | Private key compromised or certificate no longer valid. |
| Destroy key | Destroys key material and recovery paths | When valid need ends or per incident/destruction policy. |

If a password was exposed but there is no evidence key material was exposed, you may rotate the password and investigate access scope. If the private key/secret key was extracted or used without authorization, changing passwords is insufficient: isolate the key, assess affected data/signatures, rotate/revoke, and handle all copies per procedures.

## 24. Operational example: separating passwords for two private key entries

A Java system uses a JKS holding two private keys: one for TLS and one for document signing. The organization wants the TLS operations team not to have the password for the document-signing key.

Design options:

1. Use separate aliases for TLS and document signing.
2. Have workloads permitted to load the keystore obtain the store password from the secret manager.
3. Store the TLS key password and signing key password in two separate secrets with distinct policies.
4. Only TLS workloads can fetch the TLS secret; only the document-signing service can fetch the signing secret.
5. Only an approved administrative group can modify entries or export keys.
6. Audit secret retrievals and key usage by key ID/alias.
7. Test that TLS workloads cannot retrieve the document-signing key password.

This model only works if the keystore type/provider supports separate passwords per entry. With `SunPKCS12`, design around the provider's shared-password requirement or split keystores/backends; never assume two independent key passwords work as in JKS.

## 25. Common mistakes

- Confusing store password with key password.
- Assuming PKCS#12 always supports separate passwords per private key.
- Using weak passwords because the file sits inside an internal network.
- Putting passwords in source code, command lines, shell history, or logs.
- Storing passwords next to the keystore file with identical access permissions.
- Using long-lived `String` objects for passwords instead of limiting secret lifetimes.
- Thinking clearing a `char[]` array means every memory copy was zeroized.
- Thinking changing a key password rotates the key.
- Thinking revoking a certificate deletes the private key.
- Sharing one password across all entries, environments, and tenants.
- Retrying passwords repeatedly, locking the token/HSM.
- Treating every `load`/`getKey` error as a wrong password.
- Changing passwords while forgetting to update all workloads and backup/DR copies.
- Failing to test reloading the keystore after changing passwords.

## 26. Key password management checklist

Before taking password workflows into production, verify:

- [ ] Store password, key password, token PIN, and recovery credentials are distinguished.
- [ ] Keystore type/provider and actual password semantics are identified.
- [ ] Confirmed whether JKS or PKCS#12 supports password separation as needed.
- [ ] Passwords are strong, unique, and generated from a secure source.
- [ ] Passwords are stored in a secret manager/recovery vault with policies and auditing.
- [ ] Permissions to fetch store passwords and key passwords are separated by workload.
- [ ] Secrets are never hardcoded or passed via command lines/logs.
- [ ] Password `char[]` arrays are cleared in `finally`; zeroization limits are understood.
- [ ] `PasswordProtection` is destroyed after use and checked exceptions are handled.
- [ ] HSM PINs are managed per the device's role/session/lockout policies.
- [ ] Separate procedures exist for changing store passwords vs. key passwords.
- [ ] Key rotation procedures are distinct from password changes.
- [ ] Backup/restore tests include credential recovery.
- [ ] Post-password-change checks exist: `load`, `getEntry`, and cryptographic operations.
- [ ] Auditing, alerting, and credential-compromise handling exist.
- [ ] Synchronized update plans cover all instances, environments, and DR.

Key passwords are part of the entry protection mechanism in Java KeyStore. Using them properly requires understanding provider semantics, separating credentials by protection scope, managing secrets outside source code, and testing change/recovery workflows. When a password is exposed, evaluate whether only the credential or the key material itself was affected; the two scenarios require different key lifecycle actions.
