# Permissions-Policy

## 1. Objectives and scope

Permissions Policy is a mechanism for a website to restrict which browser features a document and embedded content are permitted to use. Policies are typically delivered via the `Permissions-Policy` HTTP response header, combined with the iframe `allow` attribute when delegating features to embedded content. [W3C: Permissions Policy](https://www.w3.org/TR/permissions-policy/)

For example, a security requirements portal does not need camera, microphone, or geolocation on document-viewing pages. Blocking those capabilities turns the "least privilege" principle into a condition browsers can enforce within supported feature scope.

In security requirements design, the goal is not adding as many directive names as possible. Which features are genuinely needed, which documents are permitted to use them, which origins are delegated to, and how to prove the policy is active across supported browsers must be determined.

After this lesson, learners can:

- Distinguish Permissions Policy from user-granted permissions and server-side API authorization.
- Write correct header syntax and distinguish it from `iframe allow` syntax.
- Specify boundaries between parent pages, same-origin iframes, and cross-origin iframes.
- Design profiles for standard pages and pages needing a sensitive capability.
- Define evidence from final responses, frame trees, and feature behavior.

This lesson uses camera, microphone, and geolocation for illustration. This is an intentional example set, not an exhaustive list of every capability controlled by browsers or all versions of this mechanism.

## 2. Protection objectives and mechanism limits

### 2.1. Restricting document capabilities

Suppose the requirements management page has a support iframe and an analytics widget. No business need requires them to use the microphone. A policy blocking microphone creates a clearer boundary than merely hoping current code will not call that API.

The condition to specify is "this document must not use microphone capability in supported browsers", not merely "the UI has no record button". Hiding a button does not stop another script from attempting to call the API.

### 2.2. Policy permission does not equal user permission

Camera and microphone are also subject to API conditions, user permissions, OS permissions, and device availability. An allowlist permitting an origin only opens the capability for policy consideration; it does not grant recording rights on the user's behalf. [W3C: Media Capture and Streams, Permissions Policy integration](https://www.w3.org/TR/mediacapture-streams/#permissions-policy-integration)

Two questions must be separated:

```text
Is the document permitted by policy to use the feature?

If yes, are the remaining conditions to use the feature satisfied?
```

For example, a camera-delegated widget must still handle the user declining or lacking a suitable device. Conversely, a user having previously allowed camera does not mean the current document can bypass a blocking policy.

### 2.3. Not API authorization

Permissions Policy is enforced by the browser on document capabilities. It does not replace login checks, tenant checks, object permissions, or server-side data download permissions.

A custom HTTP client does not have to obey UI restrictions the way browsers enforce them. The server must still protect its APIs itself. A header blocking camera also does not prevent uploading an existing image file if the upload feature allows that action.

### 2.4. Not a filter for all malicious code or data

Blocking a feature does not eliminate all script risks, does not fix XSS, and does not retract data already shared via another flow. It only places limits on capabilities covered by the active policy.

Therefore, objectives must be described narrowly enough to test, while combining independent requirements for content, sandboxing, server permissions, and data management when the architecture requires them.

## 3. Header syntax and allowlists

### 3.1. Common forms

The header consists of directives paired with allowlists. Multiple directives are comma-separated; specific origins in a list are enclosed in double quotes. [MDN: Permissions-Policy header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Permissions-Policy)

```http
Permissions-Policy: camera=(), microphone=(), geolocation=()
```

Illustrative examples:

| Value | Intended policy meaning |
| --- | --- |
| `camera=()` | Grants no camera capability to the document or frames bound by this policy |
| `camera=(self)` | Limits camera allowlist to the declaring document's origin |
| `camera=(self "https://capture.example.test")` | Allows camera consideration within current origin and listed origin, subject to related delegation conditions |
| `camera=*` | Broad allowlist, not the least-privilege choice of this example |

Rows in the table are policy examples, not headers to send simultaneously. A profile must choose intentional values for each feature in its scope.

### 3.2. Origin is not path

Origins are defined by scheme, host, and port under the web origin model. A decision for an origin is not a separate decision for a path like `/capture` on that origin.

```text
https://capture.example.test
https://capture.example.test:8443
https://other.example.test
```

Do not treat the values above as the same target simply because their domain names look similar. Conversely, two paths on the same origin do not create a new origin boundary.

If only one widget should hold a sensitive capability, placing it on a separate origin can help express the boundary clearly. That design still needs content controls and controls over scripts running in that origin.

### 3.3. Do not copy iframe syntax into the header

`iframe allow` syntax differs from header syntax. For example, blocking camera for an iframe can use:

```html
<iframe
  src="https://help.example.test/widget"
  title="Help"
  allow="camera 'none'; microphone 'none'; geolocation 'none'">
</iframe>
```

In the `allow` attribute, feature groups are semicolon-separated and use tokens like `'none'`. Do not move this string verbatim into the header value. [MDN: Permissions Policy guide](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Permissions_Policy)

The following example is not the header syntax used in this lesson:

```text
Permissions-Policy: camera 'none'; microphone 'none'
```

A configuration with the right header name but wrong value provides no evidence that browsers applied the desired protection condition.

### 3.4. Omitting a declaration does not mean denying

Each feature has its own default. Do not infer that features omitted from the header are automatically blocked. Camera and microphone have a default allowlist of `self` per the relevant specification. [W3C: Media Capture and Streams, section 14](https://www.w3.org/TR/mediacapture-streams/#permissions-policy-integration)

Requirements should list features evaluated as unnecessary and needing blocking. When adding a new capability to the product, re-evaluate the profile rather than relying on an old list without clear scope.

## 4. Parent page, iframe, and inherited policy

### 4.1. Header and allow work together

For a cross-origin iframe needing camera, design must coordinate the parent page's allowlist with delegation on the iframe. Chrome's examples explicitly state that adding another origin to the header does not replace the `allow` attribute required on a cross-origin iframe. [Chrome for Developers: Permissions Policy](https://developer.chrome.com/docs/privacy-security/permissions-policy)

The parent page at `https://portal.example.test` can return:

```http
Permissions-Policy: camera=(self "https://capture.example.test"), microphone=(), geolocation=()
```

And embed the widget with:

```html
<iframe
  src="https://capture.example.test/widget"
  title="Capture evidence photo"
  allow="camera https://capture.example.test; microphone 'none'; geolocation 'none'">
</iframe>
```

Origins in the example are illustrative addresses. Actual origins must be approved from the system's integration catalog, not concatenated verbatim from caller-supplied values.

### 4.2. Child frames cannot re-open permissions blocked by parents

If camera is blocked in the inherited policy from the parent, adding `allow` on the child frame or a broader header in the child cannot remove that restriction. The `allow` attribute adds constraints within parent policy scope, not a parent-override command. [W3C: Permissions Policy, inherited policies](https://www.w3.org/TR/permissions-policy/), [MDN: HTMLIFrameElement.allow](https://developer.mozilla.org/en-US/docs/Web/API/HTMLIFrameElement/allow)

Thus, you cannot set `camera=()` on the parent shell and expect an inner iframe to use camera by adding `allow="camera"`. If business logic needs that widget, a parent profile allowing the necessary delegation path and controlling remaining limits is required.

### 4.3. Child frames can still narrow themselves

A widget can return its own policy blocking microphone and geolocation, or further block camera if unneeded on a specific page. Effective results depend on the entire inheritance chain and target document configuration, not just a single iframe tag on the top page.

With multi-level frame chains, each embedding edge must be identified. Permissions designed for one widget should not accidentally become permissions for everything that widget might embed next.

### 4.4. Iframe navigation is a scenario requiring verification

An iframe can load one origin and then navigate to another origin. Delegation profiles must specify which origins are permitted in the actual document, not just the initial `src` string.

In the sample profile, out-of-allowlist origins must not receive camera just because the frame previously loaded an authorized widget. Acceptance criteria must include navigations and nested frames if the feature supports such behaviors.

## 5. Scripts and boundaries that must not be misunderstood

### 5.1. External scripts loaded into a page still run in the page context

A script loaded from an external origin yet executing directly in the document is subject to the containing document's policy; policies do not partition permissions by where JavaScript files are hosted. [MDN: inheritance of policies for embedded content](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Permissions_Policy#inheritance_of_policies_for_embedded_content)

Hence, `camera=(self)` does not mean only organization-authored code has camera capability. Third-party code running inside the page must also be evaluated according to that page's trust level.

In a shell profile used to delegate camera, `self` is retained in the allowlist so the delegation path is not blocked at the parent. This also means the shell must be protected commensurately; it should not be described as a page forbidden from camera yet still delegating camera to children.

### 5.2. Related mechanisms have different objectives

| Mechanism | Objective to distinguish |
| --- | --- |
| Permissions Policy | Restricts certain browser capabilities of documents and frames |
| User/OS permissions | Decides device or capability access per platform mechanisms |
| CSP | Controls content sources and behaviors per corresponding directives |
| `iframe sandbox` | Applies restrictions to embedded contexts per sandbox configuration |
| CORS | Controls sharing responses across origins per browser mechanisms |
| Server-side authorization | Decides whether a caller may perform an action or access data |

Do not use one header in place of all these objectives. When an iframe fails to work, the cause can also lie in sandbox, device permissions, or content configuration, rather than Permissions Policy.

## 6. Translating business needs into profiles

### 6.1. Inventory before blocking

Suppose the security requirements portal has two page groups:

- Standard pages that only read, search, and author text content.
- Evidence-attachment pages embedding a photo-capture widget from a controlled origin.

The design matrix can be:

| Capability | Standard pages | Capture shell | Approved widget |
| --- | --- | --- | --- |
| Camera | Blocked | Allowed along defined delegation path | Considered for use when both policy and other conditions permit |
| Microphone | Blocked | Blocked | Blocked |
| Geolocation | Blocked | Blocked | Blocked |

Taking a photo does not create a need to record audio or retrieve location. Each capability needs its own rationale; do not open every directive just to make a pilot feature work.

### 6.2. Profiles map to headers

```text
STANDARD_DOCUMENT
  camera=(), microphone=(), geolocation=()

CAPTURE_SHELL
  camera=(self "https://capture.example.test"), microphone=(), geolocation=()

CAPTURE_WIDGET
  camera=(self), microphone=(), geolocation=()
```

The widget profile does not create permission on its own if an ancestor blocked it. It only describes the policy portion the widget document intends within inherited bounds.

These profiles are choices of the sample system. If the product needs microphone or geolocation, business conditions and evidence for that specific capability must be added.

### 6.3. Select profiles from controlled configuration

Do not let query parameters like `?camera=true` or a self-declared role in requests decide to open policies. Profile selection must tie to document routes and system-controlled feature configurations.

If a feature requires user authorization, the server must still check feature and API permissions. A browser profile is not evidence that a caller is permitted to upload or record evidence for a specific resource.

## 7. Specifying testable security requirements

### 7.1. An incomplete requirement

```text
The application must have Permissions-Policy to be safe.
```

This sentence fails to state which documents, which features, which browsers, whether any iframes are delegated, and what results must be observed. Checking only for the header name skips most enforcement conditions.

### 7.2. Baseline requirement for standard pages

```text
REQ-PP-01 — Restricting capabilities of standard documents

Every response producing an HTML document under the STANDARD_DOCUMENT profile
must have an effective policy blocking camera, microphone, and geolocation on
that document and embedded contents bound by the corresponding inheritance path.

Across browsers and directives supported by the system, attempts to use these
capabilities must not bypass policy-set limits, even when the user's environment
has permitted the capability at another level.

Evidence must include the final response to the browser, frame structure, and
execution behavior of each capability under valid verification conditions.
```

### 7.3. Additional requirements

| ID | Content | Acceptance evidence |
| --- | --- | --- |
| REQ-PP-02 | Every opened capability must have an approved document, origin, and business need | Capability matrix and origin catalog |
| REQ-PP-03 | Delegated cross-origin iframes must satisfy parent policy, container config, and child policy simultaneously | Responses and DOM across entire frame chain |
| REQ-PP-04 | Out-of-allowlist origins and non-delegated frames must not receive capabilities outside profile | Untrusted frame and navigation scenarios |
| REQ-PP-05 | System must control syntax and effective policy values after gateway, CDN, and app layers | Actual responses across serving paths |
| REQ-PP-06 | Profiles must not be expanded from caller-supplied arbitrary data | Profile selection flow and requests altering self-declared data |
| REQ-PP-07 | Supported browser set must be cross-checked per directive and frame scenario needed | Compatibility matrix and behavioral results |
| REQ-PP-08 | Errors or lack of support in this mechanism must not be used to skip server permissions or open all capabilities | Error-handling flows and independent authorization requirements |

An exception needing camera must state the exact scope, rather than merely writing "special page omits header". Dropping the entire policy can open unrelated capabilities beyond photo capture.

## 8. Java example: profiles selected from a finite set

The following example only generates header values from defined profiles. It does not depend on a specific web framework and does not directly configure application responses:

```java
import java.util.Objects;

public final class PermissionsPolicyProfiles {

    public enum PageProfile {
        STANDARD_DOCUMENT,
        CAPTURE_SHELL,
        CAPTURE_WIDGET
    }

    private PermissionsPolicyProfiles() {
    }

    public static String headerValue(PageProfile profile) {
        Objects.requireNonNull(profile, "profile");

        switch (profile) {
            case STANDARD_DOCUMENT:
                return "camera=(), microphone=(), geolocation=()";

            case CAPTURE_SHELL:
                return "camera=(self \"https://capture.example.test\"), "
                        + "microphone=(), geolocation=()";

            case CAPTURE_WIDGET:
                return "camera=(self), microphone=(), geolocation=()";

            default:
                throw new IllegalArgumentException("Unknown page profile");
        }
    }
}
```

The returned value must be attached by the web layer to the `Permissions-Policy` HTTP response header before the document-creating response is sent. System-identified routes and features select the profile, not an arbitrary string from the request.

Points to maintain during integration:

- Do not construct allowlists by directly concatenating unapproved origins.
- Do not fall back to an empty string or open policy when profile selection errors.
- Do not assume application-generated headers survive unchanged through CDNs or gateways.
- Do not apply only on successful controllers while missing HTML pages generated by other layers.
- Do not treat these profiles as permissions granted to an account; functional permissions remain server-checked.

A pure string-producing class helps centralize configuration management, yet checking that string is insufficient for acceptance. Actual responses and appropriate browser behavior must still be proven.

## 9. Placing policy on the right responses and documents

### 9.1. Headers belong on document-creating responses

If the frontend is served from a CDN while the Java backend only returns JSON, adding the header to JSON responses does not configure the policy of the previously loaded HTML page. Identify which component produces the document and attach the profile at that exact boundary.

Similarly, a gateway-generated error page does not necessarily traverse the application's header filter. If that page is in requirement scope, the profile must be applied at the component actually emitting the response.

### 9.2. Do not assume all layers handle headers identically

Applications, reverse proxies, and CDNs can add, replace, or remove headers. Integration requirements should specify which component owns the effective value and how duplicate or conflicting declarations are avoided.

Do not pass acceptance using a backend config file if users receive a different value. Observe final responses on relevant serving paths, including cases where caches are used or pages are generated by separate handling paths.

### 9.3. Policy changes by document, not by screen name in an SPA

A single-page application can switch screens without loading a new HTML document. Client-side route transitions or loading fresh JSON does not mean the browser received a new policy for the current document.

If design requires an area with different camera permissions than standard areas, an appropriate document or frame model must be chosen and its lifecycle verified. Do not rely on UI navigation to another screen to conclude the old document's permissions automatically disappeared.

When the server changes profiles, behavior for already-open pages must also be defined. Do not claim updating HTTP config immediately updates all documents already loaded in browsers.

### 9.4. Caches must preserve exact document variants

If HTML responses have multiple profiles, caching mechanisms must properly distinguish designed variants. Do not let a shell with camera capability be mistakenly served for a page supposed to use a camera-blocking profile.

Conversely, a cached copy of a blocking profile can break an approved feature. Criteria must test both protection and correctness of profile delivery, not just a single uncached load.

## 10. Verifying capability behavior

### 10.1. Header presence does not prove enforcement

Support levels for the header and individual directives vary across browsers. MDN reference documentation flags compatibility limits that must be checked prior to adoption. Therefore, requirements must state target browser/version sets and per-feature evidence, rather than inferring a header guarantees behavior across all clients. [MDN: Permissions-Policy, browser compatibility](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Permissions-Policy#browser_compatibility)

If a directive is not enforced in a browser, the result must be accurately reported as a lack of assurance from this layer. Do not treat the server sending a config string as proof the browser blocked it.

### 10.2. Set up conditions for meaningful results

For camera, the environment must have an appropriate secure context and defined test device/permission mechanisms. `getUserMedia()` can fail due to user denial, missing device, or other conditions, so a single failure alone does not indicate policy as the cause. [MDN: MediaDevices.getUserMedia](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia)

A reliable verification design can use two control cases:

```text
Allow control:
  Environment and device permissions are prepared.
  Profile permits exact capability in exact document.
  Operation can succeed under test conditions.

Block case:
  Maintain suitable environment conditions.
  Load document with capability-blocking profile.
  Operation cannot use capability due to constraint under test.
```

For automated environments, test devices or tool-supported emulators can be used per team policy. There is no need to record or store real people's media to prove a profile blocks camera.

### 10.3. Illustrative camera verification snippet

The following JavaScript snippet is for an authorized test page only. It returns observed status and stops tracks immediately if a stream is obtained:

```javascript
async function probeCameraForAuthorizedTest() {
  if (!window.isSecureContext) {
    return { outcome: "invalid-test-context" };
  }

  if (!navigator.mediaDevices ||
      typeof navigator.mediaDevices.getUserMedia !== "function") {
    return { outcome: "api-unavailable" };
  }

  let stream;

  try {
    stream = await navigator.mediaDevices.getUserMedia({
      video: true,
      audio: false
    });

    return { outcome: "obtained" };
  } catch (error) {
    return {
      outcome: "rejected",
      errorName: error.name
    };
  } finally {
    if (stream) {
      for (const track of stream.getTracks()) {
        track.stop();
      }
    }
  }
}
```

On browsers supporting the `camera` directive, a blocking policy can cause the call to reject with `NotAllowedError`. This error name is part of the evidence, not the sole independent proof of cause. [MDN: Permissions-Policy camera](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Permissions-Policy/camera)

The code snippet does not automatically mark PASS for a security requirement. Verifiers still need to know the received profile, position in the frame tree, browser support, and environment permission state. If the user does not respond to a prompt, the harness must classify the pending outcome by design rather than treating it as a successful block.

Camera and microphone must be tested separately if requirements block both. A single call requesting audio and video together that fails does not prove both capabilities are properly blocked.

### 10.4. Scenario matrix for the sample system

| Scenario | Expectation per profile | Primary evidence |
| --- | --- | --- |
| STANDARD page attempts camera | Cannot use camera due to effective policy | Header, document context, and controlled API result |
| STANDARD page attempts microphone | Cannot use microphone due to effective policy | Separate audio capability check |
| STANDARD page attempts geolocation | Cannot obtain location via blocked capability | Corresponding API conditions and behavior |
| Capture shell embeds right widget with suitable `allow` | Widget can proceed to permission prompt or use camera when other conditions pass | Parent/child headers, iframe DOM, and control results |
| Un-delegated cross-origin iframe | Does not receive camera capability outside profile | Missing or mismatched delegation scenario |
| Child frame tries opening camera after parent blocked | Cannot bypass parent restriction | Full policy chain and child behavior |
| Widget navigates to out-of-allowlist origin | Does not carry camera permission beyond granted scope | Post-navigation document origin and API result |
| Nested frame embeds another document | Capable only if full delegation path permits by design | Policies at each embedding edge |
| Browser does not enforce required directive | Record lack of assurance or out-of-finalized-support-scope | Browser version, directive, and observed result |

Capability expectations all sit within defined browsers and conditions. Do not turn the row "can use camera" into a requirement to bypass user refusal or skip other permission checks.

## 11. Policy lifecycle and operational observability

### 11.1. Keep the capability matrix aligned with feature design

When adding audio calls, maps, or a new widget, update the needs matrix. Do not merely edit headers to clear console errors without knowing whether that capability is genuinely product-approved.

A vendor origin change must also be treated as a trust boundary change. Needing to allow one specific host does not create a need to allow all subdomains or all origins.

### 11.2. Do not treat missing reports as proof of zero violations

Consoles, policy inspection tools, or reporting mechanisms can aid investigation when deployment environments support them. Evidence suites must still rely on actual browser capabilities and controlled verification flows.

Zero alerts does not prove a feature is blocked, and zero telemetry events does not prove nobody attempted to use the feature. Observability systems may be unsupported, disabled, or not collecting the path under review.

### 11.3. Responsibility assignment

| Component | Typical responsibility |
| --- | --- |
| Product and security teams | Define required capabilities, profiles, and exceptions |
| Web or application team | Select right profiles for documents and configure iframes |
| Infrastructure/CDN team | Preserve policy on final responses and pages they generate |
| Widget integration team | Confirm origins, frame trees, and embedded content needs |
| Verification team | Check syntax, response variants, and behavior on target browsers |

If two teams both add the header, agree on who owns configuration rather than letting results depend on proxy ordering. If a widget lives on a separate system, that party needs to know their child policy is part of the integration contract.

### 11.4. Managing time-bound exceptions

Exceptions should record which document, which capability, which origin, owner, and rationale. If there is an expiration date or ending event, define how delegation is removed and how the profile is re-verified afterward.

A configuration opened for development should not become a production default simply because the feature works. Accept the intended policy, not merely the widget appearing on screen.

## 12. Common mistakes

### 12.1. Block everything at parent then open at child

This misunderstands the inheritance path. The delegation path profile must be redesigned; child frames lack authority to reverse a restriction inherited from the parent.

### 12.2. Open wildcards to fix all compatibility errors

Allowing all origins erases the boundary needing protection. Identify which feature, origin, and embedding edge lacks configuration or which browser lacks support, then fix that exact piece.

### 12.3. Using old Feature-Policy syntax for the new header

The mechanism previously being named Feature Policy does not mean you only rename the header and keep the old syntax. Use the grammar corresponding to the actual header and verify on supported browsers.

### 12.4. Assuming origin allowlists are script allowlists

Policies apply per document and embedding path, without distinguishing individual JavaScript files loaded into the same context. Trust levels of scripts running in the page must be controlled by appropriate design.

### 12.5. Checking only header names

Headers can have invalid syntax, be altered at proxies, sit on non-document responses, or go unenforced by browsers. Acceptance requires observing both final config and behavior under meaningful conditions.

### 12.6. Using device errors as policy evidence

Missing cameras, user refusals, or insufficient environment conditions can all cause calls to fail. Controls are needed to confirm policy limits are genuinely the cause under test.

## 13. Sample requirement record

A concise record for a document portal can be written as:

```text
Assets and objective:
  Restrict unnecessary browser capabilities of portal documents.

Default profile:
  STANDARD_DOCUMENT blocks camera, microphone, and geolocation.

Business exception:
  CAPTURE_SHELL opens camera path only for widget at approved origin.
  Microphone and geolocation remain blocked.
  Shell is treated as a camera-capable context and must be protected accordingly.

Enforcement:
  Header on document-creating responses, allow on iframes, and matching child policy.
  Origins selected from controlled configuration.
  Server-side functional and data permissions remain independently active.

Acceptance:
  Check final responses, frame trees, navigations, and cache variants.
  Use environment, permission, and device controls for each capability.
  Record exact browsers/versions and directives proven effective.

Lifecycle:
  New features or origins must update matrix and evidence.
  Exceptions have owners; profile changes must consider existing documents.
```

Permissions-Policy achieves its goal when the capabilities of each document and embedded content stay within approved business scope across supported browsers. Security requirements must connect features, origins, inheritance paths, actual responses, and behavioral evidence, while keeping user permission and server authorization checks independent.
