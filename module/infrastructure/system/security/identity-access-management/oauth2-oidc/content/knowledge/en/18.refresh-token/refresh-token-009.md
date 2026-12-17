# Invalid_grant and Requiring User Re-Authentication

## Lesson Objectives

After this lesson, learners can explain the `invalid_grant` error when exchanging a refresh token; distinguish it from network errors, client authentication errors, and transient errors; identify common causes such as expired tokens, revoked tokens, tokens belonging to a different client, or tokens reused after rotation; decide when to prompt the user to re-authenticate; and recover sessions safely without creating refresh loops or leaking tokens.

This lesson belongs to the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module. The module helps distinguish OAuth 2.0 for authorization from OpenID Connect (OIDC) for authentication, and covers authorization codes, PKCE, scopes, access tokens and ID tokens, token verification, session management, consent, refresh and revocation, and attack defenses across web, mobile, and service applications. The content applies at the general protocol and security architecture level, independent of Java, Spring, or any specific framework.

## What Is a Refresh Token Used For?

A refresh token is a credential issued by an authorization server to a client to request a new access token when the current access token expires or no longer has enough remaining lifetime. The client sends the refresh token to the token endpoint using grant type `refresh_token`, along with client authentication if the client is a confidential client.

Refresh tokens typically have a longer lifecycle than access tokens and allow the client to maintain access without requiring the user to sign in every time. Consequently, a refresh token is a sensitive credential: if stolen, an attacker can exchange it for new access tokens within the scope of an active grant.

Example request:

```http
POST /token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic BASE64_CLIENT_CREDENTIALS

grant_type=refresh_token&refresh_token=REFRESH_TOKEN_VALUE
```

The client must send the refresh token over HTTPS to the token endpoint of the exact issuer. Never send refresh tokens to resource APIs, the UserInfo endpoint, browsers via URLs, or logging systems.

If the refresh succeeds, the authorization server returns a new access token and may return a new refresh token. When the server enforces refresh token rotation, the old refresh token is invalidated upon a successful exchange; the client must persist the new token and stop using the old token.

## What Does `invalid_grant` Mean?

`invalid_grant` is an OAuth 2.0 error code returned by the token endpoint when the authorization grant or refresh token in the request is invalid, expired, revoked, does not match the client, or is no longer accepted under the grant's state. For a refresh request, this indicates that the authorization server does not accept the submitted refresh token.

Example response:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_grant",
  "error_description": "The refresh token is invalid or no longer active."
}
```

The `error_description` content is only an example. Authorization servers may use generic messages to avoid disclosing whether a token was revoked, expired, reused, or disabled for security reasons. Clients should not rely on descriptive text to infer the exact underlying cause.

Upon receiving `invalid_grant`, the client must treat the submitted refresh token as unusable for the current transaction. Do not repeat the request with that same token as if it were a transient error.

## Common Causes

| Cause | What May Have Happened | Remediation |
|---|---|---|
| Refresh token expired | Token exceeded its lifetime or the grant's absolute lifetime. | Prompt the user to repeat the authorization flow if the app needs to continue the session. |
| Refresh token revoked | User, administrator, or security system revoked the grant/token. | Stop refreshing; require the user to sign in and re-authorize if they still want to use the app. |
| Refresh token replaced by rotation | Server issued a new token and invalidated the old token. | Use the latest successfully saved token; if no valid newer token exists, start a new authorization flow. |
| Refresh token replayed | An old token was reused after rotation; server may treat this as a sign of credential duplication. | Stop refreshing, clear related credentials, and require re-authentication; handle security alerts per policy. |
| Token belongs to another client | Token was issued to a different client or mismatches the requesting client. | Check client registration, environment, and token store; never try another client's token. |
| Malformed or truncated/corrupted token | Storage, transmission, or serialization altered the token value. | Inspect storage pipeline without printing the token; if a valid token cannot be recovered, request new authorization. |
| Grant or session disabled | Account locked, session terminated, or policy no longer permits refreshing. | Respect the authorization server's decision and transition to re-authentication when appropriate. |

`invalid_grant` does not always mean the user entered a wrong password. Applications must not ask the user to enter their password directly into an application form to resolve this error; re-authentication must occur at the OpenID Provider/authorization server via an authorization flow.

## Distinguishing `invalid_grant` from Other Errors

Not every refresh failure requires signing in again. Errors must be classified before taking action.

| Error/Outcome | Common Meaning | Appropriate Action |
|---|---|---|
| `invalid_grant` | Refresh token or grant is no longer valid. | Stop using that token; restart an authorization flow when new identity/permissions are required. |
| `invalid_client` | Client authentication failed or client is not accepted. | Check client configuration, secret/certificate, and authentication method; do not ask users to sign in again solely for this error. |
| `invalid_request` | Request is missing parameters, malformed, or violates the protocol. | Fix the request; do not retry as-is. |
| `unauthorized_client` | Client is not permitted to use this grant or method. | Check client configuration and policy. |
| `unsupported_grant_type` | Token endpoint does not support the submitted grant type. | Check endpoint and provider configuration. |
| HTTP 429 | Rate-limited. | Respect `Retry-After`, apply bounded backoff; do not delete the user's session merely for throttling. |
| HTTP 5xx or network error | Provider or connection experiencing temporary outage. | Bounded retry with backoff; preserve current state if transaction outcome is unknown. |
| Timeout with unknown outcome | Request may have been processed while response was lost. | Handle per rotation and atomicity strategy; do not immediately resend the old token by default. |

Client errors like `invalid_client` typically require operations teams to fix configurations or credentials. `invalid_grant` relates to a specific grant/refresh token. Transient errors can be retried with controls; `invalid_grant` should not be retried with the same refresh token.

## Why Require the User to Sign In Again?

A refresh token continues a previously granted authorization. When the authorization server rejects the refresh token with `invalid_grant`, the client no longer has a basis to obtain new access tokens from that grant. If the application needs to keep accessing APIs on the user's behalf, a new authorization flow is required so the user can authenticate and grant permissions again per policy.

For user-facing OIDC applications, the standard approach is restarting Authorization Code Flow, using PKCE for public clients and optionally PKCE for confidential clients per policy. The user is redirected to the issuer to sign in or confirm an existing SSO session. The authorization server may prompt for consent again if permissions changed or were revoked.

Signing in again does not always mean re-entering a password. If the OP still has a valid SSO session and policy allows, the user may be re-authenticated without entering login credentials. If the app requires fresh authentication, it may request an appropriate `max_age` or `prompt=login` per OIDC; do not apply these parameters mechanically to every error.

Applications must separate two questions:

- **Does the user need to re-authenticate?** Depends on session policy, assurance level, authentication timestamp, and why the grant became invalid.
- **Does consent need to be requested again?** Depends on whether permissions were revoked/changed and authorization server policy. Not every re-login must re-prompt consent for all previous scopes.

## Safe `invalid_grant` Handling Workflow

When a refresh request returns `invalid_grant`, the client should handle it in order:

1. Halt any pending refreshes for the same session or refresh token.
2. Mark the submitted refresh token invalid; do not re-queue or retry it.
3. Delete or quarantine the old credential from secure storage per policy.
4. Check whether another concurrent refresh request succeeded and persisted a new token. If so, use the latest atomically persisted token.
5. If no valid new refresh token exists, transition the application session to require re-authentication.
6. Inform the user that their session expired and direct them to continue signing in via the trusted issuer.
7. Start a new authorization flow with appropriate `state`, `nonce`, and PKCE; validate the callback and verify the ID token before establishing a new session.
8. Restore only validated non-sensitive application data; never restore old access tokens or permissions from client state.
9. Log a security event with enough detail to investigate, without logging refresh tokens, access tokens, or authentication credentials.

If the app cannot immediately redirect the user, it can maintain a local state such as `reauthentication_required` and block operations needing an access token. Do not render UI as if the session remains authenticated when credentials can no longer be renewed.

## Refresh Token Rotation and Reuse Detection

With refresh token rotation, each successful refresh causes the server to issue a new refresh token and invalidate the token just used. The client must replace the old token with the new one.

Example:

```text
Initially:         RT-1 valid
Refresh RT-1:      server issues AT-2 and RT-2
After success:     RT-1 invalidated, RT-2 valid
Refresh RT-2:      server issues AT-3 and RT-3
After success:     RT-2 invalidated, RT-3 valid
```

If an attacker or an older process resends `RT-1` after it was replaced, the authorization server can detect reuse. Depending on policy, the server may reject the request and revoke the entire related token family/grant. This limits damage when a refresh token is copied.

When the client receives a successful refresh response containing a new refresh token, it must persist the new token atomically before allowing other processes to refresh again. Never retain the old token as a fallback once the new token is confirmed.

## Race Conditions When Multiple Requests Refresh Simultaneously

A common bug happens when multiple concurrent requests detect that an access token is about to expire and all submit the current refresh token. With rotation, the first request succeeds and invalidates the old token; the second request sending the old token receives `invalid_grant` or triggers reuse detection.

Designs should include **single-flight refresh**:

- Each session or token family has only one active refresh operation at a time.
- Other requests await that operation's outcome instead of sending separate refresh requests.
- On success, update the new access token and refresh token in one consistent storage operation.
- On `invalid_grant` failure, transition the entire session to require re-authentication; prevent other requests from continuing with the old token.
- Across multiple instances/servers, use distributed locks, compare-and-swap, or appropriate transactions; an in-process mutex is insufficient when the same session spans multiple machines.

Illustrative pseudocode:

```text
function refreshSession(sessionKey):
    return singleFlight(sessionKey, function():
        current = tokenStore.read(sessionKey)
        result = tokenEndpoint.refresh(current.refreshToken)

        if result.success:
            tokenStore.atomicReplace(
                sessionKey,
                expectedVersion = current.version,
                accessToken = result.access_token,
                refreshToken = result.refresh_token if present else current.refreshToken
            )
            return result.access_token

        if result.error == "invalid_grant":
            tokenStore.markReauthenticationRequired(sessionKey)
            tokenStore.removeInvalidRefreshCredential(sessionKey)
            throw ReauthenticationRequired

        handleOtherTokenEndpointError(result)
    )
```

This pseudocode illustrates principles, not a specific library or API. Token persistence must follow the provider contract. If provider rotation mandates returning a new refresh token, the client must treat a missing new token in the response as a contract violation rather than assuming the old token remains valid.

## Timeouts After Sending a Refresh Request

Timeouts are a difficult case: the client receives no response and cannot tell whether the authorization server processed the refresh token. If the server rotated the token while the response was lost, the old refresh token may already be invalidated. Resending the old token immediately could be treated as reuse.

The client should:

1. Check whether another refresh operation may already have received and saved the new token.
2. Prevent parallel requests from sending the old token.
3. Follow any provider-documented retry/grace period mechanism if available.
4. If no recovery mechanism is supported and the new token cannot be determined, transition to a new authorization flow when the session needs to continue.
5. Never fabricate tokens, guess new tokens, or repeatedly send the old refresh token.

Some providers offer a grace window for old refresh tokens or a dedicated idempotency mechanism. Rely on these mechanisms only when confirmed in official provider documentation and after evaluating replay risks.

## Is the Current Access Token Still Usable?

`invalid_grant` on a refresh token does not automatically mean previously issued access tokens immediately lose validity. Access tokens may continue to be accepted by resource servers until they expire or are revoked by whatever mechanism the resource server enforces.

Applications must distinguish:

- The refresh token can no longer be used to obtain new access tokens.
- The old access token may remain independently valid for a period.
- The local application session may need to be terminated per security policy.
- The OP SSO session may still be active or may have been terminated; `invalid_grant` alone cannot determine SSO status.

For sensitive data, an application may block new operations immediately upon detecting refresh token rejection, even if the old access token has not expired. Resource servers must still validate access tokens per policy. If immediate revocation is needed, the authorization server and resource server require revocation/introspection or denylist mechanisms; do not assume self-contained JWTs are instantly invalidated.

## OIDC: Refresh Is Not Fresh Authentication

A refresh token helps a client obtain new tokens under an existing grant. It does not prove the user just entered a password, completed MFA, or performed fresh authentication.

In OIDC, when business logic requires recent authentication or higher assurance levels, the client must check policies regarding `auth_time`, `acr`, and related authentication conditions. It can request `max_age` or `prompt=login` in an authorization request so the OP performs authentication as required. Clients must verify claims in the new ID token and never treat refreshing an access token as proof that the user re-authenticated.

For example, a banking app might allow refreshing an access token to keep viewing balances, yet require recent authentication or MFA when the user adds a new payee. These are two distinct decisions: renewing technical API access versus verifying assurance for a sensitive action.

## How Does the User Sign In Again?

For web applications, when no valid refresh token remains, the backend transitions the session to require re-authentication and redirects the browser to the configured issuer's authorization endpoint. The new flow needs anti-CSRF `state`, OIDC `nonce`, and PKCE per client type/policy.

For mobile apps or public clients, launch Authorization Code Flow with PKCE via an appropriate user-agent. Never embed a client secret and never collect user passwords inside the app.

For CLIs or devices where opening a browser is inconvenient, initiate a new Device Authorization Grant if supported by the authorization server. Never reuse `device_code` or `user_code` from an expired/completed transaction.

After callback, the client must verify state, issuer, and transaction parameters; exchange the authorization code at the token endpoint; verify the ID token including signature, issuer, audience, expiration, nonce, and required claims; and only then establish a new application session. Only grant API access within the scope of the newly issued tokens.

## Does Consent Need to Be Requested Again?

`invalid_grant` does not inherently mean consent was withdrawn. The token may have expired via lifecycle policy, been replaced by rotation, or become invalid for other reasons. The authorization server decides which permissions remain granted in the new authorization.

When restarting the flow:

- Request the minimum scopes needed by current functionality.
- Do not request all old scopes by default.
- If consent was withdrawn, the provider may prompt the user to review and approve again.
- Only use `prompt=consent` when genuinely required and aligned with provider behavior; never use it to handle every `invalid_grant`.
- If the user declines, respect the decision and do not repeatedly re-prompt.

If the authorization server grants fewer scopes than before, the application must update effective permissions and hide/disable features no longer granted. Do not keep old permissions cached merely because the UI previously displayed them.

## Example Handling in a Web Application

An HR portal has access tokens expiring after 10 minutes and rotated refresh tokens. The backend stores tokens per user session in an encrypted store.

1. A request needing an API discovers the access token is expired.
2. The backend starts a single refresh operation for that session.
3. The token endpoint returns `invalid_grant`.
4. The backend marks the refresh token invalid, clears the old credential, and puts the session in `reauthentication_required` state.
5. Concurrent requests await completion of the operation; none keep sending the old refresh token.
6. The app displays a session-expired message and directs the user to the issuer.
7. The user completes Authorization Code Flow with PKCE; the backend verifies the callback and ID token.
8. The backend creates a new session and persists new tokens per policy.

If the user closes the browser or cancels sign-in, the app terminates the local session and requires login upon return. Do not keep calling APIs with old tokens merely to avoid interrupting the UI.

## Example Handling on Mobile

A mobile app stores its refresh token in the OS-protected credential store. When refresh returns `invalid_grant`, the app:

1. Deletes the invalid refresh token from secure storage.
2. Stops background tasks depending on that token.
3. Marks the account as needing re-login and displays a clear status.
4. When the user chooses to continue, opens the system user-agent to run Authorization Code Flow with PKCE.
5. Verifies OIDC results, then saves the new credentials in secure storage.

Never store refresh tokens in logs, clipboards, unprotected backups, or plaintext app databases. Never ask users to send refresh tokens to support.

## M2M and Client Credentials vs. User Refresh Tokens

In the Client Credentials Grant, a workload typically obtains a new access token by re-authenticating the client at the token endpoint. Per OAuth 2.0, authorization servers should not issue refresh tokens for the Client Credentials Grant. Therefore, if an M2M service encounters `invalid_grant` in a provider-extended refresh flow, inspect the specific contract; never mechanically apply end-user login flows.

For M2M, the error may require the workload to fetch a new token via client authentication or fix credentials/configuration. Never redirect an end user to log in when the transaction has no user. If client credentials were revoked, administrators or workload provisioning pipelines must issue new credentials per policy.

## Common Design Mistakes

| Mistake | Risk | Remediation |
|---|---|---|
| Infinite retries upon `invalid_grant` | Generates load, triggers alerts, and may trigger reuse detection. | Stop refreshing with that token and transition to re-authentication when needed. |
| Treating `invalid_client` as a user error | Users are prompted to re-login even though the bug is in client credentials/config. | Classify errors and route to operations to resolve. |
| Multiple requests refreshing the same token together | Rotation can cause later requests to be rejected or treated as replay. | Use single-flight and atomic token updates. |
| Overwriting newer token with a delayed old response | Latest token is lost or session breaks. | Use versioning/CAS or transactions to accept only valid updates. |
| Retrying old refresh token after timeout | Server may have rotated; retry is flagged as reuse. | Check persisted new token, follow supported grace/idempotency, or require new authorization. |
| Assuming old access token immediately loses validity | Incorrect state handling or risk assessment. | Separate refresh token, access token, and local session; check per resource server policy. |
| Treating successful refresh as fresh authentication | Bypasses MFA or recent-auth requirements for sensitive actions. | Check `auth_time`, `acr`, and use `max_age`/`prompt=login` when appropriate. |
| Collecting passwords directly to recover sessions | Increases credential exposure and breaks OIDC boundaries. | Send users to the issuer via standard authorization flows. |
| Always re-requesting full consent | Annoys users and requests excessive data/permissions. | Request minimal scopes; let the provider decide required consent. |
| Retaining token after rejection | Application may keep using a credential known to be invalid. | Quarantine/delete old credential and block operations needing a new token. |

## `invalid_grant` Handling Checklist

- Does the client stop retrying with the just-rejected refresh token?
- Does it distinguish `invalid_grant` from `invalid_client`, `429`, `5xx`, and timeouts?
- Is one active refresh operation enforced per session/token family?
- Under rotation, is the new token persisted atomically before other requests use it?
- Are indeterminate timeouts handled without blindly replaying the old token?
- Are old credentials deleted/quarantined from secure storage?
- Does the session transition to `reauthentication_required` when no valid refresh token remains?
- Does the re-login flow use a trusted issuer, `state`, `nonce`, and appropriate PKCE?
- Is the new ID token fully verified before creating a session?
- Is refresh token rejection distinguished from old access token status and local session state?
- Do recent-auth/MFA requirements check `auth_time`, `acr`, or `max_age` when needed?
- Are new scopes/consents requested under least-privilege principles?
- Do logs avoid recording access tokens, refresh tokens, client secrets, and auth credentials?
- For M2M, does recovery rely on client credentials/workload identity rather than user login?

## Self-Check

1. What does `invalid_grant` at the token endpoint indicate when a client uses a refresh token?
2. Why should a client not infinitely retry the same refresh token after `invalid_grant`?
3. How does `invalid_grant` differ from `invalid_client` and transient network errors?
4. How can refresh token rotation lead to `invalid_grant` if multiple refresh requests run concurrently?
5. Why must a timeout after a refresh request be handled cautiously when the server uses rotation?
6. Does `invalid_grant` prove the currently active access token immediately lost validity?
7. Does refreshing an access token prove the user recently authenticated or completed MFA?
8. When does an app need to re-request consent, and why should it request minimal scopes?
9. What must an OIDC re-login flow verify before creating a new session?
10. How does M2M handle obtaining new tokens differently from user sessions?

When a refresh token is rejected with `invalid_grant`, stop using that credential, distinguish protocol errors from transient errors, handle rotation and concurrent requests consistently, and initiate a new authorization flow if the application needs to continue the user session. Only establish a new session after verifying the callback and ID token; never treat a refresh as fresh authentication and never assume all old access tokens were automatically revoked.
