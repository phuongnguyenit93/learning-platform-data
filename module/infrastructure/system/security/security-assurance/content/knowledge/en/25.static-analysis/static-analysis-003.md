# False Positive

A **false positive** in **static analysis** occurs when a static analysis tool emits an alert for a flaw or behavior deemed unsafe, but after full evaluation according to **rule definition, data path, configuration, product, and applicability scope**, the assertion of that violation is **incorrect**. In security analysis (SAST – Static Application Security Testing), false positives can waste development team time, cause alert fatigue, or lead to indiscriminately disabling rules. Conversely, labeling a real flaw as a “false positive” degrades risk detection capability.

For example, a tool reports **SQL injection** because it sees data from an HTTP request reaching a query. However, the actual code uses a **PreparedStatement** to bind values and does not concatenate input into SQL syntax. If the tool misidentifies this handling mechanism, the finding may be a false positive **for the SQL injection weakness described by the rule**, once a reviewer thoroughly verifies query construction and related branches. Nevertheless, the same endpoint might still lack **tenant/object authorization**; the SQL injection alert being wrong **does not prove the entire endpoint is secure**.

This lesson belongs to the **Static analysis** chapter of the **SECURITY_SECURITY_ASSURANCE** module, aimed at *building an evidence-based approach to evaluate whether a system meets security objectives—from risk analysis, requirements, and security controls to testing, auditing, and finding remediation; and learning to organize a continuous security assurance program in development and operations*. Therefore, the focus is not on finding tricks to “make the scanner green,” but on building an **evidence-backed finding triage process with accountable reviewers, scoped decisions, and change control over time**.

**Key takeaway:** a false positive is a **substantiated conclusion about an alert in a specific version/scope**, not a convenient label to clear alerts from a dashboard. **No scanner report** or a **failed scan** likewise does not mean there are no vulnerabilities.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Define true positive, false positive, true negative, and false negative, and understand their relationships.
2. Distinguish **false positive**, **not applicable**, **mitigated**, **risk accepted**, **duplicate**, **already fixed**, and **insufficient evidence**.
3. Analyze a SAST finding along **source → propagation → sanitizer/validator → sink**, trust boundaries, and attack preconditions.
4. Understand why rule heuristics, framework models, aliases, reflection, dependency injection, dynamic dispatch, and configuration can generate false alerts.
5. Distinguish rule detection from **actual exploitability**, while avoiding dismissing issues solely because an exploit was not reproduced.
6. Design a triage workflow with baselines, evidence, confidence, reviewers, and risk-based SLAs.
7. Evaluate Java/Spring examples involving SQL injection, XSS, path traversal, SSRF, hardcoded secrets, cryptography, and authorization.
8. Understand how to use **suppressions, exclusions, baselines, and triage statuses** semantically and under change control.
9. Write concise, clear finding rebuttal rationales with code/context, tests, and applicability scope.
10. Build regression tests for false-positive fixes and detect when a suppressed rule becomes dangerous after a code change.
11. Evaluate precision, recall, false-positive rate, and triage metrics without creating misleading KPIs.
12. Distinguish SAST, SCA, DAST, unit/integration tests, threat models, and runtime evidence in Claim–Argument–Evidence.
13. Design CI/CD security gates that neither convert scanner errors into zero findings nor automatically accept suppressions.
14. Coordinate developers, reviewers, AppSec, product owners, and risk owners in finding decisions.
15. Manage engineering and governance to **reduce noise without increasing false negatives**.
16. Organize continuous assurance: retests, audit trails, reopen triggers, and measuring conclusion quality across releases.

## 2. Nature of False Positives in SAST

### 2.1. A Tool Finding Differs from a Confirmed Vulnerability

A **finding** is the output of a check. It may include a rule ID, file, line, severity, message, data-flow trace, CWE mapping, and remediation suggestion. A finding does not automatically prove:

- That an untrusted data flow reaches a real sink.
- That the execution path is reachable in build/runtime.
- That sanitization/parameterization is wrong or missing.
- That threat preconditions are satisfied.
- That a user is authorized to invoke the entry point.
- That the component belongs to the deployed artifact.
- That severity reflects actual impact.
- That the vulnerability exists across all environments/tenants.
- That no other safeguards or alternate paths exist.

**Triage** is the process of verifying these points and determining what risk the finding represents. Tool findings deserve attention, but conclusions must rest on **evidence**.

### 2.2. Two Very Different Questions

1. **The rule claims a violation; do the facts and data prove a violation per the rule?** This is the true positive/false positive question.
2. **If the violation is real, can it be exploited, what harm can it cause in the specific product, and how should it be prioritized?** This is the exploitability/risk question.

A **true positive** may have its risk reduced by compensating controls. In that case, do not call it a false positive. An alert about an API **not present in the evaluated product** may be **not applicable** by scope; do not default to labeling it false positive if the issue actually exists in another artifact.

### 2.3. Illustrative Evaluation Chain

~~~mermaid
flowchart TD
    F["SAST finding"] --> I["Identify rule, target, build"]
    I --> D{"Evidence of unsafe behavior per rule?"}
    D -->|"Yes"| T["True-positive technical finding"]
    D -->|"No, with proof"| FP["False positive within scope"]
    D -->|"Unclear"| U["Needs investigation / evidence gap"]
    T --> R["Assess exposure, impact, controls"]
    R --> X{"Risk decision"}
    X -->|"Fix"| M["Remediate + verify"]
    X -->|"Compensating control"| C["Mitigated, residual risk"]
    X -->|"Approved exception"| A["Time-bound accepted risk"]
    FP --> E["Document rationale + regression trigger"]
    U --> V["Review code, config, data flow, tests"]
    V --> D
~~~

### 2.4. Why Is an Incorrect FP Label Dangerous?

If a real SQLi is marked FP:
- Developers may not fix the vulnerability.
- CI may suppress the finding indefinitely.
- Similar code may be considered “safe” during reviews.
- Audit reports overstate the percentage of resolved findings.
- Incident response is unaware of an affected area.
- The risk owner is not informed of residual risk.
- The scanner rule might be disabled organization-wide.

Therefore, **false-positive classification must have traceable reasoning and an appropriately authorized reviewer**.

## 3. Confusion Matrix: TP, FP, TN, FN

### 3.1. Concepts

| Reality / Scanner Result | Scanner Alerts | Scanner Does Not Alert |
|---|---|---|
| **Weakness exists as defined within scope** | **True Positive (TP)** | **False Negative (FN)** |
| **No weakness as defined within scope** | **False Positive (FP)** | **True Negative (TN)** |

Examples:
- TP: code concatenates an untrusted parameter into SQL syntax, SAST reports SQL injection, review confirms.
- FP: code uses parameter binding properly, yet the taint engine still reports the value reaching an unsafe sink.
- FN: code has SQL injection, yet SAST misses it because a dynamic query builder is unmodeled.
- TN: code is safe and the scanner does not alert.

### 3.2. One Alert Set Is Insufficient to Compute System-Wide TN and FN

In practice, **TN and FN are usually not fully known** because you cannot easily know every place lacking a vulnerability or missed by the tool. Only with a **controlled labeled benchmark/ground truth** does the confusion matrix have complete data for a defined population.

Do not infer **recall = 100%** simply because all findings were reviewed and no bugs outside the scanner were recorded.

### 3.3. Basic Formulas

With **TP, FP, TN, FN** determined within the same evaluation set:

- **Precision:** TP / (TP + FP). Among issued alerts, how many are actually correct?
- **Recall / True Positive Rate:** TP / (TP + FN). Among actual defect cases, how many did the scanner detect?
- **False Positive Rate (FPR):** FP / (FP + TN). Among non-defect cases, how many were falsely flagged?
- **Specificity:** TN / (TN + FP).
- **False Discovery Rate (FDR):** FP / (TP + FP) = 1 − precision (when denominator is non-zero).
- **F1:** 2 × precision × recall / (precision + recall), when sufficient data exists.

**Note:** “FP share among triaged alerts” = FP / total classified alerts **differs** from FPR = FP/(FP+TN). In SAST operations, you typically only know the set of triaged alerts, making it easy to measure **estimated FP proportion/precision** and hard to compute true FPR.

### 3.4. Calculation Example

A benchmark has ground truth for 200 cases:
- TP = 70
- FP = 20
- FN = 10
- TN = 100

Then:
- Precision = 70 / (70 + 20) = **77.78%**.
- Recall = 70 / (70 + 10) = **87.50%**.
- FPR = 20 / (20 + 100) = **16.67%**.
- FDR = 20 / 90 = **22.22%**.
- Specificity = 100 / 120 = **83.33%**.

These numbers are meaningful only for the **defined benchmark and scan conditions**. They must not be used to claim a scanner has identical effectiveness across every Java service, framework, threat model, or ruleset.

### 3.5. Precision–Recall Trade-Off

A more sensitive rule can catch more bugs but also creates more FPs; a very strict rule has fewer FPs but increases FNs. The goal of a security assurance program is not solely minimizing FPs, but **detecting significant risk at reasonable triage cost without hiding vulnerabilities**.

A detector for **critical remote code execution** may prioritize high recall with additional triage. A style rule may prioritize low noise. The trade-off depends on impact, trust boundaries, and operational capacity.

## 4. How Static Analysis Works and Why FPs Occur

### 4.1. Source → Data Flow → Sink

Many security SAST rules rely on **taint analysis**:

~~~mermaid
flowchart LR
    S["Source: user input"] --> P["Propagation via variables/functions"]
    P --> V["Validation / transformation"]
    V --> K["Sink: SQL, HTML, process, file, URL"]
    K --> F{"Rule/model considers unsafe?"}
    F -->|"Yes"| A["Finding"]
    F -->|"No"| N["No finding"]
~~~

- **Source:** where untrusted data enters, e.g., request query, headers, message queue, or file.
- **Propagation:** assignments, concatenation, method calls, object fields.
- **Sanitizer/validator:** mechanism that can remove certain hazards or reduce taint **in a specific context**.
- **Sink:** sensitive operation such as SQL execution, HTML rendering, OS command, URL fetch, filesystem access, deserialization.
- **Rule/model:** defines which paths/conditions warrant an alert.

FPs occur when the tool **does not fully understand** a valid protective layer or over-approximates infeasible data paths.

### 4.2. Common Technical Causes

| Cause | Situation | Needs verification |
|---|---|---|
| **Missing framework modeling** | Tool unaware of internal wrapper's prepared parameter binding | Wrapper truly binds, does not concatenate SQL |
| **Unrecognized custom sanitizer** | Library escapes HTML suitably for context | Is sanitizer right for sink/context/encoding? |
| **Path-insensitive analysis** | Tool merges two mutually exclusive conditional branches | Are control-flow/guards real at runtime? |
| **Context-insensitive analysis** | Results from safe call site mixed with another call site | Function call context and arguments |
| **Alias/points-to imprecision** | Tool assumes two objects point to the same data | Actual reference paths and mutation |
| **Reflection/dynamic dispatch** | Many possible targets inferred broadly | Runtime wiring/configuration |
| **Dependency injection** | Spring bean mapped inaccurately by tool | Actual active bean/profile/qualifier |
| **Generated/test code** | Scanner inspects non-production code | Build/test scope and asset mapping |
| **Unreachable/dead code** | Code not packaged or called in release | Artifact and runtime reachability evidence |
| **Weak constant propagation** | Safe constant value treated as untrusted | Can value change via config/inputs? |
| **Regex/heuristic pattern** | Comment containing “password” flagged as secret | Is credential real and usable? |
| **Non-standard source types** | Tool marks every data field as user-controlled | Data source provenance |
| **Unmodeled security library API** | Tool unaware of parameterized route builder | Verify generated query/command |
| **Sanitizer overload/confusion** | Tool alerts even on exact safe wrapper | Check all overloads/versions and bypasses |

### 4.3. “Sanitized” Must Be Context-Correct

A helper named **sanitize** does not guarantee safety by itself. Examples:
- HTML escaping does not replace SQL parameterization.
- URL encoding does not prevent SSRF if the server can fetch arbitrary destinations.
- A regex stripping quotes does not solve shell injection.
- Stripping **../** does not always prevent path traversal via symlinks/encoding.
- JWT decode is not equivalent to verifying signature/issuer/audience.
- Input length validation does not replace authorization.

An FP is valid only when protection is verified against the **actual threat/sink**, not based on a method name.

### 4.4. Static Reasoning Has Limits

SAST can:
- Scan many code paths quickly and repeatedly in CI.
- Detect patterns with good coverage per language/rules.
- Provide useful taint traces for verification.
- Inspect code without a runtime environment.

However, it often misses business roles/tenants, runtime policies, vendor configs, dynamic loading, or attack context. **An alert requires triage, and an unflagged area still needs risk-based security tests.**

## 5. Distinguishing FP from Other Statuses

### 5.1. Decision Table

| Status | Meaning | Action/output |
|---|---|---|
| **True positive** | Technical violation per rule truly exists | Remediate, mitigate, or risk decision |
| **False positive** | Rule/tool misjudged for verified target/conditions | Save rationale, scope, review, regression trigger |
| **Not applicable** | Requirement/weakness does not apply to artifact, platform, or feature in scope | Record scope rationale, evidence, reassess trigger |
| **Duplicate** | Two finding records describe the same weakness/root cause | Link original finding, do not drop risk |
| **Fixed already** | Flaw existed previously, but evaluated build fixed it | Verify version/deploy, close with evidence |
| **Mitigated** | Weakness remains, but another control reduces exposure | Validate compensating control, residual risk |
| **Risk accepted** | Weakness/risk accepted with authority and time limit | Decision record, monitoring, expiry |
| **Needs investigation** | Insufficient information to classify | Gather code/config/test evidence |
| **Scanner error / unassessed** | Scan invalid or did not run | Tool health remediation, rerun; do not Pass |
| **Suppressed** | Finding hidden/ignored via technical mechanism | Need underlying rationale/status; suppression ≠ FP |

### 5.2. True Positive Yet Not Exploitable Under Current Conditions?

For example, a rule detects unsafe deserialization in a module running only in an internal maintenance test harness, with no input from untrusted users in the deployed product. It may be:
- **Not applicable** to production runtime if the harness is absent from the artifact.
- **True positive with low current exposure** if code is present but paths receiving untrusted input are blocked by network/auth controls.
- **Needs investigation** if it is unknown whether the plugin can be activated.

Do not default to calling FP from an assertion that “nobody calls that method.” Concluding requires inspecting build, call paths, entry points, configuration, and threat assumptions.

### 5.3. Risk Score Does Not Determine Truth/Falsehood

A low-CVSS finding can still be a true positive. A critical finding can be a false positive. **Severity/priority** describes consequence and urgency (per an assessment method); the **FP/TP verdict** states whether the detection is accurate. Do not collapse the two labels into one.

### 5.4. Failure to Reproduce an Exploit Does Not Prove FP

Reproduction may fail because:
- Proper preconditions were not met.
- The test did not reach the exact code path.
- The environment lacked a feature/config.
- Payloads did not cover a variant.
- WAF/rate limit masked behavior.
- Race/timing is hard to reproduce.
- Runtime testing tool lacked protocol support.
- Impact is indirect, with no immediate HTTP response.

An FP conclusion requires a **positive argument based on source/sink/guard/config**, not just “I tried a few payloads and it didn't work.”

## 6. Preflight Before Triaging a SAST Finding

### 6.1. Standardize Input Data

Gather:
1. Finding ID and stable fingerprint.
2. Scanner name/version/rule ID/version/CWE mapping.
3. Rule message and detection principle.
4. Source revision, build target/module, scan timestamp.
5. File path, line range, and data-flow trace.
6. Source API, propagation steps, sink API.
7. Severity/confidence and rule documentation.
8. Relevant code/config/framework/library versions.
9. Runtime/environment/build inclusion (if applicable).
10. Link to bug/incident/previous triage.
11. Owner and triage deadline by risk.
12. Warnings: unsupported language, partial analysis, disabled rules, failed upload.

### 6.2. Identify Target and Population

A finding in a test module differs from a production service. There may be:
- Multi-module Maven/Gradle.
- Shared libraries used across services.
- Dynamic profiles.
- Generated classes.
- Native/JNI dependencies.
- Multiple branches/releases.
- Containerized workers.
- Legacy batch exports.
- Cloud functions/queue consumers.

Do not look solely at the repository path. Verify **which code actually builds/deploys and who owns it**.

### 6.3. Prepare Triage Questions

- What vulnerability does the rule assert, beyond just matching a keyword?
- From what source does the data originate? Is it truly attacker-controlled?
- Can the flow reach the sink?
- What validation/encoding/parameterization exists, and where?
- Does the control apply across all branches/overloads?
- Is the sink genuinely dangerous in that context?
- Are there differences between static assumptions and runtime behavior?
- Which components/roles/tenants/configs did the tool omit?
- What evidence refutes or confirms each step?
- What are the unknowns?
- If FP, what change would invalidate the prior verdict?

### 6.4. Do Not Collect Secrets as Evidence

Evidence should consist of code diffs, sanitized logs, synthetic fixtures, and approved test results. Do not paste production passwords, API tokens, private keys, or learner data into tickets to prove an alert is true or false.

## 7. Evidence-Based Triage Workflow

### 7.1. Recommended Workflow

~~~mermaid
flowchart TD
    F["New SAST finding"] --> H["Check scan health + target/build"]
    H --> K["Read rule + trace, identify weakness"]
    K --> S["Analyze source, guards, propagation, sink"]
    S --> C{"Sufficient evidence?"}
    C -->|"Bug exists"| TP["True positive"]
    C -->|"Proof tool erred"| FP["False positive"]
    C -->|"Not yet"| U["Need more evidence"]
    U --> V["Code/config review + safe test"]
    V --> S
    TP --> R["Fix / mitigation / risk decision"]
    FP --> D["Rationale + bounded suppression if needed"]
    D --> G["Review, expiry, and change triggers"]
    R --> T["Retest + deployment verification"]
    T --> A["Assurance evidence/closure"]
    G --> A
~~~

### 7.2. Triage Must Have Two Outputs

**Technical verdict:** whether the alert describes a real weakness, based on evidence within scope.

**Security/risk decision:** if a weakness exists, remediation priority or compensating controls, or authorized acceptance. Do not alter the technical verdict merely to bring KPIs to target levels.

### 7.3. Triage Prioritization

Prioritization may consider:
- Internet-facing exposure, public inputs, and privileged sinks.
- Sensitive data and tenant isolation.
- Known exploited classes/rule quality.
- CWE/weakness impact (RCE, authz bypass, injection).
- Data-flow confidence.
- Asset criticality and blast radius.
- Fix complexity and scope.
- Unknowns/uncertainty.
- Tool false-positive history per rule, **but never use history to auto-dismiss**.

Do not sort solely by scanner severity. A low-priority finding at an authorization boundary can be far more dangerous than a high-severity heuristic in a test fixture.

### 7.4. Triage SLAs and Reviewers

Organizations should define risk-based deadlines, owners, and reviewer tiers. For example, findings on high-impact security boundaries require AppSec or specialized reviewers before suppression, whereas style rules can be handled by tech leads. This is an internal decision; **there is no universal SLA**.

### 7.5. Escalation Signals

- Multiple call paths or components flagged together.
- Rule involves critical weakness and controls are hard to prove.
- Unclear taint trace, complex dynamic/reflection and runtime context.
- Mitigation relies solely on WAF or frequently changing network assumptions.
- Finding could lead to cross-tenant data exposure.
- Ambiguous supplier component/version mapping.
- Developer wants broad repository-wide suppression.
- Missing owner, missing tests, or poor scanner job health.

## 8. Java Case: SQL Injection Falsely Flagged Due to a Wrapper

### 8.1. Problem

A Java API allows instructors to filter grades by classId. The tool marks **classId from HTTP request → repository → SQL execution** as tainted. Parameter binding is already implemented, but the internal wrapper is unmodeled by the engine.

~~~java
public List<GradeRow> findGrades(
        AuthenticatedPrincipal principal,
        long classId) {

    String query = """
        SELECT id, learner_id, grade
        FROM grades
        WHERE tenant_id = ? AND class_id = ?
        """;

    return jdbcTemplate.query(
            query,
            gradeRowMapper,
            principal.tenantId(),
            classId
    );
}
~~~

### 8.2. Why Could the Finding Be an FP?

- The SQL statement is **constant**, not concatenating input into SQL syntax.
- The library API in this configuration uses **bind parameters** for values.
- The parameter list is separated from query text.
- There is no dynamic ORDER BY, table name, or raw SQL concatenated into the query.
- The actual code path matches the scanned build.
- Mapping/library version confirms semantics.
- Other overloads/call sites may differ and require separate inspection.

If the engine treats every string “entering a query” as SQL injection, the sink model may be overly broad. **Review code and API contracts**, optionally using integration tests to prove inputs are treated as data.

### 8.3. Yet What Other Risks Remain?

The snippet above does not prove `principal.tenantId()` is a verified identity or that the principal is authorized to view **classId**. If the endpoint lets a teacher in tenant A view any class in tenant A while policy restricts them to assigned classes, **BOLA** still exists. Classifying SQLi as FP does not mean the authorization policy passes.

### 8.4. Sample Rationale

> **Verdict:** False positive for SQL injection rule at call site X on source revision Y. Query text is statically defined; tenantId and classId values are bound by JDBC into placeholders via verified API overload. No input participates in constructing SQL syntax on this path; confirmed by integration test with special characters and code review. **Scope:** inspected call site, JDBC version/config recorded in evidence. **Exclusions:** authorization and other dynamic queries are not concluded from this review. **Reassess:** when wrapper/overload/query construction changes.

A good rationale specifies **subject, technical reason, evidence, and limits**, not just “false positive – library safe.”

## 9. Java Case: When Is a SQL Injection Warning a True Positive?

### 9.1. Query Text Concatenated from Input

~~~java
// Anti-pattern: value is not bound.
String query =
        "SELECT * FROM grades WHERE class_id = "
        + request.getParameter("classId");

Statement statement = connection.createStatement();
ResultSet rows = statement.executeQuery(query);
~~~

With request data entering **SQL syntax**, the finding is valid. Arguing “classId is just a number” is insufficient without proper server-side parsing/type enforcement and safe query construction.

### 9.2. Case Appearing Fixed Yet Still Dangerous

~~~java
// Value is bound; however, sortColumn enters SQL syntax directly.
String query =
        "SELECT id, grade FROM grades WHERE class_id = ?"
        + " ORDER BY " + request.getParameter("sortBy");

PreparedStatement statement = connection.prepareStatement(query);
statement.setLong(1, classId);
~~~

Binding classId **does not protect sortBy**. Because identifiers/directions cannot use standard value placeholders in SQL syntax, an allowlist and explicit mapping from client enums to server-permitted identifiers are required.

### 9.3. Correct Triage

- SQLi on classId handled via bind: potentially FP for the classId path.
- SQLi on sortBy remains TP.
- Tenant scoping and DB least privilege are separate requirements.
- If the scanner flags the whole line together, the reviewer must **separate sinks/data flows** and not suppress the entire method while a dangerous path remains.

## 10. Java Case: XSS and Context-Specific Output Encoding

### 10.1. XSS Alert Flagged at Template Location

Suppose a controller returns **displayName** into a template with auto-escaping in an HTML text context. The SAST engine sees profile data flowing to the template renderer and reports XSS.

~~~java
@GetMapping("/profile")
public String profile(Model model, AuthenticatedPrincipal principal) {
    UserProfile profile = profileService.loadFor(principal);
    model.addAttribute("displayName", profile.displayName());
    return "profile"; // Template engine handles HTML output.
}
~~~

If the template renders displayName using **escaped text output** syntax per a verified framework/version/config, a finding assuming raw output may be an FP. However, “the template engine escapes by default” is only a lead, not complete evidence.

### 10.2. Mandatory Questions

- Is this an **HTML text**, attribute, JavaScript, CSS, or URL context?
- Does the template use an escaped expression or an unescaped/raw HTML construct?
- Is auto-escaping enabled for that exact engine/version/template?
- Does data pass through further client-side rendering/DOM methods?
- Is a custom helper/sanitizer or different URL resolver used?
- Is rich text sanitized against an allowlist before rendering?
- Is there stored XSS in admin dashboards/emails/notifications?
- Does any output path concatenate into inline JavaScript?
- Content Security Policy is defense in depth, not a substitute for context-specific encoding.

### 10.3. Same Value, Different Contexts

| Output context | Protection needed | FP evaluation |
|---|---|---|
| HTML text | HTML entity encoding per template context | Can be FP if auto-escaping is proven |
| HTML attribute | Attribute encoding and avoiding dangerous attribute contexts | Do not infer from HTML text tests |
| JavaScript string/data | Safe serialization/context-aware handling; avoid script concat | HTML escaping is usually insufficient |
| URL/redirect | Validate scheme/destination/policy; proper URL component encoding | Do not infer from HTML escaping |
| Rich HTML | Proven sanitizer/allowlist and safe renderer | Raw render may remain TP |
| DOM sink | Use textContent or safe DOM APIs instead of innerHTML where suitable | Backend encoding insufficient if frontend reinterprets |

**A sanitizer can be right for context A yet wrong for context B.** Do not suppress all XSS warnings simply because a function is named escapeHtml.

### 10.4. Verification Tests

Using **synthetic payloads** in an authorized environment, verify:
- Output does not execute active script per policy.
- Valid content still renders properly.
- Client JavaScript does not use unsafe sinks.
- Template config/escaping is verified on the **deployed build**.
- Stored content displays safely across relevant views/roles.
- No data leaks via errors/logs.
- Tool FP suppression applies only to the exact call site/context.

### 10.5. Correct Conclusion

If the finding only asserts direct XSS through HTML text that the template escapes properly, it may be FP for **this rendering path**. However, open a separate finding or continue investigation if an unsafe raw HTML path exists. Do not turn one view's FP into “all user data is safe.”

## 11. Java Case: SSRF, Destination Allowlists, and Analyzer Limits

### 11.1. A URL Reaching an HTTP Client Is Not Enough to Conclude

Suppose code imports documents from a URL. SAST reports **Server-Side Request Forgery (SSRF)** because a value from the request enters an HTTP client.

If the endpoint only lets users choose a **partner ID** and the server fetches an approved URL from controlled immutable config, an alert assuming user-supplied arbitrary destinations may be FP for that exact data flow. Yet verify:
- Is the partner config truly controlled? Who can modify it?
- Can parameters influence host/scheme/port/path?
- Does the HTTP client follow redirects to out-of-policy addresses?
- Are DNS resolution/rebinding/IPv6/private/link-local destinations protected?
- Is network egress restricted?
- Are headers/tokens forwarded automatically?
- Are URL parsing/canonicalization accurate?
- Does the API have a legacy branch permitting raw URLs?
- Can runtime plugins/config alter targets unseen by the tool?

### 11.2. Design Reducing Attack Surface

~~~java
// Conceptual pattern: server selects endpoints only from an approved
// partner list; users do not supply arbitrary URLs.
URI url = approvedPartnerEndpoints.get(partnerId);
if (url == null) {
    throw new IllegalArgumentException("Unknown partner");
}
PartnerDocument document = restrictedPartnerClient.fetch(url);
~~~

**This code alone is insufficient** to disprove SSRF: approvedPartnerEndpoints might hold untrusted URLs, restrictedPartnerClient might follow redirects, or egress policy might not be enforced. Configuration and runtime behavior must be examined.

### 11.3. Accurate Classification

- Client calls only hardcoded/trusted URLs unaffected by users → alert on arbitrary destination control may be FP after verifying source provenance.
- User can supply out-of-policy URLs, but a WAF blocks certain IPs → may be mitigated TP, not automatically FP.
- User chooses partner ID, yet config is freely editable by tenant admins → consider actor capabilities, do not rush to FP.
- Scanner misses data flow due to a resolver wrapper → potential **false negative**, test further.

### 11.4. Required Evidence

Data-flow analysis from request to destination, config ownership/permissions, client redirect policy, DNS/IP validation/egress controls, tests in an isolated environment, and deployment scope. Do not call “block localhost” complete SSRF prevention.

## 12. Java Case: Path Traversal and Canonicalization

### 12.1. Why Scanners Flag This Easily

Seeing **filename from request → Files.readAllBytes**, SAST can warn on traversal. A common handling pattern:

~~~java
Path base = Path.of("/srv/learning/uploads").toAbsolutePath().normalize();
Path candidate = base.resolve(userProvidedName).normalize();

if (!candidate.startsWith(base)) {
    throw new SecurityException("Out of allowed directory");
}
return Files.readAllBytes(candidate);
~~~

This is a **path-checking pattern**, not a complete production solution; symlinks, races/TOCTOU, platform behavior, and system permissions can affect it.

### 12.2. Pitfalls When Classifying FP

A reviewer sees **normalize()** and **startsWith(base)** and immediately marks FP. However:
- candidate might resolve through a symlink outside base;
- check/use race could swap the target between the two steps;
- relative base, encoded separators, or differing file permission scopes;
- a user might create/swap a symlink inside the upload folder;
- file ID/tenant authorization is unchecked;
- service runs with overly broad filesystem permissions.

Until these conditions are controlled, a finding may still be **true positive or needs investigation**.

### 12.3. Safer Design

Instead of letting users pass filesystem paths, accept an **opaque file ID**, look up the storage key in a server-side repository, check principal–tenant–file ownership, use object storage/controlled roots, and restrict process permissions. If filesystem operations remain necessary, use appropriate safe resolution/open primitives and address symlinks/races per threat model.

### 12.4. When Can It Be FP?

An API actually accepts only server-generated file references, source-of-truth mapping cannot be modified by users, the storage API prevents path traversal, and the scanner inferred a user-controlled path solely from a variable named “filename.” Requires:
- verifying source and mapping;
- scope covering file ID/ownership;
- code/storage implementation;
- positive/negative tests and deployment config;
- no alternate path accepting raw filenames.

**FP for traversal does not by itself prove the absence of BOLA in file downloads.**

## 13. Java Case: Hardcoded Credentials and Test Fixtures

### 13.1. Heuristic Scans Can Be Noisy

Scanners search for strings like “password,” “token,” “secret,” or high-entropy strings. For example:

~~~java
// Clearly a test fixture not accepted as a real credential.
private static final String SYNTHETIC_PASSWORD =
        "example-only-not-a-real-secret";
~~~

If a scanner flags an exposed production credential on a fixture proven fake/test-only, the finding may be FP for a **real secret leak** rule or not applicable per tool taxonomy. However, **test-only source can also contain real secrets**; do not auto-accept every file in a test directory.

### 13.2. Distinguishing Strings from Credentials

Check:
- Is the string used as a credential anywhere?
- Does it grant access to any real service?
- Is it shared across test/staging/production?
- Was it ever active in the past?
- Does it appear in Git history, images, artifacts, or logs?
- Could the test fixture be packaged into production?
- Is there a secrets manager reference instead of a raw secret?
- Is the scanner rule merely keyword-based or a provider-specific validator?
- Is the token still valid, needing revocation/rotation?

**Do not print or arbitrarily attempt authentication with real secrets** to prove validity. Use secure owner confirmation, secret inventory/rotation evidence, and synthetic canaries per procedure.

### 13.3. Triage Outcomes

| Observation | Appropriate verdict |
|---|---|
| Clearly synthetic test string, no authority, unused outside fixture | FP/not applicable per rule taxonomy, with evidence |
| Real password hardcoded in production Java | TP, requires remediation and rotation |
| Old revoked credential still in history | Do not default to FP; needs exposure, retention, and risk assessment |
| Dummy password used in reachable demo deployment | Check default credential risk, potentially TP |
| Code contains only secret reference URI, not secret value | Potentially FP if rule mistakes reference for secret |
| Vendor token masked | Verify actual unmasked value does not appear; do not trust UI mask alone |

### 13.4. Do Not Use Suppression Instead of Secret Rotation

If a real credential was exposed, suppression only silences the scanner. Remediation may require **revoke/rotate, remove exposure, inspect history/artifacts/log sinks, incident response, and regression tests**. Classifying as FP is inappropriate merely because a developer deleted the line on the current branch.

## 14. Java Case: Authentication/Authorization and Business Logic

### 14.1. Tools May Misunderstand Security Annotations

For instance, a controller protected by Spring Security policy, a custom permission evaluator, or a filter chain. SAST may report “missing authorization” because it cannot analyze framework-specific enforcement.

~~~java
@GetMapping("/classes/{classId}/grades")
public GradeReport getGrades(
        @PathVariable long classId,
        Authentication authentication) {

    AuthenticatedPrincipal actor =
            principalFactory.fromVerifiedAuthentication(authentication);
    return gradeService.getAuthorizedGrades(actor, classId);
}
~~~

If gradeService properly checks actor–tenant–class, a “missing authorization” finding solely because the controller lacks an annotation may be FP. Yet verify **service implementation, endpoint/filter config, method security, direct paths, and test semantics**.

### 14.2. Role Is Not Object Authorization

A snippet:

~~~java
if (!actor.hasRole("TEACHER")) {
    throw new AccessDeniedException("Denied");
}
return gradeRepository.findGradesByClassId(classId);
~~~

Is insufficient if each teacher may only view assigned classes. **Silence from the scanner** does not make this safe; this is an example of a **business authorization false negative** if policy requires per-object checks.

### 14.3. Requirements to Conclude FP

- Principal derives from a verified authentication context.
- Role/permission has proper scope/tenant.
- Actor–resource relationship is enforced on every code path.
- Cache/queue/worker/download paths do not bypass it.
- Tests use **two actors with different permissions and out-of-scope resources**.
- Allow/deny auditing and no unauthorized side effects.
- No config profile drops security filters.
- Ownership/risk context documented.
- Independent reviewer when risk is high.

### 14.4. Three Conclusions Can Coexist

For one SAST finding “No authorization annotation”:
- **False positive** if the rule assumes annotations are mandatory while policy is properly enforced in the service.
- **True positive** if the service actually lacks object authz.
- **Not applicable** if the function only exists in an undeployed test harness.

Do not turn a “safe” config annotation into an answer for all authorization threats.

## 15. Java Case: Cryptography and Rule Heuristics

### 15.1. “Hardcoded IV,” “Weak Random,” or “Weak Hash”

A tool may report:
- Using **Random** instead of SecureRandom for tokens.
- SHA-256 used to store passwords instead of proper password hashing.
- Fixed IV/nonce in modes requiring uniqueness.
- Disabling TLS certificate validation.
- Hardcoded encryption key.
- Use of MD5/SHA-1 for various purposes.

These alerts must be reviewed by **security purpose**, not just API name.

### 15.2. Same Hash API, Different Purposes

~~~java
MessageDigest digest = MessageDigest.getInstance("SHA-256");
byte[] sha256 = digest.digest(binaryArtifactBytes);
~~~

If this checks a **digest of artifact bytes** in an appropriate context, a rule claiming “weak password storage” may be FP because it is not password hashing. However, if used as:

~~~java
byte[] storedPassword =
        MessageDigest.getInstance("SHA-256")
                .digest(userPassword.getBytes(StandardCharsets.UTF_8));
~~~

then raw SHA-256 alone is **not** a suitable password storage method due to missing work factor/memory-hardness/salt policy. This may be TP for “weak password storage.”

### 15.3. Nonce/IV and Context

A constant IV in a unit test checking a known-answer test vector differs from a **constant IV reused in production encryption**. Yet if test vector code is reused by a production helper or real output uses a fixed IV, stay alert.

### 15.4. Difference Between Cryptographic Validity and Compliance

An algorithm may violate policy/contracts even without a specific known attack. A finding “algorithm not approved by policy” can be a **true-positive compliance/control issue** even if the reviewer believes no exploit exists. Do not call it FP merely because “nobody can break the cipher.”

## 16. False Positives in Dependency and Configuration Analysis

### 16.1. SCA Is Not SAST

**Software Composition Analysis (SCA)** identifies packages/dependencies and matches advisories, whereas **SAST** analyzes code/patterns/data flows. Both generate findings, but their FP mechanisms differ.

Examples of SCA FPs:
- Package identity confused between forks/products.
- Overly broad CPE mapping.
- Version has backported patches, though the version string looks old.
- Package is absent from release artifact scan scope.
- Advisory does not apply to that architecture/platform/configuration.
- Duplicate packages or incorrect vendor metadata.

These findings require **SBOM/component identity, deployed artifact mapping, vendor advisories, and VEX/risk evidence**. Do not apply a source/sink taint workflow to every SCA issue.

### 16.2. “Vulnerable Package in Image” Yet Not Exploitable?

If a package exists with affected code while the attack path is restricted, it may be a **true positive component vulnerability** with lower exploitability or **not affected** per VEX with supporting evidence depending on definitions/statuses. Do not automatically call SCA an FP just because no Internet-facing network port is visible; code may be invoked via queues, admin paths, or privilege escalation.

### 16.3. IaC/Configuration FP

An IaC scanner flags a public S3 bucket in a template, yet the deployment stack excludes the resource conditionally or organization-level policies block public access. Inspect:
- Effective compiled IaC plan.
- Actual cloud resources and IAM policies.
- Accounts/regions/environments.
- Public/anonymous access negative tests.
- Control combinations across org/account/resource.
- Drift/out-of-band changes.
- Tool rule semantics: alerting on **config declaration** or **effective exposure**?

If a rule requires “template must declare block public access” for policy compliance, even when cloud org policy blocks it, the finding may still be a **true-positive policy compliance issue**. FP conclusions depend on **requirement definitions**, not just current outcome.

## 17. Confidence and Severity in Triage

### 17.1. Scanner Metrics Do Not Replace Evidence

A tool may assign:
- Severity: Critical/High/Medium/Low.
- Confidence: High/Medium/Low.
- Likelihood/exploitability score.
- CWE/OWASP mappings.
- Rule-specific priority.

These are **classification metadata**, not automatic determinations of technical truth. “High confidence” can still be FP when framework semantics are wrong; “Low severity” can still be TP.

### 17.2. Two-Axis Evaluation

| Technical validity | Business/risk impact | Decision |
|---|---|---|
| TP | High | Priority fix/containment, tests, and evidence |
| TP | Low | Fix per policy or risk decision; do not call FP |
| FP | High tool severity | Dismiss with evidence, update detector/model |
| Uncertain | Potentially high | Escalate, investigate, interim safeguards |
| Not applicable | Outside target scope | Record scope/config/build evidence |
| Mitigated TP | Residual risk may be low | Validate control, risk acceptance if needed |

### 17.3. Can Still Be TP Without an Exploit PoC

Vulnerability validity can be confirmed through **code data flow and policy violation** without constructing a complete exploit. Conversely, a single failed exploit attempt is insufficient to refute. Choose a level of proof **proportionate to risk and weakness type**.

## 18. Managing Suppressions: Blocking Noise Without Hiding Risk

### 18.1. Suppression Is a Technical Mechanism, Not a Verdict

Tools may support:
- **Inline suppression:** annotation/comment disabling a rule at a line/method.
- **File/path exclusion:** omitting a file/directory.
- **Rule disable:** disabling a rule for a module/project.
- **Baseline:** keeping known findings out of gates for new code.
- **Triage state:** marking false positive/accepted/snoozed in the management platform.
- **Custom sanitizer model:** teaching the tool safe semantics of a helper.
- **Configuration tuning:** scoping sources/sinks, severity, tags, framework profile.

Depending on the tool, these can affect **reporting, detection, or gating** differently. Understand the exact mechanism before using it.

### 18.2. Order of Precedence

1. **Verify the finding:** never suppress before triaging.
2. **Fix code if TP** (or manage mitigation/risk with proper authority).
3. If FP due to missing model, **update model/sanitizer/sink** in a verifiable way.
4. If only one call site has FP, apply **narrow suppression**, attaching rationale and owner.
5. Avoid disabling **entire rules or entire repositories** to clear a few findings.
6. Add regression tests for tool behavior and code semantics.
7. Track expiries, code/rule/tool changes, and unreviewed suppressions.

### 18.3. Example of an Accountable Suppression Comment

~~~java
// SAST-SUPPRESSION: SEC-FP-EXAMPLE-12
// Rule: SQL_INJECTION
// Scope: this JDBC call site only.
// Rationale: query is constant and values are bound as parameters.
// Evidence: security review SEC-REV-EXAMPLE-42 and integration test.
// Reviewer: AppSec reviewer assigned by policy.
// Reassess on: query builder or JDBC wrapper changes.
// <tool-specific suppression directive only if supported and approved>
return jdbcTemplate.query(SQL, mapper, tenantId, classId);
~~~

**This is a sample comment, not a specific SAST tool's syntax directive.** In real code, fill in ticket, reviewer, expiry/review triggers, and use official approved syntax. Do not write long comments containing secrets or raw payloads.

### 18.4. Broad Suppressions Can Cause False Negatives

Excluding all of **src/main/java** or disabling the SQLi rule to dodge FPs in one helper can cause the tool to miss real SQL injections introduced later. Measure:
- Excluded scope.
- Before/after rule coverage.
- Scan capability on synthetic seeded TPs.
- Approval and expiry.
- Owner and review schedule.
- Logs of suppression changes.

### 18.5. Baselines Should Have Boundaries

Using a baseline to **avoid blocking the entire repository over technical debt** can be reasonable, provided:
- Baseline fingerprints are stable.
- Every finding has status/risk owner/plan.
- New findings are not swallowed by the baseline.
- Findings reopen when code lines/rules/impact change.
- Periodic reviews and expiries or burn-down plans exist.
- **Open existing risk** is reported separately from new PR risk.

A baseline is not a “permanent scan exemption” for all old code.

### 18.6. Do Not Use False-Positive Labels for Risk Acceptance

If a developer accepts an unauthenticated admin endpoint because “internal network only,” that is a **TP with network mitigation/accepted risk**, not an FP. Mislabeling a technical vulnerability distorts the risk register and can lead to bypasses when network topology changes.

## 19. Verifiable Triage Records

### 19.1. Fields to Include

A triage decision needs **traceability and repeatability**. Recommended metadata:

| Field | Meaning |
|---|---|
| Finding ID + fingerprint | Identify alert across scans/line moves |
| Rule ID/version | What condition the tool is evaluating |
| Tool/version/config | Distinguish detector/analysis changes |
| Source commit/module | Code version under review |
| File/line/method/sink | Call site reviewed; lines can shift |
| Weakness/CWE | Exact alleged issue |
| Data-flow summary | Source, propagation, guards, sink |
| Security context | Trust boundary, actors, data/resources |
| Verdict | FP/TP/not applicable/mitigated/needs investigation... |
| Technical rationale | Code/config/semantic basis |
| Supporting evidence | Links to code diffs/tests/tool docs (no embedded secrets) |
| Scope/exclusions | Exact path/build/variant concluded upon |
| Confidence/uncertainty | Level of certainty and unverified items |
| Owner/reviewer/decision date | Accountability |
| Suppression rule/scope | Mechanism if used |
| Expiry/reassess triggers | When to re-verify |
| Build/deployment linkage | Needed if claims concern running artifacts |
| Residual risk/related findings | Do not conflate rule FP with other risks |

### 19.2. Illustrative YAML Record

This is an **illustrative internal schema**, not a standard format of a specific SAST vendor.

~~~yaml
triage_id: "FP-LEARNING-2026-EXAMPLE-01"
finding:
  id: "SAST-EXAMPLE-145"
  fingerprint: "replace-with-stable-fingerprint"
  tool: "example-static-analyzer"
  tool_version: "populate-actual-version"
  rule_id: "JAVA_SQL_INJECTION"
  rule_version: "populate-rule-version"
  weakness: "untrusted value reaches SQL execution"
  file: "learning-api/src/main/java/.../GradeRepository.java"
  method: "findGrades"
  line: "populate-reviewed-range"
source:
  repository_revision: "populate-commit-id"
  module: "learning-api"
  build_profile: "populate-build-profile"
technical_analysis:
  source: "request.classId (parsed long)"
  propagation: "controller -> service -> JDBC repository"
  sink: "parameterized JDBC query"
  guard:
    - "constant SQL text"
    - "values passed to JDBC bind parameters"
  verdict: "FALSE_POSITIVE"
  rationale: >
    Tool models a value reaching query execution but does not recognize
    the reviewed JDBC overload binds the value, not SQL syntax.
  known_limits:
    - "Only this call site and reviewed build"
    - "Object-level authorization is assessed separately"
evidence:
  code_review: "link-to-reviewed-diff"
  library_api_contract: "link-to-verified-api-version"
  integration_test: "link-to-synthetic-test-run"
review:
  technical_owner: "Learning Backend"
  approver: "AppSec reviewer"
  decided_at: "populate-timestamp"
suppression:
  type: "call-site-only-if-needed"
  reference: "link-to-suppression-change"
  expires_or_reassess_on:
    - "SQL construction or JDBC wrapper change"
    - "Analyzer or rule model change"
    - "New entry point or tenant scope"
related_risk:
  - "BOLA/object authorization handled by separate requirement"
status: "TRIAGED_WITH_EVIDENCE"
~~~

### 19.3. Do Not Assume Templates Guarantee Truth

A record may have all fields filled in while the rationale content is wrong or stale. Reviewers must check **version-accurate code and API semantics**, test results, and scope. Having ticket/evidence links satisfies traceability, not technical validity.

### 19.4. Rationale Must Directly Refute the Allegation

Insufficient example:

> Reviewed. Code is safe. False positive.

Better example:

> Rule JAVA_SQL_INJECTION alerted from request classId to JdbcTemplate.query at call site A. The SQL literal does not vary with input; the invoked overload binds both tenantId and classId as parameters on JDBC implementation/version B. Code review and integration test C verify no SQL syntax manipulation on this path. Verdict is FP solely for SQL injection at call site A; tenant authorization and other queries are assessed separately.

**A good rationale must read independently**, without needing reviewers to recall chat history or ask the author why it was suppressed.

## 20. Finding Identity, SARIF, and Deduplication

### 20.1. Why Line Numbers Are Not Solid Identifiers

A SAST finding can change its:
- File line number due to formatting.
- Path due to refactoring.
- Rule identifier after a tool upgrade.
- Method name due to extraction.
- Message text due to localization.
- Severity due to policy updates.

Matching solely on **file:line** causes moving code to make old findings disappear and reappear as new ones, corrupting both triage history and CI gates.

### 20.2. Fingerprints Should Include Stable Factors

Depending on the tool, combine:
- Rule ID and weakness class.
- Semantic code location or method signature.
- Source–sink path identity.
- Tokenized/syntax context.
- Repository/project/module identity.
- Relevant artifact/branch/source revision.
- Tool-provided stable fingerprint.

No fingerprint algorithm is perfect; manage **collisions, duplicates, split/merge findings, and rule migrations**.

### 20.3. SARIF

**SARIF (Static Analysis Results Interchange Format)** is a static analysis result interchange format commonly used to describe runs, tools/rules, results, locations, code flows, and fingerprints when provided by producers. SARIF helps import/manage findings across pipelines and issue trackers; it **does not prove a finding is TP or FP**.

A SARIF result may carry ruleId, location, message, and fingerprint, yet **organizational triage verdicts/risk/evidence** still need to be managed in a governed system. Do not assume every producer/consumer preserves all properties/extensions across conversions.

### 20.4. When Rule IDs Change

- Maintain old/new rule mappings.
- Verify whether detection semantics are truly equivalent.
- Re-review suppressions based on old rules.
- Do not automatically close all old findings just because an ID disappeared.
- Run comparison/seeded tests and document coverage deltas.
- Keep run/version provenance for auditing.
- Open new findings when new rules detect new variants.

### 20.5. Deduplicate Without Merging Different Root Causes

One method can have two unsafe sinks or two trust boundaries. Two scanner alerts on the same line are not necessarily duplicates. Merge when sharing the **same underlying weakness/fix** while retaining links to affected paths; do not merge SQLi and BOLA just because they share a controller.

## 21. Tuning Rules and Custom Models to Reduce False Positives

### 21.1. Tune Models Instead of Disabling Rules

If a tool produces hundreds of false alerts on the same **prepared query wrapper**, sustainable solutions may include:
- Creating custom sink/source/sanitizer models matching exact APIs.
- Adjusting rule predicates based on framework semantics.
- Adding typed API annotations when supported by the tool.
- Fixing project scan configuration to scan only intended build targets.
- Upgrading the analyzer version to fix framework models.
- Reporting bugs/submitting minimal reproducible cases to the tool vendor.
- Running seeded TP/FP regression tests before broad rollout.

**Do not teach the tool “every method named safeSql() is safe”** if the wrapper has an overload accepting raw query fragments.

### 21.2. Example of a Wrapper with Different Overloads

~~~java
// Overload 1: values bound to placeholders.
public List<Row> safeQuery(String constantSql, Object... bindValues) {
    return jdbcTemplate.query(constantSql, mapper, bindValues);
}

// Overload 2: raw fragments inserted into query syntax.
// The method name can mislead tools and reviewers.
public List<Row> safeQuery(String prefix, String rawSortClause) {
    return jdbcTemplate.query(prefix + rawSortClause, mapper);
}
~~~

If a custom model marks **both overloads** as sanitizers, the scanner could drop **true positives** on overload 2. Model by **full signature, argument position, and semantics**, and test the model itself with examples.

### 21.3. Data-Flow Model Test Cases

A solid custom model should include:
- **Safe case:** binding via the approved overload does not alert SQLi.
- **Unsafe case:** raw string concatenation still alerts.
- **Mixed case:** one bound value + one untrusted raw fragment still alerts.
- **Alias/indirect wrapper case:** helper called across multiple layers.
- **Overload case:** only the safe overload counts as a sanitizer.
- **Regression case:** if API implementation changes, the model/test fails or triggers review.
- **Version scope:** do not apply the model to another library version if semantics differ.

### 21.4. Framework Upgrades

A SAST model accurate for framework version A may err on B. Upgrading Spring, Hibernate, template engines, JSON mappers, or security plugins requires:
- Re-running FP/TP fixtures.
- Reviewing data-flow assumptions.
- Revalidating custom annotations.
- Comparing scan coverage/quality.
- Reassessing suppressions built on old framework behavior.

### 21.5. Triage Cost vs Shared Risk

Not every FP warrants building a complex custom model. Choose solutions based on:
- Number of recurring findings.
- Impact if a rule is mis-modeled.
- Tool support and model testability.
- Number of codepaths sharing the wrapper.
- Maintenance ownership.
- Expected time saved vs regression risk.

## 22. Improving Rule Quality with Negative/Positive Fixtures

### 22.1. Rule QA Needs Testing Too

If AppSec tunes a rule to reduce FPs, test **both directions**:
- Did false alerts drop on safe examples?
- Was detection preserved on unsafe examples?

A test verifying only “safeJdbcWrapper is no longer flagged” could pass by **disabling the entire rule**—clearly failing assurance goals.

### 22.2. Fixture Test Suite

| Fixture ID | Code/pattern | Expected |
|---|---|---|
| FP-FX-01 | JDBC PreparedStatement + bind values | No SQLi alert on bound values |
| FP-FX-02 | Raw SQL concatenation from request | Still alerts SQLi |
| FP-FX-03 | Bound WHERE + raw ORDER BY | Still alerts dynamic identifier injection |
| FP-FX-04 | Auto-escaped HTML text template | No XSS alert in verified context |
| FP-FX-05 | Raw HTML insertion | Still alerts XSS |
| FP-FX-06 | Trusted server-selected fixed partner endpoint | No arbitrary destination SSRF alert if proven |
| FP-FX-07 | User-controlled URL → unrestricted client | Still alerts SSRF |
| FP-FX-08 | Opaque file ID + authorized object mapping | No raw path traversal alert if path is not user-controlled |
| FP-FX-09 | Raw user filename → file open | Still alerts traversal |
| FP-FX-10 | Clearly tagged synthetic test-only secret | False-secret handled per taxonomy |
| FP-FX-11 | Realistic secret leak fixture, no real keys | Still detects suspicious credential |
| FP-FX-12 | Password hashed via dedicated KDF | No raw hash password misuse alert |
| FP-FX-13 | Raw fast hash used for password storage | Still alerts weakness |
| FP-FX-14 | Object-level authz enforced in service | Does not alert missing policy solely for missing annotation |
| FP-FX-15 | Role-only access without object check | Detects or routes to other tests since SAST is limited |
| FP-FX-16 | Test-only code excluded per right scope | Does not pollute production scan; build pipeline still assessed separately |

### 22.3. Fixture Representativeness

Fixtures should reflect reality:
- Supported Java/Spring versions.
- Multiple modules/overloads/aliases.
- Known framework mechanisms.
- Dynamic configuration.
- Positive and negative code paths.
- Equivalent compiler/build options.
- Tool scan config and ruleset version.

A fixture can verify rule behavior, yet **does not prove the scanner finds every vulnerability** across millions of lines of code. Coverage conclusions must be scoped.

### 22.4. Independent Spot-Checks

When dismissing FPs at scale, draw random and risk-based samples of suppressed records for independent review. Do not pick only easy cases. Metrics should record **population, sampling method, FP reversal rate, and discovered findings**.

## 23. CI/CD: Reducing Noise While Protecting Releases

### 23.1. Why Do PR Gates Get Skewed?

A repository has a backlog of 500 findings. If PR pipelines always fail, developers might:
- Turn off SAST.
- Use uncontrolled baselines.
- Suppress the whole project.
- Lower severities themselves to pass the gate.
- Skip reviewing security findings.
- Hide scanner errors.

A mature gate must **distinguish technical findings, approved FPs, and known backlogs**, not turn process friction into lost visibility.

### 23.2. Gate Model

~~~mermaid
flowchart TD
    P["Pull request / commit"] --> B["Build + source identity"]
    B --> S["SAST runs with right rule/config"]
    S --> H{"Scanner healthy + full scope?"}
    H -->|"No"| U["Tool error / coverage gap"]
    H -->|"Yes"| N["Findings and fingerprints"]
    N --> T["Triage: TP / FP / unknown"]
    T --> G{"Security gate policy"}
    G -->|"Blocking TP / unknown risk"| F["Fix / review / exception"]
    G -->|"Approved FP, bounded scope"| A["Record disposition + regression"]
    G -->|"No blocking issue"| R["Release eligible"]
    A --> R
    F --> P
~~~

### 23.3. What Gates Must Distinguish

| Observation | Gate behavior |
|---|---|
| Critical TP in new code | Block or approved emergency exception per policy |
| Reviewed FP, matching fingerprint/scope | May pass without blocking, retaining rationale/audit |
| New untriaged finding with potential high impact | Investigate/escalate; never auto-FP |
| Existing valid approved risk exception | Manage separately, do not call FP |
| Scanner tool timeout/partial upload | Fail/Unknown per policy, do not Pass |
| Unapproved disabled rule/plugin | Configuration deviation |
| Finding ID changed due to upgrade | Fingerprint migration/re-review |
| Suppression lacking owner/justification/expiry | Governance failure |
| Library/framework upgrade invalidates old rationale | Reassess FP decision |
| Scan reports no findings while source/crawl coverage is missing | Unverified, do not conclude secure |

### 23.4. Baseline and New-Code Policy

A policy requiring **new issues must be triaged** while technical debt is managed in a separate backlog can work. However:
- New code must not make an existing vulnerability more reachable.
- The baseline needs owners, reasons, and plans.
- Suppression expiries/triggers must operate.
- Do not lump all old findings into FP.
- Risk assessment may require fixing high-risk backlog before release.

### 23.5. Illustrative Gate YAML

~~~yaml
static_analysis_triage_gate:
  policy_version: "sast-fp-example-2026"
  scope:
    repositories: ["learning-api", "report-worker"]
    branches: ["main", "release/*"]
  scan_health:
    required: true
    fail_on:
      - "analyzer_failure"
      - "rulepack_not_loaded"
      - "missing_source_scope"
      - "artifact_revision_mismatch"
  triage:
    allowed_dispositions:
      - "TRUE_POSITIVE"
      - "FALSE_POSITIVE"
      - "NOT_APPLICABLE"
      - "DUPLICATE"
      - "NEEDS_INVESTIGATION"
    false_positive_requires:
      - "rule_id_and_fingerprint"
      - "technical_rationale"
      - "evidence_reference"
      - "reviewer"
      - "scope"
      - "reassessment_trigger"
    mitigation_or_acceptance:
      separate_from_false_positive: true
  suppressions:
    allow_inline: "only-with-approved-rationale"
    broad_rule_disable: "requires-security-owner-review"
    unknown_or_expired: "block-or-review"
  quality:
    run_seeded_safe_and_unsafe_fixtures_on_rule_changes: true
    compare_rule_coverage_on_upgrades: true
  evidence:
    link_to_commit_and_scan_run: true
    record_tool_and_ruleset_version: true
~~~

This is an **illustrative configuration**, not syntax loadable directly into a CI platform. Implementation, access/approvals, and testing on the actual tool must be engineered.

### 23.6. A Misleading Success

If a SAST scan report drops from 1,000 findings to 5 after applying a broad exclusion, that is not evidence of improved code quality. Check **covered lines, modules, active rules, true-positive sentinel fixtures, and suppression deltas**.

## 24. Metrics: Measuring FP Honestly

### 24.1. Useful Measurements

| Metric | Operational definition | Note |
|---|---|---|
| **Reviewed FP proportion** | FP / (FP + TP) among clearly classified findings | Not equal to codebase-wide FPR |
| **Triage precision** | TP / (TP + FP) in labeled alerts | Cannot estimate recall without FN data |
| **Untriaged backlog** | Count of alerts without verdicts | Do not treat as FP |
| **Median/P95 triage time** | Time from finding to evidence-backed decision | Stratify by rule/severity |
| **FP recurrence rate** | FPs with same root cause reappearing after tool/code changes | Fingerprints may shift |
| **Suppression coverage** | % of rules/files/code scope excluded from scans | Also measure blind-spot risk |
| **Expired/unreviewed suppressions** | Overdue items or items missing reviewers | Do not merge with legitimate closures |
| **FP reversal rate** | FP decisions later flipped to TP | Requires independent QA and root cause |
| **Missed TP in seeded fixtures** | Real defects the scanner stopped detecting | Reflects fixture coverage only |
| **Rule precision by category** | TP/(TP+FP) for reviewed rules | Requires sample size and confidence |
| **New TP vs new FP** | Classification of findings on changed code | Tool upgrades can shift population |
| **Scan completeness** | Target modules/rules/languages covered | “No findings” when tool fails is meaningless |
| **Risk of open TP** | Unresolved TPs by asset impact | Count alone does not measure risk |
| **False-negative discovery** | Vulnerabilities found by tests/incidents that SAST missed | Usually lacks complete denominator |
| **Suppression review coverage** | Reviewed cases / total cases per period | Quality review differs from rubber-stamping |
| **Rule/model regression failures** | Fixtures broken after tuning/upgrades | Maintain detector tests |

### 24.2. Formulas Not to Confuse

Suppose **100 scanner alerts** were triaged: 40 TP, 60 FP. You can say:
- **Observed precision across 100 triaged alerts** = 40%.
- **Observed FP share across 100 triaged alerts** = 60%.

You cannot say:
- **Scanner false positive rate = 60%** per FPR definition, because TN is unknown.
- **Scanner recall = 100%**, because FN is unknown.
- **60% of code is false positive**, because the denominator is alerts, not code locations.

If only top-severity alerts were triaged, observed precision is **not representative** of all findings. State sampling and selection bias.

### 24.3. Rule-Level Metrics

A rule producing 300 alerts where 280 are reviewed as FP likely needs model tuning. Yet also check whether **the remaining 20 TPs are high-risk**. Disabling the rule globally to eliminate 280 FPs could trade away 20 real vulnerabilities and future bugs.

### 24.4. Metrics Driving Wrong Behavior

A KPI to “cut total findings by 90%” encourages suppressions. Replace with a combination:
- % critical TPs remediated and verified.
- Precision on labeled alerts with confidence/sampling.
- Ratio of suppressions with owner/evidence.
- Fixture recall/coverage on key rule sets.
- Time to triage high-risk new findings.
- Scan health/rule coverage.
- FP reversals and reopened findings.

## 25. Governance: Who Can Call a Finding an FP?

### 25.1. Separate Technical Review from Risk Decisions

In a sound process:
- Developers provide code/context and propose verdicts.
- AppSec/qualified reviewers evaluate semantics and evidence, especially for high risk.
- Rule/tool owners manage custom models, false-positive tuning, and scan QA.
- Product/asset owners provide business context.
- Platform owners verify runtime/build/deployment when needed.
- Risk owners decide **accepted residual risk**, without changing TP to FP.
- Auditors/assurance reviewers verify traceability and review independence per policy.

### 25.2. Reference RACI

R = Responsible; A = Accountable; C = Consulted; I = Informed.

| Activity | Developer/Tech Lead | AppSec/Assurance | Platform/CI | Product/Data Owner | Risk Owner |
|---|---|---|---|---|---|
| Provide code/data-flow evidence | A/R | C | I | C | I |
| Define triage policy/criteria | C | A/R | C | C | C |
| Review FP for high-risk rules | R | A/R | C | C | I |
| Build custom sanitizer/source/sink models | R | A/R | R support | I | I |
| SAST gate health, rule coverage | C | A policy | R operate | I | I |
| Suppression approval/expiry | R | A/R | C | I | I |
| Finding remediation and regression tests | A/R | C/R verify | C | C | I |
| Business impact/risk triage | C | R | C | A/R context | C |
| Accepted risk decision | C | C | C | C | A/R |
| Evidence and assurance reporting | R provide | A/R | R provide | C | I |
| Reopen after code/tool/config changes | R | A/R | R | C | I |

This table is **illustrative**. In small teams, individuals may wear multiple hats, yet compensating measures/peer review are needed for conflicts of interest based on risk.

### 25.3. Separate Self-Attestation from Independent Assessment

A PR author should not mark FP and self-approve broad suppression on a critical authz boundary if policy requires independent review. A qualified reviewer must inspect:
- Rule logic/data flow.
- Exact code and build config.
- Tests and fixture quality.
- Rationale, scope, and impacts.
- Suppression changes and FN risk.
- Reassessment triggers.

### 25.4. Developer Experience Does Not Oppose Security

A good FP triage program cuts wasted time by:
- Providing concise templates.
- Supplying rule-specific guidance.
- Accurately auto-grouping duplicates.
- Running analyzers incrementally on new code.
- Training on taint flows/secure APIs.
- Maintaining model libraries for Spring/JDBC/template engines.
- Maintaining feedback loops from developers to rule owners.
- Not forcing developers to fill 30 fields for a low-risk heuristic while keeping essential evidence.

## 26. Protecting Triage Evidence and Privacy

### 26.1. SAST Reports Can Contain Sensitive Information

A report can expose:
- Internal paths/project structure.
- Proprietary source snippets.
- Unpatched vulnerable code locations.
- Hardcoded secret strings.
- Private registry URLs.
- Cloud account/resource IDs.
- Personal data in test fixtures.
- Internal architecture/trust boundaries.

Do not post full unredacted SAST reports to public issue trackers or send them to vendors without approval.

### 26.2. Evidence Classification and Access Control

- Role-based access by project/risk.
- Secret redaction/token masking **before** sharing.
- Controlled exports/links with expiration where appropriate.
- Auditing of triage/suppression modifications.
- Retention aligned with audit/vulnerability response requirements.
- Legal/privacy review if PII is present.
- Immutable/controlled original evidence when chain of custody is required.
- Separating internal technical evidence from customer summaries.

### 26.3. Analysis Data Is Not Permanently Valid

A code snapshot can go stale. Reviewers need source revision, scan time, and build context; if the project changes, an FP rationale may no longer hold. **Evidence freshness** is part of assurance.

## 27. Claim–Argument–Evidence for False Positives

### 27.1. Properly Scoped Claim

> For SAST finding F (rule R) in method M of the Learning API at commit C, the SQL injection alert caused by the analyzer treating bind parameters as SQL text does not represent an actual data-flow weakness at the inspected call site. The SQL query text is statically defined, input values pass through the binding API with the right overload/version, and code/integration review confirms no raw SQL syntax construction on this path.

The claim covers **only the rule/path/build**, not “there is no SQL injection anywhere on the platform.”

### 27.2. Argument

1. Rule semantics, source/sink trace, and original finding exist.
2. Code revision and module under review are verified.
3. Analysis of source provenance and propagation exists.
4. Query syntax does not vary with untrusted input.
5. JDBC API/overload/version binds values properly.
6. Other paths/overloads are not blindly merged in.
7. Synthetic input tests and static review support semantics.
8. Suppression (if any) is limited strictly to the finding with an owner.
9. Scanner tuning still detects seeded TPs.
10. Changes to code/API/tool trigger re-review.

### 27.3. Evidence Chain

~~~mermaid
flowchart LR
    F["SAST finding + rule"] --> S["Source/sink and data-flow review"]
    S --> C["Code/config/API contract"]
    C --> T["Safe and unsafe test fixtures"]
    T --> D["Verdict FP/TP/Unknown + scope"]
    D --> R["Reviewer approval + rationale"]
    R --> U["Bounded suppression / rule tuning"]
    U --> M["Regression tests + monitor"]
    M --> E["Assurance report + reopen triggers"]
~~~

### 27.4. Design, Implementation, and Operating Effectiveness

| Layer | Question | Evidence |
|---|---|---|
| **Design** | Does triage policy define TP/FP, scope, confidence, reviewers, and safeguards? | Procedures, classification taxonomy, rule/model design |
| **Implementation** | Are findings triaged accurately and suppressions avoiding missed TPs? | Code/data-flow review, fixture tests, approvals, CI config |
| **Operating** | Does the process continue working across releases/tool upgrades? | Audit of overrides, FP reversals, scan health trends, reassessment records |

A valid FP conclusion for one release does not prove the suppression **remains valid** when helpers, frameworks, or rules change.

### 27.5. Evidence Gaps

If the scanner emits only a warning text without code flows or clear source revision, reading source/binary/config and testing models may be necessary. Meanwhile, the right conclusion is **Needs Investigation / Insufficient Evidence**, rather than forcing reviewers to guess FP/TP.

## 28. False-Positive Control Requirements Catalog

The codes **FP-REQ-001…FP-REQ-030** below are **illustrative internal lesson conventions**, not standard codes from OWASP, NIST, or any SAST tool. Each requirement needs scope/owner/acceptance criteria/evidence aligned with actual policy.

| ID | Verifiable requirement | Acceptance criteria |
|---|---|---|
| **FP-REQ-001** | Every SAST finding has rule and target identity | Rule ID/version, commit/module, file/sink, and scan run |
| **FP-REQ-002** | Scan health is checked before triage | Tool errors/partial runs do not produce fake verdicts |
| **FP-REQ-003** | TP/FP/Unknown classification has standard semantics | Documented taxonomy, not mixed with accepted risk |
| **FP-REQ-004** | FP decisions rely on technical rationale | Evidence-backed source–sink/guard/API semantics |
| **FP-REQ-005** | An FP decision has a specific scope | Call site, rule, version, configuration, and exclusions |
| **FP-REQ-006** | High-impact FPs have qualified reviewers | Review record/approval and accountable person |
| **FP-REQ-007** | FPs do not automatically apply to sibling paths | Scope/reuse only with equivalent evidence |
| **FP-REQ-008** | True yet mitigated weaknesses are not turned into FP | Taxonomy tests and sample triage audits |
| **FP-REQ-009** | Unclear findings are not auto-discarded | Needs investigation/owner/due date |
| **FP-REQ-010** | False-positive labels retain audit history | Who/when/rationale/old-new status and reviews |
| **FP-REQ-011** | Stable fingerprints or migration strategy | Line moves/rule upgrades do not lose triage |
| **FP-REQ-012** | Suppressions have narrow scope and rationale | Rule/call site/fingerprint/owner/evidence |
| **FP-REQ-013** | Suppressions have expiry or reassess triggers | Code/tool/framework/config changes monitored |
| **FP-REQ-014** | Broad rule disables require proper authority | Coverage delta, approval, and rollback plan |
| **FP-REQ-015** | Custom sanitizer/source/sink models are tested | Safe fixtures pass, unsafe fixtures still alert |
| **FP-REQ-016** | Scanner ruleset upgrades are verified | Before/after detection/coverage and suppression review |
| **FP-REQ-017** | Java/Spring frameworks have properly scoped models | JDBC, templates, DI, security filter sample checks |
| **FP-REQ-018** | Secret FPs do not mask real credentials | Synthetic fixtures, credential reviews, and secret policy |
| **FP-REQ-019** | Business authorization is not dismissed heuristically | Role/tenant/object relation tests per requirement |
| **FP-REQ-020** | FP triage does not replace privacy/access controls | Reports/redaction/permissions and safe evidence |
| **FP-REQ-021** | CI gates do not treat failed scanners as zero findings | Forced tool error → Unknown/Fail per policy |
| **FP-REQ-022** | Baselines do not swallow new TPs | Changed-code detector/sentinel tests and fingerprints |
| **FP-REQ-023** | FP metrics use accurate numerators/denominators | FP share ≠ FPR; sampling/limitations explicit |
| **FP-REQ-024** | FP reversal rate is tracked | FPs flipped to TPs receive root-cause analysis |
| **FP-REQ-025** | Duplicate findings are merged with justification | Do not merge differing sinks/weaknesses/owners |
| **FP-REQ-026** | High-risk findings are not silently bypassed | Reviewer/gate overrides have audit/approval |
| **FP-REQ-027** | FP decisions can be reopened | Tool/code/API/attack exposure change triggers |
| **FP-REQ-028** | Evidence supports repeatable assessments | Reproduction, config, source revision, reviewer |
| **FP-REQ-029** | Scan rule coverage is monitored | Disabled rules/exclusions/modules detected |
| **FP-REQ-030** | Assurance reports state conclusion limitations | Claim–Argument–Evidence, uncertainties, residual gaps |

### 28.1. A Detailed Requirement: FP-REQ-004

**Risk:** SAST finding wrongly dismissed leaves a real vulnerability unaddressed.

**Statement:** Every finding classified FALSE_POSITIVE within high-impact SAST rules must have a technical explanation directly refuting the exact weakness described by the rule, bound to source revision, rule ID, call site, data-flow/sink conditions, and code/API behavior. An authorized reviewer must approve; conclusions must record assumptions and reassessment triggers.

**Expected tests:**
1. A safe JDBC binding case is accepted as FP with evidence.
2. A raw SQL concatenation case cannot receive an FP verdict simply because a test failed to reproduce.
3. A WAF mitigation case remains classified TP/Mitigated if the weakness persists.
4. A tool timeout case cannot be classified FP.
5. When code switches to raw SQL, the old review is invalidated and the finding reopens.

**Evidence:** triage record, code/trace, tests, reviewer identity, suppression diff, and regression run.

### 28.2. A Detailed Requirement: FP-REQ-015

**Risk:** custom rule tuning reduces FPs yet accidentally drops TPs.

**Statement:** Before releasing a model/rule change across multiple repositories, the pipeline must run a fixture suite containing relevant safe and unsafe examples; changes must not be accepted if they drop detection of any high-impact reference unsafe fixture without risk/policy review.

**Acceptance tests:** seeded safe/unsafe/mixed SQL cases; HTML contexts; path traversal; secret detection; framework overloads; analyzer failures reported separately. **Never use “fewer findings” as a test oracle.**

### 28.3. A Detailed Requirement: FP-REQ-023

**Risk:** dashboards report false-positive rate as FP/alerts, misleading leadership about scanner quality.

**Statement:** Every FP metric must state its definition, numerator, denominator, period, rule set, sample selection, count of untriaged cases, and confidence/limits. Do not display system-wide FPR or recall without a labeled population containing corresponding TN/FN.

**Acceptance:** take a hypothetical dataset with known TP/FP/TN/FN and test formulas; take operational labeled alerts lacking TN/FN and verify the system reports precision/FP share without fabricating FPR.

## 29. Test Matrix: Verifying the FP Handling Process

Codes **FP-T01…FP-T40** are illustrative test cases to select by risk, tool, and policy. A test of “correct FP” must establish **ground truth in the fixture** rather than relying on the scanner's own verdict.

| Test ID | Scenario | Expected |
|---|---|---|
| **FP-T01** | JDBC bind values flagged as SQLi by tool | FP with rationale, call-site scope |
| **FP-T02** | Raw SQL request concatenation | TP, do not suppress |
| **FP-T03** | Bound WHERE + raw ORDER BY | TP for dynamic syntax path |
| **FP-T04** | Spring auto-escaped HTML text | FP if context/config verified |
| **FP-T05** | Raw template HTML/innerHTML | TP not hidden by model tuning |
| **FP-T06** | Safe partner ID mapping | FP if URLs/redirects/egress verified |
| **FP-T07** | Arbitrary user-supplied URL | SSRF concern not auto-FP |
| **FP-T08** | Opaque file ID with authorized mapping | No out-of-scope traversal warning |
| **FP-T09** | Raw path with symlink/race case | Not dismissed solely via normalize() |
| **FP-T10** | Synthetic test secret with documented no authority | FP/not applicable per semantics |
| **FP-T11** | Realistic credential fixture with assumed authority | TP, do not suppress |
| **FP-T12** | Password stored with raw fast hash | TP password storage weakness |
| **FP-T13** | SHA-256 digest for artifact integrity | Does not falsely flag weak password hashing |
| **FP-T14** | Role-only check and cross-tenant data | Not FP just because role is authenticated |
| **FP-T15** | Proper service-level object authorization | Annotation heuristic rule requires evidence review |
| **FP-T16** | WAF protecting vulnerable backend | TP/Mitigated, not FP |
| **FP-T17** | Code solely in undeployed test harness | Not applicable per production scope with proof |
| **FP-T18** | Project tool scan misses a module | Coverage gap/Unknown |
| **FP-T19** | Tool timeout, reports 0 alerts | Scanner error, not Pass |
| **FP-T20** | Security rule disabled without approval | Gate/monitor flags deviation |
| **FP-T21** | Finding line shifts while semantics stay same | Fingerprint retains/merges triage properly |
| **FP-T22** | Tool changes ruleId | Migration/review, not auto-close |
| **FP-T23** | Two different sinks on same line | Do not merge into one wrong FP |
| **FP-T24** | Broad suppression on src/main/java | Rejected/requires reviewer & coverage delta |
| **FP-T25** | Inline suppression lacking rationale | Policy gate fails or requires review |
| **FP-T26** | Suppression expires | Reassess/alert |
| **FP-T27** | JDBC wrapper implementation changes | FP decision re-reviewed |
| **FP-T28** | Spring framework upgrade | Re-run safe/unsafe fixtures and models |
| **FP-T29** | Custom sanitizer model hides unsafe overload | TP fixture missed → model change rejected |
| **FP-T30** | False-positive status altered without approval | Audit/governance failure |
| **FP-T31** | Developer uses “no exploit reproduced” as sole rationale | Needs investigation, not auto-FP |
| **FP-T32** | SCA fork/backport ambiguity | Matching/rationale/review, not silent FP |
| **FP-T33** | IaC explicit policy rule, cloud effective exposure blocked | Separate policy TP from exposure mitigation |
| **FP-T34** | SAST report contains synthetic secret canary | Redact/report access per policy |
| **FP-T35** | Scanner fix drops alerts 90% while rule coverage drops | Gate detects regression |
| **FP-T36** | High-impact FP approved by actor lacking authority | Approval invalid, escalate |
| **FP-T37** | FP reclassified to TP after incident | Reopen, root cause, impact review |
| **FP-T38** | Operational labeled alerts lack TN/FN | Do not calculate fake FPR/recall |
| **FP-T39** | Labeled benchmark 70TP/20FP/10FN/100TN | Precision/recall/FPR match formulas |
| **FP-T40** | New runtime code path misuses formerly safe wrapper | Change trigger/retest and new finding |

### 29.1. Detector Tests Differ from Application Security Tests

If a tool stops reporting an FP on a prepared query, that is a **detector quality improvement**. It does not prove the application has no SQL injection elsewhere. If a cross-tenant deny test passes, that is **authorization behavior evidence**, not proof that SAST rules detect every BOLA.

Separate:
- Rule/model QA.
- Code security verification.
- CI pipeline/scan health.
- Triage governance.
- Assurance evidence review.

### 29.2. Regression Matrix Across Tool Upgrades

| Situation | Check before/after |
|---|---|
| Analyzer upgrade | FP patterns, TP fixtures, rule coverage, runtime |
| Spring/JDBC upgrade | Wrapper APIs, security filters, template encoding |
| Custom model change | Safe/unsafe overload tests |
| Code refactor | Fingerprint/taint flow/rationale validity |
| Scanner config change | Excluded rules, scanned files/modules |
| Vulnerability mapping update | Advisory identity and FP/TP re-review |
| Adding new endpoint | New source–sink paths, authz contexts |

## 30. End-to-End Case Study: Java Learning Platform Facing Mass FPs

### 30.1. Context

An online learning platform uses:
- Java/Spring API handling learners, classes, submissions, and grades.
- Report worker exporting grade reports.
- PostgreSQL via JDBC/JPA.
- Template engine for web pages and emails.
- S3-compatible object storage with private objects.
- Service using an HTTP client to import partner documents.
- Maven/Gradle builds, CI pipeline with SAST/SCA.
- Multi-tenant security model.
- Logging/monitoring and security assurance program.

A SAST release scan reports:
- 120 SQLi alerts on a custom query wrapper.
- 45 XSS alerts on template views.
- 20 SSRF alerts on partner URL fetches.
- 15 secrets alerts in test fixtures.
- 10 authorization warnings on controllers lacking annotations.
- 5 high-confidence SQLi alerts on dynamic sort/filter endpoints.

Total **215 alerts** in this example—not yet 215 vulnerabilities.

### 30.2. Risks If Targeting Only “Zero Findings”

The team might:
1. Turn off the SQL injection rule repo-wide to drop 125 alerts.
2. Exclude the templates directory.
3. Mark all URL fetches safe because “partners are trusted.”
4. Ignore test files without checking for real secrets.
5. Treat missing annotations as false positives assuming the framework auto-secures.
6. Accept a green dashboard after scanning without testing.

Consequence: five dynamic-sort SQLi flaws could be masked, and unreviewed XSS/SSRF paths remain.

### 30.3. Grouped Triage Plan

| Group | Evidence needed | Planned action |
|---|---|---|
| 120 JDBC wrapper alerts | Signature, overload, constant SQL, bound values, safe/unsafe fixture tests | Custom model for safe overload; retain detection for raw syntax |
| 45 template alerts | Template expressions, escaping context, stored views, frontend sinks | Mark FP per proven context; fix raw HTML |
| 20 partner URL alerts | Source, partner config trust, redirects, DNS/IP/egress policy | FP/not applicable strictly in scope; fix unrestricted fetch paths |
| 15 secret alerts | Test-only vs real, authority/rotation/history, packaging | Dismiss fake fixtures with proof; handle real secrets |
| 10 authz warnings | Effective Spring filters, service policy, relationship tests | FP if real business authz exists; otherwise TP |
| 5 dynamic SQL alerts | Query syntax, raw sort, DB permissions, integration tests | TP and remediation |

### 30.4. Analyzing the JDBC Wrapper Group

The SAST engine flags every call to the safe query wrapper as SQL injection because it does not understand method overloads. Sample triage:
- Select multiple representative code paths.
- Prove input does not enter the SQL string in overload A.
- Prove overload B with a raw SQL fragment still alerts.
- Write a custom model constrained by method signature.
- Run seeded TP/FP fixtures.
- Review model diff with AppSec.
- Roll out rule model broadly after tests pass.
- Monitor FP reversals and missed detections on new PRs.

**Do not call all 120 alerts FP based on one call site.** Group by actual signatures and data flows; differing alerts must be inspected separately.

### 30.5. Analyzing the Five Dynamic Sort Endpoints

Examples:
- Class search endpoint binds keyword yet concatenates sortBy.
- Report worker concatenates order clause.
- Admin dashboard takes filter name and passes it straight into a SQL fragment.

These findings are **true positives** if attacker-controlled input affects SQL syntax. Apply explicit mapping/allowlists, parameterized values, and tests—do not disable the rule because most prior alerts were false.

### 30.6. Inspecting XSS Across Multiple Contexts

One template view using escaped text may be FP, while an admin view builds an HTML attribute from the same displayName via raw interpolation. Reviewers must split:
- Safe HTML text with evidence → FP.
- Dangerous attribute/raw HTML → TP.
- HTML email template using a different renderer → unassessed until reviewed.

### 30.7. Inspecting SSRF Across Trust Boundaries

Partner import has predefined endpoints. If users only select partner IDs and the HTTP client cannot reach outside approved egress, some alerts may be FP regarding arbitrary URL control. Yet if admins can add new URLs or the client follows redirects without revalidation, risk may still exist. **Config trust and runtime controls must be verified**, not just source read.

### 30.8. Inspecting Authorization Warnings

A Spring controller lacks method annotations, while the service enforces class-relationship policy. To determine FP, test:
- Teacher A reads only assigned classes.
- Out-of-scope Teacher B is denied.
- Learners cannot escalate privileges via requests.
- Direct APIs, GraphQL, workers/exports do not bypass.
- Cache/DB/storage do not leak data.
- Positive tests for legitimate access.
- Relevant security filters/profiles deployed.

If tests lack tenant/resource relationships, the interim verdict is Needs Investigation.

### 30.9. Governance Risks and Conclusion

After hypothetical triage:
- 150 alerts proven FP with evidence.
- 20 TPs fixed and verified on affected paths.
- 10 TPs remain open with owners.
- 25 alerts need further investigation.
- 10 duplicates linked to root findings.

The example figures sum to **215**, yet are **not** test results from a real system. Do not use 150 FPs to claim 150 code paths are safe against all threats. Moreover, in real reports, **duplicates** should be tracked as a distinct record status to avoid mixing with the vulnerability population and double-counting risk.

### 30.10. Assurance Conclusion for the Case Study

> Among SAST findings of release R reviewed under rule set S, alerts marked FP have rationales tied to call sites, framework/API semantics, and test evidence. Custom rule models were tested with safe and unsafe fixtures to limit false negatives. Remaining true positives are tracked separately with owners, fixes/retests, and residual risk decisions. Findings lacking sufficient evidence are not counted as Fixed/False Positive, and no coverage is claimed for out-of-scope modules, tool paths, or runtime configurations.

**This is a sample conclusion**, not certification that a real platform passed.

## 31. When an FP Decision Is Reversed

### 31.1. FP Reversal Is a Signal to Investigate

An FP recorded last month can become TP when:
- A wrapper is refactored and starts concatenating raw SQL.
- A framework changes default escaping.
- An internal route becomes public through a new gateway.
- A feature flag enables a previously unreachable path.
- Code from a test fixture is copied into production.
- A dynamic plugin loads a different version.
- A tool adds call-graph support and detects a previously missed path.
- An incident/independent test proves a real weakness.
- The original reviewer misunderstood an API overload.

### 31.2. Handling Process

1. Reopen the finding or create a linked risk finding per tracker semantics.
2. Assess **when the assumption stopped holding**.
3. Identify affected code/builds/deployments.
4. Halt or narrow the invalid suppression.
5. Test true-positive detection and root cause.
6. Contain/mitigate if risk is severe.
7. Remediate, verify, and inspect sibling paths.
8. Review other FP decisions sharing similar rationales.
9. Update rules/models/triage policy.
10. Report FP reversal rate alongside limitations; never hide historical records.

### 31.3. Do Not Penalize Re-Discovery

A mature program encourages **correcting misclassifications**. If KPIs or blame make reviewers afraid to flip an FP to TP, the system keeps risk hidden. Measure quality by evidence, remediation speed, and lessons learned—not simply the percentage of “FP decisions that never changed.”

## 32. Continuous False-Positive Assurance

### 32.1. Reassessment Triggers

- Java/Spring/JDBC/template/security library updates.
- Wrapper/sanitizer/validator modifications.
- Changes to security annotations, filters, route configs.
- Adding APIs, GraphQL resolvers, queue consumers, admin paths.
- Data moving from trusted to untrusted sources.
- Input fields used in new sinks.
- Changes to tenant/role/resource policies.
- Custom rule/SAST analyzer/ruleset upgrades.
- Changes to baseline/suppression files.
- Changes to build profiles/targets/packaging.
- Deployment exposure/network/VEX context changes.
- SCA/advisory mapping updates.
- Security findings, incidents, or independent tests proving a bug.
- CI scan failures/coverage reductions.

### 32.2. Lifecycle Integration

| Phase | Activity | Evidence |
|---|---|---|
| Discovery | Identify codebases, trust boundaries, SAST tool assumptions | Inventory, policy |
| Architecture | Design data-flow/security patterns and threat models | Decisions, secure requirements |
| Implementation | Use safe APIs, tests, and code review | Source, unit/integration |
| PR | SAST + triage new findings | Scan run, verdict, rationale |
| Model change | Run safe/unsafe reference fixtures | Rule QA report |
| Release | Verify scan coverage and suppression policy | CI gate evidence |
| Operations | Monitor FP reversals, missed TPs, scanner health | Metrics, incidents |
| Incident | Revisit affected FPs/suppressions | Impact/review records |
| Periodic assessment | Sample triage, review expiries/coverage | Assurance report |
| Retirement | Archive evidence and remove stale scan targets | Lifecycle record |

### 32.3. Continuous Assurance Does Not Mean Re-Marking FPs Daily

A well-evidenced FP decision can be reused within its proper scope; however, **code/model/config changes** must trigger review. Avoid pointless manual repetition using fingerprints, ownership, and automation, while avoiding “approve forever.”

## 33. Common Mistakes

**“If the scanner reports it, there is definitely a vulnerability.”** SAST has heuristic/model limitations; verify first.

**“Developer says it's unexploitable, so it's FP.”** Failure to reproduce does not prove false positive; inspect source–sink and preconditions.

**“Low risk equals FP.”** Risk priority differs from technical validity.

**“WAF blocks the request, so the code has no bug.”** The weakness may remain, merely mitigated.

**“Internal endpoints have no vulnerabilities.”** Network boundaries can change, and insider/service compromise still matters.

**“All framework annotations guarantee authorization.”** Business-level object/tenant policies still need verification.

**“Controller lacks annotation means missing authorization.”** Enforcement may live in services/filters; inspect actual paths.

**“Having PreparedStatement means all SQLi alerts are FP.”** Dynamic identifiers, raw fragments, and other call sites can still be TPs.

**“Naming it safeSanitize() is enough.”** Must verify context-correct sanitization and implementation.

**“HTML escaping protects all output contexts.”** HTML text, attributes, JS, CSS, and URLs need distinct handling.

**“Path.normalize() stops symlinks and TOCTOU.”** Not automatically; requires safe open primitives/permissions and tests.

**“All test fixture secrets are fake.”** Test files can contain real credentials; verify authority and history.

**“SHA-256 is always weak.”** Artifact integrity digests differ from password storage.

**“CPE matches are always accurate.”** Package forks/backports/platforms create ambiguous mappings.

**“Many FPs mean turn off the rule.”** Can hide TPs; tune specific models and test unsafe fixtures instead.

**“Suppression annotation means the finding was assessed.”** Suppressions may lack owners/rationales and must be audited.

**“Once triaged FP, never needs re-review.”** Framework/code/tool/risk changes can stale the verdict.

**“SARIF result ID is immutable across refactors.”** Requires stable fingerprints, migration, and review.

**“Line moved means the issue was fixed.”** Rule/line movement does not represent security state.

**“False-positive rate = FP / all alerts.”** That is usually FP share/FDR; FPR requires TN.

**“Zero scanner findings means 100% recall.”** Lacks FN ground truth; scan could be incomplete.

**“High precision means nothing is missed.”** Precision and recall measure different aspects.

**“All findings reviewed equals sufficient assurance.”** Tool coverage, false negatives, runtime, and control effectiveness still matter.

**“Zero findings after excluding all source is success.”** Loss of coverage can break the security gate.

**“Scan timeout still counts as Pass.”** Tool error = Insufficient Evidence.

**“High scanner severity is always right.”** Severity is not proof of technical truth.

**“FP suppression can replace technical remediation.”** For TPs, use fix/mitigate/risk decision; never FP.

**“Tool supports custom models, so models don't need testing.”** Flawed models can hide TPs.

**“Signed report means FP classifications are right.”** Report integrity does not validate rationales.

**“An FP on SQLi proves the endpoint is completely secure.”** BOLA, XSS, privacy, and availability risks may remain.

## 34. Practical Exercises

### Exercise A — Distinguishing TP/FP/FN/TN

Given 200 fixture cases with ground truth: TP=70, FP=20, FN=10, TN=100. Calculate precision, recall, specificity, FPR, FDR, and F1; explain what the denominators mean. Then explain why these metrics cannot be derived from a production scan's alert list lacking ground truth.

### Exercise B — PreparedStatement with Remaining ORDER BY

A Java endpoint binds classId yet concatenates sortBy from the request into SQL text. Identify each data flow, sink location, TP/FP per rule, remediation, and regression tests. Write a rationale explaining why the whole method must not be suppressed.

### Exercise C — Custom Wrapper Misunderstood by Tool

A wrapper has two overloads: overload A binds values, overload B concatenates raw SQL fragments. SAST flags both. Design a custom sanitizer model **only for overload A** and at least four safe/unsafe fixtures proving TPs are not lost.

### Exercise D — XSS Across Three Output Contexts

A displayName renders in HTML text, an attribute, and inline JavaScript. A reviewer wants to mark all alerts FP due to template engine auto-escaping. Analyze each context, required evidence, test cases, and appropriate verdicts.

### Exercise E — SSRF and Trusted Partner Config

Users select a partner ID, the server retrieves a URL from config, and the HTTP client follows redirects. Identify trust boundaries, which actors edit config, required egress/redirect/DNS policies, and why FP should not be assumed solely because users do not enter URLs directly.

### Exercise F — Path Traversal

Code uses `Path.resolve(...).normalize().startsWith(base)` before `Files.readAllBytes`. List symlink/TOCTOU/race issues, opaque ID alternatives, authorization, and tests. Classify warnings as FP/TP/Unknown under varying assumptions.

### Exercise G — Secret Fixture

A test file contains “example-password” and a realistic-looking token. Define the evidence needed to call the dummy string FP, how to handle the potentially valid token, history/CI artifact scope, and how to avoid pasting secrets into tickets.

### Exercise H — Broken Authorization

SAST reports a controller missing annotations; the service has custom policy, yet tests mock the policy to always return false. Propose true integration/role/tenant/object tests, filter reviews, bypass routes, and independent evidence evaluation.

### Exercise I — Rule Tuning Loses TPs

After a custom model update, SQLi alerts drop 90%. A seeded raw SQL fixture also stops alerting. Handle the gate failure, model rollback, root cause, and risk across releases scanned with the faulty model.

### Exercise J — Overly Broad Suppression

A developer adds an exclusion on all of `src/main/java` to dodge 200 alerts. Write a review comment stating impact, triage requirements, allowed scope, approval, expiry, fixture regressions, and metrics monitoring.

### Exercise K — Fingerprint After Refactor

An FP finding on line 100 moves to line 220 during refactoring while its method signature changes. Design a finding-mapping workflow, conditions for reusing rationale, change triggers, and how to avoid false closes/reopens.

### Exercise L — Computing Metrics from Operational Alerts

A team has 300 alerts, 120 triaged (40 TP, 80 FP) and 180 untriaged. Compute precision and FP share **only for the triaged subset**, identify potential selection bias, and explain why codebase-wide FPR/recall cannot be computed.

### Exercise M — Risk Accepted or FP?

An internal-only admin endpoint has unsafe deserialization yet is blocked from the Internet by a network ACL. The risk owner wants “FP because not public.” Write the technical verdict, risk decision, compensating control tests, residual risk, and reassessment triggers.

### Exercise N — IaC Configuration

An IaC scanner flags a public bucket because the template omits public access block; cloud org policy blocks anonymous access. Distinguish rules on **declared control compliance** from rules on **effective exposure**; decide when FP/TP/Mitigated/Not applicable applies.

### Exercise O — Evidence Record and Claim–Argument–Evidence

Create a triage YAML for a JDBC FP covering code/commit/tool/rule, data flow, binding API semantics, synthetic test, reviewer, scope/exclusions, and triggers. Then write a claim **that does not assert the whole system is safe**.

### Exercise P — FP Reversal and Incident

Six months later, a once-safe custom wrapper is refactored to concatenate raw SQL. Scans still stay silent because the old model tagged it “sanitizer.” Propose incident triage, affected release scoping, rollback/fix, rule re-enabling, fixture tests, auditing FPs with the same rationale, and metrics to disclose.

### Exercise Q — Building a 90-Day Program

Design false-positive management for a Java team:
1. Standardize taxonomy/required rationales.
2. Inventory SAST rules/framework models and owners.
3. Prioritize high-noise/high-risk rules.
4. Build safe/unsafe fixtures for JDBC, XSS, SSRF, and secrets.
5. Implement bounded suppressions, approvals, expiry.
6. Link triage records to fingerprints/commits.
7. Verify scan health/coverage and CI gates.
8. Train reviewers on authorization/taint analysis.
9. Measure precision, FP share, untriaged backlog, and reversals.
10. Document conclusions in assurance reports with scope/limitations.

### Exercise R — Comprehensive Assessment

A platform has:
- 600 SAST alerts; 200 marked FP due to a custom JDBC wrapper.
- 70 alerts suppressed via project-level rule disable.
- 30 raw SQL fixtures no longer flagged after a model upgrade.
- 100 untriaged alerts.
- SCA reports 0 CVEs, yet the advisory feed is stale/broken.
- An API recently exposed an internal endpoint previously deemed unreachable.
- FP rationales lack build/commit linkage.
- CI dashboard reports 98% alerts “resolved.”

Tasks:
1. Categorize technical findings, FP evidence, suppression risks, scanner failures, and scope changes.
2. Identify figures that cannot be concluded from current data.
3. Design immediate containment and prioritized verification.
4. Write an owner/action/due-date matrix by risk.
5. Define 10 test cases to restore rule detection quality.
6. Build a dashboard separating TP/FP/Unknown/Accepted Risk/Tool Error.
7. Write a bounded claim and recovery plan for continuous assurance.

## 35. Triage and False-Positive Assurance Checklist

Checklists assist reviews; **they do not by themselves prove no vulnerabilities remain**.

- [ ] Scanner has clear scope/ruleset/tool version and scan run identity.
- [ ] Scan completed/healthy, not timeout/skip/partial reporting 0 findings.
- [ ] Finding ID, rule ID, source revision, module, and code location are recorded.
- [ ] Rule semantics/weakness are clearly read before deciding.
- [ ] Taint source and attacker control over data are evaluated.
- [ ] Propagation, guards, validators/sanitizers, and sink are verified.
- [ ] Sanitizers are verified for the exact output/interpreter context.
- [ ] Framework/library wrappers, overloads, and versions have supporting evidence.
- [ ] Build inclusion and runtime scope are identified where needed.
- [ ] Authorization/object/tenant relationships are not overlooked.
- [ ] Severity, failed exploit reproduction, or WAF are not used alone to declare FP.
- [ ] FP is distinguished from TP, mitigation, accepted risk, not applicable, and duplicate.
- [ ] Needs Investigation/Evidence Gap items have owners and next actions.
- [ ] FP rationale specifies technical reason, scope, tests, and limitations.
- [ ] Suppressions are narrowly scoped to rule/call site/fingerprint, not entire folders/rules.
- [ ] Suppressions have approval, owner, and expiry/review triggers per policy.
- [ ] Rule/model tuning has safe and unsafe seeded fixture tests.
- [ ] Scanner still detects representative unsafe cases after tuning.
- [ ] Analyzer/ruleset/framework upgrades trigger reassessment.
- [ ] Code refactors/finding line shifts are managed via fingerprints/migration.
- [ ] CI/CD gates do not treat scanner health failures as zero findings.
- [ ] SAST baselines do not drop new TPs or re-exposed old risks.
- [ ] Reports/triage records are protected from unauthorized edits/deletions.
- [ ] Raw secrets/PII are not attached to evidence.
- [ ] Developer and reviewer independence matches criticality.
- [ ] FP share/precision use proper denominators; FPR/recall are not fabricated without TN/FN.
- [ ] Metrics state population/period/selection bias and untriaged findings.
- [ ] FP reversals are tracked and root-cause investigated.
- [ ] Claims specify source/build/rule/version/scope and supporting evidence.
- [ ] Separate findings/risk controls exist for distinct issues on the same endpoint.
- [ ] Risk acceptance does not convert technical TPs into FPs.
- [ ] Continuous monitoring and reopen triggers exist after changes/incidents.
- [ ] Executive reports clearly state remaining unhandled risks/gaps.

## 36. Key Takeaways

1. **A false positive is an incorrect static analysis alert for the evaluated weakness/target/conditions**, not a label for any inconvenient finding.
2. **True positive, false positive, false negative, and true negative** are the four detection states against ground truth in a population; operational alerts usually lack sufficient data to compute system-wide recall/FPR.
3. **Precision = TP/(TP+FP)** and **FPR = FP/(FP+TN)** are distinct metrics; calling FP/alerts “FPR” uses the wrong denominator.
4. SAST must understand **source → data flow → sanitizers/validators → sink** and framework semantics; missing models cause FPs, while bad tuning causes FNs.
5. **An FP on SQL injection does not prove an endpoint lacks BOLA, XSS, or privacy risks**; conclusions must bind to exact rules and call sites.
6. **Failure to reproduce an exploit, a blocking WAF, low risk, or an internal endpoint** do not by themselves prove FP; the finding may be a mitigated or risk-accepted TP.
7. Java/Spring wrappers, prepared queries, template auto-escaping, safe file IDs, and secret fixtures require **context, API/version, and runtime-path evaluation**.
8. **Suppression is only a filtering mechanism**, not a technical verdict; it should be narrow, owned, justified, approved, and tied to review triggers.
9. **Optimizing SAST is not just cutting alert counts**, but preserving detection of true-positive fixtures, scan health, and coverage.
10. **Finding fingerprints and versioned evidence** prevent losing triage history across refactors and analyzer upgrades.
11. **Claim–Argument–Evidence** must clearly state data, arguments, code/config/tests, limits, timestamps, and reviewers.
12. **Triage verdicts differ from risk decisions**: FP, TP, Not applicable, Mitigated, Risk Accepted, and Insufficient Evidence must not be conflated.
13. **Scanner failures or coverage gaps are not zero vulnerabilities**; report Unknown/Unhealthy until valid results exist.
14. **Continuous false-positive assurance** is the loop *finding → technical triage → evidence/review → bounded suppression/model tuning → rule QA → monitoring → reassessment*, sustaining risk detection across development and operations.
