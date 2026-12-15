# Misuse Case

## 1. Lesson Objectives and Scope

A **misuse case** is a structured description of a usage or abuse of a system that can harm assets, violate security rules, or obstruct legitimate business objectives.

For example, a normal use case is "grader updates grades in an assigned class." A corresponding misuse case may be "grader uses legitimate privileges to modify grades in an unassigned class."

In the **Threat modeling** chapter of the security requirements module, misuse cases help teams turn "what could be done wrong?" into:

- Harm scenarios with clear actor, preconditions, path, and consequences.
- Requirements for authentication, authorization, data, logging, and recovery.
- Architectural decisions to enforce requirements.
- Test criteria and evidence for permitted and forbidden behaviors.

After this lesson, you can write a self-contained misuse case linked to valid functions and data flows, then derive verifiable requirements without confusing hypothetical scenarios with confirmed vulnerabilities.

Time, capacity, and count limits in this lesson are **illustrative assumptions** requiring confirmation by business and operations owners before application.

## 2. Distinguishing Misuse Cases from Related Documents

### 2.1. Use Cases and Misuse Cases View the Same Function from Two Sides

| Aspect | Use Case | Misuse Case |
| --- | --- | --- |
| Goal | Complete a valid business function | Cause adverse consequences or operate out of scope |
| Actor | Person or service with valid intent | Outsider, valid user abusing rights, compromised identity, or mistaken operator |
| Outcome of interest | Value delivered by the system | Assets, rules, or service availability impacted |
| Core question | What must the system do? | How can the feature be used to cause harm? |
| Design output | Processing flows and functional criteria | Control requirements, limits, and security evidence |

A valid user can be the actor in a misuse case. Holding an account or role does not mean every action they take is permitted.

### 2.2. A Misuse Case Is Not a Vulnerability Report

A misuse case can be written before source code exists:

> If the API checks only the grader role without checking class assignment, a grader can modify grades out of scope.

This is a hypothesis to address in design. It does not prove a running system has that flaw.

Confirmed vulnerability reports require evidence of version, environment, conditions, and observed behavior. When a misuse case leads to a test confirming a flaw, link the two artifacts rather than treating every misuse case as a finding.

### 2.3. Misuse Case, Abuse Case, and Failure Case

Teams may use "misuse case" and "abuse case" under different conventions. Align on terminology before documenting.

In this lesson:

- Misuse cases cover both deliberate harm and misuse with security consequences caused by mistakes.
- When emphasizing adversarial intent, you may call it an abuse scenario.
- Purely functional bugs without security impact do not need to be forced into misuse cases.

For example, an operator restoring an old backup that revives revoked permissions is a misuse situation needing security review. A misaligned UI button does not by itself form a misuse case.

### 2.4. Relationship with Other Artifacts

| Artifact | Contribution to Misuse Cases |
| --- | --- |
| Asset inventory and data classification | Identifies value, sensitivity, and consequences of interest |
| Business rules | Defines who can do what, when, and with which data |
| DFD — data flow diagram | Shows paths, processing, stores, and trust boundaries |
| Threat scenarios | Helps identify actors, actions, and enabling conditions |
| Security requirements | Specifies behaviors the system must guarantee |
| Test plan | Defines data, operations, pass criteria, and evidence |

Misuse cases do not replace an entire threat model. They express harm paths in a way that business, development, testing, and operations teams can discuss together.

## 3. Starting from Business Rules and Assets

### 3.1. Select Valid Functions

Suppose a learning platform has these use cases:

| ID | Valid Function | Related Security Rules |
| --- | --- | --- |
| UC-01 | Learner views grades | View only own grades per publication policy |
| UC-02 | Grader updates grades | Update only within assigned classes and permitted grading period |
| UC-03 | Academic staff exports reports | Export only granted datasets and fields |
| UC-04 | Operator performs recovery | Restore only within authority, never unlawfully reopening old permissions |

Saying "only authorized users can edit" is insufficient. Specify permissions bound to class, learner, grading period, state, and action.

### 3.2. Identify Assets and Consequences

Assets to examine:

- Academic grades and change history.
- Personal data inside reports.
- Sessions, tokens, and service identities.
- Assignments, permission groups, and publication policies.
- Audit and approval evidence.
- Data and permissions used during recovery.

Impacts may fall under:

- **Confidentiality:** reports delivered to out-of-scope recipients.
- **Integrity:** grades or assignments modified without authorization.
- **Availability:** export requests exhaust resources, affecting core functions.
- **Accountability:** inability to determine who modified data and why.

Do not ask only whether data can be stolen. An academic grade altered in valid format without proper authority still causes harm.

### 3.3. State Realistic Actor Capabilities

An actor should have clear privileges and conditions:

- Unauthenticated outsider.
- Learner with a valid session.
- Grader assigned to certain classes.
- Holder of a compromised or shared session.
- Service authorized to generate reports.
- Operator authorized to initiate recovery.

Never assume every actor holds full system admin privileges. If a privilege-escalation step is required first, record that condition or link to another misuse case.

## 4. Practical Structure for a Misuse Case

| Field | Content to Record |
| --- | --- |
| ID and name | Concise, stating the harmful goal or out-of-scope behavior |
| Affected use case | Valid function being misused |
| Assets and rules | What needs protection, owner, and business bounds |
| Actor | Role, intent if any, and available privileges |
| Preconditions | Conditions to start, including unverified assumptions |
| Trigger | Initiating action or event |
| Harm flow | Steps from input to consequence, with required conditions at each step |
| Variants | Alternate paths, retries, async flows, or permission changes |
| Consequences | Technical and business impacts with justified scope |
| Desired secure behavior | How the system must deny, limit, log, or recover |
| Related requirements | Requirement IDs and architectural enforcement points |
| Verification | Tests, mock data, outcomes, and evidence |
| Residual risk | Unresolved items, control limits, and confidence |
| Accountability and updates | Owner, status, version, and review triggers |

Not every field must be long. A simple scenario can be brief, but must not drop links between action, preconditions, and consequence.

### 4.1. Separate Harm Flow from Secure Behavior

In the harm flow, describe what can happen if weak conditions exist. Mark assumed steps rather than claiming the system performs them.

Then write desired secure behavior separately. Do not mix both views into one sequence like:

> Attacker sends request → system denies → data is exposed.

If denied with no alternate path, data exposure is unexplained. Point out the bypass route or end the sequence with the control blocking the action.

### 4.2. Do Not Merely Name Attack Techniques

"Guessing IDs," "command injection," or "session hijacking" is not yet a misuse case. Add:

- Which ID or session.
- Sent to which interface.
- Which component might trust mistakenly.
- Which rule is bypassed.
- Which asset and business objective suffer impact.

Detailed exploit instructions are unnecessary to set requirements. Provide enough detail to design controls and tests in permitted environments.

## 5. Process for Building Misuse Cases

1. **Select valid use case and scope.** Record environment, user groups, and data.
2. **Write rules to uphold.** Define permitted actions and conditions.
3. **Switch actor perspectives.** Consider unprivileged users, limited-privilege users, compromised identities, and mistakes.
4. **Follow data flows.** Examine APIs, file stores, queues, background jobs, exports, audit, and recovery.
5. **Describe one harm path.** State preconditions and outcomes, not merely risk labels.
6. **Add variants.** Swap resources, replay, reuse old sessions, change permissions mid-flight, or run concurrently.
7. **Define desired secure behavior.** Prevent, limit, detect, or recover per objective.
8. **Derive requirements and checks.** State enforcement points and needed evidence.
9. **Prioritize and assess remainders.** Base on impact, likelihood, existing controls, and unknowns.
10. **Maintain traceability on change.** Update related use cases, DFDs, requirements, and tests.

Misuse cases can start during design and evolve through development. You do not need to wait for a real incident to describe potential harm.

## 6. Example MC-01: Modifying Grades Outside Assignment

### 6.1. Short Record

| Field | Illustrative Content |
| --- | --- |
| ID | MC-01 |
| Name | Grader modifies grades of an unassigned class |
| Related use case | UC-02 — update grades |
| Assets | Grades, change history, assignments, and assessment fairness |
| Actor | Grader with valid session assigned only to class A |
| Preconditions | Grade-update interface exists; class B grades belong to a separate protection scope |
| Assumption to verify | A path might check only the grader role without checking assignment to the target record |
| Harmful goal | Alter class B grades without authority |
| Business owner | Party responsible for assessment process |

Class names and roles here are model data only. No conclusion is made that a real application permits this behavior.

### 6.2. Hypothetical Harm Flow

1. Actor opens the grade-update feature allowed for class A.
2. Actor sends a request referencing a record from class B or an unassigned grading period.
3. If the system checks only a generic role, the request may pass initial validation.
4. If writes use record IDs directly without binding assignments, unauthorized grades may be modified.
5. Altered grades reach learners or assessment reports.
6. If history and audit are insufficient, identifying and restoring accurate values may be delayed.

Steps 3 and 4 are weak conditions to check, not confirmed behaviors.

### 6.3. Variants

- Single-grade updates via API.
- Bulk file imports where only some rows are out of scope.
- Calling a legacy update endpoint still active.
- Background jobs holding broader service identity than the initiator.
- Resending old requests after assignments changed.
- Overwriting a newer grade version with a stale edit.

Each variant may need distinct requirements and tests. Fixing one UI button does not prove other paths are protected.

### 6.4. Desired Secure Behavior

The system must decide authorization from authenticated principal, action, class, learner, grading period, assignment, and appropriate business state.

Out-of-scope requests must leave target records unchanged. For bulk imports, no out-of-scope row is modified; policy for valid rows in the same batch must be explicit.

Change history must support version comparison. Audit records principal, record, change type, outcome, and job correlation within permitted loggable fields.

### 6.5. Residual Risk

Assignment checks do not stop errors inside an assigned class. An authorized user can still enter inaccurate or intentionally wrong grades.

If consequences require further controls, consider review workflows, reconciliation, or anomaly detection. Treat that as a separate risk path rather than claiming MC-01 covers all grading risks.

## 7. Example MC-02: Downloading Reports After Privilege Revocation

### 7.1. Short Record

| Field | Illustrative Content |
| --- | --- |
| ID | MC-02 |
| Name | User with revoked privileges receives pending export output |
| Related use case | UC-03 — export reports |
| Assets | Academic records, personal data, and export files |
| Actor | Former authorized staff holding an old session or link |
| Preconditions | Export job was created while authorized; privileges revoked before output retrieval |
| Assumption to verify | Worker or download path trusts permission decision made only at job creation |
| Harmful goal | Receive data after privileges cease to be valid |

### 7.2. Hypothetical Harm Flow

1. User creates an export job while authorized for a dataset.
2. System places the job in a queue with the requested scope.
3. Authoritative permission source revokes the user's access.
4. Worker uses service identity to read data, possibly without re-checking initiator's privileges.
5. System generates the file and keeps serving it via old session or link.
6. Revoked user receives the report.

What matters is not just token lifetime. Analyze permission decisions at creation, execution, and result delivery.

### 7.3. Paths Requiring Inspection

- Job list UI and status-check APIs.
- Worker reading data via service identity.
- Export file storage repository.
- Direct download routes or pre-issued links.
- Permission caches and stale sessions.
- Jobs already running when permissions change.
- Retries after system errors.

Hiding the download button in UI while the old download path still works fails the objective.

### 7.4. Desired Secure Behavior

Initiator privileges and data scope must be verified at sufficient points to meet end-to-end revocation goals. Technical service identities must not turn every queued message into an authorized request.

Export files are delivered only to identities still holding permission for the corresponding data. If privileges change while a job runs, output must not be delivered contrary to the revocation and confirmed time limit.

Users must never self-assert initiator identity or approved scope for workers to trust unchecked.

### 7.5. Limits of Controls

Server-side revocation typically cannot retract copies downloaded beforehand. Documentation must separate:

- Data still managed by the system.
- Links and sessions that can be invalidated.
- Copies already downloaded to devices or external recipients.

If risk from valid downloads being reshared is significant, create a dedicated misuse case and treatment decision. Never set a criterion to "revoke all copies" when architecture cannot enforce it.

## 8. Additional Misuse Cases

### 8.1. MC-03 — Abusing Export Functionality to Exhaust Resources

A valid account repeatedly triggers heavy reports or oversized scopes. Queues, memory, storage, and data connections saturate until grade viewing or updates suffer.

Conditions to examine:

- Does job creation verify permissions before expensive processing?
- Are there per-user and system-wide limits?
- Does repeating a request spawn extra jobs?
- Are over-limit jobs rejected, queued, or deduplicated to existing jobs?
- Can multiple sessions bypass per-identity limits?

Secure behavior limits resources by concrete policy and protects priority business flows. Checking only output file size fails to control report-generation cost.

Limits do not solve every denial-of-service vector. Document the scope they cover and remaining load paths.

### 8.2. MC-04 — Recovery Revives Revoked Privileges

An operator restores a technically valid backup that brings back old assignments, account states, or links. Revoked users regain data access once service opens.

Here the actor may lack malicious intent. The usage goal is service restoration, yet execution creates security consequences.

Secure behavior requires:

- Selecting accurate data and versions.
- Reconciling against a protected source of current privilege state or re-confirming via procedure.
- Never auto-activating unverified sessions or permissions.
- Checking permissions before opening features.
- Recording audit events for executor, scope, and recovery outcome.

Business data RPO is no excuse to restore invalidated credentials verbatim.

### 8.3. MC-05 — Concealing Changes by Interfering with Audit

An application-privileged identity tries to alter, delete, or block audit emission after changing grades or exporting data.

Verify whether that identity can reach the audit store, forwarding config, or logging policies.

Measures include privilege separation, protecting collected events, detecting stream drops, and verifying completeness. Never treat "logging exists" as preventing concealment.

## 9. Linking Misuse Cases with Functions and Controls

```mermaid
flowchart LR
    UC2["UC-02 Valid grade update"]
    UC3["UC-03 Authorized report export"]
    UC4["UC-04 Service recovery"]

    MC1["MC-01 Edit outside assignment"]
    MC2["MC-02 Download after revocation"]
    MC3["MC-03 Export abuse"]
    MC4["MC-04 Reopen stale privileges"]

    C1["Check assignment and record"]
    C2["Check permissions at delivery"]
    C3["Limit jobs and resources"]
    C4["Reconcile privileges before opening"]

    MC1 -->|"threatens"| UC2
    MC2 -->|"threatens"| UC3
    MC3 -->|"threatens"| UC3
    MC4 -->|"threatens"| UC4
    C1 -->|"mitigates"| MC1
    C2 -->|"mitigates"| MC2
    C3 -->|"mitigates"| MC3
    C4 -->|"mitigates"| MC4
```

This diagram uses labeled relationships for explanation, not a mandatory notation spec. Mitigation arrows represent design linkage; they do not prove controls are implemented or effective.

To pinpoint enforcement points, link with DFDs or components:

| Business Path | Components to Examine | Security Question |
| --- | --- | --- |
| Grader → API → grade store | Auth, assignment policy, write ops | Which record and version bind to permissions? |
| User → queue → worker | Job-creation API, payload, service identity | Whose permissions and timestamp does the worker rely on? |
| Worker → export store → recipient | File store, download API, links, cache | Who receives outputs when permissions changed? |
| Application → audit | Event source, forwarder, storage | Can data leak or be concealed? |
| Backup → recovery environment | Backup source, keys, permissions, opening ops | Does stale state recreate invalid privileges? |

## 10. Prioritizing by Risk and Certainty

Misuse cases describe harm paths; they do not set priorities alone. Consider:

- Consequences and scope of affected data or users.
- Reachability conditions and required privileges.
- Feasibility or repeatability in concrete context.
- Active controls and evidence.
- Timing sensitivity, such as right before grade publication.
- Detection, correction, and recovery capability.
- Unknowns and assessment confidence.

For instance, MC-01 can have high integrity impact because it affects assessment outcomes. MC-02 can have high confidentiality impact if files cover many learners. Specific conclusions still require owner confirmation against real data.

Never assign arbitrary percentages to likelihood. If using qualitative or ordinal scales, document criteria and rationale.

Distinguish:

- Misuse case reviewed with no weak conditions observed in test scope.
- Misuse case holding unverified assumptions.
- Misuse case leading to confirmed findings.
- Misuse case with controls, where residual risk is tracked or accepted.

"Not reproduced in one test" does not mean "no harm paths remain."

## 11. Translating Misuse Cases into Security Requirements

### 11.1. Requirement Template

A useful structure:

> For [data scope and environment], [component] must [behavior or limit] when [condition], achieving [outcome or threshold]. Verify by [tests] and store [evidence].

Each requirement links to misuse cases, enforcement points, accountable teams, and acceptance owners. Replace vague words like "strong," "timely," or "secure" with concrete conditions.

### 11.2. SEC-MC-01 — End-to-End Authentication and Revocation

All grade-update and report-delivery paths must have verified identities, currently accepted credentials, and matching usage purpose. Job-initiator identity must never come from unverified client-asserted fields.

In the example, once a session is revoked at the authoritative source, all data-serving endpoints must stop accepting it within at most 5 minutes.

- Related: MC-01, MC-02.
- Enforcement points: identity service, API, file downloads, and intake endpoints.
- Verification: invalid, expired, revoked sessions; stale sessions across multiple access points.
- Passing result: no actions performed or data received outside conditions.
- Evidence: configuration, revocation timestamps, and end-to-end results.

This limit starts from revocation timestamp, not a commitment to detect session compromise within 5 minutes. Pre-detection exposure still requires evaluation.

### 11.3. SEC-MC-02 — Authorization for Grade Changes

Every grade write must check principal permissions for action, target class, learner, and grading period against active assignments. Holding only a "grader" role is insufficient.

Written data must match the checked object. Out-of-scope requests must not modify target records. Conflict policies for stale versions and bulk imports must be defined to prevent overwrites or out-of-scope edits.

- Related: MC-01.
- Enforcement points: grade-write API, file import, and background update jobs.
- Verification: class-A grader editing class B; altering grading period ID; batch with out-of-scope rows; updating from stale version.
- Passing result: zero out-of-scope records altered; valid flows obey versioning policy.
- Evidence: permission matrix, before–after state, and version history.

Permission decisions must bind atomically to the write operation. If assignments can change concurrently, design must define effective cutoffs and consistent handling.

### 11.4. SEC-MC-03 — Preserving Permissions Across Asynchronous Jobs

Export jobs must carry trustworthy references to initiator, requested data, and purpose. Workers must restrict data to authorized scope, never using broad technical privileges to expand scope.

Permissions must be checked at creation, execution, and result delivery as needed to meet revocation limits. If permissions change while queued or running, outputs must not be delivered contrary to active decisions.

- Related: MC-02.
- Enforcement points: job-creation API, queue, worker, export store, and download API.
- Verification: revoke before worker starts, during execution, and after file generation prior to download.
- Passing result: out-of-scope data is not delivered; all delivery paths meet the 5-minute revocation limit.
- Evidence: job timestamps, permission decisions, and download outcomes.

In-flight jobs may need cancellation, discarding output, or holding non-servable state. Document and test the mechanism rather than merely hiding jobs in UI.

### 11.5. SEC-MC-04 — Limiting Export Resource Abuse

In the illustrative scenario, one user may have at most one queued or running export job. System-wide, at most four concurrent export jobs run within the examined service scope.

Limits must apply before initiating costly work and hold consistently across multiple sessions and API replicas. Over-limit requests are rejected or return the existing job per defined policy rather than silently spawning extra work.

- Related: MC-03.
- Enforcement points: job intake, queue, and worker coordinator.
- Verification: concurrent submits from multiple sessions of one user and multiple users across intake points.
- Passing result: job limits never breached; consistent status returned.
- Evidence: actual job counts, active worker counts, and response outcomes.

These limits do not control every pre-job cost, excessive runtime, or output size. Add limits matching real abuse paths.

### 11.6. SEC-MC-05 — Audit and Evidence Protection

Grade updates, report exports/downloads, permission changes, and recoveries must emit events recording reference identity, action, resource or job ID, timestamp, and outcome. Grade-change events must correlate with history versions.

In the example, events must reach the central audit store within at most 5 minutes. Routine application-admin identities must not edit or delete collected events. Audit stream drops must trigger alerts per confirmed threshold; for example, 10 minutes after the first missed expected heartbeat.

- Related: MC-01, MC-02, MC-04, MC-05.
- Verification: valid operations, denied operations, log-edit attempts, and halting forwarders.
- Passing result: accurate events within latency and alert bounds; out-of-scope audit actions rejected.
- Evidence: sanitized event samples, measurements, and audit-store policies.

Never log tokens, passwords, or entire reports. Sensitive fields needed for investigation require explicit purpose, permissions, and retention. Audit supports detection and investigation; it does not replace rejecting unauthorized actions.

### 11.7. SEC-MC-06 — Protecting Report and Export Data

Reports and export files must reside in approved systems with confirmed at-rest and in-transit protection. Access must bind to identity and data permissions rather than path knowledge alone.

Export files must have purpose-bound retention. Caches, temp files, and direct download paths must obey identical protection scope; link expiration does not replace revocation under SEC-MC-01.

- Related: MC-02.
- Enforcement points: worker, file store, download API, and cache.
- Verification: unauthorized user using old URL; direct store access; inspect protection config and expired-file handling.
- Passing result: no out-of-scope files served; system-managed copies follow lifecycle rules.
- Evidence: list of storage locations, active policies, and test outcomes.

Encryption does not prevent applications from returning data to wrong users. Verify storage protection and authorization separately.

### 11.8. SEC-MC-07 — Recovery Without Reopening Old Privileges

Under the example's agreed data-store loss scenario, the service must meet an RPO of at most 15 minutes and RTO of at most 60 minutes while checking current permissions before reopening functions.

RPO targets maximum pre-incident data loss. RTO here measures from incident declaration until valid view and update features work with verified data and permissions.

Revoked sessions, accounts, or assignments must not auto-activate from backups. If a permission cannot be verified, the system must apply approved restriction or re-confirmation procedures.

- Related: MC-04.
- Enforcement points: backups, recovery environment, and authoritative current-permission source.
- Verification: take backup, revoke assignments and sessions, modify mock data, then restore from old backup.
- Passing result: restored data in scope, revoked rights inactive, targets met in scenario.
- Evidence: drill logs, timestamps, content checks, versions, and post-recovery permission matrices.

Having backups proves neither RPO nor RTO. Broadening permissions to restart faster also fails the combined requirement.

## 12. Traceability Matrix

| Misuse Case | Rule to Uphold | Requirements | Main Enforcement Points | Acceptance Evidence |
| --- | --- | --- | --- | --- |
| MC-01 | Edit grades only within assignment | SEC-MC-01, SEC-MC-02, SEC-MC-05 | API, file import, grade write, audit | Permission tests, before–after state, versions |
| MC-02 | Deliver reports only to authorized identities | SEC-MC-01, SEC-MC-03, SEC-MC-06 | Queue, worker, export store, download path | Staggered revocations and all download routes |
| MC-03 | Exports stay within job limits | SEC-MC-04 | Job API, queue, worker | Concurrency tests and actual job counts |
| MC-04 | Recovery does not reopen old rights | SEC-MC-05, SEC-MC-07 | Backups, recovery, permission source | Drills with post-backup changes |
| MC-05 | Data editors cannot erase evidence out of scope | SEC-MC-05 | Event producers and audit store | Edit/delete permission tests and stream-drop alerts |

This table is a linkage plan, not a claim that tests ran. Upon verification, record version, environment, conditions, and actual results.

One misuse case can produce multiple requirements. A shared requirement like audit can support multiple misuse cases, provided it specifies what it prevents, detects, or helps recover.

## 13. Designing Tests from Misuse Cases

### 13.1. Test Both Valid and Harm Paths

A minimum matrix for grade updates can include:

| Principal and Condition | Operation | Expected Result |
| --- | --- | --- |
| Unauthenticated | Update a record | Denied, unchanged |
| Assigned grader | Update valid record | Permitted per versioning policy |
| Class-A grader | Update class B | Denied, class-B record unchanged |
| Revoked assignment | Submit new request | Denied per specified effective cutoff |
| Service identity outside job | Write unassigned result | Denied |
| Authorized user with stale version | Overwrite newer record | Handled per confirmed conflict policy |

Test file imports, bulk updates, and background jobs if present. Checking one endpoint does not prove remaining paths share identical controls.

### 13.2. Behavior Test Examples

```gherkin
Given grader A is assigned only to class A
And a class B test record has known value and version
When grader A sends an update request for that record
Then the system denies the operation
And the value and version of the class B record remain unchanged
And audit records the appropriate identity, resource, and outcome
And the response contains no out-of-scope data
```

For asynchronous jobs:

```gherkin
Given an export job was created while the user held permission
And the job has not delivered output yet
When the user's permission is revoked at the authoritative source
And the user attempts downloading via the old session and link
Then all result delivery paths stop accepting within the 5-minute limit
And the worker does not expand scope using its technical privileges
And the system retains processing evidence without logging tokens or report contents
```

Examples specify test cases. Use synthetic data; reports should not hold real credentials.

### 13.3. Inspect Outcomes, Not Only Response Codes

When requests are denied, verify:

- Data did not change before returning the error.
- No background job continues writing out of scope.
- No data leaks via error payloads or auxiliary fields.
- No export file sits accessible at an alternate path.
- Audit creates no extra copies of secrets.
- Valid cases still work.

Error responses can occur after harmful writes already took place. Observing state and related jobs is vital evidence.

## 14. Maintaining Misuse Cases Across the Development Lifecycle

### 14.1. During Design

Use misuse cases to spot ambiguous rules: who edits, which scope, what timing, and where background jobs obtain privileges.

If post-recovery current-permission sources remain unknown, log a design question with an owner. Never treat a "check permissions" box on a diagram as a solved design.

### 14.2. During Build and Release

Link misuse case IDs to requirements and enforcement points. When adding an API or file import path, ask whether it introduces variants of older scenarios.

Before release, distinguish:

- Which scope has verified requirements.
- Open findings.
- Unverified assumptions.
- Planned new controls.
- Residual risks and handling decisions.

Never lower current risk merely because fixes are planned. Never mark a requirement met simply because risk was accepted through governance.

### 14.3. During Operations

Review when:

- Adding roles, customer groups, or sensitive data.
- Expanding user or service-identity privileges.
- Adding bulk exports, download links, or caches.
- Adding workers, queues, imports, or integrations.
- Changing revocation cutoffs, session policies, or assignment sources.
- Changing backups and recovery procedures.
- Incidents or tests expose undescribed harm paths.

For instance, moving from direct export to worker-based export changes more than performance. It adds timing windows where permissions can change, technical identities, and output storage, requiring updates to MC-02.

### 14.4. Managing Status and Conclusion Bounds

A misuse case can be tracked as under analysis, pending verification, having active requirements, or having verified controls within defined scope.

Do not delete scenarios after tests pass. They preserve why controls exist and catch regressions during changes.

When features or assets are retired, close scope with evidence. Check exports, links, queued jobs, and retained data—not just the main UI.

## 15. Common Mistakes

| Mistake | Problem | Improvement |
| --- | --- | --- |
| Writing only "hacker attacks system" | Lacks concrete action, conditions, or asset | Tie actor to use case and data path |
| Listing only attack-technique names | Unclear which rule is bypassed | Describe harm flow and business consequences |
| Giving every actor admin rights | Skips vital steps and preconditions | Record actual starting privileges, linking prior scenarios if needed |
| Omitting valid users from models | Misses privilege abuse and compromised accounts | Examine in-scope and out-of-scope behaviors |
| Treating misuse cases as confirmed flaws | Conclusions exceed evidence | Separate assumptions, checks, and actual findings |
| Mixing harm flow with safe denial flow | Fails to explain why consequences happen | Write desired secure behavior separately |
| Testing only UI | APIs, imports, or workers may bypass | List every path executing the same action |
| Checking permissions once for long jobs | Privileges can change before delivery | Define checkpoints per revocation targets |
| Using logging instead of authorization | Evidence appears only after harm | Separate prevention, detection, and recovery |
| Checking only status codes | Data may be written or served before error | Inspect state, jobs, and related download paths |
| Dropping misuse cases after fixing one bug | Loses rationale and tests for future changes | Keep traceability by version and scope |
| Putting real secrets in examples or reports | Creates new exposure points | Use synthetic data and sanitized references |

## 16. Practical Exercise

A service lets staff create documents, share by team, export copies, and restore from backups. Exports run via a queue using a service identity. Users may switch teams while jobs are queued.

Perform the following:

1. Write three valid use cases and corresponding permission rules.
2. Identify assets and actors for each use case.
3. Write a misuse case for reading another team's documents.
4. Write a misuse case for receiving an export after switching teams.
5. Write a misuse case for restoring a revoked share link.
6. For each scenario, separate known facts from assumptions needing verification.
7. Select appropriate auth, authorization, data, audit, or recovery requirements.
8. Write tests covering both valid and forbidden paths.
9. State a residual risk outside the source system's control.
10. Describe an architectural change that would force updating scenarios.

A short misuse case can start like:

> MC-DOC-02: A user who left a team receives a previously generated export file. The job started while the user had access, yet execution and delivery happen after the team change. If the worker or download path relies only on creation-time privileges, data can be delivered outside current scope. The system must re-check permissions at enough points to meet revocation limits and block downloads via stale sessions or links.

Self-check:

- Is the scenario tied to a concrete function and rule?
- Are actor privileges and preconditions clear?
- Does every step connect to the consequence?
- Are any steps assumed as real confirmed bugs?
- Is secure behavior written separately and measurable?
- Have background, batch import, direct download, and recovery paths been considered?
- Do tests inspect post-operation state?
- Does evidence match exact version, environment, and synthetic data?

## 17. Key Takeaways

Misuse cases describe harmful ways valid features can be used, with explicit actor, preconditions, flow, assets, and consequences. They uncover missing requirements before incidents occur without claiming a flaw already exists.

Their value lies in traceability to measurable requirements, enforcement points, and test evidence. Scenarios must cover limited privileges, async jobs, permission changes, audit, and recovery, and stay updated as systems evolve.
