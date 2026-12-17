# Static Application Security Testing (SAST) and Result Limitations

Static Application Security Testing (SAST) inspects source code or compiled code to identify implementation patterns that can lead to security vulnerabilities without running the application like a real user. In CI/CD pipelines, SAST enables early detection of flaws such as SQL injection, command injection, cross-site scripting, path traversal, insecure cryptography, or missing access control checks. Results can be surfaced on pull requests so developers fix issues before changes are merged.

Within **DEVSECOPS_PIPELINE_SECURITY**, SAST is one layer of the security gate. It provides signals about risks in code, not proof that an application is secure. An alert may be a false positive because the tool misunderstood context; a vulnerability may go undetected because a language, framework, data flow, or configuration is not yet supported by the tool. Combine SAST with code reviews, testing, SCA, secret checks, IaC/container scanning, and appropriate dynamic testing.

## 1. What Does SAST Check?

SAST analyzes code structure and flows to find how untrusted data or sensitive privileges could be misused. Depending on the tool, analysis may rely on expressions, abstract syntax trees (AST), control flow, data flow, taint analysis, or framework semantic models.

Common issue categories checked:

- **Injection:** input data concatenated into SQL, shell, LDAP, template, or other queries without proper parameterization/control.
- **XSS:** untrusted data placed into HTML, JavaScript, attributes, or URLs without context-appropriate encoding.
- **Path traversal:** user-controlled paths able to escape allowed directories.
- **Authentication and authorization:** missing server-side permission checks, client-only checks, or overly broad identities/roles.
- **Cryptography:** unsuitable algorithms, modes, key sizes, or key generation/storage methods.
- **Error handling and sensitive data:** returning stack traces, logging tokens/passwords, or letting sensitive data reach unprotected outputs.
- **Deserialization and parsers:** deserializing untrusted data or processing complex structures in ways that trigger dangerous behavior.
- **SSRF and network access:** input controlling URLs or connection targets without restricting host, scheme, and address.
- **Resource management:** missing size, time, or iteration limits in abusable execution paths.

A good finding should pinpoint the code location, detection rule, severity, involved input data, sensitive sink, and why that path can be dangerous.

## 2. Distinguishing SAST from Other Checks

Security tools may catch overlapping issues while observing the system from different angles.

| Check Type | Primary Target | Example Finding | Typical Limitations |
|---|---|---|---|
| SAST | Source code or bytecode, structure and data flow | Untrusted input reaching an unparameterized SQL statement | May lack runtime, framework, or cross-boundary data flow context |
| SCA | Third-party dependencies and packages | Library version with CVE, disallowed license | Does not prove the vulnerability is exploitable in the specific app |
| Secret scanning | Scanned repository contents and history | Committed token or private key | Cannot find every encoded, transformed, or out-of-scope secret |
| DAST | Running application via UI or API | Endpoint returning sensitive data or observable injection | Only tests routes, states, and payloads actually exercised |
| IAST | Running code with an agent tracing flows | Data flow from request to sink at runtime | Depends on test coverage and agent integration support |
| IaC scanning | Terraform, manifests, policies, and infra config | Public bucket, overly broad IAM permissions | Does not fully reflect live runtime resource state |
| Container/image scanning | Images, OS packages, and container config | OS package with CVE, running as root | Does not replace application logic analysis or runtime deployment checks |

SAST does not replace SCA: application code may be clean while still packaging a vulnerable dependency. Conversely, SCA does not detect logic bugs written by the development team. Apply layers appropriate to each risk type and avoid treating any single tool as a comprehensive security gate.

## 3. How Data Flow and Taint Analysis Work

A common approach to detecting injection flaws is identifying data sources, transformations, and sensitive usage points (sinks). The tool marks input data as tainted and tracks whether it reaches a sink without passing through appropriate protection.

- **Source:** request parameters, headers, cookies, message queues, file uploads, environment variables, or data from external systems.
- **Propagation:** variable assignments, function calls, passing through objects, mappings, serialization, or persisting and reading back.
- **Sanitizer/validator:** checking or transforming data appropriately for the exact usage context.
- **Sink:** SQL execution, shell execution, HTML rendering, file operations, deserialization, or HTTP requests.

Risky pseudocode example:

```python
def find_user(request, db):
    name = request.query["name"]
    sql = "SELECT * FROM users WHERE name = '" + name + "'"
    return db.execute(sql)
```

Data from the query parameter flows directly into the SQL statement. The standard fix is using parameterized queries:

```python
def find_user(request, db):
    name = request.query["name"]
    return db.execute(
        "SELECT * FROM users WHERE name = ?",
        [name]
    )
```

SAST can flag string concatenation at SQL sinks or recognize parameterized query APIs as safe. However, results depend on the tool knowing the framework, database wrappers, helper functions, and how data passes across modules. If a team writes custom wrappers without configuring source/sink/sanitizer models, the tool may miss paths.

## 4. Sources, Sinks, and Sanitizers Must Match Context

A check valid in one context can be unsafe in another. For example, HTML escaping does not protect SQL; checking that a string is numeric does not guarantee a target URL is safe; path normalization alone does not replace file access permission checks.

| Sink | Typical Control Needed | Notes |
|---|---|---|
| SQL query | Prepared statements/parameterized queries, allowlists for dynamic table/column names | Never concatenate input directly into query syntax |
| Shell/process | APIs invoking executables with argument arrays, avoiding shell interpolation | Validate executables and options; data can still be parsed as flags |
| HTML | Output encoding matching HTML text, attribute, JavaScript, or URL context | Never use a single escape function across all contexts |
| File path | Canonicalize, restrict to base directory, check symlinks and permissions | Check path after normalization and before file operations |
| HTTP client | Allowlist scheme/host/port, block internal/metadata addresses where appropriate | Mitigate SSRF and redirects to unintended targets |
| Deserialization | Safe formats, allowed types, size/depth limits | Never deserialize arbitrary objects from untrusted sources |

Never mark a function as a sanitizer simply because its name contains `sanitize`, `escape`, or `validate`. Review its actual behavior, sink context, and how the framework processes the data. If sanitizers are implemented internally, model them in SAST and test them so the tool neither misfires nor trusts them falsely.

## 5. Factors Determining Result Quality

SAST accuracy depends on multiple factors:

- **Language and version:** does the parser support the syntax, compiler flags, and language features the project uses?
- **Framework:** does the tool recognize routing, ORMs, template engines, dependency injection, and middleware?
- **Build configuration:** are a compile database, build graph, generated source, or dedicated profile needed for complete analysis?
- **Source scope:** which source code, tests, generated code, vendor code, submodules, and config files are scanned?
- **Interprocedural analysis:** does the tool trace data flows across functions, modules, services, or process boundaries?
- **Custom APIs:** are internal wrappers properly declared as sources, sinks, or sanitizers?
- **Rule quality:** do rules match the actual framework versions and usage patterns?
- **Exclusions:** are paths or file types excluded such that critical code areas go unscanned?

A "0 findings" result may simply mean the tool found no issues within the executed scope and configuration. It does not prove all code was analyzed, all paths are safe, or all vulnerability classes are supported.

## 6. SAST Limitations: False Positives and False Negatives

### False Positives

A false positive is an alert where, upon reviewing context, data paths, or exploitation conditions, no vulnerability exists as predicted by the rule. Examples:

- Input was properly parameterized or context-encoded, yet the tool did not recognize an internal wrapper.
- Values come from constants or allowlists but are treated as untrusted data.
- The sink executes only inside test fixtures excluded from production artifacts.
- A code branch cannot be reached under actual configurations, though static analysis cannot prove it.

Never close alerts solely with a false-positive label. Document the location, data flow, existing controls, and technical rationale; if many alerts share the same pattern, improve rules/models to reduce noise.

### False Negatives

A false negative is an existing vulnerability that the tool fails to report. Causes may include:

- Unsupported languages, frameworks, APIs, or syntax.
- Data flows passing through reflection, dynamic dispatch, native extensions, generated code, or multiple services.
- Unmodeled custom sources/sinks/sanitizers.
- Excluded files, directories, or code categories.
- Rules not covering specific vulnerability types or patterns.
- Incomplete builds or missing compilation information during analysis.
- Vulnerabilities depending on runtime configuration, production data, or call ordering unmodeled by static analysis.

Reduce false negatives by inspecting scan scope, build configuration, rule coverage, internal APIs, and cross-checking against reviews/tests. Never aim solely to reduce alert counts; monitor unanalyzed code areas as well.

## 7. Classifying Severity and Exploitability

Scanner-provided severity is an initial signal. Teams must evaluate exploitability, exposure paths, and real-world system impact.

Triage questions:

1. Can untrusted data actually reach the source?
2. Can the source be controlled from the Internet, internal users, other jobs, or stored data?
3. Does the path to the sink actually exist in build/runtime configurations?
4. Is a sanitizer or authorization check executed before the sink?
5. With what privileges does the sink run, and what data/resources can it impact?
6. Are there additional exploitation prerequisites such as authentication, feature flags, network permissions, or configs?
7. Does the finding affect production code, test-only code, or unpackaged code?
8. Are existing mitigations and test evidence in place?

Record original tool severity and post-triage risk rating separately. Never downgrade severity merely because a finding is hard to fix or noisy; if accepting risk, require an owner, rationale, compensating controls, and expiry date.

## 8. Integrating SAST into Pull Requests and Full Pipelines

SAST should run early to give developers feedback before merge, while also running on release revisions to ensure artifacts are built from inspected code.

A reasonable model:

- **Pull request:** scan diffs or relevant scope for fast feedback; bind results to head commit and workflow run.
- **Merge/protected branch:** run a full scan on the merged revision, including official source and build configuration.
- **Release:** verify SAST results match the exact commit/digest being released; never reuse stale results from another revision.
- **Scheduled scan:** re-scan the entire codebase on a schedule when rules, scanners, or advisories update, even without new commits.

If scanning only diffs, undiscovered legacy vulnerabilities can persist. If scanning only in full at the end of the pipeline, developers receive feedback too late. Combine fast pull request scans with scheduled and pre-release full scans.

Never allow untrusted pull request code to run scanners with secrets or registry write permissions. Scanners need to read source; they typically do not need production tokens or deploy permissions.

## 9. Designing Risk-Based Security Gates

Gates need clear, stable, and explainable criteria. Never set a simple "zero alerts" condition because SAST outputs can include false positives and shift when rule sets are upgraded.

Policy examples:

- Block merge/release on confirmed high-severity findings in new code or highly exploitable paths.
- Set fix SLAs based on severity and exposure.
- Distinguish new findings from accepted backlogs with remediation plans.
- Disallow suppressions lacking an owner, rationale, and expiry date.
- When scanners error, time out, or scan incomplete scope, gate status must be failed/incomplete per policy—never passed.
- Exceptions require authorized approval and may be revoked if context changes.

Gates must preserve evidence: scanner/version, rule pack, commit, file scope, timestamp, results, triage state, suppressions, and decision. Storing only total finding counts makes it difficult to reconstruct why a release was allowed.

## 10. Managing Baselines and Known Alerts

Large repositories may carry a backlog of findings predating SAST adoption. Blocking everything immediately can stall pipelines, while ignoring the entire backlog renders the gate ineffective.

Controlled baselines can be used:

- Snapshot current findings by commit, rule ID, location, and stable fingerprint.
- Block new findings or legacy findings whose risk increased or gained active exploitation per policy.
- Assign owners and remediation deadlines to known findings.
- Periodically re-evaluate the baseline when scanners/rule packs change or code is refactored.
- Remove findings from the baseline once fixed and verified by a fresh scan.
- Never use a broad baseline to ignore entire directories or high-risk rules.

Baselines must be reviewed like security configuration code. If anyone can add suppressions or update baselines without review, gates can be silently neutralized.

## 11. Triaging, Suppressing, and Remediating Findings

Each finding needs a clear status, such as new, confirmed, in progress, fixed, false positive, or accepted risk. Statuses must link to rule, fingerprint, commit, and owner.

When handling:

1. Open the code location and trace source, propagation, sanitizer, and sink.
2. Read the rule and scanner documentation to understand detection conditions.
3. Check runtime configuration, framework behavior, and how the endpoint is called.
4. Determine real-world impact and exploitability.
5. Fix using safe APIs or design changes; avoid slapping on arbitrary sanitizers.
6. Write regression tests proving dangerous input is handled properly.
7. Re-run SAST and related tests on the new revision.
8. Record owner, deadline, and closure evidence.

Suppressions are used only with specific technical justification. A suppression should record rule ID, fingerprint/path, approver, rationale, scope, expiry date, and re-evaluation conditions. Avoid global suppressions or disabling a rule simply because one finding is noisy.

## 12. Scanner Quality and Tool Protection

Scanners, rule packs, plugins, and scan configs are also part of the supply chain. If a scanner is swapped or rule packs are tampered with, security gate results become untrustworthy.

- Pin scanner/container images to approved versions or digests.
- Verify download sources, signatures, and checksums for scanners/rule packs where available.
- Manage custom rules in version-controlled repositories with review.
- Limit source read permissions; scanners generally do not need runtime secrets.
- Never grant scanners permissions to edit code or self-approve findings.
- Record scanner version, rule pack, configuration, plugins, and scan timestamp.
- Monitor rule changes and test baseline/gate impact prior to rollout.
- Run scanners inside isolated environments when processing untrusted code.

When upgrading scanners, compare results against the previous version on a representative codebase. Investigate large spikes or drops in findings to distinguish detection improvements from scope or config changes.

## 13. Result Formats and Integration with Development Workflows

Results should be output in structured formats for integration with pull requests, vulnerability management systems, and audits. SARIF is a common format for exchanging code analysis results.

A useful finding should include:

- Rule ID, tool name/version, and severity.
- File, line, position, and stable fingerprint.
- Issue description, CWE, or relevant classification if available.
- Data flow/source-sink trace or evidence helping developers understand the path.
- Commit SHA, workflow run ID, and scan timestamp.
- Triage status, owner, ticket, and suppression/exception if applicable.

Avoid putting secrets, production data, or sensitive request contents into scan results. If scanners attach code snippets, restrict report access and enforce appropriate retention.

## 14. Example SAST Pipeline Flow

```mermaid
flowchart TD
    A[Pull request revision] --> B[Validate scanner and rule pack]
    B --> C[Run SAST on changed code]
    C --> D[Publish structured findings]
    D --> E[Triage new high-risk findings]
    E --> F{Policy gate passed?}
    F -->|No| G[Block merge/release and create remediation work]
    F -->|Yes| H[Merge reviewed revision]
    H --> I[Full SAST scan on merged commit]
    I --> J[Record scan evidence with commit and run ID]
    J --> K[Release gate checks current evidence]
```

This flow is a reference model. A platform may run a full scan before merge rather than after merge, provided results bind to the exact released revision. If commits change after scanning, re-scan or prove prior results still apply to identical content.

## 15. SAST Implementation Checklist

- [ ] Languages, frameworks, build modes, and code types requiring scanning are defined.
- [ ] Source, tests, generated code, and excluded directories are documented.
- [ ] Scanners, plugins, and rule packs are pinned, source-verified, and version-controlled.
- [ ] Custom sources/sinks/sanitizers and internal frameworks are modeled where needed.
- [ ] SAST runs on pull requests and via full scans on release revisions/schedules.
- [ ] Results bind to commit SHA, workflow run ID/attempt, and scanner version.
- [ ] Findings are triaged by exploitability, exposure, impact, and context.
- [ ] False positives have technical justification; suppressions have owner, approver, and expiry.
- [ ] False negatives are mitigated via coverage reviews, rule validation, and complementary testing.
- [ ] Gates block new high-risk findings per published policy.
- [ ] Scanner errors or incomplete scan scopes are never treated as pass.
- [ ] Baselines/backlogs have owners, SLAs, and re-evaluation schedules.
- [ ] Fixed findings have regression tests and confirming scans.
- [ ] Structured reports (e.g., SARIF) are protected and retained per policy.
- [ ] SAST is combined with SCA, secret scanning, IaC/container scanning, code review, and DAST as appropriate.

## 16. Records to Retain for Audits

For each scan and gate decision, retain:

1. **Scope:** repository, commit SHA, branch/PR, scanned files, and exclusions.
2. **Tooling:** scanner/version, rule pack, plugins, custom rules, and configuration.
3. **Execution:** CI platform, workflow, run ID/attempt, job, builder identity, and timestamp.
4. **Results:** finding ID/fingerprint, rule, severity, location, CWE, status, and SARIF report if used.
5. **Triage:** source/sink, exploitability, impact, owner, ticket, and decision.
6. **Exceptions:** suppressions, rationale, scope, approver, expiry date, and compensating controls.
7. **Gate:** policy thresholds, pass/fail/incomplete outcome, bypasses, and approvers.
8. **Remediation:** fix commit, regression tests, confirming scan, and finding closure time.

Re-evaluate whenever adding languages/frameworks, changing build systems, upgrading scanners/rule packs, or altering gate policies. SAST delivers value when results are interpreted in context, analysis scope is transparent, alerts are handled responsibly, and evidence binds accurately to the revision producing the artifact.
