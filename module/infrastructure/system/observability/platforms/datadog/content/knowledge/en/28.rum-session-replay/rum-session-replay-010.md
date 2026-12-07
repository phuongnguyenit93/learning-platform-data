# Using Session Replay to Reproduce Issues

A bug report reading "clicked the button and nothing happened" usually lacks reproduction details: which page the user was on, what they did beforehand, which build was running, and which network calls fired at the time. Session Replay supplies visual context that turns vague reports into a verifiable sequence of steps.

The goal of this lesson is not merely watching playback. In the RUM and Session Replay chapter of the Datadog module, you will locate the right session, pinpoint the anomalous interval, cross-reference RUM events, errors, and APM traces, and build a controlled lab reproduction. Scenarios, timestamps, services, and domains below are learning examples.

## 1. Distinguish Playback from Reproduction

### 1.1. Replay Shows What Was Recorded

Browser Session Replay captures DOM/CSS snapshots and mutations along with recorded events, then reconstructs the page along a timeline. It is not a full-screen video capture of the user's computer. [Datadog Session Replay](https://docs.datadoghq.com/session_replay/).

Separate three distinct activities:

| Activity | Goal | Result |
|---|---|---|
| Playback | Observe recorded data from a captured session | Sequence of symptoms and timestamps |
| Reproduction | Re-run those conditions on a live application | Confirmation that the issue triggers under those conditions |
| Root-cause analysis | Link symptoms to the underlying mechanism | Proof from code, requests, state, or related systems |

Sometimes a replay pinpoints the bug before an engineer even re-runs the steps manually. Still, verifying a fix or adding a regression test generally requires building a controlled reproduction.

Watching a button click in the player does not re-execute the backend transaction to verify business state. The player reconstructs recorded DOM data; business outcomes must be checked against authoritative sources.

### 1.2. A Workflow from Evidence to Verification

```mermaid
flowchart LR
    A[Report or alert] --> B[Locate matching session]
    B --> C[Identify anomalous interval]
    C --> D[Correlate events, errors, resources, traces]
    D --> E[Hypothesis and conditions]
    E --> F[Reproduce in lab]
    F --> G[Fix and add regression test]
    G --> H[Verify in post-deploy telemetry]
```

At every step, explicitly separate what was observed from what is inferred. This prevents turning a visual quirk in playback into an unfounded claim about code or infrastructure.

## 2. Ensure Data Is Collected Before You Need It

### 2.1. Replay Must Be Recorded Before Viewing

Practical prerequisites include:

- Platform-appropriate SDK installed and initialized.
- Application permitted to collect under preference/consent settings.
- Session selected by both RUM and Replay sampling.
- Recorder active during the window under investigation.
- Data transmitted and still within retention.
- Investigator holds permissions for the target scope.

Browser Replay sampling applies within already-selected RUM sessions. If only a subset of sessions is captured, not every customer ticket will have a matching replay. [Session Replay Setup](https://docs.datadoghq.com/session_replay/setup_and_configuration/).

You cannot turn on recording after an incident and watch unrecorded past actions. If recording starts only when entering checkout, earlier steps may have RUM events alone or lack visual playback.

### 2.2. Lab Configuration Example

Assume the lab application already uses a version-pinned Browser SDK:

```javascript
import { datadogRum } from '@datadog/browser-rum';

datadogRum.init({
  applicationId: '<APPLICATION_ID>',
  clientToken: '<CLIENT_TOKEN>',
  site: '<DATADOG_SITE>',

  service: 'storefront-web',
  env: 'lab',
  version: 'lab-replay-01',

  sessionSampleRate: 100,
  sessionReplaySampleRate: 100,
  trackResources: true,
  trackLongTasks: true,
  trackUserInteractions: true,

  trackingConsent: 'not-granted',
  defaultPrivacyLevel: 'mask',
});

export function applyObservabilityPreference(allowed) {
  datadogRum.setTrackingConsent(
    allowed ? 'granted' : 'not-granted'
  );
}
```

This example supports small lab verification, not production sampling defaults. Replace application, site, and client token, and wire preference updates to your app's real consent flow. The SDK may miss events occurring prior to initialization. [Browser Client-Side Setup](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/setup/client/).

Starting in Browser SDK v5, Replay-sampled sessions start recording automatically unless configured for manual control; verify behavior separately on older versions. Never call `init()` repeatedly or spam recording start calls just to "make sure data arrives."

### 2.3. Retention and Replay Are Two Layers to Check

With RUM without Limits, detailed sessions and Replays must both be retained by matching policies. An ingested session does not stay searchable in Explorer indefinitely; recording Replay does not override retention rules. [Retention Filters and Replay](https://docs.datadoghq.com/real_user_monitoring/rum_without_limits/retention_filters/#how-retention-filters-work-with-replays).

When a recording cannot be found, verify collection, sampling, and retention before concluding the user never performed the action.

## 3. Start Searching for Sessions with Minimal Context

### 3.1. Narrow the Scope Before Browsing Recordings

Useful intake details:

```text
Application: storefront-web
Environment: production
Time window: 09:10–09:20, explicitly stated time zone
Version: web-2026.11.29-build1042 if known
Page/flow: checkout
Symptom: changed shipping method yet wrong fee displayed
Device/browser: group reported by user
Support reference: permitted opaque identifier approved by the org
```

You do not need passwords, tokens, or full order contents from the reporter to locate a session. Accurate timestamps, flow names, and approved support IDs beat contextless screenshots.

If the time was reported in local time, note the time zone before converting to Datadog's time picker. Being off by one hour can lead straight into a deceptively similar but wrong session.

### 3.2. Search Starting from Sessions with Replay

In RUM Explorer, pick the application and time window, then select Session as the event type. Example query:

```text
service:storefront-web env:production
@session.type:user
@session.has_replay:true
```

RUM Explorer documentation covers attribute filtering and separating user sessions from synthetic sources. Verify actual field names on your application rather than copying queries blindly without checking results. [Search RUM Events](https://docs.datadoghq.com/real_user_monitoring/explorer/search/).

If starting from a specific page, switch to View, filter for that view, and jump to its parent session. Do not assume every view attribute is searchable directly at session level.

Example for a view named `Checkout`:

```text
service:storefront-web env:production
@view.name:Checkout
```

Keep the time range aligned when pivoting into the session and replay. When filtering by version, verify the app's release version rather than confusing it with the SDK version or test label.

### 3.3. Starting Points from Errors or Anomalous Actions

Common entry points:

| Starting point | Investigation path |
| --- | --- |
| Error Tracking issue | Open linked occurrence/session and inspect available replay |
| RUM error event | Inspect view and interactions near the error |
| View with abnormal duration | Inspect resources and pre/post behavior |
| Frustration click signal | Open action/session for surrounding context |
| Support ticket | Search by timestamp, flow, and approved identifier |

Datadog surfaces rage clicks, dead clicks, and error clicks as friction signals. They help prioritize sessions to review, not prove a user's emotion or technical root cause on their own. [Frustration Signals](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/frustration_signals/).

Repeated clicks may stem from an unresponsive button, deceptive non-clickable styling, slow networks, or legitimate multi-click interactions. Watch what happened before and after rather than jumping to conclusions from a signal badge.

## 4. Watch Replay Around an Investigation Question

### 4.1. Establish the Boundaries of the Recording

Before playing, verify:

- Correct session, application, env, and version.
- Recorded browser, OS, and device class.
- Which views appear inside the session.
- Whether recording began before or after the symptom.
- Whether the session is still active or completed.
- Any gaps, masked elements, or non-rendered widgets.

This establishes evidence completeness. A replay starting while a spinner is already turning cannot tell you for sure which earlier action triggered it.

### 4.2. Watch Once for Flow, Then Focus on a Tight Interval

Effective review workflow:

1. Skim the relevant segment to grasp the overall path.
2. Pinpoint the first moment UI state diverges from expectations.
3. Rewind a few seconds or interactions prior to that moment.
4. Pause at key state transitions.
5. Record the exact sequence of actions and UI updates.
6. Cross-check that exact slice against technical telemetry.

Do not scrub straight to an error marker. Triggering conditions—changing an option, switching tabs, navigating back—often occur well before the visible error.

### 4.3. Write Observations in Verifiable Form

Good note:

```text
At relative time 00:18:
User selects Express.

At 00:19:
UI displays updated shipping quote.

At 00:20:
Quote display changes again, yet selection remains Express.
```

Insufficient note:

```text
User clicked wrong and the system lagged.
```

The second statement mixes guesswork with observation without proving either user mistake or where any lag occurred.

### 4.4. Separate Observations, Hypotheses, and Unknowns

| Category | Example |
| --- | --- |
| Observation | Two options clicked in quick succession; displayed quote flips afterward |
| Hypothesis | Older response arrived late and overwrote newer state |
| Unknowns | Exact response bodies, state assignment logic, caching behavior |
| Verification needed | Inspect waterfall, context, and reproduce under varied delays |

This compact table lets teammates judge confidence quickly without repeating the entire investigation.

## 5. Open Dev Tools to Pair Visuals with Telemetry

Session Replay Dev Tools include Performance, Console, Errors, and Attributes tabs. They are available on retained RUM sessions; visible details depend on what was collected and linked to the session. [Session Replay Dev Tools](https://docs.datadoghq.com/session_replay/dev_tools/).

### 5.1. Performance: Inspect Events on the Same Timeline

The waterfall aligns actions, resources, errors, and long tasks. Zoom into the window surrounding the symptom to inspect nearby activity.

Questions to ask:

- Did the click trigger a request?
- Did the request start and finish before or after the UI changed?
- Did multiple requests fire for a single action or option change?
- Were long tasks blocking the main thread around that moment?
- Were any errors captured in the same view?

A click with zero network requests does not prove the handler failed to run; the app may compute locally or hit cache. Know the expected behavior.

A slow request near an error does not prove causation either. Verify its exact URL, operation, and the state it updates.

### 5.2. Errors: Inspect Captured Session Exceptions

When an exception exists:

1. Read message, type, source, and stack.
2. Compare error timestamp against user actions.
3. Verify the occurrence's release version.
4. Open the Error Tracking issue to check frequency across sessions.
5. Verify source map unminification when stacks are minified.

Matching source maps resolve minified frames back to source code. They do not conjure variable values or uncaptured session state. [Upload JavaScript Source Maps](https://docs.datadoghq.com/real_user_monitoring/guide/upload-javascript-source-maps/).

Absence of exceptions does not mean the UI worked properly. State bugs, stale data updates, and race conditions frequently occur while every HTTP request returns 200.

### 5.3. Console: Rely Only on Actually Collected Logs

The Console tab shows logs and errors captured for the view. Never assume it mirrors everything a developer would see in local browser DevTools.

The Browser Logs SDK runs its own collection configuration independently of RUM. If specific log context is needed, instrument and verify it per supported configuration. [Browser Log Collection](https://docs.datadoghq.com/logs/log_collection/javascript/).

A helpful structured log for this example might be:

```text
Operation: shipping_quote_displayed
Selected method: express
Response method: standard
Release: lab-replay-01
```

That uses normalized operational values without shipping customer addresses or full order records.

### 5.4. Attributes: Confirm Runtime Context

Verify recorded attributes such as application, service, env, version, browser, device, and app-attached context.

Never fill in missing attributes with guesses. If a feature flag or account state was not captured, mark it unknown and check an authoritative source.

## 6. Worked Example: Stale Response Overwrites Newer Choice

### 6.1. Initial Report

User report:

```text
I switched to express shipping, but the fee and delivery estimate seemed to revert to standard.
```

The lab app supports two options: `standard` and `express`. Quote values are synthetic test data. The goal is finding minimal reproduction steps without real orders.

### 6.2. Observations from Replay

Hypothetical timeline:

| Relative time | Observation |
| --- | --- |
| 00:10.000 | User selects Standard |
| 00:10.200 | User switches to Express |
| 00:10.500 | Express quote renders |
| 00:12.000 | Quote changes again while radio button stays Express |
| 00:13.000 | User clicks again or exits flow |

At this point, the grounded conclusion is that the displayed quote changed after the final selection. You cannot yet tell whether the backend returned bad data or the frontend overwrote state.

If quote amounts are masked, you may see DOM layout updates without reading exact digits. Validate using synthetic lab data and non-sensitive context rather than relaxing privacy across production.

### 6.3. Correlate the Resource Timeline

Suppose the waterfall shows:

| Request | Start | End | Status |
| --- | ---: | ---: | ---: |
| Standard quote | 00:10.000 | 00:12.000 | 200 |
| Express quote | 00:10.200 | 00:10.500 | 200 |

Completion order is inverted relative to selection order. This supports a stale-response race hypothesis, though you still must inspect the code to verify how responses update state and whether stale responses are discarded.

Never invent response bodies if telemetry only exposes URL, timing, and status. Stick strictly to captured fields. In the lab, endpoints or bounded context can safely report the quoted method via a non-sensitive enum.

### 6.4. A Testable Hypothesis

```text
If the user switches shipping method before the first request finishes,
and the first request resolves after the newer request,
then the older response overwrites UI state even though it is no longer selected.
```

This hypothesis specifies:

- An action sequence.
- A timing condition.
- A suspected mechanism.
- An observable symptom.

This beats "checkout flakes out sometimes" because it translates directly into a fixture and test.

### 6.5. Verify Against a Control Case

Run two cases in the lab:

| Run | Action | Expected under hypothesis |
| --- | --- | --- |
| Control | Select Standard, wait until finished, then select Express | No overlapping race occurs |
| Reproduction | Select slow Standard, switch to Express before Standard resolves | Stale response overwrites UI |

If the bug reproduces only in the second run, evidence strengthens. If both runs fail, inspect pricing logic, caching, or fixtures instead of forcing the race hypothesis to fit.

## 7. Turn Evidence into Reproduction Steps

### 7.1. Record Minimal Input Conditions

A complete reproduction brief includes:

| Attribute | Lab example |
| --- | --- |
| Build | `lab-replay-01` |
| Flow | Checkout, shipping method step |
| Account | Prepared test account |
| Data | Valid sample cart |
| Viewport | Chosen dimensions for comparison |
| Timing | Standard resolves in 2 s; Express resolves in 0.3 s |
| Interaction | Switch from Standard to Express while first request is pending |
| Expected | UI reflects the latest selection |
| Actual | Quote panel reverts to Standard result |
| Evidence | Replay, action/resource timeline, and relevant context |

You do not need to replicate every detail from the original session. Find the minimal set of conditions sufficient to trigger the fault, pruning irrelevant variables.

### 7.2. Describe Actions Behaviorally, Not Just by Coordinates

Prefer writing:

```text
Open shipping section.
Select Standard.
While quote is loading, select Express.
Wait for both requests to complete.
Verify selected method and displayed quote.
```

Avoid merely writing "click at x=430, y=620." Coordinates break across viewports and layouts; behavioral steps and state assertions remain repeatable.

For responsive layout bugs, keep viewport dimensions as an explicit condition. For browser-specific bugs, test on that actual environment rather than merely spoofing a user-agent string.

### 7.3. Keep Real User Data Out of Reproduction Fixtures

Inputs masked in Replay cannot be unmasked to build test cases. Author fresh synthetic inputs sharing the structural traits needed—multi-item carts, specific shipping options, or matching expiry states.

If you do not know which input value triggered a fault, test bounded hypotheses with synthetic lab data. Never try to guess masked personal text from mask character length.

## 8. Use Small Instrumentation to Test Hypotheses

Replay shows the UI changing; light application context reveals which state landed. Add only needed attributes and test in the lab first.

Example custom action for synthetic test data:

```javascript
import { datadogRum } from '@datadog/browser-rum';

export function noteQuoteDisplayed(selectedMethod, quotedMethod) {
  datadogRum.addAction('shipping_quote_displayed', {
    selected_method: selectedMethod,
    quoted_method: quotedMethod,
  });
}
```

In the lab, `selectedMethod` and `quotedMethod` take only normalized enums such as `standard` and `express`. Custom actions are natively supported by Browser RUM; action and context names follow this example's convention. [Tracking User Actions](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/tracking_user_actions/).

Do not emit actions on every render cycle merely because you can. Chatty render paths flood telemetry with low value; emit at meaningful state transitions.

### 8.1. Example Guard Preventing Stale Responses

Once root cause is confirmed, an illustrative fix numbers requests so only the latest request updates the UI:

```javascript
let latestQuoteRequest = 0;

export async function chooseShippingMethod(method) {
  const requestId = ++latestQuoteRequest;

  setSelectedMethod(method);
  setQuoteLoading(true);

  try {
    const response = await fetch(
      '/api/shipping/quote?method=' + encodeURIComponent(method)
    );

    if (!response.ok) {
      throw new Error('Shipping quote request failed');
    }

    const quote = await response.json();

    if (requestId !== latestQuoteRequest) {
      return;
    }

    renderQuote(quote);
    noteQuoteDisplayed(method, quote.method);
  } catch (error) {
    if (requestId === latestQuoteRequest) {
      showQuoteError();
    }
  } finally {
    if (requestId === latestQuoteRequest) {
      setQuoteLoading(false);
    }
  }
}
```

This illustrates guarding asynchronous results; UI helpers and component lifecycles belong to the real app. Production implementations must also handle unmounting, caching, request cancellation, and error reporting per framework conventions.

Here, receiving HTTP 200 did not guarantee the right state rendered. Replay exposed the UI inconsistency; timing fixtures and code inspection verified the mechanism.

Never ship code solely because it matches one replay. Validate both the hypothesis and app behavior first, then select the cleanest fix.

### 8.2. Regression Tests Must Verify Completion Order

A meaningful test for this race covers:

```text
1. Hold the Standard request pending.
2. User switches to Express.
3. Resolve Express first.
4. Resolve Standard second.
5. Assert UI still shows the Express quote.
```

A test that only selects Express once and awaits success never exercises the bug. Regression tests must preserve the core mechanism uncovered during reproduction.

## 9. Separate Slow UI, Slow Network, and Logic Bugs

| Observed symptom | Hypothesis to test | Next telemetry to inspect |
| --- | --- | --- |
| Click followed by long-running request | Slow network or server | Resource timing, traces, backend metrics |
| Click followed by long task | Busy main thread | Long tasks and frontend code |
| No request, no UI change | Broken handler, overlay, local state, or expected guard | DOM/state, actions, and code |
| HTTP 200 yet wrong UI state | Payload or state-update bug | Context, test data, and code |
| JS error immediately after click | Exception aborted flow | Error stack and source map |
| UI looks broken only in replay | Reconstruction, asset, or privacy limit | Inspect recorder/player and test in lab |

A lingering spinner does not prove a slow backend—the request may have finished while the UI forgot to clear its loading flag. Conversely, a slow background request may not block the flow the user is actually waiting on.

Use timestamps and event associations to narrow scope, then confirm with code and technical signals. Temporal correlation is a starting clue, never automatic causation.

## 10. Pivot from Session Requests to APM and Logs

Datadog links RUM resource requests to backend traces when frontend and backend tracing are configured and matching traces exist. The browser must target appropriate first-party URLs for propagation. [Connect RUM and Traces](https://docs.datadoghq.com/real_user_monitoring/correlate_with_other_telemetry/apm/).

### 10.1. When Should You Open a Trace?

For a suspect request:

1. Check URL/operation and timestamp.
2. Open the linked trace if available.
3. Identify where time went: service code, database, external API, or elsewhere.
4. Check versions and logs across involved services.
5. Return to the UI to confirm whether backend duration explains the user-visible delay.

If the backend took 50 ms while the user waited 4 seconds, investigate network transfer, client queueing, or UI work. Never blame backend spans for all frontend wait time.

### 10.2. Missing Traces Do Not Mean No Request Fired

Possible reasons include:

- Endpoint omitted from tracing allowlist.
- Backend lacks instrumentation.
- Propagation headers stripped or blocked by CORS/proxy.
- Trace dropped by sampling or expired from retention.
- Mismatched scope or time window.
- Missing access permissions.

When traces are absent, continue with RUM resource events and available logs/metrics. Document the gap rather than claiming the request never hit the server.

### 10.3. Keep Correlation Tags Meaningful

`service:storefront-web` identifies the frontend; backends may be `checkout-api` or `shipping-api`. Never merge all services under one name merely to simplify searches.

Keep environment and release versions accurate per tier. A newly deployed frontend build may call an unchanged backend; that mismatch is vital reproduction context.

## 11. Avoid Misreading Replay Rendering Artifacts as App Bugs

### 11.1. Assets at Playback Time Can Differ from Recording Time

Replay depends on page assets such as fonts and images. Assets deleted after a deploy, gated by auth, reachable only on private networks, or blocked by CORS can appear broken during playback. [Session Replay Troubleshooting](https://docs.datadoghq.com/session_replay/troubleshooting/).

If an image appears blank in the player:

```text
The image may have failed to load during the original session.
Or the image may simply be unreachable during playback.
```

Check the original session's resource events and asset accessibility. Never report "customers see broken images" solely from an unverified player artifact.

### 11.2. Masking Changes Visual Appearance

Text or inputs replaced by mask characters reflect privacy protection, not what the application displayed to the user.

Data masked at the SDK cannot be recovered later. Where static labels are needed to orient investigators, narrow `allow` strictly to non-sensitive labels in the lab, such as:

```html
<button type="button">
  <span data-dd-privacy="allow">Express delivery</span>
</button>

<div data-dd-privacy="mask">
  <!-- User content or values requiring masking -->
</div>
```

Allow only verified static labels; never apply `allow` across an entire checkout panel holding customer data. [Session Replay Privacy Options](https://docs.datadoghq.com/session_replay/privacy_options/).

Replay masking does not sanitize URLs, logs, or custom attributes. Keep reproduction telemetry aligned with the same data minimization rules.

### 11.3. Some Elements Have Capture/Reconstruction Limits

Browser Replay documentation notes limitations for elements such as `<video>`, `<audio>`, `<canvas>`, and `<iframe>`; iframes require separate instrumentation and should not be assumed to reconstruct automatically inside the parent page. [Browser Replay Limitations](https://docs.datadoghq.com/session_replay/troubleshooting/#some-html-elements-are-not-visible-at-replay).

Thus a blank rectangle over a third-party widget does not prove the widget broke for the user. Check SDK support and independent signals.

Practical rule: before declaring an issue observed only in the player, find corroborating evidence from original session telemetry or reproduce it directly in a lab app.

## 12. Pick Control Sessions and Assess Impact Scope

### 12.1. One Replay Is an Example, Not Total Impact

After finding one failing session, locate sibling sessions under matching conditions plus a non-failing control group for comparison.

Example matrix:

| Comparison group | Question tested |
| --- | --- |
| Same version, same browser | Does the fault repeat across other users? |
| Earlier version | Did the symptom begin after a specific release? |
| Same version, different browser | Is it browser-specific? |
| Slow option switching | Is timing required to trigger it? |
| Rapid option switching | Does fast switching increase race frequency? |

Avoid changing every variable simultaneously. A control case holding most variables fixed isolates the factor under test.

### 12.2. Quantify with Metrics, Understand Patterns with Replay

A collection of replays retained because of errors is not a random sample of all sessions. Never count 8 broken replays out of 10 retained replays and report 80% of customers failed.

Use properly scoped metrics with matching denominators to quantify impact; use Replay to understand interaction patterns and extract reproduction steps. Note sampling and retention biases explicitly.

Even low-frequency bugs can demand priority if they block high-value flows. Prioritization weighs severity alongside volume, not replay counts alone.

## 13. Write a Directly Actionable Bug Report

Report template for the lab scenario:

```markdown
Title:
Standard shipping quote overwrites Express when responses complete out of order

Scope:
- Application: storefront-web
- Environment: lab
- Build: lab-replay-01
- Browser/viewport: values used for reproduction

Preconditions:
- Valid sample cart
- Standard resolves in ~2 seconds
- Express resolves in ~0.3 seconds

Steps:
1. Open checkout.
2. Select Standard.
3. While loading, switch to Express.
4. Wait for both requests to complete.

Expected:
Displayed quote reflects the active Express selection.

Actual:
Displayed quote reverts after Standard completes,
while selection remains Express.

Evidence:
- Authorized session/replay link
- Relative time range containing symptom
- Resource timeline for both requests
- Context for selected_method and quoted_method if present

Hypothesis:
Stale response is not discarded when selection changes.

Reproduction results:
Record successful repro runs, conditions, and control run.

Unverified items:
Explicitly list missing data or untested branches.
```

Never attach raw payloads or real customer credentials when structural preconditions suffice. Engineers need enough detail to reproduce—not an entire user record.

### 13.1. Share Scoped Links and Relative Timestamps

An unscoped link forces teammates to scrub through long sessions. Note exact relative timestamps, view names, and symptoms to watch.

Before sharing, verify recipients hold access to the target application and replay. Written notes should remain clear enough to describe the bug even after recordings expire or assets change.

### 13.2. Organize Examples by Behavior Pattern

Datadog Playlists group related Replays. Sessions eligible for playlists must be completed; documentation lists this query:

```text
@session.is_active:false
@session.type:user
@session.has_replay:true
```

Playlists help collect race condition examples or rollout issues, subject to permissions and retention behavior. [Session Replay Playlists](https://docs.datadoghq.com/session_replay/playlists/).

Adding a session to a playlist or saving a link does not keep all linked logs, traces, and events forever. Each data type keeps its own retention policy; record concise technical summaries directly in incident notes.

## 14. Verify Fixes in Both Lab and Operations

### 14.1. Re-Run Exact Failing Conditions

For the stale-response bug:

- Faulty build must break when completion order flips.
- Fixed build must keep the latest selection's quote.
- Control case must continue working.
- Loading and error states must ignore stale responses.
- Network failure paths must match app error handling.

Clicking slowly on the fixed build never proves the race condition is gone.

### 14.2. Post-Fix Replay Serves as Supplemental Proof

Run a fresh lab session against the fixed build. Watch the matching interval and verify custom actions and resources confirm consistent UI and state.

Keep evidence tiers distinct:

```text
Fixed build passes regression test
+ fresh Replay shows no conflict under test timing
→ lab regression verification

Production shows fewer errors in target cohort/version
+ telemetry collection remains healthy
→ operational confirmation
```

Never use one clean session to conclude every user is fixed. Gather sufficient volume across the impacted cohort.

### 14.3. Turn Findings into Appropriate Automated Tests

For critical journeys, add browser tests or unit/integration tests checking final state and identified timing edge cases.

Synthetic browser tests proactively run scripted assertions, adding repeatable regression checks informed by real user findings. [Browser Testing](https://docs.datadoghq.com/synthetics/browser_tests/).

Choose the right test layer: state races are tested deterministically with mocked timing fixtures at the application layer, while browser tests verify end-to-end flows and outcomes. Do not rely on lucky network jitter for regression tests to catch races occasionally.

## 15. Step-by-Step Hands-On Lab

### 15.1. Goal and Scope

Use a lab checkout app with two shipping choices and a fixture-controlled response delay. Never use real orders or payment systems.

Lab deliverables:

```text
One Replay session showing the symptom
One correlated telemetry timeline
One testable hypothesis
One set of reproduction steps
One control case
One fix verification plan
```

### 15.2. Prepare Observability

1. Confirm lab application, site, and SDK version.
2. Set explicit service, env, and version.
3. Enable RUM and Replay enough for a few test sessions.
4. Configure privacy and consent appropriate for synthetic data.
5. Enable needed resource and action tracking.
6. Confirm a baseline session delivers data cleanly.
7. Verify stack/trace paths beforehand if needed.

Never crank up production telemetry just to run a lab. Keep example settings strictly within the lab scope.

### 15.3. Generate a Session with the Symptom

Configure fixture delays:

```text
Standard response: 2,000 ms
Express response:    300 ms
```

Execute:

1. Open checkout with a sample cart.
2. Select Standard.
3. Switch to Express before Standard finishes.
4. Wait for both responses.
5. Record the selected option and displayed quote.
6. End the test session per lab workflow.

If the bug does not trigger, do not start changing multiple settings immediately. First confirm the lab build actually includes the intentional race condition and both requests overlapped.

### 15.4. Investigate from Captured Telemetry

Locate the session by application, env, version, and time range. Watch the replay, noting interaction sequence and the conflicting update.

Open Dev Tools:

- Check request completion order.
- Check custom actions/context if added.
- Check for any JS errors.
- Confirm browser and version.
- Note any masked or unrendered regions.

Write down observations, hypotheses, and unknowns separately. Do not lean on prior fixture knowledge in place of reading actual telemetry.

### 15.5. Verify in Lab

Run the slow-switching control case, then run the fast-switching reproduction under the same fixture. If results align, inspect response-handling code and state update guards.

When implementing request sequence guards or cancellation, test both successful and failed stale responses so a late failure never displays an error banner for the newly chosen option.

### 15.6. Wrap Up and Hand Off

Write up the report using the template, save authorized links, and note exact time segments. Reset fixtures, disable unneeded test flags, and log the tested build.

The lab succeeds when another engineer can reproduce and verify the issue solely from your written notes without needing you to recall extra details.

## 16. Troubleshooting When Replay Is Unusable

| Symptom | Check first |
| --- | --- |
| Session exists without Replay | Replay sampling, recording start timing, SDK, and retention |
| Neither RUM nor Replay exists | Consent, initialization, site, network/blockers, and scope |
| Replay starts too late | Manual start trigger or inactive recorder |
| Text/inputs appear masked | Privacy settings; do not treat as app UI bug |
| Images/fonts/CSS look different from live session | Expired assets, auth, network, and CORS |
| Widget/iframe renders blank | SDK support limits and instrumentation setup |
| Console tab is empty | Whether Browser Logs collection is configured |
| Request exists without trace | Tracing/correlation config, separate sampling, and retention |
| Stack shows minified names | Source maps and artifact matching |
| Cannot add to Playlist | Session still active or missing permissions |
| Steps fail to reproduce | Missing initial state, timing, test data, or build mismatch |
| Post-deploy sessions still fail | Verify actual running version, caches, and unfixed edge cases |

An absent replay never proves an incident did not happen. Document alternative evidence: RUM errors/resources, traces, logs, support tickets, or lab reproduction.

## 17. Interpretations That Lead to Wrong Conclusions

| Misreading | Correction |
| --- | --- |
| "The user clicked wrong" | Describe actual actions, then audit UI design and feedback |
| "Rage clicks mean the backend is down" | Click signals are only investigation entry points |
| "Zero JS errors means the app works" | State/logic bugs often fail without throwing |
| "HTTP 200 means state is right" | Check payload contents and UI state logic |
| "Missing image in Replay means customers saw broken images" | Check original resource telemetry and player asset access |
| "Replay re-runs backend transactions" | Replay reconstructs recorded data; reproduction is separate |
| "One replay gives the impact rate" | Use metrics with proper denominators for sizing |
| "Enabling recording recovers the past" | Unrecorded segments cannot be restored |
| "Anyone with a link can always view it" | Permissions, retention, and linked assets still apply |
| "A normal test passing proves the race is fixed" | Test the exact completion order that caused the bug |

## 18. Self-Check

1. **How do playback and reproduction differ?**  
   Playback views recorded session data; reproduction re-executes conditions against a live app to verify behavior.

2. **What should you inspect before jumping to an error marker?**  
   Earlier interactions and state changes, since triggering conditions often appear long before the error.

3. **Why can two HTTP 200 requests still leave the UI in the wrong state?**  
   A response can overwrite state that is no longer current, such as an older response arriving late.

4. **If prices are masked, should you enable `allow` across all of checkout?**  
   No. Use synthetic lab data and bounded non-sensitive context for verification instead.

5. **Does a missing image in Replay prove the customer saw a broken image?**  
   Not on its own. Distinguish original-session asset failures from playback-time fetch issues.

6. **Without a trace, can you conclude the request never reached the server?**  
   No. Check correlation settings and independent backend telemetry.

7. **What belongs in a solid reproduction report?**  
   Build, preconditions, behavioral steps, critical timings, expected vs actual outcomes, and evidence.

8. **When can you declare a fix verified?**  
   When the exact fault conditions no longer reproduce, control cases pass, and post-deploy telemetry aligns within stated scope.

Session Replay excels when it narrows unknowns. Reading playback alongside technical timelines, respecting evidence boundaries, and turning observations into deterministic test conditions helps teams reproduce bugs faster and verify fixes on solid evidence.
