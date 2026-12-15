# Clickjacking Defense

## 1. Clickjacking distorts the intent of UI interactions

Clickjacking is a form of UI redress: users believe they are interacting with one page's content, while the actual interaction hits another interface placed in a misleading context. Using frames, an untrusted page can embed a legitimate page and layer visual elements so users do not realize where their click lands.

The risk does not necessarily require reading the target page's DOM or running code inside the application's origin. If the user is already logged in and the real page processes a valid action from that exact UI, the request can carry valid session cookies and CSRF tokens. The problem is that the user does not understand the action they just triggered.

Example in a learning platform: an instructor has permission to publish courses, change managers, or revoke certificates. If sensitive screens can be embedded arbitrarily, another page can place them into an experience deceiving the user. The authorization server may still answer "this instructor has permission", yet fails to prove the action reflects their true intent.

In the security requirements module, the goal is defining which pages are allowed to be embedded, by which origins, and what extra conditions sensitive actions need so users clearly recognize them. Clickjacking defense cannot be specified simply by saying "has anti-CSRF tokens".

## 2. Distinguishing related protection layers

| Mechanism | Question it solves | Why insufficient alone? |
| --- | --- | --- |
| Authentication | Who is the caller or session? | Real users can still be misled into unintended interactions |
| Authorization | Does that identity have permission for the action? | A permitted action can still be triggered via misleading UI |
| CSRF defense | Does the request obey cross-site anti-forgery rules? | Clickjacking can use the real page's own legitimate form and token |
| Same-origin policy | Can origins read/manipulate each other's data via corresponding APIs? | Embedding and tricking interactions do not require cross-origin DOM reads |
| Framing policy | Which ancestors are allowed to contain the document? | An already-permitted ancestor still needs trust evaluation |
| Context-aware action confirmation | Does the user see the exact target and impact before approving? | A generic confirmation dialog inside a frame can still be deceived |

Same-origin policy restricts many interactions between cross-origin documents, yet do not infer from it that all cross-origin embedding is automatically prohibited. Controlling who may embed a page requires a dedicated policy. [MDN: Same-origin policy](https://developer.mozilla.org/en-US/docs/Glossary/Same-origin_policy).

The controls above complement one another. Design teams need to keep authentication, authorization, and CSRF, while adding framing and confirmation-context requirements for risky surfaces.

## 3. Inventorying by page and action

Not every platform page needs the same embedding level. A sample matrix can look like:

| Page group | Scenario embedding need | Recommended policy |
| --- | --- | --- |
| Account security, MFA, changing credentials | None | Disallow embedding |
| Organization admin, assigning roles, changing ownership | None | Disallow embedding |
| Confirming certificate publish or revocation | None | Disallow embedding; clear action confirmation |
| Internal pages needing same-origin frames only | Verified need | Same-origin only |
| Course preview card for partner LMS | Yes | Dedicated embed route, approved origins, minimal permissions |
| Error pages or session state pages with UI | Evaluate by flow | Retain corresponding page group's policy |

"Internal" does not automatically mean "same-origin". `https://learn.example.com` and `https://portal.example.com` are two distinct origins. Exact scheme, host, and port must be recorded in embedding permission decisions.

Inventory must also note login states, redirects, used hosts, proxies/CDNs, and paths rendering the same feature via legacy routes or mobile UIs. A screen protected at its primary URL yet retaining an alias without headers remains a gap to address.

Policies in this lesson are design examples. No changes to production servers, gateways, or browsers are required to read this lesson.

## 4. CSP `frame-ancestors`: controlling who may embed the document

Three basic policies:

```http
Content-Security-Policy: frame-ancestors 'none'
```

```http
Content-Security-Policy: frame-ancestors 'self'
```

```http
Content-Security-Policy: frame-ancestors 'self' https://lms.partner.example
```

`'none'` forbids ancestors from embedding the document; `'self'` restricts to same-origin; an origin list grants permission to finalized sources. The directive checks all ancestors in the embedding chain, not just the immediate parent. It does not fall back to `default-src` and has no effect if placed only in a CSP meta element. [MDN: frame-ancestors](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/frame-ancestors).

### 4.1. Evaluate the entire ancestor chain

Suppose an embed route allows only `https://lms.partner.example` and the application's origin. The following chain is not valid merely because the nearest parent is the partner:

```text
https://outside.example       ← not permitted
└── https://lms.partner.example
    └── https://learn.example.com/embed/course-card
```

The outermost ancestor must still satisfy the child document's policy. This is an important acceptance case when a partner embeds UI inside a multi-tier portal.

If the application has an additional valid wrapper origin, that origin must be evaluated and listed intentionally. Do not solve embedding-chain errors with a broad wildcard for the whole Internet or an unmanaged partner ecosystem.

### 4.2. `frame-src` controls the opposite direction

`frame-src` on page A restricts which child documents A may load into frames. `frame-ancestors` on page B decides which ancestors may contain B. Hence a policy like `frame-src 'none'` on an admin screen does not replace `frame-ancestors 'none'` to stop other websites from embedding that screen.

Similarly, `default-src 'none'` does not provide an anti-framing policy on its own. A dedicated directive matching the objective is needed rather than finding any CSP header and marking PASS.

## 5. `X-Frame-Options` and compatibility matrix

Two commonly used values are:

```http
X-Frame-Options: DENY
```

```http
X-Frame-Options: SAMEORIGIN
```

`DENY` forbids embedding, while `SAMEORIGIN` restricts to same-origin. Do not use `ALLOW-FROM` as a modern allowlist: this directive is obsolete and modern browsers may ignore that header. Placing `X-Frame-Options` inside a meta element also has no effect like a response header. [MDN: X-Frame-Options](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/X-Frame-Options).

### 5.1. Intentional policy pairing

| Need | Enforcing CSP | Corresponding X-Frame-Options |
| --- | --- | --- |
| Disallow embedding | `frame-ancestors 'none'` | `DENY` |
| Same-origin only | `frame-ancestors 'self'` | `SAMEORIGIN` |
| Specific cross-origin partners | Explicit origin allowlist | No equivalent way to express a partner list with the modern values above |

Under CSP mechanics, a `frame-ancestors` directive in an enforcing policy takes precedence over `X-Frame-Options`. Even so, the browser/version matrix supported by the product must be checked, especially when maintaining fallbacks. [W3C CSP: frame-ancestors and X-Frame-Options](https://www.w3.org/TR/CSP3/#directive-frame-ancestors).

For partner routes, do not emit an invalid `X-Frame-Options` to simulate an allowlist. Keeping `DENY` or `SAMEORIGIN` as fallback may prevent clients applying that fallback from embedding. The product must finalize supported browsers and a top-level viewing option for non-compliant clients; never strip all framing defenses just to support every case.

### 5.2. Report-Only is not evidence against embedding

`Content-Security-Policy-Report-Only` does not provide enforcement of that policy. If the objective requires preventing embedding, an active enforcing mechanism is required. An enforcing `X-Frame-Options` may remain an independent layer, yet Report-Only alone does not count as blocking framing.

Browser reports aid visibility, without guaranteeing full delivery. One test observing no reports or no session in a frame is insufficient to prove the header enforced properly; actual behavior and cause must be verified.

## 6. Java example: selecting headers from trusted route classification

The Java 17 example below separates three needs. Page classification must be decided by server routers/metadata, not accepted from query `embed=true`, self-declared headers, or client bodies.

```java
import java.util.Objects;
import java.util.Optional;

public final class FramingPolicy {
    public enum PageKind {
        ACCOUNT_SECURITY,
        ORGANIZATION_ADMIN,
        SAME_ORIGIN_WORKSPACE,
        PARTNER_COURSE_CARD
    }

    public record FramingHeaders(
            String contentSecurityPolicy,
            Optional<String> xFrameOptions
    ) {}

    public static FramingHeaders forPage(PageKind pageKind) {
        Objects.requireNonNull(pageKind, "Server page classification required");

        return switch (pageKind) {
            case ACCOUNT_SECURITY, ORGANIZATION_ADMIN ->
                    new FramingHeaders(
                            "frame-ancestors 'none'",
                            Optional.of("DENY")
                    );
            case SAME_ORIGIN_WORKSPACE ->
                    new FramingHeaders(
                            "frame-ancestors 'self'",
                            Optional.of("SAMEORIGIN")
                    );
            case PARTNER_COURSE_CARD ->
                    new FramingHeaders(
                            "frame-ancestors 'self' https://lms.partner.example",
                            Optional.empty()
                    );
        };
    }

    private FramingPolicy() {}
}
```

An adapter can emit the anti-framing policy as an additional enforcing CSP so it does not overwrite another CSP protecting scripts and document assets:

```java
FramingPolicy.FramingHeaders headers = FramingPolicy.forPage(
        FramingPolicy.PageKind.ACCOUNT_SECURITY
);

response.addHeader("Content-Security-Policy", headers.contentSecurityPolicy());
headers.xFrameOptions().ifPresent(
        value -> response.setHeader("X-Frame-Options", value)
);
```

`response` in the integration snippet is an actual web adapter response. The example does not require altering learning module configs or dependencies.

Simultaneous enforcing CSPs all take effect; a new policy does not relax a stricter policy already emitted by a proxy or the application. Thus partner routes must be reconciled so no conflicting `frame-ancestors 'none'` remains from another layer. The code above does not automatically strip proxy headers and does not prove the route works properly through the live delivery path.

`Optional.empty()` in the partner policy means this policy layer does not emit `X-Frame-Options`. It does not guarantee other layers do not add that header. The final header set must be inspected per finalized route and browser contract.

## 7. SameSite is a supplementary layer, not embedding authorization

Session cookies with `SameSite=Lax` or `SameSite=Strict` may not be sent inside cross-site iframes, thereby reducing session-dependent scenarios. Yet this attribute does not block documents from being embedded, does not protect unauthenticated behaviors, and does not block same-site requests identically. [OWASP: Clickjacking Defense](https://cheatsheetseries.owasp.org/cheatsheets/Clickjacking_Defense_Cheat_Sheet.html#defending-with-samesite-cookies).

### 7.1. Same-site differs from same-origin

`https://learn.example.com` and `https://promo.example.com` can be same-site yet different origins. A controlled same-site subdomain is not implicitly granted permission to embed account screens simply because cookie policy uses SameSite. Site typically evaluates scheme plus registrable domain, while origin evaluates scheme, host, and port. [MDN: Site](https://developer.mozilla.org/en-US/docs/Glossary/Site).

Acceptance cases must cover both cross-site websites and same-site sibling subdomains. Testing an iframe solely from a completely different domain and observing an unauthenticated page may miss cases where sessions still participate in a same-site context.

### 7.2. Do not downgrade system-wide cookie policy to make an iframe work

`SameSite=None` requires `Secure` in modern cookie mechanisms; cookie transmission also depends on browsers and third-party cookie policies. [MDN: Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie).

If a partner integration needs authentication inside an iframe, data scope, session/permissions, and fallback when cookies are restricted must be designed separately. Do not switch admin cookies to cross-site just because a course preview card could not log in.

Allowing a partner origin to embed and granting data to users inside the iframe are two different decisions. A framing allowlist is not a certificate confirming the request actor has permission to view a private course.

## 8. Embedding exceptions must be purpose-built surfaces

### 8.1. Separate embed routes from privileged screens

If a partner LMS only needs to display course information, provide a dedicated route with minimal data and operations, such as `/embed/course-card`. Do not allow embedding the entire dashboard and then use CSS to hide admin buttons.

A sample contract for an embed route can mandate:

- Display only course info the viewer is authorized to access.
- Contain no actions to change roles, credentials, transfer ownership, or publish content.
- Never accept permitted origins from query or body; policies come from an approved integration registry.
- Sensitive actions must open a top-level screen with its own anti-framing policy.
- Each integration has an owner, exact origin, data purpose, and review date.

Embed routes must not alter state via a GET request alone. A browser-checked anti-framing response does not replace preserving HTTP semantics and server-side action controls; requests may reach the server before the browser decides not to display the document in a frame.

### 8.2. Do not reflect origin into embedding permission

`Origin`, `Referer`, or a `parentOrigin` query parameter can serve specifically designed checks, yet do not replace browsers checking the entire ancestor chain via framing policies. Do not concatenate a client-declared value directly into `frame-ancestors` to self-authorize it.

If an integration has a dynamic registry, origins must be normalized and validated against finalized rules before being saved as trusted config. Accept only the required structure, protect registry edit permissions, and log who approved. Never grant wildcards for subdomains lacking inventoried ownership or lifecycles.

An allowlisted partner is a party granted permission to place your document inside their UI. If they are compromised or intentionally misleading, `frame-ancestors` does not detect malicious intent by an already-permitted origin. Hence restricting the embed surface's capabilities retains value even when the allowlist is accurate.

### 8.3. `postMessage` channels must not become generic command buses

If frame and parent need to exchange dimensions or status, send messages to a specific target origin and verify origin, source window, and schema on receipt. Never use `*` for private data and never treat any message from an arbitrary parent as a trusted command. [MDN: Window.postMessage](https://developer.mozilla.org/en-US/docs/Web/API/Window/postMessage).

A channel meant only to report height should not accept commands like `deleteCourse` or `changeOwner`. Even the right partner origin does not replace server-side authentication and authorization for the action. Adding a state-changing message is a permission change requiring review under the integration contract.

## 9. Sensitive actions need clear confirmation context

Anti-framing helps reduce manipulation risks via unauthorized frames. For high-impact actions, design needs to show users the exact target and consequences before confirmation.

For example, transferring course ownership may require:

```text
Open top-level confirmation screen
→ display course name and identifier
→ display current owner and recipient
→ perform additional authentication if policy requires
→ server checks permissions and current state
→ confirm exact presented operation
```

An "Are you sure?" message inside the same iframe can still sit beneath a misleading UI layer. When using a confirmation step, it must bind to the specific action and sit in a context evaluated by the product.

With step-up authentication flows, approval evidence must bind to actor, tenant, target object, action type, and expiration per policy. Do not use a client-sent `confirmed=true` flag as proof of display or user understanding.

User activation, a click, or a focused button does not prove business intent. Sensitive actions still require server-side permission checks at write time and handling state changes between view and confirmation.

Measures for frame-based clickjacking also do not cover all UI redress via top-level windows, popups, or focus stealing. If an operation's threat model includes those forms, the confirmation flow must be evaluated separately rather than claiming anti-framing headers prevented all interaction-deception cases.

## 10. Why JavaScript frame-busting must not be the primary barrier

Code like the following is commonly called a frame-buster:

```javascript
// Illustrates a mechanism that should not be used as the sole control.
if (window.top !== window.self) {
  window.top.location = window.self.location;
}
```

It depends on JavaScript executing, navigation permissions, and frame environment conditions. It can hit browser restrictions, sandboxes, or other failures before acting. Therefore, do not use this JavaScript snippet in place of effective CSP/`X-Frame-Options` on responses.

A `sandbox` attribute placed by a legitimate parent on an iframe can restrict child content capabilities, yet an untrusted parent has no obligation to keep the sandbox configuration the application desires. It does not solve who is permitted to embed the server's document.

Similarly, asking the parent to provide an identifier via JavaScript does not prove the entire ancestor chain is permitted. Supplementary application mechanisms need clear contracts and must not strip framing policies merely to ease messaging.

For legacy clients within supported scope, verify the exact mechanism enforced by browsers. If required protection cannot be maintained for a sensitive feature in embedded mode, the product should offer an appropriate top-level usage path instead of silently dropping controls.

## 11. Header delivery, redirects, and caching

### 11.1. Check the final rendered response

An admin URL may redirect to login when sessions expire. Checking only the redirect response is insufficient; final documents in every state also need matching policies. Likewise, gateway-generated error pages may carry different headers than success pages.

If a frame only manages to display the unauthenticated login page, that does not prove the post-login admin page is protected. Test cases must cover the target's actual session states.

### 11.2. Finalize the framing policy owner

Applications, ingress, and CDNs may all add headers. Designate which layer owns policy per route and how the final header set is read back. Never emit two conflicting `X-Frame-Options` values and hope browsers pick a safe, consistent outcome.

With multiple CSPs, do not attempt to open a partner exception by adding a broader policy while another enforcing policy still blocks it. Edit the right owner's config for the exception route while keeping the page's other restrictions.

Every anti-framing policy change needs revision tracking, regression checks, and a recovery path. Rollback must not accidentally drop headers or reopen expired origin exceptions.

### 11.3. Prevent caches from serving another tenant's policy

If embedding policies vary by tenant or integration, responses must not mistakenly reuse allowlists from another cache entry. Cache keys or no-store policies must align with full content and selected config.

A `parentOrigin` value in a request must not become permission to alter cache policies or modify headers. Route classification, tenant context, and partner registries must originate from verified server logic.

For personalized admin pages, cache policy may forbid shared caches from storing responses. For public course cards, still ensure artifact framing policies are served accurately alongside content. Concrete choices must belong to the product's delivery contract.

## 12. Testable security requirement set

| ID | Sample requirement | Acceptance evidence |
| --- | --- | --- |
| SR-CJ-01 | Every page with sensitive actions is classified for embedding rights prior to release | Route–action–owner inventory and approved policy |
| SR-CJ-02 | In-scope account security and admin pages must not render inside frames | Enforcing headers plus cross-origin and same-origin browser cases |
| SR-CJ-03 | Same-origin-only pages use exact-origin framing policies, not same-site concepts | Scheme/host/port and sibling subdomain cases |
| SR-CJ-04 | Partner exceptions apply only to dedicated embed routes and approved origins | Origin registry, route inspection, and out-of-set origins |
| SR-CJ-05 | Entire ancestor chain must satisfy policy; not only immediate parent checks | Nested frame cases with unpermitted outermost ancestor |
| SR-CJ-06 | Headers reach all relevant HTML responses via proxy/CDN, including login and error flows | Final response readback across inventoried flows |
| SR-CJ-07 | Browser contract defines CSP/XFO fallbacks; never use ALLOW-FROM or meta as primary barrier | Client matrix and actual enforcement cases |
| SR-CJ-08 | SameSite is evaluated as supplementary; cookie-independent features still carry framing policies | Sessionless, same-site, and cross-site cases |
| SR-CJ-09 | Sensitive actions have accurate target/impact confirmation and server permission checks per policy | Embedded-context operation cases and top-level confirmation cases |
| SR-CJ-10 | Display GET requests cause no sensitive state changes | Endpoint contract inspection and post-request state |
| SR-CJ-11 | Tenant-based caching or config does not leak allowlists across pages/tenants | Cache hit/miss cases with two tenants holding different policies |
| SR-CJ-12 | Every embedding exception has owner, purpose, data scope, and review date | Approval records and exception revocation cases |

SR-CJ-02 in the example includes forbidding embedding even from same-origin. If the product genuinely has features needing same-origin frames, classify those exact routes and verify SR-CJ-03; do not widen policy for the entire admin group just to make one page work.

SR-CJ-09 requires controls commensurate with business impact. Do not force re-authentication for every read operation; nor omit contextual confirmation for permission changes merely because the request carries a CSRF token.

## 13. Designing browser acceptance cases

This section describes how to verify a product deployment; it does not claim the tests below were executed in this lesson.

### 13.1. Environment and fixtures must create the right context

Prepare test origins under team-authorized control: application origin, a cross-site origin, a same-site sibling subdomain, and an approved partner origin. If nested embedding needs exist, add an unlisted wrapper origin for negative cases.

A simple harness page only needs to attempt embedding the document, with no overlays or deceiving real users:

```html
<!doctype html>
<meta charset="utf-8">
<title>Framing policy test</title>
<h1>Check whether target document renders in frame</h1>
<iframe
  src="https://learn.example.com/account/security"
  title="Target document in test environment"
  width="800"
  height="500"></iframe>
```

The URL is illustrative; deployment tests use authorized hosts and test accounts. The harness must be served over an intentional origin, never using local files by default and treating their opaque origins as equivalent to partners or sibling subdomains.

### 13.2. Behavior matrix

| Case | Test context | Expectation under sample policy |
| --- | --- | --- |
| J1 | Open admin page top-level | Page works normally after auth |
| J2 | Embed admin page from cross-origin | Admin document does not render in frame |
| J3 | Embed admin page from same-origin | Still blocked since group policy is none/DENY |
| J4 | Embed security page from same-site sibling subdomain | Blocked even though cookies may participate in request |
| J5 | Embed same-origin-only page from exact origin | Works if parent policy and other conditions also permit |
| J6 | Embed same-origin-only page from different host or port | Not treated as same-origin |
| J7 | Approved partner embeds course-card route | Only granted surface and data work |
| J8 | Unapproved origin embeds course-card | Blocked per `frame-ancestors` |
| J9 | Outermost ancestor violates policy, immediate parent allowed | Still blocked |
| J10 | Session expired, redirects to login | Final document obeys policy; do not infer from redirect response |
| J11 | Two tenants with distinct allowlists via cache | Never receive another tenant's policy |
| J12 | Revoke partner origin and deploy new config | Old origin can no longer embed within finalized effective bounds |

For J7, a genuinely successful case must also be tested. If all frames fail due to DNS, TLS, or parent having `frame-src 'none'`, you have not proven child policy is right and valid exceptions work.

### 13.3. Avoiding false PASS conclusions

Do not use the parent's inability to read cross-origin DOM as evidence the document was not embedded: that may simply be same-origin policy operating. Nor use `iframe.onload` events alone as conclusions, as frame load/error behaviors do not directly prove whether sensitive documents rendered or were blocked by framing policies.

Combine final document raw headers, browser diagnostics, render results, and functional state. If the browser blocked due to `X-Frame-Options`, record that exact cause; if the case intends to verify CSP, confirm active enforcing CSP per browser contract rather than inferring from a generic failure.

Test both with and without appropriate sessions. An iframe appearing blank because cookies were blocked does not mean that page has an anti-framing policy. Conversely, headers blocking rendering do not guarantee the server received no request, so business state must still be preserved per GET contracts and endpoint permissions.

### 13.4. Cases for sensitive actions and integrations

For dedicated embed routes, verify no UI or message channel exists to grant permissions, alter accounts, or perform out-of-scope actions. Links to sensitive screens must lead to top-level flows with appropriate dedicated policies and permissions.

For confirmation steps, verify server-confirmed objects and actions match presented content. If permissions were revoked or course state changed between steps, do not write simply because an old approval flag exists.

If using `postMessage`, add cases for right origin yet wrong source window, malformed schema, and message types outside the granted set. A message accepted at transport does not prove the sender is authorized to execute every business command.

### 13.5. Observability and regression checks

CSP reporting or browser telemetry supported by the product can help detect blocked framing. Observation data must be bounded, treated as untrusted input, and never become an automated source adding origins to allowlists.

Regressions must run when changing proxies, CDNs, header middleware, login pages, embed routes, or the browser support matrix. A change unrelated to course logic can still strip headers on error paths or emit an extra conflicting policy.

## 14. Assumptions that easily skew requirements

**"Having a CSRF token is enough."** The real page itself can send valid tokens when users are tricked into clicking inside the real UI. Retain CSRF defenses and add framing policies.

**"Same-site means everything is trustworthy."** A sibling subdomain may sit under different control or be compromised. Decide embedding rights by specific origin and functional scope.

**"Iframes without cookies carry no risk."** Some actions need no session, same-site behaves differently from cross-site, and browsers may apply varying cookie policies. Cookies do not replace deciding who may embed.

**"Let partners embed the dashboard and hide buttons."** Hiding buttons does not reduce server permissions and does not make a page a minimal integration surface. Purpose-built routes, data, and actions for approved needs are required.

**"Only need to check Referer."** It does not reliably represent the entire ancestor chain and may be omitted per policy. Do not replace browser mechanisms with reflecting headers or queries into allowlists.

**"Any CSP prevents clickjacking."** A policy with only `script-src` or `frame-src` may lack `frame-ancestors`. Must verify exact directive and enforce mode.

**"Headers protect against all UI deception."** Frame-based defenses have concrete scope. For popups, focus stealing, or sensitive top-level flows, interaction design requires separate evaluation.

## 15. Practice exercise

A platform has an MFA change screen, a course admin page, and a course card that two partner LMSs want to embed. The product team proposes setting `ALLOW-FROM` via query `parentOrigin` across the entire application to reduce configuration effort.

Design an alternative approach with the following outputs:

1. Matrix of routes, actions, embedding rights, and owners for the three surfaces.
2. Corresponding CSP/XFO and policy for browsers not satisfying the partner embedding contract.
3. Partner origin registry with edit permissions, review date, and revocation process.
4. One nested-ancestor case, one sibling-subdomain case, and one per-tenant cache case.
5. Confirmation flow for changing MFA or transferring management rights, with appropriate context and server checks.
6. PASS criteria distinguishing framing-policy blocking from cookie, network, or same-origin DOM access errors.

Results must clarify who may place documents inside their UI, which actions that surface is granted, and what evidence confirms browsers enforce properly. Clickjacking defense means maintaining consistency among embedding permissions, business permissions, and the intent the UI presents to users.
