# Subject Token, Actor Token, and Requested Token Type

In an architecture with multiple APIs or services, one service often needs to call another service on behalf of a user. The access token the client initially received may be intended for the first API, while the second API requires a token with its own audience and permissions. Token Exchange allows the client to send an existing token to the authorization server to request a new token suited to the next context.

RFC 8693 defines the OAuth 2.0 Token Exchange protocol. Three concepts to distinguish are `subject_token`, `actor_token`, and `requested_token_type`: the subject token indicates which subject the token represents; the actor token indicates which party is acting on behalf of that subject; and the requested token type asks the authorization server to issue a token of a specific type. These fields have distinct meanings and must be checked by the authorization server under trust policies.

## 1. When Is Token Exchange Used?

Suppose an ordering application receives a user's access token to call the Order API. When the Order API needs to call the Shipping API, it should not forward the token intended for the Order API directly to the Shipping API if that token lacks the appropriate audience. The Order API can use Token Exchange to ask the authorization server to issue a new token for the Shipping API, carrying the user identity and calling service context.

General flow:

```text
Client          Order API          Authorization Server       Shipping API
  |                 |                         |                       |
  |-- user token -->|                         |                       |
  |                 |-- token exchange ------>|                       |
  |                 |   subject_token         |                       |
  |                 |   actor_token           |                       |
  |                 |   requested_token_type  |                       |
  |                 |<-- new token -----------|                       |
  |                 |-------------------------------- access token --->|
  |                 |                         |                       |
```

The new token can be restricted to a single resource server, a smaller set of scopes, or a different token type. The authorization server decides whether to issue it based on the requesting client's identity, the validity of the incoming tokens, delegation relationships, and policies for the target resource.

Token Exchange does not automatically create additional permissions. A new token is issued only when the authorization server has sufficient basis to allow the client to perform that action. If the subject token only permits reading orders, the exchanged token must not arbitrarily grant permission to cancel orders or access payment data.

## 2. Subject Token: The Subject the Token Represents

`subject_token` is the token describing the subject on whose behalf the exchange request is being made. The subject may be a user, a workload, or another principal depending on the system. This token is usually a previously issued access token, though RFC 8693 allows other incoming token types when supported by the authorization server.

`subject_token_type` indicates the type of token sent in `subject_token`. This is a required parameter. Common values are URIs identifying the token type, for example:

```text
urn:ietf:params:oauth:token-type:access_token
```

Some token types identified in the OAuth ecosystem include:

| Token type URI | Meaning |
|---|---|
| `urn:ietf:params:oauth:token-type:access_token` | OAuth access token |
| `urn:ietf:params:oauth:token-type:refresh_token` | OAuth refresh token |
| `urn:ietf:params:oauth:token-type:id_token` | OpenID Connect ID Token |
| `urn:ietf:params:oauth:token-type:jwt` | JWT used as an incoming token |
| `urn:ietf:params:oauth:token-type:saml1` | SAML 1.1 assertion |
| `urn:ietf:params:oauth:token-type:saml2` | SAML 2.0 assertion |

The authorization server only needs to support the token types it can verify and has a policy to accept. A client's declaration of `subject_token_type` does not prove the token actually belongs to that type or is trustworthy. The authorization server must verify the token by its issuer, signature or lookup mechanism, lifetime, audience, and type-specific rules.

The subject token answers the question "who is the subject being represented?". It does not necessarily answer "which service is sending the request?". These two identities must be distinguished when an intermediary service calls a downstream API on behalf of a user.

## 3. Actor Token: The Party Currently Acting

`actor_token` identifies the actor—that is, the client, service, or principal acting on behalf of the subject. This field is optional in a Token Exchange request. If `actor_token` is present, the client must include `actor_token_type` to describe its type.

For example, a user is the subject and the Order API is the actor when the Order API calls the Shipping API to create a shipping label per the user's request. The subject token carries the user's identity; the actor token carries the Order API service's identity.

| Concept | Question | Example |
|---|---|---|
| Subject | On whose behalf is the action performed? | User `user-123` |
| Actor | Which component is performing the action? | Service `order-api` |
| Client calling Token Exchange | Who is asking the authorization server to exchange the token? | Workload `order-api` authenticated with the authorization server |

In some architectures, the client making the Token Exchange request is also the actor. However, you should not assume these two identities are always identical. The authorization server must determine the actor from client authentication and/or the actor token per policy, then verify whether the actor is permitted to act on behalf of the subject.

The actor token must also be verified. Do not trust a service name, `sub`, role, or claim self-declared by the client in the request. If the actor token is a JWT, verify its signature, issuer, audience, expiration, and identity claims. If it is an opaque token, inspect it via a trusted mechanism supported by the authorization server.

### Impersonation and Delegation

Two models are commonly discussed in token exchange:

- **Impersonation:** the service is allowed to act under the subject's identity within a controlled scope. The target system may see the represented subject without necessarily receiving the full actor identity in the permission context.
- **Delegation:** the actor performs the action on behalf of the subject and the actor's identity is preserved so the target system can distinguish who is acting for whom.

In the delegation model, preserving the actor identity helps with auditing and applying separate policies to intermediary services. RFC 8693 provides a way to represent the actor in a JWT via the `act` claim. A token can contain the subject in `sub` and the actor in `act`, for example:

```json
{
  "iss": "https://identity.example.com/",
  "sub": "user-123",
  "aud": "https://shipping.example.com/",
  "act": {
    "sub": "order-api"
  },
  "scope": "shipment:create"
}
```

This example shows the user remains the subject, while `order-api` is the actor. When there are multiple delegation steps, the `act` claim can be nested to represent the actor chain per RFC 8693 rules. The resource server must understand this structure and log audit records for both the subject and the actor.

The `may_act` claim can be used in a subject token to indicate that an actor is permitted to act on behalf of the subject under policy. This is not self-granted permission: the authorization server must still verify the information and enforce authorization rules. If the system does not use these claims, an equivalent policy mechanism is needed to verify the subject-actor relationship.

## 4. Requested Token Type: Desired Output Token Type

`requested_token_type` indicates which type of token the client wants the authorization server to issue. This parameter is optional. If omitted by the client, the default per RFC 8693 is:

```text
urn:ietf:params:oauth:token-type:access_token
```

For example, the client wants an OAuth access token for the target API:

```text
requested_token_type=urn:ietf:params:oauth:token-type:access_token
```

`requested_token_type` describes the output token type, unlike `subject_token_type` and `actor_token_type`, which describe input token types. Do not swap these parameters:

| Parameter | Applies to | Role |
|---|---|---|
| `subject_token_type` | `subject_token` | Declares the type of the incoming subject token |
| `actor_token_type` | `actor_token` | Declares the type of the incoming actor token; required when an actor token is present |
| `requested_token_type` | Output token | Requests the token type the authorization server should issue |
| `issued_token_type` | Response | Indicates the actual token type that was issued |

The authorization server may not support the requested token type or may not allow the client to receive that type. In that case, it can return an appropriate error per protocol and policy. The client must not assume the output token has the requested type if the response indicates a different type.

## 5. Token Exchange Request under RFC 8693

Token Exchange uses the OAuth token endpoint or an endpoint configured for this protocol. The request uses HTTP POST with `application/x-www-form-urlencoded` content. The client must authenticate using the method required by the authorization server.

Key parameters:

| Parameter | Required? | Meaning |
|---|---|---|
| `grant_type` | Yes | Must be `urn:ietf:params:oauth:grant-type:token-exchange` |
| `subject_token` | Yes | Token representing the subject |
| `subject_token_type` | Yes | Type of the subject token |
| `actor_token` | No | Token representing the actor |
| `actor_token_type` | When `actor_token` is present | Type of the actor token |
| `requested_token_type` | No | Desired output token type; defaults to access token |
| `audience` | No | Identifier of the target resource server or audience |
| `resource` | No | URI identifying the target resource per the resource indicators mechanism |
| `scope` | No | Scope requested for the output token |

Illustrative request for the Order API requesting a token for the Shipping API:

```http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Authorization: Basic <order-api-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Atoken-exchange&
subject_token=USER_ACCESS_TOKEN&
subject_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token&
actor_token=ORDER_API_ACTOR_TOKEN&
actor_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token&
requested_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token&
audience=https%3A%2F%2Fshipping.example.com&
scope=shipment%3Acreate
```

This example uses access tokens as both the subject token and the actor token to illustrate the two distinct roles. In real systems, the actor token may be a dedicated token for the workload. The client must authenticate to the authorization server using its own credentials; do not use `subject_token` as proof of client authentication unless a specific profile and policy permit it.

`audience` and `resource` help restrict the output token to the intended API or resource. `scope` requests the set of permissions for the new token. The authorization server may narrow permissions based on previously granted permissions, the subject's permissions, the actor, the client, the target resource, and internal policy. It should not issue a broader token merely because the client requested it.

## 6. Response and Meaning of `issued_token_type`

When the exchange succeeds, the authorization server returns the new token. The response includes key fields:

| Field | Meaning |
|---|---|
| `access_token` | Value of the newly issued token; the field name remains `access_token` per protocol, even when the issued token type is not a regular access token |
| `issued_token_type` | URI indicating the actual type of token issued |
| `token_type` | OAuth token usage type, typically `Bearer` |
| `expires_in` | Remaining lifetime of the token in seconds, if returned |
| `scope` | Actual granted scope if different or returned per policy |
| `refresh_token` | May appear if permitted by the authorization server and required by policy |

Example response:

```json
{
  "access_token": "eyJhbGciOiJSUzI1NiIsImtpZCI6ImRvd25zdHJlYW0ifQ...",
  "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "shipment:create"
}
```

`issued_token_type` is a URI describing the format/type of the issued token; `token_type` is the usage scheme in HTTP authorization, such as Bearer. These two fields do not mean the same thing. The client needs to check `issued_token_type` to ensure the new token is of a type accepted by the subsequent flow.

If the authorization server issues a token of a type different from what was requested, the client must handle it according to the agreed contract. Do not decode a token and guess its type solely from its JWT structure. A JWT can be an access token, an ID Token, or another assertion; the JWT format does not determine intended usage.

## 7. Example: Calling a Downstream API on Behalf of a User

A user requests to create a shipping order. The web client sends an access token intended for the Order API. The Order API verifies the token and checks the `orders:create` permission. When it needs to create a shipment, the Order API calls Token Exchange with:

- `subject_token`: the user's access token, to preserve the subject context.
- `actor_token`: a token identifying the Order API, to prove which service is performing the action.
- `subject_token_type` and `actor_token_type`: URIs describing the type of each incoming token.
- `audience` or `resource`: the Shipping API as target.
- `scope`: requesting only `shipment:create`.
- `requested_token_type`: requesting an access token for the target API.

The authorization server verifies the Order API client, the subject token, the actor token, and the policy permitting the Order API to create shipments on behalf of the user. If successful, it issues a token with the user as subject, the Shipping API as audience, and appropriate permissions. The Shipping API verifies the token and can audit both the user and the intermediary service.

If the actor is not permitted to perform that operation, the authorization server rejects the exchange. If the user lacks permission to create a shipment, successful authentication of the Order API is not sufficient to grant permission. If the original token was intended only for the Order API, the new token needs an audience matching the Shipping API per issuance policy.

## 8. Token Exchange with Multiple Services and Actor Chains

In a multi-tier system, a request may pass through a Gateway, Order API, and Fulfillment API before reaching the Shipping API. Each token exchange can create a new actor context or preserve the delegation chain according to policy.

For example, an actor chain in a JWT token can be represented using nested `act` claims:

```json
{
  "sub": "user-123",
  "act": {
    "sub": "order-api",
    "act": {
      "sub": "api-gateway"
    }
  },
  "aud": "https://shipping.example.com/"
}
```

This example shows that Order API is the current actor and API Gateway was the actor in the previous step. The resource server must understand how to read the current actor and previous actors according to the RFC 8693 structure. If the system only needs to audit one actor, a simpler model may be used; what matters is not losing the information needed to check accountability and apply policy.

Do not forward an arbitrary actor token from an external request. Each actor must be verified and authorized by the authorization server in the delegation chain. If the actor chain is too long or contains an untrusted component, the authorization server can reject the request according to policy.

## 9. Permissions and Audience of the New Token

Token Exchange is often used to downscope—that is, issue a token with fewer permissions than the incoming token. Downscoping helps reduce the impact if an intermediary service's token is compromised.

For example, the subject token has:

```text
scope = orders:read orders:update shipments:create payments:refund
aud   = order-api
```

The Order API only needs to call the Shipping API to create a shipping label. The output token should be restricted:

```text
scope = shipment:create
aud   = shipping-api
```

The authorization server must verify that the new scope is a subset of, or validly derived from, the permissions granted to the subject, actor, and client. Exact rules depend on the authorization model, but you must never assume every scope in the incoming token can be transferred to every API.

Audience and resource must also be constrained. A token intended for the Shipping API should not be accepted by the Billing API. Each resource server must verify its own audience and check scopes for each operation. Having a valid signature does not mean the token is allowed to be used at every service.

## 10. Common Security Risks

- **Confusing subject with actor:** audits record only the user while omitting the service executing the action, or vice versa. Clearly define `sub` and `act` in the contract.
- **Trusting incoming tokens without verification:** an attacker can send a forged token or a token from another issuer. The authorization server must verify the token's issuer, signature/state, expiration, audience, and policy.
- **Trusting a client-selected `actor_token`:** the actor can be spoofed. Verify the actor's identity and permission to act on behalf of the subject.
- **Requesting an overly broad output token:** a client might ask for scopes or audiences beyond its needs. The authorization server must downscope per policy and reject unauthorized resources.
- **Confusing `requested_token_type` with `subject_token_type`:** the system misprocesses the input type or misuses the output token. Read and validate each parameter separately.
- **Using an ID Token as an access token:** an ID Token is for an OIDC client to confirm an authentication result. Only accept an ID Token as a subject token when the authorization server explicitly supports it with appropriate validation rules; never send an ID Token to an API in place of an access token.
- **Losing the actor chain:** an intermediary service overwrites the previous actor without keeping the required trail. Define delegation chain and audit policies.
- **Logging tokens:** subject tokens, actor tokens, and new tokens are all credentials. Do not write raw values to logs, traces, or metrics.
- **Using tokens for the wrong resource:** a new token is issued or used with an inappropriate audience. Bind a specific audience/resource and verify it at the resource server.

## 11. Protecting the Token Exchange Endpoint

The Token Exchange endpoint processes credentials that can represent both users and services. The authorization server should protect the endpoint with the following measures:

- Authenticate clients using a method suited to the client type and workload architecture; prefer credentials that can be rotated and lifecycle-managed.
- Only allow registered clients to use the Token Exchange grant type.
- Verify every subject token and actor token by issuer, token type, signature or introspection, expiration, and audience.
- Enforce clear policies for subject-actor relationships, audience/resource, scope, and output token type.
- Limit the number of incoming tokens, request size, call rate, and processing time.
- Use TLS; never pass tokens in URLs or write tokens to logs.
- Design output tokens with appropriate TTLs and narrow audiences; consider sender-constrained tokens such as mTLS or DPoP when supported by the system.
- Record sufficient audit logs to trace client, subject, actor, resource, granted scope, and allow/deny decisions without storing raw credentials.

The resource server must also validate the output token according to the proper profile. It must verify issuer, audience, lifetime, token type, and permissions. If a JWT contains an `act` claim, the API can use the actor information for auditing or policy enforcement, but only after the token has been verified.

## 12. Protocol Errors and Handling

The authorization server may reject a Token Exchange when the request is malformed, incoming tokens are invalid, the client is unauthorized, the actor is not delegated, the token type is unsupported, or the scope/resource exceeds policy. OAuth errors must be returned per protocol rules; responses should not leak sensitive information such as whether a token exists or internal policy details.

Clients should distinguish fixable request errors, authentication/authorization errors, and transient errors. Do not loop indefinitely with the same incoming token when the authorization server has rejected it due to policy. For transient network errors, retries must be bounded and avoid generating unnecessary tokens.

If the token exchange succeeds but the target service rejects the request, inspect the audience, scope, token type, and actor policy. Do not resolve errors by arbitrarily requesting broader scopes.

## 13. Design and Integration Checklist

Before deploying Token Exchange, the development team should confirm:

- [ ] `subject_token` represents the right subject and `subject_token_type` accurately describes the incoming token type.
- [ ] If `actor_token` is sent, `actor_token_type` is present and the actor is verified from a trusted source.
- [ ] The client requesting the exchange is authenticated and authorized to use this grant type.
- [ ] Policy clearly distinguishes the subject, actor, exchange-calling client, and target resource server.
- [ ] `requested_token_type` is handled separately from incoming token type parameters.
- [ ] The client checks `issued_token_type` in the response and does not infer token type from format.
- [ ] Audience/resource and scope of the output token are restricted to actual needs and least-privilege policy.
- [ ] Resource servers verify issuer, audience, expiration, scope, and actor claim if present.
- [ ] Delegation chain preserves enough detail for auditing and policy checks when multiple intermediary services exist.
- [ ] Subject token, actor token, and output token are never written to logs or traces.
- [ ] TTL, revocation mechanisms, sender constraints, and monitoring are in place commensurate with API sensitivity.

Token Exchange helps transfer authorization context across services while preserving subject, actor, and permission limits for the target resource. By properly understanding incoming token types, output token types, and subject-actor policies, a system can call downstream services on a user's behalf while maintaining accountability and reducing credential blast radius.
