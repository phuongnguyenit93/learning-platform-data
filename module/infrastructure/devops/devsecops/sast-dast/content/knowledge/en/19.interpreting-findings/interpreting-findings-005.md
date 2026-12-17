# Normalizing Findings and Exchanging Results Using SARIF Where Supported

## Learning Objectives

After this lesson, you will be able to:

- Explain what **SARIF (Static Analysis Results Interchange Format)** is, why security results from multiple tools need normalization, and what a SARIF file **cannot guarantee**.
- Read the **SARIF 2.1.0** structure including version, runs, tool.driver, rules, results, ruleId, level, message, locations, codeFlows, and fingerprints.
- Export or ingest results from **Semgrep** and **CodeQL** in formats supported by the tool version; recognize when you should not assume **OWASP ZAP** provides a SARIF exporter.
- Design a pipeline that maps alerts from multiple sources **without losing original evidence** and without conflating severity, confidence, triage status, and priority.
- Distinguish new findings, existing findings, changed findings, duplicate records, false positives, and cases that **cannot be reliably linked** between SAST and DAST.
- Control sensitive data inside artifacts, store audit traces, validate formatting errors, and integrate finding exchange into **CI/CD**.
- Practice reading SARIF, classifying test cases, building canonical finding records, and designing evidence-based gates.

## 1. Why Do We Need a Result Interchange Format?

In the **DEVSECOPS_SAST_DAST** module, we need to distinguish and coordinate:

- **SAST:** examines source code, syntax, and data flow to locate potentially vulnerable areas before running the application. For example, Semgrep or CodeQL detects request data flowing to a dangerous sink.
- **DAST:** sends requests to a running application, observing HTTP responses, sessions, effects, and runtime evidence. For example, OWASP ZAP alerts on a missing header or an API returning out-of-privilege data.
- **Triage:** verifies findings, classifies false positives/insufficient evidence, links owners, and decides whether remediation or release gating is required.

Tools often produce **different output formats**: JSON, SARIF, CSV, HTML, XML, logs, or custom reports. If a pipeline aggregates merely by copying every alert into one flat list, common problems follow:

- The same code location is scanned twice and counted as two vulnerabilities.
- Tools using **severity** with incompatible semantics get arbitrarily merged into HIGH/CRITICAL labels.
- **Source → sink data paths**, line locations, commits, or HTTP evidence are lost during conversion.
- An unverified alert gets counted as an exploitable vulnerability.
- An old finding reappears on every pull request due to missing baseline/stable identity.
- Sensitive details from requests, file paths, URLs, or code snippets leak into artifacts/reports.

**SARIF** is a standardized JSON format for **exchanging analysis results** between tools, storage platforms, and review systems. SARIF is not a scanner, does not run SAST/DAST itself, does not verify exploitability, and does not define an organization's release policy.

### 1.1. When Is SARIF Valuable?

| Need | What SARIF Supports | What Still Needs Separate Handling |
|---|---|---|
| Surfacing SAST results in a code review UI | Rules, messages, code locations, flows, metadata when present | Verifying rules, input sources, and reachability |
| Exchanging results between pipeline and code scanning platforms | Unified data structure with version/schema | Confirming platform supports the exact version and fields |
| Tracking findings across scan runs | Fingerprints, rule identity, locations, baseline metadata | Designing identity and measuring stability across line shifts |
| Sharing findings across teams | Messages, tool, rule, code location, references | Owner, business impact, SLA, triage status |
| Relating SAST and DAST | Shared identifiers and external correlation | Never assuming a DAST finding maps directly to source lines |
| Preserving dataflow paths | codeFlows and related locations if exporter supplies them | Never inventing unverified flow paths |
| Evaluating changes per commit | Version metadata, artifact URIs, and baselines | Pipeline must bind each scan to the exact revision |

**Core rule:** Use SARIF **only when the tool or converter has verified support**. Otherwise, keep the native format and store a common triage record; never construct a file named `.sarif` with invalid schema or missing essential data and treat it as a successful integration.

## 2. What Is SARIF and Its Version Scope?

**SARIF** stands for *Static Analysis Results Interchange Format*. **SARIF 2.1.0** is the OASIS standard version commonly used by code scanning platforms. Although its name emphasizes *static analysis*, SARIF's structure can represent other analysis outputs if tools/converters do so properly; however, **that does not mean every DAST finding belongs displayed as a source-code line alert**.

A basic SARIF file:

~~~text
report.sarif (JSON, version 2.1.0)
 |
 +-- version
 +-- $schema (optional)
 +-- runs[]
      |
      +-- tool
      |    +-- driver
      |         +-- name
      |         +-- rules[]
      |
      +-- artifacts[] (optional)
      +-- invocations[] (optional)
      +-- results[]
           +-- ruleId
           +-- level
           +-- message
           +-- locations[]
           +-- codeFlows[] (optional)
           +-- fingerprints / partialFingerprints (optional)
           +-- properties (optional)
           +-- suppressions (optional)
~~~

**A single file can contain multiple runs**; each run represents one tool/analysis execution with its corresponding context. One tool may emit detailed rule definitions, results, flow data, and metadata; another may emit only a subset.

### 2.1. Fields to Read First

| SARIF Field | Meaning | Common Pitfall |
|---|---|---|
| version | SARIF specification version, e.g., 2.1.0 | Confusing with Semgrep/CodeQL version |
| $schema | JSON schema reference URI, usually optional | Presence of URI does not mean schema validation passed |
| runs | Analysis runs | Summing results across runs without checking if scopes match |
| tool.driver.name | Detecting tool name | Merging rules from two tools just because `ruleId` looks similar |
| tool.driver.rules | Rule definitions, descriptions, metadata | Rule description is not runtime proof |
| results | Findings reported by the run | Not automatically equal to unique vulnerabilities |
| ruleId | ID of the rule cited by the result | Must link to tool and rule definition |
| level | Notification level of the finding | Not CVSS severity or universal triage priority |
| message.text | Tool's explanation | May be truncated, lack context, or contain sensitive data |
| locations | Points/regions attached to the result | DAST may lack source lines |
| codeFlows | Modeled dataflow/event steps | Not always present; does not equal real exploit |
| fingerprints | Identifiers created by tool/pipeline | Not guaranteed stable if calculation changes |
| properties | Tool-specific extended metadata | May follow proprietary conventions, not a universal severity schema |

### 2.2. Notification Level Does Not Equal Severity

SARIF 2.1.0 uses **level** values such as:

| level | Typical UI Interpretation | What Not to Infer |
|---|---|---|
| error | Result tool treats as an error needing attention | Not necessarily a critical vulnerability |
| warning | Alert worth reviewing | Not necessarily medium severity |
| note | Informational/advisory | Not guaranteed risk-free |
| none | No standard notification level | Not automatically a false positive |

Categories like **Critical, High, Medium, Low**, confidence, CVSS, and remediation priority **are not fixed mappings from `level`**. Some exporters or platforms use dedicated fields inside `properties`, `tags`, or rule metadata to convey security severity. Read documentation and exact versions of the receiving ecosystem before mapping.

Specifically, never map **SARIF level=error → verified CRITICAL** on a dashboard. An `error` finding might be a code-quality defect, while a `warning` might be a severe security flaw. **Severity** must rely on tool definitions, organizational policy, and verified real-world impact.

## 3. Minimal Yet Contextual SARIF Example

Suppose in a Java/Spring lab, an internal SAST rule flags concatenating untrusted data into a SQL query. Illustrative SARIF file:

~~~json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "ExampleSAST",
          "version": "1.0.0",
          "rules": [
            {
              "id": "lab.java.sql-concat",
              "shortDescription": {
                "text": "Review dynamic SQL construction"
              },
              "fullDescription": {
                "text": "Untrusted values may reach a SQL query string."
              },
              "defaultConfiguration": {
                "level": "warning"
              }
            }
          ]
        }
      },
      "results": [
        {
          "ruleId": "lab.java.sql-concat",
          "level": "warning",
          "message": {
            "text": "Review user-controlled input in SQL construction."
          },
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "src/main/java/example/ReportRepository.java"
                },
                "region": {
                  "startLine": 48,
                  "startColumn": 9
                }
              }
            }
          ]
        }
      ]
    }
  ]
}
~~~

**Note:** ExampleSAST is a **hypothetical exercise tool**, not an actual report produced by Semgrep/CodeQL; line locations are fixtures. This JSON illustrates SARIF 2.1.0 structure and carries no real source-code or runtime evidence.

### 3.1. Reading the Example Step by Step

1. **version** indicates the **format** version; not the tool version.
2. **runs[0].tool.driver.name** identifies the run's detector: ExampleSAST.
3. **rules[0].id** defines **a rule**; **results[0].ruleId** references that ID.
4. **level: warning** reflects notification level; no field confirms business severity.
5. **message.text** states a **hypothesis** about untrusted data.
6. **locations[0].physicalLocation.artifactLocation.uri** points to the **file in the repo**.
7. **region.startLine=48** and **startColumn=9** are coordinates in the analyzed source.
8. There are no **codeFlows**: you cannot claim SARIF proved an HTTP source connects to the sink.
9. There is no fingerprint/baseline: you cannot rely on this example for stable matching across runs.

**Do not file a “SQL injection exploited” finding solely from this JSON.** Reviewers must still check whether the data is user-controlled, whether the query uses prepared statements/binding, whether the code is reachable, and what other controls exist.

### 3.2. Path and Line Number Rules

In SARIF, **artifactLocation.uri** is usually a URI relative to the repo/workspace or resolved via **uriBaseId**. **region.startLine** is 1-based. During ingestion:

- Bind findings to the exact **repository and commit/revision**.
- Normalize path separators and the scanner's root directory.
- Do not rewrite URIs to CI runner absolute paths on public artifacts.
- Do not assume a container source path automatically matches the code scanning UI's root.
- When **uriBaseId** is used, preserve URI base mappings per run context.
- If a file moved/renamed, rely on commits and baseline data; never take a new path and assume the old location is the same finding.

If an alert has no physical location (e.g., only an HTTP endpoint), do not **invent line numbers** just to force a tool to display an annotation.

## 4. Reading Data Flows and Extended Evidence in SARIF

### 4.1. A Result May Include `codeFlows`

Suppose CodeQL or a dataflow engine sees a request parameter passing through a service to query construction. An **abbreviated** SARIF result fragment might look like:

~~~json
{
  "ruleId": "lab.java.sql-concat",
  "level": "warning",
  "message": {
    "text": "Potential user-controlled value reaches SQL construction."
  },
  "locations": [
    {
      "physicalLocation": {
        "artifactLocation": {
          "uri": "src/main/java/example/ReportRepository.java"
        },
        "region": {
          "startLine": 48
        }
      }
    }
  ],
  "codeFlows": [
    {
      "threadFlows": [
        {
          "locations": [
            {
              "location": {
                "physicalLocation": {
                  "artifactLocation": {
                    "uri": "src/main/java/example/ReportController.java"
                  },
                  "region": {
                    "startLine": 22
                  }
                }
              }
            },
            {
              "location": {
                "physicalLocation": {
                  "artifactLocation": {
                    "uri": "src/main/java/example/ReportRepository.java"
                  },
                  "region": {
                    "startLine": 48
                  }
                }
              }
            }
          ]
        }
      ]
    }
  ]
}
~~~

This is a **result fragment**, not a complete SARIF file; to make a valid file, place it inside `runs[].results` of a proper SARIF document. Locations and rules are **illustrative fixtures**.

### 4.2. Distinguishing Primary Location from Flow Steps

- **Primary location:** Main anchor of the finding, usually the sink or the line a fixer should inspect.
- **Code flow:** One or more engine-modeled paths, such as an HTTP source value flowing through helpers to a sink.
- **Related locations:** Supporting locations such as configuration definitions, call sites, or guard conditions.
- **Logical locations:** Logical identifiers for functions, symbols, components, or scopes where appropriate.

Do not assume a `codeFlow` sequence automatically matches full runtime execution order; SAST models **feasible paths under engine assumptions**. When reading a flow, ask:

1. Is the source genuinely controlled by a client or less-trusted actor?
2. Does propagation pass through feasible conditional branches when the service runs?
3. Is there a context-appropriate guard or sanitizer unmodeled by the tool?
4. Does the sink actually perform a dangerous operation for that data type?
5. Is the endpoint deployed and is the principal authorized to reach that code branch?
6. Does integration/DAST evidence confirm or refute a concrete hypothesis?

For example, passing a string as a **prepared statement** parameter differs fundamentally from concatenating it directly into SQL. If a rule sees only string concatenation without knowing how the final query executes, actual SQL injection cannot be concluded yet.

### 4.3. Fingerprints and Baselines

SARIF permits metadata such as **fingerprints**, **partialFingerprints**, **baselineState**, and **suppressions**. These support matching/baselining/presentation when exporters and consumers support them; never treat them as proof of impact.

| Component | Purpose | Caution |
|---|---|---|
| fingerprints | Producer-generated identifiers | Calculation is not standardized across tools |
| partialFingerprints | Partial hashes, typically based on location/context | Can change when renaming files, editing code, or updating rules/algorithms |
| baselineState | Status vs baseline such as new, unchanged, updated, absent | Must know which commit/run is the baseline; do not assume tool compared accurately |
| suppressions | Can represent accepted/ignored result status | Does not automatically mean risk is gone |
| fixes | Automated fix suggestions when provided by tool | Never auto-apply without reviewing side effects |
| properties | Producer-extended metadata | Do not treat every custom property as a universal standard field |

**BaselineState=absent** can be meaningful inside a producer's baseline workflow, yet a missing finding in a newer scan does not guarantee it was fixed. It can disappear due to rule, scope, path, config changes, or tool errors. Distinguish **fixed**, **not observed**, and **out of coverage** in internal state.

### 4.4. Metadata Outside the Fixed Standard

Many platforms need additional details:

~~~text
repository, branch, commit SHA, scan started/completed at,
environment (dev/staging/prod), module, service, owner,
tool version, rule-pack version, profile/config,
triage status, severity rationale, proof, fix reference, deadline
~~~

Some can be represented in SARIF using corresponding fields or **properties**; others belong in a **governance manifest/record outside SARIF**.

Never stuff credentials, private HTTP bodies, or unredacted DAST results into `properties`. More importantly, **adding custom metadata does not guarantee consumers will display or store it**. Test a representative file through the receiving platform.

## 5. Exporting SARIF from Semgrep and CodeQL Where Supported

### 5.1. With Semgrep

Semgrep supports multiple output modes, and supported versions can export **SARIF**. Illustrative scan command in a test repo:

~~~bash
# Check flags and exit-code behavior against your installed Semgrep CLI.
semgrep scan --config p/security --sarif \
  --output semgrep.sarif .
~~~

Do not assume every edition/CLI version shares the same flags, rule registries, licenses, or dataflow trace output. Check **`--help` of the version pinned in CI**, test on fixtures, and verify the generated file:

- File is valid JSON with a SARIF version accepted by the consumer.
- `tool.driver.name` accurately identifies Semgrep or the actual producer.
- Rule IDs and descriptions match the ruleset executed.
- Code locations map to the **repo root** and commit of the scan.
- For taint-mode rules, keep `codeFlows`/traces only when supplied by the exporter; **never fabricate them**.
- Preserve severity, confidence, and tags in source fields or documented mappings.

A pattern-only Semgrep alert **is not a verified vulnerability**. For example, a rule spotting `ProcessBuilder` with `sh -c` accurately detects shell usage, yet you must check whether input comes from users and what controls exist.

### 5.2. With CodeQL

CodeQL provides mechanisms to export analysis results to SARIF. Illustrative syntax:

~~~bash
# Prepare CodeQL database and query suite per project.
# Exact format/suite names must be confirmed against your pinned CodeQL CLI.
codeql database analyze codeql-db codeql/java-queries \
  --format=sarifv2.1.0 \
  --output=codeql.sarif
~~~

In practice, **database, query pack/suite, code scanning category, language, and CodeQL CLI version** must match the repository. Some setups use format aliases like `sarif-latest` or integrated actions rather than direct CLI commands. Never mix exports from **different revisions** without preserving provenance.

When reading SARIF from CodeQL, note:

- **Source-to-sink** paths may appear under `codeFlows` when queries support it.
- Rule help, tags, severity metadata, and precision depend on the rule/query pack.
- Multiple results for the same rule may exist across different sources/sinks; do not merge by `ruleId` alone.
- Absence of findings does not prove code safety if database building was incomplete, languages went unanalyzed, or suites lacked relevant queries.
- Never infer runtime reachability, account permissions, or exploitability solely from static queries.

### 5.3. Keep Raw Output Alongside Exports

Each scan should retain **raw results** (under approved access control/retention), official SARIF exports, scan metadata, and secret-redacted tool logs.

Conceptual artifact package layout:

~~~text
security-report-package/
  scan-manifest.json
  semgrep.sarif
  codeql.sarif
  zap-native-report.json
  normalized-findings.json
  validation-summary.json
~~~

Not every file is mandatory; the layout illustrates a **provenance-traceable result bundle**. Specifically, never rename a native ZAP JSON report to `.sarif`.

## 6. ZAP and DAST: Convert Only with Genuine Support

### 6.1. Why DAST Results Are Hard to Represent Like SAST

SAST typically has:

~~~text
Rule: insecure-command-construction
Location: src/main/java/.../Service.java:52
Flow: request field -> helper -> shell sink
Commit: <source revision>
~~~

A DAST finding typically has:

~~~text
Tool: OWASP ZAP
Alert: possible missing security header
HTTP: GET https://app-staging.example.test/api/catalog
Evidence: response headers/body
Identity: ANON or test account
Environment: staging, deployment revision
~~~

DAST may not know source files or failing code lines. A missing header alert may originate from an **ingress/gateway** or CDN rather than Java code. If a converter forces every alert onto an arbitrary line of `Controller.java` just to satisfy a code scanning platform, the result becomes **misleading and harder to fix**.

### 6.2. Decision Process for Converting DAST to SARIF

1. **Check version and exporters** of ZAP or the integration in use: does a verified SARIF exporter exist, or only JSON/XML/HTML?
2. If using an internal/third-party converter, **read its mapping contract**, schema, URL/evidence storage, risk/confidence handling, and update process.
3. Test with **non-sensitive alert fixtures** through the consumer to verify what data is actually ingested.
4. For alerts without code locations, use **logical locations or supported properties** if accepted by the consumer; otherwise keep them in the native DAST report.
5. Never convert DAST risk/confidence to SARIF `level` or security severity using an unapproved formula.
6. Never drop HTTP method, host, route, identity, response evidence, test limits, or verification status.
7. Set **producer identity clearly** so consumers never mistake a DAST alert for a CodeQL result.

**Not converting may be the better choice.** A dedicated DAST dashboard linked to SAST findings via correlation IDs often preserves richer evidence than a stripped-down conversion missing HTTP context.

### 6.3. Intermediate DAST Record Instead of Faking SARIF

Illustrative unverified DAST finding:

~~~json
{
  "sourceTool": "OWASP ZAP",
  "sourceFormat": "native-json",
  "scannerAlertId": "EXAMPLE-ALERT-01",
  "title": "Potential security header issue",
  "url": "https://app-staging.example.test/public/catalog",
  "method": "GET",
  "environment": "staging",
  "actor": "ANON",
  "sourceRisk": "source-reported-risk",
  "sourceConfidence": "source-reported-confidence",
  "verificationStatus": "NEEDS_REVIEW",
  "evidenceRef": "redacted-test-trace-01",
  "codeLocation": null
}
~~~

This is an **illustrative internal schema**, neither SARIF nor a real ZAP report. It shows why **URL, method, environment, identity, and evidence reference** should be preserved instead of fabricating a source location.

If a converter emits SARIF with logical locations, test the real consumer: some code scanning platforms primarily render alerts by **physical code location** and may reject or hide findings that have only logical URLs.

### 6.4. DAST Does Not Verify Every SAST Alert

A SAST finding may report command injection on a code path never exercised in staging; ZAP seeing no effect does not make the SAST finding a false positive. Conversely, a ZAP missing-header alert may happen at the gateway even when Spring backend code sets the header properly.

SAST and DAST should be **correlated by hypothesis and evidence**, not naively deduplicated whenever CWE names match. A SAST result and a DAST result describing the same defect remain **two independent sources of evidence** to preserve.

## 7. Designing a Normalized Finding Model Without Losing Provenance

### 7.1. Separating Source Metadata from Organizational Conclusions

When ingesting from multiple tools, distinguish:

**Producer/source layer:**

- Tool, version, original `ruleId`, original level/severity, original confidence if present.
- Source file/location and `codeFlows` or HTTP method/URL when provided.
- Scan configuration, query pack/rule version, repository/commit, or environment.
- Raw report reference, invocation outcome, and scan completion status.

**Triage/canonical layer:**

- Internal ID, finding group, and owner.
- Status: untriaged, in verification, confirmed fix needed, false positive, accepted risk, fixed, insufficient evidence.
- Severity/priority rationale and assessed system impact.
- Suppression/waiver policy, expiration, approver.
- Links to fix, PR, regression test, and re-verification.

**Never overwrite source labels.** For instance, if ZAP uses a risk label and CodeQL uses a different security severity property, store both in their respective source fields. A unified priority label is meaningful only after applying a **defined and versioned mapping**.

### 7.2. Suggested Mapping Table

| Common Concept | SARIF / SAST | Native DAST / ZAP | Internal Field |
|---|---|---|---|
| Source tool | runs.tool.driver.name | Scanner name/version | source.tool, source.version |
| Rule | results.ruleId | Alert/plugin ID | source.ruleId |
| Finding title | rules[].shortDescription, message | Alert name | title |
| Notification level | results.level | Not necessarily equivalent | source.level |
| Source severity | tool-specific rule properties | Original Risk | source.severity |
| Source confidence | tool-specific precision/confidence | Original Confidence | source.confidence |
| Code location | physicalLocation, region | Usually absent | source.codeLocation |
| Data flow | codeFlows when present | HTTP evidence, not codeflow by default | source.flowRef |
| Runtime endpoint | May be absent | URL, method, parameter | source.http |
| Identity/session | Usually absent | Test principal/session | context.actor |
| Revision | commit, query config, run metadata | Deployment revision, environment | context.revision |
| Verification status | Never infer from level | Never infer from risk | triage.status |
| Release decision | Outside SARIF standard | Outside ZAP alert | policy.gateDecision |

This is a **recommended internal application model**, not mandatory SARIF fields. A SARIF file may omit many fields; on ingest, mark them **unknown/not supplied** rather than fabricating values like “confidence=high” or “verified=true” simply because the producer omitted them.

### 7.3. Example Canonical Finding Referencing SARIF

~~~json
{
  "findingId": "FND-EXAMPLE-001",
  "source": {
    "tool": "ExampleSAST",
    "version": "1.0.0",
    "format": "SARIF 2.1.0",
    "ruleId": "lab.java.sql-concat",
    "level": "warning",
    "rawReportRef": "artifact://scan-001/example.sarif"
  },
  "context": {
    "repository": "example/reports-api",
    "revision": "EXAMPLE-COMMIT",
    "location": {
      "uri": "src/main/java/example/ReportRepository.java",
      "startLine": 48
    },
    "environment": null
  },
  "triage": {
    "status": "NEEDS_REVIEW",
    "confirmedImpact": null,
    "priority": null,
    "owner": "team-reports",
    "evidenceRefs": []
  }
}
~~~

This is **illustrative canonical JSON**, not SARIF. In a real system, a URI like `artifact://` is meaningful only if your internal artifact store defines and authorizes it; do not treat the placeholder above as a downloadable link.

### 7.4. Choosing Required Fields by Source Type

For SAST, a finding lacking source revision, rule, or file location cannot reliably power precise code annotations; flag it **INCOMPLETE_SOURCE_CONTEXT**. However, a lint result with only a logical location can still be useful if the receiving system supports it.

For DAST, a finding lacking HTTP method, host/origin, account/role, or timestamp is very difficult to verify. Never invent a fake source-code location to mask missing runtime context.

**Missing fields must be represented as null/unknown or omitted per schema**, never filled with guessed values.

## 8. Deduplication, Correlation, and Baselines

### 8.1. “Two Alerts” May Be One Bug or Two Bugs

Consider these cases:

| A | B | Merge? | Reason |
|---|---|---|---|
| Same tool/rule, file, sink, source flow in same revision | Repeated scan with same config | Possible duplicate by scan identity | Avoid double counting |
| Same rule, same file, yet source A differs from source B | Two separate data flows | Do not auto-merge | May require fixing two independent paths |
| Same rule and line, one alert on another branch | Different commit | Link only via baseline | Lines/structure may have changed |
| Semgrep reports injection rule | CodeQL reports same source→sink | Possibly same root cause; **correlate** | Preserve both pieces of evidence |
| CodeQL reports risky path | ZAP observes runtime error on same API | May be one issue with added evidence | Do not delete either tool's data |
| ZAP sees missing header on two routes | Same gateway config | Possibly same root cause | Verify all routes served by that gateway |
| Two DAST alerts on same URL with different method/user | Different permissions/context | Do not auto-merge | Impact may differ |
| Rule ID changes after rule-pack update | Similar finding | May need migration mapping | Do not automatically treat as a brand-new bug |

**Sharing a CWE is insufficient** to declare duplicates. CWE describes a broad weakness class, not instance identity.

### 8.2. Building Stable Identity for SAST

A candidate key for recognizing findings across scans:

~~~text
source_tool
+ normalized_rule_id / rule_semantics_version
+ repository_identity
+ stable_location_or_fingerprint
+ sink_or_flow_identity_when_available
~~~

**Do not** use `path + line` alone as the sole key. Adding a few lines at the top of a file shifts line numbers; two distinct findings can also exist on the same line. Exporter-provided fingerprints can help, yet must be evaluated for **stability across minor refactors**.

When computing internal fingerprints, hash only **normalized, secret-free values**, such as rule identity and reduced structural context. Never hash a bearer token and assume it is safe: hashing short/guessable secrets still poses risk and is unnecessary for finding identity.

### 8.3. Never Build Fingerprints from Severity

Severity can change after triage or rule metadata updates. If severity is part of the fingerprint, a finding upgraded from medium to high becomes a **new finding** even though location and root cause stayed identical. Likewise, scan timestamp and branch name rarely belong in core cross-run issue identity.

On the other hand, omitting branch/commit from **scan context** makes change tracking unreliable. Separate **issue identity** from **observation identity**.

### 8.4. Distinguishing Deduplication from Correlation

**Deduplication:** multiple records identified as **the exact same observation/instance** due to duplicate scans or repeated pipeline runs. Counts can be collapsed, though provenance and history should still be retained for audits.

**Correlation:** multiple alerts **related** by root cause, endpoint, code path, or security control. They may carry different evidence types; link via `correlationGroup`/`issueRef` instead of deleting one source.

For instance, SAST shows request data entering a command string; DAST in lab shows shell interpretation of a marker. Both support one issue, yet one record keeps the **code flow** while the other keeps **HTTP + environment + principal + runtime evidence**.

### 8.5. Baselines Require a Fixed Scope

A baseline comparison is meaningful when comparing runs where:

- Same repo/module and compatible analysis types.
- Clear commit anchor or reference branch.
- Tool, rule pack, path inclusions/exclusions, and framework models recorded.
- Scanner actually completed and covered expected components.
- Production DAST results are never compared against an undeployed code branch.

If you upgrade a rule pack, add a language, or expand scan paths, new finding counts may rise even if code introduced no new bugs. Display **scope/rule changes** alongside baseline metrics.

### 8.6. Observation Statuses to Use

| Internal Status | Verifiable Meaning |
|---|---|
| FIRST_SEEN | First observed under the defined identity and scope |
| OBSERVED_AGAIN | Confirmed present in the new scan |
| CHANGED | Finding shifted location/flow/context and needs review |
| NOT_OBSERVED | Absent in current scan, not yet verified fixed |
| FIXED_VERIFIED | Verified with code fix and appropriate regression test/scan |
| OUT_OF_COVERAGE | Area/rule excluded or scanner failed to cover it |
| NEEDS_CORRELATION_REVIEW | Similar results exist, not certain enough to merge |

These are **governance system states**, not a standard SARIF enum. If a native `baselineState` exists, keep it in source data and document its mapping separately.

## 9. Triage: From Source Alert to Remediation Decision

### 9.1. Evidence Workflow for a Finding

~~~mermaid
flowchart TD
    A[Exporter creates SARIF / native report] --> B[Validate structure, version, run status]
    B --> C[Normalize tool, rule, location, context]
    C --> D[Dedup observations + correlate evidence]
    D --> E[Review source, flow, runtime, auth, data]
    E --> F{Sufficient evidence?}
    F -->|Real bug| G[CONFIRMED, owner and fix plan]
    F -->|Valid refuting evidence| H[FALSE_POSITIVE with rationale]
    F -->|Insufficient| I[NEEDS_REVIEW / INCONCLUSIVE]
    G --> J[Fix, PR, regression test]
    J --> K[Re-scan + verify deployed build]
~~~

Never treat successful SARIF export as vulnerability verification. A **validly structured file** only proves data conforms to the checked schema—not that the security alert is valid.

### 9.2. Separating Evaluation Dimensions

| Dimension | Question | Example |
|---|---|---|
| Tool level | What notification label did the tool assign? | warning |
| Tool severity/risk | What seriousness rating did the vendor/author assign? | A scanner-specific label |
| Confidence/precision | Is the model evidence reliable? | Clear taint flow, no runtime proof yet |
| Reachability | Can the code path / endpoint be reached? | Feature flag disabled in staging |
| Exposure | Who can send input / call the endpoint? | ANON, MEMBER, or internal-only |
| Impact | If true, what is the data/integrity impact? | May leak synthetic reports |
| Triage status | How far has the team verified it? | NEEDS_REVIEW, CONFIRMED |
| Remediation priority | When must it be fixed per policy? | Team-assigned P1/P2 |

Never merge confidence and severity: a **high-confidence, low-impact** rule differs from a **low-confidence, potentially high-impact** finding. Both may need review, in different order.

### 9.3. False Positives Need Evidence Matching the Claim

Example of Semgrep finding **ProcessBuilder**:

- If the rule only claims “shell invocation needs review,” the presence of `ProcessBuilder` means the rule matched accurately.
- If the finding claims user input is interpreted by a shell, inspect the code/flow to see if that actually happens.
- If input is an enum mapped server-side to a fixed list of commands with no other control path, you may close as false positive for the injection hypothesis **after verification**.
- If DAST failed to reproduce due to an expired token or undeployed endpoint, the outcome is **inconclusive/blocked**, not automatically false positive.

**Never rely on a single failed test payload** to declare a source-to-sink path safe. In DAST, HTTP 403 may come from CSRF/WAF before the tested logic; determine which layer denied it.

### 9.4. Triage and Suppression Status Model

| Status | When Used | Requirements |
|---|---|---|
| NEW | Freshly ingested from tool | Vulnerability not yet asserted |
| NEEDS_REVIEW | Missing source, flow, runtime, or owner | Document what needs verification |
| CONFIRMED | Sufficient proof of policy violation | State impact, scope, priority |
| FALSE_POSITIVE | Proof scanner hypothesis is incorrect | Rationale, source, reviewer |
| ACCEPTED_RISK | Bug may exist, accepted for bounded duration | Approval, expiry, compensating controls |
| FIX_IN_PROGRESS | Has owner/PR | Fix milestone and tests |
| FIXED_VERIFIED | Fix and regression checks passed | Commit/deploy/scan evidence |
| BLOCKED | Cannot verify due to permissions/environment | Never count as PASS |

SARIF can represent suppressions in some workflows, yet **suppression does not make a finding vanish**. Governance systems should record **approver, rationale, scope, and expiration date** under dedicated policy; never silently delete records from audit history.

### 9.5. Do Not Confuse “Disabling a Rule” with “Fixing a Bug”

If a rule is noisy, appropriate actions include:

- Improving rule quality and fixing source/sink/sanitizer models.
- Narrowing scope to realistic code paths.
- Adjusting severity semantically with a review process.
- Recording targeted exceptions at justified locations.

Never disable an entire rule or exclude a repository just to make finding counts drop. Whenever rules/scopes change, tag metrics **coverage changed** to prevent fake remediation gains.

## 10. Checking Whether SARIF Is Readable, Schema-Valid, and Complete

### 10.1. Three Distinct Validation Layers

**Layer A — JSON syntax**

The file parses as valid JSON. This says nothing about the SARIF schema.

**Layer B — SARIF schema / version**

The file's structure and data types conform to **SARIF 2.1.0** against the chosen schema. When a consumer accepts only a subset or enforces extra constraints, even a schema-valid file can be rejected by ingestion policy.

**Layer C — Semantic/completeness check**

Ensures tool, rule, location, commit, flow data, and business fields are meaningful. A SARIF file with empty `results` or a failed scan that still wrote valid JSON **does not prove absence of vulnerabilities**.

| Check | Example Condition | On Failure |
|---|---|---|
| JSON parse | Valid JSON document | Reject ingestion, log FORMAT_ERROR |
| Version | Supported SARIF version | Reject or use verified converter |
| Runs | `runs` is an array with `tool.driver` | Never assume “scan succeeded” |
| Results | Array per schema when declared | Distinguish zero findings from incomplete scan |
| Rule identity | `ruleId` maps to a valid rule | Flag missing metadata or exporter bug |
| Location | URI, line, and root match exact revision | Never create fake annotations |
| Source provenance | Commit, tool/config versions saved | Flag INCOMPLETE_SCAN_CONTEXT |
| Sensitive data | No dangerous tokens/PII/raw HTTP bodies | Block publication, inspect artifacts |
| Consumer compatibility | Platform ingests and displays test alerts | Never claim “integrated” if uploads are silently dropped |

### 10.2. Quick Structural Check with `jq`

Example in an environment with `jq` installed:

~~~bash
# Checks only a few properties; does NOT replace JSON Schema validation.
jq -e '
  .version == "2.1.0"
  and (.runs | type == "array")
  and all(.runs[]; .tool.driver.name | type == "string")
' semgrep.sarif
~~~

This command checks only a **simple set of conditions**; it can succeed even if the file fails full SARIF schema validation or contains zero results. When connecting to a consumer, run a **JSON Schema validator** against the pinned SARIF schema and test with a fixture containing results, locations, and flows.

Command to inspect alerts during investigation:

~~~bash
# Print tool, rule, level, file, and message; avoid printing raw code snippets with secrets.
jq -r '
  .runs[]
  | .tool.driver.name as $tool
  | (.results // [])[]
  | [
      $tool,
      (.ruleId // "unknown-rule"),
      (.level // "unspecified"),
      (.locations[0].physicalLocation.artifactLocation.uri // "no-file"),
      (.message.text // "")
    ]
  | @tsv
' semgrep.sarif
~~~

**Caution:** Messages can contain sensitive source/input data. Run this command on fixtures or in access-restricted log environments; never dump full stdout into public CI logs. A non-zero exit code from a tool may indicate either findings or scan failure depending on flags; separate **scan failure** from **policy gate failure** per tool contract.

### 10.3. Internal Validation Logic for `ruleId` and Location

~~~text
For each run:
  assert tool.driver.name is known or explicitly registered
  record tool version and scan configuration
  for each result:
    identify ruleId and rule definition if available
    record primary location and code flow without inventing missing data
    normalize path relative to the correct repository revision
    preserve source level/severity/confidence without forced conversion
    attach original finding provenance
    classify missing context as NEEDS_REVIEW
~~~

This is **operational pseudocode**, not part of the SARIF schema or a complete program.

### 10.4. What to Check When Seeing “0 Results”

An empty `results` array can occur because:

- No code violated rules within the scanned scope.
- Rule pack failed to load or entire directories were excluded.
- CodeQL database lacked source/generated code or build was incomplete.
- Pipeline scanned only one language in a multi-language repo.
- Scan ran on a different branch/commit than the deployment or PR.
- Exporter/converter error dropped results.
- Scan did not complete yet still produced an output file.

Therefore, reports should capture **scan completed, analyzed scope, rule count, file count, tool exit status, and ingestion status**, rather than a bare “0 alerts” count.

### 10.5. Run Status Is Not Individual Finding Status

Run/invocation info (when exported) describes whether the tool was invoked and succeeded technically. A result describes an alert, while internal triage may deem it false positive. Never write logic like:

~~~text
SARIF file exists       => PASS
results.length == 0     => secure
result.level == error   => confirmed critical
scanner exit code != 0  => vulnerability detected
~~~

All of those inferences are **unwarranted**. Inspect producer execution contracts, scope, rules, error states, and explicit policy.

## 11. Artifact Security and Exchanged Data

### 11.1. Reports Themselves Can Be Sensitive

SARIF and scan reports can expose:

- Source paths, repository names, function names, or internal namespaces.
- Code excerpts near defect locations, sometimes containing hardcoded secrets.
- Request parameters, URLs with query tickets/tokens if copied verbatim by converters.
- Source-to-sink paths providing a blueprint of the attack surface.
- Usernames, tenants, internal hostnames, absolute artifact URIs.
- Descriptions of unpatched vulnerabilities and their exact locations.

**Never treat SARIF as public documentation by default.** Even code locations alone can reveal system architecture. Ingestion tools and artifact stores need appropriate access controls and retention.

### 11.2. Minimizing Sensitive Data

| Risk | Mitigation |
|---|---|
| Tokens/cookies in HTTP traces | Do not copy raw headers; redact/strip before export |
| Secrets in code snippets | Avoid exporting verbatim snippets unnecessarily; triage in restricted store |
| CI worker absolute paths | Normalize URIs to repo root; keep internal paths only where needed |
| URLs with tokens in query | Store route templates only or strip sensitive queries |
| Real customer DAST data | Use synthetic data; if real data leaks, stop and follow incident response |
| Fingerprints containing secrets | Hash only safe metadata, never raw credentials |
| Public build artifacts | Store artifacts with proper permissions, retention, and encryption |
| Sending reports to external services | Review data scope, sharing rights, storage region, and security terms |

**Sanitize data before uploading** to external consumers, not merely in the dashboard UI afterward. Check original files, conversion logs, exception messages, artifact URLs, and ingestion API error responses.

### 11.3. Evidence Must Never Reproduce Using Sensitive Data

When verifying a DAST authentication/authorization finding, never extract real private documents into SARIF. Use test accounts, fixture objects, and a non-sensitive evidence summary:

~~~text
Finding: MEMBER_B read a synthetic object owned by MEMBER_A
Route: GET /api/reports/{id}
Environment: isolated staging
Evidence reference: secure-test-archive/TRACE-01
Direct body contents: omitted from shared SARIF
Verification state: confirmed in test environment
~~~

Record an **evidence reference** only when the referenced store enforces proper permissions and lifecycle rules. Never include a public link to full raw requests/responses.

### 11.4. Provenance and Integrity

For a report bundle used in release reviews, retain:

1. Repository, commit SHA, scan source/scope.
2. Tool version, ruleset/query pack version, config hash where reasonable.
3. Execution timestamps and environment.
4. Scan completion status and counts of files/rules actually analyzed.
5. Raw report hash/checksum and ingestion run identifier.
6. Mapping/converter version, if applicable.
7. Triage status and post-scan updates with approver identity.
8. Artifact retention, deletion, and access policies.

Checksums detect whether data was altered, yet **do not prove security accuracy**. A logically flawed report still has a valid hash.

## 12. Integrating SARIF into CI/CD Without Equating Quantity with Quality

### 12.1. Suggested Pipeline Architecture

~~~mermaid
flowchart TD
    A[Pull request / commit] --> B[SAST: Semgrep and CodeQL]
    A --> C[DAST: Scoped ZAP on staging]
    B --> D[Raw output + SARIF where supported]
    C --> E[Native DAST report + evidence]
    D --> F[Validate JSON, SARIF schema, run status]
    E --> G[Validate source structure and access control]
    F --> H[Normalize with provenance]
    G --> H
    H --> I[Dedup observations, correlate related findings]
    I --> J[Triage, owner, severity/priority]
    J --> K[Policy-based CI gate]
    J --> L[Security dashboard and artifacts]
    K --> M[Fix + regression tests + rescans]
~~~

Separating these phases accomplishes three key goals:

- A **scanner execution error** is not reported as “vulnerabilities found,” and a scanner producing 0 results does not automatically report PASS.
- SAST results preserve **source locations**; DAST results preserve **HTTP/runtime evidence**.
- Merge/release decisions rely on **policy and triage**, not raw sums of alerts across tools.

### 12.2. Separating Scan Gate from Security Gate

**Scan health gate:** Did the scanner actually execute and emit readable output for the expected scope and ruleset? If the scanner errored or the database is unexpectedly empty, never mark the pipeline “secure”.

**Security policy gate:** Based on new/confirmed findings, priority, change scope, and approved exceptions. It may require review for uncertain findings rather than treating every scanner high-severity alert as confirmed.

Policy example:

| Case | Illustrative Decision |
|---|---|
| Invalid SARIF or incomplete scan | FAIL_SCAN, no security conclusion |
| New result, needs review, unclear impact | PENDING_TRIAGE; may block merge per policy |
| Confirmed finding exceeding release threshold | FAIL_SECURITY_GATE |
| False positive with evidence and owner | Scoped/time-bound suppression if policy permits |
| Fixed finding, tests and regression scan pass | FIXED_VERIFIED |
| DAST blocked by auth or environment error | BLOCKED; never count as PASS |
| Zero findings with required scan coverage met | PASS_SCAN; still never claim absolute guarantee |

### 12.3. Conceptual YAML Workflow

~~~yaml
# This is a pipeline model, NOT full syntax for a specific CI runner.
workflow: security-findings
trigger: pull_request
stages:
  - name: prepare
    actions:
      - "Pin scanner versions and rule packs"
      - "Record repository/commit and scan scope"
  - name: sast
    actions:
      - "Run Semgrep; export SARIF when supported"
      - "Run CodeQL; export SARIF when supported"
      - "Preserve scan logs and errors separately from findings"
  - name: validate
    actions:
      - "Parse JSON and validate SARIF 2.1.0 schema"
      - "Check source paths, rules, scan completion and secrets"
  - name: dast
    actions:
      - "Run approved ZAP/API tests against isolated staging"
      - "Keep native DAST report and redact sensitive evidence"
  - name: normalize
    actions:
      - "Attach provenance, deduplicate observations"
      - "Correlate related SAST/DAST findings without deleting sources"
  - name: triage
    actions:
      - "Apply owner, risk policy, expiry and exception workflow"
  - name: gate
    actions:
      - "Fail on invalid scan/confirmed policy violations"
      - "Report blocked/inconclusive coverage separately"
~~~

**Note:** This workflow **cannot be run directly** in GitHub Actions/GitLab CI/Jenkins. When implementing, use the syntax and action versions appropriate for your platform, pin dependencies, protect secrets, and set artifact permissions per policy. Never copy an unverified action version from old docs.

### 12.4. Uploading SARIF to Code Scanning Platforms

Many code scanning platforms support **SARIF 2.1.0**, yet impose constraints on:

- Accepted SARIF formats and versions.
- Source locations belonging to the repository/commit being uploaded.
- Token permissions or job/repository identity.
- Limits on run/result counts, file size, categories, and ingestion semantics.
- Rendering of severity, fingerprints, codeFlows, locations, and suppressions.
- How runs sharing a tool/category are baselined or replaced.

**Check your platform's documentation directly and test a fixture file** before assuming compatibility. Never assume every consumer handles custom properties or alerts without physical source locations identically.

A successful HTTP upload only proves the service accepted the payload; verify **the number of ingested results, alerts displayed on the right file/commit, intact rules and flows**, and proper viewer permissions.

### 12.5. Avoiding Double Counting Across Runs or Tools

If both Semgrep and CodeQL detect the same root cause, a dashboard might show:

~~~text
Source alerts:
  Semgrep: 1
  CodeQL: 1

Correlated issues:
  Issue A: 1, backed by 2 independent source alerts
~~~

This is illustrative; never **auto-merge** without evidence of a shared root cause. One issue might have two independent source/sink paths requiring two fixes. Keep both **source alert counts** and **correlated issue counts**, with an explicit merge policy.

### 12.6. Metrics More Useful Than Raw Alert Totals

| Metric | Meaning | Pitfall |
|---|---|---|
| Scan completeness | Coverage of files, languages, rules, and run health | 0 alerts means nothing if the tool missed files |
| New findings | New results against a compatible baseline | Rule pack changes can cause artificial spikes |
| Confirmed issues | Defects verified against policy | Never infer directly from tool severity |
| False positive rate | Ratio within the triaged set | Never use unreviewed samples in the denominator |
| Triage latency | Time from detection to decision | Does not replace severity |
| Remediation latency | Time to fix and verification | Distinguish code fixed vs deployed fixed |
| Blocked/inconclusive tests | Unevaluated scope | Never lump with PASS |
| Correlation quality | Correctly linked pairs after review | Measure both false merges and missed links |

For example, a cycle yields 50 source alerts: 20 reviewed, 8 false positives, 12 confirmed. The false-positive rate **within the reviewed set** is 8/20 = **40%**, not 8/50 while 30 alerts remain unclassified. Nor should you claim the tool has an exact 40% future false-positive rate overall.

## 13. Common Errors When Exchanging Results

### 13.1. Error and Troubleshooting Table

| Symptom | Possible Cause | Check / Action |
|---|---|---|
| Consumer rejects `.sarif` file | Invalid JSON, wrong version, wrong field types, or platform limits | Parse JSON, validate schema by version, read ingestion errors |
| Consumer accepts upload yet shows 0 alerts | No results, filtered rules, unmapped locations, wrong category/commit | Count results before upload, test fixture with physical location |
| Alerts appear on wrong files | Wrong repo root, URI base, or path normalization | Align source revision and `uriBaseId` |
| Alerts “duplicate” on every PR | Unstable fingerprint/path, differing run categories, duplicate scans | Review identity and baseline algorithm |
| Alerts vanish after rule-pack update | Rule removed/renamed or scan scope shrank | Record rule version and `OUT_OF_COVERAGE` status |
| Code flows fail to render | Exporter omitted them or consumer lacks support | Inspect raw SARIF; never fabricate `codeFlows` |
| Wrong severity after import | Arbitrary mapping of SARIF `level` to HIGH/CRITICAL | Build versioned mapping and keep original labels |
| DAST alerts attached to unrelated Java files | Converter forced physical source locations | Keep native DAST or proper logical context |
| ZAP does not emit SARIF | Version/add-on lacks assumed support | Use native reports; convert only if verified |
| File has 0 results despite known vulnerable pattern | Tool failed, rules unloaded, wrong scope, incomplete build | Check run health, file counts, rule counts, and fixtures |
| Tokens leaked in report | Raw HTTP traces/snippets copied | Isolate artifacts, redact data, execute incident response |
| Suppressions lost on platform migration | Consumer dropped custom fields | Keep triage decisions in an authoritative source |

### 13.2. Four Ways Data Gets Lost During Conversion

**Location loss:** Only rule name and message remain, missing source path/line. In SAST, reviewers struggle to find what to fix.

**Flow loss:** A source-to-sink path collapses into a single-line alert. You should no longer write “taint flow verified” if the consumer only receives the primary location.

**Runtime context loss:** A ZAP finding from an anonymous request in staging becomes “Missing Authorization”, dropping method, URL, role, and response clues. Authorization cannot be evaluated without them.

**Triage state loss:** Previously marked false positive or accepted risk in an older system, yet imported again as NEW; dashboard counts inflate falsely. Maintain an authoritative triage store or verified mapping.

A good converter does not need to cram everything into one file. You can keep **links to protected raw reports and evidence**, a canonical triage record, and SARIF for source-level annotations.

### 13.3. Two Findings on the Same Line

A single line of Java can contain both an unsafe URL API call and sensitive data logging. If identity relies solely on **file + line**, two distinct findings from different rules/sources get wrongly merged. Similarly, one taint query may have multiple sources reaching one sink; deduplication logic must understand rule semantics.

Maintain an identity test fixture suite:

- Inserting a blank line at the top of a file: is the finding still recognized as the same issue?
- Renaming a variable while keeping the buggy structure: does identity behave as expected?
- Moving a function to another file: does it trigger link review?
- Changing rule pack versions: does mapping translate old rule IDs to new ones?
- Two different sources reaching one sink: are they kept from wrongly merging?
- Two tools finding one root cause: are both evidence sources preserved?

You do not need a perfect fingerprint algorithm; you need **documented rules and tests covering failure-prone edge cases**.

## 14. Practical Exercise: Reading, Normalizing, and Exchanging Three Results

### Lab Context

A DevSecOps team checks a Java/Spring service **reports-api** at hypothetical commit `EXAMPLE-COMMIT-42`. Semgrep and CodeQL scan that exact revision; ZAP separately probes the staging deployment built from the same commit using synthetic data. No real customer data, no destructive actions.

The team must send results to two destinations:

1. **Code review interface** accepting SARIF 2.1.0 and displaying alerts primarily by source location.
2. **Internal triage system** storing SAST/DAST provenance, owners, verification status, and runtime evidence.

Illustrative source alerts:

| Source ID | Tool | Rule / Description | Location | Evidence |
|---|---|---|---|---|
| S-01 | Semgrep | lab.java.command-string | PreviewService.java:52 | String concatenation with shell pattern; review input source |
| C-01 | CodeQL | lab.java.command-flow | PreviewController.java:20 → PreviewService.java:52 | Modeled flow from request to shell sink |
| Z-01 | ZAP | lab.http.missing-header | GET /public/catalog | Fixture response missing header per policy |
| Z-02 | ZAP | lab.api.object-access | GET /api/reports/RPT-A, MEMBER_B | Fixture RPT-A owned by A returned to B in lab; verify sharing/cache |

**Caution:** This is exercise data, not results from real official query IDs. Line numbers, rule names, URLs, and accounts are all hypothetical.

### Task A — Read SARIF Without Over-Inferring

Given this hypothetical SARIF file:

~~~json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "ExampleSAST",
          "rules": [
            {
              "id": "lab.java.command-string",
              "shortDescription": {
                "text": "Review command constructed from strings"
              }
            }
          ]
        }
      },
      "results": [
        {
          "ruleId": "lab.java.command-string",
          "level": "warning",
          "message": {
            "text": "Potential command string construction."
          },
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "src/main/java/example/PreviewService.java"
                },
                "region": {
                  "startLine": 52
                }
              }
            }
          ]
        }
      ]
    }
  ]
}
~~~

Answer:

1. What are the tool name, SARIF version, rule ID, level, and primary location?
2. Does this JSON confirm command injection on a public endpoint? Why?
3. Does the file have `codeFlows` and fingerprints? What cannot be concluded without them?
4. When could line 52 be displayed on the wrong line?

### Task B — Propose Mappings

From source table S-01, C-01, Z-01, Z-02, write a canonical record for each alert containing:

- `source.tool`, `source.ruleId`, `source.level` or original risk label;
- `context.repository`, `revision`, `environment` (if applicable);
- `codeLocation` or HTTP method/URL/role by source type;
- `triage.status`, `owner`, and what remains to be verified;
- access-controlled `rawReportRef` and `evidenceRef`.

Do not fabricate code locations for Z-01/Z-02 just to upload into a code scanning UI.

### Task C — Correlation and Deduplication

Suppose S-01 and C-01 involve the same shell sink at `PreviewService.java:52`. Z-01 is a missing HTTP header; Z-02 is suspected BOLA.

Distinguish:

1. Could S-01/C-01 be **two alerts from two producers supporting one root cause**?
2. Should C-01 be deleted and only S-01 kept?
3. Should Z-01 be merged with S-01 just because they belong to the same service?
4. Can Z-02 be merged with a SAST finding about a repository missing an owner check solely due to matching CWE?

### Task D — Triage After Code Inspection

Suppose actual code review reveals:

- S-01/C-01: Input is mapped from a fixed server-side enum before building the command, with no user-controlled path to the shell in the reviewed revision.
- Z-01: The header is genuinely absent on the public response and policy requires it.
- Z-02: `MEMBER_B` has no sharing permission, response returned `MEMBER_A`'s fixture data; checking `/api/me` confirmed principal B and ruled out caching.

Assign statuses to the three groups and explain what evidence drives each decision:

- S-01/C-01: Is there sufficient basis to close false positive for the **user-controlled injection hypothesis**?
- Z-01: Confirmed configuration finding or advisory only?
- Z-02: Proof of object-level authorization flaw in the **lab**?

Explain why **`level=warning`** does not determine final severity for any of the three groups.

### Task E — Checking CI and Ingestion Errors

The pipeline produces two SARIF files: Semgrep has 12 results, CodeQL has 8 results. The receiving platform displays 18 alerts, without a duplicate/ingestion-error report. Can you state “there are 20 vulnerabilities”? What must you check before counting:

- Filtered results or fields unsupported by the consumer?
- Two alerts for the same issue vs two independent findings?
- Matching repository/commit and path mapping?
- Lines/flows dropped during upload?
- Whether scanners and rulesets actually covered the full scope?

### Task F — Analyzing Triage Metrics

Over a month, the team receives **80 source alerts**. **50 alerts were reviewed**: 14 false positives, 25 confirmed, 11 inconclusive. 30 alerts remain unreviewed.

1. Compute the false-positive rate **within the reviewed set**.
2. Compute the confirmed rate **within the reviewed set**.
3. Explain why 25/80 cannot reliably be quoted as the true-bug rate across all data.
4. Suppose 5 confirmed alerts turn out to be the same issue: should source provenance be deleted?

### Task G — Designing Artifact Security Policy

A DAST converter wants to embed full `Authorization` headers and private response bodies inside SARIF for “strong evidence.” Propose rules for **redacting secrets, storing evidence references, access control, and retention** while still allowing authorized reviewers to verify via internal storage.

### Suggested Answers

**A — Reading results:** Format version is 2.1.0, tool ExampleSAST, rule `lab.java.command-string`, level warning, source `PreviewService.java` line 52. The file shows only a pattern needing review; it lacks `codeFlows`, fingerprints, and runtime proof. With a wrong repo root or commit, annotations land on the wrong line.

**B — Mapping:** S-01/C-01 carry physical code locations; Z-01/Z-02 carry route/method/runtime context without fake files/lines. All four retain `rawReportRef`, source identity, and initial `NEEDS_REVIEW` status.

**C — Linking:** S-01/C-01 can be correlated by sink/root cause while preserving both sources; Z-01 is an unrelated issue and must not be merged; Z-02 correlates with SAST only when evidence confirms the same object and defect, not merely matching CWE or API name.

**D — Triage:** Assuming accurate enum mapping and all entry paths were checked, the injection hypothesis may be closed as false positive relative to the rule's risk claim (though a rule strictly looking for shell invocations still matched the construct). Z-01 is a verified header policy violation given valid scope/response. Z-02 is a confirmed object-authorization bug **in lab fixtures**, while production exposure still requires scope assessment before extrapolating impact. Severity/priority require policy and impact, never inference from `warning`.

**E — CI:** You cannot call 20 alerts 20 unique vulnerabilities. Separate raw result count, ingested count, post-filter source alerts, correlated issues, and confirmed findings. Two missing alerts could reflect filtering, path/line issues, schema issues, category overwrites, or ingestion errors; never guess.

**F — Metrics:** False positive rate in the reviewed set = **14/50 = 28%**; confirmed in the reviewed set = **25/50 = 50%**; inconclusive = **11/50 = 22%**. You cannot extrapolate the same distribution to the remaining 30 alerts without reliable sampling. When 5 alerts map to one issue, keep provenance of all five and show correlation at the aggregation layer.

**G — Security:** Never put raw `Authorization` or private bodies into broadly shared SARIF artifacts. Redact content, store route templates, test principals, and non-sensitive summaries; keep HTTP traces in an access-controlled evidence store with expiry/retention, audit logging, and reference IDs. If real data leaked, follow incident response before sharing.

### Practice Completion Criteria

- Reads SARIF fields accurately and distinguishes results from rules, runs, baselines, and tools.
- Never infers severity or exploitability solely from `level`, `message`, or scan presence.
- Preserves `codeFlows` when present and never invents fake `codeFlows` when absent.
- Never fabricates source lines for DAST alerts.
- Distinguishes deduplication, correlation, false positives, and inconclusive outcomes.
- Computes metrics using accurate reviewed/ingested denominators.
- Secures artifacts and links to redacted original evidence.
- Bases release gates on scan health, scope, and policy rather than alert counts alone.

## 15. SARIF Normalization and Exchange Checklist

### Source and Format Checks

- [ ] Identified producer, tool version, rule pack/query suite, and configuration.
- [ ] Used SARIF only where exporter/converter has verified support.
- [ ] Parsed JSON and validated SARIF schema/version with a validator.
- [ ] Recorded source revision, repository, branch/context, and run status.
- [ ] Mapped file paths/`uriBaseId`/lines accurately to source root and commit.
- [ ] Preserved `ruleId`, `message`, `level`, rule metadata, and `codeFlows` when supplied.
- [ ] Never assumed exporters emit every field; marked missing fields unknown.
- [ ] Never confused SARIF `level` with severity/priority or confirmed vulnerability status.

### Mapping and Triage

- [ ] Preserved original source severity/confidence/risk.
- [ ] Maintained independent canonical issue ID, owner, and triage status.
- [ ] Tested fingerprinting/deduplication against refactoring and rule updates.
- [ ] Separated deduplication from cross-tool correlation across Semgrep/CodeQL/ZAP.
- [ ] Never merged findings solely by CWE, rule ID, or matching line number.
- [ ] Closed false positives only with evidence addressing the scanner's hypothesis.
- [ ] Never treated disappearing findings as fixed when scope/rules changed.
- [ ] Required approver, rationale, and expiration for all suppressions/accepted risks.
- [ ] Required fix/deployment/regression proof for `FIXED_VERIFIED`.

### DAST, CI/CD, and Data Protection

- [ ] Preserved HTTP method, URL/route, actor, environment, and original evidence in ZAP alerts.
- [ ] Never fabricated source locations for DAST when a consumer demands line numbers.
- [ ] Tested consumers with fixtures containing rules/locations/flows and checked ingested counts.
- [ ] Distinguished scan failures from security policy failures in pipelines.
- [ ] Never reported PASS when scans missed rules, languages, or had broken DB builds.
- [ ] Excluded Cookies, Authorization headers, secrets, PII, and private bodies from public artifacts.
- [ ] Enforced RBAC, retention, checksums, and auditing on raw reports/evidence per policy.
- [ ] Reported source alerts, correlated issues, confirmed findings, and unreviewed alerts separately.
- [ ] Computed false-positive rates using the triaged denominator without extrapolating blindly.
- [ ] Documented limitations, environment, tool/schema/converter versions, and accountable owners.

## Summary

**SARIF 2.1.0** helps represent and exchange several types of analysis results using structures such as **runs, rules, results, locations, codeFlows, and fingerprints**. It is valuable for bringing **Semgrep/CodeQL** results into code review workflows and tracking across scans, yet it **does not automatically confirm vulnerabilities, severity, or exploitability**.

When combining with **OWASP ZAP**, respect the difference between **SAST's code locations/data flows** and **DAST's HTTP/session/environment/runtime evidence**. Convert DAST to SARIF only when exporter/converter and consumer compatibility are verified; otherwise, native reports linked to external sources are far more reliable than fabricated code locations.

A quality DevSecOps pipeline does more than count alerts. It **validates result integrity, preserves provenance, protects sensitive data, compares baselines within fixed scopes, distinguishes deduplication from correlation, and grounds triage verdicts in evidence**. That is what turns SARIF into a useful interchange format in CI/CD, rather than mistaking a schema-valid report file for proof that an application is secure.
