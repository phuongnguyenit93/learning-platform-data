# Compliance Evidence

**Compliance evidence** is the set of verifiable records used to prove that a key protection control has been designed, approved, implemented, and operated in accordance with applicable requirements. In cryptographic key management, evidence may include key inventories, KMS/HSM policies, effective permission listings, access reviews, audit events, rotation records, backup/restore test results, dual-control minutes, and destruction confirmations.

Compliance evidence must answer three questions: which requirement the organization must satisfy; which control satisfies that requirement; and which records prove the control operated within the assessed scope and timeframe. A policy file demonstrates that a control was designed, yet does not prove operators executed it correctly. A screenshot may depict state at a single instant, yet does not prove that state persisted across the entire review period.

Within **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, compliance evidence connects the key lifecycle, cryptographic policy, KMS/HSM, access control, backup/recovery, rotation, destruction, audit retention, and assurance. The objective is producing evidence with clear provenance, completeness, accurate scope, tamper protection, and no disclosure of key material or business secrets.

## 1. What Does Compliance Evidence Prove?

An assurance program generally must prove both the design and actual operation of controls.

- **Design evidence:** shows the control is designed to address a risk, with an owner, scope, workflow, and success criteria. Examples: key management policy, cryptoperiod standard, access control matrix, and backup procedures.
- **Implementation evidence:** shows the control is configured on systems. Examples: KMS key policies, HSM partition configurations, IAM roles, audit trail settings, and storage retention locks.
- **Operating evidence:** shows the control operated during the review period. Examples: approved access reviews, completed rotation runs, restore test outputs, and handled alerts.
- **Outcome evidence:** shows the resulting state after the control executed. Examples: revoked principals no longer have effective access, backups successfully restore sample data, or older keys no longer create new signatures.

Not every control needs four distinct artifacts. However, assessors must distinguish procedural documentation from execution and outcome evidence. Avoid using a policy PDF to conclude that every production key complies with that policy.

## 2. From Requirements to Evidence

Traceability should begin with a requirement or control objective, then map to risk, control, owner, system, and evidence artifacts.

| Component | Question | Example in Key Management |
|---|---|---|
| Requirement | What must be met? | Production keys may only be used by authorized workloads |
| Risk | What happens if unmet? | Unauthorized workload decrypts customer data |
| Control objective | What is the desired state? | Key usage permissions are restricted by identity, purpose, and tenant |
| Control activity | How is the control carried out? | KMS policies, workload identity, ABAC, and access reviews |
| Control owner | Who is accountable? | Key owner or platform security owner |
| Evidence | Which records prove it? | Policy snapshot, effective access report, review decisions, and audit events |
| Assessment | Is evidence sufficient and reliable? | Reconciling policies, usage logs, and remediation outcomes |

This mapping creates traceability from requirement to artifact. If one requirement relies on multiple controls, specify which control is primary, which are compensating, and which evidence supports each part.

## 3. Do Not Equate Evidence with Compliance

Having artifacts does not automatically mean the organization is compliant. A config file may be stale, a log may lack provenance, a vendor report may omit the system in use, or a review may have completed while findings remain unremediated.

When evaluating, determine:

- Does the requirement actually apply to this organization, system, data, and assessment period?
- Does the designed control address the right risk?
- Does evidence originate from an authoritative source for the right timeframe?
- Does evidence scope cover the entire population under examination?
- Are there open exceptions, gaps, failures, or pending remediations?
- Are conclusions strictly bounded to what the evidence actually proves?

An assurance report should draw conclusions only within the examined scope. For example, one successful restore test on a single key family does not prove backups across every region are recoverable.

## 4. Common Standards and Reference Frameworks

Organizations often work across multiple governance frameworks, technical standards, contractual mandates, and regulations. These documents serve distinct purposes; map them by exact version and applicability scope.

| Reference Framework | Typical Use in Key Management Assurance | Evidence Collection Considerations |
|---|---|---|
| ISO/IEC 27001 and 27002 | Information security management system and control guidance | Prove controls operate within the ISMS, with owners, risk treatment, and ongoing execution |
| NIST SP 800-57 | Cryptographic key management guidance | Used to shape policies on key types, lifecycle, cryptoperiods, and protection |
| NIST SP 800-53 | Catalog of security and privacy controls | Map access, audit, configuration, contingency, and cryptographic protection controls |
| FIPS 140-3 | Requirements and validation program for cryptographic modules | Verify exact module, version, mode, and certificate scope; do not extrapolate to whole system |
| PCI DSS | Requirements for protecting payment account data where applicable | Tie evidence to CDE, key custodians, key procedures, and relevant access controls |
| SOC 2 Trust Services Criteria | Criteria for evaluating service controls | Distinguish system description, control design, test results, and complementary user entity controls |
| Legal/contractual mandates | Industry, regional, or customer obligations | Document specific clauses, scope, timelines, and approved interpretations |

These are common references, not a claim that every standard applies to every organization or demands identical artifacts. Use official active versions, define scope, and obtain sign-off from legal/compliance owners on mappings.

## 5. Evidence Matrix for Key Management

An evidence matrix translates abstract requirements into collectable, verifiable records.

| Control Area | Control Objective | Example Evidence |
|---|---|---|
| Key inventory | Know all critical keys, owners, purposes, and states | Inventory snapshot, reconciliation report, orphan-key findings |
| Key generation | Keys are generated using approved random sources/providers | KMS/HSM creation events, key metadata, configuration baseline |
| Key storage | Key material is protected and exportability is restricted | HSM/KMS config, keystore ACLs, non-exportable attributes |
| Key usage | Only authorized principals invoke operations | Effective access report, policy snapshot, operation audits |
| Key distribution | Key references/certificates are issued to right identities and purposes | Certificate issuance, grant records, approvals, and recipient inventory |
| Rotation | Keys rotate per policy and dependencies are handled | Rotation plan/runs, version history, rewrap/re-encrypt reports |
| Backup/recovery | Keys and data are recoverable per requirements | Backup manifest, quorum records, restore tests, and verification results |
| Revocation/destruction | Keys are revoked/destroyed per procedure | Approvals, provider state transitions, destruction attestations, and dependency checks |
| Access review | Permissions are certified and remediated | Review snapshot, certifier decisions, tickets, and post-change access checks |
| Audit/monitoring | Events are logged, protected, and alerted | Audit configuration, sample events, integrity reports, alert cases |
| Incident response | Compromises are handled and impact is scoped | Incident timeline, containment records, emergency rotation, and closure reports |

The matrix should also list control ID, requirement reference, owner, frequency, population, evidence source, retention class, reviewer, and status. Never let one artifact represent every control area if it fails to prove each individual objective.

## 6. Defining Scope and Population

A common flaw is presenting evidence from a few handpicked keys while claiming compliance for the entire system. Before collecting evidence, define the population and how completeness is proven.

Example scope items may include:

- All KMS keys belonging to production accounts/projects during the period.
- All HSM partitions holding critical KEKs or signing keys.
- All principals authorized for `Decrypt`, `Sign`, `Export`, `CreateGrant`, or policy administration.
- All key versions due for rotation during the period.
- All backup/restore operations involving in-scope keys.
- All disable, revoke, or destroy events during the assessment period.

Population sources may be KMS inventories, CMDBs, cloud account lists, HSM inventories, IAM exports, or service catalogs. Reconcile authoritative sources to uncover unregistered keys or omitted accounts.

If sampling, record sampling methodology, total population, sample size, selection criteria, and conclusion limits. A small random sample does not prove every item passes; risk-based targeted samples are helpful but not statistically representative of the whole population.

## 7. Evidence Quality

Sound evidence must satisfy the following properties:

- **Relevant:** directly addresses the requirement/control objective.
- **Sufficient:** adequate scope, timeframe, and detail to support conclusions.
- **Reliable:** sourced authoritatively with clear integrity and provenance.
- **Timely:** produced within the assessment period with timestamps proving currency.
- **Complete:** omits no relevant population items, events, pages, or files.
- **Understandable:** accompanied by schema, field definitions, context, and interpretation notes.
- **Reproducible:** assessors can repeat queries or verify digests/manifests.
- **Protected:** avoids exposing key material, credentials, or data beyond intended purpose.

Screenshots often lack metadata regarding queries, filters, timestamps, and total result counts. Prefer structured exports from APIs/reporting services accompanied by query, filter, timestamp, account/region, and checksums. Screenshots can add UI context, but should not be the sole evidence where machine-readable data can be exported.

## 8. Collection Sources and Provenance

Every artifact must identify its originating system, the collecting person or service, and any downstream processing steps.

| Source | Artifact | Verification Points |
|---|---|---|
| KMS API/audit service | Key metadata, operation events, policies, and grants | Account/region, query filter, API version, timestamp, and pagination |
| HSM management interface | Partitions, roles, key attributes, audit logs | Device identity, firmware, operator, export completeness |
| IAM/identity provider | Roles, groups, trusts, workload identities, and access reports | Effective access, federation, and snapshot time |
| Key inventory/CMDB | Owners, purposes, classifications, and dependencies | Sync time, missing records, stale owners, and reconciliation |
| CI/CD/configuration management | Deployments, policy changes, approvals, and artifact versions | Commit/build reference, actor, and release environment |
| Backup/recovery platform | Backup manifests, restore jobs, and results | Backup ID, key reference, integrity, and test scope |
| Ticketing/change system | Approvals, exceptions, incidents, and remediations | Approvers, scope, status, and expiration |
| SIEM/log archive | Audit events, alerts, investigation evidence | Ingest lag, retention, integrity, and source reference |

Never treat filenames or email senders as sufficient provenance. Artifacts require source system, resource/account, extraction time, query/filter or export ID, and an accountable owner.

## 9. Evidence Collection Pipeline

Evidence collection should be standardized to cut manual work, retain metadata, and produce reproducible records.

```mermaid
flowchart TD
    A[Control requirement] --> B[Evidence plan + scope]
    B --> C[Authorized source systems]
    C --> D[Collect snapshots / events / approvals]
    D --> E[Validate schema, scope and completeness]
    E --> F[Redact secrets and minimize data]
    F --> G[Hash + manifest + provenance]
    G --> H[Protected evidence repository]
    H --> I[Reviewer / assessor]
    I --> J[Finding / remediation]
    J --> K[Retest and closure evidence]
```

Pipelines can automatically pull snapshots, normalize schemas, compute digests, and build manifests. However, interpretation, owner attestation, exception evaluation, and compliance conclusions still require authorized personnel. Never let an automation job generate control evidence and self-approve compliance outcomes without independent oversight.

## 10. Evidence Manifest

A manifest is a structured description of an artifact bundle. It helps assessors map files to controls, locate sources, verify collection times, and check digests.

A manifest may include:

| Field | Meaning |
|---|---|
| `evidenceId` | Unique identifier |
| `controlId` / `requirementRef` | Supported control and requirement |
| `scope` | Account, region, environment, key family, or assessment period |
| `sourceSystem` | System issuing the data |
| `sourceReference` | API export ID, query ID, audit range, or ticket reference |
| `collectedAt` | Collection timestamp |
| `collector` | Identity of the collector or operator |
| `schemaVersion` | Format version |
| `artifactName` | Artifact name inside the repository |
| `digestAlgorithm` / `digest` | Hashing algorithm and digest of artifact contents |
| `classification` | Classification level and access conditions |
| `retentionClass` / `holdId` | Retention schedule and hold if applicable |
| `reviewStatus` | Collected, validated, accepted, rejected, or needs follow-up |

A manifest alone does not prove an artifact is accurate. It preserves linkage and detects post-digest modification. Assessors still verify source, scope, queries, completeness, and data semantics.

## 11. Integrity, Authenticity, and Chain of Custody

These three concepts are related yet distinct:

- **Integrity:** detecting whether an artifact changed after inspection time, typically via hashes, checksums, signatures, or immutable storage.
- **Authenticity/provenance:** proving an artifact originated from a trusted source or identity. A plain hash does not prove who created a file.
- **Chain of custody:** recording who collected, accessed, copied, transferred, processed, and approved an artifact over time.

A chain-of-custody log should record evidence ID, digest at collection, actor, timestamp, action, source/destination, reason, and post-transfer verification results. If an artifact is redacted or converted across formats, track its relationship to the original, operator, method, and digests of each version.

SHA-256 detects tampering when the original digest is independently protected. If an attacker can alter both the artifact and the manifest/digest, hashing alone fails. For critical evidence, sign manifests digitally, apply trusted timestamps, or use immutable repositories with segregated administrative access.

## 12. Protecting the Evidence Repository

Evidence may contain key IDs, principals, account topologies, IPs, tenants, policies, and operational details. Protect the repository as a sensitive asset.

- Separate administrative accounts/projects and identities from production KMS/HSM where architecturally suitable.
- Enforce RBAC/ABAC separating control owners, collectors, reviewers, auditors, and repository administrators.
- Encrypt in transit and at rest; keys protecting evidence should have a dedicated purpose.
- Enable versioning, immutability/WORM, or retention locks for preserved artifacts.
- Audit reads, downloads, replacements, deletions, shares, holds, and retention changes.
- Separate permissions to upload, approve, administer retention, and purge.
- Require MFA or workload identity for sensitive access; restrict sessions and downloads.
- Monitor external sharing, bulk exports, and anomalous access.
- Test backups/restores and integrity verification of the evidence repository itself.

Never place raw key material, private keys, passwords, PINs, tokens, or secrets into evidence. If a source artifact inadvertently contains secrets, follow incident/data-handling policies, produce a controlled redacted version, and store secure mappings if retaining the original is strictly necessary.

## 13. Evidence of Key Inventory and Ownership

To prove the organization governs its key assets, maintain a complete inventory reconcilable with provider sources.

Evidence should include:

- Point-in-time key inventory snapshot.
- List of in-scope KMS accounts/projects, regions, HSM clusters, and partitions.
- Key ID/version, purpose, algorithm, owner, environment, status, and rotation dates.
- Mapping of keys to applications, tenants, data classes, and dependencies.
- Reconciliation reports comparing internal inventory against API/provider inventories.
- Lists of ownerless keys, missing metadata, orphaned keys, or out-of-policy keys.
- Tickets and remediation results for findings.

An outdated inventory snapshot does not prove current state. When using snapshots for an assessment window, document the snapshot date and how keys created or deleted afterward are handled. For rapidly changing populations, period-start/period-end snapshots plus event logs may be needed to reconstruct changes.

## 14. Evidence of Key Generation and Storage

Evidence for key generation and storage must demonstrate origin, configuration, and protective boundaries.

| Control | Suitable Evidence |
|---|---|
| Approved generation method | KMS/HSM generation events, provider references, algorithms, and key sizes |
| CSPRNG/provider | Module/provider configurations, validation status, and runtime versions |
| Non-exportable keys | Key attributes, HSM/KMS metadata, tests, or provider attestations |
| Keystore protection | File ACLs, owners, mount configs, encryption, and access reviews |
| Separation of duties | Role matrices, privileged access listings, and approval records |
| Key backups | Backup policies, key wrapping references, quorum records, and restore evidence |

If using a certified or validated HSM, verify exact module name, hardware/firmware version, operational environment, and certificate status. Validation of a cryptographic module does not automatically prove the application, IAM, network, backups, or overall key management process comply.

## 15. Evidence of Access Control

Access evidence must capture both granted permissions and effective access after combining all policy layers.

Artifacts may include:

- Snapshots of key policies, IAM policies, resource policies, and grants.
- Group memberships, trust relationships, and workload identity mappings.
- Effective access reports for `Encrypt`, `Decrypt`, `Sign`, `Export`, `Rotate`, `Disable`, and `Destroy`.
- ABAC policy versions alongside attribute sources such as tenant, purpose, environment, and key status.
- Access review snapshots, certifier decisions, and remediation tickets.
- Revocation proof and post-change negative tests.
- Lists of break-glass, vendor/support identities, and exception permissions.

A single JSON policy may obscure inherited permissions from groups or resource policies. Evidence should include effective access calculations or clearly state limitations if a provider cannot compute them completely. Document permissions capable of modifying policies or creating grants, as these represent privilege escalation paths.

## 16. Evidence of Rotation and Cryptoperiods

Rotation evidence must prove the workflow executed required steps, not merely that a new version creation event fired.

An evidence package may include:

1. Policy/cryptoperiod and due-date calculations.
2. Key inventory snapshot and dependency graph.
3. Rotation plan, strategy, and approval/change tickets.
4. KMS/HSM event creating the new key version.
5. Rewrap/re-encryption reports and processed object counts.
6. Canary/rollout results and active consumer versions.
7. Verification that new data decrypts/verifies properly.
8. Backup/replica/archive verification.
9. Old key state: verify-only, unwrap-only, disabled, or retired per policy.
10. Exceptions, remaining dependencies, and closure plans.

A `CreateKeyVersion` event alone does not confirm rotation is complete. Verify workloads switched to the new version and historical data remains readable as required.

## 17. Evidence of Backup and Recovery

Backup evidence must prove backups are created, protected, stored, and recoverable. A successful backup job proves only that data was written per job criteria—not that the whole system can recover.

Records should include:

- Backup scope, key ID/version, dataset, and timestamps.
- Backup manifests, checksum/integrity results, and storage locations.
- Protecting backup keys, wrapped DEK references, and access permissions.
- Creator, approvers, and quorum/dual-control records if applicable.
- Restore test plan, environment, and tested samples or population.
- Recovery outcomes, decrypt/verify results, and completion duration.
- Findings, errors, remediations, and retest results.
- Target RTO/RPO alongside measured outcomes.

Never place raw keys or PINs in restore records. If an HSM uses M-of-N, log participant/role lists and ceremony outcomes per policy without recording secret shares or data sufficient to reconstruct shares.

## 18. Evidence of Revocation and Destruction

Revocation and destruction can break decryption or verification capability. Evidence must show decisions were approved, dependencies assessed, and the provider executed the desired state.

| Phase | Evidence |
|---|---|
| Request | Key ID/version, owner, reason, scope, and ticket |
| Dependency assessment | Datasets, backups, replicas, archives, certificates, and remaining consumers |
| Approval | Approver, dual control, legal hold check, and decision time |
| Execution | Provider operation ID, actor, timestamp, and outcome |
| Verification | Key state, blocked operation tests, HSM/KMS confirmations, or destruction attestations |
| Closure | Inventory update, audit reference, exceptions, and retention records |

A `PendingDeletion` state is not proof that key material has been destroyed. Apply exact provider semantics—such as waiting windows, cancellation capabilities, and terminal states. If physical zeroization cannot be proven, describe the exact assurance the provider offers rather than claiming stronger guarantees than evidence supports.

## 19. Evidence of Auditing and Monitoring

Audit evidence must prove log sources are enabled, events are delivered, and records are protected.

Artifacts may include:

- Audit configurations/trails and list of in-scope event sources.
- Sample events containing principal, key reference, action, timestamp, outcome, and request ID.
- Ingest/coverage reports, producer heartbeats, and pipeline gap alerts.
- Integrity manifests, signatures/checkpoints, and WORM/object lock configurations.
- Retention schedules, legal hold registries, and purge evidence.
- Alert rules, incident/case records, and handling evidence.
- Access reviews for the audit repository and permissions to alter logging configurations.

A log sample does not prove every event was recorded. Define population, timeframe, producers, and mechanisms detecting log gaps. Where a source lacks operation-level auditing, document the limitation and compensating evidence from gateways/provider adapters.

## 20. Vendor and Third-Party Evidence

Cloud KMS, HSM services, certificate authorities, or managed key services may provide SOC reports, ISO certificates, FIPS validation references, audit exports, or service assurance documents.

When relying on third-party evidence, verify:

- Exact legal entity, service, region, and product tier in use.
- Report/certificate validity covering the assessment period.
- Scope and system boundary encompass the actual service used.
- How subservice organizations and carve-out methods are described.
- Which Complementary User Entity Controls (CUECs) the customer must implement.
- Exceptions, qualifications, bridge letters, and gaps between reporting periods.
- Whether customer-side tenant/account configuration evidence is also required.

Vendor certifications do not replace evidence of how the organization configures and operates the service. For example, an HSM service may hold certifications while customer IAM policies still grant overly broad `Decrypt` access.

## 21. Sampling and Evaluation Methods

When populations are too large to inspect every item, assessors may sample using risk-based or statistical methods. Document the methodology before selecting samples to avoid cherry-picking easy items.

Elements to document:

- Population definition and total count.
- Time period and extraction source.
- Sampling method: random, stratified, risk-based, or judgmental.
- Sample size, seed/selection logic, and stratification criteria.
- Handling of missing or unreadable evidence.
- Exception rates and sample expansion rules upon discovering errors.
- Scope limits of sample-based conclusions.

For highly sensitive permissions—such as export, destroy, HSM administrator, or break-glass—reviewing 100% of the population may be preferable to sampling. For high-volume events, combine continuous monitoring with targeted pipeline-quality sampling.

## 22. Findings, Exceptions, and Remediation Evidence

A finding must link requirement, control, evidence, risk, owner, and corrective action. Never write vague findings like "bad policy" or "missing logs."

A well-formed finding includes:

- Finding ID, severity, and detection date.
- Affected requirement/control objective.
- Scope/population and evidence references.
- Condition: what was actually observed.
- Criteria: which requirement or policy must be met.
- Cause: root cause if identified.
- Risk/impact: likelihood and consequences.
- Corrective action, owner, due date, and approvals.
- Retest evidence and closure verification date.

Exceptions require rationale, risk-accepting authority, compensating controls, expiration, and review dates. Never close a finding simply because a ticket moved to `Done`; obtain evidence proving the control was fixed and retested.

## 23. Java: Generating Digests for Evidence Artifacts

The following example computes SHA-256 for an artifact and prints the hexadecimal digest. Digests can be recorded in evidence manifests to detect post-collection file changes.

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class EvidenceDigest {
    private EvidenceDigest() {}

    public static String sha256(Path artifact) throws Exception {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        try (InputStream input = Files.newInputStream(artifact)) {
            byte[] buffer = new byte[8192];
            int count;
            while ((count = input.read(buffer)) != -1) {
                digest.update(buffer, 0, count);
            }
        }
        return HexFormat.of().formatHex(digest.digest());
    }

    public static void main(String[] args) throws Exception {
        Path artifact = Path.of(args[0]);
        System.out.println(sha256(artifact));
    }
}
```

This example requires Java 17 or higher because of `HexFormat` and `Path.of`. On older JDKs, convert digest bytes to hex using a compatible formatter. In production, manifests must record digest algorithm, artifact identity, source, `collectedAt`, collector, and scope. SHA-256 detects modification only when the original digest/manifest is independently protected; it does not prove file origin or author. Sign manifests with a dedicated signing key and store signatures/checkpoints in a separate repository.

Never compute a digest after modifying a file and present it as original evidence. Digests must be generated immediately upon collection or receipt from a trusted source, then preserved with chain of custody.

## 24. Reviewing and Approving Evidence Packages

Before submitting packages to auditors or assessors, evidence owners should perform a quality review:

1. Verify requirement/control mappings match correct versions and scope.
2. Check population, queries/filters, accounts/regions, and time periods.
3. Confirm artifacts are complete, readable, untruncated, and have schemas.
4. Verify source, timestamp, collector, digest, and chain of custody.
5. Cross-check related artifacts for contradictions—e.g., a policy allowing access while an access review records revocation.
6. Redact secrets, personal data, and unnecessary metadata.
7. Confirm retention class, access permissions, and legal holds.
8. Record reviewer, decision, findings, and follow-ups.
9. Release the evidence package with manifest/version over approved sharing channels.

If evidence is missing or contradictory, mark it `INCOMPLETE` or `NEEDS_FOLLOW_UP`; never fill gaps with assumptions. State limitations clearly so assessors do not interpret artifacts beyond their scope.

## 25. Compliance Evidence Checklist for Key Management

Before closing an assurance period, confirm:

- [ ] Requirement/control mappings include version, scope, owner, and approvals.
- [ ] Key, principal, account, region, and operation populations are defined and reconciled.
- [ ] Design, implementation, operating, and outcome evidence are distinguished.
- [ ] Evidence sources, queries/filters, timestamps, collectors, and schemas are recorded.
- [ ] Artifacts are complete, relevant, reliable, timely, and reproducible.
- [ ] Manifests include evidence ID, control ID, source reference, digest, and classification.
- [ ] Integrity, authenticity, and chain of custody are properly protected.
- [ ] Repositories enforce access control, encryption, retention, auditing, and backups.
- [ ] Raw key material, private keys, passwords, PINs, or tokens are absent from evidence.
- [ ] Key inventory and ownership are reconciled against KMS/HSM/providers.
- [ ] Access evidence covers effective access, grants, ABAC, and remediation.
- [ ] Rotation evidence covers rollout, dependencies, verification, and legacy keys.
- [ ] Backup/restore evidence states scope, results, RTO/RPO, and limitations.
- [ ] Revocation/destruction evidence matches provider semantics and includes dependency checks.
- [ ] Audit/monitoring evidence shows completeness, integrity, retention, and gap handling.
- [ ] Third-party reports match scope and validity dates, and CUECs are addressed.
- [ ] Sampling methods and conclusion limits are documented.
- [ ] Findings/exceptions have owners, deadlines, approvals, and retest evidence.
- [ ] Evidence packages are reviewed, approved, and shared via controlled channels.

Compliance evidence carries value when assessors can trace from requirements to controls, from controls to data sources, and from artifacts to conclusions without relying on unverified assertions. For key management, evidence must cover the full lifecycle and access controls, accurately reflect the population and period, and preserve integrity, provenance, confidentiality, and retention. Establishing clear evidence matrices, manifests, chain of custody, and remediation workflows enables organizations to demonstrate genuine assurance without exposing the very secrets the system protects.
