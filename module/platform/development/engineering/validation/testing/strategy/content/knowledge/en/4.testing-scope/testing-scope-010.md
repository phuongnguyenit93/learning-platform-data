# Reviewing Gaps or Overlaps Across Responsible Teams

When a product is developed by multiple teams, each team usually understands its own work well yet may not see the entire end-to-end flow. One team may assume another team is testing an integration; the other team may consider that part out of scope. Conversely, two teams may maintain nearly identical test suites whose results still fail to catch defects at the boundary between two components.

Therefore, cross-team scope review is essential to uncover **what no one owns testing for, what is being tested repeatedly without adding value, and which communication points need clear coordination**. The goal is to ensure critical risks have an owner and adequate evidence while retaining intentional testing overlaps.

## 1. Gaps and Overlaps in Testing Scope

### 1.1. Testing Gaps

A gap appears when an important requirement, risk, component, business flow, or condition is not covered by appropriate testing activities. A gap also exists when a team runs tests yet no one is responsible for evaluating results or resolving failures.

Common symptoms include:

- A feature or business rule is absent from every team's scope.
- Two teams both assume the other team tests an API, event, or data handoff step.
- Testing covers only happy paths, omitting timeouts, invalid data, access permissions, or duplicate actions.
- A quality attribute such as performance, security, resilience, or accessibility lacks a testing plan.
- Environments, test data, or dependent services have no owner for preparation and verification.
- No owner is accountable when integration tests fail.
- A change is tested at the component level without assessing its impact on user flows or operations.

A gap is not merely missing test cases. It can be a missing test basis, missing oracle, missing data, missing environment, missing decision-maker, or missing evidence needed to draw conclusions.

### 1.2. Testing Overlaps

Overlap occurs when multiple teams execute activities with nearly identical content and goals without a clear reason. For example, two teams maintain the same end-to-end scenario, use the same dataset, and assert the same condition without sharing results or maintenance responsibility.

Overlap is not always bad. Testing the same behavior across multiple layers or perspectives can increase confidence. What needs addressing is repetition that adds no coverage, independence, diagnostic power, or useful evidence.

| Symptom | Is it a problem? | How to evaluate |
|---|---|---|
| Two teams verify an API contract, one on the provider side and one on the consumer side | Usually no | Two independent perspectives catch different mismatches; align the contract and share results. |
| Unit, integration, and end-to-end tests verify the same critical rule | Usually no | Each layer catches different defect types; keep the goal and value of each layer clear. |
| Two teams maintain the exact same end-to-end scenario, data, and oracle | Potentially a problem | Determine whether an independent goal exists or if it merely inflates maintenance cost. |
| Two teams use different expected results for the same rule | Yes | This is an oracle conflict; an authorized owner must establish alignment. |
| Multiple teams run load tests on the same environment without coordination | Potentially a problem | Activities can skew results or contend for resources. |
| One team tests functionality while another tests security on the same flow | Usually no | Scopes differ even if the target object overlaps. |

### 1.3. Intentional Overlap vs. Wasteful Duplication

Evaluate overlaps by objective, method, data, degree of independence, and how results are used.

Intentional overlap can serve:

- **Defense in depth:** testing the same rule at unit, integration, and end-to-end layers to catch bugs across different boundaries.
- **Independent verification:** an independent team re-evaluating high-risk outcomes.
- **Provider and consumer perspectives:** both parties verifying communication contract compliance.
- **Environment or platform differences:** testing the same feature across different configurations or devices.
- **Resilience:** re-verifying behavior after recovery, region failover, or new deployments.

Wasteful duplication typically shows signs such as identical conditions and oracles, identical execution methods, no requirement for independence, nobody using separate outputs, and updating one test case forcing multiple teams to update identical copies.

## 2. Units to Review Across Teams

Do not compare test case lists merely by name. Two differently named test cases may test the exact same condition; two similarly named cases may test completely different risks.

Map scope across these dimensions:

| Review dimension | Question to answer | Example |
|---|---|---|
| Requirements and rules | Which rules or acceptance criteria require verification? | Total calculation, order cancellation permissions |
| Business flows | Which steps form the user journey? | Order creation, payment, shipping, refunds |
| Components and services | Which components are tested and by which team? | Order Service, Payment Service |
| Integration interfaces | Who verifies contracts and behavior at boundaries? | REST APIs, events, webhooks, message queues |
| Data | Who verifies schemas, mapping, integrity, and boundary data? | Order tables, transaction IDs |
| Quality attributes | Who verifies performance, security, reliability, and usability? | Concurrent load, authorization, recovery |
| Conditions and states | Which normal, error, boundary, and state-transition cases are covered? | Timeouts, duplicate callbacks, expired sessions |
| Environments and configs | Who prepares and verifies configs, feature flags, and mock services? | Payment sandbox, regional configs |
| Evidence and decisions | Who evaluates results, triages bugs, and accepts residual risks? | Test reports, release approvals |

The most useful review unit is usually **a risk or condition to verify**, tied to requirements and test objects. From there, determine which test cases satisfy the condition, at which level they run, and which team is responsible.

## 3. Preparing Each Team's Scope Map

Before the review session, each team should provide a scope description using a shared structure. At minimum, include:

- The team's goals and responsibility boundaries.
- Owned requirements, business flows, services, APIs, data, and configurations.
- Critical risks and quality attributes to verify.
- Active test levels: unit, component, contract, integration, system, end-to-end, or acceptance.
- Test conditions including happy paths, errors, boundaries, access permissions, and edge states.
- Test suites, automated tests, exploratory testing, and generated evidence.
- Sources for validating expected outcomes (oracles) and versions in use.
- Environments, data, tools, and dependent services.
- Executors, ultimately accountable owners, and collaborating teams.
- Out-of-scope items with exclusion rationale and handoff teams if applicable.

Teams must use shared identifiers for requirements, APIs, events, services, and business flows. If each team uses its own naming, comparison struggles to spot when two records refer to the same object.

There is no need to collect every single test case upfront. Start with lists of requirements, risks, objects, and responsibilities, then drill into concrete cases in high-risk or high-overlap areas.

## 4. Building a Responsibility and Coverage Matrix

A matrix makes gaps and intersections across teams visible. Rows can be requirements, risks, flows, or interfaces; columns represent responsible teams. Inside each cell, record the specific role and activity rather than a simple yes/no check.

Example notation:

- **A — Accountable:** team or role ultimately accountable for ensuring the scope is tested and concluded.
- **R — Responsible:** team directly designing or executing the testing activity.
- **S — Supporting:** team supporting environments, data, expertise, or dependent services.
- **I — Informed:** team needing updates on results or changes.
- **—:** no responsibility or activity assigned yet.

Illustrative example:

| Risk or condition | Orders Team | Payments Team | Platform Team | Operations Team |
|---|---|---|---|---|
| Create valid order and save initial state | A/R: order testing | I | S: environment | I |
| Payment transaction creation API | S: check order data | A/R: API and transaction rule tests | S: sandbox | I |
| Duplicate payment callback arrives | A/R: idempotent order state transition | R: callback handling and transaction locking | S: message broker | I |
| Provider disconnect or timeout | R: verify order status | A/R: timeout handling and reconciliation | S: network fault simulation | S: monitoring |
| Service recovery and alerting | S: verify business flow post-recovery | S: verify transactions post-recovery | R: platform recovery | A/R: runbooks and alerts |

This matrix is an example only. In practice, assign one ultimately accountable role for each key outcome or risk. For cross-team interfaces, multiple teams may execute tests, yet a single coordinator and clear evidence deliverables from each party must be established.

A row containing only dashes signals a gap needing investigation. A row with multiple `A`s without clear decision-making may indicate conflicting accountability. Where multiple `R`s exist, check whether activities have complementary objectives or are mere duplicates.

## 5. How to Detect Gaps

Gaps can be detected by reviewing the matrix against targeted questions:

### 5.1. Reviewing by Requirements and Risks

For each critical requirement, check whether these exist:

- Conditions or scenarios to verify.
- A valid source for validating expected outcomes (oracle).
- A team responsible for execution and evaluation.
- Necessary data, environments, and dependencies.
- Sufficient evidence to draw conclusions.

If any element is missing, document the exact gap type. For example, a requirement with test cases but no oracle cannot yet conclude pass or fail.

### 5.2. Reviewing Boundaries Between Teams

Hard-to-spot bugs often reside where data or state transfers from one team to another. Examine:

- Who generates data and who confirms receipt?
- Who owns the API or event contract?
- Who tests timeouts, retries, message ordering, and duplicate handling?
- Who checks state when one side succeeds while the other fails?
- Who validates rollback, compensation, or reconciliation?
- Who investigates bugs when logs and traces span multiple systems?

A component may be well-tested internally yet still fail during integration. Therefore, boundary testing and failure coordination agreements are mandatory.

### 5.3. Reviewing Commonly Forgotten Conditions

Cross-check scope against these scenario categories:

- Null values, missing fields, wrong types, and out-of-domain data.
- Minimum, maximum, threshold-adjacent, and rounding cases.
- Unauthorized users, special roles, and expired sessions.
- Timeouts, disconnections, retries, duplicate callbacks, or duplicate messages.
- Concurrency, update races, and varying event orders.
- Legacy data, inconsistent data, and migrations.
- High load, resource exhaustion, interruptions, and recovery.
- Configuration differences across environments, regions, or versions.
- Logs, audits, alerts, and post-incident operational procedures.

Not every scenario applies to every product. Teams must record rationale for prioritization or exclusion based on risk.

## 6. How to Detect and Resolve Overlaps

To determine whether two activities truly duplicate each other, compare at least six factors:

1. Objective or risk being verified.
2. Input conditions and initial state.
3. Expected outcome and oracle source.
4. Test level, method, and execution environment.
5. Generated evidence and consumers of results.
6. Degree of independence and ability to catch distinct defects.

Two test cases sharing a name or touching the same API do not automatically constitute waste. They may test different permissions, datasets, or two opposite sides of a contract.

When unnecessary duplication is confirmed, choose one of these actions:

- **Consolidate:** maintain one test case and share results across relevant teams.
- **Separate by objective:** keep distinct-value cases while clarifying objectives, conditions, and owners.
- **Shift test level:** move detailed checks down to unit or API layers; retain a few representative end-to-end flows to verify integration.
- **Share common components:** reuse fixtures, data, libraries, or setup steps while preserving necessary distinct assertions.
- **Retire duplicates:** once verified that another activity supplies identical evidence and independent verification is unneeded.

Before dropping a test, verify it does not guard a distinct risk, platform, or independent control requirement. Document rationale and approvers for scope changes.

## 7. Cross-Team Review Workshop Process

A review cycle can follow these steps:

### Step 1: Lock Boundaries and Objectives

Identify the product, flow, version, or change to review. Align on participating teams and granularity level. Start with critical risks—there is no need to bring every product test case into one meeting.

### Step 2: Gather Scope Maps

Each team prepares its list of requirements, objects, risks, testing activities, oracles, evidence, owners, and exclusions. Use shared identifiers and specify versions.

### Step 3: Merge Maps

Align rows across requirements, flows, interfaces, data, and risks. Flag:

- Items lacking a team or testing activity.
- Items with multiple owners where decision-making is unclear.
- Similar activities with unclear incremental value.
- Boundaries lacking integration or contract tests.
- Discrepancies in oracles, data, or environments.

### Step 4: Classify and Assess Impact

Distinguish true gaps, intentional overlaps, wasteful duplication, and scope discrepancies. Estimate impact if missed, likelihood, detection difficulty, and post-release remediation cost.

### Step 5: Agree on Ownership and Plans

Assign the ultimately accountable team, executing team, supporting teams, and stakeholders to inform. For cross-team interfaces, align on contracts, data, environments, bug reproduction methods, and triage contacts.

### Step 6: Record Action Items

Each issue needs a description, priority, owner, deadline, expected outcome, and link to requirements or test cases. If retaining an overlap, document the rationale.

### Step 7: Verify After Adjustments

After updating scope, execute or inspect relevant evidence. Confirm gaps are covered, unnecessary duplicates are addressed, and teams still receive needed information.

## 8. Prioritizing Resolution by Risk

Not every gap or overlap requires immediate action. Prioritize based on impact and cost.

| Priority | Indicators | Suggested action |
|---|---|---|
| Very high | No owner for a risk that could cause data loss, erroneous transactions, data leaks, compliance violations, or major outages | Assign owner and verification activity prior to the relevant release milestone |
| High | Missing tests at critical service boundaries, missing error handling, or teams using conflicting oracles | Organize cross-team coordination, lock contracts and evidence |
| Medium | Significant duplication slowing pipelines or raising maintenance costs while risk remains controlled | Plan consolidation or separation by objective |
| Low | Minor, explainable overlap without meaningful impact on time or reliability | Document rationale, revisit in next review cycle |

A straightforward ranking method evaluates likelihood and impact, then adds detection difficulty, blast radius, and remediation cost. Do not let a single score replace expert discussion; security, safety, or compliance risks may carry mandatory criteria.

## 9. Example: Cross-Team Scope Review in an Ordering Flow

Suppose an e-commerce platform has four teams: Orders, Payments, Platform, and Operations. The main flow covers creating an order, creating a transaction, receiving callbacks, updating order status, and sending notifications.

### 9.1. Identifying Gaps

During the review, the Orders team states they check order status upon receiving a successful callback. The Payments team states they check transaction submission and provider responses. However, neither team verifies the case where a callback arrives twice after a network interruption.

This is a boundary gap:

- The Payments team needs to test callback verification, transaction IDs, and duplicate-processing prevention.
- The Orders team needs to test idempotent order state transitions.
- Both teams need an integration test confirming the same callback does not create two records or send duplicate notifications.
- The Platform team supports simulating message redelivery and inspecting queues.
- The Operations team verifies logs, alerts, and investigation capability when states go out of sync.

The teams must assign an accountable lead for the end-to-end flow and specify evidence deliverables from each team.

### 9.2. Identifying Overlaps

Both the Orders and Payments teams maintain an end-to-end suite from order creation through successful payment display. Both suites use the same environment, same data, and assert the same final state.

After comparison, the teams decide:

- The Orders team maintains unit tests for order rules and state transitions.
- The Payments team maintains API, callback, timeout, and idempotency tests.
- Both teams co-own boundary contract and integration tests, with a designated coordinator.
- The shared pipeline maintains a few representative end-to-end flows to verify user journeys.
- Fully duplicated end-to-end suites are consolidated; results remain shared across both teams.

Consolidation cuts runtime and maintenance effort while keeping evidence at necessary layers. If one team requires independent testing for control compliance, that portion must be explicitly documented and maintained separately.

### 9.3. Review Findings Record

| Finding | Classification | Owner | Action | Completion evidence |
|---|---|---|---|---|
| Duplicate callbacks untested end to end | Gap | Orders–Payments integration lead | Add duplicate callback and order state test | Resent callback creates no duplicate transactions or notifications |
| Two E2E suites verify the exact same happy path | Wasteful duplication | Shared pipeline owner | Consolidate into one representative flow and share results | One flow runs in pipeline; both teams access reports |
| Unaligned authoritative source for payment statuses | Oracle conflict | Payments domain owner | Lock state model and callback contract | Approved state doc and version-linked test cases |

## 10. Maintaining Scope After Every Change

The scope matrix must not be built once and forgotten. Review it whenever:

- Services, APIs, events, or providers are added or removed.
- Team ownership or organizational boundaries shift.
- Major changes occur in architecture, data, business flows, or configurations.
- Platforms, deployment regions, or user types are added.
- Incidents happen at boundaries between teams.
- Test suites are merged, moved across tiers, or deprecated.
- Policies, oracles, or release criteria change.

Tie scope reviews to change management and release milestones. When a team hands off a component, hand off contracts, assumptions, test data, environments, known defects, existing evidence, and contacts as well.

## 11. Measuring Review Effectiveness

Metrics should surface risks and improve coordination:

- Number of critical risks lacking an owner or evidence.
- Number of cross-team interfaces lacking suitable contract or integration tests.
- Number of conflicts over expected results, authoritative data, or accountability.
- Number of duplicate activities classified, consolidated, or retained with rationale.
- Time to resolve a gap from discovery to assigned owner and evidence.
- Number of post-release defects originating from cross-team boundaries or assumptions.
- Stability and runtime of shared test suites.

Never treat low test case count or low duplication rate as standalone goals. Intentional overlap increases confidence; conversely, a seemingly complete matrix can still miss risks if activities only verify the same happy path.

## 12. Common Mistakes

- **Comparing test case names only:** easily misses two cases testing the same goal under different names, or mistakenly cuts cases with distinct goals. Compare conditions, oracles, methods, and evidence.
- **Assuming intersecting areas automatically have owners:** teams naturally focus on their own boundaries. Assign coordinators and tests for each critical interface.
- **Deleting all overlapping tests:** can strip away independent verification or defense in depth. Understand each activity's value before consolidating.
- **Counting only teams or test counts:** volume does not indicate whether risks are covered. Review by requirements, conditions, and evidence.
- **Failing to align oracles:** two teams can run tests and reach conflicting conclusions. Define authoritative sources and versions.
- **Omitting out-of-scope records:** excluded items are easily assumed to be tested by another team. Record rationale and risk acceptors.
- **Not updating after changes:** matrices quickly go stale when architecture, teams, or dependencies shift. Tie updates to change processes.
- **Not tracking post-review action items:** issues discussed without owners, deadlines, and completion evidence persist unresolved.

## 13. Scope Review Record Template

Use the following template for each finding:

| Field | Content |
|---|---|
| Finding ID | Unique identifier |
| Requirement, risk, or interface | Area needing coverage |
| Involved teams | Executing, supporting, and informed teams |
| Current state description | Existing test activities and evidence |
| Classification | Gap, wasteful duplication, intentional overlap, ownership conflict, or oracle conflict |
| Impact and priority | Consequences if missed or continued |
| Final owner | Role accountable for conclusion |
| Action | Add, consolidate, split, shift level, or retain |
| Deadline | Target completion milestone |
| Closing evidence | Test results, contracts, reports, or approvals |
| Status | New, in progress, pending verification, or completed |

## 14. Overall Review Workflow

~~~mermaid
flowchart TD
    A["Collect each team's scope and risks"]
    B["Standardize IDs for requirements, flows, services, and interfaces"]
    C["Merge responsibility and evidence matrix"]
    D{"Gaps or overlaps?"}
    E["Identify gaps<br/>Missing owner or evidence"]
    F["Evaluate overlaps<br/>Added value or pure duplication?"]
    G["Align owners, oracles, and activities"]
    H["Record actions, deadlines, and closing evidence"]
    I["Verify scope after adjustments"]
    J["Update matrix on changes"]
    A --> B --> C --> D
    D -->|Yes| E
    D -->|Yes| F
    D -->|No| J
    E --> G
    F --> G
    G --> H --> I --> J
    J -. "New changes or incidents" .-> A
~~~

A high-quality review must yield concrete decisions: which risks need testing, which team is accountable, which intersections require coordination, which duplicates are retained or consolidated, and what evidence confirms completion. When these decisions are documented and kept up to date alongside product changes, teams coordinate across clearer boundaries and reduce the chance of quality slipping through the cracks between workstreams.
