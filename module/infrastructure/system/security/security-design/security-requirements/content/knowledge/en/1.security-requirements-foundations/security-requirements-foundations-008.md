# Confidentiality, Integrity, and Availability

## 1. What Is the CIA Triad and What Is It Used For?

**Confidentiality, Integrity, Availability**, commonly abbreviated **CIA**, are three foundational objectives when protecting information and information-processing systems:

| Component | Term used in lesson | Core question |
|---|---|---|
| Confidentiality | Confidentiality | Is information disclosed only to authorized principals? |
| Integrity | Integrity | Are data and state protected against unauthorized modification or destruction while adhering to established rules? |
| Availability | Availability | Can authorized principals access and use necessary information and functions on time? |

Note that in Vietnamese, “tính bảo mật” can refer specifically to **confidentiality** (as in the title of this lesson), whereas **system security** in a broader sense encompasses all three objectives along with related aspects such as authentication, accountability, and incident detection. Distinguishing these two senses avoids thinking that keeping data secret alone suffices.

CIA is a framework for asking questions, not a list of technologies. Encryption, authorization, data validation, logging, and backups are mechanisms that can serve these objectives. A mechanism appearing in an architecture does not prove an objective has been met.

For example, a system encrypting its database can still return someone else’s profile via an API. An intact backup file can still contain grades tampered with beforehand. A server returning HTTP 200 can still fail to let a learner submit an assignment successfully.

When specifying requirements, translate each CIA objective into a statement containing **asset, principal, action, condition, response, and verification evidence**. That translation step connects information security objectives to threat modeling, architectural design, and testing.

## 2. Running Context: Enterprise Training Platform

Suppose a training platform serves multiple organizations. Each organization is a **tenant**, meaning a customer scope with separate members, courses, and data. Learners join courses, complete assessments, and view results. Instructors grade within assigned classes. Organization administrators manage members; organization admin rights do not inherently include permission to modify all grades.

Assets to protect include:

| Asset or business flow | Confidentiality requirements | Integrity requirements | Availability requirements |
|---|---|---|---|
| Learner profile | Only authorized principals may read fields within permitted scope. | Information is updated by the right person following verification and validation rules. | Legitimate users can access when needed for learning and management. |
| Exams, answer keys, and submissions | Unpublished answer keys are not exposed; submissions are viewable only by authorized users. | Accepted submissions cannot be replaced, deleted, or reassigned to another learner without authorization. | Submission flow operates during committed assessment windows. |
| Grades and grading history | Individual results are not disclosed outside permitted scope. | Only assigned graders can record grades; changes follow rules and leave a trail. | Learners and instructors can look up results per published schedules. |
| Result export files | Only users authorized to export can generate and download files in granted scope. | File contents match data and defined export timestamp. | Files are generated and downloaded under committed service conditions. |
| Logs and backups | Do not create uncontrolled read paths to sensitive data. | Cannot be altered or replaced without authorization; basis exists to check provenance and state. | Can be used for investigation or recovery when incidents occur. |

Not every asset shares the same priorities. For a timed exam with a deadline, availability and integrity of submission are paramount. For unpublished answer keys, disclosure risk may be the standout concern. Do not blindly assign “high” across all three objectives for every asset without impact analysis.

Trust boundaries must also be clear: browsers, request parameters, and user-uploaded files are not trusted sources for determining data ownership or grading permission. Background jobs, file export APIs, log stores, and recovery environments all fall within review scope, not only the main screen.

## 3. Confidentiality: Controlling Information Disclosure

### 3.1. Confidential to Whom, Which Data, Under What Conditions?

Information does not need to be hidden from everyone to achieve confidentiality. Instructors may need to read submissions in their class, whereas another learner must not. Thus, requirements must define the relationship among **principal, data, action, and context**.

A result-reading policy may specify:

- Learners view only their own results after publication time.
- Instructors view results belonging to classes they are currently assigned to lead.
- Organization managers view reports per granted permissions; permission to view aggregate reports does not automatically grant permission to view all personal data.
- Support staff access data only under a support-grant procedure with explicit scope, duration, and logging.

**Authentication** answers who the principal is under the chosen trust mechanism. **Authorization** decides whether that principal may perform an action on a specific resource. Logging in successfully does not equate to being allowed to read all data.

Even publishing aggregate data requires checking whether personal information can be inferred—such as a report covering a single person in a group. Removing names from a report does not automatically prove the data is no longer identifiable.

### 3.2. Examining the Entire Lifecycle and Data Copies

Confidentiality requirements must cover places data passes through:

```text
Collection -> Transit -> Processing -> Storage -> Export/sharing -> Retention/deletion
                              |          |
                              v          v
                          Cache/logs   Backups
```

A well-authorized API can still be undermined by a public export file. A UI masking fields can still send full data to the browser. Error messages or search result counts can also disclose information within protected scope.

Related controls typically include data classification, data minimization, server-side permission checks, transit and storage protection, key management, export file controls, and log data limits. Retention periods and deletion procedures must also define scope across primaries, replicas, and backups; do not promise “instant deletion everywhere” when actual design cannot meet it.

Encryption protects data under specific conditions. It does not stop a service permitted to decrypt from returning data to the wrong person. Key management and key usage permissions are therefore part of the requirement, rather than merely writing “data is encrypted.”

### 3.3. Example Requirement and Acceptance Criteria

**C-01 — Do Not Disclose Learning Results Outside Permitted Scope**

> For all requests to read individual results via detail, list, search, export, and file download APIs, the system must verify authenticated identity, tenant scope, permission over the learner or class, and publication status. When conditions are unmet, the system must return neither protected result contents nor metadata and must not generate export files containing that data. Do not rely solely on client-sent learner IDs or `tenantId` as grounds to allow access.

Acceptance criteria for the hypothetical system include:

1. Learner A does not receive learner B’s results when swapping object IDs, even when both belong to the same tenant.
2. A tenant A member does not receive results belonging to tenant B across access paths in scope, with caching enabled and disabled.
3. Users permitted to read results still do not receive unpublished results if policy allows viewing only after publication.
4. Authorized users receive the right allowed data, avoiding an implementation that denies everyone.
5. Export files and file download paths adhere to the same permission scope; error responses and logs contain no prohibited data per defined contract.

Requirement IDs in this lesson are illustrative only. In an actual project, manage versions, owners, and corresponding evidence links.

## 4. Integrity: Protecting Data and State Against Unauthorized Changes

### 4.1. Integrity Does Not Mean Data Can Never Change

An instructor may need to revise a grade after resolving a grade appeal. Data changes yet remains intact if the right person performs it under the right conditions, within the right scope, with history per policy.

Conversely, properly formatted data can still be modified without authorization. A score of 8 sits between 0 and 10, yet if a learner edits their own score to 8, type checking and range validation alone fail to protect integrity.

When specifying, separate the questions:

| Question | Example controls to consider |
|---|---|
| Who may modify? | Instructor authorization by class, role, and operation type. |
| Which data may change? | Disallow client reassignment of submission owner or tenant. |
| When may it change? | Post-lockout grade edits follow an authorized reopening procedure only. |
| Which state may transition to which state? | Submissions are recognized only after contents are persisted per intake commitment. |
| What happens when two changes occur concurrently? | Detect stale versions, avoid silently overwriting newer changes. |
| How is the change proven? | Record principal, version, timestamp, and reason per audit policy. |

Integrity often involves both individual values and relationships between data items. A properly formatted grade record attached to the wrong submission or wrong learner is still wrong. A “submitted” confirmation returned before durable persistence can put business state at odds with actual data.

### 4.2. Protecting Against Operational Mistakes, Concurrency, and Abuse

Integrity threats do not come solely from deliberate attackers. They also include mistyped entries, wrongly scoped import files, replayed requests, concurrent processing, and defects in background jobs.

For example, two instructors open version 17 of a grade record simultaneously. The first saves version 18. If the second saves data based on version 17 and the system silently overwrites, the first change can be lost.

A behavior to specify is:

```text
Grade edit request carrying expected version 17
    -> verify permissions and business rules
    -> update only if current version is still 17
    -> if already 18: report conflict, do not overwrite
```

Version checking and updating must form an appropriately atomic operation so two requests cannot pass a disconnected check step together. Requirements should state the desired outcome; design selects the suitable transaction, lock, or concurrency control mechanism.

For submissions, retrying a request after connection loss also needs rules. If the system supports idempotency keys, the same key with the same payload within a defined scope must return the same intake result; the same key with a different payload must be handled per conflict contract. Document whom the key binds to, which assignment, and how long it is retained.

### 4.3. Hashes, Source Authentication, and Logs Serve Different Roles

A hash value can detect whether data differs from a reference copy **only if the reference copy is protected or obtained from a trusted source**. If someone modifying a file can also modify the hash stored alongside it, recomputing and seeing a match does not prove the file is valid.

Depending on the threat model, design may require integrity and origin authentication mechanisms such as MACs or digital signatures, alongside appropriate key management and verification points. These mechanisms do not by themselves prove business correctness of the content or that the signer was authorized for every action.

Audit logs assist detection and investigation of changes; they do not replace permission checks before modifying data. Logs themselves also need protection against unauthorized access, modification, deletion, and loss. Do not call every log file “immutable” without specifying protection mechanisms and limits.

### 4.4. Example Requirement and Acceptance Criteria

**I-01 — Authorized Grade Edits Without Losing Concurrent Updates**

> Only instructors currently assigned to grade the corresponding class may edit grades during allowed periods. Every update must validate grading rules, expected version, and tenant scope. Updates based on stale versions must be rejected without modifying the grade. Every successful update must link to an audit record containing principal, target, before/after values, timestamp, and reason per approved data policy.

The requirement for before/after values applies only to the separately controlled grade audit log in this example, not to general application logs. Read permissions and retention duration must be defined because grades constitute personal data in this context.

Acceptance criteria include testing unauthorized users, wrong class, locked period, rule-violating values, and two concurrent updates. Given two requests with the same expected version, at most one change succeeds per the chosen versioning policy; the remaining request receives a conflict result and can reload data.

The relationship between data and trail must also be tested. If the system records a grade change successfully yet lacks a guaranteed path producing the corresponding audit record, the requirement is unmet. Design must state how failures in the log writer or forwarder are handled—such as persisting events durably within the same transaction and forwarding upon commit. Do not assume every system must use the same mechanism.

## 5. Availability: Usable on Time by Authorized Principals

### 5.1. Running Service Is Not Enough to Call Available

Availability must tie to business journeys. A server that responds yet cannot read exams, cannot save submissions, or always returns dependency errors leaves the related function unavailable to users.

Define:

- Which function needs to be usable: viewing courses, downloading exams, submitting work, or grading.
- Who are legitimate users and which input requests qualify for service.
- When use is needed: continuously, during business hours, or during an assessment window.
- Which load, capacity, and dependencies fall within the committed scope.
- Which outcome counts as success and within what time limit.

Blocking an unauthorized request is a protective behavior, not an availability failure of the protected function. However, if legitimate users are blocked due to misconfiguration, authentication bugs, or ill-suited rate limits, that impact must be reflected in service evaluation. Do not arbitrarily exclude failures just to make metrics look better.

### 5.2. Common Availability Threats

Availability loss can stem from abuse or ordinary incidents: traffic spikes, overly expensive queries, full queues, exhausted storage, deployment bugs, lost connectivity to the identity service, or one tenant consuming most shared resources.

Controls such as rate limits, resource quotas, workload isolation, timeouts, redundancy, and recovery must derive from concrete scenarios. For instance:

- Per-tenant limits so one organization does not exhaust resources for other organizations.
- Processing budgets for report exports to protect resources dedicated to assignment submissions.
- Controlling retries so a dependency outage does not trigger an unbounded retry storm.
- Observability and alerting when capacity, latency, or error rates approach limits.

There is no default rate-limit threshold suitable for every system. Thresholds must account for legitimate demand, load distribution behavior, how principals are identified, and responses when limits are exceeded. Limiting solely by IP address can affect many users sharing one network.

### 5.3. Measuring Availability by Meaningful Outcomes

An illustrative metric is:

```text
On-time success rate =
    Number of valid requests achieving business outcome within deadline
    ------------------------------------------------------------------
                   Total number of valid requests
```

Out of 100,000 eligible requests, if 99,900 complete on time, the rate is 99.9%. The formula is meaningful only when “eligible,” “complete,” deadline, measurement window, and observation point are defined.

For example, submission must count as successful only when submission contents are durably persisted per commitment with a corresponding confirmation ID, not merely when the API returns HTTP 2xx. False success responses can make technical metrics look good while simultaneously violating business integrity and availability.

**SLI** is a service level indicator; **SLO** is the target set for that indicator. A monthly aggregate ratio can mask severe failures during an assessment window. Thus, examine critical windows, functions, and tenant groups as risk requires.

### 5.4. Example Requirement and Acceptance Criteria

**A-01 — Accepting Submissions During Assessment Windows**

> During each 60-minute assessment window of the hypothetical system, with up to 2,000 concurrent active users, peak traffic of 100 submission requests per second, and payload size not exceeding 256 KiB per request, at least 99.9% of valid submission requests must be durably accepted and return a confirmation ID within 5 seconds. The p95 of completion time for successful requests must not exceed 2 seconds within the same measurement window.

All numbers in this requirement are **assumptions for learning how to specify**, not default recommendations for a live product. “Durably accepted” must be defined by the project according to which failure types must be survived; writing only to process memory does not satisfy a commitment to retain submissions when the process stops.

The measurement contract for the example must also record:

- Valid requests are those with an authorized principal, well-formed content, before deadline, and belonging to an open assessment window. Rules for retried requests must align with idempotency policy.
- Timing starts when the service gateway receives the full request—covering authentication, authorization, processing, and persistence—and ends when the gateway finishes sending the confirmation response. User network transit time sits outside this measurement and needs a separate metric if the product commits to device-side experience.
- Internal dependency errors or identity check failures causing an otherwise valid request not to be processed must be recorded under agreed measurement rules; do not turn them into invalid inputs to exclude them from samples.
- Load testing must define tenant distribution, ramp-up pace, cache state, payload sizes, and background load such as report exports.
- Measure on-time success rate and latency together. Good p95 across a few successful requests does not compensate for most requests failing.

### 5.5. Backups, Durability, and Recovery Are Related but Not Identical

Availability relates to recoverability yet does not reduce to merely having backups. A backup file can be corrupted, missing decryption keys, version-incompatible, or contain tampered state. Drills are required to verify the service and protective properties actually restore.

Two commonly used targets are:

| Concept | Meaning | What must be defined when writing requirements |
|---|---|---|
| RTO — Recovery Time Objective | Target time to restore service after an outage. | From which milestone counting starts, when which functions become usable, which incident types and scope apply. |
| RPO — Recovery Point Objective | Target maximum data loss interval measured in time. | Which data may be lost, relative to which milestone, incident types, and how recovery point is proven. |

For instance, a 30-minute RTO and 5-minute RPO mean different things: one speaks to time to resume service, the other speaks to the span of data that may not be recoverable. These are independent examples to distinguish concepts, not inherently acceptable levels for confirmed submissions.

If the business requires zero loss of confirmed submissions in a specific failure scenario, durability requirements must state that explicitly and architecture must meet it. You cannot use an RPO target permitting 5 minutes of data loss to simultaneously claim every confirmed submission is safe within the same incident scope.

Recovery must also preserve authorization. Restoring an old copy can bring back revoked instructor permissions or locked accounts. Procedures must handle permission and session states per current policy before reopening sensitive access. This handling duration must be included under the published definition of recovery completion.

## 6. The Three Objectives Interact and Can Conflict

CIA is not three independent pillars. One incident or design decision can impact multiple objectives at once.

| Situation | CIA impact | Decision to clarify |
|---|---|---|
| API returns wrong user’s results | Violates confidentiality; can lead to unauthorized edits if sharing the same authorization bug. | Scope of principal, tenant, resource, and action checks on every processing path. |
| Grade data is deleted without authorization | Loses integrity and can make lookup functions unavailable. | Delete permissions, change detection, recoverability, and post-recovery verification. |
| Report export load stalls submissions | Loss of availability on one journey even while the overall system still responds. | Quotas and resource priorities across workload types. |
| Logs record entire submissions for investigation | Can aid investigation yet creates additional disclosure risk. | Minimum required data, read permissions, retention limits, and masking rules. |
| Authorization service fails | Risks availability loss; failing open threatens confidentiality and integrity. | Policy when permissions cannot be established, fallback mechanisms, and limits on cached permissions. |
| Backup decryption key is lost | Data may stay confidential yet cannot be recovered. | Key lifecycle management, permission separation, and drills restoring keys alongside data. |

### 6.1. Do Not Automatically Drop Controls to Boost Availability

When the permission service is unresponsive, “letting every request through so users can keep working” can turn an availability incident into a data disclosure or unauthorized modification incident. For result reads and grade edits, specify taking no action without a valid basis to allow.

A system may use cached permission state if design and requirements allow. In that case, document action scope, maximum age of permission data, revocation lag, and invalidation conditions. This is a risk decision requiring explicit acceptance, not a silent exception inside error-handling code.

### 6.2. Do Not Optimize One Objective by Destroying Business Meaning

Denying everyone prevents data leaks yet fails availability. Allowing everyone to edit grades reduces blocks yet destroys integrity. Keeping all data forever may ease investigation yet enlarges disclosure scope and data management burden.

Solutions must protect legitimate actions under agreed conditions. When conflicts arise, document impacts, options, owners, and evidence to collect. If a conflict between two requirements remains unresolved, clarify or adjust requirements with justification before considering design compliant.

## 7. Translating CIA into Verifiable Security Requirements

### 7.1. Process from Asset to Evidence

A practical workflow consists of six steps:

1. **Select asset or journey.** For example, submission, grade modification, or report download.
2. **Describe impact upon losing each CIA objective.** Who is impacted, which operations suffer, and how long could it last?
3. **Identify threats and trust boundaries.** Who can act, via which path, with which permissions and assumptions?
4. **Write mandatory responses.** Allow, deny, detect, record, rate-limit, or recover under concrete conditions.
5. **Set acceptance criteria.** Observable outcomes, thresholds, environment, data, and test scope.
6. **Connect to architecture and evidence.** Enforcement points, configurations, tests, drills, and owners.

A short statement template you can use:

```text
[Requirement ID]
For [asset/action], when [principal or event] occurs
under [conditions and scope], the system must [response].
Accepted when [outcome and metric] is verified by [evidence].
Assumptions/exceptions: [...]
Owner: [...]
```

Not every requirement needs percentages. “Do not alter grades when permission check fails” is a verifiable property. Conversely, “grade modification must be 100% secure” states nothing observable or testable.

### 7.2. Illustrative Traceability Matrix

| Risk | Primary objective | Requirement | Related architectural points | Evidence |
|---|---|---|---|---|
| R-01: viewing another person’s results | Confidentiality | C-01 | Server-side permission checks, scoped queries, caches, and file download paths | Direct API, export, and download tests using authorized/unauthorized principals |
| R-02: unauthorized grade edit or lost concurrent update | Integrity | I-01 | Grading policy, version-controlled updates, audit emission path | Permission, rule, and concurrency tests; trail reconciliation |
| R-03: load spike prevents accepting submissions | Availability | A-01 | Resource allocation, rate limiting, submission persistence, and identity dependency | Load tests per measurement contract; verify persisted data and confirmation IDs |
| R-04: restoring data brings back stale permissions | All three | Dedicated recovery requirement needing specification | Backups, key management, data restoration, and permission state reconciliation | Drill verifying data, permissions, and timing before reopening service |

The final row intentionally shows a risk lacking a complete requirement. Recognizing a gap is better than assigning a polished-looking requirement ID that lacks incident scope, recovery targets, and check criteria. The project must complete that requirement before accepting the recovery design.

Categories such as authentication, authorization, data protection, logging, and recovery do not map one-to-one to CIA. Authentication can protect both confidentiality and integrity; logging supports detection and investigation yet also needs confidentiality protection; recovery must address both data and permissions. Multiple objectives may be attached to the same requirement if relationships are explained clearly.

## 8. Choosing Evidence Matched to Each Objective

### 8.1. Testing Both Prohibited and Allowed Cases

For C-01, test unauthorized principals, wrong tenant, wrong class, unpublished results, cache hits, and data export paths. At the same time, prove authorized users receive the right data within scope.

For I-01, verify no business state changes on denial, not merely observing status codes. Test boundary data, invalid state transitions, retried requests, and concurrency. When updates succeed, grade, version, and trail must be consistent per commitment.

For A-01, observe both intake outcomes and timings/error rates. Verify persisted data under load, impact of report export load, and failure distribution across tenants. Fault-injection tests must have controlled scope and safe conditions for the target environment.

### 8.2. Example Acceptance Case for Integrity

```text
Given:
  Instructor G has permission to edit grades for class L.
  Grade record S belonging to L is at version 17.

When:
  Two valid update requests are sent with expected version 17.

Then:
  Only one request succeeds per version-control policy.
  The other request receives a conflict outcome without overwriting data.
  The stored grade matches the successful request.
  Version and audit record match the accepted change.
```

Additional cases are needed for insufficient permissions and audit dependency failures per defined policy. The case above verifies only one aspect of the requirement, not the entire system’s security posture.

### 8.3. Limits of Test Results

“No data exposure observed in the test suite” is evidence for the tested scope, not proof that every possible disclosure vector is absent. Similarly, one successful restoration does not guarantee every disaster type is handled.

Results must attach to software version, configuration, data, load model, fault types, and assumptions. Combine requirement review, design review, testing, configuration checks, and drills based on the requirement’s nature. Checking that encryption is enabled or an authorization function exists does not substitute for observing actual protective outcomes.

When the system changes, revisit related evidence. Adding a new API can open a disclosure path; changing submission storage can alter durability; moving key locations can impact recovery. Traceability links help pinpoint exactly which requirements need re-verification.

## 9. Common Misunderstandings

| Statement | Why incorrect or insufficient? | More useful phrasing |
|---|---|---|
| “Security means data is not leaked.” | Ignores unauthorized modifications and ability to serve legitimate users. | Analyze confidentiality, integrity, and availability per asset. |
| “Logged in means allowed to view data.” | Identity does not determine all object-level permissions. | Check permissions by action, resource, tenant, and context. |
| “Encryption solves all of CIA.” | Does not automatically protect API permissions, business correctness, or recoverability. | State threats and conditions encryption protects against, along with complementary controls. |
| “Hashes match so data is definitely valid.” | Reference copies may be tampered with alongside data; invalid business data also has hashes. | Identify trusted reference sources and distinguish tamper detection from business validation. |
| “HTTP 200 means submission succeeded.” | Response may not reflect durable persistence state. | Define success as submission accepted durably with corresponding confirmation ID. |
| “Backups mean sufficient availability.” | Unknown how long recovery takes, what is lost, and post-recovery permission state. | Set recovery targets per incident and run drills with data, keys, and permissions. |
| “Good SLO means every tenant is served well.” | Aggregate metrics can hide failures for one group or critical window. | Pick additional observation angles by journey, tenant, and risk window. |
| “More logs means safer.” | Can expose secrets, consume resources, and create extra data to protect. | Log sufficiently for purpose with clear fields, read rights, and retention limits. |

## 10. Applied Exercise

The platform wants to add bulk grade import from files uploaded by instructors. The job can run in the background, return line-by-line results, and allow downloading an error report.

Build a specification following these steps:

1. List assets in the input file, affected grade data, error reports, logs, and temporary copies.
2. For each CIA objective, state at least one risk with a concrete actor/source and consequence.
3. Write one requirement preventing data disclosure outside authorized classes or tenants, one protecting grade updates, and one for on-time job intake/processing.
4. Define handling when the file contains invalid rows, the job is resubmitted, instructor permissions are revoked while queued, or the system halts midway.
5. Choose verification criteria for success, denial, partial success if allowed, and failure recovery. State clearly whether import must be atomic or may accept row-by-row.
6. Link requirements to permission checks, job management, update transactions, logging, and recovery. State one trade-off decision along with acceptance conditions.

A good solution must clarify that a structurally valid file does not prove the uploader has permission to edit every row; error reports can also disclose data; and queuing a job does not equate to grades having been updated successfully.

By the end of this lesson, learners should be able to distinguish the three CIA objectives, analyze impacts by asset, and express them as concrete system obligations. Requirements become useful for development only when they carry scope, responses, verification criteria, and links to risks, architecture, and appropriate evidence.
