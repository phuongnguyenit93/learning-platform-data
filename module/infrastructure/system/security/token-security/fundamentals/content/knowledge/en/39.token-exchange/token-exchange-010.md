# New Token Expiration

In **Token Exchange**, an authorization server receives an existing token and issues a different token tailored to the target service, resource, or permission scope. The issued token has its own lifetime. The expiration time of the new token determines whether a resource server is still permitted to accept it, while bounding the window during which delegated authority can continue to be exercised.

A core takeaway is that the new token's identity, audience, scope, and lifetime are decided by the authorization server according to issuance policy. You cannot infer its lifetime merely by looking at the token type or the `exp` field of the input token. RFC 8693 defines the token exchange protocol, while concrete lifetimes are enforced by the authorization server based on policy and authorization context.

## 1. The new token has its own lifecycle

A Token Exchange request typically contains:

- `subject_token`: token representing the subject for whom access is requested, such as a logged-in user.
- `actor_token`: optional token representing the actor performing the action on behalf of the subject, such as an API gateway or service.
- `audience` or `resource`: identifies the target service or resource the new token is aimed at.
- `scope`: permissions the client requests for the new token.
- `requested_token_type`: type of token the client wants to receive, e.g., access token.

The authorization server validates the input token, client identity, delegation relationship, and policy for the target resource. If the request is valid, the server issues a new token. The new token may be a JWT or an opaque token; it may carry a narrower set of claims and permissions than the input token.

For example: a user logs in and receives an access token for the API gateway. The Gateway needs to call the Inventory API. The Gateway submits the user token in an exchange request, specifies Inventory API as the audience, and requests scope `inventory.read`. The authorization server can issue a new access token usable only at the Inventory API and carrying only inventory-read permission.

The new token begins its own lifecycle at the moment of issuance. Its lifetime is set by the authorization server. The input token still being valid is a prerequisite for the authorization server to consider the exchange request; it does not automatically dictate the entire lifetime of the new token.

## 2. Distinguishing `expires_in`, `exp`, and introspection status

Three pieces of information commonly encountered when working with token lifetimes have different meanings:

| Information | Where it appears | Meaning |
|---|---|---|
| `expires_in` | Token response | Lifetime duration of the token, in seconds relative to when the authorization server generated the response. |
| `exp` | JWT claim | Absolute expiration timestamp, represented as a NumericDate (seconds since Unix Epoch). |
| `active` | Introspection response | Indicates whether an opaque token is currently considered active by the authorization server. Expired tokens are typically returned with `active: false`. |

### `expires_in`: returned lifetime duration

Example response of an exchange:

```json
{
  "access_token": "<new-access-token>",
  "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "inventory.read"
}
```

A value of `expires_in: 300` indicates the token has a lifetime of 300 seconds—roughly 5 minutes from when the authorization server created the response. Network transit time also consumes a portion of this window. Clients should not simply add a full 300 seconds from the moment they receive the response and assume the token remains valid until that instant.

`expires_in` is useful for clients scheduling service calls or preparing the next exchange. It is not a claim embedded inside every token type, nor is it an absolute timestamp.

### `exp`: JWT expiration timestamp

With a JWT, the payload may contain the `exp` claim:

```json
{
  "iss": "https://auth.example.com",
  "sub": "user-123",
  "aud": "https://inventory.example.com",
  "iat": 1795453200,
  "exp": 1795453500,
  "scope": "inventory.read",
  "act": {
    "sub": "gateway-service"
  }
}
```

Timestamps in the example only illustrate the NumericDate format. `iat` is the issued-at time; `exp` is the expiration time. Under JWT rules, if a token contains `exp`, the current time must precede `exp` for the token to be accepted. Resource servers may allow a small, bounded clock skew tolerance, but must never use a large leeway that substantially extends the token's lifetime.

Never confuse `iat` with `exp`: knowing when a token was issued does not tell you how long it lives without an expiration timestamp or corresponding lifetime policy. For JWT access tokens adhering to the RFC 9068 profile, the `exp` claim is mandatory. For JWTs in general, inspect the applicable profile and issuance contract.

### Opaque tokens: checking status with the authorization server

Opaque tokens are typically random strings containing no JWT payload for a resource server to decode itself. Resource servers or gateways can call the introspection endpoint per RFC 7662. The authorization server returns `active` and may also return `exp`, `scope`, `aud`, `client_id`, or related metadata.

If `active` is `false`, the resource server must reject the token. If the response includes `exp`, the system should also respect that timestamp. If `exp` is absent, the resource server relies on authorization-server-managed status and the introspection contract; never treat the token as immortal.

## 3. How does the authorization server determine the new token's lifetime?

RFC 8693 describes how to send a Token Exchange request and return results. The protocol does not force every authorization server to use the exact same formula to compute the new token's lifetime. In practice, issuance policies may evaluate multiple factors:

1. **Maximum lifetime per token type:** an internal service access token might live only a few minutes, whereas a token for an interactive session follows a different policy.
2. **Target audience or resource:** a token for a specific API typically has a lifetime and permissions aligned with that API's risk profile.
3. **Granted scope:** sensitive or high-impact permissions may carry shorter lifetimes.
4. **Lifetimes of subject token and actor token:** if policy requires delegated authority not to outlive source tokens, the new token's lifetime must be capped by the remaining validity of the relevant tokens.
5. **Login session and grant:** the new token must respect session expiration, login state, consent, and relevant delegation bounds.
6. **Security context:** client trust level, authentication method, request risk, and operational requirements of the target resource can all affect TTL.

A commonly used policy takes the earliest applicable bound:

```text
new_exp = min(
  now + maximum_ttl_for_target,
  subject_token_exp,
  actor_token_exp,
  session_exp,
  grant_exp
)
```

This is a **recommended policy pattern**, not a mandatory formula prescribed by RFC 8693 for all systems. Include only bounds that actually apply in the calculation. For instance, if no `actor_token` is used, there is no `actor_token_exp` to evaluate. With opaque tokens, the authorization server must look up state and expiration in management data or introspection rather than attempting to decode the token.

Crucially, never treat an unknown expiration as an infinite lifetime. If the authorization server cannot confirm whether the source token or grant remains valid, it must follow verification policy and deny when authorization grounds are insufficient.

### Can the new token outlive the source token?

There is no universal rule that the new token's `exp` must always equal `subject_token`'s `exp`. Token Exchange creates a new token, and its lifetime is decided by the authorization server. Some systems may permit the new token to persist past the source token's expiration if an independent valid grant or session remains active and policy permits it.

However, if the new token represents authority delegated from the source token, allowing the new token to outlive the source token lets privileges persist after the original credential has expired. That is a deliberate security decision that must be bound by explicit grants, sessions, and policies. In typical on-behalf-of models, keep the new token within the validity window of the delegated authority—generally not exceeding the earliest expiration among the related credentials and session.

### Can clients request a TTL via a standard parameter?

RFC 8693 provides `requested_token_type` to specify the desired **token type**. That parameter does not request a lifetime. RFC 8693 also does not define a universal standard parameter for clients to arbitrarily set `expires_in` on the new token. Providers may support proprietary extensions, but clients should use them only when explicitly documented by the authorization server.

The `audience`, `resource`, and `scope` parameters restrict the target or granted permissions; they do not set TTL themselves. Clients must read `expires_in` from the response or follow the lifetime mechanism published by the provider.

## 4. Example of calculating lifetime in an exchange

Suppose the gateway receives a user's access token and requests a new token for the Inventory API. Inventory API policy caps new tokens at 5 minutes maximum.

| Milestone | Timestamp |
|---|---:|
| Gateway sends exchange request | 14:10:00 |
| Subject token expires | 14:12:00 |
| Maximum TTL of Inventory token | 5 minutes |
| Expiration per maximum TTL | 14:15:00 |
| New token expiration under policy bounded by subject token | 14:12:00 |

In this example, the subject token has only 2 minutes remaining. If policy requires the new token not to exceed the subject token's lifetime, the authorization server issues a new token living at most roughly 2 minutes and returns `expires_in` around 120 seconds. Clients must never assume a new token will always live the full 5 minutes merely because the Inventory API's max TTL is 5 minutes.

If the subject token remains valid until 14:30:00 and all other constraints permit, the policy above can issue a new token expiring at 14:15:00, corresponding to a 5-minute TTL. Two exchanges with identical audience and scope may receive different `expires_in` values because their underlying session or source token lifetimes differ.

## 5. Lifecycle of the new token in the system

The flow from exchange until token expiration can be illustrated as follows:

```mermaid
sequenceDiagram
    participant C as Client or Gateway
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>AS: Token Exchange request
    AS->>AS: Verify subject, actor, client, grant, and policy
    AS->>AS: Calculate new token lifetime
    AS-->>C: New token + expires_in
    C->>RS: Call API with new token
    RS->>RS: Verify signature or introspection, audience, scope, exp
    RS-->>C: Accept if token is still valid
    Note over C,RS: Once token expires, subsequent requests are rejected
    C->>AS: Re-exchange if source authority remains valid
    AS-->>C: New token with recalculated lifetime
```

The resource server must independently verify the token according to the agreed token type and profile. For JWTs, verification does not stop at signature validation: check issuer, audience, expiration, not-before if present, token type, and required permissions. For opaque tokens, check status via introspection or an equivalent trusted mechanism.

When the token expires, the resource server rejects requests authenticated with it. The client may perform a new exchange if `subject_token`, `actor_token`, and the underlying grant remain valid. If the source token has expired or been revoked, the client must use a renewal or re-authentication flow permitted by the authorization server. Token Exchange does not automatically refresh source tokens and does not guarantee a refresh token in the response.

## 6. Token Exchange across multiple services

In a multi-service architecture, a token may be exchanged across several hops:

```mermaid
flowchart LR
    U[User token] -->|Exchange: aud Gateway| G[Gateway token]
    G -->|Exchange: aud Inventory| I[Inventory token]
    I -->|Exchange: aud Warehouse| W[Warehouse token]
```

Each exchange produces a token with a specific usage purpose. The Gateway token may be intended only for the gateway; the Inventory token only for the Inventory API; the Warehouse token carries only permissions needed at Warehouse. When moving to the next hop, services should request the narrowest possible audience and scope.

If policy binds lifetimes across the delegation chain, every hop must continue respecting the remaining lifetime of the session and relevant source tokens. Avoid letting each service set a longer TTL independently without considering the authority received from the prior hop. Issuing a new token is never a reason to extend a user session indefinitely.

Well-designed flows typically exhibit these traits:

- Tokens target only the exact audience/resource being called.
- The new token's scope is equal to or narrower than the authority permitted for delegation.
- Short TTLs aligned with sensitivity and the time needed to complete the work.
- The authorization server verifies source token status at exchange time.
- Services do not forward broad-privilege tokens to every downstream service when specialized tokens can be exchanged.

## 7. Expiration, revocation, and session termination are three distinct states

| State | What happens | How to handle |
|---|---|---|
| Expired (`expired`) | Current time has reached or passed the token's expiration. | Reject token; request a new token via an authorized flow. |
| Revoked (`revoked`) | Authorization server invalidates the token before its expiration, e.g., upon risk detection or user logout. | Check status via introspection, revocation lists, or appropriate state-update mechanisms. |
| Session or grant terminated | Underlying conditions for delegated authority are no longer valid, even though the token may not have reached `exp`. | Do not issue new tokens; invalidate or reject tokens per session/grant policy. |

With opaque tokens, introspection can reflect revocation status relatively directly. With JWTs verified entirely at the resource server, a valid signature and future `exp` do not prove the token has not been revoked. If early revocation is required, the system needs supplementary mechanisms such as introspection, denylists, revocation events, or short TTLs to bound the exposure window.

Caching introspection results reduces load on the authorization server but introduces delay when tokens are revoked. Cache duration should never exceed the token's remaining lifetime and must meet revocation response requirements. For high-risk APIs, consider shorter caches or more frequent status checks.

## 8. Scheduling safe token usage and exchange

Clients should manage the new token's lifetime immediately upon receiving the response:

1. Read `expires_in` if provided by the authorization server and record the expected expiration timestamp using a reliable clock.
2. Subtract a small safety margin to account for network transit, processing latency, and clock skew; do not wait until the exact expiration second to start exchanging.
3. Use the new token only for its granted audience and scope.
4. When receiving an expired-token error, re-exchange only if the source token and grant remain valid; avoid infinite retry loops.
5. Clear tokens from memory or storage when no longer needed; never log access tokens, subject tokens, or actor tokens.

For JWTs, resource servers must check `exp` on every validation per the chosen profile. A small, uniformly configured clock skew across services may be permitted. Leeway must be sufficient for real-world clock drift without turning long-expired tokens into valid ones.

For opaque tokens, resource servers rely on introspection. If introspection returns `active: false`, reject. If the authorization server supplies `exp`, systems may use it to cap caching and scheduling, though `active` remains the primary status signal.

Do not treat `expires_in` as starting from the moment the client finishes reading the response. The authorization server creates the response before it reaches the client; network transit reduces the remaining effective lifetime. Clients can apply a safety buffer, or use server timestamps supplied per deployment contract, to avoid sending tokens right at expiration.

## 9. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Issuing new tokens with a long default TTL for every audience | Leaked tokens can be abused for an extended period. | Set TTL based on resource, scope, and risk; use short lifetimes where appropriate. |
| Assuming the new token always shares `exp` with the subject token | Clients and services misunderstand real lifetimes. | Use `expires_in`, `exp`, or introspection of the new token itself. |
| Assuming the new token always lives the service's full max TTL | Ignores remaining lifetime of subject token, actor token, or session. | Apply all relevant authorization bounds when computing TTL. |
| Checking only JWT signatures | Tokens can have valid signatures yet wrong audience or be expired. | Check issuer, audience, lifetime, token type, and scope. |
| Assuming an opaque token without `exp` never expires | Tokens may be wrongly accepted after expiration. | Rely on introspection and authorization-server-managed status. |
| Waiting until expiration to trigger exchange | Requests may fail mid-flight or under load. | Schedule proactive renewal with a sensible safety margin. |
| Retrying exchange repeatedly when the subject token is expired | Generates unnecessary load and masks auth errors. | Stop retrying; transition to permitted refresh or login flows. |
| Using excessive clock skew leeway | Expired tokens stay accepted longer than intended. | Synchronize clocks and configure a small, bounded tolerance. |
| Assuming exchange always returns a refresh token | Clients build renewal flows that do not exist. | Use a refresh token only if the response actually issues one and policy permits. |

## 10. Implementation checklist

**Authorization server**

- Verify subject token and actor token (if present) are still valid at exchange time.
- Check client, grant, audience/resource, and scope before issuance.
- Enforce maximum TTL per token type and target resource.
- Bound the new token's lifetime by session, grant, and source token lifetimes when required by the delegation model.
- Return accurate `expires_in` when possible and ensure time claims reflect the same policy.
- Provide a way to handle revocation or session state changes prior to natural expiration.

**Client or gateway**

- Read the new token's lifetime from the response and track remaining usable time.
- Never inflate TTL or edit time claims yourself.
- Never use the new token for a different audience or scope than granted.
- Re-exchange using still-valid credentials; handle re-authentication requirements when source authority is gone.
- Protect tokens from logs, URLs, source code, and insecure storage.

**Resource server**

- Validate tokens per the agreed JWT or opaque token profile.
- Check expiration and other validation criteria before processing requests.
- Reject expired, revoked, or session/grant-invalidated tokens per policy.
- Configure introspection caching aligned with TTL and revocation requirements.

## 11. Conclusion

The lifetime of a new token is an integral part of the authorization decision during Token Exchange. The authorization server issues a token for a specific purpose and enforces a TTL based on policy, source credentials, actor, session, grant, and risk level. Clients must manage the returned lifetime; resource servers must verify the lifetime of the exact token being presented. Once a token expires, the system may issue a subsequent token only if the underlying authority and credentials remain valid.

## Reference standards

- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): defines Token Exchange requests and responses, subject tokens, actor tokens, and issued tokens.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): defines token responses and the meaning of `expires_in`.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): defines `exp`, `iat`, and NumericDate.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): defines how to query token status, including `active`.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): specifies the JWT profile for access tokens, including lifetime claims.
