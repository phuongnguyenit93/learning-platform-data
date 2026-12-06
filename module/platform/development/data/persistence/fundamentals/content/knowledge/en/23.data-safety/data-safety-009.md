# Protecting Backups and Copies Used for Testing

A system can encrypt connections to its production database, enforce strict access controls, and maintain complete logs, yet still drop a backup file containing every customer into a publicly downloadable bucket. Or a development team might copy the production database into a test environment with shared accounts and accidentally send real emails to customers. These incidents demonstrate that **backups and test copies** are independent risk surfaces—they are not automatically protected merely because the source database is secure.

Backups enable recovery from hardware failure, human error, accidental deletion, ransomware, and bad deployments; they can live a long time, reside in multiple places, and retain records already deleted from the primary system. Test copies help reproduce bugs, measure performance, and verify schema migrations; yet copying real data into less protected environments can open paths to unauthorized access, secret leaks, policy violations around data usage, or unintended external side effects.

This lesson belongs to the **Data Safety** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. It links security with Java persistence: data models and schemas, transactions and durability, connection management, backup/restore, schema evolution, authorization, error handling, and operations. The focus is protecting data **before, during, and after** creating copies, while proving recoverability and test-data quality.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **backups**, **replicas**, **snapshots**, **database dumps**, **test clones**, and **synthetic data**.
2. Identify risks to confidentiality, integrity, availability, and recoverability of backup copies.
3. Design multi-layered protection: least privilege, encryption, key management, environment isolation, immutable backups, and monitoring.
4. Define **RPO**/**RTO** targets and distinguish a successful backup job from a successful restore.
5. Explain differences among logical backups, physical backups, snapshots, and point-in-time recovery (PITR).
6. Design a test-copy pipeline: **isolate → strip/transform sensitive data → verify → grant access**.
7. Distinguish masking, pseudonymization, anonymization, tokenization, and synthetic data; recognize re-identification risks.
8. Preserve referential integrity and test usefulness without bringing unnecessary sensitive data into test environments.
9. Establish backup verification, restore drills, retention limits, and incident response workflows.
10. Evaluate practical PostgreSQL and Java examples, applying them only after verifying policies and permissions in real environments.

## 2. Why Are Data Copies Assets with Independent Risks?

Suppose a system has `customers`, `orders`, `payments`, and `audit_logs` tables. Application users can view only their own orders, whereas a physical backup file can contain **every** table, including closed accounts and metadata never exposed via the API.

~~~text
                Production
          PostgreSQL + Java app
                    |
         +----------+-----------+
         |          |           |
         v          v           v
  Backup/PITR    Read replica   Test clone
  multi-day      near real-time created on demand
         |          |           |
   Long-term     read queries   CI, QA, developers
    storage      or HA          other environments
~~~

The three branches serve distinct roles:

| Form | Goal | Notable risks |
|---|---|---|
| **Backup** | Recover when data or infrastructure is lost or corrupted | Unauthorized file reads, deletion/encryption by attackers, corrupt backups, lost decryption keys |
| **Read replica** | High availability or read scaling | Bugs/accidental deletes on primary replicate immediately; replication does not replace backups |
| **Test clone** | Development, testing, benchmarking, bug reproduction | Production data leaking to weakly controlled environments; tools firing real emails/webhooks |
| **Snapshot** | Point-in-time capture of volume/VM/DB per provider mechanism | Lack of application consistency, broad snapshot permissions, cross-account copying |
| **Logical dump** | Extracting schema and rows via SQL/logical formats | File may hold all PII, schemas/roles, stale data, or omit cluster-wide objects |

**The easier a copy is to access for daily work, the more strictly you must govern which data may exist inside it.** Production backups preserve completeness for recovery; test environments usually only need representative data characteristics, not real user identities.

### 2.1. Protection Covers More Than "Not Being Stolen"

A secure backup system must uphold:

- **Confidentiality:** unauthorized parties cannot read backups or test copies.
- **Integrity:** backup contents are not tampered with, forged, or silently corrupted.
- **Availability:** required copies remain reachable when the primary database fails or is attacked.
- **Recoverability:** a correct, usable state can be restored within required time bounds.
- **Accountability:** knowing who created, downloaded, restored, shared, transformed, and deleted copies.
- **Data minimization:** test copies exclude real information unnecessary for test objectives.

Encryption addresses only part of confidentiality; it **does not guarantee** backups are uncorrupted, restore tools can read them, decryption keys still exist, or authorized users did not copy data out.

## 3. Data Mapping and Threat Modeling

Before buying backup tools or writing scripts, know **what data is copied, where it travels, who uses it, and how long it persists**.

A minimum inventory should capture:

| Attribute | Example questions |
|---|---|
| Source | Which PostgreSQL primary? Which databases, schemas, and tenants? |
| Sensitivity | PII, financial records, tokens, password hashes, access logs, business data? |
| Copy type | Full backup, WAL archive, logical dump, snapshot, test clone? |
| Owner | Which team owns the source, decryption keys, and recovery? |
| Location | Which region, bucket, account, environment, device, or vendor? |
| Access | Who can read, download, export, restore, alter retention, or delete? |
| Lifecycle | When is it created, how long retained, auto-expired or under legal hold? |
| Dependencies | Does recovery require sequences, roles, extensions, WAL, schema versions, app keys? |
| Recoverability | Target RPO/RTO and date of last restore drill? |
| Test conditions | Is production-derived data allowed? What masking must run before access? |

### 3.1. Common Attack Paths and Operational Failures

1. **Public or misconfigured backup ACLs:** a bucket or file share granting overly broad read access.
2. **Compromised backup account:** attacker obtains credentials allowed to read/delete/shorten retention.
3. **Malware inside the same trust boundary:** ransomware destroys both primary data and writable backup targets.
4. **Unprotected encryption keys:** encrypted backups stored alongside keys in the same compromised vault/account.
5. **Leaks on developer laptops or CI:** real dumps sitting in working directories, CI artifacts, or personal machines.
6. **Leaks via test environments:** demo accounts, BI tools, email gateways, webhooks, or logs inadvertently processing PII.
7. **Unrecoverable backups:** corrupted files, missing WAL segments, missing keys, missing extensions, or incompatible DB versions.
8. **Copy sprawl:** clones scattered across accounts/tenants with no tracking of locations or expiration.
9. **Incomplete deletion:** data erased in production surviving inside snapshots, dumps, caches, and test copies.
10. **Supply-chain exposure:** unvetted restore scripts or masking jobs leaking data to logs or external endpoints.

### 3.2. Trust Paths Must Have Explicit Boundaries

~~~mermaid
flowchart TD
    P["Production DB: authoritative data"] --> B["Backup job inside controlled boundary"]
    B --> S["Encrypted backup store, narrow access, retention/immutability"]
    S --> R["Isolated restore zone for recovery testing"]
    P --> C["Restricted clone-processing enclave"]
    C --> M["Mask/minimize + data-leak checks"]
    M --> T["Approved test environment"]
    T --> D["Expire and clean up copies on schedule"]
~~~

What must be avoided is a direct arrow from production backups onto developer laptops or open test systems without approval, classification, and sensitive-data scrubbing.

## 4. Choosing a Backup Strategy by Risk and Recovery Targets

Merely keeping a dump file is not enough to recover from every incident. Understand what each backup protects and what gaps remain.

### 4.1. RPO and RTO

- **RPO – Recovery Point Objective:** maximum acceptable data loss, typically expressed as a time window.
- **RTO – Recovery Time Objective:** target time to restore a service to defined operational readiness after an incident.

Example: a daily full backup at 00:00 without WAL/PITR. If the system fails at 17:00, the newest backup misses 17 hours of changes. A 5-minute RPO **cannot be met** by daily backups alone.

If restoring a 2 TB database takes hours, even a brand-new backup misses a 15-minute RTO. Account for all phases:

~~~text
Actual RTO ≈ detection + recovery decision
           + infrastructure provisioning + key retrieval + data restore
           + log replay + migrations/verification + traffic cutover
~~~

This breakdown illustrates operational phases, not a formal estimation formula. RPO/RTO are **targets** that must be proven via drills using realistic data volumes and resources.

### 4.2. Common Backup Types

| Type | Mechanism | Best suited for | Limitations |
|---|---|---|---|
| **Logical backup** | Exports schema/rows via tools like `pg_dump` | Logical data transfer, table/schema recovery, migration tests | Large restores can be slow; no PITR from dumps alone |
| **Physical/base backup** | Copies physical cluster data via DBMS protocol/tools | Large cluster recovery paired with WAL/PITR | Tied to DBMS, major version, and storage layout |
| **Infrastructure snapshot** | Captures volume/DB state via cloud platform | Fast recovery in compatible architectures | Must verify application/multi-volume crash consistency |
| **WAL/log archive** | Archives change records after a base backup | Recovering to a chosen point in time | Requires unbroken base backup + log chain and valid recovery config |
| **Replica** | Continuously replays changes from primary | HA and read scaling | Logic bugs or `DELETE`s replicate directly |

### 4.3. Logical and Physical Backups Are Different Contracts

In PostgreSQL, `pg_dump` creates a logical copy of **one database** from a consistent snapshot as supported by the tool. It does not automatically include cluster-wide objects such as roles or certain global settings; restores may need extensions, grants, and environment config applied separately.

`pg_basebackup` creates a physical base backup at the PostgreSQL cluster level; paired with WAL archiving, it enables PITR. **Never treat `pg_dump` as a natural drop-in substitute for base backups + WAL** when point-in-time recovery is required.

Filesystem snapshots across multiple volumes may require coordination to achieve database consistency; taking a data-volume snapshot and a WAL-volume snapshot at different moments does not automatically yield a valid restore. Follow DBMS/platform-documented mechanisms.

### 4.4. Transactional Consistency Does Not Equal Cross-System Business Consistency

A PostgreSQL snapshot may be internally consistent while the application also depends on:

- Object storage holding attachments.
- Message brokers holding events.
- A separate payment service's database.
- Search indexes and read projections.
- Encryption keys or secrets of different versions.

If components restore to different points in time, cross-system business state requires reconciliation. Document **per-resource recovery points** and application-level recovery plans. Local DB transactions do not automatically turn multiple systems into one atomic backup.

## 5. Designing Backup Protection Layers

### 5.1. Multiple Copies and Fault-Domain Separation

A common principle keeps multiple copies across distinct failure domains (such as variants of **3-2-1**: three copies, two media types, one off-site). Depending on risk, add **offline/immutable** copies and regular restore drills.

What matters is not counting files, but ensuring **no single incident destroys all copies**:

- One compromised account cannot delete both production and every backup.
- One region outage does not wipe out all backup storage.
- One accidental delete or ransomware attack cannot destroy all replicas/backups.
- One deleted encryption key does not render every backup undecryptable.

Copying one file under three names inside the same bucket, account, and delete permissions **does not isolate risk**.

### 5.2. Immutability and Tamper/Deletion Resistance

Some storage systems support **object lock/WORM**, retention locks, or immutable snapshots. Used properly, they block modifying or deleting backups before policy expiration.

Evaluate:

- Who can create and alter retention policies?
- Can the same compromised admin shorten or remove the lock?
- Are immutable copies stored in a separate account/trust zone?
- Does the immutability duration align with data retention and deletion obligations?
- What are the storage costs, legal hold overrides, and end-of-life disposal processes?

Never equate OS-level `read-only` permissions with WORM when a compromised account can change permissions, break locks, or delete the underlying volume.

### 5.3. Encryption in Transit and at Rest

Protect every stage:

~~~text
DB --encrypted transport--> backup process
   --encrypted transport--> backup storage
   --encryption at rest--> stored backup
   --TLS + access control--> restore environment
~~~

You can rely on platform-managed backup/storage encryption, client-side encryption, or both—balancing performance, restore mechanics, and key operations.

**Important:** a plaintext dump sitting temporarily on disk before encryption and upload can still leak via temp volumes, logs, crash dumps, or CI artifacts. Prefer direct controlled export–encrypt–stream pipelines, or ensure plaintext staging sits on encrypted, tightly permissioned storage with policy-driven secure cleanup.

### 5.4. Key Management Is Part of Recoverability

An encrypted backup cannot be recovered if:

- The key or key version was deleted.
- The restore identity lacks permission to invoke decryption during an emergency.
- The key store shares the same failure domain as production.
- Key rotation broke access to older backups.
- Nobody available holds emergency recovery authorization.

Put in place:

1. KMS/HSM or appropriate key management infrastructure.
2. Least-privilege separation among backup creation, key administration, and recovery.
3. Tracking which key ID/version protects each backup set.
4. Emergency break-glass key access runbooks and decryption restore drills.
5. Rotation/re-encryption and key retention aligned with backup lifespans.
6. Auditing of unusual key-usage operations.

**Rotating a key alias does not automatically re-encrypt older ciphertexts.** Understand the exact envelope encryption and key-versioning behavior of your platform.

## 6. Separation of Duties, Isolation, and Audit Trails

### 6.1. Roles to Separate

| Role | Needed permissions | Permissions to avoid |
|---|---|---|
| Backup writer | Read target source, write to designated backup store | Deleting entire backup history, public sharing, disabling audits |
| Backup verifier | Read metadata/checksums, run authorized integrity checks | Altering retention or moving data to uncontrolled environments |
| Restore operator | Restore to approved targets, use keys via controlled flow | Ad-hoc restoring production data onto laptops |
| Test data sanitizer | Read clones inside isolated enclave for masking | Granting direct access to developers before sanitization |
| Developer/QA | Access sanitized datasets scoped to work | Reading production backup files or decryption keys |
| Security/auditor | Inspect policies, logs, permissions, and control status | Default access to read all raw customer data |

This is **risk-based separation of duties**, not a mandate that small teams hire six separate people. Even in small teams, high-risk actions require approvals, auditing, and temporary elevation.

### 6.2. Backup Operators Are Not Automatically Superusers

Permissions required for logical backups differ from physical backups or managed DB snapshots. Never grant superuser or ownership of every object just "to make the script work quickly".

Determine the exact backup type, tool, and minimal privileges needed. When a tool requires elevated rights:

- Use a dedicated service identity with a managed credential lifecycle.
- Restrict source networks, target storage, and time windows.
- Audit usage and alert on credentials used outside scheduled jobs.
- Keep passwords out of CLI arguments, source code, and logs.
- Rotate and revoke credentials promptly when retired.

### 6.3. Keep Credentials Out of Artifacts and Logs

Patterns to avoid:

~~~text
Wrong: writing connection URIs with passwords into a backup README.
Wrong: hardcoding DB passwords and encryption keys in Git-committed scripts.
Wrong: printing all environment variables when a backup job fails.
Wrong: uploading dumps alongside .env or secret configs to CI artifacts.
Wrong: placing backups inside a web server directory for "easy download".
~~~

With PostgreSQL CLI tools, use platform-provided authentication (such as protected passfiles/secret stores or workload identities) rather than passing passwords exposed in shell history.

### 6.4. Actions That Must Be Audited

Record structured metadata (never PII payloads):

- Who triggered or requested a backup or test clone.
- Source, destination, classification, and stated purpose.
- Timestamp, backup ID, tool/schema version, and retention policy.
- Read, download, share, ACL change, and retention change operations.
- Decryption key usage and restore executions.
- Sanitization outcomes and test-release approvals.
- Expiration dates, actual deletion dates, and restore drill outcomes.
- Failed or anomalous access attempts.

Audit logs themselves require retention, restricted read access, and tamper protection. If logs contain sensitive paths or identifiers, classify and protect them accordingly.

## 7. PostgreSQL Backup Workflows: Technical Illustrations, Not Complete Runbooks

The commands below are **illustrative only** in authorized environments. Never run them against production without verifying backup strategy, destination paths, permissions, disk capacity, sensitive data handling, and runtime impact.

### 7.1. Logical Backup of a Single Database

Example `pg_dump` executed in a managed backup terminal:

~~~bash
pg_dump \
  --dbname="service_db" \
  --format=custom \
  --no-owner \
  --no-acl \
  --file="/secure-backups/service-db.dump"
~~~

Prerequisites before running:

- Connect to the right host/port/identity via secure configuration; `--dbname` here is illustrative.
- `/secure-backups` must have tight permissions, encrypted storage, and controlled transfer to the backup store.
- The dump file remains **sensitive production data until sanitized**, even without owner/ACL info.
- `--no-owner` and `--no-acl` affect ownership/privilege restoration, **not** customer data sanitization.
- Custom-format dumps work with `pg_restore` yet do not enable PITR like base backups + WAL.
- `pg_dump` omits cluster-wide roles/global objects; handle them separately if restores require them.

`--no-owner --no-acl` helps when restoring into another environment with different roles, yet is **not the default choice for production recovery backups** if exact privileges must be preserved. Distinguish production-recovery backups from test-source dumps.

### 7.2. Verifying Manifests and Format

For custom-format dumps, inspect the table of contents:

~~~bash
pg_restore --list "/secure-backups/service-db.dump"
~~~

This checks archive readability; it **does not prove** all data blocks restore cleanly, constraints hold, or applications run. Also store checksums, sizes, backup IDs, timestamps, and tool versions in a protected manifest.

Checksums detect accidental byte corruption between creation and check; they **do not prove authenticity** if an attacker can modify both dump and checksum. For stronger threat models, use signed manifests or integrity controls a single backup account cannot forge.

### 7.3. Restoring into an Isolated Environment

Illustrative command after provisioning a **new, approved, isolated** target database with proper permissions:

~~~bash
pg_restore \
  --dbname="isolated_restore_db" \
  --no-owner \
  --no-acl \
  "/secure-backups/service-db.dump"
~~~

**Warning:** run only after verifying the target. A dump contains sensitive objects and data; restoring can create objects, extensions, or trigger DB behaviors depending on contents and environment. Restore only trusted backups into controlled targets using least-privileged roles. Never carelessly pass `--clean` or `--create`, or target a database shared with others without verifying targets and side effects.

Restrict outbound network egress from the restore zone so jobs, triggers, extensions, or apps cannot transmit real data externally. Successful restore execution is just step one: verify schemas, row counts, constraints, app data, privileges, and service startup.

### 7.4. PITR and Transaction Logs

When recovery close to an incident is required (e.g., before an accidental delete), PostgreSQL typically needs a **valid base backup plus the required WAL chain**:

1. Take consistent base backups using supported tools/mechanisms.
2. Archive/stream sufficient WAL segments from the base backup through the target recovery point.
3. Protect and monitor **both base backups and WAL**, not dumps alone.
4. Select the exact target timestamp, LSN, or timeline for the incident.
5. Rehearse recovery verifying expected data appears and erroneous writes remain excluded.
6. Define clearly when recovered instances may accept writes again, and resynchronize replicas/search afterward.

Never claim "zero RPO" simply because WAL archiving or replication is on. Measure archive lag, potential segment gaps, failure domains, and rehearsal results.

## 8. Recoverability Must Be Tested Regularly

**A green backup job does not prove a backup can restore.** Files can write every byte yet fail recovery due to missing keys, missing cluster roles, WAL gaps, DBMS version mismatches, or insufficient target disk space.

### 8.1. Restore Drill Procedure

A drill typically follows:

1. Pick a scenario: total DB loss, dropped table, botched migration, region outage, or ransomware.
2. Select target recovery point and backup set matching RPO/RTO.
3. Provision an **isolated** restore environment incapable of writing back to production.
4. Obtain keys and credentials through approved break-glass procedures.
5. Restore base/logical backups and replay WAL if applicable.
6. Verify integrity, constraints, row counts, schema, and privileges.
7. Boot the Java application/sample queries inside the isolated zone.
8. Reconcile business data: sample orders, balances, statuses, and linked files.
9. Measure actual recovery point and elapsed time; log every blocker.
10. Clean up temporary environments/dumps per policy, archiving a report containing only safe metadata.

### 8.2. SQL-Level Restore Differs from Application-Level Restore

`pg_restore` can exit 0 while the Java service still fails because of:

- Missing extensions or functions.
- Divergent roles/privileges compared to production.
- Incompatible schema and application versions.
- Out-of-sync sequences after special imports.
- Missing referenced files in object storage.
- Missing application-level encryption keys.
- Transactional outbox rows needing replay after recovery.
- Search indexes/caches out of sync with DB version.

Therefore, verification must include **representative business flows**, not merely `pg_restore` exiting 0.

### 8.3. Metrics to Monitor

| Metric | Question answered |
|---|---|
| Last successful backup age | How long since the last good backup? |
| Backup coverage | Are all critical sources protected? |
| Backup size/throughput | Any unexpected spikes or drops? |
| Integrity verification failures | Which backup sets are corrupt or fail checksums? |
| WAL archive lag/gaps | Are any segments missing from the recovery chain? |
| Last successful restore drill age | When was recovery last genuinely proven? |
| Measured recovery point/time | What RPO/RTO are actually achieved? |
| Key access failures | Are any backups undecryptable? |
| Restore validation failures | Did queries, constraints, or app checks fail? |
| Unexpected backup downloads | Is anyone accessing backups anomalously? |

A backup silent for days should fire alerts before production fails. Counting files is insufficient; measure against **expected schedules and proven recoverability**.

## 9. Why Test Environments Should Never Receive Raw Production Data

Test data balances two goals:

- **Realistic enough** to test queries, edge cases, migrations, constraints, distributions, and performance.
- **Never exposing real data** outside approved purposes and protection zones.

A raw production copy can carry names, emails, phone numbers, addresses, transaction histories, health details, payment info, login tokens, password hashes, and forgotten free-text notes.

Test environments typically carry higher exposure risk than production:

- Developers, QA, contractors, or CI systems hold broader permissions.
- Verbose SQL/debug logging is common; snapshots and artifacts proliferate automatically.
- Test accounts receive lighter monitoring and use long-lived credentials.
- Data gets copied to laptops, container volumes, temporary DBs, or staging services.
- Tests may fire real emails, SMS, webhooks, push notifications, or invoices.
- Test runs spawn secondary backups, caches, search indexes, and exports.

Hence the primary rule: **never use real data when synthetic data or fixtures suffice for the test**.

### 9.1. Test Data Options

| Option | Strengths | Watchouts |
|---|---|---|
| **Handcrafted fixtures** | Small, clear, deterministic assertions | May miss edge cases and real production distributions |
| **Synthetic data** | Zero real data required; scalable to any size | Must accurately model distributions, FKs, lengths, NULLs, correlations |
| **Sanitized subset** | Mirrors parts of schema and distributions | Small samples can miss rare bugs; re-identification risk remains |
| **Thoroughly masked clone** | Useful for complex migration/performance tests | Raw staging path must stay strictly restricted; masking must be verified |
| **Raw production clone** | Maximum realism | Severe risk; consider only exceptionally with prod-grade controls, formal approval, and short TTL |

Specifically, **masking a few columns does not automatically make data anonymous**. Transaction histories, locations, timestamps, and rare attribute combinations can still single out individuals.

### 9.2. Commonly Overlooked Data Locations

Sensitive data extends far beyond `users.email`. Audit:

- `orders.shipping_address`, recipient names, phone numbers.
- Free-text columns: `notes`, `support_message`, `error_detail`.
- `JSONB` columns with nested objects, image links, or attachments.
- Authentication artifacts: password hashes, session tokens, refresh tokens, API keys, OAuth credentials.
- Audit logs, IP addresses, user agents, location/timestamp histories.
- Search parameters, chat transcripts, and URLs containing tokens.
- Outbox/inbox tables, message payloads, job queues, dead-letter queues.
- Redis caches, search indexes, and exports/analytics tables.
- Tenant metadata, customer codes, and identifiers joinable against external datasets.

A test clone that "masked only the `customers` table" can still leak every name and address inside `orders` or support notes.

## 10. Masking, Pseudonymization, Anonymization, and Tokenization

These terms are not interchangeable; risk reduction depends on whether identities can be linked or recovered in real context.

### 10.1. Masking

**Masking** replaces or obscures a field, e.g.:

~~~text
Before:  email = "khachhang@example.com"
After:   email = "test-1042@example.invalid"

Before:  phone = "+84..."
After:   phone = NULL or fake number in reserved test range
~~~

Output values must satisfy tests without contacting real people. The `.invalid` domain illustrates a non-routable example target; systems must still block outbound traffic at the infrastructure layer rather than relying solely on email formatting.

Masking may **fail to protect individuals** if rare combinations of birth date, region, transaction amounts, and edge attributes remain intact.

### 10.2. Pseudonymization

Pseudonymization substitutes direct identifiers with consistent stand-ins so records for the same entity remain linkable without exposing real names/emails.

For instance, deriving stable surrogates from original identifiers via secret-keyed HMAC. While the key exists or candidates can be matched against source sets, records remain linkable to real people—so **pseudonymized data is not automatically anonymous data**.

Check:

- Where is the key/secret stored, and who can access it?
- Does reusing one key across clones permit unintended cross-clone linkage?
- Can surrogates be reversed via mapping tables?
- Do copies retain rich quasi-identifiers?
- Should pseudonyms rotate between distinct test clone generations?

### 10.3. Anonymization

Anonymization aims to prevent identifying individuals given the usage context and reasonably accessible auxiliary data. This is a **risk-assessed assurance level**, never achieved simply by calling `hash()`.

A row stripped of names yet keeping region, rare age, transaction timestamps, and distinctive amounts can still be re-identified via public records. Assess linked datasets, distributions, query capabilities, and record uniqueness.

### 10.4. Tokenization and Mapping Tables

Tokenization replaces sensitive values with tokens, often backed by a vault storing original ↔ token mappings. Wherever mapping tables or detokenization APIs exist, tokenized data still requires proportional protection.

Never copy token-to-real-identity maps into test environments unless specifically required. For payment-like formats, use sandbox tokens/test fixtures issued by the payment provider, never production tokens.

### 10.5. Plain Hashes Are Insufficient for Small-Domain Identifiers

An email/phone column replaced with unkeyed SHA-256 can still be reversed by hashing dictionaries of common addresses or phone ranges. Secret-keyed HMAC resists offline guessing better for stable test pseudonymization, yet still does not produce true anonymization.

**Never store HMAC keys alongside dumps**, and avoid reusing production keys for testing. Manage test keys/seeds separately with narrow permissions and rotation/deletion tied to clone lifecycles.

## 11. Safe Production → Test Copy Pipeline

A pipeline must prevent "restore first, mask later" inside broadly accessible environments. Raw production clones must stay inside an **equivalently protected isolated enclave**, accessible only to the sanitizer and authorized personnel.

~~~mermaid
flowchart TD
    A["Approved production/backup source"] --> B["Restore inside isolated enclave"]
    B --> C["Disable emails, webhooks, jobs, tokens, and network egress"]
    C --> D["Select minimal dataset subset"]
    D --> E["Mask/tokenize/generate replacement values"]
    E --> F["Verify FKs, invariants, PII scanners, residual leaks"]
    F --> G{"Passes policy?"}
    G -->|"No"| H["Quarantine + fix and rerun"]
    G -->|"Yes"| I["Package clean dataset + grant test access"]
    I --> J["TTL, audit, cleanup"]
~~~

### 11.1. Step 1 — Request, Purpose, and Approval

Before cloning:

1. State the exact goal: SQL bug reproduction, migration test, or benchmark?
2. Define minimal required tables/rows and degree of realism.
3. Choose synthetic data/fixtures whenever sufficient.
4. Specify recipients, target environment, and retention TTL.
5. State prohibited actions: exporting, sharing, sending to third parties, publishing.
6. Record approvals and privacy reviews per organizational policy.

Never let arbitrary CI jobs clone all of production simply because credentials exist.

### 11.2. Step 2 — Isolated Raw Restore Enclave

When restoring real data for scrubbing is unavoidable:

- Use a dedicated account/project/network with inbound/outbound traffic restricted by default.
- Grant temporary access strictly to the sanitizer identity.
- Encrypt volumes, temp files, snapshots, and logs.
- Never attach real consumer apps to the raw clone.
- Block outbound email, SMS, webhooks, and notifications; swap credentials for fakes or sandboxes.
- Disable scheduled background jobs with external side effects.
- Prohibit downloading dumps to laptops or CI artifacts prior to scrubbing.

**Anonymizing after data lands on developer machines does not undo prior exposure.** Sanitization must finish before opening access to the copy.

### 11.3. Step 3 — Dataset Minimization

If tests need 10,000 orders across representative statuses, do not copy 50 million orders and all customers.

Sample by:

- Key status groups.
- Representative sizes and relationship cardinalities.
- Historical edge cases that caused bugs.
- `NULL` distributions, long strings, and nesting depths.
- Synthetic multi-tenant structures without real tenant identities.

**Sampling** must respect FKs and dependency graphs: copying orders without referenced customers breaks migration tests. Small subsets can also heighten re-identification risk if rare outliers are picked, so sanitize thoroughly after sampling.

### 11.4. Step 4 — Purposeful Transformation of Sensitive Fields

Classify each field's transformation strategy:

| Data group | Suitable handling | What to verify |
|---|---|---|
| Names, emails | Fake names, reserved test-domain emails | Uniqueness, format, no real email delivery |
| Phones, addresses | Fake values or nulling | Validation rules, timezones, region codes |
| Customer identifiers | Fake/pseudonymous IDs preserving constraints | FKs and cross-table join consistency |
| Cards/payments | Never copy; use provider sandbox tokens/fixtures | Zero production PAN/CVV/tokens remain |
| Password hashes/tokens | Strip or replace with test-only credentials | Real accounts cannot be logged into |
| Notes/free-form JSON | Purge, synthetic text, or schema-aware redaction | Nested PII and attachment contents |
| Prices, stock, statuses | Can preserve processed distributions for testing | No identifying outlier combinations |
| Timestamps | Shift/generalize or regenerate | Preserve ordering and duration invariants |
| Logs, events, outbox | Purge or substitute test payloads | Zero replayed side effects or sensitive payloads |
| App secrets and keys | Exclude; provision test-environment secrets | Cannot decrypt or reach production systems |

Not every column must retain real values for good tests. For functional tests, synthetic data honoring domain invariants often yields more repeatable outcomes.

### 11.5. Step 5 — Pre-Release Verification

Combine complementary checks:

- Schema and constraint verification (FK, unique, not-null, check).
- DLP/PII scanning across structured columns and free-text fields.
- Scanning for lingering production emails/phones/domains.
- Auditing credentials, tokens, webhook targets, job queues, and endpoints.
- Confirming no service points at production or can fire outbound calls.
- Checking row counts, distributions, edge cases, and test usefulness.
- Tracking unsanitized/exception records explicitly.
- Verifying audit records, owner, expiration TTL, and target environment permissions.

**A clean PII scanner run does not prove true anonymity.** Combine data inventories, schema-specific checks, and re-identification assessments.

## 12. PostgreSQL Sanitization Examples

The statements below are **illustrative patterns for an isolated test database**, never run directly as generic scripts on production. Build a full data map, dependency graph, and safety policy first.

### 12.1. Replacing Emails and Contact Details

Suppose a test clone table has columns:

~~~sql
CREATE TABLE customers (
    id          BIGINT PRIMARY KEY,
    email       TEXT NOT NULL UNIQUE,
    full_name   TEXT NOT NULL,
    phone       TEXT,
    address     TEXT
);
~~~

A minimal fixture transformation:

~~~sql
BEGIN;

UPDATE customers
SET email = 'test-user-' || id::text || '@example.invalid',
    full_name = 'Test Customer ' || id::text,
    phone = NULL,
    address = NULL;

COMMIT;
~~~

This preserves uniqueness per `id` and avoids real emails, yet **must not be mistaken for complete sanitization**:

- Original `id`s may themselves be sensitive or linkable back to production.
- Other tables may duplicate emails, names, and addresses.
- Notes, JSON events, files, logs, and password hashes/tokens may persist.
- Amounts, timestamps, regions, and combinations can re-identify individuals.
- If another table uses email as a foreign key instead of ID, updating one table alone breaks references.

Pipelines therefore require a **cross-table transformation plan**, not a single `UPDATE`.

### 12.2. Preserving Keys and Relationships

Within an isolated test zone, keeping internal surrogate keys preserves FKs, provided you assess linkability risks against external data.

When remapping IDs, build an old → new mapping **inside the enclave** and apply it consistently across all dependent tables without releasing the mapping. Conceptual illustration:

~~~text
customers.id:             102 -> 900102
orders.customer_id:       102 -> 900102
support_threads.user_id:  102 -> 900102

This mapping stays protected inside the sanitizer enclave;
the released test copy excludes the reverse mapping table.
~~~

Remapping primary and foreign keys must respect DBMS constraint ordering or use staging tables/transactions per design. **Never disable FKs, rewrite tables piecemeal, and re-enable without full validation**, which can leave orphaned rows.

### 12.3. Illustrative Post-Scrub Verification Query

After releasing a clone restricted to `test-user-...@example.invalid` emails, verify:

~~~sql
SELECT COUNT(*) AS unexpected_email_count
FROM customers
WHERE email NOT LIKE 'test-user-%@example.invalid';
~~~

This checks only a **contract on that specific email column**, not overall PII safety. Other tables can still hold sensitive data even when this returns 0. Also verify `COUNT(*)`, uniqueness, FKs, and test data quality.

## 13. Java Example: Keyed Pseudonymization to Preserve Cross-Table Links

Sometimes tests need identical emails across tables to refer to the same entity without storing real emails. Use **HMAC** with a sanitizer-provided secret key to produce stable stand-ins within the clone.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.util.Base64;
import java.util.Locale;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

public final class TestIdentityPseudonymizer {
    private final SecretKey key;

    public TestIdentityPseudonymizer(SecretKey key) {
        if (key == null) {
            throw new IllegalArgumentException("Missing HMAC key");
        }
        this.key = key;
    }

    public String testEmail(String email)
            throws GeneralSecurityException {
        if (email == null || email.isBlank()) {
            throw new IllegalArgumentException("Missing email");
        }

        // Normalization rules must match application email semantics.
        String normalized = email.trim().toLowerCase(Locale.ROOT);

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(key);
        byte[] digest = mac.doFinal(
            ("test-email:v1:" + normalized)
                .getBytes(StandardCharsets.UTF_8)
        );

        String code = Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(digest);

        return "test-" + code + "@example.invalid";
    }
}
~~~

Important notes:

1. **Inject the key** from secret manager/KMS inside the sanitizer enclave; never hardcode or write keys into code, logs, or released copies.
2. `toLowerCase` normalization is safe only when matching app semantics; some systems treat local parts case-sensitively.
3. The `test-email:v1:` prefix provides **domain separation**; consider separate keys per environment/clone to avoid cross-clone linking.
4. HMAC defends against unkeyed dictionary matching on common emails, yet outputs remain **pseudonymous**, not automatically anonymous.
5. Outputs satisfy simple fixture email checks; verify DB column lengths, uniqueness, validation rules, and sizes. Base64URL characters work for many cases without covering every email RFC nuance.
6. When linking emails across tables, apply **identical rules within one controlled scope** and never leave real emails next to pseudonyms.
7. As long as keys can reverse-match or link with other datasets, enforce restricted permissions, retention, and matching data classification.

Where synthetic data suffices, generating consistent fake IDs/emails from unrelated seeds is usually simpler and safer than sanitizing real data for fixtures.

## 14. Useful Test Data Does Not Require Real Identities

Migration and performance test datasets typically need:

- Realistic row counts and table size ratios.
- Distributions of `NULL`s, unique values, foreign keys, and historical edge cases.
- String lengths, JSON payloads, and BLOB sizes.
- Key skew and JOIN frequencies.
- Proportions across statuses, timestamps, tenants, or discount tiers.
- Temporal invariants: orders created before payment, shipped after confirmation.
- Unicode variants, timezones, region codes, and boundary inputs.
- Realistic index sizes, selectivity, and query plans for performance benchmarks.

### 14.1. Intentional Synthetic Data Generation

Rather than copying real customers, generate:

~~~text
1,000,000 fake users:
  - unique IDs and @example.invalid emails
  - fake names and addresses
  - active/inactive ratio matching aggregated workload stats
  - skewed clusters with many orders and others with few

5,000,000 fake orders:
  - valid FKs pointing to fake users
  - designed status distribution
  - valid boundary monetary amounts
  - timestamps obeying business ordering
~~~

Even aggregated statistics from production can be sensitive for tiny groups. Export only approved, sufficiently aggregated distributions that avoid revealing rare subgroups.

### 14.2. A Tiny Copy Does Not Always Work for Benchmarking

When testing query plans on huge tables, a 1,000-row dataset may trigger sequential scans while production uses indexes, or vice versa. Match production scale, skew, and indexes **without needing real identities**.

Benchmark on sanitized or synthetic data at realistic scale, and document environment differences (cache hit ratios, concurrency, partitioning, I/O, DB config) so results are not misread.

### 14.3. Testing Access Controls and Tenant Isolation

Testing cross-tenant leakage requires fake tenants with deliberately colliding IDs or search terms—never real tenants. For example:

- Tenant A has user 100, order 500.
- Tenant B also has user 100, order 500 in its own scope.
- Tests must catch any query missing `tenant_id`.
- APIs must return authorization errors without leaking counts or names from other tenants.

Synthetic data lets you safely craft edge cases that may be absent or off-limits in production.

## 15. Preventing Unintended Side Effects from Clones

Even after masking data, an application running against a clone may still point at live external integrations:

- Live email/SMS gateways.
- Live payment gateways.
- Partner webhooks.
- Shared production message brokers.
- Production object storage or CDNs.
- Platform APIs authorized to mutate real state.
- Search indexers accidentally writing to production clusters.

### 15.1. Mandatory Guardrails

1. **Block egress by default**, allowlisting only needed sandbox endpoints.
2. Use test-specific credentials; never copy production credentials.
3. Disable schedulers, workers, and background jobs during raw restores.
4. Redirect email/SMS to local sinks or test inboxes.
5. Replace payment gateways with provider-compliant sandboxes.
6. Tag environment names explicitly so services refuse sending or writing to production targets.
7. Verify DB hosts, brokers, queues, storage, and search configs before serving traffic.
8. Log metadata about blocked outbound attempts without logging sensitive payloads.

Changing emails to `@example.invalid` **does not replace network isolation**: tests can still post real data from `notes` or event payloads to webhooks if egress stays open.

### 15.2. Even Sanitized Copies May Need Narrow Access

Clones stripped of names/emails can still retain pricing, discount strategies, revenue figures, and internal business secrets. Removing PII does **not make a dataset public**.

Restrict access by team and duration; never push sanitized dumps to public repositories or external demo environments without separate review.

## 16. Retention, Deletion, and Copy Lifecycles

Backups and test clones have distinct lifecycles.

### 16.1. Production Backups

Retention must satisfy recovery goals, operational needs, and retention obligations without defaulting to infinite storage. Define:

- How long full backups, incrementals, and WAL/logs are kept.
- Distinct retention for long-term/immutable copies.
- Whether expiring an old backup breaks a dependent incremental/restore chain.
- Legal holds or audit mandates blocking deletion.
- Logging of deletion, media destruction, and remaining recovery coverage.
- How long encryption keys stay retained to read valid backups.

**Deleting keys before backup expiration renders copies unrecoverable** even though ciphertext files remain intact.

### 16.2. Test Clones

Test copies should have **short TTLs and automated cleanup** tied to tickets, jobs, or test cycles. Beyond databases, track:

- Temporary snapshots.
- Dump files and object storage.
- Container volumes, VMs, and ephemeral environments.
- Search indexes, caches, and file attachments.
- Logs and CI artifacts.
- Clones downloaded or reshared by developers.

A policy saying "drop test DBs after 7 days" fails if raw dump files linger in CI job artifacts. Manage **every derived copy** and verify cleanup completion.

### 16.3. Personal Data Erasure Requests and Immutable Backups

Tension can arise between recovery/auditing and personal data deletion mandates. Never invent a universal legal retention number across organizations or jurisdictions. Instead:

1. Identify business purposes, retention obligations, and applicable policies.
2. Avoid creating unnecessary test copies.
3. Maintain an inventory of sources/copies holding subject data.
4. Define strict conditions under which backups awaiting expiration may be restored.
5. Whenever restoring an older backup, **replay pending deletion/adjustment requests** before bringing data back online.
6. Ensure expired backups and test copies are purged through verified mechanisms.

Never treat "backups are exempt so keep them forever" as default policy. Align data owners, security, and legal teams on real obligations.

## 17. Incident Response When Backups or Test Copies Leak

An incident might start with an alert on unusual dump downloads, a bucket ACL change, or real customer data spotted in CI logs.

### 17.1. System-Level Response Workflow

1. **Confirm and contain:** which assets are affected, what data types, and exposure duration?
2. **Cut off new access:** revoke links/tokens, tighten ACLs, block export paths—without destroying forensic evidence.
3. **Preserve audits:** save access logs, key usage logs, network logs, and permission histories.
4. **Assess impact:** was the copy encrypted, who could access keys, were downloads completed, were secrets exposed?
5. **Restore controls:** rotate credentials/keys carefully, fix IAM, audit sibling copies.
6. **Notify per obligations:** coordinate with security/legal under applicable notification workflows.
7. **Prevent recurrence:** add policy-as-code, exposure checks, DLP, approval gates, and drills.
8. **Verify recoverability:** if ransomware or attackers deleted backups, confirm at least one trusted restore path survives.

Never claim "zero risk because the file was encrypted" if attackers also had access to KMS keys or restore accounts.

### 17.2. Integrity Incidents Differ from Confidentiality Incidents

If backups were tampered with or infected without public exposure, focus on:

- Quarantining suspect copies.
- Comparing manifests, checksums, signatures, and independent backup sets.
- Investigating origin and modification timestamps.
- Restoring from an earlier trusted copy inside an isolated zone.
- Checking whether production itself was compromised prior to the backup snapshot.

An encrypted, immutable backup **can still contain corrupted or attacker-altered state captured before the backup ran**. Select recovery points against the incident timeline and validate business invariants.

## 18. Technical Controls Suitable for CI/CD

### 18.1. Checks Before Creating Copies

- Allow only approved identities/workflows.
- Block direct production exports into public artifacts.
- Prefer short-lived credentials/workload identities where supported.
- Enforce bucket encryption, private access, and retention policies.
- Forbid production secrets inside test pipelines.
- Tag metadata: owner, purpose, source, classification, expiry.

### 18.2. Checks Before Granting Test Access

- Proof that sanitizer ran and exited cleanly.
- Data quality and constraint checks pass.
- PII/secret scans pass within verified coverage.
- Network egress and external integrations locked/sandboxed.
- Zero production roles or live tokens remain in the database.
- Temporary logs and snapshots governed and scheduled for cleanup.
- Formal approval, audit record, and TTL recorded.

### 18.3. Continuous Checks

- Detect public bucket/snapshot exposure.
- Detect failed or overdue backups.
- Detect unexpected retention/ACL edits on backup objects.
- Detect expired or orphaned test clones.
- Report restore drill results, key lifecycles, and coverage.
- Scan build artifacts for real data or secrets.

In practice, policy-as-code and DLP cannot replace understanding **the business meaning of fields**, yet they catch common operational mistakes before data leaves trusted zones.

## 19. Quick Decision Matrix

| Situation | Right approach | What to avoid |
|---|---|---|
| Need recovery after DB loss | Base backup/WAL or RPO/RTO-matched strategy, restore drills | Saving one dump never tested for restore |
| Need unit/integration test data | Fixtures/synthetic data | Copying production for convenience |
| Need migration tests on historical edge data | Isolated clone, verified masking, strict TTL | Giving developers raw clone access |
| Need large-table benchmarking | Synthetic/sanitized dataset matching workload distribution | Keeping real PII just for row count |
| Want ransomware-resistant backups | Immutable/retention-locked store, separate accounts/fault domains | Same credentials able to wipe both DB and backups |
| Restoring dump into test | Isolated target, narrow privileges, disable outbound/jobs, scrub then grant | Restoring straight into open staging |
| Encrypted backups with lost keys | Govern key lifecycles and restore drills | Assuming ciphertext alone equals recoverability |
| Test clone holds PII in JSON/logs | Expand inventory, scrub, and rescan | Masking only `users.email` |
| Test app configured with live payments | Disable, switch to sandbox, block egress | Assuming fake emails stop all side effects |
| User requests data erasure | Enforce retention, track copies, replay deletes on restore | Deleting from primary while forgetting backups/test clones |

## 20. Self-Check Exercises

### Exercise 1. Multiple Backups in One Account

A team saves three backups daily into the same bucket with the same admin delete rights. Is this enough against ransomware?

**Hint:** No. Sharing a trust boundary lets one compromised credential wipe all three. Separate permissions/accounts/locations, enforce immutability, and run restore drills.

### Exercise 2. Backup File Without Keys

Backups are encrypted, yet last year's KMS key was deleted. Is that backup still recoverable?

**Hint:** No, unless another valid decryption path exists. Key lifecycles and recoverability must be rehearsed alongside backups.

### Exercise 3. Production Clone in CI

A workflow downloads a full production `pg_dump` into a CI artifact, then runs SQL to mask emails. The artifact expires after 24 hours. What is wrong?

**Hint:** Real data entered a differently permissioned environment/artifact before sanitization. Restore and scrub inside a restricted enclave, release only verified clean data, and check all artifacts/logs.

### Exercise 4. Fake Emails Yet Real Notes

`customers` emails are all replaced with `@example.invalid`, while `support_tickets.notes` retains real phone numbers and addresses. Can the dataset be called anonymous?

**Hint:** No. Inventory all tables/JSON/text/files and assess re-identification rather than one email column.

### Exercise 5. Preserving Cross-Table Relations

Tests must JOIN `customers` and `orders` while replacing customer identifiers. How do you preserve FKs?

**Hint:** Generate an old → new mapping inside the isolated enclave, apply consistently across all tables, and never export the mapping; or keep non-sensitive surrogate keys after scrubbing other fields.

### Exercise 6. Is HMAC True Anonymization?

Emails are replaced with secret-keyed HMAC. The team keeps the key and can recompute identical HMACs from production emails. Can the data be declared completely anonymous?

**Hint:** No. That is pseudonymization, linkable/reversible with the key and auxiliary data.

### Exercise 7. RPO and Daily Backups

An app targets <= 5-minute RPO yet runs only a daily `pg_dump` at 00:00. Does that meet the target?

**Hint:** No. Use continuous change archiving or a mechanism aligned with RPO, verified with point-in-time recovery drills.

### Exercise 8. Replicas Instead of Backups

A system runs a synchronous PostgreSQL streaming replica, so the team considers dropping backups. What can go wrong?

**Hint:** `DELETE`s, bad migrations, or logic bugs replicate immediately; historical recovery before an incident is still needed. Replicas provide HA/read scaling, not backup/PITR.

### Exercise 9. Tests Firing Real Webhooks

A clone masked emails, yet a worker fires production partner webhooks using payloads from the outbox table. What controls are needed?

**Hint:** Disable workers/jobs, replace endpoints/credentials with sandboxes, and block egress by default; never rely solely on masking emails.

### Exercise 10. SQL Restore Succeeds Yet Service Fails

`pg_restore` exits 0, yet the Java app crashes due to missing extensions and roles. Can the restore drill be marked successful?

**Hint:** Not at the service-recovery level. Verify schemas, permissions, extensions, data, and end-to-end business flows.

### Exercise 11. User Deletion Requests

A user was deleted from primary, yet a two-month-old backup still holds their data. What must happen after restoring that backup?

**Hint:** Apply valid retention/erasure policies, replay pending deletion/adjustment requests before reopening traffic, and manage test/derived copies too.

### Exercise 12. Benchmarking Without PII

An indexing team needs 10 million orders matching production distributions. Must they clone full real customer data?

**Hint:** No. Generate synthetic data matching approved distributions and constraints; if real clones are ever needed, use an isolated sanitization enclave and formal approval.

## 21. Summary

- **Backups and test copies are assets requiring independent protection.** They can hold broader data than public APIs and outlive the processes that created them.
- **Encryption is necessary yet insufficient.** Protect keys, access permissions, integrity, fault-domain separation, audits, and recoverability.
- **Backups are not replicas.** Meet RPO/RTO with appropriate backup/log strategies and **actually rehearse restores**.
- **Keep raw production data out of broad test environments.** Prefer synthetic data/fixtures; if cloning is unavoidable, isolate, minimize, scrub, and verify before release.
- **Masking differs from anonymization.** HMAC/pseudonyms obscure direct identifiers yet still demand controls on linkage, rare outliers, and re-identification.
- **Keep test data useful.** Preserve FKs, distributions, constraints, and edge cases without retaining real identities or production secrets.
- **Block side effects and bound lifecycles.** Test environments must never trigger live production emails/payments/webhooks, must carry TTLs, and must purge derived copies.
- **Security works alongside operations.** IAM, KMS, WAL/PITR, DLP, backup integrity, restore drills, alerts, and incident runbooks form one cohesive defense system.

Protecting backups and test copies means both **preserving the ability to recover when the primary fails** and **keeping real data strictly inside trusted boundaries and approved purposes**. Safe Java persistence requires more than successful `COMMIT`s: you must know where data is copied, who can read it, whether it truly restores, and how to test without opening a new data leak.
