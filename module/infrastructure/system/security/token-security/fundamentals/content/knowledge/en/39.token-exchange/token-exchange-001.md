# Exchanging Tokens for a Different Audience

In a multi-service architecture, a client may receive an access token to call `order-api` and later need to call `payments-api` or `inventory-api`. Forwarding the original token as-is to another API can violate audience restrictions: a token issued for one resource server is not automatically valid at another resource server. **Token exchange** solves this scenario by requesting that the Authorization Server (AS) verify the input token/context and issue a new token for the permitted target usage.

The lesson **Exchanging Tokens for a Different Audience** belongs to the **Token exchange** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. Its content connects to trust models and token lifecycles: distinguishing JWT, opaque token, access token, and refresh token; understanding claims, scope, and audience; and verification, storage, revocation, and preventing stolen or replayed tokens in OAuth 2.0/OIDC.

After this lesson, you can:

- Explain why a token intended for API A cannot automatically be used to call API B.
- Describe the Token Exchange grant in **RFC 8693**, including `subject_token`, `actor_token`, `audience`, `resource`, and `scope`.
- Distinguish **impersonation** and **delegation**, identifying the subject and actor across a service call chain.
- Design issuance policies for new tokens based on audience and least privilege.
- Verify target tokens, handle expired/revoked tokens, and control multi-hop exchange.
- Avoid mistakes such as trusting a client-chosen audience, modifying a JWT yourself, exchanging a token for broader permissions, or misusing ID/refresh tokens.

## 1. Why must tokens be exchanged when the audience differs?

Suppose a user logs in and receives access token `T1` to call `order-api`:

```json
{
  "iss": "https://id.example.com",
  "sub": "user-42",
  "aud": ["order-api"],
  "scope": "orders:read orders:create",
  "exp": 1795509000
}
```

After processing the order, `order-api` needs to ask `payments-api` to create a transaction. Even if the signature of `T1` is valid, `payments-api` must check its own audience. Because `aud` only contains `order-api`, the token is not accepted to call `payments-api`.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant O as order-api
    participant A as Authorization Server
    participant P as payments-api
    C->>O: Request + T1 (aud=order-api)
    Note over O: T1 is valid for order-api
    O->>P: Must not relay T1 as a token for payments-api
    P-->>O: Rejects if aud does not contain payments-api
    O->>A: Token Exchange: subject_token=T1, audience=payments-api
    Note over A: Verify T1, client/actor, and exchange policy
    A-->>O: T2 (aud=payments-api, scope=payments:charge)
    O->>P: POST /charges + Bearer T2
    Note over P: Verify T2 and authorization for the transaction
    P-->>O: Result or rejection
```

**Token exchange is not the operation of editing the `aud` claim inside a JWT.** The AS verifies the input token, checks whether the client is permitted to exchange the token for the target resource, and then issues a new token according to policy. The new token can have an audience, scope, lifetime, format, and actor/subject information appropriate for downstream.

If `order-api` decodes the JWT itself, changes `aud` from `order-api` to `payments-api`, and signs it with an arbitrary key, `payments-api` must reject it because the signature does not belong to a trusted issuer. Even if a service has its own signing key, self-issuing a token not authorized by the AS still does not constitute OAuth Token Exchange.

## 2. Audience, resource, and scope are three distinct factors

| Component | Meaning | Example |
|---|---|---|
| **Audience (`aud`)** | Resource server permitted to receive the token | `payments-api` |
| **Resource (`resource`)** | URI identifier of the target resource in the OAuth request | `https://api.example.com/payments` |
| **Scope (`scope`)** | Actions/permission boundaries granted to the new token | `payments:charge` |

Audience answers **who the token is intended for**; scope answers **what permissions the token is granted**. A token with `aud=payments-api` but only `payments:read` still cannot be used to create a charge. A token with `payments:charge` whose audience is only `order-api` is also not accepted by `payments-api`.

`aud` in an access token is a claim checked by the resource server. The `audience` parameter in Token Exchange is a request for the recipient of the new token; the AS must evaluate that request against policy. `resource` per RFC 8707 can identify the URI of the resource server. Not every AS supports the same set of parameters; you must follow the AS documentation and configuration.

Example permission matrix:

| Token | Audience | Scope | Accepted by API |
|---|---|---|---|
| `T1` | `order-api` | `orders:read` | `order-api` |
| `T2` | `payments-api` | `payments:charge` | `payments-api` |
| `T3` | `inventory-api` | `inventory:reserve` | `inventory-api` |

A token with multiple audiences can be issued if the AS allows it, but it widens the blast radius if the token is leaked. When APIs have different trust boundaries and permissions, separate per-audience tokens are usually easier to bound in risk.

## 3. OAuth 2.0 Token Exchange per RFC 8693

**OAuth 2.0 Token Exchange** is defined in RFC 8693. It allows a client to present an input token and ask the AS to issue a new token with a different usage context according to policy. The grant type value is:

```text
urn:ietf:params:oauth:grant-type:token-exchange
```

Key parameters:

| Parameter | Meaning |
|---|---|
| `grant_type` | Specifies the Token Exchange grant |
| `subject_token` | Token representing the subject to which access rights are attached |
| `subject_token_type` | Token type of `subject_token` |
| `actor_token` | Token representing the actor acting on behalf of the subject, if the flow uses an actor token |
| `actor_token_type` | Token type of `actor_token` |
| `requested_token_type` | Token type the client wants the AS to issue, e.g., access token |
| `audience` | One or more requested target audience identifiers |
| `resource` | Requested URI of the target resource |
| `scope` | Desired scope of the new token |

Common token types are identified by URNs, for example:

```text
urn:ietf:params:oauth:token-type:access_token
urn:ietf:params:oauth:token-type:refresh_token
urn:ietf:params:oauth:token-type:id_token
urn:ietf:params:oauth:token-type:jwt
```

Not every AS supports every token type or every kind of subject/actor token. In typical resource server APIs, clients usually request an **access token**; they do not request a refresh token or ID token by default.

### 3.1. Subject token and actor token

The two parameters play different roles:

- **Subject token** represents the subject to whom the access rights pertain, for example user `user-42`.
- **Actor token** represents the application/service performing the action on behalf of the subject, for example `order-api`.

For example, a user requests creating an order. `order-api` processes it and calls `payments-api` under delegated authority. The new token can carry a context where the subject is the user and the actor is the service, if the AS and token profile support that model:

```text
subject = user-42
actor   = order-api
target  = payments-api
action  = payments:charge
```

`actor_token` is an optional parameter in RFC 8693. Whether it needs to be sent depends on AS policy and the delegation model. The client calling the token endpoint must still **authenticate itself**; the AS needs to distinguish the client requesting the exchange from the subject and actor described in the request.

### 3.2. Impersonation and delegation

| Model | Acting principal | Meaning |
|---|---|---|
| **Impersonation** | Service is permitted to act as the subject | Downstream may see the subject without retaining full actor information, depending on the token profile |
| **Delegation** | Service acts on behalf of the subject, and the actor remains represented | Downstream can distinguish who the subject is and which service is performing the call |

In practice, the concrete representation depends on the AS and token profile. A JWT can use the `act` claim to represent the actor according to the corresponding profile; do not assume this claim is always present in every access token. If auditing is required, the policy should preserve the subject, actor, client, and verifiable authorization context.

**Do not manually add `sub=user-42` to a client credentials token** and treat that as delegation. Acting on behalf of a user must be approved by the AS from a valid subject token/authorization context and the corresponding policy.

## 4. Sending a Token Exchange request

Suppose `order-api` has authenticated with the AS and is permitted to exchange subject token `T1` into an access token for `payments-api`. Example form-encoded request:

```http
POST /oauth2/token HTTP/1.1
Host: id.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-authentication>

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Atoken-exchange&subject_token=<T1>&subject_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token&requested_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token&audience=payments-api&scope=payments%3Acharge
```

This is an illustrative example; client authentication can use `private_key_jwt`, mTLS, or another mechanism registered with the AS. Do not put real tokens into shell history, documentation, logs, or shared examples. Some AS implementations use a `resource` URI per RFC 8707 instead of or in addition to `audience`; only send parameters supported by the AS.

The AS needs to verify at least:

1. The client is authenticated and permitted to use the Token Exchange grant.
2. `subject_token` comes from a trusted source, has the right type, is still valid, and is allowed to be used in exchange.
3. If `actor_token` is present, the actor token is valid and the actor-subject relationship is accepted by policy.
4. Whether the client/actor has permission to request the target audience/resource.
5. Whether the requested scope falls within the set of permissions grantable to the subject/actor/client and target resource.
6. The new token has an appropriate lifetime, token type, and security bindings.

### 4.1. Response from the AS

Example successful response:

```json
{
  "access_token": "<T2>",
  "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "payments:charge"
}
```

The fields indicate that the AS issued a new token, the issued token type, the token type, and the remaining lifetime in seconds. Actual responses may include additional AS-specific fields; the client must read the result per the contract and must not assume the returned scope always matches the requested scope. If the actually granted scope is narrower, the client must use the granted scope accurately or reject the flow if the business operation requires broader permissions.

Example claims of `T2` if the AS issues a JWT:

```json
{
  "iss": "https://id.example.com",
  "sub": "user-42",
  "aud": ["payments-api"],
  "scope": "payments:charge",
  "act": {
    "sub": "order-api"
  },
  "iat": 1795507200,
  "exp": 1795507500,
  "jti": "exchanged-token-91"
}
```

This is an illustrative payload for a profile that represents the actor. The concrete actor claim structure must follow the AS/token profile; do not insert an `act` claim yourself or treat an unverified payload as truth. If the AS issues an opaque token, the resource server needs introspection or a verification mechanism supported by the AS instead of decoding it directly.

### 4.2. Using the new token to call the target API

After receiving `T2`, `order-api` calls:

```http
POST /charges HTTP/1.1
Host: payments.internal
Authorization: Bearer <T2>
Content-Type: application/json

{"orderId":"ord-123","amount":250000,"currency":"VND"}
```

`payments-api` must still verify the issuer, audience `payments-api`, expiration, access token type, scope `payments:charge`, and required actor/subject constraints. The backend then checks the order, merchant, tenant, amount, status, and idempotency. A successful AS exchange does not replace authorization at the resource server.

## 5. Scope and permissions in the new token

Token exchange is not a default privilege-escalation mechanism. The AS can issue a new token with a narrower or different scope per policy, but the client cannot arbitrarily request and receive any permission.

Examples:

| Subject token | Exchange request | Valid outcome per policy |
|---|---|---|
| `T1` has `orders:read`, `aud=order-api` | `aud=payments-api`, `scope=payments:charge` | May be rejected if the subject lacks payment permission |
| `T1` represents a user granted payment permission | `aud=payments-api`, `scope=payments:charge` | AS may grant the corresponding scope if the client/actor is permitted |
| `T1` only has profile read permission | `aud=payments-api`, `scope=payments:refund` | Rejected because there is no authorization basis for refund |
| `T1` is expired or revoked | Any audience/scope | Exchange rejected |

A conservative policy may require:

- The target token's scope lies within the **intersection of subject permissions, actor/client permissions, resource permissions, and AS policy**.
- Sensitive permissions such as `payments:refund` require separate approval or workflow and must not be inferred from `payments:charge`.
- The new token does not receive a broader scope merely because the client requested `scope=admin`.
- The audience may only be chosen from an allowlist or set of policy-permitted resources; arbitrary hosts/resources are not accepted.
- The new token's lifetime does not exceed limits on the subject/session/delegation and AS policy.

Not every system defines scopes as simple mathematical subsets; some permissions depend on role, tenant, amount, or resource. In those cases, the AS needs an appropriate policy engine, and the backend still checks specific business attributes.

## 6. Token exchange in a service-to-service chain

### 6.1. Exchanging tokens when one service calls another API

Basic flow:

```mermaid
sequenceDiagram
    autonumber
    participant G as api-gateway
    participant O as order-api
    participant A as Authorization Server
    participant I as inventory-api
    G->>O: T1 (aud=order-api)
    O->>A: Exchange T1 -> aud=inventory-api, scope=inventory:reserve
    A-->>O: T2 (aud=inventory-api)
    O->>I: POST /reservations + T2
    I-->>O: Reservation result
```

Here `order-api` may be acting on behalf of a user or under a service identity. The AS must know which model is being used:

- If it is **user delegation**, the subject token must represent the user and the actor/client is verified.
- If it is **machine-to-machine**, the client can exchange a service token according to granted permissions or obtain a token via Client Credentials for the target resource. There is no need to fabricate a user subject.
- If downstream only needs to authenticate `order-api` without needing the original token, a dedicated service credential or trusted identity context can be considered; exchanging on every hop is not mandatory.

### 6.2. Multi-hop exchange and actor chains

For example, `order-api` exchanges a token for `inventory-api`; then `inventory-api` needs to call `warehouse-api`. A chain may appear:

```text
user-42
  -> order-api
      -> inventory-api
          -> warehouse-api
```

Each exchange must identify the subject, current actor, target resource, scope, and permitting policy. Do not assume token `T2` can automatically be exchanged further into `T3` just because `T2` is valid. The AS needs to decide whether delegation can continue, which actor is added, how the actor chain is preserved, and limit the hop count if needed.

Preserving actor context helps audits show which service performed an action on behalf of the subject. If a token exchange drops the actor chain, downstream may only see the subject and struggle to trace accountability. Conversely, storing too much actor data or unnecessary claims bloats the token and increases privacy risk; retain only the context needed by policy.

### 6.3. Impersonation and delegation in practice

**Impersonation** often causes downstream to process the request as if the subject were calling directly. It fits certain architectures but reduces the ability to distinguish the actor without supplementary context.

**Delegation** preserves information about the service acting on behalf of the subject. Downstream can enforce policies such as "the user is allowed to pay, but only `order-api` is permitted to initiate the operation in this workflow." This is usually the clearer choice for auditing and multi-service control, if supported by the AS and resource servers.

Do not use delegation to bypass required user consent. The AS must determine whether the client/actor has permission to perform the action on behalf of the subject and which scopes are allowed.

## 7. JWT, opaque token, and token type during exchange

The input token and output token do not have to share the same format:

| Input | Output | Handling |
|---|---|---|
| JWT access token | JWT access token | AS verifies the input JWT and signs the target token; target resource server verifies the new JWT |
| JWT access token | Opaque access token | AS creates a reference token; resource server introspects it |
| Opaque access token | JWT access token | AS introspects/looks up the input state, then issues the target JWT |
| Opaque access token | Opaque access token | AS verifies the input token and issues a new reference token |

**JWT** generally allows resource servers to verify the signature and claims offline using JWKS; issuer, audience, expiry, algorithm, token type, and scope must be checked. **Opaque tokens** do not expose self-trusted claims via decoding; resource servers typically use introspection or a mechanism provided by the AS.

Token exchange must distinguish the input **token type** from the token's purpose:

- **Access token** is a credential for calling a resource server.
- **Refresh token** is used with the AS to obtain a new access token and must not be relayed to business APIs. If the AS allows a specific token type to be used as the subject token in exchange, policy and specification rules must be followed; never treat a refresh token as an access token.
- **ID token** confirms a login event for an OIDC client; do not use it in place of an access token to call APIs. The AS only accepts an ID token as input if the exchange profile/policy explicitly allows it.

Do not rely solely on JWT formatting to identify an access token: an ID token is also typically a JWT, but its audience and purpose differ. Verify the exact token profile and token type.

## 8. Lifetime, caching, and revocation of exchanged tokens

Target token `T2` has its own lifetime. Some AS implementations issue `T2` shorter-lived than the subject token; some enforce limits based on the source session/grant. The client must use `expires_in`/`exp` of the new token and AS policy rather than copying `exp` from `T1`.

Example:

| Token | Audience | Illustrative lifetime | Meaning |
|---|---|---:|---|
| `T1` | `order-api` | 15 minutes | Input token |
| `T2` | `payments-api` | 5 minutes | Downstream token |

Making `T2` shorter-lived than `T1` reduces the window of abuse if `T2` is leaked, but does not guarantee `T2` is immediately invalidated when `T1` is revoked. Revocation impact depends on the AS, token format, and the resource server's verification mechanism.

### Caching exchanged tokens

The new token can be cached to reduce load on the AS, but the cache key must be bound to the authorization context:

```text
exchange_cache_key =
    trusted_issuer
    + subject_token_fingerprint
    + actor/client_identity
    + audience_or_resource
    + requested_scope
    + requested_token_type
    + authorization_context_version
```

Cached tokens must not be shared across different users, actors, tenants, audiences, or scopes. TTL must end before `T2`'s `exp` and must not exceed cache/revocation policy. Do not extend sliding TTL solely on cache hits. For sender-constrained tokens, the cache must bind to the workload's exact key/certificate, and proofs must be generated/verified per request.

### Revocation and the source token

When `T1` is revoked after `T2` has been issued, do not assume `T2` is automatically revoked. You may need:

- Short-lived access token `T2`.
- The AS tracking source-token → exchanged-token relationships and revoking/marking related states.
- Introspection or a denylist/status check for sensitive APIs.
- Logout/user-disable/client-disable events propagated to session/token management systems.
- A rule disallowing further exchanges from expired or revoked subject/actor tokens.

A signed JWT verified offline may still be accepted until `exp` if the resource server does not check status. An opaque `T2` checked via introspection can reflect revocation sooner, though caching `active=true` also creates a stale window. Set a **revocation latency** target and measure it in practice.

## 9. Protecting the Token Exchange endpoint

The token endpoint is sensitive because it can mint new access credentials. Controls required:

1. **Client authentication:** only registered clients can call exchange; use strong methods and protect private keys/secrets.
2. **Subject token validation:** verify issuer, signature or introspection, expiry, token type, audience/authorization context, and revocation status.
3. **Actor validation:** if an actor token is present, verify the actor, client binding, and permitted relationship with the subject.
4. **Audience/resource allowlist:** only allow exchanges to policy-permitted resource servers; do not accept arbitrary target URLs that turn the AS into a token minting oracle.
5. **Scope restriction:** only issue scopes permitted by the AS based on subject, actor, client, and resource; never grant broader permissions simply because the client asked.
6. **Lifetime:** bound `exp`, session duration, and delegation duration; the new token must not outlive policy limits.
7. **Replay protection:** control assertions/actor tokens if they can be replayed; use nonce/`jti`/short lifetimes per profile when appropriate.
8. **Transport and storage:** HTTPS, do not write tokens to logs, and protect token caches and secret stores.
9. **Abuse controls:** rate limiting, anomalous exchange detection, delegation chain limits, and tracking token issuance volume.
10. **Audit:** record client/actor/subject (minimized), audience, granted scope, outcome, and correlation ID; never log raw tokens.

Do not allow every service to exchange every subject token. **Permission to call the token endpoint** and **permission to exchange a subject for a specific resource** are two separate conditions that must both be controlled.

## 10. Common mistakes and appropriate responses

| Scenario | Risk | Remediation |
|---|---|---|
| Relaying `T1` to an API with a different audience | Token used at the wrong resource server | Reject; exchange or obtain a token with the right audience |
| Client freely chooses an arbitrary audience | AS mints tokens like a token minting oracle | Allowlist/policy for audience/resource per client, subject, and actor |
| Requested scope broader than subject permissions | Privilege escalation during exchange | AS only grants policy-permitted permissions; return actually granted scope |
| Not authenticating the client calling the token endpoint | Any party can attempt token exchange | Enforce client authentication and authorization |
| Not checking subject token expiry/revocation | Old tokens exchanged into new tokens | AS verifies the source token before exchange |
| Trusting a caller-asserted actor token | Spoofing a service acting on behalf of a user | Verify the actor token and actor-subject relationship |
| Confusing impersonation with delegation | Loss of actor audit or misgranted permissions | Explicitly define semantics and claims |
| Using an ID token to call APIs | Wrong token purpose/audience | Use a targeted access token |
| Using a refresh token as a Bearer token | Exposure of refresh credential | Refresh tokens are only for the AS; follow exchange policy if used as input |
| Editing JWT `aud` and re-signing yourself | Token not issued by the AS | Use RFC 8693 or an AS-supported flow |
| Caching `T2` only by subject | Using a token with the wrong actor/scope/audience | Cache key includes subject fingerprint, actor, client, resource, and scope |
| `T2` stays alive after `T1` is revoked | Permissions persist after revocation | Short TTL, revocation propagation, or introspection |
| Unbounded multi-hop exchange | Sprawling delegation, hard to trace | Per-hop policy, limit actor chain and scope |
| Writing `T1`/`T2` into logs or traces | Token theft/replay | Redaction, safe fingerprints, and audit metadata |
| Relaying DPoP/mTLS tokens without proof | Loss of sender constraint | Verify proof per profile/hop or exchange for an appropriate token |

Invalid input token errors generally result in authentication rejection at the token endpoint; clients must not try to exchange tokens by bypassing validation. If a client is not permitted to exchange for a specific audience/scope, the AS must deny per policy without leaking overly sensitive details.

## 11. Illustrative policy example

An AS may apply a conceptual policy:

```yaml
tokenExchange:
  clients:
    order-api:
      allowedSubjectIssuers:
        - https://id.example.com
      allowedAudiences:
        - payments-api
        - inventory-api
      allowedScopes:
        payments-api: [payments:charge]
        inventory-api: [inventory:reserve, inventory:release]
      maxIssuedTokenLifetimeSeconds: 300
      allowActorToken: true

    reporting-worker:
      allowedSubjectIssuers:
        - https://id.example.com
      allowedAudiences:
        - reports-api
      allowedScopes:
        reports-api: [reports:read]
      maxIssuedTokenLifetimeSeconds: 180
      allowActorToken: false
```

This is a mock configuration, not an RFC 8693 standard schema. The AS must also check the subject token, actor, tenant, grant, and user permissions; the allowlist above does not by itself prove every user is authorized to pay. The target token is only issued when all relevant conditions hold simultaneously.

## 12. Test scenarios

| Test case | Input | Expected result |
|---|---|---|
| Valid exchange | Valid `T1`, permitted client, audience `payments-api`, scope `payments:charge` | AS issues `T2` with correct audience/scope |
| Expired subject token | `T1` past `exp` | AS rejects |
| Wrong subject token issuer | Token from an untrusted AS | AS rejects |
| Wrong subject token type | Sending an ID token when policy only accepts access tokens | AS rejects |
| Client not permitted to exchange | Client not granted the exchange grant | AS rejects |
| Audience outside allowlist | Requesting `admin-api` | AS rejects |
| Scope exceeds permissions | Subject only has read but requests refund | AS does not grant refund permission |
| Invalid actor token | Actor from wrong issuer/expired or unrelated to subject | AS rejects |
| Unauthorized actor | `order-api` attempts to use `refund-worker`'s actor identity | AS rejects |
| API receives `T1` with wrong audience | `payments-api` receives a token intended only for `order-api` | Resource server rejects |
| API receives valid `T2` | `T2` has valid audience, scope, expiry | Passes authentication; backend still checks resource permissions |
| `T1` revoked after exchange | `T2` still within expiry | Behavior follows revocation policy; do not assume `T2` automatically invalidates |
| Token cache with different scope | Charge `T2` cached, then refund requested | Wrong token is not returned; refund is rejected |
| Token exchange replay | Same assertion/actor token replayed against policy | Detected/rejected by protection mechanism |
| AS outage | Unable to verify `T1` or issue `T2` | Do not self-issue tokens; fail closed |
| Wrong DPoP/mTLS proof | Target token sent without proof or with a different key's proof | Resource server rejects |
| Multi-hop exchange | `T2` further exchanged for a third API | Succeeds only if AS policy permits the actor chain and scope |

### Reasoning exercise

`order-api` receives `T1` from a client:

```json
{
  "iss": "https://id.example.com",
  "sub": "user-42",
  "aud": ["order-api"],
  "scope": "orders:create",
  "exp": 1795509000
}
```

`order-api` needs to call `payments-api` to collect payment. The AS only allows `order-api` to exchange tokens when the subject is granted payment permissions and actor `order-api` is delegated. A new token is requested with `audience=payments-api` and `scope=payments:charge`.

**Question 1:** Can `T1` be relayed to `payments-api`?

**Answer:** No. `T1`'s `aud` only contains `order-api`; `payments-api` must reject it.

**Question 2:** Is simply adding `payments:charge` to the `scope` parameter enough to require the AS to issue `T2`?

**Answer:** No. The requested scope is only a request; the AS verifies the subject, actor, client, resource, and policy. If the user is not authorized to pay or the actor is not delegated, the AS must reject.

**Question 3:** Once `T2` is issued, if `T1` is revoked, does `T2` automatically become invalid?

**Answer:** You cannot assume so. The effect depends on whether the AS links source and exchanged tokens for revocation, whether `T2` is JWT or opaque, and whether the resource server checks revocation status. A defined lifetime/revocation strategy is required.

**Question 4:** Once `payments-api` receives `T2` with the right scope, can it charge any order?

**Answer:** No. The backend still checks tenant, order, merchant, amount, transaction state, and idempotency.

## 13. Design and operations checklist

- **Identify the reason for exchange:** the input token is not intended for downstream, needs a different audience, or needs downscoping for a hop.
- **Identify subject and actor:** who is the represented user/principal, which service performs the action; distinguish impersonation from delegation.
- **Authenticate the client:** only registered and authorized clients may call the Token Exchange grant.
- **Validate the source token:** issuer, token type, signature/introspection, current audience, expiry, and revocation status.
- **Restrict resource/audience:** only allow resource servers in policy; do not accept arbitrary URIs.
- **Downscope permissions:** the new token's scope is issued by the AS based on subject + actor + client + resource permissions, not a unilateral request.
- **Bound lifetime:** `T2` has a clear lifetime appropriate to the session/delegation and policy; do not blindly copy `T1`'s expiry.
- **Preserve actor context:** when needed for audit/delegation, downstream can identify which service acted on behalf of the subject.
- **Verify the target token:** the resource server checks issuer, audience, scope, expiry, type, sender constraint, and resource permissions.
- **Manage cache/revocation:** cache key separates subject/actor/audience/scope; TTL before expiry; have a plan when `T1` or the client is revoked.
- **Protect secrets:** HTTPS, secure client credentials, do not log tokens; rate limit the token endpoint and detect anomalous exchanges.
- **Test multi-hop chains:** wrong audience, over-privileged scope, spoofed actor, replay, expired token, AS outage, and revocation.

**Core principle:** *Token Exchange transforms a verified authorization context into a new token for a target resource according to AS policy.* It helps separate audiences and narrow permissions across services, but is only secure when subject, actor, client, audience, scope, lifetime, and resource-level permissions are all controlled.

### Reference standards

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
