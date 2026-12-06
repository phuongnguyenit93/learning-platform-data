# Write Scopes

## 1. What is a write scope?

In OAuth 2.0, **scope** is a mechanism representing the access range granted to an **access token**. A scope named like `orders.write` is often used by systems to denote **the ability to perform operations that modify order data** at a Resource Server (RS), such as creating, updating, or deleting if API policy defines it that way.

However, **OAuth 2.0 does not predefine a standard scope named `write`, `orders.write`, or a rule that “write allows all write operations”**. The name, meaning, and range of each scope are a **contract agreed upon by the Authorization Server (AS), Resource Server, and client**.

For example, a sales system specifies:

~~~text
orders.read   = đọc những đơn hàng mà caller được phép xem
orders.write  = tạo hoặc cập nhật những đơn hàng caller được phép sửa
orders.cancel = hủy đơn hàng theo chính sách riêng
~~~

Under this contract, a token containing `orders.write` is **not automatically** allowed to cancel orders, read all orders, or edit someone else's order. The RS must also check the endpoint, subject, resource permissions, order status, and business constraints.

**A write scope** must therefore be understood as **an AS-granted permission at the operation level**, not a license to bypass the API's permission controls.

This lesson belongs to the **Scopes** chapter of the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module. We will examine how the AS grants `write` scopes for **opaque access tokens**, how the RS receives permission scopes via introspection, how it differs from JWT, and how to handle audience, lifetime, revocation, caching, and fault tolerance in a secure data-writing system.

## 2. Where does write scope sit in the authorization model?

A data-modifying request passes through multiple verification layers:

| Layer | Question | Enforcing party |
| --- | --- | --- |
| **Client / grant** | Is the application permitted to request `orders.write`? | Authorization Server |
| **Consent / policy** | Does the user or organizational policy approve this write scope? | Authorization Server |
| **Token state** | Is the access token still active, unexpired/unrevoked, and for the right API? | Resource Server, typically via introspection to AS |
| **Endpoint scope** | Does the endpoint require `orders.write` and does the token have this exact scope? | Resource Server |
| **Record-level permission** | Is the subject allowed to edit **order number 123**? | Resource Server business/ACL layer |
| **Business constraints** | Is the order already finalized, paid, or past edit limits? | Resource Server business/transaction layer |

For example:

~~~text
Token:
  active = true
  scope  = "orders.write"
  aud    = ["https://api.example.com/orders"]
  sub    = "user-42"

Request:
  PATCH /api/orders/123

Kiểm tra:
  1. Token hợp lệ và đúng audience?          Có
  2. Có scope orders.write?                  Có
  3. user-42 sở hữu/được phân quyền đơn 123? Không

Kết quả: TỪ CHỐI, dù scope write hợp lệ.
~~~

**Token permission scope differs from permissions on specific data.** If the RS only checks `orders.write` and lets callers modify any `/orders/{id}`, the system risks **Broken Object Level Authorization (BOLA)/IDOR**.

## 3. Read and write: do not infer implied permissions

In many systems, designers choose the `read` and `write` pair because it is easy to understand. However, **there is no default hierarchy in OAuth 2.0**:

- `orders.read` does not automatically permit editing.
- `orders.write` **does not automatically imply** `orders.read`.
- `orders.write` also **does not automatically include** `orders.cancel`, `orders.refund`, or `orders.approve`.
- A token carrying both `orders.read orders.write` has only the permissions the API policy assigns to each scope; it does not have full authority over every order.

| Scope in token | GET requiring `orders.read` | PATCH requiring `orders.write` | POST /cancel requiring `orders.cancel` |
| --- | --- | --- | --- |
| `orders.read` | Passes scope check | Fails | Fails |
| `orders.write` | **Fails by default** | Passes scope check | Fails |
| `orders.read orders.write` | Passes | Passes | Fails |
| `orders.write orders.cancel` | Fails by default | Passes | Passes |

Every “Passes” cell in the table only means **passing the scope check**. The RS must still verify audience, lifetime, data permissions, and business conditions.

If an organization wants to define “write includes read”, that is an **explicitly written and tested extension policy**, not something assumed from the name. Separating read and write permissions helps grant **least privilege** and makes consent easier to explain when users only want an app to view data.

### Why separate sensitive actions from generic write?

Not all data-modifying operations carry the same risk:

| Action | Suggested scope | Characteristic risk |
| --- | --- | --- |
| Create order | `orders.write` | Spam, fake orders, data modification |
| Edit shipping address | `orders.write` or `orders.address.update` | Redirecting delivery destination |
| Cancel paid order | `orders.cancel` | Cash-flow and inventory impact |
| Issue refund | `payments.refund` | Financial loss |
| Grant admin permissions | `access.manage` | Privilege escalation |

These are **design examples**, not a scope catalog mandated by OAuth. High-risk actions may require **dedicated scopes, user re-authentication, or additional approval** instead of lumping everything into `write`.

## 4. Naming rules and representation for write scopes

RFC 6749 Section 3.3 describes `scope` in OAuth 2.0 as a **space-delimited string of scopes**. Scope values are **case-sensitive**. Systems may choose names such as:

~~~text
orders.write
orders.read
inventory.write
profile.update
payments.refund
~~~

Good naming principles:

1. **Tie to resources/domains:** `orders.write` is easier to distinguish from `inventory.write` than a system-wide `write` scope.
2. **State behavior clearly:** dangerous operations may need separate `orders.cancel` and `payments.refund` scopes.
3. **Document precisely:** which endpoint requires which scope, which data may be modified, and which business rules always apply.
4. **Watch compatibility:** renaming or changing scope semantics can break old clients or unintentionally widen old tokens.
5. **Do not put PII in scopes:** scope names should not contain usernames, emails, real order numbers, or secrets.

### Comparing scopes by complete token

Do not use substring search:

~~~text
# Sai: "orders.write" có thể bị lẫn trong chuỗi tên khác
if "orders.write" in raw_scope_string:
    allow_write()
~~~

Conceptually correct approach:

~~~text
granted_scopes = parse_space_delimited_scope(introspection.scope)
if "orders.write" not in granted_scopes:
    deny_insufficient_scope()
~~~

Note that `orders.Write` is a **different name** from `orders.write`. Do not silently fold letter case or infer `orders.*` if the scope contract does not define that wildcard.

## 5. Authorization Server decides whether to grant write scope

The client can **request** `orders.write`, but only the **Authorization Server** decides the **granted scope** placed on the access token after checking the client, grant, and policy.

Some constraints:

| Restriction source | Example | AS decision |
| --- | --- | --- |
| **Client Registry** | `shop-web` is only allowed to request `orders.read` and `orders.write` | Not allowed to request `payments.refund` |
| **Grant type** | `client_credentials` for a backend | Does not automatically become a user's permission |
| **Consent** | User only approves viewing orders | Do not grant `orders.write` automatically |
| **User/tenant policy** | Account is read-only | Restrict or reject write permission |
| **Resource/audience** | Client requests token for Orders API | Do not grant write scopes for Billing API |
| **Security policy** | Sensitive edits require extra conditions | Require additional verification step or reject |

Mental model:

~~~text
requested = {"orders.read", "orders.write"}
client_allowed = {"orders.read", "orders.write"}
owner_approved = {"orders.read"}
policy_allowed = {"orders.read"}
resource_allowed = {"orders.read", "orders.write"}

candidate = intersection(
    requested,
    client_allowed,
    owner_approved,
    policy_allowed,
    resource_allowed
)
# candidate = {"orders.read"}
~~~

Intersection is only **illustrative**, not a mandatory OAuth algorithm. The AS must also check inter-scope dependencies, consent rules, grant type, and special privilege policies. When a safe permission set cannot be granted, **rejecting the request** may be preferable to granting a subset.

Under RFC 6749, **the AS may ignore all or part of the requested scopes** per policy/authorization. If the **granted scope differs from the requested scope**, the token response **must disclose the actually granted `scope`**.

## 6. Authorization Code + PKCE flow requesting write scope

A public client with a user can request read and write permissions via **Authorization Code + PKCE**:

~~~mermaid
sequenceDiagram
    autonumber
    participant U as Người dùng
    participant C as Shop Web (OAuth client)
    participant AS as Authorization Server
    participant ST as Token Store
    participant RS as Orders API
    C->>C: Sinh state, code_verifier, code_challenge
    C->>AS: /authorize + scope=orders.read orders.write + PKCE
    AS->>U: Xác thực và xin consent khi cần
    U-->>AS: Chỉ đồng ý orders.read
    AS->>AS: Tính granted scope theo client/grant/policy
    AS-->>C: Authorization code (qua redirect URI hợp lệ)
    C->>AS: /token + code + code_verifier
    AS->>ST: Lưu opaque token với scope=orders.read, aud, exp
    AS-->>C: Opaque access token + scope=orders.read
    C->>RS: GET /api/orders + Bearer token
    RS->>AS: Introspection token
    AS-->>RS: active=true, scope=orders.read, aud=Orders
    RS-->>C: Cho phép đọc theo ACL; không cho sửa
~~~

Illustrative authorization request, wrapped onto lines for readability (in practice it is a properly encoded single URL):

~~~http
GET /oauth2/authorize?response_type=code
  &client_id=shop-web
  &redirect_uri=https%3A%2F%2Fshop.example.com%2Fcallback
  &scope=orders.read%20orders.write
  &state=<random-state>
  &code_challenge=<s256-challenge>
  &code_challenge_method=S256 HTTP/1.1
Host: auth.example.com
~~~

The AS checks the redirect URI, code, client binding, PKCE, grant, consent, and policy. For a **confidential client**, PKCE does not replace client authentication when the AS requires it. For a **public client**, do not treat `client_id` or a client secret embedded in a browser/mobile app as proof of secret-keeping.

Token response after the AS grants only read permission:

~~~json
{
  "access_token": "ot_Jn2...illustrative-random-handle",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read"
}
~~~

Because the granted range **differs** from the requested `orders.read orders.write`, the AS must return `scope: "orders.read"` per RFC 6749. The client must **disable edit functionality** or handle requesting incremental permissions; it must not assume the token has write permission merely because it previously sent the write scope.

**Hiding the edit button in the UI only helps user experience.** Orders API must still verify the token and scope on every data-modifying request.

## 7. Client Credentials and write scope for services

A backend service can request a token via `client_credentials` to synchronize orders. In this grant, the AS typically authenticates a **confidential client** and grants permissions to the client/service itself, **without an end-user consent step on each request**.

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-service-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory.write
~~~

The AS must verify:

- The client is genuinely the registered `warehouse-sync` backend permitted to use this grant.
- Scope `inventory.write` is allowed for the service and for the corresponding **resource/audience**.
- Token lifetime, quotas, sender constraints, and environment policies meet requirements.

Example response:

~~~json
{
  "access_token": "ot_D4p...illustrative-service-token",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "inventory.write"
}
~~~

If the service requests `orders.write` outside its registered permissions, the AS must not grant it merely because client authentication succeeded. It can **reject with `invalid_scope`** or narrow the range per a partial-grant contract.

At the RS, this token may represent a **service principal** such as `client_id=warehouse-sync`, without having a user `sub` by default. If an endpoint only allows users to edit their own orders, the RS must reject a service principal that fails that condition even if it carries a similarly named scope.

## 8. Where does an opaque token store write scope?

With an **opaque reference access token**, the token string is usually just an unpredictable handle. The AS stores or looks up the corresponding metadata and status, including **the actually granted scopes**.

Example Token Store model:

~~~text
token = BASE64URL(CSPRNG(32 bytes))
lookup_key = HMAC_SHA256(as_lookup_secret, token)

TokenStore[lookup_key] = {
    client_id: "shop-web",
    subject_id: "user-42",
    grant_id: "grant-145",
    granted_scopes: ["orders.read", "orders.write"],
    audiences: ["https://api.example.com/orders"],
    issued_at: now,
    expires_at: now + 600 seconds,
    revoked_at: null
}
~~~

This is a **reference model**, not a token format or mandatory OAuth schema. Using a CSPRNG to create a high-entropy handle helps prevent token guessing; using HMAC as an index can reduce storing raw Bearer tokens in storage. You must protect the HMAC key, state data, and Token Store access controls.

Key points:

1. **Store only `granted_scopes`** in the token's permission record; never confuse `requested_scopes` with granted permissions.
2. Write scopes must be bound to the appropriate **client/grant/audience**.
3. Short lifetimes, revocation mechanisms, and client/grant status must be enforced at introspection.
4. A revoked token **must not be re-accepted merely because the write scope still appears in the record**.
5. Do not embed scopes or user IDs into the opaque string in a guessable way just so the RS can read it on its own.

## 9. Introspection: how does the Resource Server confirm write scope?

When a client sends an opaque token, the RS must verify it with the AS or an agreed trusted state mechanism. RFC 7662 defines **Token Introspection**:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-orders-rs-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
~~~

**The RS calls introspection under its own authorized identity** over HTTPS; never take the AS URL from an unverified token or request. `token_type_hint` is an optional hint and does not prove the token is valid.

Example response:

~~~json
{
  "active": true,
  "client_id": "shop-web",
  "sub": "user-42",
  "scope": "orders.read orders.write",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "token_type": "Bearer",
  "exp": 1893456000
}
~~~

Under RFC 7662:

- `active` is a **required Boolean** in a successful introspection response.
- `scope` is a **string** containing space-separated scope values; do not assume it is an array.
- `aud` can be a string or array; `iss` is a string; `exp` is a Unix timestamp in seconds if provided.
- Except for `active`, the fields above are **optional per RFC**. If the RS needs `scope`, `aud`, `iss`, or `exp`, put them in the **AS–RS contract** or apply an equivalent trusted binding mechanism.

When a token is inactive, the AS may return:

~~~json
{"active": false}
~~~

**HTTP 200 with `active: false` still means the token is rejected.** Meanwhile, HTTP 5xx, timeouts, or invalid introspection credentials are **verification failures**, not proof of `active: true`.

**Do not use scopes sent by the client** in `X-Scope` headers, form bodies, or token text in place of scopes returned by the AS. The RS should map verified scopes into authorities and then apply endpoint policy.

## 10. Resource Server checks write scope and data permissions

A write request may be accepted **only when all required conditions hold simultaneously**:

~~~mermaid
flowchart TD
    REQ[HTTP POST / PATCH / PUT / DELETE + Bearer] --> T{Token được xác minh?}
    T -->|Không hợp lệ| R401[401 invalid_token]
    T -->|AS lỗi và không có cache hợp lệ| R503[503 / lỗi hạ tầng, fail closed]
    T -->|Có| A{Đúng issuer, audience, thời hạn?}
    A -->|Không| R401
    A -->|Có| S{Có required write scope?}
    S -->|Không| R403[403 insufficient_scope]
    S -->|Có| O{Có quyền sửa đối tượng?}
    O -->|Không| R403
    O -->|Có| B{Đạt trạng thái và quy tắc nghiệp vụ?}
    B -->|Không| R409[409 hoặc lỗi nghiệp vụ phù hợp]
    B -->|Có| W[Thực hiện thay đổi trong transaction]
~~~

For example:

~~~text
PATCH /api/orders/123

expected_issuer   = "https://auth.example.com"
expected_audience = "https://api.example.com/orders"
required_scope    = "orders.write"

verified = introspect_or_use_fresh_trusted_cache(token)
if verified is unavailable:
    return 503
if verified.active is not Boolean true:
    return 401
if not issuer_audience_exp_and_sender_policy_valid(verified):
    return 401

granted_scopes = parse_exact_scopes(verified.scope)
if required_scope not in granted_scopes:
    return 403

caller = map_verified_subject_or_service_principal(verified)
order = load_order_for_authorization(order_id)
if not may_modify_order(caller, order):
    return 403
if not allowed_state_transition(order, requested_change):
    return 409

apply_allowlisted_fields_and_save_atomically(order, requested_change)
return 200
~~~

This is **pseudocode**. Validation functions may obtain issuer/audience evidence from metadata or caller-bound contracts with the AS, yet **conditions must not be skipped** when the system requires them.

### Why is an ACL still needed after having write scope?

Suppose `user-42` has `orders.write` but is only allowed to edit their own orders. If an attacker changes `PATCH /orders/123` to `PATCH /orders/999`, the scope **is still write**, yet permission on order 999 may not exist.

The RS must use the **verified subject/client/tenant** and business data to decide whether editing the record is permitted. Another technique is querying directly with both object ID and tenant/owner:

~~~sql
UPDATE orders
SET shipping_note = :validated_note
WHERE id = :order_id
  AND owner_user_id = :verified_user_id
  AND status = 'DRAFT';
~~~

The SQL statement only illustrates business conditions; real systems must use **parameterized queries**, transactions, and affected-row checks. In multi-tenant systems, add tenant bindings and full permission policies. Never use a mutable/non-unique `username` as an ACL key instead of a trusted identifier.

## 11. Binding write scopes to HTTP methods and endpoints

An API commonly applies HTTP conventions:

| Example endpoint | Task | Suggested scope | Additional checks |
| --- | --- | --- | --- |
| `GET /api/orders` | List orders | `orders.read` | Only data permitted to view |
| `GET /api/orders/{id}` | View order | `orders.read` | Owner/tenant/ACL |
| `POST /api/orders` | Create order | `orders.write` | Creation quota, allowed fields, customer rules |
| `PUT /api/orders/{id}` | Replace entire representation per contract | `orders.write` | Edit permission, full validation, concurrency |
| `PATCH /api/orders/{id}` | Partial update | `orders.write` | Field allowlist, ownership, status |
| `DELETE /api/orders/{id}` | Delete if business supports it | `orders.delete` or `orders.write` per contract | Cancel/delete permission, audit, and data constraints |
| `POST /api/orders/{id}/cancel` | Cancel order | `orders.cancel` | Cancel permission, status, refund |

This is a **suggested design table**, not an HTTP method → scope mapping defined by OAuth. A `PUT` may be forbidden entirely; a `POST` might only start a task without modifying a specific resource; and a `DELETE` command might need higher privilege than general write.

**Do not rely solely on HTTP method to decide permissions.** Protect every path leading to side effects, including message consumers, scheduled jobs, batch endpoints, GraphQL mutations, and WebSocket commands if they perform writes. State-changing behavior **should not be hidden inside GET**; that is also a matter of safety and HTTP semantics.

### Example creating an order via Bearer token

~~~http
POST /api/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer ot_v9...illustrative-token
Content-Type: application/json
Idempotency-Key: illustrative-request-811

{
  "product_id": "p-103",
  "quantity": 2
}
~~~

`Idempotency-Key` here is **an implementation-specific application mechanism**, not a mandatory OAuth parameter. It helps prevent duplicate creation on client retries; the RS must bind the key to the caller and request, with suitable TTL/consistency. **Idempotency does not replace write scope or permission checks.**

Avoid accepting fields like `owner_user_id`, `tenant_id`, `is_admin`, or `approved` from the body and persisting them unchecked. Owner/tenant data should come from authentication and trusted policies; validate or allowlist fields to prevent **mass assignment**.

## 12. Spring Security example: protecting write endpoints

In Spring Boot/Spring Security, a Resource Server can be configured to use **opaque token introspection**. Example `application.yml`:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: ${ORDERS_RS_INTROSPECTION_CLIENT_ID}
          client-secret: ${ORDERS_RS_INTROSPECTION_CLIENT_SECRET}
~~~

Introspection credentials belong to the **Resource Server backend**, loaded from a secret manager or secure runtime config. **Never hardcode or expose them in public JavaScript.** This example assumes the AS supports HTTP Basic; if mTLS or `private_key_jwt` is needed, the RS must configure an appropriate introspector/HTTP client.

Under the default mapping, scope `orders.write` from introspection is converted to `GrantedAuthority("SCOPE_orders.write")`. Illustrative configuration:

~~~java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders")
                .hasAuthority("SCOPE_orders.write")
            .requestMatchers(HttpMethod.PUT, "/api/orders/*")
                .hasAuthority("SCOPE_orders.write")
            .requestMatchers(HttpMethod.PATCH, "/api/orders/*")
                .hasAuthority("SCOPE_orders.write")
            .requestMatchers(HttpMethod.DELETE, "/api/orders/*")
                .hasAuthority("SCOPE_orders.delete")
            .requestMatchers(HttpMethod.POST, "/api/orders/*/cancel")
                .hasAuthority("SCOPE_orders.cancel")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults()));
    return http.build();
}
~~~

This is a **Spring Security Servlet example** needing required imports/dependencies, not a standalone compilable application. The example policy separates `orders.delete` and `orders.cancel` from `orders.write`. Real systems must fully protect all routes/methods, including other API versions, nested resources, and paths causing side effects.

**Important:** The scope configuration above **does not by itself prove audience/issuer were verified**. When using opaque tokens, ensure the RS validates `active`, issuer, audience, lifetime, and sender binding per the AS–RS contract **before authentication is accepted**. A custom `OpaqueTokenIntrospector` can be used to perform validation.

### Method security and record-level permissions

Example at the service layer:

~~~java
@PreAuthorize("hasAuthority('SCOPE_orders.write')")
@Transactional
public OrderDto updateOrder(String orderId, OrderPatch request,
                            VerifiedCaller caller) {
    Order order = orderRepository.findForUpdate(orderId)
        .orElseThrow(NotFoundException::new);

    authorizationPolicy.requireCanEdit(caller, order);
    orderRules.requireEditable(order);
    orderPatchPolicy.applyAllowedFields(order, request);

    return orderMapper.toDto(orderRepository.save(order));
}
~~~

This code is illustrative: `VerifiedCaller` must be built from a verified principal, not an arbitrary client-supplied object. Pay attention to proxy/method-security configuration and transactions so annotations genuinely take effect, and check optimistic locking or appropriate locking to handle concurrent writes.

A method with `@PreAuthorize` checking scope **still needs** `requireCanEdit`: without that step, anyone with `orders.write` could edit orders they do not own.

## 13. Special risks of write scopes

**Write scopes have a higher impact than read-only permissions in many systems**, because they allow mutating state, causing data loss, initiating transactions, or affecting others. Do not assume all write scopes must share the same TTL or protection level; controls should be based on business risk.

| Threat | Example | Control |
| --- | --- | --- |
| **Stolen token** | Holder of unexpired Bearer token edits orders | Minimal scope, specific audience, appropriate TTL, anomaly detection, sender constraint if supported |
| **Overly broad scope granted** | Order-viewing app receives `orders.write` | Client Registry, consent, policy, and checking granted scope |
| **BOLA/IDOR** | Changing path ID to edit someone else's order | ACL/ownership/tenant at RS |
| **Mass assignment** | Sending `approved=true` or `owner_id` in JSON | Allowlist only specific editable fields |
| **Replay/double write** | Retries create duplicate orders/invoices | Idempotency, transactions, business replay controls |
| **CSRF in cookie/session apps** | Browser automatically sends cookies and executes write | CSRF protections suited to auth model; Bearer header does not solve every scenario alone |
| **Race condition** | Two concurrent requests edit the same object | Locking/versioning, transactions, and checks at write time |
| **Write scope used at wrong audience** | Orders token used at Payments | Exact audience verification |
| **Delayed revocation** | Revoked token still accepted due to RS caching `active:true` | Bounded cache TTL, invalidation, revocation-delay monitoring |
| **Abuse of legitimate write rights** | Client writes thousands of fake orders | Rate limits, quotas, audits, fraud detection |

Although an opaque token does not directly reveal claims in its string, **it is still a Bearer credential if issued as Bearer**: anyone obtaining an unexpired token can attempt to use its write permissions. Therefore, protect tokens in transit and in memory/logs, not relying solely on “opaqueness”.

### Sender-constrained tokens

When security requirements are high and the ecosystem supports them, consider:

- **mTLS certificate-bound access tokens** per RFC 8705.
- **DPoP-bound access tokens** per RFC 9449.

These mechanisms can reduce the ability of a party without the key/certificate to reuse a leaked token. However, **they do not replace scope, audience, record-permission, or write-policy checks**. Nor do they make a token safe if both the private key and token are stolen together.

## 14. Auditing without leaking credentials

Write actions often require traceability: who requested, from which client, which object, the outcome, and rejection reason. The system can log an event:

~~~json
{
  "event": "order.update.denied",
  "request_id": "req-202",
  "resource": "orders",
  "operation": "update",
  "reason_code": "NOT_RESOURCE_OWNER",
  "client_id": "shop-web",
  "timestamp": "2026-12-05T02:00:00Z"
}
~~~

The data above is illustrative. For sensitive data, identities/resource IDs in logs must be minimized, reader-access-controlled, and subject to retention limits. In particular:

- **Never log raw `Authorization: Bearer ...`** or refresh tokens.
- Never log client secrets, signing keys, HMAC keys, or full introspection responses containing personal data.
- Never use full access tokens as metric labels, as that explodes cardinality and leaks credentials.
- If correlating events by token is needed, use a keyed secure fingerprint with lifecycle limits as designed.
- Audits reflect only actual requests/decisions; never treat having `orders.write` as sufficient proof an operation was permitted on the record.

## 15. Expiration, revocation, and caching for write scopes

A token with write permission **is no longer usable** once expired or revoked, regardless of whether the scope string remains in old data.

~~~mermaid
stateDiagram-v2
    [*] --> Active: Cấp token với scope write
    Active --> Expired: Hết hạn
    Active --> Revoked: Thu hồi
    Active --> Disabled: Grant/client không còn hợp lệ
    Expired --> [*]
    Revoked --> [*]
    Disabled --> [*]
~~~

When the AS marks a token revoked, fresh introspection through a consistent state source must reflect `active:false`. However, if the RS caches `active:true`, the RS **may keep accepting the token until the valid cache TTL expires**. Therefore, a requirement to “revoke write access within 5 seconds” must account for TTL, replication lag, and propagation—not just when the AS wrote `revoked_at`.

### How to cache introspection?

Example RS policy for tokens with write scope:

~~~text
max_positive_cache_ttl = 15 seconds
clock_safety_margin = 2 seconds

if exp is provided:
    ttl = max(0, min(
        max_positive_cache_ttl,
        exp - now - clock_safety_margin
    ))
else:
    ttl = short_ttl_by_explicit_contract_or_zero

cache_key = (
    trusted_issuer,
    introspection_caller_id,
    expected_audience,
    HMAC_SHA256(local_cache_key, opaque_token)
)
~~~

If **10 seconds** remain before `exp`, the maximum TTL in the example is **8 seconds**, not 15 seconds. These are **illustrative policy parameters**, not TTLs mandated by OAuth 2.0.

Principles:

1. Never use cached results past `exp`, and never silently extend TTL when the AS loses connectivity.
2. Cache by exact **issuer/RS/audience/caller context**, especially when the AS restricts metadata by caller.
3. Caching `active:false`, if done, must be short and policy-governed; **never turn timeouts/HTTP 5xx into `active:false`**.
4. Measure and publish the **revocation lag window**; sensitive write permissions may need shorter TTLs or fresh verification on every high-risk request.
5. Caching token state **does not automatically cache object ownership**; data permissions can change independently.
6. Never cache or log raw Bearer tokens in easily accessible systems.

### Write scope and refresh tokens

When refreshing, the client **must not increase scopes beyond the original grant's permissions**. If the original grant only had `orders.read`, the client cannot ask for `orders.write` by adding that parameter to the refresh request.

The AS must check client binding, grant status, current permissions, and replay protection policies. For public clients, **refresh token rotation** or sender-constraining may be needed per modern security guidance. If write permission is withdrawn, the AS must apply appropriate token revocation/new-token policies; never assume old tokens lose permission immediately when an admin UI changes configuration.

## 16. Handling write request errors properly

In OAuth Bearer, distinguish **invalid token**, **insufficient scope**, and **system failure**:

| Situation | Conclusion | Usually appropriate HTTP status |
| --- | --- | --- |
| Missing Bearer token on endpoint requiring auth | Missing credential | 401 + Bearer challenge |
| `active:false`, expired or revoked token | Token rejected | 401 + `invalid_token` |
| `active:true` but wrong issuer/audience | Token not accepted at this API | Usually 401 + `invalid_token` |
| Valid token without `orders.write` | Missing endpoint permission | 403 + `insufficient_scope` |
| Token has right scope but does not own record | Missing business permission | 403 or 404 per policy |
| Valid token, sufficient permission, but invalid state edit | Business conflict | Possibly 409 or appropriate code |
| Introspection HTTP 5xx/timeout, no valid cache | Unable to verify | Fail closed; possibly 503 |
| RS's introspection credential invalid | RS–AS configuration error | Do not conclude token invalid; handle infrastructure error |

Example response when token is verified but lacks write scope:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders.write"
Cache-Control: no-store
~~~

Example when token is inactive:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
~~~

Disclose only the appropriate level of detail per RFC 6750 and system policy. Never return in an error response that “the token belongs to user X” or list scopes granted to the token unnecessarily. **HTTP 403 for missing write scope differs from HTTP 401 caused by a client failing to authenticate to the AS's token endpoint.**

## 17. Comparing opaque access tokens and JWT access tokens

Write scopes can be represented in both opaque tokens and JWTs. The crucial difference is **how the RS obtains and verifies scopes**:

| Aspect | Opaque access token | Signed JWT access token (JWS) |
| --- | --- | --- |
| Token string | Usually has no claims the RS needs to read directly | Structured payload, usually readable via Base64url |
| RS token verification | Usually via RFC 7662 introspection or trusted state mechanism | Usually verifies signature, issuer, audience, timestamps, and claims |
| Source of write scope | Verified AS metadata, e.g., `scope` in introspection | Verified `scope` claim / profile convention |
| Early revocation | AS updates state; RS sees via introspection/cache | Offline-verifying RS needs extra mechanisms to detect pre-`exp` revocation |
| Information exposure risk | Introspection/Token Store/caches hold scope metadata | Anyone holding an unencrypted JWS can read the scope claim |
| Business permissions | **Must still be checked at RS** | **Must still be checked at RS** |

With JWT, **being decodable does not mean the token is valid**: signature and claims must be verified. With opaque tokens, **do not parse the string to extract `scope`**. Both mechanisms may produce the same Authentication object containing authority `SCOPE_orders.write`, but the token verification path must follow the contract.

JWTs can also be introspected if the architecture specifies it. The write scope's name does not dictate whether a token is opaque or JWT.

## 18. Case study: Orders API with read, update, and cancel permissions

Suppose:

- AS: `https://auth.example.com`.
- Orders API: audience `https://api.example.com/orders`.
- `shop-web`: public client using Authorization Code + PKCE for users.
- `warehouse-sync`: confidential client using Client Credentials to update inventory.
- Orders API scopes: `orders.read`, `orders.write`, and `orders.cancel`.
- User `user-42` may only edit orders belonging to their tenant and permissions.

### Scenario A — User requests read and edit, but is granted only read

`shop-web` requests `orders.read orders.write`. The user approves only reading. The AS issues opaque token `T1` with `scope=orders.read` and returns the actual `scope` in the token response. When the client sends `PATCH /orders/123`, the RS introspects `T1`, sees a valid token **without `orders.write`**: returns 403, no update performed.

### Scenario B — Sufficient write scope, but order does not belong to user

The AS issues token `T2` with `orders.write`, right audience. The client sends `PATCH /orders/999`, while order 999 belongs to another user. The RS verifies the token and scope successfully, then checks ownership and **rejects**. This is the anti-BOLA control layer.

### Scenario C — Has edit permission, but not cancel permission

The client uses `T2` to call `POST /orders/123/cancel`. The endpoint contract requires `orders.cancel`; the RS returns 403 even though `T2` has `orders.write`. A cancel action may additionally require order status, cancellation window, approval, or re-authentication.

### Scenario D — Write token leaked and revoked

The security team discovers `T2` leaked and asks the AS to revoke it. Fresh introspection returns `active:false`. If Orders API holds an unexpired `active:true` cache, revocation **is not necessarily seen instantaneously**; TTLs, invalidation, and revocation latency must be controlled and measured. Revocation does not undo modifications already performed; auditing and incident response are required.

### Scenario E — AS disconnects when client attempts to edit

Orders API cannot introspect the token and has no unexpired cache. The RS **must not allow writes just because the token has a familiar prefix or was previously accepted**. It fails closed, possibly returning 503 so the client distinguishes verification failure from missing scope.

## 19. Test matrix for write scopes

| Test | Input/condition | Expected result |
| --- | --- | --- |
| Grant valid write scope | Client/grant/policy allows `orders.write` | AS grants scope and stores consistently |
| User approves only read | Requested both read/write, consented read | AS narrows or rejects; does not grant write |
| AS partial grant | Requested scope differs from granted scope | Token response includes actual `scope` |
| Client Credentials requests out-of-registration permission | Requests `payments.refund` against policy | AS does not grant invalid permission |
| Scope with different letter case | `orders.Write` instead of `orders.write` | Not treated as equivalent |
| Substring-only scope match | `orders.write_all` | Does not satisfy `orders.write` by default |
| `orders.read` token calls PATCH | Right issuer/audience, missing write | 403 `insufficient_scope` |
| `orders.write` token calls GET needing read | Missing read and policy does not imply it | 403 missing read |
| `orders.write` token calls PATCH | Right token/scope | Proceeds to ACL and order status checks |
| `orders.write` token calls cancel | Missing `orders.cancel` | 403 |
| Active token with wrong audience | Token for Payments API | Orders API rejects, typically 401 |
| Active token with wrong issuer | Untrusted AS/tenant | RS rejects |
| Active token past expiry | `exp` elapsed | RS rejects |
| Revoked token | Introspection `active:false` | RS rejects |
| Introspection HTTP 200 with `active:false` | Negative response | Does not build successful Authentication |
| Introspection response missing scope when policy needs it | No `scope` | Does not invent write scope |
| Scope is JSON array violating RFC 7662 contract | Wrong data type | Reject or report integration error, do not authorize |
| Subject does not own order | Valid write scope, wrong ACL | Reject despite having write |
| Client sends `owner_user_id` in body | Mass assignment attempt | Ignore/reject disallowed field |
| User has write but order status is CLOSED | Business policy forbids editing | Reject by state |
| Order creation request retried | Same idempotency key per contract | No unintended duplicate creation |
| Two concurrent PATCHes | Version/state conflict | Transaction/concurrency policy enforced |
| AS timeout, no valid cache | Unable to verify token | Fail closed, possibly 503 |
| AS timeout, context-matched cache still within TTL | Fresh prior decision | May process per policy, still check ACL |
| Orders cache reused for Payments | Wrong RS/audience context | Do not reuse |
| Token revoked while cache still within TTL | Delayed permission update | Does not exceed committed revocation limit |
| Refresh asks to add write from read-only grant | Scope escalation | AS rejects new permission |
| Logs contain bearer token | Write event | Tests verify token/secret never appears |

**Testing priorities:** partial grants, write not automatically implying read/cancel, valid scope with wrong record permission, wrong audience, mass assignment, recently revoked tokens, stale cache, AS failures, and write retry/concurrency.

## 20. Production design and deployment checklist

1. **Scope meaning:** Is it defined which operations `orders.write` covers, and which high-risk actions require separate scopes?
2. **No inferred hierarchy:** Is it documented whether write does or does not include read/delete/cancel, without guessing?
3. **Token issuance authorization:** Does the AS verify client registry, grant, consent where applicable, user policy, resource/audience, and scope before issuance?
4. **Partial grant:** If write was not granted, does the token response disclose granted scope differing from requested scope per RFC 6749?
5. **Opaque tokens:** Does the AS store actually granted scopes and token state, while the RS avoids self-decoding handles?
6. **Introspection:** Does the RS authenticate as caller to a trusted endpoint, checking Boolean `active` and contract-required metadata?
7. **Issuer and audience:** Does the RS reject tokens from the wrong AS or for the wrong API even when write scope is present?
8. **Endpoint mapping:** Do all write paths (POST/PUT/PATCH/DELETE, mutations, batches, workers) verify the appropriate required scope?
9. **ACL/tenant:** Are per-object permissions checked so write scope never bypasses ownership or tenant boundaries?
10. **Field policy:** Are mass assignment prevented and inputs, business states, and sensitive operations validated?
11. **Concurrent writes:** Are concurrency controls, transactions, optimistic locking, and idempotency properly implemented?
12. **Bearer security:** Are HTTPS, secure token handling, log redaction, reasonable TTLs, and sender-constraining (when needed) in place?
13. **Revocation:** Is there a clear revocation SLA, monitoring propagation delay from AS to RS across caches/replication?
14. **Caching:** Is caching keyed by exact issuer/RS/audience, with TTL not exceeding `exp`, and avoiding expired caches on AS errors?
15. **Fail closed:** Are timeouts/5xx/introspection errors prevented from turning into valid tokens or write permissions?
16. **Auditing:** Are data-modification and denial events logged appropriately without leaking tokens or excessive personal data?
17. **Testing:** Is there a test suite covering wrong scope, wrong audience, expired/revoked, IDOR, mass assignment, retries, and downtime?

**Conclusion:** *Write scopes* represent **the range of data-modifying operations an Authorization Server decides to grant to an access token**, not absolute authority. With opaque tokens, the Resource Server verifies granted scopes via introspection and allows writes only when the token **is valid, matches issuer/audience, has sufficient write scope, has object-level permissions, and satisfies business policy**. Caching, lifetimes, and revocation must be designed carefully because every abused write permission can cause real data modification.

## Reference standards

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): scope under Section 3.3, grants, and issuance decisions from the AS.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer access tokens, `invalid_token`, and `insufficient_scope`.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): protecting the Authorization Code grant.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, `scope`, and metadata at the Resource Server.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): requesting revocation of access/refresh tokens.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): binding tokens to target Resource Servers.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-based sender-constrained tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): binding tokens to the sender.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth 2.0 security recommendations.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection, principal, and scope authorities in Spring Security.
