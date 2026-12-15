# Secure design review

## 1. Objectives and scope

A secure design review is the activity of evaluating a design to determine whether decisions about architecture, data, identity, and business flows satisfy security requirements. The goal is to detect weaknesses while the design can still be changed at a reasonable cost, while producing decisions and evidence clear enough for subsequent development stages.

A design may use good libraries, clean code, and suitable cryptographic protocols yet still allow cross-tenant data access or fail to revoke file download permissions. These problems usually lie in how the system divides responsibilities and establishes trust relationships.

In the **Secure development** chapter, this lesson focuses on translating information security objectives and threat models into concrete, measurable, verifiable requirements; then using reviews to reconcile requirements against architecture and test criteria. Scope covers authentication, authorization, data, logging, availability, and recovery across the development lifecycle.

After this lesson, learners will be able to:

- Prepare inputs and scope for a productive review session.
- Examine assumptions, trust boundaries, and security invariants.
- Record findings in terms of scenarios, impacts, and requirement gaps.
- Link risks to design decisions, owners, and verification evidence.
- Define acceptance conditions, track findings, and identify when re-review is required.

Metrics in the examples are project assumptions to illustrate how requirements are written. They must be adjusted according to actual data, risk level, and operational capacity.

## 2. What does a secure design review evaluate?

### 2.1. Distinguishing from other activities

| Activity | Primary question | Typical evidence |
| --- | --- | --- |
| Security requirements analysis | What must the system protect and to what extent? | Objectives, invariants, acceptance criteria |
| Threat modeling | Who can do what wrong through which paths? | Assets, data flows, boundaries, and scenarios |
| Secure design review | Does the design enforce requirements and address identified risks? | Architecture, decisions, gap analysis |
| Code review | Is the implemented code correct and secure per the design? | Code and configuration changes |
| Security testing | Does actual behavior satisfy the conditions to protect? | Test results and environment |
| Deployment review | Are effective networking, identities, permissions, and configs correct? | Runtime configuration and probes from appropriate vantage points |

These activities complement one another. A design review does not prove the code was implemented correctly, and a clean scan does not confirm all architectural decisions are sound.

### 2.2. Evaluating both success and failure paths

The design must describe not only what happens when all components work normally, but also when:

- Credentials expire or are revoked.
- The authorization service is unresponsive.
- Requests or messages are delivered repeatedly.
- A worker stops mid-operation.
- Data arrives late or out of order.
- A user loses permissions while a job is pending.
- A vendor or operational account is compromised.
- A component returns success before the effect is durable.

These scenarios help determine whether security mechanisms genuinely govern behavior or merely exist on paper.

### 2.3. Scaling review depth to change impact

Not every change requires the same ceremony. Review depth should be based on:

- Data sensitivity and scope of affected subjects.
- Changes to permissions, identity, or trust boundaries.
- Potential for financial or irreversible impact.
- Degree of third-party dependency.
- Changes to recoverability or observability.
- Novelty and uncertainty of the design.

A minor UI tweak may only need a brief check. A multi-tenant data export feature requires deep inspection of asynchronous flows, data permissions, and file lifecycle, even if the number of new endpoints is small.

## 3. Preparing reviewable inputs

### 3.1. Minimum input package

A useful input package typically includes:

1. Business objectives, actors, and use cases.
2. Existing security requirements, data classification, and invariants.
3. Data flow diagrams with trust boundaries.
4. Authentication, authorization, and object mapping mechanisms.
5. Success flows, error flows, and critical state machines.
6. External components and assumptions about them.
7. Storage, logging, retention, deletion, and recovery design.
8. Open decisions, alternatives, and known risks.
9. Design version, review scope, and owners.

There is no need to wait for every detail to be perfect before reviewing. However, missing information must be recorded as open questions or evidence gaps, never filled in with optimistic assumptions.

### 3.2. Writing invariants before picking products

Example invariants:

- One tenant cannot read another tenant's data exports.
- Every authorization decision relies on a verified identity and a trusted attribute source.
- Duplicate job submissions do not create extra effects beyond business rules.
- Secrets and exported data do not appear in standard logs.
- Rejected tasks do not produce artifacts that can be downloaded without authorization.
- Data past its retention/access limit is no longer accessible per policy.

Saying "use a security gateway" describes a component choice. It does not answer which invariants that component enforces, on which paths, or how it handles failures.

### 3.3. Recording owned assumptions

| Assumption | How to clarify | Consequence if false |
| --- | --- | --- |
| Queue only accepts messages from permitted services | Which identity and sender policies are enforced? | Forged messages can trigger tasks |
| Storage is not public | What permission, proxy path, and config evidence confirms this? | Files could be downloaded outside check paths |
| Tenant is identified accurately | Where does the attribute come from and how is membership verified? | Cross-tenant access |
| Permissions update promptly | What is the cache and maximum revocation delay? | Revoked users retain access |
| Logs contain no exported data | Which log schemas and filtering tests prove this? | Secondary data leakage |

An unverified assumption remains an uncertainty. A review may allow design work to proceed with a concrete verification action, but must not report that condition as satisfied.

## 4. End-to-end example: asynchronous customer data export

### 4.1. Requirements and initial design

A multi-tenant platform lets authorized users export customer data. Because datasets are large, an API creates a job; a worker generates the file and sends a download notification.

Proposed initial design:

- The client sends `tenantId`, filters, and a notification email address.
- The API verifies the user is logged in and places the payload onto a queue.
- The worker trusts the message fields to query the data.
- The file is written to storage; the path contains the tenant ID and job ID.
- A direct download URL is sent via email.
- Logs record the entire request to assist troubleshooting.

This design describes the functional flow well enough but fails to adequately protect data. Questions that must be raised include: who authorizes exporting that tenant's data, what source does the worker rely on to determine scope, what privilege does the URL represent, and what data gets logged?

### 4.2. Data flow to review

```mermaid
flowchart LR
    U["User"] --> A["API and authentication context"]
    A --> P["Authorization check on tenant and data scope"]
    P --> J["Durable job record"]
    J --> Q["Queue"]
    Q --> W["Worker"]
    W --> D["Customer data store"]
    W --> S["Private object storage"]
    W --> N["Notification without sensitive data"]
    U --> G["Authenticated and authorized download gateway"]
    G --> S
    A --> L["Filtered audit"]
    W --> L
    G --> L
```

The diagram illustrates one option after adding control points. It does not by itself prove they are implemented correctly.

Boundaries to inspect include client to API, API to job/queue, worker to data, worker to storage, download gateway to storage, and system to notification service.

### 4.3. Selecting measurable requirements for the example

Suppose the project agrees on:

- Users must be authorized to export data for the specific tenant and field scope.
- Pending jobs must have permissions re-evaluated when processing begins.
- Opening a new download session must reflect permission revocation within at most 60 seconds.
- Exported files are accessible for at most 24 hours per policy.
- Audits contain no file contents or secrets.
- All sensitive state changes must be traceable.

The 60-second revocation requirement applies only to decisions granting new download sessions as stated. Handling an already-started download stream requires a separate requirement; bytes already received by the user cannot be revoked.

Access expiration and physical deletion must be distinguished. If storage retains versions, recovery replicas, or backups, they must be addressed in the corresponding data policy.

## 5. Conducting the review along data and permission paths

### 5.1. Who is the subject, and who is the attribute source?

At each step, determine:

- Human or workload identity.
- Authentication mechanism and credential/evidence lifetime.
- Source of tenant, role, service tier, and data attributes.
- Which entity actually makes the authorization decision.
- Environment and target objects for which credentials may be used.

In the example, `tenantId` from the request is merely a selection to verify. It does not prove the user belongs to that tenant. If a user belongs to multiple tenants, the backend must verify permissions on the active tenant being operated on.

> **SDR-AUTHZ-01:** The job creation API must verify that the user has permission to export data within the requested tenant and field scope. Messages sent to the worker must reference a controlled job record rather than establishing permissions solely from client-declared attributes.

Authorization must not exist only in the UI. Nor should the worker be granted read access to all data and assume every queued message is valid.

### 5.2. Is object binding preserved end-to-end?

A job must be reliably bound to the tenant, initiating subject, approved filters, and data scope. The worker must retrieve context from a controlled source rather than assembling objects from unverified discrete values.

Operations to review include:

- Creating a job.
- Reading job status.
- Canceling or retrying.
- Generating the file.
- Sending notifications.
- Downloading the file.
- Deleting or restoring.

Protection at creation time is insufficient if the status endpoint or file download allows cross-tenant access. Unguessable IDs reduce enumeration risk but do not replace object-level authorization checks.

### 5.3. Do permissions change over time?

Asynchronous flows stretch trust relationships across multiple points in time. The review must clarify policy:

- Is authorization at job creation sufficient for later processing?
- When a subject is locked or loses membership, how are pending jobs handled?
- Is re-verification needed before publishing the file?
- Does downloading the file require current permissions?
- Does authorization caching meet the revocation target?

In the example, pending jobs are re-evaluated upon starting. The download gateway also checks current permissions within the defined revocation latency. Running jobs have a dedicated policy regarding cancellation, completion, and result isolation.

One cannot simply add a check at the start of a request and conclude all subsequent effects reflect the latest permissions. The window between check and use must be evaluated against real requirements.

### 5.4. Is the download URL a path or a form of credential?

A URL containing a token that permits direct download typically acts as a bearer capability for whoever holds the URL. If the URL is forwarded, others may use it depending on system mechanics.

Therefore, ask:

- Is the URL bound to an identity?
- Can an individual URL or job be revoked?
- Does its lifetime meet requirements?
- Where does the URL appear in emails, logs, browser history, or referrers?
- Can proxies or CDNs cache data outside policy?

If the project requires permission revocation within 60 seconds yet chooses direct URLs valid for several hours without an appropriate revocation mechanism, the design has a contradiction. An authenticated and authorized download gateway is one option; any alternative must prove the same requirement.

Do not assume private storage suffices if a URL-issuing path bypasses authorization.

### 5.5. Is data expanded beyond its intended purpose?

The review must trace every data field from source to storage and destination.

> **SDR-DATA-01:** Exported data scope must be determined server-side based on approved permissions and purpose. Sensitive fields must not be included simply because they exist on an internal data object or were requested by the client.

Locations to inspect include temporary files, object storage, queues, audits, tracing, notifications, and backups. Notification recipient addresses must also be controlled so they do not become a channel for exfiltrating data to outsiders.

Logging entire requests may capture sensitive filters, customer identifiers, or free-form input. The design should specify an explicit log allowlist schema rather than merely asking to "mask important data."

## 6. Reviewing state, failures, and abuse potential

### 6.1. Does the state machine protect invariants?

An illustrative state machine for an export job:

```text
REQUESTED -> AUTHORIZED -> RUNNING -> READY -> EXPIRED
                    \-> DENIED
                              \-> FAILED
                              \-> CANCELLED
```

In a real design, state transitions must be explicitly specified, including transition permissions, preconditions, and retryability. The diagram above only shows some main paths.

Questions to answer:

- Can a file be downloaded while only partially written?
- What if a worker crashes after uploading but before updating the job?
- Do duplicate messages produce multiple artifacts or notifications?
- If a job is canceled, can an old worker still finish and publish the result?
- If a file expires, can stale caches or old URLs still be used?

Durable state persistence, locking or versioning mechanisms, idempotency, and pre-publication verification steps may be needed. Do not claim "exactly once" merely because a queue has a message delivery mechanism.

### 6.2. Do dependency failures open permissions?

The design must specify reactions when policy cannot be loaded, audits cannot be written, or identity cannot be verified.

> **SDR-FAIL-01:** Failure or an indeterminate result from a mandatory authorization check must never grant permission to export or download data. The system must return a controlled response and emit signals sufficient for handling.

Fail-closed should be tied to specific actions. Blocking data exports does not necessarily have to block a minimal status page or isolated non-sensitive support functions.

### 6.3. Can authorized users abuse the system?

A legitimate user can still create excessive jobs, export huge datasets, or strain storage. The review should evaluate quotas by tenant, concurrency, size, processing duration, and cost.

Limits must fit business needs and enforcement points. Checking job counts in the UI does not stop direct API calls; a gateway timeout does not guarantee the worker has stopped.

For sensitive data, additional approvals, field limits, or anomaly monitoring may be needed. This must be risk-based rather than applying every control indiscriminately to every feature.

## 7. Organizing reviews and checking design dimensions

### 7.1. Selecting participants for the questions to resolve

A review group typically needs someone who understands the business, the design owner, and development and testing representatives. Operations, data owners, or security specialists participate based on scope and risk.

Roles must be clear:

- The presenter explains the design and open assumptions.
- Reviewers ask questions, verify against requirements, and check consistency.
- The risk owner decides on accepting risk within delegated authority.
- Implementers own making changes.
- Verifiers confirm evidence meets criteria.

One person may wear multiple hats when appropriate, but avoid letting an important assumption be self-certified by its proposer without evidence or necessary challenge.

### 7.2. Reference review sequence

1. Confirm goals, scope, version, and decisions to reach.
2. Read key requirements and invariants before diving into technologies.
3. Walk a success flow across each trust boundary.
4. Re-walk that flow using spoofing, wrong-object, failure, and duplicate scenarios.
5. Review stored, shared, logged, and deleted data.
6. Assess operational privileges, dependencies, and recoverability.
7. Record findings, questions lacking evidence, and remediation options.
8. Finalize owners, verification conditions, and next review triggers.

Inputs should be distributed ahead of the meeting so discussion focuses on decisions. Issues needing deep analysis can be spun off as separate actions rather than guessed on the spot.

### 7.3. Dimensions to review systematically

| Dimension | Design questions | Evidence or output |
| --- | --- | --- |
| Authentication | Where are human and workload identities established; can they be spoofed? | Token, credential, and boundary contracts |
| Authorization | On which actions, tenants, and objects are permissions checked? | Permission matrix and enforcement points |
| Data | Which fields are collected, exported, stored, shared, and deleted? | Data contract and retention |
| Business integrity | Which states are allowed; how are duplicates and races handled? | State machine and invariants |
| Connectivity | How are peers and network destinations verified? | TLS, egress, and allowed-source policies |
| Logging | What is needed for investigation and what must not be logged? | Audit schema, read permissions, and alerts |
| Availability | How are quotas, backpressure, and failed dependencies handled? | Resource budgets and degradation modes |
| Governance | Who changes policies, configurations, and credentials? | Change authorization and audit |
| Recovery | Can restore or rollback reopen old permissions, files, or secrets? | Runbooks and recovery drills |
| Supply chain | Which components are trusted to build and run? | Dependency policy and artifact evidence |

The table prevents missing a dimension, but checking off every row does not prove the design passes. Every answer must tie to concrete components, behaviors, and evidence.

### 7.4. Distinguishing known facts from items requiring verification

Meeting notes should distinguish:

- **Evidenced fact:** appropriate documentation or results already exist.
- **Assumption:** currently relied upon but unconfirmed.
- **Decision:** an option finalized by the responsible authority.
- **Open question:** missing information needed to conclude.
- **Action:** work to be done, owner, and completion criteria.

For example, "private storage" may be a design intent. Only after relevant configurations and access-path tests exist can it be used as implementation evidence.

Do not turn an open question into a passing status just because no one has proven it wrong yet.

## 8. Writing actionable and verifiable findings

### 8.1. Structure of a good finding

A finding should include:

1. ID and title stating the specific issue.
2. Affected design or flow.
3. Scenario and preconditions.
4. Assets, impact, and scope.
5. Missing or unenforced requirement or invariant.
6. Priority level with rationale and uncertainties.
7. Remediation options or decision needed.
8. Owner, due date, and closure evidence.

Do not merely write "need to strengthen authorization security." Implementers must understand who can do what, via which path, and why the current design allows it.

### 8.2. Example finding on download revocation

> **F-EXPORT-03 — Download URL does not meet permission revocation deadline.** The design emails a direct download URL valid for several hours, whereas project requirements mandate stopping new download sessions within at most 60 seconds after permission revocation. If a URL holder loses permission while the URL remains accepted, they can open new download sessions past the required deadline. The design lacks a mechanism proving corresponding revocation. Select a download path checking current permissions or an equivalent option, and define policy for in-progress download streams.

Closure evidence may include the architectural decision, permission cache configuration, and a test: revoke permission at a confirmed timestamp, use the old download path to open a new session past the limit, and verify rejection.

This is an illustrative finding on an example design, not test results from a running system.

### 8.3. Other sample findings in the example

| ID | Gap | Scenario | Direction for remediation |
| --- | --- | --- | --- |
| F-EXPORT-01 | Only checks logged-in status | User selects an unauthorized tenant | Authorize on tenant, action, and data scope |
| F-EXPORT-02 | Worker trusts self-declared payload | Modified message or unexpected sender | Reference controlled job, authenticate source, and check state |
| F-EXPORT-03 | URL outlives revocation target | Revoked user keeps opening download sessions | Design download path and permission lifecycle to meet requirement |
| F-EXPORT-04 | Logs entire request | Sensitive data enters logging system | Minimal log schema and filtering tests |
| F-EXPORT-05 | Canceled job can still publish results | Stale worker finishes after cancellation | Check version/state at publication point |
| F-EXPORT-06 | Post-restore data behavior undesigned | Expired files reappear after recovery | Reapply access state and retention upon restore |

Not every finding requires the same fix. Architecture can be changed, requirements added, operational mechanisms altered, or a capability removed if its risk outweighs its benefit.

### 8.4. Assessing severity based on realistic scenarios

Severity must consider data sensitivity, reachability, exploitation preconditions, tenant scope, and detectability or recoverability.

Do not automatically assign the highest severity just because it relates to "security," nor downgrade it because "it is only a design." An unauthorized data export path can have major impact before much code is written.

When information is insufficient, note the uncertainty and verification action. A risk score does not replace explaining the scenario.

## 9. Converting findings into requirements and architectural decisions

### 9.1. Requirements must describe behavior

Compare:

- Vague: "Add security to the download path."
- Verifiable: "Every request to open a download session must authenticate the caller and check permissions for the job, tenant, and data scope; permission revocation must take effect for new sessions within at most 60 seconds."

Requirements should state rejection cases, failure behavior, measurable bounds, and needed evidence.

Additional requirements for the example:

> **SDR-REVOKE-01:** Decisions to open new download sessions must reflect permission revocation within at most 60 seconds from the revocation timestamp confirmed by the authoritative permission source. Caches and all download-granting paths must obey this limit.

> **SDR-STATE-01:** Only results belonging to a valid execution instance and permitted state may be published for a job. Stale workers must not overwrite a canceled state or republish a file after job expiration.

> **SDR-LIFE-01:** After the 24-hour access window measured from the defined completion timestamp, the system must not grant new download sessions for the file. Physical deletion, replicas, and backups must follow the separately approved retention policy.

> **SDR-LOG-01:** Audits must suffice to identify who requested, who processed, which object, and what outcome, without containing file contents, secrets, or request fields outside the allowlist.

Timestamps and scopes tell testers what to measure. They also force the design to acknowledge boundaries, such as permissions for already-started download streams not being governed by SDR-REVOKE-01.

### 9.2. Architectural decisions explain choices

A decision should record:

- Problem and related requirements.
- Practical alternatives considered.
- Chosen option, rationale, and conditions of applicability.
- Costs, limitations, and residual risks.
- Conditions triggering re-evaluation.

For example, choosing an authenticated download gateway helps satisfy permission revocation but adds load and availability dependencies. The design must address streaming, timeouts, caching, and operations; not merely add a gateway box to a diagram.

Another option may be chosen if it proves the same requirements. The review should evaluate compliance and consequences rather than forcing a product solely out of familiarity.

### 9.3. Traceability matrix

| Risk or finding | Requirement | Decision or enforcement point | Verification evidence |
| --- | --- | --- | --- |
| Cross-tenant access at job creation | SDR-AUTHZ-01 | API checks permissions and writes trusted job context | Tenant A user cannot create or read Tenant B's unauthorized jobs |
| Messages forging unauthorized access | SDR-JOB-01 | Queue authenticates source; worker loads context from controlled job | Forged messages or altered payloads do not expand data scope |
| URL outlives permissions | SDR-REVOKE-01 | Download path checks current permissions | After revocation window, opening a new session is rejected |
| Stale worker publishes results | SDR-STATE-01 | Conditional state transition tied to execution instance | Concurrent cancellation and completion produce no out-of-policy download result |
| File remains accessible past window | SDR-LIFE-01 | Download gate, object lifecycle, and retention workflow | Old files are denied new sessions; deletion is verified within scope |
| Sensitive data leaks into logs | SDR-LOG-01 | Audit schema and filtering across relevant layers | Sensitive test values do not appear in logs or alerts |
| Authorization dependency failure opens access | SDR-FAIL-01 | Failure handling at decision points | Timeout or UNKNOWN never becomes allow |
| Restore reopens data access | SDR-REC-01 | Post-recovery state and policy enforcement | Restored files and jobs do not exceed retention or current permissions |

New IDs such as SDR-JOB-01 and SDR-REC-01 must be fully specified during implementation. Each row needs an owner and an evidence storage location.

The matrix helps spot requirements lacking enforcement points, enforcement points lacking tests, and missed risks. It does not replace analyzing the quality of individual pieces of evidence.

## 10. Review conclusions and residual risk management

### 10.1. Conclusions must bind to scope and version

A conclusion should state which design was reviewed, what was excluded from scope, which findings remain open, and which conditions must be completed before subsequent milestones.

Internal statuses such as these can be used:

- Design meets reviewed conditions; planned implementation evidence is still required.
- Specific sections must be fixed before the defined release milestone.
- Residual risk accepted by an authorized party within scope and duration.
- Insufficient input to conclude on critical sections.

Status names depend on the process. Their meaning must be clear so "reviewed" is not misread as "safe to release."

### 10.2. Risk acceptance is an accountable decision

Risk acceptance requires:

- Affected scenario and assets.
- Reason for not remediating or choosing an alternative.
- Mitigations and detection capabilities.
- Scope, expiration, and termination conditions.
- Authorized owner and monitoring plan.

Reviewers do not automatically hold authority to accept every risk simply because they write the minutes. Authority belongs to the organization's responsibility model and the associated data and business types.

"Will fix later" is not a complete risk decision. Expired exceptions or design changes must trigger re-review rather than auto-renewing.

### 10.3. Finding closure conditions

A finding is only closed per agreed criteria. It may require:

- Design updated and related decisions finalized.
- Requirements having clear acceptance criteria.
- Code and configuration implemented across the right scope.
- Testing or operational evidence passed.
- Residual risk appropriately recorded.

Distinguish "fixed in design" from "verified in runtime." Do not force an early review to hold all implementation evidence, nor use an early conclusion in place of that evidence at release.

### 10.4. Compact minutes template

```text
Review ID:
Design revision:
Scope and exclusions:
Business and data owners:
Security requirements reviewed:
Assumptions requiring validation:
Findings and severity rationale:
Architecture decisions:
Required actions, owners and due dates:
Residual risks and acceptance authority:
Evidence required before release:
Triggers for re-review:
```

Minutes must be clear enough for someone absent from the meeting to understand the issues and decisions. Do not merely save an attendee list or an "approved" stamp.

## 11. Verifying and maintaining reviews across the development lifecycle

### 11.1. Deriving tests from threat scenarios

For the data export example, meaningful tests include:

1. User changes tenant in the request or job ID in the URL.
2. User has read permission but lacks export permission.
3. Changing permissions while a job is pending and while running.
4. Opening a new download session after permission revocation, via both standard and alternate paths.
5. Duplicate messages, worker crashes, and reprocessing.
6. Canceling a job concurrently with file publication.
7. Policy service timing out or returning unintelligible data.
8. Expired file remaining in storage, caches, or restored backups.
9. Storage or proxy configured more openly than intended.
10. Error logs or tracing encountering sensitive test data.
11. Heavy load or many jobs from one tenant.
12. Application rollback or post-incident data recovery.

Test data and infrastructure must stay within authorized scope. Do not use real customer data to prove a leak.

### 11.2. Using the right type of evidence

| Evidence type | Suitable for confirming | Limitations |
| --- | --- | --- |
| Design analysis | Flows and responsibilities make sense; requirements have enforcement points | Does not prove code implements it correctly |
| Unit testing | Predicates, policies, and local state transitions | Does not cover all network paths or integrations |
| Integration testing | API, queue, worker, and storage coordination | Depends on the tested environment and configuration |
| Deployment testing | Effective permissions, network, proxy, and credentials | Requires the right build and test vantage point |
| Recovery drills | Revocation, restore, rollback, and reconciliation | Must be updated when architecture changes |
| Operational observability | Actual behaviors, alerts, and scope | Does not automatically prove every scenario was handled |

A set of mocks does not prove production storage is private. An external test from the Internet does not prove internal workloads cannot bypass the gateway. Evidence must match the requirement's question.

### 11.3. Identifying when to re-review

Changes that commonly require re-evaluation include:

- Adding new data types or user classes.
- Changing identity sources, policies, or tenant models.
- Moving from synchronous to asynchronous processing.
- Adding vendors, queues, caches, or storage.
- Changing URL issuance or data access patterns.
- Adding operational tooling and emergency privileges.
- Changing retention, backup, or recovery procedures.
- Discovering incidents or invalidated past assumptions.

Only the changed areas and affected invariants need review rather than repeating the full procedure. However, watch for indirect effects—for instance, adding a cache may alter permission revocation latency.

### 11.4. Measuring effectiveness without incentivizing hidden findings

Useful metrics include the percentage of requirements with enforcement points and evidence, number of unverified critical assumptions, finding resolution time, and late-stage design defects.

Do not use "zero findings" as the sole quality target. Useful reviews uncover many issues early. Closing items quickly without evidence does not reduce risk.

## 12. Applied exercise

A platform wants to let partners download scheduled order reports. The design includes a schedule-configuration API, a scheduler, an aggregation worker, and storage. Partners can change recipients, and multiple tenants share infrastructure.

Prepare a review covering:

1. Objectives, data, subjects, and at least five security invariants.
2. Data flow diagram with trust boundaries.
3. List of assumptions, evidence sources, and owners.
4. Six abuse or failure scenarios, including permission changes, duplicate messages, and forwarded URLs.
5. Four findings written with full conditions, impact, and closure criteria.
6. Eight requirements with IDs, enforcement points, and verification checks.
7. One architectural decision comparing two realistic options.
8. Conclusion minutes stating scope, actions, residual risks, and re-review triggers.

Results must explain who holds decision authority, where data travels, what preserves invariants under failure, and what evidence confirms the design is enforced. That is how secure design reviews connect security requirements with development, testing, and operations in a traceable way.
