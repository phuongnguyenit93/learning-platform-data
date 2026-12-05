# What Audience Means

> **Chapter:** Audience
> **Lesson:** What Audience Means
> **Context:** OAuth 2.0 using opaque access tokens; Resource Servers (RS) typically verify status and metadata using Token Introspection at the Authorization Server (AS).
> **Objective:** Understand that audience identifies which API/resource a token is issued for, distinguish it from scope, client ID, and subject; know how to issue, transmit, verify, and restrict tokens to the intended target.

## 1. Which question does audience answer?

A client is issued an access token to call the **Orders API**. If the client takes that same access token and sends it to the **Payments API**, should the Payments API accept it? **No**, if the token was only issued for the Orders API.

**Audience** is the set of intended recipients of an access token, typically the **Resource Server or protected resource** where the token is allowed to be used. Audience answers the question:

> **“At which API or resource was this access token issued to be presented?”**

For example:

```text
Orders API audience:   https://api.example.com/orders
Payments API audience: https://api.example.com/payments

Token A: aud = Orders API, scope = orders:read
Token B: aud = Payments API, scope = payments:create
```

Token A must not be used at the Payments API, even if it has not expired and the Authorization Server indicates it is active. Token B is also not a credential for reading orders at the Orders API.

**Audience is only a condition on the intended recipient, not a license to access every function of that target.** The RS must still check token status, expiration, scope, security bindings, and permissions on the specific object.

## 2. Why is audience a security boundary?

A stolen bearer access token can be replayed by someone else if there is no sender constraint. If a token is accepted by APIs simply because `active: true`, a token leaked at a less sensitive API could be abused at a more sensitive API.

Audience limits **where a credential can be accepted**:

- A token for Orders is only used at Orders, and does not implicitly carry over to Payments.
- A token meant for a staging/test environment should not be usable at a production API if the two environments have separate audiences.
- A token meant for a reporting service should not be usable to call an admin service merely because it has a similar `read` scope.
- When a service acts as an intermediary calling another service, it must not automatically forward a wrong-audience token downstream.

If the RS **does not check audience**, *cross-resource token misuse* or *token substitution* bugs can occur: a token valid for resource A is mistakenly accepted at B.

Audience helps narrow the blast radius but **does not prevent token theft**, does not individually authenticate the presenter of a bearer token, and does not replace scope/tenant/owner checks.

## 3. Role of audience in the OAuth 2.0 flow

Four components need to be distinguished:

| Component | Example | Responsibility |
| --- | --- | --- |
| **Client** | `storefront-web` | Requests a token under a valid grant, sends the token to the right API |
| **Authorization Server** | `https://auth.example.com` | Decides which resources a client/grant may receive a token for |
| **Resource Server** | Orders API, Payments API | Verifies the token was issued for **itself** |
| **Resource Owner / subject** | `customer-42` | The subject represented by the token in certain grants |

```mermaid
flowchart LR
    C[Client storefront-web] -->|Xin token cho Orders| AS[Authorization Server]
    AS -->|Token T: audience Orders| C
    C -->|Bearer T| O[Orders API]
    C -.->|Bearer T: sai đích| P[Payments API]
    O -->|Introspection T| AS
    P -->|Introspection T nếu nhận| AS
```

The AS selects the audience based on the **client, grant, requested resource, and policy**. The RS uses the audience from a trusted source to compare against the audience it accepts. The client cannot change the audience by sending the token string to a different URL.

## 4. How does audience differ from scope?

These are two separate dimensions of authorization:

- **Audience:** **where** can the token be used?
- **Scope:** **what** is the token authorized to do?

| Attribute | Audience | Scope |
| --- | --- | --- |
| Core question | Which RS/resource is the token for? | Which types of actions is the token granted? |
| Example | `https://api.example.com/orders` | `orders:read` |
| Deciding party | AS based on resource/grant/policy | AS based on grant/policy |
| Consuming party | RS matches its own ID | RS checks against endpoint and action |
| Condition mismatch | Token is invalid for the current RS | Token is valid for the RS but lacks permission scope |
| Replaces ACL? | No | No |

For example, a token has:

```json
{
  "aud": ["https://api.example.com/orders"],
  "scope": "orders:read"
}
```

The token can be used to **request reading an order** at the Orders API, but cannot be used to create orders (`orders:write`) or make payments at the Payments API. Even a read operation is denied if the user lacks permission on the specific order.

For example, the `read` scope of Orders and `read` of Payments **do not automatically have the same meaning**. Audience helps the RS avoid treating a scope from another context as authorization for its own API.

## 5. Audience differs from `client_id`, `sub`, and `iss`

An illustrative introspection response:

```json
{
  "active": true,
  "client_id": "storefront-web",
  "sub": "customer-42",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "scope": "orders:read",
  "exp": 1893495600
}
```

| Field | Answers the question | Example |
| --- | --- | --- |
| `client_id` | **Which OAuth client requested the token**? | `storefront-web` |
| `sub` | **Which subject** does the token represent? | `customer-42` |
| **`aud`** | **Which resource/RS** is the token intended for? | Orders API |
| `iss` | **Which AS/issuer** issued the token? | `https://auth.example.com` |
| `scope` | **Which permission scopes** does the token have? | `orders:read` |
| `exp` | **When does the token expire**? | Unix timestamp |

One client can request two tokens: one for Orders and one for Payments. The two tokens have the same `client_id` but different `aud`. Two users logging in through the same application can also have the same `client_id` but different `sub`.

For `client_credentials`, the token usually represents a **workload** rather than an end user; `sub` may be absent or have a dedicated meaning. Even so, audience still identifies the **target service** rather than the client identity.

## 6. Is audience contained in the opaque token string?

With an **opaque reference token**, the string the client receives is usually a random handle:

```text
access_token = "Qq8m1...aT5w"   // Chỉ minh họa
```

Target recipient information resides in state/metadata managed by the AS, for example:

```json
{
  "token_lookup_key": "<HMAC-of-raw-token>",
  "client_id": "storefront-web",
  "subject_id": "customer-42",
  "audiences": ["https://api.example.com/orders"],
  "scopes": ["orders:read"],
  "expires_at": 1893495600,
  "revoked_at": null
}
```

This is an **illustrative logical schema**, not an RFC storage requirement. The AS may use a relational database, a key-value store, or another architecture.

An opaque token **does not need to contain readable claims**. The RS must not infer the audience from a prefix, length, or characters of the token. To verify, the RS typically queries the AS via **Token Introspection per RFC 7662**.

**Opaque does not mean there is no audience.** Audience is a fact about the token's grant; the fact that it does not appear in the secret string only changes **how the information is retrieved**, not its semantics.

## 7. Three standards related to audience

### RFC 8707 – Resource Indicators for OAuth 2.0

[RFC 8707](https://www.rfc-editor.org/rfc/rfc8707.html) describes the **`resource`** parameter for a client to propose the resource where the access token will be used, in supported flows. The AS evaluates this proposal against client registration, grant, and policy before issuing a target-scoped token.

### RFC 7662 – OAuth 2.0 Token Introspection

[RFC 7662, section 2.2](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2) defines **`aud`** metadata as a string or list of strings for the token's audience. **`aud` is an optional field**; only `active` is a required field of an introspection response.

### RFC 7519 – JSON Web Token

[RFC 7519, section 4.1.3](https://www.rfc-editor.org/rfc/rfc7519.html#section-4.1.3) specifies the **`aud`** claim for JWTs; the party processing the JWT must identify itself as an accepted audience, otherwise the JWT must be rejected.

| Field | Where does it appear? | Meaning |
| --- | --- | --- |
| `resource` | OAuth request per RFC 8707 | Client proposes the target protected resource |
| `aud` in introspection | AS metadata returned to RS per RFC 7662 | Audience of the token being inspected |
| `aud` in JWT | Token claim per RFC 7519 | Intended recipient of the JWT, to be checked after signature verification |

`resource` and `aud` are related in purpose but **are not the same parameter**. The AS must validate the requested resource and decide the token's audience, rather than copying every value the client sends.

## 8. How does the Authorization Server issue an audience-scoped token?

A typical issuance flow:

1. Receive a token request under a valid grant and authenticate the client when required.
2. Determine the requested resource or the configured default resource.
3. Check whether the client/grant is authorized for that resource.
4. Determine allowed scopes **within the resource context**; avoid granting scopes that do not belong to the resource.
5. Choose lifetime, token type, and security bindings.
6. Generate an opaque secret with sufficient entropy; store metadata including audience and status.
7. Return the token **only after persisting state successfully**.

Example request with `client_credentials` and Resource Indicator, using hypothetical URLs:

```http
POST /oauth/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-client-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=orders%3Aread&resource=https%3A%2F%2Fapi.example.com%2Forders
```

The AS should only issue a token when `orders:read` at the Orders resource is allowed for the client and grant. If the target resource is not supported/approved, RFC 8707 provides the `invalid_target` error suited for cases where a token cannot be issued for the requested resource.

Example token endpoint response:

```json
{
  "access_token": "<random-opaque-token>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read"
}
```

The token endpoint **is not required** to return `aud` as a standard field in the response in this example. The actual recipient is managed by the AS and verified by the RS through trusted metadata.

### When the client does not send `resource`

An AS that does not implement RFC 8707 may use a default audience or custom rules per client/grant. This default must be clearly documented; **a token lacking a resource indicator should not be treated as usable at every API**.

## 9. Must an audience identifier be an endpoint URL?

**No.** Audience is a **logical identifier of the recipient**, not necessarily matching the full request URL.

For example, a Resource Server is configured with:

```text
Audience (logic):  https://api.example.com/orders

Các endpoint:
  GET  /orders/123
  POST /orders
  GET  /orders/123/items
```

All three endpoints can belong to the same protected resource. The RS verifies the audience **against the exact configured ID** rather than comparing the token against each endpoint URL.

When using RFC 8707, `resource` is expressed as an **absolute URI** per the standard's conditions. This identifier URI can be translated by the AS into a consistent audience ID in internal contracts. What matters is that both sides **agree on which value identifies the same resource**.

Example of three values:

```text
orders-api
https://api.example.com/orders
https://orders.internal.example.com
```

They are not automatically synonymous. The design team must define the canonical audience issued by the AS and matched by the RS. Do not vary the audience by individual pod/replica hostname without a compatibility plan.

### Why not match by prefix?

```text
Audience hợp lệ: https://api.example.com/orders
Giá trị khác:    https://api.example.com/orders-admin
```

If the RS checks “starts with `https://api.example.com/orders`”, both values may be treated as the same audience. That is an identification bug. Audience checking should be an **exact match on the full agreed string**, not a substring/prefix check or checking whether a name contains `orders`.

## 10. How does introspection return audience?

Opaque tokens are typically verified by the RS via RFC 7662:

```http
POST /oauth/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<opaque-access-token>&token_type_hint=access_token
```

The AS authenticates the introspection caller, checks token status, and applies metadata disclosure policy. For an active token, the response might be:

```json
{
  "active": true,
  "client_id": "storefront-web",
  "sub": "customer-42",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "iat": 1893492000,
  "exp": 1893495600
}
```

If the token is not active, the AS may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

**HTTP 200 from introspection only means the lookup request was processed**, not that the access token is valid. The `active` field indicates the token's status.

The AS may proactively **withhold status/metadata from an unauthorized RS**, for instance returning `active: false` per policy. However, the RS must still check `aud` itself when provided: **being allowed to ask about a token** and **being allowed to use a token** are two different permissions.

## 11. `aud` can be a string or a list

RFC 7662 allows representing audience as a string:

```json
{
  "active": true,
  "aud": "https://api.example.com/orders"
}
```

Or a list of strings:

```json
{
  "active": true,
  "aud": [
    "https://api.example.com/orders",
    "https://api.example.com/reports"
  ]
}
```

The RS's condition is that **its own audience appears exactly** in this set. Do not check like this:

```javascript
// SAI: so khớp chuỗi con có thể gây sai audience.
const accepted = JSON.stringify(info.aud).includes("orders");
```

A more suitable check function:

```javascript
function audienceMatches(aud, expectedAudience) {
  if (typeof aud === "string") return aud === expectedAudience;

  if (Array.isArray(aud)) {
    return aud.length > 0 &&
      aud.every(value => typeof value === "string") &&
      aud.includes(expectedAudience);
  }

  return false;
}
```

If `aud` is missing, a number, a JSON object, or a list containing elements of the wrong type, the RS cannot confirm the token is intended for it. **`aud` is OPTIONAL per RFC 7662**, but an RS that requires audience checking must have an **AS–RS contract** providing sufficient metadata and **fail closed** when the contract is not met.

## 12. Checking audience at the Resource Server: which steps are sufficient?

When an opaque token arrives at the Orders API, the RS needs to evaluate these layers:

1. The token is presented properly (typically `Authorization: Bearer` over HTTPS).
2. Introspection from the **configured AS** succeeds; `active` is strictly boolean `true`.
3. Issuer, audience, expiry, and not-before metadata match the contract.
4. `aud` contains the Orders API audience; if not, reject.
5. Scope is sufficient for the endpoint, such as `orders:read`.
6. If a sender-constrained token is used, DPoP/mTLS proof matches the request.
7. The subject has permission on the specific order, tenant, and business state.

```mermaid
flowchart TD
    A[RS nhận Bearer token] --> B[Tra introspection hoặc cache hợp lệ]
    B --> C{Kết quả có đáng tin?}
    C -->|Không| D[Từ chối do lỗi xác minh]
    C -->|Có| E{active là true?}
    E -->|Không| F[401 invalid_token]
    E -->|Có| G{aud chứa ID RS?}
    G -->|Không| F
    G -->|Có| H{Issuer, thời hạn và binding đúng?}
    H -->|Không| F
    H -->|Có| I{Scope đủ?}
    I -->|Không| J[403 insufficient_scope]
    I -->|Có| K{Quyền đối tượng đủ?}
    K -->|Không| L[403 hoặc 404]
    K -->|Có| M[Cho phép xử lý]
```

A token with the right audience but insufficient `scope` will be rejected; a token with sufficient scope but the wrong audience will also be rejected. **No step permits skipping the audience check merely because the introspection result is active.**

## 13. Orders API audience verification pseudocode

The following JavaScript example describes decision logic **after** the introspection response has been received from a trusted AS. This is not full production HTTP middleware.

```javascript
const TRUSTED_ISSUER = "https://auth.example.com";
const ORDERS_AUDIENCE = "https://api.example.com/orders";

function isAcceptedAudience(aud) {
  if (typeof aud === "string") return aud === ORDERS_AUDIENCE;
  if (!Array.isArray(aud) || aud.length === 0) return false;
  return aud.every(x => typeof x === "string") &&
         aud.includes(ORDERS_AUDIENCE);
}

function validateOrdersReadAccess(info, nowSeconds) {
  if (!info || info.active !== true) {
    return { allow: false, status: 401, code: "invalid_token" };
  }

  const hasNbf = Object.prototype.hasOwnProperty.call(info, "nbf");
  const validContext =
    info.iss === TRUSTED_ISSUER &&
    isAcceptedAudience(info.aud) &&
    Number.isSafeInteger(info.exp) &&
    nowSeconds < info.exp &&
    (!hasNbf || (
      Number.isSafeInteger(info.nbf) && nowSeconds >= info.nbf
    ));

  if (!validContext) {
    return { allow: false, status: 401, code: "invalid_token" };
  }

  // Trong ví dụ này scope là trường bắt buộc theo hợp đồng AS–RS.
  if (typeof info.scope !== "string") {
    return {
      allow: false,
      status: 503,
      code: "introspection_contract_error"
    };
  }

  const scopes = new Set(info.scope.split(/\s+/).filter(Boolean));
  if (!scopes.has("orders:read")) {
    return { allow: false, status: 403, code: "insufficient_scope" };
  }

  // Chưa cho truy cập tài nguyên: handler còn kiểm owner/tenant/ACL.
  return { allow: true, subject: info.sub ?? null };
}
```

Limitations to keep in mind:

- `iss`, `aud`, `exp`, and `scope` are metadata required by the **Orders API in the example**, not all fields are mandatory under RFC 7662.
- If `active: false`, reject. If introspection times out, returns HTTP 5xx, AS returns HTTP 401 due to wrong RS credentials, or JSON is malformed, **do not** pass it into the function as a verified response; the adapter must fail closed and distinguish infrastructure errors.
- Wrong audience usually leads to `401 invalid_token`; valid token missing scope is usually `403 insufficient_scope`. Specific HTTP codes must match the API contract.
- If mTLS/DPoP is used, the RS also verifies proof of the token presenter; the example only checks metadata.
- Do not read audience from `X-Token-Audience` or query parameters sent by the client.

## 14. Can one token be used for multiple Resource Servers?

Yes, if the AS **intentionally** issues a multi-audience token and the RSs are designed to accept it. However, single-audience tokens usually limit risk more clearly.

| Design | Advantages | Trade-offs |
| --- | --- | --- |
| **One token per RS** | Easy to understand, limits exposure blast radius, clear policy enforcement | Needs separate tokens for other APIs |
| One token for several mutually trusted RSs | Avoids requesting multiple tokens | Credential can be presented at multiple APIs |
| Token for a shared gateway | Centralizes verification at ingress | Backends must authenticate the gateway and enforce per-route authorization |
| Token exchange for downstream | Each hop uses a properly targeted token, can downscope | Requires supporting grant/policy and protocol |

RFC 8707 may allow specifying multiple protected resources in some flows. **The AS is not required to accept every combination of resources requested by the client.** Issuing a token for multiple RSs requires evaluating scope–resource relationships, trust zones, and impact if the token is compromised.

For example, sharing the `read` scope name across Orders and Payments does not mean a multi-audience token with `read` is sufficiently unambiguous about permissions; unambiguous scopes must be defined or tokens separated per resource.

## 15. Audience in API Gateway and microservice architectures

A client calls a gateway, the gateway routes to the Orders API, and the Orders API in turn needs to call the Payments API:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as API Gateway
    participant O as Orders API
    participant AS as Authorization Server
    participant P as Payments API

    C->>G: Token T dành cho Orders
    G->>AS: Introspect T và kiểm tuyến
    AS-->>G: active=true, aud=Orders
    G->>O: Request/principal qua kênh tin cậy
    O->>AS: Xin token cho Payments theo grant hợp lệ
    AS-->>O: Token U có aud=Payments
    O->>P: Trình Token U
    P->>AS: Introspect U
    AS-->>P: active=true, aud=Payments
    P-->>O: Kết quả theo scope/quyền Payments
    O-->>G: Kết quả Orders
    G-->>C: HTTP response
```

This is an **illustrative model**: the Orders API is not allowed to request a Payments token merely because it is an intermediary. The AS must check grants and policies; in suitable systems, **[RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693.html)** can be used to obtain a token with a new audience/resource.

Additional safeguards needed:

- The gateway does not trust `X-User-Id`, `X-Scope` headers sent by the client; it must strip/overwrite them and use an authenticated internal channel.
- Backends must not expose an alternate route that bypasses gateway verification.
- Downstream services must not receive wrong-audience tokens merely because the token travels over an internal network.
- A gateway acting as a **shared audience** still needs route policies and per-backend authorization; do not assume access to every service behind the gateway.

## 16. Comparing audience in opaque tokens and JWTs

Audience has the same meaning of “intended recipient”, but the way the RS obtains and verifies it differs:

| Aspect | Opaque reference access token | JWT access token |
| --- | --- | --- |
| String format | Secret handle, does not need readable claims | Claims inside structured token payload |
| Obtaining audience | Metadata from AS via trusted introspection/lookup | `aud` claim after verifying signature and claims |
| Local signature | Usually not applicable to random handles | RS must verify signature, algorithm, and key |
| Early revocation | AS manages state; RS sees via introspection/cache | Needs extra mechanism if only verifying signature |
| Wrong audience | RS rejects | RS rejects |
| Common mistake | Checking only `active` and forgetting `aud` | Checking only signature and forgetting `aud` |

A JWT with a valid signature **does not mean the token is intended for every API**. Similarly, `active: true` from introspection **does not mean the token may be used at the current RS**. Audience is a mandatory check under the security contract of systems that need to restrict recipients.

JWTs can still be introspected; opaque tokens do not necessarily use a single specific database schema either. Token format and state-checking design are two related but distinct choices.

## 17. Audience and revocation/caching

An RS can cache introspection responses to reduce calls to the AS. The cache typically holds `active`, `aud`, `scope`, `exp`, and necessary metadata.

For example:

```text
10:00  RS introspect token T: active=true, aud=Orders.
10:02  AS thu hồi T.
10:03  RS còn cache active=true -> có thể vẫn xem token active.
10:05  Cache hết TTL hoặc được invalidated -> active=false.
```

**Audience and revocation are two independent conditions**. If a token has the Payments audience, the Orders API must reject it even when cached as `active: true`. If a token has the Orders audience but has been revoked, Orders must also reject it once the updated status is observed.

Practical considerations:

- Cache tokens under a secure key, such as an HMAC fingerprint; do not log raw bearer tokens.
- Distinguish issuer/RS or query context when metadata is restricted by the AS per caller.
- Check audience on **every request** from trusted metadata; do not cache a single global `authorized=true` flag for all endpoints.
- TTL must not exceed `exp` and must stay within the committed revocation lag bound.
- Cache invalidation reduces latency, but must have a finite TTL in case events are lost.
- If the AS fails and the cache has expired, the RS must not skip audience verification or allow blindly.

## 18. When audience is missing or wrong: what error to return?

Per RFC 7662, `aud` is **optional**. For an RS that requires audience protection, missing this field is a **missing fact under the deployment contract**, not a default meaning the token is for every RS.

| Situation | Nature | Appropriate handling |
| --- | --- | --- |
| Token `active: false` | Token is inactive or AS withholds disclosure | Reject, typically `401 invalid_token` |
| Token active, `aud` contains RS ID | Audience matches | Proceed to check scope/expiry/ACL |
| Token active, `aud` only contains another API | Token is not intended for the RS | Typically `401 invalid_token` |
| Token active, `aud` missing but RS requires it | Missing metadata per contract | Fail closed, alert integration error; status code per API |
| `aud` has wrong type | Insufficient trusted metadata | Reject and log schema error |
| Introspection HTTP `401` due to wrong RS credential | RS not authenticated by AS | Infrastructure/config error, do not assert client token is wrong |
| AS timeout/TLS error/`5xx` | Token status unknown | Fail closed; may use **unexpired** cache if policy allows |
| Token has right audience but lacks scope | Valid token lacking permission | Typically `403 insufficient_scope` |

A verified wrong audience is grounds to reject the token at the RS. Missing metadata due to the AS failing the contract should be categorized separately so operations teams fix the integration rather than wrongly blaming the client.

HTTP errors/`WWW-Authenticate` should follow [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750.html) and the API contract. Do not expose internal details such as tokens, introspection credentials, secret audience configs, or another user's metadata.

## 19. Real-world example: Checkout using Orders and Payments

Suppose:

```text
Authorization Server: https://auth.example.com
OAuth Client:          checkout-web
Orders audience:       https://api.example.com/orders
Payments audience:     https://api.example.com/payments

Token T1:
  aud    = Orders
  scope  = orders:read orders:write

Token T2:
  aud    = Payments
  scope  = payments:create
```

| Request | Sent token | Audience | Result |
| --- | --- | --- | --- |
| `GET /orders/123` | T1 | Orders | May allow after owner check |
| `POST /orders` | T1 | Orders | May allow if `orders:write` is present |
| `POST /payments` | **T1** | **Wrong Payments** | **Reject** |
| `POST /payments` | T2 | Payments | May allow if `payments:create` is present |
| `GET /orders/123` | **T2** | **Wrong Orders** | **Reject** |
| `GET /orders/123` | Revoked T1 | Right Orders, but token inactive | Reject |
| `POST /payments` | Expired T2 | Right Payments, but expired | Reject |

If the SDK mistakenly sends T1 to Payments, audience checking prevents the Orders token from being accepted at the payments API. However, the Orders token was still accidentally sent to an unintended party — which is why the client should store/select tokens per resource from the start and never log credentials.

The Orders API must also verify `customer-42` has permission on order 123; Payments must check payment policies. **Right audience does not guarantee permission on the business object.**

## 20. Common audience mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Checking only `active`, skipping `aud` | Tokens for other APIs may be mistakenly accepted | RS checks its own audience |
| Confusing `client_id` with audience | Wrong role checked | Separate client and resource target |
| Treating scope as audience | Similar scopes on two APIs get confused | Check both |
| Letting client set audience via header | Untrusted data | Take only authenticated metadata from AS |
| AS issuing tokens for any `resource` the client proposes | Client requests wrong target permissions | Validate resource against client/grant/policy |
| Matching audience by prefix or substring | Lookalike URIs mistakenly accepted | Exact ID match |
| Using pod URL as audience | Deployment changes cause inconsistency | Use stable logical identifiers |
| Multi-audience by default | Increases blast radius of leaked credentials | Prefer per-protected-resource tokens |
| Forwarding Orders token to Payments | Wrong target token, easily breaches boundary | Request an appropriate downstream token |
| Allowing when `aud` is absent | Token is not proven to be for the RS | Fail closed per contract |
| Shared cache ignoring issuer/RS | Metadata from another context misused | Partition keys and query permissions |
| Forgetting ACL after right audience | Could read another tenant's objects | Check owner/tenant/ACL |

## 21. Integration test matrix

| Case | Expected outcome |
| --- | --- |
| Token right audience, active, sufficient scope | Proceed to business authorization check |
| Token active but different audience | Reject |
| Token right audience but insufficient scope | `403 insufficient_scope` if appropriate |
| Token right audience but expired | Reject |
| `aud` is a string matching exact ID | Accept type if contract supports it |
| `aud` is a string array containing ID | Accept type if contract supports it |
| `aud` array contains number/null/object | Reject malformed metadata type |
| `aud` missing when RS requires it | Fail closed |
| `aud` like `orders-admin`, RS expects `orders` | Do not falsely match |
| Multiple issuers issuing the same audience string | Trust only configured issuer |
| Client requests unauthorized resource | AS rejects, does not issue wrong-target token |
| Client omits `resource` | AS applies explicit default policy or rejects |
| Gateway forwards wrong-audience token to backend | Downstream rejects or uses new token |
| Introspection returns `active: false` | RS rejects even if `aud` looks right |
| Introspection HTTP `401` due to wrong RS credential | Report integration error, do not conclude client token is wrong |
| AS timeout, no valid cache | Fail closed |
| Token revoked while cache still active | Measure revocation lag window |
| Sender-constrained token with bad proof | Reject even with right audience |
| Another API with same-named scope | Do not accept wrong-audience token |
| Client sends fake `X-Audience` | RS ignores or gateway strips header |

Tests should include introspection response fixtures, simulated AS failures, and end-to-end tests through gateway/backend if present. Do not test only valid tokens: **requests sending well-formed tokens to the wrong target** are what prove audience protection works.

## 22. Production checklist

### Authorization Server

- [ ] Register/define protected resources and stable audience IDs.
- [ ] Validate client, grant, and resource before issuing a token.
- [ ] If using RFC 8707, handle `resource` and `invalid_target` properly.
- [ ] Do not default tokens without a resource to work across all APIs.
- [ ] Store audience with token metadata and return it per the introspection contract.
- [ ] Manage multi-audience deliberately; constrain scopes per resource.
- [ ] Protect token store, credentials, and metadata; never log raw tokens.

### Resource Server

- [ ] Configure the RS's own audience from a trusted source.
- [ ] Verify `active`, `iss`, `aud`, expiry, and scope per contract.
- [ ] Match audience exactly, never by prefix/substring.
- [ ] Reject when audience is wrong, missing, or unverifiable.
- [ ] Verify sender constraint and resource permissions when applicable.
- [ ] Do not accept audience from client-supplied headers/queries.
- [ ] Cache introspection with a finite TTL, never exceeding expiry.
- [ ] Distinguish inactive tokens from upstream errors; fail closed when evidence is lacking.

### Multi-service architecture

- [ ] Gateway and backends have clear authentication boundaries.
- [ ] Do not automatically forward tokens intended for RS A to RS B.
- [ ] Token exchange occurs only when grant and policy permit.
- [ ] Assess blast radius if a multi-audience token is compromised.
- [ ] Specifically test token substitution and audience mismatch.

## 23. Self-check questions

**1. What is an access token's audience?**

It is the set of Resource Servers/resources intended to receive the token. It answers **where** the token is used.

**2. How does audience differ from scope?**

Audience restricts the **recipient**; scope restricts the **types of operations**. Both must be checked.

**3. A token is active and has `orders:read`, but its audience is Payments. May the Orders API accept it?**

No. Scope does not replace audience.

**4. Does `client_id` determine the audience?**

No. Client ID identifies the application requesting the token; audience identifies the target RS.

**5. How does a Resource Server learn the audience of an opaque reference token?**

Typically via introspection metadata from a trusted AS or an equivalent lookup mechanism, not by reading the token string.

**6. Is `aud` required in every RFC 7662 response?**

No. But an RS requiring audience must have a clear metadata contract; when data is missing, it must not allow by default.

**7. Are `resource` in RFC 8707 and `aud` in introspection the same thing?**

No. `resource` is the resource indicator **requested during token issuance**; `aud` represents the **intended recipient of the issued token**.

**8. Can audience be checked with `startsWith`?**

It should not be. That could confuse `orders` and `orders-admin`. Use an exact match on the agreed ID.

**9. Why is a multi-audience token riskier than a single-audience token?**

Because the same bearer token can be presented at multiple RSs; if leaked, the scope of misuse can be broader.

**10. Orders needs to call Payments. Can it forward an Orders-audience access token?**

Not by default. A token with the Payments audience issued under an appropriate grant is required, possibly via token exchange when supported.

**11. Do the right audience and right scope allow reading every order?**

No. The Resource Server also checks owner, tenant, ACL, and business state.

**12. AS introspection times out, and the RS has no valid cache. Should the request pass because the token looks valid?**

No. It must **fail closed** when verification evidence is lacking.

## 24. References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): client, AS, RS, grant, token, and scope.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): the `resource` parameter and protected-resource-targeted access tokens.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): `aud` in introspection metadata.
- [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519.html): the `aud` claim and JWT recipient's obligation to verify audience.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068.html): JWT access token structure.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): Bearer token presentation and error responses.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693.html): exchanging tokens for downstream audience/resource.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): revoking tokens before expiry.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): modern OAuth security best practices.
- [RFC 8705 — Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html) and [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449.html): limiting stolen token usage via presenter binding.

> **Remember:** Audience specifies **which Resource Server/resource is allowed to receive an access token**. The AS issues tokens according to appropriate grants and resources; the RS verifies **its own** audience, even when introspection returns `active: true`. With opaque access tokens, audience typically resides in AS metadata rather than inside the bearer string. Audience checks must accompany scope, expiry, revocation, sender binding, and permissions on specific resources.
