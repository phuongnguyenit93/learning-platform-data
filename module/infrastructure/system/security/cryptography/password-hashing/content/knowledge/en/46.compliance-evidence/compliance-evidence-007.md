# Audit Retention for Password Hashing

Audit retention is the policy defining how long audit logs and security evidence are retained, who can access them, how they are protected during retention, and how they are destroyed upon expiration. For password hashing systems, these records help investigate KDF configuration changes, credential store access, pepper operations, authentication events, hash upgrades, and incident response. If retained too briefly, teams may lose data needed for investigations or audits. If retained too long without controls, logs can turn into a new repository of sensitive data.

There is no single retention period suitable for every organization or every log type. Retention must be determined based on intended purpose, applicable legal and contractual requirements, incident detection dwell time, investigative needs, data sensitivity, and storage cost. Evidence must clearly document these decisions and be reviewed whenever systems or requirements change.

## 1. Distinguishing Audit Logs, Operational Logs, and Evidence

Three categories of data are frequently grouped together yet serve different purposes and lifecycles:

| Data Category | Typical Contents | Primary Purpose |
|---|---|---|
| Audit log | Who performed what action, on which object, when, with what outcome; configuration and permission changes | Attribute actions, detect unauthorized changes, and demonstrate accountability |
| Operational / security log | Verification errors, timeouts, rate limits, KDF worker status, hash store and dependency errors | Operational monitoring, anomaly detection, and troubleshooting |
| Compliance evidence | Policies, sanitized runtime configs, approvals, test reports, benchmarks, manifests, and log extracts | Prove a control operated within the assessed scope and period |

Audit logs are typically continuous event streams. Evidence may be an extract or document bundle assembled from multiple sources at an assessment point. Do not save only dashboard screenshots and delete underlying logs if raw logs are the only authoritative source capable of verifying events. Conversely, there is no need to retain entire raw operational logs inside an evidence package if summaries suffice for audit purposes.

In a password hashing system, examples of audit events include: changing KDF algorithms or parameters, changing secret manager permissions, rotating a pepper, updating rehash policies, deploying new authentication versions, and modifying retention rules. Operational events may include verification outcomes, latencies, library errors, or KDF queue depths. These events must be classified before determining retention durations.

## 2. Defining Scope of Records to Retain

Build an inventory of data sources before setting retention rules. The inventory should capture the owner, generating system, event type, data classification, storage location, authorized readers, and retention start trigger.

| Source | Events to Retain | What to Avoid |
|---|---|---|
| Authentication service | Event-level login successes/failures, internal errors, rate limits, session revocation outcomes | Passwords, password hashes, cookies, access/refresh tokens, or OTPs |
| Credential store | Hash record updates, migrations, administrative access, and read/write errors | Dumping user records or real hash values into audit logs |
| KDF configuration | Changes to algorithm, parameters, library version, hash format, and rehash policy | Secrets or environment variables containing credentials |
| KMS/HSM/secret manager | Key creation, usage, rotation, deactivation; principal and access outcome | Key material, peppers, or secret values |
| CI/CD and deployment platforms | Commits, approvals, artifacts, deployed versions, and executors | Pipeline tokens, deployment credentials, or logs containing secrets |
| Monitoring systems | Changes to alerts, dashboards, permissions, and metric retention settings | Metric labels containing emails, account IDs, tokens, or high-cardinality values |
| Evidence repository | Manifests, checksums, approvals, test reports, and sanitized exports | Unnecessary copies of sensitive data beyond evidentiary need |

Do not enable verbose logging for every operation merely because the system can capture it. First identify the investigative questions the logs must answer. Without a clear purpose, excess data increases cost and privacy risk without improving control assurance.

## 3. Selecting Retention Periods by Purpose and Risk

Retention periods must be approved per record group rather than mechanically applying one number across all data. When choosing durations, consider:

- **Applicable requirements:** laws, industry regulations, customer contracts, internal policies, and audit mandates may specify retention durations or evidence availability.
- **Incident detection dwell time:** a credential incident may only be discovered weeks or months later; logs must cover enough history to support investigation.
- **Sensitivity level:** logs holding identifiers or access details require minimization and tighter controls.
- **Intended use:** data supporting real-time detection, incident investigation, periodic audits, or change history have distinct retention needs.
- **Searchability and recovery:** data archived long-term in cold storage must remain retrievable, decryptable, and integrity-verifiable when requested.
- **Accumulated cost and risk:** long retention increases storage cost, blast radius if logs are breached, and data governance obligations.

Illustrative example of tiering, not a mandatory duration or legal recommendation:

| Storage Tier | Example Data | Usage |
|---|---|---|
| Hot / Online | Recent authentication logs and alerts | Fast querying during on-call operations and alert triage |
| Warm / Medium-term archive | Audit events, configuration changes, filtered security logs | Investigating delayed-detection incidents and periodic reviews |
| Long-term archive | Approved evidence, manifests, major change records | Audits, historical control proof, and records retention obligations |
| Expired / Pending disposition | Records past destruction date or under legal hold | Reviewed for destruction, justified extension, or preservation hold |

An internal schedule may assign different durations to raw operational logs, administrative audit events, approval evidence, and incident case files. Every number in the schedule must have a rationale, an owner, and a review date. Do not infer mandatory retention lengths from illustrative examples in this document.

## 4. Defining Lifecycles and Retention Start Triggers

Policy must specify when the retention clock starts ticking. Common triggers include:

- **Event time:** when the event actually occurred; appropriate for operational logs and audit events.
- **Collection time:** when the central system received the record; helpful when data arrives from offline devices or delayed sources.
- **Case closure:** when an incident closed; useful for incident files if policy requires keeping records for a period post-closure.
- **Approval / effective date:** when a policy or configuration was approved or took effect; appropriate for change records and control decisions.

Do not replace event time with collection time without preserving both. Source clocks may drift or logs may arrive late; store UTC timestamps, original timezone if needed, ingestion time, emitting source, and clock reliability. Synchronize time across applications, databases, KMS/HSM, CI/CD systems, and logging platforms so event sequences can be accurately reconstructed.

A retention record should specify at minimum: data type, purpose, owner, storage system, duration, start trigger, applicable legal/contractual requirements, access permissions, safeguards, destruction method, and exceptions. If data serves multiple purposes, document which purpose dictates the longer retention and whether records can be separated.

## 5. Protecting Audit Logs During Retention

Audit logs have value only if unauthorized parties cannot read, modify, or delete them without leaving a trace. Combine multiple safeguards:

### Access Controls

- Grant permissions strictly by role and duty; separate administrators of log-producing systems from individuals authorized to delete or modify the archive.
- Use dedicated service accounts with strong authentication and least privilege for collection pipelines.
- Audit reads, exports, retention modifications, legal hold placements, and data destruction.
- Review permissions periodically and revoke access when personnel change roles or leave the organization.
- Restrict bulk downloads; every export must have an accountable owner and clear purpose.

### Integrity and Tamper Resistance

Use append-only or immutable/WORM storage, versioning, retention locks, and deletion controls. For evidence files, generate manifests and SHA-256 checksums; for event streams, batch records and sign manifests or use hash chains to detect alterations or missing segments.

A standalone checksum only indicates whether current contents match the stored digest. If an attacker can alter both the file and the checksum, integrity is not proven. Therefore, store checksums in an independent protection domain, sign manifests using separately managed keys, or use immutable storage with an audit trail.

### Encryption and Archive Key Management

Encrypt logs in transit and at rest. Archive encryption keys must be managed independently from the data store, with authorization controls, auditing, rotation, and recovery plans. Key rotation must ensure older records remain decryptable throughout their retention period; when destroying data via crypto-erasure, verify no out-of-scope copies of keys or plaintext remain.

Do not encrypt logs in a way that only a single individual can decrypt or recover them. Break-glass procedures require approval, logging, and post-use review. Periodically test archive recovery, because encrypted backups whose decryption keys are lost equate to lost evidence.

## 6. Minimizing Sensitive Data in Audits

Do not log secrets and hope retention limits will fix the risk. Design events to exclude secrets from the start.

| Data | Logging Rule |
|---|---|
| Input passwords | Never log in any form |
| Real user password hashes and salts | Never log to application/audit logs; keep solely in protected credential stores |
| Peppers, private keys, secrets, and key material | Never log values; log only operation type, safe key reference, principal, and outcome |
| Cookies, access tokens, refresh tokens, OTPs, recovery codes | Never log values; use event IDs or safely designed identifiers if correlation is needed |
| Emails, usernames, account IDs, IPs | Log only with clear purpose; consider pseudonymization, masking, access partitioning, and shorter retention |
| KDF parameters and policy versions | Safe to log if containing no secrets; retain enough context to reconstruct config at event time |

For authentication events, useful fields include timestamp, service/version, event type, standardized outcome, policy version, correlation ID, and non-sensitive failure reason. If events for the same account must be correlated, use a pseudonym generated with a dedicated audit HMAC key, rotate that key on schedule, and restrict access to the mapping. Do not use a plain hash of an email as a pseudonym because emails can be guessed from a small value space.

Data minimization must retain enough information for investigation. For example, logging `password_verify_result=mismatch` or `error=credential_store_timeout` is more useful than logging entire requests containing credentials. Distinguish password mismatches from internal errors so operational logs do not turn into lists of attempted passwords.

## 7. Destroying Expired Data and Handling Legal Holds

Once expired, data must be destroyed through a controlled workflow. Deleting from dashboards or search indexes does not mean data disappeared from archives, backups, snapshots, or user exports.

A destruction workflow should include:

1. Identify the expired dataset by type, scope, start trigger, and retention policy version.
2. Check for legal holds, active investigations, disputes, ongoing audits, or other preservation obligations.
3. Obtain approval per policy; separate legally preserved data from the dataset slated for destruction.
4. Destroy primary copies, replicas, indexes, caches, and organization-controlled exports per lifecycle schedule.
5. Record the destruction outcome, timestamp, method, scope, executor, and exceptions.
6. Verify data is no longer accessible via normal retrieval paths and will age out of backups on the published schedule.

When a legal hold applies, suspend destruction strictly for the relevant data scope and document the issuer, legal basis, start date, owner, and release conditions. Do not unnecessarily broaden holds across all logs. Once a hold is lifted, recalculate remaining retention per policy and store approval evidence.

Immutable backups or offline copies may not support immediate per-record deletion. In those cases, policy must state how long data persists in backups, safeguards against unauthorized recovery, and how to ensure expired data does not re-enter systems upon restore. After restoring a backup, reapply deletion lists or tombstones to enforce recorded destruction requests.

Crypto-erasure can be an option when data is encrypted with a dedicated key for the deletion scope, yet it is effective only when all key copies and plaintext copies are accounted for. Do not treat deleting a key reference or removing a key from a UI console as sole proof that data was destroyed.

## 8. Applying Retention Across Password Hashing Data Types

A retention schedule table serves as a starting point for data owners and legal/security teams to approve. The categories below require distinct durations:

| Data Category | Examples | Decisions Required |
|---|---|---|
| Auth / security events | Logins, verify mismatches/errors, rate limits, session revocations | Must cover incident dwell time and investigations; minimize direct identifiers |
| Privileged audit | KDF policy changes, DB permissions, secret access, MFA and logging config | Retain per administrative accountability and audit mandates; protect against tampering |
| KMS / HSM audit | Key usage, rotation, deactivation, and permission changes | Align with key policy and investigations; never store key material |
| Change / deployment records | Commits, approvals, CI runs, images, and releases | Maintain link between approved config and live config |
| Benchmark / test evidence | Salt/verify/rehash tests, KDF benchmarks, and rate-limit tests | Retain per assessment cycle and version lifecycle; record execution conditions |
| Incident case files | Timelines, decisions, scope, log extracts, and remediation results | Consider post-closure retention, legal holds, and investigative needs |
| Compliance evidence bundles | Manifests, checksums, policies, runtime reports, and approvals | Retain per audit/contractual cycles and records policy |

Do not apply a single retention period across every category merely to simplify operations. For example, detailed logs with identifiers may require shorter retention than sanitized configuration approvals. A change record may be kept longer than raw request logs because it proves governance decisions without storing full user activity.

## 9. Testing Retention Policies

Retention policies must be tested like any operational control. Testing can run in staging/test environments using synthetic data:

1. Generate an audit event with a known timestamp and confirm it routes to the proper store, classification, and retention start trigger.
2. Test read, export, edit, delete, and retention-change permissions; confirm unauthorized users are denied and admin actions are audited.
3. Attempt to modify or delete a record in immutable storage; confirm the action is blocked or generates an alert and audit trail.
4. Verify checksums/signatures on an evidence bundle; test against an altered copy to confirm tampering is detected.
5. Simulate delayed arrivals and clock skew; confirm event time and collection time are preserved separately.
6. Create an expired record and a record under legal hold; confirm only eligible records enter the destruction workflow.
7. Check backups, replicas, indexes, and restore workflows to ensure deleted data does not reappear outside policy.
8. Test recovering an encrypted archive using the approved break-glass procedure; confirm keys and recovery permissions still work.
9. Review destruction reports to verify scope, timestamp, executor, method, and exceptions are documented.

Never test deletion against live production data to validate retention. Use copies or synthetic test data in a controlled environment, and verify automated jobs before enabling them on real data.

## 10. Monitoring Retention Effectiveness

Metrics help detect missing logs, overdue retention, or faulty destruction workflows:

| Metric | Meaning |
|---|---|
| `audit_events_ingested_total` | Count of ingested audit events by source and outcome |
| `audit_ingestion_lag_seconds` | Delay from event time to collection time |
| `audit_archive_bytes` | Archive volume by data category and environment |
| `audit_retention_expired_records` | Number of records reaching disposition deadline |
| `audit_deletion_failures_total` | Count of failed or incomplete deletions |
| `audit_legal_hold_records` | Count of records under legal hold within reportable scope |
| `audit_integrity_check_failures_total` | Failures verifying checksums, signatures, or hash chains |
| `audit_restore_test_last_success_timestamp` | Timestamp of last successful archive recovery test |

Metrics must not contain account IDs, emails, session IDs, or tokens. Use low-cardinality labels such as `source`, `record_type`, `environment`, and `result`. Alert when pipelines drop data, ingestion lag crosses thresholds, expired records go unprocessed, integrity checks fail, or restore tests are overdue.

Periodic reports should show what data is stored, the percentage of records with complete metadata, exception/legal hold counts, destruction outcomes, integrity errors, and storage costs. Owners must watch for both over-retention risks and premature deletion risks.

## 11. Example Retention Entry in Control Records

Illustrative example of an entry in a retention catalog:

```yaml
record_class: privileged-password-config-audit
owner: security-engineering
purpose:
  - trace_approved_changes_to_password_kdf
  - support_internal_audit_and_incident_response
source:
  - configuration-management
  - deployment-platform
  - privileged-access-audit
data_classification: confidential
retention:
  duration: "[approved duration]"
  starts_from: event_time
  legal_hold_supported: true
storage:
  encryption_at_rest: required
  immutable_storage: required
  checksum_or_signature: required
access:
  read_roles:
    - security-auditor
    - incident-responder
  export_requires_approval: true
deletion:
  include_replicas_and_indexes: true
  backup_expiry_documented: true
  deletion_event_audited: true
review:
  owner_review_frequency: "[approved review interval]"
```

Values in square brackets must be replaced with approved durations and review intervals. This is a structural example, not an organizationally ratified policy. A live entry should reference the approval decision, applicable requirements, and data destruction runbook.

## 12. Common Pitfalls

- **Applying one retention period to all logs:** fails to reflect differences in purpose, sensitivity, and recordkeeping obligations.
- **Retaining indefinitely "just in case":** increases costs, privacy exposure, and breach blast radius.
- **Not retaining long enough to investigate delayed discoveries:** leaves incident responders lacking timeline data.
- **Deleting only from the UI or search index:** data may persist in archives, backups, replicas, or exports.
- **Lacking controlled legal holds:** risks destroying preserved evidence or over-retaining data beyond scope.
- **Granting the same admin permission to create and delete logs:** undermines detection of unauthorized tampering.
- **Trusting a checksum stored next to the file:** an attacker able to edit both can alter evidence undetected.
- **Not testing archive keys:** data may exist yet be undecryptable when audited.
- **Logging password hashes or tokens:** creates a secondary credential store and expands risk scope.
- **Not checking backups after restore:** expired or deleted data can silently return to production.

## 13. Readiness Criteria

An audit retention program for password hashing can be considered ready when:

- The data catalog clearly identifies audit logs, operational logs, and compliance evidence along with owners.
- Each data category has a purpose, classification, duration, start trigger, and approval basis.
- Retention durations have been reconciled against applicable laws, contracts, and internal policies.
- Audit logs are protected with authorization, access auditing, encryption, and appropriate tamper resistance.
- Logs contain no passwords, real user hashes, peppers, tokens, OTPs, or secrets.
- Procedures exist for legal holds, data destruction, backup/replica handling, and logging destruction results.
- Evidence provenance, checksums/signatures, timestamps, and chain of custody are verifiable.
- Periodic tests cover ingestion, access, integrity, recovery, and deletion.
- Metrics/alerts detect log loss, over-retention, deletion errors, and integrity failures.
- Owners review retention whenever systems, requirements, risks, or purposes change.

Sound audit retention keeps enough evidence to investigate and substantiate controls while limiting how long sensitive data persists. When inventories, durations, access controls, and destruction workflows are well defined, organizations can trace password hashing changes without turning their logging infrastructure into a second credential store.
