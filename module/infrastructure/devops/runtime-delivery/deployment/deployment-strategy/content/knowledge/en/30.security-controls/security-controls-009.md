# Checking Compliance Obligations and Retaining Evidence per Organizational Requirements

A software release must not merely run properly. Organizations must also prove who requested the change, who approved it, which artifact was deployed, which controls executed, which data was affected, who performed the cutover, and what the post-deployment outcome was. If evidence sits scattered across terminal scrollback, chat threads, short-lived logs, or personal accounts, operations teams may be unable to reconstruct events during an audit, an incident investigation, or when demonstrating a release followed internal processes.

This lesson belongs to the **Security and Controls** chapter of `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, the module comparing Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk levels. Learners will translate organizational compliance obligations into verifiable deployment controls, define the minimum evidence set collected per release, protect integrity and access, establish retention schedules, handle legal holds, and prepare traceable records for Recreate, Rolling Update, Blue-Green, or Canary on Kubernetes/cloud.

## 1. What Does Compliance Mean in Deployment?

Compliance is not merely having a policy document or checking off a checklist box. For deployment operations, organizations must demonstrate that controls are properly designed and operating effectively within their applicable scope.

For example, a process may require:

- Every production change links to a change request or release record.
- Change authors cannot self-approve high-risk changes.
- Production artifacts trace back to source revisions and pipeline runs.
- Security scans, tests, and policy gates complete prior to promotion.
- Secrets never appear in logs, tickets, or evidence packages.
- Cutovers and rollbacks record an accountable person, timestamp, and outcome.
- Logs/audit evidence are protected from unauthorized modification or deletion.
- Evidence is retained according to an approved retention schedule.
- Exceptions carry a justification, approver, scope, and expiration date.

Exact requirements depend on industry, contracts, jurisdiction, data types, and internal policies. This lesson provides technical methods to implement and substantiate controls; it does not replace legal interpretation or scope confirmation by your organization's compliance, legal, privacy, and security teams.

### Distinguishing Policy, Control, and Evidence

| Concept | Question Answered | Example |
| --- | --- | --- |
| Policy | What does the organization require? | Production deployments must be approved |
| Control | How does the system/process enforce that requirement? | Pipeline blocks promotion without a valid approval |
| Evidence | How can we prove the control operated? | Approval record, pipeline run, and promotion event |
| Exception | When is deviating from standard process allowed? | Time-bound emergency change with a designated approver |
| Retention | How long and under what mechanism is evidence kept? | Evidence store with retention schedule and access audits |

A policy holds operational value only when translated into a control with an owner, scope, trigger, pass/fail criteria, and evidence. A control lacking trustworthy evidence is difficult to prove when scrutinized.

## 2. Identifying Obligations Before Designing Release Workflows

Do not start by collecting every conceivable log. First, identify which requirements apply to the system and change types being executed.

### Common Requirement Sources

- Internal security and change-management policies.
- SDLC, release management, and incident management procedures.
- Customer contracts or partner requirements.
- Regulations governing personal data, financial data, or sensitive data.
- Internal/independent audit requirements.
- Information security standards adopted by the organization.
- Rules for retaining records, logs, and evidence.
- Segregation-of-duties and access-control requirements.

Every requirement must cite its official source, policy version, owner, and effective date. Never infer retention durations or legal criteria directly from a technical example.

### Creating a Control Inventory

A minimal control inventory can include:

| Field | Description |
| --- | --- |
| Control ID | Stable identifier |
| Requirement source | Source policy, contract, or standard |
| Control objective | Target control outcome |
| Scope | Service, environment, data class, and deployment type |
| Owner | Team accountable for operating the control |
| Approver | Role authorized to approve |
| Frequency/trigger | Per release, periodic, or event-driven |
| Pass criteria | Conditions under which the control passes |
| Evidence | Evidence to generate and store |
| Retention class | Approved retention category |
| Exception path | Exception mechanism and time limit |

### Example Control Mapping for Deployment

| Control Objective | Enforced Control | Evidence |
| --- | --- | --- |
| Deploy only approved artifacts | Pipeline accepts only signed/digest-identified artifacts | Artifact digest, signature verification result |
| Changes are approved | Promotion gate verifies approval | Change ID, approver identity, timestamp |
| Code verified before production | CI runs tests, scans, and policy gates | Pipeline run, report IDs, gate results |
| Production access restricted | RBAC/IAM and deployment identity | Access policy snapshot, audit events |
| Recoverability exists | Releases carry rollback/roll-forward plans | Runbook version, rollback target, rehearsal result |
| Unauthorized changes detected | Audit logs and drift detection | Audit events, configuration drift reports |
| Evidence protected from tampering | Immutable/versioned evidence store | Object version, retention lock, digest |

## 3. Classifying Releases by Risk Level and Data Scope

Not every release requires the same set of approvals and evidence. Changing a log level in an internal service differs in risk from changing payment flows, authorization, encryption, data retention, or schemas containing personal data.

Classify based on:

- Criticality of the service and business process.
- Types of data read, written, or transmitted by the service.
- Modified access permissions and trust boundaries.
- Impact on authentication, authorization, and encryption.
- Impact of downtime or data corruption.
- Rollback feasibility and version compatibility.
- Scope across users, tenants, regions, and dependencies.
- Applicable contractual, legal, or audit requirements.

### Example Risk Tiers

| Illustrative Tier | Characteristics | Potentially Required Controls |
| --- | --- | --- |
| Low | Low-impact change, no data or access changes | CI gates, release record, automated health checks |
| Medium | Behavior/API or dependency change | Peer review, test evidence, deployment approval, rollback plan |
| High | Changes to payments, identity, encryption, sensitive data, or critical schemas | Independent approval, security review, migration plan, staged rollout, heightened monitoring |
| Emergency | Rapid response needed to resolve an incident or severe vulnerability | Emergency authorization, narrow scope, full audit trail, and retrospective |

This is an illustrative model only. Organizations must define formal tiers and approval matrices. Never use `High` or `Emergency` labels to skip mandatory controls; emergency paths require approved equivalent or compensating controls.

## 4. Minimum Evidence Set for a Release

A release evidence package should let someone else reconstruct the release without relying on the deployer's memory.

### Recommended Evidence Groups

1. **Change context:** change ID, purpose, scope, risk tier, and owner.
2. **Source provenance:** repository, commit/tag, pull request, and review record.
3. **Build provenance:** pipeline run, builder identity, artifact digest, and build result.
4. **Security/testing:** test reports, vulnerability scans, policy gates, and exceptions.
5. **Approval:** approver identity, timestamp, decision, and approved scope.
6. **Deployment plan:** strategy, target environment, release window, traffic plan, and rollback plan.
7. **Execution:** deployment events, actor/service identity, artifact/version, config revision, and target inventory.
8. **Health/observation:** readiness, health checks, errors/latency/capacity, and business validation.
9. **Recovery:** pause/rollback/roll-forward events, before/after state, and reconciliation if any.
10. **Closure:** outcome, exceptions, incident links, owner, and end timestamp.

Not every service requires the same number of reports. Link via stable IDs and retain only the evidence required for control objectives.

### Sample Release Record

~~~yaml
release:
  release_id: checkout-2026-11-30.2
  service: checkout-api
  environment: production
  change_id: CHG-4821
  risk_tier: high
  source:
    repository: platform/checkout-api
    commit: 4b6d2e8
    pull_request: PR-913
  artifact:
    image: registry.example.com/checkout-api
    digest: sha256:example-digest
    signature_verified: true
  deployment:
    strategy: canary
    target_region: ap-southeast-1
    config_revision: R42
    started_at: 2026-11-30T08:00:00Z
  approvals:
    - role: service-owner
      decision: approved
      approval_ref: APR-119
  evidence:
    pipeline_run: RUN-7821
    test_report: TEST-332
    security_report: SEC-220
    deployment_event: DEP-981
  outcome: completed
~~~

This is an illustrative example. Never place secrets, tokens, customer data, or sensitive information inside release records. Reference access-controlled source systems. Timestamps must include timezones and come from a trusted time source.

## 5. Provenance: Proving Where Artifacts Came From

When investigating a release, you must answer precisely which artifact ran and which source/build produced it.

Provenance should link:

~~~text
Source commit
    |
    v
Pull request + review
    |
    v
CI pipeline run
    |
    +--> Unit/integration/security tests
    |
    v
Build artifact + digest
    |
    v
Signature / attestation
    |
    v
Promotion approval
    |
    v
Production deployment event
    |
    v
Runtime inventory
~~~

### Details to Retain

- Repository and immutable commit ID.
- Pull request/review IDs.
- Pipeline definition version and run ID.
- Builder/service identity.
- Build timestamp.
- Artifact name, version, and cryptographic digest.
- Base image/dependency references where needed.
- SBOM reference and scan report.
- Signature/attestation verification results.
- Environment and deployment target.
- Runtime observation confirming the running digest/version.

Do not record only mutable tags such as `latest` or `stable`. Tags can move; digests identify specific artifact content. When proving what is running, reconcile digests in the registry/provenance against runtime digests on Pods/VMs/functions.

### SBOM and Vulnerability Evidence

A Software Bill of Materials (SBOM) describes software components inside an artifact in the organization's chosen format. Scan evidence must bind to the artifact digest, scanner/version, scan timestamp, policy threshold, and exception state.

A scan report proves results only at that time against that vulnerability database. Never treat an old report as a guarantee that an artifact is currently vulnerability-free. For critical services, schedule periodic re-evaluations and re-checks when new advisories emerge.

## 6. Separation of Duties and Approval Evidence

Separation of duties lowers the risk that one individual authors, approves, and deploys a sensitive change without independent oversight.

Reference flow:

| Role | Responsibility |
| --- | --- |
| Author | Creates the change and describes impact |
| Reviewer | Reviews code/config and tests |
| Security/compliance reviewer | Evaluates changes impacting security/controls |
| Change approver | Approves production changes per risk tier |
| Release operator/pipeline identity | Executes the deployment |
| Service owner/on-call | Monitors health and makes operational decisions |
| Auditor | Reads evidence without modifying source records |

One person may hold multiple roles in low-risk releases if policy allows. For high-risk changes, policy may require an approver independent of both author and operator.

### Required Approval Record Fields

- Approving person or identity.
- Role and authority at approval time.
- Change/release ID.
- Approved contents/scope.
- Environment and time window.
- Decision (`approve`/`reject`/`conditional approval`).
- Attached conditions or exceptions.
- Timestamp and audit source.

Do not accept emoji reactions, scattered chat messages, or a context-free "OK" as complete approval evidence when organizational processes require identified, scoped records.

### Pipeline Identities

Production deployments should use dedicated automation identities with least privilege and auditing. Never embed personal credentials in scripts or unprotected pipeline variables. Record both the identity performing the action and the source initiating the pipeline.

## 7. Policy Gates and Pass/Fail Evidence

Policy-as-code enforces consistent pre-promotion checks. Examples:

- Artifact has a valid digest and signature.
- Change ID exists and is approved.
- Required tests passed.
- Security findings exceeding thresholds are resolved or hold valid exceptions.
- Deployment target is within permitted scope.
- Rollback plan is attached.
- Production identity is authorized.

### Gate Results to Store

A gate evidence record should include:

| Field | Purpose |
| --- | --- |
| Gate ID/version | Identifies the executed rule set |
| Evaluation ID | ID of the evaluation run |
| Subject | Evaluated artifact/release/change |
| Inputs | References to inspected inputs |
| Result | `Pass`, `fail`, `skipped`, or `exception` |
| Reason | Explanation and specific rule |
| Evaluator | Pipeline/service identity |
| Timestamp | Evaluation timestamp |
| Exception reference | Approval/expiry if waived |

Do not store only a Boolean pass flag. When policies evolve, you must know which rule version evaluated that release at the time.

### Fail Closed vs. Fail Open

For mandatory controls, if the system cannot verify an approval, signature, or policy result, block promotion or route to an approved exception process. Never treat "unable to verify" as `pass`.

Certain checks may permit fail-open on emergency paths if policy defines compensating controls, an owner, and a time limit. That decision must be explicitly logged, never taken silently.

## 8. Retaining Evidence: Defining a Retention Schedule

No single retention period fits every type of evidence. Retention depends on legal/contractual obligations, data types, intended purpose, organizational policy, and investigative needs.

Categories to evaluate:

- Release/change records.
- Approval and exception records.
- CI/CD pipeline logs.
- Artifact provenance, signatures, and SBOMs.
- Security scans and vulnerability exceptions.
- Deployment events and runtime inventories.
- Access/IAM audit logs.
- Application/operational logs.
- Incident, rollback, and post-incident review records.
- Data migration/reconciliation evidence.

### Sample Retention Matrix

| Evidence Class | Suggested Owner | Retention Decision Should Consider |
| --- | --- | --- |
| Change/approval records | Change management | Change policy, audit scope, contracts |
| Pipeline/build provenance | Platform engineering | Release lifecycle, traceability, audits |
| Security scans/exceptions | Security | Vulnerability policy, remediation, audits |
| Deployment/rollback events | SRE/platform | Incident investigation and release traceability |
| Access audits | Security/IAM | Access policies and applicable obligations |
| Application logs | Service owner/privacy | Operational needs, data class, privacy policy |
| Incident evidence | Incident/security owner | Investigations, litigation holds, incident policy |
| Data migration evidence | Data/service owner | Data governance, reconciliation, audit needs |

Populate actual retention periods from approved organizational policies. Never hardcode arbitrary day counts in code or pipelines and treat them as legal obligations. Where sources conflict, compliance/legal owners must determine the governing schedule and conflict resolution.

### Retention Requires an Owner

Every evidence class requires:

- An accountable owner.
- Generating source and storage repository.
- Retention duration/class.
- Trigger starting the retention clock.
- Archive/expire/delete mechanisms.
- Legal hold override capability.
- Access control and auditing.
- Periodic verification procedures.

Without an owner, evidence may expire prematurely under tool defaults or accumulate forever, creating privacy and cost risks.

## 9. Immutable Storage, Versioning, and Integrity

Evidence must be protected against unauthorized modification or deletion. Mechanisms include:

- Object versioning.
- Retention locks or write-once/read-many (WORM) storage where suitable.
- Object locks/legal holds supported by storage.
- Hashes/digests for tamper detection.
- Digital signatures or attestations.
- Separate audit logs for read, write, delete, and policy-change operations.
- Write permissions separated from read/audit permissions.
- Replication/backups and restore testing.

### Hashes and Manifests

You can generate a manifest listing evidence files and their digests:

~~~json
{
  "release_id": "checkout-2026-11-30.2",
  "created_at": "2026-11-30T08:30:00Z",
  "files": [
    {
      "name": "pipeline-summary.json",
      "sha256": "example-digest-1"
    },
    {
      "name": "deployment-events.json",
      "sha256": "example-digest-2"
    },
    {
      "name": "health-window.json",
      "sha256": "example-digest-3"
    }
  ]
}
~~~

Digests detect changes relative to the manifest, yet do not prove the manifest itself is genuine. Protect manifests with signatures, trusted timestamps, or suitable storage controls.

### Chain of Custody

When evidence supports audits or incident investigations, you must know:

1. Which system created the evidence.
2. Which identity collected it.
3. Collection timestamp and timezone.
4. Which repository received it.
5. Who has read/modify/delete permissions.
6. Whether any export/transform occurred.
7. Whether digests/signatures were verified.
8. Whether legal holds or retention locks apply.

If evidence is exported for analysis, preserve the original and log derived copies, tools, and transforms. Never alter originals to polish reports.

## 10. Time Synchronization and Event Timelines

Audit trails need comparable timestamps across source control, pipelines, cloud control planes, Kubernetes, load balancers, and applications.

Controls:

- Use NTP/time synchronization across relevant systems.
- Store timestamps in UTC or with explicit timezone offsets.
- Preserve offsets/timezones on export.
- Distinguish event time from ingestion time.
- Note clock skew or time sources if discrepancies arise.
- Use correlation IDs rather than relying solely on timestamps to stitch events.

### Sample Release Timeline

| UTC Time | Event | Source | Evidence Reference |
| --- | --- | --- | --- |
| 07:40 | Pull request approved | Source control | PR-913 |
| 07:52 | Build and scan completed | CI pipeline | RUN-7821 |
| 08:00 | Production approval | Change system | APR-119 |
| 08:05 | Candidate deployed | Deployment controller | DEP-981 |
| 08:10 | Health gate passed | Monitoring | GATE-221 |
| 08:15 | Traffic ramp 10% | Gateway | ROUTE-554 |
| 08:25 | Traffic ramp 50% | Gateway | ROUTE-557 |
| 08:35 | Promotion complete | Release controller | REL-301 |
| 09:05 | Soak window closed | Monitoring | SLO-991 |

This timeline is illustrative. Real systems must pull events from authoritative sources and never fabricate timestamps to fill gaps.

## 11. Access Rights, Encryption, and Data Protection in Evidence

Evidence can contain sensitive details such as internal hostnames, account IDs, IPs, usernames, request metadata, security configs, or payload fragments. Do not assume all logs may be shared openly with auditors or kept in a single repository.

### Data Classification

Before storing:

- Determine data classification.
- Strip secrets, tokens, private keys, and credentials.
- Redact personal data or unneeded payloads.
- Use IDs/references instead of copying raw data.
- Restrict query strings/headers that might hold tokens.
- Separate operational evidence from business data where unnecessary.

### Access Control

- Use separate roles for evidence writers, readers, auditors, and retention administrators.
- Apply least privilege.
- Enforce MFA/strong auth per policy.
- Audit reads/exports and retention modifications.
- Separate delete rights from normal write rights.
- Restrict cross-environment access.
- Conduct periodic access reviews and revoke privileges on role/staff changes.

### Encryption

Encrypt in transit and at rest per organizational standards. Key management requires an owner, rotation, and auditing. If evidence stores use customer-managed keys, verify decryption permissions and availability during key rotation or account recovery.

Never store secret values in evidence packages simply to reproduce environments. Store secret versions/references and safe verification methods; secret recovery belongs in its own process.

## 12. Privacy, Data Minimization, and Evidence Redaction

The goal is retaining enough evidence to substantiate controls without collecting more personal data or payloads than necessary.

Examples:

- Store pseudonymized event IDs rather than full request bodies.
- Store status codes, routes, latencies, and release IDs rather than full headers.
- Store secret version IDs rather than secret values.
- Store actor IDs via directory references rather than duplicating personal details across stores.
- Store policy check outcomes rather than dumping unrelated policies.

### Verifiable Redaction

When reports are redacted prior to sharing:

- Retain originals in appropriately restricted stores when permitted and needed.
- Record who performed redaction, when, and with which tool.
- Record redaction rules/versions.
- Avoid stripping fields required to verify controls.
- Confirm redacted copies contain no residual secrets or out-of-scope personal data.

Never use redaction to hide failures or alter the meaning of evidence.

## 13. Legal Holds and Retention Exceptions

A legal hold requires preserving specific records/evidence tied to disputes, investigations, or legal obligations. When a legal hold applies, normal deletion schedules must be suspended under authorized instruction.

Procedures should specify:

1. Who can issue or release a legal hold.
2. Which services, releases, users, date ranges, and evidence classes are covered.
3. Which repositories must freeze deletion or retention edits.
4. How to confirm the hold applies across all relevant copies/replicas.
5. How accesses and exports are audited during the hold.
6. How to lift the hold and resume retention schedules.

Never decide on legal holds by guesswork. Escalate to legal/compliance owners per organizational process. Never delete evidence while an active hold applies.

### Exceptions for Retention or Controls

Exceptions require:

- Affected control/policy.
- Justification and exact scope.
- Risk assessment.
- Compensating controls if any.
- Authorized approver.
- Start and expiration dates.
- Remediation owner.
- Tracking and closure evidence.

Exceptions must never become permanent by default. Systems should alert on nearing expirations and block promotion per policy if an exception expires without restoring the control.

## 14. Strategy-Specific Evidence for Recreate

Recreate stops old instances before starting new ones. Evidence must show maintenance/downtime was planned and service recovery completed.

Collect:

- Change approval and maintenance window.
- Before/after source/artifact/config revisions.
- Count of old instances and termination start time.
- Drain results, remaining in-flight requests/jobs, and exceptions.
- Timestamps when new instances were created and became Ready.
- Health checks and smoke/business tests.
- Duration with zero serving endpoints, if any.
- Traffic recovery and post-startup SLOs.
- Rollback/restore actions if the release failed.

Never log just "deployment successful." When downtime occurs, record start/end timestamps, impact scope, and comparison against approved targets.

## 15. Strategy-Specific Evidence for Rolling Update

Rolling Update replaces instances in batches and runs multiple versions concurrently. Evidence must capture the replacement progression and availability over time.

Collect:

- Deployment strategy and `maxSurge`/`maxUnavailable` or equivalents.
- Revision/ReplicaSet/instance inventories before, during, and after rollout.
- Image digests and config revisions per batch.
- Readiness/health results before old instances are removed.
- Pod/instance unavailable counts, Pending states, restarts, and termination events.
- Error rates, latency, capacity, and dependency load at each step.
- Compatibility evidence across old/new versions.
- Pause/resume/rollback events and justifications.

In Kubernetes, correlate Deployment revisions, ReplicaSets, Pod UIDs, events, and rollout statuses. Never store only a single command output from the end, as it misses intermediate states.

## 16. Strategy-Specific Evidence for Blue-Green

Blue-Green maintains two environments. Evidence must prove Green passed checks before cutover, routing switched cleanly, and Blue stayed viable for rollback within the committed window.

Collect:

- Blue/Green inventories, image digests, and config revisions.
- Pre-cutover health/smoke/capacity evidence for Green.
- Shared dependency compatibility and migration status.
- Before/after listener/backend pool/route configurations.
- Cutover timestamp and traffic convergence.
- Connection draining and in-flight request outcomes.
- Per-pool metrics for Blue/Green post-cutover.
- Rollback target health and rollback window duration.
- Decisions to retain, scale down, or clean up Blue.

When shifting traffic via DNS, record record updates, TTLs, resolver checks, and observed convergence time. Never treat "DNS change accepted" as proof all clients switched.

## 17. Strategy-Specific Evidence for Canary

Canary incrementally shifts traffic to the candidate. Evidence must show gated progression, adequate samples, and grounded promote/hold/rollback decisions.

Collect:

- Candidate release ID and target cohort/region.
- Configured traffic weights and observed actual traffic shares.
- Start/end timestamps for each step.
- Sample sizes and soak windows.
- Error/latency/business metrics split by candidate and stable.
- Capacity/autoscaling events per pool.
- Shared dependency saturation.
- Gate results, threshold versions, and exceptions.
- Human/automation identity making promote or rollback decisions.

A 5% traffic split is insufficient evidence if sample sizes are tiny or unrepresentative. Record request/operation counts, route mixes, and durations so reviewers can judge statistical confidence.

## 18. Evidence for Kubernetes, VMs, and Serverless

Different platforms expose different evidence sources. Standardize common schemas/metadata to tie releases to runtime state.

### Kubernetes

Evidence can include:

- Cluster/namespace/workload identities.
- Deployment/StatefulSet/Job revisions and manifest digests.
- ReplicaSet/Pod UIDs, image digests, and config revisions.
- RBAC/service accounts and audit events.
- Rollout events, readiness, and terminations.
- Admission/policy decisions.
- Node/pod capacity and health.

Never export full Secret YAML or credential-bearing environments into evidence packages. Store references/versions and access-verification results only.

### VMs/Servers

Evidence can include:

- Image ID/golden image version.
- Instance IDs, groups/zones/regions, and machine inventories.
- Package/build versions and config revisions.
- IAM roles/security groups/firewall policies.
- Load balancer target health and listener changes.
- Service startup/drain/shutdown logs.
- Provisioning/patch/automation runs.

### Serverless

Evidence can include:

- Function names, published versions, and alias configurations.
- Artifact digests, runtimes, and config references.
- Event source mappings/trigger states.
- Concurrency, per-version invocations, and retry/DLQ metrics.
- Permission/resource policies.
- Deployment/traffic routing events.
- Cold starts, durations, throttling, and error metrics.

Not every provider exposes identical logs or events. Document source systems, APIs/queries, export timestamps, and data limitations.

## 19. Evidence Packages and Storage Structure

A release evidence package can be organized by release ID:

~~~text
evidence/
  checkout-2026-11-30.2/
    manifest.json
    change/
      change-record.json
      approvals.json
    source/
      source-provenance.json
      review-reference.json
    build/
      build-attestation.json
      artifact-digest.txt
      sbom-reference.json
    security/
      scan-summary.json
      policy-evaluation.json
      exceptions.json
    deployment/
      plan.json
      execution-events.json
      runtime-inventory.json
      routing-timeline.json
    validation/
      health-summary.json
      test-summary.json
      slo-window.json
    recovery/
      rollback-plan.json
      recovery-events.json
    closure/
      release-outcome.json
      reconciliation.json
~~~

This structure is a suggestion. Organizations can use GRC platforms, ticketing systems, artifact repositories, log platforms, or evidence vaults. You do not have to copy all data into one place if controlled references remain intact for the full retention duration.

### Manifest

A manifest should record:

- Release ID.
- Evidence package schema version.
- Source systems and evidence reference IDs.
- Digest of each file if exported.
- Creation timestamp and collector identity.
- Retention class/expiry reference.
- Legal hold status reference if applicable.
- Signature/attestation reference.

Never store a freely editable manifest under the same permissions as the files it verifies. Protect it with signatures, immutable storage, or equivalent controls.

## 20. Automating Evidence Collection in Pipelines

Automated collection reduces manual effort and improves consistency. However, pipelines are trustworthy only when identities, logs, timestamps, and storage are protected.

Reference workflow:

1. Issue a unique release ID when initiating a release.
2. Collect change request and approval references.
3. Record source commits and review references.
4. Build artifacts, generating digests and provenance.
5. Run test/security/policy gates and store report references.
6. Verify approvals before promotion.
7. Record deployment plan, strategy, and target scope.
8. Collect execution events and runtime inventory.
9. Collect health/SLO and business validation results.
10. Record outcomes, exceptions, rollbacks, or closures.
11. Generate manifests/digests and write evidence to retention-managed storage.
12. Verify package readability using an auditor role.

### Evidence Collection Pseudocode

~~~text
release_id = create_release_record(change_id)

evidence.add(source_provenance(commit, pull_request))
evidence.add(build_attestation(artifact_digest))
evidence.add(test_and_security_results(artifact_digest))

assert approvals_valid(change_id, risk_tier)
assert policy_gate_passed(release_id)

deployment = execute_strategy(release_id, strategy)
evidence.add(deployment.events)
evidence.add(runtime_inventory())
evidence.add(health_and_slo_window())

if deployment.rollback:
    evidence.add(rollback_events())
    evidence.add(reconciliation_result())

manifest = create_manifest(evidence)
sign_and_store_immutably(manifest, evidence)
verify_readback_as_auditor(manifest)
~~~

This pseudocode outlines flow only. Real implementations require error handling, retries, access controls, and safeguards against partial evidence writes. If the evidence store is unavailable, release workflows must enforce failure behavior per policy—never silently skip saving evidence.

## 21. Verifying Evidence Completeness and Quality

An evidence package can exist yet still fail to substantiate controls. Verify:

- **Authenticity:** are generating sources trusted and identities verifiable?
- **Integrity:** can post-creation tampering be detected?
- **Completeness:** is evidence sufficient for the control objectives?
- **Traceability:** are release, change, artifact, environment, and actors linked?
- **Timeliness:** are timestamps and collection timings consistent?
- **Relevance:** does evidence match the exact scope and release?
- **Readability:** can auditors understand it without holding production privileges?
- **Retention:** is evidence kept per the approved schedule?
- **Confidentiality:** are secrets and out-of-scope data excluded?

### Evidence Completeness Check

Example for a production release:

| Check | PASS When |
| --- | --- |
| Change link | Change ID exists and scope matches the release |
| Approval | Valid approver recorded prior to promotion |
| Artifact provenance | Runtime digest matches built/approved artifact |
| Test/security | Gate results and report references are retrievable |
| Execution | Start/end events and target inventory exist |
| Health | Observation window and candidate/stable metrics exist |
| Recovery | Rollback plan exists along with outcomes if rollback occurred |
| Retention | Package carries a retention class and storage policy |
| Integrity | Manifest/signature/digests verify cleanly |
| Access | Reader/auditor role can read without out-of-policy modify/delete rights |

If an item does not apply, record `N/A` with justification and an owner. Leaving blanks leaves auditors guessing whether an item was inapplicable or missing.

## 22. When Evidence Is Missing, Incorrect, or Inaccessible

Never alter source logs or fabricate retroactive approvals to make records look complete. Classify gaps and document them transparently.

Scenarios:

- Pipeline failed to emit a report.
- Approval reference is missing.
- Runtime digest differs from the approved artifact.
- Timestamps are out of sync.
- Audit logs missing due to retention/ingestion outage.
- Evidence store unreachable.
- Package contains secrets or personal data.
- Manifest digest mismatches a file.

### Gap-Handling Process

1. Record the evidence ID, release ID, and gap.
2. Identify authoritative sources and whether recovery from origin is possible.
3. Preserve related logs/audits before retention expires.
4. Never fabricate replacement data or edit original records.
5. Assess impact on controls and release risk.
6. Notify compliance/security/service owners per policy.
7. Create exception/remediation records if permitted.
8. Supplement with clearly provenanced original evidence where possible.
9. Record root cause and preventive actions.

If a mandatory pre-promotion approval is missing, a post-hoc approval does not retroactively make the earlier event timely approved. Record the deviation and handle it per procedure.

## 23. Audit Logs and Application Logs Are Not the Same

Audit logs record who or which component performed control-relevant actions: creating, modifying, approving, deploying, changing permissions, accessing evidence, or altering retention. Application logs aid operations and request debugging.

| Log Type | Examples | Controls |
| --- | --- | --- |
| Identity/IAM audit | Role grants, token usage, policy changes | Tamper/delete protection, access reviews |
| Source control audit | Reviews, merges, branch protection edits | Bound to user/service identities |
| CI/CD audit | Builds, approvals, promotions, deployments | Records pipeline identity and artifact digests |
| Cloud control plane | VM, load balancer, storage, network changes | Centralized collection and retention |
| Kubernetes audit | API requests, actors, verbs, resources | Policy audit levels and cluster access controls |
| Application logs | Requests, errors, business events | Redaction, data minimization, and retention |
| Security telemetry | Scans, detections, policy violations | Severity, owner, and response evidence |

Never rely solely on application logs to prove who modified production permissions. Use the appropriate identity/control-plane audit source.

## 24. Retention, Archiving, and Deletion Lifecycle

Evidence retention is a lifecycle, not just a TTL setting.

### Lifecycle Stages

1. **Create:** evidence generated from an identified source.
2. **Collect:** collector gathers data and metadata.
3. **Validate:** verify completeness, digests, and schemas.
4. **Store:** persist in access-controlled, retention-managed storage.
5. **Use:** support audits, incidents, or investigations.
6. **Archive:** transition storage tiers per policy.
7. **Hold:** suspend deletion during legal holds.
8. **Expire:** retention ends with zero active holds.
9. **Dispose:** securely delete or dispose per policy.

### Deletion Checks

Upon reaching expiration:

- Confirm no legal hold or investigative hold applies.
- Confirm the retention schedule and trigger are satisfied.
- Identify related copies, replicas, exports, and backups.
- Execute deletion per policy and storage capabilities.
- Log the deletion event, actor/service identity, and scope.
- Verify results via authorized checks.

Never promise instant removal from all backups if storage maintains separate backup/replication lifecycles. Policies must describe backup copies and their corresponding expiration timelines.

## 25. Evidence for Rollbacks, Roll-Forwards, and Incidents

When a release rolls back or rolls forward, evidence must reflect both the decision and post-recovery state.

Collect:

- Triggers/alerts and metrics leading to the decision.
- Human or automation identity making the decision.
- Running release/version and recovery target.
- Database/schema/event/config compatibility.
- Timestamp when traffic/pipelines paused.
- Before and after traffic routing.
- Rollback/roll-forward execution events.
- In-flight requests/jobs and how they were handled.
- Data reconciliation/compensation if performed.
- Post-recovery SLO/business validation.
- Incident ID, postmortem, and remediation owner.

Rollback does not always restore prior state cleanly. If the release created side effects or non-reversible migrations, evidence must specify which data was repaired, which operations were compensated, and who verified the result.

## 26. Compliance Checks Across Deployment Strategies

| Strategy | Key Controls to Emphasize | Critical Evidence |
| --- | --- | --- |
| Recreate | Maintenance approval, downtime plan, backup/recovery, and service resumption check | Change window, stop/start events, health recovery, downtime record |
| Rolling Update | Availability budget, batch gates, compatibility, and readiness | Replica/instance timeline, surge/unavailable, per-batch health, artifact inventory |
| Blue-Green | Green validation, traffic switch authorization, rollback readiness, and shared-state compatibility | Blue/Green inventories, pre-cutover tests, route changes, traffic convergence, rollback window |
| Canary | Cohort/weight, sample sufficiency, thresholds, and promotion decisions | Traffic shares, candidate/stable metrics, gate evaluations, approver/automation decisions |

### Recreate

Evidence must prove downtime was planned and approved, the old group stopped as scheduled, the new group achieved readiness, and service recovered. If backup/restore ran, log the backup ID, timestamp, restore verification, and owner.

### Rolling Update

Evidence must demonstrate each batch advanced only after gates passed. Preserve replica states over time, readiness, unavailable counts, capacity, and compatibility. If the rollout paused, record the reason and resume/rollback decision.

### Blue-Green

Evidence must show Green was tested before production cutover, listeners/routes switched accurately, Blue stayed ready throughout the rollback window, and shared state remained compatible. Upon Blue cleanup, store the approval/decision and proof the rollback window closed.

### Canary

Evidence must tie each traffic step to metrics, sample sizes, soak durations, and gate versions. Store both configured weights and observed actual traffic. Automated promotions still require logged policy evaluations and controller identities.

## 27. Auditing Access to Evidence

Evidence stores may contain sensitive operational details valuable during investigations. Separate access controls by role:

- Collector: write-only to authorized prefixes/buckets/release scopes.
- Release operator: read results needed for releases; cannot delete audit evidence.
- Auditor: read-only access with manifest/metadata retrieval.
- Compliance/legal: scoped access including hold administration.
- Retention administrator: manages policies under independent approval.
- Security incident responder: time-bound, audited emergency access.

### Access Reviews

Periodically:

1. Export the list of principals/roles holding access.
2. Reconcile against owners and business need.
3. Audit for wildcard, public, or cross-account access.
4. Revoke excess privileges and stale credentials.
5. Verify audit logging remains active.
6. Record review results, reviewer, and remediations.

Never allow a single identity to edit evidence, alter retention locks, and delete audit trails without independent controls.

## 28. Runbook for Preparing Evidence for a Production Release

### Pre-Release

1. Identify applicable control inventory and risk tier.
2. Attach change ID, service owner, and release ID.
3. Verify approval matrix and separation of duties.
4. Record source commit, reviews, artifact digest, and provenance.
5. Collect tests, security scans, SBOM, and policy gates.
6. Confirm retention class and evidence destination.
7. Check secret/data redaction and collector permissions.
8. Record deployment strategy, target scope, health gates, and rollback plan.

### During Release

1. Record actor/pipeline identity and timestamps.
2. Record actual deployed artifact/config revisions.
3. Capture instance/Pod/function inventories.
4. Record each traffic/cutover step and gate result.
5. Capture health/SLO, capacity, and business validations.
6. Log pauses, exceptions, rollbacks, or roll-forwards if triggered.
7. Keep secrets and sensitive payloads out of logs/evidence.

### Post-Release

1. Confirm runtime inventory matches the release record.
2. Verify package completeness and manifest digests.
3. Confirm the auditor role can read the package.
4. Store in the repository under the right retention class.
5. Record closure, exceptions, and owners.
6. Open remediation items for any evidence gaps.
7. Retain packages per retention/legal hold policies.

## 29. Hands-On Exercise: Building an Evidence Package for Canary Checkout API

**Scenario:** Checkout API v5 is released via Canary in production. The release starts at 5% traffic, advancing to 20%, 50%, and 100%. Because the service handles order and payment data, it is classified under the High risk tier in this exercise's hypothetical policy. The pipeline produces digest-pinned artifacts; the change system stores approvals; gateways and monitoring record traffic/health.

### Part A — Define Controls

1. List controls covering change approval, source review, artifact provenance, security scans, deployment permissions, and rollback.
2. Identify data classification and service/region scope.
3. Assign owner, approver, pass criteria, and retention class to each control.
4. Define an exception path if a gate cannot execute.

### Part B — Collect Pre-Deployment Evidence

1. Record change ID and release ID.
2. Link commit, pull request, and reviewers.
3. Record pipeline run, image digest, signature, and SBOM reference.
4. Collect test/security reports and policy evaluations.
5. Verify independent approval per risk tier.
6. Verify rollback plan and data compatibility.

### Part C — Collect Evidence During Canary

1. Record candidate inventory, image digest, and config revision.
2. Store configured traffic weights and actual observed traffic shares.
3. For each step (5%, 20%, 50%, 100%), record timestamps, sample sizes, and soak windows.
4. Store candidate/stable errors, latency, capacity, and business metrics.
5. Record gate results, threshold versions, and promotion decisions.
6. If a rollback occurs, store triggers, actors, route changes, and reconciliation.

### Part D — Seal the Evidence Package

1. Create a manifest linking all evidence references.
2. Compute digests for exported files and sign the manifest per organizational mechanics.
3. Store in the evidence store under the approved retention class.
4. Verify an auditor role can read and validate integrity.
5. Confirm the package contains no secrets or unnecessary customer data.
6. Log exceptions/remediations if evidence is missing.

### Recording Sheet

| Category | Evidence to Store |
| --- | --- |
| Control mapping | Control ID, source policy, owner, pass criteria |
| Change | Change ID, risk tier, scope, and release ID |
| Approval | Approver identity, role, decision, and timestamp |
| Provenance | Commit, PR, pipeline, artifact digest, signature, and SBOM |
| Security/testing | Scan/test reports, gate version, results, and exceptions |
| Deployment | Strategy, target inventory, version/config revisions |
| Canary | Traffic weights/shares, sample sizes, soak windows, and gates |
| Health | Errors, latency, capacity, and business validation |
| Recovery | Rollback/roll-forward events and reconciliation |
| Retention/integrity | Retention class, manifest digest, storage policy, and readback |
| Privacy/access | Redaction results, reader roles, and access audits |
| Closure | Outcome, evidence gaps, owner, and remediation |

## 30. Exercise Completion Criteria

Learners complete this lesson when they can:

1. Distinguish policy, control, evidence, exception, and retention.
2. Identify compliance obligations from official sources and build a control inventory.
3. Classify releases by risk tier, service, and data scope.
4. Construct a traceable release evidence package.
5. Link source commits, reviews, build provenance, artifact digests, and runtime state.
6. Collect approval, policy gate, and separation-of-duties evidence.
7. Establish retention schedules with owners, triggers, archiving, and disposal.
8. Protect integrity using manifests, digests, signatures, and immutable storage.
9. Manage access, encryption, redaction, and data minimization.
10. Handle legal holds and exceptions via authorized processes.
11. Distinguish evidence required for Recreate, Rolling Update, Blue-Green, and Canary.
12. Verify completeness, authenticity, traceability, and readback of evidence packages.
13. Write runbooks to handle evidence gaps without falsifying source records.
14. Produce auditable Canary release records suitable for audits and incident reviews.

A release may be technically complete yet still lack sufficient records proving controls operated. When obligations map to owned controls, evidence links releases, artifacts, and runtime state, and storage enforces clear integrity, access, and retention rules, organizations can reconstruct deployment decisions and evaluate outcomes without depending on operator memory. Actual retention durations and legal scope must come from authorized organizational policies and owners; technical systems are responsible for enforcing and retaining evidence faithfully according to those decisions.
