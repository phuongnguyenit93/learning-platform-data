# Retaining Original Reports, Logs, and Audit-Ready Summaries

A DevSecOps team runs **Semgrep**, **CodeQL**, and **OWASP ZAP** in CI/CD. The dashboard displays “0 new alerts”, yet three months later an auditor asks: *Which application was tested, at which commit, with which tool and ruleset versions, what went unscanned, where is the original evidence, and who decided to close the alerts?* If the team only kept screenshots or an edited summary spreadsheet, answering reliably becomes very difficult.

In the **DEVSECOPS_SAST_DAST** module, SAST analyzes source code or program artifacts, while DAST observes the running application. Both generate **reports, execution logs, coverage data, and finding verification evidence**, though the artifacts carry different meanings. A SARIF report with `results: []` does not automatically prove CodeQL analyzed the whole repository; a ZAP JSON file with zero alerts does not automatically prove the scanner logged in as the right user or reached protected endpoints. Audit-ready archiving must preserve **provenance, integrity, context, limitations, and decision history** behind every conclusion.

This lesson belongs to the **Interpreting Findings** chapter, focusing on three record layers: **access-controlled raw evidence**, **normalized/secret-redacted data**, and **traceable summaries** for managers, reviewers, and auditors. Examples illustrate only hypothetical projects and lab environments; do not pretend scans ran, do not hardcode fixed retention periods in place of organizational policy, and do not retain more personal/secret data than required.

> **Guiding principle:** saving a file is not the same as saving **trustworthy evidence**. You must know where the file came from, which run produced it, whether it is complete, whether it has been altered, who may view it, who updated interpretations, and what remains unverified.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **raw reports**, **execution logs**, **supporting evidence**, **normalized findings**, **triage decisions**, and **audit summaries**.
2. Build run dossiers capturing build/commit, service, environment, scope, scanner/ruleset/query-pack versions, test accounts, timestamps, and health/coverage checks.
3. Understand the real artifacts of **Semgrep JSON**, **CodeQL SARIF**, **ZAP reports/sessions/history**, and CI/CD logs, and what each source **does not prove**.
4. Produce **manifests** and verify SHA-256 digests from actual file bytes; distinguish integrity, authenticity, and chain of custody.
5. Define policies for **access control, encryption, redaction, retention, secure deletion, and retention exceptions** without leaking sensitive data.
6. Trace a finding from raw report to patch, regression test, and closure; distinguish **false positive** from **accepted risk** and **scan incomplete**.
7. Write honest summary reports explicitly stating **coverage, confidence, limitations, open risks, and owners**.
8. Integrate artifact collection, verification, and publication into CI/CD, including when jobs fail or stop for safety.

## 2. Why Do Scan Results Need an Audit Dossier Instead of Just a Pretty Report?

Auditing is not merely checking whether a PDF/HTML file exists. Readers need to reconstruct an **evidence-backed chain of decisions**:

```mermaid
flowchart TD
    A[Source commit / deployed build] --> B[Scan plan + scope + config]
    B --> C[SAST/DAST execution]
    C --> D[Raw tool reports + execution logs]
    D --> E[Integrity manifest + protected storage]
    E --> F[Normalized findings + coverage review]
    F --> G[Human validation / triage / exception decision]
    G --> H[Fix, retest and reviewer approval]
    H --> I[Audit summary with stable evidence references]
    D -. Preserve original .-> I
    G -. Append decision trail .-> I
```

### 2.1. Six Questions an Audit Record Must Answer

| Audit Question | Minimum Evidence Required | Consequence If Missing |
| --- | --- | --- |
| **What was tested?** | Service, repo/commit or container digest, API/deployment | Unclear which version findings apply to |
| **How was it tested?** | Tool/version, ruleset, query pack, profile, scope, scan mode | Results cannot be reproduced or explained |
| **How cleanly did it run?** | Start/end, exit status, extraction/preflight, auth canary, coverage, errors | “0 alerts” could be an empty scan |
| **What was found?** | Raw findings, locations, rule IDs, controlled requests/traces | Raw totals alone cannot substantiate claims |
| **What was decided and why?** | Reviewer, timestamp, evidence, FP rationale, risk acceptance | No accountability or proof of sound judgment |
| **What happened afterward?** | Fix commit, retest, updated state, expiring exceptions, follow-up plan | Cannot prove defects were actually resolved |

An accurate measurement **without a timestamp** can be misapplied to another release. A valid staging result **does not automatically prove** production runs the same artifact or configuration. Always record **concrete scope and targets**.

### 2.2. “Scan Completed”, “Scan Healthy”, and “No Findings” Are Three Distinct Concepts

Example:

```text
ZAP process: exit status 0
Application readiness: PASS
Authenticated canary: FAIL (redirect to /login)
Protected routes tested: 0 / 12
ZAP alerts: 0
```

The accurate conclusion is not “12 routes have no vulnerabilities,” but **authenticated coverage incomplete**. Conversely, a scan finding critical issues may still be technically healthy and yield high-quality data for triage. Audit dossiers must separate **tool state**, **target health**, **coverage**, and **security outcomes**.

### 2.3. Do Not Equate Alert Count with Risk

Semgrep/CodeQL can flag multiple lines stemming from one source bug; ZAP can generate multiple alerts on one endpoint across parameters; rules can have false positives. Hence **100 alerts** need not mean 100 independent vulnerabilities, and **0 alerts** never proves safety. Aggregation requires preserving **grouping/deduplication methods**, finding provenance, and human-verified conclusions.

## 3. Six Artifact Groups: From Raw Evidence to Summaries

| Group | Purpose | Examples | Can Originals Be Overwritten? |
| --- | --- | --- | --- |
| **Raw scanner output** | Preserve exact output emitted at run time | Semgrep JSON, CodeQL SARIF, ZAP JSON/XML/HTML per profile | **No**; create new versions on re-runs |
| **Execution/health logs** | Explain how tools ran and targets responded | Runner status, classified stdout/stderr, ZAP job logs, auth/health canaries | Never alter original logs arbitrarily |
| **Scope/config/provenance** | Prove target, ruleset, mode, toolchain | Commit SHA, build digest, pinned configs, query-pack IDs | Preserve per-run snapshots/identifiers |
| **Corroborating evidence** | Verify hypotheses or refute false positives | Code excerpts, test assertions, sanitized request IDs, DB fixture outcomes | Protect and link to provenance |
| **Normalized findings & triage** | Unify data for workflows | Finding ID, status, owner, confidence, links | Updatable **with history**; never replaces raw |
| **Audit/management summary** | Support decisions and answer audits | Scope, KPIs, open/closed findings, gaps, sign-offs | Versioned per reporting milestone |

### 3.1. Raw Originals Do Not Mean Verbatim Public Disclosure

**Raw output** means artifacts **produced by scanners/runners prior to reporting transformations**. They may contain URLs with sensitive queries, `Cookie`/`Authorization`, stack traces, internal code, emails, or response bodies. Place raw artifacts directly into **access-restricted**, encrypted storage under retention policies from the start; never dump them into public chat, open CI artifacts, public issue trackers, or uncontrolled emails.

If policy prohibits collecting a class of sensitive data, **reduce collection at the source** or tune scanners beforehand. When raw retention is required for investigation, enforce clear justification, purpose, RBAC, and expiration. Never invoke “for audit” as an excuse to store every token or user record indefinitely.

### 3.2. Normalized Outputs Are Derived Products, Not Replacements

A processing layer might transform:

```text
Semgrep JSON + CodeQL SARIF + ZAP JSON
       ↓ adapter, normalization, policy
Finding ID / tool / location / severity / confidence / status
       ↓ reviewer decision + source references
Audit summary
```

Normalization inevitably **drops details**: engine-specific properties, code flows, partial fingerprints, scan coverage, or request specifics. Retain **pointers to raw files**, adapter versions, and redaction logs. Never delete originals and claim “everything was normalized.”

### 3.3. Summary Reports Must Be Identifiable Snapshots

Live dashboards shift whenever reviewers update states. When reporting figures for an audit at a release milestone, capture a snapshot/record including:

- UTC date and covered time window;
- participating commit/deploy/run IDs;
- applied filters/taxonomy and finding-merging rules;
- scanner health and incomplete runs;
- coverage ratios in explicitly defined units;
- reviewers, decisions, and evidence references;
- version of the summary itself.

Never use today's live table as proof of **exact figures from three months ago** without preserved snapshots or full history.

## 4. Minimum Dossier for Each Scan Run

Every run needs a **stable, unique run ID** linking its artifacts. Run IDs can combine CI job ID with project/release; never include passwords, tokens, or personal data.

### 4.1. Scan Provenance: Fields to Capture

| Field | Illustrative Example | Purpose |
| --- | --- | --- |
| `run_id` | `devsecops-2026-demo-042` | Correlates all artifacts from one run |
| `service / owner` | `orders-api / security-review-team` | Establishes accountability |
| `source_commit` | `<full-commit-sha>` | Identifies analyzed source |
| `build / image digest` | `<artifact-id / immutable-digest>` | Ties DAST to exact deployed artifact |
| `environment` | `staging-isolated` | Avoids confusion with production |
| `started_at / ended_at` | UTC in ISO 8601 | Aligns logs and change timestamps |
| `tool / version` | Semgrep, CodeQL, ZAP and installed versions | Reproduces tool behavior |
| `ruleset / query pack` | Version/pin/digest | Reproduces detection logic |
| `config / profile` | Path and digest of exact config used | Tracks exclusions, scope, scan mode |
| `scope / exclusions` | Repos, modules, hosts, methods, APIs | Explains what was and was not tested |
| `auth / roles` | Test account/role/tenant aliases, **no tokens** | Evaluates coverage |
| `health / completeness` | PASS/FAIL + reason | Separates healthy scans from broken ones |
| `CI executor` | Pipeline/job ID, runner image ID | Traces execution infrastructure |
| `manifest_id` | Dossier ID with file hashes | Verifies artifact contents |

Not every tool emits every field. When missing, record **UNKNOWN/NOT_CAPTURED** with the reason—never invent versions or assume defaults.

### 4.2. Distinguishing SAST and DAST Subjects

**Semgrep/CodeQL** typically analyze source at **a commit**, with defined files, languages, builds/extractors, rulesets, and path exclusions. A CodeQL database built from another commit yields results misaligned with the target artifact.

**ZAP** interacts with a **deployed service** via URLs/hosts, roles, cookies/sessions, workflows, fixture state, and proxy configurations. A Git commit expresses intent; without verifying the container/image/deployment ID, **you cannot prove** ZAP scanned the build from that commit.

### 4.3. Example Run Manifest (Not a Real Executed File)

```yaml
schema_version: "audit-bundle-v1"       # Illustrative internal convention
run_id: "devsecops-2026-demo-042"
service: "orders-api"
environment: "staging-isolated"
source_commit: "<full-commit-sha>"
deployed_artifact: "<verified-image-digest>"
started_at_utc: "2026-12-07T01:10:00Z"
ended_at_utc: "2026-12-07T01:18:00Z"
scope:
  code_modules: ["service/orders"]
  approved_hosts: ["orders.staging.example.test"]
  api_roles: ["guest-test", "customer-a-test"]
  exclusions: ["external-idp", "real-payment"]
scanners:
  - name: "Semgrep"
    version: "<captured-version>"
    config_digest: "<sha256-from-actual-config>"
  - name: "CodeQL"
    version: "<captured-version>"
    query_pack_ref: "<exact-pack-version-or-digest>"
  - name: "OWASP ZAP"
    version: "<captured-version>"
    scan_profile_digest: "<sha256-from-actual-profile>"
completion:
  source_scan: "PASS"
  dast_auth_canary: "PASS"
  dast_protected_routes: "7/9"
  disposition: "PARTIAL_COVERAGE"
evidence_manifest: "manifest-of-files.yml"
```

Timestamps, ratios, IDs, and results above are **hypothetical structural illustrations**, not proof a live job executed. Manifests also require access controls, signatures/trusted anchors when policy mandates, and hashes of **each raw artifact**.

### 4.4. Which Timestamps Should Be Recorded?

Capture **overall pipeline start/end**, **per-scanner execution start/end**, **when ZAP actively sent requests**, **auth expiry/refresh points**, **report generation time**, and **reviewer sign-off time**.

Prefer UTC ISO 8601 with explicit offsets and clock synchronization across runners/targets. Unsynchronized clocks or file copies across servers distort event ordering; **filesystem modified timestamps alone are not reliable historical proof**.

## 5. Which Artifacts Should Be Retained per Tool?

### 5.1. Semgrep

| Artifact | What to Retain | Blind Spots |
| --- | --- | --- |
| Raw JSON | Findings, rule IDs, paths/regions, messages, and version-specific metadata | Does not prove all rules/files ran without run context |
| Scanner version + pinned config/rules | Engine and rule semantics | Remote rules can drift unless pinned |
| Execution summary/logs | Exit code, parse errors, timeouts, skipped files, config errors | Logs may contain sensitive paths/details |
| Source commit & scope | Exact code analyzed and exclusions | Says nothing about runtime reachability |

**Illustrative command** on a lab repo with prepared rules:

```bash
# Write JSON to a protected temporary area; never auto-publish raw output.
semgrep scan --config .semgrep/security.yml \
  --json --output semgrep.raw.json .
```

Not executed in this lesson. Record **Semgrep version, config, and exit-status capture**. Pipelines configure varying failure thresholds; never assume exit code 0 means “zero findings” or non-zero always means system failure.

### 5.2. CodeQL

A CodeQL workflow produces SARIF after extracting a database/source. Retain:

- **Raw SARIF** exactly as emitted by the engine, without editing findings inside it;
- CLI version, query pack version/lockfile, category, query suite;
- database/extraction metadata, languages, build mode, and extraction outcomes;
- source commit, repo, build/runner image, and exclusions;
- secret-sanitized stdout/stderr/exit status;
- if needed for reproduction, database identifiers or build artifacts per policy—**never retain source-laden databases indefinitely by default**.

Example using a CodeQL database **already created from the exact commit**, parameterized per project:

```bash
# Illustrative example; pack must exist and be pinned to an exact version.
codeql database analyze ./codeql-db \
  ./queries/security-suite.qls \
  --format=sarif-latest \
  --output=codeql.raw.sarif
```

Names `./codeql-db` and `./queries/security-suite.qls` are examples only. Never treat SARIF as valid if `database analyze` failed, the build omitted code, or only partial modules were extracted.

### 5.3. What SARIF Does and Does Not Contain

SARIF (Static Analysis Results Interchange Format) is a common interchange format for analysis results. Documents can carry `runs`, `tool.driver`, `rules`, `results`, `locations`, `codeFlows`, and other metadata depending on tool/schema. Scanners do not populate identical fields.

Minimal structural example for reading, **not a complete valid SARIF file**:

```json
{
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "Example Static Analyzer",
          "version": "captured-at-runtime"
        }
      },
      "results": [
        {
          "ruleId": "example/security-rule",
          "message": {
            "text": "Review the input-to-sink path"
          },
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "src/example/Example.java"
                }
              }
            }
          ]
        }
      ]
    }
  ]
}
```

When analyzing SARIF, never infer `result.level=error` equals **high exploitability**, nor `results: []` equals “all code paths fully analyzed.” Check tool execution, extraction, query packs, and scope. Fields like fingerprints/flows appear only when emitted by the tool.

### 5.4. OWASP ZAP

ZAP exports reports in multiple formats depending on version/add-ons/profiles (e.g., HTML, JSON, XML), alongside History, Sites, alert metadata, or session artifacts. Retain at minimum:

- original report generated by **the actual job**, noting format, template, and version;
- scan plan/context/user/URL scope, exclusions, auth method, passive/active modes;
- job start/end, scanner health, API/crawler errors, rate/timeout/stop conditions;
- auth canaries, response Content-Types, and proof requests did not bounce to login;
- coverage: hosts, methods, routes, roles, tenants, fixture states tested;
- triage records with **sensitive URIs/queries/headers/bodies redacted**, keeping raw HTTP sessions only when strictly necessary and authorized.

**ZAP sessions/HARs can be riskier than summary reports** because they contain full requests/responses, cookies, bearer tokens, form inputs, and user data. Never retain every ZAP session in general artifact stores by default.

### 5.5. CI/CD and Application Logs

CI logs prove which steps passed/failed, gate evaluations, and runner versions. Application/APM logs prove requests reached handlers or databases. Correlating them requires **run IDs, request/trace IDs, timestamps, environments, and routes**.

Do not dump entire production access logs into audit bundles. Store **references to access-controlled log stores** or minimal redacted excerpts; keep raw operational logs under their own retention policies.

## 6. Storage Layout: Clear Provenance, Low Confusion, Tamper-Evident

### 6.1. Illustrative Directory Structure

```text
security-evidence/
  orders-api/
    release-2026-12-demo/
      run-devsecops-042/
        provenance/
          run-metadata.yml
          scanner-versions.json
          approved-scope.yml
        raw-restricted/
          semgrep.raw.json
          codeql.raw.sarif
          zap.raw.json
          scanner-execution.log
        derived-redacted/
          normalized-findings.json
          coverage-summary.json
          selected-traces.redacted.json
        reviews/
          triage-decisions.jsonl
          exception-approvals.jsonl
        summary/
          release-security-summary.md
          evidence-index.json
        manifest-of-files.yml
```

This is strictly an **example layout**, not pre-existing folders/files. With object storage, map to corresponding key prefixes and explicit per-prefix/bucket permissions. **Never rely on a folder name like `raw-restricted` as your sole protection**; enforce real ACLs, encryption, access logs, and retention policies.

### 6.2. Naming and Identification Principles

Filenames should convey **tool, data type, run ID, and raw vs derived status** as needed. Avoid pointing audit references at mutable names like `report-latest.json` that get overwritten on re-runs. Never put real customer names, emails, PII-laden tickets, or tokens into file paths.

Ticket/dashboard links should point to **immutable evidence objects/versions or run IDs**, never mutable “latest” paths. When emitting redacted reports, create a new object with `derived_from` pointing to the raw digest; never silently edit raw files in place.

### 6.3. Separating Storage Zones by Sensitivity

| Zone | Who Needs Access? | Typical Contents |
| --- | --- | --- |
| **Raw restricted** | Authorized scanner ops / investigators | Raw SARIF, JSON, ZAP sessions, runner logs |
| **Sanitized technical evidence** | Developers, security reviewers, owners | Rule IDs, code paths, trace IDs, secret-redacted requests/responses |
| **Workflow/decision records** | Reviewers, risk approvers, auditors | Finding states, rationales, approvals, expirations |
| **Management summary** | Managers, release owners, relevant auditors | Scope, coverage, finding trends, decisions, gaps |

Access must follow **need-to-know**, not letting every project contributor download full HTTP traffic or database extractions. Being labeled a “security report” does not make a file safe for broad sharing.

## 7. Artifact Integrity: Hashes, Manifests, and Origin Verification

### 7.1. What Does SHA-256 Prove?

A cryptographic hash like **SHA-256** checks whether **the exact byte contents of a file** match a previously recorded value. Changing even a single byte in a report alters the digest.

POSIX example with `sha256sum`:

```bash
# Example only inside an authorized lab store.
sha256sum -- semgrep.raw.json
sha256sum -- codeql.raw.sarif
sha256sum -- zap.raw.json
```

Windows PowerShell example:

```powershell
Get-FileHash -LiteralPath '.\semgrep.raw.json' -Algorithm SHA256
Get-FileHash -LiteralPath '.\codeql.raw.sarif' -Algorithm SHA256
Get-FileHash -LiteralPath '.\zap.raw.json' -Algorithm SHA256
```

Compute digests from the **actual bytes written** after scanners finish—never copy synthetic digests from examples. Re-verify after transferring files to destination storage to catch unintended alteration. If pipelines compress, re-encode, or convert line endings, **digests of transformed bytes will differ**; explicitly record which **representation** a hash covers.

### 7.2. Digests Alone Do Not Authenticate Who Created a File

**A hash is not a digital signature and does not prove origin.** Anyone able to modify both a report and its hash file can update both simultaneously. Stronger assurance requires:

- computing digests at a trusted collection boundary;
- storing manifests under stricter write controls or **digitally signing manifests** per policy;
- managing signing keys outside untrusted repositories/PR runners;
- using object versioning, immutable retention / Object Lock / WORM where appropriate;
- logging reads, new writes, retention updates, and approvers;
- re-verifying signatures/digests upon export or handoff.

Never claim files are “impossible to alter” solely because an immutability flag is enabled: admin roles, retention settings, policy mutability, storage engines, and backup architectures all affect real guarantees. Auditors care about the **trust model**, not just feature buzzwords.

### 7.3. Example Per-File Manifest

```yaml
schema_version: "evidence-files-v1"
run_id: "devsecops-2026-demo-042"
generated_at_utc: "2026-12-07T01:20:00Z"
files:
  - id: "raw-semgrep"
    relative_path: "raw-restricted/semgrep.raw.json"
    content_type: "application/json"
    size_bytes: "<actual-size-in-bytes>"
    sha256: "<digest-calculated-from-original-file>"
    producer: "semgrep-job"
    classification: "restricted"
  - id: "raw-codeql"
    relative_path: "raw-restricted/codeql.raw.sarif"
    content_type: "application/sarif+json"
    size_bytes: "<actual-size-in-bytes>"
    sha256: "<digest-calculated-from-original-file>"
    producer: "codeql-job"
    classification: "restricted"
  - id: "derived-findings"
    relative_path: "derived-redacted/normalized-findings.json"
    size_bytes: "<actual-size-in-bytes>"
    sha256: "<digest-calculated-from-derived-file>"
    derived_from: ["raw-semgrep", "raw-codeql"]
    transformer_version: "<normalizer-commit-or-version>"
    classification: "internal"
attestation:
  method: "<approved-signing-or-trusted-manifest-storage>"
  verification_reference: "<reference-not-a-secret>"
```

This is an **illustrative internal structure**: verify exact field names and MIME types against real artifacts and enterprise standards. A manifest containing `sha256: "<...>"` **carries no verification value** until populated with real digests bound to a trusted origin.

### 7.4. When Should Hashes Be Computed?

Typical order:

1. Scanner finishes or stops, **closes output files**, and records run status.
2. Scan for unexpected sensitive data to decide whether **raw files may be retained** or quarantined.
3. Compute raw byte hashes/sizes at collection time.
4. Upload raw artifacts to the restricted store and verify hashes at destination.
5. Produce **separate derived/redacted files**, compute their new hashes, and record `derived_from`.
6. Build/sign manifest or record attestation per approved architecture.
7. Feed findings into triage workflows; record all interpretation updates as **new events**.
8. When exporting evidence, verify digests/signatures and log who accessed it and why.

If a raw file leaks an active secret, **prioritize access lockdown and secret revocation per incident response**, rather than leaving a dangerous file widely readable just to preserve hashes. Retention/quarantine/deletion in leaks follows incident response and privacy policies.

## 8. Chain of Custody: History of Creation, Handoff, and Usage

A **chain of custody** means more than “the file is unmodified.” It records **which person or process** created/collected, transferred, viewed, exported, analyzed, and approved conclusions, with identities and timestamps at each step.

### 8.1. Operational Sequence

```mermaid
sequenceDiagram
    participant C as CI Runner
    participant S as Scanner
    participant V as Evidence Collector
    participant O as Restricted Object Store
    participant R as Security Reviewer
    participant A as Auditor
    C->>S: Execute pinned scan on approved target
    S-->>V: Final raw output + exit state
    V->>V: Record version, scope, hash and size
    V->>O: Store restricted original + manifest
    O-->>V: Immutable/versioned object reference
    V-->>R: Redacted report + evidence refs
    R->>O: Read only when authorized
    R->>R: Append triage decision with rationale
    R-->>A: Point-in-time summary + references
    A->>O: Verify integrity and access trail if permitted
```

### 8.2. What Should an Audit Trail Event Contain?

```json
{
  "event_id": "evt-demo-001",
  "run_id": "devsecops-2026-demo-042",
  "timestamp_utc": "2026-12-07T02:00:00Z",
  "actor_type": "human-reviewer",
  "actor_ref": "reviewer-role-01",
  "action": "finding.triage",
  "finding_id": "finding-demo-007",
  "previous_status": "NEEDS_REVIEW",
  "new_status": "CONFIRMED",
  "reason_ref": "review-note-demo-007",
  "evidence_refs": [
    "raw-codeql",
    "source-commit-example",
    "integration-test-example"
  ]
}
```

This is a **hypothetical event**, not a live log entry. Strong audit trails rely on **append-only logs or object versioning**, strict write permissions, tamper detection, and consistent actor IDs. Shared reports may pseudonymize `actor_ref` per policy, while internal records preserve full accountability.

### 8.3. Never Rewrite History When Conclusions Change

A reviewer may move a finding from `NEEDS_REVIEW` to `FALSE_POSITIVE` upon seeing proper parameter binding, or from `FALSE_POSITIVE` to `CONFIRMED` upon uncovering another wrapper. **Never delete prior events to show only the final status.**

Example:

```text
T1: Scanner reported SQL injection hypothesis
T2: Reviewer marked NEEDS_REVIEW; sink not reached in DAST
T3: Source review found dynamic SQL concatenation -> CONFIRMED
T4: Fix commit merged
T5: SAST + authorized regression tests passed -> VERIFIED_FIXED
```

Milestones T1–T5 create an **auditable narrative**, whereas a lone spreadsheet cell reading “Fixed” cannot explain how the decision was reached.

### 8.4. Independence Between Producer and Reviewer

If the same scanner/CI job can generate reports, **overwrite/delete all artifacts, and sign off on behalf of reviewers**, tamper resistance is weak. Separate roles:

- **producer:** writes new outputs to an ingest boundary;
- **evidence service:** hashes, versions, and stores securely;
- **reviewer:** reads required data, appends decision events;
- **approver:** approves risks/exceptions per authority;
- **auditor:** read-only within audit scope.

Smaller teams may share roles, yet still require **role separation, audit logs, and independent approval for high-impact risk decisions**. Not every report view needs dual sign-off; scale controls to risk and policy.

## 9. Protecting Sensitive Data Before Storage and Sharing

### 9.1. Data That Accidentally Creeps Into Reports

| Data | Typical Source | Exposure Risk |
| --- | --- | --- |
| Session cookies, JWTs, API keys | ZAP History, HAR, verbose curl, pipeline env dumps | Unauthorized access while still valid |
| Passwords / OTPs / reset tokens | Request bodies, query strings, test emails, stack traces | Account takeover or modification within token scope |
| Personal data (PII) | JSON responses, DB fixtures, screenshots | Privacy/policy violations |
| Sensitive source code | SARIF snippets, CodeQL DBs, Semgrep excerpts | Exposes proprietary logic and embedded secrets |
| Internal hostnames / paths | Error logs, HTTP headers, APM | Exposes architecture and operational details |
| HTML / JavaScript content | ZAP HTML reports or captured HTTP bodies | Untrusted script execution when opening reports |
| Business records | SQL logs, file uploads, API outputs | Proprietary asset or confidential data leaks |

Never make full ZAP sessions/HARs a **default attachment on every pull request**, especially public PRs or repositories with untrusted contributors.

### 9.2. Prefer Minimizing Collection at the Source

Safer workflow:

1. Use **staging and synthetic data**; never capture real user traffic without explicit basis and authorization.
2. Scope routes, HTTP methods, and test accounts to reduce sensitive payloads.
3. Never leave verbose/env-dump debugging enabled in regular runs.
4. Never pass secrets via CLI arguments or URLs when secret stores are available.
5. Where feasible, log only **request ID, method, normalized route, status, and rule ID**, omitting bodies.
6. When full requests/responses are needed for triage, capture into a **restricted zone** with short retention and tight controls.

**Minimizing collection differs from erasing audit trails.** Keep sufficient metadata and proof, choosing the least intrusive way to verify hypotheses.

### 9.3. Redaction Is Verifiable Data Transformation

For broader internal sharing, redact:

```text
Authorization: Bearer [REDACTED]
Cookie: SESSION=[REDACTED]
Set-Cookie: SESSION=[REDACTED]; Secure; HttpOnly
GET /api/orders/{test-id}?token=[REDACTED]
Test actor: customer-a-test
Finding: rule/sql-injection-example
Evidence ref: restricted://run-042/artifact-017
```

Keep **non-sensitive attributes needed for reasoning**, such as cookie presence, `SameSite`, `Secure`, `HttpOnly`, status, field names, and token types; mask **values**. Occasionally even hostnames, paths, query keys, or usernames are sensitive and need stricter restriction.

Never rely solely on a regex stripping the word `password` and declare reports clean. Secrets hide in percent-encoded URLs, nested JSON fields, Base64, multipart forms, HTML, exception logs, env dumps, custom headers, and response bodies. Combine **schema-aware redaction, secret scanning, sample checks, and reviews** for high-risk artifacts.

### 9.4. Preserving Proof When Redacting Content

Retain:

- **raw digest** and object ID in the restricted zone;
- **derived digest**, redaction method, transformer version, and timestamp;
- role-appropriate redacted reports;
- request/trace IDs or synthetic fixture IDs for cross-checking;
- an authorized workflow for reviewers to **inspect raw** when necessary, rather than pasting raw into every ticket.

A redacted copy often **no longer holds enough data for outsiders to replay exact requests**. That is intentional protection; audits verify raw access through authorized personnel rather than publishing live tokens so anyone can replay them.

### 9.5. When a Secret Leaks Inside an Artifact

Prioritize **quarantining the artifact, blocking unnecessary access, revoking/rotating affected secrets, and executing incident response**. Audit copies across artifact stores, CI logs, tickets, chat notifications, and backups per policy.

Never just “replace the token with `[REDACTED]` in a newer report” and forget distributed raw copies or logs. Nor unilaterally wipe forensic logs needed for an incident; retention/isolation/deletion decisions must follow organizational security, privacy, and legal policies.

## 10. Access Control, Encryption, Retention, and Disposal

### 10.1. Least Privilege and Access Auditing

| Role | Typical Need | Access Boundaries |
| --- | --- | --- |
| Scanner runner | Write artifacts for its own run | Cannot read raw outputs across projects or delete history |
| Developer | Read relevant findings/code evidence to fix | Does not receive unnecessary raw tokens/HTTP sessions |
| Security reviewer | Inspect technical evidence, triage | Raw access logged with justification when needed |
| Risk approver | Review scope, impact, risk/exception rationale | No need for raw write/modify permissions |
| Auditor | Inspect snapshots, manifests, and scoped evidence | Read-only; raw access only per approval |
| Retention operator | Execute lifecycle policies | Cannot alter findings or conclusions |

Sensitive raw reads may require logging **who, when, which object, and approval/purpose**. Protect access logs themselves, as they contain user identities and operational metadata.

### 10.2. Encryption in Transit and at Rest

Transfer artifacts over protected channels (HTTPS/TLS or equivalent internal transport) and **encrypt at rest** per organizational standards. Manage encryption keys outside untrusted sources with rotation, backup/recovery, and access policies.

Encryption does not replace RBAC or content inspection: anyone holding broad decryption rights can still download a session-filled HAR. Conversely, a digitally signed manifest **does not encrypt** data. Integrity, authenticity, confidentiality, and availability are distinct properties.

### 10.3. Retention by Data Class and Purpose

There is no universal “keep SARIF/ZAP for X days” rule across all organizations. Retention schedules depend on **enterprise policy, contracts, applicable legal obligations, data classification, audit requirements, and storage risk/cost**.

| Data Type | How Retention Is Determined | Notes |
| --- | --- | --- |
| Raw HTTP traffic / ZAP sessions | Specific investigation need and high sensitivity | Usually tightly bounded; never keep longer than necessary |
| Raw Semgrep/CodeQL reports | Release/audit history, source sensitivity | May include source snippets and paths |
| Metadata / manifests / digests | Audit traceability requirements | Can often outlive raw traffic if policy permits |
| Triage decisions / exception approvals | Finding lifecycle and accountability window | Must preserve approval history, rationale, and expiry |
| Aggregate summaries | Reporting periods and audit needs | Prefer minimized/de-sensitized data |
| CI runner logs | Debugging, forensics, privacy | Do not mirror indefinitely by default |

For instance, an **illustrative non-prescriptive policy** might expire raw HTTP captures sooner than manifests and summaries; once raw expires on schedule, the audit summary records **raw evidence expired under policy X**, rather than pointing to broken links as if raw still existed.

### 10.4. Legal Holds, Incidents, and Retention Exceptions

During disputes, investigations, or other obligations, organizations may **suspend deletion** for specific records under proper authorization. Track holds via case ID, decision-maker, scope, review date, and access controls. Never let users arbitrarily toggle “keep forever” without justification/approval.

Conversely, privacy/data minimization may require early deletion of unnecessary records. Establish procedures resolving conflicts between standard retention, legal holds, and deletion requests—never using “immutability” as a blanket excuse to ignore valid data obligations.

### 10.5. Ensuring Deletion Lifecycles Actually Take Effect

A TTL policy is only meaningful if you know it covers:

- object versions and replicas/copies;
- backups/snapshots;
- CI artifact caches and runner workspaces;
- logs and search indexes;
- ticket attachments and email exports;
- derived copies holding linkable raw data.

Upon disposal, log **policy name, batch/run IDs, timestamp, status, and executing actor/system**. If storage enforces immutable retention, handle lifecycle per configured rules rather than attempting unauthorized bypasses or deletions.

## 11. Recording Triage Without Distorting Original Results

### 11.1. Separating Scanner Status from Finding Status

**Run statuses** may include `COMPLETED`, `PARTIAL`, `FAILED`, `ABORTED_HEALTH`, or `NOT_EXECUTED`. **Finding statuses** may include `UNTRIAGED`, `NEEDS_REVIEW`, `CONFIRMED`, `FALSE_POSITIVE`, `NOT_APPLICABLE`, `ACCEPTED_RISK`, `FIXED_PENDING_VERIFICATION`, or `VERIFIED_FIXED`.

Never collapse “scan failed to run” into a false-positive finding. **Accepted risk** means acknowledging a real risk with conditions/approval; it never means the vulnerability is unreal. **Fixed** claims a code/config change; **verified fixed** requires verification proof on the matching build.

### 11.2. Auditable Workflow

```mermaid
flowchart TD
    A[Raw finding from run] --> B[Stable finding ID + source reference]
    B --> C[UNTRIAGED]
    C --> D{Reviewer verifies hypothesis?}
    D -->|Insufficient proof| R[NEEDS_REVIEW + gap/owner]
    D -->|Refuted with basis| FP[FALSE_POSITIVE + evidence]
    D -->|Inapplicable with basis| NA[NOT_APPLICABLE + scope reason]
    D -->|Confirmed| E[CONFIRMED]
    E --> F{How to handle?}
    F -->|Fix| G[FIXED_PENDING_VERIFICATION]
    F -->|Approved exception| H[ACCEPTED_RISK + expiry]
    G --> I[Retest on exact build/scope]
    I -->|PASS| J[VERIFIED_FIXED + evidence]
    I -->|FAIL/incomplete| R
    H --> K[Review / expiry monitoring]
```

This workflow is an **illustrative convention**. Organizations may adopt different status names, yet must preserve decisions, timestamps, and source evidence so auditors can separate **resolved**, **pending**, and **accepted**.

### 11.3. Finding Record Linking Multiple Runs

A finding record should capture:

```yaml
finding_id: "finding-demo-007"
first_seen_run: "devsecops-2026-demo-042"
source_references:
  - artifact_id: "raw-codeql"
    rule_id: "example/sql-injection-rule"
    location: "src/example/Example.java"
  - artifact_id: "raw-zap"
    alert_reference: "<reference-if-present>"
scope:
  affected_service: "orders-api"
  build_or_commit: "<verified-target>"
status: "CONFIRMED"
confidence: "HIGH"
severity: "to-be-reviewed-separately"
decision:
  reviewer_ref: "reviewer-role-01"
  rationale_ref: "review-note-demo-007"
  decided_at_utc: "2026-12-07T02:00:00Z"
remediation:
  owner: "orders-team"
  change_ref: "<fix-commit>"
  retest_ref: "<retest-run-id>"
```

This is a hypothetical summary and does not replace original **rule/line/flow/request** provenance in raw files. `confidence: HIGH` here reflects an **internally defined organizational scale**; never attribute it to a scanner unless the tool defines the exact same concept.

### 11.4. Recording False Positives So Others Can Audit Them

A **false positive** decision should document:

1. Exact rule/hypothesis.
2. Steps along source→sink or request→backend.
3. Which barrier refuted the hypothesis (e.g., SQL bind parameters, output encoding, authorization)—confirming **actual implementation**, not just function names.
4. Code/test evidence, commit/ruleset revision, and conclusion scope.
5. Reviewer/timestamp and conditions that trigger reopening upon code/policy changes.

For example, “Semgrep flagged SQL injection, yet code at the sink uses placeholders and proper driver value binding” is evidence-backed FP. “ZAP found nothing so Semgrep is wrong” is **insufficient**, especially if ZAP lacked sessions or fixtures.

### 11.5. Accepted Risk Needs Approval, Expiration, and Compensating Controls

Never treat `ACCEPTED_RISK` as an arbitrary label applied by the code author. Records should cite **scope, finding, impact, rationale for deferring fix, compensating controls, authorized approver, approval date, review/expiry date, and reopen triggers**. Where policy requires separation between author and approver, enforce it in the workflow.

When exceptions expire or scope shifts, re-review; never let exceptions become permanent blanket suppressions for an entire rule ID.

## 12. Baselines, Deduplication, and Trend History

### 12.1. Cross-Run Comparisons Must Share Context

Before reporting “findings decreased,” verify both runs match on:

- repository/module and commit or scope of code changes;
- scanner versions, rulepacks/query suites, or config edits;
- scan modes, exclusions, and extracted languages;
- DAST host/build, user/role/tenant, fixtures, and auth canaries;
- identical severity, fingerprint, and deduplication logic.

If run A scanned 100 modules while run B scanned 40, “60% fewer alerts” may reflect **lost coverage**, not improved code security. Summaries must document methodology shifts.

### 12.2. One Finding Can Appear Across Multiple Tools

A risky SQL route may trigger both Semgrep and CodeQL, alongside a ZAP alert pointing to the same cause. Three alerts **do not automatically mean three independent vulnerabilities**. When grouping, inspect **root cause/sink, source locations, affected build, and runtime evidence**.

Never delete the three raw records; instead create **one logical finding** linking all three sources while preserving every tool-native ID. When using scanner fingerprints, remember they shift on file renames, line edits, and rule upgrades; never treat them as immutable global keys.

### 12.3. Classifying Changes Across Runs

| Change Type | Meaning | Required Evidence |
| --- | --- | --- |
| **New** | Appeared in later run without matching baseline per policy | Matched coverage/ruleset, or note differences |
| **Unchanged/open** | Finding persists | Link new run and code version |
| **No longer detected** | Rule stopped alerting | **Insufficient** for verified fixed if scanner/coverage changed |
| **Fixed and verified** | Changes and appropriate tests confirm remediation | Fix commit + retest and controls |
| **Suppressed with rationale** | Hidden from gates per policy | Approver, rationale, scope, and expiry |
| **Lost coverage** | Re-run missed the path or dropped rules/modules | Incomplete run/gap; never count as risk reduction |

“No longer seen” differs from “fixed” and “proven safe.” This distinction is essential when auditing security posture trends.

### 12.4. Aggregation Quality Depends on Taxonomy

Do not sum raw severities from Semgrep, CodeQL, and ZAP into a single score when they use incompatible scales. Maintain a versioned **internal mapping policy** while preserving **tool-native severity/priority** for traceability. An alert can carry **high confidence yet low severity**, or high risk awaiting runtime proof.

### 12.5. False Negatives Differ from Coverage Gaps

A **false negative** occurs when a verified weakness exists, yet a detection method missed it under conditions it was expected to evaluate. For instance, integration tests and code review confirm untrusted input enters SQL text along a reachable branch, yet the SAST rule expected to catch that pattern stayed silent; retain **rule version, scope, source-to-sink evidence, parser/extraction status, and comparison context** to analyze detector gaps.

Conversely, if CodeQL failed to extract a module or ZAP redirected to login before reaching the SQL branch, the immediate verdict is **ANALYSIS_INCOMPLETE/COVERAGE_GAP**, not proof a specific bug bypassed the detector. Separating these in audit records tells teams when to **improve rules/queries/oracles** vs when to **fix configs, sessions, fixtures, or scan scope**.

## 13. Writing Audit Summaries with Explicit Evidence and Limitations

A strong summary helps readers decide whether to **approve release, delay, fix bugs, or conditionally accept risk**, while enabling drill-down to raw artifacts without forcing managers to read thousands of lines of JSON.

### 13.1. Suggested Summary Structure

| Section | Question Answered | What to Avoid |
| --- | --- | --- |
| **Executive summary** | Key findings and who must approve decisions? | Writing “app secure” based on 0 alerts |
| **Scope & provenance** | Which build, commit, environment, tool versions, rulesets, and exclusions? | Mixing staging/prod or multiple commits silently |
| **Scan validity** | Did all tools actually run cleanly? Any extraction/auth/health errors? | Treating scanner exit code as full PASS proof |
| **Coverage** | Were planned modules, endpoints/roles/sinks reached? | Reporting percentages without denominators |
| **Findings** | Confirmed/open, needs review, false positive, accepted risk, verified fixed? | Counting duplicate alerts as independent risks |
| **Changes** | What changed vs prior baseline, and is it comparable? | Claiming progress when ruleset/scope shrank |
| **Remediation & exceptions** | Owners, due dates, exceptions, approvers, review dates? | Using “accepted” without sign-off to hide bugs |
| **Evidence index** | Where are raw/derived/manifest/approval records, and who may access? | Attaching raw tokens/cookies to PDFs or emails |
| **Residual uncertainty** | What remains unscanned, unverified, or uncleaned? | Burying gaps in tiny appendices |

### 13.2. Example Summary for a Hypothetical Release

**Note:** All metrics below are synthetic learning data, not real scan results.

```markdown
# DevSecOps Security Evidence Summary

Report snapshot: release-demo-2026-12 / revision 1
Prepared at (UTC): 2026-12-07T04:00:00Z
Service: orders-api
Source commit: <full-commit-sha>
DAST deployment: <verified-image-digest>
Environment: staging-isolated
Approved test scope: service/orders + two staging API hosts

## Scanner execution
| Tool | Technical status | Security result | Coverage note |
| --- | --- | --- | --- |
| Semgrep | Completed | 4 raw alerts | 1 module excluded by policy |
| CodeQL | Completed | 3 raw alerts | Java build extraction verified |
| ZAP | Partial | 1 raw alert | 7/9 protected routes verified |

## Triage snapshot
- 2 logical findings confirmed; review and fix assigned.
- 1 finding needs review; evidence collection in progress.
- 1 false positive with code/driver justification.
- 0 accepted risks without documented approval.
- 2 protected routes not tested (authentication context failure).

## Decision
Release status: NEEDS_SECURITY_REVIEW
Not a statement that the application is vulnerability-free.
Decision owner: <designated-approver>
Next checkpoint: <approved-date>

## Evidence references
- Raw scans: restricted://<run-id>/<artifact-IDs>
- Manifest and verification: restricted://<run-id>/manifest
- Triage decisions: internal://<finding-workflow-reference>
- Redacted technical evidence: internal://<sanitized-evidence-index>
```

In real reports, explicitly state how **4 raw Semgrep alerts + 3 raw CodeQL alerts + 1 raw ZAP alert** grouped into **logical findings**, the merge rules, and scope. Aggregate counts must be recomputable from raw + triage events as of the snapshot date.

### 13.3. Put Coverage Gaps on the Same Footing as Findings

A report with two confirmed findings and two untested routes must not hide those two routes in a vague footnote. Display **verified areas, unverified areas, and action plans**, especially when missing routes touch login, admin, payment sandboxes, or state-changing actions.

For example:

```text
Security findings confirmed: 2
DAST protected target coverage: 7/9 (role/state defined)
Missing: POST /orders/{id}/cancel as support-test
         GET /reports/{id} as customer-b-test
Reason: auth canary failed after session rotation
Action: fix session handling; rerun scoped tests before claiming coverage
```

**7/9 does not mean the app is 77.8% secure.** It is simply the proportion of **pre-defined test targets** properly reached; it still needs response/business-state/sink proof where required.

### 13.4. Verifying Traceability from Summary Back to Source

Every key figure or conclusion should point to an **evidence ID/run ID or versioned query**, for example:

- “Semgrep completed” → execution record and JSON file;
- “CodeQL Java extraction verified” → extraction/build record;
- “7/9 protected routes” → planned target list and positive/auth canaries;
- “False positive” → finding ID, source code, barrier, reviewer event;
- “Verified fixed” → fix commit, retest run, test assertions;
- “Accepted risk” → approval, policy ref, expiration date.

A generic hyperlink to the scanner dashboard homepage is insufficient; links must resolve to **specific artifacts or records**, with hashes/signatures protecting content at that point in time.

### 13.5. Different Audiences Need Different Detail

**Developers** need files, lines, rules, code flows, reproduction/test fixtures, and fix guidance. **Security reviewers** need hypotheses, barriers, confidence, severity, and evidence. **Release owners** need gate status, residual risk, and accountability. **Auditors** need provenance, retention/access policies, chain of custody, decision trails, and reproducibility.

Multiple views can render from **one underlying data model**, provided views never contradict each other. If an executive summary claims “resolved” while the workflow shows `FIXED_PENDING_VERIFICATION`, fix the reporting discrepancy before release.

## 14. Integrating Collection and Publication Into CI/CD

### 14.1. Checks Before Reporting Success

A CI quality gate should evaluate **two layers**:

- **Execution/artifact quality:** did scanners run, are outputs complete/parseable, are scope/ruleset/build recorded, were raw hashes verified, did sensitive data stay out of wrong channels, did cleanup finish?
- **Security outcomes:** how are findings triaged/prioritized, which risk levels block release, are exceptions valid, are any coverage gaps unaccepted?

Never let `|| true` convert a scanner error into “PASS” just to turn CI green. Parse errors, timeouts, or missing DBs must emit **ANALYSIS_INCOMPLETE**, never `results: []`.

### 14.2. Suggested Pipeline Flow

```mermaid
flowchart TD
    A[Commit / source revision] --> B[Run Semgrep and CodeQL on pinned scope]
    A --> C[Build + deploy isolated test artifact]
    C --> D[DAST preflight auth, health and fixture]
    D --> E{Preflight valid?}
    E -->|No| X[Skip active ZAP; record why]
    E -->|Yes| F[ZAP scan within approved scope and limits]
    B --> G[Collect raw outputs and execution status]
    X --> G
    F --> G
    G --> H[Classify secrets and store originals restricted]
    H --> I[Digest, manifest, verify object identity]
    I --> J[Redact / normalize with transformer version]
    J --> K[Coverage + findings + decision workflow]
    K --> L[Snapshot summary and evidence index]
    L --> M{Integrity + security policy gate}
    M -->|Pass| N[Publish protected reports]
    M -->|Fail/incomplete| O[Block claimed PASS; owner action]
```

A pipeline might allow passive public-route checks when protected-route auth preflight fails, provided the report explicitly notes **which part is valid**. Never let an auth failure trigger pointless active-scan flooding.

### 14.3. CI Pseudocode with Evidence-Preserving Gates

The snippet below is a **design sketch**, not runnable GitHub Actions/GitLab/Jenkins YAML. Scripts `./ci/...` **do not exist** in this repo:

```yaml
steps:
  - name: Resolve source/build and pin scanner versions
    run: ./ci/capture-build-and-tool-provenance.sh
  - name: Run Semgrep and store raw output in protected runner area
    run: ./ci/run-semgrep-audited.sh
  - name: Run CodeQL and store SARIF with extraction summary
    run: ./ci/run-codeql-audited.sh
  - name: Deploy authorized staging with synthetic fixtures
    run: ./ci/prepare-dast-fixtures.sh
  - name: Check DAST scope, health, roles and auth canaries
    run: ./ci/dast-preflight.sh
  - name: Run scoped ZAP profile or record explicit NO-GO
    run: ./ci/run-approved-zap-or-skip.sh
  - name: Collect scanner statuses and closed raw outputs
    run: ./ci/collect-evidence-raw.sh
  - name: Scan artifacts for sensitive data and classify
    run: ./ci/classify-security-evidence.sh
  - name: Verify hashes and upload to restricted evidence store
    run: ./ci/store-and-attest-evidence.sh
  - name: Produce sanitized findings, coverage and audit summary
    run: ./ci/generate-audit-summary.sh
  - name: Verify evidence references, integrity and security gate
    run: ./ci/verify-evidence-and-gate.sh
  - name: Cleanup credentials, fixtures and runner workspace
    run: ./ci/cleanup-security-test.sh
```

**Important:** in real CI, **diagnostics collection, secure raw upload, and cleanup** must run inside controlled `always()/finally/post` hooks even when scanners fail. Never upload partial files as complete originals: label them `PARTIAL_OUTPUT`, preserve error logs, and protect sensitive data. If artifacts cannot be collected/retained per policy, emit **EVIDENCE_CAPTURE_FAILED**—never claim audit readiness.

### 14.4. Do Not Upload Raw Outputs to Broadly Shared Artifacts

Many CI platforms offer convenient “upload artifact” steps; that does not mean those stores match the **sensitivity classification of a ZAP session or CodeQL DB**. Verify:

- who can view/download (including external collaborators/PR authors);
- whether artifacts are encrypted and retained per policy;
- whether download URLs leak via job logs/issues;
- whether object versioning/immutability is genuine;
- who is allowed to delete or edit retention;
- whether access/downloads are audit-logged;
- whether secret detection and review ran before publishing derived reports.

When scanning untrusted PRs, withhold restricted-storage credentials and signing keys from PR-executable code. Separate **isolated scan/build runners** from **trusted attestation/publication steps**, using short-lived scoped identities and egress controls.

### 14.5. Ensuring Valid Artifacts Even When Tools Report 0 Findings

A quality gate can require:

| Technical Check | Passes When | Never Do |
| --- | --- | --- |
| Output exists | Created by the right job with proper ID | Synthesize empty JSON on scanner error |
| Parseable | JSON/SARIF satisfies minimum schema | Check only non-empty file size |
| Version/source captured | Tool, rules, commit/build recorded | Record “latest” without exact version |
| Run completeness | Extraction/preflight/canary and completion evaluated | Treat exit code 0 as sufficient |
| Hash/manifest | Raw bytes match stored digest and trusted manifest | Let untrusted runners alter both reports and proofs |
| Secret handling | Raw goes to restricted store, derived controlled | Push HARs/cookies/tokens to broad logs/artifacts |
| Decision records | Owner/rationale on every suppression/acceptance | Delete original alerts on false positive |
| Retention/cleanup | Policy enforced, test accounts/data cleaned up | Keep sessions/tokens forever “for audit” |

### 14.6. Preserving Logs When Jobs Fail

Suppose ZAP stops after 20 minutes because the auth canary failed. Do not wipe those 20 minutes of data if policy permits keeping it, nor declare “complete.” Store:

```text
Run: devsecops-042
Scan mode: authenticated active DAST
Run state: ABORTED_AUTH
Start/stop time: captured in UTC
Valid coverage interval: T0–T1
Invalid/incomplete interval: T1–Tstop
Reason: /api/me returned unauthenticated response
Findings observed before T1: retained for review
Protected routes after T1: NOT_TESTED / INCOMPLETE
Artifact state: partial, securely stored with manifest
```

A finding observed prior to session loss may still be valid if supported by evidence. Yet **never assume** routes hit after losing the session were tested safely.

## 15. Verifying Bundles Before Handing Off to Auditors

An audit bundle can “look complete” yet hold unparseable files, missing manifest digests, broken ticket links, or leaked sensitive data. Run both **technical and governance checks** before handoff.

### 15.1. Verification Layers

1. **Inventory:** explicit artifact manifest and counts matching expected tools/runs in scope.
2. **Format:** valid JSON/SARIF; HTML/PDF reports open safely in isolated viewers; relative paths and schemas align.
3. **Completeness:** scanner run states, errors, coverage, auth canaries, and source/build metadata complete; partial files explicitly labeled.
4. **Integrity:** object hashes match manifest; signatures/attestations verified against trust roots if applicable.
5. **Provenance:** tool/ruleset/query-pack versions, commits, deployed artifacts, and profiles match actual job execution.
6. **Privacy:** proper classification, zero leaked secrets in derived summaries, raw links accessible only to authorized personnel.
7. **Decision trail:** finding statuses, reviewers/approvers, rationales, expirations, and retests all carry references.
8. **Retention:** object TTLs, exceptions/legal holds, and access logging operate per policy.
9. **Presentation:** executive summary avoids overclaiming; figures and denominators reconcile to raw/taxonomy.

### 15.2. Verifying SHA-256 Upon Receiving a Bundle

Checking a downloaded raw file obtained **via an authorized channel**:

```bash
# Reference value must come from a verified manifest, not from the suspect file.
sha256sum -- codeql.raw.sarif
```

Compare the computed digest against the manifest entry for **that exact object**. On mismatch:

- never edit the raw file just to “make hashes match”;
- determine whether it was the wrong version, transfer corruption, decompression, newline/encoding shift, or unauthorized tampering;
- quarantine the mismatched copy for investigation;
- verify provenance and manifest authenticity;
- notify the owner and classify **INTEGRITY_VERIFICATION_FAILED**—stop trusting that file as unaltered evidence.

A **matching** hash proves only that bytes match the recorded digest; it does not prove the tool scanned the right commit, user, or scope. Verify **provenance and completeness** independently.

### 15.3. Handling HTML and Active-Content Formats

HTML reports may embed text taken from HTTP responses or source files. When hosting inside an internal portal, treat them as **potentially untrusted input**, opening them via organization-approved sandboxing/isolation, CSP, and HTML sanitization so scripts inside reports cannot execute with admin portal privileges.

Avoid embedding raw HTML reports directly inside high-privilege dashboards. Exporting sanitized **derived JSON/summaries** for metrics is usually safer and easier to control.

### 15.4. Proving Retests Ran on the Exact Fixed Build

A ticket marked “fix deployed” needs:

- source fix commit;
- corresponding build/container digest;
- deployment environment and timestamp;
- retest run ID covering the key test cases;
- positive/negative tests and oracle verifying state;
- final result, reviewer, and remaining exceptions if any;
- check for regressions in other scopes.

If DAST retested a **pre-fix build** or failed authentication, “0 alerts” is insufficient to close the finding; prove the exact artifact and route reachability.

## 16. End-to-End Scenario: From “0 Alerts” to an Audit-Ready Dossier

### 16.1. Hypothetical Context

A team maintains a Java/Spring Boot orders service, running Semgrep and CodeQL on pull requests and ZAP in staging. Staging has `customer-a-test`, `customer-b-test`, and two synthetic orders. Initially, CI saves only a dashboard summary reading:

```text
SAST: OK
DAST: 0 alerts
Release security: PASS
```

This is a **hypothetical learning scenario**, not real project data.

### 16.2. Re-Investigating via Logs and Metadata

The reviewer recovers remaining records:

| Source | Observation in Example | Consequence |
| --- | --- | --- |
| Semgrep process | JSON had 2 alerts; file unattached to dashboard | “SAST OK” cannot mean zero issues |
| CodeQL | SARIF present; build extraction covered 1 of 2 expected modules | Incomplete coverage |
| ZAP History | After `/login` redirect, scanner repeatedly received 200 HTML | Protected routes untested |
| Authentication canary | `GET /api/me` returned 401 mid-scan | Run must be segmented by valid window |
| Initial summary | Omitted tools/rulesets/commits/roles/scan modes | Unusable as a complete audit record |

First **correct the interpretation**: the old “PASS” was an unsubstantiated summary, not formal proof the app lacked vulnerabilities. Keep the old snapshot and append a **historical addendum** rather than deleting it to cover up the initial mistake.

### 16.3. Restoring and Classifying the Record

In an authorized environment, the team:

1. **Freezes run IDs and surviving artifacts** without modifying raw JSON/SARIF/ZAP files.
2. Builds a manifest for existing files, explicitly listing **missing/uncollected artifacts**.
3. Verifies commits for Semgrep/CodeQL and staging build for ZAP.
4. Classifies CodeQL's 1/2 module extraction as **ANALYSIS_INCOMPLETE**.
5. Documents ZAP's missing authenticated coverage; refuses to apply `0 alerts` to protected routes.
6. Triages the 2 Semgrep alerts, checking source→sink/barriers and supporting evidence.
7. Issues a new summary revision with **UTC date, owner, retest plan, and explicit limitations**.
8. Fixes the pipeline so future runs capture metadata, artifacts, and quality gates before emitting PASS.

For missing raw files, **never regenerate files pretending they are raw outputs from the earlier run**. You may re-run on the same commit/build/fixtures if feasible and permitted, recording it explicitly as **a new run** with its own timestamp, tool versions, and environment.

### 16.4. Properly Designed Retest Run

After fixing the build/extractor and ZAP authentication:

```text
Run ID: devsecops-2026-demo-043 (new run)
Source commit: <same-or-new-commit-recorded-explicitly>
CodeQL extraction: verified both planned modules
Semgrep: completed with pinned local ruleset
DAST auth canary: PASS, expected subject/role/tenant
DAST protected route coverage: 9/9 planned, each with valid fixture
Findings: retained raw outputs; triage as separate workflow
Health and cleanup: PASS under stated policy
Evidence: manifest, digest verification and protected links
```

Even if retest `043` yields **0 DAST alerts**, the report may state only **“no matching alerts within the configured target/scope and checks in this run”**. Never claim the entire API is “unexploitable.”

### 16.5. What Makes the New Dossier More Trustworthy?

Not having more files, but:

- knowing exact **targets, tools, rules, and environments**;
- holding **proof that tools/extraction/auth/health actually ran**;
- **explicitly stating limitations** instead of hiding untested routes/modules;
- preserving **raw artifacts with digests**, shielded from triage edits;
- retaining **reviewer events, fix/retest evidence, and summary version history**;
- confining sensitive data to authorized zones with bounded lifetimes.

A concise summary linked cleanly to these records is far more useful than a gigabyte bucket lacking manifests or access controls.

## 17. Practical Exercises and Reference Answers

All scenarios below use **synthetic data** and require no scanning against unauthorized systems. Every answer should state **available evidence, unknowns, classification, and next actions**.

### Exercise 1. “0 Alerts” Without Execution Proof

A pipeline produces `codeql.raw.sarif` with `"results": []`. No database creation or extraction logs exist, query-pack version is unrecorded, and the job timed out before artifact upload.

**Question:** Can you mark CodeQL PASS and “no vulnerabilities”?

**Answer:** **No.** Evidence is insufficient that CodeQL analyzed the right build/modules, and the output may reflect an incomplete run. Classify **ANALYSIS_INCOMPLETE/EVIDENCE_CAPTURE_INCOMPLETE**, retain existing artifacts as `partial/unknown`, verify CLI/database/extraction/query packs, and re-run as planned. An empty `results` array does not prove coverage.

### Exercise 2. SARIF Modified After Archival

You have an original SARIF file in object storage with a SHA-256 digest recorded in the manifest at collection time. After downloading for audit handoff, the downloaded file's hash **mismatches** the verified digest.

**Question:** Should you edit a few characters so hashes match? What is your conclusion?

**Answer:** Never edit files to “make hashes match.” Flag **INTEGRITY_VERIFICATION_FAILED**; check for wrong version, transfer error, decompression, newline/encoding changes, or unauthorized modification; quarantine the mismatched file if needed and coordinate with the owner. Use the file as raw evidence only after resolving provenance and verifying the right digest.

### Exercise 3. Hashes Match Yet Manifest Shares Write Permissions

An untrusted CI job has write access to overwrite both `zap.raw.json` and `manifest.yml`, then recomputes SHA-256 and writes the new hash. Subsequent checks pass.

**Question:** Can you claim “evidence cannot be tampered with”?

**Answer:** No. A digest only verifies bytes **match a reference value**, not who authored the reference value. Establish stronger trust anchors: separate producer/storage/attestation permissions, sign manifests using keys absent from PR runners, enforce object versioning/immutable retention, and audit access. “Hash match” does not replace provenance and authenticity.

### Exercise 4. Semgrep and CodeQL Both Flag the Same SQL Path

Semgrep flags three alerts in the same helper; CodeQL flags one path from HTTP input to that helper. The reviewer confirms one root cause: concatenating input into SQL text.

**Question:** Does the summary have four vulnerabilities?

**Answer:** Do not automatically count four. Create **one logical finding** if all alerts genuinely share root cause, sink, and version, keeping **all four source references** and documenting merge rules. If Semgrep pointed to three independent callsites with differing impacts, classify appropriately instead of forcing a merge; base conclusions on real code, not raw report counts.

### Exercise 5. DAST “Saw No Bugs” Because Session Expired

ZAP exports JSON with 0 alerts. ZAP History shows after a certain timestamp, `GET /api/orders` turned into `302 /login → 200 HTML`. Auth canaries are missing from the report.

**Question:** What status must be recorded?

**Answer:** **AUTH_FAILURE/PARTIAL_COVERAGE**. Segment requests before vs after session loss to see which protected routes were actually tested. Never use 0 alerts to refute a SAST finding on a protected API. Fix session/Context handling and retest missing portions with matching fixtures and roles.

### Exercise 6. Raw Report Contains Session Cookies

A HAR/ZAP session in an internal artifact store contains live test login cookies; the download URL is readable by all contributors and was pasted into a ticket.

**Question:** Is generating a new redacted PDF enough?

**Answer:** Not yet. Immediately **restrict access to the raw artifact/download link**, audit copies and reads, revoke/rotate sessions per policy, run incident response if warranted, and secure original artifacts properly. A redacted report can be released after checks, yet **does not erase risk from copies already distributed**.

### Exercise 7. Finding Marked “Accepted Risk”

A developer moves a finding from `CONFIRMED` to `ACCEPTED_RISK` with no rationale, owner, or expiration. Later summaries count it as “resolved”.

**Question:** Is this process acceptable?

**Answer:** Insufficient evidence for risk acceptance. Require an **authorized approver, scope, impact, compensating controls, rationale, expiry, and review date**; append an event rather than deleting the original finding. In summaries, **accepted risk remains an open risk under exception**, never “verified fixed”.

### Exercise 8. Alert Count Dropped After Ruleset Change

Last month Semgrep scanned 50 modules yielding 180 alerts. This month shows 60 alerts, yet the new profile scanned only 20 modules, disabled several rules, and CodeQL extraction failed.

**Question:** Is claiming “67% fewer vulnerabilities” credible?

**Answer:** No. Scope, rulesets, and coverage differ, and alert counts do not equal independent vulnerabilities. Compare strictly across **comparable rules/modules**, disclose exclusions and extraction errors, and report risk separately from coverage. Lost coverage must be remediated, never disguised as improvement.

### Exercise 9. Raw File Expired Retention Yet Report Still Needs Auditing

Per approved policy, raw HTTP sessions are deleted after a short lifecycle. An older quarterly report still references the deleted raw URI, while digests, metadata, and summaries remain validly preserved.

**Question:** What should the quarterly record reflect?

**Answer:** Explicitly state **raw expired per retention policy**, noting surviving evidence consists of metadata, manifest/digests, sanitized findings, and decision trails with remaining verification limits. Never present the raw link as still live. Verify audit sufficiency when designing retention upfront—never retain sensitive data indefinitely out of fear of future questions.

### Exercise 10. False Positive Decision Lacks Evidence

Semgrep flags SQL injection in a controller; a reviewer closes it `FALSE_POSITIVE` citing “DAST ZAP 0 alerts,” yet ZAP ran as guest without fixtures to reach the query.

**Question:** How should this decision be handled?

**Answer:** Reopen as **NEEDS_REVIEW** without deleting the prior false-positive event. Inspect the source→sink data path, whether parameter binding/barriers actually exist, and runtime reachability. If code concatenates data into SQL text at a real sink, it remains a code issue despite DAST's missing coverage. Record the reason for reopening and the owner.

### Exercise 11. Auditor Requests Raw Output Containing Passwords

An auditor needs to verify a missing HTTP header finding. The raw file holds test tokens, sessions, and request bodies, while the auditor only needs response headers and rule details.

**Question:** Should you hand over the full raw file?

**Answer:** Apply **least privilege**: supply derived evidence showing relevant headers, method/status, fixture ID, rule, and raw digest/reference; if raw inspection is strictly mandatory, grant it via an **audit-logged restricted access procedure** with appropriate approval. Never email or attach tokens/passwords to tickets solely because someone asked for “the original.”

### Exercise 12. Building a Dossier for a Demo Scan

Create **on paper or in an authorized lab** a dossier containing:

```text
RUN_ID / SERVICE / OWNER:
SOURCE_COMMIT / DEPLOYED_ARTIFACT:
ENVIRONMENT / HOSTS / REPOS / EXCLUSIONS:
TOOL_VERSIONS / RULESET / QUERY_PACK / ZAP_PROFILE:
STARTED_AT_UTC / ENDED_AT_UTC / EXECUTION_STATES:
DAST_AUTH_CANARY / HEALTH / COVERAGE:

RAW_ARTIFACTS + DIGESTS + CLASSIFICATION:
DERIVED_REDACTED_ARTIFACTS + TRANSFORMER_VERSION:
MANIFEST_ATTESTATION / STORAGE_REFERENCE / RETENTION:

FINDING_ID / TOOL_NATIVE_REFS / RULE_ID:
HYPOTHESIS / CONFIRMED_EVIDENCE / GAPS:
CONFIDENCE / SEVERITY / OWNER:
TRIAGE_DECISIONS / APPROVAL / EXPIRY:
FIX_COMMIT / RETEST_RUN / RESULT:

AUDIT_SUMMARY_SNAPSHOT / REVIEWER / RELEASE_DECISION:
```

**Passing criteria:** another reader can use authorized references to explain **what was tested, how far each tool ran, how conclusions were reached, whether files stayed intact, who decided, and under what policy data is retained/deleted**. A lone screenshot saying “0 critical” fails.

## 18. Pre-Release Checklist for Report Archiving and Auditing

### Run Records and Provenance

- [ ] Recorded **unique run ID**, service/owner, source commit, and deployed artifact if DAST ran?
- [ ] Recorded versions of Semgrep, CodeQL, ZAP, and exact configs/rulesets/query packs?
- [ ] Recorded UTC start/end timestamps for run/tools plus runner and build metadata?
- [ ] Documented scope, exclusions, languages/modules, hosts, methods, roles, tenants, and workflow states?
- [ ] Proved CodeQL database/extraction succeeded on the intended code?
- [ ] Verified Semgrep did not drop files/rules due to unexpected parse/config errors?
- [ ] Verified ZAP auth canaries, health checks, session state, and proof of reaching protected endpoints?
- [ ] Distinguished completed, partial, aborted, failed, and not executed?

### Raw Outputs and Integrity

- [ ] Raw artifacts created by engines and **files closed before hashing**?
- [ ] Never fabricated empty JSON reports to mask scanner failures?
- [ ] File manifest includes **size, real SHA-256 digest, producer, and run ID**?
- [ ] Digests re-verified after upload/copy to the evidence store?
- [ ] Manifest originates from a trusted boundary with separated write rights or signatures/attestation per policy?
- [ ] Enforced object versioning/retention and appropriate access logs?
- [ ] Raw files never overwritten; every new run gets a new ID?
- [ ] Partial or corrupt files explicitly tagged and never used as complete proof?

### Data Protection and Access Control

- [ ] Raw SARIF/JSON/HAR/ZAP sessions classified and never public by default?
- [ ] Checked for cookies, bearer/CSRF tokens, passwords, PII, URL queries, stack traces, and source snippets?
- [ ] Minimized collection at source using synthetic fixtures and least-privilege test accounts?
- [ ] Derived reports redacted and **never replace raw originals**?
- [ ] Recorded `derived_from` links and normalizer/redactor versions?
- [ ] Role/need-to-know access controls, download audits on raw files, and authorization policies enforced?
- [ ] Encryption in transit/at rest enforced, with keys absent from untrusted PR runners?
- [ ] Enforced retention, expiry, legal hold/exception, and proper copy/backup disposal policies?
- [ ] If secrets leaked into artifacts, executed incident response and revoked affected secrets?

### Triage and Decision History

- [ ] Every logical finding traces back to tool-native results/rules/URIs/lines or runtime request evidence?
- [ ] Recorded reviewers, timestamps, rationales, and every state transition?
- [ ] False positives grounded in **evidence refuting hypotheses**, never “0 DAST alerts”?
- [ ] Accepted risks record owner/approver, rationale, compensating controls, and expiration?
- [ ] Never confused `FIXED_PENDING_VERIFICATION` with `VERIFIED_FIXED`?
- [ ] Retests verified exact fix commit, deployed build, scope, role, and test oracle?
- [ ] Deduplication policy keeps all source refs while avoiding counting repeated alerts as independent bugs?
- [ ] Severity, confidence, exploitability, and coverage kept separate rather than merged into one vague score?

### Audit Summaries

- [ ] Snapshots record revision/timestamp, purpose, scope, and author/reviewer?
- [ ] Counts broken down by status, owner, and next actions?
- [ ] Included **coverage denominators** and critical gaps, especially auth/DB/routes?
- [ ] Explained tool/ruleset/scope changes before comparing trends?
- [ ] Every major conclusion carries stable evidence references to raw/decision records if authorized?
- [ ] Reports never equate “0 alerts” with “no vulnerabilities”?
- [ ] Documented raw objects that expired retention and remaining verification limits?
- [ ] Zero tickets or attachments hold secrets, JWTs, passwords, or real user responses?

### CI/CD and Handoff

- [ ] Pipelines collect logs/errors/statuses even on scanner failure, with cleanup always running?
- [ ] No `|| true` or exceptions letting incomplete scans silently pass?
- [ ] Attestation/publication prevents untrusted PR code from editing both reports and manifests?
- [ ] Quality gates verify integrity, privacy, provenance, completeness, **and** security policy?
- [ ] Artifacts parse/read in published formats, and snapshot references remain valid?
- [ ] Maintained a runbook for handing over evidence to auditors under least privilege and access auditing?
- [ ] Assigned accountable owners for missing artifacts, open findings, and expiring exceptions?

## 19. Conclusion

**Retaining original reports, logs, and audit-ready summaries** is not simply “copying files into a folder and closing tickets.” It is a disciplined workflow preserving **test targets, execution methods, raw outputs, corroborating proof, decision history, and remediation accountability**. For Semgrep/CodeQL, preserve source commits, engines/rulesets/query packs, and analysis completeness; for ZAP, bind results to the exact deployed build, environment, session, scope, health checks, and synthetic data. Every security conclusion must state **what was observed and what went untested**.

A trustworthy model links **protected raw artifacts → manifests/digests and chain of custody → redacted/normalized outputs with provenance → append-only triage history → versioned summaries with coverage and owners → CI/CD quality gates and retests**. Hashes detect byte changes yet do not replace signatures and access control; redaction enables safe sharing yet does not replace originals; retention serves legitimate governance yet is no excuse to keep tokens/PII forever.

By separating **“the scanner ran”**, **“coverage is sufficient to conclude”**, **“the finding is verified”**, and **“the risk is resolved”**, DevSecOps teams provide audit evidence that is accurate, traceable, and privacy-respecting—turning SAST/DAST interpretation into an **accountable decision-making discipline** rather than a raw alert counter on a dashboard.
