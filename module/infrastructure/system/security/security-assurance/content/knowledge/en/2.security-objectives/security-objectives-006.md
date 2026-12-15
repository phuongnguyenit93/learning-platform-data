# Privacy

## Learning Objectives

After completing this lesson, you will be able to:

- Explain **privacy** as an objective evaluated within a **security assurance** program, and distinguish it from confidentiality.
- Identify personal data, linkable data, and privacy risks across the data processing lifecycle.
- Translate privacy principles into **verifiable requirements**, security/privacy controls, and acceptance criteria.
- Construct a **claim – argument – evidence** rationale to substantiate a privacy requirement within a defined scope.
- Plan testing, audits, finding remediation, and reassessment whenever data or systems change.

## 1. What Is Privacy?

**Privacy** is respecting and protecting the legitimate interests, rights, and expectations of individuals regarding **the collection, use, sharing, retention, and inference of information about them**. In software systems, this objective requires engineering teams to answer: which data is processed, for what purpose, who may use it, for how long, and with what level of transparency and control.

Privacy does not mean **keeping every piece of information secret**. A learner may consent to an assigned instructor viewing their progress to support learning while not wanting that data used for unrelated advertising. Technically granted access can still result in processing incompatible with the original purpose.

### 1.1. Distinguishing Privacy and Confidentiality

| Aspect | Confidentiality | Privacy |
| --- | --- | --- |
| Core focus | Preventing unauthorized principals from reading data. | Ensuring processing of personal data aligns with purpose, limits, and applicable obligations. |
| Asset types | Trade secrets, access keys, personal info, source code, etc. | Data about individuals and information enabling identification, tracking, or inference about individuals. |
| Violation scenario | Learner A reads Learner B's grade sheet without permission. | An authorized internal team uses grade sheets to build ad profiles outside the stated purpose. |
| Typical controls | Authentication, authorization, encryption, key management. | Data minimization, purpose limitation, retention limits, transparency, data subject request workflows. |
| Evidence | Authorization tests, config reviews, leakage checks. | Data inventory, purpose records, usage/retention limit tests, sharing flow audits, user request handling logs. |

**Confidentiality is an important part of privacy, yet insufficient on its own.** Encrypting data in a database can prevent certain forms of unauthorized reading; it does not prove the system collects only necessary data, deletes data on schedule, or refrains from sharing data with unauthorized third parties.

Related terms should also not be conflated:

- **Privacy** is the objective of protecting individuals' rights, interests, and reasonable expectations regarding data processing.
- **Data protection** is the set of principles, regulations, and measures safeguarding personal data during processing; obligations depend on jurisdiction and context.
- **Security** provides technical and organizational mechanisms to protect data, as well as non-personal assets.
- **Security assurance** gathers and evaluates evidence that protective objectives—including privacy objectives—are actually being met.

## 2. Which Data Creates Privacy Risk?

Names, phone numbers, and email addresses are not the only privacy-relevant data. Both **directly identifying** and **indirectly identifying** information, when combined with other sources, can link back to an individual.

Examples in a learning platform:

| Information Category | Examples | Potential Risks |
| --- | --- | --- |
| Direct identifiers | Full name, email, account ID linked to identity. | Identity exposure, unwanted contact, impersonation. |
| Learning data | Quiz scores, lecture access history, instructor feedback. | Inferring ability, habits, and academic status. |
| Behavioral data | Login timestamps, study duration, document views. | Routine tracking, behavioral profiling. |
| Device and network data | IP address, cookie ID, device identifier, IP-derived location. | Cross-session linking, individual tracking. |
| Support data | Helpdesk tickets, attachments, conversations with learning assistants. | Leakage of sensitive details voluntarily shared by learners. |
| Transformed data | User IDs replacing names, aggregate scores of very small cohorts. | Re-identification via cross-referencing or inference from other data. |

**Pseudonymized data** can still be re-linked to an individual if mapping keys or identifying attributes exist. **Anonymized data** requires evaluating actual re-identification likelihood in the usage context; simply stripping names or hashing account IDs does not automatically make data anonymous.

For example, a nameless statistic publishing that "the sole learner studying at 02:00 in class X failed quiz Y" can still expose an individual if peers know who that is. Even aggregate reports require evaluating group sizes, dataset linkage risks, and repeated-query attacks.

## 3. Privacy Across the Entire Data Lifecycle

A system must protect privacy at **every point data passes through**, including often-overlooked areas like logs, backups, analytics platforms, support tools, and external vendors.

```mermaid
flowchart LR
    A["Collection"] --> B["Storage"]
    B --> C["Use and inference"]
    C --> D["Sharing / export"]
    D --> E["Retention and deletion"]
    C --> E
    F["Purpose, rights, and expectations"] -.-> A
    F -.-> C
    F -.-> D
    G["Protection, monitoring, evidence"] -.-> B
    G -.-> D
    G -.-> E
```

At each stage, design teams must clarify:

1. **Collection:** Is the data genuinely required for the stated purpose? Are any mandatory fields unjustified?
2. **Storage:** Which systems hold the data, in which regions, and under what permissions? Does it appear in logs or test copies?
3. **Use:** Which roles and jobs have access? Is usage constrained to approved purposes?
4. **Sharing:** Which internal teams or external vendors receive the data? Do processing restrictions travel with the data to recipients?
5. **Retention and deletion:** Which retention period applies to each data category? Does policy cover derived data, caches, backups, and recipient systems?
6. **Request fulfillment:** How can individuals view, correct, request deletion of, or exercise other rights over data under applicable policies and laws?

A data flow diagram depicting only the core application while omitting analytics services or email providers creates an **assurance scope gap**: passing API tests does not show that downstream recipients process data within permitted purposes.

## 4. Privacy-Oriented Design Principles

The principles below must translate into concrete mechanisms and verification records. Legal obligations vary across jurisdictions, data types, subjects, and processing purposes; product teams must confirm the requirements applicable to their context.

| Principle | Implementation Meaning | Assurance Question |
| --- | --- | --- |
| **Specified purpose and use limitation** | Define purpose before collecting; separately review and authorize any secondary use. | Is collected data tied to a purpose? Are secondary use paths controlled? |
| **Data minimization** | Process only necessary fields and granularity. | Are there fields or telemetry not serving the stated purpose? |
| **Transparency** | Inform individuals of data, purposes, recipients, and retention per applicable requirements. | Do notices match actual data flows? |
| **Appropriate legal/processing basis** | Identify a valid basis per activity; use consent collection and management where required. | Are processing bases and consent states documented when applicable? |
| **Individual rights and choices** | Support receiving, verifying, executing, and tracking valid requests. | Are view/edit/delete or objection workflows verified where appropriate? |
| **Accuracy** | Provide ways to fix and update erroneous data, avoiding decisions on stale data. | Do corrections at the source propagate to relevant copies? |
| **Storage limitation** | Set retention schedules per data category and delete/anonymize once purpose expires, barring valid exceptions. | Is there evidence deletion jobs run properly, including failure handling? |
| **Security and accountability** | Apply technical and organizational controls; assign owners and retain evidence. | Can decisions, exceptions, audits, and remediations be traced? |

**Privacy by design** means accounting for privacy risks from architecture, schemas, APIs, and processor relationships through operations. **Privacy by default** means features by default do not collect, display, or share more data than necessary for the stated purpose. For example, a profile page does not expose a learner's grades to the entire class by default.

Consent is not a catch-all solution. Systems may rely on other processing bases depending on applicable law, and an "I Agree" button does not replace purpose limitation, security, accountability, or individual rights.

## 5. Translating Privacy Risks into Verifiable Requirements

In security assurance, "protect learner privacy" is too broad to judge pass or fail. First describe **assets, principals, data flows, threats, and impacts**, then define measurable objectives.

### 5.1. Typical Risk Scenarios

| Scenario | Cause or Attack Path | Potential Impact | Suggested Control |
| --- | --- | --- | --- |
| Learner A views Learner B's data | BOLA/IDOR from checking login without record-level authorization. | Exposure of grades and learning progress. | Server-side authorization by resource and ownership relation. |
| Learning data reused outside purpose | Data shared with an analytics platform without purpose restrictions. | Learner profiling, use beyond expectations and applicable obligations. | Data mapping, approved purposes, controls on sharing flows and recipients. |
| Logs contain emails and tokens | Logging full request bodies/headers for debugging. | Identifiers or credentials leaked via observability tools. | Log allowlists, sensitive-data masking, log access and retention limits. |
| Learning progress kept indefinitely | No retention limit, or deletion jobs target only the primary database. | Accumulation of unneeded data; higher breach impact. | Per-category retention schedules, deletion checks, copy lifecycle management. |
| Small-group reports enable re-identification | Publishing overly granular aggregates or allowing overlapping filter queries. | Inferring an individual's grades or behavior. | Granularity caps, re-identification checks, query governance. |
| Deletion requests handled incompletely | Data deleted in the primary app but left in email systems or vendors. | User request not fulfilled completely within applicable scope. | Inventory of receiving systems, coordination workflow, per-step evidence. |

Privacy threat modeling approaches—such as threat categories covering **linkability, identifiability, detectability, disclosure, unawareness, or non-compliance/lack of control**—can help. What matters is not the methodology label, but covering ways data impacts individuals, even with no external hacker and with authenticated operators.

### 5.2. Example Requirements and Verification Criteria

Suppose a learning platform stores grades, progress, usage events, and support data. The table below represents **illustrative policy for a hypothetical product**, not universal legal deadlines or rules.

| Requirement ID | Verifiable Requirement | Illustrative Acceptance Criteria |
| --- | --- | --- |
| `PRIV-01` | Learner progress appears only in that learner's account and assigned instructors' accounts per business rules. | Tests for valid owner/instructor pass; other accounts and unauthenticated sessions are denied. |
| `PRIV-02` | Progress summary API returns only fields needed by the UI. | Response schema omits email, birth date, phone number, and sensitive feedback text. |
| `PRIV-03` | Analytics events include only fields approved for learning analytics. | Compare live payloads against the field allowlist; any unlisted field fails the check. |
| `PRIV-04` | Technical event logs expire after **90 days** under the hypothetical policy unless a valid retention basis exists. | Check for expired data and job execution logs; exceptions record justification, approver, and review date. |
| `PRIV-05` | Valid personal data requests are logged, verified, and fulfilled per applicable procedures. | Test end-to-end flow: intake → verification → execution across connected systems → confirmation, including exception records. |
| `PRIV-06` | Data sent to external processors matches approved scope and purpose. | Reconcile recipient list, live payloads, permission configs, and processing-restriction records. |

A good requirement specifies **who**, **which data**, **which action**, **allow/deny conditions**, **exceptions**, **acceptance criteria**, and **owner**. Requirement IDs link cleanly to controls, tests, audits, and findings without guesswork.

## 6. Java/Spring Boot Example: Privacy in APIs and Data

Suppose learners only need to see completed lesson counts and in-progress lesson counts. Returning the entire `LearnerEntity` could inadvertently expose email, date of birth, internal notes, or support flags in the response.

A better design **exposes only needed fields** and derives identity from the server-side authentication context:

```java
// Contains only the two metrics actually needed for the dashboard.
public record LearningSummaryView(
        long completedLessons,
        long inProgressLessons
) {}

@RestController
@RequestMapping("/api/me")
class LearningSummaryController {
    private final LearningSummaryService summaryService;

    LearningSummaryController(LearningSummaryService summaryService) {
        this.summaryService = summaryService;
    }

    @GetMapping("/learning-summary")
    LearningSummaryView getMySummary(
            @AuthenticationPrincipal PortalPrincipal principal) {
        return summaryService.forAccount(principal.accountId());
    }
}
```

`PortalPrincipal` is the hypothetical app's principal type returning the authenticated account ID; `LearningSummaryService` must query scoped to that account and return only authorized data. All auxiliary endpoints, export APIs, and background jobs must undergo checks against the same policy. Spring Security configuration must require authentication on this endpoint and handle access denials properly.

**Why is this only part of a privacy control?**

- Response DTOs restrict outbound API fields, yet do not guarantee data was not copied to logs, event buses, or analytics systems.
- Deriving the ID from the principal prevents clients from specifying another account, yet server-side queries must still enforce account binding.
- Authorization rules do not govern retention duration, analytics purposes, or how individual rights requests are fulfilled.

For telemetry, apply an **allowlist** rather than automatically serializing whole requests:

```json
{
  "eventType": "lesson_completed",
  "lessonId": "lesson-42",
  "eventTime": "2026-11-28T02:00:00Z"
}
```

The payload above is minimal; even `lessonId` and `eventTime` can become personal data when linked to a session, IP, or account at the transport layer. Always review **the entire transmission and storage path**, not merely visible JSON fields. If individual-level measurement is needed, establish purpose, linkage scope, access permissions, and retention limits.

### 6.1. Privacy Testing Goes Beyond Access Control

| Test | Scenario | Expected Evidence |
| --- | --- | --- |
| Authorization | A calls API to view B's progress via ID or export path. | Denied per policy; no sensitive content returned. |
| Response minimization | Retrieve summary with a valid account. | Only schema-approved fields appear; scoped snapshot/schema tests. |
| Telemetry minimization | Complete a lesson, triggering events and logs. | Payloads/traces contain no non-allowlisted fields; downstream receivers verified. |
| Retention limits | Create data past test policy expiration and run job. | Data slated for deletion is no longer in processing scope; execution logs retained. |
| Individual request handling | Submit requests from legitimate user, impersonator, and cases with retention exceptions. | Verification step, execution authorization, decision trail, and proper response. |
| Configuration changes | Enable a new analytics feature or add a third party. | Policies and relevant checks reviewed before release. |

In privacy testing, **test data itself is an asset to protect**. Prefer synthetic or mock data that cannot link to real individuals; when real data is strictly unavoidable, enforce proper authorization, safeguards, and usage procedures.

## 7. Substantiating Privacy Objectives with Claim – Argument – Evidence

Security assurance must answer **"Why do we trust the system meets its privacy objectives?"**, not merely **"Which controls were turned on?"** The reasoning chain should bind directly to requirements, scope, and system version.

Example for requirement `PRIV-02`:

**Claim:** "On release R, `GET /api/me/learning-summary` provides only the two required summary fields for authenticated learners."

**Argument:**

1. The server identifies the principal via authentication context, never accepting arbitrary account IDs from the client.
2. The service queries only data needed to compute the two fields; the controller uses an output-limiting DTO.
3. All endpoint code paths and serialization settings are verified via tests, reviews, and execution results on the release build.

**Evidence:** API mapping and data-flow reviews; response schema tests; unauthenticated access tests; trace/log inspection results; commit SHA, build ID, environment, and reviewer sign-off.

**Limitations:** The claim applies only to this endpoint and release R. It **does not** prove all learner data across the system is processed within purpose or that other endpoints have safe schemas.

```mermaid
flowchart TD
    A["Risk: API leaks unnecessary personal data"]
    B["PRIV-02: Return only fields needed for dashboard"]
    C["Control: Minimal DTO + principal-scoped query"]
    D["Claim: Response matches schema on release R"]
    E1["Evidence: Mapping and data-flow review"]
    E2["Evidence: Schema, auth, and log tests"]
    F{"Assessment outcome"}
    G["Met within scope + document limitations"]
    H["Findings / missing evidence"]
    I["Fix or add verification; re-run"]
    A --> B --> C --> D
    D --> E1 --> F
    D --> E2 --> F
    F -->|Sufficient evidence| G
    F -->|Not met| H --> I --> F
```

An evidence record might follow this structure (IDs are illustrative):

```yaml
requirement_id: PRIV-02
claim: "The learning-summary API returns only two approved summary fields"
scope:
  endpoint: "GET /api/me/learning-summary"
  release: "release-example"
  environment: "staging with matching security config"
controls:
  - "Server-side principal authentication"
  - "Output restricted to LearningSummaryView DTO"
evidence:
  - type: api_schema_test
    result: PASS
    artifact: "ci/example-run/schema"
  - type: authorization_test
    result: PASS
    artifact: "ci/example-run/auth"
  - type: data_flow_review
    result: REVIEWED
    artifact: "reviews/example"
open_findings: []
assumptions:
  - "Endpoint has no secondary data output path outside the tested response"
reassess_when:
  - "Changes to DTO, serializer, authentication, or telemetry"
```

In real deployments, artifacts must exist, results must come from real runs, and records need timestamps, owners, build/commit IDs, configurations, test scopes, and links to findings. Never mark `PASS` merely because "tests were written" without execution results.

## 8. Assessment Methods and Evidence Limitations

Privacy assessment typically combines **technical checks** with **process and business reviews**:

| Method | What Does It Verify Well? | What Can It Not Prove Alone? |
| --- | --- | --- |
| Data inventory and data-flow review | Where data is processed, which systems and recipients it touches, and for what purpose. | That live configurations and behavior do not diverge from diagrams without testing. |
| Privacy threat modeling / privacy impact assessment | Impacts on individuals, risks of identifiability, linkability, tracking, opacity, lack of control. | That every risk has been eliminated. |
| API / integration / E2E tests | Allow/deny flows, schemas, permissions, and behaviors explicitly tested. | Uncovered access paths or untested edge cases. |
| Observing payloads, logs, traces, and configs | Data actually transmitted, stored, or shared in observed environments. | Behavior in all other environments or at all other times. |
| Process and vendor audits | Governance of purposes, owners, processing rights, user request logs, and exceptions. | Absence of technical bugs without implementation testing. |
| Deletion and retention checks | Deletion jobs, expired data, and exception records in inspected systems. | Copies at downstream recipients, backups, or derived datasets outside scope. |

Three outcome states should be recorded clearly:

- **Satisfied within assessed scope:** Evidence is sufficient and valid for the stated claim, version, environment, and criteria.
- **Insufficient evidence:** Missing visibility into a data flow, test result, or processor record; cannot yet conclude the claim is met.
- **Non-conformance / finding:** Observed behavior or documentation fails criteria; log, classify severity, assign owner, and re-verify after fixes.

**Evidence expires by context:** adding an analytics SDK, switching storage providers, opening a new API, copying data into a new warehouse, or changing statistical aggregation can all invalidate prior conclusions. Assurance is not a permanent certificate.

## 9. Maintaining Continuous Privacy Assurance

A practical program can operate as a continuous loop:

1. **Data inventory and ownership:** Maintain a catalog of data categories, purposes, sources, recipients, retention windows, storage systems, and accountable owners.
2. **Risk assessment:** Evaluate impacts on individuals, likelihood, and conditions leading to misuse or re-identification; prioritize by context.
3. **Translate into testable requirements:** Link privacy objectives to requirements, controls, acceptance criteria, and assessment records.
4. **Verify during development:** Review schema changes, data flows, third-party libraries, and tracking/analytics; automate schema, authorization, and config checks where suitable.
5. **Release gates:** Require valid evidence for critical data flows; document exceptions, approvers, and remediation deadlines.
6. **Operational monitoring and audits:** Track anomalous access, processor privileges, retention job execution, user requests, and periodic review findings.
7. **Remediation and reassessment:** Scope impact, stop ongoing exposure, address affected data where needed, retest, and update assurance conclusions.

Useful metrics include **percentage of critical data flows with a data owner and approved purpose**, **percentage of privacy requirements with valid evidence**, **count of un-reconciled data-receiving systems**, **expired data lacking justified retention**, **remediation time for high-severity findings**, and **percentage of valid user requests fulfilled within applicable deadlines**.

Never rely on "0 reported privacy incidents" alone to claim safety: that may stem from missing monitoring, lack of reporting channels, or undetected breaches. Likewise, do not substitute raw passing test counts for evaluating processing purposes and real data flows.

### Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Encrypted data has no privacy risk." | Encryption reduces certain unauthorized-read risks; purpose misuse, over-retention, and inference remain risks. |
| "Stripping names makes data anonymous." | Mapping keys or attribute combinations may still enable re-identification. |
| "User clicked agree, so we can process anything." | Scope and validity of consent must be examined, alongside purpose, protection, and individual rights requirements. |
| "API authorization is right, so privacy is done." | Privacy also covers collection, purpose, sharing, retention, individual rights, and control. |
| "Deleted from the primary database means completely deleted." | Also check replicas, logs, caches, backups, and recipients per policy, feasibility, and valid exceptions. |
| "Last year's audit passed, so no checks are needed this year." | Any change to data flows, technology, or purpose can invalidate prior evidence. |

## 10. Self-Practice Scenario

A learning platform plans to integrate an external analytics service to measure lesson completion rates. By default, the SDK sends email, device ID, IP, lesson name, and study timestamp. Product specs state they only need **completion rates per course**; engineering has enabled HTTPS and user authentication.

Complete the following tasks:

1. Identify at least **three privacy risks** in this design, including risks arising even when the vendor operates strictly as documented.
2. Propose the minimal data fields needed for the analytics goal, and flag fields/linkages that still require re-identification risk evaluation.
3. Write one verifiable requirement for outbound payload minimization and one for retention/sharing.
4. Sketch a **claim → argument → evidence** chain for outbound data minimization, including payload tests and SDK configuration reviews.
5. If a subsequent release adds per-class statistics, list which evidence must be reassessed.

**Self-check hints:** HTTPS protects certain transport properties, not what data should be sent. Email and device ID may be unnecessary for completion rates; IP, timestamps, and very small cohorts still create individual linkability. Review schemas, purposes, processing bases, recipient scopes, retention periods, and individual rights workflows. Evidence should include data-flow maps, SDK configs, observed live payloads, automated tests, vendor review records, and post-change assessment results.

## Summary

**Privacy** is a security objective governing how data about individuals is collected, used, shared, and retained—even without unauthorized access. Achieving **security assurance** for this objective requires linking **risks → verifiable privacy requirements → controls → claims/arguments → evidence → finding remediation → reassessment**. Conclusions are trustworthy only when evidence matches scope, remains traceable and current, and reflects both technical behavior and operational processes.
