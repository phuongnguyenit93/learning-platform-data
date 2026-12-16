# Reproducing or Verifying an Issue in Code Context

## 1. Why Reproduce and Verify a Finding?

Continuous inspection automatically flags potential bugs, code smells, or security risks. When a scanner produces a finding, that output is the starting point for investigation. The team needs to determine whether the finding reflects a real issue in the code version under inspection, which conditions trigger it, and what impact it has on the system.

**Reproducing** means re-creating the conditions necessary to observe the behavior described in the finding. **Verifying** means cross-checking evidence against code, configuration, execution flows, and requirements to decide whether the finding holds true in that specific context.

The two activities are related but not identical:

- A finding can be verified through source and dataflow analysis without running the program.
- A runtime bug can be reproduced via tests or a staging environment even when no scanner reports a finding.
- Failing to reproduce once does not prove a finding is a false positive.
- Reproducing a finding in a test does not automatically indicate the severity of impact in production.

A sound process helps teams avoid two mistakes: modifying code based on an unexamined alert, or closing an alert prematurely just because it has not been reproduced yet. The goal is an evidence-backed conclusion tied to the exact commit and operational context.

## 2. Readings Findings Together with Metadata

Before attempting to reproduce, read all metadata of the finding rather than looking only at the title and severity.

| Field | Meaning and questions to check |
|---|---|
| Finding ID | Reference identifier to track the same detection across analysis runs |
| Rule ID and description | What code pattern or behavior is the scanner looking for? |
| Project, branch, commit | Does the finding belong to the right repository and revision under review? |
| File and location | Which line or code block is flagged? Does the location still match the current source? |
| Data flow / trace | How did the scanner infer the path from the data source to the sensitive operation? |
| Severity | How does the tool classify severity? |
| Confidence | How certain is the detection evidence if the scanner provides this field? |
| Profile and scanner version | Which rules are active, and which analyzer version ran? |
| Baseline / new code | Is the finding new, pre-existing, or introduced after a rule change? |
| Remediation guidance | What change does the scanner suggest, and does it fit the project architecture? |

Line positions can shift after code edits. If a finding came from an earlier commit, inspect the diff or check out that exact commit to avoid analyzing the wrong snippet in the current code.

Also distinguish severity, confidence, and priority. Severity is the tool's classification; confidence reflects detection certainty; priority is the team's handling decision after considering exposure, triggerability, impact, and business requirements.

## 3. Pinpointing the Exact Version and Code Scope

A finding can only be verified reliably when the team knows precisely where it came from.

First, record:

- Repository and project key.
- Analyzed branch, pull request, and commit SHA.
- File, module, and finding location.
- Analysis timestamp.
- Scanner version, rule set, or relevant quality profile.
- Build tool, runtime, and dependency versions if reproduction is needed.
- Exclusions configuration and scanned file scope.

If the finding appeared in a PR, confirm the scanner analyzed the right PR commit and target branch. If the branch was rebased or files changed, an older finding may no longer map directly to current lines.

Do not conclude a finding disappeared simply because it is no longer at the old line number. Search by Finding ID, rule, file, and relevant logic; then re-run analysis on the new commit to determine its current status.

## 4. Reading the Detection Path and Understanding the Rule

For static analysis findings, scanners typically provide a rule, location, and sometimes a data flow or trace. Read the rule description to understand what triggers the alert.

Helpful questions:

1. Is the rule looking for a logic bug, unmaintainable structure, or security weakness?
2. What is the rule's trigger condition?
3. Which source, sink, or control branch did the scanner identify?
4. Is there a safe API, validation, or sanitizer along the data path?
5. Does the rule understand the project's framework, wrappers, or internal helpers?
6. Are valid exceptions documented in the rule reference?

Do not infer behavior from the rule name alone. Two similarly named rules may check different conditions. Read the description and examples for the exact rule/version when available in the finding or tool documentation.

## 5. Verifying Source Code Context

### 5.1. Read Enough Context Around the Finding

Do not look at only the highlighted line. Read:

- The function or method containing the finding.
- Callers into and callees from that location.
- Data types and input validation checks.
- Classes or modules responsible for the behavior.
- Exception handling and error paths.
- Configuration or feature flags that can alter behavior.
- Related tests and how callers use the result.

A line may look dangerous in isolation while being guarded by an invariant in the calling layer. Conversely, an apparently safe helper might be invoked with untrusted data from another endpoint.

### 5.2. Determine Whether Data Is Trustworthy

For findings involving injection, path traversal, or data handling, identify the data source:

- User requests.
- Uploaded files or imported content.
- Messages from queues.
- Data from databases.
- Deployment configuration.
- External APIs or services.
- Internally generated and already validated data.

Do not label data as trusted merely because it comes from an internal service. Know where that service can receive untrusted data and where boundary validation occurs.

### 5.3. Check Validation and Safe APIs

If a finding claims data is unchecked before reaching a sink, look for corresponding validation or protective APIs. Assess whether the validation matches the context.

Examples:

- SQL should use parameterized queries rather than input string concatenation.
- HTML output must be encoded for the exact context.
- File paths must be canonicalized and verified to reside within an allowed directory.
- Outbound request target URLs must be controlled under SSRF policy.
- Authorization checks must evaluate the right principal and resource, not merely whether the user is logged in.

A generic character filter does not protect every sink. Verification must be grounded in the specific API and threat model.

## 6. Verifying Configuration and Runtime Conditions

Not every finding can be decided from source alone. Behavior may depend on configuration or the execution environment.

Check relevant factors:

- Environment variables and runtime configuration.
- Feature flags and startup arguments.
- Permissions of the process, service account, or container.
- Runtime, framework, and dependency versions.
- Database schema, transactions, and input data.
- Network routes, proxies, and service access permissions.
- Concurrency, timeouts, retries, and execution schedules.
- Build or profile settings that differ between CI and production.

If an issue occurs only under a specific configuration, document that condition explicitly. Do not use local default settings to conclude production is unaffected.

When comparing environments, record differences that can alter behavior. A local reproduction is only meaningful when the team knows how closely that environment matches the affected environment.

## 7. Preparing a Safe and Repeatable Reproduction Environment

A good reproduction environment controls code version, data, configuration, and dependencies.

Before running:

1. Check out the exact commit or create a test worktree/branch from it.
2. Install the matching runtime, build tool, and dependency versions.
3. Use a test configuration matching the condition described by the finding.
4. Prepare synthetic or sanitized data.
5. Isolate connections to external services if tests could cause side effects.
6. Record the command run, required environment variables, and tool versions.
7. Define expected behavior and observable signals upfront.

For security findings, test only in authorized and controlled environments. Do not use sensitive production data or perform destructive actions to prove an alert. Use test fixtures, mock services, or isolated containers to verify conditions without affecting real systems.

If safe local reproduction is impossible, use alternative verification methods such as code review, isolated unit tests, an approved staging environment, or evidence from logs stripped of sensitive data.

## 8. Designing Verifiable Reproduction Steps

A good reproduction should be specific enough for someone else to repeat.

Specify:

- **Initial conditions:** code version, configuration, data, and system state.
- **Action:** test, simulated request, or command executed.
- **Expected result:** correct behavior per requirements or invariants.
- **Observed result:** what actually happened, including exceptions, responses, logs, or assertions.
- **Repeatability:** does the outcome occur consistently across multiple runs?
- **Limitations:** how does the test environment differ from production?

Example record template:

~~~text
Finding:
  Rule: input data may enter a dynamic query
  Commit: <analyzed commit>

Conditions:
  Use isolated test database
  Create fixture with special-character input value

Action:
  Run tests for the relevant repository/service

Expected:
  Data is treated as a value, without altering query structure

Observed:
  Record assertions, exceptions, or query outcome

Conclusion:
  Confirmed / False positive / Needs investigation
~~~

This template is a documentation structure, not an exploit script. For each finding, use tests or actions appropriate to the behavior under test.

## 9. Distinguishing Bug Reproduction from Static Finding Verification

### 9.1. Findings Verifiable via Static Analysis

Some findings describe data paths or code structures that can be proven directly from source. For instance, an untrusted parameter concatenated into a SQL query without a parameterized API. A reviewer can trace source and sink, inspect wrappers, and verify the condition without executing a live payload.

### 9.2. Findings Requiring Runtime Testing

Timing- or environment-dependent issues often require tests:

- Bugs triggered only when two requests execute concurrently.
- Retries causing duplicate side effects.
- Incorrect timeouts or exception handling.
- Permission configurations causing a branch to behave differently.
- Boundary data causing miscalculations.
- Resources not released after a processing cycle.

In these cases, create controlled tests, document conditions clearly, and inspect outcomes.

### 9.3. Combining Multiple Evidence Sources

A reliable conclusion can combine:

- Static analysis traces.
- Unit and integration tests.
- Build logs and configuration.
- Architecture and API contract reviews.
- Safely sanitized staging/production logs or metrics.
- Dependency advisories or vendor documentation.
- Change history and previous fixes.

Not every finding requires all sources. Select sufficient evidence to answer the specific risk question.

## 10. Classifying Verification Outcomes

After investigating, pick a status reflecting the true level of evidence.

| Outcome | When to use | Action |
|---|---|---|
| Confirmed | Evidence shows the issue exists in the context under review | Assign an owner, assess impact, and create a remediation plan |
| False positive | Proven the rule's condition is wrong or the data path is fully protected | Record specific rationale and exception scope |
| Needs investigation | Missing source, config, data, or access needed to conclude | Record missing evidence and who must provide it |
| Not reproducible | Tried under recorded conditions but behavior was not observed | Preserve uncertainty; check environment differences and trigger conditions |
| Accepted risk | Issue is real but approved to remain unfixed within a defined scope/timeframe | Record approver, mitigations, and review date |
| Fixed, pending verification | Code or config changed, but re-verification results are not yet available | Run tests and scanner on the new commit |
| Verified fixed | New tests or analysis confirm the root cause has been addressed | Close the finding per workflow |

**Not reproducible does not equal false positive.** The test may not have recreated the exact data, configuration, execution order, or system state. Without enough evidence to refute a finding, do not close it as a false alert.

## 11. Assessing Impact in Product Context

Once a finding is substantiated, the team must evaluate real-world impact. Do not rely solely on the scanner-assigned severity.

Consider:

- Is the component exposed to users or external systems?
- What data can flow through the code?
- Which authentication and authorization requirements apply?
- Can the trigger condition occur in normal operation?
- Do consequences affect confidentiality, integrity, availability, or business correctness?
- Are existing mitigations actively in place?
- Does the issue affect one request, one tenant, or the entire service?
- Can the issue be detected or recovered if it occurs?

For example, an authorization bug in a public endpoint requires different prioritization than a style alert in an internal script. Ultimately, priority must rest on evidence and organizational policy.

## 12. Verifying After a Fix

Changing code does not automatically mean a finding is resolved. Re-verify the root cause and ensure intended behavior remains intact.

A post-fix verification flow:

1. Identify the root cause the change intends to address.
2. Add or update tests reproducing the prior failure condition.
3. Run relevant tests on the new commit.
4. Run the build and appropriate regression checks.
5. Re-run the scanner with the appropriate profile and scope.
6. Confirm the finding disappeared or its status updated properly.
7. Check for any new findings introduced by refactoring.
8. Record the fix commit, test run, and analysis ID as evidence.

If the finding disappears, still verify it disappeared because the root cause was fixed rather than because the file was excluded, the rule was disabled, or the scanner failed to analyze the module.

For issues reproducible via tests, keep regression tests to prevent recurrence. For false positives, record the rationale and suppression scope so others can re-evaluate when code or rules change.

## 13. Example: Verifying an Access Control Alert

Suppose a scanner flags an order-lookup endpoint as potentially missing an ownership check.

### Step 1: Read the Finding

Identify the file, method, rule, commit, and call path from request to data read. Understand that the scanner suspects the request ID is used directly without verifying the caller's access rights.

### Step 2: Read Context

Inspect the controller, service, repository, and middleware. Locate whether authorization checks live in the endpoint, service, or a shared layer. Do not assume middleware protects the route just because it is declared elsewhere; verify the actual configuration applied to that route.

### Step 3: Create Controlled Tests

Use a test database with two accounts and synthetic orders. Verify:

- A user is allowed to read their own orders.
- A user is denied reading orders belonging to another account.
- Requests without a valid principal are rejected.
- Admin or support privileges follow policy.

Tests use only synthetic data and an isolated environment.

### Step 4: Compare Outcomes

If the second user can read an order they do not own, the finding is confirmed. If the service reliably enforces ownership via a policy guaranteed to run before querying data, prove it via the call path, tests, and configuration; the finding can then be assessed as a false positive within that specific scope.

### Step 5: Fix and Verify

If the issue exists, place the ownership check at a boundary that ensures every caller complies with policy. Re-run the tests above, regression tests, and the scanner. Close the finding only with fresh evidence.

## 14. Example: A Finding Not Immediately Reproducible

Suppose a scanner flags a bug that can occur when two workers process the same record concurrently. A developer runs standard unit tests repeatedly without seeing the bug.

Do not close the finding immediately. Examine:

1. Do the tests run two workers concurrently, or only sequentially?
2. Do they operate on the same record and initial state?
3. Does the test database have the same transaction/isolation settings as the target environment?
4. Are there locks or retries in production that tests omit?
5. Which shared mutable state is the scanner warning about?
6. Can a concurrency test with barriers/latches control execution order deterministically?

If still unreproducible, document the conditions tried and remaining limitations. Concurrency design review, transaction inspection, or staging telemetry may be needed. The right conclusion here is Needs investigation or Not reproducible with evidence—not automatically False positive.

## 15. Handling Environment- or Dependency-Dependent Findings

Some findings cannot be reproduced if the local environment uses different dependency versions or configurations.

Verify:

- Do the lockfile or dependency tree match the analyzed version?
- Do runtime and framework match the required major/minor versions?
- Are feature flags or security configurations enabled as in the target environment?
- Does the deployed artifact include that dependency?
- Which actual versions and features does the advisory apply to?
- Does the finding come from vendored code, generated code, or build-fetched packages?

For dependency vulnerabilities, version verification can use the lockfile, SBOM, and artifact manifest; read the advisory to understand the affected range and conditions. There is no need to actively trigger an exploit if version and advisory data suffice to confirm the affected component.

If the dependency exists only in test scope and is not packaged, record that alongside build evidence. Do not claim zero risk merely because the package is not invoked in one specific test.

## 16. Managing Unreproducible or Insufficiently Evidenced Findings

For inconclusive findings, the ticket must show what has been tried and what is still missing.

Record:

- Finding ID, rule, and initial commit.
- Current commit and inspected code locations.
- Environment, runtime, dependencies, and configuration used.
- Reproduction steps executed.
- Expected and observed results.
- Referenced tests or logs.
- Conditions that could not be simulated.
- Person or team needed to supply further evidence.
- Next review date.

Do not write a vague “cannot reproduce” and close the finding. Documenting limitations helps others continue investigating without repeating steps already taken.

If the team decides to accept risk temporarily, require an authorized approver, rationale, mitigations, applicable scope, and review date. Accepted risk does not mean the issue has been fixed.

## 17. Common Pitfalls

| Pitfall | Why it is unreliable | Proper approach |
|---|---|---|
| Reading only the highlighted line | Misses callers, validation, and surrounding configuration | Trace the full flow and relevant boundaries |
| Reproducing on a different commit | Behavior may have changed | Check out the exact commit and record the SHA |
| Closing as false positive when unreproducible | Trigger conditions may not have been recreated | Record Not reproducible or Needs investigation |
| Testing with production data | Risks side effects or exposing sensitive data | Use synthetic fixtures and isolated environments |
| Fixing just enough to silence the scanner | Rules may be disabled or files excluded while root cause remains | Verify root cause and run regression tests |
| Relying solely on severity | Ignores exposure, triggerability, and impact | Assess in product context |
| Not recording reproduction steps | Others cannot re-verify | Record concrete conditions, actions, and results |
| Closing immediately after pushing a fix commit | Unproven that the change resolves the issue | Run tests and scanner on the new commit |
| Broadly suppressing a rule | Can hide future findings | Narrow exceptions by location and rationale |

## 18. Finding Reproduction and Verification Checklist

### Before Reproducing

- [ ] Finding ID, rule ID, and accurate description are available.
- [ ] Project, branch, commit SHA, and source location are identified.
- [ ] Data flow, trace, and remediation guidance have been read if available.
- [ ] Scanner version, profile, and relevant configuration are recorded.
- [ ] Required runtime, dependencies, and environmental conditions are identified.
- [ ] Synthetic data and a safe environment are prepared.

### During Verification

- [ ] Callers, callees, validation, exception paths, and relevant configuration have been read.
- [ ] Source, sink, and trust boundaries are identified for data-related findings.
- [ ] Initial conditions, actions, expected results, and actual results are recorded.
- [ ] Static evidence is distinguished from runtime evidence.
- [ ] Limitations are recorded if reproduction was not yet achieved.
- [ ] Exposure, triggerability, and impact have been evaluated.

### After Handling

- [ ] Finding is classified with clear rationale.
- [ ] Confirmed findings have an owner and remediation plan.
- [ ] False positives have evidence and narrow exceptions.
- [ ] Accepted risks have approval, mitigations, and a review deadline.
- [ ] Regression tests and scanner have run on the new commit after fixing.
- [ ] Confirmed the finding disappeared because the cause was fixed, not due to scope changes.
- [ ] Test runs, commits, and analyses are saved as evidence.

## 19. Conclusion

Reproducing and verifying a finding turns an automated alert into a substantiated conclusion. Teams need to pinpoint the exact commit, understand the rule and data path, inspect source and configuration, create a safe reproduction environment, and record repeatable outcomes.

An unreproducible finding is not automatically a false positive; a reproduced finding still needs impact evaluation in product context. After fixing, re-run tests and analysis to prove the root cause has been addressed. When every decision carries clear evidence, ownership, and status, continuous inspection enables teams to handle alerts consistently and improve code quality across every commit, pull request, and CI cycle.
