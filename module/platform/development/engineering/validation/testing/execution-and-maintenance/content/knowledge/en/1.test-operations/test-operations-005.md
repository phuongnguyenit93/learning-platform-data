# Inputs Needed from Requirements, Test Plans, and Test Design

A test cycle can only start reliably when the operator clearly understands the product to verify, the committed scope, and how each result will be evaluated. This information typically resides in three sources: requirements documents, the test plan, and the test design. Each source answers a different set of questions; all three must be ingested and cross-checked before configuring the run.

In test operations, well-ingested inputs help prepare the right environment, data, and configuration; execute the right scope; collect traceable evidence; and analyze failures and manage defects against agreed criteria. Missing a key input can leave a test case technically executable yet lacking sufficient basis to draw a conclusion.

## 1. Role of the Three Input Sources

| Source | Question to Answer | Key Information to Receive |
|---|---|---|
| Requirements | What must the product do and what conditions count as correct? | Business rules, acceptance criteria, constraints, expected quality, criticality, and requirement version. |
| Test plan | Which parts will the test cycle verify, how, and under what conditions? | Scope, strategy, test types, priorities, environments, data, resources, schedule, entry/exit criteria, and reporting approach. |
| Test design | What scenarios and steps must be executed to verify the requirements? | Test conditions, scenarios, test cases, preconditions, data, execution steps, expected results, and traceability links. |

This relationship can be summarized as follows: requirements define what must be met; the plan defines how verification is organized; design translates requirements and strategy into executable scenarios. A good plan does not replace clear acceptance criteria, and a complete list of test cases does not by itself define the scope or exit criteria for the entire cycle.

## 2. Receiving Inputs from Requirements Documents

Requirements documents may take the form of product specifications, user stories, change tickets, business documents, API contracts, or acceptance criteria. The operator must receive the exact agreed version and determine which requirements belong to the release under test.

### 2.1. Identification and Scope Information

For each requirement, collect:

- Unique identifier, title, and brief description of the requirement.
- Affected product, service, component, or business flow.
- Requirement owner or role, and who has authority to clarify and approve.
- Version, approval status, effective date, and change history.
- Applicability scope by user, region, platform, version, service tier, or data type.
- Out-of-scope items and confirmed assumptions.

Requirement IDs and versions are the basis for linking test results to the exact approved content. A document title or a URL alone is not enough to prove the team is using the same baseline.

### 2.2. Functional Rules and Acceptance Criteria

For functional requirements, clarify actors, triggers, inputs, processing rules, outputs, and post-processing states. Consider success flows, error flows, access permissions, state transitions, duplicate data handling, and relevant boundary cases.

Acceptance criteria must be observable or measurable. For example, stating "payment must work properly" is insufficient to draw a conclusion. A more concrete criterion might state that when the payment gateway confirms a successful transaction, the system saves payment status as `SUCCEEDED`, creates one order linked to that transaction, and does not create another order when receiving the same confirmation message again.

During intake, check:

- Whether each criterion has clear input conditions and expected results.
- Whether terms like "fast," "valid," "complete," or "successful" are defined.
- Whether error handling, invalid data, repeated actions, and insufficient permissions are specified.
- Whether criteria contradict each other or already confirmed existing behavior.

Do not interpret an ambiguous sentence as a business rule on your own. Log the question, the person responsible for confirmation, and the impact of not having an answer yet.

### 2.3. Non-Functional Requirements and Constraints

Do not ingest only functional requirements. If the release has non-functional requirements, obtain both the metrics and measurement conditions:

- Performance: response time, throughput, concurrent users, data size, and load duration.
- Security: access permissions, role separation, data protection, activity logging requirements, and authentication rules.
- Compatibility: supported browsers, operating systems, devices, application versions, or API versions.
- Reliability and resilience: behavior when dependent services disconnect, time out, retry, or restart.
- Usability and accessibility: observable criteria, user groups, and applicable environments.
- Operational constraints: maintenance windows, resource limits, allowed data, compliance requirements, and external system limits.

For example, "fast response" cannot serve as a pass/fail threshold without specifying maximum latency, target percentile, test load, and measurement environment. These parameters must come from approved requirements or documented decisions.

### 2.4. Risks, Priorities, and Dependencies

Obtain the criticality of each requirement, consequences if a failure occurs, affected user groups, related integrated systems, and recent changes. This information helps the testing team prioritize high-risk cases and recognize when failures may originate from dependent services.

Requirement inputs are high quality when testers can determine pass/fail conditions, applicability scope, and confirmation sources without guessing business rules.

## 3. Receiving Inputs from the Test Plan

The test plan describes how the team organizes and controls verification activities for a release or work scope. Operators must understand the decisions in the plan before creating test runs, assigning cases, or preparing environments.

### 3.1. Objectives, Scope, and Strategy

Clearly understand the objective of the test cycle and the list of in-scope and out-of-scope components. The plan needs to indicate the test levels and types to perform, such as integration, system, regression, performance, or security testing; and state how test cases are selected and prioritized.

Verify whether the strategy matches the actual changes. A change in the checkout flow may require integration testing with the payment gateway, system testing from UI to order status, and regression on related ordering flows. If the plan only lists UI testing, integration risks may remain uncovered.

### 3.2. Environment, Configuration, and Data

The plan should state the target environment, service versions, builds or artifacts, key configurations, feature flags, mock services, and external systems. For test data, identify data sources, cleanup or restoration methods, anonymization rules, usage permissions, and data owners.

If a result depends on configuration, obtain the configuration value or the source for confirming it. For instance, testing a feature that only applies when a feature flag is enabled must record the flag's state in the run. If the environment changes between two runs, results must be linked to the exact configuration to be explainable and reproducible.

### 3.3. Schedule, Roles, and Resources

Ingest preparation time, execution time, reporting deadlines, handoff milestones, and environment availability windows. Identify who is responsible for data preparation, build deployment, permission provisioning, execution, log analysis, defect triage, and result sign-off.

The plan must also specify test management tools, evidence storage locations, defect tracking systems, and official reporting channels. Operators must know where to log results so other team members can continue work without losing context.

### 3.4. Entry Criteria, Exit Criteria, and Defect Handling

Entry criteria define minimum conditions before running, e.g., build deployed, environment ready, data prepared, dependencies active, and test suite approved.

Exit criteria define when the test cycle can conclude, e.g., high-priority cases have results, key requirement coverage meets target, and critical defects are resolved or have risk acceptance decisions. Specific thresholds must come from the approved plan; do not invent thresholds while reporting.

The plan must standardize how defects are logged, classified, prioritized, assigned, and reverified. Distinguish impact severity from fix priority, and define minimum required fields in a bug report: environment, version, reproduction steps, actual result, expected result, evidence, and occurrence frequency.

### 3.5. Regression, Automation, and Reporting

Obtain rules for selecting regression suites upon changes, automated cases, CI/CD run conditions, handling of skipped or flaky tests, and suite maintenance owners. A case failing due to unstable environments or data must be clearly classified; do not automatically treat every passing rerun as proof that the bug is fixed.

The plan must also specify report contents: progress, case counts by status, coverage levels, defects by severity, open risks, testing limitations, and release recommendations. Reports must align with the same scope and baseline used during execution.

## 4. Receiving Inputs from Test Design

Test design translates requirements and strategy into concrete conditions, scenarios, and test cases. This is the direct source for operators to determine what to run, what data to prepare, and how to evaluate results.

### 4.1. Test Conditions and Scenarios

A test condition describes a property or rule to verify. A test scenario describes a usage situation or business flow at a high level. One condition can be verified by multiple scenarios; one scenario can be implemented as multiple cases to cover different data and processing branches.

Check that the design covers:

- Main flow and success outcomes.
- Alternative flows, business errors, and technical errors.
- Boundary values, missing data, malformed formats, or exceeded limits.
- Different roles and access permissions.
- Pre/post states, repeated actions, retries, and concurrent processing where relevant.
- Non-functional requirements assigned to the test cycle.

### 4.2. Required Information for a Test Case

An executable and evaluable test case typically requires:

| Field | Information to Receive |
|---|---|
| Test case ID and name | Unique ID and name describing the verification goal. |
| Requirement link | ID and version of the requirement or acceptance criterion being verified. |
| Preconditions | System state, accounts, permissions, data, and dependent services before running. |
| Test data | Input values, data source, creation method, and cleanup requirements. |
| Steps | Clear, sequential actions sufficient for others to repeat. |
| Expected result | Observable outcomes across UI, API, database, logs, or related systems. |
| Priority and test type | Basis for execution ordering and verification scope categorization. |
| Postconditions | State to restore or data to delete after running. |
| Evidence | Screenshots, requests/responses, logs, reports, or artifact IDs to save. |

Do not accept expected results that merely say "works properly" or "displays normally." Results must describe verifiable states or values. If verification spans multiple layers, design must specify which layer is the primary source of truth.

### 4.3. Data, Repeatability, and Automation

Design must specify representative data for the test case, how to set up initial state, and how to handle data post-run. Avoid relying on shared data that others might alter during execution. For automated cases, also obtain suite ID, tags, parameters, timeouts, retry policy, run conditions, and pipeline links if applicable.

A case is considered reproducible when someone else can rebuild the input conditions, use the same version and configuration, perform the same steps, and compare against the same expected criteria. If results depend on time, random data, or external services, design must indicate how to control or record those factors.

## 5. Cross-Checking the Three Sources Before Execution

Ingesting each document separately is not enough. Operators need to verify consistency among requirements, plan, and design to catch gaps before creating a test run.

### 5.1. Checking Traceability from Requirements to Test Cases

Each in-scope requirement must link to at least one appropriate test condition or scenario. Test cases must explicitly indicate which requirements they verify. For critical requirements, also check the reverse direction: which acceptance criteria lack corresponding test cases?

Example of a minimal traceability table:

| Requirement ID | Acceptance Criterion | Scenario ID | Test Case ID | Execution Result | Evidence / Defect |
|---|---|---|---|---|---|
| REQ-PAY-014 | Successful payment creates exactly one order | SC-PAY-03 | TC-PAY-021 | Not run | None |
| REQ-PAY-014 | Repeated success notification does not create duplicate orders | SC-PAY-04 | TC-PAY-022 | Not run | None |
| REQ-PAY-014 | Failed payment does not mark order as paid | SC-PAY-05 | TC-PAY-023 | Not run | None |

The IDs in the table are examples only. In real projects, use IDs from the requirements and test management systems. During execution, update results, Run IDs, evidence links, and corresponding defects to maintain the traceability chain.

### 5.2. Checking Consistency Between Plan and Design

Cross-check test types in the plan against the types and environments of individual cases. If the plan requires regression testing on two browsers but design only has cases for one browser, record the uncovered gap. If the plan stipulates using only mock data, test cases must not silently rely on live services.

Also check priorities: high-risk cases per design must be reflected in execution order and plan scheduling. If the plan sets exit criteria based on requirement coverage, the traceability matrix must supply the data to compute that coverage.

### 5.3. Checking Baselines and Changes

Record the version or revision ID of requirements, plan, and design. Verify that the documents refer to the same release, same scope, and same changes. When requirements change after design approval, assess the impact on scenarios, data, configuration, regression suites, and prior runs.

Do not merge results from two different baselines into a single conclusion without clearly explaining the differences. If a case is updated while a cycle is underway, record which case version was used for each execution.

## 6. Example Input Intake for a Payment Flow

Suppose the team is preparing to test changes to payment gateway callback handling. Before running, the operator receives and cross-checks the following details.

**From requirements:** `REQ-PAY-014` specifies that when the payment gateway confirms success, the system must record a successful transaction and create one order linked to the transaction. If the same callback is sent again, the system must not create a second order. A failed callback must not transition the order to paid status. The business owner confirms these statuses and rules in the active requirement version.

**From the test plan:** the payment flow is rated high risk; the test cycle includes integration testing with the payment gateway sandbox and system testing through the ordering flow. The plan identifies the build, environment, feature flags, test accounts, order data, entry criteria, exit criteria, defect owners, and storage locations for requests/responses and logs. Payment and duplicate callback cases are prioritized to run first.

**From test design:**

| Test Case | Preconditions and Main Actions | Expected Result |
|---|---|---|
| TC-PAY-021 — Success callback | Pending transaction exists; send success callback with valid transaction ID. | Transaction transitions to `SUCCEEDED`; exactly one order is linked with appropriate payment status. |
| TC-PAY-022 — Duplicate success callback | Execute TC-PAY-021, then resend the same callback with the same transaction identifier. | System returns processing result per integration contract; does not create a second order or record duplicate payment. |
| TC-PAY-023 — Failure callback | Pending transaction exists; send failure callback per sandbox data. | Transaction is recorded as failed per rules; order is not marked paid. |

Before running, the operator verifies each case has isolated data and transaction IDs, the sandbox is operational, callback config points to the right environment, and logs are searchable by transaction ID. During execution, build, configuration, timestamps, identifier data, requests/responses, and logs are saved. If a result is wrong, a defect is filed linking the test case, requirement, run, and evidence. This lets the team determine whether the bug lies in business rules, integration, configuration, or data.

## 7. Handling Missing, Ambiguous, or Conflicting Inputs

Do not invent business rules or alter scope yourself just to make a test case look executable. Log the issue right at the source and evaluate its impact on the ability to start or conclude the test cycle.

An input issue record should contain:

- Issue ID and related document/version.
- Missing, ambiguous, or conflicting content; citing affected requirement IDs, criteria, or cases.
- Question needing an authoritative answer and decision requiring confirmation.
- Impact if unresolved: unable to prepare data, unable to determine expected results, coverage gap, or unable to evaluate exit criteria.
- Owner, deadline, status, and link to final decision.

Classify impact for handling:

| Situation | Operational Handling |
|---|---|
| Missing information alters pass/fail criteria or risks missing a critical requirement | Mark as a blocker for the affected scope; request owner confirmation before running or before concluding. |
| Missing information can be isolated and does not affect clear test parts | Record affected scope, continue independent parts if permitted by plan, and report limitations. |
| Two documents specify different rules | Pause affected cases, identify owners, and request locking the effective baseline. |
| Change arrives after the test run begins | Record change timestamp and version, perform impact analysis, and decide which cases need updating or rerunning. |

Only authorized individuals can confirm business interpretations or accept risks in place of agreed criteria. Operators log the decision and update traceability links so subsequent runs use the same basis.

## 8. Input Handoff Checklist for Execution

Before moving to environment preparation and test execution, confirm the following items:

- [ ] Release, build, and document baselines under test have been identified.
- [ ] In-scope requirements have IDs, owners, approval statuses, and verifiable acceptance criteria.
- [ ] Relevant constraints, non-functional requirements, risks, and dependencies are recorded.
- [ ] Plan states objectives, in/out scope, strategy, test types, and priority order.
- [ ] Environment, configuration, feature flags, data, tools, schedule, and owners are identified.
- [ ] Entry criteria, exit criteria, defect workflow, regression, and reporting are agreed upon.
- [ ] Test cases include necessary preconditions, data, execution steps, expected results, and postconditions.
- [ ] Key requirements link to scenarios and test cases; coverage gaps are resolved or recorded.
- [ ] Documents are consistent on versions, scope, and expected behavior.
- [ ] Blockers are resolved or have authorized documented decisions.
- [ ] Storage for results, logs, evidence, and defects is ready; Run IDs can link to baselines.

If an item is unmet, clearly note the affected scope and whether proceeding is allowed under the plan. Do not mark the entire test cycle as ready just because a few cases can run independently.

## 9. Input Recording Template

The following template can be used in a handoff ticket or test run. Replace bracketed values with real information and links to official sources.

```yaml
release:
  name: "<release name>"
  build: "<build or artifact>"
  environment: "<environment>"

baselines:
  requirements: "<version or revision>"
  test_plan: "<version or revision>"
  test_design: "<version or revision>"

scope:
  included: "<in-scope components and flows>"
  excluded: "<out-of-scope components>"
  requirement_ids:
    - "<REQ-ID>"

execution:
  test_levels: "<test levels>"
  test_types: "<test types>"
  entry_criteria: "<link or confirmed criteria>"
  exit_criteria: "<link or confirmed criteria>"
  test_data: "<data source and preparation method>"
  configuration: "<configuration and feature flags>"

traceability:
  test_run_id: "<RUN-ID>"
  test_case_ids:
    - "<TC-ID>"
  evidence_location: "<evidence storage location>"
  defect_tracker: "<defect tracking system link>"

readiness:
  blockers: "<none or list of issues>"
  decision: "<ready / ready-with-limitations / blocked>"
  approved_by: "<approver>"
  approved_at: "<approval timestamp>"
```

This template is a handoff record and does not replace source documents. When information changes, update corresponding links and revisions so it remains possible to identify precisely what data was used in each run.

## 10. Outputs Needed After the Intake Step

At the end of the intake step, the operator needs a complete set of inputs to move to preparation and execution: an identified requirement baseline; a plan with scope, strategy, and control criteria; a design with traceable test cases; clarified environment, configuration, and data dependencies; plus a list of open issues and a readiness decision.

Throughout the test cycle, maintain links among requirements, test cases, test runs, evidence, and defects. This is the basis for reproducing results, analyzing failures, selecting regression tests, and maintaining the test suite in CI/CD. A test conclusion is only meaningful when readers know which version the team tested, against which criteria, under what conditions, and based on what evidence.
