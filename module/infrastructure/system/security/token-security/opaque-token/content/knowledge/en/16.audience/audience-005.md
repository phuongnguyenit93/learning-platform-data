# Tokens Used with the Wrong Audience

An OAuth 2.0 **access token can be valid yet invalid for the API receiving it**. That is the problem of **tokens used with the wrong audience**: a token was issued by the Authorization Server (AS) to access **Resource Server A**, yet is presented to **Resource Server B**. If B only checks whether “the token is active” and ignores the target resource, the system risks accepting a bearer credential outside its original authorization boundary.

In the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, we care especially about **opaque access tokens**: the value held by the client does not carry claims that can be read and verified directly. The Resource Server (RS) typically calls **token introspection (RFC 7662)** to retrieve status and metadata from the AS. To block tokens used with the wrong audience, the RS must have **trusted evidence that the token was issued for itself**, while also checking scope, expiration, revocation, and permissions on the resource. With JWT access tokens, the same issue appears at the step of verifying the `aud` claim, even though the technique for obtaining metadata differs.

> **Core rule:** `active: true` does not mean “usable at every API”; a matching `scope` cannot replace `audience` either. Without evidence of a matching audience, the protected API **denies access**.

## 1. Audience is a resource boundary, not an action permission

Suppose the system has three components:

| Component | Identifier | Function |
| --- | --- | --- |
| OAuth client | `sales-portal` | UI application serving employees |
| Resource Server A | `orders-api` | Manages orders |
| Resource Server B | `billing-api` | Manages invoices |

The AS issues token **T-orders** to `sales-portal` with internal metadata:

```json
{
  "client_id": "sales-portal",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1999999999
}
```

This is **illustrative AS-side metadata**, **not content the client can read from the opaque token**. If the client uses T-orders to call `GET /v1/orders/42`, RS `orders-api` can consider the request after verifying the token and permissions. If the client brings T-orders to `billing-api`, B must **reject** it, even if the token has not expired and the word `read` appears in the scope name.

| Condition | Question to answer | Example |
| --- | --- | --- |
| **Active/validity** | Is the token still recognized by the AS? | `active: true` |
| **Audience** | Is the token intended for this Resource Server? | `aud=orders-api` |
| **Scope** | Which types of actions is the token authorized for? | `orders.read` |
| **Subject/client** | Which subject and client does the token represent? | `sub=user-123`, `client_id=sales-portal` |
| **Business authorization** | Does the subject have permission on the specific order/tenant? | User is permitted to view order `42` |

In particular, **`client_id` is not audience**. A token issued by the AS *to client* `sales-portal` is not automatically usable at every API that client integrates with. In OpenID Connect, an **ID token** typically has the OIDC client as its audience; that is no reason for an API to accept an ID token as an access token.

## 2. Where does “wrong audience” happen in the OAuth 2.0 flow?

A common wrong-target scenario:

```mermaid
sequenceDiagram
    autonumber
    participant C as sales-portal
    participant AS as Authorization Server
    participant O as orders-api
    participant B as billing-api
    C->>AS: Xin access token cho orders-api
    AS-->>C: Opaque token T-orders
    C->>O: GET /orders/42, Bearer T-orders
    O->>AS: Introspect T-orders (caller=orders-api)
    AS-->>O: active=true, aud=orders-api, scope=orders.read
    O->>O: Audience đúng, kiểm tra scope/quyền
    O-->>C: Kết quả theo chính sách
    C->>B: GET /invoices/77, Bearer T-orders (SAI ĐÍCH)
    B->>AS: Introspect T-orders (caller=billing-api)
    AS-->>B: active=false hoặc metadata bị giới hạn
    B-->>C: 401, không cho sử dụng token sai audience
```

The diagram shows two ways the AS can behave on the billing side:

- If the AS **scopes introspection to the calling resource**, the AS can return `{"active": false}` for a token not intended for B, avoiding disclosing A's data.
- If the AS **returns trusted audience metadata** under an agreed disclosure contract, B can see `active: true`, `aud=orders-api` and must **detect the mismatch itself**.

Both models can satisfy the protection goal if implemented properly. **Do not assume every AS always returns `aud`**: in RFC 7662, `active` is the core field and many other metadata fields, including `aud`, are optional. The AS and RS need a consistent contract so B never treats an HTTP 200 introspection response as proof the token is intended for B.

## 3. Root causes: paths that deliver a token to the wrong API

| Situation | Why it happens | Consequence if RS skips audience check |
| --- | --- | --- |
| **Client picks the wrong token** | Application holds multiple access tokens and sends T-orders to billing | Credential reused outside granted scope |
| **Token forwarding across microservices** | Service A attaches the client's bearer token to a request to B | B receives a token meant only for A |
| **Incomplete gateway verification** | Gateway checks `active` but does not check target resource | Backend B falsely trusts “authenticated” outcome |
| **Overlapping scope names across APIs** | A and B both have `read` or `data.read` scopes | Scope gets treated as resource proof |
| **Multiple environments** | Staging token is sent to production API | Crosses environment boundary if issuer/audience aren't separated |
| **Misconfigured expected audience** | RS takes expected audience from caller-controlled HTTP `Host`/URL | Attacker influences the matching condition |
| **Shared cache lacking context** | A's introspection result is reused for B | B uses a decision valid only at A |
| **Confusing access token with ID token** | API trusts JWT with `aud=client_id` as an API access token | Token-type confusion |

The cause may be an **integration bug** or **deliberate *token substitution***. The RS should not rely on client intent: checking audience is a requirement at the **receiving side**.

## 4. Contract between Authorization Server and Resource Server

To detect tokens used with the wrong audience, the AS and RS must agree on how to represent the **target resource**:

| Contract item | Technical question to answer |
| --- | --- |
| **Audience identifier** | `orders-api`, URI `https://orders.example.test/`, or another registered ID? |
| **Trusted Issuer/AS** | Which ASs does the API accept tokens from, and via which endpoints? |
| **Introspection response** | Does the AS return `aud` as string/array, or filter wrong-resource tokens as `active: false`? |
| **Introspection caller identity** | Which identity must the RS use so the AS knows which resource it represents? |
| **Multi-audience tokens** | Supported? If so, what are the scopes and policies per API? |
| **Environment/version** | How are staging, production, API versions, and aliases separated or linked? |
| **Revocation/caching** | What is the acceptable revocation lag, cache TTL, and invalidation mechanism? |

When using URIs as audience, **do not blur identifiers** via hostname suffix matching, stripping paths, or arbitrarily removing trailing slashes. For example:

```text
Expected: https://orders.example.test/
Received: https://orders.example.test.attacker.test/
```

Those two values are **not equal**. Similarly, `orders-api` is not automatically equivalent to `orders-api-v2` or `orders-api-staging`. If aliases are needed, there must be an **explicit mapping in trusted configuration**, never inferred from client-supplied strings.

## 5. AS decides audience when issuing tokens

In OAuth 2.0, a client can request scopes; with **Resource Indicators (RFC 8707)**, a client can use the `resource` parameter to indicate the target resource **if the AS supports it**. Yet `resource` is a **proposal**, whereas the issued audience is the **result of AS policy**.

Example Client Credentials request (credentials are placeholders):

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <client-credential-placeholder>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders.read&resource=https%3A%2F%2Forders.example.test%2F
```

The AS must check:

1. The client is validly authenticated and allowed to use this grant.
2. The resource URI is recognized, within the AS's supported set, and permitted for the client to request.
3. Scope `orders.read` corresponds to the resource and is granted under client/grant policy.
4. The actual audience stored for the token is canonically mapped, e.g., `orders-api`.
5. Token lifetime and bindings match the risk; the opaque token is randomly generated and metadata is durably persisted.

The AS **must not issue an arbitrary audience** simply because the request contains a URI. If a client requests a token for an unauthorized resource, the AS must reject according to policy/protocol errors, such as `invalid_target` when applying RFC 8707.

A successful token response may look like:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_demo_TOrders7",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read"
}
```

The token in the example is not a real credential. An OAuth 2.0 token response **is not required to contain an `aud` field**; the AS must still bind audience in internal metadata or token representation. Clients must not conclude “no `aud` in the response means the token works at every API”.

## 6. Clients cannot “edit the audience” of an opaque token

A genuine opaque bearer token is a securely generated secret value that the client cannot modify to change permissions. Example AS record:

```json
{
  "lookup_key": "hmac_fingerprint_example",
  "client_id": "sales-portal",
  "subject": "user-123",
  "audiences": ["orders-api"],
  "scopes": ["orders.read"],
  "expires_at": "2026-12-05T10:15:00Z",
  "revoked_at": null,
  "state": "active"
}
```

This is an **internal record**, not a payload decoded from the token. `lookup_key` can be a fingerprint/HMAC for the AS to look up the token without storing the raw bearer secret; `audiences` and `scopes` are not inside the raw string.

| What the client tries | Security outcome |
| --- | --- |
| Change a few characters of T-orders to look like `billing` | Does not change permissions; normally the AS does not recognize the new token |
| Send `X-Audience: billing-api` | Merely a client-declared header, **does not alter granted metadata** |
| Add `scope=invoices.read` to API query/body | Does not give the token new scopes |
| Send token T-orders to billing-api | Billing must reject when matching audience evidence is absent |
| Request a new access token for billing-api under a valid grant | AS may issue a new token **if authorized** |

Do not let clients, untrusted gateways, or backends rely on the HTTP request body to **override the AS-issued audience**. When changing resources is needed, a new authorization decision from the AS or an authorized mechanism is required.

## 7. Audience verification flow at the Resource Server

With opaque tokens, the RS typically does:

```mermaid
flowchart TD
    A["Nhận HTTPS request + Bearer access token"] --> B{"Credential đúng cú pháp và được hỗ trợ?"}
    B -- "Không" --> X["Từ chối request"]
    B -- "Có" --> C["Introspection đã xác thực / cache tin cậy còn TTL"]
    C --> D{"Xác minh được trạng thái token?"}
    D -- "AS unavailable, không có cache" --> U["Không cấp quyền; lỗi phụ thuộc"]
    D -- "active=false" --> E["401 invalid_token"]
    D -- "active=true" --> F{"Có bằng chứng audience phù hợp?"}
    F -- "Không" --> E
    F -- "Có" --> G{"Scope cần thiết có đủ?"}
    G -- "Không" --> H["403 insufficient_scope"]
    G -- "Có" --> I{"Chủ thể có quyền trên tài nguyên/tenant?"}
    I -- "Không" --> J["403 hoặc 404 theo chính sách"]
    I -- "Có" --> K["Xử lý request"]
```

**Order and trust boundary:**

1. Extract **one** bearer credential per accepted HTTP rules; do not accept tokens from multiple ambiguous sources.
2. Obtain introspection results from the **right trusted AS**, authenticating channel and RS identity, or use a verified unexpired cache entry.
3. Verify `active: true` (actual Boolean), expiry, and sender/token-type bindings if the system enforces them.
4. Check audience **at the RS handling the request**, using an expected audience from **server-side configuration**, not from `Host`, self-declared headers, query strings, or request bodies.
5. Read trusted `scope` and check per method/route/operation, then check ownership/tenant/business permissions.
6. Return appropriate errors without leaking raw tokens or the audiences of tokens belonging to other resources.

If a gateway checks on behalf of the backend, the **trust boundary** must be protected: backends must not allow clients to call them directly bypassing the gateway; headers asserting verified identity/scope/audience must be overwritten by the gateway and sent over an authenticated channel. Services receiving Bearer tokens directly still need to verify audience.

## 8. When introspection returns `active: true` but a different audience

For example, the client sends:

```http
GET /v1/invoices/77 HTTP/1.1
Host: billing.example.test
Authorization: Bearer opq_demo_TOrders7
```

RS `billing-api` can introspect:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <rs-credential-placeholder>
Content-Type: application/x-www-form-urlencoded

token=opq_demo_TOrders7&token_type_hint=access_token
```

This is only a syntax example; the AS must authenticate the caller and not let arbitrary RSs probe another party's tokens. If the AS returns metadata per contract to B:

```json
{
  "active": true,
  "aud": "orders-api",
  "scope": "orders.read",
  "client_id": "sales-portal",
  "exp": 1999999999
}
```

B must reject because its expected audience is `billing-api`. There is no “scopes look similar so allow” step; `orders.read` also does not permit reading invoices. If the AS applies caller filtering and only returns:

```json
{"active": false}
```

B also rejects, **without needing to know the actual audience**. RFC 7662 allows the AS to restrict introspection info based on caller authorization; an `active: false` response prevents others from probing why a token is inactive.

**Important:** HTTP `200` from the introspection endpoint only means the introspection request was processed; it does not mean the access token is valid for this API. The RS must check the **response body** and resource context.

## 9. Checking string/array audience: sample code with explicit boundaries

In metadata provided via introspection, `aud` can be **a string** or **a list of strings**. If the RS has a contract requiring audience, missing, empty, wrong-type, or mismatched values must be rejected.

The Python code below illustrates only the audience check once metadata **has come from an authenticated AS**:

```python
from typing import Any


def normalize_audience_claim(value: Any) -> frozenset[str] | None:
    """Chỉ chuyển kiểu JSON hợp lệ thành tập audience; không đổi chuỗi."""
    if isinstance(value, str):
        return frozenset({value}) if value else None

    if isinstance(value, list):
        if not value or any(not isinstance(x, str) or not x for x in value):
            return None
        return frozenset(value)

    return None


def audience_matches_verified_metadata(
    metadata: dict[str, Any],
    expected_audience: str,
) -> bool:
    # metadata phải đến từ adapter introspection được bảo vệ.
    if metadata.get("active") is not True:
        return False
    if not isinstance(expected_audience, str) or not expected_audience:
        return False

    audiences = normalize_audience_claim(metadata.get("aud"))
    if audiences is None:
        return False
    return expected_audience in audiences


orders_token = {
    "active": True,
    "aud": "orders-api",
    "scope": "orders.read",
}

assert audience_matches_verified_metadata(orders_token, "orders-api")
assert not audience_matches_verified_metadata(orders_token, "billing-api")
assert not audience_matches_verified_metadata(
    {"active": True, "scope": "orders.read"}, "orders-api"
)
```

The function does not authenticate the token and **does not itself grant access**: it has not checked `exp`, issuer, cache TTL, scope, subject, tenant, credential binding, or object permissions. In a real implementation, metadata must come from a trusted adapter and pass schema validation; `expected_audience` is a **trusted constant configuration** of the RS, not a client-controlled parameter.

**Do not use** substring matching:

```python
# SAI: "orders-api" in "orders-api-staging" cho True.
if expected_audience in metadata["aud"]:
    allow_request()
```

A string `aud` field must be compared for the **entire value**, while an array must match **element-by-element**. URL normalization or case-folding is only acceptable with trusted mapping rules pre-designed by AS/RS.

## 10. Do not equate wrong audience with insufficient scope

| Situation at `orders-api` | Active? | Audience | Scope | Result |
| --- | --- | --- | --- | --- |
| T-orders has `orders.read` | Yes | Right | Sufficient | Proceed to check resource permissions |
| Token for `billing-api`, has `orders.read` | Yes | **Wrong** | Looks “sufficient” by name | **Reject wrong-audience token** |
| T-orders only has `orders.write`, GET request | Yes | Right | **Missing `orders.read`** | `403 insufficient_scope` per policy |
| T-orders is revoked | No | May be right | May still show old value | `401 invalid_token` |
| T-orders has right scope, user not in tenant | Yes | Right | Sufficient | Reject at business authorization layer |

**Audience** protects *where the token can be used*. **Scope** limits *granted actions*. **Object permission checks** determine *whether the user/client may act on the specific record*. Skipping any layer can widen access.

Rules per HTTP method/route must be explicit. For example, `GET /orders/42` needs `orders.read`, `POST /orders` needs `orders.write`; OAuth does not assume `orders.write` implies `orders.read`. When an RS accepts both JWT and opaque tokens, **audience/scope/permission policies must stay consistent**, differing only in how metadata is fetched and verified.

## 11. Using a wrong-audience token in a microservice chain

A common anti-pattern: a gateway receives a token intended for `orders-api`, `orders-api` needs to call `billing-api`, so it forwards the **client's exact bearer token**.

```text
Client --[T-orders, aud=orders-api]--> orders-api
orders-api --[T-orders, aud=orders-api]--> billing-api   # SAI ĐÍCH
```

Just because both services belong to the same organization does not mean tokens are implicitly shared. Any service receiving an unexpired bearer token can replay it at its granted audiences; uncontrolled forwarding increases credential exposure.

### Mitigation: obtain a new token with the right audience

If the AS supports **OAuth 2.0 Token Exchange (RFC 8693)** and policy allows, `orders-api` can request a new token for `billing-api`. The AS must authenticate the exchanging party, verify authorization context, source token, forwarding rights, and **target resource**.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as orders-api
    participant AS as Authorization Server
    participant B as billing-api
    C->>A: Bearer T-orders (aud=orders-api)
    A->>A: Xác minh token và quyền ban đầu
    A->>AS: Token exchange đã xác thực, xin aud=billing-api
    AS->>AS: Kiểm tra delegation, client, grant, scope, resource
    AS-->>A: T-billing mới, aud=billing-api
    A->>B: Bearer T-billing
    B->>AS: Introspect T-billing (khi dùng opaque token)
    AS-->>B: active=true, aud=billing-api, scope phù hợp
    B->>B: Kiểm tra scope và quyền hóa đơn
    B-->>A: Kết quả
    A-->>C: Kết quả được phép
```

Token exchange **is not automatically permitted**; the AS may reject if the delegation chain does not allow A to call B on the client's behalf. Alternatives are for the client/backend to request separate narrow-audience tokens, or use the service's own credentials per policy. **Never change audience by modifying raw opaque tokens** or editing `aud` in a JWT and signing with an unauthorized key.

## 12. Multi-audience tokens: an exception requiring intent

An access token can be intentionally issued by the AS for multiple RSs when the system and token profile permit, e.g.:

```json
{
  "active": true,
  "aud": ["orders-api", "reporting-api"],
  "scope": "orders.read reports.read"
}
```

Then both `orders-api` and `reporting-api` can **pass the audience step**, yet each API must still check the scopes it understands and enforce data authorization. The token cannot be used at `billing-api` if B is not in the audience set.

Trade-offs:

- **Wider blast radius:** if a bearer token leaks at one resource, the holder can try presenting it at another resource in the same audience.
- **Scopes can be misunderstood:** two APIs do not necessarily share the same scope dictionary, especially generic names like `read`.
- **Shared revocation:** when one token is used across multiple resources, revocation and cache invalidation must be consistent across all RSs.
- **Trust boundaries:** never issue multi-audience tokens across APIs with different trust levels merely to reduce token requests.

**Architectural recommendation:** consider **narrow-audience tokens dedicated per RS** when data protection requirements or service boundaries differ. Multi-audience should only be used when the AS and every RS have agreed in detail on scopes, verification, and risk.

## 13. Wrong audience with JWTs: same goal, different verification locus

With JWT access tokens, the `aud` claim resides inside the structured token. The RS must **verify signature, issuer, algorithm, token type/profile, and expiration** before trusting `aud`. Decoding the base64url payload and reading `aud` **is not verification**.

| Aspect | Opaque token | JWT access token |
| --- | --- | --- |
| Trusted source of audience | AS introspection / protected verification source | `aud` claim after verifying signature and trust conditions |
| RS reads audience from raw token? | Usually no | Can read, but only trust after verification |
| Can AS report post-issuance revocation? | Can return `active: false`; RS still bound by cache limits | Valid signature does not reflect revocation; needs another mechanism for early revocation |
| How wrong-audience tokens are rejected | No evidence token is for RS → reject | `aud` mismatches RS config → reject |
| Can scope/record permissions be skipped if audience matches? | No | No |

For JWT access tokens per **RFC 9068**, the RS must verify the token according to the applicable profile and prevent confusing **ID tokens** or JWTs for other APIs. A three-part JWT does not prove it is a valid access token; ordinarily signed JWTs are also **not payload-encrypted for confidentiality**.

## 14. Introspection caching can mask audience errors

An RS can cache introspection metadata to reduce latency, yet context-less caching can cause an API to mistakenly accept a token.

**Wrong example:** `orders-api` introspected T-orders and wrote an entry “valid=true”. `billing-api` looks up the shared cache by raw token and treats “valid=true” as sufficient. The result is reused **without RS audience, issuer, and permissions**. That is a cache design bug, not the token changing its audience.

Proper design:

1. Cache **trusted metadata** rather than just a Boolean `valid`, unless cache structure is tightly bound to RS, issuer, audience, and applicable scopes/policies.
2. Cache keys may use a **protected token fingerprint/HMAC**, along with issuer and RS/caller context per policy. Never put raw bearer tokens in observable logs, metric labels, or cache keys.
3. If the AS **filters `active` by introspection caller identity**, never reuse caller A's result to decide for caller B.
4. RS always verifies **expected audience from trusted config** against cached results; continue checking scope and object permissions.
5. TTL does not exceed remaining token lifetime when `exp` is present, and must stay within revocation risk bounds; use proactive invalidation if needed.
6. Never extend an expired cache TTL merely because the AS times out, barring an explicitly assessed, approved, and bounded exception.

### Timeline: revoking a token does not mean fixing audience

| Hypothetical time | At AS | At RS |
| --- | --- | --- |
| 09:00:00 | T-orders active, `aud=orders-api` | Orders introspects and caches for 20 seconds |
| 09:00:05 | AS revokes T-orders | Orders may not know yet because cache TTL remains |
| 09:00:10 | T-orders is already revoked | Orders may use stale cache; **Billing must still reject due to audience** |
| 09:00:20 onward | T-orders inactive | Orders re-verifies or receives invalidation and rejects |

The 20-second TTL is only an example. **Using stale cache never grants a token an extra audience**; even an `active: true` result still within TTL must pass the audience check at the current API.

## 15. HTTP error handling: distinguishing invalid token, insufficient scope, and AS failure

Bearer Token Usage (**RFC 6750**) includes codes such as `invalid_request`, `invalid_token`, and `insufficient_scope`. When an access token **is not intended for the current API**, the RS typically rejects it as an invalid token in this RS's context:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="billing-api", error="invalid_token"
```

Do not disclose `aud=orders-api` of a wrong-target token to any unauthorized caller. Other cases:

| What RS observes | Nature | Typical response |
| --- | --- | --- |
| Missing bearer token | No credential | `401` with Bearer challenge |
| Wrong-audience token or missing required audience evidence | Token invalid **for this RS** | `401 invalid_token` |
| Token marked `active: false` by AS | Token no longer recognized | `401 invalid_token` |
| Token active, right audience, missing scope | Lacks operation permission | `403 insufficient_scope` |
| Right audience/scope but lacks tenant/record permission | Business authorization denied | `403` or `404` per policy |
| AS timeout/5xx, no valid cache | **Not yet verified** | Deny access; possibly `503 Service Unavailable` |

Example insufficient scope at the right RS:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.write"
```

**Do not confuse an unresponsive AS with `active: false`.** When the AS fails, the RS has no fresh verification result; it must not fabricate `active: true` or allow by default. Rate limits, bounded timeouts/retries, and circuit breakers protect introspection; availability must always be balanced against token protection requirements.

## 16. Testing tokens with the wrong audience in practice

Assume `orders-api` only accepts audience `orders-api`, and `billing-api` only accepts `billing-api`. Outcomes below are expectations of the **described API policy**, not that every OAuth system uses the exact same HTTP status in every situation.

| Test | Expectation |
| --- | --- |
| T-orders (`aud=orders-api`) calls Orders, has scope/permissions | Passes audience step, continues checks, may return `200` |
| T-orders calls Billing | **Reject wrong audience**, do not let scope cross boundaries |
| T-billing calls Orders | **Reject wrong audience** |
| `aud=orders-api-staging` calls production Orders | Reject if audience is not in production config |
| `aud="orders-api-test"` when RS expects `orders-api` | Reject, do not use substring |
| `aud="https://orders.example.test.attacker.test/"` when expecting real URI | Reject, do not use hostname suffix |
| `aud` missing when RS requires the field | Reject; never treat missing audience as all APIs |
| `aud=[]` or `aud=""` | Reject insufficient metadata |
| `aud=[123,"orders-api"]` | Reject wrong-type data |
| `aud=["orders-api","reporting-api"]` | Passes audience step only at named RSs supporting multi-audience |
| `active=false`, `aud=orders-api` | Reject because token is inactive |
| Right audience but insufficient scope | `403 insufficient_scope` |
| Right audience and scope but unauthorized tenant | Reject due to business authorization |
| Billing introspects Orders token and AS returns `active=false` per caller | Billing rejects, without needing to know real audience |
| Introspection timeout and no unexpired cache | Deny access, possibly return `503` |
| Cached metadata from another issuer/caller fed to Billing | Do not use results across trust boundaries |
| Gateway protects, yet backend receives direct requests | Test ensures no bypass of audience check |
| Raw token appears in URL/log/trace while debugging wrong audience | Redaction/security tests must catch |

### A cross-layer test scenario

1. AS issues an opaque access token for `orders-api`, scope `orders.read`, TTL 15 minutes.
2. Client calls `orders-api`; RS introspects and verifies audience before running data policy.
3. Client or a service forwards the token to `billing-api`; B must reject, even though `orders-api` previously accepted the token.
4. Adjust gateway tests across both direct calls to B and calls via gateway to ensure no audience bypass.
5. Test with introspection cached, with token revoked, and with AS unavailable; the outcome **must never become allow by default**.
6. Use correlation IDs and audit events to learn the rejection reason, while **never logging raw bearer credentials**.

## 17. Architecture checklist to prevent wrong audience

- AS maintains a list of registered resources and **never issues an arbitrary client-proposed audience** without checking grant/client/policy.
- Clients and SDKs **select access tokens per resource** instead of storing one “global token” for every API.
- Every RS has a **trusted expected audience**, never read directly from HTTP `Host`, URL, or client-controlled request fields.
- With opaque tokens, RS obtains data via authenticated/authorized introspection or trusted cache; understand when AS filters `active: false` per caller.
- If AS returns `aud`, RS checks **exact type and full-value match**; if not returned, an equivalent verified contract resource binding must exist.
- RS verifies **active, audience, scope, expiry, and resource permissions** as distinct conditions.
- Every gateway, service, and direct ingress path has protected authentication/authorization boundaries.
- When service A needs to call B, use a credential with audience B or **AS-authorized token exchange**, never arbitrarily forward A's bearer token.
- Multi-audience tokens are used only with design justification and risk/scope/revocation/cache assessment across all RSs.
- Introspection cache separates issuer and caller/resource per policy, with TTL, invalidation, and bearer secret protection.
- API returns proper errors: wrong audience typically `401 invalid_token`; insufficient scope at right RS `403 insufficient_scope`; AS unavailable without valid cache denies access.
- Negative tests cover wrong-API tokens, wrong environment, ID token/JWT confusion, cross-RS cache, missing `aud`, wrong scope, revocation, and timeouts.

### Self-check questions

1. Why can an opaque token with `active: true` still be rejected by `billing-api`?
2. Does `client_id=sales-portal` prove a token works at `orders-api` or `billing-api`?
3. When the AS does not disclose `aud` in introspection, what must the RS agree upon so it does not allow by default?
4. Why is substring matching `orders-api` inside `orders-api-staging` dangerous?
5. Can a backend forward a client's token meant for A directly to B? What is a safer approach?
6. How does a wrong-audience error differ from `insufficient_scope`?
7. In what way can an introspection cache cause cross-resource token confusion?
8. When the AS times out, may the RS rely on the token “looking well-formed” to allow access?

**Remember:** **a token used with the wrong audience is a token presented to a Resource Server outside its granted scope**, even when active and carrying scopes. With opaque tokens, the AS decides and stores audience; the RS uses trusted introspection or an equivalent resource-binding mechanism to verify. Audience verification must happen at each API's boundary, independently of scope and data permissions. Designing narrow-audience tokens, controlled token exchange, properly scoped caching, and fail-closed behavior when evidence is lacking reduces the risk of tokens being misused at the wrong target.

**Standards references:** RFC 6749 (OAuth 2.0 Authorization Framework); RFC 6750 (OAuth 2.0 Bearer Token Usage); RFC 7662 (OAuth 2.0 Token Introspection); RFC 8707 (Resource Indicators for OAuth 2.0); RFC 8693 (OAuth 2.0 Token Exchange); RFC 7519 (JSON Web Token); RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens); RFC 7009 (OAuth 2.0 Token Revocation); RFC 9700 (OAuth 2.0 Security Best Current Practice).
