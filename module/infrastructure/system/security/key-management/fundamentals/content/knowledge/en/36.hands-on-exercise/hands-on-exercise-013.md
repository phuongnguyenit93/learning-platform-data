# Production Key Readiness Checklist

In this hands-on exercise, you will evaluate a cryptographic key management system prior to releasing it to production. You will inspect architecture, key types, where key material is generated and stored, usage permissions, rotation procedures, backup/restore, auditing, monitoring, incident response, and operational readiness. The output is an evidence-backed readiness package, remediation items, and a clear Go/No-Go decision.

A system may encrypt data properly in development yet still not be production-ready. For example: keys stored in configuration files, decrypt permissions granted to all service accounts, backups failing to retain old key versions, or nobody knowing what to do when a private key is exposed. This checklist turns key management requirements into verifiable questions prior to release.

## 1. Expected Outcomes

After this hands-on exercise, you will be able to:

- Define the scope and purpose of each key in a production system.
- Review KMS/HSM architecture, envelope encryption, and trust boundaries.
- Assess how key material is generated, stored, used, and access-controlled.
- Verify nonces/IVs, algorithms, metadata, and integrity of encrypted data.
- Evaluate rotation, revocation, backup, restore, and destruction.
- Verify audit logs, monitoring, alerts, and incident runbooks.
- Collect evidence and classify findings by risk severity.
- Make a justified Go, Conditional Go, or No-Go decision.

## 2. Exercise Context

You are a member of the platform security team preparing to launch the Customer Records service to production. The service stores customer profiles and transaction details in a database and object storage. The system uses envelope encryption:

- The application encrypts data using a Data Encryption Key (DEK).
- The Key Encryption Key (KEK) is managed in KMS.
- Workloads run on Kubernetes across multiple replicas.
- Workload identities authenticate calls to KMS.
- Audit events from KMS are shipped to a central log store.
- Database and object storage backups follow retention policies.
- Operations teams need the ability to rotate keys and recover data during incidents.

Before go-live, the team must demonstrate that the system protects keys under normal conditions and failure modes. You will use the checklist to evaluate the development team's design and evidence.

## 3. Scope and Evaluation Principles

The checklist applies to data encryption keys, key-wrapping keys, signing keys, HMAC keys, TLS private keys, and credentials authorized to invoke KMS/HSM. Not every system uses every key type; non-applicable items must document clear reasons.

Evaluation principles:

1. Evaluate against the threat model and data sensitivity.
2. Verify actual behavior and evidence, not merely "configured" assertions.
3. Every production key must have an owner, purpose, scope, and lifecycle.
4. Key usage permissions must follow least privilege and bind to traceable identities.
5. Data recoverability is treated as both a security and operational requirement.
6. One severe finding cannot be offset by many low-risk passing checklist items.
7. Never collect or place real key material into the readiness report.

## 4. How to Use the Checklist

For each item, record one of these statuses:

| Status | Meaning |
|---|---|
| `PASS` | Verified with evidence meeting the requirement |
| `FAIL` | Evidence shows the requirement is not met |
| `PARTIAL` | Partial controls exist with specific gaps remaining |
| `N/A` | Not applicable; must record reason and reviewer confirmation |
| `NOT TESTED` | Missing evidence or verification has not yet been performed |

For each item, record:

- Checklist ID.
- Status.
- Evidence link or ID.
- Reviewer and timestamp.
- Finding or residual risk.
- Remediation owner and target completion date if not passing.

Do not mark `PASS` solely because a design document describes a control. Critical controls require configuration evidence, audit events, test results, or operational drills.

## 5. Gate 1: Inventory and Ownership

Before technical evaluation, determine which keys actually exist in the system and who is accountable.

- [ ] Every key resource has a stable key ID and an accountable owner.
- [ ] Every key has a clear purpose: encryption, key wrapping, signing, HMAC, or TLS.
- [ ] Data classification and systems dependent on the key are documented.
- [ ] Environment, project/account, region, and security boundary are defined.
- [ ] Algorithm, key size, state, and key version are documented.
- [ ] Consumers/workloads authorized to use each key are listed.
- [ ] Key administrators, key operators, application consumers, and auditors are separated.
- [ ] Inventory exists for related encrypted DEKs, certificates, secrets, and key references as needed.
- [ ] List of backups, replicas, archives, or exports dependent on key versions exists.
- [ ] Owner and handling process exist for keys with no remaining consumers or unknown origin.

**Evidence to inspect:** key inventory, CMDB/service catalog, KMS resource list, certificate inventory, data flow diagram, and owner list.

**Blocking conditions:** any production key lacks an identifiable owner or purpose; unable to determine what data depends on a key; or unexplained key resources exist outside inventory.

## 6. Gate 2: Architecture and Trust Boundaries

Evaluate where keys are generated, stored, and used, and the trust boundaries among applications, KMS/HSM, databases, and operators.

- [ ] Data flow and key operation flow diagrams exist.
- [ ] Where plaintext data exists and for how long is clearly defined.
- [ ] Key material is separated from ciphertext and business data stores.
- [ ] Selected KMS/HSM or key provider fits sensitivity levels.
- [ ] Workloads are barred from directly accessing another workload's key store.
- [ ] Boundaries exist between production and non-production.
- [ ] Boundaries exist between application workloads and key administration control planes.
- [ ] A plan exists for KMS/HSM unavailability or network partitions.
- [ ] Geographic region, regional failover, and key service dependencies are identified.
- [ ] Blast radius is assessed if a workload or key administrator is compromised.

**Evidence to inspect:** architecture diagrams, threat model, data flows, network policies, KMS/HSM deployment model, and disaster recovery design.

## 7. Gate 3: Algorithms and Cryptographic Usage

Verify primitives, algorithms, and modes match protection goals.

- [ ] Encryption is used for recoverable data; hashing is used for one-way goals.
- [ ] Passwords are stored using dedicated password hashing, not reversible encryption.
- [ ] New data uses approved algorithms and modes.
- [ ] AEAD such as AES-GCM or ChaCha20-Poly1305 is preferred where appropriate.
- [ ] ECB or deprecated algorithms are not used in new designs.
- [ ] If legacy CBC/CTR exists, ciphertext is authenticated with a MAC per secure design.
- [ ] Key sizes, curves, and algorithms comply with current policy.
- [ ] Algorithm and format version allowlists are enforced when reading ciphertexts.
- [ ] Integrity/authentication tags are verified before using plaintext.
- [ ] No silent fallback to weaker algorithms occurs when providers error.
- [ ] Cryptographic libraries are maintained with a vulnerability patching process.
- [ ] No custom ciphers, padding, KDFs, or cryptographic protocols are self-implemented.

**Evidence to inspect:** crypto design, dependency inventory, provider configurations, code reviews, and test results.

## 8. Gate 4: Key Generation and Key Material Quality

- [ ] Keys are generated via a CSPRNG or KMS/HSM key generation function.
- [ ] Timestamps, simple counters, passwords, or `Math.random` are not used as keys.
- [ ] Keys are generated with the right algorithm, size, curve, and purpose.
- [ ] Key ID/version is recorded immediately upon creation.
- [ ] Exportability is disabled unless a valid requirement exists.
- [ ] Key pairs are generated inside an HSM when high private key protection is required.
- [ ] Controls exist when importing external key material.
- [ ] Import procedures verify origin, format, algorithm, and approval authority.
- [ ] No default keys, hard-coded keys, or test keys are used in production.
- [ ] Key creation produces audit events with actor/workload identity.

**Evidence to inspect:** KMS/HSM key metadata, generation policy, import ceremony records, and audit events. Reviewers must never request exporting key material for inspection.

## 9. Gate 5: Key Storage and Protection

- [ ] Key material is stored in a KMS/HSM or approved key store.
- [ ] Private keys and secrets do not reside in source code, Git history, container images, or artifacts.
- [ ] Keys are not stored alongside ciphertext in the same unprotected access domain.
- [ ] Secret managers or keystores have access controls and auditing.
- [ ] File-based key stores have proper permissions, ownership, and host protection.
- [ ] Keys are not written to logs, traces, exceptions, crash dumps, or support bundles.
- [ ] Plaintext DEKs exist in memory only as long as necessary.
- [ ] Cached keys have appropriate TTLs, scope limits, and invalidation mechanisms.
- [ ] Memory dumps, debug endpoints, and process access permissions are controlled.
- [ ] Backups of key material or HSM states are protected via dedicated procedures.

**Evidence to inspect:** KMS/HSM configurations, secret manager policies, file permissions, deployment manifests, container scans, and log reviews.

## 10. Gate 6: Envelope Encryption and Metadata

If the system uses envelope encryption, inspect the full relationship among DEKs, KEKs, and ciphertexts.

- [ ] DEKs are generated randomly or by KMS via an approved API.
- [ ] KEKs are used solely to protect DEKs per configured purpose.
- [ ] Encrypted DEKs are stored with needed metadata, while plaintext DEKs are never persisted.
- [ ] Records store accurate key ID and key version.
- [ ] Ciphertexts store nonce/IV, tag, and necessary algorithm/format metadata.
- [ ] AAD or encryption context is standardized and has schema/versioning.
- [ ] AAD binds ciphertext to the appropriate tenant, record, or data domain.
- [ ] AAD does not contain secrets or unnecessary personal data.
- [ ] Decryption/unwrapping executes only after application-layer authorization.
- [ ] Application does not try every key in the key ring to find one that decrypts.
- [ ] Policies define caching and memory lifetime for plaintext DEKs.
- [ ] A method exists to identify objects still dependent on old KEK versions.

**Evidence to inspect:** envelope format, data model, sanitized sample metadata, KMS usage policies, and AAD/integrity tests.

## 11. Gate 7: IAM and Key Usage Permissions

This is a critical gate because a non-exportable key can still be abused via `Decrypt`, `Sign`, or `Unwrap` APIs.

- [ ] Each workload uses its own identity; unrelated services do not share credentials.
- [ ] Workload identities or short-lived credentials are preferred.
- [ ] Only necessary operations are granted to each principal.
- [ ] Permission scope is restricted by key, project, tenant, and environment.
- [ ] Application consumers lack create, rotate, export, or destroy permissions unless required.
- [ ] Key administrators do not implicitly hold permission to read business data.
- [ ] Auditors can read audits/metadata yet cannot use keys.
- [ ] Policy changes, exports, disables, or destroys require proper approval.
- [ ] Dual control or separation of duties exists for high-risk operations when required.
- [ ] Processes exist to revoke roles, sessions, and credentials when workloads decommission.
- [ ] Negative authorization tests exist for unauthorized principals.
- [ ] Inherited permissions from groups, projects, and organizations are reviewed.

**Evidence to inspect:** IAM policies, key policies, role bindings, identity mappings, access reviews, and deny tests.

## 12. Gate 8: Rotation and Version Management

- [ ] A rotation policy exists based on schedule or risk triggers.
- [ ] Policy clarifies which key types require rotation and whether new key material is generated.
- [ ] Clear current version and version history exist.
- [ ] New versions are verified prior to cutover.
- [ ] New encrypt/sign operations use the current version after cutover.
- [ ] Historical data decrypt/verify continues working with old versions during permitted periods.
- [ ] Rewrapping occurs on KEK changes and re-encryption occurs when DEKs must change.
- [ ] Rotation workflows support idempotency, retries, backoff, and concurrency handling.
- [ ] Consumers that have not switched versions are tracked.
- [ ] Rollback does not revert the system to a compromised key.
- [ ] Old versions are disabled/retired/destroyed only after checking dependencies and retention.
- [ ] Rotation tests have run in a production-like environment.

**Evidence to inspect:** rotation policy, workflow logs, key version metadata, migration reports, and test results.

## 13. Gate 9: Backup and Recovery

Recoverability must be proven through drills, not merely by backup jobs reporting success.

- [ ] Data backups preserve necessary key ID/version metadata.
- [ ] Key backups or HSM states use properly designed and protected mechanisms.
- [ ] Restore permissions are restricted and require approval.
- [ ] Backups do not expose key material into ordinary file stores.
- [ ] Key version retention aligns with backup/archive retention.
- [ ] Runbooks exist for restoring encrypted data.
- [ ] Restores have been tested in an isolated environment.
- [ ] Restored data decrypts and passes integrity checks.
- [ ] RTO/RPO related to KMS/HSM and key availability are verified.
- [ ] Plans exist for region/provider outages if required by architecture.
- [ ] Key versions still required to restore data are not destroyed.

**Evidence to inspect:** backup policies, restore drill reports, key retention policies, recovery runbooks, and checksum results.

## 14. Gate 10: Revocation and Key Destruction

- [ ] Clear criteria exist for disable, revoke, retire, and destroy.
- [ ] Emergency procedures exist when key material or credentials are exposed.
- [ ] Principals can be blocked from making further unauthorized cryptographic calls.
- [ ] Certificate revocation is handled via CRL/OCSP or an appropriate mechanism.
- [ ] Inventories exist of dependent consumers, ciphertexts, encrypted DEKs, and backups.
- [ ] Rewrap/re-encryption completes or approved exceptions exist prior to destruction.
- [ ] Retention/legal hold reviews are performed.
- [ ] Destruction requires approvals and audits per policy.
- [ ] Post-destruction state is verified.
- [ ] No uncontrolled copies of key material remain in backups, hosts, or artifacts.

**Evidence to inspect:** destruction policies, revocation workflows, approval records, dependency reports, and audit events.

## 15. Gate 11: Auditing and Monitoring

- [ ] KMS/HSM audit logging is enabled for critical operations.
- [ ] Events include principal, key ID/version, operation, timestamp, and outcome per source capability.
- [ ] Logs are shipped to a storage location with separate access controls.
- [ ] Read, write, delete, and retention-change permissions are separated.
- [ ] Appropriate integrity protection and retention exist.
- [ ] Key material, plaintext, tokens, or secrets are never logged in events.
- [ ] Dashboards exist for key usage, versions, errors, and quotas.
- [ ] Alerts exist for abnormal Decrypt/Sign/Unwrap activity.
- [ ] Alerts exist for unfamiliar principals, policy changes, and export operations.
- [ ] Alerts exist for keys nearing expiration or stalled rotation workflows.
- [ ] Alerts exist for dropped audit events, ingestion lag, or missing heartbeats.
- [ ] Alerts have owners, severities, evidence, and runbooks.

**Evidence to inspect:** audit configurations, sanitized sample events, dashboards, alert rules, and alert delivery tests.

## 16. Gate 12: Incident Response and Operations

- [ ] Key compromise runbooks and contact lists exist.
- [ ] Runbooks distinguish key material exposure, unauthorized key usage, and credential compromise.
- [ ] Blast radius can be determined by key ID, version, principal, and resource.
- [ ] Containment procedures exist to revoke credentials, restrict permissions, or disable keys.
- [ ] Plans exist to create replacement keys and update consumers.
- [ ] Guidance exists for rewrapping/re-encrypting and verifying data.
- [ ] Procedures exist to restore services and inspect backups.
- [ ] Procedures exist to retain or destroy old keys post-incident.
- [ ] At least one system-relevant scenario has been drilled.
- [ ] Post-incident reviews and action tracking exist.

**Evidence to inspect:** runbooks, on-call schedules, tabletop exercises, sample incident records, and action items.

## 17. Gate 13: Application and Deployment Readiness

- [ ] Applications obtain keys via approved providers/APIs without hard-coded keys.
- [ ] Key ID/version is stored alongside ciphertext or corresponding metadata.
- [ ] Applications enforce authorization prior to decrypt/unwrap.
- [ ] Applications handle authentication tag failures and provider errors safely.
- [ ] No fallback to weak algorithms or default keys exists.
- [ ] Plaintext or key material is never logged.
- [ ] Secrets/certificates are mounted or distributed to the right workloads.
- [ ] Deployments do not bake private keys into images.
- [ ] Rolling deployments check all replicas and regions.
- [ ] Health checks exist for KMS/HSM dependencies.
- [ ] Appropriate rate limits, retries, and timeouts exist.
- [ ] Mechanisms handle KMS unavailability without broadening permissions or bypassing encryption.

**Evidence to inspect:** application configurations, deployment manifests, code reviews, integration tests, and runtime logs.

## 18. Gate 14: Security and Operational Testing

Minimum required tests:

- [ ] Encrypt/decrypt round-trip for valid data.
- [ ] Modified ciphertext/tag/AAD must be rejected.
- [ ] Nonces/IVs comply with uniqueness strategy.
- [ ] Unauthorized principals are denied.
- [ ] Tenant A workloads cannot access tenant B keys/data.
- [ ] Rotation preserves readability of historical data.
- [ ] Newly written data uses the new key version after cutover.
- [ ] Rewrap/re-encryption can resume after a worker crash.
- [ ] Pre-rotation backups restore successfully.
- [ ] KMS timeouts/throttling do not corrupt workflow state.
- [ ] Audit events are recorded and queryable.
- [ ] Alerts reach the right owners on abnormal behavior.
- [ ] Runbooks have been drilled with result evidence.

Never use production keys or production data to test destruction, export, or intentional key exposure. Use independent test resources and synthetic data.

## 19. Gate 15: Documentation and Change Management

- [ ] Architecture and threat model are owner-approved.
- [ ] Key inventory and certificate inventory are up to date.
- [ ] Policies exist for generation, access, rotation, backup, recovery, and destruction.
- [ ] Operational and incident response runbooks exist.
- [ ] Lists of owners, approvers, and on-call contacts exist.
- [ ] Change records exist for policy and key lifecycle changes.
- [ ] Periodic review and exception handling processes exist.
- [ ] Workload onboarding/offboarding guides exist.
- [ ] Processes exist to update docs when key owners or consumers change.
- [ ] Retention exists for audit evidence and readiness records.

## 20. Classifying Findings

Classify findings based on impact and exploitability:

| Severity | Examples | Impact on go-live |
|---|---|---|
| Critical | Production key material exposed; unidentified principal holds broad decrypt permissions; unable to protect or recover critical data | No-Go |
| High | Key storage violates policy; overly broad permissions; no rotation/recovery; critical audits disabled | Usually No-Go until remediated or a high-level justified exception is granted |
| Medium | Missing secondary alerts, incomplete inventory in limited scope, stale docs while actual controls have evidence | May be Conditional Go with owner and deadline |
| Low | Missing descriptions, suboptimal dashboards, or issues not weakening core controls | Acceptable with action items |

Do not add up `PASS` counts to offset a Critical or High finding. Readiness is a decision based on mandatory gates and residual risk, not a simple average.

## 21. Go / Conditional Go / No-Go Rules

### Go

Choose Go when:

- All mandatory gates pass.
- No unresolved Critical or High findings remain.
- Evidence exists for key protection, access control, rotation, recovery, and auditing.
- Operational and incident response owners are assigned.
- Remaining exceptions carry acceptable risk per process.

### Conditional Go

Consider only when:

- Zero Critical findings exist.
- Remaining gaps are bounded in scope and do not undermine core controls.
- Temporary mitigations are already deployed.
- Owners, deadlines, completion criteria, and authorized risk acceptance are recorded.
- Automatic halt or rollback conditions exist if risk increases.

### No-Go

Choose No-Go when:

- It is unknown which keys protect production data or who is accountable.
- Key material/credentials are exposed or show signs of active abuse.
- Inappropriate principals hold broad decrypt/sign/export permissions.
- Data cannot be recovered due to missing key versions or backups.
- No rotation/containment mechanism exists for critical keys.
- Auditing is disabled or insufficient to investigate sensitive operations.
- Critical/High findings lack reliable compensating controls.

## 22. Hands-On Exercise: Evaluating a Sample System

Suppose the development team supplies the following details:

- DEKs are generated via KMS `GenerateDataKey`.
- Encrypted DEKs are stored in the same record as the ciphertext.
- KEKs reside in KMS, yet all services in the project share one service account.
- The service account has `Encrypt` and `Decrypt` permissions across the entire key ring.
- Automatic KEK rotation is enabled, yet no rewrap dependency report exists.
- Database backups run daily; no post-rotation restore evidence exists.
- KMS audit logs are enabled, yet only the cloud administrator group has read access.
- Alerts fire only when KMS API calls fail; no `Decrypt` spike alert exists.
- The key compromise runbook only says to contact security without specific containment steps.

### Tasks

1. Evaluate each statement against the checklist and assign `PASS`, `FAIL`, `PARTIAL`, `N/A`, or `NOT TESTED`.
2. Record at least six findings, each with risk, evidence to collect, and remediation action.
3. Identify which findings are Critical/High and can block go-live.
4. Propose distinct permissions for writers, readers, migration workers, and auditors.
5. Design a backup restore test following KEK rotation.
6. Propose at least three alerts for abnormal key usage.
7. Make a Go, Conditional Go, or No-Go decision and justify it.

### Analysis Hints

| Finding | Initial assessment | Reason |
|---|---|---|
| One shared service account | `FAIL` | Hard to establish accountability and restrict permissions per workload |
| `Decrypt` across entire key ring | `FAIL` | Permissions exceed each service's needs |
| Missing rewrap dependency report | `NOT TESTED` | Unproven that data and encrypted DEKs have transitioned versions |
| Unverified post-rotation restore | `NOT TESTED` | Recoverability has not been demonstrated |
| Audit logs readable only by cloud admins | `PARTIAL` | Lacks independent audit access; creates admin dependency |
| No `Decrypt` spike alert | `FAIL` | Difficult to detect key usage abuse early |
| Runbook only says contact security | `FAIL` | Lacks containment, scoping, rotation, and recovery steps |

With the available information, the appropriate decision is No-Go until shared permissions are separated, restores are drilled, version dependencies are identified, independent audit access is configured, and the incident runbook has full steps. If the organization chooses an alternative path, explicit evidence and risk approval are required.

## 23. Readiness Record Template

Use the template below to record evaluation results. Values are illustrative and must be replaced with actual project data.

~~~yaml
production_key_readiness:
  service: customer-records
  environment: production
  assessment_date: 2026-11-28
  assessor: platform-security
  owner: customer-platform

  decision:
    status: NO_GO
    rationale: "Shared identity has broad decrypt access; restore and incident response are unverified."

  scope:
    keys:
      - key_id: customer-records-kek
        purpose: key-encryption
        owner: customer-platform
      - key_id: customer-records-dek
        purpose: data-encryption
        owner: customer-platform

  findings:
    - id: KEY-READY-001
      severity: high
      status: open
      description: "Multiple services share a principal with broad decrypt permission."
      owner: platform-iam
      due_date: 2026-12-05

    - id: KEY-READY-002
      severity: high
      status: open
      description: "Backup restore after KEK rotation has not been demonstrated."
      owner: customer-platform
      due_date: 2026-12-08

  evidence:
    architecture: "ARCH-REVIEW-021"
    access_review: "IAM-REVIEW-114"
    restore_test: "NOT-AVAILABLE"
    audit_sample: "KMS-AUDIT-SAMPLE-08"
~~~

Readiness records do not contain secrets, private keys, plaintext DEKs, or credentials. Store only key references, findings, owners, and evidence IDs.

## 24. Evidence Required Before Sign-Off

A solid package should include:

| Group | Minimum evidence |
|---|---|
| Architecture | Data flow diagrams, key flows, trust boundaries, and threat model |
| Inventory | Key IDs/versions, purposes, owners, consumers, and dependencies |
| Key protection | KMS/HSM configurations, exportability, storage policies |
| Access control | IAM/key policies, role mappings, access reviews, and deny tests |
| Crypto implementation | Algorithms/modes, nonce strategy, AAD, library versions, and tests |
| Rotation | Rotation policy, version transitions, migration/rewrap reports |
| Recovery | Backup policy, restore evidence, RTO/RPO, and retention |
| Audit | Sample events, access policies, integrity/retention, and query tests |
| Monitoring | Dashboards, alert rules, delivery tests, and owners |
| Incident response | Runbooks, tabletop results, and escalation paths |
| Operations | On-call, change records, exception approvals, and lifecycle owners |

If evidence contains sensitive data, store only a reference to the controlled evidence repository. Do not copy key material into the readiness package.

## 25. Pre-Go-Live Summary Checklist

### Inventory and Design

- [ ] All production keys have owners, purposes, and consumers.
- [ ] Trust boundaries, data flows, and blast radii are described.
- [ ] KMS/HSM or key providers are approved.

### Cryptography and Key Protection

- [ ] Algorithms/modes are approved; AEAD is used where appropriate.
- [ ] Nonces/IVs and AAD are properly managed.
- [ ] Keys are generated securely, separated from data, and not hard-coded.
- [ ] Plaintext DEKs and private keys are protected in memory and runtime.

### Permissions and Lifecycle

- [ ] Distinct workload identities and least privilege.
- [ ] Rotation, revocation, backup, restore, and destruction policies exist.
- [ ] Legacy data and backups remain accessible after rotation.
- [ ] Dual control exists for sensitive operations where needed.

### Observability and Response

- [ ] Audit events are complete and protected.
- [ ] Alerts exist for usage anomalies, policy changes, and pipeline gaps.
- [ ] Key compromise runbooks are executable.
- [ ] Owners, on-call, and escalation paths exist.

### Evidence and Decision

- [ ] Mandatory gates have evidence.
- [ ] Critical/High findings are closed or have authorized decisions.
- [ ] Exceptions have owners, deadlines, and mitigations.
- [ ] Go/Conditional Go/No-Go is explicitly recorded with approvers.

## 26. Self-Check Questions

1. Why are inventory and ownership the first conditions of production readiness?
2. Why can a non-exportable key still be abused?
3. What is the difference between rewrapping a DEK and re-encrypting data?
4. Why does a successful backup not prove a successful restore?
5. Which permissions should be separated from an application workload's decrypt permission?
6. What evidence is needed to confirm rotation is complete?
7. Why should audit logs have readers independent of key administrators?
8. When does a finding force a No-Go decision?
9. Why should average scores not offset a Critical finding?
10. What information must a readiness record store and what data must be excluded?

## 27. Suggested Answers

1. Inventory establishes which keys exist, who is accountable, and what data depends on them. Without this, scope, rotation, or recovery cannot be evaluated.
2. Principals can invoke `Decrypt`, `Sign`, or `Unwrap` APIs without needing to export key material.
3. Rewrapping replaces the KEK protecting the encrypted DEK; re-encrypting replaces the DEK used to encrypt data ciphertext.
4. A backup job only proves data was written. Restore also depends on key versions, permissions, metadata, KMS/HSM availability, and integrity.
5. Export, create, rotate, change policy, disable, and destroy typically need separation from workload encrypt/decrypt permissions.
6. Current version, consumer coverage, old data readability, new data using new version, audit events, and old version state.
7. Separating permissions reduces the risk that administrators can alter or hide evidence of key operations.
8. When key material is exposed, decrypt/sign permissions are overly broad, data is unrecoverable, or critical keys lack containment.
9. A broken core control cannot be compensated for by many minor passing items.
10. Store gate statuses, findings, owners, timestamps, key references, and evidence IDs; never store private keys, secrets, tokens, or plaintext.

## 28. Conclusion and Deliverables to Submit

The production key readiness checklist evaluates a key management system through verifiable gates. A reliable go-live decision must rely on complete inventory, clear architecture and trust boundaries, proper algorithms, secure key generation/storage, least-privilege permissions, controlled rotation, tested backup/restore, investigable audits, and executable incident response. Every finding needs a severity, evidence, owner, and due date. Critical or High issues in core controls usually must block go-live until remediated or granted an authorized exception.

**Exercise deliverables:**

1. Checklist populated with statuses for each gate.
2. List of findings with severity, evidence, owner, and due date.
3. Readiness evidence package stored in a controlled repository.
4. Rotation and backup/restore test results.
5. Go, Conditional Go, or No-Go decision with rationale and approvers.
