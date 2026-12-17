# Interaction Required Errors When Silent Login Fails

## Context and Objectives

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, in the **OIDC Flows** chapter. The module helps learners distinguish OAuth 2.0 used for authorization from OpenID Connect used for authentication; understand authorization codes, PKCE, scopes, access tokens, and ID tokens; validate tokens, manage sessions, consent, refresh, and revocation; and defend against attacks in web, mobile, and service applications.

This is general security knowledge, applicable at the protocol level across web, SPA, mobile, desktop, and service applications. The lesson does not include content specific only to Java, Spring, or Spring Security.

OpenID Connect allows a client to attempt authenticating a user without displaying a login UI by sending the `prompt=none` parameter to the authorization endpoint. This approach is often called **silent authentication**. It succeeds only when the OpenID Provider (OP) can complete the request based on existing session state and consent without needing user interaction.

If the OP needs the user to log in, pick an account, approve consent, or perform an additional verification step, the OP must not spontaneously display UI when `prompt=none` is received. Instead, the OP returns an error such as `login_required`, `interaction_required`, `consent_required`, or `account_selection_required`. The client must interpret this as a signal to transition to an appropriate interactive flow, or stop if the user or policy has denied access.

After this lesson, learners will be able to:

- Explain the purpose and limits of `prompt=none`.
- Distinguish `login_required`, `interaction_required`, `consent_required`, and `account_selection_required`.
- Verify error callbacks using state and issuer before handling them.
- Transition from silent authentication to interactive login without creating redirect loops.
- Handle differences between the session at the OP and the application's local session.
- Design fallbacks suitable for browsers, SPAs, backend web apps, and native apps.

## Silent Authentication and `prompt=none`

In OIDC, the `prompt` parameter controls whether the OP may request interaction with the user. The value `none` means the OP must process the request without displaying login, consent, or account selection UI. If it cannot complete under this condition, the OP returns an error to the client.

`none` must not be combined with other interactive `prompt` values in the same request. If the client needs re-login, consent display, or account selection, the client must initiate a new interactive authorization request with the appropriate `prompt` value.

An OIDC authorization request using the Authorization Code flow might look like this:

```http
GET {authorization_endpoint}?
  response_type=code&
  client_id=web-client-123&
  redirect_uri=https%3A%2F%2Fapp.example%2Foidc%2Fcallback&
  scope=openid%20profile&
  prompt=none&
  state={random-state}&
  nonce={random-nonce}&
  code_challenge={base64url-sha256-of-verifier}&
  code_challenge_method=S256 HTTP/1.1
Host: identity.example
```

This request must still follow normal OAuth/OIDC rules: the client registers redirect URIs, generates per-transaction state/nonce, uses appropriate PKCE, sends the request to a trusted issuer, and verifies tokens if successful. `prompt=none` only changes the interaction constraint; it does not skip token verification, required consent, or OP security policies.

Silent authentication is often used to check whether a user still holds an SSO session at the OP, or to fetch fresh authentication results when the RP needs them. It is not an infinite session-extension mechanism, does not replace refresh tokens, and does not guarantee the browser will send the OP's cookies in every context.

## Why Can Silent Authentication Fail?

The OP can complete a `prompt=none` request only when no interaction is needed. Situations that prevent completion include:

- The user is not logged in at the OP, has logged out, or the SSO session has expired.
- The OP cannot determine which account to use when multiple accounts exist and disambiguation info is insufficient.
- The client requests scopes/claims needing new consent that the user has not granted.
- Authentication policy requires re-login, MFA, or a step-up verification check.
- The request includes `max_age` and the latest authentication timestamp exceeds the allowed limit.
- The browser blocks or partitions third-party cookies, preventing the OP from reading its session cookie when the request runs inside an iframe.
- The OP cannot process the request due to configuration errors or a transient outage.

When `prompt=none` is sent, the OP must not open a login or consent page to resolve these conditions. The OP must return an appropriate authorization error so the client can decide the next step.

## Common Interaction Errors

OIDC Core defines errors related to being unable to complete a non-interactive request. Specific error codes help the client pick the right action:

| Error | Common Meaning | Client Handling Direction |
|---|---|---|
| `login_required` | OP has no suitable login session, or re-authentication is needed per constraints such as `max_age`. | Transition the user to interactive login; usually omit `prompt=none` or use `prompt=login` if fresh authentication is required. |
| `interaction_required` | OP needs some form of interaction to finish the request, yet `prompt=none` forbids interaction. | Transition to an interactive flow; explain the next step if helpful. |
| `consent_required` | User consent is needed for the client or requested scopes. | Present consent via an interactive flow, optionally using `prompt=consent` when appropriate. |
| `account_selection_required` | OP needs the user to select an account but cannot pick one automatically in silent mode. | Let the user select an account, optionally using `prompt=select_account` if supported by the provider. |

These errors do not mean client credentials or the token endpoint are broken. They typically arrive in the authorization response at the redirect URI. The client must still verify state and issuer before trusting and acting on callback contents.

### Distinguishing `login_required` and `interaction_required`

Both errors may lead to the same fallback step of sending the user to the OP via an interactive request, yet their meanings differ:

- `login_required` indicates the OP cannot authenticate the user without login interaction, e.g., no OP session exists or the prior authentication is too old.
- `interaction_required` indicates the current request requires some interaction beyond silent login. That might be an additional verification step, consent, or an interaction condition imposed by policy.

When the OP can return a more specific error such as `consent_required` or `account_selection_required`, the client should use that specific error to create a clearer user experience. Do not treat every error as `login_required` and force the user to re-enter a password; often only account selection or permission approval is needed.

### Other Errors Not to Treat as a Re-login Request

Not every authorization error means the user needs to log in again:

| Error / Group | Meaning | Appropriate Action |
|---|---|---|
| `access_denied` | User or policy denied the request. | Respect the decision; inform the user the feature is unavailable or stop. Do not endlessly auto-reprompt. |
| `invalid_request` | Request has invalid parameters or is malformed. | Log configuration error and fix the request; do not retry verbatim. |
| `unauthorized_client` | Client is not permitted to use the requested flow/grant or configuration. | Check client registration and provider policy. |
| `temporarily_unavailable`, `server_error` | OP or service is experiencing a temporary error. | Show a retryable error, apply backoff and retry limits; do not default to forcing re-login. |

`error_description` can aid diagnosis, yet it is untrusted data from the authorization response. Do not insert it directly into HTML or logs containing sensitive info; escape when rendering and log only as necessary.

## Silent Authentication Processing Flow

A secure workflow typically consists of the following steps:

1. The application determines whether there is a valid reason to query the OP, such as checking SSO or re-authenticating per policy. If the local application session is still valid and identity refresh is unnecessary, silent authentication does not necessarily need to run on every page load.
2. The client creates a new transaction with dedicated state, nonce, and PKCE verifier/challenge; stores the transaction bound to the browser/session, issuer, and redirect URI before navigating.
3. The client sends an OIDC authorization request with `prompt=none`.
4. If the callback succeeds, the client verifies state/session/issuer, exchanges the authorization code, verifies the ID token, and updates the session per policy.
5. If the callback returns an interaction error, the client verifies state/session/issuer first, then classifies the error.
6. For `login_required`, `interaction_required`, `consent_required`, or `account_selection_required`, the client presents the appropriate next step and initiates a new transaction for the interactive request.
7. For denial or configuration errors, the client stops or handles per error type; never create a redirect loop.

```mermaid
flowchart TD
    A[App needs to check OP session] --> B[Create transaction: state, nonce, PKCE]
    B --> C[Store transaction before redirect]
    C --> D[Send OIDC request with prompt=none]
    D --> E[Receive callback]
    E --> F{Valid state, session, issuer?}
    F -->|No| X[Reject callback and log safely]
    F -->|Yes| G{Has authorization code?}
    G -->|Yes| H[Exchange code and verify ID token]
    H --> I[Complete session per policy]
    G -->|No, has error| J{Classify error}
    J -->|login_required / interaction_required| K[Require interactive login]
    J -->|consent_required| L[Require interactive consent]
    J -->|account_selection_required| M[Allow account selection]
    J -->|access_denied| N[Respect denial and stop]
    J -->|Config / transient error| O[Notify or bounded retry]
    K --> P[Create new transaction and interactive redirect]
    L --> P
    M --> P
```

The `prompt=none` transaction ends once the callback is handled. An interactive request requires a fresh state, nonce, and verifier; never reuse an old transaction or verifier.

## Handling Error Callbacks Safely

An error authorization response typically contains `error` and `state`, and may include `error_description` or `iss` depending on provider support. The client must perform checks before relying on the error:

1. Receive the response at the registered redirect URI using the expected response mode.
2. Look up the pending transaction by state within the right browser/session context.
3. Reject if state is missing/mismatched, or the transaction is expired or already consumed.
4. Verify the issuer in the response if present and match it against the issuer stored in the transaction. Never pull the token endpoint from untrusted callback data.
5. Only then classify `error` and decide on fallback behavior.
6. Consume the transaction once and clear temporary data such as verifier/nonce when no longer needed.

Error callbacks must also be protected by state. If a client skips state checks simply because the response has no code, an attacker could send forged error callbacks to corrupt login state, cause disruption, or trigger unwanted loops.

## Transitioning to Interactive Login

When silent authentication cannot finish, the client should guide the user through an interactive authorization flow in a top-level browser or appropriate user agent. The fallback depends on the error:

- **Login needed:** drop `prompt=none` so the OP can display the login UI per policy. Use `prompt=login` only when the application genuinely requires fresh authentication, such as sensitive operations or mandatory `max_age`.
- **Consent needed:** ask the user to review and decide on permissions. `prompt=consent` may be used if supported by the provider and new consent is truly needed.
- **Account selection needed:** let the user choose the appropriate account. `prompt=select_account` may be used if supported by the provider.
- **Step-up authentication needed:** allow the OP to execute MFA or policy checks. The client must never weaken `acr_values`, `max_age`, or assurance levels merely to make a silent flow succeed.

`prompt=login` is not always needed. If the OP only needs consent or account selection, forcing the user to re-enter credentials harms UX and may cause unintended behavior. Pick `prompt` based on the error cause and provider capabilities.

When transitioning to an interactive flow, the application should:

- Preserve the user's intended action and a validated internal return path.
- Briefly explain why login, consent, or account selection is required.
- Generate fresh state/nonce/PKCE and store a new transaction before redirecting.
- Limit automatic silent retries; never repeatedly loop `prompt=none` after the same error.
- Respect user cancellation or denial; never auto-relaunch prompts to pressure the user.

## OP Session vs. Application Session

Silent authentication usually relies on the login session maintained by the OP, commonly via a cookie on the OP's domain. The RP application has its own session. These two sessions can remain valid or expire independently.

| State | Meaning | Consequence |
|---|---|---|
| RP session valid, OP session expired | User is still using the app yet no longer has SSO at the OP | No need to log out the RP immediately unless policy requires it; when fresh auth is needed, a silent request may return `login_required`. |
| RP session expired, OP session valid | App needs to create a new session; OP can authenticate silently | `prompt=none` may succeed if no consent, account selection, or other interaction is required. |
| Both sessions valid | User is logged into both RP and OP | App typically continues the RP session; queries OP only when specifically needed. |
| Both sessions expired | No valid login session remains | Redirect user to interactive login. |

Never use silent authentication as a way to extend sessions indefinitely. The RP must still manage session lifetimes, access tokens, refresh tokens, idle timeouts, and logout. If an access token expires, the client may use a refresh token per policy or initiate an appropriate authorization flow; `prompt=none` is a new authorization request relying on the OP session, not a refresh token grant.

## Limitations of Iframes and Third-Party Cookies

Some SPAs previously used hidden iframes to send `prompt=none` to the OP, checking SSO without navigating the main page. That approach depends on the browser allowing the iframe to access the OP's cookies in a third-party context.

Modern browsers may block, partition, or restrict third-party cookies and storage. When the OP is on a different origin from the application, an iframe may fail to send the OP session cookie. Consequently, the OP does not recognize the login session even while the user is still logged in on the main tab or another app. Silent authentication can thus return `login_required` or fail to work as expected.

Do not attempt to bypass browser privacy protections using fingerprinting or cross-site tracking tricks. Instead:

- Treat silent iframes as a conditional capability, not a platform guarantee.
- Provide a top-level redirect fallback to the OP when interaction is required.
- Use a BFF/backend session where the architecture fits, reducing reliance on browser-held tokens.
- Use refresh token rotation and secure storage if supported by provider/client and permitted by policy.
- Test across real browsers and privacy modes; handle failures transparently.

If the OP and RP are same-site or use a provider-supported session mechanism, cookie behavior may differ. Do not assume all iframes fail or all browsers behave identically; check your configuration and deployment environment.

## Applying by Application Type

| Application Type | Silent Authentication and Fallback | Key Considerations |
|---|---|---|
| Backend web app | Backend can attempt a `prompt=none` authorization request via the browser; if interaction is needed, navigate top-level to OP. | Bind transaction to session cookie; verify state/issuer; manage RP session independently from OP session. |
| SPA | Can try silent request in an iframe if supported by provider/browser; on failure, use top-level redirect. | Third-party cookie blocking may break silent flows; never loop iframes indefinitely; consider a BFF. |
| Mobile/native | Can check provider session via platform-appropriate user-agent/browser session; when needed, open system browser for interaction. | Use Authorization Code + PKCE; never embed a WebView to collect passwords; handle account switching or cancellation. |
| Desktop | Can leverage OS/provider browser session if supported by the flow; fallback to system browser. | Bind callback to pending transaction, PKCE, and state; do not assume all browser profiles share cookies. |
| Service-to-service | Usually no user to silently log in; silent OIDC is not a workload credential issuance model. | Use Client Credentials or workload identity; never simulate a user or store user cookies in a service. |

## Avoiding Login Loops

A common design bug is: the app calls `prompt=none`, gets `login_required`, calls `prompt=none` again, and keeps looping. That causes redirect loops, request storms, poor UX, and harder diagnostics.

Clients should manage explicit fallback states, for example:

```text
SILENT_PENDING
  -> SILENT_SUCCESS
  -> INTERACTION_REQUIRED
  -> INTERACTIVE_PENDING
  -> INTERACTIVE_SUCCESS or USER_CANCELLED
```

Principles:

- Attempt silent authentication only with a clear goal and ability to handle the outcome.
- Each silent attempt gets a fresh transaction and bounded retries.
- After `login_required` or `interaction_required`, transition to an interactive flow rather than retrying silent immediately.
- After `consent_required` or `account_selection_required`, display the matching step.
- After `access_denied`, respect the user's decision and stop.
- For transient OP errors, apply backoff and notify; never turn infrastructure errors into continuous login prompts.
- Log the error type, issuer, and correlation ID without logging codes, states, tokens, or sensitive personal data.

## End-to-End Example

An SPA has an expired application session yet wants to check whether the user still has SSO at the OP before prompting for credentials again.

1. The SPA creates a new transaction with state `S1`, nonce `N1`, PKCE verifier `V1`, and challenge `C1`; stores it per tab/browser context.
2. The SPA sends an authorization request with `prompt=none`, `response_type=code`, scope `openid profile`, registered redirect URI, and PKCE challenge.
3. The browser blocks third-party cookies in the iframe, so the OP cannot read the SSO session. The OP returns a callback with `error=login_required` and `state=S1`.
4. The SPA locates transaction S1, verifies the right browser context and issuer, and consumes the transaction. The SPA does not repeat the silent request.
5. The application displays a message that re-login is needed and navigates the top-level browser to the OP with a fresh interactive request using state `S2`, nonce `N2`, and verifier `V2`.
6. The user logs in. The OP returns an authorization code; the SPA verifies state S2, exchanges the code with V2, verifies the ID token, and creates a new application session.

If the error were `consent_required`, the UI would explain the permissions being requested and let the user decide. If the error were `access_denied`, the application would stop the feature requiring those permissions. If the OP returned a transient error, the application would inform the user and retry within limits instead of forcing password re-entry.

## Principles to Remember

- `prompt=none` asks the OP to complete authentication without showing UI. If interaction is needed, the OP returns an authorization error.
- `login_required` typically indicates a missing suitable authenticated session; `interaction_required` indicates a broader need for interaction; `consent_required` and `account_selection_required` describe specific cases.
- Error callbacks must still be checked for state, browser/session, and issuer before processing. Never trust `error_description` as raw HTML.
- Silent authentication is not a refresh token grant and does not replace RP session management. OP sessions and application sessions have independent lifecycles.
- Blocked or partitioned third-party cookies can cause silent iframes to fail. Always have an appropriate top-level interactive login fallback.
- Never loop `prompt=none` indefinitely, never force re-login when only consent or account selection is needed, and respect `access_denied`.
