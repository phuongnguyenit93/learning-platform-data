# Storing Results, History, and Configuration for Traceability

A continuous code quality inspection system is useful long-term only when the team can answer three questions: **which check ran on which source code, which configuration did that check use, and what were the exact results?** Storing merely a green or red badge on a pull request (PR) makes it hard to explain why a quality gate failed, compare quality across commits, investigate a disappearing warning, or reproduce historical results after rules and tools change.

Therefore, the system must store analysis results, run history, and configuration versions in a structured way. Every run must link to its corresponding commit, PR, or pipeline; record versions of the scanner, rules, quality profile, and quality gate; and preserve raw reports needed for verification. Well-organized data helps teams trace quality decisions, track coverage, duplication, and complexity trends, and improve processes based on evidence.

## 1. What Does Traceability Mean?

Traceability is the ability to follow the relationships among source code, configuration, execution, results, and decisions made from those results. For any specific analysis run, a viewer must be able to determine:

- What code was checked: repository, commit SHA, branch, PR, and target commit or baseline used for comparison.
- When and where the check ran: start/end timestamps, pipeline or job, execution environment, and terminal status.
- Which tools ran: names and versions of the scanner, plugins, runtime, and components affecting results.
- Which configuration was applied: enabled rules, quality profile, quality gate, parameters, file scope, exclusion lists, and configuration version.
- What results were produced: issues, severities, code locations, metrics, coverage reports, necessary logs, and step statuses.
- Why the system allowed or blocked the change: individual quality gate conditions, measured values, applied thresholds, and final verdict.

A PR page showing only `Quality Gate: Failed` is insufficient. Developers need to drill into details—such as a new code coverage condition requiring a policy minimum where the measured value fell below threshold, or new issues at actionable severities. They also need to know which profile and gate versions computed that outcome.

## 2. General Storage Architecture

An architecture typically splits responsibilities across components: run orchestrator, scanner executor, result ingestion and normalization, metadata store, artifact store, and query/reporting service. Implementations may merge components in smaller projects, yet data boundaries should remain explicit.

```mermaid
flowchart TD
    A[Commit / Pull Request / Schedule] --> B[CI Orchestrator]
    B --> C[Generate Inspection Run ID]
    C --> D[Scanner + Config Snapshot]
    D --> E[Raw reports and logs]
    E --> F[Artifact Storage]
    E --> G[Parser / Result Normalizer]
    G --> H[Metadata Store]
    H --> I[Quality Gate Evaluator]
    I --> H
    H --> J[Report API / Dashboard]
    J --> K[PR Status / History / Investigation]
    F --> J
    L[Config Registry / Git] --> D
    L --> H
```

Typical data flow:

1. Upon a commit, PR, or scheduled scan, CI creates an inspection run record with a unique identifier.
2. The orchestrator fetches source code and selected configuration, then launches the scanner in a defined environment.
3. The scanner produces raw reports, logs, and files like coverage reports. The system stores these artifacts alongside checksums and metadata.
4. The result parser reads reports and normalizes issues and metrics into queryable structures. Each normalized item retains a reference to its source artifact.
5. The quality gate evaluator applies the exact condition version of that run, saving each condition evaluation and the final verdict.
6. The reporting service links data to the commit/PR, presenting status, history, and sufficient detail for investigation.

The critical point is tying all data to the same `inspection_run_id`. If issues live in one place, coverage in another, and gate decisions in a third system without a stable join key, traceability quickly breaks down.

## 3. Identifying an Inspection Run

Every run needs a unique identifier rather than relying solely on the commit SHA. One commit can be analyzed multiple times because configurations changed, the scanner was upgraded, a pipeline was re-run, or a report was missing on the first attempt. Using commit SHA as a unique key causes later runs to overwrite or mingle results.

An inspection run record typically stores these field groups:

| Group | Fields to Store | Purpose |
|---|---|---|
| Identity | `inspection_run_id`, project/repository ID | Distinguish individual runs and projects |
| Source code | commit SHA, branch, PR ID, base commit, baseline reference | Pin exact code inspected and comparison scope |
| Pipeline | pipeline ID, job ID, trigger type, attempt number | Link to CI and distinguish retries |
| Timing | start time, finish time, duration, ingestion time | Track history and investigate incidents |
| Tooling | scanner version, plugin versions, runtime, image/toolchain identifier | Explain differences caused by environment or tools |
| Configuration | profile ID/version, gate ID/version, config digest | Identify applied policies |
| Scope | modules, analyzed paths, exclusions, analysis type | Understand which parts of the codebase results cover |
| Status | queued, running, passed, failed, partial, canceled | Separate completion, failure, and missing data |

Store full commit SHAs rather than shortened forms that risk ambiguity. Store timestamps in UTC and display them in the viewer's time zone. For PRs, store both the analyzed commit and the base commit or baseline used to identify new code. If the baseline changes across runs, metric comparisons must note that shift.

Minimal metadata example in JSON:

```json
{
  "inspection_run_id": "run-2026-04-18-8f2c1a",
  "repository": "payments-service",
  "commit_sha": "8f2c1a7d...",
  "branch": "feature/new-payment-method",
  "pull_request": 248,
  "base_commit_sha": "5c91e0b4...",
  "pipeline_id": "ci-73182",
  "attempt": 2,
  "started_at": "2026-04-18T08:12:10Z",
  "finished_at": "2026-04-18T08:14:53Z",
  "scanner_version": "scanner-x.y.z",
  "profile_version": "backend-profile-17",
  "gate_version": "pr-gate-6",
  "status": "completed"
}
```

Example values only illustrate structure. In real systems, IDs and version names must come from the organization's registry; never infer configuration versions solely from display names.

## 4. Storing Structured Analysis Results

Raw reports are normally emitted in each scanner's proprietary format. To query across tools, convert key results into a normalized data model while retaining raw artifacts for verification when needed.

### Findings (Issues)

A finding should have at least:

- Run identifier and detecting rule ID.
- Stable fingerprint to recognize the issue across analysis runs, if supported by the tool.
- File path, line/column, or affected code region.
- Issue type, severity, status, and explanatory message.
- Lifecycle state: new, existing, fixed, accepted, or false positive.
- Reference to source artifact and scanner version producing the finding.

Do not rely solely on line numbers as an issue identifier, because lines shift when code is added or removed. Fingerprints combining rule, file, and location/content characteristics are more durable, though mechanisms are still needed when files are renamed or logic is refactored. If a scanner assigns an official issue key, store it alongside the normalized fingerprint.

An issue's state inside a single run and its state across multiple runs are separate concepts. Run records should preserve point-in-time observations; a historical aggregation layer can track which commit introduced an issue, how long it persisted, and which run resolved it. This separation preserves history without mutating old run records whenever an issue changes state.

### Metrics

For coverage, duplication, and complexity, do not store just one aggregate number. Store metric type, value, unit, scope, timestamp, baseline, and denominator data when available.

| Metric | Information to Store | Why Needed |
|---|---|---|
| Coverage | line/branch coverage, covered lines/branches, total lines/branches, scope, and exclusions | Distinguish percentage shifts caused by tests, scope, or calculation rules |
| Duplication | duplicated lines/blocks, total analyzable lines, ratio, and scope | Understand which code subset the ratio covers and enable cross-run comparisons |
| Complexity | metric kind, values per function/file/module, warning thresholds, and scope | Avoid confusing cyclomatic complexity with cognitive complexity or other measures |

Metric definitions can change across scanners and versions. Therefore, store exact metric names, tool versions, units, and scope rules. When a scanner upgrade changes a calculation algorithm, record that milestone so viewers do not interpret shifts as code naturally getting better or worse.

### Gate Evaluation

Quality gate outcomes should be stored at the condition level, not only the overall verdict. For each condition, record name/ID, operator, threshold, measured value, applied scope, pass/fail status, and missing-data reasons if applicable. Example:

```json
{
  "gate_id": "pr-quality-gate",
  "gate_version": "6",
  "inspection_run_id": "run-2026-04-18-8f2c1a",
  "decision": "failed",
  "conditions": [
    {
      "condition_id": "new-code-coverage",
      "operator": ">=",
      "threshold": 80,
      "measured_value": 76.4,
      "unit": "percent",
      "scope": "new_code",
      "result": "failed"
    },
    {
      "condition_id": "new-critical-issues",
      "operator": "=",
      "threshold": 0,
      "measured_value": 0,
      "unit": "issues",
      "scope": "new_code",
      "result": "passed"
    }
  ]
}
```

This example illustrates how conditions are stored. Actual thresholds must come from the project's approved quality gate. When a condition cannot be evaluated due to a missing report, store `not_evaluated` or an equivalent status with the reason; never default it to `passed`.

## 5. Storing Applied Configuration, Not Just Configuration Names

A name like `default-profile` is insufficient to reproduce an analysis if the profile was edited afterward. Configurations must have immutable versions or point-in-time snapshots taken at execution.

A snapshot should include:

- Rule IDs, enabled/disabled state, severities, parameters, and applied scope.
- Quality profile ID, version, and target language/module.
- Quality gate ID, version, condition list, operators, and thresholds.
- Scanner and plugin versions affecting rule or metric interpretation.
- Analysis parameters, file/path exclusions, new code detection rules, and baseline reference.
- Commit or tag of the configuration repository, snapshot timestamp, and digest of configuration content.

Store both a reference to the configuration source and the resolved snapshot. A reference such as a Git commit shows where configuration is managed; the resolved snapshot shows the exact rules and conditions actually enforced. A digest/checksum detects modified snapshot contents. Storing only a hash without storing or keeping access to the configuration content is insufficient to reproduce results.

Never put tokens, passwords, private keys, or secret values into snapshots. If the scanner needs credentials, store only the secret reference name or version identifier in a secret management system—never the actual secret value. Environment variables that affect results should be classified: store non-sensitive values or required flags/versions while stripping or masking sensitive values before logging.

Example resolved configuration manifest:

```yaml
configuration_snapshot:
  profile:
    id: backend-quality
    version: 17
    source_commit: 2a71c4d9
  gate:
    id: pull-request-gate
    version: 6
  scanner:
    name: scanner-x
    version: x.y.z
  analysis:
    language: typescript
    scope:
      - src/**
    exclusions:
      - generated/**
    new_code_baseline: 5c91e0b4
  digest: sha256:example-digest
```

When a rule severity changes or a gate threshold shifts, create a new configuration version and record who/which workflow approved it, effective timestamp, and rationale. Never mutate snapshots attached to completed runs. That allows investigators to review the exact policy in effect when a decision was made.

## 6. Separating Structured Data from Raw Artifacts

Not all data should be stored the same way. Metadata, issues, and metrics need fast querying; raw reports, logs, coverage files, and detailed outputs can be large and fit object storage.

| Data Type | Suitable Storage | Access Pattern |
|---|---|---|
| Run metadata, status, commit/PR links | Relational database or indexed metadata store | Query by project, commit, PR, time, and run ID |
| Normalized findings and metrics | Structured database or analytics store | Filter by rule, severity, file, metric, baseline, and time |
| Raw scanner reports, coverage reports, logs | Object storage or artifact store | Referenced via internal URI, checksum, and metadata |
| Source configuration | Versioned Git or config registry | Retrieved by commit/tag/version |
| Configuration snapshot and gate decision | Version-controlled metadata or artifact store | Linked directly to the inspection run |

Each artifact should have a manifest containing file type, format, size, checksum, creation time, producing source, `inspection_run_id`, and storage location. Upon upload, verify checksums or at minimum existence and size before marking an artifact ready. Avoid public URIs if reports contain internal details.

Keeping raw reports lets teams check whether parsers missed fields, re-transform formats after scanner upgrades, or debug a mis-normalized issue. Normalized data powers dashboards and fast queries. Both layers complement each other.

## 7. Storing History and Comparing Over Time

History has value when each run is retained as an immutable snapshot. From snapshots, the system can chart trends by commit, branch, PR, or module. Avoid overwriting old results with the latest run, as doing so destroys evidence of prior states before fixes.

Common query patterns to support:

- Latest result for a commit or PR.
- All runs for a commit, including re-runs under different configurations or scanners.
- Coverage, duplication, and complexity history on the main branch.
- Newly introduced, persisting, and resolved issues between two commits.
- Quality profile/gate changes and when they took effect.
- Failed gates along with exact conditions and supporting artifacts.

When comparing metrics, ensure scopes and calculation methods are compatible. For example, overall repository coverage cannot be compared directly to new code coverage; per-module duplication cannot be compared directly to a project-wide ratio. If baselines, exclusions, scanner versions, or metric definitions change, dashboards should annotate change points or split data series to prevent false conclusions.

For issues, maintain a summary state table keyed by fingerprint alongside an immutable per-run findings table. The summary table answers whether an issue is currently open or closed; per-run data shows when the issue was observed and its original evidence. When fingerprints stop matching due to file moves or structural refactoring, apply a controlled matching step rather than automatically marking issues as fixed.

## 8. Integrity, Retries, and Incomplete States

CI may re-send webhooks, jobs may retry, or analysis processes may terminate mid-run. The storage system must tolerate these events without generating duplicate records or falsely marking runs successful.

- Assign a unique `inspection_run_id` to every execution; use attempt numbers or parent/child links to connect retries.
- Design ingestion to be idempotent: re-submitting the same artifact or result does not create duplicate findings for the same run. Use checksums, artifact IDs, and appropriate unique constraints.
- Store intermediate statuses such as `queued`, `running`, `processing`, `completed`, `failed`, `partial`, or `canceled`. Define clear state transitions.
- Mark `completed` only after mandatory steps finish and required data is stored and validated. If the scanner exits cleanly yet the parser fails or the coverage report is missing, record the appropriate status and cause.
- Never delete traces of failed runs. Logs, error codes, failed steps, and stop timestamps are essential investigation data.
- Use transactions or controlled finalization so terminal status, metrics, findings, and gate decisions never drift out of sync.

For instance, the scanner exits with success yet the coverage artifact failed to upload. The system must not show a passing quality gate simply because the scanner process exited 0. The run must reflect missing coverage data; affected gate conditions must be marked unevaluated or failed per project policy. Viewers must see whether the failure occurred at the scanner, parser, upload, or gate evaluator stage.

## 9. Security and Data Lifecycle

Analysis outputs can expose internal paths, module names, code snippets, dependency details, or logs with sensitive information. Thus, result repositories must be protected like other internal engineering data.

- Enforce access control by project/repository and role. PR viewers should access only results for repositories they are authorized to read.
- Encrypt data in transit and at rest per infrastructure policy; restrict read/write privileges of service accounts.
- Mask tokens, passwords, URLs containing credentials, and sensitive environment variables before storing logs or artifacts.
- Record audit logs for configuration changes, accepted exceptions, sensitive report downloads, and retention policy changes.
- Set distinct retention policies for metadata, findings, logs, and large artifacts. For example, aggregate metrics may be kept longer than verbose logs; exact retention durations must follow organizational operational, legal, and security rules.
- Upon expiration, delete or archive data consistently per policy, including artifact references and copies. When audit records must be preserved, apply controlled legal hold or archival procedures.

Do not retain artifacts indefinitely merely because storage is available. Nor purge them so early that incidents or past gate decisions cannot be audited. Define purpose, owner, retention window, and recovery procedure for each data category.

## 10. Reference Data Model

A simple logical model can include the following entities:

```mermaid
erDiagram
    PROJECT ||--o{ INSPECTION_RUN : has
    INSPECTION_RUN ||--|| CONFIG_SNAPSHOT : uses
    INSPECTION_RUN ||--o{ FINDING : produces
    INSPECTION_RUN ||--o{ METRIC : measures
    INSPECTION_RUN ||--o{ ARTIFACT : stores
    INSPECTION_RUN ||--|| GATE_DECISION : evaluates
    GATE_DECISION ||--o{ GATE_CONDITION_RESULT : contains
    PROJECT ||--o{ CONFIG_VERSION : owns
```

| Entity | Role | Key Identifiers/Links |
|---|---|---|
| `PROJECT` | Analyzed project or repository | `project_id` |
| `INSPECTION_RUN` | Specific run on a commit and scope | `inspection_run_id`, `project_id`, commit SHA |
| `CONFIG_SNAPSHOT` | Actual configuration applied to the run | `inspection_run_id`, profile/gate version, digest |
| `FINDING` | Issue observed during the run | `finding_id`, `inspection_run_id`, rule ID, fingerprint |
| `METRIC` | Measurement recorded in the run | `metric_id`, `inspection_run_id`, metric key, scope |
| `ARTIFACT` | Raw report, log, or coverage file | `artifact_id`, `inspection_run_id`, URI, checksum |
| `GATE_DECISION` | Quality gate verdict for the run | `inspection_run_id`, gate version, decision |
| `GATE_CONDITION_RESULT` | Result of an individual gate condition | `condition_id`, decision ID, threshold, measured value |
| `CONFIG_VERSION` | Managed configuration version | `config_version_id`, source revision, effective time |

This is a logical model; it is not mandatory to implement exact tables or use a single database. In large systems, findings and metrics may live in an analytical store; artifacts in object storage; and configurations in Git. What matters is maintaining stable referential integrity and verifiable contents.

## 11. Workflow for Tracing a Failed Quality Gate

When a PR is blocked, a developer or reviewer should be able to follow this chain:

1. Open CI status on the PR and retrieve the `inspection_run_id` for the current commit.
2. Verify commit SHA, base commit, file scope, and attempt number to confirm viewing the right run.
3. Open the gate decision and see which condition failed or could not be evaluated; compare measured values against thresholds.
4. Open linked findings to inspect rule ID, severity, file/line, fingerprint, and message.
5. Check the applied profile/gate snapshot, scanner version, and baseline at run time.
6. Open raw artifacts if verification of coverage reports, scanner logs, or parser inputs is needed.
7. After fixing, CI creates a new run. Compare the new run against the old one to verify resolved issues, metric shifts, and gate status.

For example, the gate flags low new code coverage. The reviewer confirms the commit and baseline, then checks the raw coverage report for uncovered lines/branches. If the report is missing, investigate report generation or upload. If the report is complete, add tests for missing behavior. When CI re-runs, the new run saves separate results linked to the updated commit while history preserves the prior failed run.

## 12. Implementation Principles

To make the system traceable without becoming overly complex, teams should follow these principles:

- Assign a single unique ID per run and propagate it from CI through result stores, artifacts, and PR reports.
- Store commit SHA, baseline, tool versions, profile/gate versions, and analysis scope alongside results.
- Keep configuration snapshots immutable with provenance and digests; exclude secrets from snapshots.
- Normalize findings, metrics, and gate conditions for querying; preserve raw reports for verification.
- Keep each run as a discrete snapshot; build history from snapshots instead of overwriting past data.
- Distinguish completed, failed, partial, and missing-data states; never treat missing data as passing.
- Ensure ingestion supports safe retries, artifacts carry checksums, and results bind to the right commit.
- Enforce access control, audit logging, and retention schedules per data type.

When these links are fully stored, the system explains not only current quality but also how results were produced. Teams can answer why a gate failed by rule, profile, scanner version, and input data; compare trends across commits; re-examine past decisions; and refine quality rules while retaining historical evidence.
