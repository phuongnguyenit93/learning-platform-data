# Trust Boundaries in DFDs

## 1. Trust Boundaries Help Ask the Right Security Questions

A **trust boundary** is a location where data, requests, or execution privileges cross a change in trust assumptions, identity, authorization, or control responsibility.

In a **DFD — Data Flow Diagram**, trust boundaries help the design team spot places where data or permissions must not continue to be trusted simply because they were accepted at an earlier step.

For example, a browser sends a customer ID and tenant ID to an API. The API must not treat those values as proof that the caller has permissions for that customer or tenant. When the API creates a job for a worker, the worker's technical privileges also do not automatically authorize performing whatever the user requested.

In security requirements design, the analytical chain should be:

**Data flow → change in trust assumptions → threat → security requirement → enforcement point → verification criteria.**

This lesson helps you:

- Identify DFD elements needed for threat modeling.
- Identify physical, administrative, and logical trust boundaries.
- Analyze identity, permissions, and data sources when crossing boundaries.
- Translate outcomes into requirements for authentication, authorization, data, logging, and recovery.
- Maintain the model as architecture and permissions evolve.

Systems, flow IDs, and timeframes in this lesson are hypothetical examples.

## 2. Required Elements in a DFD

A DFD describes how data is created, processed, stored, and transferred. It can be enriched with trust boundaries to support security analysis.

| Element | Role in the Model | Example |
|---|---|---|
| External entity | Source or destination interacting with the system | User, partner, identity provider |
| Process | Transforms data or makes decisions | API, business service, worker |
| Data store | Stores data for later access | Database, file store, durable queue |
| Data flow | Represents data moving in a defined direction | Request, response, token, file, job |
| Trust boundary | Marks a shift in trust or control authority | User device to backend; user to service identity |

Notations may differ across tools. What matters is consistent legends, meaningful names, and accurate flow directions.

### 2.1. "External" Depends on Model Scope

An identity provider may be an external entity in an application overview DFD. When analyzing the login flow in detail, it may be modeled as multiple internal processes and data stores.

Likewise, an internal service can be an external entity relative to the scope under examination. "External" in a DFD does not automatically mean insecure, and "internal" does not automatically mean fully trusted.

Explicitly document scope so readers know which components are decomposed and which are treated via contracts or assumptions.

### 2.2. Flows Must Describe Security-Meaningful Data

Names like "request" or "data" are usually too generic. Capture the primary data and meaning:

- Identity or session information.
- Tenant ID, object ID, action, and filters.
- User-uploaded files.
- Jobs containing data references and processing intent.
- Business results, download links, or status.
- Logs, error information, and recovery data.

Requests and responses can carry different trust assumptions. When they affect analysis, draw two separate directional arrows rather than one generic "communication" arrow.

### 2.3. DFDs Differ from Deployment Diagrams

Deployment diagrams show which machine, network zone, or account hosts a service. DFDs show which data moves through which processing and storage components.

Both diagram types complement each other. An internal network link can still carry user-controlled data. Two components on different machines do not necessarily create a new permission boundary; a single process may handle data for multiple tenants with critical logical boundaries.

Do not draw only subnets, firewalls, and servers and assume data flows are adequately modeled.

## 3. When Does a Trust Boundary Exist?

A noteworthy boundary appears whenever one or more of the following answers change:

| Aspect | Question |
|---|---|
| Data source | Who can create or alter data before the recipient uses it? |
| Identity | Who is authenticated, by what mechanism and authority source? |
| Privilege | Does the recipient hold broader or different privileges than the sender? |
| Decision authority | Who is authorized to approve an action or policy? |
| Administration | Which team, organization, or provider controls the component? |
| Data scope | Which tenant, user, environment, or classification level does data belong to? |
| Interpretation | Is data used as text, command, query, path, or executable content? |
| Time | Do current permissions and conditions still match when the request was created? |

Not every shift requires drawing a separate box if it makes the diagram unreadable. You can use boundary IDs and an explanatory table. Significant shifts must be recorded and assigned an accountable owner.

### 3.1. Device and User Boundary

User devices can be controlled by the user or other software. Hidden UI fields, read-only fields, and JavaScript logic are insufficient bases for the backend to trust permissions, tenant, or business state.

The server must establish identity from verified sources and enforce permissions on specific actions, objects, and data.

### 3.2. Boundary Between Service Identities

An API and a worker may belong to the same development team yet use different privileges. The worker can read broad data to serve many jobs; the requester is authorized for only a subset.

When a request moves to a worker, distinguish:

- Which service is the worker?
- Who initiated the job?
- Which data is the job permitted to act upon?
- Must permissions be re-checked at execution time?

Authenticating the worker answers only part of the executor question. It does not prove the requester is authorized to receive the outcome.

### 3.3. Tenant and Object Boundary

In multi-tenant systems, data may reside in the same database or process. The tenant boundary still exists logically.

A client-supplied tenant ID does not prove membership. An unguessable object key also does not replace authorization checks. Model how the system binds identity to tenants and objects.

### 3.4. Data Interpretation Boundary

A file that has passed through an API and been saved in an internal store can still contain user-controlled content. When a worker parses the file or a browser renders it, the data enters a new interpretation context.

Examine whether content can become:

- Query or command parameters.
- File paths or resource names.
- Document templates or active content.
- Inputs to a parser holding access to other resources.

Downloading a file from an authenticated store does not prove its contents are safe for every usage.

### 3.5. Administrative and Environmental Boundaries

Applications, storage services, and management systems may be controlled by different teams. Data copied to test environments, support tools, or new providers may encounter different access, retention, and observability policies.

Define each party's responsibilities, trusted configuration sources, and evidence for inherited controls.

## 4. Trust Boundaries Are Not "Safe" vs. "Dangerous" Labels

### 4.1. Trust Must Bind to Specific Properties

You may trust that a message came from an authenticated worker, yet lack grounds to trust that the job content is still authorized or valid.

You may trust the integrity of a file in storage, yet not trust that its contents are safe to render directly in a browser.

A useful note should state clearly:

> Which property is trusted, verified by which source, within what scope, and what must still be checked?

### 4.2. Encryption Does Not Erase Boundaries

Transport encryption and mutual authentication protect the channel and identities per design. The recipient still needs to validate permissions, content, state, and intent.

Two services connected over a protected channel can still exchange over-privileged requests, wrong-tenant data, or stale messages. Trust boundaries still require analysis.

### 4.3. Drawing a Boundary Does Not Create a Control

Boundary lines on a DFD are tools for identification and discussion. Protective effectiveness comes from requirements and mechanisms enforced at the right locations.

For each boundary, the team should record:

1. Data crossing it.
2. Known and unknown properties.
3. Possible threats.
4. Requirements to enforce.
5. Enforcement point, accountable owner, and verification method.

A diagram alone without these outputs is insufficient to support implementing security requirements.

## 5. Illustrative DFD: Support Portal with Attachments

### 5.1. Scope and Assumptions

Consider a support portal serving multiple businesses. Each business is a tenant. Users sign in, create support cases, and upload attachments. A worker processes files asynchronously.

Illustrative scope includes:

- Browser and authentication results from an identity provider.
- Support API, queue, and worker.
- Case store and file store.
- Permissions over cases, files, and jobs by tenant.

Chosen architectural assumptions:

- API and worker use different service identities.
- Data stores have dedicated access policies and assigned administration.
- Users download files via the API; there is no direct public download path from storage in this design.
- File contents originate from users and must still be treated as untrusted input when read back by the worker.
- Key sources, auth config, logs, backups, and admin routes need further decomposition; these are noted later.

Regions on the diagram represent trust domains to analyze in this scenario. They are not subnet diagrams and do not assert that every organization partitions domains identically.

### 5.2. Flow Diagram

```mermaid
flowchart LR
    subgraph A["Domain A: user device"]
        E1["E1: Browser"]
    end
    subgraph B["Domain B: identity provider"]
        P0(["P0: Authentication"])
    end
    subgraph C["Domain C: application API"]
        P1(["P1: Support API"])
    end
    subgraph D["Domain D: background processing"]
        D1[("D1: Durable queue")]
        P2(["P2: File-analysis worker"])
    end
    subgraph E["Domain E: storage"]
        D2[("D2: Support cases")]
        D3[("D3: Attachments")]
    end
    E1 -->|"F1: Login data"| P0
    P0 -->|"F2: Auth result"| E1
    E1 -->|"F3: Session, case, file"| P1
    P1 -->|"F4a: Case commands and queries"| D2
    D2 -->|"F4b: Case data"| P1
    P1 -->|"F5a: File write or read commands"| D3
    D3 -->|"F5b: File content and metadata"| P1
    P1 -->|"F6: Reference job"| D1
    D1 -->|"F7: Job payload"| P2
    P2 -->|"F8a: File read request"| D3
    D3 -->|"F8b: File content"| P2
    P2 -->|"F9: Result and status"| D2
    P1 -->|"F10: Response or file"| E1
```

P0 is represented as a process to show the authentication flow. Actual protocols may involve multiple steps; detailed models must depict security-relevant steps, configuration sources, and result verification methods.

The diagram focuses on primary data contents. Technical acknowledgment messages are omitted here; retry, duplicate-delivery, and failure behaviors still require analysis if they affect permissions or state.

### 5.3. Flow Table and Assumptions to Check

| Flow | Data or Meaning | What the Recipient Must Verify |
|---|---|---|
| F1 | Data supporting login | P0 verifies per selected protocol; do not log secrets |
| F2 | Authentication result passing through user device | Application must verify result per protocol; passing through browser does not make data inherently trustworthy |
| F3 | Session, case content, tenant ID, object ID, file | P1 verifies identity, tenant, permissions, structure, and input limits |
| F4a | Case commands and queries | Data used in commands must not alter operation structure beyond design; permissions and tenant scope must be enforced |
| F4b | Cases and metadata from store | P1 restricts fields and objects before returning to caller; stored data is not inherently safe to display |
| F5a | Request to store or fetch file | Bind file to case, tenant, principal, and permitted action; never use filename as permission |
| F5b | File content and metadata | P1 checks authorization before returning data; permission-relevant metadata must come from authoritative sources |
| F6, F7 | Job containing references and processing context | Control publishers, integrity, delegation scope, validity, and duplicate handling |
| F8a, F8b | Worker fetches file by reference | Worker fetches only permitted object; parser treats content as untrusted input |
| F9 | Analysis result or status | Update only exact case, tenant, and job version; prevent stale results from overwriting newer state improperly |
| F10 | Content for browser or downloadable file | Restrict outputs, rendering mode, content type, and download permissions; never auto-execute user-submitted content |

### 5.4. Boundary Catalog

| ID | Boundary | Key Shift |
|---|---|---|
| TB-01 | User device ↔ auth source | Device-submitted data becomes input to authentication decisions |
| TB-02 | Browser → API | Caller-controlled requests enter a process holding business privileges |
| TB-03 | API → queue → worker | Request shifts to background execution under a service identity with delay and different privileges |
| TB-04 | Process → data store | Processor uses storage privileges; requires tenant, object, and command restrictions |
| TB-05 | File content → parser or browser | Data is interpreted in a context that can trigger unintended behavior |
| TB-06 | Tenant A ↔ tenant B in shared data | Logical isolation exists even without separate networks between tenants |

TB-05 and TB-06 may not align with separate boxes on the diagram. An accompanying explanation table prevents readers from overlooking logical boundaries inside processes and stores.

## 6. Analyzing a Flow Crossing a Trust Boundary

### 6.1. Identifying the Authoritative Source for Each Attribute

For F3, a request might contain:

```json
{
  "tenant_id": "tenant_demo_A",
  "case_id": "case_demo_104",
  "attachment_name": "attachment_demo.txt",
  "requested_action": "analyze"
}
```

This is hypothetical data. These fields express a request; they do not prove permission.

Determine separately:

- Caller identity comes from a verified session or authentication result.
- Caller's allowed tenants come from a server-side permission source.
- The case's actual tenant comes from authoritatively managed data.
- File-to-case binding is enforced by the system.
- Permitted actions are decided by current policy.
- Filename is display data or constrained input only, never directly an execution path.

A verified attribute can support subsequent steps within appropriate scope. Never lump all fields into one generic "request is trusted" state.

### 6.2. Distinguishing Source Authentication from Action Authorization

At TB-03, the queue may accept messages only from an authenticated API. That alone does not prove:

- The message followed a valid permission check.
- References in the message belong to a valid tenant.
- User permissions have not been revoked.
- The job has not expired or already completed.
- The worker is allowed to update results on the named object.

Bind service identity, initiator, data scope, and decision timing. The system must never let a worker's broad privileges turn every reference in a message into authorization to execute.

### 6.3. Re-Checking at Appropriate Times

Asynchronous flows introduce a gap between request acceptance and action execution. During that gap:

- User permissions may be revoked.
- A case may change tenant through a valid workflow.
- A file may be replaced with another version.
- A job may expire, be canceled, or already finish.
- Policies may change.

The design must specify which checks occur at queuing, execution, and result delivery. Versioning, immutable references, states, or suitable synchronization may be used; the outcome must satisfy chosen requirements.

Do not rely solely on one initial check at the start of a flow to assume permissions remain valid indefinitely.

### 6.4. Analyzing Return Data Too

Trust boundaries are two-way. Data from stores or other services may include previously entered user text, inaccurate metadata, or content unsuitable for the rendering target.

For example, data in F4b comes from a real system record, yet its description field remains user-controlled. Prior to F10, the application must restrict fields, encode appropriately for the display context, and prevent content from triggering unintended execution.

For files, specify whether they are downloaded as files, how they are displayed, whether they contain active content, and which execution scope applies. One validation step on upload does not replace downstream interpretation constraints.

### 6.5. Error, Admin, and Recovery Paths

Detailed models must add flows capable of bypassing the main path:

| Additional Flow | Questions to Analyze |
|---|---|
| Auth config and verification keys | Who can alter authoritative sources, policies, and keys; how are changes confirmed? |
| Admin privileges | Who can read directly, switch tenants, or open storage permissions? |
| Logs and traces | What data transfers to observability systems, and who can read it? |
| Temp files, copies, and indexes | Do they preserve the same protection scope? |
| Backups and recovery | Can old permissions, deleted data, or stale jobs return? |
| Integrations and support tools | Are there copies or handling endpoints outside the initial model? |
| Test environments | Does real data enter environments governed by different policies? |

If excluding a flow from scope, document the rationale, assumptions, and who owns evaluating that part. "Not in the diagram" does not mean zero risk.

## 7. From Boundaries to Threat Scenarios

A scenario should state actor, path, precondition, unwanted event, and consequence.

Example:

> A tenant A user swaps the case ID in F3. If P1 only verifies the session without checking the case's tenant, the user can read or attach files to a tenant B case, causing data exposure or business corruption.

The table below illustrates moving from boundaries to control objectives:

| Boundary | Scenario | Control Objective |
|---|---|---|
| TB-02, TB-06 | Alter tenant or case ID to read out-of-scope data | Enforce permissions by action, tenant, and object |
| TB-03 | Job contains references outside initiator's permissions | Bind delegation scope and validate at execution |
| TB-03 | Duplicate job delivery overwrites newer results or mishandles state | Validate freshness, version, and idempotency rules |
| TB-04 | Broad storage permissions create read paths bypassing API | Restrict storage identities and audit direct paths |
| TB-05 | File causes parser to consume excessive resources or behave outside design | Restrict inputs, resources, privileges, and processing environment |
| TB-05 | Case content interpreted by browser as active content outside design | Generate context-appropriate output and restrict display modes |
| Observability flow | Logs copy data or secrets into a broader-access store | Log only needed events and protect logs |
| Recovery flow | Stale state revives revoked permissions or canceled jobs | Apply current policy before opening service |

Not every flow crossing a boundary carries equal risk. Assess data sensitivity, reachability, recipient privileges, impact scope, and evidence of existing controls.

A single flow can also relate to multiple threats. Authentication, authorization, data validation, and resource limits must be analyzed per objective.

## 8. Specifying Security Requirements by Trust Boundary

A requirement should state:

> For [flow and boundary], when [condition], [component] must [behavior]. Scope or limits are [objects, data, time, resources]. Evidence includes [outputs]. Passes when [observed outcome].

The requirements below illustrate converting a DFD into specifications. Thresholds are hypothetical choices requiring evaluation against business needs and system capacity.

### 8.1. Authentication and Authorization

**TB-AUTH-01 — Identity Verification at API.** Prior to processing F3, P1 must verify the session or authentication proof per chosen protocol, including authoritative issuer, audience, validity, and authenticity. Client-asserted role or tenant fields must never serve as the sole basis for granting access.

**Verification:** test invalid, expired, wrong-issuer, or wrong-audience sessions; tamper with tenant or role in requests. Non-compliant cases must be rejected before returning data or creating jobs.

**TB-ACC-01 — Object- and Tenant-Level Authorization.** Every read, edit, attach, and job-creation operation must verify identity, action, tenant, and object against authoritative sources. Batch, search, pagination, and relation-expansion APIs must not return out-of-scope data.

**Verification:** use mock tenants and accounts, swap object IDs, mix cross-tenant objects in one request, and attempt using read privileges for write actions. Inspect response bodies and auxiliary metadata that could leak unauthorized data.

### 8.2. Delegation to Worker

**TB-JOB-01 — Binding Jobs to Permitted Scope.** F6 and F7 must carry job ID, initiator, tenant, action, resource reference, target version, and expiration. Permission to create or modify messages must be restricted to designated identities. P2 must verify origin, structure, validity, resource relationships, and action scope prior to execution.

Technical privileges of P2 must never replace business-authorization checks. Payloads lacking sufficient basis must be rejected or held unexecuted per defined workflow.

**Verification:** test messages from unauthorized sources, wrong tenants, out-of-scope references, mismatched file versions, expired payloads, and missing fields. Verify duplicate handling by job ID and state rules to prevent duplicate outcomes or unauthorized overwrites.

**TB-TIME-01 — Enforcing Permission Changes in Asynchronous Flows.** Within at most 5 minutes of the authorization system accepting a valid revocation decision, P1 and P2 must stop creating or delivering results violating that revocation. This rule must cover queued jobs, running jobs, and existing sessions.

**Verification:** revoke at staggered intervals, reuse old sessions and cached permission records; log intake timestamps, worker decisions, and final outcomes. Submitting decisions to the authorization system needs a separate target if measuring end-to-end time from the business event.

### 8.3. Data and File Parsing Environment

**TB-FILE-01 — Restricting Input Interpretation.** P2 processes only approved file types and features required by the business. Here, input file size is capped at 10 MiB; if decompressing or extracting, total output must not exceed 100 MiB; each job uses at most 256 MiB memory and 60 seconds processing time.

Exceeding limits must halt or reject with a clear status, never marking success. File contents must not specify commands, network destinations, or resources outside the processing environment's granted scope.

**Verification:** use mock valid-type, invalid-type, oversized, output-bomb, and timeout-inducing files. Observe enforced limits in the worker environment, resource permissions, and failure outcomes. Confirm typical valid inputs still meet business needs.

Thresholds alone do not prove a parser is safe. Combine feature restriction, least privilege, dependency management, and error monitoring per design.

### 8.4. Storage and Output

**TB-STORE-01 — No Storage Bypass Paths.** P1 and P2 use distinct identities scoped to required storage actions. Users must not access the file store via public routes or direct paths bypassing designed permission checks. Admin privileges and break-glass support require separate scope, approval, and audit trails.

**Verification:** test user, API, and worker identities across operations; inspect direct paths, read replicas, and configuration permissions. Do not infer every store is correct from a single test on the primary database.

**TB-OUT-01 — Context- and Permission-Appropriate Output.** F10 includes only authorized fields and objects. Files and user-originated content must be returned or rendered as designed, never becoming unintended executable content. New fields in storage models must not automatically appear in responses.

**Verification:** cross-check response contracts, nested fields, error messages, and download routes; test synthetic markup payloads across rendering contexts. Inspect actual payloads reaching the browser, not just UI masking.

### 8.5. Logging and Recovery

**TB-LOG-01 — Tracing Decisions Across Boundaries.** Events for accepting or denying requests, creating or executing jobs, and returning results must record correlation ID, identity, authoritative tenant, action, relevant object, timestamp, and outcome. Logs must not contain tokens, full file contents, or unnecessary private data.

Log producers must be controlled; read, edit, and delete permissions on logs must be assigned. User-supplied values must not forge log event structure or identity.

**Verification:** generate synthetic success, denial, and error event chains; reconcile correlation across API and worker, test payloads with delimiters or invalid data, and verify log-store permissions.

**TB-REC-01 — Preserving Boundaries During Recovery.** Before reopening data or running jobs from a restored state, the system must reconcile against valid policy sources for tenants, permissions, revocations, cancellations, and deletions. Without sufficient basis regarding current permissions, access must not auto-open using old backups.

**Verification:** restore a backup predating revocation or cancellation, test with sample identities, and observe old jobs. Document policy sources used, reconciliation steps, and service-reopening conditions.

Backups protect certain integrity and availability needs. They do not automatically restore accurate trust boundaries when policies or permission states have changed.

## 9. Verification and Model Traceability

### 9.1. Traceability Matrix

A useful matrix links boundaries to actual data and behavior:

| Boundary or Flow | Key Requirements | Appropriate Evidence |
|---|---|---|
| F2, F3 across TB-01, TB-02 | TB-AUTH-01 | Authentication design, authoritative config, and invalid-session tests |
| F3, F4, F5 across TB-02, TB-04, TB-06 | TB-ACC-01, TB-STORE-01 | Permission policies, object/tenant tests, direct-path checks |
| F6, F7 across TB-03 | TB-JOB-01, TB-TIME-01 | Message contracts, queue permissions, revocation and duplicate-delivery tests |
| F8 across TB-05 | TB-FILE-01 | Processing-environment permissions, limit tests, and invalid-input tests |
| F10 across TB-05 | TB-OUT-01 | Actual responses and rendering-context checks |
| Observability flow | TB-LOG-01 | Event chains, structure, and log-store permissions |
| Recovery flow | TB-REC-01 | Recovery logs, current state, and post-recovery permission checks |

These rows are an illustrative plan, not a report that tests have run.

### 9.2. Checking Scope Completeness

To evaluate a DFD, compare it against authorized real artifacts from the implementation team, such as API catalogs, configurations, data stores, and business flows. The goal is to find mismatches between model and system, not just make a pretty diagram.

Useful questions:

- Does any process read or write without a corresponding flow?
- Does any data pass through logs, exports, or support tools unrecorded?
- Does any recipient hold broader privileges than the sender?
- Does any permission decision rely on caller-asserted data?
- Do responses or errors leak unintended information?
- Do permissions or copies create a path diverging from the main flow?
- Are any assumptions unowned?

When discovering a new path, update the model, boundaries, and requirements. Never drop the path just to preserve the initial diagram.

### 9.3. Evidence Must Match Versions

Records should state:

- DFD version and analysis scope.
- Versions of requirements, policies, and deployment.
- Environment, configuration, and relevant differences.
- Test data, identities, and conditions.
- Expected results, observed results, and discrepancies.
- Executor, reviewer, and follow-up decisions.

For high-consequence boundaries, independent review and deeper threat-based testing may be required. A drawing is not proof that a boundary is enforced; results on one version do not cover another.

## 10. Maintaining DFDs Across the Development Lifecycle

Update DFDs and trust boundary catalogs whenever:

- New components, APIs, stores, or data flows appear.
- Identities, permissions, and policy sources change.
- Tenants, partners, or providers are added.
- Asynchronous processing, caches, or new download paths are introduced.
- Sensitive fields, copies, or usage environments are added.
- Rendering methods, parsers, or content-handling features change.
- Logging, backup, or recovery mechanisms change.
- Incidents or tests disprove old assumptions.

Pair every change with the question:

> Does this change cause any party to receive new data, gain new privileges, trust a new attribute, or interpret data in a new way?

If yes, revisit boundaries, threats, requirements, and evidence. For instance, letting browsers download directly from storage creates a new data path; model its download permissions, lifetime, revocation, and tenant binding.

Not every change requires redoing the entire model. Impact analysis should determine what stays valid and what needs updating.

## 11. Common Mistakes

| Mistake | Consequence | Correction |
|---|---|---|
| Drawing trust boundaries only at the Internet edge | Misses tenant, service, admin, and parsing contexts | Consider shifts in source, privilege, responsibility, and interpretation |
| Giving every microservice an identical boundary | Cluttered diagram with unclear meaning | Specify exact assumptions changing at each boundary |
| Trusting all data on the same internal network | User-controlled data is used out of scope | Trace origin and validate at point of use |
| Assuming encrypted channels remove boundaries | Skips permission and content validation | Separate channel protection from business decisions |
| Assuming authenticating the worker is enough | Worker executes requests beyond initiator's permissions | Bind job and delegation scope |
| Treating tenant in request as permitted tenant | Caller can tamper with the value | Use server-side authoritative permission sources |
| Treating files in internal storage as safe | Parsers or browsers interpret content unexpectedly | Retain awareness of input origin and restrict contexts |
| Checking permissions once for long-running jobs | Stale permissions remain usable after revocation | Specify check points and change-enforcement deadlines |
| Omitting responses from diagrams | Misses excess fields, errors, and returned payloads | Model security-relevant return directions |
| Omitting logs, backups, and admin from analysis | Alternate paths carry broader privileges than main path | Add or assign corresponding detailed models |
| Labeling an entire object "trusted" | One verified property is used to infer all others | Document what is trusted and what still needs checking |
| Treating diagram completion as finished threat modeling | No requirements or verification exist | Link boundaries to scenarios, requirements, owners, and evidence |

## 12. Practical Exercise

A service allows users to upload data tables. The API creates a job, a worker reads the file and writes results to a database, and users can view results and download a report. The system is multi-tenant.

Perform the following:

1. Draw a DFD with external entities, processes, data stores, and directional flows.
2. Label primary data on each flow, including identity, tenant, references, content, and results.
3. Identify device, service, tenant, storage, and data-interpretation boundaries.
4. For each boundary, specify which attributes can be trusted and which must be re-checked.
5. Write three scenarios: cross-tenant access, permission revoked while job is queued, and file contents exceeding processing limits.
6. Write verifiable requirements for those three scenarios.
7. Add log, admin, and recovery flows; find one path that could bypass primary controls.
8. Describe changes needed when allowing direct report downloads from storage, and the new evidence required.

Self-check:

- Does every permission used have a clear authoritative source?
- Is user content treated as trusted once stored?
- Does the worker substitute service privileges for business permissions?
- Have response, error, and alternate paths been examined?
- Can every requirement be traced to a boundary, enforcement point, and observable outcome?

Trust boundaries clarify assumptions needing verification. Their value emerges when each shift in trust or privilege becomes concrete requirements enforced across the data flow.
