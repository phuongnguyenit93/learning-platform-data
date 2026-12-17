# User Consent Withdrawal and Its Impact on Applications

When a user approves an application to access data via OAuth 2.0 or OpenID Connect (OIDC), the authorization server (AS) may store a **grant** bound to the user, client, resources, and granted scopes. The user can withdraw this permission in their account's connected apps or access permissions management page at the identity provider. When a grant is revoked, the application may lose the ability to refresh tokens or call APIs, though the effect does not always appear instantaneously across every active access token and session.

In the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, user consent revocation must be distinguished from logout, token revocation, and data deletion. Understanding these boundaries accurately helps web, mobile, and service applications react safely when users withdraw permissions, clearly communicate affected features, and avoid continuing to access data beyond permitted bounds. The content applies generally, independent of Java, Spring, or any specific framework.

## 1. Where Are Consent and Grants Stored?

In an OAuth/OIDC flow, the client sends a request with the scopes needed for a feature. The AS checks client registration, organizational policies, user permissions, and consent decisions. If approved, the AS may persist a grant so future uses do not have to re-prompt for the exact same permissions.

A grant can typically be bound to:

- **Subject:** the user who approved.
- **Client:** the application granted permissions.
- **Resource or audience:** the APIs/resources the application is permitted to access.
- **Scope:** the set of approved permissions, such as `calendar.read` or `files.read`.
- **Timestamps and status:** grant creation time, last used time, active or revoked status.

This is a conceptual model; specific grant storage and management depend on the provider. OAuth 2.0 does not mandate a universal UI for managing all consents. Many providers offer a "Connected apps," "Third-party access," or similar settings page for users to review and revoke permissions.

For example, a calendar app is granted:

```text
client: calendar-assistant
subject: user-184
resource: https://api.example.com/calendar
scopes: calendar.read calendar.events.write
```

The user may decide to revoke the application's entire grant or, if supported by the provider, withdraw only a subset of scopes. Once a grant is no longer active, the application must not assume previously granted permissions can still be used for future access.

## 2. How Do Users Revoke Consent?

A common workflow takes place in the OP's account management pages:

1. The user opens their account's security or privacy page.
2. The user views the list of authorized third-party applications.
3. The user selects an application and inspects the publisher, resources, or granted permissions if displayed by the provider.
4. The user chooses to revoke permissions or disconnect the application.
5. The OP updates the grant status per its policies and may invalidate refresh tokens or related permissions.

Screen names, confirmation steps, and revocation granularity vary among OPs. Some systems revoke the client's entire grant for the user; others permit revocation by resource or scope. Applications should not assume users can revoke individual scopes unless the provider supports it.

### There is no single universal user consent management API across all OPs

OAuth 2.0 defines the token revocation endpoint in RFC 7009 for a client to request revocation of tokens the client holds. This endpoint does not equate to a universal API for users to manage all their grants. User consent withdrawal is typically performed through the OP's own UI or mechanisms.

If a product needs to display granted permission status, use an administrative or consent API published by the provider with proper authorization. Do not guess grant management endpoints or call the token revocation endpoint in place of the OP's consent management features.

## 3. Distinguishing Consent Revocation, Token Revocation, and Logout

These actions are related but operate at different layers:

| Action | What is affected? | What is not automatically guaranteed? |
| --- | --- | --- |
| **Revoking consent/grant** | Permissions the client is allowed to request or continue using under the stored grant at the AS. | Does not necessarily terminate the application's local session, delete already-fetched data, or immediately invalidate every access token. |
| **Revoking a token** | A specific token, usually a refresh token or access token sent to the revocation endpoint. | Does not necessarily delete the user's entire grant or terminate the SSO session at the OP. |
| **Application logout** | The local login session managed by the application, such as cookies or server-side sessions. | Does not necessarily revoke the grant, refresh token, access token, or OP SSO session. |
| **OP/SSO logout** | The user's login session at the OpenID Provider according to supported logout mechanisms. | Does not automatically destroy every application session or revoke every issued token. |

For example: a user revokes a calendar app's permissions in the OP's account page. The app's web session might still hold a login cookie; however, the next API call may fail if the access token became invalid or the API checks permission status. If the app merely clears its own cookie, the grant at the OP may remain intact and the user could re-grant permissions seamlessly on the next login.

## 4. Impact on Refresh Tokens and Access Tokens

When a grant is revoked, the AS may reject requests using refresh tokens to issue new access tokens. The client may receive `invalid_grant` or a provider-specific equivalent error. If refresh token rotation is enabled, revocation may invalidate the current token and affect the associated token family.

Access tokens issued prior to revocation can behave differently depending on architecture:

- **Opaque tokens with introspection:** the resource server queries the AS for token status. If status updates promptly, a revoked token can be rejected on the next introspection call.
- **Locally verified JWTs:** resource servers usually verify signature and claims without calling the AS on every request. The JWT may still be accepted until `exp` unless supplementary status checks exist.
- **Dedicated revocation mechanisms or events:** some systems use denylists, session/version checks, back-channel events, or internal mechanisms to block tokens earlier. Capabilities and latency depend on implementation.

Therefore, do not promise users that revoking consent always cuts off access immediately and instantaneously. Systems must design access token lifetimes, introspection, or revocation mechanisms matching data sensitivity.

### Event sequence example

```mermaid
sequenceDiagram
    actor U as User
    participant OP as Authorization server / OP
    participant App as Application
    participant API as Resource server
    U->>OP: Revoke application grant
    OP->>OP: Update grant and token policy
    App->>OP: Use refresh token to request new access token
    OP-->>App: Reject refresh (e.g., invalid_grant)
    App->>API: Request with old access token (if still held)
    API->>OP: Introspection / status check (if present)
    OP-->>API: Token inactive
    API-->>App: Deny access
```

The diagram illustrates a system with introspection. If the API only verifies JWTs locally, the old token may remain accepted until expiration. Thus, the application and API must coordinate token policies instead of relying solely on the grant revocation UI.

## 5. How Should Applications React When Permissions Are Withdrawn?

Applications should treat inability to refresh or API token rejection as a signal that access permissions are no longer valid. Handling should be explicit and avoid infinite request loops.

A practical workflow:

1. **Identify authentication/authorization errors:** distinguish expired tokens, revoked tokens, missing scopes, network errors, and transient API errors.
2. **Stop infinite retries:** if refresh returns `invalid_grant` or the OP confirms the grant is no longer active, mark related credentials as unusable.
3. **Delete invalid credentials:** remove corresponding refresh tokens and access tokens from secure storage; do not keep reusing old tokens.
4. **Update the application session:** depending on policy, end sessions dependent on the lost permissions or keep the session in a limited mode if the user can still use other features.
5. **Notify specifically:** explain that access permissions were revoked and which features no longer work; avoid vague messages like "system error."
6. **Allow re-authorization when needed:** initiate a new authorization request only when the user actively uses a feature needing that scope; display a clear permission prompt.
7. **Log events safely:** record timestamp, client, resource, error code, and handling action; do not log tokens or secrets.

Do not automatically redirect users through a consent flow repeatedly just because an API returned an error. If the user actively withdrew permissions, the application must respect that decision and wait for their explicit action to re-grant.

## 6. Impact on the UserInfo Endpoint and Profile Data

In OIDC, the client calls the UserInfo Endpoint with an access token to retrieve claims about the user. Granted scopes govern which information the OP can return, such as `profile` or `email`.

When a user revokes a grant or related permissions:

- The access token used for UserInfo may be rejected if invalidated or lacking sufficient permissions.
- The UserInfo Endpoint may return errors such as `401 Unauthorized` when the token is invalid; exact responses follow the specification and provider.
- The client may become unable to fetch new claims or refresh the profile from the OP.
- Profile data previously stored by the application does not vanish automatically just because the grant was revoked.

Applications should store only claims needed for features, record source and sync timestamp, and define a policy for handling loss of update permission. Do not keep calling UserInfo with a token known to be invalid or try fetching claims via another scope to circumvent the user's decision.

### Previously downloaded data

Consent revocation normally governs future access. It does not automatically delete copies of data previously retrieved by the application, such as name, profile picture, email, or synced calendars. Retaining, deleting, or exporting collected data copies is governed by privacy policies, terms of service, and applicable law.

Applications need to:

- Identify which data is stored after fetching from UserInfo/APIs and the storage purpose.
- Stop syncing or fetching new data when corresponding permissions are revoked.
- Delete or anonymize data upon valid request or when retention policies require.
- Retain minimal data when required by legal obligations or audit requirements, while clearly informing users of retention bases if needed.
- Never claim "data deleted from the OP" if the app only deleted its own copy, or vice versa.

## 7. Partial Scope Revocation and Graceful Feature Degradation

Some OPs allow users or administrators to revoke a subset of permissions. For example, an app was granted `calendar.read` and `calendar.events.write`; the user withdraws only write permission while keeping read permission.

Applications should not treat a grant as a single binary on/off switch for all features. Map scopes to features:

| Scope | Dependent feature | When the scope is revoked |
| --- | --- | --- |
| `calendar.read` | View calendar | Stop fetching or displaying new calendars from the OP; unrelated features can continue. |
| `calendar.events.write` | Create/update events | Disable write operations; can still allow viewing calendars if `calendar.read` remains active. |
| `profile` | Fetch profile claims | Stop syncing claims requiring the scope; use local data per current policy. |
| `email` | Fetch email claims | Stop requesting or updating email from the OP if permission is gone. |

Scopes in an access token may be represented as a `scope` string, claim-based permissions, or a provider-specific model. The resource server must still check actual permissions. Hiding a button in the UI does not replace permission checks at the API.

If the OP supports only revoking the entire grant, the application must handle that full scope and report affected features. Do not assume a smaller scope can be re-requested individually if the provider does not support that model.

## 8. User Consent vs. Pre-Granted Administrative Permissions

In enterprise environments, permissions may be granted by an administrator on behalf of a tenant rather than approved by each individual user. In such cases, end users might not have authority to revoke grants at the organizational level themselves.

Distinguish:

- **User consent:** the user grants permissions to a client within the limits they are allowed to authorize.
- **Admin consent:** an administrator approves permissions under tenant policy; may apply across multiple users or workloads.
- **Application permission:** a service operates using an application identity, not necessarily tied to a logged-in user.

If permissions were granted at the tenant level, users may need to contact an administrator to request revocation. A user logging out of the app does not revoke application permissions. Administrators must use the OP's application/consent management tools to revoke organizational permissions, then coordinate with resource servers and token systems.

Applications should notify the right party capable of handling the request. Do not display a "Revoke permissions" button to a user if the actual operation requires tenant admin privileges they do not possess.

## 9. Designing the Experience When Users Withdraw Permissions

Clear notifications help users understand impact and stay in control. Example:

```text
You have revoked calendar access for Calendar Assistant.

Calendar Assistant can no longer sync calendars or create new events.
Previously synced calendar data may remain stored in your application
account under the service's data policy.

You can reconnect whenever you want to use calendar features again.
```

The notice should clearly state:

- Which application or provider is affected.
- Which permissions/features are no longer available.
- Whether the app session ends or only one integration is disconnected.
- Under which policy synced data is retained or deleted.
- How to re-grant permissions if the user actively wants to resume.

The application should not apply pressure or imply that users must re-grant permissions to keep using unrelated features. Design graceful degradation: parts that do not need the revoked scopes continue working normally if policy allows.

## 10. Real-World Example: User Disconnects a File Storage App

A user grants a document management app two scopes: `files.read` and `files.write`. Later, they open their account management page at the OP and revoke the application's permissions.

1. The OP updates the grant per provider policy.
2. The application's next refresh attempt is rejected because the grant or refresh token is no longer valid.
3. The application marks the storage connection as disconnected, deletes unusable tokens, and stops background sync jobs.
4. If the API checks token status via introspection, the old access token can be rejected immediately after status updates. If the API only verifies JWTs locally, the old token may stay valid until `exp`.
5. The app UI informs the user that they disconnected and file read/write features from the provider no longer function.
6. Copies of files or metadata stored in the app are handled under separate retention/deletion policies; revoking the grant does not delete them automatically.
7. If the user wishes to reconnect, the app starts a new authorization request and requests only the necessary scopes.

This example shows that revoking permissions changes the authorization relationship among user, client, and resources. The application must handle tokens, sessions, background jobs, and stored data.

## 11. Checklist for Applications

- [ ] Distinguish consent/grant revocation from token revocation, local logout, and OP logout.
- [ ] Know whether the provider manages consent via account pages or a dedicated governance API.
- [ ] Handle revoked refresh token errors such as `invalid_grant` without infinite retries.
- [ ] Delete invalid tokens from secure storage and halt related background tasks.
- [ ] Understand that old access tokens may remain valid until `exp` if APIs lack introspection or additional revocation mechanisms.
- [ ] Enforce permissions at the resource server; do not merely hide features in the UI.
- [ ] Handle UserInfo/API token rejections and stop syncing claims when permissions are gone.
- [ ] Distinguish user consent from admin consent and application permissions.
- [ ] Clearly communicate affected features, application session status, and synced data status.
- [ ] Have a process for deleting stored data per privacy policy; do not assume grant revocation automatically deletes data.
- [ ] Re-request consent only when the user actively uses a feature needing permissions.
- [ ] Log audit events without logging access tokens, refresh tokens, or ID Tokens.

When a user withdraws consent, the application must respect that decision on subsequent accesses. Grants, tokens, application sessions, and stored data have distinct lifecycles; handling each layer properly helps the application stop access appropriately, explain the impact clearly, and let the user proactively re-grant permissions when needed.
