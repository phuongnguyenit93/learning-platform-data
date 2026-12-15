# Credential Storage Requirements: Controls and Compliance Evidence for Password Storage

## 1. Why Does Credential Storage Require Evidence?

Password storage is a core security control. If a database is copied, a backup is exposed, or an administrative account is compromised, an attacker can take password verifiers offline and run brute-force guessing attacks. If the system stores plaintext passwords or uses a fast standalone hash like SHA-256, obtaining credentials can lead to account takeovers across multiple services.

An organization must prove three things:

1. **Sound design:** policies and architecture define how credentials, algorithms, salts, peppers, access permissions, and lifecycles are protected.
2. **Proper implementation:** applications, databases, secret managers, backups, and pipelines execute the approved design accurately.
3. **Continuous operation:** testing, monitoring, change management, exception handling, and incident response are performed with verifiable evidence.

The lesson **"Credential Storage Requirements"** belongs to the **Compliance and Evidence** chapter of module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. The module focuses on storing and verifying passwords securely against **offline guessing** risks, while distinguishing password hashing from general encryption. Accordingly, the guidance below prioritizes password verifiers and extends to peppers, reset tokens, API keys, and session secrets when they fall within credential control scope.

> **Principle:** Evidence must prove that a control is operating in the right system, at the right time, and within the right scope. A signed policy does not prove production has deployed it; a configuration screenshot does not prove the control continues operating over time.

### Learning Objectives

After this lesson, you will be able to:

1. Identify which credentials are stored, processed, or transmitted in a system.
2. Translate password storage protection requirements into verifiable control objectives.
3. Prove passwords are processed using an appropriate password KDF, independent salts, and managed parameters.
4. Collect evidence for peppers, secret management, access controls, logging, backups, and retention.
5. Verify algorithms, costs, formats, and rehash flows without exporting real password verifiers.
6. Maintain an evidence register with owners, timestamps, sources, scopes, integrity hashes, and reviewers.
7. Distinguish design evidence, configuration evidence, operational evidence, and testing evidence.
8. Handle exceptions, findings, remediation, and finding closure evidence.
9. Map controls to relevant frameworks without overstating compliance scope.
10. Prepare a reproducible evidence package for auditors or security assessors.

## 2. Credentials and Data Scope Under Control

A credential is information used to authenticate a user, workload, or service. Not all credentials are stored the same way.

| Type | Examples | Storage Protection |
|---|---|---|
| Password | User password | Never store plaintext; store a verifier from a password KDF |
| Password verifier | PHC string, modular crypt string, or equivalent format | Restrict read access; treat as sensitive data vulnerable to offline guessing |
| Salt | Salt bound to verifier | Store alongside verifier; does not need secrecy; must be independent per credential |
| Pepper | Additional secret for password verification | Store separately from verifier database, typically in KMS/HSM/secret manager |
| Password reset token | One-time token for password reset | Store as time-limited hash/token verifier; accept only once |
| MFA seed / recovery code | TOTP seed, recovery codes | Seeds must be encrypted with separately managed keys; recovery codes should store an appropriate verifier/hash |
| API / service key | Secret for machine identity | Avoid plaintext if unnecessary; use secret manager, hashing, or envelope encryption depending on verification capability |
| Session / refresh token | Bearer credential | Enforce expiration; store verifier/hash if lookup and revocation are required |
| Private key | Signing or client key | KMS/HSM or dedicated key protection mechanism |

In this lesson, **password verifiers** are the primary focus. When extending scope to API keys, tokens, or MFA seeds, document their specific protection mechanisms; do not apply password KDFs indiscriminately to every type of secret.

### 2.1. Building a Data Inventory

The inventory must answer:

- Where are credentials created?
- Which components receive plaintext passwords?
- Which components execute KDF and verification?
- Which database/table/collection stores verifiers?
- Do replicas, caches, search indexes, data warehouses, or analytics hold copies?
- Do backups, snapshots, exports, and support bundles contain verifiers?
- Where do peppers/key material reside?
- Who and which workloads hold read/write permissions?
- When an account is deleted or a password is reset, how is old data handled?

Never record password values, verifiers, or peppers in the inventory. Record only data types, locations, owners, classifications, retention rules, and control references.

### 2.2. Data Flow and Trust Boundaries

```mermaid
flowchart LR
    A["Client password"] -->|TLS| B["Auth API"]
    B --> C["Password KDF"]
    C --> D["Verifier + salt + parameters"]
    D --> E[("Credential database")]
    B --> F["Pepper service / KMS"]
    F --> C
    E --> G["Backup / replica"]
    H["Audit / metrics"] -. "Outcome only" .-> I["Monitoring platform"]
    B -. "No password/verifier" .-> H
```

This diagram is an architectural example. Actual systems may vary, yet they must clearly show that plaintext passwords pass only through essential components, where verifiers are stored, and how peppers are separated from the database.

## 3. Control Objectives for Password Storage

Compliance requirements should be written as verifiable objectives rather than vague statements like "passwords are encrypted securely."

| ID | Control Objective | Verification Question |
|---|---|---|
| PS-01 | Plaintext passwords are not persisted | Does any plaintext appear in DBs, logs, caches, backups, or exports? |
| PS-02 | Password verifiers are generated using a suitable password KDF | Are Argon2id, bcrypt, scrypt, or PBKDF2 used per policy? |
| PS-03 | Each verifier has an independent salt | Are salts generated from a CSPRNG and stored alongside verifiers? |
| PS-04 | Work factors are managed | Are costs approved, benchmarked, and bounds-checked? |
| PS-05 | Peppers are separately protected if applied | Is the pepper stored outside the database under an access policy? |
| PS-06 | Verifier formats support algorithm agility | Can algorithm/version/parameters be identified for upgrades? |
| PS-07 | Verification flows fail closed | Can dependency/parser errors be misinterpreted as password matches? |
| PS-08 | Credential access follows least privilege | Can only necessary workloads/roles read verifiers or keys? |
| PS-09 | Credentials are not leaked via telemetry | Do logs, traces, metrics, and crash dumps contain secrets? |
| PS-10 | Backups and recovery protect credentials | Are backups encrypted with access controls, retention, and restore tests? |
| PS-11 | Credential lifecycles are controlled | Do resets, revocations, rotations, deletions, and rehashes have audit trails? |
| PS-12 | Testing and monitoring are performed | Do test results, alerts, reviews, and remediation evidence exist? |

These objectives may be tailored to the risk assessment and system scope. Not every credential type uses the exact same mechanism.

## 4. Password Hashing and Encryption Are Distinct Controls

Password hashing is a one-way transformation designed to verify a password without recovering plaintext. Encryption is a reversible transformation using an appropriate key.

| Mechanism | Can Recover Password? | Used For |
|---|---|---|
| Password KDF | No | Storing password verifiers |
| Fast general-purpose hash | No, but too fast for password storage | Checksums/integrity; never standalone password verifiers |
| Symmetric encryption | Decryptable with key | Secrets needing reuse, e.g., MFA seeds or service credentials |
| Public-key encryption | Decryptable with private key | Exchanging data/secrets per appropriate architecture |

Database or disk encryption provides defense in depth. If an attacker obtains the database while the application can decrypt it, encryption at rest does not replace a password KDF.

### 4.1. Required Evidence

- Design specifying password verifiers are generated using a KDF;
- Code/config explicitly naming the library and algorithm profile;
- Tests confirming valid passwords verify successfully and invalid passwords are rejected;
- Database schemas lacking plaintext password columns;
- Log/trace tests showing neither passwords nor verifiers are recorded;
- Backups/exports included in data inventories and access reviews.

Do not prove password storage with a policy line stating "AES-256 enabled." You must prove passwords are processed via a password KDF before storage.

## 5. Password KDF Algorithm Requirements

Select algorithms based on security policy, deployment platform, operational capability, and threat model.

| KDF | Properties | Evidence to Inspect |
|---|---|---|
| Argon2id | Memory-hard, combines suitable side-channel resistance | Variant, version, memory/time/parallelism, library version |
| bcrypt | Established KDF, adjustable cost, traditional input length limit | Cost, prefix/version, input length semantics, implementation |
| scrypt | Memory-hard, CPU/RAM parameters | N/r/p, memory bound, implementation |
| PBKDF2 | PRF/HMAC-based KDF, widely supported | PRF, iterations, output length, crypto provider |

Prefer Argon2id when platform and policy allow. bcrypt, scrypt, or PBKDF2 may suit compatibility contexts or specific mandates. Algorithm selection must be documented in security standards and risk acceptances.

### 5.1. Do Not Use Fast Hashes as Password Verifiers

Standalone SHA-256, SHA-1, or MD5 are not suitable password KDFs. These algorithms are optimized for speed, allowing attackers to test massive numbers of password candidates given a verifier dump.

Evidence may include:

- Approved cryptographic standard;
- List of permitted packages/libraries;
- Scoped code searches or static analysis;
- Algorithm configuration tests;
- Dependency inventory / SBOM;
- Change reviews whenever algorithms or library versions change.

### 5.2. Work Factors Have No Universal Number

Costs must be tuned to the production environment and active policy. Evidence should record:

- Deployed parameter values;
- Approved policy/standard source;
- Benchmarks on corresponding hardware/runtime;
- Latency p50/p95/p99 and capacity impact;
- Last review date;
- Plan to raise costs as hardware evolves.

Do not use demo benchmark numbers as security baselines. Do not automatically lower costs to handle traffic spikes.

### 5.3. Bounding Parameters Read from Verifiers

Verifiers store algorithms and parameters so they can be verified later. However, if the parser accepts arbitrary costs from the database, a tampered record could cause login to allocate excessive RAM/CPU.

Evidence must show:

- Algorithms/versions are allowlisted;
- Parameters fall within min/max policy bounds;
- Overly long or malformed verifiers are rejected;
- Unsupported formats do not fall back to weak algorithms;
- Parser errors are distinctly classified and monitored;
- KDF concurrency/queues are bounded.

## 6. Salt: Evidence of Independence

A salt is a unique random value per password verifier. Salts are stored alongside verifiers and do not require secrecy.

Controls must prove:

- Salts are generated using a cryptographically secure random generator;
- Each verifier generation uses an independent salt;
- Salts are not reused statically across accounts;
- Salts are stored alongside verifiers or inside a standard format;
- Salts are not treated as peppers;
- Migrations do not inadvertently assign the same salt to multiple credentials.

### 6.1. Appropriate Evidence

- Code/config showing use of a CSPRNG or KDF library automatic salt generation;
- Unit tests verifying distinct salts across repeated hashes of the same password;
- Test vectors verifying verification reads the salt from encoded verifiers;
- Design documents explaining salts are not secrets;
- Code reviews and release commits for enrollment/reset flows.

There is no need to supply production salt lists to auditors. This can be proven via code, synthetic test fixtures, and inventory queries stripped of values.

### 6.2. Salt and Uniqueness Test

```python
def test_same_password_gets_independent_salts(hasher):
    password = "synthetic-password-for-test"
    first = hasher.hash(password)
    second = hasher.hash(password)

    assert parse_verifier(first).salt != parse_verifier(second).salt
    assert hasher.verify(first, password)
    assert hasher.verify(second, password)
```

`parse_verifier` is a hypothetical adapter matching the library's format; real tests must use supported parser/metadata APIs. Never use real passwords or production verifiers in test output.

## 7. Pepper and Key Management

A pepper is an additional secret used during password verification. Unlike a salt, a pepper must be kept secret and stored separately from the verifier database.

If the organization uses a pepper, evidence must prove:

- The pepper is stored in an approved KMS/HSM/secret manager;
- Database backups do not contain the pepper;
- Only required workloads have permission to invoke keys/secrets;
- Key access is audited;
- Versioning and rotation/recovery plans exist;
- The application does not fall back to pepperless verification when KMS fails;
- The pepper never appears in source code, plaintext configs, logs, or crash dumps.

### 7.1. Key Inventory

| Field | Example Content |
|---|---|
| Key / secret reference | `password-pepper-prod-v3` |
| Purpose | Password verifier pepper |
| Owner | Identity platform |
| Storage | Managed KMS/HSM |
| Consumers | Auth service production identity |
| Access model | Least privilege, workload identity |
| Rotation policy | Per key-management standard |
| Recovery | Approved and tested procedure |
| Audit | KMS access logs and periodic reviews |

The reference above is a placeholder name. Evidence must never contain key material or secret values.

### 7.2. Pepper Rotation

Rotation may require version markers or a migration strategy. Determine:

- How verifier records associate with a pepper version;
- How older key versions are read during transition windows;
- Conditions for rehashing after a password MATCH;
- Handling of dormant accounts that do not log in;
- Timing for retiring old keys;
- Recoverability if migration fails.

Never delete an old pepper before confirming every verifier dependent on that key has migrated or has an approved credential reset plan.

### 7.3. KMS Outage

If the pepper provider is unavailable, verification must fail closed. Evidence includes:

- Integration tests simulating KMS timeouts;
- Logs/events recording only dependency error outcomes, never secrets;
- Alerts and runbooks;
- Absence of fallback code paths omitting the pepper;
- Recovery tests once KMS returns to service.

## 8. Verifier Format and Algorithm Agility

A well-designed verifier format retains enough metadata to verify and upgrade:

- Algorithm identifier;
- Variant/version;
- Cost parameters;
- Salt;
- Derived verifier output;
- Pepper/key version if required by architecture.

For example, the PHC format cleanly encodes algorithm and parameters. Evidence can use synthetic verifiers to demonstrate parser behavior; exporting real records is unnecessary.

### 8.1. Algorithm Agility

The application must distinguish which verifiers were created with Argon2id, bcrypt, scrypt, or PBKDF2 and their corresponding parameters. When policy changes, the system can:

- Verify legacy verifiers per compatibility policy;
- After a password MATCH, generate a new verifier under the current profile;
- Record rehash/migration outcomes;
- Never replace a verifier on a password MISMATCH;
- Never fall back to a weak KDF upon parser or dependency errors.

### 8.2. Migration Evidence

- Policy defining current and legacy profiles;
- Test fixtures for every supported format;
- Positive/negative tests for valid/invalid passwords;
- Tests ensuring rehash runs only after MATCH;
- Concurrency/CAS tests when concurrent password resets occur;
- Metrics for verifier counts by algorithm/cost bucket;
- Migration reports with cohorts, denominators, and snapshot timestamps.

Bulk rehashing by recovering plaintext is not required. Rehash-on-login is typically how verifiers transition when users supply valid passwords.

## 9. Password Lifecycle and Reset Flows

Credential storage extends beyond initial signup. Control the entire lifecycle:

1. Enrollment / password creation;
2. Login / verification;
3. Rehash or algorithm migration;
4. Password change;
5. Password reset / recovery;
6. Account disable / suspend;
7. Credential revocation;
8. Account deletion and retention.

### 9.1. Enrollment

Evidence:

- Flow diagram;
- Input validation / encoding policy;
- Selected KDF profile;
- Salt generation;
- Database write path;
- Tests confirming no plaintext is persisted;
- Code/config reviews and release references.

### 9.2. Login

Evidence:

- Positive/negative verification tests;
- Constant-time comparison provided by library/API where appropriate;
- Generic public error responses;
- Rate-limiting and abuse controls;
- No session issued on mismatch;
- No rehash/write on mismatch;
- Failure outcome monitoring.

### 9.3. Password Reset

Evidence:

- Reset tokens with adequate entropy and expiration;
- Tokens never logged;
- Single-use tokens only;
- Reset flow verifying ownership of the recovery channel;
- New passwords routed through the same policy/KDF;
- Old sessions revoked per policy;
- Audit events recording reset outcome without secrets.

### 9.4. Password Change

Verify risk-based session re-authentication or step-up, CSRF protection, password policy enforcement, and change notifications. Never log old or new passwords in audit events.

## 10. Access Control for the Credential Store

Password verifiers remain sensitive data. If attackers obtain verifiers, they can run offline guessing. Thus, access control is a crucial protective layer.

### 10.1. Segregation of Privileges

| Principal | Minimum Permissions Potentially Needed |
|---|---|
| Auth service | Read verifier by account; update verifier on enrollment/reset/rehash |
| User-facing application | Call auth API; never query credential tables directly |
| DBA | Administer DB per duty; controlled access to credential contents |
| Support | No read access to verifiers or peppers |
| Analytics | Receive no verifiers; use aggregate or pseudonymized data |
| Backup service | Create/restore backups via dedicated role; no pepper access |
| Security auditor | Redacted evidence; detailed data access only with formal approval |

### 10.2. Database Controls

- RBAC/ABAC and service identities;
- Network segmentation / private endpoints;
- Encryption in transit and at rest;
- Auditing of queries, exports, and privileged access;
- Separation of duties for administrators;
- Periodic access reviews;
- Break-glass access with approval and post-review;
- Query/export limits or alerts on anomalous bulk reads.

### 10.3. Access Control Evidence

- Database role matrix;
- Redacted IAM policies;
- Access reviews with reviewer/date;
- KMS policies and access logs;
- Privileged session/audit logs;
- Break-glass approval tickets;
- Evidence of access revocation when personnel change roles or depart.

Never put credential table dumps into an evidence pack to prove access control.

## 11. Encryption at Rest and in Transit

Password KDFs protect password verifiers if the database is exfiltrated. Encryption at rest protects storage media, snapshots, or backups under different threat scenarios. These two layers complement each other.

Required controls:

- TLS for client-to-service and service-to-service traffic;
- Database/storage encryption per architecture;
- Backup encryption;
- Key management separated from encrypted data;
- Key access auditing;
- Rotation and recovery procedures;
- No keys embedded in images, source code, or plaintext deployment manifests.

### 11.1. Evidence

- TLS policies/configurations;
- Certificate inventory / expiry monitoring;
- Database encryption configurations;
- KMS key policies;
- Backup encryption settings;
- Key rotation records;
- Restore test evidence.

A screenshot showing "encryption enabled" does not prove key access is restricted, backups are encrypted, or the application avoids storing plaintext passwords.

## 12. Logging, Monitoring, and Audit Trails

Logs must prove events occurred without creating another credential store.

### 12.1. What Can Be Logged

- Login success/failure outcomes;
- Rate-limit / challenge decisions;
- Password reset/change events;
- Rehash/migration outcomes;
- Privileged credential store access;
- KMS/secret access metadata;
- Policy/configuration changes;
- Security test results;
- Incident and remediation references.

### 12.2. What Must Never Be Logged

- Plaintext passwords;
- Password verifiers / PHC strings;
- Peppers or key material;
- Reset tokens, session cookies, refresh tokens;
- Authorization headers / API secrets;
- MFA seeds or recovery codes;
- Raw request bodies containing credentials.

### 12.3. Log Control Evidence

- Logging standard;
- Field allowlist / redaction rules;
- Tests injecting synthetic credentials and verifying logs contain no secrets;
- SIEM alerts;
- Access control and retention configs;
- Audit trail for log exports/deletions;
- Incident evidence if secret leakage is detected.

### 12.4. Metrics and Cardinality

Metrics must not use usernames, emails, account IDs, raw IPs, request IDs, or tokens as labels. Use bounded-value labels such as outcome, algorithm, service, and region. Principal pseudonym correlation belongs in an access-controlled event store.

## 13. Backups, Replication, and Recovery

Credential verifiers are normally backed up alongside account data. If a backup is exposed, attackers can run offline guessing. Thus, backups require equal or higher classification depending on the threat model.

### 13.1. Backup Controls

- Backup encryption;
- Keys separated from backup data;
- Access control and approval for restores/exports;
- Immutable/offline copies where appropriate;
- Retention and deletion schedules;
- Backup access auditing;
- Periodic restore tests;
- Backup scope covering replicas/snapshots/exports;
- Separate pepper/key backup and recovery procedures.

### 13.2. Peppers Must Not Accidentally Travel with Database Backups

If a pepper is stored in the same backup as the verifier database, separating the pepper from the database loses its value. Inspect backup jobs, environment dumps, support bundles, and secret exports.

### 13.3. Restore Tests

Restore tests should verify:

- Database holds valid verifier records;
- Auth service reads current and legacy formats;
- Required KMS/pepper versions are accessible per recovery procedure;
- Valid passwords verify successfully in a secure test environment;
- Invalid passwords are rejected;
- No secrets appear in test output;
- Access controls and audit logging function;
- Restores do not unintentionally reinstate stale account/session/revocation states violating policy.

Never use real user passwords to verify a restore.

## 14. Retention, Deletion, and Data Minimization

Credential data must have explicit retention rules:

- Verifiers persist while accounts remain active per policy;
- Old verifiers are disposed of after reset/rehash per retention requirements;
- Expired or used reset tokens are deleted/invalidated;
- Backups follow retention and deletion policies;
- Logs/audits have retention aligned with legal and investigative duties;
- Test data contains no production credentials;
- Data exports and support packages are controlled.

Do not assign one arbitrary duration across all data types. Retention must be grounded in legal basis, contracts, regulatory scope, incident needs, and data protection policy.

### 14.1. Deletion Evidence

- Data retention schedule;
- Data deletion jobs/configs;
- Job execution results;
- Backup expiry/deletion reports;
- Tests proving expired tokens are no longer accepted;
- Account deletion workflow evidence;
- Approved exceptions with expiration dates.

For immutable backups, deletion may complete at retention cycle expiry rather than immediate per-record removal. Document the handling and limitations clearly.

## 15. Testing to Substantiate Password Storage

A test suite should cover design, implementation, and runtime behavior.

| Test ID | Check | Expected Result | Evidence |
|---|---|---|---|
| CRED-01 | Plaintext passwords never appear in DB | No plaintext fields/values | Schema review, synthetic test |
| CRED-02 | KDF allowlist | Only approved algorithms/profiles | Config test |
| CRED-03 | Salt uniqueness | Hashing same password yields different verifiers | Unit test |
| CRED-04 | Valid password | Verifies MATCH | Integration test |
| CRED-05 | Invalid password | Verifies MISMATCH | Negative test |
| CRED-06 | Malformed verifier | Reject / fail closed | Parser test |
| CRED-07 | Out-of-bounds cost | Reject before allocating large resources | Bounds test |
| CRED-08 | KMS unavailable | Dependency error, no pepperless fallback | Fault-injection test |
| CRED-09 | Rehash | Only after MATCH | State transition test |
| CRED-10 | Concurrent password reset | Does not overwrite newer verifier | CAS/race test |
| CRED-11 | Logs/traces | No passwords/verifiers/tokens | Redaction test |
| CRED-12 | DB access | Unauthorized roles denied | Access-control test |
| CRED-13 | Backup restore | Verifiers and key dependencies recover cleanly | Restore test |
| CRED-14 | Algorithm migration | Legacy verifies cleanly; new verifiers use current profile | Compatibility test |
| CRED-15 | Timing/error behavior | No account existence disclosure via responses | API/timing test |
| CRED-16 | Rate limiting | Abuse throttled without trivial lockout DoS | Load/security test |

### 15.1. Testing Without Real Data

Generate synthetic accounts, passwords, and verifiers. If production validation is necessary, use approved canary accounts with dedicated credentials carrying no sensitive privileges. Never export production verifiers solely to build test fixtures.

### 15.2. Evidence from Tests

Each report should include:

- Test ID and objective;
- Commit/build ID;
- Environment;
- Tool/framework version;
- Test data classification (synthetic);
- Expected/actual results;
- Timestamp;
- Pass/fail;
- Reviewer/owner;
- Finding and remediation links on failure.

Do not save only green screenshots. Retain machine-readable reports linked to build/test executions.

## 16. Evidence Types: Design, Implementation, and Operations

| Evidence Type | Examples | What It Proves | Limitations |
|---|---|---|---|
| Policy / standard | Password storage standard | Requirements are defined and approved | Does not prove production compliance |
| Architecture | Data flow, trust boundaries | Components and data flows are designed | May not reflect latest deployment |
| Source / config | KDF wrapper, approved profile | Implementation implements policy mechanisms | Source does not prove running artifact |
| Build artifact | Image digest, SBOM, signature | Specific artifact and dependency inventory | Does not alone prove safe runtime behavior |
| Runtime config | Deployed config snapshot | Settings at collection time | Can change afterward |
| Test report | Unit/integration/security tests | Behavior verified within scope | Test coverage has limits |
| Access evidence | IAM/DB/KMS audits | Who has permissions or accessed assets | Must verify retention and completeness |
| Operational record | Alerts, reviews, rotation logs | Controls are actively operated | Must prove no gaps/omissions |
| Incident record | Findings, containment, remediation | Incidents were handled | Does not replace preventive controls |
| Independent assessment | Audit / penetration test | Independent evaluation within scope | Valid only for stated scope and point in time |

A single control typically requires multiple evidence types. For example, "pepper is protected" requires architecture, KMS policy, workload identity, access logs, rotation tests, and outage tests.

## 17. Evidence Register

An evidence register is a catalog to retrieve evidence and track whether artifacts remain valid.

### 17.1. Recommended Fields

| Field | Meaning |
|---|---|
| Evidence ID | Unique identifier |
| Control ID | Supported control objective |
| Title | Evidence title |
| Scope | Service / environment / region |
| Source | Originating system or repository |
| Owner | Responsible person/team |
| Collected at | UTC collection timestamp |
| Period covered | Time period represented by evidence |
| Artifact reference | Link to evidence store |
| Integrity digest | SHA-256 or integrity metadata of artifact |
| Classification | Internal / confidential / restricted |
| Redaction | Fields stripped |
| Reviewer | Completeness reviewer |
| Valid until / review date | Next collection or review due date |
| Result | Pass / fail / partial / not applicable |
| Finding reference | Ticket/exception if applicable |

### 17.2. Example Register

| Evidence ID | Control | Evidence | Scope | Result |
|---|---|---|---|---|
| EV-PS-001 | PS-01 | Schema review + synthetic enrollment test | auth-prod | Pass |
| EV-PS-002 | PS-02 | Approved KDF profile + deployed library inventory | auth-prod | Pass |
| EV-PS-003 | PS-03 | Salt uniqueness test report | auth-service | Pass |
| EV-PS-004 | PS-05 | Redacted KMS policy + access review | pepper-prod | Pass |
| EV-PS-005 | PS-08 | DB/IAM role matrix + quarterly review | credential-db | Pass |
| EV-PS-006 | PS-09 | Log redaction integration test | auth-platform | Pass |
| EV-PS-007 | PS-10 | Encrypted backup config + restore report | credential-db | Pass |

The IDs and results above are illustrative examples only. Do not use them as real evidence for a system.

### 17.3. Evidence Freshness

Evidence must be tied to timestamps and versions:

- Policies have versions/effective dates;
- Code/configs have commits;
- Artifacts have digests;
- Runtime snapshots have timestamps;
- Access reviews have review periods;
- Test reports have build IDs;
- Key rotations have event IDs;
- Backup restores have execution dates.

Old evidence may provide historical context but does not prove current state. Set review frequency based on risk and rate of change.

## 18. Collecting Evidence Safely

Evidence collection can create a new copy of sensitive data. Therefore, the collection process itself must be controlled.

### 18.1. Before Collection

1. Identify the control ID and audit question;
2. Define environment/scope/time period;
3. Select authoritative sources;
4. Check whether evidence contains secrets/PII;
5. Choose redaction methods;
6. Identify personnel authorized to collect/review;
7. Create an evidence ID and ticket/change reference.

### 18.2. During Collection

- Prefer redacted config exports or native system reports;
- Use synthetic records instead of real credentials;
- Never copy database dumps;
- Never paste secrets into tickets/chats/emails;
- Never capture screenshots containing tokens, passwords, verifiers, or keys;
- Record timestamps, tool versions, and queries/filters;
- Preserve originals in controlled systems if chain of custody is required.

### 18.3. After Collection

- Compute integrity digests for artifacts;
- Store in an access-controlled evidence repository;
- Apply classification and retention;
- Review redactions;
- Record reviewer and collection metadata;
- Track links/tickets and expiration dates;
- Delete working copies per procedure.

### 18.4. Evidence Integrity

Checksums detect file changes compared to recorded digests. For stronger chain of custody, use signed manifests or evidence platforms with immutable audit logs. A checksum does not prove initial contents were accurate or that the generating source was trustworthy.

## 19. Example Evidence Package for Password Storage

A well-organized evidence package may look like this:

```text
credential-storage-evidence/
  index.md
  control-matrix.csv
  scope/
    system-boundary.md
    data-inventory.csv
    data-flow.mmd
  policy/
    password-storage-standard.pdf
    key-management-standard.pdf
    retention-standard.pdf
  design/
    password-verifier-architecture.pdf
    threat-model.pdf
  implementation/
    approved-kdf-profile-redacted.yml
    source-commit-reference.txt
    runtime-image-digest.txt
    sbom.cdx.json
  testing/
    kdf-positive-negative-tests.xml
    salt-uniqueness-test.xml
    malformed-verifier-test.xml
    pepper-outage-test.xml
    log-redaction-test.xml
  operations/
    access-review-redacted.pdf
    kms-access-review.pdf
    backup-restore-report.pdf
    rotation-record.pdf
    monitoring-dashboard-export.pdf
  exceptions/
    approved-exceptions.csv
  manifest/
    evidence-manifest.json
```

Filenames are illustrative suggestions. Never include database dumps, password lists, real PHC strings, peppers, private keys, or tokens in this package.

## 20. Control Matrix and Mapping Examples

A control matrix connects requirements, implementations, and evidence.

| Control | Requirement | Implementation Evidence | Operating Evidence | Test |
|---|---|---|---|---|
| PS-01 | No plaintext password storage | Schema/code review | Controlled data scan | Synthetic enrollment |
| PS-02 | Suitable password KDF | Approved profile/library | Runtime artifact/SBOM | Verify tests |
| PS-03 | Independent salt | KDF API/config | No production salt export needed | Salt uniqueness |
| PS-04 | Cost per policy | Parameter standard | Config snapshot/benchmark | Bounds/performance |
| PS-05 | Separate pepper | Architecture/KMS policy | KMS access/rotation logs | KMS outage test |
| PS-06 | Algorithm agility | Verifier format design | Legacy/current inventory | Compatibility/rehash |
| PS-07 | Fail closed | Error handling design | Error metrics/alerts | Malformed/KMS tests |
| PS-08 | Least privilege | IAM/DB role design | Access reviews/audits | Unauthorized access test |
| PS-09 | No secret leakage | Logging standard | SIEM/config reviews | Redaction test |
| PS-10 | Backup/recovery | Backup design | Backup and restore records | Restore test |
| PS-11 | Lifecycle | Reset/revoke design | Audit events | Reset/revoke tests |
| PS-12 | Continuous assurance | Test/monitor plan | Review/alert/exception records | Control effectiveness review |

### 20.1. Mapping to Frameworks

Frameworks have distinct scopes, versions, applicability, and interpretations. The table below is only an orienting crosswalk to begin building a control matrix; it is not a claim that a technical control automatically satisfies an entire framework.

| Framework / Reference | Related Topics | Usage in Assessment |
|---|---|---|
| NIST SP 800-63B-4 | Password verifiers, authenticator management, and digital authentication | Cross-check password verifier requirements against applicable version |
| NIST SP 800-53 Rev. 5 | IA-5 Authenticator Management, SC-13 Cryptographic Protection, AC-6 Least Privilege, AU controls | Map control objectives and tailor to system security plan |
| ISO/IEC 27001:2022 Annex A | 5.17 Authentication information; 8.24 Use of cryptography; 8.15 Logging; 8.16 Monitoring | Align with SoA, risk treatment, and internal procedures |
| SOC 2 Trust Services Criteria | Logical access, confidentiality, monitoring, and change management | Map to criteria actually included in audit scope |
| PCI DSS 4.0.1 | Requirement 8 and authentication factor protection rules within scope | Define CDE/scope and check official wording for version |
| OWASP Password Storage Cheat Sheet | KDFs, salts, peppers, work factors, and migration | Use as technical guidance; does not replace policies/regulations |

### 20.2. Avoiding Overstating Compliance

Never write "compliant with ISO/PCI/NIST" merely because Argon2id is enabled or encryption at rest is turned on. A compliance conclusion requires:

- Identifying the exact framework version;
- Determining legal/regulatory/contractual applicability;
- Finalizing scope and system boundaries;
- Assessing all relevant control objectives;
- Having sufficiently fresh and reliable evidence;
- Handling exceptions/findings;
- Having assessor/auditor review per procedure.

## 21. Example Redacted Configuration Evidence

The example below illustrates a policy configuration, not mandatory parameters or recommended values applicable to every system.

```yaml
password_storage:
  algorithm: argon2id
  profile_id: approved-password-profile-v4
  library: approved-library-name
  library_version: pinned-version
  parameters:
    memory_cost: "<approved-value>"
    time_cost: "<approved-value>"
    parallelism: "<approved-value>"
  salt:
    source: library_csprng
    unique_per_verifier: true
  pepper:
    enabled: true
    provider: managed-kms
    key_reference: "<redacted-key-reference>"
    key_material: "<never-export>"
  verifier_format: phc
  legacy_verification: allowlisted
  rehash: after_successful_verification_only
  parser:
    max_input_length: "<approved-bound>"
    cost_bounds: enforced
  failure_behavior:
    malformed_verifier: fail_closed
    pepper_unavailable: fail_closed
    no_weak_fallback: true
```

Evidence must link the configuration file to the deployment commit/image digest, approval record, and test results. Never put secret values into evidence; parameter values can be shared per classification and policy.

## 22. Dependency and Software Supply Chain Evidence

Password KDFs depend on packages, runtimes, native bindings, and crypto providers. A sound policy paired with a buggy library or a deployed artifact differing from the tested artifact still introduces risk.

Evidence should include:

- Dependency manifests and lockfiles;
- SBOM of deployed artifacts;
- Package source/provenance per policy;
- SCA / vulnerability scan results;
- Fixed-version / remediation records;
- Build provenance / signatures if available;
- Runtime image digests;
- Regression tests after library upgrades;
- Exceptions for findings that cannot yet be remediated.

Do not scan only the source repository. Know which binaries/native libraries and OS packages exist inside the production image.

### 22.1. Dependency Change Review

When upgrading a KDF library, record:

- Advisory / reason for update;
- Old/new package versions;
- Lockfile / transitive diffs;
- API/ABI compatibility assessment;
- Verifier compatibility tests;
- Performance/capacity results;
- Approval / change ticket;
- Artifact digest after build;
- Scan results and deployment records.

## 23. Change Management and Approvals

Changes to password KDFs, costs, peppers, verifier formats, or database schemas can affect both security and login availability.

### 23.1. What a Change Request Must State

- Objective of change;
- Risks and threat scenarios;
- Current/new algorithm profiles;
- Compatibility with legacy verifiers;
- Capacity/latency impact;
- Rollout plan;
- Rollback plan;
- Test plan;
- Owner/approver;
- Post-deploy monitoring/alerts.

### 23.2. Separation of Duties

Based on risk, separate proposer, security reviewer, approver, and deployer. Emergency changes still require post-implementation review and evidence.

### 23.3. Evidence

- Ticket / change request;
- Pull request and code review;
- Security approval;
- Test report;
- CI artifact;
- Deployment logs;
- Post-deploy verification;
- Rollback/incident records if applicable.

## 24. Exceptions, Risk Acceptance, and Remediation

Not every finding can be fixed immediately. However, exceptions must be controlled and time-bound.

### 24.1. Exception Register

| Field | Content |
|---|---|
| Exception ID | Unique identifier |
| Control ID | PS-xx |
| Finding | Description of issue and evidence |
| Scope | Service / environment / data |
| Risk | Likelihood, impact, and exposure |
| Compensating controls | Risk reduction measures |
| Owner | Accountable person |
| Approver | Risk/security owner |
| Created / expiry | Creation date and expiration date |
| Remediation plan | Actions, milestones, and tickets |
| Review trigger | New CVE, deploy, config change, or expiration |
| Closure evidence | Tests/scans/reviews confirming resolution |

### 24.2. Exception Example

A legacy verifier uses an algorithm no longer permitted for new creations, yet temporary verification must remain to avoid locking out users. The exception must:

- Specify the cohort and record count;
- Prohibit creating new verifiers with the legacy algorithm;
- Rehash after password MATCH under the current profile;
- Track progress using a fixed denominator;
- Define handling for dormant accounts;
- Have a deadline and owner;
- Include a reset/retire plan if migration cannot complete.

### 24.3. Closing Findings

Never close a finding solely because a ticket moved to Done. Require evidence showing:

- Fixed version/config is deployed;
- Runtime artifact matches expected digest;
- Relevant tests PASS;
- Scans/reviews show no remaining findings in scope;
- Exceptions are closed or updated;
- Monitoring confirms post-deploy behavior.

## 25. Incident Evidence and Credential Exposure

If a database, backup, or process memory exposure is suspected, evidence must help identify credential types and scope without creating additional secret copies.

### 25.1. Distinguishing Scenarios

| Incident | Primary Risk | Evidence to Preserve |
|---|---|---|
| Verifier database dump | Offline password guessing | Access/audit logs, DB scope, time window, backup/export evidence |
| Pepper / KMS compromise | Facilitates testing password candidates | KMS access logs, key versions, IAM/change records |
| Plaintext password log | Direct credential exposure | Log location, retention, access/export history |
| Backup exposure | Verifier/secret snapshots accessed | Backup catalog, encryption/key access, download audits |
| Reset token leakage | Unauthorized password resets | Token issuance/consumption metadata, access logs |
| Application memory exposure | Passwords/peppers/sessions potentially in memory | Process scope, dump policy, forensic records |

### 25.2. Evidence Preservation

- Maintain timeline and incident ID;
- Identify source systems and scope;
- Record collector, timestamp, and method;
- Hash artifacts/manifests where appropriate;
- Store in a restricted evidence store;
- Never place secrets in incident tickets;
- Redact copies used for reviews;
- Maintain chain of custody per incident procedures.

### 25.3. Credential Response

Depending on exposure type, actions may include:

- Revoking sessions/refresh tokens;
- Rotating peppers/keys;
- Forcing password resets based on risk and scope;
- Revoking API/service keys;
- Invalidating reset tokens;
- Investigating anomalous login successes;
- Increasing monitoring;
- Notifying per legal/contractual requirements.

Do not automatically reset every password solely due to a single database alert. Base decisions on evidence, threat model, guessing feasibility, and incident response procedures.

## 26. Audit Sampling and Completeness Checks

Auditors may sample across multiple sources:

- Account enrollment;
- Password resets/changes;
- Login verification;
- Rehash migration;
- Privileged DB access;
- KMS key access;
- Backup/restore;
- Changes/deployments;
- Security alerts/incidents.

### 26.1. Representative Sampling

Samples must cover:

- In-scope environments/regions;
- Application versions;
- KDF/legacy cohorts;
- New and old accounts;
- Reset/rehash paths;
- Privileged operations;
- Backup and recovery processes.

Do not select only passing records or easily accessible accounts. Document population, sampling method, sample size, exclusions, and rationale.

### 26.2. Sampling Does Not Replace Continuous Controls

A small sample does not prove the entire population. Combine sampling with automated tests, configuration monitoring, access logs, and exception reviews.

### 26.3. Reconciliation

Reconcile:

- Account inventory against credential records;
- KDF migration metrics against DB cohort snapshots;
- KMS key inventory against workload configs;
- Backup catalog against retention policy;
- Deployed image digests against SBOMs/test artifacts;
- Access reviews against active role assignments.

Record snapshot timestamps and handle replica lag or incomplete shards. If data is incomplete, do not report 100% coverage.

## 27. Auditor Walkthrough

A walkthrough can follow this sequence:

1. Confirm system boundary, owners, and data classification;
2. Review password enrollment/login/reset data flows;
3. Review password storage standard and approved KDF profile;
4. Review implementation/library/deployed artifacts;
5. Review tests proving salt, verification, negative paths, and parser bounds;
6. Review pepper/KMS policy and access reviews if applicable;
7. Review database privileges and audits;
8. Review log redaction/monitoring;
9. Review backup/restore and retention;
10. Review changes, exceptions, and remediation;
11. Pick one evidence ID and trace it back to source/build/test;
12. Record gaps, owners, and deadlines if evidence is insufficient.

You do not need to show auditors real passwords or production verifiers to substantiate password storage. Use architecture, redacted configurations, synthetic tests, and restricted evidence per procedure.

## 28. Evidence Readiness Checklist

- [ ] System boundary, data inventory, and data-flow diagram exist.
- [ ] Passwords, verifiers, salts, peppers, and related credentials are cataloged.
- [ ] Approved password storage standard exists.
- [ ] Approved KDF/library/profile and rationale exist.
- [ ] Evidence proves plaintext passwords are not stored in DBs/logs/backups/exports.
- [ ] Salt uniqueness / CSPRNG evidence exists.
- [ ] Work-factor benchmarks and review records exist.
- [ ] Parser bounds and fail-closed tests exist.
- [ ] Pepper/KMS architecture, IAM policies, access reviews, and outage tests exist if applicable.
- [ ] Verifier format / algorithm agility and migration evidence exist.
- [ ] Positive/negative login, reset, rehash, and concurrency tests exist.
- [ ] Database role matrix, privileged access audits, and periodic reviews exist.
- [ ] TLS, encryption at rest, and key management evidence exist.
- [ ] Logging/redaction tests and metrics cardinality reviews exist.
- [ ] Backup encryption, restore tests, and pepper recovery procedures exist.
- [ ] Retention/deletion schedules and execution evidence exist.
- [ ] Dependency inventory, SBOM, vulnerability scans, and change records exist.
- [ ] Monitoring, alerts, incident runbooks, and operational reviews exist.
- [ ] Evidence register includes ID, scope, source, owner, timestamp, digest, classification, and reviewer.
- [ ] Evidence is redacted; contains no passwords, verifiers, peppers, tokens, or key material.
- [ ] Exceptions have risk owners, approvals, compensating controls, and expirations.
- [ ] Audit sampling includes population, method, exclusions, and reconciliation.
- [ ] Framework mapping confirms versions, applicability, and scope.
- [ ] Findings are closed only with remediation evidence.

## 29. Scenario Exercises with Solutions

### Exercise 1 — Policy States Argon2id

**Prompt:** An organization has a policy requiring Argon2id, yet the production image still contains a code path generating `SHA-256(password)`. Can it be marked compliant because the policy is signed?

**Solution:** No. Policy is design evidence; implementation/runtime evidence shows the control is not fully deployed. Block the code path, test, and verify the deployed artifact.

### Exercise 2 — Auditor Requests Sample Verifiers

**Prompt:** An auditor wants several production password verifiers to verify formatting. How should you respond?

**Solution:** Use synthetic verifiers generated with the same library/profile, paired with redacted configs, source/build references, and test reports. Access production records only under special approved procedures if truly necessary; never include verifiers in routine evidence packs.

### Exercise 3 — Identical Salts

**Prompt:** Tests reveal two accounts share the same salt. What should be investigated?

**Solution:** Inspect salt APIs, random sources, caching, migrations, and serialization. Add a uniqueness regression test, assess the scope of affected records, and build a remediation plan.

### Exercise 4 — Pepper Inside Backups

**Prompt:** The pepper is stored inside the same backup archive as the credential database. What is the risk?

**Solution:** Separate secret/key management from database backups, review backup jobs and support exports, assess access history, and rotate per incident/key policy if exposure occurred.

### Exercise 5 — Encryption at Rest Enabled

**Prompt:** The DB has TDE enabled, so the team concludes password storage is secure. What is missing?

**Solution:** TDE does not replace a password KDF. Evidence is required that verifiers use a KDF, salts, cost policy, access controls, logs, backups, and tests.

### Exercise 6 — No Password Logs

**Prompt:** A team claims logs contain no passwords but lacks tests. What supplemental evidence is needed?

**Solution:** Logging standard, field allowlists, synthetic credential injection tests, log/trace scans, SIEM rules, and reviews.

### Exercise 7 — Legacy bcrypt

**Prompt:** Some bcrypt verifiers still exist after policy selected Argon2id. Are all of them violations?

**Solution:** Depends on migration policy and exceptions. Do not create new verifiers with the legacy algorithm; maintain legacy verification within approved scope, rehash after MATCH, and track cohorts and deadlines.

### Exercise 8 — KMS Outage Fallback

**Prompt:** Code falls back to omitting the pepper so logins continue during KMS timeouts. Assessment?

**Solution:** Weak fallbacks are unacceptable. Fail closed, emit dependency alerts, and maintain recovery procedures.

### Exercise 9 — Backup Restore Tested Only DB

**Prompt:** Database restore succeeded, yet KMS/pepper was not tested. Is evidence sufficient?

**Solution:** Not yet. End-to-end testing must verify key dependencies, legacy verifiers, positive/negative logins, and auditing.

### Exercise 10 — Configuration Screenshot

**Prompt:** A dashboard screenshot displays Argon2id. Is it sufficient to prove production uses the right config?

**Solution:** No. Link configuration to source commits, image digests, runtime deployments, and test reports; record snapshot timestamps.

### Exercise 11 — Hash Verifier in Logs

**Prompt:** Logs contain no plaintext passwords, yet contain PHC strings. Is this acceptable?

**Solution:** Not by default. A PHC string is a verifier usable for offline guessing. Treat as secret exposure, delete/restrict copies per incident procedure, and add redaction tests.

### Exercise 12 — Stale Evidence

**Prompt:** An 18-month-old KMS access review is submitted for the current audit period. What is the issue?

**Solution:** Evidence does not prove current state. Collect a review within the period, reconcile active principals, policies, and key usage; document the period covered.

### Exercise 13 — Exception Lacking Expiry

**Prompt:** A legacy verifier exception was approved without an expiration date. What needs to be done?

**Solution:** Add an owner, risk acceptance, compensating controls, migration milestones, and expiry/review triggers. Never leave exceptions open-ended.

### Exercise 14 — SBOM Does Not Match Artifact

**Prompt:** The SBOM was generated before the final build, while production runs a different image. Can that SBOM be used?

**Solution:** No. Generate the SBOM for the final artifact, bind its digest/provenance, and scan the exact deployed image.

### Exercise 15 — Auditor Asks "Are We Compliant?"

**Prompt:** The team has internal policies and tests but has not defined regulatory scope. How should they respond?

**Solution:** Report control status and evidence strictly within existing scope; confirm framework versions/applicability with the compliance owner. Never self-declare blanket compliance across an entire framework.

## 30. Completion Criteria

You can assemble a password storage evidence package in which every control objective links to its corresponding policy, architecture, source/config, artifact, test, and operational activity. Evidence includes scope, timestamps, owners, integrity metadata, classification, and reviewers, while never exposing passwords, password verifiers, peppers, or tokens. You can also distinguish design evidence from production evidence, handle legacy items/exceptions properly, and draw compliance conclusions strictly within verified framework versions and defined scopes.

### References

- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): requirements for passwords and verifiers in digital identity.
- [NIST SP 800-53 Rev. 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): security/privacy controls catalog covering authenticator management, access control, cryptographic protection, and auditing.
- [ISO/IEC 27001:2022](https://www.iso.org/standard/27001): ISMS requirements and Annex A controls.
- [ISO/IEC 27002:2022](https://www.iso.org/standard/75652.html): guidance for information security controls.
- [AICPA Trust Services Criteria](https://www.aicpa-cima.com/resources/download/2017-trust-services-criteria-with-revised-points-of-focus-2022): reference for SOC 2 control objectives.
- [PCI Security Standards Council](https://www.pcisecuritystandards.org/): PCI DSS standards and guidance applicable to in-scope environments.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): password KDFs, salts, peppers, work factors, and migration.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): storage, access, rotation, and auditing of secrets.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): log hygiene and sensitive data handling.
- [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html): selection and management of cryptographic storage.
- [CycloneDX](https://cyclonedx.org/): SBOM standard and software supply chain metadata.
- [SLSA](https://slsa.dev/): provenance and build supply chain security.
