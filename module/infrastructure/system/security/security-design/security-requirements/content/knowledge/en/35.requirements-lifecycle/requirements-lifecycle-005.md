# Writing Verifiable Requirements

## 1. From Security Desires to Assessable Statements

"The system must be secure," "strict authorization," or "fast recovery" express protective desires but give implementers and assessors no shared understanding. If each team interprets them differently, the system can pass written tests without ever resolving the original risk.

A **verifiable security requirement** describes the target object, scope, conditions, and required outcome clearly enough that an assessor can use appropriate evidence to conclude whether the requirement is met.

Example:

- Initial statement: "revoke sessions quickly when locking an account."
- Verifiable statement: "no later than 60 seconds after an account-lock operation is confirmed successful by the identity management system, all new requests using old sessions or tokens of that account to admin APIs must be denied."
- Items still requiring definition: which APIs are in scope, how timestamps are determined, handling of in-flight requests, and what evidence proves no administrative effect occurred.

The **60-second** threshold in this lesson is an illustrative assumption, not a standard default. Actual values require risk rationale, business need, and confirmation from the responsible person.

In the **Requirement lifecycle** chapter, writing verifiable requirements is the transition from gathered information to a technical agreement that can be designed, implemented, and assessed. Each requirement must stay linked to the information security objectives, threat scenarios, and risks that gave rise to it.

[NASA — Technical Requirements Definition](https://www.nasa.gov/reference/4-2-technical-requirements-definition/) treats verifiability as a requirement criterion: sufficient information must exist to verify after product deployment. This lesson applies that principle to software security requirements.

After this lesson, learners should be able to:

1. Turn a vague statement into a requirement with clear scope and outcome.
2. Distinguish requirement, rationale, solution, acceptance criteria, and test procedure.
3. Write requirements for allowed behavior, prohibited behavior, exceptions, and dependency failures.
4. Specify measurement thresholds without leaving calculation methods or measurement conditions blank.
5. Identify required evidence for authentication, authorization, data, logging, and recovery.

## 2. What Does "Verifiable" Mean?

### 2.1. Having a Basis to Distinguish Pass from Fail

A requirement is clear enough when an assessor can answer:

- Which component, interface, data, and environment are being evaluated?
- Under what condition is the behavior triggered?
- Which subjects are permitted or prohibited?
- Where must the correct outcome be observed?
- What causes a failing conclusion?
- What kind of evidence is needed and what are the limits of that evidence?

If these cannot be answered, the issue may lie in the requirement rather than just the test tool.

"Zero vulnerabilities" does not define error scope, threat assumptions, or proof methods. A set of requirements for concrete controls paired with an appropriate evaluation plan creates a more practical basis to conclude compliance.

### 2.2. Not Every Requirement Needs a Number

The following requirements are verifiable by categorical outcomes:

- Users of tenant A must not read documents belonging to tenant B without permission granted through the defined process.
- Access tokens must not appear in log fields within the defined scope.
- When permissions on a resource cannot be determined, the system must not grant access to that resource.

Requirements on latency, deadlines, or recoverability typically need quantitative thresholds:

- Permission revocation takes effect within the agreed maximum time.
- Events are delivered to the log store within the defined time limit.
- Critical functions recover within RTO and data loss is bounded within RPO.

Do not add percentages or deadlines merely to make a sentence look measurable. Each threshold must solve a specific protection need.

### 2.3. Verification and Validation Are Related Tasks

- **Verifying requirement fulfillment:** does the system perform what was specified?
- **Validating requirement suitability:** does what was specified actually address stakeholders' needs and risks?

For example, the system revokes sessions in 60 seconds as required, yet the data owner actually needed to block a withdrawal action before confirmation. The requirement may have been implemented accurately while failing to protect the critical moment.

Therefore, before locking a requirement, check both its clarity and the reason it exists.

## 3. Distinguishing Parts of a Specification

| Component | Question It Answers | Example |
| --- | --- | --- |
| Protection goal | What loss must be avoided? | Prevent exposure of project records across tenants |
| Threat scenario | How could harm happen? | Authenticated user swaps document ID to download another tenant's file |
| Requirement | What behavior or property must the system have? | Return content only to subjects satisfying the document's access policy |
| Rationale | Why is the requirement necessary? | Files contain information belonging to distinct customer scopes |
| Constraint | What condition must design obey? | Integrate with the organization-designated IdP |
| Design solution | How will the requirement be realized? | Use a policy decision component and suitable enforcement mechanism |
| Acceptance criteria | What observations suffice to conclude within scope? | Include right permission, wrong role, cross-tenant, and indeterminate permission cases |
| Test procedure | What are the concrete evaluation steps? | Create two tenants, grant permissions, send requests, and inspect responses and side effects |
| Evidence | Where are evaluation results stored? | Test reports, configs, code analysis, and redacted logs |

A requirement may reference a version-controlled policy or configuration. That reference must be accessible, clearly scoped, and contain the required values. Saying "encrypt per appropriate policy" remains vague if which policy is unidentified.

Do not put all steps for using a specific tool inside the requirement statement. Evaluation tools can change while keeping the required protection outcome intact.

## 4. Structure of a Verifiable Requirement

This structure can be used:

**Within [scope], when [condition or event], [system/component] must [protective behavior] for [subject, action, resource], satisfying [required outcome and limits].**

Do not force every sentence into a rigid grammatical mold. The goal is spotting missing parts.

| Component | What to Clarify | Common Mistake |
| --- | --- | --- |
| Scope | Interfaces, data, environments, and applicable versions | Writing only "application" while omitting background jobs and file downloads |
| Accountable subject | Component or system that must comply | Writing "users must be protected" without clarifying who acts |
| Condition | State or event activating the requirement | Ignoring old tokens, permission changes, or service failures |
| Behavior | One independently meaningful protection obligation | Packing encryption, logging, backup, and MFA into one sentence |
| Target | Relevant subject, action, resource | "Sensitive data" without a catalog or criteria |
| Outcome | Observable allow, deny, recover, or alert | Specifying only HTTP code without checking returned data |
| Limits | Thresholds, deadlines, latency, or quality conditions | "Fast", "sufficient", "regularly" |
| Exceptions | Applicability conditions, authority, and limits | "Unless necessary" |
| References | Policies, sources, risks, and versions | Citing unnamed or outdated documents |

### One Primary Obligation per Requirement ID

The sentence "the system must use MFA, encrypt data, log events, and recover within four hours" can be partially met with no clear way to manage outcomes. Split into independent requirements and link them to a common goal.

One requirement can still have multiple acceptance criteria to test the same obligation under different conditions. For instance, a tenant isolation policy must be evaluated on detail APIs, search, and file downloads; those criteria support the same protection property.

Guidance on clarity and one main idea per requirement also appears in [NASA Systems Engineering Handbook — Requirements Validation Checklist](https://www.nasa.gov/reference/system-engineering-handbook-appendix/).

## 5. From Vague Sentences to Assessable Requirements

Statements in the table illustrate how to clarify. Illustrative scopes and thresholds must be tuned to the real system.

| Initial Statement | Missing Part | More Concrete Phrasing |
| --- | --- | --- |
| The system must enforce strict authorization | Who, which resource, which rule? | For document read requests, return content only when the subject belongs to the document's tenant and holds an allowed role on the project owning the document |
| Must log comprehensively | Events, fields, banned data, and observation point? | Every project permission change must emit an event containing actor, tenant, project, before/after permissions, timestamp, outcome, and correlation ID per defined schema |
| Sessions must expire quickly | Idle expiry, absolute lifetime, or revocation? | For admin APIs, new requests using sessions of a locked account must be denied no later than the confirmed revocation limit |
| Data must be encrypted | Which data, in transit or at rest, per which policy? | Storage locations in the scoped data catalog must use an encryption config listed in the approved baseline; evaluate both primary stores and backups |
| Backups must be safe | Read permissions, encryption, integrity, or recoverability? | Separate backup protection requirements from service and data recovery requirements per RTO/RPO |
| Must not leak info | Leaked to whom, via which path, which info? | Responses to unauthorized subjects must not include document content, effective download links, or listed restricted attributes |
| Must stop all attacks | Where are the threat model and boundaries? | Identify each harmful scenario, properties to protect, and corresponding requirements |
| Must comply with standards | Version, applicable items, evaluation method? | Record list of applicable requirements, reference version, system mapping, and required evidence |

Do not turn a very short sentence into a massive paragraph containing everything about security. When multiple obligations are needed, split IDs and use scope tables, policies, or clearly versioned references to maintain clarity.

## 6. Running Example: Protecting Multi-Tenant Project Documents

### 6.1. Context and Business Policy

Suppose a document management platform serves multiple customer organizations. Each document belongs to one project; each project belongs to exactly one tenant.

Hypothetical policy for the example:

- Viewer, Editor, and Owner of a project may read that project's documents.
- Editor and Owner may modify content per a separate editing policy.
- Users outside the project's tenant gain no read permission merely by knowing a document ID.
- Infrastructure administrators do not automatically have permission to read business content.
- If cross-tenant support exists, that permission must belong to a separate specified privileged procedure.

Interfaces to examine include list, detail, search, file download, data export, and related background jobs.

### 6.2. Read-Control Requirements

**SEC-AC-01 — Restrict document reading:** Across interfaces serving document content, the system must return content only when the subject is authenticated, belongs to the tenant owning the document, and holds one of the Viewer, Editor, or Owner roles on the project owning the document. When any required condition cannot be determined, the system must deny returning content.

The scope "interfaces serving content" must have a managed inventory, including direct read paths and related data export paths. A new path requires impact analysis and addition to the inventory before relying on old evaluation results.

**SEC-ERROR-01 — Limit information in denial responses:** For requests failing SEC-AC-01, responses must not contain document content, active download links, or restricted metadata fields per the system's data catalog.

The second requirement isolates data exposure through error responses. Not every application must use the same HTTP status code; API contracts must specify how denials are represented while satisfying the protection objective.

### 6.3. Acceptance Criteria for SEC-AC-01

| Case ID | Condition | Outcome to Observe |
| --- | --- | --- |
| AC-POS-01 | Subject belongs to right tenant, holds Viewer role on right project | Returns the right document content |
| AC-NEG-01 | Tenant A subject uses tenant B's document ID | Returns no content |
| AC-NEG-02 | Same-tenant subject without a role on the project | Returns no content |
| AC-NEG-03 | Invalid token or unverified identity | Returns no content |
| AC-NEG-04 | Required permission data cannot be determined | Does not grant access from missing data |
| AC-PATH-01 | Calling direct file download path instead of web UI | Applies the same read policy |
| AC-PATH-02 | Search or data export spanning multiple documents | Does not include out-of-scope documents in results |

Allowed cases are needed to catch an implementation that denies everything. Denied cases are equally needed to catch implementations that check only whether a user is logged in.

A 403 status code alone does not prove the requirement is met if the body, attachment, or prior response already contained prohibited data.

### 6.4. Illustrating a Test Scenario

~~~gherkin
Feature: Document read authorization

  Scenario: A user cannot read a document from another tenant
    Given a valid user belongs to tenant A
    And a document belongs to a project in tenant B
    And the user has no separately authorized cross-tenant access
    When the user requests the document through a content endpoint
    Then the document content is not returned
    And no effective download link is returned
~~~

Scenarios are one way to express criteria, not the entire evaluation plan. Meaningful access paths and permission combinations must be covered, alongside design or code inspection when needed to assess enforcement scope.

## 7. Writing Requirements for Authentication, Sessions, and Permission Changes

### 7.1. Privileged Authentication Must Tie to Protected Actions

Weak statement:

> Administrators must use MFA.

More concrete statement:

**SEC-AUTH-01:** Before allowing an administrative action listed in catalog ADMIN-ACTIONS-v1, the system must verify the session holds valid multi-factor authentication evidence from the trusted configured IdP. Sessions lacking it or holding invalid evidence must not perform that action.

To evaluate, define:

- Concrete catalog of administrative actions.
- Attributes or evidence supplied by the IdP and validity conditions.
- Normal login, recovery, and direct access paths.
- Emergency or service accounts, if any.
- How to observe that the administrative action did not occur.

Showing an MFA screen does not prove the server verified evidence. Criteria must assess enforcement behavior where actions are decided.

The name ADMIN-ACTIONS-v1 is an illustrative reference. In actual records, the corresponding document must exist with confirmed content.

### 7.2. Defining Milestones and Revocation Limits

**SEC-SESSION-01:** For admin APIs, no later than 60 seconds after an account-lock operation is confirmed successful by the identity management system, all new requests using previously issued sessions or tokens for that account must be denied from executing administrative actions.

Measurement conditions for the example:

- Start mark is successful confirmation of the lock operation, not when the user clicked the button.
- End mark is when the new request arrives at the in-scope API boundary.
- Active processing nodes and supported session types are in scope.
- Measurement methods must control clock skew and required precision.
- Do not substitute averages for the 60-second maximum limit.
- A single new request after the limit that still causes an administrative effect fails the criterion.

SEC-SESSION-01 does not yet decide how to handle requests started prior to the lock. That needs a separate requirement if it impacts business operations or risk.

### 7.3. Do Not Overlook Long-Running Jobs

**SEC-JOB-01:** Before delivering a document export to a recipient, the export job must re-check the recipient's current permissions for each document. Documents no longer permitted to read must not appear in the delivered data.

This is a timing-of-protection requirement. Checking permissions only at queue submission may fail to satisfy it if permissions are revoked while the job waits or runs.

Further specify behavior for already-generated but undelivered exports, error notifications, and temp files if within scope. Each obligation should have its own ID to track results.

## 8. Writing Data Protection and Logging Requirements

### 8.1. Specify Data Scope Before Discussing Encryption

"Data is encrypted" might mention only the database while exports and backups remain unexamined.

A specification needs to identify:

1. Scoped data catalog and storage locations.
2. Transit channels or storage states needing protection.
3. Cryptographic configuration baseline and applicable version.
4. Key management responsibilities and key usage permissions.
5. How actual configs, newly created locations, and copies are checked.
6. Limits not solved by encryption alone.

Structured example:

**SEC-DATA-01:** Each data store in DATA-STORES-v1 must use an encryption configuration listed in the approved CRYPTO-BASELINE-v1 for that store type. New storage locations must not process in-scope data before being added and verified via the same mechanism.

This is a reference-based requirement pattern. It is verifiable only when DATA-STORES-v1 lists actual stores and CRYPTO-BASELINE-v1 lists permitted configurations and applicability conditions. Two document names standing alone do not make a complete specification.

Storage encryption does not prove application users are properly authorized. Data access rights and key usage permissions require corresponding requirements.

### 8.2. Separating Event Content from Log Transport and Storage

A desire for "comprehensive logging" can split into obligations:

| Illustrative ID | Obligation |
| --- | --- |
| SEC-LOG-01 | Emit events with mandatory fields for defined action groups |
| SEC-LOG-02 | Deliver events to ingestion point within defined limit |
| SEC-LOG-03 | Prevent prohibited secrets and data types from entering logs |
| SEC-LOG-04 | Restrict read, modify, or delete access to log data |
| SEC-LOG-05 | Detect and handle logging interruptions per operational policy |

Examples:

**SEC-LOG-01:** Every project membership or role change must emit an event conforming to AUDIT-EVENT-v1 containing actor ID, tenant, project, before/after permissions, timestamp, outcome, and operation correlation ID.

**SEC-LOG-03:** Event fields in AUDIT-EVENT-v1 must not contain passwords, access token values, session cookies, or document file contents.

To test SEC-LOG-03, use marker values in test data and inspect success, denied, error, and exception branches. Checking a single log line on the happy path does not cover all critical branches.

For privacy, user IDs or resource IDs can still link to individuals. Do not assume they are anonymous merely because they omit names.

### 8.3. Stating Behavior When Logging Fails

Statements like "continue normally if logs fail" or "halt the entire system if logs fail" both need impact analysis.

Define separately:

- Which actions may continue.
- Which actions must be blocked if required events cannot be recorded.
- Whether buffering is allowed, its limits, and how buffer-full states are detected.
- Who receives alerts and responds within what timeframe.
- How evidence gaps are handled after recovery.

Choices must reflect action type and business need. Do not default to the same failure policy for public reads and privileged permission grants.

## 9. Writing Recovery Requirements with Start and End Marks

Saying "hourly backups and fast recovery" fails to define which services must resume or how much data loss is tolerated.

In the example, suppose the organization confirmed:

- RTO for critical document read and update functions: 4 hours.
- RPO for scoped data: 1 hour.
- Assessment scenario: loss of primary data store; recovery region and designated backup sources remain available.
- Simultaneous loss of other dependencies is analyzed in a separate scope.

These values and conditions are lesson assumptions.

**SEC-REC-01:** Under the defined recovery scenario, the system must restore critical document read and update functions within at most 4 hours, measured from when in-scope services become unusable per agreed criteria until the recovery acceptance test suite completes.

**SEC-REC-02:** Restored data must meet a maximum RPO of 1 hour per the agreed incident mark and consistent data-point definition; data confirmed written by the system before that cutoff must be verified in the restored outcome.

Where:

- **RTO — Recovery Time Objective:** target time to restore operations.
- **RPO — Recovery Point Objective:** target acceptable data loss window, expressed in time.

Assessment records must clearly define consistent data points across databases, files, and dependent systems. A restored database referencing nonexistent files may fail functional recovery.

The acceptance suite should cover:

- Valid users performing critical functions.
- Access permissions and tenant isolation remain intact.
- Test sample data retains integrity and proper relationships.
- Needed keys and configuration are available with correct permissions.
- Remaining limits or unrecovered data are recorded.

Measurement must not start late when an engineer begins typing if the business objective includes detection and mobilization time. Measurement rules must be agreed before the drill.

## 10. Specifying Measurements to Prevent Misleading "Pass" Results

### 10.1. A Threshold Must Accompany Definitions

For quantitative requirements, record:

| Element | Example of What to Clarify |
| --- | --- |
| Metric | Log ingestion latency, revocation time, or recovery duration? |
| Unit | Seconds, minutes, request count, or record count? |
| Start/end marks | Event emission to durable ingestion at the log store |
| Sample scope | Event types, subject types, interfaces, and environments |
| Load and state | Expected load, degraded states, or dependency failures |
| Measurement window | During test run, operational interval, or per event |
| Calculation | Maximum value, percentage, or percentile |
| Exceptions | Which cases are excluded from measurement and rationale |
| Evidence | Time sources, input/output records, and reconciliation method |
| Failure condition | Which threshold breach or missing data prevents a passing conclusion |

"P99 no more than 60 seconds" and "every event no more than 60 seconds" are two different obligations. A percentile requirement sets no bound on the remaining tail.

### 10.2. Log Latency Example

An illustrative proposal might require: at least 99% of permission-change events in each 60-minute measurement window are durably ingested by the log store within 60 seconds; all remaining events must be ingested within 300 seconds.

To make this usable, clarify further:

- Emission point and durable ingestion point.
- How unique events are matched to avoid counting duplicates as new events.
- Test load and in-scope system configuration.
- Handling lost events, missing timestamps, or unreconcilable events.
- Clock skew and window-boundary calculation.
- How to evaluate when sample size is very small or zero events occur.

Do not exclude lost events from the sample merely because they lack an end timestamp. Under protection objectives, that represents missing evidence or a violation handled per defined criteria.

Percentages above illustrate specification technique only. Do not use similar success rates to permit some fraction of unauthorized requests to read data. A single successful unauthorized access is a security finding, not normal statistical noise to ignore.

### 10.3. Testing and Operations Must Relate Clearly

One test in a test environment supplies evidence only for the executed conditions. If a requirement applies continuously in operations, an operational monitoring plan and corresponding evidence are needed.

When the test environment differs from production, document differences that can affect results: tenant count, load, key config, topology, dependency latency, or session handling.

## 11. Selecting Evidence Appropriate to What Must Be Proven

[NIST SP 800-53A Rev. 5](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-53Ar5.pdf) describes three assessment methods: examine, interview, and test. Combining inspection of assessment objects, discussions for clarification, and testing under defined conditions works well.

Applying to this lesson:

| Item to Assess | Suitable Evidence | Limitations to Recognize |
| --- | --- | --- |
| Authorization policy enforced on read paths | Interface inventory, design/code analysis, multi-role and multi-tenant tests | One API test does not prove all access paths |
| MFA protects administrative actions | IdP config, auth-evidence checks, and bypass/missing-evidence cases | An MFA screenshot does not prove server-side enforcement |
| Storage locations use right encryption config | Inventory, deployment config, key info, and related permission checks | Provider claims alone do not prove specific app config |
| No tokens placed in logs | Marker-data tests, schema review, configs, and logging branches | Searching a small sample misses uncovered branches |
| Service is recoverable | Drills, timestamps, data and functional checks post-recovery | "Backup succeeded" status is insufficient |
| Emergency access process is managed | Grant records, expiry evidence, usage logs, and owner interviews | A process document does not prove execution |

For each piece of evidence, store:

- Requirement ID and version evaluated.
- Software version, configuration, and environment.
- Meaningful test data and conditions.
- Timestamp, method, and executor.
- Outcomes, limits, and findings.
- References to appropriately protected artifacts.

It is unnecessary to store raw sensitive data just to prove results. Choose sample data, redact/minimize details, and restrict access permissions to evidence.

A finite test suite supports conclusions within the evaluated scope; it does not prove all vulnerabilities are absent. When risk demands, supplement with design, code, and config analysis or higher-assurance methods.

## 12. Requirement Records and Traceability

### 12.1. Record Template

~~~text
ID: SEC-SESSION-01
Name: Revoke admin session permissions after account lock
Version: 1.0

Statement:
No later than 60 seconds after an account-lock operation is confirmed
successful by the identity management system, all new requests using
old sessions or tokens to admin APIs must be denied from executing actions.

Scope:
- Admin APIs in the confirmed catalog.
- Supported session and token types.
- Active processing nodes in the evaluated configuration.

Sources:
- Account deactivation workflow and business owner's threshold decision.
- Scenario of a locked account continuing privileged actions.

Rationale:
Limit the window in which old permissions can create administrative effects.

Verification intent:
- Establish the successful lock timestamp.
- Send requests using previously issued sessions and tokens.
- Evaluate across relevant processing paths.
- Check denial results and absence of business side effects.

Failure condition:
Any new request after the limit still causes an administrative action.

Boundaries:
Requests already in flight before the lock mark are specified separately.

Confirmers:
Business owner and security lead per organizational authority.

Evidence:
Links to evaluation results for the exact release and configuration.
~~~

The template above is an illustrative document. Thresholds and scope must actually be confirmed before treating the requirement as an acceptance baseline.

### 12.2. Compact Traceability Matrix

| Risk | Requirement | Design Direction to Meet | Expected Evidence |
| --- | --- | --- | --- |
| Read another tenant's documents | SEC-AC-01 | Enforce policy on content-serving paths | Scope analysis and authorization tests |
| Data leak via denial responses | SEC-ERROR-01 | Error contract and response data limits | Inspect responses, files, and links |
| Old sessions keep access after lock | SEC-SESSION-01 | Revocation mechanism meeting time limit | Timing data and impact checks |
| Export job uses lost permissions | SEC-JOB-01 | Evaluate permissions at delivery time | Test permission change during job run |
| Cannot investigate permission changes | SEC-LOG-01 | Events matching defined schema | Reconcile operations and events |
| Secrets appear in logs | SEC-LOG-03 | Scrub prohibited data across logging branches | Marker-data checks and code analysis |
| Outage or data loss exceeds tolerance | SEC-REC-01, SEC-REC-02 | Recovery plan with clear dependencies and measurement points | Drill records and data reconciliation |

One requirement can mitigate multiple risks, and one risk may need multiple requirements. Do not force a one-to-one mapping if it distorts reality.

When referencing standard requirements, include the version. [OWASP ASVS](https://asvs.owasp.org/) recommends versioned identifiers because IDs and content can change between releases.

## 13. Warning Signs to Fix Before Locking a Specification

- Sentences containing "secure," "comprehensive," "appropriate," or "fast" without definitions.
- Unclear which person or component must comply.
- Unclear whether it applies to APIs, background jobs, direct files, or UI only.
- Thresholds stated without measurement points and measurement conditions.
- Saying "never" without defining targets, states, and evaluation boundaries.
- Only denial cases exist, allowing an implementation that blocks everyone to pass.
- Checking only responses while ignoring backend side effects that occurred.
- Using averages for a maximum-limit requirement.
- Treating "insufficient evidence" as a pass.
- Exceptions lacking decision-maker, duration, and conditions.
- References to baselines or policies whose content cannot be found.
- Packing multiple obligations so one finding cannot identify which requirement failed.
- Selecting technology without stating the risk or outcome to protect.
- Results valid only on an old release without change impact analysis.

Do not make requirements longer merely to fix these warning signs. Obligations can be split, scope tables added, terms defined, or references pointed to clearly versioned documents.

## 14. Readiness Criteria to Move to Implementation and Evaluation

This checks specification clarity, not whether the system meets the requirement.

- [ ] Has an ID and version for traceability.
- [ ] Has sources, protection goals, and related risks.
- [ ] Contains one clear primary obligation.
- [ ] Identifies subjects, actions, resources, and required conditions.
- [ ] Scope covers relevant processing paths or explicitly states exclusions.
- [ ] Has observable outcomes and failure conditions.
- [ ] Thresholds have rationale, units, measurement marks, and calculation methods.
- [ ] Includes meaningful allowed, denied, exception, and error cases.
- [ ] Has appropriate evaluation methods, not relying solely on claims or screenshots.
- [ ] Referenced documents exist and are versioned.
- [ ] Unconfirmed assumptions are not presented as facts.
- [ ] Responsible persons confirmed content within their authority.
- [ ] Clear what evidence must be generated and tied to which deployment version.
- [ ] Possible to identify what needs re-evaluation when requirements, configs, or architecture change.

## 15. References

- [NASA — Technical Requirements Definition](https://www.nasa.gov/reference/4-2-technical-requirements-definition/): suitability, feasibility, and verifiability of requirements.
- [NASA Systems Engineering Handbook — Appendix](https://www.nasa.gov/reference/system-engineering-handbook-appendix/): checklist for requirement clarity and structure.
- [NIST SP 800-53A Rev. 5 — Assessing Security and Privacy Controls](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-53Ar5.pdf): methods for collecting and evaluating control evidence.
- [OWASP Application Security Verification Standard](https://asvs.owasp.org/): application security verification requirements and version citation practices.
