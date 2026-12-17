# Distinguishing Zero Findings from Tool Execution Failure

A security scan report showing `0 findings` does not automatically mean the pipeline ran successfully and found no risks. That number can appear when a scanner genuinely completes across the full required scope, yet it can also appear when no files were recognized, targets were skipped, vulnerability feeds failed to download, the scanner ran only partially, no report was generated, or the check step was configured to ignore errors.

Pipelines must clearly separate **security evaluation results** from **tool execution status**. "No findings detected" is the result of a completed scan within a defined scope and condition set. "Tool failed to execute cleanly" is a state lacking sufficient evidence to conclude. When a scanner times out, fails authentication, fails to fetch its database, fails to parse inputs, or emits no report, the status must be `ERROR`, `UNKNOWN`, or `PARTIAL` per system conventions—never converted to `PASS` simply because the finding count is zero.

For `DEVSECOPS_PIPELINE_SECURITY`, every security gate must verify that the scanner actually ran, used the right version, scanned the right target, achieved sufficient coverage, used valid data, and produced verifiable outputs. Only then does the policy engine evaluate findings to allow, warn, or block the pipeline. A zero-finding scan carries meaning strictly within the bounds of what the tool actually inspected.

## 1. Two Independent Questions: Did the Tool Run Fully and What Did It Find?

When reading scanner results, answer in order:

1. **Execution:** was the scanner invoked and did it exit validly?
2. **Coverage:** did the scanner target the right input, parse required formats, and cover sufficient scope?
3. **Freshness:** did rule sets, vulnerability databases, advisory feeds, or policy data meet freshness requirements?
4. **Evidence:** was the report generated, parsed, stored, and linked to the exact commit/artifact/resource?
5. **Findings:** within the inspected scope, what issues did the scanner report?
6. **Decision:** per policy, does that result allow continuation, require review, or block?

Do not collapse these questions into a single `scan_passed` boolean. If a scanner finishes and returns an empty list, we can state "no findings reported by the tool within the scanned scope." If the scanner cannot confirm scope or report validity, the result is insufficient evidence—even if a UI displays `0`.

| Execution Status | Finding Count | Correct Interpretation |
|---|---:|---|
| Completed, coverage met | 0 | No findings detected within scanned scope |
| Completed, coverage met | Greater than 0 | Findings present; apply severity and policy |
| Partially completed | 0 or greater than 0 | Results exist only for scanned subset; remaining scope unassessed |
| Error/timeout/cancelled | 0 or missing report | No valid security conclusion |
| Skipped/no targets | 0 or missing report | Check did not occur; never treat as pass |
| Report unreadable or malformed | Undetermined | Cannot verify scanner result |

## 2. "Zero Findings" Only Has Meaning Within a Specific Scope

Scanners cannot assess every risk in a system. SAST analyzes only languages, files, and paths it supports; SCA identifies only dependencies it detects; container scanners inspect only contents and metadata their parsers read; IaC scanners evaluate only resource types and rules in their current version.

Therefore, state results accurately as:

> SCA scan completed on recognized lockfiles at commit `...`, using scanner and advisory database version `...`; no findings detected within enabled rules.

Never phrase this as "the repository has no vulnerable dependencies" if the scanner lacks support for all ecosystems, could not read some manifests, or lacked current advisory data.

Common limitations:

- Scanner does not support the active language, package manager, IaC provider, or image format.
- Files excluded by globs, ignore files, path filters, or exclude configs.
- Sub-repositories, submodules, generated source, or vendored dependencies omitted from scope.
- Image layers, binaries, archives, or compressed files left unpacked/unparsed.
- Scanner ran on a tag or artifact different from the digest actually released.
- Rules disabled, severities filtered, or findings suppressed.
- Advisory feed incomplete, stale, or unreachable.

A zero-finding scan is trustworthy only when the pipeline retains target, scope, config, tool version, data version, and known limitations.

## 3. Standard Status Model for Scanners

Tools define exit codes and statuses differently. Pipelines should normalize them into a clear internal model while preserving raw exit codes and native details for investigation.

Reference model:

| Normalized Status | Meaning | Considered Complete Scan? | Default Mandatory Gate Decision |
|---|---|---:|---|
| `COMPLETED_NO_FINDINGS` | Tool finished, coverage met, valid report, zero reported findings | Yes | May pass if other policy conditions pass |
| `COMPLETED_WITH_FINDINGS` | Tool finished with one or more findings | Yes | Evaluate severity, policy, and exceptions |
| `PARTIAL` | Only a subset of targets/files/resources was checked | Incomplete | Hold or block until missing scope is resolved |
| `FAILED` | Tool exited with execution or system error | No | Fail closed per policy |
| `TIMED_OUT` | Exceeded allotted execution time | No | Fail closed or bounded retry; never pass |
| `CANCELLED` | Aborted prior to completion | No | No conclusion; treat as incomplete |
| `SKIPPED` | Workflow condition prevented step from running | No | Never treat as pass if step is mandatory |
| `NO_TARGETS` | No matching targets found to scan | No | Inspect scope; never auto-treat as zero findings |
| `INVALID_REPORT` | Report missing, abnormally empty, invalid schema, or unparseable | No | No valid evidence |
| `UNKNOWN` | Insufficient data to classify result | No | Hold status and require investigation |

These are suggested internal statuses, not a universal enum across scanners. Wrappers must map exit codes, logs, reports, and metadata per tool according to the exact version's documentation. Do not map every non-zero exit code to execution failure: some scanners use distinct exit codes to signal threshold-exceeding findings even though scanning completed normally.

## 4. Distinguishing Finding Exit Codes from Error Exit Codes

Many scanners allow configuring exit codes when findings appear. For instance, a tool may exit `1` when vulnerabilities exceed a configured severity while still writing a full report and exiting cleanly. In another mode, `1` may signify a general error. Exact semantics depend on tool, version, and flags.

Therefore:

- Read documentation for the exact scanner version and flags in use.
- Record raw exit code, command, version, and key options.
- Distinguish `scan completed with findings` from `scanner execution failed`.
- Parse reports and metadata to determine findings; never rely solely on exit code.
- If reports are invalid or status cannot be determined, return `UNKNOWN`/`FAILED`.
- Never turn every exit code into `0` via `|| true` and report gate pass.

For example, an adapter may map exit code `1` to "findings present" for a verified config of Tool A, while treating `1` as an error for Tool B. Mapping tables belong inside per-tool adapters, never as a shared guess across all tools.

## 5. Why an Empty Report Alone Does Not Prove a Successful Scan

A JSON report with `results: []` or SARIF with an empty `results` array may be a legitimate zero-finding result. Yet an empty array also occurs when the scanner found zero targets, excluded all files, failed to recognize syntax, or came from a step that never executed the scan.

To confirm an empty report is valid, check simultaneously:

- Scanner process executed and exited with a documented completion status.
- Report belongs to the exact run ID, commit, image digest, or resource snapshot.
- Report includes tool/version metadata and timestamps.
- Target count and file/resource count align with expectations.
- No parser errors, skipped targets, or unsupported formats exceeded allowed limits.
- Advisory databases/rule sets loaded with valid versions/timestamps if required by the scan type.
- Report validated against schema and stored as an artifact of that run.

Never synthesize a "succeeded, 0 findings" report when the scanner produced no output. If wrappers emit summaries, summaries must cite data source, raw status, and report verification state.

## 6. Causes of False Zero Findings

Zero findings can be accurate, or stem from misconfiguration or missing data. Check these scenarios:

| Cause | Symptom | How to Verify |
|---|---|---|
| No targets | Scanner reports 0 files/resources or no input | Compare target count against expected inventory |
| Wrong working directory | Command runs in a directory lacking source/manifests | Log working directory and verify input paths |
| Unmatched globs | File-matching patterns return empty lists | Log matched file counts and test globs |
| Overly broad ignores | Critical files excluded from scan | Retain ignore configs, review diffs and excluded counts |
| Unsupported parsers | Unsupported/parse error warnings appear | Inspect logs, parser coverage, and file types |
| Database download failure | Scanner runs with stale data or no advisories | Log database version, timestamp, and update errors |
| Authentication failure | Registry/API returns 401/403 while wrapper ignores it | Verify connectivity, permissions, and auth logs |
| Timeouts | Scan terminates before finishing | Check duration, timeout events, and process status |
| Skipped scan | Workflow conditions skip the job | Check job states and `if`/rules expressions |
| Lost report | Wrong output path or failed artifact upload | Verify file existence, size, schema, and upload status |
| Overly tight filters | Output limited to narrow categories or high severities | Retain full raw results and filter configs |
| Broad suppressions | Findings stripped by baselines/ignore files | Review suppressions, owners, scope, and expiries |

Some scanners fall back to cached databases when update services fail. That may be intentional operational resilience, yet gates must know how stale the data is and whether policy permits it. Never record `database_updated=true` merely because the update step was invoked.

## 7. Checking Coverage and Target Counts

Coverage is not just total file count. Depending on the scanner, coverage can be measured by files, packages, dependencies, resources, image layers, binaries, endpoints, or rules executed. Define units and expectations per scan type.

Examples:

- SAST: analyzed source files, recognized languages, excluded files, and parser errors.
- SCA: recognized manifests/lockfiles, direct/transitive dependencies, and supported ecosystems.
- IaC: analyzed templates/resource types, unresolved modules, and skipped resources.
- Container: image digest, layer count, recognized package databases, and unparseable files.
- Secret scan: scanned files/blobs/commits, Git history scope, and ignore patterns.
- DAST: base URL, crawled/tested endpoint counts, auth states, and rate-limited requests.

Do not set one universal coverage threshold across every tool. Set baselines per repository and scan type, then alert on abnormal drops. If a repository usually has 1,200 source files scanned by SAST yet a new run inspects only 3 files, hold the zero-finding result for investigation rather than passing it.

## 8. Checking Data and Rule Set Freshness

A scan may complete cleanly while relying on stale data. SCA depends on advisory feeds; image scanners need vulnerability databases; IaC scanners use rule bundles; DAST relies on test configs and targets. `Execution=success` does not equal `data=fresh`.

Metadata to store:

- Scanner name and version.
- Rule bundle/database/feed version or revision.
- Most recent data update timestamp.
- Scan start and end timestamps.
- Update status: `success`, `cached`, `stale`, `unavailable`, or `not applicable`.
- Policy version and severity threshold.
- Source/target configuration used.

Policies may allow cached data for a bounded window during feed outages, provided explicit freshness thresholds exist. If data exceeds the threshold, execution status may be `COMPLETED` while security decision status is `UNKNOWN` or `STALE`. Keeping these two fields separate avoids falsifying execution history.

## 9. Distinguishing No Findings from Lack of Data to Evaluate

A scanner may find no dependencies because a repository has no supported manifests, or because manifests went unrecognized. Those two situations differ sharply.

Examples:

- A repository verified to contain only documentation with no packages/build artifacts: may be concluded "not applicable" for certain scan types if confirmed by inventory.
- A repository containing `package-lock.json` that SCA failed to parse due to lockfile version: cannot conclude there are no vulnerabilities.
- An image lacking a package database: the scanner might miss OS packages; binaries, language packages, and parser limits still need assessment.
- An IaC scanner lacking support for a new provider: those resources remain unassessed.

`NOT_APPLICABLE` should be used only when policy confirms the check does not apply to the target, backed by inventory evidence and explicit rationale. `NO_TARGETS` does not automatically equal `NOT_APPLICABLE`; it may indicate a broken path or selector.

## 10. Handling Timeouts, Cancellations, and Resource Exhaustion

Timeouts frequently arise on large repositories, broad DAST crawls, under-resourced scanners, or slow upstream dependencies. When a process terminates early, outputs may cover only the portion scanned so far.

Workflow:

1. Record start time, timeout limit, actual duration, and termination reason if known.
2. Preserve partial reports while marking them `PARTIAL` or `TIMED_OUT`.
3. Never treat findings from a partial run as representing the whole target.
4. Retry within bounds for transient errors; avoid infinite retry loops.
5. Adjust resource/time budgets based on measured telemetry rather than arbitrarily bumping timeouts.
6. Shard scans across modules or targets where possible, then aggregate coverage.
7. If still unable to finish, route operational findings to owners and hold gates per policy.

Never run `timeout ... || true` or cancel jobs and emit empty reports. If development pipelines must continue while scanners are repaired, surface `degraded`/`unknown` status and prevent production promotion past mandatory gates.

## 11. Handling Authentication, Network, and Dependency Service Errors

Scanners may require tokens to read private registries, cloud APIs, advisory services, or DAST endpoints. If credentials fail or lack permissions, tools can scan public parts while silently skipping private parts.

Check:

- HTTP/API statuses and authentication/authorization errors.
- Whether registries/repositories are reachable using the job's exact identity.
- Whether tokens have proper scopes and have not expired.
- Whether DNS, proxies, TLS certificates, and network egress work properly.
- Whether scanners silently fall back to public sources or stale caches.
- Whether any targets were skipped after access errors.

Never log tokens or secrets while debugging. Log identity, scope, endpoint, and sanitized error codes. If a scanner reads only a subset of registries/projects, reports must reflect the missing scope.

## 12. Reports Must Carry Sufficient Metadata for Verification

Reports act as evidence for a scan run. If a report lists only findings without target, tool version, or execution status, reviewers cannot tell whether it is trustworthy.

Minimum metadata should include:

- Run ID/job ID and execution status.
- Scanner name, version, and command/config profile.
- Repository, commit, branch/ref, or artifact/resource digest.
- Target count, scanned count, skipped count, and unsupported count where provided.
- Start/end timestamps and timeout/cancel indicators.
- Rule/database/feed version and freshness.
- Raw exit code and adapter mapping version.
- Report path, checksum, schema/version, and parse status.
- Finding counts by severity/category.
- Suppression/exclusion summary and policy version.

Not every scanner emits all fields. Wrappers can enrich metadata from CI job context and inventories, yet must never claim the scanner checked targets merely because they were passed on the command line. Distinguish `requested_targets` from `scanned_targets`.

## 13. Normalized Output Sample

An internal wrapper can produce a JSON summary so policy engines process results consistently. The example below illustrates a completed scan with zero findings:

```json
{
  "schema_version": "1.0",
  "run_id": "ci-8421-job-sca",
  "tool": {
    "name": "example-sca",
    "version": "4.8.2"
  },
  "execution": {
    "status": "COMPLETED",
    "raw_exit_code": 0,
    "started_at": "2026-12-14T10:00:00Z",
    "finished_at": "2026-12-14T10:01:32Z"
  },
  "scope": {
    "repository": "team/service-api",
    "commit": "<commit-sha>",
    "requested_targets": 3,
    "scanned_targets": 3,
    "skipped_targets": 0,
    "unsupported_targets": 0
  },
  "data": {
    "database_version": "2026-12-14T08:00Z",
    "freshness": "CURRENT"
  },
  "report": {
    "path": "reports/sca.json",
    "parse_status": "VALID",
    "findings_total": 0
  },
  "decision": {
    "status": "COMPLETED_NO_FINDINGS",
    "policy_version": "sca-policy-12"
  }
}
```

Run ID, commit, and timestamp values are illustrative only. Internal schemas must define required fields, data types, timestamp conventions, and `null` representation. Never let a job fabricate summaries claiming `scanned_targets=3`; adapters must derive counts from scanner metadata or trusted logs.

Error state example:

```json
{
  "execution": {
    "status": "FAILED",
    "raw_exit_code": 2
  },
  "scope": {
    "requested_targets": 3,
    "scanned_targets": 0,
    "skipped_targets": 3
  },
  "report": {
    "parse_status": "MISSING",
    "findings_total": null
  },
  "decision": {
    "status": "UNKNOWN",
    "reason": "scanner could not access required registry"
  }
}
```

When a report is missing, `findings_total` should be `null` or undetermined, never `0`. Zero signifies a valid report was parsed with no findings in that scope.

## 14. Separating Scanner Status from Policy Decisions

Scanners provide observations; policy engines make decisions. A scan may be `COMPLETED_WITH_FINDINGS`, yet policy allows continuation when findings are low severity with valid exceptions. Conversely, `COMPLETED_NO_FINDINGS` may still fail eligibility if coverage is low, data is stale, or another mandatory scanner did not run.

Two-tier model:

| Execution/Evidence State | Policy Decision | Meaning |
|---|---|---|
| Completed, zero findings, coverage/freshness met | `ALLOW` | Scan found no issues and policy accepts the evidence |
| Completed, findings | `DENY` | Findings breach thresholds or policy |
| Completed, findings | `ALLOW_WITH_EXCEPTION` | Scoped, time-bound valid exception exists |
| Completed, zero findings but insufficient coverage | `HOLD` | Insufficient scope to conclude |
| Failed/timeout/no report | `HOLD` or `DENY` | No trustworthy result |
| Skipped while scan is mandatory | `DENY` | Mandatory gate was not executed |
| Policy-confirmed not applicable | `ALLOW` or `NOT_REQUIRED` | Scan does not apply, backed by supporting evidence |

Never use `PASS` for every case where policy allows proceeding. When findings are allowed under an exception, store `ALLOW_WITH_EXCEPTION` explicitly so audits do not mistake it for zero findings.

## 15. Placing Gates in CI/CD and Handling `continue-on-error`

Some CI platforms let failed jobs allow pipelines to continue or mark steps optional. This helps experimental scans, yet poses danger on mandatory gates lacking secondary status checks.

Rules:

- Identify which scans are mandatory for merge, publication, and deployment.
- Never set `allow_failure`, `continue-on-error`, or equivalents on mandatory gates unless a mechanism preserves `UNKNOWN` and blocks downstream releases.
- If a scan is optional in pull requests, never reuse its `skipped` result as production evidence.
- Downstream jobs must verify execution status and report artifacts rather than just checking for a green pipeline.
- Gate verdicts must be emitted by trusted components rather than relying on variables written by untrusted jobs.
- Retries apply only to transient errors, are bounded, and preserve attempt history.

Hypothetical YAML example:

```yaml
security_scan:
  script:
    - run_scanner --report reports/scan.json
    - normalize_scan_result reports/scan.json > reports/scan-summary.json
  artifacts:
    when: always
    paths:
      - reports/scan.json
      - reports/scan-summary.json

release_gate:
  needs: [security_scan]
  script:
    - verify_scan_execution_and_coverage reports/scan-summary.json
    - evaluate_security_policy reports/scan-summary.json
    - publish_by_digest
```

This is pseudocode; field names and artifact behavior depend on the CI provider. `when: always` merely collects reports when the job finishes; it does not turn scan errors into pass. Release gates must inspect internal report status and block if reports are missing or invalid.

## 16. Handling Exit Codes with Tool-Aware Adapters

A good adapter translates scanner-specific outputs into a normalized schema. Adapters must understand version, command flags, and exit-code contracts. Never write a generic shell wrapper assuming "exit 0 is pass, non-zero is error" for all scanners, nor swallow exit codes just to keep pipelines green.

Conceptual logic:

```text
result = execute(scanner_command)
raw_code = result.exit_code
report = locate_report(expected_path)

if result.timed_out:
    execution_status = TIMED_OUT
elif result.cancelled:
    execution_status = CANCELLED
elif not report.exists:
    execution_status = FAILED
elif not parse_with_expected_schema(report):
    execution_status = INVALID_REPORT
elif adapter_maps_code_to_completed_with_findings(raw_code, tool_version, config):
    execution_status = COMPLETED
elif adapter_maps_code_to_completed_no_findings(raw_code, tool_version, config):
    execution_status = COMPLETED
else:
    execution_status = FAILED

if execution_status == COMPLETED:
    verify_scope_and_coverage(report, scanner_logs, expected_inventory)
    findings = parse_findings(report)
    decision = evaluate_policy(findings, coverage, freshness)
else:
    decision = HOLD_OR_DENY
```

Exit-code mapping functions must be implemented per scanner and version. If a tool returns a "finding threshold exceeded" exit code while emitting a valid report, execution may be `COMPLETED` while policy decision is `DENY`. If the exit code signals parser or authentication failure, never treat it as completed.

## 17. Distinguishing Failed Scans from Scans Finding Vulnerabilities

These two error classes require different responses:

- **Security finding:** scanner finished and discovered issues in the target. Needs triage, fixing, or exception handling.
- **Execution failure:** scanner could not assess the target completely. Needs environment/tool/config fixes and re-execution.

Examples:

| Scenario | Type | Handling Path |
|---|---|---|
| SCA finds dependency with threshold-exceeding CVE | Security finding | Block per policy, upgrade, or controlled exception |
| SCA fails to download advisory database | Execution/data failure | Hold gate, restore feed, or bounded retry |
| IaC scan finds public storage | Security finding | Fix policy/resource and re-scan |
| IaC parser fails to read module | Coverage/execution failure | Add module support, extend parser, or controlled manual review |
| Container scan cannot reach private registry | Execution/access failure | Fix credentials/network; never conclude zero findings |
| DAST finds endpoint with auth flaw | Security finding | Investigate and remediate |
| DAST fails to log into target | Execution/coverage failure | Fix test identity or target config and re-run |

Do not open vulnerability tickets for every scanner crash, yet never clear gates by labeling operational failures "false positive." Create distinct incident/operational findings with owners and resolution SLAs.

## 18. Safe Retries Without Masking Failures

Retries help when scanners hit transient errors such as registry timeouts or intermittent advisory services. However, retries can hide config issues if wrappers retain only the final attempt and discard earlier history.

Retry design:

- Retry only explicitly classified transient failures.
- Bound retry count and total duration.
- Retain status, exit code, duration, and errors for each attempt.
- Never alter target, severity, or policy across attempts unrecorded.
- Never apply a successful retry to a different target or commit.
- If all attempts fail, final status is `FAILED`/`UNKNOWN`—never zero findings.
- If early attempts wrote partial reports, never merge attempt outputs into a completed result unless the adapter defines explicit merge semantics.

Example: the first scan of image digest `D1` times out; on retry, the pipeline resolves a mutable tag to digest `D2` and succeeds. Never attach `D2`'s result to `D1`'s release record. Every attempt must preserve its exact target digest.

## 19. Partial Scans and Aggregating Multiple Scanners

A pipeline may run SAST, SCA, secret scanning, IaC scanning, image scanning, and DAST. Some succeed while others fail. Never aggregate only successful scanners and report an overall security pass.

Aggregations must preserve per-scanner states:

| Scanner | Execution | Coverage | Findings | Gate |
|---|---|---|---:|---|
| SAST | Completed | Met | 0 | Allow candidate |
| SCA | Completed | Met | 2 | Deny per severity policy |
| Secret scan | Completed | Met | 0 | Allow candidate |
| IaC scan | Partial | Missing module | 0 | Hold |
| Image scan | Failed | Undetermined | null | Hold |

Aggregate verdicts must show `DENY` when blocking findings exist; `HOLD/UNKNOWN` when any mandatory check is incomplete; and `ALLOW` only when all mandatory gates completed, coverage/freshness met requirements, and policy shows zero blocking findings. An optional skipped scanner may record `NOT_REQUIRED` per policy while keeping its own distinct status.

Never combine findings from reports covering different targets or digests. For example, an SCA report from a new commit plus an image scan from an older commit do not form valid evidence for one release.

## 20. Checking Report Artifacts and Evidence Integrity

Scanner reports are inputs to policy engines; if swapped, missing, or mismatched, gate decisions break. Protect reports like other pipeline artifacts.

Controls:

- Generate reports in scanner jobs and store them via CI artifact mechanisms with restricted access.
- Bind reports to run ID, commit, target digest/resource, and tool version.
- Compute report digests or sign/attest reports when assurance levels require.
- Prevent untrusted jobs from modifying reports after scanners finish.
- Parse strictly against supported schemas/versions; reject truncated or malformed files.
- Retain controlled raw outputs/logs for investigation while redacting secrets.
- Release controllers fetch reports from trusted artifact stores/control planes, never from summaries generated in release-job workspaces.

A signed report can still carry wrong conclusions if the scanner was misconfigured or compromised. Signatures protect integrity and producer provenance; scanners, policies, and inputs require independent protection.

## 21. Suppressions and Baselines Can Distort Zero Findings

Suppressions filter verified false positives or approved exceptions. If overly broad or lacking expiries, reports can show zero findings while real issues persist.

Managing suppressions:

- Record finding/rule ID, resource/path, rationale, and approver.
- Scope tightly to exact repository, file, image digest, or resource.
- Enforce expiries and responsible review owners.
- Never use repository-wide wildcards when only one finding needs exemption.
- Retain both `findings_raw` before suppression and post-suppression results.
- Audit every suppression and baseline change.
- Revalidate suppressions whenever code/resources/digests change.

Reports should distinguish `findings_raw`, `findings_suppressed`, and `findings_effective`. Even when the UI shows effective count `0`, reviewers need visibility into which findings were exempted and why.

## 22. Distinguishing "Not Applicable" from "Did Not Run"

Certain scan types may be unnecessary for specific repositories or artifacts. For instance, a documentation-only repository needs no image scan; an artifact not deployed to Kubernetes needs no Pod manifest check. However, `NOT_APPLICABLE` decisions require justification.

Requirements for `NOT_APPLICABLE`:

- Inventory or metadata proving the target falls outside scan scope.
- Policy defining conditions for non-applicability.
- Owner or adapter confirmation of the decision.
- Recorded rationale, policy version, and timestamp.
- Re-evaluation whenever repository/artifact types change or new targets appear.

`SKIPPED` means only that the job did not run. It does not mean `NOT_APPLICABLE`. A job skipped due to branch conditions, dependency failures, or workflow misconfiguration remains an unexecuted scan. Never use `if: false` or path filters to make mandatory gates disappear without an alternative policy control.

## 23. Designing Non-Misleading Dashboards

Dashboards often collapse results into green/red badges or finding counts. Displaying simply `0` misleads users into assuming everything was scanned and safe.

Dashboards should surface at minimum:

- Execution status: `completed`, `partial`, `failed`, `timed out`, `skipped`.
- Finding status: `zero`, `findings present`, or `unknown`.
- Coverage: requested/scanned/skipped/unsupported targets.
- Data freshness: `current`, `stale`, `unavailable`, or `not applicable`.
- Evidence status: report `valid`/`missing`/`invalid`.
- Policy decision: `allow`, `deny`, `hold`, `allow with exception`, or `not required`.
- Commit, artifact digest, resource/environment, and run ID.
- Access-controlled links to reports and logs.

Example displays:

| Display | Accurate Meaning |
|---|---|
| `0 findings · scan complete · coverage 100%` | Zero findings within scanned scope, execution/coverage conditions satisfied |
| `0 findings · partial scan · 2 targets skipped` | Empty result for scanned subset, insufficient to pass |
| `findings: unknown · scanner timeout` | No conclusion regarding findings |
| `not required · policy reason recorded` | Scan confirmed not applicable per policy |
| `3 findings · 1 blocking` | Scan completed; policy blocks due to blocking finding |

Never color a job green solely because a wrapper exited `0` when reports are missing or scanner status is invalid. Green must reflect the final policy decision and verified evidence state.

## 24. Example Pipeline Scan Result Handling

The pseudocode below illustrates separating execution from policy:

```text
scan_result = run_adapter(scanner, target, config)

if scan_result.execution_status != COMPLETED:
    record_operational_failure(scan_result)
    block_or_hold_required_gate()
else:
    assert scan_result.report_parse_status == VALID
    assert scan_result.target_identity == expected_target
    assert scan_result.coverage meets policy.minimum_coverage
    assert scan_result.data_freshness meets policy.freshness

    if scan_result.findings violate policy:
        record_security_findings(scan_result)
        deny_gate()
    else:
        record_no_findings_with_scope(scan_result)
        allow_candidate_if_all_other_gates_pass()
```

This is descriptive logic, not production code. `COMPLETED` conditions must be determined by the scanner adapter; coverage and freshness need concrete units and thresholds. If a required field is absent, status must be `unknown` or a documented policy exception—never auto-defaulting to pass.

## 25. Shell Example: Preserving Exit Code, Report, and Status Separately

A shell wrapper must preserve raw exit codes and check report existence/validity before forwarding results. The snippet below is a structural pattern; exit-code mapping must be replaced with verified logic for your exact scanner:

```sh
#!/bin/sh
set -u

report="reports/scan.json"
log="reports/scanner.log"
mkdir -p reports
rm -f "$report"

scanner --input . --format json --output "$report" >"$log" 2>&1
raw_exit=$?

if [ ! -s "$report" ]; then
  echo "scan status=FAILED reason=missing_or_empty_report exit=$raw_exit" >&2
  exit 2
fi

if ! validate_scanner_report "$report"; then
  echo "scan status=INVALID_REPORT exit=$raw_exit" >&2
  exit 2
fi

# Adapter-specific logic must classify raw_exit as completed-with-findings,
# completed-without-findings, or execution failure.
classify_scanner_result "$raw_exit" "$report" "$log"
```

Do not use this snippet verbatim if a scanner follows different exit-code rules or legitimately produces empty-byte reports. `validate_scanner_report` and `classify_scanner_result` must implement the exact tool's schema and documented semantics. Deleting old reports beforehand prevents mistaking prior run outputs for the current run's output.

## 26. Avoiding Stale Report Artifacts

A common bug occurs when a scanner fails yet the pipeline uploads an older report left behind in the workspace. Downstream jobs see the file and mistakenly assume the fresh scan passed.

Controls:

- Use clean workspaces or delete output paths before every run.
- Store reports under directories scoped to run ID/attempt ID.
- Record timestamps and target identities inside metadata.
- Verify the report was created after the current run started.
- Validate checksum, schema, and target counts.
- Never fetch reports from caches or other job workspaces without producer identity and integrity evidence.
- On retries, store reports per attempt; select only valid completed attempts per policy.

When CI providers manage artifacts natively, confirm artifact references belong to the exact job attempt. Never reuse a shared artifact name that gets overwritten without versioning or run IDs.

## 27. Controlling Scanner Configuration Changes

Options like `--severity`, `--ignore-unfixed`, `--skip-dirs`, `--exclude`, `--offline-scan`, `--timeout`, and target selectors alter scan scope or reporting behavior. Changing them unreviewed can produce zero findings solely due to tightened filters.

Configuration governance:

- Store scanner configs in protected repositories or policy services.
- Review every change to filters, ignores, severities, and target selectors.
- Record effective configuration/config hash inside report metadata.
- Never allow untrusted pull requests to alter gate configurations for themselves.
- Compare coverage/finding counts against baselines to catch unexpected drops.
- Separate experimental configs from release/production configs.
- Version adapters and exit-code mappings.

When upgrading scanners, inspect changes to report schemas, parser behavior, exit codes, and rule coverage. Never assume a new version preserves exact semantics from prior releases.

## 28. Responding When a Pipeline Falsely Reports Zero Findings

If a scanner is discovered to have failed or skipped targets while pipelines reported pass, treat it as a control failure. Impact scope depends on scan type and which artifacts passed the gate.

Steps:

1. Halt further promotions/deployments through the affected gate.
2. Identify affected run IDs, commits, artifact digests, scanner/versions, configs, and policy versions.
3. Inspect raw logs, exit codes, reports, target counts, parser errors, and database freshness.
4. Determine the time window and releases that relied on false passes.
5. Re-run scans on exact targets/digests with verified configurations.
6. Assess newly surfaced findings and decide on quarantine, rebuild, patching, or corrective deployments.
7. Fix adapters, timeouts, credentials, selectors, artifact handling, or gate logic.
8. Add regression tests simulating the failure and proving gates reject `unknown` states.
9. Record an incident record and notify owners per internal procedures.

If SCA skipped private registries, assess dependencies potentially fetched from uncontrolled sources. If IaC scanning failed to parse modules, identify applied resources. If image scanning used stale databases, re-evaluate digests published during that window.

## 29. Operational Metrics to Detect Scan Quality Degradation

Tracking finding counts alone is insufficient. A scanner may report fewer findings because coverage shrank or databases broke. Useful metrics:

- Percentage of mandatory scans completing successfully.
- Percentage of runs with valid stored reports.
- Ratio of scanned targets to requested targets.
- Counts of unsupported, skipped, parse-error, and timed-out targets.
- Average age of vulnerability databases/rule bundles.
- Percentage of runs ending `unknown`/`error` where pipelines still proceeded.
- Percentage of reports carrying valid target identities and commits/digests.
- Anomalous shifts in file/resource counts or finding counts.
- Retry counts and success rates by failure cause.
- Scanner error resolution time and gate recovery time.

Trigger alerts on sudden coverage drops, databases exceeding freshness limits, or declining completion rates. Never set "zero findings" as a standalone KPI; doing so incentivizes suppressions or shrinking scan scope rather than improving security.

## 30. Checklist Before Accepting a Zero-Finding Result

Before marking a scan `COMPLETED_NO_FINDINGS`, confirm:

- [ ] The scanner actually executed in the current run/attempt.
- [ ] The process exited with a documented completion status for that exact tool version.
- [ ] Raw exit code is recorded and mapped through the tool-specific adapter.
- [ ] The report was generated in the current run, exists, parses cleanly, and passes schema validation.
- [ ] The report binds to the exact repository/commit, artifact digest, or resource snapshot.
- [ ] Requested and scanned target counts align with inventory/baselines.
- [ ] No critical targets were skipped, unsupported, or errored in parsers beyond policy thresholds.
- [ ] Rule set, database/advisory feed, and policy versions are recorded and sufficiently fresh.
- [ ] Severity/filter/ignore/suppression configs did not inadvertently strip findings.
- [ ] No unhandled timeouts, cancellations, authentication errors, or network errors occurred.
- [ ] No stale reports or reports from other attempts/commits/digests were reused.
- [ ] Raw findings and suppressed findings are tracked distinctly.
- [ ] Policy decisions are stored separately from execution status.
- [ ] All other mandatory scanners also completed; one scanner's result is never extrapolated across the whole pipeline.
- [ ] Downstream gates reject `FAILED`, `PARTIAL`, `SKIPPED`, `NO_TARGETS`, `INVALID_REPORT`, and `UNKNOWN` when checks are mandatory.

## 31. Application Principles

State "no findings detected" only when the scanner completed, reports are valid, targets match, coverage meets expectations, and data/rule sets comply with policy. If tools time out, fail authentication, lack databases, fail parsing, find no targets, or produce invalid reports, evidence is insufficient—never convert zero findings into a pass status.

Keep execution status, coverage, freshness, findings, and policy decisions separate. Normalize exit codes per scanner/version, protect reports by run ID and digest, and store both raw and mapped statuses. When partial scans or operational failures occur, hold/deny mandatory gates, retry within bounds, and investigate root causes. This prevents pipelines from releasing artifacts merely because a scanner went silent or failed to run.
