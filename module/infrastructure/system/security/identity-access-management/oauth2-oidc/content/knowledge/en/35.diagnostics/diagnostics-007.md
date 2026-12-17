# `login_required`, `consent_required`, and `interaction_required`

When an application uses OpenID Connect for non-interactive sign-in, it can send an authorization request with `prompt=none`. This parameter instructs the OpenID Provider (OP) not to display any login, consent, or interactive UI to the user. The OP can return a successful result immediately only if session state, consent, and authentication conditions are already satisfied. If user interaction is needed, the OP returns an error such as `login_required`, `consent_required`, or `interaction_required`.

These three errors are not synonymous. `login_required` typically indicates the OP lacks a suitable login session or authentication freshness is insufficient. `consent_required` indicates user approval is needed for the requested permissions. `interaction_required` is broader: the OP needs another form of interaction to fulfill the request, such as policy handling, account selection, or step-up authentication. The application must transition to an appropriate interactive flow, preserve `state`/transaction bindings, and avoid looping the same silent request indefinitely.

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module. The module helps distinguish OAuth 2.0 for authorization from OpenID Connect for authentication, covering authorization codes, PKCE, scopes, access tokens and ID tokens, token validation, session management, consent, refresh and revocation, and attack defenses across web, mobile, and service applications. The content provides general protocol and operational diagnostic guidance; it omits content specific to Java, Spring, or Spring Security.

## 1. Understanding the role of `prompt=none`

`prompt` is an OpenID Connect authorization request parameter controlling how the OP interacts with the End-User. With `prompt=none`, the client asks the OP to process the request without displaying UI. The OP may leverage an existing SSO session, stored consent, and current authentication context to return a result.

`prompt=none` does not mean "force silent login to succeed." It means "do not ask the OP to show interactive UI." If the request cannot be completed under that constraint, the OP must return an appropriate error instead of displaying a login or consent screen.

Conditions that can cause a silent request to fail:

- The user is not signed in at the OP, or the OP session has expired.
- The OP's SSO cookie/session is not sent by the browser in the current context.
- The application requires a more recent authentication than the current OP session provides, e.g., `max_age` is exceeded.
- The user has not consented to the requested scopes or resources.
- Policy requires MFA, step-up authentication, account selection, or confirmation.
- The OP cannot fulfill the request without interaction.

Silent authentication is merely a check of whether current conditions are already sufficient. It does not replace interactive sign-in, does not prove an access token is still valid, and does not grant additional permissions on its own.

## 2. Distinguishing the three errors

| Error | Primary meaning | Typical causes | Appropriate action |
|---|---|---|---|
| `login_required` | User authentication needed | No valid OP session; session expired; `max_age` requires fresh auth; session fails auth requirements. | Direct the user to an interactive login flow; then verify the transaction. |
| `consent_required` | User consent needed | Requested scopes/resources/authorization details lack consent, or prior consent no longer applies. | Initiate an interactive consent request; explain required permissions and follow policy. |
| `interaction_required` | Another interaction needed | Policy requires MFA/step-up, account selection, confirmation, or another non-basic login/consent step. | Use an interactive flow per OP policy; may require step-up or account selection. |

Do not infer detailed root causes solely from error names. Providers may include `error_description` or proprietary sub-codes, yet clients should not rely on free-form description strings to make authorization decisions. Rely on standard error codes, provider documentation, and sanitized telemetry.

## 3. Silent authentication success and failure flows

```mermaid
sequenceDiagram
    actor U as User
    participant App as Application
    participant OP as OpenID Provider
    App->>OP: Authorization request with prompt=none
    OP->>OP: Check session, consent, and policy
    alt Conditions satisfied
        OP-->>App: Successful authorization response
        App->>App: Verify state and continue code exchange
    else Login needed
        OP-->>App: error=login_required
        App->>App: Keep valid transaction handling, switch to interactive login
    else Consent needed
        OP-->>App: error=consent_required
        App->>App: Switch to interactive consent
    else Other interaction needed
        OP-->>App: error=interaction_required
        App->>App: Switch to appropriate interaction/step-up step
    end
```

An error authorization response is still a response to an OAuth/OIDC transaction. The client must verify `state` and corresponding transaction bindings before processing the error. Never skip `state` validation just because the response contains no authorization code.

## 4. Diagnosing `login_required`

### 4.1 No OP session

A user may be signed into the RP application while no longer signed in at the OP. The application's session and the OP's SSO session are two separate sessions. An active RP session cookie does not prove the OP session still exists.

Check:

- Is the user signed in at the OP in the current browser/profile?
- Has the OP session hit an idle timeout or absolute timeout?
- Did the user sign out of the OP, or was the account disabled?
- Is the silent request running in a different browser profile, tab, or embedded context?
- Does the OP apply distinct session policies by client, tenant, or authentication context?

If the OP has no valid session, the proper action is to send the user through an interactive authorization request. Never fabricate an identity from email, UI cache, or a stale RP session.

### 4.2 OP cookies blocked in cross-site contexts

An SPA might try to check SSO using a hidden iframe pointing to the OP. When the OP is in a third-party context, browsers may block or partition cookies. As a result, the OP never receives the SSO cookie and returns `login_required`, even though the user is signed into the OP in a top-level tab.

Check:

- Does the silent request run inside an iframe or top-level navigation?
- Do OP cookies have appropriate `SameSite`, `Secure`, domain, and expiry attributes?
- Does the browser block third-party cookies or enforce storage partitioning?
- Did browser policies, privacy modes, or cookie-blocking extensions change?
- Does the RP rely on hidden iframes for session maintenance without an interactive fallback?

Do not recommend weakening global cookie policies or asking users to enable third-party cookies as a default fix. Prefer top-level redirects, BFF patterns, and provider-supported session mechanisms. Silent SSO via iframes is inherently limited and browser-dependent.

### 4.3 `max_age` requires fresh authentication

OIDC `max_age` limits the allowable age of the user's authentication event. If the authentication timestamp (`auth_time`) is older than requested, the OP may return `login_required` on a `prompt=none` request because it cannot display a reauthentication prompt.

Check:

- Did the request send `max_age`, and is its value appropriate for the business requirement?
- Does the ID token contain the `auth_time` claim when requested?
- Are system clocks and clock skew reasonable?
- Did the application unintentionally pass `max_age=0`, forcing fresh authentication on every silent request?

If the business operation requires reauthentication, transition the user to an interactive flow. Never drop `max_age` or assume an existing RP session suffices in place of fresh authentication at the OP.

## 5. Diagnosing `consent_required`

Consent is the End-User's approval for permissions requested by the client, governed by OP policy. A silent request cannot display a consent screen. If required consent is missing or no longer valid, the OP may return `consent_required`.

Common causes:

- Client newly requests a scope that has not been consented to.
- Client adds a new resource/audience or granular permission.
- Previous consent was revoked, expired, or policy requires re-consent.
- User signed in with a different account lacking the corresponding grant.
- Client registration or tenant policy changed.
- OP does not allow consent to be inferred from an earlier login.

### How to handle

1. Verify which scopes/resources are actually required for the current feature.
2. Do not automatically request every scope of the application when only one feature needs extra permission.
3. Transition to an interactive authorization request per provider policy so the user can review and decide on consent.
4. Clearly explain the new permissions and their purpose; never hide sensitive permissions.
5. After consent, treat the new callback as a separate transaction and verify it completely.
6. If the user declines, maintain an appropriate application state and avoid repeatedly re-prompting for consent.

Never work around `consent_required` by disabling scope validation at the Resource Server, reusing an older token with different permissions, or recording synthetic consent in a local database.

## 6. Diagnosing `interaction_required`

`interaction_required` covers cases where the OP requires interaction that cannot occur during a silent request. Examples include:

- Policy requires MFA or step-up authentication.
- The user needs to pick one account among multiple signed-in accounts.
- The OP requires re-accepting terms of service or security notices.
- A risk engine requires additional verification.
- `acr_values` or `claims` request an authentication context not met by the current session.
- The OP requires interaction under organizational policy or for the chosen authentication method.

### Appropriate action

- Inspect the authentication context requested by the client, such as `acr_values` or `claims`.
- Direct the user to an interactive authorization request so the OP can perform MFA/step-up or account selection.
- Upon return, verify the ID token and authentication context claims against policy, such as `acr`, `amr`, and `auth_time`.
- If the OP cannot satisfy the requested context, deny the sensitive operation and explain which authentication method is required.

Never infer that step-up succeeded merely from receiving an ID token. Verify claims and context per the OP contract; `acr` and `amr` values carry issuer/policy-dependent semantics.

## 7. Choosing the right `prompt` when switching to interactive flow

After a silent request fails, the client may initiate an interactive authorization request with an appropriate `prompt`. Do not blindly cycle through all `prompt` values one by one.

| Value | Meaning | When to consider |
|---|---|---|
| `prompt=login` | Asks the OP to reauthenticate the user | When reauthentication is required or handling `login_required`; still check `auth_time`/policy. |
| `prompt=consent` | Asks the OP to display consent | When explicit consent is required or handling `consent_required`, per OP policy. |
| `prompt=select_account` | Asks the user to choose an account | When multiple accounts exist and account context must be confirmed. |
| Omit `prompt` | OP follows default session and consent policies | When no specific interactive behavior needs to be forced. |

`prompt=login` does not guarantee MFA; if higher assurance is required, use authentication context/step-up per the provider profile. Avoid sending `prompt=consent` routinely when unnecessary, as it causes consent fatigue. `prompt=select_account` must be supported by the OP.

## 8. Handling errors without creating redirect loops

A frequent bug occurs when an application receives `login_required`, immediately resends the exact same `prompt=none` request, fails again, and loops infinitely. This increases OP load, degrades UX, and can trigger rate limits.

Design guidelines:

1. Give each silent attempt a transaction ID and cap the number of attempts.
2. Upon `login_required`, transition once to interactive login or prompt the user.
3. Upon `consent_required`, request interactive consent strictly for the needed scopes.
4. Upon `interaction_required`, transition to the appropriate step-up/selection flow.
5. When a user cancels or declines, record that outcome so prompts do not repeat automatically.
6. Initiate a new silent request only when session/consent state has plausibly changed.
7. Apply backoff/rate limiting for retries triggered across multiple tabs or components.

Illustrative pseudocode:

```text
handleSilentAuthorizationResponse(response, transaction):
    validateStateAndConsumeTransaction(response.state, transaction)

    switch response.error:
        case "login_required":
            markSilentUnavailable("login")
            offerInteractiveLogin(prompt="login")
        case "consent_required":
            markSilentUnavailable("consent")
            offerInteractiveConsent(requiredScopes=transaction.scopes)
        case "interaction_required":
            markSilentUnavailable("interaction")
            startProviderSpecificStepUpOrAccountSelection()
        default:
            handleOtherProtocolError(response.error)
```

This is conceptual pseudocode. Error responses must follow protocol and provider contracts; never treat `error_description` as an executable instruction or grant condition. If the response includes `state`, verify it before trusting the error code.

## 9. Preserving correlation and PKCE when moving from silent to interactive

When a silent request fails, do not arbitrarily reuse the old authorization transaction. A new interactive login/consent attempt should get a new transaction with:

- A fresh random `state` bound to the browser session.
- A fresh PKCE verifier/challenge for the new authorization code transaction.
- A fresh `nonce` if the new OIDC request performs authentication.
- Defined issuer, redirect URI, client ID, and response mode.
- Minimum scopes/resources needed for the interaction.
- Transaction TTL and one-time status.

Never reuse a code verifier after a code has been consumed or a transaction has expired. Never carry over an old `state` to a new request just to make callbacks "match."

If the OP returns an error for a `prompt=none` transaction, the client must verify the error response's `state` and close that transaction. The subsequent interactive transaction is a new transaction; maintain UX continuity via an internal correlation ID rather than reusing `state` as a credential.

## 10. OP session and RP session divergence

An application can have an active local session while the OP session has expired; conversely, the OP session may remain active while the RP's local session has expired. A silent request tests whether the OP can satisfy an authentication request, not the RP's local cookie/session directly.

| RP state | OP state | Possible outcome |
|---|---|---|
| RP session active | OP session active | Silent request can succeed if consent/authentication context match and browser sends OP cookies. |
| RP session active | OP session expired | `login_required`; RP may need interactive login or reauthentication. |
| RP session expired | OP session active | User can sign back in quickly via SSO if silent/top-level flow is supported. |
| RP session expired | OP session expired | Full interactive login required. |
| RP session active | Consent missing | `consent_required` even though OP session is active. |
| RP session active | Step-up unmet | `interaction_required` or error per provider policy. |

Do not rely on an existing RP session to skip token or authentication context checks. Nor should an OP SSO session be treated as proof that the application's local session is still valid.

## 11. Third-party cookie restrictions and silent SSO

Silent SSO in an iframe was historically used to check OP sessions without top-level navigation. However, browser privacy controls can block third-party cookies, partition storage, or restrict tracking. This prevents the iframe from sending OP cookies and causes silent authentication to fail.

When failures occur only on certain browsers:

- Compare top-level navigation against iframe silent requests.
- Check browser version, privacy mode, and third-party cookie policy.
- Check OP cookie attributes and storage partitioning behavior.
- Check whether the provider supports session management, front-channel/back-channel logout, or an appropriate refresh strategy.
- Evaluate BFF and top-level redirects instead of relying on hidden iframes.

Do not assume `SameSite=None; Secure` will always bypass third-party cookie blocking; browsers may still block or partition cookies under their policies. Never ask users to disable privacy protections as a default product workaround.

## 12. Distinguishing login errors from token/API errors

`login_required`, `consent_required`, and `interaction_required` are authorization/authentication interaction errors. They are not equivalent to `401 invalid_token` or `403 insufficient_scope` from a Resource Server.

| Error | Layer | Resolution |
|---|---|---|
| `login_required` | OIDC authorization request | Interactive login/reauthentication. |
| `consent_required` | OIDC authorization request | Interactive consent for needed permissions. |
| `interaction_required` | OIDC authorization request | Step-up, account selection, or policy-driven interaction. |
| `invalid_grant` | Token endpoint | Check authorization code/refresh token, expiry, rotation, client binding; avoid blind retries. |
| `invalid_token` / HTTP 401 | Resource Server | Check access token, issuer, audience, signature, expiry, and token profile. |
| `insufficient_scope` / HTTP 403 | Resource Server | Existing permissions are insufficient; obtain proper authorization/consent if business logic permits. |

Do not trigger re-login merely because an API returns `403`; that can cause a consent loop. Do not refresh tokens just to work around `login_required` when the real issue is the OP session or a reauthentication requirement. A refresh token issues a new access token under an existing grant, but does not prove the user just reauthenticated.

## 13. `max_age`, `auth_time`, and step-up

When an application requires recent authentication, it can send `max_age`. When the OP completes authentication, the ID token may include `auth_time` indicating when the user actually authenticated.

Clients should:

- Send `max_age` matching business needs, avoiding unnecessarily strict values.
- Verify the ID token before reading `auth_time`.
- Evaluate timestamps per clock policy and OP semantics.
- If an assurance level is required, request `acr_values` or `claims` per provider profile and verify returned `acr`/`amr`.
- Never infer MFA merely from the presence of `amr` or an `acr` value not defined in the OP contract.

If `prompt=none` combined with `max_age` forces reauthentication, the OP cannot show UI and may return `login_required`. Switch to interactive step-up/reauthentication. Never drop `max_age` and proceed with a sensitive action as if the original requirement were met.

## 14. Consent and least-privilege scopes

`consent_required` can indicate the client is requesting new permissions or permissions the OP needs re-approved. Before sending the user to consent, verify the application is not over-requesting scopes.

Best practices:

- Request minimum scopes for the current feature.
- Separate baseline permissions from sensitive or rarely used permissions.
- Use incremental authorization when adding permissions later, if supported by the provider.
- Clearly explain why access is needed and what data will be accessed.
- Respect consent denial; avoid nagging with repeated prompts.
- Never use email/UI claims to infer consent was granted.
- Resource Servers must still verify scopes/permissions in access tokens and authorization policies.

Consent at the OP and internal application authorization are two separate layers. A user may consent to a scope while local policy or tenant membership still denies access to a specific resource.

## 15. Logout and session changes

After logout, the RP session may be terminated while the OP session persists, or vice versa. Consequently, a subsequent silent request might succeed via SSO even though the user just logged out of one app, depending on the logout flow and OP policy.

Diagnostics must distinguish:

- Local RP logout: invalidates the application session and clears cookies.
- OP logout: ends the session at the Identity Provider.
- RP-initiated logout: client redirects the user to the OP logout endpoint per OIDC RP-Initiated Logout.
- Front-channel/back-channel logout: session termination notifications per provider-supported profiles.
- Token revocation: revokes refresh/access tokens per semantics; does not automatically clear browser cookies/sessions.

If the product requires full SSO logout, properly configure OP logout and handle callbacks/logout tokens. Never assume the OP session ended merely because the RP deleted local cookies.

## 16. Quick diagnostic matrix

| Symptom | First check | Resolution |
|---|---|---|
| `login_required` right after opening app | OP session, cookies, browser context, `max_age` | Interactive login/reauthentication; check SSO policy. |
| `login_required` only in iframe | Third-party cookies, storage partitioning | Move to top-level flow/BFF or provider-supported mechanism. |
| `login_required` after a fixed interval | OP idle/absolute timeout, `max_age` | Adjust policy if appropriate or prompt reauth. |
| `consent_required` after adding a feature | New scopes/resources/authorization details | Interactive consent for minimum permissions. |
| `consent_required` for new users | Missing consent for subject/client | Show consent per provider policy. |
| `interaction_required` on sensitive actions | MFA/step-up/ACR/AMR policy | Redirect for step-up and verify assurance claims. |
| `interaction_required` with multiple accounts | Account selection | Prompt interactive account selection. |
| Silent request loops infinitely | Retry/redirect loop, missing state machine | Cap attempts and transition once to interactive flow. |
| Failure on one browser only | Cookie/privacy policy/response mode | Test that specific browser; do not disable protections globally. |
| API returns 403, app keeps re-logging in | Confusing authorization failure with login error | Check scopes and resource policies; do not force unneeded logins. |

## 17. Safe logging and telemetry

Record the stage and error code to separate provider, browser, and application issues:

```json
{
  "event": "oidc_silent_auth_failed",
  "request_id": "req-73ac",
  "transaction_ref": "tx-2b19",
  "issuer_alias": "corp-idp",
  "client_id": "web-portal",
  "prompt": "none",
  "error_code": "login_required",
  "response_mode": "query",
  "browser_family": "supported-browser-family",
  "stage": "authorization_response",
  "timestamp": "2026-12-04T09:12:00Z"
}
```

Recommended metrics:

- Silent success/failure rate by issuer, client, and browser.
- Distribution of `login_required`, `consent_required`, and `interaction_required`.
- Silent attempt count per user/session and average redirect count.
- Failure rate by response mode, iframe/top-level, and cookie policy.
- Interactive fallback completion vs. user cancellation rate.
- Non-sensitive outcomes for `max_age`, step-up, and consent flows.

Do not log raw authorization responses, codes, states, nonces, access tokens, refresh tokens, ID tokens, cookies, or unsanitized `error_description` strings. Use internal transaction references and normalized reason codes.

## 18. Test matrix

| Test case | Expected result |
|---|---|
| Active OP session, sufficient consent, `prompt=none` | Silent request can succeed; client validates `state` and response. |
| No OP session | OP returns `login_required`; client transitions to interactive login. |
| Expired OP session | No new session created from failed silent response; interactive login required. |
| Consent not granted | `consent_required`; client requests interactive consent with minimum scopes. |
| User declines consent | Stop permission-gated feature; do not auto-repeat prompts. |
| Policy requires MFA/step-up | `interaction_required` or provider flow; interactive step-up triggered. |
| `max_age` exceeded | Reauthentication per policy; verify `auth_time` upon completion. |
| OP cookie blocked in iframe | Silent flow fails gracefully; falls back to top-level/BFF. |
| Error callback with valid `state` | Handle error code properly after verifying transaction. |
| Error callback with missing/wrong `state` | Reject response; never bypass correlation on error codes. |
| Failed silent request retried repeatedly | Retry/redirect cap prevents loops and provider request storms. |
| API returns `403 insufficient_scope` | Do not auto-loop login; handle permissions/consent separately if appropriate. |
| Valid refresh token while OP session expired | Do not assume refresh token proves reauthentication; enforce `max_age`/step-up policy. |
| Local logout while OP session active | Subsequent SSO behavior matches defined logout policy. |
| Different browser privacy modes | Clear fallback exists without asking users to turn off privacy protections. |

## 19. Troubleshooting checklist

- [ ] Confirmed whether the request uses `prompt=none`.
- [ ] Distinguished `login_required`, `consent_required`, and `interaction_required`.
- [ ] Verified `state` on both success and error responses before handling.
- [ ] Checked that OP session and RP session are separate sessions.
- [ ] Checked cookies/`SameSite`/third-party cookies/storage partitioning and response mode.
- [ ] Checked `max_age`, `auth_time`, `acr_values`, `claims`, and step-up policies.
- [ ] Checked least-privilege scopes/resources/consent.
- [ ] Transitioned to appropriate interactive login/consent/step-up without looping the same silent request indefinitely.
- [ ] Created a new transaction with fresh `state`/PKCE/`nonce` for each interactive flow.
- [ ] Avoided skipping validation, trusting unverified emails/claims, or creating sessions from error responses.
- [ ] Distinguished authorization interaction errors from `invalid_grant`, `invalid_token`, `401`, and `403`.
- [ ] Recorded safe telemetry without logging tokens, codes, `state`, `nonce`, or cookies.
- [ ] Tested target browsers, iframes, top-level redirects, multiple tabs, and logout lifecycles.

## 20. Key takeaways

`prompt=none` instructs the OP not to show UI; if the request cannot complete silently, the OP returns an error. `login_required` generally requires login or reauthentication; `consent_required` requires user approval for permissions; `interaction_required` requires another interaction such as MFA, step-up, or account selection. Validate `state` even on error responses. Separate RP sessions from OP sessions, and remember that third-party cookie restrictions can break silent iframe SSO. `max_age` can force the OP to require fresh authentication; after an interactive flow, check `auth_time` and assurance claims per policy. Never loop `prompt=none` indefinitely, never skip `state`/`nonce`, never substitute refresh tokens for reauthentication, and never turn API 401/403 errors into login loops. When silent flow conditions are not met, transition to the appropriate interactive flow with a fresh transaction and least-privilege permissions.

## Reference specifications

- OpenID Connect Core 1.0 — Authentication Request, `prompt`, `max_age`, `auth_time`, and Authentication Error Response.
- OpenID Connect Session Management 1.0 — Session state and silent authentication considerations.
- OpenID Connect RP-Initiated Logout 1.0 — RP-initiated logout.
- RFC 6749 — *The OAuth 2.0 Authorization Framework*, authorization error responses and scopes.
- RFC 7636 — *Proof Key for Code Exchange by OAuth Public Clients (PKCE)*.
- RFC 9207 — *OAuth 2.0 Authorization Server Issuer Identification*.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*.
- OWASP Cheat Sheet Series — Authentication, Session Management, and OAuth 2.0 Cheat Sheet.
