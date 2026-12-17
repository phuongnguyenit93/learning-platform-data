# Designing Stable Identities to Track Findings Across Scans

A DevSecOps pipeline scans source code with **Semgrep** and **CodeQL**, then scans the running application with **OWASP ZAP**. On the first scan, Semgrep flags a suspected SQL injection at `OrderService.java:86`. On the second scan, the team adds 30 lines of imports and the code shifts down to line 116. If the finding management system uses `file:line` as its key, it may mark the old alert “fixed” and create a “new” alert, even though **the risk path is identical**. The opposite scenario is equally dangerous: ZAP reports zero errors on the next run because its login session expired, yet the dashboard automatically marks the old finding “fixed”.

Reliable tracking requires designing a **stable finding identity** to connect **different observations of the same issue**, without wrongly merging two distinct risk paths. This identity must adapt to shifting code lines, file renames, rule updates, scan environments, and differing scanner formats; it must also recognize cases where **equivalence cannot be determined automatically**.

This lesson belongs to the **Interpreting Findings** chapter of the **DEVSECOPS_SAST_DAST** module. Learners will build a mental model separating **alert instance, finding, risk path, and root cause**; normalize evidence from Semgrep/CodeQL/SARIF and ZAP; design fingerprints and tracking keys; reconcile states across scans; preserve triage/false-positive history; and integrate this mechanism into **CI/CD** with coverage checks, idempotency, and auditability.

> **Safety boundary:** Analyze results only from authorized repositories, application environments, and test accounts. Never place tokens, cookies, passwords, PII, or verbatim sensitive requests/responses into identity keys, logs, or dashboards. All domains, paths, and abbreviated hashes below are illustrative examples, **not real scan results**.

## 1. Learning Objectives

Upon completing this lesson, you will be able to:

1. Explain why **scanner-native IDs**, **rule IDs**, **CWE**, **`file:line`**, and **raw URLs** do not automatically form a stable finding identity.
2. Separate **scan run identity**, **observation record**, **logical finding**, **exploit/risk path**, and **root cause**.
3. Design layered keys **asset → rule/weakness → source/sink or endpoint/operation → risk path**.
4. Build versioned normalization for paths, function names, code locations, URL templates, HTTP methods, parameters, tenants/roles, and scanner sources.
5. Accurately read common fields of **Semgrep JSON**, **CodeQL SARIF**, and **ZAP JSON**, without assuming any field is immutable across all versions.
6. Apply an **exact match → candidate matching → human review** workflow to avoid over-aggressive deduplication.
7. Track statuses **NEW, UNCHANGED, CHANGED, REOPENED, NOT_OBSERVED, FIXED** only with appropriate evidence.
8. Defend a “fixed” claim using **scan coverage, branch/build, authentication, and scope verification**.
9. Preserve triage, suppression, ownership, and regression-test history so tool changes never destroy context.
10. Measure reconciliation quality with test cases and metrics in CI/CD.

## 2. Five Entities That Should Never Be Collapsed Into One

A security issue may be reported multiple times across tools, scans, or source→sink paths reaching the same flaw. Distinguish:

| Entity | Definition | Example |
|---|---|---|
| **Scan run** | One scanner execution with specific tool/version/config/commit/scope | `semgrep-ci-427`, `zap-staging-427` |
| **Observation / alert instance** | One record emitted by a scanner **within a single run** | Semgrep reports `OrderService.java:86` |
| **Logical finding** | An issue tracked across scans with an owner and lifecycle state | `FIND-2841`: query in service lacks bind parameters |
| **Risk/exposure path** | A specific data path or behavior creating risk | User search parameter → SQL query sink |
| **Root cause / remediation group** | A design/code/config defect underlying multiple risk paths | String-concatenating SQL helper called by multiple APIs |

One **logical finding** can accumulate many observations over time. One **root cause** can link multiple findings requiring verification per risk path. One finding may also be described by multiple scanners using **different alert messages**.

### 2.1. Example: Two Alerts That Are Not Two New Vulnerabilities

```text
Run R1:
  Semgrep rule = java.lang.security.audit.sql-injection
  path = src/main/java/example/OrderService.java
  line = 86
  risk path = query param → buildSql → JdbcTemplate.query

Run R2:
  Only imports/comments added at top of file
  path = src/main/java/example/OrderService.java
  line = 116
  risk path = query param → buildSql → JdbcTemplate.query

Assessment:
  Two observations, likely the same logical finding.
  Line change ≠ new vulnerability.
```

Conversely, if the same `JdbcTemplate.query` line receives data from **two endpoints with different trust assumptions** requiring **two separate tests/remediations**, do not collapse everything into a single “resolved” bucket just because the sink is the same.

### 2.2. Relationship Diagram

```mermaid
flowchart TD
    A["Scan R1: Semgrep"] --> O1["Observation O1"]
    B["Scan R2: Semgrep"] --> O2["Observation O2"]
    C["Scan R2: CodeQL"] --> O3["Observation O3"]
    O1 --> F["Logical Finding FIND-2841"]
    O2 --> F
    O3 -.->|"Evidence confirmed equivalence"| F
    F --> P1["Risk path P1: search input → SQL sink"]
    F --> RC["Root cause RC-77: unsafe SQL helper"]
    D["Another finding FIND-2874"] --> P2["Risk path P2: export input → SQL sink"]
    D --> RC
    E["Scan R3: ZAP"] --> O4["Observation O4"]
    O4 -.->|"Validated runtime linkage"| P1
```

In this diagram, the ZAP-to-SAST link is a **verified correlation**, not automatically inferred from CWE. DAST outputs describe runtime requests/responses; SAST outputs describe static code/flows, so their confidence levels and units of evidence differ.

## 3. Three Key Types: Run, Record, and Durable Identity

### 3.1. `scanRunId`

Key for a **single scan run**, for example:

```text
scanRunId = ci-2026-12-07-build-427-semgrep
```

Attach metadata for **tool/version, ruleset version, config hash, commit, branch, build artifact, scope, environment, authentication, timestamps, and completion status**. Never use timestamp alone as a unique ID if two jobs can start in the same minute; use a CI run ID or UUID.

### 3.2. `observationId`

Identifies a single record within a run, such as `sha256(run-id + scanner-result-index + raw-result-hash)`, or an ingestion-generated UUID guarded by a deduplication key.

**Requirement:** re-ingesting the same report after a retry must never spawn duplicate observations. You can use tuple `(scanRunId, sourceReport, occurrenceIndex/nativeIdentity)` for idempotency if scanner ordering is stable, or take a content hash of the normalized in-run record when appropriate. Never rely solely on array index if reports reorder, nor solely on raw hash if output embeds changing timestamps.

### 3.3. `findingId`

Durable identifier of a **logical issue** in the tracker, for example:

```text
findingId = FIND-2841
```

It should be **minted once and persisted durably** when an issue is recognized—never recomputed from line numbers or severity on each scan. `findingId` can be a UUID/ULID or internal sequence key containing no sensitive data.

### 3.4. `fingerprint` or `candidateKey`

A **computable key** derived from stable normalized info to *suggest that a new observation belongs to an existing finding*.

```text
candidateKey = hash(
  fingerprintSchemaVersion,
  repository/application namespace,
  normalized rule/weakness class,
  stable code or endpoint anchor,
  risk-path discriminators
)
```

**Candidate fingerprint does not necessarily equal `findingId`.** Keys can shift due to algorithm improvements, major refactors, or tool taxonomy changes. Keep the old `findingId` and store mapping/aliases rather than losing history.

### 3.5. Four Principles to Uphold Simultaneously

1. **Stability:** benign edits like shifting line numbers or reworded messages do not spawn new findings.
2. **Discrimination:** two independent risks are never merged merely because they share a CWE/rule/sink.
3. **Auditability:** reviewers can inspect why the system matched two observations.
4. **Recoverability:** when algorithms evolve, keys can migrate, bad merges can be split, and lineage can be restored.

No single key is perfect for every scanner and application; design **confidence tiers and review workflows**.

## 4. Why Seemingly Sufficient Keys Break Down

| Key Used Alone | Problem | Proper Use |
|---|---|---|
| `ruleId` / `check_id` / ZAP `pluginId` | One rule finds many distinct instances | Classification and candidate grouping |
| `CWE-89`, `CWE-79` | One CWE covers hundreds of independent flaws | Weakness-class statistics |
| `file:line` | Lines shift on comments/imports; files rename | Display location, secondary matching |
| `message` | Rule wording/locale/tool version changes | Report prose, never primary key |
| `severity` / `risk` / `confidence` | Can change with policy/evidence | Prioritization, never identity |
| `source snippet hash` | Formatting/refactoring breaks it; identical snippets recur | Weighted matching signal |
| `scanner-native fingerprint` | Depends on tool/version/algorithm and input fields | Strong signal **within same namespace** when verified |
| `raw request URL` | Dynamic IDs, query values, tokens, preview hosts vary | Redacted raw evidence; never global key |
| `HTTP status` | Depends on auth, app state, error handling | Behavioral evidence |
| `alert title` | Many paths share titles; titles change across versions | Human-readable label |
| `repository + CWE` | Collapses all bugs of a class in a repo | Dashboard grouping, never dedup |
| `commit SHA` | Every code change produces a new commit | Identifies scanned revision, not finding |
| `timestamp` | Every scan has a new timestamp | Audit timeline |

**The real task is not picking one “least-changing” field, but designing an evidence-backed identity model with explicit rules for when fields change.**

## 5. An Auditable Data Model

A minimal tracking record should separate stable metadata from per-observation metadata.

### 5.1. Logical Finding

```yaml
finding:
  findingId: FIND-2841
  namespace: my-company/document-service
  weaknessClass: sql-injection
  logicalRiskPath: search-user-input-to-order-query
  owner: team-orders
  state: OPEN
  firstSeenScanRun: semgrep-build-420
  lastConfirmedScanRun: semgrep-build-427
  fingerprintSchema: fpk-v3
  candidateKeys:
    - "fpk:v3:ILLUSTRATIVE_HASH_A"
  linkedRootCause: RC-77
  triage:
    verdict: CONFIRMED
    reason: "Source reaches a SQL construction sink without parameter binding"
    reviewedBy: security-reviewer
    reviewedAt: "2026-12-07"
```

This is a **synthetic sample record**. `FIND-2841` is the durable ID stored in the tracking system; `fpk:v3:...` is a secondary key suggesting matches. Recording reviewer/timestamp must follow internal data governance rules.

### 5.2. Observation

```yaml
observation:
  observationId: obs-9c27
  findingId: FIND-2841
  scanRunId: semgrep-build-427
  tool: Semgrep
  toolVersion: pinned-ci-version
  ruleId: java.lang.security.audit.sql-injection
  rawPath: src/main/java/example/OrderService.java
  rawStartLine: 116
  normalizedSymbol: example.OrderService.searchOrders
  normalizedSink: JdbcTemplate.query
  evidenceRef: redacted-artifacts/semgrep-427.json
  matching:
    method: matched-by-symbol-and-taint-path
    confidence: HIGH
    reviewed: true
```

**Never embed raw secrets in `evidenceRef` or keys.** `evidenceRef` is a pointer to an access-controlled artifact with sensitive data redacted.

### 5.3. Scan Run and Scope

```yaml
scanRun:
  scanRunId: semgrep-build-427
  service: document-service
  repository: my-company/document-service
  commit: abc1234
  branch: main
  buildId: preview-427
  engine: Semgrep
  rulesetVersion: security-rules-v12
  scannerExitState: COMPLETED
  parseErrors: 0
  coverage:
    expectedSources: 340
    analyzedSources: 340
    excludedRelevantSources: 0
    verified: true
```

A report lacking metadata on **build and scope** can rarely justify closing a finding. If a scan errored, timed out, or skipped the file containing an earlier finding, record its absence as **UNKNOWN/NOT_OBSERVED**, never automatically FIXED.

## 6. Identify Asset and Namespace Before Hashing

Two separate projects may both contain `src/app.js` and trigger `javascript.lang.security.audit.xss`. If the fingerprint uses only `ruleId + path`, alerts from two repositories get wrongly merged.

### 6.1. Asset Identity Layers

| Asset Dimension | Example | Role |
|---|---|---|
| Organization / program | `my-company` | Isolates governance groups |
| Repository stable key | `repo-6201` | Independent of display-name renames |
| Service/component key | `svc-document-api` | Separates apps inside a monorepo |
| Package/module | `backend/orders` | Partitions code when needed |
| Deployed application key | `app-documents` | Separates runtime assets |
| Environment | `staging`, `production` | Separates evidence and scan permissions |
| Target origin | `https://staging.example.test` | DAST scoping and concrete routing |
| Branch/build | `main` / preview commit | Baseline comparison; usually **not** primary identity |

**Do not equate repository path with service identity** when a monorepo holds multiple services with matching filenames. **Never make ephemeral preview hostnames a mandatory part** of a logical finding when the same app is deployed repeatedly; keep origin in scan evidence and link to a stable application key.

### 6.2. Asset Migrations Require Explicit Rules

If a repository renames or moves from `svc-orders-v1` to `svc-orders-core`, do not treat all old findings as fixed and re-open them as brand new. Maintain approved asset alias mappings:

```text
repo-old-alias → repo-6201
repo-new-name  → repo-6201

service-old-identifier → svc-orders
service-new-identifier → svc-orders
```

Map aliases only when it is truly **the same logical asset**. When splitting a monolith into two services with distinct trust boundaries and deployments, you may need separate findings/paths rather than merging mechanically by alias.

## 7. Normalizing SAST Findings: Code Location and Data Flow

A SAST finding typically includes:

```text
rule identity
source file / symbol / call site
source input (if taint/dataflow finding)
sink operation
control/guard assumptions
relevant call/data-flow path
repository/module namespace
```

Not every engine emits full source/sink details. **Pattern-based findings** may provide only a location and matched AST; **dataflow findings** may provide multiple steps and flow locations.

### 7.1. Anchors Have Varying Durability

| Signal | Expected Durability | Risk |
|---|---|---|
| Stable repository/service ID | High with sound mapping governance | Splitting/merging real services |
| Fully qualified class/function symbol | Relatively high | Method renames/refactors/moves |
| Source–sink semantic path | Captures high-value risk | Inconsistent analysis across engine versions |
| Repo-relative file path | Medium | File moves/renames |
| AST/callsite structural fingerprint | Medium–high if well designed | Code clones or formatter/semantic refactors |
| Matched code snippet hash | Medium | Near-duplicate code / whitespace edits |
| Line/column | Low | Every code insertion/deletion |
| Message/severity | Very low for identity | Policy/rule version updates |

**There is no universal ranking across all applications.** A function with 20 calls to the same sink requires call-site discrimination; a code generator producing hundreds of identical blocks needs mapping back to the source template or generated artifact identity.

### 7.2. Example After Inserting Lines

```java
// Build R1: OrderService.java, line 86
String sql = "SELECT * FROM orders WHERE name = '" + name + "'";
jdbcTemplate.query(sql, mapper);
```

After adding imports/comments, the equivalent block sits at line 116:

```java
// Build R2: OrderService.java, line 116
String sql = "SELECT * FROM orders WHERE name = '" + name + "'";
jdbcTemplate.query(sql, mapper);
```

If `ruleId`, stable service, `OrderService.searchOrders`, source `name`, and sink `JdbcTemplate.query` remain equivalent, **matching is far stronger** than checking `86 != 116`. Note that this snippet is an **unsafe pattern needing remediation** (using context-appropriate SQL bind parameters), not safe code to adopt.

### 7.3. Moved Code and Renamed Symbols

If `OrderService.searchOrders` moves to `OrderQueryService.search` while still taking the same input and building the same query, a fingerprint tightly coupled to the class name will change. Handle this by:

- Checking Git rename/move metadata when available in an authentic pipeline.
- Comparing AST/callsite structure and source/sink semantics.
- Inspecting edit history in the authorized changeset.
- Confirming **one** equivalent candidate rather than multiple clones.
- Retaining the old `findingId` and adding a fingerprint alias if review confirms it.

**Never auto-match** if source code was *copied* into a second service while the original remains active; those are likely **two separate risk paths** requiring individual triage.

## 8. Normalizing DAST Findings: Endpoints, Operations, and Auth Context

DAST lacks stable source line numbers. A ZAP alert typically ties to:

- Target application/origin.
- URL/path and HTTP method.
- Parameter name or input location.
- Rule/plugin and CWE/weakness class.
- Response evidence, attack/mutation (which may vary across scans).
- User/role/tenant/session and application state.
- Timestamp, scanner policy, and actual requests sent.

### 8.1. Raw URL Is Not a Sensible Key

```text
https://staging.example.test/api/v1/orders/ord-a-101?view=full
https://preview-427.example.test/api/v1/orders/ord-a-102?view=full
```

If both URLs represent **the same service, route template, and defect class**, they may belong to the same logical finding. However, if the bug triggers only for **a specific object/tenant**, never strip away that distinction during normalization.

A DAST candidate anchor might look like:

```text
applicationKey: app-orders
method: GET
routeTemplate: /api/v1/orders/{orderId}
parameterLocation: query
parameterName: view
weaknessClass: reflected-input-xss
identityScenario: viewer-alpha-to-own-order
```

**What matters for BOLA** is usually the **owner/tenant relationship** rather than a concrete UUID. Record `callerTenant=Alpha, targetTenant=Beta` or `callerOwner != objectOwner` in the risk path; never store real user IDs in fingerprints.

### 8.2. Use URL Templates Only After Route Verification

Do not blindly replace every numeric/UUID-looking segment with `{id}`:

```text
/api/v1/orders/1024   → /api/v1/orders/{orderId} (per OpenAPI/router)
/api/v1/orders/2025   → likely the same template

/api/v1/reports/2025  → "2025" may be a literal year value
/api/v1/reports/latest→ different route
/api/v1/admin/reset   → different risk operation
```

Reliable sources for route normalization are the **OpenAPI/spec matching the build, router configuration, or verified API inventory**, not a regex turning “any number into an ID.” GraphQL requires operation/field paths rather than just `POST /graphql`.

### 8.3. HTTP Method and Parameter Location Are Semantic Components

`GET /api/v1/orders/{id}` may be read-only, whereas `DELETE` on the same URL is a sensitive mutation with different risk. Likewise, `query.id`, `path.id`, and `JSON body.customerId` can be separate sources. For XSS, query `q` and header `Referer` can represent separate test paths.

Never put **HTTP response status** or randomized attack payloads into the primary identity; they are evidence and can vary with auth, proxies, or rule versions.

### 8.4. DAST Header Findings Require Granularity Decisions

Suppose `X-Content-Type-Options` is missing across 50 responses:

- If missing due to a **site-wide header config** at one proxy layer, there may be **one root cause**.
- If the API and static CDN require **two independent configuration fixes**, do not merge into one single fixable finding.
- If missing only on **error pages** generated by a reverse proxy, assign the matching asset/response owner.
- Still retain **per-URL/status evidence** for post-fix verification.

Conversely, BOLA on `/orders/{id}` and BOLA on `/invoices/{id}` may share a CWE yet have distinct **object permissions, entrypoints, and remediations**. Never deduplicate solely by generic CWE.

## 9. Semgrep JSON: Which Fields to Use and Their Limits

Semgrep JSON results typically include `check_id`, `path`, `start`/`end`, and `extra` (message/severity/metadata, and sometimes a fingerprint in applicable outputs/versions). **Fingerprint structure and presence depend on engine, flags, version, and report format.** Always inspect the actual output schema you ingest.

Abbreviated illustrative example:

```json
{
  "check_id": "java.lang.security.audit.sql-injection",
  "path": "src/main/java/example/OrderService.java",
  "start": {"line": 116, "col": 12},
  "end": {"line": 116, "col": 45},
  "extra": {
    "message": "Potential SQL injection",
    "severity": "ERROR",
    "fingerprint": "tool-generated-example-only"
  }
}
```

**Fields shown here are not a guarantee** that every Semgrep version outputs `extra.fingerprint`. When absent, ingestion can compute a candidate key from supported fields, without impersonating a native scanner fingerprint.

### 9.1. Practical Usage

| Field | Use For | Do Not Use For |
|---|---|---|
| `check_id` | Rule identity and taxonomy mapping | Entire finding identity |
| `path` | Location, repo-root normalization | Keeping absolute runner paths in keys |
| `start/end` | Highlighting snippets, diffing support | Line-based primary stable key |
| `extra.message` | Triage/reporting | Hashing message to track across rule versions |
| `extra.severity` | Prioritization | Identity discriminator |
| `extra.fingerprint` when present | Native signal, observe stability across versions | Assuming immutability across all versions/refactors |
| `extra.metadata` | CWE/category/rule metadata if present | Assuming metadata is always accurate and complete |

### 9.2. Semgrep Fingerprints Can Change After Tool Upgrades

When upgrading Semgrep version or rulesets:

1. Record the version in `scanRun`.
2. Run the new engine against **unchanged test fixtures**.
3. Compare old vs new native fingerprints.
4. If algorithms or rule IDs change, build an **evidence-backed alias/crosswalk**.
5. Never auto-close old findings simply because native fingerprints vanished.
6. If improved rule logic alters observation granularity, **re-triage granularity**.

Tracking systems should maintain an independent durable `findingId` to avoid lock-in to a single tool's internals.

## 10. CodeQL and SARIF: Fingerprints Are Hints, Not Guarantees

**SARIF 2.1.0** is a static analysis interchange format used by many tools and code scanning systems. A result can contain `ruleId`, `message`, `locations`, `codeFlows`/`relatedLocations`, `fingerprints`, `partialFingerprints`, and rule/run metadata.

Abbreviated educational SARIF example:

```json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "CodeQL",
          "rules": [{"id": "java/sql-injection"}]
        }
      },
      "results": [
        {
          "ruleId": "java/sql-injection",
          "message": {"text": "Potential SQL injection"},
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "src/main/java/example/OrderService.java"
                },
                "region": {"startLine": 116}
              }
            }
          ],
          "partialFingerprints": {
            "example/primaryLocationHash": "illustrative-value"
          }
        }
      ]
    }
  ]
}
```

**Key name `example/primaryLocationHash` here is synthetic**; real SARIF tools may emit different keys, such as `primaryLocationLineHash` or tool-specific fingerprints. Ingestion must read fields **exactly as supplied by the tool**, without assigning fabricated meanings to synthetic keys.

### 10.1. Distinguishing `fingerprints` and `partialFingerprints`

- `fingerprints` may hold producer-computed values identifying a result.
- `partialFingerprints` are partial trace keys useful for matching.
- Both may be **absent**, change across tool versions, and omit full business risk.
- Never assume a fingerprint always links results accurately across moves, refactors, or rule updates.
- `codeFlows` can supply critical dataflow paths to distinguish two instances at the same sink.
- `ruleId`/`result.locations` must be scoped under the producer's and repository's namespace.

### 10.2. `baselineState` in SARIF

Some SARIF results use `baselineState` relative to a baseline, such as `new`, `unchanged`, or `updated` in the producer's context. **This is a tool-level correlation output**, not a substitute for tracker policies checking:

- Did the scan cover the right code?
- Are baseline branch and build equivalent?
- Was the rule disabled/excluded?
- Was the finding truly fixed and verified by regression tests?
- Did changed sources/sinks create a new risk path?

If SARIF omits `baselineState`, ingestion must not invent one. When present, **cross-check against internal evidence** rather than accepting unconditionally.

### 10.3. SARIF Location Line Hashes Are Insufficient for All Risks

For dataflow alerts, one sink may be reached by multiple sources or roles; if a fingerprint reflects only location, still inspect `codeFlows` and **risk-path context** before merging. When a rule is renamed or split into two rules, manage `ruleId` mappings explicitly.

## 11. OWASP ZAP: Alert Rules and Request Evidence Are Not Stable IDs

A ZAP alert can expose fields like `pluginId`, `alertRef`/`name`, `risk`, `confidence`, `url`, `method`, `param`, `attack`, `evidence`, `cweid`, and an `instances` list depending on API/report/add-on/version.

**Illustrative structural example**:

```json
{
  "pluginId": "10020",
  "name": "Missing X-Content-Type-Options Header",
  "risk": "Low",
  "confidence": "Medium",
  "instances": [
    {
      "uri": "https://staging.example.test/api/v1/orders/ord-a-101",
      "method": "GET",
      "param": "",
      "evidence": ""
    }
  ]
}
```

**Do not treat this example as an immutable schema.** ZAP API and report formats vary; test your parser against a real report from your pinned version.

### 11.1. Separating Rules, Instances, and Assets

- `pluginId` identifies a ZAP check type, **not a per-endpoint `findingId`**.
- `name`, `risk`, and `confidence` are not durable keys.
- `uri` contains varying hosts, paths, concrete IDs, and query strings.
- `method`/`param` help distinguish operations and input vectors.
- `evidence`/`attack` can contain response fragments, sometimes sensitive; never place verbatim into hashes or dashboards.
- An alert with multiple `instances` must follow **granularity policy**: per-instance, logical finding by route, or root-cause group.

### 11.2. Zero ZAP Alerts in a Later Run Does Not Mean FIXED

Possible reasons:

- ZAP was unauthenticated; API returned `/login`.
- URL fell outside Context include or was excluded from active scan.
- New API route went undiscovered by spider/spec import.
- Scanner rule was disabled or scan policy changed.
- Preview host pointed to the wrong build.
- Endpoint returned `403` before reaching tested logic.
- Scan job timed out/errored or report was incomplete.
- User/tenant/data fixtures did not recreate the earlier input condition.

The system must verify **coverage dimensions** before assigning an absence state.

## 12. Normalizing Inputs to Build Candidate Fingerprints

### 12.1. General Workflow

A normalization pipeline can follow these steps:

1. **Namespace**: resolve organization, repo/service/app, and tool/rule namespace.
2. **Extract**: parse report per schema/version, extracting meaningful fields.
3. **Classify**: identify SAST, DAST, secret scan, or dependency/asset finding as relevant.
4. **Normalize**: paths, symbols, routes, methods, parameters/weaknesses, and risk context.
5. **Canonicalize**: serialize with deterministic key ordering and consistent data types.
6. **Hash**: compute versioned, namespaced fingerprint.
7. **Match**: compare fingerprints, native IDs, and signals against existing findings.
8. **Review & link**: confirm equivalence when confidence is insufficient.
9. **Persist**: save `findingId`, observations, aliases, evidence, and audit log.
10. **Reconcile**: update states only after scan coverage is verified.

Do not force a single rigid normalizer across all defect classes. **SAST dataflow** differs from **DAST HTTP headers** or **BOLA business authorization**.

### 12.2. Normalizing Repo Paths

Windows and Linux runner examples:

```text
D:\agent\work\document-service\src\main\java\example\OrderService.java
/home/ci/work/document-service/src/main/java/example/OrderService.java

Repo-root-relative normalized value:
  src/main/java/example/OrderService.java
```

- Strip only the **verified workspace/repo root**, never arbitrary prefixes.
- Normalize path separators for cross-platform keys.
- Never blindly lowercase filenames: filesystems may be case-sensitive.
- Never include paths outside the repository in stable fingerprints.
- In monorepos with multiple modules, include service/package namespace.

**Source path after a Git rename** can serve as a secondary anchor, without forcing a new finding when the risk path stays unchanged.

### 12.3. Normalizing URLs

Example:

```text
Raw:
  https://preview-427.example.test:443/api/v1/orders/ord-a-101?view=full

Normalized:
  applicationKey = app-orders
  scheme = https
  effectivePort = 443
  method = GET
  route = /api/v1/orders/{orderId}
  paramNames = [view]
```

Strip preview hostnames only after mapping to the same deployed application key. **Never erase trust boundaries** if `admin.example.test` and `public.example.test` are distinct applications with separate policies.

Preserve scheme/port when they cause the flaw (mixed content, TLS, cookie scope, SSRF, or security header behavior). Never “normalize” `http` and `https` together when the difference **is the risk itself**.

### 12.4. Query Values and Secrets

For an input-validation alert, parameter name `q` and endpoint are usually stable; randomized payload values do not belong in fingerprints. Yet for bugs triggered only by a **specific config value or tenant policy**, keep that condition in risk context without exposing raw data.

**Never directly hash real tokens or user IDs and claim complete anonymity.** For guessable inputs (emails, tenant IDs, short paths), unsalted SHA-256 hashes remain vulnerable to dictionary attacks. If distinct correlation is genuinely needed, consider **HMAC with securely managed keys**, or non-sensitive fixture aliases; HMAC keys require rotation and migration strategies.

### 12.5. Unicode, Case, and Canonical JSON

- Normalize strings to Unicode NFC **only when policy and source semantics permit**; some systems have case-sensitive or path-sensitive identifiers.
- Never lowercase all symbols, parameters, or routes, as collisions can result.
- Distinguish `null`, missing fields, and empty strings where meaningful.
- Arrays with *set* semantics (e.g., parameter names) can be sorted; arrays representing **ordered source→sink paths** must never be sorted.
- Serialize JSON with deterministic key ordering so object insertion order never shifts fingerprints.
- Include a normalization schema version so algorithm changes remain traceable.

## 13. Versioned Candidate Key Generation Example

This **Node.js example** operates on already-normalized data. It illustrates fingerprint determinism and **omits SARIF/ZAP parsing, smart matching, and production secret management**.

```javascript
import { createHash } from "node:crypto";

// Accepts only JSON-compatible values (no undefined/NaN/cycles).
function canonicalJson(value) {
  if (Array.isArray(value)) {
    return "[" + value.map(canonicalJson).join(",") + "]";
  }

  if (value !== null && typeof value === "object") {
    const keys = Object.keys(value).sort();
    return "{" + keys.map(
      key => JSON.stringify(key) + ":" + canonicalJson(value[key])
    ).join(",") + "}";
  }

  return JSON.stringify(value);
}

function candidateFingerprint(normalizedIdentity) {
  const schemaVersion = "v3";
  const canonical = canonicalJson(normalizedIdentity);
  const digest = createHash("sha256")
    .update("sast-dast-finding:" + schemaVersion + "\0", "utf8")
    .update(canonical, "utf8")
    .digest("hex");

  // Full digest reduces collision risk; UI can display a shortened prefix.
  return "fpk:" + schemaVersion + ":" + digest;
}

const identity = {
  asset: "repo-6201/svc-orders",
  kind: "sast-dataflow",
  weakness: "sql-injection",
  symbol: "example.OrderService.searchOrders",
  source: "request.query.name",
  sink: "JdbcTemplate.query",
  riskContext: "viewer-search"
};

console.log(candidateFingerprint(identity));
```

**Limitations explained:**

- `canonicalJson` handles only **JSON-compatible primitives/objects/arrays**. Validate inputs and reject incompatible values before production use; `undefined` and cycles are unhandled.
- If `symbol` changes during a refactor, the hash **changes too**. That is why **candidate matching/aliases** are essential; raw hashes cannot “understand semantic equivalence.”
- `sha256` here hashes only normalized **non-sensitive metadata**. Never pass secrets/raw tokens/cookies or PII into `identity`.
- If shortening the digest for UI display, enforce collision handling; **never** treat the first few characters as guaranteed unique.
- `schemaVersion` versions the **normalization/fingerprint algorithm**, distinct from scanner version and ruleset version.
- Durable `findingId` lives in the tracker, separate from `candidateFingerprint`.

### 13.1. Identical Records Must Yield Identical Candidate Keys

Re-running with identical key values in a different object property order yields identical output because `canonicalJson` sorts keys. This satisfies **canonicalization-layer idempotence**.

Changing `severity` from HIGH to MEDIUM should not alter identity because severity is **excluded** from hashed fields. Changing `source` to a meaningfully different risk source **may** change the fingerprint; the matcher must decide whether it is a new risk path or an equivalent refactor.

### 13.2. When HMAC Is Required

If an identifier unavoidably involves a confidential alias or guessable ID, use HMAC with a securely managed secret key:

```text
fingerprint = HMAC-SHA256(keyVersion + secretKey, canonicalIdentity)
```

This line is a **conceptual illustration**, not a literal standard implementation call: in practice, HMAC takes **key** and **message** separately via an approved cryptographic library API—for example, message carrying version and canonical identity, key fetched from a secret store. Manage key rotation, namespaces, and historical comparison; never write keys into reports.

## 14. Cross-Scan Matching: More Than Hash Equality

Designs should use **decision tiers** with explicit confidence levels.

### 14.1. Three-Tier Matching

| Tier | Suggested Condition | Action |
|---|---|---|
| **Exact deterministic** | Same namespace, matching fingerprint version, matching candidate key, no conflicts | Auto-link when invariants are verified |
| **Strong candidate** | Native fingerprint or source–sink/symbol/route match; shifted line/rename; single plausible candidate | Link if policy permits with evidence; record confidence |
| **Ambiguous candidate** | Multiple similar candidates, cloned code, shared sink with multiple sources, rule split | **HUMAN_REVIEW**, never auto-merge |
| **No match** | No suitable candidate | Mint new finding or route to review queue per policy |

### 14.2. Candidate Scoring Helps When Explainable

A matcher can score signals:

```text
+ same stable asset/service
+ same weakness/rule family
+ same semantic source/sink
+ same function/callsite anchor
+ same method + route template + param
+ nearby code context / Git move evidence
- conflicting tenant/role boundary
- multiple distinct risk paths
- different service/authorization context
```

There are no universal weights for all projects. A threshold like “similarity 0.82” is meaningless without measuring **precision/recall on fixtures**. Persist:

- Which signals matched.
- Which fields differed.
- Why this candidate was selected.
- Whether other close candidates existed.
- Who/what approved the match.
- Algorithm version and decision timestamp.

### 14.3. Do Not Perform “Transitive Merges” from Fuzzy Matches

Suppose:

```text
A ~ B because same function and rule
B ~ C because same sink and CWE
A and C actually belong to two distinct sources / roles
```

**Similarity is not necessarily transitive.** Never run connected-components clustering across a similarity graph to merge all alerts. A merge group is valid only when **every member** satisfies the group's identity invariant or passes manual review.

### 14.4. When Rules Split or Merge Across Versions

Rule `java/sql-injection` may split into separate rules for dynamic SQL and query construction. When a tool changes `ruleId`:

- Store `oldRuleId → newRuleFamily` in taxonomy migrations.
- Run both old and new rules on a reference fixture when possible.
- Check whether the new **finding granularity** is finer.
- If two new rules reflect **two risk paths** previously collapsed into one, split the finding with clear history.
- Never force a 1→1 mapping when semantics genuinely diverged.

## 15. Avoid Wrongly Merging Findings, Paths, and Remediations

### 15.1. Same Sink, Two Distinct Risk Paths

A Java service has:

```text
GET /api/orders/search?q=...
  → OrderService.search
  → unsafeQueryHelper
  → JDBC sink

GET /api/admin/orders/export?filter=...
  → ReportService.export
  → unsafeQueryHelper
  → JDBC sink
```

When the two routes differ in auth/validation, data, and test coverage, you may need:

- **One root cause**: `unsafeQueryHelper` concatenates SQL strings.
- **Two risk paths**: ordinary-user search and admin export.
- **Two regression tests**: search query and export filter.
- **One or multiple logical findings** per remediation policy—yet never drop either risk path from reporting.

Never use the shared helper's `file:line` to close both after testing only one route.

### 15.2. Same CWE, Different Fixes

`CWE-79` in frontend `ProfilePreview.innerHTML` and in an admin rich-text editor may require fixing **two separate components**. Track them independently despite sharing a CWE or ZAP/CodeQL rule family.

### 15.3. Same Raw Alert from Two Tools

Semgrep and CodeQL both describe the same SQL source→sink. You can attach **two observations** to one logical finding once you confirm they trace the same code path. However, if CodeQL shows dataflow through another helper while Semgrep matched only a pattern near the sink, they might not be the same risk path. Cross-tool correlation requires **taxonomy mapping + evidence**, not severity/CWE matching alone.

### 15.4. DAST Corroborates SAST Without Necessarily Sharing Identity

ZAP sees query parameter `q` trigger anomalous responses; CodeQL sees SQL query construction in the corresponding handler. Linking them strengthens the assessment, yet verify route, method, session, runtime version, and sink. Prefer `corroborates` or `evidenceFor` links before collapsing two observation formats of differing semantic granularity.

## 16. Finding Lifecycle States

Separate **whether it is still observed** from **remediation disposition**.

### 16.1. Suggested State Set

| State | Meaning |
|---|---|
| **NEW** | Fresh observation matching no existing finding per policy |
| **OPEN / UNCHANGED** | Finding persists or continues to be observed under equivalent conditions |
| **CHANGED / UPDATED** | Logical finding persists, yet location, evidence, severity, or conditions changed |
| **REOPENED** | Previously verified closed finding reappeared |
| **NOT_OBSERVED** | Absent in current scan, yet **closure criteria are not met** |
| **PENDING_VERIFICATION** | Potential fix exists; awaiting in-scope scan / regression test |
| **FIXED / CLOSED** | Valid evidence confirms the weakness was remediated per policy |
| **FALSE_POSITIVE** | False report on verified risk path with recorded rationale |
| **ACCEPTED_RISK / SUPPRESSED** | Risk accepted or alert exempted under time-bound decision |
| **INCONCLUSIVE** | Insufficient data to determine current status |

These state names are an **internal management model**, not a fixed enum from Semgrep/ZAP/SARIF. You can store `triageVerdict`, `remediationState`, and `observationState` separately rather than cramming independent axes into one enum.

### 16.2. Illustrative State Machine

```mermaid
flowchart TD
    A["NEW"] --> B["OPEN / UNCHANGED"]
    B --> C["CHANGED / UPDATED"]
    C --> B
    B --> D["PENDING_VERIFICATION"]
    D --> E{"Coverage + fix evidence OK?"}
    E -->|"Yes"| F["FIXED / CLOSED"]
    E -->|"No"| G["NOT_OBSERVED / INCONCLUSIVE"]
    G --> B
    F --> H{"Reappears with validated match?"}
    H -->|"Yes"| I["REOPENED"]
    I --> B
    B --> J["FALSE_POSITIVE\nwith rationale"]
    B --> K["ACCEPTED_RISK\nwith expiry"]
```

**Not every finding must pass through every state.** If initial triage proves code is safe, close as false positive; if risk is accepted within an expiration window, observations still continue. All state transitions need an audit trail.

### 16.3. “Not Observed” Is Not “Fixed”

A SAST finding may disappear in run R2 because:

1. The file and feature were deleted, truly removing the code path.
2. Scanner skipped the folder due to new exclude configs.
3. The rule was disabled or renamed.
4. Build/branch differed from the baseline.
5. Scan timed out or hit parser errors.
6. Results failed to upload due to network errors.
7. Normalizer/matcher failed to re-link the observation after an algorithm update.

Only the first case **might** be a fix, and even then inspect replacement code paths, tests, and deployments. In DAST, missing login or unseeded routes are very common reasons for **NOT_OBSERVED** instead of FIXED.

## 17. Closure Gates for FIXED Must Depend on Coverage

### 17.1. Conservative Policy Rule

A policy may require:

```text
MayCloseAsFixed(finding, currentRun) only if:
  - scan run COMPLETED and report imported cleanly
  - matching repository/service/build/branch baseline
  - rule family or detection capability remained active
  - relevant source paths/target endpoints were scanned
  - scope/authentication/role/tenant were verified
  - finding no longer observed on corresponding risk path
  - fix evidence or appropriate regression test exists
  - no unresolved matcher ambiguity
```

**Criteria depend on SAST vs DAST**: do not demand HTTP authentication for a pure source SAST scan, nor file parsing for a runtime-only DAST scan. Yet if any **applicable** condition fails, keep OPEN/PENDING/UNKNOWN rather than auto-closing.

### 17.2. SAST Coverage

Record:

- Expected vs actually analyzed source files/modules.
- Language parser/extractor errors.
- Whether generated code/wrappers were included per policy.
- Ruleset and analyzer versions.
- Any changes to rule exclusions/suppressions.
- Branch and commit confirming the exact baseline target.
- Any unexpected widening or narrowing of scan paths.

If `OrderService.java` dropped out of scan scope, seeing no findings in that file **is not fix evidence**.

### 17.3. DAST Coverage

Record:

- Actual target origin/build/release.
- Context include/exclude, spider/API imports.
- Routes/methods/parameters actually exercised.
- Auth verified? Right role/tenant?
- Fixtures and object permissions still valid?
- Scan policy still enables the check rule for that flaw?
- Required passive/active checks actually ran?
- App/proxy errors, redirects, timeouts, or WAF blocks?

**Example:** ZAP stops alerting on authorization for `GET /api/orders/{id}` because the user got logged out. That is an **auth/coverage gap**, not proof BOLA was fixed.

### 17.4. Control Predicate Sketch

```text
EligibleForClosure =
    FindingNotObserved
    AND ComparableScope
    AND ScannerCapabilityVerified
    AND RequiredRegressionEvidence
    AND NoAmbiguousMatching
```

Do not treat this formula as a complete algorithm; define each predicate explicitly in module policy. For findings triaged HIGH/CRITICAL, human review and approval are usually required before closure.

## 18. Principled Baseline Reconciliation Across Runs

### 18.1. Baseline Is Not Necessarily “The Most Recent Run”

A PR scan may differ from the main branch, using test configs or altered dependencies. Comparing against a failed staging run yields bogus deltas. Choose appropriate baselines:

- **Default branch baseline** for PR source evaluation.
- **Same asset/environment** for pre-release DAST.
- **Last known-good completed scan** with comparable scope.
- **Release baseline** for tracking risk across deployed releases.

**Never compare production DAST against simulated staging scans to declare production fixed.** Correlate them if helpful, while tracking per-deployment evidence independently.

### 18.2. Reconciliation Pseudocode

```text
for each observation in currentRun:
    normalize + fingerprint
    candidates = findExistingFindings(sameAssetAndWeakness)
    match = exactOrReviewedMatch(observation, candidates)

    if match is unique and strong:
        link observation to existing finding
        record change / reappearance / severity movement
    else if candidates are ambiguous:
        queue manual review, do not merge automatically
    else:
        create stable findingId and record NEW

for each existing finding not linked in currentRun:
    if relevant detection/coverage/identity comparability NOT verified:
        mark NOT_OBSERVED or INCONCLUSIVE
    else:
        evaluate FIXED only with required regression evidence/policy

persist all decisions with algorithmVersion + actor + evidence
```

**Crucial:** the second loop must not scan every finding across the entire organization—only existing findings inside the **asset/rule/scope** that `currentRun` was responsible for covering.

### 18.3. Idempotency and Retries

If CI delivers the same report three times due to network retries, the tracker must:

- Recognize `scanRunId` and report identity.
- Never mint three new findings.
- Never repeat `OPEN → REOPENED` transitions three times.
- Never triple-count metrics or SLA timers.
- Use transactions or unique-constraint upserts properly.
- Retain import retry and parse-error logs for auditing.

## 19. Historical Storage: Reference Database Schema

A minimal relational design:

```sql
CREATE TABLE findings (
  finding_id         VARCHAR(80) PRIMARY KEY,
  asset_id           VARCHAR(160) NOT NULL,
  weakness_class     VARCHAR(160) NOT NULL,
  remediation_state  VARCHAR(40) NOT NULL,
  triage_verdict     VARCHAR(40),
  first_seen_run_id  VARCHAR(120) NOT NULL,
  last_seen_run_id   VARCHAR(120)
);

CREATE TABLE scan_runs (
  run_id             VARCHAR(120) PRIMARY KEY,
  asset_id           VARCHAR(160) NOT NULL,
  engine             VARCHAR(60) NOT NULL,
  tool_version       VARCHAR(100),
  commit_id          VARCHAR(100),
  scope_digest       VARCHAR(128),
  completion_status  VARCHAR(40) NOT NULL,
  coverage_verified  BOOLEAN NOT NULL
);

CREATE TABLE observations (
  observation_id     VARCHAR(120) PRIMARY KEY,
  run_id             VARCHAR(120) NOT NULL,
  finding_id         VARCHAR(80),
  native_rule_id     VARCHAR(240),
  candidate_key      VARCHAR(240),
  redacted_evidence  VARCHAR(500),
  FOREIGN KEY (run_id) REFERENCES scan_runs(run_id),
  FOREIGN KEY (finding_id) REFERENCES findings(finding_id)
);

CREATE TABLE finding_fingerprint_aliases (
  finding_id         VARCHAR(80) NOT NULL,
  algorithm_version  VARCHAR(40) NOT NULL,
  fingerprint        VARCHAR(240) NOT NULL,
  review_status      VARCHAR(40) NOT NULL
);
```

**This is a conceptual schema**, not production-ready: it omits unique constraints, indexes, org/tenant isolation, asset mappings, reviewer audits, lifecycle transitions, root-cause links, alias provenance, migrations, and access policies.

### 19.1. Additional Tables/Relations to Include

- `finding_risk_paths`: one or more risk paths with policy scope.
- `finding_links`: `duplicate-of`, `caused-by`, `corroborated-by`, `supersedes`.
- `triage_decisions`: reviewer, verdict, rationale, evidence, approval/expiry.
- `suppression_scopes`: rule/service/path/risk context/expiration.
- `coverage_snapshots`: files/routes/identities/scan policies per run.
- `tool_rule_mappings`: namespaces and rule ID mappings across versions.
- `identity_migrations`: old fingerprint → new fingerprint / split/merge audit.
- `scanner_raw_artifacts`: pointers to protected artifacts; never store secrets in queryable tables.
- `reconciliation_events`: event-sourcing or append-only log to undo bad merges/closures.

### 19.2. Privacy and Access Control

Fingerprints can reveal project structure through paths/symbols/routes if exposed publicly; raw request records can contain sensitive details. Restrict access to authorized teams, **redact before ingestion**, bound retention, and never store plaintext secrets in messages or evidence.

## 20. Triage and Suppressions Must Follow Scoped Findings

### 20.1. False Positives Need Evidence, Not Just “Ignore”

For example, Semgrep flags SQL injection, yet the real source is a server-generated constant and the helper uses bind parameters one step deeper than the rule understands. The reviewer records:

```text
findingId: FIND-2841
verdict: FALSE_POSITIVE
scope: risk path through OrderService.searchOrders only
evidence:
  - source mapping
  - parameterized query implementation
  - regression test
ruleVersion: security-rules-v12
reviewedAt: 2026-12-07
nextReview: after relevant code/rule change
```

Never delete alerts from history, and never suppress all `CWE-89` across the entire service. When source/sink paths change or rules upgrade, trigger re-review of suppressions.

### 20.2. Suppression and Stable Identity Are Not the Same Thing

**Suppression** says “within this scope, results do not trigger alerts/gates per policy.” **Identity** says “which issue is this?” A suppression can bind to:

- Logical finding ID.
- Rule + code anchor + business context.
- Tool-native result ID (tool-dependent).
- File path/line (fragile after refactoring).
- Accepted risk with owner, rationale, and expiration.

**Overly broad suppressions destroy coverage**, while overly narrow ones break on line shifts. Track reason, approval/expiry, and inspect new candidate paths rather than silently ignoring them.

### 20.3. When a Fixed Finding Reappears

If `FIND-2841` was FIXED with regression tests and a later merge reintroduces an equivalent bug on **the same logical risk path**, mark it `REOPENED` with the new observation and commit. If it appears in an independent module via copy-paste, create a new finding linked via `same-root-cause-pattern`; do not automatically call it reopened, or ownership and SLA metrics skew.

### 20.4. When One Finding Splits Into Two

If an initial finding was overly broad and review uncovers two independent risk paths:

1. Preserve history and record the split decision.
2. Assign distinct finding IDs to the two separate issues.
3. Reassign matching observations and test cases with justification.
4. Never copy `FIXED`/`FALSE_POSITIVE` states blindly to both if evidence covers only one.
5. Create `supersedes/split-from` links so historical metrics remain explainable.
6. Align owners and SLAs for each issue.

**Never erase old history to “clean up the dashboard”**; auditing identity changes is the whole point.

## 21. Dashboards and Metrics: Never Count Raw Alerts as Vulnerability Counts

### 21.1. Metrics to Keep Distinct

| Metric | Definition | Easy Misinterpretation |
|---|---|---|
| **Raw observations** | Total records emitted by scanners | Multiple tools/runs may report one issue |
| **Unique logical findings** | Issues after policy-based correlation | Accuracy depends on the matcher |
| **Root cause groups** | Remediation clusters | One group may hold multiple risk paths |
| **New findings** | New finding IDs after baseline matching | Rule upgrades can cause artificial spikes |
| **Reopened findings** | Closed findings verified back again | Do not mix with copy-pasted new issues |
| **Fixed findings** | Issues passing closure gates | Never infer from “no alert” |
| **NOT_OBSERVED** | Absent yet missing closure criteria | Never count as fixed |
| **Coverage rate** | Share of target files/operations/identities actually checked | Do not average a single number across all scanners |
| **Match precision** | Ratio of auto-matches verified truly same in audit sample | Bad merges pose severe risk |
| **Match recall** | Ratio of equivalent observations properly linked | Missed matches cause noisy fake new alerts |
| **Review queue rate** | Ratio of ambiguous candidates needing human triage | Too low may mean reckless auto-merging |

### 21.2. Example: Changed Alert Counts Do Not Equal Changed Risk

```text
Run R1:
  Semgrep 40 raw alerts
  CodeQL 25 raw alerts
  ZAP 15 raw alerts
  After dedup/review: 38 logical findings

Run R2:
  Semgrep 52 raw alerts (ruleset added checks)
  CodeQL 27 raw alerts (line/path drift)
  ZAP 10 raw alerts (some endpoints lost auth)

Wrong:
  "Risk dropped because ZAP fell to 10."
  "14 new vulnerabilities because Semgrep went 40 → 52."

Right:
  Reconcile across matched scope/ruleset and identity,
  report additions/updates/reopens separately,
  flag the unauthenticated ZAP endpoints as a coverage gap.
```

Synthetic numbers are illustrative, not real results. When presenting metrics, separate **tool drift**, **coverage drift**, and **true risk drift**.

## 22. CI/CD Integration: No False Closures, No Fake New Alerts

### 22.1. Suggested Pipeline

```mermaid
flowchart TD
    A["PR / scheduled scan / release"] --> B["Record run metadata\ncommit + tool + ruleset + scope"]
    B --> C["Semgrep / CodeQL / ZAP\nin proper context"]
    C --> D["Validate report schema\ncompletion + parse errors"]
    D --> E["Normalize + candidate fingerprints\nalgorithm version"]
    E --> F["Match findings\nexact / candidate / review"]
    F --> G["Link observations to finding IDs\nand risk paths"]
    G --> H["Coverage gate\nfiles/routes/auth/rules"]
    H --> I{"Eligible for closure?"}
    I -->|"No"| J["Keep NOT_OBSERVED /\nINCONCLUSIVE open"]
    I -->|"Yes"| K["FIXED per policy\nand regression evidence"]
    J --> L["Report delta + audit history"]
    K --> L
    L --> M["Security gate / notifications\nredacted artifacts"]
```

### 22.2. “Scan Success” Indicators Must Be Explicit

A scan can:

- Finish with process exit code 0.
- Import its report cleanly.
- Yet miss critical code or fail authentication.
- And even skip the exact rule needed for baseline comparison.

Therefore separate:

```text
executionStatus: COMPLETED
ingestionStatus: PARSED
coverageStatus: INCOMPLETE
securityConclusion: INCONCLUSIVE
```

Never collapse everything to `PASS` simply because the pipeline succeeded technically.

### 22.3. New Finding Gate vs Existing Finding Gate

- **New finding gate:** blocks builds on new findings at policy thresholds, after excluding reviewed false positives and verifying it is not ID drift.
- **Existing finding gate:** tracks open findings, SLAs, owners, and risk acceptances.
- **Closure gate:** closes only when fix evidence + coverage pass; otherwise keeps open state.
- **Change gate:** if a rule upgrade or normalizer change causes abnormal finding shifts, require investigation rather than calling it progress or regression.
- **Review gate:** routes ambiguous matches to review queues; set risk-based limits instead of silently merging.

### 22.4. Normalizer Changes Need Canary/Regression Fixtures

Whenever updating a fingerprint algorithm (e.g., v2 → v3):

1. Take a synthetic/redacted corpus with expected groupings.
2. Run old and new normalizers side by side on the same data.
3. Compare split/merge rates.
4. Test edge cases: line drift, file renames, shared sink with distinct sources, and DAST route templates.
5. Record rollback-capable alias migrations.
6. Never overwrite existing `findingId`s just because `candidateKey` changed.
7. Monitor match precision/recall after rollout.

## 23. Test Suite for Matching Algorithms

A stable identity system needs **its own tests**, not only application vulnerability tests.

### 23.1. Unit Fixtures

| Test | Change Between R1/R2 | Expected |
|---|---|---|
| `ID-01` | Only `startLine`/`endLine` changed | SAME finding |
| `ID-02` | Only message/severity changed | SAME finding, observation updated |
| `ID-03` | JSON key ordering differs | SAME candidate fingerprint |
| `ID-04` | Windows vs Linux CI with equivalent repo-relative path | SAME |
| `ID-05` | File renamed/moved, same function/taint path, clear evidence | MATCH candidate + policy-based review |
| `ID-06` | Same snippet copied into two independent modules | TWO findings |
| `ID-07` | Same sink; user search vs admin export sources | KEEP separate risk paths |
| `ID-08` | Rule ID renamed with approved mapping | SAME finding via alias/review |
| `ID-09` | Rule split into two semantically distinct checks | REVIEW/SPLIT, never auto-merge |
| `ID-10` | ZAP raw URL changes concrete object IDs under same verified route/role | SAME candidate |
| `ID-11` | Same URL yet GET vs DELETE | DIFFERENT operation/risk context |
| `ID-12` | Same route yet tenant A own vs A→B cross-tenant BOLA | DIFFERENT security scenario |
| `ID-13` | ZAP scan loses authentication | NOT_OBSERVED, never FIXED |
| `ID-14` | Semgrep excludes file holding old finding | NOT_OBSERVED |
| `ID-15` | Report import retried twice | No duplicate finding/observation |
| `ID-16` | FIXED finding detected again in verified scan | REOPENED |
| `ID-17` | Two close candidates with similar scores | HUMAN_REVIEW |
| `ID-18` | Hash inputs contain a real token | REJECT/REDACT before hashing |
| `ID-19` | Normalization algorithm version upgraded | Alias migration, stable `findingId` |
| `ID-20` | Service migrated to new repository with verified lineage | Review/migration, never bulk auto-close |

### 23.2. Conceptual Property-Based Tests

```text
Property 1: deterministic
  same normalized identity ⇒ same fingerprint under same algorithmVersion

Property 2: canonical key order
  reordering JSON object keys ⇒ unchanged fingerprint

Property 3: severity independence
  changing only severity ⇒ unchanged candidate identity

Property 4: run independence
  changing scan timestamp/run ID ⇒ unchanged logical candidate

Property 5: scope discrimination
  changing service or security boundary ⇒ not silently merged

Property 6: coverage-safe closure
  incomplete scan ⇒ never auto-FIXED

Property 7: ingestion idempotence
  same run/report repeated ⇒ no duplicated durable observations
```

**Property tests alone cannot prove semantic equivalence** between two code paths; pair them with a human-reviewed corpus. Across multiple tool versions, version fixture inputs/outputs separately.

### 23.3. Collision Handling

Even when using SHA-256, the system should:

- Never treat matching hashes as absolute proof of semantic equivalence.
- Verify asset namespace and critical identity attributes.
- Avoid truncating digests excessively and using them as primary DB keys.
- Store redacted canonical identity fields so matches remain explainable.
- Support splitting two findings merged in error.
- Never allow untrusted scanner report text to act as data-mutation directives.

## 24. Real-World Scenarios Requiring Triage

### Scenario A — Only Line Numbers Shifted

**R1:** CodeQL reports injection at `OrderService.java:86`. **R2:** same code path at line 116 after adding imports.

**Handling:** Compare asset, rule family, symbol, source/sink path, and code context. If equivalent, link R2's observation to `FIND-2841`; do not create `NEW` or close the old issue.

### Scenario B — Code Copied to a New Service

**R1:** XSS in `profile-web`. **R2:** a similar component appears in `admin-web`, while the old one remains.

**Handling:** Different assets and exposure contexts. Do not merge merely because code hash and CWE-79 match. You may link them to a shared remediation pattern, yet keep two findings if both require separate fixes/tests.

### Scenario C — ZAP Stops Alerting Because Session Logged Out

**R1:** ZAP tests authenticated API and finds missing header. **R2:** scanner gets `200` login page and API is never hit.

**Handling:** `AUTH_NOT_VERIFIED` or `COVERAGE_GAP`; never mark fixed. Fix login/session setup, seed endpoints properly, re-run, and inspect live responses.

### Scenario D — Same CWE, Two Independent Sources

Semgrep and CodeQL flag the same SQL sink; dataflow reveals two sources: user `search` query and admin `export` filter.

**Handling:** May share a helper root cause, yet never erase one risk path. Even if the tracker uses one remediation ticket, keep both test cases and closure conditions.

### Scenario E — Rule Upgraded, ID Renamed

Rule `audit/sql-concat` is replaced by `java/sql-query-construction`, with changed message and severity; code location/logic stayed identical.

**Handling:** Use an approved rule-family mapping and comparative evidence; keep `findingId`, store fingerprint alias and version. Do not treat every alert as brand-new findings.

### Scenario F — Code Moved and Cloned

A method is moved from `OrderService` to `OrderQueryService`, yet the developer leaves a copy in the old service.

**Handling:** Insufficient basis for a 1→1 snippet-hash match. Two findings may exist; inspect Git change context/call sites and live execution paths. Avoid transitive merges.

### Scenario G — ZAP URL Contains Fresh IDs Per Run

`/orders/ord-a-101` in R1, `/orders/ord-a-402` in R2 with the same role/scenario and route template.

**Handling:** If API inventory confirms `/orders/{orderId}` with identical policy/risk conditions, they can match. If R2 was cross-tenant while R1 was own-object, keep the scenarios distinct.

### Scenario H — Finding Vanished Because Rule Was Disabled

R1 CodeQL had `java/sql-injection` enabled; R2 ruleset omitted that query and reported 0.

**Handling:** Capability gap; `NOT_OBSERVED`, not FIXED. Record ruleset diff and require an equivalent re-run or alternative fix verification.

### Scenario I — False Positive Reborn After Refactor

A reviewer marked a finding `FALSE_POSITIVE`, then a refactor renamed the symbol, changing the fingerprint. The tool reports it again as NEW.

**Handling:** Inspect the exact risk path, guard, and new code. If the same finding/assumption holds, link the alias and keep the justified verdict; if the refactor altered guards or inputs, require **re-triage** rather than keeping a permanent suppression blindly.

## 25. Practical Exercises

### Exercise 1 — Separate Four Identifiers

A report has `scanRunId=R427`, `ruleId=java/sql-injection`, `path=src/OrderService.java`, `line=42`.

**Task:** propose `observationId`, `findingId`, and `candidateKey`; explain which should change per run and which persists long-term.

**Guidance:** observation binds to R427, `findingId` is durably minted by the tracker, `candidateKey` comes from normalized identity + version; `ruleId` alone cannot serve as `findingId`.

### Exercise 2 — Adding 30 Lines of Code

R1 finding at line 86; R2 at 116, same symbol/source/sink.

**Question:** NEW or UNCHANGED? What must be checked before auto-matching?

**Hint:** Likely UNCHANGED; verify asset, rule family, data path, and ensure no second call site creates ambiguity.

### Exercise 3 — One Sink, Two Sources

`search(q)` and `export(filter)` both call `unsafeQueryHelper`.

**Task:** identify root cause group, risk paths, and regression tests. Should both observations be collapsed into a single one?

**Hint:** Root cause can be shared while risk paths/permissions differ; never lose either test. Finding granularity follows policy, yet separate exposures must stay tracked.

### Exercise 4 — SARIF Fingerprint Changed

CodeQL SARIF from R1 and R2 have equivalent `ruleId` and `locations`, yet `partialFingerprints` changed after a tool upgrade.

**Question:** Should NEW be created immediately?

**Hint:** No. Inspect version, symbol/flow, result semantics, and migrations; native partial fingerprints are signals, not sole identity.

### Exercise 5 — ZAP Failed to Log In

Run R1 saw a finding on a private endpoint; run R2 hit only the login page and reported zero alerts.

**Task:** assign state and list at least four conditions required before closure.

**Hint:** `NOT_OBSERVED/AUTH_NOT_VERIFIED`; verify login, endpoint, method/param, scan policy, build/coverage, and regression evidence.

### Exercise 6 — URL Templates and Scenarios

R1 ZAP alerts on `GET /api/orders/ord-a-101`, R2 on `GET /api/orders/ord-b-999`. Both use route template `/api/orders/{id}`; R1 caller is owner, R2 caller is another tenant.

**Question:** Can the same fingerprint be used?

**Hint:** Not automatically; different security scenarios may represent independent risks. Keep caller–target ownership/tenant relationships in identity or risk paths.

### Exercise 7 — Idempotent Import

CI sends the same SARIF file three times on retries. The current system creates three findings.

**Task:** propose unique keys/upserts and evidence to store.

**Hint:** `scanRunId`/report identity/observation identity, fingerprint, and finding matching logic; retries must never trigger repeated state transitions.

### Exercise 8 — Line-Based Suppression

A developer suppressed an alert at `src/File.java:20`. After adding comments, the line moved to 33 and the suppression broke.

**Question:** how to keep it stable without suppressing the whole file?

**Hint:** bind suppression to `findingId`/risk-path anchor/rule with expiration; verify after refactors whether the path still matches; never silence rules globally.

### Exercise 9 — Comparing Algorithm Versions

Normalizer v2 used `file+line`; v3 uses `symbol+source+sink`. On a 100-observation corpus, v3 merges 12 pairs that v2 treated as distinct.

**Task:** build a review workflow to verify right vs wrong merges and map `findingId`s.

**Hint:** manual gold set, precision/recall, check clones/multi-source; record aliases and split/merge audits without bulk-rewriting `findingId`s.

### Exercise 10 — Designing a Quality Gate

R1 had 20 logical findings. R2 has 16 observations, yet Semgrep skipped 3 files and ZAP lacked API auth. A dashboard reports “4 fixed.”

**Question:** What is wrong? Propose mandatory statuses/checks.

**Hint:** 4 missing does not equal fixed; verify comparable coverage, active ruleset, paths/endpoints, auth, and regression evidence. Never auto-close when scope is incomplete.

### Exercise 11 — Alert Count Spiked on Dashboard

After a Semgrep ruleset upgrade, raw alerts rose from 30 to 45. Only 5 new logical findings were confirmed; 10 alerts came from rule/fingerprint changes.

**Question:** how to present metrics without claiming “50% more vulnerabilities”?

**Hint:** separate raw alerts, unique findings, new/updated/reopened, rule coverage drift, auto-match confidence, and review queue.

### Exercise 12 — HMAC and Sensitive Data

A team wants to put customer emails and bearer tokens into `candidateKey` and SHA-256 hash them.

**Question:** What are the problems and safer alternatives?

**Hint:** keep secrets/PII out of identity; use non-sensitive business metadata, aliases, or HMAC only when tracking guessable values is truly necessary, with proper key/rotation/audit management.

## 26. Checklist for Creating and Operating Stable Identities

- [ ] Distinguished scan run, observation, logical finding, risk path, and root cause.
- [ ] `findingId` is issued by the tracker and stored durably, independent of line numbers.
- [ ] Candidate fingerprints include a schema/algorithm version.
- [ ] Stable asset namespace established: org/repo/service/app per ownership.
- [ ] Never used CWE/`ruleId`/message/severity alone as finding identity.
- [ ] SAST anchors include source/sink/symbol/location where supported by the tool.
- [ ] DAST anchors include app/route template/method/param and auth scenario.
- [ ] Never mixed production and staging findings, or findings across different services.
- [ ] Path normalization tested on Windows/Linux and Git renames/copies.
- [ ] URL normalization relies on route inventory without stripping trust boundaries.
- [ ] Query values/tokens/cookies/PII excluded from fingerprints and artifacts.
- [ ] Canonical serialization, hash algorithm, and collision policy explicitly defined.
- [ ] Native fingerprints from Semgrep, CodeQL/SARIF, and ZAP properly namespaced.
- [ ] Never assumed tool-native fingerprints stay immutable after upgrades/refactors.
- [ ] Rule taxonomy mappings and migrations maintained for rule renames/splits/merges.
- [ ] Matching uses exact/strong/ambiguous tiers with recorded decision rationale.
- [ ] No transitive merges based solely on similarity scores.
- [ ] Never merged two independent risk paths solely due to shared sink or CWE.
- [ ] Cross-tool correlation uses evidence, not just title/severity.
- [ ] Audited merges/splits with ability to roll back incorrect identity mappings.
- [ ] Triage/false-positive/suppression records carry owner, evidence, and expiration.
- [ ] Scan runs record tool version, ruleset, commit/build, branch, config, and scope.
- [ ] Scan ingestion is idempotent across retries and duplicate uploads.
- [ ] Closure gates require comparable coverage and regression evidence.
- [ ] SAST coverage verifies relevant files and rules were analyzed.
- [ ] DAST coverage verifies endpoints/methods/roles/tenants/auth.
- [ ] `NOT_OBSERVED` never auto-transitions to `FIXED`.
- [ ] `INCONCLUSIVE` and ambiguities route to human review queues.
- [ ] FIXED findings reappearing on the same logical path evaluate as `REOPENED` with evidence.
- [ ] Metrics separate raw observations, logical findings, root causes, and coverage.
- [ ] Fingerprint algorithm validated with gold fixtures and precision/recall checks.
- [ ] CI/CD never substitutes “exit code 0” for complete coverage.
- [ ] Artifacts/evidence redacted, access-controlled, and retained per policy.

**Conclusion:** Stable finding identity is not just a hash function; it is a **versioned data contract and matching workflow** bridging SAST, DAST, source code, assets, security boundaries, and triage history. `findingId` must stay durable enough to preserve owners/SLAs/decisions, while `fingerprint` serves as an **evolvable signal** connecting observations to the right issue. Determining whether an alert is **new, persistent, reopened, or fixed** requires proving both **semantic equivalence** and **comparable scan coverage**. Only by combining tested normalization, human-reviewed matching, audit trails, redacted data, and conservative CI/CD gates will dashboards reflect true security posture rather than line-number churn, tool upgrades, or scanner blind spots.

## References

- [OASIS SARIF v2.1.0](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) — run/result structure, locations, fingerprints, partialFingerprints, codeFlows, and baseline state.
- [GitHub Docs — SARIF support for code scanning](https://docs.github.com/en/code-security/code-scanning/integrating-with-code-scanning/sarif-support-for-code-scanning) — SARIF fields used for code scanning and alert tracking.
- [Semgrep Documentation](https://semgrep.dev/docs/) — JSON output, rules, dataflow, and triage; verify against your exact schema/version.
- [CodeQL Documentation](https://codeql.github.com/docs/) — dataflow/path queries and interpreting findings.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — alert APIs/reports, Context, authentication, scan policies, and interpretation.
- [OWASP Application Security Verification Standard](https://owasp.org/www-project-application-security-verification-standard/) — security verification requirements and proof scope.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — verifying findings and coverage on live applications.
- [MITRE CWE](https://cwe.mitre.org/) — weakness classification; CWE is not an instance identifier.
- [NIST SSDF](https://csrc.nist.gov/Projects/ssdf) — secure software development practices, verification, and issue tracking.
