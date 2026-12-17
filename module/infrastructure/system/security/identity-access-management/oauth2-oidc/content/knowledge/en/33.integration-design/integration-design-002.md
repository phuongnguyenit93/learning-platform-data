# Mapping Endpoints, Issuers, Audiences, Scopes, and Redirects

## Lesson objectives

After this lesson, learners can build an integration inventory for an OAuth 2.0/OpenID Connect system; identify which endpoint belongs to which issuer and which component uses it; distinguish issuer from audience; map scopes to resource servers and actions; manage redirect URIs per client; and verify configuration consistency across the authorization server, web/mobile applications, APIs, and deployment environments.

This lesson belongs to module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. The module distinguishes OAuth 2.0 for authorization from OpenID Connect (OIDC) for authentication, then explores authorization codes, PKCE, scopes, access tokens, and ID tokens. Learners proceed to token verification, session management, consent, refresh and revocation, attack defenses, and applying these to web, mobile, and service applications. The lesson covers OAuth2/OIDC integration design at a general protocol and architecture level; Java-, Spring-, or Spring Security-specific content is omitted.

## Why is an integration matrix needed?

A real-world system often has multiple applications, APIs, tenants, and environments. Each component may use different issuers, endpoints, audiences, scopes, and redirect URIs. If these values remain scattered across source code, environment variables, or deployment documents, development teams struggle to detect mismatched configurations.

An integration matrix helps answer key questions:

- Which issuer does the application trust, and where does it fetch Discovery metadata?
- Which authorization endpoint and token endpoint are used for the login flow?
- Which API is the resource server, and what audience must the access token carry?
- Which scope grants permission for each API action?
- Which redirect URIs are registered for each client and environment?
- Which components are permitted to call the UserInfo, introspection, revocation, or end-session endpoints?
- Who owns each configuration, and how is it changed and tested?

The goal is not merely recording URLs. The matrix must capture trust relationships and the intended purpose of each value to avoid sending tokens to the wrong endpoint, accepting the wrong audience, or delivering an authorization response to an unauthorized application.

## Distinguishing foundational concepts

| Concept | Meaning | Design question to answer |
|---|---|---|
| Issuer (`iss`) | Identifier of the authorization server/OpenID Provider issuing tokens. | Which component is trusted to issue tokens? |
| Discovery metadata | Document publishing issuer details and endpoints/capabilities. | Where is metadata fetched from, and does `issuer` match the trusted configuration? |
| Endpoint | URL performing a protocol function such as authorization, token, JWKS, or UserInfo. | Who calls the endpoint, using which method, and sending what kind of credential? |
| Audience (`aud`) | Intended recipient of the issued token. | Which resource server/client is permitted to accept this token? |
| Scope | Permission or access boundary requested/granted to the client. | Which action on which resource does the client need? |
| Redirect URI | Address to which the authorization server returns the authorization response to the client. | Which callbacks are registered, and which component handles the callback? |
| Client ID | Identifier of the application registered with the authorization server. | Which application is making the authorization request? |

These values are related but not interchangeable. Issuer states who the token came from; audience states who the token is intended for; scope describes permissions; redirect URI specifies where to return the authorization response. A token with a valid signature must still be rejected if its issuer, audience, scope, or profile does not match the API handling it.

## Issuer as the root of trust configuration

An issuer is usually represented as a URI, for example:

```text
https://identity.example.com/tenant-a
```

The application must obtain the issuer from trusted configuration or an administered tenant registry. Do not accept an arbitrary issuer from query parameters, request headers, unverified JWT payloads, or user-submitted data.

When using OIDC Discovery, the client retrieves metadata from the Discovery URL constructed from the configured issuer. The metadata must declare an `issuer` field matching the trusted issuer exactly. Do not compare only the hostname or a prefix, because different paths can represent different issuers/tenants.

Illustrative metadata example:

```json
{
  "issuer": "https://identity.example.com/tenant-a",
  "authorization_endpoint": "https://identity.example.com/tenant-a/authorize",
  "token_endpoint": "https://identity.example.com/tenant-a/token",
  "jwks_uri": "https://identity.example.com/tenant-a/keys",
  "userinfo_endpoint": "https://identity.example.com/tenant-a/userinfo",
  "revocation_endpoint": "https://identity.example.com/tenant-a/revoke",
  "introspection_endpoint": "https://identity.example.com/tenant-a/introspect",
  "end_session_endpoint": "https://identity.example.com/tenant-a/logout"
}
```

This is a condensed example; not every OP publishes all endpoints. Some endpoints belong to OAuth Authorization Server Metadata, while others belong to OIDC Discovery or custom extensions/profiles. Clients only use endpoints published and supported according to the provider's metadata/profile.

### Attributes to record for an issuer

- Exact issuer URI, including scheme, host, port if present, and path.
- Corresponding tenant/realm and target environment.
- Discovery URL or how metadata is obtained per provider standard.
- Configuration owner and change approval workflow.
- List of clients allowed to use the issuer.
- Signing algorithms and token types accepted per policy.
- Procedures for issuer rotation, tenant migration, and retiring old issuers.

Do not share a production issuer with test environments if the provider supports separation. Misconfiguring an issuer can cause the application to trust the wrong identity or accept tokens from an untrusted environment.

## Categorizing endpoints by function

Endpoints should be recorded as individual rows with caller, purpose, credentials, and verification requirements.

| Endpoint | Who typically calls it? | Purpose | Key data/credentials |
|---|---|---|---|
| Authorization endpoint | Browser/system user-agent via client | Initiate authorization or OIDC authentication. | `client_id`, `redirect_uri`, `response_type`, `scope`, `state`, PKCE parameters, OIDC `nonce` when needed. |
| Token endpoint | Client | Exchange authorization code, refresh token, or execute supported grant. | Grant parameters, client authentication if required, PKCE verifier or refresh token, DPoP proof if used. |
| JWKS URI | OIDC client/resource server | Retrieve public keys to verify token signatures. | HTTP request to trusted key source; do not send token secrets in the URL. |
| UserInfo endpoint | OIDC client | Fetch user claims using an access token. | Access token with appropriate scopes. |
| Revocation endpoint | OAuth client | Request token revocation per server-supported mechanism. | Token to revoke and client authentication per policy. |
| Introspection endpoint | Resource server or authorized component | Check status of opaque tokens or tokens per policy. | Token to introspect and authentication of the calling client. |
| Device Authorization endpoint | Device/CLI client | Create a Device Authorization Grant transaction. | `client_id` and permitted scopes/resources. |
| End-session endpoint | User-agent navigated by RP | Request the OP to end an SSO session via RP-Initiated Logout. | `id_token_hint`, `post_logout_redirect_uri`, `state`, and supported parameters. |
| PAR endpoint | Client | Push authorization request to the server and receive a request URI. | Authorization parameters and client authentication per profile. |
| Registration endpoint | Client/administrative automation | Register or manage clients if OP supports Dynamic Client Registration. | Registration metadata and appropriate admin credentials/permissions. |

Not every system needs every endpoint. For example, an application using only Authorization Code Flow may not need a Device Authorization endpoint; a resource server using local JWT validation may not call introspection on every request. The table must reflect the actual architecture rather than copying a default endpoint list and assuming everything works.

## Building an endpoint inventory

An endpoint inventory should include at least the following columns:

| Column | Contents |
|---|---|
| `environment` | `dev`, `staging`, `production`, or internal environment name. |
| `issuer` | Exact issuer URI. |
| `endpoint_name` | Authorization, token, JWKS, UserInfo, revocation, etc. |
| `endpoint_url` | Exact URL from verified metadata/config. |
| `caller` | Web backend, native app, API gateway, resource server, or admin automation. |
| `purpose` | Protocol function. |
| `http_method` | GET/POST or method specified by the provider. |
| `client_id` | Which client is permitted to call, if applicable. |
| `authentication` | Public client, client secret, `private_key_jwt`, mTLS, or other method. |
| `token_type` | Authorization code, refresh token, access token, ID token hint, or DPoP proof. |
| `network_policy` | HTTPS, egress allowlist, proxy, DNS, and redirect restrictions. |
| `owner` | Responsible team and change process. |

Condensed example table for a system:

| Environment | Endpoint | Caller | Purpose | Authentication/validation |
|---|---|---|---|---|
| Production | `/tenant-a/authorize` | System browser | Login and consent | Exact client ID, redirect URI, state, PKCE, nonce if OIDC. |
| Production | `/tenant-a/token` | Web backend/mobile client | Exchange code or refresh | Appropriate client authentication; PKCE verifier; TLS. |
| Production | `/tenant-a/keys` | Web backend/API | Verify JWT | JWKS from verified issuer; cache and key rotation. |
| Production | `/tenant-a/userinfo` | OIDC client | Fetch profile claims | Valid access token with required scopes. |
| Production | `/tenant-a/revoke` | Client backend | Revoke refresh/access token | Token and client authentication per policy. |

The paths in the table are illustrative examples. In implementation, obtain real URLs from verified metadata or approved provider configuration; do not concatenate paths manually based on examples.

## Audience: who is the token for?

Audience (`aud`) indicates one or more intended recipients of a token. For an ID token, the audience is typically the OIDC client's client ID. For an access token, the audience typically identifies the resource server/API permitted to accept the token according to the authorization server's profile.

Example:

```json
{
  "iss": "https://identity.example.com/tenant-a",
  "sub": "user-82a1",
  "aud": "inventory-api",
  "scope": "inventory.read",
  "exp": 1796403600
}
```

The access token example above is intended for `inventory-api`. The Billing API must not accept this token merely because the signature is valid or because it carries a data-read scope. It must check its own audience.

Some access tokens have `aud` as a string; some profiles allow an array of audiences. The resource server must apply the exact rules of the token profile in use. Do not arbitrarily convert or loosely compare audiences.

### Audience of ID tokens and access tokens

| Token type | Typical target audience | Must not be used to |
|---|---|---|
| ID token | OIDC client with matching `client_id`. | Call resource APIs in place of an access token. |
| Access token | Authorized resource server/API. | Prove login to a client as an ID token does. |

Do not share a single validator that only checks signatures across all JWT types. The validator must know the token type and enforce the corresponding audience, issuer, expiration, token profile, and required claims. This reduces token substitution risks, such as an ID token being misused at an API.

## Mapping audience by API

Each API should have a stable, governed audience/resource identifier. Example:

| API/resource server | Audience identifier | Function |
|---|---|---|
| Profile API | `profile-api` | Read/update profile per permissions. |
| Orders API | `orders-api` | View and manage orders. |
| Billing API | `billing-api` | View invoices and process payments per policy. |
| Admin API | `admin-api` | Privileged administrative operations. |

Avoid using a single shared audience like `all-apis` across all resource servers unless there is a clear architectural justification. Dedicated audiences ensure a token can only be accepted at its target API. With gateways or API aggregation, clearly define whether tokens are issued for the gateway or individual backends; do not forward a gateway-targeted token to a backend if its audience does not allow it.

Audience is part of the token verification decision, not a complete authorization decision. The API must still check scopes, tenant, ownership, roles, resource state, and business policy.

## Scope: what permissions can the client request?

A scope is a string identifying a permission or access boundary that a client requests in an authorization request or token request per grant. The authorization server decides which scopes to grant based on client registration, consent, and policy.

Example:

```text
openid profile email orders.read invoices.read
```

In OIDC, `openid` is the required scope to request authentication via OIDC. `profile` and `email` are standard scopes related to user claims. `orders.read` and `invoices.read` are example system-defined scopes for APIs.

A scope is not automatically a role, does not replace resource-level policies, and does not guarantee every record belonging to the API is accessible. The API must verify fine-grained permissions by user, tenant, record, and context.

## Mapping scopes to resources and actions

Scopes should be designed around meaningful resources and actions. Avoid overly broad scopes such as `admin` without permission separation and additional controls.

| Resource | Scope | Intended action | Additional checks the API must enforce |
|---|---|---|---|
| Profile API | `profile.read` | Read permitted profile info. | Profile owner, tenant, field-level policy. |
| Profile API | `profile.update` | Update allowed fields. | Specific fields, recent authentication if sensitive. |
| Orders API | `orders.read` | Read orders. | Which user/tenant the order belongs to. |
| Orders API | `orders.write` | Create/update orders. | Order status, business limits, idempotency/replay prevention. |
| Billing API | `invoices.read` | Read invoices. | Customer relationship, tenant, financial data rules. |
| Admin API | `accounts.disable` | Disable account. | Privileged role, approval, audit, and MFA. |

Do not grant `orders.write` just because a client needs `orders.read`. Separating read, write, and administrative scopes reduces damage if a token is leaked.

### Standard scopes and API-specific scopes

Standard OIDC scopes such as `openid`, `profile`, `email`, `address`, and `phone` carry OIDC-defined semantics. Custom scopes like `orders.read` or `billing.pay` are defined by the authorization server/resource server per system policy.

Do not assume custom scope names share the same semantics across two providers. Integration documentation must define:

- Which resource the scope is issued for.
- Which actions are allowed.
- Whether it carries delegated user context or application permissions.
- Which scopes can be combined together.
- Consent or approval conditions.
- How the API handles missing or unrecognized scopes.

## Scope is not Audience

Audience answers "which resource server is this token for?". Scope answers "which permissions has this token been granted?".

Example:

```text
aud = orders-api
scope = orders.read
```

The token is intended for Orders API and is granted permission to read orders. If a token carries scope `orders.read` but has audience `profile-api`, Orders API must reject it because the token is not meant for it.

Conversely, a token with audience `orders-api` lacking the required scope must also be rejected for that action. APIs need both audience checks and scope checks.

## Redirect URI: allowed callbacks per client

The redirect URI is the address where the authorization server sends the authorization response back to the client after the user completes or denies authorization. Redirect URIs must be pre-registered and checked according to the authorization server's policy.

Example:

```text
Web backend:
https://portal.example.com/oidc/callback

Native mobile app (claimed HTTPS link):
https://login.example.com/mobile/callback

CLI/device flow:
Do not use redirect URIs in the standard Authorization Code Flow manner;
use Device Authorization Grant if appropriate and supported.
```

Do not take arbitrary redirect URIs from request parameters. Do not allow broad host/path wildcards unless specifically required by the provider or security policy. Never deliver codes or error responses to domains outside the client's control.

### Exact matching and registration rules

The authorization server should enforce strict redirect URI matching per OAuth requirements for the client type and profile in use. For web clients, register specific URIs and match exactly. For native apps, use registered redirect URIs; claimed HTTPS redirect URIs via App Links/Universal Links bind the domain to the app. Do not rely on "same domain is enough" checks if they allow attackers to exploit open redirects or other paths.

Redirect URIs should specify scheme, host, port, and path explicitly. Query components should only be used if permitted by the profile/provider and carefully designed. Never place tokens, client secrets, or static sensitive data into a redirect URI.

### Redirect URIs by client type

| Client | Commonly used redirect URI | Notes |
|---|---|---|
| Confidential web backend | HTTPS callback controlled by the backend. | Callback handled server-side; use state, PKCE, and client authentication per policy. |
| SPA/public browser client | HTTPS callback within the application's origin. | No client secret; use Authorization Code + PKCE and protect tokens browser-side. |
| Native mobile | Claimed HTTPS link/App Link/Universal Link or private-use scheme per native app guidance. | Prefer external user-agent and PKCE; domain association does not replace `state`. |
| CLI with browser | Loopback redirect URI per native app guidance if appropriate. | Restrict listener to loopback and handle port/URI per rules. |
| Input-constrained device/TV/CLI | Typically uses Device Authorization Grant. | Device polls token endpoint; do not simulate redirect callbacks absent from the flow. |

Do not reuse a single redirect URI across clients with different security boundaries if doing so blurs callback distinction or creates code interception opportunities.

## Binding Redirect URI with `state`, PKCE, and `nonce`

The redirect URI defines where responses are sent; it does not by itself prove a response belongs to a transaction initiated by the client. Additional protections are required:

- `state`: random value generated by the client and checked upon callback, binding the response to the initial transaction and defending against CSRF.
- PKCE: client creates `code_verifier`, sends `code_challenge` in the authorization request, and submits the verifier when exchanging the authorization code. This mitigates the risk of an intercepted code being exchanged by another client.
- OIDC `nonce`: sent by the client in the authentication request and checked against the corresponding claim in the ID token to bind the ID token to the request.

Do not use `state` in place of PKCE or vice versa. Do not use OIDC `nonce` as a redirect URI. Each value protects a distinct boundary.

## Consolidated integration matrix

An integration matrix can consolidate key relationships into a single table:

| Client | Issuer | Flow | Redirect URI | Resource/Audience | Scope | Token validation |
|---|---|---|---|---|---|---|
| Employee Web | `https://identity.example.com/tenant-a` | Authorization Code | `https://portal.example.com/oidc/callback` | `profile-api` | `openid profile profile.read` | Web backend verifies ID token; Profile API verifies access token. |
| Mobile App | `https://identity.example.com/tenant-a` | Authorization Code + PKCE | `https://login.example.com/mobile/callback` | `orders-api` | `openid orders.read` | Mobile client verifies ID token; Orders API verifies access token. |
| Background Worker | `https://identity.example.com/tenant-a` | Client Credentials if task has no user context | No user redirect | `billing-api` | `invoices.read` per application permission | Billing API verifies token and client/workload policy. |
| TV App | `https://identity.example.com/tenant-a` | Device Authorization Grant | Does not use standard callback redirect | `media-api` | `media.play` | Media API verifies access token and scope. |

Values in the table are design examples. Actual flows, scopes, and audiences must be supported and approved by the authorization server. Do not use Client Credentials for actions requiring delegated user permissions; do not use Device Flow merely because an application has a small screen if Authorization Code Flow remains suitable.

## Complete example: Employee Web calling Profile and Orders APIs

Suppose an employee portal has its own backend calling two resource servers. The integration matrix needs to capture the two distinct audiences and scopes:

| Component | Profile API | Orders API |
|---|---|---|
| Audience | `profile-api` | `orders-api` |
| Read scope | `profile.read` | `orders.read` |
| Write scope | `profile.update` | `orders.write` |
| Token caller | Employee Web backend | Employee Web backend |
| Additional checks | Profile owner, tenant, field policy | Order owner, tenant, order status |

When the user only views their profile, the client requests only the permissions needed for the Profile API. If the user later opens orders, the application can request additional scopes via a provider-supported flow. The backend does not forward the access token meant for Profile API to Orders API; it must obtain a token with the appropriate audience and scope via the authorization server's token issuance mechanism.

If an API returns `403`, the application must not silently escalate scopes or switch to a broader application token. It must handle the response according to granted permissions, consent, and resource server policy.

## Process for mapping endpoints, issuers, audiences, scopes, and redirects

Follow this sequence to avoid overlooking relationships:

1. **List clients:** web backend, SPA, mobile app, CLI, TV/device, and service workloads.
2. **List issuers:** record exact issuer URIs per tenant and environment.
3. **Retrieve metadata:** verify Discovery metadata and gather supported endpoints.
4. **List resource servers:** identify which APIs accept access tokens and their corresponding audience identifiers.
5. **Design scopes:** map scopes to APIs, actions, consent, and delegated/application permission types.
6. **Register redirect URIs:** record exact callbacks per client, environment, and flow.
7. **Document token validation:** specify issuer, audience, algorithms, key source, lifetime, and profile for each token type.
8. **Document network/trust policy:** HTTPS, egress allowlists, DNS, proxies, redirects, and caching.
9. **Assign owners:** teams managing issuers, client registrations, API policies, and operations.
10. **Test:** verify valid configurations and test invalid issuer, audience, scope, redirect, and state cases.

## Consistency checks across tables

After compiling the inventory, verify the following relationships:

- Every client must point to an approved issuer for its respective environment.
- Every endpoint must belong to the metadata or trusted configuration of that issuer.
- Every API must have a defined audience, and verifiers must check that audience.
- Every scope must have a resource/action owner and clear permission description.
- Every redirect URI must belong to the corresponding client and be registered at the authorization server.
- Every flow must suit the client type and include necessary protections.
- ID tokens must have the OIDC client as audience; access tokens must have the resource server audience.
- Downstream tokens must be issued for the target API; never reuse a token carrying another API's audience.
- Requested scopes must not exceed what the client is registered for or what consent/policy permits.
- Callback redirect URIs must never point to staging/test when a production client is running.
- Metadata/JWKS must never be fetched from URLs controlled by users or unverified tokens.

## Negative testing for the integration matrix

Do not test only valid configurations. Test cases the system must reject:

| Test case | Expected behavior |
|---|---|
| ID token has `iss` differing from configured issuer | OIDC client rejects the token. |
| Access token carries another API's audience | Resource server rejects the token. |
| Token has a valid signature but is expired | Verifier rejects based on time. |
| Token has the right audience but lacks required scope | API rejects the action requiring that scope. |
| Redirect URI differs by one character from registered URI | Authorization server rejects the request per matching rules. |
| Callback has mismatched `state` | Client does not complete the transaction. |
| Authorization code exchanged with wrong PKCE verifier | Token endpoint rejects code exchange. |
| Production client configured with staging issuer | Configuration is rejected. |
| Requested scope exceeds client registration/policy | Authorization server denies or grants only policy-permitted subset. |
| UserInfo called with ID token instead of access token | Request is invalid; client must use an appropriate access token. |

Tests should run in a controlled environment using test accounts and tokens. Never place production tokens in logs or test fixtures.

## Managing configuration changes

Issuers, endpoints, audiences, scopes, and redirect URIs are security configurations. Changing them can disrupt logins or unintentionally expand access.

A change process should include:

- Responsible owner and rationale for the change.
- Approval proportional to the blast radius/impact.
- Clear before/after diff, including affected environments and clients.
- Discovery metadata and endpoint verification after the change.
- Testing of token validation, redirect matching, and scope authorization.
- Rollout/rollback plan and overlap window during rotations.
- Audit trail of who made the change, who approved it, and when it took effect.

Never update a production redirect URI by temporarily adding a wildcard to troubleshoot a callback error. Never change audiences or scopes just to "make a request work" without evaluating business permissions and trust boundaries.

## Common design mistakes

| Mistake | Risk | Mitigation |
|---|---|---|
| Sharing one issuer across all environments | Test tokens may be trusted in production or vice versa. | Separate issuers by environment and tenant. |
| Confusing issuer with audience | Tokens from the right issuer meant for another API could be accepted. | Validate `iss` and `aud` independently. |
| Sharing one audience across all APIs without justification | Tokens can be reused across resource boundaries. | Define audiences per resource server or trust boundary. |
| Treating scopes as complete roles/permissions | Bypasses tenant, ownership, and business policies. | Enforce scopes alongside resource policies at the API. |
| Using overly broad scopes | Leaked tokens cause excessive damage. | Split scopes by action and least privilege. |
| Using an ID token to call APIs | Confuses an authentication assertion with an authorization credential. | Call APIs with access tokens having the proper audience. |
| Registering wildcard redirect URIs | Enables open redirects or code leakage. | Register exact URIs and match strictly. |
| Letting users supply issuer/endpoint | SSRF or trusting an attacker-controlled authorization server. | Use a registry and metadata from trusted sources. |
| Sharing one redirect URI across clients with different boundaries | Callbacks may be handled by the wrong application. | Separate client registrations and callbacks per client. |
| Not assigning configuration owners | Uncontrolled changes and difficult investigations. | Assign owners, approvals, audit trails, and change processes. |
| Not testing misconfigurations | Trust boundary flaws are only discovered post-deployment. | Include negative tests for issuer, audience, scope, redirect, and state. |

## Template tables for design documentation

### Client and flow table

| Client name | Client ID | Client type | Issuer/environment | Flow | Redirect URI | PKCE | Owner |
|---|---|---|---|---|---|---|---|
| Employee Web | `employee-web` | Confidential web | `identity-prod/tenant-a` | Authorization Code | `https://portal.example.com/oidc/callback` | Yes | Identity Platform |
| Mobile App | `employee-mobile` | Native public | `identity-prod/tenant-a` | Authorization Code | `https://login.example.com/mobile/callback` | Yes | Mobile Platform |
| Batch Worker | `billing-worker` | Confidential workload | `identity-prod/tenant-a` | Client Credentials | Not applicable | Not applicable for this flow | Billing Platform |

### Resource, audience, and scope table

| Resource server | Audience | Scope | Permission semantics | Token validator owner |
|---|---|---|---|---|
| Profile API | `profile-api` | `profile.read` | Read profile per owner/tenant | Profile Team |
| Profile API | `profile-api` | `profile.update` | Update allowed fields | Profile Team |
| Orders API | `orders-api` | `orders.read` | Read orders per permissions | Commerce Team |
| Orders API | `orders-api` | `orders.write` | Create/update orders | Commerce Team |
| Billing API | `billing-api` | `invoices.read` | Read invoices | Finance Platform |

### Issuer and endpoint table

| Issuer | Metadata source | Endpoint name | Endpoint URL | Caller | Validation/transport |
|---|---|---|---|---|---|
| `https://identity.example.com/tenant-a` | OIDC Discovery | Authorization | Retrieved from metadata | Browser/client | HTTPS, client/redirect/state/PKCE. |
| `https://identity.example.com/tenant-a` | OIDC Discovery | Token | Retrieved from metadata | Client | HTTPS, grant and client authentication. |
| `https://identity.example.com/tenant-a` | OIDC Discovery | JWKS | Retrieved from metadata | Client/API | HTTPS, issuer-bound key cache. |
| `https://identity.example.com/tenant-a` | OIDC Discovery | UserInfo | Retrieved from metadata if available | OIDC client | Access token and appropriate scope. |

Template tables must be populated with real approved values. Never use illustrative hostnames or client IDs in production configurations.

## Pre-integration or release checklist

- Is the issuer URI retrieved from trusted configuration and separated by tenant/environment?
- Does Discovery metadata contain an `issuer` matching the configuration exactly?
- Are endpoints taken from verified metadata/config, using HTTPS with an egress policy?
- Does each client have a clear client ID, client type, flow, and owner?
- Does each API have its own audience/resource identifier or a documented trust boundary?
- Does the API validate audience independently of signature and scope?
- Are scopes mapped to APIs, actions, consent, and delegated/application semantics?
- Are ID token and access token validators/profiles kept separate?
- Are redirect URIs registered specifically per client, environment, and callback path?
- Does Authorization Code Flow enforce `state`, PKCE, and OIDC `nonce` when appropriate?
- Do native apps use an external user-agent and properly verified redirect URIs?
- Do downstream tokens carry the right audience for the target API?
- Are there negative tests for wrong issuer, audience, scope, redirect URI, state, and PKCE?
- Does the matrix have owners, approval workflows, audit trails, and a change/rollback plan?
- Do logs and documentation avoid unnecessary tokens, client secrets, private keys, or personal data?

## Self-check

1. How does issuer differ from audience, and why must both be verified?
2. How does Discovery metadata help build an endpoint inventory?
3. Why do not all systems have or need every OAuth/OIDC endpoint?
4. How does the audience of an ID token typically differ from that of an access token?
5. How do scope and audience work together when a resource server decides whether to accept a request?
6. Why does `orders.read` not automatically allow reading all orders across all tenants?
7. How must redirect URIs be registered and matched to mitigate open redirects/code leakage?
8. Which parts of the authorization flow do `state`, PKCE, and OIDC `nonce` each protect?
9. Why should end users not be allowed to supply arbitrary issuer or JWKS URLs?
10. What negative tests should be in place before releasing an OAuth2/OIDC integration?

An integration matrix serves as the trust map connecting clients, issuers, endpoints, resource servers, audiences, scopes, and redirect URIs. Document explicitly who each value serves and for what purpose, verify issuers and endpoints from trusted sources, restrict audiences and scopes per API, register specific callbacks for each client, and test invalid cases as well. Maintaining the matrix with clear owners and change controls keeps teams integrated consistently without accidentally expanding permissions or passing tokens across improper boundaries.
