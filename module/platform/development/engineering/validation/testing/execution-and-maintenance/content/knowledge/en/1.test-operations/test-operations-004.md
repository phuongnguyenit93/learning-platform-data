# Roles of Testers, Developers, and CI Systems

A product achieves quality when requirements are understood correctly, software is built in a controlled manner, risks are verified with evidence, and results are repeatable. Testers, developers, and Continuous Integration (CI) systems all participate in that process, each contributing in a different way.

Testers help the team determine what needs to be verified, design how to check it, and evaluate the results. Developers build the software, test the code they write, analyze bug causes, and fix bugs. CI automatically executes configured steps on every change, records results, and provides a consistent signal to the team. Quality is a shared responsibility; no single role can completely replace the other two.

In test operations, this collaboration must span preparing environments, data, and configuration; executing tests; collecting evidence; analyzing failures; managing defects; regression testing; and maintaining the test suite. The goal is to let the team know precisely which version was tested, under what conditions, with which test suite, and with what results.

## Learning Outcomes

After this lesson, learners can:

- Distinguish the core responsibilities of testers, developers, and CI systems.
- Describe how the three parties collaborate from clarifying requirements to verifying bug fixes.
- Identify the information needed to reproduce and analyze a failed test run.
- Explain why CI supports quality control but does not by itself prove the product is bug-free.
- Recognize responsibilities for test suite maintenance and handling flaky tests.

## Quality Is a Shared Responsibility

Testing is not a stage that only begins after developers finish a feature. Risks can be spotted as early as requirements analysis: unclear acceptance criteria, undefined boundary cases, unspecified input data, or unready integration environments. If the team waits until the end of the cycle to test, the cost of finding root causes and fixing them typically rises.

The three roles collaborate throughout the lifecycle of a change:

1. **Clarify expectations:** the team aligns on requirements, acceptance criteria, risks, and test conditions.
2. **Build and prepare:** developers write code and appropriate tests; testers prepare strategy, environments, data, and configuration; the team puts automatable steps into the pipeline.
3. **Execute and evaluate:** CI runs configured steps; developers and testers review results, classify bugs, and add checks as needed.
4. **Verify and maintain:** the team verifies fixes, runs regression, saves evidence, and updates the test suite so future runs remain reliable.

CI can automate part of the workflow, but decisions regarding acceptable risk levels, meaning of results, and remediation paths still require human accountability.

## Role of the Tester

The tester (or QA engineer) focuses on providing reliable information about product behavior. The job is not limited to running test cases and logging pass or fail. Testers must understand the feature's purpose, think about how users and other systems interact with it, and choose checks suited to the risks.

### Clarifying Requirements and Risks

Testers read requirements, acceptance criteria, designs, and related changes to uncover ambiguities or contradictions. Useful questions include:

- What are valid and invalid inputs?
- Are there limits on quantity, length, access permissions, or states to test?
- When a dependent service fails to respond, how must the system handle it?
- Which data is sensitive or needs protection in logs and reports?
- Which existing flows might be affected by the change?

Testers discuss these questions with developers, business analysts, and stakeholders before they become implicit assumptions in code or test cases.

### Test Design

From requirements and risks, testers select appropriate test levels, techniques, and data. They may combine:

- Functional testing for main and alternative flows.
- Boundary value testing, equivalence partitioning, and condition combinations.
- Integration testing between components or services.
- Regression testing for previously working behaviors.
- Exploratory testing to uncover issues scripted scenarios do not cover.
- Non-functional testing such as performance, accessibility, security, or reliability when within requirement scope.

Not every scenario needs automation. Stable, frequently repeated flows with deterministic outcomes are usually suited for automation. Exploratory testing, user experience evaluation, or situations requiring human judgment still play distinct roles.

### Preparing Environments, Data, and Configuration

A test result is only meaningful when execution conditions are well known. Testers coordinate with development and operations teams to identify:

- Application version, dependent services, and build to test.
- Environment-specific configurations, configuration variables, and feature flags.
- Accounts, permissions, input data, and initial data state.
- Required mock services or external systems.
- How to clean up, restore, or recreate data between runs.

Test data needs to represent important scenarios while being managed securely. Do not put secrets, real personal data, or credentials into source code, logs, or reports. If data resembling production structure is needed, teams should use synthetic or properly anonymized data per regulations.

### Execution, Evidence Collection, and Reporting

When running tests, testers record actual results, compare them with expected results, and save sufficient evidence for others to verify. Evidence can include logs, screenshots, sanitized requests/responses, automated reports, traces, or version metadata.

A useful failure report typically states:

- Test ID or scenario name and test objective.
- Environment, build version, configuration, and run timestamp.
- Data or initial state needed to reproduce.
- Execution steps, expected result, and actual result.
- Logs, screenshots, or links to related artifacts.
- Reproduction frequency and observed scope of impact.

Testers need to distinguish product bugs from environment, data, configuration, or test case errors. If evidence is insufficient to conclude, the report should state the uncertainty and suggest next verification steps.

### Defect Management and Regression Testing

When a bug is found, testers create an actionable defect, collaborate on severity triage, and confirm resolution. Once developers supply a fix, testers retest the failing scenario and then evaluate related flows to detect unintended side effects.

Regression testing should be based on impact scope and risk, rather than rerunning only the single failed test case. Testers also monitor the test suite: removing outdated scenarios, updating data and expectations, investigating flaky tests, and keeping results reflective of product behavior.

## Role of the Developer

The developer is responsible for building and maintaining the software. Quality responsibility starts during analysis and implementation of changes, rather than being handed off entirely to testers at the end of the process.

### Building Testable Code

Developers clarify technical requirements, identify impact on related components, and implement behavior per agreed criteria. Code should have an understandable structure, clear error handling, sufficient diagnostic logs, and testable integration points. Testable design helps the team locate root causes when bugs occur and reduces reliance on hard-to-repeat manual actions.

### Testing Their Own Code

Developers are typically primarily responsible for:

- Unit tests for small logic and key conditional branches.
- Component or integration tests at boundaries impacted by the change.
- Verifying error handling, boundary values, and invalid inputs.
- Running static checks, formatting, code analysis, or security scans mandated by the project.
- Updating tests when changing behavior or fixing bugs.

Low-level tests usually run fast and help isolate root causes. However, they do not completely replace UI testing, integration with real services, or end-to-end behavior evaluation.

### Analyzing and Fixing Bugs

When CI or testers report a failure, developers inspect logs, traces, recent changes, data, and the execution environment. After identifying the root cause, developers fix the code and add or adjust tests to prevent similar bugs from recurring.

A good fix requires corresponding evidence: pre-fix tests reproducing the bug, post-fix tests confirming correct behavior, and appropriate regression checks all passing. If a failure stems from an environment or inaccurate test, developers collaborate with the owner to fix configuration or scripts rather than unnecessarily altering product code.

### Collaboration and Providing Observability

Developers need to communicate early when requirements or designs impact testability. They also need to provide information on changes, feature flags, data migrations, dependencies, and how to toggle new behaviors. Logs and error messages should be useful enough for diagnosis without exposing sensitive data.

During code reviews, developers can also inspect test quality: whether tests verify important behaviors, whether they depend on execution order, whether they use shared data prone to conflicts, and whether they fail clearly when expected conditions are not met.

## Role of the CI System

Continuous Integration (CI) is the automated process of receiving code changes, building, and executing configured verification steps. CI is typically triggered on commits, pull requests, or events per project conventions. The system may run on build servers, containers, or ephemeral execution environments.

CI is an execution and recording mechanism. It does not fully understand the business meaning of every result on its own, does not guarantee the test suite covers every risk, and cannot conclude a product is bug-free just because a pipeline is green.

### Standardizing Execution Conditions

Pipelines should explicitly declare tool versions, dependency installation, configurations, dependent services, and test data creation. The more consistent the environment across runs, the easier it is for the team to separate software-change errors from environment-difference errors.

A run must link to its commit ID, build, test suite version, and relevant configuration. If a pipeline uses shared data or services, conflicts must be controlled and state restoration mechanisms provided. Secrets like tokens or passwords must be stored in an appropriate secret management system and granted only to jobs that need them.

### Executing Verification Steps

A typical pipeline may include:

1. Checking out source code at the revision to test.
2. Installing dependencies and validating configuration.
3. Compiling or packaging the application.
4. Running static analysis and unit tests.
5. Initializing services, environments, and data required for integration tests.
6. Running integration or end-to-end tests per project policy.
7. Collecting logs, reports, results, and artifacts.
8. Evaluating pass/fail conditions and publishing status to the team.

Not every pipeline needs every step on every run. Teams can separate fast checks per change from deeper checks on schedules or pre-release. Policies must specify which steps are mandatory, which can run in parallel, and which conditions block merging or releasing.

### Reporting and Creating Traceability

CI should store results in a way others can easily find and cross-reference. A useful report shows revision, build, job, executed tests, passed/failed/skipped counts, duration, and links to logs or artifacts. When a test fails, retain enough details to investigate after the job finishes.

Pipeline status is a decision-support signal. The team must read failure causes and test scope before deciding to proceed, retry, or block a change. Automated retries can help identify some flaky failures, but they should not silently convert a frequently failing test into a passing status without investigation.

### Limitations of CI

CI only runs what the team has configured. A passing pipeline can still miss bugs due to missing tests, unrepresentative data, environments differing from production, skipped checks, or incomplete acceptance criteria. Conversely, a failing pipeline does not necessarily prove product code is wrong: the cause could be infrastructure, dependencies, data, configuration, or buggy tests.

Therefore, CI must go hand in hand with good test design, result review, and human ownership. A reliable pipeline must be understandable, traceable, and maintained as part of the product.

## How the Three Roles Collaborate

The table below describes typical responsibilities. In practice, one person may hold multiple roles in smaller teams; what matters is that every responsibility still has a clear owner and output.

| Activity | Tester | Developer | CI System |
|---|---|---|---|
| Clarify requirements | Analyze risks, propose scenarios and test criteria | Clarify feasibility, technical impact, and implementation | Does not clarify requirements; can verify encoded rules |
| Test design | Define scope, test levels, data, and expectations | Design code/component-level tests, support testability | Provides execution runtime for configured checks |
| Preparation | Define required environment, data, and configuration | Provide builds, migrations, configuration, and service setup | Automatically provisions environments/jobs and loads supplied configs |
| Execution | Run appropriate tests, verify results and exploratory scenarios | Run code-level tests, investigate failures | Executes pipeline per trigger and saves statuses |
| Bug analysis | Provide reproduction steps, expectations, and evidence | Analyze root cause in code or integration | Provides logs, reports, artifacts, and job details |
| Fix and verify | Retest bugs and run risk-based regression | Fix root cause, add or update tests | Reruns configured steps on the new revision |
| Maintenance | Review suitability and reliability of test suite | Maintain code tests, tooling, and observability | Maintain pipelines, runners, dependencies, and artifact storage |

The collaboration flow can be visualized as follows:

~~~mermaid
flowchart TD
    A["Align on requirements and risks"] --> B["Design tests and implementation approach"]
    B --> C["Developers build code and tests"]
    B --> D["Testers prepare environment, data, and scenarios"]
    C --> E["CI builds and runs checks"]
    D --> F["Manual / exploratory testing as needed"]
    E --> G["Evaluate results and evidence"]
    F --> G
    G --> H{"Are there failures to handle?"}
    H -->|Yes| I["Classify: product, environment, data, or test"]
    I --> J["Fix root cause and update tests"]
    J --> E
    H -->|No| K["Review residual risks and decide next step"]
~~~

The diagram illustrates a collaborative loop, not a strictly sequential process required in every project. Many activities can run in parallel; teams need to agree on handoff points and required evidence.

## Practical Example: Testing a Promo Code Feature

Suppose the team adds a feature to apply promo codes to orders. A code is only valid when unexpired, meeting minimum order value, matching the eligible customer group, and within usage limits.

**Testers** clarify rules and boundary cases: expired code, order one unit below the threshold, exhausted code usage, ineligible customer, submitting two codes together, and repeated apply requests. Testers prepare isolated accounts and order data per scenario, document expected results, and select appropriate cases for UI and integration testing.

**Developers** implement code validation and total recalculation. They write unit tests for expiration dates, order thresholds, and usage limits; they write integration tests confirming order data and promotion services coordinate properly. When discovering two concurrent requests could exceed usage limits, developers adjust transaction handling and add tests for race conditions.

**CI** builds the new revision and runs configured static checks, unit tests, and integration tests. Jobs prepare promotion data in the test environment and archive reports and logs. If a test fails, CI pinpoints the test and revision for investigation. Testers determine the affected behavior scope; developers analyze root cause and fix the code.

After fixing, the team reruns the bug-reproducing test and regression tests for pricing, payment, and order history. Even if the pipeline passes, if concurrency scenarios or UI behavior have not been verified yet, the team still evaluates those risks before concluding test scope is complete.

This example shows each role produces a distinct type of evidence: testers provide evidence of behavior against requirements; developers provide code- and component-level evidence; CI provides evidence that configured steps ran on a specific revision.

## Failure Analysis and Defect Management

When a test fails, the team should classify the cause before deciding what to fix. A practical classification includes:

| Cause Category | Common Symptoms | Handling Approach |
|---|---|---|
| Product bug | Actual result differs from requirements and reproduces under defined conditions | Create defect, assess impact, fix code, and add tests |
| Environment or infrastructure error | Service unavailable, runner out of resources, network or dependency failure | Restore environment, record impact, and rerun when stable |
| Data or configuration error | Missing records, wrong permissions, incorrect feature flags or config variables | Fix preparation steps, create reproducible data, and note used config |
| Test bug | Outdated expectations, broken selectors, improper timing sync, or order dependency | Fix test, clarify expectations, and verify stability |
| Insufficient information | Missing logs, revision, or initial state to reproduce | Collect more evidence before drawing conclusions |

A good defect allows the assignee to start investigating immediately. The title should describe the observed behavior; the body needs environment, revision, data, reproduction steps, expected result, actual result, and evidence. Severity should reflect impact on users, data, security, or business operations; fix priority may also depend on release timing and resources.

Teams should agree on a defect lifecycle, e.g., **New → Triaged → In Progress → Ready for Verification → Closed**. If a bug cannot be reproduced or is not a product bug, document the reason and evidence clearly to avoid ambiguous closures. If it resurfaces after closing, link to the old defect to retain history and avoid fragmented information.

## Regression Testing and Test Suite Maintenance

Regression testing confirms that new changes do not break previously working behavior. Regression scope is selected based on:

- Changed components and business flows.
- Dependent components or components sharing data.
- Defect history and frequently bug-prone areas.
- Impact severity if behavior breaks.
- Available execution time and resources.

The test suite should be treated as a software asset. Testers and developers jointly review outdated tests, duplicate tests, shared data, order dependencies, and execution times. CI provides execution metrics and stable run environments for the team to monitor suite health.

A test has value when it verifies critical behavior, gives clear results, is reproducible, and catches unexpected changes. Increasing test count without managing quality can slow down pipelines and generate noisy signals.

## Flaky Tests and How to Handle Them

A flaky test is a test that can pass or fail across runs even though code and related conditions have not meaningfully changed. This phenomenon erodes trust in CI: teams may ignore real warnings or waste time rerunning repeatedly.

Common causes include:

- Relying on fixed wait times, network latency, or execution order.
- Shared data modified by other jobs.
- Not waiting properly for asynchronous conditions.
- Unstable dependent services or resource-starved environments.
- Tests retaining state between runs.
- Expectations overly sensitive to dynamic content or unguaranteed ordering.

When detecting a flaky test, the team should preserve logs and run history, find the fluctuating condition, and fix the root cause. For example, instead of sleeping a fixed duration, wait for a specific condition with a reasonable timeout; instead of sharing one account, give each job isolated data. If a test must be temporarily quarantined to protect pipeline signal, record an owner, reason, and remediation plan; quarantined tests must not be treated as passing.

Automatic retries can help determine if a failure repeats, but they are not a fix for flaky tests. Reports must keep both the initial failure and retry outcomes so readers see the instability.

## Metrics for Evaluating Testing Activities

Teams can track several metrics to locate bottlenecks and trends:

- Pass, fail, and skipped test rates and execution duration.
- Flaky test rate and retry counts.
- Time from detection to defect triage and resolution.
- Post-release escaped defects and related areas.
- Rate of pipeline failures caused by product, tests, environment, or infrastructure.

Never use a single metric as a measure of individual or team quality. For example, a high pass rate may stem from lacking suite coverage; low defect counts may mean insufficient testing depth; short pipeline runtimes may be achieved by skipping critical checks. Metrics must be interpreted alongside context, trends, and concrete evidence.

## Collaboration Patterns That Cause Problems

- **Shifting all quality responsibility to testers:** developers do little testing on their code, so bugs are caught late and are hard to isolate.
- **Trusting only CI's green status:** pipelines cannot verify requirements not turned into tests or unconfigured steps.
- **Reporting bugs without enough info:** assignees have to ask back for environment, data, and reproduction steps, slowing down resolution.
- **Retrying until passing:** unstable failures are hidden and pipeline signals lose credibility.
- **Uncontrolled shared data:** runs interfere with each other, making results unreproducible.
- **Ignoring suite maintenance:** outdated, slow, or duplicate tests cause the team to lose confidence and look for ways to disable them.
- **Changing tests just to make CI green:** if expectations are altered without checking requirements, tests can legitimize product bugs.

To avoid these pitfalls, teams must agree on owners per step, success criteria, evidence storage, and failure-handling processes. When requirements or architectures change, related tests and pipelines must also be reviewed and updated.

## Collaboration Checklist Before Completing a Change

- [ ] Requirements and acceptance criteria are clear, including key boundary cases.
- [ ] Risks and test scope have been agreed upon.
- [ ] Changed code has tests at appropriate levels.
- [ ] Environments, data, and configurations are reproducible.
- [ ] Pipeline runs on the right revision and executes mandatory steps.
- [ ] Results, logs, and artifacts are saved with traceability details.
- [ ] All failures are classified; defects contain sufficient details for resolution.
- [ ] Fixes are retested and regression-checked per impact scope.
- [ ] Flaky or quarantined tests have owners and remediation plans.
- [ ] The team has reviewed residual risks before deciding next steps.

## Conclusion

Testers are responsible for clarifying risks, designing, and evaluating tests with evidence. Developers are responsible for building testable software, verifying the code they change, and resolving bug root causes. CI executes automated processes consistently while archiving results for team traceability. When the three roles collaborate early and jointly maintain environments, data, test suites, and pipelines, testing becomes repeatable, analyzable, and far more reliable.
