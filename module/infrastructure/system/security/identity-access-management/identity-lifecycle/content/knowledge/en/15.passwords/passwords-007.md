# Password Storage: Securely Storing Passwords in IAM

## 1. What Is Password Storage?

**Password storage** is the set of mechanisms and procedures used to store **password verification data** (*password verifiers*) so a system can authenticate users when they sign in without retaining the password in plaintext. In applications using local passwords, the server typically stores **the output of a dedicated password hashing algorithm** (*password hashing / key derivation function — KDF*) along with the metadata needed for verification, rather than storing a readable password.

Suppose employee An sets a password for a portal account. At registration, the portal uses an algorithm such as Argon2id with a **unique random salt** and suitable cost parameters to create a verification record. When An signs in, the portal applies the same algorithm/parameters to the submitted password and compares using the library's verification function. Database operators do not need—and must not be able—to read back the password An chose.

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, password storage is part of the **Identity and Access Management (IAM)** architecture spanning **Joiner–Mover–Leaver (JML)**. It connects authentication factor registration, credential changes and recovery, **IdP/SSO** integration, **SCIM** account provisioning, **RBAC/ABAC** authorization, service account management, auditing, and revoking residual access paths.

This lesson focuses on **protecting password verifiers on the storage system side**, not solely on choosing strong passwords. Afterward, learners will be able to explain why plaintext or plain SHA-256 must not be stored, distinguish **salt** from **pepper**, choose an appropriate KDF, design storage/verification schemas and flows, upgrade legacy hashes, handle leak incidents, and integrate password storage policies into the IAM lifecycle.

> The security goal is not to turn a password into a string "no one can visually understand," but to make recovering passwords from stolen data **as expensive as possible**, while properly governing access rights, system secrets, and alternative authentication methods.

## 2. Threat Model: What Must the System Defend Against?

Password storage must be designed assuming **the database holding password verifiers can be exposed** via SQL injection, misconfigured permissions, stolen backups, compromised operator accounts, or leaked data dumps.

| Scenario | What Does the Attacker Obtain? | Why Storage Matters |
|---|---|---|
| User table breach | Usernames, salts, hashes, and parameters | Attacker can guess passwords **offline**, free from login endpoint rate limits |
| Backup leak | Historical credential data | Old password verifiers may still help if users reuse passwords |
| Source code leak | Algorithm, configuration, and verification logic | Algorithms must not be treated as secrets; security rests on design, salts, and properly protected secrets |
| Both database and secret/pepper leaked | Hashes and the supplementary key | Pepper's defensive effect may be lost; requires response and rotation plans |
| Auth server compromise | Can observe data in memory or verification calls | Hashing alone cannot defeat a fully compromised server |
| Online credential stuffing | Password lists leaked from elsewhere | Password hashing **does not replace** MFA, rate limiting, or anomalous login detection |
| User phished | Plaintext password entered on fake page | Server-side KDF does not stop phishing; requires phishing-resistant MFA and methods like passkeys |

**Password hashing reduces the fallout when verifier data leaks**, especially against offline password guessing. Yet it does not solve every risk layer: phishing, session theft, authorization bugs, and password reuse still require dedicated controls.

### Distinguishing Online and Offline Attacks

In an **online** attack, adversaries must send login requests to the system; they face rate limits, alerts, MFA, or risk-based locks. In an **offline** attack, adversaries already hold the hashes and can test candidates on their own hardware; login API rate limits **no longer apply**. Therefore, password hashing requires **intentionally high computational and memory cost**, plus a unique salt per verifier.

## 3. Why Not Store Plaintext, Standard Encryption, or Fast Hashes?

### 3.1 Plaintext and Reversible Encryption

Storing `password = "P@ssword..."` in plaintext lets anyone reading the table, backup, or logs see the password. Using **Base64, hex, ROT13, or a formatting transform** is not password protection: these are directly reversible encodings.

**Symmetric encryption** with a single key is also not the default choice for storing login passwords. A server holding the key can decrypt every password; if the key leaks, all accounts are immediately exposed. Disk-level or database-level encryption remains necessary for infrastructure protection, yet **does not replace password hashing** in the verifier column.

A **password manager** that must decrypt secrets for a user is a different business case: it protects a secret vault cryptographically with its own key model and access controls. Never cite "password managers can decrypt" to justify an authenticating application storing decryptable user passwords.

### 3.2 Why Are Plain SHA-256, SHA-1, or MD5 Unsuitable?

General-purpose cryptographic hash functions like SHA-256 are designed to run **fast**, making them suitable for integrity checks and signatures, yet **unsuitable on their own for protecting passwords**. High speed enables attackers to test huge numbers of candidates rapidly once hashes are obtained.

Conceptual patterns to avoid:

```text
# DO NOT use for password storage
stored = SHA256(password)
# ALSO insufficient:
stored = SHA256(salt || password)
```

Adding a salt to a fast hash prevents a single shared lookup table across users, but **does not make testing a password sufficiently expensive**. A purpose-built **password hashing/KDF** algorithm with tunable cost parameters is required.

### 3.3 One-Way Hashing Does Not Mean Passwords Cannot Be Guessed

There is no direct "reverse decryption" for a well-designed cryptographic hash, yet attackers can guess candidates: compute the KDF for each trial password with the known salt/parameters and compare results. Thus, password strength, compromised-password blocking, and KDF cost all matter.

## 4. Salt: Random, Unique per Password, and Stored Alongside the Hash

A **salt** is a random value generated by a cryptographically secure pseudorandom number generator (CSPRNG), used as input alongside the password during hashing. Every password verifier must have its own unique salt; when changing a password or creating a new verifier, generate a fresh salt.

Salts deliver essential benefits:

1. Two users choosing the same password will not normally produce identical verifiers.
2. Attackers cannot use a single precomputed table across all salts.
3. To test the same candidate across multiple accounts, the attacker must compute separately for each salt.
4. Changing a password produces an independent verifier from the old one.

**A salt does not need to be secret.** It is typically embedded directly in the output string produced by the password hashing library. What matters is that the salt is **unpredictable due to proper random generation**, long enough per algorithm/library requirements, and **never intentionally reused** across multiple verifiers.

### Bad Choices

- Using username or email as salt: both are predictable, mutable, and lack randomness.
- Using one static configured salt for all users: nullifies the benefit of per-verifier separation.
- Generating salts from timestamps, `Math.random()`, or incrementing IDs: lacks cryptographic randomness.
- Trying to "hide the salt" in a separate table as if it were a secret key: misses the real protection focus.
- Using a fixed salt to check whether users chose the same password: comparing passwords across users is not a goal of storage mechanisms.

Use a library offering **hash password** and **verify password** functions to manage salts and formatting properly rather than assembling strings manually.

## 5. Choosing a Password Hashing/KDF Algorithm

Algorithms differ in CPU usage, memory usage, hardware-attack resistance, and compatibility requirements. Selection must fit the system, applicable security recommendations, compliance policies, and **be benchmarked on real infrastructure**.

| Algorithm | Characteristics | When to Consider | Notes |
|---|---|---|---|
| **Argon2id** | KDF with configurable memory, time, and parallelism costs; combines resistance properties against certain side-channel attacks from Argon2 variants | Preferred choice in many new systems without special constraints | Choose parameters strong enough yet suited to server resources; use maintained libraries |
| **scrypt** | Memory-intensive KDF with tunable cost parameters | Systems lacking Argon2id support that have quality scrypt | Configure memory/CPU carefully; avoid settings causing resource exhaustion |
| **bcrypt** | Long-standing password hash with a CPU cost factor | Legacy systems, environments with maintained bcrypt libraries | Some implementations process at most **72 input bytes**; verify library behavior, encoding, and avoid silent password truncation |
| **PBKDF2-HMAC** | Standard KDF based on HMAC iteration counts, primarily CPU cost | Environments with compliance mandates or infrastructure supporting PBKDF2 | Choose iteration counts per current recommendations and upgrade as needed; less memory-hard than Argon2id/scrypt |
| **Plain MD5/SHA-1/SHA-256** | Fast hash functions | **Never use directly for storing new passwords** | Hand-rolled salts or iteration loops do not turn them into a vetted KDF design |

**Argon2id is often a reasonable choice for new systems**, but never copy parameters from an example and declare the system secure. Evaluation must examine normal sign-in latency, verification time under peak load, memory per worker, concurrent request counts, container configuration, parameter upgrade procedures, and denial-of-service (DoS) risk.

### What Parameters Does Argon2id Have?

- **Memory cost (`m`)**: amount of memory per hash operation; helps raise the cost of offline guessing.
- **Time cost (`t`)**: number of iterations or passes per algorithm design.
- **Parallelism (`p`)**: degree of parallelism and resource utilization.
- **Salt**: independent random data for the verifier.
- **Output length**: digest length per format/implementation requirements.

Do not look solely at `t` while neglecting `m`. Hashing that is too cheap on real hardware can be guessed in bulk; conversely, excessive memory per hash on high-concurrency servers can exhaust resources during login spikes.

### The Case of bcrypt and Unicode Passwords

Many traditional bcrypt implementations cap input at 72 bytes; **72 bytes does not equal 72 Unicode characters**. If a library truncates input without raising an error, passwords differing only past the limit can verify identically. Check exact library documentation and behavior; maintain compatibility or a migration strategy to Argon2id/scrypt. Never solve this arbitrarily by pre-hashing with a fast hash and feeding that into bcrypt without evaluating the full design, as risks around encoding, special bytes, and compatibility apply.

## 6. What Is a Pepper, and How Does It Differ from a Salt?

A **pepper** is an optional system-level secret supplementing password hashing, managed **outside the database holding verifiers**—for example, in a secret manager, KMS, or HSM. If an attacker obtains only the database, an uncompromised pepper can increase the difficulty of offline guessing.

| Property | Salt | Pepper |
|---|---|---|
| Secrecy | Does not need to be secret | **Must be kept secret** |
| Scope | Usually unique per password verifier | May apply to a group of verifiers per design and key version |
| Storage location | Can reside inside the hash string | Separate secret management / security tier, not in the hash table |
| Generation | Random via CSPRNG, sufficiently long | Strong random key with access and rotation policies |
| If exposed | Salt exposure is normal | Loses the extra defense layer; assess impact and rotate |
| When changed | Regenerated whenever a new verifier is created | Requires a rotation plan and backward compatibility for old data |

A pepper **never replaces a salt or a KDF**. Combining a pepper with a verifier should follow vetted patterns—for example, keyed HMAC over the KDF output per design, or methods approved by the library/architecture. **Never concatenate password, pepper, and salt using an ad-hoc formula** and treat it as a standard.

### Challenges When Rotating a Pepper

If a verifier depends on an old pepper and the system does not keep plaintext user passwords, merely changing the pepper in configuration **cannot recompute all hashes automatically**. Options can include:

- Supporting a `pepperKeyId` and a controlled transition period when users sign in successfully.
- Requiring password resets for accounts that can no longer be safely verified.
- Emergency deactivation or forced reset depending on leak severity and policy.

Retaining multiple old keys for verification must be bounded and protected; a suspected-compromised pepper must not be kept indefinitely just to avoid a reset flow.

## 7. What Should Be Stored in the Database?

A proper record typically needs only a **stable account identifier** and a **verifier with metadata**: algorithm, version, parameters, salt, and output. Argon2id libraries commonly produce PHC-formatted strings, e.g.:

```text
$argon2id$v=19$m=<memory>,t=<passes>,p=<parallelism>$<salt-encoded>$<hash-encoded>
```

The string above is a **syntax template**, not a runnable valid hash. In implementations, store the library's full output verbatim and use its corresponding `verify` function. Never parse or rewrite formats manually if the library does not guarantee compatibility.

Minimal database table example:

```sql
CREATE TABLE local_password_verifiers (
    account_id          VARCHAR(80) PRIMARY KEY,
    password_hash       VARCHAR(512) NOT NULL,
    hash_scheme_version VARCHAR(40) NOT NULL,
    changed_at          TIMESTAMP NOT NULL,
    credential_status   VARCHAR(24) NOT NULL
);
```

This is solely an **illustrative schema**. Column lengths, timestamp types, key constraints, and audit fields must match the specific database and library. If the hash string already encodes algorithm/parameters, `hash_scheme_version` can serve as governance metadata without duplicating every detail. Never mix `password_hash`, `reset_token`, `api_key`, and `session_token` into a single generic credential column.

### What Must Not Be Stored

- Plaintext passwords, even "temporarily for a few days."
- Passwords encrypted for bulk decryption just to check logins.
- Passwords or OTP codes in request/response logs, APM traces, metrics labels, message queues, or exception traces.
- Plaintext historical password lists to block reuse.
- Pepper inside the same database backup as the verifiers it protects.
- Identity document photos, access tokens, or private keys alongside verifiers unnecessarily.

If checking password history, design verification against historical password verifiers using appropriate methods, data protection, and bounded retention; never store plaintext for comparison.

## 8. Registration and Password Storage Flow

```mermaid
flowchart TD
    A["User creates/changes password"] --> B["HTTPS, verify account and action authority"]
    B --> C["Check policy: length, breached passwords, reasonable limits"]
    C --> D{"Input meets conditions?"}
    D -->|No| X["Return safe error, never log password"]
    D -->|Yes| E["Generate fresh salt via CSPRNG"]
    E --> F["Password hashing/KDF with approved parameters"]
    F --> G["Store hash + metadata; no plaintext"]
    G --> H["Write credential audit event; no secrets"]
    H --> I["Notify of change, evaluate old sessions/credentials"]
```

**Before hashing**, the application must verify the requester is authorized to create/replace the password verifier for that account. For Joiner, credential enrollment must link to the right person verified per policy; for password changes, re-authentication or step-up may be required; for recovery, an approved recovery workflow is required.

### Input and String Handling

Passwords may contain Unicode, spaces, non-printable characters, and multi-byte representations per visible character. Systems must:

1. Choose an encoding rule (usually UTF-8) consistent between **hash** and **verify**.
2. Respect normalization policies if applied, understanding normalization can make two distinct sequences equal.
3. Never silently `trim()`, `toLowerCase()`, truncate, or alter passwords outside published and tested rules.
4. Enforce reasonable maximum input sizes to prevent DoS while avoiding overly low caps or silent truncation of long passwords.
5. Keep plaintext out of telemetry, error reporting, or unnecessary asynchronous queues.

**Length and limit validation** does not mean forcing special characters and 30-day rotations. Policy should prioritize length, blocking common/compromised passwords, and supporting password managers, while meeting current organizational mandates.

### Verifier Storage Pseudocode

```text
registerOrChangePassword(actor, accountId, candidate):
    require canManageCredential(actor, accountId)
    require secureAuthenticatedChannel()
    require credentialEnrollmentOrReauthenticationPolicySatisfied(actor)
    require passwordPolicy.accepts(candidate)
    require not knownCompromisedPassword(candidate)

    salt = CSPRNG.generateSaltForApprovedKDF()
    encodedVerifier = passwordKdf.hash(
        password=candidate,
        salt=salt,
        params=approvedCostParameters(),
        pepper=pepperProvider.ifConfigured()
    )

    credentialStore.replaceVerifierAtomically(
        accountId=accountId,
        encodedVerifier=encodedVerifier,
        changedAt=now()
    )
    audit.recordPasswordChangedWithoutSecret(accountId, actor)
    invalidateSessionsOrCredentialsAsPolicyRequires(accountId)
    return SUCCESS
```

This is **pseudocode describing responsibilities**; `hash(..., pepper=...)` is not a universal library signature. In practice, use trusted SDKs, protect memory/secrets within platform capabilities, and handle pepper logic separately if the library lacks direct support.

## 9. Password Verification Flow at Sign-In

When a user signs in, the system fetches the account's verifier and invokes the library-provided `verify(candidate, storedVerifier)` function. It parses the algorithm/parameters/salt from the verifier, computes the check accordingly, and returns a safe result.

```mermaid
sequenceDiagram
    autonumber
    participant U as User
    participant A as Application
    participant V as Credential Verifier
    participant D as Password Hash Store
    U->>A: Submit identifier + password over TLS
    A->>A: Check throttling and account policy
    A->>D: Look up verifier by account ID
    D-->>A: Encoded hash + metadata
    A->>V: Verify(candidate, stored verifier)
    V-->>A: Match / no match
    A->>A: Check MFA and JML state
    A-->>U: Valid session or safe rejection
```

**No hash decryption is needed.** The system computes and compares inside a designed verification routine. With a proper library, never hand-write `==` string comparisons on hashes when a standard `verify` function exists; the library handles format, salt, parameters, and comparison per its design.

### Online Attack Controls

- Rate limit by account, source, and attack signals; avoid letting adversaries weaponize lockouts to DoS legitimate users.
- Login error messages must not overly disclose account existence or specific status.
- Enforce appropriate MFA, especially for privileged rights; prioritize phishing-resistant factors where needed.
- Evaluate account/identity state from authoritative sources, not just hash matches; Leavers must still be prevented from creating new sessions.
- Enforce resource caps on KDF execution, monitoring queues and anomalies to resist DoS.
- Handle non-existent accounts so response differences cannot enumerate usernames; measures like verifying a suitably calibrated **dummy verifier** can help balance execution paths, though they do not replace monitoring and rate limiting.

### Computational Resources and Latency

Intentionally using an expensive KDF does not mean letting any client consume unbounded CPU/RAM. Quantify max concurrent requests, memory allocation per worker, and capacity under attack waves. Parameters must be **benchmarked under load**, with concurrency limits and tuning plans as infrastructure changes.

## 10. How Does Password Storage Relate to IdP, SSO, and SCIM?

Not every application should maintain its own password verifier table. Modern IAM architectures generally **centralize authentication at the IdP** and have applications trust outcomes via protocols like OIDC or SAML.

| Component | Needs to Store User Password Verifiers? | Related Responsibilities |
|---|---|---|
| **IdP with password sign-in** | Usually yes, if the IdP itself manages passwords | Hashing, verification, enrollment/recovery, MFA, and account locking |
| **Fully SSO-enabled application** | Usually **no** need to store passwords for SSO users | Verify valid tokens/assertions, correlate accounts, and enforce authorization |
| **App with local fallback accounts** | May need to if local sign-in persists | Protect separate verifiers; reduce/govern fallback login paths |
| **SCIM service provider** | Not always; depends on target sign-in mechanism | Sync Users/Groups/states; do not blindly receive or export passwords |
| **IGA** | Usually does not need employee passwords solely to govern access | Approvals, governance, JML, auditing, provisioning orchestration |
| **API resource server** | Does not need user passwords when receiving valid access tokens | Validate tokens and enforce RBAC/ABAC on resources |

**SCIM is not a sign-in protocol.** SCIM models identity resource management, yet password-attribute capability in an integration (if supported and securely designed) is no excuse to broadcast real passwords to multiple applications. SSO integrations should avoid forcing every target system to receive the same user password.

**OIDC/SAML** primarily convey authentication outcomes across trust boundaries without requiring relying apps to know passwords. Organizations must still protect sessions, refresh tokens, local permissions, and accounts bypassing the central IdP.

### Responsibilities When the IdP Authenticates Successfully

A valid token reflects only an authentication result within issuer, audience, lifetime, and policy scope. It **does not automatically prove** the user still belongs to their current department or may read sensitive data. Applications must still check **RBAC/ABAC, tenant isolation, contract status**, and handle stale sessions/tokens when permissions change.

## 11. Password Policy and Algorithm Upgrades Over Time

A system outlives the lifespan of any single KDF configuration. Parameters and algorithms should therefore be treated as **versioned configuration** with review schedules, not permanent static values.

### When Is Rehashing Needed?

**Rehashing** may be needed when:

- An old algorithm no longer meets required protection levels, such as an earlier fast hash or an overly weak configuration.
- Argon2id/scrypt/PBKDF2 settings are upgraded as hardware and operational capacity evolve.
- Format/metadata versions or pepper procedures change per plan.
- The user sets a new password or signs in successfully against an old verifier and the system can safely upgrade it.

**Rehashing requires a candidate password supplied in a trusted workflow.** You cannot take an old hash and "hash it one more time" and treat it as equivalent to generating a fresh password verifier with a better KDF on the password itself. In particular, naive wrapping can preserve flaws of the old tier and complicate migrations.

### Opportunistic Rehash at Sign-In

A common implementation strategy:

```text
authenticateAndMaybeUpgrade(accountId, candidate):
    record = credentialStore.load(accountId)

    if not verifyUsingRecordedAlgorithm(candidate, record):
        return AUTHENTICATION_FAILED

    require identityAndAccountActive(accountId)
    require otherAuthenticationPolicySatisfied(accountId)

    if hashPolicy.needsUpgrade(record):
        newVerifier = approvedPasswordKdf.hashWithFreshSalt(candidate)
        credentialStore.compareAndSwapVerifier(
            accountId,
            expectedVersion=record.version,
            newVerifier=newVerifier
        )
        audit.recordVerifierUpgradeWithoutSecret(accountId)

    return AUTHENTICATED
```

Rehash only after **successful password verification**, enforcing update authorization, maintaining safe concurrency state, and without logging plaintext. `compare-and-swap` or an equivalent mechanism prevents overwriting if the user changes their password concurrently with an older login request.

### Dormant Accounts and Very Old Hashes

If a user does not sign in for a long period, login-time migration never runs. Establish a policy to **require a reset at next login, disable unneeded accounts, or track exceptions**. Never retain weak verifiers on privileged accounts indefinitely merely because the owner rarely signs in.

## 12. Migrating from Legacy Systems

Many enterprises integrate older apps storing MD5, SHA-1, weakly configured bcrypt, or custom formats. Safe migration begins with **inventorying real state**, not copying an entire password column to a new system and calling it modernized.

| Legacy State | Handling Option | What to Avoid |
|---|---|---|
| Plaintext / reversibly encrypted passwords | Treat as high risk, eliminate readability, establish new KDF via secure workflow, assess incident response | Migrating plaintext across multiple target systems |
| Salted fast hash | Verify against legacy algorithm within a controlled window; generate new verifier when valid users supply passwords | Keeping the weak algorithm permanently as default |
| Bcrypt with input limits | Inspect library behavior and potential truncated passwords; plan proper transition | Assuming all long Unicode strings were hashed in full |
| Usable PBKDF2/bcrypt with low cost | Evaluate parameters, apply gradual rehash or policy-driven reset | Arbitrarily raising cost on old verifiers without understanding format |
| Unknown algorithm/format | Isolate, investigate, and build a verified reset path | Guessing formats and experimenting directly on production data |
| Full SSO, no local password | Do not build new password storage; manage linked accounts and sessions | Forcing SSO users to create unnecessary local passwords |

**Never bulk-reset all users to the same default password** for migration convenience. If resets are needed, use a new-credential setup workflow with verified recovery channels and identity checks.

### Cutover Plan

1. Inventory everywhere passwords or verifiers may reside: IdP, local apps, exports, backups, and support tools.
2. Identify algorithms/formats and technical constraints; do not read plaintext unless genuinely justified, authorized, and specially safeguarded.
3. Choose standard KDF, policy, and libraries; test Unicode and long-password compatibility.
4. Build a bounded legacy verification flow with rehashing or user resets.
5. Use safe telemetry to track migration rates without logging secrets.
6. Gradually shrink accounts holding only legacy verifiers; expire the transition window and retire legacy verification paths.
7. Reconcile JML accounts and permissions, especially ensuring Leaver accounts are never reactivated during migration.

## 13. Password Reset, Password Change, and Account Recovery

**Password reset** typically occurs when a user forgets their password or loses authentication factors. **Password change** is typically initiated proactively by an authenticated user. The two flows carry distinct risk levels and verification steps.

### When Users Change Passwords

Require a sufficiently strong authentication signal matching risk, check new password policy, generate a fresh salt and new verifier. Afterward, consider **invalidating related sessions/refresh tokens** or requiring re-authentication where needed; updating the password verifier does not automatically destroy all issued tokens.

### When Users Forget Passwords

A secure recovery flow typically:

- Accepts requests without overly disclosing whether an account exists.
- Uses a pre-registered recovery channel or method, or re-proofs identity per risk level.
- Issues a random **reset token** scoped to one account/action, time-limited, and ideally single-use.
- Stores recovery tokens in an **appropriately protected verification form**, never plaintext ready for immediate replay; protects transit channels.
- Upon valid token redemption, allows setting a new password and creates a new verifier; invalidates consumed tokens/recovery paths.
- Notifies of the event, handles sessions/credentials per policy, and writes audits without passwords or tokens.

Never email the "old password": a system storing password verifiers properly **cannot read back the old password**. Having Helpdesk ask users to supply their password is likewise not an appropriate identity verification step.

**Account recovery is a bypass path that can weaken MFA.** If an account uses a phishing-resistant passkey yet anyone knowing a birthdate and employee ID can reset the password, the overall system fails its intended protection level.

## 14. Password Storage in the Joiner–Mover–Leaver Lifecycle

### Joiner: Establishing Verifiers for the Right Subject

At Joiner, the HRIS/contract source confirms the business relationship, IAM assigns canonical identifiers, and **identity proofing/enrollment** ensures authenticators bind to the right person. If the IdP manages passwords, SSO apps do not need separate passwords. Where local accounts are mandatory, use a controlled initialization flow, secure transit, and KDF verifier storage from day one.

Avoid issuing a shared "department default password" to every Joiner. Any legacy temporary initial password must be unique, usage-limited, required to change per workflow, and prioritized for retirement when better options exist.

### Mover: Password Change Is Not Always Required

When an employee transfers departments, the priority is **re-evaluating RBAC/ABAC, privileged rights, MFA methods, and active sessions**. Department transfers **do not automatically require a password change** unless there is suspected compromise, policy mandate, or a change in credential stewardship.

However, moving to a sensitive administrative role may require stronger factors, passkeys/security keys, or separate privileged accounts; avoid reusing one password across multiple admin accounts.

### Leaver: Disabling Login Paths and Handling Verifiers

When the HRIS, sponsor, or contract source confirms a Leaver, the IdP/applications must **block login capability at the approved effective time**, while handling sessions, refresh tokens, API keys, local accounts, and residual permissions according to each system's capability.

Should the `password_hash` column be deleted immediately or the account kept disabled? That depends on data policy, rehire workflows, retention obligations, app constraints, and audit requirements. **Retaining a verifier for a lawful process does not permit authentication**: systems must verify lifecycle status and refuse new sessions for ineligible accounts. When no basis remains to retain credentials, destroy or delete them per defined procedures.

**Do not equate a deleted `passwordHash` with revoked application access.** A session or token issued before Leaver may still be accepted if apps do not check current state. Combine deprovisioning via SCIM/API, token/session policies, and reconciliation.

### Rehire

If an employee returns, verify the new relationship, re-check identity/account correlation, and **re-enroll or re-verify authentication factors** per policy. Never automatically restore old permissions, reset links, groups, or recovery channels simply because an email matches.

## 15. Service Accounts, API Keys, and Machine-to-Machine Secrets

**Service accounts/workload identities** do not usually sign in interactively like employees. If an automated job needs to call an API, prefer **managed identities, workload federation, OAuth 2.0, mTLS, or short-lived tokens** when architecture and products support them, rather than assigning a shared human password across services.

Two scenarios must be distinguished:

1. **Application verifying human passwords:** stores a one-way password verifier via a KDF. The application **never needs to read back** the password.
2. **Service needing a secret to log into another system:** it may need to retrieve the secret to present to the recipient. This is a **secret management** problem, typically requiring a vault/KMS, encryption, access control, auditing, rotation, and expiration; a secret that must be presented cannot always be replaced by a one-way hash.

For example, the `svc-invoice-export` service uses a static password for a legacy system. The system must register owner, purpose, expiration, and least privilege; store the secret in a secret manager, never hardcode it in repositories or logged environment variables, and plan migration to short-lived credentials when feasible.

**The Leaver event of an engineer who created a service account is not automatically a Leaver of the service.** IAM must transfer ownership, review permissions and credentials. When the workload itself retires, revoke secrets, tokens, certificates, and permissions, and reconcile any remaining access paths.

## 16. Protecting Verifiers in Infrastructure and Operations

A strong hashing algorithm loses its advantage if the storage system lacks surrounding controls.

| Control Layer | Goal | Measures |
|---|---|---|
| **Database access** | Restrict who can read or alter verifiers | Least-privilege DB accounts, operational role separation, and auditing |
| **Backup protection** | Prevent old copies from leaking data | Encryption, access controls, retention, timely deletion, secure restore tests |
| **Pepper/secret manager** | Separate supplementary secrets from hash DB | KMS/HSM/vault, workload-identity access, key versions, and rotation |
| **Logging/observability** | Keep inputs and secrets out of auxiliary tools | Redaction, error-log testing, APM and trace access controls |
| **Transport** | Protect plaintext during login/password changes | TLS, anti-downgrade, secure endpoint and cookie settings |
| **Application** | Prevent unauthorized reading/editing of verifiers | Parameterized queries, authz on change/reset actions, service endpoint controls |
| **KDF resources** | Balance brute-force cost with service stability | Benchmarking, concurrency limits, throttling, DoS alerting |
| **Auditing** | Trace actions on credentials | Log actor, `identityId`, timestamp, change type, outcome; never log secrets |
| **Legacy system copies** | Eliminate weak verifiers and stale data exports | Inventory, migration deadlines, and secure deletion workflows |

Prevent support staff or unrelated applications from directly querying the `password_hash` column without a valid operational purpose. **Hashes remain sensitive authentication data**: they can be exploited offline to compromise accounts if users chose weak passwords.

### Credential Stuffing and Password Spraying Are Not Solved by Hashing

When an attacker **already knows the correct password** from another leak, a securely hashed system still verifies that password as matching. Pair it with **phishing-resistant MFA, breached-password checks, rate limiting, and anomaly detection**. Do not treat raising Argon2id parameters as sufficient defense against all online attacks.

## 17. Responding When Password Verifiers Are Exposed

If unauthorized access to hash tables, backups, or password storage systems is detected, evaluate and act per incident response procedures.

1. **Contain:** identify the leak source, exposed data, algorithms, parameters, salts, peppers, and affected systems; preserve evidence safely.
2. **Assess exposure severity:** fast legacy hashes and weak passwords raise guessing risk; whether a pepper remained safe significantly affects exposure yet does not eliminate risk entirely.
3. **Stop ongoing access:** patch vulnerabilities, revoke exposed admin/connector credentials, tighten DB permissions, secure backups and endpoints.
4. **Decide reset/rotation:** force affected users to reset passwords or apply additional controls per severity; address sessions/tokens and recovery methods if at risk.
5. **Notify and assist:** fulfill legal/policy notification duties; help users identify password reuse and adopt password managers/MFA.
6. **Upgrade design:** update KDF/parameters, pepper management, access boundaries, and log hygiene; inspect old copies/verifiers too.
7. **IAM reconciliation:** verify privileged, guest, Leaver, and service accounts retain no anomalous access paths.

**Never declare "hashes were salted so the leak doesn't matter."** Salts thwart precomputed tables and cross-account attacks, yet do not eliminate the risk of short, common, or reused passwords. Nor can a pepper be assumed safe if the server handling it was compromised.

## 18. Real-World Scenario: From Legacy App to SSO

An enterprise runs a ticketing app with a `users(password_md5)` table. The company standardizes IAM via an IdP with SSO and wants to migrate the app to OIDC. Meanwhile, there are new hires, department transfers, and departures.

**Discovery phase.** The IAM team confirms the verifier column uses plain MD5 and some backups retain older data. This is risky because MD5 is fast for offline guessing. They do not attempt to decrypt or extract old passwords to push into the new IdP.

**Transition phase.** The app receives authentication from the IdP via OIDC, mapping accounts on a verified stable key. Users enroll new authentication factors at the IdP through a high-trust workflow. Users still needing local login during the transition window must use a proper KDF; legacy paths are time-boxed and monitored. Once SSO completes, the app stops creating unnecessary local passwords.

**Joiner.** New hires are confirmed by HRIS and proofed per policy. IAM/IdP create identities and login methods; the ticketing app receives accounts via SCIM/API or links via SSO. There is no "shared password for all new hires."

**Mover.** An employee moves from support to audit; IGA updates permissions from `ticket-edit` to `ticket-audit-read`. The IdP keeps authenticating while the app enforces the new permissions and handles old sessions/claims by risk. Passwords are not forced to change without a credential-specific reason.

**Leaver.** HRIS emits a termination event. IdP and apps block logins, revoke permissions, and reconcile sessions/tokens. Legacy verifier columns in old backups enter a retention and risk-handling plan; disabling the IdP never excuses ignoring local fallback logins.

**Desired outcome:** wherever passwords must be managed, verifiers use a trustworthy KDF; SSO-enabled apps keep no separate passwords; all authentication and authorization paths follow JML. Both active data and verifiers in legacy systems/backups are handled responsibly.

## 19. Common Mistakes

**Mistake 1 — "It's hashed with SHA-256 so it's safe."** Fast hashes are unsuitable as password verifiers; use a dedicated KDF like Argon2id with unique salts and evaluated parameters.

**Mistake 2 — Using a shared salt or an email-derived salt.** Salts must be randomly generated per verifier, not merely strings that look unique.

**Mistake 3 — Storing a pepper next to hashes or hardcoding it in source.** Supplementary secrets must be protected in a separate system with access controls and a rotation plan.

**Mistake 4 — Setting KDF cost to maximum without benchmarking.** Can exhaust RAM/CPU under concurrent load, creating DoS opportunities.

**Mistake 5 — Silently truncating long passwords to fit bcrypt limits.** Can cause distinct strings to verify identically, especially with multi-byte Unicode.

**Mistake 6 — Custom "password encryption" keeping the decryption key in the same DB.** If both leak, attackers recover passwords en masse.

**Mistake 7 — Sending passwords in logs, emails, or SCIM events.** Secrets replicate into multiple access zones, amplifying blast radius if one leaks.

**Mistake 8 — Only resetting passwords while ignoring active sessions/tokens.** Existing sessions can remain usable after the verifier changes.

**Mistake 9 — Treating a successful SSO login as proof that resource permissions are still valid.** Permissions must be enforced via RBAC/ABAC; Mover/Leaver can change rights between logins.

**Mistake 10 — Using one-way password hashing for secrets a service must present to call APIs.** That is a secret-management problem requiring a vault and a strategy to reduce static credentials.

**Mistake 11 — Reopening old credentials on rehire solely because the email matches.** Must verify identity linkage and govern recovery methods before activation.

## 20. Password Storage Design Checklist in an IAM System

1. **Scope:** Does the app truly need local password verification, or can it use IdP/SSO without storing verifiers?
2. **Algorithm:** Has a maintained KDF been selected with settings benchmarked on real hardware and concurrency?
3. **Salt:** Generated uniquely via CSPRNG and managed through standard libraries?
4. **Pepper:** If used, is the secret isolated from the DB with least privilege and rotation/compromise procedures?
5. **Format:** Do records store algorithm, parameters, salt, and hash properly, supporting per-verifier reads and upgrades?
6. **Input:** Are passwords sent over TLS, handled consistently for Unicode/length, never silently truncated, and kept out of telemetry?
7. **Policy:** Are long passwords supported, breached passwords blocked, online guessing throttled, and MFA enforced appropriately?
8. **Registration/change:** Can only authorized actors create/replace verifiers, with step-up/re-auth and secret-free logging?
9. **Recovery:** Do reset tokens have proper scope, expiry, single-use semantics, protected storage, and proofing?
10. **Verification:** Does verification use library `verify` functions, curb timing/enumeration leaks, and bound KDF resources?
11. **Migration:** Is there a plan for MD5/SHA/legacy verifiers, opportunistic rehashing, and dormant accounts?
12. **JML:** Do Joiners bind credentials to the right person, Movers update policies, and Leavers block sessions, tokens, and local logins per authoritative state?
13. **SCIM/SSO:** Are passwords prevented from scattering to apps that don't need them, and are local permissions reconciled?
14. **Service accounts:** Are human password verifiers separated from M2M presentation secrets, with owners and rotation?
15. **Data/backups:** Do hashes, peppers, replicas, logs, and legacy systems have suitable retention, encryption, permissions, and deletion?
16. **Incidents:** Can the team identify which verifiers leaked, force resets, revoke sessions, upgrade KDFs, and track outcomes?

**Secure password storage starts with not needing to know users' passwords again.** Instead of storing plaintext or fast hashes, systems use a password hashing/KDF with unique salts and proper parameters, optionally complemented by an independently managed pepper. Combined with input controls, change/reset workflows, IdP/SSO, MFA, RBAC/ABAC, provisioning, and Joiner–Mover–Leaver events, IAM can minimize fallout when verifier data leaks **and** effectively revoke access paths that are no longer valid.
