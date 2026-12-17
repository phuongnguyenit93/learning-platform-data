# Scope Is a Permission Request and Not the Entire Authorization Model

## Context and Objectives

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, in the **Scopes and Resources** chapter. The module helps learners distinguish OAuth 2.0 for authorization from OpenID Connect for authentication; explore authorization code, PKCE, scopes, access tokens, and ID tokens; handle token verification, session management, consent, refresh, and revocation; and defend against attacks in web, mobile, and service applications.

This is protocol-level security knowledge that applies across platforms. The concepts in this lesson do not depend on Java, Spring, or Spring Security.

In OAuth 2.0, the client sends **scope** in the authorization request to state the permissions or access boundaries that the application needs. The authorization server evaluates that request along with the client identity, user, consent, and system policies, and then decides which scopes to grant. The resource server/API receives the access token and enforces access policies on specific resources.

Scope is therefore a part of the authorization model, not the entire model. A scope such as `projects.read` can permit calling a function to read projects, but it does not by itself prove that the user is allowed to read every project. The API must still check permissions on each object, tenant, ownership relationship, data state, and request context.

After this lesson, learners can:

- Explain that scope is a permission request stated by the client and distinguish requested scopes from actually granted scopes.
- Distinguish OAuth scopes, OIDC scopes, audience/resource, and consent.
- Explain why scope does not replace roles, permissions, or business authorization policies.
- Combine a verified token with RBAC, ABAC, or resource relationship rules to make access decisions.
- Design minimal, clearly meaningful scopes suited to each API, client, and grant type.

## What Is Scope in OAuth 2.0?

Scope is a string included by the client in an authorization request to indicate the access boundaries the client wants granted. For example:

```text
scope=projects.read projects.comment
```

In this example, the client requests permission to read projects and add comments. The authorization server may grant all of them, grant a subset, or deny the request according to policy and consent. The client must not treat sending a scope as proof that the permission has been granted.

In OAuth 2.0, the scope value is represented by one or more space-delimited strings. The meaning of each scope is agreed upon by the authorization server and resource server in the deployment contract. OAuth does not predefine that `read` always means read access, `admin` always means administrative access, or a specific scope automatically implies another scope. Scope names only have meaning when the system clearly defines the action, resource, audience, and conditions of application.

Some examples of scopes defined by an application or API:

| Scope | Meaning that may be specified by the system |
|---|---|
| `projects.read` | Requests permission to read project information through the corresponding API. |
| `projects.write` | Requests permission to create or update projects according to API policy. |
| `invoices.read` | Requests permission to read invoices. |
| `payments.initiate` | Requests permission to initiate a payment; the API still needs to check limits and business conditions. |
| `users.profile.read` | Requests permission to read part of a user's profile according to the API contract. |

The strings above are only examples. An organization needs to document scopes, applicable APIs, permitted actions, affected objects, and how to handle missing scopes. Permissions should not be inferred from scope names based on unagreed conventions.

## Requested Scope and Granted Scope

The authorization request describes what the client wants. The authorization server is the party that decides what is granted. The granted scope may be constrained by:

- Permissions the client registration is allowed to request.
- Organization, tenant, or account-type policies.
- Permissions the user actually has on the resource.
- User consent and legal/policy requirements.
- Authentication level, device, risk, or contextual conditions.
- The grant type in use and authorization server policies.

For example, a client sends a request:

```http
GET {authorization_endpoint}?
  response_type=code&
  client_id=project-app&
  redirect_uri=https%3A%2F%2Fapp.example%2Fcallback&
  scope=openid%20profile%20projects.read%20projects.write&
  state={random-state}&
  code_challenge={challenge}&
  code_challenge_method=S256
```

The user might approve only `projects.read`, or the provider might only grant scopes that the client is permitted to request. The token response and access token will reflect the granted permissions according to the provider's contract. The client must use this actual granted scope and must not assume that every requested scope is present.

When the access token is a JWT, the scope may be represented by a `scope` claim or a permission structure according to the profile used by the system. With an opaque token, the resource server can retrieve scope information via an introspection endpoint. Some systems do not return scopes in a way the client can read directly; the API still needs to apply the agreed verification and permission contract.

Not all tokens have the same kind of scope. A token issued for the Client Credentials grant typically represents a client/workload rather than an end user. A token issued via delegated authorization can represent permissions in a user context. The API needs to know who the token represents and which grant type created it before interpreting scopes.

## OIDC Scopes and API Scopes

OpenID Connect defines several standard scopes for a client to request claims about the user. The `openid` scope is required for a request to be treated as an OIDC request. Common scopes include:

| OIDC Scope | Information group that may be requested |
|---|---|
| `openid` | Enables an OIDC authentication request and issuance of an ID token. |
| `profile` | Profile claims such as name, nickname, profile picture, or other profile info per the specification. |
| `email` | Email claim and email verification status if the provider has them and is allowed to return them. |
| `address` | Address claim. |
| `phone` | Phone number claim and verification status if available. |
| `offline_access` | Requests permission to receive a refresh token for access when the user is not present; the provider may apply consent or additional conditions. |

OIDC scopes request groups of claims, but do not guarantee that every claim will appear in the ID token or UserInfo response. Data may not exist, the user may not agree to share it, or the provider may restrict it by policy. The RP needs to handle missing claims and must not assign default values with security significance.

API scopes such as `projects.read` or `payments.initiate` serve a different purpose: describing permission to call a set of resource server functions. An authorization request can combine OIDC scopes and API scopes, but the client must understand that identity data and access permissions are two different kinds of information.

Do not use `profile` or `email` as permission to call an API; likewise, do not use `projects.read` to infer user identity. The ID token helps the RP verify the authentication result; the access token allows the API to verify access permissions according to audience and policy.

## Scope, Audience, and Resource Are Different Dimensions

Scope indicates which action the client wants to perform. Audience or resource indicates which recipient the token is issued for. These two factors need to go together to prevent a token from being misused at the wrong API.

For example, `projects.read` may mean reading projects in the project management API. If the same scope string appears in another API, it does not automatically carry the same meaning. An API must verify that the token was issued for itself and interpret scopes according to its own contract.

| Component | Question answered | Example |
|---|---|---|
| Scope | What is the client requesting permission to do? | `projects.read` |
| Audience (`aud`) | Which resource server or recipient is the token for? | `https://api.example/projects` |
| Resource indicator | Which resource/API is the client requesting a token for? | `resource=https://api.example/projects` |
| Subject (`sub`) | Which subject does the token represent, if any? | User identifier issued by the issuer |
| Client (`client_id` or equivalent claim) | Which application requested the token? | `project-app` |

Resource Indicators for OAuth 2.0 (RFC 8707) defines the `resource` parameter for a client to explicitly specify the resource for which the token is requested. The authorization server can use this information to issue a token with an appropriate audience. Support for and mapping of `resource` to audience depend on the provider. Not every system uses this parameter; some use client configuration, scopes, or custom rules to determine audience.

An API must reject tokens whose audience is not intended for it, even if the token contains a scope with the same name as the permission the API requires. Similarly, a token with the right audience but missing the required scope must still be rejected. Checking audience and scope answers two independent questions.

## Consent Is Not Synonymous with Scope or Business Permissions

Consent is the user's approval for the client to access certain information or permissions, as presented by the provider. Scope is how the client requests boundaries; the authorization server decides what to grant; consent is one input into that decision. Not every grant has an interactive user or needs a consent screen: Client Credentials typically represents a workload and relies on organizational governance policies.

Several points to distinguish:

- A user clicking "Allow" does not mean the API will permit every operation on every record. The API still enforces business permissions.
- A client requesting a scope does not mean the user consented or the provider granted that scope.
- Consent may have been granted previously, be limited per client, change, or be revoked depending on provider policy.
- The provider may grant fewer scopes than requested. The client must handle insufficient permissions and must not assume consent.
- Permissions granted to the client are not necessarily permissions that every user of the application has. With delegated access, the API needs to evaluate both client and subject.

Consent needs to be designed transparently: state which application is requesting, which information or actions require permission, the purpose of use, and how the user can change choices when supported by the system. Requesting minimal scopes helps users understand and reduces damage if a token is leaked.

## Scope Is Not a Full Role or Permission

Scope is usually an API-level or action-group permission. An application's authorization model may need much more data and rules, such as roles, resource-level permissions, tenants, relationships between users and objects, business state, or time context.

| Concept | Meaning | Example |
|---|---|---|
| Scope | Access boundary granted to a client/token under the OAuth contract | `projects.read` |
| Role | Group of responsibilities or role within an organization/application | `project_manager`, `auditor` |
| Permission | Specific action on a resource type or object | `project:read`, `invoice:approve` |
| Policy | Rule combining subject, action, resource, and context to decide allow or deny | Only project managers belonging to their own tenant may update an active project |

Common models:

- **RBAC (Role-Based Access Control):** assigns roles to users or groups; roles aggregate permissions. The API can use scopes to restrict functionality at the token level, then check roles/permissions in the business system.
- **ABAC (Attribute-Based Access Control):** makes decisions based on attributes of the subject, resource, action, and environment, such as tenant, data classification level, time, or device state.
- **ReBAC (Relationship-Based Access Control):** makes decisions based on relationships between the subject and resource, such as the user being a project member, document owner, or shared recipient.

Scopes do not necessarily map one-to-one to roles. A user may hold multiple roles while the access token only has limited scopes according to the client's request. Conversely, a broad scope does not mean the user has the role or relationship allowing operations on every resource.

## How Does an API Make an Access Decision?

An API needs to separate two stages:

1. **Token verification:** verify that the token was issued by a trusted issuer, has a valid signature or introspection result, has an audience intended for the API, and has appropriate validity period and status. For JWT tokens, the API needs to verify signature and claims according to the access token profile; for opaque tokens, the API uses introspection or a mechanism defined by the provider.
2. **Business authorization:** identify the subject/client, check required scopes or permissions, and then evaluate roles, tenant, ownership relationships, and policy conditions on the requested resource.

For example, the endpoint `GET /projects/{projectId}` may require the `projects.read` scope. However, after the scope is validated, the API must still determine whether the project exists, which tenant it belongs to, whether the caller has a membership relationship, and which data may be returned.

```mermaid
flowchart TD
    R[API receives request and access token] --> V{Valid token?}
    V -->|No| D1[Deny: 401 Unauthorized]
    V -->|Yes| A{Audience for this API?}
    A -->|No| D1
    A -->|Yes| S{Has required scope/permission?}
    S -->|No| D2[Deny: 403 Forbidden]
    S -->|Yes| P{Policy for subject and resource allows?}
    P -->|No| D2
    P -->|Yes| OK[Allow and return data]
```

The diagram is a reference logic structure. An API may return different error codes according to its contract, but must distinguish token authentication errors from cases where a valid identity is not permitted to perform the action. Do not leak sensitive information about the resource when denying access.

### Example: Reading a Project in a Tenant

Suppose an access token has been verified and contains the following information per the contract:

```json
{
  "iss": "https://identity.example",
  "sub": "user-1842",
  "aud": "https://api.example/projects",
  "scope": "projects.read",
  "exp": 1893456000
}
```

The API can determine:

- Is the issuer a trusted provider?
- Does the audience match the project management API?
- Is the token still valid?
- Does the scope contain `projects.read`?
- Does `user-1842` belong to the tenant that owns `project-42`?
- Does the user have a relationship or permission allowing them to view that project?

If all token checks pass but the user does not belong to the project's tenant, the API still denies access. This is an example showing that scope allows reaching a function, while policy decides permission on the specific object.

## Designing Scopes with the Principle of Least Privilege

A good set of scopes needs to be clear enough for clients to request the right permissions and for APIs to enforce consistently, yet not overly fragmented to the point that governance becomes difficult. The following principles can be applied:

1. **Tie scopes to meaningful APIs and actions.** Scope names should describe an action or group of actions understood by the resource server, such as `reports.read`.
2. **Restrict by audience/resource.** Do not use a single access token that can call every API if the application only needs one API. Request tokens intended for specific resources when the provider supports it.
3. **Separate read and write permissions when risks differ.** For example, `documents.read` and `documents.write` allow the application to request only the operations needed.
4. **Do not grant administrative scopes by default.** Sensitive permissions such as delete, approve, or administer should have separate scopes, additional policies, and step-up authentication when appropriate.
5. **Restrict by client and grant.** Public clients, confidential clients, workloads, and user-facing applications may need different permissions.
6. **Do not embed per-user permissions into scope names unnecessarily.** Record-level, tenant, and relationship permissions should generally be decided by the API using policy data.
7. **Document semantics.** Clearly state which API understands each scope, which actions are allowed, how scopes can be combined, and when additional checks are still needed.
8. **Review and revoke permissions.** Remove unused scopes, limit token lifetimes, and revisit consent/authorization when permissions change.

### Incremental Authorization

An application does not necessarily have to ask for every scope on the very first login. With incremental authorization, the client can request additional scopes when the user actually uses a feature requiring new permissions. The provider may request additional consent. This approach helps clearly explain the purpose and avoids requesting overly broad permissions upfront.

For example, a calendar application initially only needs `openid profile`. When the user enables the event creation feature, the application then requests the API scope `calendar.events.write`. If the user declines, the application can still provide features that do not require that permission.

The client must handle cases where the user declines or the provider does not grant the additional scope. Do not repeatedly prompt to pressure the user or disable the user's choice to decline.

## Common Scope Design Mistakes

| Mistake | Consequence | Defense |
|---|---|---|
| Treating requested scopes as granted scopes | Client assumes it has permissions even when the provider restricted or partially denied them. | Read the token response or granted permission information per contract; API checks actual scopes. |
| Using one overly broad `admin` scope for many functions | A leaked token can expand the blast radius. | Split permissions by action and resource; restrict audience, lifetime, and client. |
| Assuming scope replaces roles or record-level permissions | Someone with the scope may access another tenant's/user's resources. | Check RBAC/ABAC/ReBAC and ownership at the API. |
| Not checking audience | A token with a matching scope name but issued for another API is still accepted. | Check audience/resource before processing permissions. |
| Using OIDC scopes as API permissions | Profile or email claims are mistaken for resource access permissions. | Separate OIDC scopes from API scopes and use the right token type in the right place. |
| Treating consent as final business authorization | The user agrees to share data, but the application bypasses resource policies. | Consent is one authorization input; the API still enforces policy on every request. |
| Not distinguishing user-delegated and client-only tokens | The API misattributes workload actions to a user or vice versa. | Check grant, subject, and client context according to the token profile. |
| Requesting overly broad scopes upfront | Users struggle to understand the purpose, increasing risk if the token is leaked. | Apply least privilege and incremental authorization. |

## Comprehensive Scenario

A project management application has features to read projects, update content, and approve budgets. The application needs to access the Projects API and the Finance API.

1. On initial login, the client requests `openid profile` to authenticate and display basic profile information.
2. When the user opens the project list, the client requests an access token intended for the Projects API with the `projects.read` scope.
3. When the user edits a project, the application requests an additional `projects.write` scope according to incremental authorization and provider consent policies.
4. The Projects API verifies the issuer, audience, expiration, and scope; then checks that the user belongs to the project's tenant and has the edit role/permission.
5. When the user opens the budget approval feature, the application requests the appropriate permission for the Finance API, such as `budgets.approve`. The Finance API checks its own audience, scope, amount limits, approver role, and separation-of-duties rules.
6. If a project token is mistakenly sent to the Finance API, the audience does not match so the Finance API rejects it. If a token has the `budgets.approve` scope but the user is not assigned approval rights for that specific budget, the API still rejects it.

This design separates three layers: authenticating the user with OIDC, granting access boundaries with OAuth scopes, and enforcing business permissions at each API. No layer replaces the other two on its own.

## Key Takeaways

- Scope is a permission request stated by the client; the authorization server decides the actual granted boundaries.
- OIDC scopes such as `openid`, `profile`, and `email` request authentication or user claims; API scopes describe permission to call resource server functions.
- Scope, audience/resource, consent, role, permission, and policy are related concepts, not identical ones.
- The API must verify the access token, issuer, audience, expiration, and status; then check scope along with business permissions on each resource.
- Least privilege, dedicated audiences, clearly meaningful scopes, and incremental authorization help reduce the blast radius when a token is compromised.
- A token with a matching scope can still be rejected if the subject lacks permission on the specific resource or the context does not satisfy policy.
