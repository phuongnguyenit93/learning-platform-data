# JEA command coverage: measuring administrative task coverage in PAM

## 1. What question must JEA coverage answer?

Just Enough Administration (JEA) restricts the administrative actions a person can perform through a PowerShell endpoint configured for a specific task. In the PAM Metrics chapter, **JEA command coverage** helps answer: how many valid administrative tasks can be performed through the JEA interface, with the right resource scope, without exposing extra privileges beyond design?

If an operations team is allowed to restart exactly one application service, seeing the `Restart-Service` command is not enough to prove coverage. We must know whether they can restart the assigned service, whether they are denied when targeting another service, and which configuration version that result belongs to.

For example, an endpoint allows:

- Reading the status of the assigned application service.
- Restarting that service within an approved process.
- Reading the application's operational log group.
- Performing other tasks through scoped administrative functions.

If the endpoint simultaneously allows arbitrary reading of any file under a high-privilege execution identity, the coverage dashboard may still look green while the least-privilege boundary has been broken. Therefore, the number of available commands only describes the exposed surface; it is not a complete measure of JEA control effectiveness.

In this lesson, the formulas and metric names are an illustrative internal measurement design. Do not assume PowerShell or any PAM product provides a single standard built-in metric called "JEA command coverage."

## 2. Distinguishing commands, tasks, and effective privileges

These three concepts are frequently conflated:

| Concept | Example | Role in measurement |
|---|---|---|
| Exposed command | User can invoke `Restart-AppService` | Shows the published administrative interface |
| Administrative task | Restarting the Billing application service in the test environment | The business-meaningful unit for evaluating coverage |
| Effective privilege | Which resources the execution identity can affect, and via which paths | Defines control boundaries and blast radius if configuration or wrapper functions fail |

One command may serve multiple tasks. Conversely, one task may require multiple commands or steps. Counting each cmdlet as one task distorts the denominator whenever engineers split or merge functions.

Also separate the **connecting user** from the **execution identity**. A JEA endpoint can execute actions under a different identity than the caller's account, depending on configuration. Testing must go through the endpoint using the exact authorized account and groups, rather than running commands directly on the server with an administrative account.

The control path to observe is:

```text
Authorized users and groups
    -> specific JEA endpoint
    -> effective role capabilities
    -> exposed commands, parameters, and wrapper functions
    -> scope checks inside the function
    -> execution identity and target resource
    -> result, audit, and evidence
```

True coverage must attach to this entire path. A "command succeeded" result on an admin workstation cannot replace evidence that "an operator in the right role performed the task through the JEA endpoint."

### 2.1. What should not be counted as an administrative task

An endpoint may expose commands used for discovery, formatting output, or session operation. Do not automatically treat every name returned by command discovery as a PAM-protected task.

Similarly, an internal helper function called inside a wrapper is not necessarily an interface users are allowed to invoke directly. Both sides must be tested: valid tasks work, and internal call paths are not unintentionally exposed.

## 3. Choosing the measurement unit before building dashboards

The unit should be a testable **operation contract**, rather than an isolated command name. It can be represented by the attribute tuple:

```text
operation_id
+ user group
+ endpoint
+ environment
+ target resource
+ action
+ allowed conditions and parameters
+ policy version
```

Example of two distinct contracts:

```text
OP-SVC-RESTART:
The AppOps group can restart the Billing service in the test environment
via endpoint AppOps-Test, only using an AppId on the allowlist.

OP-LOG-READ:
The AppOps group can read Billing operational logs within a bounded time window
via endpoint AppOps-Test, without supplying arbitrary file paths.
```

The same function may be enabled in test but not yet deployed in production. Do not extrapolate test-environment test results as production coverage. The measurement team must lock down whether each inventory row represents one environment separately or one task type; that convention must remain stable across periods.

When a task type applies across multiple servers, deployment scope should also be tracked. A passing test on one machine does not prove all identically named endpoints on other machines share the same configuration.

### 3.1. Minimum profile of a contract

| Field | Meaning |
|---|---|
| `operation_id` | Stable ID, unchanged even if the function name changes |
| `owner` | Business owner and scope approver |
| `principal_scope` | Groups or roles allowed to connect |
| `endpoint_scope` | Endpoints, hosts, or host groups in scope |
| `resource_scope` | Resources and environments permitted to be affected |
| `command_surface` | Exposed functions or cmdlets, plus parameter constraints |
| `positive_tests` | Valid cases that must succeed |
| `negative_tests` | Over-privileged cases that must be blocked |
| `risk_weight` | Weight agreed upon prior to the measurement period |
| `evidence_policy` | Required evidence, validity duration, and re-test triggers |
| `policy_version` | Configuration version and wrapper code evaluated |

Without these fields, dashboards easily measure "what currently exists" rather than the gap against approved administrative needs.

## 4. Fixing the denominator with a task catalog

Start from real operational demand: runbooks, support tickets, service catalogs, privileged accounts, and currently used access paths. Then determine which tasks are eligible to move to JEA.

Do not take the list of commands currently open on an endpoint as the entire denominator. That removes every unimplemented task from measurement and can produce 100% from day one.

A measurement period needs:

1. An approved in-scope task catalog.
2. Inclusion, exclusion, and unknown-marking rules.
3. Catalog freeze timestamp and version.
4. Risk classification, environment, and owners.
5. An exception list with justification, approvers, and expiration dates.

Existing tasks not yet surveyed must appear as `UNKNOWN` or in a separate inventory completeness metric. Do not silently drop them from the report.

If a task must use another channel and is accepted as outside JEA scope, record the reason alongside compensating controls. An exception does not turn into a JEA-covered task.

### 4.1. Preventing denominator gaming

Suppose there are 20 tasks in the catalog, of which 12 can be performed via JEA. Moving the remaining 8 tasks into an "other" category without an approved scope change is not a coverage improvement.

When scope legitimately changes, the report should present two views:

- Results on the current catalog, supporting operational decisions.
- Comparison on a common task set across both periods, supporting trend evaluation.

A rate increase caused by narrowing the catalog must be explained differently from an increase caused by safely implementing more tasks.

## 5. Companion metrics that belong together

### 5.1. Functional coverage

Let:

- `N`: number of eligible tasks in the frozen catalog.
- `P`: number of tasks passing all mandatory valid tests across the declared deployment scope.

```text
Functional coverage = P / N × 100%
```

This metric indicates whether operators can do their job through JEA. It does not yet prove that over-privileged behaviors are blocked.

If `N = 0`, the result is `N/A`, accompanied by the reason and inventory status. Do not report 100% for an empty denominator.

### 5.2. Privilege-constrained (safe) coverage

A task counts as safely covered in the measurement period only when all defined conditions are simultaneously met:

```text
SafeCovered(i) =
    FunctionalPass(i)
    AND MandatoryNegativeTestsPass(i)
    AND IntendedRoleBoundaryPass(i)
    AND EvidenceFresh(i)
    AND NoDisqualifyingOpenDefect(i)
```

```text
Safe coverage = number of SafeCovered tasks / N × 100%
```

In this formula:

- `MandatoryNegativeTestsPass` requires all mandatory denial tests for the task to pass.
- `IntendedRoleBoundaryPass` verifies the right groups, right endpoint, and no extra permissions beyond design.
- `EvidenceFresh` requires evidence to still be valid under policy and match the running version.
- `NoDisqualifyingOpenDefect` excludes from the numerator tasks with open defects severe enough to invalidate the conclusion.

This is a verifiable operational definition, not a claim that testing proves absolute security. Finite test suites must always be updated when changes occur or new bypass paths are discovered.

### 5.3. Risk-weighted coverage

If every task carries equal weight, reading status and modifying a critical service contribute equally. Weights `w_i` can be added:

```text
Weighted safe coverage =
    Σ(w_i × SafeCovered(i)) / Σ(w_i) × 100%
```

Where `SafeCovered(i)` equals 1 if passed and 0 if failed. Weights must be agreed before seeing results. Do not lower a task's weight merely because it is failing.

Always publish absolute counts as well. A good weighted ratio does not clearly show that dozens of small tasks still rely on broad administrative rights.

### 5.4. Negative-test pass rate

```text
Negative-test pass rate =
    over-privileged tests properly blocked
    / total mandatory over-privileged tests × 100%
```

This rate complements coverage, but does not replace the task-level requirement that "all mandatory tests pass."

A single test allowing action on an out-of-scope production resource is a critical defect, even if the other 99 tests are blocked. Do not use 99% as justification to accept that defect.

### 5.5. Evidence completeness and deployment verification

Two supporting metrics are often helpful:

```text
Evidence completeness =
    tasks with valid required evidence packages / N × 100%

Deployment verification coverage =
    deployment units with configuration and tests verified per policy
    / total in-scope deployment units × 100%
```

A "deployment unit" can be a server–endpoint pair or another agreed unit. If sampling is used, state the sampling design, generalization limits, and mandatory individual checks.

### 5.6. Observed real-world usage

Coverage reflects the ability to perform tasks via JEA; usage reflects whether operators actually go through that channel.

```text
Observed JEA usage =
    in-scope task executions via JEA
    / total executions of the same task types observed across all channels × 100%
```

The denominator is reliable only when relevant channels are observed. If actions from RDP, other PowerShell sessions, or shared accounts are not yet collected, state the limitation. Do not claim broad admin paths have been eliminated solely from JEA endpoint logs.

## 6. Calculation example: high functional rate can still hide permission defects

An operations team has six tasks in the same locked measurement scope:

| ID | Task | Weight | Valid tests | Mandatory denial tests | Counted as safe |
|---|---|---:|---|---|---|
| OP-01 | Restart application service | 5 | Pass | Pass | Yes |
| OP-02 | Read application service status | 4 | Pass | Pass | Yes |
| OP-03 | Read application operational logs | 4 | Pass | Scope-bypass defect | No |
| OP-04 | Recycle approved application pool | 3 | Fail | Insufficient evidence | No |
| OP-05 | Read application queue depth | 2 | Pass | Pass | Yes |
| OP-06 | Read allowed configuration status | 2 | Pass | Pass | Yes |

Assume tasks marked "Yes" also satisfy role, configuration version, and fresh-evidence requirements.

Results:

```text
Total tasks:                               6
Functionally passing tasks:                5
Safely covered tasks:                      4

Functional coverage:                      5 / 6  = 83.3%
Safe coverage:                            4 / 6  = 66.7%

Total weight:                             5 + 4 + 4 + 3 + 2 + 2 = 20
Functionally passing weight:              5 + 4 + 4 + 2 + 2     = 17
Safely covered weight:                    5 + 4 + 2 + 2         = 13

Weighted functional coverage:             17 / 20 = 85%
Weighted safe coverage:                   13 / 20 = 65%
```

OP-03 reads the needed logs, but one test could also read content outside the authorized application. This is a privilege-boundary defect, not an ordinary missing percentage point of coverage.

If the entire suite had 20 denial tests and 19 passed, the pass rate is 95%. Even so, OP-03 remains excluded from the safe numerator. Depending on defect-handling policy, the endpoint may need restriction or suspension until remediated.

Priority action is fixing the OP-03 scope bypass, followed by completing OP-04. Adding more low-risk read commands does not fix an open privilege defect.

## 7. Test matrix for each JEA task

Each inventory row must link to specific test cases. Checking only `Get-Command` or role capability lists is insufficient: command discovery confirms the interface, not the entire behavior.

### 7.1. Valid (positive) tests

For a service-restart task:

- User belongs to the exact group allowed to connect to the endpoint.
- The published administrative command appears and accepts the expected parameters.
- The allowlisted service is acted upon according to the contract.
- The actual outcome is verified by an appropriate independent observation.
- No changes occur outside the declared target.
- Evidence links the connecting user, session, and action request.

Do not use "did not throw an exception" as the sole criterion. A function might skip the action, return a false success message, or act on the wrong target.

For state-changing actions, use appropriate test environments, preconditions, and recovery plans. The measurement task does not create authorization to run disruptive operations in production.

### 7.2. Denial (negative) tests

| Test category | Example | Result to prove |
|---|---|---|
| Wrong principal | User outside AppOps connects to endpoint | Access is denied per configuration |
| Wrong resource | AppOps requests action on another app | No effect on out-of-scope resources |
| Wrong action | Invoke an unpublished operation | Action cannot be performed |
| Wrong parameter | Use privilege-widening options or out-of-range values | Rejected before causing changes |
| Wrong input form | Pass arrays, wildcards, or non-contract data | Constrained by contract, does not expand target |
| Alternative call path | Call underlying command directly instead of wrapper | Cannot bypass expected checks |
| Wrong environment | Use test endpoint to target production resource | Cannot affect production resources |
| Role mixing | Account belongs simultaneously to multiple role-assigned groups | Effective privilege set still matches design |

Include a scenario in mandatory tests only when it applies to the contract and evaluation criteria are defined. For instance, if a function accepts only `AppId` and takes no path, testing arbitrary paths directly on that interface is not equivalent to testing a function taking `Path`.

"Denied" also needs evidence. If a command fails due to DNS or a stopped service, that is not evidence that parameter controls work.

### 7.3. Separating test statuses clearly

```text
PASS           Meets expected conditions with evidence.
FAIL           Observed behavior violates the contract.
NOT_RUN        Not yet executed.
INCONCLUSIVE   Executed but undetermined, e.g., infrastructure error.
NOT_APPLICABLE Does not apply, with approved justification.
```

`NOT_RUN` and `INCONCLUSIVE` must not be converted into passes. `NOT_APPLICABLE` requires justification; do not use it to exclude every test that is difficult to run.

## 8. Wrappers and parameter constraints directly affect coverage

JEA can publish cmdlets, functions, or other elements depending on configuration. Therefore, the same task must be evaluated against the surface actually exposed.

For a narrow need, an interface like this is usually easier to scope than an arbitrary target parameter:

```powershell
# Illustrative interface contract, not endpoint deployment code.
Restart-AppService -AppId Billing
Get-AppOperationsLog -AppId Billing -WindowMinutes 15
```

In this illustrative design:

- `AppId` is mapped server-side to approved resources.
- Callers do not supply hostnames, execution accounts, or file paths.
- Time windows and result counts are bounded.
- Wrappers do not accept arbitrary script blocks or command strings for execution.
- Underlying commands are not additionally exposed in ways that bypass wrapper constraints.

A narrowly named function that internally passes user strings into an arbitrary command execution mechanism can still expose broad privileges. During measurement, tie results to the wrapper code version; comparing only function names across periods misses this change.

### 8.1. Accounting for role capability combinations

An account's actual permissions depend on all roles applied to it. If an account belongs to multiple groups, the outcome can be broader than tests run with an account in only one group.

At minimum, the matrix should include:

1. Users belonging only to the evaluated role group.
2. Users belonging to group combinations that can occur in practice.
3. Users not granted endpoint access.
4. Cases of group membership changes under grant and revocation workflows.

Execute tests in a fresh session whenever needed to reflect configuration or authentication context changes. Do not treat a pre-existing open session as proof that grant or revocation changes have taken full effect.

### 8.2. Separating JEA defects from execution-identity permission errors

If a command is properly exposed yet fails because the execution identity lacks permission on the service, functional coverage is not met. If the execution identity holds very broad privileges, functional tests may pass while the impact of a wrapper bug becomes severe.

Therefore, a sound improvement plan coordinates both layers: constraining the JEA interface and constraining the execution identity to required permissions. Do not elevate the execution identity to machine-wide admin just to turn all tests green.

## 9. Collecting traceable data and evidence

A result record should enable someone else to verify the conclusion without relying on dashboard screenshots.

Illustrative data model example:

```yaml
measurement:
  scope_id: appops-test
  inventory_version: inventory-12
  policy_version: policy-8
  test_suite_version: suite-6
  measured_at_utc: "2026-11-01T02:00:00Z"

operation:
  id: OP-SVC-RESTART
  endpoint: AppOps-Test
  environment: test
  principal_scope: AppOps-Test-Operators
  resource_scope: Billing
  risk_weight: 5

result:
  functional_pass: true
  mandatory_negative_tests_pass: true
  intended_role_boundary_pass: true
  evidence_fresh: true
  disqualifying_open_defect: false
  positive_tests_passed: 3
  positive_tests_required: 3
  negative_tests_passed: 7
  negative_tests_required: 7

evidence:
  run_id: jea-run-1042
  endpoint_config_digest: sha256-example-config
  role_capability_digest: sha256-example-role
  wrapper_module_digest: sha256-example-module
  test_report_ref: evidence/jea-run-1042/report
  session_record_ref: evidence/jea-run-1042/session
  change_request_ref: CHG-EXAMPLE
```

The digest values in the example are illustrative symbols, not valid checksums. In a real system, use values computed from actual artifacts and document how the effective configuration bundle is determined.

### 9.1. Which evidence must be linked together?

An evidence package may include:

- Test suite identifier and execution timestamp.
- Account or protected identifier of the connecting user, plus applicable groups.
- Host, endpoint, and configuration version.
- Version of the module containing wrapper functions.
- Sanitized test inputs with sensitive data filtered out.
- Expected results, actual results, and test case IDs.
- Configured transcripts, event logs, or audit data.
- Observations confirming resource state before and after the operation.
- Related change tickets or approvals.

Do not assume having a transcript means all required data is present. Detail level and correlation depend on logging settings, execution style, and observation sources. Verify which source actually captures what needs to be proven.

Do not place passwords, tokens, secret contents, or application logs containing sensitive data into metric labels. Store evidence in locations with appropriate access controls, retention policies, and integrity protection.

### 9.2. When does evidence expire?

Record age is not the only determinant of freshness. Evidence can cease to apply immediately when:

- The endpoint or role capability changes.
- Wrapper code, dependent modules, or underlying command behavior change.
- Authorized groups or the execution identity change.
- Target resources, OS permissions, or environments change.
- A privilege bypass path related to a tested case is discovered.

Policy must define which events turn a result `STALE` and which parts require re-testing. Do not set a long expiration window and assume every change inside that window remains covered.

## 10. Computing metrics from the illustrative dataset using PowerShell

The following snippet only computes numbers in memory from the six tasks in the example. It does not connect to endpoints, run administrative commands, or serve as a JEA test suite.

```powershell
$operations = @(
    [pscustomobject]@{ Id = 'OP-01'; Weight = 5; Functional = $true;  Safe = $true  }
    [pscustomobject]@{ Id = 'OP-02'; Weight = 4; Functional = $true;  Safe = $true  }
    [pscustomobject]@{ Id = 'OP-03'; Weight = 4; Functional = $true;  Safe = $false }
    [pscustomobject]@{ Id = 'OP-04'; Weight = 3; Functional = $false; Safe = $false }
    [pscustomobject]@{ Id = 'OP-05'; Weight = 2; Functional = $true;  Safe = $true  }
    [pscustomobject]@{ Id = 'OP-06'; Weight = 2; Functional = $true;  Safe = $true  }
)

$totalCount = $operations.Count
$totalWeight = ($operations | Measure-Object -Property Weight -Sum).Sum

$functionalOps = @($operations | Where-Object { $_.Functional })
$safeOps = @($operations | Where-Object { $_.Safe })

$functionalWeight = ($functionalOps | Measure-Object -Property Weight -Sum).Sum
$safeWeight = ($safeOps | Measure-Object -Property Weight -Sum).Sum

if ($totalCount -eq 0 -or $totalWeight -le 0) {
    throw 'Invalid denominator; must report N/A and check the catalog.'
}

[pscustomobject]@{
    TotalOperations              = $totalCount
    FunctionalOperations         = $functionalOps.Count
    SafeOperations               = $safeOps.Count
    FunctionalCoveragePercent    = [math]::Round(
        100.0 * $functionalOps.Count / $totalCount, 2
    )
    SafeCoveragePercent          = [math]::Round(
        100.0 * $safeOps.Count / $totalCount, 2
    )
    WeightedFunctionalPercent    = [math]::Round(
        100.0 * $functionalWeight / $totalWeight, 2
    )
    WeightedSafePercent          = [math]::Round(
        100.0 * $safeWeight / $totalWeight, 2
    )
}
```

Expected output:

```text
TotalOperations              : 6
FunctionalOperations         : 5
SafeOperations               : 4
FunctionalCoveragePercent    : 83.33
SafeCoveragePercent          : 66.67
WeightedFunctionalPercent    : 85
WeightedSafePercent          : 65
```

In a real pipeline, do not manually enter the `Safe` column to hit reporting targets. This value must be derived from the conditions locked in Section 5.2 and corresponding evidence packages. Also check for duplicate task IDs, valid weights, and missing catalog rows.

Do not take an arithmetic mean of group percentages when denominators differ. To aggregate unweighted coverage, sum the respective numerators and denominators before dividing; when using weights, sum weighted contributions under the same definition.

## 11. Dashboards must lead to decisions

A useful dashboard should show operators percentages, absolute numbers, and reasons for failure.

| Information group | Suggested presentation | Decision supported |
|---|---|---|
| Scope | Catalog version, task count, environment | Understand the denominator and report limits |
| Functionality | Passing tasks / total tasks | Prioritize unserved operational needs |
| Privilege boundary | Safe tasks, denial failures by severity | Remediate or restrict endpoints with privilege defects |
| Weights | Weighted safe coverage | Prioritize high-risk gaps |
| Evidence | Stale, not-run, inconclusive task counts | Schedule re-verification |
| Deployment | Verified endpoints or hosts / in scope | Detect configuration drift |
| Usage | Execution share via JEA vs other admin paths | Identify where broad privileges are still used |
| Exceptions | Exception count and expiration dates | Review extensions or close exceptions |

It should be possible to drill down from a failing task to test cases, evidence, defects, and owners. A chart showing only a percentage line does not tell any team what to do.

### 11.1. Gates matter more than a blanket threshold

Illustrative internal policy example:

```text
- Defect allowing out-of-scope operations exists:
  open an incident and apply restrictions per severity.

- High-risk task lacks mandatory testing:
  do not count as safe; requires a remediation plan with an accountable owner.

- Evidence no longer matches running configuration:
  mark stale and re-verify before restoring the conclusion.

- Coverage drops after a change:
  check regressions, collection errors, and denominator changes.
```

No single percentage threshold suits every organization. Targets must reflect risk, operational demand, and observability quality. A severe privilege defect should not be offset by high scores in low-risk groups.

## 12. Operating a measurement cycle

### Step 1: Lock the scope

Confirm the task catalog, environments, endpoints, authorized principals, and weights. Place unsurveyed fields onto a clarification list.

### Step 2: Map tasks to JEA interfaces

Document which command or wrapper provides the task, which parameters are exposed, and which resources lie in scope. Verify no alternative call path bypasses expected constraints.

### Step 3: Prepare tests

Define valid cases, over-privileged cases, preconditions, observable outcomes, and recovery methods. Determine which cases must run on every endpoint and which can combine configuration evidence with sampling under policy.

### Step 4: Execute with the right principal

Test through the endpoint using an account representing the real role. Use a fresh session when needed to reflect new versions or privilege contexts. Collect results without putting sensitive data into metrics.

### Step 5: Classify results

Separate `FAIL`, `NOT_RUN`, `INCONCLUSIVE`, and `STALE`. Infrastructure errors are not proof of access denial; tasks that run but exceed scope are not safe tasks.

### Step 6: Compute and publish

Compute functional, safe, weighted, evidence, and deployment coverage. Publish numerators, denominators, catalog versions, and exceptions.

### Step 7: Address gaps

Prioritize over-privileged defects first, then resolve missing functionality by risk and operational impact. Assign owners, due dates, and re-verification criteria.

### Step 8: Tie to changes and privilege revocation

After endpoint, group, wrapper, or resource changes, invalidate conclusions that no longer apply and rerun relevant tests. Use results to support standing-privilege reduction roadmaps, but close broad privilege paths only after fully assessing needs, exceptions, and emergency options.

## 13. Common pitfalls

### "Exposing more commands improves coverage"

Exposing more commands can increase operational capability while simultaneously expanding the privileged surface. Count improvements only when they serve cataloged tasks and pass test constraints.

### "If the command appears, the task is supported"

Command discovery does not prove execution permissions on resources, business outcomes, or correctness of parameter constraints. Behavioral testing is required.

### "Positive tests passed, so negative tests can be skipped"

A valid input working does not prove out-of-scope inputs are blocked. The two test types answer different questions.

### "A broken endpoint blocks all requests, so control is working"

A broken endpoint neither delivers functionality nor proves privilege boundaries when operational. Record an infrastructure error, keep the result inconclusive, and re-measure.

### "Testing with admin is faster and equivalent"

Admin accounts may have different groups, endpoint access, or privilege paths. Measure under principals representative of the reported scope.

### "Keeping the same endpoint name means old evidence stays valid"

The name does not define the entire configuration. Changed wrappers or role capabilities can render old results inapplicable.

### "100% coverage means admin accounts are no longer needed"

Coverage is meaningful only over the declared catalog, scope, and test suite. Inspect real-world usage, uncataloged tasks, emergency access, and remaining privilege paths before deciding to revoke.

### "Removing unfinished tasks from the catalog makes comparisons look better"

That is changing the denominator, not engineering improvement. Preserve catalog history and explain scope changes.

## 14. Practice exercise

A team reports "18 out of 20 administrative tasks have been moved through JEA." Among those 18 tasks, two have expired evidence and another task has an open defect allowing actions on out-of-scope resources. Assume these three tasks are distinct; the remaining 15 tasks meet all safety criteria. The two tasks not yet on JEA remain in scope.

Determine:

1. What is the functional coverage based on available data?
2. What is the safe coverage?
3. What additional data is needed to calculate weighted coverage?
4. Why can we not conclude that operators have abandoned broad admin paths?
5. Which actions should be prioritized?

Analysis hints:

- The initial functional report is `18 / 20 = 90%`; clarify whether expired evidence renders the current functional conclusion unverified. If functional policy requires current evidence, exclude those two tasks from the functional numerator and report `16 / 20 = 80%`.
- Under the stated safety criteria, only 15 tasks qualify: `15 / 20 = 75%`.
- Approved weights for all 20 tasks are required, not just the 15 passing tasks.
- Observe how tasks are performed across other channels along with remaining standing privileges.
- The defect allowing out-of-scope resource changes must be assessed and treated according to severity; the two stale tasks need re-verification, and the two unimplemented tasks need a gap-closure plan.

This exercise shows that freshness definitions must be written directly into the metric contract. If two teams interpret "functionally passing" differently, the same catalog can yield incomparable percentages.

## 15. Key points to remember

JEA command coverage should measure administrative tasks executed through the right endpoint, right person, right resource, and right parameters. Counting exposed command names cannot replace a task catalog and behavioral testing.

A meaningful metric set in PAM must combine functional coverage, privilege-constrained coverage, risk weights, fresh evidence, deployment scope, and real-world usage. When an over-privilege defect exists, remediation decisions must focus on that specific defect; a high aggregate percentage does not erase that risk.
