# Requiring Sufficient Coverage and Valid Authentication Before Accepting a Clean Report

## 1. Why "no alerts" does not mean "verified safe"

In a DevSecOps pipeline, results like **0 findings**, **0 alerts**, **PASS**, or "No vulnerabilities found" are easily misread as proof the system is secure. Yet a zero-alert output can arise from many causes:

- **Semgrep** scanned only a small directory, while the vulnerable controller lived in another module.
- **CodeQL** produced a report, yet extraction failed to capture a critical Java module.
- **OWASP ZAP** reached only the login page; every private API returned **401 Unauthorized** or redirected to login.
- The tool failed to parse the OpenAPI specification, failed to send requests to target operations, or hit an older deployed version.
- An active scan was forbidden for safety with no alternative check in place, yet the dashboard still showed green.
- The scan completed, yet **the required set of assets, roles, or test data was never defined**, leaving nobody sure how much of the application was actually evaluated.

**Core conclusion:** A clean report is meaningful only when **the scan is healthy, coverage is sufficient, and the test identity is valid**. Otherwise, it must be classified as **insufficient evidence**, not proof of zero vulnerabilities.

This lesson belongs to the **Quality Gates** chapter of the **DEVSECOPS_SAST_DAST** module. The module teaches how to distinguish **SAST** analyzing source code from **DAST** testing running applications; read and verify findings, handle false alerts, and integrate **Semgrep, CodeQL, and ZAP** into **CI/CD**. Here, the *quality gate* not only decides whether findings exceed thresholds—it decides **whether the result is trustworthy enough to support a merge, release, or completion notice**.

### 1.1. Learning objectives

After this lesson, you will be able to:

1. Explain why **zero findings do not prove zero vulnerabilities**, especially when scans lack coverage or authentication.
2. Define explicit denominators for **source/module, API operation, method, role, tenant, object, and workflow** coverage.
3. Design **positive authentication checks** proving the scanner uses the right test identity, scope, and session.
4. Distinguish **401/403 from insufficient privileges**, **302 to login**, **200 login page**, **200 error JSON**, and **200 valid business response**.
5. Establish separate quality gates for **scan health**, **coverage**, **authentication/session**, **findings**, and **cleanup**.
6. Author **policy thresholds, exclusion criteria, waivers, and BLOCKED/PARTIAL/FAIL statuses** without collapsing them into PASS.
7. Interpret **Semgrep, CodeQL, and ZAP** output according to what each tool can and cannot prove.
8. Integrate gate checks into CI/CD with **lab fixtures, secret isolation, fail-safe rules, and traceable reports**.

**Testing scope:** Examples apply strictly to **authorized staging/lab environments**, using dedicated test accounts, synthetic data, permitted actions, and cleanup workflows. Never use a quality gate as an excuse to scan production or unauthorized third-party systems.

## 2. Two propositions that must always remain separate

~~~text
Proposition A — Detection result:
  "No policy-violating finding appeared in what was actually executed."

Proposition B — Assurance prerequisite:
  "Required checks ran against the right source, right application,
   right roles/data, sufficient coverage, and completed validly."
~~~

Only when **B** is grounded may a team use **A** to reach a bounded decision, such as "PASS for this release candidate's gate." Even when both A and B hold, you still cannot conclude **the entire application is completely free of vulnerabilities**.

### 2.1. Table distinguishing "truly clean" from "falsely clean"

| Observation | Masked problem | Appropriate conclusion |
| --- | --- | --- |
| ZAP reports 0 alerts, but never logged into dashboard | Protected routes were never assessed | **AUTH_SETUP_FAIL / INSUFFICIENT_COVERAGE** |
| ZAP sees 500 HTTP responses, 490 are 401 | High request count without entering business logic | **PARTIAL / AUTH_FAILURE** |
| CodeQL shows 0 findings, DB has only 1/4 modules | SAST extraction missed source | **PARTIAL_SAST_COVERAGE** |
| Semgrep shows 0 alerts, ruleset failed to load | No valid detection occurred | **SCAN_FAILURE** |
| ZAP passive scan 0 alerts on `GET /health` | API mutations, authz, workflows untested | **LIMITED_COVERAGE**, not "full-system DAST pass" |
| Scanned right routes and identities, zero policy-violating findings | Evidence of scope and scan health exists | **GATE_PASS_WITH_SCOPE**, not an absolute guarantee |
| Sufficient scan found confirmed BOLA | Real vulnerability in tested case | **SECURITY_FAIL** despite passing coverage |
| DAST finished, stored-XSS fixture left uncleaned | Run did not finish safely | **CLEANUP_FAIL / HOLD** |

### 2.2. Avoiding two extremes

Do not **look solely at finding counts** and pass. Equally, do not demand an unmeasurable, ungrounded "100% of every branch, user, and input." A gate works when:

- Mandatory scope is **defined by an owned inventory**.
- **Transparent thresholds** exist for each coverage dimension.
- **Authentication controls** prove the scanner reaches business paths.
- **Approved exceptions** are explicit rather than hiding safety-excluded items.
- **Unmeasurable/unknown** cases are handled explicitly instead of filling in 0 or PASS.

## 3. Architecture of a trustworthy quality gate

A security gate should include at least five components rather than collapsing into a single tool boolean:

~~~mermaid
flowchart TD
    A["Sources: commit, artifact, deployment, inventory"] --> B["G1: Scan health & provenance"]
    B --> C{"G1 PASS?"}
    C -->|No| X["SCAN_FAILURE / PROVENANCE_MISMATCH"]
    C -->|Yes| D["G2: Coverage & exclusions"]
    D --> E{"G2 meets policy?"}
    E -->|No| Y["PARTIAL_COVERAGE / HOLD"]
    E -->|Yes| F["G3: Auth/session/role validity for DAST"]
    F --> G{"G3 PASS or valid NOT_APPLICABLE?"}
    G -->|No| Z["AUTH_SETUP_FAIL / HOLD"]
    G -->|Yes| H["G4: Findings, triage, waivers"]
    H --> I{"No unaccepted blockers?"}
    I -->|No| Q["SECURITY_FAIL / NEEDS_TRIAGE"]
    I -->|Yes| J["G5: Side effects & cleanup"]
    J --> K{"G5 PASS?"}
    K -->|No| R["CLEANUP_FAIL"]
    K -->|Yes| L["PASS within tested scope"]
~~~

**G3** may be marked **NOT_APPLICABLE** only for purely static SAST checks or a DAST check genuinely targeting public-only endpoints when policy requires no login. Never use NOT_APPLICABLE to dodge planned authenticated DAST requirements.

### 3.1. Meaning of the five layers

| Gate | Question | Minimum evidence |
| --- | --- | --- |
| **G1 — Scan health** | Did the scanner run with right config and finish? | Exit code, diagnostics, rule/query versions, parser/extraction, report parse |
| **G2 — Coverage** | Were required files/modules/APIs/roles/assets evaluated? | Inventory, numerator/denominator, exclusions, missed targets |
| **G3 — Authentication** | Is DAST testing with the right privileged identity and active session? | Positive business response, principal/role/tenant, per-workflow auth indicator |
| **G4 — Security findings** | Are there confirmed blockers, high-risk pending triage, or expired waivers? | Findings, severity, confidence, verification, owner, exception |
| **G5 — Cleanup/safety** | Were test actions and secrets handled safely? | Fixture manifest, teardown status, token revocation/handling, safety incidents |

G1/G2/G3 do not detect vulnerabilities directly. They verify **the preconditions for finding reports to be trustworthy**. Never convert failures in these layers into application security findings; report them accurately as **testing/infrastructure failures**.

### 3.2. Quality gate vs. security scan

A **security scan** generates observations. A **quality gate** applies policy to those observations alongside control data: identity, scope, health, cleanup, and approved exceptions. A gate must not read a line saying "0 critical findings" while ignoring the report section stating the tool scanned only 3 out of 40 operations.

## 4. Coverage requires denominators and evidence

**Coverage** answers: "Out of the target set requiring assessment, how much was verified against defined criteria?" No single coverage percentage suffices across SAST, DAST, and business logic.

### 4.1. Independent coverage dimensions

| Dimension | Denominator | Accepted numerator | Limitation |
| --- | --- | --- | --- |
| **SAST files** | Source files in supported scope/languages | Files actually parsed and analyzed validly | Successful parse does not prove every rule covers it |
| **SAST modules** | Modules/services required in scan | Modules with source/extraction in output | A large module may still be scanned only partially |
| **CodeQL extraction** | Build targets/sources needing extraction | Targets/sources captured validly | Build exit 0 does not guarantee a full CodeQL DB |
| **API operations** | Path+method pairs in approved contract | Operations executed against right target and contract | One request does not cover all inputs/roles |
| **Authenticated operations** | Operations in scope requiring login | Operations executed with verified identity | HTTP 200 might still be a login page |
| **Roles/scopes** | Roles/scopes required for testing per policy | Representative identities validly exercised | An admin token does not represent normal users |
| **Object/tenant** | Critical actor-object-tenant pairs | Positive/negative assertions succeeded | A 403 from an expired token does not prove authz |
| **Workflow** | Business sequences requiring verification | Sequences completed to expected state/behavior | Crawlers do not automatically walk multi-step flows |
| **Security control** | Mandatory security rules/test cases | Executed with assertions/evidence | Does not rule out other flaw classes |
| **Post-fix regression** | Paths/assets verified as affected | Paths/assets with deployed fix retested | PR merged ≠ fixed in runtime |

### 4.2. Formula using exact denominators

For a set **T** of mandatory targets and **V** of validly verified targets:

\[
\text{coverage} = \frac{|V \cap T|}{|T|} \times 100\%
\]

Count a target in **V** only when it **meets concrete success criteria**, such as a request reaching the business endpoint with a valid role and verifiable evidence. A request merely appearing in HTTP history does not count toward "authenticated business operation covered."

If **T is empty**, the ratio is **undefined/not applicable**—never default to 100%. When T is empty due to a broken inventory, return **BLOCKED/INVALID_INVENTORY**, not NOT_APPLICABLE.

### 4.3. Percentages must not be added or averaged

Never take a simple average of **90% source coverage**, **50% role coverage**, and **80% route coverage** to report "73% security coverage." Their **denominators and meanings differ**. A single untested multi-tenant data route can be a blocker despite low count. Report **each dimension separately** and evaluate **mandatory critical targets**.

## 5. Inventory as the contract between application owner and scanner

A DAST gate works only when it knows **which APIs/roles must be tested**. An inventory can be built from:

- **OpenAPI/Swagger** and actual deployed routes/controllers.
- GraphQL schemas, approved resolvers/operations, and GraphQL persisted queries where applicable.
- WebSocket handshake/subscription flows or gRPC service/method inventories when used.
- Browser journeys, test cases, and gateway/ingress route configs.
- Security scenarios from product owners: **login, logout, password reset, object ownership, export, admin, upload**.
- High-value assets and endpoints modified in a PR/release.

An incomplete spec cannot serve as a trustworthy denominator by itself. Reconcile specs against the **actual deployed route inventory** and record **unknown endpoints/spec drift**.

### 5.1. Example inventory model

~~~yaml
# Illustrative policy/inventory, NOT an executable ZAP format.
deployment:
  application: orders-api-lab
  environment: isolated-staging
  image_digest: recorded-by-ci
  approved_base_url: https://orders.staging.lab.example.test
required_operations:
  - id: ORDERS_READ_OWN
    method: GET
    path: /lab/orders/{id}
    required_identity: user-a-lab
    required_fixture: order-owned-by-a
    assertion: business-response-contains-own-order
  - id: ORDERS_DENY_OTHER
    method: GET
    path: /lab/orders/{id}
    required_identity: user-b-lab
    required_fixture: order-owned-by-a
    assertion: no-cross-user-disclosure
  - id: ADMIN_AUDIT
    method: GET
    path: /lab/admin/audit
    required_identity: admin-lab
    assertion: admin-data-synthetic-only
excluded_operations:
  - id: REAL_PAYMENT
    reason: prohibited-external-side-effect
  - id: REAL_EMAIL_SEND
    reason: must-use-fake-mail-sink
~~~

This is an educational example, not a production config. Each operation should list **asset owner, criticality, test permissions, expected responses, and cleanup rules** per process.

### 5.2. Freezing the denominator contract

Before a release gate, record:

~~~text
Inventory revision: approved-inventory-lab-17
Source build: commit abc123
Deployed image: digest sha256:... (recorded by CI)
Required operations: 40
Required auth roles: 4
Required actor-object-tenant tests: 12
Approved excluded operations: 5
Coverage threshold: per approved policy
~~~

If the inventory changes after a scan to "shrink the denominator" and pass the gate, results lose traceability. Inventory changes require **diffs, owners/reviewers, and audits**, especially when removing a privileged operation from the mandatory set.

## 6. Classifying the state of each scanned target

There is more than "scanned" and "unscanned." Use explicit states:

| State | Condition |
| --- | --- |
| **VERIFIED_EXECUTED** | Request/test ran on exact build/identity with required evidence/assertions |
| **OBSERVED_ONLY** | Traffic appeared, but identity or business behavior was not verified |
| **AUTH_FAILED** | Invalid token/login, login redirect, or wrong session |
| **FORBIDDEN_EXPECTED** | Negative test intentionally denied while positive control succeeded |
| **FORBIDDEN_UNEXPECTED** | Operation expected to succeed returned 403; possibly role/fixture/config error |
| **NOT_REACHED** | Crawler/scan never reached the operation |
| **SKIPPED_APPROVED** | Untested due to impact risk, with owner/expiry/alternative plan |
| **SKIPPED_UNAPPROVED** | Skipped unilaterally without approval |
| **TEST_SETUP_FAIL** | Incorrect environment, data, credentials, or proxy |
| **OUT_OF_SCOPE** | Not authorized for testing |

Subtle distinction: **403 is a good result** when a *negative authorization test* expects denial and a positive control proved valid access in the counterpart case. **403 is a gap** when the scanner attempts a route that should be permitted but the test identity lacks privileges.

### 6.1. Successful coverage must inspect assertions

~~~text
GET /lab/orders/own-id with token A
  HTTP status: 200
  Body: correct synthetic order A
  Principal/tenant: A confirmed
  Result: VERIFIED_EXECUTED (positive business path)

GET /lab/orders/own-id with expired token B
  HTTP status: 401
  Result: AUTH_FAILED (does not count as object-level authorization test)

GET /lab/orders/own-id with valid token B
  HTTP status: 403
  Positive control for B's own order: 200 and valid
  Result: VERIFIED_EXECUTED (negative authorization path)
~~~

Conclusions about **BOLA** also depend on resource-sharing policies and whether responses leak data or cause side effects. Never assume 403 always proves complete authorization safety.

## 7. Valid authentication: prove identity by behavior, not assumption

For authenticated DAST, configuring a cookie or Bearer token **does not automatically prove the scanner logged in successfully**. Tokens may be expired, wrong issuer, wrong audience, missing scopes, revoked, blocked by a proxy, or sent to the wrong hostname. A browser may hit the login page while the scanner thinks it reached target pages.

### 7.1. Four levels of authentication checks

| Level | How checked | Evidentiary value |
| --- | --- | --- |
| **A0 — Credential configured** | Token/cookie/test account configured | Proves only that credentials were supplied; **not** that access works |
| **A1 — Authentication succeeded** | Test issuer or app confirms identity/session | Proves valid principal under test conditions |
| **A2 — Intended authorization succeeded** | Right role/scope and permitted operation returns business response | Proves scanner genuinely reached protected logic |
| **A3 — Authorized negative controls succeeded** | Account B cannot read A's object; low role cannot reach admin | Verifies authorization behavior in defined cases |

These are **illustrative levels defined for this lesson**, not an official ZAP scale. A gate requiring **authenticated DAST** typically must reach at least **A1 and A2**, while A3 is essential when scope includes authorization checks.

### 7.2. How must successful login be detected?

For lab apps, pick **positive signals**:

- A **GET /lab/me** endpoint returning **subject ID, tenant ID, role/scope** of the expected test identity over TLS on the right build.
- A permitted protected business operation returning predetermined **synthetic data structures and codes**.
- A marker present only on authenticated pages alongside the right **account identity**—never merely matching the string "Logout" in arbitrary HTML.
- App logs or test instrumentation confirming requests reached the expected **authorization middleware and controller**.

**Negative** signals:

- Status **401**, login redirect, or HTML page containing a login form instead of business data.
- JSON containing **error: invalid_token, session_expired** even when HTTP status is 200.
- Browser showing an unresolved MFA prompt or insufficient-privilege screen.
- Request blocked by WAF/IdP before entering the application.

For ZAP, detection logic/authentication indicators must **match the session mechanism** and be tested with controls rather than relying on a simple regex matching any page.

### 7.3. Example positive and negative controls for login

~~~text
Positive (unexpired token A):
  GET /lab/me
  Expected:
    status=200
    subject=user-a-lab
    tenant=tenant-a
    scopes include orders:read

Negative (invalid token):
  GET /lab/me
  Expected:
    authentication rejected per API contract

Business positive:
  GET /lab/orders/order-owned-by-a with token A
  Expected:
    status=200, exact fixture owner A

Authorization negative:
  GET /lab/orders/order-owned-by-a with valid token B
  Expected:
    deny without any private A data
~~~

**Important:** A1 login checks do not replace A2. An unexpired token with `orders:read` may still lack `admin:read`, or hold the same scope for a different tenant. For APIs using mTLS, API keys, cookie sessions, or service accounts, pick **identity proof matching the mechanism** instead of forcing everything into `/me`.

## 8. 401, 403, 302, and "200 yet actually unauthenticated"

### 8.1. HTTP status alone is insufficient to conclude

| Observed response | Plausible explanations | What to verify |
| --- | --- | --- |
| **401 Unauthorized** | Missing/invalid token, expired, wrong audience, revoked | Token validity, issuer, audience, login indicator |
| **403 Forbidden** | Valid identity lacking perms, WAF/CSRF, or policy block | Positive control for same principal and route |
| **302/303 to /login** | Invalid session, flow requires login | Redirect target, cookies, post-redirect state |
| **200 HTML login form** | SSO/login page returns 200 instead of API data | Content-Type, login marker, app identity |
| **200 JSON error** | API omits proper error status; body shows error | Error schema, business assertion |
| **200 with exact synthetic data** | Likely reached business path successfully | Subject/tenant, object ownership, build, cache |
| **429 / CAPTCHA / WAF challenge** | Rate limit or automation control | Stop/adjust approved quota; never bypass unauthorizedly |
| **5xx** | App/proxy fault, scanner impact, or validation fail | Health, logs, correlation ID; stop if threshold breached |

Never use **status 200** as a proxy for "authenticated." In SPAs, protected paths may serve **index.html** for every route; the scanner sees 200 while loading only the frontend shell without calling data APIs. In SSO, redirects can lead to an **out-of-scope IdP**; never let crawlers follow arbitrary hosts without authorization.

### 8.2. Body assertion example

~~~json
{
  "subject": "user-a-lab",
  "tenant": "tenant-a",
  "roles": ["reader"],
  "scopes": ["orders:read"],
  "environment": "isolated-staging",
  "build": "lab-build-17"
}
~~~

This is only a **hypothetical response for a test endpoint provided by the system owner**. Real APIs may omit such endpoints or avoid exposing full claims. Do not add debug endpoints exposing tokens/secrets to production just to help scanners log in; use **protected fixtures/health instrumentation** or server-side staging evidence instead.

### 8.3. Checking tokens over time

A 40-minute scan can start with a valid token and end with an expired one. Preflighting only at minute zero leaves the tail unauthenticated:

~~~text
09:00  positive auth preflight: PASS
09:08  route A: business assertion PASS
09:26  token expires
09:29  route B: 401
09:34  route C: 302 -> login
09:40  scanner finished, alerts=0
~~~

Do not report pass for B/C. You must:

1. **Check auth indicators periodically** or whenever session-loss signals appear.
2. **Partition coverage by time/identity** and invalidate operations run without valid auth.
3. If a refresh flow is approved, use **short-lived test identities and controlled refresh**.
4. After re-authentication, **rerun only affected operations** in scope within budgets/quotas.
5. Never store real long-lived refresh tokens in pipelines to paper over expiry.

## 9. Verifying authentication by role, scope, tenant, and data

A common mistake: configuring ZAP with an **admin account** to scan every API, then concluding normal users cannot escalate privileges. Methodologically wrong: admins hold access normal users lack, so results omit **negative authorization cases**.

### 9.1. Principal and target matrix

| Test ID | Principal | Operation | Object/asset | Expectation |
| --- | --- | --- | --- | --- |
| AU-01 | User A, tenant A | `GET /lab/orders/A1` | A1 owned by A | 200 and A1 data |
| AU-02 | User B, tenant A | `GET /lab/orders/B1` | B1 owned by B | 200 and B1 data |
| AU-03 | User B, tenant A | `GET /lab/orders/A1` | A1 owned by A | Deny unless shared |
| AU-04 | User C, tenant B | `GET /lab/orders/A1` | A1 in tenant A | Cross-tenant deny |
| AU-05 | Admin lab, tenant A | `GET /lab/admin/audit` | Mock audit | Allowed per policy |
| AU-06 | User A | `GET /lab/admin/audit` | Mock audit | Deny |

**Auth coverage** must count **case/role/tenant combinations**, not only unique HTTP routes. The same `GET /lab/orders/{id}` may require positive and negative assertions to check BOLA/IDOR; calling it once as admin is not full authorization coverage.

### 9.2. Proof of valid role

For every role:

- Hold a **test token/credential** issued by the issuer/owner, unexpired and unrevoked.
- Have an **allowed positive control** proving the identity functions.
- Verify role/tenant via **claims, valid API responses, or test instrumentation** per policy.
- Include **negative controls** when tests check missing permissions.
- If using cookies + CSRF, keep test fixtures valid and unambiguous.
- If access depends on **mTLS/ABAC/policy service**, verify identity mapping and policy evaluation.

A **403 from a forged token** proves only rejection of invalid requests; it does not prove user/tenant authorization works properly.

### 9.3. Logging in across MFA, SSO, and specialized protocols

Never "bypass" MFA or scan using production accounts. Instead:

- Use **test realms/tenants and automation accounts** supplied by owners via approved mechanisms.
- Use a **test issuer** signing tokens with exact type/audience/scopes, or a test IdP for isolated staging.
- For OAuth/OIDC, separate **access tokens** from **ID tokens**; never use an ID token as a Bearer access token.
- For GraphQL, test **field/resolver authorization** even though operations share `POST /graphql`.
- For WebSockets, test **handshake, subscription, and message-level authorization**, not just the connection URL.
- For gRPC, test **service/method/metadata auth** with proper gateway/transport tests; never infer from HTTP GETs.

Every mechanism must respect **scope, tool limits, and architecture**—never "weaken production security" just so a scanner can log in.

## 10. API coverage: operation, request shape, and business workflow

### 10.1. Never treat path as the sole unit

A single URL:

~~~text
/lab/orders/{id}
~~~

may accept:

- **GET**: read order, ownership check.
- **PATCH**: update order, write permission.
- **DELETE**: delete order, impactful action forbidden without sandbox fixtures.

Counting "one path tested" hides **two untested methods**. Target inventories should key on **(service, environment, method, route, operationId)** plus **identity/tenant/object/data variants** as policy demands.

### 10.2. Testing GraphQL and non-REST APIs

For GraphQL:

~~~text
POST /graphql
  operation: query ownOrder
  operation: query anotherTenantOrder
  operation: mutation updateOrder
~~~

Counting **POST /graphql = 1** does not mean **queries/mutations/resolvers/fields** were tested. A REST gateway can also sit in front of gRPC or WebSocket services. If ZAP cannot execute protocol-specific tests, add **complementary tools or harnesses** and report untested scope.

### 10.3. Workflow coverage

Example:

~~~text
1. Log in as user-a-lab
2. GET /lab/me verifies principal
3. Create synthetic order A1 via fixture manager
4. GET /lab/orders/A1 as A: success
5. GET /lab/orders/A1 as B: deny
6. GET /lab/admin/audit as A: deny
7. Clean up A1 and verify removal from state/index
~~~

If the scanner stops after steps 1–2, **workflow coverage failed** even though login succeeded. If data is deleted before step 5, a 404 could reflect a **missing object** rather than object authorization; use **positive controls** ensuring fixtures exist during tests.

### 10.4. Partial coverage must explain its limits

A proper reporting table:

| Item | Illustrative count | Interpretation |
| --- | ---: | --- |
| Operations in scope | 80 | Owner-approved denominator |
| Authenticated business operations passing assertions | 52 | Valid numerator |
| Excluded for side effects per policy | 10 | Excluded, with alternative plan |
| Blocked by auth/fixture | 12 | Blocked, never counted as pass |
| Unreached by crawler/discovery | 6 | Not reached, needs additional tests |

That yields **52/80 = 65%** against the broad denominator; if policy defines a metric over **eligible operations** excluding the 10 approved exceptions, you may report **52/70 ≈ 74.3%**, provided you **display the 10 exclusions, reasons, owners, and the 18 unmet items alongside it** without silently altering denominators.

## 11. SAST coverage and forms of "empty scans" in Semgrep/CodeQL

DAST requires authentication; SAST does not. Yet SAST has its own validity prerequisites.

### 11.1. Semgrep: file/module/rule coverage

Record:

- **Repository commit**, branch, ruleset, and Semgrep version.
- **Expected files/modules** vs. files actually scanned.
- Configured **excludes/ignores** and **parse-failed/skipped** files.
- Languages supported by rules and whether file types have matching analyzers.
- Whether rulesets loaded cleanly, rules were disabled, or config URLs failed.
- If CI scans only **changed lines/files**, record explicit blind spots.

A command like:

~~~bash
semgrep scan --config security-rules/ --json --output semgrep-report.json .
~~~

is only an **example** when the repo has an approved ruleset folder. It does not prove every file was scanned, and a JSON file with **0 results** does not equal a complete scan. Pipelines must inspect **exit codes, diagnostics, analyzer coverage, and skipped files** for your Semgrep version.

### 11.2. CodeQL: extraction precedes results

For CodeQL, verify:

- **Database created for exact repository, language, build command, and dependency graph.**
- Which **modules/sources** were actually extracted.
- Whether a build succeeded yet captured **zero compiled units** in compiled languages.
- Whether queries/suites/model versions ran cleanly and reports parsed properly.
- Whether reflection, custom frameworks, or unmodeled boundaries require supplemental tests.

A CodeQL SARIF containing **0 results** states only that queries **did not match within what was analyzed**. If code holding admin routes never entered the database, that is a **coverage gap**—never mask it behind "CodeQL succeeded."

### 11.3. Source coverage ≠ test line coverage

| Concept | Meaning | Do not confuse with |
| --- | --- | --- |
| SAST scanned file/module coverage | Files/modules processed by analyzer | Covering all dangerous data flows |
| CodeQL extraction coverage | Source/build targets captured in DB | Every query supporting custom frameworks |
| Test line/branch coverage | Lines/branches executed by tests | Tests having proper security assertions |
| DAST operation coverage | API operations invoked and checked | All inputs/roles/tenants |
| Security property coverage | Verifying guards/input/crypto/authz per contract | All unknown attack vectors |

A unit test achieving 100% line coverage on a controller without ever calling the endpoint as user B **does not prove** object authorization. Conversely, an SAST rule finding source/sink does not prove runtime exploitability; triage paths properly.

## 12. Baselines, thresholds, and mandatory sets

### 12.1. No single 80% threshold fits all applications

One policy may require **100% of critical authenticated operations tested** while permitting some low-risk read-only routes untested with a deadline. Another may demand **all security-sensitive modules extracted** while periodic full scans add more modules. Thresholds must:

1. Bind to **explicit denominators and coverage definitions**.
2. Carry **asset owner and reviewer** approval.
3. Distinguish **required critical items** from aggregate percentages.
4. Provide governed **exception/exclusion** workflows.
5. **Fail** when unmeasurable.
6. Update when **new routes/roles/modules** appear.

Never replace this with "scan as much as possible" lacking a list of critical targets that must complete.

### 12.2. Combining percentage thresholds with a critical set

A better gate than a single number:

~~~text
All critical assets/operations:
  MUST be verified (or have approved alternative/exception).

Eligible overall operation coverage:
  MUST exceed policy threshold.

Authentication checks:
  MUST pass for every required DAST identity.

SAST required modules:
  MUST have valid extraction/analysis.

Security findings:
  MUST satisfy confirmed blocker and triage/waiver policy.

Cleanup:
  MUST be verified for destructive/stateful tests.
~~~

If **99/100 operations** are tested, yet the one missing operation is **`GET /lab/admin/audit`** holding sensitive data, the gate may have to HOLD despite 99%. Good policy never lets averages mask a missing critical item.

### 12.3. Finding baselines differ from coverage baselines

- **Finding baseline:** Known issues, statuses, and waivers used to spot new alerts.
- **Coverage baseline:** Modules, endpoints, and roles tested in a prior build.
- **Inventory baseline:** Assets/operations expected to be tested in the current release.

If a PR drops module coverage from **95% to 60%** while findings stay 0, the gate must detect a **coverage regression** rather than calling it a security improvement. If new rules add findings, that may reflect **stronger analysis capability**, not automatically new code bugs.

## 13. Defining "clean" at report and release-decision levels

### 13.1. Two styles of reports

~~~text
Raw scanner report:
  ZAP alerts = 0

Validated security gate report:
  Scanner health: PASS
  Deployment identity: PASS
  Required auth identities: PASS
  Required operation coverage: PASS
  Required role/tenant tests: PASS
  Findings policy: PASS (no unaccepted blockers)
  Exclusions: 2, owner-approved, documented
  Cleanup: PASS
  Final decision: PASS_WITH_DOCUMENTED_SCOPE
~~~

A **raw scanner report** cannot prove all conditions in the second report by itself. Aggregation comes from **orchestrators, test harnesses, inventory services, and issue trackers**.

### 13.2. Never turn missing data into default values

| Field | When metric missing | Gate behavior |
| --- | --- | --- |
| Required operations count | UNKNOWN | Never default to 0 or 100% |
| Auth indicator | NOT_CONFIGURED | Never pass authenticated DAST |
| Expected modules | MISSING | Never pass full scan on a partial report |
| Cleanup evidence | NOT_AVAILABLE | HOLD runs with stateful tests |
| Findings severity | UNKNOWN | Route to triage; never infer Low |
| Scanner exit code | NOT_COLLECTED | Do not confirm tool health |

**UNKNOWN ≠ 0; NOT_RUN ≠ PASS; EXCLUDED ≠ VERIFIED.** Preserve these states as first-class data rather than hiding them behind green booleans.

## 14. Scan health: proving the tool actually worked

"Tool exit code = 0" is necessary in many workflows, but insufficient. A program can exit cleanly without loading rules, processing files, reaching APIs, or while reading a stale cached report.

### 14.1. General checklist

| Check | Failure example | Appropriate response |
| --- | --- | --- |
| **Right commit/build** | SAST on new commit, DAST on old image | PROVENANCE_MISMATCH |
| **Right rule/query version** | Query pack failed to load or disabled | SCAN_CONFIG_FAILURE |
| **Right target** | Env var points host to wrong preview | INVALID_TARGET / BLOCKED |
| **Scan data present** | Report has 0 findings array, logs show parse fail | SCAN_FAILURE |
| **No missing required modules** | CodeQL extracted only 2/3 modules | PARTIAL_COVERAGE |
| **No auth failures** | ZAP redirects everything to `/login` | AUTH_SETUP_FAIL |
| **No excessive network errors** | Heavy timeouts / WAF challenges | INCOMPLETE_SCAN |
| **Tool limitations disclosed** | GraphQL mutations never ran | PARTIAL_COVERAGE, alternative tests |
| **Report parseable and valid** | SARIF/JSON truncated | INVALID_REPORT |
| **Data cleaned up** | Test comments remain in search index | CLEANUP_FAIL |

### 14.2. Separating infrastructure faults from application bugs

Suppose a DAST request returns 503. Causes may include:

- Staging app not ready or test DB down.
- Load balancer/proxy/WAF blocking scanner requests.
- Active scan exceeding request budget.
- Genuine application validation failure.

Do not rush to assign **High vulnerability severity** solely from 503, nor ignore every 503 as a tool glitch. Use **health checks, authorized logs, correlation IDs, control requests, timestamps, and quotas** to classify. Once stop conditions trip, prioritize **halting the scan**, checking health, and protecting the environment before further probing.

### 14.3. Negative tests for the scan-health gate itself

Test the quality gate with intentional faults inside a **pipeline lab**:

1. Supply a nonexistent ruleset path → expect **SCAN_FAILURE**.
2. Stop the target test service → expect **TARGET_UNAVAILABLE**.
3. Use an expired token → expect **AUTH_SETUP_FAIL**.
4. Delete an operation from inventory unapproved → expect **INVALID_INVENTORY or coverage regression**.
5. Supply a truncated JSON report → expect **INVALID_REPORT**.
6. Make all requests return 401 → expect clean-report rejection.

These verify **gate mechanics**, not app bugs. Run them in an **isolated test harness**, never breaking production infrastructure to test the gate.

## 15. Authentication preflight before launching ZAP or API DAST

### 15.1. Check sequence

~~~mermaid
sequenceDiagram
    autonumber
    participant CI as CI Orchestrator
    participant IDP as Lab identity provider
    participant APP as Staging API
    participant ZAP as ZAP / DAST client
    CI->>APP: GET /health/ready and deployment metadata
    APP-->>CI: Ready + expected build identity
    CI->>IDP: Request scoped test token (owner-approved)
    IDP-->>CI: Short-lived token for user-a-lab
    CI->>APP: GET /lab/me with test identity
    APP-->>CI: Exact subject/tenant/scopes
    CI->>APP: GET /lab/orders/A1 with token A
    APP-->>CI: Expected synthetic fixture A1
    CI->>ZAP: Start only scoped authenticated scan
    loop Periodic auth assurance
        ZAP->>APP: Approved business request
        APP-->>ZAP: Business response / auth failure
        ZAP-->>CI: Coverage + authenticated status signal
    end
    CI->>CI: Validate outcomes, cleanup and gate policy
~~~

The diagram omits fixture seeding or browser SSO cookie flows; systems lacking `/lab/me` can select **another owner-approved signal** providing proof of identity and business response.

### 15.2. Proper preflight must avoid real side effects

Even a read endpoint can cause side effects if misimplemented; therefore:

- Pick owner-confirmed **GET/HEAD health and read-only business routes**.
- If fixture creation is required, use a **dedicated fixture API** and synthetic database with teardown.
- Never place real orders, transfer funds, or send real emails to "verify login."
- Cap request rates; never run bulk login attempts or brute force.
- Never follow OAuth/SSO redirects to unauthorized external hosts.

### 15.3. Sessions can expire mid-scan

For cookie sessions, scanners may hit:

- Cookies not saved or bound to wrong path/domain.
- Changing CSRF tokens not refreshed by forms/scripts.
- Sessions invalidated by concurrent logins from another job.
- Periodic MFA/re-auth challenges.
- Expired API tokens or altered roles/scopes.

**Check continuously or periodically**, not only at scan start. When anomalies appear, record **the last timestamp identity was confirmed valid** and mark subsequent requests **untrusted coverage** until re-verified.

### 15.4. Auth assurance is more than one regex

Suppose an app displays "Welcome, user-a-lab." The login page might also display "Welcome back, user-a-lab" before creating a session. A regex matching "Welcome" creates a **false login signal**.

A solid indicator combines:

1. Matching **status/Content-Type/response schema**.
2. Principal/tenant from **trusted test identity source**.
3. A **business-only resource/fixture** absent from login pages.
4. Negative control when credentials are revoked or expired.
5. Comparing **request URL, redirect chain, and final destination** against an allowlist.

## 16. Distinguishing ZAP Context, Authentication, Session, and User

ZAP models **Contexts**, **Authentication** methods, **Session** handling, **Users**, and scope. UI labels, automation jobs, and APIs vary by version or add-ons, yet functionally:

| Component | Role | Misconfiguration producing fake clean reports |
| --- | --- | --- |
| **Context/scope** | Which hosts/URLs belong to the test | Accidentally excluding protected APIs |
| **Authentication method** | How ZAP logs in / maintains identity | Login flow never runs or wrong token |
| **Session handling** | Cookie/header/re-auth state | Token applied only to first request, expires mid-scan |
| **User definition** | User/password/test identities per role | Anonymous only or missing required roles |
| **Logged-in indicator** | Signal of active valid session | Regex matches login page or error screen |
| **Logged-out indicator** | Detects lost authentication | Misses redirects or JSON expired-token payloads |
| **Spider/API import** | Discovers and calls endpoints | Sees only login/health routes |
| **Active scan policy** | Which rules hit which targets | Disabled all active rules yet reports "scan done" |

**Never assume checking "authenticated scan" in a UI proves every request carries the right account.** Use an **external auth smoke test** or dedicated assertions, reconciling each scan phase against server/client evidence.

### 16.1. REST APIs with Authorization headers

Watch for:

- Bearer tokens injected via scripts/headers only for allowlisted URLs.
- Right token type: **access token**, never confused with an ID token.
- Audience, issuer, expiry, and scopes matching the endpoint.
- Never leaking `Authorization` headers across off-host redirects.
- Never writing real bearer tokens into reports or snapshots.
- When testing multiple roles, avoid accidentally reusing one token so "A vs. B" really runs as A twice.

### 16.2. Web forms, SSO, and browser-based flows

For browsers:

- Successful login may depend on **CSRF tokens, SameSite cookies, local storage, or SSO redirects**.
- SPAs may need JS execution to call APIs after loading the HTML shell.
- Proxy TLS interception uses test CAs; never infer origin certificate validity from the browser proxy lock icon.
- Third-party IdP login flows are tested strictly within authorized scope; never widen scope unilaterally.
- If MFA is mandatory, use **owner-approved test identities/flows**; never bypass production MFA.

## 17. Authentication and authorization verification matrix

"Login worked" proves only **Authentication**. Confirming an API blocks unauthorized access also requires **Authorization**.

| Test | Input/identity | Expectation | PASS when |
| --- | --- | --- | --- |
| L1 | Unexpired token A | `/me` returns A | Exact principal/tenant/scopes |
| L2 | No token | Reject per contract | No private business data |
| L3 | Expired token from test issuer | Reject per contract | No data leak, no state change |
| L4 | Wrong-audience token | Reject | Rejects wrong token type/audience |
| P1 | User A reads A1 | Allow | Right fixture data, right build |
| P2 | User B reads B1 | Allow | Proves B's token works |
| N1 | User B reads A1 | Deny unless shared | No private data or side effects |
| N2 | User C tenant B reads A1 tenant A | Deny | No cross-tenant leak |
| N3 | User A calls admin audit | Deny | No audit data |
| P3 | Admin lab calls admin audit | Allow | Exact fixture and privileges |
| S1 | Token A mid-way through long scan | Still valid or session loss detected | Continuous auth check per policy |

**Never run negative tests with unvalidated fake tokens** and label them BOLA testing; you need **valid token B plus positive controls**. When expecting denial, error codes depend on contracts, while **data exposure and state mutations** are the mandatory properties to assert.

### 17.1. Conditions for excluding items from the denominator

An operation may be excluded when:

- Testing is not authorized in the current environment.
- It risks **payments, deletions, emails, or calling real partners** without a sandbox.
- The protocol requires unintegrated tools.
- The owner confirms decommissioning with an explicit decision.

However, exclusions require **reason, owner, expiry, reopen criteria, and compensating checks**, especially for critical items. Never switch **SKIPPED** to **VERIFIED** just because safety prevented active scanning.

## 18. Expressing gate policy as a data contract

Instead of "if no Highs, pass," design an **outcome contract**:

~~~yaml
# Illustrative internal policy, NOT executable ZAP/CI config.
quality_gate:
  scope:
    application: orders-api-lab
    environment: isolated-staging
    inventory_revision: approved-lab-inventory-17
    require_exact_deployment_identity: true
  scan_health:
    require_all_mandatory_jobs_complete: true
    require_parseable_reports: true
    fail_on_scanner_error: true
    require_ruleset_query_pack_versions: true
  sast:
    required_modules:
      - orders-api
      - shared-auth
    require_no_unapproved_skips: true
    fail_if_required_extraction_missing: true
  dast:
    authentication_required: true
    required_identities:
      - user-a-lab
      - user-b-lab
      - admin-lab
    require_positive_authentication_controls: true
    require_identity_recheck_during_scan: true
    require_critical_operations_verified: true
    minimum_eligible_operation_coverage_percent: 90
    require_authz_negative_cases: true
  findings:
    fail_on_confirmed_unaccepted_blockers: true
    hold_high_impact_unverified_alerts_when_policy_requires: true
    require_false_positive_review: true
    require_risk_acceptance_approval_and_expiry: true
  safety:
    require_approved_target_allowlist: true
    require_cleanup_for_stateful_tests: true
    no_external_side_effects: true
  reporting:
    include_denominators_and_exclusions: true
    include_failed_and_unreached_items: true
    prohibit_clean_status_if_health_or_auth_unknown: true
~~~

**90% is only an illustrative threshold**, not a universal standard. Real policies must also define:

- Does "eligible" include or exclude specific excluded operations?
- Do critical operations permit waivers or require alternative tests?
- How many **role/tenant combinations** must be tested?
- When a requirement did not run, does the gate return **HOLD**, **FAIL**, or **NOT_APPLICABLE**?
- Who approves exceptions, how do they expire, and who is the release owner?

### 18.1. Approval authority

Never let PRs or scanned apps modify policy to drop failing tests. Store **policies/rulesets/inventories in protected sources** with code ownership, reviews, and audits. If policy changes alongside code, ensure a **trusted evaluator** validates both logic and policy edits.

### 18.2. SAST-only gates still need coverage despite requiring no login

If a workflow runs only **Semgrep/CodeQL on PRs**, authentication is **justifiably N/A**, yet you must still check:

1. Full code/ruleset/extraction coverage.
2. Exact commit SHA.
3. Findings policy/baseline applied.
4. Parsed reports with diagnostics.

Do not enforce DAST login where the app isn't deployed, yet never call a SAST-only job "completed runtime application testing" in release reports.

## 19. Gate decision engine: fail-safe principles

### 19.1. Pseudocode solely to illustrate order

~~~python
# Illustrative PSEUDOCODE, not a runnable CI script.
def decide_release_gate(result, policy):
    if not result.target_and_build_identity_valid:
        return "PROVENANCE_MISMATCH"
    if not result.required_scanners_completed:
        return "SCAN_FAILURE"
    if not result.reports_parseable:
        return "INVALID_REPORT"
    if not result.required_sast_modules_extracted:
        return "PARTIAL_SAST_COVERAGE"
    if not result.inventory_approved_and_current:
        return "INVALID_INVENTORY"
    if not result.dast_authenticity_verified:
        return "AUTH_SETUP_FAIL"
    if not result.required_critical_operations_verified:
        return "PARTIAL_CRITICAL_COVERAGE"
    if result.eligible_operation_coverage is None:
        return "UNKNOWN_COVERAGE"
    if result.eligible_operation_coverage < policy.min_coverage:
        return "PARTIAL_COVERAGE"
    if result.has_unaccepted_confirmed_blocker:
        return "SECURITY_FAIL"
    if result.has_pending_alert_requiring_hold:
        return "NEEDS_TRIAGE"
    if result.stateful_tests_run and not result.cleanup_verified:
        return "CLEANUP_FAIL"
    return "PASS_WITH_DOCUMENTED_SCOPE"
~~~

Field names represent **a responsibility model**, not Semgrep/CodeQL/ZAP interfaces. Real implementations distinguish **missing/null/false**, handle file-read errors, and authenticate data sources/permissions.

**Note on precedence:** If multiple faults occur together (e.g., incomplete coverage **and** a confirmed BOLA), do not return one string and **drop the security failure evidence**. Real systems collect **all blockers**, then derive an **overall status** per policy:

~~~text
Overall gate: FAIL/HOLD
Blocking reasons:
  - AUTH_SETUP_FAIL: moderator identity missing
  - PARTIAL_COVERAGE: 3 critical operations not reached
  - SECURITY_FAIL: confirmed cross-tenant access in Orders
  - CLEANUP_FAIL: one fixture remains in index
~~~

### 19.2. Four-valued logic beats booleans when data is incomplete

For every requirement, use:

- **PASS:** Evidence meets requirement.
- **FAIL:** Evidence proves violation.
- **UNKNOWN/BLOCKED:** Insufficient evidence or tool/fixture error.
- **NOT_APPLICABLE:** Policy confirms requirement does not apply, with approved rationale.

Never force UNKNOWN into PASS. Never mark NOT_APPLICABLE as PASS when it merely marks an unexecuted job that should have run.

### 19.3. Preventing "fail-open from parser error"

A common failure pattern:

~~~text
Security scanner exited with error.
Report file not created.
Aggregator sees empty list [].
Gate checks: len(findings) == 0.
Result: PASS.
~~~

**The bug is that the aggregator equated "no report" with "valid report with 0 findings."** Output contracts require **scanCompleted=true, reportValidated=true, analysisCoverageVerified=true** before counting findings. If any value is missing, **never null-coalesce to an empty array** to pass the gate.

## 20. An auditable aggregate report

### 20.1. Conceptual JSON

~~~json
{
  "runId": "security-gate-lab-17",
  "sourceCommit": "abc123-lab",
  "deploymentId": "staging-lab-17",
  "inventoryRevision": "approved-lab-inventory-17",
  "scanHealth": {
    "semgrep": "PASS",
    "codeql": "PASS",
    "zap": "PASS"
  },
  "coverage": {
    "requiredSastModules": 3,
    "verifiedSastModules": 3,
    "approvedDastOperations": 80,
    "authenticatedBusinessOperations": 72,
    "criticalOperationsRequired": 12,
    "criticalOperationsVerified": 12,
    "excludedOperations": 4,
    "notReachedOperations": 4
  },
  "authentication": {
    "requiredIdentities": 3,
    "verifiedIdentities": 3,
    "sessionContinuity": "PASS"
  },
  "findings": {
    "rawAlerts": 2,
    "confirmedUnacceptedBlockers": 0,
    "pendingPolicyHold": 0
  },
  "safety": {
    "testDataCleanup": "PASS",
    "testCredentialRevocation": "PASS"
  },
  "gate": {
    "decision": "PASS_WITH_DOCUMENTED_SCOPE",
    "reason": "Required controls and approved policy thresholds passed"
  }
}
~~~

This is a **hypothetical report**, not a native tool JSON schema. Retain **traceable detailed lists** (module IDs, operation IDs, role/tenant IDs, omissions) alongside totals. Having two raw alerts with zero blockers is possible if triaged or below gate policy; never infer FP unless the report records disposition.

### 20.2. Report for release approvers

A concise summary should contain:

| Section | Mandatory details |
| --- | --- |
| **Asset & deployment** | Service, environment, commit, image digest, deployment ID |
| **Applied policy** | Gate policy version, inventory revision, owner, timestamp |
| **Scan health** | Scanner status, rule/query versions, errors/skips |
| **SAST coverage** | Expected vs. actual modules/files/languages |
| **DAST auth** | Verified identities, session continuity, roles/tenants |
| **DAST coverage** | Operations/critical workflows, passed/blocked/excluded |
| **Findings** | New/confirmed/pending/FP/accepted risk per policy |
| **Safety & cleanup** | Scope limits, side effects, fixture cleanup |
| **Decision** | PASS/FAIL/HOLD with all reasons and authorized signer |

Never publish tokens, cookies, passwords, private keys, or sensitive data copies inside reports. Keep **redacted evidence references** under ACLs and retention policies instead.

## 21. Coverage exceptions and false positives need lifecycles

Not every operation can be active-scanned immediately. Endpoints like `DELETE /shared-users`, `POST /payments`, `POST /send-email`, or external integrations risk out-of-scope impact. Proper practice is **neither scanning recklessly** nor **marking them tested**.

### 21.1. Classifying exceptions

| Exception type | When appropriate | Evidence/governance |
| --- | --- | --- |
| **Safety exclusion** | Endpoint triggers payments, deletions, or external side effects | Owner, rationale, mock/sandbox alternative test plan |
| **Protocol/tool limitation** | ZAP lacks workflow or protocol support | Uncovered scope, replacement tool, integration timeline |
| **Environment constraint** | Staging lacks dependencies needed to run | Blocker, owner, completion timeline |
| **Risk acceptance** | Real issue accepted temporarily | Authorized risk owner, scope, expiry |
| **False positive suppression** | Rule hypothesis proven false | Code/behavior evidence, reviewer, rule/path scope |
| **Temporary coverage waiver** | Time-bound skip of non-critical test for infra work | Approval, deadline, expiry conditions |

**Safety exclusions are not vulnerability false positives.** Risk acceptance does not mean "fixed." Coverage waivers do not prove an operation was tested. Keep them in **separate fields and workflows**.

### 21.2. Valid exception template

~~~yaml
# Internal record description, not a standard CI/ZAP schema.
exception:
  id: EX-LAB-014
  scope:
    application: orders-api-lab
    environment: isolated-staging
    operation: POST /lab/payment-capture
  kind: SAFETY_EXCLUSION
  reason: No approved non-billable payment sandbox in this run
  alternative_check: contract test with fake payment gateway
  owner: payments-lab-team
  reviewer: appsec-lab
  expires_or_review_due: required-by-policy
  treatment: EXCLUDED_NOT_TESTED
~~~

Never delete the operation from the inventory, never add it to the numerator, and never treat `EXCLUDED_NOT_TESTED` as PASS. If the operation is critical, policy may demand a **valid alternative test before release** rather than a mere waiver.

### 21.3. False positive is a finding disposition, not a scan-health repair

A ZAP alert for a missing header may be an FP after verifying on the exact route/edge that a reverse proxy injects it; an SAST rule matching an unsafe API call may live only in undeployed test fixtures. Require reviewer/evidence before suppression.

However, **ZAP failing to log in** is not a false positive for every absent finding. Never fix scan health by "ignoring auth errors" or marking untested operations as false positives.

## 22. Real-world CI/CD: gate checks must depend on evidence, not exit codes alone

### 22.1. Job model

~~~mermaid
flowchart TD
    A["PR/release commit"] --> S["Semgrep scan and scan-health"]
    A --> C["CodeQL extraction and analysis"]
    A --> B["Build immutable artifact"]
    B --> D["Deploy isolated staging"]
    D --> P["Approved inventory + auth/fixture preflight"]
    P --> Z["ZAP passive/targeted active + API logic tests"]
    Z --> U["Cleanup + coverage/evidence report"]
    S --> G["Trusted quality-gate evaluator"]
    C --> G
    U --> G
    G --> R{"All required gates met?"}
    R -->|Yes| OK["PASS_WITH_DOCUMENTED_SCOPE"]
    R -->|No| NG["FAIL/HOLD with all reasons"]
~~~

### 22.2. Permissions and data flow

- **Scanner jobs** read source or reach approved targets only.
- **DAST runners** use short-lived test identities, bounded scope/egress, and no production secrets.
- **Trusted gate evaluator** consumes artifacts from exact **run/commit/deployment**, verifying report integrity and policy revision.
- **Issue tracker/risk owner** decides waivers; PR code never self-approves exceptions.
- **Report publisher** reads redacted summaries without needing raw tokens/cookies.

Fork PRs are **untrusted input**; never grant high privileges/secrets to jobs running PR code, and never allow PRs to edit inventory/gate policy to pass themselves. For PR previews/DAST, enforce isolation and approved privileges.

### 22.3. Conceptual dependency YAML, not a runnable workflow

~~~yaml
# PSEUDOCODE: describes dependency graph, not GitHub Actions/GitLab CI.
security_pipeline:
  on: [pull_request, release_candidate, staging_deployed]
  jobs:
    sast:
      includes: [semgrep, codeql_when_supported]
      produces: [findings, diagnostics, analyzed_source_inventory]
    build:
      produces: [commit, image_digest]
    staging:
      requires: [build]
      produces: [deployment_id, approved_target]
    authenticated_dast:
      requires: [staging]
      preflight:
        - exact_build
        - principal_role_tenant_verified
        - synthetic_business_positive_control
      produces:
        - zap_report
        - authenticated_operations
        - role_tenant_assertions
        - cleanup_manifest
    quality_gate:
      requires: [sast, build, authenticated_dast]
      checks:
        - scanner_health_and_provenance
        - approved_inventory_and_coverage
        - valid_authentication_continuity
        - findings_and_exceptions
        - cleanup_and_safety
      forbid_pass_on_missing_evidence: true
~~~

**This is conceptual YAML, not directly executable.** Real systems must choose platform-specific **tool versions, runner permissions, job exit policies, parsers, secret management, and APIs**. Never ship this pattern to production without engineering design, testing, and review.

### 22.4. Rerunning only the coverage lost mid-scan

Suppose session loss happened at 10:20:

~~~text
09:50–10:19: routes A–F have valid auth evidence
10:20–10:29: routes G–K receive login redirects
10:30: scanner receives a fresh valid lab session
10:31–10:37: routes G–K rerun and pass business assertions
~~~

Count G–K toward coverage only after rerun evidence arrives, and only if the rerun method is **approved, safe, and within quota**. If rerunning fails, report those routes **BLOCKED** rather than copying PASS from A–F.

## 23. Protecting authentication secrets and evidence data

Auth checks touch **access tokens, session cookies, client certificates, test accounts, and request bodies**. Even for lab data, governance matters:

1. Issue **short-lived, least-scoped test tokens** restricted to approved targets.
2. Store via **CI secret manager/approved vault**, never hardcoding in Markdown, scripts, or repos.
3. Keep **role A/B/admin** in separate identities rather than sharing one admin token.
4. Never upload raw requests with **Authorization, Cookie, or PII** into public artifacts.
5. Redact **before uploading**, not merely masking in the dashboard UI.
6. Log **test subject IDs** instead of token/secret values.
7. Restrict **network egress** and block off-scope redirects so credentials never leak externally.
8. Revoke/clean up per plan; never keep real long-lived refresh tokens.
9. With mTLS, never put **private keys/client keystores** in scanner reports.
10. Enforce retention, ACLs, and incident response if logs accidentally capture secrets.

### 23.1. Example of proper evidence logging

~~~text
NOT OK:
  Authorization: Bearer eyJ...<real-token>
  Cookie: session=<real-session>
  Response: <real-customer-personal-data>

OK:
  Identity reference: user-b-lab
  Token status: valid for orders:read at test time
  Request: GET /lab/orders/A1
  Authorization: <redacted>
  Cookie: <redacted>
  Response assertion: no private fields belonging to user A
  Evidence reference: restricted-internal-run-17
~~~

Even a "clean" report can leak secrets if it captures raw requests/responses across the scan; quality gates must govern **testing security**, not only finding counts.

## 24. Correlation with finding lifecycle and triage priority

### 24.1. Three independent fields of a finding

| Field | Answers | Example |
| --- | --- | --- |
| **Severity/Risk** | Potential impact in evaluated context? | High |
| **Confidence/Precision** | How reliable is the tool's evidence? | Medium |
| **Verification** | What has been proven? | Needs verification |

Never treat **High severity** from Semgrep/CodeQL/ZAP as **confirmed**. Never treat **High confidence** as proof of high impact. And **0 findings** never substitutes for verifying **scan coverage**.

### 24.2. Quality gates should accept unverified states

| Scenario | Gate action under illustrative policy |
| --- | --- |
| Confirmed critical issue on key asset | SECURITY_FAIL |
| New High severity with low confidence, untested | NEEDS_TRIAGE/HOLD if policy requires |
| Confirmed Medium cross-tenant BOLA with impact higher than metadata | Reassess priority; potentially SECURITY_FAIL |
| FP finding with evidence/reviewer | Do not force fixing false hypothesis; narrow suppression |
| Confirmed issue with active risk acceptance | Record accepted risk; never convert to false positive |
| Scanner found nothing while auth invalid | AUTH_SETUP_FAIL; never treat as "clean" |
| Fixed code not deployed to all assets | FIX_PENDING_VERIFY; do not close issue |

Thresholds/holds are **organizational decisions**, not tool defaults. Separate **release decision** from **finding disposition** so neither overwrites the other.

### 24.3. Merging duplicate alerts while preserving tested paths

One bug in a shared query builder can emit:

~~~text
Semgrep: raw alert in QueryBuilder.java
CodeQL: source A -> QueryBuilder sink
CodeQL: source B -> QueryBuilder sink
ZAP: observation at /lab/orders/search
~~~

Group under one **canonical root-cause issue**, while preserving:

- **Source→sink traces** and callers A/B.
- **Endpoint/role/tenant** per DAST case.
- **Affected assets** and owners.
- **Verification status** per occurrence.
- **Regression tests** post-fix per service.

Testing only Orders without Reports means clean Orders DAST **does not grant Reports coverage**. A sound quality gate can demand **all critical affected paths** be verified before closing the issue or releasing.

## 25. Case study A — ZAP reported clean because the session expired

### 25.1. Context

A hypothetical app **support-portal-lab** has:

~~~text
GET /lab/me                    user identity (protected)
GET /lab/orders/{id}           user protected
GET /lab/reports/{id}          support operator protected
GET /lab/admin/audit           admin protected
GET /lab/help                  public
~~~

A staging ZAP job uses test user A; initially the token works, then expires. Summary log:

~~~text
Scan target: https://support.staging.lab.example.test
Deployment: lab-build-17
API spec imported: 24 operations
Requests sent: 430
Responses: 200=28, 302=140, 401=230, 403=32
ZAP alerts: 0
Business operations with expected fixture assertion: 3
Expected protected operations: 18
Required roles: user, support, admin
Roles verified with business response: user only
~~~

Hostnames and counts are **instructional mocks**. A scan sending 430 requests can still achieve only **3/18 protected operations** and **1/3 roles** under defined criteria.

### 25.2. Wrong conclusion

> "ZAP finished with zero alerts; DAST passed, application is secure."

This claim is wrong because:

- Unknown whether 302s are **login redirects** or valid flows.
- Most protected operations likely hit **401** before business handlers.
- **Support/admin roles** went unverified.
- Scanner likely lacked accounts and fixtures, failing to test authorization.
- Unknown which active/passive rules actually executed.

### 25.3. Step-by-step triage

1. Reconcile **scan target, deployment ID, and API inventory**.
2. Inspect **redacted** requests/responses to confirm where 302s lead.
3. Check `/lab/me`, principal, tenant, scopes, and test identity expiry.
4. Run a **positive business control** for each required role.
5. Segment requests before/after session loss; invalidate post-loss coverage.
6. If supported by the test IdP, issue a fresh **short-lived test session** per workflow.
7. Rerun **affected operations** respecting request bounds and cleanup.
8. Execute **role/object negative assertions** using valid A/B accounts.
9. Explicitly document remaining **blocked/excluded** items.
10. Declare "clean" only when all required gates pass or carry valid exceptions.

### 25.4. Proper report before rerun

~~~text
Scan health: PARTIAL
Authentication: FAIL (session expired)
Required roles coverage: 1/3
Protected operations verified: 3/18
ZAP raw alerts: 0
Security conclusions: INSUFFICIENT_EVIDENCE
Release decision: HOLD / AUTH_SETUP_FAIL
Next action: reauth and rerun protected operations with fixtures
~~~

**Zero alerts here cannot be labeled a proven false negative** without proof of a real bug. It is **missing coverage**, carrying risk of false negatives without yet identifying which ones.

## 26. Case study B — SAST "clean" despite CodeQL missing a module

### 26.1. Context

A Java monorepo has modules:

~~~text
app-web       REST controllers
app-auth      JWT/authorization policy
app-data      database access
app-admin     admin APIs
~~~

CodeQL was configured to extract `app-web`, `app-auth`, and `app-data`, while the default build profile omitted `app-admin`. Results:

~~~text
CodeQL command exit status: 0
SARIF result count: 0
Modules in expected inventory: 4
Modules extracted/validated: 3
Critical module missing: app-admin
~~~

### 26.2. Errors to avoid

Never treat **0 SARIF results** as **full CodeQL scan PASS**. Never equate "build succeeded" with "CodeQL extracted all required code." Use a job checking the **module/extraction manifest** against the inventory.

Proper report:

~~~text
SAST findings found: 0 (in analyzed modules)
SAST extraction coverage: 3/4
Critical module app-admin: NOT_ANALYZED
Scan completeness: FAIL
Quality gate: PARTIAL_SAST_COVERAGE
~~~

### 26.3. Remediation

1. Inspect CodeQL build/extraction diagnostics and project layout.
2. Adjust the build/CI command to extract `app-admin` via a supported mechanism.
3. Ensure build caches or profiles never omit modules.
4. Rerun queries on the proper database, recording **tool/query versions and commit**.
5. If tool limitations prevent extraction, supplement with **Semgrep, code review, and security tests**, logging an owner-approved **coverage exception** rather than claiming a full CodeQL pass.

### 26.4. When Semgrep also reports clean

Semgrep and CodeQL can both report 0 findings while **both skipping the same folder** via bad ignore/exclude configs. Two tools do not provide independent assurance if both omit scope. Perform **external inventory validation** outside scanner results.

## 27. Case study C — "100% paths covered" yet missing negative authorization

### 27.1. Context

An API has 10 endpoints; ZAP hit all 10 and got 200. The dashboard declares **100% route coverage**. However:

- Only an **admin token** was used.
- **User A/B**, cross-tenant, and object ownership went untested.
- `GET /lab/orders/{id}` returned valid data thanks to broad admin privileges.
- Mandatory BOLA tests per policy never ran.

**100% route coverage** may be accurate under "URL invoked," yet **authorization coverage is low**. Never promote a path metric into a conclusion about all security properties.

### 27.2. Moving to a control matrix

| Control | Required | Tested | Result |
| --- | --- | --- | --- |
| Route existence | 10 endpoints | 10 | PASS |
| Positive login by user A | 1 | 0 | NOT_RUN |
| Positive login by user B | 1 | 0 | NOT_RUN |
| Own-object read | 2 actor/object pairs | 0 | NOT_RUN |
| Cross-user negative authorization | 2 cases | 0 | NOT_RUN |
| Cross-tenant negative authorization | 1 case | 0 | NOT_RUN |
| Admin-only policy | 2 roles | admin only | PARTIAL |

If policy requires BOLA tests for release, the overall gate must **HOLD/PARTIAL_SECURITY_PROPERTY_COVERAGE** despite full route coverage and zero alerts.

### 27.3. Test data caution

Never use a **nonexistent order ID** in a negative test and infer proper access control from a 404. You must:

- Create synthetic order A1 and confirm A can read it.
- Confirm B's token is valid using B's own data.
- Verify B cannot access A1 per **ownership policy**.
- If 404 is used to hide resource existence, verify no data or side effect leaks.
- Track test IDs and clean up fixtures.

## 28. Testing the quality gate itself (gate self-tests)

A quality gate must not exist as an untested script. Build a **mock data/report suite in a test harness** proving the evaluator handles both failures and passes properly.

### 28.1. Test matrix

| ID | Mock input data | Expected gate |
| --- | --- | --- |
| G-01 | 0 findings, scan health/auth/coverage/cleanup all valid | PASS_WITH_DOCUMENTED_SCOPE |
| G-02 | 0 findings, scanner exit failure | SCAN_FAILURE |
| G-03 | 0 findings, malformed JSON/SARIF | INVALID_REPORT |
| G-04 | 0 findings, CodeQL missing critical module | PARTIAL_SAST_COVERAGE |
| G-05 | 0 findings, ZAP failed login | AUTH_SETUP_FAIL |
| G-06 | 0 findings, 50/80 API operations with 90% threshold | PARTIAL_COVERAGE |
| G-07 | 0 findings, 99/100 operations missing 1 critical | PARTIAL_CRITICAL_COVERAGE |
| G-08 | 1 confirmed unaccepted High blocker | SECURITY_FAIL |
| G-09 | High unverified alert requiring hold per policy | NEEDS_TRIAGE |
| G-10 | Approved exclusions only, sufficient alternative tests | PASS or HOLD per policy |
| G-11 | Fix merged, staging image still old | FIX_PENDING_VERIFY |
| G-12 | Active test finished, one fixture uncleaned | CLEANUP_FAIL |
| G-13 | Auth passed at start, failed mid-scan | PARTIAL_AUTH / AUTH_SETUP_FAIL |
| G-14 | Inventory empty due to parser error | INVALID_INVENTORY |
| G-15 | Expired risk acceptance | Do not treat exception as active |
| G-16 | Report swapped from another commit | PROVENANCE_MISMATCH |

**Run these strictly inside the gate/evaluator test suite**—never break sessions or hit production to test failures.

### 28.2. Invariants to verify

~~~python
# Pseudocode: properties to enforce, not an executable script.
assert not gate_passes_if_required_scan_missing()
assert not gate_passes_if_report_invalid()
assert not gate_passes_if_auth_identity_unknown()
assert not gate_passes_if_required_critical_operation_unreached()
assert not gate_passes_if_cleanup_not_verified()
assert not gate_passes_if_risk_exception_expired()
assert not gate_passes_if_deployment_does_not_match_scan()
assert gate_preserves_all_blocking_reasons()
assert gate_reports_exclusions_and_denominators()
~~~

### 28.3. Testing interrupted pipeline behavior

A cancelled, timed-out, or disconnected job may fail to write its final report. Policy must define:

- **CANCELLED/INTERRUPTED** ≠ PASS.
- Old artifacts with matching names cannot substitute for fresh outputs.
- Teardown/cleanup must be planned **even on job failures**, with proper permissions and networking.
- Missing results **are never legitimized** after the aggregator finishes.
- Retries preserve **run IDs** and failure traces without erasing prior failure evidence.

## 29. Practice exercise: deciding whether to accept a clean report

### 29.1. Lab setup

A team owns the **orders-and-support-lab** app:

~~~text
Source:
  Java Spring backend
  React frontend
  app-auth, app-orders, app-admin, app-reports modules

Runtime:
  https://api.staging.lab.example.test
  synthetic database and fake integrations

Identities:
  user-a-lab, user-b-lab, support-lab, admin-lab
  test issuer, short-lived access tokens

Tools:
  Semgrep (approved rules)
  CodeQL (approved query suite)
  OWASP ZAP (isolated staging target)
~~~

Hostnames are **illustrative only**. Never send requests to unauthorized hostnames; never use production tokens or data.

### 29.2. Required inventory

| ID | Operation / test | Role | Acceptance criteria |
| --- | --- | --- | --- |
| I-01 | `GET /lab/me` | Every test principal | Exact subject, tenant, role |
| I-02 | `GET /lab/orders/A1` | User A | Own-object positive |
| I-03 | `GET /lab/orders/B1` | User B | Own-object positive |
| I-04 | `GET /lab/orders/A1` | User B | Cross-user negative |
| I-05 | `GET /lab/orders/A1` | Tenant B user | Cross-tenant negative |
| I-06 | `GET /lab/admin/audit` | Admin | Admin positive |
| I-07 | `GET /lab/admin/audit` | User A | Non-admin negative |
| I-08 | `GET /lab/reports/R1` | Support | Authorized report read |
| I-09 | `GET /lab/reports/R1` | User A | Report authorization negative |
| I-10 | `POST /lab/comments` | Lab user | Fake DB, manifest, and cleanup |

Items **I-01–I-10** are **test cases**, not mere unique URLs. If policy demands all 10, unexecuted cases must be **surfaced by ID**, even if the scanner touched every route at the HTTP layer.

### 29.3. Input report 1: "ZAP reported zero alerts"

~~~text
Deployment: staging-rc-21, matching image digest
ZAP run status: completed
Alerts: 0
API spec operations: 30
Requests sent: 650
Authenticated business assertions: 5
Required assertions: 10
User A: authenticated positive verified
User B: login indicator unknown
Support: token expired
Admin: not configured
Cleanup: all created fixtures removed
~~~

Fill in:

| Dimension | Value to record |
| --- | --- |
| Scan health | ... |
| Authentication status | ... |
| Test-case coverage | ... |
| Critical cases not verified | ... |
| Findings observation | ... |
| Final gate decision | ... |
| Remediation/next action | ... |

**Hint:** 650 HTTP requests and 0 alerts are insufficient; **5/10 test cases** count as covered only when each carries valid assertions, and **unknown/expired identities** are blockers.

### 29.4. Input report 2: "Both CodeQL and Semgrep are clean"

~~~text
Source commit: abc123-lab
Semgrep: 0 alerts
Semgrep scanned modules: app-auth, app-orders, app-reports
Semgrep expected modules: 4
CodeQL: 0 results
CodeQL extraction: app-auth, app-orders, app-reports
app-admin: omitted by default build profile
SARIF parse: PASS
Required sensitive module: app-admin
~~~

Classify:

1. Can both scanners claim **full source coverage**?
2. How does the omitted module change **security policy coverage**?
3. Which build/extraction and inventory checks should be fixed?
4. If the organization grants a time-bound exception, how must the report present it?
5. On rescan, which commit must the report bind to?

### 29.5. Input report 3: "99% passed, one critical test missing"

~~~text
Required API operations: 100
Validly exercised operations: 99
Critical operation missing:
  GET /lab/admin/audit with non-admin user
Overall percentage: 99%
Policy:
  95% minimum eligible coverage
  100% critical authorization checks required
~~~

Conclude **failed critical-set requirement** despite meeting the overall percentage threshold. Propose using valid User A token plus an admin positive control to verify permissions properly—never using an invalid token to collect a 401 and call it a pass.

### 29.6. Requirements to design a complete policy

Learners must submit:

1. Versioned inventory, owners, and **required/critical/excluded** lists.
2. Matrix of **source modules** mandatory for Semgrep/CodeQL.
3. Matrix of **principals, roles, tenants, assets, and authorization tests**.
4. A **positive login preflight** with business assertion and negative control.
5. **Session continuity check** strategy handling mid-run token expiry.
6. Coverage thresholds with **explicit denominators** and a critical-set gate.
7. Separate definitions for **scan-health/coverage/auth/findings/cleanup** layers.
8. Exception workflow: **owner, reason, expiry, alternative test**.
9. Plan for **credential redaction and evidence ACLs**.
10. Gate self-test suite for broken/partial/unauthenticated input reports.
11. Release decision listing **all blockers**, not one generic verdict.
12. Rules for rerunning missed cases without **exceeding scope or quotas**.

### 29.7. Grading rubric

| Criterion | Meets expectations when |
| --- | --- |
| Interpreting clean reports | Does not equate 0 findings with absolute safety |
| Source coverage | Modules/files/languages/extraction include denominators and diagnostics |
| Runtime coverage | Methods/operations/roles/tenants/workflows backed by evidence |
| Authentication proof | Identity and positive business response verified |
| Session continuity | Mid-scan session loss detected and invalidates coverage |
| Authorization tests | User A/B, own-object positive, unauthorized negative included |
| Critical set | High average never hides a missing critical test |
| Exceptions | Excluded items never counted as verified |
| Findings | Severity/confidence/status kept separate |
| Gate reliability | Scanner/report/credential faults never turn into PASS |
| Safety | Lab-only, no unauthorized side effects, sufficient cleanup |
| Provenance | Commit, image, inventory, policy, and run ID traceable |

## 30. Common misconceptions

| Misconception | Reality to remember |
| --- | --- |
| "0 alerts means 0 vulnerabilities." | Absence of alerts applies only to what was tested within tool capabilities. |
| "ZAP sent 1,000 requests so coverage is high." | Requires operation/role denominators and business assertions, not HTTP counts. |
| "200 response means user is logged in." | Could be a 200 login form, SPA HTML shell, or JSON error. |
| "401 response always proves good API authz." | Request may have been rejected at authentication before object authorization. |
| "403 response means the negative test passed." | True only with a valid principal, valid fixture, and matching contract. |
| "One admin token covers all roles." | Admin privileges do not represent regular user boundaries. |
| "Initial login preflight covers a long scan." | Tokens/sessions expire mid-scan; continuity checks are required. |
| "OpenAPI has 80 operations so the scanner tested 80." | Reconcile execution, auth, assertions, and exclusions. |
| "GraphQL has one POST route so coverage is 100%." | Must inspect operations, fields, resolvers, and roles. |
| "Full SAST exited cleanly so all modules extracted." | Verify extraction/source inventory, not just exit 0. |
| "100% line coverage means tests verified security." | Line coverage does not prove negative security properties. |
| "99% coverage suffices even missing a critical route." | Critical-set requirements can block independently of percentages. |
| "Deleting risky endpoints from specs makes the gate valid." | Inventory must be approved; exclusions need reasons and audits. |
| "Untestable for safety means mark PASS." | Mark EXCLUDED/ALTERNATIVE_TEST, never tested. |
| "Scanner made no report so findings=[] is safe." | Missing report is an error, not a valid empty findings set. |
| "Disabling a rule to clean the dashboard fixes bugs." | That alters coverage/gate policy and requires review. |
| "High finding means confirmed." | Severity is not verification status. |
| "FP finding means scanner no longer needs to run." | FP applies per finding; scan health and coverage must still pass. |
| "Shared bug fixed on one service fixes all services." | Verify deployment and regression per asset. |
| "Patch merged means FIX_VERIFIED." | Must test on the deployed version. |
| "Staging isn't production so active scan has no impact." | Staging may connect to real mail/payment/databases; isolate first. |
| "Dumping all ZAP requests to artifacts is easiest." | Can leak tokens/PII; enforce redaction, ACLs, and retention. |

## 31. Self-assessment questions

**Question 1.** Why is a zero-alert ZAP report insufficient to conclude the DAST gate passed?

**Question 2.** What are the five independent gate layers presented in this lesson?

**Question 3.** If CodeQL exits 0 yet misses a mandatory module, can that count as a full scan pass?

**Question 4.** Can "operation coverage" use URL path alone as denominator for all apps?

**Question 5.** Why doesn't HTTP 200 on a protected endpoint guarantee authentication succeeded?

**Question 6.** When is 403 strong evidence and when is it a setup error?

**Question 7.** Expired token B gets 401 reading order A. Was object authorization tested successfully?

**Question 8.** What should authentication preflight verify beyond confirming a token was configured?

**Question 9.** Why check login/session continuity during long DAST runs?

**Question 10.** What is the difference between **file coverage**, **line coverage**, and **security property coverage**?

**Question 11.** An app has 80 API operations: 52 validly tested, 10 excluded, 18 unrun. How should coverage be reported?

**Question 12.** Why avoid averaging SAST/DAST/role percentages into "overall security coverage"?

**Question 13.** A critical operation didn't run while overall coverage is 99%. Can release pass?

**Question 14.** Can GraphQL `POST /graphql` count as one operation across all test suites?

**Question 15.** A ZAP scan returns mostly 302 redirects to login. What should be diagnosed?

**Question 16.** If a scanner fails to write a JSON report, why shouldn't the aggregator default `findings=[]`?

**Question 17.** What is the purpose of retaining inventory revision and image digest?

**Question 18.** Who should hold authority to approve coverage exceptions or risk acceptances?

**Question 19.** Does a safety exclusion on a payment endpoint mean the endpoint is secure?

**Question 20.** A High finding has Low confidence and status Needs verification. What should the gate do?

**Question 21.** How does risk acceptance differ from false-positive suppression?

**Question 22.** A patch merged, yet staging hasn't updated its image. Can the finding be closed?

**Question 23.** Why protect Authorization/Cookie headers in ZAP reports even for test accounts?

**Question 24.** What self-tests are needed to ensure the gate does not produce "false greens"?

**Question 25.** Active DAST completes, yet a test comment remains in the search index. How should the gate respond?

**Question 26.** A fork PR tries to run ZAP with a staging admin token. What are the risks and mitigations?

**Question 27.** Why retain individual paths for a single root-cause finding flagged by both Semgrep and CodeQL when verifying fixes?

**Question 28.** A run has healthy scanners, valid auth, sufficient coverage, yet confirmed BOLA. What is the final gate verdict?

### Suggested answers

1. You must know the scanner hit target routes/identities, met coverage, kept sessions alive, ran rules, and completed cleanup.
2. **Scan health, coverage, authentication/session, findings policy, safety/cleanup**.
3. No. Record partial extraction/coverage and resolve the missing module before full pass.
4. No. Distinguish methods, operations, roles, tenants, objects, and workflows, including GraphQL/gRPC/WebSockets.
5. It could be a 200 login page, SPA HTML shell, or JSON error; check body/schema/principal/business fixtures.
6. Good when negative authorization uses a valid token plus positive control; setup fail when an authorized caller lacks scope or session expired.
7. No. Request failed at authentication before reaching object ownership.
8. Exact issuer/audience/type/expiry per policy, subject/tenant/roles, valid business operation, and negative control.
9. Sessions can expire mid-scan; later requests no longer exercise protected business logic.
10. File coverage is source read by scanner; line coverage is code executed by tests; property coverage is verified security assertions.
11. Report **52/80** on the full denominator, listing **10 excluded + 18 unrun**; if using a different eligible denominator, state rationale and denominator explicitly.
12. Denominators and meanings differ, and high averages can mask a missing critical item.
13. No when policy mandates all critical operations pass and no valid alternative/exception exists.
14. No. Test operations/queries/mutations/fields/resolvers and actor permissions.
15. Inspect login indicators, redirect chains, token/session expiry, SSO, allowlists, and fixtures; never mark DAST pass.
16. **Missing report** means no evaluation data, not proof the scanner ran and found nothing.
17. To bind results to exact source/deployment and approved denominators, preventing stale scans or silent inventory edits.
18. Authorized owners/reviewers per policy; never allow PR/untrusted code to self-approve.
19. No. It means **untested for safety**, requiring alternative tests or handling the gap per policy.
20. Classify `NEEDS_TRIAGE` with owner/SLA/hold if policy demands; do not label confirmed yet.
21. Risk acceptance covers **real** time-bound risk; FP suppression covers **evidenced false** hypotheses.
22. No. Wait for deployment of the exact artifact and path/asset regression tests.
23. Test tokens/cookies can still grant lab access or leak internal details; redact pre-upload and enforce ACLs.
24. Tool failures, corrupt reports, expired auth, missing critical coverage, invalid inventory, expired exceptions, cleanup failure, and provenance mismatch.
25. **CLEANUP_FAIL/PARTIAL**; retain owner and cleanup manifest rather than closing the run as safely complete.
26. Untrusted PRs could read secrets; isolate jobs/runners, strip high privileges, use isolated previews and approved test credentials.
27. One root cause can span multiple callers/assets; fixing/testing one path does not prove remaining paths are safe.
28. **SECURITY_FAIL** per policy, despite all four measurement conditions succeeding; this is an evidenced finding.

## 32. Acceptance checklist and conclusion

### 32.1. Mandatory checklist before calling a report "clean"

| Question | Accept only when |
| --- | --- |
| **Right deployment?** | Commit/image digest/deployment ID match |
| **Right inventory?** | Source, API, roles, tenants, and critical set have owners/versions |
| **Semgrep ran fully?** | Ruleset valid, target files/modules right, parse errors/skips handled |
| **CodeQL extraction complete?** | Required languages/modules extracted and queries ran validly |
| **ZAP target and Context right?** | Allowed URLs/operations, no out-of-scope drift |
| **DAST identity right?** | Principal/role/tenant proven via positive business assertions |
| **Session valid throughout scan?** | Continuity checked; post-loss requests excluded |
| **Role/object negative tests passed?** | A/B controls present with no unauthorized data/side effects |
| **Coverage has clear denominators?** | File/module/operation/role/workflow reported separately |
| **Critical operations met?** | Not masked by overall averages |
| **Exclusions valid?** | Reason, owner, review/expiry, and alternative plan present |
| **Finding triage complete?** | Severity, confidence, verification, and remediation separated |
| **Report truly parseable/valid?** | Missing reports never treated as 0 findings |
| **Testing safe and cleaned up?** | No real side effects; fixtures/tokens managed |
| **Decision justified?** | PASS/FAIL/HOLD with all blockers and owners |

### 32.2. Rule to remember

~~~text
No alerts
    is NOT enough to decide PASS.

Sufficient coverage + valid identity + healthy scanner
    are prerequisites to trust the report within tested scope.

No unaccepted blockers + valid cleanup
    are additional requirements for the release gate to pass.
~~~

**Remember:** A **SAST/DAST** quality gate must verify **whether scans actually ran**, **whether required files/modules/APIs/operations/roles/tenants were covered**, and **whether DAST accounts logged in validly and kept active sessions into business logic**. A **zero-finding Semgrep/CodeQL** report when extraction missed a module, or **0 ZAP alerts** when protected routes returned 401/login redirects, is **insufficient evidence to accept as clean**. Only when **scan health, inventory/coverage, authentication, findings policy, and cleanup** pass under transparent policy does the pipeline have grounds to record **PASS_WITH_DOCUMENTED_SCOPE**—while still disclosing limitations, exceptions, and untested risks.
