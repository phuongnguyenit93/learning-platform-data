# Managing Protocol Errors and User Experience

Within module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, a login or authorization flow traverses multiple components: the client application, browser, authorization server (AS), OpenID Provider (OP), token endpoint, UserInfo endpoint, and resource server (RS). Each component can reject a request for different reasons. If the application collapses every error into a generic "Login failed" message, users do not know what to do next; if it renders raw protocol errors verbatim, the application can leak internal information or security details.

Good design maintains two consistent perspectives. From the **protocol perspective**, clients and services must interpret OAuth/OIDC error codes, HTTP statuses, `state`, issuer, and transaction context accurately. From the **user experience perspective**, users receive concise messages with clear next actions without being prompted to repeat unsafe operations. Operational logs record sufficient diagnostic data without capturing authorization codes, access tokens, refresh tokens, client secrets, or sensitive authentication data.

This lesson applies to web, mobile, CLI, and service-to-service applications. OAuth 2.0 is an authorization mechanism; OpenID Connect adds identity authentication. Distinguish user authentication errors, client authentication errors, authorization grant errors, and resource access errors. The principles below represent cross-platform protocol and integration design knowledge, independent of Java, Spring, or Spring Security.

## 1. Error map across each stage of the flow

Errors should be classified by where they occur and which transaction is underway:

| Stage | Key components | Example errors | What the client should do |
|---|---|---|---|
| Discovery | OIDC client and metadata endpoint | Invalid issuer/metadata, endpoint unreachable | Halt flow, check issuer configuration and connectivity |
| Authorization | Browser and AS/OP | `access_denied`, `login_required`, `invalid_request` | Verify `state`/issuer, then guide the user |
| Callback | Client | State mismatch, issuer mismatch, missing code | Reject response, do not exchange code |
| Token exchange | Client and token endpoint | `invalid_grant`, `invalid_client`, `invalid_scope` | Classify credential, code, grant, and configuration |
| ID token validation | OIDC client | Invalid signature, `iss`, `aud`, `nonce`, or `exp` | Reject login, record safe reason code |
| UserInfo | OIDC client and OP | `invalid_token`, subject mismatch | Refresh/re-authenticate per policy or abort |
| Resource API | Client, gateway, and RS | `invalid_token`, `insufficient_scope`, policy deny | Handle 401/403 and resource permissions |
| Device authorization | Device client and AS | `authorization_pending`, `slow_down`, `expired_token` | Poll per interval or end transaction |
| Refresh | Client and token endpoint | `invalid_grant`, reuse, client authentication error | Coordinate refresh, prompt re-login when needed |
| Logout/revocation | Client, OP, and AS | Endpoint failure, callback state mismatch, unconfirmed revocation | End local session safely and communicate accurate status |

Do not use a single error handler for every stage. For instance, `invalid_grant` at the token endpoint differs from `insufficient_scope` at a resource server; `login_required` from the OP also differs from a network error calling discovery.

## 2. Three layers to distinguish: protocol, product, and operations

An incident can manifest across three layers:

- **Protocol error:** request missing parameters, redirect URI mismatch, expired code, failed client authentication, or invalid token.
- **Business/product error:** account not invited to the organization, user lacks membership, consent denied, or permission not granted.
- **Operational error:** DNS/TLS/network timeout, OP outage, stale JWKS, or overloaded downstream dependency.

User-facing messages should be action-oriented without forcing users to decipher OAuth error codes. Operations staff need reason codes and correlation IDs to locate the exact request. Never turn an operational failure into a "wrong password" message, as doing so prompts users to retry logins repeatedly and hides the real root cause.

## 3. Error structure at the authorization endpoint

When an authorization request cannot complete, the AS typically returns errors by redirecting to the registered redirect URI with parameters such as:

- `error`: protocol error code.
- `error_description`: client-targeted description, if present.
- `error_uri`: documentation URI for the error, if present.
- `state`: value binding the response to the initial request.
- `iss`: issuer identifier in the authorization response when the AS supports RFC 9207.

Illustrative example:

~~~http
HTTP/1.1 302 Found
Location: https://app.example.com/oauth/callback?error=access_denied&state=RANDOM_STATE
~~~

The client must verify `state` before trusting or processing the callback. With multiple issuers, verify the issuer against configuration and mix-up protections. Never process a callback merely because the URL carries an `error` or `code` parameter.

Never display raw `error_description` in the UI. That value can contain technical details, configuration info, or text controlled by an external server. Clients should map known error codes to safe messages while storing raw descriptions only in scrubbed logs if policy allows.

## 4. Common OAuth errors at the authorization endpoint

| Error | Common meaning | Appropriate action |
|---|---|---|
| `invalid_request` | Request missing parameters or malformed | Do not retry the exact request; inspect client integration |
| `unauthorized_client` | Client not permitted to use that response type or flow | Stop flow and report configuration error to operations |
| `access_denied` | User or AS denied the request | Respect decision; allow retrying when user initiates |
| `unsupported_response_type` | AS does not support requested response type | Fix flow configuration in client/AS |
| `invalid_scope` | Requested scope invalid or unauthorized | Reduce scopes to match use case and check registration |
| `server_error` | AS encountered an unexpected error | Display temporary error, allow controlled retry |
| `temporarily_unavailable` | AS temporarily unable to handle request | Retry later with backoff and limits |

Exact lists depend on endpoint, extensions, and profiles. Clients must not assume every AS returns identical `error_description` values or HTTP statuses for front-channel errors. Rely on standard error codes, `state`, issuer, and the integration contract.

## 5. OIDC errors requiring user interaction

OIDC defines error codes indicating the OP cannot complete an authentication request without additional interaction:

| Error | Meaning | Expected UX |
|---|---|---|
| `login_required` | User needs to sign in | Open interactive login |
| `consent_required` | Consent needed but request disallowed interaction | Explain user needs to grant permissions |
| `interaction_required` | OP requires other interaction | Re-initiate interactive flow |
| `account_selection_required` | Account selection needed | Let user pick account at the OP |
| `session_selection_required` | Session selection needed | Guide session selection if OP supports it |

These errors typically occur when the client uses `prompt=none` or requests non-interactive authentication. Do not loop `prompt=none` continuously; if the OP needs interaction, switch to an interactive flow or report that the current session does not satisfy policy.

Do not treat `login_required` as a bad password error. The OP is stating no eligible session exists to fulfill a silent request.

## 6. Callbacks must verify transactions before displaying errors

The callback is a critical trust point. Before processing either a success or error response, the client must:

1. Look up the pending transaction by `state`.
2. Match `state` against the random value stored when initiating the flow.
3. Verify the issuer/AS matches the transaction.
4. Confirm the redirect/callback arrived at the registered endpoint.
5. Only then interpret `code` or `error`.
6. Delete the temporary transaction state once completed or expired.

If `state` is missing, mismatched, or the transaction does not exist, reject the callback. Never render `error_description` or proceed with login using unbound callback parameters.

Never log full callback URLs in access logs if the URL carries authorization codes, `state`, or sensitive parameters. Apply redaction at reverse proxies, analytics, and crash reporters.

## 7. Errors at the token endpoint

The token endpoint normally returns errors as JSON in the response body. In OAuth 2.0, common error codes include:

| Error | Meaning | Diagnostic hint |
|---|---|---|
| `invalid_request` | Missing/invalid parameters or malformed request | Check `grant_type`, `code`, `redirect_uri`, encoding |
| `invalid_client` | Client authentication failed | Check authentication method and credentials |
| `invalid_grant` | Code, refresh token, or grant invalid | Check expiry, reuse, client binding, and grant status |
| `unauthorized_client` | Client not permitted to use grant type | Check client registration and policy |
| `unsupported_grant_type` | AS does not support grant type | Check configured flow |
| `invalid_scope` | Requested scope invalid or exceeds permissions | Check registered scopes and consent |

Extensions may define additional errors, such as `invalid_target` in certain profiles. Never assume every extension error code is standard across all AS implementations.

Example:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_grant",
  "error_description": "The authorization code is expired or already used"
}
~~~

Clients should not display `error_description` verbatim. Log error code, endpoint, client reference, grant type, and correlation ID; never log codes or refresh tokens.

## 8. Distinguishing `invalid_client` from `invalid_grant`

These two errors are frequently conflated:

- `invalid_client`: the AS rejects how the client proves its identity. Causes may include wrong/expired secret, JWT assertion with wrong signature/audience/exp, invalid certificate, or method mismatch against registration.
- `invalid_grant`: the client was recognized, but the submitted grant/token is no longer valid. Examples include expired/used authorization code, revoked refresh token, wrong client binding, or refresh token rotation detecting reuse.

Remediation differs. `invalid_client` normally requires operations teams to check client credentials, keys, certificates, and configuration. `invalid_grant` may require prompting the user to log in again or investigating refresh-token reuse. Never ask a user to change their password when the actual failure is a client secret or already-used code.

## 9. Refresh token and rotation errors

A refresh token is a credential capable of minting new access tokens. When rotation is enabled, each successful refresh can return a new refresh token and invalidate the old one.

Scenarios to handle:

- Refresh token expired or revoked: prompt the user to re-authenticate.
- Refresh token already used: could be concurrent requests or suspicious reuse.
- Two concurrent refresh requests: one may use the old token after the other already rotated it.
- Response lost after AS rotated: client lacks the new token and needs recovery per provider semantics.
- Client authentication failure: resolve config/credentials rather than looping refreshes endlessly.

Use single-flight or a per-session mutex so only one refresh transaction runs at a time. When rotation detects reuse, the AS may revoke the token family; the client should end the local session and require re-login per policy rather than retrying the old token continuously.

## 10. Resource server and Bearer token errors

Resource servers return errors per HTTP and Bearer Token Usage (RFC 6750). Common errors:

| Error | Typical HTTP status | Meaning |
|---|---:|---|
| `invalid_request` | 400 | Request uses malformed token or multiple token transmission methods |
| `invalid_token` | 401 | Token expired, invalid signature, wrong issuer/audience, or invalid |
| `insufficient_scope` | 403 | Token valid but lacks sufficient scope for the operation |

Example challenge:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="billing", error="invalid_token"
Cache-Control: no-store
~~~

And when lacking scope:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="invoices.write"
~~~

Clients should not automatically request broader scopes the instant they receive 403. Initiate a new authorization request only when there is a clear use case, the user understands the added permissions, and policy permits it.

## 11. Distinguishing 401, 403, and 404

- **401 Unauthorized:** request lacks valid credentials or token is invalid; client may need to re-login or acquire a fresh token.
- **403 Forbidden:** identity/token is accepted, but lacks permission for the action.
- **404 Not Found:** resource does not exist or the server intentionally hides its existence per policy.

Never turn every 403 into "session expired". That causes unnecessary token refreshes or re-logins. Also never automatically retry an API with a fresh token when the root cause is missing object-level permissions or tenant membership.

User messages can say "You do not have permission to perform this action" without revealing whether a resource exists. Richer details belong only in controlled internal logs.

## 12. OIDC ID token validation errors

An OIDC client must reject ID tokens that fail validation. Failures may include:

- Invalid signature or algorithm outside the allowlist.
- Issuer does not match the transaction's issuer.
- Audience does not include `client_id`.
- `azp` invalid when required.
- `exp` passed or unreasonable time claims.
- `nonce` mismatch.
- `kid` not found in trusted JWKS.
- Token type or profile invalid for the context.

These are security errors, not wrong-password user errors. Never create an application session from an unverified ID token. Log a specific reason code, issuer alias, `kid`, and correlation ID; never log the full token.

If the JWKS endpoint is temporarily failing, never accept unverified signatures. Cached keys may be used within defined policy and freshness limits; if no matching key is available, stop authentication and report a temporary service error.

## 13. UserInfo errors and subject mismatch

The UserInfo endpoint requires a valid access token intended for the corresponding OP/resource. If the token is expired or invalid, the OP returns an error per profile. Additionally, OIDC requires the `sub` claim in the UserInfo response to match the verified ID token's subject.

If a subject mismatch occurs:

- Do not use the profile response to update the current user.
- Do not fall back to looking up the account by email.
- Emit a security event with issuer, request ID, and protected subject references.
- Abort the transaction or require re-authentication per policy.
- Inspect token handling, issuer routing, caches, and UserInfo integration.

A mismatch may indicate misconfiguration or token/response swapping. Treat it as an identity-binding failure, not a display-name formatting glitch.

## 14. Device Authorization Grant errors

Device clients normally poll the token endpoint while waiting for user confirmation. RFC 8628 defines several specific errors:

| Error | Meaning | What the client should do |
|---|---|---|
| `authorization_pending` | User has not completed approval yet | Continue polling per `interval` |
| `slow_down` | Polling too fast | Increase polling interval per specification |
| `access_denied` | User denied authorization | End transaction and notify user |
| `expired_token` | Device code expired | Start a new transaction when user initiates |

Do not poll continuously upon receiving `authorization_pending`; respect `interval`. On `slow_down`, increase wait intervals with backoff. After `expired_token`, never reuse the old `device_code`.

Device UI messages should say "Waiting for confirmation on the sign-in page" and display a clear expiration countdown. When the user denies or the code expires, do not leave the device waiting indefinitely.

## 15. PAR, JAR, and discovery errors

Extensions also carry specific errors:

- Pushed Authorization Requests (PAR): invalid/expired `request_uri`, client not permitted to use PAR, or AS unsupported.
- JWT-Secured Authorization Request (JAR): request object invalid signature, issuer/audience, `exp`, or client binding.
- Discovery: malformed metadata, issuer mismatch, endpoints outside trust configuration, or JWKS fetch failure.

Never fall back silently from PAR/JAR to an unprotected authorization request if policy mandates PAR/JAR. If the provider temporarily fails, report that login service is temporarily unavailable and retain the correlation ID for support investigation.

Never dynamically fetch discovery metadata from an unverified issuer. Trust configuration failures must be handled as configuration/security errors rather than asking the user to try another issuer.

## 16. Logout and revocation errors

Logout spans multiple scopes:

- Local logout: ending the session and clearing credentials at the client.
- RP-Initiated Logout: requesting the OP to end the SSO session.
- Token revocation: requesting the AS to revoke tokens or grants.
- Remote session termination: ending backend or other device sessions per feature design.

If the OP logout endpoint encounters a network error, the application can still complete local logout and inform the user that the session on this app has ended; never claim all SSO sessions ended. If a revoke request times out, server-side revocation remains unconfirmed. Do not re-submit a refresh token already deleted from secure storage without a safe recovery policy.

The revocation endpoint may return success without revealing whether the token was previously active. Clients must not interpret the response as proof that all self-contained access tokens immediately stopped working at every RS.

## 17. Retries: which errors can be retried?

Retrying should not be the default reflex for every OAuth error. Classify by idempotency and transaction state:

| Request/operation | Retry? | Conditions |
|---|---|---|
| Discovery GET/JWKS GET | Yes | Timeout/5xx, with backoff and rate limits |
| Authorization request | Never blindly repeat | Start a new transaction after handling `state` and UX |
| Authorization code exchange | Never blindly retry | Code is single-use; if response lost, handle via provider/session recovery |
| Refresh token rotation | Never blindly retry old token | Single-flight; handle ambiguous responses per policy |
| Introspection POST | Permitted per policy | Read-only status query; backoff and timeout |
| Revocation POST | Permitted per endpoint semantics | RFC 7009 response limits state leakage; never log tokens |
| Device token polling | Yes | Respect `interval`, `slow_down`, and expiry |
| Resource API GET | Permitted | Check network/5xx errors and idempotency |
| Resource API write/delete | Only with safeguards | Idempotency keys or duplicate-action prevention |

When a token exchange response is lost after the AS already consumed the code, the code may no longer be reusable. Do not retry the same code repeatedly; safely restart the authorization flow while avoiding duplicate sessions.

## 18. User-facing error messages

Messages should be concise, clear, and state the next action:

| Scenario | Suggested message |
|---|---|
| User denies consent | "You declined to grant permissions. No new access was granted." |
| Login session expired | "Your sign-in session has expired. Please sign in again to continue." |
| Identity service temporarily failing | "The sign-in service is temporarily unavailable. Please try again later." |
| Insufficient permissions | "Your account does not have permission to perform this action." |
| Account not in organization | "This account has not been invited or activated in this organization." |
| Login verification incomplete | "Could not verify your sign-in session. Please start again from the application." |
| Device timeout | "The confirmation code has expired. Please request a new code on your device." |

Never display stack traces, internal endpoints, database names, client secrets, tokens, raw `error_description`, or details enabling attackers to enumerate existing accounts. Avoid "email does not exist" messages if they expose user enumeration.

## 19. Guiding next actions without causing loops

Each message should present one primary action:

- "Sign in again" when the session truly expired or the grant is no longer valid.
- "Return to app" when the user denied consent.
- "Contact administrator" when tenant membership or client policy needs provisioning.
- "Try again later" when the service is temporarily unavailable.
- "Start over" when transaction `state`/code/device code expired.
- "Open permissions settings" when viewing or revoking consent is needed.

Never render an automatic Retry button for `invalid_client`, `invalid_scope`, redirect mismatch, or issuer mismatch. These are configuration or trust failures; repeating them will not fix the underlying cause.

## 20. Safe logs and correlation IDs

Each transaction should carry a secret-free correlation ID linking events across client, AS, OP, gateway, and RS.

Useful log fields:

- Timestamp and service/component.
- Correlation ID, trace ID, or request ID.
- Endpoint/operation name.
- Configured issuer alias.
- Normalized client reference.
- Grant type or flow name.
- OAuth/OIDC error code.
- HTTP status and latency.
- Validation reason code.
- Retry count and upstream dependency status.
- Allow/deny decision and policy reference if applicable.

Never log:

- Raw authorization codes, access tokens, refresh tokens, or ID tokens.
- Client secrets, private keys, JWT assertions, or `device_code`.
- Passwords, OTPs, recovery codes, or session cookies.
- Full callback URLs if they contain `code`/`state`.
- Personal data unnecessary for diagnostics.

Redaction must apply across application logs, reverse proxies, WAFs, APM, distributed tracing, crash reports, and analytics. Redacting tokens at only one layer is insufficient.

## 21. Severity classification and escalation

| Level | Examples | Handling |
|---|---|---|
| Informational | User intentionally denies consent | Record event, do not raise incident |
| User action required | `login_required`, `consent_required`, expired device code | Guide next user action |
| Configuration issue | `invalid_client`, redirect mismatch, `invalid_scope` | Route to integration/identity operations team |
| Service degradation | Timeouts, `temporarily_unavailable`, JWKS fetch failure | Monitor SLOs, bounded retries, status page |
| Security event | State/issuer mismatch, signature failure, refresh reuse, client abuse | Emit security event and investigate |
| Critical incident | Signing key compromise, large-scale token theft | Trigger incident response and revoke/rotate |

Do not treat every `access_denied` as an attack; users have the right to decline. Likewise, do not treat `state` mismatch as a routine UX glitch; it can indicate callback injection or transaction confusion requiring investigation.

## 22. Localization and accessibility

Authentication errors often interrupt users mid-task. Ensure:

- Use the user's selected language consistently across app/OP where controllable.
- Translate messages by meaning rather than translating protocol error codes literally.
- Do not rely solely on color to convey errors and states.
- Ensure screen reader compatibility; move focus appropriately to the error banner.
- Keep messages visible long enough to read and provide clear actions.
- Do not wipe out forms or user-entered content unnecessarily.
- Prevent infinite redirect loops between the app and OP.
- Allow canceling the transaction and returning to the application.

Never translate or alter parameter names, OAuth error codes, issuers, or protocol values inside technical logs. User interface copy and diagnostic telemetry are separate layers.

## 23. Protecting privacy in error messages

Error messages can inadvertently disclose whether a user exists, which tenant they belong to, or which authentication method they use.

For instance, during login discovery or account recovery, a "No such account" message can aid attackers in enumerating email lists. Use neutral wording such as "If the details match an account, further instructions will be sent."

At resource servers, 404 may be returned instead of 403 to conceal resource existence per policy. Maintain consistency so status codes, timing, or response bodies do not create side channels.

Expose tenant membership, client registration, or policy specifics only to authenticated users authorized to view them. Never embed another user's claims or subject identifier in an error response.

## 24. End-to-end example: reused refresh token

A mobile app uses refresh token rotation. Two background tasks concurrently notice the access token is about to expire and both send refresh requests. The first succeeds and receives a new refresh token; the second sends the old token and is rejected by the AS or triggers reuse detection.

The application must not show two error popups or keep retrying the old token. The proper design is:

1. Use single-flight so only one refresh request runs per session.
2. Synchronize saving the new token before allowing other tasks to proceed.
3. If `invalid_grant` still occurs, check session state and reuse policy.
4. When the grant/token family is revoked, clear local credentials and terminate the session.
5. Display a single message: "Session expired, please sign in again."
6. Log correlation ID, client reference, and reason code; never log the refresh token.
7. If reuse signs point to another device, emit a security event and investigate.

Never silently recreate a session by reusing an old refresh token or falling back to a password grant.

## 25. End-to-end example: insufficient scope at a resource API

A user logs in successfully and receives an access token with scope `invoices.read`. Later they click "Issue Invoice"; the API requires `invoices.write` and returns 403 with `insufficient_scope`.

The application should:

1. Not treat the access token as broken or the session as expired.
2. Verify whether the feature genuinely requires write permission.
3. If the use case is valid and the AS supports incremental authorization, initiate an authorization request requesting the additional scope.
4. Clearly explain the new permission and purpose prior to consent.
5. Once granted, obtain a token matching the target audience/resource.
6. If the user declines or policy denies permission, maintain the insufficient-permission state without looping prompts.

Do not request all administrative scopes upfront just to avoid encountering 403. Least privilege limits impact if a token is compromised.

## 26. OAuth/OIDC error and UX design checklist

- [ ] Each endpoint has a clear error taxonomy and owner.
- [ ] Authorization callbacks verify `state` and issuer before handling both success and error responses.
- [ ] Raw `error_description` or `error_uri` is never displayed to end users.
- [ ] `invalid_client`, `invalid_grant`, `unauthorized_client`, and `invalid_scope` are distinguished.
- [ ] OIDC `login_required`, `consent_required`, and `interaction_required` trigger appropriate interactive flows.
- [ ] ID token validation failures always block session creation.
- [ ] UserInfo `sub` must match the ID token `sub`.
- [ ] Resource servers return and clients interpret 401, 403, 404, and Bearer challenges accurately.
- [ ] Device flow respects `authorization_pending`, `slow_down`, `access_denied`, and `expired_token`.
- [ ] Refresh token rotation enforces single-flight and handles reuse/ambiguous responses.
- [ ] Authorization code exchanges are never blindly retried after timeouts.
- [ ] Retries apply backoff, jitter, caps, and idempotency classification.
- [ ] Logout/revocation accurately communicates scope and confirmation status.
- [ ] Correlation IDs link components without carrying secrets.
- [ ] Log redaction is enforced across apps, proxies, APM, and analytics.
- [ ] User messages state clear next actions without enabling user enumeration.
- [ ] Localization and accessibility are implemented.
- [ ] Negative tests cover state mismatch, issuer mismatch, token errors, scope denials, refresh reuse, and callback replay.

## 27. Key takeaways

- OAuth/OIDC errors must be classified by endpoint, transaction, and failure layer.
- Error codes are for clients; users need clear messages and next actions.
- Authorization callbacks must verify `state` and issuer before processing errors or codes.
- `invalid_client` is a client authentication failure; `invalid_grant` indicates an invalid grant/token.
- OIDC `login_required` or `consent_required` usually requires user interaction, not silent request loops.
- ID token validation failures must block session creation; never use unverified tokens.
- Resource APIs must distinguish 401 `invalid_token` from 403 `insufficient_scope` or policy denials.
- Device flow must respect `interval` and `slow_down`.
- Authorization code exchanges and refresh rotations must not be blindly retried when server consumption state is unknown.
- Logs need correlation IDs and reason codes, never codes/tokens/secrets.
- Messages must be truthful about local logout, OP logout, and revocation; never claim unconfirmed state.
- Good UX supports denial, cancellation, safe retries, localization, and avoiding data leakage.

Well-designed error handling preserves protocol semantics across the system while helping users understand what to do next without leaking secrets. When each endpoint applies tailored classification, logging, retry rules, and messaging, applications handle OAuth/OIDC errors cleanly, prevent login loops, and preserve investigative visibility during security incidents.
