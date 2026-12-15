# Secure recovery link scheme — Designing secure recovery links

## 1. A recovery link is a path carrying restricted privilege

A recovery link does not merely guide a user to a web page. It usually carries a token that can be used to continue an account recovery step. Therefore, the entire path of the link must be treated as the path of a secret with restricted privilege.

A **secure recovery link scheme** consists of two design layers:

- URI scheme and URL structure: which protocol, which host, which path, and which data are placed into the link.
- Usage contract: how the server verifies the token, when it is consumed, and which actions are permitted afterward.

An HTTPS URL is not yet secure if the host is chosen by an attacker. A strong random token is also not enough if it passes through a click-tracking system or is consumed as soon as an email scanner opens the page.

Illustrative structure example:

~~~text
https://accounts.example.com/recovery/continue?v=1&token=<opaque-token>
~~~

The domain name, version, and placeholder above are for explanation only. There is no real token in the example.

The server must ensure that the link points to the right application, the token only has its granted scope, and opening the page does not itself become an unintended recovery action.

## 2. Clearly define each URL component

| Component | Example | Design rule |
| --- | --- | --- |
| Scheme | https | Issue HTTPS URLs from the start |
| Host | accounts.example.com | Taken from configuration or an allowlisted mapping |
| Port | Default for HTTPS | Only use values within the origin policy |
| Path | /recovery/continue | Fixed route of the recovery flow |
| Query version | v=1 | Select a format from the supported list; do not allow arbitrary downgrade |
| Token | Opaque value | Contains a sufficiently strong secret part and is verified only on the server |
| Continuation destination | A defined internal route | Do not accept an arbitrary URL for forwarding |

An opaque token does not need to expose an email address, phone number, account ID, or MFA loss details in the URL. The server can store the relationship between the token and that data in an internal record.

Do not take `purpose=DISABLE_MFA`, `account=...`, or `expires=...` in the query as the source for privilege decisions. If such fields are present for routing or display purposes, they must be cross-checked against authoritative data.

Similarly, `v=1` must not become a privilege for requesting the server to use an arbitrary algorithm. The input version must belong to the allowlist and match the protected record or protocol.

## 3. The issuing origin must come from a trusted source

A dangerous mistake is constructing the URL from the current request:

~~~text
recoveryUrl =
    request.scheme
    + "://"
    + request.host
    + "/recovery/continue?token="
    + token
~~~

If the host or proxy information can be controlled by the caller, a legitimate email from the service could contain a link to an attacker's host. A user clicking it could send the token to an unauthorized destination.

OWASP requires avoiding direct reliance on the Host header to generate password reset URLs; use a configured URL or a trusted domain allowlist, and use HTTPS. [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)

One way to structure this:

~~~text
server-determined valid tenant
    ↓
managed recovery origin mapping
    ↓
fixed route endpoint
    ↓
newly server-issued token
    ↓
URL built using defined encoding rules
~~~

With multiple tenants or custom domains, the mapping needs a dedicated allowlisting and management process. A domain existing in client-submitted data does not automatically become a valid destination for issuing tokens.

If behind a reverse proxy, only trust forwarded headers from proxies within the configured boundary. Reading `X-Forwarded-Host` instead of `Host` does not by itself solve the problem if external callers can still pass that value to the application.

Compare origins using parsed URL components: scheme, hostname, and effective port according to policy. Do not check using a substring search.

The following two URLs do not point to the intended host:

~~~text
https://accounts.example.com.attacker.example/recovery/continue
https://accounts.example.com@attacker.example/recovery/continue
~~~

In the second example, the part before the `@` character is userinfo, not the destination host. Having the brand name in the displayed string does not prove the URL belongs to the service.

## 4. HTTPS protects transit, not authorization

Issuing an HTTPS link from the start avoids having the token travel over an unencrypted HTTP request before being redirected.

Do not generate:

~~~text
http://accounts.example.com/recovery/continue?token=...
~~~

and rely on redirecting to HTTPS as the entire protection. The token may have already traversed an unprotected hop before that.

The application must keep the entire sensitive flow on HTTPS, including the landing page, loaded assets, and token exchange requests. TLS configuration and TLS termination infrastructure also belong to the protection boundary.

However, HTTPS does not distinguish:

- Whether a token is still valid or has already been used.
- Whether the person opening the link is the account owner or someone who obtained the email.
- Whether a host with a valid certificate belongs to your own service.
- Whether the token's purpose allows changing the password or removing MFA.

Attackers can have an HTTPS website of their own. Therefore, host control and server-side privilege verification remain separate conditions.

## 5. Choose the token placement and understand corresponding leak paths

| Placement | Characteristics | What must be handled |
| --- | --- | --- |
| Query string | Received by the server in the request URL | Access logs, proxies, history, referrer according to policy |
| Path | Also received by the server in the URL | Does not automatically avoid logs or history just by removing the question mark |
| Fragment | Not sent in the initial HTTP request | Needs browser-side logic if sending to the server; scripts can still read it |
| POST body | Suitable for submitting the token after the landing page | Can still be logged by the application, APM, or infrastructure |
| Restricted-privilege cookie after exchange | Reduces continued exposure of the original token in the URL | Requires cookie management, CSRF protection, privilege scoping, and expiration |

No option automatically eliminates all risks.

A query string can be a practical choice for an email link if the system controls the corresponding leak paths. A path is not a way to "hide the token from server logs".

A fragment can reduce the token's appearance in the initial request URL, but it shifts more responsibility onto the frontend. Third-party code, same-origin malicious code, or analytics tools reading the full location can still see the token. Do not choose a fragment and claim the token cannot leak.

POST helps separate state-changing steps from page-reading navigation. It is not an encryption mechanism and does not guarantee the body is hidden from all logging systems.

The placement choice must go along with a single parsing contract. Do not let one layer read the token from the query, another layer read it from the path, and a fallback endpoint accept a digest instead of the original token.

## 6. Tokens must be bound to server-side data

An illustrative record:

~~~yaml
token_id: recovery_tok_12
tenant_id: tenant_3
account_id: account_28
flow_id: recovery_flow_6
purpose: PASSWORD_RESET
verifier_scheme: SHA256_RANDOM_SECRET_V1
verifier: "<verification-value-not-the-raw-token>"
state: ACTIVE
generation: 2
expires_at: "2026-11-23T05:10:00Z"
~~~

The server verifies the received secret part according to an allowed scheme. Then, it checks the scope and current state before accepting.

Required properties:

- The secret is generated by a cryptographic random source, not derived from email or time.
- The secret part has a sufficiently large keyspace to resist guessing per flow requirements.
- The verification record does not need to store the raw token.
- The token has an expiration time and a specific purpose.
- A consumed, revoked, or superseded token must no longer grant privilege.
- The consumption operation coordinates with creating the grant or protected action.

A signed token must also be verified for the correct protocol and appropriate claims. A valid signature does not by itself prove that the token has not been used or superseded.

If the system requires browser or other context binding, the link must be used with that same condition. Missing the corresponding cookie is not a reason for a fallback endpoint to bypass the binding condition.

## 7. Separate opening the link from consuming the token

An email link may be opened by:

- The user.
- An email security scanner.
- A preview renderer.
- Automated link analysis tools.
- Someone the email was forwarded to.

Therefore, do not attach password change, MFA removal, or privileged session issuance to a plain GET request.

RFC 9110 defines safe methods as having essentially read-only semantics, and GET belongs to this group. Applying that here keeps security-sensitive recovery actions outside normal page-reading requests. [RFC 9110 — Safe Methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.1)

An illustrative flow:

~~~text
GET /recovery/continue?v=1&token=...
    → Render a minimal confirmation page.
    → Do not consume the token or grant recovery privilege.

POST /recovery/redeem
    → User performs an explicit action.
    → Check token, context, CSRF, and policy.
    → Atomically consume and create restricted grant G.

303 to /recovery/reset
    → URL no longer carries the raw token.
    → G is carried by an appropriate session mechanism.

POST /recovery/reset
    → Check G, CSRF, and action scope.
    → Perform the approved change and terminate the corresponding privilege.
~~~

An automatic POST that runs immediately when the page loads can still be triggered by scanning environments that execute scripts. Renaming the method does not replace designing the behavior and state-transition conditions.

A confirmation page is also not new identity verification evidence. A "Continue" button helps express intent for the action; it does not turn someone with a stolen link into the legitimate account owner.

Each grant G should only permit the approved step. For a password reset flow, G does not automatically carry permission to register a passkey or disable MFA.

## 8. Reduce leakage via referrer, cache, and page content

A page containing a token in the URL should not arbitrarily load tracking scripts, session recording tools, or third-party resources.

Example response policy:

~~~http
Cache-Control: no-store
Referrer-Policy: no-referrer
~~~

`Referrer-Policy: no-referrer` instructs omitting `Referer` information in related requests under that policy. MDN documentation describes the meaning of this directive. [MDN — Referrer-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Referrer-Policy)

Not every cross-origin request in every configuration sends the full path and query. Referrer content depends on policy and context. However, explicitly configuring an appropriate policy keeps the recovery flow from relying on vague assumptions about environment defaults.

`no-store` aims to prevent storing the response in HTTP caches. It does not automatically remove:

- URLs already in email or browser history.
- Logs at CDNs, reverse proxies, or load balancers.
- Application traces.
- Screenshots.
- Copies at delivery providers.

The landing page should minimize data. Before verification, there is no need to display the full name, list of MFA factors, or account details merely because the query has a seemingly valid token.

If placing the token into a form for POST submission, it must be encoded properly for the HTML context and not placed into executable code. XSS and CSRF protections still need to be applied according to the application's design.

## 9. Redirects and tracking can send tokens to the wrong place

### Avoid arbitrary forwarding targets

A URL like:

~~~text
https://accounts.example.com/recovery/continue
    ?token=<T>
    &next=https://attacker.example/collect
~~~

can create a risk of unauthorized redirection. If logic also forwards the token or grant to `next`, recovery privilege can also be carried away.

A more controllable approach is to use an internal route key:

~~~text
continuation = PASSWORD_RESET_FORM
~~~

The server maps that key to an approved fixed route. There is no need to let the caller choose an arbitrary URL.

If a return URL must be accepted, use a proper URL parser or helper, and validate components and usage permissions. Do not just check that the string starts with `/`, because a value like `//attacker.example/path` can be interpreted as an external destination.

OWASP recommends restricting and validating redirect destinations rather than trusting unverified input. [OWASP — Unvalidated Redirects and Forwards Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Unvalidated_Redirects_and_Forwards_Cheat_Sheet.html)

### Click tracking and link shortening

An intermediary service may wrap URLs into tracking links. If the destination URL contains T, the intermediary system may keep a copy of T in configuration, logs, or reports.

For recovery flows, explicitly decide whether tracking and shortening are allowed. Do not reuse the same marketing configuration for emails carrying security tokens.

Even when sender-side tracking is disabled, recipient-side mail protection systems may still process links. The design must not assume only the user's browser can see or open the URL.

Do not paste a link containing a real token into a public URL checker tool to diagnose an incident. Pasting it there gives the secret to another party.

## 10. Construct links under a narrow contract

The pseudocode below illustrates the issuance step, not a complete service implementation:

~~~text
createRecoveryLink(serverContext, recoveryRequest):
    enforceAbuseControls(recoveryRequest)

    scope = resolveAllowedRecoveryScope(serverContext, recoveryRequest)
    endpoint = configuredRecoveryEndpoint(scope.tenant, scope.route)

    require endpoint.scheme == "https"
    require endpoint.origin is explicitly approved
    require endpoint has no userinfo
    require endpoint.path == approvedPathFor(scope.route)
    require endpoint has no unexpected query or fragment

    secret = generateCryptographicallyRandomSecret()
    publicToken = encodeAccordingToTokenVersion(secret)
    verifier = deriveServerVerifier(secret, scope)

    transaction:
        requireCurrentScopeAndPolicyStillAllowIssuance(scope)
        saveTokenVerifierAndBoundMetadata(verifier, scope)
        saveProtectedDeliveryTaskForApprovedDestination(
            endpoint,
            publicToken,
            scope
        )
        commit()

    return genericRequestAcceptedResponse()
~~~

Points to keep clear:

- The endpoint is taken from managed configuration, not assembled from a client-supplied base URL.
- Dynamic data is encoded appropriately for its URL position.
- Do not dispatch the token as issued if the state-persistence transaction fails.
- The delivery channel is taken from an approved decision, not arbitrarily changed per request.
- If retaining the token for resending, the delivery store needs separate protection and an appropriate retention period.
- Public responses do not need to return the token to someone who merely entered an email address.

At the link-receiving step, the parser needs to limit length, character set, number of fields, and version. If there are two duplicate-named token parameters, proxies, frameworks, and business logic must not pick different values. The receiving contract must handle ambiguous cases consistently.

Do not URL-decode multiple times across different layers without rules. Do not "auto-fix" a token by changing case or stripping extra characters to try to make it match.

## 11. Privilege checkpoints must re-verify state

An illustrative token redemption process:

~~~text
redeemRecoveryLink(request):
    enforceSizeAndRateLimits()
    validateExpectedRequestMethodAndCsrfContext()

    token = parseExactlyOneSupportedToken(request)
    snapshot = locateTokenInTrustedScope(token)
    require verifySubmittedSecret(token, snapshot)

    transaction:
        current = lockCurrentTokenAndRecoveryState(snapshot)
        require checkedVerifierAndVersionStillMatch(current, snapshot)
        require current.state == ACTIVE
        require currentTokenAndFlowHaveNotExpired()
        require currentTokenHasNotBeenReplacedOrRevoked()
        require tenantAccountPurposeAndContextStillMatch()
        require recoveryPolicyAllowsTheRequestedStep()

        consumeTokenConditionally()
        grant = createUniqueRestrictedGrant()
        recordAuditWithoutSecrets()
        commit()

    return grantUsingApprovedSessionMechanism()
~~~

The path in the URL does not itself determine privilege. A token issued for an email verification step must not be usable to call an MFA removal route merely because the caller changed the path.

When two nodes receive a link simultaneously, consumption and grant creation must remain consistent so that only the permitted outcome succeeds. A matching signature or digest does not prevent reuse if state has not been locked atomically.

If the authoritative data store is unavailable, do not use a stale ACTIVE cache entry to grant privilege. If the client loses the response after commit, retry handling must avoid creating an additional grant from the same token.

A used or expired link can lead to an appropriate continuation notice. Do not expose internal details such as the verifier, number of matching bytes, or full account state to an unverified caller.

## 12. Reissuance, app handoff, and post-recovery sessions

### Issuing a new link

Define whether "resend" means resending the same task or issuing a new token. If a new token replaces an old token, the server must enforce a consistent validity relationship.

Do not allow an unauthenticated public request to continuously invalidate all active links without abuse controls. That could be used to block the account owner from completing recovery.

An old email arriving late must not revive an old token. Delivery order is not the source of truth for the currently valid token.

### App handoff

If the flow needs to open a mobile app, design app identification and privilege exchange separately. Do not let the client arbitrarily change the scheme from HTTPS to a self-declared value and pass the raw token along.

A restricted, short-lived, single-use handoff code can be part of the design, but it also needs to be bound to the right destination and action. Do not assume adding another redirect is enough to protect the handoff.

### Sessions and verification level

Completing a step from a link can create a restricted recovery session. This session needs an appropriate identifier and lifetime, cookie protections, and privilege checks at sensitive actions.

Password recovery does not automatically permit full login or replacing all authentication factors. Lost MFA, passkey, or authenticator device flows may require additional evidence and separate risk decisions.

After the final action completes, handle the grant, related tokens, and existing sessions according to the flow's policy. Do not merely remove the token from the address bar and consider the privilege lifecycle finished.

## 13. Scenarios requiring clear outcomes

| Scenario | Appropriate behavior |
| --- | --- |
| Request supplies a different Host during the recovery request step | Do not use that value directly to issue the URL |
| URL uses HTTPS but an off-list host | Do not treat it as a valid recovery URL of the service |
| Token is in the path | Still control logs, history, and leak paths |
| Token is in the fragment | Do not assume frontend or scripts cannot see it |
| Scanner opens GET | Do not automatically consume the token or create a grant |
| Automatic POST on page load | Do not treat the method name as sufficient proof of intent |
| `next` parameter points externally | Reject or map to an approved destination |
| URL has multiple token parameters | Handle according to an unambiguous contract |
| Valid token that has been superseded | Do not grant privilege even if the old expiration has not elapsed |
| Valid token with a different purpose | Do not allow changing the action by editing the route |
| Two requests submit the token concurrently | Finalize outcome strictly under single-use rules |
| Clean URL after redirect | Reduces onward token transmission; does not erase existing copies |
| Tracking keeps a copy of the URL | Treat it as a secret access path |
| Email link used in a lost-MFA flow | Only holds the level of evidence the email channel is permitted to provide |

A secure link design must preserve both destination and privilege semantics: controlled origin, protected token in transit, clear parsing, and server-side state finalization. Those properties must still hold when links are opened automatically, forwarded, resent, or used concurrently.