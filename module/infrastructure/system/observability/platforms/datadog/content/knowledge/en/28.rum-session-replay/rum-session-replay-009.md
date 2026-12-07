# Masking Content, Limiting Data, and Handling Consent

RUM and Session Replay help investigate user experiences without shipping everything users see or type. Achieving that requires controlling recorded DOM content, event metadata, user identities/context, and collection consent simultaneously.

This lesson focuses on Browser RUM and Browser Session Replay in Datadog. The goal is designing a configuration verifiable with synthetic data, rather than treating one masking toggle or cookie banner as sufficient for every data path.

## 1. Distinguish Four Control Layers

| Layer | Question | Common mechanism |
|---|---|---|
| Consent | May collection start/continue per app decision? | `trackingConsent`, `setTrackingConsent`, and CMP integration |
| Replay content | Which UI elements are recorded, masked, or hidden? | Privacy level, DOM overrides, and recording selection |
| RUM metadata | What appears in URLs, action names, errors, and custom context? | Schema design, stable labels, `beforeSend` |
| Scope/volume/retention | How much is collected, how long kept, and who may view? | Sampling, retention, access permissions, and data workflows |

These layers complement each other. For example:

- Replay may mask an email input while the email still sits in the query string.
- RUM events may scrub URLs while a custom action ships the raw form object.
- Zero Replay sampling still lets RUM collect views, errors, and resources.
- Consent state in one tab does not automatically carry across tabs or future navigations.

Datadog supplies technical controls; the application owns data choices, configuration, and integrating user decisions. Product policies must translate into concrete organizational rules—an SDK snippet alone does not satisfy policy obligations. [RUM Data Security](https://docs.datadoghq.com/data_security/real_user_monitoring/).

## 2. Map Out Every Data Exit Path

```mermaid
flowchart LR
    U[DOM and user activity] --> R[Replay recorder]
    U --> E[RUM events]
    C[Code-supplied context] --> E
    N[URLs and network metadata] --> E
    R --> M[Mask or hide at SDK]
    E --> F[Schema and beforeSend]
    M --> I[Permitted transmission path]
    F --> I
    I --> D[Datadog and viewing permissions]
```

Beyond visible page text, audit these sources:

| Source | Example of unintended data |
|---|---|
| URL path/query/hash | User ID, email, reset token, or search terms |
| Action name | Customer name pulled from element text or attributes |
| Custom action/global/view context | Full user objects, carts, forms, or API payloads |
| Error message/stack | Input values, SQL, or URLs with sensitive queries |
| Resource URL/referrer | Tokens in queries, private document paths |
| User/account identity | Email or unnecessary direct identifiers |
| Newly rendered DOM | Post-submit confirmation text outside form inputs |
| Third-party components | Widgets, iframes, images, or alternate rendering paths |

Start by keeping secrets out of URLs and error messages in the first place. Telemetry scrubbing is a secondary defense; URL data still reaches server logs, browser history, and other SDKs.

Never cite password input masking as proof that a copy of the password inside custom context is also masked. Those copies travel down independent collection paths.

## 3. Choose Replay Privacy Levels Explicitly

Browser Session Replay supports these primary configuration levels:

| Value | General meaning |
|---|---|
| `mask` | Broadly masks content while preserving layout shapes for investigation |
| `mask-user-input` | Masks most form input values while recording other text |
| `allow` | Permits content to render unmasked at this level, subject to built-in SDK restrictions |

Replay masking happens at the SDK: masked text is never transmitted in raw form through that recording path. You cannot unmask masked Replay content later inside Datadog. [Session Replay Privacy Configuration](https://docs.datadoghq.com/session_replay/privacy_options/?platform=browser#configuration).

Set the level explicitly in code when policy requires it:

```javascript
datadogRum.init({
  // Application/site values and other app configuration.
  defaultPrivacyLevel: 'mask'
});
```

This snippet illustrates one option within a complete `init` call; never call `init` a second time just to change one setting.

### Check SDK Major Versions Before Relying on Defaults

The v7 migration guide notes `defaultPrivacyLevel` changed to `mask-user-input`, whereas older docs or snippets mention `mask` as default. To enforce broad masking, set `defaultPrivacyLevel: 'mask'` explicitly and pin your SDK version for verification. [Browser SDK v7 Privacy Defaults](https://docs.datadoghq.com/real_user_monitoring/guide/browser-sdk-upgrade/#new-default-for-defaultprivacylevel).

Never upgrade major versions and merely verify the app boots. Re-check recordings and event payloads across sensitive views, because privacy defaults and action-naming rules can shift.

### `mask-user-input` Does Not Hide All User Data

An email typed into a form may later render as "Sent to ..." in plain text. Masking the input does not mask the confirmation text. Similarly, shipping addresses, balances, document titles, or profile photos often appear outside form fields.

On screens displaying personal data, choose a stricter default and selectively allow known static regions. Never place `allow` on a huge container merely to read a single button label.

## 4. Apply DOM Overrides at Narrow Scopes

The Browser SDK supports element-level overrides using attributes like `data-dd-privacy="mask"` or corresponding privacy classes. `hidden` replaces the designated region with a blank block in recordings instead of only masking characters. [DOM Privacy Overrides](https://docs.datadoghq.com/session_replay/privacy_options/?platform=browser#override-an-html-element).

Example using purely synthetic data:

```html
<header data-dd-privacy="allow">
  <h1>Order observability lab page</h1>
  <p>Static UI label explicitly selected for visibility.</p>
</header>

<section data-dd-privacy="mask">
  <p>Synthetic name: FAKE_CUSTOMER_NAME_731</p>
  <input type="text" value="FAKE_INPUT_VALUE_924" aria-label="Lab data">
</section>

<section data-dd-privacy="hidden">
  <p>FAKE_PRIVATE_PANEL_512</p>
</section>
```

Privacy overrides govern SDK recording only—not CSS visibility for real users. Users on the lab page still see those regions; Replay viewers see the masked or hidden placeholders.

Attach overrides as soon as components mount. Rendering text first and adding privacy attributes in a later effect opens a window where unmasked text can be captured under the fallback setting.

Browser docs note that sensitive inputs such as password/email/tel and payment autocomplete fields are always masked. Even so, test actual input types and copies rendered outside inputs. [Browser Replay Privacy Restrictions](https://docs.datadoghq.com/session_replay/privacy_options/?platform=browser#privacy-restrictions).

For iframes, Shadow DOM, `<canvas>`, or third-party widgets, verify against actual SDK capabilities and rendering paths. Do not assume an attribute on a parent wrapper governs nested rendering mechanisms.

## 5. Action Names and Metadata Need Their Own Policy

Auto action names often derive from element text or attributes. Setting `data-dd-action-name` to a stable label keeps technical meaning without leaking customer text:

```html
<button data-dd-action-name="Open order details">
  Open details for FAKE_CUSTOMER_731
</button>
```

Explicit override labels can still be sent unmasked even when other action names are masked. Treat overrides as transmitted telemetry and never place names or emails inside them. SDK v7 enables action name privacy under updated defaults; check options and versions for older SDKs. [Control Action Names](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/tracking_user_actions/#manage-information-being-collected).

For custom events, filter attributes right at emission time:

```javascript
datadogRum.addAction('order_details_opened', {
  flow: 'orders',
  result: 'loaded',
  ui_variant: 'standard'
});
```

Never dump `currentUser`, `formValues`, `response.data`, or raw exception objects into context for debugging convenience. A tight allowlist tied to investigation questions is far easier to verify than emitting everything and trying to scrub sensitive fields later.

Reserve high-cardinality IDs strictly for approved correlation flows—never as action or view names. Even hashed or random IDs can still correlate activities; do not assume hashing automatically anonymizes data in every context.

## 6. Use `beforeSend` for Supported Fields

`beforeSend` runs before the SDK transmits RUM events, allowing edits to supported properties or dropping eligible events. It governs RUM events—not a universal filter over raw Replay bytes, Browser Logs, or other SDKs. [Control Browser RUM with beforeSend](https://docs.datadoghq.com/real_user_monitoring/guide/enrich-and-control-rum-data/).

Categories needing explicit rules:

| Category | Design rule |
|---|---|
| View/resource/referrer URLs | Strip unnecessary query/hash, normalize paths containing IDs |
| Action labels | Use stable source labels and verify privacy behavior |
| Error text/stack | Avoid embedding payloads; scrub dynamic segments |
| Custom context | Retain only approved keys and value types |
| Specialized features | Audit GraphQL, WebSocket, or active plugins |

Editable properties are constrained; mutating unsupported fields may be ignored by the SDK. View events cannot be discarded via `return false`, and specialized events carry their own limits. Never use "drop everything in `beforeSend`" as a substitute for consent or omitting instrumentation. [Editable Properties and Discard Limits](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/advanced_configuration/#modify-the-content-of-a-rum-event).

### Lab Example Scrubbing URLs and Context

The snippet below is intentionally minimal. It handles only known lab paths and is not a production-grade sanitizer:

```javascript
const labPaths = new Set(['/privacy-lab', '/rum-lab/sample.json']);

function scrubLabUrl(value) {
  if (typeof value !== 'string' || value.length === 0) return value;
  try {
    const url = new URL(value, window.location.origin);
    if (url.origin !== window.location.origin) {
      return 'https://external.invalid/redacted';
    }
    const path = labPaths.has(url.pathname) ? url.pathname : '/_redacted';
    return `${url.origin}${path}`;
  } catch {
    return `${window.location.origin}/_redacted`;
  }
}

function keepLabContext(input) {
  const output = {};
  if (input?.flow === 'privacy-lab') output.flow = 'privacy-lab';
  if (typeof input?.probe === 'boolean') output.probe = input.probe;
  return output;
}

function beforeSendLab(event) {
  // Synthetic marker strictly used to test dropping permitted event types.
  if (['action', 'resource', 'error'].includes(event.type) &&
      event.context?.privacy_class === 'exclude') {
    return false;
  }

  if (event.view) {
    event.view.url = scrubLabUrl(event.view.url);
    if (event.view.referrer) {
      event.view.referrer = scrubLabUrl(event.view.referrer);
    }
  }
  if (event.type === 'resource') {
    event.resource.url = scrubLabUrl(event.resource.url);
  }
  if (event.type === 'error') {
    event.error.message = 'Lab error details redacted';
    if (event.error.stack) event.error.stack = 'LabError: redacted';
    if (event.error.resource?.url) {
      event.error.resource.url = scrubLabUrl(event.error.resource.url);
    }
  }
  event.context = keepLabContext(event.context);
  return true;
}
```

This callback does not log raw events or stash original data in a "backup" field. External URLs collapse to one placeholder; error details are broadly redacted, sacrificing diagnostic stack info. That is an intentional lab trade-off for easy verification, not an optimal production setup.

It covers common paths without addressing specialized fields like LCP target URLs, long-task scripts, GraphQL payloads, or WebSocket metadata. In real applications, audit every field emitted by enabled features and test them. A lone email regex does not qualify as a comprehensive sensitive-data filter.

Views can send multiple update payloads over time, including old views after route changes. Scrub using each event's own URL rather than overwriting with the active route. Keep `beforeSend` fast and exception-free so telemetry delivery stays predictable.

## 7. Model Consent as Application State

The Browser SDK accepts `trackingConsent` at initialization and updates via `setTrackingConsent`. `not-granted` collects nothing; transitioning from `granted` to `not-granted` stops the session and halts transmission. Consent is not persisted across navigations or synced across tabs automatically; the app must supply the right state. [Browser Tracking Consent](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/advanced_configuration/#user-tracking-consent).

An application state machine might look like:

```mermaid
stateDiagram-v2
    [*] --> Waiting: No effective decision yet
    Waiting --> Disabled: Declined or disallowed
    Waiting --> Enabled: Consent granted
    Enabled --> Disabled: Revoked
    Disabled --> Enabled: New grant decision
```

This models application state; the SDK accepts `granted` or `not-granted`, so unknown states normally map to `not-granted` when policy prohibits pre-consent tracking. Never treat missing values or storage read errors as implicit consent.

A CMP or product preference layer owns storing and reading decisions. The SDK does not render banners, interpret legal consent semantics, or manage unrelated analytics tools.

### Handling Bootstrap, SPAs, and Multiple Tabs

On fresh page loads, read the effective decision before enabling collection. If waiting on an API or CMP callback, initialize as `not-granted` or defer installation per product design. Never initialize as `granted` by default and flip to `not-granted` seconds later.

In SPAs, logins, logouts, and account switches happen without page reloads. Update user context and consent flags to match the active user. Across multiple tabs, propagate consent changes via your app's sync mechanism and call the SDK API in each tab—never assume revoking in Tab A stops Tab B.

On reloads or full navigations, read state from the durable decision source rather than an in-memory JavaScript variable. Define and test fallback behavior when the CMP or network fails.

### Revoking Consent Does Not Delete Historical Data

Stopping collection governs future activity. It does not recall requests already in flight or delete previously ingested telemetry. Data retention, access control, and deletion requests require separate operational processes.

Likewise, `clearUser` and clearing context do not erase previously sent events. Never clear a name in the UI and claim earlier sessions lost their identifying attributes.

## 8. Lab Config with Explicit Start/Stop Controls

Use a pinned Browser SDK v7 and a dedicated lab application. Combine the helpers from earlier sections in one initialization module, such as `lab-rum.js`. Supply your lab application, site, and client token—never use an API key in frontend code:

```javascript
import { datadogRum } from '@datadog/browser-rum';

// beforeSendLab and its helpers from the previous section must be in scope.
datadogRum.init({
  applicationId: '<RUM_APPLICATION_ID>',
  clientToken: '<RUM_CLIENT_TOKEN>',
  site: '<DATADOG_SITE>',
  service: 'rum-privacy-lab',
  env: 'lab',
  version: '1.0.0',
  trackingConsent: 'not-granted',
  defaultPrivacyLevel: 'mask',
  trackAnonymousUser: false,
  trackUserInteractions: true,
  trackResources: true,
  trackLongTasks: false,
  sessionSampleRate: 100,
  sessionReplaySampleRate: 100,
  startSessionReplayRecordingManually: true,
  beforeSend: beforeSendLab
});

export function applyLabConsent(granted) {
  if (granted === true) {
    datadogRum.setTrackingConsent('granted');
    datadogRum.startSessionReplayRecording();
  } else {
    datadogRum.setTrackingConsent('not-granted');
    datadogRum.stopSessionReplayRecording();
    datadogRum.clearUser();
    datadogRum.clearGlobalContext();
  }
}

export function sendLabProbe() {
  datadogRum.addAction('privacy_lab_probe', {
    flow: 'privacy-lab',
    probe: true,
    unexpected_value: 'FAKE_CONTEXT_VALUE_863'
  });
}

export function sendExcludedLabProbe() {
  datadogRum.addAction('privacy_lab_excluded', {
    privacy_class: 'exclude'
  });
}
```

Only the listed lab functions and settings are illustrated here. Keep payload capture, tracing, and extra plugins disabled during this run. If your real app uses them, add matching controls across those paths too.

Clearing user/global context here does not log the user out of the app. If your product maintains custom account/view context or local storage, implement cleanup and re-hydration rules for those too. Never emit stale cached user attributes after consent is revoked.

## 9. Lab: Proving What Is and Is Not Collected

Use an isolated dev environment with synthetic data, route `/privacy-lab`, a pinned Browser SDK, and the config above. The 100/100 sampling rates exist solely to make lab runs easy to observe, not as general production defaults.

Add controls alongside the `mask`/`hidden` DOM regions from earlier:

```html
<div data-dd-privacy="allow">
  <p>STATIC_LAB_LABEL_OK</p>
  <button id="grant-lab" data-dd-action-name="Grant lab tracking">
    Grant lab tracking
  </button>
  <button id="revoke-lab" data-dd-action-name="Revoke lab tracking">
    Stop lab tracking
  </button>
  <button id="probe-lab" data-dd-action-name="Send lab probe">
    Send synthetic probe
  </button>
</div>
<p id="consent-lab-state" data-dd-privacy="allow">Tracking not granted</p>
```

Attach listeners from your entry point after the DOM exists:

```javascript
import {
  applyLabConsent,
  sendLabProbe,
  sendExcludedLabProbe
} from './lab-rum.js';

const state = document.getElementById('consent-lab-state');

document.getElementById('grant-lab').addEventListener('click', () => {
  applyLabConsent(true);
  state.textContent = 'Synthetic tracking granted';
});

document.getElementById('revoke-lab').addEventListener('click', () => {
  applyLabConsent(false);
  state.textContent = 'Synthetic tracking stopped';
});

document.getElementById('probe-lab').addEventListener('click', () => {
  sendLabProbe();
  sendExcludedLabProbe();
});
```

This is a lab control panel, not a full CMP. It neither persists state nor syncs tabs. Returning to `not-granted` on reload is intentional here; real products must read from their durable decision store.

### A. Verify Prior to Consent

Open a fresh lab page in the unconsented state. Click the probe buttons and interact with synthetic regions, then inspect RUM/Replay intake over that test window.

Distinguish requests fetching the SDK bundle from intake requests shipping RUM/Replay payloads. Downloading the script does not prove telemetry was sent. Likewise, an empty query does not prove consent works if site, token, or network connectivity is broken.

Record timestamps and config for the run. Never use real customer data as a canary to test "whether it leaks."

### B. Generate a Positive Control After Granting Consent

Click grant, perform several interactions, and click probe. Allow time for data transmission and indexing. Verify:

- A session and events appear under the right application, service, env, and lab window.
- Custom action `privacy_lab_probe` appears in collected telemetry.
- Context contains only fields kept by `keepLabContext`.
- A Replay recording appears per config and pipeline settings.
- Allowed static regions remain readable for UI orientation.

If the positive control fails to appear, fix ingestion/configuration before treating an absent canary string as privacy success.

### C. Search for Synthetic Sentinels in Replay and Metadata

Verification matrix:

| Synthetic sentinel | Test location | Expectation |
|---|---|---|
| `STATIC_LAB_LABEL_OK` | Static `allow` region | Readable in recording as positive control |
| `FAKE_CUSTOMER_NAME_731` | Text in `mask` region | Does not appear verbatim in recording |
| `FAKE_INPUT_VALUE_924` | Input in `mask` region | Does not appear verbatim in recording |
| `FAKE_PRIVATE_PANEL_512` | `hidden` region | Content replaced by hidden block in recording |
| `FAKE_CONTEXT_VALUE_863` | Custom context outside allowlist | Absent from transmitted/stored probe event |
| `privacy_lab_excluded` | Custom event with exclude marker | Absent because callback dropped it |

When checking for the excluded event, distinguish it from the probe button's auto-click action. The click may still be collected validly while the targeted custom event is dropped.

Inspect both initial DOM content and text updated dynamically after recording starts. Preserve privacy attributes across all component states—especially validation errors and post-submit confirmations.

You can also open a lab URL with a synthetic query/hash such as `lab_secret=FAKE_QUERY_123`. Confirm RUM URLs pass through expected scrubbing rules rather than looking only at the browser address bar. The sentinel may still appear in the dev server's page-load request; do not confuse server access logs with SDK-scrubbed payloads.

Inspecting a masked replay verifies only the recording stream. Always inspect event panels or processed payloads to audit custom context, URLs, and errors. If network payloads are compressed, never assume missing plain-text grep matches mean data was scrubbed.

### D. Revoke Consent and Test Subsequent Activity

Click stop tracking, note the timestamp, then interact and fire a fresh probe. Evaluate events against the post-revocation timestamp and session. Requests already queued prior to revocation may finish afterward; that does not mean the SDK keeps collecting new interactions.

Do not manually wipe all cookies/sessions before every probe just to keep tests artificially clean while ignoring real-world edge cases. Also test reloads, SPA navigation, user/account switches, and multiple tabs matching your app's integration.

Revocation tests require an earlier positive control and proof the SDK API ran. A silent chart after dropping network connectivity does not verify consent handling.

## 10. Limiting Volume Does Not Replace Limiting Content

`sessionSampleRate` picks RUM session percentages, while `sessionReplaySampleRate` picks Replay eligibility among captured sessions. Disabling Replay does not turn off all RUM events. [Browser RUM and Replay Sampling](https://docs.datadoghq.com/real_user_monitoring/guide/sampling-browser-plans/).

Low sampling merely lowers the odds of capturing unintended fields—it never makes data inside sampled sessions safe. Design masking, schemas, and consent first, then set sampling for investigation needs and budget.

Similarly, dropping all resources or errors reduces volume at the cost of losing root-cause visibility. Pick a verifiable balance: which logical route names, action types, statuses, and timings suffice for debugging without storing user content?

In production, monitor session/recording counts, event volume, and client overhead. Never ship debug events carrying raw payloads and forget to remove them. Never `console.log` every event inside `beforeSend`, as logs themselves can become a second leaky telemetry stream.

## 11. Access Control and Data Lifecycle Post-Collection

After minimizing content at the SDK, define who can view sessions, replays, errors, and exports. Data needed by one support workflow does not justify granting identical access to every member.

Operational records should specify:

| Area | What to define |
|---|---|
| Application/site | Which environment's data goes to which organization |
| Retention | Which data classes are kept per product config/tier |
| Viewers | Investigation groups and required permissions |
| Sharing/exports | What content may leave dashboards/replays |
| Data incidents | Owner, scope, timeline, and response runbook |
| Data requests | Dedicated process, never replaced by client-side `clearUser` |

Never hard-code a fixed day count as an immutable property across all data types and billing tiers. Verify actual organization settings and update records whenever plans or configurations change.

If out-of-scope data is accidentally collected, halt the offending source per runbook, preserve minimal scope/time evidence, and remediate ingested data through authorized operational channels. Tightening masking today does not alter yesterday's recordings or events.

## 12. Implementation Mistakes That Create False Confidence

| Mistake | Why it falls short | Fix |
|---|---|---|
| Mask inputs while putting tokens in URLs | RUM URLs flow through separate metadata paths | Fix URL design and scrub fields |
| `mask-user-input` on confirmation screens | Sensitive data often renders as plain text | Mask/hide appropriate regions and verify |
| `allow` on a large parent container | Dynamic child content gets exposed too | Narrow `allow` to exact static elements |
| `beforeSend` returns false on private routes | View events cannot be dropped that way | Use proper collection/consent gating and scrub views |
| Init as `granted`, read CMP later | Telemetry leaks before decision resolves | Supply proper bootstrap state from the start |
| Update consent in only one tab | Other tabs retain independent state | Sync decisions through app mechanisms |
| Call `clearUser` instead of revoking | Clearing identity does not stop collection | Call consent API and clear contexts separately |
| Lower sampling to mitigate sensitive fields | Sampled sessions still carry full payloads | Fix schema/masking before tuning volume |
| Test filters with real customer data | Testing itself becomes an unintended leak | Use synthetic sentinels and positive controls |
| Inspect Replay while ignoring events | URLs, actions, and context may still leak | Audit both recordings and event metadata |

For errors, overly broad scrubbing like the lab snippet discards useful stacks; overly narrow scrubbing misses dynamic inputs. Design messages without user data, retain only actionable error classes/context, and verify across concrete failure scenarios.

For custom context, a top-level key allowlist fails if retained keys hold arbitrary nested objects. Validate types, allowed value sets, and nesting depth. Whenever enabling GraphQL, WebSocket, tracing, or plugins, treat it as a data-scope change requiring fresh review.

## 13. Deployment and Verification Record

A complete record includes:

```text
SDK version / application / env / service:
Consent decision source and bootstrap state:
Handling across reload, SPA navigation, and multiple tabs:
Default privacy level and DOM overrides:
Allowed regions and investigation rationale:
Retained URLs / action names / errors / custom context:
Fields or features outside current filter scope:
Positive controls and synthetic sentinel list:
Evidence of Replay masking and metadata scrubbing:
Observed results pre-consent / post-grant / post-revocation:
Actual sampling, retention, and access permissions:
Owner and runbook if unintended data is detected:
```

Verification is complete when you prove useful diagnostics remain observable while restricted content stays out of the active collection paths. That keeps RUM and Replay effective for debugging latency and errors while making collected scope, timing boundaries, and residual limitations explicit.
