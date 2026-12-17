# Evaluating Custom Rules, Explainability, and Evidence Quality

## Lesson objectives

Two tools can both attach the label **SQL injection**, **XSS**, or **SSRF**, yet deliver wildly different result quality. One tool spots suspicious lines without showing where data came from; another traces a source → sink path; a dynamic scanner captures requests/responses yet cannot pinpoint the responsible code. When choosing tools, the question is not just **“does it detect it?”**, but **“can we express application-specific rules, can triagers understand and verify why an alert fired, and is the evidence sufficient to decide on a fix?”**

This lesson belongs to the **Tool Selection** chapter of the **DEVSECOPS_SAST_DAST** module. The module's goal is distinguishing static **SAST** from dynamic **DAST**, choosing appropriate techniques to find flaws in source code and running apps, reading/verifying results, handling false positives, and integrating **Semgrep, CodeQL, and OWASP ZAP** into CI/CD.

This lesson focuses on **three tool-evaluation axes**:

1. **Custom rules:** how far can the team express domain-specific policies via patterns, dataflow queries, or HTTP/runtime checks?
2. **Explainability:** does each finding clarify the rule, location, conditions, data path, and limits of the conclusion?
3. **Evidence quality:** is raw data specific enough, version-bound, reproducible, secret-free, and supportive of triage/retesting?

Upon completion, you can:

- Choose **SAST or DAST** based on the observed artifact and hypothesis to test, without forcing tools outside their scope.
- Write a **rule specification** covering purpose, source/sink/conditions, negative cases, expected severity, and limitations.
- Draft **Semgrep** rules based on code structure and taint logic; know when to use **CodeQL** path queries or **ZAP** scripts/add-ons.
- Design **positive/negative/edge test suites** and evaluate **precision, recall, false positives, and false negatives** with valid denominators.
- Audit **evidence provenance and completeness**: file/line/commit/source–sink or URL/method/role/request/response.
- Use a practical pilot scorecard, select tools per use case, and estimate custom-rule maintenance cost.
- Operationalize custom rules in CI/CD with rule testing, reviews, versioning, suppressions, quality gates, and rollback plans.

## 1. Three evaluation axes that cannot substitute for one another

A rule might **detect the exact right code construct** while generating hundreds of untriagable alerts. A ZAP alert might include crystal-clear requests/responses while lacking **authorization and root-cause context**. A CodeQL query might model interprocedural dataflow yet fail to recognize a proprietary internal wrapper.

| Axis | Core question | Evaluation evidence |
| --- | --- | --- |
| **Customizability** | Can custom security conditions be expressed without excessive noise? | Rules/queries/scripts, positive/negative tests, framework modeling capability |
| **Explainability** | Do developers know **exactly why** the result appeared? | Rule ID, location, source/sink, trace, request/response, missing conditions |
| **Evidence quality** | Is there enough basis to reproduce, classify, fix, and retest? | Commit/deploy, scope, role, proof, sanitizer/guard, artifacts, status |

They interact yet remain distinct:

- An **easy-to-write** custom rule is not automatically **accurate** or **well-explained**.
- A **long** path trace does not prove exploitability; intermediate steps may be static-model artifacts.
- Differing DAST responses **do not automatically confirm a flaw**; gateways, caches, app errors, or sessions may cause them.
- A rule yielding low false positives on a **hand-picked test suite** may not scale to large, multi-framework repositories.

**Principle:** evaluate **finding the right problem**, **strength of proof**, and **downstream triage cost** together.

## 2. Start from the security question, not the scanner name

Specify what must be verified before picking an engine:

| System need | Ideal evidence | Suitable tool direction |
| --- | --- | --- |
| Ban an unsafe API in JavaScript | AST match at call site, location, and rule ID | Semgrep structural rule or CodeQL AST query |
| Trace request parameter through services to SQL sink | Dataflow source → propagation → sink and guards | CodeQL path query or Semgrep taint when engine/rule fits |
| Verify authorization middleware actually protects operations | Principal/role/object tests and side effects | API integration tests and DAST/HTTP observation |
| Session cookie missing proper flags at final proxy | Actual headers on target deployment | ZAP passive/HTTP assertions |
| Check secret configs in code | File, line, pattern, and handling policy | SAST/secret scanning with proper verification |
| Check whether API returns unauthorized fields | Role-scoped request/response and DTO serializer | DAST/API tests + SAST review of serializer |
| Enforce custom policy on an HTTP response | Passive rule on messages or contract test | ZAP passive scan script/add-on, API test |
| Spot outbound requests to forbidden URLs post-redirect | Actual destination, egress log, mock state | Network integration test + controlled DAST |

**Do not judge Semgrep/CodeQL weak for lacking runtime requests/responses**, nor judge ZAP weak for not naming the exact Java source line. That reflects the differing **units of observation** between SAST and DAST.

### Evidence-based selection flowchart

~~~mermaid
flowchart TD
    A["What needs verification?"] --> B{"Is the condition in code or runtime behavior?"}
    B -->|Code, structure, or dataflow| C{"Pattern only or dataflow trace?"}
    C -->|Pattern/structure| D["Semgrep pattern or CodeQL AST"]
    C -->|Interprocedural/source-sink| E["CodeQL path query / suitable Semgrep taint"]
    B -->|HTTP/session/gateway/response| F["ZAP + API/browser tests"]
    D --> G["Test rule and explainability"]
    E --> G
    F --> H["Right deploy/role/coverage and side effects?"]
    G --> I["Triage and evidence rubric"]
    H --> I
    I --> J["Pilot, measure quality, and select"]
~~~

## 3. A good custom rule starts with a testable specification

Before writing YAML, QL, or scripts, write a **rule specification**. Otherwise authors optimize for one obvious example and trigger dozens of false positives in real codebases.

~~~yaml
rule_specification:
  id: "org.javascript.untrusted-html-rendering"
  purpose: "Find external data paths reaching HTML parsing sinks"
  category: "potential-dom-xss"
  target_languages: ["javascript", "typescript"]
  target_frameworks: ["browser-dom"]
  source_model:
    - "location.search"
    - "URLSearchParams from user-controlled URLs"
  sink_model:
    - "element.innerHTML"
    - "element.insertAdjacentHTML"
  accepted_controls:
    - "Use textContent when only displaying plain text"
    - "Context-verified rich-HTML sanitizer"
  expected_true_cases:
    - "Uncontrolled URL input assigned to innerHTML"
  expected_false_cases:
    - "Developer-authored constant HTML"
    - "Input routed to textContent"
  severity_policy: "Determined by triage team based on real impact"
  test_owner: "frontend-security"
  review_cycle: "On framework/ruleset changes and on schedule"
~~~

This is an **internal specification YAML**, not a Semgrep, CodeQL, or ZAP configuration. Fields under `accepted_controls` are **control hypotheses** to test; naming a function `sanitize()` does not make input safe.

### Specification checklist

1. **Threat:** what risk class is targeted and what impact must be prevented?
2. **Scope:** which languages, frameworks, API versions, endpoints, and deployments?
3. **Trust sources:** what trust level do client inputs, queues, databases, or configs hold?
4. **Sensitive sinks:** which APIs actually turn data into commands/queries/HTML/URLs/file paths?
5. **Controls:** are parameterization, output encoding, authorization, and schema validation context-appropriate?
6. **Non-reporting cases:** tests, generated code, constants, verified wrappers?
7. **Triage semantics:** is a finding a review signal or strong enough to block merges?
8. **Coverage:** must the rule track data across helpers, aliases, async callbacks, or framework extensions?
9. **Ownership:** owner, versioning, test suite, and false-positive fix SLA?
10. **Output evidence:** required file/line, path, request/response, role, and reproduction steps?

A solid rule specification enables comparing **the exact same task** across solutions rather than turning benchmarks into an alert-counting contest.

## 4. Semgrep: readable structural rules with clear boundaries

Semgrep expresses rules as code syntax patterns. This is often the fastest way to catch **API misuse, banned unsafe functions, non-compliant code structures**, and framework guardrails.

### 4.1. Example detecting assignment to an HTML parsing sink

~~~yaml
rules:
  - id: org.javascript.review-innerhtml
    languages: [javascript, typescript]
    severity: WARNING
    message: >-
      Assignment to innerHTML detected. Verify data source,
      context-appropriate sanitizer, and consider textContent.
    pattern: $ELEMENT.innerHTML = $VALUE
    metadata:
      category: security
      cwe:
        - "CWE-79: Improper Neutralization of Input During Web Page Generation"
      confidence: LOW
~~~

This is a **structural matching rule**; it does not prove **`$VALUE` is attacker-controlled**. It flags both:

~~~javascript
const notice = new URLSearchParams(window.location.search).get("notice");
document.querySelector("#notice").innerHTML = notice || "";
~~~

and:

~~~javascript
const fixedHelp = "<strong>Welcome</strong>";
document.querySelector("#help").innerHTML = fixedHelp;
~~~

**Matching the same pattern does not mean equal risk.** The rule highlights spots requiring review; assessing XSS still requires checking sources, execution conditions, and browser handling.

### 4.2. Positive and negative rule test examples

~~~javascript
// ruleid: org.javascript.review-innerhtml
const raw = new URLSearchParams(location.search).get("q") || "";
document.getElementById("output").innerHTML = raw;

// ruleid: org.javascript.review-innerhtml
document.getElementById("help").innerHTML = "<b>Help</b>";

// ok: org.javascript.review-innerhtml
document.getElementById("output").textContent = raw;
~~~

The **`ruleid`/`ok`** annotations demonstrate building **Semgrep rule test fixtures**; run them with the pinned CLI, verify syntax/features, and ensure the test runner picks up fixtures properly. The second fixture shows a structural rule **intentionally catching constants too**: if your goal is alerting only on **untrusted sources**, this pattern's precision falls short.

### 4.3. Taint rules require more components

When the goal is **“untrusted input reaching a dangerous sink,”** define:

- **Source:** e.g., HTTP parameters, URL queries, message queues.
- **Propagation:** variable assignments, arguments, return values, properties, helpers, and libraries.
- **Sink:** methods turning data into SQL/HTML/shell syntax or network destinations.
- **Sanitizer/barrier:** controls **matched to the sink type**; overly narrow models miss edge cases.
- **Scope:** interprocedural, external libraries, templates, or frameworks supported by the engine in use.

Conceptual **design framework**, not a complete runnable taint rule:

~~~yaml
taint_rule_design:
  source: "Value read from browser URL query"
  propagation: "Across variables, formatters, component props"
  sink: "Assigning untrusted HTML into innerHTML"
  sanitizer: "Verified context-appropriate rich-HTML sanitizer"
  expected_trace: "URL query -> component prop -> DOM sink"
  known_gaps: "Unmodeled framework helpers and dynamic calls"
~~~

Real Semgrep taint rules use the engine's supported format (e.g., **`mode: taint`** with source/sink/sanitizer definitions). Verify **version/feature tier and real interprocedural capability** before claiming a rule tracks complex flows.

### 4.4. When does Semgrep fit best?

**Good fit:** fast rules, easy code reviews, concrete examples, testable alongside repository code, catching structural patterns or engine-supported dataflows. **Do not expect:** every structural rule to show path traces, every alias/callback/framework to be tracked, or every match to equal an exploitable vulnerability.

## 5. CodeQL: custom queries when program models and dataflow paths are needed

CodeQL queries a **database representing the program**; depending on language and libraries, authors use ASTs, control flow, dataflow/taint models, and write single-point or **path queries**.

### Capabilities to evaluate

- Which language **nodes/methods/calls/properties** can be queried?
- Does it distinguish **data sources** from **sinks** and intermediate steps?
- Are custom models available for your frameworks/libraries?
- Do path queries return **sources, sinks, and trace steps** with clear messages?
- Are custom queries covered by positive/negative tests and benchmarked on large databases?
- Are query pack dependencies and database/extractor versions compatible with the tool version?

### 5.1. Query logic outline, not runnable CodeQL

~~~text
QUERY DESIGN: Potential dynamic SQL in Java/Spring

FROM:
  - HTTP request parameter/body field (source)
VIA:
  - Controller -> Service -> Repository
TO:
  - SQL execution API consuming constructed query text (sink)
EXCLUDE / REVIEW:
  - Parameter binding correctly preserves value as data
  - Custom query helper has proven safe semantics
OUTPUT:
  - Rule ID and primary sink location
  - Source and source-to-sink path if supported
  - Clear recommendation and limitations
~~~

This is a **pseudo-specification**, intentionally not written as full QL. A real CodeQL implementation must use the **QL APIs and libraries/models supported by the specific version**, compile the query, build a database from a test project, verify paths, run tests, and measure resource costs.

### 5.2. Evidence from a path query

~~~text
Rule: org/java/untrusted-dynamic-sql
Repository: demo-orders
Revision: example-commit-sha

1. SOURCE        OrderController.java:22    @RequestParam code
2. PROPAGATION   OrderService.java:41       search(code)
3. CONSTRUCTION  OrderRepository.java:67    "SELECT ... '" + code
4. SINK          OrderRepository.java:68    jdbcTemplate.query(sql, ...)

Interpretation: dynamic SQL text constructed with externally influenced data.
Open questions: authorization, branch reachability, runtime deployment and query API.
~~~

Dataflow paths help developers **locate root causes**, yet remain **static models**, not logs proving a runtime request executed. SAST can miss proxy guards, reflection, native methods, or proprietary wrappers. If a sink actually parameterizes properly, a path model missing that sanitizer causes false positives.

### 5.3. Cost of custom queries and interprocedural modeling

Overly broad CodeQL queries can sharply increase runtime or resource usage. Measure:

- **Database creation time** and module build/extraction completeness.
- **Per-query execution time**, memory footprint, and timeouts on representative repos.
- Actual result counts, duplicate alerts from multiple paths, and triage overhead.
- Upgrade stability across query packs, library APIs, and dataflow models.
- Path stability during refactoring, framework upgrades, or dependency changes.

**Never choose CodeQL just for longer reports.** If you only need to flag a clear banned API, a structural Semgrep rule is often easier to maintain. When interprocedural paths must be proven and triaged source–sink, dataflow queries supply richer context.

## 6. OWASP ZAP: custom policies on HTTP and runtime

ZAP observes running HTTP/WebSocket apps via its proxy, passive/active rules, context/authentication, and discovery stages. Depending on add-ons/versions, it can be extended with **scripts, rules, or integrations**.

### 6.1. Custom passive check

Suppose a team wants every HTML response served over HTTPS in staging to enforce a specific header policy. A suitable passive check:

~~~text
CUSTOM PASSIVE CHECK (pseudocode)
INPUT: HTTP request and response already collected by ZAP
IF:
  response content-type is HTML
  AND route belongs to approved application scope
  AND required header is absent or violates policy
THEN:
  generate an alert with
    rule ID, method, URL, observed response headers,
    policy expected value, confidence and remediation note
ELSE:
  no alert
~~~

This is **pseudocode**, not ZAP's native scripting API. Implement it using the exact script/add-on type and callbacks of your pinned version, and test both compliant/non-compliant responses and proxied routes.

A passive rule analyzing only captured messages **does not discover URLs by itself**. If the scanner only saw the login page, zero alerts on private APIs **do not prove private APIs comply**.

### 6.2. Custom active check

Active rules may issue extra HTTP requests or mutate inputs, requiring stricter safety controls:

- Target must lie within **approved scope**, typically isolated staging.
- Roles/tenants and fixture data must be prepared.
- Request/response baselines and rate/time/concurrency caps must exist.
- Never probe side-effecting operations without a reset plan.
- Never follow redirects to out-of-scope hosts.
- Evidence must verify the **intended effect**, not merely a changed status code.

For example, an API returning **HTTP 200** containing a marker proves only that **the marker was echoed**, not XSS. An HTTP 403 tells you only the outcome for **that principal and operation**; you must still verify no side effect occurred before rejection.

### 6.3. ZAP or a custom API integration test?

Not every HTTP policy warrants writing a ZAP plugin. To assert **“USER A cannot read tenant B's object,”** a test with **expected state/side effects** fits far better than a generic ZAP rule. ZAP captures traffic, proxies requests, and logs evidence, yet does not natively know record-level authorization policies.

**Selection conclusion:** use custom ZAP rules when the target is **messages, headers, request/response patterns**, or safely testable runtime security behaviors; use contract/integration tests when verifying **specific business permissions and state outcomes**.

## 7. Comparing customizability across tool layers

| Criterion | Semgrep | CodeQL | OWASP ZAP |
| --- | --- | --- | --- |
| **Type** | Source/AST SAST, with taint per rule/engine | Program-database/query SAST | Live-app and HTTP-message DAST |
| **Main extension points** | YAML pattern rules, metavars, taint definitions | QL queries, libraries/models, query packs | Scripts/passive/active rules, add-ons, context/auth |
| **Typical strengths** | API misuse, policy patterns, fast feedback | Interprocedural dataflow, deep code analysis | Headers/sessions/runtime behavior and HTTP evidence |
| **Basic evidence** | Rule ID, file/line, snippet; trace if rule type supports | Location, source–sink path if query supports, SARIF | URL/method/parameter, request/response, alert metadata |
| **Quality dependencies** | Rule design, scope, parser/engine, framework models | Build/extractor, query library, dataflow models | Auth, route discovery, deployment, scope, scan policy |
| **Rule cost** | Often quick to start; FP tuning is critical | Requires program/QL knowledge; query/upkeep cost | Requires env setup, accounts, side-effect safety |
| **Cannot conclude alone** | Runtime reachability or exploit | Runtime reachability, gateway config | Exact app source line/root cause |

This table is a **capability evaluation framework**, not an absolute ranking. Features and licensing tiers vary across versions/editions; before buying or adopting, **pilot on the exact tool version you are authorized to use** and verify available features.

## 8. What questions define finding “explainability”?

Explainability goes beyond “potential security issue.” A finding must guide the reader from **observation** to **probable cause**, **what is missing**, and **how to verify the fix**.

### Six minimum questions

1. **Which rule fired?** Are rule/query ID, version, and detection criteria stated?
2. **Where did it fire?** Are file/line/function or URL/method/parameter/role exact?
3. **Why is it an issue?** Are source–sink, sensitive syntax, header expectations, or runtime behavior clear?
4. **What is the concrete evidence?** Are snippets/traces/requests/responses and authorized raw artifacts accessible?
5. **What are the conclusion's limits?** Does the scanner know authentication, build revision, control flow, policy, and side effects?
6. **What is the next action?** What must the developer inspect, which layer needs fixing, and how should it be retested?

| Description level | Example message | Actionability |
| --- | --- | --- |
| Vague | “Security vulnerability” | Low: lacks location and mechanism |
| Rule/location only | “InnerHTML use at notice.js:24” | Medium: knows where to look, unclear input |
| With context | “URL query value reaches HTML parsing sink” | Better: states source–sink hypothesis |
| With controls to check | “Verify URL source, sanitizer and DOM context; use textContent for plain text” | Useful: gives investigation and fix direction |
| With reproducible path | Trace/revision or request/response + test role, expected vs. observed | Supports concrete triage and retest |

These are **evaluation description tiers**, not a universal industry rating scale. A crystal-clear snippet can still be a false positive if the entry path is blocked; an alert lacking a trace can still justify fixing an unambiguous policy rule, such as banning an API.

### Beware auto-generated “explanations”

Systems may append template- or AI-generated explanations. Treat such prose strictly as an **explanatory layer**, never as independent evidence. Cross-check every claim against:

- The rule definition and raw tool output.
- The exact code/revision.
- HTTP messages and auth context for DAST.
- Actual existing tests or policies.

**Never allow generated explanations to invent sources, sinks, roles, requests, or exploit outcomes** that the scanner never observed.

## 9. Evidence quality: accurate, complete, traceable, and protected

Useful evidence must answer: **“who tested, what was tested, on which version, how to reproduce it, and what remains unproven?”**

### 9.1. Six audit dimensions

| Dimension | Passing criterion | Signs of weakness |
| --- | --- | --- |
| **Provenance** | Repo/commit, build/deployment, tool/ruleset/version, timestamp | Screenshot of alert with unknown version |
| **Specificity** | File/line/function or URL/method/parameter/role | Only CWE and severity |
| **Causal relevance** | Evidence directly tied to the root-cause mechanism under review | Just an HTTP 500 or unrelated regex match |
| **Reproducibility** | Test case, safe input, expected/observed, fixtures, run conditions | “Don't remember how to reproduce” |
| **Completeness/caveats** | States scope, auth, scan errors, and untested branches | 0 alerts despite failed login or broken build |
| **Integrity/confidentiality** | Raw evidence access-controlled, tamper-protected, secrets masked | Tokens/PII pasted into public tickets |

Evaluating **evidence quality** is distinct from assessing **severity**. A high-risk issue might initially have weak evidence requiring urgent verification; ironclad evidence of a minor header omission may remain low priority.

### 9.2. SAST evidence

A thorough record might contain:

~~~text
Tool                 : CodeQL / pinned-version
Rule/query           : org/java/untrusted-dynamic-sql
Repository           : demo-orders
Revision             : example-commit-c6
Analysis scope       : Java, orders-service
Primary location     : OrderRepository.java:68
Source location      : OrderController.java:22
Propagation summary  : Controller -> Service -> Repository
Sink                 : JDBC query consuming constructed SQL
Candidate control    : Parameter binding absent in relevant call
Scan completeness    : Completed for required files/queries
Limitations          : No runtime exploitation demonstrated
Retest requirement   : Bound parameter test + rerun same query
~~~

All values are **illustrative**, not live CodeQL output. When a rule performs structural matching only, **never guess a source location and present it as tool-detected**; label that field “reviewer hypothesis” until verified.

### 9.3. DAST evidence

~~~text
Tool                 : OWASP ZAP / pinned-version
Target               : https://staging.example.test
Deployment           : example-image-digest
Operation            : GET /api/notices?notice=qa-marker
Principal            : anonymous-test
Rule / alert ID      : demo/reflected-value
Expected             : Marker is displayed only as text
Observed             : Marker appears in HTTP response
Redacted request     : Restricted artifact reference
Redacted response    : Restricted artifact reference
Scan mode            : Approved passive observation
Limitations          : DOM parsing/script execution not proven
Retest               : Browser DOM assertion on fixed build
~~~

A reflected marker **does not prove XSS**. Claiming the browser parses input as HTML requires observing the DOM and rendering context. Verifying authorization policy requires knowing **principal, owner/tenant, expected authorization, and side effects**.

### 9.4. Evidence must also record negative conditions

“ZAP reported no XSS” must be paired with:

- Was the **exact operation** reached?
- Did login succeed if the route is private?
- Were required fixtures sent?
- Were the rules enabled and did the right phase complete?
- Did redirects/403s/429s divert requests from the target?

Otherwise it is a **coverage gap**, not proof of security.

## 10. SARIF, JSON, and normalized reports

**Semgrep JSON**, **CodeQL SARIF**, and **ZAP reports** differ structurally. A dashboard may normalize them for search and management, provided it **preserves original values and per-field provenance**.

### 10.1. Fields to preserve

| Internal field | Typically from SAST | Typically from DAST |
| --- | --- | --- |
| tool, version, rule ID | CLI/rule metadata | Add-on/rule/config metadata |
| source revision | CI commit/build ID | Verified deployment-to-commit mapping |
| primary location | File URI/line/column | URL/method/parameter |
| flow/related locations | Semgrep traces, CodeQL `codeFlows` if present | Request chain, redirects, step history |
| observed evidence | Snippet, code path | Headers/body/status and side effects |
| expected condition | Rule spec and policy | HTTP contract or business policy |
| execution status | Parse/build/query errors | Connectivity/auth/crawl/scan status |
| confidence/severity | Tool rule result/ratings | ZAP rule risk/confidence |
| triage verdict | Reviewer | Reviewer |
| fix/retest | Commit, tests, rerun | Fixed deployment, operation, and role |

**Never invent URLs for SAST or source files for DAST** without verified mappings. Reviewer-derived fields may be added, provided they are clearly separated from **raw tool fields**.

### 10.2. What kind of evidence is a SARIF path?

A SARIF output might contain:

~~~json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "Illustrative SAST tool",
          "rules": [{ "id": "demo/java/dynamic-sql" }]
        }
      },
      "results": [
        {
          "ruleId": "demo/java/dynamic-sql",
          "message": { "text": "Review query constructed from input" },
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "src/main/java/demo/OrderRepository.java"
                },
                "region": { "startLine": 68 }
              }
            }
          ]
        }
      ]
    }
  ]
}
~~~

This is an **illustrative abbreviated SARIF 2.1.0 example**, not full output from a CodeQL run. **`results[].locations`** typically indicates the finding location; for path queries, **`results[].codeFlows`** can store steps. **Not every result includes `codeFlows`**, depending on the rule/query and producer tool.

### 10.3. An internal correlation schema

~~~yaml
finding_record:
  observation_id: "SAST-DEMO-017"
  raw_evidence_ref: "restricted://scan-017/raw"
  tool_fields:
    tool: "CodeQL"
    rule_id: "demo/java/dynamic-sql"
    commit: "example-commit-c6"
    file: "src/main/java/demo/OrderRepository.java"
    line: 68
  reviewer_fields:
    verdict: "needs-information"
    potential_cause: "SQL text may include request input"
    confidence_reason: "Trace supports source-to-sink, runtime not checked"
    owner: "orders-team"
    next_action: "Review binding and add repository regression test"
  evidence_quality:
    provenance_ok: true
    coverage_ok: true
    runtime_confirmed: false
    secrets_redacted: true
~~~

This schema is **internal**, not a tool configuration format. Store raw evidence under security policies, audit reviewer verdict changes, and restrict access. Never merge a source path with a URL solely on a shared CWE.

## 11. Ground truth: you cannot measure rules without defining “correct”

Comparing rules requires a **labeled sample suite** tailored to the requirement. For example, evaluating **“URL query reaching `innerHTML` without proper control”**:

### 11.1. Required positive samples

- Value from URL query assigned directly to `innerHTML`.
- Input passing through an unprotected formatter before reaching the sink.
- Value stored in component props or state and then rendered.
- User-sourced input stored in a database and later rendered.
- Call paths routed through internal helpers that the rule must support.

### 11.2. Required negative samples

- Value passed to **`textContent`** instead of HTML parsing.
- Static developer-authored HTML unaffected by external data.
- Rich HTML passing through a verified **context-appropriate sanitizer**.
- Code sharing similar keywords that never invokes the sink.
- Code outside the target scope/language of the rule.

### 11.3. Edge cases likely to spark debate

- Custom sanitizer with a **safe-sounding name** yet unsafe implementation.
- A condition blocking dataflow on only one branch.
- Framework method resembling a sink that actually binds parameters.
- Generated code or minified bundles misaligned with true source.
- Unbuilt dead code remaining in the repository.
- Database-persisted sources forming **second-order flows**.

Reviewers must agree on expected verdicts for edge cases beforehand. Without shared positive/negative definitions, any “accuracy” figure is meaningless.

### 11.4. Pilot datasets must represent real applications

Do not rely solely on ten toy examples naming variables `userInput` and `unsafeQuery`. Pull samples from diverse modules/frameworks, coding styles, past confirmed issues, and third-party/library wrappers. For sensitive code, create **synthetic fixtures** retaining the exact security constructs without exposing secrets/PII.

**Beware selection bias:** populating the benchmark only with bugs Scanner A already caught gives Scanner A an unfair edge. Curate an independent expert-reviewed suite unbiased toward any single tool, and document sampling criteria.

## 12. Precision, recall, and confusion matrices

Label cases using **reviewer-verified outcomes**, not scanner labels alone:

| | Actually positive | Actually negative |
| --- | ---: | ---: |
| **Scanner reports** | **TP** – True Positive | **FP** – False Positive |
| **Scanner silent** | **FN** – False Negative | **TN** – True Negative |

### 12.1. Core metrics

\[
\text{Precision} = \frac{TP}{TP+FP}
\]

\[
\text{Recall} = \frac{TP}{TP+FN}
\]

\[
\text{False Positive Rate} = \frac{FP}{FP+TN}
\]

\[
F_1 = 2 \times \frac{\text{Precision}\times\text{Recall}}
{\text{Precision}+\text{Recall}}
\]

**Precision** measures the share of generated alerts that are true. **Recall** measures the share of known positives detected. **FPR** measures the share of negatives falsely flagged. **F1** is the harmonic mean of precision and recall, yet cannot replace assessing the impact of critical false negatives.

### 12.2. Calculation example

Suppose a reviewed suite has **100 cases**: **30 positive** and **70 negative**. A rule yields:

| Category | Cases |
| --- | ---: |
| TP | 24 |
| FN | 6 |
| FP | 7 |
| TN | 63 |

Then:

\[
\text{Precision} = 24/(24+7) \approx 77.4\%
\]

\[
\text{Recall} = 24/(24+6) = 80\%
\]

\[
\text{FPR} = 7/(7+63) = 10\%
\]

\[
F_1 \approx 78.7\%
\]

These numbers are **synthetic data** illustrating the math only. Never use them to assert real-world Semgrep, CodeQL, or ZAP performance.

### 12.3. Watch the counting unit

One case can yield **multiple paths**, a scanner may emit three findings for the same sink, or a DAST alert may span multiple URLs. To build a confusion matrix, define the **labeling unit**:

- One **source–sink pair**?
- One **root cause/issue**?
- One **endpoint + method + role**?
- One **file/callsite**?
- Or one **fixed test case**?

Never divide Scanner A's **raw alerts** by Scanner B's **root causes** and call it precision. Define **mapping from raw findings to benchmark units**, deduplication rules, and handling of multi-path alerts.

### 12.4. Other essential metrics

| Metric | Why needed |
| --- | --- |
| **Triaged findings per hour** | Actual throughput reviewers achieve |
| **Median review time** | Explainability directly impacts human cost |
| **Rule runtime / memory** | Determines PR suitability vs. deep scans only |
| **Coverage** | Share of target languages/modules/sources/sinks supported |
| **Stability across versions** | Whether engine/pack upgrades shift outputs sharply |
| **Actionable remediation rate** | Do findings lead to verified real fixes? |
| **Reproducibility** | Can an independent reviewer reach the same verdict? |
| **Noise after baseline** | New alerts requiring review per PR/release |

If a test set lacks realistic negative cases, **precision appears inflated**. If labels stem mainly from one scanner's alerts, recall is biased too. Validate with multiple evidence sources and independent reviewers.

## 13. Benchmarking multiple tools fairly

### 13.1. Do not apply one ruler to different jobs

**Semgrep and CodeQL** can be compared directly on a **SAST task sharing language/source/sink**. **ZAP** needs a separate suite testing **runtime HTTP behavior**; it cannot be scored in the same confusion matrix asking “which JavaScript file called `innerHTML`?” because ZAP does not observe source files.

When a vulnerability spans both static code and dynamic behavior, measure:

- **SAST detection quality** of Semgrep/CodeQL on code cases.
- **DAST detection quality** of ZAP/API tests on deployed scenarios.
- **Correlation quality** when linking observations from both sides.
- **Triage value** when evidence reaches reviewers.

### 13.2. Controlling experimental variables

Before the pilot, lock down:

1. Tool versions, editions/licenses, and available features.
2. Rulesets/query packs, custom rules, and comparable complexity.
3. Repository revisions and build/extractor configurations.
4. DAST deployment, sessions/roles, fixtures, and target inventory.
5. Runner resources, timeouts/parallelism, and network budgets.
6. An independently labeled test suite and reviewers.
7. Result deduplication conventions and metric calculations.
8. Handling of incomplete scans or tool failures.

**Never count a failed run as true negatives.** If a scanner fails to parse code or ZAP loses authentication, mark the case **`not evaluated`/`coverage missing`**, never “not found.”

### 13.3. Pilot plan template

~~~text
Scenario ID        : PILOT-SAST-04
Security question  : Untrusted user input reaches SQL query text
Language           : Java/Spring
Repositories       : Service A and Service B (synthetic copies)
Positive cases     : 20 independently reviewed dataflow paths
Negative cases     : 30 reviewed safe query usages
Tools              : Semgrep profile X; CodeQL query Y
Allowed budget     : CI runner limits defined by team
Expected outputs   : location, rule ID, trace if supported, remediation
Ground truth owner : AppSec + developer reviewers
Metrics            : TP/FP/FN/TN, runtime, review time, scope
Stop condition     : tool crash, missing build, incomplete required files
~~~

For DAST, replace “repository cases” with **approved staging operations + method + principal + expected side effect**, adding egress/safety limits and state resets.

## 14. Evidence quality rubric for pilots

To avoid gut-feel evaluations, use a **per-criterion rubric**. For example, on each dimension: **0 = missing, 1 = present yet insufficient, 2 = clear and verifiable**.

| Dimension | 0 | 1 | 2 |
| --- | --- | --- | --- |
| **Provenance** | Unknown revision/deploy | Repo or environment known | Exact tool/rule/version + commit/deploy |
| **Localization** | Bug name only | File or URL only | File/line/function or URL/method/role/parameter |
| **Mechanism** | Generic message | States sink or symptom | Source–sink/path or expected–observed behavior |
| **Reproducibility** | No test steps | Input given without fixture | Fixture, conditions, test, and expected/observed |
| **Limitations** | Unmentioned | Mentions some assumptions | Explicitly notes scope, auth, errors, and unproven parts |
| **Evidence security** | Leaks secrets or uncontrolled | Manual redaction untested | Redaction, RBAC, retention, and raw reference |

**Never conclude “12/12 = exploit proven.”** The rubric scores the **evidence dossier**, not severity, exploitability, or true vulnerability probability. Track per-dimension scores and notes rather than just a raw sum.

### Illustrative review

~~~text
Finding: Potential DOM XSS, Semgrep structural rule
Provenance         : 2/2 (commit, rule version complete)
Location           : 2/2 (file/line/sink clear)
Mechanism          : 1/2 (innerHTML match, source unknown)
Reproducibility    : 1/2 (code fixture present, no DOM runtime test yet)
Limitations        : 2/2 (documented pattern-only)
Evidence security  : 2/2 (no secrets, access-controlled artifact)

Triage state       : NEEDS_INFORMATION
Next action        : inspect dataflow and add browser DOM assertion
~~~

Instead of writing “alert scored 10/12 so auto-block,” state **missing source and runtime verification**. Once evidence arrives, update the rubric and verdict rather than forcing all rule types onto one score.

## 15. Explainability directly drives triage cost

A tool catching more real bugs while producing cryptic alerts can increase total triage hours. To measure this:

- Select a mixed finding set, blinding tool names where feasible.
- Have independent reviewers triage using the same playbook.
- Measure **time to locate code, grasp mechanism, reach verdict, draft fix, and retest**.
- Count how often reviewers must consult the rule author or dig into raw reports.
- Measure **inter-reviewer agreement rate**, reconciling disagreements against evidence.
- Separate cases lacking sufficient evidence rather than forcing TP/FP choices.

### Comparing two messages

**Message A:**

~~~text
Rule: potential-injection
Message: Dangerous input
Severity: High
Location: UserApi.java:37
~~~

**Message B:**

~~~text
Rule: org/java/dynamic-sql
Revision: example-c6
Primary: UserRepository.java:62, jdbcTemplate.query(sql, ...)
Source: UserController.java:19, @RequestParam name
Trace: name -> service.search(name) -> SQL concatenation -> query
What to verify: parameter binding, callers, authorization and query API
Suggested fix: use parameterized SQL; unit/integration regression
Limitation: static path only, runtime not confirmed
~~~

When B rests on **a real trace and valid rule**, developers investigate faster. Yet if an author **fabricates traces** to polish messages, B becomes worse than A by inspiring false trust. Therefore evaluate **explanation accuracy** alongside **completeness**.

## 16. Selecting tools by TCO and team capacity

A custom rule takes an afternoon to write yet requires years of upkeep. Total cost includes far more than licenses or scan wall time.

### 16.1. Cost categories to account for

| Category | Evaluation question |
| --- | --- |
| **Onboarding** | How long to learn YAML/QL/scripting, and are internal templates ready? |
| **Build/CI** | Does it need DBs/extractors, staging apps, browsers, or HTTP proxies? |
| **Rule authoring** | How easy is writing rules for our specific frameworks? |
| **Coverage engineering** | Need custom source/sink/sanitizer models, API inventories, or auth scripts? |
| **Maintenance** | How many tests break when frameworks, engines, or rule packs upgrade? |
| **Execution** | Runtime, RAM, runners, artifact storage, DAST staging, and fixtures |
| **Triage** | How many false positives occur weekly and how much reviewer time do they cost? |
| **Governance** | Who approves rules, suppressions, exceptions, and baselines? |
| **Compliance** | Where are source code/traffic stored, retention, and access controls? |
| **Vendor/edition** | Are required features actually included in the licensed tier? |

For instance, a **Semgrep structural rule** is quick to write and run, yet applying pattern rules to an interprocedural dataflow problem may drive high triage cost. A **CodeQL query** provides stronger path context yet demands QL, build/extractor, and modeling expertise. A **ZAP custom scan** yields valuable runtime proof yet requires maintaining staging, test users, target inventories, and fixture resets.

### 16.2. Infrastructure is part of tool quality

If CodeQL fails to build a database for a Java module or ZAP loses its session before hitting private routes, that is a **pilot deployment coverage failure**. Do not record it as **“0 findings.”** Still, it is vital data on **operational fit** within your environment.

Record two metrics:

- **Detection effectiveness on valid scans.**
- **Operational reliability/coverage rate across all scheduled runs.**

A tool with high lab precision that frequently fails on production monorepos needs extra investment before serving as a mandatory quality gate.

## 17. Controlled selection scorecard

Scorecards help once the team agrees on **use case, weights, and metrics** before the pilot. Never build an absolute “Semgrep vs. CodeQL vs. ZAP” leaderboard when they solve different static/dynamic problems.

### 17.1. Illustrative weights for a SAST pilot

| Criterion group | Example weight | Proposed measurement |
| --- | ---: | --- |
| Detection quality in scope | 30% | Precision, recall, critical FNs, coverage gaps |
| Explainability and evidence quality | 25% | Evidence rubric, reviewer reproduction/review time |
| Custom rule authoring and upkeep | 20% | Rule creation effort, tests, version drift, ownership |
| CI/CD integration and stability | 15% | Runtime p95, scan completion, artifacts/provenance |
| Data security and operational cost | 10% | RBAC, secret handling, runner/staging/license cost |
| **Total** | **100%** | Applies strictly to this use case |

These weights are **decision-practice examples**, not an official standard or purchasing advice. You may enforce **mandatory prerequisites** (such as language support or source storage limits) before scoring.

### 17.2. Scoring two candidates on the same use case

Use case: finding **SQL query text concatenated from request data** in Java/Spring across an independently labeled codebase. Suppose the pilot team scores 1–5 after measuring and reviewing:

| Criterion | Weight | Semgrep custom | CodeQL custom |
| --- | ---: | ---: | ---: |
| Detection quality | 30% | 3 | 4 |
| Explainability/evidence | 25% | 3 | 5 |
| Custom rule maintenance | 20% | 5 | 3 |
| CI reliability | 15% | 5 | 3 |
| Governance/cost | 10% | 4 | 3 |
| **Illustrative total** | **100%** | **3.80/5** | **3.80/5** |

Semgrep score: `0.30×3 + 0.25×3 + 0.20×5 + 0.15×5 + 0.10×4 = 3.80`. CodeQL: `0.30×4 + 0.25×5 + 0.20×3 + 0.15×3 + 0.10×3 = 3.80`.

To prevent scoring errors, use tested formulas and document the evidence source behind every sub-score; never tweak totals manually to favor a preferred tool.

This tie **does not mean the tools are equivalent**: Semgrep may excel at fast feedback, while CodeQL explains interprocedural flows better. The team might adopt **both in two tiers**, or one primary tool plus targeted queries, based on goals and budget.

### 17.3. Dedicated scorecard for DAST

For ZAP/API tests, replace SAST criteria with:

- Ability to log in and maintain sessions/roles.
- Operation/method/parameter and context coverage.
- Certainty of expected/observed runtime behavior.
- Support for side-effect-free tests or fixtures and cleanup.
- Request/redirect/egress restrictions staying inside scope.
- HTTP evidence quality, redaction, and retesting on the exact deployment.

Scoring ZAP low for **lacking CodeQL source paths** is unfair; score its **runtime evidence quality** against DAST objectives.

## 18. Custom rule lifecycle in a repository

Manage custom rules as **tested code**, not unowned config edited directly in a dashboard.

~~~mermaid
flowchart TD
    A["Security requirement / threat model"] --> B["Rule specification + owner"]
    B --> C["Implement pattern / query / script"]
    C --> D["Positive/negative/edge tests"]
    D --> E["Benchmark on representative code/HTTP fixtures"]
    E --> F{"Precision, coverage, performance meet threshold?"}
    F -->|Not yet| C
    F -->|Met| G["Peer review + version + staging/shadow"]
    G --> H["Release rule, monitor triage noise"]
    H --> I["Tuning, justified suppression, regression tests"]
    I --> J["Periodic review / upgrade / deprecation"]
    J --> B
~~~

### 18.1. What a pull request adding a rule should include

- **Stable rule ID**, message, mechanism-accurate category/CWE, owner metadata.
- **Objective** and out-of-scope cases (rule limitations).
- **Positive, negative, and edge tests**, not just the example you want to catch.
- **Benchmark results** and rule runtime on approved real source.
- **Rollout plan:** non-blocking warnings initially, or blocking only for high-confidence rules.
- **Rollback plan** if syntax fails or noise spikes unexpectedly.
- **Triage guide:** criteria for true positive, false positive, and needs information.
- **Approvals:** developer/maintainer and AppSec; restricted permissions on editing rules.

### 18.2. Upgrading engines/rulesets

1. Pin the current version and run a known baseline fixture suite.
2. Run the new version on the **exact same revision and scope**.
3. Compare diffs in finding IDs, locations, path traces, parse errors, and runtimes.
4. Verify whether existing suppressions remain valid.
5. Re-run positive/negative/edge tests for custom rules.
6. Assess new FP/FN, CI budget shifts, and report-parser compatibility.
7. Publish only after review; archive changelog and rollback steps.

**Never assume a rule improved just because finding counts dropped.** The scanner may have dropped a module, hit parse errors, or changed fingerprints. **Never assume code got less secure just because a new rule finds more issues.**

### 18.3. When to retire a rule

A rule can be retired when:

- The target API no longer exists in the codebase.
- Another rule covers the exact condition with higher quality.
- FP/triage cost outweighs value and a verified alternative control exists.
- The query targets an obsolete framework no longer in use.

Retirement decisions must log **reason, replacement, coverage, and owner**—never delete rules silently to shrink alert counts.

## 19. Suppressions, exceptions, and reducing false alarms

Teams will encounter false positives, especially with structural rules. Reduce noise **without blinding detection of real issues**.

| Approach | When appropriate | Risk |
| --- | --- | --- |
| Refine source/sink patterns | Rule matches too broadly | May miss real bugs if over-narrowed |
| Add verified sanitizer/barrier model | Framework has verified safe helpers | Wrong model creates widespread false negatives |
| Narrow scope to product code | Generated/test code excluded from release | Broad exclusions may drop real modules |
| Suppress specific finding with rationale | Reviewed one-off exception | Lingers too long, loses owner |
| Baseline known findings | Cut PR noise, manage security debt | Can hide backlog without SLAs |
| Time-bound risk acceptance | Approved real issue | Must never substitute for FP verdict |

**False positive** means the alerted condition **does not constitute the described risk** in verified context. **Risk accepted** means a real issue exists yet is authorized for deferral/non-fix within bounds. Never conflate the two.

### Safe query wrapper example

Suppose a Semgrep rule flags a repository method because of the name `executeQuery`:

~~~java
List<User> findByName(String name) {
    return safeQuery.execute(
        "SELECT id, name FROM users WHERE name = ?",
        List.of(name)
    );
}
~~~

If `safeQuery.execute`'s implementation **binds parameters properly** and the SQL string is not built from external data, the alert may not reflect SQL injection. Yet **never assume safety from the name `safeQuery`**; inspect implementation, tests, and permissions. If a rule treats the wrapper as a dangerous sink in all calls, model the distinction between **SQL template** and **bound values**.

### Exceptions require expiry and evidence

~~~yaml
rule_exception:
  id: "EXC-DEMO-041"
  rule_id: "org.javascript.review-innerhtml"
  scope: "src/ui/staticHelp.js:showHelp"
  type: "false-positive"
  reason: "HTML is a constant unaffected by external data; code reviewed"
  evidence_ref: "restricted://review-exc-041"
  owner: "frontend-team"
  approved_by: "appsec-reviewer"
  review_by: "example-review-date"
~~~

This is an **illustrative internal schema**, not native suppression syntax for Semgrep/CodeQL/ZAP. If code structure shifts or external data flows in, the exception must be re-reviewed. Never suppress a rule repository-wide to silence one false positive.

## 20. From pilot to CI/CD: rule failure is not “no findings”

Untested custom rules can cause **parser errors, compile failures, query timeouts, or ZAP script exceptions**. Quality gates need **two distinct conditions**:

1. **Rules and scanners finished completely across the required scope.**
2. **Findings were handled per policy.**

### 20.1. Matrix for a custom security check

| Outcome | Execution status | Right action |
| --- | --- | --- |
| Rule runs completely, no findings | `COMPLETED_NO_FINDINGS` | Can PASS within scanned scope |
| Rule runs completely, new findings | `COMPLETED_WITH_FINDINGS` | Triage per rule quality and risk |
| Semgrep YAML rule syntax error | `FAILED_RULE_CONFIGURATION` | Never treat as 0 findings; fix rule and re-run |
| CodeQL query compile error | `FAILED_QUERY` | Draw no conclusions from that query |
| CodeQL database misses module | `INCOMPLETE_COVERAGE` | Fix build/extraction; never PASS missing part |
| ZAP script crashes while passive queue runs | `PARTIAL_RESULTS` | Retain other alerts; custom check incomplete |
| ZAP fails to log in | `INCOMPLETE_AUTH` | Never certify private APIs tested |
| Rule timeout | `TIMED_OUT` | Check covered scope, optimize, retest |
| Active DAST exceeds scope or mutates state | `STOPPED_FOR_SAFETY` | Halt, investigate, approve before retry |

### 20.2. Rollout phases

- **Shadow mode:** run new rules, log metrics and review without blocking PRs.
- **Warn mode:** notify developers with messages/traces and triage workflow.
- **Required check:** only once rule accuracy, coverage, error handling, and FP rates stabilize.
- **Periodic deep scan:** for expensive queries or approved active runtime testing.

Never promote a noisy rule to a blocking gate just because it caught one demo bug. Conversely, if a rule is valuable yet slow, place it in a **scheduled/risk-triggered lane** instead of dropping it.

### 20.3. Workflow skeleton example

~~~yaml
name: custom-rule-validation

on:
  pull_request:

permissions:
  contents: read

jobs:
  test-custom-rules:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - uses: actions/checkout@v4
      - name: Validate rule syntax and positive/negative fixtures
        run: ./ci/security/test-custom-rules.sh
      - name: Run approved SAST profile and emit manifest
        run: ./ci/security/run-sast-profile.sh
      - name: Evaluate completeness and findings policy
        if: always()
        run: ./ci/security/evaluate-security-gate.sh
~~~

**This is a workflow skeleton**; it cannot run unless the project supplies scripts in `ci/security`, toolchains, and profiles. Using **`if: always()`** helps inspect outcomes when the runner stays alive; if the runner is cancelled or times out, branch protection/monitoring must catch **missing results**. For production, pin actions and scanner images by reviewed SHA/digest, enforce least-privilege CI tokens, and withhold secrets from untrusted PRs.

## 21. Protecting code, HTTP evidence, and scan rules themselves

Custom rules and scan scripts often run with elevated access: reading entire repositories, proxying services, holding staging accounts, or writing artifacts. **Rule authoring becomes a supply-chain/security governance concern**, not mere config.

### Access and integrity controls

- **Code-review custom rules/scripts:** prevent any single person from silently altering release gate logic.
- **Least privilege:** SAST jobs need read-only source access when not uploading; DAST jobs hold test credentials, never production credentials.
- **Do not trust unreviewed PRs:** never execute untrusted PR code/scripts in jobs with secrets or internal network access.
- **Version pinning:** record scanner versions, rule pack revisions, CodeQL query packs/DB setups, and ZAP add-ons/scripts.
- **Artifact integrity:** bind reports to run IDs, source revisions/deploys, timestamps, scope, and errors.
- **Redaction:** strip `Authorization`, `Cookie`, API keys, access tokens, signed URLs, PII, and private data from tickets.
- **Access control/retention:** raw traffic/source snippets can be sensitive; enforce RBAC and retention lifecycles.
- **Egress/scope:** active ZAP must never exceed permitted targets/routes/methods; enforce RPS, timeouts, stop conditions, and cleanup.

### Reducing risk when writing ZAP scripts

A passive script meant only to **inspect response headers** must never quietly open out-of-scope network connections, exfiltrate data to third parties, or mutate sessions. Active scripts demand stricter **peer review** because they send requests. Use mock backends and resettable fixtures; never probe external systems without approval.

## 22. Exercise 1 — Choosing the right custom rule approach for the target

You are given three tasks:

**A.** In JavaScript source, ban calling **`eval`** outside one designated test module.

**B.** In Java/Spring, trace HTTP request data flowing through services/helpers to SQL query text.

**C.** In staging, detect HTML responses violating the organization's Content-Security-Policy header across a set of routes.

### Questions

1. For A, should you start with a pattern rule, a taint query, or active DAST? Why?
2. For B, what is the minimum explainability requirement? Is a query reporting only the filename sufficient?
3. For C, how do a custom passive check and crawling differ in role?
4. Can one shared precision/recall suite rank all three tasks?
5. When may custom rule A or B become a required merge gate?

### Answers

**1.** A is **structural code**; a Semgrep pattern or CodeQL AST query fits well. Active DAST is unnecessary to find a banned API call in source. Scope/exclusions should be precise, with fixtures covering function names, wrappers, and comments/strings.

**2.** B requires at least **source, propagation, sink, file/line/revision, and controls to verify**; a CodeQL path-visualization query or well-configured Semgrep taint rule provides much stronger evidence than a generic message. You still must inspect parameter binding, control flow, and framework models. A sink-only query can be a signal, yet falls short of explaining interprocedural paths.

**3.** The passive check inspects **already-collected HTTP responses**; crawling/browser/API tests generate **in-scope traffic** so responses exist for passive inspection. Having a passive rule does not prove every route was checked.

**4.** No. A/B are SAST targets on code; C is runtime HTTP. You can share an evidence rubric, yet test cases, labels, and confusion matrix units must remain separate.

**5.** Only after drafting specifications, positive/negative/edge fixtures, measuring precision/recall/coverage, verifying rule triage reliability, stabilizing runtime, ensuring fail-safe behavior on rule errors, and establishing clear owners/rollback. Never make an uncalibrated new rule block every PR.

## 23. Exercise 2 — Computing metrics and improvement decisions

A team tests a new rule across **100 independently labeled cases**, comprising **30 positive / 70 negative**. The rule catches 24 positives, misses 6 positives, and falsely flags 7 negatives.

### Questions

1. Compute TP, FN, FP, TN, precision, recall, and FPR.
2. If each false positive takes 15 minutes to review, how much review time do the 7 false positives create?
3. If all six false negatives occur at an unmodeled sensitive sink, what should be adjusted?
4. If a ruleset update reduces alert counts while parse errors rise, can that be called an improvement?

### Answers

**1.** TP=24, FN=6, FP=7, TN=63; precision≈77.4%; recall=80%; FPR=10%.

**2.** `7 × 15 = 105 minutes`, or **1 hour 45 minutes** in the test suite. Real deployment cost depends on occurrence frequency and PR volume.

**3.** Add source/sink/framework models, expand coverage, or choose another engine/query—not just tweaking messages or severity. Re-run on the missed positives to confirm the root improvement.

**4.** Insufficient basis. Keep scope/ground truth constant and separate new ruleset outputs from **unscanned files**; parse errors must never count as true negatives.

### Rule testing lab task

Design a **golden test set** with columns:

~~~text
Case ID | Language/framework | Source | Sink | Expected label
Reason for label | Tool output | Match location/trace
Reviewer verdict | Runtime | Missing coverage | Notes
~~~

To measure explainability, add **reviewer time** and **missing information**. When one case spawns multiple alerts, define deduplication rules aligned with the benchmark unit.

## 24. Exercise 3 — Distinguishing SAST and DAST evidence quality

Consider four hypothetical observations:

| ID | Tool | Evidence |
| --- | --- | --- |
| O-1 | Semgrep | `message.js:18` uses `innerHTML`, structural pattern |
| O-2 | CodeQL | URL query → helper → `innerHTML` on the same revision |
| O-3 | ZAP | `GET /notices` reflects marker inside HTML response |
| O-4 | Browser test | Marker creates an HTML DOM node on the exact deploy and role |

### Questions

1. Does O-1 alone prove XSS?
2. Is O-2 a runtime trace?
3. Does O-3 prove the browser parses the marker as HTML?
4. How does O-4 improve evidence quality?
5. Should all four merge into one issue merely for sharing CWE-79?
6. After switching to `textContent`, what must be retested?

### Answers

**1.** No. O-1 only shows an HTML assignment pattern.

**2.** No. O-2 is **static dataflow**, which does not prove the request ran in the deployed environment.

**3.** Not yet. A marker in an HTTP response may be escaped or reside inside JSON, a comment, or a non-HTML context.

**4.** O-4 proves **concrete DOM behavior** on the exact deployment/role, supporting HTML parsing. It still does not automatically prove script execution or final impact.

**5.** No. Verify revision, route-to-component mapping, shared source/sink, and root cause. Sharing a CWE or page name is insufficient.

**6.** Verify input renders as **plain text** without creating HTML nodes; re-run SAST on the fix commit; run browser/API retests on the deployed fix; inspect other components/callers using that helper and confirm coverage.

## 25. Common mistakes when evaluating tools

| Mistake | Consequence | Right practice |
| --- | --- | --- |
| Picking the scanner with the most findings | High noise/unhelpful duplicates | Use ground truth, precision/recall, and reviewer time |
| Picking the scanner with the fewest findings | Missed bugs or incomplete scans | Check coverage, FNs, and scan completeness |
| Comparing ZAP to CodeQL by source line counts | Mismatched observation units | Evaluate SAST and DAST use cases separately |
| Treating structural matches as exploit proof | False positives and wrong severity | Review source–sink, guards, runtime when needed |
| Treating CodeQL `codeFlows` as runtime traces | Claims outrun evidence | State clearly that paths follow a static model |
| Treating reflected markers as confirmed XSS | Unverified DOM context | Run corresponding browser/runtime tests |
| Polished rule messages inventing sources | Fake explainability | Bind explanations strictly to raw evidence |
| Testing only positive cases | Artificially high precision | Add independent negative/edge cases |
| Counting raw alerts as TP units | Multi-path double counting | Define case/root-cause units and deduplicate |
| Curating samples purely from Scanner A's findings | Biased benchmark | Independent gold set and reviewers |
| Ignoring failed runs | Hides reliability/coverage gaps | Track completion rates separately |
| CodeQL build fails yet reports 0 findings | False sense of clean code | Mark incomplete/failure, fix, and rerun |
| ZAP scans login and counts private scope | Unchecked routes/roles | Auth preflight and operation matrix |
| Unversioned custom rules | Unreproducible results | Pin rules/queries/scripts and engines |
| Global suppression for one false positive | Widespread false negatives | Narrow suppression with evidence, expiry, and owner |
| Rule updates silently shift baseline | Hides security debt | Review changes, maintain changelogs |
| Passing secrets to untrusted PR scripts | Credential/source/data leak | CI least privilege and isolation |
| Comparing license prices only | Ignores reviewer/CI/staging costs | Compute total cost of ownership |
| Storing raw ZAP traffic with unmasked cookies | Introduces a new vulnerability | Redaction, RBAC, and retention |

## 26. Pre-decision checklist

**Needs and scope**

- [ ] Concrete threat model and security questions exist.
- [ ] Use cases categorized into source code, dataflow, configuration, or runtime behavior.
- [ ] Relevant languages/frameworks, repositories/builds, and staging operations/roles chosen.
- [ ] Tool version/edition confirmed to include required features.
- [ ] Owners assigned for rules, reports, and remediation.

**Custom rules**

- [ ] Rule specs cover sources/sinks/guards and out-of-scope cases.
- [ ] Positive, negative, and edge fixtures independently labeled.
- [ ] Clear deduplication rules and confusion-matrix units defined.
- [ ] Precision, recall, false negatives, and reviewer cost measured.
- [ ] Runtimes, builds, query/script timeouts, and rule versions verified.
- [ ] Peer review, changelogs, rollbacks, and time-bound suppressions established.

**Explainability and evidence**

- [ ] Findings include rule ID, location, and exact commit/deploy.
- [ ] Structural matches, taint/path queries, and runtime HTTP observations distinguished.
- [ ] Traces or expected/observed outputs align with real tool capability.
- [ ] Sources, roles, or exploits never inferred solely from CWE or message text.
- [ ] Reproduction steps, fixtures, auth state, scan scope, and limitations recorded.
- [ ] Raw evidence protected, redacted, retained per policy, and referenced safely.

**CI/CD and operations**

- [ ] Scanner errors, parse/build errors, timeouts, and auth loss never treated as “0 findings.”
- [ ] Fast/deep profiles and required checks aligned with events and risk.
- [ ] New rules graduate through shadow/warn before becoming blocking gates where appropriate.
- [ ] Results include tool/ruleset versions, scan scope, run ID, and reviewer verdicts.
- [ ] DAST runs only with permission, staging, request caps, and safety controls.
- [ ] Rule authors cannot self-disable branch protection or expose secrets to untrusted PRs.
- [ ] Schedule exists to re-evaluate performance and FP patterns across stack upgrades.

## Remember

**SAST/DAST tool selection must rest on what needs proving, not brand names or alert counts.** For **Semgrep**, evaluate pattern/taint expressiveness, rule testing, and noise; for **CodeQL**, evaluate program modeling, dataflow paths, query cost, and explainability; for **OWASP ZAP**, evaluate HTTP/runtime evidence, auth/operation coverage, and active-testing safety. A strong finding delivers **clear provenance, exact location, explained mechanism, transparent limitations, and reproducible fix verification**. Custom rules require **independent test suites, precision/recall, reviewer feedback, ownership, versioning, and CI/CD failure handling**. Above all: **many alerts do not mean good, few alerts do not mean safe, and a persuasive explanation never substitutes for concrete evidence.**
