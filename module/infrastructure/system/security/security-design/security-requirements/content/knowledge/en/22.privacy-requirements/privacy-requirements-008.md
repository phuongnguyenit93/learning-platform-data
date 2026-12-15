# Purpose tracking

## 1. Objective and Scope

Purpose tracking is the capability to bind a data-processing activity to an explicitly defined purpose, permitting conditions, data sources, executing principals, and observable outcomes. The system must answer: **what data was used, for what purpose, through which steps, under which decision, and where did it go?**

In the **Privacy requirement** chapter of the `SECURITY_SECURITY_DESIGN_SECURITY_REQUIREMENTS` module, this lesson translates that capability into concrete, measurable, and verifiable security requirements. Coverage includes:

- Modeling purposes, usage grants, execution contexts, and tracking events.
- Linking APIs, background tasks, derived data, exports, and recipients.
- Connecting tracking to authorization checks, revocation, logging, and recovery.
- Reconciling evidence to detect missing-purpose activities or scope mismatches.
- Identifying limits of application self-reported labels, traces, and records.

The IDs, schemas, and time thresholds below represent **an illustrative design for a hypothetical platform**. Lawful processing bases and applicable obligations must be determined independently by the organization; not every activity uses consent as its permitting condition.

## 2. What Must Purpose Tracking Prove?

### 2.1. Three Information Layers to Distinguish

| Layer | Question | Example |
| --- | --- | --- |
| Declared and approved purpose | What outcome does the system intend to achieve with the data? | Send suspicious-login alerts to account owners |
| Current processing authorization | Are the principal, data, and operation currently permitted? | Worker holds right identity; event belongs to account; grant unrevoked |
| Observable activity | Which operation actually started, completed, or sent data externally? | Delivery gateway forwarded alert template to corresponding recipient |

A log line reading `purpose=SECURITY` records only a claim. It does not prove the scope was approved, authorization remains valid, or actual behavior complied.

Conversely, seeing a successful send command does not explain why the data was permitted to be sent. Purpose tracking must connect these layers using identifiers and evidence, while designating which source is authoritative for each fact.

### 2.2. Relationship to Other Controls

| Capability | Role |
| --- | --- |
| Purpose limitation | Sets boundaries and prevents out-of-purpose usage |
| Purpose tracking | Traces and reconciles purposes against every in-scope activity |
| Authorization | Decides what a principal may do with data in current context |
| Data lineage | Describes sources and transformations producing data or outputs |
| Audit | Retains evidence of decisions, activities, and changes for inspection |
| Distributed tracing | Links technical steps of distributed requests or jobs |

These capabilities support rather than replace one another. A complete trace does not grant authorization; accurate lineage does not permit a new purpose; an `ALLOW` decision does not prove execution completed.

### 2.3. Tracking Is Not Guessing Human Intent

Systems cannot read minds. A staff member might pick the right label yet misuse data after downloading it.

Design must bind what is observable and controllable: server-side workflows, operations, data fields, templates, resources, recipients, export paths, and download permissions. Evidence exposes deviations within that scope; never claim to prove all downstream usage outside system boundaries.

## 3. End-to-End Scenario: Multi-Tenant Learning Platform

The platform serves multiple organizations; each organization is a `tenant`. It stores account data, learning progress, and support tickets.

| Purpose Code | Business Outcome | Corresponding Workflow | Core Boundary |
| --- | --- | --- | --- |
| `ACCOUNT_SECURITY_ALERT` | Warn account owner of suspicious events | `suspicious-login-alert` | Send only security templates for accounts with valid events |
| `SUPPORT_CASE_RESOLUTION` | Resolve assigned support tickets | `assigned-case-resolution` | Only data needed for tickets within permitted tenant |
| `COURSE_COMPLETION_REPORT` | Weekly completion reporting per course | `weekly-course-report` | Scope and outputs follow approved reporting profile |
| `OPTIONAL_COURSE_RECOMMENDATION` | Recommend courses to the learner themselves | `learner-recommendation` | Requires active choice condition per example design |

An email address may serve security alerts and support under different conditions. Valid use for alerts does not authorize marketing use. Likewise, a reporting pipeline reading progress does not default to reading support ticket contents.

Teams must answer operational questions:

- Which dataset and version produced a given report file?
- Which job used data after permissions changed?
- Does a request claiming support purpose truly correspond to an assigned ticket?
- Are there export paths bypassing evidence-recording gates?
- When a purpose is suspended, which workflows and outputs are affected?

## 4. Information Model Linking Purposes and Processing

### 4.1. Separating Concepts

DPV distinguishes purposes, data, processing operations, and related bases instead of lumping them under one generic tag. This lesson references that separation; the DPV Primer is a Community Group Report rather than a W3C Standard and does not require systems to adopt RDF or DPV. [DPV Primer, Section 3.1](https://www.w3.org/community/reports/dpvcg/CG-FINAL-primer-20240801/#structure-of-dpv).

The illustrative model uses these record types:

| Record Type | Contents | What Must Not Be Inferred from It |
| --- | --- | --- |
| `PurposeDefinition` | ID, version, outcome, owner, scope, approval | Having a definition does not mean every service may use it |
| `WorkflowBinding` | Binds workflow, identity, and operations to a purpose | Generic roles do not grant all workflow operations |
| `DataUseGrant` | Data scope, recipients, conditions, permitting revision | Old grants do not prove current authorization |
| `ProcessingActivity` | One logical processing run with effective purpose and context | Creating an activity does not prove data was read or sent |
| `ActivityAttempt` | One execution or retry of an activity | Retries must never expand scope |
| `DatasetVersion` | Source version, partitions, schema, constraints | A dataset-level tag does not cover every row if conditions vary |
| `DerivationLink` | Sources, transformations, output version | Derived outputs do not gain rights for new purposes |
| `ProcessingEvent` | Decision, start, outcome, transfer, or failure | One self-reported event is not absolute independent proof |
| `TransferRecord` | Transfer scope, recipient, decision, observed outcome | Recipient receipt does not prove all future uses match purpose |

In the example, each logical processing step has **one effective purpose**. If a business event triggers both alerts and reporting, the system spawns two distinct activities with separate conditions and evidence. Never attach a list of all purposes to one activity and allow execution whenever just one is valid.

### 4.2. Identifiers Must Be Stable and Scoped

Identifiers should be opaque references free of emails, tokens, or business content:

```text
purpose_id + purpose_version
workflow_id + workflow_version
tenant_ref
activity_id
attempt_id
event_id
decision_id
grant_ref + grant_revision
source_manifest_ref
artifact_ref + artifact_version
transfer_ref
```

`activity_id` stays constant for the logical job; each retry spawns a new `attempt_id`. `event_id` identifies one event to deduplicate forwarding retries. Never reuse one ID across all events of an activity because doing so obscures distinct steps.

Reference IDs can still relate to individuals when joined with other stores. Tracking metadata itself needs access controls, retention limits, and its own defined purpose.

## 5. Purpose Catalog and Version History

### 5.1. Purposes Must Be Specific and Governed

Records need business outcome, permitted data and operations, recipients, preconditions, out-of-scope exclusions, approver, effective timestamp, and status.

```yaml
purpose_id: COURSE_COMPLETION_REPORT
version: 3
state: ACTIVE
owner: learning-reporting-team
approval_ref: APR-REPORT-042
outcome: Report completion rates by course and week within tenant
allowed_workflows:
  - weekly-course-report-v2
allowed_sources:
  - learning-progress
allowed_operations:
  - read_approved_progress_projection
  - produce_approved_completion_report
allowed_fields:
  - tenant_ref
  - course_ref
  - completion_week
  - completion_state
recipient_rule: assigned_reporting_role_in_same_tenant
forbidden_sources:
  - support_case_content
  - account_contact_directory
```

This is an illustrative structure, not a standard schema or runnable config. Rules require matching verification logic and enforcement points.

### 5.2. Never Rewrite the Past by Renaming

Statuses can follow a lifecycle chain:

```text
DRAFT -> APPROVED -> ACTIVE -> SUSPENDED or RETIRED
```

This is the catalog lifecycle in the example. Runtime uses only versions accepted by current policy.

When changing scope, create a new version and link its approval record. Past events continue referencing the old version. Never mutate old descriptions to make past activities appear newly authorized.

Distinguish between:

- **Historical lookup:** viewing definitions and conditions at the time of an old decision.
- **Permitting new processing:** checking current status and conditions.
- **Change evaluation:** determining whether workflows and datasets must migrate versions or stop.

Retaining old versions for audits does not allow runtime to keep executing under them. Nor may new purposes be retroactively attached to old data to bypass usage evaluations.

## 6. From Risks to Tracking Requirements

| Risk | Scenario | Consequence | Control Direction |
| --- | --- | --- | --- |
| R-01 | Client self-declares privileged purpose | Pretty logs with spoofed authorization | Bind to server-side workflows and identities |
| R-02 | Downstream service mutates purpose or tenant | Blurs boundary between two activities | Verify source, audience, and scope at each hop |
| R-03 | Job uses creation-time grant despite revocation | Processing outside current conditions | Re-check at execution point |
| R-04 | Metadata lost during ETL or export | Unknown permitted uses for outputs | Manifests, lineage, and release gates |
| R-05 | Over-broad dataset label hides ineligible rows | Whole batch treated as valid | Track at granularity matching actual conditions |
| R-06 | Audit written after side effect and process crashes | No evidence for occurred action | Persist durably prior to protected step and reconcile outcomes |
| R-07 | Only sampled traces retained | Critical activities lack records | Mandatory auditing isolated from trace sampling policies |
| R-08 | Purpose definitions edited in place | History loses explainability | Immutable versions and change history |
| R-09 | Logs store emails, ticket text, or granular behavior | Purpose tracking creates new privacy risk | Minimal metadata and restricted query permissions |
| R-10 | Counting app logs to claim no bypass paths | Misses direct exports or unregistered services | Reconcile data gates and independent observers |
| R-11 | Recipient strips metadata or reuses out of scope | Tracking lost post-transfer | Contracts, configs, and bounded transfer evidence |
| R-12 | Old backup restores stale grants and history | Old permissions resume operating | Lock recovery and reconcile authoritative current sources |

Not every risk is solved by adding log fields. For example, R-01 requires trustworthy authorization decisions, while R-10 requires read/export gate enforcement so activities cannot bypass tracking.

## 7. Propagating Purpose Context Across Service Boundaries

### 7.1. Where Is Authoritative Context Created?

At ingress, the system authenticates the principal and verifies the workflow. The effective purpose derives from approved workflow bindings. Client parameters are proposals needing verification.

Minimal context may include:

```json
{
  "context_id": "ctx-example-081",
  "issuer": "processing-context-service",
  "audience": "report-worker",
  "tenant_ref": "tenant-example",
  "workflow_id": "weekly-course-report-v2",
  "purpose_id": "COURSE_COMPLETION_REPORT",
  "purpose_version": 3,
  "activity_id": "act-example-204",
  "parent_activity_id": "act-example-190",
  "source_manifest_ref": "manifest-example-v7",
  "operation_scope": "produce_approved_completion_report",
  "grant_ref": "grant-example-025",
  "grant_revision_at_issue": 18,
  "expires_at": "2026-01-01T00:05:00Z"
}
```

`grant_revision_at_issue` supports tracing issuance state rather than replacing live grant checks during processing. Unexpired context may still become unauthorized.

Designs can protect context via server-side references or integrity-verified envelopes. If signed, specify trusted issuers, audiences, expirations, scopes, and verification rules. A valid signature proves only who created the envelope; the issuer must still hold authority to mint that context.

### 7.2. Verification at Downstream Hops

Recipients must:

1. Authenticate the calling workload or message source.
2. Verify context issuer, audience, expiration, and scope.
3. Cross-check tenant, workflow, source manifest, and operation.
4. Verify the purpose version is accepted by current runtime.
5. Read current grant conditions from the authoritative source.
6. Permit only in-scope work; spawn child activities if purpose changes.
7. Record decisions and outcomes per evidence contract.

If payload mismatches the referenced resource or version, never trust outer labels alone. Bind payload to manifest, resource version, or defined integrity checks.

Never let a service arbitrarily append purposes and treat it as a valid extension. Switching purposes requires a separate workflow, conditions, and record.

### 7.3. Trace Context and Baggage

OpenTelemetry baggage propagates metadata across services yet lacks built-in integrity checks proving values originated from a trusted party. Baggage can also leak to third parties via instrumentation. [OpenTelemetry: Baggage security considerations](https://opentelemetry.io/docs/concepts/signals/baggage/#baggage-security-considerations).

Therefore, the example design uses traces for diagnostic correlation while relying on separately verified context for authorization. Never put tokens, emails, or sensitive details in baggage. Export internal metadata externally only per allowlist; never treat client-supplied `trace_id` as an authoritative decision ID.

## 8. Tracking Events: Separating Decisions, Execution, and Outcomes

### 8.1. Events Have Distinct Meanings

| Event Type | What Is Asserted | What Is Not Asserted |
| --- | --- | --- |
| `AUTHORIZATION_DECIDED` | Allow or deny decision made for specific scope | Operation started |
| `OPERATION_STARTED` | Worker began an execution attempt | Operation completed |
| `OPERATION_SUCCEEDED` | Event emitter reports work part succeeded | Data reached all recipients |
| `OPERATION_FAILED` | Known failure of a step | Guaranteed zero side effects occurred |
| `OUTPUT_RELEASE_AUTHORIZED` | Gate authorized release per scope and decision boundary | Transmission succeeded or recipient processed |
| `TRANSFER_OBSERVED` | Transfer observed through monitored gateway | Subsequent usage complies with purpose |
| `DELIVERY_ACKNOWLEDGED` | Contracted receipt acknowledgment from recipient | Full data lifecycle at recipient finished |

When outcomes are unknown, use `UNKNOWN` or `PENDING_RECONCILIATION` per business model. Never turn timeouts into "unsent" when the recipient may have accepted the command.

### 8.2. Example Decision Event

```json
{
  "event_id": "evt-example-918",
  "event_type": "AUTHORIZATION_DECIDED",
  "producer_id": "report-policy-gateway",
  "activity_id": "act-example-204",
  "attempt_id": "attempt-example-002",
  "decision_id": "dec-example-610",
  "tenant_ref": "tenant-example",
  "principal_ref": "workload-report-worker",
  "purpose_id": "COURSE_COMPLETION_REPORT",
  "purpose_version": 3,
  "policy_revision": 24,
  "grant_ref": "grant-example-025",
  "grant_revision": 19,
  "source_manifest_ref": "manifest-example-v7",
  "operation": "read_approved_progress_projection",
  "decision": "DENY",
  "reason_code": "PROCESSING_GRANT_REVOKED",
  "occurred_at": "2026-01-01T00:00:00Z",
  "received_at": "2026-01-01T00:00:01Z"
}
```

Illustrative data excludes progress payloads. Two timestamps reveal propagation delay, while revocation ordering must rely on revisions and acceptance gates at the authoritative source rather than comparing clocks across machines.

### 8.3. Durable Persistence and Reconciliation

At protected boundaries, durably persist required decisions or intent before permitting corresponding operations. Execution results are recorded separately and reconciled against independent observations.

Transactional outboxes work well where applicable. Yet database outboxes do not provide atomic transactions across external APIs. Systems must handle crashed processes, lost responses, and externally accepted commands.

Across retries, `activity_id` preserves job linkage, `attempt_id` distinguishes attempts, and `event_id` deduplicates events. If operations require idempotency, keys need explicit scope and semantics; never assume event deduplication makes retries safe automatically.

## 9. Tracking Sources, Batches, and Derived Data

### 9.1. Provenance and Transformations

PROV models provenance using entity, activity, and agent; outputs link back to generating activities and input sources. This lesson adopts that mindset without mandating full PROV implementation. [W3C PROV Model Primer](https://www.w3.org/TR/prov-primer/).

Self-constructed reporting example:

```text
dataset progress-v7
    -> activity act-204, purpose COURSE_COMPLETION_REPORT v3
    -> artifact completion-report-v2
    -> transfer transfer-046 to assigned-reporting-role
```

A `DerivationLink` should record source version, partition or manifest, transformation, code/schema version, activity, output purpose, and applied policy.

Lineage does not require logging every source value. Choose reference granularity sufficient to identify inputs and impact when permissions change.

### 9.2. Tracking at the Right Granularity

A batch may hold learners with differing usage conditions. A file header saying `purpose=RECOMMENDATION` does not prove every row qualifies.

Split batches into cohorts sharing conditions with verifiable member manifests. When a subject withdraws a choice, identify impacted data slices, artifacts, and jobs.

If conditions vary per row while lineage is tracked only at whole-table level, tracking lacks sufficient granularity. Conversely, avoid logging full behavioral history just for tracking: minimize metadata and restrict lookup access.

### 9.3. Combining Multiple Sources and Purposes

Never take the union of purposes across sources A and B and treat all as valid for the output. Output processing must be permitted across all input sources, obey combination constraints, and hold appropriate approval.

Aggregates, hashes, or embeddings still require evaluating sources, permissions, and linkability. Applying a transformation neither erases tracking duties nor creates a basis for new purposes.

### 9.4. Caches, Exports, and Downloads

Cache entries need context or references sufficient to verify resource, version, and scope; cache hits still pass live authorization checks. Export files need artifact references and transfer records at release gates.

Metadata can detach from files post-download. Gate controls and recipient conditions matter far more than embedding a label in a filename. Never treat strippable labels as sufficient enforcement.

## 10. Acceptable Purpose Tracking Requirement Set

Illustrative design thresholds: contexts issued for at most 5 minutes; registered flows reconciled every 15 minutes; alerts within 5 minutes of detecting discrepancies; audits retained 90 days per approved scope. Context TTL is never a grace period to keep processing post-revocation.

| ID | Requirement | Key Acceptance Criteria |
| --- | --- | --- |
| PT-01 | Every runtime purpose has an ID, version, owner, scope, and approval; audit-referenced versions must never be edited in place | Unapproved purposes stay inactive; historical records remain explainable after changes |
| PT-02 | Every activity derives one effective purpose from an approved server-side workflow | Client headers or bodies cannot switch purposes; missing or indeterminate purposes block the activity |
| PT-03 | Every hop verifies source identity, context, audience, 5-minute max TTL, and tenant/resource/operation scope | Spoofed, expired, misdirected, cross-tenant, or payload-mismatched contexts rejected prior to processing |
| PT-04 | Processing rights are checked against current state at each protected operation; context and past decisions grant no new rights | Revocation prior to acceptance boundary blocks new work despite unexpired context |
| PT-05 | In-scope APIs, queues, workers, and retries preserve activity, purpose, source manifest, and parent links where present | Missing or conflicting metadata halts work; retries generate new attempts without widening scope |
| PT-06 | Decisions at mandatory-tracking reads/exports persist durably before allowing; audits do not depend on trace sampling | Disabling trace sampling or exporters loses zero decision records; audit store failures never open unlogged allow paths |
| PT-07 | Execution and transfer outcomes record separately from decisions, activities, attempts, and transfers; unverified outcomes are marked accurately | Timeouts never log definitively unsent; reconciliation catches side effects lacking outcomes or linked decisions |
| PT-08 | Datasets, batches, and artifacts retain lineage granular enough to pinpoint impacted sources and conditions | Mixed-condition batches never pass under one label; impacted artifacts trace back to specific manifests |
| PT-09 | When purposes suspend, grants revoke, or conditions change, block new work at decision gates and evaluate pending jobs/outputs | Queues, retries, caches, and exports stop continuing under old revisions; historical records stay retained per policy |
| PT-10 | Registered flows reconcile against data-gate observers every 15 minutes; gaps alert within 5 minutes of detection | Unlinked transfers or activities raise owned gaps; coverage never claims 100% from app logs alone |
| PT-11 | Audits store minimal metadata excluding tokens, emails, or raw payloads; read access is restricted and audits expire after 90 days per policy | Sample events lack forbidden data; timely disposal; referenced historical definitions remain until references expire |
| PT-12 | Changes to purposes, fields, sources, workflows, or recipients are reviewed and versioned prior to applying | New purposes never retroactively legitimize old data; unapproved changes remain unusable at runtime |
| PT-13 | External transfers record transfer reference, recipient, artifact/scope, decision, and contracted confirmation status | Blocked if conditions unmet; receipt confirmation never claims downstream uses are proven |
| PT-14 | Recovery locks flows until catalogs, grants, active choices, and referenced history reconcile with authoritative sources | Old snapshots never revive grants; forwarded events deduplicate without dropping distinct attempts |
| PT-15 | Only designated workloads create or modify authoritative objects; metadata admin, lookup, and deletion require separate permissions and evidence | Services cannot self-grant, alter history, or read cross-tenant metadata using routine business privileges |

PT-06 involves availability trade-offs. If using local durable audit buffers, specify access controls, capacity, forwarding, and full-buffer behavior. In-memory writes alone fail. When denials fail to log, still deny and report via independent telemetry; audit failures never convert denials to allows.

PT-10 allows a discrepancy to be spotted at the next scheduled reconciliation. Thus, alerting within 5 minutes of detection does not mean every incident is detected within 5 minutes of occurrence. Time targets must clearly state start clocks.

## 11. Architecture and Execution Pseudocode

### 11.1. Core Responsibilities

```mermaid
flowchart TD
    A[Request or job] --> B[Authenticate identity and workflow]
    B --> C[Create or verify context]
    R[Versioned catalog] --> D[Decide current purpose and permissions]
    G[Authoritative grants and conditions] --> D
    C --> D
    D --> E{Permitted?}
    E -->|No| F[Block and log decision]
    E -->|Yes| H[Persist decision durably]
    H --> I[Read and process in scope]
    I --> J[Artifact and lineage]
    J --> K[Release gate re-checks]
    K --> L[Controlled transfer]
    H --> M[Evidence store]
    I --> M
    J --> M
    L --> N[Transfer-gate log]
    M --> O[Reconciliation]
    N --> O
    O --> P[Alerts and gap handling]
```

The diagram depicts responsibilities rather than mandating a separate service per box. Database, storage, and network ACLs must prevent apps from taking arbitrary bypass paths around gates.

### 11.2. Pseudocode for a Processing Step

```text
executeStep(envelope, workloadIdentity):
    require authenticate(workloadIdentity)
    context = verifyTrustedEnvelope(envelope, workloadIdentity)
    require context.audience matches this worker

    binding = loadApprovedWorkflowBinding(workloadIdentity, context.workflow)
    purpose = loadRuntimeAcceptedPurpose(context.purposeId, context.version)
    grant = loadAuthoritativeCurrentGrant(context.grantRef)
    manifest = loadAndValidateSourceManifest(context.sourceManifestRef)

    decision = evaluate(
        binding, purpose, grant,
        context.tenant, context.operation,
        manifest.resources, manifest.fields, expectedRecipient
    )

    persistDecisionDurably(decision, context)
    deny if decision is not allowed

    attempt = startNewAttempt(context.activityId)
    recordStarted(attempt, decision)

    result = executeWithinApprovedScope(decision, manifest)

    if result creates artifact:
        registerArtifactAndDerivationBeforeRelease(result, context, decision)

    recordKnownOutcomeOrMarkPendingReconciliation(attempt, result)
    return result reference
```

Functions represent contracts to implement, not ready-made APIs. If persisting the decision fails, the allowed branch never runs. Before releasing outputs, release gates re-evaluate conditions and store evidence per PT-04, PT-06, and PT-13.

If both execution and outcome recording fail, preserve unknown status and reconcile. Never let catch blocks swallow traces or emit default success events.

### 11.3. Effective Timing of Revocations

Revocation decisions and operation acceptance gates must define deterministic ordering. Designs can use revisions and gate coordination to stop accepting new work under revoked revisions.

Never compare `occurred_at` across machines alone because clocks skew. Activities validly accepted prior to revocation need separate state plus stop/cancel rules for remaining steps.

Evidence must distinguish pre-revocation accepted work from post-revocation usage of stale rights. If sync lag is tolerated, specify bounds and residual risk explicitly.

## 12. Reconciling and Querying Evidence

### 12.1. Start from Questions to Answer

| Question | Records to Join |
| --- | --- |
| Who used source X for purpose Y? | Source manifest, activity, principal, purpose, and decision |
| Where did this artifact come from? | Artifact version, derivation, source version, and activity |
| What is impacted when a grant changes? | Grant revision, cohort/member manifest, active jobs, and artifacts |
| To whom was data transferred? | Transfer record, recipient, scope, decision, and observed status |
| Are there un-evidenced export paths? | Data-gate logs reconciled against decision store and lineage |
| Why was a past operation allowed? | Purpose version, policy, grant, and conditions at decision time |

Do not query solely by `trace_id`. Jobs spanning multiple requests, retries, or batches need activity and artifact chains independent of technical trace topologies.

### 12.2. Example Query Detecting Transfers Lacking Decisions

The SQL illustrates against a hypothetical data model:

```sql
SELECT
    t.transfer_ref,
    t.tenant_ref,
    t.recipient_ref,
    t.observed_at
FROM observed_transfer t
WHERE t.tenant_ref = :authorized_tenant_ref
  AND t.observed_at < :reconciliation_cutoff
  AND NOT EXISTS (
      SELECT 1
      FROM processing_event e
      WHERE e.tenant_ref = t.tenant_ref
        AND e.transfer_ref = t.transfer_ref
        AND e.decision_id = t.decision_id
        AND e.event_type = 'OUTPUT_RELEASE_AUTHORIZED'
        AND e.decision = 'ALLOW'
  );
```

`observed_transfer` comes from the controlled transfer gate; `processing_event` is the evidence store. Cutoffs must account for contracted event propagation lag to avoid flagging in-transit events as missing. Gaps still require classification: dropped events, scope mismatches, reconciliation bugs, or bypass paths.

This query catches only missing links in the model—it does not verify all fields, permissions, timing, or payloads. Add scope and version checks. If one untrusted component writes both sources, evidence independence is weakened.

### 12.3. Coverage Must Not Use Self-Validating Denominators

If a system has 100 logs and all 100 carry a `purpose` tag, that proves only those logs have the field. You cannot infer all data activities are tracked.

Denominators must derive from identified flow inventories, permission configs, access/export gates, and independent observers within control scope. Unregistered flows must count as gaps to investigate rather than being excluded to flatter metrics.

## 13. Requirement Traceability and Acceptance

### 13.1. Risk — Enforcement Point — Evidence Matrix

| Requirement | Primary Risks | Enforcement Point | Evidence |
| --- | --- | --- | --- |
| PT-01 | R-08 | Catalog and admin permissions | Versions, history, and approvals |
| PT-02 | R-01 | APIs, workflow bindings | Spoofed purposes cannot alter authorization |
| PT-03 | R-01, R-02 | Ingress gate and verifiers | Wrong issuer, audience, tenant, expiry, and payload checks |
| PT-04 | R-03 | Grant store and PEP | Revocation tested against unexpired context |
| PT-05 | R-02, R-04 | Queues, workers, retries | Activity/attempt chains and missing-metadata rejections |
| PT-06 | R-06, R-07 | Durable audit store, read/export gates | Audit fault injection, sampling off, process crashes |
| PT-07 | R-06 | Workers, transfer gates | Unknown statuses and reconciliation against observers |
| PT-08 | R-04, R-05 | Manifests and lineage registry | Lineage traceback and cohort/row impact queries |
| PT-09 | R-03, R-12 | Acceptance gates, workers, exports | Queue/retry halts, revision verification |
| PT-10 | R-10 | Reconciler and gate logs | Decision-less transfers, schedule runs, alerts |
| PT-11 | R-09 | Audit schema, read ACLs, disposal schedules | Zero forbidden data; timely expiry checks |
| PT-12 | R-08, R-11 | Change process | New purposes never retroactively legitimize old data |
| PT-13 | R-04, R-11 | Release gates, adapters | Transfer references, scope, bounded acknowledgments |
| PT-14 | R-12 | Recovery runbooks | Old snapshots, replayed events, live permissions |
| PT-15 | R-01, R-08, R-09 | Identity, admin and lookup ACLs | Denies self-grants, history edits, cross-tenant reads |

### 13.2. Key Acceptance Test Cases

| Case | Condition and Action | Expected Outcome |
| --- | --- | --- |
| AT-01 | Reporting flow matches workflow, tenant, scope, and grant | Traceable from decision to activity, source, artifact, and transfer |
| AT-02 | Client attaches support purpose to export API | Blocked or enforces server purpose; client tag grants no access |
| AT-03 | Service alters purpose, audience, or tenant on envelope | Rejected prior to processing |
| AT-04 | Validly signed context whose issuer lacks authority for scope | Rejected per binding and policy |
| AT-05 | Context exceeds 5 minutes or payload mismatches manifest | Not executed; appropriate reason logged |
| AT-06 | Revoke grant while context remains unexpired | No new work accepted under old revision |
| AT-07 | Message lacks purpose or source manifest | Does not fall back to broader default purpose |
| AT-08 | Retry post-error and duplicate delivery of same event | Retry spawns new attempt; duplicate event neither duplicates evidence nor loses real attempts |
| AT-09 | Batch contains one ineligible cohort | Invalid portion blocked; whole-batch tag cannot wave it through |
| AT-10 | ETL or export drops lineage | Artifact lacking mandatory metadata is withheld from release |
| AT-11 | Disable trace sampling or telemetry exporter | Mandatory audits remain complete within design scope |
| AT-12 | Audit store or durable buffer fails to write | Protected operations do not run without evidence; failure observed independently |
| AT-13 | Recipient may have accepted command before response timed out | Unknown status reconciled; never assumes zero side effects |
| AT-14 | Process crashes after transfer and before app outcome write | Gate and reconciler detect and backfill outcome with clear source and timestamp |
| AT-15 | Attempt to edit old definition or use unapproved purpose | Blocked; history remains unrewritten |
| AT-16 | Inject test transfer lacking decision link | Scheduled reconciliation catches it; alerts within 5 minutes of detection |
| AT-17 | Client baggage carries privileged purpose and sensitive data | Ignored for authorization; forbidden metadata blocked from egress |
| AT-18 | Audit user queries another tenant or service self-grants | Denied with administrative access evidence |
| AT-19 | Restore pre-revocation snapshot and replay events | Flows locked until reconciled; grants stay dead and events un-double-counted |
| AT-20 | Advance past 90-day audit retention mark | Expiry handled per policy; no raw payloads kept and no referenced definitions lost |

Tests must observe actual side effects across databases, artifacts, queues, and transfer gates. An API returning an error does not prove zero data escaped. Use synthetic data and test recipients for safe evidence.

## 14. Operations, Metadata Protection, and Recovery

### 14.1. Appropriate Metrics

| Metric | Interpretation |
| --- | --- |
| Flows with bindings and checkpoints / total identified flows | In-scope design coverage; supplement with new-flow discovery |
| Observed activities linked to valid decisions / total gate activities | Evidence coverage; check scope and timing too |
| Artifacts with verifiable lineage / total released artifacts | Output provenance traceability |
| Gap count by type and age | Distinguishes late events, missing decisions, mismatches, and bypasses |
| Interval between successful reconciliations | Compared to 15-minute target; reconciler failures must also alert |
| Time from detection to alert | Compared to 5 minutes; does not substitute for detection latency |
| New activities using revoked revisions | Must be 0 at specified decision boundaries |

Never use `activity_id`, learner IDs, or transfer references as unbounded metric labels. They create high cardinality and leak sensitive metadata into monitoring systems. Granular queries belong in access-controlled stores; metrics aggregate strictly along approved dimensions.

### 14.2. Limiting Tracking Created by the Tracking Mechanism Itself

The ledger's purpose is verifying in-scope data usage, not profiling every learner behavior. Collect only needed metadata, avoid new inferences from tracking history, and restrict who can resolve opaque references to individuals.

Querying the ledger is itself data access. Specify purpose, tenant scope, roles, retention schedule, and access evidence. Tamper resistance protects integrity without justifying indefinite storage or unrestricted reading.

### 14.3. Recovery and Discrepancy Handling

Before reopening post-recovery, reconcile catalogs and referenced history, live grants, choices where applicable, pending jobs, artifacts, and transfer statuses.

Without a trusted live source, keep affected activities locked. When gaps surface, never fabricate fake events to balance numbers. Backfilled records must state reconstruction source, insertion time, remaining unknowns, and acting person or system.

For bypass paths, block the permissions or export route first, then fix architecture and re-test. Adding a log line post-incident never guarantees future control.

## 15. Common Mistakes and Practice Exercise

### 15.1. Mistakes to Avoid

| Mistake | Why It Fails | Fix |
| --- | --- | --- |
| Free-text purpose strings in requests | Callers self-declare broader privileges | Cataloged IDs, bindings, and server verification |
| Treating a label as authorization | Labels skip live permission checks | Check grants, workflows, scope, and preconditions |
| Forwarding context verbatim downstream | Audience and scope may mismatch | Verify or mint child contexts with exact scope |
| Using sampled traces as the ledger | Mandatory tracked activities can drop | Separate audit with durability and reconciliation rules |
| Counting `ALLOW` logs as successes | Confuses decisions with execution | Outcome events and independent gate observers |
| Editing old purposes to fit current use | Destroys historical explainability | Immutable versions, effective dates, explicit changes |
| One tag for mixed-condition batches | Masks ineligible records | Manifests and checks at proper granularity |
| Keeping full payloads for easy audits | Creates shadow sensitive store | Minimal references and restricted lookup ACLs |
| Inserting fake events for gaps | Corrupts evidence integrity | Unknown states and sourced reconstruction records |
| Restoring data and opening workers immediately | Grants, choices, and transfers may roll back | Lock and reconcile live state before execution |

### 15.2. Exercise

A pipeline reads learning progress for weekly reports. Another team wants to use the same dataset to send course recommendations via an external vendor. The system currently only carries `purpose=analytics` in file headers and one sampled trace per run.

Design:

1. Purpose catalog and workflow bindings for both activities, specifying out-of-scope data and outputs.
2. ID model covering activity, attempt, decision, manifest, artifact, and transfer.
3. Five tagged requirements covering trusted context, live permissions, lineage, durable evidence, and transfers.
4. Revocation flow for a learner cohort while jobs are queued or retrying.
5. Acceptance tests for purpose spoofing, dropped metadata, mixed-condition batches, recipient timeouts, and snapshot restores.
6. A query or reconciliation rule detecting transfers lacking decisions without relying solely on app logs.

Self-check hint: good tracking explains both decisions and actual operations, surfaces unknowns, and catches gaps within defined scope. Every claim must bind to an authoritative source, enforcement point, and appropriate evidence.
