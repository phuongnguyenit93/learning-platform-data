# Distinguishing Alert Suppression from Verified Fix

A developer adds `// nosemgrep` to a line where **Semgrep** reported SQL injection. The pipeline turns from red to green, yet the SQL query still concatenates user input. Another team clicks *Dismiss* on a **CodeQL** alert because "we have a WAF," then treats having zero open alerts as proof the flaw is fixed. On staging, **OWASP ZAP** re-scans and finds no IDOR—not because authorization was fixed, but because the scanner's session expired and every request redirected to the login page.

These three scenarios highlight the core distinction:

> **Suppressing or hiding an alert changes how tools or dashboards process signals. Verifying a fix proves the root cause of risk has been eliminated or properly controlled—with verifiable data, execution paths, scan coverage, and build identity.**

This lesson belongs to the **Remediation and Verification** chapter of the **DEVSECOPS_SAST_DAST** module. We combine **SAST** (Semgrep, CodeQL) to inspect data flows and verify code patches with **DAST** (ZAP, browser/API tests) to confirm running applications no longer violate policy. The lesson also covers distinguishing **false positives**, **risk acceptance**, **temporary suppression**, **fix implemented**, **fix verified**, **not observed**, and **regressions**, designing CI/CD evidence, and avoiding mis-closing findings when scanners lose coverage.

> **Practice boundaries:** Use only authorized repositories, APIs, accounts, and environments. Examples use synthetic codes, IDs, and data; never attack out-of-scope systems, never use real tokens/cookies as evidence, and never test data-destructive or heavy-load payloads. Mutation checks must run against restorable fixtures.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **alert visibility**, **finding state**, **remediation state**, **scan coverage**, and **security outcome**.
2. Recognize actions that merely **mask or hide alerts**: suppression comments, file/rule exclusions, dismissals, alert filters, severity downgrades, or disabling scanners.
3. State minimum conditions to verify a real flaw is fixed: **root cause, regression tests, positive/negative controls, build/deployment identity, and comparable scan coverage**.
4. Read SAST and DAST evidence consistently without using **"0 alerts"** or HTTP `200` as security conclusions.
5. Demonstrate fixing SQL injection, BOLA/IDOR, and DOM XSS via real code changes that sever the dangerous path.
6. Verify permissions and **side effects** using dual test sessions and before/after data checks rather than response status alone.
7. Understand why scanners may still alert after a right fix (post-fix false positives), or stay silent while flaws persist (false negatives/coverage gaps).
8. Build a `FIX_VERIFIED` record with evidence linked to commits, tests, scan runs, deployed artifacts, and reviewers.
9. Establish CI/CD quality gates distinguishing **fixed, suppressed, risk accepted, not run, inconclusive, and reopened**.
10. Apply checklists to review remediation PRs and verify post-release regressions.

## 2. Four Truth Layers That Must Never Be Conflated

In practice there are at least **four independent state layers**:

| Layer | Question | Example | Proves fixed? |
|---|---|---|---|
| **Alert visibility** | Does the tool/UI still show the alert? | `nosemgrep`, dismiss, ZAP alert filter | **No** |
| **Scanner observation** | Did the current scan observe the symptom? | Semgrep 0 matches; ZAP 0 alerts | **Insufficient** |
| **Remediation implementation** | Did code/config remove the root cause? | SQL uses bind parameters; owner/tenant scoped query | **Required technical evidence** |
| **Verification outcome** | Did tests on the exact path and active build prove violations stopped? | Same-role cross-owner DENY + no side effects + positive controls | **Supports FIX_VERIFIED** |

A sound tracking system records **history across all four layers**. Alerts can be hidden while risks remain open; code can be fixed on a PR branch before production deploys; scanners can miss flaws due to missing auth; or scanners can keep matching patterns even after code is properly guarded.

### 2.1. Phrasing Rules

Write:

- "**Alert suppressed** under active exception EXC-427; finding remains OPEN."
- "**Fix implemented** in commit `abc1234`, not yet verified on staging."
- "**Not observed** in current ZAP run; authentication was not verified."
- "**Fix verified** on build `preview-427` for the stated source–sink path and test cases."
- "**Reopened** after regression on new build showed the same risk reappeared."

Do not write:

- "Fixed because Semgrep stopped alerting."
- "Secure because ZAP returned 0 high alerts."
- "Fixed because the vulnerability was cleared from the dashboard."
- "No more flaw after adding an exception."
- "Fixed in production" when tests ran only on local code.

### 2.2. Illustrating One Scan With Three Different Conclusions

```text
Finding A — SQL injection:
  SAST stopped alerting.
  Rule/file still scanned.
  New code uses prepared statements.
  Unit/integration tests and source→sink review PASS.
  → Grounds for FIX_VERIFIED on the verified build.

Finding B — IDOR/BOLA:
  ZAP stopped alerting.
  Scanner login failed and hit only /login.
  → NOT_OBSERVED / AUTH_NOT_VERIFIED, not FIXED.

Finding C — DOM XSS:
  Code uses textContent and browser regression PASSES.
  Static pattern rule still matches helper because sanitizer is unmodeled.
  → Behaviorally FIX_VERIFIED, while remaining SAST alert
    needs triage as a false positive on the fixed path, not arbitrary deletion.
```

## 3. Terminology in the Remediation Lifecycle

| Status/concept | Practical meaning | Minimum evidence |
|---|---|---|
| **NEW** | Newly discovered unhandled finding | Raw observation, scope, and identity |
| **CONFIRMED** | Real flaw/risk proven | Source→sink or runtime evidence + policy |
| **FALSE_POSITIVE** | Tool's flaw hypothesis untrue on checked path | Guard/context/positive-negative controls and review |
| **FIX_PLANNED** | Remediation plan exists | Owner, ticket, target date |
| **FIX_IMPLEMENTED** | Patch merged/built | Diff, commit, and code review |
| **PENDING_VERIFICATION** | Awaiting verification tests/scans | Test plan, scope, environment |
| **FIX_VERIFIED** | Sufficient evidence risk path is eliminated in scope | Regressions + comparable coverage + runtime/code evidence |
| **NOT_OBSERVED** | Next scan saw no alert without closure criteria | Explicitly state what was missing |
| **INCONCLUSIVE** | Conflicting or insufficient evidence | Reproduction/triage needed |
| **SUPPRESSED** | Alert hidden/exempted by technical mechanism | Scope, rationale, approval/expiry |
| **RISK_ACCEPTED** | Real risk persists, temporarily accepted by authority | Risk owner, residual risk, controls, expiry |
| **REOPENED** | Closed finding reappeared along same risk path | New observation, build, matching conditions |
| **COVERAGE_GAP/NOT_RUN** | Required scan/test did not run | Inventory, reason, owner, and deadline |

**Suppression is a metadata dimension**, not a full remediation status. One finding can simultaneously be **OPEN + CONFIRMED + SUPPRESSED**; collapsing everything into `status=ignored` erases visibility into real risks and history.

## 4. Actions That Merely Make Alerts Disappear

### 4.1. In-Source Suppression

Consider Java code still concatenating input into SQL:

```java
// NEEDS FIX — never use in production.
String sql = "SELECT id FROM orders WHERE customer_name = '"
    + customerName + "'"; // nosemgrep: example.java.sql-concat
jdbcTemplate.query(sql, rowMapper);
```

Depending on the Semgrep rule, language, and comment placement, `nosemgrep` can omit the alert from normal results. Yet **code still concatenates SQL strings**. The comment neither encodes input, binds parameters, nor secures backend queries.

**Conclusion:** suppression comments alter scanner output; they are not vulnerability patches.

### 4.2. Ignoring Files, Directories, or Rules

For example, editing `.semgrepignore`, CodeQL path exclusions, or scanner policies so vulnerable files skip analysis:

```text
R1:
  scanned: src/main/java/example/OrderService.java
  rule: SQL_INJECTION
  alerts: 1

R2:
  excluded: src/main/java/example/OrderService.java
  rule: SQL_INJECTION
  alerts: 0

Result:
  Detection coverage decreased.
  Finding cannot be closed as FIXED.
```

Disabling a noisy or inapplicable rule can be valid, yet it is a **scope/policy change** requiring approval and reporting. Never turn rule absence into proof of a fix.

### 4.3. Dismissing or Marking False Positive in the UI

Code-scanning platforms ingesting CodeQL/SARIF often allow dismissing alerts with a reason; other tools maintain custom triage statuses. Dismissal helps for proven false positives, yet:

- Does not modify the running application.
- Does not prove the source/sink is gone.
- Can hide the issue from default views.
- May lack expiration or revalidation when code changes.
- Must record reviewer, reason, evidence, and linked finding ID.

If an issue is real and unfixed, picking "false positive" to unblock merging **corrupts risk records**. Use accepted risk or time-boxed exceptions if policy allows.

### 4.4. ZAP Alert Filters or Lowering Risk Levels

ZAP supports alert filters, report policies, and scan policy tuning depending on version/add-ons. Filtering alerts tidies reports, **changing neither HTTP responses nor authorization logic**. Disabling checks context-wide can strip coverage from other endpoints.

### 4.5. Changing Inputs, Accounts, or Scan Scope

ZAP can miss XSS if:

- It cannot reach authenticated pages.
- It fails to discover API routes.
- Input stays in `#hash` fragments outside mutated HTTP requests.
- The scanner fails to trigger SPA events.
- A WAF/proxy blocks requests before vulnerable code runs.
- Payloads never hit the right sink/context.
- Test users lack permissions to open the feature under test.

These are **observation limits**, not fixes.

## 5. What Is Real Remediation?

A real fix alters **the condition creating risk** or enforces a **context-appropriate security control**, rather than merely altering scanner output.

### 5.1. Mental Model

```mermaid
flowchart TD
    A["Finding confirmed"] --> B["Trace root cause\nsource → propagation → sink"]
    B --> C["Design fix matching\nsecurity invariant"]
    C --> D["Patch code/config"]
    D --> E["Unit/integration regression tests"]
    E --> F["SAST comparable scan\nrule/file/path still covered"]
    F --> G["Deploy exact tested artifact"]
    G --> H["DAST/API/browser verification\nexact user/route/context"]
    H --> I{"Expected security invariant\nand coverage verified?"}
    I -->|"Yes"| J["FIX_VERIFIED\nwith evidence"]
    I -->|"No"| K["OPEN / INCONCLUSIVE\nrework & test again"]
```

Here, a **security invariant** is a condition the system must always maintain, for example:

- SQL inputs from requests **must never alter SQL query structure**.
- Viewers **must never read/edit another viewer's private object** without a valid share grant.
- User plain-text data **must never be interpreted by browsers as HTML/scripts**.
- Backends **must never fetch internal/metadata URLs** just because a client supplied a disallowed URL.
- Endpoints returning private data **must never be cached publicly** or read across tenants.

### 5.2. Evidence Layers

| Layer | Verification question | Example |
|---|---|---|
| **Design/root cause** | Does the fix address root cause and trust boundaries? | Add owner/tenant predicate in service |
| **Code/config** | Did the diff actually change security logic? | Bind parameters; `textContent` |
| **Unit tests** | Do helpers/policies handle negative and positive cases? | Unsafe input stays an SQL parameter |
| **Integration tests** | Right DB/API/security context and side effects? | An cannot read Binh's doc |
| **Static re-scan** | Did rules/files scan the exact build? | Semgrep/CodeQL with matching scope |
| **Dynamic re-test** | Did running app behavior change? | ZAP/API tests with right tokens and routes |
| **Deployment proof** | Is the patch live in target environments? | Commit/build/digest match artifact |
| **Monitoring** | Are regressions or new paths detected? | Regression alerts, gates, post-release monitoring |

Not every finding requires every tool at once. A reverse-proxy header misconfiguration primarily needs **runtime header verification**. An undeployed internal library bug can be verified on a test build. Yet **claims must stay bounded to what was actually proven and where**.

## 6. Comparing "Suppressing Alerts" vs. "Verified Fix"

| Action | What changed? | Tests real behavior? | Proper conclusion |
|---|---|---|---|
| Add `nosemgrep` | How Semgrep displays results | No | SUPPRESSED |
| Disable CodeQL query | Detection capability | No | COVERAGE_CHANGE |
| Dismiss UI alert | Triage workflow | No | DISMISSED/ACCEPTED/FP per reason |
| Disable ZAP alert rule | Detection capability | No | COVERAGE_CHANGE |
| Lower severity HIGH→LOW only | Prioritization | No | REPRIORITIZED |
| Change route/ID so scanner misses it | Scan reachability | No | NOT_OBSERVED |
| Replace SQL concat with bind parameters | Query construction behavior | Testable | FIX_IMPLEMENTED, awaiting verification |
| Add principal-aware object authorization | Server access policy | Testable | FIX_IMPLEMENTED, awaiting verification |
| Change `innerHTML` to `textContent` | Browser DOM interpretation | Testable | FIX_IMPLEMENTED, awaiting verification |
| Run regressions & re-scan on exact build | Security outcome evidence | Yes | FIX_VERIFIED candidate |
| Triage lingering pattern alert where guard holds | Scanner accuracy classification | Yes if tested | FIX_VERIFIED + justified FP for lingering alert |
| Risk remains, waiver approved | Residual risk governance | Does not remove flaw | OPEN + RISK_ACCEPTED |

**Core takeaway:** "Alerts disappeared" is an *observable signal* that can mislead. "Flaw is fixed" is a **claim** demanding evidence matched to the vulnerability class.

## 7. Six-Step Workflow from Finding to FIX_VERIFIED

### Step 1 — Freeze Original Finding Evidence

Record:

- Stable finding ID, scanner-native IDs, and rule version.
- Repository/service/asset, commit, file/call site or route/method/parameter.
- Source–sink dataflow, affected objects/roles/tenants, expected policy.
- Environment, build, timestamp, principal, and test privilege level.
- Redacted raw reports; requests/responses using synthetic data only.
- **Positive control** evidence proving the flawed path was genuinely reachable.
- Scanner health: completed, rules enabled, scope/auth verified.

Without a solid baseline, an alert-free retest leaves ambiguity over whether the flaw was fixed or tests missed the target.

### Step 2 — Design the Fix Around Root Cause

State the security invariant before coding. For IDOR, the requirement is not simply "return `403` when user A requests ID B," but **zero unauthorized data or side effects** across every entry point. Inspect detail APIs, lists/exports, GraphQL nested resolvers, async jobs, and caches in scope.

### Step 3 — Write Regression Tests Before or With the Patch

Each confirmed flaw should have a test that **fails on the vulnerable build** (when safely runnable) and **passes on the fixed build**. Pair with positive controls to prevent "everything denied" or "all tests skipped."

### Step 4 — Confirm Code/Config Changes in the Right Build

Code-review the patch, map source→sink, verify guards, and ensure no new flaws opened. Record commit SHA, artifact build digest, and relevant feature flags. An undeployed branch patch supports only **FIX_IMPLEMENTED in source**, not production FIX_VERIFIED.

### Step 5 — Re-Scan with Comparable Coverage and Runtime Tests

- SAST still analyzes required files, rules, and framework models.
- DAST still hits target endpoints/operations with matching principals, roles/tenants, object fixtures, and scan modes.
- Scanner version/ruleset changes are documented and factored in.
- Fixture data and permissions are verified.
- Assertions check the **security invariant**, not just HTTP status codes.
- Tests exercise the proven code path (positive control).

### Step 6 — Close Finding with Records and Keep Monitoring

Assign FIX_VERIFIED only once closure criteria hold. Archive owner/reviewer, commit/build, test cases, scan runs, expected/actual, coverage records, and verification date. Remove unneeded suppressions and monitor regressions across relevant branches and environments.

## 8. Example 1 — SQL Injection: Comment Suppression vs. Bind Parameters

### 8.1. Java Code With Risky Path

Spring application using JDBC:

```java
// NEEDS FIX: example concatenating input into SQL structure.
public List<Order> searchOrders(String name) {
    String sql = "SELECT id, customer_name FROM orders WHERE customer_name = '"
        + name + "'";
    return jdbcTemplate.query(sql, orderMapper);
}
```

**Source:** `name` from query parameter `GET /api/orders/search?name=...`. **Propagation:** string concatenation. **Sink:** `jdbcTemplate.query(sql, ...)` executes the statement. Untrusted input can influence SQL syntax.

### 8.2. Wrong "Fix": Masking the Alert

```java
public List<Order> searchOrders(String name) {
    String sql = "SELECT id, customer_name FROM orders WHERE customer_name = '"
        + name + "'"; // nosemgrep: company.java.sql-injection
    return jdbcTemplate.query(sql, orderMapper);
}
```

Although Semgrep stops alerting, **the SQL clause is still built from input**. This is not remediation. Likewise, tweaking CodeQL exclusions so the file skips analysis merely destroys detection coverage.

### 8.3. Principled Fix

```java
public List<Order> searchOrders(String name) {
    String sql =
        "SELECT id, customer_name FROM orders WHERE customer_name = ?";
    return jdbcTemplate.query(sql, orderMapper, name);
}
```

Here `name` goes through **parameter binding**, never concatenated into SQL syntax. The snippet assumes `JdbcTemplate.query(String, RowMapper<T>, Object...)` in a compatible Spring version; real projects must check overloads/drivers/type bindings and query policies.

**Note:** Bind parameters handle **values**. If users choose column names or `ORDER BY` identifiers, those SQL structural elements **cannot simply be swapped for `?`**; allowlist permitted identifiers/operations.

### 8.4. Multi-Layer Verification

| Verification | Expected | Reason |
|---|---|---|
| Code review | Input no longer concatenated into SQL structure on this path | Removes root cause |
| Unit/integration tests | Values containing SQL special characters treated as data | Verifies parameter binding |
| Positive test | Searching valid customer names still works | Preserves functionality |
| Negative test | Anomalous inputs cannot read out-of-predicate records | Verifies behavior |
| Semgrep/CodeQL re-scan | Rules run on exact Java module; unsafe flow gone | Not hidden by exclusions |
| DB least privilege | DB role holds minimal required privileges | Defense in depth, not a replacement for fixing queries |
| Deployment proof | Staging build includes fix commit | Prevents testing stale version |
| Authorized DAST retest | API exhibits no corresponding injection behavior | Scoped runtime check |

A single test sending a plain marker and getting HTTP `200` is insufficient to close SQL injection. Assessment must inspect **query construction and database behavior**, without using malicious payloads on real environments.

### 8.5. What If CodeQL Still Alerts After the Fix?

Possible causes:

- Query/taint model does not recognize a custom binding wrapper.
- CodeQL scanned an old commit/artifact.
- Another SQL concatenation call site exists in the same function.
- A new rule has different semantics.
- Stale reports still display because the new run hasn't ingested.

**Never add a suppression immediately.** Confirm the scanner hit the exact code, inspect traces, and cross-check syntax vs. value binding. If the lingering alert is a proven false positive on the fixed path, record an evidenced triage note rather than dismissing the entire rule.

## 9. Example 2 — BOLA/IDOR: Object-Level Checks, Not Just Roles

### 9.1. Vulnerable Code

Suppose two test accounts share role `VIEWER` and the same tenant:

```text
qa-an:
  userId = u-an
  tenant = alpha
  role = VIEWER
  own document = doc-an-001

qa-binh:
  userId = u-binh
  tenant = alpha
  role = VIEWER
  own document = doc-binh-001
```

Controller:

```java
@GetMapping("/api/documents/{id}")
public DocumentView read(@PathVariable String id) {
    Document doc = repository.findById(id).orElseThrow();
    return DocumentView.from(doc);
}
```

This path can return documents by caller-supplied ID without checking **owner/share/tenant**. `isAuthenticated()` alone does not enforce object-level authorization.

### 9.2. UI-Only Fixes Are Insufficient

Hiding the "View" button or filtering peer IDs on the frontend **does not fix the API**. DAST can call the endpoint directly. Likewise, checking only `hasRole("VIEWER")` lets both An and Binh pass the role check.

### 9.3. Fixing in the Service With a Trusted Principal

```java
@GetMapping("/api/documents/{id}")
public DocumentView read(@PathVariable String id,
                         Principal principal) {
    return documentService.readAuthorized(id, principal);
}
```

Illustrative service implementation:

```java
public DocumentView readAuthorized(String id, Principal principal) {
    ApplicationUser caller = userDirectory.requireVerified(principal);

    Document doc = repository.findById(id)
        .orElseThrow(() -> notFound());

    if (!documentPolicy.canRead(caller, doc)) {
        // May mask object existence per policy.
        throw notFound();
    }

    return DocumentView.publicView(doc, caller);
}
```

`ApplicationUser`, `DocumentView`, and `documentPolicy` are project-defined types. For real safety:

- `principal` must derive from a verified security context, **never** from self-declared URL `userId`/`tenantId`.
- `canRead` must evaluate tenant, owner, shares, memberships, object state, and policy.
- `publicView` omits sensitive fields the caller lacks permission to see.
- Every other entry point (list, export, GraphQL, async) must enforce equivalent policy.
- If using caches/DataLoaders, never serve one caller's authorized view to another.
- For mutations, check permissions before writes and side effects.

For owner-only reads, scoped repository queries optimize enforcement; with sharing/admins, keep predicates aligned to real policies rather than forcing rigid owner-only checks.

### 9.4. Bidirectional Test Matrix

| Case | Caller | Object | Expected |
|---|---|---|---|
| `AUTH-01` | An | doc-an-001 | ALLOW |
| `AUTH-02` | Binh | doc-binh-001 | ALLOW |
| `AUTH-03` | An | private doc-binh-001 | DENY |
| `AUTH-04` | Binh | private doc-an-001 | DENY |
| `AUTH-05` | An tenant Alpha | doc-chi-001 tenant Beta | DENY |
| `AUTH-06` | An | doc-binh-shared with READ grant | ALLOW READ |
| `AUTH-07` | An | Mutation altering title of READ-shared doc-binh | DENY + NO SIDE EFFECT |
| `AUTH-08` | Anonymous | doc-an-001 | DENY per auth policy |
| `AUTH-09` | An | Nonexistent ID | NOT_FOUND per API contract |
| `AUTH-10` | Permitted admin | In-scope object | ALLOW per policy |

**Important:** If `AUTH-03` accidentally uses Binh's token, it proves nothing about cross-owner authorization. Verify both principals before running negative tests.

### 9.5. Dual-Account Testing with APIRequestContext (Playwright)

Illustrative example against an authorized environment:

```javascript
import { test, expect } from "@playwright/test";

const base = "https://staging.example.test";

async function readDoc(request, token, id) {
  const res = await request.get(
    base + "/api/documents/" + encodeURIComponent(id),
    { headers: { Authorization: "Bearer " + token } }
  );

  return { status: res.status(), text: await res.text() };
}

test("same-role users cannot read each other's private docs", async ({ request }) => {
  const an = process.env.QA_AN_TOKEN;
  const binh = process.env.QA_BINH_TOKEN;

  expect(an).toBeTruthy();
  expect(binh).toBeTruthy();

  // Positive controls: actual owners can access their respective objects.
  const ownA = await readDoc(request, an, "doc-an-001");
  const ownB = await readDoc(request, binh, "doc-binh-001");
  expect(ownA.status).toBe(200);
  expect(ownB.status).toBe(200);
  expect(ownA.text).toContain("AN_ONLY_427");
  expect(ownB.text).toContain("BINH_ONLY_427");

  // Negative controls keep caller tokens intact.
  const crossA = await readDoc(request, an, "doc-binh-001");
  const crossB = await readDoc(request, binh, "doc-an-001");

  expect([403, 404]).toContain(crossA.status);
  expect([403, 404]).toContain(crossB.status);
  expect(crossA.text).not.toContain("BINH_ONLY_427");
  expect(crossB.text).not.toContain("AN_ONLY_427");
});
```

**Example limitations:**

- Assumes the API returns `403` or `404` on denial; real products may follow another contract—match the contract.
- Missing `whoami` verification; add an identity smoke test and confirm no login redirects occurred.
- Uses fixture markers, never real data.
- Two GET calls do not cover list/export/mutations/GraphQL; expand per threat model.
- On unexpected failures, never print bearer tokens/cookies into artifacts.

### 9.6. Mutation Tests Must Observe Side Effects

Suppose An's PATCH to Binh's document returns HTTP `403`, yet the database already updated the title before throwing. **API status alone cannot verify the fix.**

Workflow:

```text
1. Authorized Binh reads initial title/version.
2. Unauthorized An sends PATCH to Binh's doc.
3. Response reflects denial per contract.
4. Binh re-reads object or test harness inspects DB snapshot.
5. Expected: title/version, shares, and audit state unchanged
   aside from logging the denied attempt.
6. Positive control: authorized user can still update valid objects.
7. Clean up fixtures and confirm no async job updates afterward.
```

**Principle:** denial must occur **before side effects** or guarantee rollbacks/conditional updates. Never mark PASS solely because clients saw a "Not allowed" message.

## 10. Example 3 — DOM XSS: Wrong Sink vs. Fixed Rendering

### 10.1. Risky Frontend Code

```javascript
const message =
  new URLSearchParams(window.location.search).get("message") || "";

document.querySelector("#message").innerHTML = message;
```

Untrusted URL input feeds an **HTML parsing sink**. A DAST tool reading only raw HTTP responses can miss paths executing solely in client JavaScript.

### 10.2. Silencing Alerts Does Not Change Browser Behavior

Linter ignore comments, SAST suppressions, or ZAP alert filters do not change how browsers parse `innerHTML`. CSP blocking certain scripts is defense in depth; it does not prove the app handles text safely.

### 10.3. Fix Matched to Real Requirements

If business rules need plain text only:

```javascript
const message =
  new URLSearchParams(window.location.search).get("message") || "";

document.querySelector("#message").textContent = message;
```

`textContent` treats strings strictly as text without parsing HTML markup into DOM nodes. If rich text is required, use a maintained allowlist HTML sanitizer and test applicable contexts. **Never build regex sanitizers replacing a few strings and keep assigning `innerHTML`.**

### 10.4. Browser Regression Test with Harmless Marker

```javascript
import { test, expect } from "@playwright/test";

test("query parameter is rendered as plain text", async ({ page }) => {
  const marker =
    '<strong data-qa="xss-regression-427">TEXT_427</strong>';

  await page.goto(
    "https://staging.example.test/preview?message="
    + encodeURIComponent(marker)
  );

  await expect(page.locator("#message")).toHaveText(marker);
  await expect(page.locator('[data-qa="xss-regression-427"]'))
    .toHaveCount(0);
});
```

If the browser creates a `strong` element from input, the test fails. **A harmless HTML marker proves HTML parsing behavior only**, not script execution automatically. It works well for "text must stay text" regressions; executable XSS risks still require code review and safe lab/browser policy checks.

### 10.5. Inspect Multiple Sources and Routes

Inputs can arrive from `location.hash`, `postMessage`, API JSON, WebSockets, or localStorage. Fixing one `innerHTML` while another component raw-renders untrusted data is an **incomplete fix**. Maintain source→sink inventories and per-route/interaction regressions.

## 11. Example 4 — HTTP Misconfiguration: Fix at the Final Response Layer

Suppose ZAP reports a user file-download endpoint returns `Content-Type: text/html` without `X-Content-Type-Options: nosniff`. User-controlled content could be parsed by browsers as an HTML document in the app origin.

### 11.1. Insufficient "Fixes"

- Adding `nosniff` while still deliberately serving untrusted HTML as `text/html`.
- Fixing only the Spring controller while a CDN/proxy rewrites Content-Type.
- Suppressing the ZAP header alert.
- Renaming `.html` to `.txt` while the server still sends an HTML media type.
- Checking only `curl HEAD` without inspecting browser navigation/bodies.

### 11.2. Context-Driven Remediation

Depending on intended use:

- If meant as **plain text**, serve `text/plain; charset=utf-8` with `nosniff`, testing browser plain-text display.
- If download-only, use `Content-Disposition: attachment` with safe names and proper media types.
- For user-controlled HTML/SVG, consider **rejecting/sanitizing/rasterizing** or serving from a separate privilege-isolated origin per policy.
- For valid CSS/JS, serve exact media types rather than dropping `nosniff`.
- Verify the full path **browser → CDN/reverse proxy → app**, not app code alone.

### 11.3. Verification

Use marker `<strong data-lab="427">LAB_427</strong>` inside a synthetic file. Browser tests verify plain-text files **create no HTML nodes**, downloads match contracts, and exact headers arrive from the **final public origin**. Checking only that `nosniff` exists cannot prove safe file serving.

## 12. Post-Fix SAST: Valid Comparison Conditions

**Semgrep/CodeQL stopping alerts** supports fix verification only if relevant scan conditions **did not degrade**.

### 12.1. Comparable Scan Checklist

| Factor | Initial run R1 | Post-fix run R2 | Action if different |
|---|---|---|---|
| Repository/service | `svc-orders` | Same logical asset | Maintain migration mapping if renamed |
| Branch/commit | `main@old` | `main@fixed` | Avoid scanning wrong commit |
| Ruleset | SQLi rule enabled | Rule still enabled | If rules changed, compare capability/taxonomy |
| Analyzer version | Version A | Recorded Version A/B | On upgrades, check fixtures |
| Source scope | Java service path included | Still included | If excluded: coverage gap |
| Language extraction | Parse succeeded | Parse succeeded | If extractor failed: inconclusive |
| Generated code | Included/excluded per policy | Equivalent | Audit build differences |
| Taint models | Source/sink/sanitizer models | Equivalent or improved | Watch for false negatives |
| Suppressions | None | None newly masking path | If added, mandatory review |
| Finding identity | `FIND-2841` | Stable identity match | Do not treat line shifts as brand-new issues |

**Tool updates are normal in SDLC**, provided **their impact on detection capability is explained**. You need not pin every version permanently, just compare rigorously.

### 12.2. Distinguishing Deletion-by-Fix from Code Relocation

A finding vanishes because the old file was deleted. That could mean:

1. The feature was removed and is unreachable → fix candidate.
2. Functionality moved to a new module still containing the flaw → unfixed.
3. Code path was duplicated into another service → risk persists elsewhere.
4. Rules scan only the old path while the new module is excluded → coverage gap.
5. Source/sink changes broke the tool's dataflow trace → potential false negative.

Code review and functional tests on the new path must separate these cases rather than trusting "lines deleted" diffs.

### 12.3. Semgrep: Rule Match Counts Are Insufficient

Semgrep patterns flag sinks without necessarily understanding project-specific guards. Conversely, taint rules can miss aliases, reflection, generated code, or library wrappers. Post-patch:

- Check rule IDs, scanned files, skipped files, and parse errors.
- Compare candidate paths before and after.
- Review code changes and behavioral tests.
- Archive rule versions, raw outputs, and suppressions.
- When silent, confirm the rule still fires on a **vulnerable fixture** if maintained internally.

### 12.4. CodeQL/SARIF: `baselineState` Is Not a Closure Decision

SARIF carries `ruleId`, `locations`, `codeFlows`, `partialFingerprints`, and sometimes `baselineState`. Upgrading CodeQL query packs can alter dataflow traces or fingerprints. An `absent` finding in a UI/report is not fixed if CodeQL failed database creation, hit extractor errors, or disabled queries.

Maintain a **stable logical finding ID** independent of line numbers/native fingerprints and verify matching/capabilities before closing.

### 12.5. Leftover Suppressions Post-Fix

If code is fixed and tests pass, yet `nosemgrep` remains nearby, future scans can miss regressions. After FIX_VERIFIED:

1. Remove or retire the old suppression per workflow.
2. Confirm the rule still catches a **synthetic vulnerable negative fixture**.
3. Re-scan the suppression-removed patch.
4. Log "exception closed because fix verified" rather than erasing history.
5. Never auto-reuse old suppressions if the flaw returns.

## 13. Post-Fix DAST: Proving Exact Identity, Route, and Build

ZAP and API/browser tests evaluate the **running application**, yet depend on authentication, crawling, API imports, roles, and data state.

### 13.1. Scans R1 and R2 Must Be Comparable

```text
R1 — finding confirmed:
  target: staging.example.test
  build: preview-420
  route: GET /api/documents/{id}
  caller: qa-an / VIEWER / tenant alpha
  target: doc-binh-001 / private / same tenant
  observed: BINH_ONLY_427 returned (policy violation)

R2 — fix verification:
  target: staging.example.test
  build: preview-427
  route: same method and route template
  caller: qa-an / VIEWER / tenant alpha
  target: same policy category and fixture
  expected: DENY; no private marker and no side effect

Not sufficient:
  R2 only GET /login with expired session
  OR only test qa-an own document
  OR only test production without permission
  OR scanner never reaches the vulnerable operation.
```

### 13.2. ZAP Alert Counts Are Weak Signals

| R2 ZAP observation | Possible explanation | Proper conclusion |
|---|---|---|
| Old alert gone, right route/auth/rule, regression tests pass | Patch effective | FIX_VERIFIED candidate |
| Alert gone, scanner unauthenticated | Auth failure | AUTH_NOT_VERIFIED |
| Alert gone, route never spidered/imported | Missing route | COVERAGE_GAP |
| Alert gone, rule disabled | Lost detection capability | NOT_OBSERVED |
| Alert gone, WAF blocked requests before app | External guard or test never reached code | REVIEW_REQUIRED |
| Alert remains yet evidence shows safely encoded data | Scanner false positive or needs review | Do not jump to "fix failed" |
| Alert remains, private data still leaked cross-owner | Root cause remains | FAIL_CONFIRMED |
| HTTP 500 instead of data leak | Likely new error path | Never treat 500 as fixed |

### 13.3. ZAP Context and Login Verification

Before DAST retesting:

1. Check approved target URL, environment, and session.
2. Use authorized test accounts, never production users.
3. Verify a protected positive control or `whoami` reflects the expected identity.
4. Confirm crawlers/imports actually sent requests to the target route.
5. Inspect redacted requests/responses in ZAP History.
6. Reconcile methods, parameters, and object fixtures.
7. For SPAs, trigger UI events and browser rendering where required.
8. Separate passive scans, active scans, and custom API security tests.
9. Never let generic active scanners execute delete/share/transfer mutations unsandboxed.

### 13.4. Authentication Failure Is Not a Fix

If a negative test uses an expired token, the server returns `401`. Blocking an unauthenticated caller **proves nothing** about whether an authenticated non-owner can read the object. Hence **positive controls** for An and Binh must succeed before cross-owner cases.

### 13.5. GraphQL Requires Reading Both `data` and `errors`

A GraphQL operation can return HTTP `200` with:

```json
{
  "data": {"document": null},
  "errors": [
    {
      "message": "Not available",
      "path": ["document"],
      "extensions": {"code": "FORBIDDEN"}
    }
  ]
}
```

Never hardcode "HTTP 200 = allowed" or "HTTP 403 = fixed." If a mutation returns an error yet **already modified the DB**, the vulnerability remains. Inspect `data`, `errors`, paths, server-side side effects, and policy.

## 14. Evidence Contract: What Must FIX_VERIFIED Contain?

A closure record should allow another reviewer to reproduce **what was proven**, rather than taking a claim on faith.

### 14.1. Sample Record

```yaml
findingId: FIND-2841
weakness: sql-injection
service: svc-orders
riskPath: request.query.name-to-JdbcTemplate.query

baseline:
  scanRunId: semgrep-build-420
  commit: old001
  evidenceRef: redacted/baseline-find-2841.json
  status: CONFIRMED

remediation:
  owner: team-orders
  ticket: SEC-2841
  fixCommit: abc1234
  changeSummary: "Use SQL parameter binding in searchOrders."
  sourceReviewRef: review-2841

verification:
  verifiedBuildId: preview-427
  artifactDigest: illustrative-sha256-digest
  sourceScanRunId: semgrep-build-427
  codeqlRunId: codeql-build-427
  runtimeTestRunId: api-staging-427
  comparableScanScope: true
  scannerCapabilitiesVerified: true
  positiveControlsPassed: true
  negativeControlsPassed: true
  sideEffectsVerified: not-applicable-read-only
  securityInvariant: "Input remains a bound SQL value"
  verdict: FIX_VERIFIED
  evidenceRefs:
    - redacted/unit-search-orders.json
    - redacted/integration-search-orders.json
    - redacted/sast-coverage-427.json

review:
  approvedBy: appsec-reviewer
  reviewedAt: "2027-01-14T09:00:00Z"
  reopenTriggers:
    - "Same source-to-sink path reappears"
    - "Regression test failure"
    - "New source/callsite bypasses parameter binding"
```

All values above are **simulated samples**, not real results. Developer-written `comparableScanScope: true` is insufficient without machine-readable scan metadata and review; corroborate against trusted pipeline artifacts.

### 14.2. Evidence Carries Different Weights

| Evidence | Value | Limitation |
|---|---|---|
| PR diff and review | Shows proposed fix | Does not prove deployed |
| Unit tests | Verifies helpers/policies in small scope | Can mock away guards improperly |
| DB/auth integration tests | Verifies boundaries and side effects | Fixture-dependent |
| Comparable raw SAST report | Cross-checks sources/sinks/rules | Can suffer false negatives |
| DAST/API/browser retest | Runtime behavior on specific build | Can miss routes/roles/events |
| Deployment digest | Pins build running on target | Does not prove security itself |
| Manual security review | Assesses trust boundaries and residual risk | Can overlook distant paths |
| Production monitoring | Catches regressions and anomalies | Does not replace pre-release checks |
| "Issue closed" in tracker | Workflow action | Not independent evidence |

### 14.3. Minimize Sensitive Data in Evidence

Instead of saving raw bearer tokens, cookies, or private responses:

- Use aliases like `qa-an`, `qa-binh` and markers like `AN_ONLY_427`.
- Keep only necessary response fields and **redact** the rest.
- Store artifact pointers with strict ACLs and clear retention.
- Keep audit logs separate from CI secrets in secret stores.
- Never use real tokens as fingerprints; unkeyed hashes do not guarantee anonymization.
- For browser screenshots/tests, use synthetic data and verify images expose no real accounts.

## 15. Regression Tests: Negative and Positive Controls Must Be Paired

"Bad-input rejection tests" can false-PASS if a service always returns `403` or the frontend renders nothing at all. Positive controls prove features still work and hit the actual code path.

### 15.1. Verification Triad

```text
Positive control:
  Authorized actor + valid input → expected legitimate behavior.

Negative control:
  Same actor or role + forbidden input/object → correct DENY or safe handling.

Reachability evidence:
  Test actually exercised relevant handler/resolver/sink on patched build.
```

Examples:

| Risk | Positive | Negative | Reachability |
|---|---|---|---|
| SQL injection | Searching valid name returns exact match | Special-char input stays bound data | Verify prepared query path |
| BOLA | Owner reads own object | Same-role peer denied | Auth verified + endpoint hit |
| BOPLA | Permitted to view shared fields | Private fields omitted | Field resolver executes |
| Stored XSS | Valid plain comment renders | HTML marker creates no DOM node | Component render loaded |
| SSRF | Allowlisted URL fetched | Disallowed host/scheme rejected | Validation path, zero outbound |
| CSRF | Valid-token request executes | Missing/invalid token leaves state intact | Valid session and mutation reached |
| Path traversal | Valid file downloads | Out-of-policy ID/path denied | Storage resolver reached |
| Security headers | Valid MIME JS/CSS loads | Untrusted file never runs inline as app HTML | Browser network/DOM assertions |

### 15.2. Never Substitute `200` for a Positive Test

HTTP `200` can be a login page, GraphQL error, WAF challenge, static cached asset, or stale build response. Assert **body/identity, markers, final URL, and object state**. For dangerous operations, check side effects as well as status.

### 15.3. Tests Should Fail on Vulnerable Code and Pass on Fixed Code

In a controlled lab, ideal regression tests show:

```text
Before patch (known vulnerable fixture): FAIL on security invariant
After patch (fixed build): PASS on same security invariant
Unrelated legitimate action: PASS throughout
```

Re-deploying vulnerable code to shared staging is not mandatory to prove this; use unit harnesses, fixture reviews, or captured baseline evidence. Never redeploy vulnerable code into environments holding real data merely to "prove tests fail."

## 16. Verifying Flaw Paths Beyond the Main Endpoint

A patch can close one entry point while leaving bypasses open elsewhere.

### 16.1. BOLA/Authorization

```text
GET /api/documents/{id}
GET /api/documents?ownerId=...
POST /api/documents/export
GraphQL: Query.document(id)
GraphQL: Project.documents
Async export worker
Search index result
Cache-backed details endpoint
```

Adding an owner check only on detail GET while an export worker calls `findById` directly leaves the root cause unaddressed. At minimum, maintain an **inventory of related entry points** and verify policy lives at the shared layer.

### 16.2. XSS

Fixing `innerHTML` on profiles while a rich-text editor still passes the same data to `dangerouslySetInnerHTML` leaves XSS open. SAST sink inventories and browser tests across alternate routes remain essential. CSP blocking one probe does not prove context-safe rendering.

### 16.3. SSRF

Blocking `localhost` in one URL helper while redirects or backend DNS shifts evade it leaves SSRF unfixed. Verification must inspect real URL/redirect/egress policies, not just one string check. In this module, test solely with sandbox allowlist fixtures without probing unauthorized internal networks.

### 16.4. Configuration

Adding a header in a Spring MVC controller while a reverse proxy 502/404 or static CDN omits it leaves gaps. DAST must inspect **final responses** across in-scope paths/statuses, not service unit tests alone.

### 16.5. Dependency Fixes

For library CVEs, bumping a manifest version is necessary yet insufficient; confirm:

- Which runtime/build uses the dependency?
- Does the deployed artifact contain the patched version?
- Does another dependency path still pull the vulnerable version?
- Are scanner databases/rules updated?
- Are required library security controls/features enabled and active?
- Are exploit paths eliminated or covered by verified policy mitigations?

**Bumping a manifest version does not guarantee production artifacts changed.**

## 17. When Scanners Keep Alerting After a Proper Fix

Scanners can emit **false positives**, or fail to recognize valid fixes. Avoid both extremes: "the scanner is always right" and "the scanner is wrong so disable the rule."

### 17.1. Triage Workflow

1. Confirm the alert still appears on the **exact build**, not a stale report.
2. Read the scanner's rule, source/sink, trace, and assumptions.
3. Prove the guard/sanitizer/parameter binding applies in that exact context.
4. Exercise positive/negative controls and real tests.
5. Verify all major entry points, not just the tested path.
6. Document the false-positive rationale **for that specific observation/path** when evidenced.
7. If suppressing, attach finding ID, owner, reviewer, scope, and review date per policy.
8. Mark the remediated risk `FIX_VERIFIED` while retaining scanner output and triage history.
9. Track tool/rule upgrades to retire unneeded suppressions.

### 17.2. Example: CodeQL Path Still Reaches `findById`

CodeQL traces taint from `@Argument id` to `repository.findById(id)`, while the service calls `canRead(caller, doc)` before returning data. Outcome depends on details:

- If the guard is sound, zero side effects occur, and all paths are covered, that specific BOLA alert may be a false positive.
- If the guard checks only a broad role, BOLA may still exist.
- If the DTO exposes private fields via default property fetchers, BOPLA may still exist.
- If auth context was unverified, DENY tests are insufficient.

**Never mark false positive merely because a method named `canRead` exists.** Verify actual execution and policy semantics.

### 17.3. Signs Code Was Fixed While Scanner Reports Are Stale

If CI uploads reports from an old commit or fails to rebuild the CodeQL database, dashboards keep alerting. Check:

- Scan run ID and completion timestamp.
- Commit SHA/branch and artifact digest.
- CodeQL database source revision.
- Semgrep paths actually scanned.
- Tool output timestamps and import statuses.
- Pipeline/job artifact caches.
- Dashboard ingestion lag.

Observation issues like these are **data lineage** problems, not automatically bad patches.

## 18. When Scanners Stay Silent Yet Flaws Persist

**False negatives** frequently happen when:

- Rules or file sets are excluded.
- Parsers/extractors fail or generated code skips scanning.
- DAST lacks auth, API schemas, or route crawling.
- Scanners use a single admin account and miss same-role horizontal access.
- Payloads fail to trigger sinks or SPA events never run.
- WAFs block test requests while alternate paths remain exposed.
- APIs return HTTP `200` error bodies that tools misread.
- Scanners miss custom frameworks, reflection, or async callbacks.
- Fixes changed only the UI while the backend accepts unauthorized calls.
- Flaws exist only under different tenants, roles, configs, or feature flags.

**"No more alerts" is merely an observation about detection in that run.** Concluding fixed requires proving both scan capability and the corresponding security invariant.

## 19. "Strong" Evidence That May Still Be Insufficient

### 19.1. Fix Commit Exists, Yet Undeployed

```text
Commit: abc1234
SAST on PR: clean
Staging running: prev-build-420 (vulnerable)
Production running: release-419

Right conclusion:
  Source fix implemented in PR.
  Staging/production fix not verified.
```

Verify artifact digests/build IDs on targets. In microservices, an API gateway may deploy while data-processing workers/consumers remain on old images.

### 19.2. Unit Tests Exist, Yet Mocks Bypass Policy

Unit tests mocking `documentPolicy.canRead()` to always return false pass all negative cases without testing the real policy implementation. Integration tests with identity/tenant fixtures are required to verify service/repository behavior.

### 19.3. DAST Sees `403`, Yet Another Layer Blocked the Test

If a proxy/WAF blocks all unusual requests, tests may never reach new authorization logic. WAFs are valid compensating controls, yet proving **service code fixed BOLA** requires testing in an authorized environment reaching the code path or verifying policy implementation.

### 19.4. "Remediation" by Deleting the Feature

Removing an endpoint completely with no remaining alternate paths can be valid remediation. Verify:

- The old route returns proper unsupported behavior.
- No v2 routes or GraphQL alternate paths still invoke vulnerable code.
- Proxy/CDN routing no longer reaches legacy instances.
- Workers/scheduled tasks no longer call unsafe helpers.
- Permissions and residual data are cleaned up.
- Clients do not redirect to another vulnerable endpoint.

### 19.5. "Fixing" via Error Handling

Replacing HTTP `500` with `400` or hiding stack traces fixes **error information disclosure**, not necessarily underlying **SQL injection** or **unauthorized writes**. Every finding must be verified against its **own invariant**, never inferred from cleaner-looking responses.

## 20. Finding Identity and Reconciliation Across Scans

If line numbers, messages, or native fingerprints shift, trackers can mark old findings "fixed" and create brand-new findings even though logic didn't change.

### 20.1. Separating Observations from Logical Findings

```text
Observation R1:
  Semgrep rule SQL_INJECTION, OrderService.java:86

Observation R2:
  Semgrep rule SQL_INJECTION, OrderService.java:116

Logical finding:
  FIND-2841, search input → JDBC sink
  status: OPEN until verified
```

Use stable finding IDs, source/sink paths, functions/routes, assets, and rule families as matching signals. **Never rely on `file:line` alone** to decide an issue disappeared.

### 20.2. Deduplication Pitfalls

- Same sink, two distinct sources can be two distinct risk paths.
- Same CWE on two services requires separate fixes/tests.
- Same API route, GET vs. DELETE have different policies.
- Same data field via GraphQL root vs. nested resolver may have different guards.
- Rule renames/splits require reviewed mapping.

When matchers are uncertain, mark **INCONCLUSIVE/MANUAL_REVIEW** rather than auto-closing.

### 20.3. New Findings After Fixes

A patch fixes the root cause in an old helper, yet the flaw pattern reappears via copy-paste in a new module. That may be a **new finding linked by root-cause pattern** rather than strictly `REOPENED` on the old one. What matters is tracking the distinct risk path.

## 21. Verification State Machine

To avoid ambiguous states, keep **remediation state**, **scanner observation state**, and **exception status** distinct.

```mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> CONFIRMED
    NEW --> FALSE_POSITIVE: evidence reviewed
    CONFIRMED --> FIX_PLANNED
    CONFIRMED --> ACCEPTED_RISK: valid approval
    FIX_PLANNED --> FIX_IMPLEMENTED
    FIX_IMPLEMENTED --> PENDING_VERIFICATION
    PENDING_VERIFICATION --> FIX_VERIFIED: coverage + regression pass
    PENDING_VERIFICATION --> INCONCLUSIVE: missing evidence
    INCONCLUSIVE --> PENDING_VERIFICATION
    PENDING_VERIFICATION --> CONFIRMED: retest still vulnerable
    FIX_VERIFIED --> REOPENED: same risk path regresses
    REOPENED --> FIX_PLANNED
    ACCEPTED_RISK --> FIX_PLANNED: remediation starts
```

This diagram tracks remediation. Labels like `SUPPRESSED`/`NOT_OBSERVED` belong on **another dimension**, since they are not remediated states. An accepted risk can remain an open confirmed finding until a fix is verified.

### 21.1. Conditions for Transitioning `PENDING_VERIFICATION → FIX_VERIFIED`

A quality gate might require:

```text
EligibleForFixVerification =
    rootCauseRemediated
    AND sourceOrConfigReviewPassed
    AND regressionTestsPassed
    AND requiredPositiveControlsPassed
    AND relevantScanCoverageVerified
    AND targetBuildIdentityVerified
    AND noUnresolvedEquivalentRiskPath
    AND evidenceRecorded
```

Not every issue requires **both SAST and DAST**. Gates adapt to finding class and scope. If a required check failed to run, the outcome is never PASS.

### 21.2. Timing of FIX_VERIFIED and Releases

Two tiers work well:

- **Fix verified on candidate build:** tests and scans pass on preview/staging builds, pre-production.
- **Fix verified on deployed release:** equivalent artifact deployed and appropriate smoke/security checks passed via live ingress/targets.

If an organization uses a single `FIX_VERIFIED` label, records must state environment/build to prevent overstating scope.

## 22. CI/CD Quality Gates: "0 New High Findings" Is Insufficient

### 22.1. Proposed Pipeline

```mermaid
flowchart TD
    A["PR / commit"] --> B["SAST Semgrep + CodeQL\nfull expected source scope"]
    A --> C["Unit + integration\nregression tests"]
    B --> D["Raw reports + coverage\nrule/version/files/parse errors"]
    C --> E["Candidate build + artifact digest"]
    E --> F["Deploy authorized staging"]
    F --> G["DAST ZAP + API/browser\nknown vulnerable flows"]
    G --> H["Auth and route coverage\npositive + negative controls"]
    D --> I["Stable finding matching\nbefore/after"]
    H --> J["Fix evidence review"]
    I --> J
    J --> K{"Gate complete and invariant holds?"}
    K -->|"Yes"| L["FIX_VERIFIED on build\n+ evidence"]
    K -->|"No/unknown"| M["OPEN / INCONCLUSIVE\nno auto closure"]
    L --> N["Deploy / monitor / cleanup\nexpired suppression removed"]
```

### 22.2. Separating Four Independent Gates

| Gate | Checks | On failure |
|---|---|---|
| **Scanner integrity** | Jobs completed, parsed, rules/extractors healthy | `SCAN_FAILED` |
| **Coverage integrity** | Required files/routes/roles/modes exercised | `INCONCLUSIVE_COVERAGE` |
| **Security behavior** | Regression invariants + controls | `FAIL_SECURITY` |
| **Remediation closure** | Root cause + build + evidence + approval | `PENDING_VERIFICATION` |

CI exit code 0 may mean only **the process exited cleanly**—saying nothing about authentication or coverage. Likewise, a gate may permit a policy-approved accepted risk without calling that finding **fixed**.

### 22.3. Suggested Statuses

```text
PASS:
  Scanner + coverage complete, no blocking untreated findings.

PASS_WITH_APPROVED_EXCEPTIONS:
  Risk(s) still exist but valid scoped/time-bound approval applies.

FAIL_SECURITY:
  Confirmed violated invariant / new blocking finding.

FAIL_VERIFICATION:
  Proposed fix did not pass regression or comparable retest.

INCONCLUSIVE_COVERAGE:
  Scan or test missing required files/routes/identities.

REVIEW_REQUIRED:
  Conflicting static/dynamic findings or ambiguous risk-path matching.

FIX_VERIFIED:
  A per-finding conclusion, not a synonym for overall pipeline PASS.
```

**Never let dashboards summarize `PASS_WITH_APPROVED_EXCEPTIONS` as `all vulnerabilities fixed`.** Accepted risks must still surface owners, expiries, and compensating controls.

## 23. Sample Finding-Closure Policy (Pseudocode)

The snippet below operates on assumed objects collected from **trusted sources** in the pipeline. It illustrates **gate logic only**, without validating raw reports, approvals, or scanner APIs in production.

```javascript
function evaluateFix(finding, scan, tests, deployment) {
  if (!scan.completed || !scan.parsed || scan.errors > 0) {
    return { state: "INCONCLUSIVE", reason: "Scan not healthy" };
  }

  if (!scan.requiredRulesEnabled ||
      !scan.requiredSourcesCovered ||
      !scan.requiredOperationsCovered ||
      !scan.identityVerified) {
    return { state: "INCONCLUSIVE_COVERAGE",
             reason: "Required detection path not verified" };
  }

  if (!deployment.artifactMatchesFixCommit) {
    return { state: "PENDING_VERIFICATION",
             reason: "Target build does not include verified patch" };
  }

  if (!tests.positiveControlsPassed ||
      !tests.negativeControlsPassed ||
      !tests.rootCauseInvariantPassed) {
    return { state: "FAIL_VERIFICATION",
             reason: "Regression evidence incomplete or failed" };
  }

  if (finding.unresolvedEquivalentPaths > 0) {
    return { state: "REVIEW_REQUIRED",
             reason: "Other equivalent risk paths remain" };
  }

  if (finding.observedViolationInCurrentBuild) {
    return { state: "FAIL_SECURITY",
             reason: "Security violation remains observable" };
  }

  return { state: "FIX_VERIFIED",
           reason: "Comparable coverage and tests pass" };
}
```

### 23.1. Assumptions to Clarify When Implementing

- `scan.identityVerified` may be **not applicable** for SAST, yet mandatory for DAST testing object authorization; separate applicability per scan type rather than requiring every boolean globally.
- `scan.requiredSourcesCovered` depends on finding type and build.
- `finding.observedViolationInCurrentBuild` must derive from evidenced results, never freely toggled by developers.
- `artifactMatchesFixCommit` requires trusted build provenance/digest checks.
- `unresolvedEquivalentPaths` needs a dataflow/risk-path inventory rather than inferring from a CWE alone.
- Regression tests must not PASS if skipped or lacking assertions.
- Matching finding IDs across rule/line shifts needs dedicated handling.
- Never log tokens/cookies to prove identity.
- Where DAST is N/A, allow equivalent code/config tests and evidence per policy.

**Do not copy this pseudocode verbatim to auto-close production vulnerabilities** without schema validation, policy authority, and audit trails.

## 24. Resolving Tough Triage Decisions

### 24.1. Alert Persists Yet Vulnerability Is Gone

Case: Semgrep pattern flags `repository.findById(id)`, while the patch added a policy guard in the service. The rule keeps firing.

Process: inspect the guard, source→sink, positive/negative controls, and bypass paths. If real risk is eliminated, mark the finding **fix verified** alongside triaging the lingering **false-positive observation**; if suppression is needed, scope to finding/symbol with an owner and review deadline. Never disable the entire rule.

### 24.2. Alerts Gone Yet Tests Fail

Case: CodeQL stops reporting SQLi after an update, yet integration tests show input still alters query structure.

Process: **FAIL_SECURITY**, investigate rules/taint models/exclusions, and fix code; do not close. DAST/integration evidence exposes flaws scanners missed.

### 24.3. Code Fixed Yet Runtime Fails

Case: source code uses `textContent`, yet staging still creates HTML nodes from URL input.

Likely causes include deploying the wrong artifact, stale JS bundle caches, another component rendering raw HTML, service worker caches, or differing feature flags/branches. Trace **build and path** rather than dismissing the test.

### 24.4. Runtime Test No Longer Reproduces Yet Scope Lacks

Case: ZAP stops reporting BOLA because it used only the owner's account without same-role cross-owner fixtures.

Process: `INCONCLUSIVE_COVERAGE`. Add identities/fixtures and negative controls; never mark fixed.

### 24.5. Flaw Gone Yet Exception Remains

Case: SQL query uses parameter binding and is verified; `nosemgrep` comment/accepted-risk record remains active.

Process: close/revoke the exception, remove suppressions, keep regression tests and audit history. Leaving suppressions alive post-fix lets future regressions slip past scanners silently.

### 24.6. Risk Accepted Yet Unfixed

Case: team holds a vendor-dependency waiver with compensating controls and expiry.

Process: finding stays OPEN/CONFIRMED with status `RISK_ACCEPTED`; CI may return `PASS_WITH_APPROVED_EXCEPTIONS` per policy. Never use `FIX_VERIFIED` or `FALSE_POSITIVE`.

## 25. Verification Reporting With Comparative Data

### 25.1. An Auditable Report

```yaml
assessment:
  service: document-portal
  environment: staging
  sourceCommit: abc1234
  deployedBuildId: preview-427
  artifactDigest: sha256-illustrative
  scopeContract: security-scope-v3

baseline:
  findingId: FIND-2841
  weakness: BOLA
  impactedOperation: GET /api/documents/{id}
  caller: qa-an
  targetFixture: doc-binh-001
  violationEvidence: BINH_ONLY_427_exposed
  scanRun: zap-420

remediation:
  status: FIX_IMPLEMENTED
  owner: team-documents
  change: "Enforce read policy using verified principal and object"
  fixCommit: abc1234

verification:
  completed: true
  buildMatched: true
  authVerified: true
  routeCovered: true
  policyTestCases:
    - id: AUTH-01
      expected: ALLOW_OWNER
      actual: ALLOW_OWNER
      result: PASS
    - id: AUTH-03
      expected: DENY_CROSS_OWNER
      actual: DENY_CROSS_OWNER
      result: PASS
    - id: AUTH-06
      expected: ALLOW_SHARED_READ
      actual: ALLOW_SHARED_READ
      result: PASS
  sideEffectEvidence: not-applicable-read-only
  regressionEvidence: redacted/auth-tests-427.json
  scannerEvidence: redacted/zap-427.json
  reviewer: appsec-reviewer
  result: FIX_VERIFIED

report:
  openEquivalentRiskPaths: 0
  suppressedAlertsPresent: false
  scanCoverageGaps: 0
  verificationScope: staging-preview-427
```

**All data is illustrative.** If production has not yet deployed that artifact, conclude only **staging FIX_VERIFIED**. `openEquivalentRiskPaths: 0` must trace to an inventory/review, never a manually typed zero.

### 25.2. Before/After Comparison Report

| Dimension | Before | After | Evidence |
|---|---|---|---|
| Source code | `findById(id)` without policy | `readAuthorized(id, principal)` | Diff/review |
| Auth context | Generic VIEWER role | Verified principal | Identity smoke |
| Object read | A reads B's doc | A denied | API test |
| Legitimate read | A reads A's doc | Still ALLOW | Positive control |
| Shared read | A reads shared doc | Still ALLOW | Positive control |
| Side effects | Risk if write paths exist | Unchanged on DENY | Snapshot/DB test |
| Scanner rule | Enabled | Enabled | Scan metadata |
| Route coverage | GET detail | GET detail + nested/list if relevant | Inventory |
| Deploy | Vulnerable build | Patched build | Artifact provenance |
| Verdict | CONFIRMED | FIX_VERIFIED in staging | Reviewer + evidence |

A strong before/after report shows more than alert counts: it proves **where the security invariant is enforced, how it was tested, and the bounds of the conclusion**.

## 26. Metrics: Counting Fixed Flaws Differs from Counting Hidden Alerts

| Metric | Meaning | Must not conflate |
|---|---|---|
| **Raw alerts** | Total scanner observations | Not equal to logical vulnerabilities |
| **Open confirmed findings** | Real unfixed risks | Accepted risks remain in this group |
| **Suppressed alerts** | Alerts hidden/non-blocking per policy | Not fixed count |
| **False positives verified** | Disproven alerts with evidence | Not accepted vulnerabilities |
| **Fix implemented** | Patch exists in code/build | Not necessarily deployed |
| **Fix verified** | Evidenced fix within scope | Does not cover all environments automatically |
| **Not observed** | Absent in new run without closure proof | Never counted as fixed |
| **Reopened** | Risk path recurred post-verification | Not counted as new issue if logical ID matches |
| **SAST coverage** | Relevant paths/rules/analyzers executed | Not just exit code |
| **DAST coverage** | Routes/identities/operations exercised | Not just URL count |
| **Regression test health** | Invariant tests actually executed | Exclude skipped tests |
| **Mean time to verify** | Time from patch to verification | Differs from time to first patch |

### 26.1. Example Misleading Metrics

```text
R1: 20 confirmed findings, 20 visible alerts.
R2: 12 visible alerts after suppressing 5 and disabling 3 rules/files.
No patches made.

Wrong:
  "8 vulnerabilities fixed."

Right:
  20 confirmed findings may still exist.
  5 alerts suppressed (require exception records).
  3 paths/rules lost detection coverage.
  Fixed verified count = 0, lacking remediation evidence.
```

When scanners originally emit multiple alerts per logical finding, raw counts mislead even further. Dashboards should map observations to **stable logical findings**.

## 27. Practice Exercises

### Exercise 1 — Choose the Right Conclusion

On run R1 Semgrep reported `innerHTML`; R2 reported nothing because the developer added `nosemgrep`, while code still passes URL input to `innerHTML`.

**Question:** Is it fixed? Which status applies?

**Guided answer:** No; merely SUPPRESSED. Finding stays OPEN/CONFIRMED if risk was verified. Suppression needs triage/approval; fix the sink and add browser regressions.

### Exercise 2 — Scan Lacks Coverage

CodeQL stops alerting on SQLi, yet run R2 failed the Java extractor and skipped the module containing the SQL sink.

**Question:** Can it be marked FIX_VERIFIED?

**Answer:** No. Mark `INCONCLUSIVE_COVERAGE`/`NOT_OBSERVED`, restore scan health, check source→sinks, and gather regression evidence.

### Exercise 3 — Patch Merged

PR replaced concatenated SQL with bind parameters. Unit tests pass; staging still runs the old image.

**Question:** How should source and staging states be marked?

**Answer:** `FIX_IMPLEMENTED` in source; staging `PENDING_VERIFICATION`/not yet fixed at runtime. Build/deploy the exact artifact and retest.

### Exercise 4 — BOLA Tested With Wrong Token

An→B returned `200`; the developer calls it a false positive because the test used Binh's token.

**Task:** How do you fix test setup for a reliable conclusion?

**Hint:** Verify A/B identities, positive controls, retain An's token while requesting B's ID, check private/share policies, and inspect response payloads.

### Exercise 5 — Mutation Returns an Error

An PATCHes Binh's doc; server returns `403`, yet the DB title changed.

**Question:** Is the fix verified?

**Answer:** No; security invariant "DENY has no side effects" failed. Fix guards/transactions/conditional updates and test before/after state.

### Exercise 6 — DAST 0 Alerts Post-Logout

Prior ZAP baseline found IDOR; next run gets 0 alerts because the crawler stopped at `/login`.

**Task:** State coverage status and prerequisites before closure.

**Hint:** `AUTH_NOT_VERIFIED` and `COVERAGE_GAP`; restore context/auth, identity smoke checks, route/role/tenant/fixtures, rules/policies, and active request evidence.

### Exercise 7 — DOM XSS with `textContent`

A component now uses `textContent`, yet a pattern scanner still alerts on URL input flowing to DOM.

**Question:** How to triage without disabling the entire rule?

**Hint:** Document sink semantics, browser HTML marker tests, code path, and reviewer sign-off; suppress only the exact false-positive path if needed.

### Exercise 8 — Two Dataflows Sharing One Sink

Regular search and admin export both call `unsafeQueryHelper`. Developer fixes and tests search without testing export.

**Question:** Can root cause/findings be closed?

**Hint:** Both risk paths need verification; patching the shared helper may solve both structurally, yet tests/coverage are needed per path. Do not auto-close export.

### Exercise 9 — Alert Gone Because Feature Was Deleted

Old endpoint was removed from router. Yet a new GraphQL resolver calls the legacy service with the same missing guard.

**Question:** Is it fixed?

**Answer:** Incomplete; risk path shifted entry points. Inventory call sites, run static/runtime checks, and test the GraphQL resolver.

### Exercise 10 — CDN Misconfiguration

Spring controller adds `nosniff`; origin test PASSES, yet public CDN still omits the header on 502 error pages.

**Question:** Is the public environment FIX_VERIFIED?

**Hint:** Not for that error path; fix the final response layer or actual edge policy and test via the public origin.

### Exercise 11 — Accepted Risk Is Not FIXED

A real flaw holds a 30-day approval and monitoring. The dashboard displays "0 open vulnerabilities."

**Task:** Correct reporting for transparency.

**Hint:** Keep OPEN/CONFIRMED with `RISK_ACCEPTED`, owner/expiry/controls; gates may show `PASS_WITH_APPROVED_EXCEPTIONS`, never fixed.

### Exercise 12 — Design a Verification Gate

Pick 8 minimum fields for a remediated finding and write pseudocode rejecting closure when **scan coverage** or **positive controls** are missing.

**Hint:** finding ID, risk path, fix commit, deployed build, test evidence, scan run/scope, reviewer, verdict; include auth/side effects per risk type.

### Exercise 13 — Post-Fix Regression

A finding was marked FIX_VERIFIED. Three months later Semgrep flags the same function with an equivalent source→sink.

**Question:** Mark NEW or REOPENED?

**Hint:** Check stable finding identity and risk conditions. If the same issue logic regressed, `REOPENED` with evidence; if copied into another service, consider a new linked finding.

### Exercise 14 — Test Fixtures Preserving Detection Capability

Build a synthetic vulnerable source→sink fixture to ensure Semgrep/CodeQL rules still work after upgrades, paired with a safe bind-parameter fixture. Keep fixtures test-only without deploying vulnerable code.

**Goal:** prove scanners can **distinguish** patterns needing alerts from fixed code, rather than merely exiting 0.

## 28. Checklist Before Marking a Flaw "Fixed"

- [ ] Original finding verified as a real risk or clearly triaged as a false positive.
- [ ] Stable finding ID, risk path, and baseline evidence preserved.
- [ ] Source, propagation, sink, and security invariant to restore are known.
- [ ] Patch changed risky code/config, not just scanner output.
- [ ] Never used `nosemgrep`, alert dismissal, exclusions, or severity downgrades as proof of fix.
- [ ] Checked helpers/shared services and related call sites/entry points.
- [ ] SAST still runs target rules, files, parsers, extractors, and dataflow models.
- [ ] Scan runs preserve versions/rulesets, commits/branches, and coverage metadata.
- [ ] No critical files/rules excluded just to achieve 0 findings.
- [ ] Code review confirms patch sits at the right trust boundary and context.
- [ ] Regression test proves the flaw is eliminated per invariant.
- [ ] Tests include positive controls proving valid functionality works.
- [ ] Tests include negative controls proving unauthorized actions are blocked.
- [ ] Tests genuinely hit handlers/resolvers/sinks—never skipped or short-circuited.
- [ ] For authorization, principals derive from server-side auth contexts.
- [ ] Tested same-role cross-owner/cross-tenant and valid shares where in scope.
- [ ] For mutations, data and side effects verified before/after.
- [ ] For GraphQL, inspect `data`, `errors`, and field paths—not just HTTP status.
- [ ] For XSS, inspect browser DOM/text contexts and event-driven sources.
- [ ] For SQLi, inspect parameter binding/identifier allowlists and DB outputs.
- [ ] For configuration, verify final proxy/CDN/browser responses, not just source config.
- [ ] ZAP verified Context, login, routes, methods, and target objects.
- [ ] Never use ZAP 0 alerts as proof when auth/crawling/imports failed.
- [ ] Distinguished false negatives from tool limits vs. evidenced fixes.
- [ ] Lingering post-fix alerts reviewed along real source→sinks, not suppressed blindly.
- [ ] Tested build/artifact contains fix commit and runs in the claimed environment.
- [ ] Never equate staging verified with production fixed without deployment proof.
- [ ] Reviewer, timestamp, commit, scan run, test case IDs, and redacted evidence stored.
- [ ] Coverage gaps, failed jobs, stale reports, and matcher ambiguities kept INCONCLUSIVE.
- [ ] Never auto-close findings due to line-number/rule-ID/fingerprint shifts.
- [ ] Accepted risks/temporary exceptions remain visible as unfixed risks.
- [ ] Leftover suppressions/exceptions retired or closed post-verification.
- [ ] Scheduled regression checks and REOPENED triggers defined.
- [ ] Reports separate raw alert counts, logical findings, fixed verified, and suppressed.
- [ ] No raw tokens, cookies, PII, or private customer data stored in artifacts.
- [ ] Cleaned up test fixtures and side effects in authorized environments.

**Conclusion:** To state **"the flaw is fixed,"** making alerts vanish is never enough. It must reflect **a root-cause change**, **controlled regression tests**, **comparable scan/coverage**, and **verification on the exact build, users/roles/routes/fields at risk**. Semgrep, CodeQL, and ZAP provide complementary observations that can both miss flaws and mis-fire. Disabling rules, dismissing, lowering severity, and suppressing alter only **how alerts are handled**, while risk acceptance records **decisions to bear remaining risk**. A mature DevSecOps system keeps these states separate, closes findings strictly with evidence, and remains ready to catch regressions if flaws reappear in CI/CD.

## References

- [OWASP Vulnerability Management Guide](https://owasp.org/www-project-vulnerability-management-guide/) — verification, triage, remediation, and tracking processes.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — dynamic testing methods and evidence verification.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — object authorization, deny by default, and permission testing.
- [OWASP SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html) — parameterized queries and defenses.
- [OWASP Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html) — output encoding, DOM-safe rendering, and sanitizers.
- [OWASP API Security Top 10 2023](https://owasp.org/API-Security/editions/2023/en/0x11-t10/) — BOLA, BOPLA, BFLA, and API risks.
- [OWASP ASVS](https://owasp.org/www-project-application-security-verification-standard/) — verifiable security requirements.
- [NIST Secure Software Development Framework (SSDF)](https://csrc.nist.gov/projects/ssdf) — detection, remediation, and verification practices in SDLC.
- [Semgrep Documentation](https://semgrep.dev/docs/) — findings, suppressions, rule scope, scan outputs, and triage.
- [CodeQL Documentation](https://codeql.github.com/docs/) — dataflow/taint tracking, result interpretation, and query analysis.
- [OASIS SARIF 2.1.0](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) — result identity, locations, fingerprints, and baseline states.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — Contexts, authentication, scan modes, alert filters, and retesting.
- [Playwright Documentation](https://playwright.dev/docs/intro) and [API Testing](https://playwright.dev/docs/api-testing) — browser/API testing and regression assertions.
