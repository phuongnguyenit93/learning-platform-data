# RP-Initiated Logout and the End-Session Endpoint

## Lesson Objectives

After this lesson, learners can describe the RP-Initiated Logout flow in OpenID Connect (OIDC); locate `end_session_endpoint` from trusted OpenID Provider metadata; construct a logout request with `id_token_hint`, `post_logout_redirect_uri`, and `state`; verify the post-logout response; and distinguish between local session logout, SSO session logout at the provider, and token revocation.

This lesson belongs to the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module. The module helps distinguish OAuth 2.0 for authorization from OIDC for authentication, and covers authorization code, PKCE, scope, access token and ID token, token verification, session management, consent, refresh and revocation, and attack defenses for web, mobile, and service applications. The content applies at the general protocol and security architecture level; Java-, Spring-, or Spring Security-specific content is omitted.

## What Is RP-Initiated Logout?

In OIDC, a Relying Party (RP) is an application that relies on an OpenID Provider (OP) to authenticate users. After login, the RP typically maintains its own local session. The OP may also maintain an SSO session in the browser so users can sign in once and access multiple applications.

**RP-Initiated Logout** is the mechanism for an RP to request that the OP terminate the user's login session at the OP. The RP redirects the user agent to the OP's logout endpoint, typically published in metadata under the name `end_session_endpoint`. The OP processes the request, may end the SSO session, and then redirects the user agent back to a registered address if the RP provides a valid `post_logout_redirect_uri`.

RP-Initiated Logout does not automatically imply all of the following actions:

- Terminating the RP's local session.
- Logging the user out of every application signed in via the OP.
- Revoking issued access tokens or refresh tokens.
- Deleting user data or accounts at the OP.

These are distinct lifecycles and must be coordinated according to system policy. The RP must terminate its own local session; the OP manages the OP SSO session; token revocation requires an appropriate revocation mechanism.

## Participants and High-Level Flow

- **RP:** The application that logged the user in via OIDC and wants to initiate logout.
- **OP:** The identity provider that issued the ID token and maintains the SSO session if any.
- **User Agent:** The browser or user agent used by the user to navigate between the RP and the OP.
- **End-session endpoint:** The OP endpoint receiving the logout request.
- **Post-logout redirect URI:** The registered callback for the OP to redirect the user back to the RP after handling logout.

Typical flow:

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant RP as Relying Party
    participant OP as OpenID Provider
    participant S as RP Session Store
    U->>RP: Select Logout
    RP->>S: Invalidate local session
    RP-->>B: Redirect to end_session_endpoint
    B->>OP: Logout request with id_token_hint, state, and redirect URI
    OP->>OP: Identify session and process logout
    OP-->>B: Redirect to post_logout_redirect_uri with state
    B->>RP: Call logout callback
    RP->>RP: Verify state and complete transaction
    RP-->>B: Display logged-out status
```

The critical order is that the RP must invalidate its local session. If the OP is unreachable or the user agent closes the page mid-flow, the user must still be logged out of the current RP.

## Finding `end_session_endpoint` from Discovery Metadata

The RP should not guess the logout URL by appending paths like `/logout` or `/end-session`. OIDC Discovery can publish the endpoint in the OP's metadata via the `end_session_endpoint` field.

Illustrative metadata example:

```json
{
  "issuer": "https://identity.example.com",
  "authorization_endpoint": "https://identity.example.com/authorize",
  "token_endpoint": "https://identity.example.com/token",
  "jwks_uri": "https://identity.example.com/jwks",
  "end_session_endpoint": "https://identity.example.com/logout"
}
```

Before using the endpoint, the RP needs to:

1. Start from an explicitly configured or registered issuer.
2. Fetch metadata from the corresponding Discovery endpoint over HTTPS.
3. Verify that the `issuer` field in the metadata matches the exact issuer the RP trusts.
4. Read `end_session_endpoint` from the verified metadata.
5. Verify that the endpoint uses HTTPS and belongs to the configuration of the right OP.
6. Store the configuration per issuer/client; never accept an arbitrary endpoint from query parameters or user-controlled data.

`end_session_endpoint` is optional metadata. If the OP does not publish this endpoint, the RP cannot assume the OP supports standard RP-Initiated Logout. In that case, the RP still invalidates the local session and may display instructions or use a custom logout mechanism published by the OP.

## Parameters in the Logout Request

The RP redirects the user agent to `end_session_endpoint` with supported parameters. The primary parameters include:

| Parameter | Purpose | Notes |
|---|---|---|
| `id_token_hint` | ID token previously issued by the OP, used as a hint for the OP to identify the RP and associated user session. | Recommended when the RP has a valid ID token from the current session. Do not substitute an access token. |
| `post_logout_redirect_uri` | Address the RP wants the user agent to return to after the OP processes logout. | Must be pre-registered with the OP and match exactly per registration rules. |
| `state` | Value used by the RP to correlate the logout request with the post-logout callback. | Should be random, unpredictable, single-use, and bound to a specific logout transaction. |
| `client_id` | RP identifier at the OP. | Can be used when `id_token_hint` is not sent; if sent alongside an ID token hint, it must be consistent with the associated client/audience. |
| `logout_hint` | Hint for the OP to identify the session or user to log out. | It is a hint, not independent authentication proof. |
| `ui_locales` | UI language hint for the OP's logout page. | Use appropriate locale codes; the OP may ignore it if unsupported. |

Not every request requires all parameters. The RP should send `id_token_hint` and a registered `post_logout_redirect_uri`, along with `state` to protect the callback. If no ID token hint is available, the RP should send `client_id` so the OP knows which client is requesting logout.

## What Is `id_token_hint` Used For?

`id_token_hint` is an ID token previously issued by the OP to the RP. The RP sends it so the OP has additional information to identify the login session associated with the client and subject. The OP can use claims such as `issuer`, `subject`, `audience`, and session identifier if present to determine the logout context.

Principles:

- Use an ID token belonging to the current RP session that was verified upon receipt.
- Do not use an access token, refresh token, authorization code, or local session ID in place of `id_token_hint`.
- Do not craft or modify claims in the ID token yourself.
- Do not use an ID token from another issuer/client.
- Do not treat sending an ID token hint as proof that the user has just re-authenticated.

OIDC RP-Initiated Logout recommends that the OP accept a previously issued ID token hint even if the token has expired, provided the OP can verify its validity and determine the appropriate context. This is useful because a user may log out after the ID token expires. However, exact behavior still follows the specification and OP policy; the RP must not use an expired ID token to create a new login session or authenticate an API request.

The ID token hint may contain identifying information and is sensitive data. When sending it via the user agent, the RP needs to restrict URL/request logging, use POST if the OP supports that method, and avoid putting the token into widely accessible telemetry or navigation history.

## `post_logout_redirect_uri` Must Be Pre-Registered

The RP may only request the OP to redirect the user agent to an address registered for the client. The OP must check this URI against the `post_logout_redirect_uris` list or corresponding registration mechanism. Never use an arbitrary redirect URI provided by the user.

Example of a registered URI:

```text
https://portal.example.com/oidc/logout/callback
```

Example of an unsafe request:

```text
post_logout_redirect_uri=https://attacker.example/collect
```

If the OP accepts arbitrary redirects, an attacker can exploit the logout endpoint to send users to phishing or data-harvesting pages. The RP must register fixed callback URIs, use HTTPS in production environments, and never construct the redirect URI from untrusted input.

If the URI is unregistered or does not match, the OP may reject the redirect or display an OP-managed completion page. The RP must not attempt to bypass validation by altering host, scheme, port, path, or appending arbitrary URIs.

## `state` and Post-Logout Callback Verification

The RP should generate a random `state` for each logout transaction, store the association with the pending transaction, and send it in the logout request. If the OP redirects the user back to the RP, the `state` value is returned for the RP to match.

Verification workflow:

1. Generate `state` using a cryptographically secure random source.
2. Store `state` along with the transaction reference, creation timestamp, and expected redirect URI.
3. Send `state` to the end-session endpoint.
4. When the callback arrives, verify that `state` exists, matches the transaction, has not expired, and has not been used.
5. Mark `state` as used and delete the temporary transaction.
6. Only display the logout completion page after a valid callback.

Do not accept a callback solely because the URL path matches. Do not use a static `state` or reuse it across multiple logouts. If `state` does not match, the RP must treat it as an untrusted callback; do not use data from the callback to redirect or alter other session states.

`state` helps correlate the response with the initiated request and reduces the risk of forged callbacks. It does not replace CSRF protection for the RP's local logout endpoint.

## GET or POST When Sending the Logout Request?

The RP can use whichever parameter-passing method the OP supports. With GET, parameters are placed in the query string of `end_session_endpoint`. With POST, parameters are sent in the form body if supported by the OP.

Illustrative GET example:

```http
GET /logout?id_token_hint=ID_TOKEN_VALUE&post_logout_redirect_uri=https%3A%2F%2Fportal.example.com%2Foidc%2Flogout%2Fcallback&state=RANDOM_STATE HTTP/1.1
Host: identity.example.com
```

Illustrative POST example:

```http
POST /logout HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

id_token_hint=ID_TOKEN_VALUE&post_logout_redirect_uri=https%3A%2F%2Fportal.example.com%2Foidc%2Flogout%2Fcallback&state=RANDOM_STATE
```

GET is simple for browser navigation but can expose parameters in URL logs, browser history, or monitoring systems. POST can reduce some data exposure risks via URLs, though it does not automatically protect against body logging or scripts on the page. Choose a method supported by the OP and configure log redaction for both query strings and bodies.

## Secure Logout Sequence at the RP

When a user actively selects logout, the RP should follow these steps:

1. Identify the current local session and verify the logout request was validly initiated with appropriate CSRF defenses.
2. Retrieve the issuer and ID token hint bound to the current session from server-side storage.
3. Generate a new `state` and store the logout transaction independently from the session about to be destroyed.
4. Invalidate the local session in the session store and delete the session cookie with the exact cookie scope used when created.
5. Build the redirect URL/form targeting `end_session_endpoint` from verified metadata.
6. Send `id_token_hint`, the registered `post_logout_redirect_uri`, `state`, and any necessary parameters.
7. When the OP redirects back, verify `state` and complete the transaction.
8. Display the logout result. If the OP is unreachable, the RP still retains the successful local logout state and informs the user that the provider's SSO session may not have ended.

Do not wait for OP confirmation before destroying the local session. If the browser closes or the network drops mid-flow, the current RP must still have no active login session.

## Local Logout, OP Logout, and Token Revocation Differ

| Operation | Scope | What Happens |
|---|---|---|
| Local RP logout | One application/RP | RP invalidates the local session ID and cookie. |
| RP-Initiated Logout | Related session at the OP | RP requests the OP to end the SSO session in the RP's context. |
| Logout notification between OP and other RPs | RPs supporting the corresponding mechanism | OP may notify other RPs to end sessions, e.g., via Front-Channel Logout or Back-Channel Logout. |
| Token revocation | Access token/refresh token or grant as supported | Authorization server processes credential/token revocation; resource servers must have a way to recognize revocation state. |

RP-Initiated Logout does not guarantee all other RPs immediately log out. To coordinate logout across multiple RPs, both the OP and RPs must support the corresponding logout mechanisms, and each RP must process notifications properly.

Logout also does not implicitly revoke refresh tokens or access tokens. If policy requires terminating API permissions, the RP must call the published/registered revocation endpoint per the appropriate OAuth mechanism. Self-contained JWT access tokens may continue to be accepted by resource servers until expiration if the APIs do not check revocation state or have another blocking mechanism.

## Handling Unsupported OP Features or Logout Failure

The RP must prepare for these scenarios:

- `end_session_endpoint` is absent from metadata.
- OP rejects `id_token_hint` or `client_id` mismatches.
- `post_logout_redirect_uri` is unregistered or invalid.
- User agent does not complete navigation.
- Network fails or the OP is temporarily unavailable.
- User closes the browser before the callback returns.

In all cases, the RP must not restore the destroyed local session simply because OP logout failed. It can display a message stating that the current application has been logged out, though the SSO session at the provider may remain active. If the user logs in again and the OP still holds an SSO session, the OP may authenticate without asking for a password again; this is the OP's own behavior and authentication policy.

If the logout request is rejected due to invalid parameters, the RP should log the error code and a safe correlation ID without logging the ID token hint or sensitive `state`. Never redirect to another endpoint specified by an untrusted response.

## Protecting the RP Logout Endpoint Against CSRF and Open Redirect

Logout is an action that mutates session state. If the local logout endpoint only uses GET without controls, external pages can cause the user's browser to send unintended logout requests. This is commonly logout CSRF: causing annoyance or session disruption, sometimes combined with other attacks.

Appropriate countermeasures:

- Initiate logout from an explicit user action.
- Use POST and a CSRF token or equivalent protection for state-changing endpoints.
- Configure appropriate `SameSite` cookie attributes; do not treat this as the sole defense layer.
- Disallow arbitrary callback URIs or redirects to URLs taken from untrusted request parameters.
- Only redirect to registered callback URIs and validate `state` before completing.
- Do not place tokens or session IDs in URLs.

The OP must also enforce registered redirect URI validation rules. The RP should not rely on the OP's redirect checks as an excuse to skip protections in its own application.

## Example: Employee Portal Logging Out of the OP

An employee portal uses OIDC for login. When the user selects "Logout", the backend retrieves the stored ID token for the current session, generates a random `state`, and saves the transaction. The backend destroys the local session in the session store, deletes the `__Host-...` cookie, and redirects the browser to the `end_session_endpoint` obtained from the OP's metadata.

The logout request contains `id_token_hint`, the registered `post_logout_redirect_uri`, and `state`. The OP identifies the related session, processes the logout, and redirects the browser back to the employee portal's callback. The backend verifies `state` against the saved transaction, marks the transaction completed, and renders the logged-out page.

If the user reopens the employee portal, the RP no longer has a local session. The RP can start a new authorization flow. If the OP still maintains an SSO session because logout did not complete or policy did not end that session, the OP may log the user back in without prompting for a password. This does not mean the prior local logout failed.

## Common Design Mistakes

| Mistake | Risk | Remediation |
|---|---|---|
| Only deleting the cookie without destroying the server-side session | A copied cookie can still access the session. | Invalidate the session store before deleting the cookie. |
| Waiting for OP logout to succeed before destroying local session | Network errors can leave the user logged into the RP. | Destroy the local session before redirecting to the OP. |
| Guessing the logout URL | Might call the wrong endpoint or an untrusted endpoint. | Use `end_session_endpoint` from verified issuer metadata. |
| Using an access token instead of `id_token_hint` | Wrong credential type and fails to supply ID token context per OIDC. | Use the ID token bound to the current session. |
| Redirecting to a user-supplied URL | Can create open redirect/phishing vulnerabilities. | Only use a registered `post_logout_redirect_uri`. |
| Skipping callback `state` verification | Can accept forged callbacks or mix up transactions. | Generate random, single-use `state` and verify the callback. |
| Logging `id_token_hint` | Exposes tokens and identifying data. | Redact query/body and limit sensitive data logging. |
| Assuming OP logout logs out all RPs | Sessions in other apps may remain active. | Use Front-Channel/Back-Channel Logout if needed and supported. |
| Assuming logout automatically revokes all tokens | APIs may still accept unexpired access tokens. | Perform separate token revocation when needed and design state checks. |
| Using GET logout without CSRF protection | External pages can force users to log out. | Protect local logout endpoints with POST/CSRF or equivalent mechanisms. |

## RP-Initiated Logout Implementation Checklist

- Does the RP securely store the issuer and ID token hint bound to the current session?
- Is `end_session_endpoint` retrieved from trusted issuer metadata?
- Is the metadata checked for `issuer` and an HTTPS endpoint?
- Does the RP invalidate the local session before redirecting to the OP?
- Does the logout request use an `id_token_hint` belonging to the right session and client?
- Is `post_logout_redirect_uri` pre-registered and matched exactly?
- Is `state` random, transaction-bound, expiring, and single-use?
- Does the callback verify `state` before displaying the completion status?
- Are the logout request and callback protected against CSRF and open redirect?
- Are query strings, bodies, logs, and telemetry redacted of sensitive tokens?
- Does the application distinguish local logout, OP SSO logout, and token revocation?
- When the OP is unavailable, is the local session still destroyed?
- If logging out multiple RPs is required, does the system have an appropriate Front-Channel/Back-Channel Logout mechanism?
- Are access/refresh tokens revoked separately if policy requires?

## Self-Check

1. Which part of the OIDC logout lifecycle does RP-Initiated Logout address?
2. Where does the RP find `end_session_endpoint`, and what information must it verify?
3. What does `id_token_hint` help the OP with? Why shouldn't an access token be used instead?
4. Why must `post_logout_redirect_uri` be pre-registered with the OP?
5. How is `state` used in a logout request, and what must the RP verify when the callback returns?
6. Why should the RP destroy its local session before redirecting to the OP?
7. How do local logout, OP SSO logout, and token revocation differ?
8. If OP logout fails or the user agent is closed, what state should the RP maintain?
9. What measures help protect logout endpoints against CSRF and open redirect?
10. Why does RP-Initiated Logout not guarantee that every application logged in via the OP immediately logs out?

RP-Initiated Logout is how an RP requests the OP to end the related SSO session via a discovered and verified `end_session_endpoint`. The RP must still destroy its own local session, protect the callback with `state`, use only registered redirect URIs, and handle token revocation as a separate task when needed. Clearly separating these lifecycles helps applications log out reliably even when the OP or network encounters failures.
