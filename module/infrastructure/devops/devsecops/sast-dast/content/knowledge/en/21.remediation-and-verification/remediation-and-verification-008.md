# Re-Running SAST and DAST on the Remediated Version

A development team resolves an SQL injection alert by replacing SQL string concatenation with a parameterized query. The pull request merges, Semgrep reports zero findings, and OWASP ZAP re-scans staging with `0 alerts`. The team wants to move the ticket to **Verified Fixed**. However, checking closer reveals ZAP hit last week's deployment while CodeQL analyzed a database built from a different commit. This illustrates a common pitfall: **a clean scan result is not proof of successful remediation unless the scan target and test conditions are verified**.

In the **DEVSECOPS_SAST_DAST** module, **SAST** (such as Semgrep and CodeQL) provides evidence on source code, function data flows, and sinks; **DAST** (such as OWASP ZAP) observes behavior of the running application. After a patch, the two techniques complement rather than **replace one another**. SAST shows SQL construction changed at the call site; DAST proves a valid HTTP flow still works and negative controls cause no unintended effects. Both have limits across rules, code coverage, sessions, environments, and behavioral reproduction.

This lesson belongs to the **Remediation and Verification** chapter and walks through **confirmed finding → reviewed fix → SAST re-run → deploy exact artifact → scoped DAST re-run → regression checks → evidence archival and finding closure decision**. All examples use hypothetical repositories, synthetic data, and authorized labs/staging; never scan out-of-scope targets or generate destructive load/impact in real environments.

> **Principle:** "Finding no longer appears" is an **observation**. "Remediated and verified" is a **conditional conclusion** requiring proof of root-cause fix, exact version, valid testing, zero regressions, and stated remaining limitations.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **fix implemented**, **merged**, **built**, **deployed**, **SAST retested**, **DAST retested**, and **verified fixed**.
2. Build a traceability chain **finding ID → root cause → fix commit → build/container digest → staging deployment → SAST/DAST run IDs → closure decision**.
3. Re-run Semgrep/CodeQL on the exact **code and ruleset**, reconciling original findings with full/targeted analysis; spot rule drift and incomplete extraction.
4. Verify ZAP ran against the **remediated deployment**, matching URLs, routes, roles, tenants, sessions, data, and business states.
5. Build **positive, negative, regression, and safety controls** to distinguish fixed risk from early-blocked requests or unvisited branches.
6. Interpret SAST/DAST **agreement, disagreement, or missing coverage** without confusing false positives, false negatives, and not tested.
7. Verify specific remediation categories: SQL injection, XSS, BOLA/IDOR, CSRF, configuration, and dependency-related issues.
8. Design **CI/CD quality gates** and retest evidence packages for reviewers, release owners, and audits.

## 2. Retest Process: Changing Code Does Not Equal Verified Remediation

### 2.1. Six States to Keep Separate

| State | Question to answer | Typical evidence | What it does NOT prove yet |
| --- | --- | --- | --- |
| **FIX_PROPOSED** | Is there a root-cause fix plan? | PR, threat hypothesis, code diff | Patch may still be wrong |
| **FIX_IMPLEMENTED** | Are code/config changed and tests added? | Fix commit, code review, test output | Code may not be deployed yet |
| **FIX_MERGED** | Is the commit on the target branch/release? | Merge commit, release tag | Deployment may not run that commit |
| **SAST_RETESTED** | Did scanners analyze the fixed build with right rules/context? | Semgrep JSON, CodeQL SARIF, build/extraction metadata | Runtime may remain untested |
| **DAST_RETESTED** | Was the fixed app tested in meaningful runtime context? | Image digest, ZAP History, auth canary, assertions | Out-of-scope code/config may still be flawed |
| **VERIFIED_FIXED** | Is there enough evidence root cause is handled without breaking valid flows per policy? | Patch + tests + scans + reviewer decision | Does not guarantee zero flaws app-wide |

In some organizations, verifying a flaw class finishes with SAST and integration tests if no corresponding DAST path exists. However, when **lesson objectives call for re-running both SAST and DAST**, state clearly which layers ran and which are N/A or blocked. Never force a `PASS` status for an unexecuted technique.

### 2.2. Verification Chain Diagram

```mermaid
flowchart TD
    A[Triaged finding / clear hypothesis] --> B[Root cause + affected scope]
    B --> C[Fix commit + security regression tests]
    C --> D[Build / test artifact with digest]
    C --> E[Semgrep / CodeQL rerun on exact revision]
    D --> F[Deploy isolated staging, verify image digest]
    F --> G[DAST preflight: health, auth, fixture, route]
    G --> H{Preflight valid?}
    H -->|No| X[INCOMPLETE: fix setup, never claim fixed]
    H -->|Yes| I[ZAP scoped scan + functional/security assertions]
    E --> J[Compare baseline and source-to-sink]
    I --> K[Check state, health, cleanup]
    J --> L[Evidence bundle + findings triage]
    K --> L
    L --> M{Oracles met and no regressions?}
    M -->|Yes| N[VERIFIED_FIXED per scope and policy]
    M -->|No| O[NEEDS_REVIEW / REOPEN / COVERAGE_GAP]
```

Arrows represent logical dependencies, not strict sequential execution. SAST and builds can run in parallel; what matters is that artifacts **all reference the exact revision and run context**.

### 2.3. Three Categories of Retest Questions

1. **Code-level:** has the dangerous processing path in code been removed/replaced with the right sink control?
2. **Runtime-level:** on the corresponding deployed build, do valid requests reach the target feature and does the app respond properly to input/role variants?
3. **Release-level:** has the change passed regressions, monitoring, rollback planning, and release-scope approval?

For example, fixing SQL injection with parameter binding is strong code-level evidence. Yet if ZAP runs with an expired session and gets redirected to login, **DAST never tested the SQL sink**. Conversely, an endpoint returning 200 on normal keywords **does not prove** the driver bound parameters safely.

## 3. Preparing Findings Before Re-Running

### 3.1. Original Finding Records Must Be Specific

You cannot design a good retest from vague notes like "API has security flaw." At minimum, capture:

| Attribute | Hypothetical example | Role |
| --- | --- | --- |
| Finding ID | `F-SQL-042` | Linking key across all runs |
| Type/hypothesis | Request keyword enters SQL text | Defines the oracle to verify |
| Source | `POST /api/reports/preview`, `filter.keyword` | Tested input location |
| Sink | `JdbcTemplate.queryForList(sql)` | Execution point to verify |
| Preconditions | Alice, REPORT-A, tenant A, ACTIVE state | Prevents scan missing the branch |
| Pre-fix evidence | SAST trace + DAST/coded integration test | Baseline comparison |
| Prior environment/build | Old commit/artifact, scan run IDs | Establishes baseline |
| Expected remediation | Fixed SQL + bind parameters | Root-cause fix criteria |
| Related paths | Report export, scheduled preview sharing helper | Avoids fixing one endpoint while missing callers |
| Owner and due date | Assigned team | Accountability |

Do not store raw credentials, real user responses, or sensitive payloads in shared tables. If request evidence must be retained, store redacted versions in restricted storage linked by ID.

### 3.2. Identify Root Cause Before Picking Tests

Suppose DAST flags SQL injection on `POST /reports/preview`. The root cause may be **concatenating keyword into SQL text**, not merely "missing quote filtering." Patching by stripping a few special characters misses other code paths or inputs.

**Remediation criteria** should derive from **sink mechanics**:

- SQL values passed via **bind parameters**, never concatenated into query structure;
- SQL identifiers like column/sort names use **allowlist mappings** since identifiers cannot bind as ordinary values;
- HTML text uses context-appropriate output encoding/DOM APIs instead of ad hoc string replacements;
- files/paths constrained within permitted directories/policies with resource verification;
- permissions driven by **authenticated subject, tenant, and object policy**, never client-supplied IDs alone.

During verification, inspect **the entire source → validation → service → sink path**, not just diffs containing reassuring helper names like "safe."

### 3.3. Plan Tests Before Fixing Code to Avoid Bias

Write upfront:

1. **Positive control:** valid requests and identities still complete business workflows post-fix.
2. **Security negative control:** unauthorized actions are blocked or data stays strictly values without altering control syntax.
3. **Boundary cases:** unusual valid inputs, different roles/tenants, schema edges, and workflow states.
4. **Regressions:** neighboring endpoints/shared helpers remain unbroken; required compatibility preserved.
5. **Evidence oracle:** exact criteria proving "root cause resolved" vs. incomplete.
6. **Stop/cleanup:** rate caps, non-destructive operations, sandboxed side effects.

Tests written after seeing "0 alerts" easily suffer from cherry-picking convenient inputs. Early test plans and owner sign-off ensure unfavorable scenarios are covered.

## 4. Proving SAST Analyzed the Exact Fixed Version

### 4.1. Lock Revision and Ruleset

For valid before/after comparisons, align:

```text
Before:
  source_commit = C_old
  semgrep_version = S_old
  semgrep_rules_digest = R_old
  codeql_version = Q_old
  codeql_query_pack = P_old
  source/module scope = SRC_old

After:
  source_commit = C_fix
  semgrep_version = S_fix
  semgrep_rules_digest = R_fix
  codeql_version = Q_fix
  codeql_query_pack = P_fix
  source/module scope = SRC_fix
```

If rulesets/tools/scopes changed, counts **are no longer directly comparable** by alert total alone. Document the change, and run a **controlled comparison using the same ruleset on both revisions** if needed to isolate fix effectiveness, with authorization and without overwriting prior reports.

### 4.2. Semgrep: Re-Check the Same Rule and Same Sink

Example in a lab repository containing a verified internal rule file:

```bash
# Illustrative command, not executed during authoring.
# Output stored in protected area; no secrets in paths.
semgrep scan \
  --config .semgrep/security.yml \
  --json \
  --output semgrep-after.raw.json \
  .
```

When reading the report, check the **original rule ID**, affected files/call sites, similar findings remaining in other helpers, parse errors, file exclusions, and scanner version. A changed finding ID/fingerprint after refactoring does not mean risk vanished: lines may merely have shifted, files renamed, or source/sink syntax changed.

**Semgrep no longer matching** is a single data point; confirm by reading post-fix code and verifying the rule still parses the structure. If the rule only matched old syntax and lacks modeling for a new wrapper, the detector can miss dangerous paths.

### 4.3. CodeQL: Verify Database/Extraction and Data Flow

CodeQL requires databases built from the exact source and language-appropriate build mode. For Java, re-running queries on a stale database creates the illusion of a clean scan while actually analyzing **pre-fix code**. Record **database creation/build logs, source commit, and extracted modules**.

Example once the database is built **strictly on C_fix**:

```bash
# Example; database path and query suite prepared separately.
codeql database analyze ./codeql-db-fix \
  ./queries/security-suite.qls \
  --format=sarif-latest \
  --output=codeql-after.raw.sarif
```

Never assume suites, databases, or dependencies are already present. If extraction covered only partial modules, report **ANALYSIS_INCOMPLETE** rather than calling `0 results` a pass.

### 4.4. Trace Exactly How Source-to-Sink Was Severed

Before the fix, CodeQL showed:

```text
request.filter.keyword
  → ReportController.preview
  → ReportService.search
  → string concatenation into SQL statement
  → JDBC execution
```

After the fix, verify:

- query text **no longer receives structure from keyword** on that path;
- database driver receives keyword strictly as a **bind value**;
- other callers sharing the helper no longer invoke an old variant;
- injection was not shifted elsewhere via string formatting/templates;
- dynamic sort/table queries still apply dedicated allowlists.

If SAST keeps alerting, **never suppress just to turn releases green**. Investigate why: either the rule does not recognize a new barrier (possible false positive), or an unfixed path remains (confirmed/needs review). If scans stay silent while code review spots concatenated SQL, prioritize **code evidence** and improve rules.

### 4.5. Checking Coverage Instead of Just Counting Alerts

| Indicator | Accurate interpretation |
| --- | --- |
| Semgrep 0 findings on scanned files with right rules | No rule matches in that scope; still needs code review |
| Semgrep 0 findings due to module exclusion | **Not analyzed**, not fixed |
| CodeQL 0 results while database extraction failed | **Analysis incomplete** |
| CodeQL still flags raw query in another helper | Triage/fix the remaining path |
| CodeQL flags bound query because wrapper is unmodeled | Possible **specific false positive**; needs API/driver evidence |
| Before/after used different rulepacks | Record rule drift; never infer fix from alert deltas |

## 5. Proving DAST Ran Against the Exact Fixed Artifact

### 5.1. Distinguish Source Commit from Deployed Build

For DAST, what matters is **which artifact the server is actually running**. A merged commit does not prove staging/clusters deployed that version; rolling deployments or multiple replicas can also route requests to mixed revisions.

Linkage chain to verify:

```mermaid
flowchart LR
    C[Fix commit C_fix] --> B[CI build ID + immutable digest D_fix]
    B --> R[Artifact registry]
    R --> DEP[Staging deployment/replica IDs]
    DEP --> GW[Approved gateway/ingress]
    GW --> H[DAST target hostname]
    H --> Z[ZAP requests + request/trace IDs]
```

Without evidence linking commit→digest→deployment→requests, **never claim "DAST verified C_fix."** Some systems expose safe release metadata or internal version checks; avoid publicly exposing sensitive internals just to reveal build IDs.

### 5.2. Post-Fix ZAP Preflight

| Check | Example | Why |
| --- | --- | --- |
| Host and environment | `orders.staging.example.test` on allowlist | Avoid scanning production/unauthorized hosts |
| Build/artifact | Running image digest matches D_fix | Ensure patched code is executing |
| Health | Readiness and dependencies healthy | 500s/timeouts do not corrupt tests |
| User/role/tenant | Test Alice in tenant A | Hits right permission branch |
| Authentication | `GET /api/me` returns right subject/role | Avoid silent 200 login redirects |
| Fixtures | REPORT-A ACTIVE, synthetic data | Avoid 404/409 prior to SQL sink |
| Request contract | Right method/Content-Type/JSON schema | Avoid 400/415/422 before service |
| Scope/active profile | Approved routes, rates, concurrency, limits | Prevent unintended impact |
| Baseline | Positive control returns expected schema and synthetic data | Proves feature remains functional |
| Postflight | Health, integrity, cleanup | Detects side effects/corrupted fixtures |

If an essential precondition fails, **do not proceed with active scans on that endpoint**. ZAP exiting 0 with `0 alerts` without a valid session proves only that the tool ran under current config, not that injection was tested.

### 5.3. ZAP History and Scan State

When inspecting History, distinguish:

- requests **sent** with expected method/URL/headers;
- requests **reaching the target route** vs. rewritten/login/fallback pages;
- requests **authenticated** with planned roles/tenants;
- requests **reaching the branch under test** verified via responses/assertions/traces;
- whether **passive, active, or control checks** actually executed.

A path appearing in ZAP's Sites tree does not prove every parameter was tested. Driving browsers/API runners through ZAP proxy populates real traffic history, yet history alone does not confirm the scanner verified the sink flaw.

### 5.4. Retesting Does Not Mean Escalating Exploitation

The goal is proving **the control is fixed** in an authorized environment without unintended side effects. You never need to "break" an app to production-level exploitation to close a finding. Use:

- integration tests with repository/driver assertions;
- browser DOM assertions for XSS;
- tenant A/B fixtures for authorization;
- missing/invalid CSRF requests with state integrity checks;
- scoped, rate-limited ZAP checks;
- authorized telemetry/traces confirming execution paths.

Once a critical flaw is confirmed in staging, **stop scanning and fix using code evidence** rather than increasing load or expanding payloads.

## 6. End-to-End Case: Fixing SQL Injection in Spring JDBC

### 6.1. Pre-Fix Flaw Model

A demo app exposes `POST /api/reports/preview`. User Alice may preview REPORT-A in tenant A. Valid JSON request:

```http
POST /api/reports/preview HTTP/1.1
Host: reports.staging.example.test
Content-Type: application/json
Cookie: SESSION=<lab-session-handled-securely>
X-CSRF-TOKEN: <lab-token-if-required>

{
  "reportId": "REPORT-A",
  "filter": {
    "keyword": "hàng mẫu",
    "startDate": "2026-01-01",
    "endDate": "2026-12-31"
  }
}
```

Assuming authentication, authorization, schema, owner, and workflow checks pass, the service runs:

```java
// Pre-fix risky code (for recognition learning only).
public List<Map<String, Object>> preview(long tenantId, String keyword) {
    String sql = "SELECT id, name FROM catalog WHERE tenant_id = "
        + tenantId + " AND name LIKE '%" + keyword + "%'";
    return jdbcTemplate.queryForList(sql);
}
```

The issue is `keyword` (untrusted input) concatenated into **SQL text**. If ZAP tests a nonexistent `REPORT-UNKNOWN`, the request gets 404 before reaching the service; `0 alerts` then proves nothing about SQL safety.

### 6.2. Proper Sink-Level Fix

```java
public List<Map<String, Object>> preview(long tenantId, String keyword) {
    String sql = "SELECT id, name FROM catalog "
        + "WHERE tenant_id = ? AND name LIKE ?";
    return jdbcTemplate.queryForList(
        sql, tenantId, "%" + keyword + "%");
}
```

Here `tenantId` and `keyword` are **bound values**, never concatenated into SQL structure; any dynamic **column or sort names** need separate allowlists. `%`/`_` still retain `LIKE` wildcard semantics, which may require escaping for literal searches—a distinct issue from SQL injection.

### 6.3. Oracles to Combine

| Oracle | Evidence | Limitations |
| --- | --- | --- |
| **Code review** | No input concatenated into SQL text; uses JDBC bind API | Must inspect other wrappers/callers |
| **SAST** | Related source→sink rules/paths stop matching; zero extraction errors | Does not prove runtime |
| **Unit/integration** | With valid keywords, queries use placeholders/bindings; accurate data | Tests may bypass gateways |
| **DAST baseline** | Alice REPORT-A returns preview JSON, not login/404 | Does not prove injection safety alone |
| **DAST scoped checks** | Test values stay within valid domain without altering control semantics in approved checks | Limited to executed checks/rules/payloads/flows |
| **Regressions** | Filters, sorting, pagination, tenant isolation, and previews still work | Does not replace full QA |

**One cell saying "SAST 0, DAST 0" cannot replace six rows of evidence.** Reviewers should note both what was tested and what remains untested.

### 6.4. Positive and Negative Tests Separating Validation from Sinks

Three requests:

```text
P1: Alice + REPORT-A + normal keyword
    → 200 JSON preview with right schema and synthetic data

N1: Alice + REPORT-UNKNOWN + normal keyword
    → 404 or business error per contract before query
    → proves resource check branch, DOES NOT test SQL sink

S1: Alice + REPORT-A + special valid keyword within lab scope
    → verifies SQL uses binding and preview works cleanly
    → evidence includes code/driver assertions + safe response
```

If P1 fails, **S1 lacks a valid baseline**. When testing S1, dangerous exploit strings are unnecessary; use special schema-valid sentinel/literal values and test-doubles confirming DB calls use placeholders. Run active ZAP checks strictly per approved plans and limits.

### 6.5. Do Not Fix Symptoms While Leaving Root Causes

Insufficient actions:

- blacklisting certain characters in `keyword` instead of binding;
- fixing one code path while export routes or background jobs still call the old helper;
- adding SAST file/line ignores instead of fixing the sink;
- making DAST return 403 by disabling a valid endpoint required by the product;
- swapping HTTP 500 for 400 while keeping raw concatenation in another branch;
- moving identical unsafe logic from Java controllers into dynamic SQL stored procedures.

Retests must **follow the initial threat hypothesis** and shared-cause paths, not merely turn scanner dashboards green.

## 7. Regression Testing by Vulnerability Type: Oracles Must Match Fixes

Not every finding can be verified with the same payload or HTTP status. Confirm **the processing path enforces the right control at the sink/permission boundary** and **legitimate functionality stays intact**.

### 7.1. Vulnerability Class and Verification Matrix

| Finding class | Typical fix | SAST/code evidence | DAST/integration oracle |
| --- | --- | --- | --- |
| **SQL injection** | Bound query parameters; identifier allowlists | Source no longer concatenated into SQL text; right driver API | Request reaches real fixture query; input stays value; feature works |
| **Stored/Reflected XSS** | Context output encoding, DOM text APIs, HTML sanitizer if required | Taint path does not reach unhandled HTML/JS execution sink | Browser renders synthetic data as text/allowed markup without executing untrusted code |
| **BOLA/IDOR** | Server-side owner/tenant/object policy checks | Controller/service/repository enforce rights from trusted identity | Alice reads A; Bob/tenant B cannot read or alter A |
| **CSRF** | CSRF token validation, origin checks, cookie policy | Filter chain and state-changing routes enforce barrier | Same session: valid-token POST succeeds; missing/bad token denied, state unchanged |
| **Open redirect** | Route mapping or exact origin allowlist | Parameter cannot steer Location off-policy | Positive returns internal/allowlisted `Location`; off-policy targets unused |
| **Host header trust** | Trusted proxy headers, canonical public origin | Untrusted client host never dictates URL authority | Strange host/forwarded headers cannot forge links; gateway authoritative |
| **Path traversal** | Server-controlled resource mapping, canonical path + root containment | File paths never concatenated from arbitrary input | Reads only sandbox test files; zero out-of-bounds access |
| **Command injection** | Process APIs with argv (no shell); allowlists if needed | Input never concatenated into shell commands | Test double/spy confirms arguments; no dangerous system calls |
| **Mass assignment** | Allowlisted field DTOs; server-managed roles/owners/states | Mapping accepts allowed fields only | Unauthorized fields submitted leave sensitive state unchanged |
| **Sensitive data exposure** | DTO/output filtering; proper cache policies | Serializer/response models omit forbidden fields | Schemas and responses return only role-authorized data |

**DAST note:** not every defense is directly visible in HTTP responses. For SQL parameterization or process argv, code/driver/test-double assertions provide clearer evidence than seeing HTTP 200. DAST confirms runtime flows and observable behaviors; both techniques complement each other.

### 7.2. XSS: Inspect the Output Context Too

Suppose the frontend previously inserted product names from an API into the DOM via `innerHTML` without HTML policy. The fix uses:

```javascript
// Product data rendered strictly as text.
const productName = await fetchProductNameFromTestApi();
document.querySelector('#product-name').textContent = productName;
```

Reviewers must verify `textContent` is used across **all relevant views**, not just one component. An "HTML export," email template, or legacy client may still hit another sink.

In browser tests, use **harmless test strings** containing HTML-significant characters like angle brackets or quotes, asserting content renders **as text** with zero extra DOM nodes/handlers. Never run destructive scripts or exfiltrate data out of the lab to prove encoding context.

**Watch out:** data returned unescaped inside JSON is not XSS itself. Inspect **where the browser puts that data into HTML/DOM**. Conversely, reading frontend code without running a browser can miss template or hydration behavior.

### 7.3. BOLA: Test Two Users/Tenants on Existing Resources

Suppose `GET /api/orders/{id}` previously checked only sessions without checking caller resource rights. After fixing, the service enforces object-level authorization.

Lab matrix:

| Test | Identity | Resource | Expected |
| --- | --- | --- | --- |
| Positive A | Alice, tenant A | Alice's ORDER-A | Success, right schema |
| Negative same-tenant | Bob, tenant A | Alice's ORDER-A | Zero A data leaked |
| Negative cross-tenant | Chloe, tenant B | Alice's ORDER-A | Zero A data leaked |
| Positive B | Bob, tenant A | Bob's ORDER-B | Success |
| Unknown ID | Alice | ORDER-UNKNOWN | 404 or contract error; **never substitutes for negative permission test** |

Never compare a pre-fix request against a real resource with a post-fix request against a nonexistent resource: that **alters test conditions** and proves nothing. Separate cookie jars/sessions for Alice, Bob, and Chloe and test against **the same test ID**. Servers may return 403 or 404 per policy; what matters is **zero unauthorized data or side effects**.

### 7.4. CSRF: Verify Token Enforcement Without Confusing It with AuthN

When fixing missing CSRF on a cookie-session endpoint, keep a valid session active across both tests:

```text
P1: Alice authenticated + valid CSRF token + valid form
    → test record update succeeds

N1: Same Alice session + missing CSRF token + same valid form
    → rejected before state change

N2: Same Alice session + invalid CSRF token + same valid form
    → rejected, state unchanged

N3: Guest without session
    → rejected, yet INSUFFICIENT to prove CSRF fixed
```

If N1 gets 403 due to missing permissions or expired session, the test failed to verify CSRF. Require a passing positive control and evidence of the fix's security filter/handler. Browser `SameSite` settings are an extra layer, not a replacement for server token checks.

### 7.5. Configuration and Dependencies: Fixes May Live Outside Controllers

Findings from TLS policies, CORS, CSP, HSTS, reverse proxies, container base images, or package dependencies are not always fixed in Java code. Ensure:

- exact **deployment configs/manifests/ingress revisions** applied;
- runtime edge behavior (headers, protocols, routes, package versions) matches scope;
- running services/replicas actually picked up **the new configuration**;
- compatibility and rollback plans exist.

In-repo SAST checks source/configs yet cannot know whether infrastructure reloaded. Ingress DAST sees behavior **on one entry path**, not internal listeners; document scope limits in reports.

## 8. Automated Tests Verifying a Spring Patch

### 8.1. Service and Repository Unit/Integration Tests

For SQL injection, write integration tests verifying **query semantics** and data mappings. Testing only that normal keywords return 200 is insufficient; add checks confirming the code invokes proper binding APIs.

JUnit-style pseudocode example:

```java
@Test
void reportPreviewUsesBoundQueryParameters() {
    // Mocked illustration, not pre-existing repo code.
    // Arrange: tenant A, valid test keyword, database fixture.

    reportService.preview(TENANT_A, "hàng mẫu");

    // Verify: fixed query text contains placeholders,
    // input passes via driver bind-value API;
    // service never concatenates keyword into SQL statement.
    verify(jdbcTemplate).queryForList(
        eq("SELECT id, name FROM catalog " +
           "WHERE tenant_id = ? AND name LIKE ?"),
        eq(TENANT_A),
        eq("%hàng mẫu%"));
}
```

**Limitations:** this illustrates test-double usage; exact `JdbcTemplate.queryForList` overloads, Mockito wiring, DI, and return types depend on the project. Spying rigidly on exact SQL strings can also make tests brittle during harmless refactors; in real codebases, prefer testing **binding mechanics at wrappers/drivers** alongside contract business behavior.

### 8.2. Playwright APIRequestContext as a Post-Deploy Smoke Test

Assume staging sets Playwright's `baseURL`, Alice holds valid auth state/tokens from an **authorized test fixture**, and REPORT-A exists. Example:

```typescript
import { test, expect } from '@playwright/test';

test('fixed build still serves valid report preview', async ({ request }) => {
  // request context must be pre-configured with valid test session from setup.
  const res = await request.post('/api/reports/preview', {
    maxRedirects: 0,
    data: {
      reportId: 'REPORT-A',
      filter: {
        keyword: 'hàng mẫu',
        startDate: '2026-01-01',
        endDate: '2026-12-31'
      }
    }
  });

  expect(res.status()).toBe(200);
  expect(res.headers()['content-type']).toContain('application/json');
  const payload = await res.json();
  expect(payload.reportId).toBe('REPORT-A');
  expect(Array.isArray(payload.items)).toBe(true);
});
```

This verifies **valid baseline availability**, not full SQL injection immunity. Pair it with bind-parameter checks and scoped ZAP/oracle tests.

### 8.3. Identity Canaries and Deployment Canaries

Two canary types serve distinct roles:

```text
Deployment canary:
  expected_image_digest == actual_deployed_image_digest
  expected_config_revision == actual_config_revision

Authentication canary:
  /api/me subject == customer-a-test
  /api/me role/tenant == expected role/tenant
  expected media type == application/json
```

`GET /api/me` returning 200 login HTML is not a successful auth canary. Pipeline build metadata alone also does not guarantee **all replicas** run the new image; verify deployment rollout/consistency, request traces, or mesh telemetry where applicable.

### 8.4. Negative Controls Do Not Need Dangerous Payloads

Retests can prove boundaries using **synthetic values, mismatched roles, special schema-valid inputs, or test doubles**. For security checks unsafe to run on staging, use isolated integration fixtures or owner-approved contract tests. The goal is **verifying controls**, not maximizing impact.

### 8.5. Using ZAP in Automated Suites

A practical flow:

```text
Start local/controlled ZAP proxy
  → API/browser tests drive valid journeys through proxy
  → assert baseline and authenticated context
  → ZAP passive analysis of captured traffic
  → optional approved active checks, scope/rate bounded
  → export reports + coverage + execution status
  → verify fixture integrity and cleanup
```

Never auto-run **active scans on every endpoint** merely because the proxy captured requests. Routes creating orders, resetting passwords, uploading files, or calling partners have side effects; profiles require exclusions and sandboxes. Scan accounts can expire or break token refresh; run auth canaries throughout execution.

## 9. Reading SAST and DAST Results When They Disagree

Retests commonly fall into four result scenarios; avoid reducing them to "which tool is right?"

### 9.1. Decision Matrix

| Post-fix SAST | Post-fix DAST | Possible explanation | Action |
| --- | --- | --- | --- |
| Dangerous code path gone; valid coverage | Zero alerts; requests reached branch and controls passed | **Supports fixed verdict** in scope | Review tests/regressions; mark VERIFIED_FIXED if policy met |
| Still flags suspicious source→sink | Zero alerts | DAST lacks coverage or SAST finding is false positive | Inspect code/driver/barrier, fixtures, requests; do not auto-close |
| Silent | DAST observes policy-violating behavior | SAST rule lacks model/other path, runtime config, or new finding | Investigate, retain DAST evidence, open/keep finding |
| Silent | DAST fails to reach route (401/404/429) | **Cannot evaluate runtime** | Record COVERAGE_INCOMPLETE and fix setup |
| Scanner failed/extraction error | Valid DAST with zero alerts | Partial evidence only | Re-run SAST or document N/A technique with rationale |
| Valid SAST silent | ZAP hits 5xx/scan interrupted | Operational error or unclassified abnormal responses | Stop if impacting; record partial and investigate |

### 9.2. SAST Still Alerts After Fixing Code

Do not jump to assuming the fix or rule is wrong. Possible reasons:

1. The real flaw persists in another call site, helper, or code path.
2. Rules fail to model a new **sanitizer/parameter-binding wrapper**.
3. The scanner analyzed an **old commit**, stale CodeQL database, or generated files.
4. Fingerprints shifted/collided after moving files/lines.
5. Rulepacks updated, raising a **new hypothesis** distinct from the original finding.

Document **old source/sink, fix diff, new source/sink, barrier, rule version, and reviewer evidence**. If a false positive is proven, log rationale and apply a narrow suppression rather than disabling an entire rule or module just to delete one alert.

### 9.3. ZAP Still Alerts After Fixing

Possibilities:

- **Fix not deployed:** gateway/replicas still run the old image.
- **Fix applied to one route only:** legacy endpoints/versions remain exposed.
- **Misinterpreted DAST evidence:** response reflects data in a safe context, or scanner misread backend errors.
- **Incomplete fix:** new validation blocks certain values while another path reaches the sink.
- **Caching/async state:** stale responses or tasks do not reflect current code.
- **Rule change:** new alert reflects a different hypothesis from the original.

Do not look solely at ZAP alert counts; inspect **redacted** requests/responses, rule/plugin IDs, confidence, paths, request IDs, builds, and timestamps. Never crank up scan intensity just to "prove" dangerous alerts.

### 9.4. Both Stay Silent While the Fix Remains Unverified

Both tools can stay silent by **missing the same precondition**:

- Semgrep excludes a module, CodeQL fails to extract that module;
- ZAP is unauthenticated and captures zero endpoint traffic;
- both inspect the wrong revision/build;
- SAST rules catch only one syntax form while DAST lacks fixtures to hit the branch;
- active scans were skipped by policy yet reports look complete.

Maintain **preflight validity**, source evidence, positive business controls, and explicit limitations. "Convergence" is credible only when each technique has **valid and appropriately independent scope**.

### 9.5. False Positives, False Negatives, and Incomplete Analysis

| Term | Operational definition | Example |
| --- | --- | --- |
| **False positive** | Tool proposes a hypothesis disproven by verification evidence in stated scope | CodeQL flags injection while driver binds parameters properly at that sink |
| **False negative** | Confirmed weakness goes unreported by a tool expected to find it under in-scope conditions | SAST rule misses a confirmed raw SQL concatenation path |
| **Analysis incomplete** | Tool failed to finish expected analysis/scan | CodeQL extraction failed; ZAP timed out mid-run |
| **Not tested** | Target/path/role never underwent valid testing | No admin user/fixture to traverse the route |
| **Not reachable under test** | Test request never reached handler/sink under test conditions | Nonexistent ID triggered 404 |
| **No matching findings** | Zero alerts matched executed checks | Not synonymous with zero vulnerabilities |
| **Verified fixed** | Remediation and verification tests passed per policy | Code evidence, artifacts, and runtime assertions present |

A false negative in **one specific detector** does not mean all tools are broken; nor should you claim "false negative" without knowing a real flaw exists. In retests, missing coverage is best labeled **coverage gap** to avoid overclaiming.

## 10. Re-Running Must Not Drop Regression Signals

### 10.1. Security Regressions and Functional Regressions Are Dual Objectives

Tightening authorization can lock out valid users; fixing CSRF can break SPAs; strict output encoding can corrupt intended rich text; upgrading dependencies can break APIs. Therefore verify **both directions**:

```text
Security negative tests:
  forbidden behavior remains forbidden
  vulnerable source-to-sink path no longer exists

Functional positive tests:
  authorized behavior still works
  expected output/schema/state remains correct
```

If a patch "fixes" SQL injection by returning 403 on all previews, security tests may see zero injection while **the feature is broken**. Release reviewers should flag that as a regression or invalid baseline, never marking Verified Fixed simply by blocking the endpoint.

### 10.2. Checking Code-Sharing Paths

A `buildReportQuery(...)` helper may serve:

- UI previews;
- CSV/Excel exports;
- still-supported v1 APIs;
- scheduled report jobs;
- admin pages under different roles;
- tenants under distinct feature flags.

When patching shared helpers, pick regression tests **by call sites and input semantics**, not only the route that raised the finding. DAST covers HTTP paths; background jobs need dedicated integration tests. Document **which paths lie outside DAST and how they were verified**.

### 10.3. Environments, Sessions, and Data Must Not Drift Before/After

Confidence drops when:

- pre-fix used authorized Alice, post-fix ran as guest;
- pre-fix had REPORT-A ACTIVE, post-fix reset data away;
- pre-fix hit real host APIs, post-fix hit a mock gateway;
- pre-fix used query pack A, post-fix switched to a smaller ruleset;
- pre-fix ran real DB X, post-fix swapped in an in-memory stub failing to model sinks;
- post-fix left an old replica still serving traffic.

Some test-environment changes are required for safety/fidelity; **identical setups are not mandatory**. Yet differences must be documented and shown **not to invalidate hypothesis testing**.

### 10.4. Must Full Active DAST Run After Every Patch?

Not necessarily. Use a layered strategy:

1. **Every PR:** SAST, unit/integration security regressions, lint/build.
2. **Patch staging:** authenticated smoke + targeted DAST with fixtures and safety policy.
3. **Pre-release:** broader passive/active scans per approved scope, resources, and risk.
4. **Post-rollout:** verify artifacts/configs, monitor safety signals, run policy-approved smoke checks (no production exploitation).

Base scan depth on **criticality, code change impact, and side-effect risk**, not "scan as much as possible." If policy requires DAST and it hasn't run yet, mark **PENDING_RETEST**, never complete.

## 11. Collecting Retest Evidence So Reviewers Can Independently Verify

### 11.1. Every Finding Needs an Evidence Chain

```text
Finding ID: F-SQL-042
Before run IDs: semgrep-old / codeql-old / zap-old
Root cause: raw SQL concatenation in ReportService
Fix commit: C_fix
Build/image digest: D_fix
Deployment: staging deployment ID, verified D_fix
After SAST runs: semgrep-fix / codeql-fix
After DAST run: zap-fix
Contract: POST /api/reports/preview, Alice, REPORT-A ACTIVE
Controls: P1 valid preview, S1 sink check, regression others
Results: source-to-sink barrier checked; functional behavior verified
Gaps: role/admin/export or environment not tested, if any
Reviewer decision + date + owner + reason
```

Never populate real production records with dummy placeholders. Production report IDs/digests must derive from actual runs/artifacts with accessible references.

### 11.2. Keep Raw and Derived Evidence Separate

Artifacts to manage:

| Category | Examples | Rules |
| --- | --- | --- |
| Raw SAST | Semgrep JSON, CodeQL SARIF | Preserve original tool output per policy; protect internal code |
| Raw DAST | ZAP JSON/HTML, History/sessions if allowed | May contain cookies/tokens; restricted access |
| Execution | CI logs, tool versions, build/extraction, health | Record statuses and incomplete reasons |
| Deployment | Commit, image digest, config hash, rollout state | Bind runtime to fixed build |
| Controls | Positive/negative test results, fixture IDs, oracle assertions | Store no credentials/real user records |
| Derived | Normalized findings, coverage, redacted request IDs | Link back to raw and transformer version |
| Decision | Reviewer, fixed status, confidence, residual risk | Append history; never delete original findings |

If hashing reports with SHA-256, remember hashes prove **bytes match the recorded digest**, not who authored the report. For provenance integrity, use signed manifests/trusted evidence stores per policy, preventing untrusted runners from rewriting both reports and manifests.

### 11.3. Avoiding Data Disclosure When Retaining Original Requests

ZAP History/HAR files may capture `Cookie`, `Authorization`, CSRF tokens, password reset links, test emails, and request bodies. Use strictly **synthetic fixtures**, limit capture, store raw artifacts behind ACLs with encryption and retention limits, and produce **redacted copies** for tickets. Developers rarely need full raw ZAP sessions to review a retest.

If secrets accidentally enter broadly accessible artifacts, follow **isolation, revoke/rotate, investigation, and cleanup**—never edit a summary report and forget exposed raw files.

### 11.4. Scoped Conclusion Template

Complete example:

> "On build `D_fix` in staging, CodeQL and Semgrep ran with recorded rulesets/DBs, and the keyword-concatenation path into SQL text for finding `F-SQL-042` is confirmed removed by code review and DB binding tests. Using Alice's session and REPORT-A ACTIVE, valid baseline requests reached the report service; scoped ZAP retest completed with zero matching alerts across executed checks. Export and admin flows were assessed separately as documented in the coverage table. Finding transitioned to VERIFIED_FIXED for **this exact build and stated scope**."

Insufficient example:

> "Fixed. SAST/DAST 0 alerts, 100% secure."

Audit reports prioritize **verifiability and boundaries**, not absolute security claims.

## 12. Retest Coverage Matrix: By Finding and Functional Path

### 12.1. Unit of Coverage

Target units must **align with the hypothesis**, e.g.:

```text
Retest target =
  (finding ID + fix build + entry point + role/tenant +
   input field + workflow state + security boundary/sink)
```

One code path may be invoked across multiple endpoints and roles; a DAST GET request to the homepage adds zero coverage for an SQL sink in report preview.

### 12.2. Illustrative Tracking Table

| Target | Build | Valid baseline? | SAST/code oracle | DAST/runtime oracle | Status |
| --- | --- | --- | --- | --- | --- |
| Report preview, Alice/REPORT-A/keyword | D_fix | Yes | Bound SQL | Valid JSON and approved checks | Verified in scope |
| Report preview, Bob/REPORT-A | D_fix | No (403 per permissions) | AuthZ code checked | Tests permissions only, never hits SQL | Security denial; SQL untested in this case |
| Report export, Alice/REPORT-A | D_fix | Yes | Uses patched helper | Integration export test; no active ZAP | Verified via other tests, DAST N/A per plan |
| Report admin, support role | D_fix | Missing fixture/session | Incomplete | Untested | Coverage gap |
| Async report job | D_fix | HTTP baseline N/A | Helper binds SQL | Job integration test | Non-HTTP path covered |
| API v1 preview | D_fix | Retired/supported policy unchecked | Legacy route exists | No v1 requests | Needs review |

Never measure coverage merely by **HTTP request counts**. You can send 1,000 unauthorized requests that never touch the sink, leaving injection hypothesis coverage at 0% on that path.

### 12.3. Distinguish "N/A" from "Not Tested"

**N/A** requires justification: e.g., background jobs have no HTTP endpoint, so **ZAP HTTP DAST is unsuitable**, while integration tests cover the sink. **NOT_TESTED** means an in-plan technique or target was skipped. **OUT_OF_SCOPE** means testing is unauthorized by contract and must not be expanded unilaterally. These three labels prevent dashboards from faking "100% tested."

### 12.4. Scanning Multiple Environments Does Not Automatically Increase Fidelity

If staging lacks SSO, runs different feature flags from production, or mocks DBs in ways altering query handlers, record **environment parity gaps**. Clean sandbox scans matter, yet claiming production release readiness requires artifact/config mapping and assessing risk from any parity differences. Never scan production unapproved just to fill gaps.

## 13. Designing CI/CD to Re-Run SAST and DAST

### 13.1. Split Into Two Pipelines to Cut Latency and Risk

Sensible architecture:

**Source pipeline (PR/merge):**

- pin source commit and scanner/ruleset versions;
- run unit/integration security regressions;
- run Semgrep and CodeQL with valid extraction;
- review source-to-sink paths and remaining findings;
- build artifacts with unambiguous identities/digests.

**Post-staging-deployment pipeline:**

- deploy exact artifact digest from the source pipeline;
- verify deployment images/configs across replicas per policy;
- seed synthetic accounts/fixtures and run health/auth canaries;
- drive API/browser positive controls through the right gateway;
- run passive ZAP and **authorized** targeted active checks;
- assess auth state, coverage, health, and post-scan side effects;
- correlate runtime results back to fix commit and SAST run.

Never run active ZAP triggered by untrusted PR code against PR-supplied URLs. Enforce **target allowlists, egress restrictions, and privilege-separated runners**. Likewise, never grant production secrets to arbitrary PR builds for login tests.

### 13.2. Pipeline Diagram

```mermaid
flowchart TD
    PR[Fix PR / commit] --> SRC[Pin source revision / scan config]
    SRC --> UNIT[Build + security unit/integration tests]
    SRC --> SAST[Semgrep + CodeQL extraction/analysis]
    UNIT --> IMG[Build image + immutable digest]
    IMG --> DEP[Deploy authorized staging]
    DEP --> PREF[Verify digest, health, auth, fixtures]
    PREF --> DEC{Preflight valid?}
    DEC -->|No| INC[INCOMPLETE / NO-GO, skip active scan]
    DEC -->|Yes| TEST[Valid journeys + ZAP scoped checks]
    TEST --> POST[Verify health, fixtures, cleanup]
    SAST --> MERGE[Link findings, review and compare before/after]
    POST --> MERGE
    INC --> MERGE
    MERGE --> EVD[Evidence manifest + normalized coverage]
    EVD --> GATE{Security + completeness gate}
    GATE -->|PASS| REL[Approve policy-defined release]
    GATE -->|FAIL / INCOMPLETE| FIX[Owner triage / fix / rerun]
```

The `PASS` node does not mean every finding had two tools firing before and after. It signifies **verification policy conditions were satisfied**, with evidence and documented exceptions.

### 13.3. CI Configuration Pseudocode

This is a **design blueprint**, not runnable YAML. Scripts named `./ci/...` are illustrative and **do not represent existing files**:

```yaml
# Pseudocode: implement details per your actual CI and scanner versions.
steps:
  - name: Resolve fix commit and pin tools/rules
    run: ./ci/capture-revision-and-scanner-versions.sh
  - name: Build and run security unit/integration tests
    run: ./ci/build-and-test-fixed-code.sh
  - name: Scan exactly the fixed revision with Semgrep
    run: ./ci/semgrep-retest.sh
  - name: Extract and analyze fixed Java build with CodeQL
    run: ./ci/codeql-retest.sh
  - name: Create deployable immutable artifact
    run: ./ci/build-image-and-capture-digest.sh
  - name: Deploy fixed artifact to approved staging
    run: ./ci/deploy-fixed-build.sh
  - name: Verify deployed digest and configuration
    run: ./ci/verify-staging-revision.sh
  - name: Seed test users and safe business fixtures
    run: ./ci/seed-retest-fixtures.sh
  - name: Verify health, session, route and baseline
    run: ./ci/dast-retest-preflight.sh
  - name: Execute scoped browser/API journeys through ZAP
    run: ./ci/capture-retest-journeys.sh
  - name: Run approved, bounded ZAP security checks
    run: ./ci/zap-targeted-retest.sh
  - name: Verify postflight health and side effects
    run: ./ci/retest-postflight.sh
  - name: Publish protected raw, sanitized evidence and manifest
    run: ./ci/publish-retest-evidence.sh
  - name: Evaluate policy gates and reviewer decisions
    run: ./ci/evaluate-security-retest-gate.sh
  - name: Cleanup accounts, tokens and fixtures even on failure
    run: ./ci/cleanup-retest-lab.sh
```

In real workflows, **cleanup, error log collection, and partial-artifact preservation** require CI `always()/finally/post` blocks. Skipping manifest publication on step failure breaks "complete audit evidence." Conversely, never let cleanup fail silently leaving live test data or sessions behind.

### 13.4. Multi-Dimensional Quality Gates

| Gate | PASS when | FAIL/INCOMPLETE when |
| --- | --- | --- |
| **Artifact identity** | C_fix ↔ digest D_fix ↔ staging service verified | Wrong artifact or mixed replicas against policy |
| **SAST execution** | Semgrep/CodeQL ran on C_fix with right rules and full extraction | Config/extraction error; modules/rules dropped from plan |
| **Source-level remediation** | Root cause/source→sink fixed properly | Only changed error messages or suppressed alerts |
| **DAST setup** | Valid host, auth, role, fixtures, method, and schema | 401/login/404/422 before target branch |
| **Targeted checks** | Approved checks executed with flaw-matched oracles | ZAP 0 alerts while tests never reached sink |
| **Functional regression** | Legitimate use cases still work | Broken features or off-contract responses |
| **Security regression** | Zero policy-violating side effects or access | Sensitive data leaks or policy bypasses |
| **Health/safety** | Rate, data integrity, and cleanup pass | Overload, out-of-scope calls, lost fixtures |
| **Evidence integrity** | Run metadata, raw/derived artifacts, and valid refs/manifests | Missing, stale, hash-mismatched, or contextless output |
| **Triage/approval** | Reviewer/owner signed off; residual risk handled per policy | Critical finding unverified or unapproved exception |

### 13.5. Avoiding Two Fake "Fail-Open" Patterns

**First:** appending `|| true` to scanner commands to force exit code 0 and treat green CI as proof. Without dedicated status inspection, this masks tool crashes or findings.

**Second:** synthesizing empty reports when scanners fail so downstream steps parse cleanly. An `[]` or `{"results": []}` file **never represents a real analysis** if the engine did not validly produce it.

Better practice: emit explicit statuses like `SCAN_COMPLETED`, `FINDINGS_PRESENT`, `ANALYSIS_INCOMPLETE`, and `EVIDENCE_MISSING`, evaluating them in gates to avoid misinterpretation. Confirmed findings can fail releases even when scanner processes exited normally.

### 13.6. Never Collapse Everything into "Critical Alert Count"

A pipeline showing zero critical alerts while missing 40% of protected targets **must not PASS** solely on alert count 0. Gating must weigh **coverage and preflight health** relative to the finding's target. If policy approves skipping an untestable path, record **owner, rationale, and compensating checks**.

## 14. Post-Deployment Retesting, Canary Releases, and Rollbacks

### 14.1. Passing Staging Does Not Prove Production Is Fixed

After passing staging retests, production deployments may differ in config, multi-region/replicas, caching, feature flags, or untested proxy behaviors. Release workflows should:

1. Verify the intended **artifact digest** promoted without unverified rebuilds.
2. Record **config changes** tied to the fix and environment.
3. Verify all replicas/regions upgraded per policy.
4. Monitor health, auth errors, business errors, and authorized security indicators.
5. Run **harmless smoke checks** on the live deployment within approved rights/scope.
6. Maintain rollback plans and know whether rolling back **reintroduces the old flaw**.

Never run active injection tests on production simply because staging passed. If production validation is needed, use low-impact checks with dedicated scope approval and safety plans.

### 14.2. Rollbacks Can Restore the Vulnerability

Suppose image D_fix eliminated SQL concatenation, yet an operational regression forces rolling back to D_old. The finding **cannot stay "Fixed in production"** based on D_fix's staging retest. You must:

- identify which images/regions actually serve traffic;
- update finding status/impact per environment;
- record rollback timestamp and risk owner;
- activate compensating controls or alternate patched releases;
- retest after deploying the subsequent hotfix.

If the fix was a temporary proxy rule, rolling back proxy configs likewise drops protection even without source changes. **Version both code and configuration** in tracking records.

### 14.3. Canary Rollouts and Mixed Versions

In rolling/canary deployments, some traffic hits D_old and some hits D_fix. One succeeding ZAP request does not prove the entire fleet updated. Depending on architecture, use **deployment controller states, replica digest inventories, or trace IDs** to verify rollout distribution.

You do not need millions of requests to estimate rollout percentages statistically when deployment platforms provide trustworthy metadata; prefer **platform deployment metadata** paired with valid smoke tests.

### 14.4. Checking Patch Availability Impact

Security fixes can increase query latency, alter cache keys, or block valid users. That never justifies reverting indefinitely to the vulnerability. Plan to:

- measure before/after metrics on staging with representative data;
- set health and rollback thresholds per policy;
- prepare hotfixes that fix availability without removing security controls;
- monitor false blocks on legitimate clients when policies tighten;
- classify breakage as a **functional/availability issue**, never dismissing it as "security finding false positive."

### 14.5. Tracking Finding Closure Per Environment

A fix can be **Verified Fixed on staging** while **Pending Deployment on production**. Trackers should support per-environment statuses or linked releases rather than one generic `FIXED` box hiding the difference. Release owners must know **which build serves users and which paths were retested**.

## 15. Diagnosing Failures During Retest Runs

| Symptom | Hypotheses to examine | Safe verification method |
| --- | --- | --- |
| Semgrep alert persists at old location | Fix unapplied, stale source, sink still unsafe, rule FP | Commit, diff, rule, data flow |
| Semgrep suddenly drops to 0 alerts repo-wide | Exclusions/rules/config/parse errors | File counts, config digest, execution logs |
| CodeQL flags pre-fix code | Stale database, wrong source checkout | Extraction/build metadata, source revision |
| CodeQL misses handler completely | Module unextracted or query lacks model | Coverage, dependencies, language/build mode |
| ZAP 0 alerts, History shows login HTML only | Broken/expired session | Auth canary, final URL, Content-Type |
| ZAP gets all 400/422 | Bad JSON schema, media type, or required fields | API contract and valid baseline |
| ZAP gets all 404 | Wrong host/route/ID/tenant; retired route | Positive controls and fixture existence |
| ZAP gets 403 on admin actions | Missing role/CSRF/WAF or working protection | Identify rejecting layer, use approved test user |
| ZAP gets 429/5xx | Rate/quota limits, dependencies, env failures | Health/stop policy and logs |
| Staging tests still reproduce old flaw | Old deployed image, mixed replicas, cache, partial fix | Digest, rollout state, traces, affected routes |
| Positive tests break post-fix | Fix broke features or test setup wrong | Check contract, status, business fixtures |
| Negative tests pass without hitting sink | Auth/validation gate stopped request early | Traces and positive baseline on same branch |
| ZAP still alerts due to cache/stale response | Cached asset, another gateway, or real finding | Cache headers, build ID, responses/traces |
| Clean SAST yet ZAP sees risk | Config/deployment layer or missing SAST model | Inspect runtime path, plugin ID, tool scope |
| Clean DAST yet CodeQL still flags | DAST missed path or SAST FP | Source→sink, bindings, fixtures, roles |
| Cleanup fails post-retest | Side effects or non-idempotent scripts | Isolated fixtures, postflight, owner review |

### 15.1. When a Scan Stops Mid-Run

Suppose ZAP runs 20 minutes before its session expires:

```text
Run state: ABORTED_AUTH
Target build: verified D_fix
Auth canary: PASS at T0; FAIL at T1
Valid observations: before T1 if individually confirmed
Affected routes after T1: NOT_TESTED / INCOMPLETE
Raw reports: PARTIAL, protected and labeled
Next action: fix auth handling and retest incomplete targets
```

Never discard findings seen prior to T1; nor treat post-T1 login responses as proof endpoints are safe. If a scan halts due to health/overload, **stop impact-generating activity first** and investigate.

### 15.2. When Before/After Results Are Non-Comparable

If one run used Semgrep ruleset A and the next used B, or CodeQL extracted 8 modules initially and 4 afterward, record:

```text
Comparison status: NOT_DIRECTLY_COMPARABLE
Reason: rulepack drift / extraction scope change
Code-level remediation: reviewed separately
DAST runtime evidence: evaluated independently
Next: re-run comparable baseline where justified
```

You need not freeze scanner versions forever; upgrades improve detection. Yet before/after **trend summaries** must reflect methodology shifts—never claim "50% fewer vulnerabilities" when rules merely changed.

### 15.3. Why Overly Uniform Test Results Also Deserve Scrutiny

If every ZAP request returns identical 200 HTML, the browser may be hitting an SPA shell, login page, mock, or cache. If every variant returns 403, role or CSRF setup may be broken. Baselines carrying **business markers/schemas/test data** separate real endpoints from fallbacks.

Never rely solely on status codes or response lengths: two different branches can return identical byte counts, and HTTP 200 can wrap GraphQL `errors`. Use **contract- and sink-matched oracles** alongside authorized traces.

## 16. Finding Closure Report Templates and Handover Records

### 16.1. Auditable Retest Record

```markdown
# Remediation Verification Record — <FINDING_ID>

## Original finding
- Type / threat hypothesis:
- Affected route, role, tenant, input and sink:
- Before source commit/build:
- Original Semgrep/CodeQL/ZAP references:
- Expected security and business invariants:

## Change under review
- Root cause:
- Fix commit / PR / code reviewer:
- Changed modules and related callsites:
- Expected safe primitive or authorization control:
- New regression tests:

## Verification scope and provenance
- Tested source commit:
- Scanner engine/ruleset/query-pack versions:
- CodeQL database/extraction result:
- Deployed image digest and configuration revision:
- Staging environment, ingress, allowed hosts:
- Test users, fixtures and workflow state:
- Date/time UTC, runner/job IDs:

## Before/after evidence
- Semgrep results and status:
- CodeQL SARIF results and status:
- DAST preflight: health, auth canary, fixture:
- ZAP mode/profile, coverage and scan status:
- Positive control assertions:
- Security negative/targeted assertions:
- Functional/business regression results:
- Postflight health/cleanup:
- Raw and redacted artifact refs + integrity manifest:

## Decision
- Confirmed fixed condition:
- Any residual findings and coverage gaps:
- Confidence and limitations:
- Severity/risk changes (if justified):
- Reviewer/approver and timestamp:
- Release decision, environment and owner:
- Follow-up/rollback trigger and retest:
```

This is a **document template**, not a confirmed record. For missing values, put `NOT_CAPTURED`/`PENDING` with an owner instead of a blanket "PASS." Restrict raw links to authorized personnel, never storing raw tokens/PII in reports.

### 16.2. Distinguishing Closure from Risk Acceptance

| Status | Meaning | Proof criteria |
| --- | --- | --- |
| **OPEN / CONFIRMED** | Confirmed flaw needing fix | Original finding and scope |
| **FIX_IMPLEMENTED** | Code/config patched without sufficient runtime verification | Fix commit and review |
| **PENDING_RETEST** | Waiting or retest incomplete | Scope/gap/owner |
| **VERIFIED_FIXED** | Policy-sufficient evidence for fix within scope | Code/runtime/test/evidence/reviewer |
| **FALSE_POSITIVE** | Finding hypothesis refuted with grounds | Supporting code/barrier/behavior |
| **ACCEPTED_RISK** | Risk persists under conditional approval | Owner, approver, scope, expiry, compensating control |
| **REOPENED** | Risk recurred or fix failed | New evidence, build, trigger |

Never call accepted risk verified fixed; never call incomplete scans false positives. When a fix rolls back, closed findings must be **reviewed for reopening** against live deployments.

### 16.3. Release Summary Sample

Synthetic sample data:

```text
Release: reports-api/demo-v2
Fix: F-SQL-042 / commit C_fix / image digest D_fix

SAST:
  Semgrep: completed, pinned rules, no matching source finding
  CodeQL: completed, database extracted planned Java modules
  Code review: query uses bound values at affected sink

DAST:
  Staging artifact: verified D_fix
  Auth canary: customer-a-test PASS
  Targeted route: POST /api/reports/preview PASS baseline
  ZAP scoped checks: complete, no matching alerts in tested scope
  Retest target coverage: 5/6; 1 admin role path pending

Regression:
  Functional preview and tenant tests: PASS
  Postflight health and cleanup: PASS

Decision:
  Finding F-SQL-042: verified for named route/callsites only
  Admin role path: PENDING_RETEST (owner + plan)
  Release security approval: policy decision required
```

`C_fix`/`D_fix` are placeholders, not real digests. The summary preserves **explicit coverage gaps** so approvers decide against risk policy instead of silently inflating coverage to 100%.

## 17. Practice Exercises with Answers

These scenarios use hypothetical systems, accounts, and test data. Your task is to classify **verified, insufficient evidence, open finding, false positive, regression, or environment error** and propose safe next actions.

### Exercise 1 — Merged Yet DAST Scanned Old Build

Developer merged fix commit `C_fix`. Semgrep on `C_fix` shows no alerts. ZAP scans staging and still reports the flaw, yet deployment metadata reveals staging still runs image `D_old`, not `D_fix`.

**Question:** Can we conclude the patch failed?

**Answer:** **Cannot conclude on the patch**, because DAST tested the unpatched artifact. Build/deploy `D_fix`, verify digests at workloads and ingress, run auth/fixture preflight, then retest. Keep the finding open or `PENDING_RETEST` per workflow; neither close it nor blame `C_fix` before testing it.

### Exercise 2 — Clean CodeQL on a Stale Database

CodeQL produces empty SARIF results while its database was built from a commit prior to the fix. The team argues "the database doesn't matter because we re-ran analyze."

**Answer:** CodeQL analyze queries data **already extracted into the database**; stale databases cannot reflect `C_fix`. Rebuild/refresh the database from the exact revision/build, verify module extraction, re-analyze, and store provenance. Mark the old run **invalid for fix verification**.

### Exercise 3 — ZAP 0 Alerts While Backend Returns 404

ZAP tests `POST /api/reports/preview` with `REPORT-UNKNOWN`, getting 404 before SQL. Code review confirms the patch uses parameter binding.

**Question:** What is the retest status?

**Answer:** **Code-level binding evidence** exists, while DAST injection testing for report preview **never hit the SQL sink**. Seed valid REPORT-A, verify session/role/schema, confirm positive controls reach the service, and run approved scoped checks. Never treat 404 as proof of SQL safety; record SAST/code verification complete and DAST `INCOMPLETE`.

### Exercise 4 — SAST Still Alerts Even Though Driver Binds

A Semgrep rule flags `keyword` flowing to `JdbcTemplate.queryForList`. Reviewers see fixed SQL with `?` and `keyword` passed as a bind argument without concatenation; integration tests confirm exact calls.

**Answer:** Likely a **false positive for that specific rule** once helper, driver overload, and path are fully verified; document rule ID, code, and test evidence without disabling rules repo-wide. Do not equate an FP on that query with "the app cannot have SQL injection elsewhere."

### Exercise 5 — API Locked Down Completely Post-Fix

To resolve an authorization alert, a developer changes the endpoint to always return 403. DAST sees no unauthorized data, yet Alice can no longer read her own ORDER-A.

**Answer:** **Functional regression / invalid positive baseline**. Enforce accurate permissions: Alice reads A, Bob/tenant B cannot read A. Breaking legitimate workflows fails acceptance criteria unless the owner intentionally retired the endpoint under separate policy.

### Exercise 6 — Before/After Scanners Used Different Rulesets

Pre-fix had 12 Semgrep alerts. Post-fix shows 2 alerts after the team disabled multiple rules and excluded a module.

**Answer:** Cannot claim "83% reduction in vulnerabilities" from raw totals. Record ruleset/config/module drift, run controlled comparisons under matching scope/rulepacks if needed, and verify **each fix hypothesis** individually. Excluded modules are **coverage gaps**, not fixed.

### Exercise 7 — BOLA: Wrong-Tenant Data Not Returned, Yet Fixtures Broken

Alice requests her ORDER-A and gets 404. Bob requests ORDER-A and gets 404. The team marks BOLA fixed because Bob couldn't read Alice's order.

**Answer:** **Insufficient control.** ORDER-A may have been deleted, requests may hit the wrong API version, or backend lacks fixtures. Seed Alice's ORDER-A, confirm Alice can read it, then test Bob/Chloe; log users/tenants and check before/after state. A lone negative 404 proves nothing about object authorization.

### Exercise 8 — CSRF: Missing Token Returns 401

Pre-fix cookie-session POST missing CSRF mutated state. Post-fix, the tester sends POST missing both token and cookie, receiving 401, and wants to close the finding.

**Answer:** 401 proves **authentication rejected** an unauthenticated guest; it never tested CSRF. Use the **same authenticated session**: positive with valid token succeeds, negative missing/bad token fails with **unchanged state**. Verify the right filter chain handled it.

### Exercise 9 — XSS: Backend Returns Unusual String, Browser Does Not Render HTML

SAST noted user input previously flowed to DOM `innerHTML`. Post-fix, the server still returns that string in JSON; ZAP flags it in the HTTP response without knowing the new UI uses `textContent`.

**Answer:** Data appearing in JSON **is not XSS by itself**. Run context-appropriate browser tests, DOM assertions, and verify source evidence showing text-only rendering (or right handling if HTML is allowed). Check all other views/call sites rather than closing solely because a scanner stopped alerting.

### Exercise 10 — DAST Retest Halted Due to App Unhealthiness

During scoped ZAP active scanning, readiness fails, queue lag spikes, and 500s climb. A team member suggests raising concurrency to finish faster.

**Answer:** Trigger the **stop policy immediately**. Preserve timestamps, request IDs, and partial artifacts under restricted access, mark `SCAN_INTERRUPTED/ENVIRONMENT_ISSUE`, investigate, and restore the lab. Never increase load just to "get evidence," nor treat unexplained 500s as confirmed injection.

### Exercise 11 — Fixed on Staging, Rolled Back in Production

Patch passes verification on staging `D_fix` and promotes to production. A regression forces rolling production back to `D_old`.

**Answer:** **Verified Fixed on staging D_fix** remains historically true for that staging run, yet **production likely carries the vulnerability again**. Log the rollback event, active serving images, owner/risk, compensating controls/hotfix plans, and post-redeploy retests. Never delete verification history; update current environment statuses.

### Exercise 12 — Semgrep Clean, CodeQL Finds Dangerous Export Path

SQLi fix updated preview. Both Semgrep and targeted preview ZAP stay silent. CodeQL identifies an old helper still called by CSV export.

**Answer:** **Root cause across related paths** is not fully fixed while export passes untrusted input into raw SQL text. Trace the CodeQL path, check APIs/wrappers, fix the shared helper/export, or scope a separate tracked finding per policy. Never suppress CodeQL merely because DAST tested preview only.

### Exercise 13 — Retest Gets 0 Alerts Because ZAP Auto-Refreshes Tokens

Team wants to verify a CSRF fix. ZAP is configured to automatically capture and inject valid CSRF tokens into every POST, so scans never send a "missing CSRF token" case.

**Answer:** Auto-supplying valid tokens helps scan **other flaw classes**, yet invalidates negative CSRF controls. Write dedicated lab tests using authenticated sessions with missing/invalid tokens and state assertions; document ZAP's token mode so readers understand coverage limits.

### Exercise 14 — ZAP Alerts Disappear After Endpoint Retirement

Owner removed API v1 as an approved product change. Original v1 finding produces zero DAST alerts; v2 provides equivalent functionality with updated data permissions.

**Answer:** Verify the **retirement contract** at ingress, checking methods/version selectors and confirming old handlers/side effects cannot run. Assess v2 against accurate owner/tenant policies; close v1 per `RESOLVED_BY_REMOVAL` or equivalent evidenced status. Never claim "v1 SQL sink fixed by parameterization" when only **the access route was removed**; code root causes still matter if reachable elsewhere.

### Exercise 15 — Complete a Retest Record

Fill out this form for a lab finding you own:

```text
Finding / source / sink / root cause:
Expected safe behavior and functional behavior:
Before commit + scanner/ruleset/profile:
Fix commit / PR / reviewer:
New unit/integration regression tests:
Build image digest and actual deployed digest:
Staging host, ingress, auth canary:
Role/tenant, valid fixture, business state:
SAST Semgrep run + results + parse status:
SAST CodeQL database/extraction + SARIF:
DAST ZAP run + scan mode + target coverage:
Positive control and negative security controls:
Health, side effects, cleanup and scan completion:
New findings and untested paths:
Raw/derived evidence refs, manifest/digest:
Decision (verified/pending/false positive/etc.):
Confidence, limits, owner and retest date:
```

**Passing bar:** an independent reviewer can answer **what was fixed, which version ran, whether test conditions held, which oracle proved safety, and what remains untested**. Fails if it merely reads "Semgrep PASS / ZAP PASS."

## 18. Technical Checklist Before Marking VERIFIED_FIXED

### Finding and Patch

- [ ] Finding ID, hypothesis, root cause, source/sink, and affected scope are clear?
- [ ] Patch fixes **root cause at sink/security boundary**, not just hiding alerts or error status?
- [ ] Commit/PR, code review, fix description, and regression tests exist?
- [ ] Shared helpers/call sites, API versions, exports, background jobs, and roles inspected?
- [ ] Confirmed security fix does not break legitimate flows per contract?
- [ ] Old finding not replaced by broad "suppress" without rationale/approval?

### SAST on Fixed Build

- [ ] Semgrep actually scanned the exact source commit?
- [ ] Tool version, config/ruleset digest, and file/module scope recorded?
- [ ] Checked for parse errors, skipped files, exclusions, and complete outputs?
- [ ] CodeQL database built from **exact source/build**, not stale extraction?
- [ ] CodeQL query pack, source coverage, and build/extraction status documented?
- [ ] Reconciled original findings by source/sink/rule ID rather than alert totals?
- [ ] If rulesets/tools changed, drift and comparison limits documented?
- [ ] Remaining findings triaged with implementation/test evidence?
- [ ] False positives verified specifically without disabling whole detectors for green scans?

### DAST and Runtime Provenance

- [ ] Proof links fix commit → build → immutable artifact digest → deployed service?
- [ ] Ingress/host, build/config, and replica/rollout states verified?
- [ ] Targets stay within **authorized scope**; never accidentally scan production/partners?
- [ ] Health/readiness and dependency baselines succeed?
- [ ] Users/sessions/roles/tenants match; auth canary confirms exact identity?
- [ ] Fixtures/resources exist with valid workflow state and schema/method/Content-Type?
- [ ] Positive controls prove real business workflows operate?
- [ ] Negative tests keep other conditions stable to verify the exact security boundary?
- [ ] ZAP History and scan modes confirm target routes/fields/sinks or right oracles were tested?
- [ ] Never use HTTP 401/403/404/422 or 302→200 login redirects to claim injection is fixed?
- [ ] Active DAST approved, with rate/concurrency/time caps and stop policies?
- [ ] Postflight health, fixture integrity, and cleanup run even on scan failure?

### Oracles and Regressions

- [ ] For SQL: verified binding/allowlists at exact sink, not merely error-free responses?
- [ ] For XSS: checked output contexts, DOM rendering, and related views?
- [ ] For BOLA: positive owner and negative other-owner/tenant tests on real resources?
- [ ] For CSRF: same authenticated session, valid token succeeds, missing/bad token blocked with unchanged state?
- [ ] For redirects/Host: Location/URL builders and trusted proxy policies accurate on tested ingress?
- [ ] For configs/dependencies: exact configs/images/versions active at runtime?
- [ ] Tested paths sharing code or alternate methods, not just the alerting route?
- [ ] N/A techniques justified with suitable alternative tests?

### Results, Evidence, and Decisions

- [ ] Run IDs per scanner, source/build/version metadata, and UTC timestamps recorded?
- [ ] Raw reports, execution logs, and sanitized derived reports retained?
- [ ] Evidence refs/hashes or manifests follow policy?
- [ ] No raw tokens, cookies, reset links, secrets, PII, or raw sessions in broad tickets?
- [ ] Distinguished **NO_MATCHING_FINDINGS**, **FALSE_POSITIVE**, **FALSE_NEGATIVE**, **NOT_TESTED**, **ANALYSIS_INCOMPLETE**, and **VERIFIED_FIXED**?
- [ ] Coverage tied to findings/roles/fields/states, with denominators and gaps?
- [ ] SAST/DAST disagreements explained via source/runtime evidence?
- [ ] Reviewers and approvers documented rationale, timestamps, and conclusion limits?
- [ ] Accepted risks (if any) include owner, compensating controls, expiry, and approver?
- [ ] Retest statuses tracked **per environment and artifact**, never conflating staging/prod?
- [ ] Rollout, smoke check, rollback, and reopen triggers defined?
- [ ] Quality gates never convert scan failures or missing coverage into PASS?

## 19. Conclusion

**Re-running SAST and DAST on the remediated version** means verifying **the right flaw, right code, right deployment, and right test conditions**. Semgrep/CodeQL examine changes to source→sink flows and code safeguards; ZAP and HTTP/browser tests verify real running builds, sessions, permissions, data, and post-fix behavior. No tool alone certifies an entire application safe, and **two alert-free reports never replace proof that a fix addressed the root cause**.

A trustworthy workflow follows **clear finding/root cause → reviewed fix commit → SAST on recorded revision/ruleset → build artifact with digest → staging deployment matching digest → valid DAST preflight → positive/negative controls and regression tests → health/cleanup checks → evidence + triage + reviewer decision → controlled rollout**. Whenever scanners fail to hit the sink, CodeQL databases break, roles/fixtures mismatch, or deployed versions drift, record **INCOMPLETE/PENDING_RETEST** instead of shipping a "false green" release.

A finding merits **VERIFIED_FIXED for the tested scope** only when reviewers can pinpoint **which control was fixed, with what code evidence, on which build, via what runtime oracle, and what limits remain**. That is what separates merely "re-running scanners" from accountable, auditable DevSecOps that genuinely reduces risk.
