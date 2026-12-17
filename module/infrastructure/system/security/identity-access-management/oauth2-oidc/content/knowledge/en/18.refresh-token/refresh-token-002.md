# Refresh Token Grant and Retained Permission Scope

The Refresh Token Grant allows an OAuth client to request a new access token when the current access token expires or is about to expire without requiring the user to repeat the entire sign-in flow. A refresh token is issued by the authorization server in a prior grant and represents authority to continue requesting tokens within the approved scope. It is not proof that the user is currently active, is not an access token for calling APIs, and does not grant new permissions by itself.

A critical point to understand is the permission scope retained during a refresh. According to OAuth 2.0, if the client omits the `scope` parameter in a refresh request, the authorization server processes the request using the original scope granted by the resource owner. If the client sends `scope`, the requested scope must not exceed the previously granted scope; the client may request a narrower scope. To obtain new permissions, the client must execute a new authorization request in accordance with the provider's consent and authorization policies.

## 1. A Refresh Token Belongs to an Already Issued Grant

In the Authorization Code Flow, after the user authenticates and approves, the authorization server may issue an access token and a refresh token. The access token is sent to the resource server to access APIs; the refresh token is sent to the token endpoint to obtain a new access token.

Each component has a distinct role:

| Component | Purpose | Where Used |
|---|---|---|
| Access token | Presents access rights to resources within the granted audience and scope. | Resource server/API. |
| Refresh token | Requests a new access token within the scope of an active grant. | Authorization server/token endpoint. |
| `scope` | Describes the permission scope requested by the client or granted to the token. | Authorization request, token request/response, and API policies. |
| Consent/grant | Records permissions approved by the user or organization per policy. | Authorization server and permission management workflows. |

A refresh token is typically bound to the client and grant that issued it. The authorization server may bind the token to a client, user, device, resource, or internal policy. The client must send the refresh token to the exact token endpoint of the issuer that issued it; never send a refresh token to an API/resource server.

Possessing a refresh token does not mean the client can arbitrarily request any scope. The authorization server must still verify token validity, client, grant, consent status, and active policies before issuing a new token.

## 2. Sending a Refresh Token Grant Request

The client sends an HTTP POST to the token endpoint with `grant_type=refresh_token` and the issued refresh token:

```http
POST /token HTTP/1.1
Host: id.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic BASE64_ENCODED_CLIENT_CREDENTIALS

grant_type=refresh_token&
refresh_token=REFRESH_TOKEN_VALUE
```

A confidential client must authenticate using its registered method, such as `client_secret_basic`, `private_key_jwt`, or mTLS. A public client does not send a client secret embedded in the application; the authorization server identifies the client using public client mechanisms and applies appropriate refresh token protections.

The client may additionally send `scope` if it wants to request a new access token with a narrower scope:

```http
POST /token HTTP/1.1
Host: id.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&
refresh_token=REFRESH_TOKEN_VALUE&
scope=orders.read
```

This example is only valid if `orders.read` was within the permission scope granted in the original grant. Sending `scope` is not a way to request new permissions. If the authorization server does not accept the requested scope, it may return an `invalid_scope` error.

All token requests must travel over TLS. A refresh token is a high-value credential; do not place it in URLs, log it, include it in command history, or send it in telemetry data.

## 3. Rules for Retaining and Narrowing Scope

RFC 6749 specifies how `scope` is interpreted in a Refresh Token Grant:

- If the client **omits `scope`**, the authorization server treats the request as using the original scope granted by the resource owner.
- If the client **includes `scope`**, the requested scope must not include permissions outside the previously granted scope.
- The client may request a narrower set of scopes so that the new access token has fewer permissions.
- The authorization server must not treat a refresh request as an opportunity to automatically escalate permissions beyond the original grant.

Example of an originally granted grant:

```text
openid profile email orders.read orders.write
```

Scenarios:

| Refresh Request | Result Regarding Permission Scope |
|---|---|
| Omit `scope` | Requests continuation with the grant's original scope. |
| `scope=orders.read` | Narrower request; may be issued if the grant and policy still allow it. |
| `scope=openid orders.read` | Requests a subset of the original scope. |
| `scope=orders.read payments.write` | Invalid if `payments.write` was not granted in the grant; the authorization server must reject out-of-scope permissions. |

Having a scope within the original grant does not force the authorization server to always re-issue that entire scope. The provider may still apply updated policies, consent status, tenant limits, account status, or resource policies. The refresh rule sets an upper bound: the client cannot use a refresh token to exceed the granted scope; the provider may still deny or issue less when policy dictates.

### Distinguishing Original, Requested, and Effective Scope

| Concept | Meaning |
|---|---|
| Original granted scope | Permission scope granted by the resource owner for the initial grant. |
| Requested refresh scope | Scope sent by the client in the refresh request; may be omitted or request a narrower set. |
| Issued token scope | Actual scope attached to the new access token, per the authorization server's response and policy. |

Per RFC 6749, if the scope issued in the token response differs from the requested scope, the authorization server must return the `scope` field to inform the client of the actual scope. If the issued scope is identical to the requested scope, this field may be omitted. When the client omits `scope`, the response must be interpreted according to refresh rules and the known grant; do not infer that an absent `scope` field means no permissions.

The client should store and use the token's effective scope per the API/provider contract. Do not use the scope list in application configuration as proof that the current access token holds those permissions.

## 4. Example Successful Response and Effective Scope

A successful refresh response might look like this:

```json
{
  "access_token": "NEW_ACCESS_TOKEN",
  "token_type": "Bearer",
  "expires_in": 3600,
  "scope": "orders.read"
}
```

In this example, the client requested `orders.read` and the authorization server issued an access token with that scope. The response may contain a new `refresh_token` if the server performs rotation or re-issuance policy requires it.

Example when the server re-issues a refresh token:

```json
{
  "access_token": "NEW_ACCESS_TOKEN",
  "token_type": "Bearer",
  "expires_in": 3600,
  "refresh_token": "ROTATED_REFRESH_TOKEN",
  "scope": "openid profile orders.read"
}
```

When a new refresh token is returned under rotation, the client must replace the old token per the provider's rules. Do not continue using the old refresh token after the server has rotated and invalidated it. The client must handle storing the new token atomically to avoid losing the token if the process stops mid-operation.

If the server returns fewer scopes than expected, the client needs to determine which features remain operational. Do not continue calling APIs requiring lost scopes under the assumption that the new token inherits all old permissions. The resource server remains responsible for enforcing authorization based on the actual token.

## 5. Obtaining New Permissions Requires a New Authorization

Suppose an application was originally granted only:

```text
openid profile orders.read
```

Later, the product adds an order editing feature requiring `orders.write`. The client must not send a refresh request with:

```text
scope=openid profile orders.read orders.write
```

to expand its permissions on its own. `orders.write` was not part of the original grant, so a refresh request cannot be used to request that permission.

Instead, the client initiates a new authorization request via Authorization Code Flow, requests the additional scope, and lets the authorization server apply consent/policies. The user or administrator can approve, deny, or grant only a subset. Only after the grant is updated can the authorization server issue tokens with the new permissions.

Conceptual flow:

```mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    participant U as User
    participant API as Resource Server
    C->>AS: Refresh request (refresh_token, optional narrower scope)
    AS->>AS: Validate token, client, grant and scope boundary
    alt Scope is within grant and permitted by policy
        AS-->>C: New access token with effective scope
        C->>API: API request with new access token
        API->>API: Enforce audience, scope and resource policy
    else Scope exceeds grant
        AS-->>C: invalid_scope
    end
    Note over C,U: To add new permissions, the client initiates a new authorization request
    C->>AS: New authorization request with additional scope
    AS->>U: Authenticate/consent as required
    U->>AS: Approve or deny
    AS-->>C: New authorization result / updated grant
```

The new authorization request can use `state`, PKCE, and OIDC `nonce` when authentication is required. Avoid automatically repeating new requests to pressure users if they previously denied the scope.

## 6. Retained Scope Does Not Guarantee Claim Data Is Always Present

In OIDC, a scope can represent a group of claims such as `profile`, `email`, `address`, or `phone`. However, a retained scope does not guarantee every claim in that group will be present in the ID token or UserInfo response.

For example, the initial grant has:

```text
openid profile email
```

After a refresh, the token or UserInfo might not contain `email` if the profile has no email, the provider is not permitted to release it, or current policy restricts the data. `email_verified` may also be `false`. Clients must check actual claims and must not fabricate placeholder data or infer that the `email` scope means the email is verified.

For API scopes, access permissions are enforced at the resource server based on audience, scope, and business policies. For OIDC scopes, claims are issued per the specification and OP policy. Do not confuse API permissions with user profile data.

A refresh token is also not proof of fresh user authentication. If you need to know the user authenticated recently or require a higher authentication assurance level, the client must use appropriate OIDC mechanisms such as `max_age`, checking `auth_time`, or requiring re-authentication; a successful refresh does not replace that step.

## 7. Refresh Token Security and Rotation

A refresh token can outlive an access token and allows requesting new tokens, so it must be strictly protected.

- **Secure storage:** backends store it in a controlled secret store; mobile apps use OS secure storage; SPAs should consider a BFF so tokens do not reside in the JavaScript runtime.
- **Scope minimization:** only request and store necessary scopes; use narrower scopes in refresh requests when a feature does not require all previously granted permissions.
- **Rotation:** the authorization server may issue a new refresh token on each use and invalidate the old token.
- **Reuse detection:** if an old replaced token reappears, the server can detect replay and revoke the token family or related grant per policy.
- **Sender constraint:** for public clients, RFC 9700 recommends binding refresh tokens to the sender via mechanisms such as DPoP or mTLS, or using rotation with appropriate replay detection.
- **Expiration and revocation:** refresh tokens need time limits, inactivity policies, and revocation support when users sign out, withdraw consent, or lose a device.
- **No logging:** never write refresh tokens to logs, traces, crash reports, analytics, URLs, or shell history.

When multiple concurrent requests refresh a rotated token simultaneously, one request can invalidate the old token while another request is still using it. The client should coordinate refreshes per grant/session, avoid parallel refreshes, and store the new token atomically. If reuse is detected or token state becomes unclear, handle it according to security policy, potentially requiring the user to re-authenticate.

## 8. Error Handling and Grant State Changes

A refresh request can fail for several reasons:

| Error/Scenario | Common Meaning | Client Handling |
|---|---|---|
| `invalid_grant` | Refresh token is expired, revoked, invalid, no longer tied to the grant, or reused per policy. | Stop refreshing, delete the invalid token, and require re-authorization/sign-in as appropriate. |
| `invalid_scope` | Requested scope is invalid or exceeds granted scope. | Do not retry with the same scope; use an allowed scope or perform a new authorization request for additional permissions. |
| `invalid_client` | Client authentication failed or client is not recognized. | Check client-side credentials/configuration; do not loop infinitely. |
| `temporarily_unavailable` or network error | Authorization server is temporarily unavailable or connectivity failed. | Retry with backoff, limit attempts, and do not expose the refresh token. |
| User revokes consent/grant | Authorization server no longer allows issuing tokens under the old grant. | Stop refreshing and prompt the user to re-authorize if the feature requires it. |

Clients should not turn every refresh error into an immediate repeated sign-in prompt. Transient errors require bounded retries; credential/grant errors must terminate the old flow. Never continue using an expired access token simply because a refresh failed.

When the effective scope is narrowed, the client must update permission state and UI. For example, if `orders.write` is no longer in the token, hide or disable write actions and explain the required permission if the user wants to re-enable it. The resource server must still reject requests lacking sufficient permissions, even if the UI has not updated.

## 9. Applying to Backends, SPAs, Mobile, and Services

### Websites with Backend/BFF

The backend holds the refresh token and calls the token endpoint. It stores the original grant scope along with the effective scope of the new access token. When refreshing, the backend must not add scopes on its own; if a feature needs new permissions, it initiates an interactive authorization flow. Tokens remain server-side and refresh tokens are not sent down to the browser.

### SPA

An SPA is a public client and has no secure client secret. If directly managing refresh tokens, follow modern security guidance for public clients: rotation with reuse detection or sender-constrained tokens, restricted storage, and XSS protection. A BFF is an option to keep refresh tokens server-side. Scopes requested during refresh must fall within the original grant.

### Mobile/Desktop

Native apps store refresh tokens in OS-provided secure storage whenever possible. Refresh tokens must not be written to unprotected backups/logs. If the user unlinks a device, signs out, or loses the device, the app must delete local tokens and perform revocation when possible. Background refreshes must not be treated as user re-authentication.

### Services and Workloads

Machine-to-machine services should consider client credentials or workload identity instead of a refresh token bound to a single user if there is no requirement to act on behalf of a user. If a task needs to continue a user's grant, limit scopes, lifetime, workload identity, and auditing. Do not use a user's refresh token as a shared credential across multiple services.

## 10. Implementation Checklist

Before deploying the Refresh Token Grant, confirm:

1. Refresh tokens are only sent over TLS to the token endpoint of the authorization server that issued them.
2. The client understands a refresh token is tied to a grant and client; do not treat it as an access token or proof of user presence.
3. If `scope` is omitted, the client understands the request uses the originally granted scope.
4. If `scope` is sent, the client only requests a permission set equal to or narrower than the grant; never use refresh to escalate permissions.
5. The client reads and uses the effective scope of the new access token; handle an omitted `scope` field per RFC 6749.
6. To obtain new scopes, the client initiates a new authorization request and lets the OP process consent/policies.
7. OIDC claims are checked from actual ID tokens/UserInfo; do not assume a scope guarantees all claims are present or verified.
8. Refresh tokens are stored securely and do not appear in URLs, logs, telemetry, or command history.
9. Rotation/reuse detection or sender-constraining is in place appropriate to client type and current security guidance.
10. Concurrent refreshes are coordinated so race conditions do not lose new tokens.
11. `invalid_grant`, `invalid_scope`, `invalid_client`, and transient errors are handled distinctly; retries are bounded.
12. Processes exist for expiration, logout, consent/grant revocation, device loss, and re-authentication.

The Refresh Token Grant maintains access within the limits of an approved grant. Omitting `scope` means continuing with the original scope; sending `scope` only allows requesting permissions not exceeding that grant. To expand permissions, the client must perform a new authorization request. Combining scope rules with refresh token protection, rotation, replay detection, and proper error handling enables clients to maintain API access without silently expanding user permissions.
