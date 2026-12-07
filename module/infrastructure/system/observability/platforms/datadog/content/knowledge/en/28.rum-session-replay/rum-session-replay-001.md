# Distinguishing Real User Experience from Synthetic Testing

A web page can return HTTP 200 while the checkout button does not work. A test script can pass from one location while customers on older phones over slow networks still encounter errors. Conversely, when no one is visiting yet, real user data can stay silent even though the login page is broken.

Real User Monitoring (RUM) and Synthetic Monitoring observe two different sources of evidence. RUM describes usage sessions collected from the application; Synthetics actively runs predefined requests or journeys. Using them together helps identify both actual user impact and the availability of critical flows.

This lesson belongs to the RUM and Session Replay chapter of the Datadog module. The content focuses on web applications to explain concepts, signal selection, reading results, linking with APM, and organizing a hands-on lab. Datadog also provides SDKs and tracking capabilities for mobile applications; Browser SDK configurations should not be applied directly to other platforms.

## 1. The Difference Lies in How Evidence Is Generated

### 1.1. RUM: Observing Application Usage Sessions

Datadog RUM collects data on performance, errors, and user activity in an instrumented application. Events such as sessions, views, actions, resources, and errors form the context of an observed journey. [RUM Overview](https://docs.datadoghq.com/real_user_monitoring/), [RUM Browser Data Collected](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/data_collected/).

For example, a customer:

```text
Opens product page on mobile
→ selects an item
→ opens cart
→ clicks checkout
→ encounters a JavaScript error
→ leaves the page
```

RUM helps investigate questions such as:

- Which frontend version has the highest concentration of errors?
- Is one browser or device group slower than another?
- Which views have many sessions experiencing issues?
- Which resources or actions appeared before the error?
- How many observed sessions are affected?

The word "real" does not mean automatically capturing every user, every action, or every error. The SDK must run, the configuration must allow collection, the session must fall within sampling scope, and the data must reach the observability platform.

### 1.2. Synthetics: Actively Executing a Check

Datadog Synthetic Monitoring runs automated checks for applications and endpoints. Browser tests simulate a sequence of user interactions, while HTTP/API tests verify requests and responses against defined conditions. [Synthetic Monitoring](https://docs.datadoghq.com/synthetics/), [HTTP Testing](https://docs.datadoghq.com/synthetics/api_tests/http_tests/).

Example of a browser test:

```text
Open login page
→ use test account
→ open sample product
→ add to cart
→ verify cart displays the expected item
```

The script runs according to configuration: location, browser, device dimensions, schedule, and assertions. The result answers: "In this run, under the configured conditions, did the steps meet the criteria?"

It does not automatically answer: "All customers are completing actions successfully." A test journey only covers the selected states, data, and conditions.

### 1.3. Data Source Diagram

```mermaid
flowchart LR
    U[Users using the application] --> A[Instrumented application]
    A --> R[RUM: sessions, views, resources, errors]
    T[Test scripts and schedules] --> W[Runner at selected location]
    W --> A
    W --> S[Synthetics: per-run results]
    R --> D[Correlate impact and root cause]
    S --> D
    A --> B[Instrumented backend]
    B --> P[APM, logs, metrics]
    P --> D
```

The diagram illustrates the observation paths. Connecting frontend data to backend traces requires appropriate correlation configuration; not every request in RUM automatically has a stored trace.

## 2. Comparison by Operational Questions

| Criterion | RUM from user sessions | Synthetic testing |
| --- | --- | --- |
| Activity source | Usage sessions observed by the SDK | Runner actively executes requests or scripts |
| Condition control | Varies by user, device, network, and state | Pre-selected location, data, and test steps |
| Requires user traffic | Yes, for signals from real sessions | No active customers required |
| Off-hours detection | Depends on whether sessions are observed | Can run on a configured schedule |
| Journey scope | What users actually do and the SDK captures | What the script executes |
| Impact assessment | Analyzes observed session/audience groups | Evaluates test runs and test conditions |
| Investigation purpose | Who is affected, where, after what action | Whether it reproduces under selected conditions |
| Main limitations | Sampling, SDK coverage, consent, missing or biased data | Script coverage, location, data, and assertions |
| A "good" result means | The viewed dataset meets the selected metrics | The script met the assertions in those runs |
| Complementary role | Shows actual experience currently happening | Proactively checks critical flows |

One practical approach is to use Synthetics to check "is the door open" along a specific path, and then use RUM to see how people who walked through are experiencing it. This is only an interpretation aid; the technical boundaries below must be maintained to avoid over-concluding.

## 3. What Does RUM Observe in a Web Session?

### 3.1. Distinguishing Event Types

| Type | Example on an e-commerce site | What it helps investigate |
| --- | --- | --- |
| Session | A tracked visit journey | Device group, browser, environment, and sequence of views |
| View | Product detail page or cart screen | Performance and errors in page context |
| Action | Clicking the add-to-cart button | Interactions and activity sequence |
| Resource | Loading JavaScript, images, or Fetch/XHR calls | Slow resources, network errors, and related requests |
| Error | Collected frontend exceptions | Error types and session context |
| Long task | Work blocking the main thread | Potential UI unresponsiveness |

These are the Browser RUM event categories described by Datadog; the actual dataset also depends on configuration and browser/SDK support. [RUM Browser Data Collected](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/data_collected/).

One session does not equal one unique person. One person can generate multiple sessions across devices or after session expiration boundaries. Session count should therefore not be reported as unique customer count without proper identification and definitions.

### 3.2. Measuring Experience Differs from Measuring Only the Server

Suppose a product fetch request takes 150 ms on the backend, but images and JavaScript take several additional seconds to load and render. The backend may be fast within its processing scope, yet users still perceive the page as slow.

Conversely, the UI may render a frame quickly while the checkout action waits a long time on an API. To understand impact, measure the exact part of the experience you care about:

```text
Server request processing
≠ total network time
≠ time main content becomes visible
≠ time UI responds to interaction
≠ time business operation completes
```

These measurements are related but do not replace one another. Do not use a single generic "latency" value for everything without documenting the start and end points.

### 3.3. Core Web Vitals Are Part of the Picture

For web applications, you can examine:

- LCP: timing related to when the largest content element is rendered.
- INP: page responsiveness to user interactions.
- CLS: amount of unexpected layout shift.

Datadog provides data and tools to analyze these metrics; values from real users can differ from fixed test environments. Certain vitals only appear when the corresponding browser support and user behavior conditions are met. [Monitoring Page Performance](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/monitoring_page_performance/).

For example, a view without an INP value is not necessarily a collection failure; the user may not have interacted with the page. Never replace missing values with 0 to classify that view as "perfect responsiveness."

Good visual metrics also do not prove a business step succeeded. A page can paint quickly yet display the wrong price or have a submit button that sends no request. Correlate performance with errors and key application actions.

## 4. Synthetic API Tests and Browser Tests Check Different Scopes

### 4.1. HTTP/API Tests Check Response Conditions

An HTTP test can send a request and check status, response time, headers, or body content. It can run on a schedule, on demand, or within a configured CI/CD pipeline. [Datadog HTTP Testing](https://docs.datadoghq.com/synthetics/api_tests/http_tests/).

Example:

```text
GET https://shop.lab.example.com/api/catalog/health

Assertions:
- HTTP status is 200
- Body has field status equal to "ok"
- Response time is below the selected lab threshold
```

If you only assert status 200, an error page wrapped inside a 200 response can still "pass." Assertions must reflect what you actually intend to verify.

An API test does not execute full DOM, CSS, and JavaScript behavior of a page like a browser test does. Therefore:

```text
API responds correctly
  but frontend JavaScript fails
  → HTTP test can pass
  → users still cannot complete the action
```

A small API test is suitable for separating endpoint failures from issues in upper layers, but it does not represent a complete UI journey.

### 4.2. Browser Tests Check a Sequence of Actions

A browser test runs a web script with a selected location, browser, screen size, and schedule. It verifies the conditions of a journey, not just network responses. [Datadog Browser Testing](https://docs.datadoghq.com/synthetics/browser_tests/).

A cart scenario might include:

1. Open the catalog page.
2. Confirm the sample product exists.
3. Open the product and click add to cart.
4. Open the cart.
5. Verify the expected product ID, quantity, and total price.

The final assertion matters: if the test only clicks buttons without checking the target state, it can finish the steps without proving the expected outcome.

If testing on a "mobile" screen size, understand that configuration. Viewport dimensions alone do not represent the full CPU, memory, operating system, and network characteristics of a specific physical phone.

### 4.3. Test Conditions Must Be Recorded

A synthetic result is meaningful when accompanied by:

| Attribute | Lab example |
| --- | --- |
| Environment | Staging/lab |
| Location | A selected managed location or private location |
| Browser | A supported configuration |
| Screen size | Specific desktop or mobile viewport |
| Account | Test account |
| Data | Sample product and cart in a prepared state |
| Assertions | Product and outcome must match |
| Test configuration | Script version used for the run |
| Time | Run window and time zone |

Changing a single factor can alter the result. If an earlier test used a regular account and a later test used an admin account taking a different code path, they should not be treated as a direct comparison.

## 5. Session Replay Explains Context, Not Replacing the Two Measurement Sources

### 5.1. Replay of User Sessions

Session Replay lets you review captured user experiences. For Browser Replay, Datadog reconstructs content from DOM snapshots and mutations; it is not a video recording of the user's entire screen. Visibility also depends on recorded data and related assets. [Session Replay Troubleshooting](https://docs.datadoghq.com/session_replay/troubleshooting/).

For example, RUM shows an error at the checkout step. Replay can help the investigator notice:

```text
User opens menu
→ popup covers the button
→ user clicks multiple times
→ UI does not change
```

This context helps form a reproduction hypothesis. It does not by itself prove which code caused the issue, nor does it replace logs, errors, or traces for the associated request.

Absence of replay does not mean absence of a RUM session. The two data types have separate collection and sampling configurations. Nor can you turn on recording today to recover actions that were not captured yesterday.

### 5.2. Test Results Can Also Have RUM and Replay

Datadog can collect RUM from Synthetic browser tests when the corresponding setting is enabled. Investigators can navigate from a test result to the session and replay to inspect additional timings, resources, and errors. [Synthetic RUM](https://docs.datadoghq.com/synthetics/platform/rum/).

Here is a common pitfall:

```text
Data appearing in RUM Explorer
does not automatically mean
the activity was performed by a customer
```

The source is still the runner if the session was generated by a test. Datadog displays the Synthetic test run context and links back to the test result for this type of session. [Explore RUM through Synthetics](https://docs.datadoghq.com/synthetics/guide/explore-rum-through-synthetics/).

When analyzing customer impact, check the session type and source filters. Do not mix intentional test runs with customer sessions and interpret the result as a customer failure rate.

### 5.3. Privacy Is Part of Data Design

Browser Replay offers privacy levels such as `mask`, `mask-user-input`, and `allow`; data masked at the SDK is not captured in raw form to be unmasked later. Choose settings appropriate for the application's content and verify with test data. [Session Replay Privacy Options](https://docs.datadoghq.com/session_replay/browser/privacy_options/).

Masking replay does not mean all URLs, custom attributes, action names, or other telemetry data are automatically sanitized. Design each data source according to application policy and avoid placing sensitive content into unnecessary attributes.

For Synthetics, use appropriate test accounts and test data. Automated scripts can create orders, send emails, or mutate state if written to perform those actions. In this hands-on lab, use a lab environment and stop at the cart step to keep results controllable.

## 6. Why Can RUM and Synthetics Produce Different Results?

### 6.1. RUM Looks Bad, Synthetics Looks Good

Several possibilities:

| Difference | Example | Next check |
| --- | --- | --- |
| Browser | Bug only occurs on one browser version | Segment RUM and add a suitable test |
| Device | Main thread slow on low-end devices | Resources, long tasks, and affected devices |
| Network/access path | One ISP or region has issues | Geographic scope, requests, and test locations |
| Data | Only accounts with large carts fail | Dataset and reproduction conditions |
| Session state | Users leave the page open long, token near expiry | Journey, auth errors, and state age |
| Product branch | Different feature flag or role | Version, rollout group, and configuration |
| Assertions | Test does not verify the step that actually fails | Review verified target state |

A passing test is positive evidence for that specific script. It does not invalidate evidence from a user group operating under different conditions.

For example: the test always uses a cart with one item, while the total calculation bug only happens with a discount code and multiple line items. Turn the scenario uncovered by RUM into a test with suitable data and assertions.

### 6.2. Synthetics Looks Bad, RUM Looks Good

Possible causes:

- The incident occurs off-hours when no users are observed.
- The test exercises a low-traffic but still critical path.
- The test account expired or sample data changed.
- A locator or assertion broke after a UI change.
- The runner/location has connectivity issues.
- A real bug exists, but the RUM sample is too small or uncaptured.
- Users cannot load the application far enough for the SDK to initialize.

Inspect step-by-step results and test conditions before classifying an issue as a product defect or a check failure. A failing test is a signal to investigate, not always sufficient proof to declare a full customer outage.

At the same time, do not dismiss an incident just because the RUM error dashboard has not spiked. If DNS or startup assets fail before the SDK loads, RUM volume itself can drop.

### 6.3. Both Look Good, Yet Business Outcomes Still Have Issues

For example, the UI shows "order received" and the API returns success, but the downstream pipeline has not generated an invoice. If measurement boundaries stop at intake acknowledgment, both RUM and the test may be accurately reflecting their configured scope.

Add appropriate business outcome verification, progress metrics, or end-step checks in an environment designed for it. Do not rename a "request submitted" measurement to "business transaction completed."

## 7. Reading Metrics with the Right Sample Set and Denominator

### 7.1. Error Rate Has Multiple Definitions

Suppose 1,000 sessions are observed:

```text
10 sessions have at least one frontend error
One of those sessions emits a repeated error 500 times
```

Two different counts:

```text
Session error rate = 10 / 1,000 = 1%

Number of error events can be much larger than 10
```

A repeated error does not mean hundreds of people are affected. Conversely, a minor error that does not break the journey can still appear in error counts. Explicitly state whether you are counting events, views, sessions, or identified users.

For Synthetics:

```text
Test pass rate
  = passed runs / total runs in scope
```

This ratio does not share the same denominator as the successful customer session rate. Do not blend them into a single "availability" percentage without defining the objective and calculation.

### 7.2. Overall Aggregation Can Hide Heavily Affected Small Groups

Example with hypothetical data:

| Group | Sessions | Error sessions | Rate |
| --- | ---: | ---: | ---: |
| Desktop | 9,000 | 9 | 0.1% |
| Mobile | 1,000 | 200 | 20% |
| Total | 10,000 | 209 | 2.09% |

Looking only at the 2.09% overall rate downplays the 20% impact on mobile. Segment by meaningful dimensions such as version, view, browser, device, or region while inspecting the sample size of each group.

A group with one session and one error shows a 100% rate, yet carries less evidence than a group with thousands of sessions. Place both counts and rates side by side when prioritizing.

### 7.3. Do Not Compare Quantities with Different Definitions

Do not directly compare:

```text
RUM p75 LCP
with
total browser test duration
```

Total test journey time includes multiple steps and runner wait mechanisms. LCP describes one aspect of page rendering. Datadog also defines step duration and fully loaded separately in browser tests. [How Step Duration Is Determined](https://docs.datadoghq.com/synthetics/guide/step-duration/).

To compare lab and field performance, pick the same view, same metric, same version window, and explicitly note the environment. Values may still differ because hardware, network, cache, and user behavior are not identical to a runner.

Do not average per-group p95 values and call it the overall p95. Compute percentiles from an appropriate dataset rather than arbitrarily aggregating precomputed percentiles.

## 8. Sampling and Retention Change What Data Is Visible

### 8.1. SDK Sampling Limits Sent Sessions

Browser RUM has `sessionSampleRate` for the RUM session rate and `sessionReplaySampleRate` for the subset of sessions selected for replay recording. The replay rate applies within the sampled RUM sessions. [Browser RUM and Replay Sampling Guide](https://docs.datadoghq.com/real_user_monitoring/guide/sampling-browser-plans/).

Example:

```text
Application sessions generated:           10,000
sessionSampleRate:                           20%
Expected RUM sessions selected:            2,000

sessionReplaySampleRate:                     10%
Expected Replays in selected set:            200

Replays correspond to about 2% of initial sessions
```

These are expected values under the sampling model, not an exact guarantee for every time window. If only 10 sessions belong to a rare error group, sampling at 20% may yield very few or zero samples for investigation.

If a session is dropped at the SDK, changing server-side retention later cannot recover events that were never sent.

### 8.2. RUM without Limits Separates Ingestion from Detailed Session Retention

In RUM without Limits mode, Datadog separates ingested data from sessions retained for detailed querying. Performance metrics on ingested data are computed before retention filters. Support scope and configuration should be verified on the active application/account. [RUM without Limits](https://docs.datadoghq.com/real_user_monitoring/rum_without_limits/), [Best Practices for RUM Sampling](https://docs.datadoghq.com/real_user_monitoring/guide/best-practices-for-rum-sampling/).

This leads to two distinct views:

```text
Metrics on ingested data
≠ only the detailed sessions retained in Explorer
```

Hypothetical example:

```text
10,000 ingested sessions:
- 100 error sessions
- 9,900 error-free sessions

Retained:
- all 100 error sessions
- about 1% of error-free sessions, equivalent to 99 sessions
```

In the retained session set, the error rate is approximately `100 / 199 = 50.25%`. In the initial ingested set, the rate is `100 / 10,000 = 1%`.

This illustrates selection bias introduced by retaining sessions for investigation. Do not use the raw percentage from an error-prioritized retained set to report that half of all customers encountered errors.

### 8.3. Replay, RUM, and Backend Traces Do Not Share the Same Sampling Decision

A session can have RUM without replay; a request can have a resource event without an available backend trace. Each path has its own configuration and conditions.

Therefore, when a link is missing, check:

1. Was the data collected at the source?
2. Was it dropped by sampling?
3. Did it reach intake?
4. Was it retained within the queryable scope?
5. Do permissions and the time range allow viewing it?

These steps distinguish missing evidence from evidence that an activity did not occur.

## 9. Sample Browser RUM Configuration for the Lab

The goal of this section is to generate data for comparing observability sources, not a complete production configuration.

Assume the lab application already has a managed version of `@datadog/browser-rum`. Initialization example:

```javascript
import { datadogRum } from '@datadog/browser-rum';

datadogRum.init({
  applicationId: '<APPLICATION_ID>',
  clientToken: '<CLIENT_TOKEN>',
  site: '<DATADOG_SITE>',
  service: 'storefront-web',
  env: 'lab',
  version: 'lab-01',

  sessionSampleRate: 100,
  sessionReplaySampleRate: 0,

  trackResources: true,
  trackLongTasks: true,
  trackUserInteractions: true,

  defaultPrivacyLevel: 'mask',
  trackingConsent: 'not-granted',
});

export function applyObservabilityPreference(allowed) {
  datadogRum.setTrackingConsent(
    allowed ? 'granted' : 'not-granted'
  );
}
```

Obtain `applicationId`, client token, and site from the RUM application for the right environment. The SDK must be initialized in the frontend using an appropriate integration method; events before initialization may not be observed. [Browser Monitoring Client-Side Setup](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/setup/client/).

Use a client token intended for browsers; never embed a Datadog API key or administrative application key into the frontend bundle. Datadog separates client tokens from keys used for Agents/APIs. [API Keys, Application Keys, and Client Tokens](https://docs.datadoghq.com/account_management/api-app-keys/).

The `applyObservabilityPreference` function must be wired to the actual preference choice managed by the application. With the initial `not-granted` state, the SDK does not begin collecting RUM; only transition it through the designed preference/consent flow. [Browser RUM Advanced Configuration](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/advanced_configuration/).

In this lab, replay is set to 0 so learners see RUM operating independently from visual recordings. If you need to observe replay with test data, adjust the rate according to the lab plan and verify privacy settings before creating new sessions.

Do not set `sessionSampleRate: 100` for every production app just because the example uses 100. Lab values make data easy to inspect; production requires balancing coverage, sampling, retention, and actual volume.

## 10. Designing a Meaningful Synthetic Check

### 10.1. Selecting Journeys by Business Value

A minimal test suite for the lab storefront might include:

| Check | Goal |
| --- | --- |
| Catalog HTTP endpoint | Endpoint returns expected structure and status |
| Browser product view | Page and main content are usable |
| Browser add to cart | Interaction sequence produces the right cart state |
| Login check with test account | Authenticated access path works |
| Internal network check if needed | Internal connectivity scope is reachable |

Do not start by creating tests for every URL. Choose journeys with clear impact, verifiable target conditions, and maintainable test data.

### 10.2. Location Is a Measurement Condition

Managed locations provide execution points managed by Datadog. Private locations let you run from self-managed networks or locations, suited for endpoints without public access or when comparing internal paths. [Private Locations](https://docs.datadoghq.com/synthetics/platform/private_locations/).

A test from a private location on the same network may be very fast, yet it does not traverse the same DNS, CDN, or access path as external customers. A test from a managed location adds an external perspective, though it still does not represent every residential network.

Choose locations based on the question:

```text
Can external users reach the service?
→ need visibility over the relevant external path

Does an internal app work from the corporate network?
→ need visibility from the appropriate internal network

Where do we need to isolate the failure?
→ compare both scopes
```

### 10.3. Schedule Determines Time Resolution

Suppose a test runs every 5 minutes. If an incident begins right after a passing run, the next run may be nearly 5 minutes away, not counting execution time, retries, runner queueing, and alert evaluation conditions.

Therefore, the run interval is not a strict guarantee of "detection in exactly 5 minutes." Factor in both execution mechanics and monitor evaluation when setting alerting targets.

A 20-second outage between two test runs may be missed by Synthetics. RUM can provide evidence if sessions were captured during that window; if both sources lack data, rely on telemetry from other layers.

### 10.4. Maintaining Test Data and Assertions

Expired test accounts, deleted sample products, or state drift in test environments can break scripts. Separate test-condition failures from journey failures without skipping verification.

Datadog browser tests include element locating mechanisms and locator options. While these help reduce test fragility across UI changes, assertions still need to verify intended behavior so tests do not interact with the wrong element and still pass. [Advanced Options for Browser Test Steps](https://docs.datadoghq.com/synthetics/browser_tests/advanced_options/).

Avoid raising timeouts indefinitely just to keep tests green. If an action normally takes 2 seconds but takes 40 seconds after a deploy, examine whether that is a real regression and whether the business threshold still holds.

## 11. Combining Both Sources to Investigate an Incident

### 11.1. Start from the Question, Not the Tool

Example alert: "Mobile customers cannot add items to their cart."

Investigation sequence:

1. Identify environment, version, time window, and journey.
2. Check RUM by relevant view, device, and browser.
3. Compare sample counts, error session rate, and error types.
4. Open an authorized session or replay to look for conditions preceding the error.
5. Check which conditions existing synthetic tests cover.
6. Run or add a lab scenario to reproduce.
7. Follow into resources/traces/backend if the error involves a request.
8. Confirm reduced impact in real user data after the fix.

Both sources serve the hypothesis. Do not use a single passing test to dismiss all customer reports, nor use a single failing session to declare the entire service unavailable.

### 11.2. Linking RUM to Backend Requires Configuration

Datadog supports linking frontend resource requests to backend traces when services are instrumented, URLs are selected for tracing, and the corresponding traces are available. With the Browser SDK, `allowedTracingUrls` must be restricted to the relevant first-party endpoints. [Connect RUM and Traces](https://docs.datadoghq.com/real_user_monitoring/correlate_with_other_telemetry/apm/).

Do not configure an overly broad URL pattern just to "get traces for every request." Know which domains belong to your application, how context propagation works, and how CORS is configured.

Example of a well-grounded conclusion:

```text
The mobile cohort on version lab-02 has elevated errors on the add-to-cart action.
Resources to /api/cart return errors in sampled sessions.
Corresponding traces show the backend failing when calling inventory.
The existing synthetic test only opens the product page without triggering add-to-cart.
```

This conclusion connects user impact, technical evidence, and the testing gap. It is far more actionable than simply stating "RUM is red while tests are green."

### 11.3. Confirming a Fix from Both Perspectives

After a change:

- Synthetic tests with appropriate data and assertions must pass.
- RUM on the new version and affected cohort must show improvement with sufficient sample volume.
- Related errors and backend metrics must drop over the same scope.
- There must be no collection gap creating an illusion of improvement.

If error rates drop because the SDK stopped sending data after a deploy, that is not proof of recovery. Monitor received session/view volume alongside instrumentation health.

## 12. Dashboards and Alerts Must Keep Data Sources Explicit

### 12.1. A Useful Comparison Layout

| Area | Content |
| --- | --- |
| Proactive availability | Test results by journey and location |
| Real user impact | Affected sessions/views, errors, performance by group |
| Segmentation | Version, browser, device, region, and view |
| Diagnostics | Slow/failing resources, long tasks, replay, and linked traces |
| Data trustworthiness | Data volume, sampling/retention, and session source |
| Change context | Deploys, test config changes, and collection changes |

Name widgets clearly:

```text
Synthetic: add-to-cart journey — selected locations
RUM: sessions with errors in cart — observed users
RUM: p75 LCP product page — mobile cohort
Synthetic: open product step duration
```

Do not label everything "response time." On-call engineers must immediately see which source and quantity they are looking at.

### 12.2. Synthetic and RUM Alerts Have Different Semantics

A synthetic monitor can evaluate failing script runs from selected locations according to a window/rule. A RUM monitor can be based on metrics or events over the corresponding data scope.

With RUM without Limits, Datadog recommends metric-based alerts to monitor ingested data before retention filters, and event-based alerts when you need indexed session/event scope with corresponding attributes. [Alerting with RUM Data](https://docs.datadoghq.com/real_user_monitoring/guide/alerting-with-rum/).

When defining an alert, document:

1. What is being counted or which metric is measured.
2. Denominator and scope.
3. Evaluation window.
4. Minimum data volume required for interpretation.
5. Behavior when data is absent.
6. Owning team and first investigation step.

Having no RUM data during hours with zero customers can be normal. Having no RUM data after a deploy while access logs still show traffic warrants checking the collection pipeline.

### 12.3. Urgency Levels Should Reflect Impact

Example lab policy:

| Signal | Suggested response level |
| --- | --- |
| Core flow failing consistently across multiple valid checks | Investigate availability immediately |
| One user cohort shows a clear spike in error rate | Prioritize by that cohort's impact |
| One test fails due to stale test data | Fix test conditions, verify product |
| A few errors do not impact the journey | Triage and monitor, avoid equating to an outage |
| RUM pipeline drops data after release | Check instrumentation alongside application health |

This is an operational design example, not a mandatory default alert severity in Datadog.

## 13. Hands-On Lab: Comparing the Same Journey from Two Sources

### 13.1. Preparation

Use a lab application with a product page and cart, a Datadog application on the matching site, Browser SDK installed, and a test account if the journey requires login.

Keep a shared set of identifiers:

```text
service: storefront-web
env: lab
version: lab-01
Journey: open product → add to cart → inspect cart
```

Manual lab sessions operated by the learner serve as application usage data within the lab. They are not representative of production customers, even though they are captured with the RUM SDK.

### 13.2. Generate RUM Data

1. Initialize the SDK using the lab configuration.
2. Apply the tester's preference/consent through the application flow.
3. Open a product and add it to the cart manually.
4. Wait for data to be sent and locate the matching application, env, and version in RUM.
5. Inspect views, actions, resources, and any errors.
6. Note what was observed and what was not.

If no data appears, check SDK initialization, configuration, network requests to intake, sampling, and retention/UI scope. Do not assume every interaction must appear instantaneously. [Troubleshooting Browser SDK](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/troubleshooting/).

### 13.3. Create the Corresponding Browser Test

1. Select the lab URL.
2. Choose a location and an appropriate browser/viewport configuration.
3. Record steps to open the product, add to cart, and open the cart.
4. Add assertions verifying the expected product and quantity.
5. Run on demand and inspect step-by-step results.
6. Record the test configuration version and sample data used.

If Synthetic RUM is enabled for the test, mark the source in your notes. Sessions generated by tests must be kept distinct from earlier manual sessions.

Browser test results can provide status, timing, location, per-step data, and available diagnostics. [Browser Testing Results](https://docs.datadoghq.com/synthetics/browser_tests/test_results/).

### 13.4. Introduce a Controlled Difference

Select a prepared failure mode in the lab, such as:

- Error only occurs when the cart has two or more line items.
- UI breaks on a small viewport.
- A test resource is artificially delayed.
- Button renders but produces no outcome at the final step.

Keep the initial test using a condition that misses the fault, such as a single line item. Manually exercise the failure condition and inspect RUM.

Expected outcome:

```text
The initial test may pass
RUM from the manual test session may reveal the error
```

Explain the discrepancy through input conditions and coverage rather than concluding that either tool is "wrong."

Then update the browser test with the data or assertion needed to reproduce the exact condition. The updated test should fail against the faulty build and pass once the lab application is fixed/restored as planned.

### 13.5. Test an Outage with Zero User Traffic

During a period with no manual sessions, use a lab mode that makes the endpoint or test page fail the check conditions. Run the test and observe the signal.

Goal: verify that active checks still produce evidence when no users are present. Silence in RUM at that time must not be interpreted as a healthy system.

Do not disrupt real infrastructure. Use routes or fault flags designed for lab practice and restore them after testing.

### 13.6. Record Results and Wrap Up

| Scenario | Activity source | Outcome | Conclusion scope |
| --- | --- | --- | --- |
| Normal manual run | Tester in lab | RUM session and app outcome | One observed journey |
| Normal test run | Runner | Assertions pass | Selected test conditions |
| Error condition outside old script | Tester in lab | Error evidence if captured | Corresponding condition group |
| Test updated with matching condition | Runner | Error reproduced | Script coverage improved |
| No manual sessions, test still runs | Runner | Proactive result obtained | Availability from runner vantage point |

Restore lab modes, pause schedules no longer needed, and clean up created test resources or data. Record unobservable gaps so later review does not mistake missing data for zero errors.

## 14. Controlling Volume and Cost by Observability Goals

### 14.1. RUM Scales with Application Data and Collection Settings

Factors to evaluate include:

- Volume of sessions that can occur.
- Session collection rate at the SDK.
- Replay rate and recording policy.
- Retention configuration if applicable.
- APM correlation data and enabled features.
- Attributes/tags and actual query needs.

Do not lower sampling so far that low-traffic user groups lose sufficient evidence. Conversely, do not enable every capability across the entire application without identifying data consumers and investigation goals.

For example: a low-traffic view tied to a critical checkout step may warrant a different collection/retention strategy than high-traffic content pages. When prioritizing error sessions for retention, keep in mind that the investigation dataset is intentionally selected.

### 14.2. Synthetics Scales with Execution Configuration

A simple planning estimate for execution count:

```text
Approximate runs per day
  = number of scripts
  × number of locations
  × number of browser configurations
  × runs per day
```

Example: one script, two locations, two browser configurations, every 5 minutes:

```text
1 × 2 × 2 × (1,440 / 5)
= 1,152 execution combinations/day
```

This is a planning estimate, not a billing formula. Retries, manual runs, CI triggers, advanced schedules, execution limits, and product billing rules can make actual counts differ.

Choose frequency and combinations according to the risk you need to detect. For a highly critical flow, broader coverage can help; for many similar pages, a representative set with solid assertions is often easier to maintain than duplicate tests with overlapping goals.

### 14.3. Use RUM to Improve Test Coverage

RUM reveals what real users frequently do and which groups encounter issues. That data helps prioritize tests for high-value actions instead of relying solely on journeys imagined by developers.

Datadog offers Test Coverage combining Browser RUM and Synthetic browser tests to surface untested actions and views. Coverage metrics must be interpreted against captured activity and the existing test suite. [Synthetics Test Coverage](https://docs.datadoghq.com/synthetics/platform/test_coverage/).

High action coverage does not guarantee thorough business assertions. A test that clicks a button without checking the outcome can still miss critical failures.

## 15. Conclusions to Avoid

| Misleading statement | More accurate interpretation |
| --- | --- |
| "Tests are green so customers have no errors" | Tests passed under the selected conditions and runs |
| "RUM shows no errors so the service is always healthy" | No errors observed in the current dataset; verify coverage and traffic |
| "All data in RUM is generated by customers" | Sessions from Synthetic browser tests may be present |
| "Replay exists for every session" | Replay depends on configuration, sampling, and recorded data |
| "API 200 means the UI works" | Verify UI behavior and appropriate business state |
| "One session equals one customer" | Session and user identity have different definitions |
| "p95 total test duration equals p95 real page load" | The two metrics have different scopes and sample sets |
| "Retaining more error sessions means Explorer's error rate reflects total traffic" | Retained sets can be biased by investigation criteria |
| "Enabling replay after an incident lets us watch the past" | Only previously captured and available data can be viewed |
| "Frequently running tests prove max load capacity" | Scheduled checks do not determine system load capacity |

## 16. Self-Check

1. **When no visitors are online, which source should verify whether the login page works?**  
   Use an appropriate synthetic check; still account for test conditions and location.

2. **To check whether a new frontend version slowed down a specific real device group, what should you inspect?**  
   Segment RUM by version and device, checking both the metrics and sample counts.

3. **Is there a contradiction if an HTTP test passes while the add-to-cart button is broken?**  
   No. HTTP tests and UI behavior cover different scopes.

4. **Is a session with replay in RUM Explorer guaranteed to be a real customer?**  
   No. Check the session source and Synthetic test link if present.

5. **Why can error sessions make up half of a retained set without half of all users experiencing errors?**  
   Retention policies may keep error sessions at a higher rate than normal sessions.

6. **Why should total browser test duration not be compared directly against LCP?**  
   They have different measurement boundaries, behaviors, and execution conditions.

7. **After fixing a bug, is a passing test alone enough?**  
   Correlate real impact in RUM or equivalent field data, and verify the collection pipeline is still active.

RUM clarifies user experience across observed sessions; Synthetics proactively validates defined conditions. When source, scope, sample set, and result boundaries are documented clearly, both signals complement one another in detecting incidents and improving user experience.
