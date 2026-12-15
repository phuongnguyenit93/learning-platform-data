# Cookie SameSite

## 1. What does SameSite control?

`SameSite` is a cookie attribute used to restrict when browsers attach cookies based on a request’s site context. For cookies representing a login session, choosing this attribute directly affects which requests can carry the user’s credentials.

Suppose a learner is logged into a learning platform and then opens another website. That website may cause the browser to send requests to the learning platform. Security requirements must define which requests are allowed to carry session cookies and what the server must check before modifying data.

Specifying “cookies must have SameSite” does not state the value, purpose, or affected flows. A useful specification must link cookies to business functions, trust boundaries, login flows, and acceptance criteria across supported browsers.

Examples in this article use illustrative domains such as `portal.learning.example`. They describe a hypothetical architecture, not the configuration of a live system.

## 2. Same-site vs. same-origin

**Origin** considers scheme, host, and port. Under **schemeful same-site**, site depends on scheme and registrable domain; determining the registrable domain involves the public suffix. Two subdomains can be same-site while being cross-origin. HTTP and HTTPS schemes also create a site distinction. See the explanation at [web.dev: Schemeful Same-Site](https://web.dev/articles/schemeful-samesite).

Example taking `https://portal.learning.example` as the reference point:

| Target | Origin relationship | Site relationship in example |
|---|---|---|
| `https://portal.learning.example` | Same origin | Same site |
| `https://api.learning.example` | Cross-origin | Same site |
| `https://portal.learning.example:8443` | Cross-origin | Same site |
| `http://portal.learning.example` | Cross-origin | Cross-site due to scheme |
| `https://portal.training.example` | Cross-origin | Cross-site |

The design implication is to avoid vague phrases like “different domain”. Architecture diagrams must record full URLs and identify the trust boundary of each host. For instance, if a subdomain hosting user-supplied content is same-site with the administrative portal, the design team must assess risks from that subdomain rather than considering only external websites.

## 3. Three values and the importance of explicit declaration

### 3.1. Strict

`SameSite=Strict` restricts cookies to same-site contexts. An initial navigation request from another site may not carry this cookie, even if the user was previously logged in. That must be weighed for links from emails or external portals. [web.dev: SameSite cookies explained](https://web.dev/articles/samesite-cookies-explained).

For example, requirements for an internal admin portal might pick `Strict`, while explicitly describing the landing screen shown when users arrive from external links. That experience should not be treated as a random bug and used to broaden all cookies without analyzing flows.

### 3.2. Lax

`SameSite=Lax` allows cookies in same-site contexts and certain top-level cross-site navigations using safe methods, typically `GET`. It does not mean “every GET carries the cookie”: fetch and iframes are different contexts from top-level navigations. These rules are described in the [IETF draft on HTTP cookies](https://www.ietf.org/archive/id/draft-ietf-httpbis-rfc6265bis-22.html#section-4.1.2.7), an evolving specification document.

### 3.3. None

`SameSite=None` permits cookies in cross-site contexts and must be paired with `Secure`. Omitting the attribute differs from declaring `None`: some browsers apply Lax-like defaults, potentially with exceptions for newly created cookies. Therefore, declare explicitly and do not rely on default grace windows. [MDN: Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie#samesitesamesite-value).

In system requirements, values must be locked down per cookie. Do not use a flow missing a cookie as grounds to automatically switch all session cookies to `None`.

## 4. Context matrix for flow analysis

The table below describes SameSite conditions in simple scenarios. “Allowed” does not guarantee the cookie is actually sent: host, path, HTTPS, expiry, credentials mode, and browser policy must also be satisfied.

| Request context to cookie host | Strict | Explicit Lax | None with Secure |
|---|---|---|---|
| Same-site, request valid under other conditions | Allowed | Allowed | Allowed |
| Cross-site, top-level navigation via GET | Not allowed | Allowed | Allowed |
| Cross-site, top-level form POST | Not allowed | Not allowed | Allowed |
| Cross-site, fetch GET | Not allowed | Not allowed | Allowed |
| Cross-site, image load as subresource | Not allowed | Not allowed | Allowed |
| Cross-site, navigation inside iframe | Not allowed | Not allowed | Allowed |

This table is a reasoning aid based on rules in the [IETF cookie specification](https://www.ietf.org/archive/id/draft-ietf-httpbis-rfc6265bis-22.html#section-5.8.3). With multi-step redirects, nested iframes, or method changes along a navigation chain, describe the full context and verify the actual flow rather than inferring from a final URL alone.

A flow-description template should include: initiating page, target URL, method, navigation type, expected cookies, and business impact. Missing any of these details can cause two teams to disagree on whether a cookie should be present.

## 5. SameSite belongs in a set of cookie attributes

Cookie attributes serve different roles: `Secure` restricts sending over secure connections; `HttpOnly` restricts cookie access from JavaScript; `Domain` and `Path` define sending scope; `Max-Age` or `Expires` manage lifetime. They do not substitute for server-side session checks. [MDN: Using HTTP cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies).

Example header for an application host’s session cookie:

```http
Set-Cookie: __Host-session=opaque-session-reference; Path=/; Secure; HttpOnly; SameSite=Lax
```

The `__Host-` prefix requires `Secure`, `Path=/`, and no `Domain` on browsers enforcing prefix rules. It neither selects SameSite automatically nor replaces `HttpOnly`. [MDN: Cookie prefixes](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie#cookie_prefixes).

The header above is an illustrative example. Real values must be properly generated and managed credentials; the string `opaque-session-reference` is not a session value usable in deployment.

A cookie-issuance requirement should cover every place capable of re-issuing it: login, re-authentication, privilege changes, session renewal, and error routes. If only the login endpoint has the right attributes while the renewal endpoint overrides them with another config, security behavior remains inconsistent.

Host scope must derive from need. For instance, the design team may require the admin portal session cookie to belong strictly to the admin host. Do not expand `Domain` across all subdomains merely to reduce config work, especially when subdomains have different owners or trust levels.

## 6. SameSite and CSRF prevention

**CSRF** exploits the browser carrying a user’s credentials into an action the user did not intend to perform. SameSite mitigates some attack paths yet typically requires combining with server-side controls such as anti-CSRF mechanisms and appropriate request-origin checks. Business `GET` endpoints should not perform data modifications requiring user authorization. [OWASP: CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Request_Forgery_Prevention_Cheat_Sheet.html).

Consider two scenarios on the hypothetical platform:

- Another website attempts to submit a form changing a contact address. The system requirement is rejecting the operation without valid anti-CSRF evidence, rather than hoping the browser withholds the credential.
- An untrusted content page on a same-site host attempts to invoke an administrative function. The threat model must cover this source; a same-site label cannot be treated as administrative authority or proof of user intent.

From there, state-changing endpoints can carry dedicated requirements independent of a login flow’s cookie choice. When a cross-site exception must exist, server-side business controls must remain enforced.

`HttpOnly` is also not proof that script-initiated requests are harmless. The threat model must consider which actions scripts running in the app can trigger under the user’s privileges. Script-injection prevention requirements and CSRF requirements address overlapping yet non-identical attack paths.

## 7. Fetch, CORS, and frontends separated from APIs

Suppose the frontend is at `https://portal.learning.example` and the API is at `https://api.learning.example`. A fetch call may require `credentials: 'include'` because it is cross-origin. However, that option does not bypass SameSite. CORS also determines whether scripts can read responses; for certain simple requests, the request may already be sent before the response is blocked. [MDN: Including credentials](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API/Using_Fetch#including_credentials).

Example frontend call:

```javascript
const response = await fetch('https://api.learning.example/profile', {
  method: 'GET',
  credentials: 'include'
});
```

This merely illustrates a flow. The cookie must be scoped to the API host and meet other conditions; writing the code snippet above does not prove the session is configured properly.

When errors occur, separate the questions in requirements and verification:

1. Was the cookie accepted by the browser upon receiving `Set-Cookie`?
2. Is the cookie in scope for the request in question?
3. Does the SameSite context permit the cookie to participate?
4. Does Fetch use the right `credentials` mode?
5. Does CORS allow the legitimate frontend to read the response?
6. Does the server accept the session and authorize the operation?

One cannot conclude “SameSite=None is needed” solely from a CORS error message. In the example architecture, the design team must prove a genuine cross-site need before granting a cookie exception. Issues with origin allowlists, cookie hosts, or fetch modes must be solved at the right layer.

## 8. Federated login and callbacks

A login flow can travel from the application to an identity provider on another site and return. The specification must state whether the callback uses GET or POST, whether it is top-level navigation or inside an iframe, and which cookies must be present to validate the transaction.

Hypothetical example:

```text
Learning application
    -> Initiate login transaction
    -> Cross-site identity provider
    -> Callback to application
    -> Validate transaction binding and protocol outcome
    -> Create new application session
```

Do not treat a missing cookie on callback as an excuse to skip transaction-binding checks. Define how a cookie-less flow terminates safely or guides the user to retry.

Suppose an integration mandates receiving a cross-site POST callback and requires a transaction-correlation cookie. The design team might propose a dedicated cookie rather than broadening the main session cookie:

```http
Set-Cookie: __Host-login-flow=opaque-transaction-reference; Path=/; Max-Age=300; Secure; HttpOnly; SameSite=None
```

In this hypothetical design, the cookie references only the login transaction and grants no learner data access or admin privileges. The 300-second lifetime is an illustrative choice to be finalized based on risk and flow completion needs.

Accompanying requirements must restrict purpose, bind the transaction to the browser and expected outcome, prevent reuse of completed transactions, and handle expiration. Callback safety also depends on the login protocol; having a dedicated cookie alone does not prove the entire flow is secure.

This is one option to analyze, not a mandatory config for every SSO setup. If the protocol or architecture needs no correlation cookie of this type, do not add extra cookies just to mimic the example.

## 9. Iframes, third-party cookies, and embedding needs

Declaring `SameSite=None; Secure` does not guarantee browsers permit cookies in every third-party context. Privacy settings, browser restrictions, or organizational policies may continue affecting cookies. [web.dev: notes on third-party cookies](https://web.dev/articles/samesite-cookies-explained).

For example, a learning platform embedded inside a partner portal may need a different login architecture than when learners open the app directly. Requirements should not promise “embedding on any website preserves sessions” without specifying supported environments and compatibility mechanisms.

For an embedded feature, lock down:

- Which partners and contexts are supported.
- How users are informed when no session exists inside the iframe.
- Whether a path exists to open a top-level window to log in or perform tasks.
- What mechanism prevents unauthorized partner hosts from receiving or abusing login results.
- Which functions must still be denied when the principal cannot be identified.

Do not resolve blocked cookies by passing primary session credentials in query strings or uncontrolled messages. Any alternative must have its own trust model and protection requirements rather than becoming a bypass around session management.

## 10. From goals to measurable security requirements

Suppose the system has a learning portal, a separate admin portal, and a federated login integration. The requirements below are illustrative specifications for a hypothetical system, not evidence that an existing implementation passes.

| ID | Requirement | Intended acceptance evidence |
|---|---|---|
| SS-INV-01 | Every cookie able to identify sessions or auth transactions must have an owner, purpose, host, lifetime, and SameSite policy in a managed inventory | Reconcile inventory against cookie-issuing flows |
| SS-EXPLICIT-01 | Cookies in the auth inventory must declare SameSite explicitly on every issuance or replacement response | Capture headers across login, renewal, re-auth, and error paths |
| SS-PORTAL-01 | The example learning portal’s session cookie uses Lax, Secure, HttpOnly, and an approved host scope | Actual headers match config; intended access flows verified |
| SS-ADMIN-01 | The example admin portal’s session cookie uses Strict; entering from external links must be described and supported | Same-site flows work; external flows are not handled as unexplained errors |
| SS-EXCEPTION-01 | `None` cookies are used only for analyzed cross-site needs, paired with Secure and an exception owner | Exception list matches actual cookies with rationale and scope |
| SS-FLOW-01 | The example POST callback correlation cookie references only the login transaction and expires after the chosen 300-second limit | Business data cannot be accessed with that cookie; expired transactions are rejected |
| SS-CSRF-01 | Data-modifying endpoints using browser sessions must enforce the app’s anti-CSRF mechanism before causing side effects | Requests missing or failing proof are rejected; data remains unchanged |
| SS-GET-01 | Business GET endpoints must not delete courses, grant roles, or alter settings via request parameters | Calling GET on relevant routes produces none of those effects |
| SS-SUBDOMAIN-01 | Threat model and acceptance criteria must cover untrusted same-site sources | Dedicated verification cases exist for designated subdomains |
| SS-CALLBACK-01 | Callbacks lacking valid transaction binding must not create app sessions or skip protocol validation | Missing, altered, expired, or replayed transactions are handled per policy |
| SS-EDGE-01 | Proxies, gateways, and apps must not overwrite cookie attributes outside agreed policy | Headers observed at public edge match requirements |
| SS-SUPPORT-01 | Embedded features must fail safely when cookies are unavailable, never flipping protected data to public mode | Cookie-less scenarios preserve exact access controls |

The goal of the table is turning choices into observable outcomes. Both header requirements and behavioral requirements are necessary: a right header does not prove an endpoint blocks unintended actions; a passing flow also does not prove the cookie has minimal scope.

## 11. Analyzing a requirement change

Suppose an integration team reports a new login callback lacks the expected cookie and proposes switching all cookies to `None`.

Before deciding, the requirements author needs complete details:

1. Which cookie is missing: the main session cookie or a login-transaction tracking cookie?
2. What context does the callback actually have, and what redirect steps does it traverse?
3. Was the cookie stored or rejected immediately upon issuance?
4. Do host and path scopes match the callback?
5. Which business effects require that cookie to complete safely?
6. Can the change be scoped strictly to the right cookie and right flow?

If only a transaction-correlation cookie needs an exception, changing the admin cookie too widens credential exposure unnecessarily. A properly scoped amended requirement must record the exception, lifetime, success conditions, and behavior when the cookie is absent.

Teams must also consider browsers continuing to block cookies due to privacy policies. If no safe completion path exists, the right outcome may be informing the user the flow is unsupported in that context, rather than dropping auth checks to force the flow through.

## 12. Acceptance criteria matrix

Verifying SameSite requires a browser environment with controlled sites and origins. The scenarios below describe intended verification, not executed test results.

| Scenario | Verification action | What must be observed |
|---|---|---|
| Initial issuance | Log in across each in-scope flow | Headers and cookies stored per agreed policy |
| Re-issuance | Renew session, re-auth, and trigger error branches | No response overwrites with out-of-policy attributes |
| Internal access | Navigate within app using a valid session | Permitted features function per design |
| Link from another site | Open top-level GET link to learning portal and admin portal | Each cookie type behaves per its corresponding requirement |
| Cross-site form POST | Submit form from external test site | No unintended side effects, even on cookie-exception flows |
| Subresource load | Fetch endpoint via cross-site image or iframe | Not treated as top-level navigation; no out-of-policy data leak |
| Cross-origin frontend | Call API from permitted frontend | Response reading and session adhere to their respective configs |
| Untrusted subdomain | Initiate action from designated same-site host in threat model | Server controls still block invalid actions |
| Valid callback | Complete login transaction per chosen protocol | Creates exact session for the initiated transaction |
| Invalid callback | Omit, alter, or replay transaction-binding data | Creates no session by bypassing checks |
| Third-party cookies blocked | Run embedded flow under corresponding restrictive settings | Protected functions stay locked; user guidance shown |
| Defaulted cookies | Audit cookie inventory and all issuance paths | Never relies on browser default assignment |
| Invalidated cookie | Use credential of a terminated session | Server still rejects, independent of SameSite choice |
| Through gateway | Inspect responses at public edge | Attributes unaltered and unstripped relative to policy |

An HTTP client tool can manually send any `Cookie` header without enforcing browser-like policies. Therefore, sending requests with such a tool alone cannot prove SameSite behavior. It remains useful for checking server responses, while browser criteria must be verified in the actual execution environment.

Test domains must be arranged to cover both cross-origin same-site cases and cross-site cases. Varying only port or subdomain across all tests can miss the exact boundary under evaluation.

## 13. Deployment and operational observability

When changing cookie policies, define how existing legacy cookies are handled, especially with multiple names, hosts, or paths. Releasing a new header should not be treated as proof that all legacy instances vanished from users’ browsers.

Migration plans should describe affected flows, owners, failure indicators, and completion criteria. If rolling back to prior config is needed, know which session policies remain upheld and avoid turning a temporary exception into a permanent config.

Logs may record callback error types, missing transaction correlation, or CSRF check failures via reason codes. Never log session cookie values, credential-equivalent transaction IDs, or full headers containing authentication info.

Server-side observability has limits: not receiving a cookie does not tell for sure whether the browser blocked it due to SameSite, host scope, expiration, or privacy policy. Incident analysis must correlate flow descriptions and appropriate diagnostics rather than jumping to a single cause from a missing-cookie signal.

Supported browser scope must be managed as part of product requirements. When platforms or browser policies change, teams must re-evaluate dependent flows. Do not promise indefinite compatibility based on a single verification run.

## 14. Misleading ways to write requirements

| Insufficient phrasing | What is missing | Better phrasing |
|---|---|---|
| “Turn on SameSite for safety” | No value or scope chosen | State cookie, purpose, value, and flows to support |
| “Different subdomain so must use None” | Site and origin unanalyzed | Tabulate URLs, request types, and real credential needs |
| “Just include credentials and cookie is sent” | Ignores cookie policy and environment | Verify each condition separately across supported flows |
| “CORS blocked it so no CSRF” | Business effect not proven prevented | Check server decisions and data state after request |
| “This cookie is only for SSO so skip checks” | Flow exception mistaken for auth exception | Scope the cookie and keep full transaction bindings |
| “Cookie works in any iframe” | Supported environment unspecified | State supported contexts and behavior when cookies are unavailable |
| “Right header means done” | Behavior and override paths unverified | Observe edge headers alongside business outcomes across flows |

A good Cookie SameSite specification clarifies which credentials participate in which contexts and why. Exceptions must tie to concrete needs; session validation, CSRF protection, and transaction binding still require independent criteria. That turns cookie attribute selection into an implementable, verifiable requirement rather than a config flag toggled by habit.
