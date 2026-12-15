# Traceability Matrix: Tracing Security Requirements from Risk to Evidence

## 1. Why Do We Need a Traceability Matrix?

A team has written authentication requirements, added authorization middleware, and run a passing test suite. Preparing for release, the approver still needs to know: which risks do these changes address, do they cover every access path, and do test results match the exact version about to deploy?

A **traceability matrix** is a way of organizing links between requirements and related artifacts across the development lifecycle. For security, those artifacts typically include protection objectives, requirement sources, risks, controls, design, implementation tasks, verification criteria, execution results, and residual risk decisions.

The matrix helps answer two groups of questions:

- Forward: which requirements did a risk or obligation lead to, where are they enforced, and by what are they proven?
- Backward: which requirement does a mechanism, check, or piece of evidence serve, and why does that requirement exist?

Crucially, **a link does not by itself prove the relationship is right or sufficient**. A cell naming a test case shows only a reference to a test; you must read criteria, scope, and results to know whether it proves the requirement.

After this lesson, learners can design a lean matrix, keep identifiers and versions stable, evaluate coverage, spot gaps, and use traceability to decide changes or releases. Identifiers, numbers, and thresholds in examples are illustrative data, not universal rules for every system.

## 2. The Matrix Is One View of a Link Network

### 2.1. Artifacts to Distinguish

| Artifact | Role | Illustrative Example |
| --- | --- | --- |
| Protection objective | States security outcome to achieve | Do not disclose reports to another organization |
| Requirement source | Explains basis and authority | Approved internal policy, contract, or business decision |
| Risk, threat scenario | Describes potential harm and impact | Downloading another customer's file using a job ID |
| Control | High-level measure handling risk | Authorization by resource and organization |
| Security requirement | States verifiable mandatory behavior or property | Download endpoint must check permission for report's owning org |
| Design | Indicates where and how enforcement occurs | Download gateway fetches permissions from authoritative source |
| Implementation | Records concrete software, config, or procedure | Changes to API, worker, and object storage policy |
| Verification criteria & method | Defines what must be proven and how | Cross-org tests, config inspection, and design review |
| Results and evidence | Records what was observed in a specific scope | Result of one run on a specific build |
| Handling decision | Records accountability for gaps and residual risk | Block release or scoped, time-bound exception |

Do not force every artifact into one giant wide table. Multiple linked tables, a database, or a requirements tool can be used to generate views tailored to each question.

### 2.2. Relationships Are Often Many-to-Many

One requirement can address multiple risks. One risk can require multiple coordinating requirements. One authorization requirement can be enforced across API, worker, and download endpoint while needing multiple verification checks. Conversely, a single recovery drill can supply evidence for recovery time, integrity, and post-restore access permissions.

```mermaid
flowchart LR
    R1[Wrong-org read risk] --> S1[Authorization requirement]
    R2[Post-revocation download risk] --> S1
    R2 --> S2[Revocation effectiveness requirement]
    S1 --> D1[API and worker]
    S1 --> D2[Content-serving endpoint]
    S2 --> D2
    S1 --> V1[Resource-based tests]
    S2 --> V2[Download path & timing checks]
    V1 --> E[Versioned evidence]
    V2 --> E
```

If a cell holds multiple links, keep each link's role clear. Attaching one test to two requirements does not mean that test fully proves both.

### 2.3. Bidirectional Traceability Must Be Meaningful

From a requirement, you can locate all components obligated to enforce it. From a component, you can locate requirements affected when it changes. From a risk, you can locate existing controls and open gaps.

Bidirectional does not require manual double entry. Tools can derive reverse links from a single data source. What matters is querying true relationships rather than keeping two independent lists that drift out of sync.

## 3. Choosing Granularity Before Building the Table

A row too broad like "system must be secure" cannot be meaningfully verified. A row too tiny like "code line calling permission check function" couples too tightly to implementation and omits the protection goal.

An appropriate unit is usually one requirement with independent meaning and clear acceptance criteria. When a requirement holds multiple independent commitments, split it for separate tracking.

For example, "must log securely, retain long enough, search fast, and alert promptly" should split into requirements for mandatory events, prohibited log data, log read/edit controls, retention period, query latency, and alert latency. Checking event fields does not prove all these commitments.

Scope of each requirement must also be clear: users or workloads, which environments, which resources, which access paths, and which error conditions. When one requirement applies across multiple enforcement points, keep a parent requirement and list mandatory enforcement parts. Do not close the parent just because one part passed.

A minimal matrix should reveal:

1. Which source and scope a requirement has.
2. Which risk or protection goal it addresses.
3. Who implements it, in which component.
4. Which conditions need verifying and by which method.
5. Which evidence remains valid for the version under evaluation.
6. Which gaps remain and who decides handling.

## 4. Designing Data Structure and Identifiers

### 4.1. Keep Identifiers Stable, Manage Versions Separately

Identifiers provide long-term references; versions distinguish content at specific points in time. For instance, `SR-EXP-03` can keep its ID when the team edits revocation limits, while getting a new revision and recording impacts on design, tests, and evidence.

Do not reuse a retired requirement's ID for another requirement. When splitting or superseding requirements, retain lineage relationships like "replaces" or "split into" with rationale. Historical links explain why an older release was approved.

Spreadsheet row numbers or display sequence numbers do not work as unique IDs because sorting and row insertions change them.

### 4.2. A Lean Three-Table Model

| Table | Key Fields | Purpose |
| --- | --- | --- |
| Artifacts | ID, type, version, description, scope, owner, status | Manage core content and lifecycle |
| Links | Source, source version, relation type, target, target version, scope, rationale | Record concrete, inspectable relationships |
| Evidence | Execution ID, verified artifact, version, environment, timestamp, outcome, storage location | Bind conclusions to actual observations |

Tables can appear as multiple sheets or record types in existing tools. The key point is avoiding mixing test case definitions with a single execution result.

For example, `TC-REV-02` is a test case; `RUN-117` is one execution of it. A test case can be updated, run repeatedly, and yield different outcomes across builds.

### 4.3. Naming Relationship Types

Useful relationships include:

- Requirement source **provides basis for** security requirement.
- Requirement **addresses** risk or **specifies** protection objective.
- Design or component **enforces** requirement.
- Test case or assessment method **verifies** a requirement criterion.
- Execution result **provides evidence for** criterion within executed scope.
- Exception **applies to** gap in a requirement within defined scope.
- New requirement **supersedes** or **splits from** old requirement.

A generic "relates to" link aids navigation, but cannot compute coverage or prove requirement fulfillment.

## 5. Building the Matrix Step by Step

### Step 1: Lock Assessment Scope

Identify system, feature, release, environment, and applicable requirement set. Record freeze timestamp or version. If requirements change during assessment, know which rows were added, edited, dropped, or await decision.

Clearly separate active requirement sets from proposed lists. An unapproved idea should not silently become mandatory; an applicable requirement must not be dropped from the denominator to improve reports.

### Step 2: Link Sources and Risks

For each requirement, record sources specific enough to retrieve exact content and applicable version. Do not write merely "per compliance." If sourced from external obligations, a responsible person must confirm applicability and scope; the matrix stores that outcome rather than deciding obligations itself.

For risks, link to scenarios with clear assets, actors, behaviors, and impacts. "Loss of information security" is too broad to evaluate what portion a requirement addressed.

### Step 3: Link Design and Implementation Parts

Point out components, trust boundaries, and where decisions are enforced. In a flow with API, queue, worker, and file store, know which point checks identity, which checks resource permissions, and which serves content directly.

A closed ticket shows only that work was marked finished in a ticketing workflow. Concluding implementation meets the requirement requires inspecting relevant design, code, or configs alongside proper verification results.

### Step 4: Link Criteria and Verification Methods

Each commitment in a requirement needs corresponding criteria coverage. Methods may include behavioral tests, design reviews, config checks, operational observation, record reviews, or drills.

For example, excluding secrets from logs needs checks on both event data and related failure paths. Recovering within target time needs real drills with timing marks and business scope; a unit test does not replace that evidence.

### Step 5: Attach Results to Actual Versions

Record build ID, relevant config set, environment, test dataset, criterion version, and execution time. Know which paths ran, which did not, and whether any were skipped or blocked.

Success in one environment provides evidence for another only after proper equivalence evaluation. Differences in storage policy, permission sources, or cache configs can alter conclusions.

### Step 6: Record Conclusions and Open Work

A responsible person evaluates fulfillment across the entire requirement scope, not merely reading green status on a single run. If evidence is insufficient, keep status as unverified or partial. If failures occur, log failed portions, impacts, and remediation items.

Release decisions then examine gaps and risk acceptance authority. The matrix supplies input; it does not replace accountable decision-makers.

## 6. Running Example: Student Report Export

### 6.1. Context and Requirement Set

Suppose a multi-organization platform. Admins create export jobs; a worker reads data and creates files; users download via a content-serving endpoint. The system has an identity service, permission source, file store, audit channel, and backups.

Risks used in the example:

- `R-01`: compromised account used to export sensitive data.
- `R-02`: user of org A reads report belonging to B.
- `R-03`: old download paths remain active after permission revocation.
- `R-04`: data exposed via temp files, copies, or out-of-scope storage access.
- `R-05`: cannot attribute export, processing, and download actions to the right subject.
- `R-06`: data loss or prolonged outage due to inability to recover safely.

The team locks six illustrative requirements for the release under review:

| ID | Summary | Points to Measure or Verify |
| --- | --- | --- |
| SR-01 v2 | Creating sensitive reports requires valid MFA evidence completed at most 10 min before request | Check at API; reject missing, expired, or invalid evidence |
| SR-02 v3 | API, worker, and download point must check permissions for the resource's owning org | Valid paths, wrong org, missing permission, and mismatched job info |
| SR-03 v1 | Revocation takes effect for new download requests across all content paths within at most 60 sec | Measured from successful write at permission source to effect at content endpoint |
| SR-04 v2 | Output files, temp files, and in-scope copies must meet locked data protection policy | Cover access, encryption, and decryption rights per referenced policy |
| SR-05 v1 | Create, process, and content-serving decisions must leave trails with actor & org, free of secrets | Cover mandatory event types and behavior when audit channel fails |
| SR-06 v2 | Critical business recovers safely within at most 2 hours, data no older than 15 min pre-outage | Drill scope, start mark, data point, keys, and post-recovery permissions |

This is a summary table. Full content of each requirement must define scope, failure conditions, and detailed criteria. Values of 10 min, 60 sec, 2 hours, and 15 min are assumptions chosen for this lesson.

### 6.2. View from Requirement to Design and Verification

| Requirement | Risk | Enforcing Design Part | Planned Verification Method | Owner |
| --- | --- | --- | --- | --- |
| SR-01 v2 | R-01 | D-ID-01: verify evidence at API | TC-ID-01, TC-ID-02, and integration config checks | Identity & API teams |
| SR-02 v3 | R-02 | D-AZ-02: org binding at API, worker, download | TC-AZ suite and review of content-serving paths | Application team |
| SR-03 v1 | R-03 | D-REV-03: permission source, cache, and download mechanism | TC-REV suite, latency bound evaluation | App & platform teams |
| SR-04 v2 | R-04 | D-DATA-04: primary store, temp files, copies, key permissions | Config checks, permissions, and file-write paths | Data & platform teams |
| SR-05 v1 | R-05 | D-AUD-05: correlated events and audit failure path | TC-AUD suite and event data checks | App & operations teams |
| SR-06 v2 | R-06 | D-DR-06: data, keys, identities, recovery config | DR-01: drill and post-recovery business checks | Ops & business owner |

This table links design and planned methods for all six requirements. It does not yet show which requirements are met. A separate evidence view is required.

### 6.3. Result View for a Release

Suppose the team evaluates build `build-42`, with config set `cfg-9`. Conclusions below apply strictly to the scope and versions stored with the evidence.

| Requirement | Illustrative Evidence | Current Conclusion | Open Work |
| --- | --- | --- | --- |
| SR-01 v2 | E-101: API handles valid, missing, expired, invalid evidence; configs reconciled | Verified within scope | Monitor identity integration changes |
| SR-02 v3 | E-102: API, worker, download tests and access-path review pass | Verified within scope | Reopen if content-serving paths are added |
| SR-03 v1 | E-103: app download path passes; direct download path still serves past limit | Failing | Fix direct download path and re-verify |
| SR-04 v2 | No execution results yet for planned assessment method | Implemented, unverified | Collect configs and test temp-file, copy permissions |
| SR-05 v1 | E-105: normal-path events pass; audit channel failure untested | Partially verified | Verify failure behavior and ensure no audited ops dropped |
| SR-06 v2 | E-106: drill took 83 min, recovery point 11 min pre-outage; key and permission checks passed | Verified within scope | Maintain drill schedule and reopen on architecture change |

For SR-06, the 83-minute measurement start point must match the specified start mark. If the mark was when recovery execution was declared, do not report that figure as total outage time including detection and decision-making. Evidence also covers only the drilled loss scenario.

SR-03 illustrates a common pitfall: primary component tests pass while the requirement applies to all content-serving paths. Overall requirement conclusion must be failing if any in-scope path breaches the limit.

## 7. Evidence Needs Context and Re-Inspectability

### 7.1. Separating Test Definitions from Executions

| Evidence Field | Example | Why Needed |
| --- | --- | --- |
| Evidence ID | E-103 | Stable reference from matrix |
| Requirement & version | SR-03 v1 | Know which commitment is under evaluation |
| Criteria & method version | TC-REV-02 v2, D-REV-03 assessment | Avoid relying on outdated check results |
| Build, config | build-42, cfg-9 | Bind results to deployment state |
| Environment & data | Assessment env, two synthetic orgs, in-scope download paths | Understand test conditions and limits |
| Timestamps & marks | T0 at permission source, request arrival at each endpoint | Accurately evaluate revocation limits |
| Outcome & scope | Path A passes, path B fails | Prevent hiding failures in aggregated scores |
| Storage location & assessor | Reference to access-controlled report | Enables review and conclusion accountability |

Do not save merely a screenshot saying "PASS" or a URL pointing to "latest run." Reference specific runs and retain reports long enough per purpose, policy, and confirmed applicable requirements.

### 7.2. Evidence Validity Does Not Depend Solely on Age

Fresh evidence can still be invalid if testing the wrong version or omitting an access path. Older evidence can remain usable within a narrow scope if related components and assumptions have not changed, backed by clear impact assessment.

Changes requiring evidence review include: editing requirement text, changing policies, adding APIs, changing permission sources, altering cache TTLs, swapping file stores, changing audit configs, or altering recovery mechanisms. Do not assume every change forces re-running every test, but assess affected parts.

A status like "needs re-verification" should retain historical evidence alongside why it no longer suffices for current decisions. Do not delete old results and erase assessment history.

### 7.3. Protecting the Matrix and Evidence Store Themselves

Matrices can reveal system boundaries, gaps, and abuse paths. Evidence stores can hold internal IDs or sensitive test data. Control who can read, edit, approve, and delete, while keeping proper change history.

Do not paste passwords, tokens, keys, or customer data into cells for convenience. Matrices should point to sanitized evidence with proper access controls. An approver lacking access to view evidence is a verification blocker to resolve, not grounds to treat a URL as sufficient proof.

## 8. Measuring Coverage Without Confusing It for Security Level

### 8.1. Clearly Defining the Denominator

A meaningful metric records scope, version, and numerator qualification rules. Example:

```text
Verification method coverage
  = Number of applicable requirements with suitable verification methods and criteria
    / Total applicable requirements in locked set

Fully verified requirement rate
  = Number of requirements with valid evidence for all mandatory criteria
    / Total applicable requirements in locked set
```

Having a named method does not guarantee a suitable method. Numerator criteria must include assessing that the method covers the requirement's commitments.

In the six-requirement example, if all six have suitable criteria and methods, method coverage is `6/6`. If all six link to design, design link coverage is `6/6`. Yet only SR-01, SR-02, and SR-06 are fully verified, so verified rate is `3/6 = 50%`.

Five requirements have at least one execution result, while SR-04 has none. That `5/6` figure reflects only presence of results, including failures and partial passes. Never label it compliance rate or pass rate.

### 8.2. Do Not Let Aggregate Ratios Mask Critical Requirements

One failing authorization requirement can block release even when many minor requirements are complete. Release rules must weigh criticality, mandatory obligations, and specific gaps; do not set a bare overall percentage threshold.

Do not divide passing tests by executed tests and call that requirement coverage. One requirement could have dozens of similar checks while missing one crucial access path. Skipped, blocked, and unbuilt tests also vanish from that ratio if the denominator counts only executed tests.

### 8.3. Handling Non-Applicability and Exceptions Transparently

Requirements leave the applicable set only with rationale, scope, and process approval. "Not built yet," "no tool," or "tests not run" are not reasons for non-applicability.

An approved exception does not turn an unmet requirement into verified. Display separately: applicable, non-applicable, unmet with exception, and passing with evidence. When scope or exception terms change, re-examine status.

If weighted reporting is used, publish calculation rules and interpretation limits. Weights aid management; they do not transform into attack probability or percentage of risk eliminated.

## 9. Using Traceability for Change Impact Analysis

Suppose the team changes design to issue direct download URLs instead of routing through the application gateway. From D-REV-03 and D-AZ-02, the matrix shows SR-02, SR-03, wrong-org read and post-revocation download scenarios, and related checks must be reviewed. Audit mechanisms for SR-05 may also be affected because content delivery moved to another component.

An update workflow can include:

1. Record the change, reason, and version of the modified artifact.
2. Follow links to find dependent requirements, risks, designs, and evidence.
3. Assess what remains valid, what needs editing, or what needs re-verification.
4. Update criteria and test scope if execution paths changed.
5. Collect new evidence and record decisions for remaining gaps.
6. Re-lock the requirement and evidence set for the release.

Do not weaken a requirement merely to match a chosen design without reassessing impact and securing proper authority. Also avoid copying the whole matrix into a new file on every change if your tool preserves history and versioned snapshots.

When splitting requirements, watch historical data. If SR-05 splits into event-field requirements and audit-failure behavior, prior evidence covering only fields must not automatically mark both new requirements passing.

## 10. Role of the Matrix in Release Decisions

### 10.1. Creating an Inspectable Assessment Snapshot

Before release, know the exact applicable requirement set, build, config, results, and active decisions. A live matrix showing only latest values without preserving state at approval time struggles to explain past decisions.

An assessment snapshot should display:

- Whether critical requirements and confirmed obligations have suitable evidence.
- Failing, unexecuted, blocked, and partially verified results.
- Uncovered or inconclusive scope.
- Exceptions, temporary measures, expirations, and approvers.
- Shared dependencies and control-inheritance conditions.
- Who holds accountability for the release decision and residual risk.

### 10.2. Applying to the Example

In the example, SR-03 fails because direct download paths still leak data past the limit. If release rules treat this requirement as mandatory, the team must fix it or alter release scope to remove the violating path, then re-verify.

If process permits considering an exception, the record must specify organization, data, download paths, duration, temporary controls, impact, and authorized approver. Exceptions do not automatically waive external obligations confirmed as mandatory.

Unverified SR-04 and partially verified SR-05 must also remain visible. Never declare a release safe just because SR-01, SR-02, and SR-06 passed or every requirement has an implementation ticket.

### 10.3. Keeping Implementation Status Separate from Verification Conclusions

Track two separate axes:

| Axis | Illustrative States |
| --- | --- |
| Implementation | Not started, in progress, implemented, superseded |
| Verification | Unassessed, partial pass, fail, pass within scope, needs re-verification |

Applicability and exceptions should be separate attributes. This prevents a single "Done" column from simultaneously meaning code merged, tests passed, and risk accepted.

## 11. Maintaining the Matrix in Daily Work

Matrices go stale if updated only before audits. Tie updates to existing lifecycle checkpoints: proposing requirements, design reviews, implementation changes, verification, and release approvals.

| Role | Accountability to Clarify |
| --- | --- |
| Requirement owner | Content, scope, source, version, and acceptance criteria |
| Security or risk team | Links to scenarios, protection goals, and gaps |
| Design, development teams | Enforcing parts and change impacts |
| Verifier | Methods, results, context, and evidence limits |
| Operations, platform | Shared controls, configs, and relevant drills |
| Authorized decision-maker | Approvals in scope, exceptions, and residual risk |

### 11.1. Checks Suitable for Automation

Useful structural checks include unique IDs, links not pointing to nonexistent objects, valid versions, active requirements having owners, evidence citing builds, and statuses using no undefined values.

Automation can flag requirements lacking sources, critical risks lacking handling directions, criteria lacking verification methods, requirements modified while evidence still points to old versions, or expired exceptions.

Automation cannot conclude from link presence alone that design is sound, testing is deep enough, or risk is resolved. Those judgments require understanding content and human accountability.

### 11.2. Do Not Maintain Two Manual Sources of Truth

If requirements live in one tool and test results in another, pick a system of record per artifact type and use IDs, references, or controlled sync. Spreadsheet exports can support reporting, but stamp timestamp and scope so they aren't mistaken for live data.

Lacking specialized tools, a versioned spreadsheet with entry rules can still serve small scales. Prioritize link quality, ownership, and evidence over tool complexity.

## 12. Common Mistakes and Fixes

| Symptom | Problem | Fix |
| --- | --- | --- |
| One "Security" row links every test | Unclear which specific requirement is proven | Split into requirements with clear scope and criteria |
| Only requirements and tickets | Missing sources, risks, and fulfillment evidence | Add relations needed for decision questions |
| Marking pass because test cases exist | Confuses plans with execution results | Bind runs, versions, and scoped conclusions |
| Linking to "latest result" | Past conclusions shift when new runs arrive | Keep references to specific executions |
| API check passed so close full-flow requirement | Misses worker, direct download, or admin flows | List all mandatory enforcement points and matching evidence |
| Requirement edited yet evidence stays green | No version impact review | Flag for review and verify affected parts |
| Failed changed to non-applicable | Distorts requirement set and reporting denominator | Separate applicability from fulfillment, keep approval basis |
| Exceptions counted as passing | Masks gaps and expirations | Report exceptions and residual risk separately |
| Every cell populated so called complete | Links may carry wrong meaning or narrow scope | Evaluate content, relation types, and evidence limits |
| Copying secrets into matrix | Creates another exposure point for sensitive info | Use authorized references and sanitized data |

## 13. Self-Practice Exercise

A system allows temporary administrative privilege grants. Grants require peer approval, auto-expire, and must be audited. The team wants to switch from per-request permission checks to caching permissions on application nodes. After an incident, the system can restore config from backups.

Perform the following:

1. Write at least four separate requirements covering approval, permission scope, expiry or revocation, audit, and post-recovery safety conditions.
2. Identify risks and decision sources per requirement; record unverified assumptions.
3. Build a view from requirements to design and verification methods.
4. Build a result table where one requirement passes, one partially passes, and one lacks evidence; explicitly list open items.
5. Give an example of evidence becoming insufficient after the cache change even though prior tests passed.
6. Calculate method coverage and fully verified rate separately, stating the denominator.
7. Analyze links to watch when changing permission duration or restoring old backups.
8. Write a release decision grounded in the gaps rather than just aggregate ratios.

Work should retain bidirectional traceability and never substitute "implemented" for "verified." Every time value needs measurement marks, scope, and selection rationale—not just a bare number in a cell.

## 14. Checkpoints When Handing Over a Matrix

A matrix can support assessment when:

- Applicable requirement set, versions, and release scope are defined.
- IDs are stable; superseded, split, and retired requirements keep history.
- Each requirement has sources, scope, owner, and proper acceptance criteria.
- Links to risk, design, implementation, and verification carry clear relation types.
- Mandatory enforcement points across the entire flow are covered, including dependencies and side paths.
- Results bind to specific runs, builds, configs, and requirement versions.
- Failures, missing evidence, partial verifications, and evidence needing review are visible.
- Metrics define numerators, denominators, and interpretation limits.
- Exceptions, non-applicability, and residual risks have rationale, authority, and review conditions.
- Updaters, change history, and protections for the matrix and evidence store exist.

The value of a traceability matrix lies in explaining a decision: why a requirement exists, where it is enforced, what has been proven, and what remains uncertain. A table full of links helps only when those links carry accurate meaning, versions, and sufficient scope for the decision at hand.
