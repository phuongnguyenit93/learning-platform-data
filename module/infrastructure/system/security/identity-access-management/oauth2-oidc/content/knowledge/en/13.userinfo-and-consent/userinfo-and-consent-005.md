# Consent Screen and the Meaning of Permissions Users Agree To

In OAuth 2.0, **consent** is the decision to allow a client to access data or perform actions within the scope managed by the authorization server (AS). The **consent screen** is the UI the AS uses to explain which application is requesting permissions, what data it wants to access, and how the user can approve or deny. In OpenID Connect (OIDC), this screen may appear after the user logs in at the OpenID Provider (OP), though logging in and consenting are two distinct decisions.

A user can authenticate successfully yet refuse to grant permissions to an application. Conversely, the AS might not need to ask for consent again if a valid grant already exists or organizational policy allows pre-authorization. Therefore, the consent screen must accurately communicate the meaning of scopes, help users make informed choices, and avoid misleading them into thinking that merely logging in allows the application to access all data.

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, consent connects authorization requests, scopes, client registration, UserInfo, access tokens, and permission revocation. The principles below apply to web, SPA, mobile, and service applications in general, independent of Java, Spring, or Spring Security.

## 1. What Is Consent?

Consent is a user's approval of a specifically described access request. In OAuth 2.0, the AS receives an authorization request from a client, identifies the user and policies, and decides whether consent needs to be shown. If needed, the AS presents the application along with the requested permissions. The user can approve, deny, or cancel the flow.

For example: a calendar app wants to read a personal calendar to suggest study times. The user needs to know which application is asking, which calendar will be read, whether data can be written or shared, and under what policy permissions are retained. The "Allow" button must represent that specific decision.

Consent is typically bound to one or more elements:

- The user or entity authorized to decide.
- The client registered with the AS, with verified name and publisher information.
- Specific scopes or permissions requested by the client.
- The resource/audience to which permissions apply, such as a profile API or files API.
- Lifetime policies, grant retention, and revocation conditions.
- Organizational, tenant, or governance policy context if the system is centrally managed.

OAuth 2.0 does not mandate a single consent UI template or require every authorization request to prompt the user. The AS can use policies, prior grants, or organizational approval workflows to decide. However, whenever consent is displayed, its contents must be truthful to the actual permissions the AS may grant.

## 2. Distinguishing Login, Consent, and Authorization

These three concepts often appear close together but solve different questions:

| Concept | Question | Main component | Result |
|---|---|---|---|
| Authentication | Who is logging in? | OP/IdP verifies credentials, MFA, or SSO session | Authentication result; OIDC may issue an ID token |
| Consent | Does the user agree to the client requesting these permissions? | User and AS according to policy | Grant/consent recorded or request denied |
| Authorization | Is the client/subject allowed to perform an action on a specific resource? | AS when issuing tokens and resource server when handling APIs | Access token and per-request allow/deny decision |

Successful login is not synonymous with consent. Stored consent also does not mean every API request must be accepted. The resource server must still verify the access token, scope, audience, tenant, account status, and permissions on the specific resource.

OIDC adds an authentication layer to OAuth. The `openid` scope signals an OIDC request; the ID token provides authentication information to the client. Consent may be displayed within the same login experience, but it does not turn the ID token into proof that the user agreed to all business permissions.

## 3. What Do Scopes Represent on the Consent Screen?

Scopes are permission identifier strings requested by a client in an authorization request. Scopes are typically inputs for the AS to apply policies and determine which permissions can be granted. Scope names are technical, so the consent screen needs to translate them into understandable descriptions of data or actions.

Examples:

| Technical scope | Explanation for the user | Questions to clarify |
|---|---|---|
| `openid` | Verify your identity through your login provider | Which ID token and identifier does the app receive? |
| `profile` | View some basic profile information | Which profile fields are returned? |
| `email` | View your email address and verification status if provided by the provider | Is the email shared or used for contact? |
| `courses.read` | View the list of courses you are allowed to access | Read-only or also download content? |
| `files.read` | Read files within the granted scope | All files or only files you select? |
| `files.write` | Create or update files within the granted scope | Can it edit, delete, or only create new ones? |
| `calendar.read` | View calendar events | Personal, group, or organization calendars? |
| `offline_access` | Maintain access when you do not have the app open, if supported by the provider | How is the refresh token issued and managed? |

The scope names in the table are examples; actual meanings must be defined by the AS and APIs. Never infer permissions from familiar-looking names. For example, `files.write` might allow only creating files, or might include updating/deleting depending on the contract. Consent must express actual behavior accurately.

### Scopes are not a guaranteed list of returned data

Scopes usually describe permissions or groups of claims/data that a client can request. A scope appearing in a request does not guarantee the AS will grant it, the provider will have corresponding data, or the API will accept every operation. The AS may reject a scope, grant a subset, or require additional approval. The resource server still checks permissions per resource.

In OIDC, the `profile` and `email` scopes relate to standard claim groups. UserInfo returns only the claims the provider can and is permitted to supply. If a client requests `email` yet the user has no email or the provider cannot share it, the client must handle the missing claim.

## 4. What Information Should a Consent Screen Present?

A good consent screen helps the user answer: "Which app is asking?", "What does the app want to do?", "What data is affected?", "How long does access last?", and "Where can I deny or revoke it?".

### Application identity

Display the app name, publisher/organization, verified icon, and necessary identifying details. This information should come from managed client registration—do not allow a client to pass an arbitrary name in each authorization request and display it as verified information.

If the app is a third party, help users distinguish that app from the account provider itself. Do not create a UI that leads users to think they are granting permissions directly to the IdP when they are actually granting permissions to a different client.

### Data and actions

Describe each permission with concrete verbs and objects: read profile, view calendar, create files, send mail, or manage billing. Avoid showing only technical scope strings or vague labels like "Full access." Separate read permissions from write, share, or delete permissions if the API can distinguish them.

### Resource scope

State clearly which data the permission applies to: the user's own profile, selected files, the entire calendar, a tenant, or organization resources. If permissions are constrained by resource or audience, the UI should reflect that limitation.

### Duration and access persistence

Do not promise a duration the system does not guarantee. If a grant can be stored long-term or the client can receive a refresh token, explain under what policy the app can continue accessing while the user does not have the app open. If the access token is short-lived yet a refresh token can sustain access longer, do not display only the access token lifetime and mislead users into thinking access expires immediately.

### Clear choices

Approve, deny, and cancel buttons must be easy to find and clearly labeled. Users should not be forced to accept unnecessary permissions just to complete an unrelated action. If a permission is optional, allow declining that permission while still using features that do not depend on it.

## 5. Example Consent Screen and Interpretation

Suppose a learning portal wants to connect to an organizational account to display a profile and course list. The authorization request might request:

```text
response_type=code
scope=openid profile email courses.read
```

The consent screen should present this as:

```text
Application: Learning Planner
Publisher: Example Learning Services

This application wants to:
  - Verify your organizational account identity.
  - View your display name and basic profile information.
  - View your email address if available on your account and permitted by the provider.
  - Read the list of courses your account is permitted to access.

This application is not requesting permission to edit or delete courses.

[Deny] [Allow]
```

This is a content example, not a mandatory layout. The sentence "not requesting permission to edit or delete" should only appear if the scopes and API genuinely do not grant those actions. Descriptions on consent screens should be generated from managed permission metadata and tested mappings, not written arbitrarily per request.

### Example of overly broad permissions

If an application only needs to read a course list yet requests `courses.manage`, the consent screen cannot fix the problem by using softer wording. The client needs to reduce scopes to least privilege; the AS needs to reject inappropriate permissions per policy. A transparent UI does not substitute for proper permission design.

## 6. When Does the AS Display Consent?

Not every login requires a consent screen. The AS decides based on stored grants, client policy, data type, risk, and organizational requirements.

Situations that typically require consent:

- The user is granting permissions to a client for the first time.
- The client requests new scopes or broader permissions than the existing grant.
- The client changes its intended use or accessed resource.
- Previous consent has expired or been revoked.
- Policy requires re-confirmation after a period of time or upon sensitive changes.
- Access involves sensitive data or high-impact actions.

The AS may skip displaying consent when:

- The user already has a valid grant for the exact client, scopes, and resource.
- The client is a first-party application pre-approved by the organization under clear policy.
- Permissions were granted through an organizational governance process, such as administrator consent.
- The request does not escalate permissions and the provider allows continuing based on the previous decision.

Skipping the consent screen must be based on an auditable, explainable policy. Consent should not be hidden simply to boost login completion rates or because a client self-declares as an internal app.

## 7. Stored Consent and Incremental Authorization

The AS may store grants so users do not have to re-approve the same permissions in every session. A grant should be bound to the exact user, client, scopes, resource/audience, and policy. If the same client requests new permissions, the AS should evaluate the incremental permissions.

### Incremental authorization

Incremental authorization is the practice of requesting permissions at the moment a feature actually needs them. For example:

1. The user logs into the learning portal; the client requests only `openid profile`.
2. The user opens the course list page; the client asks for `courses.read` if no grant exists.
3. The user chooses to export documents; only then does the client request `files.read`.
4. If the user denies `files.read`, they can still use features that do not require file read permission.

This approach reduces initial permissions, keeping consent screens shorter and easier to understand. The application should explain beforehand why a feature needs additional permissions, ask just in time, and not repeat the request after the user has declined unless something genuinely changed.

### New permissions vs. already-granted permissions

If the existing grant is `profile`, and the client additionally requests `email` and `courses.read`, the AS may show only the two new permissions. The UI should avoid making users think they are re-approving all old permissions or a broader scope than reality. The system must persist the final combined grant as well as the delta in the new decision.

## 8. What Happens When a User Denies Consent?

If the user chooses to deny, the AS does not issue an authorization code successfully for that request and may redirect back to the verified callback with an error such as `access_denied` along with `state`. The client must check state, recognize the error, and not call the token endpoint to exchange a code.

The client should:

- Explain which features cannot function without the permissions.
- Allow continuing to use features that do not require the denied permissions.
- Not create a session or permission state assuming consent succeeded.
- Not repeatedly loop the consent prompt to pressure the user.
- Provide a path to permission details or admin instructions if the permission requires administrator consent.

If the AS returns an error due to `prompt=none`, such as `consent_required`, the client may start an interactive request if the user is actively performing an action and policy permits. The client must never treat that error as successful consent.

## 9. Consent, UserInfo, and Profile Claims

The OIDC UserInfo endpoint returns claims about the user when the client sends a suitable access token. The consent screen can explain which profile claims the application wants to read, while distinguishing granted scopes from actually returned claims.

For example, `profile` may let a client request claims like `name`, `given_name`, `family_name`, `picture`, or `locale`; `email` relates to `email` and `email_verified`. However:

- The provider may lack certain data.
- The user may not have provided that data.
- Provider policies may restrict shared claims.
- Consent or scopes may not include that data group.
- The UserInfo response may return a smaller set of claims than the client expects.

The client must handle missing claims and check that `sub` in UserInfo matches `sub` in the verified ID token. Consent for `profile` must not be interpreted as user agreement to share all personal data that might exist in the IdP system.

## 10. User Consent and Administrator Consent

In organizational systems, some scopes may affect multi-user data or tenant-wide resources. End users may not have authority to grant those permissions. The AS may require administrator consent or an internal approval workflow.

| Decision type | Who decides? | Example | Consequence |
|---|---|---|---|
| User consent | Logged-in user | Let an app view personal profile | Grant bound to user and client |
| Administrator consent | Authorized administrator | Let an app read the organization directory | Grant per tenant/organizational policy |
| Pre-approval / first-party policy | Organization or AS owner per policy | Vetted internal application | AS may skip interactive prompt within allowed scope |
| Policy denial | AS or administrator per policy | Client disallowed from requesting sensitive data management | Scope denied even if user wants to agree |

Never assume every user has authority to grant every scope. Consent does not override security policies, administrative privileges, or resource server restrictions.

## 11. Recording and Managing Consent Grants

The AS needs to store enough information to enforce past decisions, process subsequent requests, and support revocation. The exact structure depends on the provider, though a consent record may need:

| Data field | Purpose |
|---|---|
| Subject/user ID | Identifies the user or subject who granted the consent |
| Client ID | Identifies the application receiving permissions |
| Issuer/tenant context | Identifies the applicable identity domain and organization |
| Granted scopes | Stores actual permissions, not merely scopes the client once requested |
| Resource/audience | Limits the APIs/resources to which the grant applies |
| Decision | Approval, denial, administrator approval, or policy denial |
| Timestamp | Time of decision and most recent update |
| Expiry/policy version | Expiration or applicable policy version if any |
| Grant ID | Identifier for lookup, revocation, and audit |
| Actor/context | User, administrator, or automated process that made the decision |

Not every system stores a denial record long-term; retention must follow purpose, privacy policies, and audit requirements. If stored, the data must be protected and not used to track users beyond declared purposes.

### Store granted scopes, not only requested scopes

The AS may grant fewer permissions than the client requested. The token response may return the actual granted `scope`, particularly when the scope set differs from the request. The client must use the actual permission set and handle ungranted features. Never infer that all scopes in the authorization request were approved.

## 12. Revoking Consent and Impact on Tokens

Users or administrators can revoke grants when they no longer want an application to access data. The AS needs to identify the relevant grant, stop issuing new permissions per policy, and revoke related refresh tokens/token families if applicable. The system also needs to consider already-issued access tokens.

Revoking consent does not always invalidate every access token immediately. If an access token is a self-contained JWT and APIs only verify its signature and expiration, APIs may keep accepting the token until `exp`. Mitigation options include:

- Short-lived access tokens to reduce the post-revocation usage window.
- Opaque tokens with introspection so resource servers query status at the AS.
- Denylists or revocation state by token/session/grant if supported by the architecture.
- Grant versions or statuses checked by resource servers when near-instantaneous enforcement is required.
- Revoking refresh tokens to prevent issuing new access tokens.

Application logout, IdP logout, refresh token revocation, and consent revocation are related actions but not synonymous. The permission management UI needs to explain which action terminates what and which permissions may remain active until tokens expire.

## 13. Designing Consent Screens to Avoid Deception and Consent Fatigue

Consent fatigue occurs when users repeatedly see similar permission requests and tend to approve without reading. Consent screens that are overly long, vague, or shown at the wrong time diminish the ability to make informed decisions.

Design principles:

- Request minimal scopes, per feature.
- Show prompts when there are new permissions or significant changes, avoiding pointless re-prompting.
- Use understandable language describing specific actions instead of protocol jargon.
- Separate read, write, delete, and admin permissions whenever possible.
- Clearly state the data/resource and tenant scope.
- Make deny/cancel buttons as easy to find as the approve button.
- Do not use colors, layout, or pressuring messages to force user agreement.
- Do not bundle optional permissions into a single button when individual selection can be offered.
- Provide a place to review authorized apps and how to revoke them.
- Update content when scopes or API behaviors change.

### Dark patterns to avoid

- Prominent "Allow" button while "Deny" is hidden or placed in a hard-to-find spot.
- Using fear-inducing text like "Denying will delete your account" when untrue.
- Labeling broad permissions as "required to log in" when the app only needs them for a secondary feature.
- Pre-checking consent for optional permissions.
- Repeatedly prompting users to re-approve after they declined with no new reason.
- Using a name/icon mimicking the IdP to confuse users about who receives permissions.

## 14. Consent and Privacy

Consent in OAuth is one part of a protocol-level authorization decision. It does not automatically substitute for legal bases, privacy notices, or data protection obligations applicable to the organization. Clicking "Allow" on a consent screen does not by itself prove all subsequent data processing is valid.

Design needs to:

- State the purpose of data usage and request only needed data.
- Not share claims with third parties outside the disclosed scope.
- Set data retention limits and deletion procedures once the purpose ends.
- Distinguish authentication data, profile data, and business data.
- Minimize personal data inside tokens since tokens may traverse many components and be stored on devices.
- Provide mechanisms to update information, revoke permissions, and handle data subject requests per applicable policy.
- Protect logs and audit records; do not log tokens or unnecessary sensitive information.

If an application needs sensitive data, explain clearly why it is needed, in which feature it is used, who receives it, and the expected retention period. Do not use the consent screen to disguise a broader processing purpose.

## 15. Protecting the Consent Flow in OAuth/OIDC

The consent screen is a high-value target because it governs what permissions a client can receive. Both the authorization flow and the UI must be protected.

### Protocol protection

- Validate `client_id`, redirect URI, response type, scope, and resource against client registration.
- Use Authorization Code Flow with PKCE for public clients; protect the code and verifier.
- Client generates random `state` and validates callback to prevent CSRF/login CSRF.
- With OIDC, use `nonce` and fully verify the ID token.
- Redirect only to exact pre-registered URIs; prevent open redirects.
- Do not put access tokens, refresh tokens, or client secrets in URLs.
- Bind consent grants to the exact subject, client, issuer/tenant, scope, and resource.
- Do not let a client escalate permissions simply by altering descriptions or out-of-contract parameters.

### UI protection

- Display application identity from verified client registration.
- Protect login/consent pages against clickjacking using appropriate policies.
- Use HTTPS and session cookies with appropriate security attributes.
- Restrict third-party scripts on login and consent pages.
- Do not pass token data, codes, or credentials into analytics.
- Audit consent decisions and grant changes with restricted access.

## 16. End-to-End Consent Flow Example

A study calendar app wants to read a course list and basic profile from an organizational account.

1. The client registers with the AS and declares its redirect URI, app information, and allowed requestable scopes.
2. The user chooses to log in; the client generates `state`, `nonce`, and PKCE verifier/challenge, then redirects the browser to the authorization endpoint.
3. The AS verifies the client, redirect URI, scopes, and policies.
4. The AS authenticates the user via password, passkey, MFA, or SSO session per policy.
5. The AS checks stored grants. If no consent exists for `courses.read`, the AS displays a consent screen with the app name and permission description.
6. The user approves or denies. The AS records the decision per policy.
7. If approved, the AS issues an authorization code. If denied, the AS returns an appropriate error to the verified callback.
8. The client checks `state` and exchanges the code plus PKCE verifier at the token endpoint to receive a token response.
9. The client verifies the ID token; the access token is used for the API with matching audience.
10. The resource server verifies the access token and checks scopes along with permissions on each course.
11. When the user revokes permissions, the AS stops issuing new tokens under the grant and enforces revocation mechanisms for issued tokens/sessions.

```mermaid
sequenceDiagram
    participant U as User
    participant C as Client
    participant AS as Authorization Server / OP
    participant API as Resource Server
    C->>AS: Authorization request: client, redirect, scope, state, PKCE, nonce
    AS->>AS: Validate client and policies
    AS->>U: Log in if needed
    U->>AS: Authenticate
    AS->>AS: Check existing grant/consent
    opt New consent or additional permissions needed
        AS->>U: Consent screen describing app and permissions
        U->>AS: Approve or deny
    end
    alt Approved and policy allows
        AS-->>C: Redirect callback with code + state
        C->>AS: Exchange code + code_verifier
        AS-->>C: ID token + access token (+ refresh token if issued)
        C->>C: Verify ID token and create session
        C->>API: Call API with access token
        API->>API: Verify token and resource permissions
        API-->>C: Result
    else Denied
        AS-->>C: Redirect callback with access_denied + state
        C->>C: Check state, show ungranted features
    end
```

## 17. Common Mistakes When Designing Consent

| Mistake | Consequence | Mitigation |
|---|---|---|
| Treating login as consent | App may use data beyond user intent | Separate authentication from consent and authorization |
| Displaying technical scopes without explanation | Users do not understand granted permissions | Map scopes to specific actions/data |
| Requesting overly broad scopes | Increases impact if a token is leaked and makes evaluation hard for users | Least privilege and incremental authorization |
| Assuming all requested scopes were granted | Client attempts features without permission | Use actual scopes from token response and handle missing permissions |
| Skipping consent without policy basis | Users are unaware the app was granted permissions | Skip only based on valid grants/pre-approvals |
| Old consent not bound to exact client/tenant/resource | Permissions could be misused across apps or organizations | Bind grants to subject, client, issuer, tenant, and resource |
| Deny button hidden or pressuring | Users lack meaningful choice | Design balanced, clear choices |
| Repeating prompts after user denial | Consent fatigue and coercive behavior | Respect decision; re-prompt only on legitimate changes |
| Not supporting revocation | Hard for users to control granted permissions | Provide a grant management page and revocation flow |
| Claiming revoking consent immediately invalidates all tokens | Creates false expectations about live token validity | Explain TTL, introspection/denylist, and practical limits |
| Using consent as the sole proof of compliance | Misses other privacy/legal obligations | Separate OAuth consent from data processing bases and privacy notices |

## 18. Consent Screen Checklist

- Are the client name, publisher, and icon pulled from verified registration?
- Do users understand which application is receiving permissions?
- Does each scope describe data/actions in clear language?
- Are read, write, delete, share, and admin permissions distinguished?
- Are resource, tenant, and data scopes accurately described?
- Does the content accurately reflect the permissions the AS may grant and the API actually enforces?
- Can optional permissions be declined independently?
- Are approve, deny, and cancel buttons easy to find and non-coercive?
- Is the skip-consent policy based on managed grants/pre-approvals?
- Is incremental authorization used to request permissions just in time?
- Are grants bound to the exact subject, client, issuer/tenant, scopes, and resource?
- Is there a place to review and revoke granted permissions?
- Does the client handle `access_denied`, `consent_required`, and partially granted scopes?
- Are access tokens/refresh tokens post-revocation handled according to the system's actual mechanism?
- Are consent content and data audited, protected, and retained per policy?
- Is OAuth consent distinguished from privacy notices and other legal obligations?

## 19. Reference Standards

- **OAuth 2.0 – RFC 6749:** authorization requests, scopes, resource owner authorization, and access tokens.
- **OpenID Connect Core 1.0:** `openid` scope, profile/email claims, UserInfo, and authentication requests.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** recommendations for protecting authorization flows, clients, and tokens.
- **OAuth 2.0 Token Revocation – RFC 7009:** revoking tokens at the authorization server.
- **OAuth 2.0 Token Introspection – RFC 7662:** checking token status at the authorization server.

The consent screen is where a technical permission request turns into a decision a user can understand. When the client requests minimal permissions, the AS accurately tracks grants, the UI clearly explains data and actions, and the user can deny or revoke, OAuth/OIDC supports more transparent delegation. Consent decisions must still be accompanied by token verification and per-request permission checks at the resource server.
