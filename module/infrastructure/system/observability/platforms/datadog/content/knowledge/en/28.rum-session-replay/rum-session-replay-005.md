# Frontend Error Collection and Source Maps

A stack trace such as `at n (app.a1b2.js:1:18204)` confirms an error occurred, yet offers little clue as to which file needs fixing. To investigate effectively, an application must capture errors with stacks, attach accurate session and release context, and then use source maps matching the running bundle to map transformed positions back to original source code.

Within the RUM and Session Replay chapter of the Datadog module, this lesson builds the flow from a JavaScript error to a usable source location. It covers automatic errors, handled errors, relationships with RUM and Error Tracking, two source map matching methods, and post-build verification. Service names, domains, and versions below are lab examples.

## 1. Two Independent Pipelines That Must Connect

```mermaid
flowchart LR
    C[Application source code] --> B[Build and minify]
    B --> J[Deployed JavaScript]
    B --> M[Source maps]
    J --> E[Error in browser]
    E --> R[Browser SDK captures error and context]
    R --> D[Datadog RUM / Error Tracking]
    M --> U[Upload artifacts for exact build]
    U --> D
    D --> S[Stack with source locations for investigation]
```

Two paths must both work:

1. **Telemetry path:** browser → Browser SDK → Datadog.
2. **Artifact path:** build system → source maps and metadata/Debug ID → Datadog.

Successfully uploading source maps does not prove the browser is sending errors. Nor does seeing an error event prove the source map matches the failing JavaScript file.

Example:

```text
Error event received
+ has minified stack
+ matching source map for bundle and pairing method
→ basis exists to unminify stack locations

No error event yet
+ many source maps uploaded
→ still no errors to investigate
```

When troubleshooting the pipeline, verify each path independently before checking where they join.

## 2. Identify the Error Types to Observe

### 2.1. Browser SDK Error Sources

Datadog distinguishes sources such as `source` for unhandled exceptions/promise rejections, `custom` for `addError()`, `console` for `console.error()`, `report` for ReportingObserver, and `agent` for SDK errors. [Collecting Browser Errors](https://docs.datadoghq.com/error_tracking/frontend/collecting_browser_errors/).

| Case | Example | Approach |
| --- | --- | --- |
| Unhandled exception | Handler accesses a property of `undefined` | Verify automatic SDK collection |
| Unhandled promise rejection | Promise rejects with no rejection handler | Inspect event source and stack |
| Caught exception | `catch` switches to fallback UI | Report manually if observability is needed |
| Framework-caught render error | Error boundary prevents full app crash | Instrument the framework handler |
| HTTP failure | Request returns 503 | Inspect resource and decide whether to emit an app error |
| Expected business failure | User omits a required field | Avoid treating every case as a system exception |

Agree on what constitutes an actionable error. If every expected validation check throws the same severe exception, telemetry floods with noise and masks real bugs.

### 2.2. Exceptions and Promise Rejections Are Not One Browser Mechanism

Synchronous JavaScript fires `error` events; an unhandled promise rejection triggers `unhandledrejection`. Catching an error in code changes whether it reaches global listeners. [MDN: Window error](https://developer.mozilla.org/en-US/docs/Web/API/Window/error_event), [MDN: unhandledrejection](https://developer.mozilla.org/en-US/docs/Web/API/Window/unhandledrejection_event).

Do not add your own global listener just to duplicate errors the SDK already observes. Doing so can record a single fault multiple times. Only add instrumentation where a concrete gap has been identified.

### 2.3. RUM Error Events Differ from Error Tracking Issues

RUM preserves error context within a user journey. Error Tracking processes and groups eligible errors into issues. Under current documentation, `source`, `custom`, `report`, and `console` errors with stacks can be processed by Error Tracking; not every event type or browser extension error becomes an issue. [Browser Error Tracking](https://docs.datadoghq.com/error_tracking/frontend/browser/).

Therefore:

```text
No issue visible
≠ SDK definitely failed to send an event

Error event visible
≠ all issue-grouping conditions are satisfied
```

When investigating, check the error source, stack, scope, data policies, and product view. Do not tweak source maps when the actual problem is a missing stack or an uncollected event.

## 3. Collect Errors with Clear Application and Release Identity

### 3.1. Initialize the Browser SDK Early in the Right Scope

Example of a Vite lab app with a version-pinned `@datadog/browser-rum` dependency:

```javascript
import { datadogRum } from '@datadog/browser-rum';

const releaseVersion = import.meta.env.VITE_APP_VERSION;

datadogRum.init({
  applicationId: '<APPLICATION_ID>',
  clientToken: '<CLIENT_TOKEN>',
  site: '<DATADOG_SITE>',

  service: 'storefront-web',
  env: 'lab',
  version: releaseVersion,

  sessionSampleRate: 100,
  sessionReplaySampleRate: 0,
  trackResources: true,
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

Substitute the correct lab application, site, and client token. Wire the preference helper to the app's real consent flow. Events occurring before SDK initialization or before consent is granted may not be captured. [Browser Client-Side Setup](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/setup/client/), [Browser Advanced Configuration](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/advanced_configuration/).

Setting `sessionReplaySampleRate: 0` does not disable RUM error collection. Source maps also do not require Session Replay to unminify a valid stack.

The 100% rate here supports lab verification. For production use, choose sampling based on traffic and goals while understanding which sessions may be omitted.

### 3.2. Use a Build-Managed Release ID

Example:

```text
service = storefront-web
env     = lab
version = web-2026.11.29-build1042
```

Use the same release ID across every step referencing that build. Never use `"latest"` as a shared identifier across distinct bundles when source code attribution matters.

Vite substitutes `import.meta.env` variables at build time; variables prefixed with `VITE_` are embedded into client code. Thus `VITE_APP_VERSION` works well for public build metadata, but never place an upload API key inside a `VITE_` variable. [Vite: Env Variables and Modes](https://vite.dev/guide/env-and-mode).

For the lab, verify the release ID is non-empty before building. Never let code fall back silently to `unknown` while uploading source maps under a different version string.

### 3.3. Separate Client Tokens from Upload Credentials

The browser uses a client token for the SDK. CI uses artifact upload credentials stored in the CI secret manager. Never embed an API key or administrative application key in frontend code.

If you also use the Browser Logs SDK, its setup is a separate collection path that can operate independently from RUM. Do not assume enabling RUM automatically collects all browser logs. [Browser Log Collection](https://docs.datadoghq.com/logs/log_collection/javascript/).

Keep `service` and `version` consistent across telemetry sources you intend to correlate. Each source still carries its own sampling, routing, and limits.

## 4. Report Handled Errors Without Losing the Original Stack

### 4.1. Prefer Passing the Error Object

Example cart calculation in application code:

```javascript
import { datadogRum } from '@datadog/browser-rum';

export function calculateCartTotal(items) {
  if (!Array.isArray(items)) {
    throw new TypeError('Cart items must be an array');
  }

  return items.reduce(
    (total, item) => total + item.unitPrice * item.quantity,
    0
  );
}

export function calculateCartForDisplay(items) {
  try {
    return {
      ok: true,
      total: calculateCartTotal(items),
    };
  } catch (caught) {
    const error = caught instanceof Error
      ? caught
      : new Error('Unexpected cart calculation failure');

    datadogRum.addError(error, {
      feature: 'cart',
      operation: 'calculate_total',
      recovery: 'fallback',
    });

    return {
      ok: false,
      total: null,
    };
  }
}
```

`addError(error, context)` reports caught errors with structured context. In the example, fallback UI state is still returned; telemetry does not replace recovery logic. [Manual Error Collection](https://docs.datadoghq.com/error_tracking/frontend/collecting_browser_errors/).

An `Error` instance preserves name, message, and stack when available in the runtime. Passing only a string can drop evidence of where the original error was thrown. [MDN: Error](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Global_Objects/Error).

Compare:

```javascript
// Preserves original object and stack when an Error is available.
datadogRum.addError(caughtError, {
  operation: 'calculate_total',
});

// Generic message only; may lack a useful origin stack.
datadogRum.addError('Cart failed');
```

If a thrown value is not an `Error`, wrapping it at the `catch` site yields a stack pointing only to the reporting line. Do not pretend it preserves the original throw site's stack. Standardize throwing real `Error` instances across code you control.

### 4.2. Keep Context Bounded and Purposeful

Appropriate attributes in this example:

| Attribute | Illustrative value | Benefit |
| --- | --- | --- |
| `feature` | `cart` | Scope the functional area |
| `operation` | `calculate_total` | Identify the work in progress |
| `recovery` | `fallback` | Show whether recovery ran |
| `payment_provider` | A normalized provider name | Investigate integration branch if relevant |
| `http_status` | 503 | Response status context when available |

Avoid dumping entire carts, emails, tokens, or response bodies into context simply for convenience. Error messages containing IDs or constantly changing values also degrade readability and grouping.

A stable message like `Cart summary request failed` paired with bounded fields is far more useful than a concatenated string holding full URLs, user names, and payloads.

### 4.3. Designate a Single Owner for Error Reporting

An error can travel through several layers:

```text
HTTP client
→ frontend service
→ component
→ global handler
```

If every layer reports and rethrows, event counts multiply for a single failure. Establish a clear convention:

- Whichever layer handles the error decides whether to report it.
- Layers that simply propagate errors do not emit extra reports by default.
- Business context is attached where the operation is understood.
- Avoid combining `console.error`, `addError`, and rethrow for the same collection purpose.

Do not rely purely on message deduplication to merge events, because two distinct code locations can share the same error message.

## 5. Distinguish HTTP Failures from JavaScript Errors

### 5.1. Fetch Does Not Reject on Every Error Status

`fetch()` resolves normally with a `Response` for HTTP 404 or 503; check `response.ok` or `response.status` if the app should treat those as failures. Rejections cover conditions like network failures. [MDN: Using Fetch](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API/Using_Fetch).

Modern Browser RUM SDK versions do not automatically turn every failed Fetch/XHR into a RUM error; the request is still captured as a resource with its status code. If an application-level error event is needed, report it intentionally. [Browser SDK Upgrade: RUM Errors](https://docs.datadoghq.com/real_user_monitoring/guide/browser-sdk-upgrade/).

Example:

```javascript
import { datadogRum } from '@datadog/browser-rum';

export async function loadCartSummary() {
  try {
    const response = await fetch('/api/cart/summary');

    if (!response.ok) {
      const error = new Error('Cart summary request failed');
      error.name = 'CartSummaryHttpError';

      datadogRum.addError(error, {
        feature: 'cart',
        operation: 'load_summary',
        http_status: response.status,
      });

      return { ok: false };
    }

    return {
      ok: true,
      value: await response.json(),
    };
  } catch (caught) {
    const error = caught instanceof Error
      ? caught
      : new Error('Cart summary could not be loaded');

    datadogRum.addError(error, {
      feature: 'cart',
      operation: 'load_summary',
    });

    return { ok: false };
  }
}
```

This intentionally reports failures of a critical task. It does not dictate throwing errors for every status on every endpoint; align with app semantics—for instance, a 404 might be an expected state.

The stack of `CartSummaryHttpError` pinpoints where the frontend detected the failure. It does not contain the backend stack behind the 503. To investigate the backend, use request correlation/APM or server logs.

### 5.2. Do Not Collapse Distinct Signals into One Bucket

A custom error event and the resource event for the same request offer two views of the failure. They are not necessarily "duplicate collection"; simply avoid adding them together as two failed users or two broken transactions.

Similarly, a string-based `console.error` may lack a useful stack. Source maps cannot reconstruct original source locations if telemetry provides no stack frames to map.

## 6. Frameworks Can Catch Errors Before Global Handlers

### 6.1. React Error Boundaries Are an Instrumentation Point

A React Error Boundary catches render errors in its subtree and displays a fallback. It does not catch every error class, such as all event handlers, asynchronous callbacks, or errors inside the boundary itself. [React: Catching Rendering Errors](https://react.dev/reference/react/Component#catching-rendering-errors-with-an-error-boundary).

If the app already uses a boundary, add error reporting in its lifecycle hook:

```javascript
componentDidCatch(error, info) {
  datadogRum.addError(error, {
    feature: 'cart',
    recovery: 'error_boundary',
    react_component_stack: info.componentStack,
  });
}
```

This adds reporting to an existing boundary rather than showing a full component. It keeps the original `Error` for the JavaScript stack and includes the component stack in context for triage. Do not assume arbitrary strings inside context are unminified identically to `error.stack`.

Datadog documents specific guidance for instrumenting boundaries, including component stacks and causes. Pick the pattern suited to your SDK and framework rather than layering multiple redundant handlers. [React Error Boundaries in Datadog](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/collecting_browser_errors/).

### 6.2. Development Environments Differ from Production

In dev mode, frameworks and bundlers may surface extra overlays, serve inline source maps directly, and run separate diagnostic paths. Readable stacks against a dev server do not prove your production bundle source map pipeline works.

Verification must run against a minified build delivered via the intended pipeline and SDK version. Otherwise, learners may believe source map uploads work while the browser is merely executing readable dev code.

## 7. What Source Maps Do and Do Not Do

### 7.1. Mapping Transformed Positions Back to Source Locations

During builds, TypeScript/JSX is transpiled to JavaScript, bundled, and minified. A line in source code no longer maps 1:1 to a line in the deployed file.

A source map records relationships between generated positions and original sources; common fields include `sources`, `names`, `mappings`, and `sourcesContent`. [Source Map Specification ECMA-426](https://tc39.es/ecma426/).

Illustrative example:

```text
Captured stack:
  n (https://static.lab.example.com/assets/cart.a1b2.js:1:18204)

After matching source map:
  calculateCartTotal (src/cart/calculateTotal.ts:42:11)
```

The function name and line number above illustrate the goal, not a real map. During practice, verify the resolved location against the source code of that exact build.

### 7.2. Source Maps Do Not Contain Full Runtime State

Maps do not recover:

- Variable values at the moment of failure.
- Uncaptured requests or responses.
- Unsent sessions.
- Exact source code if the map came from a different build.
- Backend root causes from a frontend stack alone.
- Pre-error interaction history if no matching telemetry exists.

To know which arguments broke a function, rely on controlled application context or reproduce with test data. Never dump all runtime state into telemetry to compensate for missing investigation workflows.

### 7.3. Source and Bundle Must Come from the Exact Same Artifact

Building twice from the same commit can emit different outputs if dependencies, environment variables, plugins, or settings differ. Grabbing a source map from a "nearly identical" build is insufficient.

Operational principle:

```text
Build once
→ keep bundle and source map together
→ apply required transformations in fixed order
→ upload and deploy that exact artifact set
```

If you rebuild after uploading, treat the result as a brand-new artifact and re-verify. Do not rely on similar-looking filename hashes as sole proof of identity.

## 8. Generating Source Maps During the Build

### 8.1. Vite Example with Separate Source Maps

```javascript
// vite.config.js
import { defineConfig } from 'vite';

export default defineConfig({
  build: {
    sourcemap: 'hidden',
  },
});
```

Vite supports `true`, `inline`, and `hidden`. `hidden` emits separate `.map` files without appending the sourceMappingURL comment to the bundle as standard mode does. [Vite build.sourcemap](https://vite.dev/config/build-options#build-sourcemap).

This does not by itself stop a web server from serving `.map` files. Deploying the entire `dist` folder to a public CDN still exposes maps publicly. To keep maps off public origins, structure packaging/deployment steps after retaining the artifacts needed for upload.

Never inject upload API keys into frontend variable replacements. Build secrets belong strictly to the upload step—never inside `define`, RUM context, or served JavaScript files.

### 8.2. Inspect Build Output Before Uploading

Example layout:

```text
dist/
  index.html
  assets/
    index.a1b2.js
    index.a1b2.js.map
    cart.c3d4.js
    cart.c3d4.js.map
```

Confirm that:

1. Maps exist for chunks capable of throwing errors.
2. Maps hold meaningful mapping data.
3. Required source content is included per tooling requirements.
4. Bundles and maps belong to the same build pass.
5. Route-level lazy chunks are not omitted.
6. Output paths match the deployment layout.

Datadog's JavaScript source map guide requires `sourcesContent` inside source maps and enforces artifact size limits. Check current limits for large bundles rather than discovering upload rejections in production. [Upload JavaScript Source Maps](https://docs.datadoghq.com/real_user_monitoring/guide/upload-javascript-source-maps/).

With TypeScript or multi-stage transforms, preserve source map chaining across every tool. Enabling maps only in the initial compiler does not guarantee the final map traces back to original TypeScript files.

## 9. Choose One Source Map Matching Method

Datadog supports Debug ID matching and service/version/path matching. Choose according to SDK, build tooling, and existing setup; never mix parameters from both methods in the same upload invocation.

| Method | Primary linking key | What must remain aligned |
| --- | --- | --- |
| Debug ID | Identifier injected into the matching bundle | SDK transmits ID; uploaded ID/artifact matches deployed bundle |
| Service/version/path | Event identity and bundle URL/path | Service, release version, and delivery path align |

Datadog recommends Debug ID for new setups. Current documentation requires RUM Browser SDK 7.6.0+ or Browser Logs SDK 7.10.0+ for the respective path; build plugins carry their own version requirements. [Source Maps Build Plugin](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/build_plugins/source_maps/).

Service and version metadata remain useful for finding releases and owners even when using Debug IDs. Debug IDs solve artifact linking, not overall operational context.

## 10. Option A: Debug ID in CI

### 10.1. Sequence of Steps

Assuming CI has a pinned, compatible version of `datadog-ci`; the commands below run inside a lab project, not on production user machines.

```bash
export VITE_APP_VERSION=web-2026.11.29-build1042

npm ci
npm run build

datadog-ci sourcemaps inject ./dist/assets

# Regenerate SRI/compression/signatures if your pipeline uses them.
# Do not alter JavaScript contents after the inject step.

datadog-ci sourcemaps upload ./dist/assets --debug-id
```

The upload CLI reads credentials from the CI environment, such as `DD_API_KEY`, with `DD_SITE` targeting the destination site. Secrets are supplied by the CI system—never hard-coded in scripts or printed to logs. [Datadog CI Authentication](https://github.com/DataDog/datadog-ci), [Sourcemaps Command](https://raw.githubusercontent.com/DataDog/datadog-ci/master/packages/base/src/commands/sourcemaps/README.md).

Documentation currently requires `datadog-ci` 5.24.0+ for the Debug ID CLI workflow. Do not pass `--service`, `--release-version`, or `--minified-path-prefix` alongside `--debug-id`. [Upload Source Maps with Debug ID](https://docs.datadoghq.com/real_user_monitoring/guide/upload-javascript-source-maps/).

`inject` modifies bundles and maps in place. Injection must occur before byte-dependent steps like SRI hashes, pre-compression, signing, or checksums; the exact injected JavaScript files used during upload must also be the ones deployed. [Sourcemaps Command Reference](https://raw.githubusercontent.com/DataDog/datadog-ci/master/packages/base/src/commands/sourcemaps/README.md).

Never run `inject` after already publishing bundles to a CDN and only upload the newly injected maps from CI. Browsers would continue running files lacking the required ID.

### 10.2. Build Plugins Are an Alternative to Separate Inject/Upload Commands

For supported bundlers, Datadog build plugins can inject Debug IDs and upload during the build. Example Vite plugin snippet:

```javascript
import { defineConfig } from 'vite';
import { datadogVitePlugin } from '@datadog/vite-plugin';

export default defineConfig({
  build: {
    sourcemap: 'hidden',
  },
  plugins: [
    datadogVitePlugin({
      auth: {
        apiKey: process.env.DATADOG_API_KEY,
        site: 'datadoghq.com',
      },
      sourcemaps: {
        debugId: true,
        upload: true,
        bailOnError: true,
      },
    }),
  ],
});
```

This sample uses the plugin path and does not require the separate CLI pipeline above. Set `site` for your organization and pin a compatible plugin version; Debug ID support in build plugins is documented from 3.3.0+. [Datadog Build Plugins](https://github.com/DataDog/build-plugins).

`bailOnError: true` illustrates a lab policy that fails builds when uploads fail. Organizations may pick a different release policy, provided upload failures remain visible and owned rather than letting "build succeeded" hide missing observability artifacts.

An upload plugin does not replace configuring the bundler to emit source maps. Verify both sides rather than assuming adding the plugin completes everything.

## 11. Option B: Matching by Service, Release Version, and Path

Suitable when a system already uses this pairing path or does not yet meet Debug ID requirements. Artifacts for this option must be built cleanly for this workflow rather than taking Debug-ID-injected bundles and switching paths casually.

### 11.1. Service and Version Must Match Runtime Events

Example runtime event:

```text
service: storefront-web
version: web-2026.11.29-build1042
bundle URL:
  https://static.lab.example.com/assets/cart.c3d4.js
```

When uploading from `dist/assets`:

```bash
datadog-ci sourcemaps upload ./dist/assets \
  --service storefront-web \
  --release-version web-2026.11.29-build1042 \
  --minified-path-prefix https://static.lab.example.com/assets
```

The CLI joins each file's relative path inside the scanned directory with the specified prefix. `service` and `release-version` must match the corresponding runtime events. [Sourcemaps Upload Reference](https://raw.githubusercontent.com/DataDog/datadog-ci/master/packages/base/src/commands/sourcemaps/README.md).

This is an alternative to Debug ID. Never copy both workflows into one job and upload the same artifact set twice without deciding which mechanism you are using.

### 11.2. Root Directory and Prefix Must Be Chosen Together

| Upload directory | Relative file | Prefix | Expected URL |
| --- | --- | --- | --- |
| `dist/assets` | `cart.c3d4.js` | `https://static.lab.example.com/assets` | `https://static.lab.example.com/assets/cart.c3d4.js` |
| `dist` | `assets/cart.c3d4.js` | `https://static.lab.example.com` | Same URL as above |
| `dist` | `assets/cart.c3d4.js` | `https://static.lab.example.com/assets` | Risk of duplicate `assets/assets` segment |

The table illustrates path construction; not every CDN rewrite is obvious from the filesystem. Compare against actual bundle URLs observed in browser stacks or network requests.

If a CDN changes domains or assets use a different base path, revisit prefix rules. A prefix that works on localhost often breaks behind a CDN.

### 11.3. Release Is Not a Reusable Label

Suppose you upload version `build1042` for a bundle, then rebuild altered code under the same version string. You destroy the uniqueness of the matching key.

Datadog notes that re-uploading source maps under the same version does not simply overwrite older uploads cleanly. Maintain immutable release artifacts and bump identifiers whenever build contents change. [Source Map Re-upload Notes](https://docs.datadoghq.com/real_user_monitoring/guide/upload-javascript-source-maps/).

For rollbacks, redeploy the previously saved artifact along with its original metadata. Never stamp a new release version onto a rollback job while serving the older JavaScript binary.

### 11.4. Source Code Context and Repository Links Are a Separate Layer

Resolving file/line numbers, displaying source snippets, and linking into repositories depend on separate configuration conditions. Datadog offers a Source Code Context plugin to attach metadata for inline source display in Error Tracking, while source maps handle position mapping. [Source Code Context](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/build_plugins/source_code_context/).

If a stack already resolves to source files but lacks repository links, inspect Git metadata and code integration rather than concluding the source maps are broken.

## 12. Verify with an Error Inside the Minified Bundle

### 12.1. Do Not Rely Only on Upload Logs

Collect three independent pieces of evidence:

| Evidence | What it proves |
| --- | --- |
| Successful upload job with right artifacts | Artifact pipeline delivered data as configured |
| Error event from the deployed build | Telemetry pipeline works and carries a stack |
| Unminified frame pointing to exact file/location | Both pipelines connected for the test error |

The RUM Debug Symbols page lets you inspect uploaded debug symbols and troubleshoot unmapped stacks. Check it on the Datadog side alongside CI logs. [RUM Debug Symbols](https://docs.datadoghq.com/real_user_monitoring/guide/debug-symbols/).

Running local `find` checks does not prove Datadog received the artifacts. Conversely, seeing a map listed in the UI does not prove it matches the bundle currently executing in the browser.

### 12.2. Trigger a Lab Error from Application Code

Example verification button in a lab environment:

```javascript
import { datadogRum } from '@datadog/browser-rum';

export function triggerLabSourceMapError() {
  try {
    throw new Error('Lab frontend source-map verification');
  } catch (error) {
    datadogRum.addError(error, {
      feature: 'observability_lab',
      operation: 'verify_source_map',
    });
  }
}
```

Bind this function to a test button in the lab app and build via the chosen pipeline. Because the error originates inside bundled application code, its stack contains frames belonging to the artifact being verified.

Typing `throw new Error()` directly in DevTools Console yields frames from manual console evaluation, outside the mapped bundle. That does not verify the application's source map pipeline.

Keep test error messages free of user data. After verification, remove the trigger from non-lab releases per application workflow.

### 12.3. Inspect in RUM / Error Tracking

In the matching application:

1. Select the environment, version, and test time range.
2. Select the Error event type in RUM Explorer.
3. Search for the lab error message.
4. Inspect source, type, message, and original stack.
5. Confirm frames belong to the deployed bundle.
6. Check the unminified result and compare against that artifact's source code.
7. Check the issue in Error Tracking if eligible.
8. Open the linked session/view, resources, or replay if available for additional context.

Example query when corresponding attributes exist:

```text
service:storefront-web env:lab version:web-2026.11.29-build1042
@error.message:"Lab frontend source-map verification"
```

Pick Error in the event type selector rather than searching at Session level and assuming the message is missing. [Search RUM Events](https://docs.datadoghq.com/real_user_monitoring/explorer/search/).

With Debug IDs, confirm matching IDs across the bundle and uploaded artifact using your tooling. With service/version/path, verify exact matches on all three fields rather than relying on similar release names.

## 13. When You Only See "Script error."

A script loaded from a different origin may have error details redacted by the browser. The `crossorigin` attribute and CORS headers on the script host control error visibility, separate from having source maps in Datadog. [MDN: crossorigin](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/crossorigin).

Lab example for a classic script:

```html
<script
  src="https://static.lab.example.com/assets/app.a1b2.js"
  crossorigin="anonymous">
</script>
```

The server or CDN serving the script must return compatible CORS headers, such as allowing the application origin:

```http
Access-Control-Allow-Origin: https://shop.lab.example.com
```

This illustrates two-sided compatibility, not an instruction to add permissive headers to APIs blindly. CORS is a browser enforcement mechanism driven by headers and origin. [MDN: CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS).

Investigation sequence:

1. Identify the script and its actual origin.
2. Check how the script tag loads it.
3. Inspect response headers actually received by the browser.
4. Verify the browser supplies filename, line, and stack once configured properly.
5. Only then continue debugging source maps.

If telemetry contains only a generic message with no frames, uploading more maps cannot restore details withheld by the browser.

## 14. Filter Noise While Keeping Diagnostic Value

### 14.1. `beforeSend` Runs Before Events Are Transmitted

Datadog allows editing supported attributes, adding context, or dropping certain events inside `beforeSend`. Modify only supported fields and verify behavior against your installed SDK version. [Enrich and Control RUM Data](https://docs.datadoghq.com/real_user_monitoring/guide/enrich-and-control-rum-data/).

Example dropping a known lab-only error under an agreed policy:

```javascript
beforeSend(event) {
  const isExpectedLabNoise =
    event.type === 'error' &&
    event.error.message === 'Expected lab-only cancellation';

  if (isExpectedLabNoise) {
    return false;
  }

  return true;
}
```

This is a narrow match. Do not filter out every error containing `TypeError`, every network error, or every message containing "cancel" without understanding its impact. Overly broad filters clean up dashboards by deleting real evidence.

Never mutate stack frames, URLs, or artifact-matching metadata arbitrarily just to strip a substring; preserve map compatibility and re-verify unminification after redaction.

### 14.2. Ignoring an Issue Differs from Stopping RUM Error Collection

Marking an issue as ignored or setting rules in Error Tracking does not stop the browser from sending RUM error events. They are distinct management layers; suppressing collection at the source requires mechanisms like `beforeSend` within supported limits. [Collecting Browser Errors](https://docs.datadoghq.com/error_tracking/frontend/collecting_browser_errors/).

State your goal explicitly:

```text
Do not alert on this issue
≠ do not group into an issue
≠ do not retain the session
≠ do not collect the event in the browser
```

Pick the mechanism that matches your intent rather than changing multiple layers at once and losing track of where telemetry disappeared.

### 14.3. Count Impact by Session, Not Only by Event

One session can emit 1,000 errors inside a tight loop. One thousand error events do not mean 1,000 customers are affected.

During triage, review these factors side by side:

- Error event count and affected session/view count.
- Version and when the spike began.
- Browser and device distribution.
- Affected action or feature.
- Recovery capability and business outcome.
- Trustworthiness of collection and retention data.

Source maps locate code lines, whereas prioritization requires user impact and operational context.

## 15. Layered Source Map Troubleshooting

| Symptom | Cause to check | Evidence to gather |
| --- | --- | --- |
| No error event | SDK not initialized, consent denied, sampling, or transport failure | Config, intake requests, and lab session |
| Event exists without stack | String passed, browser restriction, or error lacks frames | Thrown value and error source |
| Manual error missing | Catch block never ran or collection config issue | Lab interaction and code path |
| Only "Script error." appears | Cross-origin restriction | Script tag and CORS headers |
| Map uploaded but stack stays minified | Wrong artifact or mismatched linking key | Browser bundle, Debug ID, or service/version/path |
| Only one lazy route fails to unminify | Missing chunk or map for that route | Build artifact inventory |
| Debug ID missing | Unsupported SDK version or bundle not injected | SDK version and deployed file |
| Upload succeeded yet map not found | Wrong site/application/identifier or wrong search scope | Upload config and Debug Symbols UI |
| Source file resolves to wrong line | Map from another build or post-build mutation | Artifact chain and internal checksums |
| Only code context or repo link missing | Missing supplementary metadata | Source Code Context / Git integration |
| Too many duplicate errors | Multiple layers reporting | Catch blocks, console, `addError`, and rethrows |
| Errors drop to 0 abruptly after release | Bug fixed or collection broke | Session/view volume and health signals |

A useful check order:

```text
1. Does the event exist?
2. Does the event have useful frames?
3. Which bundle do the frames belong to?
4. Which matching method does that bundle use?
5. Is the artifact in the matching Datadog site?
6. Do the matching keys and contents align?
7. Do unminified frames match that build's source code?
```

Do not start by rebuilding and re-uploading every map. If browsers still execute a cached older bundle, a fresh rebuild makes correlation even harder. Identify the running file first.

## 16. Repeatable Hands-On Lab

### 16.1. Scope and Preparation

Use a lab web app, a supported build pipeline, and one source map matching method.

Record:

| Item | Example |
| --- | --- |
| Service | `storefront-web` |
| Environment | `lab` |
| Release | `web-2026.11.29-build1042` |
| Bundler | Vite with appropriate map config |
| SDK | Verified compatible version |
| Matching method | Debug ID or service/version/path |
| Deployment target | Specific lab domain/path |
| Test error | `Lab frontend source-map verification` |

Never use errors containing personal data as test samples. Ensure permissions for both viewing the application and uploading artifacts in the lab environment.

### 16.2. Run A: Unhandled Error

Trigger a lab interaction that throws an unhandled exception from bundled code once the SDK is active. Verify the error event and stack, and observe whether it forms a corresponding issue.

Goal: observe automatic collection without adding new global handlers simultaneously. Record the source and frame locations.

### 16.3. Run B: Caught Error

Catch the same failure and render a fallback. Compare behavior without manual reporting against calling `addError` at the handling site.

Goal: verify that "app did not crash" does not mean there are no failures worth observing, and ensure no duplicate reporting occurs across layers.

### 16.4. Run C: Source Map for Exact Artifact

Produce a minified build with source maps, upload using your chosen method, and deploy the matching artifact set. Trigger the test error in the app and inspect the unminified frames.

Checklist to record:

```text
Event received: yes
Stack belongs to lab bundle: yes
Artifact uploaded: yes
Matching key aligned: yes
Source frame points to exact build file: yes
```

An `"upload completed"` log line never substitutes for the remaining checks.

### 16.5. Run D: Create a Controlled Mismatch

In a separate lab build, intentionally mismatch metadata/path under service/version matching, or pair a bundle lacking the matching Debug ID per lab design. Never alter production artifacts.

Predict symptoms before running:

```text
The error event may still appear
but the matching source map will not be selected
or the stack will not unminify as expected
```

Walk through the troubleshooting order to pinpoint the failing layer. Then produce a valid new lab build/identifier per artifact policy rather than blindly overwriting an older release.

### 16.6. Wrap Up

Restore lab settings, remove the test error trigger if no longer needed, stop test jobs, and save artifact/metadata notes. Another engineer should be able to reproduce verification from just the build ID, deployment path, and test script.

Do not declare completion merely because errors stopped appearing. The lab is complete when you prove an error event from a minified bundle resolves to the exact original source location.

## 17. Conventions to Build into Release Pipelines

1. Every build carries a clear identifier, keeping bundles and maps paired.
2. Pick one matching method supported by both SDK and build tooling.
3. Pin tool versions rather than letting CI jobs drift unpredictably.
4. Upload maps before investigating errors from a new release.
5. Run `inject` before SRI/compression/signing when using Debug IDs.
6. Never modify JavaScript after finalizing observability and deployment artifacts.
7. Maintain a lab or canary verification step using an error from real bundled code.
8. Assign an owner for upload steps and pipeline failures.
9. Align map and source visibility policies with access controls.
10. Verify collection remains intact after filter, SDK, or release changes.

These are operational guidelines from the lesson. Adapt them to your organization's workflow while preserving the verifiable link among events, bundles, and source maps.

## 18. Self-Check

1. **Once source maps are uploaded, will every error have a complete stack?**  
   No. Events need usable frames and matching artifacts; maps cannot conjure uncaptured runtime data.

2. **Why pass the original `Error` object to `addError`?**  
   To preserve stack and error metadata when present, rather than sending only a generic message string.

3. **Does `fetch` returning HTTP 503 automatically reject the promise?**  
   No, not solely from that status. App code must inspect the response and decide how to report failures.

4. **Does Debug ID replace `service` and `version` everywhere?**  
   It links artifacts; `service` and `version` remain vital for filtering, release tracking, and investigation.

5. **Can you run `inject` after generating SRI hashes and deploy everything as-is?**  
   No. `inject` changes JavaScript bytes, so byte-dependent artifacts must be regenerated afterward.

6. **Why might uploading from `dist` with prefix `/assets` fail?**  
   If relative paths already begin with `assets/`, the joined URL can double the segment. Verify against runtime URLs.

7. **Does `hidden` source map generation guarantee `.map` files are not public?**  
   No. It omits the map reference comment from the bundle; controlling which files the server serves is separate.

8. **Does throwing an error in DevTools Console test bundle source maps?**  
   Usually not, since its stack frame points to console-evaluated code. Trigger errors from bundled lab code instead.

9. **Does ignoring an issue stop all RUM error events?**  
   No. Issue triage and browser event collection operate at different layers.

Frontend error collection works when errors keep useful stacks and context; source maps work when they match the exact deployed artifact. Verifying both pipelines and their join turns cryptic minified lines into actionable source locations.
