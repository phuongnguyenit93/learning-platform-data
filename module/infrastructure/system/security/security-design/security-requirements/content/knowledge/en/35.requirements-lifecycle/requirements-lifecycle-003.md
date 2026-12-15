# Abuse Case Workshops: From Abuse Scenarios to Verifiable Security Requirements

## 1. Purpose and Place in the Requirements Lifecycle

A feature can work properly for well-intentioned users while still creating an abuse path. A report export feature helps administrators retrieve their organization's data; that same feature can be abused to download another organization's data, continue downloading after losing permissions, or bulk-exfiltrate data using a compromised account.

An **abuse case workshop** is a structured working session where people who understand the business, design, testing, and operations jointly identify how a feature could be used to cause harm. Outputs must go beyond a list of attack ideas: every significant scenario must lead to a handling decision, security requirements, verification methods, and an owner.

In the security requirements specification module, the workshop bridges information security goals, threat modeling, and development work. It is especially useful when preparing a new feature, changing access permissions, adding data types, or modifying architecture in ways that shift trust boundaries.

After this lesson, learners can:

- Choose a scope and prepare just-enough inputs for a workshop.
- Describe abuse cases with concrete behaviors, conditions, and consequences.
- Distinguish known facts, assumptions, and questions needing verification.
- Convert abuse cases into requirements for authentication, authorization, data, audit, and recovery.
- Maintain links among risks, design, test criteria, and changes throughout the requirements lifecycle.

A workshop is a discovery and specification activity. A good meeting does not by itself prove the system is secure or that requirements have been implemented.

## 2. What Is an Abuse Case and How Does It Differ from a Functional Bug?

### 2.1. From Legitimate Purpose to Harmful Purpose

Use cases describe how a subject achieves a legitimate business goal. Abuse cases describe how a subject with harmful intent exploits functionality, permissions, or processing flows to achieve an outcome contrary to protection objectives.

| Perspective | Example | Question When Writing Requirements |
| --- | --- | --- |
| Legitimate use case | Org A administrator exports A's student roster | Who can export, which data, and when? |
| Abuse case | Org A administrator uses B's job ID to obtain B's data | At which points must the system prevent cross-organization access? |
| Functional bug | Exported file omits a column the user is allowed to view | What are the data conditions and correct output? |
| Operational incident | Worker stops mid-run leaving a job incomplete | Can it resume or recover while preserving correct permissions and integrity? |

A functional bug or operational incident can also enable abuse. For instance, improperly reprocessing a message might grant permissions twice or regenerate an expired file. Workshops must examine this connection rather than focusing solely on input fields with unusual characters.

### 2.2. Distinguishing Abuse Case, Threat, Vulnerability, and Risk

- **Abuse case:** a story with an actor, behavior, execution path, and harmful outcome.
- **Threat:** the possibility of an action or event that can harm an asset.
- **Vulnerability:** a weakness that can be exploited, such as a file download endpoint failing to check resource permissions.
- **Risk:** considers the harmful scenario alongside likelihood and impact in a specific context.

A workshop may uncover an abuse path before knowing whether it exists in the source code. In that case, record "hypothesis to verify" rather than an already-confirmed vulnerability. The team can still specify mandatory behavior so the design does not create that abuse path.

The terms abuse case and misuse case may be used closely depending on the process. Teams should agree on usage at the start of the session, especially whether unintentional mistakes are in scope or only intentional acts. Labels do not replace clearly describing what happens and whom it harms.

### 2.3. Relationship with Threat Modeling and Testing

Threat modeling provides the picture of assets, actors, data flows, and trust boundaries. The workshop uses that picture to deeply discuss abusive behaviors for a specific scope. Findings from the workshop can update the threat model when the team realizes missed paths or assumptions.

Testing later gathers evidence for specified requirements. Workshops do not replace testing, code review, or configuration checks; conversely, findings from those activities can feed new scenarios into the next workshop.

## 3. Choosing a Scope Narrow Enough to Produce Decisions

A scope of "security for the entire platform" is usually too broad for one working session. A good scope attaches to a single flow, change, or set of assets with clear boundaries.

Examples of suitable scopes:

- Creating, processing, and downloading reports containing personal data.
- Inviting members to an organization and changing member roles.
- Recovering an account after losing an authentication factor.
- Granting temporary support access to operations staff.
- Restoring service from backups after a data destruction incident.

Specify start point, end point, roles, data, and environment. For report exports, scope may begin when the API receives the request, go through the queue and worker, and end at serving the download and deleting the export. Examining only the export-button screen misses most of the file's lifecycle.

Items outside scope must still be recorded if they are dependencies. For instance, the workshop may not redesign the identity service, but must state assumptions about how the app recognizes identity, authentication level, and permission revocation. If an assumption cannot be confirmed, create a verification item with an owner.

A scope statement can be written like this:

> This working session examines the per-organization student report export flow, from job creation to file download and expiration. Subjects include organization administrators, support agents, and the worker. The identity service and object storage are dependencies; security conditions the export flow relies on must be confirmed.

## 4. Participants and Inputs to Prepare

### 4.1. Inviting People Who Can Explain Behavior and Take Ownership

| Role | Key Contribution | Questions They Must Answer |
| --- | --- | --- |
| Product or business representative | Legitimate goals, impacts, and exceptions | What causes loss and what minimum functionality must remain? |
| Engineer who knows the design | Data flows, APIs, background jobs, and dependencies | Where do permission decisions and data actually flow? |
| Tester | Boundary conditions, acceptance criteria, and reproduction methods | What must be observed to conclude a requirement passes? |
| Security lead | Guides threat analysis and protection goals | Which scenarios are uncovered or rest on weak assumptions? |
| Operations representative | Observability, incident handling, and recovery | Do controls still work when a dependent service fails? |
| Data or risk owner | Data scope and decisions within authority | Which residual risks are accepted, and by whom? |
| Facilitator and scribe | Holds scope, manages time, and records decisions | Does each conclusion have rationale, output, and an owner? |

One person can cover multiple roles if diverse viewpoints remain preserved. However, a developer does not implicitly hold authority to accept business risk; nor does the facilitator substitute for authorized approvers.

### 4.2. Just-Enough Input Package

Prepare the following beforehand, using diagrams and brief notes where possible:

1. Business goals, success conditions, and sensitive operations.
2. Assets to protect, data types, and owning subjects.
3. Data flow diagram showing APIs, workers, queues, storage, and relevant third parties.
4. Roles, existing permissions, and state transitions like grant, change, expire, revoke.
5. Security goals, existing requirements, and confirmed constraints.
6. Prior incidents or findings directly relevant to the scope, if any.
7. List of assumptions, unknowns, and decisions needed in the meeting.

Do not wait for perfect documentation to start. However, if nobody knows who owns the data or can explain the main flow, the meeting will struggle to produce reliable requirements. In that case, use an initial session to clarify context and schedule resolving gaps.

Use only illustrative data and information authorized for sharing in the session. Describe abuse paths at the level needed for design; any verification actions on live systems must fall within authorized scope.

## 5. Facilitating a 120-Minute Workshop

The following schedule is an example for a scoped business flow. Duration and scenario count should be adjusted to complexity, not treated as a fixed quota.

| Time | Activity | Required Output |
| --- | --- | --- |
| 0–10 min | Confirm goals, scope, and recording method | Agreed scope and protection objectives |
| 10–25 min | Walk through legitimate flow and trust boundaries | Updated diagram, asset list, and assumptions |
| 25–45 min | Individuals propose abusive behaviors then share | Raw scenario list, without premature filtering |
| 45–70 min | Standardize scenarios, merge duplicates, clarify paths | Abuse cases with actor, preconditions, and consequences |
| 70–90 min | Assess impact, likelihood, and certainty | Prioritized list with rationale and unknowns |
| 90–110 min | Turn critical scenarios into requirements and verification | Draft requirements, acceptance criteria, and links |
| 110–120 min | Finalize decisions, owners, and next steps | Action list and completion conditions |

### 5.1. Avoiding Letting Vocal Speakers Dictate Everything

Give everyone quiet time to write ideas before open discussion. Each idea should describe a behavior and consequence, not merely name a technique. The facilitator collects input in turn from business, development, testing, and operations to avoid missing paths known only to one group.

If discussion turns into a debate over technology choices, note the options to evaluate and return to the protection goal. The team must agree on what the system must prevent before deciding which mechanism to use.

### 5.2. Classifying Unknowns to Avoid Stalling the Session

Each unclear detail should be captured in three parts: the question, its impact on decisions, and who will verify it. Example:

> Unknown whether download URLs can be invalidated before expiration. This determines ability to meet revocation requirements. Storage team to verify before locking download design.

If missing information prevents a reliable risk assessment, keep the conclusion provisional. Do not turn failure to prove an abuse path into proof that the path does not exist.

## 6. Asking Questions to Uncover Abuse Paths

### 6.1. Starting from the Harmful Actor's Goal

Ask "who wants to achieve what harmful outcome?" before asking "what tool do they use?". The actor could be an unauthenticated outsider, a legitimate user, a compromised account, a privileged insider, an integration partner, or a controlled workload.

| Lens | Prompting Question | Possible Emerging Scenario |
| --- | --- | --- |
| Identity and authentication | Can account recovery or old sessions be exploited to gain action permissions? | Compromised account keeps using session created before security change |
| Authorization | Is knowing another resource's ID enough to access it? | Downloading another organization's export |
| Business process | Can approvals be bypassed or data swapped after approval? | Approved for A but generates B's report |
| Time and state | What if permissions change between job creation and processing? | Worker uses expired/revoked permissions |
| Data and copies | Does data appear in temp files, logs, caches, or backups? | Primary file is protected but temp copy is read out of scope |
| Resources and availability | Can one subject exhaust resources or impact other customers? | Flooding queue with heavy jobs |
| Audit and detection | Can actions occur without leaving the target subject or org? | Using support privilege but log records only service identity |
| Recovery | Can restoration reactivate permissions or data meant to be invalid? | Restoring old config revives revoked permissions |

### 6.2. Stepping Through Every Trust Boundary

Do not treat all internal system calls as trustworthy. For asynchronous flows, inspect what the API puts on the queue, how the worker validates resources, and how the download endpoint associates the user with the file.

Useful questions include:

- Which data fields controlled by the sender does the receiving component trust?
- Could the worker's technical identity be confused with the requester's business permissions?
- Are permissions checked at request intake or at data disclosure time?
- Are there side paths that bypass the component enforcing the control?
- When the permission service, identity service, or audit channel fails, what does the system do?
- During retries, duplicate handling, or restoring old state, do permission decisions remain accurate?

Do not force every question into a separate new scenario. If multiple questions point to the same path and consequence, merge them while retaining important variants for testing.

## 7. A Sufficient Template for Recording an Abuse Case

A sentence like "hacker steals data" does not help the team design or test. The following template clarifies the behavior chain and assessment basis.

| Field | Content to Record |
| --- | --- |
| ID and name | Short, stable name describing the harmful behavior |
| Related legitimate flow | Function or business step being abused |
| Assets and protection goal | Data, permissions, service, or accountability to preserve |
| Actor and capability | Regular user, privileged user, compromised account, or workload |
| Preconditions | What the actor needs to know, hold permissions for, or reach |
| Behavior chain | Design-level steps sufficient to show the path to consequence |
| Crossed boundary | Organization, resource, role, permission lifetime, or trust zone |
| Consequence | Concrete loss to the business and affected subjects |
| Existing controls and evidence | What is implemented, what is newly designed, what is unconfirmed |
| Assumptions and open questions | Points that could change the assessment |
| Handling direction | Prevent, limit, detect, recover, or other authorized decision |
| Requirements and verification | Requirement IDs, acceptance criteria, and evidence collection method |
| Owner and status | Who finalizes, verifies, approves; what remains open |

Record one primary harmful outcome per abuse case. Attack steps or variants can be shared across scenarios; link them instead of duplicating into hard-to-maintain records.

## 8. Example: Workshop for the Student Report Export Flow

### 8.1. Legitimate Flow and Protection Objectives

Suppose a platform serves multiple organizations. Administrators request report exports, the API creates a job, a worker reads data and writes a file to storage, and users download the file through a content-serving endpoint. Support agents may access only with per-organization approval.

Protection goals include: disclose only permitted data; reflect permission changes; prevent one organization from disrupting others; retain sufficient investigative trails; and recover without reviving revoked permissions.

```mermaid
flowchart LR
    U[User] --> A[Job creation API]
    A --> Q[Queue]
    Q --> W[Worker]
    W --> D[Student data store]
    W --> S[Export file store]
    U --> G[Content-serving endpoint]
    G --> S
    A --> P[Identity and permission source]
    W --> P
    G --> P
```

The diagram shows points to discuss; it does not assume they already check permissions properly. The team must confirm how the organization owning the job, data, and file are bound together.

### 8.2. AC-EXP-01 — Obtaining Another Organization's Report

**Actor:** legitimate administrator of organization A. **Preconditions:** can call the download endpoint and obtains a file or job ID belonging to B. Obtaining this ID is an assumption to examine; hard-to-guess IDs must not serve as the sole basis for access control.

**Behavior chain:** the actor sends a download request referencing B's file. If the download endpoint only checks login state or global export permission, B's content may be returned to A.

**Consequence:** student data exposure across organizational boundaries. **Gap to verify:** whether the download endpoint checks permissions on the resource and actual owning organization, or relies solely on user-supplied parameters.

**Handling direction:** bind jobs, data, and files to the owning organization; check permissions at relevant points; deny unqualified requests; log traceable events without exposing data in errors.

### 8.3. AC-EXP-02 — Downloading After Permission Revocation

**Actor:** someone who previously held export permission or holds previously issued access details. **Preconditions:** a job, session, or download path exists from before the revocation time.

**Behavior chain:** the user creates a job while holding permission. After permission is revoked, the worker still generates the report or the old download path still returns content without re-checking data-granting conditions.

**Consequence:** continued data disclosure after the basis for permission is gone. **Assumptions to verify:** cache lifetime, ability to revoke direct download paths, and running job behavior.

**Handling direction:** define when permissions must be re-evaluated, cap revocation latency across all content-serving paths, and specify behavior when the permission source is unavailable. Handling old files or jobs must not rely solely on UI changes.

### 8.4. AC-EXP-03 — Exhausting Report Export Capacity

**Actor:** an account permitted to create jobs in one organization. **Preconditions:** able to submit many valid requests or requests spanning very large datasets.

**Behavior chain:** the actor continuously submits resource-intensive jobs. Without limits and fair allocation, queues, database connections, or storage capacity can be consumed, preventing other customers from completing work.

**Consequence:** availability degradation, increased costs, or delayed business operations. **Items to verify:** limits per account, per organization, active jobs, and how real work is measured. Rate-limiting a single network address may not reflect the unit needing protection.

**Handling direction:** isolate/allocate resources per organization, cap queued and running work, control output sizes, allow authorized job cancellation, and observe cross-organization impact. Specific parameters require load data and business decisions.

### 8.5. Extending to Audit and Recovery

From the three scenarios above, the team can identify two cross-cutting questions: can we determine who requested, who executed, and which organization the data belonged to; and after recovery, can revoked permissions, download paths, or expired job states be reactivated?

Do not stop at "add more logs" or "have backups." The team needs to specify events, identities, permitted log fields, audit failure handling, permission states post-recovery, and actual recovery evidence. If time runs short, log additional scenarios and assign owners to finish them before the requirement approval milestone.

## 9. Prioritizing Without Creating False Certainty

Workshops must help teams decide what to tackle first, but getting more votes does not mean a risk is larger. Grounding must include assets, impact, reachability, preconditions, and evidence-backed control effectiveness.

| Dimension | Assessment Question |
| --- | --- |
| Impact | How severely does one successful instance affect data, money, service, or accountability? |
| Blast radius | Just one resource, one organization, or multiple customers? |
| Likelihood | How easily can an actor reach the path and what preconditions are needed? |
| Detectability and containment | Can it be spotted in time and further damage stopped? |
| Control effectiveness | Is there enforcement evidence or only a design description? |
| Certainty | Is the conclusion based on observation, confirmed docs, or an untested assumption? |

Separate risk rating from certainty level. "Unclear whether the download endpoint checks tenant" is a lack of evidence; it does not prove risk is low or high. Impact may be high while likelihood still needs verification, making that verification item very urgent.

If the organization uses a matrix or scoring scale, apply it consistently with agreed level descriptions. Do not multiply ordinal numbers and treat the result as quantitative probability or loss. Record reasons so reviewers understand why a scenario was prioritized.

Each scenario needs a clear handling path: redesign to eliminate the abuse path, add or strengthen controls, limit functionality, verify further, or accept residual risk within authority. Confirmed mandatory obligations are not dropped merely due to a low internal priority score.

## 10. Turning Abuse Cases into Concrete Requirements

### 10.1. Moving Through Protection Goals Before Picking Solutions

Conversion chain usable in workshops:

```text
Abusive behavior
  -> Assets and consequences
  -> Protection objective
  -> Mandatory system or process behavior
  -> Acceptance criteria and evidence
  -> Implementer, verifier, and decision milestone
```

For AC-EXP-01, "switching to hard-to-guess IDs" may reduce one way of discovering resources, but does not fully satisfy the goal of disclosing data only to authorized subjects. The core requirement must describe resource- and organization-level permission checks independent of how the subject learns the ID.

For AC-EXP-02, "reducing session lifetime" does not cover already-issued download paths if those paths use a separate mechanism. Requirements must state which content-serving paths must reflect revocation and within how long.

### 10.2. An Illustrative Requirement Set

The time thresholds below are hypothetical for the example and must be confirmed against risk and operational capacity in a real project.

**SR-EXP-01 — Resource-level download permission.** Before serving report content, the download endpoint must verify caller identity and export permission for the organization owning the report. The owning organization must be obtained from system-managed resource relationships, not solely from caller-supplied parameters. If permitting conditions cannot be verified, the endpoint must deny and disclose no report content.

**SR-EXP-02 — Background job permissions.** Before reading data to execute an export job, the worker must verify the job belongs to the right organization and the requester remains eligible to perform the operation. The worker's technical identity must not substitute for the requester's business permissions. Jobs failing conditions must halt with a specified failure status.

**SR-EXP-03 — Revocation effectiveness.** Revocation of export permission must be reflected at all content-serving paths within at most 60 seconds after the change is successfully recorded at the authoritative permission source, for new download requests. This requirement includes previously issued access paths; if active permission cannot be verified, deny the new download request.

This requirement cannot revoke already-downloaded data. If the business needs to terminate open streams too, timing, mechanism, and interruption limits must be specified separately. The overall 60-second limit must account for all related delays, not just token or cache lifetimes.

**SR-EXP-04 — Authentication for sensitive operations.** APIs creating sensitive reports must require authentication evidence meeting the approved assurance level and freshness of no more than 10 minutes. The API must verify the condition itself; a flag from the UI is insufficient. Specific policies on authentication methods and behavior when the identity service fails must have a referenced source and version.

**SR-EXP-05 — Report export audit trail.** Decisions to allow or deny job creation, worker processing outcomes, and content-serving allow/deny decisions must emit audit events. Events must include timestamp, acting subject, requester if different, target organization, job or resource, action, outcome, and correlation ID. Do not record tokens, access secrets, or report contents in events.

Event retention periods, ingestion latency to the query store, read permissions, and behavior when the audit channel fails must be split into separate requirements. Saying "has audit" does not define these commitments.

**SR-EXP-06 — Protection of copies.** Output files and temp files containing report data must fall within approved access control and data protection scope. Accounts outside the function must not read plaintext content. Requirements for encryption, key management, lifetime, and deletion must specify the relevant copy types rather than protecting only output files on the primary path.

**SR-EXP-07 — Recovery does not revive old permissions.** Before reopening the download function after recovery, the system must reconcile permission states and validity of download paths against the designated current decision source. Paths that cannot be confirmed valid must be invalidated or denied. Drills must include permissions revoked after backup creation time.

Recovery time and recovery point objectives must be specified per separate business impact. SR-EXP-07 states a safety condition for reopening the function; it does not by itself define how fast the system must recover.

### 10.3. Detecting Requirements Missing Parameters

After AC-EXP-03, a draft saying "must limit export jobs" is still insufficient. Decisions are needed on limit units, job types, queued count, running count, data sizes, over-limit handling, and cross-customer impact potential.

A specification action item can be written as:

> Product and operations define per-organization quotas from representative load data; engineering proposes enforcement across all job-intake points; testing confirms over-limit behavior and cross-tenant isolation against approved criteria.

This is an open action item, not an implementation-ready requirement. Before locking the requirement, fill in actual values, load conditions, and measurement criteria. Do not leave TBD markers inside a specification reported as finished.

## 11. Writing Acceptance Criteria and Choosing Evidence

### 11.1. From One Requirement to Multiple Test Conditions

One abuse case can lead to multiple requirements; one requirement can address multiple abuse cases. Therefore, map explicitly rather than forcing a one-to-one relationship.

| Link | Condition to Verify | Suitable Evidence |
| --- | --- | --- |
| AC-EXP-01 → SR-EXP-01 | User A cannot download report B even knowing its ID | API and content-endpoint tests, results disclose no data |
| AC-EXP-01 → SR-EXP-02 | Job messages cannot pivot to another organization's data | Design constraint check and worker tests |
| AC-EXP-02 → SR-EXP-03 | Old download paths deny within revocation limit | Timestamps at permission source and content endpoint, related cache configs |
| AC-EXP-01, AC-EXP-02 → SR-EXP-05 | Chain of create, process, download, and deny traceable to the right actor | Correlated events and checks for no secrets in logs |
| Recovery scenario → SR-EXP-07 | Restoring old backups does not restore revoked download rights | Drill report with pre- and post-recovery state |

### 11.2. Example Criteria in Given–When–Then Format

```text
TC-EXP-01 — Deny download across organizational boundary

Given:
  - User U holds export permission in organization A, none in B.
  - Report R belongs to B and exists in the test environment.

When:
  - U calls the content-serving endpoint directly, referencing R.

Then:
  - The request is denied per the specified response contract.
  - No report content or sensitive error info is returned.
  - An audit event exists linking user U, resource R, and the outcome.
```

```text
TC-EXP-02 — Revocation on previously issued download path

Given:
  - User U holds a download path issued while authorized.
  - Permission is successfully revoked at the authoritative source at T0.

When:
  - New download requests are sent across each content-serving path.

Then:
  - Starting from T0 + 60 seconds, no path serves content to U.
  - Measurement timestamps and config details exist to evaluate the limit.
  - Cases where the permission decision cannot be retrieved are also denied.
```

A single run right at the boundary does not prove all distributed conditions. Combine testing across identified paths, expiration boundaries, relevant clock skew, cache states, and fault behavior with design review. Do not use averages to prove a maximum limit for all requests.

### 11.3. Covering Allowed, Denied, and Failure Paths

Beyond primary abuse paths, preserve legitimate paths so design does not block business operations. Also test permission revocation while queued, retries after failure, dependent service outages, audit unavailability, and restoring old data if those conditions fall within requirement scope.

Verification methods must match commitments. Reviewing encryption settings does not prove authorization works; reading code does not prove keys can be restored; a single log line does not prove all critical decisions are recorded.

## 12. Recording, Handover, and Maintaining Links

### 12.1. Do Not Leave Decisions Trapped in Meeting Notes

Workshop outputs should move into the requirements and risk management tools the team uses. Each abuse case gets a stable ID; requirements, designs, work items, and evidence reference that ID bidirectionally.

```mermaid
flowchart TD
    A[Abuse cases and assumptions] --> R[Risks and handling decisions]
    R --> S[Security requirements]
    S --> D[Design and implementation work]
    S --> T[Acceptance criteria and tests]
    D --> E[Verification evidence]
    T --> E
    E --> C[Release decision and residual risk]
    C --> A
```

A handover item must describe the deliverable to achieve. "Review export security" is too broad; "finalize revocation requirements across all download paths, confirm limits and measurement criteria before design approval" lets the assignee know when work is done.

### 12.2. Tracking Status Without Confusing It for Proven Security

Depending on the process, teams can use statuses like newly logged, needs verification, decided, requirement approved, implementing, and verified. Each status needs clear transition criteria.

Do not close an abuse case merely because a ticket was created or a requirement was written. When work finishes, record evidence, applicable version, verifier, and residual risk. If accepting risk or granting a temporary exception, record proper authority, scope, expiration, and review conditions per organizational process.

Useful tracking indicators include: scenarios without an owner, assumptions past their verification deadline, critical requirements lacking acceptance criteria, and evidence no longer matching current design. The raw number of abuse cases created does not reflect workshop quality.

### 12.3. When Must a Workshop or Past Decision Be Reopened?

- A new access path, data type, or role is introduced.
- Permission check points, access lifetimes, or file download mechanisms change.
- A new worker, external integration, or identity service change is added.
- Backup, key, recovery, or authoritative permission sources change.
- An incident or test result invalidates a key assumption.
- Confirmed business goals or applicable requirements change.

Not every change requires reconvening a full meeting. Assess impact on related abuse cases and requirements, then run a focused session if scope warrants. The key condition is not keeping conclusions built on expired assumptions.

## 13. Mistakes That Make Workshops Ineffective

| Mistake | Consequence | Adjustment |
| --- | --- | --- |
| Inviting only the security team | Misses business flows, operations, and real system behavior | Invite people who understand and own relevant parts |
| Setting scope to the entire system | Many ideas but not enough time to clarify | Pick a flow or change with concrete boundaries |
| Saying only "SQL injection", "DDoS", "data loss" | Unclear actor, path, and affected assets | Rewrite as a story of behavior and consequences |
| Dismissing because "it's on the internal network" | Misses valid accounts, privileges, and compromised workloads | Verify assumptions and examine trust boundaries properly |
| Jumping straight to products or libraries | Yields solutions without clarifying requirements met | Lock protection goals and mandatory behavior first |
| Calling hypotheses confirmed vulnerabilities | Misstates certainty, skews prioritization | Separate facts, assumptions, and verification tasks |
| Examining only synchronous paths | Misses old jobs, retries, caches, and revocation | Walk the full resource lifecycle and state transitions |
| Proposing "log it" for every risk | Does not prevent data exposure prior to detection | Distinguish prevention, detection, containment, and recovery |
| No owner and completion milestone | Ideas never become implementation work | Lock outputs, assignees, and decision points |
| Closing scenarios once requirements are written | Confuses specification with fulfillment evidence | Update status only per agreed criteria and evidence |

## 14. Practice and Completion Conditions

### 14.1. Workshop Preparation Exercise

A platform allows organization owners to invite members via email. The invitation link carries a pre-assigned role. Senders can revoke invitations, and the system has a worker that resends emails on failure. Support agents are permitted to create invitations on behalf of customers when approved.

Prepare a workshop for this flow:

1. Write the scope, legitimate objectives, and assets to protect.
2. Diagram the flow from invitation creation to acceptance, expiration, and revocation; show permission decision sources.
3. Write at least three abuse cases involving wrong organization, granted roles, and using invitations after invalidation.
4. Distinguish unverified hypotheses from confirmed system behavior.
5. For one critical abuse case, write a security requirement and acceptance criteria covering valid, denied, and dependency-failure paths.
6. Point out impacts of worker retries, logging, and restoring old state.
7. List post-meeting action items with outputs, owners, and decision milestones.

Do not assume every abuse path currently exists. The goal is forming grounded hypotheses, defining what needs proving, and writing requirements clear enough to prevent identified harmful outcomes.

### 14.2. Completion Conditions for a Workshop Round

A working round can be handed over when:

- Scope, assets, flows, and trust boundaries are recorded.
- Critical scenarios have clear actors, preconditions, execution paths, and consequences.
- Existing controls are distinguished from planned controls and unverified assumptions.
- Priorities and handling directions are grounded, with owners for open decisions.
- Requirements chosen for completion have acceptance criteria and verification methods, or concrete action items to fill gaps.
- Links among abuse cases, risks, requirements, and tasks have been created.
- Open questions, follow-up dates, and review conditions are not lost inside meeting notes.

If major-impact assumptions remain unconfirmed, hand over only provisional results and state clearly that those parts are not ready for approval. A workshop's value lies in turning ways a system can be abused into accountable protective decisions backed by verification evidence across the development lifecycle.
