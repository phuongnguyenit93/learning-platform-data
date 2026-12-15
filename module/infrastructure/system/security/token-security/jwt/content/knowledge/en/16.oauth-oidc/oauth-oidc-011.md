# Token Exchange and Avoiding Forwarding Tokens to the Wrong Recipient

## 1. Why Is Token Exchange Needed?

In a multi-API system, a service often receives an access token from a client and then needs to call another service downstream. For example, an ordering application receives a token intended for the Orders API, and then needs to call the Payments API to process payment.

If the Orders API forwards the original token as-is to the Payments API, that token may not have been issued for the Payments API. Forwarding a token to the wrong recipient can cause:

- A resource server accepting a token originally intended only for a different API.
- A single broad-privilege token being reused across many services.
- An intermediary service inadvertently becoming a confused deputy, exercising its own privileges instead of the user's granted permissions.
- Inability to distinguish the user (subject) from the service acting on their behalf (actor).
- Exposure of tokens across more components than necessary.

OAuth 2.0 Token Exchange, defined in RFC 8693, provides a protocol for a client to submit an existing token to an Authorization Server (AS) and request a new token suited for a different context. The new token can be constrained by resource, audience, scope, token type, and authorization policy.

The goal is for each resource server to receive the exact credential issued for it, with the minimum permissions needed. Token exchange does not automatically make every request safe: the AS must still authenticate the client, validate input tokens, and decide whether to permit the exchange.

This article falls within the general OAuth, OpenID Connect, and JWT scope; it is independent of Java, Spring Security, or any specific framework.

## 2. How Does Token Exchange Work?

RFC 8693 defines an extension OAuth grant type with the value:

~~~text
urn:ietf:params:oauth:grant-type:token-exchange
~~~

The client sends a request to the AS token endpoint. The request typically contains:

| Parameter | Meaning |
| --- | --- |
| grant_type | Must be the token exchange grant type |
| subject_token | Token representing the subject the client wants to exchange |
| subject_token_type | Identifier of the `subject_token` type |
| actor_token | Token representing the actor performing the exchange, if any |
| actor_token_type | Identifier of the `actor_token` type; mandatory when `actor_token` is sent |
| resource | Resource URI where the new token is intended to be used; may appear multiple times per profile |
| audience | Intended logical audience identifier of the new token; may appear multiple times |
| scope | Permissions requested by the client for the new token |
| requested_token_type | Token type the client wishes to receive, if specified |

The AS checks the client, subject token, actor token, and authorization policy. If permitted, the AS issues a new token and returns the actual issued token type along with related metadata.

~~~mermaid
sequenceDiagram
    participant C as Client / Service A
    participant AS as Authorization Server
    participant B as Resource Server B
    C->>AS: Token exchange request (subject_token, resource/audience, scope)
    AS->>AS: Authenticate client
    AS->>AS: Validate subject and optional actor
    AS->>AS: Authorize delegation and target resource
    AS-->>C: New access token for Resource Server B
    C->>B: Authorization: Bearer new-token
    B->>B: Validate issuer, signature, audience, expiry and scope
    B-->>C: Protected resource response
~~~

Token exchange is a token-issuance protocol. It does not require input or output tokens to be JWTs; the AS can use JWTs, opaque tokens, or other token types per profile. When the output token is a JWT access token, JWT validation rules must still be enforced at the resource server.

## 3. Distinguishing `subject_token` and `actor_token`

These two tokens represent two different roles:

- **Subject** is the user or entity whose permissions/access are being represented.
- **Actor** is the client or service performing the action on behalf of the subject.

Example:

- Alice logs in and holds an access token intended for the Frontend API.
- The Orders Service receives Alice's request and needs to call the Payments API.
- Orders Service is the actor; Alice is the subject.
- Orders Service asks the AS to exchange the incoming token for a token dedicated to the Payments API.

The request can send a `subject_token` representing Alice and an `actor_token` representing Orders Service. `actor_token` is optional in the protocol; if `actor_token` is sent, `actor_token_type` must be declared. The AS decides based on policy whether that actor is permitted to act on behalf of the subject.

Example request represented in form encoding:

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.example
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-authentication>

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Atoken-exchange
&subject_token=<subject-access-token>
&subject_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token
&actor_token=<orders-service-token>
&actor_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token
&resource=https%3A%2F%2Fpayments.example%2F
&scope=payments.write
~~~

This is an illustrative example; client authentication method, accepted input token types, and parameters depend on AS configuration. Never place real tokens in URLs, logs, documentation, or implementation examples.

### Impersonation and Delegation

RFC 8693 supports different semantic models:

- **Impersonation:** the actor is permitted to act as the subject; the resource server may see the subject's identity as the entity performing the action.
- **Delegation:** the actor acts on behalf of the subject while preserving information that the actor is a separate entity.

In the delegation model, the `act` claim is defined by RFC 8693 to represent the actor in the output token; it can carry actor details and nested actor chains per the RFC's semantics. A system may define an additional custom claim such as `may_act` to describe potential actors allowed to act on behalf of the subject, but this must be a profile/Authorization Server convention rather than assumed to be a mandatory standard claim in every implementation. Regardless of which claim is used, that information must reside in a verified token and be enforced according to authorization policy.

Never assume that possessing `subject_token` is enough for any client to represent the subject. The AS must verify client/actor identity, delegation relationship, and target of the new token.

## 4. Audience and Resource: Who Is the New Token Intended For?

This is the core mechanism for avoiding forwarding tokens to the wrong recipient.

### Audience

The `audience` parameter in token exchange asks the AS to issue a token for a specific logical recipient. With JWT access tokens, the `aud` claim in the output token identifies the resource server or servers permitted to receive the token per profile.

Example:

~~~json
{
  "iss": "https://identity.example",
  "sub": "alice",
  "aud": "https://payments.example/",
  "scope": "payments.write",
  "exp": 1893453600
}
~~~

The Payments API must check whether `aud` contains the exact identifier it is configured to accept. A token with a valid signature whose `aud` is only the Orders API must still be rejected by the Payments API.

### Resource

The `resource` parameter is defined in RFC 8707. It identifies a resource server by URI and helps the AS issue a token appropriate for the requested resource. A resource indicator is an input to the token issuance decision; it is not proof that the client has permission to access that resource.

The AS needs to check:

- Is the Resource URI in the registered/permitted resource list?
- Is the client permitted to request tokens for that resource?
- Does the subject have access rights to that resource?
- Is the actor permitted to call that resource on behalf of the subject?
- Does the requested scope match the resource and policy?

Do not automatically copy all audiences or resources from the input token to the output token. Recipient selection must follow the request and AS policy.

### Distinguishing `audience`, `resource`, and `scope`

| Component | Answers the Question |
| --- | --- |
| `audience` | Which logical recipient is the new token intended for? |
| `resource` | Which resource URI is the client requesting the token to use at? |
| `scope` | Which actions is the new token permitted to perform? |
| `subject` | On whose behalf are permissions being represented? |
| `actor`/`client` | Which entity is requesting or acting on behalf of the subject? |

Audience restricts where the token is accepted; scope restricts permitted actions. Having the right audience does not mean having sufficient permissions, nor does having a matching scope permit using the token at a different audience.

## 5. Token Forwarding and Confused Deputy

### Forwarding Input Tokens to the Wrong Resource

Suppose the Frontend sends an access token intended for the Orders API. The Orders API then calls the Payments API and forwards that exact token.

~~~mermaid
flowchart TD
    U["Client holds token aud=orders-api"] --> A["Orders API"]
    A -->|"Forward raw token"| B["Payments API"]
    B --> C{"Does aud contain payments-api?"}
    C -- No --> D["Reject token"]
    C -- Yes --> E["Continue checking scope and claims"]
~~~

If the Payments API validates audience properly, a token scoped solely to the Orders API will be rejected. If the Payments API omits audience validation, the token could be accepted beyond its intended scope.

### Confused Deputy

Confused deputy occurs when a broadly privileged service is tricked by a caller into performing an action the caller is not authorized to perform. For example, Orders API holds a service credential to call Payments API. Alice asks Orders API to perform an operation; if Orders API uses its full-privilege service credential without checking Alice's permissions, it can inadvertently lend its own authority to bypass the subject's limits.

Token exchange helps the AS produce a downstream token that simultaneously binds:

- Subject as Alice.
- Actor as Orders API.
- Audience/resource as Payments API.
- Scope containing only authorized actions.
- Short lifetime and additional constraints per policy.

The resource server can check both subject and actor to enforce business policy, such as allowing Orders Service to perform payment capture only when the request corresponds to a valid order.

Token exchange does not automatically fix a broken authorization design. If the AS issues overly broad tokens or fails to authenticate the actor, confused deputy can still occur.

## 6. Do Not Use ID Tokens as Access Tokens for APIs

In OpenID Connect, an ID Token is a credential carrying authentication details about an end-user intended for an OIDC Client (Relying Party). The `aud` claim of an ID Token identifies the receiving client, not a resource server/API by default.

Therefore:

- Never send an ID Token to an API as a bearer access token merely because it is a JWT with a valid signature.
- APIs must require an access token issued specifically for that API.
- Clients must validate ID Tokens per OIDC rules, including issuer, audience, lifetime, and related protocol checks.
- If an AS supports token exchange using an ID Token as `subject_token`, perform it only when permitted by policy and supported token types; the output token must still be the right token type and right audience for the API.

A JWT with a valid signature does not self-identify as an access token, ID Token, or another token type. Token type, issuer, audience, and profile must all be validated together.

## 7. Secure Token Exchange Flow at the Authorization Server

The AS is the decision point for issuing new tokens. Never merely check that `subject_token` decodes or has a valid signature and then issue tokens for whatever audience the client requests.

Recommended procedure:

1. **Authenticate the client:** validate client authentication per registered method; bind the request to that specific client.
2. **Check the grant:** confirm the client is permitted to use the token exchange grant.
3. **Identify token types:** validate `subject_token_type` and `actor_token_type`; never guess token type from string appearance.
4. **Validate subject token:** verify signature/introspection, issuer, audience, lifetime, token type, and status per policy.
5. **Validate actor token if present:** authenticate the actor and delegation authority; bind the actor to the calling client per profile.
6. **Determine target:** confirm `resource`/`audience` is valid and requested by the client within permitted bounds.
7. **Evaluate scope:** compute the intersection of subject permissions, actor/client permissions, resource policy, and requested scope.
8. **Enforce delegation/impersonation policy:** decide which subject/actor will be represented in the output token.
9. **Issue new token:** set target audience/resource, scope, lifetime, token type, and required claims per profile.
10. **Return typed response:** the client must check `issued_token_type`, `token_type`, `expires_in`, and the actual granted `scope`.

~~~mermaid
flowchart TD
    A["Receive token exchange request"] --> B["Authenticate client"]
    B --> C{"Client allowed to use grant?"}
    C -- No --> X["Reject"]
    C -- Yes --> D["Validate subject_token and token type"]
    D --> E{"Subject token valid?"}
    E -- No --> X
    E -- Yes --> F{"Has actor_token?"}
    F -- Yes --> G["Validate actor and delegation relationship"]
    F -- No --> H["Apply policy for client"]
    G --> I{"Actor allowed to act?"}
    I -- No --> X
    I -- Yes --> J["Check resource, audience, and scope"]
    H --> J
    J --> K{"Request within permitted bounds?"}
    K -- No --> X
    K -- Yes --> L["Issue new token per target policy"]
    L --> M["Return issued_token_type, token_type, scope, and expires_in"]
~~~

### Permissions of the Output Token

Do not assume the new token inherits all permissions of `subject_token`. The AS must enforce policies restricting:

- Target resource/audience.
- Granted scope.
- Token lifetime.
- Token type.
- Subject and actor.
- Sender constraint if required by profile.
- Sensitive claims permitted to be forwarded.

`scope` in the response reflects the actual granted permissions when the AS returns that field. The client must not assume the AS granted all requested scopes; it must handle the response and issued token accordingly.

## 8. Request and Response Examples

### Request

Example of Orders Service client requesting a new token for the Payments API:

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.example
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-authentication>

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Atoken-exchange
&subject_token=<orders-user-access-token>
&subject_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token
&resource=https%3A%2F%2Fpayments.example%2F
&scope=payments.write
&requested_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token
~~~

In this example `actor_token` is omitted; the AS must enforce policy based on the authenticated client and subject token. If separate actor representation or dedicated proof for the actor is required, the profile may mandate `actor_token`.

### Response

~~~json
{
  "access_token": "<new-access-token>",
  "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "payments.write"
}
~~~

The illustrative fields show:

- `access_token` is the newly issued token.
- `issued_token_type` describes the type of token issued.
- `token_type` describes how the client presents the token at the resource server, e.g., Bearer.
- `expires_in` is the returned lifetime.
- `scope` is the actual granted scope if included in the response.

The client must use the new token for the Payments API according to its exact token type. Never fall back to `subject_token` when token exchange fails.

### Example Output JWT Access Token

If the AS issues a JWT access token per RFC 9068, the header may use `typ` set to `at+jwt` and the payload may contain:

~~~json
{
  "iss": "https://identity.example",
  "sub": "alice",
  "aud": "https://payments.example/",
  "client_id": "orders-service",
  "scope": "payments.write",
  "iat": 1893450000,
  "exp": 1893450300,
  "jti": "issued-token-id",
  "act": {
    "sub": "orders-service"
  }
}
~~~

This is an illustrative payload for a delegation model; exact claims and structure depend on the profile. The resource server must not trust this JSON merely because decoding succeeds. It must verify signature, issuer, audience, timing, token type, and scope. If the profile uses the `act` claim, check the actor against policy.

## 9. Token Verification at the Resource Server

Token exchange is only meaningful if the resource server verifies the exact token issued for it. An access token with a valid signature but wrong audience must still be rejected.

The resource server should:

1. Accept only the access token type specified by the profile; reject arbitrary ID Tokens or subject tokens.
2. Verify signature or introspection against trusted sources; keep the algorithm allowlist independent of the token.
3. Verify the issuer matches the configured AS.
4. Verify the audience contains the exact identifier of the resource server.
5. Check `exp`, `nbf`, and timing bounds.
6. Verify scope is sufficient for the current operation.
7. Check `client_id`, subject, and actor if required by policy.
8. Check token type/profile; for RFC 9068 JWT access tokens, enforce `typ: at+jwt` and profile requirements.
9. If the token is sender-constrained, verify proof of key possession via the corresponding DPoP or mTLS mechanism.
10. Reject tokens with mismatched audiences, even when the signature is valid.

~~~mermaid
flowchart TD
    A["Payments API receives access token"] --> B["Parse per access-token profile"]
    B --> C["Verify signature / introspection"]
    C --> D{"Issuer and token type valid?"}
    D -- No --> X["Reject"]
    D -- Yes --> E{"aud contains Payments API?"}
    E -- No --> X
    E -- Yes --> F{"Token still valid?"}
    F -- No --> X
    F -- Yes --> G{"scope sufficient for operation?"}
    G -- No --> X
    G -- Yes --> H["Check subject, actor, and sender constraint"]
    H --> I{"Policy allows?"}
    I -- No --> X
    I -- Yes --> J["Execute operation"]
~~~

### Do Not Treat Audience as an Arbitrary String

Audience identifiers must be configured consistently between the AS and resource server. Avoid loose substring or prefix matching. For example, audience `https://api.example` must not match `https://api.example.attacker.invalid` simply because they share a prefix.

If `aud` is an array, the resource server must check that one element matches its configured identifier. If `aud` is a string, compare per profile rules. Do not normalize URIs in a way that collapses distinct resources into one.

## 10. Downscoping and Least Privilege

Token exchange is often used to mint a token with narrower privileges than the input token. This is downscoping.

Example:

| Attribute | Input Token | New Token |
| --- | --- | --- |
| Subject | Alice | Alice |
| Actor | Client/Service A | Service A if profile represents delegation |
| Audience | Orders API | Payments API |
| Scope | orders.read orders.write payments.read payments.write | payments.write |
| Lifetime | 30 minutes | 5 minutes |

This is illustrative; the AS decides actual privileges. The new token should carry no more permissions than what subject, actor, and policy allow. If a requested scope exceeds permissions, the AS may reject or issue a narrower set per published policy.

Do not assume every AS must automatically downscope solely because the client asked for a smaller scope. The client must inspect the actual scope in the response or token, and the resource server must enforce the granted permissions.

## 11. Sender-Constrained Tokens and Safe Forwarding

Bearer tokens can be used by any party holding the token. If a token is forwarded or leaked, another party can use it while valid if audience and policy match.

For systems needing to mitigate stolen-token risk, sender-constrained access tokens can be used:

- **mTLS-bound access token:** token is bound to a client certificate; the resource server checks the corresponding TLS client certificate proof.
- **DPoP-bound access token:** token is bound to a public key; the client sends a DPoP proof and the resource server verifies it per RFC 9449.

When a token is exchanged, the AS and profile must define whether the sender constraint is preserved, changed, or newly created. Never blindly copy a `cnf` claim or binding metadata. The output token must be bound to the key/certificate that the downstream client actually possesses and can prove.

If Orders Service exchanges a token and then passes it to another worker that does not possess the matching DPoP key or certificate, that worker cannot validly use the sender-constrained token. Perform the exchange for the actual downstream client/actor or design an appropriate delegation channel.

## 12. Common Implementation Mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Forwarding raw access tokens to another API | Token may have wrong audience or excessive permissions | Exchange token for the target resource/audience |
| Resource server fails to validate `aud` | Tokens intended for another API get accepted | Validate exact audience at every resource server |
| Using ID Tokens as access tokens | Confuses OIDC client audience with resource server | Use only profile-compliant access tokens |
| AS validates only `subject_token` without authenticating client | Any client can request token exchange | Authenticate client and check grant permission |
| Ignoring `actor_token` when policy requires delegation | Unable to identify which service is acting | Verify actor and delegation relationship |
| Trusting client-sent `actor_token` without validation | Attackers self-declare actors or misuse actor tokens | Check issuer, audience, token type, and client binding |
| Issuing new tokens for any `resource`/`audience` requested by client | Expands privileges and creates confused deputy | Allowlist resources, audiences, and client-resource policies |
| Carrying over all scopes from input token | Downstream token is over-privileged | Downscope based on subject, actor, resource, and policy |
| Ignoring `issued_token_type`/`token_type` | Client misuses credential type | Check actual returned token type |
| Assuming token exchange always returns a JWT | Client or API mishandles format | Rely on `issued_token_type` and profile |
| Failing to check `act`/`subject` when delegation requires separation | Loses who is acting on behalf of whom | Enforce explicit subject/actor policies |
| Forwarding sender-constrained tokens to keyless clients | Downstream requests fail or binding design breaks | Exchange/bind tokens for the client holding the key |
| Falling back to input token when exchange fails | Bypasses downstream audience and policy | Fail closed; never fall back to wrong-recipient token |
| Logging `subject_token`, `actor_token`, or new `access_token` | Bearer credential leakage | Redact tokens and restrict logs |

## 13. Test Suite

Suppose Orders Service needs to call Payments API using token exchange. The AS allows client `orders-service` to request resource Payments API and scope `payments.write` only if Alice holds the corresponding permission.

| Case | Expected Result |
| --- | --- |
| Authenticated client, valid subject token, permitted resource/audience and scope | **Issue new token** for Payments API |
| Client not permitted to use token exchange grant | **Reject** |
| `subject_token` expired or invalid signature | **Reject** |
| `subject_token` has an audience disallowed as input by policy | **Reject** |
| Unsupported `subject_token_type` | **Reject** |
| `actor_token` sent without `actor_token_type` | **Reject request** |
| `actor_token` expired or not belonging to permitted actor/client | **Reject** |
| Actor not permitted to represent subject | **Reject** |
| Client requests resource outside allowlist | **Reject** |
| Client requests Payments API but AS issues token with only `aud=Orders API` | Must not be used at Payments API; AS must issue for right recipient or reject |
| Requested scope exceeds subject/actor permissions | **Reject or grant narrower scope** per published policy |
| Response returns narrower scope than requested | Client may use only the actual granted scope |
| New token has valid signature but `aud` omits Payments API | Payments API **rejects** |
| Token has right `aud` but lacks `payments.write` | Reject write operation |
| Token is an ID Token with OIDC client `aud` | API **rejects** as access token |
| Input token forwarded raw to Payments API with `aud=Orders API` | Payments API **rejects** |
| Token exchange fails due to AS timeout | Do not fall back to wrong-audience input token |
| Sender-constrained token sent by client lacking key/certificate | **Reject** sender proof |
| New token expired or before `nbf` | **Reject** |
| Token has `act` claim whose actor is disallowed by policy | **Reject** |

Testing must verify both sides:

- The AS does not issue tokens for resources/audiences or scopes outside policy.
- The resource server rejects tokens with wrong audience, wrong type, wrong timing, or insufficient permissions, even when the signature is valid.

## 14. Key Takeaways

- Token exchange per RFC 8693 lets an existing token be exchanged for a new token tailored to the Authorization Server's context and policy.
- `subject_token` represents the subject; `actor_token` represents the actor if used. Never conflate the two roles.
- `audience` identifies the logical recipient; `resource` identifies the resource URI; `scope` specifies permissions. All three must be checked separately.
- Never forward raw tokens to another API unless the token was issued for that API.
- The AS must authenticate the client, validate the subject token, validate the actor token if present, and verify requested permissions before issuing a new token.
- Output tokens must be constrained by resource, audience, scope, lifetime, subject, and actor.
- Resource servers must verify issuer, signature/introspection, audience, timing, token type, and scope before executing operations.
- ID Tokens are for OIDC clients; never default to using them as API access tokens.
- Sender constraints like mTLS or DPoP must be preserved/bound properly to the downstream client holding the key.
- If token exchange fails or no right-audience token exists, reject the request; never fall back to a wrong-recipient token.

### Standard References

- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): grant type, subject/actor tokens, token types, and delegation.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): `resource` parameter and scoping tokens to resource servers.
- [RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile, `typ`, and audience.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): current OAuth security best practices.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): using bearer access tokens and forwarding risks.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): sender-constrained tokens using mTLS.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof-of-possession and binding tokens to keys.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): role of ID Tokens, issuer, audience, and OIDC validation.
