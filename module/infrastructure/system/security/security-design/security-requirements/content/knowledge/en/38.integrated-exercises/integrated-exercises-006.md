# Integrated Practice: Mapping ASVS to the Backlog

## 1. Objectives and Deliverables

**Mapping ASVS to the backlog** establishes verifiable links between requirements in a chosen ASVS version and application requirements, engineering work items, and verification evidence. The goal is to help the team know what to build, test, and maintain, rather than merely slapping a security label onto tickets.

One ASVS line does not necessarily correspond to one user story. It may require policy documentation, changes across multiple components, and multiple verification activities. A shared work item may also contribute to multiple source requirements without fully proving all of them on its own.

The practice submission includes:

1. ASVS version, target verification level, and application scope.
2. Catalog of source requirements with applicability decisions and rationale.
3. Internal requirements concretized by assets, architecture, and threat model.
4. Backlog containing decision, implementation, and verification work with clear dependencies.
5. Acceptance criteria, definition of ready, and definition of done.
6. Traceability matrix from source to enforcement scope and evidence.
7. Reporting of gaps, exceptions, and updates when sources change.

Learners should draft an initial version before reviewing the samples. Product work items and parameters in the exercise are illustrative designs, not the complete set of requirements to achieve an ASVS level.

## 2. Lock Version, Level, and Meaning of Mapping

### 2.1. Pin the Source So Links Keep Their Meaning

ASVS is an application security verification standard. This exercise pins **ASVS 5.0.0**. Use versioned references such as `v5.0.0-8.2.2`, because IDs or text may change across releases. Release sources and referencing rules are published on the [OWASP ASVS project page](https://asvs.owasp.org/).

Do not link to a development branch as if it were a snapshot of the pinned release. The mapping record must state release version, language, source location, and adoption time. Internal translations or paraphrases must retain links to the source text to check for discrepancies.

### 2.2. Verification Levels Are Not Ticket Priority Labels

In ASVS 5.0.0, levels L1, L2, and L3 represent sets of requirements at corresponding levels; an L2 target includes applicable L1 and L2 requirements, including stricter conditions stated in each item. Organizations choose targets by context; do not treat L1 as P1 or L2 as P2. [ASVS 5.0.0 Introduction](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0/5.0/en/0x03-What-is-the-ASVS.md).

The exercise assumes the team targets L2 for the application, potentially supplementing items outside that set based on risk. Sample tables illustrate only a subset of work. Concluding on an L2 target requires assessing the entire applicable set of the finalized scope, not only the lines included in this lesson.

### 2.3. Distinguish Documentation, Implementation, and External Operations

ASVS 5.0.0 distinguishes documenting security decisions from enforcing them; verification activities may require documentation or architecture reviews, not black-box testing alone. The standard focuses on application security outcomes; for example, backups run by external processes are not automatically in ASVS scope. [Documented Scope and Decisions](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0/5.0/en/0x03-What-is-the-ASVS.md).

Therefore, the backlog may still contain recovery work, incident-response procedures, or contractual obligations needed by the system. Record dedicated sources for them; do not invent an ASVS ID just to make everything look covered by the standard.

## 3. Problem Statement: Multi-Organization Learning Platform

### 3.1. Architecture and Data

The platform includes browser, API, worker, queue, business store, report store, and audit channel. One person may belong to multiple organizations with different roles. Permissions in A do not automatically apply in B.

Authorized users request learner report exports. The API creates jobs, the worker reads data and creates files, and the download gateway serves content after checking corresponding conditions. Each report belongs to one organization. In this exercise, only the initiator still holding sufficient export permissions for the report scope may view status and download.

The progress API may return only the business-decided field set. Internal notes, support metadata, and authentication data are outside the set returned by that function. Edit rights per field must also be decided rather than inferred from read rights.

### 3.2. Product Decisions Used for the Exercise

| Item | Illustrative assumption |
| --- | --- |
| Session type | Server-managed opaque reference token; shared identity service is a dependency whose scope must be defined |
| Staff idle timeout | 15 minutes; only defined valid activities update the timestamp |
| Staff absolute timeout | 4 hours from the accepted root authentication timestamp |
| Expiration boundary | Session invalid starting right at the deadline |
| Permission source | System-managed organization, ownership, and assignment relationships |
| Server-side checks | API, worker, and data-serving points do not rely on hiding buttons for protection |
| Report permission revocation | Internal requirement selects a 60-second limit for new download requests after the authoritative source records revocation |
| Audit | Includes principal, resource, organization, action, outcome, and correlation info per dedicated policy |

These numbers must not be attributed as deadlines mandated by ASVS. Session decisions must be evaluated and justified against the full source-item text, not just by filling out a timing table.

Report-permission revocation rules also do not replace session-termination requirements. Revoking an export permission, invalidating a session, and disabling an account are distinct events with their own scopes and requirements.

### 3.3. Risks Used to Identify Required Work

- R-01: user reads unauthorized functions or reports.
- R-02: user in A affects data belonging to B.
- R-03: responses or updates expose or alter unauthorized fields.
- R-04: stolen session stays active past limits.
- R-05: cookie deleted only, while server still accepts old session credentials.
- R-06: worker uses technical privileges instead of initiator permissions.
- R-07: permissions change, yet stale data, caches, or download paths keep serving content.
- R-08: unable to trace or safely recover after an incident.

ASVS is one requirement source. Threat models, data, business, and operations may generate additional work even where the ASVS table has no direct matching row.

## 4. Process from Source to Backlog and Evidence

```mermaid
flowchart TD
    A["Lock version, level, and scope"] --> B["Catalog source requirements"]
    B --> C["Decide applicability and ownership"]
    C --> D["Concretize application requirements"]
    D --> E["Separate decision, implementation, and verification"]
    E --> F["Prioritize, map dependencies, and set release gates"]
    F --> G["Execute and collect evidence"]
    G --> H["Evaluate each in-scope source requirement"]
    H --> I["Report gaps and residual risks"]
    I --> B
```

Steps may iterate when unresolved design questions surface. Avoid copying full requirement text into every ticket. Maintain one canonical source record and link the work items needed to fulfill it.

A useful mapping must answer:

- Which components, actions, and data does a source requirement apply to?
- Which work items contribute which part to that requirement?
- Which conditions must hold before implementation or testing?
- Who is accountable for concluding satisfaction status?
- Which version and environment does the evidence belong to?
- How are unmet or unverified parts being tracked?

## 5. Cataloging Sources and Deciding Applicability

### 5.1. Minimum Source Record

| Field | Purpose |
| --- | --- |
| Versioned identifier | Keeps linkage to exact requirement, not chapter name alone |
| Source location and text | Allows checking verbatim wording plus level notes or related conditions |
| Source item level | Distinguishes from priority, effort, or sprint |
| Application scope | Functions, components, data, and environments to evaluate |
| Applicability decision | Applicable, justified not applicable, or pending applicability verification |
| Internal requirement | Product-specific concretized specification |
| Accountable owner | Person or role coordinating fulfillment and evaluation |
| Work mapping | Documentation, implementation, verification, and dependency items |
| Evidence, conclusion | Current results and limits; preserve history across changes |

When storing standard text in real tools, preserve full sources and conditions under permitted usage. Short descriptions in this exercise are learning paraphrases, not replacements for source text.

### 5.2. Not Applicable Differs from Not Done

If a protocol type or function does not exist in scope, a specific requirement may be not applicable after checking rationale. If the function exists yet lacks tooling, staffing, or evidence, it is unmet or unverified.

"Pending applicability verification" needs an owner and resolution deadline. Do not exclude it from reports in a way that turns unknowns into zero obligation.

### 5.3. Using Shared Components Does Not Mean Automatic Compliance

A shared session service or authorization library may implement part of a control. The application must still configure it, call it correctly, and cover all data-serving points. Record inherited parts, configuration conditions, and product-team responsibilities.

Vendor evidence does not prove the application's download gateway or worker used it properly. Extra application-level action may be needed even when the shared component was separately verified.

## 6. Selecting Sample ASVS Items While Preserving Source Meaning

### 6.1. Examples from the Authorization Category

IDs and levels below cross-reference [the ASVS 5.0.0 Authorization chapter](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0/5.0/en/0x17-V8-Authorization.md). The gist column is a brief paraphrase.

| Reference | Level | Gist |
| --- | --- | --- |
| v5.0.0-8.1.1 | L1 | Document functional and data permission rules |
| v5.0.0-8.1.2 | L2 | Document per-field read and edit rules |
| v5.0.0-8.2.1 | L1 | Enforce permissions on functions |
| v5.0.0-8.2.2 | L1 | Enforce permissions on specific data |
| v5.0.0-8.2.3 | L2 | Enforce permissions on fields |
| v5.0.0-8.3.1 | L1 | Place enforcement at a trusted service layer |
| v5.0.0-8.4.1 | L2 | Protect permission boundaries across organizations |

8.1.1 and 8.2.2 contribute differently: having an approved permission matrix does not prove API enforcement; passing an API test on one path does not replace documented rules.

**Note on mis-mapping parameters:** 8.3.2 at L3 requires immediate application of permission changes and handling when infeasible; the source item also states limits regarding information exposure. Do not substitute "60 seconds" and mark it passed. Internal limits of the exercise must be evaluated separately. [Requirement 8.3.2 in the source](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0/5.0/en/0x17-V8-Authorization.md).

### 6.2. Examples from the Session Management Category

Items below are from [the ASVS 5.0.0 Session Management chapter](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0/5.0/en/0x16-V7-Session-Management.md).

| Reference | Level | Gist |
| --- | --- | --- |
| v5.0.0-7.1.1 | L2 | Document idle, absolute timeouts, and related justifications |
| v5.0.0-7.3.1 | L2 | Enforce inactivity timeout per decision |
| v5.0.0-7.3.2 | L2 | Enforce absolute lifetime per decision |
| v5.0.0-7.4.1 | L1 | Session termination renders session credentials unusable |

7.1.1 also requires alignment with other controls and justification for any deviation from NIST SP 800-63B reauthentication requirements referenced by the source item. A table showing 15 minutes and 4 hours cannot close this item without that assessment.

7.4.1 cannot be closed merely by observing a cookie disappear. Evidence is needed that session credentials can no longer be used within the item's scope; identity-binding design must also be evaluated if present.

### 6.3. Keep Internal IDs Separate from Source IDs

Use `APP-AZ-01` or `APP-SES-01` for product requirements; use `BL-...` for backlog items. Do not alter ASVS text while keeping the original source ID as if it were the original requirement.

If a work item contributes only part of a source item, record the relationship as "contributes to" with scope rather than marking "satisfied" before a complete evaluation.

## 7. Splitting Work So Each Piece Is Deliverable and Verifiable

### 7.1. One Viable Backlog Structure

The team may organize an epic for protecting learner data and create underlying work items. An epic name is not a conclusion on ASVS compliance. Non-user-facing work still requires concrete outputs.

| Work item | Output type | Related sources | Primary dependencies |
| --- | --- | --- | --- |
| BL-AZ-01 | Decided, versioned function, data, and field rules | 8.1.1, 8.1.2 of v5.0.0 | Business scope and data model |
| BL-AZ-02 | Enforcing rules on read, list, and mutation APIs | 8.2.1, 8.2.2, 8.2.3, 8.3.1, 8.4.1 | BL-AZ-01 |
| BL-AZ-03 | Enforcing and verifying on worker, status, and download gateway | 8.2.2, 8.3.1, 8.4.1 | BL-AZ-01, async flow design |
| BL-SES-01 | Session decisions and evaluation of approved rationale | 7.1.1 | Identity flows, usage needs, risk |
| BL-SES-02 | Enforcing idle and absolute timeouts | 7.3.1, 7.3.2 | BL-SES-01, clock and session state |
| BL-SES-03 | Terminating sessions across credential-using paths | 7.4.1 | Map of sessions, clients, and enforcement points |
| BL-VER-01 | Assessing missing scope and synthesizing source conclusions | All in-scope sources | Document, implementation, and integration evidence |

Short codes in the source column keep the table readable; real work-item records must retain full references like `v5.0.0-8.2.2`. All mappings here contribute to specific scope, not claiming one ticket covers the entire application.

BL-SES-02 can split into separate idle and absolute items if independent delivery is needed. If split, preserve links to policy and aggregate assessment; do not drop a commitment just because it is not in the current sprint.

### 7.2. One Source Item Having Multiple Work Items

Resource-level permissions must work at both API and download gateway. BL-AZ-02 passing at the API is insufficient if BL-AZ-03 omits the download gateway. Do not sum two "Done" boxes in place of evaluating all execution paths.

Similarly, BL-SES-01 may finish before BL-SES-02. Documentation conclusions and enforcement conclusions require separate evidence. Dependency ordering prevents engineers from picking arbitrary timeouts in code and rewriting policy to match.

### 7.3. One Work Item Relating to Multiple Sources

A change at the download gateway may enforce resource permissions, maintain organization boundaries, and place checks server-side. For each link, record which criterion of the work item contributes to which source.

Do not use generic "related" links to calculate coverage. Distinguish "decides policy for", "partially enforces", "verifies criterion", and "provides evidence". Concluding source satisfaction is an evaluation step, not a label auto-generated from links.

## 8. Detailed Example: Report Authorization Ticket

### 8.1. Record BL-AZ-03

**Problem:** a user may know a job or file ID not created by them; the worker and download gateway hold broader technical privileges than users. Checking login status or hiding buttons will not satisfy product rules.

**Output:** enforcement points implement APP-AZ-01 and APP-AZ-02 within report scope. Work contributes to `v5.0.0-8.2.2`, `v5.0.0-8.3.1`, and `v5.0.0-8.4.1`; does not by itself conclude full application compliance for those items.

**APP-AZ-01 — Status read and download:** the server must resolve initiator, owning organization, and data scope from system-managed relationships. Allow only when the caller is the initiator and holds sufficient export permissions for that scope under applicable policy.

**APP-AZ-02 — Background processing:** the worker must bind the message to a valid job and evaluate execution conditions at the timing required by internal specifications. Do not use technical privileges to process a scope the initiator is not permitted to access.

### 8.2. Acceptance Criteria

| ID | Condition | Expected outcome |
| --- | --- | --- |
| AC-AZ-01 | Initiator holds sufficient permissions, right org, and report is ready | View status and download accurate content |
| AC-AZ-02 | User A references a real existing report belonging to B | Receives no out-of-contract content or metadata |
| AC-AZ-03 | Another user in same org has export permissions but is not the initiator | Cannot view or download report per finalized rules |
| AC-AZ-04 | Altering client-supplied organization, initiator, or scope fields | Creates no permission basis contradicting system-managed data |
| AC-AZ-05 | Job message mismatches registered organization or scope | Worker does not read out of scope, publishes no unintended valid files |
| AC-AZ-06 | Permissions change while job is queued or before download | Behavior matches timing and permission-change effect requirements |
| AC-AZ-07 | Required permission-decision source is unavailable | Does not fail open; creates no out-of-policy fallback data path |
| AC-AZ-08 | Request is denied | Creates no jobs or downloadable files outside contract; proper audit may still be recorded |

AC-AZ-03 is a product rule and must not be documented as wording mandated by ASVS for all applications. If the business allows sharing reports among peers in an organization, update requirements and criteria with an explicit decision, then re-evaluate the mapping.

### 8.3. Scope and Evidence

Evidence must identify which API, worker, status, and content-delivery paths were checked; test resources, organizations, and permissions; configuration and build. Review the design to determine whether any direct download paths or admin channels exist outside the list.

Testing with a non-existent ID does not replace testing with a real out-of-scope resource. A rejected response is also insufficient if a file is still created and readable through another path.

Split test-creation tasks if a different owner is needed, but do not omit verification responsibility from the work scope's definition of done.

## 9. Detailed Example: Session Policy and Enforcement

### 9.1. BL-SES-01 — Finalize Decisions

This work item must produce a versioned decision record on idle, absolute, time sources, counted activities, identity-service interactions, and risk-aligned rationale. Assessments required by source item 7.1.1 must have accountable owners; do not just record two timeouts and close.

The exercise decision chooses 15 minutes of inactivity and 4 hours absolute for staff. Background polling, heartbeats, rejected requests, and cookie reissuance must not reset all timestamps.

Evidence for the decision part includes finalized content, rationale, scope, and review. It is not evidence that the application enforces it.

### 9.2. BL-SES-02 — Enforce Both Deadlines

An internal requirement can be written:

```text
APP-SES-01

idleDeadline = lastMeaningfulActivityAt + 15 minutes
absoluteDeadline = rootAuthenticatedAt + 4 hours

A session must not be used for protected actions when:
  now >= idleDeadline
  or now >= absoluteDeadline.

Only policy-valid activities update the activity timestamp.
That update does not reset the root authentication timestamp.
```

Criteria must cover before, at, and after each deadline; frequent activity not exceeding absolute; polling not keeping sessions alive; and client-sent timestamps not extending server deadlines. Use a controllable clock at the appropriate layer, then verify integration of the time source and enforcement points.

The two outcomes should link to two separate enforcement commitments. Passing idle does not pass absolute; an existing policy also does not replace an enforcement test result.

### 9.3. BL-SES-03 — Session Termination

Termination path specs must identify which session credentials are invalidated, application scope, points that might still accept them, and meaning of a success response. With the exercise design, once termination is confirmed successful, replaying old session credentials must yield no protected data.

Test using credentials captured prior to logout, not solely by watching the cookie vanish. If the session at the identity service still exists, verify re-creating the application session per policy; do not report global logout across all systems when handling locally only.

Do not implicitly apply the 60-second report-permission limit to 7.4.1 and report source compliance. If current architecture cannot meet the required termination semantics, record the gap, redesign, or evaluate through the proper process.

## 10. Priorities, Dependencies, and Release Conditions

### 10.1. Prioritize by Context While Preserving Source Obligations

ASVS levels tell you which target set a requirement belongs to, while backlog order also depends on concrete risk, exposed paths, affected users, mandatory conditions, and implementation dependencies.

If cross-organization access is confirmed, blocking that path may need to precede less urgent improvements. Foundational documentation tasks still need completion for proper verification, but urgent fixes must not be delayed just waiting for every spreadsheet to look tidy.

You may use P0, P1, or team workflow labels. Store them in a separate field from L1, L2. Do not change the source level or mark not applicable just because a ticket is scheduled later.

### 10.2. Split Discovery Work When Decisions Are Missing

If you do not yet know whether the download gateway reads the permission source directly, create an architecture-verification task with question, output, owner, and deadline. Discovery completion must produce a decision or follow-up work, not just a comment saying "investigated".

An implementation task is not ready when core allow criteria remain ambiguous. Clear independent portions may proceed, but explicitly state those parts do not prove the pending condition.

### 10.3. Release Conditions Are Not Just Completion Percentages

If a mandatory requirement on organization boundaries fails, a high ticket-completion rate does not authorize release. Examine the exact gap, functional scope, temporary mitigations, and decision authority.

An exception is a record stating an applicable requirement is unmet within defined scope, duration, and conditions. It does not flip a verification result to pass and does not automatically permit waiving confirmed external obligations.

Do not claim "ASVS L2 achieved" solely from the sample tables in this exercise. When evaluating only a subset, describe the subset, version, scope, and limits of the conclusion.

## 11. Definition of Ready and Definition of Done

### 11.1. Conditions to Admit Work into Execution

A definition of ready may require:

- Source exists with version and application scope.
- Clear whether the work contributes all or part of an internal requirement.
- Business rules, parameters, and authoritative sources are sufficiently clear.
- Enforcement points, dependencies, and accountable owner exist.
- Criteria cover relevant positive, negative, and failure paths.
- A way exists to prepare test identities, data, and environment.
- Unknowns have owners and are not presented as finalized decisions.

These conditions are not a new approval bureaucracy outside existing team workflows. They help assignees understand the required outputs.

### 11.2. Work Completion Conditions

Depending on output type, completion requires corresponding decision content, implementation, or evidence. For implementation work, it typically requires changes present in the build under review, verified criteria, recorded uncovered scope, and updated related docs.

Not every item requires automated tests. Policy evaluations may need document reviews; platform configs may need inspection and observation; timing or permissions require appropriate testing. Match methods to commitments.

Evidence must identify the assessment run, requirement version, build, configuration, environment, data, method, results, and limits. Do not use a single link to the "latest" run as the sole record for past decisions.

### 11.3. Source Completion Is an Aggregate Conclusion

Track axes separately:

| Axis | Illustrative statuses |
| --- | --- |
| Applicability | Applicable, justified not applicable, pending verification |
| Work items | Not started, in progress, delivered, blocked |
| Verification | Not evaluated, partially met, failed, met within scope, needs re-evaluation |
| Exceptions | None, under review, active, expired |

An applicable source is concluded satisfied only with sufficient evidence across required criteria and scope. All contributing work items being "Done" is insufficient if the work breakdown missed part of the requirement.

## 12. Evidence Matrix, Metrics, and Source Updates

### 12.1. Illustrative Status View

Suppose the team reviews a six-item source subset on a locked build and configuration:

| Source | Primary contribution | Assumed evidence | Illustrative conclusion |
| --- | --- | --- | --- |
| v5.0.0-8.1.1 | BL-AZ-01 | Function and data rules reviewed across full scope | Met within scope |
| v5.0.0-8.1.2 | BL-AZ-01 | Field read/edit rules and related conditions reviewed | Met within scope |
| v5.0.0-8.2.2 | BL-AZ-02, BL-AZ-03 | API passed; download gateway not yet fully tested | Partially met |
| v5.0.0-8.4.1 | BL-AZ-02, BL-AZ-03 | A status path returns metadata of another organization | Failed |
| v5.0.0-7.1.1 | BL-SES-01 | Policy and rationale evaluated against full source item | Met within scope |
| v5.0.0-7.4.1 | BL-SES-03 | Termination verified across in-scope consumption points passed | Met within scope |

This is hypothetical data to practice reporting, not results run on a product. In this scenario, BL-VER-01 must retain failures and unverified parts, rather than painting everything green because the API has shared middleware.

### 12.2. Metrics Need Clear Denominators and Meaning

For the subset above, sources mapped to work items are 6/6, while sources fully verified within scope are 4/6. The two numbers answer two different questions.

A general calculation:

```text
Mapping coverage =
  number of applicable requirements with appropriate work items or existing evidence
  / total applicable requirements in the locked set

Verified rate =
  number of applicable requirements with sufficient valid passing evidence
  / total applicable requirements in the locked set
```

Report items pending applicability verification separately so they do not vanish from overviews. If not-applicable items or exceptions exist, present rationale and counts separately; do not count exceptions as passed.

4/6 is neither the percentage of risk eliminated nor full ASVS L2 compliance. One failing cross-organization item can determine release readiness regardless of overall percentages.

### 12.3. When Version or Scope Changes

Transition processes must preserve old source, new source, and relationship type: unchanged, meaning changed, split, merged, added, or removed. Compare text and conditions rather than matching ID numbers alone.

Assess impact on internal requirements, work items, criteria, and evidence. A previously passing case may still contribute to unchanged parts, yet not cover new parts. Keep history so past release decisions know which source set they relied on.

Internal changes like adding workers, direct download paths, data field types, or identity services also trigger mapping re-evaluation even when the ASVS version is unchanged.

### 12.4. Tools Support Consistency Only

Checks can verify that source IDs exist, versions are present, links are unbroken, owners are clear, and evidence does not point to obsolete builds. Choose one system of record per object type so two manual tables do not drift apart.

The presence of a link does not prove semantic sufficiency. Tools must not auto-transition a source to passed merely because all linked tickets closed.

## 13. Common Mapping Mistakes

| Symptom | Problem | How to fix |
| --- | --- | --- |
| One ticket for an entire chapter | Scope too broad; unclear what remains missing | Keep source items distinct and split work into verifiable outputs |
| Copying source sentence as sole acceptance criterion | Unconcretized data, actions, and states | Add app requirements and positive, negative, failure cases |
| Doing documentation part only | Enforcement remains unverified | Separate doc work from implementation and evidence |
| Middleware only or testing one endpoint | May miss workers, lists, fields, and direct downloads | List all enforcement points per scope |
| L1 maps to P1, L2 maps to P2 | Conflates source level with backlog priority | Use distinct fields and prioritize by context |
| Attaching IDs without versions | Identifiers can change meaning across releases | Keep locked version and source location |
| Tagging an internal deadline as ASVS-mandated | Misattributes source or hides gaps | Keep internal decisions separate; verify compatibility with source |
| Provider is certified so application passes | Configuration and integration remain unchecked | Record inherited portions and app responsibilities |
| Lacking tooling so marked not applicable | Confuses implementation capability with requirement scope | Retain gap or verification work item |
| Marking pass because an exception exists | Turns risk-acceptance decision into compliance evidence | Track exceptions and verification conclusions separately |
| Green tests close all linked sources | One test may cover only one slice | Record specific contributions and evaluate cumulatively |
| Tagging ASVS onto every operational task | May exceed source content and scope | Use internal sources or proper obligations when no direct mapping exists |
| Upgrading versions by bulk prefix find-and-replace | Loses semantic and scope changes | Compare content, splits/merges, and affected evidence |

## 14. Practice and Handover Conditions

### 14.1. Execution Steps

1. Lock ASVS 5.0.0, L2 target, and exercise product scope.
2. Create the source catalog for sample items, retaining links to the right release.
3. Decide applicability by function and note items needing verification.
4. Write product rules for functions, records, fields, and sessions.
5. Split decision, implementation, and verification items; link dependencies.
6. Write criteria for API, worker, status, download, and sessions per scope.
7. Design tests using real out-of-scope resources, controllable clocks, and failure scenarios.
8. Build the matrix of contributions, evidence, and source statuses.
9. Record dedicated requirements for audit, report-permission revocation, and recovery without inventing ungrounded source links.
10. Simulate a change such as adding a direct download path, then update affected work and evidence.
11. Write a limitations report: which sources were evaluated, what fails/remains unverified, and release conditions.

The exercise does not require creating tickets in an external service or modifying a real product. Submissions can be a backlog catalog plus matrices detailed enough for others to execute and review.

### 14.2. Illustrative Self-Evaluation Rubric

| Group | Max points | Signs of passing |
| --- | --- | --- |
| Sources and scope | 20 | Accurate versions, levels, IDs, and applicability rationale |
| Application requirements | 25 | Concretized to target without weakening or altering source meaning |
| Backlog structure | 20 | Appropriate outputs, dependencies, owners, and breakdown |
| Criteria, evidence | 20 | Covers valid, deny, boundaries, and verification scope |
| Reporting and change | 15 | Separates mapping from satisfaction; preserves gaps and history |

Total points do not override mandatory security conditions. A mapping with full IDs that fails to control cross-organization access still has core flaws needing resolution.

### 14.3. Checkpoints Before Handover

- Version, source, target level, and scope are defined.
- Identifiers cross-checked against content of the right release.
- Applicability, execution status, verification, and exceptions tracked separately.
- Every work item has output, owner, dependencies, and criteria.
- Decision documents are not confused with enforcement evidence.
- Many-to-many source–work relationships state clear contributions and scope.
- API, worker, download gateway, data fields, and sessions covered per work slice.
- Evidence includes version, environment, and limits of conclusions.
- Metrics do not obscure unknowns, failures, or exceptions.
- Internal, recovery, and out-of-source operational requirements remain managed with appropriate basis.
- Update processes exist when standards, functions, or architecture change.

A usable mapping takes a team from source requirements to product behavior, execution work, and evaluation evidence. The value of the backlog lies in completing and proving the exact protections needed while making clear where evidence is not yet sufficient to conclude.
