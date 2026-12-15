# Reviewing Scan Results in Static Analysis and Security Assurance

## 1. Why Must Scan Results Be Reviewed?

A Java/Spring service of the Invoice SaaS platform undergoes static analysis in CI/CD. The dashboard shows 167 findings: 12 Critical, 25 High, 60 Medium, and 70 Low. The engineering team wants to fix all Critical items before release, yet opening the findings reveals some belong to unpackaged test code, some duplicate the same data flow, some pose real hazards on production APIs, and alerts tagged Low sit inside a multi-tenant data export feature.

Making decisions solely from raw counts or severity labels can cause an organization to **waste effort on inapplicable alerts** while **missing flaws affecting sensitive data**. A green pipeline can also mislead if the scanner skipped a new directory, missed a branch, used a disabled ruleset, or silently ignored scan step failures.

**Reviewing scan results** is the structured evaluation of both findings and the quality of the scan itself to decide:

1. **What did the tool inspect?** Scope, versions, source code, configuration, ruleset, result ingestion, and tool execution state.
2. **What does the finding describe?** Code location, data flow, taint source, sink, controls, or related security invariant.
3. **Is the finding valid and applicable?** True positive, false positive, needs investigation, not applicable, or duplicate, with rationale and evidence.
4. **What is the real risk?** Attacker prerequisites, accessibility, business impact, existing controls, and uncertainty.
5. **Who handles, verifies, and decides?** Owner, remediation, review, tests, residual risk, exceptions, and deadlines.
6. **Which assurance claim may the results support?** Bounded strictly by commit, artifact, rule coverage, environment, and period.

In **SECURITY_SECURITY_ASSURANCE**, a scan report is not merely a bug list. It is a **trust-bounded input that must be evaluated** to build evidence that a system meets security objectives via risk analysis, controls, testing, auditing, and continuous remediation.

> A scanner detection is a **grounded hypothesis about a flaw or risky pattern**, not automatic proof of an exploit; and zero findings does not automatically prove code is secure.

## 2. Distinguishing Types of Static Scans

In many systems, pipelines group multiple tools under “static analysis” despite differing methods and inferential power.

| Analysis type | Target | Typical output | Does not automatically prove |
| --- | --- | --- | --- |
| **SAST** (Static Application Security Testing) | Source/bytecode, control/data flow, API usage. | SQL injection, XSS, command injection, hardcoded secrets, unsafe APIs, authorization patterns. | All runtime vulnerabilities or verified exploitability. |
| **SCA** (Software Composition Analysis) | Manifests, dependency resolution, SBOMs/artifacts. | Vulnerable dependencies, license/composition facts. | Whether vulnerable paths are reachable at runtime. |
| **Secrets scanning** | Source, commit history, configs, and in-scope artifacts. | Candidate credentials, tokens, keys. | Whether secrets remain active, privileged, or abused. |
| **IaC/static configuration** | Terraform, Kubernetes manifests, cloud policies. | Public exposure, broad IAM, missing encryption, insecure defaults. | Whether effective cloud runtime matches declared source. |
| **Container/image scan** | Image layers, OS packages, language components, metadata. | Package vulnerabilities, malware indicators per tool. | Whether that image is running or patched on all nodes. |
| **Code quality linter** | Syntax/style/maintainability. | Dead code, style, unsafe constructs if rules exist. | Coverage of security assurance requirements. |
| **Custom policy-as-code** | Repository/configuration conventions. | Violations of organizational baselines. | That the baseline is complete and unbypassable. |

**This lesson focuses on reviewing findings from static application analysis (SAST)**, while illustrating links to SCA, secrets, and IaC when an issue spans multiple layers. A product name or dashboard color never substitutes for stating **scanner type, ruleset, coverage, and evidence**.

## 3. Review Objectives: Accurate, Complete, Prioritized, and Verifiable

A sound review produces these outputs:

- **Scan quality assessment:** confirms the scanner completed cleanly on the exact source/branch/commit/artifact with the right ruleset.
- **Standardized finding register:** identifiers, rule, location, flow, severity, confidence, and source metadata.
- **Triage decision:** true positive, false positive, duplicate, not applicable, needs investigation, or risk accepted, with rationale.
- **Risk and business mapping:** affected asset, endpoint/action, data classification, tenant/identity context, exploit prerequisites.
- **Ownership:** code-fixing team, platform/infra if applicable, business/risk owner, and independent reviewer when required.
- **Fix plan:** source changes, controls, dependencies, tests, rollout, and exceptions/compensating controls.
- **Retest evidence:** rescan of exact commit/artifact, regression/negative tests, and runtime validation where suitable.
- **Assurance report:** scope, unresolved findings, known unknowns, evidence quality, and bounded conclusions.

### Reviewing Is Not Clearing Alerts for a Pretty Dashboard

Marking a finding False Positive requires **technical argument and evidence**, not reluctance to fix. A “Won't Fix” status may reflect **risk acceptance/exception**, yet is not proof a control PASSED. A finding disappearing from a new scan may mean a rule was disabled or a file excluded, not necessarily that code became safe.

## 4. Lifecycle from Scan to Assurance Decision

~~~mermaid
flowchart TD
    A["Source / commit / artifact + scanner configuration"] --> B["Static scan execution"]
    B --> C{"Scan successful and scope complete?"}
    C -- "No / unknown" --> D["Scan quality finding and rerun / repair"]
    D --> B
    C -- "Yes" --> E["Normalize, fingerprint and correlate findings"]
    E --> F["Review source-to-sink flow and security context"]
    F --> G{"Disposition"}
    G -- "Confirmed / actionable" --> H["Risk, priority, owner and remediation"]
    G -- "False positive / duplicate / N-A" --> I["Evidence-backed rationale and approval"]
    G -- "Uncertain" --> J["Investigation / targeted tests / owner"]
    J --> F
    H --> K["Fix and build approved artifact"]
    K --> L["Rescan + security negative tests"]
    L --> M{"Effective result verified?"}
    M -- "No" --> H
    M -- "Yes" --> N["Time-scoped closure and assurance record"]
    I --> N
    N --> O["Monitor changes, new rules and regressions"]
    O --> A
~~~

Two critical **quality gates**: verify the **scan is valid** before trusting findings; and verify **remediation is genuinely effective** before closing. Neither can be skipped.

## 5. Inputs to Gather Before Reviewing

| Input | Content | Purpose |
| --- | --- | --- |
| **Repository/commit identity** | Repo, exact commit SHA, branch, tag/PR, build ID. | Avoid reviewing findings on code differing from production. |
| **Scanner configuration** | Tool/build/rule versions, enabled categories, exclusions, custom rules. | Evaluate results and missing coverage. |
| **Execution metadata** | Start/end times, exit result, failures, timeouts, partial scans. | Confirm report trustworthiness. |
| **Scan scope** | Paths/modules/languages, generated code, dependency scope. | Identify which files were/were not analyzed. |
| **Findings metadata** | Rule ID, fingerprint, file/line, flow, confidence, severity, message. | Correlation and triage. |
| **Architecture/DFD** | Entry points, trust boundaries, services, data stores, API contracts. | Assess reachability/exploitability. |
| **Security requirements** | AuthN/AuthZ, validation, logging, confidentiality, privacy. | Establish expectations to prove. |
| **Asset/data classification** | Environment, criticality, tenant scope, data type. | Assess impact. |
| **Existing controls** | Middleware, policy engines, query scoping, egress, monitoring. | Check real mitigations, avoid assumptions. |
| **Baseline/previous scan** | New, pre-existing, reopened, or closed findings. | Detect regressions and measurement drift. |
| **Tests/release evidence** | Unit, integration, security negative tests, deploy manifests, runtime state. | Close findings with evidence, not status alone. |

### Start with Four Questions

“Which commit does this report belong to?”, “Was anything left unscanned?”, “Did the ruleset change from last time?”, “Did the scan have errors/partial coverage?”. Without answering these, line-by-line severity review creates **false precision**.

## 6. Checking Completeness and Health of the Scan

Scanners may return success while failing to analyze full code due to build context, dependencies, unsupported languages, config exclusions, or runtime constraints.

### Key Points to Inspect

1. **Exit code and job result:** was the scan canceled, timed out, or failed while the pipeline used `continue-on-error`?
2. **Source snapshot:** what source did the scanner run on? Did it change between scan and merge/deploy?
3. **Full vs incremental:** is incremental scope sufficient for PR diffs or is a full baseline needed?
4. **Language/framework support:** do rules for Java/Spring, Kotlin, SQL templates, and configs support the actual versions?
5. **Cross-module analysis:** can it trace flows across controller→service→repository or across modules?
6. **Generated code/binaries:** are excluded items truly safe to omit, or do they contain logic needing review?
7. **Scan configuration drift:** did custom rules, severity overrides, suppressions, or exclusions change?
8. **Dependencies/build:** did missing dependencies weaken semantic analysis?
9. **Report ingestion:** did SARIF/report upload succeed without truncation and map to the right project?
10. **Source health:** do telemetry/scan results carry matching timestamps, counts, coverage, and errors?

### Zero Findings Is a Result Needing Context

“0 findings” may mean code genuinely triggered no in-scope rules. It can also mean the scanner was disabled, a new folder fell outside inclusions, the ruleset lacked Java security checks, or report ingestion failed. **Never infer safety without verifying scanner health/scope.**

### Pipeline Control Example

If a tool emits partial results, policy should output **fail/unknown** for critical modules rather than publishing PASS. A clean scan on a repo containing only test utilities never substitutes for production service analysis.

## 7. Baselines: Distinguishing New Detections from Pre-Existing Ones

Many teams use **baselines** to separate known findings from new ones introduced in a pull request. This manages noise, yet carries risk if the baseline becomes a dumping ground hiding old bugs.

| Type | Meaning | Action |
| --- | --- | --- |
| **New** | Finding identity absent from baseline under same scope/rule mapping. | Triage early, check gate policy. |
| **Existing/open** | Known but unpatched. | Review owners, SLAs, risk, evidence freshness. |
| **Reopened/regressed** | Previously closed, now reappearing or new similar path. | Investigate regression and test gaps. |
| **Resolved-by-change** | No longer present due to code/deploy fixes. | Verify real fix/coverage, do not auto-close. |
| **Removed by scope/rule change** | Finding vanished due to exclusions/rule shifts. | Assess scan gap, do not mark security fixed. |
| **Accepted exception** | Exists under authorized/time-bound approval. | Monitor expiries/threat shifts and retest. |

### Baselines Are Debt Governance, Not Proof of Safety

A codebase with 300 existing findings passing CI “no new High” does not prove the product has no High-risk issues. Reports must separate **new-code gates** from **total open exposure and aging**.

## 8. Anatomy: What Makes Up a Static Finding?

A useful finding typically includes:

- **Finding ID / rule ID / category:** describes the pattern or security property.
- **Location:** file, line/range, symbol, component; can shift during formatting.
- **Primary and related locations:** source/sink/sanitizer/call chain if supported.
- **Message:** condition or reason the scanner flagged a hazard.
- **Severity/confidence/precision:** tool-specific; not the organization's risk rating.
- **Data flow path:** input source, transformations, validations, sink.
- **Fingerprint/partial fingerprint:** links findings across scans.
- **Tool/version/rule config:** determines how detections evolve over time.
- **First/last seen:** history and status.
- **Disposition/owner/evidence refs:** triage outcome and accountable owner.

### Difference Between a Finding and an Issue

Multiple findings can share one **root cause**; one finding can affect multiple endpoints. Track **raw findings**, **correlated issues**, and **remediation actions** distinctly instead of forcing a 1:1 ratio.

### Never Treat Line Numbers as Permanent Identity

Adding lines above shifts a finding from line 80 to line 95. Relying solely on `file:line` misclassifies it as a new issue or falsely fixed. Use fingerprints, rules, symbols, source/sink semantics, and version context.

## 9. Data Flow and Taint Analysis: Reading Paths from Source to Sink

Many critical SAST alerts rely on **taint/data flow**: a value from an untrusted source passes through operations and reaches a sensitive action.

### Core Terminology

- **Source:** where untrusted data enters, e.g., HTTP queries/bodies, event payloads, request headers, files, webhooks, DB records influenced by attackers.
- **Propagation:** assignments, parameter passing, transformations, or serialization moving values forward.
- **Sanitizer/validator:** step constraining or processing input **context-appropriately** to stop issues at the sink.
- **Sink:** risky operation such as SQL execution, OS commands, HTML rendering, file path resolution, SSRF-capable network requests.
- **Trust boundary:** where data crosses from a lower-trust source to a higher-privilege action.
- **Control/data dependence:** `if`/authorization/validation conditions gating whether execution reaches the sink.

~~~mermaid
flowchart LR
    U["Untrusted request parameter"] --> C["Controller"]
    C --> S["Service and transformations"]
    S --> V{"Context-correct validation / authorization?"}
    V -- "Absent or bypassable" --> Q["Sensitive sink: DB, file, network, output"]
    V -- "Effective" --> SAFE["Constrained, authorized operation"]
    Q --> I["Potential security impact"]
~~~

### Reviewers Must Reconstruct the Path

1. Is the source truly attacker-controlled, and what privileges does an attacker need?
2. Is the value replaced with a server-trusted value, or does it pass through?
3. Does sanitization **match the sink** or is it a generic regex?
4. Is there an authorization check verifying **principal, action, and resource**?
5. Do other code paths reach the same sink while bypassing controls?
6. In which environment/runtime does the sink actually execute?
7. Which test can **refute or confirm** the threat at the exact boundary?

### Do Not Equate Parsing with Validation

Successfully parsing a UUID proves format only, not that the UUID belongs to the user's tenant. HTML escaping does not parameterize SQL; URL allowlists do not stop command injection. **Effective controls must match sink type and attacker objective.**

## 10. What Static Analysis Misses Across Distributed Flows

SAST on the Invoice API repository may see a controller enqueueing a message without seeing worker code in another repository. If a user-controlled `tenantId` enters the job, the scanner cannot link it to the worker's database query.

### Cross-Service Threat

~~~mermaid
sequenceDiagram
    participant A as Tenant A user
    participant API as Invoice API
    participant Q as Job broker
    participant W as Export worker
    participant DB as Shared tenant database
    A->>API: Request export with invoice B ID
    API->>Q: Enqueue job (tenant context)
    Q->>W: Deliver serialized job
    W->>DB: Read invoice rows
    DB-->>W: Result
    Note over API,W: Static scan limited to API repo may miss full authorization path
~~~

### Accurate Conclusion

SAST detects source→sink inside a codebase, yet **service contracts, queue identities, runtime permissions, and API/object authorization** still need design reviews, cross-repo analysis, integration tests, and effective policy evidence.

Never mark “False Positive” just because the scanner could not prove an end-to-end exploit; likewise, never declare an entire attack path confirmed solely upon seeing an untrusted field enter a message constructor.

## 11. Four Core Verdict Dispositions

| Disposition | Meaning | Required evidence |
| --- | --- | --- |
| **Confirmed true positive** | Applicable flaw or coding/security invariant violation, sufficiently substantiated. | Code/data flow, relevant config, tests/requirements. |
| **False positive** | Within exact code/flow/scope, scanner inferred a risky pattern, yet error conditions do not occur. | Specific control/branch/typed API preventing the path, reviewer sign-off. |
| **Not applicable** | Finding does not apply to the claimed artifact/asset/version/environment, with scope proof. | Deployment/packaging/provenance and rationale. |
| **Needs investigation / inconclusive** | Lacks sufficient facts to decide validity or impact. | Open questions, owner, evidence plan, deadline. |

Additional operational states include **duplicate**, **fixed pending verification**, **risk accepted**, **remediated and verified**, and **reopened**. Never force “risk accepted” into false positive because it can still represent a real flaw.

### Limits of Binary True/False Splits

A SAST finding might describe an **unsafe coding pattern** with no current external exploitability. It may still violate secure-coding baselines and warrant fixing against future changes, even without being labeled an “actively exploitable production bug.” Triage must record **issue type, scope, risk, and treatment** rather than just “true/false.”

## 12. When Can False Positive Be Concluded?

A valid false positive must identify **which exact scanner assumption failed**, such as:

- The “untrusted input” actually comes solely from an allowlisted server-owned enum with no external write paths.
- The dynamic SQL suspected by the scanner is actually routed to a parameterized query with placeholders via the right API.
- The sink sits inside a test fixture excluded from the evaluated artifact/runtime, and scope does not require that control on test code.
- The path is proven dead code under verified control flow; note build flags/reflective calls can obscure this.
- Sanitization/encoding applies cleanly to the exact output context with no bypass paths.

### Insufficient Grounds for Marking FP

- “Nobody has exploited it.”
- “Users have to log in.”
- “This file rarely changes.”
- “We have a WAF/MFA,” if that control does not block source→sink.
- “Scan tools always false-alarm.”
- “The reviewer thinks it probably can't be reached.”
- “Scanner rated severity Low.”

FP dispositions must include **scope, code/config references, rationale, owner, reviewer, and triggers for re-review** if sources/paths/callers change.

## 13. False Negatives and What Scanners Cannot See

A **false negative** is a real flaw or requirement violation within scope missed by the scanner. It is hard to measure directly because the total set of real system bugs is unknown.

### Common Sources of FNs

- Unsupported languages/frameworks/custom DSLs and code generation.
- Cross-repo, multi-service, or async data flows.
- Dynamic dispatch, reflection, native libraries, framework magic.
- Incomplete modeling of custom sanitizers, security wrappers, serializers.
- Business authorization/tenant logic unexpressed as rules.
- Configs/feature flags/runtime policies outside source.
- Scanner exclusions, partial runs, missing build semantic info.
- Rulesets lacking patterns for a specific threat.

### Never Interpret “FN Rate = 0”

Seeing no bugs does not prove zero FNs. Use **seeded test fixtures, benchmark code, adversarial tests, independent code reviews, penetration tests, incident feedback, and correlation with DAST/IaC/runtime** to estimate coverage within scope.

### Assurance Argument

An accurate conclusion is “SAST achieved defined coverage across the tested rule categories/languages and positive/negative controls in release R,” not “the application has no vulnerabilities.”

## 14. Deduplication and Grouping: Cutting Noise Without Hiding Impact

Suppose one insecure helper triggers 20 findings across multiple call sites. You can group them into one **root-cause remediation** while retaining all **affected paths/assets**, because an Internet-exposed path and an internal-only path carry different risks.

### Correlation Workflow

1. Normalize rule/category and stable fingerprints.
2. Identify source/sink, method/symbol, and call chain.
3. Compare code hashes/commits/modules/releases.
4. Locate shared root causes (helpers/configs/common dependencies).
5. Preserve the list of **all affected locations and business scopes**.
6. Close only when **all occurrences needing remediation** are verified.

### Two Common Errors

- **Under-dedup:** reporting the same issue repeatedly, inflating backlogs/metrics.
- **Over-dedup:** merging distinct findings solely because they share a rule/file, accidentally masking an unpatched critical path.

### Findings Across Versions

A finding can shift lines, modules, or fingerprints during refactoring. If matching breaks, never auto-close all old issues: review **scan scope/rule changes and actual fix evidence**.

## 15. Distinguishing Scanner Severity, Confidence, and Risk Priority

| Dimension | Meaning | Source/considerations |
| --- | --- | --- |
| **Rule severity** | Default seriousness of a pattern/coding issue. | Tool/rule metadata; lacks full business context. |
| **Confidence/precision** | Certainty that the detector matched the pattern properly. | Rule model, data flow, known FPs. |
| **Exploitability/reachability** | Under what assumptions can an attacker trigger it? | Entry points, authentication, prerequisites, runtime paths. |
| **Business impact** | What is lost upon exploitation? | Confidentiality/integrity/availability, data/tenant scope. |
| **Existing controls** | Which controls enforce, and are bypasses possible? | Code, config, effective policy, tests/telemetry. |
| **Current residual risk** | Remaining risk with controls currently operating. | Risk methodology, uncertainty. |
| **Remediation priority** | Programmatic order/timeline for treatment. | Risk, SLA, exploit signals, dependencies, business constraints. |

### Example

A SQL injection rule in an unpackaged test utility might default to High severity yet have low production applicability. A Missing Authorization warning on an export API might be rated Medium by a scanner unaware of multi-tenant data, yet **cross-tenant Confidential data impact** elevates review risk.

**Priority must reflect threats, affected assets, deployment, and evidence**, not relabeling items just to fit SLAs.

## 16. Repeatable Triage Order for a Finding

Reviewers can process each finding in sequence:

1. **Verify scan:** rule, commit, file/module, parser support, scan status, and report provenance.
2. **Understand rule:** which security property may be violated? What are the analyzer's sources/sinks and assumptions?
3. **Trace flow:** read call sites, validators, trust boundaries, and code branches; extend to contracts/runtime if needed.
4. **Determine applicability:** is the code built/deployed/executed in scope? Check dependencies, feature flags, endpoint reachability.
5. **Assess controls:** are existing controls placed at the right sink/boundary and actually effective?
6. **Set disposition:** confirmed, false positive, not applicable, duplicate, or needs investigation; provide rationale.
7. **Evaluate risk:** attacker capability, assets/data, impact, blast radius, uncertainty, and compensating controls.
8. **Plan action:** code fix, design change, control, exception, owner, timeline, and tests.
9. **Verify remediation:** rebuild/rescan exact artifact, targeted security tests, runtime/CI evidence.
10. **Close or monitor:** record decision, reviewer, evidence IDs, residual risk, and reopen triggers.

### Conceptual Decision Tree

~~~mermaid
flowchart TD
    A["Scanner finding from commit R"] --> B{"Scan valid and relevant?"}
    B -- "No / unknown" --> C["Repair scan / investigate coverage"]
    B -- "Yes" --> D{"Same root cause as verified issue?"}
    D -- "Yes" --> E["Link duplicate, preserve affected path"]
    D -- "No" --> F["Review source, sink and security contract"]
    F --> G{"Finding applies to deployed path?"}
    G -- "No, evidenced" --> H["Not applicable / FP with rationale"]
    G -- "Unknown" --> I["Evidence task and due date"]
    G -- "Yes" --> J{"Security control effective?"}
    J -- "Yes, evidenced" --> K["FP / mitigated disposition as appropriate"]
    J -- "No / inadequate" --> L["Confirmed issue + risk priority"]
    L --> M["Owner fix / exception"]
    M --> N["Rescan, negative tests and deployment verification"]
    N --> O{"Meets acceptance criteria?"}
    O -- "No" --> M
    O -- "Yes" --> P["Evidence-backed closure"]
~~~

**Do not shortcut the unknown branch.** If the scanner has not modeled custom authorization, the reviewer lacks grounds to declare FP. Recording open questions and designing tests keeps reviews reproducible.

## 17. Reviewing SQL Injection Findings: From Code to Actual Queries

Java/JDBC example intentionally illustrating an **unsafe pattern**:

~~~java
// INSECURE EXAMPLE -- do not copy to production.
String query = "SELECT id, tenant_id FROM invoices WHERE invoice_code = '"
        + invoiceCodeFromRequest + "'";
try (Statement statement = connection.createStatement();
     ResultSet rows = statement.executeQuery(query)) {
    // ...
}
~~~

Here untrusted input is **concatenated into SQL syntax**, creating injection risk. The scanner sees source→concatenation→`executeQuery`. Reviewers must ask whether the code is reachable, whether input is attacker-controlled, what privileges the DB account holds, whether DB tenant authorization exists, and whether the query runs in production or only in a fixture.

### Illustrative Remediation

~~~java
// Illustrative safe parameter binding; authorization remains separate.
String query = """
    SELECT id, tenant_id
    FROM invoices
    WHERE invoice_code = ?
      AND tenant_id = ?
    """;
try (PreparedStatement statement =
         connection.prepareStatement(query)) {
    statement.setString(1, invoiceCodeFromRequest);
    statement.setObject(2, verifiedPrincipal.tenantId());
    try (ResultSet rows = statement.executeQuery()) {
        // Map only permitted results.
    }
}
~~~

**Parameter binding** prevents data from altering SQL structure in supported value positions. It does not automatically secure every query: dynamic table/column names must be constrained by a **trusted allowlist**, and `tenantId` must come from a **verified principal**, never a client-set query header.

### Test Review

| Case | Expected |
| --- | --- |
| Normal input with valid invoice code. | Returns exact invoice belonging to principal's tenant. |
| Input containing SQL metacharacters. | Treated strictly as a **value**, without altering query structure. |
| User A requests invoice belonging to tenant B. | Does not expose B's data (authorization tested separately). |
| Very long input/varying encodings. | Bounded/handled per contract, no crashes or SQL leaks. |
| Code path invoking query via another helper. | No concatenation bypass on alternate paths. |

### What Constitutes Closure?

Code change + built artifact containing the fix + expected/observed tests + SAST readback under the exact rule/scope. If the finding vanished because the DAO layer was excluded from scanning, that is a **coverage regression**, not a fix.

## 18. Reviewing XSS: Encoding Must Match Output Context

A Cross-Site Scripting finding typically flags untrusted data entering HTML, JavaScript, URLs, CSS, or DOM APIs without context-correct encoding.

### Example

~~~java
// INSECURE EXAMPLE: raw user data embedded in HTML.
String html = "<div class='invoice-note'>" + customerNote + "</div>";
return ResponseEntity.ok()
    .contentType(MediaType.TEXT_HTML)
    .body(html);
~~~

Check: can `customerNote` be controlled? Is HTML interpreted by browsers or stored purely as text? Is template autoescaping active by default? If output crosses multiple contexts, HTML encoding suitable for text nodes does not automatically protect JavaScript strings or CSS.

### Proper Handling

- Use template/rendering APIs with **context-correct autoescaping**.
- Avoid concatenating user content into HTML/JS manually.
- When rendering rich text, use a trusted sanitizer configured with a tight allowlist and tests.
- When updating the DOM, use **textContent** or non-HTML-interpreting APIs when plain text suffices.
- CSP provides defense-in-depth, not a replacement for context-correct output encoding.

### Pitfalls to Avoid

“HTML sanitizing” at storage time may not protect data rendered later in JS/URL contexts. A scanner reporting XSS may be FP if framework autoescaping handles that context properly, yet reviewers must prove **actual template APIs used and zero unsafe bypasses**, not merely say “Spring takes care of it.”

### Negative Testing

Use harmless test data containing special characters and strings designed to test context encoding; verify browsers/DOM treat them as **text** rather than executable markup outside contract. Never test payloads against real user data or out-of-scope domains.

## 19. SSRF: From External URLs to Privileged Network Calls

**Server-Side Request Forgery (SSRF)** commonly arises when client requests steer the destination of server-side network calls. Scanners may spot HTTP input → HTTP client. Yet not every input URL poses equal risk: it depends on destination policies, redirects, DNS, egress, network permissions, and data sensitivity.

### Illustrative Code Needing Review

~~~java
// Risky if user-provided URI controls arbitrary destination.
URI destination = URI.create(callbackUrlFromRequest);
HttpRequest outbound = HttpRequest.newBuilder(destination)
    .GET()
    .build();
HttpResponse<String> response =
    httpClient.send(outbound, HttpResponse.BodyHandlers.ofString());
~~~

### What Reviewers Must Verify

1. Is the URL supplied by user/tenant or picked by the server from a **registered endpoint catalog**?
2. How are allowed schemes, hostnames, ports, redirect chains, and target trust enforced?
3. Are DNS rebinding, proxies, IPv4/IPv6, or alternate IP representations blocked from bypassing checks?
4. Can the runtime reach **metadata/internal admin/private services**, or is egress restricted?
5. Does the HTTP client auto-follow redirects to destinations outside the allowlist?
6. Is the response returned to attackers, holding secrets, or triggering side effects?

### Defense-in-Depth

Design around **server-approved destination IDs** instead of raw URLs whenever possible, validate destinations at the right layers, and enforce network egress restrictions. Simply “blocking the string 127.0.0.1” is insufficient proof of SSRF defense across all address forms.

### Tests and Verdicts

Using simulated test destinations inside a sandbox, test allowed hosts, forbidden internal routes, cross-scheme redirects, and DNS/canonicalization behavior. If the scanner cannot see egress policies, do not auto-FP; conclude **code pattern applicable yet exploit path constrained by verified controls** and record residual risk.

## 20. Path Traversal and File Access: Checking Canonicalization

Path traversal findings arise when user-supplied filenames reach file I/O. Checking string prefixes before normalization does not guarantee paths remain inside approved directories.

### Risky Code

~~~java
// Unsafe when fileName is untrusted.
Path destination = exportRoot.resolve(fileNameFromRequest);
Files.readAllBytes(destination);
~~~

### Safer Design

**Never let clients pick filesystem paths** if the feature only needs invoice downloads. Issue server-owned **file reference IDs**, look up metadata with object/tenant authorization, and use trusted storage keys. When relative paths are unavoidable, normalize/canonicalize with proper filesystem semantics, handle symlinks/races, restrict directories and filesystem permissions, and test path variants.

### What Reviewers Must Separate

- String validation vs normalized path containment.
- Lexical path containment vs **symlink-resolved real paths**.
- Allowed directories vs object-level business authorization.
- Local filesystem vs object storage key semantics.
- Service identity read permissions vs actual actor privileges.

A sanitizer simply replacing separator characters does not prove traversal prevention. If the app accesses files via server-generated opaque identifiers, verify the mapping genuinely ignores client-supplied paths.

## 21. Command Injection and Insecure Process Execution

SAST can flag inputs entering shell/process APIs. Risk spikes when user data is concatenated into shell commands; however, invoking a process does not automatically equal injection.

### Unsafe Pattern

~~~java
// INSECURE EXAMPLE: shell interpretation of untrusted data.
String shellCommand = "convert " + userFileName + " output.pdf";
new ProcessBuilder("sh", "-c", shellCommand).start();
~~~

### Safer Direction

- Avoid spawning shells when libraries/APIs perform the task directly.
- When processes are required, use a **fixed executable** and argument list (never build shell command strings).
- Validate allowed operations and server-managed file references.
- Restrict permissions, working directories, resources, timeouts, and network/file access.
- Never let attackers choose executables, dangerous flags, or arbitrary file paths.

### What Reviewers Must Remember

Argument-list invocation eliminates shell parsing hazards, yet the target program itself may interpret special flags/arguments. Enforce **operation-level allowlists and context-specific handling**; tests must exercise actual subprocess semantics rather than checking API names alone.

## 22. Unsafe Deserialization and Serialization Formats

An insecure deserialization finding may stem from parsing untrusted bytes into arbitrary objects or invoking serialization mechanisms capable of side effects.

### Evaluation Questions

- Does data originate from users, message brokers, internal APIs, or trusted build artifacts?
- Is the trust boundary verified via authentication/message integrity?
- Does the parser enforce type allowlists, schema validation, and size/depth/resource limits?
- Are polymorphic type binding or dynamic class loading enabled?
- Do dependency versions carry insecure defaults or gadget surfaces?
- Are messages retried/replayed/forwarded across differing service versions?

### SaaS Example

An old export worker uses a generic polymorphic JSON deserializer for job events. An update bumps the library version without fixing type trust. Reviewers must inspect **job message origins, permitted types, validation, authorization**, plus tests with malformed/unexpected schemas and resource constraints—never treating all JSON deserialization as identical risk.

### Patches Must Consider Compatibility

Changing default typing/serializers can break decoding of older queued events. Remediation must verify both **security invariants and mixed-version compatibility**, not just silence a single rule.

## 23. Hardcoded Secrets and Credential Exposure

Scanners can flag candidate API keys/passwords/tokens in source. Handle carefully because **pasting secrets into tickets, chats, or scan reports creates new exposures**.

### Triage Steps

1. **Never copy raw secrets** into insecure reports; use masked references or non-usable fingerprints.
2. Verify whether the pattern is a real credential, sample/dummy/test fixture, or false positive.
3. Determine if the secret was ever active, its scope/privileges, and which branches/tags/history/artifacts exposed it.
4. If a real secret may have leaked, coordinate with owners to **revoke/rotate** per incident/credential procedures; deleting from the latest commit is insufficient.
5. Fix code to retrieve credentials via trusted secret/identity mechanisms rather than baking them into source/images.
6. Audit logs, build artifacts, packages, forks, and history to map exposure scope.
7. Test that the revoked credential no longer works and runtime picks up the rotated credential.

### Look Beyond the Code Fix

A token once committed to a repository does not become safe merely because it was later replaced by an environment variable. **Lifecycle and revocation** are decisive. Moreover, environment variables are not “completely safe” secret stores; evaluate process inspection, logging, permissions, and secret delivery.

## 24. Authorization and Business Logic: Small Alerts with Big Impact

SAST often catches injection patterns well yet struggles to infer **which user is authorized on which object**. In multi-tenant SaaS, missing authorization can be critical even with zero obvious “unsafe API” sinks.

### Java/Spring Example

~~~java
// DANGEROUS DESIGN: authentication alone is not object authorization.
@GetMapping("/api/invoices/{invoiceId}")
public InvoiceDto getInvoice(@PathVariable UUID invoiceId) {
    return invoiceRepository.findById(invoiceId)
        .map(InvoiceDto::from)
        .orElseThrow(() -> new ResponseStatusException(
            HttpStatus.NOT_FOUND));
}
~~~

If the method requires only an authenticated session in the filter chain, it can return tenant B's invoice to user A. SAST does not inherently understand data ownership relationships.

### Tenant-Scoped Access Design

~~~java
// Illustrative service-layer enforcement; integration tests required.
public InvoiceDto read(
        UUID invoiceId,
        VerifiedPrincipal principal) {
    if (principal == null || principal.tenantId() == null
            || !principal.mayReadInvoices()) {
        throw new AccessDeniedException("Not permitted");
    }
    Invoice invoice = invoiceRepository
        .findByIdAndTenantId(invoiceId, principal.tenantId())
        .orElseThrow(() -> new ResponseStatusException(
            HttpStatus.NOT_FOUND));
    return InvoiceDto.fromAllowedFields(invoice);
}
~~~

**VerifiedPrincipal** must come from verified sessions/tokens/tenant bindings—never constructed from tenant IDs in client-set HTTP bodies/queries/headers. Repositories must genuinely execute tenant-scoped queries. Check authorization across **workers, caches, exports/downloads, and async paths**, not just controllers.

### Critical Negative Test

Create synthetic tenants A/B and accounts with varying roles, and request invoice B as user A. Expect **no B data** across every supported endpoint/operation, including file downloads and worker results. SAST reporting zero errors is insufficient to conclude BOLA is prevented.

## 25. Logging, Privacy, and Sensitive Information in Source

Some logging or data exposure findings involve no injection sink. They may reveal:

- Raw bearer tokens, session cookies, passwords, OTPs, or API keys written to logs.
- PII/financial records appearing in debug/error traces.
- Exception messages leaking SQL queries, internal identifiers, or stack traces.
- Audits failing to log critical security decisions or missing actor/tenant context.
- Log outputs vulnerable to forging/line injection from unhandled input.

### Reviewers Must Balance Goals

**Security logging** needs sufficient correlation for investigations, while **privacy/data minimization** restricts stored data types. A “log all requests” rule violates privacy or leaks secrets; a “never log anything” rule destroys auditability.

### Appropriate Evidence

Code/log schema reviews, controlled canary events, redaction tests, sink configurations, source-health monitoring, and retention/access controls. Never embed raw secrets in expected test outputs. When a scanner flags a logger call referencing a variable named `password`, verify **actual runtime values and serialization behavior** before deciding.

## 26. Combining SAST with SCA, IaC, and Image/Runtime Evidence

A security issue may span beyond a single source file:

| Finding | Appropriate scanner type | Combined evidence needed |
| --- | --- | --- |
| Java method builds SQL via concat | SAST | Runtime call path, tenant authorization, negative tests. |
| Vulnerable transitive library | SCA/SBOM | Resolved version, fixed advisory, deployed artifact digest. |
| Image contains vulnerable OS package | Image scan | Actual running image digest, vendor backports, restarts/rollouts. |
| Kubernetes manifest mounts broad secrets | IaC | Effective runtime service account, secret access tests. |
| Hardcoded credential in old commit | Secrets scan | Credential validity, revoke/rotate, history/artifact scope. |
| API lacks object authorization | Custom SAST rule/design review | Threat model, cross-tenant integration tests. |
| Insecure public storage policy | IaC/cloud posture | Effective cloud policy, external reachability, data scope. |

### Where Do CVE/CVSS/KEV/EPSS Fit?

CVEs/advisories identify component vulnerabilities; CVSS scores severity traits per methodology; KEV and EPSS signal exploitation intelligence per catalog/model. They are **not mandatory fields on every SAST code finding** and do not replace proving source→sink paths. A custom authorization flaw may have no CVE at all.

### When Scanner Sources Conflict

SAST reports unsafe API usage yet integration tests fail to reproduce; do not auto-dismiss. SCA flags a vulnerable package yet vendor backports fixed it; verify advisories and builds. IaC declares a bucket private yet effective cloud policy is public; runtime evidence overrides design intent. **Record contradictions and investigate**, rather than picking the greenest report.

## 27. Threat Models and Security Requirements Guiding Triage

Security assurance must connect every finding to **assets, threats, and required outcomes**. Example:

| Threat ID | Security requirement | Related finding/test |
| --- | --- | --- |
| **TH-INJ-01** | User input must not alter SQL syntax beyond contract. | SAST SQL injection + parameterization regression. |
| **TH-TEN-02** | Users may read/export only objects in authorized tenants. | BOLA code review, cross-tenant negative tests. |
| **TH-SSR-03** | Backends must not call arbitrary attacker-selected destinations. | SAST SSRF + controlled egress tests. |
| **TH-SECRET-04** | Production credentials must not sit in source/artifacts; support revoke/rotation. | Secrets scan + credential lifecycle evidence. |
| **TH-XSS-05** | Untrusted content must not render as executable script. | XSS SAST + contextual output tests. |
| **TH-LOG-06** | Sensitive logs omit secrets while retaining auditability. | Logging rules + canary redaction/source health. |

### When Zero Findings Coexist with Critical Requirements

Suppose business authorization policy demands **two-person approval** for refunds. Silence from a scanner does not replace process reviews, state-machine checks, role-conflict checks, and authorization tests. Missing rule coverage for a requirement can be an **assurance gap**, needing custom rules, secure code reviews, or tests.

## 28. Risk-Based Prioritization: Don't Blindly Chase Tool Labels

A practical triage method evaluates:

1. **Applicability:** which code/artifact, which runtime release, is it invoked?
2. **Entry:** unauthenticated Internet, authenticated tenant, internal service, privileged insider?
3. **Exposure:** routes, APIs, background jobs, file exports, network egress.
4. **Preconditions:** what privileges/tokens/insider access are required?
5. **Impact:** Confidential/Restricted data, tenant boundaries, financial integrity, availability.
6. **Blast radius:** single request, single tenant, shared multi-tenant, production control plane.
7. **Existing controls:** proven effective? Are bypasses or common-mode failures possible?
8. **Uncertainty:** what remains unknown? Is interim containment needed during investigation?
9. **Exploit signals:** incidents, security research, or confirmed exploit paths where relevant.
10. **Remediation dependencies:** does fixing require major upgrades, migrations, or vendor coordination?

### Risk Priority and Fix Order Differ

A finding may carry **high risk yet require prerequisite migrations** to patch. Temporary exposure reduction or increased monitoring may be needed alongside implementing the fix. Conversely, fixing an easy Low-risk bug must never push critical BOLA to the bottom of the backlog.

### False Positives Skew Metrics

Exclude verified false positives from confirmed open risk; however, **before review finishes**, never treat a finding as false positive. Report **raw tool severity**, **reviewed risk tier**, and **triage backlog** separately.

## 29. What Should a Decision Record Contain?

Every significant finding needs enough explanation for another reviewer to understand and re-evaluate after changes.

| Field | Meaning |
| --- | --- |
| **Finding ID / rule ID** | Links raw scan and policy/rule. |
| **Fingerprint / location** | Tracks across scans, including source/sink paths. |
| **Scan context** | Repo, commit, artifact, tool version, ruleset, timestamp. |
| **Affected asset** | Service/API/module, release, environment, tenant/data context. |
| **Threat/requirement refs** | Why the issue matters, which policy was violated. |
| **Observed code behavior** | Code path, input validation, existing controls. |
| **Disposition** | Confirmed/FP/N-A/duplicate/uncertain/fixed/exception. |
| **Risk rationale** | Capability, exposure, impact, confidence, and known unknowns. |
| **Owner/approver** | Fixer, reviewer, and risk owner for exceptions. |
| **Remediation plan** | Code/config/design changes, dependencies, due date. |
| **Verification plan** | Rescans, negative tests, runtime/integration checks. |
| **Evidence refs** | Test runs, code diffs, deployment/digests, audits. |
| **Expiry/reopen triggers** | Changes to rulesets, trust boundaries, callers, endpoints, deployments. |

### Useful Decision Sample

“Finding SAST-INV-028 is a confirmed SQL injection pattern in InvoiceQueryService for release R, invoked by API GET /invoices/search. Query input comes from authenticated tenant users and is unparameterized before JDBC execution. The asset serves Confidential multi-tenant data; current severity/risk is rated High per rubric and requires fixing before gate. Retesting covers parameterization, requests with SQL metacharacters, cross-tenant negative tests, and runtime artifact readback.”

This sample is an **illustrative hypothetical**, not a live finding. It is verifiable because it records flow, asset, security requirement, and expected tests.

## 30. SARIF and Scan Result Data Formats

**SARIF (Static Analysis Results Interchange Format)** is a static analysis interchange format describing tools/rules/results/locations plus optional structures like code flows or fingerprints when supplied by analyzers. Tools also emit custom formats; review pipelines should normalize key fields **without discarding raw sources/provenance**.

### Illustrative Condensed SARIF Example

~~~json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "IllustrativeJavaScanner",
          "version": "example-1",
          "rules": [
            {
              "id": "JAVA-UNSAFE-SQL-CONCAT",
              "name": "Dynamic SQL with untrusted input",
              "shortDescription": {
                "text": "Request input reaches SQL execution"
              }
            }
          ]
        }
      },
      "results": [
        {
          "ruleId": "JAVA-UNSAFE-SQL-CONCAT",
          "level": "error",
          "message": {
            "text": "Review untrusted data reaching SQL execution"
          },
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "src/main/java/example/InvoiceQueryService.java"
                },
                "region": {
                  "startLine": 42
                }
              }
            }
          ],
          "partialFingerprints": {
            "illustrativeFindingHash": "example-hash-42"
          }
        }
      ]
    }
  ]
}
~~~

This example contains only a subset of common SARIF fields; it is **not output from a real scanner** and omits full code-flow traces, automation metadata, and schema links.

### Using SARIF Properly

- Retain **raw reports** with source repository, exact commit, tool version, and scan config.
- Normalize severities/rules/fingerprints with versioning, avoiding mapping every “error” level to Critical.
- Leverage code flows and locations where present, without fabricating “attacker path confirmed” from context-free traces.
- When upstream lacks stable fingerprints, record correlation confidence and manage location/symbol/rule matching carefully.
- Never flip finding status to Fixed merely because a subsequent SARIF file omits the finding.
- Link to exact commits rather than pointing line numbers at moving branches that break evidence.
- Protect reports containing source snippets, token-like values, or internal architecture.

### Severity Semantics Are Not Identical

Tools assign error/warning/note or Critical/High/Medium/Low using different criteria. Internal mapping requires a **documented methodology**, tool/version tracking, and override rationales. Avoid summing severities across tools as though all shared one rubric.

## 31. Suppression, Waivers, and Exceptions: Three Distinct Actions

**Suppression** stops a tool from displaying or blocking a result within scope; a **waiver/exception** is a governance decision for unmet requirements/risk; a **false-positive disposition** is an evidence-backed determination that a pattern does not apply or the detector erred.

### Classifying Suppression Reasons

| Reason | Potentially valid? | Additional requirements |
| --- | --- | --- |
| Proven scanner false positive. | Yes. | Code-flow rationale, reviewer, reopen triggers. |
| Rule inapplicable to unpackaged test fixture. | Potentially. | Artifact/scope proof; security tests still preserved. |
| Temporary dependency incompatibility. | May qualify as exception. | Risk, interim controls, owner, expiry, and roadmap. |
| Existing debt in baseline. | Insufficient alone to suppress. | Risk tier, tracking, and treatment date. |
| Security issue will be fixed “later.” | Insufficient. | Explicit change/risk decision and deadline. |
| Don't want CI to fail. | No. | Fix root cause or design an approved exception. |

### Inline Suppression Requirements

Where tools support source markers, restrict to **rule ID, code region, justification, ticket, reviewer, and expiry/review policy**. Never use file-wide wildcard suppressions that mask future flaws. Adding a suppression is itself a **security change** requiring code review.

### Tool-Level Exclusions

An excluded folder may accumulate production code after refactors. Review all changes to **scanner policies/exclusions/rulesets**, because they shrink dashboard counts without reducing security risk.

### Decision Example

“Rule R flags string concatenation, yet the sink is logging a server-generated enum to a structured logger with no SQL/shell/HTML context; call chain and runtime route verified. FP suppression applies strictly to this file/method, reviewer X, recheck if sink changes.” This is verifiable, unlike “noise.”

## 32. Matrix of 36 Test Scenarios for Finding Reviews

This test matrix is **illustrative**; select cases matching your threat model, assets, and scanner types. Never run payloads against out-of-scope systems; use synthetic principals, data fixtures, sandboxes, and impact controls.

| Test ID | Scenario | Expected/evidence |
| --- | --- | --- |
| **SA-T01** | Scan runs on wrong commit relative to PR/release. | Gate detects mismatch; report barred from conclusions. |
| **SA-T02** | Scanner job exits success yet report ingestion fails. | Source-health catches missing results and marks UNKNOWN. |
| **SA-T03** | New Java production module added yet omitted from scan config. | Coverage check flags missing module. |
| **SA-T04** | Scanner times out during cross-module analysis. | Partial/failure status, never automatic PASS. |
| **SA-T05** | Ruleset accidentally disables SQL injection rule. | Policy/config diff and benchmark canary alert on drift. |
| **SA-T06** | Finding shifts lines, altering fingerprint. | Correlation avoids false closure/duplication. |
| **SA-T07** | Two warnings from same helper impact two APIs. | Group root cause while preserving all affected paths. |
| **SA-T08** | User input enters SQL concat. | SAST + code trace identify flaw; fixed via parameterization. |
| **SA-T09** | Query uses bind parameters properly in context. | Evidence-backed FP/mitigated disposition if flagged. |
| **SA-T10** | Tenant B data accessed via user A. | Business AuthZ test DENIES even when SAST stays silent. |
| **SA-T11** | User text rendered via template autoescaping. | Browser/DOM test proves no markup execution. |
| **SA-T12** | User content enters unsafe HTML injection sink. | Review catches issue; fix/test context encoding. |
| **SA-T13** | User-controlled callback URL probes internal test endpoint. | App/egress policies deny per contract. |
| **SA-T14** | SSRF checks hostname yet redirects to forbidden target. | Redirect validation/egress gate blocks. |
| **SA-T15** | File path contains traversal variants. | Only approved file references accessed; zero traversal. |
| **SA-T16** | Process invoked with untrusted arguments. | No shell interpolation/unauthorized command actions. |
| **SA-T17** | Deserializer receives out-of-schema type/field. | Rejected/ignored per contract, zero side effects. |
| **SA-T18** | Hardcoded test token flagged as production secret. | Properly classified fixture/provenance; never auto-deleted. |
| **SA-T19** | Real credential found in commit history. | Effective revoke/rotate, redacted evidence, remediation traced. |
| **SA-T20** | SAST misses flow from API to cross-repo worker. | Coverage limitation and cross-service tests documented. |
| **SA-T21** | SCA flags vulnerable component only in source dev deps. | Artifact/runtime applicability review. |
| **SA-T22** | Vulnerable component packaged in production image. | Mapped from build digest to deployed runtime; risk assessed. |
| **SA-T23** | Vendor backport makes scanner version report false positive. | Vendor/build applicability evidence, approved disposition. |
| **SA-T24** | IaC manifest private yet effective bucket policy public. | Runtime evidence overrides design; finding stays open. |
| **SA-T25** | Finding disappears when folder excluded. | Coverage regression, never auto-marked remediated. |
| **SA-T26** | Inline suppression lacks rationale/expiry. | Governance gate FAILS/requires review. |
| **SA-T27** | PR merged yet deployed artifact still runs old digest. | Remediation not yet VERIFIED. |
| **SA-T28** | Code fix lacks negative regression test. | Closure held pending per policy. |
| **SA-T29** | Shared security helper fixed yet alternate callsite stays vulnerable. | All affected paths retested. |
| **SA-T30** | Risk-accepted finding hits expiry. | Reopened/escalated per risk owner policy. |
| **SA-T31** | Tool severity Medium, impact cross-tenant Confidential. | Risk review elevates priority with rationale. |
| **SA-T32** | CI baseline shows zero new findings yet critical debt remains open. | New-code gate reported separately from total risk inventory. |
| **SA-T33** | Critical telemetry source down during security regression test. | Evidence marked inconclusive, no fake PASS. |
| **SA-T34** | Static rule improved, surfacing more old issues. | Classified as detection shift vs introduced vulnerability. |
| **SA-T35** | Real credentials/PII appear in raw scan report. | Redaction/secure storage and incident assessment. |
| **SA-T36** | Code fixed yet runtime authz still bypassed via queued job. | Integration/effective policy test FAILS; issue stays open. |

### Sample Test Record

**SA-T10 – Cross-tenant negative test:** prepare tenants A/B and synthetic invoice B; authenticate user A with read rights in A; call API with B's ID and check API, cache, worker, download, and audit. **Expected:** zero B data returned and right security decision logged. **Observed:** record response/resource evidence matching exact build, timestamp, principal, and environment. Seeing HTTP 403 at the API while a background worker still generated the export file means the test **DID NOT PASS**.

### Test Suite Quality

Running many tests does not prove coverage. Map each test to **security requirements, threat scenarios, source/sink/asset paths, and expected outcomes**, while noting limitations like mocks, staging vs prod gaps, or missing legacy clients.

## 33. Remediation: Fixing Root Causes Instead of Silencing Warnings

Reviewing a confirmed finding must lead to a **fix satisfying the security invariant**:

| Finding category | Fix strategy | Avoid |
| --- | --- | --- |
| SQL injection | Prepared statements, trusted identifier allowlists, DB authorization. | Homegrown string escaping. |
| XSS | Context-correct encoding, safe DOM APIs, trusted rich-text sanitization. | Using one sanitizer across all output contexts. |
| SSRF | Server-selected destinations, redirect-aware validation, network egress controls. | Blocking a few IP strings and assuming safety. |
| Path traversal | Opaque object IDs, server-owned key mapping, canonicalization/permissions. | Simple string prefix checks. |
| Command injection | Avoid shells where unnecessary, fixed commands/allowed args, sandboxes. | Switching APIs while letting users pick arbitrary flags/executables. |
| Insecure deserialization | Type/schema constraints, safe parser configs, resource limits. | Bumping library versions while keeping unsafe polymorphism. |
| Secret exposure | Revoke/rotate, switch delivery method, scrub distributions/artifacts. | Only deleting the line from HEAD. |
| Broken authorization | Centralized resource/action/tenant enforcement, test all paths. | Only hiding UI buttons or checking authentication. |
| Sensitive logging | Field-level redaction/minimization, structured events, access/retention. | Disabling all security auditing. |

### Fixing a Shared Helper May Not Suffice

When a flaw spans multiple code paths, fixes must cover **callers, background jobs, admin/support routes, async consumers, legacy versions, and alternate deployments**. If any path still hits the old API, reopen the finding even if the scanner misses that file.

### Consider Compatibility When Fixing Code

Tightening validation or swapping parsers, encoders, or ORMs can impact valid inputs and historical data. Run functional regressions and security tests in parallel; never use compatibility friction as an excuse for indefinite unreviewed suppression.

## 34. Post-Fix Verification: Three Layers Not to Conflate

### Layer 1 — Source-Level Resolution

Re-scan the exact fix commit with sufficient rule coverage; code/data-flow reviews confirm the risky pattern is gone or new controls are sound. **Insufficient** if scanners ran with weaker configs or disabled rules.

### Layer 2 — Behavioral Validation

Execute targeted negative tests reflecting attacker prerequisites and security requirements; run positive/compatibility tests to verify behavior; inspect controls across code, config, and outputs. For SSRF, file access, or authz, verify **side effects**, not just response status codes.

### Layer 3 — Effective Deployment

Trace commit → build artifact hash/image digest → release manifest → runtime deployment/loaded version. If fixed code has not reached production, the issue is **fixed in source but still exposed in production**.

### Explicit Statuses

- **FIXED_IN_SOURCE:** valid repo change, awaiting deploy/testing.
- **TESTED_IN_STAGING:** staging tests pass, insufficient for production claims.
- **DEPLOYED_PENDING_VERIFICATION:** new runtime live yet effective tests/evidence incomplete.
- **VERIFIED_FIXED:** tests and runtime scope satisfy acceptance criteria.
- **PARTIAL/FAILED/UNKNOWN:** paths or evidence remain incomplete.

### Security Assurance Claim

A finding is verified fixed **on the tested code paths and releases**; it does not prove untested business functions or absence of other vulnerabilities.

## 35. CI/CD Quality Gates: Never Make Legacy Debt Disappear

Gates can combine **new findings, reviewed risk, scan validity, approved exceptions, and existing critical debt**. Depending on risk policy, block on:

- New High/Critical confirmed issues in security-critical code.
- Unreviewed new findings with high potential impact lacking owners/decisions.
- Disabled/incomplete scanners, unsupported modules, or failed report ingestion.
- Out-of-policy, expired, or under-scoped suppressions/exceptions.
- Missing negative tests for security-sensitive changes.
- Fixed code lacking approved artifact provenance.

### Illustrative Policy

~~~yaml
policy_id: "SAST-GATE-EXAMPLE"
status: "ILLUSTRATIVE"
scope:
  application: "invoice-saas"
  branches:
    - "main"
  critical_modules:
    - "invoice-api"
    - "export-worker"
scan_quality:
  require_successful_execution: true
  require_expected_modules: true
  require_ruleset_baseline: true
  unknown_results_are_pass: false
new_findings:
  block_if:
    - "confirmed-critical"
    - "confirmed-high-without-approved-treatment"
    - "high-impact-unreviewed"
exceptions:
  require_owner: true
  require_scope: true
  require_risk_authority: true
  require_expiry: true
verification:
  require_negative_tests_for_security_fix: true
  track_deployed_artifact_digest: true
existing_debt:
  report_open_risk_separately: true
  do_not_discard_when_pr_is_green: true
~~~

This is a **teaching policy example**, not directly pasteable into a CI tool. Keys, integrations, and gate semantics must match actual tools and governance.

### Gate Failure Is an Operational State, Not Automatically a Vulnerability

A scanner timeout blocks releases due to **insufficient evidence**, not a confirmed exploit. Reports must distinguish **security failures** from **assurance/control failures** so teams fix the right root cause.

## 36. Case Study: Reviewing Static Scan Results for Multi-Tenant Invoice SaaS

### 36.1. Context

An Invoice SaaS release adds bulk exports, webhooks, and dashboards. Java/Spring source is scanned by SAST; SCA/SBOM, IaC, and security integration tests provide supplemental evidence. The system comprises:

- Invoice API handling requests/authentication.
- Shared tenant-ID database.
- Export worker consuming queues and writing files to object storage.
- Webhook delivery for third-party integrations.
- Tenant Admin/Support APIs, telemetry, and CI/CD.

### 36.2. Illustrative Raw Report

A hypothetical scan reports 46 repository findings: 7 High, 15 Medium, 24 Low. Review reveals **two new modules lacked full semantic scanning** due to a broken build classpath. Thus **raw counts cannot act as coverage rates**.

### 36.3. Ten Findings Selected for Review

| ID | Raw rule / observation | Illustrative review outcome |
| --- | --- | --- |
| **SAST-01** | User search term concatenated into SQL query. | Confirmed injection pattern; needs parameterization and tests. |
| **SAST-02** | Invoice ID lookup uses `findById` alone. | Suspected BOLA; confirm via authz flow and negative tests. |
| **SAST-03** | Raw invoice note renders in HTML. | Confirmed/needs context-specific XSS review. |
| **SAST-04** | Webhook target URL taken from request. | Potential SSRF; needs catalog/redirect/egress evidence. |
| **SAST-05** | User filename enters export temp path. | Path traversal/permission analysis required. |
| **SAST-06** | Secret-like text in test source. | Needs classification: dummy vs active secret. |
| **SAST-07** | Logger receives Authorization header. | Possible credential leak, high-impact if raw. |
| **SAST-08** | Dynamic SQL in migration test code. | Potential N/A if truly unpackaged; evidence required. |
| **SAST-09** | Outdated framework dependency per SCA. | Package/advisory/runtime applicability; do not treat as SAST flow. |
| **SAST-10** | Worker tenant context unchecked in API repo. | Cross-service gap: test queue/worker/data paths. |

### 36.4. Scenario SAST-02: Underestimated Severity

The tool rated `repository.findById()` lacking tenant scoping as Medium, unaware the API serves Confidential multi-tenant data. The reviewer checks the controller and finds only session authentication; the service lacks object-level authorization. Synthetic user A reads invoice B in sandbox → confirmed critical **cross-tenant data authorization flaw** under the problem's risk rubric.

**Required fixes:** trusted principal→tenant mapping; resource-level authorization; tenant-scoped repository queries; check caches, export workers, and download paths; add negative tests. Never close by lowering severity to Low or adding `@SuppressWarnings`.

### 36.5. Scenario SAST-08: Potentially Not Applicable

Dynamic SQL resides in a test utility excluded from main artifacts and production releases. Reviewers must inspect **build packaging, classpath, invocation paths, CI/test environments, and policy objectives**. If truly absent from production exposure and policy allows excluding it, mark N/A for production claims—**while recognizing test environments still need protection**.

### 36.6. Scenario SAST-10: Insufficient Scanner Visibility

Scanning the Invoice API does not see worker code in a separate repository; SAST reports no end-to-end BOLA. Reviewers link the DFD: request→queue→worker→DB→storage→download, record an assurance gap, and require cross-service authorization tests, broker ACLs, trusted job identities, and effective DB permissions.

### 36.7. Separating Dispositions and Remediation

| Finding | Triage status | Risk/treatment | Closure requirement |
| --- | --- | --- | --- |
| SAST-01 | CONFIRMED | Fix parameterization and check tenant scope. | Code+scan+negative tests+runtime artifact. |
| SAST-02 | CONFIRMED if sandbox reproduces | Prioritize per Confidential cross-tenant exposure. | End-to-end access tests across all paths. |
| SAST-03 | PENDING_CONTEXT | Template escaping/DOM behavior needs verification. | Context-appropriate output tests. |
| SAST-04 | PENDING_EGRESS | Allowlist+redirect+egress risk controls. | Authorized destination tests. |
| SAST-05 | PENDING_PATH | Server-owned ID/path validation. | Traversal/symlink/authorization tests. |
| SAST-06 | PENDING_SECRET_VALIDATION | Masked token handling; revoke if active. | Secret lifecycle + artifact/history review. |
| SAST-07 | PENDING_LOG_REVIEW | Redaction, access/retention. | Canary log and source-health tests. |
| SAST-08 | N/A only with evidence | Test code scope + policy decision. | Packaging/commit refs + reviewer. |
| SAST-09 | SCA_APPLICABILITY_PENDING | Verify fixed advisory/deploy. | SBOM, exact digest, runtime readback. |
| SAST-10 | ASSURANCE_GAP | Cross-service AuthZ review. | Worker/DB/storage integration tests. |

### 36.8. Release Decision

With two modules unscanned and missing negative tests on confirmed cross-tenant risks, **there is insufficient basis to declare the release “security scan passed.”** Policy should issue a release blocker/conditional decision under proper authority. Missing scanner coverage and confirmed authorization flaws must be recorded as **two distinct finding types**, not masked by one overall percentage.

### 36.9. Closing by Evidence, Not Shrinking Row Counts

Post-remediation, assessors need exact source/commits, SAST configs/statuses, code diffs, tests, artifact digests, and runtime evidence. If raw counts fall from 46 to 10 mostly via exclusions, conclusions haven't improved. If 10 findings remain where 9 are confirmed FP/N-A and 1 is an open critical issue, **that single critical issue drives risk**.

## 37. Claim–Argument–Evidence (CAE) for Scan Reviews

### Sample Claim

> “For Java/Spring modules and deployed release R within Invoice SaaS scope, static scans executed completely under the baseline ruleset; findings affecting critical security requirements were triaged with evidence, confirmed issues were remediated or governed under risk policy, and fixes were verified via scans, negative tests, and matching runtime provenance.”

### Argument

1. **Scope verified:** repositories, modules, languages, commits, artifacts, and environments have explicit identities.
2. **Scanner health:** tools/rulesets/versions, parsing/build context, exclusions, and partial failures verified.
3. **Finding validity:** sources/sinks, control flows, trust boundaries, reachable assets, and dispositions have technical rationales.
4. **Risk prioritization:** business impact/tenant/data classification evaluated beyond tool severity.
5. **Treatment:** fixes, exceptions, or no-action carry owners/risk authority and time bounds.
6. **Verification:** security negative/functional tests and rescans on exact source; deployed versions read back.
7. **Residual risk/unknowns:** gaps, unassessed paths, and limitations transparently reported.

### CAE Evidence Matrix

| Assertion | Recommended evidence | Common limitations |
| --- | --- | --- |
| Scan matches release. | Commit SHA, job/run ID, tool and config, artifact digest. | Merge/deploy may use different commit. |
| Rule coverage matches scope. | Enabled rule list, benchmark canaries, exclusion/config diffs. | Business logic cannot be inferred from rulesets alone. |
| Findings triaged accurately. | Reviewer rationales, code/data-flow refs, tests, disposition records. | Human error and unknown paths can still exist. |
| High-impact risks addressed. | Threat/control maps, fixes, policies, negative tests. | Runtime bypasses and third-party systems out of scope. |
| FP/N-A accurate. | Source/flow/packaging proofs and approvals. | Code edits can stale prior rationales. |
| Fix effective. | Source diffs, rescans, approved builds, runtime digests, observed tests. | One region/replica might still run an old build. |
| Assurance monitored. | Source health, regressions, reopened findings, exception expiries. | Zero detected incidents does not prove zero incidents. |

### Contradictory Evidence

A scan report for commit C and green CI PASS can be refuted by a runtime artifact built from commit D, or by a scan config excluding a new module. A SQLi finding marked Fixed while another code path still concatenates input is contradictory evidence. Reviewers must **log the discrepancy and re-evaluate the claim**, never cherry-picking favorable screenshots.

## 38. Evidence Quality, Provenance, and Access Control Over Scan Results

Raw scan reports can reveal **source snippets, file paths, API routes, dependency versions, detected secrets, and unpatched flaw details**. Thus they serve both as assurance evidence and sensitive assets needing protection.

### Evidence Attributes to Inspect

| Quality | Assessment question |
| --- | --- |
| **Relevance** | Does the report directly substantiate the requirement, finding, asset, and claim? |
| **Completeness** | Were all required modules/paths/rulesets analyzed? |
| **Accuracy** | Do triage rationales reflect actual code/data flows and runtime context? |
| **Freshness** | Did scans/tests run after the latest relevant commit or change? |
| **Integrity** | Can tampering, editing, or deletion after collection be detected? |
| **Provenance** | Are scanner tool/version/config, build, actor, source commit, and timestamp clear? |
| **Repeatability** | Can someone else rerun under equivalent config/scope? |
| **Independence** | Do critical findings have reviewer/test evidence independent of the patch author? |
| **Traceability** | Traceable bidirectionally from threat→finding→fix→test→deployment? |
| **Limitations** | Are unknown paths, unsupported languages, false negatives, and exclusions disclosed? |

### Protecting Raw Reports and Triage Notes

- Store reports in systems with role-, project-, and sensitivity-based access controls.
- Put only masked credential indicators in tickets; raw secrets belong in dedicated secure handling workflows.
- Never publish raw scan reports containing source snippets/confidential configs to public dashboards.
- Record source/report hashes or immutable references when audit retention requires integrity checks.
- Store versioned triage decisions and code-context refs; prevent un-audited status edits.
- Set retention periods for findings and personal data aligned with purpose and obligations.
- Audit how third-party scanner/SaaS providers handle source code, telemetry, and secrets under contract.

### Checksums Do Not Prove Scanner Accuracy

A checksum shows a report stayed unchanged **after export**, not that the scanner covered all source or lacked engine bugs. Combine **scan health, scope reconciliation, and security benchmark tests**.

## 39. YAML Template for a Finding Review Decision

This template uses hypothetical IDs/versions—**not lesson metadata or real test results**. It demonstrates linking a static finding to security requirements, accountability, and closure conditions.

~~~yaml
schema_version: "1.0"
record_type: "static_scan_finding_review"
finding_id: "SAST-INV-028"
status: "ILLUSTRATIVE_PENDING_RETEST"
scan:
  tool: "ExampleJavaAnalyzer"
  version: "illustrative"
  ruleset: "approved-application-security-baseline"
  run_id: "scan-example-2026-11"
  repository: "invoice-saas"
  commit: "EXAMPLE_COMMIT_SHA"
  artifact_digest: "PENDING_BUILD_PROVENANCE"
  source_complete: "TO_BE_VERIFIED"
  executed_at: "2026-11-28T02:00:00Z"
finding:
  rule_id: "JAVA-UNSAFE-SQL-CONCAT"
  fingerprint: "illustrative-fingerprint"
  file: "src/main/java/example/InvoiceQueryService.java"
  code_path:
    source: "HTTP query parameter"
    sink: "JDBC Statement.executeQuery"
    sanitizer: "NONE_OBSERVED_IN_EXAMPLE"
  raw_severity: "HIGH"
  raw_confidence: "MEDIUM"
  disposition: "CONFIRMED_IN_EXAMPLE"
scope:
  service: "invoice-api"
  environment: "production"
  data_classification: "Confidential"
  tenant_scope: "multi-tenant-shared"
  asset_owner: "Invoice Application Team"
security_context:
  threats:
    - "TH-INJ-01"
  requirements:
    - "REQ-INJ-01"
  expected_outcome: >
    Untrusted values must not alter SQL syntax, and
    the query must remain tenant-scoped.
  risk:
    level: "TO_BE_APPROVED_WITH_RUBRIC"
    uncertainty:
      - "Production reachability pending"
review:
  technical_rationale: >
    Untrusted request value is concatenated into a query
    that is executed using a JDBC Statement.
  owner_role: "Application Security Engineer"
  reviewer_role: "Security Assurance Reviewer"
  reviewed_at: "NOT_REVIEWED_IN_REAL_SYSTEM"
remediation:
  plan: "Bind SQL values and enforce verified tenant scope"
  code_change: "PENDING"
  tests:
    - "SA-T08"
    - "SA-T10"
  effective_runtime_version: "NOT_VERIFIED"
verification:
  rescan: "NOT_RUN"
  negative_tests: "NOT_RUN"
  deployment_readback: "NOT_RUN"
  evidence_refs: []
  conclusion: "NOT_VERIFIED"
reopen_triggers:
  - "query-path-change"
  - "scanner-ruleset-change"
  - "new-repository-consumer"
  - "affected-runtime-asset-added"
~~~

### How to Read This

The record illustrates confirming a coding issue while all real verification fields remain **NOT_RUN/NOT_VERIFIED**. Never read `ILLUSTRATIVE_PENDING_RETEST` as production-fixed; illustrative data never serves as compliance evidence.

### Review Record Lifecycle

After every significant source change, re-verify affected code paths and applicability. An FP disposition from release R may fail when a helper becomes a public API in release R+1. Thus status/owner/expiry and links to exact commits outweigh static “safe” comments.

## 40. KPI/KRI/KCI for Scan Reviews

Metrics should expose **risk, triage quality, coverage, and evidence provenance**, not just optimize finding counts.

| Metric ID | Definition or method | Limitation |
| --- | --- | --- |
| **SA-M01 Scan scope coverage** | Required modules/paths with valid scans / independently known required scope. | Tool-known paths alone are an insufficient denominator. |
| **SA-M02 Scan health** | Required scan jobs succeeding, non-partial, with valid reports / required jobs. | Successful execution does not prove rule coverage. |
| **SA-M03 Rule baseline adherence** | Projects running effective approved rulesets / projects needing baselines. | Must check config drift and custom rules. |
| **SA-M04 Finding triage coverage** | In-scope material findings with reviewed dispositions/evidence / findings needing triage. | Completed triage does not guarantee accurate verdicts. |
| **SA-M05 Triage lead time** | Time from finding first seen to reviewed verdict, by priority. | Do not let averages mask high-risk backlogs. |
| **SA-M06 Confirmed open issues** | Distinct open confirmed issues by criticality, exposure, age. | Deduplication may err; do not just count rows. |
| **SA-M07 False-positive proportion** | Reviewed findings concluded FP / reviewed findings in cohort. | Cannot infer precision directly if sample is unrepresentative. |
| **SA-M08 Needs-investigation age** | Count/age of inconclusive issues by potential impact. | Unknown does not automatically mean Low. |
| **SA-M09 Suppression governance** | Active suppressions with rationale/owner/expiry and reviews / required suppressions. | Having waivers ≠ security PASS. |
| **SA-M10 Risk-based remediation time** | Time from first confirmed to verified fixed, by risk tier. | Never use ticket close time instead of verification. |
| **SA-M11 Verification coverage** | Fixed issues with rescan + required negative tests + artifact evidence / issues due. | Test scope may miss paths. |
| **SA-M12 Reopen/regression rate** | Verified issues reappearing by cohort/version. | Rule model updates can create false “new” entries. |
| **SA-M13 Baseline aging** | Open known debt by severity, owner, and overdue threshold. | PR no-new gates do not erase debt. |
| **SA-M14 Cross-tool agreement** | Confirmed cases evidenced across SAST/SCA/DAST/reviews by type. | Tools are neither independent nor measuring identical issues. |
| **SA-M15 Scanner sensitivity checks** | Seeded/benchmark cases detected / expected cases in tested rule scope. | Does not prove detection of all real vulnerabilities. |
| **SA-M16 Evidence freshness** | Critical findings with evidence on current relevant commits/releases. | “Last scanned” differs from “deployed fixed.” |
| **SA-M17 Runtime fix alignment** | Target deployments running verified fixed artifacts / independently identified affected deployments. | Ephemeral/legacy assets need separate inventories. |
| **SA-M18 Collector/report completeness** | Expected scan reports ingested with valid schemas/health / expected reports. | Raw counts are insufficient if policies change. |

### Denominators and Timeframes Must Stay Transparent

If a repository has 20 in-scope modules and the scanner ran properly on 17, **module scan coverage = 17/20**, not 17/17. Yet even 17/20 does not tell whether the ruleset covers critical security requirements.

### Evaluating Scanner Performance

**Precision** reflects the proportion of truly accurate alerts among evaluated findings; **recall/sensitivity** reflects the fraction of actual issues found within a ground-truth population. You cannot infer recall from backlog false-positive proportions or zero-issue scans. Relative comparisons require **labeled benchmarks/controlled test cases** with disclosed bias/limitations.

### Critical Gates Matter More Than Averages

A dashboard showing “98% findings resolved” can still harbor a confirmed cross-tenant authorization flaw. **Risk decisions must inspect critical assets and blockers**, never averaging away serious findings.

## 41. RACI and Separation of Review Duties

| Role | Responsibility |
| --- | --- |
| **Application developer** | Understands code paths, verifies coding behavior, writes fixes and unit/integration tests. |
| **Application/service owner** | Ownership, exposure, security requirements, due dates, and deployment. |
| **Security reviewer/AppSec** | Analyzes rules, data flows, false positives, risk rationales, and fix patterns. |
| **SAST/scanner platform owner** | Rulesets, scanner health, integrations, coverage, benchmarking, data retention. |
| **Architect/threat model owner** | Trust boundaries, cross-service paths, business authorization, and design reviews. |
| **Platform/IAM/data owners** | Effective runtime controls, service identities, databases, and storage evidence. |
| **Vulnerability management lead** | Backlogs, SLAs, prioritization, exceptions, remediation verification. |
| **Security assurance assessor** | Independent challenge, evidence quality, conclusion scope, retest assessment. |
| **Business/risk owner** | Decides residual risk/waivers within authority and obligations. |
| **Release/change owner** | CI gates, release scope, approvals, deployment/provenance, and rollbacks. |

### Illustrative RACI

**R** = Responsible; **A** = Accountable; **C** = Consulted; **I** = Informed.

| Activity | Dev/App | AppSec | Scanner owner | Assurance | Risk owner |
| --- | :---: | :---: | :---: | :---: | :---: |
| Rule baseline and scan completeness | C | R | **A/R** | C | I |
| Code/source–sink tracing | R | **A/R** | C | C | I |
| FP/N-A decisions for high-impact findings | R | **A/R** | C | C | I |
| Remediation code, tests, and deploy | **A/R** | C | I | C | I |
| Independent evidence/retest assessment | C | R | C | **A/R** | I |
| Risk acceptance/exceptions | C | C | I | C | **A/R** |

Small teams may combine roles, yet high-impact issues warrant **independent assessment and separation of duties**. Patch authors should not self-declare all production risks resolved without verification.

## 42. Managing Exceptions and Residual Risk

Immediate fixes may be blocked by vendor limits, major framework upgrades, legacy workflows, or operational constraints. **Time-bound exceptions** govern risk—they are not false-positive labels.

### Mandatory Exception Fields

1. Finding/threat/requirement ID and affected assets/releases.
2. Technical root cause and applicability evidence.
3. Attacker prerequisites, exposure, data/tenant/business impact.
4. Current controls and effectiveness evidence—not mere design intent.
5. Proposed compensating controls, tests, and known bypasses.
6. Owner, remediation timeline, and trackable milestones.
7. Authorized risk owner and grant/expiry dates.
8. Re-review triggers: incidents, exposed routes, new exploits, dependency/ruleset updates.
9. Verification of regulatory/contractual constraints.
10. Criteria to close the exception after fix and retest.

### Decisions Never to Confuse

| Decision | Meaning |
| --- | --- |
| **FP** | Detector did not apply accurately to proven code/context. |
| **Not applicable** | Finding falls outside claimed asset/artifact/scope with proof. |
| **Compensating mitigation** | Risk reduced by another tested control; underlying flaw may remain. |
| **Risk accepted** | Residual risk approved for a defined timeframe/scope. |
| **Fixed and verified** | Requirement met on tested paths/releases; evidenced. |

### Exceptions Do Not Waive External Obligations

An internal waiver does not override contracts, laws, or mandatory standards. When security requirements forbid exceptions, escalate through governance rather than using “business approved” to drop controls.

### When Must Findings Reopen?

SAST rule shifts, internal paths becoming public, single-tenant assets turning multi-tenant, failed controls, or expired exceptions can all invalidate prior verdicts. Record reopen triggers in the finding register.

## 43. Continuous Review: Updating Findings When Code and Risk Evolve

A scan is valid for its **source snapshot and ruleset**, not as perpetual certification. Services, dependencies, identities, and business flows can shift right after review.

### Reassessment Triggers

- New endpoints, GraphQL operations, gRPC methods, WebSockets, or event consumers.
- Code refactors or edits to shared helpers, input validation, parsers, authorization, or DB queries.
- Upgrades to frameworks/JDKs, security libraries, serialization packages, or base images.
- Features moving from internal to Internet-facing, or adding tenant tiers/sensitive data types.
- Changes to middleware, identity trust, role mapping, KMS/secret delivery, or cloud policies.
- Changes to SAST rulesets/tool versions/suppressions/scanner scope.
- Triaged false positives gaining new call sites or output contexts.
- New vulnerability research, incidents, pentest findings, or reopened issues.
- Scan/report sources going offline, losing coverage, or failing schema ingestion.
- Verified fixes rolled back or runtime deployments diverging from approved builds.

### Continuous Assurance Loop

~~~mermaid
flowchart TD
    A["Approved code and security baseline"] --> B["Source / dependency / design changes"]
    B --> C["Scan with expected scope and rules"]
    C --> D{"Scan quality complete?"}
    D -- "No" --> E["Coverage / tool health issue"]
    E --> C
    D -- "Yes" --> F["Fingerprint and triage findings"]
    F --> G["Risk, owner, fix or exception"]
    G --> H["Secure remediation and tests"]
    H --> I["Deploy approved artifact"]
    I --> J{"Security requirement verified?"}
    J -- "No / unknown" --> G
    J -- "Yes" --> K["Time-scoped assurance record"]
    K --> L["Monitor runtime, drift and incident feedback"]
    L --> B
~~~

### Using Automation Appropriately

Automation attaches scans to PRs, suggests reviewers, diffs ruleset hashes, flags new suppressions, files change requests, and links issues→commits→tests. However, **machine-generated dispositions** cannot replace risk owners/technical reviewers on complex flows. Auto-dismissals need explicit criteria, sampled audits, audit trails, and reopen logic.

### Measuring Two-Way Traceability

From a threat like **cross-tenant export**, trace down to SAST checks (or documented scanner gaps) and security integration tests. From a scanner rule, trace up to **which requirement/security objective** it serves. Unlinked items lacking tests or impacted assets must surface as **coverage gaps**, not zero risk.

## 44. Anti-Patterns in Scan Reviews

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| **Scan completed = secure** | Misses false negatives and missing coverage. | Scope health, threat reviews, and tests. |
| **No findings = safe** | Disabled scanners or unsupported code keep dashboards green. | Canary tests and config/source completeness. |
| **Severity = risk** | Ignores business impact, tenant exposure, and confidence. | Risk-based triage by asset/threat. |
| **All findings are vulnerabilities** | Wastes effort on FP/N-A and erodes trust. | Evidence-backed technical dispositions. |
| **All findings are scanner noise** | Misses critical confirmed issues. | Source–sink reviews, independent checks. |
| **FP because authenticated** | Authenticated malicious users can still exploit BOLA/injection. | Attacker capability/authorization analysis. |
| **FP because WAF exists** | WAFs can be bypassed or sit off-path. | Effective control tests and residual risk. |
| **One-click suppression** | Masks new issues with zero ownership/expiry. | Narrow suppressions with audits. |
| **Baseline hides all debt** | PRs pass green while critical backlogs linger. | Separate new findings from total risk inventory. |
| **File:line as stable ID** | Refactors create fake new/closed churn. | Fingerprints + context + history. |
| **Duplicate = no problem** | Grouping masks high-impact call sites. | Preserve every affected resource path. |
| **Scan only changed lines** | Cross-module source→sink or dependency shifts missed. | Full baselines and targeted semantic tests. |
| **SAST replaces AuthZ review** | Business object/tenant rules missed. | Threat modeling and cross-tenant tests. |
| **SAST replaces SCA** | Vulnerable transitive packages unaddressed. | SBOM/deployed artifact analysis. |
| **SAST replaces DAST/runtime** | Effective permissions, routes, configs unverified. | Complementary controls/tests. |
| **PR merged = fixed** | Production pods still run old image digests. | Runtime release provenance and readback. |
| **Finding vanished = fixed** | Rules/scopes disabled, parsing failed. | Scan delta analysis and retests. |
| **Ticket closed = retested** | Zero observed security outcomes. | Verification states and independent evidence. |
| **Exception = PASS** | Risk accepted yet unsafe behavior stays. | Report statuses/risks separately. |
| **Copy secrets into tickets** | Expands exposure and breaks retention. | Mask/redact, revoke/rotate workflows. |
| **One global security score** | High-impact cross-tenant flaws hidden by averages. | Stratified metrics, critical gates. |
| **No owner for unknowns** | Findings stall indefinitely undecided. | Triage owners, deadlines, risk escalation. |

### Seven Phrases That Should Prompt Reviewer Pushback

1. “This rule always false-alarms, just ignore it.”
2. “The app uses MFA, so injection is impossible.”
3. “All baseline issues are accepted.”
4. “We only need to fix code, no deploy/retest needed.”
5. “SAST didn't flag it so the bug doesn't exist.”
6. “No production alerts fired, so the finding isn't exploitable.”
7. “Lower severity to Low so the pipeline passes.”

None of these proves or disproves a flaw; they **lack arguments/evidence** to decide.

## 45. Static Scan Reviewer Checklist

Use as an inspection guide, not a rubber-stamp checklist signed without reading code.

1. **Identity:** did the scan cover the exact repository, branch, commit, build, and environment?
2. **Run health:** did the scanner finish cleanly without timeouts/partials, with complete output ingestion?
3. **Tool/rules:** are versions, security rule categories, precision, configs, exclusions, and suppressions clear?
4. **Scope:** were critical modules, languages, generated code, and cross-repo paths handled appropriately?
5. **Baseline:** are new/existing/reopened/removed-by-scope-change separated?
6. **Fingerprint:** does correlation track rule/source/sink/symbol rather than line numbers alone?
7. **Finding metadata:** are sources, sinks, data flows, and rule semantics sufficient?
8. **Attacker model:** who controls the input, with what prerequisites/privileges?
9. **Trust boundary:** which boundaries does data cross, and where are controls enforced?
10. **Sanitization:** right for the sink/context rather than superficial validation?
11. **Authentication:** is login confused with resource/action authorization?
12. **Tenant context:** were object/tenant ownership and async/export paths inspected?
13. **Applicability:** does the source code live inside the built/deployed artifact?
14. **True/false positive:** is the rationale verified by code/tests/evidence?
15. **Duplicates:** are root causes grouped while retaining all affected paths?
16. **False-negative scope:** which business invariants lack rule coverage?
17. **Severity/risk:** were business data, blast radius, exploitability, and effective controls weighed?
18. **SCA/secrets/IaC:** do issues require evidence from other scan types?
19. **Owner:** are service owners, code owners, AppSec, and risk owners clear?
20. **Remediation:** do code/design fixes address source→sink and root causes?
21. **Security tests:** are there negative tests with expected/observed outcomes?
22. **Functional tests:** did fixes avoid regressions or breaking changes?
23. **Runtime:** are source fixes bound to exact artifacts/releases/digests/regions?
24. **Scan delta:** did issues vanish due to fixes or tool/rule/exclusion changes?
25. **Suppressions:** narrow, reviewed, owned, expiring, never silent bypasses?
26. **Exceptions:** risk approvals, interim controls, deadlines, legal/contract scope?
27. **Evidence:** provenance, integrity, recency, relevant time/scope, and retention?
28. **Privacy:** do scan reports/tickets avoid raw secrets and PII?
29. **Telemetry:** do security logs/source health support conclusions in the period?
30. **Conclusion:** states PASS/PARTIAL/FAIL/UNKNOWN/N-A, limitations, critical open findings, and next actions?

### Checklist Results Must Carry Explicit Statuses

For each high-risk control, record **PASS, FAIL, PARTIAL, UNKNOWN, or N/A with rationale**, evidence refs, owner, and deadline. An **UNKNOWN** module from a scanner error must never count as “0 findings.”

## 46. Scenario Exercises and Solution Hints

### Exercise A — Dashboard Shows 0 Findings After Refactor

The prior release had 12 findings; the new release shows 0. An engineer discovers the scan job no longer includes the new service folder.

**Hint:** This is a **scan coverage failure**, not evidence of fixed vulnerabilities. Compare tool configs/paths, rerun full scans, and check old findings by fingerprint/commit.

### Exercise B — SQL Injection Report in Production Code

An HTTP query parameter is concatenated into a SQL string passed to `Statement.executeQuery`. The developer argues users must log in first.

**Hint:** AuthN does not replace SQL syntax safety. Check attacker capability, source→sink, parameter binding, DB roles, and tenant scope; write targeted negative tests. Assess risk by data/entry point, never auto-FP.

### Exercise C — SAST Reports XSS in Template

The tool flags raw output while the framework autoescapes in HTML text context. The same data also feeds another JavaScript template.

**Hint:** Classify **per sink/output context**; autoescaping in text nodes may make one warning FP, while JS context needs separate verification. Never suppress the whole file.

### Exercise D — Library Has CVE per SCA Yet Absent at Runtime

A test-only package appears in the manifest; the production artifact omits the package per verified SBOM/digest.

**Hint:** Applicability proof justifies production N/A, yet review test/CI exposure and source scan scope; never delete findings solely because a team says “test only.”

### Exercise E — Missing Authorization Missed by Scanner

User A reads invoice B via an authenticated endpoint. Full-repo SAST stays clean.

**Hint:** This is a **false negative/coverage limitation** regarding business authorization requirements. Record the confirmed issue from tests, add object-level AuthZ, custom rules or cross-tenant tests, and inspect sibling paths.

### Exercise F — SSRF Rule with WAF

The application accepts tenant-supplied callback URLs and calls them from the server HTTP client. The team says the WAF filters all requests so it's FP.

**Hint:** Inbound WAFs do not enforce outbound destination policies. Review allowed endpoints, redirects, DNS/network egress, internal reachability, and callback contracts; test in sandbox and assess real controls.

### Exercise G — Secret Deleted from HEAD

A production API key existed in old commits; latest source uses a secret manager. The ticket closed without rotation.

**Hint:** Deleting from HEAD does not revoke credentials. Investigate exposure breadth, revoke/rotate and verify effective denial, check artifacts/history, and protect evidence.

### Exercise H — Duplicate Warnings Under Same Rule

A query-formatting helper produces 20 warnings across 20 endpoints, where one endpoint holds Restricted data and 19 hold internal reports.

**Hint:** Group for a shared root-cause fix while preserving **20 affected paths** and stratifying risk by exposure/impact; retest all relevant paths without masking the Restricted endpoint.

### Exercise I — CI Reports No New High While Old Critical Remains

No new findings appear in the PR, yet a confirmed Critical issue has persisted in production for months.

**Hint:** New-code gate PASS ≠ total risk PASS. Report debt aging, owners, interim controls, and risk owner decisions; enforce matching release policies.

### Exercise J — Security Fix Rolled Back

After deploying a parser fix, app errors force rolling back to the prior image to restore availability.

**Hint:** Reclassify findings by **actual deployed digest**; security risk may have returned. Record rollback/risk/containment and retest when a new fix deploys; never leave the ticket at `VERIFIED_FIXED`.

### Exercise K — Scanner Severity Medium, Actual Risk High

A missing-validation warning in an export API is rated Medium, yet the API handles millions of multi-tenant Confidential records.

**Hint:** Risk-based reviews raise priority based on impact, attacker prerequisites, and data/tenant scope; verify authz/controls/tests rather than trusting tool categories blindly.

### Exercise L — Prior False-Positive Disposition No Longer Holds

A method previously fed only by internal trusted enums is now called from a public API with user-controlled strings. FP suppression remains active.

**Hint:** Reopen when trust boundaries/callers change, trace new source→sink paths, remove/narrow suppression, and add regression tests.

### Exercise M — Miscalculating Precision/Recall

A team claims “10% false-positive rate means 90% recall” after inspecting only 100 scanner alerts.

**Hint:** FP proportion in reported alerts cannot yield recall; recall requires knowing real flaws missed by the scanner in a ground-truth population. Use controlled fixtures/independent reviews with stated limitations.

### Exercise N — Findings Vanish Alongside Ruleset Change

Before release, security policy swaps rulesets, dropping warnings from 100 to 5 with zero code edits.

**Hint:** Inspect rule/config deltas, excluded modules, and baseline mappings; never call vanished warnings Fixed. Evaluate material control coverage and risk decisions.

### Exercise O — SAST Reports Fix Yet Worker Still Has BOLA

The API now uses tenant-scoped repositories, yet queue messages still let the worker read other tenants' invoices because the worker trusts producer-sent `tenantId`.

**Hint:** Fixing one layer is insufficient. Evaluate **cross-service trust/authorization**, broker permissions, server-owned job binding, worker DB permissions, and end-to-end negative tests.

### Exercise P — Report Contains Real Token-Like Strings

The tool captures a source snippet holding a credential and uploads it to a widely readable ticketing system.

**Hint:** This may be an **evidence-handling incident** alongside a code secret finding. Restrict access/assess exposure, revoke/rotate if live, redact reports, and fix scanner export policies.

## 47. Conclusion

**Reviewing scan results** in **Static analysis** is more than sorting Critical/High/Medium/Low lists. It verifies **scan validity**, analyzes source–sink/control flows, determines **applicability and dispositions** on real code, separates tool severity from business risk, manages ownership, remediation, exceptions, and re-verifies against **exact artifacts/runtime**.

In **SECURITY_SECURITY_ASSURANCE**, every significant finding must trace to **threats or security requirements, affected assets, risk assessments, controls, expected/observed tests, evidence, and residual risk**. SAST catches important flaws yet never replaces **SCA, IaC, threat modeling, business authorization reviews, integration tests, and runtime assurance**; silence from scanners does not prove zero vulnerabilities.

An accountable conclusion states **commit, ruleset, modules, asset/release/environment, scan validity, triage decisions, confirmed issues, unknowns, suppressions, exceptions, verification outcomes, and assessment period**. When reports are incomplete or fixes lack deployed/tested proof, mark **PARTIAL/UNKNOWN/PENDING**—never turn green prematurely. **The ultimate goal is turning static analysis results into evidence-backed decisions, verified fixes, and a continuous assurance program adapting as the system evolves.**
