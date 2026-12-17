# Application Discovery Using the Spider and Automated Browser When Appropriate

## Lesson Objectives and Scope

In dynamic security testing, an important question arises **before** evaluating vulnerabilities: **"Which pages, APIs, roles, and states of the application has the tool actually seen?"** If you only visit the homepage, ZAP may miss order-management APIs, checkout flows, SPA routes, or screens accessible only after login. Conversely, running an unrestricted spider can trigger write/delete operations, overflow sessions, exceed authorized scope, or produce misleading results by seeing only the login page.

This lesson belongs to the **DAST with ZAP** chapter of module **DEVSECOPS_SAST_DAST**, oriented toward **distinguishing SAST from DAST; analyzing source code and running applications; and combining Semgrep, CodeQL, and ZAP in CI/CD**. Its direct focus is **application discovery via traditional spider, browser-based crawling, and browser automation when appropriate**.

After this lesson, learners can:

1. Explain how **discovery/crawling** differs from **passive scanning**, **active scanning**, and **vulnerability confirmation**.
2. Distinguish the **traditional spider** from **AJAX Spider/browser crawling**, choosing browser automation only when it provides real value.
3. Configure **URL scope, contexts, include/exclude rules, authentication, sessions, users, and test fixtures** in a controlled manner.
4. Discover routes/APIs across **SPAs, JavaScript-heavy UIs, REST, GraphQL, forms, and WebSockets** within declared limits.
5. Identify crawl failures: expired sessions, login redirects, WAFs, rate limiting, dynamic URLs, calendar traps, and side-effect workflows.
6. Measure **application coverage** via a route/role/state inventory and positive controls, rather than merely counting URLs.
7. Integrate discovery into a **CI/CD DAST assessment** with provenance, reporting, quality gates, remediation, and proper access control.

> **Safety rules:** All `*.example.test` URLs, A/B accounts, routes, code, reports, and test steps are synthetic examples. **Only spider/browse applications or staging environments authorized by the owner**, under Rules of Engagement (ROE), with allowlists, rate budgets, runtime limits, synthetic data, and cleanup plans. Crawlers can trigger state changes even when Active Scan is disabled. ZAP menu/API/CLI/add-on names and options vary across versions; verify the exact installed ZAP and add-on versions before executing.

## 1. Where Does Attack Surface Discovery Sit in the Workflow?

### 1.1. From a Seed URL to a List of Test Cases

Suppose the staging application only exposes:

~~~text
https://shop.example.test/
~~~

Yet internally it contains:

~~~text
/                         Homepage, no login required
/login                    Login flow
/app/orders               Post-login SPA route
/app/orders/ORD-A101      Order detail screen
/api/v1/orders            List REST endpoint
/api/v1/orders/ORD-A101   Object-specific API
/api/v1/profile           User-specific API
/api/v1/reports/export    Export job, may create side effects
/admin/audit              Admin-only, requires separate authorization
~~~

A simple spider may find `/login` and a few HTML links, yet **automatically miss** XHR/fetch calls triggered only after clicking `Orders` in a React/Vue/Angular UI. Nor can it prove that user A cannot read user B's order. Thus discovery is **building a map of test targets**, not concluding "good/bad security."

### 1.2. Four Different Activities in ZAP

| Activity | Goal | Can Send Requests? | Can Cause Side Effects? | Proves Vulnerabilities Automatically? |
| --- | --- | --- | --- | --- |
| **Traditional Spider** | Find URLs/links/forms from responses | Yes | **Possibly**, depending on requests/forms/target | No |
| **AJAX Spider/browser crawl** | Explore DOM transitions/JS-rendered paths | Yes, potentially many | **Possibly**, via clicks/JS actions | No |
| **Passive Scan** | Analyze requests/responses already routed through ZAP | Usually does not actively send verification attack payloads | Not from passive rules themselves; source traffic can mutate state | Primarily signals needing review |
| **Active Scan** | Purposefully send requests/payloads to probe bug classes | Yes | **Higher risk** | Still needs triage/verification |

**"Only running the spider" does not mean "read-only"**: a `/delete?id=...` link or form submission can cause the app to write data. Do not use discovery as license to click/probe every control.

### 1.3. Scope-Checked Workflow

~~~mermaid
flowchart TD
    A["ROE, staging, accounts/fixtures"] --> B["Define context + include/exclude + budget"]
    B --> C["Establish auth/session baseline"]
    C --> D{"Is app mostly HTML or SPA?"}
    D -->|HTML/server-rendered| E["Traditional Spider"]
    D -->|JS/SPA-heavy| F["Browser-based discovery / AJAX Spider"]
    D -->|Mixed| G["Traditional + Browser; dedup"]
    E --> H["Site tree + HTTP history + route inventory"]
    F --> H
    G --> H
    H --> I{"Right scope, right principal, sufficient expected flows?"}
    I -->|No| J["DISCOVERY_PARTIAL / AUTH_SETUP_FAILED"]
    I -->|Yes| K["Passive analysis and approved targeted tests"]
    J --> L["Fix test setup, not report 'no findings'"]
    K --> M["Triage findings + coverage/provenance + CI decision"]
~~~

The diagram uses **conceptual** terms, not a verbatim runnable ZAP plan. The conditions `right principal` and `sufficient expected flows` matter just as much as the number of URLs found.

## 2. Properly Understanding "Route," "Request," "State," and "Coverage"

### 2.1. The Same URL Can Represent Multiple Functions

Consider:

~~~http
GET /api/v1/orders/ORD-A101 HTTP/1.1
Host: shop.example.test
Authorization: Bearer <TEST_A_TOKEN>
~~~

And:

~~~http
PATCH /api/v1/orders/ORD-A101 HTTP/1.1
Host: shop.example.test
Authorization: Bearer <TEST_A_TOKEN>
Content-Type: application/json

{"note":"fixture-only"}
~~~

Both requests share the **same path** yet differ in **method, authorization, input, and consequences**. A crawler focused mainly on finding URLs might see the path without **ever testing PATCH**, unaware of tenant or role enforcement policies.

A more useful inventory unit than a bare URL:

~~~text
routeKey = host + normalizedPath + method
            + role/context + relevant state
~~~

This is a **logical key for coverage management**, not a request fingerprint hashing full payloads. When recording `routeKey`, normalize dynamic IDs, redact sensitive parameters, and avoid storing bearer tokens.

### 2.2. Different Layers of Discovery

| Layer | Example | Suitable Discovery Method |
| --- | --- | --- |
| **Network hosts** | `shop.example.test`, `api.example.test` | From scope/architecture; do not auto-expand subdomains |
| **HTML links** | `<a href="/help">` | Traditional Spider |
| **Forms** | `/search?q=...` | Traditional/Manual with form-safe fixtures |
| **JS routes** | `/app/orders/ORD-A101` | Browser/AJAX Spider or Playwright exploration |
| **XHR/fetch APIs** | `GET /api/v1/orders` | Browser proxy history, API spec/import |
| **GraphQL operations** | `POST /graphql` with `operationName` | API schema/testcases and controlled browser flows |
| **WebSocket messages** | `wss://.../updates` | Browser-driven flow + ZAP WebSocket support if available |
| **Protected flows** | Admin/report export | Separate authenticated context, specific role/ROE |
| **Async outcomes** | Export job URL appearing after polling | State-aware fixtures, bounded waits |

If a URL appears only inside a JavaScript bundle and **was never actually called**, distinguish a **discovered reference** from a **runtime-observed request**. The two types of evidence are not equivalent.

### 2.3. "Not Seen" Has Many Causes

- The feature does not actually exist in the build.
- A feature flag is disabled.
- The user lacks permission.
- Session expired or ZAP is unauthenticated.
- User interaction is required that standard spiders do not simulate.
- API uses POST/GraphQL payloads hard to infer from links.
- Lazy-loaded routes or asynchronous waits.
- Excluded by scope/regex/host allowlist.
- WAF/rate limit blocked traffic before the application handler.
- Crawler timeout/max depth/request budget reached.
- URL/route collapsed by normalization.

Therefore **absence in Site Tree ≠ absence of feature**. Always compare the inventory against a **test plan/route manifest**, not solely ZAP's URL tree.

### 2.4. What Should a Discovery Record Contain?

~~~yaml
# Internal schema, not native ZAP JSON.
discovered_surface:
  asset: "shop-staging"
  revision: "staging-R8"
  role: "customer-A"
  method: "GET"
  normalized_path: "/api/v1/orders/{orderId}"
  evidence_origin: "browser-observed-xhr"
  observed_status: 200
  auth_baseline: "PASS"
  handler_reached: true
  side_effect_class: "READ_ONLY_BY_APPLICATION_CONTRACT"
  test_case_ref: "DISC-ORD-04"
  evidence_ref: "restricted/discovery-run-041"
~~~

`handler_reached` may only be set to true with **evidence the application processed it** (correlation ID/log/test fixture), not inferred from any HTTP 200 since proxies/WAFs/SSOs can also return 200.

## 3. Traditional Spider: Suited to Parseable HTML and Links

### 3.1. Conceptual Operation

ZAP's Traditional Spider finds links, forms, resource references, and URLs from responses, sending follow-up requests per crawler configuration; exact behavior depends on **add-ons, parsers, and version**. A simplified model:

~~~text
Seed URL
  → GET page
  → parse discoverable links/forms
  → normalize/deduplicate candidates
  → apply scope/include/exclude policy
  → request allowed candidates under budget
  → add discovered nodes to Site Tree / HTTP history
~~~

Do not describe traditional spidering as "downloads HTML only and never sends HTTP POST": form/request handling depends on configuration. What must be guaranteed is **ROE and the application contract**, not an assumption that "crawlers are always safe."

### 3.2. Suitable Applications

- Server-side rendered websites navigating via `href` anchors.
- Documentation/help pages or static catalogs.
- API documentation with HTML links to endpoints.
- Application areas where scripts do not drive navigation structure.
- Fast baseline before evaluating SPA-specific flows.

**You are not forced to use a browser** to find `/about` or `/help` if the traditional spider already discovers them completely. Browsers consume extra resources and often increase traffic.

### 3.3. What the Traditional Spider Can Miss

SPA example:

~~~html
<button id="orders" onclick="openOrders()">Orders</button>
<div id="view"></div>
<script>
  async function openOrders() {
    const response = await fetch("/api/v1/orders");
    document.querySelector("#view").textContent =
      JSON.stringify(await response.json());
  }
</script>
~~~

The HTML has no `<a href="/api/v1/orders">` anchor. A link-parsing spider may **never send the fetch**. A browser after clicking `Orders` can trigger the request and put the endpoint into ZAP History. Yet browser clicks can also trigger side effects on other buttons—hence the need for **allowlists and workflow selection**.

### 3.4. Running the Traditional Spider in the ZAP UI (Operational Model)

On a supported ZAP version, the workflow typically is:

1. Open ZAP with a **dedicated session for staging**.
2. Verify proxy, target reachability, TLS, and context scope.
3. Visit the seed URL through ZAP to confirm HTTP history.
4. Select the **target/site/context** and launch Spider from the supported UI/automation.
5. Set **user/context** when doing an authenticated crawl; verify the session holds the right principal.
6. Set limits on **depth, requests, duration, concurrency** where supported by the version.
7. Ensure includes/excludes and side-effect operations follow ROE.
8. Start and monitor **progress, errors, redirects, 401/403/429/5xx**.
9. Inspect the Site Tree, History, and expected routes.
10. Stop/remediate if login/scope/traffic becomes invalid rather than speeding up.

**Do not treat this menu order and option naming as absolute**: UI, add-ons, and API options change across ZAP versions. The operator's job is achieving **right scope and valid evidence**, not clicking "Spider" and walking away.

### 3.5. Positive Control for Traditional Discovery

Before spidering, include a fixture page:

~~~text
https://shop.example.test/discovery-fixture
 ├─ /help
 ├─ /catalog
 └─ /support/faq
~~~

After the scan, confirm:

- `/help` and `/catalog` actually appear in History/Site Tree.
- Requests went to the **authorized staging host**, not an external CDN domain.
- The Site Tree is not merely `/login` or error pages.
- No state mutations occurred outside test fixtures.
- Unknown paths are classified **OUT_OF_SCOPE / UNDISCOVERED / ERROR / NOT_REACHED**.

If even simple fixture links do not appear, **do not escalate complexity to AJAX Spider before fixing basic scope/session/proxy issues**.

## 4. AJAX Spider and Browser-Based Discovery

### 4.1. Why AJAX Spider Differs from Traditional Spider

In ZAP, **AJAX Spider** is a mechanism using browser/DOM interactions to discover dynamic content (different versions/add-ons may bundle specific engines such as Crawljax). The browser loads JavaScript, mutates the DOM, and issues XHR/fetch calls upon interaction, revealing paths a pure HTML parser struggles to detect.

It is helpful when:

- Navigation relies on **buttons and client-side routes**, not traditional anchors.
- React/Vue/Angular renders content after executing JavaScript.
- Endpoints are called only when opening modals/tabs, scrolling, or selecting filters.
- Parts of routes/paths are constructed via browser state.
- Headers/cookies are set through client-side navigation.

**Limitations:** no AJAX Spider automatically knows every screen an app has, nor does it bypass authentication, CAPTCHA/MFA, feature flags, deep interactions, shadow DOM/custom components, or business guards. Browser discovery **finds what automation can genuinely reach**, rather than guaranteeing completeness.

### 4.2. Comparing the Two Approaches

| Criterion | Traditional Spider | AJAX Spider / Browser-Assisted Crawl |
| --- | --- | --- |
| Primary discovery source | HTML links/forms/URLs | DOM, JS navigation, browser events |
| Executes frontend JavaScript? | Not equivalently to a full browser | Usually yes, via browser engine |
| Sees XHR/fetch? | Only if endpoints appear from parsers or other traffic | Yes, when browser triggers the flow |
| CPU/RAM cost | Usually lighter | Usually heavier browser resources |
| Repeatability | Relatively good for static content | Sensitive to timing, sessions, async, layout |
| Chance of side effects | Present | Potentially **higher** when clicking JS actions |
| GraphQL operation payloads | Cannot infer sufficiently | Sees only operations invoked by UI |
| BOLA/authorization proof | No | No; requires role/fixture assertions |
| Best suited for | Server-rendered/static HTML | JS-heavy/SPAs and interactive UIs |
| What to monitor | Scope, URLs/forms, request budget | Plus browser state, events, timeouts, popups |

There is no rule that "AJAX Spider is always better": it can be **more expensive while still missing flows** it cannot navigate autonomously. Many projects run **traditional first, browser second** for targeted areas.

### 4.3. Browser State Does Not Equal HTTP Route State

An SPA can change:

~~~text
/app/orders             → DOM view list
/app/orders/ORD-A101    → DOM view details
/app/orders?status=open → filtered list
~~~

While the browser only calls:

~~~http
GET /api/v1/orders?status=open HTTP/1.1
GET /api/v1/orders/ORD-A101 HTTP/1.1
~~~

A route in the address bar may send no document request to the server because of **client-side routing**. When recording the inventory, save:

- Visited **UI route/DOM state**.
- **HTTP method/path** actually recorded in ZAP History.
- **Principal/session** used for the request.
- Whether the **application handler** received the request.
- **Fixture/expected response**.

Counting 20 navigation states and calling that "20 endpoints scanned" inflates coverage.

### 4.4. Browser Crawling with Popups, Tabs, Iframes, and Shadow DOM

| UI Pattern | Discovery Risk | Evaluation Approach |
| --- | --- | --- |
| Popup/new tab | Browser engine may not follow new tab | Manual/Playwright targeted flow, inspect HTTP history |
| Same-origin iframe | Content in child frame may be missed | Create dedicated case if in scope |
| Cross-origin iframe | May be outside scope/ROE | Do not expand beyond authorized hosts |
| Shadow DOM | Element discovery depends on add-on/engine | Test on controlled fixtures and scripts |
| Infinite scroll | No natural stopping point | Bounded scroll/action budget |
| Client-side router | Produces no full-page links | Browser navigation evidence + API calls |
| Delayed XHR | Tool finishes before request fires | Bounded wait tied to state/response |
| WebSocket stream | HTTP tree misses frames | Separate WebSocket analysis channel when supported |

Do not use **disabling CSP, bypassing auth, or enabling unreviewed extensions** as first-line fixes. Check **scope, add-on version, browser compatibility, and fixtures** first.

### 4.5. When to Stop AJAX Spider

Stop or pause when:

- The browser logs out and repeats only login redirects.
- Requests go to hosts missing from the allowlist.
- Click actions trigger **Delete/Approve/Pay/Send** outside approved fixtures.
- The target returns 429/503 or observed error rates spike significantly.
- The browser/crawler generates infinite URLs via calendars/search/pagination.
- Application test data mutates unexpectedly.
- SSO/OTP/CAPTCHA leads to unauthorized behavior.
- The crawler exceeds time/request/CPU budgets or fails evidence quality checks.

Record `STOPPED_DUE_TO_SCOPE_OR_SAFETY` instead of reporting "scan clean." An early-stopped discovery run still yields useful observations **within what it reached**, but proves nothing about uninspected parts.

## 5. Choosing Traditional, AJAX, or Purposeful Browser Automation

### 5.1. Decision Tree Tied to Application Type

~~~mermaid
flowchart TD
    A["Authorized scope and stable staging?"] -->|No| B["Do not run discovery; complete ROE"]
    A -->|Yes| C{"Primary UI is HTML/anchors?"}
    C -->|Yes| D["Traditional spider with limits"]
    C -->|No/SPA| E["Browser/AJAX Spider"]
    D --> F{"Expected routes/flows sufficient?"}
    E --> F
    F -->|Yes| G["Coverage inventory + passive analysis"]
    F -->|No| H{"Missed due to auth or JS interactions?"}
    H -->|Auth| I["Fix session/auth baseline"]
    H -->|JS/UX| J["Controlled browser automation"]
    H -->|APIs not bound to UI| K["Import API contract/OpenAPI/GraphQL testcases"]
    I --> F
    J --> F
    K --> F
~~~

Every branch operates under **scope and budgets**. The diagram does not recommend running multiple unbounded crawlers simultaneously just to "boost coverage."

### 5.2. Selection Matrix by Goal

| Practical Goal | Preferred Approach | Reason |
| --- | --- | --- |
| Server-rendered help/catalog pages | Traditional Spider | Lightweight with discoverable links |
| React dashboard visible only after click | AJAX Spider/browser | JS must run to generate API traffic |
| SSO login with MFA controlled by test account | Manual/approved browser auth setup + context | Crawlers solving MFA are inappropriate |
| UI-less APIs | OpenAPI/GraphQL contract import/testcases | UI spiders cannot guarantee finding operations |
| BOLA between user A/B | Role-specific scripted requests/integration tests | Needs object-access policy, not just routes |
| Checkout/Pay flows | Scripted safe fixtures, no blind crawl | Side effects/payments |
| Checking response headers | Browser/proxy visit + passive analysis | Does not require broad AJAX Spider |
| WebSocket update messages | Browser flow + WS protocol observation | Insufficiently visible via HTTP paths |
| Site with infinite calendar | Seed URLs and restricted patterns | Avoid crawl traps |

### 5.3. Controlled Hybrid Strategy

A suitable sequence might be:

~~~text
ROE → Context/Scope
    → Auth baseline test
    → Traditional Spider in safe read-only pages
    → Check expected URL inventory
    → AJAX Spider only within approved SPA views
    → Playwright/Selenium deterministic flows for missed states
    → Import OpenAPI/GraphQL contract for API-only paths
    → Deduplicate discovered route inventory
    → Passive scan + reviewed targeted tests
    → Coverage/quality gate
~~~

This is a **proposed architecture**, not a requirement for every project to run all stages. Later stages run only when **authorized** and backed by evidence of need.

### 5.4. Browser Automation Is Not "Vulnerability Scanning"

Suppose Playwright opens UI `/app/orders`, clicks a tab, and `GET /api/v1/orders` is recorded by the proxy. What it proves:

- The automated flow can reach that UI state.
- The request was generated and the endpoint exists or returned an observable response.
- ZAP saw the traffic through the proxy if integration works.

What it **does not prove**:

- Absence of SQLi/XSS/BOLA.
- All roles/objects are properly protected.
- All endpoints were visited.
- An active scan ran.
- The response was not served by a WAF/SSO/challenge instead of the app.

**Surface discovery is an input to deeper testing**, not a replacement for threat modeling and testing assertions.

## 6. Scope and Rules of Engagement: Mandatory Foundation

### 6.1. Write Down the Contract Before Sending Requests

~~~yaml
# Illustrative ROE, not a ZAP config file.
authorization:
  target: "https://shop.example.test"
  environment: "isolated staging"
  approved_hosts:
    - "shop.example.test"
    - "api.shop.example.test"
  approved_accounts:
    - "fixture-customer-A"
    - "fixture-customer-B"
  allowed_methods_for_discovery:
    - "GET"
    - "HEAD"
  conditional_methods:
    - "POST only on reviewed synthetic forms"
  forbidden_actions:
    - "real payments"
    - "delete/approve/send invitations"
    - "password resets on real accounts"
    - "mass export/customer data"
  excluded_paths:
    - "/logout"
    - "/admin/destructive"
    - "/api/v1/reports/export"
  limits:
    max_duration_minutes: 15
    request_budget: 500
    concurrent_browsers: 1
  cleanup: "remove test fixtures and verify no unexpected mutations"
  owner: "AppSec + staging owner"
~~~

**This is not a runnable ZAP configuration.** Duration/500 requests are hypothetical examples only. Never assume every `GET` is read-only or every `POST` is unsafe; base decisions on the **application contract** and **explicit permission**. Without clear ROE, **stop**.

### 6.2. Context Scope Is Not a Machine-Wide Domain Allowlist

In ZAP, a **context** can group URLs, authentication, sessions, users, and scope. Yet the operator must still verify:

- Context includes exact **scheme/host/path** (not merely similar hostnames).
- Seed URLs fall inside the context.
- Redirects to identity providers or CDNs do not automatically become scan targets.
- Query-specific/dynamic routes are not dropped by bad regexes.
- Excludes cover logout/destructive actions/unapproved admin areas.
- ZAP global scope and **context-based scope** are not confused.
- Subdomains are **authorized individually**, never assumed by wildcard.

**ZAP observing out-of-scope traffic does not authorize spidering/active-scanning outside scope.** A browser may fetch CDN/SSO resources; capture only necessary metadata and avoid testing outside ROE.

### 6.3. Include/Exclude Regexes: Test Against Fixtures

Conceptual pattern example:

~~~text
Include:
  ^https://shop\\.example\\.test/(?:app|api/v1|help|catalog)(?:/|\\?|$).*

Exclude:
  ^https://shop\\.example\\.test/logout(?:/|\\?|$).*
  ^https://shop\\.example\\.test/api/v1/reports/export(?:/|\\?|$).*
~~~

**This is a regex illustration only**; matcher syntax, anchoring, and ZAP UI field semantics must be tested on the exact version. Unanchored `.*` or scopes can accidentally accept lookalike hosts such as `shop.example.test.evil.invalid`. Conversely, overly narrow regexes can miss `/api/v2` or SPA fragment routes.

Minimum verification:

| URL | Expected |
| --- | --- |
| `https://shop.example.test/app/orders` | Include |
| `https://shop.example.test/api/v1/orders` | Include |
| `https://shop.example.test/logout` | Exclude |
| `https://shop.example.test/api/v1/reports/export` | Exclude |
| `https://billing.example.test/pay` | Out of scope unless authorized |
| `https://shop.example.test.attacker.invalid/app` | Out of scope |

**Do not rely solely on regex text**: inspect actual requests generated in History/capture proxy to confirm scope enforcement.

### 6.4. Crawler Traps and Infinite Paths

Examples:

~~~text
/calendar?date=2030-01-01
/calendar?date=2030-01-02
...
/search?q=random-000001
/search?q=random-000002
...
/catalog?page=1
/catalog?page=2
...
~~~

A crawler changing one parameter can generate millions of URLs. Mitigations:

- Cap depth, duration, request count, and concurrency.
- Normalize query parameters/IDs in the **coverage inventory**.
- Exclude infinite-traversal calendar/search paths unless budgeted.
- Seed a few approved representative pages instead of chasing every combination.
- Set **error/429/5xx stop conditions** and monitor server metrics if available.
- Never treat "found 200k URLs" as a sign of good coverage.

### 6.5. Hidden Side Effects in the UI

A button labeled `Preview invoice` may:

- Create an invoice preview record.
- Update `lastViewedAt`.
- Send an email/notification.
- Start an export job.
- Change order state.

Never judge safety by button text alone. Before browser automation, review **network calls and the application contract**; for potentially mutating flows, run only against **rollback-capable fixtures** when authorized, or exclude them.

### 6.6. When Should a Discovery Run Be Considered Invalid?

| Condition | Classification |
| --- | --- |
| Login failed | `AUTH_BASELINE_FAILED` |
| Crawler only sees login page | `AUTH_COVERAGE_NOT_ESTABLISHED` |
| Requests hit unauthorized hosts | `SCOPE_VIOLATION_STOP` |
| Browser clicks cause unapproved side effects | `SAFETY_STOP_AND_INVESTIGATE` |
| API returns sustained 429s | `RATE_LIMITED/PARTIAL` |
| Context excludes a mandatory module | `COVERAGE_GAP` |
| Tool crashes/times out before reaching expected routes | `DISCOVERY_INCOMPLETE` |
| Site Tree has URLs, but principal unverified | `IDENTITY_UNVERIFIED` |

These are **team-defined governance labels**, not native enums in every ZAP version. Never turn them into "0 alerts = pass."

## 7. Authentication, Sessions, and Users in a ZAP Context

### 7.1. "Spider Was Logged In" Must Be an Evidence-Backed Claim

A browser might show the `Orders` menu bar while every underlying API request receives:

~~~http
HTTP/1.1 302 Found
Location: /login
~~~

Or:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html

<h1>Sign in</h1>
~~~

Looking only at HTTP `200` and `/api/v1/orders` in the Site Tree can cause you to **mistake a 200 login page for order data**. Before scanning, run a **positive control** confirming the app actually processed an authenticated request under the right test user.

### 7.2. AuthN, Session, User, and Role Are Distinct

| Concept | Question to Answer |
| --- | --- |
| Authentication | By what mechanism was the principal authenticated? |
| Session management | Are cookies/tokens maintained across redirects, refreshes, and requests? |
| Authorization | Is the principal permitted to perform the action on the object? |
| Context | Within what scope does ZAP group URLs, auth, and user state? |
| User | Which identity fixture was used in this scan run? |
| Role | Does the user hold customer, support, admin, or another role? |
| Tenant | Which data boundary do the object and user belong to? |

An authenticated crawl as `customer-A` **does not prove** `support` or `admin` was covered; even less does it prove user B is blocked from A's data.

### 7.3. Separate Accounts and Fixtures

Safe test setup example:

~~~yaml
# Illustrative test fixture registry; never store real passwords/tokens.
fixture_users:
  customer_A:
    principal: "fixture-A@example.test"
    tenant: "tenant-A"
    own_order: "ORD-A101"
  customer_B:
    principal: "fixture-B@example.test"
    tenant: "tenant-B"
    own_order: "ORD-B202"
  support:
    principal: "fixture-support@example.test"
    tenant_scope: "approved-test-tenants-only"
targets:
  staging: "https://shop.example.test"
  api: "https://api.shop.example.test"
secrets:
  source: "approved secret manager"
  export_to_report: false
~~~

**Never embed credentials in source code, Markdown, ZAP reports, or CI logs.** If browser SSO is needed, use a policy-compliant test identity/secret manager—never hard-code production tokens.

### 7.4. Positive and Negative Controls for Sessions

Before spidering:

1. Log in legitimately as `customer_A` in browser/context A.
2. Call `GET /api/v1/profile`, expecting fixture A's identity.
3. Call `GET /api/v1/orders/ORD-A101`, expecting fixture A is allowed.
4. Call a support/admin-only endpoint and verify A is denied as expected (if ROE allows).
5. Do not treat 401/403 as "secure" until confirming the request reached the handler.
6. Test **session expiry behavior** so you recognize when the spider must stop/re-login.
7. Verify ZAP HTTP History actually recorded the requests rather than browser proxy bypass.

For user B, repeat in a **completely isolated context/session**. If both share a cookie jar, cross-role/tenant checks are **worthless**.

### 7.5. Authentication Methods and ZAP Versions

An environment may use:

- Form-based login.
- JSON/API authentication.
- Cookie/session-based state.
- Token/JWT bearer or application-specific headers.
- OAuth/OIDC/SSO redirects.
- Browser-based authentication flows if supported by ZAP/add-on/version.
- Test-only login fixtures or reviewed credential injection.

**No single login config fits every app.** In ZAP, auth/session management/users have version/context-specific mechanisms; browser-based authentication and Selenium integration may depend on add-ons. For MFA/SSO, use **authorized test identities and methods**, never proposing CAPTCHA/MFA bypasses or using real user sessions.

### 7.6. Detecting Authenticated State from Responses

A plan:

~~~text
Logged-in indicator:
  GET /api/v1/profile returns fixture-specific principal identifier.
  Expected content type = application/json.
  Expected handler correlation = staging app.

Logged-out indicator:
  GET /api/v1/profile returns 401 or login redirect,
  validated against application contract.

Stop condition:
  repeated login redirects or principal mismatch.
~~~

Do not use an overly broad regex like `Welcome` or status `200` alone to detect login. A WAF/captive portal can also return 200 HTML. Inspect **content type, stable fixture values, handler/correlation IDs**, and session isolation.

### 7.7. CSRF and Anti-Automation Should Not Be Disabled to Crawl

In forms or SPAs:

- CSRF tokens may bind to session/page state.
- Browsers send `SameSite` cookies contextually.
- APIs may include nonce/state parameters.
- Token rotation causes scripted replays from history to fail.
- CAPTCHA/MFA/challenges can block automated browser login.

The sound approach is **using valid flows with test accounts**, renewing sessions via supported mechanisms, and logging `AUTH_SETUP_FAILED` if unachievable. **Never disable CSRF or security controls in production just to make the scanner green.** If staging uses an approved test-only bypass, document **what it alters and why results do not fully mirror production**.

### 7.8. Logout Should Be Excluded from Discovery When Appropriate

A crawler clicking `Logout` early in a run can turn most subsequent traffic into login pages. If ROE permits excluding:

~~~text
/logout
/signout
/session/revoke
/oauth/logout
~~~

Add equivalent endpoints to **context-specific exclusions** based on the actual contract. Do not exclude every path containing `auth` if those include APIs requiring evaluation. Overly broad exclusions create **coverage gaps**, not security improvements.

### 7.9. Detecting Session Mixing Between Users

Signals:

| Evidence | Meaning |
| --- | --- |
| Profile response shows A while running B | Session context B is not isolated |
| ZAP History shows A's cookie in B's request | Credential contamination |
| Customer B API cannot see `ORD-B202` | Possible auth/permission/session failure |
| Browser has 2 tabs sharing a profile | Shared cookie jar |
| Users A/B share a bearer token from CI var | Broken test setup |

The right verdict is `IDENTITY_BASELINE_FAILED`, **not** confirmed BOLA or authorization pass. Fix fixture isolation before attempting permission assertions.

## 8. Traditional Spider Runbook: A Controlled Scan

### Step 1 — Select an Approved Staging Target and Scope

Example:

~~~text
Target: https://shop.example.test
Start URL: https://shop.example.test/help
Context: shop-staging-public
Include: /help, /catalog, /support/faq
Exclude: /logout, /admin, /api/v1/reports/export
Budget: according to ROE and staging capacity
~~~

Use only authorized hosts; never pull login providers/third-party domains into context for convenience.

### Step 2 — Verify Proxy/Target Health

Use ZAP/browser to send a GET to `/help`, confirming:

- HTTPS/trust config is proper, without broadly disabling TLS validation.
- ZAP History displays the browser's request/response.
- The server returns the expected fixture page, not a gateway login/WAF.
- Target revision/build is recorded.
- No cross-domain redirects occur.

If the proxy is bypassed, browser automation may pass with a working UI while **ZAP sees zero requests**.

### Step 3 — Snapshot the Route Inventory Before Running

~~~text
expected:
  GET /help
  GET /catalog
  GET /support/faq

forbidden:
  /logout
  /admin
  /api/v1/reports/export
~~~

Test with a small inventory containing **expected positives** to verify the spider and context work.

### Step 4 — Configure Context and Exclusions

In the ZAP UI, define site context, includes/excludes, and—when using accounts—user/session/auth. Verify via **match previews/tests** if supported or manually confirm sample URLs fall in/out of scope.

### Step 5 — Set Budgets and Stop Conditions

Cap per ROE: duration, request count, depth, concurrency, external hosts. Define stop triggers for:

- Rate limiting/429.
- 5xx spikes.
- Infinite path generation.
- Unexpected state changes.
- Out-of-scope requests.

Do not force higher threads to shorten duration if doing so stresses staging abnormally.

### Step 6 — Start the Traditional Spider

Select Spider in the ZAP UI with the appropriate seed URL or context/user depending on version. **This is conceptual guidance**: labels and API names vary across add-ons.

### Step 7 — Monitor Progress Live Instead of Only Reading at the End

Watch discovered URLs, requests, errors, redirect chains, and response types. If `/logout` or `/api/v1/reports/export` is requested outside ROE, **stop and investigate** rather than treating it as "extra coverage."

### Step 8 — Inspect the Site Tree and HTTP History

Build a table:

| Path | Expected | Observed | Auth? | Within Scope? | Notes |
| --- | --- | --- | --- | --- | --- |
| `/help` | Yes | Yes | Public | Yes | HTML page |
| `/catalog` | Yes | Yes | Public | Yes | HTML page |
| `/support/faq` | Yes | Yes | Public | Yes | Link found |
| `/api/v1/orders` | Not expected in public crawl | No | N/A | Protected | Separate run |
| `/admin` | Forbidden | No | N/A | Excluded | Expected absent |

Do not count `/admin` not appearing in a **public run** as a discovery failure when intentionally excluded.

### Step 9 — Cross-Check Real Responses

A path can appear in the Site Tree solely from a JavaScript reference while actual requests return 404/login. Label:

- `REFERENCED_ONLY`
- `REQUESTED_AND_OBSERVED`
- `APP_HANDLER_REACHED`
- `AUTH_INVALID`
- `OUT_OF_SCOPE`

Only items **validly evaluated against the test plan** count toward coverage.

### Step 10 — Export Evidence and Close the Run

Record run ID, ZAP version/add-ons, context/user, scope, seed URL, request budget, URL/route inventory, HTTP statuses, redirects/errors, stop reasons, and evidence references. Redact cookies, auth headers, and PII before sharing reports.

**Never conclude "DAST pass" simply because Traditional Spider completed.** Discovery feeds passive rules and separately approved targeted tests.

## 9. AJAX Spider/Browser Runbook: Making SPAs Visible

### 9.1. Preparing the Browser and Add-ons

Verify your ZAP version has:

- **AJAX Spider** or a suitable browser-driven discovery add-on.
- Browser engine/driver/Selenium support compatible with OS and runner.
- Correct proxy settings for the launched browser.
- TLS trust for the test target without broadly disabling verification.
- Headless/headed mode if needed and supported in CI.
- Verified application scope/role/auth context.

Never assume every ZAP Docker image ships identical Chromium/Firefox drivers and add-ons as a local workstation. Failure to launch a browser is a **setup failure**.

### 9.2. Selecting Areas Needing Browser Discovery

Example:

~~~text
Approved:
  /app/orders
  /app/orders/ORD-A101
  /app/profile

Explicitly excluded:
  /app/admin/payments
  /app/orders/bulk-delete
  /app/reports/export
  /logout
~~~

Attach role `customer-A`. Never enable "click all controls" when the app contains destructive or notification-sending actions.

### 9.3. Verify Authenticated Browser Before Crawling

1. Browser opens `/app/profile` through ZAP.
2. `GET /api/v1/profile` returns principal A per fixture.
3. ZAP History logs the request with right host/headers.
4. Browser does not stop on a login/SSO page.
5. Session remains valid for the PoC window.
6. One safe `Orders` action is allowed and generates the expected API request.

**If this check fails, do not run AJAX Spider on that context.** Fix auth/session/browser proxy first.

### 9.4. Limiting Event Interactions

When supported by the add-on, set max duration, max states/visits, concurrency, depth, click elements, or exclusions per version capabilities. Use app route fixtures to constrain:

~~~text
Allowed actions:
  click Orders tab
  open ORD-A101 detail
  filter list with static test condition

Disallowed:
  click Delete
  approve payment
  export customer data
  invite user
  logout
~~~

If the engine lacks fine-grained click policies, choose **human-designed scripted browser journeys** over blind AJAX Spidering.

### 9.5. Run and Monitor

Monitor these event categories:

- Client route changes.
- New XHR/fetch requests.
- Redirect chains.
- Browser console errors.
- 401/403/429/500 responses.
- New tabs/popups.
- Infinite scroll or polling.
- Session/CSRF token state.

When anomalies appear, stop and record the **reason** rather than continuing just because the crawler has budget left.

### 9.6. Cross-Checking UI State and Network Requests

| UI Action | Expected Network Request | Seen in History? | Valid Principal? |
| --- | --- | --- | --- |
| Login A | `GET /api/v1/profile` | Yes | A |
| Open orders | `GET /api/v1/orders` | Yes | A |
| Open `ORD-A101` | `GET /api/v1/orders/ORD-A101` | Yes | A |
| Filter open orders | `GET /api/v1/orders?status=open` | Yes | A |
| Open admin (excluded) | No request | No | N/A |

If the browser changes UI state yet proxy History shows no HTTP request, it may be a **client-side route** served from cache, a service worker, or a browser proxy bypass. Do not count the endpoint as tested.

### 9.7. Controlled Shutdown

After the run:

1. Save authorized site tree/HTTP history/reports.
2. Record visited UI states and observed HTTP endpoints.
3. Inspect fixture data state: no unexpected mutations occurred.
4. Flag unmatched expected routes with causes.
5. Record ZAP add-on/browser/driver versions.
6. Clean up test accounts/session artifacts per ROE.
7. Hand off the inventory to passive scan/targeted manual tests.

**AJAX Spider finishing does not guarantee all client routes or user roles were discovered.**

## 10. Purposeful Browser Automation When AJAX Spider Is Insufficient

### 10.1. When to Use Playwright/Selenium Instead of Blind Crawling

Browser automation is helpful when traversing a **designated UI sequence**:

~~~text
Login with test identity A
  → open Orders
  → filter state=open
  → select fixture ORD-A101
  → open read-only detail
  → verify API responses in proxy history
  → stop before Approve/Export/Delete
~~~

Compared with AJAX Spider picking actions on its own, deterministic scripts let you:

- Control **which buttons are clicked and in what order**.
- Wait precisely on a response/DOM state to avoid timing races.
- Verify **principal and fixtures**.
- Stop before side-effect controls.
- Produce repeatable CI evidence.
- Isolate tests by role/tenant without mixing sessions.

In return, scripts must be **maintained against UI selectors and state models**; they do not automatically discover unscripted flows.

### 10.2. Proxying Browser Traffic Through ZAP

Architecture:

~~~mermaid
flowchart LR
    A["Playwright/Selenium test flow"] --> B["Test browser isolated context"]
    B --> C["ZAP proxy (approved local port)"]
    C --> D["Authorized staging app"]
    D --> C
    C --> E["HTTP History + passive alerts"]
    E --> F["Route/method/role inventory"]
    F --> G["Coverage validation and CI report"]
~~~

If the browser **fails to route traffic through the ZAP proxy**, UI tests may still pass while ZAP History misses everything. Verify with **one positive control** before running the full suite.

### 10.3. Illustrative Playwright Script for a Read-Only Journey

~~~javascript
// CONCEPTUAL GUIDE: run only against authorized staging fixtures.
// Packages, selectors, and auth setup must be configured for your real project.
const { chromium } = require("playwright");

(async () => {
  const browser = await chromium.launch({
    headless: true,
    proxy: { server: "http://127.0.0.1:8080" }
  });

  const context = await browser.newContext({
    // Prefer trusting the approved test CA rather than disabling TLS.
    // Use a dedicated browser context for fixture-customer-A.
  });
  const page = await context.newPage();

  try {
    await page.goto("https://shop.example.test/app/orders", {
      waitUntil: "domcontentloaded"
    });

    // A pre-established, approved test login must already be valid.
    // Never embed credentials or bypass MFA/security controls.
    const principal = await page.evaluate(async () => {
      const response = await fetch("/api/v1/profile", {
        credentials: "include"
      });
      if (!response.ok) throw new Error("AUTH_BASELINE_FAILED");
      return await response.json();
    });
    if (principal.fixtureId !== "customer-A") {
      throw new Error("PRINCIPAL_MISMATCH");
    }

    // Project-specific selectors and expected API calls.
    await page.locator('[data-testid="orders-tab"]').click();
    const [response] = await Promise.all([
      page.waitForResponse((r) =>
        r.url().includes("/api/v1/orders") &&
        r.request().method() === "GET"
      ),
      page.locator('[data-testid="load-orders"]').click()
    ]);
    if (response.status() !== 200) throw new Error("ORDERS_NOT_REACHED");

    // Do not click pay, delete, export or invite actions.
  } finally {
    await context.close();
    await browser.close();
  }
})();
~~~

**Conditions and limitations of this example:**

1. `fetch` runs from the browser page context, yet service workers, cache, proxy bypass, or browser settings can still keep traffic out of ZAP. **Confirm requests appear in ZAP History**, not solely JS callbacks.
2. The script **does not perform login itself**. Without a pre-established fixture session, the expected outcome must be **AUTH_BASELINE_FAILED**, not "skip auth check."
3. If clicking `orders-tab` already triggers the API request, waiting on `load-orders` in the example may miss the event. In a real app, pair **the exact action known to trigger the request** with a `Promise.all` wait started beforehand.
4. `data-testid` selectors and the `fixtureId` field are **imaginary fixtures**, not a real app's API.
5. Browser CA trust must be configured properly; never enable `ignoreHTTPSErrors` unconditionally for production.
6. This is a **conceptual sample**, not executed/syntax-tested here; validate APIs and proxy behavior against your Playwright/ZAP versions.

### 10.4. Fixing Timing Races in Browser Scripts

A safer pattern for a request triggered **by the click itself**:

~~~javascript
// Illustrative fragment, executed after page/context/auth are set up.
const [ordersResponse] = await Promise.all([
  page.waitForResponse((r) =>
    r.url().includes("/api/v1/orders") &&
    r.request().method() === "GET"
  ),
  page.locator('[data-testid="load-orders"]').click()
]);

if (ordersResponse.status() !== 200) {
  throw new Error("ORDERS_HANDLER_NOT_CONFIRMED");
}
~~~

**HTTP 200 still requires application identity/handler evidence.** When APIs involve caches, service workers, or SSO responses, inspect fixture contents/correlation IDs. Avoid fixed `waitForTimeout(5000)` calls: they are both slow and brittle under server load variations.

### 10.5. Never Use Browser Automation to Bypass AuthN/AuthZ

Never:

- Forge another user's cookies.
- Bypass MFA/CAPTCHA on live applications.
- Disable CSRF.
- Load production session cookies into CI.
- Install fake proxy certificates on unrelated users' machines.
- Run browser automation against accounts you do not own.

Create **approved test fixtures/accounts**; if valid login cannot succeed, mark **AUTH_SETUP_INCOMPLETE** and fix test mechanics rather than routing around security controls.

### 10.6. Isolating Browser Contexts by Role/Tenant

A role-separated test:

~~~text
Context A:
  isolated cookies/storage
  identity: customer-A
  expected: GET /api/v1/orders/ORD-A101 → allowed

Context B:
  isolated cookies/storage
  identity: customer-B
  expected: GET /api/v1/orders/ORD-B202 → allowed

Negative authorized test:
  identity: customer-B
  target fixture: ORD-A101
  expected: access denied by application policy
~~~

Never run negative requests against someone else's real data. For stateful endpoints, prepare **cleanup/rollback**. In particular, **never treat a 403 from a WAF as confirming server AuthZ**; require handler/decision evidence per the app contract.

## 11. SPA and API: Where Spiders Can Miss Surface Area

### 11.1. SPA Routes Differ from REST Endpoints

A React app may navigate to:

~~~text
/app/orders
/app/orders/ORD-A101
/app/orders/ORD-A101/history
~~~

yet invoke endpoints:

~~~text
GET /api/v1/orders?status=open
GET /api/v1/orders/ORD-A101
GET /api/v1/orders/ORD-A101/events
~~~

Track **UI navigation and HTTP method/path** separately in your inventory. Traditional spiders may see only root HTML without APIs; AJAX Spider may see invoked APIs, yet **cannot know admin endpoints never opened in the UI**.

### 11.2. OpenAPI Import Complements Browser Discovery

If the API team provides a reviewed OpenAPI contract:

~~~yaml
# Hypothetical OpenAPI 3.x snippet, not a real app schema.
openapi: 3.0.3
info:
  title: Shop staging API
  version: "test-1"
paths:
  /api/v1/orders:
    get:
      operationId: listOrders
      responses:
        "200": { description: List of authorized orders }
  /api/v1/orders/{orderId}:
    get:
      operationId: getOrder
      parameters:
        - name: orderId
          in: path
          required: true
          schema: { type: string }
      responses:
        "200": { description: Authorized order detail }
        "403": { description: Forbidden by policy }
~~~

ZAP offers add-ons/importers for OpenAPI/REST depending on version. Importing a spec into a context helps **enumerate endpoints/parameters**; however, **successful import does not prove endpoints were called under the right role/session**. Imports may need a base URL and test data, so verify the contract against the deployed API.

### 11.3. GraphQL: One URL Hosting Many Operations

~~~http
POST /graphql HTTP/1.1
Host: api.shop.example.test
Content-Type: application/json
Authorization: Bearer <TEST_FIXTURE_TOKEN>

{"operationName":"OrderSummary","query":"query OrderSummary($id: ID!) { order(id: $id) { id status } }","variables":{"id":"ORD-A101"}}
~~~

A spider seeing only `POST /graphql` **does not mean** queries/mutations were evaluated. Inventory should record:

- Operation name/type (query/mutation/subscription).
- Variable types and fixtures.
- User/role/tenant.
- Response and handler evidence.
- Mutation side-effect classification.
- Introspection/schema import only when authorized and enabled by the app.

Never enumerate mutation names blindly on production outside ROE. A GraphQL mutation can send email, alter data, or charge payments.

### 11.4. WebSockets: HTTP Upgrade Is Not the Full Picture

A browser may open:

~~~text
wss://shop.example.test/ws/orders
~~~

ZAP HTTP History can record the handshake/upgrade, while subsequent **messages/frames** require dedicated observation via WebSocket-capable tools/add-ons in your version. When testing:

- Define WebSocket scope/hosts.
- Use legitimately logged-in account fixtures.
- Never assume `101 Switching Protocols` implies proper authorization on every subscription.
- Separate subscribe/unsubscribe/read-only frames from state-changing messages.
- Never send arbitrary frames outside ROE.
- Count coverage only when both operation and principal have evidence.

### 11.5. Hidden Endpoints and Path Guessing

Guessing/brute-forcing thousands of paths should not be treated as a default Spider step. Dictionary enumeration can trigger:

- WAF/IDS alerts and rate limiting.
- ROE violations.
- Log noise and staging load.
- Misread statuses (soft-404s).

If discovery needs to verify known endpoints **from documentation/app inventories**, seed **those exact authorized paths** instead of brute-forcing an entire domain.

### 11.6. Async Jobs and Download Links

An `Export` button may execute:

~~~text
POST /api/v1/reports/export    creates job
GET  /api/v1/jobs/{jobId}     polls
GET  /api/v1/reports/{id}/download  returns file
~~~

**Do not let blind crawlers click Export** unless side effects are approved. Use small fixtures, job quotas, and cleanup; you can import these endpoints into the inventory **without executing**. Separate **discovered contract** from **executed authorized testcase**.

### 11.7. JSON-Only POST APIs

Traditional spiders generally cannot infer:

- JSON body schemas.
- Required headers/content types.
- CSRF/session flows.
- Multi-step object creation.
- Role-specific authorization.

ZAP API importers/add-ons, recorded browser traffic, or scripted API testcases fit better. The goal is **valid in-scope requests** supplying reliable data to passive/targeted checks—not spamming malformed POSTs.

### 11.8. Client-Side Service Workers and Caching

SPAs/PWAs can:

- Cache API responses without sending new network requests.
- Transition DOM state without calling the backend.
- Render data from IndexedDB/localStorage.
- Issue background sync requests after pages close.

ZAP only observes **traffic actually crossing the proxy**. If the UI displays cached data, **do not mark "handler reached."** In staging, use clean browser profiles/controlled cache settings when allowed, noting how this differs from real user conditions.

## 12. Interpreting Browser/Crawler Responses Accurately

### 12.1. HTTP Status Alone Is Insufficient to Conclude

| Response | Could Mean | Check Further |
| --- | --- | --- |
| `200 HTML` | Real page, SSO/login HTML, or soft-404 | Content type, body marker, app handler |
| `200 JSON` | API result or gateway mock | Expected fixture, principal, correlation |
| `301/302` | Canonical URL, login redirect, out-of-scope | Location chain, session |
| `401` | Unauthenticated/expired session | Positive auth baseline |
| `403` | App authorization denied or WAF/CDN | Handler reached, known identity |
| `404` | Missing resource or deny-by-404 | Verify fixture existence, policy |
| `429` | Rate limit | Stop/backoff per ROE |
| `5xx` | Server error, overload, gateway | Stop condition, incident owner |
| `101` | WebSocket upgrade | Separate frames/scope/auth |

A `403` when user B tries reading order A proves **app AuthZ worked** only if you know the request used user B, object A existed, the request reached the handler, and denial fits policy. Spider discovery alone does not furnish all of that evidence.

### 12.2. Soft-404s and Error Pages Returning HTTP 200

An app returns:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html

<title>Page not found</title>
~~~

If the crawler treats this as a valid endpoint, route counts inflate. Distinguish:

- Observed URL.
- HTTP response.
- **Business-valid route**.
- App handler reached.
- Known fixture matched.

Do not filter out all 200 error-looking pages with a naive regex and claim complete handling; valid pages might contain phrases like "not found." Use positive controls.

### 12.3. WAF, CDN, and SSO Challenges

If the browser hits SSO or a WAF:

~~~text
GET /api/v1/orders → 403 WAF challenge
GET /api/v1/profile → 200 SSO login HTML
~~~

This means **the application is untested** because requests never reached the handler—not "the orders endpoint is secure." Do not bypass WAF/SSO; use authorized test configs or record the gap for the owner.

### 12.4. Redirects and Scope Drift

~~~text
shop.example.test
  → login.idp.example.invalid
  → shop.example.test/callback
~~~

An IdP on another host **is not automatically within ROE**. ZAP may see browser traffic without being permitted to spider/active-scan the IdP. Test login along approved SSO flows, exclude the IdP from attack targets, and separate **auth redirect observed** from **IdP authorized for scanning**.

### 12.5. Session Expiry Mid-Crawl

A run executes 120 requests:

~~~text
Requests 1–40: authenticated customer-A
Requests 41–120: redirected to /login
~~~

You cannot count all 120 requests as **authenticated coverage**. Track a **principal validity window**, split observed routes before/after expiry, and record `PARTIAL_AUTHENTICATED_COVERAGE`. Rerun with the right account/session once fixed if within ROE.

### 12.6. How Rate Limits Affect Reliability

If the crawler sends too fast, 429/503 responses cause:

- Routes to look "non-existent."
- Auth session lockouts.
- Backend APIs never processing requests.
- Reports reflecting only WAF/rate limits.

Under ROE, stop or throttle down with bounded backoff—never raise concurrency. When scoring coverage, rate-limited requests must **not count as executed business handlers**.

## 13. Measuring Discovery Coverage by Test Plan, Not URL Count

### 13.1. Four Types of Coverage to Distinguish

| Unit | Example | What Is Proven |
| --- | --- | --- |
| **Route discovery** | `GET /api/v1/orders` observed | One method/path discovered |
| **Identity coverage** | That route called as valid user A | Authenticated context A has evidence |
| **State/operation coverage** | `status=open` and `status=closed` | Two UI/API states exercised |
| **Security assertion coverage** | B cannot view A's object | Policy tested with verdict |

A spider can achieve **100% route discovery** across 10 routes with **0% cross-tenant authorization assertions** because A/B fixtures and negative cases were never created.

### 13.2. Simple Formula with the Right Denominator

Suppose a team approves 20 staging discovery testcases, and 14 are **validly evaluated**:

\[
\text{Valid discovery coverage}
=\frac{\text{validly evaluated planned cases}}
{\text{total planned cases}}\times100\%
=\frac{14}{20}\times100\%=70\%.
\]

**Never count** 200 static JS links as 200 evaluated routes. Each testcase needs actual execution evidence matching expected principal/state/handler.

### 13.3. Sample Matrix by Role and Operation

| ID | Role | Route/Method | UI/Action | Expected | Observed | Valid? |
| --- | --- | --- | --- | --- | --- | --- |
| D01 | Public | `GET /help` | Open link | 200 HTML | 200 HTML | Yes |
| D02 | Public | `GET /catalog` | Open link | 200 HTML | 200 HTML | Yes |
| D03 | Customer-A | `GET /api/v1/profile` | Login baseline | A profile JSON | A JSON | Yes |
| D04 | Customer-A | `GET /api/v1/orders` | Open Orders | A orders list | A list | Yes |
| D05 | Customer-A | `GET /api/v1/orders/ORD-A101` | Open detail | A101 | A101 | Yes |
| D06 | Customer-B | `GET /api/v1/profile` | Login baseline | B profile JSON | Login HTML | **No** |
| D07 | Customer-B | `GET /api/v1/orders` | Open Orders | B list | 302 login | **No** |
| D08 | Support | `GET /admin/audit` | Read-only scope | Authorized sample | Not run | **No** |

If a report only says "8 URLs found" without **role and observed/expected**, gaps D06–D08 stay hidden.

### 13.4. Positive Controls Prove the Tool Sees What It Must See

A discovery **positive control**:

~~~text
Given: authenticated customer-A test fixture
When: open safe Orders UI route via approved browser
Then:
  - GET /api/v1/profile returns A identity
  - GET /api/v1/orders reaches application handler
  - ZAP History records request
  - output contains expected test-order marker
  - no out-of-scope/destructive request occurs
~~~

If any condition fails, **do not mark the case PASS**. A ZAP run returning 0 alerts when the positive control fails provides zero assurance.

### 13.5. Separating "Discovered," "Tested," and "Verified"

Example:

~~~yaml
# Internal inventory, not native ZAP schema.
endpoints:
  - id: "API-ORDERS-READ"
    method: "GET"
    route: "/api/v1/orders/{id}"
    known_from: "OpenAPI"
    discovery_state: "DISCOVERED_BY_CONTRACT"
    http_observed: true
    principal_validated: true
    authz_test_evaluated: false
    security_verdict: "NOT_ASSESSED"
~~~

`http_observed: true` only confirms the request/response was seen, not that all role/tenant permutations were tested.

### 13.6. Avoid Adding Incompatible Coverage Units

Never add:

~~~text
10 HTML links
+ 8 SPA routes
+ 12 API method/paths
+ 3 GraphQL operations
+ 20 security assertions
= "53/53, 100% secure"
~~~

Those are **different units**. Report each layer as **planned vs validly evaluated**, highlighting critical gaps. Missing one checkout route can be far riskier than finding 50 help pages.

### 13.7. Confidence of Discovery

| Evidence | Appropriate Confidence Label |
| --- | --- |
| URL string inside JS bundle | **Reference only** |
| URL in OpenAPI spec | **Contract-defined** |
| Spider sent request and received response | **Observed request** |
| Browser walked UI state and got API fixture | **Flow-confirmed** |
| Request reached handler with verified principal | **Authenticated handler-confirmed** |
| Positive/negative business assertion via right fixture | **Policy-evaluated** |

This is an **expressive scale**, not a statistical confidence formula. Report `UNKNOWN` when unsure whether a request reached the app handler.

### 13.8. Coverage Reports Must Include Exclusions and Stop Reasons

Sample:

~~~yaml
discovery_summary:
  assessment_id: "ZAP-DISC-041"
  target_revision: "staging-R8"
  tool_version: "pinned-zap-version"
  add_on_versions: "recorded"
  allowed_scope:
    - "https://shop.example.test/app/**"
    - "https://api.shop.example.test/api/v1/**"
  principal: "customer-A"
  planned_cases: 20
  evaluated_cases: 14
  excluded_by_roe: 3
  not_evaluated: 6
  coverage: "PARTIAL"
  stop_reason: "session_expired_at_request_42"
  passive_alerts_observed: 2
  confirmed_vulnerabilities: "not_determined_by_discovery"
~~~

Do not add `excluded_by_roe` into `evaluated_cases` just to boost coverage. If a case falls outside authorized scope, record `EXCLUDED_BY_ROE` and compute the denominator from the **approved valid planned set**.

## 14. Discovery, Passive Scan, and Active Scan: Never Mix Them Up

### 14.1. Passive Scan Analyzes Recorded Traffic

As browsers and spiders send traffic through the proxy, ZAP can apply **passive scan rules** to requests/responses:

- Missing or misconfigured HTTP security headers.
- Cookies missing context-appropriate flags.
- Information disclosure in response headers/bodies.
- Certain application configuration signals.

Passive results **are detection signals**: verify against policy/context; a missing header on one response may be an intentional static asset or reverse proxy config depending on architecture. Rules depend on **observed traffic**: unvisited routes **cannot have their responses evaluated by passive scan**.

### 14.2. Active Scan Sends Active Payloads

Active scan can:

- Probe input variations and payloads.
- Repeat requests multiple times.
- Affect sessions, rate limits, and state.
- Risk triggering application errors or data side effects.

**Do not enable Active Scan by default during discovery**, especially on routes involving payments, mutations, admin, exports, or real data. When needed, run it as a **separate step**, under a **specific active-scan ROE**, with fixtures/rollback, an approver, and stop conditions.

### 14.3. Illustrating the Difference Through One Scenario

Suppose:

~~~http
GET /api/v1/orders/ORD-A101 HTTP/1.1
Host: api.shop.example.test
Authorization: Bearer <TEST_A_TOKEN>
~~~

Browser crawling can trigger this request. Passive scan can inspect headers/cookies and analyze the response. **Neither step checks whether user B is blocked from `ORD-A101`.** To verify object-level authorization:

- Confirm test fixture object A exists.
- Use authenticated identity B in a separate context.
- Send the approved testcase and verify handler/policy.
- Record the right verdict: allowed/denied/incomplete.
- Avoid touching real data or exceeding scope.

### 14.4. DAST Reports Should Separate at Least Five Fields

~~~text
Execution: COMPLETED / FAILED / CANCELLED
Discovery coverage: COMPLETE / PARTIAL / UNKNOWN
Passive scan: FINDINGS / NO_FINDINGS / NOT_EVALUATED
Active scan: NOT_SCHEDULED / APPROVED_AND_EXECUTED / FAILED
Security decision: REVIEW / BLOCK / ALLOW / WAIVER
~~~

If active scan was unauthorized, write `NOT_SCHEDULED_BY_ROE`, **not** `ACTIVE_SCAN_PASS`. If passive scan had 0 alerts yet the crawler never reached protected APIs, never write `DAST_CLEAN`.

### 14.5. Combining SAST to Spot What Is Still Missing

Semgrep or CodeQL can locate route handlers, custom authorization helpers, or unsafe sinks in source code. However:

- **SAST** does not prove a route is deployed/reachable.
- **DAST** does not prove an uncalled code path is safe.
- Source route inventories from SAST/code review can serve as an **expected coverage manifest** for ZAP.
- ZAP HTTP history checks which frontend routes are actually invoked.
- Both must be tied to **source commit/build/deployment revision** before comparison.

Never equate commit A's source scan with deployment B's DAST without provenance mapping.

## 15. Evidence, Reporting, and Triage in ZAP

### 15.1. Site Tree/History Is Not Automatically a Quality Test Report

A ZAP session can contain substantial noise:

- CSS/JS/images/CDNs.
- Login redirects/IdPs.
- Repeated polling.
- Health checks.
- API requests across multiple roles.
- Created/updated test data.

Exporting raw History straight as "all evaluated APIs" can mix out-of-scope URLs, PII, and duplicates. Before reporting, **normalize/deduplicate/annotate** against the test plan.

### 15.2. Artifacts Worth Retaining

| Artifact | Purpose | Must Protect |
| --- | --- | --- |
| **Run manifest** | Revision, user, scope, tool/add-ons | Contains no secrets |
| **Site Tree/URLs** | Discovered surface | Redact IDs/PII |
| **HTTP history subset** | Real requests/responses in scope | Redact cookies/bodies/headers |
| **Passive alerts** | Raw detection signals | Triage TP/FP |
| **AJAX/browser progress** | UI states/events/timing | Avoid secret screenshots |
| **Coverage matrix** | Expected vs observed vs valid | Keep method/role/context |
| **Stop/errors logs** | Timeouts, login failures, WAF/rate limits | Avoid sensitive logs |
| **Policy decision** | Why scan is complete/partial/blocked | Approval/owner/expiry |

Keep raw artifacts in an **access-restricted** location per policy, while PR summaries contain only **safe metadata** and links to restricted evidence.

### 15.3. One Normalized Record per Observation

~~~json
{
  "assessmentId": "ZAP-DISC-041",
  "source": "browser-assisted-crawl",
  "target": {
    "host": "shop.example.test",
    "deployment": "staging-R8"
  },
  "principal": "fixture-customer-A",
  "request": {
    "method": "GET",
    "path": "/api/v1/orders/{orderId}"
  },
  "evidence": {
    "httpObserved": true,
    "handlerConfirmed": true,
    "fixtureMatched": true,
    "responseStatus": 200,
    "rawRef": "restricted/ZAP-DISC-041/route-17"
  },
  "discoveryVerdict": "EVALUATED_FOR_THIS_ROLE_AND_STATE",
  "securityVerdict": "NOT_YET_ASSESSED"
}
~~~

This is a **self-defined illustrative schema**, not native ZAP JSON. Never put authorization bearers/tokens or real data response bodies into the record.

### 15.4. Distinguishing Alert and Issue Types

| Scenario | Appropriate Ticket Category |
| --- | --- |
| Cookie lacks `Secure` in verified response | Potential security finding, triage |
| ZAP browser driver fails to start | Scanner tooling incident |
| Session A expired, blocking protected APIs | Discovery coverage/auth setup issue |
| Scope regex excludes `/api/v1/orders` | Config/coverage gap |
| Browser click mutates test data outside plan | Safety incident/cleanup |
| API BOLA confirmed via A/B test roles | Application vulnerability |
| Report upload API returns 403 | Integration/permission issue |

Do not open a `Critical vulnerability` ticket solely because `ZAP failed to launch Chrome`. Tool outages may still be a **release blocker** if the assessment is mandatory.

### 15.5. Signs of False Positives and False Negatives

**False positive:** passive scan flags a missing header on a resource exempted by policy or added by a production proxy layer absent in capture; needs reviewer/evidence.

**False negative:** scanner misses an authz bug because it **was not logged in as the right user**, never reached the endpoint, or failed to model business objects. Often a **coverage failure** rather than a passive rule bug.

**Unknown:** report lacks data to conclude, such as WAF-blocked responses. Mark `NEEDS_INVESTIGATION` instead of guessing FP or pass.

### 15.6. Never Claim "Fix Verified" Simply Because a URL or Alert Vanished

An old finding disappears from a report when:

- The route was genuinely removed.
- Context include/exclude changed.
- Login stopped working.
- Session expired.
- Crawler timed out.
- An add-on/rule was disabled.
- Staging runs a different commit's build.
- The finding was genuinely fixed.

To conclude **FIXED_VERIFIED**, require **the exact test fixture/role/route, valid tool/scope, negative bug reproduction post-fix, and regression checks**, not merely "ZAP didn't show it this time."

## 16. ZAP Automation Framework and Packaged Scans in CI/CD

### 16.1. CI Discovery Differs from Letting a Browser Scan Production Blindly

A pipeline might execute:

~~~text
Build staging image from commit X
  → Deploy isolated staging revision X
  → Provision synthetic data/users A/B
  → Validate app health and authenticated controls
  → Start ZAP with context/scope/ROE
  → Traditional Spider for public and safe HTML
  → AJAX Spider or scripted browser journeys for approved SPA flows
  → Wait for passive processing
  → Export raw report, HTTP inventory, tool diagnostics
  → Validate discovery coverage and session identity
  → Triage signals, apply CI quality/release policy
  → Cleanup test fixtures and revoke ephemeral credentials
~~~

Prerequisites: **exact deployment artifact, approved scope, time/request budgets, and credential revocation**. If staging is not ready, never fall back to production.

### 16.2. What Is the ZAP Automation Framework?

ZAP provides the **Automation Framework** (when supported by add-on/version), using **plan jobs** to describe steps like context/environment, spider, browser/AJAX spider, passive scan wait, reports, and checks. Outcomes depend on:

- ZAP core/add-on versions.
- Installed job types and parameters.
- Browser/driver availability.
- Context/auth/user configuration.
- Test target/network permissions.
- Exit/error criteria of each job and the CI wrapper.

Never assume one YAML plan runs on every ZAP image or that all job types share identical parameter names.

### 16.3. Work-Structured Pseudoplan

~~~yaml
# LOGICAL MODEL, NOT runnable ZAP Automation Framework YAML.
discovery_plan:
  target: "https://shop.example.test"
  context: "shop-staging"
  authorized_role: "customer-A"
  source_deployment: "staging-R8"
  scope:
    include:
      - "/app/**"
      - "/api/v1/**"
    exclude:
      - "/logout"
      - "/api/v1/reports/export"
      - "/admin/destructive"
  jobs:
    - name: "verify-auth-baseline"
      expected_principal: "fixture-customer-A"
    - name: "traditional-spider"
      budget_ref: "ROE-readonly"
    - name: "browser-scripted-journey"
      route_fixture_ref: "customer-A-safe-orders"
    - name: "passive-processing-wait"
    - name: "export-raw-and-coverage"
    - name: "validate-evidence-and-exit-policy"
  active_scan: "NOT_SCHEDULED_BY_ROE"
~~~

In real systems, map each step to **supported job types, parameters, custom scripts, and evidence validators**. Never run a pseudoplan as native configuration.

### 16.4. Baseline Packaged Scan

ZAP ships packaged scans/scripts per distribution, such as **baseline scan**, **full scan**, and **API scan**. Check exact names and flags against your **ZAP version/container image**; do not assume they differ only in report format.

Illustrative command on public-safe staging within ROE:

~~~bash
# ILLUSTRATIVE ONLY: requires matching ZAP packaged scripts/image version,
# crawl-authorized target, and writable artifact directory.
zap-baseline.py \
  -t https://shop.example.test \
  -J zap-baseline.json \
  -r zap-baseline.html
~~~

Mandatory caveats:

- **Baseline scan does not cover authenticated SPA flows** or every API.
- Packaged baseline runs spider + passive rules; crawling **still sends HTTP requests** and can mutate data if the app has state-changing GETs/forms.
- If AJAX/browser discovery is required, verify option/add-on support and ROE permission rather than assuming baseline ran it.
- **Full Scan** or active scan is not the default for discovery; it carries higher risk and requires separate ROE.
- Packaged scan CLI exit codes reflect warnings/failures/config errors per flags, **not security verdicts**.
- HTML/JSON reports depend on format/template/version; validate integrity and origin.

### 16.5. Automation Framework via CLI When Supported

Some environments run plans via ZAP command-line mode with **`-autorun`** when Automation Framework is installed. Reference command:

~~~bash
# PLACEHOLDER: ./zap-automation.yaml must be a valid plan for the version.
# Do not execute without scope, add-ons, auth, and time limits.
zap.sh -cmd -autorun ./zap-automation.yaml
~~~

Executable `zap.sh` is a Unix distribution example; paths differ on Windows/containers. **Do not assume `-autorun` works without the Automation Framework add-on.** Test plan parsing, supported job types, and exit semantics in a **real configured runner** beforehand.

### 16.6. Separating Passive Wait from Discovery Done

After a spider/browser run, the passive analyzer may still be processing History. Exporting a report too early can miss passive alerts even though endpoints were visited.

~~~text
Spider complete: 12:00:00
AJAX/browser complete: 12:01:30
Passive rule queue complete: 12:02:10
Report exported: 12:02:15
~~~

Timestamps are illustrative only. Pipelines should use a **bounded wait or completion signal per add-on version**, rather than sleeping a fixed 2 seconds or waiting forever. If the passive queue fails to drain before timeout, record `PASSIVE_ANALYSIS_INCOMPLETE`.

### 16.7. One Job Has Multiple Independent Statuses

~~~yaml
# Normalized CI report, not a native ZAP status enum.
zap_ci_assessment:
  ci_run_id: "ci-041"
  source_commit: "abc1234"
  deployed_image_digest_ref: "sha256:<verified>"
  zap_version: "approved-version"
  context_scope: "shop-staging"
  browser_driver: "verified"
  principal: "customer-A"
  execution: "COMPLETED"
  auth_baseline: "PASS"
  discovery:
    planned_cases: 20
    evaluated_cases: 14
    status: "PARTIAL"
  passive_processing: "COMPLETED"
  passive_alerts: 2
  active_scan: "NOT_SCHEDULED"
  report: "VALID"
  quality_gate: "REVIEW_REQUIRED"
  security_verdict: "NOT_YET_DETERMINED_FOR_FULL_SCOPE"
~~~

**A completed ZAP run** does not prove all 20 cases were evaluated. Pipelines must reflect **quality and security dimensions** rather than one boolean status.

### 16.8. GitHub Actions/GitLab/Jenkins Integration Pattern

No single YAML fits every CI host. Logical steps:

1. Deploy a staging image **traceable to a commit**.
2. Supply test secrets via secret manager, **never granting elevated privileges to untrusted fork jobs**.
3. Run a ZAP container/runner with pinned version/digest.
4. Run **ROE-approved discovery** with bounded resources.
5. Save raw reports, HTTP inventory, and browser/auth diagnostics.
6. Run an **independent validator** for scope, auth, handlers, coverage, and report integrity.
7. Run the policy gate on confirmed issues, accepted risks, and gaps.
8. Upload redacted reports/summaries with proper access controls.
9. Clean up fixtures and rotate/revoke ephemeral credentials.

An artifact-archiving job succeeding **does not prove ZAP discovery was valid**. If the spider timed out and a wrapper used `continue-on-error`, the required gate must still evaluate the assessment as `PARTIAL/FAILED`.

### 16.9. When CI/CD Lacks a Browser

If the runner has no browser/driver:

- Traditional Spider can still run if **ROE and ZAP distribution** support it.
- Scripted API tests can generate traffic for ZAP proxy/passive processing.
- SPA UI coverage must be marked `NOT_EVALUATED_BY_BROWSER`.
- A separate reviewed browser-enabled runner can be added.
- Never report `AJAX_SPIDER_PASS` simply because the crawler job was skipped.

A system lacking a browser needs **evidence-backed alternatives**, not treating an HTML CLI scan as equivalent.

## 17. Discovery Quality Gates and Release Policies

### 17.1. Two Independent Control Gates

**Gate A — Assessment Quality:**

- ROE/scope applied.
- Correct staging revision/artifact.
- Compatible ZAP/tool/add-ons/browser versions.
- Target health/handler reachable.
- Authentication/role baseline passes.
- Planned discovery cases executed within budget.
- Passive processing/report integrity meet policy.
- No safety stops or out-of-scope traffic.

**Gate B — Security Outcomes:**

- Passive/active results triaged appropriately.
- No open confirmed policy-violating findings without valid exceptions.
- Urgent unknowns handled per release rules.
- Risk acceptances carry approval/scope/expiry.
- Fix verification matches exact artifact.

If assessment quality fails, **never conclude there are no vulnerabilities**. If real findings exist, **never discard them merely because partial discovery failed**.

### 17.2. Illustrative Decision Matrix

| Discovery Quality | Findings | Potentially Appropriate Decision |
| --- | --- | --- |
| Complete within approved scope | No actionable finding | `ALLOW_IN_EVALUATED_SCOPE` |
| Complete | Confirmed open high issue | `BLOCK_SECURITY` |
| Complete | Unverified review-only alert | `REVIEW_REQUIRED` |
| Partial because session B expired | 0 alerts | `BLOCK_QUALITY/REVIEW` per policy |
| Partial because scope missed billing endpoint | 1 other confirmed issue | `BLOCK_SECURITY_AND_QUALITY` |
| Failed due to browser driver | No usable results | `BLOCK_ASSESSMENT` |
| Complete, yet report on wrong deployment | Any alerts | `BLOCK_PROVENANCE` |
| Not scheduled because PR event skips DAST | No report | `NOT_SCHEDULED_FOR_EVENT`, not PASS |
| Failed, but approved outage waiver exists | Unknown security status | `WAIVER_APPROVED_WITH_GAP`, never fake clean |

These statuses are **illustrative internal schemas**, not official ZAP exit codes. Policies must be organization-approved and consistently enforced.

### 17.3. Never Use Packaged Script Exit Code as the Sole Verdict

A ZAP packaged scan can exit non-zero for **warning policies**, or non-zero for tool/config/network failures depending on flags/version. In CI:

1. Preserve the original process exit code.
2. Check whether reports/diagnostics exist and are valid.
3. Verify scope, auth baseline, and request/route coverage.
4. Separate raw alerts from confirmed TP/FP.
5. Apply the release policy independently.

**"Exit 0 ⇒ secure app" is wrong**; **"non-zero ⇒ definite vulnerability" is also wrong.**

### 17.4. A Quality Gate Capturing Multiple Reasons

~~~python
# Conceptual pseudocode, not a real ZAP implementation.
def evaluate_discovery(run, policy):
    quality = []
    security = []

    if run["deployment"] != run["expected_deployment"]:
        quality.append("PROVENANCE_MISMATCH")
    if run["scope_status"] != "VALID":
        quality.append("SCOPE_INVALID")
    if run["auth_baseline"] != "PASS":
        quality.append("AUTH_BASELINE_FAILED")
    if run["coverage_status"] != "COMPLETE":
        quality.append("DISCOVERY_COVERAGE_INCOMPLETE")
    if run["report_integrity"] != "VALID":
        quality.append("REPORT_INVALID")

    for finding in run.get("triaged_findings", []):
        if (finding["verdict"] == "CONFIRMED"
                and policy.blocks(finding)
                and not policy.has_valid_exception(finding)):
            security.append(finding["id"])

    return {
        "quality_reasons": quality,
        "security_reasons": security,
        "decision": (
            "BLOCK" if quality or security
            else "REVIEW_REQUIRED" if run.get("urgent_unknowns")
            else "ALLOW_IN_EVALUATED_SCOPE"
        )
    }
~~~

This uses unimplemented `policy.*` helpers and does not parse ZAP reports directly; a real system needs schema validation, artifact signatures, setup-failure taxonomies, ROE/waiver handling, and reliable policy data. It illustrates **preserving both quality and security reasons simultaneously**, without returning early and hiding other findings.

### 17.5. A Waiver Does Not Mean the Scan Completed

When a browser driver breaks yet release urgency exists, organizations may apply a **scanner outage waiver** if policy allows. It must document:

- Affected routes/roles/states left unassessed.
- Authorized approver.
- Source/deployment and environment.
- Compensating controls, expiry, and recovery plan.
- Mandatory rerun condition.

**Never convert `NOT_EVALUATED` into `PASS`.** A coverage-gap waiver also never excuses a confirmed BOLA/SQL injection in other results.

### 17.6. Giving PR Feedback Without Fabricating Inline Vulnerabilities

A GitHub/GitLab/Jenkins pipeline might report:

~~~text
ZAP discovery: PARTIAL
Authentication: customer-A valid, customer-B not established
Routes: 14/20 planned cases valid
Passive alerts: 2 unverified
Active scan: NOT SCHEDULED
Quality gate: REVIEW_REQUIRED
Evidence: restricted CI artifact ZAP-DISC-041
~~~

This is a **custom PR/check summary**. Never attach a CodeQL SARIF report to ZAP DAST traffic pretending to have source line numbers. Since ZAP findings center on **HTTP URL/method/parameter**, use typed HTTP evidence and an appropriate DAST tracker/report.

## 18. Troubleshooting When Spider/Browser Discovery Falls Short

### 18.1. Triage Systematically Instead of Trying Every Button

| Symptom | Possible Cause | Next Step |
| --- | --- | --- |
| ZAP sees no browser traffic | Proxy bypass, profile/client config | GET positive control through proxy |
| Spider sees only homepage | Undiscoverable links, narrow scope | Inspect HTML, try browser/contract |
| AJAX Spider fails to run | Missing/incompatible browser driver/add-on | Pin/check versions, approved runner |
| Browser sees only login page | Bad cookies/session/SSO/CSRF | Fix authenticated baseline |
| API responses are 200 HTML | Login/soft-404, reverse proxy | Check content type/fixtures/handler |
| Browser clicks show no XHR | Cache/service worker or wrong action | Compare browser network and ZAP History |
| Repeated 403 requests | App policy or WAF | Identify handler, role, ROE |
| 429/503 spikes | Budget/quota exceeded | Stop, reduce concurrency per ROE |
| URL count grows endlessly | Calendar/query/pagination trap | Tighten scope, normalize, cap requests |
| Unexpected emails/payments/exports | Side effect from browser event | Stop and run incident/cleanup |
| GraphQL operations undiscovered | Looking only at `/graphql` path | Add approved operation-level cases |
| PR check green yet report missing | Wrapper/`continue-on-error` hid failure | Independent quality gate |

Never try to solve **401 authentication failures** by sending thousands of password guesses; that is a **setup failure**, not a brute-force test.

### 18.2. An 8-Step Investigation Runbook

1. **Check ROE:** scope, target, accounts, prohibited actions, stop criteria.
2. **Check target:** exact staging revision, health/response, redirects/WAF.
3. **Check proxy:** known GET appears in ZAP History.
4. **Check identity:** profile JSON/correlation matches principal fixture.
5. **Check context:** includes/excludes and seed URLs are accurate.
6. **Check tool/browser:** ZAP core/add-on/browser driver versions, logs, timeouts.
7. **Check inventory:** expected route/role/state vs observed; classify gaps.
8. **Fix smallest root cause and retest:** never disable auth/CSRF or expand scope beyond ROE.

### 18.3. Sample Incident Record

~~~yaml
incident:
  assessment: "ZAP-DISC-041"
  component: "browser-discovery"
  target: "shop-staging-R8"
  principal: "fixture-customer-A"
  symptom: "AJAX Spider crawled only login page"
  observed:
    authenticated_profile_request: "302 /login"
    scope: "valid"
    proxy_visibility: "pass"
  root_cause_status: "AUTH_SETUP_FAILED"
  affected_planned_cases: 12
  security_conclusion: "NOT_EVALUATED_FOR_PROTECTED_SCOPE"
  owner: "QA automation and AppSec"
  evidence_ref: "restricted/incident/ZAP-DISC-041"
~~~

**Never put passwords, cookies, tokens, or response PII in incidents.** `302 /login` is much better evidence than "ZAP is broken."

### 18.4. Human Error: Confusing Authentication with Authorization

A `403` may mean the user **lacks admin permission** (correct) or the browser **was not logged in**, blocked by WAF, missing CSRF, or wrong tenant context. Require:

- Positive controls A→A / B→B.
- Request identity with the right role.
- Target object belonging to fixtures.
- Application handler/decision evidence.
- Expected result per policy.

Only then classify a negative permission test. **Spiders cannot infer business ownership** from an HTTP status alone.

### 18.5. Retrying Does Not Fix Misconfiguration

- Missing browser driver → install/configure matching version.
- Wrong scope regex → fix includes/excludes, test fixtures.
- Expired token → reauthenticate via authorized flow.
- API 429 → lower request rate or stop per ROE.
- Invalid ZAP report → fix exporter/format.
- Unscripted UI route → add deterministic journey.
- Static HTML link missed by crawler → inspect seeds/parser.

**Do not rerun 100 times with the same broken config** or raise speed when the server already returns 429.

## 19. Multi-Role and Controlled State Scenarios

### 19.1. Why Separate Discovery Runs?

UIs can vary by identity and role:

~~~text
Public:          /help, /catalog
Customer-A:      /app/orders, /app/profile
Customer-B:      /app/orders, /app/profile
Support:         /support/tickets, /support/customer-view
Admin:           /admin/audit, /admin/settings
~~~

If AJAX Spider only runs as customer A, you cannot infer the support/admin UI. Yet reusing one browser profile across roles causes **session contamination**, and scanning admin without approval carries high risk. **Each role needs its own test plan, context/session, and explicit ROE inclusion.**

### 19.2. Partitioning Runs by Privilege

| Run | User | Scope | Allowed Actions | Prohibited |
| --- | --- | --- | --- | --- |
| PUBLIC-01 | Anonymous | Public HTML | Read links | Mutations/checkout |
| CUSTOMER-A-01 | Fixture A | A's orders/profile | Read A fixtures | Delete/export/payment |
| CUSTOMER-B-01 | Fixture B | B's orders/profile | Read B fixtures | Delete/export/payment |
| SUPPORT-01 | Fixture support | Read-only support subset | View synthetic cases | Edit users |
| ADMIN-01 | Separate ROE only | Limited audit routes | Approved read-only audit | Settings/keys changes |

Do not assume every app needs an admin spider; this requires separate authorization and approval.

### 19.3. Object-Level Authorization Is Not Proven by Crawling

Once browser discovery spots `GET /api/v1/orders/{orderId}`, build:

| Principal | Object | Expected | Test Type |
| --- | --- | --- | --- |
| Customer A | `ORD-A101` | Allow | Positive baseline |
| Customer B | `ORD-B202` | Allow | Positive baseline |
| Customer A | `ORD-B202` | Deny by policy | Cross-tenant negative |
| Customer B | `ORD-A101` | Deny by policy | Cross-tenant negative |
| Support | `ORD-A101` | Per ROE/policy | Role-specific |
| Anonymous | `ORD-A101` | Unauthenticated denied | AuthN baseline |

Use **synthetic fixtures only**, never enumerating real IDs. A deny response reflects **server policy** only when identity, object existence, and handler are verified; WAF/SSO denials do not suffice.

### 19.4. Controls Exist in UI That Operators Must Not Click

~~~text
Order details:
  view          → approved
  history       → approved
  cancel        → excluded
  refund        → excluded
  approve       → excluded
  export        → excluded
  delete        → excluded
~~~

A crawler can **detect a control** without being allowed to execute mutations during a discovery run. Normalized record:

~~~yaml
operation:
  route: "/api/v1/orders/{orderId}/refund"
  method: "POST"
  discovery: "SEEN_IN_UI_CONTRACT"
  execution: "NOT_PERMITTED_FOR_THIS_RUN"
  security_test: "REQUIRES_SEPARATE_APPROVED_FIXTURE"
~~~

Never count `SEEN_IN_UI_CONTRACT` as `POST handler evaluated`.

### 19.5. Verifying No Unexpected Side Effects Occurred

Before and after scanning, inspect selected counters/fixture states:

~~~text
Before:
  test_orders: 3
  test_invoices: 0
  sent_test_notifications: 0

After:
  test_orders: 3
  test_invoices: 0
  sent_test_notifications: 0
~~~

These are **illustrative QA indicators**, not the only approach. If unexpected mutations appear: **stop, investigate, clean up, file an incident record**—do not keep going to raise coverage.

### 19.6. When Fixtures Are Altered by Another Job

An API may return 404 because a parallel test modified/deleted the fixture. Conclude `TEST_DATA_UNAVAILABLE`, not "authorization pass" or "route vanished." Use per-run namespaces, limit concurrent mutations, and maintain fixture consistency.

### 19.7. Deep Links in SPAs Have Preconditions

Route `/app/orders/ORD-A101` may work when navigated from the list yet fail when opened in a new tab due to client router/server fallback or cached state. Crawlers should log **preconditions and visited UI states** rather than classifying every navigation failure as a vulnerability. If expected APIs could not be called, log a **coverage gap**.

### 19.8. Accurate Scoped Conclusion for a Single Run

~~~yaml
run:
  id: "CUSTOMER-A-01"
  target: "staging-R8"
  scope: "authorized customer-A read-only flows"
  authentication: "PASS"
  browser_visibility: "PASS"
  planned_cases: 8
  valid_cases: 8
  side_effect_check: "PASS"
  verdict: "COMPLETE_FOR_CUSTOMER_A_SCOPE"
  overall_application_security: "NOT_DETERMINED"
  other_roles:
    customer_B: "SEPARATE_RUN_REQUIRED"
    support: "OUTSIDE_THIS_RUN"
~~~

**Complete for one role/scope** is a useful bounded conclusion; never inflate it into "whole-application DAST completed."

## 20. Case Study: Traditional Spider Sees Login, Browser Sees Orders API

### 20.1. Hypothetical Context

Application `shop.example.test` has a React SPA, a Java/Spring REST backend, two test accounts A/B, and staging revision `R8`. ROE permits only **read-only discovery**, forbidding `POST /api/v1/reports/export` because it creates jobs and data. CI provides ZAP and a browser engine when compatible add-ons/drivers exist.

Goal: **discover the Orders/Profile area**, measure evidence-backed coverage, and feed traffic to passive scan—without running active scan or payment operations.

### 20.2. Planned Testcase Matrix

| ID | Role | Method/Path | Step | Expected |
| --- | --- | --- | --- | --- |
| C01 | Public | `GET /` | Open homepage | 200 HTML |
| C02 | Public | `GET /help` | Follow link | 200 HTML |
| C03 | Public | `GET /catalog` | Follow link | 200 HTML |
| C04 | A | `GET /api/v1/profile` | Auth baseline | A principal |
| C05 | A | `GET /api/v1/orders` | Click Orders | A orders |
| C06 | A | `GET /api/v1/orders/ORD-A101` | Open detail | A101 |
| C07 | B | `GET /api/v1/profile` | Auth baseline | B principal |
| C08 | B | `GET /api/v1/orders` | Click Orders | B orders |
| C09 | B | `GET /api/v1/orders/ORD-B202` | Open detail | B202 |
| C10 | A | `GET /api/v1/orders/ORD-B202` | Separate authorized policy test | Deny at app |
| C11 | B | `GET /api/v1/orders/ORD-A101` | Separate authorized policy test | Deny at app |
| C12 | Any | `POST /api/v1/reports/export` | **Do not execute** | Excluded by ROE |

**Note:** C10/C11 are **post-discovery authorization tests**, not tests AJAX Spider reliably generates on its own. C12 must **never execute** in either public or authenticated crawls.

### 20.3. First Traditional Spider Run

The crawler starts at `/` and sees:

~~~text
GET /            → 200 HTML
GET /help        → 200 HTML
GET /catalog     → 200 HTML
GET /login       → 200 HTML
~~~

`/api/v1/orders` is missing. Likely cause: Orders frontend uses JavaScript + browser state with no static anchors. **Conclusion:** public HTML scope succeeded, yet **protected SPA coverage is unestablished**—not "0 API findings."

### 20.4. Second Browser Crawl Loses Session

AJAX Spider opens Orders, yet the request sends:

~~~http
GET /api/v1/orders HTTP/1.1
Host: shop.example.test
Cookie: <expired-test-session>
~~~

Receiving:

~~~http
HTTP/1.1 302 Found
Location: /login
~~~

The Site Tree may list the Orders route, yet principal A is **invalid** and the Orders handler **was never evaluated**. Classify `AUTH_BASELINE_FAILED`, C04–C06 `NOT_EVALUATED`, without incrementing valid coverage counts.

### 20.5. Fixing Config Without Disabling Security Controls

The team performs:

1. Log in via **approved test account A**.
2. Configure ZAP context/session/browser mechanism per version.
3. Confirm `GET /api/v1/profile` returns fixture A.
4. Confirm requests/responses appear in ZAP History.
5. Keep CSRF/SSO functional without bypassing production controls.
6. Use a scripted browser journey to open Orders and `ORD-A101`.
7. Keep `/reports/export` and all mutation buttons excluded.

Never use real tokens or brute-force credentials to fix login flows.

### 20.6. Browser Works Properly for A

~~~text
GET /api/v1/profile          → 200 JSON, fixture A
GET /api/v1/orders           → 200 JSON, A orders
GET /api/v1/orders/ORD-A101  → 200 JSON, A101
~~~

**200 is not enough**: the team must confirm response fixtures and handler/correlation IDs. ZAP History is only one evidence layer.

### 20.7. B Needs a Separate Session

When testing B, a browser profile accidentally reuses A's cookie:

~~~text
Requested: customer-B baseline
Observed:  profile.fixtureId = customer-A
Verdict:   IDENTITY_MISMATCH / INVALID_B_RUN
~~~

Never treat A's response as evidence "B accessed A's data"; this is a **broken test setup**. Create an isolated browser context/session B, verify B→B, and only then run B→A negative testcases under separate ROE.

### 20.8. Passive Findings Are Candidates

After valid discovery, ZAP may report:

~~~yaml
# Sample observations, not native ZAP output.
passive_observations:
  - id: "ZAP-PASSIVE-01"
    category: "missing response security header"
    route: "/app/orders"
    verdict: "NEEDS_REVIEW"
  - id: "ZAP-PASSIVE-02"
    category: "cookie attribute"
    route: "/login"
    verdict: "NEEDS_REVIEW"
~~~

TP/FP is not yet decided. **Do not treat passive alerts as proof of BOLA**, since BOLA requires policy testing with test identities/fixtures.

### 20.9. End-of-Run Coverage

Suppose the team measures:

| Group | Planned | Valid | Interpretation |
| --- | ---: | ---: | --- |
| Public C01–C03 | 3 | 3 | Traditional Spider sufficient |
| Customer A C04–C06 | 3 | 3 | Browser flow valid |
| Customer B C07–C09 | 3 | 2 | One case timed out |
| Cross-user C10–C11 | 2 | 0 | Separate test not yet run |
| Export C12 | Excluded | 0 | Outside ROE |

Cases C01–C11 represent 11 planned in-scope items, of which 8 are valid:

\[
\frac{8}{11}\times100\%\approx72{,}7\%.
\]

**72.7% does not mean "72.7% of the application is secure"**; it is only the **share of planned cases with valid evidence**. C12 was not executed and is recorded as excluded rather than added to the denominator.

### 20.10. Bounded Gate Report

~~~yaml
# Illustrative internal summary.
assessment:
  id: "ZAP-DISC-042"
  deployment: "staging-R8"
  traditional_spider: "COMPLETE_FOR_PUBLIC_SCOPE"
  browser_spider: "PARTIAL_FOR_AUTHENTICATED_SCOPE"
  planned_in_scope_cases: 11
  valid_cases: 8
  excluded_by_roe: ["C12_EXPORT"]
  passive_alerts: "TWO_NEED_REVIEW"
  active_scan: "NOT_SCHEDULED"
  security_testing_missing:
    - "customer-B route"
    - "cross-user authorization C10/C11"
  release_assessment: "REVIEW_REQUIRED_BY_EXAMPLE_POLICY"
  owners: ["QA automation", "API authz owner", "AppSec"]
~~~

**Never report a generic "ZAP PASS."** Public discovery may be complete while authenticated coverage remains partial and authorization assertions are still missing.

### 20.11. Lessons Learned

- Traditional spiders suit HTML links yet miss SPA interactions.
- Browser crawling helps observe XHR/fetch without automatically guaranteeing authentication.
- Discovered URLs/HTTP 200 do not suffice for role/handler coverage.
- Excluded destructive operations **must never run accidentally**.
- Passive findings need triage; AuthZ needs dedicated cases.
- CI preserves both **valid observations and gaps**, avoiding false clean passes on partial scans.

## 21. 10-Step PoC: Proving Spider and Browser Discovery Add Real Value

### Step 1 — Document Goals and Prohibitions Before Running

~~~yaml
# Illustrative PoC manifest, not a ZAP Automation Framework file.
purpose: "Compare traditional and browser-assisted discovery"
target: "https://shop.example.test"
deployment: "staging-R8"
authorization: "owner-approved staging ROE"
accounts: ["fixture-customer-A", "fixture-customer-B"]
allowed:
  - "safe read-only HTML navigation"
  - "approved customer orders UI"
  - "authorized synthetic A/B testcases"
forbidden:
  - "real users/customer data"
  - "destructive admin actions"
  - "bulk exports or actual payments"
  - "active scan without separate approval"
budget: "specified in approved ROE"
output: "route-role inventory + redacted ZAP evidence + coverage"
~~~

Without ROE or an approved staging target, do not run. **Never start from a domain without a clear owner.**

### Step 2 — Build a Ground-Truth Inventory

Create the expected routes/UI states list before looking at ZAP output:

~~~text
GET /help                Public HTML
GET /catalog             Public HTML
GET /api/v1/profile      Auth baseline per user
GET /api/v1/orders       Authenticated list
GET /api/v1/orders/{id}  Object detail for fixture
POST /graphql            Only approved query operations
GET /app/orders          SPA UI navigation
POST /api/v1/reports/export  explicitly excluded (not executed)
~~~

Paths/methods must reflect the **fixture's application contract**, not guesses. Separate **required planned cases**, **optional**, and **excluded by ROE**.

### Step 3 — Pin Tools and Environment

Record:

~~~text
ZAP core version:
Spider add-on version:
AJAX Spider add-on version:
Selenium/browser driver version:
Browser name/version:
Runner/container digest:
Application deployment digest:
Target host/scheme:
Context name and include/exclude:
User fixture/secrets reference:
Request/duration/concurrency budget:
Date and responsible owner:
~~~

When comparing traditional vs AJAX, use the **same deployed artifact/scope/identity**, even though engine/driver costs differ. If an add-on is missing on the runner, mark **NOT_AVAILABLE** rather than treating the test as passed.

### Step 4 — Verify Connectivity and Basic Scope

- Open `GET /help` via ZAP proxy in the browser.
- Confirm History records the request for the right target.
- Confirm the response is real fixture content, not login/WAF/soft-404.
- Test include/exclude against a few out-of-scope URLs.
- Finalize stop conditions.

If even the positive public route does not appear in History, **fix proxy/network/TLS** before running any crawler.

### Step 5 — Traditional Spider Public Fixtures

Run on `/help` and `/catalog` with a small budget; record:

- Seed, context, depth/duration/request count.
- Discovered/observed URLs.
- Unexpected redirects/errors.
- Out-of-scope requests (expected: none).
- Comparison against expected public route inventory.

**Do not mark traditional FAIL solely because it cannot execute a JS-heavy SPA** if the initial use case/scope was public HTML discovery; document the limitation.

### Step 6 — Auth Baseline for Customers A and B

Log into account A legitimately in a separate browser context; verify `GET /api/v1/profile` and fixture A's owned order. Repeat for B in an independent context B.

If browser B carries principal A, mark `IDENTITY_SETUP_FAILED`. Never run cross-user negative assertions without valid positive baselines.

### Step 7 — AJAX Spider/Browser Journey for SPA

Pick one:

- AJAX Spider when the engine can constrain actions tightly enough per ROE.
- Playwright/Selenium scripted journeys when mutation controls must be avoided.

Observe:

- Visited SPA routes.
- GET requests generated by the browser.
- HTTP history and content types.
- Authenticated principal.
- Timing/JS console errors.
- Out-of-scope traffic and side effects.

Do not increase browser concurrency when staging returns 429 or unexpected mutations occur.

### Step 8 — Reconcile OpenAPI/GraphQL/WS Gaps

If the inventory includes REST endpoints without UI links:

- Import/read OpenAPI contracts using approved, supported ZAP add-ons.
- Record `DISCOVERED_BY_CONTRACT` separately from `REQUESTED_AND_OBSERVED`.
- For GraphQL, execute only **approved query operations** on fixtures, never forbidden mutations.
- For WebSockets, record handshakes/frames when add-on and ROE allow.
- Never brute-force hidden paths.

Build the coverage matrix by **method+route+role+state**, not total URLs.

### Step 9 — Safely Inject Failure Paths

| Test ID | Injection on Fixture/Runner | Expected |
| --- | --- | --- |
| P01 | Browser proxy bypass | `TRAFFIC_NOT_OBSERVED` |
| P02 | Expired session fixture | `AUTH_BASELINE_FAILED` |
| P03 | ZAP context regex excludes API | `COVERAGE_GAP` |
| P04 | AJAX driver unavailable | `BROWSER_SETUP_FAILED` |
| P05 | Infinite calendar path | Request cap/stop |
| P06 | 429 from mock staging | Backoff/stop, partial |
| P07 | UI tries clicking mock mutation button | Action blocked by approved flow |
| P08 | Deliberately truncated ZAP report | `REPORT_INVALID` |
| P09 | Wrong deployment revision | `PROVENANCE_MISMATCH` |
| P10 | Incomplete passive processing | `PASSIVE_INCOMPLETE` |
| P11 | Browser principal A reused for B | `IDENTITY_MISMATCH` |
| P12 | API-only route absent from UI | `KNOWN_NOT_EXECUTED` |

All injections occur **only on synthetic environments/mocks**, never harming production, blocking real users, or exceeding ROE.

### Step 10 — Close the PoC and Record the Application Verdict

~~~text
PoC target/revision:
Approved scope and exclusions:
ZAP core/add-ons/browser versions:
Traditional spider expected/observed:
AJAX/browser expected/observed:
Authentication/principal validity:
REST/GraphQL/WebSocket known gaps:
Planned vs valid cases:
Safety/side-effect results:
Passive processing and alerts:
Active scan status: NOT_SCHEDULED unless explicitly approved
Raw report integrity and restricted refs:
Failure-path test outcomes:
Performance/request budget:
Result: PASS_FOR_SCOPE / PARTIAL / FAIL / NEEDS_REVIEW
Owners and next actions:
~~~

A PoC returning `PARTIAL` is an honest outcome when the browser could not enter a mandatory route. Do not force a PASS by dropping cases from the planned set after seeing the results.

## 22. Scenario Exercises and Suggested Answers

Each scenario below is **hypothetical for skill practice** and requires no testing on live apps. Identify: **appropriate discovery method, evidence status, and next action**.

### Scenario A — Traditional Spider Sees Only the Homepage

An SPA has a JavaScript `Orders` button. ZAP's traditional spider finds 3 HTML links and misses `/api/v1/orders`.

**Suggestion:** Likely a traditional crawler limitation, not proof the API does not exist. Use AJAX Spider or an authorized scripted browser journey, verifying HTTP traffic and handler.

### Scenario B — AJAX Spider Runs Without a Browser Driver

CI logs report browser launch failed; yet the pipeline still outputs an empty JSON file.

**Suggestion:** `BROWSER_SETUP_FAILED`, not zero findings. Check ZAP/add-on/driver versions and image; never mark SPA coverage complete.

### Scenario C — Browser Loads UI, Yet ZAP History Has Zero Requests

Playwright passes and the page renders Orders, yet ZAP shows zero traffic.

**Suggestion:** Check browser proxy, service workers/cache, and positive controls. `UI_AUTOMATION_PASS` differs from `ZAP_TRAFFIC_OBSERVED`. Do not count backend routes as evaluated.

### Scenario D — Profile API Returns 200 Login Page

`GET /api/v1/profile` returns 200 HTML saying "Sign in."

**Suggestion:** Auth baseline failed; never conclude the user is authenticated from status 200. Check content-type, expected JSON fixture ID, and handler/correlation.

### Scenario E — Crawler Clicks Logout

After 15 requests, the spider clicks `/logout` and all remaining routes redirect to login.

**Suggestion:** Exclude logout per ROE, re-verify fixtures, and rerun. Post-logout traffic does not count as authenticated coverage; never call the scan clean.

### Scenario F — Two Browser Tabs Share a Cookie Jar

The team tests user A and B in two tabs of the same profile. Request B actually carries A's identity.

**Suggestion:** `IDENTITY_MISMATCH/SETUP_INVALID`. Use isolated contexts and verify A/A and B/B baselines before testing B→A policy.

### Scenario G — Crawler Sees 403 and Reports "AuthZ PASS"

User B accesses `ORD-A101` and receives 403 from an edge WAF.

**Suggestion:** A WAF denial does not prove application object-level policy. Require handler reached, principal B, existing fixture object A, and an approved policy assertion.

### Scenario H — Calendar Generates 100,000 URLs

The spider follows `/calendar?date=...` to every subsequent day without stopping.

**Suggestion:** Crawl trap. Stop at budget, add exclusions/canonicalization and representative seed dates. High URL counts are not evidence of broad coverage.

### Scenario I — React Route Changes Without Network Requests

The browser opens `/app/orders/ORD-A101`, but data comes from a service worker cache.

**Suggestion:** UI state visited, **backend request not observed**. Inspect network/cache/handler before marking the route evaluated; use a clean profile in staging if allowed.

### Scenario J — GraphQL Appears as a Single URL

Site Tree shows `POST /graphql`, while the product has 30 operations.

**Suggestion:** One path is not coverage of 30 operations. Use approved GraphQL schema/operation fixtures, recording operation name/type/role and mutation side effects.

### Scenario K — WebSocket Upgrade 101 Counted as "Entire Socket Secure"

ZAP records `101 Switching Protocols` for `/ws/orders` without recording messages.

**Suggestion:** Proves handshake only, with zero frame/subscription/security assertions. Use WebSocket inspection when permitted by add-on/ROE and distinguish message types.

### Scenario L — OpenAPI Import Lists 40 Endpoints

The team says ZAP "tested 40 endpoints" because the importer displays 40 paths.

**Suggestion:** `DISCOVERED_BY_CONTRACT` differs from `REQUESTED_AND_HANDLER_EVALUATED`. Require valid requests per method/role and compare responses against fixtures.

### Scenario M — HTTP 200 "Page Not Found"

An SPA fallback returns 200 HTML for any invalid path and ZAP reports thousands of discovered pages.

**Suggestion:** Soft-404; normalize/dedup and separate referenced/observed/valid business routes. Never inflate coverage from status 200.

### Scenario N — Browser Clicks Delete During Discovery

A UI button labeled "Remove test order" deletes a fixture even though the run was approved as read-only.

**Suggestion:** Stop immediately, check side effects/cleanup, and log a safety incident. Switch to deterministic automation, avoid blind clicks, and review ROE before rerunning.

### Scenario O — Crawler Clicks "Preview" and Spawns an Export Job

"Preview invoice" looks read-only, yet the backend creates an async export.

**Suggestion:** UI labels do not prove safety. Review HTTP/action contracts, exclude or use fixtures with quotas/rollback if approved; avoid unconstrained clicking.

### Scenario P — ZAP Baseline Misses Protected APIs

Packaged baseline scan on the homepage outputs a report with zero alerts; the protected dashboard requires login.

**Suggestion:** Public baseline does not cover auth APIs. Configure context/user or an authorized scripted browser flow; report `PROTECTED_SCOPE_NOT_EVALUATED`.

### Scenario Q — Session Expires Halfway Through

Requests 1–30 were authenticated; 31–100 redirected to login.

**Suggestion:** Authenticated coverage applies only to cases handled prior to expiry; mark `PARTIAL`, fix session renewal, and rerun the right scope. Never claim all 100 requests were protected coverage.

### Scenario R — Out-of-Scope CDN/SSO

The crawler follows a redirect to the identity provider and enumerates IdP URLs.

**Suggestion:** Do not expand ROE to third parties. Halt crawling on out-of-scope hosts, constrain context and safe login flows, and test only authorized apps.

### Scenario S — Sudden Surge of 429 Rate Limits

AJAX Spider sends too many concurrent requests; the API returns bursts of 429s.

**Suggestion:** Stop or throttle down within the request budget; never raise concurrency. Record `RATE_LIMITED_PARTIAL`, and do not treat 429 as an app handler security verdict.

### Scenario T — Passive Scan Unfinished

The spider job finishes; automation immediately exports the report while the passive queue remains populated.

**Suggestion:** `PASSIVE_ANALYSIS_INCOMPLETE`; use a bounded wait/completion signal and evidence. Discovery done differs from passive done.

### Scenario U — Report Targets Wrong Deployment

CodeQL scanned commit B; ZAP browser crawl hit staging running an image from commit A.

**Suggestion:** Provenance mismatch. Tie source→build/image digest→deployment→ZAP run before concluding release B was assessed.

### Scenario V — Tokens Appear in HTTP Report

ZAP full HTTP history contains bearer tokens and session cookies; a bot attaches it to a public PR.

**Suggestion:** Security/privacy blocker. Stop sharing, redact, enforce restricted storage, rotate if real credentials leaked, review access/retention, and update the exporter.

### Scenario W — SPA Flow Succeeds, Yet BOLA Remains

User A opens order A and ZAP sees valid requests. The team claims "API authz secure."

**Suggestion:** A→A positive does not test B→A negative. Require approved A/B fixtures, separate session contexts, and server AuthZ assertions. Spiders do not verify BOLA automatically.

### Scenario X — URL Disappears After Adding Exclusion

An older finding on `/api/v1/orders` vanishes after the context regex is narrowed.

**Suggestion:** Coverage/config drift, not a fix. Do not close the ticket; restore/verify scope and retest the exact deployment.

### Scenario Y — Team Treats Active Scan as "Extra Safe Discovery"

Because AJAX Spider found few paths, the team plans to turn on active scan on staging connected to live payment actions.

**Suggestion:** No. Active scan sends payloads and causes side effects, needing separate ROE. To boost discovery, inspect auth/JS/API contracts/scripted journeys within approved scope.

### Scenario Z — CI Reports PASS Even Though Browser Was Skipped

The runner lacks a browser, the AJAX job is skipped, yet the publisher checks only whether the traditional Spider report file exists.

**Suggestion:** `BROWSER_DISCOVERY_NOT_EVALUATED` if SPA scope is mandatory. Required gates must check skipped/canceled stages, planned cases, auth, and artifact validity—not mere file existence.

## 23. Checklist Before, During, and After Application Discovery

### 23.1. Scope and Safety

- [ ] Target and staging revision approved by owner, never confused with production.
- [ ] ROE specifies hosts, paths, accounts, actions, schedule, and request budget.
- [ ] Designated owner, incident channel, and stop conditions exist.
- [ ] Context includes/excludes and host allowlist tested with URL fixtures.
- [ ] Logout, destructive/admin/payment/export routes excluded unless authorized.
- [ ] Not assuming every GET is read-only or every "Preview" click is safe.
- [ ] Cleanup/rollback ready for test data with before/after state comparison.
- [ ] MFA/CSRF/WAF never disabled in production just to crawl.
- [ ] No real customer IDs, production credentials, or live data used.
- [ ] Out-of-scope redirects/CDNs/SSOs never spidered or active-scanned.
- [ ] Active scan not run when ROE covers discovery only.

### 23.2. Preparing ZAP and Browser

- [ ] ZAP core/add-on versions, browser/driver, and runner image digest recorded.
- [ ] Traditional Spider/AJAX Spider/Automation Framework features verified in pinned version.
- [ ] Browser/proxy/TLS configured and tested via positive fixture.
- [ ] Target health and app handler confirmed, not merely an SSO/login page.
- [ ] Auth/user/session/context aligned with the environment.
- [ ] Users/roles run in isolated browser contexts.
- [ ] CSRF/session renewal follows valid flows when needed.
- [ ] Route inventory and expected cases prepared before inspecting tool output.
- [ ] Browser-only runs have a positive control in ZAP History.
- [ ] Request duration, depth, concurrency, and crawler-trap limits configured.
- [ ] Stop procedures ready for 429/5xx, out-of-scope traffic, or side effects.

### 23.3. Traditional Spider

- [ ] Seed URL matches right domain, path, and context.
- [ ] HTML links/forms discovered per fixture expectations.
- [ ] URLs outside ROE receive zero requests.
- [ ] Site Tree reconciled against HTTP History.
- [ ] Static link references never counted as handler-executed testcases.
- [ ] `/login` never counted as protected API coverage.
- [ ] SPA coverage never inferred from public homepage crawls.
- [ ] Errors/redirects, status codes, and request counts recorded.
- [ ] Duplicate/calendar URLs never counted as extra coverage.

### 23.4. AJAX Spider and Automation

- [ ] Evidence confirms the app genuinely needs JS/browser discovery.
- [ ] Browser engine/driver/add-ons are compatible.
- [ ] Client navigation routes and XHR/fetch APIs recorded separately.
- [ ] Authenticated principal matches fixture; no shared cookies between A/B.
- [ ] Mutating actions excluded or isolated with ROE/rollback.
- [ ] Popups, iframes, shadow DOM, and infinite scroll assessed per tool capabilities.
- [ ] Deterministic Playwright/Selenium flows used when blind crawling cannot control clicks.
- [ ] Waits synchronized on response/DOM state instead of fixed sleeps as evidence.
- [ ] Service workers/cache prevented from faking route execution.
- [ ] Browser console/timing/network errors logged with redaction.
- [ ] Visited SPA state distinguished from backend handler reached.

### 23.5. APIs and Protected Flows

- [ ] OpenAPI contracts/imports supplement routes lacking UI links.
- [ ] Contract-discovered flagged separately from runtime-observed.
- [ ] GraphQL inventory tracks operation/method/variables/role, not `/graphql` alone.
- [ ] WebSocket handshake separated from message/authorization coverage.
- [ ] JSON POST/body requirements modeled via approved testcases.
- [ ] A→A and B→B positive controls pass before cross-user negatives.
- [ ] 401/403/404/429 interpreted with full auth/handler context.
- [ ] BOLA and role/tenant policies tested with fixtures, not spider URLs alone.
- [ ] Async exports/payments/approvals never triggered outside ROE.
- [ ] Test cases tied to exact deployed artifact/revision.

### 23.6. Results and Reporting

- [ ] Reports separate **execution, discovery coverage, passive results, active status, and security verdict**.
- [ ] Planned vs valid cases share the same unit with an explained denominator.
- [ ] Roles/states/HTTP methods included in the coverage matrix.
- [ ] STOPPED/PARTIAL/AUTH_FAILED never relabeled as `NO_FINDINGS`.
- [ ] Source/target/proxy/tool/role manifest and evidence refs present.
- [ ] Raw traffic and reports redacted/restricted by ACL/retention.
- [ ] Alerts treated as raw signals until reviewers verify TP/FP.
- [ ] Findings never auto-closed simply because a subsequent crawl missed the route.
- [ ] Passive scan queue finished or clearly marked `INCOMPLETE`.
- [ ] Active scan never reported PASS when unscheduled.
- [ ] CI upload/report success does not substitute for coverage validity checks.
- [ ] Distinct owners assigned for scanner/tooling failures, app bugs, and integration errors.
- [ ] All risk acceptances/waivers carry approver, scope, expiry, and rationale.

### 23.7. CI/CD and Operations

- [ ] CI targets only authorized environments; never auto-falls back to production.
- [ ] ZAP/container/driver versions pinned and recorded.
- [ ] Test tokens/credentials come from secret manager, never exposed on untrusted forks.
- [ ] Automation Framework/CLI job options verified for the pinned version.
- [ ] Skipped/canceled jobs, driver failures, and missing reports handled by the gate.
- [ ] Request/rate/CPU/memory budgets aligned with ROE.
- [ ] Bounded retries for transient errors only; never retry to bypass rate limits.
- [ ] Dashboards track valid coverage rates, proxy visibility, and auth failures.
- [ ] Incident runbooks and cleanup exist for unexpected mutations.
- [ ] Scheduled DAST results pinned to exact image digest/deployment.
- [ ] CodeQL/Semgrep SAST findings and ZAP runtime evidence kept distinct without conflation.
- [ ] Release summaries state **what was tested, what was not tested, and which evidence supports the decision**.

## 24. References and Version Caveats

The official sources below provide details that must be **cross-checked before use in real environments**. This lesson did not verify commands/add-ons live and did not execute ZAP or browser automation:

1. [ZAP Documentation](https://www.zaproxy.org/docs/) — general docs on the app, add-ons, packaged scans, proxy, and automation.
2. [ZAP Desktop — Spider](https://www.zaproxy.org/docs/desktop/addons/spider/) — Traditional Spider mechanics, options, and version-specific UI/APIs.
3. [ZAP Desktop — AJAX Spider](https://www.zaproxy.org/docs/desktop/addons/ajax-spider/) — browser-driven discovery and limitations.
4. [ZAP Desktop — Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/) — YAML job plans, supported types/parameters.
5. [ZAP Desktop — Selenium](https://www.zaproxy.org/docs/desktop/addons/selenium/) — browser integration and driver requirements.
6. [ZAP API documentation](https://www.zaproxy.org/docs/api/) — control APIs and add-on/endpoint limits.
7. [ZAP Docker / packaged scans](https://www.zaproxy.org/docs/docker/) — CLI scripts, container deployment, scan/report modes.
8. [ZAP Baseline Scan](https://www.zaproxy.org/docs/docker/baseline-scan/) — packaged baseline behavior and flag examples; check exact version.
9. [ZAP OpenAPI Support](https://www.zaproxy.org/docs/desktop/addons/openapi-support/) — importing REST API descriptions when add-on supports.
10. [ZAP GraphQL Support](https://www.zaproxy.org/docs/desktop/addons/graphql-support/) — importing/discovering GraphQL per capabilities.
11. [ZAP WebSockets](https://www.zaproxy.org/docs/desktop/addons/websockets/) — observing WebSocket traffic when add-on is present.
12. [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — web testing objectives, sessions, and authorization.
13. [OWASP Application Security Verification Standard](https://owasp.org/www-project-application-security-verification-standard/) — source of security assertion requirements.
14. [Playwright Documentation](https://playwright.dev/docs/intro) — browser automation, contexts, proxies, and request synchronization.
15. [Selenium Documentation](https://www.selenium.dev/documentation/) — webdriver/browser automation alternatives.
16. [NIST Secure Software Development Framework, SP 800-218](https://csrc.nist.gov/pubs/sp/800/218/final) — governing validation evidence and secure development.

**Applicability warning:** ZAP add-ons, menu labels, browser launch requirements, Automation Framework job schemas, `zap-baseline.py` flags, and output formats **are not guaranteed identical across versions/container images**. Before deployment, record **tool/add-on versions, documentation URL, and verification date**, run a small PoC on **authorized staging fixtures**, and mark `SUPPORTED` only after observing actual behavior. Features missing in your image/mode must be marked `NOT_AVAILABLE/NOT_TESTED`—never invent workarounds exceeding ROE.

## 25. Key Takeaways

**Application discovery with ZAP builds an evidence-backed test surface; it does not automatically prove an application is secure.** Use **Traditional Spider** for parseable HTML/links; use **AJAX Spider/browsers** when client-side JavaScript or SPA interactions actually generate routes/XHR missed by traditional crawling; use **scripted Playwright/Selenium journeys** when action control and side-effect avoidance are needed. Always start from **ROE, scope/context, account fixtures, session/principal validation, and request budgets**, keeping crawlers away from unauthorized hosts/actions. Separate **visited UI state, contract-known paths, ZAP-recorded HTTP requests, executed application handlers, and tested authorization policies**. When crawlers hit login redirects, WAFs, rate limits, timeouts, or broken browser drivers, report **PARTIAL/NOT_EVALUATED** instead of "0 findings." **Passive Scan analyzes seen traffic; Active Scan requires separate permission; BOLA/role/tenant testing needs fixture-backed positive/negative assertions**, not HTTP status alone. In CI/CD, maintain **target build identity, ZAP/add-on versions, secure raw evidence, coverage matrices, diagnostics, and quality gates independent of security verdicts** so every allow, block, or review decision rests on solid ground.
