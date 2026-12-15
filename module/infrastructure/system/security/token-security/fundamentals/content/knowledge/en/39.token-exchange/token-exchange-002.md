# Delegation Tokens: Authorizing a Service to Act on Behalf of a User

## 1. Context and objectives

In a multi-service system, a request often originates from a user and passes through one or more services to complete a business operation. For example, a user asks the Orders Service to read an order; the Orders Service needs to call the Inventory Service to retrieve stock levels. Inventory needs to know **which user is the subject of the access rights**, while also knowing **which service is making the call on that user's behalf**. If only a service token is used, Inventory may know Orders is calling but lose the user's authorization context. If the user access token is forwarded unmodified, the token may have the wrong audience or fail to represent the actor.

**Delegation token** is a common term for an access token expressing that an actor is permitted to act on behalf of a subject within a defined scope. In OAuth 2.0, a common implementation is **Token Exchange per RFC 8693**: the service authenticates with the authorization server/security token service (STS), submits the subject's token into the exchange, and receives a new token intended for the target resource server. The new token can represent both the subject and actor according to the profile agreed upon by the STS and resource server.

Note: "delegation token" is not a standalone mandatory token type with a universal format in OAuth. It is **authorization semantics**; the token can be a JWT or an opaque access token. RFC 8693 defines the token exchange mechanism and concepts such as `subject_token`, `actor_token`, `act`, and `may_act` claims, while exact grant and verification rules depend on the policy of the authorization server and resource server.

This lesson belongs to the **Token exchange** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, connecting to trust models and secure token lifecycles, distinguishing JWT/opaque tokens and access/refresh tokens, OAuth 2.0/OIDC authentication and authorization, claims, scope, audience, storage, revocation, and preventing stolen or replayed tokens.

After this lesson, learners can:

1. Distinguish **subject**, **actor**, OAuth client, and resource server in a delegation flow.
2. Explain the difference between **delegation** and **impersonation**.
3. Understand the roles of `subject_token`, `actor_token`, `act`, `may_act`, `audience`, `resource`, and `scope` in token exchange.
4. Design new tokens with a narrow audience, least privilege, and appropriate lifetime.
5. Verify delegation tokens downstream, and manage actor chains, caching, revocation, auditing, and security testing.

## 2. Subject and actor: two identities in one action

To understand delegation, separate two questions:

- **Subject — who is the principal whose permissions are being represented?** For example, user `user-42` has permission to view an order.
- **Actor — which component is performing the action?** For example, `orders-service` calls the Inventory API while processing `user-42`'s request.

A delegation token can express both identities. The subject retains the original authorization context; the actor indicates which service is acting on behalf of the subject. The resource server can use both to decide: whether the user has permission to view this data, and whether the service calling on the user's behalf is permitted to perform this type of action.

| Concept | Example | Role in authorization |
| --- | --- | --- |
| Subject | `user-42` | User/principal whose access rights are being represented. |
| Actor | `orders-service` | Workload permitted to execute the call on behalf of the subject. |
| OAuth client | `orders-service-client` | Client authenticated with the STS to request a token. |
| Resource server | `inventory-api` | API receiving the token and deciding whether to allow the operation. |
| Audience | `inventory-api` | Resource identifier for which the new token is issued. |
| Scope | `inventory:read` | API permission granted to the token. |

A single service can act simultaneously as a resource server in the previous hop and as an OAuth client in the next hop. For example, Orders receives a user token as a resource server, verifies permission to view the order, and then authenticates itself with the STS to request a delegation token for Inventory. Do not infer the actor solely from an IP address, a caller-supplied `X-Service-Name` header, or a pod name in an unauthenticated request.

### 2.1. Illustrative claims example

A JWT access token issued by the STS for Inventory may contain:

~~~json
{
  "iss": "https://auth.example.com",
  "sub": "user-42",
  "aud": ["inventory-api"],
  "scope": "inventory:read",
  "act": {
    "sub": "orders-service"
  },
  "iat": 1893452400,
  "exp": 1893452700
}
~~~

This is a hypothetical payload for illustration, not a usable token. Only after the signature and token conditions are verified can Inventory trust `iss`, `sub`, `aud`, `scope`, and `act`. The `act` claim per RFC 8693 represents the actor; in the example, `sub` remains the user while the actor is the Orders Service. The STS decides whether to issue this structure, and the resource server must be configured to interpret its meaning accurately.

`sub` is not necessarily always an end user: the subject can be a workload or another entity depending on the system. Rely on the token profile and contract between issuer and resource server rather than inferring from claim names alone.

## 3. How does delegation differ from impersonation?

Both models can produce a token that lets a service perform actions related to a user, but their audit and authorization semantics differ.

### 3.1. Delegation — the actor is permitted to act on behalf of the subject

In delegation, the system preserves the distinction between **the represented subject** and **the actor performing the action**. For example, `user-42` requests viewing an order; Orders Service calls Inventory on behalf of the user. Inventory can check:

- Whether subject `user-42` has permission to read inventory related to the order.
- Whether actor `orders-service` is permitted to call Inventory under a delegation relationship granted by the STS.
- Whether scope `inventory:read`, audience, and tenant match the request.

Delegation does not turn Orders into the user. It creates a bounded authorization context for Orders to act on behalf of the subject.

### 3.2. Impersonation — acting under the subject's identity

In impersonation, a service is permitted to act as if it were the target subject. The target token may only reflect the subject's identity, depending on the design; the actor may not be explicitly shown in the claims received downstream. Therefore, auditing at the STS and calling system becomes especially critical: you must know **which service requested impersonation, who approved it, and what scope was granted**.

Impersonation carries high risk because the resource server may see the user without distinguishing the real user from a service acting as them. Allow it only when clearly needed, with strict policy limits, issuance controls, comprehensive auditing, and short lifetimes.

| Criterion | Delegation | Impersonation |
| --- | --- | --- |
| Subject | Original subject is preserved in token context | May be the identity the actor is assuming per policy |
| Actor | Can be explicitly represented via `act` | May not be represented in the target token; requires out-of-token auditing |
| Meaning | "Actor A acts on behalf of subject S" | "Actor A is permitted to act as S" |
| Downstream checks | Can evaluate both subject and actor | Usually evaluates the effective identity; must have a way to trace the actor |
| Primary risk | Actor chain or scope expansion | Losing track of the real actor, making accountability difficult |

RFC 8693 supports describing actors in token exchange, but does not dictate whether your system must choose delegation or impersonation. Semantics must be agreed upon by the STS, client, and resource server.

## 4. OAuth 2.0 Token Exchange and related fields

RFC 8693 defines the token endpoint grant type:

`urn:ietf:params:oauth:grant-type:token-exchange`

Key parameters:

| Parameter | Meaning | Notes |
| --- | --- | --- |
| `grant_type` | Indicates the request uses token exchange | Required; uses the defined grant type URI. |
| `subject_token` | Token of the subject brought into the exchange | Required; token type must be described by `subject_token_type`. |
| `subject_token_type` | Type of the subject token | Required; e.g., access token. |
| `actor_token` | Token representing the actor, if the flow needs to supply a separate actor token | Optional; not every delegation flow requires this field. |
| `actor_token_type` | Type of the actor token | Required if `actor_token` is present. |
| `requested_token_type` | Type of token the client wishes to receive | Optional; typically requests an OAuth access token. |
| `audience` | Logical identifier of the target resource server | Can be `inventory-api`, per STS conventions. |
| `resource` | URI of the target resource | Per RFC 8693/RFC 8707; the STS decides support and combination rules. |
| `scope` | Permissions requested by the client for the new token | The STS only grants the portion permitted by policy. |

The OAuth client calling the token endpoint must also **authenticate itself**. Possessing `subject_token` does not itself prove which service is performing the exchange. The STS may use client authentication via mTLS, `private_key_jwt`, client secret, or another configured mechanism. The actor token (if present) and client authentication are two separate pieces of evidence.

### 4.1. `subject_token` and `actor_token`

- `subject_token` brings the subject's identity/authorization into the exchange process.
- `actor_token` (if used) provides a token representing the actor per the profile and policy supported by the STS.
- The authenticated client identity at the token endpoint indicates **which application is requesting the exchange**.

Not every implementation needs `actor_token`. The STS may determine the actor from client authentication or registration and issue the corresponding `act` claim per policy. Conversely, if an actor token is required, the STS must verify that token, its token type, issuer, and the relationship between actor and subject.

### 4.2. The `act` and `may_act` claims

RFC 8693 defines two important claims:

- **`act`**: claim in the issued token representing the actor. For example, `act.sub=orders-service` indicates that Orders Service is the actor in that token's context. Actor chains can be nested according to RFC rules.
- **`may_act`**: claim in the subject token that can indicate which actor is allowed to act on behalf of the subject. The STS may use this information as policy input; the presence of the claim does not force the STS to issue a token if other conditions are not met.

For example, a hypothetical subject token may have:

~~~json
{
  "iss": "https://auth.example.com",
  "sub": "user-42",
  "aud": "orders-api",
  "scope": "orders:read",
  "may_act": {
    "sub": "orders-service"
  },
  "exp": 1893456000
}
~~~

The `may_act` claim here is data placed into the token by a trusted issuer, not a header for Orders to insert itself. The STS needs to verify the signature/token, check the calling client, match the actor against `may_act`, and apply additional policy before issuing a delegation token. Do not interpret `may_act` as unlimited authority or bypass the target token's scope/audience.

## 5. End-to-end delegation flow

Suppose a user views inventory information related to an order:

~~~mermaid
sequenceDiagram
    autonumber
    participant U as User Client
    participant O as Orders API
    participant S as STS / Authorization Server
    participant I as Inventory API

    U->>O: GET /orders/123 + user access token
    O->>O: Verify token_B, aud=orders-api, orders:read
    O->>O: Check user permission on order 123
    O->>S: Token exchange + client authentication
    Note over O,S: subject_token=user token; audience=inventory-api; scope=inventory:read
    S->>S: Validate subject, client/actor, may_act, and policy
    S-->>O: Delegation access token_C
    O->>I: GET /items/sku-1 + token_C
    I->>I: Verify issuer, signature/introspection, aud, scope, act
    I->>I: Check tenant and permission on data
    I-->>O: Inventory result
    O-->>U: Response
~~~

### 5.1. User → Orders hop

Orders is a resource server. It verifies the incoming access token:

1. The token is of a type accepted by the API, usually an access token.
2. Issuer `iss` is in the trusted list; JWT signature is valid or opaque token introspection returns `active=true`.
3. `exp`, `nbf`, and time bounds are valid.
4. Audience contains the Orders API identifier.
5. Scope is sufficient for the action; access rights to the specific order and tenant are checked against business data.

Only after verification does Orders use the trusted context to decide whether to call Inventory on behalf of the user. Do not use `sub` from a JWT that was only decoded without signature verification.

### 5.2. Orders → STS hop

Orders acts as an OAuth client. It authenticates its workload, sends the subject token, and requests a new token for Inventory. The STS checks:

- The subject token is valid and allowed to be used for exchange.
- The client/actor is authenticated as Orders Service.
- Policy allows Orders to act on behalf of that subject.
- Target `audience`/`resource` is permitted.
- Requested scope does not exceed delegated permissions.
- If a sender constraint or actor token is present, the binding and actor context are valid.

The STS may deny even if the subject token is unexpired and has a valid signature. That is expected: **authenticating the subject does not mean the actor is permitted to act on behalf of the subject**.

### 5.3. Orders → Inventory hop

Inventory is a resource server. It verifies the new token as an access token intended for Inventory itself. If the token is a JWT, check signature, issuer, audience, expiration, and profile. If opaque, introspect it. Then check scope, actor/subject per policy, tenant, and permissions on the item. Do not accept a token merely because the request came from the internal network or carries a header claiming Orders already checked it.

## 6. Illustrative HTTP request/response

### 6.1. Token exchange request

The example below assumes the STS supports RFC 8693 and the actor is identified from the authenticated OAuth client. Client authentication is shown only with a placeholder:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <orders-client-authentication>

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Atoken-exchange
&subject_token=<user-access-token>
&subject_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token
&requested_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token
&audience=inventory-api
&scope=inventory%3Aread
~~~

This is a URL-encoded body wrapped across lines for readability; the HTTP client must encode it properly. If the STS requires `actor_token`, `actor_token_type`, `resource`, or a custom profile, adhere to the STS contract. Do not add actor parameters to impersonate another service.

### 6.2. Successful response

~~~json
{
  "access_token": "<new-delegation-access-token>",
  "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
  "token_type": "Bearer",
  "expires_in": 180,
  "scope": "inventory:read"
}
~~~

`issued_token_type` indicates the type of token issued; it does not mean the token is definitely a JWT. `token_type=Bearer` describes how the client uses the token in the example. The actual token may be opaque and require introspection. Never log the access token from the response into logs, traces, or error messages.

### 6.3. Error responses

| Error | Possible cause | Behavior |
| --- | --- | --- |
| `invalid_request` | Missing or malformed exchange parameter | Fix configuration/request; do not retry infinitely. |
| `invalid_client` | Orders failed authentication with the STS | Check client registration, secret/certificate/key; never bypass authentication. |
| `invalid_grant` | Subject token invalid or not accepted | Do not call Inventory with the old token. |
| `invalid_target` | Requested audience/resource is not permitted | Keep policy intact; do not automatically switch to another target resource to probe. |
| `unauthorized_client` | Client is not allowed to use the grant type or exchange policy | Grant formal client permissions if appropriate. |
| Timeout/5xx | STS unavailable | Fail closed; bounded retry per policy and return standardized infrastructure error. |

Specific error codes depend on the STS and profile. Never return internal details, raw tokens, or client credentials to external callers.

## 7. Least privilege and audience of a delegation token

A delegation token should be bounded along at least four dimensions:

1. **Subject:** user or principal being represented.
2. **Actor:** service permitted to perform the action.
3. **Audience/resource:** specific API receiving the token.
4. **Scope and context:** permitted actions, tenant, data, and lifetime.

Example:

| Hop | Token | Audience | Scope |
| --- | --- | --- | --- |
| Client → Orders | User access token | `orders-api` | `orders:read` |
| Orders → STS | Subject token + Orders client authentication | STS token endpoint | Request `inventory:read` for target Inventory |
| Orders → Inventory | New delegation access token | `inventory-api` | `inventory:read` |

Do not issue tokens with `aud=*`, `admin` scope, or long lifetimes just to avoid frequent exchanges. The STS must compute the new token's permissions from policy rather than simply copying all scopes from the subject token. Permission to read an order does not automatically map to permission to modify inventory.

Scopes are usually coarse-grained API permissions. Inventory must still check whether the user is allowed to view items in the current tenant. A valid delegation token does not mean the subject has permission on every record.

## 8. JWT and opaque delegation tokens

### 8.1. JWT

A JWT can contain subject, actor, audience, scope, timestamps, and related claims. The resource server verifies the signature using keys from a trusted issuer; checks `iss`, `aud`, `exp`, `nbf`, token type/profile, and required claims. JWKS keys can be cached, but rotation, missing key IDs, and issuer unavailability must be handled.

Do not accept a JWT merely because JSON parses or because of a self-declared algorithm in the header. Do not edit the payload to change `sub`, `act`, `aud`, or scope; modifying claims invalidates the signature.

### 8.2. Opaque token

An opaque token does not expose claims to the resource server. Inventory can use an introspection endpoint per RFC 7662, authenticate itself with the STS, and check `active`, audience, scope, and returned metadata. Introspection timeouts or errors must never be treated as `active=true`.

### 8.3. Choosing between them

| Criterion | JWT | Opaque |
| --- | --- | --- |
| Verification | Verify signature and claims at the resource server | Typically calls introspection |
| Revocation | Offline validation may continue accepting until `exp` without supplementary mechanisms | Can reflect active status via introspection; caching still introduces latency |
| Actor claims | Can be represented in JWT per profile | Resource server reads via introspection if STS returns appropriate metadata |
| Operations | Manage JWKS, key rotation, clock skew | Manage endpoint, client auth, timeouts, cache, and availability |

Token format does not determine whether a token is a delegation token; subject/actor semantics are agreed upon by the STS and resource server.

## 9. Multi-service delegation: actor chain

A flow can span more than two hops: User → API Gateway → Orders → Inventory → Warehouse. When each service calls another service, the system must decide how the current actor and delegation history are represented.

RFC 8693 allows the `act` claim to have a nested structure to represent an actor chain. Illustrative example:

~~~json
{
  "sub": "user-42",
  "aud": "warehouse-api",
  "scope": "warehouse:read",
  "act": {
    "sub": "inventory-service",
    "act": {
      "sub": "orders-service"
    }
  }
}
~~~

This is only a structural example; the STS must issue tokens according to RFC rules and the system profile. Do not append actor claims to a JWT yourself and sign it with an application key. Resource servers need to interpret the current actor and prior actors per policy. Long actor chains increase complexity, so limit hop count, allowed targets, and permitted actor types.

Each hop should have:

- A token with the exact audience of the next resource server.
- Minimum scope for the action at that hop.
- An actor authenticated and permitted by the STS.
- A lifetime appropriate for the processing chain.
- Audit events recording subject/actor references, target, policy, and correlation ID.

If service C receives A's token but the actual call is made by D, do not conceal the actor change. Re-exchange or use the delegation mechanism defined for the new hop.

## 10. Java/Spring: organizing the delegation flow

The example below is Spring WebFlux-style pseudocode. It focuses on trust order: verify the user token at the resource server, exchange with the STS using workload identity, then use the new token to call Inventory.

~~~java
public record ExchangeResponse(
    @JsonProperty("access_token") String accessToken,
    @JsonProperty("issued_token_type") String issuedTokenType,
    @JsonProperty("token_type") String tokenType,
    @JsonProperty("expires_in") Long expiresIn,
    @JsonProperty("scope") String scope
) {}

@Service
public class DelegationTokenClient {
    private static final String GRANT =
        "urn:ietf:params:oauth:grant-type:token-exchange";
    private static final String ACCESS_TOKEN =
        "urn:ietf:params:oauth:token-type:access_token";

    private final WebClient stsClient;

    public DelegationTokenClient(WebClient.Builder builder,
                                 String configuredTokenUri,
                                 OAuthClientAuthentication clientAuthentication) {
        // clientAuthentication uses mTLS/private_key_jwt or whatever mechanism the STS requires.
        this.stsClient = clientAuthentication.configure(builder)
            .baseUrl(configuredTokenUri)
            .build();
    }

    public Mono<String> exchangeForInventory(String verifiedUserToken) {
        MultiValueMap<String, String> form = new LinkedMultiValueMap<>();
        form.add("grant_type", GRANT);
        form.add("subject_token", verifiedUserToken);
        form.add("subject_token_type", ACCESS_TOKEN);
        form.add("requested_token_type", ACCESS_TOKEN);
        form.add("audience", "inventory-api");
        form.add("scope", "inventory:read");

        return stsClient.post()
            .contentType(MediaType.APPLICATION_FORM_URLENCODED)
            .body(BodyInserters.fromFormData(form))
            .retrieve()
            .bodyToMono(ExchangeResponse.class)
            .map(response -> {
                if (response.accessToken() == null
                    || response.accessToken().isBlank()
                    || !ACCESS_TOKEN.equals(response.issuedTokenType())
                    || !"Bearer".equalsIgnoreCase(response.tokenType())) {
                    throw new IllegalStateException("Invalid STS response");
                }
                return response.accessToken();
            });
    }
}
~~~

In a controller/service behind Spring Security Resource Server:

~~~java
public Mono<InventoryDto> getInventory(JwtAuthenticationToken authentication,
                                       String sku) {
    Jwt jwt = authentication.getToken(); // already verified by decoder/validator

    // Validator must check aud=orders-api and scope orders:read per policy.
    return delegationTokenClient.exchangeForInventory(jwt.getTokenValue())
        .flatMap(delegatedToken -> inventoryWebClient.get()
            .uri("/items/{sku}", sku)
            .headers(h -> h.setBearerAuth(delegatedToken))
            .retrieve()
            .bodyToMono(InventoryDto.class));
}
~~~

This is a **skeleton example**, not a complete production configuration. You must add an audience/scope validator, order-level authorization checks, timeouts, TLS and client authentication per STS, response size limits, error handling, secret-scrubbed observability, and in-memory token management. Configuring the issuer in Spring Resource Server does not by default guarantee every audience is checked per route. If using opaque tokens, configure introspection instead of a JWT decoder.

Do not log `verifiedUserToken`, `delegatedToken`, the form body, the Authorization header, or client credentials. Do not store the new token in a shared singleton field across all users. If caching, keys must separate subject, actor, tenant, audience, scope, and relevant policy/binding factors.

## 11. Lifecycle, storage, caching, and revocation

### 11.1. Token lifetime

Delegation tokens should generally have a short TTL, sufficient for the request or a group of tasks sharing the same context. Tokens should not live longer than the authorization need. The STS can issue a token with a lifetime independent of the subject token; therefore, expiration or revocation of the user token does not automatically prove the delegation token is immediately invalidated.

For sensitive operations, consider short lifetimes, introspection, revocation events, or a `jti` denylist if the profile/infrastructure supports them. Clearly define the acceptable latency between revocation and when the resource server stops accepting the token.

### 11.2. Secure caching

Caching token exchanges can reduce latency and STS load, but easily leaks permissions if cache keys are too simple. Cache context should include:

~~~text
issuer + subject/session + actor/client
+ audience/resource + granted scope + tenant
+ token binding + policy version (if applicable)
~~~

Do not use raw tokens as cache keys; do not cache delegation tokens solely by `sub`. Cache TTL must be shorter than the remaining token validity, include a buffer for clock skew, and enforce invalidation rules when permissions/tenant/session change. Never share tokens between two actors unless the STS confirms both contexts are equivalent.

### 11.3. Storage

Prefer holding tokens in short-lived memory scoped to the request. If stored for jobs or caches, use a controlled secret store with encryption, per-workload access control, and explicit expiration. Avoid storing raw tokens in business databases, queues, dead-letter queues, config files, crash dumps, logs, or traces.

Refresh tokens should not be used to make delegation tokens "live forever." Only authorized OAuth clients should hold and use refresh tokens per policy; downstream resource servers should not receive a user's refresh token.

## 12. Sender-constrained tokens and replay prevention

Bearer tokens can be replayed if an attacker obtains the token string. **DPoP** (RFC 9449) and **mTLS-bound access tokens** (RFC 8705) can bind a token to the holder's key/certificate.

If a user token is bound to the client's key, a service cannot simply copy the client's token and proof to call Inventory. The STS must support appropriate exchange, verify the subject token's binding, and issue a new token bound to the target workload/actor when needed. A DPoP proof is bound to HTTP method and URI; do not reuse a client request's proof for a downstream URL.

Service-to-service mTLS authenticates workloads and protects the channel, but does not itself grant user permissions. The token still needs a valid audience/scope, and Inventory still checks data permissions. Do not downgrade a sender-constrained token to a bearer token merely because relaying is easier to implement.

## 13. Common mistakes and fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Sharing an admin token across multiple services | Broad permissions, hard to revoke, wrong actor auditing | Issue distinct workload identities with least-privilege scopes. |
| Not verifying the subject token before exchange | STS receives untrusted credentials or wrong audience | Resource server verifies token and permissions first; STS also verifies the subject token. |
| Only authenticating Orders with the STS, not checking subject | Orders could request permissions for any user | STS checks subject, actor/client, and policy. |
| Trusting `act` added by a service itself | Fake actor, spoofed delegation | Trust only claims issued and signed by a trusted issuer. |
| Treating `may_act` as a wildcard | Any service can act on behalf of the subject | Restrict actors by specific identity and policy. |
| Relaying a wrong-audience token | Downstream accepts a credential not meant for it if validation is flawed | Check `aud` at each resource server; exchange when needed. |
| New token scope broader than delegated permissions | Privilege escalation | STS downscopes per policy; do not copy all roles. |
| Treating delegation as impersonation | Loss of actor attribution | Distinguish `sub` and `act`; audit both. |
| Caching tokens solely by user ID | Mixes actors, tenants, sessions, and permissions | Key caches on full context or disable caching. |
| Logging token exchange bodies | Exposes subject/actor/access tokens | Scrub bodies/headers in apps, proxies, APM, and traces. |
| Skipping exchange when STS fails | Uses an inappropriate token, bypasses policy | Fail closed, bounded retries, and report infrastructure errors. |
| Using delegation tokens for indefinite background jobs | Token expires or user permissions change | Design dedicated job authorization/workload identity. |

## 14. Integration testing

| Test case | Input | Expected result |
| --- | --- | --- |
| Valid delegation | User token with valid issuer/audience/scope; permitted actor | STS issues new token with right audience/scope and actor context per profile. |
| User token wrong audience | Token intended for Payments sent to Orders | Orders rejects before exchange. |
| Expired user token | `exp` in the past | No exchange; return appropriate auth error. |
| Invalid JWT signature | Modified `sub`/`scope` without re-signing | Token rejected; never use unverified claims. |
| Inactive opaque token | Introspection `active=false` | Do not exchange and do not forward. |
| Introspection timeout | STS does not respond | Fail closed; log infrastructure error, never default to valid. |
| Unauthorized actor | `orders-service` not in policy/`may_act` | STS denies exchange. |
| Invalid actor token | `actor_token` wrong type, issuer, or subject | STS rejects. |
| Invalid client authentication | Orders uses wrong credentials | STS rejects with `invalid_client`; no new token. |
| Disallowed target | Requesting `audience=payments-api` outside allowlist | STS rejects with `invalid_target` or corresponding policy error. |
| Over-privileged scope | Requesting `inventory:admin` when policy only allows read | STS rejects or grants only policy-permitted scope. |
| New token wrong audience | STS returns token without `aud=inventory-api` | Orders does not send token to Inventory; detect misconfiguration/issuer error. |
| Independent downstream check | Sending validly signed token with wrong `aud` to Inventory | Inventory rejects. |
| Tenant mismatch | Subject has access in tenant A, request accesses tenant B | Inventory denies per data policy. |
| Forged actor chain | Service C self-declares actor D unconfirmed by STS | Resource server does not trust fake actor chain. |
| Replayed token | Using copied bearer token or stale DPoP proof | Apply TTL/binding/replay controls; invalid requests rejected. |
| Different cache context | Same subject but different actor/tenant/scope | Do not reuse token from prior context. |
| Revocation | Token revoked | Behavior matches designed revocation/introspection mechanism and latency. |
| STS downtime | Token endpoint timeout/5xx | Do not fall back to wrong-audience user token. |
| Token leak | Inspect logs, traces, exceptions, proxies | No raw `subject_token`, `actor_token`, access token, or client secret. |
| Redirect/SSRF | Upstream redirects to external host | Do not forward credentials to untrusted hosts. |

Testing must verify more than HTTP status codes. Verify that the token is sent **to the exact hostname**, check the new token's audience and scope, verify actor context, confirm no tokens appear in logs, and confirm no fallback occurs when the STS denies. Downstream, also verify per-record/tenant authorization.

## 15. Delegation token design checklist

- [ ] Clearly identify subject, actor, OAuth client, and resource server at each hop.
- [ ] Distinguish delegation from impersonation; define how actors are audited.
- [ ] Verify the subject token before exchange and authenticate the workload with the STS.
- [ ] Allow only policy-permitted actors; evaluate `may_act` if used by the profile.
- [ ] Let the STS issue `act` and new tokens; never modify or re-sign claims yourself.
- [ ] Restrict audience/resource, scope, tenant, and lifetime per least privilege.
- [ ] Downstream verifies issuer, signature/introspection, token type, audience, expiry, scope, and actor.
- [ ] Define clear policies for JWT/opaque tokens, JWKS rotation, introspection, revocation, and caching.
- [ ] Never log or store tokens, refresh tokens, actor tokens, or client secrets unnecessarily.
- [ ] Handle DPoP/mTLS binding per hop; never reuse proofs across wrong URIs.
- [ ] Limit hop count and permitted actor types in delegation chains.
- [ ] Fail closed when the STS or policy service is unavailable; never downgrade to wrong-audience tokens.
- [ ] Test cross-tenant access, privilege escalation, actor spoofing, replay, caching, and token leakage.

## 16. Conclusion and references

Delegation tokens allow a service to act on behalf of a subject within a controlled boundary. The core rule is **do not conflate subject and actor**: the user is the represented subject; the service is the actor making the call; the STS verifies the delegation relationship and issues a new token for the target resource server. Delegation differs from impersonation, and holding a valid token does not by itself prove an actor is allowed to act on behalf of a subject. Every resource server must check audience, scope, actor context, and permissions on its own data.

Standards and documents for reference:

- **RFC 8693 — OAuth 2.0 Token Exchange:** subject/actor tokens, `act`, `may_act`, audience, and the token exchange grant.
- **RFC 6749 — OAuth 2.0 Authorization Framework:** client, authorization server, resource owner, and client credentials.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** sending bearer tokens and error handling.
- **RFC 7662 — OAuth 2.0 Token Introspection:** checking opaque token status.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revoking access tokens/refresh tokens.
- **RFC 7519 — JSON Web Token:** JWT structure and claims.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** JWT profile for access tokens.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** specifying target resources when requesting tokens.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** mTLS and certificate-bound tokens.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** binding tokens to proof of key possession.
