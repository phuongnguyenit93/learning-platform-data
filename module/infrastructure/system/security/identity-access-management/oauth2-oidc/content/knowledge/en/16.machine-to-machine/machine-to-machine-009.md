# Binding Audience and Resources per Service

In a machine-to-machine (M2M) model, a workload or service calls another service's API using an access token issued by an authorization server. A token issued for service A should not automatically work at service B, even if the same client obtained that token. **Audience (`aud`) identifies the resource server for which the token is issued; resource indicator identifies the resource the client is requesting access to.** These two pieces of information help the authorization server issue tokens for the right target and help each API reject tokens meant for other services.

For example, `billing-worker` needs to call `https://billing.example.com` and `https://inventory.example.com`. If the client obtains a single broad access token and sends it to both APIs, a token leaked at one service can be used to call the other. A safer design is to request separate tokens per resource, with audience and scopes constrained to the target API. `billing-worker` receives a token scoped to the Billing API when performing billing operations, and a token scoped to the Inventory API when reading inventory.

In the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, this content focuses on authorization between workloads without interactive users on each request. OAuth 2.0 provides access tokens for APIs; OIDC handles user identity authentication and ID tokens should not be used as credentials to call M2M APIs. The principles apply across services, containers, jobs, and web/mobile applications with backends, independent of Java, Spring, or specific frameworks.

## What are audience and resource?

**Resource** is the API or resource the client wants to access. **Audience** is the intended recipient of the token, typically the resource server/API responsible for accepting the token. In a JWT access token, audience is usually expressed by the `aud` claim. For opaque access tokens, audience can be managed internally by the authorization server and checked by the resource server via introspection or an equivalent mechanism.

OAuth 2.0 originally left how authorization servers and resource servers agree on interpreting access tokens up to implementation. RFC 8707 adds the `resource` parameter (Resource Indicators) so clients can explicitly specify the intended resource in an authorization request or token request. The authorization server can use that information to determine audience, constrain permissions, select policies, and issue an appropriate token.

| Concept | Question | Example |
| --- | --- | --- |
| Client/workload | Who is requesting the token? | `billing-worker` |
| Resource | Which API/resource does the client want to access? | `https://billing.example.com` |
| Audience (`aud`) | Which resource server is the token issued for? | `https://billing.example.com` |
| Scope | Which actions does the client want to perform on the resource? | `invoice.read`, `invoice.create` |
| Client identity in token | Which workload did the authorization server authenticate? | `client_id=billing-worker` per the provider's token profile |

Audience and scope complement each other. Audience restricts **where** the token is accepted; scope restricts **which types of actions** the token can authorize. A token with the correct `aud` but insufficient scope must still be rejected for that action. A token with scope `invoice.read` whose audience is the Inventory API must likewise not be accepted by the Billing API.

## Why is a separate audience needed per service?

In distributed systems, a workload may call multiple APIs over internal networks, service meshes, API gateways, or message-driven workflows. If every API accepts the same broad audience token such as `company-services`, a token exposed at one component can expand the attack surface across many services.

Binding audience per resource helps:

- **Limit blast radius of leaked tokens:** a token issued for API A cannot be used at API B.
- **Prevent token substitution:** resource servers reject tokens with valid signatures that were issued for another audience.
- **Constrain permissions per service:** scopes are granted per the target API's functions rather than aggregating permissions across the whole system.
- **Separate lifecycles and policies:** each resource can set its own TTL, client authentication requirements, sender constraints, and revocation policies.
- **Support auditing:** logs can pinpoint which workload called which resource using which permissions.
- **Reduce lateral impact when a service is compromised:** attackers struggle to reuse stolen tokens to move laterally to other APIs.

Internal networks should not be treated as trust boundaries. A request arriving from an internal subnet, cluster, or service mesh still requires a token with matching issuer, audience, lifetime, and permissions. Every resource server must independently verify request credentials per its security contract.

## Requesting a specific resource when obtaining a token

With the Client Credentials Grant, the workload authenticates the client with the authorization server and requests an access token for a resource. When the authorization server supports RFC 8707, the client can pass the `resource` parameter to specify the target API.

Illustrative request example:

```http
POST /token HTTP/1.1
Host: id.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic BASE64_CLIENT_CREDENTIALS

grant_type=client_credentials&
scope=invoice.read&
resource=https%3A%2F%2Fbilling.example.com
```

In practice, confidential clients should use registered strong client authentication methods such as `private_key_jwt` or mTLS if supported by the provider, rather than necessarily using HTTP Basic. `resource` must be a resource-identifying URI accepted by the authorization server. Clients must not supply arbitrary resources and assume the server will issue tokens for them.

The authorization server must:

1. Authenticate the client and resolve the exact client registration.
2. Check whether the `client_credentials` grant type is allowed.
3. Verify the resource URI is within the set of resources the client is permitted to request.
4. Apply policy to constrain scopes by client, resource, tenant, and current state.
5. Issue an access token bound to the selected resource via the appropriate audience or equivalent internal mechanism.
6. Return the token and actual granted scopes; never silently grant extra permissions beyond request and policy.

Example token response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "ACCESS_TOKEN_FOR_BILLING",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "invoice.read"
}
```

This is an illustrative response. The access token may be a JWT or an opaque string; clients should not assume the format or decode the token themselves to make permission decisions. Resource servers and authorization servers must adhere to the agreed token profile.

## One workload, multiple resources: obtain separate tokens

Suppose `billing-worker` needs to read invoices and look up inventory. The two APIs are independent resources:

| Resource | Minimal scope | Intended audience |
| --- | --- | --- |
| Billing API | `invoice.read` | `https://billing.example.com` |
| Inventory API | `stock.read` | `https://inventory.example.com` |

The client performs two separate token requests:

```http
POST /token
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
scope=invoice.read&
resource=https%3A%2F%2Fbilling.example.com
```

```http
POST /token
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
scope=stock.read&
resource=https%3A%2F%2Finventory.example.com
```

The authorization server can issue two distinct tokens. The first token is accepted only by the Billing API; the second token is accepted only by the Inventory API. The client caches tokens separately per resource and never mixes them.

```mermaid
flowchart TD
    W[billing-worker] -->|client credentials + resource Billing| AS[Authorization server]
    AS -->|Token: aud Billing, scope invoice.read| TB[Billing access token]
    W -->|client credentials + resource Inventory| AS
    AS -->|Token: aud Inventory, scope stock.read| TI[Inventory access token]
    TB -->|Authorization: Bearer| B[Billing API]
    TI -->|Authorization: Bearer| I[Inventory API]
    TB -.->|aud mismatch| I
    TI -.->|aud mismatch| B
```

If the provider does not support `resource`, both sides need another convention to bind tokens to APIs, such as separate client registrations per resource or audience mappings configured at the authorization server. Do not skip audience validation simply because a provider lacks support for the `resource` parameter.

## Audience in JWT access tokens

If the authorization server issues JWT access tokens under a suitable profile, the resource server can identify audience via the `aud` claim. Illustrative payload for a Billing API access token:

```json
{
  "iss": "https://id.example.com/",
  "sub": "billing-worker",
  "client_id": "billing-worker",
  "aud": ["https://billing.example.com"],
  "scope": "invoice.read",
  "iat": 1796385000,
  "exp": 1796385300,
  "jti": "at-9f3b2d"
}
```

Actual claims and structure depend on the access token profile and provider. RFC 9068 describes the JWT Profile for OAuth 2.0 Access Tokens; some providers use different claim names or structures. Resource servers must enforce the exact agreed contract instead of assuming every access token shares the same payload.

Upon receiving a JWT access token, the Billing API must check at a minimum:

- Valid signature under the issuer's trusted keys and allowed algorithms.
- `iss` matches the configured authorization server.
- `aud` contains the exact Billing API identifier; do not accept merely because the token carries another audience within the same organization.
- `exp` has not expired; check `nbf` if present and handle small clock skew.
- Scopes contain `invoice.read` for the read-invoices endpoint.
- Client/workload is permitted to use that grant and resource per policy; verify tenant or extra claims if required by the contract.
- Sender-constrained bindings such as mTLS or DPoP are verified if the token was issued under those mechanisms.

Do not check `aud` using substring matching. Compare against configured resource identifiers using the exact representation agreed upon by the authorization server and resource server. If `aud` is an array, at least one element must match an accepted audience; any additional rules must be explicitly defined.

## Audience of opaque access tokens

OAuth does not require access tokens to be JWTs. With opaque tokens, clients typically cannot read claims; the resource server needs to verify the token via an introspection endpoint or an internal verification mechanism provided by the authorization server.

Illustrative introspection response:

```json
{
  "active": true,
  "client_id": "billing-worker",
  "scope": "invoice.read",
  "aud": ["https://billing.example.com"],
  "exp": 1796385300,
  "iss": "https://id.example.com/"
}
```

The response format depends on the authorization server and deployment profile. If introspection does not return `aud`, the resource server must rely on another trust contract to determine whether the token is intended for it; do not infer it from client ID or scope. The resource server must also verify that the introspection endpoint is a trusted endpoint, authenticate itself as required, and reject requests when `active=false`.

Introspection can introduce extra latency and dependency on authorization server availability. Results can be cached briefly per policy, though caching too long delays revocation enforcement. With opaque tokens, cache keys must protect token values and avoid logging tokens.

## Resource Indicators and normalizing resource URIs

RFC 8707 defines the `resource` parameter as an absolute URI identifying a resource. An authorization request or token request may contain one or more `resource` values depending on provider support and policy. The authorization server can use these values to issue tokens with appropriate audiences.

Points to standardize:

- Use stable resource identifiers, not arbitrary caller-supplied endpoint URLs.
- Register or allowlist the resources each client is permitted to request.
- Define exact scheme, host, port, path, and trailing `/` handling; avoid substring matching or ambiguous normalization.
- Do not treat all URLs on the same domain as the same resource if they belong to APIs with different security boundaries.
- If an API has multiple versions or tenants, clarify whether audience represents the whole API or individual resources/tenants; never allow clients to pick audiences to cross tenant boundaries.
- Do not use `resource` as a scope. Resource identifies the target; scope identifies permissions.

For example, `https://api.example.com/billing` and `https://api.example.com/admin` may belong to two different privilege zones. If the organization uses the same audience for both, the API must enforce endpoint scopes and policies strictly enough. If stronger isolation is needed, separate resources/audiences can be registered. The decision depends on the threat model and how API boundaries are structured.

## Resource servers must verify tokens independently

Just because the authorization server issued a token does not mean every API in the system is allowed to accept it. Every resource server must verify tokens at its request boundary, even when requests arrive from an API gateway or internal network.

Reference verification workflow:

1. Identify which credential type the endpoint accepts; APIs must not accept ID tokens in place of access tokens.
2. Verify the token per the agreed profile: signature/JWKS for JWTs or introspection for opaque tokens.
3. Check issuer and active status.
4. Check whether audience includes the current resource server.
5. Check expiration and temporal constraints.
6. Check required scopes/permissions for the endpoint.
7. Check client/workload identity, tenant, subject, or sender constraints if required by policy.
8. Check permissions on the specific resource—for example, which tenant an invoice belongs to and whether the workload can read it.
9. Record minimal audit details with client identity, audience, scope, and outcome; never log the token.

Having the right audience is only one condition. A token with the right `aud` and `scope=invoice.read` still does not necessarily grant access to read every invoice. The API must verify tenant, ownership, business state, and data access policies.

## Multi-service call chains

A common architecture has service A calling service B, which then calls service C. Do not blindly forward the same bearer token across the entire chain. The initial token may have been issued for B; C needs a token whose audience is C with appropriate scopes.

Two common patterns exist:

- **Dedicated workload identity:** B authenticates itself with the authorization server and obtains a token targeting C. This fits when C needs to know B is the direct caller.
- **Token exchange/delegation:** if the original caller's context must be propagated, the system can use OAuth Token Exchange per RFC 8693 to exchange the incoming token for a new token targeting C, with subject/actor and audience constrained per policy.

Never copy A's token over to C if the token's audience is only for B. If B receives a token with `aud=B` and forwards it to C, C must reject it. Nor does token exchange automatically validate all permissions; the authorization server must verify the subject token, actor, target audience, scope, and policy before issuing a new token.

```mermaid
sequenceDiagram
    participant A as Order service
    participant B as Billing service
    participant AS as Authorization server
    participant C as Ledger API
    A->>B: Request with token aud=Billing
    B->>B: Verify token aud=Billing and scope
    B->>AS: Client authentication, request resource=Ledger
    AS->>AS: Verify B is allowed to call Ledger with required scope
    AS-->>B: Access token aud=Ledger
    B->>C: Request with token aud=Ledger
    C->>C: Verify issuer, audience, scope, and policy
    C-->>B: Allowed result
    B-->>A: Business result
```

If preserving the original user context across the service chain is required, use an explicitly designed delegation/token exchange model. Do not use Client Credentials to fake user context; Client Credentials represents the client/workload, not a signed-in user.

## API gateways do not replace audience validation at services

A gateway can verify access tokens at the edge, route requests, and enforce shared policies. However, if backend services can be called directly over an internal network or another path, backends still need to verify tokens and their own audiences. If a gateway forwards a token whose audience is the gateway to a backend, the backend should not accept that token unless the token was explicitly issued for the backend or another protected trust contract exists.

Design options:

- Issue tokens with audiences for individual backend services; the gateway passes the appropriate token per target.
- Use the gateway/BFF as a token-exchange point, then issue or request tokens targeting the backend.
- Use mTLS or workload identity to authenticate the channel between gateway and backend, combined with explicit internal authorization.
- Block unauthorized direct access at the network layer while keeping token verification on the backend as defense in depth.

Never use client-supplied headers like `X-User`, `X-Client-ID`, or `X-Audience` as proof of identity unless the gateway strips external values and sets them over a trusted channel.

## Multi-audience tokens and trust boundaries

A JWT can express `aud` as a string or an array. Having multiple audiences in a token is not inherently wrong, but it expands the number of resource servers that can accept the token. Issue multi-audience tokens only when there is a clear architectural reason and all listed resource servers share compatible trust models, policies, and lifecycles.

Avoid creating tokens with a shared audience for "all APIs" solely to cut down on token endpoint calls. If the Billing API and Admin API have different data, sensitivity levels, or owners, separate audiences and scopes. If multiple audiences are unavoidable, audit every resource server in the list, evaluate the impact if one service is compromised, and plan coordinated revocation.

## Risks when audience and resource are unbound

| Design flaw | Risk | Remediation |
| --- | --- | --- |
| Every API accepts the same generic audience | A token exposed at one API can call other APIs. | Separate audiences per resource or service group sharing trust boundaries. |
| API does not check `aud` | Tokens issued for other clients/APIs may be accepted. | Every resource server strictly validates audience. |
| Client sends uncontrolled resource URIs | Can request tokens for resources outside registration scope. | Authorization server allowlists resources per client and policy. |
| Checking scope only, ignoring audience | Identical scopes on two APIs can cause token confusion. | Simultaneously check issuer, audience, scope, and policy. |
| Reusing one token across a service chain | Token can be misused out of target or gain unintended scope. | Obtain separate tokens per workload/resource or use token exchange. |
| Gateway validates, but backend trusts all internal requests | Direct paths can bypass gateway controls. | Backend verifies tokens and its own audience. |
| Treating matching audience as access to all records | May expose cross-tenant or unauthorized data. | Check tenant, subject, ownership, and resource policies. |
| Opaque token without introspection | Resource server cannot know status, audience, or actual scopes. | Use introspection or a trusted verification contract. |
| Token carries unnecessary multiple audiences | Expands where the token is accepted. | Grant minimal audience and split tokens across security boundaries. |

## Designing resource-scoped token caching

Workloads often cache access tokens to avoid calling the token endpoint on every API request. The cache must separate entries by resource and scope; never use a single `currentAccessToken` variable for all APIs.

Reference cache key:

```text
(client_id, resource, normalized_scope_set, tenant, sender_constraint)
```

Cache records should hold the token, expiration timestamp, actual granted scopes, and metadata needed to select the right resource. Tokens must be protected in memory or appropriate storage and never logged. Near expiration, the workload can obtain a new token for the exact resource; never modify `aud` or claims inside a token yourself.

If the provider grants fewer scopes than requested, the client must store the actual scopes and avoid using the token for ungranted functions. If a resource request is denied, do not fall back to a broader-audience token. When client registration or policy changes, caches may need invalidation via events or TTL.

## Testing audience and resource enforcement

Test both valid flows and tokens used against the wrong target:

| Scenario | Expected outcome |
| --- | --- |
| Token `aud=Billing`, calling Billing API with valid scope | Accepted if signature/active status and other policies are valid. |
| Token `aud=Billing`, calling Inventory API | Rejected due to audience mismatch. |
| Token `aud=Inventory`, calling Billing API | Rejected due to audience mismatch. |
| Token has right audience, lacks endpoint scope | Access to the action denied. |
| Token has right scope, wrong audience | Rejected. |
| Client requests resource outside allowlist | Authorization server rejects request or denies token for that resource. |
| Similar resource URI with different host/path | Not treated as a match; enforce exact resource identifier rules. |
| Expired JWT or invalid signature | Token rejected. |
| Opaque token with `active=false` | Token rejected. |
| Token revoked while introspection cache is still valid | Behavior must stay within the designed and tested revocation latency; shorten cache TTL if faster revocation is needed. |
| Gateway token forwarded to backend not in audience | Backend rejects. |
| Token exchange requests an audience outside policy | Authorization server rejects the exchange. |

Testing should cover direct backend requests, requests through gateways, multiple resource server instances, and token/introspection caching scenarios. Confirm logs contain no bearer tokens and audience errors do not leak sensitive data.

## End-to-end example: billing worker calling two APIs

A payment service needs to retrieve inventory information before creating an invoice. `billing-worker` has its own client registration and is allowed to call two resources with two different scope sets.

1. The workload authenticates with the authorization server using its registered client authentication.
2. The workload requests a token for `https://inventory.example.com` with scope `stock.read`.
3. The authorization server verifies the client is permitted to request that resource and scope, then issues a token intended for the Inventory API.
4. The workload calls the Inventory API. The API verifies token, audience, scope, and data access policy.
5. The workload requests a separate token for `https://billing.example.com` with scope `invoice.create`.
6. The authorization server issues a token intended for the Billing API.
7. The workload sends the second token to the Billing API; the API checks audience, scope, and invoice creation policy.
8. If either token is mistakenly sent to the other API, that API rejects it due to audience mismatch.

This design clarifies which workload calls which API and which permissions are exercised. If one API is compromised and its token is exposed, that token cannot automatically be used to call the other API.

## M2M design checklist

| Area | Question to confirm |
| --- | --- |
| Workload identity | Does each service have its own client identity and securely managed credentials? |
| Resource registry | Are resource URIs stable, registered, and allowlisted per client? |
| Audience | Does the token have an audience dedicated to the resource server receiving it? |
| Scope | Are scopes limited per API and to the minimum required actions? |
| Token format | Does the API know which profile to use to verify JWTs or introspect opaque tokens? |
| Issuer/time | Does the API check issuer, expiration, and token status? |
| Tenant/data | Does the API enforce tenant, ownership, and per-resource permissions? |
| Multi-hop | Is the token forwarded to services not in its audience? Is token exchange needed? |
| Gateway | Does the backend independently verify tokens when directly reachable? |
| Cache | Is the token cache separated by resource, scope, tenant, and sender constraint? |
| Revocation | Do revocation latency and introspection cache meet operational requirements? |
| Audit | Do logs record client, resource, audience, scope, and outcome without leaking tokens? |

## Common implementation mistakes

- **Using one token for all APIs.** Split tokens by resource/audience when services have separate trust boundaries.
- **Treating scopes as a substitute for audience.** Scopes do not identify which API the token is sent to; verify both audience and scope.
- **Treating resource URI as scope.** Resource identifies the target, scope identifies the action; manage them separately.
- **Letting clients pick arbitrary resources.** The authorization server must allowlist resources per client registration and policy.
- **Using overly broad generic audiences.** Share audiences across APIs only when trust models and policies are compatible.
- **Forwarding bearer tokens across every hop.** Obtain tokens for the target service or use controlled token exchange.
- **Relying solely on an API gateway.** Resource servers must independently verify tokens if direct call paths or separate trust boundaries exist.
- **Verifying only token signatures.** Must check issuer, audience, expiration, scope, client identity, and resource permissions.
- **Using ID tokens to call M2M APIs.** APIs need access tokens issued for their audience; ID tokens are for OIDC clients.
- **Caching tokens without distinguishing resources.** Cache keys must include resource and scope to avoid using the wrong token.

In M2M, every access token should be bound to its intended resource server and carry only the scopes needed for that service. Clients request only registered resources; the authorization server authenticates clients and enforces policy before issuing tokens; resource servers verify issuer, audience, expiration, scopes, and permissions on specific data. When a workload calls multiple APIs or crosses multiple services, use target-specific tokens or controlled token exchange. This binding reduces token misuse, limits lateral movement, and helps each service maintain clear authorization boundaries.
