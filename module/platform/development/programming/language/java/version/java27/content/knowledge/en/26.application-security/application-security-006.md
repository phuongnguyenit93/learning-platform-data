# Managing Keys, Passwords, and Secret Configuration Outside Source Code

Java applications routinely need database passwords, API tokens, encryption keys, private signing keys, or TLS certificates. Placing these values directly in source code, build resources, or public configuration means a single leak of a repository, artifact, or log can let an attacker gain access across multiple systems.

The solution is not merely “moving the secret string to another place.” Proper secrets management requires **secure generation and provisioning, isolated storage, least-privilege permissions, just-in-time access, auditing, expiration, rotation, and revocation**. For encryption keys, you must also preserve the ability to decrypt legacy data during transition windows; for **user** passwords, the storage rule is **salted adaptive hashing**, never storing passwords to be decrypted later.

This lesson belongs to the **Java Application Security** chapter in module **JAVA_VERSION_JAVA27 – Java 27 and related concepts**. It focuses on supported Java SE 27 capabilities (`java.security.KeyStore`, `javax.crypto`, `java.security.SecureRandom`, `SecretKeyFactory`, `PBEKeySpec`, `System.getenv`, `java.nio.file`) and modern operational practices. Deprecated crypto APIs, weak algorithms, hardcoded secrets, and the legacy Java Security Manager are not used in new designs.

## 1. Classify Secret Data Properly Before Choosing a Protection Mechanism

All of the following values are sensitive, yet **they cannot all be handled the same way**:

| Data Type | Examples | Proper Management |
| --- | --- | --- |
| **User login passwords** | Account password | Store a **password verifier** using slow salted hashing; never store plaintext and never need decryption |
| **Service passwords or tokens** | DB password, API token | Secrets manager, workload identity, TTL, and rotation; application retrieves plaintext/token at use time |
| **Symmetric encryption keys** | AES data-encryption key | KMS/HSM or protected keystore; key ID/version and key usage permissions |
| **Asymmetric private keys** | TLS private key, signing private key | KMS/HSM or `KeyStore`/PKCS#12; minimize exporting raw key material |
| **Public keys and certificates** | CA certificate, certificate public key | Not necessarily secret, but authenticity/integrity and proper source trust must be assured |
| **Non-sensitive configuration** | Service URL, port, alias name | Can live in standard config, but never embed secrets in URLs or logs |
| **Short-lived codes/tokens** | OAuth access token, temporary DB credential | Short TTL, least-privilege scope, protected at rest and in transit |

**Distinguish three easily confused cases:** User login passwords must be **unrecoverable from verification data**; API tokens must sometimes be sent verbatim back to the issuer; private keys must perform cryptographic operations, ideally without ever exporting raw material into application memory.

### 1.1. Anti-Pattern Example: Secrets in Code

```java
// DO NOT do this in real applications:
static final String DATABASE_PASSWORD = "example-password";
static final String PAYMENT_API_TOKEN = "example-api-token";
```

The issue is not just someone reading the `.java` file. Those values can persist in Git history, CI copies, code reviews, compiled classes, container images, crash dumps, and distribution artifacts. **Deleting a line in a new commit does not remove the old secret from history or existing copies.**

### 1.2. Secret-Free Configuration Still Needs Proper Trust Levels

A config file can hold **names or references** to secrets without holding their values:

```text
database.host=db.internal
database.user=orders_service
database.password-secret-id=prod/orders/db-password
crypto.active-key-id=orders-data-key-v4
```

These names are **illustrative values**, not live secret IDs. The real secrets manager, IAM, and network decide which application is permitted to read each secret.

## 2. Threat Model and Foundational Principles

Before choosing files, environment variables, or a KMS, ask: **where could an attacker obtain a secret?** Key locations include:

- **Source/repository/history:** hardcoded secrets, pull requests, old commits, and forks.
- **CI/CD:** logs, build caches, job environments, artifacts, and runner permissions.
- **Deployment:** container image layers, manifests, orchestration configs, and volumes.
- **Runtime:** process environments, heap dumps, diagnostic endpoints, exception messages, and profilers.
- **Network:** transmitting secrets without TLS/server authentication or sending to wrong endpoints.
- **Backups/replicas:** copies of secrets and keys retained beyond policy.
- **Personnel/infrastructure:** provisioning accounts with overly broad permissions or missing audits.

Operational principles:

1. **Least privilege:** each service can read/use only the exact secrets it needs; database accounts hold only required privileges.
2. **Separation of duties:** someone who can edit code does not automatically gain access to all production secrets.
3. **Short-lived credentials:** prefer workload identity and short-lived tokens/credentials where infrastructure supports them.
4. **Fail closed:** if a required secret is missing, fail startup cleanly rather than falling back to demo passwords or disabling TLS.
5. **No plaintext exposure:** never print secrets in logs, metric labels, stack traces, query URLs, or exception messages.
6. **Rotation/revocation:** design the ability to swap secrets without editing source code or rebuilding artifacts.
7. **Auditability:** record **who/which request accessed which secret version**, never the secret value itself.

Separating **system secrets** from **non-sensitive behavior configuration** reduces the number of people and tools that must touch high-impact data.

## 3. Choosing a Secret Source: From Environment to KMS/HSM

Common options:

| Source | Best Fit | Limits / Risks to Control |
| --- | --- | --- |
| **Secrets manager** with API and IAM | Production apps, multi-environment, rotation, auditing | Must protect workload identity, access rights, caching, and transport |
| **Workload identity + short-lived tokens** | Cloud/orchestrators with workload identity | Must check audience, expiry, scope, revocation, and renewal policy |
| **Runtime-mounted secret file** | Orchestrators/sidecars injecting files via controlled volumes | File permissions, read-only mounts, cleanup, and file updates |
| **Environment variables** | Simple integrations or constrained environments | Easily exposed via process inspection/logs/dumps/deployments; often hard to live-rotate |
| **PKCS#12 keystore** | Files protecting private keys/certificates or provider-supported secret keys | Must protect keystore password, filesystem, backups, and key-loading rights |
| **KMS/HSM** | High-value keys needing audit / use-only / non-exportable properties | Cost, latency, access permissions, and availability design |
| **Config in repository** | Should hold only **secret names/references**, never values | Still scan to prevent accidental credential embedding |

**Recommendation:** For production applications, prefer a secrets manager and **workload identity** over long-lived password files. Otherwise, protected runtime-injected secret files are an option. Environment variables can be acceptable in tightly controlled deployments, but **never assume they are an impenetrable secret vault**.

### 3.1. Environment Variables: Not Hardcoded, Yet Still Risky

```java
String token = System.getenv("APP_API_TOKEN");

if (token == null || token.isEmpty()) {
    throw new IllegalStateException("Required API token is unavailable");
}
```

Good points: source code holds no token, and the application can deploy across environments with different values.

Points to remember: `System.getenv` returns a **`String` whose contents cannot be actively wiped from the heap**; process environments can be read by diagnostic tools, misconfigurations, or privileged processes. Never log `token`, pass it via command-line arguments, or leak broad environments to child processes.

Commands to set variables in terminals or secret-injection frameworks depend on OS/deployment; **never commit shell commands containing real tokens** to repositories, command histories, or internal docs.

### 3.2. Mounted Secret Files: Keep Files Out of Images and Source

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.io.IOException;

static String readInjectedSecret(Path secretPath) throws IOException {
    String value = Files.readString(secretPath);
    if (value.isEmpty()) {
        throw new IOException("Injected secret is empty");
    }
    return value;
}
```

This snippet only illustrates the file-reading API. The path must come from a **trusted environment**, never arbitrary user input; in production, restrict file permissions, mounts, size, and watch for updates. `Files.readString` creates a `String` that can linger in the heap without deterministic wiping like a mutable buffer.

**Do not blindly call `trim()` or `strip()` on every secret.** A trailing newline or whitespace character may be a meaningful part of the value. If a provider's secret file follows a trailing-newline convention, handle the **confirmed exact format** rather than silently stripping all whitespace.

### 3.3. Secrets Manager and Workload Identity

A deployment flow should look like:

```text
    Java service at runtime
             |
     Workload identity
             |
      IAM/Policy check
             |
             v
       Secrets manager
             |
    Version / lease / TTL
             |
             v
      Used strictly within
      authorized scope
```

A secrets manager does not automatically become secure if one service account can read all secrets. Scope exact secret names, versions, environments, namespaces, and audit events. SDK APIs for calling a secrets manager **are not part of Java SE**; specific code depends on the vendor and vetted library.

## 4. Configuration Design: Separating Secret References from Secret Values

Instead of letting business code know where secrets live:

```java
interface ApiCredentialProvider {
    String currentToken();
}
```

An application can have implementations fetching tokens from a secrets manager, file, or environment. However, **do not build an abstraction merely to hide lifecycle issues**: specify whether the provider returns fresh values upon rotation or caches old ones, when it refreshes, how it behaves during transient secrets manager outages, and what happens to in-flight requests.

Non-secret configuration can contain only:

```text
payment.endpoint=https://payments.example.invalid
payment.credential-reference=prod/payments/credential
payment.request-timeout-ms=3000
```

`payment.credential-reference` is a **reference** for the secrets manager, not the token itself. Frameworks may support custom placeholder substitution syntax, but **Java SE does not automatically expand placeholders** inside `.properties` or YAML files; do not rely on interpolation that does not exist in the standard library.

### 4.1. Avoid Dangerous Fallbacks

Do not write:

```java
// Wrong: if production misses configuration, it falls back to a demo secret.
String password = System.getenv().getOrDefault(
        "APP_DB_PASSWORD", "test-password");
```

Replace with fail-closed logic:

```java
String password = System.getenv("APP_DB_PASSWORD");
if (password == null || password.isEmpty()) {
    throw new IllegalStateException("Database credential not configured");
}
```

If an application has a development mode **intentionally lacking a database**, express it via an **explicit feature flag / test profile** rather than silently switching modes when a secret is missing.

## 5. Managing Encryption Keys Differs from Managing User Passwords

**Encryption keys** directly encrypt/decrypt or sign/verify data. Deleting a required key before legacy data is migrated can render old data unreadable. **User passwords** verify identity: the system should never retain a recoverable copy of the password for comparison.

| Operation | Encryption / Signing Key | User Password |
| --- | --- | --- |
| Stored data | Protected key material, key reference/ID | Salt + password verifier + algorithm/cost/version |
| Need to recover plaintext? | May need to **use the key** for decrypt/sign, ideally without exporting it | **No** |
| Rotation | New key for new encrypt/sign; retain old keys as needed to decrypt/verify | Rehash on login/password change; do not force arbitrary periodic user password resets |
| Access protection | KMS/HSM/KeyStore, distinct permissions for `encrypt`/`decrypt`/`sign` | Database verifier, rate limiting, authentication controls |
| Exposure impact | Can expose encrypted plaintext or enable forged signatures | Creates offline guessing risk if verifiers are stolen |

Never try to “encrypt user passwords and decrypt them at login,” or “hash an AES key and use the hash as a key” without proper KDF and key lifecycle design.

## 6. Generating Random Keys Properly with JCA/JCE

Java SE provides `java.security.SecureRandom` and `javax.crypto` APIs. For software-managed AES keys, use `KeyGenerator` instead of memorable strings:

```java
import java.security.SecureRandom;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;

KeyGenerator generator = KeyGenerator.getInstance("AES");
generator.init(256, new SecureRandom());
SecretKey dataKey = generator.generateKey();

// Never print dataKey.getEncoded(); never commit key material.
```

`SecureRandom` is the randomness source for cryptographic purposes. `java.util.Random` and `Math.random()` are **not** suitable for generating secret tokens, keys, or salts safely.

**Distinction to keep in mind:** Software-generated keys inside a JVM may appear in process memory; they cannot be called *non-exportable*. When high protection is required, use a KMS/HSM or provider that generates and uses keys without returning raw key material to the application.

### 6.1. Key ID, Key Purpose, and Metadata

Every key should have metadata so the right key is selected:

- **Purpose:** encrypt/decrypt, sign/verify, MAC; do not reuse a key across unrelated purposes.
- **Owner/scope:** service, tenant, environment, data category.
- **Key ID/version:** e.g., `orders-data-v4`, not the raw key material.
- **Created/activated/deactivated/retired:** lifecycle timestamps.
- **Access policy:** who can invoke each operation, not merely read the entire key.

**Key IDs can be stored alongside ciphertext** to select the right key version on decryption; raw key material must reside in a separately protected store.

## 7. `KeyStore` and PKCS#12: Storing Private Keys, Certificates, and Secret Keys

`java.security.KeyStore` is an abstraction for managing named entries (**aliases**). A keystore can hold:

| Entry | Data |
| --- | --- |
| `KeyStore.PrivateKeyEntry` | Private key and certificate chain |
| `KeyStore.SecretKeyEntry` | A provider-supported secret key |
| `KeyStore.TrustedCertificateEntry` | Trusted certificate |

The **`PKCS12`** type is required to be supported by modern Java platforms. For new systems needing file-based keystores, prefer PKCS#12 rather than defaulting to legacy formats just because historical examples used them.

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;

static KeyStore openPkcs12(
        Path path, char[] storePassword) throws Exception {

    KeyStore store = KeyStore.getInstance("PKCS12");
    try (InputStream in = Files.newInputStream(path)) {
        store.load(in, storePassword);
    }
    return store;
}
```

This code must run in an environment with a **real keystore file** and a password supplied over a protected channel. For sensitive data, production APIs should declare specific exceptions rather than catching and printing raw stack traces that may leak implementation details.

### 7.1. Never Store a Keystore and Its Password Together Unprotected

If `application.p12` is committed to a repository and its password also sits in `application.properties` in the same repository, “wrapping keys in PKCS#12” **provides no meaningful security boundary against anyone able to read both**.

Keystores need strict filesystem/mount permissions, backups, and an independent password retrieval mechanism (secrets manager, protected runtime input, HSM/provider). A PKCS#12 file does not automatically deliver the auditing, rotation, or least-privilege controls of a centralized KMS.

### 7.2. Reading Keys by Alias Without Printing Key Material

```java
import java.security.Key;
import java.security.KeyStore;

Key key = store.getKey("orders-data-v4", keyPassword);
if (key == null) {
    throw new IllegalStateException("Required key alias is missing");
}
```

`store` and `keyPassword` come from the prior loading step. `KeyStore.getKey` retrieves the key by alias and entry protection credentials. Never call `key.getEncoded()` for debugging or logging; many keys in HSMs/KMSes disallow exporting raw key material.

With `KeyStore.PasswordProtection`, call `destroy()` when done if using a destroyable protection object. For `char[]`, you can zero the application-owned input buffer after use, though that **does not guarantee wiping every copy** that may exist inside the JVM or provider.

## 8. KMS/HSM and Envelope Encryption

When encrypting important data at service scale, a common architecture is **envelope encryption**:

```text
                  Key Management Service
                    Master / KEK key
                          |
                wrap / unwrap data key
                          |
                          v
                Encrypted data key
                          |
      +-------------------+------------------+
      |                                      |
      v                                      v
   Ciphertext                           Key version
   + nonce/tag                           / key ID
      |
      v
   Database / object storage
```

- **KEK (Key Encryption Key):** master key protected inside KMS/HSM; policy dictates who may wrap/unwrap.
- **DEK (Data Encryption Key):** data encryption key; can be generated per object/batch and wrapped by the KEK.
- **Ciphertext envelope:** stores ciphertext, decryption parameters (nonce, tag), wrapped DEK, key ID/version, and format version.

When using an authenticated encryption algorithm like **AES-GCM**, every encryption must use a **non-repeating nonce/IV with the same key** per the algorithm's rules. Reusing a nonce under the same AES-GCM key can severely compromise confidentiality and authenticity; never use a fixed constant or a counter that resets without a strategy.

Never write your own encryption library or envelope protocol from scratch when vetted KMS/provider SDKs exist. **Base64 is only representation encoding**, not security encryption; a wrapped key also does not replace access control on the master key.

## 9. User Passwords: Salted Adaptive Hashing, Not Encrypt-and-Decrypt

A user's password is entered for **verification**, never for the system to send back in plaintext. For each account, store a **password verifier** generated with a password hashing algorithm having high compute/memory cost and a **distinct random salt**.

```text
Registration:

  Password submitted over protected channel
                  |
          Distinct random salt
                  |
   Password hashing algorithm + cost
                  |
                  v
       [algorithm, cost, salt, hash]
                  |
               Database

Login:

  Candidate password + stored salt + cost
                  |
          Compute new verifier
                  |
     Controlled hash comparison
                  |
           Verify match / mismatch
```

Do not write:

```java
// Never use plain SHA-256 to store user passwords:
// MessageDigest.getInstance("SHA-256").digest(passwordBytes);
```

Ordinary fast hashes like SHA-256 lack appropriate cost-scaling mechanisms against offline brute force. Use **Argon2id** for new systems when a trusted implementation is available; consider **scrypt** where appropriate. If a pure-JDK provider solution or FIPS/compatibility requirement dictates, **PBKDF2-HMAC-SHA256** remains supported when configured with sufficient parameters.

### 9.1. Which Algorithms Are Available in Java SE 27?

| Algorithm | In Java SE 27 / JDK | Notes |
| --- | --- | --- |
| `PBKDF2WithHmacSHA256` | Available via `SecretKeyFactory` with supporting provider | Practical path for pure-JDK examples; requires salt and work factor |
| `Argon2id` | **Not a standard built-in API/algorithm by default in Java SE** | Use a vetted, maintained library or provider |
| `scrypt` | **Not a JCA standard name guaranteed across all Java SE JVMs** | Check specific provider/library |
| Plain `SHA-256` | In JDK, but **unsuitable** for password storage | Too fast against offline guessing |
| Plain `MD5`/`SHA-1` | Do not pick for new password verifiers | Algorithms/applications fail modern standards |

Per the OWASP Password Storage Cheat Sheet at the time of writing, the minimum recommended iteration count for `PBKDF2-HMAC-SHA256` is **600,000 iterations**. That is not a permanent constant: monitor OWASP updates, benchmark on real hardware/traffic, and raise cost when appropriate. With `Argon2id`, tune memory, time, and parallelism—not just an iteration count.

### 9.2. Why Does a Salt Not Need to Be Hidden?

A salt must be:

- Generated via `SecureRandom`.
- Sufficiently long, e.g., **16 bytes** for new records.
- Distinct across password records with negligible collision probability.
- Stored **alongside verifier metadata** for later verification.

A salt is not a “second password” and its role is not secrecy. If a **pepper** is implemented, it is an additional secret that **must be protected outside the database** (typically via KMS/HSM/secrets manager) and carries its own rotation/recovery concerns; do not simply prepend a hardcoded string to passwords and call it a complete solution.

### 9.3. Verifiers Must Be Versioned and Carry Work Factors

Instead of storing only `hash`, records should contain:

```text
algorithm | version | cost parameters | salt | derived hash
```

When increasing cost or switching algorithms, the application can recognize legacy records and **rehash after a successful authentication** (or through an appropriate update workflow). You do not need to force every user to change their password merely to raise cost if a proper rehash mechanism exists.

## 10. PBKDF2 Example with `PBEKeySpec`, `SecretKeyFactory`, and `SecureRandom`

This is an **illustrative password-hashing implementation**, not a complete authentication system. It uses `PBKDF2WithHmacSHA256`, per-record salts, and an explicit iteration count:

```java
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.PBEKeySpec;

final class PasswordDerivation {
    private static final SecureRandom RNG = new SecureRandom();
    static final int ITERATIONS = 600_000; // Review against current policy.
    static final int KEY_BITS = 256;

    static byte[] newSalt() {
        byte[] salt = new byte[16];
        RNG.nextBytes(salt);
        return salt;
    }

    static byte[] derive(
            char[] password, byte[] salt, int iterations)
            throws GeneralSecurityException {

        PBEKeySpec spec = new PBEKeySpec(
                password, salt, iterations, KEY_BITS);
        try {
            SecretKeyFactory factory =
                    SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256");
            return factory.generateSecret(spec).getEncoded();
        } finally {
            spec.clearPassword();
        }
    }

    private PasswordDerivation() {}
}
```

Key points:

- `SecureRandom` generates a fresh salt for **every password record**.
- `PBEKeySpec` accepts `char[]` instead of forcing a new `String` from the password; it copies the required data per its API contract.
- `clearPassword()` clears `PBEKeySpec`'s internal copy after use; the caller still manages the original `char[]`.
- `SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256")` requires provider support; test on the real target runtime.
- `getEncoded()` returns a `byte[]` containing the **password verifier**; it is not a plaintext password. Still protect the database, restrict read permissions, and guard against offline guessing if leaked.
- `ITERATIONS` must be **stored with the record**. When raising the work factor, never compare using the new count directly against legacy hashes without reading stored metadata.

**Never share a single salt or derived hash across two users** as a “global key.” Never downgrade `PBKDF2WithHmacSHA256` to `PBKDF2WithHmacSHA1` just to match old examples; for new systems, choose a supported algorithm meeting current security policies.

### 10.1. Verifier Comparison and Execution Timing

When verifying:

```java
import java.security.MessageDigest;
import java.util.Arrays;

byte[] candidateHash =
        PasswordDerivation.derive(candidate, savedSalt, savedIterations);
try {
    boolean matches = MessageDigest.isEqual(savedHash, candidateHash);
} finally {
    Arrays.fill(candidateHash, (byte) 0);
}
```

`candidate`, `savedSalt`, `savedIterations`, and `savedHash` here represent variables obtained from the login flow and stored verifier record. `MessageDigest.isEqual` compares byte arrays with better timing properties than stopping at the first differing byte; **it does not replace** rate limiting, abuse detection, and controlling differences across error paths.

For login endpoints, hashing is resource-intensive. Protect against floods of verification requests, apply rate limiting/abuse detection, and bound record formats/sizes on parse. Never let an arbitrary user-supplied hash record dictate huge iteration counts that cause server denial of service.

### 10.2. `char[]` Is Not Perfect Secret Erasure

Java allows:

```java
char[] password = console.readPassword();
try {
    // Verify password or pass immediately to a char[]-accepting API.
} finally {
    java.util.Arrays.fill(password, '\0');
}
```

This **illustrative snippet** is valid only when `console` exists and `readPassword()` returns non-`null`. Clearing `char[]` shrinks the lifetime of the original buffer owned by the application; **it cannot guarantee** erasing copies inside drivers/providers, heap dumps, JVM strings, or native memory.

In web applications, the framework may already have constructed a `String` from the request body before invoking your code. Never claim “avoiding `String` makes passwords unreadable in memory.” What matters is minimizing copies and lifetime, never printing sensitive data, restricting heap dumps, and running securely.

## 11. User Password Policies Differ from Service Secret Rotation Policies

A **user** password is a type of authenticator. Under modern NIST SP 800-63B-4 guidance:

- Do not automatically force users to **change passwords periodically** when there is no evidence of compromise or specific justified requirement.
- Do not impose rigid composition rules like “must include uppercase, digits, and special characters” without accommodating long passwords, passphrases, and blocklists.
- Protect password submission over a secure authentication channel; check password strength and breached-password lists per system policy.
- For **password-only authentication**, NIST sets higher minimum length requirements than multi-factor authentication; apply according to assurance level and current policy.
- Password verifiers must be stored with a salted, appropriately costed scheme—never plaintext or fast hashes.

Conversely, **service credentials**, API tokens, and cryptographic keys may require **automatic expiration, scheduled rotation, and immediate revocation upon exposure**. Never mechanically apply the user rule “do not force periodic changes” to long-lived service API keys.

### 11.1. Never Implement Password Reset by Sending the Old Password

Because the system never stores decryptable passwords, a reset workflow must **set a new verifier** after appropriate identity verification/authorization. Never offer a “view current password” feature from the database; if viewing it is possible, the system is storing something it must eliminate.

## 12. Secrets Lifecycle: Create, Provision, Use, Rotate, and Revoke

Every secret has a lifecycle:

```text
Secure creation
    |
    v
Register metadata / ownership
    |
    v
Provision to authorized workload
    |
    v
Read / use in minimal scope
    |
    +---- Monitor usage / audit
    |
    v
Rotate / renew lease
    |
    +---- Update consumers & verify
    |
    v
Revoke / retire / destroy per retention
```

Requirements:

1. **Creation:** use a proper generator with purpose-appropriate entropy; never pick passwords like system-name + date.
2. **Provisioning:** grant to workloads via IAM/secrets manager or a controlled secure channel.
3. **Use:** keep in memory only when needed; never put into message buses, logs, metrics, or exceptions.
4. **Rotation:** stage the new secret, let consumers switch, verify operation, then invalidate the old secret within a controlled window.
5. **Revocation:** if compromise is suspected, revoke rapidly without waiting for normal rotation cycles.
6. **Backup/recovery:** remember old encrypted data still depends on old keys; key material backups must be protected at least as strictly as the data itself.
7. **Auditing:** record who accessed which secret ID/version, outcome, and timestamp; never record the secret value.

### 12.1. API Token Rotation with Overlap Windows

For systems allowing two active versions simultaneously:

```text
Phase A: v1 active, v2 not yet issued
Phase B: issue v2; new consumers use v2
Phase C: monitor consumers still using v1
Phase D: revoke v1 after confirming cutover
```

Not every provider permits two tokens active at once. If only one token is allowed, plan a cutover compatible with system capabilities, safe retries, and fallback that **never reuses a revoked secret**.

### 12.2. Encryption Key Rotation Differs from Token Rotation

When transitioning from `key-v3` to `key-v4`:

- **Encrypt new data with v4** once activated.
- **Decrypt old data with v3** as long as needed, guided by the key ID stored alongside ciphertext.
- Re-encrypt/migrate old data if policy requires.
- Disable/delete `v3` only after no valid data requires it and backups/recovery have been verified.

Never delete an old key immediately upon creating a new one only to discover backups or historical data can no longer be decrypted.

### 12.3. Dynamic Credentials

A secrets manager can issue **short-leased database credentials**, then renew or revoke them. When leases expire, the application must know how to refresh secrets, open new connections, and drain connections holding old credentials per pool/driver mechanics.

Never assume `System.getenv("DB_PASSWORD")` updates automatically when a secrets manager rotates a value. Process environments are normally fixed at launch; runtime reloading must be **explicitly designed**.

## 13. When to Load Secrets: Startup, Request Time, or Background Refresh?

| Loading Strategy | Benefits | What to Control |
| --- | --- | --- |
| **Startup-only** | Simple; fail-fast before serving traffic | Rotation usually requires restart/redeploy |
| **On-demand** | Can fetch latest value when needed | Adds latency/dependency coupling; avoid calling secret store for every byte |
| **Cached + refresh** | Balances speed and freshness | TTL, stale-cache policy, concurrent synchronization, refresh error handling |
| **Provider/KMS use-only** | Never exports raw keys | Rate limits, latency, quotas, IAM, fallback plan if KMS is unavailable |

Choose based on uptime requirements, rotation frequency, and sensitivity. Never cache plaintext secrets **indefinitely**, yet also avoid hammering the secret store thousands of times per request if unnecessary and a bottleneck.

### 13.1. Never Leak via Logs or Exceptions

```java
try {
    String secret = credentialProvider.currentToken();
    sendAuthorizedRequest(secret);
} catch (CredentialUnavailableException ex) {
    // Never print the secret value or full configuration contents.
    logger.warn("Credential unavailable for payment integration");
    throw ex;
}
```

The snippet above illustrates a pattern; `credentialProvider`, `sendAuthorizedRequest`, `CredentialUnavailableException`, and `logger` are application/framework components, not standard APIs to copy verbatim.

Do not write:

```java
// Dangerous if exceptions or configs contain tokens:
// logger.error("Failed with token {}", token);
// throw new IllegalStateException("Bad credential: " + password);
```

Redaction must be tested across **HTTP clients, logs, tracing, APM, error reporting, and crash dumps**; simply avoiding `System.out.println(secret)` is not enough.

## 14. CI/CD, Container Images, and Repositories

To keep secrets genuinely **outside source code**, control the entire pipeline:

- Never bake secrets into `Dockerfile` via fixed `ARG`/`ENV`; values can persist in image layers, build metadata, or pipeline logs.
- Never bake `.env`, keystore passwords, or credentials files into final container images.
- For CI jobs, issue secrets by **job identity** and only to jobs that need them; block untrusted PRs/forks from accessing production secrets.
- Never echo secret variables via shell tracing or print full HTTP headers.
- Run secret scanning pre-commit and across repositories, scanning artifacts and images as well where infrastructure supports.
- For mounted files, set strict permissions/ownership, mount read-only when appropriate, and constrain paths readable by the workload.
- Protect backups, caches, test reports, and crash dumps at the same sensitivity level.

`.gitignore` only prevents untracked files matching a pattern from being staged in Git; it **does not erase** previously committed contents and does not replace secret scanning or IAM. If a secret ever appeared in a commit, treat that secret as potentially compromised.

### 14.1. Kubernetes or Orchestrator Configs Do Not Guarantee Security by Themselves

An orchestrator can deliver secrets via environment variables or volumes. The delivery mechanism **does not automatically mean** secrets are encrypted securely at rest, absent from audits/logs, or readable only by authorized parties.

Evaluate backend encryption at rest, RBAC/identity, mount permissions, segmentation, and rotation. Where appropriate, integrate external secrets managers/CSI/sidecars per your platform's recommendations.

## 15. Secret Exposure Detection and Incident Response

When a real token, key, or password surfaces in Git, logs, or tickets:

1. **Contain and scope exposure:** secret type, privileges, environments, and affected systems.
2. **Revoke/rotate as soon as possible** per incident response procedures; block further use of old credentials.
3. **Generate and distribute new secrets** over a protected channel, update consumers, and verify operation.
4. **Inspect audit logs** to identify anomalous usage.
5. **Purge leaked copies** from logs, artifacts, caches, documentation, and VCS history per organizational policy, **never treating history rewriting as a substitute for revocation**.
6. **Harden against recurrence:** add detectors, narrow permissions, and tighten lifecycles.

For a compromised **encryption key**, impact can extend beyond future requests: historical data encrypted under that key may need assessment, re-encryption, or updated protection strategies. For signing keys, previously issued signatures/tokens may need invalidation or review.

Never paste suspected leaked secrets into public analysis tools, issue trackers, or unauthorized chats; use organization-approved incident-response channels instead.

## 16. Java Pattern: Loading Secrets from a Runtime-Provisioned File

For deployments providing a secret file from an orchestrator or sidecar, business code should not know secret values at build time. A simple abstraction can accept a **path provisioned by a trusted environment** and open the file only when needed:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.Objects;

final class FileSecretSource {
    private final Path path;

    FileSecretSource(Path path) {
        this.path = Objects.requireNonNull(path);
    }

    byte[] readBytes() throws IOException {
        // Illustrative limit; real files must be controlled by trusted deployment.
        long size = Files.size(path);
        if (size == 0 || size > 64 * 1024) {
            throw new IOException("Invalid secret file size");
        }
        byte[] secret = Files.readAllBytes(path);
        if (secret.length == 0 || secret.length > 64 * 1024) {
            Arrays.fill(secret, (byte) 0);
            throw new IOException("Invalid secret file content size");
        }
        return secret; // Caller owns buffer and must wipe when finished.
    }
}
```

Usage:

```java
byte[] secret = source.readBytes();
try {
    // Pass via byte[]-supporting API; never print/log secret.
    consumeSecret(secret);
} finally {
    Arrays.fill(secret, (byte) 0);
}
```

`source` and `consumeSecret` are placeholder components. In particular, **never treat the size-checking code above as a security sandbox if a user can alter the path**: checking `Files.size` before reading is subject to races, symlinks, or content swaps; paths and mounts must be protected at the deployment layer.

If a library accepts only `String`, you may have to decode the secret bytes into a string to use it. That creates an extra copy that cannot be actively erased; manage scope and lifetime, and never pretend zeroing `byte[]` guarantees erasing every representation.

### 16.1. File Permissions and Secret Refresh

Look beyond `readBytes()`:

- Only processes/software with the right identity should have read permission on the file.
- Mount secrets to dedicated paths rather than sharing across unrelated workloads.
- Exclude secret files from backups or public artifacts; define clear backup policies.
- When secrets update via atomic file replacement or orchestrator-specific mechanisms, the application must **re-read/refresh** per the chosen contract.
- If the secret file is missing or unreadable, **fail closed**; never look for a default secret in source.

## 17. PKCS#12 Pattern: Receiving Passwords Out-of-Band and Reading Keys by Alias

When a private/secret key stored in a provisioned keystore file is needed, separate the **keystore location** (non-secret) from the **keystore password** and **entry password**.

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.Key;
import java.security.KeyStore;

static Key readRequiredKey(
        Path keystoreFile,
        char[] storePassword,
        char[] keyPassword,
        String alias) throws Exception {

    KeyStore store = KeyStore.getInstance("PKCS12");
    try (InputStream in = Files.newInputStream(keystoreFile)) {
        store.load(in, storePassword);
    }

    Key key = store.getKey(alias, keyPassword);
    if (key == null) {
        throw new IllegalStateException("Required key alias not found");
    }
    return key;
}
```

This example **never hardcodes** passwords; the caller fetches them from a secrets manager, interactive console, or protected provisioning channel, and wipes the input `char[]` buffers when done. Implementations may support or restrict separating entry passwords from store passwords; test with the real provider and format.

**Do not write:**

```java
// Never read real passwords from files in the repository:
// char[] password = "changeit".toCharArray();
// KeyStore store = KeyStore.getInstance("JKS");
```

`"changeit"` here is solely an example string illustrating an anti-pattern, **not a safe default value** for applications. Choose the appropriate keystore type; in new file-based code, PKCS#12 is the format guaranteed to be supported by the platform.

### 17.1. TLS Keystores Differ from Truststores

In TLS connections, you may need:

- **Client/server keystore**: holds private key and certificate chain for TLS identity.
- **Truststore**: holds trusted CAs/certificates used to **verify peers**.

A truststore does not necessarily contain secrets, yet **altering trust anchors** is highly sensitive. Never disable certificate validation or hostname verification to “fix” configuration errors; fix the trust chain, certificate identity, and TLS configuration at the source.

A `KeyStore` holding a private key does not by itself configure an entire `SSLContext` or network access control. TLS setup still requires appropriate `KeyManager`/`TrustManager` instances and validation policies.

### 17.2. Prefer Signing/Decrypting Inside HSM/KMS When Policy Requires

A particularly critical private key can be used via a KMS/HSM provider without allowing the application to call `getEncoded()`. If a service only needs to **sign a payload**, grant `sign` permission rather than **read/export key** permission. This shrinks the blast radius if the application process is compromised, though you still must protect signing API access and enforce quotas.

## 18. Defense in Depth Across the Deployment Environment

| Layer | Question | Controls |
| --- | --- | --- |
| Source/build | Are secrets in Git or images? | No hardcoding, secret scanning, exclude from artifacts |
| Identity | Who gets the secret? | Workload identity, least-privilege IAM, and auditing |
| Storage | Where does the secret live? | KMS/HSM/secrets manager/protected volume, encryption at rest |
| Network | Where does the secret travel? | TLS with proper peer verification, egress restrictions |
| Runtime | How long is the secret in memory? | Short scope, avoid logs/heap dumps, minimize copies |
| Application | What does code do if a secret is missing? | Fail closed, never use demo fallbacks |
| Rotation | When a secret changes, how does the app react? | TTL/cache refresh, versioned credentials, and cutovers |
| Incident | If a secret leaks, can it be revoked immediately? | Revoke, rotate, audit, and impact-check procedures |
| Backup | Are backed-up data/keys still protected? | Dedicated permissions, key retention, and recovery drills |

### 18.1. Prefer Identity Over Static Credentials When Possible

If infrastructure supports managed identities, workload federation, or short-lived tokens, the application can exchange **identity-based access** for a token without keeping a static DB password stored for months in repositories or deployments.

This does not eliminate all risk: someone compromising the workload identity or an active token can still act within granted scopes. Appropriate audience/scope policies, TTLs, auditing, and egress controls remain essential.

### 18.2. Balancing Availability and Security

When the secrets manager fails:

- **Never** fall back to a secret hardcoded in source.
- You may use a **still-valid cached value** if policy permits, but never extend an expired or revoked secret indefinitely.
- Monitor errors and improve secret provider resilience per SLOs.
- For KMS, design bounded retry/backoff to avoid thundering-herd storms against key management systems.

Failing closed may temporarily pause a feature, yet sometimes that is mandatory to prevent unauthorized access or using invalidated keys.

## 19. Standalone `Demo.java` Example: No Hardcoded Secrets and Password Hashing

The following example uses **only Java SE 27 APIs**. It has two independent parts:

1. If the `DEMO_SECRET_FILE` environment variable is set, it reads an external secret file outside source and **reports only success**, never printing the value.
2. If running in an interactive terminal, it reads a password via `Console.readPassword`, generates a salt with `SecureRandom`, derives a verifier with PBKDF2, and verifies a second password entry.

If neither the file is configured nor an interactive console is present, the program **still runs**, skipping parts lacking input. There are no default passwords or tokens inside the source code.

```java
import java.io.Console;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.PBEKeySpec;

public class Demo {
    private static final SecureRandom RNG = new SecureRandom();
    private static final int ITERATIONS = 600_000;
    private static final int KEY_BITS = 256;

    private static byte[] derive(char[] password, byte[] salt)
            throws GeneralSecurityException {

        PBEKeySpec spec = new PBEKeySpec(
                password, salt, ITERATIONS, KEY_BITS);
        try {
            SecretKeyFactory factory = SecretKeyFactory.getInstance(
                    "PBKDF2WithHmacSHA256");
            return factory.generateSecret(spec).getEncoded();
        } finally {
            spec.clearPassword();
        }
    }

    private static void demonstrateExternalFile() throws Exception {
        String name = System.getenv("DEMO_SECRET_FILE");
        if (name == null || name.isBlank()) {
            System.out.println("External secret file not configured.");
            return;
        }

        // Path provisioned by trusted deployment, never from a web request.
        Path path = Path.of(name);
        if (Files.size(path) == 0 || Files.size(path) > 64 * 1024) {
            throw new IllegalStateException("Invalid external secret file");
        }

        byte[] secret = Files.readAllBytes(path);
        try {
            if (secret.length == 0 || secret.length > 64 * 1024) {
                throw new IllegalStateException("Invalid secret size");
            }
            System.out.println("External secret loaded (value withheld).");
        } finally {
            Arrays.fill(secret, (byte) 0);
        }
    }

    private static void demonstratePassword() throws Exception {
        Console console = System.console();
        if (console == null) {
            System.out.println("No interactive console; password demo skipped.");
            return;
        }

        char[] first = console.readPassword("Create demo password: ");
        char[] second = null;
        byte[] storedHash = null;
        byte[] candidateHash = null;

        try {
            if (first == null || first.length == 0) {
                System.out.println("No password provided; demo skipped.");
                return;
            }

            byte[] salt = new byte[16];
            RNG.nextBytes(salt);
            storedHash = derive(first, salt);

            second = console.readPassword("Repeat demo password: ");
            if (second == null) {
                System.out.println("No verification password; skipped.");
                return;
            }

            candidateHash = derive(second, salt);
            boolean matches =
                    MessageDigest.isEqual(storedHash, candidateHash);

            System.out.println("Password verification: " + matches);
            // Demo does not persist the verifier; production must store
            // algorithm/version/iterations/salt/hash securely.
        } finally {
            if (first != null) Arrays.fill(first, '\0');
            if (second != null) Arrays.fill(second, '\0');
            if (storedHash != null) Arrays.fill(storedHash, (byte) 0);
            if (candidateHash != null) Arrays.fill(candidateHash, (byte) 0);
        }
    }

    public static void main(String[] args) throws Exception {
        demonstrateExternalFile();
        demonstratePassword();
    }
}
```

Compile and run:

```shell
javac Demo.java
java Demo
```

Without `DEMO_SECRET_FILE` and when run in an environment without a console:

```text
External secret file not configured.
No interactive console; password demo skipped.
```

When run in a real terminal and entering the same password twice, the second part prints:

```text
Password verification: true
```

The program **does not print passwords, salts, or secret values**. If the two inputs differ, `Password verification: false`. Checking `Files.size` and reading bytes illustrates a **deployment-managed path**, not a way to accept arbitrary user paths.

**Demo scope:** there is no account database, login throttling, brute-force defense, Argon2id provider, secrets manager SDK, verifier persistence, KMS, or real data encryption. Those components must be added and tested according to product architecture and security policy.

## 20. Common Implementation Mistakes

| Practice | Why It Is Risky | Fix |
| --- | --- | --- |
| Putting passwords, API keys, or private keys in `static final String` | Secrets live in source, builds, and Git history | Inject from secrets manager, KMS, or runtime mount |
| Committing `.env` files or keystore passwords to Git | Unintended broad secret distribution | Protected runtime configuration |
| Baking secrets into fixed `Dockerfile ENV/ARG` | Can persist in image layers/metadata | Inject at runtime, never bake into images |
| Treating environment variables as completely secret | Can leak via process inspection, dumps, or logs | Prefer secrets manager/mounts and least privilege |
| Wrapping secrets in Base64 in YAML | Base64 is reversible, not confidentiality | Real secret storage/encryption |
| Storing keystore file and password in the same repository | Anyone reading the repo gets both | Independently protect keystore and unlock credential |
| Storing user passwords in decryptable form | DB/key leak exposes plaintext passwords | Slow salted password hashing |
| Storing passwords with plain `SHA-256` | Offline guessing is far too fast | Argon2id or PBKDF2 with proper cost |
| Using one fixed salt across all accounts | Enables precomputation/shared cracking effort | Unique random salt per verifier |
| Using `java.util.Random` for keys/tokens | Not a cryptographic entropy source | `SecureRandom` / `KeyGenerator` |
| Using an AES key and fixed IV/nonce in AES-GCM | Severe confidentiality/integrity loss risk | Unique nonce per key; use vetted libraries/providers |
| Inventing XOR or ECB “encryption” | Lacks integrity protection or leaks patterns | Modern AEAD like AES-GCM via suitable provider |
| Immediately deleting all old keys on rotation | Old encrypted data becomes undecryptable | Versioned keys, migration, and key-retention policies |
| Logging raw tokens or exceptions carrying credentials | Leaks via logging/APM/tracing | Redaction, output controls, and auditing |
| Disabling TLS/certificate validation when calling secret stores | Enables endpoint spoofing or eavesdropping | Verify peer and trust chain properly |
| Hardcoding fallback `"test-password"` when secrets are missing | Production may boot with weak secrets | Fail closed |
| Using `.gitignore` alone to “fix” committed secrets | Git history and copies still exist | Revoke/rotate and remediate exposed copies |
| Implementing password reset by reading back old plaintext | Indicates a broken verifier design | Verify identity then issue a new verifier |
| Granting one IAM role access to every secret | Enlarges blast radius if one workload is compromised | Least privilege per service and purpose |
| Assuming `char[]` erases every trace of a password | Providers/heap may hold copies | Shrink scope and copies, harden runtime |

## 21. Pre-Deployment Review Checklist

1. **Are user passwords, service credentials, and cryptographic keys clearly separated?** Do not apply the same handling to all three.
2. **Are source, repositories, builds, and container images completely free of real secrets?**
3. **Does runtime receive secrets via authorized identity or protected channels?** No secret fallbacks in source.
4. **Are IAM permissions scoped by workload, environment, secret ID, and action?**
5. **Are mechanisms in place for rotation/revocation, auditing, and secret-leak response?**
6. **Are user passwords stored as salted adaptive password verifiers?** Are algorithm/cost/version included for upgrades?
7. **Are `SecureRandom` and proper key generation used?** No `Random` or predictable strings.
8. **Are critical keys kept in KMS/HSM/protected keystores?** With key IDs and usage permissions?
9. **For encryption rotation, is decryption of old ciphertexts preserved per policy?**
10. **For AES-GCM or equivalent AEAD, is a non-repeating nonce policy per key enforced?**
11. **Are keystore passwords and keystore files protected independently?**
12. **Do secret files have strict permissions, mounts, and paths from trusted deployments?**
13. **Are secret refresh/TTL and secret-store failures handled?** Never cache expired secrets indefinitely.
14. **Could logs, traces, metrics, debug endpoints, or heap dumps leak secrets?** Has redaction been tested?
15. **Do all secret transfers use TLS with proper endpoint authentication?**
16. **Are CI jobs from untrusted forks/PRs blocked from accessing production secrets?**
17. **Do secrets in backups, artifacts, and disaster recovery have equivalent protection?**
18. **Are there tests for missing secrets, denied permissions, rotation, revoked secrets, and provider outages?**
19. **Are cryptographic and hashing choices aligned with current OWASP/NIST and organizational policies?**
20. **Can application code swap secret providers without changing business logic or printing secrets?**

## 22. Summary

In Java SE 27, **moving secrets out of source code** is the first step, not the whole answer. A sound design accurately distinguishes **password verifiers**, **service credentials**, and **cryptographic keys**, provisioning and using each through appropriate protected channels.

For production applications, prefer **workload identity, secrets managers, and KMS/HSM**; `KeyStore` with PKCS#12 is a supported abstraction for storing keys/certificates when files or specific providers are needed. When environment variables or mounted secret files are necessary, control permissions, logs, rotation, and how long secrets reside in memory.

For user passwords, use **salted password hashing with a work factor**, preferring Argon2id via a vetted implementation or PBKDF2-HMAC-SHA256 with a JDK provider when appropriate. Never store plaintext, never use plain fast hashes, and never apply rigid periodic password changes to end users.

For encryption keys, **manage key IDs/versions**, control permissions and lifecycles, retain legacy keys during transition periods, and avoid homemade cryptography. Secrets management is complete only once **auditing, rotation, revocation, incident response, and CI/CD/runtime controls** are in place.

## References

- [Java SE 27 — KeyStore](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/KeyStore.html) — PKCS12, private/secret key entries, loading, and `getKey`.
- [Java SE 27 — SecureRandom](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/SecureRandom.html) — cryptographic randomness source.
- [Java SE 27 — KeyGenerator](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/KeyGenerator.html) — symmetric key generation.
- [Java SE 27 — SecretKeyFactory](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/SecretKeyFactory.html) — password-based key/verifier derivation.
- [Java SE 27 — PBEKeySpec](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/spec/PBEKeySpec.html) — salt, iterations, `char[]`, and `clearPassword`.
- [Java SE 27 — MessageDigest](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/MessageDigest.html) — `isEqual` for comparing verifier bytes.
- [Java SE 27 — Cipher](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/Cipher.html) and [GCMParameterSpec](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/crypto/spec/GCMParameterSpec.html) — AEAD/AES-GCM and nonce/tag parameters.
- [Java SE 27 — Console](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/io/Console.html) — `readPassword` in interactive terminals.
- [Java SE 27 — Files](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Files.html) — reading secret files provisioned by trusted environments.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — lifecycle, identity, rotation, logging, CI/CD, and incident response.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id, scrypt, PBKDF2, salts, and work factors.
- [NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html) — password verification, authenticator length/policy, and verifier protection.
