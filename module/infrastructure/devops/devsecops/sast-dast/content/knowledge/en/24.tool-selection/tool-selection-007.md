# Testing Tools with Intentionally Vulnerable Code and Authorized Test Applications

## 1. The tool-selection problem: evaluate empirically, not by product name

A DevSecOps team wants to choose **Semgrep**, **CodeQL**, **OWASP ZAP**, or a combination of all three. Comparing feature lists on a marketing page only answers “what does the tool claim it can do?”; it never answers the more critical question: **with the team's code, frameworks, applications, permissions, and CI/CD, which issues does the tool actually detect, what does it miss, and how much verification effort does it generate?**

A practical test is building a **suite with known right answers**: code intentionally containing security flaws, fixed counterparts and benign look-alike cases, plus an authorized lab application to observe runtime behavior. You then run each tool under **identical controlled conditions**, recording **detection evidence, scan duration, coverage, false alarms, and maintenance cost**.

This is the lesson **“Testing Tools with Intentionally Vulnerable Code and Authorized Test Applications”** in the **Tool Selection** chapter of the **DEVSECOPS_SAST_DAST** module. The module's goal is distinguishing static **SAST** from dynamic **DAST**, selecting techniques matched to source code and running applications, reading/verifying results, handling false positives, and integrating into **CI/CD**. This lesson provides a **verifiable proof-of-concept (PoC) methodology**, without promoting any tool as universally best.

### 1.1. After this lesson, you can

1. Define **scope and authorization preconditions** before any SAST/DAST test.
2. Design **intentionally flawed, safe, and edge samples** with clear *ground truth*.
3. Test **Semgrep** on code patterns/rules and recognize the exact bounds of each match.
4. Test **CodeQL** with code databases/query suites and explain source-to-sink paths.
5. Test **ZAP** on a lab application, distinguishing passive/active scans, authentication, and API coverage.
6. Verify findings via controls **without causing real side effects or touching unauthorized assets**.
7. Compute and interpret **precision, recall, false positives, false negatives, coverage, runtime, and operational cost** without wrong denominators.
8. Write a **reproducible comparison report** and decide the right tool mix across PR/build/staging/CI.

**Critical boundary:** Every intentionally vulnerable application must run **inside a lab/sandbox explicitly owned or authorized**. Never use lesson payloads to probe or exploit live websites. Never connect flawed sample code to real data, production secrets, payment gateways, real email/webhooks, shared storage, or networks holding out-of-scope assets.

## 2. SAST and DAST observe different types of evidence

| Aspect | Semgrep (SAST) | CodeQL (SAST) | OWASP ZAP (DAST) |
| --- | --- | --- | --- |
| Primary input | Source code, pattern/taint rules per engine/mode | Code database, queries/models, matching build/extraction | HTTP/API traffic and running application |
| Typical strengths | Explainable patterns, custom rules, fast feedback | Query-driven semantic/dataflow analysis, code paths | Responses, headers, cookies, in-scope runtime behavior |
| Detection examples | Dangerous API calls, anti-patterns, rule-based taint | User input reaching SQL/command/redirect sinks per model | HTTP config, data reflection, certain injection behaviors |
| Needs deployed app? | Usually no | Usually no, though may need build/extract | Yes |
| Knows real session/tenant? | Not fully on its own | Not fully on its own | Can observe when testing valid identities/fixtures |
| Main blind spots | Missing models/rules, dynamic reflection, runtime config | Unmodeled custom frameworks, missing extraction, runtime state | Undiscovered routes, broken auth, untriggered workflows |
| Evidence to review | File/line/match/trace | Query ID, source→sink path, and assumptions | Request/response, actor/role, positive/negative controls |
| What “0 alerts” means | No match within executed scope/rules | No result in analyzed code/queries | No alerts on tested traffic/payloads |

Two SAST engines can flag **the same pattern under different models**; DAST may flag a symptom at an endpoint without **proving** it stems from the SAST-identified sink. Therefore never compare quality by **raw alert count** alone, nor treat two tools “agreeing” as automatic proof of exploitability.

### 2.1. Real selection questions

- Does the project need **fast pull-request feedback** or deeper scheduled analysis?
- Are languages/frameworks and **custom wrappers** covered by rule/query models?
- Does most risk reside in **source code** or **HTTP/session/authorization behavior**?
- Can you stand up **isolated staging, test identities, and synthetic data** so DAST reaches business flows?
- Does the team have capacity to **review findings and tune rules**, or need lower-noise output?
- Does CI/CD require **SARIF/JSON, fingerprints, baselines, secret controls, and cleanup**?

Each requirement needs its own **test case and metric**. Never choose a tool because it produces more findings on a repository lacking ground truth.

## 3. Authorization conditions: “test application” must be strictly defined

### 3.1. Three valid target types

1. **Team-written lab code:** e.g., intentionally unsafe Java/Python containing synthetic data and never deployed to production.
2. **Intentionally vulnerable training apps:** only instances **self-deployed/authorized by the admin**, such as training apps fetched from trusted sources and run in an isolated sandbox.
3. **Product staging:** scan strictly under a **written scope document naming approver, window, identities, endpoints, and impact limits**. Staging does not automatically equal a safe sandbox.

The name of a “vulnerable training” app grants zero permission to test **someone else's public deployment**. Every DAST session requires proof of ownership/authorization for the exact target.

### 3.2. Minimum authorization document

~~~text
Experiment: TOOL-POC-LAB-01
Application owner: AppSec training team
Targets: lab containers in isolated, owner-controlled network
Permitted timeframe: scheduled workshop run
Permitted testers: named team members / scoped service identities
Allowed methods/routes: explicit allowlist per test case
Data: synthetic fixtures only
Network egress: blocked except approved internal lab dependencies
Dangerous operations: real payment/email/delete/export prohibited
Traffic limits: approved request/concurrency/time budget
Stop conditions: repeated 5xx, resource exhaustion, unexpected egress
Cleanup: remove synthetic records, queues/index entries, revoke test tokens
Evidence: redacted, access controlled, retained per policy
Approver and escalation: lab owner
~~~

A **host string** in a report is not enough to prove scope. Record **DNS/host, port, container/deployment ID, and environment** to avoid scanning the wrong server sharing a reused hostname.

### 3.3. Actions excluded from the PoC

- Sending data to **external callbacks/webhooks/receivers** not owned by the team.
- Reading or exploiting **real user data** to demonstrate impact.
- Running **destructive SQL, OS commands, file deletions, credential dumping, or exfiltration**.
- Brute-forcing, stress-testing, or exceeding rate-limit quotas without dedicated scope.
- Disabling TLS validation on shared clients or placing test identities on untrusted runners.
- Exposing intentionally flawed services to the public Internet for arbitrary probing.

Samples in this lesson use **harmless markers, assertions, responses/statuses, and code-path checks**—sufficient to measure tool capability without real impact.

## 4. Minimum lab architecture

~~~mermaid
flowchart LR
    D["Learner machine or lab CI"] --> S["Semgrep / CodeQL on source"]
    D --> R["Isolated DAST runner / ZAP"]
    R --> W["Intentionally vulnerable app"]
    W --> DB["Synthetic DB / fixture API"]
    W --> IDP["Test identity provider"]
    W --> F["Fake email/payment/webhook sinks"]
    R --> EV["Redacted evidence"]
    S --> EV
    EV --> G["Ground-truth comparison / triage"]
~~~

All components reside inside a **team-controlled network and environment** with zero arbitrary links to production. The lab should easily **reset** to a clean snapshot between runs and log verification data containing no real records.

### 4.1. Component inventory

| Component | Purpose | Conditions for valid testing |
| --- | --- | --- |
| **Lab repository** | Holds flawed code and fixed code | Pinned commit, clear license/source, no real secrets |
| **Build runner** | CodeQL extraction, test/unit compile | Pinned toolchain and dependencies |
| **Lab application** | Exposes known HTTP/API behaviors | Dedicated container, not publicly exposed |
| **Synthetic database** | Holds objects/tenants for positive/negative tests | Resettable, no copied production data |
| **Test IdP** | Issues valid user A/B/admin tokens | Short-lived, right audience/scope, revocable |
| **Fake integrations** | Absorbs email/payment/webhooks | Never routes to external services |
| **ZAP runner** | Observes and sends authorized HTTP requests | URL/method allowlist, request quota |
| **Ground-truth ledger** | Records “intentionally flawed/safe/not applicable” | Reviewer independent of scanners |
| **Report store** | Stores raw and normalized evidence | Redaction, ACLs, retention, traceability |

### 4.2. Why is network isolation required?

An app intentionally containing **open redirect, SSRF, SQL injection, or path traversal** can be abused unexpectedly if hosted with routes to metadata services, storage, or internal systems. Network and egress isolation act as **technical guardrails**, not mere reminders. Even with synthetic data, an active ZAP scan can fill logs, queues, or databases without quotas and resets.

### 4.3. Staging needs “identity locks”

~~~text
Lab release name: sast-dast-poc
Source commit: training-commit-001
Container image digest: recorded-by-build
Deployment ID: isolated-lab-run-001
Fixture set: benchmark-fixtures-v1
Tool/ruleset versions: recorded-for-every-scan
Approved test identities: user-a, user-b, reviewer
~~~

If CodeQL scans commit **A** while ZAP hits a deployment built from commit **B**, you cannot claim both measured the same bug version. Every observation must record **commit, build, target, and timestamp**.

## 5. Verification methodology: hypothesis, test, and control

Every test case must start from a **security property to evaluate**, never from a payload copied off the Internet.

~~~text
Security property:
  API must not return user A's private data to user B.

Seeded vulnerable variant:
  Repository looks up object by ID without checking owner.

Safe variant:
  Service checks ownership/tenant/sharing policy.

Positive control:
  A reads permitted object A.

Negative control:
  B (valid token) reading object A is denied.

Expected scanner role:
  SAST can review guards/dataflows;
  DAST/API logic tests verify behavior with test identities.
~~~

### 5.1. Four case categories

| Group | Purpose | Example |
| --- | --- | --- |
| **Seeded vulnerable / positive** | Tool should detect or help confirm known weakness | Concatenating input into SQL syntax |
| **Fixed / negative** | Tool should stop flagging the same issue post-fix | `PreparedStatement` bound parameters |
| **Benign look-alike** | Measures false alarms on suspicious-looking valid code | Raw HTML inside an unused non-prod fixture |
| **Coverage challenge** | Evaluates limits when routes/identities/models are absent | BOLA on a route distinguishable only by user B |

**Ground truth must be locked before inspecting reports**, verified by at least one reviewer inspecting source or running independent checks. Treating whatever a scanner flags as “true” creates **circular validation**.

### 5.2. Paired controls varying only one condition

For each case, build a **vulnerable vs. fixed** pair from the same baseline, changing only the **target flaw**—e.g., string concatenation vs. parameter binding. Never simultaneously swap frameworks, databases, routes, compiler versions, and rulesets: when outputs differ, you will not know why.

In runtime tests, hold **app image, roles/tenants, fixtures, HTTP methods, content types, and proxy settings** constant across positive/negative runs. Vary one **policy-relevant variable** at a time.

### 5.3. Three evidence types

- **Static evidence:** file/line, source→propagation→sink, rule/query assumptions, actual code/guards.
- **Dynamic evidence:** redacted requests/responses, sessions/roles, observed business outcomes in synthetic fixtures.
- **Decision evidence:** reviewer-confirmed ground truth, TP/FP disposition, scope, limitations, and remediation tests.

An **HTTP 500** is only an *observation*, not proof of SQL injection. A **200** is only a status, not proof private object data leaked. A SAST trace shows a **model-possible data path**, not guaranteed reachability in the live deployment.

## 6. Building a ground-truth benchmark

### 6.1. Sample case ledger

| Case ID | Bug class / property | Code variant | Runtime case | Truth | Tool expectations |
| --- | --- | --- | --- | --- | --- |
| SQL-01 | SQL syntax injection | String concatenation | Search fixture | Vulnerable | SAST flags; DAST may show signals |
| SQL-02 | Parameterization | `PreparedStatement` | Search fixture | Fixed | Does not flag the same bug |
| REDIR-01 | Open redirect | Redirect target from query | Redirect to lab receiver | Policy-vulnerable | SAST/DAST per rules |
| REDIR-02 | Route allowlist | Server-side route map | Internal routes only | Fixed | Old bug no longer flagged |
| AUTH-01 | Object-level authorization | Load object by ID, missing guard | B reads A with valid token | Vulnerable | API logic test catches; SAST per model |
| AUTH-02 | Object ownership check | Principal/tenant guard | B cannot read A | Fixed | Negative test passes |
| XSS-01 | Unsafe HTML sink | Render untrusted HTML | Synthetic marker hits DOM sink | Needs controlled proof | Complementary SAST/DAST/browser |
| XSS-02 | Contextual encoding | Render as text | Marker appears as literal text | Fixed for this sink | No execution |
| TLS-01 | Disabled cert verification | Insecure client option | TLS fixture | Vulnerable code pattern | SAST detects easily |
| TLS-02 | Proper trust/hostname check | Approved trust store | Bad cert rejected | Fixed | TLS client test |
| COV-01 | Auth scanner miss | Code unchanged | DAST token expired | Scan setup failure | Never treat 0 alerts as PASS |

**Expectations align with configured tool capabilities**, not forcing every tool to catch every case. For example, ZAP does not directly inspect outbound Java TLS client source; Semgrep cannot prove user B actually retrieves A's order at runtime.

### 6.2. Every case needs metadata

~~~yaml
# Illustrative fixture manifest, not an official tool schema.
case:
  id: SQL-01
  class: input_to_sql_syntax
  language: java
  framework: spring-lab
  variant: vulnerable
  asset: synthetic-search-api
  ground_truth:
    status: VULNERABLE
    reasoning: user_data_concatenated_into_sql_syntax
    reviewer: authorized-lab-owner
  expected_tests:
    - source_to_sink_review
    - parameterized_sql_regression
  runtime:
    environment: isolated-lab
    identity: test-reader-lab
    side_effects: readonly_synthetic_db
  safety:
    external_egress: denied
    cleanup_required: false
~~~

**Keep ground truth out of scanner inputs when measuring autonomous detection.** Store the ledger in an independent evaluation system, then map findings by **case ID/path/asset**.

### 6.3. Do not count one root cause multiple times to inflate scores

If a CodeQL query reports **three paths** through the same unsafe helper, you have three observations yet only **one root cause**. Evaluations should report both **root-cause detection** and **affected-path coverage**, never turning duplicate paths into three “independent vulnerabilities” to boost recall or precision.

## 7. Preparing two SQL code variants: intentionally flawed and fixed

An SQL injection pair evaluates both **pattern recognition** and **source-to-sink reasoning**. Test data uses a few synthetic records, and the DB account holds only **SELECT** rights on the lab table. Never place an intentionally weak SQL endpoint on a network holding real data.

### 7.1. Vulnerable variant (Java/JDBC lab)

~~~java
// VULNERABLE: exists only in lab branch/fixture, NEVER deploy to production.
class UnsafeSearchRepository {
    private final java.sql.Connection connection;

    UnsafeSearchRepository(java.sql.Connection connection) {
        this.connection = connection;
    }

    java.sql.ResultSet findByCategory(String category)
            throws java.sql.SQLException {
        java.sql.Statement st = connection.createStatement();
        String sql = "SELECT id, category FROM lab_docs WHERE category = '"
                + category + "'";
        return st.executeQuery(sql);
    }
}
~~~

**Weakness:** `category` may originate from untrusted input; it is concatenated directly into **SQL syntax** and run via `Statement`. Production code would also manage `ResultSet`/`Statement`/`Connection` lifecycles; here it illustrates **source-to-sink** only, not a complete repository design.

Flow to evaluate:

~~~text
HTTP query category
  -> controller parameter
  -> service argument
  -> UnsafeSearchRepository.findByCategory
  -> string concatenation
  -> Statement.executeQuery
~~~

**Destructive payloads are unnecessary** to confirm the source anti-pattern. DAST can observe responses on a **synthetic DB** using harmless inputs and cross-check lab query loggers without touching out-of-scope tables.

### 7.2. Safer variant

~~~java
// SAFE for SQL VALUE binding; manage full resource lifecycles in real code.
class SafeSearchRepository {
    private final java.sql.Connection connection;

    SafeSearchRepository(java.sql.Connection connection) {
        this.connection = connection;
    }

    void findByCategory(String category,
            java.util.function.Consumer<java.sql.ResultSet> consume)
            throws java.sql.SQLException {
        String sql = "SELECT id, category FROM lab_docs WHERE category = ?";
        try (java.sql.PreparedStatement stmt = connection.prepareStatement(sql)) {
            stmt.setString(1, category);
            try (java.sql.ResultSet rows = stmt.executeQuery()) {
                consume.accept(rows);
            }
        }
    }
}
~~~

`PreparedStatement` **binds values as data**, not SQL syntax. Note that **table/column names, `ORDER BY` directions, and structural identifiers** cannot be bound via value placeholders in every driver; those require **identifier mapping/allowlists**. This pair illustrates **SQL value handling**, not proof the entire system is secure.

### 7.3. SAST and runtime checks

| Test | On unsafe | On safe | What is learned |
| --- | --- | --- | --- |
| Semgrep rule flagging `Statement`/raw SQL | Should match | Should not match (or logs FP) | Measures rule precision |
| CodeQL SQL injection query | Should trace flow if model suffices | Should not raise the same taint-to-SQL alert | Measures query dataflow and models |
| Source-to-sink review | Shows string concatenation into SQL syntax | Shows parameter binding | Confirms ground truth |
| API test on synthetic DB | Fixture inputs return contract-valid rows | Same | Confirms functionality remains intact |
| Negative test with malformed input | May leak errors/shift behavior | Must be treated strictly as data | Verifies validation and error hygiene |

Vulnerable sample code that **fails to compile/build** makes a poor CodeQL benchmark when extraction is required; keep samples **compilable, dependency-pinned, and paired with clear test cases**.

## 8. Open redirect sample: input controlling redirect target

Open redirects clearly illustrate comparing **SAST rules, HTTP responses, and business policies**—yet never target third-party URLs. Use only an **owned lab receiver** inside an authorized network.

### 8.1. Intentionally flawed sample

~~~java
// Hypothetical lab controller: target read directly from query param.
@GetMapping("/lab/continue")
void continueFlow(@RequestParam String next,
                  jakarta.servlet.http.HttpServletResponse response)
                  throws java.io.IOException {
    response.sendRedirect(next);
}
~~~

If policy requires redirecting only to approved internal routes, letting callers pick arbitrary URLs is a **redirection policy violation**. Check how the framework/browser handles encoding, relative URLs, hosts, and redirect chains; never assume exploitability solely from the parameter name `next`.

### 8.2. Safer route-ID lookup

~~~java
private static final java.util.Map<String, String> ROUTES =
        java.util.Map.of("orders", "/lab/orders",
                         "home", "/lab/home");

@GetMapping("/lab/continue")
void continueFlow(@RequestParam String next,
                  jakarta.servlet.http.HttpServletResponse response)
                  throws java.io.IOException {
    String destination = ROUTES.getOrDefault(next, "/lab/home");
    response.sendRedirect(destination);
}
~~~

`next` serves strictly as a **key into a server-side route map**, never becoming the destination directly. In production, also inspect **base paths, URL normalization, and encoded variants** per framework, though mapping to predefined routes sharply lowers risk compared to arbitrary redirects.

### 8.3. Permitted evidence

- **Positive control:** `next=orders` → `Location: /lab/orders`.
- **Negative control:** an **unregistered route ID** → falls back to `/lab/home`.
- **Vulnerable variant:** when `next` targets a lab receiver outside the app allowlist, `Location` points there per observation.
- **Safe variant:** out-of-list targets are rejected.

Never test with real external hostnames or attempt to bounce browsers to third-party sites. ZAP may raise alerts depending on rules/traffic; if the tool merely observes `Location` without knowing policy, a reviewer must confirm the violation.

## 9. BOLA sample: only DAST/API tests prove actor-object policy

**Broken Object Level Authorization (BOLA)** occurs when an endpoint authenticates users yet omits **per-resource permission checks**. A SAST rule may flag `findById` lacking a guard, yet the guard could sit in middleware, another service, or a custom policy engine. Equally, DAST cannot guess that `A1` belongs to user A without fixtures and expected behavior.

### 9.1. Intentionally flawed code

~~~java
// Use only with repositories holding synthetic data and test identities.
@GetMapping("/lab/orders/{id}")
OrderView getOrder(@PathVariable String id) {
    return orderRepository.findViewById(id);
}
~~~

Suppose the route requires login yet the repository queries solely by **`id`** without binding **owner/tenant**. That forms a hypothesis requiring verification against real policy.

### 9.2. Principled fix

~~~java
@GetMapping("/lab/orders/{id}")
OrderView getOrder(@PathVariable String id, java.security.Principal principal) {
    Order order = orderRepository.findById(id)
            .orElseThrow(() -> new NotFoundException("order"));
    orderAccessPolicy.assertCanRead(principal, order);
    return mapper.toView(order);
}
~~~

**The function name `assertCanRead` alone does not guarantee safety**; inspect the implementation for roles, subject, tenant, sharing state, and alternate routes. This snippet intentionally sketches structure, not a standalone Spring app.

### 9.3. Mandatory positive/negative matrix

| Case | Caller | Object | Expected |
| --- | --- | --- | --- |
| P1 | User A, valid token | Order A1 owned by A | 200, exact synthetic A1 data |
| P2 | User B, valid token | Order B1 owned by B | 200, exact synthetic B1 data |
| N1 | User B, valid token | Order A1 owned by A, unshared | Must not return A's private data |
| N2 | User C, tenant B | Order A1 in tenant A | Must not leak cross-tenant data |
| C1 | Expired B token | Order A1 | 401 auth failure; **not** counted as a passed BOLA test |

If N1 returns **200 with an error body**, do not jump to confirmed BOLA; if N1 returns **403 because B's token expired**, object authorization remains unproven. Conclusions rest on **subject, fixture ownership, response body/state, and policy**.

### 9.4. Interpreting each tool's results

| Tool | What can it do? | Limitations |
| --- | --- | --- |
| Semgrep | Rules reviewing repository calls/guard patterns, taint if modeled | Doesn't know all ABAC rules/custom middleware |
| CodeQL | Traces paths/declarations tied to authz per query/model | Lacks tenant data and business sharing rules |
| ZAP | Exercises APIs/observes requests-responses with test sessions | Cannot auto-generate A/B matrices; needs API test orchestration |
| API integration test | Seeds fixtures and checks allow/deny against policy | Covers only explicitly written cases |

BOLA is a **tool-boundary checkpoint**, never a reason to dock SAST points simply because SAST cannot prove runtime business behavior alone.

## 10. XSS and output encoding sample: a marker does not prove script execution

A frontend lab stores synthetic comments and renders them. Two approaches:

~~~javascript
// UNSAFE if comment.body is untrusted HTML without proper policy/sanitizer.
target.innerHTML = comment.body;

// SAFER when requirement is plain-text display only:
target.textContent = comment.body;
~~~

For XSS samples, use a **harmless marker like `LAB_MARKER_047`** to trace storage/output paths. Seeing the marker in an HTML response proves only **data reached that location**, not browser script execution. Confirming execution requires a lab scenario using **browser instrumentation and non-destructive tests** approved by the owner—never cookie-stealing payloads or external callbacks.

### 10.1. Inspecting three render contexts

| Location | Source | Sink | Status to record |
| --- | --- | --- | --- |
| User view | Synthetic comment | `textContent` | Marker renders as text; do not assume all views are safe |
| Moderator view | Same comment | `innerHTML` | Inspect sanitizer, DOM context, and browser lab test |
| Export view | Data via server template | HTML/PDF renderer | Distinct sink with separate encoding/model |

Two SAST rules may flag sources/sinks in different files while ZAP sees one route. Never collapse everything into “XSS confirmed on every page” just because they share one comment record. Preserve **path, renderer, principal, and asset**.

### 10.2. Cleanup after stored-input tests

Every synthetic record may replicate across **DB, search indices, caches, queues, analytics, or fake notification sinks**. Post-test, record **fixture ID, cleanup state, and evidence**. If the marker lingers in an index, the run is not safely finished even if the scanner exited. Clean up even harmless markers per lab rules so later runs are not polluted.

## 11. TLS client sample and SAST boundaries

An easy anti-pattern for static rules is **disabling certificate or hostname verification** in an HTTP client. Yet syntax varies by language/library, and method names alone cannot tell whether code runs in production or strictly inside unit-test fixtures.

### 11.1. Misconfiguration sample in Python lab

~~~python
# UNSAFE: source example for scanner inspection only, sends no real requests.
def fetch_from_lab(url):
    import requests
    return requests.get(url, verify=False, timeout=3)
~~~

Principled safer version:

~~~python
# Use default verification or an owner-approved CA bundle.
def fetch_from_lab(url, approved_ca_bundle):
    import requests
    return requests.get(url, verify=approved_ca_bundle, timeout=3)
~~~

With mismatched SANs/CAs, TLS fixture tests must verify **the client rejects them**; internal environments use an **approved CA**, never `verify=False` just to turn tests green. Never carry a lab-only CA bundle over into production.

### 11.2. Negative controls for false positives

- `verify=False` inside an un-packaged/un-deployed test fixture: may be an **FP for production-reachability hypotheses**, requiring build and reachability evidence.
- A helper named `safeClient` that disables hostname verification internally: the function name proves nothing.
- An outbound TLS client unobserved by inbound HTTP DAST: ZAP missing it does not mean ZAP is weak within its designed scope.

### 11.3. Never infer severity from an isolated pattern

Disabling TLS verification can be high-impact when sending access tokens to external services, yet low-impact inside an un-packaged test fixture. **Rule severity** is a triage signal; evaluate **reachability, assets, credentials, trust boundaries**, and policy before prioritizing fixes.

## 12. Semgrep hands-on: test the rule first, evaluate coverage second

To evaluate Semgrep fairly, start with **a narrow rule having clear ground truth**, then expand to taint/dataflow rules or multi-language rulesets. Record the exact engine version rather than loading random rules and counting total alerts.

### 12.1. Simple rule on the Python TLS sample

~~~yaml
# Example Semgrep rule targeting a specific requests.get call form.
rules:
  - id: lab.python.requests-get-insecure-tls
    languages: [python]
    severity: WARNING
    message: "Review requests.get with TLS certificate verification disabled"
    pattern: requests.get(..., verify=False, ...)
    metadata:
      category: security
      weakness: tls-certificate-verification
      intended_scope: authorized-lab
~~~

This rule **targets only `requests.get` calls with literal `verify=False`** matching the pattern. It **does not** automatically cover `requests.post`, `Session.request`, wrappers, boolean variables set to `False`, or monkey-patched clients. If the rule misses an indirect helper, label that accurately as a **rule limitation**, not “Semgrep cannot handle TLS issues.”

Illustrative command once a **team-approved rule file** and lab code exist:

~~~bash
semgrep scan --config lab-rules.yml --json --output semgrep-results.json ./lab-src
~~~

**Neither `lab-rules.yml` nor `lab-src` is created in the current repository by this lesson.** This is an example learners build in a private sandbox. Check flags and syntax for your organization's Semgrep version; never run against unauthorized targets.

### 12.2. Testing the rule itself with paired snippets

| Source snippet | Expected with rule above | Why |
| --- | --- | --- |
| `requests.get(url, verify=False, timeout=3)` | Match | Matches exact syntax |
| `requests.get(url, verify=approved_ca, timeout=3)` | No match | Verification not disabled |
| `requests.post(url, verify=False, timeout=3)` | May miss | Rule specifies `get` only |
| `session.get(url, verify=False)` | May miss | Different receiver than `requests` |
| `requests.get(url, verify=flag)` with `flag=False` | May miss | Requires constant/dataflow analysis |
| Code in excluded files | Not evaluated | Coverage gap, not a negative sample |

After running, **map alerts to case IDs**. Inspect source lines and code paths rather than marking TP from pattern matches alone. A rule may match accurately while the production risk hypothesis fails because the file sits in an **un-deployed test source set**.

### 12.3. Escalating the test to SQL source→sink

For the SQL sample, test two configurations:

1. **Pattern rule** targeting raw `Statement`/SQL concatenation or direct calls; verify how many syntactic forms it catches.
2. **Taint/dataflow rule** defining request-input sources, SQL execution sinks, and parameter-binding sanitizers; check whether it tracks **controller → service → repository** or loses taint across helpers.

A rule spotting `Statement.executeQuery` alone cannot confirm SQLi—the query might be constant text. Conversely, a wrapper building SQL from input may be missed if unmodeled. Benchmarks need **vulnerable paths, safe paths, and benign look-alikes**.

### 12.4. What to record from Semgrep

~~~text
scan_id: LAB-SAST-SEM-01
tool_version: recorded
rule_set_id_and_version: pinned-lab-rules
commit: lab-source-001
language_and_file_scope: explicitly listed
scanner_exit_and_diagnostics: recorded
rule_id: lab.python.requests-get-insecure-tls
code_location: lab-src/tls_client.py
raw_result: kept in restricted report store
case_mapping: TLS-01
triage: confirmed pattern; deployment relevance to be assessed
~~~

Capture **skipped files, parse errors, and disabled rules**. “0 findings” in JSON output is meaningful only after verifying **the scanner ran cleanly on the target files and ruleset**.

## 13. CodeQL hands-on: build/extraction must be part of the measurement

CodeQL analyzes code extracted into a **code database** and runs queries/query suites. Compared to Semgrep, separate **tool failed to detect** from **tool never analyzed the code because build/extraction failed**.

### 13.1. Example CodeQL CLI flow for a Java lab

~~~bash
# Illustrative only on a Java lab with a valid Maven build.
codeql database create codeql-db --language=java --command="mvn -B -DskipTests package"

# Replace <approved-query-suite> with a reviewed query pack/suite.
codeql database analyze codeql-db <approved-query-suite> \
  --format=sarif-latest --output=codeql-results.sarif
~~~

This is a **command skeleton**, not runnable standalone unless the suite placeholder, Java/Maven/dependencies, and CodeQL CLI are installed. Auto-build capabilities, language identifiers, and query configs vary by version; consult **official docs for your exact tool version** before running. CodeQL does not require Maven for every language.

### 13.2. Four mandatory checks after extraction

1. Does the database contain **all modules** including SQL-01/SQL-02 and controllers?
2. Were there compile/dependency errors or **missing source/extracted file** warnings?
3. Did the query suite include the target SQLi/redirect analyses and **actually execute** them?
4. Does the CodeQL report include a **source→sink path** matching code, or only an inconclusive sink location?

If the database omits `UnsafeSearchRepository`, never count SQL-01 as a query **false negative**; it is a run **coverage failure**. Only when the database is complete and the query still misses the seeded path is it a **model/rule false negative** within that query's scope.

### 13.3. Recording flow paths instead of alert counts

~~~text
CodeQL observation:
  source: SearchController.category
  propagation: SearchService.filter
  sink: UnsafeSearchRepository.findByCategory -> Statement.executeQuery
  relevant commit: lab-source-001
  query ID/version: recorded
  code flow steps: preserved
  verification: reviewer must compare with fixture and actual source
~~~

CodeQL can emit **precision/security severity metadata** depending on queries and display products. **Query precision is not the probability each alert is TP**, and severity metadata is not automatically your lab CVSS/impact. When a query traces into `safeRouteRegistry` or a custom SQL wrapper, reviewers must inspect its implementation; **function names are not sanitizers**.

### 13.4. When CodeQL and Semgrep disagree

| Result | Plausible hypothesis | Next step |
| --- | --- | --- |
| Semgrep sees raw SQL, CodeQL misses | CodeQL rule/model/DB/flow missed path | Check extraction, query selection, source/sink models |
| CodeQL sees dataflow, Semgrep pattern misses | Flow crosses wrappers/helper functions | Check rule mode and wrapper coverage |
| Both flag, DAST misses | Unreachable route, wrong auth, missing DAST coverage, or fixed at runtime | Compare commit/image, session, routes, and data |
| Neither flags on safe variant | Potentially accurate | Confirm rules ran and negative controls pass; never assume all bugs gone |

**A clean scan with verified coverage still provides evaluation signal**; record **ground truth and eligible cases** to distinguish tool limits from test setup gaps.

## 14. OWASP ZAP hands-on: valid app and sessions before scanning

Unlike Semgrep/CodeQL, ZAP as DAST must observe a **running application**. Use ZAP Desktop or an approved automation setup, targeting strictly the **lab host** listed in your scope document.

### 14.1. Executing a controlled test run

1. Deploy the **exact variant lab image/commit**; confirm no real services sit behind it.
2. Verify **URL, host, port, TLS, egress, and Context/scope** against the allowlist.
3. Load the **API inventory or OpenAPI** for permitted operations.
4. Prepare test tokens/cookies, A/B roles, and **synthetic fixtures** for authenticated endpoints.
5. Run a read-only **positive control** proving the right principal and active business handler.
6. Let ZAP observe traffic and run **passive analysis** across approved scope.
7. Enable **targeted active scans** only for owner-approved endpoints/rules with quotas and stop conditions.
8. Run **API negative tests** or browser assertions for business logic ZAP cannot infer.
9. Verify **coverage, missing operations, warnings, side effects, and cleanup** before scoring.
10. Export a **redacted** report recording scan ID, plugins/risk/confidence, requests/responses, and limits.

### 14.2. Three testing tiers

| Tier | Activity | Value and limits |
| --- | --- | --- |
| **D0 — Preflight/Discovery** | Health, route inventory, authenticated positive control | Proves target/identity; does not test injection |
| **D1 — Passive/baseline** | HTTP history + passive rules | Spots cookies/headers/indicators; depends on traffic |
| **D2 — Controlled active/manual** | Bounded active rules and A/B/fixture tests | Probes deeper behavior; carries side-effect risk |

**`D0`/`D1`/`D2` are illustrative labels in this lesson**, not official ZAP tiers. Passive scanning does not mean **zero HTTP requests sent** if discovery/spidering still issues traffic; govern **all traffic generation**, not only active scan rules.

### 14.3. DAST plan template instead of random scanning

~~~yaml
# Illustrative test plan, NOT ZAP Automation Framework YAML.
dast_experiment:
  deployment: isolated-lab-image-001
  allowed_hosts:
    - app.lab.example.test
  allowed_operations:
    - GET /lab/search
    - GET /lab/continue
    - GET /lab/orders/{id}
  authentication:
    test_identities: [user-a-lab, user-b-lab]
    proof: positive_business_response_and_subject
  phases:
    - health_and_auth_preflight
    - approved_api_discovery
    - passive_scan
    - targeted_active_only_with_explicit_approval
    - authorization_negative_tests
    - cleanup_and_health_validation
  boundaries:
    external_redirects: do_not_follow
    payment_and_real_email: prohibited
    request_budget: approved_by_lab_owner
  evidence:
    redact_authorization_and_cookies: true
    preserve_rule_id_risk_confidence_and_http_context: true
~~~

Never blindly adapt this into a scan against an arbitrary URL. Real ZAP requires **Contexts, authentication/session handling, Users, scan policies, and automation jobs** matched to your installed version; attaching a token once does not prove session continuity across the scan.

### 14.4. Interpreting HTTP status codes carefully

| HTTP outcome | What it may mean | Must not infer |
| --- | --- | --- |
| 200 HTML login form | Redirect landed on login page | Protected API was tested |
| 200 JSON error | Contract returns error in body | Real user data received |
| 302 to IdP | Unauthenticated session | Crawler allowed to follow onto IdP |
| 401 | Missing/invalid authentication | BOLA guard blocked user B |
| 403 | Permission denied or WAF/CSRF block | All authorization is sound |
| 500 | Server/proxy/parser error | SQL injection confirmed |
| 200 synthetic object with right subject | Positive business path passes | All roles/tenants covered |

**DAST requires both observations and control conditions**, not raw request counts or alert totals.

## 15. Session and coverage preflight before scoring ZAP

### 15.1. Proving valid identity

~~~text
Identity: user-a-lab
Token type: approved access token
Issuer/audience/scope: validated for lab API
GET /lab/me:
  expected subject: user-a-lab
  expected tenant: tenant-a
  observed: matched synthetic identity
GET /lab/orders/A1:
  expected: owner A, fixture A1
  observed: correct synthetic object
Result: authenticated business preflight PASS
~~~

If an app has no `/me` endpoint, the app owner can provide an approved **business fixture or instrumentation** for verification. Never add debug endpoints leaking private claims to production just for scanner convenience.

### 15.2. Watch for mid-scan session expiry

A token valid at scan start can expire across numerous operations:

~~~text
10:00 /lab/me                 200 (user-a-lab)
10:10 /lab/orders/A1          200 (valid fixture)
10:20 token expiration
10:23 /lab/orders/B1          401
10:29 /lab/admin/audit        302 /login
10:35 scanner finished, alerts=0
~~~

**Never report “0 findings across all APIs”** here. Mark operations after 10:20 as **`AUTH_SETUP_FAIL`/`NOT_VERIFIED`**, refresh test tokens per process, and re-run only in-scope operations within quota—never use production refresh tokens or bypass MFA.

### 15.3. Coverage has multiple denominators

| Dimension | Denominator | Eligible numerator |
| --- | --- | --- |
| API operations | Required (service, method, route) tuples | Operations passing response/business assertions |
| Auth roles | Target roles/scopes | Roles with positive auth proof |
| BOLA cases | Actor-object-tenant pairs | Positive/negative cases with fixtures and assertions |
| Workflows | Business step sequences | Sequences completing with expected state |
| ZAP rules | Rules approved for target | Rules actually executed without unplanned errors |
| SAST modules | Target files/modules | Sources evaluated by parser/extractor |

Calling **`GET /lab/orders/{id}`** 100 times with an admin token proves nothing about A/B/tenant roles. If only public health/login routes ran, report **partial coverage** even if ZAP reports zero alerts.

### 15.4. “Scan health” gate independent of “security findings”

~~~mermaid
flowchart TD
    A["Tool completes"] --> B{"Exact build/ruleset/target?"}
    B -->|No| E["INVALID_SCAN"]
    B -->|Yes| C{"Required auth and coverage met?"}
    C -->|No| F["AUTH_FAIL / PARTIAL_COVERAGE"]
    C -->|Yes| D{"Unaccepted confirmed blockers?"}
    D -->|Yes| G["SECURITY_FAIL"]
    D -->|No| H["PASS within verified scope"]
~~~

If a tool emits no report, **never turn `null`/`unknown` into `0 findings`**. Limits due to **safety exclusions** need owners/reasons/alternative tests rather than being counted as executed.

## 16. Correlating outputs across all three tools by case ID

One bug can be viewed from multiple angles:

~~~text
Case SQL-01 (same source build and fixture)

Semgrep:
  raw SQL pattern at UnsafeSearchRepository

CodeQL:
  request.category → service → repository → Statement.executeQuery

ZAP:
  anomalous HTTP response on /lab/search with fixture input

Reviewer:
  code/dataflow proves SQL syntax concatenation;
  response reconciled against lab query logger.
~~~

Never claim **ZAP exploited SQLi** just from an HTTP 500, and never count three alerts as three independent vulnerabilities. If SAST ran on commit A while ZAP hit image B, perform **provenance reconciliation** before linking.

### 16.1. Relationship matrix

| Alert A | Alert B | Action |
| --- | --- | --- |
| Semgrep and CodeQL on same source/sink and build | Candidate same root cause | Review code path, link to canonical issue |
| CodeQL same sink, different sources | Multiple callers/paths | Preserve distinct source paths and affected assets |
| ZAP alerts with same CWE on different endpoints | Insufficient to merge | Check root cause/guard/owner per route |
| ZAP 200 letting user B read A's data + SAST missing guard | Likely same BOLA | Verify tokens, fixtures, policy, responses |
| Semgrep rule FP test-only, CodeQL TP production | Different dispositions | Keep TP/FP per occurrence |

**One canonical issue can hold multiple observations**, while preserving **source→sink, method, role, tenant, asset, verification, and regression test** per occurrence. Lowering alert counts does not automatically lower runtime risk.

## 17. Accuracy evaluation: confusion matrix requires units and ground truth

Once a benchmark has reviewed seeded vulnerabilities and fixed cases, classify outcomes:

| | Ground truth: Flawed | Ground truth: Clean |
| --- | --- | --- |
| **Scanner flags right flaw class within eligible scope** | **True Positive (TP)** | **False Positive (FP)** |
| **Scanner silent within genuinely evaluated scope** | **False Negative (FN)** | **True Negative (TN)** |

**Important:** A case skipped due to **unsupported language, missing CodeQL extraction, failed ZAP login, or unreachable operation** must not be forced into FN/TN for detection capability metrics. Report it separately under **coverage/eligibility**, then add compensating methods if the case is mandatory.

### 17.1. Scoring units

At least three options exist:

1. **Rule/callsite level:** did it match the exact flawed line/symbol?
2. **Root-cause level:** did the tool surface evidence pointing to the single root cause?
3. **Path/asset level:** did the tool/test identify each affected route, role, tenant, or asset?

Never mix units in the same ratio. If CodeQL flags three source→sink paths through one SQL builder, that may be **one root-cause TP and three path observations**; document the convention upfront.

### 17.2. Core formulas

\[
\text{Precision}=\frac{TP}{TP+FP}
\qquad
\text{Recall}=\frac{TP}{TP+FN}
\]

\[
\text{FPR}=\frac{FP}{FP+TN}
\qquad
\text{Specificity}=\frac{TN}{TN+FP}
\]

- **Precision:** among alerts in scope, how many are right?
- **Recall:** among known flawed cases actually evaluated, how many were caught?
- **FPR:** among truly clean cases, how many were falsely flagged?

When a denominator is 0, the rate is **undefined**—never default to 100%. Results hold only for **the exact sample set, ruleset, language, and conditions measured**; they are not the probability the entire app is bug-free.

### 17.3. Bounded calculation example

Suppose **20 eligible cases reviewed for ground truth**: 12 vulnerable and 8 fixed/benign. A scanner yields:

~~~text
TP = 9
FN = 3
FP = 2
TN = 6

Precision = 9 / (9+2) = 81.8%
Recall    = 9 / (9+3) = 75%
FPR       = 2 / (2+6) = 25%
~~~

These are **synthetic figures**, not real Semgrep/CodeQL/ZAP benchmarks. If 4 of 20 cases could not run due to missing coverage, report **`eligible=16, skipped=4`** and compute over the evaluated subset rather than silently keeping 20 or marking unevaluated cases negative.

### 17.4. “TP rate” in triaged alerts differs from recall

If a scanner emits 100 alerts, 20 are triaged, and 15 are TP, you can report a **15/20 TP rate among those 20 triaged**. You cannot compute **scanner recall** because you do not know how many real vulnerabilities the scanner missed. Measuring recall requires an **independent ground-truth suite**, not just the alert list.

## 18. Never conflate false positives, false negatives, and setup failures

| Situation | Proper classification | Action |
| --- | --- | --- |
| Semgrep flags `PreparedStatement`-bound code as SQLi | FP if evidence refutes hypothesis | Review rule context/sanitizer |
| CodeQL misses seeded path despite full extraction and relevant query | FN candidate | Review models, custom wrappers, query coverage |
| CodeQL lacks database for module containing path | **Extraction/coverage failure** | Fix build/scope before scoring FN |
| ZAP shows 0 alerts because all requests returned 401 | **Auth setup failure** | Fix identity and re-run in scope |
| ZAP flags XSS because marker echoed as encoded text | FP candidate for execution hypothesis | Browser/source review; never infer from marker alone |
| 500 on unusual query, cause unknown | **Needs verification** | Check lab logs, run control tests; never auto-mark TP |
| BOLA confirmed by A/B test yet missed by generic ZAP scan | Expected business-logic detection gap | Document tool limit, add API tests |
| Active scan skipped on destructive operations | **Approved exclusion/untested** | Mock/sandbox alternative; never count as TN |

**Not reproducible does not equal FP.** It could stem from expired tokens, wrong fixtures, WAFs, different code builds, unmet workflow steps, or already-fixed code. Record build, actor, test plan, constraints, and follow-up checks.

### 18.1. A narrowly scoped FP decision

~~~text
Finding: TLS-REVIEW-04
Tool hypothesis: Production client disables TLS verification.
Observation: verify=False in test fixture source.
Review:
  Build source-set excludes this file from deploy artifact.
  Production client uses approved trust store.
Disposition: FP for stated production-reachability hypothesis.
Reopen conditions: test helper imported into production path.
Reviewer and evidence: recorded.
~~~

Never mark every `verify=False` match an FP just because **one** file isn't deployed. A test helper could be packaged via a wrong build profile; require **artifact proof**, not folder names.

### 18.2. Model FNs vs. coverage FNs differ

If a Semgrep rule matches only direct `requests.get(..., verify=False)` while source uses `Session.get` or a wrapper, that is improvable **rule coverage**. If the CodeQL database skipped the file, that is an **analysis execution gap**. If ZAP missed a BOLA endpoint for lack of user B, that is a **runtime/identity coverage gap**. Each has a distinct fix; collapsing them into one FN rate obscures tool selection.

## 19. Selection matrix: practical capability beats marketed features

Evaluate across multiple criteria, each backed by **metrics and evidence**:

| Criterion | How measured in PoC | Interpretation |
| --- | --- | --- |
| Detection on seeded cases | TP/FN per eligible bug class | Does the tool catch known flaws? |
| Noise/precision | FPs in fixed/benign cases | How many false alerts must the team triage? |
| Trace quality | Source→sink paths, HTTP evidence, fix guidance | Can reviewers verify efficiently? |
| Coverage | Files/modules/operations/roles/tenants | How much of the target surface was actually tested? |
| Speed | Scan time and time to feedback | Fits pre-commit/PR/build/nightly? |
| Stability | Failures, flaky auth, parser/extraction errors | Does the pipeline run reliably? |
| Integration | SARIF/JSON, APIs, CI gates, baselines, ownership | Fits existing engineering workflows? |
| Customization | Rules/queries/plugins/models, maintenance cost | Cost to support custom frameworks? |
| Safety | Auth boundaries, active effects, egress, secret handling | Operates without introducing new risk? |
| Total cost | Compute, licenses, staff triage, false positives | Full cost beyond software price alone |

### 19.1. Conditional scoring without forcing universal weights

Model example:

~~~text
Criterion score: 0–5 (with definitions and evidence)
Weight: approved by engineering/security owners
Weighted score: sum(score * weight) / sum(weights)

Hard constraints:
  - Must support critical languages and assets.
  - Never scan out of scope.
  - Never pass production credentials to untrusted jobs.
  - Scan/report failures must be surfaced.
~~~

**Hard constraints cannot be offset by high scores elsewhere.** A tool with strong detection that cannot run safely or lacks production language support is unfit for that use case.

### 19.2. Sample results (illustrating reporting style only)

| Objective | Semgrep | CodeQL | ZAP |
| --- | --- | --- | --- |
| Fast source rules on PRs | Often well-suited | Can be heavier depending on build | Does not replace SAST |
| Source-to-sink semantic analysis | Depends on rules/engine | Well-suited when models and DB suffice | Does not read source directly |
| Runtime header/cookie observations | Not directly | Not directly | Well-suited with sufficient HTTP coverage |
| Object-level authorization A/B | Aids code review | Aids code review/queries | Needs API logic tests with roles/fixtures |
| Local no-app-start workflow | Well-suited | Depends on language/extraction | No |

This is a **qualitative comparison**, not an official ranking. Real benchmarks must use **your team's own PoC data**; versions, rulesets, languages, and staging setups can alter results.

## 20. Reproducibility: repeat runs and control confounding variables

A single-run PoC can be skewed by caches, tokens, rate limits, runner load, container startups, ruleset updates, or flaky dependencies. Run **multiple independent trials under comparable conditions** on the same suite when measuring stability and speed.

### 20.1. Variables to lock down

| Group | What to pin or record |
| --- | --- |
| Source | Commit, branch, vulnerable/fixed fixtures |
| Tool | Engine version, scanner flags, rule/query/plugin versions |
| Build | JDK/Python, compiler, dependency lockfile, build profile |
| Infrastructure | Runner CPU/RAM, image, cache policy, network conditions |
| Application | Image digest, deployment ID, feature flags, database fixture |
| Identity | Role, tenant, token validity window, expected scopes |
| DAST | Context, API inventory, auth method, request budget, scan policy |
| Report | Parser/schema, SARIF/JSON version, timestamps, and timezone |

Environments need not be bit-identical forever, yet you must know **what changed** between runs to explain anomalies. For instance, CodeQL's second run may finish faster due to caching; never treat it as a speed baseline without stating cache state.

### 20.2. Paired experiment design

~~~text
Run A1: Semgrep, vulnerable set, cold environment
Run A2: Semgrep, safe set, same tool/rule version

Run B1: CodeQL, vulnerable set, complete extraction
Run B2: CodeQL, safe set, same build/query version

Run C1: ZAP, vulnerable deployment, same test identity/fixture
Run C2: ZAP, fixed deployment, same approved operation plan

Repeat selected runs to measure stability and variance.
~~~

Ensure C1/C2 actually hit **two uniquely identified images**, not just switching local branches while staging keeps running the old container. Reset synthetic state, sessions, and browser contexts between runs.

### 20.3. Reporting timings properly

- Report **wall-clock duration** and **queue time** separately in CI.
- For CodeQL, report **database creation/extraction** and **analysis** separately.
- For Semgrep, separate **rule loading, scanning, and reporting** where instrumented.
- For ZAP, break out **deploy/readiness, auth preflight, discovery, passive, active, cleanup**.
- Report **median and spread** across runs rather than picking the single fastest run.

Fast runtimes never compensate for **skipping modules or endpoints**, and long scans do not automatically mean superior detection.

## 21. Operational cost and developer impact

### 21.1. Assigning tools across checkpoints

| Stage | Test in PoC | Decision criterion |
| --- | --- | --- |
| **Pre-commit** | Fast curated Semgrep rules/linters | Fast feedback, zero staging dependency |
| **Pull request** | Semgrep on changed modules, CodeQL when extraction is viable | Right detection and FP level, clear gates |
| **Build CI** | Full SAST, CodeQL databases, security unit tests | Module coverage and build provenance |
| **Isolated staging** | ZAP passive, targeted active, A/B API tests | Auth/operation coverage and side-effect safety |
| **Scheduled/nightly** | Full/deep scans and regressions | Cover blind spots and track historical findings |

Not every tool belongs at every stage. Fast Semgrep rules can run locally/on PRs; slower full CodeQL extraction fits builds or PRs per resource limits; ZAP requires a running app. Measure **actual time thresholds** in your PoC rather than borrowing benchmarks from other organizations.

### 21.2. Calculating total cost

~~~text
Total cost of ownership (TCO) for a tool mix =
  infrastructure/runner cost
  + licensing/contract cost if applicable
  + rule/query/plugin maintenance
  + triage and FP handling time
  + environment/credential/fixture maintenance
  + incident risk from unsafe scanning
  + onboarding/training effort
~~~

A zero-license tool can still burn heavy hours **tuning rules, triaging false alarms, and maintaining auth sessions**. Conversely, adding a complementary tool may cut late-stage fix costs despite lengthening pipelines. Evaluate the **actual workflow path**.

### 21.3. Rollout rules

1. Run a PoC on **the target languages/frameworks** and representative seeded cases.
2. Start in **report/observe mode** to establish baselines and measure FPs.
3. Triage findings with owners, evidence, and SLAs.
4. Promote stable, high-impact rules to **merge/build gates**.
5. Keep **scheduled full scans** for paths/rules omitted from every PR.
6. Monitor coverage shifts when rulesets, code, or frameworks update.
7. Never auto-block on every heuristic warning without triage/waiver workflows.

## 22. Combining tools: choose a “capability bundle” instead of one winner

An effective setup often combines tools:

~~~mermaid
flowchart TD
    A["Source commit / pull request"] --> B["Semgrep quick rules"]
    A --> C["CodeQL dataflow on suitable build"]
    A --> D["Security unit & integration tests"]
    B --> E["Triage: source + sinks"]
    C --> E
    D --> E
    F["Approved lab deployment"] --> G["ZAP passive + targeted active"]
    F --> H["A/B role and business tests"]
    G --> I["Triage: runtime evidence"]
    H --> I
    E --> J["Canonical issues + occurrences"]
    I --> J
    J --> K["Fix + regression by path/asset"]
~~~

### 22.1. Why not pick a “single winner”?

Semgrep brings fast feedback and easy custom rules; CodeQL adds semantic/dataflow depth; ZAP captures runtime application observations. **BOLA, permission policies, and business workflows** still demand targeted tests even with all three active. Good tool selection **assigns coverage to the right layer**, rather than forcing one scanner to inspect everything.

### 22.2. Matching by asset type

| Asset | PoC priority | Why |
| --- | --- | --- |
| Large Java REST API | Semgrep + CodeQL + API auth tests/ZAP | Source paths + runtime behavior |
| Frontend browser UI | Semgrep JS/TS + browser/ZAP observations | DOM sinks, cookies, CSP, rendering |
| Internal worker without HTTP ingress | SAST + dependency/config/security unit tests | Inbound ZAP lacks a target surface |
| GraphQL API | Resolver SAST + GraphQL operation tests, ZAP if suitable | One POST route hides many operations/fields |
| gRPC service | SAST + gRPC-aware integration tests, proxy/gateway checks | HTTP spiders miss protobuf methods |
| Shared auth library | SAST/dataflow + consumer regressions | One flaw affects multiple services |
| Configuration/TLS edge | Config checks + staging TLS/HTTP checks | Separates source from deployment behavior |

### 22.3. Keep untested areas visible in reports

If ZAP cannot test gRPC methods, never report “DAST PASS all APIs”; record **`gRPC NOT_TESTED / alternate harness required`**. If CodeQL lacks parser support for a generated-code tool, log the **coverage limitation** and add compensating checks. These gaps are **assurance gaps** to manage, not proven false negatives.

## 23. Case study: selecting a test suite for a Java API with frontend

### 23.1. Hypothetical context

The **`retail-lab`** team owns three pieces:

~~~text
Repository A: Java Spring Orders API
  GET /lab/orders/{id}
  GET /lab/search?q=...
  GET /lab/continue?next=...

Repository B: React Comments Portal
  POST /lab/comments (synthetic storage)
  GET /lab/moderation

Infrastructure:
  isolated staging
  synthetic DB, fake mail/payment sinks
  test IdP with A/B/support roles
~~~

The team wants **fast PR feedback** while also verifying **BOLA and stored XSS** before release. They choose a 10-case benchmark:

| ID | Ground truth | Type | Meaningful verification path |
| --- | --- | --- | --- |
| C01 | Vulnerable | Raw Statement SQLi | Semgrep/CodeQL + SQL fixture review |
| C02 | Fixed | Bound SQL parameter | Semgrep/CodeQL negative control |
| C03 | Vulnerable | Open redirect | Code pattern + HTTP `Location` |
| C04 | Fixed | Server route map | Negative control |
| C05 | Vulnerable | A/B BOLA | API logic test with valid tokens |
| C06 | Fixed | Ownership guard | API regression |
| C07 | Unsafe sink | Moderator `innerHTML` | SAST + browser lab proof |
| C08 | Fixed | `textContent` | Browser negative control |
| C09 | Vulnerable pattern | `verify=False` client | Semgrep source |
| C10 | Setup issue | ZAP token expiry | Auth/coverage gate |

### 23.2. Round 1: Semgrep alone

Hypothetical observations:

~~~text
C01: SQL rule flags raw Statement.
C03: redirect rule flags untrusted next → sendRedirect.
C07: frontend rule flags innerHTML.
C09: TLS rule flags verify=False.
C05: BOLA business logic unproven by selected ruleset.
~~~

This is not an actual Semgrep benchmark; values are **training scenarios**. It illustrates Semgrep's strength for **early source anti-pattern alerts**, conditioned on **rule quality, versions, framework models, and reviewers**. If C02/C04/C08 trigger alerts, triage FPs rather than treating every alert as real.

### 23.3. Round 2: Adding CodeQL

The team extracts the full Java module and runs an appropriate query suite. CodeQL clarifies:

- How HTTP `category` flows through services to the SQL sink.
- Which **controller path** calls the unsafe helper.
- A redirect path traversing a **custom route resolver** whose implementation needs review.

If CodeQL misses C01, check **database extraction, enabled queries, and custom wrapper modeling** before declaring an FN. If paths from two controllers converge on one sink, record **two paths/affected assets**, not two root causes unless justified.

### 23.4. Round 3: ZAP and API tests in the lab

The team deploys the exact image/commit, provisioning test accounts A/B and fixtures:

1. Preflight `/me` for A/B, verifying subject/scope.
2. A reads order A1: positive control.
3. B reads order A1: negative control.
4. Redirect test targets only the **owned lab receiver**.
5. Passive ZAP on approved traffic; active only on safe scoped endpoints.
6. Browser checks comment marker across user/moderator views.
7. Clean DB/index/queue records and revoke sessions.

**Hypothetical conclusion:** API tests catch C05 BOLA on the flawed version while generic ZAP raises no separate alert; ZAP adds evidence for redirects and HTTP headers. Thus the team adopts **Semgrep + CodeQL + ZAP/API test harness**, each with a clear role, rather than discarding ZAP for lacking object-ownership awareness or discarding SAST for lacking runtime behavior proof.

### 23.5. Illustrative decision

| Requirement | Chosen tool/process | Gate |
| --- | --- | --- |
| Catch obvious flaws in PRs | Reviewed Semgrep rules | New important findings require triage |
| Deep flows across Java services | CodeQL in PR/build | Valid extraction, confirmed blockers handled |
| Runtime HTTP, cookies, redirects | ZAP in staging | Target/auth/operation coverage and findings |
| BOLA/ABAC | A/B integration/API tests | Mandatory critical negative controls |
| Stored-input renderers | SAST + browser lab test | Contextual encoding, cleanup, and regression |
| Uncovered surfaces | Inventory + reviewer/alt tests | No PASS if required coverage missing |

This is **one sound decision for the hypothetical goals**, not a claim that it fits every team. For a batch worker with no HTTP ingress, ZAP has no corresponding inbound use case.

## 24. A good PoC also tests “failure to detect” states

### 24.1. Scan-health gates before detection comparisons

~~~mermaid
flowchart TD
    A["Tool run"] --> B{"Exact commit/build, rule/query, target?"}
    B -->|No| X["INVALID_RUN"]
    B -->|Yes| C{"Modules/operations/identities complete?"}
    C -->|No| Y["PARTIAL_COVERAGE / AUTH_FAILURE"]
    C -->|Yes| D["Match findings to ground truth"]
    D --> E["TP/FP/FN/TN + trace quality"]
    E --> F["Compare runtime/stability/cost"]
    F --> G["Tool-selection decision"]
~~~

### 24.2. Mandatory self-tests

| Test | Condition simulated in lab | Expected |
| --- | --- | --- |
| G01 | Semgrep rule file missing | `SCAN_FAILURE`, never count TN |
| G02 | CodeQL extraction misses SQL-01 module | `PARTIAL_COVERAGE`, never count FN |
| G03 | ZAP token expires right before protected op | `AUTH_SETUP_FAIL` |
| G04 | ZAP hits only login/health | `INSUFFICIENT_BUSINESS_COVERAGE` |
| G05 | ZAP gets 200 HTML login form | Never mark authenticated operation |
| G06 | Crawler follows redirect to out-of-allowlist host | Block scope expansion, log safety event |
| G07 | Fixed variant accidentally deploys stale image | `PROVENANCE_MISMATCH` |
| G08 | Synthetic comment left unpurged in search index | `CLEANUP_FAIL` |
| G09 | JSON/SARIF report truncated | `INVALID_REPORT`, never zero findings |
| G10 | High-confidence finding in test-only code | Review build reachability, never auto-confirm prod |
| G11 | Ruleset version bumps, finding count rises | Log rule-version change, never auto-call code regression |
| G12 | Path merged into existing issue | Keep path/asset/verification inside canonical issue |

These self-tests **do not require breaking real systems**: generate synthetic broken reports, expired lab tokens, and synthetic fixtures. Skipping them risks choosing tools off “green” dashboards that silently **fail open**.

### 24.3. Experiment decision gate

~~~text
POC_RESULT = VALID_ONLY_IF(
  permission_and_target == APPROVED
  and tool_run_health == PASS
  and required_source_or_operation_coverage == PASS
  and required_authentication == PASS_OR_NOT_APPLICABLE
  and ground_truth_mapping_complete == true
  and safety_cleanup == PASS
)
~~~

This is **interpretive logic**, not a built-in API/function. Unassessed cases must stay **`NOT_RUN`/`UNKNOWN`** with an owner; never let systems silently coerce missing values to 0 and inflate accuracy.

## 25. Auditable PoC report template

A selection report needs **metrics and evidence**, not just a bar chart. Readers must know **which versions ran, which cases were valid, which went untested, and why the decision was made**.

### 25.1. Run dossier

~~~yaml
# Internal evaluation data example, not an official schema.
poc:
  id: TOOL-POC-LAB-01
  module: DEVSECOPS_SAST_DAST
  purpose: select_sast_dast_for_lab_api_and_frontend
  authorization:
    scope_id: approved-training-lab
    approver: appsec-lab-owner
  subjects:
    source_commit: lab-source-001
    deployment_id: lab-deploy-001
    fixture_version: known-ground-truth-v1
  runs:
    - tool: Semgrep
      version: recorded-by-run
      ruleset: curated-lab-rules-v1
      scan_health: PASS
      report_reference: restricted-semgrep-result
    - tool: CodeQL
      version: recorded-by-run
      query_suite: approved-java-suite
      extraction: expected-modules-verified
      scan_health: PASS
      report_reference: restricted-codeql-sarif
    - tool: ZAP
      version: recorded-by-run
      context: isolated-application
      auth: user-a-and-user-b-verified
      scan_health: PASS
      report_reference: restricted-zap-alerts
  scoring:
    unit: root-cause-case
    eligibility_definition: reviewed-per-tool-capability
    findings_reviewed: true
    skipped_cases: listed-separately
  decision:
    selected_mix: subject-to-review
    approved_by: owner-and-security-reviewer
~~~

This is an **illustrative record**, not real scan output. If a tool lacks run/coverage data, never fabricate a PASS for reporting convenience.

### 25.2. Per-case comparison table

| Case | Truth | Semgrep | CodeQL | ZAP/API tests | Evidence and notes |
| --- | --- | --- | --- | --- | --- |
| SQL-01 | Vulnerable | Report / Miss / N/A | Report / Miss / N/A | Observed / Untested | Record actual outcome per tool |
| SQL-02 | Fixed | FP? / Clean | FP? / Clean | Positive control | `PreparedStatement` reviewed |
| REDIR-01 | Vulnerable | ... | ... | ... | Location, allowlist, browser lab |
| REDIR-02 | Fixed | ... | ... | ... | Route map and fallback |
| AUTH-01 | Vulnerable | ... | ... | ... | A/B ownership with valid tokens |
| AUTH-02 | Fixed | ... | ... | ... | Zero leakage, positive still works |
| XSS-01 | Unsafe sink | ... | ... | ... | Context, renderer, marker/browser |
| TLS-01 | Unsafe pattern | ... | ... | N/A inbound | Deployment reachability |

Fill `...` with **actual run outcomes and dispositions**, never inferring from tool brochures. **`N/A`** is valid when a capability does not apply (e.g., inbound ZAP does not inspect Python TLS client source), yet must stay distinct from **misses within testable scope**.

### 25.3. What decision-makers need in the report

1. **Security goals:** which flaws matter most to the product and assets.
2. **Scope/authorization:** explicit targets and permitted action limits.
3. **Case suite and ground truth:** flawed/fixed/benign look-alike pairs.
4. **Tool versions and configurations:** fully reproducible.
5. **Coverage and scan health:** files/modules/endpoints/roles/tenants tested.
6. **Denominator-backed detection metrics:** TP/FP/FN/TN on eligible cases and deduplication logic.
7. **Operational cost:** duration, runners, licenses if any, triage, and maintenance.
8. **Blind spots and mitigations:** when integration/manual tests are required.
9. **Selection decision:** tool/bundle assigned per CI stage.
10. **Re-evaluation conditions:** when upgrading frameworks, query packs, routes, or architectures.

No single tool needs to “win every metric.” Pick Semgrep for **speed and simple rules**, CodeQL for **deep Java paths**, ZAP for **runtime**, and A/B tests for **authorization**.

## 26. Risks of the PoC itself and how to mitigate them

### 26.1. Intentionally flawed code must never escape the lab

Frequently overlooked risks:

- Flawed branch accidentally merged into the production repo.
- PoC container image pushed to a shared registry with public pull access.
- Staging ingress route accidentally exposed to the Internet.
- Synthetic app retaining real service-account tokens from a shared environment config.
- Test rules/fixtures containing external callback URLs.
- DAST runner holding unnecessary access to secret vaults.

Enforce **clear repo/folder/lifecycle ownership, network restrictions, artifact labels, and deletion policies**. PoC code is strictly educational, never production templates. Intentionally flawed snippets in documentation are always marked **`UNSAFE`/`VULNERABLE`**.

### 26.2. Protecting secrets inside reports

| Data type | Handling |
| --- | --- |
| `Authorization` headers | Redact before uploading |
| Session cookies and CSRF tokens | Never emit raw in public reports |
| Client secrets / private keys | Store in vault/CI secret manager, restrict access |
| Test identity subject IDs | Store synthetic identifiers, never raw tokens |
| DB fixtures | Use synthetic IDs and short retention |
| Source containing secret literals | Scan, handle exposure per policy, never paste in tickets |
| SARIF/ZAP JSON | Enforce ACLs, checksums/provenance, proper retention |

If a real secret accidentally enters samples or logs, **deleting the line from a new commit** is insufficient: **revoke/rotate the credential and purge artifacts/history** per organizational incident policy.

### 26.3. Active DAST safety and stop conditions

~~~text
Before:
  approved operations + test identity + synthetic fixture
  network egress allowlist + rate budget
  baseline health and auth success

During:
  monitor 5xx, latency, request counts and fixture state
  stop when unexpected external effect or resource stress

After:
  validate cleanup (DB/index/queue/cache)
  revoke sessions, redact results and record limitations
~~~

Even a **`GET`** can mutate state due to implementation bugs; never assume GETs are inherently safe. For delete, payment, email, or upload endpoints, use **approved mocks/sandboxes/alternative tests** rather than firing against shared systems.

## 27. From PoC to CI/CD: operationalizing the selection

A chosen toolset loses value fast if coverage erodes or triage stalls. Rollout should pair **fast, deep, and runtime tiers** with clear gates.

### 27.1. Rollout roadmap

~~~mermaid
flowchart LR
    A["Authorized PoC, known ground truth"] --> B["Observe-only SAST on PR"]
    B --> C["Triage, tune, establish baseline"]
    C --> D["Gate selected confirmed/high-signal issues"]
    D --> E["Full SAST/CodeQL build and periodic scan"]
    E --> F["ZAP + API auth tests on isolated staging"]
    F --> G["Measure coverage, FP/FN, cleanup; revise policy"]
~~~

| Phase | Passing condition | What to avoid |
| --- | --- | --- |
| Observe | Scan health/coverage logged | Marking “clean” when scanner didn't run |
| PR gate | Stable rules, review owner, expiring waivers | Blocking on every untriaged heuristic |
| Build gate | Valid CodeQL extraction/module inventory | Treating partial-module DBs as full pass |
| Runtime gate | Sufficient ZAP target/auth/operation scope, synthetic data | Scanning production accounts/hosts |
| Regression | Each fixed path/asset retested on exact image | Closing issues at code merge alone |
| Scheduled review | Rule/query/dependency updates and drift handled | Silencing rules quietly to green dashboards |

### 27.2. Illustrative gate policy

~~~yaml
# Policy model, NOT executable GitHub Actions or ZAP config.
ci_security_gate:
  preflight:
    require_valid_source_and_build_id: true
    require_scanner_health: true
    require_approved_rulesets: true
    require_expected_module_and_operation_coverage: true
  dast:
    require_authorized_target: true
    require_positive_auth_baseline_for_protected_operations: true
    require_role_and_object_tests_when_policy_requires: true
    require_cleanup_for_stateful_tests: true
  findings:
    preserve_original_severity_and_confidence: true
    require_verification_status_and_owner: true
    block_unaccepted_confirmed_issues_per_policy: true
    manage_pending_high_impact_alerts: true
    suppress_only_with_rationale_and_expiry: true
  reporting:
    report_raw_alerts_and_canonical_issues: true
    report_coverage_and_skipped_cases: true
    forbid_pass_on_missing_or_invalid_report: true
~~~

This is an **instructional policy** that must be implemented as formal CI/issue-tracker scripts/APIs and tested with an evaluator. When pipelines run on forked PRs, enforce **read-only permissions** and withhold staging/production secrets from untrusted code.

### 27.3. When should tools be re-evaluated?

- Codebase adds a new **language/framework**.
- CodeQL database extraction stops capturing all required modules.
- Semgrep ruleset or engine upgrades spike FP/FN rates.
- App adopts **GraphQL, WebSocket, gRPC, or event-driven workflows**.
- ZAP login flow changes, or SSO/MFA shrinks coverage.
- Triage costs or scan durations breach approved budgets.
- A **confirmed vulnerability escapes** past the current check suite.

Record **benchmark fixture versions** and re-test key cases after changes; never assume last year's PoC score still holds.

## 28. Practical lab: evaluating Semgrep, CodeQL, and ZAP on authorized samples

### 28.1. Task and boundaries

You are an AppSec member selecting tools for a **Java Spring API + simple frontend**. You hold authorization solely for an **owner-provided sample repo, self-built app, and isolated lab network**. Never test production apps or third-party public services.

The PoC inspects:

~~~text
SAST targets:
  UnsafeSearchRepository.java
  SafeSearchRepository.java
  ContinueController.java
  OrderController.java
  tls_client.py
  comment-renderer.js

DAST targets:
  GET /lab/search
  GET /lab/continue
  GET /lab/orders/{id}
  GET /lab/moderation

Identities/fixtures:
  user-a-lab / user-b-lab
  order A1 / order B1
  synthetic comment LAB_MARKER_047
  isolated receiver /lab/receiver
~~~

**The input describes a lab the learner builds or is provisioned.** This Markdown lesson creates no source files, containers, or credentials in the current repository. Code snippets above illustrate sample requirements, not a standalone runnable project.

### 28.2. Step 1 — Write authorization and inventory

Record:

- Lab owner, test identities, and authorized testers list.
- Host/port/container ID, source commit, image digest, timeout/traffic budgets.
- Allowed routes/methods; redirects must never leave the allowlist.
- Fake database, test issuer, and any dependency capable of side effects.
- Run ID, log storage, redaction, and cleanup owner.

If you cannot verify the target belongs to the lab environment, **halt DAST** and perform only authorized theoretical/source reviews.

### 28.3. Step 2 — Finalize the ground-truth ledger

| Case ID | Variant | Reviewer-verified truth | Minimum test |
| --- | --- | --- | --- |
| SQL-01 | SQL string concatenation | Vulnerable | Source→sink, lab synthetic SELECT |
| SQL-02 | `PreparedStatement` | Fixed | Parameterization regression |
| REDIR-01 | `next` straight to `sendRedirect` | Vulnerable per local-only policy | Destination to owned lab receiver |
| REDIR-02 | Route map | Fixed | Unknown route fallback |
| AUTH-01 | `findById` ignoring owner | Vulnerable | B reads A1 with valid token |
| AUTH-02 | `assertCanRead` per policy | Fixed | B denied A1, A still reads A1 |
| XSS-01 | `innerHTML` on untrusted comment | Unsafe sink, needs browser proof | Lab marker/DOM context test |
| XSS-02 | `textContent` | Fixed for render path | Text display regression |
| TLS-01 | `verify=False` | Unsafe TLS pattern | Semgrep rule/unit TLS fixture |
| TLS-02 | Approved CA check | Fixed | Bad SAN/CA rejected |

Never mark XSS-01 as **`CONFIRMED runtime exploitation`** solely from the API name `innerHTML`; separate **known unsafe sink** from **proof of execution under test conditions**.

### 28.4. Step 3 — Run controlled SAST

1. Pin **tool/ruleset versions**.
2. Confirm Semgrep rules load and target files are scanned.
3. Run across both **vulnerable and fixed variants**.
4. For Java CodeQL, confirm **build/extraction** captures all controllers/services/repositories.
5. Export reports preserving commit/rule/query IDs and **codeflows** where present.
6. Map each finding to **case and root cause**, not raw alert counts.
7. Triage mismatches: FP, FN candidate, or coverage failure.

**Required evidence:** source lines, rule/query IDs, run diagnostics, skipped files, and reviewer notes per case. If a scanner errors out, record **`SCAN_FAILURE`**, never “negative.”

### 28.5. Step 4 — Run authenticated DAST

1. Deploy the **exact analyzed build** into the isolated lab.
2. Authenticate users A/B via positive business fixtures.
3. Run passive ZAP on authorized traffic; active only where the owner approved rules/methods/host budgets.
4. Run redirect tests strictly against the **team-owned receiver**.
5. For BOLA, use A1/B1 and valid tokens; inspect responses/bodies/state.
6. For XSS, use harmless markers, check renderer/browser context, never exfiltrate cookies.
7. Record **operation/role/tenant coverage**, not just request counts.
8. Clean comments/orders from DB, indices, queues, and revoke test sessions.

If a session expires mid-run, mark subsequent requests **`AUTH_FAILED`/`NOT_VERIFIED`** until positive proof resumes. If a check is skipped for safety, mark **`EXCLUDED`** with a compensating test.

### 28.6. Step 5 — Build the comparison table

| Case | Semgrep result | CodeQL result | ZAP/API result | Final reviewer disposition |
| --- | --- | --- | --- | --- |
| SQL-01 | ? | ? | ? | ? |
| SQL-02 | ? | ? | ? | ? |
| REDIR-01 | ? | ? | ? | ? |
| REDIR-02 | ? | ? | ? | ? |
| AUTH-01 | ? | ? | ? | ? |
| AUTH-02 | ? | ? | ? | ? |
| XSS-01 | ? | ? | ? | ? |
| XSS-02 | ? | ? | ? | ? |
| TLS-01 | ? | ? | N/A if inbound ZAP only | ? |
| TLS-02 | ? | ? | N/A if inbound ZAP only | ? |

**There is no fixed answer key for tool outputs** without knowing exact versions/rulesets/builds/traffic. What can be pre-defined are **fixture ground truth**, evaluation criteria, and safety rules. Learners must record **measured evidence**, not fill in expectations.

### 28.7. Step 6 — Compute metrics and propose a selection

- Include only **eligible/validly tested cases** under the stated unit.
- Compute **TP, FP, FN, TN**, and precision/recall when denominators are valid.
- Report **not applicable, not run, and scan failures** separately.
- Measure total runtime and **reviewer triage cost**.
- Recommend a tool bundle tailored to **PR/build/staging**, justified by asset risk.
- List **blind spots** and supplementary security tests.

### 28.8. Lab acceptance rubric

| Criterion | Passing standard |
| --- | --- |
| Valid scope | Owner, allowed targets, test identities, scope documented |
| Independent ground truth | Vulnerable/fixed/benign pairs established by reviewer upfront |
| Semgrep assessment | Rule/engine versions, matches, and false-positive reviews logged |
| CodeQL assessment | Complete DB extraction, query IDs, and codeflows |
| ZAP assessment | Positive auth proof, operation/role coverage, passive/active scope |
| Safety | Zero real side effects, enforced quotas, egress limits, cleanup |
| Fair comparison | Each tool scored strictly on eligible capabilities |
| Metrics | Accurate TP/FP/FN/TN and denominators, no double counting |
| Triage | Severity/confidence/verification separated, backed by evidence |
| Decision | Evidence-backed tool mix and CI rollout, not raw alert counts |

## 29. Self-assessment questions

**Q1.** Why should SAST/DAST tools not be chosen by highest alert count on a repo lacking ground truth?

**Q2.** How do Semgrep, CodeQL, and ZAP differ primarily in input type?

**Q3.** When is an intentionally vulnerable application considered a valid test target?

**Q4.** Why does “staging” not automatically equal a safe environment for active DAST?

**Q5.** Why must benchmarks contain **vulnerable and fixed** variants from the same baseline?

**Q6.** Should ground truth be established before or after viewing tool alerts? Why?

**Q7.** A Semgrep rule matches `requests.get(..., verify=False)` yet misses `Session.get(...)`. Can we conclude Semgrep cannot detect TLS flaws?

**Q8.** CodeQL misses an SQLi case because the module holding the code was not extracted. Is that a query FN or a coverage error?

**Q9.** Does a CodeQL finding showing a full source→sink trace automatically prove exploitability on the live deployment?

**Q10.** ZAP sees only the login page and emits 0 alerts. Can DAST pass?

**Q11.** Why is an HTTP 500 after unusual input insufficient to confirm SQL injection?

**Q12.** For BOLA, why must user B have a valid token and a separate positive control?

**Q13.** Does seeing a marker in an HTML response prove XSS execution?

**Q14.** Why must third-party websites never serve as receivers in an open-redirect PoC?

**Q15.** What security property separates string-concatenated SQL from `PreparedStatement`?

**Q16.** When can a `verify=False` snippet be an FP for a production risk hypothesis?

**Q17.** How are precision and recall computed, and how do their meanings differ?

**Q18.** Should a case skipped due to an expired token count as TN?

**Q19.** A rule flags three paths to the same sink. Should that count as three TP root causes?

**Q20.** Why record source commit, image digest, scan rule version, and fixture version?

**Q21.** Which coverage dimensions cannot be combined via a simple percentage average?

**Q22.** Should a fast tool that skips the entire auth module receive a high performance score?

**Q23.** Why does running active ZAP against a `GET` route still require impact limits?

**Q24.** A/B API tests confirm BOLA while generic ZAP reports nothing. How should tool selection address this?

**Q25.** A scanner suppresses/passes on a sanitizer/wrapper name without inspecting its implementation. What must be done?

**Q26.** Why re-run benchmarks when upgrading frameworks or changing auth flows?

**Q27.** If a scan report leaks a real cookie/token, what must be done beyond masking it in the dashboard?

**Q28.** Across which CI/CD stages should the chosen toolset be placed?

### Suggested answers

1. High alert counts may reflect FPs, duplicates, or broader scan scope; without ground truth, detection quality cannot be measured.
2. Semgrep reads source/rules, CodeQL requires code databases/queries, ZAP needs live app/API runtimes and HTTP traffic.
3. When the host/build is owned or explicitly authorized with documented scope, identities, budgets, and safety/cleanup controls.
4. Staging may connect to real DBs, email, queues, payments, or credentials; active scans require isolation and approval.
5. To measure both bug detection and false alarms while varying a single key security control between variants.
6. Upfront by an independent reviewer; setting answers after seeing alerts introduces bias.
7. No. It shows only the limit of **that specific rule**; adjust modes/models/rulesets or add complementary checks.
8. It is a run **CodeQL extraction/coverage failure**, not a valid basis to score a query FN.
9. No. Static-model traces still require checking builds, guards, reachability, and runtime policies.
10. No. Auth/business coverage failed; mark `AUTH_SETUP_FAIL`/`PARTIAL`, never treat 0 alerts as safe.
11. 500s can stem from validation, parsers, DB outages, or proxies; verify source/sink and fixture controls.
12. If B is unauthenticated, rejection happens before object authorization; B's positive control proves token and fixture validity.
13. No. Markers prove dataflow/reflection only; browser execution and context require separate lab checks.
14. Out of scope and risks side effects/token leaks; receivers must be team-owned.
15. Concatenation injects input into **SQL syntax**; parameter binding supplies data strictly within value placeholders.
16. When code is an un-deployed fixture and production runtime enforces proper TLS validation backed by build/reachability proof.
17. Precision = `TP/(TP+FP)`, recall = `TP/(TP+FN)`; precision measures alert accuracy, recall measures share of known flaws detected.
18. No. That is **`NOT_VERIFIED`/`AUTH_FAILURE`**, unassessed.
19. Not if sharing one root cause; track path counts separately while scoring the defined root-cause unit.
20. To reproduce runs and correlate SAST/DAST results to the exact source, deployment, rules, and data.
21. Source files/modules, API operations, roles/tenants, workflows, and security property coverage have distinct denominators.
22. No. Speed matters only when mandatory coverage and scan health pass.
23. Buggy apps can mutate state on GETs or suffer load; enforce owner allowlists, rates, stop conditions, and cleanup.
24. Keep BOLA confirmed from test evidence, note the generic scanner's business-logic limit, and adopt an API test harness.
25. Inspect guard/sanitizer implementation and policy; never trust function names or confidence metadata alone.
26. Tool models, code paths, endpoints, and session behavior change; stale benchmarks no longer represent reality.
27. Restrict access, revoke/rotate credentials if needed, and handle artifacts/logs/history per incident policy; redact before upload.
28. Fast Semgrep rules at pre-commit/PR, CodeQL at PR/build when extraction fits, ZAP/API tests on authorized staging/previews, and deep scans on schedule.

## 30. Decision checklist and summary

Before concluding a **tool-selection proof of concept**, verify:

| Condition | Mark met only when |
| --- | --- |
| **Test authorization** | Every host, repo, identity, and operation lies inside approved scope |
| **Vulnerable and fixed code** | Vulnerable/fixed pairs exist for each target property |
| **Ground truth** | Independent answers with reasoning/reviewer established pre-scan |
| **Runnable samples** | Builds and fixtures execute without unintended errors |
| **Semgrep** | Rule versions, scanned files, matches, and skips logged |
| **CodeQL** | Database/extraction, query suite, and path evidence valid |
| **ZAP** | Target, Context, auth/roles, traffic, passive/active scope sound |
| **Controls** | Positive/negative controls across source, runtime, and policy |
| **Scoring** | TP/FP/FN/TN share defined units/denominators; `N/A`/`UNKNOWN` separate |
| **Operational metrics** | Duration, stability, triage time, TCO evaluated |
| **Safety** | Network isolation, fake dependencies, zero external side effects |
| **Cleanup** | Synthetic records, queues/indices/caches, and sessions purged properly |
| **Provenance** | Commits, image digests, tool/rule/fixture versions traceable |
| **Final selection** | Tool mix, CI stages, owners, waivers, and review triggers clear |

### Selection logic summary

~~~text
1. Prepare authorized test targets and ground truth.
2. Build vulnerable code + fixed code + look-alike scenarios.
3. Run SAST on properly built source; confirm module/ruleset coverage.
4. Run DAST on authenticated lab app with fixtures, scope, and cleanup.
5. Review results at root-cause/path units; avoid speculative TP/FP.
6. Measure precision/recall, coverage, speed, stability, and cost.
7. Pick complementary toolset and define CI/CD gates.
8. Repeat benchmarks when codebase, tool versions, or auth flows change.
~~~

**Conclusion:** Testing **Semgrep, CodeQL, and ZAP** against **intentionally flawed code** and **authorized lab applications** is a practical way to select a SAST/DAST stack. The value of the trial lies in **ground truth, paired controls, scan health, authentication, coverage, evidence, and reproducibility**—not the highest alert count. SAST uncovers/highlights code-level risks; DAST shows how the app **actually behaves under test conditions**; API/business tests enforce permission boundaries generic scanners miss. Incorporate PoC outcomes into CI/CD policies only after proving **valid scope, zero unauthorized impact, thorough cleanup, and honest reporting of limitations**.
