# Verifying Failed Tools or Missing Reports Are Never Treated as Passing Scans

A security scan is only valuable when the tool ran properly, evaluated the right target, generated valid evidence, and had its results translated by a policy engine into an explicit decision. Pipelines must never treat a scan as passing merely because the scanner job finished, no report was found, an empty findings list was returned, or no obvious error surfaced. **Absence of valid scan evidence means unknown security status**, not absence of vulnerabilities.

In `DEVSECOPS_PIPELINE_SECURITY`, scanner results must be verified independently of the job's exit status. Gates must verify tool identity, version, target digest/commit, timestamp, execution status, coverage, report integrity, and policy revision. If a tool fails, times out, gets skipped, scans the wrong target, emits an unexpectedly empty report, or produces no report, the status must be `UNKNOWN`, `INCOMPLETE`, or `ERROR`, and release actions must be held per policy.

Core principle: **zero findings only means the scanner reported no findings within the scope it scanned; it does not prove the scanner ran successfully or that the target is safe**. Issue a `PASS` decision only when complete, valid evidence exists for the exact target and policy permits proceeding.

## 1. Distinguishing Execution Status, Reports, and Security Decisions

Do not collapse all outcomes into a single `success` field. Separate at least three layers:

| Layer | Question | Example statuses |
|---|---|---|
| Tool execution | Did the scanner launch and reach a valid terminal state? | `SUCCEEDED`, `FAILED`, `TIMED_OUT`, `CANCELLED`, `NOT_STARTED` |
| Scan evidence | Does the report exist, parse cleanly, match schema, match target, and achieve coverage? | `VALID`, `MISSING`, `EMPTY_UNEXPECTED`, `INVALID`, `PARTIAL`, `STALE`, `WRONG_TARGET` |
| Policy decision | Does sufficient evidence exist to permit the next action? | `PASS`, `FAIL`, `HOLD`, `UNKNOWN`, `EXEMPTED` |

For example, a scanner may complete successfully and discover a critical finding: execution is `SUCCEEDED`, report is `VALID`, policy decision is `FAIL`. Conversely, a job may finish with exit code 0 yet produce no report: execution metadata might show `SUCCEEDED` according to a wrapper, report is `MISSING`, and policy decision must be `UNKNOWN` or `HOLD`.

Never use `0 findings` as the scan status. Finding count is data inside a valid report; it never substitutes for execution status, coverage, or validity.

## 2. Standard Status Model for Security Scans

A unified model keeps CI, scanner adapters, evidence collectors, and policy gates from interpreting results inconsistently.

| Field | Meaning | Example values |
|---|---|---|
| `execution_status` | Scanner process status | `SUCCEEDED`, `FAILED`, `TIMED_OUT`, `CANCELLED`, `NOT_STARTED` |
| `report_status` | Emitted report status | `PRESENT`, `MISSING`, `EMPTY`, `INVALID`, `PARTIAL` |
| `target_status` | Whether the report references the right target | `MATCH`, `MISMATCH`, `UNKNOWN` |
| `coverage_status` | Whether required scope was fully evaluated | `COMPLETE`, `PARTIAL`, `NOT_APPLICABLE`, `UNKNOWN` |
| `freshness_status` | Whether tool/ruleset/data meet currency requirements | `CURRENT`, `STALE`, `UNKNOWN` |
| `integrity_status` | Whether the report is intact and from an authenticated producer | `VERIFIED`, `FAILED`, `UNKNOWN` |
| `policy_decision` | Whether the gate permits the action | `PASS`, `FAIL`, `HOLD`, `UNKNOWN`, `EXEMPTED` |

Actual schemas may use different field names, yet must preserve these distinctions. Never infer missing statuses from default values such as `false`, `0`, or empty strings.

## 3. Minimum Conditions for a Valid Scan

Before a gate evaluates findings, verify:

- The exact approved scanner binary/container/action was invoked.
- Tool version and ruleset/database version are recorded.
- Target is pinned via commit SHA, artifact digest, or stable resource snapshot.
- The scanner completed without timing out, cancelling, or being unexpectedly killed.
- The report exists, is readable, parses cleanly, and conforms to a supported schema.
- The report references the exact target, project, and run/job/attempt.
- Coverage satisfies required scope; no mandatory components/files/manifests were silently skipped.
- The report was emitted by an authenticated scanner identity or adapter.
- Report digest/signature or integrity metadata is verified where supported.
- The policy engine holds full context and the current policy revision for evaluation.

If any mandatory condition is missing, the scan cannot become `PASS`. The cause may be categorized as `UNKNOWN`, `INCOMPLETE`, or `ERROR`, but the gate must hold according to defined behavior.

## 4. Why a Missing Report Is Not a Clean Report

A missing report file can stem from completely different causes:

- The scanner failed to start due to dependency, image pull, or permission failures.
- The scanner launched but crashed before writing output.
- The job timed out or the runner was preempted.
- Wrong output path, unmounted volume, or failed artifact upload.
- The scanner did not support the target while a wrapper returned exit code 0.
- The report was deleted by cleanup, retention, or upload steps.
- The adapter received no response or failed to parse a new format.
- The scanner ran on a different branch/job rather than the current run.
- A conditional step was unintentionally skipped.

These situations cannot be distinguished by counting findings. When a report is missing, the pipeline has zero basis to conclude no findings exist. The gate must flag an evidence gap and hold dependent actions.

## 5. Valid Empty Reports vs. Unexpected Empty Reports

A report containing zero findings can be valid when the scanner completed and its schema explicitly shows the target was evaluated. However, a 0-byte file, empty JSON object, or empty findings list lacking execution/coverage metadata is insufficient proof.

| Output form | Interpretation |
|---|---|
| Valid report with target, tool version, completion metadata, coverage, and `findings: []` | Policy can evaluate with zero findings |
| 0-byte file | `EMPTY_UNEXPECTED`; not a passing scan |
| JSON `{}` or YAML lacking schema/target/status | `INVALID` or `UNKNOWN` |
| Report containing header only, missing completion marker | `PARTIAL` or `INVALID` |
| Report showing `findings: []` while scan status failed | `INVALID` for passing the gate |
| Report belonging to another target | `WRONG_TARGET`; inapplicable to current release |

If a scanner defines an empty report as valid output, the adapter must inspect other metadata proving scan completion. Never accept an empty file merely because the file exists.

## 6. Identifying Targets by Commit or Digest

Gates must know precisely which object was scanned. Branches, tags, package names, or image tags can change after scanning.

For source scans, store repository ID, full commit SHA, ref, and associated workflow revision. For binaries/packages/containers, store content digest and registry/repository. For IaC, store the digest of the evaluated plan or snapshot. For deployment configs, store manifest/config revision and environment target.

Reject reports naming only `main`, `latest`, `release`, or `service-api:stable` unless mappable to an immutable revision/digest. When a build produces multiple artifacts, each report must specify its corresponding artifact digest.

## 7. Verifying Reports Belong to the Right Run and Attempt

Stale reports or reports from other jobs can accidentally attach to the current run if pipelines use shared paths or fixed filenames.

Every report must bind to:

- CI provider/project ID.
- `run_id`, `job_id`, and `attempt_id`.
- Scanner producer identity and tool version.
- Target commit/digest.
- Report ID, creation time, and completion time.
- Report content digest or immutable object version.

Never pick the newest report in a shared directory as the current run's report. Use run-generated object IDs/manifests, scope storage paths by run/attempt, and verify parent lineage.

## 8. Verifying Freshness of Scanners and Detection Data

A scanner can succeed while running outdated rulesets, vulnerability databases, or policies. Freshness is distinct from execution success.

Records should include:

- Scanner name, version, and image digest.
- Ruleset/plugin/signature database version.
- Database build/update timestamp.
- Scan start and completion timestamps.
- Policy profile and revision.
- Freshness threshold by scan type.

If a database fails to update, the scanner may still generate a report, yet freshness must be `STALE` or `UNKNOWN`. Gates enforce corresponding policies; never treat stale reports as passes merely because zero findings were reported.

## 9. Verifying Coverage and Excluded Scope

A report may be syntactically valid while the scanner evaluated only part of the target. For example, SCA failed to read a manifest, SAST skipped generated source, a container scanner could not read a layer, or an IaC scanner ignored dynamically loaded modules.

Coverage must report:

- Expected target inventory vs. actual count analyzed.
- Scanned files, modules, packages, layers, image platforms, or resources.
- Skipped/excluded items and rationale.
- Parser/engine errors and unsupported constructs.
- Configured scan depth/profile and limits.
- Coverage percentage where meaningfully defined.

Do not rely solely on aggregate coverage percentages when a critical component was skipped. Policies may mandate 100% coverage for required target groups or define explicit rules for approved exclusions.

## 10. Verifying Report Integrity and Origin

Reports can be substituted, altered, or forged if stored inside workspaces writable by untrusted jobs. Gates should fetch reports from storage carrying producer identity and integrity metadata.

Controls:

- Scanner adapters issue report IDs and content digests.
- Collectors authenticate producer workload identities.
- Reports reside in dedicated object storage with appropriate versioning/immutability controls.
- Gates verify digests or signatures/attestations where available.
- Report metadata binds to run/job/attempt and target.
- Untrusted jobs cannot overwrite authoritative reports or policy decisions.
- Audit reads, exports, overwrites, deletes, and retention changes.

A hash proves content has not changed since hashing and protection occurred. It does not prove the scanner actually ran; trust in producer and control plane is still required.

## 11. Decision Rules: PASS, FAIL, HOLD, and UNKNOWN

An explicit decision model prevents technical failures from turning into successes.

| Condition | Recommended decision | Action |
|---|---|---|
| Scan complete, valid report, right target, coverage/freshness met, policy finds no violations above threshold | `PASS` | Permit next step per policy |
| Valid scan with findings exceeding threshold | `FAIL` | Block promotion/deployment; create remediation record |
| Scanner error, timeout, missing/invalid report, or unverifiable target | `UNKNOWN` or `HOLD` | Keep artifact in candidate/quarantine state; do not release |
| Partial scan completion, missing mandatory coverage | `HOLD` | Wait for supplemental scan or process exclusion per policy |
| Approved, unexpired, in-scope exception exists | `EXEMPTED` or `PASS_WITH_EXCEPTION` | Permit exact action and log full exception details |
| Scanner inapplicable to target per versioned policy | `NOT_APPLICABLE` | Skip gate only when exemption-by-design is approved |

Never map `UNKNOWN` to `PASS`. If a CI system relies solely on exit codes, adapters must translate `FAIL`, `HOLD`, and `UNKNOWN` into non-zero statuses or gate states blocking release.

## 12. Fail Closed for Critical Release Actions

For production deployments, artifact signing, release publication, or promotion to higher trust zones, missing mandatory evidence must block the action. This is fail-closed behavior: when control state cannot be verified, the system holds or denies the action.

Fail closed does not mean every pipeline freezes permanently during transient scanner errors. Retries, approved fallback scanners, or controlled exception processes may apply. Never automatically convert scanner errors into passes just to preserve throughput.

Define explicit behavior per action: internal artifact builds may continue in candidate state; public publishing or production deployment requires valid gates. Unpassed artifacts must carry explicit status and cannot be consumed by downstream jobs as release-approved.

## 13. Never Use `continue-on-error` to Bypass Gates

Some CI platforms allow jobs to continue even when a scanner returns an error. This helps collect additional diagnostics, yet a job allowed to continue does not mean the gate passed.

When using `continue-on-error`:

- Retain the scanner's original exit code.
- Record wrapper job status and scan status separately.
- Make the gate evaluator a mandatory job depending on scanner results and report validation.
- The gate evaluator must fail/hold if the scanner errored or the report is invalid.
- Release jobs must depend solely on the gate evaluator succeeding.
- Prevent users from mistaking a green workflow for security approval.

Never configure scanners as optional in release workflows without a managed policy exception. If a scanner is advisory, document clearly that it is not a mandatory security gate.

## 14. Handling Scanner Exit Codes

Depending on the scanner, exit codes can signal findings, tool errors, or configuration errors. Do not enforce a universal `0=clean`, `1=vulnerability`, `other=error` mapping without checking the specific tool version's semantics.

Each adapter must:

- Document exit code mappings by scanner/version.
- Distinguish finding thresholds from execution failures.
- Preserve raw exit codes alongside normalized statuses.
- Validate reports independently of exit codes.
- Treat unknown exit codes as `UNKNOWN`/`ERROR`.
- Test mappings upon scanner upgrades.

A tool may exit non-zero due to findings while emitting a complete report; the policy evaluator still needs to read the report to decide. Conversely, exit code 0 is insufficient if the report is missing or target mismatched.

## 15. Handling Timeouts, Cancellations, and Runner Interruptions

Timeouts are not passing scans. A job may be killed mid-scan before reports are flushed or uploaded.

Upon timeout/cancellation:

- Record timeout threshold, elapsed time, and termination reason.
- Determine whether the scanner emitted a partial report.
- Set `execution_status=TIMED_OUT` or `CANCELLED`.
- Mark reports `PARTIAL` if completion evidence is absent.
- Never use partial reports to satisfy full gates.
- Retry on a clean runner per policy against the same target digest.
- Retain attempt history to investigate runner instability.

If a scanner supports checkpoint/resume, accept results only after the tool confirms resume completed and the report documents full coverage/attempt lineage. Never stitch partial reports together by summing finding counts without verified semantics.

## 16. Handling Authentication, Permission, and Target Access Errors

A scanner may execute yet fail to read repositories, registries, artifacts, or cloud resources due to expired credentials, missing scopes, or authorization denies.

These failures must be clearly classified:

- `AUTHENTICATION_FAILED`: principal could not authenticate.
- `AUTHORIZATION_DENIED`: principal lacks target permissions.
- `TARGET_UNAVAILABLE`: target unreachable.
- `TARGET_NOT_FOUND`: wrong or nonexistent target reference.
- `UNSUPPORTED_TARGET`: scanner does not support target type.
- `PARTIAL_ACCESS`: only part of the inventory was readable.

Never interpret `access denied` or `not found` as zero findings. Log redacted source identity, target reference, and request ID for operator investigation. Never automatically widen scanner permissions beyond intended scope just to make scans pass.

## 17. Handling Parser Errors and Report Format Changes

Scanners may upgrade schemas, add enums, or rename fields. Older adapters may fail parsing or silently drop new findings without raising clear errors.

Measures:

- Pin and record report schema versions.
- Validate required fields, data types, and enums.
- Reject/quarantine unsupported schema versions.
- Never ignore unrecognized finding fields if they affect severity/target.
- Check target/finding counts and completion markers.
- Test adapters against fixtures for each tool version.
- Roll out scanner/adapter upgrades via canary.

If the parser cannot understand a report, status is `INVALID` or `UNKNOWN`; never fabricate an empty report so downstream jobs continue.

## 18. Detecting Truncated or Partially Written Reports

A file may exist without being fully flushed. Indicators include JSON/YAML parse errors, missing footers, mismatched record counts, wrong checksums, or incomplete object uploads.

Do not read files while the scanner process is still running unless streaming with explicit framing is supported. Once the process finishes:

- Confirm process completion and exit status.
- Confirm upload/close events succeeded.
- Parse the entire document.
- Check schema, footer/manifest, and record counts if present.
- Compute digests after the object is complete.
- Compare byte sizes/counts against producer metadata.
- Mark `partial` if any check fails.

Never treat file existence or a valid header as proof of a complete report.

## 19. Detecting Stale or Reused Reports

Shared workspaces/caches can cause a prior run's report to surface in a new run. This is severe because an old report might be clean while current source/artifacts remain unscanned.

Preventions:

- Create fresh output paths per run/job/attempt or object ID.
- Safely clean/initialize output directories prior to scanning.
- Never key caches solely on branch name or file path.
- Embed target digest, scanner version, run ID, and creation time inside reports.
- Verify freshness and parent run before gating.
- Never fall back to the latest report when the current report is missing.

If report ID or target digest mismatches, mark `STALE`/`WRONG_TARGET` and hold the gate.

## 20. Handling Skipped Scanners or Unmet Conditions

A scanner job may be skipped due to `if` clauses, path filters, branch rules, manual approvals, or skipped upstream dependencies. CI may still display the pipeline as green if the job is not required.

Explicitly define:

- Which change types require which scans.
- Which path filters are policy-approved.
- Who is authorized to skip/manually override.
- Which downstream jobs must depend on scan gates.
- How `NOT_APPLICABLE` and skip condition evidence are recorded.
- How unexpected job skips are detected.

If a scan is skipped while required by policy, the decision must be `HOLD` or `UNKNOWN`. Use `NOT_APPLICABLE` only when rules explicitly confirm the target is out of scope and those rules are version-managed.

## 21. Verifying `NOT_APPLICABLE` Conditions

`NOT_APPLICABLE` is not a loophole to drop scanners. Policies must define precisely which target types skip scans and why.

An exemption-by-design record should include:

- Specific target type and scope.
- Rule/policy ID and revision.
- Verifiable technical condition.
- Accountable owner.
- Evaluation timestamp and review deadline.
- Compensating controls if any.
- Decision producer and evidence reference.

For instance, a docs-only repository may skip container image scanning if no image is built. Yet it may still require secret scanning or dependency scanning per policy. Never apply a blanket `NOT_APPLICABLE` across all security checks.

## 22. Security Gates Must Be Independent of Scanner Jobs

If the scanner job itself writes `gate=PASS` into a workspace file it controls, a bug or altered script can forge results. Separate scanner execution from policy decisions:

1. Scanner runs with read permissions necessary for the target.
2. Scanner adapter emits report and execution metadata.
3. Evidence collector authenticates producer, target, schema, and integrity.
4. Policy evaluator reads verified report and policy revision.
5. Gate service issues a decision record with its own ID.
6. Release/deploy controllers accept only valid decisions matching exact artifact/action.

Untrusted jobs must not edit policies, forge report metadata, or override gate decisions. Decision-issuing authority must reside in a protected control plane.

## 23. Binding Gate Decisions to Specific Artifacts and Actions

A passing scan does not grant blanket permission for all future actions. Decisions need explicit subjects and scopes:

- Evaluated artifact digest or source commit.
- Scan type and report ID.
- Policy ID/revision and scanner/ruleset version.
- Permitted action: publish, sign, promote, or deploy.
- Permitted environment/channel/target.
- Validity window or freshness boundary.
- Exception reference if applicable.

If an artifact digest changes due to rebuild, repackaging, or transformation, prior decisions do not automatically carry over. Downstream steps must rescan or follow policies defining which evidence remains valid.

## 24. Controlling Fail-Open and Overrides

Fail-open permits actions when gates cannot be verified. For production releases, this poses major risk because scanner failures get mistaken for clean states.

If your organization requires emergency overrides, enforce:

- Incident/change ID and concrete business justification.
- Independent requester and approver.
- Exact artifact digest, target environment, and action.
- Short duration with automatic expiration.
- Minimal scope and compensating controls.
- Recording the decision as `EXEMPTED`/`OVERRIDDEN`, never altering the report to pass.
- Full auditing and post-action review.

Never allow indefinite overrides, wildcard targets, or self-approvals by the executing principal. Never grant exceptions to mask misconfigured scanners or recurring lost reports.

## 25. Safe Scanner Retry Procedures

Retries resolve transient failures yet can mask instability or yield varying reports. Define retry policies by error class:

- Bounded retries for transient infrastructure errors such as registry/network blips.
- Zero infinite retries for policy errors, unsupported targets, or authorization denies.
- Separate attempt IDs and logs per retry.
- Same pinned target digest/commit across attempts.
- Never reuse prior attempts' reports unless protocols support resume and lineage is proven.
- Limit concurrency to avoid overloading scanner services.
- After max retries, final status is `ERROR`/`HOLD`, never `PASS`.

Log retry reason, delay, attempt count, and final decision. If one attempt passes and another errors, policy must specify which attempt is authoritative; never silently pick the cleaner report.

## 26. Fallback Scanners and Multiple Scanners

Fallback scanners may operate when the primary service is unavailable, provided the alternative is approved for the identical target type and policy. A mandatory scan cannot be substituted with a tool evaluating a different scope.

Before failing over, verify:

- Tool/adapter appears in the approved inventory.
- Target type and scan scope are policy-equivalent.
- Ruleset/database freshness meets requirements.
- Report schema and evidence are verifiable.
- Severity/finding policy mappings are not unintentionally altered.
- Decision clearly identifies which scanner ran.

If no suitable fallback scanner exists, hold the release. Never treat scanner availability checks or health endpoints as proof the target was scanned.

## 27. Checking Scanner Service Health

Health checks indicate a service can receive requests, not that a specific scan completed and produced a valid report.

Distinguish:

- Liveness: process/service is alive.
- Readiness: service is ready for requests.
- Dependency health: required databases/rulesets/registries are reachable.
- Scan completion: specific job finished.
- Evidence validation: specific job's report is valid.

Never use HTTP 200 from a scanner API as a gate pass. Wait on a specific job/result ID, poll to a terminal state, and fetch the verified report.

## 28. Monitoring Drift and Scanner Behavior Changes

Upgrading scanners, adapters, plugins, or policies can alter finding counts, schemas, coverage, and exit code semantics. Drift must be detected before impacting all releases.

Practices:

- Pin tool images/actions by digest or immutable version.
- Record version and ruleset metadata inside reports.
- Run canaries against a managed test corpus.
- Compare schemas, coverage, and results between old and new versions.
- Alert on sudden drops in report counts/sizes or spikes in empty reports.
- Track execution failures, timeouts, and parser errors by version.
- Roll back scanners/adapters upon confirmed regressions.

A drop in findings is not automatically a regression; it may reflect remediation or ruleset updates. Cross-check target, coverage, version, and corpus baselines before drawing conclusions.

## 29. Validating Reports with Schemas and Invariants

Validators should verify more than clean parsing:

- Schema version is supported.
- Required fields and data types are valid.
- Tool identity/version and report ID exist.
- Target identity matches the request.
- Run/job/attempt lineage matches the CI control plane.
- Completion marker/status indicates terminal success.
- Coverage satisfies policy.
- Findings carry valid rule IDs, severities, and targets/locations.
- Report timestamps fall within reasonable bounds.
- Digest/integrity metadata matches the stored object.
- No unknown fields silently drop critical data during parsing.

If the validator must discard critical fields, the report is not trustworthy enough to pass. Retain the raw object in restricted storage for parser debugging and emit sanitized validation errors.

## 30. Example Verifiable Scan Result Record

The JSON below shows a completed scan, valid report, and separate policy decision:

```json
{
  "schema_version": "1.0",
  "scan_id": "scan-4821",
  "run_id": "run-9912",
  "job_id": "job-sca",
  "attempt_id": "attempt-1",
  "scanner": {
    "name": "approved-sca-adapter",
    "version": "4.2.1",
    "image_digest": "sha256:<scanner-image-digest>",
    "ruleset_version": "2026.12"
  },
  "target": {
    "type": "container-image",
    "digest": "sha256:<artifact-digest>"
  },
  "execution": {
    "status": "SUCCEEDED",
    "started_at": "2026-12-14T10:00:00Z",
    "completed_at": "2026-12-14T10:03:12Z",
    "exit_code": 0
  },
  "report": {
    "status": "VALID",
    "report_id": "report-4821",
    "content_digest": "sha256:<report-digest>",
    "coverage_status": "COMPLETE",
    "findings": []
  },
  "policy": {
    "id": "release-security-gate",
    "revision": "v18",
    "decision": "PASS"
  }
}
```

IDs, digests, and timestamps are placeholders. In real systems, execution metadata must originate from the CI/scanner control plane, target digests must be verified, and decisions must be issued by a trusted policy evaluator. Never let jobs self-report all fields and self-approve.

## 31. Example Missing Report and HOLD Decision

A scan job exiting with 0 yet missing a report must be explicitly represented:

```json
{
  "scan_id": "scan-4822",
  "run_id": "run-9913",
  "target_digest": "sha256:<artifact-digest>",
  "execution_status": "SUCCEEDED",
  "report_status": "MISSING",
  "coverage_status": "UNKNOWN",
  "integrity_status": "UNKNOWN",
  "policy_decision": "HOLD",
  "reason_code": "REQUIRED_SCAN_EVIDENCE_MISSING"
}
```

This represents insufficient evidence. Never replace `report_status=MISSING` with `VALID` merely because an upload step was skipped or zero findings were counted.

## 32. Example Errored Report and UNKNOWN Decision

When a scanner times out or the parser fails to verify the report:

```yaml
scanId: scan-4823
targetDigest: sha256:<artifact-digest>
executionStatus: TIMED_OUT
reportStatus: PARTIAL
targetStatus: MATCH
coverageStatus: PARTIAL
freshnessStatus: CURRENT
integrityStatus: UNKNOWN
policyDecision: UNKNOWN
reasonCodes:
  - SCANNER_TIMEOUT
  - REPORT_COMPLETION_MARKER_MISSING
```

Policies may render `UNKNOWN` as `HOLD` in UIs, yet must never turn it into a pass. Retain partial reports for diagnostics where retention/access policies allow; never use partial finding counts to approve releases.

## 33. Example Independent Gate Evaluator

Pseudocode illustrating verification order before evaluating findings:

```text
function evaluate_scan(scan_request, execution, report, policy):
    if not verify_producer(execution.producer_identity):
        return HOLD("UNTRUSTED_PRODUCER")

    if execution.status != "SUCCEEDED":
        return HOLD("SCAN_NOT_COMPLETED")

    if report is missing:
        return HOLD("REPORT_MISSING")

    if not validate_schema(report):
        return HOLD("REPORT_INVALID")

    if report.target_digest != scan_request.target_digest:
        return HOLD("TARGET_MISMATCH")

    if not verify_report_integrity(report):
        return HOLD("REPORT_INTEGRITY_FAILED")

    if not coverage_satisfies_policy(report.coverage, policy):
        return HOLD("COVERAGE_INCOMPLETE")

    if not report_is_fresh(report, policy):
        return HOLD("REPORT_STALE")

    return evaluate_findings(report.findings, policy)
```

This is pseudocode, not a complete implementation. `evaluate_findings` executes only after evidence passes validation. This ordering prevents an empty finding list inside a wrong-target or partial report from being interpreted as a pass.

## 34. Example CI Configuration: Scanner May Continue, Gate Remains Mandatory

Vendor-neutral YAML illustrating separation between scan job and gate job:

```yaml
jobs:
  security_scan:
    steps:
      - name: Run scanner
        id: scan
        run: ./approved-scanner --target "$TARGET_DIGEST" --output scan-report.json
        continue-on-error: true
      - name: Publish execution metadata
        if: always()
        run: ./publish-scan-execution-metadata

  verify_security_gate:
    needs: [security_scan]
    if: always()
    steps:
      - name: Validate evidence and evaluate policy
        run: ./gate-evaluator --run-id "$RUN_ID" --required-target "$TARGET_DIGEST"

  publish_release:
    needs: [verify_security_gate]
    steps:
      - name: Publish approved artifact
        run: ./publish-artifact --digest "$TARGET_DIGEST"
```

Syntax is illustrative and not tied to a single CI vendor. Real configurations must ensure `verify_security_gate` reads scanner results even if the preceding job failed, while the gate itself fails whenever evidence is missing or invalid. `publish_release` runs only when the gate evaluator issues a valid pass decision.

## 35. Handling Scoped Exceptions

Exceptions must never turn scanner errors into passing reports. If the organization authorizes emergency releases during scanner unavailability, record a distinct `EXEMPTED` or `OVERRIDDEN` decision.

Exception records require:

- Exception ID, requester, and approver.
- Incident/change/ticket reference.
- Failed scanner/control and reason code.
- Specific artifact digest, source revision, and environment/action.
- Risk assessment and compensating controls.
- Creation time, expiry, and revocation conditions.
- Audit link to decision and deployment outcome.
- Owner accountable for fixing the scanner/control.

Never apply exceptions to all artifacts or subsequent runs. Reject wildcard scopes or unreviewed auto-renewals. Upon expiration, gates must revert to requiring valid evidence.

## 36. Responding to Extended Scanner Unavailability

When scanner services are unavailable, platform teams need operational procedures to stop teams from bypassing gates ad hoc.

Steps:

1. Log an incident and the affected scanner/control scope.
2. Hold release actions dependent on the scan.
3. Diagnose infrastructure, quota, network, credential, database, or adapter faults.
4. Check approved fallback scanners if available.
5. Restore service and run canary/health validation.
6. Rerun scans against pending target digests, not just the latest branch.
7. Verify reports and policy decisions before releasing holds.
8. Review any issued exceptions/overrides and revoke once inactive.
9. Document incident timeline, evidence gaps, and corrective actions.

Never flush the entire release queue merely because health endpoints turned green. Every artifact requires valid scan evidence bound to its exact digest.

## 37. Monitoring Signs of Silent Scanner Failures

Operational metrics help catch scanners failing silently:

- Rising rate of succeeding scan jobs with missing/empty reports.
- Sudden drops in report size or finding counts by version/producer.
- Rising rate of `UNKNOWN`, `PARTIAL`, `STALE`, or `WRONG_TARGET` states.
- Anomalous scanner execution durations or rising timeouts.
- Target inventory mismatches against report inventories.
- Shifts in skipped job rates or `continue-on-error` triggers.
- Rising parser/schema validation failures post-upgrade.
- Report upload/digest verification failures.
- Volume and lifespan of gate exceptions/overrides.
- Discrepancies between scanner run counts and gate evaluation counts.

Alerts should carry scanner version, project, target type, reason code, and correlation ID. Never embed raw reports or secrets in metrics. Track trends over time; an anomalous zero-finding rate can signal the scanner cannot read targets, requiring investigation alongside coverage and report validity.

## 38. Auditing Missing or Invalid Scans

Every mandatory scan failing to emit a report must leave an auditable record sufficient for investigation, even without report content.

Audit records should include:

- Run/job/attempt ID and target digest/commit.
- Scanner identity, version, and policy requirement.
- Execution status, exit code, and timeout/cancel reason.
- Report status and validation reason code.
- Coverage/freshness/integrity statuses.
- Gate decision and held/blocked actions.
- Retry attempts and per-attempt outcomes.
- Exception/override reference if any.
- Actor/service that altered configs or skipped jobs.
- Detection, remediation, and re-evaluation timestamps.

Never log just a single line reading `scanner failed`. Retain enough data to prove the artifact was held without evidence—or, if exempted, who approved it and what scope was allowed.

## 39. Pre-PASS Scan Verification Checklist

Before the policy evaluator returns `PASS`, confirm:

- [ ] Scanner identity, tool version, and ruleset/database version are verified.
- [ ] Scanner process terminated cleanly per that version's semantics.
- [ ] Report exists, is not unexpectedly empty, and parses cleanly.
- [ ] Schema version and required fields are valid.
- [ ] Report binds to the exact run/job/attempt.
- [ ] Target commit/digest matches the object about to be published/deployed.
- [ ] Report was emitted by a trusted producer and integrity is verified.
- [ ] Coverage meets requirements; exclusions/unsupported targets are handled explicitly.
- [ ] Freshness meets policy.
- [ ] Findings are evaluated against the proper policy revision.
- [ ] Zero unresolved timeouts, cancellations, parser errors, or authorization gaps.
- [ ] Decision is issued independently of the scanner job.
- [ ] Release actions consume only active decisions matching exact digest/scope.

## 40. Checklist for Handling Errors or Missing Reports

When a scanner errors, times out, gets skipped, or produces no report:

- [ ] Accurately record execution/report/coverage state.
- [ ] Never turn a default zero finding count into a pass.
- [ ] Hold decision at `UNKNOWN`/`HOLD` or `FAIL` per policy.
- [ ] Record reason code, attempt ID, and evidence gap.
- [ ] Inspect output paths, uploads, permissions, and collectors.
- [ ] Check for stale/cached reports or reports from other targets.
- [ ] Execute bounded retries against the identical target digest when appropriate.
- [ ] Use only approved fallback scanners.
- [ ] If overridden, capture full approval, scope, expiry, and audit.
- [ ] Rerun scan and verify evidence prior to release.
- [ ] Review root cause and fix configs causing recurring failures.

## 41. Application Principles

A security scan is valid only when the scanner completed, the report exists and validates, the target matches, coverage/freshness satisfy policy, integrity is verified, and the policy evaluator holds complete context. Separate execution status, report status, and policy decision; distinguish `findings: []` in a valid report from empty files, missing reports, partial reports, or wrong-target reports. Exit code 0, HTTP 200 health checks, or green jobs do not prove a passing scan.

When scanners error, time out, skip, lack target read access, emit unparseable reports, or emit no report, record `UNKNOWN`/`HOLD` and block dependent publish/deploy actions. Use bounded retries or approved fallback scanners; exceptions require dedicated owners, approvers, artifact digests, scopes, expiries, and audits. Gate evaluators must operate independently of scanner jobs and issue decisions for exact digests/actions. Release only after full, valid, verified scan evidence exists.
