# Cross-audience token exchange

A user signs in to an e-commerce app and receives an **access token intended for `orders-api`**. While processing an order, `orders-api` must call `inventory-api` to reserve stock. Both APIs trust the same authorization server (AS), yet that **does not mean** the token `orders-api` just received can be forwarded directly to `inventory-api`.

Suppose the incoming token contains:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": "orders-api",
  "client_id": "shop-web",
  "scope": "orders:create",
  "exp": 1893456900
}
```

If `inventory-api` accepts this token merely because its signature and issuer are valid, it violates a trust boundary: the token **was not issued for inventory**. To make a valid call, `orders-api` may need a **new token** with `aud=inventory-api`, an appropriate permission scope, and an AS-governed delegation/representation relationship.

That is the problem of **cross-audience token exchange**. Within the **OAuth2 flows** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, this lesson explains OAuth 2.0 Token Exchange (RFC 8693), contrasts it with Resource Indicators (RFC 8707) and `client_credentials`, and covers `subject`/`actor`, scope, audience, JWT/opaque tokens, refresh tokens, OIDC, issuance, verification, storage, revocation, and theft/replay risks.

> **Principle:** shifting a token to another audience is **a new authorization decision controlled by the AS**, not editing the `aud` claim, forwarding bearer tokens over an internal network, or assuming every API sharing an issuer can share tokens.

## 1. Review: issuer, audience, and scope answer three separate questions

| Component | Meaning | Example | What goes wrong if mischecked |
| --- | --- | --- | --- |
| `iss` (*issuer*) | Who issued the token? | `https://auth.example.test` | Trusting tokens from an unconfigured issuer |
| `aud` (*audience*) | For which recipient was the token issued? | `orders-api` | Cross-API token substitution |
| `scope` | Which operation scopes were granted? | `orders:create` | Calling unauthorized operations |
| `sub` (*subject*) | Which principal is the token about? | `user-123` | Confusing a user with a client/service |
| `client_id` | Which OAuth client is linked to the token? | `shop-web` | Confusing the requesting app with the target API |
| `exp` | When does the token expire? | Unix timestamp | Accepting expired tokens |

In a JWT, `aud` may be a string or an array of strings. Each resource server must look for **its own audience** using exact comparison per profile and policy—never substring/prefix matching or treating `client_id`/`iss` as an audience.

**The fact that `orders-api` and `inventory-api` trust the same `iss` does not make their `aud` values equivalent.** A validly signed JWT can still be **rightfully rejected** by a resource server outside the token's audience.

### 1.1. Why not just issue a single token for all APIs?

The more services accept a bearer access token, the wider the blast radius if it is stolen. Multi-audience tokens can be valid when explicitly designed by the AS and RSes, yet frequently cause issues:

- Identically named scopes mean different things across APIs.
- A token leaked at Service A can be replayed at Service B if both appear in `aud`.
- Services lose clarity over when token forwarding is allowed.
- Revocation, introspection caching, and sender constraints become harder to coordinate.

**Prefer narrow audiences per logical resource**, issuing/exchanging dedicated tokens when crossing boundaries. "One token per API" is a helpful risk-reduction strategy, not a rigid rule forcing a separate audience for every URL or endpoint.

## 2. Typical scenario: a service acting as both RS and OAuth client

On the incoming call, `orders-api` acts as a **resource server**: it receives the client's access token and verifies order-creation rights. When calling `inventory-api`, `orders-api` turns into an **OAuth client** making a request toward a downstream service.

```mermaid
sequenceDiagram
    actor U as User
    participant W as shop-web
    participant AS as Authorization Server
    participant O as orders-api
    participant I as inventory-api

    U->>W: Choose place order
    W->>AS: Authorization code + PKCE, request orders:create
    AS-->>W: Token A: aud=orders-api
    W->>O: POST /orders + Token A
    O->>O: Verify signature/issuer/audience/scope/owner
    O->>AS: Authenticated token exchange, request aud=inventory-api
    AS->>AS: Verify Token A, actor, grant, target exchange rights
    AS-->>O: Token B: aud=inventory-api, scope=inventory:reserve
    O->>I: POST /reservations + Token B
    I->>I: Verify Token B + resource authorization
    I-->>O: Reservation approved or denied
    O-->>W: Order result
```

**Switching roles does not grant a service extra permissions.** When `orders-api` becomes an AS client, the AS still verifies service identity, source token, grant, allowed target audiences, and delegation policy. A service cannot decide on its own that "since I am processing an order, I can claim any inventory scope."

### 2.1. Trust boundaries

| Boundary | Verifier | Required proof |
| --- | --- | --- |
| `shop-web → orders-api` | `orders-api` | Token A matching issuer, audience, type, validity, `orders:create`, and user rights |
| `orders-api → AS /token` | AS | Authenticated client/service, valid subject token, permitted exchange request |
| `AS → orders-api` | Exchange-performing client | Token B response from trusted HTTPS token endpoint; stored and used solely as intended |
| `orders-api → inventory-api` | `inventory-api` | Token B matching issuer, `aud=inventory-api`, scope, validity, actor/principal, and resource rights |

Never assume an internal network itself is a sufficient trust boundary. Gateways, service meshes, or mTLS help authenticate services, yet do not replace **audience and authorization** decisions.

## 3. OAuth 2.0 Token Exchange per RFC 8693

RFC 8693 specifies **OAuth 2.0 Token Exchange**: a client submits a token representing an existing principal and asks the AS to issue a new token for a permitted purpose, audience, resource, and scope. The grant type is:

```text
urn:ietf:params:oauth:grant-type:token-exchange
```

Success is **never guaranteed** merely because the source token is unexpired; the AS can deny the exchange if the target is disallowed or the client lacks permission.

### 3.1. Key parameters

| Request parameter | Role | Required? |
| --- | --- | --- |
| `grant_type` | Specifies the token exchange grant | Yes |
| `subject_token` | Token representing the initial subject/authority | Yes |
| `subject_token_type` | Type of the source token, e.g., access token | Yes |
| `audience` | Desired logical audience for the output token | Optional syntactically in RFC, commonly required by policy |
| `resource` | Desired target resource URI | Optional syntactically in RFC |
| `scope` | Desired permission scope of the new token | Optional |
| `requested_token_type` | Desired type of issued token | Optional |
| `actor_token` | Token representing the acting party when the model requires an explicit actor | Optional |
| `actor_token_type` | Type of the actor token | Required whenever `actor_token` is sent |

The client must also **authenticate at the token endpoint when required** based on client type and registered method. Sending `client_id` in the body **never proves** caller authorization on its own.

### 3.2. Example request exchanging an orders token for inventory

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <authenticated-confidential-client>

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Atoken-exchange
&subject_token=<token-A-for-orders-api>
&subject_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token
&audience=inventory-api
&scope=inventory%3Areserve
&requested_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token
```

This is an **illustrative request wrapped across lines for readability**, not a ready-to-send single-line encoded body. In practice:

- Use **HTTPS**, keeping tokens out of query strings and logs.
- Form-encode strictly as `application/x-www-form-urlencoded`.
- `orders-api` must be registered and authenticated as an OAuth client allowed to perform token exchange.
- `subject_token` is **Token A**, not client-fabricated data.
- `audience=inventory-api` is a **request**, not an automatic grant.
- `scope=inventory:reserve` is granted only if a **valid authorization rule** maps placing an order to reserving stock—never infer permission from similar scope spellings.

Example response when approved by the AS:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<token-B-for-inventory-api>",
  "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
  "token_type": "Bearer",
  "expires_in": 120,
  "scope": "inventory:reserve"
}
```

In this response:

- `access_token` is a **new token**. Never assume it is always a JWT; the AS may issue opaque tokens depending on the profile and target RS.
- `issued_token_type` identifies the issued token type per RFC 8693.
- `token_type` specifies how the access token is presented; `Bearer` is common, whereas sender-constrained tokens follow their respective profiles.
- `expires_in=120` states the output access token lifetime in seconds, **not a refresh token lifetime**.
- `scope` reflects actually granted scopes; the client must never assume every requested scope was approved.

**RFC 8693 does not mean an exchange issues a refresh token by default.** Issuing other token types and long-lived access depends on AS policy, requested token type, grant, and profile. Never design clients to demand refresh tokens just because they hold a source access token.

### 3.3. Source token and output token are two separate credentials

```text
Token A:
  iss=https://auth.example.test
  aud=orders-api
  scope=orders:create
  sub=user-123

Token B:
  iss=https://auth.example.test
  aud=inventory-api
  scope=inventory:reserve
  sub=user-123
  actor=orders-service (if delegation model declares actor)
```

Having the AS issue Token B **does not automatically revoke or consume Token A**. If the application wants single-use source tokens or wants the entire chain revoked when a user withdraws consent, implement **explicit policy and linked state**. Never rely on token exchange as an automatic one-time or revocation mechanism.

## 4. `audience`, `resource`, and `scope` are not synonymous

### 4.1. Audience: who is the new token for?

`audience` in RFC 8693 specifies the **desired target recipient**. The AS may map this value to the `aud` claim of an output JWT or to resource-binding metadata on an opaque token. The target backend accepts the new token only after verifying it is an allowed audience.

### 4.2. Resource: target resource identifier

`resource` describes the target resource as a URI. Example:

```text
resource=https://api.example.test/inventory
```

Depending on the AS, this may map to:

```text
aud=inventory-api
```

**`resource` does not have to match the `aud` string literally**; the mapping must be registered and controlled. The AS must not trust arbitrary client-supplied URLs or use free-form `resource` values as token destinations, avoiding confused deputy and token leakage.

### 4.3. Scope: what can the new token do?

`scope=inventory:reserve` describes **operations**, not the target resource or who is authorized to perform them. The AS must evaluate three dimensions together:

```text
Allowed exchange = authenticated caller
                AND valid subject token/context
                AND target audience/resource permitted
                AND requested authority justified by original grant + policy
                AND requested token type/profile permitted
                AND security constraints satisfied
```

**You cannot simply require naive scope string intersection in every token exchange.** Source scope `orders:create` and target scope `inventory:reserve` have distinct names yet can form a **valid delegation mapping** within an order workflow. What matters is **no unauthorized privilege expansion**, bounded by business rules and least privilege.

### 4.4. Multi-valued audiences

RFC 8693 allows requests to specify multiple targets via appropriate parameters, and JWT `aud` may be an array. However, the AS **must authorize every target**, never stuffing multiple audiences together just to traverse multiple services conveniently.

For instance, a token containing:

```json
{"aud":["inventory-api","billing-api"]}
```

should exist only when policy intentionally permits that single token at both RSes. It expands where a bearer token can be abused; many architectures are safer issuing **two narrow-audience tokens**.

## 5. Token Exchange vs. Resource Indicators and other grants

### 5.1. Resource Indicators per RFC 8707

Resource Indicators let a **client request an access token for a specific resource** when supported by the AS, typically via the `resource` parameter at authorization/token endpoints as applicable.

Example where a direct first-party client needs `orders-api` and `reports-api`:

```text
Request token for resource=https://api.example.test/orders
    -> access token aud=orders-api

Request token for resource=https://api.example.test/reports
    -> access token aud=reports-api
```

Not every case requires **token exchange**. If a client already holds grants covering distinct resources and the AS supports issuing targeted tokens via standard flows, request **exact-audience tokens upfront**.

### 5.2. Comparing options

| Mechanism | When to consider | Principal and permissions |
| --- | --- | --- |
| **Authorization Code + PKCE** | Client asks for user authorization via AS, typically at login/consent | User/grant authenticated and permitted by AS |
| **RFC 8707 resource indicator** | Client specifies desired resource when requesting tokens under a supported grant | AS decides audience per client/grant/resource |
| **`client_credentials`** | Service calls downstream **under its own service rights** | Service principal; never represents a user by default |
| **RFC 8693 token exchange** | A component holds a source token/context and needs a new token for another target, often delegated | AS verifies subject token, actor/client, target, and policy |
| **Refresh token grant** | Client requests a new access token from AS using a valid refresh credential | Cannot expand scopes/resources beyond grant and policy |
| **Gateway internal assertion** | Gateway verifies external token and passes context to backend via internal profile | Must trust internal issuer/assertion, audience, TTL, and gateway identity |

**Never use `client_credentials` to impersonate a user.** If `inventory-api` needs to know which user placed an order, a service-only token lacks that semantics. Conversely, if inventory merely needs to authenticate `orders-service` for machine synchronization, carrying user context via token exchange may be unnecessary or widen data exposure.

### 5.3. Refresh tokens are not an "arbitrary audience switcher"

A refresh token is a credential at the **AS token endpoint**, issued for a specific grant and bound to a client per policy. Refreshing can yield a new access token within permitted boundaries, yet **never allows the client to escalate scopes or pivot to arbitrary APIs**. Reaching another target requires an AS-supported flow such as resource indicators, delegation, or policy-governed token exchange.

Never pass refresh tokens through gateways to resource servers. Performing RFC 8693 exchange on an access token also does not extend the **absolute/idle lifetime of a refresh token family**.

## 6. Delegation and impersonation: who is subject, who is actor?

A token exchange can carry distinct semantics. Two key concepts:

- **Delegation:** Service A acts **on behalf of the subject**, and the system can record the acting entity. The actor's accountability and the subject's accountability are not collapsed together.
- **Impersonation:** the output token presents the subject such that the recipient may not see the full intermediate actor trail. This carries higher audit and accountability risk unless tightly governed by policy.

RFC 8693 models **subject** and **actor**, including the `act` claim when using JWT representation. Illustrative delegation token payload:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": "inventory-api",
  "client_id": "orders-service",
  "scope": "inventory:reserve",
  "act": {
    "sub": "orders-service"
  },
  "iat": 1893456000,
  "exp": 1893456120
}
```

This is an **illustrative payload**, not a signed JWT. Real tokens may require extra headers/claims per profile (e.g., RFC 9068 JWT access tokens).

In this example:

- `sub=user-123` identifies the user behind the delegation.
- `act.sub=orders-service` identifies the acting service under agreed semantics.
- `client_id=orders-service` identifies the OAuth client involved, **not automatically replacing `act`**.
- `aud=inventory-api` restricts where the token can be accepted.
- `scope=inventory:reserve` limits the operation, not all inventory actions.

**Never inject an `act` claim into a source token yourself to claim delegation rights.** The AS must authenticate the actor and decide whether the actor is permitted to act for the subject. Systems may use `may_act` claims or other policy mechanisms to express authorized actors, yet RSes must only interpret verified claims per profile and contract.

### 6.1. What if the token lacks `act`?

Not every AS-issued token carries an actor claim. Its absence does not prove valid impersonation or authorize a caller to spoof anyone. If business rules require auditing intermediary services, **missing actor provenance may warrant denial or a stricter profile**, rather than trusting a self-declared `X-Service-Name` header.

### 6.2. Multi-hop actor chains

If `orders-service` calls `inventory-service`, which then calls `warehouse-service`, the AS may record the delegation chain per profile, for example:

```json
{
  "sub": "user-123",
  "aud": "warehouse-api",
  "act": {
    "sub": "inventory-service",
    "act": {
      "sub": "orders-service"
    }
  }
}
```

This shows nested actor representation per RFC 8693, **not a universal mandate for every exchanged token**. Policy must cap hop depth, permitted actors, and scopes; otherwise unbounded chains obscure audits and propagate permissions across too many services.

## 7. What must the Authorization Server verify before exchanging tokens?

Token exchange is a **fresh authorization decision point**. The AS must verify:

1. **Who is calling the token endpoint?** Client/service identity authenticated via registered mechanism; apply rate limits and check client status.
2. **Is `subject_token` authentic and from a trusted source?** Verify JWT signature/issuer/type/time or inspect opaque token; ensure token is unrevoked per policy.
3. **Is the caller allowed to exchange this exact source token?** A token stolen from another service is not permission to pivot to a new target. Enforce client binding, source audience, and delegation policy.
4. **Who is the subject?** User/service principal plus grant, consent, and session assurance state if relevant; never trust `sub` from an unverified payload.
5. **Who is the actor?** If `actor_token` or actor claims are used, the AS verifies the token and actor semantics; never accept caller-selected actors blindly.
6. **Is the target permitted?** Does `audience`/`resource` appear in registered allowlists and delegated flow policies?
7. **Is output authority valid?** Scopes/roles/tenants/operations permitted after mapping, never exceeding grant or consent.
8. **Output token lifetime and format?** Cap lifetime, token type, sender binding, and revocation policy; never mint "immortal" tokens.
9. **Audit/linkage needed?** Record token family/chain, actor, target, grant, and decision without logging raw tokens.

### 7.1. Preventing confused deputy

**Confused deputy** occurs when a privileged service is tricked into exercising its rights on behalf of a lower-privileged caller. Example:

```text
Attacker holds a valid token, but only aud=public-api
    |
    v
Sends token to orders-service and asks to exchange for aud=admin-api
    |
    v
If orders-service/AS skips authorization checks:
    -> may issue an admin token or invoke sensitive APIs for the attacker
```

Required controls:

- AS restricts **target audience/resource per client and source grant**, never accepting arbitrary client strings.
- Services never let callers pick `audience` via query/header and relay it straight to the AS.
- AS never treats a trusted issuer signature on the source token as sufficient: it must verify **under which context exchange is allowed**.
- Every output permission must trace to **explicit authorization**, even when two APIs name scopes differently.
- Accessing administrative APIs requires dedicated grants/roles and step-up auth rather than pivoting through ordinary services.

### 7.2. Can a source token with a different audience serve as `subject_token`?

An access token issued for `orders-api` can be a **valid input to token exchange at the AS** when the AS and client are designed for it. That is **different** from the AS or another RS accepting it as a bearer credential to call arbitrary APIs.

The AS verifies the **subject token within the exchange grant context**, checking issuer, original audience, services allowed to present/exchange it, bindings, and policy. **Do not rigidly mandate that the source token's `aud` contain the AS itself**, yet never skip checking source audience/context simply because the token was sent to the token endpoint.

## 8. Java example: safe token-exchange policy engine

The snippet below is **Java pseudocode** illustrating AS-side decision logic. `ExchangeRequest`, `AuthenticatedClient`, `VerifiedSourceToken`, `DelegationGrant`, and related services are illustrative abstractions, **not built-in APIs** of any OAuth library.

```java
TokenResponse exchange(
    ExchangeRequest request,
    AuthenticatedClient caller
) {
    // 1. Caller must be authenticated by the AS per its registration.
    clientRegistry.requireEnabled(caller.id());
    clientPolicy.requireGrantAllowed(
        caller, "urn:ietf:params:oauth:grant-type:token-exchange"
    );

    // 2. Never pull expected issuer/audience from caller-supplied input.
    ExchangeSourcePolicy sourcePolicy =
        exchangePolicies.sourcePolicyFor(caller.id());

    VerifiedSourceToken source = tokenVerifier.verifyForExchange(
        request.subjectToken(),
        request.subjectTokenType(),
        sourcePolicy.trustedIssuers(),
        sourcePolicy.allowedSourceAudiences()
    );

    // 3. Caller must be authorized to exchange this specific source token.
    tokenExchangeBinding.requireAuthorizedPresenter(
        caller, source, request.senderProof()
    );

    // 4. Target must be a registered identifier, never an arbitrary request URL.
    TargetResource target = targetRegistry.resolveAndAuthorize(
        caller, request.requestedAudience(), request.requestedResource()
    );

    // 5. Policy determines actor and actually delegated authority.
    DelegationGrant delegation = delegationPolicy.authorize(
        caller,
        source,
        request.actorTokenOrNone(),
        target,
        request.requestedScopes()
    );

    // Example: mapping orders:create -> inventory:reserve
    // is valid only inside the order workflow per policy, not a generic
    // "copy scope" rule or default permission for all clients.
    Set<String> grantedScopes = delegation.grantedTargetScopes();
    if (grantedScopes.isEmpty()) {
        throw insufficientDelegation();
    }

    // 6. Lifetime must respect target, grant, and source authorization policies.
    Duration ttl = tokenLifetimePolicy.forExchange(
        caller, source, delegation, target
    );

    // 7. Issue new token with exact audience/type and provenance when required.
    return tokenIssuer.issueAccessToken(
        delegation.subject(),
        delegation.actorOrNone(),
        caller.id(),
        target.audience(),
        grantedScopes,
        ttl,
        delegation.senderBindingOrNone()
    );
}
```

**Assumptions to keep clear:**

- `verifyForExchange` must genuinely validate the source token; **Base64-decoding a JWT is not validation**.
- `allowedSourceAudiences` comes from policy tied to the caller and token path, never an arbitrary list from the request.
- `resolveAndAuthorize` resolves resources/audiences from registration and authorizes targets per policy.
- `delegationPolicy.authorize` must check **subject, actor, client, consent/grant, scope mapping, tenant, and business context**—never granting rights merely because the caller is an internal backend.
- If the source token can be revoked early, explicitly define whether output tokens remain usable afterward; you may need linked grant/chain state.
- Issuing profile-compliant tokens, JOSE headers, signing keys, introspection, auditing, and error mapping require a vetted AS framework/implementation.

### 8.1. Unverified source JWT pitfall

Never let an AS or policy engine do this:

```java
// WRONG: unverified raw JWT and caller-chosen target.
String subject = decodeJwt(request.subjectToken()).getSubject();
return issueJwt(subject, request.requestedAudience(),
                request.requestedScopes());
```

This invites forged claims, target hijacking, and scope escalation; even a valid source signature alone does not authorize exchanging into arbitrary targets.

### 8.2. Call inside `orders-service`

```java
Reservation reserveForOrder(
    VerifiedIncomingAccessToken userToken,
    Order order
) {
    // Order service already verified incoming token: aud=orders-api,
    // scope=orders:create, principal, and permission to place order.
    if (!order.ownerId().equals(userToken.subject())
            || !order.tenantId().equals(userToken.tenantId())) {
        throw forbidden("order_not_owned");
    }

    TokenResponse downstream = tokenExchangeClient.exchange(
        userToken.originalTokenForAuthorizedExchange(),
        "inventory-api",
        Set.of("inventory:reserve")
    );

    // New access token goes solely to the exact target backend.
    return inventoryClient.reserve(
        order.items(),
        downstream.accessToken(),
        "https://inventory.internal.example.test"
    );
}
```

In production, restrict access to the retained source token in memory/storage; **never log raw tokens**. `inventoryClient` must pin its endpoint from config, enforce HTTPS/mTLS, keep redirects/retries from leaking `Authorization`, and never call arbitrary client-supplied URLs.

## 9. How must the target resource server verify the new token?

**Successful token exchange does not bypass verification at the RS.** `inventory-api` treats Token B as an independent access token:

```java
Response reserveInventory(String rawToken, ReservationRequest req) {
    VerifiedAccessToken token = resourceServerVerifier.verify(
        rawToken,
        "https://auth.example.test",
        "inventory-api",
        "oauth_access_token"
    );

    if (!token.scopes().contains("inventory:reserve")) {
        return forbidden("insufficient_scope");
    }
    if (!actorPolicy.isAllowedToReserve(
            token.actorOrNone(), token.clientId())) {
        return forbidden("actor_not_allowed");
    }

    InventoryBatch batch = inventory.find(req.batchId());
    if (batch == null) {
        return notFound();
    }
    if (!authorization.canReserve(
            token.subject(), token.tenantId(), batch, req.quantity())) {
        return forbidden("resource_not_authorized");
    }

    return reservations.create(batch, req);
}
```

`resourceServerVerifier.verify` represents **full** token-profile verification: signature/JWKS and algorithm allowlist or opaque introspection, issuer, audience, expiry, token type, and sender binding if present. `actorPolicy` and `authorization` are the RS's business policies; never trust actor values from self-declared headers.

### 9.1. JWT access token: example claims

When the AS issues the new token as a JWT access token (e.g., per RFC 9068), the JOSE header may look like:

```json
{
  "alg": "RS256",
  "typ": "at+jwt",
  "kid": "signing-key-01"
}
```

Illustrative payload:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": "inventory-api",
  "client_id": "orders-service",
  "scope": "inventory:reserve",
  "act": {"sub": "orders-service"},
  "iat": 1893456000,
  "exp": 1893456120,
  "jti": "2dc94dbd-c441-4ee4-8d6a-abd8a7f0c3e0"
}
```

These are **two illustrative JSON objects**, not a signed JWT. Never treat `kid`, `alg`, or `jku` in headers as free-form instructions to fetch attacker-chosen keys or algorithms. Validators must constrain issuers/JWKS and algorithms from trusted configuration.

### 9.2. Opaque output tokens

The AS may return Token B in opaque form. `inventory-api` uses introspection (RFC 7662) or a designed state-lookup mechanism. Illustrative response:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": "inventory-api",
  "client_id": "orders-service",
  "scope": "inventory:reserve",
  "exp": 1893456120
}
```

`aud` in introspection is optional metadata—**not every AS returns every optional field**. If introspection returns only `active=true`, the RS must have an **equivalent resource-binding guarantee tied to the RS's identity** before accepting. Never treat `active=true` or sharing an issuer as permission to use a token across every API.

### 9.3. How is a wrong audience handled?

If a client sends Token A (`aud=orders-api`) to `inventory-api`:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
```

An access token valid for inventory yet **lacking scope** may be rejected with `403 Forbidden` / `insufficient_scope` per RFC 6750. Always distinguish **token invalid for this RS** from **valid token lacking action permission**.

## 10. Lifecycles of the two tokens after exchange

Token A and Token B may have different lifetimes, state, and storage rules:

| Factor | Token A, `aud=orders-api` | Token B, `aud=inventory-api` |
| --- | --- | --- |
| Recipient | `orders-api` | `inventory-api` |
| Origin | User/client's original grant | Exchange grant per AS policy |
| Scope | `orders:create` | `inventory:reserve` |
| Lifetime | Per external access token policy | Per downstream policy, typically short and narrow |
| Authorization evaluation | Create orders for user/tenant | Reserve stock for valid order/resource |
| Revocation | Per initial revocation/grant mechanism | May need linkage to source grant and chain |
| Sender binding | If present on client→orders hop | Must match sender on orders→inventory hop |

**There is no universal mandate requiring `exp(Token B) <= exp(Token A)` across every token exchange profile.** However, when B's authority derives from A, the AS must design **lifetime bounds and post-revocation behavior** so downstream tokens do not outlive acceptable risk tolerances. A conservative policy caps B's TTL to the source token's remaining life alongside a short downstream limit; other systems rely on introspection/revocation chains.

### 10.1. What happens if Token A is revoked?

**Never assume** all issued Token Bs are automatically revoked. Depending on token format and AS state:

- Offline-verified JWT Token B can remain valid until `exp` without a denylist or online check.
- Opaque Token B can return `active=false` on introspection if the AS manages linked grant state.
- Systems with chained revocation events invalidate downstream tokens within a measurable propagation latency.

If business requirements demand near-instant cut-off, design **revocation propagation, TTLs, cache policies, and live permission checks**, rather than merely writing "revoke source token" in one endpoint.

### 10.2. Caching exchanged tokens introduces staleness risks

Caching reduces AS round-trips, yet a cache entry like:

```text
cache["user-123:inventory-api"] = Token B
```

is **far too broad**: it ignores source grant, actor, client, scope, tenant, target policy, and sender binding. It can serve a user's token in the wrong context or keep reusing it after rights change.

If caching Token B, key by the **verified permission context**, protect secrets, never use raw tokens as cache keys/logs, bound TTL within `exp`/policy, and invalidate when grant/actor/policy changes. For sensitive operations, consider **no caching** or enforcing fresh checks.

### 10.3. Using the new token across multiple downstream requests

Token B can be used multiple times during its lifetime if issued as a standard access token and allowed by policy; token exchange does not automatically confer one-time semantics. If single-use is required, enforce `jti`/nonce tracking or dedicated replay controls at the RS.

**Never blindly retry** order placement or inventory reservation on network errors. A valid token does not make a business transaction idempotent; use idempotency keys, transaction state machines, or sagas at the business layer.

## 11. Sender-constrained tokens: DPoP and mTLS across hops

A bearer access token leaked at a gateway, log, or service can be replayed at the **matching audience**. Exchanging tokens narrows which resource accepts them, yet **does not stop replay at the target audience**.

### 11.1. DPoP

DPoP (RFC 9449) binds an access token to a key and requires a per-request proof covering HTTP method, URI, timestamp, `jti`, and `ath` when applicable. If Token A is bound to `shop-web`'s key:

```text
shop-web -- Token A + DPoP proof A --> orders-api
```

then `orders-api` **cannot forward proof A** to call `inventory-api`, because the URL/method and sender key differ. When the AS issues a sender-constrained Token B for `orders-service`, that service must **use its own key** and mint proof B for the inventory request:

```text
orders-service -- Token B + DPoP proof B --> inventory-api
```

The AS must decide how sender constraints carry from source to target per policy; **never silently drop sender constraints** merely because the exchange happens on an internal network.

### 11.2. mTLS

With mTLS-bound access tokens (RFC 8705), tokens bind to a client certificate/key per profile. Token A bound to client→orders cannot be forwarded to inventory because `orders-service` lacks the client's private key. Token B can be issued bound to `orders-service`'s certificate, which inventory verifies on the TLS connection.

When terminating TLS at a gateway, never trust a self-declared `X-Client-Cert` header as proof of mTLS. The gateway must verify the certificate on the outer hop and pass context over an **authenticated channel or signed internal assertion** by design.

### 11.3. Constraints that must not be forgotten

| Control | Where enforced |
| --- | --- |
| JWT signature/issuer/audience | At each RS receiving tokens meant for it |
| DPoP proof/`jti` replay | Per request at the designated verifier |
| mTLS client binding | At the designed TLS connection/termination point |
| Scope + owner/tenant | Inside each service executing operations |
| Token exchange client authentication | At the AS/token endpoint |
| Header sanitization | At gateway/ingress before building identity context |
| Revocation and freshness | At AS/RS per token/grant and risk level |

## 12. Gateways and microservices: never fake an exchange with forwarded headers

Suppose an API gateway receives Token A and forwards:

```http
Authorization: Bearer <token-A-for-orders>
X-Audience: inventory-api
X-Act-As: orders-service
X-Scope: inventory:reserve
```

**These headers do not alter Token A's audience or scope.** If inventory accepts them by trusting `X-Audience`/`X-Scope`, token substitution and header spoofing follow immediately.

Two safe patterns to consider:

1. **Genuine token exchange at the AS:** the gateway or `orders-service` is authorized by the AS to obtain Token B, sending only Token B to the target service.
2. **Signed internal assertion under a dedicated trust model:** the gateway verifies Token A and mints a signed assertion with `aud=inventory-service` and policy-mapped permissions over a trusted service-identity channel. That assertion is a new internal credential, **not raw user/role header injection**.

If using the second model, strip all caller-supplied identity headers from the Internet, block duplicate/case-insensitive header bypasses, constrain issuer/keys/TTL/audience, and block direct network paths bypassing the gateway. Even when trusting a gateway, backends still enforce **resource-level permissions**.

## 13. OAuth/OIDC: never convert an ID token into an access token by guessing

An OIDC ID token is issued for the **Relying Party/client**; `aud` usually contains `client_id`. It proves authentication outcomes per the OIDC profile, **not authorization to call APIs**.

Example ID token:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": "shop-web",
  "iat": 1893456000,
  "exp": 1893456900,
  "nonce": "login-request-nonce"
}
```

Never accept an ID token at `orders-api` as a bearer credential. Nor **rewrite `aud=shop-web` into `aud=inventory-api` by re-signing the JWT** inside any service.

An AS may support different exchange token types per RFC 8693 and specific profiles, but turning OIDC identity into API access requires an **explicit grant/delegation policy**, never assuming any ID token converts into an access token for arbitrary resources. Calling an RS normally requires an **OAuth access token with the right audience and scope**.

## 14. Error analysis and HTTP responses

### 14.1. Errors at the AS/token endpoint

| Scenario | Expected behavior |
| --- | --- |
| Client unregistered or disabled | Reject exchange with appropriate OAuth error |
| Confidential client authentication wrong | Reject with appropriate client auth error, e.g., `invalid_client` |
| Forged, expired, or untrusted subject token | Reject; never extract unverified `sub` to mint tokens |
| Target `audience`/`resource` disallowed by AS | Reject; RFC 8693 defines `invalid_target` for unacceptable targets |
| Requested scope exceeds grant/actor policy | Reject or narrow per contract; `invalid_scope` when appropriate |
| Actor lacks authority to represent user | Reject; never assume impersonation |
| AS does not support requested token type | Reject per profile/error rules |
| Token endpoint transiently unavailable | Handle infrastructure failure; never fall back to wrong-audience Token A |

Example target error:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{"error":"invalid_target"}
```

Never return raw subject tokens, credentials, private keys, or sensitive internal data in `error_description`. Log safe server-side audit entries with request ID, client ID, target, error class, and masked identifiers.

### 14.2. Errors at the RS

If `inventory-api` receives wrong-audience Token A: typically **401 Unauthorized** with `WWW-Authenticate: Bearer error="invalid_token"` per RFC 6750. If Token B is verified yet lacks scope: **403 Forbidden** / `insufficient_scope`. If scope passes yet `InventoryBatch` rights fail: deny per authorization policy.

**Never equate `invalid_target` at the AS with `invalid_token` at the RS:** they occur at **two distinct steps**.

## 15. Case study: ordering, reserving stock, and payments

A commerce platform runs three APIs:

```text
orders-api      - place orders, aud=orders-api
inventory-api   - reserve stock, aud=inventory-api
payments-api    - create payment intents, aud=payments-api
```

The user authorizes `shop-web` to place orders with `orders:create`. The user **never granted refund permissions**. `orders-service` needs to reserve stock and create a payment intent under permitted workflow rules.

### 15.1. Flawed design

1. `shop-web` receives Token A `aud=orders-api`.
2. `orders-service` forwards Token A straight to inventory and payments.
3. Both backends check only `iss`, signature, and `exp`, ignoring `aud`.
4. `payments-service` trusts a client-forgeable `X-User-Role=ADMIN` header.

Consequence: trust boundaries collapse; attackers exploit valid tokens against unintended resources alongside forged privilege headers.

### 15.2. Sound design

1. `orders-api` verifies Token A, checks `orders:create`, and validates user/tenant rights on the cart/order.
2. `orders-service` authenticates to the AS; the AS allows exchange to `inventory-api` with `inventory:reserve` strictly within a valid order context.
3. The AS issues narrow-audience, short-TTL Token B with actor `orders-service` and user subject per delegation profile.
4. `inventory-api` independently verifies Token B and reserves stock only for the permitted tenant, quantity, and state.
5. When `payments-api` is needed, the AS **evaluates a separate exchange** or `orders-service` uses a policy-compliant service credential—never reusing inventory's Token B.
6. `payments-api` checks `aud=payments-api` and payment-intent creation rights; **never granting refund rights** merely because a token originated from a valid order.
7. If the user revokes consent or the source token is revoked, AS/RS enforce agreed TTLs and propagation rules.

### 15.3. Illustrative mapping policy

```yaml
# Pseudoconfiguration: NOT a standard OAuth AS schema.
token_exchange_policies:
  - requesting_client: orders-service
    accepted_subject_token_issuers:
      - https://auth.example.test
    accepted_source_audiences: [orders-api]
    source_scope_required: orders:create
    allowed_targets:
      - audience: inventory-api
        scope: inventory:reserve
        max_ttl_seconds: 120
        require_delegation_context: true
        preserve_subject: true
        include_actor: true
      - audience: payments-api
        scope: payments:intent:create
        max_ttl_seconds: 60
        require_business_approval: true
    prohibited_target_scopes:
      - payments:refund
      - admin:all
```

Real ASes must enforce **grant/consent, client authentication, token lifetimes, actor authorization, and resource binding**. This snippet merely illustrates non-escalation: `orders:create` can permit a scoped downstream order action, **never refunds or unrelated administration**.

## 16. Cross-audience token exchange test matrix

| Test | Input/situation | Expected result |
| --- | --- | --- |
| Valid exchange | Valid service auth, Token A valid issuer/aud/grant, inventory target allowed | AS can issue Token B `aud=inventory-api` |
| Present Token A directly to inventory | `aud=orders-api`, valid signature | Inventory rejects |
| Unregistered target | Request `aud=admin-api` outside policy | AS rejects, e.g., `invalid_target` |
| Unauthorized exchanging client | Unfamiliar public client submits captured Token A | AS rejects even if Token A is unexpired |
| Wrong client authentication | Invalid client secret/cert/assertion | AS rejects; issues no Token B |
| Forged subject token | Tampered `sub`/`scope`, invalid signature | AS rejects |
| Expired source token | `now >= exp(Token A)` | AS rejects per policy |
| Revoked source token | AS marks Token A/grant inactive | Must not issue unauthorized output rights |
| Source token wrong issuer | Token signed by untrusted issuer | Reject |
| Source token wrong source audience | Caller tries exchanging another service's token | Reject per source-binding policy |
| Source token wrong type | ID token/refresh token presented as access token when disallowed | Reject |
| Source scope insufficient for workflow | Token has only `orders:read` asking for `inventory:reserve` | AS rejects if mapping requires `orders:create` |
| Invalid target scope | Request `inventory:delete_all` | Reject |
| User does not own Order 42 | Valid subject token, yet order belongs to another user | Service/AS/RS reject per context |
| Unauthorized actor | `orders-service` lacks authority to act for subject | AS rejects |
| Forged `actor_token` | Actor token has invalid signature/type | AS rejects |
| Invalid switch from user to service principal | Caller alters `sub` to service admin | Reject |
| Token B valid issuer, wrong audience | `aud=payments-api` sent to inventory | Inventory rejects |
| Token B missing scope | `aud=inventory-api` without `inventory:reserve` | Inventory denies authorization |
| Expired Token B | `now >= exp(Token B)` | Inventory rejects |
| Token B invalid signature | Tampered `aud`/`scope` payload | Inventory rejects |
| Opaque Token B active, wrong resource | Introspection `active=true` yet `aud=orders-api` | Inventory rejects |
| Opaque introspection lacks binding | No `aud` and AS does not guarantee RS-specific binding | Fail closed per contract |
| Policy-violating multi-audience token | `aud=["inventory-api","payments-api"]` when only inventory allowed | Reject per policy |
| Cached Token B expired | Cached token past `exp` | Must not continue using |
| Token A revoked after B issued | Token B still unexpired | Behavior follows committed revocation chain/TTL; never assume instant drop |
| DPoP proof A reused for B | Proof with orders `htu`/key sent to inventory | Reject; need proof/token B |
| DPoP proof B replayed | Reuses old `jti`/proof | Reject proof replay per policy |
| mTLS Token B with wrong certificate | Presenter lacks bound key | Reject |
| Gateway forwards `X-Audience` | Header says inventory while raw token has `aud=orders` | Does not alter authority; inventory rejects |
| Token B leaked in logs | Audit/access logs contain bearer token | Tests/monitors flag and strip sensitive data |
| Concurrent exchanges | Multiple parallel requests with same source token | AS enforces rate limits/policy; never assume exchange is one-time by default |
| Payments escalation | Source `orders:create` asks for `payments:refund` | AS rejects policy violation |
| Multi-hop | Inventory tries exchanging onward to warehouse | Permitted only if actor chain and target policy allow |
| AS unavailable | Unable to exchange for new token | Never fall back to wrong-audience Token A or bypass auth |

**Test both the AS and all RSes** using genuinely signed test JWTs and contract-compliant opaque introspection; naive JSON decoding never proves signature, client binding, or authorization. Integration tests across gateways/service meshes expose hops that skip audience validation or accidentally forward raw credentials.

## 17. Anti-patterns and sound alternatives

| Anti-pattern | Risk | Solution |
| --- | --- | --- |
| Editing `aud` and re-signing JWT inside a service | Service self-expands privileges, bypassing AS policy | Use AS token exchange or dedicated signed internal assertions |
| Sharing tokens across all APIs with the same issuer | Token substitution | Each RS checks audience; issue targeted tokens |
| AS checks only Token A's signature and swaps to any target | Confused deputy and privilege escalation | Auth client, bind source, allowlist targets, and map authority |
| Treating matching `scope` names as enough | Scopes don't prove target or subject | Verify issuer, audience, scope, actor, and business policy |
| Copying `sub` and adding `role=ADMIN` | Privilege forgery | AS/RS verify claim provenance and policy |
| Using `client_credentials` to impersonate users | Service principals aren't user-delegated grants | Use token exchange/delegation if user context is truly needed |
| Always issuing multi-audience Token B | Widens where bearer tokens work | Prefer narrow single-audience tokens |
| Omitting `act` when actor audit is required | Loses visibility into which service actually acted | Delegation profile with clear provenance |
| Forwarding DPoP proofs to a different target URL | Proof does not match the new request | Generate fresh proof from target hop's sender key |
| Trusting client-supplied `X-Audience`/`X-Scope` | Header spoofing | Use claims from verified tokens or signed assertions |
| Treating exchange as revoking Token A | Token A may stay active | Define explicit revocation/linkage |
| Assuming revoking Token A instantly kills Token B | Output JWTs may live until `exp` | Revocation propagation, online checks, short TTLs |
| Caching Token B solely by user ID | Crosses actors/scopes/tenants/targets; stale rights | Key caches by verified context, expiry, and policy |
| Using OIDC ID tokens as API access tokens | Confuses token purpose and audience | Use only access tokens suited for the RS |
| Sending refresh tokens to downstream services | Leaks long-lived credentials | Refresh only at AS; use proper grants/exchange |
| Letting clients supply downstream URLs for gateway forwarding | SSRF and token leakage | Backend target registry/allowlist |
| Skipping owner/tenant checks after exchange | BOLA/IDOR persists | Enforce authorization at the service on actual resources |
| Accepting arbitrary token types from caller input | Cross-JWT confusion | Allowlist token profiles/types at AS/RS |

## 18. Production readiness checklist

1. **Resource naming:** Does every logical RS have a contracted audience, and do clients know which token to use without treating shared issuers as sufficient?
2. **Right flow:** Is user delegation truly required, or do `client_credentials`/resource indicators under existing grants fit better?
3. **RFC 8693:** Does the AS properly implement the grant type, request/response contract, token types, `subject_token`/`actor_token`, and error codes?
4. **Caller auth:** Does the token endpoint authenticate clients/services and verify registration, grant, and status rather than checking `client_id` alone?
5. **Source binding:** Does the AS verify issuer/signature/introspection, type, lifetime, source audience, and whether the caller may exchange that token?
6. **Target policy:** Are audiences/resources allowlisted and output scopes derived from grants and business mappings without privilege escalation?
7. **Delegation provenance:** Are subject/actor verified and audited cleanly, using `act` per profile and never trusting self-declared headers?
8. **Token output:** Are JWT/opaque outputs profile-compliant with accurate issuer, audience, scope, expiry, sender binding, and token type?
9. **Downstream validation:** Does each RS independently verify Token B or introspection, checking audience, scope, actor/tenant/owner, and resource state?
10. **Multiple hops:** Are wrong-audience Token Bs blocked from forwarding, and are actor chain depth, hop count, and scope mappings bounded?
11. **Transport:** Are HTTPS/mTLS enforced, identity headers stripped at gateways, credential redirects blocked, and DPoP proofs/mTLS bindings handled per hop?
12. **Refresh/OIDC:** Do refresh tokens go solely to the AS and ID tokens solely to RPs, never misused as API access tokens?
13. **Lifecycle:** Do output TTLs, source revocation, propagation, introspection/JWKS caches, and grant changes meet freshness targets?
14. **Storage/audit:** Are raw subject tokens and Token Bs kept out of logs, with strict secret/token access and safe correlation IDs?
15. **Failure modes:** Do AS outages, invalid targets, missing scopes, and wrong-audience tokens fail closed without falling back to the source token or bypassing auth?
16. **Testing:** Have unauthorized clients, forged subjects, wrong `aud`, scope escalation, ID token confusion, revoked sources, forged actors, replay, and cross-tenant calls been tested?

## Summary

**Cross-audience token exchange** lets a service holding a source token request a **new token targeted to another resource** under an authorization server's decision, commonly via **OAuth 2.0 Token Exchange (RFC 8693)**. A source token with `aud=orders-api` **never automatically becomes** a token valid for `inventory-api`. The AS must verify the exchanging client, the source token, delegation rights, target audience/resource, permitted scopes, and lifetime caps. The target resource server must still validate the output token and enforce resource authorization.

Distinguish token exchange from **Resource Indicators (RFC 8707)**, `client_credentials`, refresh token grants, and gateway internal assertions. Delegation must preserve **subject and actor** semantics where needed, preventing confused deputies and multi-hop escalation. Exchanging tokens confines audience, yet **never automatically revokes source tokens, stops bearer replay on its own, or replaces issuer/scope/tenant/owner checks, DPoP/mTLS, and full revocation lifecycles**.

**References:** RFC 8693 (OAuth 2.0 Token Exchange); RFC 8707 (Resource Indicators for OAuth 2.0); RFC 6749 (OAuth 2.0 Authorization Framework); RFC 6750 (Bearer Token Usage); RFC 7519 (JSON Web Token); RFC 8725 (JWT Best Current Practices); RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens); RFC 7662 (OAuth 2.0 Token Introspection); RFC 7009 (OAuth 2.0 Token Revocation); RFC 7636 (Proof Key for Code Exchange); RFC 8705 (OAuth 2.0 mTLS); RFC 9449 (DPoP); RFC 9700 (OAuth 2.0 Security Best Current Practice); OpenID Connect Core 1.0.
