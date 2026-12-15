# Stolen Backups: Threat Model for Hashed Passwords

A system may enforce login over HTTPS, limit failed attempts, and store passwords only as hashes, yet still suffer a severe incident when a **database backup is stolen**. Backups typically reside outside the application server, are retained longer than active data, and can pass through many service accounts, storage repositories, operational systems, or test environments.

When a backup containing the users table falls into an attacker's hands, they can take the data to their own machine and **guess passwords offline**. They do not need to send requests to the login API, so rate limiting, account lockouts after repeated failures, and website CAPTCHAs do not stop this guessing step. Therefore, the "stolen backup" scenario must be addressed simultaneously at two layers: **protecting the backup pipeline** and **limiting damage even if backup contents are exposed**.

This lesson builds the threat model, analyzes what attackers can genuinely do, compares the protective strength of Argon2id, scrypt, bcrypt, and PBKDF2, and walks through evaluating preventive measures and incident response.

## 1. Identifying Assets and Trust Boundaries

Suppose a web service consists of the following components:

- **Login application:** receives user-entered passwords, verifies them using a password hashing algorithm, and manages sessions.
- **Primary database:** stores account identifiers, password hash strings, contact information, and authentication status.
- **Backup process:** periodically creates snapshots or dumps and transfers them to a storage repository.
- **Backup store:** may be object storage, disk volumes, external storage systems, or cross-region replicas.
- **Key/secret management service:** manages backup decryption keys and, if used, a *pepper* secret supporting hash protection.
- **Personnel and automated accounts:** authorized to create, read, restore, delete, or verify backups.

### Which Assets Are Valuable to an Attacker?

| Asset in or related to a backup | How can an attacker exploit it? | Primary protection |
| --- | --- | --- |
| Password hash strings, salts, and cost parameters | Test candidate passwords offline, then use guessed passwords to take over accounts | Dedicated password hashing, per-record salts, sufficiently high cost, MFA, and monitoring |
| Email, username, phone number | Target identification, targeted phishing, correlating identities with other breaches | Data minimization, least-privilege permissions, backup encryption |
| Login tokens, refresh tokens, API keys, or private keys (if backed up) | May allow direct access without guessing passwords | Avoid storing unnecessary secrets in backups; manage and revoke secrets separately |
| Backup encryption keys or pepper (if backed up together) | Defeats one or more intended protective layers | Separate trust domains; keep keys in KMS/HSM or independently controlled secret stores |
| Historical backups | Contain hashes with older algorithms/costs or data deleted from the primary system | Lifecycle and retention management, algorithm updates, access controls across all versions |

A critical trust boundary runs **from the primary database to the backup system**. Application server access policies do not automatically protect an exported dump file. An account authorized solely to perform backups should not necessarily have permission to read full contents in plaintext; an operations account restoring data does not automatically need encryption key management rights either.

## 2. Building the Threat Model

### Scenario Assumptions

In the primary scenario, an attacker obtains **a readable backup** of the accounts table. They do not necessarily control the running server, lack internal API access, and do not know original passwords. However, they can copy the file, use their own hardware, run guessing programs over extended periods, and cross-reference results with other leaked datasets.

The "readable contents" condition is critical. If the backup file is properly encrypted and the attacker **lacks decryption access**, they do not yet have hash data to guess against. Conversely, if a service account with both download and decryption permissions is compromised, or the decryption key sits inside the same backup package, encryption may no longer help.

```mermaid
flowchart LR
    A[Login application] --> B[(Primary DB)]
    B --> C[Backup process]
    C --> D[(Backup store)]
    K[Independent key management] -. Controlled decryption access .-> C
    D -. Unauthorized copy .-> E[Attacker system]
    E --> F[Offline password guessing]
    F --> G{Guessed correctly?}
    G -->|Yes| H[Attempt login or reuse password]
    G -->|Not yet| I[Continue testing other candidates]
```

Distinguish the adversary's **objectives**, **capabilities**, and **limits**:

| Model element | Assumption to verify |
| --- | --- |
| Objective | Account takeover, personal data collection, or privilege acquisition via reused passwords |
| Entry vector | Misconfigured object storage, overly broad IAM permissions, compromised backup account, misdirected dump file, compromised operator workstation |
| Capabilities once holding backup | Read file, extract hashes, run offline guessing, select targets, and pivot to online attacks |
| What attacker **does not automatically have** | Plaintext passwords, independently stored pepper, isolated decryption keys, active login sessions |
| Factors increasing impact | Fast or unsalted hashes, weak passwords, old backups, lack of MFA, password reuse |
| Factors reducing impact | Encrypted backups with isolated keys; properly costed Argon2id/scrypt; strong passwords; independent pepper; MFA |

This model primarily examines **confidentiality leaks (information disclosure)**. If the adversary can also tamper with a backup and cause the system to restore from it, **integrity** and **recoverability** issues arise as well; independent signature/integrity checks and restore procedures are required. Do not infer modification rights or server access merely from knowing a backup was copied.

## 3. Attack Chain After a Backup Is Exposed

A typical attack can unfold across these stages:

1. **Backup access.** The adversary finds an object in a public bucket, compromises an account permitted to download backups, or retrieves a file from an operator's machine.
2. **Data readability.** The adversary inspects the format; if the backup is encrypted without decryption keys, they cannot read the users table yet. If readable, they extract hash records and identifying fields.
3. **Hash classification.** They identify which algorithm each record uses, how salts are formatted, and whether cost parameters are strong or weak. A single backup may mix new hashes and very old ones.
4. **Offline guessing.** The adversary tests common passwords, predictable variations, and datasets from other breaches; each candidate is checked using the exact algorithm and parameters of the target record.
5. **Exploitation.** If a password is guessed, they can try logging into the service or other services where users reuse passwords. At that stage, online login controls and MFA become the additional barriers.

### Why Doesn't Rate Limiting Solve Stage 4?

During normal login, the server controls how often the verify function runs:

```text
Candidate password -> HTTPS -> Login API -> verify -> accept/reject
                                 ^ rate limiting, anomaly monitoring
```

After a backup is stolen, the path is completely different:

```text
Exposed backup -> hash + salt + parameters -> adversary device
                                           -> test many candidates locally
                         (no API calls for the app to block)
```

Guessing speed depends on hardware, algorithm, configured cost, and candidate list—not on how many login attempts the website allows. **No hash algorithm guarantees a weak password cannot be guessed.** The purpose of password hashing is to raise the cost per attempt and shrink large-scale guessing feasibility.

### How Does a Salt Help When the Entire Hash Table Is Exposed?

A salt is a random value generated uniquely for each password record, usually stored alongside the hash. If two users pick the same password but have different salts, their hash outputs differ. This prevents an adversary from applying one precomputed hash table across all accounts and reduces computation sharing across records with distinct salts.

**Salts are not treated as secret.** In a stolen-backup scenario, assume the adversary knows the salt. A common mistake is believing adding a salt to SHA-256 is enough: salt stops computation reuse, yet SHA-256 remains far too fast for password storage. Dedicated password hashing algorithms are the mechanism that raises guessing cost.

## 4. Evaluating Hash Algorithm Protection

When a backup contains multiple generations of hashes, guessing difficulty can vary dramatically across account groups:

| How password is stored in backup | When adversary reads the record | Assessment |
| --- | --- | --- |
| Plaintext password | Password known immediately, no guessing needed | Very high risk; never store this way |
| Decryptable encrypted password, key exposed with backup | Plaintext can be recovered | Unsuitable when the goal is only password verification |
| `SHA256(password)` | Very fast guessing, identical hashes for identical passwords | Unsuitable for storing passwords |
| `SHA256(salt || password)` | Hinders precomputed tables but still computes very fast | Insufficient for password hashing |
| **PBKDF2** with salt and adequate iterations | More CPU computations per attempt | Can fit compatibility or deployment requirements; cost must be tuned |
| **bcrypt** with salt and appropriate `cost` | Scales CPU work via `cost` | Widely used; must properly handle the common 72-byte input limit |
| **scrypt** with salt and appropriate parameters | Consumes both time and memory | Limits some advantages of large-scale parallel guessing |
| **Argon2id** with salt and appropriate parameters | Tunable memory, time, and parallelism | Usually the preferred choice for new systems when well supported by libraries |

Argon2id and scrypt are called **memory-hard** designs: computing a hash once requires significant memory per configured parameters. This makes scaling guesses on GPUs/ASICs more resource-expensive than with fast hash functions. Bcrypt and PBKDF2 still have practical uses, provided their memory-cost limits and scaling behavior on adversary hardware are understood.

There is no single cost value safely applicable to every system. Administrators must measure verification latency, concurrent RAM usage, API load capacity, and denial-of-service risk when raising cost. For Argon2id, primary parameters typically include **memory**, **iterations/passes**, and **parallelism**; for bcrypt, `cost`; for PBKDF2, **iteration count**; for scrypt, parameters tied to CPU/memory cost and parallelism.

A well-formatted hash string usually embeds enough algorithm, salt, and parameter metadata for a library to re-verify passwords later. Illustrative example of **structure**, not a verifiable hash:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt>$<derived-hash>
```

Because parameters sit inside the record, an adversary can tell which accounts use weak configurations; therefore **do not rely on hiding algorithm names or parameters** to protect data.

## 5. Protecting Backups Before an Incident Occurs

Prevention relies on multiple independent layers; failure of one layer should not eliminate all protection.

### Layer 1: Reduce the Likelihood of Backup Acquisition

- **Inventory data paths:** know which backups are created, by what jobs, where stored, who can read them, and when they are deleted. Include manual dumps, snapshots, cross-region replicas, and copies in test environments.
- **Least privilege:** separate permissions to create backups, read backups, delete backups, and decrypt backups. Task accounts should hold only genuinely required permissions.
- **Never expose storage publicly:** disable anonymous/public access, control cross-organization sharing and pre-signed download URLs.
- **Protect operational identities:** enforce MFA on privileged accounts where supported, use short-lived credentials, minimize long-lived access keys, and monitor IAM changes.
- **Periodic configuration checks:** verify bucket policies, per-version permissions, and older replicas; govern data copied for restore testing as well.
- **Logging and alerting:** monitor bulk reads/downloads, access from unusual locations or identities, and key-management permission changes. Store logs in a separate trust domain with retention sufficient for investigation.

### Layer 2: Encrypt Backups and Separate Keys

Backups containing recoverable data must be **encrypted with strict key management**. Backup encryption and password hashing complement each other:

- **Backup encryption** can prevent an adversary from viewing data when they only hold the encrypted file and **lack decryption capability**.
- **Password hashing** raises password-guessing cost when an adversary can read the hash table, such as when decryption keys are also compromised.

Do not place decryption keys or secret exports inside the same backup bundle. With storage-provider-side encryption, evaluate decryption-call permissions too: an account may download decrypted contents if permissions on both storage and KMS are overly broad. Test with an identity holding object-read permission without decryption permission to confirm the actual boundary.

### Layer 3: Reduce the Value of Data Inside Backups

Backups must contain enough data for recovery, yet should not inadvertently capture plaintext passwords from logs, HTTP payloads, memory dumps, unnecessary session tokens, or config files holding private keys. Secrets required for recovery need separate encryption, key management, revocation, and recovery procedures.

Establish reasonable retention policies and control older versions too. Very old backups may still hold SHA-256 hashes, low-cost bcrypt hashes, or deleted accounts; changing the algorithm in the primary DB **does not retroactively alter existing backup files**. On the other hand, backup deletion must also align with recovery, retention, and investigation requirements; never delete evidence related to an active incident.

### Layer 4: Make Password Guessing Harder from Exposed Data

Use a maintained password hashing library, generate unique random salts per password, tune cost based on real load, and **upgrade hashes upon valid login** when older parameters/algorithms no longer meet policy. Encourage long, unpredictable passwords, block already-exposed passwords, and add MFA for critical accounts.

An independent, protected **pepper** can add another defensive layer: this is a system-wide secret not stored in DB backups. It must live in KMS/HSM or a secret store with separated access rights. Do not treat a pepper as a replacement for salts, password hashing algorithms, or cost parameters. Pepper rotation flows must be designed up front, because changing the secret typically requires users to re-enter or reset passwords to generate new verification records.

## 6. Assessing Different Leak Scenarios

Not every "backup stolen" alert means passwords are exposed to the same degree.

| Scenario | What can the adversary do immediately? | Priority response direction |
| --- | --- | --- |
| **A.** Obtained only encrypted backup file; keys and decryption permissions remain safe | Cannot read hashes yet; risk remains if encryption or keys are compromised later | Verify encryption mechanism, KMS permissions, access logs, data scope, and key status |
| **B.** Read DB with per-record salted, well-costed Argon2id/scrypt hashes | Run offline guessing, though each candidate is more resource-intensive | Scope accounts, assess hash/password strength, monitor ongoing attacks, consider risk-based resets |
| **C.** Read DB with fast hashes or plaintext passwords | Recover many weak passwords very fast, or know passwords immediately | Prioritize forced password resets, revoke related sessions/tokens, migrate to proper password hashing |
| **D.** Read both hashes and pepper/decryption keys | Additional secret layer is no longer independent, or encrypted data can be decrypted | Revoke/rotate exposed secrets, handle affected passwords and sessions, fix access boundaries |
| **E.** Read backup containing refresh tokens, API keys, or signing keys | Certain secrets can be used directly without guessing passwords | Revoke and rotate those secrets immediately per scope; inspect related accounts and sessions |

Scenarios can occur **simultaneously**. For example, an exposed backup might hold very strong hashes alongside a config file containing an active API key. Never evaluate an incident solely by the password hash algorithm.

## 7. Practice: Building a Risk Inventory for a Backup

Suppose a learner management service has a daily backup containing the following elements:

```yaml
# Hypothetical example for analysis, not a deployment config
backup_id: users-snapshot-2026-11-01
contents:
  - table: users
    fields: [id, email, password_hash, mfa_enabled]
  - table: sessions
    fields: [user_id, refresh_token]
  - file: old-application-config
    fields: [database_url, third_party_api_key]
storage:
  location: object-storage
  encryption: enabled
  access_pattern: backup-job-and-operators
retention_days: 90
```

**Step 1 — Define what needs proof.** Do not stop at `encryption: enabled`. Answer who can download objects, who can decrypt, whether permissions are separated, and whether decrypted backups have ever been copied to other machines.

**Step 2 — Classify data.** `password_hash` enables offline guessing if exposed; `email` aids targeting; `refresh_token` and `third_party_api_key` are secrets that may require immediate revocation. Legacy config files are frequently overlooked in backup protection policies.

**Step 3 — Check hash strength.** Sample **hash metadata** (algorithm, parameters, format, and salt uniqueness) through an approved access channel; do not export or attempt to guess real passwords. Group records by version, assessing outdated algorithms, invalid hashes, or overly low costs.

**Step 4 — Define time scope.** A Nov 01 backup captures accounts, passwords, and tokens as of that date. Users changing passwords on Nov 10 may invalidate old passwords on this service, yet that does not ensure old passwords aren't reused elsewhere. Check token/key validity by type.

**Step 5 — Propose controls.** Separate read and decryption rights; remove unnecessary tokens/secrets from backups; adjust lifecycle; add anomalous download alerts; execute a hash upgrade plan and incident response policy.

### Survey Findings Table

| Verification question | Evidence to find | If not met |
| --- | --- | --- |
| Can the backup be downloaded by accounts outside the recovery scope? | IAM policies, permission test using a restricted account | Narrow permissions and remove excess access paths |
| Can someone authorized to read encrypted files also decrypt them? | KMS policies, role separation, access test results | Separate decryption rights, review key policies |
| Does the backup contain still-valid tokens or keys? | Schema/file inventory, token lifetime policies | Exclude secrets from backup where possible; prepare revocation plan |
| Does every record use a unique salt and proper KDF? | Hash metadata and hash generation policy | Plan upgrades and handle legacy-hash accounts |
| Is there visibility into who read or exported backups? | Object read logs, KMS audit logs, backup job logs | Enable auditing and anomaly alerts with appropriate access controls |
| Can expired backups be verified as properly purged? | Retention policies, versioning/lifecycle rules, and audit checks | Fix lifecycle policies across all managed copies |

## 8. Responding When Backup Theft Is Suspected

Response must be grounded in the **data genuinely at risk of exposure** and the confidence level of evidence, while preserving investigative artifacts.

### Phase 1 — Detection, Containment, and Evidence Preservation

1. Record the alert timestamp, backup name, storage location, accessing account, and reason exposure is suspected.
2. Block unauthorized access paths: fix bucket/IAM permissions, revoke compromised credentials, disable abused share links or jobs.
3. Preserve object read/download logs, KMS logs, permission change history, and required evidentiary copies in controlled storage.
4. Avoid concluding "no downloads occurred" simply because logs weren't found; many systems fail to capture full data-access logs unless proper auditing was enabled beforehand.

### Phase 2 — Verify Scope and Urgency

Determine whether accessed files were encrypted, whether keys were exposed, whether compromised identities could decrypt them, which date's snapshot was involved, and what types of secrets were included. For the users table, count accounts by **hash algorithm, version, and cost parameters**, check for any plaintext passwords, and evaluate high-privilege account groups.

Distinguish three statements:

- **"An unauthorized identity had read access to backups"**: risk of exposure; investigate access and download capability.
- **"Backup exfiltration has been confirmed"**: evidence of file exposure; readability still depends on encryption and decryption access.
- **"Some passwords have been guessed or used to log in"**: evidence of credential exploitation; handle affected accounts, sessions, and login behavior.

Never replace analysis with speculation; explicitly record the confidence level of each conclusion.

### Phase 3 — Revoke Access and Mitigate Harm

- Rotate **API keys, tokens, private keys, and actually exposed secrets** per each system's workflow; revoke affected tokens/sessions, prioritizing privileged accounts.
- If plaintext passwords or weak hashes may have been exposed, enforce a **mandatory password reset** policy proportional to incident severity. Reset tokens must be short-lived, single-use, and delivered via secure channels.
- For salted slow hashes with adequate cost, still assess weak-password risk, reuse, and how long the adversary held the file. Base decisions on mass forced resets on scope, legal guidance, and investigation status.
- Increase monitoring for anomalous logins, credential stuffing, and activity on high-risk accounts; strengthen MFA where appropriate.
- If a **pepper** was exposed, prepare a secret-rotation process and regenerate verification records when user passwords are available. Never assume rotating the pepper alone instantly re-protects old hashes.

**Technical limit to remember:** without knowing original passwords, the system cannot turn all stored weak hashes into strong Argon2id hashes simply by changing configuration parameters. You can verify passwords and rehash on valid login, or require users to reset passwords. Simply running `Argon2id(old_hash)` without an explicit migration and verification design is not equivalent to rehashing the original password, and can leave behind risks from the legacy hash layer.

### Phase 4 — Long-Term Remediation

Review backup access permissions, isolate key management, control config/secret files, fix logging config, retention, historical copies, and restore procedures. Test recovery using a restricted-privilege identity and document lessons learned to update the threat model. Fulfill incident notification obligations under organizational policy and applicable regulations.

## 9. Mistakes That Often Worsen Incidents

| Incorrect claim or action | Actual problem | Accurate understanding |
| --- | --- | --- |
| "The backup only had hashes, so no passwords were leaked." | Stolen hashes enable offline guessing. | Evaluate algorithm, salt, cost, and password strength. |
| "HTTPS and rate limiting are on, so backups are safe." | Those protect transit/login flows, not downloaded files. | Independently secure pipeline, access rights, keys, and backup contents. |
| "Backups are encrypted, so anyone downloading them is fine." | Read and decryption permissions may overlap; keys can leak. | Prove separation between file-read and decryption permissions. |
| "Salts are secret; attackers don't know them." | Salts usually sit right inside the hash string. | Assume salts are exposed; use slow KDFs and sensible parameters. |
| "Migrating the primary DB to Argon2id makes all old backups safe." | Old backups still hold hashes with historical algorithms/configs. | Manage backup lifecycle and plan password upgrades. |
| "Rotating backup keys makes previously stolen files unreadable." | If the adversary already holds plaintext or old keys, rotating current keys does not claw back prior data. | Limit damage, handle exposed secrets/passwords, and audit access history. |
| "No access logs appear, so exfiltration definitely didn't happen." | Auditing may have been off or lacked sufficient granularity. | State confidence levels, evidence gaps, and investigation scope. |
| "Immediately delete all backup files to eliminate risk." | Can destroy recovery capability and forensic evidence. | Isolate, preserve evidence, and handle retention per procedure. |

## 10. Self-Assessment Scenarios

### Scenario 1 — Backup with Strong Hashes

A backup containing 80,000 accounts is downloaded via a compromised operations account. Every account has an Argon2id hash with per-record salt, using parameters benchmarked on current infrastructure. No tokens or decryption keys are in the file; some users may have weak passwords.

**Question:** Can you declare zero risk solely because Argon2id was used?

**Suggested answer:** No. The adversary can still run offline guessing, especially against common passwords. You must revoke access, investigate exfiltration, scope accounts, evaluate appropriate reset policies, increase monitoring, and enforce MFA protection. Argon2id slows guessing rather than proving no password will be guessed.

### Scenario 2 — Encrypted Backup with Broad KMS Permissions

A backup object is encrypted. The compromised account holds `GetObject` permission and KMS decrypt permission on the exact key used for that object. An administrator concludes "encryption is enabled, so hashes cannot be read."

**Question:** Which part of that conclusion does not hold up?

**Suggested answer:** Because the account has both object-read and decryption rights, it can receive decrypted contents; check the actual encryption mechanism and logs to confirm. Permissions must be revoked, access scope investigated, and KMS permissions separated from identities that do not need to decrypt.

### Scenario 3 — Old Backup Containing SHA-256

The application currently uses Argon2id, but a snapshot from six months ago has 20,000 accounts stored with unsalted `SHA256(password)`; many users have changed their passwords since then.

**Question:** Has switching algorithms today fully resolved the stolen snapshot?

**Suggested answer:** Not yet. The adversary can still guess old hashes; changed passwords may no longer log into this service, yet still retain value on other services if reused. Identify accounts affected as of the snapshot date, apply appropriate protective measures, and address remaining legacy backups.

### Scenario 4 — Pepper Stored Alongside Backups

The engineering team uses a pepper to strengthen hash protection, but the backup archive also contains the environment configuration with the exact pepper value.

**Question:** Does the pepper still provide an independent trust boundary?

**Suggested answer:** No. The adversary obtains both hashes and the supplemental secret. Move the pepper to an independent secret manager, restrict access, plan rotation, and regenerate verification records via an appropriate workflow.

## 11. Takeaways for System Design

The "stolen backup" threat model forces designers to look beyond the login screen. **Backup encryption and access control** reduce the chance an adversary obtains readable data; **Argon2id, scrypt, bcrypt, or PBKDF2 with per-record salts and proper cost** make password guessing harder if hashes are exposed; **MFA, session management, and response procedures** reduce impact when passwords are guessed or other backup secrets are exploited. These defenses address different points along the same attack chain and must be designed, tested, and maintained across the entire lifecycle of both primary data and backups.
