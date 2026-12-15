# Storing the Pepper Outside the Database

**Chapter:** Pepper  
**Topic:** Storing the pepper outside the database  
**Module Scope:** `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` — storing and verifying passwords securely against offline guessing; distinguishing password hashing from general encryption; using salts, choosing Argon2id/bcrypt/scrypt/PBKDF2, tuning costs, upgrading hashes, and protecting login flows.

## Learning Objectives

After studying this lesson, learners can:

1. Explain what a pepper is and why **a pepper must be protected in a different boundary from the database containing password hashes**.
2. Distinguish between a salt, a pepper, a data encryption key, and the computational cost of a password KDF.
3. Choose how to store a pepper in a **secret manager, KMS, or HSM**, restrict access permissions, and control how the application uses the secret.
4. Illustrate the process of creating/verifying a peppered hash without storing the plaintext password, exposing the pepper, or undermining the role of the salt/Argon2id.
5. Formulate plans for handling **pepper compromise, loss, and rotation**, as well as balancing availability against offline guessing defense.

## 1. What Is a Pepper?

A **pepper** is a system-managed secret value incorporated into the creation and verification of password hashes. It can be shared across many accounts within the same scope, unlike a **unique random salt per password**. A pepper serves as an additional layer of defense in case an attacker only copies password verifier data from the database.

Suppose the accounts table contains the hash, salt, and Argon2id parameters. If the table leaks, an attacker can test candidates offline. **When a pepper is added that the DB neither contains nor has read access to**, a copy of the hash table alone is usually insufficient to compute the corresponding verifier for a candidate password. The attacker must obtain access to the pepper or find another attack vector.

This capability **depends on the threat model**:

- If **only the DB and DB backups are leaked**, a separately held pepper can hinder or prevent checking candidate passwords offline from that data.
- If **both the DB and pepper are leaked**, the pepper's extra defense layer is gone; the password KDF, unique salts, and hard-to-guess passwords must still be strong enough.
- If an adversary can **call a peppered service without limits**, the secret may not be read directly, yet the service becomes a guessing oracle. Authentication, permission restrictions, and rate controls are required.
- If an adversary gains **code execution or process memory read access on the application**, a pepper loaded into memory may be extracted. Using a non-exportable HSM/KMS key can narrow certain risks, though invocation permissions for MAC/verify operations still need protection.

**A pepper is an additional layer of defense, not a replacement for a password KDF.** Combining a pepper with direct SHA-256 does not make SHA-256 a sufficiently secure password hash if the pepper leaks. For new systems, Argon2id with an independent salt and appropriate parameters is the foundation; a pepper adds resilience when an attacker only obtains the DB.

## 2. Salt, Pepper, Password KDF, and Encryption: Where Do They Differ?

| Component | Must Be Secret? | Typical Location | Purpose |
| --- | --- | --- | --- |
| **Salt** | No | Stored alongside password hash in DB | Makes hashes of identical passwords differ; limits shared precomputed tables |
| **Pepper** | **Yes** | Secret manager, KMS/HSM, or separate secret store | Increases resilience when the hash DB is leaked while the system secret is not |
| **KDF Parameters** | No | In the hash format or DB metadata | Specifies memory, time, or iteration costs for verification |
| **Password hash/verifier** | Sensitive data; access should be restricted | Authentication DB | Checks candidate passwords without storing the original password |
| **Data encryption key** | Yes | KMS/HSM or vault as required | Encrypts/decrypts data requiring plaintext recovery; distinct from password hashing |

- **Salt** must be randomly generated per password record, normally via a trusted password hashing library. Do not use a username, current timestamp, or a shared static salt.
- **Pepper** needs to be sufficiently random, unpredictable, and managed as a secret. For example, a random **256-bit (32-byte)** HMAC key is a common design when the pepper mechanism uses HMAC-SHA-256. Exact sizes must match the algorithm and cryptographic policy.
- **Argon2id, scrypt, bcrypt, PBKDF2** make each password guess resource-intensive in different ways. A pepper does not eliminate the need to benchmark and upgrade KDF parameters.
- **Two-way encryption** allows decryption with a key. Password hashing does not store a decryptable original password. A pepper is not a "key to decrypt password hashes."

A common conceptual mistake is calling a pepper a "secret salt" and storing both in a DB row. If an attacker obtains both the pepper and the salt from the same DB copy, **the protection boundary has failed**.

## 3. Why Is Separating the Pepper from the Database Mandatory?

Separating the pepper from the DB is only useful when it creates a **real difference in access permissions and exposure paths**.

Examples of DB exposure paths that do not necessarily expose a separate secret include: a read-only DB account compromise, stolen DB backups, misconfigured analytics exports, or SQL injection allowing user-table reads. If the pepper is also stored in another DB row, a different schema under the same read permissions, or a shared backup, an attacker can still obtain both.

### Required Boundary

```mermaid
flowchart LR
    A["Authentication Application"] -->|Read accounts| B["Database: hash + salt + metadata"]
    A -->|Least-privilege access| C["Secret Manager / KMS / HSM"]
    C -->|Controlled pepper or MAC op| A
    D["Attacker with DB copy"] -.-> B
    D -.->|"No implicit read access"| C
```

**Separating storage locations alone is not enough.** If an automated DB dump includes `.env` files, configuration files, Kubernetes secrets, or tokens authorized to call KMS, an adversary can still obtain or abuse the pepper. The boundary must cover permissions, workload identity provisioning, network access, logs, and administration.

| Storage Method | Assessment | Reason |
| --- | --- | --- |
| Pepper next to `password_hash` in the users table | **Unsuitable** | A single DB breach exposes all verification data |
| Pepper in a `config` table of the same DB | **Unsuitable** | Changing the table name does not create a security boundary |
| Pepper hardcoded in source code or image | **Unsuitable** | Can leak via repository, artifacts, developer machines, pipelines, or logs |
| Pepper placed in the same backup file as the DB | **Unsuitable** | One backup incident defeats the pepper layer |
| Pepper in an environment variable provisioned by a secret manager | Usable depending on risk model | Must restrict env reads, process dumps, debugging, logs, and secret lifecycle |
| Pepper stored in a secret manager separate from the DB | **Common choice** | Provides access control, auditing, versioning, and secret distribution |
| Non-exportable HMAC key in KMS/HSM, app calls MAC op | Suitable for stricter key protection needs | Reduces key exposure in app memory; must control call permissions, latency, quotas, and availability |

### How Do Secret Manager, KMS, and HSM Differ?

- **Secret manager** stores and distributes secrets such as HMAC key bytes to authorized workloads; the application typically loads the key into memory when needed. Integration is relatively straightforward, though the process must protect the pepper value in memory.
- **KMS** manages cryptographic keys, grants identity-based permissions, and may offer HMAC/MAC APIs depending on the provider, key type, and service. Not all KMS services have identical features, speeds, or usage models.
- **HSM** protects keys in dedicated hardware and can perform cryptographic operations without exporting the key to the application, depending on device and configuration. A non-exportable key does **not** mean verification calls can be unlimited or that the system cannot be abused.

In all three cases, **invocation permissions** must be managed. An application token could call HMAC for arbitrary candidates even without viewing the key value; if the API lacks proper constraints, that remains an attack vector.

## 4. Designing Peppered Password Creation and Verification Flows

There are multiple ways to combine a pepper; choose an approach that is **properly designed and evaluated**, with a versioned storage format. Two common patterns:

### 4.1. HMAC Before the Password KDF (*Pre-Hash Pepper*)

One approach computes:

```text
prehash = HMAC-SHA-256(key = pepper, message = domain || password_bytes)
verifier = Argon2id(prehash_encoded, random_salt, m, t, p)

Store in DB:
  - verifier in Argon2id format with salt + parameters
  - pepper_id (secret version ID, not a secret)
  - scheme_version (pre-processing/normalization format)
Do not store:
  - plaintext password
  - prehash
  - pepper
```

`domain` is a fixed context label separating key usage purposes, e.g., `pwd-prehash-v1\x00`. Since HMAC takes both the password and the pepper, an adversary **who only has the DB** cannot reconstruct `prehash` for each candidate. Argon2id then applies a unique salt and cost parameters as usual.

Points to note:

- If using bcrypt with pre-processing, carefully review the **72-byte** limit, NUL bytes, and input encoding; do not pass raw binary digests into bcrypt assuming all libraries handle them identically.
- A pepper key can affect **all accounts** sharing that key version. Thus, permissioning and rotation procedures have system-wide impact.
- When verifying, use the **exact pepper and pre-processing policy** used at record creation. Changing the mechanism without preserving legacy verification can lock out valid users.
- The `prehash` value in this model acts like a password-equivalent secret for checking the password hash; **never write `prehash` to logs, metrics, or the DB**.

### 4.2. HMAC After the Password KDF (*Post-Hash Pepper*)

The second pattern derives a value using the password KDF with salt and parameters, then uses the pepper as an HMAC key over the result:

```text
derived = Argon2id(password, random_salt, m, t, p)
tag = HMAC-SHA-256(pepper, domain || metadata || derived)

Store:
  - salt + parameters + scheme version + pepper_id
  - tag
Do not store:
  - password
  - unprotected derived value
  - pepper
```

**Very common pitfall:** if the DB stores both `derived` (the unpeppered hash) **and** `tag`, an attacker can ignore `tag` and test passwords directly against `derived`, rendering the pepper virtually useless against DB leaks. The verifier must be designed so there is **no offline matching path using only DB data**. A simple post-hash setup requires manually managing more metadata and cryptographic operations; implement it only after thorough review and independent testing.

Both approaches depend on a pepper secret genuinely separated from the DB. Avoid inventing nested hash chains, concatenating peppers arbitrarily, or substituting a pepper for a salt.

## 5. Python Example: Pepper in a Secret Manager, Argon2id in the Database

The following example illustrates **HMAC-SHA-256 before Argon2id**. The `argon2-cffi` library generates the salt and stores parameters in the PHC string. The code receives the pepper from a secret-provider function **outside the DB**; actual secret manager/KMS calls depend on the environment.

```python
# Illustration: python -m pip install argon2-cffi
import hashlib
import hmac
from collections.abc import Callable

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError

SCHEME = "argon2id-hmac-sha256-prehash-v1"
DOMAIN = b"password-prehash-v1\x00"

hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB: 64 MiB, illustrative value
    time_cost=3,         # Benchmark before production use
    parallelism=1,
    hash_len=32,
    salt_len=16,
)

def _prepare(password: str, pepper_key: bytes) -> str:
    if not isinstance(password, str):
        raise ValueError("Invalid password")
    if len(pepper_key) < 32:
        raise ValueError("Pepper key length is insufficient")

    # UTF-8/Unicode policy must be consistent across all flows and versions.
    # hexdigest() produces a fixed-length ASCII string with no NUL bytes.
    digest = hmac.new(
        pepper_key,
        DOMAIN + password.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return digest

def create_verifier(
    password: str, *, pepper_id: str, pepper_key: bytes
) -> dict[str, str]:
    return {
        "scheme": SCHEME,
        "pepper_id": pepper_id,       # Key version ID, not the key
        "password_hash": hasher.hash(_prepare(password, pepper_key)),
    }

def verify_password(
    password: str,
    record: dict[str, str],
    get_pepper: Callable[[str], bytes],
) -> bool:
    if record.get("scheme") != SCHEME:
        raise ValueError("Unsupported password verifier format")

    # get_pepper() must fetch the key by ID from an off-DB secret system.
    # If the secret store is unreachable: fail closed, handle service error;
    # DO NOT attempt to verify without pepper or turn errors into valid logins.
    pepper_key = get_pepper(record["pepper_id"])
    candidate = _prepare(password, pepper_key)

    try:
        return hasher.verify(record["password_hash"], candidate)
    except (VerificationError, InvalidHashError):
        return False
```

An example record only needs the following fields:

```json
{
  "scheme": "argon2id-hmac-sha256-prehash-v1",
  "pepper_id": "pepper-2026-q4",
  "password_hash": "$argon2id$v=19$m=65536,t=3,p=1$<salt>$<hash>"
}
```

The strings `<salt>` and `<hash>` are placeholders only, **not** real hash values. Neither the pepper nor the plaintext password resides in the record. The secret manager can tag versions and workload permissions; the application DB stores only the **non-secret version ID**.

**Intentional limitations of the example:**

1. Does not yet check **input length**, rate limits, MFA, session protection, or full Unicode handling. Applications must apply a consistent password intake/normalization policy before `_prepare`.
2. Does not demonstrate real KMS/HSM calls. If the key is non-exportable and MAC can only be invoked via API, an adapter implementing proper HMAC semantics with authentication and quota control is needed.
3. Legacy hashes using other schemes require corresponding verifiers; do not alter `DOMAIN` for existing records.
4. `64 MiB / 3 passes / 1 lane` is illustrative. Benchmark under load and cross-check current recommendations.
5. This method uses **keyed pre-processing** before Argon2id; review the design, libraries, and upgrade mechanism before production deployment.
6. If `get_pepper` fails, return an **appropriate temporary authentication or service error**, rather than claiming the user's password is wrong. Never expose secret details in responses.

### Why Not Let `get_pepper` Read from a DB Table?

Suppose the application executes `SELECT key FROM app_config WHERE name = 'pepper'`. When an attacker dumps the DB, they retrieve both the key and the hashes. Instead, `get_pepper` must authenticate an authorized workload, read from a **secret store with independent policies**, or invoke a non-exportable cryptographic operation in KMS/HSM.

## 6. Access Permissions and How Secrets Are Provisioned to Applications

### 6.1. Principle of Least Privilege

Only workloads that need to create or verify password hashes should be allowed to **use the pepper**. Do not automatically grant read access to analytics tools, reporting jobs, database migration accounts, customer support staff, or every service in the same cluster.

A deployment policy might distinguish:

| Role / Component | Pepper-Related Permissions |
| --- | --- |
| Production auth service | Read only required secret versions or invoke MAC operation per policy |
| Registration / password reset service | Permission to use pepper to create password verifiers if separate from auth |
| Reporting and analytics tools | No permission to read or invoke pepper |
| Database service account | No access to pepper |
| CI running unit tests | Uses only **separate mock** peppers, no access to production secrets |
| Incident recovery operator | Temporary access with approval/monitoring per procedure |
| Frontend/mobile software | **Never** receives the pepper; backend-only processing |

### 6.2. Workload Identity and Key Provisioning Paths

Practices to consider:

- Use short-lived workload identities/roles to access the secret manager, KMS, or HSM.
- Separate keys across **production, staging, and development**; avoid reusing the same pepper across environments.
- Allow reading only assigned secret paths/key IDs; do not grant wildcard access to the entire store.
- Restrict network egress and API permissions related to the secret store; enable auditing for suspicious reads or MAC calls.
- If caching the pepper in memory to reduce latency, define TTLs, reload mechanisms, revocation, and limit where copies exist.
- Avoid putting peppers into committed `.env` files, container images, build artifacts, configuration dashboards, crash dumps, traces, logs, or debug pages.

**Environment variables are not themselves a "secret manager."** Some environments safely inject variables from a secret management system with restricted permissions, yet values can still be read by debugging tools, observability utilities, or other appropriately privileged processes. Suitability depends on the threat model.

### 6.3. Non-Exportable HSM/KMS Keys Still Need Abuse Prevention

When every HMAC operation goes through an API, login traffic volume can pressure quotas, latency, and call costs. Before letting requests reach KMS/HSM, the application must enforce rate limits, caller service authentication, concurrency caps, and bounded retries.

Never allow unrestricted MAC invocation to become an "oracle" capable of testing arbitrary values. The system must control internal call points as well, while avoiding side effects that lock out legitimate users when the secret store is overloaded.

## 7. Data Exposure Scenarios and Scope of Protection

| What the Attacker Obtains | Post-Incident Capability | Role of the Pepper |
| --- | --- | --- |
| DB copy containing hashes, salts, algorithm, and parameters | Has data to test candidates if there is no additional secret | A separately stored pepper can prevent offline candidate checks using that copy |
| DB backup, without secret manager | Similar to DB-only exposure | Benefit holds if the backup contains neither the secret nor credentials to access it |
| DB plus config file containing pepper | Has both hashes and pepper | Pepper benefit is largely lost; KDF must still be strong |
| DB plus service access to KMS | Can invoke cryptographic operations per permissions; risk of guessing via service | Must control identity, quotas, usage scope, and auditing |
| DB plus memory read access on auth service | Can potentially extract pepper loaded into memory | Non-exportable key designs reduce raw key exposure, though not all abuse |
| User's original password leaked elsewhere | Can perform credential stuffing against valid endpoints | Pepper does not block login with a correct password; need MFA/passkeys and monitoring |
| Full control of authentication application | Can alter code, issue sessions, read accessible secrets | Pepper is not a standalone defense against full application takeover |

Therefore, explicitly document the assumption of **DB exposure without secret-store exposure** in the threat model. A pepper offers little help if all components share the same administrative permissions and are backed up together.

## 8. Pepper Versioning and Rotation

A pepper is typically shared across many accounts, so **rotation is more complex than changing a salt**. When a user changes their password or a new password verifier is generated, the system can use the new pepper version. However, it cannot recompute the pre-processed value of an unknown password from an old hash.

To support gradual migration, store **`pepper_id`** alongside each record. The ID is non-secret metadata, such as `pepper-2026-q4`, enabling the application to select the right key during verification. During a transition, the secret store may need to maintain **the active version and certain older versions**, with controlled permissions and expiration dates.

```mermaid
flowchart TD
    A["Begin using new pepper for new hashes"] --> B["Legacy account logs in"]
    B --> C["Fetch exact pepper_id linked to old hash"]
    C --> D{"Password verify succeeds?"}
    D -->|No| E["Generic authentication failure response"]
    D -->|Yes| F["Use verified password to create new hash"]
    F --> G["Fresh salt + active pepper + current KDF policy"]
    G --> H["Conditional update; avoid overwriting concurrent password change"]
    H --> I["Track progress, reduce reliance on old pepper"]
```

### Planned Rotation Procedure

1. Generate a new pepper using a secure random mechanism and store it in a secret store independent of the DB.
2. Assign a **version ID** to the key; grant the auth service read/call permission for the new key.
3. New hashes use the new pepper. Unmigrated accounts continue verifying with the old pepper.
4. After a **successful** login, create a new verifier from the newly verified password using a fresh salt, the new pepper, and the current password KDF configuration.
5. Write to the DB conditionally (*compare-and-swap*) so a concurrent password change is not overwritten.
6. Monitor how many records still reference the old pepper. For inactive accounts, plan to require a password change/recovery instead of keeping the old pepper forever.
7. Only disable and revoke permissions for the old key once access policies for all remaining dependent accounts have been addressed.

**You cannot simply edit `pepper_id` in the DB** and consider the hash migrated to the new pepper. Doing so breaks verification for the current verifier. Nor can you treat the stored hash as the "original password" and compute an equivalent new hash arbitrarily.

### Compromised Pepper vs. Expired Pepper

- **Routine rotation:** a grace period where two versions coexist for gradual migration may be acceptable if risk policy allows.
- **Suspected pepper compromise:** assess whether the DB may also have been exposed, revoke compromised permissions, replace the secret, consider forcing password resets, and strengthen account protections. Keeping a compromised pepper active too long to verify old accounts can prolong risk.
- **Complete loss of pepper:** once access to an old key version is gone, many designs cannot verify old passwords. A reliable password reset process is needed; neither the pepper nor the original password can be recovered from the hash.

## 9. Service Availability and Incident Recovery

A pepper increases DB resilience while creating an **operational dependency** on the secret manager/KMS/HSM. If the secret store fails, lacks permissions, has a key accidentally disabled, or exceeds quota, the system may be unable to verify user passwords.

Several decisions must be finalized before deployment:

| Operational Question | Design Guidance |
| --- | --- |
| What if the secret manager does not respond? | **Fail closed** for passwords; return an appropriate temporary error, never verify in pepperless mode |
| Should the pepper be cached in memory? | Balance latency, availability, and memory-dump exposure; define TTL/revocation/restart rules |
| Where is the pepper backed up/recovered? | Key backups and recovery capability **with separate permissions and protection zone from DB backups** |
| What if an old pepper is accidentally deleted? | Maintain a secure recovery runbook from a protected key store; if unrecoverable, require password resets |
| What if the key store is slow or hits quota? | Timeouts, circuit breakers, concurrency limits, and monitoring; avoid infinite retries |
| Will key rotation break logins? | Test old/new record verification, conditional version swaps, and rollback plans |
| Who is allowed to rotate/destroy a pepper? | Separation of duties, approvals, and auditing so a single action cannot lock out all accounts |

Distinguish **properly managed secret backups** from accidentally storing the pepper inside the DB backup. Protecting data during a DB breach requires that the secret store and its backups **do not share the same access path** as DB copies.

## 10. Protecting the Entire Login Flow, Not Just Password Hashes

A peppered solution can still be attacked via login endpoints or recovery flows. An attacker entering a valid password leaked elsewhere can still log in regardless of how strong the pepper is.

Specifically needed:

- **Multi-dimensional rate limiting:** per account, access source, device/risk signal; apply across mobile APIs and reset flows.
- **MFA/passkeys:** strengthen defense against credential stuffing and leaked passwords.
- **Block online guessing before resource-heavy KDF calls:** prevent fake requests from exhausting Argon2id CPU/RAM or KMS/HSM quotas.
- **Generic error messages:** avoid leaking whether an account exists; never expose key IDs or secret manager details to users.
- **Never log secrets:** ban plaintext passwords, prehashes, peppers, session tokens, and recovery codes; hashes are also sensitive data to keep out of arbitrary logs.
- **TLS and session management:** protect transport and sessions; a pepper does not replace transport security, token revocation, or CSRF protection.
- **Behavioral detection:** monitor login failures, KMS/HSM request volumes, anomalous secret access, and verification error rates.

**KDF cost and secret-store call cost must be measured together.** For instance, Argon2id configured at roughly 64 MiB RAM per verification can consume roughly 3.2 GiB RAM for 50 concurrent runs, excluding overhead. Concurrency limits and rate limiting help reduce the risk of attackers intentionally amplifying authentication load.

## 11. Common Implementation Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Storing pepper in the same DB as hashes | DB dump exposes both components | Use a secret store with independent permissions and backups |
| Hardcoding pepper in source code or Docker image | Leaks via repo, artifacts, build logs, developer access | Provision secrets at runtime via managed systems |
| Storing pepper in `.env` alongside DB backups | One backup leak reveals both secret and hashes | Separate backup pipelines and access permissions |
| Using a short guessable string like product name as pepper | Attackers can guess the secret | Generate sufficiently random keys via CSPRNG |
| Using pepper instead of a unique salt | Two users can share verifiers, aiding computation reuse | Use both unique salts and a pepper |
| Using direct SHA-256 because "there's a pepper" | If pepper leaks, offline guessing is cheap | Use a dedicated password KDF |
| Post-hash HMAC while still storing unpeppered hash | Attackers ignore the MAC and crack the raw hash | Store only the pepper-protected verifier |
| Logging `prehash` because "it's already hashed" | Prehash acts as a password-equivalent input | Treat prehash as a secret; do not log |
| Granting the auth service read access to all secrets | Expands blast radius if one service is compromised | Scope permissions by key ID/environment/function |
| Skipping pepper for "temporary logins" when KMS fails | Creates a weak or inconsistent verification path | Fail closed, handle service errors |
| Changing pepper while forgetting legacy credentials | Many users cannot log in | Version keys, verify old hashes, and migrate |
| Deleting a shared pepper when deleting one account | Can lock out other accounts | Delete only the account's verifier/record; manage key lifecycle independently |

## 12. Testing a Peppered System

The following tests must use test keys, **not production peppers**. Simulate DB exposure scenarios only in approved test or assessment environments using synthetic data.

| Scenario | Expected Outcome |
| --- | --- |
| Two users choose the same password | Different password verifiers due to unique random salts |
| Correct password, correct pepper ID | Verification succeeds |
| Wrong password, correct pepper ID | Verification fails safely, no secret leaked |
| Correct password, different pepper | Verification fails; does not fall back to pepperless mode |
| Auth service misconfigured without pepper read permission | Cannot verify; returns appropriate service error with alert |
| DB copy without pepper | No data sufficient to reconstruct HMAC prehash for candidate passwords |
| Both DB and pepper exposed in threat model assumption | Must rely on KDF strength, salts, and passwords; clear incident plan |
| Old pepper ID still active | Legacy records verify and rehash to the new pepper after successful login |
| Old key deleted prematurely | Tests detect dependent accounts unable to log in; key lifecycle prevents outage |
| Concurrent password change and login rehash | Newer hash is not overwritten by stale operation |
| KMS/HSM returns errors or exceeds quota | Fails closed, bounded retries, no unbounded queuing |
| Logs, traces, metrics, and crash reports | Contain no passwords, prehashes, or peppers |
| DB backups and key-store backups | Separate permissions/admin paths; evaluate shared exposure vectors |
| Password reset endpoint | New hash uses fresh salt and active pepper version; single-use, expiring reset token |
| Secret access from unauthorized workload | Blocked, with proper audit log/alert |

A critical test is ensuring **no location stores a verifier sufficient for offline testing with DB access alone**. Checking that the key sits in a vault is not enough if an unprotected hash remains in a table or log.

## 13. Scenario Exercise

An application stores Argon2id hashes for 500,000 accounts in PostgreSQL. The development team wants to add a pepper to reduce risk if database backups leak.

Option A: store a `PEPPER_VALUE` string in a `settings` table in the same DB and concatenate it to passwords before hashing.

Option B: generate a random HMAC key, store it in a secret manager with separate permissions from the DB, tag each record with a key version, apply pre-processing HMAC before Argon2id, and establish a hash upgrade workflow.

**Question 1.** Which option establishes a protection boundary when the DB is exposed?

**Hint:** Option B, provided secret manager access and backups are not exposed alongside the DB. Option A allows anyone with a DB dump to grab the pepper too.

**Question 2.** If the team also keeps Argon2id hashes **without a pepper** in a `legacy_hash` column, what happens?

**Hint:** Attackers can guess passwords offline against `legacy_hash`, bypassing the pepper. A policy to remove or protect legacy verifiers is needed rather than assuming adding an HMAC field suffices.

**Question 3.** Why can't all old hashes be immediately migrated to the new pepper using the DB alone?

**Hint:** Pre-processing HMAC requires the original password; old hashes do not reveal original passwords. Upgrades happen on successful login or via a secure password reset flow.

**Question 4.** If the secret manager goes down for 10 minutes, should the application try verifying with Argon2id without the pepper?

**Hint:** No. That breaks the verification design and can create a bypass path. Return a temporary service error, work on recovery, and maintain safe limits.

**Question 5.** If an old pepper version leaks while Argon2id hashes still use high cost, can we conclude no response is needed?

**Hint:** No. With the DB and pepper, adversaries can run offline guessing, even though the KDF makes each attempt expensive. Assess exposure scope, rotate, alert, strengthen auth controls, and require resets if necessary.

## 14. Self-Check Questions

**1. Must a pepper be kept separate from the salt?**  
Yes. A salt is typically public and varies per password; a pepper is a system secret that needs management separate from the hash store.

**2. Does a pepper stop credential stuffing when an attacker already knows the valid password?**  
Not directly. A pepper primarily raises resilience against offline guessing when hash data leaks. MFA/passkeys, rate limiting, and behavioral detection address stuffing risks.

**3. Does a secret manager guarantee the pepper can never leak?**  
No. Misconfigured permissions, compromised applications, logs, or process memory can still leak secrets. A secret manager helps establish boundaries and access governance, not replace system hardening.

**4. Why store only `pepper_id` in the DB instead of the pepper?**  
`pepper_id` is an identifier to pick the corresponding key version from the secret store; it is not the key itself. This enables verifying legacy records and gradual rotation.

**5. If using post-hash HMAC while still storing the raw KDF output, do you gain protection against DB leaks?**  
Hardly any. The raw KDF output still permits offline candidate checks; the HMAC portion can be ignored.

**6. Should deleting an account immediately delete a shared pepper?**  
No. Delete the account's password verifier and related credentials; destroying a shared pepper can lock out other accounts.

**7. Can you "rotate the pepper" simply by changing the key ID in the DB?**  
No. A new password verifier must be generated from the verified password with the new pepper or via a password reset workflow.

## Key Takeaways

**Storing a pepper outside the database** is only effective when the pepper is genuinely protected by **independent access-control and backup boundaries**. A secret manager, KMS, or HSM are suitable management options depending on architecture. Use unique salts and a password KDF like Argon2id as the foundation, combine the pepper via an evaluated mechanism, and never store any unpeppered verifier that could be used to guess passwords from the DB. At the same time, prepare versioning, rotation, key-loss/compromise procedures, rate limits on secret service calls, and full protection of the login flow.

## References

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — salts, peppers, password hashing, pre/post-KDF strategies, and work factor management.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — secret lifecycle, access permissions, rotation, auditing, and service management.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — login flow defenses and authentication requirements.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — Argon2id algorithmic foundation and parameters.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — guidance on passwords and verifiers.
