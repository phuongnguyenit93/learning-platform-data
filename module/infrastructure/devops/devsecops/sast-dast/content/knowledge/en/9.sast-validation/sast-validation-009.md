# Documenting Conclusions with Evidence and Confidence Levels

A SAST alert saying “Possible SQL Injection — High” does not mean the tester has **proven an exploitable vulnerability**. The tool may have found string concatenation into an SQL query without knowing whether the route is deployed, how the library actually accepts parameters, or whether a wrapper performs parameterization at a deeper layer. Conversely, a “Low confidence” alert is not a reason to automatically ignore it: the data source, call flow, or framework model may simply have been incompletely analyzed by the tool.

In DevSecOps work, what matters is not only **finding alerts**, but also writing a conclusion that someone else can **verify**: what was observed, on which code revision, how far source→sink evidence reaches, what runtime verification occurred, which assumptions remain unconfirmed, and why the reviewer assigned that confidence level.

This lesson belongs to the **SAST Validation** chapter of the **DEVSECOPS_SAST_DAST** module. It guides how to record evidence from **Semgrep**, **CodeQL**, API testing, and **OWASP ZAP**; distinguish confirmed vulnerabilities from suspected issues or false positives; protect sensitive data in reports; and design approval, remediation, and re-verification workflows in **CI/CD**.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **finding**, **security hypothesis**, **evidence**, **conclusion**, and **confidence level**.
2. Explain differences among **confidence**, **severity**, **impact**, **likelihood**, **risk priority**, and **coverage**.
3. Document a re-verifiable finding with commit, code location, rule ID, source, sink, data path, conditions, tests, and limitations.
4. Build a **criteria-based confidence rubric** so two reviewers reach consistent conclusions, without pretending all tools share one scale.
5. Classify **confirmed**, **suspected/needs review**, **false positive**, **not applicable**, **not tested**, and **accepted risk** without conflating concepts.
6. Verify via code and safe runtime experiments, using control tests to avoid confusing environmental errors with vulnerabilities.
7. Apply evidence records to drive quality gates, assign fixes, run regression tests, and track findings across scans.

## 2. From Tool Alerts to Verifier Conclusions

SAST (*Static Application Security Testing*) analyzes source code or program analysis representations. It can find snippets matching structural rules or questionable data paths from **source** to **sink**. A **finding** is a tool detection record; that record **is not automatically truth about exploitability**.

Separate the layers of statements:

| Layer | Statement Example | What Evidence Is Required? |
| --- | --- | --- |
| **Signal** | “Semgrep reported rule `js.sql-string-concat` at line 42.” | Report file, rule ID, scanner version, location, and commit |
| **Source observation** | “The value from `req.params.id` enters concatenation building an SQL string.” | Code snippet, variable/function links, source→sink path |
| **Vulnerability hypothesis** | “SQL injection may occur if the driver treats this string as SQL text.” | Driver model, data flow, configuration, access conditions |
| **Verified code conclusion** | “At commit X, this route builds SQL text from request data without bind parameters.” | Full code review and verification of driver/wrapper APIs |
| **Runtime behavior conclusion** | “On staging build Y, authorized testing confirmed input improperly affects query handling.” | Environment, version, redacted request/response, control tests |
| **Risk assessment** | “Prioritize fixing before release because access path and consequences are verified.” | Assets, access privileges, impact, remediation policy, and approver |

You do not always need to run an exploit payload to confirm **code constructs SQL unsafely**. However, do not jump from a conclusion about a **code pattern** to “an attacker can dump the entire production DB” without evidence of access paths, privileges, data, and environment.

### 2.1. Four Questions a Report Reader Must Be Able to Answer

1. **What was observed?** Which code snippet, value, request, response, or log?
2. **Who/what can supply the input?** An unauthenticated actor, logged-in user, administrator, partner, or environment data?
3. **Which conditions turn the observation into a weakness?** Unparameterized query, unescaped HTML output, missing permission check, or an API executing sensitive behavior?
4. **What is verified and what remains assumed?** Driver version, running route, test data, account privileges, WAF, policy, or scanner coverage?

A short report can still be high-quality if it clearly answers these four questions and links directly to evidence. A long report saying only “Scanner says vulnerable” remains **insufficient for someone else to re-verify**.

## 3. Confidence, Severity, and Risk Are Different Axes

A common pitfall is merging **conclusion confidence** with **vulnerability severity**.

### 3.1. Confidence

**Confidence** reflects how strongly the assessor **believes the stated hypothesis/conclusion is true**, based on available evidence. It rises as the reviewer:

- confirms the exact source and who controls the input;
- confirms source→sink traverses specific variables and calls;
- verifies the sink genuinely interprets data in a sensitive way;
- checks relevant validation, encoding, parameterization, or authorization steps;
- verifies the code is deployed and execution conditions hold;
- obtains reliable runtime tests in a suitable environment;
- repeats outcomes and uses controls to rule out bias.

**Low confidence does not mean low risk.** It usually indicates evidence is still missing to conclude. A suspected issue with high potential impact still warrants priority **verification**.

### 3.2. Severity

**Severity** describes the consequence level of a vulnerability under a defined rating system, potentially weighing confidentiality, integrity, and availability impact, required privileges, user interaction, and affected scope. Tools may assign `ERROR`, `WARNING`, `INFO`, or `High/Medium/Low` labels, yet **their semantics are not necessarily identical**.

For example, a Semgrep rule with `severity: WARNING` describes **a level configured by the rule author**, not a standardized confidence scale. CodeQL/SARIF reports also represent rules, levels, or precision depending on results and queries. Never treat a `level` value in SARIF as a probability scale meaning “vulnerability definitely exploitable.”

### 3.3. Exploitability and Remediation Priority

**Likelihood/exploitability** relates to conditions under which an attacker can trigger the buggy path in a real system. **Risk/priority** must combine consequences, likelihood, protected assets, impact scope, and organizational priorities.

| Situation | Weakness Confidence | Potential Severity | Sound Action |
| --- | --- | --- | --- |
| Request-to-SQL-text concat clear in code, route confirmed running | High for code weakness | Potentially high, depending on DB/assets | Fix early and regression test; assess impact scope |
| SAST flags path across multiple helpers yet wrapper body unseen | Low/medium | Potentially high | Investigate wrapper, source/sink, and reachability before closing |
| XSS reproduced on internal test page with synthetic data only | High for runtime behavior in that environment | Depends on viewers/assets | Fix, check other sites using same sink, assess real impact |
| Rule flags `innerHTML` with fixed literal, no untrusted input | High that rule matched, low for XSS hypothesis | Do not conclude XSS from current evidence | Record evidenced false positive for the specific hypothesis |
| Severe authorization bug yet scanner failed to log in | Insufficient evidence on app state | Cannot confirm yet | Add test accounts and multi-subject data |

A finding can have **high confidence and low severity**; it can also have **low confidence and very high potential consequence**. Store them as separate fields rather than creating one vague composite label.

## 4. Evidence System: What Counts as Sufficient?

In SAST, evidence should comprise **verifiable primary data** and **linking reasoning**. A screenshot of a severity badge alone is insufficient.

### 4.1. Traceable Source Code Evidence

At minimum, record:

| Component | How to Record | Why Needed? |
| --- | --- | --- |
| Repository, branch, commit SHA | Full commit or immutable build identifier | Ensures others inspect the exact analyzed code revision |
| Path, line, function, class | E.g. `src/api/account.js:17` | Locates exact code, avoids confusion when lines shift |
| Rule/query ID and message | Semgrep/CodeQL ID, rule description, query pack | Shows which hypothesis generated the alert |
| Tool version, ruleset | CLI/engine version, query packs, config, scan scope | Reproduces analysis and explains result diffs |
| Source | Input-reading expression and who can control it | Substantiates untrusted data assumption |
| Propagation | Assignments, args/returns, helpers, key conversions | Traces the path to the sink |
| Sink and argument position | E.g. SQL text argument of `db.query` | Avoids confusing SQL value parameters with SQL statements |
| Barriers / controls | Parameterization, context-aware sanitizer, object permissions | Grounds to confirm or refute hypothesis |
| Conditions / limits | Route/role, flags, data, unparsed modules | Prevents generalizing beyond scope |

**File paths and line numbers are not permanent evidence** if stored as bare line numbers: code changes. Commits, paths, code snippets, or appropriately access-controlled permalinks must accompany them. For sensitive repositories, use internal links with access controls rather than pasting entire code blocks into public tickets.

### 4.2. Runtime Evidence When Truly Needed

When an issue requires demonstrating running application behavior, record:

- authorized **lab/staging environment**, artifact version, commit, schema, feature flags, and relevant proxy components;
- tested URL/endpoint and **test account type**, avoiding saving real passwords/tokens;
- synthetic data/fixtures, preconditions before requests, test step sequence;
- minimal requests/responses, with **cookies, Authorization, personal data, secrets, tokens, and sensitive outputs redacted**;
- authorized logs/audit/traces or before/after DOM captures;
- controls (valid request succeeds, invalid request rejected, resource genuinely exists);
- repeatability outcomes and stop conditions;
- untested assumptions such as WAF, CDN, SSO, tenant policies, or production builds.

**DAST does not replace SAST and vice versa**: Semgrep/CodeQL provide evidence on code and data flow; ZAP and API/browser tests show how the application **in the executed environment** responds. Results from one test environment do not automatically extend to production if configurations differ significantly.

### 4.3. Separating Raw Evidence from Interpretation

Recording example:

| Type | Content |
| --- | --- |
| **Observation** | “At commit `abc123`, `makeSql` returns a string built via `+` with `req.params.id`.” |
| **Observation** | “The first argument of `db.query` is the return value of `makeSql`.” |
| **Checked assumption** | “The active driver is `pg` and the first argument is SQL text.” |
| **Unchecked assumption** | “Unknown whether the route is enabled in production.” |
| **Scoped conclusion** | “Verified SQL text construction from untrusted input in source; runtime exploitability not yet verified.” |
| **Action** | “Fix to bind parameters; add unit/integration tests; verify staging and re-scan.” |

Writing **scoped conclusions** avoids two extremes: overconfidence (“already exploited”) or vagueness (“has issue, please fix”) when evidence already confirms a specific weakness.

## 5. A Practical Confidence Scale for Teams

There is no single numeric scale shared across all SAST tools and all organizations. A team can define an internal rubric, such as the four levels below, with **explicit application criteria**. This is an **example rubric**, not a Semgrep/CodeQL metric or official vulnerability scoring standard.

| Level | Interpretation | Typical Criteria | How to Write Conclusion |
| --- | --- | --- | --- |
| **C0 — Untriaged** | Alert merely received; conditions unverified | Rule ID and location exist, yet source/sink unread | “Untriaged; no conclusion yet.” |
| **C1 — Low** | Signal exists yet multiple decisive assumptions unclear | Broad rule, unclear source, driver/wrapper, template context | “Suspected; need to verify X and Y.” |
| **C2 — Medium** | Code path and most conditions plausible, notable limits remain | Static source→sink clear, yet reachability or defenses not fully verified | “Substantiated weakness in code; runtime unverified.” |
| **C3 — High** | Direct evidence sufficient for the **stated conclusion** and verifiable results | Full code/source-sink/barrier review; or control tests and runtime repro | “Confirmed [conclusion scope]; evidence and limits as follows.” |

**C3 for a narrow claim is not automatically C3 for every consequence.** For instance, one can be highly confident that a source concatenates into SQL text while still not confirming an attacker can read data via the production endpoint. Write: **“High confidence in insecure SQL construction; runtime exploitability untested.”**

### 5.1. Distinguishing “Missing Evidence” from “Refuting Evidence”

Finding zero alerts in ZAP may simply mean the scanner could not reach the endpoint or lacked an active session. That is a **coverage gap**, not proof the app is safe.

Conversely, directly inspecting code and confirming `db.query` takes fixed SQL with placeholders while request data sits in a supported driver parameter array is **refuting evidence against the hypothesis “data is concatenated into SQL text at this site,”** provided no intermediate wrapper breaks that property.

### 5.2. When Should Confidence Be Raised or Lowered?

| Additional Finding | Sound Effect |
| --- | --- |
| Found real source and parameter/return chain to sink | Raises confidence in data path |
| Verified sink accepts SQL text/raw HTML instead of parameterized/escaped APIs | Raises confidence in evaluated weakness |
| Reproduced in staging matching relevant code/config, with control tests | Raises confidence in runtime behavior **on that staging** |
| Discovered code removed from deployed artifact | Lowers confidence in applicability to deployed build; preserves old commit history |
| Found context-fitting sanitizer/barrier with evidence and tests | Lowers confidence in vulnerability hypothesis on protected path |
| Parser/extractor failed or wrong directory scanned | Result has **insufficient coverage**; do not conclude safe |
| Only an uncontrolled HTTP 500 | Insufficient to elevate to “confirmed injection” |

Reviewers should record **why** confidence changed and **where new evidence resides**. Never use “a colleague agreed” or “scanner marked High” as the sole reason to raise confidence.

## 6. Verification Workflow for Semgrep/CodeQL Findings

A consistent workflow helps reviewers avoid skipping critical steps when facing hundreds of results.

```mermaid
flowchart TD
    A[SAST finding per commit] --> B{Valid scan, full scope?}
    B -->|No| X[Log analysis incomplete; fix scan/extraction]
    B -->|Yes| C[Read rule and hypothesis]
    C --> D[Check source -> propagation -> sink]
    D --> E[Inspect context, barriers, reachability]
    E --> F{Sufficient evidence to conclude?}
    F -->|No| N[Needs review: questions and next steps]
    F -->|Yes| G{Vulnerability hypothesis holds?}
    G -->|No| FP[False positive / not applicable, with reason]
    G -->|Yes| H[Confirmed within tested scope]
    H --> I[Assess severity, assets, and priority separately]
    I --> J[Fix / owner / regression tests]
    J --> K[Rescan and retest; store evidence]
```

### Step 1 — Verify Scan Inputs

Check scanner/version/ruleset/query pack, commit, language config, paths, and analyzed files. If CodeQL built an incomplete database due to build errors, or Semgrep failed to load rules, **do not classify empty results as success**.

Some analysis reports contain “unsupported syntax,” “analysis truncated,” or timeout warnings. Record these limits in the log instead of merely saving finding counts.

### Step 2 — Understand What the Rule Aims to Prove

A rule matching all `innerHTML` uses is a **rule flagging behavior to review**, not one proving XSS only when untrusted input is present. A taint rule finding `req.query` → `db.query` must distinguish **SQL text positions** from **bind parameter value positions**.

Read rule descriptions, source/sink models, sanitizer assumptions, frameworks, and documented limits. With CodeQL, data-flow paths are **static models**; inspect step-by-step when context matters.

### Step 3 — Trace Data Path and Inspect Conditions

The goal is determining:

- Who controls the source, and through which layers does it reach the sink?
- Where is the value transformed, normalized, filtered, encoded, permission-checked, or parameterized?
- Is the function called under the right branch and deployment location?
- Do wrappers, ORMs, template engines, reverse proxies, or libraries alter sink semantics?
- Are there other input paths unseen by the tool or overly complex calls skipped?

**Authentication does not replace authorization; validation does not replace encoding or parameterization.** Yet a context-appropriate control can refute a specific hypothesis, so read carefully instead of assuming every input reaching a sink is a vulnerability.

### Step 4 — Decide Whether Runtime Verification Is Needed

Consider a test on an authorized environment when: exploit conditions depend on config, route, or role; suspicion involves DOM/runtime; or handlers cannot determine from code alone whether a wrapper is safe.

You do not always need to prove successful intrusion to fix a clearly verified structural bug. For tests that could alter data or add load, use **isolated lab/staging, synthetic data, test accounts, and approved limits**. Never send attack payloads to production just to raise confidence.

### Step 5 — Write a Scoped Conclusion

Avoid writing “SQLi — confirmed” if you only verified string concatenation in code without checking driver, route, or configuration. State specifically:

> **Verified in code at commit X:** HTTP data is concatenated directly into SQL text before the driver call. **Unverified:** route in production and runtime impact. **Confidence in query-construction flaw:** high; **exploitation status:** untested.

If staging control tests ran, add the environment and those results; do not delete production-related limits.

### Step 6 — Assign and Re-Verify

Attach owner, remediation plan, fix commit, regression tests, and re-scan. For findings from multiple engines, share one vulnerability record while **retaining references to each detector** to compare scan quality and avoid double counting.

## 7. End-to-End Example: From SQL Injection Alert to Conclusion

Suppose a Node.js API uses PostgreSQL's `pg` library with the snippet below. This is an **illustrative fixture**, not an actual scan output of a learner's repository.

```javascript
function makeSql(accountId) {
  return "SELECT id, email FROM accounts WHERE id = " + accountId;
}

router.get("/accounts/:id", requireAuthenticated, async (req, res) => {
  const statement = makeSql(req.params.id);
  const result = await db.query(statement);
  return res.json(result.rows[0] ?? null);
});
```

### 7.1. Initial Alert

Suppose a SAST rule finds the data path:

```text
Source: req.params.id            (request path parameter)
    ↓ pass argument
Parameter: accountId
    ↓ concatenate with SQL literal
Return: makeSql(accountId)
    ↓ variable assignment
Variable: statement
    ↓
Sink: db.query(statement)        (SQL text argument)
```

This is noteworthy evidence: if `db.query` genuinely interprets `statement` as an SQL statement, client-controlled input affects **query syntax**.

### 7.2. Table Separating Evidence and Assumptions

| Check Item | Assumed Outcome in Exercise | Status |
| --- | --- | --- |
| `req.params.id` comes from request | Seen at route | **Verified in code** |
| `makeSql` concatenates `accountId` into SQL string | Seen in function body | **Verified in code** |
| `statement` enters `db.query` SQL text argument | Assuming `pg` API confirmed and wrapper does not alter | **Verified after library review** |
| Requests reach route when logged in | Middleware requires authentication | **Partially understood** |
| Route is enabled in production | Deployment not yet verified | **Unknown** |
| Can read other data or alter DB at runtime | Not yet tried in authorized environment | **Not tested** |
| Callers can read only their own accounts | No per-account/tenant authorization seen | **Separate authorization concern** |

Do not sum all rows into a claim “customer data was stolen.” Yet the top rows **suffice to prioritize fixing SQL construction**, while simultaneously reviewing endpoint authorization.

### 7.3. Fix and Closure Evidence

Example switching to a parameterized query with `pg`:

```javascript
router.get("/accounts/:id", requireAuthenticated, async (req, res) => {
  const id = Number(req.params.id);
  if (!Number.isSafeInteger(id) || id <= 0) {
    return res.status(400).json({ error: "Invalid account ID" });
  }

  // Mandatory: check permission to read this account per caller/tenant.
  // Example intentionally omits product-specific authorization details.
  const result = await db.query(
    "SELECT id, email FROM accounts WHERE id = $1",
    [id]
  );
  return res.json(result.rows[0] ?? null);
});
```

After fixing, verify:

1. SQL text is a fixed string with placeholder `$1`;
2. request data enters the parameter array, never concatenated into SQL;
3. functional tests with valid IDs and invalid IDs pass;
4. SAST rule/report is re-scanned on the **fix commit**;
5. separate authorization tests confirm callers cannot read other principals' accounts when policy forbids it.

**Never conclude “route is completely safe” solely because SQL injection was fixed.** SQL parameterization does not solve BOLA/IDOR, permission logic, sensitive data disclosure, or other risks. That is why records must state **conclusion scope**.

### 7.4. Example of a Well-Formed Conclusion

```text
Finding: SEC-2026-EXAMPLE-014 (illustrative)
Category: SQL injection risk from dynamic SQL construction
Affected: src/api/accounts.js, makeSql / GET /accounts/:id
Commit observed: <commit-identifier>
Evidence: req.params.id -> makeSql(accountId)
          -> SQL concatenation -> db.query(statement)
Control verified: requireAuthenticated; no SQL binding in original path
Conclusion: Confirmed unsafe SQL construction in source
Confidence: C3 for the code-level conclusion
Runtime exploitability: NOT TESTED
Severity/risk: requires separate assessment of asset, access and impact
Remediation: replace concatenation with parameterized pg query
Verification after fix: unit/integration test, SAST re-scan,
                        separate object-authorization test
```

Here, values like ID and commit are **lesson placeholders**, not an actual occurred finding. Learners must fill in real data from authorized readable artifacts when applying.

## 8. Examples of False Positives and Insufficient-Evidence Conclusions

### 8.1. False Positive: Rule Does Not Distinguish SQL Parameters

```javascript
async function findAccount(req, db) {
  return db.query(
    "SELECT id, email FROM accounts WHERE id = $1",
    [req.params.id]
  );
}
```

A rule looking solely for “`req.params` reaches `db.query`” may alert SQL injection. Yet with the `pg` driver, data sits in **parameter values** separated from SQL text; upon verifying no wrapper re-concatenates strings, this is grounds to refute **the hypothesis of SQL injection via input concatenation at this site**.

Example documentation:

```text
Disposition: False positive for the specified SQL-injection rule.
Evidence: SQL text is constant with $1; request data passed in values[].
Library model: node-postgres parameter binding at this call site.
Scope: this query call only; other queries and authorization not assessed.
Action: refine sink model or suppress this instance with documented reason.
```

**Do not write** “trusted input” because `req.params.id` remains user-controlled; only **how this value is used in SQL** has been verified not to create new SQL syntax.

### 8.2. Needs Review: Unclear Wrapper

```javascript
const sql = queryBuilder.forAccount(req.params.id);
const rows = await dataSource.execute(sql);
```

Without knowing whether `queryBuilder.forAccount` produces dynamic SQL text or a parameterized query object, and how `dataSource.execute` interprets input, evidence is insufficient to conclude **vulnerable** or **false positive**.

Record should state:

```text
Disposition: Needs review
Confidence: C1
Known: request parameter is passed to queryBuilder.forAccount.
Unknown: queryBuilder output, execute contract, deployed route configuration.
Next action: inspect both implementations or their trusted library model;
             compare against a parameterized safe call.
Owner and target review: <assigned person / agreed date>
```

Crucially, **write actionable questions**, rather than leaving “pending” status indefinitely without knowing what needs checking.

### 8.3. False Negative: Empty Scan Results Yet Uncovered Code

For example, Semgrep scans only `frontend/` while SQL query builders live in `backend/src/`. “0 alerts” reflects **scanner scope**, not backend security posture. Similarly, a CodeQL database may miss modules due to build/extraction failures, and ZAP may fail to log in and see only the login page.

In this case, the accurate conclusion is **analysis incomplete / coverage gap**, not a “closed false positive.” Fix scope, re-run, and save reports confirming coverage.

## 9. Control Testing: Avoiding Conclusions from Ambiguous Symptoms

A request returning HTTP `500`, a page with unusual data, or a `403` rejection is insufficient to conclude the exact vulnerability class. **Control tests** determine whether the phenomenon stems from input/security paths or from fixtures, permissions, environment, and other faults.

### 9.1. Controls for Unauthorized Access (BOLA/IDOR)

Suppose the lab has:

| Principal | Tenant | Owned Resource | Expected Permission |
| --- | --- | --- | --- |
| `alice` | `tenant-a` | `ORDER-A` | Reads Alice's own order |
| `bob` | `tenant-a` | `ORDER-B` | Cannot read Alice's order unless policy allows |
| `chloe` | `tenant-b` | `ORDER-C` | Cannot read tenant A's orders |

Test sequence:

1. Alice logs in with a **test** account and calls `GET /orders/ORDER-A`: expected allowed.
2. Bob uses the **same existing ID** `ORDER-A`: expected denied per policy.
3. Chloe calls the same ID: expected denied per tenant boundary.
4. Unauthenticated account calls endpoint: verify authentication separately.
5. Check before/after data and audit logs in the lab, recording responses with sensitive info masked.

If Bob gets `404` and Alice also gets `404`, the ID/fixture may be wrong. In that case, there is **no positive control** confirming the right test path. When Bob gets `403` and Alice gets `200` with the exact resource, there is supporting evidence that **policy works as expected in that test case**; it still does not prove every route is free of BOLA.

### 9.2. Controls for XSS in Templates

If a display name contains markup characters yet the app displays it verbatim without creating extra DOM nodes, that is evidence for that **specific render path**. Still check:

- whether the server uses template autoescape or `th:utext`/raw HTML;
- whether frontend processes data further via `textContent` or `innerHTML`;
- active Content-Type, view, and version;
- whether stored content appears on other pages/roles.

An HTML text test does not guarantee URL, HTML attribute, or inline JavaScript contexts are also safe. When recording confidence, state the **verified context** clearly.

### 9.3. How Should ZAP Results Be Interpreted?

OWASP ZAP can log HTTP requests/responses and alerts per executed checks. DAST evidence must be tied to **endpoint, login session, data state, scope, timestamp, and scan type**.

- **Passive scan** mainly observes traffic; does not automatically prove all injections/XSS were tested.
- **Active scan** can send state-changing or load-generating requests; run only on **authorized** systems and synthetic-data environments with clear limits.
- A “possible” alert may need verification before concluding; a “0 alerts” scan may stem from unreached risky paths.
- Never self-confirm a vulnerability from a single status code or random symptom; run controls and explain the mechanism.

**Never store real tokens/cookies or user data in artifacts to “add evidence.”** A good report contains **minimal yet verifiable** evidence with restricted access permissions.

## 10. Tools and Output Formats: Semgrep, CodeQL, SARIF

### 10.1. Recording Semgrep Results

Illustrative command in a repo containing internal rules:

```bash
# Scan code and save JSON report; run in test project or authorized CI.
semgrep scan --config .semgrep/security.yml \
  --json --output reports/semgrep.json .
```

Exact result structure depends on scanner version and mode. Info verifiers should extract includes **rule ID, path, location, message, severity, relevant source snippet, and metadata** if present. For syntax-matching-only rules, reports may **lack full data-flow paths**; inspect code manually or apply other analysis techniques.

When CI uses `--error` or other gates, separate **findings needing action** from **tool/rule download/parse errors**. A non-zero exit code does not explain its cause without reading logs and run status.

### 10.2. Recording CodeQL Results

CodeQL uses a code analysis database and per-language queries, exportable as SARIF:

```bash
# Assumes matching database was built; pack name must exist in environment.
codeql database analyze codeql-db codeql/javascript-queries \
  --format=sarif-latest \
  --output=reports/codeql.sarif
```

When reading CodeQL, know whether the **database build/extractor**, query pack, and source/sink models fit the framework. For taint/path findings, save relevant data paths and note unmodeled calls/libraries.

### 10.3. SARIF Helps Exchange Results, Not Replace Assessors

**SARIF** (*Static Analysis Results Interchange Format*) helps exchange findings between tools and code management platforms. A result may hold rule ID, message, locations, and analysis path data; field structure and metadata depend on the emitting tool.

Do not assume a field like `level` or `precision` **is interpreted by all tools as matching the team's confidence rubric**. When integrating, keep original tool values intact and add a separate **internal assessment field** with human verification and rationale. Uploading SARIF to a code scanning platform is a **separate operation** requiring fitting config and permissions, not an automatic result of generating the file.

### 10.4. Table of Evidence Sources and Limits

| Source | Strongest Evidence Usually Provided | What Cannot Be Concluded Alone |
| --- | --- | --- |
| Semgrep pattern | Syntactic pattern or dangerous API appears at specific site | Data flow/runtime exploitability if unmodeled by rule |
| Semgrep taint | Source–sink path per supported model and mode | All dynamic calls, all sanitizers, and all deployment contexts |
| CodeQL data flow | Data links across variables/functions, source/sink per query | Completeness of framework models and all runtime conditions |
| Manual code review | How drivers/wrappers, policies, and business logic are actually written | Runtime behavior if config/deployment differs from code |
| Unit/integration tests | Behavior for defined scenarios, fixtures, and environments | All inputs, all roles, all execution paths |
| ZAP/API/browser tests | Requests/responses, DOM, or in-scope runtime effects | Untested pages, states, or systems |
| Redacted logs/audits | Processing traces at a specific time and environment | Whether another untriggered code path is safe |

## 11. Copyable Finding Record Template

The template below suits issue trackers, pull request reviews, or internal reports. Fill in **real data** and keep “unknown” fields rather than inventing entries to complete the template.

```markdown
## Finding: <ID> — <concise issue name>

**Status:** untriaged | needs review | confirmed | false positive
            | not applicable | accepted risk | fixed | verified
**Confidence (team rubric):** C0 | C1 | C2 | C3
**For which conclusion:** <code-level / runtime / specific processing path>
**Severity / priority:** <assessed separately, with rationale>

### Scope
- Repository / module / commit / build:
- Language / framework / environment:
- Scanner, version, ruleset/query pack, rule ID:
- File:line or commit-pinned permalink:
- Date, triager, responsible owner:

### Evidence
1. Source and who can control data:
2. Propagation path (functions, parameters, returns, state):
3. Sink and exact context/argument:
4. Inspected protective controls and effect:
5. Untested scope/paths:
6. Referenced artifacts, access permissions, hash if needed:

### Runtime Verification (if applicable)
- Environment / artifact version / relevant config:
- Test identities and fixtures (do not store secrets):
- Controlled reproduction steps:
- Positive / negative control test results:
- Redacted observations and limits:

### Conclusion
- Verified observations:
- Open assumptions:
- Conclusion within exact scope:
- Why confidence is at chosen level:
- Impact scope / priority / risk assumptions:

### Actions and Lifecycle
- Owner / planned fix / mitigation controls:
- Fix commit:
- Regression tests:
- Re-scan / re-test outcome / verifier:
- Risk acceptance or exception approval, if any:
```

**Do not save tokens/passwords in “reproduction steps.”** Use test accounts and synthetic data, describing variable/role/fixture names instead of secrets. If screenshots or logs need special access permissions, note internal paths and ACLs rather than pasting raw content into tickets.

### 11.1. Writing a Testable Conclusion Sentence

Sentence pattern:

> “On **[commit/build]**, at **[file/function/route]**, **[source]** data controlled by **[actor]** flows through **[steps]** to **[sink and context]**. **[Control]** was/was not confirmed effective. Concluding **[weakness/behavior]** within **[scope]** with confidence **[level]**, based on **[evidence]**. Untested: **[limits]**; next step **[action]**.”

Such a sentence is far more useful than “High vulnerability — please fix ASAP” because it pinpoints **what needs fixing and what remains unknown**.

## 12. Managing Finding Lifecycle: Never Conflate Statuses

| Status | Meaning | Requirement Before Transition |
| --- | --- | --- |
| **Untriaged** | New tool output, unverified | Assign owner and inspection scope |
| **Needs review / suspected** | Signal exists yet lacks decisive facts | Record open questions, assignee, and deadline |
| **Confirmed** | Sufficient evidence for the **specific conclusion** | Attach evidence, confidence, and limits |
| **False positive** | Rule's hypothesis **does not hold** at evaluated site | Point out actual protection/code flow refuting hypothesis |
| **Not applicable** | Finding does not belong to target build/scope | Verify commit, module, feature/deployment, and explain |
| **Accepted risk** | Real or unexcluded weakness temporarily approved | Risk owner, compensating controls, expiration, and approval |
| **Fixed** | Code/config change expected to resolve root cause | Link commit, fix description, and added tests |
| **Verified** | Re-verified exact fix and relevant scenarios | Re-scan, regression/DAST tests as fitting, post-fix evidence |
| **Analysis incomplete** | Tool failed to analyze sufficient code/scope | Fix scan, parser/extractor, or permissions and re-run |

**Accepted risk is not a false positive.** A known bug accepted for a fixed period remains a risk; hiding it from dashboards does not erase it. Nor should status jump straight from “code fixed” to “verified” without re-running tests.

### 12.1. Deduplicating Findings and Preserving History

Semgrep and CodeQL may detect the **same root cause** with two different rule IDs and reported locations. You can merge them into **one issue to fix**, yet keep each detector, evidence trail, and scan run.

Do not merge all alerts into one issue solely for sharing a CWE, such as multiple raw HTML uses with differing sources/sinks and owners. When code changes, paths/lines may move; use commits, expressions, functions, sinks, and platform-provided fingerprints (when available) to assist tracking, while still allowing reviewers to re-verify sameness vs. difference.

### 12.2. Storing Evidence Securely with Retention Limits

Security reports can expose source paths, internal APIs, database schemas, sensitive code snippets, or response data. You must:

- restrict view permissions on artifacts, issues, SARIF, and logs by role;
- mask or strip tokens, cookies, PII, API keys, auth headers, and customer data;
- use repeatable synthetic data to minimize storing real data;
- retain commit/ruleset/environment and artifact hashes when integrity proof is needed;
- set retention periods and deletion mechanisms per internal policy;
- log who altered conclusions, confidence, or risk acceptance, with reasons.

**Traceable** evidence does not require broad public visibility. Authorized personnel simply need access to re-verify per process.

## 13. Integrating Finding Validation into CI/CD

The goal of a pipeline is not keeping dashboards at zero, but **knowing what was checked, having substantiated detections, and knowing who owns action**.

```mermaid
flowchart TD
    PR[PR / exact commit] --> SCAN[Semgrep + CodeQL]
    SCAN --> HEALTH{Full scope and error-free?}
    HEALTH -->|No| INC[Analysis incomplete: fix CI]
    HEALTH -->|Yes| NORMALIZE[Normalize reports, keep raw evidence]
    NORMALIZE --> DIFF[Compare against baseline and approved history]
    DIFF --> TRIAGE[Classify new findings and confidence]
    TRIAGE --> GATE{Gate policy violated?}
    GATE -->|Yes| FIX[Assign fix and add regression tests]
    GATE -->|No| STAGING[Deploy same commit to authorized staging]
    FIX --> PR
    STAGING --> DAST[API / ZAP / browser tests if fitting]
    DAST --> REVIEW[Verify behavior, scope, and conclusions]
    REVIEW --> ARCHIVE[Archive evidence, owner, and status]
```

### 13.1. Principles for Gates

1. **Analysis incomplete is a process failure**, not “no vulnerabilities.” Block PRs if critical code goes unscanned.
2. Block based on **newly confirmed findings** or defined policies for high-confidence rulesets. An experimental syntactic rule with many false positives should require review rather than blocking every PR.
3. **Never confuse tool severity with reviewer confidence.** Policy may weigh both, yet store them separately.
4. For high-impact suspicions lacking evidence, use **needs review with owner and SLA**, rather than auto-accepting risk or deleting results.
5. For fixed findings, require **re-scan and regression testing**; for runtime-dependent cases, add scoped API/DAST checks.
6. Allow exceptions via an approved workflow with **rationale, approver, expiration, and re-evaluation triggers**.
7. Quality reports should include **coverage**, test failures, finding counts by status, and turnaround time; “0 alerts” alone is insufficient.

### 13.2. Sample Handoff Table Between Scanner and Reviewer

| Finding ID | Rule | Initial Confidence | Reviewer Status | Missing Evidence | Action |
| --- | --- | --- | --- | --- | --- |
| `F-101` | SQL source→sink | C2 | Needs review | Driver/wrapper and deployed route | Review code, confirm API |
| `F-102` | Raw HTML output | C3 for code sink | Confirmed code-level | Runtime/role untested | Fix template, MockMvc test |
| `F-103` | Generic query input | C1 | False positive post-check | None; bind parameter seen | Tune rule, store rationale |
| `F-104` | Potential BOLA | C1 | Needs review | Missing A/B fixtures | Create synthetic data, test permissions |
| `F-105` | Scanner skipped files | N/A | Analysis incomplete | Backend module unscanned | Fix path and re-run |

**This is a hypothetical illustrative table**, not an actual scan run. Its strength is giving every row an **explicit action**, rather than a contextless “High/Low” label.

### 13.3. Conclusion Quality Governance Reporting

A team can track:

- **Coverage:** share of critical components successfully analyzed, languages, and applied rules;
- **Triage completeness:** share of findings with source/sink, confidence, status, owner, and rationale;
- **Confirmed findings:** issues proven within defined scope, broken down by consequence and asset;
- **False-positive feedback:** recurring causes used to improve rules/models;
- **Retest status:** count of findings `fixed` yet not `verified`;
- **Time to review/fix:** response and remediation times against policy;
- **Coverage gaps / runtime assumptions:** items SAST/DAST currently cannot verify.

Do not turn metrics into incentives to **disable rules or shrink scope to look good on dashboards**. Scan outputs must reflect real control posture, including remaining unknowns.

## 14. Practice Exercises: Classifying Four Records

Read each scenario and determine: (1) what conclusion has evidence, (2) what confidence fits the C0–C3 rubric, (3) next step, (4) what must not be claimed.

### Scenario A — SQL Text via Helper

```javascript
function buildQuery(id) {
  return "SELECT * FROM accounts WHERE id = " + id;
}

function getAccount(req, db) {
  return db.query(buildQuery(req.params.id));
}
```

Only the code above is known; actual driver and deployed route are unclear.

**Reference answer:** source concatenation into an SQL-shaped string is verifiable, yet you must confirm `db.query` is a sink interpreting raw SQL and whether the route is invoked. Confidence **C2** for the SQL injection hypothesis based on current code; can reach **C3 for SQL concatenation in source** since that is directly visible. Do not claim production exploitation. Next step: inspect wrapper/driver, switch to parameter binding, and add tests.

### Scenario B — XSS via Template

```java
model.addAttribute("displayName", req.getParameter("name"));
```

```html
<span th:text="${displayName}">Name</span>
```

SAST rule reports “input from request reaches template — high severity.”

**Reference answer:** verify template engine/version and text context; with Thymeleaf `th:text`, data is escaped when placed in HTML text. This is **refuting evidence against the raw HTML XSS hypothesis at that specific sink** assuming no further processing afterward. Can mark false positive for the overly broad rule with **C3 confidence for the narrow claim**, yet do not conclude the whole app lacks XSS.

### Scenario C — Scanner Reports No Alerts

Semgrep runs `semgrep scan --config ... frontend/` and returns no findings. CodeQL fails to build the backend. The owner writes “Full application secure.”

**Reference answer:** invalid conclusion. Backend was not scanned by Semgrep and CodeQL failed extraction; must record **analysis incomplete/coverage gap**, fix config, re-run, and assess other testing types. “No alerts in scanned frontend” differs from “application secure.”

### Scenario D — Suspected BOLA

Tester uses Bob's account to request `GET /orders/ORDER-A` and receives `404`; lacks data on whether `ORDER-A` exists, whether Alice can read it, and whether policy lets Bob read it.

**Reference answer:** cannot confirm **proper denial** or **vulnerability**. Need an actually existing fixture, test Alice reading successfully, test Bob/another tenant reading the same ID, and compare responses per policy. Keep status **needs review / incompletely tested**, confidence C1 for the authorization conclusion. Do not turn a `404` into proof all objects are protected.

### 14.1. Write a Short Evidence Record Yourself

Pick one scenario above and fill in:

```text
Claim under verification:
Observations (only directly seen facts):
Assumptions verified:
Assumptions unresolved:
Source / sink / control:
Conclusion (scoped):
Confidence and rationale:
Severity/priority (assessed separately):
Next evidence needed:
Owner / retest:
```

The exercise's aim is not guessing “High/Low” fastest, but **presenting reasoning another person can critique**.

## 15. Checklist Before Closing or Approving a SAST Finding

- [ ] Recorded **commit/build, scanner version, ruleset/query pack, and scan scope**?
- [ ] Distinguished **tool finding** from **reviewer-verified conclusion**?
- [ ] Is the source genuinely untrusted and who controls it?
- [ ] Which variables, calls, parameters, return values, or states form the data path?
- [ ] What **real semantics** does the sink have: SQL text, bind parameter, HTML, DOM, file, command, permission API?
- [ ] Are protections like parameterization, output encoding, sanitizers, or authorization **context-appropriate**?
- [ ] Did the tool miss any scenarios due to parsers, extractors, framework wrappers, or other languages?
- [ ] Clearly recorded what is **verified** and what remains **unverifiable** at runtime?
- [ ] Does confidence have **rubric-backed rationale**; are severity and risk priority evaluated **separately**?
- [ ] For DAST/API, used **authorized environments, synthetic data, and control tests**?
- [ ] Redacted tokens, cookies, PII, and protected read access to artifacts/reports?
- [ ] Do false positives carry evidence refuting the **specific hypothesis**, not merely a “safe” label?
- [ ] Do ignored/not-applicable/accepted-risk findings have owners, rationale, and review dates?
- [ ] Do fixed findings have **commits, regression tests, re-scan/re-test, and verifier**?
- [ ] Does the report hold enough details for **someone else to re-verify without guessing**?
- [ ] Was “0 alerts” avoided as a safety conclusion when scans lacked full scope?

**Remember:** a good security conclusion does not merely say **“vulnerable or not”**; it states **“what was seen, how far it was proven, at what confidence level, what is missing, and what comes next.”** Semgrep, CodeQL, and ZAP supply different types of evidence; verifiers must assemble them into a single record with commit, source–sink, conditions, limits, and control tests. When **confidence, severity, and coverage stay separated**, teams handle false positives fairly, avoid missing risks, and bring SAST/DAST results into CI/CD responsibly.
