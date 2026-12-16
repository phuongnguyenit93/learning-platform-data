# Distinguishing Infrastructure Failures, Configuration Errors, and Code Quality Issues

When a CI pipeline fails, the red indicator shows only that a step did not finish; it does not yet identify where the fault lies. A quality analysis can stop because a runner ran out of disk space, the network failed to reach the server, a token lacked permissions, the scanner read the wrong configuration, the build failed to produce binaries, or the analyzer found a real defect in the code. Each cause demands a different response.

Accurate classification prevents teams from editing source code when the fault lies in infrastructure, changing configuration to hide a real finding, or treating an incomplete analysis as a passed quality gate. In continuous code quality inspection, separate three primary categories: **infrastructure failure**, **configuration failure**, and **code quality issue**. One incident may span multiple categories, so classification must rest on evidence from the exact commit, run, and configuration.

## 1. The Three Root Cause Categories and Their Scopes

### Infrastructure Failures

Infrastructure failures originate from the execution environment or services the pipeline depends on. Source code and configuration may be completely valid, yet the runner cannot finish the job.

Examples:

- Runner fails to start, disconnects, or is terminated by the system.
- CI machine runs out of CPU, RAM, disk space, or inodes.
- DNS fails to resolve the analysis server.
- Firewall or proxy blocks the connection.
- Analysis server, registry, or artifact service is temporarily unavailable.
- Container image or package registry cannot be pulled.
- Artifact storage exceeds quota or errors out.
- System clock skew causes TLS certificates or tokens to fail validity checks.

Typical signs are failures occurring before the analyzer actually evaluates sources, intermittent behavior, or multiple projects/jobs in the same environment failing together. Even so, a failure appearing in just one project can still stem from project-specific infrastructure such as a dedicated subnet, runner pool, or proxy route.

### Configuration Errors

Configuration errors happen when tools, pipelines, or projects are declared inconsistently with actual environment or requirements. Runners and services operate normally, yet the check uses wrong parameters, paths, versions, or permissions.

Examples:

- Scanner uses the wrong project key or server URL.
- Source/test paths are misdeclared or omit modules.
- Coverage report path mismatches where tests generate reports.
- Token is valid yet lacks permission to upload or read the project.
- Scanner version is incompatible with server or runtime.
- Rule profile, quality gate, or baseline does not match the project.
- CI checkout lacks Git history, preventing PR analysis from finding the merge base.
- Environment variables are not passed into the right job or container.
- A rule was disabled or files excluded unintentionally.

Configuration errors usually reproduce consistently for the same project, pipeline, and parameters. Error messages may appear as 400, 401, 403, 404, missing files, missing reports, or the scanner falling back to defaults.

### Code Quality Issues

Code quality issues are findings detected by the tool after analysis finishes completely over a valid scope. These may be potential bugs, rule violations, security risks, high complexity, duplicated code, or missing coverage per policy.

Examples:

- A code path causing null dereference.
- Resources not closed properly.
- A query concatenated from input data.
- A method exceeding complexity thresholds.
- New code duplicating existing logic.
- New code unexecuted by tests under the selected coverage type.
- A dependency with a known vulnerability per scanner data.

These issues normally appear in analyzer reports with rule IDs, file/line locations, severities, or finding types. The build may succeed while the quality gate fails because findings or metrics miss required conditions.

### Quick Comparison Table

| Criterion | Infrastructure failure | Configuration error | Code quality issue |
|---|---|---|---|
| Origin | Runner, network, services, storage, registry | Pipeline, scanner, project, permissions, profile | Analyzed source code, tests, or dependencies |
| Typical timing | Before or during task execution | During check initialization or setup | After analyzer completes analysis |
| Primary evidence | Runner/system logs, network traces, service health | Effective config, scanner logs, permissions, file paths | Finding report, rule ID, code location, metrics |
| Reproducibility | May be intermittent or span many jobs | Usually deterministic under identical config | Usually tied to specific commit and rule |
| Remediation | Restore resources/connectivity/services | Fix parameters, permissions, or configuration | Fix code/tests or handle findings with justification |
| Quality gate outcome | Usually inconclusive if analysis did not finish | Usually invalid conclusion if data missing/wrong | Can pass or fail once analysis completes |

## 2. Distinguishing Execution Errors from Analysis Results

The most important determination is whether the analyzer actually completed its analysis.

A pipeline can hold many states:

| State | Meaning | Can we conclude code quality? |
|---|---|---|
| Job queued/pending | No runner executing yet | Not yet |
| Runner unavailable | No execution environment | Not yet |
| Checkout/build failed | Insufficient analysis inputs generated | Usually not yet |
| Scanner failed before upload | Scanner has not sent a valid report | Not yet |
| Upload failed/timeout | Uncertain whether server received the report | Not yet; cross-check task/run |
| Analysis processing | Server processing the report | No final conclusion yet |
| Analysis completed, gate passed | Analysis finished and gate conditions met | Yes, within analyzed scope |
| Analysis completed, gate failed | Analysis finished yet quality conditions not met | Yes, inspect findings/metrics |
| Analysis incomplete | Missing partial data or mandatory step | Not yet |

Never record scanner errors, missing reports, or timeouts as "0 findings." Zero is meaningful only when analysis completed with zero findings across the chosen scope, rules, and baseline.

If the scanner times out after uploading, the server may have received the report. Before rerunning, inspect task IDs, analysis IDs, or CI runs on the service if available. This avoids creating duplicate results or mistaking an old run for the current commit.

## 3. Outside-In Diagnostic Process

When a pipeline fails, start at the first incomplete step and follow the dependency order. Never alter runner, token, scanner, and rule profile simultaneously, as doing so destroys root-cause traceability.

1. **Determine incident scope:** one job, one repository, one runner pool, or many projects?
2. **Pinpoint first failing step:** checkout, build, test, scanner startup, upload, or quality gate?
3. **Verify inputs:** are commit SHA, branch/PR, build command, and config files right?
4. **Inspect runner:** health, resources, workspace, filesystem, and processes.
5. **Inspect connectivity:** DNS, TCP, proxy, TLS, and target service health.
6. **Inspect authentication:** was the token passed and is it valid?
7. **Inspect authorization:** does the CI identity hold required permissions on repo/project and actions?
8. **Inspect scanner config:** project key, source/test scope, binaries, report paths, profile, and baseline.
9. **Read analysis report:** confirm analyzer completed and inspect findings.
10. **Verify quality gate:** inspect actual conditions and final status bound to the right commit.

~~~mermaid
flowchart TD
    A[Pipeline or quality check fails] --> B[Identify first failing step]
    B --> C{Runner and services ready?}
    C -->|No| D[Infrastructure failure: resources, network, service]
    C -->|Yes| E{Inputs and config valid?}
    E -->|No| F[Configuration error: path, token, version, scope]
    E -->|Yes| G{Analyzer finished and report valid?}
    G -->|No| H[Investigate execution error or missing data]
    G -->|Yes| I{Quality gate passed?}
    I -->|Yes| J[Inspection complete]
    I -->|No| K[Code quality issue or metric shortfall]
    D --> L[Fix and rerun same commit]
    F --> L
    H --> L
    K --> M[Triage findings and address by risk]
    L --> N[Verify new results]
~~~

This flowchart shows classification order. In practice, failures overlap—for example, a runner running out of disk truncates a report, then the scanner complains of missing coverage. Record the root cause as infrastructure and the consequence as incomplete analysis data.

## 4. Log Clues for Each Error Category

### Infrastructure Failures

Messages pointing toward runner or service issues:

| Clue | Possible cause | Evidence to capture |
|---|---|---|
| No space left on device | Workspace or volume out of space/inodes | Disk usage, inode usage, runner logs |
| Out of memory / process killed | Insufficient RAM or container limit | Memory limit, exit code, kernel/container events |
| Connection timed out | Network, routing, firewall, or slow endpoint | DNS output, TCP check, proxy/network logs |
| Could not resolve host | DNS or wrong hostname in environment | Resolver config and lookup output from runner |
| 502/503/504 from gateway | Proxy or upstream service trouble | Gateway logs, service health, request ID |
| Image pull failed | Registry or image access permissions | Registry status, image reference, pull credentials |
| Runner lost / agent disconnected | Runner service or control connection interrupted | Runner heartbeats and host/service logs |

A resource failure can kill builds or scanners mid-flight. Never conclude code has defects simply because a job was killed or timed out.

### Configuration Errors

| Clue | Possible cause | Evidence to capture |
|---|---|---|
| Project not found | Wrong project key or project uncreated | Project mapping and effective scanner config |
| 401 Unauthorized | Wrong, expired, or unpassed token | Secret reference, token status, redacted auth logs |
| 403 Forbidden | Valid token lacking permissions | Permissions/scopes on project and API |
| File not found | Wrong source, binary, or report path | Workspace tree and task outputs |
| No files to analyze | Source scope, include/exclude, or wrong checkout | Scanner scope logs and file listing |
| Coverage report not found | Tests omitted report or wrong path | Test task outcome and report artifacts |
| Unsupported version | Scanner/plugin/runtime incompatibility | Version manifest and compatibility matrix |
| Missing blame/SCM data | Checkout lacks Git metadata or history | Git status, logs, merge base, and fetch depth |

A "no files to analyze" message occasionally occurs legitimately when a repository has no files in the scanned language. Verify scope before classifying it as a configuration error.

### Code Quality Issues

| Clue | Evidence | How to handle |
|---|---|---|
| Rule violation | Rule ID, message, file, and location | Read rule, verify code path, and fix root cause |
| Security finding | Risk type, source/sink, or dependency evidence | Assess exploitability and impact |
| Complexity threshold exceeded | Metric and unit of measure | Review control flow; split responsibilities if appropriate |
| Duplication detected | Identified duplicate block/line/token | Assess whether shared abstraction makes sense |
| Coverage condition failed | Valid coverage report and gate threshold | Add tests with meaningful assertions |
| New issue gate failed | New findings vs. baseline | Address findings in current changes |

Classify under code quality only when reports show the analyzer evaluated the right sources and configuration. If reports are missing or scope is wrong, resolve configuration errors first.

## 5. Checking Runners and Execution Environments

The runner executes checkout, build, tests, and the scanner. Many incidents stem from differences between developer machines and runners.

Details to record per CI run:

- Runner ID, pool, machine type, or container image.
- Operating system and architecture.
- JDK/runtime, compiler, and build tool versions.
- CPU, RAM, disk, and container limits.
- Workspace path and remaining free space.
- Start/end timestamps, timeouts, and exit codes.
- Non-sensitive environment variables affecting builds.
- Scanner and plugin versions.

### Checking Resources

On Linux runners, basic diagnostic commands include:

~~~bash
df -h
df -i
free -h
uname -a
java -version
~~~

These commands illustrate Linux environments. On Windows or container runners, use corresponding tools and inspect actual container/VM limits. Never dump all environment variables, as doing so can expose tokens or credentials.

### Checking Workspaces

If runners reuse workspaces, leftover files may linger. That can cause scanners to read old reports or builds to consume generated sources from an earlier run. Check:

- Did checkout pull the right commit?
- Does the workspace hold files not belonging to the current commit?
- Does the build clean or regenerate required outputs?
- Do report timestamps and CI run IDs match?
- Are parallel jobs writing into the same directory?

Use a clean workspace or clean checkout to verify when suspecting stale data. Do not wipe shared caches indiscriminately, as doing so can disrupt other jobs.

## 6. Checking Connectivity to the Analysis Service

When the scanner cannot reach the server, check layer by layer across network and application stacks.

| Layer | Question | Example check |
|---|---|---|
| DNS | Can the hostname resolve from the runner? | nslookup/getent hosts |
| TCP | Is the target port open? | nc or equivalent tool |
| Proxy | Does the runner route through the right proxy? | Check proxy env/JVM properties |
| TLS | Are certificate chain and hostname valid? | curl/openssl with controlled logging |
| HTTP | Does the endpoint respond? | Status code and request ID |
| Authentication | Are token/certificate recognized? | Auth logs and secret references |
| Authorization | Does the identity hold project permissions? | Project permissions and scopes |

Never disable TLS verification just to keep pipelines running. If TLS inspection or internal CAs exist, install CAs only from official sources and verify fingerprints per organizational procedure.

### Distinguishing HTTP Codes

| HTTP status | Common meaning | Initial classification |
|---|---|---|
| 400 | Invalid request/parameter | Configuration or sent payload |
| 401 | Unauthenticated or invalid credential | Credential/configuration |
| 403 | Insufficient permissions or blocked by policy | Authorization/configuration |
| 404 | Endpoint/project/path does not exist | URL or project mapping |
| 407 | Proxy requires authentication | Proxy infrastructure/proxy credentials |
| 429 | Rate limit or quota | Service policy/system load |
| 500 | Server internal error | Service infrastructure or server bug |
| 502/503/504 | Gateway/upstream unavailable or timed out | Service infrastructure/connectivity |

HTTP status is a signal, not a final verdict. For instance, 403 can mean a token lacks permissions, yet can also indicate a network policy or locked project. Use request IDs and server logs to confirm.

## 7. Verifying Scanner Configuration and Analysis Scope

Once runner and server are healthy, verify the scanner targets the right project and right sources.

Items to verify:

- Project key or identifier.
- Server URL and endpoints.
- Source/test directories.
- Binaries/classes needed by the analyzer.
- Coverage report paths and formats.
- SCM metadata, branch name, and PR key.
- Base commit, merge base, and Git history.
- Rule profile, quality gate, and baseline.
- Scanner, plugin, runtime, and analyzer versions.
- Exclusions, generated code, and file extensions.

### Misconfiguration Can Produce Seemingly Successful Outcomes

A scanner can exit 0 while analyzing only partial sources, skipping coverage import, or targeting another project. Never check exit code alone. Inspect the summary: analyzed file count, skipped file count, imported reports, project identity, commit SHA, and upload status.

Examples:

- Scanner analyzes 12 files while the PR modified 40: check source scope, language detection, and exclusions.
- Coverage is 0 while unit tests passed: check report path, format, and generation timestamp.
- Findings drop suddenly after a pipeline edit: check whether the analyzer skipped modules or targeted the wrong project.
- PR analysis shows no new code: check source/base SHAs, fetch depth, and PR metadata.

Never treat an unusually good metric as proof of improvement before verifying scope.

## 8. Distinguishing Build/Test Failures from Code Quality Findings

Build and tests are vital inputs to inspection, yet build/test status is not synonymous with quality gate status.

### Build Failure

Builds can fail due to:

- Syntax or type errors in sources.
- Unresolved dependencies.
- Incompatible compiler/JDK.
- Uncreated generated sources.
- Misconfigured build scripts or plugins.
- Runner resource exhaustion.

Compilation errors from invalid code are code/build issues; dependency download failures from an unreachable registry are infrastructure; wrong plugin versions declared in config are configuration. Inspect the first failing step and log.

### Test Failure

Tests can fail due to:

- Assertions revealing incorrect behavior.
- Flaky or time/randomness-dependent tests.
- Unready test environments.
- Unreachable test databases/services.
- Wrong fixtures or test configurations.
- Code changes breaking contracts.

Consistent assertion failures usually prove behavioral defects in code or test expectations. Timeouts connecting to test databases may be infrastructure. Wrong test URLs or credentials are usually configuration.

### Static Analysis Finding

Analyzers may run post-build or independently depending on the tool. A finding does not necessarily break compilation. Code can compile cleanly yet still harbor resource leaks or excessive complexity. Keep build, test, analysis, and gate statuses distinct in reporting.

## 9. Using Quality Gates to Separate Pass, Fail, and Inconclusive

A quality gate is a decision based on analysis data and configured conditions. Gates are meaningful only when data is complete and matches the right commit.

Separate three states:

- **Passed:** analysis finished, required data is present, and every gate condition passed.
- **Failed:** analysis finished, yet at least one quality condition failed.
- **Pending/Unknown/Incomplete:** analysis unfinished, reports missing, or results indeterminate.

Never turn infrastructure or configuration failures into gate passes. If pipelines use required checks to guard merges, incomplete states must follow organizational fail-open/fail-closed policy; never treat them as passed.

### Example

A PR produces these results:

| Step | Result | Interpretation |
|---|---|---|
| Checkout | Success | Sources fetched |
| Build | Success | Binaries generated |
| Unit test | Success | Tests ran and passed |
| Coverage report | Missing | No coverage evidence yet |
| Scanner upload | Success | Report submitted |
| Server analysis | Completed | Server processed |
| Quality gate | Failed: coverage on new code | Issue with coverage condition or coverage data |

Here, the pipeline shows no infrastructure error if all steps ran. Check whether the coverage report was generated and imported properly. If missing due to a wrong path, it is configuration; if valid yet below threshold, it is a test/code gap. One cannot conclude solely from "coverage gate failed."

## 10. When One Incident Spans Multiple Categories

In practice, a single root cause produces multiple symptoms. Record root cause, direct impact, and analysis completeness separately.

Examples:

**Scenario A: Runner runs out of disk, coverage report is never written.**

- Root cause: runner infrastructure.
- Impact: test/report generation incomplete.
- Analysis status: incomplete.
- Do not conclude 0 coverage or gate pass.

**Scenario B: Valid token lacks upload permissions.**

- Root cause: authorization configuration.
- Impact: scanner cannot upload report.
- Analysis status: upload failed or unknown.
- Do not conclude zero findings.

**Scenario C: Scanner analyzes properly and finds a null dereference.**

- Cause: code quality issue.
- Impact: new finding recorded.
- Analysis status: completed.
- Quality gate may fail depending on rule and severity.

**Scenario D: Misconfigured source path makes analyzer scan only one module.**

- Root cause: scope configuration.
- Impact: findings and metrics do not represent the full project.
- Analysis status: technically completed yet invalid scope.
- Fix configuration and rerun; do not use under-scoped results as quality evidence.

When logging incidents, include fields: symptom, first failing step, root cause category, affected scope, analysis completeness, evidence, remediation, rerun commit, and owner. This avoids labeling fundamentally different incidents simply as "CI failed."

## 11. Log-Based Diagnosis Examples

Suppose a Java job runs Gradle, generates JaCoCo coverage, and submits analysis to a quality server.

### Log 1: Infrastructure Failure

~~~text
> Task :test
Process 'Gradle Test Executor' finished with non-zero exit value 137
Runner memory limit exceeded
~~~

How to read:

- Exit 137 usually relates to a process killed by SIGKILL on Linux/container environments.
- Memory limit line indicates the runner/container lacked RAM or hit limits.
- No proof analyzer finished.
- Check memory limits, test forks, heap, parallelism, and runner telemetry.
- After fixing, rerun on the same commit to produce valid test/coverage reports.

Do not lower quality gates to resolve this incident.

### Log 2: Configuration Error

~~~text
> Task :qualityScan
Coverage report not found:
build/reports/jacoco/test/jacocoTestReport.xml
~~~

How to read:

- Scanner or integration task looks at a nonexistent path.
- Check whether the JaCoCo task ran, whether task/report names match, and what the actual output path is.
- Check task dependencies so reports generate before the scanner runs.
- After fixing paths or task ordering, confirm the report timestamp belongs to the current CI run.

If tests failed to run due to a runner failure, the root cause may be infrastructure; if the task was undeclared or path was wrong, it is configuration.

### Log 3: Code Quality Issue

~~~text
Rule: java:S2259
Severity: MAJOR
File: src/main/java/.../OrderService.java
Message: A null pointer dereference could occur
Analysis status: SUCCESS
Quality gate: FAILED
~~~

How to read:

- Analyzer produced a concrete finding with rule and location.
- Open the code path, identify null conditions, and inspect execution feasibility.
- Add validation or fix control flow alongside regression tests.
- Rerun analyzer on the fix commit and confirm the finding clears.

Rule names and severities here are illustrative. Each product uses its own rule IDs and classifications.

## 12. Building an Incident Report Template

A concise template keeps data collection consistent:

| Field | What to record |
|---|---|
| Incident ID | Incident identifier |
| Repository/project | Affected project |
| Commit/PR | Source SHA, target SHA, and PR key |
| CI run | Run ID, job, and runner |
| First failing step | First step that failed to finish |
| Symptom | Secret-scrubbed error message |
| Root cause category | Infrastructure, configuration, code quality, or mixed |
| Analysis completeness | Completed, failed, incomplete, unknown |
| Evidence | Logs, request IDs, reports, metrics, config revision |
| Impact | Affected modules, branches, PRs, or releases |
| Remediation | Corrective action |
| Verification | Rerun ID and result on same commit |
| Owner | Responsible team |
| Follow-up | Preventive actions and deadlines |

### Example Entry

~~~text
Incident: CI-2026-041
Project: order-service
Commit: 7f3a...
First failing step: coverage import
Category: Configuration
Symptom: coverage XML not found
Analysis completeness: Incomplete
Evidence: test task succeeded; report generated at alternate path
Remediation: corrected report path and task dependency
Verification: rerun on same commit; report imported; gate evaluated
Owner: build-platform
~~~

This example contains no tokens or credentials. In real incidents, attach only secret-scrubbed logs without unnecessary personal data or internal details.

## 13. Remediation Principles by Category

### For Infrastructure Failures

- Restore runners, networks, proxies, registries, or services.
- Tune resources using telemetry and real demand.
- Check health checks, capacity, and timeouts.
- Use bounded retries for transient errors; never retry infinitely.
- Keep analysis status incomplete until valid results exist.
- Rerun on the same commit to build consistent evidence.

Never use retries to mask persistent failures or edit code without evidence.

### For Configuration Errors

- Compare effective configuration against version-controlled files.
- Verify project key, URL, source/test scope, and report paths.
- Verify token, scopes, and permissions on the exact project.
- Pin compatible scanner/plugin/runtime versions.
- Check branch/PR metadata and Git history.
- Validate configuration files before running analysis.
- Record config revisions and rerun on the same commit.

Never disable rules, broaden token privileges, or exclude files just to turn pipelines green.

### For Code Quality Issues

- Read the rule and evidence at the finding location.
- Verify execution paths and impact severity.
- Fix the root cause rather than merely silencing the warning.
- Add suitable tests, especially for boundary/error paths.
- Rerun analyzer on the fix commit.
- Watch whether the finding reappears.
- If false positive or accepted risk, document justification, approver, scope, and review deadline.

Never tweak scanner configurations to hide genuine findings.

## 14. When to Retry, Roll Back, or Escalate

Not every error warrants an immediate retry.

| Situation | Appropriate action |
|---|---|
| Temporary runner disconnection | Bounded retry after confirming runner/network recovered |
| Registry/server 5xx | Inspect health and request ID; retry per policy |
| Expired token | Issue/rotate credential per workflow then rerun |
| Wrong project key or path | Fix config, review change, and rerun |
| Analyzer detects findings | Fix code or triage findings with evidence; do not retry hoping gate flips |
| Gate fails on threshold | Inspect conditions and data; change thresholds only via approval workflow |
| Results fluctuate across two runs | Compare commit, config, environment, and cache; investigate non-determinism |
| Unclear whether server received report | Query task/run ID before re-uploading |

Escalate to the appropriate team:

- Platform/infra: runners, networking, storage, registries, service availability.
- Build/release engineering: build scripts, dependency resolution, plugins, and pipeline config.
- Quality engineering: rule profiles, baselines, analyzers, report mappings, and quality gates.
- Development team: findings, test failures, logic, and remediation.
- Security/identity team: tokens, certificates, permissions, and policies.

An incident may involve multiple teams, yet should have one coordinating owner and clearly documented root cause.

## 15. Preventing Misclassification in Pipelines

Pipeline design reduces incidents and prevents wrong conclusions:

- Separate statuses for build, test, analysis upload, server processing, and quality gate.
- Log commit SHA, PR key, scanner version, and config revision.
- Confirm reports exist, are non-empty, and belong to the current CI run before uploading.
- Confirm the scanner analyzed the expected number of files/modules.
- Never treat missing reports as zero findings.
- Never treat timeouts or scanner errors as gate passed.
- Use least-privilege tokens and monitor expiry.
- Pin versions of build tools, plugins, and analyzers.
- Keep baselines and analysis scopes stable.
- Retain report artifacts with metadata and suitable retention windows.
- Track failure rates by runner pool, project, and pipeline stage.
- Keep a clean-run or smoke-test path to distinguish cache bugs from reproducible defects.

### Tracking Failure Rates by Category

Teams can categorize incidents weekly or per sprint:

- Rate of jobs failing due to runner/network.
- Rate of scanner failures due to credentials or configuration.
- Rate of incomplete analyses due to missing reports.
- Rate of quality gate failures due to new findings.
- Median time to recover per incident category.
- Rate of recurring errors after remediation.

Define denominators clearly. For example, quality gate failure rates should be measured over completed analyses rather than mixed with runs lacking results. The goal is spotting process bottlenecks, not ranking teams or individuals on raw error counts.

## 16. Checklist for Distinguishing the Three Cause Categories

- [ ] Identified first failing step and saved CI run ID.
- [ ] Confirmed runner started with sufficient resources.
- [ ] Checked workspace, filesystem, and container status.
- [ ] Checked DNS, TCP, proxy, TLS, and health of involved services.
- [ ] Verified tokens/certificates passed accurately with necessary permissions.
- [ ] Checked project key, source/test paths, report paths, and Git metadata.
- [ ] Verified scanner/plugin/runtime version compatibility.
- [ ] Checked rule profile, quality gate, baseline, and exclusions.
- [ ] Confirmed analyzer completed on the right commit and scope.
- [ ] Distinguished missing reports from zero findings.
- [ ] Distinguished analysis failure/incomplete from quality gate failed.
- [ ] Findings include rule IDs, locations, and evidence for review.
- [ ] Root cause, impact, and remediation documented separately.
- [ ] Retries performed only with explicit justification and limits.
- [ ] Post-fix, pipeline rerun on same commit or recorded commit.
- [ ] Final results and config revision saved for traceability.
- [ ] Incident assigned to owning team with preventive action.

Distinguishing infrastructure failures, configuration errors, and code quality issues helps teams respond to the actual cause rather than merely reacting to a red pipeline. Start from the first failing step, verify environment and inputs, confirm whether the analyzer finished, and only then interpret findings and quality gates. When incomplete states remain separate from failed gates, logs bind to exact commits, and incidents carry evidence and owners, teams recover CI faster and improve code quality using trustworthy data.