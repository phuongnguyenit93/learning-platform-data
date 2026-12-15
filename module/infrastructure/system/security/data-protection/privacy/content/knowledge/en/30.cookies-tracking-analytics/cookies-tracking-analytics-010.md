# Testing consent with browser tools

> **Chapter:** Cookies, tracking, and analytics  
> **Module:** `SECURITY_DATA_PROTECTION_PRIVACY` — protecting privacy across the entire personal data lifecycle, from processing purposes, collection minimization, transparent notice, and data subject rights to Privacy by Design, sharing, retention, data deletion, and privacy impact assessments.

## 1. Learning objectives

After this lesson, you can:

1. Identify accurately **which purposes consent must be tested for**: analytics, measurement, personalization, advertising, or essential functionality.
2. Use browser **Developer Tools** to inspect cookies, storage, requests, responses, script tags, iframes, and traces that may reflect tracking activity.
3. Test states of **undecided, rejected, selectively accepted, accepted, changed mind, and withdrawn** on a clean browser session.
4. Distinguish **seeing no cookies** from **having no tracking activity**, recognizing DevTools limitations and cases requiring server-side verification.
5. Design test matrices, reproducible evidence, and automated tests to catch regressions.
6. Connect consent testing to **Privacy by Design**, collected data governance, third-party sharing, retention, deletion, and data subject rights.

## 2. Consent is tested as technical behavior, not just a banner

On a website, a cookie notice may ask users whether they consent to certain **processing purposes**. A well-designed screen still fails to protect privacy if analytics SDKs, ad pixels, or tracking code already run before the user chooses.

In this lesson, **consent** refers to a privacy decision or choice regarding activities classified by the system; exact legal requirements for consent, refusal, withdrawal, and exemptions depend on **country, purpose, technology, and applicable regulations**. Do not assume every cookie requires consent, nor assume all tracking is permitted simply by mentioning it in a privacy policy.

Testing must answer observable questions:

- When the user has **not yet made a choice**, are any optional activities initialized, written to storage, or sending requests?
- When the user **rejects**, does the application avoid rejected-group activities while preserving essential functionality?
- When the user **accepts analytics only while rejecting marketing**, is each category genuinely enforced independently?
- When the user **withdraws**, does the system block subsequent processing and execute the appropriate procedure for previously collected data?
- Are choices recorded and applied consistently across pages, tabs, iframes, reloads, and expiration boundaries?
- Is evidence verified across **browser, network, and processing points** rather than merely looking at buttons or banner copy?

**Foundational note:** The label "cookie consent" is sometimes too narrow. Tracking can also use `localStorage`, IndexedDB, beacons, pixels, SDKs, fingerprinting, or server-side measurement. Always test **processing purposes and data flows**, not only the presence of cookies.

## 3. Classify technologies and purposes before starting

Before opening browser tools, product, security, and privacy teams should compile an inventory matching the live implementation:

| Activity type | Examples | Testing questions |
|---|---|---|
| **Essential for requested functionality** | Login session cookie, CSRF defense, essential cart persistence | Is it genuinely necessary for the function or misclassified? Does it collect for extra purposes? |
| **Analytics / measurement** | Page view events, conversion analysis, product performance metrics | When not yet permitted, does the SDK emit events or identify users? |
| **Marketing / advertising** | Ad measurement pixels, audience building, remarketing | Do ad requests or identifiers appear before appropriate consent? |
| **Optional personalization** | Behavioral recommendations, remembering preferences beyond essential features | Does storing and using profiles match user choices? |
| **Third-party content** | Embedded videos, maps, social widgets | Does it auto-load third-party resources and send IDs before user activation? |
| **Security / anti-fraud** | Login risk scoring, abuse detection | Evaluate purpose, necessity, legal basis, and data scope instead of arbitrarily labeling "essential." |

This list is an example for **building an inventory**, not a legal conclusion per tool. One vendor may serve multiple purposes and require distinct configurations per feature.

For each item, record at least: **SDK or script name**, data types, purpose, activation conditions, receiving partners, expected hosts/endpoints, storage location, retention period, and responsible owner. Without knowing what the website integrates, merely opening the Cookies tab and looking for one familiar cookie name will not suffice.

## 4. Preparing a reproducible test environment

Testing on a daily-driver browser easily skews results: leftover cookies and `localStorage`, caches, active sessions, ad blockers, login state, or browser anti-tracking defenses can alter outcomes.

### 4.1. Setting up a clean session

1. Choose a **test environment and mock accounts**, avoiding real personal data whenever unnecessary.
2. Open a **dedicated test browser profile** or a fresh browser context. Incognito/private mode reduces leftover data, yet does not replace checking clean state and browser settings.
3. Disable or document extensions capable of blocking requests; record the browser's default anti-tracking mode.
4. Open Developer Tools before navigating to the page under test.
5. In **Network**, enable request recording; consider `Preserve log` to retain traces across navigations and `Disable cache` while DevTools is open to observe requests. Note that disabling cache changes real-world usage conditions.
6. Go to **Application → Storage** in Chromium or the equivalent Storage panel in other browsers to inspect cookies and data stores.
7. Load the page fresh from a truly clean session; log start time, URL, login state, and consent state.

Panel names and button locations vary by browser, version, device, or localized UI. Match the underlying functionality rather than relying rigidly on one menu label.

### 4.2. Do not clear cookies alone

Inspect or clean the following locations within appropriate test scope:

- **Cookies:** cookies for the current origin and cookies tied to third-party domains/iframes where browser allows.
- **Local Storage, Session Storage, IndexedDB:** where CMPs and SDKs can store states, IDs, or event queues.
- **Cache Storage and Service Workers:** can retain resources, requests, and background execution logic.
- **App state store / server-side profile:** choices may be stored on the backend by account; clearing the browser may not reset the system to "undecided."
- **Analytics records on server or at vendor:** must be verified separately, as browser actions alone cannot delete them.

**Do not use "Clear site data" as proof that vendor-side data was deleted.** That action only resets data managed within the browser, subject to its own limits.

## 5. Tools to use in DevTools

| Tool | What can be observed | Limitations to remember |
|---|---|---|
| **Network** | Requests, URLs, methods, status, initiator, timing, request/response headers, and sometimes payloads. | Does not prove zero server-side processing or that requests were not blocked outside observation. |
| **Application / Storage** | Cookies, Local/Session Storage, IndexedDB, service workers, caches. | Seeing no cookies does not mean zero tracking; third-party storage may be partitioned/restricted. |
| **Sources / Debugger** | Loaded scripts, call stacks, SDK initialization points, breakpoints, executable code. | A loaded script has not necessarily performed tracking yet; check actual behavior. |
| **Console** | Error logs, warnings, test state when controlledly surfaced by the app. | Do not treat all console messages as authoritative; avoid printing tokens or PII while debugging. |
| **Elements / DOM** | Banners, buttons, attributes, injected scripts, or iframes. | A correctly rendered banner does not prove consent is enforced properly. |
| **Performance / Timing** | Timing of network or JS activity relative to consent actions. | Timing figures can be affected by caching, batching, or background loading. |

**Practical tip:** In Network, watch `Fetch/XHR`, `Doc`, `JS`, `Img`, `Other`, and requests generated by `sendBeacon`. Do not filter only by "XHR": an `<img>` pixel can still pass data via URL; an SDK can use `fetch` or beacon; an iframe can spawn multiple separate requests.

## 6. Scenario 1: before the user makes a choice

This is often the most critical test when a system requires consent before an optional activity.

**Preconditions:** Clean session, no active choice; possess the list of analytics/marketing tools that must stay blocked until permitted.

**Steps:**

1. Open Network and Storage, recording requests from the very first navigation.
2. Load the page for the first time, **without clicking** any button on the banner.
3. Wait for the app to reach initialization completion per predefined criteria (e.g., UI settled, SDKs had a chance to boot); do not rely solely on `DOMContentLoaded` if scripts lazy-load.
4. Perform light interactions not requiring optional tracking: scroll, open menus, navigate internally if appropriate.
5. In Network, filter by vendor hosts and review **every observed request**, including resource fetches, beacons, and redirects.
6. Inspect Cookies, Local Storage, IndexedDB, and any related tracking ID stores.
7. Record conclusions per purpose: analytics, marketing, personalization, third-party content.

**Expected result:** Activities that must wait for choice do not collect/send/store data contrary to current state. Essential resources may still load if applicable conditions are met; do not equate every third-party request with a violation.

Example test log:

~~~text
Case: C-01, Fresh visit, no choice
Consent state: undecided
Network capture start: before page navigation
Analytics event request: none observed during test window
Ad pixel request: none observed during test window
Optional tracking storage: none observed
Essential session cookie: present, documented as necessary
Result: PASS within observed scope
~~~

**Distinction to keep in mind:** "No requests observed" is **a finding within test conditions and window**, not an absolute certification of zero tracking. If an SDK batches every 30 seconds or fires only on another page, expand the test scope.

## 7. Scenario 2: rejecting optional purposes

Testing the **"Reject"** button must confirm **post-choice behavior**, not stop at seeing the banner disappear.

1. Open a clean session so the banner appears.
2. Click "Reject" or the equivalent UI option.
3. Verify consent state is stored per design; avoid exposing token/state details in test logs.
4. Navigate across relevant pages and perform actions that would trigger analytics—such as viewing products or starting checkout—with dummy data.
5. Watch for requests to vendors of rejected purposes; check for optional identifier writes in storage.
6. Reload the page and open a new tab in the same test session; verify rejection persists per policy.
7. If the user logs in, test effects across login transitions or multiple devices per the consent-sync specification.

**Expectation:** Users can still use essential functionality; rejection is never inadvertently interpreted as acceptance. If requests still go to a vendor endpoint, investigate **content and processing purpose**: it may be loading an essential asset, transmitting consent/rejection state per config, or actual tracking. A domain appearing alone is insufficient for a conclusion.

### 7.1. A common implementation bug

~~~js
// Wrong: always initializes analytics even before consent is granted.
loadAnalyticsSdk();
const consent = readConsent();
if (consent.analytics) {
  trackPageView();
}
~~~

The SDK may already write IDs or fire requests during initialization, before `consent.analytics` is checked.

An approach that is usually easier to control:

~~~js
const consent = readConsent(); // "undecided", "granted", "denied"...

if (consent.analytics === "granted") {
  initializeOptionalAnalytics();
  trackAllowedPageView();
}
~~~

This is a **conceptual pattern**, not covering every Consent Mode or SDK offering restricted default modes. If relying on a vendor's restricted mode, evaluate live **payloads, endpoints, storage, legal conditions, and active features**, rather than assuming a setting name guarantees compliance.

## 8. Scenario 3: accepting per purpose

A website may let users accept analytics while rejecting advertising. Categorization becomes meaningless if the backend or tag manager activates all SDKs upon seeing any "allowed" status.

| Test choice | Analytics | Marketing | Test expectation |
|---|---|---|---|
| Undecided | Not yet permitted | Not yet permitted | Optional activities restricted per defined policy. |
| Reject all | Rejected | Rejected | Do not initialize or run tracking for either rejected purpose. |
| Analytics only | Consented | Rejected | May send allowed analytics events; send no rejected marketing activity. |
| Marketing only | Rejected | Consented | Depending on design, run only the permitted purpose. |
| Accept all | Consented | Consented | May run disclosed activities within permitted data and duration bounds. |

**Steps:** For each combination, start from a defined baseline state; capture requests from the start, pick the exact option, and repeat the same set of interactions. Cross-check results against the purpose–SDK–endpoint map rather than relying on a single cookie.

Pay close attention to **tag managers** and vendors sharing SDKs: a single SDK or tag may serve multiple purposes, so data fields and transmission must be configured per actual choice.

### 8.1. Inspect payloads, not just hosts

A request to a host might contain:

~~~text
POST /collect
Content-Type: application/json
{
  "event": "page_view",
  "page": "/products",
  "client_id": "demo-client-123",
  "consent_analytics": true
}
~~~

This is a fictional structural example, not representing a specific vendor. When analyzing, check `client_id`, `user_id`, URL, referrer, IP (usually received by the server), timestamp, device info, and optional fields. Never share raw HAR files or full payload captures containing real data outside the test environment.

## 9. Scenario 4: withdrawing consent and changing choices

Users may consent and then change their mind. Testing must cover **from the moment of withdrawal onward** and how previously collected data is handled.

### 9.1. Practical workflow

1. Start a clean session; consent to analytics and confirm permitted activity runs.
2. Open **Privacy Settings / Cookie Settings** accessible to the user as designed.
3. Disable analytics or click "Withdraw consent"; verify the decision is recorded.
4. Perform actions that previously triggered events: view pages, search, add to cart.
5. Verify no further analytics activity occurs within the withdrawn scope after the choice takes effect.
6. Check related cookies and storage: are they deleted, disabled, or handled per the corresponding mechanism?
7. Reload the page, open a new tab, and test navigation flows; verify the choice continues to be respected.
8. Cross-check backend and vendors: is there a workflow handling data collected before withdrawal per applicable obligations?

**Distinguish two issues:** Blocking future tracking **does not mean** previously collected data was deleted. Deletion, retention, processing restriction, or exemptions depend on applicable rights and obligations; a separate workflow is needed beyond calling `document.cookie`.

### 9.2. Common bugs on withdrawal

- Toggling the UI only while the SDK keeps running in memory.
- Disabling the tag manager after tags already dispatched; SDK retains an event queue.
- Deleting one cookie while IDs remain in Local Storage, IndexedDB, or vendor storage.
- On page reload, default state resets from "rejected" to "consented."
- Inconsistent consent flows between web and mobile app.
- After withdrawal, cached events from earlier get flushed once connectivity returns.

To test the last bug, test offline/online transitions, background tabs, and re-navigation if the product uses queues or retries.

## 10. Reading Network: what does a request mean?

A systematic investigation examines **timing, recipient, initiator, purpose, and transmitted content**.

### 10.1. Workflow for a suspicious request

1. In Network, select the request and note its **timestamp** relative to consent actions.
2. Inspect **Request URL, method, status, initiator, redirect chain**. Redirect chains can hop across multiple domains.
3. Inspect **Request Headers** (especially `Cookie`, `Referer`, app-added headers), **Query String Parameters**, and **Request Payload**.
4. Inspect **Response Headers** (`Set-Cookie`, cache policies, redirects), where exposed by the browser.
5. Check the **Initiator** tab or call stack if available, tracing back to the originating script/tag.
6. Cross-reference the request against the pre-compiled vendor and purpose inventory.
7. Verify whether the request fired before the banner, before a click, after a click, after withdrawal, or from a delayed timer.
8. If evidence is inconclusive, inspect tag manager configs or authorized server-side logs to confirm actual behavior.

A `200 OK` request does not prove "valid consent"; a request marked `blocked` by the browser also does not prove the app enforced user choice properly. Always check **why** a request did or did not occur.

### 10.2. Easily misinterpreted observations

| Observation | Cannot immediately conclude | Further checks needed |
|---|---|---|
| No analytics cookie appears | Zero tracking. | Fetch/beacon, IDs in other storage, server-side forwarding. |
| Vendor JavaScript loaded | Personal data was definitely sent. | Whether SDK initialized or merely loaded code; other requests, cookies, payloads. |
| Request sent to vendor host | System definitely violated consent. | Purpose, payload, state, legal basis, and vendor configuration. |
| `HttpOnly` cookie present | Cookie is always essential or consent-safe. | Actual effect, purpose, write timing, recipients. |
| No requests visible in DevTools | Zero backend processing. | Proxies, server-side tags, collectors, and vendor ingestion records. |
| No banner visible in current session | Site lacks a consent mechanism. | Saved consent, jurisdiction, A/B test, device, and browser settings. |

## 11. Inspecting Cookies and browser data stores

### 11.1. Cookies

In **Application/Storage → Cookies**, check:

- **Name and Value:** Record only dummy or redacted values in test evidence.
- **Domain and Path:** What scope is the cookie sent to; does it span multiple subdomains?
- **Expires / Max-Age:** Session cookie or long-lived; does duration match disclosed purpose?
- **SameSite:** How the browser restricts cookies in certain cross-site contexts.
- **Secure:** Cookie sent only over HTTPS connections when this attribute applies.
- **HttpOnly:** Prevents page JavaScript from reading via `document.cookie`; can still be sent via matching HTTP requests.
- **Partitioned or storage partitioning:** May change how third-party cookies behave; depends on browser and support.
- **Creation and update timestamps:** Relative to accept/reject/withdraw actions.

Attributes like `Secure`, `HttpOnly`, and `SameSite` support security and browser controls; **they do not replace consent and purpose decisions**.

### 11.2. Local Storage, Session Storage, and IndexedDB

Some CMPs and SDKs store preferences, IDs, or queued data here. Look for keys documented in integration guides, as well as new entries appearing after each action. Do not assume a key named "consent" proves policy enforcement: the value might be stale, misparsed, or ignored by some SDKs.

### 11.3. Service Workers and caches

Service Workers can intercept requests and store data outside simple page flows. When observations mismatch Network, check whether a worker controls the page, plus caches and background sync queues if any. Caution: **bypassing or disabling service workers** helps isolate causes, yet alters real behavior; run one test pass preserving normal user configuration.

## 12. Testing embedded content and third-party elements

Videos, maps, social widgets, and chat widgets can generate requests as soon as an iframe loads, even before the user interacts. If data properties or behavior require prior choice, the design can use a **placeholder** and create the iframe only once conditions are met.

Illustrative conceptual structure:

~~~text
Before choice:
[Video not yet loaded] [View privacy details] [Allow loading video]

After user appropriately accepts:
[Video iframe created and loaded]
~~~

**What to check:** `iframe.src`, requests on render, third-party domain cookies, redirects, vendor "privacy-enhanced" embed modes, scripts auto-creating iframes, and behavior when the user withdraws.

If an iframe is essential for a service actively requested by the user, design decisions may differ. Analyze **purpose and processing conditions** rather than mechanically applying "zero third-party requests."

## 13. Limitations of browser-only testing

An application can send events to **its own server**, which then forwards data to analytics or ad platforms. In that case, the user's Network panel shows only a first-party request such as:

~~~text
POST https://app.example.test/events
{
  "event": "page_view",
  "session": "demo-session"
}
~~~

This is a hypothetical example. A first-party host **does not prove** data is not forwarded onward. To verify fully:

1. Identify event-ingestion endpoints and server-side processing code.
2. Check how consent conditions are passed, validated, and enforced on the server before forwarding.
3. Inspect authorized logs or test collectors using dummy events and no real user data.
4. Verify which vendors receive events before/after choices, what data is sent, retry/queue logic, and when sending stops after revocation.
5. Check batch jobs, async jobs, or message queues, not only direct browser requests.

**DevTools provides strong evidence of client-side behavior, yet is insufficient to conclude on all server-side tracking.** Coordinate with backend owners, tag manager owners, and vendor admins when server-side measurement is used.

## 14. Automating with Playwright

Automation helps with **regression testing**: when editing banners, swapping SDKs, adding marketing tags, or changing tag managers, it catches events firing contrary to consent state.

### 14.1. Principles for a reliable test

- Create a **fresh browser context** for each scenario; server-side account state in the test environment must also reset when needed.
- Attach listeners **before navigating** so requests from the very first millisecond are captured.
- Check **host, request type, and payload** against an approved list; do not just search for the string `analytics` in URLs.
- Synchronize on a signal that **the app and SDKs have finished initializing**; checking immediately after a click risks missing delayed requests.
- Continue testing across navigations, interactions, and reloads; combine with cookie/storage and server-side checks.
- Never treat a single front-end test as system-wide privacy certification.

### 14.2. Example: rejecting analytics/marketing sends no requests

The snippet below is a **Playwright TypeScript template**, using fictional domains and selectors. To run it, the test system must expose matching buttons and `data-testid` attributes. Replace the host list with your actual vendor inventory; product policy determines which requests must actually be blocked.

~~~ts
import { test, expect } from "@playwright/test";

const optionalHosts = new Set([
  "analytics.vendor.example",
  "ads.vendor.example",
]);

test("does not send optional tracking before consent and after rejection", async ({
  browser,
}) => {
  const context = await browser.newContext({
    storageState: { cookies: [], origins: [] },
  });

  const observedOptionalRequests: string[] = [];

  // Attach listener before page.goto so the first request is never missed.
  context.on("request", (request) => {
    const url = new URL(request.url());
    if (optionalHosts.has(url.hostname)) {
      observedOptionalRequests.push(request.url());
    }
  });

  const page = await context.newPage();
  await page.goto("http://localhost:3000");

  // Marker provided by test app: all initialization branches
  // under test have completed, including main lazy-loads.
  await expect(page.getByTestId("telemetry-boot-complete")).toBeVisible();
  await expect(page.getByRole("dialog", { name: /cookie|privacy/i }))
    .toBeVisible();

  expect(observedOptionalRequests).toEqual([]);

  await page.getByRole("button", { name: /reject optional/i }).click();
  await expect(page.getByTestId("consent-saved")).toBeVisible();

  // Trigger an action likely to emit events; wait for test tasks
  // to settle via app signals rather than arbitrary fixed sleeps.
  await page.getByRole("link", { name: /products/i }).click();
  await expect(page.getByTestId("telemetry-boot-complete")).toBeVisible();
  expect(observedOptionalRequests).toEqual([]);

  await context.close();
});
~~~

**Template limitations:** This is an illustrative skeleton, not yet covering `localStorage`/IndexedDB writes, same-domain first-party requests, delayed beacons, request contents, vendor redirects, backend-emitted events, or all service worker behavior. `telemetry-boot-complete` must be a reliable marker provided by the app in test environments; a marker appearing too early causes false passes. Do not use these example hosts as production data.

### 14.3. Expanding the automation matrix

A practical test suite should cover:

| Test ID | State | Action | What to assert |
|---|---|---|---|
| C-01 | Fresh / undecided | Open page and basic interactions | No optional tracking violating policy. |
| C-02 | Reject all | Navigate, reload | No events for rejected purposes; essential features work. |
| C-03 | Analytics only | Trigger page events | Analytics allowed; marketing disallowed. |
| C-04 | Marketing only | Trigger page events | Operates strictly per accepted purpose. |
| C-05 | Accept all | Trigger valid actions | Events match design; no out-of-purpose fields sent. |
| C-06 | Accepted then withdrawn | Trigger new events, reload | Revoked activities stop transmitting. |
| C-07 | Saved state | Open new tab / log in / switch pages | Choice applied per specification. |
| C-08 | Corrupted/expired consent cookie or storage | Load page | Never defaults to consent due to parse error. |
| C-09 | Network error / offline / retry | Reconnect after rejection | Does not "flush queue" of no-longer-permitted events. |
| C-10 | Embedded content / iframe | Before permission and after permission | Loads, transmits, and stores data only per applicable conditions. |

### 14.4. Combining manual and automated testing

Automated tests excel at catching **unexpected changes**; manual testing in DevTools helps uncover root causes, requests outside the inventory, and browser-setting effects. Run on at least one Chromium configuration and, when product requirements call for it, on major user browsers/devices. Remember to test **both with browser blocking enabled and disabled** to distinguish app-enforced privacy from default browser behavior.

## 15. Edge cases and testing pitfalls

### 15.1. Geo-dependent banners

Some systems display differently by region or legal basis. Record the simulated region, test IP, server configuration, language, and banner version. Do not infer from a banner not appearing on one IP that the system collects zero data.

### 15.2. Global Privacy Control (GPC) and other browser signals

Some browsers or extensions send privacy preference signals like **Global Privacy Control**. How a system must respond depends on applicable law and product configuration. If the system claims support, verify request headers/signals against docs, UI choice state, and client/server enforcement. Do not assume GPC universally replaces all forms of consent.

### 15.3. Consent expiration and versioning

When processing purposes, vendor lists, or policies change, state updates or new choices may be needed under applicable rules. Test expired consent records, changed schemas, and unparseable values. **Format errors** must never cause the system to relax optional processing permissions.

### 15.4. Asynchronous CMP and tag manager loading order

If an SDK runs before the CMP returns state, unintended requests can fire in the first few milliseconds. Start capturing before `goto`, and test fast/slow networks, warm/cold caches, and varying script load latencies to uncover race conditions.

### 15.5. Browsers actively blocking third-party cookies

If Chrome/Firefox/Safari or an extension already blocks a cookie class, a cookie not being written **does not prove** the system blocked the SDK without consent. Requests might still send metadata, or the browser protected the user instead of the app. Document tracking protection settings, cookie partitioning, and active restrictions in the test environment.

### 15.6. Events sent from backend or server-side tag manager

In that case, `Application → Cookies` alone is inconclusive. Test consent-state propagation, backend forwarding conditions, and data received at the destination in a controlled environment.

## 16. Recording evidence without creating new privacy risks

Consent testing often produces HAR files, screenshots, videos, or DevTools traces. **Test evidence itself** can contain session cookies, emails, device IDs, token-bearing URLs, and tracking payloads.

Minimal record template:

~~~text
Test ID: C-03
Build: staging-2026.11.x (illustrative)
Browser/version: specify exact
Mode: clean test profile, extensions: none
Region/config: selected test configuration
Account: dummy account, do not log tokens
Initial consent: undecided
Action: consent analytics=true, marketing=false
Observed analytics endpoint: [approved host]
Observed marketing endpoint: none within covered window
Storage: only confirmed permitted keys
Backend forwarding: verified / not verified / not applicable
Result: PASS / FAIL / NEEDS INVESTIGATION
Evidence: sanitized HAR, redacted/minimal screenshots
Owner / timestamp / ticket: ...
~~~

**Protecting evidence:** Avoid uploading raw HARs or PII-containing videos to broad shared spaces. Store only enough detail to reproduce, enforce access controls, retention periods, and appropriate deletion workflows. When testing third parties, use dummy accounts/text/addresses and sandbox endpoints if available; never send real customer data just to "see if the pixel fires."

## 17. Investigation workflow when a suspicious request is found

For example, in the "Reject marketing" state, Network still captures a request after page load.

1. **Confirm timing:** Did the request happen before choice, after rejection, or from an older cache/record?
2. **Identify recipient:** Inspect host, redirect chain, and vendor relationship.
3. **Analyze content:** Does it carry IDs, page URL, events, account data, referrer, device info, or cookies?
4. **Trace origin:** Which script/tag was the initiator, which purpose triggered it, and did it run before or after the CMP returned state?
5. **Check configuration modes:** What restricted modes does the vendor have? Is there evidence from config docs and live payloads rather than trusting a mode name?
6. **Check backend:** Is forwarding or a queue continuing to send events? Cross-check using dummy test data.
7. **Fix at the root:** Adjust tag init conditions, consent propagation, triggers, or queue clearing/cancellation; update inventory and regression tests.
8. **Assess impact:** If unauthorized collection occurred, notify privacy/security leads per organizational procedure to scope and remediate.

**Do not "fix" by merely hiding the request from the test view.** Bugs must be fixed at the emission flow or data forwarding point.

## 18. Practical case study: testing an e-commerce site

A hypothetical online store has a CMP with three categories:

- **Essential:** login, shopping cart, and transaction sessions.
- **Analytics:** measuring views and interactions with product listings.
- **Marketing:** measuring ads and remarketing behavior.

**Requirement:** A user visits a product page for the first time without choosing consent; then accepts analytics only. Finally, the user changes their mind and rejects all optional categories.

### Step 1: Before choosing

Inspect catalog requests, UI assets, and essential session cookies. Marketing/analytics tags that must wait for consent must not collect/send/store contrary to policy. Save the Network capture starting from the initial navigation.

### Step 2: Enable analytics only

Enable analytics in settings. Open a product and switch to another product. Match requests against the inventory: permitted analytics events appear, while advertising/remarketing does not auto-enable. Verify whether `client_id`, `user_id`, URLs, and transmitted fields are necessary.

### Step 3: Withdraw

Disable analytics. Continue browsing products; confirm revoked activity stops firing, including delayed requests after offline/online or reload. Verify stored data and backend/vendor workflows per design.

### Step 4: Report

Record PASS/FAIL per purpose and state. For failures, attach sanitized sample requests, timestamps, initiators, consent state, build version, impact severity, and reproduction steps. Add automated tests so bugs do not recur when adding new campaigns.

## 19. Pre-release testing checklist

- [ ] Inventory exists covering cookies, SDKs, pixels, iframes, storage, endpoints, and each activity's purpose.
- [ ] Expected consent states defined per region and product context under test.
- [ ] Capture begins before page load on a clean browser session.
- [ ] Tested **undecided** and **rejected** states, including interactions/reloads.
- [ ] Tested per-purpose consent, not only the "Accept all" button.
- [ ] Tested **changing and withdrawing** choices, including delayed events and retries where applicable.
- [ ] Checked Network `Fetch/XHR`, image/pixel, beacon, script, iframe, and redirects.
- [ ] Checked Cookies, Local/Session Storage, IndexedDB, and service workers where relevant.
- [ ] Inspected **payload/initiator**, without concluding solely from cookie names or hosts.
- [ ] Checked differences caused by extensions, tracking-blocking settings, and caches.
- [ ] Verified server-side forwarding flows with test data where present.
- [ ] Tested expiration modes, corrupted consent cookies, account switches, and cross-tab/cross-browser behavior per product scope.
- [ ] Verified essential functionality still runs when users reject optional purposes.
- [ ] Documented evidence and reports minimizing sensitive data, enforcing authorization and retention limits.
- [ ] Converted bugs into regression tests and updated inventory when adding new vendors/SDKs.

## 20. Takeaways

**Consent testing is not checking whether a banner appears or whether cookies disappear.** Compare user choices against what the browser and system actually **store, read, send, and continue processing**. DevTools reveals Network and Storage state at each moment; Playwright guards regressions across states; backend/vendor verification covers what the browser cannot see.

The overarching principle is Privacy by Design: specify purpose first, collect only necessary data, gate by appropriate choice, be transparent with users, respect changes and withdrawals, protect shared data, and maintain retention/deletion processes per applicable obligations.

### References and further practice

- **Chrome DevTools — Network panel:** inspecting requests, initiators, responses, payloads, timing, and exporting HARs. https://developer.chrome.com/docs/devtools/network/
- **Chrome DevTools — Application panel:** viewing and managing cookies, storage, caches, and service workers. https://developer.chrome.com/docs/devtools/application/
- **MDN — HTTP cookies:** cookie concepts and `SameSite`, `Secure`, `HttpOnly` attributes. https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies
- **MDN — Web Storage API:** how `localStorage` and `sessionStorage` work. https://developer.mozilla.org/en-US/docs/Web/API/Web_Storage_API
- **Playwright — Network:** observing requests and responses in tests. https://playwright.dev/docs/network
- **Playwright — Browser contexts:** creating isolated browser environments per scenario. https://playwright.dev/docs/browser-contexts
- **Global Privacy Control — project site:** information on the privacy preference signal. https://globalprivacycontrol.org/

These resources provide technical guidance or describe related mechanisms. Compliance conclusions must rest on processing purposes, deployment policies, current laws of the applicable jurisdiction, and actual assessment results.
