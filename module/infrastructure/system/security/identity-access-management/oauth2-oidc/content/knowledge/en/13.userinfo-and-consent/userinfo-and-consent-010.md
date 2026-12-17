# Do Not Use UserInfo as a Substitute for API Permission Checks

In OpenID Connect (OIDC), the UserInfo endpoint provides claims about the user to a client holding a valid access token. These claims may include name, email, profile picture, or other attributes that the OpenID Provider (OP) allows sharing according to scopes and consent. UserInfo helps an application understand the profile of a logged-in user; it is not the mechanism for deciding whether the user is allowed to read, modify, or delete a specific resource at an API.

An application may know who the user is, what their email is, and that they were authenticated by the OP, yet it still must check permissions at each API. Access rights depend on the access token issued for the API, granted scopes, current roles or attributes, the subject's relationship to the resource, and system policies. One cannot infer that a user is allowed to operate on any data merely because UserInfo returns a valid profile or a claim named like a role.

## 1. What Is the UserInfo Endpoint Used For?

UserInfo is a protected resource provided by the OP under OIDC. A client sends an access token to this endpoint to receive claims about the user per granted permissions. The endpoint typically returns JSON; the exact format and claim set depend on the OP, scopes, consent, and provider configuration.

For example, a client requests scopes:

~~~text
openid profile email
~~~

Where:

- **openid** requests the OIDC authentication layer and an ID token.
- **profile** requests a group of profile claims such as name, given_name, family_name, picture, or preferred_username, depending on the OP.
- **email** requests the email claim and email_verified status if supported by the OP, subject to policy and consent.

These scopes typically help the client display user information or personalize the experience. They do not themselves grant permission to read order lists, edit billing profiles, view internal documents, or invoke business API operations.

UserInfo also does not necessarily return every claim within a scope group. The OP may restrict data based on consent, policy, account status, or implementation. The client must handle missing claims without inferring that the user does not exist or has been granted different permissions.

## 2. Distinguishing UserInfo, ID Token, and Access Token

These three components serve different purposes:

| Component | Intended for whom? | Content/function | Should not be used to |
|---|---|---|---|
| ID token | Client/Relying Party | OIDC proof of authentication result and identity claims bound to the authentication session. | Call business APIs or substitute for an access token. |
| UserInfo response | Client/Relying Party | Profile claims supplied by the OP via a protected resource per access token and scope. | Decide access permissions on business API resources. |
| Access token | Designated Resource Server | Credential to call protected resources; may carry scopes, audience, and subject info. | Be used as profile data or accepted at an API that is not the token's audience. |

The ID token answers the question "Which subject did the OP authenticate for this client?". UserInfo supplements the profile attributes the client is allowed to receive. The access token authorizes the client to call a resource server within granted permissions and scope.

Business APIs must verify the access token sent to them. An API must not accept an ID token in place of an access token, nor accept an access token merely because the client called UserInfo successfully.

## 3. UserInfo Is Not the API's Authorization Server

The UserInfo endpoint returns data about the subject; it does not replace the Authorization Server in granting API permissions and does not replace policy enforcement at the resource server. Three questions can be distinguished:

1. **Identity:** who logged in? The OIDC ID token and verified claims help the client identify the subject.
2. **Authorized permissions:** which group of actions is the client allowed to request from the API? The Authorization Server expresses this via access tokens, scopes, audience, and token issuance policies.
3. **Permissions on a specific resource:** is the subject allowed to read or modify the requested record? The resource server must evaluate policies, roles, tenant, ownership, membership, and resource state at processing time.

For example, UserInfo can return an employee's name and email. That does not prove the employee is allowed to view all HR records. Even when an access token carries the employees.read scope, the API must still verify whether that employee has permission to view the specific record, belongs to the right unit/tenant, and whether the data is restricted by current policies.

## 4. Flow for Using UserInfo and Calling APIs Properly

An application can use UserInfo to display a profile, and then call a business API using an access token intended for that API:

~~~mermaid
sequenceDiagram
    participant C as OIDC Client
    participant OP as OpenID Provider
    participant UI as UserInfo Endpoint
    participant API as Business API
    C->>OP: Authorization Code + PKCE
    OP-->>C: ID token and access tokens per resource/scope
    C->>C: Verify ID token
    C->>UI: Send access token intended for UserInfo
    UI-->>C: Profile claims, including sub
    C->>C: Match sub with ID token
    C->>API: Send access token intended for API
    API->>API: Verify token and check policy/resource
    API-->>C: Return only permitted data
~~~

General workflow:

1. The client executes the OIDC Authorization Code Flow with PKCE and requests needed scopes.
2. The client verifies the ID token per OIDC before creating a login session.
3. If profile information is needed, the client calls UserInfo using the access token issued by the OP for the UserInfo endpoint.
4. The client checks that the sub claim in the UserInfo response matches sub of the verified ID token in the same session exactly.
5. When calling a business API, the client uses an access token intended for that exact API/resource and sends it over TLS.
6. The API independently verifies the token, audience, expiration, issuer, and scopes; then evaluates permissions on the requested resource.

An access token intended for UserInfo is not necessarily usable at a business API. If the OP issues tokens with a dedicated audience for UserInfo, other APIs must reject that token. Clients should not assume a single access token can be used across every endpoint.

## 5. Checking Subject Between UserInfo and the ID Token

OIDC specifies that the sub claim is the subject identifier. When a client uses the UserInfo endpoint alongside an authentication flow, the client must verify that sub in the UserInfo response matches sub in the verified ID token exactly. If the two values differ, the client must not use those UserInfo claims to update the current session's profile.

Matching sub helps detect UserInfo responses that do not belong to the user of the ID token, such as mismatched tokens, an access token from another session, or issuer/client misconfiguration. Clients must also call the exact UserInfo endpoint advertised in the metadata of the trusted issuer and protect the access token in transit.

Do not use email, name, or preferred_username as a substitute for matching sub. Those attributes can change, collide, or be supplied by providers under different policies. When multiple issuers exist, account linking identifiers should be tied to the issuer and subject pair, not a single subject value alone.

## 6. APIs Must Verify Access Tokens Independently

The resource server must not rely on UserInfo results sent by the client to decide whether an API request is valid. The client is the API caller and can be modified or compromised; client-asserted data is not trustworthy evidence.

APIs must verify access tokens according to their format and the Authorization Server's contract:

- **Issuer:** the token must be issued by a trusted issuer.
- **Audience/resource:** the token must be intended for the API receiving the request.
- **Lifetime:** the token must not be expired and must satisfy timing conditions.
- **Signature or introspection:** JWTs must have signatures and algorithms verified against trusted configuration; opaque tokens must have status checked via introspection or the deployed mechanism.
- **Token type and context:** the token must be of the type accepted by the API; never use an ID token as an access token.
- **Scope/permission:** the token must contain permissions required for the API action.
- **Subject and client:** the API identifies the exact subject, client, or actor per the authorization model.

If an API receives a JWT access token, decoding the payload is not verification. The API must verify the signature with trusted keys, issuer, audience, expiration, and claims per the agreed token profile. If an API receives an opaque token, the API can use introspection to confirm the token is still active and obtain permission details per contract.

## 7. Per-Resource Permissions Must Be Checked at the API

Scopes usually represent groups of actions at the API or feature level, such as orders.read, orders.write, or documents.share. A scope does not necessarily mean the user can access all orders or documents. The resource server must evaluate permissions on the specific object.

An authorization decision may depend on:

| Component | Example questions |
|---|---|
| Subject | Which user or workload is requesting? |
| Client/actor | Which application is acting on behalf or which service is executing? |
| Action | Reading, updating, deleting, or sharing? |
| Resource | Which record, which tenant, and what state? |
| Relationship | Is the subject the owner, a group member, or a shared recipient? |
| Context | Is the session active, and are MFA, device, or risk levels required? |
| Current policy | Do current roles, memberships, and rules allow the action? |

For example: a token has the documents.read scope and audience Documents API. The API must still check whether the user has permission to read document D-42. If the document belongs to another tenant or the user was removed from the group, the API must deny access even though the token is valid.

This is object-level authorization checking. If an API checks only scope without checking object ownership or tenant boundaries, Broken Object Level Authorization (BOLA/IDOR) vulnerabilities can occur.

## 8. Why Do Claims in UserInfo Not Replace Current Policy?

UserInfo can return custom claims such as department, organization, group, or role if supported by the provider. Those claims can be useful as input attributes for a policy, but they do not automatically become an allow decision.

There are several limitations:

- Claims reflect state at the time the provider generated the response; roles or memberships may have changed since then.
- Claims may only have meaning in the source system and not correspond to the target API's roles.
- A claim name such as admin or groups has no universal semantics; client and API must have a clear contract on issuer, source, and interpretation.
- A UserInfo response is typically fetched with a session's access token; APIs should not trust a JSON object forwarded by the client without a trust binding.
- Profile data can be cached; stale cache can prevent permission decisions from reflecting current state.

If an organization wants to use attributes from the OP in API policies, it must define the trusted source, issuer, subject, update timestamp, tenant scope, cache lifetime, and revocation handling. For sensitive operations, APIs should check current permission status at an authoritative system rather than relying solely on stale claims.

## 9. Scopes, Consent, and Profile Data

OIDC scopes control the claim groups a client requests from the OP. Consent is the decision allowing a client to receive data or perform actions per provider policy. Both help limit information sharing, yet do not replace authorization at business APIs.

| Scope | Typically requested data | Not synonymous with |
|---|---|---|
| openid | ID token and OIDC authentication. | Permission to call every API. |
| profile | Profile claims such as name or photo. | Permission to view or edit everyone's business records. |
| email | Email claim and potentially email_verified. | Permission to send mail, change account email, or access private data. |
| address | Address claim if supported by OP. | Permission to access shipping addresses or other people's profiles in the app. |
| phone | Phone number claim per OP support. | Permission to change phone numbers or execute SMS transactions. |

Clients should request minimal scopes by feature. An app that only needs to display a name may not need email or phone. If a user denies a scope, the client must handle the missing-claim state properly, without treating denied consent as revoked API permissions or trying to request every unrelated scope.

API scopes such as orders.read are defined by the Authorization Server separately from OIDC profile/email scopes. Scope names carry meaning only per the issuer/resource server contract; never infer business permissions from a profile scope.

## 10. Error Codes and Handling

UserInfo and business APIs may return different errors:

| Situation | Common response | How client/API handles it |
|---|---|---|
| Missing, expired, or invalid access token at UserInfo | 401 Unauthorized, often with Bearer error invalid_token. | Client refreshes token per allowed workflow or requires re-authentication. |
| Valid token lacking required scope for UserInfo | 403 Forbidden or insufficient_scope error per contract. | Request appropriate permissions if the feature genuinely needs them and provider allows. |
| UserInfo sub mismatches ID token | Client rejects response. | Do not update profile; inspect transaction, issuer, and token used. |
| API receives token with wrong audience | API rejects token, usually 401. | Client obtains an access token for the right resource/API. |
| API receives valid token lacking scope | Usually 403 Forbidden. | Client handles missing permission; do not call UserInfo trying to bypass it. |
| Sufficient scope but subject lacks object permission | Usually 403 or 404 per anti-enumeration policy. | API denies; do not escalate scopes to substitute for ownership/membership permissions. |
| Provider omits a profile claim | Claim missing or response contains only permitted subset. | Client displays data-unavailable state or skips optional field. |

Not every 403 error can be resolved by requesting additional scopes. If a user lacks permissions on a specific resource, requesting broader general scopes does not create ownership or membership.

## 11. Caching and Data Freshness

Clients can cache profile claims to reduce UserInfo calls, yet must define lifetimes and update procedures. Display names can tolerate a short delay; account status, user lockouts, or access permissions usually require faster updates.

Do not use a UserInfo cache as the sole source for high-impact authorization decisions. When a user is removed from a group or an account is locked, cached data can still be stale. APIs need to verify current status or use revocation/event mechanisms meeting timing objectives.

If caching UserInfo, you should:

- Key the cache by the appropriate issuer/subject and client/tenant pair.
- Store only necessary claims.
- Set TTL based on data sensitivity and volatility.
- Invalidate or update cache upon receiving trusted events from the provider.
- Never cache the access token as part of the profile.
- Prevent a subject from another issuer from overwriting cached data of the current subject.

## 12. Privacy and Protecting UserInfo Data

UserInfo can contain personal data. Clients must protect the access token used to call the endpoint as well as the returned claims:

- Request only needed scopes and explain the purpose of use.
- Call UserInfo over TLS and never put bearer tokens in URLs.
- Do not write access tokens or full responses into logs, traces, or analytics.
- Restrict which users and services can read synced profiles.
- Do not share claims with downstream services without an appropriate purpose and permission.
- Define retention periods, deletion processes, and handling when consent is revoked.
- Avoid placing sensitive claims in URLs, filenames, or error messages.

Clients should separate data needed for UI display from data needed for authorization. For instance, an email can be shown on a profile page yet should not become the condition permitting document reads. Permission decisions must rely on policies and resource relationships, not whether a profile field is populated.

## 13. End-to-End Example: Document Management Application

An application requests scopes openid profile email to log users in and display their name/email. The application also needs to call the Documents API to read documents. The Authorization Server issues an access token with audience set to Documents API and scope documents.read per consent/policy.

After login, the client calls UserInfo with the token intended for the UserInfo endpoint and receives name, email, and sub. The client verifies sub matches the verified ID token and displays the profile. When the user opens document D-42, the client sends the access token intended for the Documents API.

The Documents API verifies issuer, signature or introspection, audience, expiration, and scope documents.read. The API further checks whether the user belongs to D-42's tenant and has permission to read that document. If the user is not an authorized member, the API returns a denial even though the UserInfo response was valid and the documents.read scope is in the token.

If a client attempts to submit UserInfo JSON containing role=admin when calling the API, the API must ignore client-asserted data. Authorization decisions rely solely on verified tokens and authoritative server-side policies. If the provider supplies a trusted role claim, the API may use it only per defined contract and freshness rules, while still enforcing resource/tenant checks.

## 14. Common Design Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Using UserInfo to decide API permissions | A valid profile is mistaken for access rights. | API verifies access tokens and enforces separate policies. |
| Using an ID token to call business APIs | Confuses token audience and purpose. | Use an access token intended for the right resource server. |
| Not matching UserInfo sub with ID token | Can attach another subject's profile to the session. | Match sub exactly before using claims. |
| Trusting profile JSON sent by the client | Client can fabricate roles or email. | Do not trust client data; verify credentials at the API. |
| Treating profile/email scopes as business permissions | Incorrectly expands API permissions. | Separate OIDC scopes from resource-server-defined API scopes. |
| Checking only scope, skipping object permissions | Can read/modify another tenant's or user's data. | Check ownership, membership, tenant, and resource state. |
| Using stale role claims for permanent decisions | Revoked permissions continue to be accepted. | Set proper TTLs and check current policy for sensitive operations. |
| Using a UserInfo-audience token at another API | Token misused across resources. | Verify audience at each resource server. |
| Logging tokens or UserInfo | Exposes bearer credentials and personal data. | Redact tokens, limit logging, and minimize claims. |
| Requesting all scopes upfront | Excessive data collection and confusing consent. | Least privilege and incremental authorization. |

## 15. Principles to Remember

1. UserInfo is a protected resource providing profile claims to a client with a valid access token.
2. The ID token confirms the OIDC result to the client; the access token accesses resource servers; the two do not substitute for each other.
3. When using UserInfo, the client must verify that sub matches sub of the verified ID token.
4. UserInfo does not determine which business resources a user is allowed to access.
5. APIs must independently verify access tokens, audience, issuer, lifetime, scopes, and context.
6. APIs must enforce object-level permissions, tenant boundaries, ownership, membership, and current policies.
7. Profile/email scopes govern profile claims; API scopes must be defined separately under the authorization contract.
8. Custom claims from UserInfo may act only as policy input attributes when source, issuer, subject, and freshness are established; never as automatic allow decisions.
9. Minimize collected claims, and protect access tokens and profile data in storage, logs, and downstream systems.

When integrating UserInfo, use the endpoint to fetch only the profile data the user agreed to share, verify the subject before updating the UI or profile, and let each API verify access tokens and decide permissions for specific resources. This separation keeps the boundary clear between identity authentication, claim sharing, and access authorization.
