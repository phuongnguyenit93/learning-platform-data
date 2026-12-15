# Password reset and key derivation — Safe password resets and key derivation

## 1. Why does password reset relate to key derivation?

**Password reset** is the process allowing users to establish a **new password** when they can no longer use or remember their current password. **Key derivation** is the process of producing one or more cryptographic keys/materials from another input via a **Key Derivation Function (KDF)**.

These two concepts are related yet **not identical**. In a simple system, the password is used solely for **account authentication**: the server stores a password verifier, while user data is encrypted under independent keys managed by KMS/HSM. Upon password reset, the server replaces the verifier; data encryption keys **do not necessarily change**.

However, in an *end-to-end encrypted* system or a vault protected by a password-derived key, the old password may be the **only input** capable of recovering the decryption key. When a user forgets their password, the system **cannot simply re-generate the old key** from a new password.

This is a critical intersection between the **KDFs and Passwords** chapter and the broader objectives of cryptographic key management: protecting the lifecycle across **generation, provisioning, storage, usage, rotation, revocation, and destruction**, integrating symmetric/asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing.

> **Core principle:** **Resetting a login password** only proves the user completed an eligible account-recovery workflow. It **does not automatically reproduce decryption keys** derived from the old password. Recovering encrypted data without the old password requires a **pre-designed key recovery path**—or accepting that the data is unrecoverable.

### Three questions a system must answer

1. Is the password used for **login**, for **deriving decryption keys**, or for **both**?
2. Who holds the **DEK (Data Encryption Key)** actually encrypting the data, and how is that DEK protected?
3. When a user forgets their password, who can recover the DEK **without relying on the old password**, if policy allows?

Without answering these three questions, designing a "Forgot password?" screen can inadvertently introduce a security vulnerability or cause permanent data loss.

## 2. Terms to distinguish

| Concept | Purpose | Common confusion |
| --- | --- | --- |
| **Password change** | User still knows the old password and updates to a new one | Not the same as a *reset* without supplying the old password |
| **Password reset** | User passes an identity recovery flow to set a new password | Does not automatically prove ability to decrypt data under old keys |
| **Password verifier/hash** | Value stored to check a password at login | Not a password and should never serve as a DEK/KEK |
| **Password hashing / password KDF** | Costly function, usually salted, deterring bulk password guessing | Not the same as calling SHA-256 once on a password |
| **Session-key KDF** | Derives keys from high-entropy secret material or a shared secret | **HKDF** is not the default choice for low-entropy passwords |
| **Salt** | Independent value bound to each derivation/hash instance | Can be public; **not** a secret key |
| **Pepper** | System-level additional secret protecting password verifiers in suitable architectures | Does not replace salt, password hashing, or MFA |
| **DEK** | Symmetric key directly encrypting data | Should not be formed via a simple hash of a password |
| **KEK** | Key used to wrap/unwrap DEKs or other keys | Can be password-derived or KMS-managed |
| **Wrapped DEK** | DEK protected via an appropriate key-wrapping/AEAD scheme | Cannot be unwrapped once **every** path to a valid KEK is lost |
| **Recovery key / recovery secret** | Independent recovery secret/key issued per policy | Should not depend on the same forgotten password without an independent copy |
| **Reset token** | **Temporary, single-use** proof authorizing entry into a reset flow | Not a session token and not a data encryption key |

### Distinguishing secrets from metadata

**Salts**, key IDs, algorithms, KDF parameters, format versions, and IVs/nonces can usually be stored alongside records for verification and decryption. Conversely, **plaintext passwords, recovery secrets, plaintext DEKs, plaintext KEKs, private keys, and unused reset tokens** must be treated as secrets and kept out of logs and telemetry.

## 3. Three common architectures and how resets affect them

### 3.1. Model A — Password used strictly for login

~~~mermaid
flowchart LR
    P[User password] --> V[Password hashing/KDF + salt]
    V --> DB[(Password verifier)]
    L[Application after auth] --> K[KMS/HSM manages KEK]
    K --> D[Authorized DEK unwrap]
    D --> E[Decrypt data with DEK]
~~~

The system stores a password verifier using properly configured Argon2id, scrypt, or PBKDF2. DEKs/KEKs **are not derived directly from the password**; they are managed independently.

**On reset:** after verifying the recovery request, the server updates the password verifier and sessions/tokens per policy. Authenticated users retain access to their data **because DEK access is governed by IAM/KMS and business policies**, not by the old password.

**Trade-off:** service operators or identities granted KMS privileges can technically decrypt data per the architecture. Never market this as "the server can never decrypt your data."

### 3.2. Model B — Password derives the decryption key

~~~mermaid
flowchart LR
    P[User password] --> F[Password KDF: salt, parameters]
    F --> KEK[Password-derived KEK]
    KEK --> U[Unwrap DEK]
    W[(Wrapped DEK)] --> U
    U --> D[Plaintext DEK within allowed scope]
    D --> E[AEAD data decryption]
~~~

A random DEK is generated and **wrapped by a password-derived KEK**, rather than using the KDF output directly to encrypt every record. This is **envelope encryption** with a password-based KEK layer.

**On password change with the old password:** the system derives the old KEK to unwrap the DEK, then derives a new KEK from the new password and a fresh salt, and **rewraps the DEK**. Data need not be re-encrypted in full.

**When the old password is forgotten:** without a recovery key, an authorized device holding a valid recovery path, or another independent DEK wrapping path, the system **cannot recompute the old KEK**. Creating a new login verifier will not unlock the DEK. This is an intentional consequence of the security model, not a UI bug.

### 3.3. Model C — Password plus an independent recovery path

~~~mermaid
flowchart TD
    D[Random DEK] --> P[DEK wrapped under password-derived KEK]
    D --> R[DEK wrapped under recovery KEK]
    PW[Password + password KDF] --> P
    REC[Recovery secret / valid device or authorized KMS] --> R
    P --> U[Choose one valid unwrap path]
    R --> U
    U --> DATA[DEK used to decrypt data]
~~~

The DEK is wrapped **multiple times independently**: once under the password-derived KEK, and once under a recovery KEK held on another device, a hardware-backed key, a high-entropy recovery code, or a policy-governed KMS key. During a forgotten-password reset, the system can unwrap the DEK only if the user or recovery actor **is authorized to use that recovery path**.

**Security trade-off:** a recovery path restores data access yet also becomes a **high-value access path needing strict protection**. If the organization holds a recovery KEK in KMS with unwrap rights, never claim "no one besides the user can ever decrypt" in an absolute sense. If no server-side recovery path is retained, clearly communicate that losing both password and recovery secret causes data loss.

## 4. How do password hashing and key derivation differ?

Both share the term **KDF**, yet their goals and inputs differ sharply.

| Need | Input | Suitable algorithms | Output | Things to watch |
| --- | --- | --- | --- | --- |
| **Storing login verifiers** | Low-entropy password + salt | **Argon2id** preferred in modern designs; scrypt; PBKDF2 for compatibility/compliance | Verifiable value storable in DB | Cost/memory/iterations, unique salt, parameter upgrades |
| **Deriving a KEK from a password** | Password + salt + context | Password KDF such as Argon2id/scrypt/PBKDF2, tuned separately | Key for wrapping/unwrapping DEKs | Losing password can lose KEK; plan recovery path if required |
| **Deriving session keys from a shared secret** | Strong (EC)DH shared secret | Protocol-defined **HKDF** | Purpose-specific session keys | Context, transcript, and algorithm binding |
| **Deriving child keys from a master key** | High-entropy secret | HKDF or system-standard KDF | Purpose-separated keys | Avoid context/info collisions across roles |
| **Wrapping a DEK with a KEK** | DEK and KEK | AES-KW, KMS key wrap, or proper AEAD | Wrapped DEK | Unwrap permissions, algorithm, IV/nonce if applicable |

### 4.1. Why not use `SHA-256(password)`?

Human-chosen passwords usually have **low entropy** and fall to dictionary attacks. Computing a fast hash like:

~~~text
verifier = SHA-256(password)
~~~

lets an attacker with a database dump evaluate huge numbers of candidates rapidly. Even adding salt with a single fast hash permits high guess throughput. **Password KDFs** raise per-guess cost; many modern choices use **memory-hardness** to make parallel guessing on specialized hardware costly.

A secure password hash still **cannot turn a weak password into a high-entropy secret**. Pair it with password policies, common/breached password checks, rate limiting, MFA, and anomalous login detection.

### 4.2. Argon2id, scrypt, PBKDF2, and HKDF

- **Argon2id:** popular memory-hard password hashing/KDF; typically preferred for new systems when environment and policy allow. Tune **memory cost, time cost, and parallelism** to real performance/security budgets.
- **scrypt:** memory-hard password KDF usable where platform and policy requirements fit.
- **PBKDF2-HMAC-SHA-256:** HMAC-based iterated password KDF; widely built into JCA/JCE. Fits environments needing compatibility or specific compliance, though cost must be tuned and reviewed; lacks Argon2id/scrypt memory-hardness.
- **HKDF:** ideal for deriving keys from **suitable high-entropy secret material**. **Never use HKDF alone as a slow password-guessing deterrent** for verifiers or deriving KEKs from guessable passwords.

**Never reuse a password verifier output as a KEK.** If the verifier stored in the database is identical to the KEK, anyone obtaining the database can unwrap DEKs **without even guessing the password**. Use two derivations with **independent salts/labels/purposes** or an evaluated domain-separated KDF design ensuring decryption keying material **never appears in authentication records**.

### 4.3. Salt and pepper

**Salt** should be randomly generated per verifier or derivation purpose, commonly at least 16 bytes where appropriate. Salt **is not secret** and must stay alongside algorithm, version, and parameters for verification.

**Pepper** is an optional system-wide secret added to raise costs if only the database leaks—for instance, applying keyed HMAC with pepper to password hashing outputs under an evaluated design. Pepper must sit outside the verifier database in an appropriate secrets manager/KMS/HSM with dedicated access policies and rotation.

Pepper **does not replace salt**, does not make `SHA-256(password)` secure, and rotating pepper may require re-verifying passwords on login or running a controlled transition flow.

## 5. Password reset for account authentication: a secure flow

This covers the case where **the password is strictly an authentication credential**, not the sole unwrapper of a DEK.

### Core steps

1. **Accept the reset request** given an account identifier like email; never disclose whether the account exists via message text or status codes.
2. **Prevent abuse** via per-account/source rate limits, bot detection, monitoring, and tailored controls; avoid lockouts that let outsiders trivially DoS legitimate users.
3. **Issue an unguessable random reset token** with sufficient entropy (e.g., **32 bytes from a CSPRNG**), delivered only over an approved recovery channel.
4. **Store a protected form of the token** server-side—such as the SHA-256 digest of a high-entropy random token—with user ID, expiration timestamp, purpose, and consumed status. Argon2id is unnecessary for truly high-entropy random tokens; the threat model differs from human passwords.
5. **Send the link over the chosen channel**, e.g., verified email; never construct links from unvalidated `Host` headers, prevent open redirects, and exclude tokens from logs/analytics.
6. **Validate the token:** matching purpose, unexpired, unconsumed/unrevoked, matching account/flow; consume the token **atomically for single-use** so concurrent requests cannot both succeed.
7. **Accept the new password** over HTTPS, enforce policy and breached/common-password checks if applicable; hash with a password KDF, fresh salt, and approved parameters.
8. **Update credentials**, mark the token consumed, and update security state within a consistent transaction or equivalent atomic mechanism.
9. **Invalidate active sessions/refresh tokens or require re-authentication** per policy; avoid automatically logging users in solely via a reset token, especially on high-risk accounts.
10. **Notify the account owner** that their password changed over an independent channel where feasible, write audit logs, and alert on anomalies. Never include the new password in emails.

~~~mermaid
sequenceDiagram
    participant User as User
    participant App as Account service
    participant DB as Credential/Reset store
    participant Channel as Recovery channel
    User->>App: Request reset
    App->>DB: Check limits, issue high-entropy token if eligible
    DB-->>App: Reset metadata + token digest
    App->>Channel: Send reset link over approved channel
    App-->>User: Generic response, no account state leak
    User->>App: Token + new password over HTTPS
    App->>DB: Verify token, check TTL and single-use
    App->>App: Password KDF + fresh salt
    App->>DB: Transaction: update verifier, consume token
    App->>DB: Revoke sessions/refresh tokens per policy
    App-->>User: Result + security alert
~~~

### Single-use must be enforced server-side

You cannot simply write:

~~~text
if resetToken.used == false:
    resetToken.used = true
    updatePassword()
~~~

without addressing **race conditions**. Two concurrent requests can both read `used=false`. Implement atomic token consumption inside a transaction ensuring consistency. Example **conceptual SQL pseudocode**:

~~~sql
BEGIN;

-- Only one request may mark a valid token as consumed.
-- RETURNING syntax and row locking depend on the DBMS.
UPDATE password_reset_request
SET consumed_at = CURRENT_TIMESTAMP
WHERE token_digest = :sha256_of_submitted_token
  AND purpose = 'password_reset'
  AND consumed_at IS NULL
  AND expires_at > CURRENT_TIMESTAMP
RETURNING user_id;

-- Require exactly one valid token updated; otherwise ROLLBACK.
-- Then create new password verifier with fresh salt/parameters.
UPDATE user_credentials
SET password_hash_record = :new_phc_or_equivalent_record
WHERE user_id = :validated_user_id;

COMMIT;
~~~

Production systems must also handle changed/deleted `user_id`s, nested transactions, rollback on verifier persistence failure, and token history bound to authorized identities. Do not copy the pseudocode verbatim into a DBMS lacking `RETURNING`; adapt transactions to your SQL dialect.

### Reset tokens must have tightly scoped permissions

A reset token authorizes only **executing the specific reset action**, never reading profiles, decrypting data, or calling KMS. Bind tokens to one purpose and account, give them short TTLs per policy, and invalidate them upon use. Never reuse the same token for **MFA reset, email change, payment confirmation, or recovery key export** without dedicated authentication and approval flows.

## 6. Security details for reset links and recovery channels

### 6.1. Preventing account enumeration

Responses to reset requests should state something like: "If a matching account exists, instructions will be sent to the registered address." Minimize **differences in HTTP status, timing, and rate-limit behavior** that reveal whether an email exists.

This is no reason to skip internal observability. Systems still need access-controlled auditing to catch email flooding, enumeration attempts, and abnormal reset bursts.

### 6.2. Preventing reset token leaks in URLs

Tokens in URLs can leak via browser history, reverse proxy logs, analytics, `Referer` headers to third-party assets, browser extensions, or screenshots. Mitigations:

- Enforce **HTTPS/HSTS** and a fixed configured reset origin—never build links from client-controlled headers.
- Do not embed third-party scripts/images on pages handling reset tokens without risk controls; set an appropriate **Referrer-Policy** such as `no-referrer`.
- After initial token validation, exchange into a short-lived protected reset session state and **strip the token from the URL** per design.
- Never log query strings containing tokens; scrub secrets from APM, crash reports, and support tickets.
- Defend against **CSRF** and unauthorized state changes throughout the reset flow; link tokens and CSRF tokens solve different problems.

### 6.3. MFA and high-assurance recovery

For admin accounts or accounts authorized to export keys or decrypt sensitive data, a password reset can represent a **major privilege recovery step**. Email access alone must not automatically bypass all MFA requirements without explicit policy. Organizations may need recovery codes, registered devices, out-of-band identity verification, or multi-party approvals.

**MFA recovery** should be treated as a separate workflow with matching assurance, preventing "Forgot password?" from becoming a backdoor around MFA, passkeys, or strong authentication.

## 7. Changing passwords when the old password is known: proper DEK rewrapping

If data is encrypted with a **random DEK** wrapped by a **KEK derived from the old password**, password changes can proceed without re-encrypting every record:

1. Re-authenticate the user per policy and obtain the **old password** (or a valid independent unwrap path).
2. Derive the **old KEK** from the old password using the stored **old salt, algorithm, parameters, and version**.
3. Use the old KEK to **unwrap the DEK** with integrity verification. If unwrapping fails, **do not** update credentials or overwrite the wrapped DEK.
4. Generate a **fresh salt** and derive the **new KEK** from the new password via an approved password KDF, independent of the login verifier.
5. Rewrap the **same DEK** under the new KEK using a defined key-wrapping or AEAD scheme. If using AEAD for wrapping, generate a fresh nonce and handle AAD and tags properly.
6. Persist the **new wrapped DEK + KDF metadata + new password verifier** in a transaction or consistent atomic/recoverable step.
7. Test unwrapping with the new password in a controlled check, revoke old wrappers/sessions per policy, and clear plaintext copies of KEK/DEK where possible.

~~~mermaid
flowchart LR
    Old[Old password] --> O[Password KDF with old salt]
    O --> OK[Old KEK]
    W[(Old wrapped DEK)] --> U[Unwrap + integrity check]
    OK --> U
    U --> D[Unchanged DEK]
    New[New password] --> N[Password KDF with fresh salt]
    N --> NK[New KEK]
    D --> R[Rewrap DEK]
    NK --> R
    R --> W2[(New wrapped DEK + metadata)]
~~~

**Rewrapping does not mean re-encrypting.** When the data DEK stays the same, data ciphertexts and their nonces/IVs can usually stay untouched. However, if the old KEK or DEK is suspected **compromised**, rewrapping does not eliminate the possibility an attacker kept the DEK or plaintext. In that case, **evaluate rotating the DEK and re-encrypting data**, alongside exfiltration and backup scope.

### Separating the password verifier from the password-derived KEK

Even when one user password serves both purposes, design **separate derivation paths** and never store the KEK in the database. Example:

~~~text
authVerifier = PasswordHash(
    password,
    authSalt,
    authParameters
)

wrapKEK = PasswordKDF(
    password,
    wrapSalt,
    wrapParameters,
    context="data-wrap/v1" per supported scheme
)
~~~

If the KDF lacks a standardized `context` parameter, use **independent salts** and an evaluated domain-separation scheme rather than prepending ad-hoc strings to the password and assuming safety. Parameters and field encodings must follow the actual algorithm/KDF.

## 8. Forgotten old password when data is locked under the password

This scenario requires explicit architectural and policy decisions.

| Design | Can server reset login credential? | Can historical data be accessed after losing old password? |
| --- | --- | --- |
| **Auth via password verifier; data uses KMS DEK** | Yes | Potentially yes, once recovered identity is granted KMS access per policy |
| **Password-derived KEK is the only path to unwrap DEK** | Can update verifier | **No**, if old password, old KEK, recovery secret, and valid DEK copies are gone |
| **Wrapped DEK has a user-held recovery key** | Yes | Yes, if user still holds the recovery key and a valid unwrap flow |
| **Wrapped DEK has an org KMS recovery key** | Yes | Yes, if organization is authorized and meets recovery KEK controls |
| **Another device holds an active session/recovery key** | Yes | Potentially yes, if protocol supports controlled DEK export/rewrap |
| **User loses all recovery paths in a zero-knowledge system** | Yes | Must never promise data recovery |

### Two common governance models

**Business-recovery-first model:** the system maintains a recovery wrap managed by KMS/HSM, gated by MFA, dual control, or policy approvals. Clearly disclose that operators have the **technical capability to recover**, restrict privileges, audit usage, and manage insider risk.

**End-to-end-secrecy-first model:** the system retains no decryption recovery key. Users receive high-entropy recovery codes/secrets or authorized devices to manage themselves; losing all recovery paths makes data **unrecoverable**. Communicate this clearly before users store critical data.

No KDF formula turns a new password into an old KEK without the old password or recovery material. If a product claims "the server holds zero keys yet recovers all encrypted data solely from an email reset," inspect for **hidden recovery paths or overstated zero-knowledge claims**.

## 9. Java example: PBKDF2 and a random reset token

The example below clarifies two distinct problems: **password derivation** via PBKDF2-HMAC-SHA-256 and **generating a CSPRNG reset token** while storing the **token digest**. Standard Java SE includes PBKDF2; for new systems, evaluate **Argon2id** via a vetted library where policy allows.

**Do not treat the iteration count in this example as a production threshold**; benchmark and tune to your environment, threat model, and current guidance. The snippet omits persistence, email, CSRF, MFA, DB transactions, rate limiting, and full reset orchestration.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Base64;
import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.PBEKeySpec;

public final class PasswordResetKdfDemo {
    private static final SecureRandom RNG = new SecureRandom();

    static byte[] randomBytes(int size) {
        byte[] out = new byte[size];
        RNG.nextBytes(out);
        return out;
    }

    static byte[] deriveWithPbkdf2(
            char[] password, byte[] salt, int iterations)
            throws GeneralSecurityException {
        if (salt == null || salt.length < 16 || iterations < 1) {
            throw new IllegalArgumentException("Invalid KDF parameters");
        }

        PBEKeySpec spec = new PBEKeySpec(
                password, salt, iterations, 256); // 256-bit output
        try {
            return SecretKeyFactory
                    .getInstance("PBKDF2WithHmacSHA256")
                    .generateSecret(spec)
                    .getEncoded();
        } finally {
            spec.clearPassword();
        }
    }

    static byte[] sha256(byte[] value)
            throws GeneralSecurityException {
        return MessageDigest.getInstance("SHA-256").digest(value);
    }

    public static void main(String[] args) throws Exception {
        // DEMO ONLY: real passwords must never be hard-coded.
        char[] password = { 'D', 'e', 'm', 'o', '-', 'N', 'o', 't', '-', 'R', 'e', 'a', 'l' };
        byte[] authSalt = randomBytes(16);
        int demoIterations = 100_000; // not a production recommendation

        byte[] verifier = deriveWithPbkdf2(
                password, authSalt, demoIterations);
        byte[] again = deriveWithPbkdf2(
                password, authSalt, demoIterations);

        System.out.println("Verifier matches: "
                + MessageDigest.isEqual(verifier, again));

        // Reset tokens are HIGH-ENTROPY random data,
        // not human-chosen passwords.
        byte[] rawToken = randomBytes(32);
        String resetToken = Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(rawToken);

        // Store token digest, userId, expiresAt, usedAt in DB;
        // send resetToken only over an approved recovery channel.
        byte[] tokenDigestForStorage = sha256(
                resetToken.getBytes(StandardCharsets.US_ASCII));

        // Illustrates digest check; TTL, single-use, and transactions
        // must be enforced separately at the persistence layer.
        byte[] receivedDigest = sha256(
                resetToken.getBytes(StandardCharsets.US_ASCII));
        System.out.println("Reset token digest matches: "
                + MessageDigest.isEqual(
                        tokenDigestForStorage, receivedDigest));

        // Best-effort cleanup of application-managed arrays.
        Arrays.fill(password, '\0');
        Arrays.fill(verifier, (byte) 0);
        Arrays.fill(again, (byte) 0);
        Arrays.fill(rawToken, (byte) 0);
        Arrays.fill(tokenDigestForStorage, (byte) 0);
        Arrays.fill(receivedDigest, (byte) 0);

        // Never print resetToken or derived values to logs.
    }
}
~~~

### Interpreting the example accurately

- User passwords require a **computationally costly** password KDF. In the demo, PBKDF2 outputs 32 bytes; production must use policy-approved algorithms and parameters.
- Reset tokens come from **32 CSPRNG bytes** and carry high entropy. Storing a SHA-256 digest for a high-entropy random token differs fundamentally from storing `SHA-256(password)`, which suffers offline guessing.
- `Base64.getUrlEncoder().withoutPadding()` only encodes bytes safely for URLs; **it does not encrypt the token**. Security comes from entropy, TTL, scope, and single-use enforcement.
- `MessageDigest.isEqual()` compares sensitive digests more safely than early-exit byte loops; the database layer must still select the exact record and enforce transactions.
- Zeroing `char[]` and `byte[]` is **best effort**: Java runtime/providers and `String resetToken` may retain un-erasable copies in memory.
- Never reuse `verifier` here as a **data-decryption KEK**. KEK derivation needs an independent flow, separate salt, integrity verification on unwrap, and proper recovery mechanisms.

## 10. Storing KDF metadata and wrapped DEKs properly

In password hashing, persist enough metadata to **verify and upgrade** password verifiers. Conceptual record:

~~~yaml
userId: user-123
passwordVerifier:
  algorithm: argon2id
  version: "profile-2026-01"
  parameters:
    memoryCost: "<per benchmarked policy>"
    timeCost: "<per benchmarked policy>"
    parallelism: "<per benchmarked policy>"
  salt: "<Base64-encoded bytes>"
  hash: "<Base64-encoded bytes>"

encryption:
  dekId: "user-123-data-key"
  wrappedDek:
    algorithm: "KMS or library approved"
    kdfAlgorithm: "argon2id or chosen password KDF"
    kdfParameters: "<parameters dedicated to wrapping>"
    wrapSalt: "<salt independent of passwordVerifier.salt>"
    wrappedKey: "<bytes>"
    nonceAndTag: "<if required by wrap/AEAD algorithm>"
  recoveryWrap: "<only if a recovery path is designed and approved>"
~~~

This is an **illustrative data model**, not runnable config or production JSON/YAML. For Argon2id verifiers, many libraries support a **standard encoded hash format** containing parameters, salt, and output; favor upgradability and library compatibility. **Never place real secrets** in templates, logs, or docs.

Encrypted data must preserve:

- Corresponding DEK/KEK `keyId` and `keyVersion`;
- AEAD/key-wrap algorithm and parameters, plus IV/nonce/tag if applicable;
- AAD/context bound to the exact data, tenant, version, and purpose;
- KDF version, salt, and policy to recover the **exact key**, independent of current defaults;
- Recovery path metadata, state, and retention.

**Never equate changing password KDF parameters with still being able to recompute the old KEK.** When upgrading parameters protecting a DEK, unwrap under the **old parameters** and rewrap under the new parameters, just like changing passwords.

## 11. Key management in KMS/HSM and separation of duties

When KMS/HSM helps manage DEKs, KEKs, or recovery KEKs, each role holds distinct boundaries:

| Role | Typical responsibilities | Should not have by default |
| --- | --- | --- |
| **Key owner** | Define recovery requirements, cryptoperiod, retention, risk tolerance, sensitive reset policies | Ability to export DEKs unilaterally or bypass approvals |
| **Key custodian** | Create/configure keys, manage IAM/key policies, rotation, disabling, and approved destruction | Ability to trigger recovery unauthorized for personal use |
| **Account service** | Verify reset tokens and update password verifiers | Broad permission to decrypt all user data unnecessarily |
| **Encryption service** | `Encrypt`, `Decrypt`, `Wrap`, `Unwrap` scoped to exact key ID and tenant | Ability to edit policies or delete keys |
| **Recovery operator/service** | Trigger controlled recovery with recorded approvals and conditions | Unaudited bulk DEK recovery capability |
| **Security/auditor** | Review events, accountability, and recovery evidence | Ability to tamper with logs or use key material |

An account whose password was just reset **should not automatically regain every sensitive privilege** without review. Special data exports, recovery KEK invocation, changing recovery email, or revoking MFA may warrant **step-up authentication**, time limits, multi-party approvals, or policy cooling-off delays.

### Connection to envelope encryption

Systems may use **AES-GCM** to encrypt data with random DEKs wrapped by a KMS KEK. Resetting the login account's password changes authentication credentials only, **without altering DEKs/KEKs**. However, if a password-derived KEK wraps the DEK, password changes require rewrapping, and resetting after forgetting the old password requires an independent recovery path.

**Digital signatures** are also distinct: resetting an account password does not automatically revoke private signing keys, certificates, or prior signatures. If users hold signing keys/certificates for invoices or artifacts, enforce private signing key usage controls, compromise handling, and certificate lifecycle separately from login passwords.

## 12. Incident handling and key lifecycle during resets

A reset request may be legitimate user activity, or a sign of **account takeover**, credential stuffing, or an attempt to bypass encryption controls.

### Concrete scenario

Suppose accounts receive reset links via email and customer DEKs are wrapped under a KMS recovery KEK. An attacker compromises the email inbox, completes a password reset, and tries to request DEK recovery.

If the account service treats an email reset as sufficient to grant **Unwrap rights via the recovery KEK**, the adversary accesses encrypted data without knowing the old password. This is why **proving email control must be separated from key-material recovery**, especially for sensitive data.

**Mitigations:** independent strong-factor verification on recovery requests, strict KMS permissions, anomaly detection, approvals for high-risk recoveries, auditing, and out-of-band notifications where feasible.

### Incident classification and response

| Scenario | Risk | Priority action |
| --- | --- | --- |
| Unusual spike in reset requests | Enumeration, harassment, privilege probing | Rate limit, monitor, avoid leaking account status |
| Reset token leaked before use | Account takeover within TTL | Revoke token, investigate logs/leak vector, harden reset delivery |
| Old password leaked, DEK status uncertain | Unauthorized login, unwrap risk if wrapped DEK is reachable | Rotate credentials, audit sessions, evaluate rotating KEK/DEK |
| Attacker obtained **old KEK or DEK** | Historical data may already be decrypted | Do not just rewrap; evaluate DEK rotation/re-encryption, impact, and notifications |
| KMS recovery KEK abused | Broad multi-user data exposure | Isolate permissions, audit KMS events, rotate/revoke recovery path if needed |
| Neither old password nor recovery path remains | Cannot unwrap DEK | Do not promise recovery; follow data-loss or alternate valid recovery policies |
| KMS key deleted by mistake | Data may become permanently undecryptable | Inventory dependencies, retention, backups, and require approvals before deletion |

### Lifecycle of involved components

- **Password verifier:** updated on password change/reset; password KDF upgraded on valid login or evaluated migration.
- **Reset token:** generated, delivered over recovery channel, short-lived, single-use, revoked/invalidated after use; log safe metadata only.
- **Password-derived KEK:** derived per session/purpose, never persisted plaintext to DB/logs; after reset/change, use new KEK only after valid rewrapping.
- **DEK:** has cryptoperiod, key ID/version, AEAD nonce rules, retention, and historical decryption support. **Changing passwords does not inherently rotate DEKs**.
- **Recovery KEK:** needs separate access policies, backup/HA/DR, dual control where appropriate, auditing, and a compromise replacement plan.
- **Signing key/private key:** may relate to auth or transaction signing, yet its lifecycle must not hinge solely on login password resets.

## 13. Common mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Assuming password reset automatically recovers E2EE data | False product promises or data loss when overwriting wrapped DEKs | Separate auth from encryption; design recovery paths upfront |
| Storing `SHA-256(password)` as verifier | Fast offline password cracking if DB leaks | Strong password KDF + unique salt + layered policies |
| Using HKDF alone to "slow down" password guessing | Does not add intended guessing cost | Appropriately configured Argon2id/scrypt/PBKDF2 |
| Reusing stored password verifier as KEK | DB leak immediately exposes decryption key | Separate purposes and derivation paths; never persist KEK in DB |
| Keeping salt and parameters unchanged while assuming KDF output stays constant across password changes | Fails to read old data or breaks key wrapping | Unwrap with old KEK, rewrap with new KEK, persist metadata |
| Changing password and deleting old wrapped DEK before verifying new one | Unrecoverable state after crash/failure | Consistent transactions, pre-commit checks, and recovery strategy |
| Short reset tokens, timestamps, or weak UUIDs | Predictable tokens | High-entropy CSPRNG, TTL, rate caps, and single-use |
| Storing plaintext reset tokens | DB leak enables account resets | Store token digests, never log tokens |
| Reusable tokens or ignoring race conditions | Multiple reset attempts succeed on one token | Atomic consumption + transactions |
| Returning "email does not exist" | Account enumeration | Generic responses, minimize timing/status differences |
| Building reset links from untrusted `Host` headers | Malicious domain injection into reset URLs | Configured fixed origin and allowlists |
| Letting email reset immediately `Unwrap` recovery DEKs | Email compromise grants data decryption | Dedicated recovery policy/step-up and KMS auditing |
| Only changing password when DEK is suspected leaked | Adversary may retain DEK or plaintext | Assess exposed keys/data and rotate/re-encrypt as needed |
| Deleting KMS/recovery KEK while old backups exist | Archived data becomes unreadable | Dependency inventory, restore tests, retention before destruction |
| Encrypting passwords symmetrically for "authentication" | Server can decrypt passwords, raising risk | Store password verifiers via proper password hashing |

## 14. Design and operations checklist

Before shipping **Password reset and key derivation** to production, verify:

1. **Purpose clarity:** Is the password purely for authentication or also deriving a data-decrypting KEK? Do docs accurately state forgotten-password consequences?
2. **Password hashing:** Approved password KDF, unique salts, benchmarked parameters, versioned format, and upgrade plan?
3. **Key separation:** Are password verifiers, password-derived KEKs, DEKs, recovery KEKs, and signing keys separated by role and permissions?
4. **Reset tokens:** High entropy, digest stored, scoped purpose, short TTL, **atomic single-use**, and excluded from logs/analytics?
5. **Recovery channel:** Reset URL from trusted origin, HTTPS, anti-enumeration, spam/rate limits, and leaked-token handling?
6. **MFA/step-up:** Do admin resets or key recovery require stronger authentication than email possession alone?
7. **Password change:** For password-wrapped DEKs, can the flow unwrap with old KEK, rewrap with new KEK and fresh salt, and verify integrity?
8. **Forgotten password:** Without the old KEK, is there a **genuinely independent recovery path**, or clear disclosure that data cannot be recovered?
9. **Consistency:** Do verifier and wrapped DEK updates use transactions/recovery strategies so retries never clobber valid wraps?
10. **KMS/HSM:** Key owners/custodians, least-privilege IAM, auditing, and dedicated approvals for `Unwrap` with recovery KEKs?
11. **Data encryption:** Do DEKs use AEAD with proper nonces, key IDs/versions, and preserve access to historical data and backups per policy?
12. **Compromise response:** Do leaks of passwords, old KEKs, DEKs, or recovery KEKs trigger the right rotation/re-encryption and incident workflows?
13. **Sessions and alerts:** Do resets revoke sessions appropriately, send security alerts, and avoid silently granting sensitive rights?
14. **Auditing:** Logging reset requests/completions, credential changes, recovery events, and KMS calls without exposing tokens, passwords, KEKs/DEKs, or plaintext?

### Takeaways

**Password reset** restores access to establish a new password; **key derivation** generates cryptographic material from inputs. When passwords **serve authentication only**, resetting verifiers stays independent of KMS DEKs/KEKs. When passwords **derive a KEK unlocking a DEK**, changing passwords can proceed via **unwrap then rewrap**, whereas forgetting the old password requires an **independent recovery path**—otherwise data may be undecryptable. Select an appropriate password KDF (**Argon2id, scrypt, or PBKDF2 per policy**), never confuse it with **HKDF**, protect reset tokens, govern KMS/HSM permissions and key lifecycles, and maintain **auditing, rotation, revocation, and controlled destruction**. This builds coherent data and account protection rather than merely shipping a "Forgot password?" form.
