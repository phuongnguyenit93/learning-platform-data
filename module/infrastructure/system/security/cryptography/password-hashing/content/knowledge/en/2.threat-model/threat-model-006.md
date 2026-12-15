# Insiders with Data Read Access

In a real-world system, the people who can read account data are not limited to end users or external attackers on the Internet. Database administrators, operations engineers, developers granted incident-support access, analysts, data-processing partners, and service accounts can all access parts of stored information. If one of these actors abuses their privileges, has their account compromised, or accidentally leaks a data export, does the password storage design still protect users?

That is the question posed by the **"Insiders with Data Read Access"** threat model in the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. The module scope covers storing and verifying passwords securely against offline guessing, distinguishing password hashing from regular encryption, choosing Argon2id/bcrypt/scrypt/PBKDF2, managing salts, compute cost, hash upgrades, and protecting the login flow. In this lesson, we examine specifically **legitimately granted read access that may be misused**, and how to design systems so that reading the accounts table does not mean reading passwords.

## 1. Defining Insiders and the Permissions They Actually Hold

An *insider* in a threat model is not necessarily a malicious employee. It is any actor already inside an organizational trust boundary: employees, contractors, support staff, automated systems, or anyone who has compromised an internal actor's credentials. You must describe **access capabilities**, without speculating on motives or treating all staff as attackers.

Consider a hypothetical application with one million accounts and a `users` table serving logins. An operations account is granted `SELECT` access to investigate a data-sync incident. This account can read the `password_hash` column along with account fields, but has no `UPDATE` privilege, cannot log into application servers, and cannot access the secret store. This serves as the **baseline** for our lesson scenario.

| Assumption | Insider scope in baseline scenario | Consequence to analyze |
| --- | --- | --- |
| Reading account data | Can read `users`, an export, or a backup containing verifiers | Can copy hashes, salts, and hash parameters for offline guessing |
| Writing account data | **Cannot** modify passwords, hashes, or admin flags | Cannot set new passwords or grant privileges to themselves using current DB access alone |
| Application server access | **Cannot** read process memory, modify code, or read environment variables | Cannot directly observe passwords while users log in |
| Secret store / KMS / HSM access | **Cannot** retrieve pepper or other keys | An isolated pepper can provide an additional defensive layer |
| Calling public login API | Can do so like any other user | Still subject to online controls such as rate limiting and MFA |

When evaluating a real system, verify each permission rather than assuming the table above holds. A DBA account may have broader rights than `SELECT`; operations staff may read logs containing tokens; backups may include application config; a support role may trigger password resets. **The broader the permissions, the more the conclusions about each defensive layer change.**

### Assets to Protect

The primary asset is **raw passwords** and the ability to authenticate as users. Related assets include stored password verifiers (hashes, salts, parameters), recovery codes, password reset tokens, login sessions, backups, logs, and operational secrets like a pepper. The goal is not just keeping the `password_hash` column secret, but **preventing a copy of data from turning into bulk login access**.

## 2. Data Flow Diagram and Trust Boundaries

```mermaid
flowchart TB
    U[User] -->|Password over TLS| API[Authentication application]
    API -->|Hash and verify with dedicated library| AUTH[Password hasher]
    AUTH -->|Store or read verifier| DB[(Accounts database)]
    DB -->|Back up per policy| BACKUP[(Backup store)]
    API -->|Events stripped of sensitive data| LOG[(Logging system)]
    SEC[(Separately permissioned secret store)] -.->|Pepper if used| AUTH
    INS[Insider with read access] -->|SELECT or data export| DB
    INS -.->|May be granted separately| BACKUP
```

The diagram distinguishes **verification data** in the DB from **just-entered passwords** in the authentication flow. The server must temporarily receive and process the password to verify it; the application never needs to store that password in a readable form. `password_hash`, salt, and parameters can reside in the DB record. If a pepper is used, that secret must be protected by a separate permission boundary, never included in the same data copy an insider can read.

Points to consider when the adversary is **inside** the network perimeter:

- DB read access is not the same as memory read access, yet it can suffice for **offline password guessing** if verifiers are present.
- Internal connections or disk encryption do not hide decrypted data from a user authorized to run `SELECT`.
- Backups, support dumps, and analytics warehouses can multiply the number of copies holding the same asset, often with different access permissions than the production DB.
- Logs and monitoring systems can accidentally contain plaintext passwords or tokens if the app logs full request bodies, headers, or error payloads.
- An insider may only view part of the data; scoping permissions by task, column, and dataset limits the number of affected accounts.

## 3. Attack Path When an Insider Only Has DB Read Access

Consider a hypothetical sequence of events. This sequence describes the **consequence of abusing legitimate read access**, requiring neither a SQL injection flaw nor a login screen bypass.

1. **Access:** a support account holds read access to the users table, granted to handle an operational request.
2. **Collection:** the holder of that account obtains an export containing identifiers, password verifiers, and corresponding parameters. Once data is copied to another device, the application's online controls no longer govern that copy.
3. **Offline analysis:** the holder of the copy selects common passwords or high-probability candidates, recomputes password hashes using the algorithm, salt, and parameters recorded in the verifier, and compares results.
4. **Exploitation:** any guessed passwords can be tried on the application or on other services if users reuse passwords. MFA and login monitoring can impede account takeover, but cannot undo the fact that the original password was guessed.

```mermaid
flowchart TD
    A[Insider reads account records] --> B{How is password data stored?}
    B -->|Plaintext or reversible encryption with key| C[Original password can be obtained]
    B -->|Fast unsalted hash| D[Low-cost offline guessing]
    B -->|Salted password hash with proper cost| E[Guessing still possible but more resource-intensive]
    E --> F{Password guessed?}
    F -->|No| G[Secret not compromised by that guess]
    F -->|Yes| H[Risk of password use across services]
    C --> H
    D --> F
```

Crucial distinction: a system that only limits **login attempts against an API** cannot limit how many hashes are computed on the machine of someone holding a copy. Once data is copied, defenders cannot force an attacker to slow down offline guessing. Storage controls must make every guess expensive from the start.

### If the DB Stores Plaintext or Decryptable Passwords

With a column `password = "example-password"`, `SELECT` alone suffices to read passwords. If the app encrypts passwords with a symmetric key, DB exposure alone might not allow decryption if the key is protected separately; however, an actor who can read both the data and the key can decrypt in bulk. **Password verification does not require recovering the original password**, so two-way encryption creates unnecessary attack surface.

### If the DB Stores Direct SHA-256

A value like `SHA-256(password)` cannot be directly decrypted, yet it is a fast hash function. An insider can test many candidates at low cost; without a salt, accounts with the same password produce identical hashes and are vulnerable to precomputed lookup sets. **A one-way hash is not automatically a suitable password storage hash.**

### If the DB Stores Dedicated Password Hashes

When an application uses Argon2id, scrypt, bcrypt, or PBKDF2 with per-record salts and adequate cost, an insider can still copy verifiers and attempt offline guessing. However, each attempt must go through a time- and/or memory-intensive computation. Per-record salts give accounts with identical passwords different verifiers and curb reusing one guess across many accounts. **This defense reduces attack efficiency; it does not guarantee weak passwords won't be guessed.**

## 4. How Should Verifiers Be Stored to Limit Damage?

The example below shows **structure**, not valid authentication hashes. Anything between `<...>` is an illustrative placeholder only:

```text
users
  id: 42
  email: user42@example.test
  password_hash: "$argon2id$v=19$m=<memory>,t=<iterations>,p=<parallelism>$<salt>$<hash>"

secrets-service (if pepper is deployed)
  password_pepper: <secret stored outside DB, separately scoped permissions>
```

Properties to check:

| Component | Must it be kept secret from DB readers? | Purpose and limitations |
| --- | --- | --- |
| **Per-hash unique random salt** | No | Prevents matching hashes across accounts and blocks precomputed/lookup tables; does not replace work factor |
| **Algorithm, version, and cost parameters** | No | Enables verification, management, and configuration upgrades; not a secret for "security through obscurity" |
| **Password hash value** | Should restrict read access | It is the verifier; if exposed it enables offline guessing, so it must resist guessing by design |
| **Pepper** (optional) | **Yes** | Additional protective secret, must stay outside DB with separate permissions; loses added value if exposed with DB |
| **Original password** | Must not be stored long-term | Processed only transiently during registration/authentication; strictly avoid storing in DB, backups, or logs |

On algorithm choice: **Argon2id** is generally preferred for new systems when infrastructure and libraries support it; it lets you tune memory and time cost. **scrypt** is another memory-hard option. **bcrypt** has wide deployment history, though you must mind its input limit—commonly 72 bytes—and verify how the library handles long passwords and cost config. **PBKDF2** primarily raises compute cost via iteration counts and may be required in environments mandating specific algorithms/implementations. Parameter guidance varies over time, resources, and compliance context; consult current documentation and benchmark before production deployment.

For any algorithm, a reputable library should handle salt generation, verifier encoding, verification, and detecting hashes needing upgrades. Never invent custom concatenation schemes, nor treat Base64 or self-written multiple rounds of SHA-256 as a valid password hashing solution.

**Pepper** requires careful engineering. It may be applied via a vetted mechanism, such as an HMAC step using a secret key protected separately under the system's architecture. Account for how to rotate/revoke the pepper and the login impact if the key is lost or exposed. If an insider can also read the pepper from environment variables, config files, backups, or the secret manager, the benefit of separation is negated. A pepper **does not** replace salts or work factors, and should not be assumed to exist natively in every library.

## 5. Layer-by-Layer Risk Controls

Password hashing addresses **the password value when a verifier is read without authorization**. The insider threat model also needs layers that reduce the likelihood of reading, copying, spreading, and misusing data.

### Layer 1 — Permissions and Data Minimization

- Apply **least privilege**: the login service needs appropriate read/write access to verifiers; customer support or business analytics tools should not see the `password_hash` column by default.
- Separate roles for metrics reading, DB administration, system operations, and secret management. Avoid letting a single account export verifiers, read the pepper store, and perform password resets.
- Restrict **columns, rows, and time windows** to job requirements; prefer views or support APIs returning only necessary fields, excluding authentication columns.
- Use time-bound emergency (*break-glass*) access with justification, approval, and clear audit logging where appropriate for the organization.
- Govern permissions on backups, DB snapshots, and test environments as strictly as production data; minimize the number of copies and restrict unnecessary exports.

Separating authentication data from analytics data is a practical, effective control: many teams need to know how many users logged in or account status, yet **do not need** the verifier column to do so.

### Layer 2 — Offline Guessing Resistance on Exposed Records

- Store using dedicated password hashing with a **unique random salt** per hash; record parameters/version for accurate verification and future migration.
- Benchmark runtime and memory consumption per hash on real servers; choose a cost high enough within registration, login, password-change, and denial-of-service limits.
- Establish a **rehash-after-successful-verification** process when older algorithms or parameters no longer meet policy. If an account has been inactive for a long time, consider a planned password reset rather than leaving weak settings indefinitely.
- If using a pepper, place it behind a separate permission boundary, manage key lifecycle, and clearly evaluate who could obtain the pepper in each incident scenario.

### Layer 3 — Restricting Access to Copies and Auxiliary Systems

- Strip raw passwords, password reset tokens, login sessions, and secrets from request logs, telemetry, tracebacks, alerts, and support exports.
- Protect backups with separate access permissions, download/copy restrictions, encryption at rest, and expiration deletion policies.
- Use encryption in transit and encryption at rest as supporting layers. Remember that **disk encryption or TDE does not hide data from someone authorized to query through the DB**.
- Monitor bulk data exports, anomalous queries, off-hours access, or access from unfamiliar sources; send audit logs to a tamper-resistant/append-restricted store.

### Layer 4 — Protecting Against Account Takeover If a Password Is Guessed

- Enforce MFA or stronger authentication mechanisms for appropriate accounts; consider phishing-resistant methods when higher assurance is required.
- Apply rate limiting and anomalous login monitoring to stop **online** password guessing and detect takeover indicators.
- Return login error messages that do not reveal account existence; design password reset flows with random, short-lived, single-use tokens stored safely.
- Manage sessions and devices and notify on unusual activity. If passwords were exposed, evaluate revoking active sessions according to scope and response policy.

None of the layers above fully replaces the others. For instance, MFA can block login with a guessed password, but does not make offline hash guessing more expensive. Likewise, Argon2id does not stop a support role with administrative rights from resetting someone else's password through a flawed business workflow.

## 6. Analyzing Three Privilege-Escalation Cases

**Case A — Insider only has read access to `users.password_hash`.** This is the baseline scenario. The primary capability is taking verifiers for offline guessing. Password hashing with per-record salts and proper cost acts directly; least privilege, export limits, and auditing reduce extraction likelihood. If a pepper exists outside the insider's permissions, it adds another hurdle depending on implementation.

**Case B — Insider reads both the DB and application logs.** If logs contain raw passwords or reset tokens, the actor may not need to guess hashes at all. Priority is stripping sensitive data from logging pipelines and locking down log read permissions. Merely raising Argon2id's work factor does not close this leak path.

**Case C — Insider has access to the application runtime or secret store.** The actor can retrieve the pepper, alter authentication code, capture passwords as users log in, or manipulate recovery flows. The threat model here differs from DB-read-only, requiring deployment access controls, change management, secret management, runtime isolation, approval for sensitive changes, and monitoring. Hashes remain an important defense, yet **cannot guarantee protection against an actor controlling the entire authentication pipeline**.

| Insider capability | Controls with significant effect | Remaining concerns |
| --- | --- | --- |
| Read-only access to accounts table | Properly configured Argon2id/scrypt/bcrypt/PBKDF2, per-record salt, read restrictions, audit | Weak passwords can still be guessed offline; exported copies can persist long-term |
| Reads DB and backup store | Separate backup permissions, export controls, encryption, controlled retention | Spread across multiple copies, legacy data with weak hash configs |
| Reads DB and logs with sensitive data | Stripping/masking sensitive fields, minimal log read permissions | Direct exposure of passwords or tokens despite strong password hashes |
| Reads DB and pepper | Separation of secret-management roles, key access monitoring, rotation plan | Additional protective benefit of pepper may be lost |
| Controls authentication server or reset flow | Deployment permissions, change control, monitoring, runtime and recovery protection | Can bypass assumptions of the DB-read-only model |

### Threat Model Self-Check Example

Suppose the support team wants to export a list of 20,000 accounts to troubleshoot email delivery issues. The proposed export includes `user_id`, `email`, `created_at`, `password_hash`, and `last_login_at`. A sound design answers:

1. Does email support need `password_hash`? **No**. Omit this column from the export view/API.
2. What if an older export already contained verifiers? **Assess access scope, copy storage locations, and offline guessing feasibility**; never assume passwords are safe merely because the data is hashed.
3. What if current hashes are unsalted SHA-256? **Prioritize migrating to a dedicated password hasher**, and evaluate requiring password resets or handling per incident policy, rather than only tightening the login UI.
4. If Argon2id is already in use, can the incident be ignored? **No**. Verify configuration strength, account scope, related read permissions, signs of abuse, and copy retention duration.

## 7. Detecting and Responding to Suspected Read-Access Abuse

Detection and response determine the extent of damage after an insider reads data. Notable signals include queries or exports covering account volumes mismatched to job duties, access to authentication tables from analytics tools, off-shift backup downloads, excessive permission requests, and unusual activity on operational accounts.

A response workflow can follow this sequence:

1. **Contain and preserve evidence:** identify the account, permissions used, tables/columns, time window, access logs, and export path; preserve trustworthy logs per investigation procedures.
2. **Stop ongoing access:** revoke or restrict abused privileges, disable compromised credentials, block backup downloads, and close the corresponding export path.
3. **Assess exposed data:** distinguish plaintext, fast unsalted hashes, salted password hashes, and strong configurations; determine whether peppers, tokens, logs, or related keys were also exposed.
4. **Mitigate account impact:** based on risk, require password resets, revoke sessions, tighten login checks, and notify affected parties per proper procedures; advise changing passwords on other services if reuse is plausible.
5. **Remediate root cause:** enforce lasting permission limits, drop sensitive columns from reports, lock down logs/backups, upgrade the password hasher, and verify unnecessary copies have been purged.

A copy of data already exfiltrated cannot be "recalled." Changing DB permissions after an incident only blocks new reads. If passwords were stored in plaintext beforehand, assume secrets may have been revealed and include password resets in the response plan. For password hashes, urgency depends on algorithm, parameters, password quality, data scope, and real indicators—not just the algorithm name.

## 8. Pre-Deployment Design Review Checklist

| Assessment question | Sign of well-addressed design |
| --- | --- |
| Who can read verifiers in DB, backups, logs, and test environments? | Roles, access justification, and data scope are documented; unnecessary permissions removed |
| If the entire `users` table is copied, are original passwords immediately exposed? | No plaintext or decryptable encrypted passwords stored as the default verification mechanism |
| What kind of hash do verifiers use? | Dedicated password hasher, per-record salts, suitable parameters, and maintained library |
| How was computational cost chosen? | Benchmarked against system load, CPU/memory footprint monitored, upgrade path defined |
| If a pepper is used, who can read it? | Secret sits outside DB, separate permissions, loss/exposure handling plan exists |
| Are sensitive fields present in logs or support exports? | Data minimization in place, log content audited, access and retention restricted |
| Can anomalous bulk reads/exports be detected? | Reliable audit logs, context-aware alerts, and response procedure |
| If a password is guessed, what controls remain? | MFA/additional authentication factors, rate limiting, session monitoring, and secure account recovery |

## 9. Key Takeaways

- **Don't only ask "Can the DB be hacked?"** Ask who has legitimate read access to the DB, which columns they can pull, and where copies of the data end up.
- **Password hashing reduces damage when verifiers are read.** Per-record salts and proper work factors hinder offline guessing; they do not eliminate risk from weak passwords entirely.
- **Permission scoping shrinks exposure surface.** Business support staff rarely need verifiers; restricting access by column, copy, and role limits affected accounts.
- **A pepper only helps when permission boundaries are genuinely separate.** Putting the pepper in the same DB, logs, or backups readable by an insider breaks the security assumption.
- **Do not confuse control layers.** TLS/TDE, MFA, rate limiting, auditing, password hashing, and secret management defend against different attack paths and must work together.
- **Keep the model updated as permissions change.** Someone reading only the DB, someone reading logs as well, and someone controlling the app runtime represent three distinct capability levels with different risks and mitigations.

### References

- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): password storage algorithms, salt, pepper, work factors, and hash upgrades.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): limiting sensitive data in logs, access control, and log protection.
- [NIST SP 800-63B — Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b/): password verifiers, offline guessing resistance requirements, and authentication management.
