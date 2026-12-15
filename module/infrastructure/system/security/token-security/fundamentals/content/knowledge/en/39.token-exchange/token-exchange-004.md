# Scope Downscoping During Token Exchange

## 1. Why downscope when exchanging tokens?

In a multi-service system, a service often receives an access token with one scope and then needs to call a downstream API with narrower permissions. For example, `order-api` receives an order creation request from a user and then calls `payment-api` to request payment. The input token may carry multiple permissions for `order-api`; if that token is forwarded unmodified to the Payment API, or exchanged while keeping all old permissions, a compromise at the intermediate service can expose broader privileges than necessary.

**Scope downscoping during exchange** is the process by which the Authorization Server (AS) issues a new token with a smaller set of permissions, tailored to the target action and resource. The new token typically has:

- **Audience/resource** targeting the exact downstream API.
- **Scope** containing only the operations required for that call.
- **Lifetime** appropriate to the sensitivity and task lifecycle.
- **Subject and actor** accurately representing the principal and the service performing the action, if the token model uses these attributes.

For instance, the input token permits reading orders, viewing profiles, and creating payments. When `order-api` only needs to authorize a payment, token exchange can produce a token carrying only `payments.authorize` for `payment-api`. If the new token leaks, the holder should not gain profile-reading or order-administration permissions.

Downscoping is part of the principle of **least privilege**: each component receives only the permissions needed for the current task and only for the required duration.

## 2. Distinguishing subject token, actor, and issued token

OAuth 2.0 Token Exchange is specified in RFC 8693. An exchange request can carry the following elements:

| Component | Meaning | Example in order flow |
|---|---|---|
| `subject_token` | Token representing the subject whose permissions are being used or transformed | Access token of the logged-in user |
| `subject_token_type` | Token type of `subject_token` | OAuth access token |
| `actor_token` (optional) | Token representing the actor performing the action on behalf of the subject | Workload identity of `order-api` |
| `actor_token_type` (when `actor_token` is present) | Type of the actor token | OAuth access token or AS-supported token type |
| `resource` / `audience` | Target resource or audience of the new token | `urn:service:payment-api` |
| `scope` | Permissions requested by the client in the new token | `payments.authorize` |
| Issued access token | New token per AS policy | Short-lived token intended for Payment API |

**Subject and actor are not always the same identity.** The subject may be an end user; the actor may be a service calling downstream on the user's behalf. For autonomous service actions, the subject may be the workload/service account itself. Representation depends on the grant and AS policy.

RFC 8693 describes the token conversion mechanism; it **does not automatically guarantee the new token is downscoped**. The AS must check the input token, the exchanging client, the actor (if present), the target resource, the requested scope, and the authorization policy before issuing a new token. Sending `scope=payments.authorize` only expresses a request; it does not compel the AS to grant that permission.

### Scope, audience, and identity answer different questions

| Attribute | Question |
|---|---|
| Subject | On whose behalf are the permissions being exercised? |
| Actor/client | Which component is performing or requesting the action? |
| Audience/resource | To which API is the new token allowed to be presented? |
| Scope | Which groups of operations does the new token allow at that API? |
| Lifetime | During what time window can the token be used? |

A token with a narrow scope but the wrong audience must still be rejected. A token with the right audience but an overly broad scope still increases impact if leaked. Both **where it can be used** and **what actions are allowed** must be constrained simultaneously.

## 3. Permission model: the new token must not exceed delegated authority

The permission set of the new token can be modeled as a subset of permissions the AS determines to be valid for the exchange transaction:

```text
S_issued ⊆ S_effective(subject, actor, client, resource, policy)
```

Where:

- `S_issued` are the actual scopes granted by the AS in the new token.
- `subject` is the represented principal.
- `actor/client` is the workload or client performing the exchange.
- `resource` is the target API.
- `policy` encompasses authorization policy, consent, tenant, account status, and relevant business conditions.

This expression is a **mental model**, not a mandatory standard formula from RFC 8693. Scopes across two different APIs may carry different meanings, so you cannot always take the string intersection of the old and new tokens' scopes. The AS must map permissions according to actual resources and policies.

For example, the input token contains:

```json
{
  "sub": "user-204",
  "aud": "urn:service:order-api",
  "scope": "orders.read orders.update payments.create profiles.read",
  "exp": 1795400300
}
```

`order-api` needs to ask the Payment API to execute the payment authorization step for an order. The AS may issue a new token:

```json
{
  "iss": "https://auth.example.internal",
  "sub": "user-204",
  "aud": "urn:service:payment-api",
  "scope": "payments.authorize",
  "iat": 1795400100,
  "exp": 1795400220,
  "jti": "exchanged-token-91"
}
```

These are illustrative claims, not a real token. The new token has the Payment API audience and a scope dedicated to the authorization operation. It does not carry `orders.update` or `profiles.read`.

The AS should issue the token above only if policy confirms the user has permission to perform the transaction, `order-api` is permitted to represent the user in that flow, and Payment API accepts this scope. Payment permission cannot be inferred solely from the subject holding a valid token at the Order API.

### Downscoping rules

1. **Do not expand permissions beyond grant/policy:** exchange is not a way to escalate privileges or bypass consent.
2. **Restrict by resource:** scope must be meaningful at the target API and the token must carry the corresponding audience.
3. **Restrict by actor:** a client/service may only exchange when authorized to act on behalf of the subject for that purpose.
4. **Grant only needed scopes:** do not copy all scopes from the input token.
5. **Restrict by context:** policy can bind tenant, transaction type, order state, limits, or other attributes.
6. **Restrict lifetime:** the new token generally has a TTL shorter than or equal to the duration the authority remains valid; do not let exchanged tokens live longer than policy allows.
7. **Do not trust caller-asserted scopes:** the AS must determine the granted scope and return the actual scope.

## 4. Scope-downscoping Token Exchange flow

Suppose user `user-204` calls the Order API. The Order API needs to call the Payment API to authorize payment for an order. The AS supports Token Exchange, and policy permits `order-api` to perform delegation in this context.

```mermaid
sequenceDiagram
    actor U as User
    participant O as order-api
    participant AS as Authorization Server
    participant P as payment-api

    U->>O: Send payment request + token for order-api
    O->>O: Validate token, check order
    O->>AS: Token Exchange: subject token + actor + resource + narrow scope
    AS->>AS: Verify subject, actor, client, and policy
    AS->>AS: Compute permitted permissions for payment-api
    AS-->>O: New token: aud=payment-api, scope=payments.authorize
    O->>P: Call API with new token
    P->>P: Check issuer, aud, exp, and scope
    P->>P: Check specific transaction authorization
    P-->>O: Authorization result
    O-->>U: Processing result
```

These steps must be kept clear:

- Order API validates the input token and decides whether calling Payment API is required.
- Order API authenticates itself with the AS using its configured client authentication method.
- Order API sends the subject token and actor token if the delegation model requires it.
- The AS checks the subject token, actor/client, target resource, and policy.
- The AS issues a new token with minimal scope and Payment API audience.
- Payment API independently validates the new token and enforces permissions at both the endpoint and specific data/transaction level.

**Do not forward the input token as a downstream token.** The original token is sent to the AS as an exchange input; the new token is sent to the Payment API. Payment API should not trust self-asserted headers about the user or permissions from Order API.

## 5. Request and response examples

An illustrative request per RFC 8693 may look like:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.internal
Authorization: Basic <client-credentials-redacted>
Content-Type: application/x-www-form-urlencoded

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Atoken-exchange&subject_token=%3Credacted-user-access-token%3E&subject_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token&actor_token=%3Credacted-order-api-token%3E&actor_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token&resource=urn%3Aservice%3Apayment-api&scope=payments.authorize
```

Token values are redacted. Actual requests must properly form-encode values and match the token types accepted by the AS. This example uses `resource` per Resource Indicators (RFC 8707); some AS implementations use `audience` or custom resource configuration. Use only parameters supported by the AS.

Illustrative response:

```json
{
  "access_token": "<redacted-exchanged-access-token>",
  "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
  "token_type": "Bearer",
  "expires_in": 120,
  "scope": "payments.authorize"
}
```

In a Token Exchange response, `issued_token_type` indicates the type of token issued. The `scope` field expresses the actual scope if returned. Per OAuth rules, when the granted scope differs from the requested scope, the response should inform the client of the granted scope. Clients must not assume the AS always grants all requested scopes.

If the AS rejects part or all of the request, the client must handle the actual response. Never inject scopes into a token, modify claims, or continue calling downstream with the old token as if the exchange succeeded.

### Checking actual scope after exchange

Suppose the client requests:

```text
scope=payments.authorize payments.refund
```

The AS grants only:

```text
scope=payments.authorize
```

Order API must treat the new token as having only `payments.authorize`. If the task requires a refund, it must halt or go through an appropriate authorization flow. Never assume `payments.refund` is present just because it appeared in the request.

## 6. Designing scopes around downstream actions

Scopes should reflect capabilities an API can enforce, at an appropriate granularity. Examples:

| Scope | Meaning at Payment API | Privilege level |
|---|---|---|
| `payments.read-status` | View payment status | Read |
| `payments.authorize` | Request payment authorization | Bounded write |
| `payments.capture` | Capture funds from an authorized payment | Write |
| `payments.refund` | Issue refund per policy | Sensitive |
| `payments.admin` | Payment administration operations | Very broad; requires strict restriction |

If a task only needs to check status, do not request `payments.admin` or `payments.refund`. If a task needs authorization, do not grant capture/refund unless the workflow truly requires it and policy permits.

### Scopes do not replace object-level permissions

Scopes generally describe API-level groups of operations. They do not necessarily capture full authorization for a specific record or transaction. Even when a token carries `payments.authorize`, the Payment API must still check:

- The order belongs to the appropriate tenant/user.
- Amount, currency, and order status are valid.
- The transaction has not already been processed (idempotency).
- The user/subject is authorized for that order.
- The actor/service is allowed to perform the action in the current context.
- Limits and anti-fraud rules are satisfied.

Do not stuff transaction IDs or all business conditions into scopes when they need to be evaluated dynamically at the API. Additional claims or authorization context can be used, but the Resource Server must still verify the source and apply policy.

### Avoiding overly broad or overly fragmented scopes

Scopes like `payments.full_access` undermine downscoping. Conversely, creating a separate scope per individual object complicates administration, caching, and operations. Choose boundaries around meaningful security actions such as read, authorize, capture, and refund; use policy/ABAC or object-level checks for fine-grained conditions.

## 7. Downscoping across multiple exchanges

In multi-hop systems, a token may be exchanged multiple times. For example:

1. Gateway receives a user token intended for the Order API.
2. Order API exchanges the token to call the Payment API with `payments.authorize`.
3. Payment API calls the Fraud API to evaluate risk, needing only `fraud.evaluate`.
4. Fraud API may call another data service with very narrow read permissions.

Each exchange must re-evaluate the subject, actor, target resource, and policy. Token permissions at a subsequent hop must be restricted to the next task. Do not pass Payment API scopes to the Fraud API if they do not share the same meaning.

A purpose-based downscoping chain can be illustrated as:

```text
User grant
  └─ Order API token: orders.read, orders.update
       └─ Payment API token: payments.authorize
            └─ Fraud API token: fraud.evaluate
                 └─ Risk data token: risk.read-summary
```

This diagram illustrates **per-hop permissions** only; it does not assert that scopes are subsets by name or string prefix. The AS must determine the authorization relationship between resources. Never automatically treat a scope on a prior API as equivalent to a similarly named scope on a subsequent API.

### Actor chain and delegation trail

RFC 8693 describes representing actors in tokens, commonly via the `act` claim and related mechanisms such as `may_act`. When a system uses an actor chain, Resource Servers and audit systems need to know:

- Who the subject is or on whose behalf permissions are represented.
- Which service is the current actor.
- Whether the actor is permitted to act on behalf of the subject.
- Which resource the token was issued for.
- What downstream scope was granted.

Never fabricate `act` or `may_act` claims on the client. Only an authoritative AS issues them per policy. Never use an unauthenticated `X-Actor` or `X-User` header as the basis for granting permissions.

## 8. Verifying the new token at the Resource Server

The Payment API must perform full access token validation:

1. Verify the trusted issuer and JWT signature using configured keys; or introspect an opaque token over an authenticated channel.
2. Check that the token has the right access token type per the accepted profile.
3. Check that the audience contains Payment API.
4. Check `exp`, `nbf`, and other time constraints.
5. Check the granted scope, e.g., `payments.authorize` for the authorize endpoint.
6. If required by policy, check subject, actor, client, tenant, and delegation relationship.
7. Check permissions on the specific object/transaction.
8. If the token is sender-constrained, verify the mTLS/DPoP proof matching the current request.

For a JWT access token, a valid signature does not itself prove the scope is right for the endpoint. For an opaque token, `active=true` is also insufficient if the audience or scope does not match. Each RS must verify its own resource constraints.

### Spring Security Resource Server example

A Payment API using Spring Security can protect endpoints by scope:

```java
@Configuration
@EnableMethodSecurity
class PaymentApiSecurity {

    @Bean
    SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth -> oauth.jwt(Customizer.withDefaults()))
            .build();
    }
}

@RestController
class PaymentController {

    @PreAuthorize("hasAuthority('SCOPE_payments.authorize')")
    @PostMapping("/payments/authorize")
    ResponseEntity<Void> authorize(@RequestBody PaymentRequest request) {
        // Continue checking subject, actor, order, limits,
        // and idempotency according to business policy.
        return ResponseEntity.accepted().build();
    }
}
```

This is an illustrative snippet omitting imports and issuer/JWKS configuration. In production, add an audience validator for Payment API, verify token type per profile, and check delegation claims if policy requires them. Spring Security typically maps the `scope` claim to authorities prefixed with `SCOPE_`; if the AS uses `scp` or a custom structure, configure the appropriate converter.

Resource Server configuration only verifies tokens received at the Payment API. **Downscoping during exchange** must be enforced at the AS or authoritative token-issuing service; `@PreAuthorize` annotations cannot narrow a token that was already issued too broadly.

## 9. Caching, TTL, and revoking exchanged tokens

Exchanged tokens should be cached by full context, not solely by subject:

```text
(issuer, subject, actor/client, target_resource, granted_scopes,
 tenant, delegation_context, sender_key)
```

If the same user has a different actor, resource, tenant, or scope, cache entries must not be arbitrarily shared. Never return a broad-scope token for a task that only requests a narrow scope. When reusing a token, the client must confirm the token still has enough remaining validity for the task and still complies with policy.

Key principles:

- The new token's TTL should be short for the task and must not exceed limits allowed by the AS/policy.
- Never extend `exp` or edit claims to prolong a token.
- Never store tokens in logs, URLs, exceptions, traces, or unprotected messages.
- Protect caches, restrict token read permissions, and evict entries when context/credentials become invalid.
- When a subject, actor, or permission is revoked, consider introspection, denylists, revocation, or TTL based on token type and AS/RS capabilities.
- Never assume revoking the input token automatically invalidates all exchanged tokens. Either state propagation or a sufficiently short lifetime is needed to bound the risk window.

If the new token is a JWT verified offline by the Resource Server, it may continue to be accepted until expiry unless a denylist or supplementary status check exists. With opaque tokens, introspection can provide fresher status, though introspection caching also introduces revocation lag.

## 10. Common mistakes when downscoping

| Mistake | Impact | Remediation |
| --- | --- | --- |
| Copying all input scopes to the new token | Downstream token retains unnecessary permissions | AS recomputes scope based on resource and task |
| Trusting client-requested scopes | Client can request permissions outside the grant | AS evaluates policy and returns only granted scope |
| Changing audience while leaving permissions too broad | Token targets the right API but still carries excess privilege | Downscope alongside resource restriction |
| Downscoping without changing audience | Token can be presented to the wrong API | Issue a dedicated audience for downstream |
| Treating same-named scopes across two APIs as identical permissions | Incorrect permission mapping across resources | AS defines per-resource mappings |
| Not checking actor | Intermediate service may represent the subject without authorization | Authenticate client/actor and enforce delegation policy |
| Trusting self-asserted user/role headers | Authorization context can be spoofed | Use tokens/assertions issued by a trusted issuer |
| Caching by user while ignoring resource/scope | Accidentally returns a broad token for a narrow task | Cache by full exchange context |
| Assuming rotating client secret revokes issued tokens | Old tokens may remain valid | Use revocation/introspection or short TTLs |
| Allowing repeated exchanges to escalate permissions | Privilege escalation through a service chain | AS checks permissions at every hop, preventing new permissions from exceeding policy |

## 11. Testing matrix

Suppose Order API is permitted to exchange a user's token for Payment API. Policy requires valid client `order-api`, subject authorized to pay, resource `urn:service:payment-api`, and maximum scope `payments.authorize`.

| Case | Expected result | Reason |
|---|---|---|
| Valid subject, valid actor, narrow scope request, and right resource | Issue token per policy | Exchange conditions satisfied |
| Client additionally requests `payments.refund` outside policy | Deny or grant only policy-permitted scope subset, per AS contract | No privilege expansion |
| Subject token expired or invalid signature | Reject exchange | No valid subject token |
| Actor/client not permitted to exchange | Reject exchange | No delegation authority |
| Resource not permitted | Reject exchange | Not allowed to issue tokens for that target |
| Subject lacks payment permission per policy | Reject or omit payment scope | Client cannot escalate subject permissions |
| AS grants only `payments.authorize` even though client asked for more | Client uses only the actually granted permissions | Do not assume all requested scopes are granted |
| New token has wrong audience | Payment API rejects | Token not intended for current resource |
| New token has right audience but lacks endpoint scope | Payment API returns 403 | Authenticated but insufficient permission |
| New token is revoked/expired | Payment API rejects per status-check mechanism | Stop using stale permissions |

Test both success and denial paths. Investigative logs should record client ID, normalized subject identifier, resource, granted scope, policy outcome, and correlation ID; **never record raw tokens**.

## 12. Design and operations checklist

- The AS authenticates the subject token and client/actor prior to exchange.
- Policy defines target resources and client delegation rights.
- Requested scope is validated; actually granted scope is made explicit to the client.
- The new token has the exact downstream audience/resource and only the scope needed for the task.
- Scopes are mapped by per-API semantics, not just string intersection of scope names.
- Exchanges must never elevate permissions beyond grant, consent, and policy.
- If an actor chain is used, actor claims are issued by the AS and correctly interpreted by the Resource Server.
- Downstream checks issuer, signature/introspection, audience, expiration, scope, and object-level permissions.
- Caches distinguish subject, actor, resource, scope, tenant, and sender constraints.
- Tokens have appropriate TTLs; there is a plan to handle revocation of exchanged tokens.
- Tokens never appear in logs, URLs, source code, or telemetry.
- Tests cover privilege escalation, invalid scopes, unauthorized actors, and wrong-audience tokens.

## Reference standards

- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): subject token, actor token, issued token, and exchange parameters.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): scopes, token endpoint, client authentication, and OAuth errors.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): specifying target resources when requesting tokens.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile and verification requirements.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): checking status and metadata of opaque tokens.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): secure JWT validation and preventing token misuse.
- [Spring Security — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): JWT verification and Resource Server configuration.

**Key takeaway:** Token Exchange is a mechanism for issuing a new token under a different context. To downscope securely, the AS must verify subject, actor/client, resource, and policy, and then grant only the permissions downstream needs. The Resource Server must still verify audience, scope, and business permissions on every request.
