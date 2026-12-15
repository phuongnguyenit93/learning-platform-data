# Threat Model Assessment

This is a hands-on project to build a threat model for an authentication service that stores passwords using password hashing. Learners will identify assets to protect, diagram data flows and trust boundaries, describe adversary capabilities, discover attack paths, assess risks, and propose verifiable controls.

The focus is on the risk of offline password guessing when the database or a copy is exposed. The project also examines attack paths involving pepper, backups, access permissions, the login flow, password resets, sessions, and verification resource abuse. A good threat model must describe the specific system and actionable decisions; generic lists such as "need to secure the database" are insufficient for engineering teams to implement.

After this project, learners can:

- Define the scope, assets, actors, trust boundaries, and data flows of an authentication system.
- Analyze threats to password hashes, salts, peppers, and related credentials.
- Construct attack scenarios from adversary capabilities and system weaknesses.
- Estimate risk levels, prioritize remediation, and document unverified assumptions.
- Select preventive, detective, and responsive controls tied to each scenario.
- Translate the threat model into engineering requirements, test cases, and monitoring plans.

## 1. Project Overview

You are a security team member tasked with assessing a login service for a customer portal. The service supports email-and-password registration, login, password change, and password reset. The application stores password hashes in a database and uses a dedicated password hashing algorithm. Operations staff can access the database for incident troubleshooting; backup jobs create periodic copies; a secret manager stores application secrets.

A recent audit revealed that the team lacks unified documentation on:

- Who can read password hashes in the database, replicas, and backups.
- Whether pepper is used, where it is stored, and who has access to it.
- Whether algorithm configurations and parameters are benchmarked, governed, and upgraded.
- What paths an attacker can use to obtain hashes besides exploiting the production database.
- Whether the login endpoint can be abused to exhaust verification resources.
- Whether old sessions and tokens are revoked upon password reset or suspected data exposure.

Your task is to produce a threat model detailed enough for development and operations teams to use when designing, implementing, and testing the system.

### Scope

**In scope:**

- Registration, password hash storage, and password verification.
- Account databases, replicas, backups, snapshots, and export files containing authentication data.
- Salts, pepper if present, algorithm metadata, and related secrets.
- Login, rate limiting, MFA, sessions, password change, and password reset.
- Access permissions for employees, service accounts, workload identities, and vendors.
- Logging, monitoring, auditing, and incident response workflows for credential exposure.
- Password hashing library dependencies and configuration.

**Out of primary scope:** analyzing the full business logic security of the customer portal, payments, user-generated content, and the organization's network infrastructure. If an out-of-scope threat is found that directly impacts credentials, record it as a dependency or assumption for the respective system owner to evaluate.

Do not use real passwords, real user hashes, production session tokens, or customer data in this hands-on exercise. Use synthetic data and authorized testing environments.

## 2. Hypothetical System Description

To give all teams a common starting point, use the following hypothetical architecture. If executing this project on a real system, replace hypothetical components with owner-confirmed details and explicitly note what remains unknown.

| Component | Description |
| --- | --- |
| Web/mobile client | Users enter email and password; sends requests over HTTPS |
| Authentication API | Handles registration, login, password change, reset, and session creation |
| Password hashing library | Generates and verifies hashes using an approved algorithm such as Argon2id or bcrypt |
| User database | Stores account identifiers, password hashes, metadata, and account status |
| Secret manager | Stores API secrets and pepper if the architecture uses pepper |
| Backup/object storage | Stores scheduled backups, snapshots, and export files |
| Session service | Issues, refreshes, and revokes sessions or refresh tokens |
| Monitoring/SIEM | Receives authentication logs, database audits, IAM, and cloud events |
| Admin console | Allows authorized staff to support or administer accounts |

### High-Level Data Flow

~~~mermaid
flowchart TD
    U[User] -->|Email and password over HTTPS| C[Web or mobile client]
    C -->|Authentication request| A[Authentication API]
    A -->|Read hash and metadata| D[(User database)]
    A -->|Fetch secret when needed| S[Secret manager]
    A -->|Create or revoke session| T[Session service]
    D -->|Backup or snapshot| B[(Backup object storage)]
    A -->|Authentication events| L[Monitoring and SIEM]
    D -->|Database audit| L
    S -->|Secret access audit| L
    B -->|Object access audit| L
    O[Admin or DBA] -->|Role-based administration| D
    O -->|Role-based secret administration| S
~~~

### Trust Boundaries

Mark the boundaries where data or privileges cross from one control zone to another:

1. **User device to public service:** the browser or app sends credentials over the Internet to the API.
2. **API to database:** a workload identity accesses account data and hashes.
3. **API to secret manager:** the service may retrieve pepper or runtime secrets.
4. **Production to backup zone:** data is replicated to storage or another cloud account.
5. **Staff to administrative systems:** DBAs, support, and security use privileged identities.
6. **Source systems to monitoring:** logs and metadata are shipped to centralized storage.
7. **Deployment pipeline to production:** anyone modifying code or configuration can affect code running with data access privileges.

For each boundary, identify the authentication mechanism, granted permissions, transit protection, observable logs, and accountable owner.

## 3. Step 1 — Build an Asset Inventory

List the data, components, and system capabilities that require protection. Distinguish direct assets from supporting assets: password hashes are direct data; secret managers, backups, and audit logs are components that can strengthen or weaken hash protection.

| Asset | Value to protect | Consequence if compromised |
| --- | --- | --- |
| Password hash | Password verification value and algorithm parameters | Adversary can perform offline guessing |
| Salt | Unique salt bound to each hash | Exposing salt aids guessing computation, though salt does not need to be secret |
| Pepper | Additional secret if used by the system | Exposing pepper alongside hashes can negate the extra protection layer |
| In-transit/submitted password | Plaintext credential during authentication | Can be used directly if stolen |
| Reset token | Capability to reset a password | Can be used for account takeover while still valid |
| Session/refresh token | Authenticated session access privileges | Can be reused without knowing the password |
| API keys and service secrets | Inter-workload access privileges | Can open paths to the database, backups, or other services |
| Backups/snapshots | Copies of account data | Can contain large volumes of hashes and metadata |
| Audit logs | Evidence of access and modifications | Deletion or tampering impedes detection and investigation |
| Authentication config and source code | Rules for hash creation, verification, and upgrades | Can be altered to bypass verification or exfiltrate credentials |

### Data Classification

For each asset, record its sensitivity level and handling requirements. For example:

- **Authentication secrets:** plaintext passwords, reset tokens, session tokens, API keys, and pepper. Never write to logs or reports.
- **Strictly controlled sensitive data:** password hashes, authentication metadata, database copies, and account identity data.
- **Operational metadata:** cost factors, library versions, hash creation timestamps, account counts by format, and aggregated metrics. These are typically not authentication secrets, yet can still reveal internal configuration.
- **Control evidence:** redacted permission lists, test results, audit metadata, and approval decisions. Protect integrity and restrict readership.

Do not call salt a secret or require keeping salt separate from the hash like a key. Salt must be random and unique per password; it is normally stored alongside the hash. Pepper is the additional secret that must be managed separately if the architecture uses it.

**Step 1 Output:** an asset inventory containing name, owner, sensitivity level, storage location, data flows, and consequences of exposure or tampering.

## 4. Step 2 — Identify Threat Actors and Adversary Assumptions

A threat model must state explicitly who might attack and what capabilities they possess. Do not assume every adversary has administrative privileges or direct database access.

| Actor | Possible capabilities | Objective |
| --- | --- | --- |
| Internet attacker | Send login requests, probe endpoints, exploit app or dependency flaws | Account takeover or login disruption |
| Attacker with database dump | Possess a copy of hashes, salts, and metadata | Offline password guessing |
| Over-privileged insider | Read data, export records, access backups or logs | Obtain authentication data or misuse access |
| Compromised service account | Use workload permissions to access related assets | Escalate privileges or exfiltrate data |
| Vendor/third party | Contractual remote access or support accounts | Abuse lingering permissions or leaked credentials |
| Supply-chain attacker | Exploit dependencies, pipelines, or deployment artifacts | Alter authentication logic or steal secrets |
| Actor with device access | Observe screen, extract browser data or tokens | Capture entered passwords or active sessions |

For each actor, document assumptions:

- Do they have Internet or internal network access?
- Can they obtain a database dump, backup, or snapshot?
- Can they read the secret manager or only invoke an operation via a workload?
- Can they modify source code, pipelines, or deployment configurations?
- Can they send high request volumes and consume KDF CPU?
- Can they observe logs, response times, or error messages?
- Do they have access to a user's endpoint device or browser?

### Example Starting Assumptions

1. An external adversary can send requests to public endpoints but lacks valid system privileges.
2. A service account can be exposed via a pipeline or deployment configuration.
3. Backups can contain the same sensitive data as the primary database.
4. Salt is stored alongside the password hash; pepper exists only if the deployed architecture actually uses it.
5. The system holds multiple hash versions due to algorithm or parameter changes over time.
6. Logs may be incomplete if an audit source is disabled or the log pipeline is disrupted.

These assumptions are not universal truths for every system. When working on a real system, mark each assumption as verified, unverified, or not applicable. Every critical unverified assumption must become a question for the owner or a tracked risk.

## 5. Step 3 — Identify Threats Along Data Flows

Follow each data flow and ask: who can read, modify, spoof, delete, or disrupt it? STRIDE can be used to avoid missing threat categories:

| STRIDE Category | Question applied to a password hashing system |
| --- | --- |
| Spoofing | Can an attacker impersonate a user, service account, or admin? |
| Tampering | Can password hashes, costs, reset tokens, verification code, or policies be altered? |
| Repudiation | Is auditing sufficient to determine who read/exported data or changed permissions? |
| Information disclosure | Where can hashes, pepper, passwords, session tokens, or backups be read? |
| Denial of service | Can high request volumes force the KDF to exhaust CPU/RAM? |
| Elevation of privilege | Can an account use indirect permissions to read the database, secrets, or backups? |

### Threat Scenarios to Assess

**T1 — Stolen database dump.** An adversary exploits an application flaw or administrative credential to obtain the accounts table. They possess hashes, salts, and parameters, then try passwords offline. Risk depends on password strength, algorithm, parameters, and whether pepper was leaked at the same time.

**T2 — Misconfigured backup or snapshot sharing.** An overly permissive bucket read policy or an out-of-band snapshot exposes copies containing hashes. The production database may not record the backup download event if cloud auditing is not enabled.

**T3 — Exposed pepper or secret.** Someone with secret-read permissions, pipeline write access, or environment variable access obtains the pepper. If they also have hashes, the extra protection layer may become ineffective. Verify whether pepper is genuinely used and stored separately from the database.

**T4 — Abused login endpoint.** An attacker sends high volumes of verification requests to force continuous KDF execution, saturating CPU or workers. Legitimate users cannot log in even though the database is uncompromised.

**T5 — Account enumeration.** Differences in error messages, response codes, or timing allow an adversary to determine which emails have accounts, feeding credential stuffing or phishing campaigns.

**T6 — Stolen reset token or session token.** An adversary uses a still-valid token to reset a password or continue using a session without cracking hashes.

**T7 — Overly broad authentication data read permissions.** Support, reporting, or service accounts can read the credentials table even when unnecessary for their role. When an account is compromised, hashes are extracted through legitimate paths.

**T8 — Tampered verification code or dependencies.** Someone with pipeline or dependency modification rights injects malicious code into the authentication flow to exfiltrate passwords or hashes, or bypass checks.

**T9 — Manipulated hash parameters.** A hash record is modified to contain abnormal costs or parameters, causing the parser or library to perform excessive resource-intensive work. The system must bound accepted parameters before executing the KDF.

**T10 — Disabled or altered audit logs.** A principal with database or cloud admin privileges disrupts logging to hide access, exports, or permission changes.

**T11 — Passwords leaked through logs and telemetry.** Debug logs, crash reports, analytics, or session replay capture passwords, tokens, or request bodies. This is a leak path independent of the database.

**T12 — Inconsistent handling of long passwords.** A bcrypt implementation may limit or truncate inputs by byte length. If registration, login, and migration flows handle this differently, users may experience verification failures or two different strings may be treated as the same input.

**Step 3 Output:** a list of threat scenarios, affected assets, attack paths, prerequisites, and evidence usable for verification.

## 6. Step 4 — Construct an Attack Tree

An attack tree illustrates how an adversary achieves a goal. The goal in this example is obtaining user passwords or gaining account access.

~~~mermaid
flowchart TD
    G[Goal: take over account or obtain credentials]
    G --> A[Obtain password hashes for offline guessing]
    G --> B[Obtain passwords or tokens directly]
    G --> C[Abuse authentication endpoints]
    A --> A1[Exploit application and dump database]
    A --> A2[Download backup or snapshot]
    A --> A3[Use insider or service account access]
    A --> A4[Extract hashes via exports or logs]
    B --> B1[Steal session or reset tokens]
    B --> B2[Phishing or malware on user device]
    B --> B3[Secrets or passwords exposed in logs]
    C --> C1[Credential stuffing]
    C --> C2[Online brute force]
    C --> C3[Exhaust CPU via KDF]
~~~

For each branch, document:

- Adversary prerequisites.
- Exploited component or permission.
- Data the adversary can obtain or actions they can take.
- Whether existing controls can prevent or detect it.
- An additional measure that breaks the attack path.

For example, the "download backup" branch can be blocked by private bucket policies, workload-scoped read permissions, admin MFA, object access auditing, and alerts on anomalous downloads. Encrypting backups alone still leaves risk if the adversary has both file read access and decryption key permissions. Both data access permissions and key usage permissions must be evaluated.

## 7. Step 5 — Assess and Prioritize Risks

Not all scenarios carry equal likelihood and impact. Use a simple scoring scale for comparison and discussion; do not treat scores as exact mathematical probabilities.

### Scoring Scale

**Likelihood:**

| Score | Description |
| --- | --- |
| 1 | Unlikely; requires rare conditions and strong controls exist |
| 2 | Low likelihood; attack path exists but faces significant obstacles |
| 3 | Possible; certain practical conditions can be exploited |
| 4 | Likely; attack path is fairly clear or related signals have been observed |
| 5 | Has occurred or is very easy to exploit under current conditions |

**Impact:**

| Score | Description |
| --- | --- |
| 1 | Minor impact, narrow scope, and easy recovery |
| 2 | Limited impact on a small group or a single function |
| 3 | Significant impact on many accounts or a service |
| 4 | Broad authentication data exposure, major disruption, or high-value account takeover |
| 5 | Critical impact, potentially spreading across multiple systems or causing major loss |

Initial risk score = Likelihood × Impact. Reference bands may be categorized as: 1–4 Low, 5–9 Medium, 10–16 High, 17–25 Critical. Organizations should agree on their own thresholds and weigh legal factors, personal data, blast radius, and contractual obligations.

### Example Risk Register

The scores below merely illustrate how to score prior to verifying controls in a real system.

| ID | Scenario | L | I | Score | Initial priority |
| --- | --- | ---: | ---: | ---: | --- |
| T1 | Database dump stolen, hashes guessed offline | 3 | 5 | 15 | High |
| T2 | Unauthorized backup/snapshot access | 4 | 5 | 20 | Critical |
| T3 | Pepper leaked alongside hashes | 2 | 5 | 10 | High |
| T4 | KDF abused causing CPU exhaustion | 4 | 4 | 16 | High |
| T5 | Account enumeration assisting phishing | 3 | 3 | 9 | Medium |
| T6 | Reset/session token stolen | 3 | 5 | 15 | High |
| T7 | Overly broad credentials read access | 4 | 4 | 16 | High |
| T8 | Dependency/pipeline tampered with | 2 | 5 | 10 | High |
| T9 | Malicious hash parameters causing resource consumption | 2 | 4 | 8 | Medium |
| T10 | Audit logs disabled or modified | 3 | 4 | 12 | High |
| T11 | Password/token leaked into logs | 3 | 5 | 15 | High |
| T12 | Inconsistent handling of long passwords | 3 | 3 | 9 | Medium |

After recording existing controls, re-score residual risk. Never lower a score simply because a control is written in documentation; require evidence that it is deployed and operating.

## 8. Step 6 — Select Controls

For each risk, combine prevention, detection, and response. Do not rely on a single control.

| Scenario | Prevention | Detection | Response |
| --- | --- | --- | --- |
| T1 — Database dump | Dedicated KDF, unique salt, least privilege, data and backup encryption | Audit bulk queries, exports, unusual connections | Contain accounts, evaluate hashes, risk-based password reset, revoke sessions |
| T2 — Exposed backup | Private bucket, workload-scoped permissions, encryption and key control | Object access audit, policy-change and anomalous download alerts | Revoke sharing permissions, preserve evidence, identify affected files and accounts |
| T3 — Exposed pepper | Store outside DB in secret manager/HSM, separate usage and read rights | Secret access audit, non-workload access alerts | Assess key, rotate per compatibility plan, handle affected hashes |
| T4 — KDF DoS | Rate limits, concurrency caps, bounded queues, timeouts | Monitor in-flight verifies, CPU, queue, p95/p99 | Throttle traffic, block abusive sources, scale in a controlled manner |
| T5 — Enumeration | Generic error messages, consistent handling, dummy hash where appropriate | Monitor bulk email probing and anomalous timing patterns | Limit sources, heighten monitoring, handle harvested account data |
| T6 — Exposed token | High-entropy tokens, short TTL, one-time reset tokens, secure cookies | Audit token issuance/usage and anomalous logins | Revoke tokens/sessions, reset passwords, verify activity post-exposure |
| T7 — Over-broad permissions | Least privilege, role separation, recertification, dedicated service accounts | Access reviews, audit reads of credentials table | Revoke permissions, investigate prior access, verify active grants |
| T8 — Supply chain/pipeline | Managed dependencies, protected pipelines, release reviews and approvals | Monitor dependency, artifact, and deployment permission changes | Halt release, isolate runners, rotate potentially accessed secrets |
| T9 — Malicious parameters | Parser with allowlist and cost/memory/time limits | Alert on hash parse errors or out-of-range parameters | Quarantine records, investigate modification source, protect endpoint |
| T10 — Audit tampering | Separate log permissions, centralized/immutable storage, change controls | Alert when log shipping stops or policies change | Preserve remaining sources, restore logging, expand investigation |
| T11 — Log leakage | Redaction, never log passwords/tokens/sensitive request bodies | Log scanning and sensitive-data testing | Restrict access, purge per procedure, revoke affected tokens/credentials |
| T12 — Long input | Explicit byte rules, reject instead of silent truncation, migration compatibility | Boundary testing, monitor version-specific verification failures | Support resets or migration for affected cohorts |

### Minimum Security Requirements to Verify

**Password storage:** use a dedicated algorithm such as Argon2id, bcrypt, scrypt, or PBKDF2 with an appropriate configuration; prioritize selection according to current policies and recommendations. Do not use standalone MD5 or SHA-256 to store passwords. Each password has a unique, random salt stored alongside the hash.

**Parameters:** store sufficient metadata to verify and upgrade; benchmark on production-equivalent hardware; bound parameters read from hashes so modified records cannot demand arbitrary cost.

**Pepper:** use only with an explicit design; store the secret separately from the database, control permissions, and maintain a rotation procedure. Do not treat pepper as mandatory in every architecture.

**Login:** protect with HTTPS, rate limiting, concurrency limits, and error messages that do not reveal account existence. Require MFA or step-up verification based on risk level.

**Sessions and recovery:** reset tokens must be short-lived and single-use; sessions/refresh tokens must be revocable after reset or incident; never log tokens.

**Permissions and backups:** databases, replicas, backups, snapshots, secret managers, and KMS must have owners, least privilege, auditing, and periodic reviews.

**Monitoring:** track queries reading authentication data, exports, snapshots, IAM changes, secret access, and log stream interruptions.

## 9. Step 7 — Translate Risks into Requirements and Test Cases

Each control must be expressed as a verifiable requirement. Avoid unmeasurable requirements such as "the system must be secure" or "the database must be well protected."

### Example Requirements

| ID | Requirement | Verification method |
| --- | --- | --- |
| RQ-01 | Each password has a unique random salt | Create two test accounts with the same password; confirm hashes differ and both verify |
| RQ-02 | Hashes use approved KDF and parameters | Inventory hash metadata and compare against creation configuration |
| RQ-03 | API does not log passwords, hashes, or tokens | Use synthetic canary data; inspect logs, traces, crash reports, and analytics |
| RQ-04 | Application principal reads only fields needed for verification | Export grants and test access using a test account |
| RQ-05 | Endpoint enforces concurrency and rate limits | Send controlled load tests; confirm bounded queue and overload responses |
| RQ-06 | Login errors do not disclose account existence | Compare response bodies, status codes, and timing distributions across cases |
| RQ-07 | Reset tokens are single-use and expire | Attempt token twice or after expiration; confirm subsequent attempts are rejected |
| RQ-08 | Sessions can be revoked after reset or incident | Create test session, revoke it, and confirm old token is no longer valid |
| RQ-09 | Backups are non-public and access-audited | Inspect policies, download permissions, and object access logs |
| RQ-10 | Permission changes and audit loss trigger alerts | Generate test events in an authorized environment; confirm alerts reach the right recipients |
| RQ-11 | Parser rejects out-of-range KDF parameters | Test synthetic hashes with malformed or out-of-bounds metadata |
| RQ-12 | Long passwords handled consistently across all flows | Byte-boundary tests with ASCII and Unicode across registration, login, change, and reset |

### Testing Must Use Synthetic Data

For example, create a suite of test accounts with synthetic passwords having these traits:

- A short ASCII password meeting policy.
- A long passphrase within algorithm limits.
- A Unicode password whose byte length exceeds its character count.
- Two accounts sharing the same password to verify salting.
- A low-cost test hash to verify rehashing.
- A malformed hash or one with out-of-bounds parameters to test the parser.

Do not place production hashes into test fixtures or send user data to public benchmark services. If backup procedures must be tested, create a dummy database containing only test accounts.

## 10. Step 8 — Plan Implementation and Monitoring

The threat model must be updated as the system evolves. Every remediation action needs an owner, due date, priority, and evidence.

| Priority | Example action | Appropriate owner | Completion evidence |
| --- | --- | --- | --- |
| P0 | Revoke confirmed-exposed credentials/tokens; close unauthorized access paths | Incident response and service owner | Revocation logs, tests confirming old tokens fail |
| P1 | Narrow read permissions on databases, backups, and secrets | DBA, IAM, cloud owner | Before/after grants/policies, access test results |
| P1 | Enable auditing for credential reads, exports, snapshots, and secret access | DBA, cloud/security operations | Test events appearing in SIEM |
| P1 | Strip passwords/tokens from logs and telemetry | Application owner | Sample log inspection and canary tests |
| P1 | Benchmark and validate KDF parameters | Authentication owner, security | Benchmark report and approved configuration |
| P2 | Migrate legacy hashes and complete rehash-on-login | Authentication engineering | Account counts by format, migration tests |
| P2 | Improve reset/session revocation | Identity engineering | Token expiry, one-time use, and revocation tests |
| P2 | Conduct database/backup leak tabletop exercises | Security and operations | Exercise timeline, detection time, and scoping |

### Monitoring Metrics

- Percentage of accounts using approved algorithms and parameters.
- Count of remaining legacy hashes and age of that account cohort.
- Password verification p95/p99, CPU, concurrency, and queue depth.
- Percentage of authentication data read queries attributable to a principal and source.
- Percentage of backups/snapshots with an owner, policy, and access auditing.
- Time from anomalous event to alert and to containment.
- Session/token revocation time during drills.
- Count of secrets or credentials detected in logs, pipelines, and artifacts.
- Count of privileged permissions or overdue access review exceptions.

Metrics must avoid containing passwords, hashes, salts, peppers, tokens, or API keys. Use aggregated counts and minimized identifiers when event correlation is needed.

## 11. Threat Model Record Template

Create a record following the template below. Each section must contain concrete details or be marked "unverified" alongside the person responsible for finding the answer.

~~~text
System name:
Model version:
Assessment date:
Participants:
System owner:

1. Objectives and scope
   - In-scope features:
   - Out-of-scope features:
   - Assessed environment:

2. Architecture and data flows
   - Components:
   - Password flow:
   - Password hash flow:
   - Backup flow:
   - Pepper/secret flow:
   - Trust boundaries:

3. Assets and classification
   - Asset:
   - Owner:
   - Sensitivity level:
   - Storage location:

4. Actors and assumptions
   - Actor:
   - Capabilities:
   - Verified assumptions:
   - Unverified assumptions:

5. Threat scenarios
   - ID:
   - Adversary objective:
   - Attack path:
   - Affected assets:
   - Prerequisites:
   - Existing controls:

6. Risk assessment
   - Likelihood:
   - Impact:
   - Risk score:
   - Scoring rationale:
   - Residual risk:

7. Remediation plan
   - Prevention:
   - Detection:
   - Response:
   - Owner:
   - Due date:
   - Evidence:

8. Testing and verification
   - Test case:
   - Result:
   - Open issues:

9. Approval and updates
   - Approver:
   - Accepted risks:
   - Next review date:
   - Triggers for early review:
~~~

Do not store real password hashes, peppers, tokens, or usable authentication data in this record. If referencing sensitive evidence is required, use a record identifier and a path in an access-controlled repository.

## 12. Complete Example of One Scenario

**ID:** T2 — Unauthorized access to database backups.

**Assets:** Backups containing emails, password hashes, salts, KDF metadata, and partial account info.

**Actor:** An Internet attacker who compromises the credentials of a service account with object storage read access.

**Attack path:** Workload credentials leak in a pipeline; the adversary uses that identity to list buckets, download backups, and exfiltrate the data. They then attempt offline password guessing using the hashes.

**Prerequisites:** Service account has backup read permissions; credentials remain valid; bucket is not restricted by workload or network conditions; object access audits are not monitored promptly.

**Impact:** Hashes for many accounts can be guessed; emails and metadata can aid phishing; if backups contain other tokens or secrets, blast radius expands.

**Preventive controls:** Separate backup roles from application read roles; scope bucket and object prefix permissions; use short-lived workload identities; never store long-lived secrets in pipelines; encrypt backups with separate key management; minimize unnecessary data in exports.

**Detective controls:** Object download audits, alerts on bulk listing/downloads, alerts on credentials used from unfamiliar workloads, KMS decrypt monitoring, and detection of log pipeline disruptions.

**Response:** Revoke credentials, lock or restrict bucket permissions, preserve audit logs, identify accessed objects and time windows, evaluate hashes and tokens inside backups, revoke affected sessions/tokens, and mandate risk-based password resets.

**Testing:** Use a test bucket and synthetic data; verify unauthorized principals cannot download objects; perform an authorized download from an approved workload; confirm logs and alerts accurately record identity, object, timestamp, and size.

**Residual risk:** If audit logs have gaps during a time window, it is impossible to prove no downloads occurred. Document this gap in the report, identify alternative log sources, and improve immutable log storage.

This scenario illustrates that backup encryption, password hashing, and access control solve different problems. A KDF increases guessing cost once hashes are obtained; encryption protects stored data when decryption rights are absent; IAM and auditing restrict and record who can read copies. All these layers must work together to reduce both the probability of data exposure and the impact when a single control fails.

## 13. Project Acceptance Criteria

A threat model is ready for handover when:

- [ ] Scope and architecture are confirmed by the owner or have an explicit list of assumptions.
- [ ] Assets include password hashes, salts, pepper if present, reset/session tokens, backups, and audit logs.
- [ ] Registration, login, password change/reset, and backup flows are described.
- [ ] Trust boundaries and identities with access are marked.
- [ ] At least five concrete threat scenarios exist, including offline guessing and endpoint abuse.
- [ ] Each scenario includes prerequisites, attack path, assets, and consequences.
- [ ] Risk scores include rationale and assumptions; residual risk is documented separately.
- [ ] Every high-priority risk has preventive, detective, or responsive controls.
- [ ] Key controls have verification requirements or test cases.
- [ ] Actions have owners, due dates, and expected evidence.
- [ ] The record contains no real passwords, hashes, peppers, or tokens.
- [ ] A next review date and triggers for early review are defined.

## 14. Extension Exercises

After completing the baseline model, select one of the following changes and update the documentation:

**Scenario A — Migrating from bcrypt to Argon2id.** The system has many legacy accounts, some bcrypt hashes use low cost, and some passwords approach the input length limit. Analyze compatibility risks, rehash-on-login, forced resets, and how to measure migration progress.

**Scenario B — Adding pepper.** The team wants to add pepper to reduce impact if only the database leaks. Define the new threat model, secret manager permissions, combined access possibilities, rotation plan, and consequences if the secret manager is compromised.

**Scenario C — Login spike.** A credential stuffing campaign generates high volumes of concurrent verification requests. Evaluate KDF DoS, rate limiting, queues, concurrency, MFA, and scaling capacity.

**Scenario D — Mistakenly shared backup.** A snapshot may have been accessible to an external account for 24 hours, but audit logs are partially missing. Determine what can be concluded, evidence to preserve, account scope, and how to handle hash/token risks.

For each scenario, update data flows, actors, scenarios, risk scores, controls, test cases, and residual risk. Do not merely append a row to the risk register; architectural changes can introduce new trust boundaries or attack paths.

## 15. Self-Assessment Questions

1. Why can a salt be stored alongside the password hash in the database and still remain useful?
2. What extra protection layer does pepper provide, and why must it be separated from the database?
3. Why does login rate limiting fail to prevent offline guessing?
4. What attack paths can an unowned service account create?
5. Why does backup encryption not replace read-access controls and auditing?
6. If the login endpoint slows down under load, what factors should be measured before reducing KDF cost?
7. Does rehash-on-login resolve cases where a password was already guessed after a database leak?
8. When must a threat model be updated?

**Answer hints:** Salt gives each password a distinct hash input and thwarts precomputed lookup tables; salt is not a secret key. Pepper is an extra secret that can reduce hash usability when only the database leaks, though if pepper is also stolen this benefit drops sharply. Rate limiting only restricts online requests to the service; an attacker with a copy of hashes can guess offline. An unowned service account may retain read permissions to databases, backups, or secrets without anyone reviewing them. Backup encryption does not stop someone with valid decryption rights or compromised credentials from accessing data. When an endpoint slows down, measure KDF time, database queries, CPU throttling, concurrency, queues, RAM, p95/p99, and actual traffic. Rehash-on-login upgrades storage using the same password; if the password may have been guessed, a new password must be set. The model must be updated whenever architecture, data, algorithms, permissions, dependencies, adversaries, or operational requirements change.

## 16. Finalizing and Maintaining the Model

A threat model is a living document. After completing the project, record the version, owner, assessment date, unverified assumptions, risk acceptance decisions, and open action items. Feed critical requirements into the development backlog and release checklists; integrate detection signals into dashboards and on-call runbooks.

Review the model upon changes to KDF algorithms or parameters, adding pepper, changing databases or cloud providers, modifying reset/session flows, expanding vendor access, altering deployment pipelines, or after a credential incident. If a critical assumption is proven false, update the related attack paths and risk scores.

The final project deliverable is not merely diagrams or a STRIDE table. It is a traceable set of decisions: what data needs protection, who can access it, which paths an adversary could take, which controls prevent or detect that behavior, and what evidence proves the controls are working. By tying the threat model to concrete requirements, tests, and owners, the team can maintain secure password hashing across the entire system lifecycle.
