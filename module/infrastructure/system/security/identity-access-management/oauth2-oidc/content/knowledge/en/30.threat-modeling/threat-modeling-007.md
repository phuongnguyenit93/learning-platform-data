# Audience Confusion and Token Substitution

In OAuth 2.0 and OpenID Connect (OIDC), a token with a valid signature is not automatically permitted for every application or API in the same system. Tokens are issued for a specific recipient, a specific purpose, and a specific set of privileges. If a Resource Server (RS) checks only the signature and expiration while ignoring audience, issuer, or token type, an attacker can take a token valid in one context and use it in another. This class of risks is commonly referred to as audience confusion and token substitution.

For example, an ID token is issued to a web application to confirm a user logged in. If the Orders API accepts that ID token as an access token simply because it bears a signature from the same OpenID Provider, the API has confused both the token type and the intended recipient. Likewise, an access token intended for the Profile API must not automatically be accepted by the Billing API. Every recipient must validate tokens according to its own protocol, token type, issuer, audience, and policies.

## 1. Distinguishing Audience Confusion and Token Substitution

The two concepts are closely related yet describe two viewpoints:

- **Audience confusion:** a system fails to accurately determine which recipient a token was issued for, or accepts tokens with an inappropriate audience.
- **Token substitution:** a token valid in context A is substituted into context B, where it was never issued to be used.

Token substitution usually succeeds when audience confusion exists or when servers fail to distinguish token types. A digital signature only indicates that a token was signed by an issuer possessing the matching key; it does not prove the token belongs to the specific API, client, tenant, or purpose handling the current request.

| Attribute | Question to Answer |
|---|---|
| Issuer (`iss`) | Which identity system issued the token? |
| Audience (`aud`) | Which intended recipient was the token issued for? |
| Subject (`sub`) | Which user or principal does the token represent? |
| Client ID | Which application requested or received the token? |
| Token type/profile | Is this an access token, ID token, or another kind of JWT? |
| Scope/authorization details | Which operations does the token permit? |
| Tenant/resource context | Which organization or resource does the token apply to? |

No single field substitutes for the others. In particular, `client_id` is not audience; `sub` is not client; and a valid signature does not replace authorization checks.

## 2. Threat Model: Assets, Actors, and Trust Boundaries

A solid threat model begins by identifying assets to protect and components authorized to make decisions. In OAuth/OIDC, assets typically include:

- Access tokens, ID tokens, refresh tokens, and authorization codes.
- Signing keys of the Authorization Server (AS)/OpenID Provider (OP).
- RP login sessions and RS API sessions.
- User, tenant, profile, order, and transaction data.
- Delegation relationships between users, clients, and workloads.
- API invocation rights, scopes, and per-resource policies.

Actors can include legitimate users, native/web apps, confidential clients, API Gateways, microservices, OP/AS, RS, and attackers who have acquired a valid token. An attacker may control an untrusted client, send requests directly to APIs, capture tokens from logs or browsers, or exploit an internal service performing incomplete token validation.

Trust boundaries must be clearly delineated:

1. Browsers or client apps submit credentials to the system.
2. The OP/AS authenticates users and issues tokens.
3. Gateways receive tokens and may route requests to other services.
4. Each RS decides whether to accept a token and permit the operation.
5. Downstream services may receive new tokens or identity context from upstream services.

An API must never implicitly trust every request arriving via an internal network or gateway. If a gateway can be misconfigured or compromised, each RS still needs to validate tokens and enforce its own authorization.

## 3. Common Token Substitution Scenarios

### 3.1 Using an ID Token as an Access Token

An OIDC ID token is issued to an OIDC client so the client can verify authentication results. The ID token's audience is typically `client_id`. An access token is issued to call protected resources; its audience must identify the corresponding RS or resource.

If an API accepts an ID token as a bearer credential, the API may accept a validly signed token that was issued for a web/mobile application rather than for the API. This breaks the boundary between user authentication and API access authorization.

Example:

~~~text
ID token:
  iss = https://login.example.net
  aud = customer-portal
  sub = user-42

Orders API expects:
  aud = orders-api
  token type = access token
~~~

The Orders API must reject the ID token because the audience is not intended for the API and the token type is wrong. Never simply decode the payload and extract `sub` to treat the request as authenticated.

### 3.2 Using API A's Access Token at API B

An access token intended for the Profile API may be signed by the same AS and still unexpired. If the Billing API validates only the signature, `exp`, and string scopes without checking `aud`, the Profile API's token can be accepted at the Billing API.

~~~text
Token:
  iss = https://login.example.net
  aud = profile-api
  scope = profile.read

Request:
  GET https://billing.example.net/invoices

Correct result:
  Billing API rejects because audience does not match.
~~~

The fact that two APIs trust the same issuer does not mean tokens for one API work at the other. Each RS must enforce its own expected audience.

### 3.3 Using Tokens from Another Issuer or Tenant

A multi-tenant system may share signing infrastructure or the same identity platform. If an API fails to validate the exact issuer or bind the tenant, a token from `tenant-a` can be used to access `tenant-b`'s data.

Never infer an issuer from email addresses, client-supplied domains, or unverified claims. Use configured, trusted issuers; if tenants are represented by dedicated claims, enforce those claims against policy only after signature and issuer verification succeed.

### 3.4 Using Tokens from Different Flows or JWT Types

A system may use JWTs for ID tokens, access tokens, logout tokens, DPoP proofs, client assertions, or internal tokens. If all components share keys and apply the same loose verification rules, a JWT minted for one purpose can be submitted to an endpoint meant for another.

This is cross-JWT confusion. Enforce explicit token typing, separate verification profiles, and non-interchangeable validation rules.

## 4. What Does Audience Mean in JWT and OAuth?

The `aud` claim identifies one or more intended recipients for which the token was issued. For API access tokens, the RS must verify that `aud` includes its own resource server identifier according to the configured profile and policy.

Example:

| Token | Expected Audience | Recipient |
|---|---|---|
| Access token for gateway | `gateway-api` | API Gateway |
| Access token for profile | `profile-api` | Profile API |
| Access token for orders | `orders-api` | Orders API |
| ID token for application | `customer-portal` | OIDC client `customer-portal` |

Audience must be matched against exact configured identifiers. Never use substring matching, broad wildcards, or checks like "`aud` contains `api`". If a JWT represents `aud` as an array, the RS must apply explicit policy over allowed audience sets; do not accept unfamiliar audiences simply because the array also contains its own identifier.

Secure designs generally issue access tokens for a specific resource. If a token carries multiple audiences, every recipient needs clear justification and policy for accepting it. Multiple audiences widen the blast radius if a token leaks.

### Audience Is Not `client_id`

`client_id` identifies the application that requested the token. `aud` identifies the token's recipient. One client can request access tokens for several APIs; with the same `client_id`, tokens for different APIs must carry different audiences.

Example:

~~~text
client_id = mobile-banking

Token A:
  client_id = mobile-banking
  aud = accounts-api

Token B:
  client_id = mobile-banking
  aud = payments-api
~~~

The Payments API must not accept Token A simply because `client_id` is `mobile-banking`. It must verify audience `payments-api` along with payment scopes and policies.

## 5. Distinguishing ID Tokens and Access Tokens

Both ID tokens and access tokens may be JWTs, signed by the same OP/AS, and carry the same subject. Yet their purposes and recipients differ.

| Criterion | ID Token | Access Token |
|---|---|---|
| Protocol/purpose | OIDC: authentication assertion about a login event. | OAuth 2.0: credential for accessing protected resources. |
| Primary consumer | OIDC client / Relying Party. | Resource Server. |
| Audience | OIDC `client_id`. | Resource server or resource-accepted audience. |
| Typical claims | `iss`, `sub`, `aud`, `exp`, `iat`, `nonce` when present, `azp` when applicable. | `iss`, `sub` depending on context, `aud`, `exp`, `scope` or authorization claims, `client_id` per profile. |
| Used to call APIs? | No. | Yes, if valid for that API. |
| Validation | Per OIDC Core at the client. | Per RS access-token profile and policy. |

A valid ID token only confirms that the client's OIDC authentication conditions were met. It does not grant permission to read profiles, make payments, or access API data. Conversely, an access token may lack full user-login details; the RS relies strictly on claims and privileges defined by the access token profile.

### Validating ID Tokens at the OIDC Client

The OIDC client must validate the ID token per OIDC Core, including:

- Signature and algorithm per trusted OP configuration.
- `iss` matches the configured issuer.
- `aud` contains the RP's `client_id`.
- `exp` is valid along with related time checks.
- `nonce` matches the value sent in the authorization request if `nonce` was used.
- `azp` is verified when applicable, especially when the ID token contains multiple audiences.
- Claims such as `auth_time` are checked if the client requested `max_age` or has corresponding policy.

An ID token validated at the client under OIDC never becomes an access token for APIs. The RS requires a separate access token validation pipeline.

### Validating Access Tokens at the Resource Server

The RS must validate tokens according to the profile issued by the AS and supported by the RS. For JWT access tokens under RFC 9068, the profile specifies how to identify and validate JWT access tokens, including issuer, audience, timestamps, signature, and relevant claims. Some systems use opaque access tokens; in that case, the RS can use token introspection per RFC 7662.

Never assume every access token is a JWT. Never infer token type merely from a string having three dot-separated parts.

## 6. Token Type and Cross-JWT Confusion

JWT is a container format for claims and signatures; it does not inherently specify all business semantics. If a single JWT validation library handles multiple token types without per-endpoint profiles, a token with a valid signature intended for another purpose can be accepted.

Examples of JWT types:

- OIDC ID token.
- OAuth JWT access token.
- OIDC Logout Token.
- DPoP proof.
- JWT client assertion.
- Exchanged tokens or internal tokens following dedicated profiles.

Mitigations to reduce confusion:

1. Use explicit `typ` headers per profile where standardized—for instance, RFC 9068 access tokens use a media type `typ` such as `at+jwt`.
2. Each endpoint accepts only the token type designed for that endpoint.
3. Enforce distinct validation rules for ID tokens, access tokens, logout tokens, and DPoP proofs.
4. Use distinct audiences across token types and recipients.
5. Where appropriate, separate issuers, signing keys, or key sets for token types with different trust levels.
6. Disallow signing algorithms or key types outside an allowlist.

RFC 8725 (JWT Best Current Practices) recommends explicit typing and sufficiently distinct validation rules to prevent a JWT from being accepted in another context. Generic signature checking across all JWT types is insufficient.

## 7. Issuer and Signing Keys: Verifying the Right Source

An RS must not trust an issuer simply because an `iss` claim appears inside a JWT. Before trusting any claim, the RS must verify the signature using keys obtained from trusted issuer configuration.

Safe procedure:

1. Pre-configure permitted issuers for the API.
2. Bind each issuer to trusted metadata/JWKS endpoints via configuration or secure discovery.
3. Upon receiving a JWT, use unverified data only to select from the configured set of issuers/keys; never call arbitrary URLs supplied inside the token.
4. Select the appropriate key using `kid` and key metadata; verify the signature using an allowlisted algorithm.
5. After the signature validates, compare `iss` exactly against the expected issuer.
6. Verify audience and token profile.

Never use arbitrary `jku` or `x5u` fields from a JWT header to fetch keys from the Internet. Never accept every issuer on a platform simply because they share key formatting. If an API serves multiple issuers, each issuer needs explicit policy, audience, and tenant mapping.

## 8. Enforcing Audience Checks at Every Resource Server

Every RS must know its own audience identifier. Having a gateway validate the token does not exempt downstream APIs from validation, unless the architecture employs an authenticated internal delegation mechanism with an explicit threat model.

Validation sequence:

1. Identify which credential types the endpoint accepts.
2. Verify the access token using trusted issuer and keys.
3. Check that `iss` matches the configured issuer.
4. Check that `aud` contains the RS identifier per policy.
5. Verify `exp`, `nbf`, and time constraints.
6. Check token type/profile.
7. Verify scopes or authorization claims for the endpoint.
8. Verify tenant, subject, actor, and permissions on the specific resource.
9. Verify sender constraints such as `cnf` if the token requires DPoP or mTLS.

If an API cannot confirm the token belongs to its audience, it must reject it. Never treat arrival over an internal network, a gateway IP, or a self-asserted `X-User` header as an adequate substitute.

## 9. Resource Indicators and Token Exchange Help Narrow Audience

OAuth 2.0 Resource Indicators (RFC 8707) allow clients to specify the exact protected resource they intend to access. The AS can use the `resource` URI to determine the token's audience or policy. Resource values must belong to a set trusted by the AS; never blindly echo client-supplied URIs into tokens.

Token Exchange (RFC 8693) lets a service exchange an existing token for a new token targeting a different resource/audience per AS policy. This is preferable to forwarding a broad gateway-audience token across every microservice.

Example:

~~~text
User token:
  aud = gateway-api
  scope = orders.read payments.read

Gateway needs to call Orders API:
  token exchange request:
    subject_token = user token
    audience = orders-api
    resource = https://api.example.net/orders
    scope = orders.read

New token:
  aud = orders-api
  scope = orders.read
~~~

The AS must verify the subject token, client/actor, requested resource, audience, and scopes before issuing the new token. Token exchange is not an operation where the client edits the `aud` claim itself.

## 10. Gateways and Microservices: Avoiding Confused Deputy

API Gateways typically hold permission to invoke many services. If a gateway receives a token intended for the gateway itself and forwards that same token unchanged to the Orders API, the Orders API must reject it if the audience is inappropriate. If the Orders API skips audience checks because the request came from an internal network, the gateway can become a confused deputy.

Principles:

- Tokens sent to each RS must carry an audience intended for that RS.
- Gateways must not fabricate or alter identity/scope claims on their own.
- When calling downstream services on a user's behalf, use policy-governed token exchange/delegation.
- Keep subject and actor distinct so downstream services know which user is represented and which service made the request.
- Strip identity headers supplied by external callers before the gateway sets authenticated internal headers.
- Secure service-to-service channels and authenticate workloads.
- Downstream services independently validate tokens, audiences, and resource permissions.

Never trust `X-User`, `X-Role`, `X-Tenant`, or `X-Client-ID` sent directly by callers. If a gateway propagates identity context via internal headers, accept those headers exclusively from an authenticated gateway across a protected trust boundary and prevent external callers from spoofing them.

## 11. Tenant Confusion and Audience in Multi-Tenant Systems

Audience identifies the target resource receiving a token, yet it is not always enough to isolate data per tenant. A multi-tenant API may share one audience across many tenants. The RS must verify tenant context separately and bind it to the subject, client, resource, and policy.

Example:

~~~text
Token:
  iss = https://identity.example.net
  aud = documents-api
  sub = user-42
  tenant_id = tenant-a
~~~

If a request asks for `tenant-b`'s data, the Documents API must deny it unless the token/authorization policy permits the subject to access that tenant. Never accept a tenant ID from a query parameter or header at face value; match it against verified claims and current membership.

With per-tenant issuers, enforce exact issuer matching. With shared issuers and tenant claims, validate the tenant claim against the system's schema and policy. Never automatically infer a tenant from an unverified email domain.

## 12. Commonly Misunderstood Claims

| Claim | Common Meaning | Should Not Be Used Instead Of |
|---|---|---|
| `iss` | Issuer that issued the token. | Audience or tenant authorization. |
| `aud` | Intended token recipient. | Client ID or scope. |
| `sub` | Subject represented by the token. | Client/actor making the request. |
| `client_id` | OAuth client associated with the token per profile. | RS audience. |
| `azp` | Authorized party in OIDC context, especially with multiple audiences. | Replacing `aud` checks. |
| `scope` | Permissions granted under the API's scope model. | Access to all objects or all tenants. |
| `nonce` | Binds an OIDC authentication request to an ID token. | DPoP nonce or token audience. |
| `jti` | Token/proof identifier per profile. | Proof the token remains active without state checks. |

Claims can vary across profiles and issuers. RSes must adhere to an agreed profile rather than guessing semantics purely from claim names.

## 13. Example of Separated Validation Policies

A system with an OIDC client and two APIs should enforce distinct policies:

| Component | Accepted Token Type | Issuer | Audience | Additional Checks |
|---|---|---|---|---|
| Customer Portal | ID token | Configured OP | `customer-portal` | `nonce`, `azp` where applicable, `exp`, `sub` |
| Orders API | Access token | Configured AS | `orders-api` | `orders.read`/update, tenant, order permissions |
| Billing API | Access token | Configured AS | `billing-api` | `billing.read`/pay, tenant, payment policy |

Never use a single generic "verify JWT" function with a few default parameters across every endpoint while ignoring token type. Cryptographic libraries can be shared, yet validation policies must be separated by token type and recipient.

## 14. Illustrative Attack Scenarios

### Scenario A: ID Token Sent to an API

1. Alice logs into the Customer Portal.
2. The Portal receives an ID token with `aud` set to `customer-portal`.
3. Alice or an attacker sends the ID token to the Orders API.
4. The Orders API checks only the signature and `exp`.
5. The API accepts the token as an access token.

**Root cause:** The API failed to check audience and token type.  
**Prevention:** The Orders API accepts only access tokens issued for `orders-api` and validates against the access-token profile.

### Scenario B: Access Token from Another API

1. A client holds an access token issued for `profile-api`.
2. The client sends that token to `billing-api`.
3. The Billing API trusts the shared issuer and signing key.
4. The Billing API does not validate `aud`.
5. The Profile API token is accepted at the Billing API.

**Root cause:** RSes share trust keys without audience isolation.  
**Prevention:** Each RS enforces its own audience; the AS issues resource-scoped, least-privilege tokens.

### Scenario C: Gateway Forwards Broadly Scoped Tokens

1. The gateway receives a token intended for `gateway-api`.
2. The gateway forwards the token unchanged to multiple microservices.
3. Microservices accept the token because it shares the same issuer.
4. A token leaked in one service can be abused at other services.

**Root cause:** The gateway and downstream services lack clear audience boundaries.  
**Prevention:** Use token exchange to mint targeted tokens per resource; downstream services verify independently.

### Scenario D: Tenant Confusion

1. A user of `tenant-a` receives a valid token.
2. A request swaps the tenant ID in the path or header to `tenant-b`.
3. The API verifies the signature but does not match tenant and membership.
4. The user reads `tenant-b`'s data.

**Root cause:** Audience matched, yet per-tenant authorization was missing.  
**Prevention:** Validate tenant, subject, membership, and object permissions after token verification.

## 15. Reference Access Token Validation Sequence

For JWT access tokens, an RS can apply this validation sequence:

1. The endpoint explicitly accepts only access tokens matching its configured profile.
2. Obtain the issuer from trusted configuration; never fetch JWKS from arbitrary URLs in the token.
3. Select the key by `kid` in trusted JWKS using an allowlisted algorithm.
4. Verify the signature before trusting any claims.
5. Compare `iss` exactly against the expected issuer.
6. Check `aud` against the resource server identifier; reject wrong or policy-disallowed audiences.
7. Check `typ`/token profile—such as `at+jwt` when implementing RFC 9068.
8. Verify `exp`, `nbf`, and time constraints with bounded clock skew.
9. Verify scopes/authorization claims required by the endpoint.
10. Verify subject, `client_id`, actor, and tenant per policy.
11. Verify `cnf` or sender constraints if the token is bound to DPoP/mTLS.
12. Check token status via introspection or other mechanisms if immediate revocation is required.
13. Enforce object-level authorization before returning data or mutating state.

Opaque tokens must be validated via introspection or an equivalent trusted mechanism. Never attempt to decode opaque tokens to extract claims. Whether JWT or opaque, final decisions must rest on issuer, resource, privileges, and policy.

## 16. What Never to Do

- Never accept an ID token as an access token.
- Never accept an access token solely because its signature is valid.
- Never skip audience checks or use broad audience wildcards.
- Never substitute `client_id` for `aud`.
- Never accept tokens from unconfigured issuers.
- Never fetch signing keys from arbitrary URLs in JWT headers.
- Never share one validation profile across ID tokens, access tokens, logout tokens, and DPoP proofs.
- Never treat a scope as blanket permission across all objects or tenants.
- Never forward a gateway-audience token to all downstream APIs.
- Never trust identity headers supplied by external callers.
- Never allow gateways to arbitrarily rewrite subject, actor, audience, or scopes.
- Never allow token exchange to resources/audiences outside an allowlist.

## 17. Negative Testing and Required Coverage

Testing must prove that in-context tokens are accepted while valid tokens used out of context are rejected.

| Case | Expected Result |
|---|---|
| Access token with matching issuer, audience, scope, and lifetime | Accepted if resource permissions also pass. |
| ID token sent to an API | Rejected. |
| Access token for API A sent to API B | Rejected due to audience mismatch. |
| Token from another issuer | Rejected. |
| Expired or not-yet-valid token | Rejected. |
| Token with invalid signature or disallowed algorithm | Rejected. |
| Token with matching audience but missing scope | Corresponding operation rejected. |
| Token with matching audience/scope but wrong tenant | Rejected. |
| Token with multiple audiences outside policy | Rejected or handled under explicit multi-audience policy; never accepted by default. |
| JWT with valid signature but wrong `typ`/profile | Rejected. |
| Opaque token inactive via introspection | Rejected. |
| DPoP-bound token missing proof or failing key binding | Rejected, with no Bearer fallback. |
| Gateway sends gateway-intended token to downstream API | Downstream rejects. |
| Token exchange requests an out-of-allowlist resource | AS rejects. |
| Caller sends spoofed `X-User`/`X-Tenant` headers | Gateway/RS ignores or strips untrusted headers. |

Beyond unit tests, perform integration testing across gateways and microservices to ensure no code path bypasses RS validation. Verify production settings—including issuer, audience, JWKS caches, and proxy headers—because configuration drift can leave policies passing in tests while failing in deployment.

## 18. Design and Operations Checklist

Before releasing an OAuth/OIDC integration, verify:

- Every token type has a distinct purpose and validation profile.
- OIDC clients use ID tokens solely to verify login.
- Every RS has an explicitly configured expected audience.
- The AS issues access tokens scoped to specific resources with minimal scopes.
- Issuers are allowlisted and matched exactly.
- JWKS are fetched exclusively from trusted sources bound to the issuer.
- Algorithms and key types are restricted by policy.
- Audiences are matched exactly; no wildcards or substring matching.
- `client_id`, `azp`, `sub`, `aud`, and tenant semantics are properly understood.
- Token type/profile is verified; cross-JWT confusion is prevented.
- Gateways do not forward wrong-audience tokens to downstream services.
- Token exchange enforces allowlists for resources, audiences, actors, and scopes.
- Every RS validates tokens and enforces its own authorization.
- Caller-supplied identity headers are stripped or overwritten at the trust boundary.
- Tenant and object-level authorization are enforced independently.
- Negative tests cover ID tokens, wrong audience, wrong issuer, wrong tenant, and wrong `typ`.
- Logs/audits never record full access tokens, refresh tokens, or ID tokens.

## 19. Key Principles to Remember

1. A valid signature proves signing source and integrity only; it does not prove a token was intended for the receiving API.
2. Audience identifies the recipient; `client_id` identifies the OAuth client. The two claims are not interchangeable.
3. ID tokens belong to the OIDC client; access tokens belong to the Resource Server.
4. Every RS must verify issuer, audience, token type/profile, timestamps, and permissions.
5. Never apply a single generic JWT ruleset to all token types; prevent cross-JWT confusion.
6. Resource Indicators and Token Exchange help issue tokens tailored to the right resource, audience, and scope.
7. Gateways must not become confused deputies by forwarding overly broad tokens or altering identity claims.
8. A matching audience alone is insufficient: APIs must also check tenant, subject, actor, and permissions on specific resources.
9. Opaque tokens require introspection or equivalent stateful verification; never assume all access tokens are JWTs.
10. Negative tests must prove that valid tokens submitted out of context are always rejected.

Audience confusion and token substitution happen when a component accepts a token outside the context for which the issuer minted it. The defense is explicitly establishing who issued the token, who it is intended for, what type of token it is, and what actions it permits—and then enforcing that same policy at every API boundary. No valid signature can ever substitute for verifying the right audience and intended use.
