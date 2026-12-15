# Drift detection

**Drift detection** is the process of comparing the actual state of a key management system against an approved desired state, then detecting and evaluating any discrepancies. The desired state may stipulate that a key must reside in an HSM, be non-exportable, be usable only by specific workloads, rotate on a cryptoperiod, have protected backups, and emit audit events. Actual state is collected from the KMS, HSM, Java KeyStore, IAM, certificate platforms, backup services, and workloads.

Drift can arise from manual changes, unapplied IaC configurations, expanded permissions, unrotated key versions, expiring certificates, disabled logging, or out-of-band backups. Not every discrepancy is an attack, yet every significant discrepancy needs an owner, justification, expiration, and approval evidence. Drift detection surfaces configurations drifting away from policy before discrepancies become incidents.

This lesson falls within **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, chapter **Automation and Operations**. The content connects drift detection to the key lifecycle: creation, provisioning, storage, usage, backup, restore, rotation, revocation, and destruction; covering symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, access control, and auditing.

## 1. Desired state and observed state

Drift detection requires two sources of truth:

- **Desired state:** the organization-approved state, typically described in policies, inventories, IaC/GitOps configurations, key standards, or change records.
- **Observed state:** the state reported by enforcing systems at collection time, such as key attributes, IAM grants, provider configurations, certificate status, and backup policies.

For example, desired state requires a private signing key to be non-exportable, reside in a production HSM, allow only signing workloads, and log audits for every operation. If observed state shows the key has an extractable attribute or a runtime role holds export permission, the system detects drift.

~~~mermaid
flowchart TD
    A["Desired state<br/>Policy / IaC / inventory"] --> C["Normalize + compare"]
    B["Observed state<br/>KMS / HSM / IAM / PKI / backup"] --> C
    C --> D{"Any discrepancy?"}
    D -- "No" --> E["Record compliant snapshot"]
    D -- "Yes" --> F["Classify drift + risk"]
    F --> G["Alert / ticket / approval"]
    G --> H["Remediate or accept exception"]
    H --> I["Verify observed state"]
    I --> J["Audit + update baseline"]
~~~

Desired state must have an owner and a trusted source. If both the baseline and the live system are modified by the same principal, comparisons may fail to detect unauthorized changes.

## 2. How does drift differ from events and vulnerabilities?

These concepts are related but distinct:

| Concept | Question | Example |
|---|---|---|
| Event monitoring | What just happened? | A role was just granted decrypt permission. |
| Drift detection | Does current state diverge from policy? | A role currently has decrypt permission even though desired state forbids it. |
| Vulnerability scanning | Do known weaknesses exist? | The provider/JDK runs a version containing a vulnerability. |
| Compliance check | Does state satisfy a control requirement? | Keys are non-exportable and have complete auditing. |
| Configuration reconciliation | How should state be returned to desired state? | Revoke out-of-policy grants after approval. |

An event can occur without causing drift—for example, a valid scheduled rotation creating a new key version. Drift can persist long-term without any new events—for example, an export permission granted last month. Therefore, combine event-driven monitoring with periodic state checks.

## 3. Defining the scope to monitor

Drift detection should cover assets and configurations affecting key confidentiality, integrity, availability, and recoverability:

- KMS keys, key versions, aliases, tags, and key policies.
- HSM partitions, tokens, object attributes, roles, and security domains.
- Java KeyStores, PKCS#12/JKS, PKCS#11 providers, and trust stores.
- IAM roles, service accounts, workload identities, and permission grants.
- Algorithms, key sizes, curves, purposes, and exportability.
- Rotation schedules, cryptoperiods, disable/revoke states, and destruction schedules.
- Backups, wrapped DEKs, KEK references, replication, and restore policies.
- Certificates, CAs, trust anchors, validity, SANs, and revocation states.
- Audit logging, SIEM destinations, retention, and alert configurations.
- Secret manager references and credentials used to call the KMS/HSM.

Scope should tie to an inventory containing owners, environments, tenants, application consumers, and criticality. You cannot detect a key missing from an HSM if the inventory does not know the key ought to exist.

## 4. Building a trustworthy source of desired state

Desired state typically forms from several sources:

1. Security standards specifying algorithms, key sizes, purposes, and protection levels.
2. Key inventory describing each key ID, owner, consumer, cryptoperiod, and desired state.
3. IaC/GitOps describing KMS resources, policies, IAM, logging, and backup configurations.
4. Change/approval records authorizing time-bounded exceptions.
5. Certificate policies and rotation schedules describing PKI requirements.
6. Recovery plans describing backups, replication, and key versions to retain.

Do not let multiple sources act as sources of truth without defining precedence. For example, if an IaC file mandates non-exportable while inventory states exportable, the system must raise a conflict rather than picking one silently.

Each desired-state record should carry a version, owner, effective timestamp, approval source, and checksum/signature if tamper protection is needed. Only authorized principals may update the baseline.

## 5. Contents of a key baseline

A baseline can specify the following attributes:

| Attribute | Desired state example |
|---|---|
| Key ID | `payments-signing-key` |
| Key type | Private signing key |
| Algorithm/profile | RSA-PSS or ECDSA per approved profile |
| Key size/curve | Per security standard |
| Backend | Production HSM partition |
| Exportability | Non-exportable |
| Purpose | Document signing |
| Allowed principals | Approved signing workloads and operators |
| Allowed operations | Sign; verify if supported by backend |
| Rotation | Per cryptoperiod and policy |
| Backup | Approved HSM backup domain |
| Audit | Sign, policy change, export, backup, and destruction |
| State | Enabled; old versions decrypt/verify-only if needed |

Baselines must avoid placing key bytes, passwords, PINs, or tokens into config files. They describe metadata and policies, not secret material.

## 6. Common drift categories

| Category | Example discrepancy |
|---|---|
| Identity/access drift | New principal granted decrypt or export permissions |
| Key attribute drift | Key changed from non-exportable to extractable |
| Algorithm drift | New key uses an algorithm or key size outside standards |
| Lifecycle drift | Rotation overdue; key past cryptoperiod remains active |
| Backend drift | Private key moved off HSM into a software keystore |
| Policy drift | Key policy broadened or encryption context condition removed |
| Backup/recovery drift | Backups no longer immutable or KEK version deleted early |
| Certificate drift | Certificate expiring soon; trust anchor altered unplanned |
| Audit drift | Logging disabled, retention shortened, or destination changed |
| Inventory drift | Key lacks owner, unregistered key version, or resource vanished |

A single change can span multiple categories. For instance, moving a key from an HSM to a PKCS#12 file is simultaneously backend drift, exportability drift, and potentially policy drift.

## 7. Collecting observed state

Observed state can be collected via:

- KMS inventory/APIs and resource configurations.
- HSM management interfaces, PKCS#11 attributes, and device audits.
- Cloud IAM policies and identity providers.
- Secret manager metadata and access policies.
- Certificate inventories, CA/OCSP/CRL, and trust stores.
- Backup catalogs, object storage policies, and restore tests.
- Application/provider configurations and deployment manifests.
- Audit events, SIEM, and change-management systems.

Prefer vendor-supported APIs and read-only roles whenever possible. Never collect state by exporting key material to "verify" it. If a backend does not expose an attribute, record it as `unknown` or `not observable`; do not infer its value from an earlier operation succeeding.

Collectors must authenticate sources, distinguish event time from collection time, record schema versions, and verify snapshot freshness. Stale snapshots cannot serve as current observed state.

## 8. Normalizing before comparison

Two systems may represent the same policy in different orders or formats. Before comparing, normalize:

- Algorithm names to canonical names and profiles.
- Principal IDs to stable identifiers, not just display names.
- Key IDs/versions and backend resource IDs.
- Timestamps to UTC under consistent timezone rules.
- Permission lists to canonical operation sets.
- Policy conditions into comparable structures.
- Metadata by stripping volatile non-security fields like last-seen timestamps.

Never drop security-critical fields merely to reduce noise. For instance, ignoring destination, key version, or exportability will miss severe drift.

For JSON policies, canonicalize object key ordering and normalize lists per policy semantics. Do not sort lists if ordering affects rule evaluation.

## 9. Comparing configurations and detecting drift

Basic workflow:

1. Load approved desired state.
2. Collect observed state from backends.
3. Validate source, timestamp, schema, and completeness.
4. Normalize both representations.
5. Compare by field and security invariants.
6. Classify drift, severity, and owner.
7. Generate findings, alerts, or tickets.
8. After remediation, re-collect and verify.

Do not simply hash the entire object and report "changed." Hashing spots changes fast but fails to explain which field changed, whether it is valid, or its risk. Findings must preserve selective diffs and references to protected snapshots.

## 10. Example desired state and observed state

Desired state:

~~~yaml
keyId: production/customer-data-kek
backend: approved-kms
purpose: envelope-encryption
exportability: non-exportable
allowedOperations:
  - encrypt
  - decrypt
allowedPrincipals:
  - workload:customer-api
rotation:
  maxAgeDays: 365
audit:
  required: true
  events:
    - encrypt
    - decrypt
    - policy-change
    - disable
    - destroy
~~~

Observed state returned by backend:

~~~yaml
keyId: production/customer-data-kek
backend: approved-kms
purpose: envelope-encryption
exportability: exportable
allowedOperations:
  - encrypt
  - decrypt
  - export
allowedPrincipals:
  - workload:customer-api
  - user:temporary-admin
rotation:
  lastRotatedAt: 2025-09-01T00:00:00Z
audit:
  required: true
  events:
    - encrypt
    - decrypt
    - policy-change
~~~

Drift to flag: the key is exportable, the `export` operation is enabled, a temporary principal has access, rotation may be overdue, and `disable`/`destroy` events are missing from the expected audit set. Findings must check the current time, active exceptions, and exact policies before assigning severity.

## 11. Access permission drift

Permission drift is particularly dangerous because privileges can widen without altering key material.

Monitor:

- New principals granted encrypt/decrypt/sign/export permissions.
- Runtime roles receiving admin or wildcard privileges.
- Conditions on tenant, environment, or encryption context removed.
- Users/service accounts lacking owners while retaining access.
- Temporary permissions that failed to expire.
- Changed trust relationships for workload identities.
- Policies replaced with broader versions or stripped of deny rules.

Some permissions may be granted temporarily during migrations or incidents. Exceptions must have an owner, approval, scope, and expiry. Upon expiration, drift detection must confirm the permissions were genuinely revoked.

## 12. Key attribute and exportability drift

Key attributes dictate how a key is used and protected. Critical fields include:

- Extractable/exportable vs. non-exportable.
- Sensitive attribute.
- Allowed mechanisms/operations.
- Key usage and purpose.
- Key size, curve, and algorithm.
- Modifiable, copyable, or destroyable flags if supported by the backend.
- HSM partition/security domain.

With PKCS#11, attributes such as `CKA_SENSITIVE`, `CKA_EXTRACTABLE`, and `CKA_ALLOWED_MECHANISMS` can inspect object state. Names, semantics, and mutability vary by token/provider; collectors must use documented APIs and never assume all devices behave identically.

If a key must be non-exportable yet observed state cannot read that attribute, report `unknown`/`unverified`, never `compliant`.

## 13. Algorithm and parameter drift

A new key may still function while violating security standards. Monitor:

- Digest, signature, cipher, and MAC algorithms.
- Key sizes or elliptic curves.
- Cipher transformations, modes, and padding.
- OAEP/PSS parameters.
- GCM nonce/tag policies.
- KDFs and derivation parameters.
- Providers/backends and module versions.

For example, policy requires AES-GCM yet an application switches to AES-CBC; key size shrinks; RSA-PSS is replaced by PKCS#1 v1.5; or the runtime provider drops off the approved list. Never judge solely by a short algorithm name; compare full transformations/profiles and actual parameters.

## 14. Rotation and cryptoperiod drift

Rotation drift occurs when keys fail to rotate per policy or consumers fail to adopt new versions.

Monitor:

- Creation timestamp and last rotation timestamp.
- Maximum cryptoperiod by key purpose.
- Rotation schedules and job executions.
- Whether new versions are active.
- Whether consumers still use old versions.
- Whether data/backups still depend on old versions.
- Whether old keys moved to decrypt-only/disabled or still sign/encrypt.

Never automatically delete old key versions solely because of age. Historical data or backups may still need them for decryption. Drift detection must distinguish "rotation overdue" from "eligible for destruction"; those two decisions have separate dependencies and approvals.

## 15. Backup and recovery drift

A system may comply with policy while running yet fail to recover after an incident if backups drift:

- Backup jobs disabled or missing schedules.
- Backups no longer immutable or retention altered.
- Wrapped DEKs relying on a KEK version no longer retained.
- HSM backup packages no longer restorable.
- Recovery quorum or custodians altered unexpectedly.
- Backup destination moved to an unapproved account/region.
- Restore tests overdue or failing.

Monitor both configurations and real outcomes. A "backup enabled" setting does not prove a backup is valid or restorable. Run periodic restore tests inside controlled environments.

## 16. Certificate and trust drift

Certificate drift can disrupt services or alter trust:

- Certificates expiring soon or expired.
- Certificates issued with incorrect SANs or key usages.
- Certificate issuers or trust anchors changed unexpectedly.
- Revoked certificates still trusted by consumers.
- Private keys and certificates no longer matching.
- TLS endpoints presenting non-baseline certificates or algorithm profiles.
- Un-updated CRL/OCSP or trust stores.

Public certificates are not secrets, yet trust states and associated private keys still require control. Drift detection should correlate certificate serials/fingerprints with key IDs, owners, and service consumers.

## 17. Audit and monitoring drift

Audit configuration is part of security posture as well:

- KMS/HSM auditing disabled.
- Sensitive event categories dropped from logging.
- Log destinations switched to unknown accounts or endpoints.
- Retention shortened.
- Collectors losing permission to read events.
- SIEM rules or alerts disabled.
- Clock synchronization skewed.

This drift weakens detection of all other drift. Consequently, audit policy changes must be monitored from an independent domain; audit systems must not write solely to locations the same administrator can erase.

## 18. Continuous vs. scheduled drift detection

Two complementary models:

| Model | How it works | Best suited for |
|---|---|---|
| Event-driven | Evaluates immediately upon receiving policy/key/IAM change events | Rapidly detecting sensitive changes |
| Scheduled scan | Periodically snapshots and compares full inventory | Detecting long-lived drift or dropped events |
| On-demand | Runs during audits, migrations, releases, or incidents | Point-in-time state verification |
| Continuous reconciliation | Continuously compares and optionally remediates per policy | Only safe attributes with controlled actions |

Do not rely solely on event-driven checks because events can drop or backends may omit detail. Scheduled scans catch eventual state but carry latency. Choose frequency based on criticality, API limits, and operational cost.

## 19. Risk classification

Not all drift merits the same response. Classify as:

| Level | Examples | Handling approach |
|---|---|---|
| Critical | Plaintext exportability enabled on production private key; auditing disabled while key remains in use | Alert immediately, contain, and seek emergency remediation approval |
| High | Unknown principal holds decrypt/sign; key past cryptoperiod; KEK backup nearing deletion | Prioritize investigation, short-SLA ticket |
| Medium | Rotation job delayed while key remains within bounds; certificate nearing expiry | Owner remediates by deadline |
| Low | Metadata/tag or description deviates from baseline without security impact | Controlled update |

Risk scores can combine key criticality, deviation severity, exploitability, exposure, dwell time, and observation confidence. Never use an automated score to trigger destruction/revocation without a proper workflow.

## 20. Exceptions and maintenance windows

Some discrepancies are temporarily approved, such as:

- Migrations requiring a key across two backends briefly.
- Rotation delayed while consumers gain compatibility.
- Replacement HSM undergoing synchronization.
- Certificates renewed under an emergency process.
- Restore tests temporarily using an isolated environment.

Exceptions must record:

- Associated finding or control ID.
- Justification and risk acceptance.
- Accountable owner.
- Specific scope: key, principal, environment, operation.
- Start and expiration timestamps.
- Compensating controls.
- Approvers and evidence.

Never create indefinite or wildcard exceptions like "ignore all key drift." When an exception expires, the system must automatically reopen the finding if observed state still diverges.

## 21. False positives and incomplete data

Drift detection can produce false positives from:

- Backend eventual consistency updates.
- Alias or metadata updates with unchanged key IDs.
- Provider-generated fields.
- Snapshots captured mid-rotation.
- APIs returning truncated data due to collector permission limits.
- Policies expressed differently with identical semantics.
- Delayed or out-of-order events.

Before opening an incident, verify freshness, completeness, source integrity, and change windows. Clearly distinguish:

- `compliant`: observed and matches desired state.
- `drifted`: observed and diverges.
- `unknown`: unable to collect or verify.
- `exception`: time-bounded accepted deviation.
- `pending`: inside an approved change workflow.

Never convert `unknown` into `compliant`. Missing telemetry is itself a finding if policy mandates observability.

## 22. Finding handling workflow

When drift is detected:

1. Verify the observed state source and collection timestamp.
2. Identify key ID/version, principal, backend, and drifted fields.
3. Compare against desired state and active exceptions.
4. Assess impact on confidentiality, integrity, availability, and recoverability.
5. Correlate related events, change tickets, deployments, and policy updates.
6. Assign owner and priority.
7. Choose alert-only, manual remediation, or automated remediation.
8. Execute per approvals and rollback plans.
9. Re-collect observed state to verify.
10. Close the finding or log a time-bounded exception with audit evidence.

Never close a finding simply because a fix command ran. Verify backend state post-remediation and evaluate whether consumers or data were impacted.

## 23. Automated remediation: when to use and avoid?

Automation cuts drift dwell time, yet key operations can cause data loss or outages.

Often suitable for automation:

- Creating alerts/tickets and assigning owners.
- Applying non-sensitive tags or metadata per policy.
- Capturing snapshots and generating reports.
- Revoking expired temporary grants if the workflow is pre-approved.
- Triggering predefined rotation jobs with consumer checks and rollback.

Typically requires operator approval:

- Disabling or revoking production keys.
- Deleting/destroying keys or versions.
- Changing trust anchors/CAs.
- Exporting/importing keys or changing exportability.
- Large data re-encryption or full DEK rewrapping.
- Policy changes impacting multiple workloads.

Never automatically destroy keys solely because inventory shows no active consumers. Consumers may be offline, backups may still depend on them, or historical data may remain unmigrated.

## 24. Reconciliation and fail-safe behavior

Reconciliation brings observed state back to desired state. Define actions per field:

- **Alert-only:** create a finding only; make no system changes.
- **Manual approval:** propose a patch; authorized humans inspect the diff and approve.
- **Guarded auto-remediation:** self-heal when conditions are clear, blast radius is small, and rollback exists.
- **Fail-closed:** block operations when critical security invariants fail.

For example, if audit logging is disabled, the system can alert and block sensitive key exports. If an owner tag is missing, open a ticket instead of disabling the key.

Reconciliation must be idempotent: rerunning creates no extra changes or side effects. Check state before acting and audit both decisions and outcomes.

## 25. IaC and GitOps integration

IaC/GitOps stores desired state in version control, reviews changes, and reproduces environments. To detect drift:

- Every KMS key, policy, IAM role, and logging destination needs managed definitions.
- Review diffs before merging.
- Run periodic plan/drift checks against live resources.
- Attach owner, environment, purpose, and key ID to metadata.
- Distinguish pipeline changes from manual changes.
- Never store secret values or private keys in repositories/plaintext state.
- Protect state files, plan artifacts, and CI credentials.
- Provide workflows to import existing resources into IaC without accidentally creating new keys.

Do not auto-apply every drift fix. A manual change may be an approved emergency fix; check change records before IaC overwrites it.

## 26. Policy-as-code example

Pseudocode illustrating invariants:

~~~text
POLICY production_signing_key:
  REQUIRE backend == "approved-hsm"
  REQUIRE exportability == "non-exportable"
  REQUIRE purpose == "document-signing"
  ALLOW operation IN ["sign"]
  DENY operation IN ["export", "decrypt"]
  REQUIRE audit.events CONTAINS ["sign", "policy-change", "destroy"]
  REQUIRE owner IS NOT EMPTY
  REQUIRE exception.expiresAt > now IF exception.exists
~~~

This is an illustrative policy, not syntax for a specific tool. Real policies must align with KMS/HSM semantics, particularly for keys needing verification or unwrapping in separate workflows.

Each invariant needs positive and negative tests proving policies neither accidentally block valid operations nor allow unintended ones.

## 27. Java KeyStore and provider drift

Java applications can experience drift when:

- KeyStore type shifts from PKCS12 to JKS or a provider-specific store.
- Provider order or provider version changes.
- Transformations or signature algorithms change outside profile.
- Private keys move from HSM handles to exportable file keys.
- Trust stores add/remove certificates or trust anchors.
- Keystore files are replaced outside deployment pipelines.
- Security properties or disabled-algorithm constraints are modified.

You can inspect configuration metadata and keystore certificate fingerprints, but do not read/export private key bytes to compare them. Use key aliases, certificate fingerprints, provider names, key algorithms, key sizes, and exportability flags if provided by the API/backend.

Example checking type/provider and certificate fingerprint:

~~~java
import java.security.KeyStore;
import java.security.Provider;
import java.security.cert.Certificate;
import java.security.MessageDigest;
import java.util.HexFormat;

KeyStore store = KeyStore.getInstance("PKCS12");
// store has already been loaded from an approved configuration source.
Provider provider = store.getProvider();
Certificate certificate = store.getCertificate("service-signing");

if (certificate == null) {
    throw new IllegalStateException("Expected certificate is missing");
}

System.out.println("Observed keystore provider: " + provider.getName());
byte[] fingerprint = MessageDigest.getInstance("SHA-256")
        .digest(certificate.getEncoded());
String certificateFingerprint = HexFormat.of().formatHex(fingerprint);
~~~

This example illustrates public metadata only. The store must be loaded beforehand; the runtime provider must be approved for the environment. `HexFormat` requires Java 17 or later. Never extract private keys or call `getEncoded()` on private keys to compute fingerprints.

## 28. Drift in KMS/HSM

KMS/HSM platforms expose different APIs and attributes. A collector should:

- Use read-only roles whenever possible.
- Fetch key IDs/versions, states, algorithms, purposes, and policies.
- Fetch exportability/sensitive attributes where supported by the backend.
- Inspect roles, partitions, replication, and backup domains.
- Fetch audit configurations and event delivery status.
- Check key rotation and deletion schedules.
- Distinguish unsupported fields from fields missing due to insufficient collector permissions.

Never invoke side-effect operations solely to test drift. For example, do not attempt an export on a production key to prove exportability. Use metadata/attribute APIs or test keys in a controlled environment.

## 29. Metrics and operational reporting

Metrics to evaluate effectiveness:

| Metric | Meaning |
|---|---|
| Drift count by severity | Discrepancies grouped by risk tier |
| Mean time to detect (MTTD) | Time from drift occurrence to detection |
| Mean time to remediate (MTTR) | Time from finding to verified remediation |
| Unknown coverage | Ratio of assets uncollected or unverified |
| Exception age | Age and count of expiring/overdue exceptions |
| Rotation compliance | Ratio of keys rotated on time |
| Policy violation rate | Frequency of invariant violations |
| Backup restore success | Pass rate of restore tests |
| Audit pipeline health | Latency, dropped events, and disconnected sources |

Do not game metrics by prematurely closing findings or ignoring `unknown`. Reports must separate verified drift, exceptions, false positives, and telemetry gaps.

## 30. Practical example: detecting broadened key policy

A `billing-api` workload may only decrypt DEKs using `billing-data-kek` in production KMS. Desired state restricts permissions to a specific workload identity and prohibits export.

During a manual change, an administrator adds role `temporary-operator` with decrypt and export rights. Event-driven monitoring captures the policy update; a scheduled scan then confirms observed policy differs from baseline.

Procedure:

1. Collector verifies policy version and key ID.
2. Drift engine compares principals and operations against desired state.
3. Finding is classified high/critical because export/decrypt expanded.
4. SIEM correlates the grant event with all key usages following the change.
5. Owner verifies change tickets and approvers.
6. If unapproved, revoke the grant and evaluate operations that occurred.
7. Re-collect policy, verifying permissions returned to baseline.
8. Record evidence, update the incident, and review similar permissions on other keys.

If the grant was a valid exception, log an exception with scope, owner, and expiry. Upon expiry, the drift engine verifies revocation occurred.

## 31. Testing drift detection

Test using test keys, policies, and identities in a separate environment:

| Test | Expected outcome |
|---|---|
| Add out-of-baseline principal | Access drift finding |
| Enable exportability on test key | Attribute drift finding |
| Change algorithm/key size outside standard | Crypto-profile drift finding |
| Miss rotation schedule | Lifecycle drift finding |
| Disable audit events | Audit drift finding and alert |
| Change backup destination | Recovery drift finding |
| Certificate nearing expiry | Certificate drift finding per threshold |
| Add active exception | Finding marked exception, not deleted |
| Exception expires | Finding reopens if drift persists |
| Collector lacks permission | Status `unknown`, never reported `compliant` |
| Remediation succeeds | Fresh snapshot confirms repaired state |
| Remediation fails | Finding stays open with clear error |

Tests must validate data sources, normalization, diffs, risk classification, alerts, tickets, and post-remediation observed state.

## 32. Drift detection implementation checklist

Before deploying to production, confirm:

- [ ] Inventory includes key IDs/versions, owners, purposes, backends, and consumers.
- [ ] Desired state has a source of truth, version, owner, and approval.
- [ ] Observed state is collected from KMS/HSM, IAM, PKI, backups, and workloads.
- [ ] Collectors run with least privilege and never export key material.
- [ ] Snapshots include timestamps, sources, schema versions, and freshness checks.
- [ ] Normalization preserves critical security fields.
- [ ] Comparisons check invariants and produce explainable diffs.
- [ ] States distinguish `compliant`, `drifted`, `unknown`, `exception`, and `pending`.
- [ ] Access, exportability, algorithm, rotation, backup, certificate, and audit drift are tracked.
- [ ] Exceptions have owners, scopes, approvals, and expirations.
- [ ] Alerts/tickets include key ID, principal, drifted fields, severity, and evidence.
- [ ] Auto-remediation enforces blast-radius limits, approvals, and rollback.
- [ ] Keys are never auto-destroyed/revoked without dependency assessment.
- [ ] Post-remediation observed state is re-collected for verification.
- [ ] Metrics cover MTTD, MTTR, exception age, and unknown coverage.
- [ ] Positive/negative tests and collector failure modes are tested.

## 33. Drift finding investigation checklist

Upon receiving a finding, verify:

- [ ] Which desired-state source applies, and does it have valid version/approval?
- [ ] How fresh and complete is the observed snapshot?
- [ ] Which key ID/version, backend, owner, and consumers are impacted?
- [ ] Which fields drifted and which security invariants were violated?
- [ ] Is there a valid change ticket, maintenance window, or active exception?
- [ ] Which principal or policy created the discrepancy?
- [ ] Did unusual encrypt/decrypt/sign/export operations occur after the change?
- [ ] Do backups, certificates, or historical data have dependencies?
- [ ] Is alert-only, manual remediation, guarded auto-remediation, or fail-closed appropriate?
- [ ] Has post-remediation state been verified and audit evidence preserved?

Drift detection keeps key management posture aligned with approved policy by continuously comparing desired state and observed state. Effectiveness relies on complete inventory, trustworthy baselines, fresh observations, semantic comparisons, and owner-driven handling. Automation should start with detection, classification, and evidence gathering; any change risking decryption, signing, or recoverability must pass proper controls and post-execution verification.
