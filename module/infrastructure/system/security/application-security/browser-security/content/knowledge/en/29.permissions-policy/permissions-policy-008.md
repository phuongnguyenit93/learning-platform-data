# Policy Audit: Diagnostics, Violation Reporting, and Permissions Policy Compatibility Testing

> **Chapter:** Permissions Policy  
> **Module Scope:** SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY — analyzing security boundaries between the browser, origins, cookies, and web applications to understand the Same-Origin Policy, CORS, and isolation mechanisms; practicing defenses against XSS, CSRF, and clickjacking using CSP, Trusted Types, security headers, and verifying real-world behavior.  
> **Lesson Focus:** diagnosing and resolving misconfigurations, violation reporting, and compatibility matrices.

**Permissions Policy** enables websites to restrict which browser features a document and embedded content may use, such as geolocation, camera, microphone, fullscreen, clipboard, or screen capture. Policies are primarily set via the **Permissions-Policy** response header and can be narrowed per iframe via the **allow** attribute.

A policy can be syntactically valid yet fail to behave as expected because the header does not appear on the final HTML response, a directive has the wrong name, an origin does not match, an iframe lacks `allow`, an ancestor disabled the feature, the browser lacks support, or the user has not granted permission. Therefore, auditing must trace the entire path from the response header to the real API call.

This lesson establishes a layered investigation workflow, how to read Console/Network errors, using **Permissions-Policy-Report-Only** and the Reporting API where supported by browsers, collecting in-page reports with `ReportingObserver`, handling report payload differences, and a compatibility matrix to decide what can rely on the browser and what requires fallbacks.

## Learning Objectives

After this lesson, learners can:

1. Inspect the actual policy the browser receives from responses rather than reading server config alone.
2. Distinguish header syntax errors, feature identifier errors, allowlists, inheritance, and iframe delegation.
3. Diagnose whether a feature is blocked by Permissions Policy or by user permission, secure context, user activation, or hardware.
4. Read Console messages, Network details, and frame states in DevTools.
5. Set up `Reporting-Endpoints` along with `report-to` for policy violations.
6. Use `Permissions-Policy-Report-Only` to observe a candidate policy prior to enforcement.
7. Collect reports with `ReportingObserver` and handle payload differences across browsers.
8. Build a test matrix by browser, version, directive, and iframe context.
9. Plan rollout, monitoring, rollback, and regression testing for policies.
10. Practice auditing across two `localhost` origins using Node.js.

## 1. Audit Model: Policy Is Evaluated Across Multiple Layers

### 1.1 Three Layers to Inspect

When an API fails to work, do not start by editing JavaScript. Trace three layers:

| Layer | Question | Where to Check |
|---|---|---|
| Document policy | Does the response send the right `Permissions-Policy`? | Network → document response headers |
| Inherited/container policy | Do parent, ancestors, and iframe `allow` permit the current origin? | Iframe DOM, each frame's response, DevTools frame policy |
| API conditions | Do browser, user, secure context, and user activation allow it? | Console, Permissions API, API errors, and hardware |

A feature is usable only when policy allows it and the API's own conditions are also satisfied. Permissions Policy does not grant camera or geolocation on behalf of the user; it only allows or prevents a document from requesting to use the feature.

### 1.2 Standard Investigation Workflow

~~~text
API does not work
       |
       v
1. Does the browser support the API and directive?
       |
       v
2. Does the document have a secure context / proper user activation?
       |
       v
3. Does the HTML response have Permissions-Policy?
       |
       v
4. Are the feature identifier and allowlist valid?
       |
       v
5. Do all ancestors allow the feature?
       |
       v
6. Does the iframe have allow with the right origin and redirects?
       |
       v
7. Do user permission / OS permissions allow it?
       |
       v
8. Cross-check Console, Network, and violation reports
~~~

Record browser/version, document URL, frame URL, feature identifier, response header, API outcome, and test timestamp. Without keeping this data, an issue reproducible only on one device is very hard to triage.

### 1.3 Distinguishing Adjacent Mechanisms

| Mechanism | Controls |
|---|---|
| Permissions Policy | Which document/origin may use a browser feature |
| Permissions API | Permission state the browser reports to the website |
| CSP `frame-src` | From which sources the parent page may load iframes |
| CSP `frame-ancestors` | Which pages are allowed to embed the document |
| iframe `sandbox` | Which capabilities of the embedded document are restricted |
| Same-Origin Policy | Whether scripts can access another origin's DOM/data |
| CORS | Whether scripts may read cross-origin responses |

For example, an iframe may be permitted to use geolocation under Permissions Policy yet still be prevented from having its DOM read by the parent page due to the Same-Origin Policy. Conversely, CORS success does not automatically grant camera or microphone.

## 2. Inspecting Actual Response Headers

### 2.1 Verifying on the Document Response

Open DevTools → Network, enable Preserve log if the page navigates or redirects, reload the page, and select the Document-type request. Inspect Response Headers on the final HTML response.

Example policy:

~~~http
Permissions-Policy: geolocation=(self "https://maps.example.net"), camera=(), microphone=(), fullscreen=(self "https://video.example.net")
~~~

Check:

- Does the header actually appear on the document response?
- Was the header stripped or overwritten by a reverse proxy, CDN, load balancer, or framework?
- Are there separate HTML responses for routes, locales, login, or error pages?
- Is a service worker or cache serving stale HTML?
- Are there duplicate headers or differing configurations between staging and production?
- Are directive names and origins spelled accurately?

Do not inspect only Nginx, Node.js, or manifest configs. The browser only processes headers on responses it actually receives.

### 2.2 The Header Must Be on the HTML Response Where It Applies

Placing the header on JavaScript files, images, or API responses does not create a policy for the document using them. The header must be sent with the response of the document to which the policy applies. Each iframe document can receive its own policy to restrict itself and its descendants.

If a route returns HTML through multiple proxy tiers, inspect the response after all redirects and middleware. A header configured on only one virtual host may not appear on other subdomains or routes.

### 2.3 Structured Headers Syntax

`Permissions-Policy` uses structured header syntax:

~~~http
Permissions-Policy: geolocation=(self "https://maps.example.net"), camera=(), microphone=()
~~~

Key rules:

- Multiple directives are separated by commas.
- Allowlists are inside parentheses.
- Origins are enclosed in double quotes.
- `self` is a token, unquoted.
- `()` means no origin is allowed to use the feature.
- `*` allows all origins and is used alone in the allowlist.
- `report-to` is a parameter of each directive, not a standalone directive.

Incorrect example using legacy Feature Policy syntax:

~~~http
Permissions-Policy: geolocation 'self'; camera 'none'
~~~

New syntax:

~~~http
Permissions-Policy: geolocation=(self), camera=()
~~~

The legacy `Feature-Policy` header uses different syntax and has been replaced by `Permissions-Policy`. Do not mix the two syntaxes in the same configuration. If older browsers require support, verify actual behavior and keep application-level fallbacks; do not assume newer browsers will interpret the legacy header.

### 2.4 Checking Allowlists and Origins

An origin consists of scheme, host, and port. The following are different origins:

- `https://app.example.com`
- `http://app.example.com`
- `https://app.example.com:8443`
- `https://maps.example.com`

Paths are not part of an origin. Do not put URLs with paths in an allowlist when the directive requires an origin.

Example:

~~~http
Permissions-Policy: geolocation=(self "https://maps.example.net")
~~~

Origins in the iframe `allow` attribute use different syntax:

~~~html
<iframe
  src="https://maps.example.net/embed"
  allow="geolocation 'src'">
</iframe>
~~~

In HTML, specific origins are unquoted; special keywords like `'self'`, `'src'`, and `'none'` use single quotes. Do not copy header syntax verbatim into the `allow` attribute.

### 2.5 Default Allowlists Differ Across Features

If a directive is absent from the header, the browser applies the default allowlist defined for that feature. The default value can be `self` or `*` depending on the directive. Do not conclude that omitting a feature from the header disables that feature.

When auditing sensitive features, explicitly declare the desired state, for example:

~~~http
Permissions-Policy: camera=(), microphone=(), geolocation=(), usb=(), display-capture=()
~~~

For needed features, list specific origins. Check each directive's reference page for its default allowlist and browser support.

## 3. Diagnosing Errors by Symptom

### 3.1 Header Has No Effect

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Feature still works in all iframes | Header missing on document response or browser does not support header | Check Network and compatibility matrix |
| Only some routes are restricted | Header applied only to a subset of routes | Standardize middleware/server config across all HTML responses |
| Staging works, production fails | CDN/proxy strips or overwrites header | Compare responses at browser and origin server |
| Header appears twice | Multiple middleware/proxies emit policies | Pick one header owner, inspect final value |
| Console has no violation | Browser lacks reporting support, API not called, or feature does not emit reports | Test real API, browser support, and DevTools |

### 3.2 Directive Unrecognized

The feature name must match the exact identifier supported by the browser and specification. A JavaScript API and its corresponding directive do not necessarily share the same name.

Examples:

| API | Common Directive |
|---|---|
| `navigator.geolocation` | `geolocation` |
| `navigator.mediaDevices.getUserMedia()` with video | `camera` |
| `navigator.mediaDevices.getUserMedia()` with audio | `microphone` |
| `Element.requestFullscreen()` | `fullscreen` |
| Clipboard read | `clipboard-read` |
| Clipboard write | `clipboard-write` |
| Screen Capture API | `display-capture` |

Do not invent directives like `getUserMedia`, `screen-capture-api`, or library names. Check the official list of policy-controlled features and browser support.

### 3.3 Header Allows Origin Yet iframe Remains Blocked

The header is the maximum set of permissions delegable. The iframe `allow` attribute narrows permissions for a specific frame. Both must allow the origin.

Example header:

~~~http
Permissions-Policy: geolocation=(self "https://maps.example.net")
~~~

Iframe:

~~~html
<iframe
  src="https://maps.example.net/embed"
  allow="geolocation">
</iframe>
~~~

If the `allow` attribute is missing on a cross-origin iframe, the feature may not be delegated even though the origin is in the header. If the header allows `self` only, the iframe's `allow` attribute cannot grant permission to another origin.

### 3.4 Child Frame Cannot Re-Enable a Feature Disabled by an Ancestor

Example:

~~~http
Permissions-Policy: camera=()
~~~

~~~html
<iframe
  src="https://widget.example.net"
  allow="camera *">
</iframe>
~~~

Camera remains blocked. A policy disabled at an ancestor is a one-way restriction; the child cannot relax that policy.

When there are multiple iframe levels, check every ancestor from the top-level document down to the frame directly containing the API. Any ancestor could be where the feature was disabled.

### 3.5 Redirects Cause Origin Mismatches

If an iframe initially loads from `https://widget.example.net` and then redirects to `https://login.partner.example`, the policy may not apply to the target origin if that origin is not listed.

Inspect the redirect chain in Network. If the navigation flow is legitimate and requires the feature, intentionally add the destination origin to the allowlist. Do not use a wildcard to mask an unclear redirect source.

### 3.6 Policy Allows the Feature Yet the API Still Errors

Permissions Policy only answers whether a feature is allowed in the document. The browser can still deny because:

- User denied permission.
- OS has not granted permission to the browser.
- Document is not in a secure context.
- API or hardware is unsupported.
- User activation is missing.
- Device is currently in use by another application.
- API-specific or browser-specific rules apply.

For example, `NotAllowedError` from the camera does not prove Permissions Policy is the cause. Inspect Console, permission state, secure context, and API messages.

### 3.7 Do Not Confuse the Permissions API with Permissions Policy

`navigator.permissions.query()` reports browser-managed permission state, such as `granted`, `prompt`, or `denied` when the descriptor is supported. It is not a standardized API for reading the full `Permissions-Policy` allowlist.

Example:

~~~js
async function inspectGeolocationPermission() {
  if (!navigator.permissions?.query) {
    return 'Permissions API unavailable';
  }

  try {
    const result = await navigator.permissions.query({
      name: 'geolocation'
    });
    return result.state;
  } catch (error) {
    return 'Unable to query permission: ' + error.name;
  }
}
~~~

If the state is `granted`, policy can still block the feature. If the state is `denied`, the cause could be user permission or browser policy. Always distinguish the two layers.

## 4. Inspecting Policies via DevTools and JavaScript

### 4.1 Console and Network

In Console, look for messages containing:

- `Permissions policy violation`
- Feature names such as `geolocation`, `camera`, `microphone`
- Frame info or script source if provided by the browser
- API errors such as `NotAllowedError`, `SecurityError`

In Network, inspect the HTML response of the top-level document and responses of each iframe. Check `Permissions-Policy`, `Permissions-Policy-Report-Only`, `Reporting-Endpoints`, and post-redirect URLs.

### 4.2 Application Panel in Chromium

On Chrome/Edge, open DevTools → Application → Frames. Select the frame to audit and view the list of allowed or blocked features if the DevTools version provides this table.

Cross-check the frame URL against the allowlist. An iframe can be blocked by a parent's policy even when the iframe's own response sends no restricting header.

### 4.3 Limited JavaScript Introspection

The newer specification describes `document.permissionsPolicy` and a policy object with methods such as `allowsFeature()`, `features()`, `allowedFeatures()`, and `getAllowlistForFeature()`. However, browser support is uneven.

The legacy API `document.featurePolicy`/`FeaturePolicy` is non-standard and deprecated. Do not use it as an enforcement mechanism or required compatibility check.

If used to assist diagnostics on verified browsers:

~~~js
const policy = document.permissionsPolicy ?? document.featurePolicy;

if (policy?.allowsFeature) {
  console.log('Geolocation policy:', policy.allowsFeature('geolocation'));
} else {
  console.log('No policy introspection API on this browser.');
}
~~~

The result reflects only policy in the context supported by the API. It does not confirm user permission, hardware, secure context, or user activation. Always test real API behavior.

### 4.4 Feature Detection Does Not Replace Policy Audits

~~~js
const capabilities = {
  geolocation: 'geolocation' in navigator,
  camera: Boolean(navigator.mediaDevices?.getUserMedia),
  clipboard: Boolean(navigator.clipboard),
  fullscreen: Boolean(document.documentElement.requestFullscreen)
};

console.table(capabilities);
~~~

Feature detection only indicates whether an API is exposed. It does not prove the API will succeed. An API can exist yet be blocked by policy or user permission when called.

## 5. Violation Reporting with the Reporting API

### 5.1 Two Ways to Receive Reports

Permissions Policy violations can be observed in two ways:

1. **In-page:** use `ReportingObserver` to receive reports generated by the browser for the document.
2. **Server-side:** configure `Reporting-Endpoints` and the `report-to` parameter so the browser sends reports to an endpoint.

The Reporting API does not guarantee every browser sends reports. Capabilities to generate reports, deliver to endpoints, and receive them in-page can differ by browser/version. DevTools remains the primary inspection tool when reporting is unsupported.

### 5.2 Declaring Endpoints

Example configuring an endpoint named `pp`:

~~~http
Reporting-Endpoints: pp="https://app.example.com/reports/permissions-policy"
~~~

`pp` is the endpoint identifier. The URL is the HTTPS endpoint receiving reports. The endpoint should have network-layer authentication where appropriate, rate limiting, body size limits, and error monitoring.

### 5.3 Attaching an Endpoint to Directives

To receive reports for enforcement policy violations:

~~~http
Reporting-Endpoints: pp="https://app.example.com/reports/permissions-policy"
Permissions-Policy: geolocation=();report-to=pp, camera=();report-to=pp, microphone=();report-to=pp
~~~

`report-to` is a directive parameter. Each directive needs an endpoint attached if routing reports individually. A `default` endpoint can be declared as the default destination when supported by the browser and no dedicated endpoint is specified.

### 5.4 Report-Only to Test a Candidate Policy

Suppose the current policy allows geolocation same-origin, while a candidate policy aims to disable it:

~~~http
Reporting-Endpoints: pp="https://app.example.com/reports/permissions-policy"
Permissions-Policy: geolocation=(self), camera=(), microphone=()
Permissions-Policy-Report-Only: geolocation=();report-to=pp
~~~

In supporting browsers, a Report-Only policy does not block the feature solely because of the test policy. If a violating action occurs, the browser can generate a report with disposition `report`. The current enforcement policy remains active; if enforcement already blocks the feature, reports will reflect disposition `enforce`.

Use Report-Only to discover which flows would be affected before changing the live policy. It does not guarantee every browser sends reports and does not replace testing across business flows.

### 5.5 Report-Only Is Not a Way to Enable a Feature

If the enforcement policy sets `camera=()`, adding a Report-Only policy allowing camera cannot re-enable camera. Report-Only only observes the candidate policy; enforcement policies and ancestors remain the real limits.

Similarly, if enforcement allows a feature while Report-Only forbids it, the browser can let the API continue working while sending reports for the candidate policy. This is the right scenario for evaluating migrations.

### 5.6 Report Format and Data Fields

The report type for Permissions Policy is `permissions-policy-violation`. The body may contain:

| Field | Meaning |
|---|---|
| `featureId` | Identifier of the violated feature |
| `sourceFile` | Script source URL if determinable by browser |
| `lineNumber` | Source line if available |
| `columnNumber` | Source column if available |
| `disposition` | `enforce` or `report` |
| `allowAttribute` | Iframe's `allow` value in potential violation reports if available |
| `srcAttribute` | Iframe's `src` value in potential violation reports if available |

The specification also defines `potential-permissions-policy-violation` for cases where it can be determined immediately when processing the container that an iframe does not inherit permission. Support and report emission timing may differ; do not assume every browser sends both types.

There is a serialization difference to handle: MDN notes that Chrome server-side reports may use `policyId` instead of `featureId`; reports read via `ReportingObserver` per spec use `featureId`. The backend should accept both.

### 5.7 Observing Reports In-Page

~~~js
if ('ReportingObserver' in window) {
  const observer = new ReportingObserver((reports) => {
    for (const report of reports) {
      if (
        report.type !== 'permissions-policy-violation' &&
        report.type !== 'potential-permissions-policy-violation'
      ) {
        continue;
      }

      const body = report.body || {};
      const feature = body.featureId || body.policyId || 'unknown';

      console.warn('Permissions Policy report', {
        type: report.type,
        feature,
        disposition: body.disposition,
        sourceFile: body.sourceFile,
        lineNumber: body.lineNumber,
        allowAttribute: body.allowAttribute,
        srcAttribute: body.srcAttribute
      });
    }
  }, {
    types: [
      'permissions-policy-violation',
      'potential-permissions-policy-violation'
    ],
    buffered: true
  });

  observer.observe();
}
~~~

Register the observer early before code calls the feature. The observer only watches reports supported and generated by the browser; do not use it as the sole condition for allowing or denying an API.

### 5.8 Handling Reports on the Server

The endpoint must:

- Accept POST only.
- Limit request body size.
- Accept JSON batches rather than assuming a single object.
- Normalize `featureId` and `policyId`.
- Record `disposition`, document URL, `sourceFile`, and browser/version when present.
- Rate limit and prevent spam.
- Never render URLs or report data into HTML sinks.
- Strip query strings or sensitive information before storing if unneeded.
- Never treat reports as definitive proof of malicious behavior.

Payload normalization example in Node.js:

~~~js
function normalizePolicyReport(report) {
  const body = report?.body || {};

  return {
    type: report?.type || 'unknown',
    documentUrl: report?.url || null,
    feature: body.featureId || body.policyId || 'unknown',
    disposition: body.disposition || 'unknown',
    sourceFile: body.sourceFile || null,
    lineNumber: body.lineNumber ?? null,
    columnNumber: body.columnNumber ?? null
  };
}
~~~

Client-submitted report data is untrusted. Validate the schema and length of every field before logging or ingesting into dashboards.

## 6. Browser Compatibility Matrix

### 6.1 Reading the Matrix Correctly

Permissions Policy is not a single feature with uniform support everywhere. Separate:

- Does the browser process the `Permissions-Policy` header?
- Is iframe `allow` parsed and applied?
- Is the specific directive implemented?
- Are Report-Only/`ReportingObserver` supported?
- Does the controlled API work on that device and version?

The table below is a compatibility snapshot from MDN and Can I Use checked in November 2026. This is a directional matrix for common desktop/mobile browsers; before release, re-verify your application's exact runtime versions and feature directives.

### 6.2 Overview Matrix

| Browser family | `Permissions-Policy` header | iframe `allow` | `Permissions-Policy-Report-Only` / violation reporting |
|---|---|---|---|
| Chrome / Chromium desktop | Yes; Can I Use records from Chrome 85 | Iframe attribute widespread; specific directives still need testing | Yes per compatibility table from Chrome 120 |
| Edge desktop (Chromium) | Yes; from Edge 85 | Iframe attribute widespread; specific directives still need testing | Yes per compatibility table from Edge 120 |
| Opera desktop (Chromium) | Yes; from Opera 71 | Iframe attribute widespread; specific directives still need testing | Yes per compatibility table from Opera 106 |
| Samsung Internet | Yes; from version 14 | Check individual features on device runtime | Yes per compatibility table from version 25 |
| Firefox desktop | Header unsupported in current compatibility table | Do not infer full enforcement solely from attribute presence | Report-Only and Permissions Policy violation reporting unsupported in current table |
| Firefox Android | Header/reporting unsupported in current compatibility table | Test real API and frames | Report-Only/reporting unsupported |
| Safari macOS | Header unsupported in current compatibility table | Do not rely on `allow` for enforcement if runtime lacks policy support | Report-Only/reporting unsupported |
| Safari iOS / WebView iOS | Header/reporting unsupported in current compatibility table | Depends on WebKit runtime; test on real devices | Report-Only/reporting unsupported |

`HTMLIFrameElement.allow` is an HTML attribute long supported across many browsers. That does not mean every browser implements the entire `Permissions-Policy` header or all features placed in `allow`. Separate DOM syntax support from actual enforcement.

### 6.3 Compatibility Milestones to Remember

Per Can I Use tables checked in November 2026:

- `Permissions-Policy` header: Chrome 85+, Edge 85+, Opera 71+, and Samsung Internet 14+; Firefox and Safari lack support in current data.
- `Permissions-Policy-Report-Only`: Chrome 120+, Edge 120+, Opera 106+, and Samsung Internet 25+; Firefox/Safari lack support in current data.
- `permissions-policy-violation` report: supported in Chromium group from around Chrome 120; Firefox/Safari lack support in report compatibility tables.
- `document.featurePolicy`: legacy, non-standard/deprecated API; do not treat it as a standard Permissions Policy support criterion.

Version milestones can change as new browsers release or compatibility data updates. Check MDN/Can I Use at release time and test on real user browsers.

### 6.4 Capability-Based Matrix

| Capability | Used For | When Support Is Missing |
|---|---|---|
| Header enforcement | Restricting features for document and descendants | Do not rely on header to protect unsupported browsers; restrict integrations at app level and test default permissions |
| iframe `allow` | Narrowing permissions per frame | Do not embed untrusted content needing sensitive features if runtime control is impossible |
| Report-Only | Observing candidate policy before enforcement | Use staging, DevTools, API logging, and manual test matrix |
| `Reporting-Endpoints` | Sending violations to server | Use Console/`ReportingObserver` if available; do not assume endpoints receive all reports |
| `ReportingObserver` | Collecting reports in-document | Use DevTools and server reporting; feature detect before creating observer |
| Policy introspection | Reading policy state via JS | Do not depend on non-standard APIs; check headers, frame chain, and API behavior |
| Feature API | Camera/geolocation/fullscreen/... | Check secure context, user permission, device, user activation, and fallbacks |

### 6.5 Do Not Generalize Chromium Support to Every Browser

Edge, Opera, and Samsung Internet are Chromium-based yet may use different engine versions or custom configurations. WebView also depends on Android System WebView versions and the host app. Safari iOS depends on the OS WebKit runtime.

Test the matrix by actual engine/version, not browser name alone. Especially if the application runs inside a WebView or embedded browser, test the exact runtime users run.

## 7. Policy Test Matrix

### 7.1 Minimum Scenarios

| ID | Parent Header | iframe `allow` | User Permission | Expected Outcome in Supporting Browsers |
|---|---|---|---|---|
| P01 | `geolocation=(self)` | No iframe | Granted | Parent allowed to call geolocation |
| P02 | `geolocation=(self "https://maps.example")` | `geolocation` | Granted | Maps origin is delegated |
| P03 | `geolocation=(self)` | `geolocation` on cross-origin iframe | Granted | Child stays blocked because origin is outside superset |
| P04 | `geolocation=()` | `geolocation *` | Granted | Both child and parent are blocked |
| P05 | Allows widget origin | Missing `allow` | Granted | Cross-origin iframe does not receive permission via container policy |
| P06 | Allows initial origin | `allow` omits redirect target | Granted | Post-redirect origin does not automatically receive permission |
| P07 | Allows feature | Correct | Denied | Policy allows yet user permission still denies |
| P08 | Allows feature | Correct | Prompt | Browser may prompt user per API |
| P09 | Report-Only forbids, enforcement allows | Correct | Granted | Feature continues working; report has disposition `report` if supported |
| P10 | Browser lacks header support | Any | Granted | Do not rely on header for enforcement; verify fallbacks |
| P11 | Feature API unsupported by browser | Correct | N/A | Feature detection reports API unavailable |
| P12 | Ancestor disables feature | Child tries to re-enable | Granted | Child cannot re-enable feature |

### 7.2 Test Both Success and Failure Paths

For each feature, include at least:

- Feature allowed by policy and user permission granted.
- Feature blocked by policy.
- Feature allowed by policy yet user permission denied.
- API absent on target browser.
- Same-origin iframe and cross-origin iframe.
- Redirect to another origin.
- Report-Only and enforcement.
- Directly loaded page and multi-level embedded page.

Do not use one successful camera test on Chrome desktop to conclude the policy is right for Safari iOS or Android WebView.

## 8. Rollout and Regression Handling Workflow

### 8.1 Build an Inventory Before Changing Anything

Record:

- Feature identifier.
- Documents/routes needing the feature.
- Which origins need permission.
- Which iframes use the feature.
- Current headers and `allow` attributes.
- Browsers/runtimes needing support.
- User permissions and secure-context requirements.
- Third-party integration owners.

Find all iframes and feature APIs in source code. Combine code search with Network/Console observation because third-party scripts can create iframes or call APIs dynamically.

### 8.2 Start from the Desired Policy, Not from Error Lists

Identify which features must be disabled by default and which origins genuinely need them. Example:

~~~http
Permissions-Policy: camera=(), microphone=(), geolocation=(self "https://maps.example.net"), fullscreen=(self "https://video.example.net"), clipboard-read=(self), clipboard-write=(self)
~~~

This is an illustrative policy. Check feature identifiers and browser support before applying. Do not add an origin to an allowlist simply because a report showed it once called an API.

### 8.3 Run Report-Only in Staging

~~~http
Reporting-Endpoints: pp="https://app.example.com/reports/permissions-policy"
Permissions-Policy: camera=(), microphone=(), geolocation=(self "https://maps.example.net")
Permissions-Policy-Report-Only: geolocation=();report-to=pp, camera=();report-to=pp, microphone=();report-to=pp
~~~

Exercise login, payment, upload, map, meeting, fullscreen, and widget flows. Triage reports by feature, route, frame, origin, and browser. Adjust policies or the application based on real requirements.

### 8.4 Roll Out Enforcement by Route Group

Do not turn on a new policy everywhere at once if the application has many legacy routes and third-party integrations. Switch route groups or user cohorts incrementally, monitoring API errors and task completion rates. If a browser lacks Report-Only support, use staging and manual testing before enabling enforcement.

### 8.5 Prepare Rollback

Before release, determine:

- Where can the old header be restored quickly?
- Which routes need separate rollback?
- How will you detect a blocked feature breaking a business flow?
- Can a faulty third-party integration be turned off?
- Is there a fallback UI when the browser disallows the feature?

Policy rollback does not replace fixing the bug. After restoring functionality, document the root cause and schedule tightening the policy again.

## 9. Lab: Auditing Permissions Policy Across Two Localhost Origins

The lab creates a parent on port 3000 and a child iframe on port 3001. Different ports create two distinct origins. There are three modes:

- `allow`: policy permits geolocation on parent and child.
- `report`: enforcement permits, Report-Only tests disabling geolocation.
- `enforce`: enforcement disables geolocation for all.

The lab uses geolocation; the browser may prompt for user permission. Grant permission only if you want to test. No location data is sent to the server.

### 9.1 Create `permissions-policy-lab.mjs`

~~~js
import { createServer } from 'node:http';

const mode = process.env.PP_MODE || 'report';
if (!['allow', 'report', 'enforce'].includes(mode)) {
  throw new Error('PP_MODE must be allow, report or enforce');
}

const parentHtml = [
  '<!doctype html>',
  '<html lang="en">',
  '<head><meta charset="utf-8"><title>Permissions Policy audit</title></head>',
  '<body>',
  '<h1>Parent: localhost:3000</h1>',
  '<p>Mode: ' + mode + '</p>',
  '<button id="geo" type="button">Test geolocation in parent</button>',
  '<pre id="result">Not tested yet.</pre>',
  '<iframe src="http://localhost:3001/child" title="Cross-origin child" ',
  'allow="geolocation" width="650" height="260"></iframe>',
  '<script>',
  'const result = document.querySelector("#result");',
  'if ("ReportingObserver" in window) {',
  '  const observer = new ReportingObserver((reports) => {',
  '    for (const report of reports) {',
  '      const body = report.body || {};',
  '      console.log("Policy report", {',
  '        type: report.type,',
  '        feature: body.featureId || body.policyId,',
  '        disposition: body.disposition,',
  '        sourceFile: body.sourceFile',
  '      });',
  '    }',
  '  }, {',
  '    types: ["permissions-policy-violation", "potential-permissions-policy-violation"],',
  '    buffered: true',
  '  });',
  '  observer.observe();',
  '} else {',
  '  console.log("ReportingObserver is not supported.");',
  '}',
  'document.querySelector("#geo").addEventListener("click", () => {',
  '  if (!navigator.geolocation) {',
  '    result.textContent = "Geolocation API unavailable.";',
  '    return;',
  '  }',
  '  navigator.geolocation.getCurrentPosition(',
  '    () => { result.textContent = "Geolocation succeeded; lab does not display coordinates."; },',
  '    error => { result.textContent = error.name + ": " + error.message; }',
  '  );',
  '});',
  '</script>',
  '</body></html>'
].join('\n');

const childHtml = [
  '<!doctype html>',
  '<html lang="en">',
  '<head><meta charset="utf-8"><title>Child frame</title></head>',
  '<body>',
  '<h2>Child: localhost:3001</h2>',
  '<button id="geo" type="button">Test geolocation in iframe</button>',
  '<pre id="result">Not tested yet.</pre>',
  '<script>',
  'const result = document.querySelector("#result");',
  'if ("ReportingObserver" in window) {',
  '  const observer = new ReportingObserver((reports) => {',
  '    for (const report of reports) {',
  '      console.log("Child policy report", report.type, report.body);',
  '    }',
  '  }, { types: ["permissions-policy-violation"], buffered: true });',
  '  observer.observe();',
  '}',
  'document.querySelector("#geo").addEventListener("click", () => {',
  '  navigator.geolocation.getCurrentPosition(',
  '    () => { result.textContent = "Geolocation succeeded; coordinates not displayed."; },',
  '    error => { result.textContent = error.name + ": " + error.message; }',
  '  );',
  '});',
  '</script>',
  '</body></html>'
].join('\n');

const parent = createServer((req, res) => {
  if (req.url === '/reports/pp' && req.method === 'POST') {
    let body = '';
    req.on('data', chunk => {
      body += chunk.toString('utf8');
      if (body.length > 65536) {
        req.destroy();
      }
    });
    req.on('end', () => {
      console.log('Reporting API payload:', body.slice(0, 65536));
      res.writeHead(204);
      res.end();
    });
    return;
  }

  if (req.url !== '/') {
    res.writeHead(404);
    return res.end('Not found');
  }

  const headers = {
    'Content-Type': 'text/html; charset=utf-8',
    'Cache-Control': 'no-store',
    'Reporting-Endpoints': 'pp="http://localhost:3000/reports/pp"'
  };

  if (mode === 'allow' || mode === 'report') {
    headers['Permissions-Policy'] =
      'geolocation=(self "http://localhost:3001"), camera=(), microphone=()';
  } else {
    headers['Permissions-Policy'] =
      'geolocation=(), camera=(), microphone=()';
  }

  if (mode === 'report') {
    headers['Permissions-Policy-Report-Only'] =
      'geolocation=();report-to=pp';
  }

  res.writeHead(200, headers);
  res.end(parentHtml);
});

const child = createServer((req, res) => {
  if (req.url !== '/child') {
    res.writeHead(404);
    return res.end('Not found');
  }

  res.writeHead(200, {
    'Content-Type': 'text/html; charset=utf-8',
    'Cache-Control': 'no-store'
  });
  res.end(childHtml);
});

parent.listen(3000, 'localhost', () => {
  console.log('Parent: http://localhost:3000');
  console.log('Mode:', mode);
});

child.listen(3001, 'localhost', () => {
  console.log('Child:  http://localhost:3001/child');
});
~~~

### 9.2 Run `allow` Mode

~~~bash
node permissions-policy-lab.mjs
~~~

The default is `report`; to run `allow` on PowerShell:

~~~powershell
$env:PP_MODE = "allow"
node permissions-policy-lab.mjs
~~~

Open `http://localhost:3000`. The header permits geolocation on the parent and child origin; the iframe has `allow="geolocation"`. Click each button and handle prompts if the browser asks.

### 9.3 Run `report` Mode

Stop the server and run:

~~~powershell
$env:PP_MODE = "report"
node permissions-policy-lab.mjs
~~~

Enforcement still allows geolocation, while Report-Only tests forbidding the feature. In supporting browsers, when calling the API, observe reports with disposition `report` in Console and check for payloads arriving in the server terminal.

If report endpoints are unsupported by the browser or blocked on HTTP `localhost`, use Console/`ReportingObserver` and run the lab over HTTPS staging to test `Reporting-Endpoints`. Do not conclude a policy is inactive solely because the server has not received a report.

### 9.4 Run `enforce` Mode

~~~powershell
$env:PP_MODE = "enforce"
node permissions-policy-lab.mjs
~~~

The header sets `geolocation=()`. Even though the iframe still has `allow="geolocation"`, neither parent nor child can re-enable the feature. Observe Console, API errors, and reports with disposition `enforce` if supported by the browser.

### 9.5 Lab Outcome Matrix

| Mode | Parent | Child iframe | Report |
|---|---|---|---|
| `allow` | Allowed by policy; still requires user permission | Delegated via header and `allow` | No report caused by this policy |
| `report` | Enforcement allows; Report-Only tests forbidding | Inherited policy can emit reports when API is called | `disposition=report` if supported by browser |
| `enforce` | Blocked by policy | Blocked by ancestor policy; `allow` cannot re-open | `disposition=enforce` if supported by browser |

After the lab, stop both servers. You can revoke geolocation permission for `localhost` in browser settings if you want to test prompts again.

## 10. Common Errors When Deploying Reporting

| Mistake | Cause | Fix |
|---|---|---|
| No reports received on server | Browser lacks Reporting API support or endpoint unreachable | Check compatibility, HTTPS, `Reporting-Endpoints`, and Network |
| `ReportingObserver` does not exist | Browser/runtime lacks support | Feature-detect and use DevTools |
| Report lacks `featureId` | Serialization difference or wrong payload type | Accept `policyId` as fallback |
| Report-Only does not block API | Expected behavior of report-only mode | Use enforcement header when ready |
| Report arrives but unclear which iframe | Report body lacks `allow`/`src` or browser does not provide potential report | Log alongside frame URL, inspect DOM and Network |
| Endpoint overloaded | Repeated API calls or many clients sending reports | Rate limit, sample, and group reports by feature |
| Report contains sensitive URLs | `sourceFile`/document URL has query strings or identifiers | Redact query strings and limit retention |
| No report appears despite Console error | Reporting API and Console are two separate channels | Use both Console and server reporting; do not rely on a single channel |

## 11. Pre-Release Policy Audit Checklist

### Response and Syntax

- [ ] Inspected the final HTML response in Network.
- [ ] Confirmed headers are not stripped or overwritten by CDN/proxy.
- [ ] Uses `Permissions-Policy` structured header syntax, not legacy `Feature-Policy`.
- [ ] Verified directive identifiers and default allowlists for each feature.
- [ ] Does not send wildcard allowlists without justification.

### Iframe and Inheritance

- [ ] Inspected policies of all ancestors.
- [ ] Header contains superset of permitted origins.
- [ ] Cross-origin iframes have `allow` attribute for the right features.
- [ ] Checked exact origins including scheme/host/port.
- [ ] Checked redirects and destination origins.
- [ ] Verified `sandbox`, CSP `frame-src`, and `frame-ancestors` independently.

### API and Permissions

- [ ] Verified secure context.
- [ ] Feature-detected APIs.
- [ ] Verified user activation and document focus if required by API.
- [ ] Distinguished Permissions Policy from user permissions/OS permissions.
- [ ] Handled `NotAllowedError` and fallback UX.

### Reporting and Compatibility

- [ ] Verified `Reporting-Endpoints` and `report-to` if supported by browsers.
- [ ] Ran Report-Only before enforcement.
- [ ] Registered `ReportingObserver` with feature detection.
- [ ] Normalized `featureId`/`policyId` and `disposition`.
- [ ] Tested target Chrome, Edge, Firefox, Safari, and mobile/WebView runtimes.
- [ ] Has separate tests for each feature directive rather than extrapolating from header parsers.
- [ ] Prepared fallbacks and rollback.

**Takeaway:** A policy is only fully audited when response headers, inheritance, iframe `allow`, browser support, and user permissions are all verified. Use DevTools to verify real behavior, Report-Only to observe prior to enforcement where supported, and a browser matrix to avoid relying on a single Chromium implementation for all users.

## References

- [W3C — Permissions Policy (Working Draft, 26 October 2026)](https://www.w3.org/TR/permissions-policy/)
- [MDN — Permissions Policy guide](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Permissions_Policy)
- [MDN — Permissions-Policy header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Permissions-Policy)
- [MDN — Permissions-Policy-Report-Only header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Permissions-Policy-Report-Only)
- [MDN — PermissionsPolicyViolationReport](https://developer.mozilla.org/en-US/docs/Web/API/PermissionsPolicyViolationReport)
- [MDN — ReportingObserver](https://developer.mozilla.org/en-US/docs/Web/API/ReportingObserver)
- [MDN — HTMLIFrameElement.allow](https://developer.mozilla.org/en-US/docs/Web/API/HTMLIFrameElement/allow)
- [Can I Use — Permissions-Policy header](https://caniuse.com/mdn-http_headers_permissions-policy)
- [Can I Use — Permissions-Policy-Report-Only](https://caniuse.com/mdn-http_headers_permissions-policy-report-only)
- [Chrome for Developers — Control browser features with Permissions Policy](https://developer.chrome.com/docs/privacy-security/permissions-policy)
