# Token Exchange Between Services: Context-Preserving Authorization in Service-to-Service Calls

## 1. Background and Learning Objectives

In a microservices architecture, a single request often traverses multiple services. For example, a user calls **Orders Service** to view order details; Orders Service needs to call **Inventory Service** to retrieve stock status. The access token presented by the user to Orders Service may have been issued with `aud=orders-api`; that token **is not implicitly permitted** to be used at Inventory Service. The challenge is how Orders Service can make the downstream call while preserving identity, authorization context, and the principle of least privilege.

**OAuth 2.0 Token Exchange** (RFC 8693) is a mechanism that allows a trusted client to request an authorization server or security token service (STS) to exchange an existing token for another token suited to the target resource, access permissions, and delegation relationship. This mechanism is particularly useful for **service-to-service** calls crossing multiple trust boundaries.

This lesson belongs to the **Service to service** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module: understanding trust models and secure token lifecycles; distinguishing JWTs, opaque tokens, access tokens, and refresh tokens; understanding authentication, authorization, and OAuth 2.0/OIDC; validating claims, scopes, and audiences; storage, revocation, and preventing token theft or replay. The focus of this lesson is **token exchange between services**.

After completing this lesson, you will be able to:

1. Explain why **forwarding an access token verbatim** can violate audience boundaries or expand trust scope.
2. Distinguish **token relay**, **token exchange**, **client credentials**, **delegation**, and **impersonation**.
3. Read RFC 8693 requests/responses and identify the roles of `subject_token`, `actor_token`, `audience`, `resource`, and `scope`.
4. Design an A -> B -> C call chain so that the new access token is dedicated to C and permissions cannot be arbitrarily escalated.
5. Safely handle errors, caching, token lifecycles, revocation, DPoP/mTLS, logging, and integration testing.

## 2. The Problem: One Access Token Is Not an All-Access Pass Across Services

Suppose the system consists of the following components:

| Component | Role | Trust Boundary |
| --- | --- | --- |
| **Client** (web/mobile) | Obtains an access token and calls Orders Service | May only present the token to the resource for which it was issued. |
| **Authorization Server / STS** | Issues, evaluates policies, and exchanges tokens | Decides whether downstream delegation calls are authorized. |
| **Orders Service (B)** | Resource server receiving client calls, and also an OAuth client when calling downstream | Must validate inbound tokens and authenticate itself with the STS during exchange. |
| **Inventory Service (C)** | Resource server that Orders Service wants to call | Only accepts access tokens intended for Inventory and enforces its own authorization. |

The client sends an access token with the following illustrative claims:

```json
{
  "iss": "https://auth.example.com",
  "sub": "user-42",
  "aud": "orders-api",
  "client_id": "web-client",
  "scope": "orders:read",
  "exp": 1893456000
}
```

If Orders Service forwards this token directly to Inventory Service, a compliant Inventory Service will **reject** it because `aud=orders-api` whereas it requires `aud=inventory-api`. This is not a bug to fix by disabling `aud` validation in C. Audience defines which resource server a token was issued for; having a valid signature and the same issuer is **not enough**.

The right approach is: Orders Service validates the inbound access token, determines the downstream call needed, and then uses token exchange to request a **new token** for `inventory-api` with a constrained permission scope, if permitted by the STS.

## 3. Overview of the OAuth 2.0 Token Exchange Flow

```mermaid
sequenceDiagram
    autonumber
    participant U as Client
    participant B as Orders Service (B)
    participant AS as Authorization Server / STS
    participant C as Inventory Service (C)

    U->>B: GET /orders/123; Bearer token_B (aud=orders-api)
    B->>B: Verify token_B, audience, scope, and order permissions
    B->>AS: Token exchange: subject_token=token_B, audience=inventory-api
    Note over B,AS: B authenticates as OAuth client; requests scope=inventory:read
    AS->>AS: Validate token_B, B's identity, and authorization policy
    AS-->>B: token_C (aud=inventory-api; scope=inventory:read)
    B->>C: GET /inventory/items/sku-1; Bearer token_C
    C->>C: Verify issuer, signature/introspection, aud, scope, and policy
    C-->>B: Authorized inventory status
    B-->>U: Aggregated order result
```

**Reading the diagram across three boundaries:**

1. **Client -> Orders:** The inbound token is the credential for accessing Orders. Orders acts as a **resource server** on this leg.
2. **Orders -> STS:** Orders acts as an authenticated **OAuth client**, sending `subject_token` and requesting a token for Inventory. The STS must verify **both** the inbound token, the identity of the client calling exchange, and the policy.
3. **Orders -> Inventory:** Orders uses the **new token** issued for `inventory-api`. Inventory independently validates and authorizes the new token; it does not need to receive the client's `token_B`.

The names `token_B`/`token_C` are for clarity and are not protocol standard names. Exchanging a token **does not mean** `token_B` is automatically revoked, does not guarantee every STS supports RFC 8693, and does not implicitly preserve all claims from the old token.

## 4. Three Service-to-Service Strategies and How to Choose

| Strategy | Credential Sent to C | Suitable When | Key Limitation |
| --- | --- | --- | --- |
| **Token relay** | Forwards the client's/B's original access token | The initial token **already** has a valid audience for C, and permissions and trust design permit it | Risk of wrong audience or leaking tokens to out-of-scope services; claims cannot be altered by editing a JWT. |
| **Token exchange** | A **new** access token issued by the STS for C | B calls C on behalf of a user; needs a token with the right audience, scope, and actor identity | Requires STS support; client B and subject must be permitted by exchange policy. |
| **Client credentials** | A token representing **B itself** | B calls C to perform system work that does not require user permissions | Does not inherently represent an end user; must not be used in place of user authorization. |

For example, reading system health (`GET /internal/health`) may only require Orders' service token. Conversely, placing an order on behalf of `user-42` typically requires user authorization context and an explicit delegation mechanism; using client credentials and attaching `X-User-Id: user-42` to the request is insufficient for C to trust that the user authorized the action.

## 5. Token Exchange per RFC 8693: Parameters and Response

### 5.1. Request Parameters

Token exchange uses the authorization server's **token endpoint**, typically via HTTP `POST` with an `application/x-www-form-urlencoded` body. RFC 8693 defines the grant type:

`urn:ietf:params:oauth:grant-type:token-exchange`

| Parameter | Role | Notes |
| --- | --- | --- |
| `grant_type` | Identifies a token exchange request | Required; URI value as shown above. |
| `subject_token` | Token representing the subject being exchanged | Required; may be a JWT or opaque access token depending on the STS. |
| `subject_token_type` | Token type of `subject_token` | Required; commonly `urn:ietf:params:oauth:token-type:access_token`. |
| `actor_token` | Token representing the actor acting on behalf of the subject | Optional; used only when profile/policy supports it and explicit actor context is needed. |
| `actor_token_type` | Type of the actor token | Required **if** `actor_token` is sent. |
| `requested_token_type` | Desired output token type | Optional; commonly requests an OAuth access token. |
| `audience` | Logical identifier of the intended token recipient | E.g., `inventory-api`; STS decides whether to accept it. |
| `resource` | Target resource URI | E.g., `https://inventory.example.internal/`; may be used instead of or alongside `audience` per STS policy. |
| `scope` | Requested permissions for the new token | E.g., `inventory:read`; requested scopes are **not automatically** approved. |

OAuth client B must also **authenticate with the token endpoint** using a mechanism matching STS configuration—such as `private_key_jwt`, mTLS client authentication, or a securely managed client secret. `subject_token` alone **does not** prove B is authorized to perform the exchange. Never allow an arbitrary service to exchange any token it happens to possess.

### 5.2. Illustrative HTTP Request

The following request example omits provider-specific headers and authentication details. Placeholders contain no real tokens:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-authentication-placeholder>

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Atoken-exchange
&subject_token=<access-token-for-orders>
&subject_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token
&requested_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token
&audience=inventory-api
&scope=inventory%3Aread
```

In real HTTP, the body lines above must be joined into **one valid URL-encoded body**; line breaks here are for readability only. HTTP/OAuth libraries should perform proper URL encoding. The Basic header is only **one** illustrative client authentication option; never store `client_secret` in source code, shell history, public configs, or logs.

If the STS approves, a success response can look like this:

```json
{
  "access_token": "<new-access-token-for-inventory>",
  "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
  "token_type": "Bearer",
  "expires_in": 180,
  "scope": "inventory:read"
}
```

Per RFC 8693, `issued_token_type` indicates the **type of token issued**, while `token_type` describes how the client uses the token (e.g., Bearer). An `issued_token_type=access_token` does not mean the token must be a JWT: it can also be an opaque token. `expires_in` is the validity duration in seconds from the time of response; the token may contain specific claims per the authorization server's profile. **Do not** log `access_token` or `subject_token` from this request/response.

### 5.3. Distinguishing `subject_token`, `actor_token`, and Client Authentication

- `subject_token` specifies the subject/credential being submitted for exchange. When B is handling `user-42`'s request, this can be `token_B` issued for Orders Service.
- `actor_token` is an **optional** input for the STS to identify an actor in a delegation configuration; not every exchange flow uses this parameter.
- **Client authentication** verifies *which application* is calling the token endpoint. It is an independent check from the subject information in `subject_token` or the actor expressed via `actor_token`.
- The `act` claim in the new token (if issued by the STS per a supported profile) can represent the actor acting on behalf of the subject. **Never inject `act` yourself** into an STS-signed JWT, and do not assume every token exchange includes this claim.

The authorization server can use the authenticated client's identity as an input to the exchange policy even when the request **does not** carry an `actor_token`. Whether a separate actor token, `act` claim, delegation relationship, or impersonation is required is part of the STS and resource server security contract, and cannot be inferred from `grant_type` alone.

## 6. Delegation and Impersonation: Who Is Actually Acting?

### 6.1. Delegation (Acting on Behalf of a Subject)

In **delegation**, the new token can express both the original subject (`sub=user-42`) and the authorized actor (`orders-service`). For a JWT format token, the STS might issue an **illustrative** structure like:

```json
{
  "iss": "https://auth.example.com",
  "sub": "user-42",
  "aud": "inventory-api",
  "scope": "inventory:read",
  "act": {
    "sub": "orders-service"
  },
  "exp": 1893452700
}
```

`act` is meaningful when the ecosystem agrees on how to evaluate it and the STS has **signed or verified** it. Inventory Service can enforce a policy such as: `user-42` may read stock; `orders-service` is an authorized actor to call Inventory in the order flow. Never use `sub` or `act` extracted from unverified decoded JSON to make authorization decisions.

### 6.2. Impersonation (Acting As the Subject)

In **impersonation**, the new token may represent only the target subject, so the resource server does not directly observe the actor in claims per the defined profile. Because of the major audit implications, the STS must enforce strict policies on who is permitted to impersonate. **Token exchange is not synonymous with impersonation**; RFC 8693 supports multiple contexts, and semantics must be defined in actual configuration.

| Attribute | Delegation | Impersonation |
| --- | --- | --- |
| Action relationship | B acts *on behalf of* user A | B performs operations treated *as* A per policy. |
| Information for auditing | Can preserve both subject and actor per profile | Actor may not appear directly in the target token; requires thorough STS auditing. |
| Authorization decision | C can constrain both user and actor | C evaluates based on the identity/properties presented by the new token. |
| Typical risk | Uncontrolled or overly broad actor chains | Loss of visibility into who actually initiated the call. |

In a multi-service chain, an STS can issue actor chains according to its own conventions; nested `act` structures per RFC 8693 must be consumed according to the exact profile. Avoid manually copying/accumulating actor claims from old tokens into new tokens. Every hop must be validated by the STS or a trusted authorization mechanism.

## 7. Mandatory Checks at Each Step

### 7.1. At Orders Service: Validating the Inbound Token

Before exchanging, Orders Service acts as an **OAuth 2.0 resource server**. It must:

1. Extract the access token from the supported mechanism (typically `Authorization: Bearer ...`), rejecting malformed or ambiguous credentials.
2. If the token is a **JWT**, verify signature, algorithm, and key from a trusted issuer; check `iss`, `exp`, `nbf`, `aud=orders-api`, and token type/profile where applicable. If the token is **opaque**, use properly authenticated introspection and check `active` plus profile claims.
3. Verify scopes/permissions for the initial request (`orders:read`) and permissions on the actual order (tenant, ownership, business state).
4. Use only the **verified principal/claims** to build the exchange context; never accept `sub`, `tenant`, or `scope` self-supplied by the client via headers.
5. Determine whether C genuinely needs user context; if not, consider a service token via client credentials.

An access token meant for Orders Service does not become suitable for Inventory just because they share the same issuer or travel over an internal network. If `token_B` is invalid for B, **do not send it to the STS hoping the STS will legitimize an untrusted request**.

### 7.2. At the STS: Validating Exchange Authorization

The STS decides whether to issue `token_C` based on multiple conditions:

- The inbound token is still valid, issued by a trusted issuer, of the right type, and permitted for exchange under policy.
- The client calling exchange is the **authenticated Orders Service**, authorized to use the grant type and the requested target resource.
- The relationship among subject, client/actor, tenant, and `inventory-api` permits delegated access; if the STS supports `may_act` or actor policies, evaluate them properly.
- The requested `audience`/`resource` and `scope` fall within policy limits for the subject and actor. Requesting `scope=inventory:admin` does not grant elevated permissions simply because B authenticated with the STS.
- The new token has an appropriate lifetime, narrow audience, least-privilege permissions, and suitable binding if sender-constrained tokens are used.

The STS must not blindly copy every scope, audience, or role from the old token into the new token. Permissions in `token_C` can have **different names** from those in `token_B` because they apply to a different resource, but those permissions must be mapped/authorized per established policy; it must never serve as a privilege-escalation shortcut.

### 7.3. At Inventory Service: Verifying the New Token

Inventory must independently verify the JWT or introspect the opaque `token_C`, checking `iss`, `aud=inventory-api`, lifetime, token type, `inventory:read` scope, and permissions on the current data. If the system uses delegation/actor claims, C must enforce the corresponding policy. If Orders Service mistakenly sends `token_B`, Inventory **rejects it**.

Never let C trust a request solely because it arrives from an internal IP or passed through an API Gateway. mTLS between workloads authenticates connection endpoints, but does not automatically supply user context, scopes, or data permissions.

## 8. Designing Tokens Along Resource Boundaries

### 8.1. `audience` Bound to One Resource Server

Example expected configuration:

| Leg | Token | Audience Accepted by C/B | Typical Permission |
| --- | --- | --- | --- |
| Client -> Orders | `token_B` | `orders-api` | `orders:read` |
| Orders -> STS | `subject_token=token_B` + Orders' client auth | STS verifies B, `token_B`, and exchange request | Requests `inventory:read`; not approved until STS validates. |
| Orders -> Inventory | `token_C` | `inventory-api` | `inventory:read` |

A token with multiple audiences increases the number of resource servers that would accept it if leaked. Prefer a **dedicated audience per service or well-designed resource group**; do not create `aud=*` tokens or blanket `full_access` scopes just to avoid exchanging tokens.

### 8.2. `scope` and Permissions on Specific Resources

`inventory:read` may allow calling the read endpoint, but does not by itself define which tenant's stock the user may view. Inventory must check tenant, ownership, and data constraints from a trusted source. Effective access permission is the intersection of: **subject permissions**, **actor/service permissions**, **token scope**, and **resource server policy** per the designed model—not merely a single scope string.

### 8.3. Do Not Interchange `resource` and `audience` Arbitrarily

RFC 8693 permits both `audience` (logical name) and `resource` (target URI) parameters, yet an STS may require one of the two or apply its own policy when both are sent. OAuth 2.0 Resource Indicators (RFC 8707) also uses `resource` in token request contexts. Follow the issuer's exact convention and verify that `token_C` actually carries an audience C accepts, rather than assuming sending the parameter alone guarantees success.

## 9. Java/Spring Implementation Example

Suppose Orders Service uses Spring Security OAuth 2.0 Resource Server to validate inbound JWTs. In the application layer, the service invokes token exchange **only after** Spring has validated `JwtAuthenticationToken`. The code below illustrates a token-exchange client calling the STS via `WebClient`; imports, dependency configuration, and secret management are omitted to focus on the flow.

```java
public record ExchangeResponse(
    @JsonProperty("access_token") String accessToken,
    @JsonProperty("issued_token_type") String issuedTokenType,
    @JsonProperty("token_type") String tokenType,
    @JsonProperty("expires_in") Long expiresIn,
    @JsonProperty("scope") String scope
) {}

@Service
public class TokenExchangeClient {
    private static final String GRANT =
        "urn:ietf:params:oauth:grant-type:token-exchange";
    private static final String ACCESS_TOKEN_TYPE =
        "urn:ietf:params:oauth:token-type:access_token";

    private final WebClient webClient;

    public TokenExchangeClient(WebClient.Builder builder,
                               @Value("${security.sts.token-endpoint}") String tokenEndpoint,
                               @Value("${security.sts.client-id}") String clientId,
                               @Value("${security.sts.client-secret}") String clientSecret) {
        // Demo uses Basic client authentication. In production, use
        // mTLS/private_key_jwt and a secret manager as required by the STS.
        this.webClient = builder.baseUrl(tokenEndpoint)
            .defaultHeaders(h -> h.setBasicAuth(clientId, clientSecret))
            .build();
    }

    public Mono<String> forInventory(String validatedIncomingAccessToken) {
        MultiValueMap<String, String> data = new LinkedMultiValueMap<>();
        data.add("grant_type", GRANT);
        data.add("subject_token", validatedIncomingAccessToken);
        data.add("subject_token_type", ACCESS_TOKEN_TYPE);
        data.add("requested_token_type", ACCESS_TOKEN_TYPE);
        data.add("audience", "inventory-api");
        data.add("scope", "inventory:read");

        return webClient.post()
            .contentType(MediaType.APPLICATION_FORM_URLENCODED)
            .body(BodyInserters.fromFormData(data))
            .retrieve()
            .bodyToMono(ExchangeResponse.class)
            .map(response -> {
                if (response.accessToken() == null
                    || response.accessToken().isBlank()
                    || !ACCESS_TOKEN_TYPE.equals(response.issuedTokenType())
                    || !"Bearer".equalsIgnoreCase(response.tokenType())) {
                    throw new IllegalStateException("Invalid STS token response");
                }
                return response.accessToken();
            });
    }
}
```

When using the client:

```java
// In a controller/service after Spring Security Resource Server.
// jwt must be a Jwt whose issuer, signature, and expiry were verified by the decoder
// AND whose aud=orders-api, scope=orders:read were verified by validators/policies.
public Mono<InventoryDto> loadInventory(Jwt jwt, String sku) {
    return exchangeClient.forInventory(jwt.getTokenValue())
        .flatMap(inventoryToken -> inventoryWebClient.get()
            .uri("/items/{sku}", sku)
            .headers(h -> h.setBearerAuth(inventoryToken))
            .retrieve()
            .bodyToMono(InventoryDto.class));
}
```

**Intentional limitations of this example:** this is illustrative code, not a complete production configuration. The STS URL must be pre-configured HTTPS, secure connections must verify certificates, and Orders must validate audience/scope on inbound tokens because `issuer-uri` **does not automatically validate the right audience for every route**. Use a secret manager, timeouts, response-size limits, error mapping, safe retries, circuit breakers, and policy checks on `token_C` per the STS contract. `WebClient` loggers/filters, APM/tracing, reverse proxies, and debugging tools must **never log** the form body containing `subject_token`, the Basic header, or the returned access token.

To reduce coupling to a specific STS, wrap the logic behind a `TokenExchangeService` interface and configure the client according to the provider's actual profile; never assume every OAuth 2.0 server supports the `token-exchange` grant or returns identical claims.

## 10. Token Lifecycle and Caching When Exchanging

### 10.1. Lifetime of the New Token

The STS typically issues `token_C` with a short lifetime and narrow scope. You may adopt a policy where `token_C` is used for a single request or over a brief window sufficient for equivalent calls. **RFC 8693 does not guarantee** that `token_C` will expire at the same time as `token_B`; therefore, the system must explicitly design TTL, reuse rules, session bounds, and revocation policies based on security needs.

### 10.2. When Can You Cache?

Exchanging tokens on **every single call** can increase latency, load the STS, and create a bottleneck. Caching `token_C` can help, provided the cache key distinguishes at least the contexts that genuinely affect authorization:

```text
issuer + subject/subject-session + authenticated-actor/client
+ target audience/resource + granted scope + tenant/context
+ token binding / policy version (if impactful)
```

This is a **conceptual** list and does not mean putting raw `subject_token` into cache keys or logs. Cache keys must be designed to avoid leaking identities/credentials—for instance, using secure references and data partitioning. Never cache `token_C` solely by `sub=user-42`: the same user can have multiple sessions, clients, tenants, audiences, scopes, or differing permissions. Do not reuse `token_C` across two actors or two authorization contexts unless the STS confirms they are equivalent.

Cache TTL must be less than or equal to `token_C`'s remaining validity **minus a safety margin**, while accounting for revocation policies and permission changes. When `token_C` expires, re-exchange per policy; never send an expired token to C relying on C to handle it. Keep tokens only in protected memory/needed secret stores; never write tokens to a distributed cache lacking encryption and access controls.

### 10.3. Revocation and Permission Changes

Refreshing, revoking, or logging out `token_B` **does not automatically** invalidate already-issued `token_C` immediately across every STS. Self-verified JWTs may continue to be accepted until `exp` if C lacks a revocation-detection mechanism; opaque tokens using introspection can check `active`, yet introspection caching introduces delay. Define propagation/invalidation policies across the STS and resource servers, limit `token_C` TTLs, and consider revocation events/denylists for high-risk actions.

Do not pass the user's **refresh token** to Inventory Service to renew on its own. Refresh tokens belong solely to OAuth clients and flows authorized to store and redeem them; in service-to-service token exchange, a short-lived access token for C is normally all that is needed.

## 11. Security Risks and Mitigations

| Risk | Scenario | Mitigation |
| --- | --- | --- |
| **Confused deputy** | B receives a token meant for B and uses it to request high privileges at C | STS checks subject, client/actor, audience, and scope; prevents arbitrary privilege escalation. |
| **Exchange grant abuse** | Any client holding a leaked token requests a token for C | Authenticate client B and enforce an allowlist of specific exchange/target permissions. |
| **Wrong audience** | Relaying `token_B` (`aud=orders-api`) straight to `inventory-api` | Exchange to get `token_C` with the right audience; C always verifies audience. |
| **Scope escalation** | B requests `inventory:admin` from a token that only has read-order permissions | STS enforces policy mapping and least privilege, rejecting unauthorized permissions. |
| **Actor spoofing** | B self-populates `act`/`sub` or a fake `X-User-Id` header on the call | Trust only claims verified/signed by the STS and validated workload identities. |
| **Token theft** | Raw `subject_token`/`access_token` appears in STS request logs or APM | Never log token exchange bodies, Authorization headers, or token responses; protect TLS, tracing, storage. |
| **Token replay** | An attacker copies bearer `token_C` and calls Inventory | Short-lived tokens, narrow audience; consider sender-constrained tokens and replay controls. |
| **Cross-tenant leakage** | Caching `token_C` by user while omitting tenant or actor | Key caches/policies by full context and verify tenant in C. |
| **STS downtime** | B skips exchange and sends `token_B` to C as a “fallback” | Fail closed; timeouts/circuit breakers; never substitute credentials meant for another recipient. |
| **Uncontrolled multi-hop chains** | B exchanges for C, C exchanges for D with broader scopes | Every hop requires policies, specific audience/scope, delegation chain limits, and auditing. |
| **Wrong token type** | B submits an ID token or refresh token as an access token to call C | Verify token type/profile; accept only token types permitted by STS for exchange. |
| **Loss of user context** | Using B's client credentials for a request requiring user permissions | Design STS-backed delegation; separate service identity from end-user identity. |

### 11.1. DPoP and mTLS Sender-Constrained Tokens

With a **bearer access token**, anyone with a copy of the token can attempt to use it until expiration. **DPoP** (RFC 9449) and **mTLS-bound access tokens** (RFC 8705) can bind a token to the authorized user's key/certificate, reducing the risk of replay from a copied token string alone.

If `token_B` is bound to the client's key, Orders Service cannot simply copy `token_B` and the client's DPoP proof/certificate to call C. At the exchange step, the STS and Orders must design a valid mechanism for accepting a sender-constrained subject token and issuing `token_C` **bound to workload B** when needed. A DPoP proof is bound to the HTTP method and target URI; never reuse a proof from an earlier hop for a different endpoint. Never silently downgrade a sender-constrained token to a bearer token when crossing trust boundaries.

### 11.2. Private Networks and TLS Are Not Enough for Authorization

HTTPS/mTLS channels protect confidentiality and connection-endpoint authentication. They do not replace an access token with `aud=inventory-api`, `inventory:read` permission, an authorized subject, and business-data checks at C. Conversely, a validly signed JWT does not protect against tokens leaked over plaintext networks or logs. Secure service-to-service communication requires **both** workload/connection authentication **and** resource-level access control.

## 12. Error Handling, Retries, and Observability

| Typical Error / HTTP Status | Source | Safe Behavior |
| --- | --- | --- |
| `400 invalid_request` | Token endpoint received missing/invalid parameters | Fix request/config; do not retry indefinitely. |
| `400 invalid_grant` or provider token error | Subject token is invalid or cannot be exchanged | Do not allow proceeding with an unsuitable token. |
| `400 invalid_target` (RFC 8693) | Requested audience/resource is not permitted | Do not switch to an arbitrary audience or broaden permissions to retry. |
| `401 invalid_client` | OAuth client authentication of B failed | Check credentials/certificates/registration; never fall back to unauthenticated paths. |
| Timeout or `5xx` from STS | Token issuance infrastructure unavailable | Fail closed; bounded retry with backoff if safe; return appropriate service error. |
| `401` from Inventory | `token_C` expired, wrong issuer/audience, or invalid | Never send `token_B`; check STS/validator, optionally fetch a new `token_C` if reason permits. |
| `403` from Inventory | `token_C` is valid but lacks scope/business permissions | Do not automatically request higher scopes; inspect issuance policies. |

Exact error codes depend on the STS and framework. At the client-facing API, distinguish **client -> Orders** token errors (`401/403` per RFC 6750) from **Orders -> STS** infrastructure errors (which may be `502/503` or standardized infrastructure errors). Never expose raw STS details, token values, or credentials in error bodies.

For non-idempotent business calls, **do not automatically retry** after a timeout without verifying whether the operation was already processed. Token exchange at the STS can be retried per provider policy, whereas calls down to Inventory/Payments require a dedicated strategy, such as idempotency keys where appropriate.

Observability data should include `request_id`, trusted `trace_id`, source service, target service, exchange outcome category, processing latency, error group, and policy/decision code if provided. **Never log** `subject_token`, `actor_token`, `token_C`, client secrets, Authorization headers, refresh tokens, or full JWT claims. Audit actor/delegation relationships based on verified metadata and data-protection policies; never trust unverified decoded claims.

## 13. Essential Integration Tests

| Test Case | Input / Condition | Expected Result |
| --- | --- | --- |
| Valid exchange | Valid user `token_B`, B permitted by STS to exchange for `inventory-api` | STS issues `token_C` with `aud=inventory-api`, narrow scope; C receives and validates independently. |
| Wrong inbound audience | `token_B` intended for `payments-api`, calls Orders | Orders rejects before exchange, never calls C. |
| Expired `token_B` | `exp` elapsed or introspection inactive | Orders rejects; does not send token to STS for out-of-policy processing. |
| B unregistered | Client B not granted token exchange grant | STS rejects; Orders fails closed. |
| Client authentication fails | Wrong secret/cert/`private_key_jwt` | STS issues no token; no `token_C`. |
| Scope escalation | B requests `inventory:admin` beyond allowed permissions | STS rejects or narrows per policy; C rejects permissions exceeding token. |
| Unauthorized target | B requests `audience=payments-api` when only Inventory is allowed | STS rejects (`invalid_target` if applicable). |
| Wrong token type (ID token) | `subject_token_type` is access token but payload is an ID token | STS rejects per token type/profile rules. |
| C mistakenly receives `token_B` | Orders skips exchange and relays `token_B` | C rejects due to mismatched audience. |
| `token_C` lacks record permissions | Valid `inventory:read` but different tenant | C returns 403/hides data per policy; audited at C. |
| Exchange succeeds, C network error | STS issues `token_C` but C times out | Do not record as user authentication error; distinguish downstream error and bounded retry. |
| STS unavailable | Token endpoint timeout/5xx | Do not fall back to `token_B` or self-issue tokens. |
| Cross-tenant cache | Same user changes tenant/session | Never reuse `token_C` from previous tenant/session. |
| Expired `token_C` | Cached `token_C` exceeds TTL | Never send expired token; re-exchange or fail per policy. |
| Revocation | `token_B`/`token_C` revoked per STS mechanism | Validity/revocation latency policy respected; do not claim instant revocation unless designed. |
| DPoP/mTLS bound | Previous hop token bound to a different key/cert | Do not reuse proof; exchange/authorize per actual binding. |
| Log leakage | Trace exchange requests and STS errors | No raw credentials in access logs, APM, traces, or returned errors. |
| Chain B -> C -> D | C needs to call D with authorization context | Each hop has its own target token/policy; actor chain (if used) has a trusted origin. |

Tests should inspect the **actual outbound HTTP requests**: `token_B` goes only to the permitted STS endpoint; Inventory receives only `token_C`; target URLs are fixed in an allowlist; the Authorization header carries the right credential; no tokens leak into redirects or logs. Also verify that STS denials are never turned into `ALLOW` by the application.

## 14. Implementation Checklist

- [ ] Identify B as a resource server on the inbound leg and an OAuth client on the exchange leg.
- [ ] Validate `token_B` for issuer, signature/introspection, token type, `aud=orders-api`, expiration, scope, and business permissions before exchange.
- [ ] Authenticate B with the STS via an appropriate mechanism; grant, subject, and target fall within allowed policies.
- [ ] Use `subject_token_type`, `audience`/`resource`, `requested_token_type`, and `scope` per the actual STS profile.
- [ ] Distinguish delegation from impersonation; `actor_token`, `act`, and `sub` rules are clearly defined if used.
- [ ] Use only STS-issued `token_C` to call C; C independently verifies `iss`, `aud`, expiry, scope, binding, and data permissions.
- [ ] Maintain least privilege, narrow audiences, and reasonable TTLs; never arbitrarily escalate permissions across multiple hops.
- [ ] Protect `token_B`, `token_C`, secrets, and proofs from logs, URLs, traces, and uncontrolled caches.
- [ ] Define TTL/cache keys by actor, subject, tenant, audience, scope, session, and binding if required.
- [ ] Establish strategies for revocation/token renewal, STS timeouts, retries, circuit breakers, and failing closed.
- [ ] Test success, failure, audience/scope mismatches, cross-tenant access, replay, STS downtime, and credential leaks.

## 15. Summary and References

**Token exchange between services** solves the challenge of propagating authorization context across multiple resource servers without forcing every service to accept tokens intended for another service. `token_B` is issued for Orders Service; the STS, after authenticating Orders and evaluating subject/actor permissions, can issue `token_C` tailored for Inventory Service. This separation bounds audience, permissions, lifetime, and auditability at each boundary. Token exchange is only secure when every component **validates the right token and enforces the right policy**, even when the system runs entirely inside a private network.

Related standards:

- **RFC 8693 — OAuth 2.0 Token Exchange:** grant type, `subject_token`, `actor_token`, audience/resource, `act`, and token responses.
- **RFC 6749 — OAuth 2.0 Authorization Framework:** roles of client, authorization server, access tokens, and authorization grants.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** protecting bearer tokens over HTTP and resource error handling.
- **RFC 7662 — OAuth 2.0 Token Introspection:** validating opaque access tokens and `active` status.
- **RFC 7009 — OAuth 2.0 Token Revocation:** token revocation and component responsibilities.
- **RFC 7519 / RFC 9068:** JWT and JWT Profile for OAuth 2.0 Access Tokens; claims such as `iss`, `sub`, `aud`, `exp`.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** explicitly specifying target resources when requesting tokens.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** client authentication and certificate-bound tokens.
- **RFC 9449 — OAuth 2.0 DPoP:** sender-constrained access tokens via proof of key possession.
