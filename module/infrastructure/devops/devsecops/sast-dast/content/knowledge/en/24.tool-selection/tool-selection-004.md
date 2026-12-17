# Evaluating Integration Capabilities for CI, APIs, SARIF, and Issue Tracking Systems

## Lesson objectives and context

A vulnerability detection tool might work great on a developer's laptop yet be **unsuitable for operating in DevSecOps** if it does not integrate reliably with CI/CD, lacks machine-processable APIs/reports, loses evidence, or fails to synchronize remediation status with engineering teams. Conversely, a tool with a polished dashboard and hundreds of pre-built integrations **does not automatically detect vulnerabilities accurately** for your technology stack, threat model, or business workflows.

This lesson belongs to the **Tool Selection** chapter in the **DEVSECOPS_SAST_DAST** module. The module scope covers **distinguishing SAST from DAST**, selecting suitable techniques to inspect source code and running applications, reading/verifying results, handling false positives, and integrating checks into CI/CD with representative tools such as **Semgrep, CodeQL, and ZAP**. This topic guides **evaluating a tool's integration capabilities** across four critical interfaces:

1. **CI/CD:** launching, isolating, collecting results, blocking/approving releases, measuring runtime, and recovering from scan failures.
2. **APIs and automation:** managing scans, polling status, downloading findings, pagination, authentication, and controlled re-runs.
3. **SARIF and report formats:** converting scanner signals into machine-readable outputs while preserving rules/evidence/locations and tracking what semantics are lost.
4. **Issue tracking systems:** creating/updating tickets, assigning, deduplicating, triaging, managing SLAs, fixing, and re-verifying without flooding thousands of duplicate issues.

After this lesson, learners can build a requirements matrix; evaluate Semgrep, CodeQL, and ZAP for **actual tasks and scope**; design a **scanner → normalization → triage → issue tracker → CI gate** pipeline; write a safe integration PoC; and make a buy-or-build decision backed by **quantitative evidence and explicit limitations**.

> **Safety principles:** Run PoCs only on repositories, staging applications, and accounts/fixtures authorized by the owner. Never active-scan out-of-scope targets, never send real credentials to trackers, and never use incomplete results to declare a system “secure.” All URLs, ticket IDs, secrets, and configurations below are **hypothetical examples**; syntax/integration capabilities depend on versions, licenses, environments, and organizational policies.

## 1. Ask the right questions before selecting a tool

### 1.1. A strong detector and a well-integrated tool are separate dimensions

| Evaluation dimension | Question to answer | Good evidence |
| --- | --- | --- |
| **Detection fit** | Does it detect the target vulnerability classes and technologies? | Positive/negative fixtures, rule tests, authorized DAST cases |
| **CI fit** | Does it run automatically with stable statuses and artifacts? | Pipeline PoC on target runners, failure-path tests |
| **API fit** | Can scans be triggered/polled/exported using least privilege? | API contract/version, pagination/rate-limit tests |
| **Report fit** | Does it produce JSON/SARIF/HTML adequate for analysis and comparison? | Schema validation, coverage/metadata sidecar |
| **Workflow fit** | Does it create, merge, update, and close tickets per lifecycle? | Sync/reopen/dedup PoC, audit history |
| **Operational fit** | Does it operate at scale, in restricted networks, on isolated runners? | Benchmarks, costs, timeout/retry/resource telemetry |
| **Governance fit** | Does it provide RBAC, SSO, auditing, retention, secrets/data controls? | Security review and actual permission tests |
| **Maintainability** | Are APIs/schemas/integrations stable and maintained? | Pinned versions, migration exercise, owner/runbook |

Do not optimize solely by **the integration count on a website**. A “built-in” integration may only upload a PDF, lose triage state, or fail to work with self-hosted trackers. Similarly, “supports SARIF” does not guarantee **bidirectional export/import, fingerprint normalization, or coverage reporting**.

### 1.2. SAST, DAST, and complementary tools are not interchangeable

| Tool family | Primary inputs | Examples | Workflow integration limits |
| --- | --- | --- | --- |
| **SAST** | Source code, build, AST/taint/dataflow | Semgrep, CodeQL | Cannot know all runtime configs/business AuthZ alone |
| **DAST** | Running app, HTTP requests/responses | ZAP | Depends on auth, state, scope, handler reachability |
| **SCA** | Dependency graph/SBOM, advisory DB | Dependency scanners | CVE matches need impact/reachability triage |
| **Secret scan** | Source, commits, artifacts | Secret detection engines | Candidates need verification and proper revocation |
| **Container image** | Image digests and packages | Image scanners | Does not detect app-level BOLA logic |
| **IaC/cloud posture** | Terraform/K8s manifests/live resources | IaC/CSPM tools | Does not replace SAST/DAST for business flows |

In this lesson, Semgrep and CodeQL represent **SAST**, while ZAP represents **DAST**. When an organization needs SCA, secrets, images, and IaC, they act as **complements** in the architecture; never use ZAP's integration score to decide whether ZAP can “replace CodeQL” or vice versa.

### 1.3. Constraints to lock down before the PoC

For example, a Java/Spring + SPA team might require:

- GitHub Actions, GitLab CI, or Jenkins currently in use; hosted/self-hosted runners.
- A 12-module monorepo with Java/Kotlin/TypeScript and generated code.
- PR scans within a **team-approved time budget**; full scans post-merge or scheduled.
- Staging with SSO login, CSRF/nonces, and multi-tenant test fixtures.
- **SARIF** reports for code scanning; JSON for aggregators; HTML for human reading only.
- Trackers such as GitHub Issues, GitLab Issues, Jira, or an AppSec finding management system.
- Restrictions on sending source/responses/PII outside approved data regions.
- Gates blocking **confirmed vulnerabilities**, while separately reporting **tool failures / coverage gaps**.

These are example requirements, not universal defaults. If a requirement is not yet determined, mark **`UNKNOWN`** and assign an owner to verify—never award high scores simply because a vendor says “supports CI.”

### 1.4. One non-negotiable minimum requirement

Any tool must allow distinguishing:

~~~text
SCANNER_EXECUTION_FAILED       tool did not execute validly
SCAN_COMPLETED_WITH_GAPS       tool ran, but scope was incomplete
NO_FINDINGS_IN_EVALUATED_SCOPE 0 alerts within what was actually checked
FINDINGS_REQUIRE_TRIAGE        alerts exist, not all are necessarily TP
CONFIRMED_FINDING              real flaw backed by evidence
RISK_ACCEPTED                  real risk approved per policy
FIXED_VERIFIED                 fixed and retested on exact artifact
~~~

If a CI plugin collapses every failure into `success` or assumes “no JSON found ⇒ zero findings,” **do not use it as a mandatory security gate** until an additional collector/validator layer is added.

## 2. Setting evaluation scope and acceptance criteria

### 2.1. Split requirements into MUST / SHOULD / NICE-TO-HAVE

| Tier | Example requirement | Verification method |
| --- | --- | --- |
| **MUST** | Runs in approved CI environment, emits machine-readable output | PoC job on real runner |
| **MUST** | Never treats scan failure as zero findings | Inject config/timeout failure and inspect gate |
| **MUST** | Protects secrets/source/evidence and enforces API permissions | Security review + permission tests |
| **MUST** | Proves files/modules/routes and auth cases were evaluated | Coverage report/baselines |
| **MUST** | Binds results to source commit or deployment digest | Provenance check |
| **SHOULD** | SARIF 2.1.0 or standard mapping adapter, stable fingerprints | Schema validation + dedup tests |
| **SHOULD** | Bidirectional ticket sync with owner and reopen | Issue lifecycle PoC |
| **SHOULD** | Retry/backoff, rate limits, and audit logging | API fault injection |
| **NICE** | Custom dashboards, cross-team historical comparisons | Demo/analytics check |
| **NICE** | Zero-code marketplace connector | Test actual connector, never trust brochures |

**MUST** criteria eliminate tools that fail them. Never let a high average score compensate for failing an access/secrets or scan-validity requirement. A tool **with an internal adapter** may be acceptable if adapter maintenance effort and ownership are factored in.

### 2.2. What artifacts are needed in a PoC?

1. A fixture repository **containing known flawed code** and matching safe code.
2. A staging application with auth state and synthetic accounts/objects for DAST.
3. A real pipeline or runner configured equivalently to production.
4. Pinned scanner versions/rulesets/query packs.
5. Machine-readable reports paired with execution/coverage/provenance metadata.
6. Test SARIF/JSON ingestion and validation records.
7. Test tickets in the tracker with owner/severity/links and close/reopen workflows.
8. Fault-injection tests: missing report, malformed JSON, timeout, expired token, permission denied.
9. Logs of latency, resource costs, maintenance tasks, and unknowns.

**Never use real customer data** to make a PoC “more realistic.” Synthetic fixtures suffice to prove the finding-handling workflow works accurately.

### 2.3. “Native support” must be checked at the operation level

A tool may expose an API that only **reads findings** without triggering scans, or export SARIF without preserving sufficient DAST HTTP evidence. Build a capability matrix:

| Capability | Available natively? | Available via adapter? | Remaining risk |
| --- | --- | --- | --- |
| Trigger scan | CLI/scheduled/API | CI wrapper | Varies by plan/version |
| Poll progress | Native status endpoint | Job log parsing | Lacks detailed progress |
| List/export findings | JSON/SARIF API | Converter | Loses context/line mapping |
| Upload SARIF | Integration/platform support | Uploader script | Permission/schema limits |
| Create issue | Native connector | Tracker REST API | Dedup/ownership semantics |
| Reopen issue | Bidirectional sync | State reconciler | Update loops / false closures |
| Baseline auth | DAST context/plugin | External test harness | DAST fails to reach handler |
| Coverage report | Native metrics | Sidecar inventory | “Complete” without proof |

Lacking native capability does not automatically disqualify a tool; what matters is **total cost, accuracy, and maintenance risk of the final integrated solution**.

## 3. Reference architecture for scanner integration

### 3.1. Separation of responsibilities

~~~mermaid
flowchart TD
    A["PR / commit / build / staging deployment"] --> B["CI orchestration & run manifest"]
    B --> C["SAST: Semgrep"]
    B --> D["SAST: CodeQL"]
    B --> E["DAST: ZAP (authorized target)"]
    C --> F["Raw outputs + exit/diagnostics"]
    D --> F
    E --> F
    F --> G["Artifact & provenance validator"]
    G --> H["Tool-specific adapters"]
    H --> I["Normalized findings + coverage + execution"]
    I --> J["Triage / dedup / severity policy"]
    J --> K["Issue tracker + AppSec case management"]
    J --> L["Independent CI release gate"]
    K --> M["Remediation / review / exceptions"]
    M --> N["Fix commit + targeted retest"]
    N --> B
    L --> O["Decision with evidence and owners"]
~~~

**Scanner output must never go straight into a tracker or gate without integrity and scope verification.** Still, this is a logical diagram; a smaller organization may combine the validator and adapters in one job, provided tests, accountability, and audit trails exist.

### 3.2. Six boundaries to protect

| Boundary | Threat | Requirement |
| --- | --- | --- |
| Repository → CI runner | Untrusted PR code executes with strong credentials | Runner sandbox, scoped tokens, separate privileged jobs |
| CI → scanner service | API key or source code exposure | Secret store, TLS, data residency, scope |
| Scanner → raw report | PII, tokens, user-controlled messages | Redaction, artifact ACL/retention, output escaping |
| Raw report → normalizer | Malformed/malicious JSON/SARIF | Schema validation, size limits, untrusted input handling |
| Normalizer → tracker | Duplicate storms, injection, wrong ownership | Idempotency keys, dedup, template allowlist |
| Tracker → release gate | Manually closed tickets or fake exceptions | Authoritative triage/approval state, signed/audited decisions |

Never automatically trust a closed ticket as **a fixed vulnerability**: tickets can be closed as duplicates, false positives, accepted risks, or mistakes. Gates need **technical status and retest evidence**.

### 3.3. An assessment carries multiple independent states

~~~yaml
# Learning schema, NOT native tool output.
assessment:
  id: "SAST-2026-12-07-R8"
  tool: "CodeQL"
  target:
    source_commit: "abc1234"
    build_id: "build-041"
  execution:
    status: "COMPLETED"
    exit_code: 0
    report_integrity: "VALID"
  coverage:
    planned_modules: ["api", "orders", "payment"]
    evaluated_modules: ["api", "orders"]
    status: "PARTIAL"
  detection:
    status: "FINDINGS"
    raw_alert_count: 3
  triage:
    confirmed: 1
    false_positive: 1
    needs_investigation: 1
  release:
    decision: "REVIEW_REQUIRED"
    reason: "Payment module missing; confirmed vulnerability open"
~~~

**Completed execution can coincide with `PARTIAL` coverage.** When evaluating a tool switch, check whether the tool supplies data for both dimensions natively or requires **instrumentation/sidecars** to fill the gap.

## 4. CI/CD: evaluating from local CLI to release gate

### 4.1. Questions per stage

| Stage | Questions to test |
| --- | --- |
| Checkout | Does the tool use the right commit, submodules, generated code, lockfiles? |
| Install | Are versions/digests pinned? Are rule/query packs fetched reliably, with offline support? |
| Build/extract | Does CodeQL capture the right modules; what do build logs report? |
| Execute | Timeouts, memory, concurrency, exit semantics, interruption handling? |
| Artifacts | Are JSON/SARIF emitted properly, readable by parsers, checked for schema/hash? |
| Upload | Idempotency, retries, permissions, branch/ref matching? |
| Triage | Do new alerts separate FP/TP/unknown; who has suppression rights? |
| Gate | How does a scanner crash differ from a security-severity failure? |
| Deployment | Did DAST scan the right build/image digest and staging URL? |
| Recovery | How are stops, cancellations, and missing artifacts handled? |

### 4.2. Three common execution patterns

**Inline CI scanner:** CLI runs inside the PR/merge job, outputting report artifacts for fast feedback. Requires managing dependencies/CPU/memory and preventing tool crashes from becoming false negatives.

**Remote/SaaS service:** CI submits metadata/code or calls an API to start a scan, then polls status and fetches results. Review data transfers, API permissions, rate limits, scan queue latency, and job–artifact consistency.

**Hybrid:** CI runs local scans and pushes findings to a central platform for triage/tracking/reporting. Must handle **two state sources**: local execution and cloud ingestion; failed cloud uploads must not erase local findings.

### 4.3. Do not rely on one exit code for every conclusion

Some CLIs return non-zero when findings exceed a threshold; others return non-zero when a command or config fails. Interpretation rules must be **version-specific**; Semgrep, CodeQL, and ZAP share no universal exit-code table.

~~~text
Job runner status: SUCCESS/FAILURE/CANCELLED/SKIPPED
Scanner execution: COMPLETED/FAILED/TIMED_OUT
Coverage: COMPLETE/PARTIAL/UNKNOWN
Security signals: FINDINGS/NO_FINDINGS/NOT_EVALUATED
Finding verdict: CONFIRMED/FP/UNVERIFIED
Release decision: ALLOW/BLOCK/REVIEW/WAIVER
~~~

For instance, `semgrep scan ... || true` lets the job **continue collecting artifacts**, yet without capturing the original exit/result/diagnostics and enforcing a **mandatory downstream aggregator**, the workflow falsely reports green. Likewise, `continue-on-error` or `allow_failure` must be guarded by an aggregation step.

### 4.4. Failure scenarios required in acceptance tests

1. Scanner returns non-zero **due to finding policy**.
2. Scanner returns non-zero **due to execution error**.
3. CLI exits 0 while **ruleset is empty or file scope was excluded**.
4. Job is `cancelled`, `skipped`, or times out before writing the report.
5. Report shows `results: []` yet **extraction missed a module**.
6. JSON/SARIF artifact is missing or malformed.
7. Findings upload succeeds while ticket sync fails.
8. DAST hits a login page or WAF denial instead of the business handler.
9. Job reruns on a different commit/build while keeping an old artifact name.
10. Exception expired or risk owner never approved it.

If a candidate tool cannot surface these situations via its API/CLI or adapters, record **integration risk** in the selection report.

## 5. Evaluating integrations with GitHub Actions, GitLab CI, and Jenkins

### 5.1. Compare by contract, not just platform name

| Criterion | GitHub Actions | GitLab CI/CD | Jenkins |
| --- | --- | --- | --- |
| Pipeline definition | Workflow YAML and jobs/steps | `.gitlab-ci.yml`, stages/jobs | Jenkinsfile/pipelines |
| Artifact storage | Workflow artifacts | Job artifacts | Archiving or artifact store/plugin |
| Status/branch protection | Checks and required status checks | Pipeline/MR approvals, policies | Build status and SCM integration |
| Secrets/permissions | Repo/org/environment secrets, job token permissions | CI variables, masking/protection, job tokens | Credentials store, plugin/agent policy |
| Triggers/feedback | Push/PR/schedule/workflow | Push/MR/schedule/pipeline | SCM/webhooks/cron |
| Verify carefully | `continue-on-error`, `always()`, PR forks, token scopes | `allow_failure`, artifacts on failure, rules | `catchError`, plugin versions, agent isolation |

These are **general architectural traits**, not guarantees across every tier, plugin, or platform limit. When using self-hosted runners or internal CI, test **actual runner permissions and network paths**.

### 5.2. Illustrative GitHub Actions workflow skeleton

~~~yaml
# SKELETON, do not run verbatim.
# ACTION_SHA, tool-version, and scripts/ci/* are reviewed placeholders.
name: Security checks and evidence
on:
  pull_request:

permissions:
  contents: read

jobs:
  semgrep:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@ACTION_SHA
      - name: Collect scanner outcome and report
        id: scan
        continue-on-error: true
        run: |
          scripts/ci/run-semgrep-with-metadata.sh
      - name: Upload evidence even on scanner failure
        if: always()
        uses: actions/upload-artifact@ACTION_SHA
        with:
          name: semgrep-evidence
          path: evidence/semgrep/
          if-no-files-found: error

  security_gate:
    needs: [semgrep]
    if: always()
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@ACTION_SHA
      - name: Collect required artifacts and job outcomes
        run: scripts/ci/collect-required-evidence.sh
      - name: Validate scan, coverage, findings, exceptions
        run: scripts/ci/assess-release-policy.sh
~~~

The deliberate point here is a gate job using `if: always()` that **checks both artifacts and original outcomes**, instead of trusting a green job status when the scan step uses `continue-on-error`. However, these scripts do not exist in this lesson, and a real `security_gate` job must **download artifacts, verify dependencies/permissions, validate each report type, and handle skipped/cancelled states**. Never copy this skeleton and assume you have a complete quality gate.

### 5.3. Equivalent GitLab CI design

~~~yaml
# GitLab pseudoconfig: script placeholders must be implemented.
stages: [scan, validate]

semgrep_scan:
  stage: scan
  script:
    - scripts/ci/run-semgrep-with-metadata.sh
  artifacts:
    when: always
    paths:
      - evidence/semgrep/

assess_security:
  stage: validate
  script:
    - scripts/ci/validate-semgrep-evidence.sh
    - scripts/ci/assess-release-policy.sh
~~~

In a real pipeline, if an upstream stage fails, **downstream stages may be skipped** depending on workflow/rules/needs/when. Configure conditions so the validation job **runs as intended with artifacts** without masking failures. The snippet above **is not a complete configuration handling every failure path**; it illustrates separating **collection** from **decision-making**.

### 5.4. Jenkins and plugin compatibility

In Jenkins, teams commonly combine:

- Pipeline stages running CLIs inside isolated agents.
- `archiveArtifacts` or an artifact store for filtered JSON/SARIF/logs.
- Version-matched scanner adapters/parsers; build status/tracker updates.
- Jenkins credentials and external scanner/tracker IAM.
- Gate stages assigning **`UNSTABLE`/`FAILED`/`BLOCKED`** per agreed policy.

A plugin may render a findings dashboard yet **provide no guarantee** that it understands every scanner's rules, coverage, or version. Before adopting a plugin, test **a new finding, a duplicate, a parse error, and a missing report**, and verify it retains source artifacts and owners.

### 5.5. Controlling untrusted PR code

A key CI integration requirement is handling **PRs from forks/untrusted contributors**. Never grant:

- Registry write tokens or production credentials to jobs executing PR code.
- DAST test accounts authorized to read real data.
- Tracker tokens able to edit the entire project when only commenting is needed.
- Rights to alter risk exceptions or required status checks from unreviewed PRs.

If separating an **untrusted scan job** from a **privileged upload/gate job**, enforce artifact validation and reviewed workflow boundaries. Never judge trust solely by “a popular marketplace action.”

### 5.6. Performance and cost must be measured on real repos or representative fixtures

| Metric | Why it matters | How to measure |
| --- | --- | --- |
| Cold-start/setup time | Installing CLIs, downloading rules/queries and deps | 5–10 runs on matching runners |
| Incremental PR latency | Developer feedback loop | Median, p95 by diff size |
| Full scan duration | Scheduled/release gates | Median, p95 by module count |
| Peak memory/disk | Runner OOM, oversized databases | Telemetry, worst-case |
| Concurrency/queue time | SaaS/runner quotas | Bounded concurrent runs |
| API rate-limit impact | Throttled sync/findings | 429s, backoff, retry budgets |
| False-positive triage hours | AppSec operational cost | Review time per rule |
| Data egress/storage | Privacy and result retention costs | Artifact sizes, retention |
| Adapter maintenance | Upgrades/schemas/lifecycle | Churn count, engineering effort |

Do not decide purely on **license price**. A free CLI needing heavy rule/CI/adapter upkeep can cost more than a centrally managed solution; a convenient SaaS might fail organizational data residency or API permission policies.

## 6. Integration APIs: contracts, lifecycle, and reliability

### 6.1. Which operations do integration APIs support?

An integration API may cover:

| Operation | Expected input / output | PoC questions |
| --- | --- | --- |
| Start scan | Target artifact/scope/rules → scan ID | Native API or CLI trigger only? |
| Query status | Scan ID → queued/running/complete/fail | Are partial/timeout states reported? |
| Download report | Scan ID/version → JSON/SARIF/ref | Pagination, limits, retention? |
| List findings | Filters/cursor → findings | Stable IDs, rule refs, locations, severity? |
| Retrieve evidence | Finding ID → safe evidence refs | Access control, redaction, retention? |
| Change triage | Finding ID + verdict → audit event | Permissions, version conflicts? |
| Compare scans | Run A + B → differences | Distinguishes rule/scope/version drift? |
| Webhook | Event → consumer notification | Signing, replay protection, retries? |
| Issue sync | Finding refs → ticket state | Idempotency/reopen/owner mapping? |

**Not every tool offers every endpoint.** A CLI may satisfy Start scan/Download report well while relying on CI orchestration to poll status. Evaluate the **overall integrated solution**, rather than forcing every tool to expose a remote scan API.

### 6.2. State machine for a remote scan

~~~mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> QUEUED
    QUEUED --> RUNNING
    RUNNING --> COMPLETED
    RUNNING --> FAILED
    RUNNING --> CANCELLED
    RUNNING --> TIMED_OUT
    COMPLETED --> INGESTING
    INGESTING --> READY
    INGESTING --> INGEST_FAILED
    READY --> [*]
    FAILED --> [*]
    TIMED_OUT --> [*]
    CANCELLED --> [*]
    INGEST_FAILED --> [*]
~~~

These are **conceptual adapter states**, not built-in enums in Semgrep/CodeQL/ZAP. An API may merge `INGESTING` and `COMPLETED` or omit cancellation. When mapping native states, preserve **the reason for missing mappings** rather than guessing.

### 6.3. Polling requires timeouts and backoff

An API client must never do:

~~~text
while scan.status != "COMPLETED":
    call every 100 ms forever
~~~

Better design:

~~~text
POST start scan with immutable target/scope and request id
→ receive scan id
→ poll status with max deadline, bounded exponential backoff
→ respect documented rate limits / Retry-After
→ if terminal FAILED/CANCELLED/TIMED_OUT: record operational state
→ if COMPLETED: fetch report and validate scope/artifact
→ ingest findings only after provenance/schema checks
→ write final assessment and release decision
~~~

Never auto-retry a **side-effecting active DAST scan** without system-owner confirmation of safety/idempotency. For APIs where retries could spawn **two scans**, use idempotency keys if supported or check request IDs against a state store.

### 6.4. Illustrative REST contract, not a vendor endpoint

~~~http
POST /integration/v1/assessments HTTP/1.1
Host: scanner-integration.example.test
Authorization: Bearer <REDACTED>
Content-Type: application/json

{
  "requestId": "pr-041-semgrep-abc1234",
  "tool": "semgrep",
  "sourceCommit": "abc1234",
  "rulesetRevision": "R7",
  "scopeRef": "reviewed-scope-manifest"
}
~~~

~~~json
{
  "assessmentId": "assessment-fixture-041",
  "status": "QUEUED",
  "targetRef": "source-commit-abc1234",
  "requestId": "pr-041-semgrep-abc1234"
}
~~~

This is an **illustrative team-designed API**, **not an actual Semgrep, GitHub, ZAP, or CodeQL endpoint**. It shows the need to bind **`requestId` + target identity + ruleset identity** right at scan creation.

### 6.5. Webhooks can be faster than polling yet introduce more failure modes

When a scanner/backend invokes a webhook:

- Verify origin via **reviewed signatures/mTLS or equivalent**.
- Enforce timestamp/replay windows per contract, avoiding blind duplicate acceptance.
- Use idempotent event IDs; handle **at-least-once delivery**.
- Never trust a webhook saying “COMPLETED” while **the report is missing or unvalidated**.
- Track retries/dead-letter queues, backpressure, delivery failures, and periodic reconciliation.
- Never log bearer tokens or webhook secrets in payloads.

A `scan.completed` webhook is a **workflow event**, not a security verdict. It must trigger **fetching and validating the report**.

### 6.6. Tokens, permissions, and separation of API duties

| Component | Least-privilege scope | Must not be granted |
| --- | --- | --- |
| CI scanner | Read source/target and upload assessments per repo | Org-wide admin |
| Normalizer | Read report/evidence metadata | Edit source or approve releases |
| Tracker sync | Create/update issues in permitted projects | Delete all issues or edit all users |
| Security reviewer | Update technical verdicts with audit | Alter source runs/provenance |
| Risk owner | Approve risk acceptances per policy | Alter raw findings or scan status |
| Release gate | Read verified assessments/approvals and publish decisions | Self-create exceptions |

Always verify **actual permissions, scopes, and role bindings** on the real tool/version. An `API token` named “read-only” might still read sensitive source or evidence; verify **data-level authorization**.

### 6.7. API pagination, ordering, and partial responses

If a findings-list endpoint returns 100 pages:

- Never stop at page 1 and report “100 findings” as the final total.
- Use cursors/pagination per contract with **snapshot/query consistency** if supported.
- Handle 429/500 with bounded retries—never silently drop missing pages.
- Track deduplication IDs/`lastUpdatedAt` to avoid duplicates if data mutates mid-fetch.
- If not all pages were retrieved, record **`INGESTION_PARTIAL`**; retain collected findings without claiming **all** findings synced.

**Dashboard finding counts must never be treated as the source of truth** if API sync is incomplete or data freshness is unverified.

### 6.8. API error taxonomy

| HTTP/API condition | Likely cause | Handling |
| --- | --- | --- |
| 400 validation error | Invalid request schema | Fix adapter, do not retry blindly |
| 401 unauthorized | Invalid/expired token | Rotate/re-auth via valid mechanism |
| 403 forbidden | Missing permission or policy block | Check IAM/roles; never self-escalate |
| 404 scan ID not found | Wrong target/account, eventual consistency, or deleted | Reconcile ID and contract |
| 409 conflict | Retry with same key or update version conflict | Use idempotency/reconciliation |
| 429 rate limited | API quota exceeded | Back off per specification |
| 5xx | Service failure | Bounded retry, keep pending state |
| Timeout | Network or backend still processing | Do not assume request had no side effect |

Not every vendor uses these exact status codes. **Read the actual contract** and test fault scenarios before automating.

## 7. SARIF: standardizing static analysis outputs and its limits

### 7.1. What is SARIF?

**SARIF — Static Analysis Results Interchange Format** is a standardized JSON format for exchanging static analysis outputs. **SARIF v2.1.0** is widely used by code scanning platforms. A SARIF file can hold multiple **`runs`**, each carrying tool info, rules, results, and related diagnostics.

SARIF is helpful when:

- One system ingests results from **multiple static analyzers**.
- Mapping **rule → file → line/region → message/severity** is needed.
- Preserving stable identifiers/fingerprints and comparing findings across scans.
- Displaying PR/code scanning annotations or archiving per build.

However, **SARIF is not proof of complete scanner scope**, does not replace a run manifest, and does not automatically turn raw security findings into confirmed TPs. It also **does not capture dynamic data** such as authentication baselines, HTTP sessions, or request/response details needed by DAST in business context.

### 7.2. Key structural elements

| Element | Meaning | Integration notes |
| --- | --- | --- |
| `version` | SARIF format version | Check `2.1.0` when required by integration |
| `$schema` | JSON schema URI, optional | Present/absent depending on producer/consumer |
| `runs[]` | One or more analysis runs | Do not assume only the first run exists |
| `tool.driver` | Tool name/version and rule metadata | Preserve rule identity, tool provenance |
| `tool.driver.rules[]` | Rule IDs, help, properties | Severity descriptions are not ground truth |
| `results[]` | Findings/observations | `results: []` does not prove adequate coverage |
| `result.ruleId` | Associated rule | Should align with definition when present |
| `result.level` | `note`/`warning`/`error`/`none` per producer | Does not map 1:1 to CVSS |
| `message` | Description of finding | Untrusted text, requires escaping/redaction |
| `locations[]` | File/region/symbol when applicable | DAST URLs are not source file lines |
| `partialFingerprints` | Stable tokens aiding matching | May be absent or differ by producer |
| `invocations` | Run metadata when emitted by producer | May lack extraction/coverage details |
| `properties` | Producer extension metadata | Consumers may ignore |

These are **typical field groups**, not a requirement that all appear in every file. Validators must follow the **official SARIF schema, producer contract, and consumer requirements**, never assuming optional fields always exist.

### 7.3. Abbreviated SARIF 2.1.0 example

~~~json
{
  "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "ExampleSAST",
          "version": "1.2.0",
          "rules": [
            {
              "id": "EXAMPLE.SQL.001",
              "shortDescription": {
                "text": "Possible unparameterized SQL query"
              }
            }
          ]
        }
      },
      "results": [
        {
          "ruleId": "EXAMPLE.SQL.001",
          "level": "warning",
          "message": {
            "text": "Review untrusted input reaching SQL execution."
          },
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "src/main/java/example/OrderQuery.java"
                },
                "region": {
                  "startLine": 42
                }
              }
            }
          ],
          "partialFingerprints": {
            "primaryLocationLineHash": "example-fingerprint-only"
          }
        }
      ]
    }
  ]
}
~~~

This example **only illustrates structure**, not real output from a scanner or a production-ready fingerprint. When uploading to a platform's code scanning feature, verify **schema, encoding, limits, URI mapping, fingerprint support, and auth permissions** of the target product/version.

### 7.4. Source locations and URI mappings can break

Suppose CodeQL runs inside a container at path:

~~~text
/workspace/src/main/java/example/OrderQuery.java
~~~

while the repository in GitHub/GitLab has a different root or uses a monorepo working directory. If the adapter writes container-absolute URIs that fail to match the repo checkout, reviewers cannot click through to the exact line. Ensure you:

1. Identify the true **source root** of the scan.
2. Normalize paths **relative to the repository** when required by the consumer.
3. Verify region fields match exact lines/columns in the **scanned commit**.
4. Distinguish generated code, vendored files, submodules, and symlinks.
5. Attach source revision/branch/ref so findings do not render on the wrong commit.

Never merge SARIF from commit A onto commit B and assume line 42 is still the same bug.

### 7.5. Severity and confidence do not map naively

SARIF `result.level` usually represents result prominence per producer convention, not a CVSS score or a DAST “risk rating.”

| Scanner field | Meaning in native context | Avoid assuming |
| --- | --- | --- |
| Semgrep rule severity | Priority configured per rule/engine | Automatically CVSS = 9.8 |
| CodeQL result level | Level of query result | Confirmed exploit |
| ZAP risk | Risk rating in ZAP alert | Losslessly equivalent to a SARIF level |
| ZAP confidence | Alert certainty | Severity or authorization validity |
| CVE/CVSS | Severity per advisory/version data | Final business priority |

When mapping into a tracker with a fixed severity list, also store **original severity, source scanner, mapping policy version, and confidence**. Never erase original metadata just for tidy sync.

### 7.6. SARIF may fail to preserve full DAST data

A ZAP alert can involve:

- URL, HTTP method, parameter, context.
- Risk/confidence, plugin/rule ID.
- Request/response evidence, headers/bodies, authentication state.
- Session/tenant fixtures and application handlers.
- Multiple instances of the same type across routes.

SARIF focuses on **static analysis results and source locations**. An adapter can project a DAST finding into SARIF if accepted by a consumer, yet must never **fabricate a source line** for a URL or drop **method/parameter/evidence**. Options:

1. Use **native ZAP JSON/XML** for AppSec triage and trackers.
2. Emit a **SARIF projection** for code scanning *if* the consumer supports valid mapping.
3. Keep the **raw ZAP report and sidecar metadata** as the primary evidence source.
4. Declare any fields omitted or unrepresentable in SARIF.

**A schema-valid SARIF that loses vital business semantics** still fails integration standards.

### 7.7. SARIF `results: []` differs from “no vulnerabilities”

~~~json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {"driver": {"name": "ExampleStaticAnalyzer"}},
      "results": []
    }
  ]
}
~~~

This is an abbreviated SARIF-shaped example. It does not specify extracted modules, rule packs, tool errors, or whether the run matches the right commit. **Never automatically conclude `results: []` means “fully scanned and secure.”** Require an independent **assessment sidecar**:

~~~yaml
sarif_sidecar:
  scan_id: "SAST-041"
  source_commit: "abc1234"
  tool_version: "pinned"
  ruleset: "reviewed-R7"
  execution_status: "COMPLETED"
  coverage_status: "PARTIAL"
  expected_modules: ["api", "orders", "payments"]
  evaluated_modules: ["api", "orders"]
  report_ref: "artifact/run-041/result.sarif"
  report_integrity: "VALID"
  conclusion: "NO_ALERTS_IN_EVALUATED_MODULES_ONLY"
~~~

This sidecar is also an **educational schema**, not built into every product. It enforces invariants that native SARIF alone does not guarantee.

### 7.8. Testing a SARIF integration

- [ ] Consumer parses the exact SARIF version/schema.
- [ ] Rule names/descriptions are not dropped or distorted.
- [ ] File/line mapping matches **commit and repository root**.
- [ ] Severity/level maps per policy while preserving original ratings.
- [ ] Scans containing multiple `runs` are not partially dropped.
- [ ] Results with multiple locations/related locations are interpreted accurately.
- [ ] `partialFingerprints` do not collide artificially and merge distinct findings.
- [ ] Empty SARIF pairs with execution/coverage evidence.
- [ ] Malformed/truncated SARIF becomes `REPORT_INVALID`, never 0 findings.
- [ ] DAST-specific evidence stays in appropriate reports/sidecars.
- [ ] Credentials and PII in messages/code snippets are redacted.

## 8. Normalizing reports: avoiding semantic loss across formats

### 8.1. Use a common finding model without over-flattening

A normalized data model:

~~~json
{
  "schemaVersion": "example-1",
  "findingId": "F-SAST-042",
  "source": {
    "tool": "CodeQL",
    "toolVersion": "pinned",
    "ruleId": "reviewed-rule-id",
    "assessmentId": "SAST-041"
  },
  "target": {
    "service": "orders-service",
    "commit": "abc1234",
    "environment": "ci"
  },
  "location": {
    "kind": "source",
    "file": "src/main/java/example/OrderQuery.java",
    "line": 42
  },
  "signal": {
    "originalSeverity": "warning",
    "message": "Untrusted input may reach SQL execution",
    "evidenceRef": "redacted-evidence-042"
  },
  "triage": {
    "technicalVerdict": "NEEDS_INVESTIGATION",
    "reviewer": null
  },
  "remediation": {
    "state": "OPEN",
    "owner": "orders-team"
  },
  "tracking": {
    "ticketRef": null
  }
}
~~~

This is an **example internal contract**, not native SARIF/CodeQL. For DAST, `location.kind` can be `http` holding method, normalized URL route, parameter, role, and deployment; never force every finding into a single `file:line` field.

### 8.2. Preserve evidence by data type

| Finding type | Suggested location | Evidence to retain |
| --- | --- | --- |
| SAST code | Repo path, line, symbol, source/sink path | Code flow and guard review |
| DAST HTTP | Deployment, route, method, parameter, auth context | **Redacted** request/response, baseline/fixture |
| Dependency CVE | Package, version, advisory, artifact | SBOM/advisory/distro metadata |
| Container image | Image digest, layer/package | Scanner DB/version, effective deployment |
| IaC | Resource ID, file/plan, environment | Rendered manifest/plan/live state |

For a **cross-tool root cause** (e.g., Semgrep and ZAP both highlighting exposed Actuator), keep **separate evidence items** and link them to one root issue after review. Never merge merely on matching title strings.

### 8.3. Stable fingerprints and deduplication

A **good** fingerprint identifies the same issue across runs even when:

- Line numbers shift due to added comments.
- Scanner messages change slightly.
- Source paths move during a monorepo refactor.
- The scanner discovers additional related locations.

Yet it must never merge two distinct vulnerabilities merely for sharing a rule and file. Signals include:

- **Stable** tool rule ID/query ID.
- Canonical repository/service/resource identity.
- Normalized source/sink/symbol or endpoint+method+parameter.
- Finding-specific semantic identifiers when provided by the scanner.
- Version/config/tenant/role when they distinguish occurrences.

**No single universal hash** prevents every duplicate while keeping every distinct finding. Test renames, moves, code edits, multi-instance bugs, fixed/reintroduced flows, and rule version changes.

### 8.4. Never use line number alone as identity

~~~text
Bad key:
  scanner + ruleId + line=42

Better starting point:
  scanner + ruleId + repository/asset +
  normalized code location / sink / route context +
  tool fingerprint (if available)
~~~

If line 42 shifts to 46 after adding imports, a line-based key spawns a brand-new ticket for the same root cause. Conversely, if code at line 42 is replaced by a different flaw, an overly loose key can wrongly reuse a closed ticket.

### 8.5. Field mapping and reporting missing fields

| Source field | Normalized field | If absent |
| --- | --- | --- |
| Rule ID/plugin ID | `source.ruleId` | `UNKNOWN`, never invent fake rules |
| Risk/confidence | `signal.originalSeverity/confidence` | `NOT_PROVIDED` |
| File/line | `location.source` | Do not fabricate for DAST |
| URL/method/parameter | `location.http` | `UNKNOWN_LOCATION`/incomplete |
| Request/response | `evidenceRef` | Record missing evidence; never copy raw PII |
| Scanner execution | `assessment.execution` | `UNKNOWN`, block clean claim |
| Coverage | `assessment.coverage` | Never default to `COMPLETE` |
| Vendor fingerprint | `identity.vendorFingerprint` | Apply custom dedup policy |
| Triage/acceptance | `governance` | Never infer from alert status |

When a critical field is missing from the chosen report format, never backfill a “nice” default. **Scrutinize connectors for their ability to preserve decision-critical semantics.**

### 8.6. Where does SARIF sit in the pipeline?

~~~mermaid
flowchart LR
    A["Semgrep JSON / SARIF"] --> V["Validate native + provenance"]
    B["CodeQL SARIF"] --> V
    C["ZAP JSON / HTML"] --> V
    V --> N["Typed normalized finding model"]
    N --> T["Issue tracker / AppSec platform"]
    N --> G["Independent quality gates"]
    A --> S["SARIF view when supported"]
    B --> S
    S --> CSG["Code scanning UI"]
    C --> RAW["Retain DAST raw evidence + sidecar"]
~~~

**Not every scanner must emit native SARIF** if the architecture provides a clean common interface, reliable adapters, and solid provenance. Selection criteria should ask: **which fields are needed for verification, triage, and governance, and do they reach the right destination?**

## 9. Evaluating Semgrep, CodeQL, and ZAP on integration capabilities

### 9.1. A starting matrix, not an absolute ranking

| Criterion | Semgrep | CodeQL | ZAP |
| --- | --- | --- | --- |
| Check type | SAST, rules/taint per engine and product | SAST queries/dataflow on code database | DAST HTTP/API against runtime target |
| Common triggers | CLI and CI/platform integrations | CLI and code-scanning workflows | CLI/scripts, daemon/API/add-ons |
| Inputs/preconditions | Source, ruleset, parsing support | Source, extraction/build, query packs | Running app, auth, scope, session/fixtures |
| Machine-readable outputs | Depends on CLI/config/version, including JSON and supported formats | SARIF across many workflows | JSON/XML/HTML and API reports per mode/add-on |
| SARIF | Verify export mode/consumer per version | Common for code scanning | Do not assume native SARIF matches SAST |
| Critical CI failures | Rules fail to load, files ignored/parse fails | Database/extraction fails, query fails | Auth fails, crawl misses scope, WAF/rate limit |
| Verification point | Rule match + source/sink/guard | Query result + extraction coverage + model | Request/response + auth baseline + business policy |
| Tracker integration | Native platform/connector or API adapter | Code scanning UI/API or tracker adapter | ZAP report/API adapter or AppSec platform |
| Finding identity | Rule/file/semantic location; fingerprint if present | Query ID/source location/partial fingerprints | Plugin ID + route/method/parameter/context |
| Best timing | PR/commit, full scan | PR/merge/scheduled per build cost | Staging/pre-release and approved schedules |

**No single tool “wins” every row.** For Java taint/dataflow, CodeQL may fit depending on queries/models and builds; for fast custom pattern/security-config rules, Semgrep offers different strengths; for observing responses from a live API, ZAP solves a problem class static analysis cannot replace.

### 9.2. Semgrep: integration points to prove

**Potential strengths:**

- CLI modes suited to running in CI on source code.
- Configurable rulesets and rule tests supporting positive/negative fixtures.
- Machine-readable outputs for adapter processing.
- Platform/triage integrations depending on service and tier.

**What to verify in the PoC:**

1. Does the project use `semgrep scan` or `semgrep ci`? How do **exit semantics, cloud APIs, and policies** differ?
2. Are local rulesets/registry rules **pinned and offline-cacheable** per policy?
3. Do ignore configs accidentally omit sensitive modules?
4. Does the tool clearly report parser errors, skipped rules/files, and resource timeouts?
5. Does it emit JSON/SARIF matching consumer requirements with stable paths/fingerprints?
6. Does syncing findings to platforms/trackers use least privilege, and what data leaves the repository?
7. Can rule-specific suppressions be audited/reviewed/reopened?
8. Can raw results be preserved if cloud upload fails?

**Illustrative CLI example:**

~~~bash
# Only on repositories authorized by the owner.
# Verify options against the pinned Semgrep CLI version.
semgrep scan \
  --config ./security-rules \
  --json \
  --output semgrep-results.json \
  .
~~~

Output from this command still requires **run manifest + rule/coverage validation**. Never treat an empty or missing `semgrep-results.json` as “Semgrep certified the code clean.”

### 9.3. CodeQL: integration depends on code database and source provenance

**Potential strengths:**

- CodeQL provides a query language/dataflow model and code-scanning workflows.
- SARIF is a standard channel for feeding CodeQL results into code scanning.
- Controllable via CLI or platform automation depending on usage.

**What to verify in the PoC:**

1. Which Java/Kotlin modules are extracted? Are build commands, classpaths, and generated sources complete?
2. Does a monorepo need one or multiple databases, build jobs, and languages?
3. Which query pack/version is used, and can query sources be audited?
4. Does SARIF export carry accurate rule IDs, source locations, fingerprints, and tool versions?
5. Could a failed SARIF upload be misinterpreted as **0 alerts**?
6. Do required code-scanning permissions and branch/ref mappings match the CI platform?
7. Does query tuning support custom frameworks/auth guards to cut FP/FN?
8. Do build/extraction time/CPU/RAM and incremental/full optimizations meet SLAs?

**Illustrative stage example:**

~~~bash
# Illustrative CodeQL CLI only; verify syntax/query packs for your version.
codeql database create codeql-db \
  --language=java \
  --source-root=. \
  --command="./gradlew assemble"

codeql database analyze codeql-db \
  java-security-and-quality.qls \
  --format=sarif-latest \
  --output=codeql-results.sarif
~~~

Do not run verbatim if the project does not use Gradle or lacks that suite. On API/code-scanning platforms, check **upload permissions, SARIF limits, refs, and commit identity**. This flow illustrates architecture, **not a claim that every CodeQL setup uses these exact commands**.

### 9.4. ZAP: DAST integration hinges on authenticated coverage

**Potential strengths:**

- Automatable via CLI/scripts/daemon/APIs depending on mode.
- Can crawl, passive-scan, and active-scan **within approved scope**.
- Produces HTML/JSON reports and alert metadata when configured properly.
- Integrates into CI to test staging and capture evidence.

**What to verify in the PoC:**

1. Does staging run the exact image digest/revision of the release?
2. Are SSO/session/CSRF/nonce logins handled validly and reproducibly?
3. Do A/B accounts pass positive baselines through application handlers?
4. Do spider/OpenAPI/AJAX crawls reach all target API/SPA routes?
5. Does active scanning enforce request budgets, time windows, allowlists, and rollback?
6. How do ZAP reports retain plugin IDs, risk/confidence, URLs, parameters, and evidence?
7. What **route/method/parameter/identity context** fingerprints do DAST findings need in the tracker?
8. When WAFs/logins/rate limits block traffic, does the API/adapter report `ASSESSMENT_INCOMPLETE`?

**Illustrative packaged baseline:**

~~~bash
# Example on synthetic staging only; check docs for your specific ZAP version.
zap-baseline.py \
  -t https://staging.example.test \
  -J zap-results.json \
  -r zap-report.html
~~~

ZAP baseline usually does not replace **authenticated business authorization tests**. Never run active scans on production or side-effecting endpoints without ROE. A successful ZAP process exit **does not** prove protected APIs were evaluated.

### 9.5. Limits of this comparison

Vendor integrations change across **versions, plans, cloud/on-prem offerings, and marketplace actions**. The table in Section 9.1 is a **framework of questions**; before deciding, run a PoC and record:

~~~text
Candidate/version/mode:
Required feature:
Observed behavior:
Raw artifact/evidence:
Target environment:
Permissions used:
Limitations and vendor docs version:
Verified by:
Decision: PASS / FAIL / CONDITIONAL / UNKNOWN
~~~

Never make absolute claims like “ZAP has no SARIF” or “Semgrep always creates Jira tickets automatically” without checking the exact **mode/integration and version**.

## 10. Issue tracking integration: never create one ticket per alert blindly

### 10.1. Why scanner findings should not equal issue tickets 1:1

A single vulnerability can generate **multiple instances** across files/endpoints/scan modes, and a finding can **vanish temporarily** when a scanner breaks or skips a module. Creating a new ticket for every raw alert causes:

- Rapid backlog bloat with duplicates.
- Owners struggling to see root causes and delaying fixes.
- Tickets auto-closing on broken scans and losing real bugs.
- Unapproved suppressions “erasing” tickets from dashboards.
- Severity and workflow-state conflicts between trackers and finding sources.

Sound design separates three entities:

1. **Raw observation/alert:** emitted per scanner run, immutable.
2. **Canonical security finding/case:** triaged, holding identity, evidence, and status.
3. **Issue/ticket:** work item for remediation, review, risk exception, or scanner tooling repair.

One canonical finding can link multiple observations, and one ticket can group closely related findings **after review**; conversely, a finding spanning multiple owners may need a parent ticket and subtasks.

### 10.2. Distinct ticket types to separate

| Ticket type | Trigger | Example | Owner |
| --- | --- | --- | --- |
| **Vulnerability remediation** | Verified TP | BOLA on tenant API | App team |
| **Triage investigation** | Unclear alert | XSS candidate lacking browser context | AppSec/owner |
| **False-positive rule quality** | Recurring rule FP | Semgrep heuristic flags safe guard | Rule maintainer |
| **Scanner reliability** | Failed tool run | Broken CodeQL extraction | Build/Platform |
| **Assessment coverage** | Partial scope | ZAP missed protected APIs | DAST owner |
| **Risk acceptance review** | Policy-deferred TP | CVE requiring time-bound exception | Risk owner/AppSec |
| **Integration/adapter defect** | Sync, SARIF, API error | Jira duplicate storm | Integration owner |

Never assign **Critical application severity** to a tool failure, falsely implying “the app has a Critical vulnerability.” However, a scanner outage may carry **high operational severity** if it blocks releases; separate the scales and dashboards.

### 10.3. Minimum fields of a remediation ticket

~~~yaml
# Illustrative internal ticket schema.
issue:
  issue_type: "SECURITY_REMEDIATION"
  canonical_finding_id: "SEC-ORDERS-042"
  source_observations:
    - "CODEQL-RUN-041-RESULT-7"
    - "SEMGREP-RUN-041-RESULT-2"
  title: "Review and fix unparameterized SQL query"
  asset: "orders-service"
  source_commit: "abc1234"
  location_ref: "src/main/java/example/OrderQuery.java"
  severity: "HIGH_BY_APPROVED_POLICY"
  technical_verdict: "CONFIRMED"
  owner_team: "orders-team"
  status: "IN_REMEDIATION"
  safe_evidence_ref: "restricted-evidence-042"
  fix_commit: null
  retest_state: "NOT_YET_RUN"
  expiry: null
~~~

Never put raw HTTP bodies, bearer tokens, private source fragments, or PII in titles/descriptions. Use a **`restricted evidence ref`** rather than attaching sensitive data to a widely visible tracker.

### 10.4. Jira/GitHub/GitLab/DefectDojo: different jobs

| System type | Best suited for | What to test |
| --- | --- | --- |
| **GitHub Issues** | Remediation tasks tied to repo, PR, owners | API permissions, cross-repo sync, reopen, labels |
| **GitLab Issues** | Issue/MR/CI workflows in GitLab | Group/project scopes, API tokens, status mapping |
| **Jira** | Cross-team workflows, priorities, SLAs, approvals | Custom fields, transitions, rate limits, permissions |
| **AppSec finding manager (e.g., DefectDojo)** | Finding ingestion/triage/dedup, engagements, correlation | Parser support, dedup semantics, tracker integration |
| **SIEM/monitoring** | Runtime alerts and operational incidents | Do not treat alerts alone as full remediation tickets |

**No single product fits every requirement.** Jira manages tasks without natively knowing scanner coverage; an AppSec manager ingests findings without replacing approval policies or PR workflows. Define the **source of truth** per field: raw findings, technical verdict, assignment, release exception, and remediation status.

### 10.5. A proper issue workflow

~~~mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> TRIAGE
    TRIAGE --> CONFIRMED
    TRIAGE --> FALSE_POSITIVE
    TRIAGE --> NEEDS_INFORMATION
    CONFIRMED --> IN_REMEDIATION
    CONFIRMED --> ACCEPTED_RISK
    IN_REMEDIATION --> FIX_PENDING_VERIFY
    FIX_PENDING_VERIFY --> FIXED_VERIFIED
    FIX_PENDING_VERIFY --> IN_REMEDIATION
    ACCEPTED_RISK --> REASSESSMENT
    REASSESSMENT --> IN_REMEDIATION
    REASSESSMENT --> ACCEPTED_RISK
    FALSE_POSITIVE --> REOPENED
    FIXED_VERIFIED --> REOPENED
    REOPENED --> TRIAGE
~~~

This is a **conceptual state machine**, not a default Jira/DefectDojo workflow. States like `FALSE_POSITIVE`, `ACCEPTED_RISK`, and `FIXED_VERIFIED` **must never collapse into an unexplained “Closed.”**

### 10.6. Every event must have an authoritative trigger

| Event | Who/what may trigger | Preconditions |
| --- | --- | --- |
| Create candidate | Scanner adapter after validation | Valid report, finding identity |
| Confirm FP | Authorized reviewer | Evidence of guard/rule/context |
| Confirm TP | Reviewer or strong automated evidence policy | Clear scope and evidence |
| Assign owner | Ownership mapper/team reviewer | Consistent asset mapping |
| Mark fixed in code | PR merge/build record | Not yet equivalent to deployed fix |
| Mark fixed verified | Verification job + reviewer if required | Right artifact, regression pass |
| Accept risk | Authorized risk owner | Scope, controls, expiry, and approval |
| Reopen | Regression/new evidence/policy expiry | Reason and audit trail |
| Close scanner failure | Pipeline owner | Scanner restored and coverage retested |

**Never let a bot with a broad tracker token** create risk acceptances, approve exceptions, or close findings simply because they vanished in a failed scan. Those transitions require governed review.

## 11. Syncing findings and tickets: idempotency, ownership, reconciliation

### 11.1. “Controlled upsert” rule, not “create on every run”

A sound sync worker typically executes:

~~~text
Read current validated scanner observations
→ map to canonical finding identity
→ locate existing canonical case and linked issue
→ check source/run/provenance and reviewer decisions
→ create only when no valid match exists
→ update existing issue with new evidence + lastSeen
→ do not overwrite manually approved verdict/exception
→ reconcile disappeared findings only after valid full scan
→ publish audit event, not just mutate issue silently
~~~

If a report suddenly goes empty because the scanner failed to load rules, **never bulk-close tickets**. `NOT_SEEN` is meaningful only after **a valid scan with full coverage, matching rule/query scope, and the exact target artifact** has been verified.

### 11.2. Distinguish `firstSeen`, `lastSeen`, and `fixedAt`

| Field | Meaning | Updated when |
| --- | --- | --- |
| `firstSeen` | First matching observation | Truly new finding |
| `lastSeen` | Most recent valid scan still observing it | Scanner detects it again in scope |
| `lastEvaluated` | Most recent time relevant scope was evaluated | Valid scan, even with zero alerts |
| `fixedInCommit` | Commit containing code fix | Confirmed by PR/test review |
| `fixedVerifiedAt` | Fix verified on exact artifact/runtime | Valid regression/DAST check |
| `lastDecisionAt` | Triage/risk disposition changed | Reviewer or risk owner acts |
| `reopenedAt` | Bug reappeared after verified fix | New evidence with clear scope |

Never treat an old `lastSeen` as proof of a fix if the current scan **did not cover** that location. A tool update removing a rule can also make a finding “disappear.”

### 11.3. Idempotency keys are essential for sync retries

An issue-creation API call can time out **after the server already created the ticket**. Retrying without idempotency/reconciliation creates duplicates.

Suggested pattern:

~~~text
idempotency key =
  canonicalFindingId + trackerProject + intendedOperation

on retry:
  query/link existing issue by canonicalFindingId
  if exists and valid -> update/reconcile
  else -> create once using supported idempotency mechanism
~~~

Some trackers lack native idempotency keys. In that case, the adapter needs a **state store, unique external references, or search-before-create + concurrency controls**—never claim search-before-create alone is race-condition proof.

### 11.4. Designate one source of truth per state type

| Data | Recommended source of truth | Why |
| --- | --- | --- |
| Raw alert/evidence | Immutable scanner artifact | Never rewrite history |
| Execution/coverage | CI run manifest + diagnostics | Reflects what actually ran |
| Technical verdict TP/FP | Approved triage workflow | Requires reviewer/evidence |
| Risk acceptance | Authorized risk register | Requires scope, approver, expiry |
| Remediation task | Jira/GitHub/GitLab tracker | Tracks assignee and schedule |
| Fix verification | CI tests/reviewed runtime evidence | Ticket closure alone is insufficient |
| Release decision | Security policy aggregator | Combines all dimensions |

If a tracker lets any developer edit a `risk accepted` field without approval, do not treat that tracker field as governance evidence. Link to a **risk register** enforcing proper permissions and approvals.

### 11.5. Preventing bidirectional sync loops

Suppose Bot A syncs Jira to the AppSec platform and Bot B syncs back. Bot A updates a label; Bot B sees “changed” and posts a comment; triggering an update loop.

Countermeasures:

1. Define **field ownership**: scanner evidence is one-way, assignment is governed two-way, risk approval belongs solely to the authoritative register.
2. Use **event IDs/correlation IDs** and idempotency.
3. Ignore echo events emitted by the adapter itself when state has not changed.
4. Use **optimistic versioning/concurrency tokens** when supported by the API.
5. Enforce rate limits, backoff, dead-letter queues, and scheduled reconciliation.
6. On unresolvable conflicts, record **`SYNC_CONFLICT`** and require review—never silently overwrite verdicts.

### 11.6. Proper reopening and avoiding false closures

| Situation | Appropriate sync behavior |
| --- | --- |
| Finding persists on new commit, fix unverified | Keep open and attach new evidence |
| Fix verified at commit B, scan C finds same flaw | Reopen if root cause/scope matches with evidence |
| Finding vanishes because report errored | Keep prior state, open scanner incident |
| Rule removed from ruleset | Coverage/rule change; do not auto-mark fixed |
| DAST misses endpoint due to broken login | Do not close BOLA issue |
| Reviewed duplicate | Link to canonical case without dropping affected routes |
| Risk acceptance expired | Reassess; never auto-renew |
| Earlier FP verdict invalidated by policy change | Reopen triage |

A tracker API offering only a simple “close” button cannot capture these conditions. **Support for custom fields, controlled transitions, and audited automation** is a key integration criterion.

### 11.7. Owner assignment cannot rely solely on folders

A CodeQL finding in `shared-auth-lib` may belong to the platform team while impacting multiple services. A ZAP finding on `/api/orders` may go to the API team, while a missing HTTP header actually comes from ingress/CDN owned by platform.

Owner mapping should draw on:

- `CODEOWNERS`/service catalogs and deployment ownership.
- Detector category and root cause (application/edge/IaC).
- Business risk owner for exceptions.
- Priority/SLA and on-call escalation where needed.

Evaluate the connector: when ownership is indeterminate, does it route to an **unassigned triage queue** and notify the right people, or assign randomly to a team?

### 11.8. A complete tracker synchronization ledger

~~~yaml
# Example adapter ledger, not native Jira/GitHub API.
finding_sync:
  canonical_finding_id: "SEC-ORDERS-042"
  tracker:
    provider: "jira-example"
    project: "APPSEC"
    issue_key: "APPSEC-1042"
  source:
    tool: "CodeQL"
    first_assessment: "SAST-040"
    latest_valid_assessment: "SAST-042"
    rule_id: "example.sql.query"
  lifecycle:
    technical_verdict: "CONFIRMED"
    remediation_state: "IN_PROGRESS"
    risk_disposition: "REMEDIATE"
    fixed_verified: false
  synchronization:
    correlation_id: "sync-fixture-042"
    last_successful_sync: "2026-12-07T10:00:00Z"
    last_attempt_status: "SUCCEEDED"
    idempotency_key_ref: "restricted-sync-key-042"
    owner: "integration-platform-team"
~~~

Never store raw secrets in the ledger. Keep **provider issue ID** and **canonical finding ID** decoupled so migrating from Jira to GitHub Issues preserves security case identity.

## 12. Explainable tool-selection scoring workflow

### 12.1. Filter by MUST criteria before scoring

A candidate with a great UX that **fails to protect source code or secrets per legal/internal policy** must be rejected or reconsidered only with an approved mitigation design. Likewise, if a scanner cannot provide outputs or APIs sufficient for **security verdict/coverage validation** and no reliable adapter can be built, UX points cannot compensate.

~~~mermaid
flowchart TD
    A["Define workloads + required scope"] --> B["MUST: detection, permissions, data policy, execution validity"]
    B --> C{"Meets MUST or viable adapter?"}
    C -->|No| D["Reject / record blocker"]
    C -->|Yes| E["PoC with positive, negative, failure fixtures"]
    E --> F["Collect CI/API/SARIF/tracker evidence"]
    F --> G["Score per use-case weights"]
    G --> H["Cost, risk, maintainability & unknowns"]
    H --> I["Recommendation with assumptions and exit plan"]
~~~

**An untested tool must never receive a 5** based on marketing. Mark criteria lacking evidence **`UNKNOWN`** rather than counting them as passed.

### 12.2. Sample weighted matrix

A team building secure CI/CD for Java/Spring + SPA might choose:

| Criterion | Illustrative weight | Minimum evidence |
| --- | ---: | --- |
| Detection fit for use case | 20% | TP/FP fixtures, rule coverage, and runtime cases |
| CI/CD reliability & gates | 20% | Success/failure/cancel/timeout tests |
| API/automation | 15% | Auth, trigger/poll/export, pagination/retry |
| SARIF/report fidelity | 15% | Schema, location, evidence, run provenance |
| Tracker workflow | 10% | Create/dedup/reopen, approval boundaries |
| Security/privacy/governance | 10% | RBAC, secrets, data handling, audit |
| Performance/cost/operability | 10% | Benchmarks and maintenance effort |
| **Total** | **100%** | |

**Weights must reflect your team's requirements**, not generic defaults. For data-constrained services, security/privacy may be both a **MUST and heavily weighted**. For complex DAST, authenticated coverage may be a more critical MUST than SARIF.

### 12.3. Scoring formula

Rate each criterion from **1 to 5**:

| Score | Definition |
| --- | --- |
| 1 | Does not meet / PoC clearly failed |
| 2 | Partially meets, requires costly workarounds |
| 3 | Meets core requirements with managed limitations |
| 4 | Meets well, backed by direct evidence |
| 5 | Meets very well, verified across failure paths and operations |

\[
\text{Weighted score}
= \sum_{i=1}^{n}\left(\frac{w_i}{100}\times s_i\right),
\quad \sum_i w_i=100,\quad 1\leq s_i\leq5.
\]

Maximum score is **5**. A candidate with `UNKNOWN` on a key criterion must not assume `3`; publish a **score range** or require follow-up PoC testing.

### 12.4. Scoring example for **two SAST solutions**, never SAST vs. DAST

Candidates **X** and **Y** are hypothetical integrated solutions tested on the same **Java SAST fixtures and CI runners**, not real Semgrep/CodeQL scores:

| Criterion | Weight | X (1–5) | Y (1–5) |
| --- | ---: | ---: | ---: |
| Detection fit | 20 | 4 | 5 |
| CI/CD reliability | 20 | 5 | 3 |
| API/automation | 15 | 4 | 3 |
| SARIF/report fidelity | 15 | 4 | 5 |
| Tracker workflow | 10 | 3 | 4 |
| Security/governance | 10 | 4 | 4 |
| Operability/cost | 10 | 4 | 3 |
| **Weighted total** | **100** | **4.10/5** | **3.90/5** |

Check X:

\[
0.20(4)+0.20(5)+0.15(4)+0.15(4)
+0.10(3)+0.10(4)+0.10(4)=4.10.
\]

Check Y:

\[
0.20(5)+0.20(3)+0.15(3)+0.15(5)
+0.10(4)+0.10(4)+0.10(3)=3.90.
\]

**Right conclusion:** if both pass MUSTs with comparable evidence, X leads under these sample weights **due to higher CI reliability**, even though Y scored higher on detection fit. Changing weights per application priorities can flip the winner. This is an **illustrative exercise**, not a claim about any real product ranking.

### 12.5. Do not lump Semgrep, CodeQL, and ZAP into one absolute score

Semgrep/CodeQL handle **SAST**, while ZAP handles **DAST**. A 1–5 matrix compares **options within the same job**, rather than adding scores across non-substitutable tools. Evaluate:

1. **SAST capability/coverage:** do you need one, both, or an alternative?
2. **DAST capability/coverage:** which authenticated use cases does ZAP satisfy?
3. **Integration architecture:** do all scanners feed a coherent pipeline/tracker/quality gate?
4. **Portfolio cost:** combined runtime, API, storage, triage, and maintenance.

A portfolio may beat any single high-scoring tool because it covers **distinct vulnerability layers**.

### 12.6. Sensitivity analysis: does the score hold under weight shifts?

After scoring, test:

- Raising detection weight from 20% to 30%; which criterion decreases?
- Raising integration reliability when self-hosted runners suffer intermittent networks.
- Promoting data governance to a hard MUST if regulatory limits arise.
- Assuming an enterprise API feature requires a higher license tier, increasing cost.
- If the SARIF consumer rejects a DAST projection, is an alternative adapter ready?

If small adjustments flip rankings sharply, **discuss the trade-offs** rather than claiming false certainty.

### 12.7. Total cost of ownership (TCO)

An estimation formula:

\[
\text{TCO}_{12m}
= \text{license}
+ \text{compute/storage}
+ \text{integration engineering}
+ \text{triage labor}
+ \text{maintenance/upgrades}
+ \text{support/incident cost}.
\]

This is an approximate accounting framework excluding indirect costs like developer wait time or compliance overhead. State **assumptions for scan counts, repo counts, cloud egress, ruleset update frequency, FP triage hours, and adapter maintenance time**.

### 12.8. When to choose a “native connector” vs. building an adapter?

| Native connector | Custom adapter |
| --- | --- |
| Fast setup, minimal custom code | Full control over schema, routing, and workflow |
| Tied to vendor features/tier/roadmap | Requires maintaining parsers/API sync |
| Fits basic issues, may lack custom fields | Preserves business context better |
| Version upgrades may shift semantics | Compatibility tests possible, carries tech debt |
| Vendor support can assist ops | Team owns on-call support |

Pick **native** when tested scenarios (create/dedup/reopen/gate/approval) genuinely work; build an **adapter** when custom fields/workflows differ and maintainers exist. Both require security review for sensitive data.

## 13. 10-step PoC to prove integration capability

### Step 1 — Confirm PoC objectives

Define:

~~~yaml
poc_goal:
  module: "DEVSECOPS_SAST_DAST"
  chapter: "Tool Selection"
  code_stack: "Java/Spring Boot + TypeScript SPA"
  ci: "approved CI runner"
  sast_candidates: ["Semgrep", "CodeQL"]
  dast_candidate: "ZAP"
  report_consumers: ["code-scanning UI", "AppSec normalizer"]
  issue_tracker: "approved sandbox project"
  target: "synthetic repository + authorized staging"
  out_of_scope: ["production active scanning", "real customer data"]
~~~

This is a **synthetic test manifest**, not a runnable config file. Gather real team constraints: you cannot evaluate integration without knowing CI, tracker, data boundaries, and **prohibited actions**.

### Step 2 — Prepare fixtures with ground truth

SAST:

- Java **SQL concatenation** violating policy alongside a safe **parameterized query** variant.
- A **BOLA path missing object guard** alongside a valid **authorization service** path.
- An unsupported parser file or intentionally excluded module to test coverage tracking.
- An intentionally broken rule config, run in a separate PoC test.

DAST (authorized test staging only):

- An HTML page authorized for passive header scanning.
- A protected API with A/B user fixtures; positive A→A, B→B and negative B→A.
- A route returning 401/login page when the token expires.
- A missing-CSRF-token test verifying `AUTH_SETUP_FAILED`.
- A side-effecting API operation **on synthetic data only** with rollback.

Define **ground truth** before inspecting tool outputs so labels are not biased by observed alerts. Separate rule-engine tests from business-security checks.

### Step 3 — Pin and record versions

A manifest:

~~~yaml
tool_manifest:
  semgrep:
    version: "<pin-after-evaluation>"
    ruleset_ref: "security-rules@R7"
  codeql:
    cli_version: "<pin-after-evaluation>"
    query_suite_ref: "security-suite@Q12"
  zap:
    image_digest: "<pin-and-verify>"
    addons_ref: "<reviewed-addons>"
  adapter:
    schema_version: "finding-normalizer-1"
  cicd:
    runner_image_ref: "<immutable-ref>"
  source_commit: "fixture-abc1234"
~~~

Never mark placeholder versions as “tested.” Placeholders mean **unverified**. For SaaS vendors where the entire service cannot be pinned, record **API version, product build/release, rule pack timestamp, and PoC date**.

### Step 4 — Execute happy-path checks

| ID | Check | Expected outcome |
| --- | --- | --- |
| POC-S-01 | Semgrep positive SQL fixture | Alert bound to rule/path with valid evidence |
| POC-S-02 | Semgrep negative prepared query | No false alert per rule expectation, or logged as FP |
| POC-C-01 | CodeQL database across Java modules | Full extraction, accurate query report |
| POC-C-02 | CodeQL SARIF upload | Consumer displays exact rule/file/line |
| POC-D-01 | ZAP baseline public | Response/risk/confidence within scope |
| POC-D-02 | ZAP authenticated A→A/B→B | Handler reached, right session |
| POC-D-03 | B→A authorization fixture | Policy-based verdict, not HTTP code alone |
| POC-I-01 | Normalizer ingestion | Canonical findings retain original fields |
| POC-I-02 | Ticket creation | Created in right project with owner and link |
| POC-I-03 | CI gate | Enforces both assessment validity and security policy |

Every evaluation test case requires **actual observed output, reference, and reviewer**. If a command ran yet output lacked comparison data, status is **`UNKNOWN`/`FAIL`**, never PASS.

### Step 5 — Inject controlled execution failures

This is the most critical step for evaluating integration quality:

| Injected failure | Expected from integrated system |
| --- | --- |
| Semgrep rules path missing | `RULESET_LOAD_FAILED`, never zero findings |
| Semgrep ignores an entire expected module | `COVERAGE_PARTIAL` |
| CodeQL database creation fails | `EXTRACTION_FAILED`, never a clean report |
| CodeQL report malformed | `REPORT_INVALID` |
| ZAP token expired | `AUTH_BASELINE_FAILED` |
| ZAP staging target returns 502 | `TARGET_UNAVAILABLE` |
| ZAP WAF/rate limit blocks before handler | `TEST_NOT_EVALUATED` for that handler |
| API returns 429 | Backoff, bounded retry, no silent page loss |
| Tracker token returns 403 | `ISSUE_SYNC_FAILED`, findings preserved |
| SARIF upload returns 403 | `INGESTION_FAILED`, local report still valid |
| Runner cancelled | `SCAN_CANCELLED`/missing artifacts recognized |
| Artifact from wrong commit | `PROVENANCE_MISMATCH` |
| Expired risk acceptance | Never auto-allows/renews |

Never inject failures by breaking production or causing a DoS. Use **test configs, mock endpoints, and fake credentials in a sandbox and test runner**.

### Step 6 — Test SARIF/report mapping

Pass a finding through:

~~~text
CodeQL raw SARIF
→ validate SARIF schema
→ normalize code location, severity/rule, fingerprint
→ create canonical finding
→ upload to code scanning UI
→ create issue with correct source link
→ confirm issue shows correct commit/path/line and owner
~~~

Similarly for ZAP:

~~~text
ZAP native JSON
→ check auth baseline + handler
→ retain URL/method/parameter/risk/confidence
→ redact request/response
→ normalize location.kind=http
→ create issue with restricted evidence link
→ confirm no fake source line is invented
~~~

**PASS means more than just parseable JSON/SARIF.** The reviewer must open the finding inside the consumer UI and confirm **exact location and evidence**.

### Step 7 — Test deduplication and lifecycle

1. Scan the same flawed fixture twice: **must not create two tickets**.
2. Insert a comment above the flawed line: the finding should **re-link cleanly**.
3. Fix the flawed code: finding moves to **`FIX_PENDING_VERIFY`** then **`FIXED_VERIFIED`** with evidence.
4. Reintroduce the flaw: must **reopen or spawn a new finding per root-cause policy**.
5. Disable scanner / drop report: **ticket must not auto-close**.
6. Verified FP with evidence: mark **`FALSE_POSITIVE`** in tracker/triage with audit trail.
7. Risk accepted: requires **risk owner + scope + expiry**, without altering technical verdict.
8. Simulate tracker API timeout after ticket creation: retry **must not duplicate**.

If a connector can only create tickets and cannot update/reopen, factor in **adapter build cost** or mark FAIL against bidirectional workflow requirements.

### Step 8 — Measure performance, cost, and operability

Record median/p95 cold start, scan duration, memory/disk, API call counts, report size, ticket sync latency, and FP triage effort. Use **the same workload, runner, and concurrency** when comparing peers—never compare CodeQL whole-repo time against Semgrep diff-only and declare one “faster.”

For DAST, hold **authorized scope, request budget, auth fixtures, and target build** constant. Never crank scan rates beyond ROE just to beat a benchmark.

### Step 9 — Security/privacy and integration resilience review

Assess:

- Secrets/tokens on runners and in logs.
- Source/evidence egress and retention.
- Tracker/consumer RBAC and API scopes.
- Third-party actions/plugins and trusted provenance.
- Webhook signatures, rate-limit/retry budgets.
- Malformed or malicious scanner messages entering issue descriptions.
- Fail-closed decisions and release-waiver separation.
- Recovery from API downtime.

Never use a “technical feature” PoC to skip **legal, data residency, or contractual reviews** when required by the organization.

### Step 10 — Decide with explicit conditions

Final report template:

~~~text
Use case:
Candidate version/plan/mode:
MUST criteria: PASS/FAIL/UNKNOWN with evidence
Weighted score: number only for tested criteria
Detection fixtures: TP/FP/FN limitations
CI validity tests: tested/failed/unknown
API scope and permissions:
SARIF/report mapping fidelity:
Tracker lifecycle and dedup:
Performance/TCO estimate:
Security/privacy blockers:
Integration owner and migration plan:
Decision: SELECT / CONDITIONAL / REJECT / MORE_POC_NEEDED
Assumptions and review date:
~~~

A **`CONDITIONAL`** decision makes sense when the scanner performs well yet API uploads or fingerprint reconciliation require an adapter—provided an **owner, cost, and acceptance criteria** are assigned. Never award `SELECT` based on a single-finding demo.

## 14. API adapter and normalizer: controlled implementation pattern

### 14.1. The adapter layer does more than rename fields

A proper adapter enforces **three invariants**:

1. **Result integrity:** the report matches expected format/version and is intact.
2. **Assessment validity:** execution and coverage support conclusions, and target/provenance match.
3. **Semantic fidelity:** finding type, location, severity, evidence, and identity are undistorted.

A converter doing `JSON.alerts[] → SARIF.results[]` while ignoring `scan_failed` and `auth_baseline` produces a **false sense of security**.

### 14.2. Sample normalized assessment

~~~json
{
  "assessmentId": "assessment-fixture-042",
  "tool": {
    "name": "ZAP",
    "version": "pinned",
    "mode": "authorized-staging-DAST"
  },
  "target": {
    "service": "orders-service",
    "deploymentRevision": "staging-R8",
    "imageDigestRef": "sha256:<verified-digest>"
  },
  "execution": {
    "status": "COMPLETED",
    "rawReportValid": true
  },
  "coverage": {
    "status": "PARTIAL",
    "plannedCases": 20,
    "evaluatedCases": 16,
    "authBaseline": "PASS",
    "missingCases": 4
  },
  "detection": {
    "status": "FINDINGS",
    "rawAlerts": 2,
    "findingsRef": "restricted/zap-042.json"
  },
  "triage": {
    "confirmed": 1,
    "needsInvestigation": 1
  },
  "gate": {
    "decision": "REVIEW_REQUIRED",
    "reasons": [
      "one confirmed finding",
      "four authorized cases not evaluated"
    ]
  }
}
~~~

This synthetic example intentionally mixes **`execution COMPLETED` + `coverage PARTIAL` + real findings** to prevent “single overall status” thinking. This schema is not native ZAP output.

### 14.3. Pseudocode distinguishing malformed/missing reports

~~~python
# Illustrates an internal adapter only; does not parse real vendor JSON.
import json
from pathlib import Path

def read_normalized_report(path):
    report_file = Path(path)
    if not report_file.is_file() or report_file.stat().st_size == 0:
        return {"execution": "REPORT_MISSING", "detection": "NOT_EVALUATED"}

    try:
        report = json.loads(report_file.read_text(encoding="utf-8"))
    except (ValueError, UnicodeError):
        return {"execution": "REPORT_INVALID", "detection": "NOT_EVALUATED"}

    required = ("assessmentId", "execution", "coverage", "detection")
    if not all(field in report for field in required):
        return {"execution": "SCHEMA_MISMATCH", "detection": "NOT_EVALUATED"}

    if report["execution"].get("status") != "COMPLETED":
        return {"execution": "NOT_COMPLETED", "detection": "NOT_EVALUATED"}

    if report["coverage"].get("status") != "COMPLETE":
        return {
            "execution": "COMPLETED",
            "coverage": "PARTIAL",
            "detection": "NOT_ASSURED_FOR_PLANNED_SCOPE"
        }

    return {"execution": "COMPLETED", "validatedReport": report}
~~~

This function expresses only **initial fail-safe logic**. Production systems must also validate **JSON Schema, provenance/commit, integrity hashes, expected tool versions, rule packs, report size limits, pages/instances, auth baselines**, and valid findings within **partial scope**. Never use abbreviated snippets as production gates.

### 14.4. Mapping data from scanner to issue tracker

| Scanner data | Normalized | Tracker presentation | Limits |
| --- | --- | --- | --- |
| Rule/plugin ID | `source.ruleId` | Custom field/label | Preserve tool namespace |
| Source path/line | `location.source` | Link to commit/file | Unsuitable for URL-only DAST |
| HTTP route/method | `location.http` | Route + method field | Never record raw secrets |
| Severity/risk | `signal.originalSeverity` | Priority per policy | Does not imply TP |
| Confidence | `signal.confidence` | Triage aid | Does not replace evidence |
| SARIF fingerprint | `identity.vendorFingerprint` | External case reference | May be absent/version-dependent |
| Source/sink trace | `evidenceRef` | Restricted link | Never expose entire source |
| Scan ID/build | `assessmentRef` | Provenance link | Do not rely solely on branch name |
| Triage verdict | `technicalVerdict` | Reviewer field | Clear source of truth |
| Risk acceptance | `riskExceptionRef` | Approved exception link | Never auto-approved by bot |
| Retest result | `verificationRef` | Fix-verified workflow | Verify exact artifact |

When a tracker lacks custom fields, use a **structured section** in the description or external record references, verifying **searchability, permissions, update safety, and migration paths**.

### 14.5. Integrating APIs without leaking sensitive evidence

Never send payloads like:

~~~json
{
  "description": "Found token: eyJ...<REAL_TOKEN>...; full response body..."
}
~~~

Instead send:

~~~json
{
  "title": "Potential authorization issue in orders endpoint",
  "description": "See restricted evidence SEC-042; no credential included.",
  "externalFindingRef": "SEC-ORDERS-042",
  "evidenceRef": "restricted://security/SEC-042"
}
~~~

`restricted://` is a **placeholder URI**, not a real protocol path. In production, use an evidence store enforcing **ACLs, TTLs, redaction, and audit trails**; never embed bearer tokens in public issues.

### 14.6. Do not turn integration errors into application findings

A 403 on SARIF upload is a **permission/ingestion failure**. A 429 from the Jira API is a **sync backlog**. A failed CodeQL database creation is **SAST execution/coverage**. Route each error to operational tickets/metrics and the proper owner—never generate a “Critical application failure” vulnerability from an external API HTTP status.

## 15. Security, governance, and long-term selection criteria

### 15.1. Security review of the integration must match the scanner

A security integration can gain access to confidential source code, dependency credentials, and application responses. Selection must examine:

- Does the scanner run on a **local/self-hosted runner** or send data to SaaS?
- Which data is uploaded: full source, snippets, paths, fingerprints, HTTP bodies, cookies?
- Data residency, encryption at rest/in transit, retention/deletion, and auditing.
- Who can view reports, evidence, source snippets, and credentials?
- Do API tokens enforce minimum scopes, expiry, rotation, and revocation?
- Are SSO/SCIM/RBAC and separation of duties supported appropriately?
- Are marketplace actions/plugins/rulesets pinned and provenance-reviewed?
- If the vendor suffers an outage or changes APIs, can findings be exported and migrated?

A product with abundant connectors that fails **data governance MUSTs** is a poor choice despite rapid setup.

### 15.2. Role separation in the pipeline

| Role | Needed permissions | Must not have |
| --- | --- | --- |
| Scanner executor | Read source/test target, publish run artifact | Approve risk acceptance |
| Artifact normalizer | Read raw report and run metadata | Modify scanner raw evidence |
| Issue sync bot | Create/update within scoped tracker project | Approve deployments/modify risk register |
| AppSec reviewer | Verify TP/FP, severity, evidence | Alter original scan results |
| Risk owner | Approve scoped risk exceptions | Rewrite technical verdict to FP |
| CI release gate | Read signed/validated decisions | Create new exceptions itself |
| Integration maintainer | Update adapters/rulesets via review | Use unreviewed production secrets |

Test **least privilege**: if a sync bot only needs to update issues in one project, does its token hold org-wide admin rights? If so, reduce scope or record a blocker if impossible.

### 15.3. Keeping sensitive data out of SARIF/issue descriptions

Scanner inputs can include:

- Hard-coded secrets/tokens in code.
- HTTP `Authorization` headers and session cookies from ZAP.
- Customer data inside response evidence.
- Proprietary source snippets.
- User-controlled payloads/HTML inside messages.

Before uploading or commenting on issues:

1. **Redact secrets/PII** by data class, not simplistic regexes alone.
2. Separate **restricted evidence references** from broadly readable summaries.
3. Escape Markdown/HTML when rendering messages; treat scanner strings as untrusted.
4. Cap file sizes and avoid uploading unnecessary artifacts.
5. Verify retention, purge/deletion, and access controls after ticket closure.
6. Never copy HTTP bodies containing real data to “prove” a vulnerability.

A finding about a leaked secret **must never re-trigger as a new secret leak because the integration bot pasted the token into Jira**.

### 15.4. Threat model for webhooks and API callbacks

A spoofed `scan.completed` webhook could trick CI into ingesting a forged report or closing findings. Requirements:

- Verify sender/signature or trusted transport identity.
- Enforce event IDs, replay windows, and idempotency.
- Match `scan ID + target/version` against the CI-created manifest.
- **Never trust status from the webhook alone**; fetch and validate the report.
- Never allow webhooks from PR code to modify security policy.
- Log/audit callback failures and malformed payloads.

No single webhook authentication scheme fits every provider; test the mechanism **actually supported in your target version/plan**.

### 15.5. Auditability and traceability are business requirements

A reviewer must be able to trace backwards:

~~~text
Ticket APPSEC-1042
  canonical finding SEC-ORDERS-042
    raw CodeQL result SAST-041-7
    ruleset Q12
    source commit abc1234
    file/sink path
    reviewer confirmed
    PR fixing change
    build and deployment digest
    verified regression run
    decision history and owner
~~~

All data need not live in one system, but **links and access controls must work end-to-end**. For release audits, prove **why a build was permitted to ship** despite findings or scanner gaps.

### 15.6. Policy exceptions must have lifecycles

| Exception type | Required record | Forbidden |
| --- | --- | --- |
| **FP suppression** | Finding scope, rule, evidence, reviewer, review trigger | Hiding real flaws |
| **Risk acceptance** | Confirmed risk, owner approval, controls, expiry | Turning TP into FP |
| **Scanner outage waiver** | Reason unscanned, scope, approver, expiry, recovery plan | Recording `NO_FINDINGS` |
| **Coverage exclusion** | Asset/exclusion rationale, owner, compensating checks | Counting excluded assets as evaluated |

If a tool cannot store exceptions without overwriting technical verdicts, add an **external risk register** or explicit adapter mapping.

### 15.7. Version drift and exit strategy

Selection does not end after the PoC. Periodically verify:

- When upgrading scanner versions, do output schemas/exit semantics change?
- Do query/ruleset updates shift finding rates?
- Are APIs deprecated or required scopes changed?
- Are native connectors/marketplace actions still maintained?
- Does migration data export preserve IDs, owners, evidence, and history?
- If swapping scanners, do canonical finding IDs remain usable?
- Can reports be **rebuilt from raw artifacts** independently of the vendor dashboard?

A system built around **raw artifacts, normalized schemas, and stable references** migrates far more cleanly than one locked into unexportable dashboard screenshots.

## 16. Metrics for evaluating integration post-deployment

### 16.1. Operational health

| Metric | Unit | Why needed |
| --- | --- | --- |
| Scan execution success | Completed runs / required scheduled runs | Is the tool operating reliably? |
| Valid coverage rate | Required scope completed / planned scope | Are intended targets actually checked? |
| Report ingestion success | Valid reports ingested / valid reports emitted | Are parsers/APIs dropping results? |
| Tracker sync lag | Time from run → ticket update | Feedback speed to owners |
| Duplicate creation rate | New duplicate tickets / audited create attempts | Fingerprint/idempotency quality |
| Retry amplification | API calls per successful assessment | Resilience vs. quota/DoS risk |
| P95 scan duration | Minutes | Developer CI feedback |
| Tool outage MTTR | Scanner recovery time | Operational debt |
| Evidence retention compliance | Policy-compliant / evaluated artifacts | Security and audit |

**Execution success rate is not the application security rate.** A tool with 100% uptime can still miss BOLA if authorized roles/fixtures are absent.

### 16.2. Detection/triage health

| Metric | Accurate interpretation |
| --- | --- |
| TP, FP, needs investigation | Only across alerts backed by triage evidence |
| Precision on labeled fixtures | `TP / (TP+FP)`, stating sample size and rule version |
| Recall on labeled fixtures | `TP / (TP+FN)`, never extrapolated to entire system |
| Time to triage | Alert age prior to technical decision |
| Time to fix verified | From confirmed to retest on exact artifact |
| Risk exception age | Accepted risks nearing/past expiry |
| Coverage gap age | Duration un-scanned areas remain open |

For example, if a period yields 120 alerts—50 TP, 40 FP, and 30 untriaged—only report **40/(50+40) ≈ 44.4% FP among the 90 classified alerts**, never calling it “a 33.3% false positive rate across all engines” while 30 remain unverified and ground truth for misses is unknown.

### 16.3. Integration impact metrics

Measure:

- How long from a new finding until the owner receives a ticket?
- How many tickets carry exact commit, location, and evidence?
- How many tickets auto-closed due to scan scope loss? **Target must be 0.**
- How many accepted risks lack owners/expiry? Address per policy.
- How many PRs contain fixes whose findings have not been retested on the build/deployment?
- How many runner failures occurred before scanning even began?
- How many alerts appeared due to rule/version changes rather than code regressions?

Never drive down issue counts by **bulk-suppressing findings**. “Fewer tickets” does not prove good integration if findings are dropped or lost.

### 16.4. Coverage cannot sum mismatched units

Suppose:

| Scanner/assessment | Planned units | Valid units | Rate |
| --- | ---: | ---: | ---: |
| Semgrep | 5 source modules | 5 | 100% |
| CodeQL | 5 Java modules | 4 | 80% |
| ZAP | 20 authorized testcases | 14 | 70% |
| Image scanner | 3 deployed digests | 2 | 66.7% |

Never sum 5+5+20+3 into a single denominator to claim “80% scanner coverage,” because modules, testcases, and digests are **incompatible units**. Report coverage per layer alongside **critical missing cases**; one out-of-scope payment endpoint may outweigh dozens of scanned public pages.

### 16.5. A proper summary report

~~~yaml
security_assurance_summary:
  source_commit: "abc1234"
  deployment: "authorized-staging-R8"
  sast:
    semgrep: "COMPLETE_WITH_TWO_ALERTS"
    codeql: "PARTIAL_ONE_MODULE_NOT_EXTRACTED"
  dast:
    zap: "PARTIAL_14_OF_20_VALID_CASES"
  findings:
    confirmed_open: 1
    false_positives_reviewed: 1
    needs_investigation: 0
  operational:
    issue_sync: "COMPLETED"
    sarif_upload: "COMPLETED"
  release:
    decision: "BLOCK_OR_REVIEW_BY_APPROVED_POLICY"
    reasons:
      - "one confirmed vulnerability"
      - "CodeQL and DAST coverage gaps"
~~~

This illustrative report captures **security results, coverage, and integration status** simultaneously without masking gaps when parts of the pipeline succeed.

## 17. Case study: selecting tools for a Java/Spring team integrating with Jira

### 17.1. Hypothetical context

A `commerce-platform` team maintains 12 Java/Spring modules, a TypeScript SPA, and OAuth/OIDC REST APIs. They use GitHub Actions for PRs, Kubernetes staging for DAST, a code scanning UI for SAST, and Jira for remediation tracking. Policy mandates protecting source/PII confidentiality, binding findings to exact builds, and **never turning scanner failures into zero findings**.

The team evaluates **SAST Semgrep/CodeQL** for source and **DAST ZAP** for live API behavior. This is a **complementary portfolio per threat model**, not comparing ZAP as a direct substitute for CodeQL.

### 17.2. Eight mandatory requirements

~~~text
M1: Approved source and report data-handling policy.
M2: SAST scans correct Java/module inventory.
M3: Code scanning results link correct commit/file/line.
M4: Authenticated DAST A/A and B/B baselines valid.
M5: Canonical findings can sync and reopen Jira issues.
M6: Tool failure, missing coverage and findings are distinct.
M7: Risk acceptance requires approver, scope and expiry.
M8: Evidence maps commit -> build -> deployment -> test.
~~~

Each requirement must be **verified via PoC or marked `UNKNOWN`**. A vendor slide advertising “GitHub/Jira integration” is not evidence for M5/M6/M7.

### 17.3. Round-one PoC results

| Check | Hypothetical observation | Assessment |
| --- | --- | --- |
| Semgrep positive SQL fixture | Rule matched right path | Detection PASS |
| Semgrep negative parameter binding | One custom rule produced FP | Rule tuning needed |
| CodeQL extraction | 11/12 Java modules | Coverage PARTIAL |
| CodeQL SARIF upload | File/line matched commit | SARIF fidelity PASS |
| ZAP public baseline | Observed security headers | Public test valid |
| ZAP authenticated API | Session expired, saw only login HTML | `AUTH_BASELINE_FAILED` |
| Jira first create | One issue created cleanly | Basic integration PASS |
| Jira retry after timeout | Created two duplicate issues | Idempotency FAIL |
| CI gate | `continue-on-error` masked CodeQL failure | Gate FAIL |

Conclusion: **Round-one PoC failed MUSTs**, even though several integrations worked. Process flaws must be **fixed** before considering the solution ready to deploy.

### 17.4. PoC remediation plan

**Semgrep:** add positive/negative rule fixtures, review source–sink/guards, tune the FP heuristic; do not disable the entire ruleset.

**CodeQL:** build owner fixes extraction, verifies 12/12 modules, stores database/query pack identity, and retests SARIF on the same source revision.

**ZAP:** test owner fixes auth/session/CSRF/fixtures with synthetic A/B accounts, verifies handler reachability and business assertions; never bypass production WAFs.

**Jira sync:** build a canonical finding ledger, idempotent upsert, and timeout recovery; verify concurrency, reopen, and field ownership.

**CI:** add a mandatory aggregator checking original outcomes, raw artifacts, execution/coverage, and findings; never assume `results: []` when reports are missing.

### 17.5. Round-two PoC criteria to prove

| Component | Acceptance criterion |
| --- | --- |
| Semgrep | Positive matches, negative safe fixtures meet expectations |
| CodeQL | Full module extraction and SARIF upload on exact file/line |
| ZAP | A→A/B→B valid, cross-user negative tests produce verdicts |
| Jira | Two runs with same finding → one canonical issue |
| Issue lifecycle | Fix verified, reopen, and risk acceptance retain semantics |
| CI gate | Tool crash/missing report/invalid auth all fail to pass |
| Security | Token scopes, source/PII handling, auditing compliant |
| Provenance | Artifact/commit/digest/deployment/test runs match |

If passed yet the adapter carries maintenance debt, the selection can be **`CONDITIONAL_SELECT`** with owner, budget, SLA, and review date—never automatically “flawless.”

### 17.6. Sample decision report

~~~yaml
# Not a real verdict on any actual tool or organization.
tool_selection:
  context: "commerce-platform synthetic PoC"
  decision: "CONDITIONAL_SELECT"
  architecture:
    sast: ["Semgrep", "CodeQL"]
    dast: ["ZAP"]
    reports: "SARIF for code views; typed JSON for evidence"
    issue_tracking: "Jira via reviewed idempotent adapter"
    audit_storage: "restricted artifact store"
  acceptance_conditions:
    - "all required modules evaluated"
    - "authenticated test baselines valid"
    - "failure and missing artifact gates tested"
    - "dedup and reopen workflow verified"
    - "data governance approved"
  remaining_questions:
    - "p95 latency on peak runner demand"
    - "yearly adapter maintenance cost"
  accountable_owners:
    - "AppSec"
    - "CI/platform"
    - "application teams"
    - "risk owner"
~~~

**Takeaway:** choosing a tool means choosing **a complete control and operational system**, not just an alert-generating engine.

## 18. Scenario exercises and suggested answers

Each scenario uses **hypothetical tools, assets, and data**. Identify **what capability was proven, what evidence is missing, the integration risk category, and the next step**, then compare with the suggested answer.

### Exercise A — “Has an API” yet cannot trigger remote scans

A vendor advertises an API, yet the PoC shows it only reads findings; triggering scans requires running a CLI in CI.

**Hint:** Do not count the API as satisfying `remote scan orchestration`. If **CLI trigger + CI status + report API** satisfies the full use case, the solution may still qualify, provided workflow and ops costs are documented. “Has an API” is too vague as a criterion.

### Exercise B — SARIF parses cleanly yet file paths are wrong

The tool outputs valid SARIF, yet paths read `/tmp/ci/src/...` and users cannot click through to source in the code scanning UI.

**Hint:** Format PASS yet **location fidelity FAIL**. Normalize repo root, artifact URIs, and commit identity, verifying navigation inside the consumer. Never call integration PASS merely because JSON parsed.

### Exercise C — Rich ZAP JSON, SARIF projection drops method

A finding on `POST /api/orders/{id}/approve` is converted to a SARIF location containing only `/api/orders/{id}`, dropping method/role/parameter.

**Hint:** **Semantic loss** corrupts vulnerability identity and deduplication. Keep native ZAP JSON and typed HTTP locations/sidecars, using SARIF only as a secondary view if supported. Never invent fake source lines.

### Exercise D — CodeQL SARIF shows zero alerts while missing a module

The Java database extracts only 4/5 modules. SARIF contains `results: []` and uploads cleanly.

**Hint:** Upload/analysis succeeded on the **extracted subset**, yet **`COVERAGE_PARTIAL`**. Never claim the missing module is secure; fix build/extraction and update the gate.

### Exercise E — Semgrep ruleset fails to load

The scanner lacks network access, and the script uses `|| true`, so CI turns green and reports zero alerts.

**Hint:** **`RULESET_LOAD_FAILED`**, not `NO_FINDINGS`. Capture original exit codes, logs, and rulepack identity; enforce an aggregator verifying config and scope before bounded retry or approved waiver.

### Exercise F — Jira creates duplicates after timeout

The bot calls the create-issue API; Jira creates the ticket, yet the client times out. Retrying spawns a second issue.

**Hint:** The adapter lacks idempotency/reconciliation. Store canonical finding IDs, external references, and upsert/concurrency logic; test timeouts occurring after server commit, not just standard HTTP 200s.

### Exercise G — Auto-closing a BOLA ticket when alert disappears

A BOLA finding was previously confirmed. On the next run ZAP loses login and skips the API, yet the bot closes the ticket because the finding disappeared.

**Hint:** No fix evidence exists. This is an **invalid assessment + issue workflow defect**. Close as `FIXED_VERIFIED` only with positive/negative controls on the exact deployment/artifact; keep tickets open when DAST fails.

### Exercise H — Sync token holds org-wide admin rights

The PoC creates issues in one project using a personal access token with organization-wide admin privileges.

**Hint:** Basic API function PASS yet **least-privilege MUST FAIL**. Shrink permissions, isolate privileged sync from untrusted PR jobs, and review rotation/secrets; never trade convenience for blast radius.

### Exercise I — Semgrep heuristic FP while another path remains dangerous

A rule flags every `findById`. One path enforces proper object access policy, while another returns the entity directly.

**Hint:** The first path may be a heuristic FP after review; the second may be a TP lacking guards. Suppress **only that specific finding**, keep positive fixtures, and never disable the whole rule.

### Exercise J — CodeQL and ZAP detect the same root cause

CodeQL flags a query missing an object guard, and ZAP confirms B reads A's data via fixtures. Two tools open two tickets.

**Hint:** Preserve raw observations and evidence from each tool; after triage, link both to **one canonical finding/root cause** and primary issue. Never auto-merge alerts solely on matching titles without confirming shared paths/vulnerabilities.

### Exercise K — Adding comments shifts the fingerprint

A finding moves from line 42 to 46 after adding comments; the connector opens a second ticket even though the flawed code did not change.

**Hint:** Line-only fingerprints are brittle. Use semantic paths/symbols/source–sink/valid vendor fingerprints handling moves/renames, while testing that **two distinct bugs are not merged**.

### Exercise L — ZAP A/B test accidentally shares a session

Two browser tabs share a cookie jar; the “B→A” request still carries A's credentials and receives A's data.

**Hint:** **`TEST_SETUP_INVALID`**, neither confirmed BOLA nor permission PASS. Isolate contexts/sessions, verify actual principals, and run positive A→A/B→B checks before negative cases.

### Exercise M — Completed webhook arrives before report is ready

A `scan.completed` webhook fires, yet the report API returns 404 for several seconds.

**Hint:** Check consistency contracts, apply bounded retries with backoff, and match scan ID/run ID. Never treat an unready report as empty findings; webhooks only trigger **report validation**.

### Exercise N — Tracker token expires

Semgrep/CodeQL finish cleanly, yet Jira sync hits 401 for two days, building a 300-issue backlog.

**Hint:** Scan findings may remain valid; this is **`INGESTION/SYNC_FAILURE`**. Rotate scoped tokens, replay the backlog idempotently, track sync lag, and alert owners—never mark scanners failed or drop findings.

### Exercise O — PRs do not schedule DAST

Policy runs ZAP only on staging deployments. A PR runs only SAST, yet the UI shows `DAST_PASS` because no report exists.

**Hint:** **`DAST_NOT_SCHEDULED_ON_PR`**, not PASS. Release stages must bind mandatory DAST to **the exact staging deployment**; never report unexecuted coverage.

### Exercise P — 100% scanner uptime while BOLA tests still fail

Semgrep runs on every PR with 0 alerts, yet B→A integration tests confirm cross-tenant leakage through an unmodeled custom helper.

**Hint:** High execution reliability yet **insufficient detection model/coverage** for BOLA. Add custom rule/query fixtures, server-side authz tests, and authorized DAST cases; never mistake uptime for precision.

### Exercise Q — Expired exception keeps ticket marked “Accepted”

A risk owner accepted a CVE in restricted staging until a past date; Jira status still says “accepted,” letting the gate pass releases.

**Hint:** Enforce **authoritative exception scope, owner, expiry, controls, and approvals**, rather than timeless status strings. Expiry demands reassessment/valid renewal; technically the vulnerability remains confirmed.

### Exercise R — Connector creates issues but cannot reopen

A verified-fixed bug is reverted back into the codebase and re-detected by the scanner. The connector either opens a brand-new issue or ignores it.

**Hint:** Lifecycle integration falls short. Build a tracker API adapter to reopen/link findings or rate **`CONDITIONAL`/`FAIL`** if reopening is a MUST. “Has a Jira connector” does not prove full workflow support.

### Exercise S — Ruleset update drops alert counts

Yesterday CodeQL/Semgrep reported 20 alerts; today only 3 appear even though code did not change after a query pack upgrade.

**Hint:** Investigate **rule/model drift, changed scope, suppressions, and query selections**. Never claim “17 vulnerabilities fixed” without actual fixes/retests. Use pinned versions and positive fixtures to detect detection regressions.

### Exercise T — Unfair performance comparison

A team compares Semgrep scanning changed files in 2 minutes against CodeQL scanning the full repo in 20 minutes and declares Semgrep 10× faster.

**Hint:** Different workloads cannot yield general comparisons. Measure under **identical scope/use case/runners** or report PR-diff vs. full-scan latency separately alongside detection quality and ops cost.

### Exercise U — Tracker exposes raw ZAP `Authorization` headers

The connector attaches raw requests/responses to issues readable by all developers across the company.

**Hint:** **Security/privacy blocker.** Halt distribution, revoke/rotate exposed credentials, enforce redaction and restricted evidence refs. An integration creating new secret leaks is unacceptable regardless of deduplication quality.

### Exercise V — SaaS violates a data residency MUST

A candidate scores 4.8/5 on integration yet requires transmitting source/HTTP responses to a data region barred by organizational policy.

**Hint:** **`MUST FAIL`**; weighted scores cannot override. Verify whether an on-prem/self-hosted mode genuinely works, or reject the candidate if no approved option exists.

### Exercise W — Scanner outage waiver masks SQL injection

CodeQL fails to extract a Java module and receives a coverage waiver. Simultaneously, Semgrep confirms SQL injection in another module.

**Hint:** A coverage waiver **never excuses confirmed vulnerabilities**. Gates must track **both reasons**: incomplete CodeQL and open SQLi, governed by distinct approval policies.

### Exercise X — Stale report sitting in workspace cache

A new scanner job fails, and the collector picks up last week's `results.sarif` from a cached workspace, reporting zero findings for the new release.

**Hint:** **`PROVENANCE_MISMATCH`/`STALE_RESULT`**; isolate workspaces/artifacts per run, enforce immutable refs/hashes/commits, and check freshness. Never certify new releases using stale reports.

### Exercise Y — Sync overwrites priority without preserving original severity

ZAP risk `Low` is mapped by policy to priority `P2`, leaving only `P2` in the tracker with no record of original confidence/risk.

**Hint:** Store **original scanner risk, confidence, mapping version, and business priority** in separate fields. Priority is a scheduling decision, not a detector signal. Audit and test mappings against severity tiers.

### Exercise Z — Paginated findings API stops at page one

An API returns 10 pages of findings; the adapter fetches only page 1 and reports “100 total findings” while 900 records remain uningested.

**Hint:** **`INGESTION_PARTIAL`** and incomplete data. Implement cursors/`hasNext`/totals per API contract, 429 retries, snapshot consistency, and reconciliation. Never treat partial fetches as complete inventories.

## 19. Tool evaluation checklist before deciding

### 19.1. Needs, scope, and permissions

- [ ] Clearly defined threat model, stack, modules, protocols, assets, and owners.
- [ ] Separated **SAST** and **DAST** roles; never score distinct classes as interchangeable.
- [ ] Listed **MUST/SHOULD/NICE** criteria and disqualification rules.
- [ ] Established ROE for staging/DAST, accounts/fixtures, request budgets, and cleanup.
- [ ] Defined source/PII/secret handling, residency, and retention constraints.
- [ ] Assigned owners for PoC, integration, and security governance.
- [ ] Recorded tool versions, licenses/tiers, and entitlement limits.

### 19.2. CI/CD

- [ ] Tool runs on the organization's actual runners/OS/networks and permissions.
- [ ] Scanner/rule/query versions pinned or logged for reproducibility.
- [ ] Tested build/extraction/file discovery and skipped-module behavior.
- [ ] Output exists, parses cleanly, and includes diagnostics and run metadata.
- [ ] Exit-code semantics tested for findings, crashes, and success per version.
- [ ] Scanner failures never convert into `0 findings` or `PASS`.
- [ ] `continue-on-error` paired with a mandatory downstream gate if used.
- [ ] Skipped, cancelled, and timed-out jobs explicitly categorized.
- [ ] Benchmarked median/p95 latency, RAM/disk, retries, costs, and ops ownership.
- [ ] Bound **source commit → artifact/digest → deployment → scan**.

### 19.3. APIs and automation

- [ ] Clarified whether API supports native remote orchestration or retrieval only.
- [ ] Trigger/poll/cancel (if needed) and result APIs tested against contracts.
- [ ] Minimal token scopes, rotation, and expiry verified.
- [ ] Pagination/cursors/rate limits/backoff handle multi-page results without loss.
- [ ] Retries never spawn duplicate scans or tickets unintentionally.
- [ ] Webhook sources authenticated, with event idempotency and replay guards.
- [ ] API 401/403/429/5xx errors mapped to accurate operational categories.
- [ ] `completed` events trigger **downloading and validating reports**, never auto-PASS.
- [ ] Data-export/migration path available when vendors change versions or tiers.

### 19.4. SARIF and report formats

- [ ] Machine-readable output or owned, tested, version-pinned adapter exists.
- [ ] SARIF schema/version matches consumer requirements if used.
- [ ] Rule IDs, file/line/source URIs, messages, and severities remain accurate.
- [ ] Multi-runs/locations/related locations/fingerprints handled per contract.
- [ ] Reports retain original tool/ruleset/query metadata and target revision.
- [ ] DAST HTTP method/parameter/role/auth context preserved during normalization.
- [ ] Never fabricate source lines for URL-only findings.
- [ ] Empty `results[]` paired with execution/coverage evidence, never self-certifying safety.
- [ ] Truncated/malformed/missing reports yield `REPORT_INVALID`/`MISSING`.
- [ ] Raw reports and sidecars enforce ACLs, retention, and redaction.

### 19.5. Tracker/triage lifecycle

- [ ] Canonical finding ID independent of run ID and tracker issue ID.
- [ ] Duplicate tests for the same finding across runs PASS.
- [ ] Renames/moves/line shifts do not create needless duplicates.
- [ ] Two distinct flaws sharing rule/path do not merge arbitrarily.
- [ ] Create/update/assign/comment/reopen/close preserve audit trails and proper states.
- [ ] Findings never auto-close due to unexecuted scans or missing coverage.
- [ ] Technical TP/FP/unknown kept distinct from remediation and risk disposition.
- [ ] Risk acceptances require risk owner, approval, scope, and expiry.
- [ ] Sync API timeouts/retries and concurrency never cause duplicate storms.
- [ ] Reconciliation, dead-letter/backlogs, and operational owners exist.
- [ ] Evidence links never leak secrets or out-of-scope data.

### 19.6. Final selection and ongoing operations

- [ ] Ran PoC across positive/negative/failure fixtures and authorized DAST cases.
- [ ] Documented observed behavior/evidence, not marketing or demos.
- [ ] MUST blockers resolved or explicitly noted in the decision.
- [ ] Scored criteria use **pre-agreed weights and evidence**.
- [ ] Includes sensitivity analysis and TCO beyond license price alone.
- [ ] Completed security/privacy review and purchase/integration approvals.
- [ ] Assigned maintainer for parsers/API schemas/connectors across version upgrades.
- [ ] Metrics, migration, rollback, and vendor exit plans in place.
- [ ] Final report states **`SELECT` / `CONDITIONAL` / `REJECT` / `MORE_POC_NEEDED`** with rationale.

## 20. References and applicability boundaries

These official sources help **verify API details, exit codes, SARIF compatibility, tier/license constraints, and version-specific behavior**. This lesson presents a methodological model; commands and configs are illustrative examples to explain workflows, **not proof of execution**:

1. [Semgrep — Documentation](https://semgrep.dev/docs/) — CLI modes, rules, finding management, and integrations.
2. [Semgrep — CLI Reference](https://semgrep.dev/docs/cli-reference) — CLI flags, report formats, and version-specific execution.
3. [CodeQL — Documentation](https://codeql.github.com/docs/) — query packs, extraction/databases, query testing.
4. [GitHub — CodeQL CLI manual](https://docs.github.com/en/code-security/codeql-cli/codeql-cli-manual) — CodeQL CLI commands and outputs.
5. [GitHub — Code Scanning](https://docs.github.com/en/code-security/code-scanning) — code scanning alerts, integrations, and SARIF upload.
6. [OASIS SARIF 2.1.0 specification](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) — schema, runs/results, locations, fingerprints.
7. [ZAP — Documentation](https://www.zaproxy.org/docs/) — DAST scanning, authentication, reports, and APIs.
8. [ZAP — Docker/packaged scans](https://www.zaproxy.org/docs/docker/) — CI scripts and limitations.
9. [GitHub Actions — Workflow syntax](https://docs.github.com/en/actions/writing-workflows/workflow-syntax-for-github-actions) — required jobs, permissions, steps, conditional execution.
10. [GitLab CI/CD — Documentation](https://docs.gitlab.com/ci/) — pipelines, artifacts, rules, and APIs.
11. [Jenkins — Pipeline documentation](https://www.jenkins.io/doc/book/pipeline/) — stages, agents, artifacts, and run outcomes.
12. [GitHub REST API — Issues](https://docs.github.com/en/rest/issues) — create/update/close/reopen and tracker permissions.
13. [GitLab REST API — Issues](https://docs.gitlab.com/api/issues/) — project/group issue workflows.
14. [Atlassian Jira Cloud REST API](https://developer.atlassian.com/cloud/jira/platform/rest/v3/intro/) — issue fields, transitions, and API authentication.
15. [DefectDojo — Documentation](https://docs.defectdojo.com/) — finding management platform, parser imports, and integrations.
16. [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — behavioral/baseline testing and manual reviews.
17. [OWASP Application Security Verification Standard](https://owasp.org/www-project-application-security-verification-standard/) — control requirements to verify beyond scanner alerts.
18. [NIST SSDF (SP 800-218)](https://csrc.nist.gov/pubs/sp/800/218/final) — secure software development practices and evidence governance.

**Note:** Documentation, API scopes, flags, workflow semantics, SARIF import constraints, and license-gated features evolve. During real evaluations, record **doc date/version and PoC outputs**; never assume uniform support across all cloud/on-prem modes of a product.

## Remember

**Evaluating CI, API, SARIF, and issue-tracking integration means evaluating the full security-signal lifecycle, not merely checking whether a connector exists.** For **Semgrep/CodeQL**, verify source/rules/query packs, extraction/coverage, file/line accuracy, exit semantics, and SARIF; for **ZAP**, verify live targets, auth/session/fixtures, HTTP evidence, and valid DAST scope. **CI must separate tool execution, coverage, raw alerts, TP/FP, risk acceptance, and release decisions**; APIs need proper permissions, pagination, retries, idempotency, and webhook validation; SARIF must be applied accurately without fabricating source locations for HTTP URLs; trackers need **canonical identities, deduplication, reviews, ownership, retests, and reopening**. Decide using **MUST criteria, positive/negative/failure PoCs, evidence-backed weighted scoring, and TCO**, while safeguarding secrets/PII and retaining raw artifacts and provenance. **A green pipeline, a schema-valid SARIF file, or a closed ticket never proves an application is secure on its own.**
