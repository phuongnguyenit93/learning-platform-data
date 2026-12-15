# CSRF Protection

## 1. A request with valid identity does not prove valid intent

A logged-in user may open an untrusted page in the same browser. That page attempts to make the browser send a request to the application where the user holds a session. If credentials are automatically attached by the browser and the server does not verify sufficient context, the request may be executed under the victim's identity even though that user did not intend to perform the action.

**Cross-Site Request Forgery**, abbreviated as **CSRF**, exploits the difference between two things:

- A request carrying authentication evidence accepted by the server.
- A request originating from an interaction flow permitted by the application.

CSRF protection helps distinguish these two at the request boundary. It does not replace authentication, authorization, or business validation.

In the security requirements module, the objective must be expressed concretely:

> Operations callable with browser-auto-sent credentials must have an appropriate anti-forgery verification mechanism. Requests failing to meet policy must be rejected before creating business side effects.

For acceptance, you need to know which endpoints are in scope, which mechanism is chosen, how legitimate clients obtain and send evidence, and behavior when evidence is missing or invalid.

## 2. Illustrative scenario

Suppose `https://account.example.test` allows changing email via a form and uses a session cookie for authentication. Under cookie and browser environment conditions allowing credentials to be sent in the evaluated context, a request triggered from elsewhere can take the shape:

```http
POST /api/profile/email HTTP/1.1
Host: account.example.test
Origin: https://untrusted.other.test
Cookie: __Host-session=<session-placeholder>
Content-Type: application/x-www-form-urlencoded

email=unwanted-recipient%40example.test
```

Domains, emails, and credentials in the example are all illustrative data. Do not assume cookies are always sent on every cross-site request; that also depends on cookie policies and browsers.

The point to analyze is: if the server only checks the session cookie and updates the email, it has no evidence that the operation came from a legitimate email-change flow.

The page triggering the request does not necessarily need to read the response. If the email changed, the forger's desired side effect has already occurred. Therefore, JavaScript on another page being unable to read the body does not prove the operation is protected.

For sensitive operations like changing email, the system may also need re-authentication or confirmation through a separate channel. That is an additional risk-based requirement, not a reason to omit request CSRF controls.

## 3. Determining scope by how credentials are sent

Do not decide whether to enable or disable CSRF solely from labels like "REST", "JSON", "JWT", or "stateless". The more direct question is whether browsers can automatically attach user authority to requests triggered by another context.

[Spring Security's CSRF overview documentation](https://docs.spring.io/spring-security/reference/features/exploits/csrf.html) explains that stateless apps using authentication cookies can still suffer CSRF; browser-auto-sent HTTP authentication must also be considered. This document also notes login CSRF: a victim can be placed into a session belonging to another account, so not only authenticated endpoints require analysis.

An inventory for the project can look like:

| Flow or endpoint | How evidence is carried | Question to answer |
| --- | --- | --- |
| Web form using session | Cookies per browser policy | Where does form CSRF checking sit? |
| API using JWT in cookies | Cookies are still auto-sent by context | What is the anti-forgery request policy? |
| API accepting only bearer tokens manually attached in headers by the app | Does not rely on auto-sent cookies for that access path | Is there a cookie fallback or another auth path? |
| Refresh endpoint | May rely on refresh cookies | Who can trigger refresh requests and how is the response exposed? |
| Login and logout | Creates, switches, or destroys session context | How to prevent operations forced from unauthorized origins? |
| Webhook from partner server | Integration signature or credentials | Is there a separate auth mechanism instead of browser sessions? |
| SDK-only endpoint | Credentials per SDK contract | Is it genuinely isolated from browser cookie-using paths? |

Rows are not automatic exemption conclusions. They are inputs for defining the threat model and policy for each call path.

### Case of APIs using Authorization headers only

If an endpoint genuinely accepts only access tokens that legitimate clients actively attach to the `Authorization` header, with no fallback auto-sent credentials, the traditional CSRF model differs from an endpoint accepting session cookies.

However, the decision to scope out protection must be proven by actual authentication paths. Do not disable protection application-wide just because one endpoint group has this property while login, refresh, or other APIs still rely on cookies.

## 4. Origin and site are two different boundaries

Origin distinguishes scheme, host, and port. Site used in cookie policies is a different boundary, evaluating scheme and registrable domain per browser rules.

Design examples:

| Two addresses | Relationship to note |
| --- | --- |
| `https://account.example.test` and itself | Same origin |
| `https://account.example.test` and `https://files.example.test` | Different origin yet potentially same site |
| `https://account.example.test` and `https://account.example.test:8443` | Different port creates different origin |
| `https://account.example.test` and `https://untrusted.other.test` | Cross-site in the example |

If a subdomain hosts user content or is third-party managed, do not assume every same-site source is as trustworthy as the account application.

In the requirements matrix, include a row for **cross-origin yet same-site sources**. If tests only use a completely different domain, the team may miss risks from a domain branch that SameSite does not isolate as desired.

## 5. HTTP methods must reflect true side effects

Before picking tokens or headers, eliminate state-changing paths disguised as read accesses.

Design to avoid:

```text
GET /api/profile/delete?confirm=true
GET /api/session/logout
GET /api/preferences/enable-sharing
```

A project objective should be: GET, HEAD, and OPTIONS do not perform sensitive business state transitions such as deleting accounts, changing emails, or altering permissions. Operational technical effects must be separated from business operations users must perform intentionally.

Do not use endpoint names or a `confirm=true` parameter as proof of intent. Another page can construct a URL containing that exact parameter.

If frameworks support method override, aliases, or legacy routes, policy must examine effective methods and actions. Do not let a request checked as a read operation later turn into a write operation.

Logout should also be modeled as an intentional session change with appropriate methods and controls, rather than a GET link kept as a permanent exception.

## 6. Token mechanisms and properties to protect

Two common patterns are synchronizer tokens and signed double-submit cookies. The first checks a value bound to session state on the server; the second requires verifiable binding to the session, not merely comparing two arbitrary strings. [OWASP CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html) prefers built-in framework mechanisms, warns of cookie injection against naive double-submit, and requires not using auto-sent cookies as the sole evidence.

In a token-based design, the project contract must specify:

- Token is generated by an appropriate random or cryptographic mechanism of the chosen component.
- What context the token is bound to and how the server verifies it.
- Where clients obtain tokens, and under which access conditions.
- In which header or form field clients present tokens.
- How old tokens are handled when sessions change.
- Size limits, format, and failure behavior.

### Synchronizer token in session design

An illustrative design can store the verification value in the server session and place the client value in the page or bootstrap response. The client returns it via a published location when performing write actions.

What needs acceptance is not just two matching values. The system must identify the exact session to check, reject tokens from another session, and prevent caller-chosen values from becoming the expected value.

Rules for multiple tabs, the Back button, and concurrent requests must be defined. If a project chooses single-use tokens, it must design behavior when multiple valid operations contend for a token. Do not add single-use mechanics simply assuming all CSRF tokens must be per-operation anti-replay tokens.

### Signed double-submit in designs without separate session token storage

If choosing a signed pattern, the project must use a verified implementation rather than rolling a custom hash of email or user ID. The contract must explain what data binds the session, how keys are managed, and how request-presented values are verified.

Do not place plaintext secret session IDs inside public tokens. Information clients need to send requests should not open a new path exposing authentication evidence.

The name "double-submit" is insufficient to conclude safety. Verification evidence must include wrong-origin cookie cases, tokens from another session, and tampered data.

### Tokens are not user authentication credentials

A request with a valid CSRF token still requires authentication, authorization, and data validation. Tokens do not grant permission to view resources, verify amounts or recipients are correct, or stop users from automating actions they are already allowed to call.

## 7. Token distribution and protection

Suppose the project chooses a same-origin bootstrap endpoint:

```http
GET /api/csrf HTTP/1.1
Host: account.example.test
Accept: application/json
```

An illustrative response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"token":"<csrf-token-placeholder>"}
```

This is a hypothetical contract for the example, not a mandatory default endpoint for every framework.

Related requirements must include:

1. Returned values belong to the exact client context in use.
2. Responses are not placed in shared caches and replayed to the wrong user.
3. Untrusted origins cannot read tokens via overly broad response-sharing configurations.
4. Do not place tokens in query strings, paths, or links that can enter browser history and unexpected logs.
5. Do not log raw tokens or session cookies for diagnostics.
6. If embedding tokens in HTML, use context-appropriate output encoding.

In a cookie-to-header model, a cookie holding a value JavaScript needs to read may have a different policy than the authentication cookie. Never drop `HttpOnly` on the session cookie just to read a token.

Also avoid configuring the token as a default header for all network requests on the page. Attach it only to URLs and actions within the defined trust scope. A shared library sending the token to external services can break the protection boundaries assumed by the initial design.

## 8. SameSite is a cookie policy layer

Per [MDN on Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie), SameSite controls cookie transmission by site context: Strict is stricter, Lax has top-level navigation cases with safe methods, while None requires Secure. Default Lax applied by some browsers may differ from explicit declarations. `HttpOnly` restricts JavaScript from reading cookies, not serving as proof of valid request intent; the `__Host-` prefix carries specific constraints on Secure, Path, and Domain.

Example session cookie of a hypothetical design:

```http
Set-Cookie: __Host-session=<session-placeholder>; Secure; HttpOnly; Path=/; SameSite=Lax
```

Choosing Lax in the example must be evaluated alongside actual login, navigation, and integration flows. Do not copy a value without knowing whether the app embeds cross-site or links accounts.

For the illustrative system, an additional requirement is not using SameSite as a reason to ignore requests from other subdomains the organization has not confirmed trustworthy. Same-site does not mean all apps across related origins share the same protection level.

A cookie merely being sent to the target host also does not prove the request-initiating page belongs to that host. Where cookies are received and where requests originate are two separate questions.

If the application needs credentials in a legitimate cross-site flow, request controls, response sharing, and client compatibility must be fully designed. Do not solve it with a broad exception for all origins or all tokenless requests.

## 9. Origin checks and request source signals

The `Origin` header carries scheme, hostname, and port of the request initiator; it may be absent or carry `null` under conditions described in [MDN on Origin](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Origin). Thus, policy must define these cases as well, instead of assuming they are always trusted or always equivalent to same-origin.

A project policy can use an exact origin allowlist for browser-facing state-changing endpoints. Comparison must rely on parsed and normalized URL components via an appropriate implementation, not substring searches like "contains example.test".

Example sources that must be distinguished:

```text
https://account.example.test
https://account.example.test:8443
https://account.example.test.untrusted.other.test
https://files.example.test
null
```

No source in this list should be permitted automatically simply for partially resembling a trusted source.

If using `Referer` as a fallback, extract only the appropriate origin portion for decisions and account for headers stripped by privacy policies. Do not log full Referer URLs by default if they can contain sensitive data.

### Determining target origin behind a proxy

A backend behind a reverse proxy needs to know which public origins are valid targets. This list should come from controlled configuration or a trusted proxy mechanism, not from headers Internet clients can self-set.

Multi-tenant systems may need multiple valid origins. Mapping rules must bind to tenants and features, without turning into accepting any subdomain sharing a suffix.

### Origin is not an identity credential for all clients

Browsers restricting JavaScript from setting a header does not turn that header into a credential for server clients. Non-browser HTTP programs can craft arbitrary requests. Authentication and authorization must still operate independently.

## 10. Fetch Metadata and compatibility policies

[MDN on Sec-Fetch-Site](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Sec-Fetch-Site) describes values `same-origin`, `same-site`, `cross-site`, and `none`. The header tells the server the relationship between initiator and target resource; it is not a user identity. `none` can associate with user-initiated actions like typing a URL, not meaning an origin is granted permission.

In a design using Fetch Metadata, finalize:

- Which endpoints and methods apply the policy.
- Behavior for cross-site, untrusted same-site, and legitimate navigation sources.
- Additional signals needed to distinguish request types.
- How to handle clients lacking the header or sending unrecognized values.
- How compatibility is measured before enabling blocking mode.

Do not exempt every request missing Fetch Metadata just to support an SDK. If the SDK uses another authentication mechanism, define its separate call path and policy. Absence in a request does not prove the request came from that SDK.

Nor should you allow all `same-site` if the subdomain tree contains user content, preview environments, or externally managed apps. Trust decisions must reflect real architecture.

## 11. CORS, Content-Type, and custom headers

[MDN on CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS) distinguishes requests needing preflight from requests sent without that step, such as certain form submissions. CORS also controls script ability to read responses. Hence, a CORS error on the client does not prove the server did not process the operation.

In a hypothetical API profile, the project may require:

```text
POST /api/profile/email
  Valid authentication cookie
  Content-Type: application/json
  X-CSRF-TOKEN: valid value per session policy
  Request source satisfies origin policy
```

Once this profile is chosen, the server must enforce it. Do not silently accept `text/plain` or form bodies as a compatibility path while bypassing declared conditions.

An architecture may also choose an appropriate custom header and origin policy mechanism instead of tokens on some API paths, yet that must be a complete design checking CORS and all allowed sources. Simply adding a header on the client without the server requiring it creates no control.

If an untrusted origin is permitted to send requests carrying credentials and sensitive headers or read token-issuing responses, the protection mechanism's assumptions can break. Do not solve integration errors by arbitrarily reflecting `Origin` into allowed configuration.

Preflight `OPTIONS` must not execute business operations. A preflight being accepted does not replace authentication, CSRF checks, and authorization on the actual request.

## 12. Same-origin client example per chosen contract

The following example illustrates a client obtaining a token from a hypothetical bootstrap endpoint and then changing email. It is not a framework's default implementation and does not replace server-side checks.

```javascript
async function requestEmailChange(newEmail) {
  const bootstrap = await fetch("/api/csrf", {
    method: "GET",
    credentials: "same-origin",
    redirect: "error",
    cache: "no-store",
    headers: { Accept: "application/json" }
  });

  if (!bootstrap.ok) {
    throw new Error("Unable to prepare secure request.");
  }

  const csrf = await bootstrap.json();
  if (typeof csrf.token !== "string" || csrf.token.length === 0) {
    throw new Error("Preparation response violates contract.");
  }

  const response = await fetch("/api/profile/email", {
    method: "POST",
    credentials: "same-origin",
    redirect: "error",
    headers: {
      Accept: "application/json",
      "Content-Type": "application/json",
      "X-CSRF-TOKEN": csrf.token
    },
    body: JSON.stringify({ email: newEmail })
  });

  if (!response.ok) {
    throw new Error("Email change request not confirmed successful.");
  }

  return response;
}
```

Decisions to recognize in the example:

- The URL is a programmatically defined same-origin path, not an arbitrary target address taken from query strings.
- The token is attached only to requests belonging to the selected feature.
- The client does not fabricate a token and treat it as valid evidence.
- There is no infinite retry loop when the server rejects.
- Errors or lost responses must not be taken as certainty that the operation did not occur.

In a real application, the UI also needs to handle errors by public codes, session state, and email-change confirmation flows. Validating email format and deciding whether changes are permitted remain on the server.

## 13. Server-side pipeline must block before side effects

Pseudocode illustrating handling requirements:

```text
handleStateChangingBrowserRequest(request):
    enforceRequestLimitsAndSupportedRepresentation(request)
    establishAuthenticationContextAccordingToPolicy(request)

    if request requires csrf protection:
        verifySourceContextAccordingToEndpointPolicy(request)
        verifyCsrfEvidenceAccordingToSelectedMechanism(request)

    authorizeActionOnTargetResource(request)
    validateBusinessInput(request)
    executeBusinessOperation(request)
```

Actual filter order may vary across frameworks. The mandatory invariant to preserve is creating no protected business side effects before relevant security conditions have been satisfied.

A request missing a token must not update the email and only then return 403. Similarly, it must not enqueue jobs, send notifications, or emit business events before being rejected.

### Uploads and multipart

An upload endpoint may need to read metadata or process a request stream. Design must specify where token checks, resource limits, and the point a file becomes an accepted business resource occur.

Do not treat the final request returning an error as sufficient if content was already exposed in object storage or a processing job ran. For multipart, how tokens are presented and processing order must align with the chosen framework mechanism.

### Methods, routes, and filter chains

Inventory must cover legacy routes, aliases, method overrides, and multiple security filter chains if used by the application. Correct policy on one controller does not prove all paths to the same action are protected.

## 14. Framework integration instead of dropping controls on 403 errors

For Servlet applications using Spring Security, official documentation describes protection mechanisms for unsafe methods, token storage/reading components, and SPA integration. An illustrative declaration point is:

```java
http.csrf(Customizer.withDefaults());
```

This is one line in security configuration, not a complete application configuration. Details of token repositories, request handlers, and obtaining new tokens after login/logout must match the version and actual client types. See [Spring Security: CSRF for Servlet](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html).

When a valid request receives 403, the diagnostic procedure should check:

1. Whether the client received a token for the right session context.
2. Whether the header name or form field matches configuration.
3. Whether the session cookie is sent under the active policy and origin.
4. Whether the token became stale after a session change.
5. Whether a proxy stripped headers or skewed the public origin.
6. Whether a different filter chain or route is being applied.

Do not use disabling CSRF globally as the first troubleshooting step for a cookie-based endpoint. If a call path needs an exception, the decision must rely on the threat model with a specific scope and appropriate alternative protections.

## 15. Session lifecycle and easily missed endpoints

### Login

A login request changes the identity bound to the browser. Define how to protect the flow before a formal user session exists, along with creating a new authentication context without retaining a session identifier dictated by another party.

If choosing a pre-login session mechanism, the contract must describe creating, terminating, or replacing that context upon successful login. Do not confuse holding a pre-login token with having authenticated the user.

### Logout and credential refresh

Logout can destroy sessions, while refresh can issue new credentials. Both must be evaluated according to actual request mechanics, not simply because they sit outside core business features.

Do not accept an auto-sent refresh cookie and assume the principal intended the request. Nor send new tokens out via an overly broad CORS configuration.

### Session changes, multiple tabs, and timeouts

Design needs clear behavior when clients hold stale tokens, users re-authenticate, or another tab logs out. Clients may need to fetch a new token or return to the login flow per contract.

Do not automatically skip checks because a token expired. Do not auto-retry a sensitive operation after an identity change without confirming corresponding intent and business state.

Depending on the chosen mechanism, expiration and invalidation rules may bind to the session rather than an independent per-request counter. What requires acceptance is actual policy behavior, not a blanket assumption that all tokens share one lifecycle.

## 16. Rejection behavior and safe observability

A public response for a failed CSRF check can be:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/json
Cache-Control: no-store

{
  "code": "CSRF_CHECK_FAILED",
  "message": "Unable to verify request validity.",
  "requestId": "req-demo-csrf-01"
}
```

This is an illustrative project error profile. It does not claim all frameworks default to the same body or machine code.

Error-handling requirements must ensure:

- Never echo received tokens, expected tokens, session IDs, or sensitive bodies.
- Never execute business logic before reporting the error.
- Distinguish session errors, request source errors, and configuration errors in authorized diagnostic channels.
- Use finite reason codes and appropriate correlation identifiers.
- Limit lengths of logged headers, tokens, and data.
- Provide client recovery guidance without opening a check-bypass path.

Spikes in failures can stem from attacks or a rollout causing clients to send stale tokens. Observability must support analyzing both without turning logs into credential stores.

Metrics such as rejection rate by route template, client version, and controlled reason can be useful. Do not put raw tokens, URLs with sensitive data, or unbounded identifiers into metric labels.

## 17. Testable security requirement templates

| ID | Requirement | Acceptance evidence |
| --- | --- | --- |
| CSRF-01 | Catalog exists for state-changing endpoints and how each receives credentials | Reconcile routes, methods, login, logout, refresh, uploads, and legacy paths |
| CSRF-02 | Each in-scope endpoint has a chosen anti-forgery mechanism enforced on the server | Requests missing or failing evidence are rejected before side effects |
| CSRF-03 | Tokens in profile bind to the right context and cannot be arbitrarily dictated by clients | Test other-session tokens, modified tokens, and self-chosen values |
| CSRF-04 | Token distribution does not leak via URLs, logs, shared caches, or untrusted origins | Check bootstrap, templates, response caches, and data-sharing config |
| CSRF-05 | Read methods do not perform sensitive business actions | Invoke GET, HEAD, OPTIONS and verify side effects in related systems |
| CSRF-06 | Origin and proxy info are handled per trusted source catalog | Test lookalike sources, different ports, null, missing headers, and spoofed forward headers |
| CSRF-07 | SameSite is declared and evaluated alongside subdomain model, not silently replacing other checks | Test same-origin, same-site cross-origin, and cross-site across supported clients |
| CSRF-08 | Content-Type, custom headers, and CORS preserve API profile assumptions | Test form, text/plain, JSON, preflight, and unauthorized sources |
| CSRF-09 | Session transitions have published token behavior and client recovery | Test re-login, logout, timeout, and multiple tabs |
| CSRF-10 | Every path to the same operation obeys corresponding policy | Test aliases, legacy routes, method overrides, and multiple filter chains |
| CSRF-11 | Check failures do not expose credentials and offer controlled diagnostics | Reconcile responses, logs, and reason codes using test data |
| CSRF-12 | Exceptions have specific scope and create no unprotected cookie fallback | Directly test each accepted authentication mechanism on exception endpoints |

Requirements are examples for a web/API system. Projects must fill in specific mechanisms, client sets, and endpoints before adopting them as formal acceptance criteria.

## 18. Illustrative acceptance scenarios

### 18.1. Valid request from application flow

```text
Given:
  The user holds a valid session context.
  The client obtains a token via the endpoint's exact mechanism.
  The user is authorized to perform the action on the target resource.

When:
  The client sends the request per published method, media type, source, and token placement.

Then:
  The CSRF check accepts the corresponding evidence.
  The request proceeds through remaining permission and business checks.
  The token does not replace authorization decisions.
```

### 18.2. Request from untrusted source carrying cookies without evidence

```text
Given:
  The test environment can trigger requests from an untrusted source.
  Under test conditions, authentication cookies are sent by the browser per policy.

When:
  A state-changing request fails the endpoint's anti-forgery mechanism.

Then:
  The server rejects before writing data, emitting events, or creating jobs.
  Do not rely solely on the initiating page being unable to read the response.
  Responses and logs contain no credentials or expected tokens.
```

### 18.3. Token from another session

```text
Given:
  Two test sessions A and B exist.
  The endpoint uses a session-bound token profile.

When:
  A request carries A's credentials yet presents a token belonging to B.

Then:
  Evidence is not accepted for A.
  Protected operation is not executed.
  Behavior does not depend on whether the token looks syntactically valid.
```

### 18.4. Same-site origin outside trust scope

```text
Given:
  files.example.test hosts untrusted content.
  account.example.test only accepts account operations per defined source policy.

When:
  A request originates from files.example.test toward a protected operation.

Then:
  Not automatically allowed merely for being same-site.
  Decision relies on the endpoint's full mechanism and policy.
```

### 18.5. Stale client after session change

```text
Given:
  The client holds a token from an old context.
  The session changed due to a policy-defined event.

When:
  The client sends an operation with evidence no longer accepted.

Then:
  The server rejects per contract.
  The client enters the published recovery flow.
  No fallback automatically skips checks or infinitely loops sensitive operations.
```

## 19. Verification matrix to prepare

| Scenario group | What to observe |
| --- | --- |
| Valid, missing, empty, malformed, tampered tokens | Server decision and actual side effects |
| Tokens from other sessions or stale contexts | Session binding and invalidation policy |
| Same-origin, same-site cross-origin, cross-site | Trust boundaries not improperly oversimplified |
| Missing, null, or allowlist-lookalike Origin | Controlled fallback behavior |
| Present, missing, or mismatched Fetch Metadata | Compatibility policy matching exact client set |
| Form, multipart, text/plain, JSON | No representation path bypassing conditions |
| POST, PUT, PATCH, DELETE, and method override | All effective operations in scope |
| GET, HEAD, OPTIONS | Zero sensitive business side effects |
| Login, logout, refresh, and multiple tabs | Token/session lifecycle and valid recovery |
| CORS from unauthorized sources | Distinguish sending request, preflight, and reading response |
| Token caching or global header-attaching libraries | Never emit tokens to wrong users or wrong targets |
| Uploads and job-creating actions | No resources or jobs accepted prior to checks |
| Legacy routes, aliases, and multiple filter chains | No remaining alternate paths with weaker policies |

Evidence should combine actual HTTP with storage, queue, or related downstream service states. A 403 status on screen is insufficient if a side effect occurred beforehand.

HTTP client tests can verify server logic, yet do not prove browser cookie transmission, Origin, preflight, or SameSite behavior. A browser environment with defined source contexts is needed for those properties.

## 20. Boundaries of security conclusions

CSRF protection does not prove the application is immune to XSS. Code able to run inside a trusted origin can exercise capabilities granted to that origin; hence, content protection and avoiding turning untrusted data into executable code remain separate requirements.

Similarly, a legitimate page must not take arbitrary URLs or methods from external data and automatically attach tokens to issue requests. Client design must restrict targets and actions it can perform, rather than turning into a privileged request forwarder.

CSRF tokens also do not stop all business replay, bots, or abuse of compromised accounts. Those goals require corresponding transaction, rate-limiting, authentication, and abuse-detection mechanisms.

The design meets its objective when paths receiving auto-sent credentials are fully identified, requests must satisfy server policy evidence, and failures occur before protected side effects. Assumptions about cookies, origins, CORS, sessions, and clients must be verified together, rather than inferred from a technology name or a browser error message.
