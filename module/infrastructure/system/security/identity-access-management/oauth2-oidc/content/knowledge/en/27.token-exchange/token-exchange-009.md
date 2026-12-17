# Do Not Arbitrarily Forward Bearer Tokens Across Multiple APIs

## Context and Objectives

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, in the **Token Exchange** chapter. The module helps learners distinguish OAuth 2.0 for authorization from OpenID Connect for authentication, and study authorization code, PKCE, scope, access tokens and ID tokens, token verification, session management, consent, refresh, revocation, and defense against attacks across web, mobile, and service applications.

This is protocol-level security knowledge applicable across multiple platforms. The content does not depend on Java, Spring, or Spring Security.

In a multi-API architecture, a service often receives an access token from a client and then calls another service. The simplest approach is forwarding the incoming bearer token unchanged to the next API. This approach is only appropriate when the token was genuinely issued for the target API, the token's permissions match, and trust policy permits forwarding. If the token is intended only for the first API, has overly broad permissions, or carries unsuitable identities/claims, forwarding it can expose the token and expand access scope.

A bearer token is a credential: any party holding the token can use it within the boundaries accepted by resource servers. If an API receives a token and forwards it to many other APIs, the token can spread across logs, traces, proxies, queues, or systems with varying protection levels. Downstream services might also inadvertently accept tokens not issued for them.

OAuth 2.0 Token Exchange under RFC 8693 provides a way for a client to exchange an incoming security token for a new token suited to the next access target or authorization context. The Authorization Server verifies the incoming token, client/actor identity, and policy; it can then issue a new token with audience/resource, scope, and lifetime restricted to the target API.

After this lesson, learners will be able to:

- Explain the risks of forwarding bearer tokens across multiple APIs.
- Identify when token forwarding is permitted and when token exchange is required.
- Describe the Token Exchange Grant under RFC 8693 and its key parameters.
- Distinguish `subject_token` from `actor_token`, as well as delegation from impersonation.
- Restrict new tokens by audience/resource, scope, client, and policy.
- Design token validation at each trust boundary and prevent confused-deputy and token-laundering attacks.

## Why Not Arbitrarily Forward Bearer Tokens?

Suppose a Browser calls an API Gateway, the gateway calls Orders API, and Orders API calls Inventory API. If every service receives the exact same access token, that token must be issued with an audience and permissions covering all resource servers. This easily leads to tokens with broad audiences, large scopes, and longer lifetimes than necessary.

Key risks:

1. **Audience mismatch**: a token issued for API A is accepted by API B because B checks only signature or issuer without verifying `aud`.
2. **Over-privilege**: the incoming token's permissions are broader than what the downstream service needs.
3. **Credential propagation**: every additional service becomes another place where the bearer token can leak via logs, traces, crash dumps, proxies, or telemetry.
4. **Confused deputy**: a highly privileged service uses a caller-supplied token to perform an action the caller is not permitted to request.
5. **Identity ambiguity**: downstream APIs cannot distinguish the end user, intermediary services, and the client actually executing the action.
6. **Difficult revocation**: the token is copied across multiple systems, making it hard to identify where it resides and where to block it when permissions are revoked.

### Token Forwarding Is Not Always Wrong

Forwarding an existing access token is acceptable if the architecture and Authorization Server intentionally issued that token for the downstream API, the audience/resource covers the exact target, the scope is sufficiently narrow, and all parties belong to an approved trust boundary. This is often referred to as token propagation or bearer-token forwarding.

Do not forward a token merely because it "is currently valid" or the next API accepts it. A valid signature does not prove a token was intended for the target API. If API B needs its own permissions or audience, use Token Exchange or an appropriate authorization mechanism to obtain a dedicated token for B.

## Token Exchange under RFC 8693

OAuth 2.0 Token Exchange defines a grant extension allowing a client to send an existing security token to the Token Endpoint and request a new token. Incoming tokens may represent a user, a client, or an actor depending on token type and policy. The Authorization Server decides whether to trust the incoming token and whether to issue a new token.

`grant_type` value:

```text
urn:ietf:params:oauth:grant-type:token-exchange
```

Key parameters:

| Parameter | Meaning |
|---|---|
| `grant_type` | Specifies the Token Exchange Grant. |
| `subject_token` | Security token representing the subject on whose behalf the client wants to act. |
| `subject_token_type` | URN describing the type of `subject_token`, e.g., access token, JWT, or SAML 2.0 assertion per supported types. |
| `actor_token` | Optional token representing the actor performing the exchange/delegation on behalf of the subject. |
| `actor_token_type` | URN describing the type of `actor_token`; must be sent when `actor_token` is present. |
| `requested_token_type` | Type of token the client wants to receive, if supported by the Authorization Server. |
| `audience` | One or more intended audiences of the new token, as supported by the server. |
| `resource` | Resource indicator identifying the target resource server per RFC 8707, if supported. |
| `scope` | Scope the client requests for the new token; the server grants only what policy permits. |

`subject_token` and `actor_token` are not two names for the same value. The subject is the entity whose permissions are being exercised; the actor is the party performing that action. The actor token is optional depending on the delegation model and Authorization Server policy.

## Token Exchange Flow

```mermaid
sequenceDiagram
    participant C as Client / Service A
    participant AS as Authorization Server
    participant B as Downstream API B
    C->>AS: Token Exchange: subject_token + audience/resource + scope
    Note over C,AS: Client authentication if registration requires
    AS->>AS: Validate subject token and actor/client
    AS->>AS: Evaluate trust, delegation, and authorization policy
    AS-->>C: New token for API B
    C->>B: Request with new token
    B->>B: Validate issuer, audience, expiry, scope, and policy
    B-->>C: Response
```

Token exchange happens at the Authorization Server / Token Endpoint, not at the downstream API. API B does not need to receive API A's incoming token if a new token is issued for B. API B must still verify the new token according to its own profile and policies.

## Example Token Exchange Request

An Orders API receives an access token representing a user. Orders API needs to call Inventory API to read inventory. The initial token has audience `orders-api`; that token should not be sent unchanged to `inventory-api` if it was not issued for Inventory API.

Orders API sends an exchange request to the Token Endpoint:

```http
POST /token HTTP/1.1
Host: identity.example
Authorization: Basic <orders-service-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Atoken-exchange&subject_token=<incoming-access-token>&subject_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token&requested_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token&resource=https%3A%2F%2Finventory.example%2Fapi&scope=inventory.read
```

This is an illustrative example. The Authorization Server must support RFC 8693 and the corresponding `resource`/`scope` parameters. If Orders API is a confidential client, it authenticates using its registered method. Never embed client secrets in browsers or public client applications.

The Authorization Server must:

1. Authenticate the Orders API / client sending the request.
2. Verify `subject_token`: issuer, signature or validation mechanism, lifetime, audience, and status per policy.
3. Identify the subject in the incoming token and the permissions granted to that subject.
4. Verify whether the client is permitted to exchange that token and call Inventory API.
5. Check that `resource`/audience and scope `inventory.read` are within approved policy.
6. Issue a new token with appropriate permissions and lifetime, or reject if policy disallows it.

Example response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "access_token": "eyJ...new-token-for-inventory...",
  "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "inventory.read"
}
```

In a Token Exchange response, `access_token` holds the issued security token; `issued_token_type` indicates the actual token type. The client must use the token according to its agreed type and purpose. The 300-second lifetime is an example, not an RFC-mandated value.

## Subject, Actor, and Authorization Context

### `subject_token`

`subject_token` represents the subject on whose behalf the client wants a new token. In delegated user access, the subject is usually an authenticated End-User. In other models, the subject may be a workload or principal permitted by policy.

The Authorization Server must verify incoming tokens by token type and trust relationship. Never accept a JWT merely because its payload decodes; verify signature, issuer, audience, expiration, and appropriate status. For opaque tokens, a validation mechanism such as introspection or trusted lookup is required.

### `actor_token`

`actor_token` represents the actor performing the action. For instance, Orders API can exchange a user's token to call Inventory API. The user is the subject; Orders service is the actor.

If an actor token is sent, the Authorization Server must verify it and assess whether the actor is permitted to act on behalf of the subject for the requested resource/scope. Never trust an `actor_id` self-sent by the client in a form body unless proven by a verified token or credential.

### The `act` Claim and Delegation Chain

An issued token may carry the `act` claim per RFC 8693 to represent the actor. This claim is a JSON object, typically containing `sub` to identify the actor; it can be nested to represent a delegation chain when supported by the deployment profile.

Illustrative example:

```json
{
  "iss": "https://identity.example",
  "sub": "user-1842",
  "aud": "https://inventory.example/api",
  "scope": "inventory.read",
  "act": {
    "sub": "orders-service"
  },
  "exp": 1893453000
}
```

The token represents `user-1842` as subject, `orders-service` as actor, and Inventory API as audience. Actual structure depends on the Authorization Server's policy/claim profile. Target APIs should trust the `act` claim only after verifying the token from a trusted issuer.

### Delegation and Impersonation

Two common models:

| Model | Meaning | How subject/actor are interpreted |
|---|---|---|
| Delegation | An actor performs an action on behalf of a subject and the actor's identity remains represented | Subject is the party being represented; actor is the service/person acting. The token may carry `act` to preserve the actor trail. |
| Impersonation | A service operates with the subject's identity per policy, without representing the actor as an independent principal in the issued token | Downstream may see only the subject; impersonation must be restricted and audited at the Authorization Server/service chain. |

Token Exchange does not by itself grant impersonation or delegation rights. The Authorization Server must have policies specifying which clients can exchange which subject token types, which actors may act for whom, which resources, and which scopes. Exact claim semantics and policies depend on the profile and agreement among parties.

Do not use impersonation to hide the actor in audit logs. If downstream needs to know which service actually made the call, preserve actor context using verified claims or trusted metadata/auditing.

## Restricting the New Token by Audience, Resource, and Scope

The goal of exchanging is to create a token suited to the next target, not an all-powerful bearer token.

- **Audience**: the new token is intended only for the target resource server to be called.
- **Resource**: specifies the concrete API/resource per RFC 8707 if supported by the Authorization Server.
- **Scope**: requests only minimum actions—e.g., `inventory.read`, not `inventory.admin` if unneeded.
- **Expiration**: short lifetime suited to risk level and time required for the downstream call.
- **Subject/actor**: preserves proper subject and actor per the approved delegation model.
- **Client**: only authenticated, policy-authorized clients may exchange incoming tokens.

The new token must not expand permissions beyond what the subject/client can delegate. The Authorization Server may apply additional constraints by client, tenant, resource, grant, incoming token type, and request context.

### Audience and Resource Cannot Be Skipped

Example initial token:

```json
{
  "iss": "https://identity.example",
  "sub": "user-1842",
  "aud": "orders-api",
  "scope": "orders.read orders.create inventory.read inventory.write",
  "exp": 1893456300
}
```

Orders API must not assume this token can be sent to every API simply because the payload includes `inventory.read`. If `aud` is only `orders-api`, Inventory API must reject the token. The Authorization Server can exchange it for a new token:

```json
{
  "iss": "https://identity.example",
  "sub": "user-1842",
  "aud": "inventory-api",
  "scope": "inventory.read",
  "act": {
    "sub": "orders-service"
  },
  "exp": 1893453000
}
```

The new token restricts audience and scope to the target API. Inventory API must still verify signature, issuer, audience, lifetime, token status, and permissions on specific resources.

## Token Exchange Is Not the Refresh Token Grant

The Refresh Token Grant uses a refresh token to obtain a new access token under an existing grant, typically continuing permissions already granted to the client. Token Exchange uses a security token as input to request another token suited to a new resource, audience, or authorization context.

| Aspect | Refresh Token Grant | Token Exchange Grant |
|---|---|---|
| Goal | Renew previously granted access | Convert a token into one suited for a different context/target |
| Primary input parameter | `refresh_token` | `subject_token` and `subject_token_type`, optionally actor token |
| Access target | Usually continues the grant's resource/scope | Can request a different audience/resource and scope within policy limits |
| User interaction needed? | Usually not if the refresh token remains valid | Not necessarily; Authorization Server enforces trust/delegation policy |
| Used to solve | Expired access token | Token needing to go to a downstream API or convert from one security token type to another |

Do not use a refresh token as a subject token merely because it is a token. Use only token types supported by the Authorization Server and allowed by policy. Refresh tokens are sensitive credentials and must never be sent to resource servers.

## Token Exchange Is Not the Client Credentials Grant

The Client Credentials Grant issues access tokens to the client/service principal itself, without representing a user. Token Exchange can retain the subject of a user or another principal and add actor context.

| Scenario | Suitable mechanism |
|---|---|
| Service calls API using the service's own permissions, no user involved | Client Credentials Grant or workload identity |
| Service calls API on behalf of an authenticated user | Token Exchange / delegation if supported by Authorization Server and permitted by policy |
| Access token expired, new token needed under same grant | Refresh Token Grant if client was issued a refresh token |
| External token (e.g., assertion from federated system) needs conversion to internal token | Token Exchange if subject token type and trust relationship are supported |

Do not spoof a user by attaching `sub` to a Client Credentials request. If user context must be retained, use an explicitly designed delegation/token exchange mechanism.

## Controlling Trust Boundaries and Preventing Confused Deputy

Token Exchange opens up the ability to convert security contexts, so the Authorization Server requires strict policies. If any client can send a user's token and ask for a token with broad scopes for any API, token exchange becomes a privilege escalation path.

Required controls:

1. **Client authentication**: verify the client at the Token Endpoint per registration; public clients must not be assumed to have secrets.
2. **Subject token validation**: verify issuer, signature/introspection, audience, lifetime, token type, and revocation status.
3. **Actor validation**: if `actor_token` is present, verify the actor and its permission to act on behalf of the subject.
4. **Trust mapping**: accept only trusted issuers, token types, and subject namespaces; never automatically trust tokens from other domains.
5. **Delegation policy**: specify which clients may act on behalf of which subjects, for which resources/actions, and for how long.
6. **Least privilege**: constrain requested audience, resource, scope, expiration, and token type.
7. **Token type separation**: do not accept ID Tokens, access tokens, or assertions interchangeably unless permitted by profile.
8. **Auditing**: record subject, actor, client, resource, granted scope, policy outcome, and correlation ID; never log raw bearer tokens.

### Preventing Token Laundering

Token laundering happens when a service uses its own permissions or trust to exchange an incoming token for a token with broader privileges that the original subject/client was not allowed to hold. For example, Orders API is only permitted to read inventory, yet sends an exchange request asking for `inventory.admin`.

The Authorization Server must not trust only the client's `scope` request. It must compute maximum permissions from the subject grant, client policy, actor permissions, resource policy, and initial consent/authorization. The returned scope must be what is actually granted, which may be narrower than requested.

### Preventing Token Substitution

Do not accept an incoming token solely because it has a valid signature. Verify:

- The token was issued by an issuer trusted for exchange purposes.
- The token type matches `subject_token_type`.
- The incoming token's audience matches the client/flow allowed to exchange it.
- Subject and actor are not swapped between transactions.
- The token is not expired, revoked, or replayed per policy.
- Target `resource`/audience is in the allowlist of the client and delegation relationship.

## Downstream Resource Servers Must Verify the New Token

Token exchange does not make downstream APIs automatically trust the new token. The target API must treat it like any other access token:

1. Verify signature or introspection per token type.
2. Verify `iss` is a trusted issuer.
3. Verify `aud`/resource includes the target API itself.
4. Verify `exp`, `nbf`, and revocation status if required by the architecture.
5. Verify required scopes/permissions.
6. If policy uses delegation, read verified actor context and distinguish it from subject.
7. Verify tenant, ownership, and object-specific permissions.
8. Record audit logs able to identify both subject and actor when required.

An API should not accept an exchanged token merely because an `act` claim is present. That claim must reside in a verified token from a trusted issuer with semantics agreed upon by both sides.

## Error Handling and Operations

| Scenario | Appropriate behavior |
|---|---|
| Subject token expired / invalid | Reject exchange; client must obtain a valid incoming token via the original flow. |
| Subject token wrong issuer or audience | Reject because it does not belong to an allowed trust relationship/flow. |
| Client not permitted to exchange | Return appropriate OAuth error such as `unauthorized_client` or policy error per profile; do not expose sensitive details. |
| Scope/resource exceeds policy | Reject or grant only permitted subset if semantics and client handle it clearly; never silently grant broad permissions. |
| Actor token invalid | Reject delegation request; do not drop the actor to fall back to impersonation. |
| Unsupported token type | Return `unsupported_token_type` error per RFC 8693. |
| Authorization Server unavailable | Do not forward the incoming token to the target API as a fallback if audience/policy disallows it. |
| New token rejected downstream | Check issuer/audience/scope/actor mapping and trust config; never loosen policy arbitrarily. |

Do not log subject tokens, actor tokens, client secrets, or new tokens. Telemetry should record exchange type, client ID, sanitized subject/actor references, target audience, granted scope, latency, and reason code.

## End-to-End Example: API Calling API on Behalf of a User

A user creates an order in an application. The API Gateway passes an access token to the Orders API. The Orders API needs to check inventory at the Inventory API.

1. The user is authenticated by the OP and issued an access token intended for `orders-api`, with scope `orders.create`.
2. Orders API verifies the incoming token, identifies the user as subject and itself as the service principal.
3. Orders API calls the Token Endpoint to exchange `subject_token` with `subject_token_type`, requesting resource `inventory-api` and scope `inventory.read`. If required by policy, Orders API includes the corresponding actor token or client assertion.
4. The Authorization Server checks the subject grant, actor/client, delegation relationship, and maximum permissions. The server issues a new token with `aud=inventory-api`, scope `inventory.read`, short lifetime, and actor context if used by the profile.
5. Orders API calls Inventory API with the new token. Inventory API verifies issuer, audience, expiration, scope, and actor context; then checks permission to read the specific item.
6. Orders API does not forward the `orders-api` token to Inventory API. The incoming token is sent only to the Authorization Server for exchange over a protected back-channel.
7. Audits record the user as subject, Orders API as actor, and Inventory API as target resource.

If the Authorization Server does not support Token Exchange or policy does not allow delegation, Orders API must not arbitrarily forward the incoming token to Inventory API. The architecture must select another approved mechanism, such as Client Credentials for the service's own permissions if business logic does not require representing the user.

## Principles to Remember

- Bearer tokens are credentials; never forward tokens across APIs merely because their signatures are valid or they have not expired.
- Forward only when the token was explicitly issued for the target API, and audience/resource, scope, and trust policy all align.
- OAuth Token Exchange under RFC 8693 exchanges an incoming security token for a new token per Authorization Server policy.
- `subject_token` represents the subject; `actor_token` represents the actor acting on behalf of the subject.
- Delegation preserves actor context; impersonation typically makes downstream see only the subject without an independent actor representation. Policy and auditing must specify this clearly.
- New tokens need target audience/resource, minimum scope, and appropriate lifetime; clients do not decide granted permissions themselves.
- Token Exchange differs from the Refresh Token Grant and Client Credentials Grant; choose the right flow for renewal, user representation, or service-owned permissions.
- The Authorization Server must verify incoming tokens, client, actor, and trust relationships; defend against token laundering, substitution, and confused deputy.
- Downstream APIs must still verify the new token and check permissions on specific resources.
- Without Token Exchange or a delegation policy, never fall back to forwarding incoming tokens across audience/trust boundaries.

## References

- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693.html)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html)
- [RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068.html)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html)
