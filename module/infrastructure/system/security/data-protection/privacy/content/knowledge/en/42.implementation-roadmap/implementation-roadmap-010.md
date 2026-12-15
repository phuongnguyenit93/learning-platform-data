# Data Protection Privacy Capstone Exercise

This exercise requires designing and demonstrating a privacy protection solution for an end-to-end data processing flow. Learners must connect business purposes with collected data, usage, notices, access controls, sharing, retention, deletion, and individual rights.

The final deliverable is not a list of security tools. It is a decision record usable by product, engineering, and operations teams together to implement, test, and monitor residual risk.

All organizations, accounts, and data in this prompt are synthetic. Never put real personal data into submissions, practice environments, or test tools. Operational timelines proposed by learners are design choices for the scenario, not universal legal deadlines.

## 1. Objectives and Execution Format

Upon completion, learners must demonstrate the ability to:

- Distinguish primary purposes from secondary purposes and define minimal data for each.
- Identify risks to individuals, even without unauthorized access.
- Apply Privacy by Design to APIs, reports, events, and background jobs.
- Design notices, choices, and rights fulfillment tied to actual processing.
- Propose and verify retention, deletion, and copy-management mechanisms.
- Screen for privacy impact assessment needs, record decisions, and track residual risk.

This can be done individually or in groups. If working in groups, assign product, engineering, operations, and challenger roles to test assumptions from multiple perspectives. That is one exercise format; a single learner can still step through each role sequentially.

Building a full application is not required. Designs, minimal data models, and verification tests may be presented via documentation, diagrams, pseudocode, or a small program. If writing code, clearly distinguish what is runnable from what is proposed design.

## 2. Context: LearnBridge Learning Platform

LearnBridge is a simulated platform providing courses to users belonging to partner organizations. The two organizations in this exercise are `ORG-A` and `ORG-B`. Each learner belongs to one organization within this scenario.

Existing features:

1. Learners log in, take courses, and view their own progress.
2. The platform sends notifications necessary for course operations through an email delivery provider.
3. Support staff handle tickets when learners encounter errors.
4. The system records usage events for operations and service-usage analytics.

Upcoming additions:

- Weekly progress reports for each partner's training coordinator.
- Supplemental course recommendations based on learning behavior.
- Intake and tracking for individual requests to access, rectify, or delete data.

In the initial design, the product team plans to reuse the same full profile record across all functions. Partner reports will be emailed as files, and learning events copied into an analytics warehouse. There is no unified retention schedule yet.

### 2.1. Known Business Conditions

| Condition | Content |
| --- | --- |
| Viewing progress purpose | Learners need to see what they completed to continue studying |
| Program reporting purpose | Partners need usage levels and completion rates for sponsored programs |
| Individual support | May need to view specific data upon a verified support request |
| Operational notifications | Send content directly tied to course usage |
| Supplemental recommendations | Separate feature; requires assessing data, processing conditions, and suitable choices |
| Authorization | `ORG-A` coordinators must not view `ORG-B` data |
| Individual rights | Must have appropriate intake, verification, and routing to relevant stores |
| External dependencies | Email delivery provider and partner systems receiving reports |

The prompt does not lock down jurisdiction, operating region, or final legal roles of the parties. Learners must document information needing clarification and who must decide, rather than asserting a single processing basis or role for all flows. Unresolved questions do not prevent designing data minimization and access boundaries upfront.

### 2.2. Initial Data Catalog

| Data group | Planned fields | Questions to examine |
| --- | --- | --- |
| Account | `learnerId`, `organizationId`, display name, contact address | Which fields are needed for login, display, and notifications? |
| Progress | `courseId`, completion status, quiz score, updated timestamp | Who needs to see each field and at what granularity? |
| Behavior | Lesson open timestamp, duration, device, network address | Is full collection needed for every purpose? |
| Support | Request content and staff notes | Could users input unexpected extra data? |
| Choices | State per choice, related notice version, change timestamp | Enough to enforce and explain choices? |
| Reports | Periodic exports, creator, recipients | Can data be aggregated or stripped of identifiers? |
| Operations | Logs, traces, error queues, backups | Do these copies have their own purposes and retention limits? |

Account or organization IDs do not automatically anonymize data. In real systems, if they can link to an individual, related risks must continue to be managed.

## 3. Planted Weaknesses in the Scenario

Engineering provided the following current-state description. These are exercise assumptions, not implementation guidance:

```text
GET /learners/{learnerId}/progress
    returns the full profile plus progress;
    only checks whether the caller is logged in.

POST /reports/weekly
    generates a file with name, contact info, scores, and timestamped lesson opens;
    emails the file to a recipient list configured in the job.

LearningActivity event
    copies the entire learner profile into the payload;
    multiple consumers can read the same topic.

Support logs
    log entire requests and responses for easier debugging.

Account deletion
    sets accounts.deleted = true;
    no steps yet for analytics warehouse, caches, or exports.

Restore
    backups can bring old data back;
    no reconciliation step yet for rectification or deletion decisions.
```

Do not assume every weakness carries the same risk level. Learners must analyze who could be affected, what data is involved, and what harm might occur. A small technical flaw can have major consequences if it opens an entire profile to unauthorized viewers.

## 4. Minimum Synthetic Dataset

Create a dataset with at least the following subjects. IDs are for practice only and do not correspond to real people.

| ID | Organization | Role in tests |
| --- | --- | --- |
| `U-101` | `ORG-A` | Learner with progress data and one support ticket |
| `U-102` | `ORG-A` | Learner who turned off supplemental recommendations |
| `U-201` | `ORG-B` | Learner used to test cross-organization access |
| `M-A` | `ORG-A` | Training coordinator for partner A |
| `M-B` | `ORG-B` | Training coordinator for partner B |
| `S-01` | Internal | Support staff with restricted task scope |

Add data scenarios:

- One report group with only a single completer in the period.
- One record past the learner-proposed retention period.
- One deletion request completed in the primary database but not yet handled in search or analytics.
- One recommendation job queued before `U-102` changed their choice.
- One backup created prior to `U-101`'s deletion request.
- One error log entry containing an overly broad synthetic payload.

If using fake names or contacts, mark them clearly as synthetic data. Do not invent realistic phone numbers, IDs, or sensitive info to complete the exercise. Create only fields needed for tests.

## 5. Task A — Lock Purposes and Minimize Data

Build a table per activity, at minimum covering: viewing personal progress, program reporting, support, operational notifications, supplemental recommendations, and technical monitoring.

| Activity | Target outcome | Minimal data | Do not collect or share | Recipients |
| --- | --- | --- | --- | --- |
| View personal progress | Learner resumes right section | Fill per analysis | Fill per analysis | Authorized learner |
| Program reporting | Assess program usage | Fill per analysis | Fill per analysis | Correct partner coordinator |
| Support | Resolve a specific issue | Fill per analysis | Fill per analysis | Task-assigned staff |

Also answer:

1. Which purposes can be met with aggregated or less granular data?
2. Which fields are used out of implementation convenience without a clear need?
3. Which data is generated or inferred without direct user input?
4. If usage purpose changes, what review point and decisions are needed before opening a new flow?
5. What information is missing to determine processing conditions and cross-party responsibilities?

**Deliverable A:** purpose–data table and assumption log. Each assumption needs a rationale, impact if wrong, and person or source to verify. Do not use one blanket consent option across all activities to close all questions about processing conditions.

## 6. Task B — Map Flows and Inventory Copies

Draw a diagram from learners to data stores and recipients. The diagram must show:

- Primary application, database, and caches.
- Queues or event mechanisms.
- Analytics warehouse, reports, and temporary files.
- Logs, error-tracking systems, and support tools.
- Email delivery provider and report-receiving partners.
- Backups and restore paths.

On each arrow, label data or field groups, purpose, and operationally accountable party. For each store, record the identifier used to locate an individual's data and related update/deletion mechanisms.

If unsure whether data is copied onward by a recipient, flag it as an open clarification item. Never end a diagram at the label "third party" without describing responsibilities.

**Deliverable B:** diagram and store catalog. Others must be able to follow a rectification or deletion request through them without guessing auxiliary systems.

## 7. Task C — Assess Risks and Choose Mitigations

Write at least six risk scenarios. At least two must not stem from unauthorized access—such as authorized sharing that is overly granular or over-retaining data.

Phrasing pattern:

> Due to **cause**, during **processing flow**, **event** may occur to **affected group**, leading to **specific harm**.

Use this structure:

| ID | Harm scenario | Consequence | Likelihood | Existing measures | Confidence |
| --- | --- | --- | --- | --- | --- |
| R-01 | Fill per analysis | State level and rationale | State level and rationale | List only measures actually in prompt or clearly proposed | State missing evidence |

Explain the rating scale you use. A numeric formula without justification is unnecessary; consistency matters, as does not ignoring severe consequences simply because frequency is unclear.

For each risk, choose a treatment path: drop or narrow the activity, reduce risk via design changes, clarify responsibilities with stakeholders, or escalate remaining risk to an authorized decision-maker. Every risk needs at least one measure acting on its root cause.

**Deliverable C:** risk register and treatment plan with owners, priorities, acceptance criteria, and expected residual risk. Clearly distinguish current levels from projected post-mitigation levels; unverified measures do not prove reduction yet.

## 8. Task D — Redesign Data Contracts and Access Control

Propose inputs, outputs, and authorization checks for three flows:

1. Learner reading their own progress.
2. Coordinator viewing reports for the right organization.
3. Support staff viewing data required for a specific ticket.

Do not merely name roles. Show how callers link to target objects, organization scope, and allowed operations. Background jobs or file exports also need matching policies.

Illustrative output structure for the progress screen:

```json
{
  "courseId": "COURSE-01",
  "completedUnits": 4,
  "totalUnits": 10
}
```

This illustrates output minimization, not a mandatory schema for all systems. If the screen needs more fields, justify the purpose. Do not dump the full profile into responses simply because the stored object has it.

For partner reports, decide:

- When aggregate metrics suffice versus when individual-level detail is truly needed.
- How small groups, filters, and period-over-period comparisons can expose individuals.
- Who can generate, download, and forward outputs, and what time limits apply.
- How previously exported data is governed.

For events, propose purpose-specific payloads or an appropriate minimization approach. Avoid copying the entire learner entity to every consumer.

**Deliverable D:** data contracts, permission matrix, and pseudocode for one authorization check flow. Include at least one denied case with the same role but different data scope.

## 9. Task E — Notices, Choices, and Individual Rights

Draft a short notice to learners about partner reporting. The notice must reflect actual design: what data, for what purpose, who receives it, how to find retention info, and channels for requests or questions. Never promise "we do not share data" if vendors or partners still receive information.

Separately design choice management for supplemental recommendations if your solution uses choice for it. Must show:

- Choice wording and scope, unbundled from mandatory service-operation notices.
- Default state, timing of presentation, and how to change it.
- Server-side state and how updates propagate to processing points.
- Handling queued jobs when a choice changes.
- Evidence retained to explain state, with appropriate scope and retention.

Next, design the intake workflow for access, rectification, or deletion requests:

```text
Intake -> Appropriate verification -> Scope determination
       -> Execute across relevant systems
       -> Verify / handle exceptions -> Respond
```

Add failure states, retries, and pending recipient actions. Never mark complete just because deletion on one table returned success. Identity verification must be proportionate; do not demand sensitive ID documents for every request by default.

**Deliverable E:** draft notice, choice design, and request-handling workflow diagram. Document open questions regarding deadlines or exceptions to be determined under applicable rules, rather than inventing universal legal obligations.

## 10. Task F — Retention, Deletion, and Recovery

Propose a retention matrix for at least six categories: accounts, progress, raw behavior, reports, support records, and logs. Add rows for backups and request-orchestration data if needed.

| Data group | Remaining needed purpose | Clock start trigger | Duration or termination condition | Enforcement mechanism | Exceptions |
| --- | --- | --- | --- | --- | --- |
| Raw behavior | Fill per analysis | Fill per analysis | Propose and explain | Specific job or mechanism | Scope and decision-maker |

If proposing days or months, explain why that duration fits the scenario's purpose. Never pick one universal number for all data merely for configuration ease.

Design the deletion flow for `U-101`, covering:

1. Live data, caches, and indexes.
2. Analytics warehouse and derived datasets still relatable to individuals.
3. Unprocessed events or queued jobs.
4. Exports and coordination duties with recipients.
5. Cases needing partial retention under valid bases: scope, use restrictions, and reviews.
6. Backups and steps reapplying decisions upon restore.

Explain the difference between soft deletion, live-system deletion, identifier replacement, and data no longer identifiable under appropriate assessment. Do not treat them as identical operations.

**Deliverable F:** retention matrix, error-handling deletion flow, and recovery scenario. Any trace used to prove deletion must itself have bounded data scope, read permissions, and its own retention.

## 11. Task G — Screening and Drafting a Privacy Impact Assessment

Conduct a screening pass for the planned design. Weigh at least:

- Level of behavioral tracking and cross-time linkability.
- Sharing learning data within the learner–sponsor relationship.
- Granularity, user count, processing duration, and inference potential.
- Recommendation feature and using data outside core functionality.
- Individual choice, rights execution, and remediation capability.
- Special data or edge cases left open by the prompt.

Conclusions must state: is there enough info to decide, which parts need deep assessment, and who must participate. Internal criteria do not replace determining when an assessment or other step is mandatory under applicable rules.

Draft an impact assessment covering: processing description, necessity and proportionality, less data-intensive alternatives, potential harms, mitigations, appropriate consultation, residual risk, and decision. Do not pretend users or experts were consulted; state a consultation plan if not yet done.

**Deliverable G:** screening result and draft assessment with open questions. Questions affecting conditions to launch processing must become pre-release decision gates for that scope.

## 12. Task H — Prove with Test Scenarios

Build a verification plan with inputs, actions, expected outcomes, and evidence. Include at least these cases:

| ID | Scenario | What to prove |
| --- | --- | --- |
| T-01 | `U-101` requests `U-201`'s data | Cannot read out-of-scope data; errors leak no extra info |
| T-02 | `M-A` swaps organization parameter to `ORG-B` | Scope is enforced server-side regardless of caller-supplied values |
| T-03 | A profile field is added to the entity | Existing APIs and events do not automatically expand outputs |
| T-04 | Failing request carries a multi-field payload | Logs, traces, and error trackers do not capture out-of-design payloads |
| T-05 | `U-102` changes choice while job is queued | Job executes per defined rule for current state |
| T-06 | Report group has only one person | Inference risk controlled across relevant filters and comparisons |
| T-07 | Deletion fails in analytics warehouse | Failure detected, retried, and not falsely reported complete |
| T-08 | Record just passed expiration and job re-runs | Boundary timing accurate; re-run causes no unexpected errors |
| T-09 | Restoring backup predating deletion request | Removed data is not returned to use against the decision |
| T-10 | `M-A`'s permissions revoked before downloading report | Output access handled per design at the appropriate time |

Not every case must be an automated test. Config checks, operational drills, or output reviews can suit, provided limits are stated. Distinguish **executed**, **designed only**, and **unable to run yet**. Never use real data to make evidence look more convincing.

**Deliverable H:** plan, execution results if any, defects, and limitations. Evidence should be just enough to verify, avoiding creating an unnecessary data copy.

## 13. Task I — Roadmap and Release Decision

Create a dependency-driven roadmap rather than listing tasks by ease. Distinguish:

- Prerequisites before processing or sharing data in planned scope.
- Measures deferrable with proper rationale, owner, and interim limits.
- Unclear assumptions or obligations needing an authorized decision.
- Post-deployment monitoring and reassessment signals.

Template:

| Task | Linked risks | Dependencies | Owner | Acceptance | Launch gate condition |
| --- | --- | --- | --- | --- | --- |
| Separate partner report output | Corresponding risk IDs | Lock purpose & required fields | Specific role | Specific evidence | Which scope opens only after passing |

Add a simulated decision: ship, narrow scope, or hold release. Decisions must rest on outcomes and limits, not on what percentage of a checklist is done.

**Deliverable I:** roadmap, residual risk, and decision record. Name who would approve in practice; this exercise is not an authorization to process real data.

## 14. Solution Hints and Critique Points

Use this section to cross-check after completing your own analysis. Multiple solutions can succeed if purposes, risks, and evidence are well explained.

### 14.1. A Sound Data Minimization Direction

The personal progress screen may only need course status and completed-unit counts. Contact data for notifications does not need to appear in every progress response.

Program reporting should start by asking whether total participants and completion rates suffice. If supporting a specific individual is needed, design a separate flow with clear permissions and purpose rather than sending detailed lists to all coordinators.

Do not assume hiding names solves small-group reporting. Recipients may know group rosters and infer individuals from period-over-period shifts. Test filter combinations, limit granularity, or choose different presentations suited to context; no single group threshold guarantees safety for all reports.

### 14.2. A Sound Architectural Control Direction

Separating DTOs or data contracts by purpose prevents adding entity columns from accidentally broadening sharing. Authorization must happen server-side covering objects, organizations, actions, and context. Background jobs should not rely indefinitely on permissions from creation time if design requires re-checking before running or delivering results.

Event payloads must be tailored to consumers. If a consumer only needs to know progress changed, avoid stuffing the full profile into the event. If sending only a reference ID for consumers to look up, still govern lookup permissions and necessity of retrieved fields.

### 14.3. A Sound Request and Copy Handling Direction

Deletion requests should track each store needing action, distinguishing success, failure, and exceptions. Jobs must be idempotent; if one store fails, detect and continue handling per process rather than reporting completion for the whole request.

Backups must be evaluated by real usage and lifecycle. If individual records cannot be deleted inside backups yet, designs must specify access restrictions, expiration timing, and steps blocking reintroduction of deleted data post-restore. You cannot merely declare "backups are out of scope."

### 14.4. A Sound Transparency and Decision Direction

Notices must describe the designed, verifiable flow. Using choices for supplemental recommendations must be separated from processing needed to run courses, while still defining suitable processing conditions per purpose in context.

If cross-organization bugs persist or overly broad profile reports remain uncontrolled, reasonable options are keeping features in synthetic environments, dropping detailed sharing, or narrowing launch scope. A plan to fix later does not make current risk acceptable.

## 15. Evaluation Rubric

Use this scale for submission feedback. Scores help compare exercise quality and do not replace safety criteria for a real system.

| Criterion | Max points | Signs of strong work |
| --- | --- | --- |
| Purpose and minimization | 15 | Separates purposes, justifies every data group, and drops unnecessary parts |
| Flows and copies | 10 | Includes secondary systems, recipients, backups, and record lookup paths |
| Risk analysis | 15 | Describes human harm, gives reasoned ratings, and goes beyond leakage |
| Access and sharing design | 15 | Object/scope permissions; minimal outputs; handles small groups and exports |
| Transparency, choice, and rights | 15 | Content matches behavior; orchestrates requests, errors, and proportionate verification |
| Retention, deletion, and recovery | 10 | Has enforcement, specific exceptions, and tests restore scenarios |
| Verification | 10 | Includes failure cases, evidence, and distinguishes run vs. proposed |
| Impact assessment and decision | 10 | Documents assumptions, residual risk, accountability, and release gates |
| **Total** | **100** | |

Even with a high total score, submissions need revision if any core gap remains: undefined purposes, cross-scope access allowed, no path to handle individual requests in scope, or claiming deletion while ignoring known copies. Those gaps must become concrete actions rather than being offset by polished presentation.

## 16. Pre-Submission Self-Check

- I used solely synthetic data and put no real data in evidence.
- Every retained or shared data item links to a specific purpose.
- I distinguished security from privacy and included risks beyond unauthorized access.
- Diagrams cover logs, queues, analytics warehouses, recipients, and backups.
- Measures act on root causes, not merely adding encryption or notices.
- Access permissions are enforced server-side by scope and object.
- I did not call coded data anonymous without an evaluation basis.
- Individual choices and rights take effect across relevant flows.
- Retention and deletion include execution, failure detection, retries, and restore handling.
- I clearly separated verified items, unknowns, and needed decision-makers.
- The roadmap defines launch conditions and reassessment signals.

A complete submission demonstrates the path from business need to minimal data, from potential harm to evidenced controls, and from release decisions to long-term monitoring accountability. That is the capability needed to protect privacy throughout the personal data lifecycle.
