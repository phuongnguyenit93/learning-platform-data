# Discovering JavaScript-Driven Interfaces with an Automated Browser

A modern web application may return nearly the identical HTML page on every path and let JavaScript build the UI, call APIs, open tabs, show modals, and switch screens. If DAST only fetches the initial HTML and follows existing `<a href="...">` links, it may **never reach most of the functionality requiring testing**. For example: the "Orders" button appears only after login; filters invoke APIs only when selected; a detail screen opens via `history.pushState()`; editing happens inside a dialog with no dedicated URL.

This lesson belongs to the **DAST Mechanisms** chapter of the **DEVSECOPS_SAST_DAST** module. The focus is **discovering the attack surface of JavaScript-enabled applications using an automated browser**, including SPAs (*Single-Page Applications*), hybrid server/client-rendered apps, and interfaces calling asynchronous APIs. We will use **OWASP ZAP**'s browser-driven approach and journey examples with **Playwright**, then translate discovery outputs into DAST scan scope, cross-check with **Semgrep/CodeQL** SAST results, and place checks into CI/CD under proper controls.

**After this lesson, you can:**

- Explain why traditional HTTP crawlers commonly miss JavaScript-generated routes and UI states.
- Distinguish browser automation **discovery**, **HTTP/API traffic collection**, **passive scan**, and **active scan**; choose mechanisms fitting each risk.
- Define **scope**, seed URLs, users/roles, test data, safe actions, and stop conditions before running a crawler.
- Build a test journey covering login, navigation, lazy loading, filters, modals, and API calls while avoiding actions causing unintended side effects.
- Measure coverage by routes, UI states, roles, and endpoints actually touched; resolve common causes of missing coverage.
- Record sufficient evidence to verify DAST findings, combine with SAST, and configure controlled CI/CD.

> **Safety principle:** Run crawlers, browser automation, and active scans only on authorized applications/environments, using synthetic data and clear action limits. Automated browsers **can click real buttons**, including buttons that delete data, send emails, process payments, or approve actions. Never use "auto-click every element" on systems containing real data.

## 1. Why Are JavaScript Applications Hard to Discover Thoroughly?

### What Does an HTML-Only Crawler See?

A conventional HTTP crawler downloads a URL, parses HTML, extracts rendered links and forms, and visits those new URLs. This remains useful for server-side rendered apps, sitemaps, and static links. On an SPA, however:

- Initial HTML may contain only `<div id="app"></div>` and script bundles; real routes materialize after bundles load.
- New screens appear upon **click events**, menu expansions, tab switches, scrolling to bottom, or entering filter criteria.
- Data loads via `fetch()`, XMLHttpRequest, GraphQL, or WebSockets; these endpoints need not appear in `href` attributes.
- Client-side routers use `history.pushState`, `replaceState`, or hash routing; not every screen change triggers a fresh HTML page load.
- Some buttons render only post-login, after API data returns, or when a user holds specific permissions.
- JavaScript can load modules on demand (*lazy loading*) and introduce new paths based on business state.

Imagine an order management application:

```text
GET /                  -> HTML shell
GET /assets/app.js     -> JavaScript bundle
GET /api/me            -> user information
GET /api/orders        -> loads list when clicking "Orders"
GET /api/orders/123    -> loads details when clicking a row
GET /api/orders/123/events -> history when opening the "Activity" tab
```

An HTML crawler visiting only `/` sees few static links, whereas using the real UI generates many **HTTP requests and UI states**. Never equate "fetched 200 OK HTML" with "discovered functionality."

### What Does a Browser-Driven Crawler Add?

An automated browser includes a **JavaScript engine, DOM, cookies/sessions, and event handling**. It can:

1. Open a seed URL in a real or headless browser.
2. Wait for HTML, scripts, and required data to render.
3. Locate interactive elements: links, buttons, tabs, forms, menus, or clickable regions.
4. Perform permitted interactions, transitioning into new UI states.
5. Collect URLs, requests/responses, DOM mutations, and observed states.
6. Repeat within limits on **depth, time, state count, or action list**.

Nevertheless, browser automation is not magic. A button may appear only after creating an order in a specific state; if the crawler lacks fixtures, doesn't know the login flow, or misses the path, it still misses that feature. The engine sees clickable elements without understanding **business semantics** (a "Confirm Payment" button should not be probed like an "Open Tab" button).

## 2. Discovery Model: From URLs to Application States

In JavaScript applications, a single URL does not define a page. The same `/orders` URL can display:

- Unauthenticated user: login page or `401` error.
- Regular user: their own orders.
- Support staff: dedicated filters and handling buttons.
- Tenant admin: multi-user list scoped to a tenant.
- "Delivered" filter: API returns a different order set.
- "Details" modal: displays specific fields inside an overlay.

Therefore, the useful unit of discovery is **state**:

`State = (URL/route, identity/role, tenant, UI condition, business data, feature flags)`

An **edge** in the graph is an interaction altering state: click, form input, tab switch, scroll, route transition, API response, or opening a dialog.

```mermaid
flowchart TD
    A["/login: anonymous"] -->|Log in test user| B["/dashboard: buyer"]
    B -->|Click Orders| C["/orders: list"]
    C -->|Select PENDING| D["/orders: filtered"]
    D -->|Click row 123| E["/orders/123: details"]
    E -->|Open Activity tab| F["/orders/123: history tab"]
    E -->|Click Refund| G["Refund request dialog"]
    G -->|Observe only, do not submit| H["Stop at write-action boundary"]
```

**Distinguish two goals:**

- **Crawl/discovery coverage:** did we traverse the states and endpoints requiring review?
- **Security test coverage:** did we test security requirements (authentication, authorization, injection, XSS, sessions, business logic...) in those states?

It is possible to reach many UI states without testing access control; conversely, one can send many technical requests without traversing critical business journeys.

## 3. Discovery Mechanisms and ZAP's Role

In DAST practice, mechanisms complement one another:

| Mechanism | What it discovers | Main blind spots | Appropriate use |
|---|---|---|---|
| **Traditional spider** | Parseable HTML links and forms, redirects | UIs requiring JavaScript execution, event-driven navigation | Supplementing seed URLs, SSR pages, static routes |
| **Browser-based/AJAX spider** | DOM states and links/APIs generated when JS runs; can trigger some actions | Does not fully understand business journeys, roles, hidden actions, or side-effecting ops | SPAs, dynamic forms, lazy-loaded navigation |
| **Guided browser journey** | Paths explicitly defined by testers in Playwright/Selenium/scripts | Covers only scripted journeys | Login flows, dynamic menus, business states, regression tests |
| **API definition import** | Paths, methods, schemas from OpenAPI or provided API descriptions | Undocumented APIs, runtime state, business logic | Supplementing endpoints unreachable via UI |
| **Manual exploration via proxy** | Edge-case requests, rare conditions, complex journeys | Labor-intensive, depends on tester actions | High-risk points and cases missed by automated crawlers |

**OWASP ZAP** supports traditional HTTP discovery, browser-driven discovery (features named **AJAX Spider** or **Client Spider** depending on version/add-on), and proxy traffic observation. ZAP also supports passive scanning and active scanning, though those steps carry **distinct purposes and risks**. Certain features require compatible browsers and add-ons; exact configuration must be verified on the ZAP version in use.

- **Spider / browser exploration** aims to find reachable resources, endpoints, forms, and states.
- **Passive scan** inspects observed requests/responses to raise alerts without actively sending new attack payloads solely for passive scanning.
- **Active scan** proactively crafts test requests capable of triggering unwanted behavior; must be authorized, scope-limited, and run in an isolated environment.
- **Manual/automation scripts** navigate flows crawlers cannot deduce, such as login, preparing orders, clicking tabs, and restoring state.

**Important:** A browser spider can *generate write requests* via UI interactions even when instructed to "just discover"; the "spider" label does not guarantee read-only operation. Review form-submission/clickability policies and path limits.

## 4. Defining Scope Before Running the Browser

### Defining Permitted Access Points

A discovery plan must describe at least:

| Field | Learning-environment example | What to avoid |
|---|---|---|
| Base URL | `https://staging.shop.example.test` | Mistakenly entering a production URL |
| API origins | `https://api-staging.shop.example.test` (if separately authorized) | Auto-following requests to third parties |
| Seed routes | `/login`, `/dashboard`, `/orders` | Expecting crawlers to guess hidden routes |
| Accounts/roles | `buyer_test`, `support_test` with synthetic data | Real user accounts or production admins |
| Allowed actions | Open pages, filter, search with test keywords, view details | Deleting orders, checkout, sending emails, approving transactions |
| Excluded paths | `/logout`, `/delete`, `/checkout/submit`, real webhooks | Letting the crawler click every button |
| Execution budget | Time, state, depth, rate/concurrency limits | Infinite crawling across pagination/calendars |
| Stop conditions | Target routes reached, auth failure, side-effect button hit, quota spent | Continuing blindly when login breaks and spraying requests |
| Evidence data | Normalized routes, UI states, status codes, endpoint groups | Saving tokens, PII-bearing bodies, cookies, or unprotected raw HARs |

The `example.test` domain here is documentation-only; substitute an authorized environment. **Same-origin** normally comprises scheme, hostname, and port. An API on another subdomain is a **different origin** and must not enter scope automatically merely because the UI calls it. CDN, analytics, chat widget, or payment domains outside scope must be excluded from active testing.

### Why Is an Action Allowlist Necessary?

A crawler hunting for click targets may encounter:

- "Pay", "Confirm Refund", "Place Order" buttons.
- "Log out" links that invalidate the session and send the crawl back to login.
- Buttons to delete records, send invitations, send emails, or create webhooks.
- Buttons toggling permissions or feature flags.
- Calendars/date pickers or infinite pagination causing state explosion.

**Safe approach:** start with an **allowlist of verified read-only actions**; permit data-creating/modifying actions only in separate tests with isolated fixtures and rollback/reset mechanisms. Never assume GET is always completely safe: poorly built apps can make a GET trigger side effects, so verify semantics and monitor.

## 5. Preparing Authentication, Permissions, and Data State

The browser sees a different application under different identities. For proper coverage, test at least:

1. **Anonymous:** login screen, landing, public routes; identify auth-gated endpoints.
2. **Test Buyer:** list and details of owned data, filters, tabs, role menus.
3. **Test Support:** support screens, assigned data, handling journeys without executing real approvals during discovery.
4. **Test Tenant Admin:** admin and export pages on synthetic data; verify tenant boundaries with dedicated permission tests.
5. **Expired session:** UI redirects to login, API returns `401`, token refresh, or session warning.

These are **distinct identities with separate sessions/cookies**. Never mix user and admin sessions within one browser context and count all endpoints as if a single persona could access them.

### Establishing Reliable Login Sessions

A workflow suited to your tooling can use automated browser login with staging accounts, short-lived provisioned session state, or ZAP authentication script integration. When MFA/SSO is required, use a **system-owner-authorized test mechanism**, never attempt to bypass authentication.

Signals indicating successful login:

- Navigation to user-only routes succeeds.
- `/me` API or session check returns the expected identity data.
- UI renders the expected role/tenant (not merely generic text).
- Protected APIs return valid results rather than a login page wrapped in HTTP 200.

Warning: an app may return HTTP 200 for the **login page** after session expiration. The crawler stays "HTTP-successful" while looping around login. Check API responses and UI markers to detect lost authentication.

### Fixture Data Matters as Much as Accounts

Without orders, the "Details" menu won't appear. Without uploaded sample files, import history may stay hidden. Without a `DELIVERED` record, the refund request button doesn't exist. Thus fixtures must span multiple business states: `PENDING`, `SHIPPED`, `DELIVERED`, `CANCELED`; distinct owners and tenants; assigned and unassigned accounts.

A good test dataset must be **reproducible**, resettable, and independent of production data. Running parallel workers requires isolated data to prevent race conditions. Seeding/resetting tasks belong to the **test environment**, not ad-hoc actions on live systems.

## 6. Browser-Based Discovery Workflow with ZAP

The steps below form a **conceptual workflow**; menu names and utilities vary by ZAP version and installed add-ons. What matters are pass/fail conditions, not memorizing menu locations.

### Step 1 — Define Scope

Create a session/context suited to staging, add permitted URLs/application origins to scope, define excluded paths, and bound the crawl. If the UI calls an API on another host, add that host only with explicit testing authorization. Never configure "follow any link found" out of scope.

### Step 2 — Prepare Browser and Proxy

Launch a ZAP-managed browser or configure a browser through the ZAP proxy so journey requests/responses appear in Sites/History. If using TLS interception in a test environment, trust the CA properly **inside the test browser**—never disable certificate checks broadly on real systems.

Verify by opening a seed URL and matching a timestamped request in proxy history. If the UI loads yet ZAP sees zero traffic, do not proceed and claim coverage was met.

### Step 3 — Configure Authentication and Users

Configure login/logout handling, session management, authentication indicators, anti-CSRF tokens (if any), and staging users. Log in manually/automatically in the browser to confirm protected routes load under the intended account. For apps storing access tokens in JavaScript runtime, ensure sessions persist across browser requests during crawling; do not confuse tokens in JS variables with cookies.

When login uses an external IdP, include that domain in scope only if authorized; executing the login step may need separate configuration rather than inference from a starting URL.

### Step 4 — Discover Static URLs First

Use seed URLs, links, and provided API docs to construct a preliminary inventory. Traditional spider remains helpful for HTML/static resources and explicit links, though insufficient for SPAs. Save this step's output as a **baseline**, then measure new endpoints discovered by browser-driven scanning.

### Step 5 — Run a Bounded Browser-Based Spider

Pick the browser-based engine available in ZAP (e.g., AJAX Spider/Client Spider where provided), setting starting URL, context/user, compatible browser, max duration/depth, and discovery scope. Use **safe actions** to avoid writing data. In apps with dynamic navigation, a browser script or Playwright may be needed to complete login and navigate prior to or alongside the spider.

Monitor live traffic: if the scanner gets stuck on login, calendars, logout, or pagination loops, tune seeds, fixtures, and stop conditions. **Never raise crawl depth indefinitely** to compensate for missing business scenarios.

### Step 6 — Reconcile Actual Requests and States Generated

Inspect paths, methods, status codes, response types, and request sources (which page/role/action). On SPAs, watch for:

- `GET /api/orders` when clicking a menu.
- `GET /api/orders/{id}` when opening details.
- `GET /api/orders/{id}/events` when opening an activity tab.
- `POST /graphql` serving many distinct operations through one URL.
- WebSocket or streaming API requests if used; tools and observability differ.
- File/download endpoints or signed URLs, recording only safe metadata and testing access permissions separately.

**Never equate request count with endpoint count.** Many requests may be retries, polling, analytics, assets, health checks, or one API called with endless IDs. Normalize routes and tie them to scenarios to prevent skewed metrics.

### Step 7 — Run Security Tests After Discovery

Once evidenced scope exists, execute passive scanning and policy-aligned API tests. Use active scanning only on permitted targets/roles/fixtures; anticipate effects of form submissions, test payloads, and request caps. For object-level permissions, use **multi-account scenarios**; a single browser session cannot prove BOLA/IDOR or tenant isolation.

## 7. Guided UI Navigation Using Playwright

A browser-driven spider does not inherently know which journeys your team needs tested. **Playwright** can execute deterministic navigation routes and collect API requests triggered by the UI. It does not replace ZAP; it supplements states/endpoints to feed into ZAP scope and API tests.

Suppose the staging UI has login, an "Orders" menu, a "Status" filter, and a "Details" page. Selectors below **are illustrative placeholders**; adapt them to actual accessible names and components. Use a read-only test account and **never click purchase/sell/delete/refund confirmation**.

```typescript
// tests/dast/discover-orders.spec.ts
import { test, expect } from '@playwright/test';

test('discover read-only states of the SPA', async ({ page }) => {
  const baseUrl = process.env.DAST_BASE_URL;
  const user = process.env.DAST_TEST_USER;
  const password = process.env.DAST_TEST_PASSWORD;

  if (!baseUrl || !user || !password) {
    throw new Error('Missing staging URL or test account credentials');
  }

  const allowedOrigin = new URL(baseUrl).origin;
  const observed = new Set<string>();

  // Do not collect body, cookies, authorization headers, or query values.
  page.on('request', (request) => {
    const url = new URL(request.url());
    if (url.origin !== allowedOrigin) return;
    if (!url.pathname.startsWith('/api/')) return;

    // Normalize ID segments to avoid storing specific record data.
    const pathTemplate = url.pathname
      .replace(/\/[0-9a-f]{8}-[0-9a-f-]{27,}(?=\/|$)/gi, '/{uuid}')
      .replace(/\/\d+(?=\/|$)/g, '/{id}');

    observed.add(request.method() + ' ' + pathTemplate);
  });

  await page.goto(baseUrl, { waitUntil: 'domcontentloaded' });
  await page.getByLabel('Email').fill(user);
  await page.getByLabel('Password').fill(password);
  await page.getByRole('button', { name: 'Log in' }).click();

  await expect(page.getByRole('heading', { name: 'Overview' }))
    .toBeVisible();

  await page.getByRole('link', { name: 'Orders' }).click();
  await expect(page.getByRole('heading', { name: 'Orders' }))
    .toBeVisible();

  await page.getByLabel('Status').selectOption('PENDING');
  await expect(page.getByText('Pending').first()).toBeVisible();

  // Read-only navigation to details using synthetic data.
  await page.getByRole('link', { name: 'View details' }).first().click();
  await expect(page.getByRole('heading', { name: 'Order details' }))
    .toBeVisible();

  await page.getByRole('tab', { name: 'Activity' }).click();
  await expect(page.getByRole('tabpanel', { name: 'Activity' }))
    .toBeVisible();

  // Summary contains no tokens, query strings, or request bodies.
  console.log('API route templates observed:', [...observed].sort());
});
```

Run in a repository prepared with Playwright:

```bash
DAST_BASE_URL=https://staging.shop.example.test \
DAST_TEST_USER=buyer-test@example.test \
DAST_TEST_PASSWORD=SET_FROM_SECRET_STORE \
npx playwright test tests/dast/discover-orders.spec.ts
```

The command above illustrates Bash-style shell syntax; in CI, passwords must come from a **secret store**, never written as real passwords in source files, shell history, or command logs. On Windows/PowerShell runners, environment variable syntax differs.

### Limitations of This Example

- Only tracks requests sharing `allowedOrigin` and starting with `/api/`; **APIs on other subdomains**, GraphQL, WebSockets, or special assets are omitted. Extending it requires allowlisted permitted origins and custom detection logic.
- Numeric/UUID ID segments are normalized, yet other path segments could still hold sensitive data. Before saving real reports, add **system-specific redaction rules** and verify no tokens/PII appear in paths.
- The script asserts **rendered UI state** and logs observed API routes; it does not assert whether the API has security vulnerabilities.
- Requests may come from background polling/refreshes rather than the last click; correlate timestamps with journey steps to determine causes.
- If the details route relies on fixtures, seed a known `PENDING` order; tests may fail without data. **Failing due to missing fixtures** does not mean scanning finished.
- Browser automation and ZAP must not generate traffic into production. If routing the browser through ZAP as a proxy, ensure TLS trust and test-session privacy while avoiding storing raw HARs/traces containing sensitive data.

### Why Use Assertions Instead of Fixed Sleeps?

SPAs load data asynchronously. A sleep like `waitForTimeout(5000)` can be too short on slow CI or needlessly slow on fast machines. Using `expect(...).toBeVisible()`, awaiting specific responses, or using stable locators provides evidence that **the desired state was reached**, rather than guessing timings.

However, visual state is only half the picture: if you must prove the API hit the right endpoint, add assertions on specific responses and verify HTTP statuses. An error screen that happens to render could still pass a heading-only check.

## 8. Distinguishing Routes, Requests, API Operations, and UI States

A useful discovery report tracks distinct units:

| Type | Example | How to measure |
|---|---|---|
| Client route | `/orders`, `/orders/:id` | Pattern from router or actual observed URLs |
| UI state | Orders page + PENDING filter + buyer role | State with verified screenshot/locator |
| HTTP endpoint | `GET /api/orders`, `GET /api/orders/{id}` | Method + path template |
| GraphQL operation | `POST /graphql` with operation `OrderHistory` | Operation name/schema field if metadata logging is allowed |
| WebSocket interaction | Connection channel and message type | URL/channel/message type within tool support |
| Business journey | View orders → filter → open details → activity tab | Sequence of states and permissions with test fixtures |
| Security test case | Buyer B denied viewing buyer A's order | Action, identity, expected outcome, and evidence |

Counting "crawled 500 URLs" creates an illusion if 450 differ only by timestamps, IDs, or pagination. Conversely, one `/orders` URL can house 10 distinct states backed by multiple APIs needing protection.

### Making Coverage Actionable

Start with an **expected inventory** gathered from product teams, the app router, OpenAPI/documented APIs, feature owners, and business journeys. After running browser exploration, compare:

`Coverage(route) = critical routes verified / total critical routes in scope`

`Coverage(state) = priority UI states traversed / total cataloged priority UI states`

`Coverage(API) = critical operations observed or tested / total critical operations in scope`

Ratios are meaningful only when the **denominator is clearly defined**, not computed from whatever the crawler happened to find. "100% of crawler-discovered APIs scanned" does not prove **undiscovered** APIs were tested.

### Sample Coverage Matrix

| Route/state | Buyer | Support | Admin T1 | Notes |
|---|---|---|---|---|
| `/dashboard` | Seen | Seen | Seen | Each role sees different widgets |
| `/orders`, PENDING filter | Seen | Seen | Seen | Fixture data differs |
| Own `/orders/{id}` | Seen | Not applicable | Seen | Distinguish role vs owner |
| Cross-tenant `/orders/{id}` | Needs deny test | Needs deny test | Needs deny test | Not a permitted UI state |
| Refund modal | Opened, not submitted | Untested | Untested | Write actions excluded from discovery |
| `/admin/export` | Unauthorized | Unauthorized | Untested | Test export separately on synthetic data |

**"Unauthorized" differs from "untested."** A cell unseen due to proper authorization policy requires a **DENY test** to verify; it is not a gap where you should force the crawler in at all costs.

## 9. Why Browser-Based Discovery Still Misses Areas

| Symptom | Possible cause | Verification and resolution |
|---|---|---|
| Captures only login and JS assets | Broken session, SSO redirect, wrong login indicator | Inspect test user, cookies/tokens, protected APIs, and post-login routes |
| UI loads yet ZAP sees no APIs | Browser bypassing ZAP proxy, cross-origin API, service worker/cache | Check network path, proxy config, permitted API origins, and test cache |
| Only `/dashboard` found | Menus hidden behind clicks, crawler failed to trigger JS events | Add seed routes, guided journeys, or appropriate browser-based spider |
| A tab goes undiscovered | DOM state changes without URL change, crawler conflates states | Use locators and explicit tab clicks; record UI states separately |
| Order-handling button missing | Fixture in wrong state, insufficient role, feature flag off | Seed proper data, confirm role and effective flags |
| Crawl stalls or runs too long | Infinite pagination/calendar, polling, navigation loops | Set time/depth caps, action allowlist, route normalization |
| Endpoint in OpenAPI missing from UI | Background function, mobile-only, rare path, or missing seed | Import API definition and run direct tests within authorized scope |
| API spawns many distinct paths | Dynamic IDs, timestamps, tokens/paths | Normalize templates, deduplicate, and check against PII leaks |
| Active scan triggers business errors from form submits | Crawler/scan submitted write operations | Stop, review action policy, reset fixtures, isolate write tests |
| 0 XSS/SQLi alerts | Payloads never reached sinks, hidden inputs, missing auth, tests didn't run | Verify each input/endpoint and combine with SAST/review |
| Flaky browser tests | UI timing, brittle CSS selectors, background APIs, data races | Use role/label locators, state assertions, fixed fixtures, analyzed retries |

### Harder Edge Cases

**Lazy loading and infinite scroll:** Scroll within bounded limits, detect end-of-page checkpoints, and skip redundant items. Unbounded scrolling can generate thousands of requests without increasing logical coverage.

**Service workers/offline cache:** Browsers may serve data from cache without sending matching HTTP requests, leaving ZAP proxy with sparse traffic. Verify service worker/network test modes are transparently configured; avoid clearing caches on real user environments.

**Shadow DOM and custom elements:** Generic crawlers struggle with encapsulated widgets. Guided Playwright locators (when supported by components) or verified selectors can reach those states, though generated APIs must still be measured.

**Cross-origin frames:** Browsers enforce sandbox/cross-origin restrictions with distinct test scopes. Do not treat an embedded iframe on the app's page as automatic authorization to scan third-party domains.

**Client-side feature flags:** The same route displays different UI components across roles/tenants/rollouts. Record effective flags and use fixture accounts belonging to permitted rollout cohorts rather than relying on local defaults.

**GraphQL:** One `/graphql` endpoint can serve dozens of operations. Measure coverage by operation/field or calling journey, not URL alone. Do not enable introspection on real environments if policy forbids it.

**WebSockets:** Not every browser spider evaluates message payloads like HTTP requests. If the app uses real-time notifications or state sync, inventory message flows and use supporting tools alongside scope policies.

## 10. Post-Discovery: Testing Actual Risks

**Interface discovery is the starting point**, not the end of DAST. From the list of endpoints and states, ask security questions:

| Risk category | Paths found via browser | Follow-up testing |
|---|---|---|
| Authentication/session | Login, refresh, logout, protected routes | Token expiry, logout invalidation, session fixation per technology |
| Authorization | Order details, admin modals, exports | BOLA/IDOR, BFLA, tenant isolation with **multiple identities** |
| Injection | Search forms, dynamic filters, file imports | Check input-to-sink and validation using only safe payloads in test env |
| XSS/DOM XSS | Search results, rich text, dynamic DOM updates | Assess render context, DOM sinks, and CSP; cross-check SAST |
| CSRF | State-changing forms if app relies on cookie auth | SameSite/token/origin policies per auth mechanism, safe testing |
| Upload/download | Attachment pages, exports, previews | Check file types, permissions, filenames/paths, size limits |
| Business logic | Refunds, order cancellations, state transitions | Pre/post-conditions, duplicate requests, permissions, and side effects |
| Non-UI APIs | OpenAPI, mobile APIs, background tasks | Direct testing per contract and granted permissions |

If the browser discovers `GET /api/orders/123`, BOLA cannot yet be concluded. **Use B's session to request A's order ID** on staging, inspecting responses/bodies and verifying non-disclosure of data. If a refund button is found, do not auto-click "Confirm" during crawling; write a dedicated business test verifying permissions, state, and rollbackable fixtures.

### Cross-Checking with SAST

**Semgrep** can locate code handling `innerHTML`, raw SQL, URLs passed into HTTP clients, or missing authorization helpers under appropriate rules. **CodeQL** can supply code flows in many cases, though tracing depends on language, models, and database coverage.

Browser discovery supplies **actual paths and reproducible requests**; SAST supplies **code paths, sources, and data usage points**. For example:

- SAST flags a flawed route at `ReportController.search` yet ZAP never touched it → add seeds/journeys, verify flags and authentication.
- ZAP observes an export API called via an admin button yet SAST stays silent → do not infer safety; test permissions and returned data.
- SAST points out a DOM sink in a JavaScript bundle → use a browser journey to reach the state housing the sink, then verify with tailored DOM tests.
- ZAP finds header/cookie/runtime configuration issues → those are complementary DAST signals, with no need to force-map them to an equivalent SAST rule.

During triage, record which evidence source supports conclusions and which remains unverified. **Never close a SAST finding solely because a crawler failed to open the UI**, nor treat every crawler alert as a confirmed vulnerability.

## 11. Integrating JavaScript Discovery into CI/CD

A pipeline can be layered as follows:

```mermaid
flowchart LR
    A["Pull request"] --> B["Semgrep / CodeQL SAST"]
    B --> C["Build + unit/API tests"]
    C --> D["Deploy staging + seed fixtures"]
    D --> E["Guided Playwright journeys"]
    E --> F["ZAP browser-based discovery + passive scan"]
    F --> G["API inventory + coverage diff"]
    G --> H{"Gate passed?"}
    H -->|No| I["Fix auth, scope, fixtures, or bugs"]
    I --> D
    H -->|Yes| J["Authorized active scans / release review"]
```

### Stage 1 — Early Checks

At PR time, SAST detects risky code patterns in source and route/JS changes potentially altering attack surface. Build and unit/integration tests verify the app works. Changes to routers, feature flags, and auth guards should trigger updates to inventories or journey tests.

### Stage 2 — Spin Up Test Application

Deploy the **candidate artifact** to isolated staging, log commit/image digest and active feature flags, and seed test accounts/fixtures. Verify readiness and real login routes. Proceed to browser exploration only after login and sample data pass.

### Stage 3 — Browser Journeys and ZAP

Run read-only guided journey scripts per role, collecting minimized request/response metadata stripped of sensitive data. Next run browser-based spider and passive scan in scope. Where supported, use ZAP Automation Framework or equivalent pipeline tooling for repeatability; add-ons, browser, and login configs must match the deployed version.

**Data-writing** tests must be organized separately with rollback, request caps, and scope approval; active scanning generally needs even stricter policies and isolated environments.

### Stage 4 — Coverage and Quality Gate

| Situation | Conclusion / action |
|---|---|
| Login failed or all traffic is `401` | **Scan incomplete**; fix auth, never announce "0 vulnerabilities" |
| Critical routes/APIs untouched | Log gap and owner; add seeds, fixtures, or API tests |
| Crawler accidentally followed out-of-scope URLs | Stop, inspect scope config and request source |
| Browser journey mutated unexpected data | Stop, investigate side effects, reset fixtures, tighten allowlist |
| All journeys pass yet SAST has critical new findings | Must still triage SAST; browser coverage does not negate source risk |
| DAST has verified finding | File issue with redacted request/evidence, impact, and fix |
| Scan complete, coverage meets threshold, no unresolved policy findings | Proceed per workflow; never call it an absolute security certificate |

A mature quality gate evaluates **scanner health**, **coverage**, **security test outcomes**, **risk of verified findings**, and **time-bound exceptions**. Never use collected URL count as the sole metric.

### Managing Artifacts and Secrets

ZAP reports, HARs, Playwright traces, videos, screenshots, and console/network logs can hold session cookies, access tokens, PII-bearing queries, emails, or internal data. You must:

- Collect only information strictly needed as evidence and **redact at the source** if possible.
- Restrict read permissions and artifact retention; encrypt storage per policy.
- Use least-privilege test accounts, CI secret stores, and short-lived sessions.
- Never embed passwords or tokens into test files or repositories; never print credential-bearing headers/bodies.
- Never use real people's login states or production browser storage.
- For externally shared reports, replace real IDs with placeholders and audit paths for embedded tokens.

**Special warning:** Playwright tracing/recording and raw HARs are convenient for debugging yet can capture full authentication credentials. Without a clear artifact security policy, disable traces/screenshots by default and enable them only in controlled-access test environments.

## 12. Practical Exercise: Planning Discovery for an Order Management SPA

**Context:** Staging of a Spring/Node.js app serving an SPA frontend. The root page returns an HTML shell and JS bundle. Account `buyer_test` owns two orders in `PENDING` and `DELIVERED` states; account `support_test` has one assigned order. Screens include `/dashboard`, `/orders`, `/orders/{id}`, an "Activity" tab, and a "Refund" modal. Only read operations are permitted during discovery.

### Task 1 — Write a Safe Scope

Document base URL, permitted API origins, accounts, roles, fixtures, and excluded actions. Exclude auto-clicking actions such as "Pay", "Confirm Refund", "Delete Order", "Send Email", "Log Out". Set state/time limits and stop criteria if login fails.

### Task 2 — Compare Traditional Spider vs. Browser-Based Spider

Run traditional spider only on public seeds and record found routes/APIs. Then run ZAP's browser-driven mechanism within the configured staging scope, log in with a test user, and record newly observed routes/APIs. Do not compare URL counts alone; pinpoint **which states** emerged via JS.

### Task 3 — Write a Guided Journey

Using Playwright:

1. Log in as buyer using test-environment secrets.
2. Open the "Orders" menu and verify the list appears.
3. Select the PENDING filter and verify state.
4. Open a `PENDING` order's details and the "Activity" tab.
5. Observe the "Refund" modal if role/state permits, **without submitting** the request.
6. Record method + path template for in-scope APIs; store no PII-bearing queries/bodies.

### Task 4 — Build a Coverage Matrix

Create a table across buyer/support/anonymous and states. Mark **Seen / Untested / Unauthorized**. Reconcile observed APIs against OpenAPI or the owner-supplied endpoint catalog. Add fixtures or guided journeys for uncovered gaps.

### Task 5 — Convert to Security Tests

Pick three cases:

- Buyer A reads order details belonging to A: ALLOW case.
- Buyer B accesses the same order ID belonging to A: DENY case (BOLA/IDOR).
- Unauthorized user submits a refund request: must be rejected without state changes or transactions.

Run tests on staging with synthetic data and testing authorization. Never use an auto-spider to execute write actions.

### Task 6 — Reporting and Gates

Report: URL/route and API inventory, browsers/roles used, login health, fixtures, reached states, gaps, SAST/DAST outcomes, and status of verified findings. Propose failing the pipeline if login fails, scope is breached, critical routes lose coverage, or key security tests fail.

### Guided Answers

- If traditional spider sees only `/` and `/login`, while browser-driven tests observe `GET /api/orders` and `GET /api/orders/{id}`, the coverage gain comes from **JS-invoked APIs and post-login states**, not necessarily two "new HTML pages."
- The refund modal may not change the URL. Still record it as a **UI state**, without extending into submit actions during discovery.
- A buyer not seeing `/admin/export` may reflect **correct authorization**; to assess security, run a DENY test rather than forcing a buyer crawler onto that screen.
- If login expires and the app reverts to `/login`, hundreds of subsequent requests are no longer proof of crawling authenticated routes.
- ZAP/Playwright seeing requests with order IDs does not prove object-level permissions; use another session and verify responses/side effects.
- Playwright scripts navigate intentionally; spiders may uncover extra states, yet both require an expected inventory to measure gaps.

### Self-Check Questions

1. **The SPA returned HTTP 200 at `/orders`; are all buttons and APIs guaranteed discovered?** No. The UI may require login, data, clicks, or lazy loading.
2. **A browser spider opened 200 states—did DAST test 200 vulnerabilities?** No. Discovery and security tests are distinct activities.
3. **When one URL holds three tabs, how should coverage be counted?** By meaningful states/operations, not URLs alone.
4. **Is enabling active scan immediately after login always safe?** No. Active scans and even browser clicks can trigger writes; constrain scope, data, and impact.
5. **One GraphQL endpoint serves 20 operations, and the crawler sees one URL. Is API coverage 100%?** No. An inventory by operation/field or journey is needed.
6. **Why are multiple accounts/roles needed?** Because UI and APIs vary by permissions, owners, tenants, and states.
7. **Why avoid saving raw HARs into public artifacts?** HARs can contain tokens, cookies, queries, bodies, and PII.
8. **Semgrep has a finding on a route the browser failed to reach. May the finding be closed?** No. Check configuration/reachability, coverage, and code-path evidence; never deduce safety from crawler failure.

## 13. Checklist Before Confirming Discovery Completion

- [ ] Authorized staging scope, URL origins, excluded paths, and approved read-only actions exist.
- [ ] Verified the browser actually routes through the proxy when required and in-scope API requests are observed.
- [ ] Prepared seed URLs, login/role scripts, fixtures, and criteria confirming login success.
- [ ] Traversed necessary JavaScript paths: navigation, tabs, modals, filters, lazy loading, and dynamic routes.
- [ ] Prevented spiders from auto-submitting payments, refunds, emails, deletes, or writes on real data.
- [ ] Inventory records **route + state + role + endpoint operation**, not URL count alone.
- [ ] Normalized IDs, deduplicated repeated requests, and flagged APIs on out-of-scope origins.
- [ ] Identified gaps caused by login, data fixtures, roles, feature flags, service workers, or GraphQL/WebSockets.
- [ ] Built dedicated permission tests for ALLOW/DENY cases instead of substituting browser exploration for security testing.
- [ ] Cross-checked SAST and DAST via code paths, artifacts, and journeys rather than relying on scanner silence.
- [ ] Clearly reported scanner errors, missing auth, misconfigured scope, and missing coverage rather than lumping into "0 findings."
- [ ] Minimized sensitive data in reports, HARs, screenshots, and traces, with access controls and retention limits.
- [ ] Pipeline enforces stop conditions, sound quality gates, and re-run capability after UI/route/feature flag changes.

**Conclusion:** For JavaScript-rich interfaces, DAST is more than sending requests to HTML-scraped URLs. You must **execute the application via a browser**, step through UI states, monitor actual API traffic emitted, and compare coverage against a defined business inventory. ZAP helps observe traffic and explore the attack surface; Playwright or guided journeys reach states generic crawlers miss; Semgrep/CodeQL contribute the source-code lens. With clear safety boundaries, test data, multiple roles, and CI/CD coverage verification, teams turn SPA discovery into a trustworthy foundation for follow-on security tests.
