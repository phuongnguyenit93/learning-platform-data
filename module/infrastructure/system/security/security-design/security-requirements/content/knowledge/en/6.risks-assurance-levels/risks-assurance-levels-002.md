# Threat, Vulnerability, and Impact

## 1. Lesson Objectives

In information security analysis, statements like "the system is at risk of attack," "there is a critical vulnerability," or "security must be increased" are usually insufficient for writing verifiable requirements. You must determine what could happen, what conditions allow it to happen, and what consequences must be prevented or limited.

The three foundational concepts are:

- **Threat:** a source or event capable of causing harm in a specific context.
- **Vulnerability:** a weakness in design, implementation, configuration, process, or operations that can be exploited or triggered to cause consequences.
- **Impact:** the consequences to assets, people, operations, or business objectives when an event occurs.

In the **Risks and Assurance Levels** chapter of the security requirements module, these three concepts connect protection objectives to threat models, architecture, requirements, and test evidence.

After this lesson, you can distinguish the three concepts, write an evidence-based risk scenario, explain how controls are selected, and identify the evidence needed to trust that requirements are met.

Scales, durations, and quantities in the examples are **illustrative assumptions**, not mandatory thresholds for every system.

## 2. Distinguishing Through a Simple Scenario

A learning platform provides an API to download student submissions. Users must log in, but the API only looks up the file by submission ID without checking whether the caller has permission for that submission.

| Component | Content in Scenario |
| --- | --- |
| Asset to protect | Submission content and student privacy |
| Threat source | An account holder wanting to read someone else's submission |
| Threat event | That user requests downloading a submission outside their permitted scope |
| Vulnerability | API lacks authorization checks on the specific submission |
| Prerequisites | Valid session, reachable API, and ability to reference target submission |
| Impact | Someone else's submission content is disclosed; assessment fairness may be affected |
| Controls to consider | Server-side authorization check by caller, action, and submission |
| Evidence | Unauthorized test account is denied on both the API and the actual download path |

In this scenario:

- "A user intending to read another's submission" is a threat source, not a vulnerability.
- "Sending a request to read an unauthorized submission" is a threat event.
- "Missing per-submission authorization check" is a vulnerability.
- "Submission exposure" is the direct consequence.
- "Impact on assessment fairness" is the downstream business consequence.

Successful login only confirms an identity under the mechanism used. It does not prove that person is allowed to read every submission.

## 3. Threat: What Can Cause Harm?

### 3.1. Separating Threat Source and Threat Event

The word "threat" is often used broadly in discussions. To avoid ambiguity, record separately:

- **Threat source:** who or what could cause the event.
- **Threat event:** the action or occurrence that could affect the system.

Examples:

| Source | Possible Event |
| --- | --- |
| External actor | Sends automated login attempts using leaked credentials |
| Logged-in user | Accesses documents or submissions outside granted permissions |
| Compromised admin account | Modifies permissions, deletes data, or alters security configurations |
| Operations staff | Accidentally deploys a policy allowing public access |
| Dependent device or service | Fails or goes down, causing security functions to stop working |
| Physical environment incident | Power or connectivity loss interrupts the service |

Not all threat sources are intentional. Mistakes, hardware failures, and environmental events can also cause loss of confidentiality, integrity, or availability.

### 3.2. Writing Events as Specific Actions

"Hackers" is too broad a description. A design-useful description must state the action, access path, and target:

> A user with a student session calls the submission download API to retrieve another student's submission content.

This description is clearer than "system gets hacked" because it identifies the authorization check point and allows designing test cases.

Similarly:

- "Malware" is a category of tool or agent; specify whether malware could read keys, encrypt data, or stop a specific service.
- "Data leak" mainly describes an outcome; add which event leads to that outcome.
- "Login attack" should be made specific: password guessing, credential stuffing, session hijacking, or recovery abuse.

### 3.3. Placing Capabilities and Existing Permissions in Context

Two threat sources wanting to read data have very different conditions:

- An unauthenticated user only reaches public entry points.
- A student has a valid session and can call business APIs.
- A service has a machine identity with certain access rights.
- An administrator can modify configurations or permission policies.

Do not assume every actor starts with admin rights. If a scenario requires compromising an admin account first, that condition must be stated explicitly or linked to another scenario.

Conversely, do not exclude logged-in users from the threat model. A legitimate identity can still perform actions outside permitted scope.

## 4. Vulnerability: Where Does the Weakness Lie?

### 4.1. Vulnerabilities Can Exist Outside Source Code

Vulnerabilities are not just coding bugs:

| Location | Example Vulnerability | Action or Consequence Facilitated |
| --- | --- | --- |
| Design | One identity can delete both live data and all backups | A single compromise can destroy both service and recoverability |
| Source code | Checks login only, not resource-level authorization | Users read or modify out-of-scope data |
| Configuration | File store unintentionally allows anonymous access | Unauthorized parties retrieve data |
| Identity management | Permissions of departed members are not revoked on time | Access continues after need ends |
| Process | Account recovery does not verify identity sufficiently | Requester takes over an account via support channels |
| Operations | Failure to detect that audit stream stopped sending | Delayed detection or missing investigation evidence |
| Architectural dependency | Critical component has an unaddressed single point of failure | One incident takes down multiple services |

An unimplemented measure is not automatically a vulnerability in every context. You must explain which scenario that measure addresses and why its absence enables harm.

For example, "no firewall product X yet" is not a vulnerability description. "Admin endpoint accepts connections from networks running untrusted code, violating designed boundaries" is a more concrete description.

### 4.2. Distinguishing Vulnerability from Attack Surface

Attack surface is where actors can interact: public APIs, file upload portals, admin accounts, or integration paths.

An API exposed on the Internet does not itself prove the API has a vulnerability. It clarifies the access path and may affect scenario likelihood.

Conversely, an internal-only service can still have vulnerabilities. That weakness could be reached from a compromised account, another service, or an internal user.

Record separately:

- Access path.
- Required permissions or conditions.
- Specific vulnerability.
- Controls currently limiting that path.

### 4.3. Distinguishing Suspicion from Confirmed Evidence

A scan result or design observation may be a lead, not sufficient proof of exploitability in the actual system.

Illustrative statuses can be used:

| Status | Proper Recording |
| --- | --- |
| Hypothesis to verify | Unconfirmed whether endpoint enforces authorization in shared layer |
| Substantiated finding | Identified a processing path that bypasses authorization policy |
| Confirmed by testing | Test account A read test data of B outside policy |
| Mitigated | Access path blocked, though root cause is not yet fixed |
| Fixed and verified | Original test fails as expected; legitimate flow still works |

Do not claim "no vulnerabilities" merely because a tool detected no issues. Conclusions must be bounded by the tested scope, configuration, version, and inspected processing paths.

A vulnerability may exist without confirmation that it is reachable in the environment under review. In that case, record the unknowns and verification tasks rather than concluding it is definitely exploitable or completely risk-free.

## 5. Impact: Which Consequences Matter?

### 5.1. Tracing from Technical to Business Consequences

A good impact analysis explains the consequence chain:

> Unauthorized read of submission -> submission content disclosed -> others can copy before deadline -> affects assessment fairness.

Another chain:

> Submission store and backups deleted -> submitted work cannot be recovered -> resubmission or regrading required -> disrupts training schedule.

Not every chain needs to end in monetary loss. Privacy, result correctness, business deadlines, and operational continuity can all be values worth protecting.

### 5.2. Considering Confidentiality, Integrity, and Availability

| Property | Impact Question | Example |
| --- | --- | --- |
| Confidentiality | Who could learn what they are not permitted to know? | Exposure of submissions, personal data, or tokens |
| Integrity | What is modified, created, or deleted without authorization? | Altered grades, changed submission owner, modified operational instructions |
| Availability | Who cannot use which function, and for how long? | Unable to submit near portal closing time |

One event can impact multiple properties simultaneously. Admin account compromise can lead to reading data, modifying permissions, and stopping the service.

Distinguish substantiated consequences from assumed consequences. If only one test record was confirmed read, do not report that all production data was stolen. Potential impact scope should be analyzed separately, while actual damage requires separate evidence.

### 5.3. Scope, Timing, and Recoverability Change Impact

Factors to record:

- Number of accounts, documents, or processes potentially affected.
- Sensitivity of the data and granted permissions.
- Whether the event occurs before, during, or after a critical business moment.
- Outage duration and availability of workarounds.
- Ability to detect tampering, identify the correct version, and recover.
- Ability to revoke exposed data or leaked credentials.
- Impact on downstream parties and shared systems.

A one-hour outage may be handled via a maintenance window during off-peak hours, but cause severe impact during the final hour of an exam. Impact level must be tied to that context.

Backups can reduce data loss consequences if restorable. Backups cannot recall data that unauthorized parties have already downloaded.

### 5.4. Impact Scales Need Criteria

Example qualitative scale:

| Illustrative Level | Indicators for Discussion |
| --- | --- |
| Low | Localized impact, simple remediation, within agreed business tolerance |
| Medium | A group of users or process significantly affected, requires organized intervention and recovery |
| High | Widespread disclosure of sensitive data, critical business outcomes corrupted, or service exceeds outage tolerance |

This is a discussion template, not sufficient criteria for automated rating. Owners must confirm concrete thresholds, such as which data groups count as sensitive, what outage durations are unacceptable, and which processes are critical.

Do not use record count as the sole criterion. A single key could grant system-wide admin privileges even though it is just one record.

## 6. Combining the Three Concepts into a Risk Scenario

### 6.1. Scenario Structure

A practical template:

> Within [scope and conditions], [threat source] could perform [event] via [access path], exploiting [vulnerability or weak condition], impacting [asset] and leading to [consequences].

Example:

> In the production environment, a user with a student session could call the submission download API to request another user's submission. If the API does not check authorization on the target submission, submission content could be disclosed outside class scope, affecting privacy and assessment fairness.

After the description, record:

- Evidence or assumptions regarding the vulnerability.
- Existing controls and where they are enforced.
- Contextual likelihood.
- Impact and rationale.
- Unknowns, who will verify them, and when results are needed.
- Treatment decision and residual risk.

### 6.2. Relationship Diagram

```mermaid
flowchart LR
    S[Threat source] --> E[Threat event]
    V[Vulnerability and conditions] --> E
    E --> A[Impacted asset]
    A --> I[Business consequences]
    C[Controls] -. limit occurrence path .-> E
    C -. limit consequences .-> I
    B[Evidence] --> J[Assessment confidence]
```

The diagram is not a probability formula. A control may prevent the event, limit scope, support detection, or support recovery. Specify clearly which effect is expected.

### 6.3. Risk Is Not Synonymous with the Three Concepts Above

**Risk** is an assessment of the likelihood and consequences of a scenario in a specific context. It is not merely the name of a threat, a list of vulnerabilities, or an impact level.

- Having a threat source does not mean the event will definitely occur.
- Having a vulnerability does not mean every actor can reach it.
- High impact does not mean high likelihood.
- Low likelihood does not automatically make consequences acceptable.
- Not knowing a vulnerability is not proof that all harm paths have been eliminated.

Assessment quality depends on how assumptions, evidence, and scope are recorded, not just on a "high" or "low" label.

## 7. End-to-End Example: Protecting Submissions on a Learning Platform

### 7.1. Context and Boundaries

A platform has a submission API, file store, grading service, admin portal, and backup store. In this example:

- Students may only read their own submissions.
- Graders may only access submissions within their assigned scope.
- The grading service may only retrieve submissions assigned to its task.
- Operators manage the service but do not implicitly have permission to use submission contents for arbitrary purposes.
- Submissions and grades must be preserved accurately through the assessment retention period.

Initial analysis yields three scenarios. Unverified weaknesses are recorded as assumptions; only after testing or inspection do they become confirmed findings.

### 7.2. Three Distinct Scenarios

| ID | Threat: Source and Event | Vulnerability or Weak Condition | Impact |
| --- | --- | --- | --- |
| R-01 | Student requests downloading another's submission | Assumption: API checks login only, not per-submission authorization | Submission exposure, privacy and assessment fairness impact |
| R-02 | Compromised grading service identity used to alter grades | Assumption: same identity has permission to fetch submissions and modify grades outside the task | Unauthorized modification of academic results |
| R-03 | Compromised operator account or human error destroys data and copies | Assumption: one role can delete both live storage and all recovery sources | Loss of submissions, grading disruption, rework required |

The three scenarios may share assets yet require different controls:

- R-01 requires object-level authorization across all read paths.
- R-02 requires restricting service identity, actions, and task scope.
- R-03 requires restricting destructive privileges and keeping recovery sources outside ordinary operator deletion scope.

MFA for operator accounts may help reduce some account compromise paths in R-03. It does not fix the authorization bug in R-01 and cannot prevent all mistakes by an authenticated account.

### 7.3. Building an Evidence-Based Risk Register

An entry for R-01 could be presented as:

| Field | Illustrative Value |
| --- | --- |
| Asset | Submissions and attached files |
| Scope | Read, preview, direct download, and export APIs |
| Owner | Learning product team |
| Threat source | Student account holder |
| Event | Requesting out-of-scope submission |
| Vulnerability to verify | Authorization checks not consistently enforced across each read path |
| Initial evidence | None yet; need design inspection and testing with synthetic data |
| Potential impact | Content exposure and assessment fairness impact |
| Likelihood | Inconclusive prior to verifying access conditions |
| Planned controls | Shared authorization policy enforced at content-serving points |
| Closure condition | Out-of-scope read paths denied; legitimate flows work properly |
| Residual risk | Need further assessment of sharing downloaded files and legitimate account compromise |

If testing later confirms student A can read B's test submission, update the evidence strictly for that scope. Do not turn a test-data finding into a claim that a production breach occurred.

## 8. Assessing Likelihood and Prioritizing Treatment

### 8.1. Factors Supporting Assessment

For each scenario, examine:

- Can the actor reach the entry point?
- Which account, role, or privilege escalation step is needed first?
- Is the vulnerability confirmed or still an assumption?
- What skills, time, or resources are required?
- Can the event be automated or repeated?
- Where do existing controls prevent, detect, or limit the action?
- Is there a dependency whose failure would render controls ineffective?
- Which time horizon and environment does the analysis cover?

"Possible" does not mean "frequent." Without data to estimate frequency, use a reasoned qualitative scale instead of inventing probabilities.

### 8.2. A Matrix Is Only a Decision-Structuring Tool

An illustrative prioritization matrix:

| Likelihood / Impact | Low | Medium | High |
| --- | --- | --- | --- |
| Low | Low priority | Medium priority | Requires separate review and authority confirmation |
| Medium | Medium priority | High priority | High priority |
| High | Medium priority | High priority | Very high priority |

This table is an illustrative rule of a hypothetical organization. It does not prove risk has been measured accurately and does not automatically authorize release.

If numbers are assigned to levels, multiplying ordinal numbers merely creates a conventional index. Do not interpret the result as actual probability or expected financial loss without suitable models and data.

Scenarios with consequences exceeding business tolerance may require separate decisions even if likelihood is rated low.

### 8.3. Assessing Pre-Control and Post-Control Risk

Agree on which state is being assessed:

- **Before controls under consideration:** consequences and likelihood without the planned group of measures.
- **Current:** accounting for existing controls that have evidence of operating.
- **Residual post-treatment:** accounting for implemented and verified measures.

Do not lower the risk level simply because a measure has been added to a plan. "Created a to-do item" is not "reduced risk."

A control may change likelihood, impact, or both. Auditing generally supports detection and investigation; it does not prevent the first unauthorized read. Recovery can reduce outage duration; it does not resolve all consequences of data disclosure.

## 9. Translating Scenarios into Security Requirements

### 9.1. Avoid Jumping Straight from Risk Name to Product

Saying "there is an unauthorized access risk so buy another security tool" skips the harm mechanism. First define the behavior the system must guarantee.

Requirement template:

> For [asset and environment], [component or subject] must [behavior or limit] when [condition], achieving [outcome or threshold]. Verify by [method] and retain [evidence].

A requirement must tie back to a specific threat path or consequence. It also needs an implementer and an outcome approver.

### 9.2. SEC-01 — Authentication and Session Revocation

All submission access paths not approved for public access must require an authenticated identity and a session still permitted for use. When a session is revoked at an authoritative source, receiving endpoints must stop accepting the session within at most 5 minutes as assumed in this example.

- Related: R-01 and compromised account conditions.
- Enforcement points: identity service, session management, and receiving APIs.
- Verification: test invalid, expired, and revoked sessions across each read path.
- Pass criteria: no submission content is served outside defined conditions.
- Evidence: endpoint matrix, revocation timestamps, and test results.

This requirement does not replace per-submission authorization checks. Users with valid sessions must still satisfy SEC-02.

### 9.3. SEC-02 — Per-Submission Authorization

Read, preview, file download, and export APIs must check the identity's permissions for the action and target submission before providing data. Permissions must be determined from an authoritative source; do not trust owner or role fields self-declared by the client.

- Related: R-01.
- Enforcement points: authorization layer and every content-serving path.
- Verification: student A accesses B's test submission; grader accesses out-of-assignment submission; unauthorized identity calls download path directly.
- Pass criteria: unauthorized requests are denied, with no exposure of protected content or previews.
- Positive testing: students read their own submissions and graders read assigned submissions.
- Evidence: permission policies, test data, and results per access path.

### 9.4. SEC-03 — Service Identity Restrictions

Grading service identities must be separated per environment and hold only permissions needed for assigned tasks. An identity that fetches submissions must not implicitly modify every student's grades or administer accounts.

- Related: R-02.
- Enforcement points: service identity provisioning, API policies, and task binding.
- Verification: use a task identity to read unassigned submissions, modify out-of-scope grades, and call admin APIs.
- Pass criteria: out-of-scope operations are denied; assigned submission processing still completes.
- Evidence: permission matrix, effective configurations, and test results.

If the architecture requires a component to write results, specify which tasks that component may write for and how results are validated. Do not solve it by granting broad permissions to all processes.

### 9.5. SEC-04 — Protecting Data and Copies

Submissions, attachments, exports, and backups must be stored in approved systems, with data in transit and at rest protected per confirmed policy. File stores must not allow anonymous access contrary to intended usage scope.

- Related: R-01 and disclosure paths outside the main API.
- Enforcement points: file store, transport channels, exports, and backups.
- Verification: attempt unauthenticated direct access; inspect public access policies and protection configurations across storage locations.
- Pass criteria: no out-of-policy read paths; actual configuration and state match requirements.
- Evidence: inventory of storage locations, effective policies, and test results.

Encryption does not fix object-level authorization bugs. SEC-04 and SEC-02 address different conditions and require separate evidence.

### 9.6. SEC-05 — Auditing and Anomaly Detection

In-scope operations denied due to authorization failures, permission changes, grade changes, and data or backup deletions must generate events containing identity reference, action, target asset, timestamp, and outcome. Do not log submission contents, passwords, or full tokens in events.

In this example, events must reach the central audit store within at most 5 minutes. Alerts for threshold-exceeding behavior must have confirmed specific rules stating count, time window, recipients, and deduplication handling.

- Related: R-01, R-02, R-03.
- Enforcement points: audit sources, forwarders, log store, and alerting mechanisms.
- Verification: generate successful and denied actions, measure latency, and inspect event contents.
- For chosen alert rules, generate synthetic event sequences below and above thresholds to test.
- Evidence: scrubbed events, latency measurements, and alert records.

Unconfirmed thresholds are an incomplete specification, not a completed pass condition. Having logs does not mean unauthorized access has been prevented.

### 9.7. SEC-06 — Restricting Destructive Permissions on Recovery Sources

Ordinary operational identities must not be able to delete or render unusable all recovery sources for submissions. Permissions for backup stores and keys needed for recovery must be designed so that a single compromised scope cannot simultaneously destroy live data and all recovery sources.

- Related: R-03.
- Enforcement points: permission policies, backup store, keys, and recovery accounts.
- Verification: using an ordinary operator identity, attempt to delete copies, shorten retention, or disable keys outside authority in a test environment.
- Pass criteria: impossible to destroy all recovery sources using that identity.
- Evidence: effective policies and permission test results, including key dependencies.

"Separating stores" is insufficient if the same identity can still delete both stores and their corresponding keys.

### 9.8. SEC-07 — End-to-End Recovery

In this illustrative scenario, the submission service must achieve **RPO of at most 15 minutes** and **RTO of at most 60 minutes** for the agreed primary data store loss scenario.

RPO is the target for the window of data that could be lost prior to an incident. RTO is the recovery time target; in this example it is measured from incident declaration until authorized users can submit and read submissions again, with data and permissions verified.

- Related: R-03.
- Enforcement points: backups, target environment, identities, keys, connectivity, and recovery procedures.
- Verification: simulate primary store loss with timestamped synthetic data, restore, then verify contents and permissions.
- Pass criteria: data loss window and recovery time stay within targets; unauthorized users remain denied.
- Evidence: drill report, timestamps, data verification results, and permission matrix.

Targets are only considered verified for the stated scenario and test conditions. Do not generalize into a guarantee for every type of disaster.

## 10. From Risk Level to Assurance Level

### 10.1. Assurance Level Speaks to Conclusion Confidence

Assurance level reflects the degree of confidence that a requirement is met, based on how it is designed, implemented, tested, and maintained with evidence.

It is not synonymous with:

- Asset impact level.
- Number of installed security products.
- Having a single test report.
- A self-assigned "low risk" label.

The claim "API enforces authorization" needs evidence of where checks happen, coverage scope, outcomes on forbidden paths, and live runtime state. For functions with severe consequences, testing depth and independence must match accordingly.

### 10.2. Layers of Evidence

| Layer | Question to Answer | Example for SEC-02 |
| --- | --- | --- |
| Design | Does the mechanism address the right harm path? | All read paths pass through authorization policy or equivalent mechanism |
| Implementation | Is the mechanism applied completely? | Download and export APIs do not bypass checks |
| Actual configuration | Does the running environment match policy? | File store has no unguarded public path |
| Behavior | Do permitted and forbidden actions yield correct outcomes? | A cannot read B's submission; graders read assigned ones |
| Operations | Do controls remain valid after changes or incidents? | Group revocation, caches, and restores do not reopen permissions |

An illustrative evidence profile for a high-impact scenario might include design review by someone other than the implementer, behavioral testing across all access paths, and release environment configuration evidence. This is a choice of a hypothetical organization, not a standardized grading system.

Do not rename self-defined levels into certifications or claims of compliance with an external standard.

### 10.3. Risk Decreases Only When Controls Act Effectively

For R-01:

- Login checks can block users without a valid identity.
- Per-submission authorization checks address out-of-scope actions by logged-in users.
- Export limits can reduce the volume of data retrieved in a single action.
- Auditing can support detection and investigation.
- Disk encryption addresses a different data-reading vector.

A seemingly complete set of controls can still leave the primary threat path exposed. When assessing residual risk, tie each control's effect to the scenario.

## 11. Traceability Table and Acceptance Conditions

| Risk | Protection Objective | Requirements | Key Evidence | Impact Confirmer |
| --- | --- | --- | --- | --- |
| R-01 | Only authorized parties read submissions | SEC-01, SEC-02, SEC-04, SEC-05 | Permission matrix across API, download, preview, and export | Submission feature owner |
| R-02 | Service identity does not modify out of scope | SEC-03, SEC-05 | Service identity permission tests and result reconciliation | Assessment process owner |
| R-03 | Preserve recovery sources and restore on time | SEC-05, SEC-06, SEC-07 | Destructive permission tests and recovery drills | Service and operations owners |

Acceptance conditions should distinguish:

- Requirements met with evidence.
- Open findings.
- Unverified assumptions.
- Residual risk accepted by an authorized party.
- Time-bound exceptions and review conditions.

Closing one technical finding does not automatically close all related risks. Fixing one endpoint may still leave another download path open. Conversely, a scope-limiting measure can reduce current risk while root-cause remediation continues.

## 12. Common Mistakes

| Statement | Problem | Better Phrasing or Handling |
| --- | --- | --- |
| "Hackers are a vulnerability" | Confuses threat source with weakness | Record actor, action, and weak condition separately |
| "Data loss is a complete threat" | States only consequence, missing event and path | State who or what causes data loss, via which weakness |
| "Internet-facing means vulnerable" | Confuses attack surface with vulnerability | Identify which function lacks controls |
| "Internal-only means no threat" | Ignores legitimate users, mistakes, and compromised accounts | Analyze permissions and behaviors across each boundary |
| "Logged in means cannot read unauthorized data" | Confuses authentication with authorization | Check permissions by action and resource |
| "Critical vulnerability means high risk everywhere" | Ignores asset, required permissions, and existing controls | Assess per specific scenario and environment |
| "No exploitation seen so impact is low" | Confuses lack of occurrence evidence with consequences if it occurs | Separate likelihood, impact, and uncertainty |
| "Backups exist so no worry about leaks" | Control does not address disclosure consequences | Distinguish recovery from content confidentiality |
| "Logs exist so the action is blocked" | Confuses detection with prevention | Specify where denial happens and the role of auditing |
| "Scan found no issues so system is secure" | Conclusion exceeds evidence scope | State scope, limits, and untested areas |
| "Fix is planned so risk is already reduced" | Confuses intent with actual effectiveness | Update only after implementation and verification |
| "Risk score 12 means 12% probability" | Misinterprets ordinal scales | Use scores strictly by convention without false precision |

## 13. Practice and Self-Assessment

### 13.1. Concept Classification Exercise

Review the following statements:

1. "The grade update API does not check if the caller is assigned to that class."
2. "A grader wants to change grades of an out-of-scope class."
3. "Student assessment results are altered without authorization."
4. "A compromised admin account is used to delete backups."
5. "An operational identity can delete both primary data and all copies."

Identify which statement describes a threat source or event, a vulnerability, or an impact. Then combine them into two scenarios with clear conditions and assets.

Hints:

- Statement 1 describes an authorization vulnerability.
- Statement 2 describes a source and intent; add a specific action.
- Statement 3 describes an integrity impact.
- Statement 4 describes a compromised source and a destructive event.
- Statement 5 describes a weak condition regarding permission scope and recoverability.

### 13.2. Requirement-Writing Exercise

For the grade update feature:

1. Identify the asset and owner.
2. Write a threat event with an access path.
3. State a known vulnerability or assumption to verify.
4. Describe technical and business consequences.
5. Write an authorization requirement with clear test outcomes.
6. Write an audit requirement that does not log excessive data.
7. Identify evidence needed before approving release.
8. Record residual risk and the authorized decision-maker.

A sample requirement:

> The grade update API must verify that the caller holds a valid role and active assignment for the target class and assessment. Requests outside assigned scope must be denied without modifying data. Verify using a test account with the right role but no assignment, alongside a valid test on an assigned class; retain results and audit events containing no secrets.

This requirement is clearer than "only authorized people can change grades" because it specifies the authorization target, conditions, and how denial is observed.

### 13.3. Self-Check Questions

- Did I separate actor, action, weakness, and consequences?
- Does the scenario include specific access conditions and environment?
- Is the vulnerability confirmed or still an assumption?
- Is impact tied to data, timing, and business objectives?
- Does the chosen control prevent the occurrence path or only aid detection or recovery?
- Does the requirement test both permitted and forbidden behaviors?
- Does the evidence reflect running configuration and all related paths?
- Does the conclusion stay within the tested data and scope?

## 14. Key Takeaways

Threat describes a source or event that can cause harm. Vulnerability describes a weak condition that can be exploited or triggered. Impact describes the consequences to assets and business objectives. A risk scenario must connect all three concepts with access paths, conditions, controls, and evidence.

Security requirements are built from harm mechanisms and consequences that need limiting. Assurance comes from the relevance and quality of design, implementation, testing, and operational evidence. Conclusions must stay properly scoped and explicitly record what remains unknown.
