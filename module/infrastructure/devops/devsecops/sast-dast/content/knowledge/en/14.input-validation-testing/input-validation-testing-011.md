# Limitations of injection scanning when valid data or context is missing

A DAST run returning **"0 injection alerts"** does not prove an application is free of injection. If a scanner sends requests missing required fields, using non-existent resource IDs, unauthenticated, with the wrong role, wrong `Content-Type`, or wrong workflow state, the application may return `400`, `401`, `403`, `404`, or `422` **before data ever reaches SQL queries, HTML templates, command interpreters, or other sensitive sinks**. The tool sent requests, yet the target code branch may never have executed.

Conversely, receiving `200 OK` is not enough either: the scanner may have hit a login page after a redirect, an SPA HTML shell, a cached response, or a mock. To draw conclusions from an injection test, you must know **whether the request cleared valid processing gates, reached the right component, and actually exercised the input context under evaluation**.

This lesson belongs to the **Input Validation Testing** chapter of the **DEVSECOPS_SAST_DAST** module. We will construct minimal valid synthetic fixtures, analyze injection-scanning limits in **OWASP ZAP**, correlate source evidence from **Semgrep/CodeQL**, handle false positives and coverage gaps, and enforce quality gates in **CI/CD**. Examples are strictly for authorized labs/staging; never use them to bypass protections or test out-of-scope systems.

## 1. Learning objectives

After this lesson, you can:

1. Distinguish **request sent**, **valid request**, **route executed**, **sink reached**, and **injection confirmed**.
2. Explain how authentication, authorization, schemas, content types, CSRF, resource IDs, data relationships, feature flags, and workflow states govern DAST coverage.
3. Recognize mis-contextualized scans from `302→200 login`, `400/401/403/404/409/422/429`, response schemas, logs, and permitted telemetry.
4. Prepare **minimal valid fixtures** and comparative test pairs before sending input variations.
5. Select evaluation contexts for **SQL, HTML/JavaScript, commands, paths, template expressions**, and other sinks.
6. Distinguish **false positives**, **false negatives**, **not tested**, **not reachable under test conditions**, and **analysis incomplete**.
7. Pair ZAP with Semgrep/CodeQL, record evidence, and design sensible CI/CD quality gates.

## 2. Why do scanners miss issues even when code is weak?

An HTTP processing path typically passes through multiple gates before reaching execution:

```mermaid
flowchart TD
    A[ZAP sends HTTP request] --> B{Correct host, method, media type?}
    B -->|No| X1[404/405/415 or routing block]
    B -->|Yes| C{Valid session / role / tenant?}
    C -->|No| X2[302 login, 401, 403]
    C -->|Yes| D{Parsing & schema validation pass?}
    D -->|No| X3[400/422]
    D -->|Yes| E{Data, state & business rules allow?}
    E -->|No| X4[404/409/422 or business error]
    E -->|Yes| F[Controller / service processes]
    F --> G{Did data reach target sink?}
    G -->|No| X5[Other branch, cache, mock, early return]
    G -->|Yes| H[SQL / HTML / command / file / interpreter]
    H --> I[Observe output, behavior & sink controls]
```

**Only once requests reach node H do you have grounds to test that sink's behavior.** Even reaching H does not prove a flaw: the sink may use SQL binding, HTML escaping, safe DOM APIs, shell-free commands, or other controls.

### 2.1. Three questions that cannot be collapsed

| Question | Required evidence | Cannot infer |
| --- | --- | --- |
| Did the scanner **send** the input variant? | ZAP History/request record and test ID | Backend definitely processed it |
| Did the app **accept and run the right branch**? | Response schema, fixture, identity, authorized trace | Sink was exploited |
| Is the **security sink** safe? | Code/API analysis, dataflow, controlled tests, runtime behavior | A `200` or `400` status suffices alone |

**"Zero injection observed" can reflect an effective defense, or simply a flaw in the test plan itself.** Distinguishing them requires recording context.

### 2.2. Two opposite scenarios

**Scenario A — Effective defense:** a valid request reaches controller/service; the driver receives fixed SQL with placeholders and data bound as values. Code and test evidence refute the hypothesis of **data concatenated into SQL text at that site**.

**Scenario B — Missing precondition:** the scanner sends a non-existent `reportId`, so the service returns `404` before constructing SQL. Zero injection errors **never tested** the SQL safety of the downstream branch. The accurate conclusion is **sink not reached / coverage incomplete**, not "SQL injection ruled out."

## 3. Input layers that must be cleared before testing injection

### 3.1. Routing, HTTP method, and content type

An API may accept only `POST /api/reports/preview` with `application/json`. If a scanner tries `GET`, sends `form-urlencoded` instead of JSON, or sends malformed JSON, the framework rejects it before business logic runs.

| Mismatch | Possible response | What to verify |
| --- | --- | --- |
| Wrong path/host | `404` or gateway error | URL, API version, context path, and hostname |
| Wrong HTTP method | `405 Method Not Allowed` | Route mapping and allowed methods |
| Wrong `Content-Type` | `415 Unsupported Media Type` | JSON, form, multipart, or GraphQL per contract |
| Unparseable body | `400 Bad Request` | Valid JSON, encoding, size limits |
| Missing contract header | `400`/`406` or alternate handling | `Accept`, API version, or business headers |
| Data in wrong location | Never binds to target field | Distinguish path/query/body/nested fields |

**Do not randomly tweak methods or headers until "getting a 200."** Inspect the API contract and approved UI/test flows, then test real application behavior.

### 3.2. Authentication and sessions

If a request requires a session and the scanner lacks valid cookies/tokens:

```text
POST /api/reports/preview
  → 302 /login → 200 HTML login
  or → 401 JSON {"error":"UNAUTHENTICATED"}
```

In both cases, the request never reached report generation. Scanner exit code `0` only means the process exited cleanly; **never treat it as successful injection scanning of a protected API**.

To verify sessions, use a server-protected canary (e.g., `GET /api/me` returning exact test subject/role/tenant), alongside a request reading synthetic data from the target endpoint. A UI greeting or seeing a cookie in DevTools does not prove the backend accepts the session.

### 3.3. Authorization and tenant boundaries

User A may read report A yet not report B. If a scanner uses session A with ID B and receives `403`, that likely shows **working authorization**—yet **never tested injection inside the authorized branch**.

Do not switch to admin accounts or disable authorization just to push requests deeper unless separately designed and approved. Seed **fixtures owned by the exact test account**, and run A/B authorization tests independently of injection checks.

### 3.4. Schemas, types, and business validation

Schemas may constrain positive integers, enums, lengths, dates, nested objects, cross-field rules, or allowlisted values. If the scanner replaces string `filter.keyword` with an arbitrary object or omits `reportId`, parsers/validators reject it before the service runs.

Distinguish:

- **Type/shape:** JSON parsing, string, integer, array;
- **Business domain:** enum, numeric range, length, ID format;
- **Data relationships:** real record exists, matching tenant, matching owner;
- **Workflow state:** report active, order unclosed, job prepared;
- **Sink protection:** SQL parameterization, output encoding, shell-free APIs, filesystem boundaries.

A request passing validation still holds **untrusted data for the sink**. Conversely, a schema-rejected request proves that validation gate works—**not that downstream sinks are safe**.

### 3.5. Linked data and prerequisite steps

Features often require `reportId`/`orderId`/`productId` to exist under the right tenant, an earlier step to create a draft, a feature flag enabled, a valid CSRF token, a background job completed, or `startDate ≤ endDate`. **Missing fixtures are a top cause of low DAST coverage**: scanners fire many variations that all stall at the same early check.

## 4. Example: reporting API requiring valid context

Suppose a Spring Boot app exposes an internal endpoint:

```http
POST /api/reports/preview
Content-Type: application/json
Cookie: <customer-a session, if app uses cookies>
X-CSRF-TOKEN: <test-token, if app requires CSRF>

{
  "reportId": "REPORT-A",
  "filter": {
    "keyword": "sample item",
    "startDate": "2026-01-01",
    "endDate": "2026-12-31"
  }
}
```

This is an **illustrative contract**, not a real API spec. Assume `REPORT-A` belongs to Alice, is `ACTIVE`, and the filter searches synthetic catalog records.

### 4.1. Processing branch that must be triggered

```mermaid
flowchart LR
    A[POST JSON] --> B[Spring parse / validation]
    B --> C[Session customer-a]
    C --> D[Report-A exists, right owner]
    D --> E[Valid dates, report ACTIVE]
    E --> F[ReportService builds query]
    F --> G[DB driver executes SQL]
    G --> H[Preview JSON]
```

**Unsafe service code** example, simplified to highlight the sink:

```java
// Upstream gates are assumed checked in controller/service layers.
public List<Map<String, Object>> preview(
        long tenantId, String keyword) {
    String sql =
        "SELECT id, name FROM catalog WHERE tenant_id = " + tenantId +
        " AND name LIKE '%" + keyword + "%'";
    return jdbcTemplate.queryForList(sql);
}
```

This snippet concatenates `keyword` into **SQL text** without bind parameters. If a scanner always sends `REPORT-UNKNOWN`, `preview(...)` never runs: "zero alerts" reveals nothing about that SQL statement.

**Parameterized Spring JDBC fix:**

```java
public List<Map<String, Object>> preview(
        long tenantId, String keyword) {
    String sql =
        "SELECT id, name FROM catalog " +
        "WHERE tenant_id = ? AND name LIKE ?";
    return jdbcTemplate.queryForList(
        sql, tenantId, "%" + keyword + "%");
}
```

In the fixed example, `keyword` is a **bound value**, no longer concatenated as SQL structure. Wildcards `%` and `_` retain search semantics; if literal matching is required, apply database-appropriate wildcard escaping. Parameterization protects that **specific SQL sink**, without replacing authentication, authorization, or validation.

### 4.2. Three requests answering three different questions

| Request | Condition | Possible outcome | What may be concluded |
| --- | --- | --- | --- |
| **A — Positive control** | Session A, `REPORT-A`, valid JSON, normal keyword | `200` preview JSON with synthetic data | Cleared gates and reached execution branch in test conditions |
| **B — Negative control** | Session A with non-existent `REPORT-UNKNOWN` | `404`/`422` before query | Verifies missing-resource rejection; **sink untested** |
| **C — Evaluating `keyword`** | Keep session/report/dates/`Content-Type`/state identical to A; vary only `keyword` within valid domain | Response and service/DB evidence | Properly tests the target field and sink |

During reachability checks, no exploit data is needed: send a harmless schema-valid marker like `SENTINEL-TEST-A`, paired with authorized request IDs/traces. Run active ZAP probes only after scope, fixtures, load caps, and stop rules are approved.

## 5. Building minimal valid fixtures

### 5.1. Fixture components

| Component | Example | Why needed |
| --- | --- | --- |
| User A | `customer-a`, tenant A | Identity authorized on target object |
| User B | `customer-b`, tenant B | Authorization comparison control |
| Report A | `REPORT-A`, owned by A, `ACTIVE` | Prevents `404`/`409` prior to sink |
| Test catalog | Several synthetic records with normal names | Preview returns verifiable data |
| Valid schema | String `filter.keyword`, valid dates | Prevents parse/`422` rejections |
| CSRF/session | Approved lab flow if required | Clears security filters properly |
| Test run ID | Non-secret test metadata, if supported | Correlates requests/logs |
| Cleanup | Reset report state, remove synthetic data | Ensures repeatable test runs |

Before scanning, confirm fixtures are committed/persisted under the right tenant/owner, valid state, and sufficient to produce expected responses. An ID seeded in tenant B while the runner uses session A will fail every request despite weak code downstream.

### 5.2. Workflow: seed → assert → scan → verify → cleanup

```text
1. Seed users, tenants, and synthetic data with proper permissions/state
2. Authenticate via approved lab flow
3. Assert valid baseline request hits exact endpoint
4. Attach test ID/trace or branch-execution evidence
5. Hold other parameters steady; probe target field within scope
6. Monitor health, auth, state, and test oracles
7. Postflight: verify fixtures, reports, and untouched routes
8. Cleanup / revoke tokens; save sanitized evidence
```

If Step 3 fails, **do not start active injection scanning**. If Step 6 shows session expiry or report state drift, mark all subsequent requests **incomplete**; never count them as valid test executions.

### 5.3. Valid does not mean "sanitized"

A schema-compliant request **remains untrusted input to the sink**. Product names can validly contain quotes or Unicode; code must treat them as values rather than concatenating them into SQL/HTML/commands. Conversely, **disabling validation just to push inputs deeper** breaks realistic conditions and produces unrepresentative findings. Look for **real valid paths to sinks**, not ways to disable controls outside test scope.

## 6. Authentication, CSRF, WAF, and sessions: gates that empty scans

### 6.1. Login redirect returning 200

```text
POST /api/reports/preview
    → 302 /login
    → 200 text/html
```

If a scanner checks only the final `200` status, it may log "request succeeded" despite zero report previews running. Check **final URL, `Content-Type`/schema, identity via server-side canary, ZAP History, and returned synthetic data**.

### 6.2. CSRF tokens and cookie security

In cookie-based apps with CSRF protection, `POST` requests often require a valid CSRF token. Omitting it yields `403` **before the controller**. That shows CSRF protection working, yet proves **the injection test never reached the sink**. Use staging-designed auth/CSRF flows; never disable protections in production so scanners can go deeper.

Cookie `Domain`, `Path`, `Secure`, `SameSite`, expiry, token refresh, and session rotation can all drop requests back to guest. Never assume a scanner shares the same cookie jar as an interactive browser.

### 6.3. Rate limiting, WAF, bot protections, and quotas

`429` responses or WAF block pages make batches of requests return identical responses. Tools may misread them as "no injection" or raise false alerts during response comparisons.

Identify the blocking layer, policy, and rate; throttle down per plan, verify test users/hosts are allowlisted, and mark affected requests as **unverified at the backend**. Never attempt to evade WAFs or disable rate limits in live environments.

### 6.4. Shared sessions across concurrent workers

Two workers sharing one cookie jar can inadvertently log each other out or swap identities. Early requests hit the sink while later ones redirect to login. Isolate test users/sessions, check the auth canary **before, during, and after** scans, record session-loss timestamps, and re-run affected segments.

## 7. Media types, parsers, and data shapes alter the test path

### 7.1. JSON objects, nested fields, and validators

If the server expects:

```json
{
  "reportId": "REPORT-A",
  "filter": {
    "keyword": "sample",
    "startDate": "2026-01-01",
    "endDate": "2026-12-31"
  }
}
```

and a scanner replaces the **entire body** with an unparseable string, the request ceases to be a valid JSON object. The framework rejects it before the service runs. Preserve the surrounding object/schema, mutating **only the exact nested field** under evaluation with a serialization-aware test runner.

### 7.2. Forms, multipart, and uploads

For `multipart/form-data`, servers require exact part names, filenames, MIME types, and metadata. Breaking boundaries or dropping required parts triggers parser rejections. Know whether target data comes from filename, file content, or form fields. Use small synthetic properly formatted files in authorized labs; never send oversized files or heavy workloads.

### 7.3. GraphQL

Multiple operations share `POST /graphql`. Counting URLs cannot distinguish queries, mutations, or resolvers. Even HTTP `200` can hold an `errors` array meaning **the target resolver never executed**. Coverage must track **operation name/type, valid variables, roles/states, and assertions**, not path/status alone.

### 7.4. URL encoding, Unicode, and canonicalization

Data traverses reverse proxies, URL parsers, decoders, and services. If an outer layer validates un-normalized input while an inner layer interprets another form, policies may miss the final value. Know **which layer decodes and how the framework canonicalizes**; inspect the exact form reaching the sink in a lab. Never chain multi-layer encodings to bypass controls outside test scope.

## 8. Distinguishing injection contexts by sink

| Sink | Conditions for meaningful testing | Priority defense | Why missing context misleads |
| --- | --- | --- | --- |
| **SQL value** | Real query executes with valid data | Parameterized query / bind parameters | Bad report/ID keeps query from running |
| **SQL identifier** | Business-supported sort/table field | Identifier allowlist / mapping | Out-of-enum value blocked before query build |
| **HTML/XSS** | Data hits real template/DOM sink and browser renders | Autoescape, `textContent`, suitable HTML sanitizer | `200` JSON unrendered in UI, or `200` login page |
| **Command execution** | Real workflow invokes executable with parsed data | Shell-free arg vector API, allowlist | Wrong role/state prevents job from running |
| **Filesystem/path** | Existing test file/ID and in-scope permissions | ID mapping, canonicalization, filesystem policy | `404` for missing file before file open |
| **Template/expression injection** | Input reaches expression-parsing evaluator | Avoid compiling untrusted strings as templates | Data printed literally or branch unexecuted |
| **NoSQL/search query** | Resolver/query receives expected field types | Structured API, operator restrictions | Wrong-type object dropped pre-query |

### 8.1. Validation matters, yet does not guard every sink

A strict allowlist for `sortBy` stops clients from injecting arbitrary SQL identifiers. Yet a free-text `keyword` field still needs parameter binding. A `validate(...)` call is not a universal sanitizer unless you know **what it enforces and how the sink interprets it**.

### 8.2. SQL `LIKE` and differing search results

With SQL `LIKE ?`, `%` or `_` act as **search wildcards**, not proof of SQL injection when the value is bound. If business logic requires literal matching, escape wildcards per database dialect. Distinguish search semantics from input altering SQL syntax.

### 8.3. Picking the right test oracle for the hypothesis

| Hypothesis | Stronger oracle | Weak/misleading oracle |
| --- | --- | --- |
| Input controls SQL text | Inspect query, bind positions, lab DB trace, controls | HTTP `200` or single latency spike |
| Content can trigger XSS | Browser DOM/output context and HTML path | Seeing raw string inside JSON |
| Command injection | Inspect process API, `argv`, actual executed branch | Seeing odd characters in request |
| Path traversal | Final resource, filesystem scope, and policy | `404` on non-existent filename |
| Validation | Schema errors, status, zero side effects | Declaring sink safe solely from `400` |

**Test oracles must tie directly to the sink and include a successful baseline for the exact feature**, rather than guessing from an isolated odd response.

## 9. Reading HTTP statuses: `4xx` does not mean "immune to injection"

| Status/symptom | Possibilities to check | Check before concluding |
| --- | --- | --- |
| `200` HTML login | Redirect or SPA shell | Final URL, identity, `Content-Type`, protected marker |
| `200` JSON with `errors` | GraphQL/business error before resolver | Response schema and trace |
| `201/202` | Request accepted or queued | Check final job status; don't equate accepted with sink executed |
| `302/303` | Login or workflow redirect | Redirect chain / session |
| `400` | Parser/type/validation rejection | Body, media type, and target field |
| `401` | Missing/expired auth | Canary and session test |
| `403` | Permissions, CSRF, or WAF | Identify rejecting layer, role, and policy |
| `404` | Missing route/record or authz-masked | Fixture, mapping, and ownership |
| `405/415` | Wrong method/media type | Fix request per contract; do not disable controls |
| `409` | Workflow state conflict | Seed valid state, control side effects |
| `422` | Business validation failure | Which field and branch stopped it? |
| `429` | Rate limit/quota | Reduce rate, check coverage |
| `500` | Runtime or environment error | Controls/traces/health; never auto-mark exploitable |

### 9.1. "Every response looks identical"

If all variations return identical content lengths and a login page, the scanner was likely blocked upstream. Yet identical responses can also reflect uniform error handling or caching. Inspect **body/schema, final URL, identity, traces, and fixtures**, rather than judging by status or content length alone.

### 9.2. When `500` appears

A `500` may indicate validation bugs, corrupt data, dependency failures, overload, or an injection worth investigating. Check baselines, save redacted request IDs/traces, identify the failing layer, and reproduce only within lab rules/stop policies. Never ramp up load to "extract proof" once app health degrades.

## 10. Configuring ZAP: verify valid request paths before active scanning

OWASP ZAP supports HTTP proxying, browser-assisted exploration, API imports, and various scan modes. **First objective:** confirm valid **context-rich functional requests** reach the backend in scope.

### 10.1. Verifiable setup workflow

1. **Approve scope:** host/path, modes (passive, spider, active), request types, and test users; exclude destructive or out-of-scope routes.
2. **Initialize staging:** deploy exact commit/build, seed fixtures, verify readiness, auth canary, and linked records.
3. **Generate clean baseline traffic via UI/API tests:** log in cleanly, execute real lab workflows, and verify responses.
4. **Inspect ZAP History:** verify host/method/media type, session, and role; distinguish real `200` JSON from login HTML.
5. **Supplement API definitions where helpful:** browser journeys, contract tests, OpenAPI/GraphQL schemas; **importing a schema never supplies valid sessions, fixtures, or business state**.
6. **Prove baselines hit the right branch:** response schemas, test assertions, traces, or code proof that the target component ran.
7. **Run approved injection checks:** keep all other fields valid, target only relevant slots, cap rate/concurrency/duration and state-mutating calls.
8. **Monitor health and auth:** abort if errors turn most responses into infrastructure failures.
9. **Postflight:** verify state/fixtures, run cleanup, and document untouched routes.

### 10.2. Why importing OpenAPI alone is insufficient

OpenAPI describes paths, methods, schemas, and parameters, yet **cannot tell** the scanner:

- valid cookies/tokens/CSRF tokens;
- which resource IDs exist and belong to which user/tenant;
- cross-field relationships or multi-step workflow sequences;
- required roles/feature flags;
- async job timing or staging rate limits.

Spec imports help **route discovery**. They never prove operations have **valid baseline requests** or **reached sinks**. Supply synthetic data, identities, and controlled checks separately.

### 10.3. Authentication Contexts and users in ZAP

When scanning authenticated areas, configure Context, users, authentication method, session handling, and verification indicators per your **exact ZAP version**. Manually pasted cookies expire; APIs may require Bearer tokens, CSRF headers, or OIDC flows.

Verify a server-protected canary—with a **guest negative check** and exact **subject/role/tenant** match—before, during, and after long scans. Once sessions drop, subsequent requests have **zero authenticated coverage**, even if ZAP reports `0 alerts`.

### 10.4. Passive and active scans mean different things

**Passive scanning** analyzes traffic already generated by browsers/tests; it never sends input mutations to probe injection. **Active scanning** generates new requests that can mutate state or add load; it requires separate approval, limits, and abort triggers.

```text
Browser/API tests → real traffic, valid accounts/fixtures
          ↓
ZAP passive analysis → flags issues visible in responses
          ↓
Coverage assessment → which endpoints/fields/states were exercised?
          ↓
Authorized lab active tests → approved targets only
          ↓
Triage with code evidence and runtime behavior
```

Never call a `200` JSON endpoint observed passively in ZAP "scanned for injection" without targeted testing.

## 11. Verifying context with HTTP clients and automated tests

You do not need active scanning to spot most **request contract** or **session** bugs. The examples below target read-only or preview lab endpoints; adjust routes, fixtures, schemas, and status codes to your real API.

### 11.1. Observing redirects without leaking tokens in logs

```bash
# Inspect only guest response of an authorized lab endpoint.
curl --silent --show-error --output /dev/null \
  --max-redirs 0 \
  --write-out 'status=%{http_code}\n' \
  https://staging.example.test/api/reports/REPORT-A
```

By default, `curl` does not follow redirects without `--location`. `302` or `401` for a guest can indicate **working authentication**; it does not replace an **authenticated positive test**. If redirect URLs carry sensitive codes, never print raw `Location` into public CI logs.

### 11.2. Testing status, media type, schema, and fixture data

Example Playwright API test assuming authenticated test state is configured in the lab project:

```typescript
import { test, expect } from '@playwright/test';

test('valid preview baseline prior to DAST', async ({ request }) => {
  // request fixture must hold valid test session/token per setup;
  // if session missing, fail setup rather than proceeding to scan.
  const res = await request.post('/api/reports/preview', {
    maxRedirects: 0,
    data: {
      reportId: 'REPORT-A',
      filter: {
        keyword: 'sample item',
        startDate: '2026-01-01',
        endDate: '2026-12-31',
      },
    },
  });

  expect(res.status()).toBe(200);
  expect(res.headers()['content-type']).toContain('application/json');
  const body = await res.json();
  expect(body.reportId).toBe('REPORT-A');
  expect(Array.isArray(body.items)).toBe(true);
  // Assert synthetic record IDs or distinctive fields to distinguish
  // real responses from mocks/caches/login pages.
});
```

**Preconditions:** Playwright is configured with `baseURL`, test session, and matching contract; if CSRF is required, fetch tokens through approved test flows. This script is **illustrative**, not run against a repo. Never hardcode credentials in code or reports.

### 11.3. Negative controls do not replace positive controls

```typescript
test('non-existent report ID is rejected', async ({ request }) => {
  // Use the exact same valid identity as the baseline.
  const res = await request.post('/api/reports/preview', {
    maxRedirects: 0,
    data: {
      reportId: 'REPORT-UNKNOWN',
      filter: {
        keyword: 'sample item',
        startDate: '2026-01-01',
        endDate: '2026-12-31',
      },
    },
  });

  // 404 is assumed per lab contract.
  expect(res.status()).toBe(404);
});
```

If both **positive control** and **negative control** return `404`, fixtures may be missing, sessions may lack permission, or the route may be wrong. **Never use negative responses alone to judge whether a sink has injection.**

### 11.4. Using sentinels and minimal tracing

In a lab, send a harmless value like `SENTINEL-TEST-A` to an accepted field and record **request ID, processing step, branch, or test-double assertion** to verify the service used that field.

**Seeing the sentinel in the controller does not prove it reached the sink.** For stronger proof, use integration tests with repository spies/test doubles, or authorized DB/renderer telemetry. Never log raw requests containing cookies/tokens, raw SQL holding sensitive data, or secrets in CI.

## 12. Correlating Semgrep/CodeQL with data-starved DAST

Semgrep and CodeQL supply **source code and dataflow evidence**; ZAP supplies **HTTP runtime behavior within reachable scope**. Therefore, missing DAST findings often indicate an unexecuted sink rather than refuting static findings.

### 12.1. Static hypothesis example

```text
Source: @RequestBody.filter.keyword
     ↓
Controller receives request
     ↓
ReportService.preview(reportId, keyword)
     ↓
SQL text built by concatenating keyword
     ↓
JdbcTemplate.queryForList(sql)
```

If ZAP sends `REPORT-UNKNOWN` and receives `404` before the service runs:

- **SAST evidence:** suspicious code path needing source/sink and driver verification.
- **DAST evidence:** test requests never reached service/sink under used fixtures.
- **No refuting evidence:** cannot call the SQL safe simply due to zero alerts.
- **Next step:** fix fixtures/test flows and inspect code. When risk is clear in code, fix directly without forcing live exploitation.

### 12.2. When is a false positive justified?

If code genuinely uses **fixed SQL + bound values** in Spring JDBC:

```java
String sql =
    "SELECT id, name FROM catalog WHERE tenant_id = ? AND name LIKE ?";
return jdbcTemplate.queryForList(
    sql, tenantId, "%" + keyword + "%");
```

After verifying the exact driver/wrapper API contract, that refutes the **hypothesis of input concatenated into SQL text at this call**. If a rule flagged injection merely because `keyword` reached `queryForList`, that may be a **justified false positive for that rule**. Never declare the whole app safe; still check validation, authorization, and other query paths.

A function named `sanitizeKeyword` proves nothing if its body merely strips a few characters. **Function names cannot substitute for sink-appropriate defenses.**

### 12.3. Classification table avoiding false equivalences

| Situation | Appropriate status | Rationale |
| --- | --- | --- |
| Scanner sends invalid JSON, API returns `400` pre-controller | **Invalid baseline / coverage incomplete** | Never reached sink |
| Missing login, response `302→200 HTML` | **Authentication failure** | Zero authenticated reachability |
| Missing ID, server returns `404` early | **Missing fixture / not reached** | Never entered target service |
| ZAP `0 alerts` in scope proven to reach sink | **No matching findings in tested scope** | Does not prove all inputs safe |
| Semgrep flags SQLi yet valid parameter binding confirmed | **Justified false positive** for specific rule | Input-controlled SQL text hypothesis disproven |
| CodeQL spots raw SQL concatenation, runtime lacks fixtures | **Code-level finding; runtime not tested** | Missing DAST never erases static evidence |
| ZAP observes `500`, backend was already failing | **Needs review / environmental issue** | Insufficient evidence of root cause |
| Scanner skipped module/route via parse/config error | **Analysis incomplete** | Required coverage absent |

**False negatives** are proven when a known real weakness goes undetected by a tool inside its expected scope. Context-starved scans represent **false-negative risk or coverage gaps**, not proof of specific vulnerabilities until verified.

## 13. Measuring coverage by "context reached," not request counts

A scanner can fire 10,000 requests that all return `400` due to invalid JSON. Counting requests reveals nothing about injection coverage. Teams should define a **target unit**:

```text
Injection target =
    (method + route + role + tenant + business state
     + input field + associated sink/context)
```

### 13.1. Coverage matrix

| Target | Valid baseline? | Right session? | Valid fixture/state? | Sink reach verified? | Meaning |
| --- | --- | --- | --- | --- | --- |
| `POST /reports/preview`, `filter.keyword` | Yes | A | `REPORT-A` | Yes, via trace/test | Ready for in-scope evaluation |
| `POST /reports/preview`, `filter.keyword` | No | A | `REPORT-UNKNOWN` | No, `404` | **Sink untested** |
| `GET /search`, `q` | Yes | Guest | N/A | Yes, valid response | Runtime evidence for executed branch |
| `POST /orders/{id}/cancel`, `note` | No | A | Order already cancelled | No, `409` | Needs `CREATED` fixture |
| `POST /graphql`, `PreviewReport` | Yes | A | `REPORT-A` | Resolver unclear | Needs trace/resolver assertion |
| `GET /admin/export`, `filter` | No | Customer | Wrong role | No, `403` | Needs approved admin test user |

### 13.2. Sample report

Scope defines **12 injection targets** across route/field/role/state. Testing confirms **7 targets** passed valid baselines and reached sinks; 5 lacked roles, fixtures, or media types:

```text
Targets planned:                   12
Targets with valid baseline:        7 / 12
Targets with verified sink reach:   7 / 12
Targets needing fixture/auth:       5 / 12
Injection alerts in valid targets:  0 found by configured checks
Overall disposition: PARTIAL / INCOMPLETE COVERAGE
```

`7/12` **is not "58% secure"**; `0 found` applies strictly to **those tested targets, checks, engines, and runtime conditions**. Never use "scanner requests sent" as a denominator implying all targets were evaluated.

### 13.3. Context can drift mid-scan

Even after an initial baseline succeeds, tokens expire, reports transition states, queues clog, rate limits trip, or scanners mutate fixtures. Tag results with timestamps, run IDs, users/sessions, and state; re-check canaries periodically and mark segments after context loss as **incomplete**.

## 14. Designing fail-closed CI/CD for injection scanning

To make DAST a reliable quality gate, separate **valid test conditions** from **security findings**.

### 14.1. Recommended pipeline

```mermaid
flowchart TD
    PR[Commit / pull request] --> SAST[Semgrep + CodeQL]
    PR --> DEPLOY[Deploy isolated lab/staging]
    DEPLOY --> DATA[Seed users & fixtures by role]
    DATA --> HEALTH[Preflight health/auth/route contract]
    HEALTH --> VALID{Valid baseline, right scope?}
    VALID -->|No| FAIL[NO-GO: fix fixture/auth/config]
    VALID -->|Yes| CAPTURE[ZAP proxy + API/browser journeys]
    CAPTURE --> REACH[Verify reachability & context]
    REACH --> READY{Test preconditions met?}
    READY -->|No| GAP[Coverage gap + owner + retest]
    READY -->|Yes| ACTIVE[Approved tests, rate/time caps]
    ACTIVE --> MONITOR[Monitor health/session/fixtures]
    MONITOR --> POST[Postflight + cleanup + report]
    POST --> TRIAGE[Triage findings, correlate SAST]
    SAST --> TRIAGE
```

### 14.2. Job pseudocode, not drop-in YAML

The `./ci/...` scripts are **proposed components**, not pre-existing files; teams must implement and validate them for their runner and ZAP version.

```yaml
steps:
  - name: Deploy isolated test artifact
    run: ./ci/deploy-lab.sh
  - name: Seed users, tenants and valid fixtures
    run: ./ci/seed-injection-fixtures.sh
  - name: Check health, identity and route contract
    run: ./ci/check-dast-preflight.sh
  - name: Assert valid baseline per injection target
    run: ./ci/check-target-context.sh
  - name: Capture authorized traffic through ZAP
    run: ./ci/capture-valid-journeys.sh
  - name: Run approved, rate-limited security checks
    run: ./ci/run-scoped-dast.sh
  - name: Verify reachability, health, and fixture invariants
    run: ./ci/check-dast-postflight.sh
  - name: Publish sanitized coverage and findings
    run: ./ci/publish-safe-report.sh
  - name: Cleanup sessions and fixtures even after failure
    run: ./ci/cleanup-lab.sh
```

In real workflows, cleanup must run via a **guaranteed finalizer** (`always()` or equivalent), not merely as a trailing step. Never allow untrusted pull requests to repoint `DAST_BASE_URL` to arbitrary hosts or read production secrets via CI runners.

### 14.3. Gate criteria

| Status | Condition | Decision |
| --- | --- | --- |
| **PRECHECK_FAILED** | Missing fixtures, auth failure, unhealthy target | Skip active scan; fix setup |
| **INVALID_REQUEST_BASELINE** | Baseline wrong method/schema/media type | Fix contract/test; never infer sink safety |
| **COVERAGE_INCOMPLETE** | Failed to reach in-scope route/field/state | Record gap, owner, retest |
| **SCAN_INTERRUPTED** | Session lost, safety cap hit, or ZAP error | Abort; keep evidence only for valid window |
| **SECURITY_FINDING** | Finding requiring evaluation observed | Triage/fix per confidence, severity, policy |
| **COMPLETED_NO_MATCHING_ALERTS** | Valid tests passed with zero rule alerts | Never claim all inputs everywhere are safe |
| **FALSE_POSITIVE_CONFIRMED** | Evidence disproves specific rule hypothesis | Document rationale/scope and tune rule |

Quality gates should **block declaring DAST "PASS" when baselines or sink reachability fail** even if the scanner exited `0`. Conversely, noisy experimental syntax rules should be triaged/tuned before blocking every PR.

### 14.4. Using SAST to prioritize DAST targets

Semgrep/CodeQL highlight routes containing **input-concatenated SQL text**, template/raw HTML sinks, shell calls accepting HTTP input, file/path operations, or unmodeled wrappers. Use those leads to seed exact **fixtures/roles/states** for DAST verification.

When code evidence is clear and severe, **prioritize fixing**; do not force live exploitation on risky systems solely to make a second scanner alert.

## 15. Setup errors and diagnostics

| Symptom | Possible cause | Verification step |
| --- | --- | --- |
| Many requests return `400` | Body violates schema/media type | Check valid baseline and validation errors |
| `200` without real data | Login HTML / SPA shell / cache / mock | Check final URL, `Content-Type`, server identity, protected marker |
| `404` on all IDs | Missing fixture / wrong tenant | Reseed synthetic data, verify owner |
| `403` despite login | Wrong role, missing CSRF, WAF | Inspect rejecting layer via logs/tests |
| `409` after a few requests | Prior request mutated state | Reset fixtures, restrict side-effecting calls |
| Increasing `429`s | Rate limit / quota | Lower request rate, align plan with owner |
| OpenAPI imported yet resolver never runs | Missing auth/flow/fixtures | Run contract/journey tests with assertions |
| Scanner probes wrong field | Nested JSON/path/form differs from contract | Inspect exact field mutated by tool |
| CodeQL alerts yet ZAP shows `0 alerts` | Unreachable route or coverage gap | Trace dataflow, fix fixtures before interpreting runtime |
| ZAP sees isolated `500` | Environment issue, load, or input | Check baseline, trace, health, controls |
| API `202` with no visible result | Async job still pending | Track job ID/queue and final outcome |
| GraphQL `200` with `errors` | Target resolver never executed | Inspect operation, variables, errors, traces |
| `0 alerts` after logout | Session expired | Inspect auth canary and History timestamps |
| Scan mutated data | Unplanned side effects | Stop, inspect fixtures, tighten scope |

## 16. Practical exercise: is an injection scan valid?

**Lab:** reporting service exposes `POST /api/reports/preview`. Alice belongs to tenant A and owns `REPORT-A` in `ACTIVE` state. Valid requests reach `ReportService.preview` and query synthetic records. ZAP runs strictly within approved scope and limits.

### Exercise 1. Ten requests with zero alerts

ZAP sends 10 `keyword` variants; all return:

```text
HTTP 404
{"error":"REPORT_NOT_FOUND"}
```

The requests used `reportId="REPORT-X"`, whereas fixtures only seeded `REPORT-A`.

**Answer:** the scanner exercised only the **non-existent-report rejection branch**. Switch to `REPORT-A` with proper permissions, verify workflow/role, pass a valid baseline first, then test `keyword`. Never mark "injection safe" from ten `404`s.

### Exercise 2. Valid request vs. `422` rejection

With `REPORT-A`, a normal string `keyword` returns `200` schema-valid preview. One variant sends `keyword` as an array instead of a string and receives `422`.

**Answer:** `422` proves the validator rejects wrong types in that test; it **did not test the SQL sink with valid strings**. Keep the expected type and inspect code/driver parameterization.

### Exercise 3. Final `200` is login HTML

```text
POST /api/reports/preview → 302 /login
GET /login                → 200 text/html
```

**Answer:** **`AUTH_FAILURE / COVERAGE_INCOMPLETE`** for the protected route. Fix the session flow, verify canary identity/role and JSON API response, and re-run missed parts. Never count the final `200` as a successful preview.

### Exercise 4. CodeQL spots SQL concatenation, ZAP sees none

CodeQL flags a helper concatenating `keyword` into SQL text; ZAP gets `0 alerts` because all requests returned `404` before reaching the helper.

**Answer:** DAST lacks **sink reachability**. Inspect source/helper/sink and driver; if input-driven raw SQL concatenation is confirmed, classify **unsafe SQL construction in code** and fix early without forcing runtime exploitation. Never call the CodeQL alert a false positive just because ZAP missed the branch.

### Exercise 5. `500`s and system slowing down

After a batch of requests, the backend emits `500`s, readiness flaps, and queue lag grows. Someone suggests scanning harder to "collect full proof."

**Answer:** trigger the **stop/abort policy**—do not increase load. Save redacted timestamps, request IDs, and lab metrics; investigate, recover, and resume only after approval. `500`s/overload do not prove a specific injection class.

### Exercise 6. Design your own test matrix

Pick an endpoint you own and fill in:

```text
Route / method / Content-Type:
Role / tenant:
Schema + target field to evaluate:
Business fixture / workflow state:
Positive control:
Negative control:
Source -> service -> sink:
Evidence sink reached:
Authorized ZAP mode/check:
Stop condition / cleanup:
Coverage / confidence / owner:
```

The objective is **keeping all non-target parameters stable and valid**, so every response maps cleanly to a clear hypothesis.

## 17. Checklist when ZAP finds zero injection alerts

### Checking baseline requests

- [ ] Host/method/path fall within **authorized scope**?
- [ ] `Content-Type`, `Accept`, encoding, and request structure match contract?
- [ ] Required fields, enums, dates, and cross-field rules are valid?
- [ ] Positive control with real fixtures, right owner/state succeeded?
- [ ] Negative control behaves per contract without being confused with baseline?

### Checking security context

- [ ] Scanner uses the right user/role/tenant and active session?
- [ ] Auth canary and CSRF checks verified independently of HTTP `200`?
- [ ] Requests weren't caught by login redirects, WAF blocks, rate limits, caches, or mocks?
- [ ] Tested A/B authorization separately instead of inferring permissions from injection results?
- [ ] Required feature flags, workflow states, and queue/async prerequisites satisfied?

### Checking path to sink

- [ ] Followed **source → parser/validation → service → sink**?
- [ ] Evidence confirms the target branch/handler/sink executed?
- [ ] When varying one field, all remaining fields stayed within valid bounds?
- [ ] Oracle matches sink type: SQL binding, HTML DOM/context, process API, filesystem?
- [ ] Distinguished gate-level `400`/`422`/`404`/`409` from real sink responses?
- [ ] Correlated with Semgrep/CodeQL to verify dataflow and context-appropriate barriers?

### Checking conclusions and CI/CD

- [ ] ZAP History and test artifacts include commit, run ID, role, fixture, and method?
- [ ] Documented **unreached** routes/fields/states, not merely total requests/alerts?
- [ ] Health monitoring, stop policy, postflight fixture integrity, and cleanup in place?
- [ ] Never used "0 alerts" from a context-starved scan as proof of false positives?
- [ ] Findings marked **confirmed, needs review, false positive, not tested, or incomplete** with rationale?
- [ ] Confidence separated from severity and coverage, with owner and retest plan?
- [ ] HARs/logs/cookies/tokens protected and scrubbed per policy?
- [ ] Quality gate reports **INCOMPLETE** rather than `PASS` when baseline/sink reachability fails?

## 18. Conclusion: check preconditions before interpreting "0 alerts"

**DAST only speaks to runtime behaviors it actually reaches and exercises.** For injection testing, requests must match route, media type, session, permissions, schema, fixtures, and workflow state to reach the target branch/sink; only then can **context-appropriate** probes and oracles yield valid conclusions. Early rejections can prove validation or authorization works, yet **never prove downstream sinks are safe**.

The reliable sequence is **seed fixtures → positive/negative controls → verify sink reachability → run scoped DAST → monitor health → correlate Semgrep/CodeQL → triage with evidence → retest**. Whenever valid data or context is missing, report **INCOMPLETE COVERAGE** and fix the test plan instead of turning "0 injection alerts" into an unfounded safety guarantee. That discipline is the foundation of high-value input validation testing across DevSecOps and CI/CD.
