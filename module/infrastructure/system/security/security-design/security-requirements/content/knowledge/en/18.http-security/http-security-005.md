# Content-Security-Policy

## 1. CSP is the browser's enforcement contract for a document

Content Security Policy, commonly abbreviated as CSP, allows a server to declare restrictions that the browser applies when a document loads resources or performs certain actions. A policy can restrict scripts, stylesheets, connections from the page, image sources, form submission targets, and which pages are allowed to embed the document.

In the security requirements module, the goal is not merely having a header named `Content-Security-Policy`. What actions are permitted, what actions must be blocked, which pages are in scope, and what evidence confirms the browser enforced the desired policy must be defined.

Suppose a course management page displays a name entered by an instructor. If an output encoding bug turns the data into markup, a well-designed CSP can block certain unexpected script execution paths. However, CSP does not fix encoding bugs, does not replace authorization, and does not prove every operation on the page is safe.

OWASP treats CSP as an additional layer of defense; applications still need XSS prevention practices such as context-aware encoding and sanitization when permitting HTML content. [OWASP: Content Security Policy Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Content_Security_Policy_Cheat_Sheet.html).

This lesson uses the scenario of a course management HTML page, featuring application-supplied JavaScript and CSS, with no iframes, videos, or workers on that page. Routes with different needs must have corresponding policies; do not copy the sample policy verbatim for the entire platform while ignoring actual functionality.

## 2. Start from risks and resource inventory

Before choosing directives, document the page's resources and behaviors:

| Component | Source and scenario need | Security question |
| --- | --- | --- |
| Initialization JavaScript | A bundle controlled by the application | Which scripts are actively authorized by the server to run? |
| CSS and fonts | Same-origin resources | Are inline styles or third-party fonts needed? |
| Course images | Same-origin resources in the example | Are there image uploads or proxies altering trust boundaries? |
| APIs from the page | Same origin | Are there cross-origin endpoints or WebSockets? |
| Forms | Submit to same origin | Are there payment or SSO flows requiring different targets? |
| Embedding other pages | None in the sample page | Do other routes have video iframes or partner integrations? |
| Page being embedded | Not permitted in the scenario | Is there a need for partner LMS to embed materials? |

The inventory must consider application code, tag managers, support widgets, runtime libraries, and dynamically loaded assets. A same-origin initial bundle can load external scripts later; inspecting HTML source alone is insufficient to understand loading flows.

For student pages that genuinely have videos or iframes, accepted sources and integration data permissions must be identified. Valid functional requirements are incorporated into policy intentionally, rather than expanding to `*` every time a violation appears.

## 3. Read directives by behavior, not by header name

A policy is a semicolon-separated set of directives. The following directives address different control axes:

| Directive | Behavior to specify |
| --- | --- |
| `default-src` | Fallback source for fetch directives that have corresponding fallback rules |
| `script-src` | Scripts and related execution mechanisms per policy |
| `script-src-attr` | JavaScript in event-handler attributes |
| `style-src` | Stylesheets and styles per policy |
| `img-src`, `font-src`, `media-src` | Image, font, and media sources |
| `connect-src` | Connections from page APIs such as fetch/XHR within directive scope |
| `frame-src` | Subdocument sources the page is allowed to load into frames |
| `worker-src` | Worker sources under CSP mechanisms |
| `object-src` | Object/embed sources and related content |
| `base-uri` | Base URL values the document may use |
| `form-action` | Permitted form submission targets |
| `frame-ancestors` | Parent pages permitted to embed this document |

Directives have distinct algorithms and fallback relationships in the specification; not every line can be treated as a host list with identical meaning. [W3C: Content Security Policy Level 3](https://www.w3.org/TR/CSP3/).

### 3.1. `default-src` is not a default for everything

When a dedicated `script-src` is present, its source list is used for that directive without automatically inheriting `default-src`'s source list. Fetch directives missing configuration apply their corresponding fallback chain. [MDN: default-src](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/default-src).

Restrictions such as `base-uri`, `form-action`, and `frame-ancestors` must be considered separately. Do not write a requirement claiming "having `default-src 'none'` bans every action outside the list" without checking which directives actually inherit.

### 3.2. `frame-src` differs from `frame-ancestors`

`frame-src` controls which documents this page can load into an iframe. `frame-ancestors` controls who may embed this page. `frame-ancestors` does not fall back to `default-src`, checks the entire ancestor chain, and is not supported via CSP meta elements. [MDN: frame-ancestors](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/frame-ancestors).

In the course management scenario, both can be locked down to `'none'`. If embedding into a partner's LMS is required, changes on the ancestor side must be evaluated by origin and the full actual embedding chain; allowing a video iframe on a child page does not grant another website permission to embed administrative screens.

## 4. Distinguish allowed sources from authorized scripts

A host-only script allowlist can be overly broad if that host also hosts user-uploaded assets or endpoints serving unsuitable content. A file being same-origin does not prove it is approved application code.

Another design uses nonces or hashes to authorize specific scripts. With a nonce, the server generates an unpredictable value for a response, puts it in the policy, and attaches the same value to scripts controlled by the application template.

```html
<!-- The value below illustrates a single response only; do not use as a static nonce. -->
<script nonce="RnN4XkQxE9k2fBv7sJp3qA=="
        src="/assets/course-app.js" defer></script>
```

The policy for that exact response may contain:

```text
script-src 'nonce-RnN4XkQxE9k2fBv7sJp3qA=='
```

The browser matches the nonce according to CSP rules. Nonces must be generated differently each time a document is served, using a cryptographic random generator, with at least 128 bits of random data before encoding per guidance. [MDN: nonce](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/nonce).

### 4.1. Do not turn nonces into a stamp for untrusted data

Templates only attach nonces to scripts the application actively writes or loads. Do not use middleware that scans all HTML and adds a nonce to every `script` tag: markup injected by untrusted data could also get authorized that way.

Nor should you place unescaped or context-unsuitable user data inside an already-nonced script. If the contents of an authorized script have their meaning altered by data, CSP cannot distinguish which part of that content was the developer's intent.

Script sources must also be controlled by the application. A tag with a valid nonce whose `src` comes arbitrarily from input can grant execution rights to an unintended source.

### 4.2. `strict-dynamic` is a script-loading delegation decision

`'strict-dynamic'` allows trust from scripts authorized by nonce/hash to propagate to scripts loaded by the root script under applicable mechanisms. On supporting browsers, host- or scheme-based source expressions like `'self'` in the same `script-src` no longer act as an additional allowlist the way many expect. [MDN: script-src and strict-dynamic](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/script-src#strict-dynamic).

Therefore, do not add `strict-dynamic` merely to make the policy "more modern". You need to know which root loader is trusted, where it gets script URLs, and whether it can be controlled by data. If the page only needs scripts nonced by the template, the sample policy in this lesson does not need this directive.

When an application has a legitimate runtime loader, the design team can add `strict-dynamic` after evaluating loading flows and the browser matrix. Do not treat adding a keyword as evidence that the loader's trust chain has been evaluated.

## 5. Java example: generating policy and nonce in the same render

The Java 17 example below generates 32 random bytes, equivalent to 256 bits before Base64. Each render of a new document calls the factory exactly once; the result is shared between the header and trusted scripts of that document.

```java
import java.security.SecureRandom;
import java.util.Base64;

public final class DocumentCsp {
    private static final SecureRandom RANDOM = new SecureRandom();

    public record RenderSecurity(String nonce, String policy) {}

    public static RenderSecurity forNewDocument() {
        byte[] randomBytes = new byte[32];
        RANDOM.nextBytes(randomBytes);
        String nonce = Base64.getEncoder().encodeToString(randomBytes);

        String policy = String.join("; ",
                "default-src 'none'",
                "script-src 'nonce-" + nonce + "'",
                "script-src-attr 'none'",
                "style-src 'self'",
                "img-src 'self'",
                "font-src 'self'",
                "connect-src 'self'",
                "media-src 'none'",
                "frame-src 'none'",
                "worker-src 'none'",
                "object-src 'none'",
                "base-uri 'none'",
                "form-action 'self'",
                "frame-ancestors 'none'",
                "report-to csp"
        );
        return new RenderSecurity(nonce, policy);
    }

    private DocumentCsp() {}
}
```

In the HTTP adapter and page template, use the same object:

```java
DocumentCsp.RenderSecurity security = DocumentCsp.forNewDocument();

// Integration example with application-controlled response/template context.
response.setHeader("Content-Security-Policy", security.policy());
response.setHeader("Reporting-Endpoints",
        "csp=\"https://reports.learning.example/csp\"");
response.setHeader("Cache-Control", "private, no-store");
request.setAttribute("cspNonce", security.nonce());
```

The `response` and `request` objects in the integration snippet are objects from an actual web adapter, not APIs defined by the `DocumentCsp` class. The example does not require modifying learning module configurations or dependencies.

The template places `cspNonce` into the nonce attribute of trusted scripts via the template's attribute mechanism. Do not call the factory a second time to get a nonce for the body, as the header and body values would differ.

The sample policy makes concrete assumptions: CSS is a same-origin external stylesheet, no style attributes are needed, no workers/media/frames are used, and page APIs are same-origin. If UI code still relies on inline styles, event-handler attributes, or `eval`, those dependencies must be addressed via a change plan rather than widening the policy automatically.

### 5.1. Nonces and caching must be designed together

Dynamic responses in the example use `private, no-store` so an entire HTML document containing a nonce is not re-served through a shared cache. Do not cache nonce-bearing HTML under a shared policy and assume `Vary: Cookie` guarantees a fresh nonce per response.

If the edge generates nonces, it must generate and attach them consistently to both the header and the exact trusted template locations in the body. Replacing only the header nonce while keeping a cached body causes valid scripts to be blocked; reusing the nonce of an old HTML copy breaks the nonce freshness contract.

For static HTML needing broad caching, a hash-based policy may be more suitable. This decision must be documented alongside build and asset distribution strategies, rather than solving caching by removing script controls.

## 6. Hash-based policy for static content

Hashes authorize based on script content using a CSP-supported algorithm. For inline scripts, the actual bytes placed in the page must match the digest; changing whitespace or different minification can cause the hash to stop matching.

Example computing a source expression from a fixed script snippet in Java:

```java
String trustedBootstrap =
        "document.documentElement.dataset.courseAppReady = 'true';";
byte[] digest = java.security.MessageDigest.getInstance("SHA-256")
        .digest(trustedBootstrap.getBytes(java.nio.charset.StandardCharsets.UTF_8));
String hashSource = "'sha256-"
        + java.util.Base64.getEncoder().encodeToString(digest) + "'";
String scriptDirective = "script-src " + hashSource;
```

This snippet illustrates an inline script whose content equals `trustedBootstrap` exactly, excluding the `script` tags. Releases must update the script and header hash as a single artifact to avoid version skew. Requirements for external script hashes and Subresource Integrity must be designed separately if used.

Do not compute hashes from user-submitted strings and dynamically add them to the policy: that merely changes how untrusted data is authorized. The set of hashed content must originate from approved application artifacts.

Nonces and hashes are two ways to identify trusted code in different release models. They do not replace checking the data sources that authorized code subsequently uses.

## 7. Report-Only observes, enforce blocks

The two headers have different roles:

| Header | Role |
| --- | --- |
| `Content-Security-Policy` | The browser enforces the policy and blocks violating behaviors per directive |
| `Content-Security-Policy-Report-Only` | Evaluates the policy in reporting mode, without turning those violations into blocks under the report-only policy |

A response can simultaneously enforce the current policy and report-only a stricter candidate. The candidate does not relax the enforced policy; resources prohibited by the enforced policy remain blocked. [MDN: Content-Security-Policy-Report-Only](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy-Report-Only).

During transition, clearly document which policy is the protecting baseline and which is experimental. A scanner seeing a Report-Only header must not treat it as proof that out-of-policy scripts are prevented from running.

Do not leave report-only running indefinitely while claiming the requirement "browsers block inline scripts". If the objective is only being observed, requirement status must accurately reflect that gap, along with an owner and gate for moving to enforce.

Functional limits must be tested in enforce mode in an appropriate environment. Report-only helps uncover dependencies, but does not replace a test confirming violating operations truly have no effect when blocked.

## 8. Headers must reach the right document and not be skewed by layers

### 8.1. Prefer distribution via HTTP response headers

A page's CSP must be delivered on the document response needing protection. Placing CSP on a JSON API does not automatically apply that policy to the HTML page fetching the JSON. Similarly, a JavaScript file having headers does not substitute for the policy of the document that loaded it in the manner protected here.

In this lesson's scenario, inventory HTML responses of management screens, login, and error pages with corresponding UIs. Do not test only happy `200` paths and omit error pages generated by proxies or the application.

Meta elements only support a subset of CSP mechanisms and have placement/timing limitations; do not use them to replace headers completely when requirements involve unsupported directives or modes. For `frame-ancestors`, an HTTP header is required as noted in the directives section. [MDN: Content-Security-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy).

### 8.2. Multiple enforce policies act as simultaneous constraints

If both the application and reverse proxy emit enforcing CSPs, the document must satisfy all active policies simultaneously. Adding a header with a broader source list does not relax a stricter prior header. [MDN: multiple content security policies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy#multiple_content_security_policies).

For example, the app allows `connect-src 'self'` while the proxy retains `connect-src 'none'`: same-origin fetches can still be blocked. This is a configuration coordination error, not a reason to add a third policy with `connect-src *`.

Finalize which layer owns dynamic nonce policies, which layers may add other headers, and how final responses are reconciled. When the edge modifies HTML, minifies, or caches bodies, it must preserve the corresponding nonce/hash contract.

### 8.3. Policy revision differs from response nonce

Nonces vary per document; policy revisions represent published configurations. Telemetry should correlate responses with a stable revision without using full nonces as metric labels.

A configuration change at the proxy or CDN is also a change in the effective policy, even if Java code is unchanged. Release gates need to inspect headers and bodies after all layers, not just unit tests for the policy builder string.

## 9. Reporting needs its own endpoint and data policy

In the example, the `report-to csp` directive references an endpoint name declared by the header:

```http
Reporting-Endpoints: csp="https://reports.learning.example/csp"
```

The Reporting API defines name-to-endpoint mapping and out-of-band report delivery. Delivery is best-effort; browser, connectivity, or environmental conditions may prevent reports from reaching the collector. [W3C: Reporting API](https://www.w3.org/TR/reporting/).

Therefore, receiving zero reports does not prove a policy has no violations, and an endpoint receiving reports cannot be used as proof that every page enforced properly.

### 9.1. Distinguish supported reporting mechanisms

The product's browser matrix must document `report-to` support and the chosen reporting mechanism. If `report-uri` is needed to cover a finalized client set, collector design must accept the corresponding format and distinguish it from the Reporting API. Do not assume both mechanisms send the exact same JSON schema.

Do not open a fallback weakening `script-src` just to support reporting. Reporting capability and resource blocking are two criteria that must be tested separately.

### 9.2. The collector receives untrusted data

A report can be forged or replayed. Collectors need limits on body size, reports per batch, ingestion rate, field length, and retention period. Do not execute report contents, do not use URLs inside reports as commands for the server to fetch, and do not treat reports as authoritative audits of user identity.

After normalization, the system can store a small internal event:

```json
{
  "event": "CSP_VIOLATION_OBSERVED",
  "policyRevision": "course-management-csp-4",
  "routeGroup": "course-management",
  "effectiveDirective": "script-src-elem",
  "disposition": "enforce",
  "blockedResourceClass": "inline"
}
```

This is an illustrative internal event schema, not a claim that all browsers send this exact structure. The collector adapter must transform supported source formats into the product's observability schema.

### 9.3. Avoid putting private data into the reporting channel

Reports can involve document URLs, referrers, original policies, or details of blocked resources. Application URLs should not carry tokens or personal data; the collector must still validate, minimize data, and mask information per policy rather than assuming all fields were sufficiently sanitized by the browser.

Enabling `report-sample`, if needed, must be evaluated separately because samples can contain snippets of executed content or page data. The sample policy does not need this option to achieve the goal of blocking unauthorized scripts.

Metrics should be grouped by directive, route group, policy revision, and disposition with bounded value sets. Do not put raw URLs, nonces, or entire per-response policies into unbounded labels. Reports may contain noise from extensions or legacy code; triage before expanding permitted sources.

## 10. From risk objectives to concrete requirements

For the course management page in this lesson, the following requirements can be specified:

| ID | Requirement | Acceptance evidence |
| --- | --- | --- |
| SR-CSP-01 | HTML routes in scope have an approved enforce policy and clear owner | Route catalog along with actual responses through gateway/CDN |
| SR-CSP-02 | Scripts execute only under the chosen nonce or hash model; arbitrary inline scripts or out-of-policy string-to-code disallowed | Valid script, missing/wrong nonce, and execution mechanism test cases |
| SR-CSP-03 | Nonces generated by CSPRNG, minimum 128 bits before encoding, rotated per response, matching header/body | Generator source review, multiple responses, and nonce matching checks |
| SR-CSP-04 | Nonces attached by templates only to trusted scripts, never derived from input or bulk-injected into arbitrary HTML | Template/renderer inspection and untrusted markup fixtures |
| SR-CSP-05 | Style, image, font, connection, and other resource sources match each page group's inventory | Required resource matrix and out-of-set source test cases |
| SR-CSP-06 | `base-uri`, `form-action`, and `frame-ancestors` have explicit decisions; do not mistakenly rely on default-src | Base, submit, and page-embedding behavior checks |
| SR-CSP-07 | Report-Only does not count as fulfilling blocking requirements; candidates have a gate to transition to enforce | Rollout records and browser cases distinguishing both modes |
| SR-CSP-08 | All header-emitting layers coordinate so final policy is not lost, nonce-skewed, or conflicting | Raw header and HTML readback after actual delivery path |
| SR-CSP-09 | CSP reports treated as untrusted input with resource limits and private data minimization | Malformed/oversized/repeated collector cases and retention checks |
| SR-CSP-10 | Cache policy does not reuse nonces against contract and does not skew header/body | Cache hit/miss, multi-user, and multi-node cases per architecture |
| SR-CSP-11 | Source or loader exceptions have owner, rationale, scope, and review date | Exception registry and policy change gates |
| SR-CSP-12 | XSS encoding/sanitization and authorization continue to be verified independently of CSP | Baseline control evidence and report-independent test cases |

Terms like "trusted scripts" and "pages in scope" must map to concrete artifacts/routes. A requirement stating only "enable strict CSP" fails to tell reviewers how scripts are authorized, functional scope, or rejection criteria.

If third-party resources are needed, source requirements must specify purpose and permissions. An analytics provider allowed to load scripts can run in the page context with significant capabilities; adding a host to CSP does not replace evaluating the data that script can access.

## 11. Rollout roadmap with clear gates

### 11.1. Audit and fix unnecessary dependencies

List inline event handlers, inline scripts/styles, runtime loaders, and features using string-to-code. Move handlers like `onclick` to listeners inside trusted bundles; keep data out of code wherever possible. For user-authored HTML, continue using sanitizers per the content contract.

Do not keep a broad dev configuration and carry it straight into production. Dev servers, hot reload, and source maps have distinct needs; per-environment policies must be separated while retaining corresponding owners and data bounds.

### 11.2. Observe candidates while knowing the current baseline

Emit candidates via Report-Only, tagged with revision and a resource-bounded collector. Run critical functional flows: login, opening courses, saving changes, expired sessions, and error pages.

Each violation group must be classified as a valid dependency, deployment error, untrusted input, or noise. Do not simply take the `blockedURL` list and add everything to the allowlist; a blocked resource may be the exact behavior the policy is meant to prevent.

### 11.3. Enforce by page group and browser matrix

Select page groups with clear inventories to enforce, then expand per plan. Gates must include passing valid functional cases and blocked violation cases across the product's committed browser/version matrix.

Newer directives may not share uniform support across all clients. Effective policy, including fallbacks, must be evaluated rather than just checking header syntax on one modern browser. Do not add `'unsafe-inline'` or `'unsafe-eval'` globally to silence compatibility errors without a concrete risk decision.

### 11.4. Maintain a recovery path without losing the baseline

If a candidate breaks functionality, you can revert to a known enforce policy within the release plan scope. Do not turn rollback into deleting all CSP or opening wildcards indefinitely.

Exceptions must be tied to specific routes/resources and have review dates. If an origin must be added, verify who controls the domain and which endpoints on that origin can serve executable content. An origin permitting arbitrary uploads is not equivalent to a release-team-managed artifact repository.

## 12. Designing browser acceptance cases

This section describes evidence needed during product implementation; it does not assert the tests below have already been run in this lesson.

### 12.1. Check headers and nonces first

Fetch multiple fresh responses of the same route through the actual delivery path. For each response, parse the policy and HTML to confirm trusted script nonces match the source expression; values must be fresh across responses per contract. Inspect nonce generation source code, as a small sample without duplicates does not prove randomness quality.

Do not simply match the string `nonce-` and mark PASS. Distinguish enforce headers from Report-Only, additional proxy policies, unrequired or unauthorized scripts, and HTML copies served from cache.

### 12.2. Sample behavior matrix

| Case | Action in test environment | Expectation under sample policy |
| --- | --- | --- |
| C1 | Script `/assets/course-app.js` with response nonce | Executed and valid functionality works |
| C2 | Inline script without nonce | Does not execute when enforced |
| C3 | Script with different nonce or nonce from prior response | Not authorized by current response |
| C4 | Event-handler attribute like `onclick` added to fixture | Handler does not execute per policy |
| C5 | Script without nonce even if same-origin | Not auto-authorized merely for being same-origin |
| C6 | Connection from page to out-of-inventory origin | Blocked per sample `connect-src` |
| C7 | Document adds unpermitted base URL | Base is not applied per policy |
| C8 | Form submits to out-of-set origin | Blocked per `form-action` |
| C9 | Another page attempts to embed management screen | Blocked per `frame-ancestors` |
| C10 | Sample page attempts to load iframe/video/worker | Blocked; routes with different needs must have separate contracts |
| C11 | Same violating fixture in Report-Only and enforce | Distinguish observation from actual blocking |
| C12 | App and proxy headers both carry policies | Final effect matches simultaneous constraints, not additive allowlists |

For inline script fixtures, a harmless marker can be used, such as a snippet setting `document.documentElement.dataset.cspProbe = 'executed'`. When expecting a block, the marker must not appear from that script executing. Also observe events/console and functional state to distinguish CSP blocking from another JavaScript error.

Fixtures must be loaded or injected through an appropriate context so the browser actually applies CSP. Typing a command directly into privileged developer tools is not equivalent to a document-loaded script, so do not use it as sole proof of enforcement.

### 12.3. Verify nonces are not accidentally granted to untrusted markup

Feed a test-safe markup marker into test input, then verify the renderer still encodes/sanitizes per contract and does not attach a nonce to scripts arising from data. This case tests two separate layers: data must not become executable markup, and nonce issuance must not validate markup outside templates.

If the application needs rich text, check HTML after the sanitizer before rendering as well as browser behavior. CSP is no reason to let a sanitizer keep executable elements business logic does not need.

### 12.4. Test reporting and functionality together

Trigger a known violation to verify the collector receives it via the right mechanism, without forcing functional tests to wait on instant reports as a delivery guarantee. Local events and blocking behavior can be verified separately, checking the reporting path separately over an appropriate observation window.

Verify report-only and enforce are properly categorized in telemetry. Zero reports can mean a good policy, browsers unable to send, or a broken collector; observability pipeline health signals are needed to tell them apart.

Valid flows must continue working under enforce: permitted forms submit, permitted APIs are called, and trusted scripts execute. A policy that blocks everything while making the page unusable does not meet security requirements tied to functionality.

## 13. Limitations and assumptions to avoid

**CSP does not replace server access controls.** Non-browser clients can send HTTP directly. Endpoints must still verify authentication, object/field authorization, and business rules.

**CSP does not make every same-origin source trustworthy.** Uploads, endpoints returning dynamic content, or loaders taking URLs from input must be evaluated by how they are used. Source policies do not replace an executable content inventory.

**CSP is not a comprehensive data firewall.** `connect-src` controls connections within directive scope, not proving every channel to exfiltrate data from the page is eliminated. Capabilities of authorized scripts, remaining allowed sources, and other behaviors still require evaluation.

**A report does not prove a user is under attack.** It may stem from bugs, legacy code, extensions, or forged data sent to the collector. Investigation must rely on context and multiple pieces of evidence.

**Having CSP does not imply a strict script policy.** Wildcards, arbitrary inline permissions, or an image-only policy do not prove the goal of preventing unexpected script execution has been met.

**Do not fix errors by opening entire origins or schemes.** Every source list change must tie to a need and owner. Blocked valid resources are inputs to adjust design, not proof all restrictions must be removed.

**One header check does not cover full delivery.** Error pages, rare routes, deployment regions, CDN caches, and proxy nodes may differ in configuration. Acceptance scope must adhere to the inventory.

## 14. Practice exercise

A learning platform has a management page using an internal bundle, a learning page with a vendor video iframe, and a login page with a same-origin form. Currently operations wants to emit a single policy with `script-src * 'unsafe-inline'` to avoid compatibility errors.

Propose a design with the following outputs:

1. Separate inventories and control objectives of the three page groups, identifying which source needs genuinely differ.
2. Choose nonces or hashes for scripts in each render model; describe how header/body or artifacts stay consistent.
3. Explicit decisions for `base-uri`, `form-action`, `frame-src`, and `frame-ancestors`.
4. Write three testable requirements, each linked to a risk and at least two browser behavior cases.
5. Design a Report-Only to enforce rollout with a data- and resource-bounded collector.
6. Specify the baseline policy retained during rollback and how third-party source exceptions are controlled.

Results must clarify authorized behaviors, where policy is emitted, and evidence of proper browser enforcement. Content-Security-Policy delivers value when it becomes a concrete contract for each document group, maintained alongside templates, assets, caches, and release processes.
