# Delegated Permissions and Application-Only Permissions

An API can be called on behalf of a signed-in user or by an autonomously operating application/workload. These two cases create **two distinct authorization contexts**. With delegated permissions (delegated access), the client acts within the scope granted by the user and permitted by organizational policy. With application-only permissions (application-only access), the client acts under the identity and permissions assigned to the application itself, with no end user serving as the subject of the request.

OAuth 2.0 supports both models, but does not mandate a single claim name or token format for delegated permissions and application permissions. An Authorization Server (AS) may represent permissions using `scope`, `roles`, custom claims, or introspection mechanisms. A Resource Server (RS) must understand the token profile and permission contract configured for the issuer, and validate the token before deciding on any action. Never treat every access token as a user token or every token containing a scope as a delegated token.

This topic falls within general OAuth 2.0/OpenID Connect (OIDC) security, applicable to web servers, SPAs, native apps, APIs, microservices, and workloads. OAuth 2.0 handles authorization; OIDC adds user authentication for clients. The content does not depend on Java, Spring, or any specific framework.

## 1. Two Authorization Models

### 1.1. Delegated Permissions

In delegated access, an end user signs in and authorizes a client to perform certain operations on their behalf. The client receives an access token whose scope is bounded by what the user/AS approved and organizational policy.

Examples:

- A user opens a task management application and allows it to read their project list.
- An employee uses a finance portal to view invoices they are authorized to access.
- A mobile application sends a profile update request within the scope granted by the user.
- A backend service processes a task at the user's request and needs to call a downstream API within the same delegation context.

The client must not expand the user's permissions on its own. Even if a token has the `documents.read` scope, the RS still needs to check whether the user is permitted to read that specific document, whether the document belongs to their tenant, and whether the resource state permits access.

### 1.2. Application-Only Permissions

In application-only access, the application/workload authenticates directly with the AS and calls APIs using permissions granted to the client itself. There is no end user signed in or granting permission per request. A common example is the OAuth Client Credentials Grant.

Examples:

- A nightly background job exporting approved reports.
- A scheduled data synchronization service between two systems.
- A workload monitoring resource health and sending alerts.
- A backend processing a work queue not tied to an active user session.

Application-only does not mean the application has unrestricted permissions. The AS must assign least-privilege permissions to the client; the RS must accurately identify the workload and constrain the data, actions, tenants, times, or environments the workload is permitted to access.

### 1.3. Quick Comparison

| Criterion | Delegated access | Application-only access |
| --- | --- | --- |
| Primary principal | End user within client context. | Client/workload/service principal. |
| Is user present? | Typically present at authorization time; later requests may run via issued session/token. | No end user required per request. |
| How permissions are granted | User and/or administrator approves client-requested permissions per AS policy. | Permissions pre-assigned to the client, typically approved by an admin or workload governance process. |
| Common grants | Authorization Code, Device Authorization; may involve token exchange/OBO depending on implementation. | Client Credentials or equivalent workload identity mechanism. |
| Identity in token | Typically includes user and client context; exact claims depend on AS. | Represents the application/workload; no end-user subject in the user sense. |
| Permission scope | Bounded by user permissions, client permissions, consent, and policy. | Bounded by permissions assigned to the application and RS policy. |
| Suitable scenarios | Actions performed on behalf of a specific user. | Background tasks or service-to-service calls without an end user. |
| Prominent risks | Client accessing beyond user scope; confusing user with client. | Compromised workload credentials can enable broad access; overly broad app-only permissions. |

The terms "delegated permission" and "application permission" are used by many identity platforms. This is a common classification in product ecosystems; OAuth Core does not require every AS to use those exact names or represent permissions with the same claim types.

## 2. How Does Delegated Access Work?

A common flow is the Authorization Code Flow with PKCE. The client directs the user to the AS, the user authenticates and approves permissions, and the client exchanges the authorization code for tokens. With OIDC, the request includes the `openid` scope and the client receives an ID token if issued by the OP.

```mermaid
sequenceDiagram
    actor U as User
    participant C as Client
    participant AS as Authorization Server / OP
    participant RS as Resource Server

    U->>C: Opens feature requiring API access
    C->>AS: Authorization request + scope + PKCE challenge
    AS->>U: Authenticates and shows consent if needed
    U->>AS: Approves permissions
    AS-->>C: Authorization code via redirect
    C->>AS: Exchanges code + PKCE verifier
    AS-->>C: Access token (and ID token if OIDC)
    C->>RS: API request with access token
    RS->>RS: Validates token and user/client permissions
    RS-->>C: Result per resource policy
```

In a delegated flow, the access token can carry granted scopes and user identity per the AS profile. The client ID identifies the application calling the API. The RS needs to evaluate both the user and the client if policy requires: a user may be allowed to act directly while not wanting or not being allowed to authorize a specific client; conversely, a client may not have organizational approval for that permission.

### 2.1. User and Client Jointly Bound Permissions

A useful mental model is that delegated permissions are bounded by the intersection of multiple conditions:

```text
Effective permission = user permissions
                     ∩ permissions client is allowed to request
                     ∩ permissions approved by user/administrator
                     ∩ Authorization Server policy
                     ∩ current Resource Server policy
```

This is a conceptual model, not a mandatory token formula in OAuth. An AS may compute part of this intersection at token issuance, during introspection, or inside a policy engine. The RS remains responsible for enforcing permissions on the actual resource.

### 2.2. Delegated Token Example

An access token might contain illustrative information such as:

```json
{
  "iss": "https://identity.example.com",
  "sub": "user-481",
  "aud": "documents-api",
  "client_id": "project-portal",
  "scope": "documents.read documents.update",
  "exp": 1796400000
}
```

This is only an example payload, not a mandatory schema for every AS. Here `sub` represents the user per the chosen profile; `client_id` identifies the client; `scope` represents granted API permissions. The RS must validate signature/active status, issuer, audience, expiration, and token profile before trusting the claims.

A token containing `documents.read` does not by itself prove the user can read every document. The RS needs to check ownership, membership, tenant, classification, and policy for the requested document.

## 3. How Does Application-Only Access Work?

With the Client Credentials Grant, a confidential client authenticates to the AS using a registered method, such as `private_key_jwt`, mTLS, or a client secret per policy. The AS verifies the client, grant, and assigned permissions, then issues an access token to the workload.

```mermaid
sequenceDiagram
    participant W as Workload / Client
    participant AS as Authorization Server
    participant RS as Resource Server

    W->>AS: Token request: client_credentials + scope/resource
    AS->>AS: Authenticates client and checks assigned permissions
    AS-->>W: Application-only access token
    W->>RS: API request with access token
    RS->>RS: Validates token and workload policy
    RS-->>W: Result per application permissions
```

In this model, the token represents the workload/client. The RS should not synthesize a fake user or treat `client_id` as an end-user `sub`. How claims are represented depends on the AS; some profiles use `client_id`, `azp`, `appid`, `sub`, `roles`, or custom claims. Do not infer from claim names alone; rely on metadata, issuer documentation, and trusted client configuration.

### 3.1. Application-Only Token Example

An application-only token might be conceptually represented as:

```json
{
  "iss": "https://identity.example.com",
  "aud": "reporting-api",
  "client_id": "nightly-exporter",
  "roles": ["reports.export"],
  "exp": 1796400000
}
```

Some AS implementations use the `roles` claim or app roles to represent application permissions; others use `scope`, custom claims, or introspection responses. OAuth neither requires application permissions to reside in `roles` nor guarantees every application-only token omits a `sub` claim. The RS must understand the specific token profile and explicitly identify the principal as a workload.

### 3.2. No User Does Not Mean No Audit

With application-only access, audit logs must record which workload/client performed the action, rather than inventing a dummy user. Record client/workload identity, audience, action, resource, tenant, correlation ID, and policy version to the extent needed. If a task originated from an earlier user request, the system can separately log the initiating actor and executing workload per internal audit design, without turning client-supplied fields into verified identity.

## 4. Scope, Delegated Permissions, and Application Permissions

Scope is how OAuth commonly represents the permission boundary requested by or granted to a client. However, a scope name does not by itself indicate whether it is a delegated or application-only permission. Meaning depends on the AS, resource server, and client registration.

| Term | General meaning | Example |
| --- | --- | --- |
| OAuth scope | String identifying a permission scope for a resource/API. | `documents.read`, `orders.write`. |
| Delegated permission | Permission for a client to act on behalf of a user within granted limits. | Application reads documents the user can access. |
| Application permission | Permission assigned to a client/workload to execute tasks on its own. | Background job exports approved reports. |
| App role/application role | How some platforms represent permissions or roles assigned to an application. | `reports.export`. |
| Consent | Decision approving permissions requested by a client per AS policy. | User approves `profile.read`; admin approves organizational permissions. |

Never assume `scope` is always delegated and `roles` is always application-only across all systems. Those are common conventions on certain platforms, not universal OAuth rules. Check issuer documentation and actual token samples in test environments.

### 4.1. Delegated Permissions Often Need Action-Based Scopes

Delegated scopes should clearly express the types of actions the client is authorized to request. Avoid overly broad scopes such as `all`, `admin`, or `full_access` unless there is a special justification and strict controls. Separate read, update, delete, share, and administrative permissions when business boundaries require them.

### 4.2. Application Permissions Need Workload-Level Constraints

Application-only permissions are often powerful because they are not constrained by a specific user's permissions. A background job can run continuously and access broad datasets. Therefore:

- Create separate clients per workload or trust boundary.
- Grant only necessary actions/resources.
- Restrict tenants, projects, data classifications, and environments.
- Use workload identity, `private_key_jwt`, or mTLS where appropriate; protect client secrets if used.
- Assign an owner, review schedule, and revocation process.
- Do not reuse one system-wide administrative client for all background jobs.

## 5. Consent and Permission Approval

Consent is the decision to allow a client to access specific data or perform specific actions per AS policy. How it is displayed and who can approve depends on the organization, client type, permission sensitivity, and identity platform.

### 5.1. User Consent

With delegated access, users may be asked to approve scopes the client wants to use. Consent should show:

- Registered application/client name and trusted publisher/owner if available.
- Data or actions requested.
- Why the application needs the permissions and which features depend on them.
- Duration or how to revoke consent if supported by the AS.
- User scope: personal data, account, or permitted resources.

Do not use vague phrasing like "allow access to everything" when the actual permission is reading a profile. Do not request unnecessary scopes just in case they might be used in the future.

### 5.2. Admin Consent

Application-only permissions are typically granted via an administrator or organizational approval workflow because the permissions may allow the workload to access data for many users without them signing in. Some platforms also require admin consent for sensitive delegated permissions.

Admin consent is not a blank check. A process is needed:

1. The client owner describes the purpose, API, scopes/roles, data, and usage duration.
2. Security/data owners assess sensitivity, scope, and risk.
3. An authorized administrator approves the exact scoped permissions.
4. The AS records the grant/consent and the client receives tokens only for granted permissions.
5. The organization periodically reviews permissions, revokes unneeded ones, and audits usage.

### 5.3. Consent Does Not Replace API Authorization

Consent allows a client to request tokens within the approved scope. It does not mean every client request is permitted. The RS must still verify tokens, scopes/roles, principal, tenant, ownership, and current business policies.

## 6. The Same API Can Support Both Models

A reporting API might be called by users via a web portal and by background jobs. The API needs to identify the principal type accurately to apply different policies.

| Request | Principal | Permissions to check | Example decision |
| --- | --- | --- | --- |
| User views personal report | User + client | Delegated scope, user's report read access, tenant/ownership. | Return only reports belonging to the user or groups they can view. |
| Manager views team reports | User + client | Scope, manager role, group relationship, and data policy. | Return only reports for teams assigned to that manager. |
| Background job exports aggregate reports | Workload/client | Application permission, tenant/resource allowlist, schedule, and job purpose. | Export only tenants assigned to the workload. |
| Profile sync service | Workload/client | Narrow read/write permissions, permitted data sources, and sync rules. | Do not access unrelated admin APIs. |

Do not rely solely on endpoints or client names to distinguish them. The RS must validate tokens and identify the principal per the issuer profile. A client may hold multiple grants; if the same client is allowed both delegated and application-only access, the RS needs clear policies to prevent confusion or privilege escalation.

## 7. Authorization Rules at the Resource Server

The RS should apply these steps to each request:

1. Validate the access token: signature/active status, `iss`, `aud`, expiration, token type, and sender constraint if present.
2. Determine the principal type per the registered profile: user-delegated or workload/application-only.
3. Identify the client ID and target resource/audience of the token.
4. Check whether granted scopes/roles/permissions allow the action type.
5. For delegated: check user permissions on the resource, tenant, ownership, relationships, and state.
6. For application-only: check which resource types, tenants, datasets, and actions the workload is permitted to access.
7. Apply current policies; deny if required information is missing or principal cannot be determined.
8. Log audit events with the exact actor: user and client for delegated; workload/client for application-only.

```mermaid
flowchart TD
    A[API receives access token] --> B[Validate issuer, audience, signature, expiration, status]
    B --> C{Valid token?}
    C -- No --> X[401: reject token]
    C -- Yes --> D[Identify principal per token profile]
    D --> E{Delegated or application-only?}
    E -- Delegated --> F[Check scope and client]
    F --> G[Check user permissions, tenant, ownership, resource policy]
    E -- Application-only --> H[Check app permission/workload identity]
    H --> I[Check tenant, resource allowlist, job policy]
    G --> J{Policy allows?}
    I --> J
    J -- No --> Y[403 or concealing response per policy]
    J -- Yes --> K[Execute action and audit actor]
```

### 7.1. Do Not Turn Application-Only Permissions into Every User's Permissions

If a workload holds `reports.export`, end users do not automatically inherit that permission. A client must not accept a user request and forward it with an app-only token as if the workload's permissions belonged to the user. If a business flow requires a service to perform a user-initiated task, design clear boundaries: verify the user, check that they are allowed to request the task, then have the workload execute only the delegated portion and record both the initiating actor and executing workload.

### 7.2. Do Not Turn Delegated Permissions into Application-Only

Conversely, if an API requires a user to hold permissions on a resource, do not accept an app-only token merely because it has a similar scope or role. An application-only token does not carry specific user rights. The RS needs to deny the request or apply a separate business flow explicitly approved for workloads.

## 8. Example: Reading Documents and Exporting Data

An organization operates `documents-api` and two clients:

- `employee-portal`: web application for employees to read documents shared with them.
- `nightly-archive`: scheduled workload to archive an approved set of documents.

### 8.1. Delegated Request

User An signs into `employee-portal`. The client receives a delegated token with the `documents.read` scope. When An requests `GET /documents/D-100`, the API checks:

- Token is issued by a trusted issuer, audience is `documents-api`, and token is valid.
- Token is identified as delegated for client `employee-portal`.
- Scope includes `documents.read`.
- An is a member of the tenant owning document D-100 or has been shared the document.
- Data classification policy allows An to read the document.

If the token is valid but An has no relationship with D-100, the API denies per policy. Scope does not bypass ownership checks.

### 8.2. Application-Only Request

The `nightly-archive` job uses Client Credentials to obtain a token with the `documents.archive` application permission. When calling the API, the RS checks:

- Token is valid and audience is `documents-api`.
- Principal is workload `nightly-archive`, not An.
- Application permission allows archiving.
- Document is within the dataset assigned to the job.
- Document is in an archivable state and the job is running within its approved window.

The job must not use `documents.archive` to read arbitrary documents or modify user profiles if those permissions were not assigned. A workload may have broader permissions than a single user, but its scope must be defined, reviewed, and audited.

## 9. Calling Downstream APIs and On-Behalf-Of / Token Exchange

A backend may receive a user request and then need to call a second API. There are two distinct design options:

- **Delegated downstream call:** the backend needs to preserve user context and call the next API only within the permissions the user granted. Token exchange per RFC 8693 or an AS/identity platform's On-Behalf-Of (OBO) mechanism can be used.
- **Application-only downstream call:** the backend calls the API using its own workload identity for a task authorized for the workload, without claiming the downstream request is a user's delegated permission.

OBO is a common name on some platforms, not a single grant type supported identically by every AS. Token exchange may use `subject_token` and `actor_token` per supported profiles. Review AS documentation, target audience/resource, and how permissions are constrained.

### 9.1. Do Not Forward Access Tokens with the Wrong Audience

An access token intended for API A is not automatically usable at API B. A backend should not forward a token to another API if the audience is not for that API. Request a token for the target resource via an AS-supported mechanism while preserving delegated or application-only context by design.

### 9.2. Distinguishing Actor and Subject

In some token exchanges, the token may represent both the original subject and the acting actor. This is useful information for auditing service call chains. The RS must understand claim semantics per the AS profile, and never guess the meaning of `sub`, `act`, `azp`, or similar claims if undefined. Logs should store an appropriate actor chain/reference without storing raw tokens.

## 10. Multi-Tenant Systems and Application Permissions

In multi-tenant systems, application-only permissions can allow a workload to access data across multiple tenants. Avoid assuming that permissions granted at the application level mean every tenant has consented or all data is within the job's scope.

Controls:

- Identify tenants authorized to use the client and API.
- Maintain a separately managed allowlist or workload-to-tenant mapping.
- Separate clients by customer/tenant if trust boundaries require it.
- Bind each job to a specific purpose, dataset, and execution window.
- Do not trust client-supplied `tenant_id`; verify it against policies or registered relationships.
- Log audits by client, tenant, resource, and action.
- Maintain a process to revoke permissions when tenant contracts/authorizations end.

With delegated access, tenant context usually must be checked alongside user identity and current membership. Token claims about tenants can be snapshots; if membership changes are sensitive, the RS needs appropriate refresh or state-checking mechanisms.

## 11. Permission Lifecycle, Revocation, and Already-Issued Tokens

Consent or application permissions can be revoked when a user changes their mind, an administrator updates policy, a workload retires, or credentials are compromised. However, already-issued tokens may continue to be accepted until `exp` if the RS only validates JWTs locally without checking state.

Lifecycle management should consider:

- Revoking delegated consent/grants and associated refresh tokens.
- Revoking application permissions or disabling the client/workload.
- Rotating/revoking client credentials upon compromise.
- Introspection, denylists, or token state checks if rapid access token blocking is needed.
- Access token lifetimes aligned with risk level.
- Permission caches and propagation delays to gateways/services.
- Auditing grants, usage, reviews, and revocations.

Do not assume deleting consent immediately invalidates all issued access tokens. Explicitly define the maximum window during which old tokens remain accepted and the mechanism the RS uses to detect revoked permissions.

## 12. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating every access token as a user token | Workloads may be wrongly assigned user permissions or vice versa. | Identify principal type per token profile and registered grant. |
| Treating application-only as system-wide permissions | A compromised workload credential can access excessive data. | Least privilege, tenant/resource allowlists, and client separation. |
| Treating delegated scope as permission over all resources | Bypasses ownership, tenant, and business policies. | Check user permissions on each resource/action. |
| Using app-only tokens in place of user permissions | Users can trigger workload permissions broader than their own. | Verify user before delegating work; record actor and workload clearly. |
| Using delegated tokens for unattended background tasks | Jobs depend on user sessions, consent, or personal refresh tokens. | Use workload identity/application-only when tasks truly belong to a service. |
| Assuming `scope` is always delegated, `roles` is always application-only | Misinterprets tokens from a different issuer. | Follow AS documentation and configured token profiles. |
| Assuming OAuth defines admin consent | Design depends on provider-specific terminology. | Treat consent/admin approval as AS/organizational policy; document deployment workflow. |
| Sharing one client ID/credential across all workloads | Hard to scope and revoke when one service is compromised. | Separate clients by workload and environment. |
| Forwarding API A's token to API B | Wrong-audience token may leak or be rejected. | Request tokens with the right audience via supported token exchange/OBO. |
| Failing to record actors in service chains | Hard to investigate who initiated actions and which workload executed them. | Audit user actor and workload actor in trusted context. |
| Skipping periodic application permission reviews | Old permissions persist even when jobs no longer need them. | Owners, expiry/review dates, and revocation processes. |
| Trusting client-sent tenant IDs | Enables cross-tenant access. | Verify tenant relationships on the server. |
| Assuming revoking consent invalidates tokens instantly | RS may still accept old JWTs until expiration. | Short token lifetimes, introspection/state checks, or denylists when needed. |

## 13. Delegated and Application-Only Test Matrix

Tests must prove the RS does not confuse the two principal types and does not let one model inherit the other's permissions.

| # | Token/context | Request | Expected result |
| --- | --- | --- | --- |
| 1 | Valid delegated token, `documents.read` scope | User reads a document shared with them | Allow if resource policy passes. |
| 2 | Valid delegated token, `documents.read` scope | User reads another tenant's document | Deny per tenant/ownership. |
| 3 | Delegated token missing `documents.write` | User updates a document | Deny due to insufficient scope. |
| 4 | Valid delegated token | User requests an action forbidden by business policy | Deny even though scope is present. |
| 5 | Valid application-only token, `reports.export` permission | Workload exports assigned report set | Allow if workload policy passes. |
| 6 | Valid application-only token | Workload accesses tenant outside allowlist | Deny. |
| 7 | Application-only token | Endpoint requiring the user to be the owner | Deny or route to dedicated flow; do not assume workload is a user. |
| 8 | Delegated token | Endpoint restricted to scheduled workloads | Deny due to inappropriate principal type. |
| 9 | Wrong audience token | Any request | Reject at token validation step. |
| 10 | `roles` claim present, profile unconfigured | Request requiring app permission | Do not implicitly trust claim; deny or handle per defined profile. |
| 11 | Tenant membership just revoked, old token unexpired | User accesses sensitive data | Behavior follows freshness/revocation policy; does not exceed defined acceptance window. |
| 12 | Workload credential revoked | Workload requests new token | AS denies; RS handles old tokens per state/lifetime mechanism. |
| 13 | Backend calls API B with token for API A audience | Downstream request | API B rejects; backend must request token with right audience. |
| 14 | Token exchange with actor and subject | Downstream API receives request | Audit distinguishes actor/subject per supported profile. |
| 15 | Consent/application permission revoked | Previously issued token is reused | Outcome matches published and tested revocation/expiry mechanism. |

### 13.1. Least-Privilege Testing

For each client, list its APIs, scopes/roles, tenants, principal types, owners, and purposes. Attempt to call APIs outside that list to verify permissions do not expand. Test both allow and deny, and both gateway requests and authorized service-to-service paths.

## 14. Design and Operations Checklist

**Model Classification**

- [ ] Determine whether requests execute on behalf of a user or under a workload identity.
- [ ] Select the appropriate grant: Authorization Code/Device Flow for users; Client Credentials or workload identity for service tasks.
- [ ] Do not use Client Credentials to impersonate users.
- [ ] Do not use delegated tokens for background jobs unless the job truly requires user permissions.
- [ ] Identify claims/profiles the AS uses to represent principals and permissions.

**Permission Granting and Consent**

- [ ] Request only necessary scopes/permissions.
- [ ] Consent clearly displays the client, data, actions, and purpose.
- [ ] Application permissions are reviewed by authorized owners/security/admins.
- [ ] Maintain an inventory of clients, owners, APIs, permissions, tenants, and review deadlines.
- [ ] Separate clients/credentials by workload and environment.

**Resource Server**

- [ ] Validate signature/active status, issuer, audience, expiration, and token type.
- [ ] Distinguish user principals from application/workload principals.
- [ ] Do not assume `scope`/`roles` share identical semantics across issuers.
- [ ] For delegated access, check user permissions, tenant, ownership, and resource policies.
- [ ] For application-only access, check workload, resource allowlist, tenant, and action.
- [ ] Do not use app-only permissions to bypass user ownership requirements.
- [ ] Do not trust client-asserted tenants/roles/identities.
- [ ] Audit exact actors and workloads without storing raw tokens.

**Downstream, Lifecycle, and Revocation**

- [ ] Tokens sent to APIs have the exact right audience/resource.
- [ ] Token exchange/OBO is used only per AS-supported profiles.
- [ ] Maintain revocation workflows for delegated consents/grants and application permissions.
- [ ] Maintain rotation/revocation for workload credentials.
- [ ] Evaluate stale access tokens post-revocation; define introspection/denylist/lifetime controls.
- [ ] Periodically review permissions and revoke unneeded access.
- [ ] Test both delegated and application-only flows, including principal type confusion and cross-tenant access.

Delegated access lets a client act within the context of user-granted permissions; application-only access lets a workload act under its own client-assigned permissions. Both models must be clearly identified from the token profile and re-evaluated at the Resource Server. Choose grants based on the principal actually performing the work, grant least privilege, review consents/application permissions, enforce tenant and resource checks on the server, and maintain auditing and revocation workflows for both users and workloads.