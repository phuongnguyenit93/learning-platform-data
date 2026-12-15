# Defining Responsibilities for Each Component

## 1. Why Must Security Requirements Be Allocated to Components?

A requirement like “users may download only data within their granted scope” describes a system-wide outcome. To implement it, you must determine which component verifies identity, which decides data permissions, which generates the file, and which checks permissions before allowing download.

If teams each assume another component handled it, a system may contain multiple security mechanisms yet still miss a decisive step. For example, the job-creation API checked permissions on intake, while a worker running later uses a broadly privileged service account and exports additional data outside the original request.

A **component** is a unit with defined responsibilities and interfaces in the architectural model under review. It may be a module within an application, an independent service, a gateway, a worker, a data store, or an external service. Allocating security responsibilities does not force splitting a system into microservices.

A **component's security responsibility** is a concrete obligation regarding decisions, processing, protection, or providing evidence that the component must fulfill within a defined scope. That obligation must be expressed through behavior and communication contracts, not merely the component's name.

Analysis results should clarify:

- Which assets or invariants must the component protect?
- Where does the component receive data and trust foundations from?
- What does the component verify itself and which commitments from other components does it rely on?
- When data is missing, permissions change, or dependencies fail, how must the component react?
- Who is responsible for implementing, configuring, operating, and verifying that obligation?

A cross-cutting requirement may involve coordination among multiple components. Assigning responsibility to one place does not exempt remaining components from checking conditions within their own scope.

## 2. Distinguishing Functions, Security Responsibilities, and Owners

| Concept | Example in Document Export Flow | What Must Be Specified |
|---|---|---|
| Function | Generate document export file. | Inputs, outputs, and business rules. |
| Security responsibility | Worker processes only documents within authorized scope and does not publish file if permission check fails. | Principals, data, check timing, reactions, and evidence. |
| Inter-component contract | Job message references a job record created by a trusted API. | Origin, identifiers, integrity, versioning, and mismatch handling. |
| Technical owner | Team owning the document export service. | Who implements, fixes bugs, monitors, and maintains the worker's obligations. |
| Requirement owner | Role assigned by project to own the tenant isolation requirement. | Who confirms scope and decides handling when requirements are unmet. |

Do not equate components with responsible teams. “Platform team handles security” does not tell you what the gateway, business services, and storage repositories must do. Similarly, “database protects data” does not explain which records the application can read or how service identities are used.

Granularity must fit the purpose. At the context level, you may see only the application and identity provider. When designing an asynchronous export flow, separate the intake API, queue, worker, and download path to clarify differing authorization check times. There is no need to list every class or function if doing so does not help partition obligations.

## 3. Running Context: Document Export in a Multi-Tenant System

Suppose a document management system serves multiple organizations. Each organization is a **tenant** with separate users and data. Users can view documents per granted permissions; bulk export permissions are managed separately. An export request arrives via an API, enters a queue, is processed by a worker, and stores results in a private file store. Users download results through an access-controlled API.

Assets needing protection include document contents, metadata, user permissions, job records, export files, service identities, audit logs, and backups.

```mermaid
flowchart LR
    U[User] --> G[Gateway]
    G --> E[Document export API]
    E --> J[Job record store]
    E --> Q[Queue]
    Q --> W[Export worker]
    W --> D[Document store]
    W --> O[Private file store]
    U --> A[Result download API]
    A --> O
    E --> P[Authorization policy service]
    W --> P
    A --> P
```

The diagram shows only primary components and relationships. Identity, key management, logging, and recovery services remain within responsibility analysis even if not drawn in full.

Target outcomes for the example are:

1. Only verified identities with appropriate permissions can create export requests.
2. Jobs must not expand to tenants or documents outside authorized scope.
3. Files must not be published to users before completing policy-mandated checks.
4. Each download must satisfy currently active specified access conditions.
5. Initiator, executing identity, data scope, and job outcome must be traceable.
6. Failures or recovery must not create paths bypassing the conditions above.

These are end-to-end flow obligations. The next step is defining each component's sub-obligations and the contracts connecting them.

## 4. Method for Allocating Responsibilities

### Step 1: Write Protection Outcomes and Invariants

An **invariant** is a condition the system must uphold within a defined scope. For example: “never include tenant B's documents in an export file for tenant A's job” or “files not yet eligible for publication cannot be downloaded via user interfaces.”

Invariants prevent starting with solution names like “has JWT,” “has gateway,” or “has encryption.” Those mechanisms are meaningful only when explaining which outcome they protect.

### Step 2: Follow Data Flows and Control Flows

List points receiving requests, calling services, reading data, publishing messages, storing files, downloading files, logging, and recovering. Examine direct API calls, admin operations, background jobs, and integration paths.

Control flow answers who makes decisions or triggers the next step; data flow answers which information goes where. The two flows may use different identities. A worker using a machine identity to read data does not mean the job creator inherits all permissions of that machine identity.

### Step 3: Mark Trust Boundaries

Everywhere data or identities cross a boundary needs explicit acceptance conditions. Residing on the same internal network is insufficient to treat all headers, messages, or resource IDs as trustworthy.

For example, the API must not trust `tenantId` in the body without reconciling against the principal and policy. The worker must also not treat every message from the queue as a valid job if a producer could send an incorrect scope or a job record has been canceled.

### Step 4: Pick the Place with Sufficient Context to Decide

Identity authentication may occur at the gateway or a shared mechanism. Per-document permissions typically require business context the gateway lacks. The component owning the action and data must carry the obligation to enforce appropriate decisions before causing side effects or returning data.

When using a centralized policy service, distinguish:

- **Policy Decision Point:** evaluates inputs and outputs allow or deny per policy.
- **Policy Enforcement Point:** applies the outcome before the protected action, for the exact principal, action, and resource.

An allow result is meaningful only within its scope and validity window. The policy service cannot take responsibility for an API that checks permission for document A and then returns document B.

### Step 5: Identify Primary Obligations and Supporting Parts

For each requirement, pinpoint the primary enforcing component and components supplying supporting conditions. For instance, the download API bears primary responsibility for deciding whether to return a file to the user; the file store is responsible for restricting access by service identity and private configuration.

Also assign a role or team accountable for tracking end-to-end compliance. Do not split an invariant into pieces and leave nobody responsible for verifying the whole flow satisfies it.

### Step 6: Define Contracts and Failure Modes

Every coordination relationship must specify exchanged data, authoritative sources, validation conditions, validity duration, error handling, and trails. “Component A calls component B” describes connectivity, not security responsibility.

Separate cases where policy confirms denial from cases where evaluation failed due to dependency outage. For sensitive actions, neither should proceed without valid authorization grounds, yet responses, retries, and alerts may differ.

### Step 7: Attach Acceptance Criteria and Evidence

Each obligation must be testable at the component and in integrated flows. Local tests can prove a policy evaluation function works; integration tests observe whether the worker uses the result properly and the download API protects the corresponding file.

When an enforcement location for an obligation is not yet determined, record the gap and responsible owner. Never fill “all components” in a table to disguise an ambiguous assignment.

## 5. Component Responsibility Matrix

The following table is one option for the hypothetical system, not a mandatory architecture for every project.

| Component | Primary Security Responsibility | Contracts or Conditions Needed from Other Components |
|---|---|---|
| Identity provider | Verify identities per chosen mechanism; issue auth assertions per trust configuration. | Accounts, identity lifecycle, trust anchors, and auth policies must be managed. |
| Gateway | Verify auth assertions or accept results from trusted mechanisms; block disallowed paths; enforce rate limits per design. | Identity contract with downstream services must prevent clients from spoofing internal context. |
| Export API | Check job-creation permissions, establish tenant and request scope, persist valid job records. | Permission policies, document metadata, and verified identities. |
| Authorization policy service | Consistently evaluate principal, action, resource, and conditions; supply versions or validity info if contracts require. | Input attributes have proper origin and freshness; callers enforce outcomes accurately. |
| Job record store and queue | Restrict who creates/edits records and publishes/consumes messages; protect integrity and traceability. | API supplies scoped records; worker verifies job status and context. |
| Export worker | Verify job, enforce tenant/document bounds, check permissions per execution policy, handle retries safely, publish only eligible results. | Authoritative records, current policies, input data, and secure file-storage mechanisms. |
| Document data store | Accept access only from permitted identities; protect data and bound queries per design. | Calling services carry accurate business scope; machine account permissions must be restricted. |
| Export file store | Keep files private, restrict service access, apply encryption, retention, and deletion per policy. | Worker binds right file to job; download API checks user permissions before returning data. |
| Result download API | Reconcile downloader, tenant, job, file, and current permission conditions; enforce response contracts. | Trusted job–file mapping and valid publication state. |
| Logging/audit system | Ingest, protect, retain, and support querying events per contract. | Components emit events at right times with sufficient fields and exclude prohibited data. |
| Key and secret management | Control issuance, usage, rotation, and revocation of keys/secrets per policy. | Workload identities, data scope, and key recovery procedures are defined. |
| Backup and recovery | Create, protect, and restore data per targets; verify permissions and states before reopening service. | Data owners define scope, acceptable data loss, and recovery criteria. |

One component can shoulder multiple rows if the architecture merges them. Conversely, one row may be executed by multiple processes. What must hold are clear obligations and verifiable contracts, not the box count on a diagram.

## 6. Security Contracts Between Components

### 6.1. Identity Contract: Knowing Who Is Performing the Action

A service receiving a request must know which identity is used for authorization decisions and what basis permits trusting that identity. It may verify credentials directly or accept context from a component trusted by design. In either case, prevent paths where clients inject internal headers to impersonate.

For example, if only the gateway may construct identity context for APIs, the contract must specify how caller origin is authenticated and how external forged values are stripped or rejected. If the API has another access path, that path must also enforce equivalent appropriate authentication rather than assuming traffic came via the gateway.

Items to align include principal, active tenant, calling service identity, delegation if present, validity period, and handling conflicting claims. A correlation ID links trails yet is not by itself proof of identity or permission.

### 6.2. Authorization Contract: Inputs, Decisions, and Enforcement

An authorization evaluation call should clarify at least:

| Element | Question to Answer |
|---|---|
| Principal | Who is the verified identity? Acting for themselves or via delegation? |
| Action | Create job, read content, publish file, or download file? |
| Resource | Which specific tenant, document, or job is evaluated? |
| Attributes | Which source supplies roles, document state, tenant membership, and other attributes? |
| Validity | How long can the decision be used, under which data or policy version? |
| Decision | Allow, deny, or indeterminate? Are there additional obligations to fulfill? |
| Enforcement point | Which component must block before reading, writing, or returning data? |

A decision “allow exporting document D-1 in tenant T-A” must not be reused for D-2, tenant T-B, or permission-granting actions. If caching decisions, cache keys and invalidation conditions must reflect all factors affecting permissions, not just user ID.

### 6.3. Job Contract: Queues Do Not Create Authority

Messages may carry only minimal references:

```json
{
  "jobId": "EXP-42",
  "messageId": "MSG-91",
  "schemaVersion": 1
}
```

The worker uses `jobId` to fetch the job record from an authoritative source, checking status and constraints. For example, that record contains initiator, tenant, requested document set, action, creation time, and execution limits.

This design still requires protecting both messages and job records. Who may publish messages, who may alter job records, how the worker validates their relationship, and how stale messages are handled must be specified. Do not treat an unguessable `jobId` as an authorization mechanism.

There is no need to place active user tokens or full document contents into the queue if the job only needs references. The worker's machine identity and authority to act on behalf of the initiator must be managed separately per the job contract.

If permissions are locked at creation time rather than re-evaluated at runtime, that is a business and security policy requiring explicit scope of delegation, duration, and revocation behavior. In this lesson's example, the chosen policy re-evaluates permission conditions at execution and prior to publication within agreed freshness bounds.

### 6.4. Data and Result File Contract

Components must agree on how documents bind to tenants, jobs to initiators, and files to jobs. Storage file paths should not be the sole determinant of tenant if they can be substituted or supplied by clients.

Temporary files, completed files, and downloadable files are distinct states. Finishing writing content does not mean it is published. The download API must reconcile state and authoritative mappings; the file store must keep unpublished states outside user access paths.

If using time-limited bearer download links, users holding links can create an access path differing from an API checking permissions every time. Expiration and revocation requirements must account for this path. Do not claim immediate revocation if the design still lets old links work for an uncompliant duration.

## 7. Walking the Export Flow to Find Missing Responsibilities

### 7.1. Upon Receiving a Request

The export API verifies principal and export permission; establishes tenant from verified context; cross-checks the requested document set against authorized scope. In this example, the policy is **all-or-nothing publication**: if one document in the request is invalid regarding permissions, do not silently produce a full file or publish a portion containing unauthorized data.

The API saves the job record with a scope that clients cannot arbitrarily expand. Creating the record and handing work to the worker requires a consistent mechanism: neither accept successfully and drop the job, nor let the worker process an improperly persisted record. Design may pick suitable transactional and durable forwarding mechanisms; requirements must state the guaranteed outcome.

If requests are retried, idempotency contracts must define key scope, duration, and response when the same key carries different content. A retry must not generate out-of-scope files or break audit linkage.

### 7.2. When Worker Starts and Reads Data

The worker verifies the message, loads the job record, and checks whether the job remains permitted to run. Worker identity permissions allow infrastructure usage; initiator permissions limit business data and actions. Both layers must satisfy their respective policies.

The worker must not turn “export documents D-1 and D-2” into “export entire tenant.” Queries, caches, and reads must preserve tenant constraints and document scope. If a document changes tenant, is deleted, or permissions are revoked, the worker handles it per published policy.

Time also elapses between permission check and data read. Define freshness bounds, concurrent change handling, and re-check timing; do not merely add one check and assume permissions hold throughout a long-running job.

### 7.3. Before Publishing the File

The worker or designated publishing component must confirm the job completed, the file matches the right record, and permission conditions still hold per contract. If ineligible, the file must not transition to a user-downloadable state.

Under the example's all-or-nothing policy, a failed job leaves no downloadable partial result. Temporary files remain sensitive data: they must stay private, read-restricted, and deleted per defined retention limits. Business failure does not erase responsibility to protect generated data.

### 7.4. Upon Downloading Results

The download API verifies principal, tenant, download permission, and read conditions for the dataset inside the file per product policy. Having been allowed to create a job earlier does not prove the user still has permission to download later.

The API obtains job–file mappings from an authoritative source, never using arbitrary user-supplied paths to read the store. When denied, responses and logs must comply with policies against disclosing protected data.

Permission revocation controls only accesses still within the system's reach. Data legitimately received earlier by a user cannot be clawed back merely by closing API permissions; expectations for post-download data usage must be addressed through other appropriate measures.

## 8. Assigning Responsibilities During Failures and State Changes

| Situation | Component Obligated to Handle | Reaction to Specify |
|---|---|---|
| Missing or invalid identity assertions | Gateway and intake point per access path. | Do not build valid user context; do not forward as an authenticated request. |
| Policy service unresponsive | Component requesting decision and enforcement point. | Do not perform sensitive action without authorization grounds; distinguish dependency error from permission denial. |
| Message redelivered | Worker coordinating with job record store. | Handle idempotently per contract, preserving consistency and avoiding unintended publication. |
| Message or record has conflicting tenant | Worker and record-managing source. | Do not proceed by picking one value arbitrarily; log and transition to safe failure state. |
| Permission revoked while job queued or running | Authorization service, worker, publisher, and download API. | Apply defined validity bounds and in-flight request/job policies. |
| Partial file storage failure | Worker, file store, and state-managing component. | Do not publish completed status; protect and clean up temp data per policy. |
| Log delivery path failure | Event-emitting components and logging platform. | Apply agreed durable storage/buffering, alerting, and transaction behavior; do not silently drop mandatory trails. |
| Failed message moved to dead-letter queue | Worker and queue platform. | Keep minimal data scope, read permissions, and retention limits; prevent error queues from becoming secret stores. |
| Restoring old backup | Recovery component and state-owning services. | Check current permissions, publication state, jobs, and keys before reopening sensitive access. |

“Fail closed” must be defined by action. Reading data with undetermined permissions means returning no data; a job creating files may pause, hold pending, or fail per contract. Do not use a generic slogan to leave retries, temporary data, and user notifications unspecified.

## 9. Example Allocated Requirements and Acceptance Criteria

Time thresholds below are illustrative assumptions, not standards applicable to every system.

### REQ-COMP-01 — Identity Context from Trusted Source

> Every entry path into the export API and download API shall supply a verified identity or context from a source trusted by design. Client-supplied identity and tenant values shall not expand permissions. When origin cannot be verified or claims conflict, sensitive actions shall not proceed.

- **Primary enforcement:** API intake points and designated authentication mechanisms per path.
- **Supporting:** gateway, identity provider, inter-service connection configurations.
- **Acceptance:** spoofing internal headers, altering tenant, or calling alternate access paths cannot establish out-of-policy identity/permissions; valid principals can still perform permitted actions.

### REQ-COMP-02 — Preserve Permission Scope Across Asynchronous Jobs

> The export API shall persist initiator, tenant, and requested document set in a protected job record. The worker shall reconcile the record, workload execution permissions, and initiator business permissions prior to protected reads per contract. The publishing component shall re-verify policy conditions before transitioning a file to downloadable state. Jobs shall not self-expand scope via retries, altered messages, or modified references.

- **Primary enforcement:** export API, worker, and publishing component at their respective steps.
- **Supporting:** record store, queue, policy service, and data store.
- **Acceptance:** altering job IDs, sending duplicates, injecting wrong-tenant documents, or changing permissions while queued produces no over-scoped published file. Records, read data, and outcomes must link accurately.

### REQ-COMP-03 — File Download and Permission Revocation

> Only the download API or an equivalently specified access path may return files to users. The file store shall disallow public access. When a revocation action is confirmed at t0, every new download request starting from t0 + 60 seconds shall be denied if required permissions were revoked and no other independent valid grant exists.

- **Primary enforcement:** download API and control points of all permitted download paths.
- **Supporting:** file store, policy service, caches, and download-link mechanisms if any.
- **Acceptance:** test cache hit/miss, direct download paths, old links, and another user using the job ID. Rules for downloads already started before the effective cutoff must be documented separately.

The 60-second limit is the maximum tolerated delay in the example. Designs using caches, tokens, or download links must prove they meet that bound; this should not be called immediate revocation.

### REQ-COMP-04 — End-to-End Trail Without Data Leakage

> Job creation, execution, publication, download, denial, and cancellation events shall link to initiating principal when applicable, executing identity, tenant, job ID, action, and outcome. Under agreed load conditions, events shall be retrievable at the investigation location within at most 60 seconds from when the component records the event. Do not log tokens, secret keys, or document contents in these logs.

- **Primary enforcement:** each component emits its own events; logging platform meets ingestion, protection, and query contracts.
- **Supporting:** appropriate correlation mechanisms and time synchronization.
- **Acceptance:** trace a complete flow, distinguish initiator from workload, measure latency, and check prohibited fields. Log delivery failures follow defined durable persistence and alerting policies.

### REQ-COMP-05 — Recovery Does Not Reopen Out-of-Policy Permissions or Files

> Recovery procedures shall consistently establish job state, result files, current permissions, and usable keys before reopening export/download features. Do not publish files based solely on old completion records when mappings or access conditions remain unverified. Incident scope, RTO, and RPO shall be finalized separately per data type and business need.

- **Primary enforcement:** recovery procedure and services owning state requiring reconciliation.
- **Supporting:** data store, file store, authorization system, key management, and operations.
- **Acceptance:** run recovery drills covering revoked permissions, running jobs, and unpublished files; check data, access, and elapsed times against finalized targets.

**RTO** is recovery time objective; **RPO** is maximum acceptable data loss measured in time. Without defined measurement milestones and incident scope, these two terms are insufficient to accept recoverability.

## 10. Linking Technical Responsibilities to Team Responsibilities

After allocating to components, the project must designate who maintains those obligations. A simple responsibility table or RACI can be used if appropriate, while distinguishing software behavioral responsibilities from human responsibilities.

| Scope | Primary Accountable Role in Example | Coordinating Parties |
|---|---|---|
| Read/export permission semantics and tenant isolation | Team owning document business domain. | Identity/policy team, testing, and architecture. |
| API–job–worker–file contract | Team owning export flow. | Queue, data, and storage platform teams. |
| Identity, secrets, and service access configuration | Teams owning corresponding platforms. | Application team defining truly needed permission scope. |
| Event emission and full-flow traceability | Application team for event content; logging team for collection and protection paths. | Assigned role confirming cross-cutting requirements have sufficient evidence. |
| Recovery and service reopening | Designated recovery coordinator role. | Data owners, authorization system, keys, application, and operations. |

The table must be made concrete with actual project focal points. “Shared responsibility” without someone resolving gaps, approving changes, or tracking evidence easily leads to oversights.

If a component is externally provided, clarify what the consuming organization must configure and verify. For example, a storage repository with a private-access feature does not guarantee files stay private if deployment config enables public access. Service contracts can be one evidence source, yet do not replace verifying configuration and integration owned by the project.

## 11. Verifying Responsibility Allocation

### 11.1. Component Tests and Integration Tests Complement One Another

Component tests focus on local contracts: API distrusts self-asserted tenant, worker rejects invalid records, file store accepts only permitted identities, or policy evaluates a permission combination accurately.

Integration tests trace end-to-end invariants: valid user creates job, worker processes exact scope, file publishes properly, permissions change, and download path reacts properly. Passing all local tests can still miss mapping bugs between job records and result files.

### 11.2. Illustrative Acceptance Scenario

```text
Given:
  U belongs to tenant T-A and is permitted to export document D-1.
  U lacks permission for document D-2 belonging to tenant T-B.
  Worker uses a machine identity capable of reading data to perform tasks.

When:
  U requests exporting D-1.
  A message or reference is altered to inject D-2 into the job.

Then:
  Worker detects record/scope violates contract.
  D-2 is not included in any published file for the job.
  No partial file containing unauthorized data exists for users to download.
  Trail links U, worker identity, job, and processing outcome.
```

A corresponding success case is needed to prove legitimate flows work. Other cases should cover permission changes while queued, stale permission caches, duplicate messages, bypassing expected API paths, temporary files, policy errors, log errors, and restoring old backups.

### 11.3. Recording Evidence and Limits

A traceability matrix should connect risks, requirement IDs, enforcing components, owners, and evidence. For instance, cross-tenant access risk links to REQ-COMP-02, worker steps, and job-tampering test results.

Evidence must record software version, configuration, policies, data, and tested failure conditions. “Called permission-check function” or “enabled encryption” is insufficient to prove protection outcomes. Passing a finite test suite also does not prove all possible abuse paths have been eliminated.

When changing components or interfaces, re-evaluate affected obligations. For example, replacing a download API with time-limited links shifts enforcement points and revocation capabilities; replacing a worker must not break initiator linkage; splitting a data store can shift trust boundaries and permission attribute sources.

## 12. Common Allocation Errors

| Error | Gap Created | Fix Direction |
|---|---|---|
| “The gateway already secures all requests.” | Missing resource permission checks and alternate entry paths. | Define identity contracts and enforcement points at business actions. |
| “We have a policy service so services don't need to care about permissions.” | Decisions evaluated yet not applied properly before returning data. | Pinpoint decision points, enforcement points, and decision scope. |
| “Workers are internal so they are fully trusted.” | Broad machine privileges override initiator limits. | Check records, delegation, and business scope in asynchronous flows. |
| “A private file store is enough.” | Download API or links can serve files to wrong people. | Allocate repository protection and download authorization separately. |
| “Logging is the logging team's responsibility.” | Components emit insufficient events or emit sensitive data. | Separate event generation from ingestion, protection, and querying. |
| “Backups belong to infrastructure so app stays out.” | Data restores with wrong permissions, jobs, or publication states. | Set recovery criteria together with data owners and state-owning services. |
| “All components share responsibility.” | Unclear where blocking occurs, who owns it, or where evidence lives. | Record concrete obligations per step and end-to-end requirement trackers. |

## 13. Applied Exercise

The system adds document ingestion from a partner. The partner sends a notification with a batch ID; the intake API creates a job; a worker fetches the file, validates, saves documents, and updates the search index. Duplicate notifications may arrive and mid-process failures can occur.

Perform the following steps:

1. Draw components and data flows, marking where trust boundaries are crossed.
2. Determine who authenticates the partner, who decides the tenant, and who verifies allowed file download sources.
3. Allocate responsibilities for validating input content, preventing duplicate processing, saving documents, publishing results, and updating the search index.
4. Write contracts for notifications and job records, stating authoritative sources and handling when claims conflict.
5. State requirements for permissions revoked while a job is queued, file-fetch failures, log failures, and recovery after partial processing.
6. Build a matrix linking at least three risks to requirements, enforcing components, owners, and verification evidence. Add one valid case and one denied case for each applicable requirement.

A complete result explains what each component must trust, verify, protect, and how it reacts when conditions are unmet. Clarity at those junctions turns security requirements into responsibilities that can be implemented, tested, and maintained across the development lifecycle.
