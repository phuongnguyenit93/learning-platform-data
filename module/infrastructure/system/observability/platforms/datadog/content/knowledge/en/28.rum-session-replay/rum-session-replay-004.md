# Monitoring Core Web Vitals and Navigation Performance

A page can fetch HTML quickly yet render its main content late. A visible screen can still respond sluggishly when users click buttons, or shift layout unexpectedly and cause misclicks. Frontend performance monitoring must separate content loading, interaction responsiveness, visual stability, and when the screen is actually ready for use.

This lesson belongs to the **RUM and Session Replay** chapter, using Datadog Browser RUM to interpret Core Web Vitals and navigation performance on websites, covering both initial page loads and SPA route transitions. View names, versions, and numbers here are constructed examples. Code snippets are intended strictly for lab apps with synthetic data and compatible SDKs; no real production website changes are performed here.

## 1. Three Core Web Vitals Measure Three Dimensions

The current Core Web Vitals set consists of LCP, INP, and CLS. Targets are typically evaluated at the 75th percentile (p75) of page loads, segmented across mobile and desktop rather than looking solely at overall averages. [web.dev: Web Vitals](https://web.dev/articles/vitals).

| Metric | Dimension | Good | Needs improvement | Poor |
| --- | --- | --- | --- | --- |
| LCP | Main content visibility | ≤2.5 seconds | >2.5 to 4 seconds | >4 seconds |
| INP | Interaction responsiveness | ≤200ms | >200 to 500ms | >500ms |
| CLS | Layout stability | ≤0.1 | >0.1 to 0.25 | >0.25 |

These thresholds are widely used experience guidelines, not substitutes for product-specific business goals. Assessing Core Web Vitals compliance requires checking all relevant metrics alongside their definitions and eligible data; a good score on one metric does not offset a poor score on another. [web.dev: Core Web Vitals Thresholds](https://web.dev/articles/defining-core-web-vitals-thresholds).

A page scoring well on all three vitals can still suffer checkout failures or display incorrect data. Keep completion rates, errors, and critical user journeys in the same observability scope.

## 2. LCP Does Not Mean All Content Has Finished Loading

Largest Contentful Paint measures when the largest eligible content element within the viewport renders according to browser rules. It aims to capture when primary content appears, unlike when the final asset finishes downloading or when the backend sends the first byte. [web.dev: Largest Contentful Paint](https://web.dev/articles/lcp).

Consider a product page with a large hero image. HTML and headings appear early, but the image is discovered or fetched late, keeping LCP high. If the largest element is a text block, the investigation path differs from a page where the element is an image.

When LCP degrades, confirm the recorded target element and page view group. Do not start by "compressing every image" before knowing which element is involved. A banner or overlay can become the measured largest content element, prompting a UI structure review as well.

LCP is a visual milestone; it does not prove the screen has all data needed for interaction. A large skeleton loader or a page missing its primary action button still requires separate readiness metrics and correctness checks.

## 3. INP Is Not the Time to Complete Every Post-Click Task

Interaction to Next Paint evaluates responsiveness for eligible interactions under Event Timing, reflecting how much the browser delays the next visual update. It observes interactions over the relevant lifecycle and selects a representative value algorithmically, rather than simply averaging all clicks. [web.dev: Interaction to Next Paint](https://web.dev/articles/inp).

Suppose a user clicks "Search"; the UI responds immediately with a loading state while the network response arrives two seconds later. INP can be good while time-to-results remains long. Conversely, an API may respond quickly while a blocked main thread leaves the button appearing frozen.

Separate three questions: did the browser paint feedback promptly, how long did the asynchronous task take to complete, and did the business operation succeed? Each requires its own evidence rather than overloading INP.

A view without eligible interactions may have no INP value. Missing values must never be replaced with 0ms to make a cohort appear faster.

## 4. CLS Is a Score, Not a Duration

Cumulative Layout Shift reflects unexpected layout shifts aggregated via the metric's session window model, rather than a raw sum of every DOM mutation from start to finish. It has no unit of seconds or milliseconds. [web.dev: Cumulative Layout Shift](https://web.dev/articles/cls).

An image lacking reserved dimensions, a font swap resizing text, or a widget injected above existing content can push down what the user is reading. Users can misclick even when assets load quickly.

When CLS is high, inspect the shifted element and the changes immediately preceding it. The shifted element is not always the culprit; a new block inserted above can push everything below downward.

Do not treat every motion as a CLS bug. Animations and user-initiated changes must be evaluated under the metric definition and UI design. The goal is a stable user experience, not merely suppressing telemetry events.

## 5. Aligning Web Vitals Along the Navigation Timeline

```mermaid
flowchart LR
    A[Navigation starts] --> B[Receive HTML and load resources]
    B --> C[Eligible content paints]
    C --> D[Screen usable per contract]
    D --> E[User interacts]
    E --> F[Visual feedback and subsequent work]
```

LCP aligns near loading and painting; INP ties to interaction; CLS can arise whenever layout shifts during the observed period. Phases are not strictly sequential: users may interact before all resources arrive.

Keep technical milestones such as TTFB, DOMContentLoaded, and the load event for diagnostic breakdowns. They explain the loading pipeline without proving users saw or could interact with critical content.

Never add LCP, INP, and CLS together into a single "total experience time." They have distinct boundaries, units, and goals.

## 6. Initial Page Loads Differ from SPA Route Changes

An initial load performs a full document navigation; an SPA route transition can update the URL and DOM without loading a new document. Document Navigation Timing does not serve as a dedicated timer for subsequent routes. [MDN: PerformanceNavigationTiming](https://developer.mozilla.org/en-US/docs/Web/API/PerformanceNavigationTiming).

In Datadog, distinguish views with `loading_type:initial_load` and `loading_type:route_change`. Under current documentation, LCP/FCP are reported on initial views, whereas INP and CLS can be reported on views including route changes when supported conditions hold. `loading_time` applies to both types based on page activity. [Datadog: Monitoring Page Performance](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/monitoring_page_performance/).

Do not copy the document's initial LCP onto route changes and call it the new route's experience. If an SPA screen needs a content-ready milestone, use `loading_time` or a custom timing with a clear definition.

Track measurement mechanics per SDK and browser version. Never assume SPA metrics from another tool share identical semantics with Datadog view metrics.

## 7. Select the Right Event Type and Units in RUM

Commonly used view event fields include:

| Field | Quantity | Raw unit to verify |
| --- | --- | --- |
| `view.largest_contentful_paint` | LCP | ns |
| `view.interaction_to_next_paint` | INP | ns |
| `view.cumulative_layout_shift` | CLS | unitless score |
| `view.loading_time` | View loading time | ns |
| `view.first_byte` | First byte milestone per source definition | ns |

RUM event types have distinct attributes, and events like resources, errors, and long tasks link back to a view. Do not query resource events expecting them to hold view-level vitals. [Datadog: RUM Browser Data Collected](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/data_collected/).

The UI may convert units for readability. When creating measures or queries, inspect field metadata rather than applying thresholds based on displayed chart units. One millisecond equals 1,000,000 ns, and one second equals 1,000,000,000 ns; CLS uses no time conversion.

Do not substitute zero for uncollected values. Keep eligible view counts beside metrics so readers know how much data backs the figure.

## 8. Build Meaningful Cohorts Before Computing p75

Lock down application, environment, service, view name/route, loading type, and time window. Then split along meaningful dimensions: device, browser, version, location, or network conditions if captured with enough samples.

Example of two cohorts:

```text
checkout / initial_load / mobile / version B
checkout / route_change / mobile / version B
```

They answer different questions and should not be blended under a single LCP threshold. Desktop and mobile also differ in hardware and resources; an app-wide average can obscure a degraded cohort.

Do not split across too many dimensions simultaneously until each bucket contains only a handful of views. Start broad, locate the contributing cohort, and drill down. Protect privacy and cardinality: never use user IDs or URLs containing personal identifiers as arbitrary metric group names.

When comparing versions, verify traffic mix and route mix. A canary serving only internal users on fast laptops is not a valid control for mobile production traffic.

## 9. p75 Cannot Be Computed by Averaging p75 Values

p75 is a distribution point over a chosen set of observations. Taking per-minute p75 values and averaging them does not produce the hourly p75. Likewise, averaging mobile p75 and desktop p75 does not yield a site-wide p75.

Hypothetical example: cohort A has 9,000 fast views and cohort B has 1,000 slow views. Each group's p75 highlights different behavior, yet the two groups must not receive equal weight in an overall calculation. Use proper aggregation from distribution- or event-backed sources.

For INP, each eligible view has one representative value per metric rules. The p75 of those per-view values differs from the p75 of every individual event handler or resource duration.

Report sample size, missing rate, and uncovered cohorts alongside results. A strong p75 backed by tiny volume or only certain supported browsers does not prove all users share that experience.

## 10. Metrics Can Mature Across the View Lifecycle

Not every vital is available when a view opens. INP requires interaction; CLS can update as late content arrives. Browser API support, backgrounded tabs, and late SDK initialization also affect collected values.

When inspecting an active view, do not assume the first emitted value is final. Navigation, interactions, and visibility changes prompt the SDK to send updated view payloads. Query processed view events in the platform rather than counting raw update payloads as independent page views.

Tracking missingness rates is valuable: how many initial views have LCP, how many interactive views have INP, and which browsers lack CLS? Neither treat all missing values as errors nor treat them as good scores.

If a metric disappears after an upgrade, inspect the actual loaded SDK, supported browsers, event scope, and trigger conditions before adjusting alert thresholds. An instrumentation change in a release can shift coverage and must be annotated on the timeline.

## 11. Loading Time Is a Heuristic to Validate Against Real UI

Datadog's `loading_time` relies on loading activity and page activity signals such as requests and DOM mutations per configuration. It does not inherently understand the business condition "checkout is usable."

A view running polling, streaming, or continuously updating widgets can skew the activity heuristic. Conversely, the UI may pause briefly before critical data finishes processing late. Check the actual screen and usability contract rather than merely optimizing a number down.

If using SDK-supported activity exclusions or manual loading markers, keep the scope narrow and documented. Never exclude core APIs just to make a loading time chart look prettier. Changing how a metric is measured changes its definition; annotate the release so pre- and post-change numbers are not compared as identical.

For complex screens, a verification plan should pair automatic loading metrics with explicit readiness milestones. When the two diverge, investigate the discrepancy rather than assuming one source is broken.

## 12. Keep Route Names and View Boundaries Stable

Names such as `/orders/:orderId` or `checkout` aggregate visits to the same screen without fragmenting metrics per ID. Avoid query strings containing tokens, emails, or real order IDs in view names.

If automatic view tracking does not match your router, pick a supported manual mechanism and hook it at the router boundary. Never leave auto view tracking enabled while calling `startView` across multiple components uncoordinated, which corrupts view boundaries and timings.

Conceptual example when an app uses manual tracking per docs:

```javascript
// Call only at the designated router boundary to start a view.
datadogRum.startView({ name: 'checkout' });
```

This snippet omits full `init` and router wiring. If automatic views already suffice, do not add it. Hooks must match the framework and SDK, have clear ownership, and be tested against browser back/forward and rapid route switches. [Datadog: Advanced Configuration](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/advanced_configuration/).

## 13. Add a Readiness Milestone with a Business Definition

A page may require a milestone meaning "the results table has data and the user can select a row." Emit this timestamp from real render/state logic—never attach an arbitrary `setTimeout` and label it ready.

Example once the app confirms the condition on the active view:

```javascript
// Invoked from actual readiness logic of the current view.
datadogRum.addTiming('checkout_ready');
```

This is a custom timing; do not rename it LCP or INP. Document its start boundary, completion condition, failure cases, and how stale completions after navigation are handled. Verify the timing API and resulting measure fields in your SDK version.

A late callback firing after navigation can attach a timing to the wrong view if lifecycle cancellation is missing. Use router identity or cancellation guards so timings only apply while that screen remains active.

Readiness also needs outcome context: a failed request must not emit `ready` as a success simply because the loading spinner disappeared. Track completion status and errors alongside the timing.

## 14. Investigate LCP Across Four Time Regions

A standard breakdown splits the path to LCP into TTFB, resource load delay (slow discovery/request creation), resource load duration, and render delay after data arrives. Which segments apply depends on the element type and available telemetry. [web.dev: Optimize LCP](https://web.dev/articles/optimize-lcp).

Suppose a hero image is the LCP element in a mobile cohort. HTML may arrive quickly while a script delays constructing the image URL, or the image may finish downloading while main thread work blocks rendering. Each requires a different fix.

Use the target element, resource waterfall, and long tasks to test hypotheses. A large image file is not the primary bottleneck if most time elapsed before the request even started. Nor does a fast backend rule out redirects, CDN misses, or late resource discovery.

Apply one evidence-backed change: prioritize the right resource, size assets appropriately, trim dependency chains, or reduce render-blocking work. Verify visual correctness and check other cohorts rather than preloading every asset indiscriminately.

## 15. Investigate INP from the Main Thread to Paint

Split slow interactions into input delay, event handler processing, and presentation delay (waiting for the next frame/paint). This shows whether background work blocked the handler, the handler itself ran long, or subsequent layout/rendering was expensive. [web.dev: Optimize INP](https://web.dev/articles/optimize-inp).

Use interaction targets, long tasks, and lab profilers/devtools to reproduce. A long task near an interaction is a clue, though you must verify it actually lies on the blocking path rather than merely sharing a wide window.

Network/API latency can delay task completion, but INP does not measure every post-click fetch. If the UI renders a snappy loading indicator and then waits on the server, add separate outcome timings so slow end-to-end experiences are not overlooked.

Remediation may involve chunking long tasks, reducing synchronous handler work, or simplifying heavy renders. Never defer work artificially with timers merely to game the metric if functionality or real responsiveness does not improve.

## 16. Investigate CLS by Tracing the Source of Shifts

Start from the view and timestamp of a layout shift, then inspect affected elements and preceding changes. Images, fonts, widgets, and dynamic content injection are common suspects to verify rather than assumptions from page type alone.

Test representative data and states: banners shown only to one cohort, uncached fonts, slow-loading images, or API errors changing container heights. A developer machine with a warm cache may miss the shift entirely.

The element pushed downward is rarely the element needing fixes. Check for unreserved space or DOM insertions higher in the layout. Preserve responsive layout and product requirements rather than hiding elements just to zero out CLS.

Replay can provide visual context if captured and properly masked; it does not replace CLS measurements and is not recorded for every session. Do not turn on broad recording over real user data solely to hunt for one sample; prefer lab testing with fake data and authorized scope.

## 17. Use the Waterfall to Connect Frontend and Backend

In the view under investigation, read the sequence of resources, long tasks, and errors. Separate requests started late by the frontend from requests sent promptly that waited on the server.

Resource Timing exposes detailed phases, though cross-origin assets restrict fine-grained timings without appropriate `Timing-Allow-Origin` headers. Caching, connection reuse, service workers, and HTTP protocols also alter readings. Never replace missing DNS/connect fields with zero to claim the network is fast. [MDN: PerformanceResourceTiming](https://developer.mozilla.org/en-US/docs/Web/API/PerformanceResourceTiming).

When a resource has APM correlation, open the trace to inspect backend and downstream spans. Fast backend spans paired with late browser receipt or rendering point elsewhere than a slow server. The two layers have distinct boundaries; do not subtract them and label the entire difference "network latency."

Keep captured URLs, paths, and status metadata within permitted telemetry scope. You do not need raw bodies or real tokens to see that a key request sits on the critical path to readiness.

## 18. Scenario: Good Initial Load, Slow Checkout Route Change

Suppose an app-wide dashboard shows a healthy p75 LCP, yet users complain transitioning from cart to checkout is slow. Splitting `route_change` reveals degraded `loading_time` and `checkout_ready` on one release.

Diagnostic checklist:

1. Confirm the `checkout` view starts at the exact route boundary.
2. Inspect the waterfall: when do JS chunks, cart APIs, and payment requests fire?
3. Check for long tasks or heavy rendering after API responses arrive.
4. Open linked traces if backend processing sits on the critical path.
5. Reproduce using matching cache state, device class, and account type with fake data.

Initial-load LCP does not answer how long a new route takes to become ready. Dropping document LCP onto a route-change chart only introduces out-of-scope data.

The root cause could be serialized chunk downloads, chained API calls, or heavy client data transformation. Pick one hypothesis-driven fix, then re-measure loading/readiness alongside errors and completion rates—not just generic Core Web Vitals charts.

## 19. Scenario: Stable Overall Average, Mobile Regression

After release B, the site-wide average barely moves. Desktop share increased, while mobile checkout degraded in INP and CLS. Aggregation masked the regression.

Compare p75 by device, route, loading type, and version alongside sample counts. Check whether an A/B test changed traffic mix, feature flags, or rendered content. If version B served only one region or device class, do not treat raw differences as pure release causation.

Sample views or replays can illustrate behavior but do not represent an entire cohort. Inspect a few well-contextualized examples, validate the mechanism in a lab, and verify improvement in field data after deploying a fix.

Define rollout stop criteria based on agreed user impact. "Lighthouse is green on a developer laptop" does not refute poor field telemetry in a critical user segment.

## 20. RUM, Lab, and CrUX Are Not Identical Datasets

RUM reflects sessions and views actually captured under your sampling and consent rules. Lab runs use controlled conditions ideal for reproduction and A/B code comparisons. They diverge due to devices, networks, caches, real interactions, view lifecycles, and audience coverage. [web.dev: Lab and Field Data Differences](https://web.dev/articles/lab-and-field-data-differences).

A lab test that loads a page and exits immediately can miss late layout shifts or interactions driving high INP. A RUM cohort may also omit browsers lacking API support or users who declined consent.

When comparing against CrUX or PageSpeed field data, verify origin/URL matching, device classes, time windows, and covered populations. Never expect exact numerical parity or use one source to blindly dismiss the other.

Use the lab to test hypotheses, RUM to quantify impact across observed users, and business signals to verify correctness. Sound engineering changes require aligned evidence across all three layers.

## 21. Dashboards and Monitors Organized by Actionable Cohorts

A baseline dashboard includes p75 LCP/INP/CLS by key routes and device classes, eligible view counts, `loading_time` split by initial vs route change, errors, custom readiness, and active release versions.

Never combine metrics with incompatible units into an arbitrary composite score. Keep each metric alongside explicit thresholds, sample counts, and goals. If an overall status indicator is needed, define transparent evaluation rules rather than averaging status colors.

Monitors should target cohorts with clear owners, minimum sample conditions, and realistic detection windows. On low-traffic routes, a handful of views can swing percentiles sharply; adjust logic rather than copying thresholds from a high-volume homepage.

Monitor missing data separately. A release that breaks SDK loading or view tracking can make incident charts look quieter. Track view volume and metric coverage so silent telemetry is never mistaken for improved performance.

## 22. Lab Exercise on a Lab Website

Prepare a lab website with Browser RUM active in a test application, synthetic data, proper consent flow, and compatible SDK/browser versions. Never inject artificial main-thread blocks or load failures into a live user-facing site just to generate samples.

### Step 1: Define the Journey and Cohort

Pick one initial page and one SPA route if applicable. Record device/browser, network/cache state, view naming, version, and readiness goal. Pure multi-page sites can note route-change as not applicable.

### Step 2: Capture a Baseline

Execute a foreground load, representative interaction, and navigation. Locate the view in RUM and note which metrics are present or missing alongside eligibility conditions. Do not treat a single run as a reliable product-wide p75.

### Step 3: Observe a Controlled Issue

Use a lab fixture with a large image, late-injected content, or a bounded slow handler. Pick one primary issue, predict which of LCP, INP, or CLS should shift, and inspect the resulting telemetry.

### Step 4: Analyze the Evidence

Inspect target elements, waterfalls, long tasks, and backend traces if present. Distinguish estimated loading times, Core Web Vitals, and custom readiness timings. Keep raw and UI units explicit in your notes.

### Step 5: Test One Change

Adjust asset sizing/priority, handler logic, or layout reservation according to your hypothesis. Repeat under comparable conditions, checking functional correctness and other cohorts. Never cherry-pick the single fastest run as your result.

### Step 6: Wrap Up

Disable fault/slowdown fixtures, keep only needed production timings, and revert temporary test code. Save scope, metrics, limitations, and conclusions. Where a metric is absent due to lack of interaction or browser support, record the reason rather than filling in zero.

## 23. Navigation Performance Analysis Handover Template

```text
Scope:
  RUM application/service/env/version:
  View/route, initial_load or route_change:
  Device/browser/network cohort, time window, and sample count:

Definitions:
  LCP/INP/CLS and actual fields/units:
  Loading time and readiness/custom timings:
  SDK/browser support, consent/sampling, and missingness:

Evidence:
  p75/distribution, counts, and affected segments:
  Target element, waterfall, long tasks, errors:
  APM/resource correlation or lab traces if available:

Hypothesis and experiment:
  Suspected mechanism, counter-evidence, and reproduction steps:
  Single primary change, correctness checks, and before/after results:

Operations:
  Thresholds, owner, rollout scope, and rollback plan:
```

Monitoring Core Web Vitals and navigation performance delivers value when metrics, view lifecycles, and cohorts remain exact. LCP, INP, and CLS describe distinct dimensions of user experience; loading time and custom readiness complement them for SPA flows and business rules. Combining RUM distributions with waterfalls, interaction timings, and backend traces enables verifiable fixes rather than optimizing a single misleading average.
