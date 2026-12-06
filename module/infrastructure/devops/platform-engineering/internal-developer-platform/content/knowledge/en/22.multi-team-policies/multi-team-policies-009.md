# Reconciling Compliance Evidence with Actual State

## 1. Why Must an IDP Reconcile Evidence with Actual State?

An **Internal Developer Platform (IDP)** is an internal product helping developers self-create services, provision resources, and deploy through **golden paths**. Platforms typically combine policy engines, service catalogs, workflow controllers, IaC pipelines, Kubernetes, cloud accounts, secrets managers, databases, and observability systems. Together, these generate rich data about configurations, permissions, deployments, and operations.

A policy may mandate that production databases enable encryption, stay in approved regions, run backups, and carry valid owners. An IaC plan may declare all of those; the API response may report successful provisioning; the catalog may show `compliant`. Yet the live resource may have been altered manually, the provider may have applied something different, a controller may not have finished reconciling, or collected evidence may be stale.

Thus, **policy declarations, deployment intent, evidence, and observed runtime state are distinct layers of information**. A trustworthy IDP reconciles them continuously by time, source, and exact scope.

For example:

- IaC declares an encrypted database, yet provider inventory observes encryption disabled.
- A Kubernetes manifest includes a NetworkPolicy, yet the policy was deleted directly post-deployment.
- The service catalog lists `checkout-backend` as owner, yet cloud tags and alert routing still point to the previous team.
- A CI security scan passed on image digest A, yet production runs digest B.
- A backup job reports success, yet restore testing has not proven data can actually be recovered.
- An evidence collector loses connectivity, yet the dashboard keeps displaying `PASS` from yesterday's check.
- An exception expired, yet the compliance dashboard still uses the stale approval to mark the resource compliant.

The lesson **"Reconciling Compliance Evidence with Actual State"** belongs to the **Multi-Team Policies** chapter of the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module. It focuses on evidence modeling, desired/observed state, freshness, integrity, continuous evaluation, drift detection, and remediation — enabling organizations to know which controls are satisfied, based on what evidence, as of when, and who resolves divergences.

After this lesson, readers can:

1. Distinguish policy intent, configuration, attestation, evidence, and runtime observation.
2. Design evidence records bound to controls, resources, tenants, sources, timestamps, and provenance.
3. Reconcile desired state against observed state across diverse providers and workloads.
4. Classify `PASS`, `FAIL`, `UNKNOWN`, `STALE`, `NOT_APPLICABLE`, and `EXCEPTION_ACTIVE`.
5. Evaluate evidence freshness, completeness, integrity, and confidence.
6. Build continuous compliance combining event-driven checks and periodic reconciliation.
7. Manage drift, exceptions, remediation, and evidence retention.
8. Design APIs, dashboards, audits, SLOs, and tests for multi-team governance.

> **Principle:** A control evaluates to `PASS` only when supported by fitting, sufficiently fresh, properly scoped evidence from a verifiable source. Missing evidence never equates to proven compliance.

## 2. Distinguishing Policy, Desired State, Observed State, and Evidence

These concepts are frequently collapsed into a single `status` field, creating misleading dashboards.

| Concept | Meaning | Example |
| --- | --- | --- |
| Policy | Rule that must be satisfied | Production DBs must enable encryption |
| Desired state | Approved target configuration | IaC declares `encryption=true` |
| Applied state | Config requested by deployment/controller | Provider update operation completed |
| Observed state | State read directly from the live system | Provider API returns `encryptionEnabled=false` |
| Evidence | Data proving an assertion | API response, signed attestation, scan report |
| Evaluation | Outcome of comparing evidence against control | `FAIL` because observed `encryption=false` |
| Finding | Divergence or missing evidence needing action | Database encryption drift |
| Remediation | Controlled corrective action | Re-enable encryption after change approval |

### 2.1. Desired Is Not Observed

An IaC plan reflects intent prior to apply. Apply success proves the operation finished per provider response, not necessarily that the resource currently rests in the desired state. Read back the resource or rely on provider events/attestations with strong semantics.

### 2.2. Observed Is Not Always the Complete Truth

Provider APIs may return partial attributes, caches can be stale, telemetry samples traffic, and collectors may lack read rights on key fields. Always pair observed state with source, timestamp, coverage, and limitations.

### 2.3. Evidence Does Not Automatically Create Compliance

A log line saying "backup success" proves only that an event was logged. It does not prove backups are retained, restorable, tied to the right database, respecting retention, or stored in an approved region. Controls must define exactly which assertions suffice.

### 2.4. An Aggregate Status Must Not Hide Details

A service may evaluate 20 controls: 18 `PASS`, 1 `FAIL`, 1 `UNKNOWN`. Showing a single `COMPLIANT` badge hides real risk. Dashboards must preserve per-control results and compute aggregates using transparent rules.

## 3. Evidence Model: Control, Subject, Assertion, and Source

An evidence model should cleanly answer who, what, where, when, based on what data, and with what decision.

### 3.1. Components

| Component | Description | Example |
| --- | --- | --- |
| Control | Requirement under evaluation | `db.encryption.required` |
| Subject | Target governed by the control | Logical resource ID of PostgreSQL |
| Scope | Organization/tenant/team/environment | `checkout/staging` |
| Assertion | Verifiable proposition | `encryptionEnabled=true` |
| Evidence source | System supplying the data | Cloud provider API |
| Evidence artifact | Concrete record or document | Response snapshot, signed report |
| Observation time | When the source observed state | `observedAt` |
| Collection time | When the collector fetched data | `collectedAt` |
| Evaluator | Evaluation logic and version | `policy-bundle v17` |
| Decision | Reconciliation outcome | `PASS`/`FAIL`/`UNKNOWN` |
| Finding | Issue requiring follow-up | Encryption drift |
| Remediation | Corrective action or workflow | Re-enable encryption |

### 3.2. One Control May Require Multiple Pieces of Evidence

For example, the control "database has backups and is recoverable" may require:
- Backup configuration enabled.
- Successful backup job within the defined window.
- Recovery points within retention bounds.
- Recent successful restore test.
- Evidence bound to the exact database/resource.
- Backup storage located in an approved region.
- Restore test not run against dummy data or non-equivalent environments.

A single `backupEnabled=true` flag cannot prove the full control.

### 3.3. Evidence Must Bind to the Exact Subject

Evidence from a staging database does not prove production database compliance. Evidence for image digest A does not prove a deployment running digest B is safe. Bind resource ID, tenant ID, environment, region, and immutable identifiers into every evidence record.

### 3.4. Controls Can Combine Multiple Assertions

A control bundle may compose assertions using AND/OR logic. Example:
- AND: encryption enabled AND key belongs to approved key ring.
- OR: backups run via provider-native mechanism OR approved external system.
- Threshold: restore test succeeded within 30 days.
- Temporal: zero public ingress observed across all valid snapshots in the audit window.

Policy authors must define explicit semantics rather than letting evaluators guess.

## 4. Classifying Evidence by Source and Trust Level

Different evidence sources bring distinct characteristics and limits.

| Source | Typical Evidence Provided | Limitations to Understand |
| --- | --- | --- |
| IaC source/plan | Desired config, planned diff | Does not prove apply or runtime state |
| CI pipeline | Build/test/scan outputs | Must bind commit, artifact digest, pipeline identity |
| Deployment controller | Applied revision, rollout status | May lag behind provider-side drift |
| Cloud provider API | Config and resource state | Field coverage, caching/freshness, permissions |
| Kubernetes API | Object spec/status | Does not prove all node/network dataplanes converged |
| Runtime telemetry | Behavior, traffic, health | Sampling, gaps, cardinality |
| Security scanners | Vulnerability/config findings | Scan scope, signatures, database version |
| Identity providers | Principal/group state | Caching and propagation lag |
| Backup/restore systems | Backup jobs and restore results | Verify resource, recovery point, and retention |
| Audit logs | Actor/action/timestamp | Does not necessarily prove final outcome |
| Signed attestations | Claims signed by an identity | Must verify signer, subject, predicate, trust policy |
| Human approvals | Authoritative decisions | Never substitutes for live-state evidence |

### 4.1. Evidence from Source Code and Pipelines

Source manifests prove a configuration was requested in a specific commit. Record commit SHA, repository, branch/protection context, pipeline run ID, artifact digest, and signer identity — never just a pipeline name or unstable URL.

### 4.2. Evidence from Providers

Provider responses must capture account/project, region, external resource ID, API version, `observedAt`, and collector identity. If an API returns only desired config rather than effective live state, the control must surface that limitation.

### 4.3. Evidence from Runtime

Runtime evidence includes network flows, pod security contexts, encryption handshakes, policy enforcement events, and workload health. Record sampling intervals, aggregation windows, dropped events, and blind spots.

### 4.4. Human Approvals Are Decision Evidence

An approval proves an authority permitted an action within a defined scope. It does not prove the resource was configured accurately, that exceptions stay valid, or that compensating controls still run.

## 5. Evidence Records and Provenance

An evidence record should be a structured object with schema, source, timestamps, and integrity metadata.

### 5.1. Illustrative JSON

~~~json
{
  "evidenceId": "ev-8821",
  "controlId": "db.encryption.required",
  "subject": {
    "tenantId": "tnt-checkout",
    "resourceLogicalId": "tnt-checkout/checkout-api/prod/postgres",
    "providerExternalId": "db-91",
    "environment": "production"
  },
  "assertion": {
    "name": "encryptionEnabled",
    "operator": "equals",
    "expected": true,
    "observed": true
  },
  "source": {
    "system": "cloud-provider-api",
    "account": "prod-account-01",
    "region": "ap-southeast-1",
    "apiVersion": "v3"
  },
  "observedAt": "2026-12-01T08:30:00Z",
  "collectedAt": "2026-12-01T08:30:04Z",
  "collector": "compliance-observer",
  "schemaVersion": "v1",
  "integrity": {
    "digest": "sha256:example-digest",
    "signatureRef": "sig-ev-8821"
  }
}
~~~

Values above are illustrative. Production schemas must define canonical serialization, digest algorithms, signature trust, evidence retention, and access controls.

### 5.2. Fields to Include

- Unique evidence ID.
- Control ID and control version.
- Subject/resource identity.
- Tenant/organization/environment scope.
- Assertion name, expected, and observed values.
- Source system, account, region, API version.
- `observedAt` and `collectedAt`.
- Collector identity and permission scope.
- Schema version and evaluator compatibility.
- Evidence digest/signature or immutable storage reference.
- Freshness/validity window.
- Collection errors, coverage, and limitations.
- Correlation ID, operation ID, or deployment revision.

### 5.3. Field-Level Provenance

A resource snapshot may pull encryption from a provider API, owner from the service catalog, classification from the data catalog, and runtime network state from flow telemetry. Each assertion needs its own provenance; never attach a single generic source to an entire snapshot.

### 5.4. Separate Evidence Artifacts from Evaluation Results

Evidence artifacts hold collected facts. Evaluation results hold an evaluator's decision at a specific time under a specific policy version. When policies change, valid existing evidence can be re-evaluated — never alter raw evidence to rewrite historical outcomes.

## 6. Freshness: How Recent Must Evidence Be to Remain Valid?

Evidence true at collection time can become untrue today. Encryption settings change, owners transfer, firewall rules open, and certificates expire.

### 6.1. Time Concepts

- `observedAt`: when the source observed the state.
- `collectedAt`: when the collector fetched the data.
- `evaluatedAt`: when the policy evaluator decided.
- `validUntil`: when evidence ceases to be fresh enough for the control.
- `receivedAt`: when evidence entered the registry.
- `lastSuccessfulObservation`: last time the source returned valid data.

Never substitute `collectedAt` for `observedAt`. A collector might simply re-fetch an old cached snapshot.

### 6.2. Freshness Windows by Control

| Control | Example Freshness Window | Rationale |
| --- | --- | --- |
| Owner/team binding | Minutes to an hour | Memberships/transfers shift |
| Production encryption | Minutes or event-driven | High-impact security risk |
| Runtime network exposure | Continuous or minutes | Exposure can shift rapidly |
| Vulnerability scans | Per release or daily | Scanner DBs update constantly |
| Backup jobs | Per backup schedule | Must prove within window |
| Restore tests | Per policy, e.g., 30 days | Proves periodic recoverability |
| Cost allocation | Per billing export cycle | Provider billing typically lags |
| Certificate validity | Hourly or event-driven | Approaching expiry needs early warnings |

These are examples. Control owners must set freshness from rate of change, impact, and observability.

### 6.3. Freshness Is Not File Age

Newly uploaded evidence may wrap an old snapshot. Inspect source observation time, source version, and collection method. If a source lacks reliable timestamps, document the limitation and apply conservative validity bounds.

### 6.4. Stale Does Not Mean FAIL

Expired evidence should transition to `STALE` or `UNKNOWN` per control semantics. Never assert a resource is broken without observation; conversely, never hold `PASS` indefinitely on stale evidence.

## 7. Desired State vs. Observed State: Reconciliation Model

A resource needs at least three views:
- Desired: approved configuration/policy.
- Applied: what operations/controllers requested.
- Observed: what providers/runtimes currently report.

### 7.1. State Matrix

| Desired | Applied | Observed | Interpretation |
| --- | --- | --- | --- |
| Compliant | Compliant | Compliant | Can `PASS` if evidence is fresh |
| Compliant | Pending | Unknown | Rolling out, inconclusive |
| Compliant | Compliant | Non-compliant | Drift or unexpected provider behavior |
| Non-compliant | Non-compliant | Non-compliant | Both intent and actual violate |
| Compliant | Unknown | Compliant | Observed looks valid, yet verify applied provenance |
| Unknown | Compliant | Compliant | Missing desired baseline, incomplete assessment |
| Compliant | Failed | Compliant | Old resource may still be healthy; investigate operation |
| Compliant | Compliant | Stale | Must re-collect |

### 7.2. Never Compare Across Mismatched Semantics

Desired `encryption=true` may denote encryption at rest, while observed `providerEncryptionEnabled=true` may reflect only one storage layer. Confirm both fields share exact meaning, resource, and scope before comparing.

### 7.3. Desired State Must Be Versioned

Store policy version, IaC revision, template version, and deployment revision. When desired state shifts, never silently evaluate observed state against an outdated baseline.

### 7.4. Partial Convergence

Controllers may apply multi-step changes: create key, attach key, enable encryption, verify. During transitions, state may sit in `PARTIALLY_APPLIED`. Controls can grant a bounded grace period without letting it drag indefinitely.

## 8. Evaluation Outcomes: PASS, FAIL, UNKNOWN, and Other States

A compliance system cannot rely on booleans alone.

| Outcome | Meaning | Example |
| --- | --- | --- |
| `PASS` | Fresh evidence satisfies control assertions | Provider confirms encryption enabled |
| `FAIL` | Valid evidence proves assertions violated | Public ingress open against policy |
| `UNKNOWN` | Insufficient data to conclude | Provider API unreachable |
| `STALE` | Evidence past freshness window | Encryption snapshot from yesterday |
| `NOT_APPLICABLE` | Control excluded for verified scope | Backup control skipped for stateless service |
| `EXCEPTION_ACTIVE` | Control waived under valid exception | Active time-bound quota exception |
| `PENDING` | Awaiting operation or evidence | Deployment still rolling out |
| `ERROR` | Technical collector/evaluator failure | Schema parse failure |
| `CONFLICT` | Authoritative sources disagree | Registry and provider list different owners |

### 8.1. FAIL Requires Positive Evidence

A provider API returning `encryption=false` is `FAIL` if the field matches control semantics. A provider API timeout is not proof of `encryption=false`; that is `UNKNOWN`/`ERROR`.

### 8.2. UNKNOWN Needs an Owner and Deadline

Prolonged `UNKNOWN` states are themselves risks. Dashboards should highlight which source is missing, last successful observation, accountable owner, and recovery deadline.

### 8.3. NOT_APPLICABLE Requires Proof

Never let a service self-declare `notApplicable=true`. The evaluator must verify scope exclusion from authoritative resource-type/architecture metadata and policy rules.

### 8.4. Aggregate Statuses Must Be Transparent

For instance, aggregate status can resolve to:
- `NON_COMPLIANT` if any critical control is `FAIL`.
- `NEEDS_ATTENTION` if critical `STALE`/`UNKNOWN` exist.
- `COMPLIANT` if all required controls `PASS` or hold policy-valid exceptions.
- `NOT_ASSESSED` if control coverage is incomplete.

Never mask `UNKNOWN` behind an average `PASS` percentage.

## 9. Continuous Compliance: Event-Driven and Periodic Evaluation

A single pre-deployment scan cannot guarantee compliance days later. Combine event-driven checks with periodic reconciliation.

### 9.1. Event-Driven Triggers

- Resource created/updated/deleted.
- Policy bundle changed.
- Ownership transfer.
- Provider configuration event.
- Kubernetes admission/update.
- Deployment revision changed.
- IAM/group membership changed.
- Exception approved/revoked/expired.
- Backup/restore event.
- Vulnerability scan published.
- Runtime exposure alert.

Event-driven checks lower detection latency, yet can miss events or receive duplicates/out-of-order deliveries.

### 9.2. Periodic Reconciliation

Run scheduled scans to:
- Catch resources altered outside event pipelines.
- Recover missed events.
- Refresh aging evidence before expiry.
- Re-evaluate after policy updates.
- Reconcile provider inventory against registries.
- Verify remediations truly completed.

### 9.3. Combining Both Mechanisms

Event-driven evaluation catches changes fast; periodic scans close gaps. Never treat webhooks as infallible — provider events lag, duplicate, or drop.

### 9.4. Throttling Collector Load

Evidence collection consumes provider APIs, DB connections, and telemetry capacity. Enforce per-tenant concurrency/rate limits, jitter, pagination, incremental scans, and priority for critical resources. Never let compliance scanners become noisy neighbors.

~~~mermaid
sequenceDiagram
    participant Source as Provider / Runtime
    participant Collector as Evidence Collector
    participant Store as Evidence Registry
    participant Eval as Policy Evaluator
    participant Owner as Resource Owner
    Source->>Collector: Observed state and source version
    Collector->>Store: Publish signed, scoped evidence
    Store->>Eval: Evidence + provenance + freshness
    Eval->>Eval: Evaluate control version
    alt Control passes
        Eval->>Store: Record PASS with validUntil
    else Drift or missing evidence
        Eval->>Owner: Open finding with reason and evidence refs
        Owner->>Source: Approved remediation
        Source->>Collector: New observed state
        Collector->>Store: Publish post-change evidence
        Store->>Eval: Re-evaluate
    end
~~~

## 10. Evidence Pipeline and Reference Architecture

~~~mermaid
flowchart TD
    Sources["IaC / CI / Cloud / Kubernetes / Runtime / Identity"] --> Collectors["Scoped evidence collectors"]
    Collectors --> Normalize["Normalize and validate evidence"]
    Normalize --> Store["Immutable evidence store"]
    Store --> Evaluator["Versioned policy evaluator"]
    Policy["Policy registry and control definitions"] --> Evaluator
    Registry["Service/resource registry"] --> Evaluator
    Evaluator --> Results["Control evaluations and findings"]
    Results --> Dashboard["Tenant and platform dashboards"]
    Results --> Workflow["Remediation / exception workflow"]
    Workflow --> Changes["Approved changes and operations"]
    Changes --> Sources
    Results --> Audit["Audit and reporting"]
    Scheduler["Event triggers + periodic scheduler"] --> Collectors
~~~

This architecture can be deployed as multiple services or one control plane, keeping responsibilities cleanly separated:
- Collectors gather evidence under scoped identities.
- Normalizers validate schemas, subjects, and provenance.
- Evidence stores retain artifacts and integrity.
- Policy evaluators apply exact versions/controls.
- Finding services track lifecycles.
- Workflow services execute remediation/exceptions.
- Dashboards surface status and freshness.

### 10.1. Evidence Collectors Do Not Decide Policy

Collectors observe and report facts; evaluators run control logic. This allows re-evaluating preserved evidence when policy versions change and prevents collectors from self-assigning `PASS`.

### 10.2. Registries Are Identity Authorities

Evaluators must link provider external IDs to logical resources, tenants, services, and environments. Never match solely on display names or unverified tags.

### 10.3. Evidence Stores and Result Stores Are Distinct

The evidence store preserves raw artifacts and provenance; the result store tracks evaluations, findings, and current statuses. Results can be recomputed from valid evidence and matching policy versions.

## 11. Collecting Evidence Safely and Within Bounds

### 11.1. Least Privilege for Collectors

Collectors read only the exact accounts, projects, namespaces, resource types, and fields required. Never grant global admin roles just to scan compliance.

### 11.2. Tenant Partitioning

Collectors may run under a central identity yet must filter/authorize on the backend and attach verified tenant context. Never let one tenant read another tenant's raw evidence via APIs or dashboards.

### 11.3. Rate Limits and Pagination

- Cap provider API calls per account/region/service.
- Use pagination and checkpoints.
- Use incremental cursors where sources support them.
- Add jitter so all collectors do not fire at once.
- Enforce retry budgets and backoff.
- Prioritize critical controls when provider quotas tighten.

### 11.4. Collection Failures

Record source errors, retryability, permission scopes, `lastSuccessfulObservation`, and `nextAttemptAt`. Never convert failures into empty results: empty can mean "zero resources" or "collector blocked," which must stay distinct.

### 11.5. Snapshot Consistency

Across multi-minute API sweeps, resources can change mid-collection. Snapshots should record collection windows, source versions, and partial consistency. Critical controls may require read-after-write or final rechecks before deciding.

## 12. Evidence Integrity, Authenticity, and Chain of Custody

Evidence holds value only when proven untampered, sourced reliably, and bound to the right subject.

### 12.1. Integrity Controls

- Canonical serialization prior to hashing.
- Artifact hashes/digests.
- Signatures or trusted storage controls.
- Immutable/append-only retention where required.
- Collector identities and key rotation.
- Access logs for reads/exports.
- Schema validation.
- Tamper detection and backups.

### 12.2. Verifying Signed Attestations

Attestation checks must validate:
- Signer identity and trust root.
- Signature validity and key status.
- Subject digest/resource identity.
- Predicate type and semantics.
- `issuedAt`/expiry.
- Build/deploy context.
- Policy trust rules.

A JSON file containing `signed=true` is not a signed attestation. Verify signatures and trust chains cryptographically.

### 12.3. Chain of Custody

Record which collector gathered it, through which pipeline, how it was normalized, where stored, who accessed it, and which evaluator consumed it. When exported for audits, trace exports back to exact artifact versions.

### 12.4. Integrity Does Not Guarantee Correctness

A hash proves an artifact has not changed since hashing — not that the source was accurate, the collector uncompromised, or the assertion semantically sound. Trust requires source validation, independent verification, and sound control design.

## 13. Mapping Controls to Evidence

Control catalogs should specify explicit evidence contracts.

| Control | Required Evidence | Evaluation Rule | Example Freshness |
| --- | --- | --- | --- |
| Production DB encryption | Provider config + key reference | Enabled with approved key | 5 minutes |
| Private networking | Provider endpoint config + network policy | Zero policy-violating public paths | 5 minutes |
| Approved region | Provider observed region | Region in allowlist | At creation and periodic |
| Owner metadata | Registry binding + provider tags | Owner active, tags match | 1 hour |
| Vulnerability baseline | Signed scan + image digest | Zero unresolved critical findings | Per release/24h |
| Backups | Config + job results + restore test | Recent backup, restore test in window | Scheduled |
| Secret rotation | Secret version/rotation evidence | Version and age within policy | 1 hour |
| Audit logging | Provider audit config + ingestion health | Enabled and events reaching sink | 5 minutes |
| Runtime policies | Admission/agent/flow evidence | Required enforcement active | Continuous/5m |
| Certificate validity | Certificate chain and expiry | Valid, trusted, sufficient remaining TTL | 5 minutes |

Freshness windows are examples. Control owners must calibrate them to risk and source characteristics. Critical controls may demand multiple independent sources for adequate assurance.

### 13.1. Evidence Contracts Must Cover Negative Cases

For an encryption control, specify handling for:
- Field absent.
- API permission denied.
- Resource not found.
- Provider returns stale snapshot.
- Key reference unknown.
- Encryption enabled yet key disabled.
- Resource currently transitioning.
- Evidence subject mismatch.

Never write only the `PASS` condition.

### 13.2. Control Ownership

Every control needs an owner, reviewer, severity, scope, evaluation version, evidence requirements, freshness, exception eligibility, and remediation guidance. Never leave unowned policy rules floating.

## 14. Drift Detection: Catching Divergence Between Desired and Observed

Drift is divergence between approved desired state and actual state. Not all differences are violations — some reflect provider normalization or controller reconciliation.

### 14.1. Drift Categories

- Configuration drift: encryption, networking, retention, or replica count diverges from desired.
- Ownership drift: owner/team/tenant tags diverge from registry.
- Version drift: image digest or deployment revision diverges from approved artifact.
- Permission drift: IAM roles/grants altered.
- Runtime drift: workloads exhibit unexpected processes/behavior.
- Inventory drift: resource exists without registry binding or vice versa.
- Evidence drift: evidence source/version no longer reflects current state.
- Policy drift: resource not yet evaluated under new control version.

### 14.2. Drift Severity

| Severity | Example | Response |
| --- | --- | --- |
| Critical | Policy-violating public access, encryption off for restricted data | Alert/contain per runbook |
| High | Wrong owner binding, out-of-scope privileged permission | Urgent triage and restrict actions |
| Medium | Backup retention mismatch or missing cost tag | Remediate within SLA |
| Low | Stale description/docs URL | Owner task |

Severity should reflect impact, exposure, and data classification — not just field type.

### 14.3. Never Resolve Drift with Last-Write-Wins

If GitOps, the cloud console, and controllers edit the same field, establish source authority and ownership. Prevent reconciliation loops from endlessly overwriting each other. Each field needs one authoritative writer or a clear conflict-resolution protocol.

### 14.4. Separating Drift from Transient Convergence

Right after apply, observed state may take time to converge. Bounded grace periods with retries are fine when capped by a deadline. Once overdue, open a finding. Grace periods must never mask critical exposures.

## 15. Remediation: From Finding to Verified State

A finding closes only when fresh evidence proves the control passes or a valid disposition exists.

### 15.1. Finding Lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> OPEN
    OPEN --> TRIAGED
    TRIAGED --> REMEDIATION_PLANNED
    REMEDIATION_PLANNED --> IN_PROGRESS
    IN_PROGRESS --> VERIFYING
    VERIFYING --> RESOLVED: Fresh evidence passes
    VERIFYING --> OPEN: Still failing
    OPEN --> EXCEPTIONED: Valid exception approved
    EXCEPTIONED --> OPEN: Exception expires or revoked
    TRIAGED --> ACCEPTED_RISK: Authorized risk acceptance
    ACCEPTED_RISK --> OPEN: Review date reached or conditions change
    RESOLVED --> CLOSED
~~~

State names may differ, yet executed remediation must stay distinct from verified remediation.

### 15.2. Remediation Workflow

1. Open finding linking control, subject, evidence, and severity.
2. Resolve owner from authoritative registry.
3. Assess impact and affected tenants/resources.
4. Pick auto-remediation or manual workflow by risk.
5. Open an approved change/operation if needed.
6. Execute under a scoped identity.
7. Collect fresh post-change evidence.
8. Re-evaluate the control.
9. Close the finding only when evaluation and evidence pass.
10. Record audits and outcomes.

### 15.3. Auto-Remediation Requires Guardrails

Safe tasks like adding missing labels or restoring harmless settings can run automatically. Yet enabling encryption, rotating keys, altering network routes, or stripping public endpoints can trigger downtime. Enforce:
- Risk classification.
- Precondition checks.
- Dry-runs/diffs.
- Approvals or maintenance windows.
- Idempotency.
- Rollbacks/compensation.
- Post-change verification.
- Stop conditions on unexpected observed state.

### 15.4. Never Close Findings on Operation Success Alone

Operation success is workflow evidence, not proof that the control passes. Re-collect observed state from the authoritative source respecting the control's freshness window.

## 16. Exceptions and Risk Acceptance in Compliance Evaluation

Exceptions waive a control within an approved scope and time window. Risk acceptance records an authorized decision to accept a known risk. Related, yet distinct.

### 16.1. Exception Records Must Bind to Controls

Require:
- Control ID/version.
- Subject/resource/tenant scope.
- Requested and approved values.
- Rationale/evidence.
- Requester and approver authority.
- `effectiveFrom` and `expiresAt`.
- Compensating controls.
- Usage limits.
- Review/renewal terms.

### 16.2. Exceptions Do Not Turn Observed State into PASS

Suppose a public endpoint remains open. An exception may report `EXCEPTION_ACTIVE` or `PASS_WITH_EXCEPTION` per reporting policy, yet the raw observed assertion remains `public=true`. Never overwrite evidence to pretend public access does not exist.

### 16.3. Expiry and Revocation

When an exception expires or is revoked:
- Re-evaluate the control.
- Reopen the finding if observed state still violates.
- Block future operations relying on the exception.
- Determine remediation and resource lifecycle.
- Retain historical decisions and prior evidence.

### 16.4. Risk Acceptance Does Not Erase Findings

Use `ACCEPTED_RISK` carrying approver, scope, rationale, and review date. Reports must make clear it is accepted risk, not compliant posture.

## 17. Multi-Team Governance: Who Owns Controls, Evidence, and Remediation?

One control can span multiple groups:
- Platform team owns collectors or shared clusters.
- Product teams own services and runtime configs.
- Security team owns control definitions.
- Data owners confirm classifications.
- Finance owns cost mappings.
- Cloud team owns provider accounts.
- Audit/compliance teams consume evidence and reports.

### 17.1. Separating Roles

| Role | Responsibility |
| --- | --- |
| Control owner | Defines control, severity, and evidence contract |
| Evidence source owner | Guarantees source data and API semantics |
| Collector operator | Collects evidence with least privilege |
| Resource owner | Remediates findings on owned resources |
| Policy evaluator owner | Maintains evaluation logic and versions |
| Exception approver | Approves within authority |
| Auditor | Inspects scoped evidence/audits |
| Platform governance | Resolves ownership conflicts and shared-control gaps |

### 17.2. Findings Must Route to Current Owners

Do not route solely from potentially stale provider tags. Resolve logical resource IDs through the service catalog and team directory. When ownership is unknown or conflicted, route to governance/platform stewardship and flag an ownership issue.

### 17.3. Shared Controls

A control like cluster audit logging belongs to the platform team, while tenants need evidence for namespace/workload-specific controls. Never clone one platform-wide root failure into thousands of duplicate tenant findings; link the shared finding to affected subjects.

### 17.4. Never Let Teams Self-Mark PASS Without Evidence

Self-service remediation is encouraged, yet evaluation must rely on evidence contracts and independent authorities. Owners supply evidence or propose dispositions; evaluators decide per policy.

## 18. APIs and Data Contracts for the Evidence Registry

The evidence registry needs APIs for collectors to publish, evaluators to query, and users to view scoped results.

### 18.1. Publishing Evidence

~~~http
POST /v1/evidence HTTP/1.1
Authorization: Bearer <collector-identity>
Content-Type: application/json
Idempotency-Key: provider-db-91-encryption-20261201T0830

{
  "controlId": "db.encryption.required",
  "subjectRef": "resource/tnt-checkout/db-91",
  "source": "cloud-provider-api",
  "observedAt": "2026-12-01T08:30:00Z",
  "assertion": {
    "name": "encryptionEnabled",
    "value": true
  },
  "schemaVersion": "v1",
  "artifactRef": "evidence-store://ev-8821"
}
~~~

The registry must verify collector identity, source scope, subject binding, schema, idempotency, and artifact integrity. Never trust control/tenant/resource references if the collector lacks publish authority for them.

### 18.2. Evaluation Response

~~~json
{
  "evaluationId": "eval-710",
  "controlId": "db.encryption.required",
  "subjectRef": "resource/tnt-checkout/db-91",
  "outcome": "PASS",
  "evaluatedAt": "2026-12-01T08:31:00Z",
  "evidenceRefs": ["ev-8821"],
  "policyVersion": "org-controls@v17",
  "validUntil": "2026-12-01T08:36:00Z"
}
~~~

Illustrative response. Outcomes need decision reasons and evidence references; dashboards must show whether `validUntil` has expired.

### 18.3. Read/Export Authorization

- Tenants read only evidence/evaluations inside granted scopes.
- Auditors get dedicated read scopes and audit logging.
- Collectors publish only within authorized source/subject scopes.
- Evaluators read only required fields.
- Raw evidence may be more sensitive than summaries.
- Exports must log actor, filters, time range, and artifact references.

### 18.4. API Versioning

Evidence schemas and control schemas version independently. Collectors may publish v1 evidence while evaluators support v1/v2. Maintain compatibility matrices and deprecation windows; never alter field meanings without bumping versions.

## 19. Evidence Retention, Privacy, and Data Minimization

Evidence can hold resource IDs, IPs, vulnerabilities, IAM principals, network flows, or customer context. Retention requires clear purpose and access controls.

### 19.1. Retention by Evidence Type

- Config snapshots: retain per audit/operational requirements.
- Security scan reports: tied to releases, vulnerability lifecycles, and compliance.
- Runtime telemetry: per retention policies and sampling.
- Approval/audit events: per governance/legal retention.
- Backup/restore evidence: per data protection policy.
- Temporary debug artifacts: short TTLs with auto-cleanup.

Never apply a single blanket retention period across all evidence types.

### 19.2. Store References Instead of Copying Sensitive Data

When sources already maintain secure artifact stores, the evidence registry can store immutable references, digests, and access metadata. Viewers require permissions on the source artifact; references must never bypass source ACLs.

### 19.3. Redaction and Minimization

- Strip secrets/tokens prior to storage.
- Mask customer data unnecessary for controls.
- Avoid dumping raw command outputs.
- Retain only necessary assertions and metadata.
- Log accesses to sensitive evidence.
- Enforce legal-hold/deletion workflows per policy.

### 19.4. Never Delete Historical Evidence to Clean Dashboards

Expired retention may purge records under governed workflows while keeping retention/deletion audit events. Never delete `FAIL` evidence after remediation; keep history linked to fresh passing evaluations.

## 20. Dashboards: Displaying Compliance Alongside Freshness and Coverage

A dashboard showing only a compliance percentage misleads. Users need coverage, freshness, source health, and open findings.

### 20.1. Useful Dimensions

- Organization/product/team/service/environment.
- Control family and severity.
- Resource class/provider/region.
- Outcome and age.
- Evidence freshness.
- Source/collector health.
- Exception status/expiry.
- Finding owner and remediation SLA.
- Policy version/evaluation time.

### 20.2. Sample Display Table

| Resource | Control | Outcome | Evidence Age | Owner | Next Action |
| --- | --- | --- | --- | --- | --- |
| `checkout-prod-db` | Encryption | `PASS` | 2 minutes | `checkout-backend` | Monitor |
| `checkout-prod-db` | Backup restore | `STALE` | 35 days | `checkout-backend` | Run restore test |
| `fulfillment-api` | Runtime policy | `UNKNOWN` | Collector down 20m | `platform-runtime` | Restore collector |
| `analytics-bucket` | Public access | `FAIL` | 1 minute | `analytics-data` | Contain/review |

### 20.3. Show Coverage Explicitly

For example: 95% controls assessed, 90% `PASS`, 3% `FAIL`, 2% `UNKNOWN`, 5% `NOT_ASSESSED`. Never aggregate shifting denominators silently without explanation.

### 20.4. Drill-Down to Evidence

Every outcome should allow inspecting:
- Control definition/version.
- Evidence references.
- Source and `observedAt`.
- Collector status.
- Evaluation reason.
- Owner/remediation.
- Applicable exceptions.
- Audit history.

Never expose raw sensitive evidence to everyone merely because they can view dashboard summaries.

## 21. Security Threats in Evidence Pipelines

| Threat | Consequence | Control |
| --- | --- | --- |
| Forged evidence | Fake `PASS` | Authenticated collectors, signatures, source bindings |
| Replaying stale evidence | Old state reused | `observedAt`, nonces/versions, freshness |
| Wrong subject binding | Resource A's evidence applied to B | Immutable resource IDs, tenant bindings |
| Compromised collector | False evidence appears valid | Least privilege, workload identities, independent sources |
| Tampered artifacts | Broken chain of custody | Digests/signatures, immutable storage |
| Evaluator bug | Mass mis-evaluations | Versioning, tests, staged rollouts |
| Policy downgrade | Control silently weakened | Policy-change governance/audits |
| Cross-tenant reads | Leaked security details | Tenant-scoped authorization |
| Evidence deletion | Loss of auditability | Retention locks, access logs |
| Clock manipulation | Fake freshness | Trusted time sources, clock monitoring |
| Partial API responses | `PASS` with missing fields | Coverage checks, `UNKNOWN` |
| Duplicate/out-of-order events | State regression | Event versioning, idempotency, ordering rules |

### 21.1. Replay and Event Ordering

Every event should carry a source sequence/version or idempotency key where supported. Late events must never blindly overwrite fresher observed state. Because client timestamps can be spoofed, use source-authoritative sequences or trusted event metadata when available.

### 21.2. Independent Evidence

For critical controls, consider two independent sources: provider config APIs and runtime observations. Verify genuine independence — two sources sharing one underlying API or collector are not truly independent.

### 21.3. Evaluator Trust Boundaries

The policy evaluator turns evidence into compliance decisions. Protect its code, config, signing, rollouts, access, and audits; one rule bug affects thousands of resources.

## 22. Fail-Safe Behavior When Sources or Collectors Are Unavailable

No single fallback fits every control. Behavior depends on risk, last-known state, freshness, and requested action.

| Scenario | Suggested Behavior |
| --- | --- |
| Critical control lacks fresh evidence | `UNKNOWN`/`STALE`; block sensitive actions if policy mandates |
| Informational control collector fails | Keep last-known state with stale marker |
| Provider API outage | Never turn timeouts into `FAIL` or `PASS` |
| Registry identity unavailable | Block cross-tenant/destructive actions |
| Runtime telemetry gap | `UNKNOWN` noting coverage gap |
| Signed evidence check fails | Reject evidence; never use for `PASS` |
| Policy evaluator unavailable | Keep last fresh result; withhold new policy-gated actions |
| Audit store unavailable | Halt high-risk actions if auditing is mandatory |

### 22.1. Selective Fail-Closed

For data residency, public exposure, or destructive actions, unverifiable controls should block new mutations. For read-only dashboards, display last-known results with timestamps and stale warnings.

### 22.2. Last-Known-Good Is Not Current PASS

Retaining last-known-good helps operations, yet label it distinctly (e.g., `LAST_KNOWN_PASS_STALE`). Never let it read as live `PASS`.

### 22.3. Post-Outage Recovery

When sources recover:
- Reconcile the gap window.
- Collect fresh snapshots.
- Handle out-of-order events.
- Re-evaluate impacted controls.
- Update findings.
- Preserve outage and unknown-window records.
- Never erase traces of the evidence-gap interval.

## 23. Policy Changes and Historical Re-evaluation

Control definitions evolve alongside security and governance requirements. Distinguish evaluations made under older rules from evaluations under newer policies.

### 23.1. Version Tracking

Persist:
- Control ID/version.
- Policy bundle/version.
- Evaluator version.
- Evidence schema version.
- Evaluation timestamp.
- Subject/resource version.
- Decision rationale.

### 23.2. Re-evaluating Historical Evidence

Reuse older evidence only if:
- Evidence remains within freshness bounds.
- Subject bindings stay valid.
- Assertion semantics match.
- Required fields exist.
- Trust/signatures remain valid.
- Policy allows retrospective evaluation.

If a new control requires runtime evidence never previously collected, historical compliance cannot be inferred solely from old IaC plans.

### 23.3. Effective Dates

New policies may activate on a set date. Define:
- Do new resources enforce immediately or after migration?
- Do existing resources get a grace period?
- Which policy version governs in-flight operations?
- Do critical security updates enforce immediately?
- How is evidence history preserved under prior rules?

### 23.4. Never Rewrite Historical Decisions

Store new evaluations as new revisions/events. Never mutate old results to pretend resources always satisfied newer policies.

## 24. Compliance SLOs and Operational Metrics

| Metric | Meaning |
| --- | --- |
| Evidence coverage | Share of controls backed by valid evidence |
| Evidence freshness | Share of evidence within validity windows |
| Collection success rate | Collector fetch success ratio |
| Source availability | Upstream API/source health |
| Evaluation latency | Time from evidence arrival to decision |
| Drift detection latency | Time from change to opened finding |
| Remediation lead time | Time from finding to verified resolution |
| Unknown duration | Time controls spend in `UNKNOWN` |
| Stale evidence count | Evidence past freshness bounds |
| False positive/negative rate | Evaluator accuracy |
| Evidence integrity failures | Signature/digest/source verification failures |
| Reopened findings | Non-durable remediations |
| Exception expiry backlog | Expiring or overdue exceptions |
| Cross-tenant evidence incidents | Scope errors or data leaks |

### 24.1. Illustrative SLOs

- 99% of critical resources hold fresh evidence inside freshness windows.
- 95% of critical provider drift detected within 5 minutes where source events/APIs support it.
- 99% of evidence binds accurately to tenant/resource.
- 100% of critical-control `PASS` outcomes link evidence references and evaluator versions.
- 100% of stale/unknown critical controls surface visibly on dashboards.
- 95% of critical findings route to valid owners within 2 minutes.
- 100% of remediations close only after fresh evidence verification.

Reference targets; SLOs must respect real provider, event-delivery, collector, and risk limits. Never promise detection latency faster than source capabilities.

### 24.2. Measuring Evaluation Quality

Use sampling/manual reviews, test fixtures, and independent verification to catch false `PASS`/`FAIL`. Monitor evaluator upgrades and roll back if a version triggers anomalous fleet-wide flips.

### 24.3. Separate Platform SLOs from Tenant Remediation SLOs

The platform owns collectors, evaluators, routing, and evidence availability. Resource owners own remediation within scope. Split metrics so blame never lands on the wrong team.

## 25. Testing Evidence and Compliance Evaluators

### 25.1. Schema, Identity, and Provenance

1. Evidence missing subject/resource ID → rejected.
2. Evidence tenant mismatches resource registry → rejected.
3. Collector lacks source scope → rejected.
4. Unknown control/schema version → rejected or quarantined.
5. Invalid signature → evidence ignored.
6. `observedAt` older than freshness window → `STALE`.
7. Fresh `collectedAt` wrapping old `observedAt` → still `STALE`.
8. Duplicate event → idempotent.
9. Out-of-order event → never regresses fresher state.
10. Partial source response → `UNKNOWN`, never `PASS`.

### 25.2. Evaluation Semantics

11. Provider field false with valid evidence → `FAIL`.
12. Provider API timeout → `UNKNOWN`/`ERROR`.
13. Required assertion missing → `UNKNOWN`.
14. Not-applicable control backed by authoritative proof → `NOT_APPLICABLE`.
15. Client-supplied `NotApplicable` → rejected.
16. Active exception in valid scope → `EXCEPTION_ACTIVE`.
17. Exception expires → reopens evaluation/finding.
18. One failing sub-control in an AND bundle → aggregate cannot `PASS`.
19. Wrong-environment evidence → rejected.
20. Image digest evidence differs from running digest → `FAIL`/`UNKNOWN` per control.

### 25.3. Drift and Remediation

21. Compliant IaC desired state vs. broken provider observed state → finding.
22. Controller converging inside grace period → `PENDING` with deadline.
23. Grace period expires while observed still wrong → `FAIL`.
24. Remediation operation succeeds yet observed unchanged → finding stays open.
25. Manually edited provider tag → reconciliation flags drift.
26. Owner transfer → findings route to new owner after effective date.
27. Collector outage → `stale`/`unknown` and recovery scan.
28. Fresh passing evidence → finding resolves, history intact.

### 25.4. Security, Scale, and Retention

29. Cross-tenant user cannot read raw evidence.
30. Replaying old evidence does not extend freshness.
31. Tampered artifact triggers digest mismatch.
32. Evaluator policy downgrade cannot publish without approval.
33. Bulk scans stay within provider API budgets.
34. Retention expiry logs audit deletion events.
35. Raw secrets/customer data redacted prior to storage.
36. Evidence exports log actor, scope, and time range.

Tests must verify decisions, evidence references, state transitions, and provider side effects; asserting HTTP 200 alone is insufficient.

## 26. Real-World Scenario: Compliant IaC Yet Live Database Drifted

### 26.1. Context

Product `checkout` runs production PostgreSQL under controls requiring:
- Encryption at rest enabled.
- Approved key ring.
- Private networking.
- Scheduled backups.
- Restore test within 30 days.
- Valid owner team and cost center.

The IaC repository declares all of these. Pipelines succeeded and archived plan/apply logs. Dashboards initially showed `PASS`.

Later, an operator disables the private endpoint directly in the cloud console during troubleshooting. An event drops and periodic collection has not yet run. The dashboard keeps showing `PASS` from the stale snapshot.

### 26.2. Investigating Evidence

- IaC commit and plan digest remain compliant.
- Creation apply operation succeeded at launch.
- Provider observed state now exposes a public endpoint.
- Provider audit logs capture actor and edit timestamp.
- Runtime flow evidence confirms traffic from outside allowlisted networks.
- Last evaluation exceeded its freshness window.
- Service catalog confirms owner is `checkout-backend`.

### 26.3. Proper Assessment

The private-networking control flips to `FAIL` upon valid observed evidence. Controls lacking fresh evidence flip to `STALE`/`UNKNOWN` per semantics. Do not mark the whole service `PASS` just because IaC looks clean; nor mark encryption `FAIL` without positive evidence that encryption broke.

### 26.4. Remediation

1. Open a critical finding linking resource, control, and evidence.
2. Route to `checkout-backend` and the platform network owner.
3. Assess exposure, blast radius, and active connections.
4. Apply containment per runbook and approvals.
5. Restore private endpoint via controlled change.
6. Collect fresh provider config and runtime evidence.
7. Re-evaluate the private-networking control.
8. Close the finding only after fresh `PASS` evidence and full coverage.
9. Retain audit events for manual edit, finding, and remediation.
10. Add event-ingestion/reconciliation tests to prevent recurrence.

### 26.5. Lessons Learned

- Compliant IaC proves desired state only at a specific revision.
- Apply success does not guarantee current runtime posture.
- Event-driven detection needs periodic reconciliation as a safety net.
- Dashboards must expose evidence freshness.
- One failing control does not fail every control; each assertion needs dedicated evidence.
- Remediation success must be verified via observed state.

## 27. Design Exercise: Evidence Governance for a Multi-Team IDP

**Context:** Northstar Retail has tenants `checkout`, `fulfillment`, and `analytics`. The IDP manages Kubernetes, PostgreSQL, Kafka, object storage, and HTTP APIs. Controls span encryption, private networking, data residency, owner metadata, backups/restores, vulnerability baselines, audit logging, and runtime exposure.

### 27.1. Tasks

1. Design an evidence model covering control, subject, assertion, source, and evaluation.
2. Assign authority/provenance for each evidence source.
3. Define freshness windows by control risk.
4. Distinguish desired, applied, and observed states.
5. Define `PASS`/`FAIL`/`UNKNOWN`/`STALE`/`NOT_APPLICABLE`/`EXCEPTION_ACTIVE`.
6. Design event-driven and periodic evaluations.
7. Build evidence integrity, signature, and retention controls.
8. Design drift finding/remediation lifecycles.
9. Define behavior during provider/collector/evaluator outages.
10. Assign permissions across control owner, evidence owner, resource owner, and auditor.
11. Design publish/query/export APIs.
12. Set SLOs for coverage, freshness, detection, and remediation.
13. Write tests for replay, wrong subject, stale evidence, and false `PASS`.
14. Simulate compliant IaC paired with runtime drift.
15. Design multi-team reports without leaking raw cross-tenant evidence.

### 27.2. Solution Hints

- Evidence collectors only gather facts; evaluators decide control outcomes.
- Every evidence record binds to immutable resource ID, tenant, control version, source, and timestamps.
- Provider APIs/runtime evidence take precedence for actual state; IaC/CI prove intent/build context.
- `Unknown`/`stale` never masquerade as `PASS` or automatically flip to `FAIL`.
- Event triggers catch fast drift; periodic scans fill gaps.
- Findings close only after fresh evidence verification.
- Exceptions preserve raw observed assertions and display distinctly.
- Raw evidence access stays separate from dashboard summaries.
- Evaluator/policy versions and evidence artifacts remain audited.
- Critical controls demand independent evidence or pre-action rechecks.

## 28. Game Day: Collector Disconnects While Resource Changes Outside IaC

### 28.1. Hypothesis

"When an evidence collector disconnects while a resource changes outside IaC, the IDP stops holding `PASS` indefinitely, refuses to emit `FAIL` without data, and catches the drift once the collector recovers."

### 28.2. Preparation

- Staging resource with a test tenant.
- Control with easily inspected observed configuration.
- Evidence store, evaluator, event collector, and periodic scheduler running.
- Baseline snapshot, audit logs, and rollback plan ready.
- Provider call caps and stop conditions set.
- Zero `restricted`/customer data.

### 28.3. Steps

1. Collect baseline evidence and confirm `PASS`.
2. Disconnect the collector or inject timeouts on the test provider API endpoint.
3. Wait past the freshness window.
4. Confirm dashboard transitions to `STALE`/`UNKNOWN` showing last successful observation.
5. Modify a test configuration outside IaC.
6. Restore the collector and trigger periodic reconciliation.
7. Gather fresh observed state and verify subject bindings.
8. Confirm evaluator opens a `FAIL` finding if assertions fail.
9. Execute approved remediation.
10. Collect fresh post-remediation evidence.
11. Re-evaluate and close the finding only on `PASS`.
12. Reconcile audits, timestamps, policy version, and evidence digests.
13. Verify duplicate/out-of-order events never regress state.
14. Record action items on freshness, alerting, and source availability.

### 28.4. Pass Criteria

| What to Prove | Evidence |
| --- | --- |
| Freshness enforcement | Stale `PASS` transitions to `STALE`/`UNKNOWN` on schedule |
| No false `FAIL` | Source timeouts are not misread as `observed=false` |
| Drift detection | Post-recovery snapshot catches config edits |
| Subject binding | Evidence matches tenant/resource/environment |
| Evaluation traceability | Control/policy/evaluator versions and evidence refs |
| Safe remediation | Scoped, approved change with post-verification |
| Closure accuracy | Finding closes only after fresh `PASS` |
| History integrity | Prior evidence/evaluations un-overwritten |
| Event resilience | Duplicate/out-of-order events never regress state |
| Tenant privacy | Raw evidence never leaks across tenants |

## 29. Anti-Patterns to Avoid

### 29.1. Treating Passing IaC Plans as Runtime Compliance

Plans represent intent only. **Reconcile against provider/runtime observations.**

### 29.2. Relying on a Single Pre-Deployment Scan

Resources drift afterward. **Combine event-driven and periodic reconciliation.**

### 29.3. Interpreting Collector Timeouts as Control FAIL

Missing data does not prove false assertions. **Use `UNKNOWN`/`ERROR` and freshness.**

### 29.4. Letting Stale Evidence Hold PASS Indefinitely

Previously true states change. **Enforce per-control freshness windows.**

### 29.5. Closing Findings on Operation Success

Workflows can succeed while provider state lags or misses targets. **Read back and re-evaluate.**

### 29.6. Unbound Evidence Missing Subject Context

Staging snapshots get misapplied to production. **Bind immutable resource/tenant/environment IDs.**

### 29.7. Assuming a Hash Equals Trustworthy Evidence

Hashes do not verify source authenticity. **Verify signers, trust chains, and semantics.**

### 29.8. Hiding UNKNOWN Behind Aggregate Percentages

Dashboards stay green despite missing critical evidence. **Show coverage, freshness, and outcomes separately.**

### 29.9. Letting Exceptions Turn FAIL into Fake PASS

Observed state gets masked. **Keep `EXCEPTION_ACTIVE`/`RISK_ACCEPTED` explicit.**

### 29.10. One Collector Holding Cloud-Wide Admin Rights

Excessive blast radius. **Apply least privilege per account/resource/field.**

### 29.11. Event-Driven Only Without Periodic Scans

Events drop or delay. **Pair with periodic reconciliation.**

### 29.12. Last-Write-Wins Reconciliation

Delayed events overwrite newer snapshots. **Use source versions, ordering, and conflict handling.**

### 29.13. Unverified Auto-Remediation

Risks downtime or corrupting wrong resources. **Enforce preconditions, approvals, idempotency, and post-checks.**

### 29.14. Deleting FAIL Evidence After Fixing

Destroys audit trails. **Retain history linked to fresh evaluations.**

## 30. Evidence and Compliance Review Checklist

1. Does every control have an owner, scope, severity, and version?
2. Are assertions semantically clear and testable?
3. Do evidence sources carry authority and documented limitations?
4. Does evidence bind accurately to tenant/resource/environment/provider account?
5. Are `observedAt` and `collectedAt` kept separate?
6. Do freshness windows reflect control risk?
7. Are missing, stale, and partial evidence clearly distinguished?
8. Are desired, applied, and observed states separated?
9. Does `PASS` require full assertion coverage?
10. Does `FAIL` require valid positive evidence?
11. Do `UNKNOWN`/`ERROR` states have owners and recovery paths?
12. Does `NOT_APPLICABLE` require authoritative proof?
13. Are exceptions and risk acceptances displayed explicitly?
14. Does evidence include provenance and schema versions?
15. Are digests, signatures, and trust chains verified?
16. Do collectors operate under least privilege and rate limits?
17. Are event-driven checks backed by periodic reconciliation?
18. Are duplicate and out-of-order events handled deterministically?
19. Do findings route to current authoritative owners?
20. Does remediation enforce preconditions, approvals, and rollbacks?
21. Do findings close only after fresh evidence verification?
22. Do retention and privacy policies govern evidence storage?
23. Do dashboards surface coverage, freshness, and source health?
24. Are tenant evidence reads and exports authorized?
25. Are policy and evaluator versions audited?
26. Do provider/collector outages trigger fail-safe behavior?
27. Do SLOs separate platform availability from tenant remediation?
28. Do tests cover replay, wrong subjects, stale data, and false `PASS`?
29. Have game days verified drift detection and recovery?
30. Are historical evidence and evaluations protected from rewriting?

## 31. Summary

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, reconciling compliance evidence with actual state is essential for policies to remain meaningful post-provisioning. **Policies state what must hold; desired state specifies target config; applied state logs operations; observed state reflects live systems; evidence proves assertions at specific timestamps; evaluators issue control outcomes.**

A trustworthy pipeline runs: **define control/evidence contracts → bind subjects and authorities → collect evidence with provenance → verify integrity and freshness → reconcile desired/applied/observed → evaluate `PASS`/`FAIL`/`UNKNOWN`/`STALE` → open findings → execute controlled remediation → collect fresh evidence → re-evaluate and preserve audit history**. Event-driven checks accelerate detection, periodic reconciliation closes gaps, and dashboards must expose coverage and freshness so consumers understand conclusion boundaries.

The goal is proving compliance through traceable, resource-bound, time-accurate, semantically sound data. When a control lacks sufficient evidence, the IDP must clearly state what is unknown; when drift appears, it must route to owners and verify post-remediation. Doing so lets multiple teams self-serve on shared infrastructure while preserving confidence in policies, audits, and operational state.
