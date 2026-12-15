# Actor and Subject in OAuth 2.0 Token Exchange

## 1. Why distinguish subject and actor?

In a service-to-service architecture, a request may originate from a user and pass through multiple services before reaching the final API. For example, Alice requests to view a product's inventory. The API Gateway forwards the request to the Orders API; the Orders API calls the Inventory API to fetch remaining stock.

Inventory needs to answer two separate questions:

- **Subject:** on whose behalf is the permission or action being performed? In this example, that is Alice.
- **Actor:** which component is directly performing the action on behalf of the subject? At this hop, that may be the Orders API.

If only `sub=alice` is passed, Inventory knows the user involved but may not know which service called it. If only `sub=orders-service` is passed, Inventory knows the calling workload but loses the user information needed by business logic for authorization or auditing.

OAuth 2.0 Token Exchange (RFC 8693) provides a way to represent and exchange tokens so that the Authorization Server (AS) can issue a token for the target resource while preserving **subject and actor** semantics when permitted by policy.

This lesson focuses on `subject_token`, `actor_token`, and the `sub`, `act`, and `may_act` claims; distinguishing delegation from impersonation; and how resource servers use this information to make secure decisions.

## 2. Defining subject, actor, and OAuth client

| Concept | Question answered | Example |
| --- | --- | --- |
| **Subject** | Who or which principal does the token represent? | User Alice (`user-123`) |
| **Actor** | Who is acting on behalf of the subject? | `orders-service` |
| **OAuth client** | Which client sent the request to the token endpoint and was authenticated by the AS? | `orders-service-client` |
| **Resource server** | Which API will receive and consume the issued token? | `inventory-api` |
| **Authorization Server** | Which party authenticates, applies policy, and issues tokens? | `https://auth.example.test` |

These roles may overlap in deployment, but they are not equivalent in security semantics:

- **OAuth client** is the identity of the application calling the token endpoint. It is authenticated via client secret, `private_key_jwt`, mTLS, or a method supported by the AS.
- **Actor** is the party performing the action on behalf of the subject in a delegation context. The actor may be identified via `actor_token`, the authenticated client identity, or another source trusted by the AS.
- **Subject** is the principal represented by the token. The subject can be a user, service account, or another principal, depending on the token and policy.
- **Resource server** is the token recipient. It must verify that the token is intended for itself and check permissions on the specific resource.

Do not assume `client_id`, `sub`, and `act.sub` are always the same value. They answer different questions.

## 3. Delegation model: user and service appear together

Suppose Alice has been issued an access token to call the Orders API. Orders needs to call the Inventory API on Alice's behalf, but Inventory only accepts tokens with audience `api://inventory`.

The delegation flow can proceed as follows:

```
sequenceDiagram
    participant U as Alice / Client
    participant G as API Gateway
    participant O as Orders API
    participant AS as Authorization Server
    participant I as Inventory API
    U->>G: Request + Alice's access token
    G->>O: Forward request after authentication
    O->>AS: Token Exchange: subject token + actor identity
    AS->>AS: Verify subject, actor, and delegation policy
    AS-->>O: New token aud=inventory, sub=Alice, act=Orders
    O->>I: Request + new access token
    I->>I: Verify issuer, aud, sub, act, scope, and permissions
    I-->>O: Result
    O-->>G: Response
    G-->>U: Response
```

The new token can express:

- `sub=user-123`: Alice is the subject.
- `act.sub=orders-service`: Orders API is the actor executing the request on Alice's behalf.
- `aud=api://inventory`: the token is intended for the Inventory API.
- `scope=inventory:read`: the permission granted by the AS for reading inventory.

This allows Inventory to evaluate both Alice's permissions and the permissions/conditions of the Orders service. Token exchange does not automatically grant Alice or Orders additional permissions; the AS only grants permissions allowed by policy.

## 4. How does impersonation differ from delegation?

RFC 8693 distinguishes two important models:

### 4.1. Impersonation — acting as the subject

In impersonation, a client is permitted to act as the subject. The resource server receives a token whose subject is Alice and is typically not informed via an `act` claim which actor performed the impersonation.

Example token:

```
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": "api://inventory",
  "scope": "inventory:read",
  "client_id": "orders-service-client",
  "exp": 1795000600
}
```

The token shows Alice as the subject and `client_id` may indicate which client requested the token. However, `client_id` does not automatically carry actor delegation semantics. If an API relies solely on `sub`, it may not distinguish whether the user called the API directly or a service is impersonating the user.

Impersonation is only appropriate when the system has explicit authorization controls, restricts who may be impersonated, bounds scope, audience, and lifetime, and maintains auditing. Never let a service send `sub=admin` and treat it as proof of admin privilege.

### 4.2. Delegation — actor acting on behalf of the subject

In delegation, the token expresses the subject and actor separately. The resource server knows who the represented subject is and who is performing the action.

Example:

```
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "act": {
    "sub": "orders-service"
  },
  "aud": "api://inventory",
  "scope": "inventory:read",
  "client_id": "orders-service-client",
  "exp": 1795000600
}
```

Here:

- `sub` identifies Alice.
- `act.sub` identifies Orders service as the actor.
- `client_id` identifies the OAuth client that requested the token; it happens to align with the actor in the example, but the two concepts should not be conflated.
- `aud` identifies Inventory API as the resource permitted to receive the token.

Delegation is useful when a resource server needs policies such as: Alice has permission to read this product, but only approved workloads may call Inventory on Alice's behalf.

### 4.3. Comparison table

| Criterion | Impersonation | Delegation |
| --- | --- | --- |
| Subject in token | Principal being impersonated | Principal being represented |
| Is actor explicitly represented? | Usually not via the `act` claim | Can be represented using the `act` claim |
| Resource server distinguishes executor | Harder if only subject is present | Can check both subject and actor |
| Audit | Requires additional audit sources to know who impersonated | Can record subject and actor from the verified token |
| Risk | Easy to lose track of the actor and hard to investigate spoofed actions | Requires clear policies for both subject and actor |
| When appropriate | Only when business logic requires acting as the subject itself with strict controls | When a service performs operations on behalf of another user/service |

Neither model is automatically secure. The choice must fit business requirements, the AS, and resource server verification capabilities.

## 5. Claims `sub`, `act`, `may_act`, and `client_id`

### 5.1. `sub`: represented subject

`sub` is the subject of the token. In delegation, `sub` typically retains the identity of the original principal, such as Alice. The resource server must not infer permissions solely from `sub`; it must validate the token and apply policy to the specific operation, tenant, and resource.

A subject does not have to be human. A token can represent a service account or workload if defined by the AS and token contract.

### 5.2. `act`: acting actor

The `act` claim is defined by RFC 8693 to represent the actor in a delegation context. It is a JSON object; the `sub` field inside identifies the actor.

```
{
  "sub": "user-123",
  "act": {
    "sub": "orders-service"
  }
}
```

`act` must be read only after the token is validated. A client cannot add or edit the `act` claim in a JWT and expect the resource server to trust it; modifying the payload invalidates the signature.

### 5.3. Delegation chain: nested actors

An actor may itself have received authority from another actor. RFC 8693 allows an `act` claim to contain a nested `act` claim to express a delegation chain. The outermost actor is the current actor; nested actors inside represent prior steps in the chain.

Example:

```
{
  "sub": "user-123",
  "act": {
    "sub": "inventory-facade",
    "act": {
      "sub": "orders-service",
      "act": {
        "sub": "api-gateway"
      }
    }
  },
  "aud": "api://inventory",
  "scope": "inventory:read"
}
```

Reading from outside in:

1. `inventory-facade` is the current actor calling Inventory.
2. `orders-service` is the prior actor that delegated/initiated the next step.
3. `api-gateway` is the actor at the step before that in the chain.

Do not assume every AS preserves the entire actor chain. An AS may truncate it or emit only the information allowed by policy. Resource servers must understand the token contract and bound depth/length when processing nested chains.

### 5.4. `may_act`: who may be permitted to act on behalf of the subject?

RFC 8693 describes the `may_act` claim as a way to indicate a party that may be permitted to act on behalf of the subject. For example, a subject token may carry:

```
{
  "sub": "user-123",
  "may_act": {
    "sub": "orders-service"
  }
}
```

This claim can help the AS determine or verify delegation eligibility. However, **`may_act` is not an automatic license for an actor to obtain any token or any scope**. The AS must still verify client authentication, actor identity, audience, scope, active policy, subject status, and request context. Resource servers must also never use `may_act` as a substitute for verifying the `act` claim in the output token.

Summary distinction:

| Claim | Meaning |
| --- | --- |
| `sub` | Principal represented by the token |
| `act` | Current actor acting on behalf of the subject in the issued token |
| `may_act` | Information about an actor potentially permitted to act on behalf of the subject, per AS policy |
| `client_id` | OAuth client that requested the token |
| `aud` | Resource server for which the token is intended |

## 6. Token Exchange request: subject token and actor token

RFC 8693 defines the Token Exchange Grant with grant type:

```
urn:ietf:params:oauth:grant-type:token-exchange
```

Key parameters:

| Parameter | Required? | Role |
| --- | --- | --- |
| `grant_type` | Yes | Identifies the Token Exchange Grant |
| `subject_token` | Yes | Token/assertion representing the subject |
| `subject_token_type` | Yes | Type of the subject token |
| `actor_token` | No | Token/assertion representing the actor if needed |
| `actor_token_type` | When `actor_token` is present | Type of the actor token |
| `requested_token_type` | No | Desired output token type; access token is the default per spec |
| `audience` | No | Desired resource/audience |
| `resource` | No | Target resource URI per Resource Indicators |
| `scope` | No | Desired scope for the new token |

Illustrative request:

```
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <orders-client-credentials-redacted>

grant_type=urn:ietf:params:oauth:grant-type:token-exchange
&subject_token=<alice-orders-access-token>
&subject_token_type=urn:ietf:params:oauth:token-type:access_token
&actor_token=<orders-workload-token>
&actor_token_type=urn:ietf:params:oauth:token-type:access_token
&requested_token_type=urn:ietf:params:oauth:token-type:access_token
&audience=api://inventory
&scope=inventory:read
```

Meaning:

- `subject_token` proves the subject's identity in a token type accepted by the AS.
- `actor_token` proves the actor's identity if the flow requires separate proof for the actor.
- Client authentication identifies the client calling the token endpoint. It is a separate authentication layer and does not automatically replace `subject_token` or `actor_token`.
- `audience` requests a new token for the Inventory API.
- `scope` requests the minimum permissions needed for the operation.

The AS can deny if it does not trust the subject token's issuer, the actor token is invalid, the client is not permitted to exchange, the actor is not permitted to represent the subject, the resource is invalid, or the scope exceeds policy. Token exchange is not a way to arbitrarily "upgrade" a token.

Illustrative success response:

```
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<new-access-token>",
  "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "inventory:read"
}
```

Actual response fields depend on token type and AS; `issued_token_type` indicates the type of token issued. The client must protect the new token as a credential, send it only to the granted resource, and never log the token value.

## 7. What must the AS verify before issuing a token?

Token Exchange does not require the AS to issue a token simply because the request is syntactically valid. The AS needs explicit policies for each client, subject, actor, resource, and scope.

A decision pipeline can include:

1. Authenticate the OAuth client calling the token endpoint using its registered method.
2. Verify the grant type and the client's permission to use Token Exchange.
3. Verify `subject_token`: signature/introspection, issuer, audience compatible with the AS or trust relationship, expiration, status, and token type.
4. If `actor_token` is present, verify the actor token similarly and accurately determine the actor.
5. Check the subject–actor relationship: is the actor allowed to represent the subject, is there a matching `may_act` or delegation policy, is it blocked by tenant/target?
6. Determine target audience/resource; issue tokens only for APIs the client/actor is permitted to access.
7. Compute output scope/permissions per the principle of least privilege; do not automatically union all scopes from the subject token and actor token.
8. Set appropriate TTL, token type, sender constraints, and claims.
9. Issue a signed token or one protected by mechanisms trusted by the resource server; audit the issuance decision without storing raw tokens.

The effective permission model can be envisioned as the intersection of relevant constraints:

\[
P_{\text{effective}} \subseteq
P_{\text{subject}} \cap
P_{\text{actor}} \cap
P_{\text{client}} \cap
P_{\text{resource-policy}}
\]

This is a mental model of **permission bounds**, not a mandatory formula from the RFC. An AS may apply more complex policies, but should never grant broader permissions than all relevant constraints allow.

## 8. How does the resource server verify subject and actor?

The Inventory API receiving the new access token must validate the token before using any claim:

- Check issuer `iss` and signature/key or introspection.
- Check that audience matches `api://inventory`.
- Check token type and required `exp`, `nbf` bounds.
- Check scope `inventory:read`.
- Read `sub` to identify the represented subject.
- Read `act.sub` to identify the actor if the token uses the delegation model.
- Check policy on whether the actor is allowed to perform this operation on the specific resource/tenant.
- Audit subject, actor, action, resource, and outcome using verified data.

Decision example:

```
token = verifyAccessToken(request)

require token.iss == trustedIssuer
require token.aud contains "api://inventory"
require token.scope contains "inventory:read"

subject = token.sub
actor = token.act.sub

require subjectIsAllowed(subject, requestedItem)
require actorIsAllowed(actor, subject, "inventory:read")
require tenantPolicyAllows(subject, actor, requestedTenant)

return inventory.read(requestedItem)
```

This is pseudocode; the checks must rely on verified data and real policy. If the token lacks `act`, the API must not infer an actor from a client-sent header. Policy may accept tokens without an actor claim in certain service or impersonation flows, but those cases must be clearly distinguished.

**Audience and scope remain independent of subject/actor:**

- `sub` answers "who is being represented?"
- `act` answers "who is acting on behalf of them?"
- `aud` answers "which API is this token for?"
- `scope` answers "what types of actions does this token allow?"

Correct subject and actor with the wrong audience must still be rejected. Correct audience with missing scope or object-level permission must also be rejected.

## 9. Multi-service token exchange: preserving the actor chain accurately

A request may travel Gateway → Orders → Inventory → Warehouse. As each service delegates further, the AS may issue tokens with a nested actor chain if permitted by policy and format.

Example token sent to Warehouse:

```
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "act": {
    "sub": "inventory-service",
    "act": {
      "sub": "orders-service",
      "act": {
        "sub": "api-gateway"
      }
    }
  },
  "aud": "api://warehouse",
  "scope": "warehouse:stock:read",
  "exp": 1795000600
}
```

Warehouse sees the current actor as Inventory service and can inspect prior actors along the chain. However, do not turn the actor chain into an arbitrary list supplied by the client. Every step must be verified and issued by the AS according to policy.

When delegation chains grow long, consider:

- Limiting the number of exchanges and `act` depth.
- Retaining only actor information needed for authorization/auditing.
- Avoiding unnecessary personal data inside tokens.
- Setting appropriate TTLs and progressively narrowing scopes per resource.
- Preventing an actor from inserting itself or altering actor order.
- Defining which services are allowed to exchange further and which resources may receive tokens.

Not every system needs to keep the entire chain inside the token. Some systems record delegation history in an audit store and include only the current actor in the token. Ensure the audit store can securely correlate requests/tokens without losing investigative visibility.

## 10. Common design mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Equating `sub` with actor | Loses information on who is executing on behalf of the subject | Use `act` when the token needs to express delegation |
| Equating `client_id` with `act.sub` | Conflates the AS-calling client with the actor in a delegation context | Determine actor from actor token or AS policy |
| Trusting `may_act` as already-granted permission | Actor may receive permissions exceeding policy | AS must verify the relationship and current context |
| Client self-adding `act` or `sub` to JWT | Identity spoofing if the resource server only decodes tokens | Verify signature/issuer/audience; never trust unverified payloads |
| Exchanging a token to an arbitrary audience | Token used against the wrong resource | Allowlist resources/audiences per client and actor |
| Unioning scopes of subject and actor | Output permissions may exceed one party's limits | Compute permissions by intersection policy and least privilege |
| Using Orders' token for Inventory | Cross-service token substitution | Exchange for a new token with Inventory's audience |
| Unbounded actor chain | Token bloat, hard to audit, larger attack surface | Limit depth and retain only necessary information |
| Logging subject/actor tokens | Leakage of reusable credentials | Redact tokens, log only safe metadata |
| Using an ID token as a subject access token | Conflates OIDC login proof with OAuth API access token | Accept only token types configured at the AS for exchange |
| Skipping resource-level authorization | Valid scope still permits out-of-bounds data access | Authorize by subject, actor, tenant, and resource |
| Falling back to impersonation when delegation fails | Loses actor trail and risks privilege escalation | Fail closed; fix policy or exchange flow |

## 11. Protecting token exchange against replay and theft

Both `subject_token` and `actor_token` are credentials. If leaked, they can be used to request new tokens if the AS accepts them and a client has exchange privileges.

Required controls:

- **TLS:** protect the token endpoint and target APIs; verify server certificates.
- **Client authentication:** authenticate the exchanging client; use secrets, `private_key_jwt`, mTLS, or workload identity per policy.
- **Short token lifetimes:** output access tokens should live only long enough for the task; do not issue long TTLs merely to reduce exchange frequency.
- **Restricted audience:** the new token must target only the intended resource.
- **Least-privilege scope:** do not copy all scopes from the input token.
- **Sender-constrained tokens:** consider mTLS-bound or DPoP tokens to reduce bearer token replay risk.
- **No token logging:** mask `subject_token`, `actor_token`, `access_token`, client assertions, and Authorization headers.
- **Replay controls:** for JWT assertions, check `jti`, `exp`, `aud` and prevent reuse per policy; for access tokens, apply TTL, revocation/introspection, or sender constraints when appropriate.
- **Audit:** record client, subject, actor, audience, scope, outcome, and correlation ID; never store raw secrets.
- **Credential rotation:** manage key/certificate/secret lifecycles for actors and clients; maintain revocation procedures upon suspected compromise.

If the AS or resource server uses offline JWT validation, issued tokens may remain accepted until `exp` unless revocation/denylist/introspection is used or signing keys are invalidated per policy. Token exchange does not by itself solve revocation.

## 12. HTTP errors and failure handling

| Error | Possible cause | Handling |
| --- | --- | --- |
| `invalid_client` | OAuth client authentication failed | Check client credentials and method; do not retry infinitely |
| `invalid_grant` | Subject/actor token invalid, expired, revoked, or grant unacceptable | Verify source token and policy; require re-authentication/re-authorization if needed |
| `invalid_request` | Missing `subject_token_type`, `actor_token_type`, or bad parameters | Validate request against RFC 8693 and AS contract |
| `invalid_scope` | Invalid or over-privileged scope | Request only permitted scopes; never self-escalate |
| `unauthorized_client` | Client not permitted to use the Token Exchange Grant | Update policy/registration through governance workflow |
| `unsupported_grant_type` | AS does not support the Token Exchange Grant | Check AS capabilities and configuration |
| `401 invalid_token` at resource | Output token wrong, expired, wrong issuer/audience, or revoked | Invalidate the right token and inspect the cause |
| `403 insufficient_scope` | Token valid but lacks scope/permission | Check issuance policy and resource permissions; do not refresh in an infinite loop |

Clients should configure timeouts, backoff, and retry caps for the token endpoint. Never fall back to sending the original `subject_token` to the target API if exchange fails. If a token with the right audience/actor/scope cannot be obtained, stop the operation and return an appropriate error.

## 13. Business example: Alice viewing inventory via Orders

Assume:

- Alice has permission to view orders and inventory for products in her tenant.
- API Gateway validates Alice's access token.
- Orders API is permitted to call Inventory on Alice's behalf.
- Inventory only accepts access tokens with `aud=api://inventory` and scope `inventory:read`.

Correct flow:

1. Gateway routes the request to Orders after validating a token intended for Orders.
2. Orders verifies Alice has permission to read the corresponding order.
3. Orders calls the AS using its own OAuth client identity.
4. Orders sends Alice's subject token and the actor token/workload identity per AS configuration.
5. The AS verifies the client is allowed to exchange, the subject is valid, the actor is allowed to represent the subject, and scope and audience are appropriate.
6. The AS issues a new token for Inventory, keeping `sub=Alice` and representing actor Orders via `act` if delegation is used.
7. Inventory validates the token, checking audience, scope, subject, actor, and permissions on the product/tenant.
8. Inventory returns the result; Orders continues processing and records audit logs.

If the AS only supports impersonation, the output token may not represent the actor via `act`. In that case, another reliable audit mechanism is needed to preserve the trail showing Orders executed the action. Do not assume `client_id=orders-service-client` alone suffices to prove the actor in every system.

## 14. Implementation and testing checklist

Before enabling token exchange in production, answer:

- Which issuer issued the subject token, and how does the AS verify it?
- Is the actor determined via actor token, client authentication, or workload identity?
- Which clients are permitted to exchange for which subjects?
- Is `may_act` used, and which policy verifies delegation authority?
- How does the output token preserve the subject and emit the actor claim and audience?
- How does the resource server check `sub`, `act`, `aud`, scope, and tenant?
- Is the delegation chain preserved, and what depth and data limits apply?
- If token exchange fails, does the system halt or have an approved fallback?
- How are tokens and assertions protected, revoked, audited, and monitored?

Minimum tests:

| Test | Input | Expected result |
| --- | --- | --- |
| T1 | Valid subject Alice, permitted actor Orders, audience Inventory, and right scope | AS issues new token per policy |
| T2 | Expired subject token | AS rejects exchange |
| T3 | Actor token with invalid signature/issuer | AS rejects exchange |
| T4 | Client validly authenticated but not allowed to exchange | AS rejects |
| T5 | Actor not permitted to represent Alice | AS rejects |
| T6 | `may_act` only permits Service A, but actor is Service B | AS rejects per policy |
| T7 | Output token has `sub=Alice`, `act.sub=Orders` | Inventory distinguishes subject and actor |
| T8 | Output token has wrong `aud` | Inventory rejects |
| T9 | Token has right audience but lacks `inventory:read` | Inventory rejects due to missing scope |
| T10 | Token has edited `act` claim with invalid signature | Resource server rejects |
| T11 | Actor chain exceeds configured limit | AS rejects or truncates per documented policy |
| T12 | Client sends ID token while AS only accepts access tokens as subject tokens | AS rejects unsuitable token type |
| T13 | Subject has read permission but actor lacks permission to call Inventory | AS/resource policy rejects |
| T14 | Token exchange returns `invalid_grant` | Client does not fall back to relaying wrong-audience token |
| T15 | Token replayed from a source without valid sender proof | Rejected when sender constraint is enforced |

## 15. Takeaways and reference standards

`subject` and `actor` answer two different questions. `sub` identifies the principal represented by the token; `act` identifies the actor performing the action on behalf of the subject; `may_act` can indicate a potentially permitted actor within policy context. `client_id` identifies the OAuth client requesting the token, whereas `aud` identifies the resource server permitted to receive it.

**Delegation keeps both subject and actor explicit; impersonation represents acting as the subject and typically does not express the actor via `act`.** The AS must verify the source token, client, actor, delegation relationship, audience, and scope before issuing a new token. Resource servers must verify the output token and enforce authorization on actual resources.

Standards for reference:

- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): `subject_token`, `actor_token`, `act`, `may_act`, delegation, and impersonation.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth clients, grants, access tokens, and client authentication.
- [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519): `iss`, `sub`, `aud`, `exp`, and JWT structure.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile and resource server verification.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): specifying resource/audience when requesting tokens.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): verifying token status and metadata.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): reducing replay risk with proof-of-possession.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): current OAuth 2.0 security best practices.
