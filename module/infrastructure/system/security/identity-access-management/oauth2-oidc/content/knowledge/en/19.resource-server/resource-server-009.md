# Never Forward Tokens to Other Services Outside the Audience

An access token is issued to access one or more specific resource servers. When an API receives a token and then calls another service, forwarding that exact token to the downstream service can expose permissions beyond the original intent. The downstream service might accept a token never issued for it, or an intermediary service can inadvertently become a **confused deputy**: using the caller's privileges to perform actions on a resource the original token never targeted.

The key principle is: **send an access token only to resource servers included in the audience for which the token was issued**. If service A needs to call service B on behalf of a user, use a delegation/token-exchange mechanism supported by the authorization server to acquire a new token for B with minimal scope and audience. If A calls B using the workload's own permissions, use a separate service identity. Never forward an ID Token to call an API; an ID Token is meant for the OIDC client to verify login, not as an access token.

In the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, audience restriction limits where a token may be used across multi-API, gateway, and microservice architectures. The principles below apply broadly to web, mobile, and services, independent of Java, Spring, or Spring Security.

## 1. Audience Defines Whom the Token Is For

Inside an access token, the audience (`aud`) identifies the resource server or set of resources the token targets. A resource server must check that the token was issued for itself before using any permissions carried in the token.

For example, the authorization server issues a JWT access token for the Orders API:

```json
{
  "iss": "https://identity.example.com",
  "sub": "user-184",
  "aud": "https://orders.api.example",
  "scope": "orders.read orders.submit",
  "exp": 1796385600
}
```

This token is intended for `https://orders.api.example`. If the Orders API calls the Inventory API, this token does not automatically become valid for the Inventory API. The Inventory API needs a token carrying its own audience, such as `https://inventory.api.example`.

Audience defines the boundary of where a token may be used; scope defines permissions within that boundary. The two checks complement one another:

- **Audience:** Was this token issued for this API?
- **Scope/authorization:** Does this token carry permission to perform the specific action at this API?

A token with `orders.read` whose `aud` is the Inventory API must not be accepted at the Orders API. Likewise, a token with the correct Orders API audience carrying only `orders.read` must not be used to delete orders if that operation requires another permission.

## 2. Risks of Forwarding Bearer Tokens

A Bearer access token can be used by any party holding it, provided the token remains valid and the holder satisfies verification checks. If service A forwards a user's token to B, the token can be exposed through logs, traces, proxies, network errors, or intermediary components. If B accepts the token simply because the signature is valid without checking audience, the token can be misused beyond its original purpose.

Architecture example:

```mermaid
flowchart LR
    U[User] -->|Token aud = Orders API| A[Orders API]
    A -->|Forwards raw token| B[Inventory API]
    B -->|Skips aud check or aud too broad| D[Cross-boundary access]
```

Key risks:

1. **Token leakage:** the token appears in systems that do not need to see it, such as downstream service logs or tracing collectors.
2. **Audience confusion:** API B accepts a token meant for API A because it only verifies signature and expiration.
3. **Privilege propagation:** B receives all scopes from the original token even when it only needs a narrow permission.
4. **Confused deputy:** A can access B with the user's privileges in contexts neither the user nor the AS granted to A/B.
5. **Lateral movement:** a token stolen from one service can be tested across multiple APIs if audience and authorization are not constrained.

Sending the token over HTTPS alone does not solve these issues. TLS protects data in transit; audience restriction and authorization determine where a token is permitted to be used and which actions are allowed.

## 3. Every Resource Server Must Independently Verify Audience

Do not rely on an upstream gateway or calling service having verified the token. Every resource server must enforce a clear token-verification policy for its own API.

For JWT access tokens, a resource server typically must:

1. Accept only configured trusted issuers.
2. Verify the signature with a public key fetched from a trusted source and apply an algorithm allowlist.
3. Check `exp`, `nbf` if present, and relevant time bounds.
4. Check that `aud` contains the exact identifier of the current resource server.
5. Check scopes/permission claims matching the endpoint and action.
6. Check sender constraints if the token is bound to a certificate or key, such as mTLS or DPoP.
7. Enforce business authorization: tenant, resource ownership, account status, and data conditions.

If `aud` is an array, the API must verify that its own identifier lies within the permitted audience set per the active token profile. Never accept a token simply because its audience lists another service in the same system. With opaque tokens, the resource server can use introspection and check the audience/metadata returned by the AS per the integration contract.

### Do Not Skip Audience Because a Gateway Verified the Token

A gateway may validate incoming tokens and route requests. Yet if the backend receives the original token, the backend still must know which API the token was intended for. If the gateway passes internal headers such as `X-User`, `X-Scope`, or `X-Authenticated`, the backend must trust those headers only when the gateway strips client-supplied values and the gateway-to-backend link is authenticated and source-restricted. That forms a separate trust boundary that must be explicitly designed and tested.

## 4. Never Use an ID Token as an Access Token

OIDC adds a user authentication layer atop OAuth 2.0. An ID Token is an assertion about an authentication event intended for an OIDC client; an ID Token's audience is typically the `client_id` of the application that performed the login.

For example, an ID Token may contain:

```json
{
  "iss": "https://identity.example.com",
  "sub": "user-184",
  "aud": "web-client-42",
  "exp": 1796385600
}
```

Here, `aud` is `web-client-42`, not the Orders API or Inventory API. Never send an ID Token in the `Authorization: Bearer` header to call an API. A resource server must receive an access token issued for its own audience and verify it per the access token profile.

Never infer that a valid ID Token means the user is allowed to call an API. An ID Token proves authentication details to the client; an access token represents resource access authorization. Business permissions still must be checked at the resource server.

## 5. When Service A Needs to Call Service B on Behalf of a User

This is the delegation case: a user signs into an application, the application calls API A, and then A needs to call B to complete an operation on the user's behalf. The initial token might target only A. A must not forward that raw token to B if the audience does not include B and the AS did not intentionally authorize that pattern.

The proper solution is **OAuth 2.0 Token Exchange** (RFC 8693) or an equivalent delegation mechanism supported by the AS:

1. The client sends the access token intended for A to A.
2. A validates the token and checks whether the user is allowed to perform the initial action.
3. A authenticates itself to the AS/STS using its registered client authentication.
4. A requests exchanging the incoming token for a new token targeting B, with the required scope and B's audience/resource.
5. The AS validates the incoming token, client A, delegation relationship, and policy; the AS issues a token only if permitted.
6. A calls B using the new token.
7. B validates issuer, signature or introspection, B's audience, expiration, scope, and business permissions.

```mermaid
sequenceDiagram
    actor U as User
    participant C as Client
    participant A as Orders API (A)
    participant AS as Authorization Server / STS
    participant B as Inventory API (B)
    U->>C: Perform order placement
    C->>A: Request + token aud=A
    A->>A: Verify token and permissions at A
    A->>AS: Token exchange: subject_token, audience=B, narrow scope
    AS->>AS: Validate delegation and policy
    AS-->>A: New access token aud=B
    A->>B: Request + token aud=B
    B->>B: Verify aud, scope, and permissions at B
    B-->>A: Result
    A-->>C: Business result
```

The new token narrows permissions at B rather than carrying all permissions of the original token. The AS can preserve subject and actor/delegation context per supported profiles so B knows on whose behalf and by which workload the request is made.

## 6. Token Exchange and Parameters to Understand

RFC 8693 defines Token Exchange, in which a client can submit an input token and request an output token in another context. Depending on AS policy and profile, the request can use:

| Parameter | Role |
| --- | --- |
| `grant_type` | Token Exchange value: `urn:ietf:params:oauth:grant-type:token-exchange`. |
| `subject_token` | Token representing the subject, e.g., the user access token issued for A. |
| `subject_token_type` | Type of the input token. |
| `actor_token` | Token representing the actor performing delegation, if used by the flow. |
| `actor_token_type` | Type of the actor token. |
| `requested_token_type` | Output token type the client wants to receive, if needed. |
| `audience` or `resource` | Resource server the new token targets, depending on AS/profile. |
| `scope` | Minimal permissions needed for the operation at the target service. |

Illustrative request example:

```http
POST /token HTTP/1.1
Host: identity.example.com
Authorization: <client-authentication>
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:token-exchange&
subject_token=<access-token-for-orders-api>&
subject_token_type=urn:ietf:params:oauth:token-type:access_token&
audience=https%3A%2F%2Finventory.api.example&
scope=inventory.read
```

This is an abbreviated example; client authentication, audience/resource, scope, and response details depend on AS configuration. Never assume every authorization server supports RFC 8693 or accepts identical parameters. Some platforms use the name "on-behalf-of" for their own delegation model; understand the provider's exact semantics and constraints.

### Subject and Actor

In delegation, distinguish:

- **Subject:** the user or principal whose permissions are being represented.
- **Actor:** the client/service performing the action on behalf of the subject.

If the AS supports actor context, the output token can carry information enabling B to distinguish the represented user from the service executing the request. Never fabricate an `act` claim or interpret arbitrary claims unless the profile/AS defines it. B must know which issuer is authorized to assert actor information and how to verify integrity.

## 7. When to Use Service Identity Instead of Delegation?

Not every call from A to B needs to carry user identity. If A executes a background task independent of a user, such as periodic catalog synchronization, A should call B using its own workload/client identity.

| Context | Appropriate Mechanism | What Does B Need to Know? |
| --- | --- | --- |
| A calls B on behalf of an acting user | Token exchange/delegation if supported by AS | User subject, actor A, audience B, and permitted scope. |
| A runs a background task not tied to a user | Client credentials or workload identity | Service A identity and minimal service-level permissions. |
| A merely routes a request without needing B's data | No need to send a token to B | B receives no unnecessary credentials. |
| A calls multiple APIs with distinct permissions | Separate tokens per resource/audience | Each API validates a token meant strictly for itself. |

Never use a user's refresh token as a shared credential for background jobs. Likewise, never use client credentials to impersonate user privileges when business logic requires per-user authorization. Select the model based on the accountable principal and required permissions.

## 8. Grant Only the Necessary Audience and Scope

When requesting a token for a downstream service, the client or token-exchange request should specify the minimal resource/audience and scope. The AS must enforce policy rather than blindly trusting client-submitted parameters.

Example of an order placement transaction:

| Service | Audience | Required Scope |
| --- | --- | --- |
| Orders API | `https://orders.api.example` | `orders.submit` |
| Inventory API | `https://inventory.api.example` | `inventory.read`, possibly `inventory.reserve` if required by business logic |
| Payment API | `https://payments.api.example` | `payments.authorize` |

The Orders API does not need a `payments.admin` token simply because it can call the Payment API. The AS must constrain delegation by client A, subject, resource B, scope, tenant, and registered business conditions.

If the AS issues a multi-audience token under an approved design, every resource server in that audience set must still validate the token and enforce its own scopes/authorization. However, multi-audience tokens widen the places where a token can be used; prefer single-resource tokens when the architecture supports them.

## 9. Preventing Token Forwarding to Arbitrary URLs

Another risk is service A forwarding a token to a URL supplied by a request, untrusted configuration, or user input. If A has features that call webhooks, arbitrary URLs, or proxies, an attacker can trick A into sending bearer tokens to an attacker-controlled server.

Mitigations:

- Call downstream services only from a configured, approved endpoint allowlist.
- Never attach access tokens to requests targeting user-supplied URLs.
- Isolate HTTP clients/credentials per resource server; avoid a single interceptor that attaches the same token to every host automatically.
- Inspect redirects: never automatically forward Authorization headers to a different origin. When following redirects, enforce explicit origin policies and strip credentials if the target changes.
- Block SSRF and control DNS/IP/egress per architecture; prevent API proxies from reaching metadata endpoints or unintended internal networks.
- Constrain logs and traces so tokens never appear in downstreams or observability systems.

Never rely on a client-sent hostname to decide audience. Audience must derive from trusted configuration and server-side policy.

## 10. Gateways and Multi-Service Chains

In multi-tier systems, a gateway may receive a token intended for a public API and route the request to a backend. Clearly define whether tokens are issued for backends or strictly for the gateway/edge API.

Patterns that can be used:

1. **Gateway as the sole resource server:** the gateway validates the token, enforces policy, and calls the backend using its own service identity. The backend trusts only the gateway over an authenticated internal channel and does not receive the original user token.
2. **Each backend as a resource server:** the AS issues tokens with the backend's audience, or the gateway exchanges the token for a backend-audience token before calling.
3. **Multi-tier delegation:** each tier receives only a token intended for itself and exchanges it for a new token for the next tier per policy. The AS must validate the actor chain and bound scopes.

Avoid using a single broad-privilege token for all microservices merely to reduce token acquisition calls. If one service is compromised, a broad token can enable lateral movement across multiple APIs.

If the gateway passes identity via internal headers, the gateway must strip any client-supplied headers with the same names, write the verified headers itself, and protect the gateway-to-backend channel with service authentication. The backend must block direct access from untrusted sources or verify tokens independently.

## 11. Token Binding: Reducing the Value of Stolen Tokens

Audience restriction limits where a token can be used. An additional protection layer binds the token to a key or certificate possessed by the client:

- **mTLS-bound access token:** the token is bound to a client certificate; the resource server verifies that the client proves possession of the matching private key.
- **DPoP-bound access token:** the token is bound to a DPoP key; the client sends a per-request proof per the DPoP mechanism, and the resource server validates both proof and binding.

Token binding reduces the ability of someone who steals the raw token string to use it from elsewhere. It does not replace audience restriction, scope, or authorization. When passing tokens between services, ensure the target service possesses the bound key/certificate or acquire a new token bound to that service's credential.

Never forward a sender-constrained token to another service and assume the target service can use it. If A and B have different keys, the AS must issue a token bound to B's key or design delegation accordingly.

## 12. Error Handling and Auditing

When a downstream service rejects a token, A must distinguish audience, scope, expiration, revocation, and system errors. Do not retry sending the original token repeatedly or probe other endpoints to find one that accepts it.

| Outcome | Handling |
| --- | --- |
| B rejects due to `aud` mismatch | Do not resend the original token; request a token for B via the AS or check resource configuration. |
| Token exchange denied | Abort operation; inspect delegation policy, client registration, and user permissions. |
| Insufficient scope | Request minimal scope via an approved flow or reject the feature; never silently elevate privileges. |
| Expired/revoked token | Use valid refresh/exchange mechanisms; do not reuse old tokens. |
| AS/STS unavailable | Apply defined availability policy; do not forward tokens directly to B to bypass the AS. |
| B returns 401/403 | Distinguish invalid credentials from insufficient business permissions; never log tokens. |

Audit logs should record request ID, service principal, a pseudonymous subject or appropriate internal identifier, target audience, requested scope, exchange result, and API operation. Never log access tokens, refresh tokens, assertions, or Authorization headers. Audit data must be sufficient to trace the delegation chain without creating a secondary store of bearer credentials.

## 13. Example: Orders API Calling Inventory and Payment APIs

A user submits an order placement request. The client holds an access token for the Orders API with scope `orders.submit`.

1. Orders API validates the token, its own audience, and the `orders.submit` permission.
2. To check inventory, Orders API asks the AS to exchange the incoming token for a token with Inventory API's audience and `inventory.read` or `inventory.reserve` per business needs.
3. The AS verifies the Orders API client, user subject, audience, and delegation policy, then issues a new token for the Inventory API.
4. Orders API calls Inventory API with the new token; Inventory API verifies its own audience and corresponding scope.
5. To request payment, Orders API executes another token exchange for the Payment API with scope `payments.authorize`.
6. Payment API checks that the token targets itself and enforces transaction rules, amount limits, and anti-fraud controls.
7. Orders API aggregates results and returns the response to the client.

In this flow, the original token is not forwarded across all services. Each resource server receives a token aligned with its own audience and permissions. If a background operation does not need to represent a user, Orders API can use its own workload identity instead of delegation.

## 14. Checklist for Preventing Cross-Audience Token Forwarding

- [ ] Define audience/resource for every API and record it in trusted configuration.
- [ ] Every resource server checks `aud` or audience metadata from introspection.
- [ ] Never send ID Tokens to APIs; use only access tokens issued for the resource server.
- [ ] Never forward raw bearer tokens to another service merely because the token signature is valid.
- [ ] When user delegation is needed, use token exchange/on-behalf-of as supported by the AS.
- [ ] When user context is not needed, use client credentials or separate workload identities.
- [ ] Request minimal audience/resource and scope for downstream tokens.
- [ ] Distinguish subject and actor; validate actor/delegation context per the AS contract.
- [ ] Never derive downstream URLs or audiences from untrusted user input.
- [ ] Never automatically forward Authorization headers across redirects or to different origins.
- [ ] Isolate credentials and HTTP clients per resource; never attach tokens globally to every host.
- [ ] Enforce sender constraints such as mTLS/DPoP if used by the system.
- [ ] Never fail open when token exchange or introspection fails.
- [ ] Audit delegation chains without writing tokens or secrets into logs.

Audience restriction ensures access tokens are used only at the resource servers intended by the AS. When one service must call another, obtain a target-scoped token via delegation/token exchange or use a separate workload identity. Every API must independently verify audience, scope, and business permissions—never forward bearer tokens to services outside their granted scope.
