# Initializing the Browser RUM SDK and Selecting a Properly Scoped Client Token

Browser Real User Monitoring (RUM) collects experience telemetry from the browser: views, resources, errors, and configured user activities. For data to arrive at the right destination and carry operational meaning, you must select the right RUM application, client token, Datadog site, and environment identifiers before calling the SDK.

This lesson belongs to the **RUM and Session Replay** chapter, walking through Browser RUM SDK initialization in a web application, distinguishing credential types, and verifying setup in staging. Session Replay is treated as a separate configuration option that must be enabled intentionally. All IDs, tokens, URLs, rates, and application names in this lesson are placeholders or lab examples; they are not real credentials, and no deployment actions are executed here.

## 1. Map the Data Path Correctly

```mermaid
flowchart LR
    A[Web app in browser] --> B[Browser RUM SDK]
    B -->|Client token and application ID| C[Intake at selected Datadog site]
    C --> D[RUM application in matching organization]
    A --> E[Application backend]
    E --> F[APM if instrumented]
```

The SDK runs on the end-user side, so configuration bundled or downloaded to the browser can be inspected with browser developer tools. A client token is intended for telemetry ingestion from this type of client; its role differs from an API key or application key used in trusted environments.

The backend does not automatically produce traces simply because the frontend enables RUM. Nor does Replay automatically capture a complete copy of every browser activity. Initializing RUM establishes the baseline for collecting properly scoped data; links and additional capabilities must be configured and verified independently.

## 2. Distinguish Commonly Confused Values

| Value | Role | What to avoid |
| --- | --- | --- |
| `clientToken` | Allows the client to send telemetry to Datadog via supported intake | Replacing it with an API/application key |
| `applicationId` | Selects the RUM application receiving the data | Using an ID from another application or organization |
| `site` | Selects the appropriate Datadog site/intake | Inferring the site from where the user visits the site |
| `service` | Identifies the frontend service | Randomly changing names per browser |
| `env` | Separates staging/production and other environments | Treating tags as a security boundary |
| `version` | Identifies the frontend release | Using the same value for every release |

Datadog requires a client token for end-user-facing applications; API keys must not be used to send from browsers because they would be exposed on the client. Client tokens belong to an organization and are managed under Client Tokens. [Datadog: API, Application Keys, and Client Tokens](https://docs.datadoghq.com/account_management/api-app-keys/#client-tokens).

`applicationId` is an identifier, not a secret. Naming an environment variable "secret" does not make a value already present in the browser bundle confidential to anyone loading the app.

## 3. Scope Client Token Management

Select tokens according to the organization and management workflow of the application. You can separate tokens per application or environment to clarify ownership, track usage, and revoke tokens cleanly. This is a governance choice; it does not by itself enforce that a token can only send from one domain or only be used for one `env`.

Example of a custom inventory entry:

```text
Management name: checkout-web-staging-rum
Owner: frontend-platform
Datadog organization/site: confirmed
RUM application: checkout-web-staging
Where config is distributed: staging frontend
Other apps using this token: checked
Rotation procedure and post-change verification: documented
```

Token names help operators but are not a policy engine. Do not assume a token labeled "production" will be rejected by the SDK if someone sets `env:staging`.

If stricter data boundaries or access controls are needed, design them using supported organizational, product, and permission mechanisms, and verify them in practice. Never rely on client-sent tags as authorization evidence or a substitute for data access policies.

## 4. Verify the RUM Application and Site Before Copying the Snippet

Open the correct organization/site, select the corresponding web RUM application, and retrieve configuration from its setup page. If staging uses a separate application, verify both ID and token; if sharing an application with another env, document the intent and filtering approach.

Datadog sites are independent of one another. For instance, US1 uses the `datadoghq.com` parameter and EU1 uses `datadoghq.eu`; `site` must match the organization holding the RUM application, not the user's geographic location or the website hostname. [Datadog: Getting Started with Datadog Sites](https://docs.datadoghq.com/getting_started/site/).

Do not prepend `https://app.` to `site` just because that is the UI URL. Use the exact site parameter specified in documentation; `applicationId` and `clientToken` must be verified against the same site/organization.

A website serving users in multiple countries does not automatically need to change `site` per request. Which site stores and ingests telemetry is an organizational configuration decision, not something derived from client IP in the init snippet.

## 5. Choose How to Deliver the SDK to the Browser

The Browser SDK can be integrated via package manager or CDN snippet following Datadog instructions. Pick one primary delivery path and control versions. Do not install the package while also loading a CDN tag for the same application without an explicit design.

For bundled applications, the `@datadog/browser-rum` package typically helps manage dependencies and bootstrap alongside application code. Example preparation command in an app repository:

```bash
npm install @datadog/browser-rum
```

This command is only an example and is not executed here. Pick a compatible version, maintain your lockfile, and review upgrades rather than treating an unversioned install command as a long-term deployment contract.

With async CDN loading, initialize through the ready mechanism provided by the snippet; sync CDN loading has different load characteristics. Late initialization can miss early page activity, so balance measurement needs with consent and performance. [Datadog: Browser Monitoring Client-Side Setup](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/setup/client/).

Do not copy snippets meant for mobile, Electron, or server-side injection and treat them as standard Browser SDK configuration. Each runtime has different lifecycles and options.

## 6. A Staging Configuration That Is Easy to Verify

The example below is for a browser bootstrap in a lab application using a current SDK supporting these options. Replace placeholders with confirmed values; never deploy placeholders directly.

```javascript
import { datadogRum } from '@datadog/browser-rum';

datadogRum.init({
  applicationId: '<STAGING_RUM_APPLICATION_ID>',
  clientToken: '<ORGANIZATION_CLIENT_TOKEN>',
  site: 'datadoghq.com', // US1 example; replace with actual site.

  service: 'checkout-web',
  env: 'staging',
  version: '2026.11.29.1',

  trackingConsent: 'not-granted',
  sessionSampleRate: 100,
  sessionReplaySampleRate: 0,
  defaultPrivacyLevel: 'mask',

  trackResources: true,
  trackLongTasks: true,
  trackUserInteractions: false,
  trackAnonymousUser: false,
});
```

This example prioritizes baseline RUM verification on synthetic lab data: collecting resources and long tasks appropriately, without yet auto-collecting click actions, recording Replay, or enabling long-lived anonymous user tracking. Do not treat these choices as a mandatory standard configuration for every website.

Option names, types, and defaults depend on the SDK version. Check the API reference for the installed version before applying; an option documented for a newer version may not exist in an older release. [Datadog: RumInitConfiguration](https://datadoghq.dev/browser-sdk/interfaces/_datadog_browser-rum.RumInitConfiguration.html).

`sessionSampleRate: 100` is solely for small lab setups to simplify verification once appropriate consent is granted. Production requires its own sampling rate, budget, and coverage design.

## 7. Consent Must Come from a Real Application Decision

In the example, the initial state is `not-granted`. Once the application's consent mechanism provides an allow decision, update it:

```javascript
// Call only from an actual consent decision confirmed by the application.
datadogRum.setTrackingConsent('granted');

// When the decision changes to disallow tracking:
datadogRum.setTrackingConsent('not-granted');
```

These two calls demonstrate two states at two points in time, not statements to execute back-to-back. Never add a timer that flips consent to granted simply because enough time passed or the user has not chosen yet.

The Datadog SDK accepts consent at init or via `setTrackingConsent()`. This state is not automatically persisted or synchronized across all page loads and tabs according to application rules; the application must supply the right state throughout the corresponding lifecycle. [Datadog: User Tracking Consent](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/advanced_configuration/#user-tracking-consent).

RUM does not decide website consent policy on its own. Wire it into the existing mechanism, test both granting and revoking consent, and document the effect on received data. Seeing zero events prior to `granted` can be expected behavior rather than a token failure.

## 8. Initialize Once at Client Bootstrap

Place `init` at a single point with clear ownership: the browser entry point or a dedicated observability module invoked once. Avoid placing it directly inside component renders that run repeatedly, per-route router hooks, or multiple overlapping tag manager rules.

With server-side rendering, keep `init` at the framework's client boundary. Never run SDK bootstrap as a backend task per HTTP request, rely on `window` on the server, or expose server API/application keys in public configuration.

An application guard can prevent duplicate calls within the same module, but it does not automatically handle hot reload, micro frontends, or two SDK copies loaded together. Inspect the actual source from packages, CDNs, or tag managers along with console messages.

Do not rely on silent options during multiple-init warnings to mask unclear ownership. If duplicate events appear or the first configuration wins, know which call initialized first. Verification must confirm the effective configuration in the browser, not just the latest commit in the repository.

## 9. Keep Runtime Config and Build Config Consistent

`applicationId`, `clientToken`, `site`, and env/service/version can come from build-time or browser-readable runtime config. Both approaches require validation and clear environment mapping.

Example management table:

| Web build | RUM application | `env` | Version |
| --- | --- | --- | --- |
| Staging | Confirmed staging ID | staging | Release under test |
| Production | Designated production ID | production | Active production release |
| Preview/lab | Disabled or dedicated test app | preview/lab | Corresponding build |

If a production build is reused on staging, values baked in at build time may not change with hostname. If runtime config is cached, stale versions may keep sending with old tokens or applications.

Do not parse ambiguous URL substrings to pick an ID arbitrarily. A hostname gate can control where the app's bootstrap runs in managed scopes, but a client-side gate is neither a token security boundary nor a blocker against external submissions.

Validate missing or invalid config explicitly: skipping initialization and reporting an appropriate diagnostic can be safer than silently falling back to production. Never print real credentials in error messages.

## 10. RUM Sampling and Replay Sampling Do Not Share the Same Denominator

`sessionSampleRate` controls the percentage of RUM sessions selected. `sessionReplaySampleRate` applies within those RUM-sampled sessions according to SDK mechanics. Setting both explicitly helps control volume and cost. [Datadog: Browser Sampling](https://docs.datadoghq.com/real_user_monitoring/guide/sampling-browser-plans/).

Idealized example: with 10,000 eligible sessions, 20% RUM sampling and 10% Replay sampling within that subset yields an expectation of roughly 2,000 RUM sessions and roughly 200 Replay-eligible sessions. This is a statistical expectation, not an exact promise per window; actual recordings also depend on consent, SDK behavior, and runtime conditions.

Never call `init` twice to switch a session from staging to production or to force a browser into sampling. Session rules and configuration must follow supported APIs. When checking rates, inspect a sufficient sample size rather than judging from a few page reloads.

RUM sample rates are separate from backend trace sampling. Enabling 100% RUM does not guarantee every APM trace is retained, and setting Replay to 0 does not disable all RUM telemetry.

## 11. Enabling Replay Is a Separate Decision

In the lab config, `sessionReplaySampleRate: 0` keeps Replay outside initial verification. When enabling it, set an explicit rate and review privacy rules, allowed pages, DOM contents, and SDK version behavior.

Current SDKs can automatically start recording eligible sessions according to configuration; do not assume every version still requires calling `startSessionReplayRecording()` manually. If manual start is needed, use the options/APIs documented for the installed version. [Datadog: Browser SDK Upgrade Guide](https://docs.datadoghq.com/real_user_monitoring/guide/browser-sdk-upgrade/).

A RUM config successfully sending views and errors does not prove Replay is running or masking properly. Run a separate verification on synthetic test data before expanding scope.

Do not set production Replay sampling to 100% just to troubleshoot why one session did not appear. First check application match, consent, sampling rate, recording conditions, CSP/network rules, and compatibility.

## 12. Privacy Masking Does Not Replace Field-Level Governance

`defaultPrivacyLevel: 'mask'` controls Replay privacy via supported SDK mechanisms; Datadog provides levels and overrides for specific elements. Content masked at the SDK is not sent in raw form for those masked elements. [Datadog: Session Replay Privacy Options](https://docs.datadoghq.com/session_replay/browser/privacy_options/).

Do not assume this option hides every URL, action name, error message, user context, or custom RUM field. If the app puts tokens in query strings or logs form values in errors, sanitize those data sources directly.

Use fake data to inspect URLs, view names, resources, errors, actions, and Replay if enabled. Keep action names stable and never use verbatim personal data as names. Do not apply `allow` across an entire page just to make Replay easier to read without reviewing its contents.

Browser visibility of the client token is inherent to how client tokens work; customer data inside telemetry is a separate concern requiring minimization. Do not conflate the two when reviewing configuration.

## 13. Scope Collection to Operational Needs

Start with a few key journeys and questions: where are pages slow, which JavaScript errors impact checkout, which backend resources are slow? Then select features and data volume sufficient to answer them.

`trackResources`, long tasks, user interactions, custom actions, and global/user context pull from different sources. When enabling more, document the reason, expected fields, and verification method. Do not collect full headers, bodies, or user profiles merely because an SDK offers an option.

If using `beforeSend` or filtering/redaction callbacks, check which fields are editable and which event types may be discarded in your exact SDK version. Do not treat one callback as a guarantee that all telemetry and Replay pass through the same filter path.

Prefer explicit settings over implicit defaults for critical options like sampling and Replay. After major SDK upgrades, read migration notes to anticipate increases, drops, or behavior changes in telemetry.

## 14. `allowedTracingUrls` Does Not Restrict the Client Token

When linking Fetch/XHR resources to backend APM traces, `allowedTracingUrls` selects first-party URLs where tracing context is injected according to configuration. It is not an allowlist of websites permitted to use the client token, and it does not change where RUM sends intake traffic.

Include only backends your organization controls or coordinates with, alongside compatible CORS and tracing setup. Do not match every URL to send tracing headers to arbitrary third parties. The backend must still run APM and accept compatible trace propagation. [Datadog: Connect RUM and Traces](https://docs.datadoghq.com/real_user_monitoring/connect_rum_and_traces/).

A RUM resource can be collected even without an APM link. Conversely, enabling propagation without retained backend traces leaves links missing. Verify sample requests individually rather than assuming one init flag completes end-to-end correlation.

This initialization lesson can defer APM correlation to a later step. Avoid mixing multiple CORS/header changes with token fixes before isolating intake errors from tracing errors.

## 15. CSP, Network, and Browser Policies Form Another Layer

The browser must be able to download required SDK scripts/chunks and send payloads to the site-matching intake endpoint. CSP, corporate proxies, tracker-blocking extensions, or network policies can block loading or ingestion even when IDs and tokens are correct.

Inspect the browser console and network requests during testing. Distinguish JavaScript load failures, CSP violations, blocked requests, intake error responses, and absent requests caused by consent or sampling. Never jump from "no data visible" straight to "wrong token."

For CSP, use the exact endpoint, script, and worker directives matching your SDK version, site, and installation method. Do not open wide domain wildcards or disable CSP just to pass verification quickly. SDK upgrades can change required endpoints or chunks; check current documentation.

API backend CORS and egress to Datadog intake are two separate paths. Opening API CORS does not fix intake failures, and rotating a client token does not fix a backend response missing tracing headers.

## 16. Sessions, Cookies, and Multiple Tabs Require Separate Verification

One session does not necessarily equal one page load or one unique user. Browser policies, tabs, consent, cookie/storage behavior, and SDK options all shape session lifecycle. Never use a RUM session ID as an authentication identity.

If a website spans subdomains or embedded pages, define session continuity requirements and pick supported settings. Overly broad session sharing can leak across unintended app boundaries; browser cookie blocking can also alter session counts relative to expectations.

Verify on representative browsers and modes matching real users. A tracker-blocking extension on a developer workstation does not prove production lacks data identically; conversely, a clean browser does not cover all real-world conditions.

If setting user context, use permitted identifiers and minimal fields. Clear or update context on logout or account switch via the proper API so subsequent users on shared devices do not inherit the previous user's context.

## 17. End-to-End Verification from Browser to RUM Application

An ordered verification checklist:

1. Confirm the active web build/hostname, build version, and served runtime config.
2. Verify only one SDK `init` path takes effect.
3. Confirm consent and sampling state for the test session per lab goals.
4. Check console and network tabs to confirm whether the SDK loaded and sent requests or hit specific errors.
5. Open the exact Datadog organization, site, RUM application, and time window.
6. Locate the test view, resource, or error, verifying `env`, `service`, `version`, and minimized URLs.
7. If Replay is enabled in a separate test, verify recording and masking using synthetic test data.

An HTTP success response from intake proves transport connectivity, not that metadata and payloads match contract. Events appearing in the wrong application also fail verification.

Record links and timestamps instead of pasting real tokens into screenshots or tickets. Use a non-sensitive lab marker to identify releases rather than embedding private data in URLs for search convenience.

## 18. Common Issue Diagnostic Table

| Symptom | Check first | Avoid doing |
| --- | --- | --- |
| No intake requests | Consent, sampling, SDK load/init, and browser blocking | Rotating tokens at random |
| Intake returns errors | Site, token/application match, response details, and effective config | Swapping in an API key |
| Data lands in wrong app/env | Build/runtime mapping, cache, IDs, and tags | Fixing UI filters while ignoring source |
| Duplicate events or stale config | NPM/CDN/tag manager and multiple init calls | Suppressing all diagnostics |
| RUM exists but Replay is missing | Replay sampling, recording state, CSP, and consent | Enabling 100% Replay in production to test |
| RUM resource lacks APM link | `allowedTracingUrls`, backend tracing/CORS, and sampling | Treating client token as backend tracing auth |
| Consent revoked yet new tab tracks | How app stores and re-applies consent across pages/tabs | Assuming SDK syncs everywhere automatically |

Change one variable at a time with a clear hypothesis and re-verify. Changing site, token, SDK, CSP, and sampling simultaneously may make data appear without revealing which setting was broken before.

Failure to see data in the UI can also stem from permissions or time range selection, not solely the browser. Check both the sender and query destination independently before broadening credentials.

## 19. Plan Token Rotation Carefully

Because client tokens live in browser code or config, older versions can persist in caches or open tabs. When rotating a token, identify all applications using it, how the update propagates, and when old sources are expected to stop.

A sound governance flow is to issue a replacement token in the same organization, update application config, roll out incrementally, verify telemetry lands in the right app/site, and monitor residual traffic using the old token. Only then revoke the old token per team policy with sufficient evidence and authority.

If a token is shared, revoking it can cut off multiple applications simultaneously. This is why an ownership and usage inventory matters far more than an attractive token name. Do not delete an old token merely because one test tab already reported with the new one.

Revoking a token does not fix historical telemetry sent to the wrong application or env. Assess impacted data and handle filtering or remediation separately using available product features and permissions.

## 20. Release to Production with a Reviewed Configuration

Moving from lab to production requires a reviewable final configuration sheet: application/site/token reference, service/env/version, consent wiring, event types, sampling, Replay/privacy, CSP, and owner. Do not carry lab's 100% sampling into production out of habit.

Roll out progressively while monitoring both site experience and ingested telemetry. The SDK is a frontend dependency: bootstrap failures, CSP breaks, or bundle issues must be tracked like any software change.

Retain the ability to disable collection or roll back configuration through your organization's release mechanisms. Do not treat an absence of error events as proof of a healthy rollout if collector or browser configuration has not been verified.

After upgrading the SDK, changing framework bootstrap, switching between CDN and package installs, or modifying a consent manager, re-run key verification checks. Valid scope today does not guarantee tomorrow's bundle build preserves the same mapping.

## 21. Lab Exercise with a Lab Web Application

Prepare a test RUM application, a client token in the right organization/site, and a website containing only fake data. No API or application key is needed in the browser. Perform all installations, edits, and data submissions strictly within authorized repositories and environments.

### Step 1: Build the Mapping Table

Record the website, RUM app ID, site parameter, token owner/reference, env/service/version, and config delivery method. Confirm no backend keys appear in public variables or bundles.

### Step 2: Install a Single SDK Path

Choose package or CDN according to the app. Place `init` in client bootstrap, set Replay to 0, and configure consent per the test mechanism. Keep dependency versions reproducible.

### Step 3: Test Consent and Transport Path

In the non-granted state, verify collection behavior per SDK rules. Grant consent via the lab flow, then open a view, load a resource, and trigger a non-sensitive test error if prepared. Record the timestamp and version.

### Step 4: Inspect Data in Datadog

Locate the matching application, site, and env. Compare URLs, resources, errors, and metadata against contract. Record missing signals and unconfirmed causes; inspect diagnostics before altering tokens.

### Step 5: Test a Scope Change

Use an alternate staging mapping or new version per lab design. Confirm data routes to the right destination without needing multiple `init` calls on the same page. Never send test events to production just to verify a token.

### Step 6: Wrap Up

Stop test traffic, remove unnecessary debug/custom context, and keep the final configuration for review. If Replay was tested separately, verify masking on fake data and restore the agreed sampling rate. Never delete shared tokens during lab cleanup without checking dependencies.

## 22. Browser RUM Initialization Handover Template

```text
Application:
  Website/hostname, frontend service, framework, and client bootstrap:
  SDK version, NPM/CDN method, and dependency management location:

Data destination:
  Datadog organization/site and site parameter:
  RUM application ID/name:
  Client token owner/reference and other apps sharing it:

Scope:
  Build or runtime env/version mapping:
  Consent source, grant/revoke flow, and page/tab reloads:
  Session sample, Replay sample, and privacy settings:
  Permitted event types, context/URL/action data:

Transport and correlation:
  CSP/network, browser policies, and diagnostics:
  APM allowedTracingUrls if in separate scope:

Verification:
  Single init, test events, timestamps, and correct application:
  Metadata, sensitive data check, and unverified items:

Operations:
  Owner, budget, rotation plan, and kill-switch/rollback mechanism:
```

Proper initialization means the browser uses the right token type, sends to the right application and site, and collects an explicitly chosen data scope. Env, service, and version make telemetry readable; consent, sampling, and privacy determine what gets captured. Once those foundations are verified independently, RUM provides a reliable basis for connecting backend traces and enabling Session Replay as needed.
