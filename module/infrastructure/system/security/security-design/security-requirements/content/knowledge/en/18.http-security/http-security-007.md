# Referrer-Policy

## 1. The security problem to solve

When a browser loads a resource or navigates from the current page to another page, the request may include a Referer header indicating the origin of that action.

If the source contains sensitive paths or query parameters, this information may reach a system that does not need to know it.

Example source page URL:

```text
https://portal.example/reports/customer-482?case=internal-review
```

This page contains links to a support service, images from a vendor, or tracking resources. If the request sends both the path and query of the source page, the receiver can learn the customer ID or internal processing context.

Referrer-Policy is the mechanism for an application to specify how much source information is sent in related requests. The response header name is spelled `Referrer-Policy`; the historical request header name is `Referer`, spelled missing one `r`. The mechanism and naming are described in the [Referrer-Policy header documentation](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Referrer-Policy).

For security requirements design, the question is not just "is the header present", but:

> Which targets are allowed to know what about the source URL, in which types of requests, and is that decision maintained across all request-generating paths?

### 1.1. Assets and consequences

Data that can become sensitive when placed in source URLs:

- Case IDs, customer IDs, or order numbers.
- Search keywords revealing personal information.
- Internal project names in the path.
- Tenants or organizations identifiable in the hostname.
- Temporary tokens or recovery codes if the system places them in the query.
- Business details that do not need to be shared with asset providers.

Consequences do not necessarily involve account takeover. Simply having business metadata appear in third-party logs can violate data minimization requirements.

### 1.2. Do not put secrets in URLs and rely solely on the header

Referrer-Policy addresses only one channel transmitting source information. It does not remove URLs from history, original receiving server logs, telemetry, or JavaScript running on the page.

Therefore, design should minimize sensitive data in URLs from the start. If a protocol forces temporary codes in URLs, lifecycle, code consumption, third-party assets, and URL-recording channels must be managed under separate contracts.

## 2. Distinguishing source URL, target URL, and origin

### 2.1. The target URL is still sent to the target server

Consider the action:

```text
Source page:
https://portal.example/account?view=private

Target link:
https://support.example/help?ticket=123
```

Even when no Referer is sent, the `support.example` server still receives the path and query of the request sent to it.

If the application actively puts sensitive data into the target URL, such as:

```text
https://support.example/help?sourceUrl=<full-source-URL>
```

then Referrer-Policy does not strip that `sourceUrl` parameter.

Requirements must distinguish "not sending referrer metadata" from "not sending sensitive data by any means".

### 2.2. Origin is not the full URL

Given the example:

```text
https://portal.example:8443/reports/42?view=private#details
```

the corresponding origin consists of scheme, host, and port. An origin-only referrer form can be serialized as:

```text
https://portal.example:8443/
```

Path and query information are no longer present in the origin-only representation.

However, the origin can still disclose data. If the tenant sits in the hostname such as `tenant-a.portal.example`, sending just the origin still shares an indicator of that tenant.

### 2.3. Same-origin does not mean same organization

The following URLs differ in origin from `https://portal.example`:

| URL | Differing factor |
|---|---|
| `https://api.portal.example` | Host |
| `https://portal.example:8443` | Port differs from default HTTPS port |
| `http://portal.example` | Scheme |

A subdomain owned by the same company can still be cross-origin. Conversely, multiple paths served by different teams can share the same origin.

Therefore, policy selection must be based on actual data boundaries and architecture, not merely organizational naming.

### 2.4. "Full" in Referer has limits

URLs used as referrers have fragments and user/password info stripped. "Full" in the comparison below means it may include path and query, not every component of the original URL. This rule is in the [W3C referrer stripping algorithm](https://w3c.github.io/webappsec-referrer-policy/#strip-url).

Do not infer that fragments are a safe place to store secrets. Scripts on the page can still read them and transmit them over another channel.

## 3. Comparing policy values

The table below uses a typical HTTPS source page and three target types. "Full" is the stripped source URL as described above; "Origin" omits path/query; "None" means no Referer is sent.

| Policy | Same origin | Cross-origin over HTTPS | Public HTTP target |
|---|---|---|---|
| no-referrer | None | None | None |
| same-origin | Full | None | None |
| origin | Origin | Origin | Origin |
| strict-origin | Origin | Origin | None |
| origin-when-cross-origin | Full | Origin | Origin |
| strict-origin-when-cross-origin | Full | Origin | None |
| no-referrer-when-downgrade | Full | Full | None |
| unsafe-url | Full | Full | Full |

Value semantics are defined in the [W3C Referrer Policy specification](https://w3c.github.io/webappsec-referrer-policy/#referrer-policies).

This is the level of information the policy permits, not a guarantee that every actual request always carries that header. Request conditions, browser state, or privacy settings may cause less information to be sent. Special cases such as trusted local addresses are not modeled by this public HTTP column.

### 3.1. Do not rank every policy on a single simple scale

Two requirements can differ:

- Do not share path/query with external targets.
- Do not send any source information to unprotected targets.

One policy may perform better on the first criterion yet worse on the second. Thus, do not merely label policies "strong" or "weak" without specifying the data and targets being evaluated.

When reviewing an exception, record precisely which additional components it exposes and to where.

### 3.2. Do not implicitly depend on defaults

Even though browser environments have default policies, product requirements should explicitly declare the expected value and verify it on the supported client set.

If you only write "use browser default", an environment change or another configuration can cause behavior to diverge from the product's data commitments.

Nor should a misspelled value be treated as a successful security configuration. Header checks must verify exact name, exact value, and actual effect.

## 4. Selecting policies from data requirements

Choices in this section are design examples for a hypothetical product, not mandatory policies for every application.

### 4.1. Typical public pages

A content page may need:

- Keep path info for some internal navigation analytics.
- Do not send path/query externally.
- Do not send referrers when navigating from HTTPS to public HTTP.

Per the matrix above, this requirement group can fit:

```http
Referrer-Policy: strict-origin-when-cross-origin
```

Yet if hostnames contain sensitive tenants, sharing the origin still requires evaluation. Do not pick this policy merely because the name contains the word `strict`.

### 4.2. Sensitive account and profile pages

If a page has no need to send source info for any request, one design choice is:

```http
Referrer-Policy: no-referrer
```

This also affects same-origin requests per the matrix, so features relying on Referer must be evaluated before rollout.

Requirements should not apply only to main page URLs. Error pages, session-expired states, or intermediate screens can also contain sensitive context and trigger outbound requests.

### 4.3. Keep referrers within the same origin only

If the product needs internal source info yet has no reason to share origins externally, you can evaluate:

```http
Referrer-Policy: same-origin
```

Note that "internal" here is tied to origin. Path/query can still reach other endpoints on the same origin, including endpoints with logs or telemetry managed by other teams.

Data minimization requirements must consider those locations as well.

### 4.4. Minimal origin for all permitted requests

A product may only need to know the source site, without path/query even on same-origin. In that case `strict-origin` is an option to consider.

What matters is describing the need first and then consulting the semantics table. Do not choose a policy out of habit and then try to argue every flow needs that behavior.

### 4.5. Exceptions must have owners

If an integration requires a more detailed referrer, specify:

- Which component needs the information.
- Receiving target and which data fields may appear.
- Why a clearer authentication or metadata-passing mechanism is not used.
- Scope of pages or requests where it applies.
- Data approver and review date.
- Verification criteria ensuring sensitive pages are unaffected.

Do not change site-wide policy to `unsafe-url` just to fix an insufficiently analyzed integration.

## 5. Delivering policies to browsers

### 5.1. Response header

An HTML response may contain:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Referrer-Policy: no-referrer
```

The design may select edge, web server, or middleware to manage the header. An authoritative configuration source must be defined to prevent multiple layers from independently attaching different values.

This is a response header. It does not erase a Referer already present in the incoming request to the server. Thus, setting `no-referrer` on a landing page does not undo data that landing page already received.

### 5.2. Meta in HTML

A representation inside the document:

```html
<head>
  <meta name="referrer" content="no-referrer">
  <title>Account information</title>
</head>
```

This is `meta name=referrer`, not an arbitrary `http-equiv`.

If choosing the meta mechanism, place it early before resources that can initiate requests and verify when it takes effect. Adding meta after requests have started does not retract already-sent information.

To reduce confusing configurations, a project may mandate headers as the primary source, with meta appearing only in explicitly designed cases.

### 5.3. Element-level attributes

A specific link can select:

```html
<a
  href="https://support.example/help"
  referrerpolicy="no-referrer"
>
  Open support page
</a>
```

An image resource can also carry a per-element policy:

```html
<img
  src="https://assets.example/banner.png"
  alt="Support information"
  referrerpolicy="no-referrer"
>
```

These HTML mechanisms are described in the [HTML Standard on referrer policy attributes](https://html.spec.whatwg.org/multipage/urls-and-fetching.html#referrer-policy-attributes).

If the goal is for the entire page to send no source info, attaching the attribute on one individual link does not cover the remaining requests.

### 5.4. rel=noreferrer and noopener

For a link opening a new tab, one can use:

```html
<a
  href="https://support.example/help"
  target="_blank"
  rel="noopener noreferrer"
>
  Open support in new tab
</a>
```

In design, distinguish the requirement to omit referrers from the requirement to control the window opener relationship. Do not replace a requirement with an attribute name without defining the objective.

An external-link wrapper can unify both per application policy. However, that wrapper still needs to validate target URLs and render labels safely; Referrer-Policy does not handle those responsibilities.

## 6. Overrides and effective policy

### 6.1. Document header is not an immutable floor

There are multiple configuration points: response headers, meta tags, HTML attributes, per-request options, and handling across navigation chains.

Do not assume all mechanisms always combine by a "strictest value wins" rule. The standard does not prohibit every transition to a less restrictive policy. HTML also defines signals by processing context rather than a simple comparison. See [W3C policy downgrade section](https://w3c.github.io/webappsec-referrer-policy/#downgrade) and [processing rules in HTML](https://html.spec.whatwg.org/multipage/urls-and-fetching.html#referrer-policy-attributes).

Design consequence: if page policy is a security requirement, overrides application code can create must be inventoried, not just checking server headers.

### 6.2. Example of fetch with its own policy

```javascript
async function loadStatus() {
    const response = await fetch("/api/status", {
        method: "GET",
        referrerPolicy: "no-referrer"
    });

    if (!response.ok) {
        throw new Error("Unable to load status");
    }

    return response.json();
}
```

`referrerPolicy` is a request option in the Fetch API; it differs from manually setting a header named `Referer`. The Fetch Standard describes this option in [RequestInit and Request class](https://fetch.spec.whatwg.org/#request-class).

The example does not define cookie policies, API permissions, or caching. If the feature needs those constraints, they must be specified separately.

A project may stipulate that fetch wrappers disallow callers from arbitrarily choosing policies less restrictive than the page's data classification. That rule must be enforced in code and paths bypassing the wrapper must be checked.

### 6.3. Do not treat cookie-less requests as referrer-less

`credentials` and `referrerPolicy` are separate request options in the [Fetch Standard](https://fetch.spec.whatwg.org/#request-class).

A request sending no credentials can still disclose source info if policy allows. Conversely, omitting Referer does not stop a request from carrying credentials under cookie or other authentication policies.

When the requirement is "do not share data with third parties", inventory all data transmission channels rather than changing just one option.

### 6.4. Application's allowed policy set

An application does not need to open every standard value to every component.

Example internal policy permitting only:

```text
Public pages: strict-origin-when-cross-origin
Sensitive pages: no-referrer
Exceptions: must be identified and managed separately
```

This set is a choice of the hypothetical product. Its benefit is reducing the number of configurations to understand and reducing the risk of a component picking `unsafe-url` to "make an integration work".

## 7. Redirects, iframes, CSS, and multi-page apps

### 7.1. Track each redirect hop

Consider a flow:

```text
Account page
    → internal redirect link
    → tracking service
    → support page
```

If one hop has already received sensitive info, a policy at a later hop cannot erase that data from the earlier hop's logs.

In Fetch, a redirect response can update policy before the next request. Thus, do not observe only the final request and conclude the entire chain is safe. The update mechanism is described in the [Referrer Policy redirect algorithm](https://w3c.github.io/webappsec-referrer-policy/#set-requests-referrer-policy-on-redirect).

For requirements design, document allowed hops and the maximum info each hop may receive.

### 7.2. Iframes have separate document boundaries

`referrerpolicy` can be set on an iframe to control the frame-loading request per element rules.

However, do not infer that every request initiated by the inner document is permanently governed by an attribute on the parent page. Content inside the frame has its own environment and related policy.

When embedding an external page in a sensitive area, requirements must consider both info sent when loading the frame and data exchanged via `postMessage`, URLs, or integration scripts. Adding `referrerpolicy` alone does not prove the overall integration does not read parent page data.

### 7.3. CSS can initiate requests

Requests do not come only from `a` tags or JavaScript `fetch`. Stylesheets can reference images, fonts, or other resources.

External stylesheets can apply policy from their own responses; inline CSS uses the host document's context. This is highlighted in the [documentation on CSS integration](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Referrer-Policy#integration_with_css).

Design consequence: do not limit the inventory to user-clicked links. Requests fired automatically on page load or UI updates must be observed.

### 7.4. SPAs navigating to sensitive screens

An SPA may load a public shell and then transition to a screen with a sensitive URL without receiving a new HTML response.

Page-group requirements must account for that model. Do not assume a client-side route automatically gets its own response header merely because the address bar path changed.

One can choose a shell policy that satisfies sensitive screens, separate documents, or implement an explicitly designed mechanism. Requests fired immediately after route transitions must be tested, not just initial load.

### 7.5. Error documents and callbacks

The following pages may be generated by different components:

- 404 or application error pages.
- Maintenance pages from the edge.
- Post-login callbacks.
- Account recovery pages.
- Upload or download result pages.
- HTML from a sub-service.

If a page can contain sensitive information or trigger outbound requests, it must be classified within policy scope. A header existing only on the homepage controller does not adequately protect the system.

## 8. Limitations and relations with other controls

### 8.1. Not an authentication or complete CSRF defense

Referer can be missing or reduced for legitimate reasons. Non-browser clients are also not trustworthy evidence just because they self-send a source header.

Therefore:

- Do not use Referer presence as proof of an authenticated user.
- Do not grant object permissions just because the referrer belongs to the application's domain.
- Do not design CSRF protection relying solely on every request definitely carrying a full referrer.
- If the system uses request origin checks as an additional layer, behavior with missing or truncated data must be specified.

Tightening Referrer-Policy can expose improper backend dependencies. Remediation must rely on the feature's authentication and CSRF defense design, not by loosening site-wide policy by default.

### 8.2. Does not replace CORS or CSP

Referrer-Policy focuses on source info sent with requests. CORS concerns permission to share responses with code under the browser model; CSP controls content behaviors and sources per its directives.

Omitting Referer does not mean the request is blocked. A tracking pixel can still load, and the receiver still sees other request data per relevant mechanisms.

If the goal is not loading third-party assets, sources and integrations must be controlled, not just referrer metadata.

### 8.3. HTTPS does not hide info from the receiver

HTTPS protects data on the transport hop, yet the request receiver can still see headers sent to it.

Do not conclude that sending a full referrer to a partner over HTTPS carries no privacy risk. You need to know whether the partner needs that data, where it is stored, and what handling policies apply.

### 8.4. Does not stop in-page scripts from actively sending URLs

A script with access to page data can send URLs or metadata via query, body, or telemetry. The `no-referrer` header does not stop all those channels.

Thus, sensitive pages need script and third-party integration controls per the threat model. Referrer-Policy reduces one leakage channel, rather than acting as a comprehensive anti-exfiltration barrier.

## 9. Java example: mapping policy by page type

The Java 17+ example below illustrates selecting header values from trusted route metadata. It does not depend on a specific web framework.

```java
import java.util.Objects;

public final class PageReferrerPolicies {
    public enum PageClass {
        PUBLIC,
        SENSITIVE
    }

    public enum Policy {
        NO_REFERRER("no-referrer"),
        STRICT_ORIGIN_WHEN_CROSS_ORIGIN(
                "strict-origin-when-cross-origin"
        );

        private final String headerValue;

        Policy(String headerValue) {
            this.headerValue = headerValue;
        }

        public String headerValue() {
            return headerValue;
        }
    }

    private PageReferrerPolicies() {
    }

    public static Policy forPage(PageClass pageClass) {
        Objects.requireNonNull(pageClass, "pageClass");

        return switch (pageClass) {
            case PUBLIC ->
                    Policy.STRICT_ORIGIN_WHEN_CROSS_ORIGIN;
            case SENSITIVE ->
                    Policy.NO_REFERRER;
        };
    }
}
```

An HTTP adapter can apply the concept:

```text
pageClass = classification from application-managed route config
policy = PageReferrerPolicies.forPage(pageClass)
response.setHeader("Referrer-Policy", policy.headerValue())
```

Accompanying requirements:

- `pageClass` does not come from query parameters or client-declared headers.
- The value is not an arbitrary string reflected into the response.
- Unclassified routes do not automatically fall into a high-sharing exception.
- The edge does not add a different value after the application has attached the header.
- Templates, element attributes, and fetches do not accidentally relax the decision.
- Error page generation and SPA shells are also in scope.

Code only manages policy selection. Effective evidence still requires observing actual responses and browser-generated requests.

## 10. Specifying testable requirements

### 10.1. Vague statement

> The system must have Referrer-Policy to protect data.

This statement fails to specify which data is prohibited, receivers, page scope, or allowed overrides.

### 10.2. Requirement for sensitive pages

> All documents belonging to account, internal case, and access recovery page groups must emit the `no-referrer` policy before assets are initiated. Application code must not set a different policy for requests originating from those pages, barring an identified exception. Acceptance criteria are that scoped test requests carry no Referer, even when the source has marker paths and queries.

Specific route lists or classification rules must be filled in per product architecture.

### 10.3. Requirement for normal pages

> Classified public pages use `strict-origin-when-cross-origin`. For cross-origin HTTPS targets in the test suite, the source page's path/query must not appear in Referer. Pages with sensitive hostnames must be evaluated separately before applying a policy that permits sending the origin.

This is a clearer data requirement than a statement checking only for header existence.

### 10.4. Configuration and exception requirements

> The header has one authoritative configuration source. All referrer meta tags, `referrerpolicy` attributes, `rel=noreferrer`, and JavaScript `referrerPolicy` options must adhere to the page classification. Exceptions have an owner, rationale, target scope, and verification criteria; no dynamic overrides controlled by untrusted data.

### 10.5. Traceability template

```text
ID: HTTP-REF-01
Asset:
    case context and identifiers embedded in source URLs
Risk:
    information enters third-party logs or telemetry
Scope:
    pages classified as SENSITIVE
Rules:
    no-referrer
    no overrides outside controlled list
Enforcement points:
    response header + templates + request wrappers
Evidence:
    actual responses and Referer at controlled test endpoints
Owners:
    application team, edge team, and relevant integration owners
```

This template is merely an expression format; ID conventions and page lists must fit the real system.

## 11. Risk and acceptance criteria matrix

| Risk | Requirement | Evidence |
|---|---|---|
| Case path/query reaches external parties | Do not share those components | Receiving endpoint sees no marker in Referer |
| Hostname contains tenant | Evaluate origin as well | Select policy matching hostname classification |
| Sensitive page protected on only one link | Cover all request-initiation paths | Check navigation, assets, and fetch |
| Component relaxes policy | Manage overrides | No overrides outside permitted scope |
| Header altered by edge | One authoritative config source | Responses over actual network path have exact value |
| Redirect leaks data at intermediate hop | Check each hop | Test logs contain no data beyond permitted level |
| Error page missing policy | Cover relevant error documents | Representative responses match classification |
| Script sends URL in body | Control telemetry separately | Payloads contain no out-of-contract data |
| Backend relies on full referrer for permissions | Separate authorization from source metadata | Missing referrer creates no bypass |
| Test data becomes a real leak | Use synthetic markers | Never send real tokens or records to test targets |

## 12. Designing browser verification

The following scenarios are criteria to use during deployment, not test results already run for a specific application.

### 12.1. Use sources with synthetic markers

Example:

```text
https://portal.example/test/referrer-marker?case=ref-check-007
```

The marker contains no real information yet suffices to determine whether path/query was sent.

Create controlled test targets:

- Same origin.
- Different subdomain.
- Cross-origin HTTPS.
- Public HTTP target in a test environment when downgrade evaluation is needed.
- Multi-hop redirect chain.
- Endpoints receiving requests from images, links, and fetch.

If the browser blocks an HTTP request due to another mechanism, record accurately that the request did not occur. Do not infer Referrer-Policy stripped the header merely from observing no request.

### 12.2. Verify both policy and behavior

Two layers of evidence:

1. HTML or resource response carries the expected policy after passing through proxy/CDN.
2. Requests to test targets carry no more source info than product policy permits.

Seeing the header on the page alone does not prove a specific request was not overridden.

Conversely, seeing no Referer in a strongly privacy-hardened browser profile does not prove the server emitted the right header. Both must be combined.

### 12.3. Do not use curl to simulate full browser policy

An HTTP client can help check response headers, yet does not natively process HTML, meta tags, element attributes, and navigation policies like a browser.

Manually adding a Referer to a request and receiving a response does not tell you how browsers will compute the referrer.

To verify browser-side semantics, a browser in a controlled environment with suitable observation endpoints is needed. Record engine, version, and relevant settings when that evidence must be archived.

### 12.4. Result matrix for sensitive page policy

For a product policy of `no-referrer`:

| Scenario | Accepted result |
|---|---|
| Click same-origin link | No Referer sent |
| Click cross-origin link | No Referer sent |
| Load image from test target | No Referer sent |
| Contract-compliant fetch from page | No Referer sent |
| Component adds out-of-policy override | Detected or prevented per project mechanism |
| SPA route transition | Still satisfies sensitive screen policy |
| Error page with marker in URL | Does not trigger requests leaking marker via referrer |
| Multi-hop redirect | No hop receives data exceeding permitted level |

For other policies, replace expected results with the corresponding matrix and verify URL components permitted to be retained as well.

### 12.5. Verify business dependencies

Tightening policy can affect analytics, hotlink protection, or legacy integrations relying on page origin.

Criteria must cover:

- Valid navigation keeps working.
- APIs do not rely on referrer to grant out-of-design permissions.
- CSRF defenses have defined behavior when metadata is missing.
- Analytics receives only permitted data.
- External links do not require loosening policy for the entire page.
- Integration errors are handled via proper contracts, without auto-falling back to `unsafe-url`.

This tests correctness of both security and functional requirements, not an excuse to keep unnecessary data sharing.

## 13. Operations and configuration changes

### 13.1. Avoid differing configurations across layers

An application may set `no-referrer` yet the CDN adds another value. An old template may add meta contradicting classification. A frontend library may issue fetches with custom options.

Define ownership for:

- Per-page-type policies.
- Headers at edge and origin.
- Templates or application shells.
- External-link components.
- Fetch wrappers.
- Integration exception list.

When changing one layer, test related request-creating paths rather than only reviewing server config diffs.

### 13.2. Caching and stale responses

If HTML is cached, updating headers at origin may not appear immediately on real client paths. Caches at edge, browsers, or service workers must all be considered per architecture.

Rollout plans must specify when the new policy takes effect and how cached responses are verified. Do not conclude rollout is complete from a single cache-bypassed request.

### 13.3. Minimal logging

When investigating referrers, avoid collecting full real user URLs unnecessarily. Synthetic markers, origin-type logs, or scenario codes can be used per data policy.

A project preventing referrer leakage should not create a new store of sensitive URLs in observability systems.

### 13.4. Changes requiring re-evaluation

- Adding third parties, pixels, or analytics libraries.
- Putting tenants or case IDs in hostnames/paths.
- Changing SPA shell policy.
- Adding iframes, external stylesheets, or service workers.
- Adding redirects for tracking.
- Changing link or fetch wrappers.
- Creating a new page group with sensitive data.
- Changing backend logic using `Referer`.

Each change must re-establish maximum source information and permitted receivers.

## 14. Key takeaways

Referrer-Policy helps reduce source URL info sent in requests initiated by web contexts. An origin-only policy can still share sensitive hostnames; a `no-referrer` policy also does not stop scripts or target URLs from transmitting data over other channels.

Good design starts from data, origin boundaries, and integration needs, then selects policies, restricts overrides, and designates enforcement points. Do not treat the header as an immutable floor for every request or as an authentication mechanism.

Acceptance evidence must combine actual responses with browser-observed requests, covering automatic assets, navigations, fetches, redirects, and special documents. The goal is ensuring outgoing information stays within the product's data contract.
