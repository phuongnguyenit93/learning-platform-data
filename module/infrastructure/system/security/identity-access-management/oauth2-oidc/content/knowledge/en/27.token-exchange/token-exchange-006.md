# On-Behalf-Of Under the Provider's Contract

## Lesson Objectives

After this lesson, learners will be able to describe the On-behalf-of (OBO) delegation pattern when a middle-tier service calls another API on behalf of a user; distinguish the OBO pattern from the standardized OAuth 2.0 Token Exchange protocol in RFC 8693; accurately read an authorization server's OBO contract; verify incoming tokens, audience, scope, consent, and client identity; and safely handle downstream tokens, caching, claims challenges, and token exchange errors.

This lesson belongs to the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module. The module helps distinguish OAuth 2.0 for authorization from OpenID Connect (OIDC) for authentication, and covers authorization code, PKCE, scope, access tokens and ID tokens, token verification, session management, consent, refresh and revocation, and defense against attacks for web, mobile, and service applications. The content applies at the general protocol and security architecture level; omit content specific only to Java, Spring, or Spring Security.

## What Problem Does On-Behalf-Of Solve?

In a multi-service architecture, an application may receive a request from a user and then need to call a downstream API to complete the work. For instance, an employee portal receives a request to view a report and then calls an invoicing service and a storage service.

If the middle-tier service calls the downstream API using its own application identity, the downstream API only knows which application is calling. It may not know which user initiated the action and cannot fully enforce the user's delegated permissions. Conversely, if the service forwards the original access token received for the first API unchanged, that token typically has an audience intended for the first API, not the downstream API.

The **On-behalf-of (OBO)** pattern allows the middle-tier service to ask the authorization server to issue a new access token to call the downstream API on behalf of the authenticated subject. The new token represents the user's delegated permissions in the context of the middle-tier client/service and is issued for the target resource server.

General model:

```text
User
   |
   | Access token intended for API A
   v
API A / middle tier
   |
   | Token exchange per provider's OBO contract
   v
Authorization Server
   |
   | New access token, audience intended for API B
   v
API B / downstream service
```

API A does not send the user's password to API B and does not mint tokens itself. API A authenticates itself with the authorization server, presents the incoming token as proof of the user context, and requests a new token for the configured permissions and resource.

## OBO Is an Authorization Pattern; Exact Exchange Mechanics Depend on the Provider

The name **On-behalf-of** describes the authorization semantics: a client/service calls a resource on behalf of another subject. There is no single set of HTTP parameters used by all authorization servers for every OBO implementation.

Some providers implement OBO using proprietary extensions—for example, an `assertion` parameter, a dedicated grant type, or a field explicitly indicating `on_behalf_of`. Other systems support OAuth 2.0 Token Exchange under RFC 8693, where the incoming token is represented by `subject_token`, optionally accompanied by `actor_token`, and the client requests a new token for the target resource.

Therefore, you must read the contract of the exact provider and tenant/environment in use. The contract must specify:

- What type the incoming token must be and which API its audience must target.
- Whether the middle-tier client authenticates via shared secret, private key assertion, mTLS, or another method.
- The grant type and parameter names used to send the incoming token.
- How to specify the downstream resource/audience.
- How delegated scopes are requested and how consent is managed.
- Which access token, refresh token, token type, scope, expiry, or claims challenge the token response may contain.
- Errors and additional conditions such as consent, MFA, Conditional Access, or claims challenges.

Do not take a parameter example from one provider and apply it to another. In particular, `assertion`, `subject_token`, `requested_token_use`, `resource`, and `audience` are not arbitrarily interchangeable names.

## Distinguishing OBO from OAuth 2.0 Token Exchange (RFC 8693)

RFC 8693 standardizes an OAuth 2.0 token exchange protocol. It defines parameters such as `subject_token`, `subject_token_type`, `requested_token_type`, and optionally `actor_token`, `actor_token_type`, `audience`, `resource`, or `scope`.

OBO can be implemented using RFC 8693, but not every OBO contract is RFC 8693. Conversely, Token Exchange serves more purposes than OBO, such as converting token types, narrowing audience, propagating identity across a trust domain, or representing subject/actor relationships.

| Criterion | OBO Pattern | RFC 8693 OAuth Token Exchange |
|---|---|---|
| Nature | Authorization pattern: middle tier calls downstream API on behalf of a user. | Standard protocol for exchanging one security token for another. |
| Scope | Focused on delegated user context in a service chain. | Broader; can exchange various types of subject/actor tokens. |
| Parameters | Follows provider contract; may use proprietary extensions. | Has standard parameters such as `subject_token` and `subject_token_type`. |
| Audience/resource | Identifies downstream API per provider contract. | Can use `audience` or `resource` per deployment profile. |
| Actor | Middle tier is the client performing the exchange; actor representation depends on contract. | Can represent the actor using `actor_token` and `actor_token_type`. |
| Interoperability | May be provider-specific. | Standardized core request/response, though still requires authorization server support and policy agreement. |

Illustrative RFC 8693 request example:

```http
POST /token HTTP/1.1
Host: identity.example.com
Authorization: Basic BASE64_CLIENT_CREDENTIALS
Content-Type: application/x-www-form-urlencoded

grant_type=urn%3Aietf%3Aparams%3Aoauth-grant-type%3Atoken-exchange&subject_token=INCOMING_ACCESS_TOKEN&subject_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token&requested_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token&audience=https%3A%2F%2Finventory.example.com&scope=inventory.read
```

The request above illustrates the RFC 8693 structure; an authorization server may require different client authentication, add an actor token, use `resource` instead of `audience`, or enforce custom policies. Do not treat this as a universal OBO request.

## Roles in an OBO Flow

An OBO flow typically involves the following parties:

- **User/subject:** the logged-in user who initiated the action.
- **First client:** the frontend app or client that requested the token for API A.
- **API A / middle tier:** the resource server that receives the incoming access token and needs to call API B on the user's behalf.
- **Authorization server / OP:** verifies the client and incoming token, enforces consent/policy, and issues the downstream token.
- **API B / downstream resource server:** the target API that receives the new access token and checks delegated permissions.

In the downstream token, the subject usually still represents the user; client/actor indicates the application or service acting on behalf of the subject per the provider's profile. This may be represented via `sub`, `azp`, `act`, or a custom claim. Do not assume every provider issues the same claims or the same semantics.

API B needs to know both aspects if business logic requires it: which user is the authorized subject and which app/service is making the request. API B must not infer user identity from arbitrary headers sent alongside by API A.

## Prerequisite: The Incoming Token Must Be Intended for API A

Before performing OBO, API A must verify the access token sent by the client. That token must have been issued specifically for API A, not for API B or another resource.

Typical checks include:

1. Verify the JWT signature using keys from a trusted issuer; if the token is opaque, use the introspection/validation mechanism specified by the provider.
2. Check that `iss` matches the configured issuer/tenant.
3. Check that `aud` is intended for API A.
4. Check `exp`, `nbf`, and time limits.
5. Check token type/profile and required claims per the contract.
6. Check that the incoming scope/permissions allow the user to invoke the capability at API A.
7. If tenant, client, or authentication context constraints exist, verify those values.

Do not perform OBO with an unverified token or a token sent arbitrarily in a request body. Do not accept an ID token in place of an access token: an ID token proves an authentication result to an OIDC client, not a credential to call API A.

A valid incoming token only authorizes API A to process the request within its own scope. It does not automatically prove the user is allowed to call every downstream API. API A must verify business permissions for the requested action before requesting a new token.

## The Middle-Tier Client Must Authenticate with the Authorization Server

In OBO, API A acts both as a resource server receiving tokens and as a confidential client calling the token endpoint. The authorization server needs to authenticate API A to know which service is requesting a token on behalf of the user.

Client authentication methods may include:

- `client_secret_basic` or `client_secret_post` if allowed by the provider and the secret is well protected.
- `private_key_jwt` where the client signs an assertion with a registered private key.
- Mutual TLS (mTLS) when the provider supports certificate-bound client authentication.
- Workload identity or a platform-specific client authentication mechanism.

Prefer credentials that can be rotated and scoped to the workload; never embed client secrets in mobile apps, SPAs, or browser-executed code. Do not use the user's incoming token in place of client authentication: the two credentials prove two different principals.

## Requesting Downstream Scope and Resource

API A should request only the scopes needed for the specific action at API B. If API A needs to read inventory to calculate shipping fees, it should not request permission to modify inventory or administer the warehouse.

Examples:

| Downstream API | Required scope | Should not request unless needed |
|---|---|---|
| Inventory API | `inventory.read` | `inventory.write`, `inventory.admin` |
| Invoice API | `invoices.read` | `invoices.issue`, `invoices.delete` |
| Document API | `documents.read` | `documents.share`, `documents.admin` |

Scopes must be granted by the authorization server per consent and policy. A client-requested scope does not mean the scope was granted. API B must still check permissions on the specific tenant, record, state, and business context.

Some providers require specifying the downstream resource/audience using a registered URL or identifier; others use formatted scopes to denote the target API and permission. Some providers use a special scope to request a pre-configured permission set. These are provider details, not general OAuth 2.0 rules.

Do not change scopes automatically upon receiving a `403` from API B. If additional permissions are required, there must be a policy-compliant authorization/consent flow with proper approval.

## Typical OBO Flow

```mermaid
sequenceDiagram
    actor U as User
    participant C as Client
    participant A as API A / Middle Tier
    participant AS as Authorization Server
    participant B as API B / Downstream
    U->>C: Perform action
    C->>A: Request + access token for API A
    A->>A: Verify token, audience, scope, and business permissions
    A->>AS: Client authentication + incoming token + resource/scope B
    AS->>AS: Check subject, client, consent, and policy
    AS-->>A: New access token for API B
    A->>B: Request + downstream access token
    B->>B: Verify token and delegated permissions
    B-->>A: Downstream result
    A-->>C: Controlled result
    C-->>U: Display result
```

General sequence:

1. The user logs in via OIDC/OAuth and the client receives an access token intended for API A.
2. The client calls API A with that access token.
3. API A verifies the token, identifies the subject, and checks permission to call the operation.
4. API A authenticates itself at the token endpoint using its registered method.
5. API A sends the incoming token along with resource/scope info per the provider's OBO contract.
6. The authorization server verifies the incoming token, client, consent, tenant, and policy; it may require additional interaction or claims.
7. The authorization server issues a new access token with audience intended for API B and granted delegated permissions.
8. API A calls API B using the new token.
9. API B verifies the token and enforces authorization policies before returning data.
10. API A returns the result to the client while logging audit events containing subject, actor, and target API without storing raw tokens.

## The Downstream Token Is Not a Copy of the Incoming Token

The incoming token is issued for API A; the downstream token is issued for API B. The two tokens may differ in:

- `aud`: target resource server.
- `scope`/permissions: permissions granted for the target API.
- `exp`: token lifetime.
- `azp`, `act`, or client/actor info per provider.
- `sub`, tenant, and subject-related claims.
- Signing method, format, and usage policy.

API A should not forward the incoming token unchanged to API B. If `aud` is not intended for API B, API B must reject it. Reusing a token with the wrong audience both violates security boundaries and risks exposing one API's privileges to another resource.

Do not alter a JWT payload to change `aud` or `scope`. Only the authorization server may issue a valid downstream token.

## Consent and Delegated Permissions

OBO does not mean the middle tier can grant itself permissions on behalf of a user. The authorization server must verify that the client is authorized to use this flow, that the incoming token represents a valid subject, and that the downstream scopes have been consented to or admin-granted per policy.

Depending on the provider, consent may be pre-granted by an administrator, approved by the user during the initial authorization flow, or requested additionally when the downstream API requires new scopes. Some policies require stronger authentication or additional conditions for sensitive resources.

API A must not:

- Add scopes beyond what is needed or beyond granted permissions.
- Assume consent for API A covers consent for every API B.
- Bypass a consent error by calling API B with an application-only token when the action requires delegated permissions.
- Ask for the user's password to handle consent itself.

If the provider returns an error requiring interaction, API A must handle it per contract: return a claims challenge or appropriate guidance to the client to initiate a new authorization flow. Do not attempt to redirect the user from a server-to-server request if the architecture does not define such an interaction mechanism.

## Claims Challenges and Step-Up Authentication

The downstream API may require additional authentication conditions, such as MFA, a compliant device, or a higher assurance level. Providers may represent this requirement using a claims challenge in the error response or a `WWW-Authenticate` header per a specific profile.

When receiving a challenge:

1. API A recognizes this as a request for interaction/step-up authentication, not a regular network error.
2. API A does not ignore the challenge and does not retry indefinitely with the same token.
3. API A forwards the necessary challenge information back to the client per the provider contract, after validating and minimizing the returned data.
4. The client starts an appropriate authorization flow so the user can satisfy MFA/consent/policy conditions.
5. The client sends a new access token intended for API A; API A retries OBO per the contract.
6. If the challenge remains unmet, reject the action and report clearly.

Do not fabricate claims JSON or modify a challenge to lower assurance requirements. Challenges must be propagated strictly per provider documentation without exposing sensitive data in logs.

## Caching OBO Tokens Safely

Token exchange can add latency and authorization servers may enforce rate limits. Middle tiers often cache downstream access tokens until near expiration. Caches must be partitioned by the full authorization context, not just by user ID.

A cache key may need to include:

- Issuer and tenant.
- Client/API A performing OBO.
- Subject `(iss, sub)` or equivalent subject identifier.
- Resource/audience API B.
- Actual set of granted scopes.
- Claims challenge/authentication context if required by the provider.
- Token binding or key/certificate info if the token is sender-constrained.

Do not share one downstream token across all users or all tenants. Do not cache tokens solely by email or username. Never write access tokens to logs, metric labels, distributed traces, or unencrypted caches.

When caching, set expiration slightly earlier than `exp` with a safety buffer to avoid using a token right as it expires. If a token is revoked or policy requires fresh status checks, the cache must support invalidation or an appropriate TTL. When refreshing/renewing per SDK or provider contract, store only the latest token atomically.

## Multi-Service Chains and Actor Context

A request may traverse multiple services: API A calls API B, then API B calls API C. If delegated user context must continue, each step must use the token exchange/OBO mechanism supported by the provider and trust architecture.

Do not forward API A's token across the entire chain. Each resource server must receive a token whose audience is intended for itself. When exchanging further, the current service must authenticate its own client identity and prove subject/actor context per contract.

If the provider issues actor claims such as `act` or authorized party info such as `azp`, resource servers can use them per agreed semantics. Do not assume these claims are always present or share the exact same structure across providers.

Limit delegation depth, scopes, and permitted resources. Overly long delegation chains complicate auditing, raise confused deputy risk, and expand the blast radius if a service is compromised.

## OBO Error Handling

| Error / Scenario | Possible cause | Appropriate action |
|---|---|---|
| `invalid_grant` | Incoming token invalid, expired, revoked, or unsuitable for the OBO grant. | Do not blindly retry with the same token; require the client to obtain a new incoming token or re-authenticate per policy. |
| `invalid_client` | API A authentication failed or client credentials invalid. | Fix middle-tier configuration/credentials; do not prompt the user to re-enter their password. |
| `invalid_scope` | Downstream scope invalid or client not permitted to request it. | Verify scope contract and resource configuration; do not escalate permissions. |
| `unauthorized_client` | Client not allowed to use the OBO/token exchange grant. | Check registration, grant enablement, and provider policy. |
| Consent / interaction required | User or administrator must grant permissions or complete step-up auth. | Return challenge/redirect per provider contract; do not bypass conditions. |
| API B returns `401` | Downstream token invalid, expired, wrong issuer/audience, or rejected. | Inspect token acquisition and API B configuration; do not forward the incoming token instead. |
| API B returns `403` | Token valid, but scope/policy disallows the action or resource. | Do not retry the same request to escalate privileges; follow the authorization approval workflow. |
| `429`, `5xx`, timeout | Provider/API transient error or rate limiting. | Bounded backoff, honor `Retry-After`, prevent duplicate requests; never switch to broader permissions. |

Error codes and challenge formats depend on the provider. Clients must rely on OAuth error codes, HTTP status codes, and contract documentation rather than inferring causes solely from an `error_description` string.

## Do Not Silently Fall Back to an Application-Only Token

A dangerous bug occurs when OBO fails and API A fetches its own application's client credentials token and proceeds as if it were still acting on behalf of the user.

The two tokens have different semantics:

- **Delegated token:** permission for the application to act on behalf of a user, constrained by user permissions, client, consent, and policy.
- **Application token:** permission for the workload/client to act on its own, without representing user consent.

If API A silently switches to an application token, API B may execute the action with the service's broad privileges rather than the user's permissions. This creates a confused deputy and can bypass intended access controls.

Use application-only access only when the business workflow is explicitly designed for background tasks without user context, with independent policies and audits. When a request originates as a delegated OBO call, an OBO failure must result in denial or an interaction prompt—never an automatic switch in authorization model.

## Example: Employee Portal Calling the Invoice API

An employee logs into an internal portal. The portal receives an access token intended for `Employee API` with permission to read profile data. When the user asks to view an invoice, `Employee API` needs to call `Invoice API` on the user's behalf.

Design:

1. `Employee API` verifies the incoming token: issuer, audience, expiration, signature/status, and scope.
2. `Employee API` identifies the subject and tenant from the verified token and checks whether the user is permitted to request viewing the invoice.
3. `Employee API` authenticates itself with the authorization server using protected credentials.
4. `Employee API` requests a downstream token per the provider's OBO contract, requesting only `invoices.read` and the resource/audience of `Invoice API`.
5. The authorization server validates the grant, consent, tenant, client, and policy, then issues a new token intended for `Invoice API`.
6. `Employee API` sends the new token to `Invoice API`.
7. `Invoice API` verifies the token, checks the delegated scope, and checks whether the invoice belongs to the tenant/scope the user is authorized to access.
8. `Employee API` returns the result and records an audit log containing subject, actor/client, resource, action, and outcome without storing raw tokens.

If `Invoice API` requires MFA or additional consent, `Employee API` returns the challenge per contract. If the user does not satisfy it, the request is denied. `Employee API` does not use an application admin token to fetch invoices on the user's behalf.

## OBO Implementation Checklist

- Was the incoming token issued specifically for the API/middle tier performing OBO?
- Did API A verify signature/status, issuer, audience, expiration, and scope before exchanging?
- Does the middle-tier client authenticate separately with the authorization server?
- Is the OBO contract determined according to the exact provider, tenant, and version?
- Do grant type, assertion/subject token parameters, resource/audience, and scope match provider documentation?
- Is provider-specific OBO clearly distinguished from RFC 8693 Token Exchange?
- Does the downstream token have an audience intended for the exact target API?
- Do scopes follow least privilege and were they granted by consent/policy?
- Does the downstream API verify tokens and enforce policies on the specific tenant/resource?
- Are claims challenges, MFA, and additional consent handled strictly per contract?
- Is caching partitioned by issuer, tenant, client, subject, resource, scope, and context?
- Are tokens/credentials protected from logs, traces, URLs, and unencrypted caches?
- Are races, timeouts, retries, and token rotation handled without blindly reusing stale tokens?
- Is silent fallback from delegated tokens to application-only tokens prevented?
- Do audits reflect subject, actor/client, target API, and decision without logging raw tokens?
- Are delegation depth and the resources the middle tier may call bounded?

## Self-Check

1. What problem does OBO solve when a middle tier needs to call a downstream API on behalf of a user?
2. Why should an access token intended for API A not be forwarded unchanged to API B?
3. How does OBO differ from RFC 8693 OAuth 2.0 Token Exchange?
4. Why must you read the exact provider's contract rather than assuming all OBO requests share the same parameters?
5. What must API A verify on the incoming token before requesting a downstream token?
6. Why is API A's client authentication distinct from the access token representing the user?
7. How are downstream scopes and consent determined?
8. When API B returns a claims challenge, how should the middle tier handle it?
9. Why can an OBO token cache not use only user ID as the cache key?
10. Why can silently falling back to an application-only token create a confused deputy?
11. In a chain API A → API B → API C, how must each API ensure proper audience and actor context?

OBO allows a middle-tier service to continue the user's authorization context when calling downstream APIs, but only within the authorization server's contract and policies. Verify that the incoming token is intended for the middle tier itself, authenticate the client separately, request minimum resource/scope, use the new token with the right audience, and let the target API enforce business permissions. When parameters, consent, or claims challenges differ across providers, follow the registered contract strictly rather than guessing or lowering protections.
