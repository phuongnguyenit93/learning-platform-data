# Forwarding the Original Token vs. Exchanging for a Target-Service-Specific Token

> **Chapter:** Service Boundaries  
> **Scope:** Security – JSON Web Token (JWT), part of module SECURITY_TOKEN_SECURITY_JWT. Content applies to OAuth 2.0 architectures and multi-service systems in general, independent of programming language or framework.

## 1. The problem when one service calls another service

A request often passes through multiple services before completing. For example, a user calls the Orders API; the Orders API needs to call the Inventory API to reserve stock, and then call the Billing API to create a payment charge.

The token the user sends to the Orders API is issued for a specific purpose and a specific set of resources. When the Orders API calls the Inventory API, the system must decide which credential is sent to the target service.

There are two primary approaches:

- **Token forwarding:** sending the exact access token received from the initial request to the next service.
- **Token exchange:** sending the original token and the calling service's identity to the authorization server; the authorization server verifies delegation permissions and issues a new token tailored to the target service.

These two approaches are not equivalent. Token forwarding preserves the issuer, audience, scope, expiration, and sender binding of the original token. Token exchange creates a new credential per the authorization server's policy, allowing restrictions on audience, scope, lifetime, and recording the actor acting on behalf of the subject.

Example:

~~~mermaid
flowchart LR
    U["Client / User"] -->|"Token U: aud=orders-api"| A["Orders API"]
    A -->|"Forward token U?"| B["Inventory API"]
    A -->|"Exchange subject token"| AS["Authorization Server"]
    AS -->|"Token B: aud=inventory-api"| A
    A -->|"Token B"| B
~~~

If the initial token is only intended for the Orders API, the Inventory API must reject that token. The Orders API must never modify the `aud` claim in the JWT and forward it, because the signature will no longer be valid. If the Inventory API needs a dedicated credential, a token validly issued for the Inventory API must be obtained.

## 2. Comparing token forwarding and token exchange

| Criterion | Forwarding the original token | Exchanging for a target-service token |
|---|---|---|
| Token sent to target service | The exact token received from the previous request | A new token issued by the authorization server |
| Issuer | Preserved | May be preserved or changed according to trust domain |
| Audience | Preserved | Requested per the target service's resource/audience |
| Scope/permissions | Preserves all scopes of the original token | Authorization server can issue a narrower permission set per policy |
| Subject | Preserved | Usually preserves the source token's subject if acting on behalf of the user is needed |
| Actor | Does not inherently represent the intermediary service if the token has no mechanism to record it | Can record the actor using the `act` claim in JWT per RFC 8693 |
| Lifetime | Retains remaining lifetime | Authorization server issues lifetime per policy; should be short enough for the task |
| Authorization server dependency | No need to call again at each hop | Requires calling the token endpoint on exchange; controlled caching can be used |
| Trust boundary | Target service must trust the original token and its issuer | Authorization server verifies and issues a token for the target context |
| Main risks | Exposure of original token, overly broad audience, permissions exceeding target service needs | Misconfigured exchange policy, issuing over-privileged tokens, or not authenticating actor |

Token exchange is a standardized protocol in OAuth 2.0, defined by [RFC 8693](https://www.rfc-editor.org/rfc/rfc8693.html). The authorization server acts as a Security Token Service (STS): verifying the input token and issuing a security token tailored to the new resource or context.

**Not every internal call must perform an exchange.** Forwarding the original token can be acceptable if the token was already issued for the right target service, permissions are sufficiently narrow, the trust contract allows forwarding, and sender constraints remain satisfied. When those conditions do not hold, token exchange or a dedicated workload credential is a better choice.

## 3. Why should not all tokens be forwarded?

### 3.1. Audience mismatch with the target service

Suppose the user token contains:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-482",
  "aud": "https://orders.example.test",
  "scope": "orders:create orders:read",
  "exp": 1800000300
}
~~~

This token is intended for the Orders API. When the Orders API forwards the raw token to the Inventory API:

- The Inventory API sees an audience that does not belong to it.
- The Inventory API must reject the token under audience restriction policies.
- If the Inventory API skips audience checking so the call succeeds, it accepts a credential issued for a different resource server.

This is a service boundary failure. Audience restriction prevents tokens from being reused at an unintended resource server. RFC 9700 §2.3 recommends that access tokens target a specific resource server or a small set of resource servers; a resource server must check whether the token is intended for itself and reject it if the audience does not match.

### 3.2. Original token permissions exceed downstream needs

The initial token may contain permissions:

~~~text
orders:create orders:read orders:cancel inventory:read inventory:reserve billing:charge
~~~

The Inventory API only needs `inventory:reserve`. If the Orders API forwards that broad token, the Inventory API receives far more permissions than needed for the task.

Even when the audience is valid, overly broad scopes increase the impact if a token is leaked or a downstream service is compromised.

Token exchange allows requesting scopes suited to the target service. The authorization server must independently evaluate and decide which scopes to grant; it must never blindly accept whatever scopes the calling service requests.

### 3.3. User token propagates across many services

If an original token is forwarded across multiple hops:

~~~text
Client -> API Gateway -> Orders -> Inventory -> Warehouse
~~~

each service can observe and retain the exact same bearer token. A compromised service or leaked logs can expose a credential usable elsewhere if the token's audience and scopes are broad enough.

Token exchange creates tokens per service boundary. This does not eliminate every risk, but it limits where the new token can be used and which permissions it represents.

### 3.4. Unknown which service is performing the action

A token containing only the user subject may not tell downstream which actual service initiated the call—Orders, the Gateway, or another service.

In a delegation model, distinguish:

- **Subject:** the user or principal on whose behalf the action is performed.
- **Actor:** the service or client making the call.
- **Audience:** the service permitted to receive and use the token.
- **Scope:** the actions permitted within the resource scope.

Token exchange can preserve the subject and record the actor so downstream can enforce appropriate policies and auditing.

## 4. When can the original token be forwarded?

Forwarding the raw token can be reasonable if all of the following conditions are met:

1. **Audience already includes the target service.** The token was explicitly issued by the authorization server for the target service or a small resource set with a shared agreement.
2. **Scope is sufficiently narrow.** The token contains only the permissions needed for the downstream task.
3. **The target service trusts the issuer.** Downstream has trust configuration and verifies signatures/introspection according to the profile.
4. **The contract permits forwarding.** The intermediary service is authorized to pass the token to that resource server.
5. **Sender constraints are compatible.** If the token is bound to mTLS or DPoP, the sending service must hold the bound key/certificate to produce proof; the target resource server must verify that proof.
6. **No requirement to record a new actor.** Or the system has another sufficiently trusted mechanism to record the calling service's identity.
7. **Token scope is not expanded across hops.** Never send the token to services outside the defined audience set or trust boundary.

For example, an API gateway merely routes requests to the right resource server and the token was issued for that resource server. The gateway does not change the subject, permissions, or authorization context; forwarding can be permitted by contract.

Conversely, if the token is only for the gateway, backend services must not accept that token just because the gateway verified it successfully.

### 4.1. Multiple audiences are not a default workaround

A token can be issued for multiple audiences. However, every additional audience increases the number of resource servers that can accept the same credential.

RFC 9700 recommends keeping audiences as specific as possible; if limiting to a single resource server is impossible, use only a small set. Do not add all internal services to `aud` merely to avoid implementing token exchange.

### 4.2. Sender-constrained tokens may not be forwardable

A token can be bound to an mTLS certificate or a DPoP key. In that case, the token requires the sender not only to possess the token string, but also to prove possession of the corresponding key.

If the token is bound to the initial client's key which the Orders API does not possess, Orders cannot arbitrarily forward the token and use a different key to call the Inventory API. The service sending the request must prove possession of the bound key; if it cannot, the authorization server needs to issue a new token tailored to the intermediary service's actor/key per policy.

Never strip or ignore the `cnf` claim and never turn a sender-constrained token into a bearer token by copying the token string.

## 5. When should you exchange for a target-service token?

Token exchange is typically appropriate when:

- The original token has an audience intended for the current service, not downstream.
- Downstream needs a different or narrower set of scopes.
- An intermediary service needs to act on behalf of a user and the actor identity must be recorded.
- Services belong to different trust domains or policies.
- You want to restrict lifetime and token type per resource server.
- You want downstream to accept only tokens issued specifically for it by the authorization server.
- A service receives an access token and then calls a backend service following the pattern described in RFC 8693 §2.3.

If a service only needs to authenticate its own workload and does not need to act on behalf of a user, consider client credentials or workload identity. Do not fabricate a fake user subject just to use token exchange.

### 5.1. Decision matrix

| Situation | Typically appropriate approach |
|---|---|
| Token already has `aud` of target service, narrow scope, and policy allows forwarding | Can forward the original token |
| Token only has `aud` of the current service | Exchange token for the target service |
| Downstream needs fewer permissions than the original token | Exchange with narrower scope |
| Downstream needs to know which service is acting on behalf of the user | Exchange with delegation and record actor |
| Downstream only needs workload identity, no user context | Client credentials/workload token |
| Original token is bound to a key the intermediary service does not possess | Exchange to issue a token bound to the intermediary service's sender/key, if policy supports it |
| Downstream belongs to a different trust domain | Exchange via an authorization server/trust bridge trusted by both sides |
| Original token is an ID Token | Do not use as an access token; obtain an access token appropriate for the resource server |

## 6. OAuth 2.0 Token Exchange per RFC 8693

RFC 8693 extends OAuth 2.0 with the grant type:

~~~text
urn:ietf:params:oauth:grant-type:token-exchange
~~~

A resource server can act as an OAuth client when calling the token endpoint to exchange an access token received in a request for a token suitable for a backend service.

### 6.1. Key parameters

| Parameter | Meaning |
|---|---|
| `grant_type` | Required; identifies this as a token exchange request. |
| `subject_token` | Required; token representing the subject on whose behalf permissions are requested. |
| `subject_token_type` | Required; identifies the type of token sent in `subject_token`. |
| `actor_token` | Optional; token representing the actor performing the action on behalf of the subject. |
| `actor_token_type` | Required if `actor_token` is present; identifies the actor token type. |
| `audience` | Optional; logical name of the target service where the new token will be used. |
| `resource` | Optional; URI identifying the target resource server or resource. |
| `scope` | Optional; desired permissions in the target resource/audience context. |
| `requested_token_type` | Optional; type of security token the client requests the authorization server to issue. |

The authorization server verifies the source token and actor token if present, authenticates the client calling the token endpoint per policy, and decides whether to allow the exchange. If the input token is invalid or rejected by policy, the server must reject. If the target resource/audience is unsupported, RFC 8693 defines the error `invalid_target`.

### 6.2. subject_token and actor_token are different

For example, user A calls the Orders API, and then the Orders API needs to call the Inventory API:

- `subject_token`: user A's access token, representing the permissions A granted.
- `actor_token`: credential representing the Orders service making the call.
- Client authentication: proves that the Orders service itself is calling the token endpoint.

Do not confuse `actor_token` with `subject_token`:

| Component | Question answered |
|---|---|
| `subject_token` | On whose behalf is this action being performed? |
| `actor_token` | Which principal/service is acting? |
| Client authentication | Who is calling the token endpoint and are they allowed to exchange? |
| `audience`/`resource` | Where is the new token used? |
| `scope` | What is the new token permitted to do? |

`actor_token` is optional per RFC 8693. If a deployment does not send an actor token, the authorization server must still have a policy determining which clients may exchange and in what role. Do not infer a valid actor merely because a service is able to send `subject_token`.

The actor identity must be unambiguous enough to distinguish different services or principals. In some systems, `sub` alone is not globally unique; combining `iss` and `sub` may be necessary to identify the actor.

### 6.3. Delegation and impersonation

RFC 8693 distinguishes two semantics:

- **Delegation:** service A retains its own identity and acts on behalf of user B. The token can represent both subject B and actor A.
- **Impersonation:** A is issued a token representing it as B within the delegated permission context; the token recipient may not see the actor identity in the same way as delegation.

For multi-service architectures requiring clear auditing of which service performed an action, delegation typically preserves identity boundaries better. The final choice depends on policy and the trust model.

In JWTs per RFC 8693, `act` records the token's current actor; `may_act` can indicate which principals are permitted to become an actor. `may_act` serves as input for the authorization server's delegation decision and does not mean the actor has actually performed the action. Never confuse authorization to delegate with the identity of the current actor.

## 7. Example token exchange flow for a target service

Suppose:

- The user calls the Orders API.
- The source token is intended for the Orders API.
- The Orders API needs to call the Inventory API to reserve stock.
- The Inventory API only needs the `inventory:reserve` permission.
- The authorization server permits the Orders service to act on behalf of the user within this scope.

~~~mermaid
sequenceDiagram
    participant U as User Client
    participant O as Orders API
    participant AS as Authorization Server
    participant I as Inventory API

    U->>O: Request + access token for Orders
    O->>O: Validate token, subject, audience, scope
    O->>AS: Token exchange: subject_token + actor identity + audience=Inventory
    AS->>AS: Authenticate Orders service
    AS->>AS: Validate subject token and delegation policy
    AS->>AS: Apply Inventory audience and minimal scope
    AS-->>O: New access token for Inventory
    O->>I: Request + new Inventory token
    I->>I: Validate issuer, audience, expiry and scope
    I-->>O: Inventory result
    O-->>U: Orders response
~~~

### 7.1. Illustrative request

The request below is a conceptual example. Client authentication is represented with a placeholder; real tokens must never be written into logs or documentation:

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.example.test
Authorization: <client-authentication-for-orders-service>
Content-Type: application/x-www-form-urlencoded

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Atoken-exchange
&subject_token=<user-access-token>
&subject_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token
&actor_token=<orders-service-identity-token>
&actor_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token
&audience=https%3A%2F%2Finventory.example.test
&scope=inventory%3Areserve
&requested_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token
~~~

Some deployments use `resource` as the URI of the Inventory API instead of or alongside `audience` per contract. Never send an arbitrary value controlled by an external request; the Orders service must select `resource`/`audience` from trusted configuration or mapping.

### 7.2. Illustrative response

~~~json
{
  "access_token": "<new-token-for-inventory>",
  "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
  "token_type": "Bearer",
  "expires_in": 120,
  "scope": "inventory:reserve"
}
~~~

`access_token` in the response carries the new token. `issued_token_type` indicates the representation type of the issued security token; `token_type` indicates how the client uses the token, e.g. `Bearer`. These two fields have different meanings.

The new token may be a JWT or an opaque token. An access token is an authorization semantic; JWT is a token format. Not every access token is a JWT, and not every JWT is an access token.

### 7.3. Claims of the new token

If the authorization server issues a JWT access token, the payload may look like:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-482",
  "aud": "https://inventory.example.test",
  "client_id": "orders-service",
  "scope": "inventory:reserve",
  "act": {
    "sub": "orders-service"
  },
  "iat": 1800000000,
  "exp": 1800000120
}
~~~

This is an illustrative example, not a mandatory claim set for every deployment.

- `sub` continues to represent the user.
- `aud` identifies the Inventory API as the intended resource server.
- `scope` retains only the permission needed for the reservation operation.
- `client_id` identifies the client that requested the token per profile.
- `act` represents the Orders service as the current actor in the delegation model.

If delegation or actor tracking is not needed, the token might not contain `act`; the authorization server's policy decides. Never manually add an `act` claim on the Orders API side, as this claim must originate from a trusted issuer.

## 8. What must the authorization server check?

Token exchange does not automatically narrow permissions. If the authorization server accepts every request and issues tokens with arbitrary scopes, exchange merely creates another path to turn a stolen token into a different credential.

The authorization server should verify:

1. **Client authentication:** authenticate the Orders service via configured methods; do not allow unidentified clients to arbitrarily exchange tokens.
2. **Subject token:** verify signature or token status, issuer, audience, expiration, token type, and applicable policy.
3. **Actor token:** if present, verify the token and actor identity per trust configuration.
4. **Delegation permissions:** is the client/actor permitted to act on behalf of this subject? If the token has `may_act`, that claim can be used as a policy signal after the source token has been verified.
5. **Target resource:** is `audience` or `resource` in the list of resources permitted for the client and subject?
6. **Scope:** are requested scopes within the permissions granted to the subject and permitted for the actor?
7. **Lifetime:** does the new token have a lifetime suited to the task and policy?
8. **Token type:** is the issued token type the exact type expected by downstream?
9. **Minimal information:** include only claims needed by the target service; do not copy all personal data or permissions from the original token.

The authorization server should not issue a broader token just because the Orders service asked for it. The new token's scope must be governed by subject permissions, actor permissions, target resource, and system policy.

### 8.1. Do not trust caller-asserted audience/resource

The `audience` or `resource` parameter in a request is a client request, not proof that the client is allowed to access that resource.

The authorization server needs to map this value to registered resources and verify whether the client has permission to exchange for that resource. RFC 8707 defines the `resource` parameter for clients to indicate the intended protected resource; the authorization server should restrict the access token's audience to the requested resource.

### 8.2. Do not let token exchange become a confused deputy

A confused deputy occurs when a service with high privileges uses its authority at the request of an unauthorized caller.

Example:

- A user does not have permission to call the Billing API.
- The user sends a request to the Orders API, accompanied by a valid subject token.
- The Orders API has permission to exchange tokens for the Billing API.
- If the Orders API only checks that the subject token is valid without checking policy, it can request a Billing token on behalf of the user and inadvertently escalate privileges.

Subject, actor/client, target resource, and the requested action must all be checked together. Token exchange does not turn a service into an all-powerful proxy for every user.

## 9. The target service must verify the new token

The Inventory API must not trust a token just because the Orders API says the token was exchanged successfully. It must verify the received credential against its own profile.

Typical checks include:

| Check | Question |
|---|---|
| Issuer (`iss`) | Was the token issued by an authorization server that the Inventory API trusts? |
| Signature or introspection | Is the token valid and unrevoked according to the mechanism used? |
| Audience (`aud`) | Is the token intended for the Inventory API? |
| Expiration (`exp`) and `nbf` | Is the token within its valid time window? |
| Token type (`typ`/profile) | Is this the access token type accepted by the endpoint? |
| Scope | Does it have `inventory:reserve` or equivalent permission? |
| Subject (`sub`) | Is the represented user permitted to perform the operation on the specific object? |
| Actor (`act`) | Is the Orders service permitted to act on behalf of the user per policy? |
| Sender constraint (`cnf`) | Does the request provide proof-of-possession if the token is key-bound? |

Audience must be checked on every request. A token intended for the Orders API does not become a token for the Inventory API merely because it was signed by the same issuer or because both services sit on a private network.

After verifying the token, the Inventory API must still perform authorization on the specific resource. For example, `inventory:reserve` does not mean the user can reserve every product in every warehouse.

## 10. Delegation chains across multiple services

In a multi-hop system, a service may receive a token from a preceding service and then exchange it for a token intended for the next service.

Example:

~~~text
Client -> Orders -> Inventory -> Warehouse
~~~

- The client receives a token for Orders.
- Orders exchanges it for a token for Inventory.
- Inventory further exchanges it for a token for Warehouse if user context is needed and policy permits.
- Each new token has an audience matching the next resource server.

RFC 8693 defines the `act` claim to represent the current actor and allows nesting `act` to preserve delegation history.

Example token intended for Warehouse:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-482",
  "aud": "https://warehouse.example.test",
  "scope": "warehouse:pick",
  "act": {
    "sub": "inventory-service",
    "act": {
      "sub": "orders-service"
    }
  }
}
~~~

In this example:

- The outermost actor is the Inventory service, which is the current actor.
- The nested inner actor is the Orders service, an earlier actor in the chain.
- The subject remains `user-482`.

According to RFC 8693 §4.1, when enforcing access control, a consumer considers only top-level claims and the current actor in `act`; prior nested actors are informational for history and are not used in place of the current actor in authorization decisions.

Do not create unbounded delegation chains. The system should limit hop count, token lifetime, scope, and the set of services permitted to exchange. If a chain is too long or an actor is untrusted, the authorization server must reject the exchange.

## 11. Token exchange differs from refresh tokens and client credentials

The three mechanisms serve different purposes:

| Mechanism | Purpose | Subject/user context |
|---|---|---|
| Refresh token | Obtain a new access token within the same authorization grant/session per policy | Typically maintains the granted user/client context |
| Token exchange | Trade one security token for a token suited to a different target resource, actor, or trust context | Can preserve subject and represent actor/delegation |
| Client credentials | Client obtains an access token to act as the client itself | Does not represent a user unless a separate delegation mechanism exists |

Token exchange is not refresh token rotation. Exchanging a subject token does not implicitly invalidate the old subject token; RFC 8693 notes that token exchange does not affect the validity of the input token unless the token type or policy has specific one-time-use rules.

RFC 8693 also states that a refresh token is typically not issued when exchanging one temporary credential for another temporary credential for a new context. If a deployment issues a refresh token from token exchange, the conditions must be clearly documented and tightly controlled.

### 11.1. Do not use an ID Token as an access token

An ID Token is issued for a client to receive user authentication information in OpenID Connect. It is not inherently an access token for resource servers.

If a service needs to call an API, use an access token with the right audience/resource. Do not send an ID Token to the Inventory API and expect the API to treat it as access authority.

## 12. Protecting tokens during exchange and forwarding

Token exchange produces a new request containing a subject token and possibly an actor token. This is sensitive data.

- Call the token endpoint only over TLS.
- Authenticate the exchanging client using an appropriately strong mechanism, such as `private_key_jwt` or mTLS per policy.
- Never write token exchange request bodies, `subject_token`, `actor_token`, or client secrets to logs/APM.
- Never put tokens in query strings.
- Send subject/actor tokens only to trusted authorization servers.
- Restrict which services are permitted to call token exchange and which resources they can request.
- Cache new tokens by issuer, audience, scope, actor, and sender constraint; never use a cache key based solely on subject.
- Do not share tokens intended for the Inventory API with the Billing API.
- Do not store new tokens longer than necessary and do not return downstream tokens to the original client without reason.

If token exchange fails with `invalid_target`, do not automatically retry with a broader audience. If a subject token or actor token is invalid, do not skip actor validation to re-attempt the exchange.

## 13. Pseudocode: choosing forwarding or exchange

The following pseudocode illustrates the decision at an intermediary service. The functions are conceptual representations, not APIs of any specific library.

~~~text
function obtain_downstream_credential(inbound_token, target, action, policy):
    claims = validate_inbound_token(inbound_token, policy.inbound_profile)

    require(target in policy.allowed_downstream_resources)

    if (
        target in validated_audiences(claims.aud)
        and policy.allows_forwarding
        and scope_allows(claims.scope, target, action)
        and sender_constraint_can_be_satisfied(claims.cnf, target)
        and policy.trust_contract_allows_original_issuer
    ):
        return inbound_token

    actor_identity = authenticate_this_service(policy.service_identity)

    exchanged = token_exchange(
        subject_token = inbound_token,
        subject_token_type = policy.subject_token_type,
        actor_token = actor_identity.token,
        actor_token_type = actor_identity.token_type,
        audience = target.logical_audience,
        resource = target.resource_uri,
        scope = minimum_scope_for(target, action),
        requested_token_type = policy.downstream_token_type
    )

    downstream_claims = validate_issued_token(
        exchanged.access_token,
        expected_issuer = policy.exchange_issuer,
        expected_audience = target.audience,
        required_scope = minimum_scope_for(target, action)
    )

    return exchanged.access_token
~~~

In real implementations:

- Never take `target` from an arbitrary URL sent by a caller; use the service's registry/configuration.
- `validated_audiences()` reads only from a verified token.
- Forwarding must consider sender constraints, actor semantics, and contracts, not just `aud` string matching.
- The authorization server must independently re-verify subject/actor tokens and decide granted scopes/resources.
- If a service has no user context, use workload/client credentials instead of fabricating a fake `subject_token`.
- Never alter the claims of the original token to turn it into a downstream token.

## 14. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Forwarding a token with the current service's audience to another service. | Downstream must reject; skipping `aud` checks breaks resource boundaries. | Exchange for a token dedicated to downstream. |
| Adding every service to `aud` to avoid exchange. | One token can be replayed across multiple resource servers. | Specific audience or small set per RFC 9700. |
| Keeping all scopes from the original token during exchange. | The new token retains permissions exceeding the target service's needs. | Request minimal scope and let the AS enforce policy. |
| Trusting `audience`/`resource` supplied by an external caller. | Service can be abused to request tokens for other resources. | Use a resource allowlist mapping and AS policies. |
| Not authenticating the client at the token endpoint. | Anyone with a leaked subject token can try exchanging it for another token. | Enforce client authentication and check exchange permissions. |
| Ignoring actor identity. | Hard to distinguish user actions from service actions on behalf of users. | Use delegation semantics and `act` when needed. |
| Confusing delegation with impersonation. | Audits and policies may misattribute the acting principal. | Choose clear semantics and record the actor. |
| Forwarding a sender-constrained token without appropriate proof. | Downstream cannot verify sender binding or the service intentionally skips it. | Exchange for a token with sender constraints matching the actor/target. |
| Using an ID Token to call an API. | Token purpose confusion and potential acceptance of wrong audience/type. | Use an access token intended for the resource server. |
| Assuming token exchange automatically narrows scopes. | AS may issue over-privileged tokens if policy is misconfigured. | Check scope/actor/resource at both AS and downstream. |
| Exchanging across hops without limit. | Increases latency, dependencies, and complex delegation chains. | Bound hops, cache in proper context, and design service boundaries. |
| Logging `subject_token` or `actor_token` at the token endpoint. | Leaks original and service credentials. | Redact body, headers, and trace attributes. |
| Using a token cache key based only on user. | Tokens for different resources/actors can be mixed up. | Cache by issuer, audience, scope, actor, sender binding, and expiration. |

## 15. Testing matrix

| Case | Expected result |
|---|---|
| Original token has `aud` matching target service, narrow scope, and policy permits forwarding. | Original token can be forwarded. |
| Original token only has the current service's audience. | Downstream rejects token; intermediary service exchanges for a new token. |
| Original token has multiple audiences outside the permitted set. | Reject per profile or policy; do not treat multiple audiences as default authorization. |
| Token exchange requests an unregistered audience. | Authorization server rejects, typically using `invalid_target` per RFC 8693. |
| Exchanging client is unauthenticated or lacks delegation permission. | Reject exchange. |
| Subject token is expired or has wrong issuer. | Authorization server rejects. |
| Actor token has invalid signature or is untrusted. | Authorization server rejects. |
| Valid actor but not permitted to act on behalf of subject. | Reject delegation. |
| Requested scope is broader than subject permissions or policy allows. | Do not issue excess scopes; reject if request cannot be fulfilled. |
| New token has `aud` not matching target service. | Downstream rejects. |
| New token has insufficient scope for the action. | Downstream rejects authorization. |
| Token exchange returns an opaque access token. | Client uses it per contract; do not assume every access token is a JWT. |
| Token is an ID Token instead of an access token. | Resource server rejects per token profile. |
| Token is mTLS/DPoP-bound but request lacks proof. | Reject. |
| Service B further exchanges to C. | New token is for C; actor/delegation chain is represented and checked per policy. |
| Token exchange request body captured by logger. | Redaction test detects and prevents storing subject/actor tokens. |
| Token cache has same subject but different audience or actor. | Never mix up tokens across resources/actors. |
| Authorization server unavailable. | Service handles per availability policy; never fall back to forwarding a wrong-audience token. |

## 16. Service boundary design checklist

- [ ] Clearly identified which service is client, subject, and resource server at each hop.
- [ ] Every resource server verifies its own `aud` on every request.
- [ ] Original tokens are forwarded only when audience, scope, trust contract, and sender constraints permit.
- [ ] Never alter claims or signatures of original tokens to change audience.
- [ ] Identified when RFC 8693 Token Exchange is required.
- [ ] Authorization server authenticates the client, subject token, and actor token if present.
- [ ] `audience`/`resource` is chosen from a trusted registry or allowlist.
- [ ] New token scope is minimal for the target service.
- [ ] New token has an appropriate lifetime and profile-compliant token type.
- [ ] Delegation and impersonation have clear semantics.
- [ ] `act` is used when representing the actor is needed and checked by downstream per policy.
- [ ] Never use ID Tokens as access tokens.
- [ ] Token exchange body, Authorization headers, and caches are protected from logging.
- [ ] Cache keys distinguish issuer, audience, scope, actor, and sender binding.
- [ ] Tests exist for wrong audience, overly broad scope, invalid actor, token reuse, and sender constraints.
- [ ] Clear policy exists when the authorization server/token endpoint is unavailable.

## 17. Self-check questions

1. In what properties do token forwarding and token exchange differ?
2. Why must the Orders API not send a token intended only for Orders to the Inventory API?
3. When can forwarding the original token be acceptable?
4. Why does a token with multiple audiences increase the blast radius?
5. Which two roles do `subject_token` and `actor_token` represent?
6. How do `audience`, `resource`, and `scope` differ?
7. Does token exchange automatically narrow the permissions of the new token?
8. How does delegation differ from impersonation?
9. What does the `act` claim help downstream identify?
10. Why is client authentication at the token endpoint important?
11. How does token exchange differ from refresh tokens and client credentials?
12. Why should an ID Token not be used as an access token?
13. Which claims and proofs must downstream verify before processing a request?
14. If the original token is bound to the initial client's DPoP key, how must an intermediary service handle it?

## 18. References

- [RFC 8693 – OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693.html): exchange protocol, `subject_token`, `actor_token`, `audience`, `resource`, `scope`, delegation, impersonation, `act`, and `may_act` (§1–§5).
- [RFC 9700 – Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): privilege restriction, audience restriction, sender-constrained tokens, and replay prevention (§2.2–§2.3, §4.9–§4.10).
- [RFC 8707 – Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): `resource` parameter to explicitly indicate protected resources and restrict audience.
- [RFC 9068 – JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068.html): JWT access token profile and token validation at resource servers.
- [RFC 6750 – OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): how bearer access tokens are sent and risks of using tokens outside intended resources.
- [RFC 9449 – OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): sender-constrained tokens and proof-of-possession using client keys.
