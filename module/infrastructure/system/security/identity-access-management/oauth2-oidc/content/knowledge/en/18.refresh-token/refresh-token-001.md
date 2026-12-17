# Issuance Conditions and Purpose of Refresh Tokens

## Context and Objectives

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, in the **Refresh token** chapter. The module helps learners distinguish OAuth 2.0 for authorization from OpenID Connect for authentication, and understand authorization codes, PKCE, scopes, access tokens and ID tokens, token verification, session management, consent, refresh, revocation, and defense against attacks across web, mobile, and service applications.

This is protocol-level security knowledge applicable across multiple platforms. The content does not depend on Java, Spring, or Spring Security.

Access tokens typically have a short lifetime and are sent to a resource server to access APIs. When an access token expires, an application may need to obtain a new token without requiring the user to repeat the entire sign-in flow. OAuth 2.0 provides the **refresh token** for this purpose: a credential issued by the Authorization Server to a client to request a new access token under an already granted authorization grant.

A refresh token is optional. The Authorization Server decides whether to issue one based on grant type, client, scope, consent, risk policy, and credential protection capabilities. A client requesting access or sending the `offline_access` scope does not automatically guarantee receiving a refresh token.

After this lesson, learners can:

- Explain the purpose of a refresh token and distinguish it from an access token and an ID Token.
- Identify the conditions and policies that influence whether an Authorization Server issues a refresh token.
- Explain `offline_access` in OpenID Connect and the related consent requirements.
- Distinguish refresh tokens for delegated access on behalf of a user from tokens issued to workloads.
- Understand that a refresh token is bound to a client and an authorization grant, and does not expand already granted permissions.
- Identify cases where a refresh token should not or does not need to be issued.

## What Is a Refresh Token Used For?

A refresh token allows a client to request a new access token when the current access token expires or is no longer suitable for continuing resource access. The client sends the refresh token to the Authorization Server's Token Endpoint; it does not send the refresh token to an API/resource server.

```mermaid
sequenceDiagram
    participant App as Client / RP
    participant AS as Authorization Server
    participant API as Resource Server
    App->>AS: Initial authorization grant
    AS-->>App: Access token + (possibly) refresh token
    App->>API: Request with access token
    API-->>App: API response or token expired
    App->>AS: grant_type=refresh_token + refresh token
    Note over App,AS: Confidential client authenticates if required
    AS->>AS: Validate refresh token, client, grant, and policy
    AS-->>App: New access token + (possibly) new refresh token
    App->>API: Subsequent request with new access token
```

Refresh tokens typically have a longer lifecycle than access tokens, but are not unlimited by default. An Authorization Server can enforce an absolute expiration, inactivity expiration, usage count limits, rotation, sender binding, or grant-based revocation.

### Distinguishing Token Types

| Token | Purpose | Typical Destination |
|---|---|---|
| Access token | Presents access rights to an API/resource | Resource server in `Authorization: Bearer ...` or corresponding sender-constrained mechanism |
| Refresh token | Requests the Authorization Server to issue a new access token under an existing grant | Authorization Server Token Endpoint only |
| ID Token | Carries End-User authentication results to the RP in OIDC | Used by RP/client to verify sign-in; not sent to APIs in place of an access token |

A refresh token is not a long-lived access token. It is a credential with the authority to request new access tokens; if stolen, an attacker can continue obtaining tokens until the grant or refresh token expires/is revoked or protective measures block it.

## General Conditions for an Authorization Server to Issue a Refresh Token

OAuth 2.0 does not require an Authorization Server to issue a refresh token for every client or every grant. An Authorization Server **may** issue a refresh token when issuing an access token and must apply policies appropriate to the client/grant.

Commonly evaluated conditions include:

1. **Grant type supports refresh**: the authorization flow and Authorization Server policy allow refresh token usage. Not every grant is suitable.
2. **Client is eligible to receive the token**: a refresh token is issued to a specific client and must be bound to that client. The Authorization Server needs to identify the client via client authentication or recognize a public client according to registration.
3. **Valid authorization grant exists**: the user or authorized principal has granted initial permission; the grant has not been revoked or invalidated.
4. **Allowed scopes/resources**: requested permissions are within the approved scope; the new token must not expand permissions beyond the original grant.
5. **Consent and data processing conditions**: if access is requested when the user is not present, the OP needs to ensure appropriate consent or processing basis under applicable policies and regulations.
6. **Risk policy**: the client can store the credential securely, has rotation or sender-constraining mechanisms when needed, and meets the OP's operational requirements.

These are policy condition categories, not a mandatory list of protocol fields identical across all Authorization Servers. Exact rules depend on the OAuth/OIDC profile and provider configuration.

### A Refresh Token Is Not Guaranteed Just Because the Client Requests One

A client may need long-term access, yet the Authorization Server can still refuse to issue a refresh token or only issue a token with tighter lifetime/limits. For example:

- The client is not approved for offline access.
- User consent does not meet the OP's requirements.
- The client is a public client without appropriate refresh token protection mechanisms.
- The grant type or OP policy does not allow refresh tokens.
- The resource only requires short-term, one-time access.
- The account, client, or grant is restricted due to risk.

Applications must handle the case where a token response omits `refresh_token`. Never assume this field always exists and never fabricate a substitute credential.

## Authorization Code Flow and Refresh Tokens

Authorization Code Flow is the common flow for issuing access tokens to user-facing applications. After the OP authenticates the End-User and processes consent, the client receives an authorization code and exchanges it at the Token Endpoint. The Authorization Server may return an access token, an ID Token in OIDC, and a refresh token if policy permits.

Example token response:

```json
{
  "access_token": "eyJhbGciOi...",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "openid profile email",
  "id_token": "eyJhbGciOi...",
  "refresh_token": "rt_opaque_value..."
}
```

This is an illustrative response. A refresh token may be an opaque string or another format managed by the Authorization Server. Clients must not decode or rely on the internal structure of a refresh token unless explicitly specified by an implementation profile.

For public clients such as SPAs or mobile apps, Authorization Code Flow should use PKCE. PKCE protects the authorization code; it does not by itself protect the refresh token after the token has been issued. Refresh tokens require their own protection mechanisms such as rotation or sender-constraining per modern security practices.

## `offline_access` in OpenID Connect

In OIDC, the `offline_access` scope indicates a request to access resources when the End-User is not present at the client. It is commonly used when an application needs to continue performing tasks after the user closes the application or leaves an interactive session, such as synchronizing authorized data.

Example authorization request:

```text
response_type=code
scope=openid profile offline_access
client_id=calendar-client
```

`offline_access` is a scope defined by OIDC, not a generic OAuth scope that every provider is required to understand. An OP may apply its own policy regarding support for this scope and issuing refresh tokens.

### Consent Requirements for Offline Access

When an RP requests `offline_access`, the OP must ensure that consent for offline access has been granted or that another permitted processing basis applies under its policy. Per OIDC Core, when using the `prompt` parameter, the request must include `consent` unless other processing conditions apply. This helps the user understand that the application wants to continue accessing resources when they are not present.

Consent should clearly state:

- Which application will retain access.
- Which data or resources can be accessed.
- The intended purpose and expected operations.
- That access may continue when the user does not have the application open.
- How to view, restrict, or revoke granted permissions.

Consent does not mean the user agrees indefinitely. The OP/RP may limit duration, require re-consent, or revoke the grant per policy. `offline_access` also does not force the OP to issue a refresh token in every case.

### Why Is Authorization Code Flow Needed?

OIDC Core requires an authorization request containing `offline_access` to use `response_type=code` to support issuing refresh tokens via a back-channel model. Offline access should not be requested through flows that return tokens directly via the front-channel, such as Implicit Flow.

For new applications, use Authorization Code Flow with PKCE; confidential clients also perform client authentication at the Token Endpoint per registration. PKCE and client authentication address different risks.

## Distinguishing User Refresh Tokens from Machine-to-Machine Tokens

Refresh tokens are typically useful in delegated access flows where an application is permitted by a user to continue accessing resources during their absence. For machine-to-machine communication, the client can usually re-authenticate using workload identity or client credentials to request a new access token.

| Scenario | Typically Appropriate Way to Obtain a New Token |
|---|---|
| Application acting on behalf of a user, needing background sync while user is absent | Refresh token under an offline grant/consent, with appropriate rotation or sender-constraining |
| Service-to-service using Client Credentials Grant | Re-authenticate the client/workload and request a new access token; OAuth 2.0 states a refresh token should not be issued in Client Credentials Grant |
| Task requiring only a single API call | A short-lived access token may suffice; no need to store a refresh token |
| User has revoked permissions or grant has expired | Do not continue refreshing; request re-authorization per policy |

Do not store an employee's refresh token to use as a credential for a background service. If a service needs to access resources under its own identity, use workload identity/client credentials. If a service acts on behalf of a user, a clear delegated authorization context must be maintained.

## Permission Boundaries When Refreshing

A refresh token is bound to the client and the original authorization grant. When a client sends a refresh request, the Authorization Server may issue a new access token, but must not grant permissions exceeding the scope of the already issued grant.

Example refresh request:

```http
POST /token HTTP/1.1
Host: identity.example
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=rt_opaque_value
```

The client may send an optional `scope` parameter to request a narrower scope if supported by the Authorization Server. If `scope` is sent, it must not exceed the scope granted in the original grant. If `scope` is omitted, the Authorization Server applies OAuth rules and its policy to maintain the granted scope.

A refresh token is not a mechanism to request new permissions. To obtain new scopes, the client must execute an appropriate authorization flow so the user/resource owner or system policy grants additional permissions.

## Client Binding and Authentication at the Token Endpoint

A refresh token must be bound to the client to which it was issued. A confidential client must typically authenticate at the Token Endpoint when using a refresh token via its registered method. The Authorization Server verifies whether the refresh token belongs to that client and whether the grant is still valid.

Public clients cannot hold a static client secret. Therefore, refresh tokens for public clients need risk-mitigation measures such as:

- **Refresh token rotation**: on each successful refresh, the Authorization Server issues a new refresh token and invalidates the old token.
- **Sender-constrained refresh token**: binds the token to a key or proof-of-possession mechanism held by the client, such as DPoP or mTLS when supported by the profile.

RFC 9700 requires Authorization Servers to detect replay of public client refresh tokens via rotation or sender-constraining. Checking `client_id` alone is insufficient to prove a valid public client.

## Lifecycle and Expiration Policies

An Authorization Server may enforce multiple limits:

- **Absolute expiration**: the point in time when the refresh token expires regardless of whether it is used.
- **Idle/inactivity expiration**: expires after a period of non-use.
- **Rotation**: the old token is invalidated after a new token is issued.
- **Grant expiration/revocation**: the entire granted authorization expires or is revoked, rendering the refresh token unusable.
- **Risk-based revocation**: revoked when credential compromise, anomalous behavior, or account lock is detected.

Refresh tokens may live longer than access tokens to reduce how often users must sign in, but clear bounds are needed. Long-lived tokens increase impact if stolen; user experience, risk, and business requirements must be balanced.

## Handling Cases Where No Refresh Token Is Issued

If the Authorization Server returns only an access token:

1. The client uses the access token until it expires or is no longer valid.
2. When a new token is needed, the client determines whether the grant can be re-executed without user interaction.
3. If a valid OP session exists and policy permits, the client can initiate a new authorization request; the outcome still depends on consent, freshness, and policy.
4. If user presence or new consent is required, the client transitions to interactive sign-in/authorization.
5. Do not use locally stored user passwords, do not fabricate a refresh token, and do not attempt to extend an expired access token.

For service-to-service communication, the client typically re-authenticates the workload using credentials/federation to obtain a new access token. This maintains the workload's own permissions, not offline user-delegated access.

## Common Mistakes and Defenses

| Mistake | Consequence | Defense |
|---|---|---|
| Assuming every token response contains a refresh token | Application fails when OP does not issue the token | Handle the field as optional; define a re-interaction flow when absent. |
| Treating a refresh token like an access token | Sends a long-lived credential to APIs and exposes refresh authority | Only send refresh tokens to the Token Endpoint over TLS. |
| Treating `offline_access` as a token issuance guarantee | Application assumes offline access despite OP refusal | Understand it is a scope request; OP still enforces consent and policy. |
| Failing to explain offline access in consent | Users are unaware the app continues access while they are absent | Clearly state resources, purpose, duration, and revocation method. |
| Issuing refresh tokens to public clients without protection | Stolen tokens can be replayed | Use rotation or sender-constraining; protect storage. |
| Using refresh tokens for Client Credentials Grant | Creates unnecessary long-lived credentials for workloads | Re-authenticate the workload to get access tokens; do not issue refresh tokens in this grant. |
| Allowing refresh to expand scope | Client can obtain permissions beyond original grant | Restrict new scope to granted scope; additional scopes require new authorization. |
| Failing to replace old token after rotation | Old token may be reused or client locks out its own session | Store new token atomically and stop using old token immediately after successful response. |
| Storing refresh tokens where browser scripts can read them | XSS can steal the long-lived credential | Prefer BFF/server-side storage; on mobile use OS secure storage. |

## Comprehensive Example

A calendar application allows users to synchronize events hourly, even when the user has closed the application. The application requires calendar read permission within the scope consented by the user.

1. The RP initiates OIDC Authorization Code Flow with PKCE, using scope `openid calendar.read offline_access`.
2. The OP authenticates the user and displays consent, clearly stating the application may continue reading the calendar when the user does not have the app open.
3. If consent and policy are satisfied, the OP may issue an authorization code; the client exchanges the code at the Token Endpoint and receives an access token and a refresh token.
4. The application stores the refresh token in storage appropriate for the client type; it does not log the token or send it to the Calendar API.
5. When the access token expires, the application sends the refresh token to the Token Endpoint. For public clients, the OP applies rotation or sender-constraining per policy.
6. If the OP returns a new refresh token, the client stores the new token and stops using the old one. If reuse of an old token is detected, the OP may revoke the entire token family/grant per policy.
7. When the user revokes consent, the OP/RP invalidates the grant/refresh token as supported; the application stops syncing and deletes locally stored credentials.

If the OP does not issue a refresh token, the application cannot assume background syncing remains available. It must inform the user that they may need to re-authorize or sign in again when the current session ends.

## Key Principles to Remember

- A refresh token is a credential used to request new access tokens at the Authorization Server; do not use it to call resource servers.
- The Authorization Server may issue a refresh token based on grant, client, consent, and policy; a token is not guaranteed merely because the client requests it.
- `offline_access` in OIDC requests access when the End-User is not present; the OP must ensure consent or a valid processing basis and can still decline to issue the token.
- OIDC requires authorization requests with `offline_access` to use `response_type=code`; Authorization Code Flow with PKCE is the right choice for new applications.
- A refresh token is bound to a client and grant; refreshing must not expand scopes beyond what was already granted.
- Confidential clients authenticate at the Token Endpoint per registration; public clients require rotation or sender-constraining to mitigate replay.
- Client Credentials Grant typically obtains new tokens by re-authenticating the workload; refresh tokens should not be issued for this grant.
- If no refresh token is available, handle re-interaction/re-authorization per policy; never store user passwords or fabricate substitute credentials.
