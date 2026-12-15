# Binding token to browser — Binding recovery tokens to the browser

## 1. What does binding to the browser protect against?

A bearer recovery token allows the holder to prove permission to continue a recovery step within the granted scope. If only the email token is needed, someone who obtains the link can try using it in a different browser.

**Binding token to browser** adds a condition: besides a valid token, the request must also originate from the browser context that the server bound when issuing the token. In this article's model, that context is represented by a separate random secret held in a cookie.

Example:

~~~text
T = token secret sent via email
B = browser context secret, held in a cookie

Condition to proceed:
    T is valid
    and B is valid
    and T is bound to B's context
    and the flow still permits the action
~~~

T and B are generated independently. The email contains only T; it does not contain B or data sufficient to reconstruct B.

This mechanism helps restrict using **an individually leaked link** where the corresponding cookie is absent. It does not prove the identity of the person sitting at the machine, does not guarantee the machine is malware-free, and does not turn email recovery into MFA authentication.

Here, "browser binding" is an application design choice. It does not mean the application implements a protocol named Token Binding, nor that the browser provides a trusted hardware ID for the server to identify the user.

## 2. Understanding the threat model accurately

Suppose the user starts recovery in browser A. The server issues cookie B to A and sends token T via the registered recovery channel.

| Party making the request | Has T? | Has valid B? | Expected outcome |
| --- | --- | --- | --- |
| User continuing in A | Yes | Yes | May continue if other conditions pass |
| Party who only obtained the link | Yes | No | Must not use T through this bound path |
| Party who only obtained the context cookie | No | Yes | Insufficient to continue |
| Party who obtained both token and cookie | Yes | Yes | Cookie binding alone cannot distinguish them |
| Malware controlling A | May have | Can use indirectly | Requires additional defense layers |
| User opening email in browser B | Yes | No | Needs an explicitly designed continuation path |

An important limitation: an attacker can **initiate** a recovery request for the victim's account in their own browser. In that case, the binding cookie belongs to the attacker's browser. If they also intercept the token sent to the victim, the binding condition can still pass.

Therefore, the cookie proves continuity with where the request was initiated; it does not prove that the initiator is controlled by the account owner. Protecting the delivery channel, anti-abuse controls, risk evaluation, and appropriate verification requirements still determine the security of the entire recovery path.

Do not describe T and B as two independent authentication factors merely because they reside in two places. Both can be used together by a compromised browser environment.

## 3. Three types of secrets and three distinct roles

An understandable design should separate:

| Data | Role | Where used |
| --- | --- | --- |
| Recovery token T | Proof from the recovery channel | Sent via email or an authorized channel |
| Context secret B | Proves continuity with the browser context | Cookie verified by the server |
| Anti-CSRF token C | Binds state-changing requests to a valid session/context | Form or header per the application's mechanism |

T does not replace C. Cookie B does not replace C either, because browsers attach cookies automatically according to their rules. The server must distinguish "cookie is present" from "the user actively submitted an authorized request."

Similarly, a `flow_id` value in the URL only helps locate the flow. It must not be used in place of B if it is public data or can be copied along with the link.

Example server-side storage structure:

~~~yaml
browser_context:
  id: browser_ctx_17
  binding_lookup: "<verifier-value-for-B>"
  state: ACTIVE
  expires_at: "2026-11-23T04:20:00Z"

recovery_token:
  id: recovery_tok_29
  flow_id: recovery_flow_8
  browser_context_id: browser_ctx_17
  purpose: PASSWORD_RESET
  verifier: "<verifier-value-for-T>"
  state: ACTIVE
  expires_at: "2026-11-23T04:10:00Z"
~~~

This is an illustrative schema, not a mandatory expiration configuration.

The server can store a verifier or keyed lookup value for B instead of storing the raw cookie verbatim. If using HMAC, the key must be protected and the input data must be encoded unambiguously. The token record stores a reference to the context; there is no need to embed B inside the token sent to the user.

The context record is solely a recovery entity; having it does not mean a logged-in account session exists.

## 4. Establishing the binding before issuing the token

The timing of creating the binding is critical. An illustrative sequence:

1. The user opens the recovery start page.
2. The server checks for an existing context cookie. If a new one is needed, it generates B using a cryptographic random source and saves the corresponding context.
3. The page renders the form along with appropriate CSRF protection.
4. The user submits the recovery request. The server checks the context, CSRF, rate limits, and path policy.
5. The server generates T independently and saves the token with the server-determined `browser_context_id`.
6. The server sends T to the permitted delivery channel.
7. When the user submits T, the server requires cookie B to match the stored binding.

~~~mermaid
sequenceDiagram
    participant A as Initiating Browser
    participant S as Recovery Service
    participant M as Registered Channel
    A->>S: Open recovery page
    S-->>A: Context cookie B and form
    A->>S: Recovery request + B + CSRF protection
    S->>S: Save token T bound to context B
    S-->>M: Send link containing T
    M-->>A: User opens link
    A->>S: Confirm use of T + cookie B
    S->>S: Verify and consume atomically
    S-->>A: Restricted recovery grant, if permitted
~~~

Do not wait until T is first received to record "the current browser is the bound browser." Doing so lets someone who obtains T arrive first and claim the binding.

If the server stores a `binding_required=true` decision for a token, the client must not change it to `false`, supply another context, or choose an alternate endpoint to bypass that condition.

## 5. Using cookies with clear scope and attributes

An illustrative header on a dedicated HTTPS recovery host:

~~~http
Set-Cookie: __Host-RecoveryContext=<B>; Secure; HttpOnly; SameSite=Lax; Path=/; Max-Age=900
~~~

Meaning of the attributes:

| Attribute | Effect |
| --- | --- |
| `Secure` | Cookie is sent over HTTPS |
| `HttpOnly` | JavaScript cannot read the cookie directly via standard cookie APIs |
| `__Host-` | For supporting browsers, requires Secure, Path=/, and no Domain |
| `SameSite=Lax` | Allows certain top-level cross-site navigations using safe methods |
| `Max-Age=900` | Example browser-side storage limit; does not replace server expiration |

Cookie attributes are documented in [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie). The 900-second value here is illustrative only.

Because the `__Host-` prefix requires `Path=/`, do not combine it with `Path=/recovery`. If isolating the recovery app from other apps is needed, consider a dedicated host with appropriate deployment boundaries; do not treat Path as a defense boundary against malicious code on the same origin.

The cookie does not need to contain the email, account ID, recovery token, or identity verification outcome. A random secret carrying no business meaning minimizes exposed data if the cookie is observed.

The server must still check the context's expiration and state. A user deleting cookies does not automatically revoke a stolen copy; a cookie still present in the browser does not prove it still holds authority on the server.

### SameSite and links opened from email

Webmail is often a different site from the recovery application. With `SameSite=Strict`, the cookie may not accompany the initial navigation from email. `Lax` can suit top-level GET navigations from links, though the design must evaluate the actual navigation route. OWASP explains the difference between Strict and Lax in the [Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html).

A missing cookie on the first request is not enough to conclude the user is definitely using a different browser. It may relate to cookie rules or the link-opening environment.

The landing page should separate displaying instructions from consuming the token. If the design includes an internal redirect or subsequent confirmation step, the server must still verify the binding on the decision request. Navigating through an intermediate page must not serve as an excuse to mint a new B and rebind the token.

## 6. Server-side verification at the authorization point

A proper check does not just ask "does the request have a cookie?". It must verify the relationship among the cookie, token, and action.

Pseudocode:

~~~text
redeemBoundRecoveryToken(request):
    enforceRequestSizeAndTrafficLimits(request)
    validateCsrfAndAllowedRequestOrigin(request)

    submittedSecret = parseRecoveryTokenStrictly(request.body.token)
    browserSecret = parseBindingCookieStrictly(request.cookies)

    context = lookupActiveBrowserContext(browserSecret)
    tokenSnapshot = lookupTokenFromSubmittedValue(submittedSecret)

    if context missing or tokenSnapshot missing:
        rejectWithoutGrantingRights()

    require verifyTokenSecret(submittedSecret, tokenSnapshot.verifier)
    require tokenSnapshot.browserContextId == context.id

    transaction:
        flow = lockRecoveryFlow(tokenSnapshot.flowId)
        currentToken = lockCurrentToken(flow)
        currentContext = lockOrVersionCheckBrowserContext(context.id)

        require currentToken.id == tokenSnapshot.id
        require verifierAndTokenVersionStillMatchCheckedSnapshot()
        require currentToken.state == ACTIVE
        require serverNow() < currentToken.expiresAt
        require currentContext.state == ACTIVE
        require serverNow() < currentContext.expiresAt
        require currentToken.browserContextId == currentContext.id
        require flowStillOpenAndCurrentPolicyAllowsAction()
        require tenantAccountPurposeAndRequestedActionMatchServerState()

        markTokenConsumed()
        grant = createFreshRestrictedRecoveryGrant(
            currentContext.id,
            approvedAccountAndPurpose(),
            boundedExpiry()
        )
        commitConsistentTokenAndGrantState()

    deliverRestrictedGrantSecurely(grant)
~~~

The pseudocode omits algorithmic details, transaction structure, and network-error recovery. During implementation, any revocation or context-change operation must coordinate using the same locking or version-checking mechanism so a revoked context is never accepted from a stale snapshot.

Do not trust `browser_context_id`, `account_id`, or `purpose` sent by the client to override the canonical record. The target account and action must be determined from server-bound data.

Secrets must be verified using an appropriate mechanism with explicit length and format handling. Do not use prefix matching, case-insensitive comparison, or treat two missing values as a match.

If B does not match, do not consume T solely to "prevent retries." Someone who merely knows the link could abuse that to ruin the account owner's recovery attempt. The system still logs the failure and applies abuse controls at an appropriate scope.

Two concurrent valid requests must also not create two new grants from the same T. Browser binding does not replace single-use semantics and atomic consumption.

## 7. Restricted grants after verification must have a new identifier

Context B was originally created before account verification. Therefore, that record should not simply be promoted into a full login session once T validates.

A way to separate roles:

~~~text
B: browser context for recovery
T: proof from recovery channel
G: new restricted recovery grant, issued after T and B validate
~~~

G has a fresh identifier, its own expiration, and permits only the approved action. If G must remain bound to the same browser, G's record must store a link to context B and check that condition when performing sensitive actions.

For example, a G that permits submitting a new password does not automatically grant permission to:

- Change the recovery email address.
- Remove all MFA factors.
- Enroll a new passkey.
- View personal account data.
- Become a regular login session.

Rotating identifiers on privilege elevation and separating pre-/post-verification states help reduce session fixation risk. Lifecycle principles and session ID rotation are covered in [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html).

If a response is lost after the server has consumed T and created G, do not solve it by letting T be reused indefinitely. A retry or continuation mechanism tied to the exact context and operation with explicit scope limits is needed.

Once recovery completes, revoke G and flow data according to policy. Handling existing login sessions is a separate decision of the recovery completion workflow.

## 8. A cookie is not a device fingerprint

A common design mistake is binding a token to User-Agent or IP and calling it secure browser binding.

| Data | What is it useful for? | Why is it insufficient as primary proof? |
| --- | --- | --- |
| User-Agent | Observing environment changes | Can be spoofed; many users share identical values |
| IP address | Traffic origin and risk signal | Can change across networks; many users share NAT |
| Resolution, fonts, timezone | Certain environment analytics | Can change, collide, or be manipulated |
| Client-sent device name | Display or user support | Self-asserted data |
| Random cookie B | Proves knowledge of context secret | Can still be stolen or used in a compromised environment |

If the user switches from Wi-Fi to cellular data while keeping valid T and B, an IP change does not by itself prove they are a different person. If an attacker copies the User-Agent and connects from the same network, that likewise does not prove they are the account owner.

These signals can feed into risk evaluation to request an extra verification step or switch paths. Do not replace that with a binary rule like "same IP passes, different IP blocks all recovery."

A cookie is tied to a cookie jar in a browser profile, not strictly to a human or hardware. Different profiles on the same machine, private browsing mode, and email app webviews may not share that context.

If the true requirement is proving possession of a private key, design a key-proof mechanism using an appropriate protocol. Do not call a bearer cookie or a fingerprint cryptographic proof of a device.

## 9. CSRF protection, fixation, and XSS are separate layers

### CSRF

Because cookies are sent automatically, another website could try tricking the victim's browser into sending a state-changing request. Use the framework's appropriate anti-CSRF mechanism or an equivalent design, verified on the server and bound to the right context.

Do not use a public `flow_id` as a CSRF token. Do not expose secret B to JavaScript merely to copy it into a hidden field as a "CSRF token." Roles should remain separate so the benefits of HttpOnly are not lost.

OWASP describes synchronizer tokens, origin checks, and supporting layers in the [Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html).

### Session fixation

The server must generate B itself. Do not accept an arbitrary value from a URL like `browser_binding=abc` and create a context whose secret equals that value.

An unfamiliar cookie must not implicitly become a privileged context. At initiation, the application can issue a fresh server-generated context; at the step of redeeming a bound T, it must not use that mechanism to overwrite the old binding.

Do not reflect B into URLs, emails, shared links, or an unverified "browser sync" mechanism.

### XSS and compromised environments

HttpOnly restricts direct cookie reading, but malicious code running on the application's origin can still issue requests within the user's context. Therefore, you cannot claim browser binding prevents XSS merely because B does not appear in JavaScript.

Keep recovery pages with a small content surface, handle inputs in their proper context, and restrict third-party scripts. Cookie measures do not replace preventing untrusted code execution.

## 10. Opening links in another browser and losing cookies

A common case:

~~~text
Initiated in Chrome on desktop
    ↓
Email arrives on phone
    ↓
User clicks link inside the email app's webview
    ↓
Has T, but lacks Chrome's B
~~~

If policy requires the same browser context, this is a missing precondition, even though the user may be entirely legitimate.

The application should give clear guidance, such as:

- Open the link using the browser used to initiate the request.
- Return to the open recovery screen and continue via the provided action.
- Start a new request in the desired browser, subject to re-issuance and anti-abuse policies.
- Choose an additional verification route designed for lost context.

Do not transfer B from desktop to phone by stuffing it into the same link as T. When both secrets travel in one URL, leaking the URL can negate the benefit of initial separation.

Do not alter the token record to a new cookie just because the link opener clicks "I am the account owner." Likewise, a CAPTCHA or checkbox does not replace missing proof.

If a context-transfer mechanism exists, it needs explicit eligibility rules, appropriate verification, time bounds, and consistent state finalization. Transferring must revoke the old context's permission per policy, rather than silently letting both share one grant.

When B is cleared or expires, treat it as missing context proof. Do not silently drop binding requirements when the user enables private mode or blocks cookies.

## 11. Landing pages, link scanners, and token-bearing data

An email scanner may open links ahead of the user. A GET request to the link should not automatically consume T or issue G simply because the server saw the token.

You can separate:

1. GET renders a confirmation page that performs no permission changes.
2. The user performs an explicit action.
3. POST verifies T, B, CSRF, and current state before granting permission.

In a model requiring B, scanners typically lack the corresponding context; however, never rely solely on that assumption. The design still needs to distinguish reading a page from executing a state transition.

If T appears in the query string on initial visit, it may surface in logging infrastructure or access history. Control logging across layers, avoid third-party resources on sensitive pages, and set appropriate response policies.

Example:

~~~http
Cache-Control: no-store
Referrer-Policy: no-referrer
~~~

OWASP notes limiting token leakage via referrers in the [Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

After exchanging the token for restricted state, redirecting to a clean URL reduces continued token transmission. It does not erase copies already present in prior logs, emails, or history.

Do not log raw T, B, G, Cookie headers, or full URLs containing tokens in audits. Non-secret token IDs, flow IDs, versions, rejection reason categories, and processing outcomes may be logged under proper access controls.

## 12. Multiple tabs, multiple flows, and expiration

Cookies are usually shared across tabs within the same profile and cookie scope. This has two consequences:

- Browser binding does not distinguish whether the user opened the original tab or another tab in the same context.
- If every recovery request overwrites B with a new value, one tab can break another tab's binding.

One option is to keep a valid context B for the profile and allow separately managed flows to reference that context. Flow counts, lifetimes, and re-issuance behavior still need clear limits.

Do not use B alone to guess "which account the current token belongs to." A shared browser may have multiple requests. Every T and G must be bound to its exact account, tenant, purpose, and flow on the server.

Expirations must be checked independently:

~~~text
token is unexpired
and browser context is unexpired
and recovery flow is unexpired
and restricted grant is unexpired, if already issued
~~~

A client-side valid cookie does not extend a token. A re-issued token also does not indefinitely extend the context or overall flow deadline.

When a context is revoked due to risk, every grant requiring that context must re-check state or version per design. Merely clearing the cookie on one response is insufficient to revoke a copy already exfiltrated.

Ending one flow should also avoid accidentally canceling the context of other flows if policy allows them to coexist independently. Revocation scope must be defined upfront.

## 13. Scenarios requiring clear outcomes

| Scenario | Outcome under cookie-binding model |
| --- | --- |
| Valid T, valid B, state still permits | Can consume T and issue restricted grant atomically |
| Valid T, missing B | Do not auto-grant or recreate binding from T |
| Valid T, B belongs to another context | Reject current path; do not consume T solely for mismatch |
| Valid B, invalid T | Insufficient proof |
| T expired, B still unexpired | Reject T |
| Valid T, but context was revoked | Do not allow a cookie copy to bypass server state |
| IP changed, T and B still valid | Evaluate per risk policy; do not treat IP as a secret |
| Same User-Agent, missing B | Not considered the same bound context |
| GET from link scanner | Do not auto-create grants or consume token |
| Two valid POSTs using the same T | Only one consumption creates a grant per policy |
| Email opened in another profile | Guide continuation or permitted verification path |
| Someone else initiated request and stole T | Binding may still pass; additional verification layers needed |

In a lost-password flow, this mechanism helps control misuse of an individually leaked link. In lost-MFA, passkey, or authenticator flows, it remains only proof of continuity within a web context. It does not elevate the email channel's trust level or allow skipping remaining protective factors.

Binding a token to the browser is valuable when the server establishes the relationship before issuance, keeps the context secret separate from the token, and checks that relationship at authorization time. Handling lost context is also part of the design: fallback routes must not silently drop the condition that the primary route relies on.
