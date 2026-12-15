# Security design review

## 1. Lesson objectives and scope

**Security design review** is the activity of reviewing a design from an information security perspective to answer three questions:

1. Which assets is the system protecting, against which behaviors or incidents?
2. Which architectural decisions enforce security requirements, and upon which assumptions do those decisions rely?
3. What evidence is needed to confirm the design and implementation satisfy the stated requirements?

In the **Security architecture** chapter, this activity focuses on links among risks, architecture, and requirements. Within the scope of learning security requirements, deliverables must not stop at "design looks secure". Reviewers must turn observations into concrete requirements with applicability conditions, acceptance criteria, and lifecycle verification methods.

After this lesson, learners can:

- Define scope and minimum inputs for a review.
- Read data flows, trust boundaries, and threat models to spot missing requirements.
- Specify requirements for authentication, authorization, data protection, logging, and recovery.
- Record findings by risk, assign remediation, and manage exceptions.
- Track a finding from identification through closing evidence.

Numbers in lesson examples are **hypothetical values for an illustrative system**, not default thresholds for every product. Project teams must select and confirm thresholds based on assets, impact, real load, and operational capability.

## 2. Where does design review sit in the development lifecycle?

Design review has value while teams can still change component splits, data flows, and protective mechanisms at reasonable cost. Run it initially once requirements and architectural options are clear enough, then re-review upon significant changes.

A typical activity sequence:

```text
Protection objectives and business requirements
    → Identify assets, risks, and threat scenarios
    → Propose architecture and security requirements
    → Security design review
    → Adjust design, requirements, and test criteria
    → Implement, test, and verify operations
    → Re-review when assumptions or design change
```

Do not wait for a perfect document to hold a review. If critical processing flows are undocumented, "insufficient basis to assess" is a reasonable outcome alongside a list of required info. Never interpret missing information as proof of zero risk.

### 2.1. Distinguishing from related activities

| Activity | Primary question | Typical output |
|---|---|---|
| Threat modeling | What can happen, where, and with what impact? | Threat scenarios, assumptions, risk treatments |
| Security design review | Do the current design and requirements address relevant risks? | Findings, decisions, updated requirements, verification plans |
| Code review | Does code implement chosen mechanisms and rules properly? | Implementation bugs, code fixes |
| Security testing | Under test conditions, does the system violate security properties? | Test outcomes, reproducible defects |
| Operational review | Do real configs, monitoring, and processes maintain requirements? | Config drift, ops gaps, recovery evidence |

Activities complement each other. Good design can still be implemented wrong. Conversely, carefully written code can still execute an authorization design flawed from the start.

### 2.2. Changes that should trigger review

- Adding Internet-facing interfaces or high-privilege user types.
- Adding services, data stores, queues, or third-party integrations.
- Changing identity providers, session creation, or authorization policies.
- Changing multi-customer shared infrastructure models (multi-tenancy).
- Starting to store, export, or share a new sensitive data type.
- Changing key, secret, backup, or deployment-zone management.
- Incidents, test results, or business changes invalidating old assumptions.

Review depth should match change scale and risk. Minor edits do not necessarily require reconvening the whole architecture, yet must check whether accepted security assumptions are touched.

## 3. Preparing sufficient inputs to decide

The most vital input is a clearly identifiable design version. If reviewers inspect different versions, conclusions are hard to use and reconcile with implementation.

| Input | Minimum content needed | Relevance to security requirements |
|---|---|---|
| Scope and design version | Components under review, exclusions, document version | Bounds where conclusions hold |
| Assets and data | Data types, sensitivity, owners, lifecycle | Defines security goals and impact |
| Subjects and permissions | Users, admins, services, third parties | Forms basis for authn and authz |
| Data flows | Sources, targets, protocols, temp storage, queues | Finds where data crosses trust boundaries |
| Threat model | Abuse scenarios, conditions, consequences, assumptions | Ties requirements to concrete risks |
| Existing security requirements | Requirement IDs, text, acceptance criteria | Checks gaps and verifiability |
| Operational plan | Deployment, monitoring, secret management, recovery | Checks if controls survive failures or attacks |
| Prior decisions | Selection rationale, trade-offs, active exceptions | Avoids skipping known risks or repeating decisions |

A **trust boundary** is where data, identities, or actions transition between domains of different trust levels. Examples: browser to API, service calling identity provider, worker reading queue messages, operator accessing secret store.

Sitting on the same internal network does not automatically create equal trust. A compromised service or malformed message can still cause harm across the boundary.

### 3.1. Separating facts, assumptions, and open questions

A design doc might state: "Worker receives valid requests only from API." Split that statement into:

- **Fact to verify:** which components hold permission to send messages to the queue?
- **Assumption:** sender identity is unspoofed and permission configs are not widened unexpectedly.
- **Open question:** when a message processes late, are requester permissions still valid?
- **Potential resulting requirement:** worker must confirm tenant scope and current permissions before exporting data.

Every major assumption needs an owner and verification method. If a false assumption can lead to severe incidents, convert it into an enforced requirement or explicitly record residual risk.

## 4. Who participates and who is accountable?

An effective review needs enough perspectives to assess both business and operational feasibility:

| Role | Responsibility in review |
|---|---|
| Design owner or architect | Explains flows, architectural choices, and updates design |
| Business rep or data owner | Confirms allowed audiences, asset value, and abuse impact |
| Security lead | Challenges assumptions, analyzes threat scenarios, proposes requirements and verification |
| Development engineer | Assesses implementation feasibility and real execution paths |
| Test engineer | Translates acceptance criteria into tests and identifies evidence needed |
| Operations representative | Confirms key management, logs, alerts, incident handling, and recovery |
| Risk acceptance authority | Decides on residual risk within delegated scope |

One person may hold several roles in small teams. Nonetheless, clarify who proposes fixes, who verifies, and who holds risk acceptance authority. Never hand all risk to security by default or assume a dev lead's sign-off suffices in every case.

## 5. Process for conducting a security design review

### Step 1: Lock questions and scope

State clearly the features, data, subjects, and environments under review. List out-of-scope dependencies that still affect conclusions.

Example: reviewing financial report exports covers the request API, file-creation worker, file store, and download API. Email delivery sits outside detailed scope, yet email contents and link-based access rights must still be reviewed because they affect feature security.

### Step 2: Walk flows and trust boundaries

Select key flows: success, denied, dependency failures, retries, and recovery. At each step, ask:

- Which identity is performing the action?
- Which data or prior verification results does this step trust?
- Which assets are read, altered, or disseminated?
- Where are permissions checked and are they still valid at time of use?
- If this step fails, does the system allow, deny, wait, or partially process?
- Who knows what happened and where does evidence reside?

Walking flows uncovers gaps between components. Reviewing boxes in isolation easily misses that the API checked permissions while the worker or file-download path did not.

### Step 3: Cross-check threat scenarios against requirements

For each scenario, confirm:

1. Does the design address that scenario?
2. Which requirement mandates the mechanism exists?
3. Which component enforces it?
4. Do any access paths bypass the mechanism?
5. On which conditions does the mechanism depend?
6. Which tests or operational evidence will confirm effectiveness?

A requirement ID in a table does not prove it was designed and implemented properly.

### Step 4: Record findings and treatment decisions

Each finding must describe the gap, exploit or failure condition, impact, and next action. Avoid generic remarks like "strengthen API security".

Distinguish:

- **Missing requirement:** team has not defined mandatory behavior.
- **Missing design mechanism:** requirement exists without an enforcement point.
- **Vague requirement:** wording exists yet pass/fail cannot be determined.
- **Missing evidence:** design has mechanisms yet lacks verification methods.
- **Unconfirmed assumption:** conclusions depend on unknowns.

### Step 5: Finalize outcome, owners, and verification timing

Reviews must produce actionable decisions: proceed, proceed with specific conditions, or fix before a defined milestone. Each item needs an owner, deadline, and closing evidence.

### Step 6: Track until appropriate evidence exists

Ending the meeting does not close findings. "Design fixed" can be confirmed before "implemented and tested". Records must keep those two milestones separate to avoid overclaiming.

## 6. Turning observations into verifiable requirements

A good security requirement typically defines:

> Under **applicable conditions**, the **accountable component** must perform **mandatory behavior** on **specific objects and scope**; if security conditions fail, **defined denial or error handling** must occur. Compliance is confirmed via **acceptance criteria and evidence**.

Example of an insufficiently clear remark:

> Check permissions strictly when exporting reports.

A more concrete requirement:

> The export job-creation API must take identity and tenant from verified context, check `report.export` permission on the requested dataset before creating the job, and deny if permission cannot be confirmed. Altering `tenantId` in inputs must not change which tenant the caller accesses.

This requirement still needs additions for the worker and file download. Requirement atomicity pinpoints gaps instead of stuffing an entire feature into one long sentence.

### 6.1. Recommended fields in requirement records

| Field | Example |
|---|---|
| ID | SR-AUTHZ-01 |
| Risk source | R-01: accessing another tenant's report |
| Mandatory statement | Every report query must apply tenant from trusted context |
| Enforcement point | Report API and data access layer |
| Conditions and exceptions | Applies to all product users; admin paths have separate reviewed policies |
| Acceptance criteria | Tenant × permission × object test matrix produces right outcomes |
| Verification method | Integration tests, query inspection, and data-store permission configs |
| Owner | Report service development team |
| Evidence status | Not implemented / tested on specified version |

**Measurable** does not just mean percentages or seconds. "All file access paths must check permissions" is verifiable if the team lists all access paths completely and tests each one. Conversely, "100% secure" defines neither scope nor measurement, making it useless criteria.

### 6.2. Avoid locking solutions unnecessarily

Requirements should express properties to protect and needed constraints. Specific products or libraries can be chosen in architectural decisions where appropriate.

For instance, "service accepts calls only from authorized workload identities" describes the goal. Decisions picking an authn mechanism must explain how it satisfies the requirement, including provisioning, rotation, and revocation. If the environment mandates a specific mechanism, record that as a constraint and its source.

## 7. Review content by requirement group

The groups below are lenses for design analysis. Checklists only help when tied to concrete flows and assets; ticking "yes" per item never replaces proving mechanisms coordinate properly.

### 7.1. Authentication, sessions, and service identities

Authentication answers "who is the subject?". Reviews must span the whole identity lifecycle: issuance, usage, renewal, privilege changes, revocation, and access recovery.

Clarify:

- Which system is the trusted identity source? Which component verifies authn proofs?
- Does verification bind proofs to exact issuer, audience, expiration, and usage purpose?
- Which sensitive operations need extra authn or identity re-confirmation?
- How are sessions invalidated when accounts lock, compromise is suspected, or users log out?
- Do services authenticate to each other with distinct identities or share one secret?
- When identity systems or revocation checks fail, what behavior is permitted?

If designs use self-contained tokens, "logged out in UI" does not prove tokens immediately lose validity. Specify how long tokens may continue being accepted and how revocation requirements are met.

**Example requirement SR-SESSION-01:**

> When an account is locked by an administrator, protected report access requests must be denied at latest 60 seconds after the lock state is successfully persisted. Caches or tokens must meet the same bound; if account state cannot be verified, report export and download actions must be denied.

Verification method: create sessions across instances, lock the account, continue calling protected paths, and measure from lock persistence. Also test instances with stale caches and failing status-check dependencies. The 60-second bound is an illustrative choice needing evaluation alongside availability needs.

Never write "supports MFA" and assume all flows are protected. Identify subjects, actions, methods, account recovery paths, and bypass possibilities via other interfaces or protocols.

### 7.2. Authorization and tenant isolation

Authorization answers "what may the subject do on which resource in which context?". An authorization design must describe subject, action, resource, and context attributes completely.

Points to review:

- Are permissions checked per resource or only on a general feature?
- From which trusted sources do tenant and identity come?
- How are permissions enforced across APIs, workers, scheduled jobs, and customer support tools?
- Do authorization cache keys include tenant, subject, and relevant policy factors?
- How are permission changes handled between request intake and resource use?
- Do admin tools have separate paths, permission scopes, approvals, and suitable audits?
- What is the default rule when no matching policy exists?

**Example requirement SR-AUTHZ-02:**

> The worker must check the requester's export permission and job tenant immediately before querying data. If permissions are no longer valid or context cannot be confirmed, the worker must terminate the job without creating a data file.

**Example requirement SR-AUTHZ-03:**

> Before starting each report download, the API must verify the caller holds current permission for the corresponding report and tenant. Caller-supplied job or file IDs are resource identifiers only, not proof of permitted access.

Checking at the start of a long job does not automatically handle mid-flight permission changes. Teams must decide whether jobs run under a start-time permission snapshot or re-check at additional milestones, with clear impacts and limits.

### 7.3. Data, cryptography, and copy lifecycles

Reviews must follow data across its entire lifecycle: collection, transit, processing, storage, export, sharing, expiration, and deletion. Data can also reside in temp files, caches, queues, logs, backups, and observability tools.

Answer:

- Is collecting and storing every field genuinely necessary?
- Which data needs masking, coarsening, or removal from reports?
- How is each transit path protected and the peer authenticated?
- Where do encryption keys live, who may use them, and who manages them?
- On key rotation or loss, how are old data and backups handled?
- Do temp files inherit proper access rights and retention limits?
- To which copies do data expiration or deletion rules apply?

**Example requirement SR-DATA-01:**

> The report file store must deny public access. The report download API is the data-delivery path for product users; worker identities hold write and processing rights only for objects within assigned jobs. Emergency admin rights require separate procedures and audits.

Encryption at rest does not replace authorization. If an app or service identity can decrypt and read everything, an application authorization bug can still leak data.

**Example requirement SR-DATA-02:**

> Export files must stop being served to users 24 hours after successful creation. Active storage objects must be deleted within the following hour; failed deletion jobs must alert and be retried.

This requirement distinguishes **access expiration** from **object deletion**. Deleting from backups requires a separate policy covering retention, access rights, and post-recovery handling. Never claim full deletion if recovery backups still hold data without handling mechanisms.

### 7.4. Logging, auditing, and incident detection

Logs aid investigation and detection, yet can themselves contain sensitive data. Reviews must balance traceability, integrity, access limits, and data minimization.

Questions to ask:

- Which security events must be recorded?
- Can user actions correlate with async jobs and data-store reads?
- Do events include subject, tenant, action, object, outcome, and timestamp?
- Who can read, edit, delete, and configure retention?
- Do logs strip tokens, passwords, keys, and report contents?
- Can user-controlled inputs inject lines or corrupt log structure?
- If the log collector goes down, are events buffered, lost, or operations denied?

**Example requirement SR-AUDIT-01:**

> The system must emit audit events when export requests are accepted, denied, or finished; when download requests are accepted or denied; and when file-transfer outcomes are determined. Events must include timestamp, correlation ID, subject, tenant, action, job or report ID, outcome, and reason code. Never log tokens, access-secret links, or report contents.

"Download permitted to start" differs from "file transfer completed". Name events accurately so investigators do not mistake an authorization decision for proof the recipient got all data.

Designs should not assume auditing always works. For instance, require durable logging of job acceptance before enqueuing; when central audit pauses, use a bounded durable buffer. If the buffer fills, deny sensitive operations and alert. Assess this trade-off alongside load, latency, and availability requirements.

Logging alone does not achieve detection goals. If detecting cross-tenant access is required, specify alert conditions, expected latency, recipients, and how alert pipelines are verified working.

### 7.5. Availability, failure behavior, and resource abuse

Legitimately authorized actions can still be abused to exhaust resources. Reviews must inspect load limits and error mechanisms at both intake and background processing.

For example:

- How many queued and running jobs can one tenant create?
- Do reports cap row counts, size, or generation time?
- Can retries create extra files or duplicate jobs?
- When dependencies stop responding, do timeouts, retry caps, and isolation exist?
- Can a busy tenant consume all workers of other tenants?
- When authorization systems fail, do flows accidentally fall through to allow?

**Example requirement SR-AVAIL-01:**

> One tenant may have at most 2 running export jobs and 20 queued jobs. Limit checks must hold when concurrent requests arrive; excess requests must receive clear rejections without creating hidden jobs.

This limit illustrates a tenant-level policy. Depending on risk, teams may add per-user, per-report-type, or shared-resource caps. UI limits alone fail if APIs accept unlimited requests.

**Fail-closed** means granting no permission to protected actions when required security conditions cannot be confirmed. It does not require halting the whole system. For example, report exports can be denied while public info pages remain operational.

### 7.6. Backup, recovery, and maintaining security policies

Restoring data does not prove secure recovery. Restored copies can bring back old permissions, locked accounts, expired objects, or access configs edited after the backup timestamp.

Reviews must determine:

- Which data, configs, keys, and policies lie in recovery scope?
- Do backups have separate access rights and protective mechanisms?
- Can routine ops accounts alter or delete all backups?
- Do key or identity dependencies make backups unusable?
- Post-recovery, how are revocations, account locks, and data expirations reapplied?
- Who holds authority to return recovered systems to service?

Two common metrics:

- **RPO (Recovery Point Objective):** target bounding data loss, usually expressed as the time gap between recoverable data points and the incident.
- **RTO (Recovery Time Objective):** target bounding time to restore service to agreed operational levels, measured from the start mark defined in the plan.

RPO and RTO are targets requiring verification via clearly scoped drills. Scheduled backups or snapshots alone do not prove they are met.

**Example requirement SR-REC-01:**

> In the defined loss scenario for the report-job metadata store, the system must recover with RPO at most 15 minutes and RTO at most 2 hours from disruption start. Before reopening access, procedures must apply current authorization policies and block serving expired files per real time.

This example also requires determining whether the current permission source is available in the incident scenario. If that source is lost too, establish a separate recovery plan or hold protected functions denied until a trusted source exists.

## 8. End-to-end example: reviewing multi-tenant report exports

### 8.1. Context and initial design

An enterprise platform lets multiple organizations share infrastructure. Each organization is a tenant. Users with `report.export` can request reports holding their tenant's data.

Initial design:

1. Browser sends `tenantId`, filters, and report type to API.
2. API verifies session, checks role, and writes a job to the queue.
3. Worker pulls job, queries data, and writes file to object store.
4. API sends notification with download link.
5. User opens link to retrieve file.

Assets to protect include financial data, user identities, export files, authorization decisions, and audit evidence. Main risks are cross-tenant reads, continued access post-revocation, leaked links, missing audit trails, and re-exposing expired data after recovery.

### 8.2. Intended flow after review

```mermaid
flowchart LR
    U[User browser] -->|Session and request| A[Report API]
    A -->|Verify identity and permissions| P[Identity and policy source]
    A -->|Write job per trusted tenant| Q[Queue]
    Q --> W[Worker]
    W -->|Re-check permissions| P
    W -->|Query with tenant scope| D[(Data store)]
    W -->|Write scoped file| O[(Private file store)]
    U -->|Request download via API| A
    A -->|Read after permission check| O
    A --> L[Audit]
    W --> L
```

The diagram summarizes data direction without depicting every authn or implementation detail. Teams must annotate boundaries: browsers untrusted by API, API and worker using distinct workload identities, data and file stores having concrete access policies, and audit systems holding appropriately separated admin rights.

The illustrative design serves files via an API checking permissions on each download start. If replaced with pre-signed URLs hitting the file store directly, links typically grant access to anyone holding them for the issued duration. In that case, review expiration, leak risk, revocation mechanisms, and fit with current-permission requirements separately.

### 8.3. Traceability table from risks to evidence

| Risk or scenario | Initial design gap | Required requirement or decision | Expected evidence |
|---|---|---|---|
| R-01: tenant A user alters input to read tenant B data | Unclear trusted `tenantId` source and where data filters apply | SR-AUTHZ-01: bind tenant from trusted context at access points | Cross-tenant tests at API, worker, cache, and file download |
| R-02: revoked user still exports or downloads | Permissions checked only at intake | SR-AUTHZ-02, SR-AUTHZ-03, and confirmed cache validity limits | Test revoking rights before worker runs and before download |
| R-03: recipient forwards link to others | Unclear if links are bearer credentials | Files served only via reviewed authn and authz paths | Unauthorized user holding URL is denied; file store denies public access |
| R-04: cannot identify who exported data | Missing audit events across async jobs | SR-AUDIT-01 and correlation-ID propagation rules | Event chain links from request to processing outcome |
| R-05: one tenant exhausts workers | Missing quotas or fairness | SR-AVAIL-01 and corresponding resource allocation | Concurrency tests over threshold, observing impact on other tenants |
| R-06: recovery brings expired files back into service | Expiration policy ran only on live system | SR-DATA-02, SR-REC-01, and pre-reopen check steps | Recovery drill with expired files and revoked permissions |

The traceability table does not replace full requirement text. It helps spot risks lacking requirements, requirements lacking enforcement points, or mechanisms lacking verification plans.

### 8.4. Example of a well-documented finding

```yaml
findingId: SDR-012-F01
title: Worker trusts tenantId in message without binding to requester
designRevision: report-export-v1
riskId: R-01
affectedFlow: Asynchronous report file creation
condition: Message contains tenantId outside requester's scope
impact: Financial data of another tenant may enter export file
requirementIds:
  - SR-AUTHZ-01
  - SR-AUTHZ-02
proposedTreatment: Bind tenant context and check permissions before querying
owner: Report service team
verification:
  - Test message with wrong tenant
  - Test permissions revoked before worker runs
  - Verify query scope and data-store access identity
closureCriterion: Updated design and deployment test evidence
state: OPEN
```

This is an illustrative lesson record. Priority must be set by impact and real conditions, including queue-injection capability, worker permissions, and independent controls. Never assign probabilities or risk scores just to fill out forms.

## 9. Designing verification criteria during the review

Acceptance criteria must specify inputs, initial state, actions, and observable results. Saying "security tested" fails to show which requirement was verified or which cases remain missing.

### 9.1. Combining multiple types of evidence

| Evidence type | What does it confirm? | Limits to understand |
|---|---|---|
| Design and decision records | Intended mechanisms, enforcement points, rationale | Does not prove actual code or configs are right |
| Code and config inspection | Permission check points, query scopes, store permissions | Does not fully reflect runtime and failure behavior |
| Integration testing | Component behavior on concrete flows | Depends on test data quality and scenario scope |
| Concurrency or controlled fault testing | Quotas, contention, stale caches, dependency failures | Requires representative environment and clear metrics |
| Recovery drills | Ability to restore data and preserve policy post-recovery | Valid only within tested scenarios and versions |
| Operational evidence | Real events, alerts, access controls | Does not automatically prove all scenarios are covered |

Evidence should record app version, relevant configs, environment, test data, execution time, expected outcomes, and actual outcomes. Never put real sensitive data into records merely for illustration.

### 9.2. Scenario matrix for report export

| Scenario | Observable result required |
|---|---|
| Authorized user creates and downloads own tenant's report | Report created within scope; audits correlate steps |
| User alters `tenantId` to another tenant | Neither reads nor generates file with other tenant's data; input handling follows API contract |
| Unauthorized user guesses report ID | Content withheld; responses leak no out-of-policy info |
| Message missing or having wrong tenant context | Worker denies before querying data; appropriate event logged |
| Permissions revoked while job sits in queue | Worker denies when checking before query |
| Permissions revoked after file created | Next download start denied per specified validity bounds |
| Authorization check store unresponsive | Never grants via default-allow; follows defined failure behavior |
| Concurrent requests exceed quota | Accepted and running jobs stay within published rules |
| Audit collector stops, buffer then fills | Buffering and sensitive-op denial match design |
| Expired file not yet physically deleted | API withholds file; deletion jobs and alerts run per schedule |
| Restoring backup with expired files and old rights | Expired files stay blocked; current permissions apply before serving |

For denial cases, checking HTTP codes alone is insufficient. Inspect side effects: did the worker query data, were unintended files created, did data enter caches or logs?

### 9.3. A scenario-style acceptance criterion

```gherkin
Feature: Check permissions before processing report export job

  Scenario: Permissions revoked while job is queued
    Given user U in tenant A created job J
    And worker has not started processing J
    And U's report.export permission was revoked and is in effect
    When worker starts processing J
    Then worker rejects J before querying report data
    And creates no report file for J
    And an audit event correlates U, A, and J
    And the event contains no tokens or report contents
```

Scenarios require support from queue-state control and observing queries or side effects in test environments. Never replace permission revocation with a mock always returning "deny" and treat that as evidence real revocation works.

Reviews must also clarify revocation scope: denying a new download cannot recall data a user already downloaded earlier. Stopping open streams or controlling post-export data are separate requirements with separate mechanisms and limits.

## 10. Assessing priority and reaching conclusions

### 10.1. Risk-based prioritization with rationale

Each finding needs evaluation across at least two factor groups:

- **Impact:** which assets are affected, how many tenants or users can be impacted, recoverability, and business consequences.
- **Occurrence conditions:** needed privilege level, access-path exposure, scenario feasibility, and existing independent controls.

Never lower priority merely because "nobody has exploited it yet". Nor treat every documentation omission as identical high risk. Clarify description gaps to know whether only evidence is missing or controls themselves are absent.

If facts are insufficient to assess, record unknowns, verifiers, and deadlines for answers. Release milestones must reflect remaining uncertainty.

### 10.2. Review conclusions must have clear conditions

| Conclusion | When appropriate? | Must accompany |
|---|---|---|
| May proceed at examined milestone | Necessary requirements for that milestone are clear and residual risk handled appropriately | Scope, version, assumptions, items still needing verification at later milestones |
| Proceed with conditions | Unfinished items exist yet can be gated before a defined milestone | Conditions, owners, deadlines, and mandatory evidence |
| Redesign before proceeding | Gaps exceed tolerable risk or break protection goals | Blocking findings, needed changes, and re-review process |
| Insufficient basis to conclude | Missing inputs or unconfirmed decisive assumptions | List of info to add and accountable owners |

Example: "May deploy to internal test environment after updating tenant bindings; must not open export to customers until cross-tenant tests and download-permission checks complete" is an actionable conclusion.

"Reviewed, cleared for release" is overly broad if the review inspected only docs and lacks implementation evidence. Conclusions must state exact milestone and current evidence level.

### 10.3. Managing exceptions and residual risk

Sometimes teams cannot meet all requirements within desired timelines. Exceptions must be decided by an authority matching the risk, based on concrete records.

Exception records should include:

- Unmet requirement and rationale.
- Affected assets, subjects, and environments.
- Residual risk scenarios and potential impacts.
- Interim compensating measures, limits, and monitoring.
- Risk acceptor, remediation owner, and exception expiration.
- Conditions invalidating the exception or forcing re-evaluation.
- Plan to return to compliance and closing evidence.

For example, temporarily limiting a feature to pilot tenants narrows blast radius without fixing cross-tenant read bugs. Interim measures must be evaluated for actual effect.

Risk acceptance does not turn a requirement into "met". Records should keep status clearly as unmet with an active exception. Exception expiration must trigger agreed actions.

## 11. Tracking findings and change control

A reference state flow:

```text
OPEN
  → Assigned owner and treatment plan
  → Design updated
  → Implementation updated
  → Verification evidence present
  → CLOSED
```

If using exceptions, track a separate branch like `ACCEPTED_RISK` with expiration. Status names may vary across projects; what matters is separating design fixes, implementation completion, and effectiveness verification.

Closing conditions should match finding substance. If a finding only required adding an architectural decision, an agreed decision record can be suitable evidence. If a finding involved reading another tenant's data, editing docs alone cannot close deployment verification.

When changes happen post-review, check impact on links:

```text
Architecture or assumption change
    → Affected risks
    → Related requirements
    → Enforcement points
    → Tests and evidence needing updates
```

Example: switching from API downloads to direct pre-signed URLs changes authorization points and revocation effectiveness. Re-evaluate SR-AUTHZ-03, link-leak scenarios, download audits, and expiration criteria. Never keep old conclusions merely because report file contents stayed unchanged.

## 12. Common mistakes

| Mistake | Why conclusions easily err | Improvement |
|---|---|---|
| Reviewing only component diagrams | Misses failure flows, data, and trust-boundary crossings | Walk each flow with subjects, assets, and failure conditions |
| Assuming API gateway handles all security | Workers, direct access, or scheduled jobs can bypass gateway | Identify enforcement points for all access paths |
| Trusting client-sent `tenantId` | Callers can steer data scope | Bind tenant to verified context and check resource rights |
| Checking rights only at job intake | Rights may change before data is used | Specify check points and permission-change policies |
| Using encryption to conclude data is safe | Encryption does not stop over-privileged apps from reading wrong data | Review authz, key management, and delivery paths too |
| Logging everything | Logs become leak vectors and hard to search | Define events, allowed fields, masking, and read rights |
| Having backups equals recoverable | May lack keys, configs, or restore old permissions | Drill restoring both data and security properties |
| Closing findings upon creating tickets | Tickets only record planned work | Close against evidence and agreed criteria |
| Concluding by checklist pass count | Individual items miss interactions and risks | Use checklists to aid flow analysis and tracing |

## 13. Applicable review record template

Even a short record must let non-attendees understand which design was reviewed, what conclusions rest on, and what comes next.

```text
Feature name:
Design version:
Review date:
Participants and roles:

Scope:
Exclusions and dependencies:
Assets and protection objectives:
Confirmed assumptions:
Unconfirmed assumptions:

Reviewed flows:
Related risks and requirements:
Findings:
  - Finding ID
  - Condition and impact
  - Affected requirement / design point
  - Treatment decision and rationale
  - Owner, deadline
  - Closing criteria and evidence

Exceptions and risk acceptors:
Conclusion at current milestone:
Mandatory conditions before next milestone:
Re-review triggers:
Evidence storage location:
```

Never write "no risks" just to polish records. Writing "unconfirmed" is fine, provided an owner and deadline exist to answer the question.

## 14. Applied exercise

Consider the following change to a reporting system:

> To reduce API load, the team wants to send 30-minute pre-signed URLs in emails. Jobs enter the queue in the morning yet may not process until afternoon. Reports hold financial data, and user permissions can be revoked during the day.

Tasks:

1. Identify changed assets, subjects, and trust boundaries.
2. Write at least three abuse or failure scenarios, including link sharing, permission revocation, and delayed job execution.
3. Turn each scenario into a requirement with applicability conditions, enforcement points, and behavior when permissions cannot be confirmed.
4. Propose verification covering both allowed and denied cases.
5. Write a review conclusion with concrete conditions before opening the feature to customers.

Self-check hints:

- Checking permissions at job creation does not prove rights remain valid when the worker runs.
- URL expiration must count from a clearly defined mark; email arrival time is not necessarily link issuance time.
- Link holders might not be the original report requester; evaluate whether "whoever holds the URL has access" fits the data.
- Immediate revocation needs reconciling against continued usability of issued URLs and cache layers.
- Identify who accepts remaining risk if the chosen solution does not fully meet initial requirements.

## 15. Self-checking completeness of review outputs

Before finishing, reviewers should be able to answer:

- Are design, scope, assets, subjects, and trust boundaries clearly defined?
- Does each major risk have a requirement, treatment, or managed exception?
- Do requirements for authn, authz, data, logging, and recovery have clear applicability conditions?
- Does every requirement have corresponding enforcement points and verification methods?
- Have async paths, dependency failures, permission revocation, and recovery been examined?
- Do findings have owners, deadlines, and closing criteria?
- Do conclusions state exact milestones cleared to proceed and remaining conditions?
- Have changes requiring re-review been identified?

A valuable security design review output is a usable traceability chain: **protection objective → risk → requirement → architectural decision → enforcement point → verification evidence**. This chain lets teams know why a control must exist, where it might be bypassed, and what must be checked before trusting requirements are satisfied.
