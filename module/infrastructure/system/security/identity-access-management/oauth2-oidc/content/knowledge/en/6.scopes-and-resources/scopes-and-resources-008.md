# Incremental Authorization Based on Support Capabilities

Incremental authorization is an approach where an application requests additional permissions when a new feature genuinely needs them. Instead of asking for every scope the very first time a user logs in, the application starts with a minimal permission set and then initiates another authorization request when the user accesses a feature requiring extra permissions. The Authorization Server can use the existing login session, display consent for the new permissions, and issue tokens according to its policies.

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module. The module helps learners distinguish OAuth 2.0 for authorization from OpenID Connect for authentication; explore authorization code, PKCE, scopes, access tokens, and ID tokens; handle token verification, session management, consent, refresh, and revocation; and defend against attacks in web, mobile, and service applications. The principles in this lesson apply at the protocol and general security architecture level, independent of Java, Spring, or any specific framework.

## 1. What Problem Does Incremental Authorization Solve?

Consider a task management application. When a user signs in for the first time, the application only needs to authenticate the user and read basic profile info to render the UI. A few days later, the user selects the "Attach file from repository" feature. This feature requires additional permission to read files. If the application had asked for every permission at first sign-in, the user might have had to approve many permissions they did not yet understand or need.

Incremental authorization breaks permission granting into moments tied to features:

- Initially, the application requests only scopes needed to sign in and provide the core experience.
- When the user opens a feature needing file read access, the application explains why and requests the corresponding additional scope.
- The Authorization Server processes the new request, potentially leveraging the active login session and asking consent for the additional permission.
- The application enables the feature only after receiving a token with appropriate permissions and the API confirming access.

This approach helps users understand permissions requested at the right moment, reduces over-granting, and allows the application to run with partial functionality when a user declines extra permissions.

Example of permission-granting stages:

| Moment | Feature | Illustrative scope |
|---|---|---|
| First sign-in | Authenticate user and display basic profile | `openid profile` |
| User enables calendar sync | Read calendar events | `calendar.events.read` |
| User chooses to attach a file | Read user-selected files | `files.read` |
| User enables calendar editing | Create or update events | `calendar.events.write` |

The scopes above are examples only. OAuth does not predefine names or meanings for `calendar.events.read` or `files.read`; the Authorization Server and Resource Server must agree on the exact permissions each scope represents.

## 2. Incremental Authorization Is Not a Separate Grant Type

OAuth 2.0 defines grants such as Authorization Code and Client Credentials, along with the `scope` parameter for clients to request permission boundaries. The term **incremental authorization** describes a way to structure experience and permission management: the application performs additional authorization requests as needs arise. OAuth core does not define a standalone grant type named "Incremental Authorization", nor does it require every Authorization Server to merge permissions across multiple consent rounds.

Typically, the application initiates a new authorization request using the Authorization Code Flow, including the extra scopes needed for the feature. The Authorization Server may:

- Record the new permissions alongside previously granted grants and issue a token with the merged permission set.
- Issue a token containing only the permissions of the current request.
- Require the user to re-consent to part or all of the permissions, per policy.
- Reject disallowed scopes, unapproved scopes, or scopes unsuitable for the client.

Exact behavior depends on the Authorization Server, API, and integration profile. Therefore, clients must read the grant outcome and follow the provider's contract. One must not assume requesting a new scope automatically expands every old access token or refresh token.

## 3. Scope, Grant, and Effective Permissions

Scope is a string describing permission boundaries requested by the client. In an authorization request, multiple scopes are typically space-delimited. The Authorization Server may grant the exact requested set, a smaller set, or reject the request per policy and consent.

Four concepts must be distinguished:

| Concept | Meaning |
|---|---|
| Requested scopes | Scopes the client sends in the authorization request. |
| Consented scopes | Permissions the user approved, if the flow requires user consent. |
| Granted scopes | Permissions the Authorization Server actually grants to the grant/token per policy. |
| Effective permissions | Permissions the API ultimately allows after evaluating the token, app policies, and permissions on the specific resource. |

These sets can differ. A user may decline a permission; the Authorization Server may disallow a scope; a token may represent only a narrow set of permissions; an API may deny access to a resource despite a valid scope because the user is not the owner or does not belong to the corresponding tenant.

For example, a client requests `calendar.events.read files.read`, yet the user approves only calendar reading. The application must not enable the file-reading feature merely because that scope appeared in the request. It must rely on actually granted permissions and verification results at the API.

With JWT access tokens, the Resource Server can read scopes/permissions per the agreed profile after verifying the token. With opaque tokens, the Resource Server can use introspection or a lookup mechanism. Clients should not infer actual permissions solely from the list of scopes they sent.

## 4. Incremental Authorization Workflow

A general workflow can proceed as follows:

1. The user signs in and grants basic permissions so the application operates.
2. The application stores granted permission state tied accurately to the account, client, and resource; storing only information needed to coordinate the experience.
3. The user selects a feature needing an additional scope.
4. The application identifies missing permissions and clearly explains what permissions the feature needs and why.
5. The client initiates a new authorization request using Authorization Code, generates a fresh `state` and PKCE verifier/challenge, and sends the required additional scopes in the manner supported by the Authorization Server.
6. The Authorization Server validates the request, identifies the user, applies consent policies, and may require step-up authentication.
7. The user approves or declines. If approved, the client receives an authorization code and exchanges it at the token endpoint using `code_verifier`.
8. The client processes the token response, determines actually granted scopes, and stores the token securely by account/resource. If the new token replaces the old token per the provider's contract, the client updates state accordingly.
9. The client calls the API with the appropriate access token. The Resource Server verifies the token and resource permissions before returning results.
10. If the user declines or permissions are not granted, the application keeps basic features working and explains that the extra feature is unavailable.

```mermaid
sequenceDiagram
    actor U as User
    participant C as Client application
    participant AS as Authorization Server
    participant API as Resource Server
    U->>C: Sign in and use basic features
    C->>AS: Authorization Code: basic scopes + PKCE
    AS-->>C: Access token for granted permissions
    C->>API: Call basic API
    API-->>C: Permitted result
    U->>C: Select feature needing new permission
    C->>C: Identify missing scopes
    C->>AS: New authorization request: extra scopes + state + PKCE
    AS->>U: Consent or step-up authentication if needed
    AS-->>C: Authorization code or denial error
    C->>AS: Exchange code with code_verifier
    AS-->>C: Token response per grant policy
    C->>API: Call API with appropriate access token
    API->>API: Verify token, scopes, and resource permissions
    API-->>C: Result or access denied
```

In real deployments, the Authorization Server may use an existing login session cookie so the user does not have to re-enter a password. However, having a login session does not mean new consent is always skipped. For sensitive permissions, the server may require re-authentication, MFA, or explicit consent confirmation.

## 5. Building the Additional Authorization Request

When a feature needs new permissions, the client initiates an authorization request per the Authorization Code Flow. Illustrative example:

```http
GET /authorize?
  response_type=code&
  client_id=work-planner-web&
  redirect_uri=https%3A%2F%2Fplanner.example.test%2Foauth%2Fcallback&
  scope=openid%20profile%20calendar.events.read%20files.read&
  state=<random_state>&
  code_challenge=<base64url_sha256_challenge>&
  code_challenge_method=S256 HTTP/1.1
Host: login.example.test
```

This is a conceptual example; actual URLs must be properly encoded and constructed by a vetted OAuth/OIDC library. The client needs to:

- Keep the registered `client_id` and redirect URI for the right application.
- Generate a fresh, random `state` bound to the pending transaction.
- Generate a fresh PKCE verifier/challenge for this authorization round; do not reuse the verifier from a prior transaction.
- Request the required scope set according to the Authorization Server's rules. If the provider requires sending both old and new scopes, the client must follow their documentation.
- When using OIDC, retain the `openid` scope if the new request is also an OIDC authentication request; do not confuse OIDC scopes with API scopes.
- If `nonce` is required, store the nonce per transaction and verify the corresponding ID token.

Some providers support custom parameters or mechanisms to merge granted permissions, prompt consent for new portions, or select an account. Those parameters are not part of a universal OAuth core incremental authorization rule. Use them only after confirming the specification and behavior of the integrated Authorization Server.

## 6. Reading the Token Response and Updating Permissions

After exchanging the authorization code, the client receives a token response. The response may contain `access_token`, `token_type`, `expires_in`, and possibly `refresh_token` and `scope`. Under RFC 6749, the `scope` field in the token response is required when the actual scope differs from the requested scope; if absent, the client interprets it per protocol rules and request context. With incremental authorization, providers may have additional rules on how old and new permissions combine.

Illustrative response example:

```json
{
  "access_token": "<redacted_access_token>",
  "token_type": "Bearer",
  "expires_in": 3600,
  "scope": "openid profile calendar.events.read files.read"
}
```

The client needs to:

1. Confirm the token response came from a trusted token endpoint over verified TLS.
2. Handle tokens per client type and secure storage policy.
3. Record granted boundaries per the Authorization Server's contract, not merely logging requested scopes.
4. Bind permissions to the right `client_id`, account/subject, issuer, and related resource/audience.
5. Do not assume an old access token has been expanded or remains suitable for the new API.
6. If the response does not issue a new refresh token, do not delete the old refresh token merely because the field is absent; handle according to the token contract and stored state.
7. If the provider issues a new token replacing the old one or applies refresh token rotation, update state per exact rules and handle concurrency safely.

Not every Authorization Server returns a single access token containing all permissions from prior consent rounds. Some systems issue separate tokens per resource or per request; some combine permissions by grant. Thus, applications should track permission state per resource and verify which actual token is used for which API.

## 7. Incremental Authorization and Refresh Tokens

A refresh token is used to request a new access token when the current one expires, under permissions already granted to the grant. Under OAuth 2.0, a refresh request is not a pathway to expand permissions beyond granted boundaries; the client can only request scopes equal to or narrower than the original scope per RFC 6749 rules. If new scopes are needed, one usually must initiate a new authorization request for the user or grant policy to process.

Therefore, do not send a refresh token expecting the server to grant new permissions automatically. Distinguish:

- **Refresh:** renewing an access token within the boundaries of an existing grant.
- **Incremental authorization:** initiating another authorization round to request new permissions.
- **Re-consent:** asking the user to review or re-approve permissions per policy; may happen when asking for new permissions or when old permissions need reconfirmation.

Refresh tokens may be rotated. If the server issues a new refresh token, the client must store the new token securely and handle the old token per rotation policy. If reuse of an old refresh token is detected, the Authorization Server may revoke the related token chain. Requesting extra scopes should not cause the client to overwrite an active refresh token with an empty value or a token tied to the wrong grant.

## 8. Incremental Authorization and Consent

Consent is the decision allowing a client to access a set of permissions. A good consent experience needs to help users understand:

- Application name and the organization operating the application.
- Data or resources the application wants to access.
- Actions the application can perform, e.g., read-only versus editable.
- Why the feature needs that permission and when the permission is used.
- How to decline, revoke, or review granted permissions.

Incremental authorization should tie consent to the action the user just chose. If the user chooses to attach a file, the application explains why file read permission is needed at that moment. Avoid showing an incomprehensible list of technical permissions or asking for many unrelated scopes at once.

Consent design principles:

1. Request the smallest scope sufficient for the feature.
2. Describe permissions in user language, distinguishing read, create, edit, and delete.
3. Do not repeat consent unnecessarily if the provider already recorded a valid grant.
4. Do not hide or obstruct the decline action.
5. If the user declines, keep features not needing that scope operational.
6. Provide a place to view or revoke granted permissions if supported by the system.

OIDC parameters such as `prompt=consent` can ask the OpenID Provider to display consent per the OIDC specification, yet are not a universal scope-merging mechanism. Use only when needed and while understanding the impact; prompting consent on every call can cause fatigue and train users to approve out of habit.

## 9. Handling When Users Decline or Partially Grant Permissions

Applications need to treat denial as a valid workflow outcome. Do not treat denial as a system error or continuously re-open the consent screen automatically.

| Scenario | How the application should handle it |
|---|---|
| User declines the entire request | Keep basic features working; inform that the permission-requiring feature cannot be used yet. |
| Authorization Server denies a scope per policy | Do not call APIs relying on that scope; direct the user to an administrator if this is an organization-controlled permission. |
| User grants only partial permissions | Enable only features matching the actual permission set; do not assume missing scopes were granted. |
| Token is valid yet lacks scope | API rejects with the appropriate permission error; app may offer the user incremental authorization if appropriate. |
| User revokes the grant later | Stop using related tokens/refresh tokens per policy; request re-authorization when the feature needs it. |
| User switches accounts | Do not attach permissions or tokens from the old account to the new account's session. |

OAuth can return an `access_denied` error when the user or Authorization Server declines a request. If the provider supports granting a smaller scope set, the client must rely on the actually returned scopes and API policies. Do not infer that no error means every scope was granted.

## 10. Multiple Resources and Multiple APIs

An application may need permissions across multiple distinct APIs. For example, a task management app calls a calendar API and a file storage API. Scopes of the two APIs may differ, and audiences may also differ. Having a grant for one API does not mean that access token works at the other API.

OAuth Resource Indicators (RFC 8707) lets clients explicitly specify the target resource in authorization or token requests per supported profiles. The Authorization Server can use this info to issue an access token intended for the right resource. The Resource Server must check audience/resource and reject tokens intended for another API.

For permissions more granular than string scopes, Rich Authorization Requests (RAR, RFC 9396) defines the `authorization_details` parameter to describe structured access rights, such as specific resource types and actions. RAR is not automatically supported by every Authorization Server and does not eliminate scopes if the system still requires scopes. Clients must adhere to the provider's profile and contract.

For example, a user might grant read access to a specific folder instead of the entire repository. Even if a token has a file-read scope, the API must still confirm permission on that folder. With RAR or similar granular mechanisms, resource/action details can express authorization intent more clearly, yet the Resource Server remains the policy enforcement point.

## 11. Incremental Authorization in Web, Mobile, and Service Applications

| Context | How to apply | Key considerations |
|---|---|---|
| Web with backend | Backend manages app session; when user selects a new feature, initiate an additional Authorization Code Flow and handle callback on the backend. | Protect session cookies, state, PKCE, and tokens; do not send refresh tokens into the browser if architecture does not require it. |
| Mobile native | App opens system user-agent to request new permissions via Authorization Code + PKCE. | Do not embed client secrets; store tokens in OS secure storage; bind callback to the pending transaction. |
| Browser app | Public client requests additional permissions via supported flows; can use backend/BFF to manage tokens. | Avoid storing long-lived tokens where untrusted JavaScript can read them; PKCE and XSS/CSRF defenses remain vital. |
| Machine-to-machine services | Administrator or authorization workflow updates app-only permissions for client/workload. | No end-user consent in Client Credentials; new permissions usually require policy/registration updates and issuing tokens under new config. |

Incremental authorization is usually tied to user permissions in interactive applications. With app-only access, requesting more permissions is not necessarily a user consent screen; it may be an administrator-approved application permission change, followed by the workload obtaining a new token. The same experience or assumptions should not be used for both delegated and app-only access.

## 12. Securing Incremental Authorization

Requesting new permissions is a sensitive point because it can expand an application's access capabilities. Both the authorization request, consent, and post-issuance tokens must be protected:

1. **Bind properly to account and client:** store transactions by session, issuer, `client_id`, and expected account; do not apply one user's grant to another user's session.
2. **Use Authorization Code + PKCE:** generate a new verifier/challenge per transaction; verify `state` on callback.
3. **Do not self-inflate scopes:** request only scopes needed by the feature; do not add admin or broad scopes by default.
4. **Verify grant outcomes:** rely on the token response and provider contract; do not treat requested scopes as granted scopes.
5. **Bind resource/audience:** request tokens for the exact API and do not reuse one access token across multiple APIs if audience disallows it.
6. **Protect tokens and refresh tokens:** transmit over TLS, keep out of URLs/logs; store securely and support rotation/revocation where capable.
7. **Handle callbacks safely:** verify state, issuer/authorization response per profile, prevent forged callbacks, and prevent open redirects from leaking codes.
8. **Prevent consent phishing:** clearly display app name, organization, and needed permissions; monitor clients requesting anomalous permissions.
9. **Rate-limit requests:** avoid repeatedly opening consent; implement backoff or require deliberate user retry when appropriate.
10. **Check permissions at the API:** valid scopes must still be combined with checks for tenant, owner, state, and business policies.

In particular, do not rely on `scope` values sent by the client from the user interface. The backend needs to determine valid permission sets for the feature and validate permissions before initiating the authorization request. If a client can arbitrarily append scopes, users can be led into consenting to permissions outside the product's intent.

## 13. Common Design Mistakes

- **Requesting all scopes on initial sign-in.** Users struggle to understand why the app needs so many permissions; start with a minimal set and request more by feature.
- **Assuming incremental authorization is a standard grant type.** It is a pattern of organizing multiple authorization requests; grant-merging behavior depends on the Authorization Server.
- **Assuming a new scope request automatically expands old tokens.** Old tokens may remain unchanged; use the appropriate token response and exact resource.
- **Using a refresh token to request new permissions.** Refresh tokens only renew permissions within an existing grant; new permissions typically require a new authorization request.
- **Treating requested scopes as granted scopes.** Users or servers may deny or limit permissions; actual permissions must be checked.
- **Bundling scopes of multiple APIs into one token without control.** Audience/resource must match; a token intended for one API does not inherently work at another API.
- **Displaying consent repeatedly without need.** This causes consent fatigue; rely on grant state and provider policies.
- **Not handling denial.** Users have the right to decline; the application needs to keep basic features intact and explain feature limitations.
- **Applying a user's grant to another account.** Grants must bind to the exact issuer, client, subject, and resource.
- **Treating app-only permissions like delegated consent.** Workload permissions usually require separate governance/approval workflows, with no end-user consent in Client Credentials.

## 14. Test Matrix

| Test case | Expected result |
|---|---|
| User approves additional scope | Client receives token per grant policy and enables feature only after checking permissions. |
| User declines | Feature needing new scope remains restricted; basic features continue operating. |
| Authorization Server grants fewer scopes than requested | Client records actual permission set and does not call APIs with ungranted permissions. |
| Callback has mismatched `state` | Client rejects response and does not exchange the authorization code. |
| Wrong PKCE verifier | Token endpoint rejects authorization code exchange. |
| New token is intended for another resource | Current API denies due to mismatched audience/resource. |
| Old access token lacks new scope | API rejects new feature; client uses additional permission request flow and appropriate token. |
| Refresh token requests scope beyond granted permissions | Authorization Server rejects or restricts per rules; no new permissions outside the grant. |
| User revokes permission after grant | Application handles token/grant per revocation mechanism and stops calling API with lost permissions. |
| Account changes mid-consent | Callback binds accurately to transaction and subject; token is not attached to another account. |
| App-only workload needs new permissions | Admin/application-permission approval workflow completes; workload obtains new token per config. |

## 15. Takeaways

Incremental authorization is the practice of requesting additional permissions when a user uses a feature needing them. Applications should start with minimal scopes, explain new requests clearly, and use a new authorization request under Authorization Code + PKCE. OAuth core does not standardize a separate incremental grant type or require Authorization Servers to merge scopes across grants. Distinguish requested, consented, granted scopes, and effective permissions at the API; do not use refresh tokens to self-expand permissions. New tokens must bind to the exact issuer, client, subject, and resource; the Resource Server continues verifying token, audience, scope, and resource permissions. If a user declines, the application must keep features not depending on new permissions operational. For app-only access, permission changes typically go through administrative and workload approval workflows rather than end-user consent.

## Reference Standards

- RFC 6749 — *The OAuth 2.0 Authorization Framework*, especially scopes and refresh tokens.
- RFC 7636 — *Proof Key for Code Exchange by OAuth Public Clients (PKCE)*.
- RFC 8707 — *Resource Indicators for OAuth 2.0*.
- RFC 9396 — *OAuth 2.0 Rich Authorization Requests (RAR)*.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*.
- OpenID Connect Core 1.0 — Authentication Request, related scopes and consent.
