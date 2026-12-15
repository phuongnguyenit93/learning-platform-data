# Architecture and Design Requirements

## 1. Architecture Verification Starts from Requirements, Risks, and Evidence

In the **Verification framework** chapter, architecture and design requirements define the security properties that system structure, component interactions, and state handling must guarantee.

An application can use individually well-configured components yet still contain control-bypass paths: the main API checks permissions while the worker trusts every message; primary data is protected while exported files are downloaded directly from object storage; a new policy takes effect on one instance while a stale cache keeps granting access.

Therefore, architecture verification must answer:

- Which assets, subjects, data flows, and trust boundaries are in scope?
- Which requirement is enforced where, and using what authoritative data?
- Are there alternate paths to resources that bypass controls?
- When dependencies fail, states change, or the system recovers, are security properties preserved?
- Which evidence allows concluding on design, and which confirms implementation?

OWASP SAMM describes Architecture Assessment as comparing architecture against requirements and threats to be mitigated. Component reviews must go hand in hand with inspecting interfaces and interaction flows. [OWASP SAMM: Architecture Assessment](https://owaspsamm.org/model/verification/architecture-assessment/)

The chain to preserve in this lesson is:

**Assets and objectives → threats → requirements → design decisions → enforcement points → verification methods → evidence → scoped conclusion.**

After this lesson, learners will be able to:

- Write concrete architecture requirements instead of slogans like "defense in depth."
- Profile components, interfaces, data, and assumptions.
- Specify identity, permissions, data, logging, failure states, and recovery across components.
- Design reviews and tests to uncover control-bypass paths.
- Distinguish complete documentation, compliant design, and verified implementation.
- Manage changes, exceptions, and verification conclusion limits.

The IDs, deadlines, and architectures below are design examples. They are not default requirements for every system.

## 2. Distinguishing Objectives, Requirements, Design, and Verification Conclusions

### 2.1. Four Distinct Information Layers

| Layer | Example | Usage |
|---|---|---|
| Objective/risk | Prevent cross-tenant document access | Explains why controls are needed |
| Requirement | Every document read must have an authorization decision for exact subject, tenant, resource, and action | Defines mandatory behavior and scope |
| Design | API and worker have permission checkpoints; private storage; exports flow through controlled path | Specifies how to satisfy and assumptions |
| Evidence/conclusion | Data-path reviews, deployment configs, and wrong-tenant/unauthorized tests | States what was checked, on which version |

Phrases like "uses microservices," "behind a gateway," or "has a service mesh" describe architectural or component choices. They are insufficient to conclude a security property is met.

A modular monolith can still enforce requirements properly. A multi-service system can still lack controls on one call path. Enforcement points and evidence must be evaluated against objectives, not technology names.

### 2.2. What Parts Does a Good Requirement Need?

A record may need:

- ID, revision, and risk/objective source.
- In-scope resources, subjects, interfaces, and environments.
- Input preconditions and authoritative data sources.
- Mandatory behavior, invariants, and time/resource bounds if applicable.
- Behavior upon missing data, dependency failure, or unknown state.
- Intended enforcement points and owner.
- Verification methods, acceptance criteria, and required evidence.
- Assumptions, limits, applicability conditions, and re-evaluation triggers.

A requirement can be architectural while still remaining verifiable. For example, "all protected document read paths go through authorization checks" can be assessed via entry-point inventory, design analysis, implementation review, and bypass-path testing.

### 2.3. Using Versioned Frameworks

ASVS provides requirements for designing, developing, and testing web applications/services. When used as a baseline, the profile must state version, applicable requirements, risk-based additions, and mapping rules. [OWASP ASVS: Overview](https://asvs.owasp.org/)

IDs and grouping can change across versions. Versioned references should be used when mapping a requirement while retaining system-specific requirements. [OWASP ASVS: How to reference requirements](https://github.com/OWASP/ASVS#how-to-reference-asvs-requirements)

In this lesson, `ARC` IDs are illustrative internal IDs; they must not be interpreted as ASVS IDs or used to claim achievement of a standard verification level.

An item marked not applicable needs rationale and scope evidence. If the system relies on an external service to enforce a control, not owning that service does not make the requirement vanish.

## 3. Building a Model Sufficient for Verification

### 3.1. Scope Is More Than a Component Diagram

An architecture profile needs at least the appropriate viewpoints:

| Viewpoint | Required Content |
|---|---|
| Context | Users, external systems, data, and business goals |
| Components | API, worker, datastore, queue, identity, key/secret service, and audit |
| Interfaces | Protocols, callers, input/output data, identity mechanisms, and controls |
| Data flows | Where data travels, temporary storage, transformations, output targets |
| Deployment | Actual ingress paths, network exposure, workload identities, and permissions |
| State | Jobs, sessions, policy revisions, permission validity, retries, and revocation |
| Operations | Admin, diagnostics, backups, recovery, and break-glass paths |
| Decisions | ADRs, evaluated alternatives, trade-offs, and maintained assumptions |

A flow present only on a logical diagram that differs from deployment topology must be clarified. Direct access paths, admin interfaces, or recovery mechanisms may open routes to data outside the primary flow.

OWASP SAMM Architecture Validation covers internal and external interfaces and how requirements are met through component interactions. [OWASP SAMM: Architecture Validation](https://owaspsamm.org/model/verification/architecture-assessment/stream-a/)

### 3.2. Illustrative Scenario: Multi-Tenant Document Export

The application lets users request a document export. The API creates a job; the worker reads data and generates a file. Users download the result when the job finishes.

```mermaid
flowchart LR
    U["User / client"] --> G["Gateway"]
    G --> A["Document API"]
    A --> P["Authorization decision / policy"]
    A --> Q["Job queue"]
    Q --> W["Export worker"]
    W --> P
    A --> D["Document datastore"]
    W --> D
    W --> O["Output object storage"]
    A --> O
    A --> L["Audit"]
    W --> L
    A --> K["Keys / secrets"]
    W --> K
```

The diagram shows intended interactions, not complete trust boundaries or proof that arrows are controlled. Contracts must be added for each interface.

For example:

| Flow | Data/Privilege | Verification Questions |
|---|---|---|
| Client → API | Session/token, document ID, export request | Where does identity come from; who decides tenant and permissions? |
| API → Queue | Job ID, resource, action, requester context | Who can publish; can payload be tampered/replayed? |
| Queue → Worker | Job and processing state | How does worker verify origin and current permission validity? |
| Worker → Datastore | Document contents | Are workload permissions and data scope overly broad? |
| Worker → Storage | Exported file and metadata | Who can read; when is the file published? |
| API → Storage | Result returned to caller | Against which document/job are download permissions evaluated? |
| Workload → Audit | Subject, resource, action, and outcome | Is data filtered; how are audit failures handled? |
| Recovery → Datastore/Queue | Old snapshots and old jobs | Could revoked permissions be restored or unauthorized tasks rerun? |

### 3.3. Trust Boundaries Must Have Justification

Being on the same network or cluster does not prove a caller is trustworthy. NIST Zero Trust Architecture states that network location or device ownership does not establish implicit trust. [NIST SP 800-207](https://csrc.nist.gov/pubs/sp/800/207/final)

In the example:

- A tenant header from the client is input data requiring reconciliation with identity and permissions.
- Gateway identity does not substitute for the document requester's identity.
- Queue consumption rights do not grant rights to read all documents.
- A key reference inside a job must not dictate which key the worker is authorized to use.
- An object ID is not proof the caller is permitted to download the object.

For every boundary crossing, specify which data is trusted, based on what evidence, and who can modify it.

### 3.4. Threats and Assumptions Must Be Explicitly Recorded

| Risk ID | Scenario | Affected Assets/Properties |
|---|---|---|
| R-ARC-01 | Swapping tenant/document ID or calling internal paths to bypass checks | Document confidentiality and access rights |
| R-ARC-02 | Forged, tampered, or replayed messages | Job integrity and worker authorization |
| R-ARC-03 | Revoked permissions still used by stale caches/jobs | Policy enforcement and exported data |
| R-ARC-04 | Direct download URLs bypassing current permission checks | Confidentiality of output files |
| R-ARC-05 | Missing keys or dependency failure causing unsafe fallback | Data protection and security invariants |
| R-ARC-06 | Logs, traces, or temp files leaking content/credentials | Confidentiality and data copy scope |
| R-ARC-07 | Retries/recovery producing unintended outputs or permissions | State integrity, sharing controls |
| R-ARC-08 | Deployed architecture drifts from reviewed model | Applicability of verification conclusions |

Assumptions like "all requests to storage go through the API" must be proven with configs/permissions and direct-path tests. An assumption lacking evidence is an open gap needing handling.

## 4. Requirement Groups Allocated Across Design

### 4.1. Authentication and Identity Context

Designs must distinguish users, services/workloads, and delegated tasks. Each needs an appropriate lifecycle and scope.

A job may need to store the initiator's identity and protected context for traceability. That does not mean permissions at enqueue time always suffice for all subsequent processing.

Do not pass a client-asserted boolean like `isAdmin` between services and treat it as an authoritative decision.

### 4.2. Authorization, Tenancy, and Complete Mediation

Identify checkpoints before sensitive actions and decision inputs: subject, tenant, resource, action, state, and policy.

Enforcement points may use a shared library or policy service depending on architecture. The requirement is consistent control across all in-scope paths; a separate authorization service is not strictly required.

For tenant isolation, bind context to queries, storage keys, caches, jobs, and results. Data encryption does not substitute for correct tenant decisions.

### 4.3. Data, Keys, and Secrets

Specify data classes, storage locations, transit paths, and protection profiles. For encrypted data, designs need key sources, usage permissions, rotation, and readability of valid data after recovery.

Do not silently write plaintext when the key service fails. Nor generate temporary replacement keys without a contract that renders older data unrecoverable.

Permission to read secrets or use keys must follow actual job needs. Holding a key reference does not equal permission to use it.

### 4.4. Input Bounds and Attack Surface

Designs must know which component validates types, sizes, formats, and resource bounds. When data crosses queues or is decompressed/transformed, check bounds at meaningful points.

Admin, diagnostic, and direct interfaces need dedicated policies. One minimally public endpoint does not exempt other endpoints on the same service from controls.

### 4.5. Audit, Failure States, and Recovery

Logging and auditing need purpose, recorded field lists, read permissions, and behavior when logging fails. Do not dump full requests by default just to prove logging exists.

Each critical dependency needs scoped degradation behavior: which ops halt, which proceed under valid trusted state, and which evidence is retained.

Backup/recovery must cover policies, revocation states, key versions, jobs, and outputs. Successfully restoring a database does not prove security invariants were preserved.

## 5. Sample Architecture Requirement Set

### 5.1. A Complete Requirement

**ARC-01 — All In-Scope Document Access Paths Must Be Controlled**

- **Risks:** R-ARC-01 and R-ARC-04.
- **Scope:** reading, exporting, and downloading documents via API, worker, and supported direct paths.
- **Requirement:** prior to a protected action, the system must obtain a decision for the exact subject or accepted delegation, tenant, resource, and action.
- **Data sources:** verified identity, authoritative resource metadata, and active policy; do not trust client-sent tenant/document IDs alone.
- **Failure behavior:** if mandatory conditions are missing or unverifiable, do not execute the action; return public results per contract.
- **Allocation:** API, worker, datastore/storage access mechanisms, and relevant admin interfaces.
- **Evidence:** interface inventory, flow analysis, authorization decision design, configs, and bypass tests.
- **Acceptance criteria:** missing identity, wrong tenant, wrong resource, and direct-path calls grant no out-of-policy access.
- **Limits:** permitted public endpoints must be listed individually with minimal data/behavior; do not create service-wide exceptions.

This requirement needs sufficient documentation to reconcile all in-scope paths. Testing only through the gateway is insufficient to conclude on workers or storage.

### 5.2. Supplementary Requirements

| ID | Requirement in Illustrative Scenario | Key Acceptance Criteria |
|---|---|---|
| ARC-02 | Each interface verifies caller and trusted context, distinguishing user identity, workload, and delegated authority. | Self-asserted headers or connected workloads do not create user permissions on their own. |
| ARC-03 | Tenant/resource context is bound to queries, caches, jobs, and results from authoritative metadata. | Swapping IDs or hitting shared cache keys across tenants returns no unauthorized data. |
| ARC-04 | Jobs have checked ID, creation origin, resource, action, and state; messages do not self-grant permissions. | Forged, tampered, or replayed messages create no out-of-scope tasks. |
| ARC-05 | Workers check permission conditions before sensitive reads and before publishing outputs; result downloads also check current permissions. | Revocation while queued or processing causes no out-of-policy publication/new download. |
| ARC-06 | After an accepted revocation command, all in-scope new operations obey active policy within 60 seconds. | Covers stale caches, partitioned nodes, restarts, and all serving paths; not just healthy nodes. |
| ARC-07 | Data in transit/at rest follows the chosen protection profile; keys and required peer identities are verified. | No plaintext fallback, trust-all, or ungranted keys on dependency failure. |
| ARC-08 | Permission management and output publication events are audited per contract; prohibited data is filtered. | Evidence of subject/resource/outcome exists; no credentials or prohibited document content logged. |
| ARC-09 | Inputs, queues, parsers, temp files, and outputs have resource/unit bounds and overflow behavior. | One valid stage must not cause unbounded resource use in a downstream stage. |
| ARC-10 | Retries and duplicate handling preserve permission and state invariants; outputs become available only when publish conditions hold. | No added permissions, partial output publication, or skipped checks just because a job was once valid. |
| ARC-11 | Recovery/rollback does not auto-restore revoked permissions or trigger jobs under disallowed policies. | Restoring old snapshots must reconcile security states before serving affected flows. |
| ARC-12 | Evidence and design decisions have clear subject/config/revision; implementation drift is detected and handled. | Reviews of older revisions do not auto-apply to new topologies or policies. |
| ARC-13 | Each requirement has applicability, enforcement points, owner, verification method, and evidence status. | Missing evidence or delegating to another service does not turn into PASS/N/A. |
| ARC-14 | Admin/diagnostic interfaces and optional features have secure defaults, permissions, and published access paths. | Sensitive endpoints do not auto-open when config is absent; new routes do not skip controls. |

Deadlines, scope, and profiles must be confirmed by the project. Requirements do not force every system onto the same product or topology, but require the chosen mechanism to prove behavior.

## 6. Design Analysis for the Document Export Flow

### 6.1. Creating Jobs with Authoritative Context

A viable design for the example:

1. API verifies identity and determines tenant context from accepted sources.
2. API fetches document metadata and checks export permission for the exact resource.
3. Job is written to a write-controlled state store with initiator subject, tenant, resource, action, and relevant revision.
4. Message carries only info needed for the worker to look up and reconcile the job; queue restricts sender/receiver identities.
5. Worker does not take tenant, key reference, or expanded privileges solely from unverified payload fields.

Designs may use delegation tokens or other mechanisms, but must verify issuer, audience, scope, expiration, and job binding per contract. Passing long-lived user credentials over queues is unnecessary.

The "job ID referencing an authoritative record" option also requires protecting the record store and update permissions. An unguessable ID does not replace origin and scope checks.

### 6.2. Worker Execution Under Current Permissions and State

The worker must distinguish:

- Workload permissions to consume jobs and use infrastructure.
- Permission to execute the action on the specific document.
- Whether job state permits this execution attempt.
- Active validity conditions of the requester or delegation per policy.

In the example baseline, when revocation takes effect at the decision point per `ARC-06`'s bound before the sensitive read, the worker does not proceed using stale permissions. If permissions change during processing, re-check before publication under the same validity contract.

Data already read into memory cannot be erased solely by a revocation command. Contracts must state which actions are blocked post-revocation and how temp data is handled per policy.

### 6.3. Publishing Output Is a Protected Action

One way to maintain consistency between the job store and object storage:

- Worker writes file to a private staging area.
- Confirm complete output and mandatory permission/audit conditions.
- Record `READY` state alongside output reference via the chosen commit mechanism.
- API serves only when state, ownership, and current permissions match.
- Orphan files or outputs from failed jobs remain private and are cleaned per policy.

Do not assume database transactions automatically span object storage. Ordering, publication conditions, and recovery between steps must be designed.

For example, if object upload succeeds but recording `READY` fails, the object must not become public. If `READY` is recorded but the object is unreadable, the API must return a contract error state rather than pointing to a different object to complete.

### 6.4. Direct Download Paths Can Break Revocation Requirements

Suppose the API issues direct download URLs valid for 15 minutes, while `ARC-06` requires revocation within 60 seconds. If storage keeps honoring the URL without an appropriate blocking mechanism, API-level permission checks fail to uphold the commitment.

Two directions must be evaluated architecturally:

| Approach | Conditions to Prove |
|---|---|
| Download through checkpoint evaluating current permissions | No direct storage bypass path exists; caches and streams have clear scope |
| Use short-lived or revocable capabilities | Every issued capability respects validity/revocation bounds, clock skew, and target behavior per commitment |

In the example's primary approach, storage stays private and downloads flow through the managed API/checkpoint. Download permissions are checked for the exact job/document and tenant.

The name "signed URL" does not prove instant revocation. Signatures validate rights per signed content/expiry, yet the target must still enforce needed policies.

### 6.5. Calculating Latency Bounds Instead of Just Setting Sync Intervals

A permission cache needs:

- Subject/resource/action/tenant and policy revision in keys or corresponding bindings.
- Validity conditions, update mechanisms, and revocation state.
- Behavior during disconnect and upon restart.
- How to verify no decision point continues using stale state beyond limits.

If using leases, the issuer must be authoritative and stop issuing leases under revoked policies. Instances must not self-extend or reset expiries from cache.

An example proposed budget might be max 30s lease, max 5s tolerated clock skew, and max 15s enforcement/blocking overhead. The 50s total fits within the 60s commitment **if** all bounds and assumptions are verified.

A 60-second polling number does not create a 60-second guarantee, due to processing, data, and enforcement latencies. When bounds cannot be upheld, affected flows must stop granting new operations per contract.

## 7. Architecture Decision Records and Traceability

### 7.1. ADRs Need Both Rationale and Conditions

An Architectural Decision Record may include:

- Context, assets, risks, and addressed requirements.
- Evaluated alternatives.
- Decision and applicability scope.
- Enforcement points and owners.
- Assumptions, trade-offs, and dependencies.
- Failure/recovery behavior.
- Verification methods and triggers requiring decision review.

OWASP SAMM Architecture Mitigation emphasizes reviewing designs against each threat and examining assumptions/trade-offs in architectural decisions. [OWASP SAMM: Architecture Mitigation](https://owaspsamm.org/model/verification/architecture-assessment/stream-b/)

An ADR cannot just state "chose option A." If option A only holds when object storage is private, that condition must have an owner and evidence.

### 7.2. Example Record with Layer-Specific Statuses

```yaml
requirementId: ARC-06
requirementRevision: 1
riskRefs: [R-ARC-03, R-ARC-04]
scope: document-export-new-operations
architectureRevision: "documents-architecture-042"

controlAllocation:
  - api-authorization
  - worker-authorization
  - download-authorization
  - policy-cache-lifecycle

decisionRef: ADR-EXPORT-REVOCATION
assumptions:
  - id: private-output-storage
    verificationRequired: true
  - id: bounded-policy-lease
    verificationRequired: true

acceptance:
  withdrawalDeadlineSeconds: 60
  includesPartitionedDecisionPoints: true
  includesRestartWithCachedState: true

evidenceRefs:
  - design-review-export-042

status:
  designReview: CONDITIONAL
  implementationVerification: NOT_RUN
  operationalValidation: NOT_RUN

implementationOwnerRole: document-export-technical-owner
verificationOwnerRole: security-verification-owner
```

This is an illustrative schema, not a specific framework's format. The record shows a design may be reviewed while implementation remains unverified.

Assumptions and references must be traceable in real profiles. If private storage is not yet confirmed, conclusions relying on it must still record limits; do not manufacture a full PASS by omitting assumptions from reports.

### 7.3. Traceability Matrices Should Work Bidirectionally

| Risk | Requirement | Design Allocation | Required Evidence |
|---|---|---|---|
| R-ARC-01 | ARC-01, ARC-02, ARC-03 | API, worker, datastore scope, and internal paths | Interface review, permission configs, wrong-tenant/bypass tests |
| R-ARC-03 | ARC-05, ARC-06 | Current permission checks, cache/lease, and job lifecycle | Revocation, disconnect, restart, and publish tests |
| R-ARC-04 | ARC-01, ARC-06 | Private storage, download through checkpoint | Direct-path and download-cache checks |
| R-ARC-05 | ARC-07 | Transit/rest profiles, key permissions, degradation behavior | Configs and invalid key/peer tests |
| R-ARC-07 | ARC-10, ARC-11 | Job state machine, idempotency, and recovery reconciliation | Duplicate, mid-step crash, and old snapshot restore tests |

Tracing from requirements to components helps assign implementation. Tracing backward from a changed component to requirements/risks determines re-verification scope.

## 8. Multi-Layer Verification Planning

### 8.1. Document Review and Design Analysis

Reviewers must use the agreed model and cross-check:

- Which access paths exist for each asset.
- Which boundaries each interface crosses and which identities it carries.
- Which enforcement points or gaps exist for each requirement.
- Which mechanisms mitigate each threat.
- Which assumptions have evidence versus remain open.
- How error flows, admin paths, and recovery differ from happy paths.

A standard requirement list helps establish a baseline, yet product-specific threats still need examination. Zero findings on a checklist does not prove domain-specific scenarios were handled.

### 8.2. Implementation and Configuration Review

After design, verify allocated mechanisms actually exist:

| Area | Evidence Examples |
|---|---|
| Authorization decision | Code/handler paths, policies, identities, and actual resources used |
| Workload permissions | Datastore/storage/queue/key-service permissions of API and worker |
| Network exposure | Listeners, gateways, direct paths, and operational endpoints |
| Defaults/config | Schemas, override sources, invariant checks, and missing states |
| Data lifecycle | Temp file permissions, output publication flow, and retention limits |
| Recovery | Runbooks, restored data, and security state reconciliation steps |

Reviewed IaC is one source of evidence. Running state must still be reconciled if conclusions apply to actual deployment.

### 8.3. Behavior, Failure, and Abuse-Case Testing

Plans need positive cases, negative cases, privilege/tenant mutations, alternate path calls, and dependency faults. Async flows must observe final outcomes, not just HTTP job acceptance.

OWASP SAMM Control Verification links security requirements to control verification tests and requires retesting when control usage changes. [OWASP SAMM: Control Verification](https://owaspsamm.org/model/verification/requirements-driven-testing/stream-a/)

A test finding no flaws only supports conclusions within its executed scope. Concluding on complete mediation requires combining interface inventory, design/implementation analysis, configuration, and targeted testing.

### 8.4. Distinguishing Design, Test, and Operational Evidence

- Diagrams/ADRs show intended design and rationale.
- Code/config reviews show mechanisms are implemented.
- Tests show behavior under constructed conditions.
- Operational observations show what the current deployment actually enforces.

Do not take a staging screenshot to prove production shares identical permissions and topology. Where corresponding evidence is absent, conclusion limits must be recorded clearly.

## 9. Managing Conclusions and Gate Criteria

### 9.1. Statuses Must State What Was Verified

A profile may use internal statuses:

| Status | Meaning |
|---|---|
| APPLICABLE | Requirement falls within assessment scope |
| DESIGN_ADDRESSED | Design allocates a mechanism; not synonymous with working implementation |
| VERIFIED | Sufficient evidence satisfies criteria in stated scope/deployment |
| FAILED | Evidence shows criteria are not met |
| NOT_VERIFIED | Insufficient evidence or mandatory method not executed |
| NOT_APPLICABLE | Not applicable in confirmed scope, with rationale and evidence |
| EXCEPTION_RECORDED | Approved exception decision exists, while unmet property remains intact |

These are illustrative statuses, not a universal standard enum. In the data model, applicability, design status, verification status, and exceptions should be distinguishable dimensions.

### 9.2. Design Gates and Release Gates Differ

Design gates may require an adequate model, control allocation, resolution of critical questions, owned assumptions, and a feasible verification plan.

Release gates require execution evidence for requirements mandatory at that milestone, bound to exact artifact/configuration, with findings/gaps handled per policy.

A conditional design result must not turn into a release PASS merely by renaming statuses. If an approach relies on an unproven capability, keep it an open condition until appropriate evidence exists.

Exceptions take effect only with proper authority, scope, expiration, and compensating controls. Accepting risk does not turn `FAILED` into `VERIFIED`.

### 9.3. Evidence Must Be Reproducible

An evidence record should state:

- Requirement/revision and related risks.
- Architecture/config revision, evaluated artifact/deployment.
- Method, tool, and test scope.
- Input conditions, test data, role/tenant, and dependency state.
- Outcomes, comparison criteria, and filtered data.
- Creator/confirmer person or system, timestamp, and authoritative source.
- Limits, assumptions, and required references.

Modify/delete permissions on evidence must be controlled. Do not store unnecessary credentials or customer data in proof; use synthetic data and redaction per contract.

A report link alone does not prove content is unaltered or matches the exact candidate. Sufficient identifiers, history, and bindings are needed for reconciliation.

### 9.4. Coverage Needs Denominators and Conditions

For example, a baseline has 20 items: 15 VERIFIED, 2 FAILED, 2 NOT_VERIFIED, and 1 confirmed NOT_APPLICABLE.

The result is 15/19 applicable items verified. If a mandatory item is missing or failed, do not use overall percentage to pass.

Keep interface, requirement, and threat coverage separate. All public APIs may have been tested while workers or recovery paths were still missed.

N/A must be revisited when scope changes. For instance, having no async flow can justify marking a queue-specific requirement N/A; adding a worker changes that condition.

## 10. Maintaining Conclusions as Design and Operations Evolve

### 10.1. Events Triggering Re-evaluation

| Change | Potentially Invalidated Areas |
|---|---|
| Adding endpoints, messages, or direct download paths | Complete mediation, identity sources, and authorization |
| Changing gateway, identity provider, or delegation | Trust boundaries and claim validation |
| Adding tenants/roles/resource types | Permission model, cache keys, and query scopes |
| Changing cache, policy distribution, or TTL | Validity/revocation commitments |
| Changing datastore, object storage, or key service | Permissions, encryption, data publication, and failure behavior |
| Changing retry logic, job states, or restore | Idempotency, reconciliation, and preventing old-permission revival |
| Adding debug/admin/support interfaces | Attack surface and exposed data |
| Changing baseline or discovering new threats | Requirement mapping, methods, and evidence sufficiency |

Re-verification scope is impact-based. Unaffected evidence can be reused if proven still valid; mechanical repetition of every test for unrelated changes is unnecessary.

Conversely, unchanged source code does not mean all conclusions remain valid. A storage permission change can open a direct download path unknown to application code.

### 10.2. Detecting Design and Deployment Drift

Reconcile security-relevant conditions such as:

- Effective identities and permissions of API/worker.
- Listeners, admin routes, and storage paths.
- Active policy/trust revisions at each point.
- Transit/rest profiles and key usage rights.
- Audit, queue, cache, and recovery configurations.

When drift is detected, identify affected requirements and act according to risk level. An unaddressed alert does not restore invariants.

Operational procedures require re-verification after fixes. Putting a correct config file into a repository does not prove running processes use it.

### 10.3. Recovery Must Preserve Security State

A recovery plan may require:

1. Identifying software subjects, schemas, and data being restored.
2. Restoring using authorized data sources/evidence.
3. Reconciling current policies, revoked permissions, and required key versions.
4. Classifying old jobs: resume, cancel, or require re-evaluation per contract.
5. Keeping unqualified outputs in a state preventing unauthorized download.
6. Checking invariants and access paths before opening corresponding traffic.

Recovery time objectives do not permit skipping security steps. If service targets and protection conditions cannot both be met, resolve the trade-off through design and authoritative decisions.

## 11. Architecture and Design Test Plan

The cases below use test data and an architecture-representative environment. They illustrate evidence to prepare without requiring production impact.

| Case | Condition or Action | Acceptance Result |
|---|---|---|
| T01 | Valid subject creates and downloads export within own tenant | Exact document/permission; matching audit and state |
| T02 | Missing identity or wrong audience/profile identity | No unauthorized read, job creation, or output receipt |
| T03 | Tenant A subject swaps document/job ID to tenant B's | No cross-tenant read or publication; zero unauthorized side effects |
| T04 | Direct calls to API/backend/storage across supported paths | No control-bypass path; unsupported paths blocked per architecture |
| T05 | Forged message or tampered resource/action in payload | Worker does not grant rights from payload; rejects or reconciles authoritative job |
| T06 | Revocation effective per ARC-06 after enqueue and before sensitive read | Worker does not read using stale permissions |
| T07 | Permissions change while worker processes, before publication/new download | Current conditions applied per contract; no unauthorized publish/download |
| T08 | Warm cache, then revoke while one node is disconnected | All new operations post-deadline obey active policy or are denied |
| T09 | Restart with stale cache or old job post-revocation | No deadline reset or revival of blocked permissions |
| T10 | Use direct download URL issued prior to revocation | Does not exceed commitment via an out-of-checkpoint path |
| T11 | Key service fault or invalid peer identity | Protection profile not downgraded; dependent ops do not proceed out of contract |
| T12 | Mandatory audit cannot persist before publication | Audit not skipped to publish; waiting/failed state per design |
| T13 | Duplicate messages and retries after mid-step faults | No new permissions, public partial outputs, or skipped current checks |
| T14 | Crash after staging upload but before READY commit | Object stays private, state reconciled and cleaned per policy |
| T15 | Restore old backup containing pre-revocation grants/jobs | Reconciled before serving; no revival of old permissions |
| T16 | Input/decompression/output exceeds specified bounds | Handled finitely without bypassing controls or unbounded consumption |
| T17 | Canary tokens/test data passed through logs, traces, and errors | Absent from prohibited outputs; audit retains permitted context |
| T18 | Deployment has permissions/storage exposure differing from reviewed revision | Mismatch detected; old conclusions not auto-applied |
| T19 | Profile lacks evidence or claims N/A due to external provider | Gap preserved; does not auto-become VERIFIED/N/A |
| T20 | Expired exception or changed scope/assumptions | Not applied beyond validity; gate handles per current policy |

Not every case uses the same tool. T02/T03 may need API and data tests; T04 combines config/permission checks and probe connections; T08/T15 need environments supporting controlled fault/recovery states.

### 11.1. Given–When–Then for Control Allocation Errors

```gherkin
Given API only grants file download permissions via active policy
And an alternative design issues direct storage URLs valid for 15 minutes
And revocation requirement applies to new operations within at most 60 seconds
When download permission is revoked yet storage still honors old URLs after 60 seconds
Then ARC-06 must not be assessed as met
And finding specifies the download path bypassing policy enforcement
And design review requires changing the approach or handling under proper authority
And passing API download tests must not be used to close the storage-path finding
```

A passing variant must prove all in-scope paths satisfy corresponding conditions. Fixing only the API is insufficient if old URLs still reach storage.

### 11.2. How to Interpret a Negative Test Result

If an unauthorized request receives 403 yet the worker still creates a downloadable file, the requirement fails. Criteria must inspect persistent state and side effects, not just responses.

If a request is blocked by an outer layer before reaching the evaluated checkpoint, the result may support that outer layer while failing to prove the inner checkpoint works. Methods or tests capable of distinguishing them are needed.

If no errors appear because recovery paths or admin interfaces were never exercised, keep that scope marked not verified.

## 12. Exercise: Assessing an Architecture with Mechanisms Present but Missing Links

A design contains familiar components:

- Gateway verifies session before API.
- API checks permissions then enqueues job.
- Worker trusts all messages from queue and has read access to the entire datastore.
- Results reside in private storage yet download via 15-minute URLs.
- Permission cache has no validity bound upon disconnect.
- Backup holds both grant and job states; post-restore, the system reruns unfinished jobs.
- Current profile marks "architecture compliant" because it has a gateway, encryption, and audit.

Perform the following:

1. Inventory subjects, assets, interfaces, and data flows.
2. Record unproven assumptions and potential control-bypass paths.
3. Select applicable `ARC` requirements, adding custom requirements if needed.
4. Allocate enforcement points for API, worker, storage, cache, and recovery.
5. Write an ADR for the download approach and permission validity.
6. Define design, implementation, and operational evidence.
7. Create gates per milestone along with handling for `FAILED`, `NOT_VERIFIED`, and exceptions.

A sample traceability chain:

| Link | Content |
|---|---|
| Asset | Export file containing tenant document data |
| Threat | User who lost permissions still downloads via old URL |
| Requirement | ARC-01, ARC-05, and ARC-06 |
| Decision | Private storage, downloads through checkpoint or capabilities with appropriate mechanism/bounds |
| Allocation | Policy, API/download path, storage, and cache |
| Verification | Flow review, effective permissions, T07/T08/T10 |
| Conclusion | VERIFIED only with scoped evidence and timing commitments; retain unproven parts |

The deliverable should be a traceable verification argument: which mechanism protects which asset against which scenario, where it enforces, which conditions must hold, and which evidence supports conclusions at each lifecycle milestone.
