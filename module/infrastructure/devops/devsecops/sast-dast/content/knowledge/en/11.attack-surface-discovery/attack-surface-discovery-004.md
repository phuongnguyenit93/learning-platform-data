# Identifying SPA Routes, Forms, Action Buttons, and Dynamically Loaded Content

## Lesson Objectives

A modern website may return only a single initial HTML page yet render dozens of different screens after JavaScript loads and executes. Users move between screens via **client-side routing**, open forms inside modals, click buttons that trigger API requests, scroll to load more results, or log in to reveal new features. If you only collect anchor tags from the initial HTML, testers will miss many security-relevant **entry points and actions**.

In the **DEVSECOPS_SAST_DAST** module, learners need to distinguish **SAST** (analyzing source code and program structure) from **DAST** (testing a running application), know how to verify findings, and integrate checks into CI/CD using tools such as **Semgrep**, **CodeQL**, and **ZAP**. This lesson belongs to the **Attack Surface Discovery** chapter: it focuses on how to **map SPA routes, forms, action buttons, and dynamically loaded content** before selecting security checks. This is a controlled discovery phase, **not permission to arbitrarily scan or send payloads to any system**.

After this lesson, you will be able to:

1. Distinguish **frontend display routes**, **backend endpoints**, and **actions that only change UI state**.
2. Find paths absent from the initial HTML: dynamic routes, nested routes, tabs, modals, lazy-loaded views, and post-authentication content.
3. Document forms, action buttons, API requests, state preconditions, and potential side effects.
4. Safely use manual browser inspection, source analysis with SAST, and ZAP discovery features, cross-checking evidence sources.
5. Assess **discovery coverage**, identify blind spots, and translate the surface map into an appropriate SAST/DAST testing scope.

> **Safety principle:** only practice on authorized applications, accounts, and environments. Prefer isolated staging, synthetic data, test accounts with defined privileges, rate limits, and a rollback plan. The URLs, users, and code below are hypothetical.

## 1. An SPA's Attack Surface Is Not Equivalent to a URL List

An **SPA (Single-Page Application)** typically uses a single HTML shell and JavaScript to drive screen transitions. The URL may still change, yet the browser does not necessarily reload the entire document. The same URL can display different content depending on role, data, authentication state, feature flags, or prior actions.

### 1.1. Four Layers to Map

| Layer | Question to Answer | Example |
| --- | --- | --- |
| **Navigation routes** | Which screens do users visit and via what paths? | `/orders`, `/orders/:orderId`, `/settings/profile` |
| **UI components** | What forms, buttons, menus, tabs, modals, filters, load-more areas exist? | "Export report" button, "Change email" form |
| **Application interactions** | Which requests do actions send, with what methods, inputs, and permissions? | `POST /api/profile/email-change` on submit |
| **Services and data dependencies** | Does content come from APIs, GraphQL, WebSockets, storage, or cache? | `GET /api/orders?page=2`, order status subscription |

A button might **emit no HTTP request** and merely open a modal. One `/orders/42` route can call multiple endpoints. One endpoint can be invoked by multiple buttons or run in the background via polling. Never lump **screen URLs, UI actions, and API endpoints** into an unclassified list.

### 1.2. Why Static HTML Scanning Usually Misses Things

Example initial response:

~~~html
<!doctype html>
<html lang="vi">
  <head><title>Orders SPA</title></head>
  <body>
    <div id="root"></div>
    <script type="module" src="/assets/app.js"></script>
  </body>
</html>
~~~

This document **does not contain** the screens, forms, or buttons rendered afterward. A crawler that only reads `<a>` tags in the initial HTML may miss `/orders`, menus shown only after login, or an address-change modal. Conversely, a JavaScript-capable browser crawler still has limits without appropriate permissions, data, wait times, or events.

**The right goal:** build a **map of observed screens, states, and actions**, alongside what could not yet be observed; never claim complete coverage merely because a crawler finished running.

### 1.3. State Graph Model

~~~mermaid
flowchart TD
    A["Login screen"] -->|Valid test account| B["Order list"]
    B -->|Select order| C["Detail /orders/:id"]
    B -->|Filter| D["Filtered list"]
    D -->|Scroll / load more| E["Next page of data"]
    C -->|Click Edit button| F["Update modal"]
    F -->|Controlled test submit| G["Data update API"]
    B -->|Switch test role| H["Admin menu if authorized"]
    H -->|Open reports| I["Lazy-loaded report screen"]
~~~

This graph illustrates **state transitions**. For security testing, the "submit" edge is just as important as a "screen" node: an action can alter server state, trigger workflows, or send data to other systems.

## 2. Distinguishing SPA Routes, Browser URLs, and API Endpoints

### 2.1. Browser-Side Routes

Frameworks like React Router, Angular Router, or Vue Router typically define navigation structure directly in the frontend. React Router example (abbreviated for explanation):

~~~jsx
import { BrowserRouter, Routes, Route } from "react-router-dom";

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/orders" element={<OrderListPage />} />
        <Route path="/orders/:orderId" element={<OrderDetailPage />} />
        <Route path="/settings/profile" element={<ProfilePage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Routes>
    </BrowserRouter>
  );
}
~~~

Static analysis of route configs can suggest four concrete screens and one wildcard. Still, distinguish carefully:

- `/orders/:orderId` is a **route parameter**, not a backend endpoint. Do not generate thousands of arbitrary IDs to "probe" without authorized scope.
- Wildcard `*` is usually a "not found" fallback, **not proof that every path is a functional screen**.
- Routers can declare **nested routes**, redirects, route guards, or lazy imports from other files.
- A route may only render under a **feature flag** or specific role; existing in code **does not prove the route is active in deployment**.
- With **HashRouter**, the part after `#` locates the frontend route; the backend normally does not receive the fragment in HTTP requests.

For example, `https://staging.example.test/#/orders/42` may open a client-side screen while the backend receives an HTTP request to `/`, not `/#/orders/42`. Meanwhile, `https://staging.example.test/orders/42` may be handled by a server fallback returning the SPA shell. Do not confuse these mechanisms.

### 2.2. Backend Endpoints Are a Different Surface

The `/orders/42` screen may send:

~~~http
GET /api/orders/42 HTTP/1.1
Host: staging.example.test
Authorization: Bearer <TEST_TOKEN_REDACTED>
Accept: application/json
~~~

`GET /api/orders/42` is an **API endpoint**; visiting the SPA screen does not automatically prove the endpoint enforces object-level authorization. Even if a "View details" button only renders after a frontend check, the API still requires **server-side authorization checks**.

| Object | Where Identified | Main Checks |
| --- | --- | --- |
| SPA Route | Router config, `window.location`, navigation history | In which state was it navigated and rendered? |
| HTTP Endpoint | Network/Proxy, OpenAPI, backend route config | Method, path, authn/authz, parameters, response |
| Static Resource | Scripts, CSS, images, downloadable files | Is asset in scope and does it disclose data? |
| WebSocket/stream | Network WebSocket/EventStream, client code | Connection, topic/message types, permissions, and state |
| Browser storage | Local/session storage, IndexedDB, cache | Is sensitive data stored; who can access it? |

### 2.3. Route Parameters and Query Parameters

Clearly distinguish these variables:

~~~text
/orders/42?view=detail&tab=history
        |           |
        |           +-- query parameters
        +-------------- path parameter
~~~

In an SPA, `tab=history` may merely switch UI state or trigger a transaction history request. `orderId=42` may be a key for fetching object data; **per-object authorization** must be enforced on the server. Never assume security because an ID is absent from the address bar or because a button is hidden.

Other query values such as `page`, `sort`, `filter`, `lang`, or `redirect` can directly influence requests, templates, or navigation. When mapping, record **parameter names and roles**, without storing PII or real session tokens in documentation.

## 3. Finding Routes Using Multiple Evidence Sources

No single source reflects the complete surface of an SPA. **Combine static information with observed behavior.**

### 3.1. Observation Sources

| Source | Can Detect | Limitations |
| --- | --- | --- |
| **Router config in source** | Static routes, dynamic routes, lazy imports, redirects, guards | Does not prove routes are enabled and reachable in deployment |
| **Other frontend code** | `navigate()`, `router.push()`, handlers, form submits, fetch/Axios | Indirect flows through libraries or runtime can be hard to find |
| **Browser navigation** | Actual screens under a specific role and state | Only sees actions that were performed |
| **Network panel / proxy** | APIs, methods, URLs, payload shapes, response statuses | Misses uncalled APIs; requests can cause side effects |
| **Authorized OpenAPI/GraphQL schemas** | Endpoints/operations, input fields, and schemas | May have wrong version, extra endpoints, or miss private APIs |
| **Backend route mapping** | Declared HTTP handlers and methods | Does not fully express UI routes or runtime permissions |
| **ZAP with browser/AJAX crawling when authorized** | Pages, links, JS interactions, and some emitted requests | Depends on add-on version, auth, state, selectors, and crawl limits |
| **Existing UI/E2E test suites** | Automated business flows and user states | Coverage is only as good as maintained tests |

In SAST, **Semgrep** can locate navigation constructs, submit handlers, or API calls syntactically; **CodeQL** can analyze data relationships or code paths within supported languages/models. However, **route discovery** does not mean "running Semgrep/CodeQL gives an exact endpoint list": you must cross-check against backend code and runtime behavior.

### 3.2. Classifying Confidence Levels for Each Path

Four recommended statuses:

- **DECLARED:** declared in source/router/schema, not yet observed at runtime.
- **OBSERVED:** screen or request seen during a controlled test session.
- **VERIFIED:** confirmed that the route/action belongs to the target build, with preconditions, permissions, and expected results; does not imply "secure".
- **UNREACHABLE / NOT_TESTED:** unreachable or untested due to missing permissions, feature flags, data, or out-of-scope constraints.

A **DECLARED** route does not automatically become **OBSERVED** when deployed. An endpoint returning HTTP 403 is still **observed**, yet **does not prove the underlying functionality was tested**. Store statuses by role context rather than assigning one global label for the entire system.

## 4. Discovering Forms: HTML Forms and JavaScript-Driven Forms

Forms are explicit data entry points: login, search, email change, order creation, file upload, verification code input, feedback submission, etc. Yet not every form uses a `<form>` tag.

### 4.1. Traditional HTML Forms

~~~html
<form method="post" action="/api/account/email-change">
  <label>
    New email
    <input type="email" name="email" required>
  </label>
  <button type="submit">Submit request</button>
</form>
~~~

When mapping, record:

1. Screen and conditions under which the form appears.
2. `method`, `action` (if any), content encoding, authentication requirement.
3. Field names, input types, defaults, hidden fields, uploads, selects, and validation.
4. Impact on submission and data potentially sent to APIs/backend.
5. Duplicate-submission protection, CSRF if cookie-based, and relevant environment/config settings.

**Client-side validation is not server-side security.** Attributes like `required`, `maxLength`, or modal confirmation steps improve UX, yet the server must still validate data and permissions per policy.

### 4.2. React Controlled Forms Without HTML Action

~~~jsx
import { useState } from "react";

function ProfileForm() {
  const [displayName, setDisplayName] = useState("");

  async function saveProfile(event) {
    event.preventDefault();
    await fetch("/api/profile", {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ displayName })
    });
  }

  return (
    <form onSubmit={saveProfile}>
      <label>
        Display name
        <input value={displayName}
               onChange={(e) => setDisplayName(e.target.value)} />
      </label>
      <button type="submit">Save</button>
    </form>
  );
}
~~~

Here `form.action` may not reflect the real endpoint; the **JavaScript handler** sends `PATCH /api/profile`. Inspecting the DOM alone reveals the form and inputs, yet **cannot reveal the endpoint/method** without inspecting the handler or network requests.

Forms can also use **Formik/React Hook Form**, event delegation, client SDKs, GraphQL mutations, or WebSockets. Regardless of library, trace **from input → event → request/service → server behavior**.

### 4.3. Forms Appearing in Modals and Based on Roles

For example, an "Edit address" button may only appear after opening an order detail with edit permission. The form may **not exist in the DOM** at initial load. A crawler collecting inputs only on the initial page will miss it.

For each form, record:

| Attribute | Illustrative Example |
| --- | --- |
| Route / UI state | `/orders/:id` → "Shipping" tab → "Edit address" modal |
| Role | Customer account owning the order |
| Trigger | "Edit" button after order data finishes loading |
| Fields | `street`, `city`, `postalCode` |
| Request | `PATCH /api/orders/:id/shipping-address` |
| Condition | Order unlocked, test account has permission |
| Side effects | Modifies database records, may emit events |
| Test status | Request observed only in test environment |
| Security scope | Object authz, validation, error handling, CSRF depending on auth mechanism |

If you lack permission to perform updates, **do not force requests** just to check off a checklist row; mark `NOT_EXECUTED` and propose an approved test.

### 4.4. Inputs Outside `<form>` Tags

Search boxes, table filters, rich-text editors, or drag-and-drop uploaders can automatically send requests on `onChange`/`onBlur` or after a debounce:

~~~text
User types in search box
    -> onChange / debounce
    -> GET /api/items?q=...
    -> render results
    -> click suggestion
    -> GET /api/items/:id
~~~

For the attack surface, these are still **data entry points**. Do not restrict discovery to `<form>` tags or `type="submit"` buttons.

## 5. Action Buttons, Menus, Tabs, and Side-Effect Behaviors

An SPA may reuse labels like "Save", "View", or "Continue" across many buttons. Button text **is not enough** to know behavior or risk level. Record the **actual action and preconditions**.

### 5.1. Classifying Buttons by Impact

| Category | Typical Behavior | Discovery Principle |
| --- | --- | --- |
| **Navigation** | Open route, tab, modal | Usually safe to observe after confirming scope |
| **Read data** | Filter, search, load next page | Record request and parameters; still rate-limit |
| **Modify data** | Create/edit/delete records | Submit only on authorized fixtures with rollback |
| **Sensitive actions** | Change roles, change password, submit payment | Requires explicit scenario/authorization; never auto-run in discovery |
| **Trigger external workflows** | Send email/SMS/webhook, large file export | Check side effects and destinations before interacting |
| **Upload/download** | Upload attachment, export report | Use synthetic files/data only; track content and permissions |
| **Real-time interactions** | Join room, subscribe, start/stop job | Inspect WebSocket/SSE, resources, and long-lived states |

**Never assume GET is safe or free of side effects**: application design may be flawed or a URL may trigger state-changing workflows. Before letting a crawler open URLs or click buttons in bulk, identify dangerous destinations and configure exclusions.

### 5.2. Example of a Button Without an `href`

~~~jsx
function ReportExportButton({ reportId }) {
  async function exportReport() {
    const response = await fetch("/api/reports/" + reportId + "/export", {
      method: "POST"
    });
    if (!response.ok) throw new Error("Export request failed");
  }

  return <button onClick={exportReport}>Export report</button>;
}
~~~

There is no link tag and no form submit. Yet the surface is `POST /api/reports/:id/export`, which may spawn a job or generate files containing sensitive data. Until you know whether the backend creates heavy jobs or sends emails, **do not click the button in shared environments**. Record **DECLARED** from code, then coordinate with the owner to verify in staging.

### 5.3. Finding Event Handlers Semantically

When analyzing frontend code or DOM:

- Search for `onClick`, `onSubmit`, `onChange`, `onBlur`, and framework equivalents.
- Search for `fetch`, Axios/HTTP clients, GraphQL clients, internal SDKs, WebSocket `send`, and navigation APIs.
- Trace input variables from route parameters, inputs, stores (Redux/Pinia/NgRx), cookies, or query strings.
- Document preconditions: logged-in state, required role, feature flag, existing data, prior wizard steps.
- Inspect asynchronous behavior: optimistic UI, retries, queues, debouncing, polling; one click can emit multiple requests.

Avoid assuming "one handler = one endpoint": many handlers only mutate local state, while one handler can call multiple backend APIs. Observe the **many-to-many relationship** between UI actions and requests.

### 5.4. Route Guards and Hidden Buttons Are Not Access Control

An SPA may hide a "Delete account" button when the user lacks an admin role. This shrinks the visible UI surface, yet **the server must still enforce authorization** on the corresponding endpoint. In the map:

- Record which roles make the menu/route appear.
- Record observed/declared endpoints.
- Record hypotheses requiring server-side authn/authz testing within scope.
- Do not proactively call privileged endpoints without an approved test scenario.

SAST can help locate backend handlers missing expected permission annotations/checks; DAST/integration tests verify role-based behavior in an authorized environment. They complement rather than replace each other.

## 6. Dynamically Loaded Content: Why It Is Easy to Lose Track

Dynamically loaded components can appear after interaction, delays, or server events. Having "opened a route" does not mean all data, links, and actions on that route have been discovered.

### 6.1. Common Mechanisms

| Mechanism | UI Manifestation | What to Document |
| --- | --- | --- |
| **Lazy-loaded route/component** | JS chunk loads when opening menu first time | Do the route and assets actually load in the current build? |
| **Infinite scroll / pagination** | Scrolling loads more records | `page`/`cursor`/`limit` parameters, attempt limits |
| **Virtualized list** | DOM holds only visible items | Do not infer actual record count from DOM node count |
| **Autocomplete/debounce** | Typing triggers suggestion requests | Inputs, timing, APIs, data-exposure potential |
| **Conditional render** | Form/button appears when data, permission, or flag holds | Preconditions and observed states |
| **WebSocket/SSE/polling** | State updates without clicking buttons | Connection endpoint, event/message types, permissions, and data |
| **GraphQL query/mutation** | Multiple operations through the same URL | Operation names, variables, types instead of path alone |
| **Service worker/cache** | Stale content or cached responses | Which requests hit the network and which build is active? |
| **Upload/preview** | Dragging a file reveals form, request, and preview | File types, size, endpoint, save/delete actions |
| **IFrame or third-party integration** | Content from another origin | Authorized scope, trust boundaries, origin policy |

For GraphQL, recording only `POST /graphql` is **insufficient** to understand the surface. Observed **operation names, variables, and query/mutation types** are needed, while avoiding storing sensitive tokens or inputs in reports.

### 6.2. Infinite Scroll: Setting Limits

Suppose the list page calls:

~~~http
GET /api/orders?cursor=example-cursor&pageSize=20 HTTP/1.1
Host: staging.example.test
Accept: application/json
~~~

A browser crawler could keep scrolling indefinitely if data is large or the list is virtualized. Responsible discovery:

1. Identify the pagination API and how `cursor`/`page` works.
2. Use a **small test dataset and cap the page count**.
3. Record state variants: first page, subsequent page, empty state, load error, loading.
4. Never download full history or export customer records just to count pages.
5. If part of it cannot be tested due to quotas, record observation limits and the owner.

"Run until no items remain" can be unrealistic when data continuously updates. Mapping should focus on **endpoint types and behaviors**, not enumerating every record.

### 6.3. Loading, Empty, and Error States Also Create Surface

A screen in its normal state might only have a "View" button. When the backend returns an error, the UI may show "Retry", "Report error", or a stack trace; when empty, it may show "Create new". Test **valid state variants** in a test environment rather than provoking out-of-scope errors.

Risks to watch for:

- Sensitive data rendered inside error messages/toasts.
- Retry buttons firing uncontrolled request loops.
- Responses from another API injected into the DOM without context-aware handling.
- Loading content from external origins via iframes or widgets.
- Background requests triggered while a tab is inactive or after logout.

### 6.4. Avoiding Confusing Cached Content with Live Results

SPAs using service workers, HTTP caching, or client-side stores can display data **with no new network request**. When mapping routes to APIs:

- Record whether responses came from **network, memory cache, or service worker** when observable.
- Check build versions to avoid mixing new staging backends with stale frontends.
- When comparing test runs, record cache and session state.
- Never clear real users' storage/cache; act only within authorized test browser profiles/sessions.

## 7. Roles, Login Sessions, and Business States Shape the Surface

Scanning with a single test account typically misses many screens. Yet multiple roles **do not mean harvesting accounts yourself**; use only identities provisioned by the owner for the scope.

### 7.1. Observation Matrix

| Provisioned State/Role | Commonly Visible Screens/Capabilities | Additional Verification Needed |
| --- | --- | --- |
| **Unauthenticated** | Login, registration, account recovery, public content | Which routes are truly public, redirects, caching, and auth |
| **Standard user** | Profile page, own data list, limited edits | Check server-side object-level authorization |
| **Operations staff** | Workflow management, reports, bulk actions | Operational side effects and audit trails |
| **Test administrator** | Accounts, configuration, policies | Do not trigger destructive features outside scenarios |
| **Different feature flags** | Experimental screens, new flows, secondary endpoints | Is it enabled in the target release? |
| **Different data states** | Draft, submitted, locked, expired, empty | Which buttons appear and are permitted per workflow |

The matrix can add viewport (desktop/mobile), locale, browser type, tenant, or app version **when they genuinely alter the surface**. Do not multiply all dimensions into thousands of cases if risk does not warrant it; prioritize combinations by threat model and testability.

### 7.2. Do Not Equate Frontend Guards with Backend Authorization

Example:

~~~jsx
function AdminLink({ currentUser }) {
  return currentUser.role === "admin"
    ? <a href="/admin/reports">Admin reports</a>
    : null;
}
~~~

This is a **link-rendering condition**, not proof that `/admin/reports` or its underlying API is properly protected. In the surface map:

- Route `/admin/reports`: DECLARED.
- With a test admin account: can become OBSERVED if accessed within scope.
- With a regular account: the hidden link **does not replace** server-side authorization testing.
- Unauthorized access test scenarios: a **separate** task requiring approval, scope, and safe data.

### 7.3. Sessions and Logout

Do not accidentally reuse sessions across roles during observation. Browser profiles/test accounts must remain cleanly separated. When switching roles, check:

- Did menus and routes update for the new session?
- Which requests use cookies, bearer headers, or the corresponding auth mechanism?
- Does sensitive data from the previous session linger in UI/client cache?
- Are WebSockets/polling torn down and recreated for the new session?

**Observing** stale data remaining visible does not automatically prove a server-side leak; verify where the data is stored and whether another user can actually access it in the test environment.

## 8. Safe Step-by-Step Discovery Workflow

Before launching any crawler, establish a **scope agreement**: authorized hostnames/origins and services, permitted methods, schedule, test accounts, load caps, untouched paths, rollback scenarios, contacts, and logging rules.

### Step 1 — Lock Scope and Protect the Environment

- Identify in-scope SPA/frontend and backend APIs; explicitly note any other origins/hostnames.
- Use only staging or authorized environments, with synthetic data and proper test permissions.
- List endpoints/actions **prohibited from automated execution**: deletes, payments, real email/SMS sending, role changes, bulk resets, large exports, heavy job creation.
- Set time, rate, page/record caps, and stop conditions.
- Record build/commit version, browser, login state, feature flag configuration, and timestamp.

On shared environments, even a read call can trigger auditing, caching, or other side effects. **Do not rely solely on the HTTP method name** to assume a request is safe.

### Step 2 — Draft Preliminary Routes from Authorized Sources

Read the router config of the matching commit when authorized; note **route patterns**, nested paths, guards, lazy imports, redirects, and 404s. Use synthetic path data:

~~~text
DECLARED:
  /
  /login
  /orders
  /orders/:orderId
  /settings/profile
  /admin/reports (role-gated, not yet observed)
~~~

This is still **expected**, not an active route list. Without source access, rely on observed navigation and owner-provided docs/APIs; do not guess sensitive paths outside scope.

### Step 3 — Open a Browser Session and Verify Screens

- Start with the designated test account, role, data, and route.
- Record URLs before/after navigation; distinguish BrowserRouter/HashRouter and redirects.
- Inspect the rendered DOM **after JavaScript and data finish loading**.
- Mark viewed menus/tabs/modals and untriggered components.
- Safely check loading, empty states, pagination, and business errors.

Keep **short, repeatable journeys** rather than clicking every element randomly. Record preconditions for actions requiring a wizard or a record in a specific state.

### Step 4 — Document Forms and Inputs

For each discovered form/input:

1. Route + UI state + selector or label description.
2. Field names/types, valid synthetic value sets, validation, hidden inputs.
3. Submit trigger and expected request.
4. Required permissions, CSRF/cookie context if present, sensitive data passing through.
5. Side effects and whether submission is authorized.

If submission is unauthorized, record `OBSERVED_UI_ONLY`; do not "try submitting" with random data.

### Step 5 — Inventory Action Buttons and Events

Classify every button/menu/tab: navigate, read, modify, sensitive action, upload/download, async workflow. A button that merely opens a modal has a **UI action**; the button inside the modal may trigger an **API mutation**.

Inspect event handlers in code or Developer Tools when authorized. Do not write a loop that clicks all elements automatically, as deletion or event dispatch can occur without confirmation prompts.

### Step 6 — Cross-Check Dynamic Requests

In **Developer Tools Network** or an authorized testing proxy:

- Record method, **path pattern**, content type, status code, operation name, and relationship to UI action.
- Retain parameter names/schemas while masking tokens, cookies, PII, payment data, and personal identifiers.
- Distinguish explicit post-click requests from initialization requests, preloads, polling, service workers, and third-party requests.
- Record GraphQL operations or WebSocket message types if in scope.
- Check which APIs actually belong to the authorized system; never expand to partner origins unprompted.

### Step 7 — Supplement with Controlled Discovery Tools

ZAP provides traditional web discovery and, with appropriate configuration/add-ons, **AJAX crawling**/browser-based crawling to observe JavaScript applications. Exact behavior and option names vary by ZAP version. Before running:

- Confirm **scope/context**, session, and authentication state; lock targets to allowed hosts/paths.
- Identify URLs/actions that **must be excluded** from crawling due to mutations or out-of-scope targets.
- Choose appropriate concurrency, duration, depth/request limits, and stop conditions.
- Monitor logs to see which dynamic routes the crawler loaded and whether it hit logout/timeout or lacked permissions.
- Never treat spider output as a complete surface list, especially for non-link buttons, modals, and lazy components.

**Passive scanning** of captured responses does not mean the prior **crawling** step was entirely passive. A browser/crawler still sends requests and can cause effects if the application has endpoints violating HTTP semantics. **Active scanning** is a separate activity and must only be run with explicit authorization.

### Step 8 — Merge, Verify, and Close Gaps

Merge information from router configs, browser, network, backend schemas, and ZAP:

~~~mermaid
flowchart LR
    A["Router/source (DECLARED)"] --> E["Unified inventory"]
    B["Browser UI & actions (OBSERVED)"] --> E
    C["Network/API/GraphQL/WS (OBSERVED)"] --> E
    D["ZAP crawl & app tests (OBSERVED)"] --> E
    E --> F["Merge route patterns, UI states, API operations"]
    F --> G["Verify roles, permissions, side effects, build"]
    G --> H["DAST scope + related SAST checks"]
    G --> I["Coverage gaps and supplementary discovery plan"]
~~~

Never use the raw count of found routes as evidence of "100% coverage". Compare against **planned scope** and routes/actions that are **verified, unverified, or intentionally out of scope**.

## 9. Standardizing the Surface Inventory Table

For another tester to reuse it, each record should include at least: ID, route pattern, UI state/role, trigger, method/API operation, inputs, side effects, observation status, evidence, and owner.

### 9.1. Illustrative Table

| ID | Route + State | Component/Trigger | Request/Operation | Impact Type | Status |
| --- | --- | --- | --- | --- | --- |
| UI-01 | `/orders`, user | Post-login list | `GET /api/orders?page=...` | Read | OBSERVED |
| UI-02 | `/orders/:id`, user | Detail link | `GET /api/orders/:id` | Object-level read | OBSERVED |
| UI-03 | `/orders/:id`, user | Edit address modal | `PATCH /api/orders/:id/address` | Modify data | UI OBSERVED, API NOT_EXECUTED |
| UI-04 | `/reports`, staff | Export report button | `POST /api/reports/export` | Create job/download | DECLARED |
| UI-05 | `/search`, public | Autocomplete | `GET /api/suggest?q=...` | Input-driven read | OBSERVED |
| UI-06 | `/admin/reports`, admin | Admin menu | Unverified | Potentially sensitive | NOT_TESTED |

When recording dynamic paths, retain the `:id` form and **avoid storing real customer IDs**. Synthetic test data can be linked via fixture codes or test run IDs.

### 9.2. Illustrative YAML Record

~~~yaml
# This is an illustrative inventory record, not a ZAP/Semgrep/CodeQL configuration.
inventory_item:
  id: "UI-03"
  app: "orders-spa"
  source_commit: "abc1234"
  environment: "authorized-staging"
  route_pattern: "/orders/:orderId"
  ui_state: "detail > shipping tab > edit modal"
  role: "customer-test"
  trigger: "click Edit address"
  form:
    fields: ["street", "city", "postalCode"]
    validation: "client-side + server-side expected"
  network:
    method: "PATCH"
    path_pattern: "/api/orders/:orderId/address"
    payload_schema: "{street, city, postalCode}"
  side_effects: ["update address", "possible event notification"]
  discovery_status: "UI_OBSERVED_API_NOT_EXECUTED"
  evidence:
    - "REDACTED-DEVTOOLS-NETWORK-REF"
  open_questions:
    - "Confirm server-side object authorization"
    - "Confirm notification side effect in test environment"
  owner: "AppSec + orders-service"
~~~

**Never fabricate evidence**: the table above uses synthetic data to teach record formatting. In real reports, `evidence` must point to authorized logs/traces with sensitive data removed.

### 9.3. Normalizing Names Instead of Storing Full URLs

To reduce duplicate entries:

- Normalize `/orders/123` and `/orders/456` into route pattern `/orders/:orderId`.
- For APIs, preserve **method + path + operation**: `GET /api/orders/:id` differs from `DELETE /api/orders/:id`.
- For GraphQL, preserve `operationName` and `query/mutation/subscription` type.
- For UI, preserve **route + role + state + trigger**: a "Save" button in two different modals should not be merged automatically.
- For WebSocket/SSE, record **connection path + event/message type**; the same URL may serve many operations.
- Record version/build and observation status type to compare across runs.

This is **deduplication for mapping**, not a way to skip actions with different risks.

## 10. From Surface Map to Prioritizing Security Tests

Surface discovery does not by itself confirm vulnerabilities. It determines **where to test and which techniques fit**.

### 10.1. Mapping to Security Questions

| Observed Surface | Risk Hypothesis | How Can SAST Help? | How Can DAST/Integration Tests Help? |
| --- | --- | --- | --- |
| Detail route `/orders/:id` | Object-level access control (BOLA/IDOR) | Inspect controller/service patterns and authorization if suitable rules exist | Verify with two test accounts and synthetic data, as authorized |
| Search/filter form | Injection, untrusted data handling | Trace data flow from input to SQL/template/command sinks | Safely observe validation and runtime responses |
| Profile update form | Validation, CSRF, data modification permissions | Inspect permission checks and request/session design in code | Test permissions/CSRF within scope and real auth config |
| File upload | Type/content validation, file storage and read permissions | Inspect file handling, paths, metadata, parsers | Test with safe dummy files, size/type limits |
| Report download | Data/download-path leakage, unprivileged job creation | Inspect data-export sinks, roles, and token handling | Verify data scope and permissions with test accounts |
| API content rendered into HTML | DOM XSS, improper output context handling | Find source–sinks like `innerHTML` with appropriate rules | Verify rendering in authorized browser with safe data |
| Sensitive transaction buttons | Replay, duplicate submission, idempotency | Inspect guards and transaction flows if modeled | Test business states and side effects in isolated environment |
| WebSocket/subscription | Channel/message-level authorization | Review message handling and auth code | Test connection, auth refresh, and message permissions in scope |

Do not infer that an `<input>` form implies XSS, or an `:id` route implies IDOR. Verify **source, data flow, sink, permissions, and execution preconditions** before classifying a finding.

### 10.2. Choosing Techniques Based on Surface Characteristics

**Prefer SAST** when source code is available and you want to inspect rarely executed data paths, input-handling functions, hard-coded secrets, dangerous sinks, or missing well-defined authorization patterns. SAST also helps list **declared** routes/handlers not necessarily active in the current build.

**Prefer DAST and integration tests** when observing authentication, role-based authorization, session-dependent CSRF, cookie handling, redirects, DOM rendering, or runtime behavior. For side-effect interactions, use an authorized safe environment and data.

**Combine both** when an SPA route links to a server handler: use source to understand preconditions and hypotheses, browser/Network to observe real requests, and ZAP or integration tests to evaluate behavior within a clear scope.

## 11. Evaluating Discovery Coverage

Discovery is a **measurable process**, yet no unconditional percentage can prove every surface has been found.

### 11.1. Planned Scope vs. Observed Scope

Example:

~~~text
Planned roles:       guest, customer-test, staff-test
Observed roles:      guest, customer-test
Unobserved role:     staff-test (account not yet provisioned)

Declared UI routes:  12
Observed UI routes:  9
Unobserved routes:   3 (2 role-gated, 1 feature flag off)

Declared forms:      7
Observed forms:      6
Submit authorized:   3
Submit not executed: 3

Dynamic components:  search suggestion, modal edit, infinite scroll
Coverage gaps:       report export side effect, staff-only dashboard
~~~

You can state **9/12 declared routes observed** under these test conditions. You cannot say "75% of the entire attack surface was tested", because the declared route set may **exclude** backend endpoints, WebSocket messages, and features hidden behind unknown states.

### 11.2. Useful Metrics

| Metric | Denominator | Limitation |
| --- | --- | --- |
| **Route observation rate** | Routes in planned source/route inventory | Dynamic/undeclared routes may be missed |
| **Form discovery coverage** | Expected forms per UI spec or test flows | Conditional/lazy forms may not yet be listed |
| **Action mapping coverage** | Identified buttons/actions in scope | Cannot infer from button count in initial DOM |
| **API operation coverage** | OpenAPI/backend route list provided by owner | Schemas can be stale; private/GraphQL APIs incomplete |
| **Role-state coverage** | Approved role and state matrix | Combinations grow large; must select by risk |
| **Verification coverage** | Actions authorized for verification | A "not executed" action must be logged as a gap, not a security failure |

All metrics must be tied to **build/commit, language, role, browser, scope, timestamp, and measurement method**. When baseline data changes, comparisons must separate truly new surface from test environment differences.

### 11.3. Error States Are Not Security Conclusions

| Case | Appropriate Reporting |
| --- | --- |
| Crawler fails to log in | `AUTH_SETUP_FAILED`; do not count post-login routes as safe |
| Account receives 403 on admin route | Record role and condition; **underlying functionality untested** |
| Lazy chunk fails to load | `DYNAMIC_CONTENT_NOT_OBSERVED`; investigate network/build error |
| API times out on staging | `OBSERVATION_INCOMPLETE` with load conditions |
| Infinite scroll does not reach end | Record page limit and observed pagination API |
| Dangerous button excluded per ROE | `EXCLUDED_BY_SCOPE` with reason and owner |
| SAST fails to parse router file | `STATIC_COVERAGE_GAP`; do not assume route does not exist |

**ROE (Rules of Engagement)** are the testing rules and constraints agreed upon by stakeholders. All scope decisions and test actions must comply with ROE.

## 12. Integrating the Surface Map into CI/CD

In DevSecOps, discovery should help **detect surface changes between releases**, rather than turning into an unbounded crawler running on production.

### 12.1. Two Verification Tiers

**Fast tier at pull request:**

- Static diff analysis of routers, frontend API clients, backend route definitions, schemas, and form/action handlers.
- Flag new routes/operations, new methods, forms handling sensitive data, or guard changes.
- Run Semgrep/CodeQL SAST appropriate to changed code and store results/coverage.
- Require security review when adding sensitive endpoints or side-effect actions.

**Pre-release or scheduled staging tier:**

- Launch the application with test data and authorized accounts/roles.
- Execute smoke/browser flows to observe core routes, forms, and dynamic content.
- Run scoped ZAP/browser crawling within approved limits; gather API/DOM observations.
- Compare **declared vs. observed** against the baseline map, recording gaps and owners.
- Only run deep dynamic checks with explicit scenarios and authorization; never auto-enable active scanning for every action.

### 12.2. Quality Gate Diagram

~~~mermaid
flowchart TD
    A["PR changes routes/forms/actions/APIs"] --> B["SAST + static route/schema analysis"]
    B --> C["Update expected inventory"]
    C --> D["Deploy staging with test data and roles"]
    D --> E["Scoped browser flows and ZAP discovery"]
    E --> F["Compare declared/observed, auth, and side-effect map"]
    F --> G{"Gaps or new sensitive actions?"}
    G -->|Yes| H["Owner/AppSec review; add tests or record exception"]
    G -->|No| I["Store inventory, evidence, and coverage"]
    H --> I
    I --> J["Apply release policy; do not infer security from 0 findings"]
~~~

### 12.3. Change-Detection Pseudocode

~~~text
baseline = load_approved_attack_surface_inventory()
declared = collect_router_and_api_definitions_for_target_commit()
observed = run_authorized_staging_browser_flows_with_limits()

if observed.auth_failed or observed.crawler_failed:
    mark("DISCOVERY_INCOMPLETE")

new_routes = compare_route_patterns(declared, baseline)
new_actions = compare_actions_and_methods(observed, baseline)
gaps = compare_planned_scope_to_observed(declared, observed)

if new_actions.include_sensitive_side_effects:
    require_owner_review_and_safe_test_plan()

if gaps.include_high_risk_unobserved_parts:
    record_coverage_gap_and_block_or_approve_exception_per_policy()

publish_redacted_inventory_diff_and_evidence()
~~~

This is **pseudocode**, not a runnable tool. Production pipelines require version pinning, secret isolation, rate limiting, test fixture management, and cleanup workflows. A route newly added in source yet undeployed **must not be equated** with a new endpoint observed at runtime.

### 12.4. Managing Drift and False Alarms

A release may upgrade a router package **without changing behavior**, producing a large source diff while the route inventory stays unchanged. Conversely, toggling a feature flag or API gateway rule can change the runtime surface without editing frontend code. Therefore:

1. Normalize route patterns rather than comparing URLs with concrete IDs.
2. Separate changes in **code declarations**, **deployed capabilities**, **role visibility**, and **observed requests**.
3. Record verdicts `NEW`, `REMOVED`, `CHANGED`, or `NOT_OBSERVED` backed by evidence.
4. Use review to prevent false alarms from session or test-data changes.
5. Maintain baseline versions and rollback plans for automated discovery jobs.

Do not turn off the entire discovery step simply because several routes are unobserved; instead improve login scenarios, data fixtures, selectors, and gap reporting.

## 13. Handling Confusing Situations

| Situation | Common Misconception | Evidence-Based Handling |
| --- | --- | --- |
| Initial HTML only has `<div id="root">` | "There are no forms or routes" | Wait for SPA render, check router config and dynamic DOM |
| Browser navigates to `/orders/42` without reload | "No new request means no API" | Inspect prior requests, cache/client store, and fetch code |
| "View report" button has no `href` | "Not part of attack surface" | Inspect handler, request, permissions, and side effects |
| Route only appears after login | "Public crawl is sufficient" | Use provisioned test accounts, build role/state matrix |
| Browser crawler reports 100 links | "100 features tested" | Normalize routes, identify actions/forms and distinct APIs |
| `/admin` found in JS bundle | "Admin endpoint is public" | Merely DECLARED; must verify deployment and authorization |
| Infinite scroll has no pagination UI | "Only the first page exists" | Inspect Network/cursor and bounded scroll fetches |
| Multiple requests to `/graphql` | "Only one endpoint to review" | Distinguish queries/mutations and operations |
| ZAP cannot reach a modal | "The modal is safe" | Log gap, use authorized manual browser flow |
| "Delete" button is hidden | "Cannot delete on server" | UI hiding does not replace server-side authorization |
| GET changes state | "GET is always safe for crawlers" | Document side effects, exclude from auto-crawling |
| Response comes from service worker | "API does not exist" | Distinguish cache vs. network; check build/session |

## 14. Hands-On Exercises

### Exercise A — Distinguishing SPA Routes and APIs

A React app has the route `/customers/:customerId`. When a user opens the page, Network shows `GET /api/customers/51` and `GET /api/customers/51/orders`. A "Notes" tab calls `GET /api/customers/51/notes` after being clicked.

**Task:** build a minimal inventory containing the route and APIs; identify what would be missed by reading initial HTML alone.

**Hint:** one UI route `/customers/:customerId` maps to **three read API operations**; notes only appear after tab interaction. Use the path pattern `:customerId` without retaining real customer IDs; the map must record role and state.

### Exercise B — Sensitive Button Without a Link

On `/orders/:id`, a "Cancel order" button uses `onClick` to send `POST /api/orders/:id/cancel`. The staging environment shares data with a notification system.

**Task:** should a crawler auto-click it during discovery? What should be recorded?

**Hint:** do not auto-click. Mark as a **side-effect action**, record method/path from source if available, preconditions, notification recipients, and status `DECLARED/NOT_EXECUTED`. Only test once the owner provides isolated data and rollback procedures, ensuring no unintended real notifications are sent.

### Exercise C — Coverage Failure Due to Authentication

ZAP's crawler opens `/login` yet misses `/dashboard` and `/settings`. The router source has both routes; the expected test account has not yet been provisioned.

**Task:** can you report "no post-login surface exists"?

**Hint:** no. Mark the routes as **DECLARED**, not OBSERVED; the issue is an **auth setup/coverage gap**. Request an authorized account and valid discovery plan; never use real user accounts or attempt to bypass login.

### Exercise D — Infinite Scroll and GraphQL

A search page uses infinite scroll; each scroll calls `POST /graphql` with operation `SearchItems` and a `cursor` variable. A "Save filter" button also uses `POST /graphql` but with operation `SaveFilter`.

**Task:** how many API operations should be recorded? What must be verified before testing?

**Hint:** at least **two distinct operations** despite identical method/path. `SearchItems` is a read/pagination query, whereas `SaveFilter` may be a state-changing mutation. Cap page counts and determine permissions and side effects before invoking the save operation.

### Exercise E — Dynamic Route Security

An admin menu only renders if `currentUser.role === "admin"`; the API `GET /api/admin/reports` is declared in backend source. The tester only has a standard user account.

**Task:** what conclusions are valid regarding auth and scope?

**Hint:** you can record the route and endpoint as **DECLARED**, and that the admin menu does not render for the standard role. You cannot conclude **server authz passes** or fails from this. An approved authorization test scenario, appropriate test accounts, and request/response evidence are required.

### Exercise F — Two Conflicting Discovery Reports

Router code lists 14 routes; the browser observes 11 routes; ZAP records 18 URLs, including 6 `/orders/:id` paths with different IDs and several CSS assets.

**Task:** can you use 18/14 as a coverage ratio?

**Hint:** no. The two sets have **different counting units**. Normalize route patterns, exclude static assets from functional routes, and separate backend operations. Then compare at the same commit/role/state, documenting the three declared-but-unobserved routes and why.

### Exercise G — Choosing SAST and DAST

An SPA form accepts `searchTerm` and the frontend sends it to `GET /api/search`. Backend source shows the input flowing into a dynamic SQL builder; meanwhile the response is rendered by a UI component.

**Task:** propose a verification plan without causing side effects.

**Hint:** use SAST/code review to inspect source–sink and parameter binding; use fixtures and unit/integration tests on synthetic data; observe requests/responses in a staging browser; evaluate DOM rendering with authorized checks. Do not conclude SQL injection or XSS merely from the existence of an input.

## 15. Checklist Before Concluding Surface Discovery

### Scope and Preconditions

- [ ] Authorization obtained for hosts, origins, schedule, accounts, and action types.
- [ ] List of sensitive actions to avoid or test only under scripted scenarios.
- [ ] Synthetic data used, load capped, owner and rollback plan documented.
- [ ] Commit/build, browser, roles, sessions, and relevant feature flags recorded.

### Routes and Navigation

- [ ] SPA routes, server endpoints, static resources, and WebSocket/GraphQL distinguished.
- [ ] Nested/dynamic routes, redirects, hash routes, and wildcards checked within scope.
- [ ] DECLARED/OBSERVED/VERIFIED/NOT_TESTED status recorded per role/state.
- [ ] Frontend guards or hidden buttons never equated with server-side access control.

### Forms and Actions

- [ ] Forms/fields/submit handlers cataloged, including modals and controlled forms.
- [ ] Navigation, read, write, upload/download, sensitive, and external-workflow buttons classified.
- [ ] UI actions linked to request methods/paths/operations where evidenced.
- [ ] No unapproved clicking or submission of out-of-scope side-effect actions.

### Dynamically Loaded Content

- [ ] Lazy views, tabs, infinite scroll, autocomplete, and empty/error states inspected where reasonable.
- [ ] Page, role, time, data limits and reasons for unobserved areas documented.
- [ ] Real network requests distinguished from cache/service worker responses.
- [ ] Relevant in-scope WebSocket/SSE/GraphQL operations listed.

### Outputs and Next Steps

- [ ] Inventory normalizes route patterns, API methods, and UI states.
- [ ] Evidence redacted of tokens/PII; no sensitive data copied into reports.
- [ ] Planned scope compared against observed scope, listing coverage gaps and owners.
- [ ] SAST/DAST questions prioritized by real risk without unsubstantiated findings.
- [ ] Crawler/auth/setup failures logged separately rather than converted into "tested safe".
- [ ] Baseline test/browser flows or maps saved for comparison in future releases.

## Key Takeaways

**SPA surface discovery means mapping navigation paths, UI states, user actions, and underlying requests/services**, not merely counting anchor tags or URLs. Combine router/source, rendered browser views, Network/Proxy traffic, and discovery tools like ZAP within authorized scope; capture forms, sensitive buttons, modals, lazy content, pagination, GraphQL, WebSockets, and role-specific screens. **SAST** reveals declarations and code flows needing attention; **DAST** observes the running application, yet both have blind spots. A good map always distinguishes **declared, observed, verified, and untested**, records side effects and coverage limits, and uses that evidence to prioritize safe, repeatable DevSecOps testing.
