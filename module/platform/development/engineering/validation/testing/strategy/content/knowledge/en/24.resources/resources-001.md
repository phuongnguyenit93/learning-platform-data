# Work Breakdown Across Analysis, Preparation, Execution, and Maintenance

In a validation testing strategy (**VALIDATION_TESTING_STRATEGY**), resources are not just the number of people running tests. A testing activity requires analysis time, appropriate skills, environments, data, tools, access permissions, coordination with other teams, and effort to maintain evidence after verification. If you only estimate test execution time, the plan easily misses preparation, defect investigation, data cleanup, and test suite maintenance.

Work breakdown turns testing goals into activities that can be assigned ownership, estimated, tracked, and adjusted. This lesson organizes work into four phases: **analysis, preparation, execution, and maintenance**. Each phase must identify its required inputs, activities, outputs, roles, skills, and resources. This approach helps the team see the total cost of testing, detect bottlenecks early, and allocate resources according to risk.

## 1. Why Break Down Testing Work?

### 1.1. Avoid Counting Only Execution

A plan that says "functional testing in three days" is usually insufficient to forecast effort. Before running tests, the team must understand requirements, identify risks, design scope, and prepare data and environments. After running tests, the team must also triage results, reproduce defects, report issues, fix tests, clean up resources, and update documentation.

Total work can include:

- Analyzing requirements, architecture, and changes.
- Identifying risks, scope, and completion criteria.
- Designing tests, data, and coverage strategy.
- Preparing environments, accounts, tools, and permissions.
- Executing manual, automated, or combined tests.
- Tracking, investigating, and reporting defects.
- Verifying bug fixes and running regression tests.
- Maintaining tests, fixtures, environments, and documentation.

If these activities are not represented in the plan, estimates tend to be lower than reality, executors become overloaded, and quality suffers as deadlines approach.

### 1.2. Work Breakdown Connects Resources to Risk

Not every feature requires the same amount of effort. A change involving access permissions, financial transactions, or sensitive data typically needs more analysis and evidence than a static content change.

Risk-based work breakdown helps answer:

- Which activities require security, data, performance, or integration expertise?
- Which environments and dependencies are needed for verification?
- Which tasks can run in parallel?
- Which tasks must wait for outputs from the previous phase?
- If people, devices, or environments are missing, which risks increase?
- Which parts must be maintained after the feature is released?

Resources should be allocated based on value and the consequences of not testing, rather than divided equally by test case count.

### 1.3. Work Breakdown and Test Case Breakdown Are Two Different Things

Test case breakdown splits the behavior to be verified into specific cases. Testing work breakdown splits all activities needed to obtain reliable evidence.

For example, a successful payment test case is part of the execution work. However, to run it, the team may need to analyze the provider contract, create a sandbox account, configure secrets, prepare order data, verify callbacks, save traces, and clean up test transactions. These activities must appear in the resource plan.

## 2. The Four-Phase Model

### 2.1. Analysis

The analysis phase determines what needs to be verified, why it needs verification, and what evidence is sufficient to make a decision.

Typical inputs include requirements, acceptance criteria, designs, source code changes, architecture diagrams, defect history, and operational data. Outputs may include test scope, risk list, traceability matrix, test strategy, estimates, and a resource plan.

### 2.2. Preparation

The preparation phase turns the plan into executable conditions. The team provisions or verifies environments, prepares data, accounts, tools, access permissions, test scripts, and readiness criteria.

Outputs must show whether the environment is ready, data is reproducible, tools work, and executors have sufficient permissions.

### 2.3. Execution

The execution phase runs tests according to plan, collects results, investigates discrepancies, logs defects, and verifies fixes. This is not just the act of running tests; it also includes triage, collaboration with developers, and assessing the sufficiency of evidence.

Outputs include test results, confirmed defects, evidence, coverage status, residual risks, and recommendations for decision-making.

### 2.4. Maintenance

The maintenance phase keeps the test suite and supporting resources relevant after each change. The team updates outdated tests, removes duplicates, handles flaky tests, and updates fixtures, environments, documentation, and traceability links.

Maintenance is continuous work throughout the product lifecycle, not something done only after the test suite breaks.

### 2.5. Relationships Between Phases

Phases usually follow one another, though not always linearly. When execution uncovers unclear requirements, the team may return to analysis. When an environment is not ready, the team returns to preparation. When a defect is fixed, tests may need to be updated and rerun. An architectural change can also trigger new analysis and maintenance.

| Phase | Key Question | Important Outputs |
|---|---|---|
| Analysis | What needs verification and which risks matter? | Scope, risks, strategy, criteria, estimates. |
| Preparation | Are conditions sufficient for reliable verification? | Environments, data, tools, permissions, and readiness. |
| Execution | What actual results does the evidence show? | Test results, defects, reports, and residual risks. |
| Maintenance | How do we keep testing useful across changes? | Updated tests, resolved flakiness, maintained documentation and environments. |

## 3. Work Breakdown in the Analysis Phase

### 3.1. Gather and Clarify Inputs

Activities may include:

- Reading requirements, user stories, and acceptance criteria.
- Clarifying undefined behavior, boundary conditions, and error states.
- Reviewing design changes, API contracts, and data schemas.
- Identifying affected components, services, and third parties.
- Collecting incident history, regression bugs, and user feedback.
- Identifying supported platforms, browsers, devices, and environments.

Someone must be accountable for clarifying business decisions. QA can surface questions and propose criteria, but should not assume rules that the product owner has not confirmed.

### 3.2. Risk and Scope Analysis

Break the work into concrete activities:

1. Identify critical assets and journeys.
2. Identify risky actors, states, and boundaries.
3. Assess likelihood and impact.
4. Identify areas needing deep testing.
5. Explicitly document what is out of scope and why.
6. Identify residual risks requiring review by an authorized decision-maker.

Outputs should include a prioritized risk list, not just a sentence saying "test everything."

### 3.3. Strategy and Coverage Design

Work may include:

- Selecting unit, contract, API, integration, UI/E2E, and non-functional testing layers.
- Identifying equivalence partitions and boundary values.
- Selecting success, error, recovery, and access-permission flows.
- Determining what can be automated and what requires manual/exploratory testing.
- Defining data, fixtures, and dependencies.
- Defining completion criteria and evidence.
- Linking requirements, risks, test cases, and results.

Not every objective needs to be tested at every layer. Choose the layer that can prove the risk with appropriate confidence and cost.

### 3.4. Estimation and Planning

Analysis estimation should account for:

- Clarity of requirements and time needed for clarification.
- Number of components or teams involved.
- Complexity of flows and states.
- Novelty of technologies or tools.
- Need for specialist review.
- Time to prepare matrices and documentation.
- Risks arising from external dependencies.

Do not estimate solely by test case count. Two test cases can have vastly different costs if one checks a local API while the other requires multiple services, accounts, and asynchronous callbacks.

## 4. Work Breakdown in the Preparation Phase

### 4.1. Environment and Infrastructure

Typical activities include:

- Reserving or provisioning environments.
- Deploying the correct build and dependency versions.
- Configuring databases, brokers, caches, networks, and storage.
- Applying migrations and feature flags.
- Checking health, readiness, and access permissions.
- Verifying resources and quotas for concurrency levels.
- Preparing logs, metrics, traces, and dashboards.

Distinguish environment waiting time from labor effort. For example, provisioning takes two hours but requires only 20 minutes of engineer hands-on work; these two numbers affect the plan differently.

### 4.2. Data and Accounts

Data preparation work may include:

- Designing fixtures and initial states.
- Creating representative data and boundary data.
- Preparing role-based accounts.
- Verifying permissions and session states.
- Anonymizing or synthesizing data if near-realistic data is needed.
- Namespacing data per test run to avoid collisions.
- Defining cleanup methods and TTLs.

If data depends on multiple services, coordinate with the owner of each source. Invalid or inconsistent data can cause tests to fail before the target behavior is executed.

### 4.3. Tools and Automation

Activities may include:

- Configuring test runners and dependencies.
- Setting up browser grids or devices.
- Configuring pipelines, secrets, and service account permissions.
- Preparing test scripts, helpers, fixtures, and assertions.
- Verifying reporting tools and artifact storage.
- Checking reproducibility on another machine or in CI.

Do not count an automation framework as "ready" just because it installs. Verify that it connects to the right environment, can create data, and returns investigable results.

### 4.4. Readiness Gate

Before execution, verify:

- Artifacts match the right commit/build.
- Mandatory services are ready.
- Database schema is on the correct version.
- Brokers, queues, and consumers are ready if needed.
- Accounts and permissions are valid.
- Fixtures are created and verified.
- External sandboxes are accessible.
- Evidence collection tools are working.
- No interfering maintenance or changes are underway.

If a mandatory condition fails, the status should be BLOCKED or ENVIRONMENT_FAILURE. Do not start the suite and treat setup errors as functional bugs.

## 5. Work Breakdown in the Execution Phase

### 5.1. Run Tests and Record Results

Work may include:

- Running suites in the planned order and concurrency level.
- Monitoring progress, resources, and environment status.
- Saving pass, fail, skipped, and blocked results.
- Collecting logs, screenshots, traces, and redacted request/response payloads.
- Recording the run's version, data, and configuration.
- Reconciling executed tests against planned scope.

Suite runtime does not equal human effort. A one-hour automated job may require little manual interaction but still needs someone to monitor, triage, and handle results.

### 5.2. Triage and Defect Investigation

When a test fails, classify it as:

- Product defect.
- Test or assertion defect.
- Environment/infrastructure error.
- Data or fixture error.
- External dependency error.
- Flaky or insufficient evidence.

Investigation work may include reproducing, collecting traces, inspecting data, comparing versions, analyzing changes, and discussing with developers or dependency owners.

Do not estimate triage using a fixed percentage across all projects. New systems, complex integrations, or unstable environments typically require a larger investigation buffer.

### 5.3. Reporting and Decision-Making

Reports should state:

- Executed and unexecuted scope.
- Results by test layer or risk group.
- Confirmed defects and their impact.
- Blocked, skipped, or quarantined tests.
- Environment quality and evidence limitations.
- Residual risks, mitigations, and owners.
- Recommendations for the next decision.

Test executors provide evidence and recommendations. Risk acceptance or release decisions must belong to the appropriately authorized role.

### 5.4. Fix Verification and Regression

When a fix arrives:

1. Verify the original defect was reproduced and understood.
2. Rerun the test that reproduces the defect.
3. Run tests related to the affected area.
4. Run the appropriate regression suite.
5. Verify no new bugs or side effects were introduced.
6. Update defect status and evidence.

Account for time in the fix-and-verify loop. A defect may require multiple rounds of discussion and builds before it is confirmed closed.

## 6. Work Breakdown in the Maintenance Phase

### 6.1. Test Case and Automation Maintenance

Regular activities:

- Updating tests for new requirements or behavior.
- Fixing outdated selectors, fixtures, and helpers.
- Removing duplicate or low-value tests.
- Investigating and reducing flaky tests.
- Optimizing runtime and concurrency levels.
- Updating test impact mapping and tags.
- Adding regression tests from fixed defects.

Do not fix a test just to make the pipeline green if the root cause is a faulty product. Distinguish test defects from real regressions.

### 6.2. Environment and Data Maintenance

Work may include:

- Updating images, runtimes, and dependencies.
- Auditing configuration drift.
- Renewing or revoking credentials.
- Updating sandboxes and quotas.
- Cleaning up orphaned fixtures, accounts, and resources.
- Testing backups and recovery capability if in scope.
- Updating readiness and cleanup automation.

Long-lived environments accumulate unexpected data and configuration. Schedule resets, drift checks, or fresh provisioning based on risk levels.

### 6.3. Documentation and Traceability Maintenance

Keep in sync:

- Requirements and acceptance criteria.
- Risk register.
- Test plans and test cases.
- Setup and cleanup guides.
- Environment matrix.
- Defect investigation runbooks.
- Reports and risk acceptance decisions.

Outdated documentation can cause newcomers to run tests incorrectly or misunderstand evidence scope.

### 6.4. Value Review and Test Debt Removal

Periodically evaluate:

- Which tests still protect current risks?
- Which tests no longer run or are frequently flaky?
- Which tests can move to a lower layer to run faster?
- Which tests need to be added due to production bugs or architectural changes?
- Which environments are no longer used?
- Which tools or accounts can be revoked?
- Are any tests dependent on a single person or isolated knowledge?

Maintenance is not just fixing bugs. It is also reducing ownership cost and keeping the test suite aligned with the product.

## 7. Identifying Required Resource Types

### 7.1. People and Skills

Human resources should be described by skills and responsibilities, not just job titles.

| Capability | Activities That May Be Needed |
|---|---|
| Business analysis | Clarifying behavior, states, and acceptance criteria. |
| Test design | Risk analysis, data partitioning, and coverage design. |
| API and integration | Verifying contracts, services, databases, and message flows. |
| UI/E2E | Designing journeys, selectors, and experience verification. |
| Automation | Frameworks, pipelines, fixtures, reporting, and flakiness reduction. |
| Security | Authentication, authorization, sensitive data, and security checks. |
| Performance | Load design, data, measurement, and bottleneck analysis. |
| Data | Preparation, anonymization, reconciliation, and cleanup. |
| DevOps/SRE | Environment provisioning, readiness, observability, and teardown. |
| Development | Explaining design, fixing bugs, and supporting investigation. |

One person can cover multiple capabilities, but avoid relying on a single individual for critical knowledge. For scarce skills, schedule early or prepare alternatives.

### 7.2. Environment and Infrastructure

Specify needs:

- Number of environments and usage duration.
- CPU, memory, storage, and network.
- Databases, brokers, caches, and dependent services.
- Browsers, devices, or operating systems.
- Third-party sandboxes and quotas.
- Parallel execution capability.
- Provisioning and teardown time.

Environments may incur hourly or resource-based costs. Account for both wait time and the cost of keeping idle environments running.

### 7.3. Tools and Licenses

Tool categories may include:

- Test management and requirements management.
- Automation frameworks and CI runners.
- Browser/device grids.
- API clients and contract testing.
- Performance/load testing.
- Security scanning.
- Logging, metrics, tracing, and dashboards.
- Reporting, artifact storage, and data management.

Specify who needs access, license counts, concurrent session limits, expiration dates, and costs. Never assume every team member has access to tools or data.

### 7.4. Data, Permissions, and Dependencies

Test data, accounts, certificates, API keys, network access, and support from other teams are all resources requiring planning. A test may take only minutes to run yet require days waiting for a sandbox or access permission to be granted.

Distinguish:

- Direct team effort.
- Dependency wait time.
- Resource retention time.
- License or infrastructure costs.
- Investigation and incident-handling costs.

## 8. Work Estimation and Contingency

### 8.1. Estimate Using a Work Breakdown Structure

Create a hierarchical work list across the four phases, then estimate each activity. For example:

| Phase | Work Package | Output |
|---|---|---|
| Analysis | Requirements review and clarification | Confirmed list of questions. |
| Analysis | Risk assessment and test strategy | Risk register and test scope. |
| Analysis | Test design and estimation | Test design and resource plan. |
| Preparation | Environment provisioning | Environment ID and versions. |
| Preparation | Data and account preparation | Fixtures and account matrix. |
| Preparation | Automation setup and readiness | Pipeline/job ready. |
| Execution | Run tests and collect evidence | Test results and artifacts. |
| Execution | Triage and defect verification | Bug reports and retest results. |
| Execution | Reporting and decision | Quality report and residual risks. |
| Maintenance | Update tests/fixtures | Synchronized test suite. |
| Maintenance | Fix flakiness and environments | Reliability improvements. |
| Maintenance | Update documentation and traceability | Current documentation. |

Estimates should include assignee, duration, dependencies, and uncertainty level. You can use person-hours, person-days, or story points depending on team management practices, but units must be consistent.

### 8.2. Distinguish Effort and Elapsed Time

- **Effort:** total actual labor time required.
- **Elapsed time:** calendar time from start to finish, including waiting and dependencies.

For example, granting sandbox permissions takes 30 minutes of effort from the owner but may take two calendar days for approval. Recording only 30 minutes will leave the release milestone plan two days short.

### 8.3. Use Range Estimates Under Uncertainty

For unclear work, three-point estimation can be used:

- Optimistic: favorable conditions.
- Most likely: the most probable scenario.
- Pessimistic: dependencies or issues arise.

A reference estimation formula is:

\[
E = \frac{O + 4M + P}{6}
\]

Where \(O\) is the optimistic estimate, \(M\) is the most likely estimate, and \(P\) is the pessimistic estimate. The formula is only a supporting tool, not a replacement for examining assumptions and risks.

### 8.4. Risk-Based Contingency

Contingency should be based on specific sources of uncertainty:

- Unclear requirements.
- Unconfirmed external dependencies.
- New or unstable environments.
- Hard-to-prepare data.
- Multi-service integrations.
- Scarce specialist skills.
- History of multiple fix and retest cycles.

Do not add an arbitrary contingency percentage and assume all risks are covered. Document the rationale, assumptions, and trigger conditions for using contingency.

## 9. Assignment, Accountability, and Dependencies

### 9.1. Assign Work by Capability and Decision Authority

Each work package should have a primary person responsible, collaborators, and someone authorized to confirm outputs. Avoid assigning tasks generically to the "QA team" without a specific owner.

Example:

| Work | Responsible | Accountable / Confirmer | Consulted / Collaborating |
|---|---|---|---|
| Clarify business criteria | QA/analyst | Product owner | Developer |
| Technical risk analysis | QA/tech lead | Tech lead | Security, operations |
| Provision environment | DevOps/SRE | Environment owner | QA, developer |
| Prepare fixtures | QA/developer | Test lead | Data owner |
| Execution and triage | QA/test engineer | Test lead | Developer, service owner |
| Resolve defects | Developer | Tech lead | QA |
| Accept release risk | Release owner | Authorized decision-maker | Product, security, operations |

This matrix is only an example; the organization must define real roles and corresponding decision authorities.

### 9.2. Identify Dependencies and the Critical Path

Some tasks cannot start before another output finishes. For example, E2E tests need environments, accounts, data, and APIs ready. If sandbox permissions are the longest dependency, they may lie on the critical path even with low direct effort.

Record:

- Predecessor task.
- Person or team supplying the input.
- Date the output is needed.
- Expected wait time.
- Fallback option if delayed.
- Impact on the overall milestone.

Independent tasks such as requirements review, test data preparation, and unit-level test writing can run in parallel. However, do not assume parallel execution is safe if tasks modify shared data or environments.

### 9.3. Load Balancing and Avoiding Overallocation

One person may be assigned multiple work packages but cannot execute all of them simultaneously. When scheduling, consider:

- Effective capacity after subtracting meetings, support, and operational work.
- Leave and absence calendars.
- Number of tasks requiring scarce expertise.
- Concurrent tasks in progress.
- Wait time for reviews or approvals.
- Handoff capability when an assignee is absent.

Never plan assuming 100% of everyone's time is dedicated to a single project.

## 10. Example: Resource Breakdown for a Checkout Change

Suppose a team adds a new payment method and needs to verify transaction correctness, callbacks, UI, and resilience.

### 10.1. Four-Phase Work Breakdown

| Phase | Activity | Output | Primary Resources |
|---|---|---|---|
| Analysis | Clarify flows, contracts, and transaction states. | Sequence flow and acceptance criteria. | Product, QA, developer. |
| Analysis | Assess risks for money, permissions, duplicate callbacks, and timeouts. | Risk register and test scope. | QA, tech lead, security. |
| Analysis | Select unit, API, integration, and E2E tests. | Test design and estimates. | QA, developer. |
| Preparation | Provision environment and payment sandbox. | Environment ready. | DevOps/SRE, service owner. |
| Preparation | Create accounts, orders, and fixtures. | Namespaced test data. | QA, developer. |
| Preparation | Configure secrets, callback URLs, and logs/traces. | Credentials and observability ready. | DevOps, security, QA. |
| Execution | Run unit, API, contract, and integration tests. | Results per layer. | Developer, QA. |
| Execution | Run UI/E2E for representative journeys. | User-facing evidence. | QA automation. |
| Execution | Triage timeouts, duplicate callbacks, and wrong states. | Bugs and root-cause analysis. | QA, developer, payment owner. |
| Execution | Retest and regression. | Fix confirmation. | QA, developer. |
| Maintenance | Add regression tests for fixed bugs. | Maintained tests. | QA, developer. |
| Maintenance | Update fixtures and sandbox credentials. | Current setup. | QA, DevOps. |
| Maintenance | Update runbooks and alerts. | Operational documentation. | Operations, service owner. |

### 10.2. Illustrative Estimate

Suppose the team estimates initial effort as follows. These are hypothetical figures to illustrate breakdown, not universal standards:

| Phase | Work Package | Illustrative Effort |
|---|---|---:|
| Analysis | Requirements, flows, and risks | 2.5 person-days |
| Analysis | Test design and traceability | 2 person-days |
| Preparation | Environment, sandbox, and permissions | 2 person-days |
| Preparation | Fixtures, accounts, and automation setup | 1.5 person-days |
| Execution | Run suites and collect evidence | 2 person-days |
| Execution | Triage, retest, and regression | 3 person-days |
| Maintenance | Tests, fixtures, and documentation | 1.5 person-days |
| **Total** | | **14.5 person-days** |

Elapsed time may be longer due to waiting for the sandbox or permission approvals. If two engineers work on independent activities simultaneously, calendar duration may drop, but total effort does not automatically decrease proportionally. Check dependencies and real capacity before shortening milestones.

### 10.3. Adjustments When Resources Are Short

If no security specialist is available during the sprint:

- Prioritize reviewing high-risk authentication, authorization, and callback flows.
- Clearly identify which in-depth security assessment was not performed.
- Find an authorized substitute or an appropriate review schedule.
- Do not treat standard functional tests as substitute evidence for a security review.
- Record residual risks and decide whether release must be delayed.

If the sandbox has not been granted:

- Continue unit and contract tests that can run independently.
- Prepare fixtures and local integration tests.
- Mark sandbox-dependent tests as BLOCKED.
- Do not conclude that provider integration has been verified.
- Update the schedule once the dependency is ready.

## 11. Progress Tracking and Resource Adjustment

### 11.1. Track by Outputs, Not Just Percent Complete

Each work package should have:

- Owner.
- Estimate and actual effort.
- Start/end dates.
- Status.
- Dependencies.
- Outputs and acceptance criteria.
- Risks or blockers.

A task at "90% complete" means little if its output is unusable. For instance, a provisioned environment that fails readiness is still not ready for testing.

### 11.2. Task Statuses

Possible statuses include:

- NOT STARTED.
- IN PROGRESS.
- BLOCKED.
- READY FOR REVIEW.
- DONE.
- DEFERRED or WAIVED if approved by process.

BLOCKED must include the reason, who needs to help, and when it will be revisited. DEFERRED does not mean done; it shows the work is moved to another time along with its corresponding risk.

### 11.3. Adjusting When Changes Occur

When scope, risk, or release milestones change, revisit:

- Which work packages arise or are no longer needed?
- How do effort and elapsed time change?
- Are new skills or permissions needed?
- Does the critical path change?
- Which tests must be prioritized or deferred?
- Which risks increase due to reduced resources?
- Has an authorized person agreed to the trade-off?

Do not silently reduce test scope to keep the release date unchanged. Every adjustment must show what evidence is reduced and the potential consequences.

### 11.4. Managing Unplanned Work

Defect investigation, broken environments, and requirement changes can generate additional work. Record them to improve future estimates. If an unplanned task recurs, it may need to become a standard work package or trigger a fix to the root process.

## 12. Measuring Resource Utilization Effectiveness

Trackable metrics include:

| Metric | Meaning |
|---|---|
| Effort by phase | Shows effort distributed across analysis, preparation, execution, and maintenance. |
| Estimate variance | Difference between estimated and actual effort. |
| Elapsed time | Calendar time from request to ready output. |
| Waiting time | Time spent waiting for permissions, environments, reviews, or dependencies. |
| Rework effort | Rework effort caused by unclear requirements, bad data, or unstable environments. |
| Blocked time | Duration work is blocked and root causes. |
| Environment utilization | Environment usage relative to allocated time. |
| Test maintenance effort | Effort spent maintaining tests, fixtures, and pipelines. |
| Defect detection by phase | Phase where defects are found and severity/impact. |
| Unplanned work ratio | Ratio of unplanned emerging work. |

Do not use utilization metrics to force everyone to be 100% busy. Reserve capacity helps handle unexpected defects, reviews, and cross-team support. The goal is steady workflow and quality evidence, not maximizing allocated hours.

## 13. Work Breakdown and Resource Plan Template

~~~text
Product / Feature Name:
Testing Objective:
Version / Release Milestone:
Test Lead / Owner:

ANALYSIS
- Requirements to clarify:
- Risks and priority levels:
- In scope / out of scope:
- Testing layers:
- Completion criteria:
- Work packages / owner / estimate:
- Dependencies:

PREPARATION
- Environments / infrastructure:
- Artifact version:
- Data / fixtures:
- Accounts / roles / permissions:
- Tools / licenses:
- Secrets / sandbox:
- Readiness criteria:
- Work packages / owner / estimate:

EXECUTION
- Suites / test scope:
- Schedule and concurrency level:
- Evidence to preserve:
- Triage / retest:
- Pass/fail/blocked criteria:
- Work packages / owner / estimate:

MAINTENANCE
- Tests to update:
- Flakiness / test debt:
- Fixtures / environments:
- Documentation / traceability:
- Review cadence:
- Work packages / owner / estimate:

RESOURCE SUMMARY
- Effort by role:
- Effort by phase:
- Elapsed time:
- Capacity / availability calendar:
- Dependencies and critical path:
- Contingency and rationale:
- Infrastructure / tool costs:
- Residual risks:
- Decision / approver:
~~~

### 13.1. Plan Review Checklist

- [ ] Work is broken down across all four phases.
- [ ] Each work package has outputs and an owner.
- [ ] Effort is distinguished from wait time and elapsed time.
- [ ] Resources are described by required skills and permissions.
- [ ] Environments, data, tools, and licenses are accounted for.
- [ ] Dependencies and the critical path are identified.
- [ ] Concurrency aligns with team and environment capacity.
- [ ] Effort is allocated for triage, retest, and defect investigation.
- [ ] Resources are allocated for test and environment maintenance.
- [ ] Contingency is tied to specific uncertainties.
- [ ] Risks from missing resources or reduced scope are documented.
- [ ] A mechanism exists to update the plan when changes occur.

## 14. Common Mistakes

- **Estimating only test run time:** omitting analysis, setup, triage, and maintenance.
- **Equating effort with elapsed time:** ignoring approval and dependency wait times.
- **Assigning by job title instead of skill:** risking missing necessary expertise.
- **Assuming everyone has 100% capacity:** ignoring meetings, support, leave, and other work.
- **Failing to define owners:** letting outputs fall through the cracks between teams.
- **Ignoring environments and data:** leaving tests blocked even when scripts are ready.
- **Skipping cleanup:** letting temporary resources and data accumulate, causing costs and collisions.
- **Omitting triage contingency:** allowing a few complex bugs to delay the entire plan.
- **Using arbitrary contingency:** not knowing which source of uncertainty is covered.
- **Maximizing utilization:** leaving no capacity to react to emergent work.
- **Cutting tests without recording risk:** reducing release decision transparency.
- **Treating maintenance as secondary:** causing the test suite to lose reliability and raise costs over time.

## Conclusion

Breaking work down across analysis, preparation, execution, and maintenance helps the team see all activities required to produce and sustain test evidence. Each phase needs dedicated outputs, owners, skills, environments, data, tools, and estimates. By separating effort from wait time, identifying dependencies, allocating time for triage and maintenance, and aligning resources with risk, the test plan becomes more realistic and supports evidence-based quality decisions.
