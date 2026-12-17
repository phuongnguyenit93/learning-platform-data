# Collecting Reports, Statuses, and Evidence in the Pipeline

A DevSecOps pipeline may run Semgrep, CodeQL, and OWASP ZAP on every merge. The dashboard displays `SAST: PASS` and `DAST: 0 alerts`. Yet when the team audits a release, nobody knows whether CodeQL analyzed the exact commit, whether ZAP actually logged in, where the raw JSON was saved, or why a timed-out scan still left CI green. That is not merely a storage issue: the pipeline **conflated “command invoked”, “analysis completed”, “zero alerts found”, and “security policy passed”**.

Within **DEVSECOPS_SAST_DAST**, we distinguish **SAST** (source/artifact analysis with tools such as **Semgrep and CodeQL**) from **DAST** (observing running applications with **OWASP ZAP**) to identify, verify, and remediate vulnerabilities. Report collection in CI/CD is not dumping `*.json` into one folder: it must preserve **raw outputs, execution states, scope, tool versions, coverage, test evidence, and quality gate decisions** without leaking credentials or personal data.

This lesson belongs to the **CI/CD Integration** chapter and progresses from data design, status normalization, failure-resilient artifact collection, and workflow examples to verification criteria, conflicting-result triage, and exercises. All examples use synthetic repositories, hostnames, accounts, and data; scripts and workflows are explicitly marked illustrative rather than claiming live execution on a real project.

> **Principle:** You cannot conclude “safe” simply because a report file is empty. A test run has value only when the pipeline records **what was tested, how, whether tools ran completely, what stayed untested, and which evidence allows independent auditing**.

## 1. Learning Objectives

After this lesson, you can:

1. Explain the differences among **raw reports**, **execution logs**, **run statuses**, **coverage evidence**, **normalized findings**, and **decision summaries** in pipelines.
2. Design run IDs, artifact paths, and metadata linking **source commits, build digests, deployed services, scanner/rule versions, CI jobs, and test scope**.
3. Collect Semgrep JSON, CodeQL SARIF, ZAP JSON/HTML, and execution logs via **always-run/finally** hooks without mistaking error files for valid reports.
4. Model **command completion**, **analysis completeness**, **security findings**, **quality gates**, and **release decisions** separately.
5. Capture SAST parse/extraction signals and DAST auth canaries, HTTP routes, roles, sessions, scan modes, and app health signals.
6. Build manifests/checksums and sanitized derived data, governing artifact stores by data classification and retention.
7. Diagnose tricky cases: `0 alerts` from missing auth, stale CodeQL databases, scanner timeouts, unparseable outputs, and findings paired with exit code 0.
8. Propose auditable quality gates and reporting integrating **Semgrep, CodeQL, and ZAP** safely into CI/CD.

## 2. What Needs to Be Collected in a Test Run

### 2.1. Separate Six Information Types

| Information Type | Role | Example | Common Mistake |
|---|---|---|---|
| **Raw report** | Unaltered tool output per run | Semgrep JSON, CodeQL SARIF, ZAP JSON | Editing raw files to remove disliked alerts |
| **Execution log/status** | Where, when, and how commands ended | Exit status, stderr, timeout, killed, pipeline outcome | Treating status 0 as zero findings |
| **Provenance/config** | Target and analysis parameters | Commit, image digest, tool version, query pack, config hash | Recording “latest” instead of actual versions |
| **Coverage/validity** | Did scans reach target modules, routes, and sinks? | CodeQL extraction; DAST auth/health/route matrix | “ZAP silent” despite seeing login only |
| **Findings/triage** | Suspicious paths and post-review verdicts | Rule ID, source/sink, confidence, owner, false positive | Deleting raw files when closing false positives |
| **Decision summary** | Quality gate outcome per policy | PASS, BLOCK, INCOMPLETE, APPROVED_EXCEPTION | Mixing release status with tool status |

**A confirmed finding can occur inside a technically complete run.** Conversely, **a run with 0 findings can be invalid if tools failed to analyze inputs**. These statements are not contradictory; they sit on independent axes.

### 2.2. Data Sources and Products Diagram

```mermaid
flowchart TD
    A[Source commit / approved deployment] --> B[Run plan + scope + pinned tools]
    B --> C[SAST: Semgrep / CodeQL]
    B --> D[DAST: staging + ZAP]
    C --> E[Raw SAST files + extraction/parse logs]
    D --> F[Raw ZAP files + auth/health/coverage evidence]
    E --> G[Trusted artifact collector]
    F --> G
    G --> H[Restricted raw storage + manifest]
    H --> I[Redact and normalize findings + coverage]
    I --> J[Policy evaluator / triage]
    J --> K[Release gate + summary + evidence links]
    G --> L[Cleanup / retention / access audit]
```

The `raw → derived → decision` pipeline is an **information flow**. Reviewer verdicts may arrive after CI finishes, or findings may be confirmed later by integration tests. Pipelines should allow **linking new evidence back to the same run** rather than freezing static numbers without history.

### 2.3. Three Questions Whenever Seeing `PASS`

1. **Tool pass?** Did scanners finish per plan with valid outputs and no interruptions?
2. **Coverage pass?** Were the exact source or running app tested, with preconditions (auth/fixtures/builds) met?
3. **Security policy pass?** Do detected findings, triage states, and authorized exceptions satisfy release thresholds?

Collapsing all three into one boolean `security_pass=true` destroys information. Represent them as distinct fields feeding an explained **final gate**.

## 3. Run Identification and Tracing Source Code to Deployments

### 3.1. Run IDs Must Not Depend on “Latest” Paths

Assign every run a stable ID—e.g., `sec-retest-2026-demo-014`—bound to pipeline/job ID, service, and release. Names must never hold tokens, passwords, or PII.

Storing reports solely at `reports/latest/zap.json` risks overwriting them on the next run; `latest` URLs cannot prove historical state. Use **immutable object IDs / versioned object keys / run-specific paths** per storage capabilities.

### 3.2. Companion Metadata per Scanner

| Property | For SAST | For DAST |
|---|---|---|
| Target | Repository + full commit SHA + module scope | Deployment/image digest + config revision + host |
| Timing | Scan start/end UTC | Deploy verification + scan start/end UTC |
| Tooling | Semgrep/CodeQL versions | ZAP version/add-ons/profile |
| Rules/test config | Ruleset, query pack, excludes, build mode | Plan, context, mode, route exclusions, rate |
| Auth | Rarely needed; repo read access | Users/roles/tenants/session canaries |
| Coverage | File/module/language extraction/parsing | Methods/routes/roles/fixtures/workflows/states |
| Errors | Parser failures, build/extractor, config/timeouts | 401/403/404/login, unhealthy, 429, scanner abort |
| Artifacts | JSON/SARIF/logs | JSON/HTML/XML per profile, sanitized History |
| Controls | Source-to-sink review, code tests | Valid request baselines, responses/content/states |

In DAST, **a repo commit never proves the target deployment runs that commit**. With CI/CD and immutable deployments, record the chain `source commit → build ID → image/artifact digest → staging deployment → ZAP request/run`. For rolling updates, track which replicas or routes updated; a single API version endpoint may misrepresent the whole fleet.

### 3.3. Time Units and Trustworthiness

Record UTC in ISO 8601 with offset (e.g. `2026-12-07T06:00:00Z`), logging timings for **each scanner**, **valid DAST session windows**, and **report generation**. Never assume a copied file's modification timestamp equals creation time.

If runner/proxy/backend clocks drift, note trace-correlation limits—critical when checking whether findings occurred before session expiry or mid-rollout.

### 3.4. Example Run Metadata (Illustrative Values)

```yaml
schema_version: "security-run-v1"      # Example internal schema
run_id: "sec-retest-2026-demo-014"
pipeline_run: "ci-job-demo-501"
service: "orders-api"
source_commit: "<full-commit-sha>"
build_digest: "<immutable-image-digest>"
environment: "staging-isolated"
deployment_verified: false            # Flip to true only after verification
started_at_utc: "2026-12-07T06:00:00Z"
ended_at_utc: "2026-12-07T06:20:00Z"
scope:
  repositories: ["orders-api"]
  modules: ["service/orders"]
  approved_hosts: ["orders.staging.example.test"]
  excluded_targets: ["external-idp", "real-payment"]
scanners:
  semgrep:
    version: "<captured-cli-version>"
    config_digest: "<sha256-of-rules-config>"
  codeql:
    version: "<captured-cli-version>"
    query_pack: "<exact-version-or-digest>"
  zap:
    version: "<captured-version-and-relevant-addons>"
    plan_digest: "<sha256-of-zap-plan>"
    mode: "passive-and-targeted-approved-checks"
evidence_manifest: "evidence-files.yml"
```

Never present sample values as **proof a scan executed**. Real pipelines pull versions, digests, timestamps, and statuses from live systems. Record unknown fields as `UNKNOWN/NOT_CAPTURED` with rationale rather than guessing.

## 4. Designing Artifact Directories and Storage in CI/CD

### 4.1. Classify Artifacts Before Upload

Illustrative runner directory layout:

```text
evidence/
  run-metadata.yml
  raw-restricted/
    semgrep.raw.json
    codeql.raw.sarif
    zap.raw.json
    semgrep.exec.log
    codeql.exec.log
    zap.exec.log
  status/
    scanners.json
    dast-preflight.json
    coverage.json
    postflight.json
  derived/
    findings.redacted.json
    coverage.summary.json
    release-gate.json
  manifest/
    evidence-files.yml
```

**Naming a folder `raw-restricted` does not secure it.** Workspaces uploaded as CI artifacts may be readable by every repo contributor. Protection depends on **store ACLs, encryption, secret handling, egress, retention, and access audits**.

### 4.2. Three-Zone Principle

| Zone | Intended Audience | Contents | Handling |
|---|---|---|---|
| **Raw restricted** | Authorized scanner operators/security reviewers | Unredacted JSON/SARIF/HTTP history/logs | Encrypted, tight ACLs, bounded TTL, audited access |
| **Technical sanitized** | Assigned developers/owners | Findings with rules, paths, token-redacted traces | Versioned and linked to raw refs |
| **Executive/release** | Authorized release owners/auditors | Gate statuses, coverage, risks, owners, links | Zero raw cookies or request bodies |

ZAP sessions/HARs can capture `Cookie`, `Authorization`, CSRF tokens, reset links, user details, and API payloads. Avoid retaining **full HTTP traffic** indefinitely alongside summary tables. Collect **less at the source** or strip sensitive payloads early where feasible.

### 4.3. Never Overwrite Raw Files with Normalized Data

When CI transforms `semgrep.raw.json` into `findings.redacted.json`:

- Keep raw bytes unchanged where retention is permitted.
- Tag derived files with parser/normalizer version and **reference the raw ID**.
- Document redaction rules per policy.
- If fixing a normalizer bug, emit a **new derived revision** rather than pretending raw changed.
- When raw expires per retention, mark it expired instead of leaving broken links looking live.

If raw secrets leak publicly, treat it as a **data security incident** first—restrict access, revoke/rotate per policy, and hunt copies—never keep distributing it “for evidence”.

## 5. Status Model: Never Let Exit Codes Tell the Whole Story

### 5.1. Four Independent Axes

```text
Execution:
  NOT_STARTED | RUNNING | COMPLETED | FAILED | TIMED_OUT | CANCELLED

Analysis validity:
  VALID | PARTIAL | INVALID | UNKNOWN

Security findings:
  NONE_OBSERVED | FINDINGS_PRESENT | NOT_EVALUATED

Policy decision:
  PASS | BLOCK | NEEDS_REVIEW | INCOMPLETE | APPROVED_EXCEPTION
```

This is an **illustrative internal taxonomy**; exact enum names vary by organization. What matters is deriving each field from proper evidence. For example, `Execution=COMPLETED, Analysis=VALID, Findings=FINDINGS_PRESENT, Gate=BLOCK` makes total sense, as does `Execution=COMPLETED, Analysis=PARTIAL, Findings=NONE_OBSERVED, Gate=INCOMPLETE`.

### 5.2. Why Exit Codes Are Necessary Yet Insufficient

Exit codes reflect **CLI conventions and flags**. Scanners can:

- Exit 0 even with findings when emitting report-only outputs.
- Exit non-zero on findings when `fail-on-findings` is set.
- Exit non-zero on parse/config/timeout/connection failures.
- Leave partial output before being killed.
- Finish after narrowed scope or expired DAST sessions.

Record the **raw process exit code** alongside **why the tool returned it**, parseability, and coverage metrics. Never hardcode a universal “0 = safe; 1 = vulnerable” rule across tools and versions.

### 5.3. Illustrative Matrix

| Observation | More Accurate State | Gate Handling |
|---|---|---|
| Semgrep completed, valid JSON, 3 findings | `VALID + FINDINGS_PRESENT` | Triage / severity-risk thresholds |
| Semgrep config parse error, empty report | `INVALID + NOT_EVALUATED` | `INCOMPLETE`/`BLOCK` |
| CodeQL SARIF 0 results, all planned modules extracted | `VALID + NONE_OBSERVED` in query/scope | Needs remaining policy/coverage before `PASS` |
| CodeQL SARIF 0 results from stale commit DB | `INVALID FOR TARGET REVISION` | Cannot validate fix |
| ZAP 0 alerts yet `/api/me` returns login HTML | `AUTH_FAILURE / PARTIAL_COVERAGE` | `INCOMPLETE` |
| ZAP alerts with valid health/auth | `VALID + FINDINGS_PRESENT` | Triage and prioritize |
| ZAP aborted due to unhealthy target | `PARTIAL/ABORTED_HEALTH` | Stop, keep diagnostics, rerun |
| Raw upload failed after scan finished | `EVIDENCE_CAPTURE_FAILED` | Not yet audit-ready |
| Redaction failed, raw holds tokens | `DATA_HANDLING_BLOCKED` | Quarantine; block derived publication |

Never “fix” gates by downgrading all errors to `WARN`. When time-bound exceptions apply, record **approver, scope, compensating controls, rationale, and review date**.

## 6. Collecting Semgrep Results: JSON, Exit Status, and Failures

### 6.1. Illustrative Identifiable JSON Command

Suppose a lab repo holds controlled rules at `.semgrep/security.yml`. CI invokes:

```bash
# Illustrative inside authorized repo. Ruleset must exist and be verified.
semgrep scan \
  --config .semgrep/security.yml \
  --json \
  --output evidence/raw-restricted/semgrep.raw.json \
  .
```

Earlier steps prepare an **appropriately restricted staging area** recording source commit, Semgrep version, ruleset version/digest, and scan targets. Check exit semantics for your exact Semgrep version and flags rather than assuming uniform behavior.

### 6.2. Capturing True Exit Codes While Preserving Collector Execution

A shell script can capture process exit status **before subsequent commands overwrite `$?`**:

```bash
#!/usr/bin/env bash
set -u

mkdir -p evidence/raw-restricted evidence/status
started_at="$(date -u +%Y-%m-%dT%H:%M:%SZ)"

# Run scanner with NO intervening commands before capturing exit code.
semgrep scan \
  --config .semgrep/security.yml \
  --json \
  --output evidence/raw-restricted/semgrep.raw.json \
  . > evidence/raw-restricted/semgrep.stdout.log \
    2> evidence/raw-restricted/semgrep.stderr.log
scanner_rc=$?

ended_at="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
printf '{"tool":"semgrep","exit_code":%d,"started_at_utc":"%s","ended_at_utc":"%s"}\n' \
  "$scanner_rc" "$started_at" "$ended_at" \
  > evidence/status/semgrep.exec.json

# Return scanner exit code so job never turns false green;
# CI orchestration triggers post-failure collect/upload.
exit "$scanner_rc"
```

**Important note:** this illustrates **recording process exits** inside a standalone script. If callers set `set -e` / `errexit`, wrap the invocation in `if ...; then ... else ... fi` so status still writes. **Never treat exit code alone as the policy gate**: findings, parse validity, and scope still need downstream inspection.

### 6.3. Error-Tolerant Variant Using `if`

```bash
#!/usr/bin/env bash
set -euo pipefail

mkdir -p evidence/raw-restricted evidence/status

if semgrep scan \
    --config .semgrep/security.yml \
    --json \
    --output evidence/raw-restricted/semgrep.raw.json \
    . > evidence/raw-restricted/semgrep.stdout.log \
      2> evidence/raw-restricted/semgrep.stderr.log; then
  scanner_rc=0
else
  scanner_rc=$?
fi

printf '{"tool":"semgrep","exit_code":%d}\n' "$scanner_rc" \
  > evidence/status/semgrep.exec.json

exit "$scanner_rc"
```

This is a **partial implementation**: it does not validate JSON syntax, gather ruleset provenance, or classify findings. A separate **validator/collector** handles those. Furthermore, if the runner is killed or canceled mid-command, the final printf may not execute; pair with CI-level post/always-run handlers defaulting missing records to **`UNKNOWN`/`CANCELLED`**.

### 6.4. Never Use File Presence or Empty JSON as an Oracle

A `test -s` check passes on a few truncated bytes of invalid JSON. Validators must:

1. Bind the file to **its exact run ID and scanner job**.
2. Parse JSON against the schema for that Semgrep version.
3. Inspect scanner process status, config/parse errors, and target sets.
4. Reconcile scanned files/modules/rules against approved scope.
5. Separate raw findings from reviewer-triaged dispositions.
6. Verify tool/rule versions and source commit.

An empty `results` array shows only **no matches within the documented run**—never comprehensive security assurance.

### 6.5. Semgrep Outputs and Sharing Controls

Semgrep JSON can contain code snippets, repo paths, messages, and internal metadata. Classify raw JSON according to source sensitivity. PR comments should carry rules, locations, fix hints, and sanitized evidence rather than dumping full raw outputs where repos hold sensitive logic.

## 7. Collecting CodeQL Results: SARIF Cannot Be Separated from Databases and Builds

### 7.1. Key Characteristics

CodeQL splits into **database creation/extraction** and **query suite/pack analysis**. In Java and compiled languages, build modes, dependencies, and extraction control what code enters the database. A clean SARIF file built from an **older commit's database** proves nothing about the new commit.

CI metadata to collect:

- Full source commit SHA and checkout/worktree state.
- CodeQL CLI/action version and query-pack version/digest.
- Languages, build mode, and approved build/extraction command.
- Database ID, creation/extraction status, errors, and timeouts.
- Query suite, skipped queries, and analysis duration.
- Raw SARIF path, schema validation, and report digest.
- Workflow events/permissions if uploading to a code scanning service.

**SARIF is a result format, not proof of completeness.** If the database captured one of three planned modules, `results: []` cannot certify all three clean.

### 7.2. Illustrative Analyze Command on a Verified Database

```bash
# Run only after CodeQL database built cleanly on exact commit and build.
# Query suite path is illustrative; project supplies actual path.
codeql database analyze ./work/codeql-db \
  ./queries/security-suite.qls \
  --format=sarif-latest \
  --output=evidence/raw-restricted/codeql.raw.sarif
```

Never trust `./work/codeql-db` without its **database creation log** and proof it matches the target source revision. Align CLI or CodeQL Action invocations with your pinned version.

### 7.3. Store Two Separate Outcomes

| Stage | Status to Record | Rationale |
|---|---|---|
| Database create / extraction | `EXTRACTION_VALID/PARTIAL/FAILED` + scope | Without extraction, analysis misrepresents code |
| Database analyze | `COMPLETED/FAILED/TIMEOUT` + SARIF | Query execution is an independent step |

When uploading SARIF to dashboards or code scanning, track **upload status** separately: **CodeQL analysis succeeding while upload fails** differs from **CodeQL analysis failing**. Likewise, upload success never proves sufficient code extraction.

### 7.4. Reading SARIF Fields Carefully

SARIF carries `runs`, `tool.driver`, `results`, `locations`, `ruleId`, and tool-specific properties. A normalized adapter should preserve:

```text
raw_artifact_id
sarif_run_index
tool_name / actual_version
rule_id
message / original_level
location (file / line / region)
code_flow_ref (if available)
fingerprint_or_partial_fingerprint (if available)
analysis_status
scope_reference
```

Record missing fields as `NOT_AVAILABLE` rather than fabricating line-number fingerprints claimed stable across refactors. When deduplicating with Semgrep, retain tool-native references because one root cause can span multiple alerts and callsites.

### 7.5. Never Confuse Tool-Native Severity with Release Priority

SARIF `level=warning` does not automatically map to internal “Medium” or exploitability. Priority requires policy, rule definitions, and impact/reachability evidence. **CodeQL findings do not need a live HTTP exploit to merit review**; a static dataflow can be critical even before DAST reaches the route.

## 8. Collecting ZAP Reports Must Include Session Health and Coverage

### 8.1. Two Required Evidence Groups: Scan and Scan Preconditions

OWASP ZAP emits JSON, HTML, XML, or custom reports depending on version/templates/add-ons. To interpret results safely, collect:

1. ZAP version, relevant add-ons, plan/profile, and context.
2. Approved target hosts/routes, exclusions, mode (passive, spider, targeted active).
3. Evidence the app was **healthy** and running the **exact deployment**.
4. **Authentication canary** proof for every user/role/tenant on protected routes.
5. **Positive controls** proving journeys hit intended endpoints rather than login pages or schema errors.
6. List of **pre-defined test targets** vs what was actually exercised.
7. Process/job status, timeouts/rate/health aborts, and postflight cleanup.
8. Access-controlled raw ZAP reports and secret-redacted technical summaries.

Missing any essential precondition requires marking **`PARTIAL`/`COVERAGE_INCOMPLETE`** or `NOT_TESTED` for affected targets instead of publishing “DAST: 0 alerts, PASS”.

### 8.2. Illustrative ZAP Automation Framework Invocation

```bash
# Run in runner/lab with compatible ZAP CLI.
# Plan and targets restrict to approved staging host only.
zap.sh -cmd -autorun /zap/wrk/scoped-plan.yaml
```

**This is an invocation pattern**, not an assertion that `scoped-plan.yaml` or that binary path exists in your system. Verify ZAP versions, plan schemas, export jobs, exit semantics, and network rules first. Never load untrusted scan plans into secret-bearing runners.

### 8.3. What a Lone ZAP Report Often Misses

An alert JSON file alone rarely proves:

- Whether browser login actually succeeded.
- Whether crawlers reached SPA/GraphQL/multi-role paths.
- Whether the scanner kept valid sessions start-to-finish.
- Whether 401/403/404/429s were intended policy or broken test setup.
- Which HTTP methods and business fixtures ran.
- Whether active scanning was disabled on sensitive mutating routes.
- Which image digest the target ran.
- Whether tests left side effects in databases or queues.

Pair reports with **companion status/evidence** from preflight, test runners, deployment metadata, sanitized ZAP History, and postflight. Record `auth_canary: PASS` only on **identity/role/schema assertions**, not bare HTTP 200.

### 8.4. Route Coverage vs Request Counts

Suppose 10 protected targets are defined by:

```text
(method + normalized route + version + role + tenant + workflow state)
```

ZAP sends 500 requests: 7 targets pass auth/fixture/route assertions while 3 redirect to login. True coverage is **7/10 targets meeting test preconditions** (broken down by check type), never “500 requests = 100% coverage”.

Non-HTTP targets (e.g., background jobs) verified via SAST/integration tests should be labeled **`N/A` with rationale**, never silently counted as `PASS DAST`.

### 8.5. Status Summary for a ZAP Run

```json
{
  "run_id": "sec-retest-2026-demo-014",
  "scanner": "zap",
  "execution": "COMPLETED",
  "analysis_validity": "PARTIAL",
  "target_build_verified": true,
  "application_health": "PASS",
  "auth_canary": "FAIL",
  "planned_protected_targets": 10,
  "valid_protected_targets": 2,
  "alerts_observed": 0,
  "decision_hint": "COVERAGE_INCOMPLETE",
  "retest_required": true
}
```

Numbers are illustrative: the tool exited cleanly yet **cannot vouch for the remaining eight targets**. Readers need test preconditions and data validity alongside alert counts.

### 8.6. Postflight and Artifacts from Aborted Mid-Scans

DAST can touch test-data creation/deletion endpoints, sandbox webhooks, or heavy resources. On 5xx spikes, queue lag, rate limits, or lost sessions:

- Trigger the approved **stop policy**; never crank up concurrency for more alerts.
- Record stop timestamp, cause, target health, and remaining untested targets.
- Save partial raw reports if allowed, tagged explicitly **`PARTIAL_OUTPUT`**.
- Verify fixture integrity/health and run cleanup.
- Keep only observations backed by valid baselines before the failure; never mark the run `COMPLETED_VALID`.

If a scanner dies on kill without flushing a report, collectors must record **collection failure** instead of fabricating empty valid JSON.

## 9. Always Collect Diagnostics After Errors—Without Hiding Errors

### 9.1. Difference Between “Continue to Collect” and “Ignore Failures”

```text
Run scanner
    ├─ success ──> validate output
    └─ failure ──> preserve exit/error/partial output
                        ↓
              collect + classify artefacts
                        ↓
              redact + upload to correct store
                        ↓
              evaluate gate based on real statuses
                        ↓
              cleanup always
```

Do not skip collectors when scanners exit non-zero—yet never let `continue-on-error` or `|| true` trick final gates into treating scanners as healthy. **Continuing to collect ≠ ignoring scanner failures.**

### 9.2. Four Failure Modes to Test Periodically

| Failure Mode | Expected Pipeline Output | Forbidden Conclusion |
|---|---|---|
| Scanner fails immediately | Error status, stderr, tool/version, missing-output marker | “0 findings” |
| Scanner times out after partial write | `PARTIAL`/timeout, logs, partial file hash if kept | “scan complete” |
| Scanner succeeds yet JSON/SARIF malformed | `VALIDATION_FAILED`, raw quarantined | “clean scan” |
| Valid scan/report yet restricted upload fails | `EVIDENCE_CAPTURE_FAILED`/`UPLOAD_FAILED`, retry policy | “audit ready” |

Enforce **bounded retry policies**: retrying transient network or upload glitches helps, whereas retrying active DAST endlessly against unhealthy apps causes harm. Give every attempt an ID without overwriting prior unverified attempts.

### 9.3. When Pipelines Cancel or Runners Die

Canceled/OOM/killed jobs may **skip final commands and shell traps**. Add:

- Platform CI **always-run/finalizer** steps/jobs where available.
- External observers detecting missing reports from lost runs.
- `CANCELLED`/`UNKNOWN` states instead of `COMPLETED`.
- Retention of partial redacted diagnostics when free of exposed secrets.
- **Never upload raw unclassified workspace files** containing credentials just to rescue logs.

Never promise guaranteed cleanup across every failure: on sudden host loss or network cut, internal hooks cannot execute. Use server-side TTLs for test accounts/fixtures and trusted control-plane sweepers.

## 10. Designing CI Workflows: Scan, Collect, Validate, Publish, Gate

### 10.1. Splitting Jobs to Preserve Trust Boundaries

| Job | Input | Output | Needed Permissions |
|---|---|---|---|
| **`resolve-provenance`** | Source revision, approved scope | Run ID, tool config snapshot | Repo read and CI metadata |
| **`sast-semgrep`** | Source + pinned rules | JSON, exit status, logs | Source read; limited network |
| **`sast-codeql`** | Source + build/query suite | SARIF, extraction/analyze statuses | Build deps and source |
| **`build-deploy-test`** | Signed/identified build artifact | Digest, staging identity, health | **Staging** deploy rights |
| **`dast-zap`** | Staging host, test roles/accounts, approved plan | Report, auth/coverage/postflight | Restricted network, short-lived test secrets |
| **`evidence-collector`** | Scanner outputs + exec records | Verified raw refs, manifest | Append to restricted store |
| **`normalizer`** | Controlled raw files | Redacted findings, coverage, summary | Minimal read access |
| **`security-gate`** | Validity, findings, policy, exceptions | PASS/BLOCK/INCOMPLETE + rationale | Zero write access to raw files |

Physical separation across runners is optional in smaller setups, yet **permission and data boundaries** must stay crisp—especially on credentialed jobs. Untrusted PR authors must never redirect DAST targets or forge `PASS` flags inside self-emitted JSON without an independent validator.

### 10.2. Condensed GitHub Actions Workflow Example

This is an **architectural skeleton needing completion**, not a runnable workflow: it omits Semgrep/CodeQL/ZAP installation, internal evidence stores, secrets, and full policies. It illustrates **preserving collection when scanners return non-zero**.

```yaml
name: Security Evidence (illustrative)
on:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  scan-and-collect:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      # Assumes scanner is installed/pinned at exact version beforehand.
      - name: Run Semgrep with raw JSON output
        id: semgrep
        continue-on-error: true
        shell: bash
        run: |
          mkdir -p evidence/raw-restricted
          semgrep scan --config .semgrep/security.yml \
            --json --output evidence/raw-restricted/semgrep.raw.json .

      - name: Capture scan step outcome and diagnostics
        if: always()
        shell: bash
        env:
          SEMGREP_OUTCOME: ${{ steps.semgrep.outcome }}
          PIPELINE_SHA: ${{ github.sha }}
          PIPELINE_RUN: ${{ github.run_id }}
        run: |
          mkdir -p evidence/status
          printf 'semgrep_outcome=%s\nsource_sha=%s\nrun_id=%s\n' \
            "$SEMGREP_OUTCOME" "$PIPELINE_SHA" "$PIPELINE_RUN" \
            > evidence/status/semgrep-step.txt
          # Production step must parse/validate JSON, inspect raw exit/status,
          # scan errors, and ruleset/scope; never trust outcome string alone.

      - name: Classify, verify and publish securely
        if: always()
        shell: bash
        run: |
          # Placeholder: invoke reviewed collector.
          # Raw outputs must never be published publicly.
          echo "Use a restricted evidence collector here"

      - name: Evaluate mandatory security gate
        if: always()
        shell: bash
        run: |
          # Placeholder: gate must ingest real scanner states,
          # parse validity, scope, findings, and exceptions.
          echo "Run approved policy evaluation here"
```

**Two critical warnings:**

1. `continue-on-error: true` lets the workflow reach **diagnostic collection**; `steps.semgrep.outcome` keeps the step's original outcome while CI's `conclusion` changes. Gates must evaluate the original outcome and **fail or mark INCOMPLETE per policy**.
2. Raw outputs are intentionally kept out of `actions/upload-artifact` because **artifact visibility follows repo/CI settings**; ZAP sessions and secret-bearing reports require a **restricted evidence store**. Pin actions/runners per supply-chain policy rather than relying on `@v4` tags.

Never advertise workflows containing stub `echo` gates as real security enforcement. Implement real scripts, test failure paths, and record honest statuses.

### 10.3. Conditionals on Other CI Platforms

GitLab CI uses `artifacts:when: always` and `allow_failure`; Jenkins uses `post { always { ... } }`; GitHub Actions uses `if: always()`. **None guarantee file collection if a runner dies abruptly**; verify timeouts, retention, downstream artifact access on failed jobs, upload rights, and cleanup.

Never port GitHub Actions templates to GitLab merely by renaming keys. Build a **failure matrix** and test each scenario on your actual CI platform.

### 10.4. Full-Pipeline CI Pseudocode

```yaml
# Architectural concept, not platform-specific syntax.
steps:
  - name: Capture commit, build plan, approved scan scope
    run: ./ci/resolve-security-run.sh
  - name: Run Semgrep, preserve scanner outcome and output
    run: ./ci/run-semgrep-evidence.sh
  - name: Create CodeQL database, analyze and preserve statuses
    run: ./ci/run-codeql-evidence.sh
  - name: Build and deploy approved staging artifact
    run: ./ci/build-deploy-security-lab.sh
  - name: Verify image, health, authentication and fixtures
    run: ./ci/dast-preflight.sh
  - name: Run approved ZAP profile or record no-go
    run: ./ci/run-zap-or-mark-incomplete.sh
  - name: Verify DAST postflight and stop conditions
    run: ./ci/dast-postflight.sh
  - name: Classify raw files, verify format, compute hashes
    run: ./ci/classify-and-verify-evidence.sh
  - name: Upload protected raw files with per-run manifest
    run: ./ci/publish-raw-evidence.sh
  - name: Generate redacted normalized findings and coverage
    run: ./ci/normalize-redacted-security-evidence.sh
  - name: Evaluate scanner validity and release policy
    run: ./ci/evaluate-security-gate.sh
  - name: Cleanup fixtures and credentials even after failure
    run: ./ci/cleanup-security-lab.sh
```

Every `./ci/...` script is a **placeholder name** requiring custom implementation and testing. Diagnostic capture, cleanup, and publication belong under platform **always-run/finally** hooks. If raw capture fails due to lost runners, never default status to `PASS`.

### 10.5. Publication Limits on PRs vs Trusted Branches

For untrusted PRs:

- Run only authorized SAST inside secret-free restricted runners.
- Never grant deploy tokens, signing keys, or restricted-store write rights to PR code.
- Never let PR contents dictate target DAST URLs.
- Run **attestation/decision** steps in trusted workflows/services per policy.
- Verify action dependencies and minimal workflow permissions.
- Pin exact source commit metadata so builds and scans never target different commits.

Separating **untrusted compute** from **trusted publish/gates** usually matters more than picking a flashy security dashboard.

## 11. Building Manifests and Verifying Report Integrity

### 11.1. SHA-256 Verifies Bytes, Not Origin Alone

Once scanners flush outputs, compute digests:

```bash
# Run only on real files created inside the lab runner.
sha256sum -- evidence/raw-restricted/semgrep.raw.json
sha256sum -- evidence/raw-restricted/codeql.raw.sarif
sha256sum -- evidence/raw-restricted/zap.raw.json
```

If a file is **missing**, never create a dummy file just to hash it. If **partial**, record partial status in the manifest. After uploading to restricted storage, verify the destination byte digest where supported.

Matching hashes prove bytes match a **trusted reference**; they do not prove scanner origin if the same actor can tamper with both report and manifest. For tamper resistance, use **signed manifests, separate producer/validator permissions, and object versioning/immutability** per policy.

### 11.2. Per-File Manifest

```yaml
schema_version: "evidence-bundle-v1"
run_id: "sec-retest-2026-demo-014"
generated_at_utc: "2026-12-07T06:25:00Z"
files:
  - id: "raw-semgrep"
    path: "raw-restricted/semgrep.raw.json"
    sha256: "<actual-sha256>"
    size_bytes: "<actual-size>"
    producer: "semgrep-job"
    content_type: "application/json"
    execution_state: "COMPLETED"
    classification: "restricted"
  - id: "raw-codeql"
    path: "raw-restricted/codeql.raw.sarif"
    sha256: "<actual-sha256>"
    size_bytes: "<actual-size>"
    producer: "codeql-job"
    content_type: "application/sarif+json"
    execution_state: "COMPLETED"
    classification: "restricted"
  - id: "raw-zap"
    path: "raw-restricted/zap.raw.json"
    sha256: "<actual-sha256>"
    size_bytes: "<actual-size>"
    producer: "zap-job"
    content_type: "application/json"
    execution_state: "PARTIAL"
    classification: "restricted"
  - id: "sanitized-summary"
    path: "derived/release-security.json"
    sha256: "<actual-sha256>"
    derived_from: ["raw-semgrep", "raw-codeql", "raw-zap"]
    transformer_version: "<normalizer-version>"
    classification: "internal"
attestation:
  method: "<approved-signing-or-trusted-store>"
  verification_ref: "<reference-without-secret>"
```

This schema is an **internal example**. `size_bytes` in real YAML must be an integer, and digests must come from **real files**, not placeholder strings. If tools produced no output or policy forbids raw storage, record **`missing`/`redacted-at-source`** with rationale instead of inventing a completed artifact.

### 11.3. Transformations Change Digests

Compression, CRLF/LF conversion, encoding changes, JSON pretty-printing, and redaction all alter bytes. For each transform:

- Keep the **input object's** digest where retained.
- Emit a **new output object** with its own digest.
- Record transformer version, timestamp, purpose, and processor.
- Verify raw integrity strictly against the **exact raw digest**.
- Never use a derived checksum to claim raw bytes stayed unchanged.

For JSON/SARIF, **comparing parsed structures does not replace byte-level integrity** when audits require proving exact contents.

### 11.4. Path and Manifest Risks from Untrusted PRs

If pipelines accept manifests from low-trust jobs, collectors must never blindly read arbitrary `path` entries. Enforce:

- Approved directory prefixes blocking `../` traversal.
- Sensible artifact size/count caps and allowed file types.
- Minimal read permissions blocking symlinks or paths pointing at secrets.
- Control-plane-bound `run_id`, commit, and build metadata.
- Manifests/digests computed or re-verified from received bytes by a **trusted validator**.

Likewise, never auto-extract untrusted archives inside credentialed workspaces or render untrusted HTML reports inside high-privilege admin dashboards.

## 12. Protecting Secrets, Personal Data, and HTTP Evidence

### 12.1. Fields That Commonly Leak

| Source | Common Sensitive Data | Countermeasure |
|---|---|---|
| ZAP History/HAR | Cookies, Bearer tokens, API keys, CSRF tokens, PII in queries/bodies | Synthetic lab fixtures, restricted raw storage, redaction |
| CI verbose logs | Env vars, CLI args, headers, registry tokens | Never echo secrets; curb debug/trace |
| Semgrep reports | Source snippets, paths, hardcoded secrets | Repo-aligned ACLs, redacted derived outputs |
| CodeQL SARIF/DB | Source/codeflows, build metadata, proprietary logic | Classification, retention limits |
| Scanner auth setup | Test usernames, sessions/certs, refresh tokens | Secret stores, short TTLs, revoke/cleanup |
| DAST HTML reports | Untrusted HTTP payloads rendered as HTML | View in safe sandboxes; avoid inline embedding |

Never post raw ZAP reports in public PR comments or broad-access artifact buckets. Even `zap-report.html` can leak tokenized links or response bodies; **pretty formatting does not sanitize sensitive data**.

### 12.2. Minimize Collection at the Source

Prefer lab accounts and synthetic data from the start. Coverage evidence usually needs only:

```text
run ID + request ID + method + normalized route
test account role/tenant label
response status + Content-Type
auth canary assertion + fixture state
scanner mode + rule/alert IDs
```

You rarely need raw request bodies for every call. To prove BOLA, record **the leaked field name and assertion that user B received A's data**, plus a restricted ref to the test trace. Avoid writing live tokens into docs—even “staging-only” tokens.

### 12.3. Redaction Must Understand Data Structure

Example derived log line:

```text
POST /api/orders/{id}/cancel
Authorization: Bearer [REDACTED]
Cookie: SESSION=[REDACTED]
X-CSRF-TOKEN: [REDACTED]
role=customer-a-test, tenant=tenant-a-test
http_status=403, request_id=run014-req028
```

This preserves **header presence** and status without exposing values. Because regexes miss URL-encoded values, nested JSON keys, custom headers, multipart forms, base64, and HTML, combine **schema-aware redaction + secret scanning + sampled human review** per risk.

If redaction fails, **never fall back to publishing raw data** to hit a deadline. Return **`DATA_HANDLING_BLOCKED`**, quarantine data in the restricted store per policy, fix the pipeline, and rotate any exposed secrets.

### 12.4. Permissions, Retention, and Auditing

Raw and derived data often warrant different retention windows chosen by **organizational policy, contracts, regulations, investigative needs, sensitivity, and cost/risk**—no single day count fits all projects.

A proper evidence store provides:

1. **Least-privilege** access per project/run and role.
2. Encryption in transit and at rest, with keys isolated from untrusted PR code.
3. Access auditing on reads/downloads, metadata edits, retention changes, and deletions.
4. Object versioning or immutability for raw evidence.
5. TTL/retention policies plus approved legal-hold exceptions.
6. Purge plans covering CI caches, backups/replicas, and derived copies on expiration.

Never rely on “unguessable URLs” to protect raw evidence; even signed download links leak via logs or chat, so bound lifetimes and scopes tightly.

### 12.5. Pipeline Supply-Chain Security

Scan scripts, actions, and tool containers all execute inside runners. Enforce:

- Pinning versions and image digests per supply-chain policy.
- Auditing sources and permissions of CI actions/plugins.
- Separating untrusted PR runners from privileged publishers/attestors.
- Restricting outbound networking and secret-store access.
- Blocking scanners from reporting out to unauthorized endpoints.
- Recording toolchain versions/digests in provenance to explain historical results.

**Simultaneous tampering of artifacts and manifests** is mitigated when a **trusted collector** inspects bytes, generates manifests, and writes objects under separate credentials—while still defending the collector against oversized/malicious files and out-of-scope paths.

## 13. Normalizing Findings Without Erasing Original Context

### 13.1. Common Fields to Preserve

```json
{
  "run_id": "sec-retest-2026-demo-014",
  "finding_id": "finding-demo-007",
  "tool": "codeql",
  "native_rule_id": "example/sql-injection",
  "source_artifact_ref": "raw-codeql",
  "asset": "orders-api",
  "location": "src/example/ReportService.java",
  "severity_tool_native": "warning",
  "confidence_assessed": "NEEDS_REVIEW",
  "status": "UNTRIAGED",
  "scope_ref": "run-metadata",
  "evidence_refs": ["raw-codeql", "source-commit-demo"]
}
```

JSON values are illustrative. Real adapters must preserve **tool-native IDs** and handle fields absent from some scanners. Never invent `confidence` scales for CodeQL/ZAP/Semgrep where tools do not share a scale. Internal severity and post-review confidence belong in **separate fields** from raw metadata.

### 13.2. Avoid Double-Counting and Bad Merging

Semgrep and CodeQL may flag SQL concatenation in one helper while ZAP alerts on the API calling it. You can group them under one **logical finding** referencing all three raw alerts—without deleting raw reports or merging every alert sharing a rule name.

Safe correlation compares:

- Source-to-sink paths or endpoints/parameters.
- Build/revision and environment.
- Actually affected authorization policies, data, and sinks.
- Certainty and false-positive disproof evidence.
- Independent callsites carrying different impact.

Line-number fingerprints shift during refactors; normalized pipelines need **versioned matching logic** plus reviewer overrides with history.

### 13.3. Separate Scanner Status from Human Triage Decisions

A finding can progress `UNTRIAGED` → `NEEDS_REVIEW` → `CONFIRMED` → `FIXED_PENDING_VERIFICATION` → `VERIFIED_FIXED`. If disproven with evidence, mark `FALSE_POSITIVE` with source/rationale; if risk-accepted, record approver, scope, compensating controls, and expiration.

**Never edit `raw-codeql` or `raw-zap` to delete a false positive.** Record an immutable triage event with timestamp, actor, and rationale; summary views can filter by current status while keeping full audit traceability.

### 13.4. Trend-Calculation Pitfalls

Alert totals dropping from 30 to 5 can result from:

- Genuine fixes;
- Rulepack updates;
- Excluded modules;
- Broken CodeQL extraction;
- Unauthenticated ZAP;
- Scanning only one API version;
- Changed deduplication rules;
- Changed severity mappings.

Trend charts need **consistent comparison baselines**: matching tools, rule configs, and target scopes, or explicit annotations of differences. Never celebrate “83% fewer vulnerabilities” from raw alert counts across mismatched runs.

## 14. Quality Gates: From Scanner Data to Release Decisions

### 14.1. Strong Gates Evaluate Multiple Conditions

For example, a staging release policy might require:

1. **Valid SAST execution:** Semgrep report parseable; CodeQL extraction and analysis complete across planned scope.
2. **Valid DAST:** verified image digest, host, accounts/roles, auth canary, and planned target coverage; health/stop conditions respected.
3. **No unaddressed critical findings:** issues above internal risk thresholds resolved or backed by approved exceptions.
4. **Evidence preserved:** raw outputs, statuses, manifests, and sanitized summaries stored with accurate classifications.
5. **No data-safety breaches:** zero secrets published publicly; test fixtures/sessions cleaned or TTL-bounded.
6. **Traceable decisions:** gate records policy version, evaluator version, owner, timestamp, and evidence refs.

Order and thresholds vary by organizational risk tolerance. Universal rule: **never let one scanner's “0 alerts” excuse another scanner failing to run** when policy mandates both.

### 14.2. Simple Gate Logic Model

```text
valid_sast =
  semgrep.execution == COMPLETED
  AND semgrep.analysis_validity == VALID
  AND codeql.extraction_validity == VALID
  AND codeql.analysis_validity == VALID

valid_dast =
  deployment.digest_verified
  AND dast.health == PASS
  AND dast.auth_canary == PASS
  AND dast.required_targets_covered
  AND dast.execution == COMPLETED

evidence_ready =
  raw_files_classified_and_stored
  AND checksums_verified
  AND derived_reports_redacted_and_validated

security_acceptable =
  no_unresolved_blocking_finding
  AND all_required_exceptions_approved

if NOT valid_sast OR NOT valid_dast OR NOT evidence_ready:
    gate = INCOMPLETE or BLOCK (per policy)
else if NOT security_acceptable:
    gate = BLOCK
else:
    gate = PASS
```

This is **illustrative logic**, not production code. Real pipelines must handle valid `N/A`s, approved exceptions, partial scans with evidence, multiple environments, and multiple scanners. Never confuse `INCOMPLETE` with `BLOCKED_BY_FINDINGS`: both halt release, yet trigger completely different remediation actions.

### 14.3. Gate Decisions Must Be Explainable

```json
{
  "run_id": "sec-retest-2026-demo-014",
  "policy_version": "release-security-policy-demo-v3",
  "gate": "INCOMPLETE",
  "reasons": [
    {
      "code": "DAST_AUTH_COVERAGE_GAP",
      "message": "Authenticated target assertions incomplete",
      "evidence_ref": "dast-preflight"
    }
  ],
  "sast_valid": true,
  "dast_valid": false,
  "evidence_ready": true,
  "security_findings_status": "NEEDS_REVIEW",
  "decision_owner": "release-security-approver",
  "review_required": true
}
```

When emitting `gate=INCOMPLETE`, **the pipeline must actually block release/pass status per policy**, rather than dumping `INCOMPLETE` into JSON while leaving CI green with “security passed”.

### 14.4. Commonly Mishandled Gate Scenarios

| Situation | Proper Gate | Action |
|---|---|---|
| Tool finished, zero alerts, valid scope | `PASS` if all other policy checks pass | Document limits of rules/tests |
| Tool finished with confirmed finding over threshold | `BLOCK` | Remediate or obtain formal exception |
| Tool exited non-zero due to finding threshold | Decide from findings + policy, not “crash” | Triage; retain original exit code |
| Tool failed parse / missing output | `INCOMPLETE`/`BLOCK` | Fix scanner setup and rerun |
| Safe DAST stopped due to unhealthy target | `INCOMPLETE`/`STOP` | Restore lab and investigate |
| SAST source commit ≠ release commit | `INVALID TARGET` | Rerun on exact revision |
| ZAP hit stale staging build | `INVALID TARGET` | Deploy exact digest and rerun |
| Admin role lacked fixture | `COVERAGE_INCOMPLETE` | Add test or authorized exception |
| Restricted raw upload failed | `EVIDENCE_CAPTURE_FAILED` | Bounded retry; never mark audit-ready |
| Derived report leaked session cookie | `DATA_HANDLING_BLOCKED` | Quarantine, redact, handle potential secret leak |
| Reviewed false positive with evidence | Can pass for that hypothesis | Preserve event and raw finding |
| Valid unexpired risk acceptance by approver | `APPROVED_EXCEPTION` per policy | Surface remaining risk and expiration |

### 14.5. Passing Status Is Not a Security Certificate

`PASS` in a pipeline means: **defined policy criteria were met for that exact code/deployment and tested scope**, never “the application has zero vulnerabilities”. Unsupported code patterns, out-of-scope endpoints, and production-only configs can still harbor bugs.

Honest gates print **rule versions, coverage denominators, excluded targets, and accepted limits** so readers understand exactly what “PASS” guarantees.

## 15. Fault Drills and Deliberate Pipeline Self-Testing

Security pipelines are software too—and can have bugs. Never test only the **all-scanners-succeed** path. Run controlled fault drills in labs to prove **zero fail-open paths**.

### 15.1. Collector Test Scenarios

| ID | Controlled Simulated Failure | Expected Evidence & Gate |
|---|---|---|
| `F01` | Semgrep config syntax error | Save stderr, error status; never forge clean JSON; gate incomplete |
| `F02` | CodeQL extraction drops test module | Log planned vs extracted modules; coverage incomplete gate |
| `F03` | Scanner times out mid-report | Retain labeled partial + stop timestamp; never mark “completed” |
| `F04` | ZAP auth canary loses session | Mark protected targets untested; never “0 alerts pass” |
| `F05` | ZAP target returns 429/5xx, health drops | Stop policy, postflight, and diagnostics |
| `F06` | JSON file corrupted by one byte | Validator fails parse; gate evidence invalid |
| `F07` | Hash mismatch post-upload | Quarantine/verify transfer; integrity failure |
| `F08` | Restricted raw upload fails | Record upload failure; never mark “audit-ready” |
| `F09` | Redactor misses synthetic test token | Data-handling block; suppress broad derived export |
| `F10` | Reviewer logs accepted risk without approval | Gate requires review/blocks per policy |
| `F11` | CI runner canceled mid-scan | Control plane logs `CANCELLED`/`UNKNOWN`; TTL cleanup runs |
| `F12` | PR swaps target URL outside allowlist | Blocked by network/target policy validation |

**Use only recognizable synthetic tokens** when testing redaction; never put real secrets in logs “to test the pipeline”. Fault drills require sandboxes and authorization—never flood or crash production.

### 15.2. Unit Testing Validators with Mock Files

In a pipeline unit test, feed **synthetic JSON**:

```json
{
  "scanner": "semgrep",
  "run_id": "test-run-invalid-001",
  "execution": "FAILED",
  "raw_report_exists": false,
  "analysis_validity": "INVALID",
  "findings_status": "NOT_EVALUATED"
}
```

Oracle:

```text
expected final gate != PASS
expected summary != "0 vulnerabilities"
expected diagnostic includes failure reason
expected artifact inventory marks missing output
```

Never let validators default missing fields to `PASS`; **fail closed on conclusions** (while safely continuing log/diagnostic collection).

### 15.3. Audit Readability Check

To test whether artifacts truly work, hand a sample run ID to an authorized reviewer and verify they can:

1. Open the run's manifest/summary.
2. See source commit, image digest, scanners/rulesets, and target scope.
3. Confirm raw object IDs exist with right classifications.
4. Verify hashes/signatures if required by policy.
5. See why each finding stayed or closed and who approved it.
6. Cross-check coverage and gate results against linked evidence.
7. Read sanitized reports without needing live session tokens.

If those seven checks fail, uploads succeeded technically yet **audit-readiness failed**.

### 15.4. Contextual Multi-Tool Comparisons

Sometimes Semgrep stays silent, CodeQL flags a SARIF finding, and ZAP stays silent. Do not use “2-out-of-3 tools vote safe”:

- Semgrep may lack a rule for the long taint path;
- CodeQL may have caught a real source-to-sink flow;
- ZAP may have missed the endpoint or hit a validation barrier;
- Or CodeQL's finding may be a false positive due to safe framework binding.

Reach conclusions via **root-cause code review, runtime reachability, barrier checks, auth canaries, and test oracles**. Pipelines supply structured evidence for reviewers rather than majority voting.

### 15.5. False Negatives Differ from Unmet Scan Preconditions

A **false negative** means a detector missed a **proven existing weakness** under conditions within its expected assessment scope. For example, integration tests and code reviews confirm untrusted request input still concatenates into SQL text on a reachable sink, yet the matching Semgrep/CodeQL rule stays silent due to an unmodeled wrapper. Preserve **rule/query version, source-to-sink evidence, module coverage, scanner status, and miss rationale** to improve rules or tests.

If ZAP failed login, CodeQL failed extraction, or Semgrep failed loading rulesets, record **`ANALYSIS_INCOMPLETE`/`NOT_TESTED`/`COVERAGE_GAP`**. There is no basis yet to call it a false negative on a specific bug because the detector never properly analyzed that path. Distinguishing these tells teams whether **to tune rules/queries** or **fix scanner execution and restore coverage**, avoiding misleading “0 alerts” reports.

## 16. Producing Traceable Release Summaries

### 16.1. Per-Run Report Template (Synthetic Metrics)

```markdown
# Security Evidence Summary — release-demo

Run ID: sec-retest-2026-demo-014
Source commit: <full-commit-sha>
Staging image digest: <verified-image-digest>
Environment: staging-isolated
Policy/evaluator version: release-policy-demo-v3
Snapshot UTC: 2026-12-07T06:30:00Z

## Execution validity
| Scanner | Run state | Analysis validity | Coverage |
| --- | --- | --- | --- |
| Semgrep | COMPLETED | VALID | 20/20 planned modules |
| CodeQL | COMPLETED | VALID | Java extraction verified |
| ZAP | COMPLETED | PARTIAL | 7/10 authenticated targets |

## Security findings
- Raw alerts: 8 (Semgrep 3, CodeQL 4, ZAP 1).
- Logical findings after review: 4.
- Confirmed: 2; Needs review: 1; False positive: 1.
- Fix verification pending: 1 target.
- Accepted risks without approval: 0.

## Decision
Release gate: INCOMPLETE
Reason: three protected targets lack valid auth/fixture coverage.
Owner: security + service release owners.
Next step: repair DAST canary and rerun missing targets.

## Evidence references
- Raw reports: restricted://<run>/<artifact-ids>
- Status and manifest: restricted://<run>/<manifest-id>
- Redacted coverage: internal://<run>/<coverage-id>
- Reviewer decisions: internal://<finding-workflow-ids>
```

**Illustrative figures only**, not live scan results. 8 raw alerts mapping to 4 logical findings makes sense when alerts share root causes. Real reports must document grouping logic and links rather than arbitrarily dividing alert counts into vulnerabilities.

### 16.2. Every Claim Must Point to Verifiable Evidence

| Claim in Summary | Required Evidence Pointer |
|---|---|
| “Semgrep completed” | CLI/version/config, exit status, raw report validator |
| “CodeQL extracted Java” | DB creation/build/extraction records, module scope |
| “ZAP authenticated” | `/api/me` or auth canary matching identity and time window |
| “7/10 targets” | Planned target matrix, routes/methods/roles, per-case assertions |
| “Finding confirmed” | Raw tool refs + source/runtime verification |
| “False positive” | Reviewer event and hypothesis-refuting evidence |
| “Verified fixed” | Fix commit, deployed digest, targeted retest, review |
| “Gate PASS/BLOCK” | Policy version, input statuses, evaluator decision |
| “No secrets leaked” | Redaction/secret-scan validation and scope checked |

A generic link to the “Security” overview page is insufficient: use **stable run/artifact/finding identifiers**. If raw files expired under retention policy, note expiration and resulting verification limits.

### 16.3. Notification Criteria for Release Owners

Release summaries should highlight:

- **Decision** with rationale and policy version.
- **Unresolved findings/exceptions** with owners and review deadlines.
- **Coverage gaps**, especially admin and state-changing routes.
- **Evidence confidence** across source and deployed artifacts.
- **Next actions:** who fixes, who retests, and release blockers.

Never broadcast “All security checks passed” when tool health is insufficient. Saying `Security checks incomplete: DAST authentication failed; owner action required` guides owners to act accurately.

### 16.4. Recording Post-Pipeline Decisions

A reviewer can mark a finding `FALSE_POSITIVE` after inspecting source and running tests. That must neither edit raw JSON nor erase historical snapshots. Store an **event recording reviewer, timestamp, rationale, evidence, and policy**, emitting a new summary revision if needed.

Accepted risks require an approver and expiration; never let a PR comment saying “accepted” rewrite final gates outside policy. For fixed bugs, `VERIFIED_FIXED` must link to **the verification run on the patch**, not merely a commit.

## 17. Practical Exercises and Answers

Each scenario uses **hypothetical lab data**. For each, identify **scanner status, analysis validity, evidence status, and release gate**, then write a concise conclusion **never exceeding what the evidence proves**.

### Exercise 1. Semgrep Exits 0 with 6 Findings

Semgrep writes valid JSON; rules, versions, and target scope match plan. Six results exist; CLI exited 0 in report-only mode and CI did not configure `fail-on-findings`.

**Question:** Did it “PASS security”?

**Answer:** **Not automatically.** `Execution=COMPLETED` and `Analysis=VALID`, yet `Findings=FINDINGS_PRESENT`. Normalize, deduplicate, triage by risk, and enforce release policy. Preserve raw exit status; never equate 0 with “no findings”.

### Exercise 2. Tool Failed Yet Collector Emits Empty JSON

CodeQL extraction failed. A fallback script wrote `codeql.raw.sarif` containing `{"runs":[]}` so dashboards would not error; dashboards display `0 results`.

**Answer:** **Misleading reporting.** Never forge raw reports mimicking clean engine runs. Record `EXTRACTION_FAILED`/`ANALYSIS_INCOMPLETE`, preserve error logs/metadata, fix build/extraction, and rerun; gates must refuse “CodeQL clean”.

### Exercise 3. ZAP Reports 0 Alerts Yet Never Entered APIs

ZAP completed with 0 alerts. History holds `GET /login`, JS assets, and one protected `GET` receiving `302 → 200 text/html`. No auth canary ran.

**Answer:** **Coverage incomplete.** Scan did not prove protected endpoints were tested; configure valid sessions/test users, subject/role canaries, fixtures, and API journeys through ZAP. Never use 0 alerts to dismiss controller SAST findings.

### Exercise 4. Semgrep Killed Mid-Report Write

Semgrep flushed 20 KB of JSON before runner OOM kill. The file exists and starts cleanly.

**Answer:** Save under policy tagged **`PARTIAL_OUTPUT`** with process/runner errors, never `COMPLETED_VALID`. The file may miss findings or metadata. Rerun on an appropriately sized runner with separate run/attempt IDs; policy gate = `INCOMPLETE`.

### Exercise 5. Valid CodeQL SARIF Yet from Stale Database

A job built the DB on commit `C_old`, checked out `C_fix`, yet analyzed the old DB. SARIF reports 0 results.

**Answer:** SARIF does not represent `C_fix`. Record `TARGET_MISMATCH`, rebuild the DB on the exact commit/build, and verify extraction. Keep old results under their true run if needed; never accept as retest verification.

### Exercise 6. ZAP Report Holds Live URLs and Cookies

The pipeline uploaded a ZAP session/HAR into default repository artifacts with broad read access, containing live session tokens. A contributor downloaded it.

**Answer:** First **restrict access, revoke/rotate tokens per policy, audit downloads, and run incident response**. Then fix collection/redaction/publishing: restricted raw stores, synthetic fixtures, derived evidence. Publishing a clean summary afterward does not undo leaks from already-downloaded files.

### Exercise 7. `continue-on-error` Turns Job Green

Semgrep failed on a bad config under `continue-on-error: true`. The final step checked only overall job conclusion and posted “SAST PASS”.

**Answer:** **Fail-open gate.** Inspect original step outcomes, execution states, and validators; final policy gates must return `INCOMPLETE`/`BLOCK` per rules. `continue-on-error` exists solely to keep running **log/artifact collection**, never to flip execution status.

### Exercise 8. ZAP Reports 0 Alerts Across 800 Requests

The scanner fired 800 requests in 10 minutes. The team reported “100% API coverage”, yet all requests hit one public GET endpoint, lacking roles or fixtures for 15 protected routes.

**Answer:** Request count is not coverage of required targets. Track a **planned vs valid target matrix** by method/route/role/tenant/workflow state; all 15 protected routes stay `NOT_TESTED`. If gates require coverage there, add tests or obtain approved exceptions.

### Exercise 9. Matching File Digest Yet Untrusted Manifest

A PR-modifiable runner held write access to both raw reports and the SHA-256 manifest. After tampering with a report, it recomputed the digest so all checks matched.

**Answer:** Hash matching **does not prove authenticity** when one actor can alter both data and reference digests. Use trusted collectors/attestors, separated permissions, object versioning, signatures, or independently controlled manifest stores per policy.

### Exercise 10. False Positive Deleted from Raw File

A reviewer confirmed a CodeQL finding was a false positive due to driver parameter binding. The pipeline deleted that result from `codeql.raw.sarif` and recomputed totals.

**Answer:** Never mutate raw outputs. Keep the result and native rule ID; emit a **triage event/derived status** recording driver/API evidence, reviewer, and timestamp. Summaries can exclude it from “confirmed open” while staying fully auditable.

### Exercise 11. Tool Report Without Tool Version

A run retains `semgrep.raw.json` and `zap.raw.json` yet lost logs and config metadata. Files parse cleanly and were hashed the next day.

**Answer:** **Partial evidence** lacking full provenance/completeness proof. Never back-fill today's installed tool version onto an old run. Record `VERSION_NOT_CAPTURED` along with missing metadata/limits, and fix pipelines to capture metadata **at runtime** rather than post-hoc.

### Exercise 12. Scanners and Artifacts Done, Upload Fails

Valid Semgrep/CodeQL/ZAP reports sit on the runner, yet uploading to the restricted store fails on a network error before the ephemeral runner vanishes.

**Answer:** Mark **`EVIDENCE_CAPTURE_FAILED`** and run bounded retries via approved channels—never fall back to uploading raw data publicly “to save it”. If evidence cannot be preserved per policy, the release gate flags missing evidence and may require a rerun.

### Exercise 13. Pipeline Canceled Before Cleanup

DAST seeded 20 synthetic orders before the runner was force-canceled mid-active-scan. Shell traps and cleanup steps never ran.

**Answer:** `CANCELLED`/`UNKNOWN`, never claim “always” cleanup ran. Enforce control-plane TTLs, trusted out-of-runner cleanup jobs where supported, and post-check lab health/fixtures before reuse. Never mark the scan finished or data clean.

### Exercise 14. One Finding Across Three Tools

Semgrep flags SQL concatenation in a helper, CodeQL traces taint to that sink, and ZAP alerts on the endpoint calling it. The dashboard counts “3 critical vulnerabilities”.

**Answer:** Verify whether this is **one root cause or multiple independent paths**. Merge into one logical finding linking three tool-native evidence refs if sharing sink/impact, while retaining raw alerts. Assess internal severity independently rather than assuming “critical” just because three tools matched.

### Exercise 15. Raw Retention Shorter Than Summary Retention

Under retention policy, the raw ZAP session expired and was deleted. Release summaries still link directly to the deleted raw object while dashboards claim “evidence accessible”.

**Answer:** Update summary/metadata revisions: raw expired per policy, leaving manifest/digest, sanitized excerpts, decision trails, and noted audit limits. Never pretend expired raw objects are downloadable. For upcoming audits, align minimum evidence retention policies from pipeline design onward.

### Exercise 16. Unapproved Accepted Risk

A developer sets `accepted_risk=true` inside a PR file to pass the security gate without reviewers, rationale, or expiration.

**Answer:** Never treat PR-committed files as authorization sources. Risk acceptances belong in **trusted decision workflows** with approvers, scope, impact, compensating controls, and review deadlines; gates read solely from authenticated stores while raw findings remain intact.

### Exercise 17. Lab Exercise: Design a Demo Evidence Bundle

In an authorized lab, structure data matching:

```text
run_id / CI job ID / source_commit / image_digest
Semgrep version / rule config digest / status / raw output
CodeQL version / extraction status / query pack / SARIF
ZAP version / plan / auth canary / valid target matrix / report
approved target scope / excluded paths / scanner stop conditions
raw restricted refs / SHA-256 / file sizes / producer IDs
derived redacted refs / transformer version
logical findings / tool-native IDs / reviewer decisions
analysis validity / security policy version / final gate
UTC timestamps / role approvals / retention / cleanup
```

**Passing standard:** an independent reviewer can answer **which code and deployment ran; which tools succeeded or failed; where every finding originated; what went untested; whether files stayed intact; who may view raw data; and why the gate returned PASS/BLOCK/INCOMPLETE**. Do not fabricate real-looking scanner outputs; use **clearly labeled demo data**.

## 18. Operational Checklist for Evidence-Collecting Pipelines

### Source and Target Provenance

- [ ] Unique run ID, job attempt ID, full source commit SHA, and UTC timestamps recorded?
- [ ] Service owner, repo/module, language/build mode, and exclusions explicit?
- [ ] Semgrep/CodeQL/ZAP versions and ruleset/query-pack/profile pins or digests captured?
- [ ] For DAST, target deployment/image/config verified rather than inferred from source commit?
- [ ] Network/host/method/role/tenant/fixture scopes approved?
- [ ] Rolling deployment replica/build states noted when relevant to results?

### Scanner Processes and Output Files

- [ ] Original process exit codes, start/end times, timeouts/cancels, and appropriate stderr captured?
- [ ] Semgrep report emitted by tool, parsed cleanly, and matching expected coverage?
- [ ] Semgrep config/rule errors, skipped files, and parse errors collected?
- [ ] CodeQL database/extraction metadata tied to exact commits and modules?
- [ ] CodeQL analysis status tracked separately from extraction and SARIF upload statuses?
- [ ] ZAP reports include versions/add-ons, plans/profiles, scope, mode, and timestamps?
- [ ] Partial/missing/invalid files labeled explicitly rather than replaced by fake empty outputs?
- [ ] Finding-bearing reports retained even when CI gates block release?

### DAST Validity and Coverage

- [ ] DAST health/readiness verified pre-scan without uncontrolled degradation?
- [ ] Auth canaries assert exact subjects/roles/tenants and `Content-Type`, not 200 HTML?
- [ ] API/browser journeys flow through the exact ZAP proxy/gateway and target build?
- [ ] Real positive controls/fixtures prevent blanket 401/403/404/422 responses?
- [ ] Coverage uses a **planned target denominator** per required route/method/role/state?
- [ ] Active/passive mode, exclusions, and rate/concurrency/time/stop policies logged?
- [ ] `0 alerts` explicitly separated from `0 valid tested targets`?
- [ ] Postflight health, state integrity, and cancellation cleanup/TTLs verified?

### Collection, Protection, and Integrity

- [ ] Collectors still run on scanner failures while runners/platforms remain alive?
- [ ] `continue-on-error`/`allow_failure` never mislead final gates about original step states?
- [ ] Raw artifacts protected by data classification prior to upload?
- [ ] Zero tokens, cookies, sessions, API keys, or real data in public artifacts or PR comments?
- [ ] Versioned redaction verified with secret checks and fail-closed error handling?
- [ ] Manifests list file IDs, byte sizes, and digests verified post-upload?
- [ ] Digests/signatures bound to trusted origins so single actors cannot tamper with both data and hashes?
- [ ] Raw files never overwritten during normalization/triage/fixes; derived files keep source refs?
- [ ] ACLs/RBAC, encryption, access audits, retention, exceptions, and policy-compliant deletion enforced?
- [ ] Untrusted PR runners/manifests cannot read out-of-scope secrets or spoof attestations?

### Findings, Quality Gates, and Reporting

- [ ] Findings preserve tool-native rule IDs, code/route locations, source artifacts, and scope?
- [ ] Versioned deduplication avoids blindly summing raw alerts into vulnerability counts?
- [ ] False positives carry evidence and reviewers; accepted risks carry approvals, expiries, and compensating controls?
- [ ] `FIXED_PENDING_VERIFICATION` never equated with `VERIFIED_FIXED`?
- [ ] Independent statuses maintained for execution, validity, findings, and policy decisions?
- [ ] Gates handle `NOT_TESTED`/`INCOMPLETE`/`UPLOAD_FAILED`/`REDACTION_FAILED` per policy?
- [ ] Gate outputs include policy version, reasons, owners, timestamps, and evidence refs?
- [ ] Summary snapshots list untested targets/modules and rule/scope changes?
- [ ] Every key decision traces back through raw/derived/evidence manifests?
- [ ] Fault drills executed for scanner crashes, parse errors, missing outputs, auth failures, secret leaks, and cancellations?
- [ ] Release notifications never claim “0 alerts = 100% safe”?

## 19. Conclusion

**Collecting reports, statuses, and evidence in the pipeline** enables DevSecOps programs to convert Semgrep, CodeQL, and OWASP ZAP outputs into **auditable decisions**. Gathering a JSON/SARIF/HTML file is only step one: you must prove it binds to **the exact commit or deployment, exact scanner/ruleset, exact scope, valid session, and valid execution state**. A scanner exiting 0 can still hold findings; a silent scanner may have skipped modules or never entered protected APIs.

Trustworthy pipelines follow **pin sources and tools → run SAST/DAST inside authorized scope → capture process statuses and evidence validity → run collectors even on errors → protect raw data and compute digests/manifests → generate redacted normalized derived views → evaluate coverage + findings + exceptions → publish explained gates and preserve decision trails**. Design every step around data safety, least-privilege CI permissions, stop conditions, and cleanup/TTLs.

When teams cleanly distinguish **“ran”**, **“tested sufficiently”**, **“finding observed”**, **“verified”**, and **“ready for release”**, test results genuinely empower developers, security reviewers, release owners, and auditors. The goal of SAST/DAST CI/CD integration is never a perpetually green dashboard—it is **honest, tightly bounded, securely managed evidence** that gets the right defects fixed without letting risks slip past unnoticed.
