# Scope, Subject, and App-Only vs. Delegated User Tokens

A Resource Server (RS) is an API or service that protects resources and receives access tokens from clients. Before returning data or performing an operation, the RS must determine which API the token was issued for, which permissions were granted, and which subject the token represents. In OAuth 2.0 and OpenID Connect (OIDC), these questions are related but cannot be collapsed into one: scope describes the permission boundaries, subject describes the principal per the token profile, and token type defines the credential's intended purpose.

A common mistake is seeing a valid token and assuming it belongs to a user, or seeing a scope whose name resembles a feature and allowing access to every resource. A token may represent an application acting on its own (app-only) or an application acting on behalf of a user (delegated). The RS must distinguish these two cases according to the Authorization Server (AS) token contract, then combine permissions in the token with policies on the specific resource.

## 1. Distinguishing Token Purpose and Token Format

First, separate two concepts that are frequently confused:

- **Token purpose:** an access token is used to access a protected resource; an ID token provides OIDC authentication information to a client.
- **Token format:** a JWT is a structured token, typically signed; an opaque token is a string without directly readable information and must be checked via the AS or another trusted mechanism.

JWT and opaque are not two types of permissions. An access token can be either JWT or opaque. An ID token in OIDC is a JWT. Looking like a JWT is not enough to conclude a token is an access token, and decoding the payload does not prove the token is valid.

| Token | Primary Recipient | Purpose | How Should the RS Handle It? |
|---|---|---|---|
| Access token | Resource Server designated in audience/resource | Allows the client to call the API within granted permissions. | Verify the token against the API's profile and policy. |
| ID token | OIDC client/Relying Party | Proves authentication results and provides identity claims to the client. | Never accept an ID token as a bearer credential for business APIs. |
| Refresh token | OAuth client | Requests a new access token from the AS under allowed conditions. | Never accept a refresh token as an API-calling credential. |

An ID token normally has the login application's client_id as its audience. An access token has the API or resource server as its audience. If the RS accepts an ID token instead of an access token, the RS is confusing the recipient and purpose of the credential. A valid ID token for a client does not mean it was issued to call an API.

## 2. What Is Scope and What Does Scope Not Mean?

Scope is a permission string requested by a client and potentially granted by the AS in an access token. In OAuth, scope semantics are defined by the AS and resource server per the deployment contract; OAuth does not define a universal list of business scopes for all systems.

Example:

| Scope | Meaning That Might Be Defined by an API |
|---|---|
| reports.read | Read report features or resource groups per policy. |
| reports.export | Request report exports. |
| invoices.write | Create or update invoices within permitted bounds. |
| inventory.sync | Synchronize inventory data for authorized workloads. |

A client may request a set of scopes, but the AS can grant fewer, deny part of them, or require additional consent/governance policies. The RS must use the permissions actually present in the verified access token, not the list the client requested in an earlier step.

Scope **does not by itself prove**:

- That a specific user logged in or initiated the action.
- That the principal has permissions over every record in the API.
- That the client is allowed to access every tenant.
- That the user owns the resource.
- That a role or group claim sent by the client itself is trustworthy.

For example, an access token with scope reports.read may allow calling the read-reports endpoint, but the RS still must check whether the user or workload is authorized to read report R-42, which tenant it belongs to, and what relationship exists with that report. Checking only scope while skipping object-level permissions can expose the API to Broken Object Level Authorization (BOLA/IDOR).

Scopes usually represent API/feature-level permissions. Permissions on individual objects also depend on subject, actor, tenant, ownership, membership, resource state, and active policies.

## 3. Requested Scope vs. Granted Scope

In an authorization request, the client requests scopes matching the features it needs. The AS decides which scopes are granted based on client registration, grant, consent, and policy. The token endpoint returns the access token; the RS must read permissions from the token or introspection response per the agreed profile.

Example client request:

~~~text
scope=openid profile email reports.read reports.export
~~~

In this example, OIDC scopes such as openid, profile, and email serve authentication or profile claim requests. Scopes reports.read and reports.export are business scopes defined by the system. They have distinct meanings and should not be conflated.

The AS may grant only:

~~~text
scope=openid profile reports.read
~~~

In that case, the client must not assume it has reports.export or email. If the client attempts to call the export feature, the RS must deny it because the access token does not contain the required permission. The client may initiate an incremental authorization request if supported by the AS and policy, but must never self-elevate scopes at the API.

Scopes may be represented as a space-delimited string in an access token profile or introspection response. Some systems use other claims such as permissions, roles, or scp. The RS must follow the issuer's official format; never assume every field named roles is an OAuth scope.

## 4. App-Only Tokens and Delegated User Tokens

An access token may represent an application acting on its own or an application acting on behalf of a user. This is an essential distinction when the RS makes authorization decisions and writes audit logs.

### App-only: application acting on its own

The Client Credentials Grant is commonly used for confidential clients or workloads accessing APIs under the client's own identity. No user logs in during token issuance. Granted permissions are application permissions per AS configuration and policy.

Example: a nightly workload synchronizing inventory. The token proves that the workload is authorized to call the Inventory API with scope inventory.sync. The RS should log the workload as the actor; never fabricate a fake user ID to represent this operation.

### Delegated: application acting on behalf of a user

In the Authorization Code Flow or a delegation/token-exchange mechanism supported by the AS, the token can carry the context of an authenticated user with the client acting on that user's behalf. The RS must identify the subject as the user while recognizing the calling client/actor if the token profile provides that information.

Example: Alice logs into an invoice management app and views an invoice. The backend can call the Billing API using a delegated token. The RS must check Alice's permissions on the specific invoice and enforce active policies.

| Attribute | App-Only Token | Delegated User Token |
|---|---|---|
| Authenticated principal | Client/workload. | User within a delegation context. |
| Granted permissions | Application permissions. | Delegated permissions, often combining user and client permissions. |
| Human user | Not necessarily present; typically absent. | Has a user subject per the token profile. |
| Audit | Record workload/client as actor; user subject does not apply. | Record user as subject and client/service as actor if available. |
| Resource checks | App permissions plus resource/tenant policies. | Delegated permissions, user permissions, and resource policies. |

Grant name is a useful signal, yet the RS must not rely solely on a client-declared grant name. The RS needs to know the token profile committed by the issuer and validate the claims defined in that profile.

## 5. Interpreting sub, client_id, and actor

Claims such as sub, client_id, and actor can help the RS understand who or what component is represented. However, OAuth 2.0 core does not mandate a single universal representation for every access token. Semantics must be defined in the AS's token profile, such as the JWT access token profile or an organization-specific contract.

| Claim/Attribute | Question | Handling Notes |
|---|---|---|
| iss | Who issued the token? | Must match the configured trusted issuer. |
| aud | Which resource is the token for? | Must include the API receiving the request. |
| sub | Which subject does the token represent? | Can be a user or client/service principal depending on profile. Never assume it is always a human. |
| client_id | Which client requested or is bound to the token? | Identifies the calling application; does not replace the user subject. |
| act / actor context | Is an actor acting on behalf of the subject? | Interpret only when the issuer issues under a profile supporting that claim. |
| scope / scp | Which permissions were granted? | Use according to semantics agreed by the AS and API. |
| jti | What is the token identifier? | Can support auditing, anti-replay, or denylists if implemented by the system. |

In an app-only token, sub may be the client or service principal identifier. In a delegated token, sub may be the user while client_id identifies the application. Some profiles use an actor claim to represent the service acting on behalf of the subject. The RS must never assign arbitrary meaning based solely on claim names.

Never use client_id as user_id. Never accept X-User-Id, X-Actor, or similar headers sent arbitrarily by a client as proof of delegation. If the API needs to know the represented user, that information must come from a verified token or a trusted delegation mechanism.

## 6. JWT Access Tokens and Opaque Access Tokens

An RS may receive access tokens in two common forms:

| Characteristic | JWT Access Token | Opaque Access Token |
|---|---|---|
| Form | Structured token, typically header, payload, and signature. | String not directly interpretable. |
| Verification method | Verify signature, issuer, audience, expiration, and claims per profile. | Call introspection or a status verification mechanism provided by the AS. |
| Offline verification | Possible with public keys and appropriate policies. | Generally no; requires querying the AS or caching status per policy. |
| Immediate revocation | Not automatic; self-contained tokens can remain valid until exp without extra status checks. | AS can report inactive via introspection after revocation. |
| Primary risks | Decoding payload without verifying signature; accepting wrong issuer/audience/algorithm. | Bearer token leakage, insecure introspection, or overly long status caching. |

Token format does not tell whether a token is app-only or delegated. Both JWT and opaque tokens can be used across different authorization models. The RS must classify based on issuer, audience, token profile, and granted permissions.

### Verifying JWTs

If the RS receives a JWT access token, it must:

1. Accept only configured and permitted signing algorithms; never trust an algorithm self-selected by the token.
2. Fetch keys from the trusted issuer's JWKS endpoint, handling key rotation via kid and verified metadata.
3. Verify the signature; never merely Base64URL-decode the payload.
4. Verify that iss exactly matches the configured issuer.
5. Verify that aud contains the current resource server.
6. Check exp, nbf, and time conditions with small, controlled clock skew.
7. Check token type/profile, such as typ=at+jwt if the issuer commits to RFC 9068 JWT access tokens.
8. Read subject, client, and scope according to the agreed profile.
9. Enforce API policies before accessing data.

The typ=at+jwt claim is helpful when the issuer uses the JWT Profile for OAuth 2.0 Access Tokens; not every JWT access token in practice is required to carry this exact header. The RS must follow the agreed profile rather than enforcing an assumption incompatible with the issuer.

### Verifying Opaque Tokens via Introspection

For opaque tokens, the RS sends the token to the introspection endpoint over a secure connection and authenticates per configuration. The AS may return active, scope, client_id, sub, aud, exp, and other attributes per contract.

The RS must:

- Call only the trusted issuer's introspection endpoint.
- Authenticate the RS to the AS via the registered method.
- Protect the token in requests and never log the token.
- Verify active=true, audience/resource, expiration, scope, and subject/client per profile.
- Bound result cache durations to balance load and revocation freshness.

Never treat every introspection response as permission. active=true only states that the token is active according to the AS; the RS must still check audience, scope, and resource permissions.

## 7. Audience and Token Substitution

Audience binds an access token to the intended resource server. If a token is issued for API A, API B must reject it unless the token was explicitly issued for both by design and policy. If every API only verifies the signature and skips audience, one service's token can be misused at another service.

Example:

- Reports API has audience reports-api.
- Billing API has audience billing-api.
- A token intended for reports-api must not be accepted at billing-api merely because the same issuer signed it.

The RS must verify audience according to the exact rules of the token profile. If a token has multiple audiences, the API must verify that its own resource is in the granted list and that policy permits multi-audience tokens.

Never use an ID token to call an API because an ID token typically has the OIDC client, not the API, as its audience. Likewise, do not use an access token intended for the UserInfo endpoint at a business API if its audience/resource does not match.

## 8. From Scope to Resource Permission Decisions

An RS generally needs more steps than checking a scope string:

1. Verify that the access token is valid.
2. Determine app-only vs. delegated per the token profile.
3. Check the scope/permissions required for the endpoint.
4. Determine the actor and subject in the proper context.
5. Check tenant, ownership, membership, or relationship with the resource.
6. Check resource state and current policies.
7. Allow or deny and write audit logs.

Example: a token has scope documents.read and audience documents-api. A user requests to read document D-42. The API must verify whether the document belongs to a tenant the subject is permitted to access, whether the subject is the owner or a member of a shared group, and whether the document is in a readable state.

For app-only tokens, policy may permit a workload to read a constrained dataset, such as only records belonging to tenants assigned to that workload. Never allow a workload to access arbitrary tenants solely because the token carries scope documents.read.

With delegated tokens, the RS must combine scopes granted to the client with the user's current permissions. A user may be validly authenticated yet lack permission to modify a specific resource. A token does not override business rules or tenant boundaries.

## 9. Scope, Role, and Group Are Not the Same

Scope, role, and group often appear together in tokens but serve distinct roles:

| Concept | Typical Meaning | Who Defines It? |
|---|---|---|
| Scope | Permissions requested by/granted to a client to call API resources or features. | AS and Resource Server per contract. |
| Role | Business role or aggregated permissions in a system. | Application, organization, or authorization management system. |
| Group | Collection of users or workloads by organization/function. | Identity provider or directory system. |

A scope named admin does not automatically prove a principal is an administrator in every context. A roles claim might represent client roles, user roles, or roles within a specific application. The RS must know the issuer, namespace, subject, and mapping rules before using it.

Do not map groups directly to access permissions without checking tenant and resource. Membership can change, claims can become stale, and a token may have been issued before the user was removed from the group.

## 10. Handling Authentication and Permission Errors

An RS must distinguish invalid credentials from valid credentials with insufficient permissions:

| Situation | Common Response | Meaning |
|---|---|---|
| Missing access token or invalid/expired token | 401 Unauthorized | Client must acquire a valid credential or re-authenticate. |
| Token has wrong issuer, audience, signature, or token type | 401 Unauthorized | Credential is not accepted at this API. |
| Token is valid but lacks required scope | 403 Forbidden; may include insufficient_scope per Bearer Token Usage. | Token is recognized but lacks required functional permission. |
| Scope suffices but subject lacks permission on the resource | 403 or 404 per resource-concealment policy. | Object-level policy denied access. |
| Token is revoked or introspection reports inactive | 401 Unauthorized | Token is no longer accepted. |

Do not disclose sensitive details such as whether a resource exists, which tenant owns data, or internal policy reasons if that information aids enumeration. Internal logs may capture more detailed reason codes, but access to logs must be restricted.

## 11. Token Revocation and Permission Freshness

Access tokens are time-bounded credentials. When consent is revoked, a workload is disabled, or a user's permissions are removed, the RS needs to know how fast those state changes take effect.

- Opaque tokens can generally be checked via introspection; cached results need an appropriate TTL.
- Self-contained JWT access tokens may continue to be accepted until exp if the RS checks only signatures and does not query revocation state.
- Short token lifetimes reduce the window of exposure but do not completely replace revocation.
- For sensitive operations, the RS can check current account, session, or permission state from an authoritative source.
- Denylists by jti or event invalidation mechanisms can support rapid revocation if designed and operated consistently.

Do not rely indefinitely on cached scopes or stale role claims as the final decision. When a system requires immediate revocation, explicitly design event propagation and behavior when the AS/introspection endpoint is unavailable.

## 12. Protecting Access Tokens in Transit and Storage

Access tokens are typically bearer credentials: whoever holds the token can use it within its allowed scope. Both RS and client must:

- Transmit tokens in the Authorization: Bearer header over TLS.
- Never put tokens in query strings, URLs, filenames, or logs.
- Never write full tokens into exceptions, traces, analytics, or crash reports.
- Never send tokens to hosts/resources outside the intended audience.
- Restrict tokens to necessary scopes and resources.
- Use appropriate lifetimes, protect caches, and delete tokens when no longer needed.
- Avoid sharing the same access token across workloads with different trust boundaries.

The RS should return WWW-Authenticate as appropriate per Bearer Token Usage, without placing tokens or sensitive data in error messages. Intermediary systems like gateways, proxies, and tracing agents must also be configured to mask bearer tokens.

## 13. End-to-End Example: Invoice Management API

A system has a Billing API and two clients:

- nightly-billing-worker runs an automated reconciliation job using Client Credentials and receives an app-only token with audience billing-api and scopes invoices.read and invoices.reconcile.
- web-portal lets Alice sign in with OIDC and calls the Billing API on Alice's behalf with a delegated access token having audience billing-api and scope invoices.read.

When the worker calls the API, the RS verifies the token and identifies the client/workload. Policy permits the worker to read invoices only for configured tenants. Audit logs record nightly-billing-worker as the actor and do not assign a user ID.

When Alice calls the API, the RS verifies the access token and identifies Alice as the subject and web-portal as the client per the token profile. The RS verifies whether Alice is permitted to view the specific invoice, whether the invoice belongs to her tenant, and whether active policy allows it. Scope invoices.read is a necessary condition but does not replace these checks.

If web-portal sends an ID token instead of an access token, the Billing API rejects it for wrong purpose/audience. If the worker sends an app-only token while injecting an X-User-Id: Alice header, the RS ignores that header because there is no delegation proof. Both clients can call the same endpoint, yet the RS must preserve the proper actor/subject context and enforce separate policies.

## 14. Common Implementation Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Using an ID token as an access token | Confused audience and credential purpose. | Accept only access tokens issued for the API. |
| Decoding a JWT without verifying signature | Forged tokens can be accepted. | Verify signature, issuer, audience, lifetime, and profile. |
| Skipping audience check | Another API's token can be accepted at the RS. | Bind tokens to the specific resource server. |
| Assuming sub is always a user | App-only tokens may be misrecorded as human identities. | Interpret sub per token profile and check client/actor. |
| Using client_id as user_id | Inaccurate audits and potential bypass of user permissions. | Separate workload actor from human subject. |
| Treating scope as permission over all objects | Leads to BOLA/IDOR or cross-tenant access. | Check ownership, membership, tenant, and resource policies. |
| Confusing scope with role/group | Contextually wrong permission mapping. | Explicitly define namespaces and claim sources. |
| Trusting client-sent user/role headers | Clients can spoof identity or permissions. | Use only verified tokens/identity assertions. |
| Caching token status or permissions too long | Revoked tokens/roles remain accepted. | Use appropriate TTLs, introspection, or live policy checks. |
| Sharing one token across unrelated APIs | Increases leak blast radius and causes audience confusion. | Issue tokens per resource/audience with least privilege. |

## 15. Resource Server Checklist

Before deploying an API to production, verify:

- Only access tokens are accepted; ID tokens and refresh tokens are rejected on business endpoints.
- Trusted issuers and key fetching/rotation or introspection endpoints are defined.
- Signature or active status, issuer, audience, lifetime, and token profile are verified.
- App-only vs. delegated tokens are distinguished per the agreed token profile.
- Never assume sub is always a user; verify client_id/actor when required.
- Accept only scopes/permissions defined for the API and endpoint.
- Check per-resource permissions, tenant, ownership, and membership.
- Handle token revocation and role/permission freshness within target timeframes.
- Distinguish 401 from 403 and do not expose sensitive data in errors.
- Mask bearer tokens from logs, traces, proxies, and monitoring systems.
- Audit actor, subject, client, resource, and authorization decisions without storing credentials.
- Test wrong-audience tokens, wrong-issuer tokens, invalid signatures, expired tokens, missing scopes, and cross-tenant access.

## 16. Key Principles to Remember

1. Access tokens are for Resource Servers; ID tokens are for OIDC clients; refresh tokens are used only at the token endpoint under AS rules.
2. JWT and opaque are token formats; they do not indicate whether a token represents an app or a user.
3. Scope describes granted permissions per the AS/API contract; scope does not prove ownership or access to all resources.
4. Client Credentials typically yield app-only tokens; delegated tokens carry user and client/actor context per the profile.
5. sub can represent a user or a service principal; always interpret it per the issuer's token profile.
6. client_id identifies an application and does not replace a human subject.
7. The RS must verify issuer, audience, signature/introspection, expiration, token type, and scope before processing requests.
8. After token checks, the RS must still verify tenant, ownership, membership, and resource policies.
9. Role, group, and scope have distinct semantics; never map among them arbitrarily.
10. Design revocation, caching, and auditing so revoked permissions cannot continue to be used beyond an acceptable window.

A secure Resource Server must clearly answer three questions for every request: which API was this token issued for, which permissions were granted, and which subject/actor is performing the action. By properly distinguishing app-only from delegated, access tokens from ID tokens, and scopes from object-level permissions, an API can enforce accurate authorization without spoofing user identities or unintentionally widening privileges.
