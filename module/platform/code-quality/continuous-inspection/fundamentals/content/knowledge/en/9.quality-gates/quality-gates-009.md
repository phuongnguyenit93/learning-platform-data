# Distinguishing Build Success, Scanner Success, and Gate Pass

In a CI pipeline, build, scanner, and quality gate statuses often appear side by side, making them easy to mistake for the same outcome. In reality, each status answers a different question: **build success** tells whether the project was built per the workflow; **scanner success** tells whether the analysis step ran and finished producing/submitting results as configured; **quality gate pass** tells whether the analysis results satisfy the defined quality conditions.

A reliable pipeline must track all three statuses and understand their dependencies. A green build does not prove the code has no quality problems. A completed scanner run does not mean the quality gate passed. Nor does a passing quality gate replace the requirement for build and tests to succeed before merging. Keeping them distinct helps teams diagnose CI failures accurately, avoid overlooking errors, and configure sound merge conditions.

## 1. Three Different Questions in One Pipeline

| Status | Question answered | Typical evidence |
|---|---|---|
| Build success | Did the code compile/package or pass build checks in this environment? | Build exit code, artifacts, build logs |
| Scanner success | Did the analysis tool run properly, read inputs, and complete the analysis/submission step? | Scanner exit code, logs, task ID, or upload confirmation |
| Quality gate pass | Do the analyzed measures and issues satisfy the configured quality conditions? | Gate status and condition pass/fail breakdown |

The three statuses may depend on one another, yet they are not synonymous. Builds are often an input to the scanner for languages needing compilation metadata. The scanner may send an analysis bundle to a server, after which the server processes it and computes the gate. A failure at any step must be classified accurately so developers know whether to fix code, fix configuration, or investigate the analysis system.

## 2. What Does Build Success Mean?

Build is the process of preparing software from source code and dependencies. Depending on the ecosystem, this step may compile, type-check, process assets, package, or run verification tasks declared in the build tool.

A build is considered successful when the build command exits with a success status per tool conventions and required outputs are produced properly. Examples:

```bash
# Java with Maven Wrapper
./mvnw clean verify

# Java with Gradle Wrapper
./gradlew clean check

# Node.js
npm ci
npm run build
```

These are ecosystem examples; projects should run the standard commands specified by the repository. On Windows, wrappers may have `.cmd` or `.bat` extensions.

### 2.1. What does build success prove?

Depending on the configured command, build success can show that:

- Code compiled or bundled per configuration.
- Required dependencies resolved.
- Mandatory build steps completed.
- Required artifacts were produced.
- Verification tasks attached to the build lifecycle passed.

The scope of evidence depends on the actual command. For instance, `npm run build` does not inherently run unit tests unless the build script invokes them. Likewise, a standalone compile command does not prove the test suite ran.

### 2.2. What does build success NOT prove?

Build success does not by itself prove:

- Business logic is correct across all cases.
- Tests adequately cover important branches.
- There are no bugs, vulnerabilities, or code smells.
- Duplication and complexity fall within the team's desired thresholds.
- The quality gate was evaluated and passed by the server.

Code can compile cleanly while still containing flawed conditions, unsafe data handling, or unmaintainable structure. Build is therefore a necessary verification gate, but only one piece of the quality workflow.

## 3. What Does Scanner Success Mean?

A scanner is a tool that collects and analyzes code quality information. Depending on the product, the scanner may analyze source on the runner, read build data and test/coverage reports, package an analysis bundle, and send it to a server for further processing.

Scanner success usually means the scanner execution step finished with a success status: configuration was valid, required inputs were read, local analysis completed, and data was generated or submitted per the active mode.

Illustrative command example:

```bash
quality-scanner \
  -Dproject.key=order-service \
  -Danalysis.sources=src/main
```

Actual command names and parameters depend on the product. Do not treat this example as universal syntax for all scanners.

### 3.1. What does scanner success prove?

When the scanner step genuinely completes per tool contract, logs can show:

- The scanner initialized and read configuration successfully.
- Project, sources, and languages were detected.
- Necessary local analysis steps ran.
- Test/coverage reports or build data were ingested if configured.
- The analysis bundle was created and/or sent to the server per run mode.
- The server accepted the request if the tool reports upload confirmation.

Read the logs and tool documentation to know how far success extends. In some architectures, the scanner can exit once the server accepts the task, while the server continues processing asynchronously.

### 3.2. Scanner success does not prove quality gate pass

A scanner can complete analysis cleanly and detect valid problems. For instance, the scanner finishes and uploads full results, yet those results include 2 new vulnerabilities while the quality gate requires zero new vulnerabilities. Here, the scanner succeeds while the gate fails.

This is not a scanner execution failure. It is a quality policy outcome: the system successfully analyzed the code and determined the results do not yet meet requirements.

### 3.3. Distinguishing upload success from processing completion

Some platforms use asynchronous server processing. The flow might be:

1. Scanner sends the analysis bundle.
2. Server authenticates and returns a task ID or acceptance confirmation.
3. Server enqueues and processes the task.
4. Server persists issues/measures and evaluates the quality gate.
5. CI queries or receives the final result.

A "submitted" or "accepted" message only confirms the server received the request, not necessarily that analysis is complete. CI must wait for the right task and fetch the final gate result if the gate is a merge condition.

## 4. What Does Quality Gate Pass Mean?

A quality gate is a set of quality conditions applied to analysis results. Conditions typically relate to new issues, severity, coverage, duplication, or other measures supported by the product.

Quality gate pass means the configured conditions were satisfied for that analysis run and scope. A gate is not a claim that the software is completely bug-free; it merely indicates the results meet the selected policy.

Illustrative gate example:

| Condition | Threshold | Example result |
|---|---:|---:|
| New high-severity vulnerabilities | 0 | 0 – passed |
| Coverage on new code | Minimum 80% | 86% – passed |
| Duplication on new code | Maximum 3% | 2.1% – passed |
| New blocker issues | 0 | 1 – failed |

In this example, the scanner may run cleanly and the server may finish processing, yet the gate fails because of one new blocker. Thresholds are illustrative; teams must set thresholds according to policy, tooling, and project risk.

### 4.1. The gate evaluates the configured policy

A quality gate does not inherently know every business requirement. If the gate checks only coverage and duplication, passing the gate does not prove there are no vulnerabilities. If the gate inspects only new code, legacy issues can still exist without failing the gate.

Therefore, read the actual list of conditions and their scopes: entire project or new code, which branch, which issue types, which severities, and which baseline. Never infer assurances beyond the configured conditions.

### 4.2. Gate pass does not replace build and tests

A system could evaluate a quality gate from previously submitted analysis data or from a pipeline where build/tests are configured separately. If CI does not set up dependencies properly, the gate status might pass while the current revision's build fails or never ran.

Therefore, merge conditions should separately require needed checks such as build, tests, scanner/analysis completion, and quality gate. Exact combinations depend on the CI platform and branch protection rules.

## 5. How Can the Three Statuses Combine?

Do not collapse every result into one "green CI" label if investigation or auditing is needed. The table below describes common combinations:

| Build | Scanner | Quality gate | Interpretation |
|---|---|---|---|
| Success | Success | Passed | Configured steps completed and gate met conditions |
| Success | Success | Failed | Code built; analysis ran; results violated one or more gate conditions |
| Success | Failed | No result yet | Build finished but analysis errored; unable to conclude gate yet |
| Failed | Not run | No result yet | Pipeline stopped before scanner because build or prerequisite failed |
| Success | Submitted, server processing | Pending | Not yet a final gate pass/fail verdict |
| Success | Success | Unknown/no data | Investigate task, reports, project mapping, or server status |
| Failed | Success | Passed | Can occur if pipeline runs in parallel or gate uses other data; merge conditions must still respect build failure |

Status names may differ across platforms. "No result yet", "pending", "cancelled", "skipped", or "unknown" must be handled explicitly; never convert them into pass automatically.

## 6. Designing a Pipeline to Preserve Order and Status

A quality-check pipeline can be structured as follows:

```mermaid
flowchart TD
    A[Checkout exact revision] --> B[Build]
    B --> C{Build succeeded?}
    C -->|No| X[Mark build failed]
    C -->|Yes| D[Run tests and generate reports]
    D --> E[Run scanner]
    E --> F{Scanner executed successfully?}
    F -->|No| Y[Mark analysis failed]
    F -->|Yes| G[Submit analysis bundle]
    G --> H[Wait for server processing]
    H --> I[Read quality gate]
    I --> J{Gate passed?}
    J -->|No| Z[Mark gate failed]
    J -->|Yes| K[Publish passing checks]
```

This is a simple sequential flow. Real pipelines may run some jobs in parallel, but must ensure the scanner uses the exact revision and exact artifacts from build/tests. If the scanner needs binaries or coverage reports, those inputs must be ready before analysis.

### 6.1. Tie results to the exact revision

Every run should record the commit SHA, branch, PR, and task ID if available. When a PR updates, the pipeline must wait for the new analysis run's result. Never use a gate status from an earlier commit to mark the current PR as passed.

### 6.2. Wait for server processing until terminal state

If the server processes asynchronously, use polling, webhooks, or an official integration. Set reasonable timeouts and handle error states clearly. Do not finish the pipeline immediately after the scanner reports upload success when the quality gate is a mandatory condition.

### 6.3. Map statuses into separate CI checks

Give checks clear names, for example:

- `build-and-test` – build and tests.
- `code-analysis` – scanner execution and analysis submission.
- `quality-gate` – quality policy verdict.

Exact names depend on the platform. The goal is for reviewers to see which check failed and which step needs attention. If there is only one combined check, logs must clearly identify the failing stage.

### 6.4. Define rules for missing data

If the scanner produces no report or the server returns no gate status, the pipeline lacks enough evidence to claim the gate passed. For mandatory checks, teams usually need to keep the state pending/failed or require investigation per agreed policy. Never default missing data to pass.

## 7. Diagnosing by Failure Status

Effective diagnosis starts by identifying the first step that failed, not just looking at the overall pipeline color.

### 7.1. Build failed

Common causes:

- Compilation or type-check errors.
- Dependencies failed to download or lockfile is out of sync.
- Mismatched runtime/SDK version.
- Missing build script or environment variable.
- Tests bound to the build lifecycle failed.

How to check: read the first failing build log, verify runtime and dependencies, and rerun the standard command in an equivalent environment. If the scanner has not run, no quality gate conclusion exists yet for that revision.

### 7.2. Scanner failed

Common causes:

- Wrong project key, source path, or scanner config.
- Analyzer did not recognize the language or version.
- Missing binaries/build metadata for compiled languages.
- Coverage report has wrong format or path.
- Expired token, missing permissions, or unreachable server.
- Plugin issue, scanner version mismatch, or internal error.

How to check: inspect scanner logs to see whether the error happened during initialization, source reading, report import, bundling, or upload. Confirm the task ID if the server accepted a request. Scanner failure does not mean gate failure; there may be no gate verdict to evaluate yet.

### 7.3. Quality gate failed

Possible causes:

- New issues exceed limits or have a forbidden severity.
- Coverage on new code is below threshold.
- Duplication or complexity exceeds conditions.
- Baseline/branch mapping caused new-code scope to differ from expectations.
- Profile recently changed and surfaced valid new issues.

How to check: open the gate condition breakdown, inspect the measure and actual value, review new issues and their locations, then verify baseline and profile. When scanner and server processed cleanly, this is usually a policy outcome requiring fixes in code or an approved configuration adjustment.

### 7.4. Missing gate status

Causes may include the scanner generating only local reports, upload failing, server still processing, task ID not passed to the wait step, or CI querying the wrong project/branch. Check upload logs, task ID, server status, and commit SHA. Never infer pass simply because the scanner job exited with code 0.

## 8. Practical Example: Scanner Green but Gate Red

A PR modifies an order authentication flow. The pipeline executes:

1. Build succeeds and produces artifacts.
2. Mandatory tests run and pass; coverage report is generated.
3. Scanner reads source and coverage, completes analysis, and uploads data to the server.
4. Server finishes processing, detects one new high-severity vulnerability, and measures 76% new-code coverage.
5. Quality gate requires zero new high-severity vulnerabilities and at least 80% coverage, so the gate fails.

Accurate status breakdown for the run:

| Check | Status | Meaning |
|---|---|---|
| Build | Pass | Code built successfully |
| Tests | Pass | Configured tests passed |
| Scanner | Pass | Analysis and submission succeeded |
| Server processing | Complete | Server finished processing the task |
| Quality gate | Fail | Two quality conditions missed |
| PR merge check | Fail/Blocked per policy | PR does not yet meet all mandatory conditions |

The team needs to fix the vulnerability, add tests for new code, or inspect baseline/reports if configuration error is evidenced. Do not edit the pipeline to turn scanner pass into gate pass; the two statuses reflect two different things.

## 9. Example: Gate Passed but Build Failed

Suppose a pipeline runs jobs in parallel. The analysis job uses outputs from a prior build or an independent analysis stream and returns gate pass. Meanwhile, the build job for the current commit fails with a compile error.

A passing gate only says that the data evaluated by the server met gate conditions. It does not prove the current commit builds if analysis data is not tied to the exact revision or if the current build check failed.

To prevent this situation:

- Ensure scanner and build attach to the same commit SHA.
- If the analyzer needs binaries, depend directly on artifacts from the current build.
- Configure merge protection to require both build/test and gate to pass.
- Never reuse gate status from an older run or revision.

## 10. Setting Up Merge Policies

A repository typically has multiple checks. The team must decide which checks are mandatory and what each check means.

| Check | Can be mandatory when | Purpose |
|---|---|---|
| Build | Every change must build cleanly | Prevent integrating unbuildable code |
| Unit/integration tests | Tests are part of mandatory verification | Prevent changes from breaking tested behavior |
| Scanner execution | Analysis must complete for each PR | Ensure fresh analysis data exists |
| Quality gate | Quality policy must block merges | Prevent changes that violate agreed conditions |
| Review approval | Repository requires peer review | Ensure changes are inspected by humans |

Not every check fits as mandatory on every branch. However, if a check is declared a merge condition, ensure CI truly waits for the final status and handles pending/unknown explicitly.

### 10.1. Fail-open and fail-closed

When the analysis server is unavailable or gate status is unknown, teams must have a clear policy:

- **Fail-closed:** disallow merging when mandatory check results are missing. This ensures checks are not skipped, though it can disrupt flow during analysis service outages.
- **Fail-open:** allow workflow to proceed under an approved exception when the analysis system is unavailable. Record rationale, approver, and perform makeup analysis afterward.

Do not accidentally fail-open merely because the pipeline exited early or failed to read gate status. When allowing exceptions, keep them transparent and auditable.

### 10.2. Gate pass does not mean zero remaining issues

A quality gate may set thresholds only on new code. Thus, a project can still carry old issues, code smells, or duplication while the gate passes. That is not necessarily wrong: the team may be preventing new problems while addressing backlog debt on schedule. Still, dashboards and PR messages must clearly communicate gate scope so reviewers do not over-interpret it.

## 11. Statuses and Evidence to Persist

To trace a run, persist enough metadata to link build, scanner, and gate:

| Data | Used to |
|---|---|
| Repository, project key | Identify the inspected project |
| Commit SHA, branch, PR ID | Pinpoint exact revision and change scope |
| Build ID and artifacts | Trace build/test results |
| Scanner version and configuration | Explain how analysis was performed |
| Profile/rule revision if available | Explain active rule set |
| Analysis task ID | Track server-side processing |
| Scanner exit status and logs | Determine whether scanner execution succeeded or failed |
| Quality gate status and conditions | Determine whether policy passed or failed |
| Timestamp | Order events and identify the latest result |

When comparing two runs, check both commit and configuration. If source is unchanged yet gate verdict shifts, the cause may lie in profile, rules, baseline, or gate conditions.

## 12. Checklist Before Using a Quality Gate to Block Merges

- [ ] Build runs on the exact commit and publishes its status separately.
- [ ] Mandatory tests run in the pipeline with clear outcomes.
- [ ] Scanner uses source, binaries, and reports from the same revision.
- [ ] Scanner exit status is distinguished from quality gate status.
- [ ] Upload accepted is distinguished from server processing complete.
- [ ] CI waits for the exact analysis task and retrieves the final gate result.
- [ ] Gate conditions, severities, measures, and new-code baseline are understood.
- [ ] PR check ties to the current commit SHA, never reusing stale results.
- [ ] Build/test, scanner, and quality gate are configured into appropriate checks.
- [ ] Pending, unknown, cancelled, and missing-data states are never treated as pass.
- [ ] Fail-open/fail-closed policies and exceptions are published.
- [ ] Logs, task ID, commit, and gate conditions are retained for investigation.

## 13. Key Terms to Remember

| Term | Meaning |
|---|---|
| Build success | Configured build steps completed successfully |
| Scanner success | Scanner executed successfully per tool mode and contract |
| Upload accepted | Server accepted the analysis bundle |
| Server processing complete | Server finished processing the analysis task |
| Quality gate passed | Results satisfy quality gate conditions |
| Quality gate failed | One or more gate conditions were not met |
| Pending/unknown | Final result is unavailable or status is undetermined |
| Task ID | Identifier of the analysis task on the server |
| Required status check | CI status mandatory before merging |
| Fail-open | Allowing progression under exception when check results are unavailable |
| Fail-closed | Blocking merge when mandatory check results are missing |

Build success, scanner success, and quality gate pass are three distinct outcomes. Build confirms buildability under the executed command; scanner confirms the analysis and data-submission step completed per configuration; quality gate confirms the results satisfy quality policy. When CI saves the exact revision, waits for server processing to reach a terminal state, and publishes each check clearly, teams know precisely where the pipeline succeeded, where it failed, and what action is needed before merging.
