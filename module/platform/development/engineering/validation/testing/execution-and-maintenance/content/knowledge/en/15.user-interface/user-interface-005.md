# Distinguishing UI Defects from Network or Backend API Errors

When users see a blank screen, an unresponsive button, data failing to load, or an error message, the root cause can lie in several different layers. Browser-side JavaScript may have thrown an exception; the request may never have left the machine; the network may have dropped; the API may have returned an HTTP error; or the API may have succeeded while returning data in a structure different from what the UI expects.

In testing operations, it is necessary to identify **the first layer with evidence of incorrect behavior**. Do not conclude "frontend bug" solely because an error appears on screen, nor conclude "backend bug" solely because a request failed. The UI is where the user observes the symptom; Network, Console, requests/responses, traces, and logs help pinpoint the cause.

This lesson covers how to classify UI errors, browser errors, network errors, and API errors; how to read Network and Console panels; how to reconcile HTTP statuses with response bodies; how to collect evidence; and how to reproduce, test, and report defects against the right responsible layer.

## 1. Distinguishing Symptoms from Root Causes

A symptom is what the user sees or cannot interact with. The root cause is the technical condition producing that symptom.

For example, a user clicks "Save" and the screen does not update. Any of the following could happen:

- The event handler is not invoked because the button is disabled or covered by an overlay.
- JavaScript throws an exception before sending the request.
- The request is blocked by a browser policy or lacks connectivity.
- The API returns 401 because the token expired.
- The API returns 500 due to a data-processing error.
- The API returns 200, but the body does not match the schema, causing the UI to fail rendering.
- The API saves successfully, but the frontend fails to update cache or state.
- The request succeeds, but the response arrives late and is overwritten by a newer request.
- A service worker or cache returns stale data.

A good report describes the symptom first, then presents evidence pointing to the failing layer. When data is insufficient, mark the status as "undetermined" rather than guessing the cause intuitively.

## 2. Layers in a UI Request Flow

An interaction from user action to rendered data typically traverses multiple layers:

~~~text
User action
    |
    v
UI component / event handler
    |
    v
Frontend state and validation
    |
    v
HTTP client / browser Fetch or XHR
    |
    v
Browser network stack
    |
    v
DNS / TLS / proxy / CDN / gateway
    |
    v
API gateway / authentication
    |
    v
Backend service
    |
    v
Database / downstream dependency
    |
    v
HTTP response
    |
    v
Frontend parsing / state update
    |
    v
UI render
~~~

A failure at any point can produce the exact same symptom. Determine which layer completed the last successful step:

- Did the user interaction trigger the handler?
- Did the frontend construct the request?
- Did the browser send the request?
- Was an HTTP response received?
- Did the response contain the expected content and schema?
- Did the frontend parse the response, update state, and render properly?

These questions form a diagnostic path down from the UI to the API and back up to the UI.

## 3. Classifying Errors by Evidence

| Error Category | Common Signs | Evidence to Look For |
|---|---|---|
| UI/component | Click has no response, broken layout, data does not render | DOM, event handler, component state, screenshot |
| JavaScript/runtime | Console shows exception, chunk fails to load, promise rejection | Stack trace, source map, console log |
| Browser/client policy | CORS, mixed content, CSP, blocked request | Console message, request blocked reason, response headers |
| Network/transport | DNS, TLS, connection reset, offline, timeout | Network error, timing, proxy/DNS/TLS diagnostics |
| Gateway/auth | 401, 403, 429, gateway timeout | HTTP status, response body, gateway/request ID |
| API/backend | Contract 4xx/5xx, validation or processing failure | Request/response, server logs, traces |
| Data/contract | HTTP succeeds but body is wrong, missing field, or wrong type | Response payload, schema, frontend parse error |
| State/concurrency | Old response overwrites new response, stale data | Request sequence, timestamps, state transitions |
| Cache/service worker | Stale data, mismatched asset versions | Cache headers, service worker, asset/build version |

A single sign is only a clue, not the final conclusion. For example, a 401 may be the expected API response when a session expires; the UI can still have a bug if it fails to redirect the user to sign in or display an appropriate message.

## 4. Top-Down Diagnostic Workflow

When reproducing a defect, follow this order:

1. Record the exact action, page, user role, timestamp, and environment.
2. Open DevTools before acting; enable Preserve log on Network if navigation might clear requests.
3. Watch Console for exceptions or browser policy errors.
4. Inspect Network: whether the request appeared, its status, timing, and response.
5. If there is no HTTP response, check browser blocked reason, DNS, TLS, proxy, offline status, and timeouts.
6. If an HTTP response exists, read status, headers, body, and request/correlation ID.
7. Compare the API response against the contract and expected frontend data.
8. Verify whether the frontend parses the response, updates state, and renders correctly.
9. Correlate with backend logs or distributed traces using the request ID.
10. Document the conclusion, confidence level, and missing evidence.

Do not change multiple conditions simultaneously while reproducing. Changing the browser, account, network, and data all at once makes it hard to tell which factor made the error vanish.

## 5. Using the Network Panel to Confirm Whether Requests Were Actually Sent

The Network panel shows which requests the browser recorded and the client-side observed outcomes.

Commonly useful columns:

- **Name:** URL or resource name.
- **Method:** GET, POST, PUT, PATCH, DELETE, or other methods.
- **Status:** HTTP status or browser-displayed error state.
- **Type:** `fetch`, `xhr`, `document`, `script`, `stylesheet`, `image`.
- **Initiator:** Script, component, or resource that initiated the request.
- **Size:** Transferred bytes or content served from cache.
- **Time/Waterfall:** Duration and phases of the request.

During investigation, select the specific request and inspect:

- Request URL and method.
- Query string and path parameters.
- Request headers.
- Request payload.
- Response headers.
- Response body or preview.
- Timing.
- Initiator stack.
- Cookies and authentication metadata at the permitted level.
- Redirect chain and blocked reason, if any.

If no corresponding request exists, the failure likely occurred before the HTTP client: event handler, validation, state guard, or JavaScript exception. However, verify that proper filters are active and the request was not accidentally filtered out.

## 6. Distinguishing HTTP Errors from Network Errors

An HTTP error occurs when the browser receives a response with a status code indicating an unsuccessful request per the contract or HTTP semantics, such as 400, 401, 403, 404, 429, or 500.

A network error occurs when the client does not receive a usable HTTP response. Examples:

- DNS fails to resolve the hostname.
- TCP/TLS connection cannot be established.
- Connection reset.
- Request blocked by the browser.
- CORS prevents JavaScript from reading the response.
- Client timeout or offline user.

With the Fetch API, HTTP 404 or 500 does not automatically reject the Promise. The Promise usually resolves with a `Response`; code must check `response.ok` or `response.status`. Conversely, network failures or certain policy errors can reject the Promise.

Example:

~~~javascript
async function loadProfile() {
  try {
    const response = await fetch("/api/profile");

    if (!response.ok) {
      throw new Error(
        "HTTP request failed: " + response.status
      );
    }

    const profile = await response.json();
    renderProfile(profile);
  } catch (error) {
    // Error may be network/policy, a thrown HTTP error,
    // or a parse/render error arising in this flow.
    showError(error.message);
  }
}
~~~

This illustrative snippet shows a single `catch` block can receive multiple error categories. Do not label every exception caught there as "network lost." Classify based on exception type, whether a response exists, and logging at each step.

## 7. Reading HTTP Status Codes in Context

| Status | Common Meaning | Investigation Direction |
|---|---|---|
| 200 | Request succeeded per contract | Does the body match the expected schema and data? |
| 201 | Resource created | Does the UI use the right resource ID/location? |
| 202 | Request accepted for asynchronous processing | Is the operation tracked to its final outcome? |
| 204 | Success, no response body | Is the frontend trying to parse empty JSON? |
| 400 | Invalid request | Payload, validation, and error mapping |
| 401 | Unauthenticated or invalid credentials | Token, session, refresh flow |
| 403 | Forbidden | Role, permission, tenant policy |
| 404 | Resource or route does not exist | URL, ID, routing, and resource state |
| 409 | Conflict | Version, duplicate, or business state |
| 422 | Syntactically valid content failing business rules | Business validation |
| 429 | Rate limit | Quota, Retry-After, client backoff |
| 500 | Internal server error | Backend logs and traces |
| 502 | Gateway received invalid response from upstream | Gateway and upstream health |
| 503 | Service temporarily unavailable | Capacity, maintenance, dependencies |
| 504 | Gateway timeout waiting on upstream | Latency, timeout chain, workers/dependencies |

Do not assign root cause solely from status codes. For instance, a 404 could result from a wrong frontend route, a missing ID, or access permissions intentionally masked as 404. Cross-check response bodies, route contracts, and server logs.

## 8. Identifying JavaScript Errors Before Sending Requests

If an interaction generates no request, inspect Console and initiator code.

Common causes:

- Event handler is not attached or does not fire.
- Component unmounts before the callback completes.
- `null`/`undefined` value is accessed as an object.
- JSON parsing or validation throws an exception.
- Unhandled promise rejection.
- Chunk import or script fails to load.
- Runtime error during state update or render.
- Browser extension or injected script interference.
- CSP blocks scripts or connections/resources by policy.

For example, the code below can fail before calling the API:

~~~javascript
function submitOrder(formState) {
  const customerId = formState.customer.id;
  return fetch("/api/orders", {
    method: "POST",
    body: JSON.stringify({ customerId })
  });
}
~~~

If `formState.customer` is null, the exception happens before `fetch`. The Network panel will show no order-creation request. Stack traces and state at the time of failure are critical evidence.

When source is minified, ensure source maps match the exact build. Source maps from a different version can point to inaccurate code lines.

## 9. UI Failures After a Successful API Response

A request can return 2xx while the UI still fails. Common causes:

- Response body does not match the schema expected by the frontend.
- Required field is missing or changed type.
- API returns 204, yet the frontend calls `response.json()`.
- Backend returns `null`, while the UI assumes an object is always present.
- Large or deeply nested data breaks component processing.
- Dates, timezones, currencies, or enums are misinterpreted.
- Frontend updates state out of order.
- Component throws a render exception after receiving data.
- UI fails to invalidate or refresh cache after mutation.

Example of a 204 response:

~~~javascript
const response = await fetch("/api/preferences", {
  method: "DELETE"
});

if (!response.ok) {
  throw new Error("Delete failed");
}

// For 204, do not call response.json().
return;
~~~

If the API contract permits an empty response body, the frontend must handle it properly. Do not ask the backend to return dummy JSON merely to cover up a client parsing bug when the contract specifies 204.

## 10. Inspecting Request Payloads and Response Schemas

When a request is sent and the API returns a response, compare actual payloads against the contract:

- Field names and casing.
- Required/optional/nullability.
- Data types: string, number, boolean, array, object.
- Enums and unknown values.
- Date/time formats and timezones.
- Decimal precision, units, and currency.
- Pagination, sorting, and filtering.
- Error response schema.
- Version headers or API version in URL.

For example, the frontend expects `totalCount` as a number, but the API returns a string:

~~~json
{
  "totalCount": "25",
  "items": []
}
~~~

JavaScript may coerce types implicitly in some expressions, yet strict comparisons or formatting can fail. If the API contract specifies a number, this response is a contract mismatch even with HTTP status 200.

Preserve masked payloads and schema versions. Never include tokens, cookies, or personal data in screenshots, HAR files, or bug reports.

## 11. CORS, CSP, and Mixed Content

A request may be unreadable by JavaScript even when the server received the request or returned a response.

**CORS** is the browser mechanism controlling whether an origin may read resources from another origin. Common signs:

- Console reports missing or mismatched `Access-Control-Allow-Origin`.
- Preflight `OPTIONS` fails.
- Credentials are sent with an invalid wildcard origin.
- Allowed headers or methods exclude the actual request.

**CSP** can block scripts, connections, frames, or resources by policy. Console typically names the violated directive.

**Mixed content** occurs when an HTTPS page attempts to load insecure HTTP resources. The browser may block requests or upgrade certain request types per policy.

Do not fix CORS by disabling browser protections or opening wildcards arbitrarily. Check origins, credentials, methods, allowed headers, and environment-specific policies. CORS is usually a server/gateway configuration, though display and error handling may reside in the frontend.

## 12. DNS, TLS, Proxies, and Network Connectivity

When there is no HTTP response, examine the transport layers:

- Does DNS resolve the correct hostname and IP?
- Can a TCP connection be established?
- Is the TLS certificate valid, matching the hostname, with a trusted chain?
- Does a proxy/VPN/firewall block or modify the connection?
- Are there certificate pinning or client certificate errors?
- Is the browser online or switching networks?
- Did the request time out at the browser, proxy, gateway, or upstream?

The Network panel may show `ERR_NAME_NOT_RESOLVED`, `ERR_CONNECTION_RESET`, `ERR_CERT_AUTHORITY_INVALID`, `ERR_TIMED_OUT`, or similar messages. These are browser/network stack error codes, not HTTP statuses from the API.

Record browser version, OS, network context, and timestamp. When possible, check the same endpoint from another authorized environment to distinguish local issues from widespread outages. Never send credentials or sensitive data through unapproved diagnostic tools.

## 13. Timeouts Across Different Layers

A request can have multiple timeouts:

- Frontend abort timeout.
- Browser/network timeout.
- Reverse proxy or API gateway timeout.
- Backend server timeout.
- Database query timeout.
- Downstream HTTP client timeout.

A gateway timeout does not prove the backend stopped processing. The backend may continue and commit data after the gateway already returned 504. For create or update operations, blind client retries can create duplicates.

Record timeout values at each layer, the request ID, and the resulting business state after timeout. For mutations, use idempotency keys or lookup mechanisms to determine whether the first request succeeded.

## 14. Authentication, Sessions, and Permissions

UI failures can stem from sessions or permissions:

- Expired tokens.
- Failed token refresh.
- Cookies omitted due to `SameSite`, `Secure`, or domain/path settings.
- Missing or invalid CSRF tokens.
- Changed roles/permissions.
- Wrong tenant or organization context.
- Backend returns 401/403, yet the UI fails to redirect or display an appropriate state.

Inspect status codes, response error codes, and auth flows. Never copy tokens/cookies into tickets. Use test accounts with defined roles and record role/tenant IDs according to data policies.

If the same request works for an admin but fails for a regular user, inspect permissions and policies before concluding the API is unstable.

## 15. Caching, CDNs, and Service Workers

The UI may display outdated code or data even after the backend was updated.

Cache sources:

- Browser HTTP cache.
- CDN/reverse proxy cache.
- Application cache or query cache.
- Service worker Cache Storage.
- `localStorage`/`sessionStorage` holding stale state.
- Static asset caches with mismatched bundle versions.

Signs include responses with `Age`, `ETag`, `Cache-Control`, `304 Not Modified`, content served from memory/disk cache, or resources served by a service worker.

Inspect asset build IDs and API versions. Compare with cache disabled or a clean profile per approved testing procedures. If the bug disappears when bypassing cache, still identify where the cache policy or versioning is broken rather than merely writing "clearing cache fixes it."

## 16. Race Conditions and Out-of-Order Responses

A UI may send multiple requests close together. An older response arrives after a newer response and overwrites the newer state.

Example:

1. User searches for keyword A.
2. Request A is slow.
3. User switches to keyword B.
4. Request B returns quickly and renders results for B.
5. Request A returns late and overwrites results with A.

The Network panel shows both requests returned 200, yet the UI displays results inconsistent with the current input.

Mitigations can include:

- Aborting old requests when input changes.
- Attaching a sequence/version to requests and applying only the latest response.
- Using fully parameterized query keys.
- Avoiding state updates after a component unmounts.
- Using optimistic updates with rollback when mutations fail.

Tests should control response ordering rather than mocking all responses at the same speed.

## 17. Distinguishing UI Errors from API Errors with an Evidence Matrix

| Observation | First Possibility to Check | Next Evidence |
|---|---|---|
| Button clicked, no request sent | Event handler, validation, disabled state | Console, DOM, component state |
| Request has no HTTP status | Browser policy or network/transport | Blocked reason, DNS/TLS, proxy |
| HTTP 4xx received | Request, auth, permission, or business validation | Response body, API contract |
| HTTP 5xx received | Gateway/backend/downstream | Request ID, server trace |
| HTTP 2xx received, UI fails | Schema, parsing, state update, or rendering | Response body, Console, component stack |
| API returns right data, UI shows stale data | Cache, replica lag, or state race | Cache headers, version, request sequence |
| Fails only for one role | Permission, tenant, or session | Claims/role, response code |
| Fails only on one browser | Browser compatibility, extensions, or policies | Browser version, Console, clean profile |
| Fails only in CI environment | Config, secrets, network route, test data | Environment fingerprint, CI logs |

This matrix guides the next diagnostic step; it does not replace detailed analysis. A single bug can involve multiple layers—for example, the API rightly returns 401 while the UI fails to handle token refresh.

## 18. Correlating Frontend and Backend with Correlation IDs

When a request reaches the gateway or backend, an identifier is needed to link logs across both sides.

Information to collect:

- UI action or test case ID.
- Browser session/test run ID.
- Request ID.
- Correlation ID or trace ID.
- API route and method.
- Timestamp with timezone.
- HTTP status.
- Frontend build/version.
- Backend deployment/version.
- Masked environment and tenant/role.
- Error code and downstream reference.

If the gateway generates a request ID, responses may return it in headers like `X-Request-ID` or `traceparent` per the tracing standard in use. The frontend should include that ID in bug reports.

Do not mint a brand-new correlation ID at every log layer if end-to-end tracing is desired. When multiple spans or child requests exist, preserve trace context and span relationships properly.

## 19. Collecting Evidence in DevTools

A useful evidence bundle can include:

- Screenshots or video capturing the UI symptom.
- Console errors and stack traces.
- Network requests/responses stripped of sensitive data.
- HAR file if policy permits.
- Request ID/correlation ID.
- Timestamp and timezone.
- Browser/version/OS.
- URL, environment, account role.
- Frontend build and API version.
- Steps to reproduce and actual/expected results.

HAR files can contain cookies, authorization headers, query strings, or sensitive payloads. Scrub them before sharing and store them only in authorized locations. Screenshots can also expose names, emails, accounts, or customer data.

Never ask users to send tokens or passwords. Use test accounts and synthetic data.

## 20. Controlled Defect Reproduction

A stable reproduction workflow:

1. Select a specific environment and build.
2. Record browser, OS, viewport, locale, and timezone.
3. Prepare account/role and initial data.
4. Open DevTools, enable Preserve log, and clear filters.
5. Perform the exact sequence of actions.
6. Save Console and Network evidence.
7. Repeat with the same data to determine frequency.
8. Vary a single control variable, such as a different browser or role.
9. Record whether the error reproduces and which conditions alter the outcome.

If the error occurs intermittently, record frequency, wait durations, request counts, and concurrency. Do not change multiple factors at once, as that destroys comparability.

## 21. Testing Frontend Behavior with Unit and Component Tests

Unit/component tests verify UI logic in an isolated environment:

- Event handlers fire upon user interaction.
- Loading, success, empty, and error states render accurately.
- HTTP 4xx/5xx responses map to appropriate messages.
- Response schemas missing fields are handled safely.
- Form validation prevents invalid requests.
- Components do not render stale data.
- Accessibility states and focus are preserved on error.

APIs can be mocked at the frontend layer to exercise each state, but those tests only prove the UI handles the mocked responses. Integration or browser tests are needed to verify actual requests and contracts.

## 22. Verifying Requests/Responses with Browser Automation

Browser automation such as Playwright can monitor requests and responses and verify the UI after the API responds.

Example:

~~~javascript
const responsePromise = page.waitForResponse(response =>
  response.url().includes("/api/profile") &&
  response.request().method() === "GET"
);

await page.getByRole("button", { name: "Load profile" }).click();

const response = await responsePromise;
expect(response.status()).toBe(200);

await expect(page.getByTestId("profile-name"))
  .toHaveText("Test User");
~~~

This test correlates the HTTP response with UI output. If the response is 200 yet the UI assertion fails, inspect the payload, Console, and frontend rendering.

For API errors:

~~~javascript
await page.route("**/api/profile", route =>
  route.fulfill({
    status: 500,
    contentType: "application/json",
    body: JSON.stringify({ code: "INTERNAL_ERROR" })
  })
);

await page.getByRole("button", { name: "Load profile" }).click();

await expect(page.getByRole("alert"))
  .toContainText("Unable to load profile");
~~~

This is a test with a mocked response. It verifies UI error handling, not whether the real backend returns that exact error contract.

## 23. Testing Network Failures and Browser Scenarios

Browser automation can simulate several conditions:

- Aborted requests.
- API returning 4xx/5xx.
- Slow responses.
- Failed request routing.
- Offline mode or bandwidth throttling in suitable environments.
- Out-of-order responses.

Example of Playwright aborting a request:

~~~javascript
await page.route("**/api/orders", route => route.abort());

await page.getByRole("button", { name: "Load orders" }).click();

await expect(page.getByRole("alert"))
  .toContainText("Network error");
~~~

The alert text is illustrative; match actual product copy. This test simulates a request failure at the browser automation layer. It does not determine how production DNS, TLS, or firewalls behave.

For CORS, DNS, or TLS, test in a real browser/network environment configured accordingly; route interception does not fully replicate all behaviors of the browser network stack.

## 24. Integration and End-to-End Testing

Integration/E2E tests should verify a more realistic chain:

- The UI sends requests to the right endpoint.
- Authentication and permissions work.
- API responses match the schema.
- The backend persists or returns accurate data.
- The UI updates state and renders outcomes.
- Error responses are displayed properly.
- Retries or refreshes do not create duplicate side effects.
- Navigation and route state do not lose results.

Avoid using E2E for every data combination, as tests become slow and flaky. Select critical flows and high-risk boundaries; most display logic can be covered in component tests.

When an E2E test fails, save traces, screenshots, videos, console logs, and network artifacts per policy. Never log only a single line saying "page failed."

## 25. Checking the UI When the API Succeeds with Wrong Data

Some bugs cannot be detected via status codes:

- API returns an empty list due to wrong filtering.
- API returns a valid schema for the wrong tenant.
- Pagination cursors repeat or skip pages.
- Sort order is incorrect.
- Timezones shift displayed dates.
- Decimals are rounded inaccurately.
- New enum values lack UI mapping.
- Cache mutations fail to invalidate.
- Backend returns stale data due to replica lag.

Tests should verify both response data and rendered behavior. For paginated data, verify totals, cursors, ordering, and item boundaries. For currency/date-time values, use boundary cases and defined timezones.

Do not mark response data as "correct" solely because the schema validates; cross-check business rules and source data where authorized.

## 26. Severity Classification and Defect Ownership

Defect reports should distinguish:

- **Frontend defect:** Events, state, rendering, parsing, or error handling.
- **Browser/client configuration:** CORS, CSP, mixed content, cookie policies.
- **Network/infra defect:** DNS, TLS, proxy, CDN, routing, or connections.
- **Gateway defect:** Authentication, rate limiting, routing, or timeouts at the gateway.
- **Backend defect:** Validation, business logic, persistence, or exceptions.
- **Contract defect:** Frontend and API disagree on schema/semantics.
- **Data defect:** Corrupted source data or fixtures.
- **Cross-layer defect:** Multiple layers contribute to the symptom.

Do not assign ownership solely based on where the user sees the error. Record the primary suspected layer and supporting evidence, then update ownership once clearer traces or reproductions emerge.

## 27. UI/API Defect Report Template

~~~yaml
defect:
  title: Profile screen shows error after load
  environment: staging
  frontend_build: web-2026.12.11.3
  api_version: v2
  browser: Chromium 131
  os: Windows

  reproduction:
    - Sign in with test viewer role
    - Open profile page
    - Select Load profile

  observed:
    ui: Error alert is displayed
    request:
      method: GET
      path: /api/profile
      status: 200
      request_id: req-7a21
    response:
      schema_check: failed
      field: displayName
      expected: string
      actual: null

  expected:
    ui: Profile name is displayed or a defined empty state is shown

  evidence:
    - screenshot-reference
    - console-log-reference
    - sanitized-network-capture

  suspected_layer: frontend-contract-handling
  confidence: medium
~~~

This is an illustrative example. Do not include cookies, tokens, passwords, personal info, or sensitive payloads in bug reports. `confidence` separates initial hypotheses from confirmed causes.

## 28. UI, Network, and API Diagnosis Checklist

~~~markdown
# UI, network and API diagnosis checklist

## Reproduction
- [ ] Record URL, environment, build, and timestamp
- [ ] Record browser, OS, viewport, locale, and timezone
- [ ] Record account role/tenant using safe reference IDs
- [ ] Steps to reproduce are repeatable
- [ ] Expected and actual behaviors are described

## Browser and UI
- [ ] Console has been inspected
- [ ] Event handlers and component state have been checked
- [ ] Loading, empty, success, and error states have been reviewed
- [ ] Stack traces/source maps match the build
- [ ] Cache/service workers have been checked when relevant

## Network and API
- [ ] Request appears in the Network panel
- [ ] Method, URL, headers, and payload are correct
- [ ] HTTP responses are distinguished from network errors
- [ ] Status, response body, and schema are reconciled
- [ ] CORS/CSP/TLS/DNS/proxy are examined when relevant
- [ ] Request ID/correlation ID is saved
- [ ] Backend traces/logs are cross-checked if authorized

## Result and evidence
- [ ] UI render matches response and business rules
- [ ] Request races, retries, and stale responses are reviewed
- [ ] Screenshots, Console, and sanitized Network evidence are saved
- [ ] No secrets or sensitive data appear in artifacts
- [ ] Root cause and confidence are clearly recorded
~~~

Adapt the checklist to the product's SPA/SSR architecture, API gateway, authentication, and browser support.

## 29. Maintaining UI Testing Quality in CI/CD

Pipelines should stratify tests by layer:

- Lint, type checks, and builds to catch source errors early.
- Unit/component tests to verify state logic and rendering.
- API contract tests to detect schema or status mismatches.
- Integration tests to verify auth, gateway, and backend behavior.
- E2E smoke tests to verify critical flows from interaction to rendered output.
- Failure-path tests to verify 401, 403, 429, 5xx, timeouts, and network interruptions.
- Visual regression tests for controlled layout changes.

Each test should log build ID, browser version, environment, request ID, and test case ID. When E2E fails, save traces and network evidence. When backend tests fail, link logs via correlation ID. When errors occur on only one browser, record browser/OS versions and re-verify against the support matrix.

Do not use automatic retries to hide flaky tests. Record attempt history, separate environment failures from product bugs, and track failure rates by browser, route, and API endpoint.

## 30. Concluding Principles

An error appearing in the UI does not mean the root cause lies in the frontend. Trace the flow from user action, event handler, browser request, network, gateway, API, and response parsing to state updates and rendering. If no request is sent, inspect before the HTTP client. If a response exists, read status and body. If the response succeeds yet the UI fails, inspect schema, parsing, state, cache, and component rendering. If no HTTP response arrives, inspect browser policies and DNS/TLS/proxy/connection layers.

A conclusion may point to a UI error, network error, API error, or multiple contributing layers. Reports should link request IDs, builds, browsers, environments, timestamps, and masked evidence. When the root cause remains unconfirmed, state the hypothesis and missing data explicitly.

Maintain end-to-end traceability along **user action → frontend handler → browser request → network/gateway → API response → frontend parsing/state → UI render → evidence/trace**. This approach enables accurate defect classification, routing to the right team, and ensures tests verify both technical responses and the experience users actually receive.
