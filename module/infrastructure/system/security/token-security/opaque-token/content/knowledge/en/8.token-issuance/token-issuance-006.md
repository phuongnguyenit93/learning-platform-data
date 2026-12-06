# Server-Granted Scopes

## 1. What do server-granted scopes mean?

In OAuth 2.0, **scope** expresses the range of access permissions granted to an access token for use at a Resource Server (RS). For example, `orders.read` allows requesting a group of order-reading operations, while `orders.write` may be designed to allow order-writing operations. The specific meaning of each scope is published by the system and Resource Server, and must not be inferred solely from the string name.

**Server-granted scope** (*granted scope*) is the set of scopes that the **Authorization Server (AS)** actually approves when issuing an access token. It may differ from the **client-requested scope** (*requested scope*).

Example:

~~~text
Client yêu cầu:          orders.read orders.write
Client được đăng ký:     orders.read orders.write
Người dùng chỉ đồng ý:   orders.read
Chính sách AS cho phép:  orders.read

Access token được cấp:  orders.read
~~~

The client **cannot self-determine scope** by appending `orders.write` to an HTTP request. The AS checks the grant, client, user if applicable, target resource, and policy before issuing the token. With **opaque access tokens**, the granted scope normally resides in state managed by the AS, **not as a claim the Resource Server can read directly from the token string**.

Key points of **RFC 6749 §3.3**:

- The AS **may ignore all or part** of the client-requested scope per AS policy or resource owner instructions.
- If the scope of the issued access token **differs** from the requested scope, the AS **must** inform the client of the actual scope via the `scope` parameter in the token response.
- If the client **omits `scope`**, the AS must use predefined default scopes or reject the request with an `invalid_scope` error.
- Scope values are **case-sensitive**; a list of scopes is normally separated by **spaces**.

Practical rule: **the client requests, the Authorization Server decides, the Resource Server enforces**. Being granted a valid scope is still not enough to access every data record: the RS must check business permissions on each object.

This lesson belongs to the **Token issuance** chapter of the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module. The focus is on how the AS computes and stores granted scope when issuing opaque tokens, as well as the impact on introspection, audience, lifetime, revocation, caching, and fault tolerance.

## 2. Distinguishing requested scope, granted scope, and required scope

Three permission sets appear at different steps:

| Concept | Who determines it? | Meaning | Example |
| --- | --- | --- | --- |
| **Requested scope** | Client | Permissions the client wants to request in a grant | `orders.read orders.write` |
| **Granted scope** | Authorization Server | Permissions actually granted by the AS to the token, after applying policies | `orders.read` |
| **Required scope** | Resource Server | Permission an endpoint requires to execute an operation | `orders.write` for `POST /orders` |

Suppose the AS issues a token with `scope="orders.read"`. This token can pass the scope check at `GET /orders/123` if the endpoint needs `orders.read`, yet **lacks sufficient permission** to pass the `orders.write` check at `POST /orders`.

Two principles:

1. There is no rule that **whatever the client requests is granted**. The scope list passed up by the client is untrusted input.
2. There is no rule that **a token granted a scope has full access over all data**. Scope typically describes general capabilities; for example, user A holding `orders.read` is still forbidden from reading user B's private orders if data policy forbids it.

Scope differs from the following pieces of information:

- **Audience (`aud`):** which RS the token is issued for. `orders.read` does not entitle the token to be used at every API with similarly named endpoints.
- **Client ID:** identifies the application; `client_id=orders-web` does not prove the request has `orders.read` permission.
- **Business role/permission:** such as `ORDER_OWNER` or an ACL on an order. Roles can influence whether the AS grants a scope, yet fine-grained permissions are normally still evaluated by the RS against the actual resource.
- **Authentication:** proof that the caller is authenticated. Scope is an authorization component of the token, not a substitute for authenticating the client/user.

## 3. Where does the Authorization Server compute granted scope from?

The AS needs to determine the granted scope set according to **trusted policies**. Multiple constraints can be envisioned acting simultaneously:

| Constraint source | Question the AS must resolve | Example |
| --- | --- | --- |
| **Client-requested scope** | Which permissions does the client want to request? | `orders.read orders.write` |
| **Client Registry** | Which scopes/grants is this client registered to use? | `orders-web` may only request order read and update permissions |
| **Grant type** | Under the current grant, which permissions can be issued? | `client_credentials` does not automatically grant user-delegated permissions |
| **Resource owner / consent** | Did the user agree to the requested permissions, when the grant needs consent? | Only agreed to order read permission |
| **Organizational policy** | Are there limits by role, tenant, safety rules, time, or assurance level? | Account only has read permission |
| **Resource/audience** | Is the scope valid for this target API? | `orders.read` is intended for Orders API |
| **Previously granted permissions** | With a refresh token, do the re-requested permissions fall within the original grant? | Cannot add `orders.write` via refresh if the grant only had `orders.read` |

For simple scopes, a **candidate set** can be modeled via intersection:

~~~text
candidate_scopes =
    requested_scopes
    INTERSECT client_allowed_scopes
    INTERSECT grant_allowed_scopes
    INTERSECT owner_approved_scopes
    INTERSECT resource_allowed_scopes
    INTERSECT policy_allowed_scopes
~~~

This is merely a **mental model**, not an algorithm mandated by OAuth 2.0. Real systems may have interdependent scopes, policies requiring rejecting the entire request, default scopes, permission hierarchies, or token exchange. The AS must build consistent rules: if a safe combination of scopes cannot be granted, **rejecting the request** may be more appropriate than silently trimming.

### Policy example for two applications

Suppose a system has:

- `orders-web`: user application using Authorization Code + PKCE; allowed to request `orders.read` and `orders.write`.
- `report-worker`: backend using Client Credentials; allowed to request only `reports.read`.
- Orders API has audience `https://api.example.com/orders`.
- Reports API has audience `https://api.example.com/reports`.

Client `orders-web` requests `orders.read orders.write`, but the user only approves reading: the AS may grant `orders.read` and publish the actual scope in the token response. Conversely, if `report-worker` requests `orders.write`, the AS must not accept it merely because the caller successfully authenticated the client; that permission lies outside the service's registration/grant/resource.

For resources with strict requirements, the AS may reject requests containing out-of-policy scopes rather than issuing a subset. The decision of **partial grant versus reject** must be documented and consistent across AS, client, and RS.

## 4. Opaque token issuance flow with AS-decided scope

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant R as Client Registry / Policy / Consent
    participant ST as Token Store
    participant RS as Resource Server
    C->>AS: Yêu cầu grant + requested scope + resource
    AS->>R: Kiểm tra client, grant, consent, scope và audience
    R-->>AS: Granted scope + resource hợp lệ
    AS->>AS: Sinh opaque token bằng CSPRNG
    AS->>ST: Lưu grant, client, scope, audience, exp, trạng thái
    AS-->>C: access_token + expires_in + scope thực tế nếu khác
    C->>RS: Authorization: Bearer opaque-token
    RS->>AS: Introspection token + xác thực RS
    AS->>ST: Tra trạng thái token và quyền đã cấp
    AS-->>RS: active + scope được cấp + aud + exp ...
    RS->>RS: Kiểm tra audience, required scope, quyền nghiệp vụ
    RS-->>C: Trả kết quả hoặc từ chối
~~~

The communication path splits into two parts:

1. **Issuance:** the AS decides which permissions **are placed into the token record** prior to issuance.
2. **Enforcement:** the RS relies solely on **verified permissions** via introspection or another trusted mechanism. The RS does not use client self-declared scopes to grant access.

A token may be short-lived, yet granted scope is normally bound to the token at issuance time. Subsequent permission changes need to be reflected via state/revocation policies, new tokens, or explicitly designed dynamic control mechanisms.

## 5. Authorization Code + PKCE: where does requested scope appear?

In the Authorization Code grant, the client specifies scope in the **authorization request**. With public applications, the client uses PKCE to protect the code exchange process.

Example URL wrapped across lines for readability (actual HTTP uses a single continuous URL):

~~~http
GET /oauth2/authorize?response_type=code
  &client_id=orders-web
  &redirect_uri=https%3A%2F%2Fshop.example.com%2Fcallback
  &scope=orders.read%20orders.write
  &state=<random-state>
  &code_challenge=<s256-code-challenge>
  &code_challenge_method=S256 HTTP/1.1
Host: auth.example.com
~~~

The AS checks the registered client, `redirect_uri`, grant, PKCE, scope, and user permissions. If the user only approves `orders.read`, the AS can bind the grant and authorization code to the narrower permissions.

The client receives the **authorization code**, then exchanges the code:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
code=<one-time-authorization-code>&
client_id=orders-web&
redirect_uri=https%3A%2F%2Fshop.example.com%2Fcallback&
code_verifier=<original-code-verifier>
~~~

Illustrative response when the AS has **reduced scope** relative to the request:

~~~json
{
  "access_token": "ot_AQ7v...random-reference",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read"
}
~~~

Because the granted scope **differs** from the requested `orders.read orders.write`, RFC 6749 requires the AS **to return the `scope` field so the client knows the actual permissions**. If the granted scope matches the request, `scope` in the token response may be omitted per RFC 6749 rules.

This is a public client example, with no client secret in the token request. With a confidential client, the AS also authenticates the client using its registered method; PKCE does not replace client authentication when it is required.

**Do not add `scope=orders.write` to the code exchange request** to escalate permissions. The authorization code's scope was already bound at the authorization step; the code exchange request must preserve exact code/client/redirect URI/PKCE bindings.

### When the user denies permissions

If the user does not approve the required permissions, the AS may deny the authorization request per protocol and policy. When a client requests two scopes and one is denied, the AS may also **grant a subset** if policy permits. The client must handle both outcomes; never show write features by default when only read permission was granted.

## 6. Client Credentials: scope granted by the AS to a service

With `client_credentials`, the client is usually a backend or autonomous service; there is no direct user consent step on every request. The AS authenticates the **confidential client** and enforces the permission limits registered for the service.

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=reports.read
~~~

The AS checks:

1. Client credentials are valid and the client is active.
2. Client is permitted to use the `client_credentials` grant.
3. Scope `reports.read` is among the permissions authorized for the client.
4. Target resource/audience is Reports API if specified.
5. Lifetime and other policy conditions pass.

The response may be:

~~~json
{
  "access_token": "ot_f7P2...random-reference",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "reports.read"
}
~~~

**Do not infer that `client_credentials` has an end-user subject.** The RS can receive `client_id=report-worker` metadata and map it to a service principal. Having the service authenticated does not permit the AS to grant arbitrary scopes.

When a client sends `scope=reports.read orders.write` while only permitted `reports.read`: the AS may grant the narrower scope if policy allows and must report the granted scope, or return an `invalid_scope` error if the request is rejected.

## 7. Scope in the token response, Token Store, and introspection

A common implementation bug is **the client receiving one scope while the Token Store or introspection represents different permissions**. The AS must ensure all layers agree on the permission set actually issued.

### 7.1. Token response

In OAuth 2.0, `scope` is a string of **space-delimited** scope values:

~~~json
{
  "access_token": "ot_example",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders.read orders.history"
}
~~~

This example does not imply APIs must support those two scopes. Scope names are an implementation contract. Order within the string should not be used as authorization information; compare by **scope set**, not substring matching. For instance, `orders.read` must not count as present in `orders.read_all`.

### 7.2. Token Store for opaque reference tokens

With the opaque reference token model, the AS can generate a random handle and store only the associated permission record:

~~~text
raw_token   = BASE64URL(CSPRNG(32 bytes))
token_index = HMAC_SHA256(as_lookup_key, raw_token)

TokenStore[token_index] = {
    client_id: "orders-web",
    subject_id: "user-42",
    grant_id: "grant-55",
    scopes: ["orders.read"],
    audiences: ["https://api.example.com/orders"],
    issued_at: t0,
    expires_at: t0 + 900 seconds,
    revoked_at: null
}
~~~

This is an **illustrative data model**, not a mandatory standard structure. The HMAC of the handle can serve as an index avoiding storing plaintext Bearer tokens, yet the HMAC key and state store must be protected. The scopes in the record are **already granted** permissions; never store the raw requested scope as though it were approved.

### 7.3. Introspection response

When the RS needs to verify an opaque token, the RS typically calls the endpoint per RFC 7662:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
~~~

The AS authenticates and **authorizes** the introspection caller, checks whether the token is active, and returns appropriate metadata:

~~~json
{
  "active": true,
  "client_id": "orders-web",
  "sub": "user-42",
  "scope": "orders.read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893456000
}
~~~

`active` is the central Boolean field of RFC 7662; other fields, including `scope` and `aud`, **are not mandatory in every response**. If the RS needs scope/audience to authorize, the AS and RS must agree on them as **mandatory data of the integration contract**; the RS must not guess permissions when required fields are missing.

If the token is revoked, expired, or the AS is not permitted to disclose status to the caller, the minimal response may be:

~~~json
{"active": false}
~~~

HTTP 200 with `active:false` is **not** a valid token. Timeouts, network errors, TLS failures, or HTTP 5xx are **verification failures**, never to be turned into `active:true`.

## 8. Scope and audience must be decided together

**Scope** answers “what is allowed to be done?”; **audience** answers “which API was the token issued for?”. Checking scope alone while ignoring audience can cause one API to accept a token issued for a different API.

Example:

| Token | Granted scope | Audience | Intended RS |
| --- | --- | --- | --- |
| A | `orders.read` | `https://api.example.com/orders` | Orders API |
| B | `billing.read` | `https://api.example.com/billing` | Billing API |
| C | `orders.read billing.read` | Needs explicit audience/resource binding for the relevant APIs | Depends on AS/RS policy |

Even if two APIs happen to use the same scope string `read`, a token intended for API A **must not** automatically work at API B. The RS must verify audience/issuer per the token contract. If the AS allows multi-audience tokens, data sharing levels, token forwarding capability, and cross-permissions must be evaluated before issuance.

**RFC 8707 — Resource Indicators for OAuth 2.0** defines the `resource` parameter for the client to specify the target resource if supported by the AS. For example, a request might contain:

~~~text
resource=https://api.example.com/orders
scope=orders.read
~~~

The AS verifies the client is allowed to use that resource and issues a token bound to the corresponding audience. `resource` is a request requiring verification, not a command forcing the AS to grant access to an arbitrary URL.

For opaque tokens, the RS usually cannot read audience from the string, so introspection must supply the audience or have an explicitly configured binding mechanism. **The AS issuing a token with the right scope yet wrong audience remains a critical security bug.**

## 9. Default scope, invalid requests, and partial grants

The AS needs to document how it handles these situations:

| Input | Valid AS decision | What should the Client do? |
| --- | --- | --- |
| Requests `orders.read`, permitted exactly that | Grants `orders.read` | Use token for read features |
| Requests `orders.read orders.write`, only read permitted | Grants `orders.read` if policy allows partial grants, **including `scope` in response** | Do not enable write features |
| Out-of-policy request and AS disallows partial grants | Returns `invalid_scope` error per context | Adjust request or handle missing permissions |
| Omits `scope` | Uses **predefined default scope** or `invalid_scope` error | Do not assume default means full permissions |
| Sends `orders.Read` instead of `orders.read` | Treated as a different name since scope is case-sensitive | Use exact published scope names |
| Sends duplicate scopes or unusual delimiters | AS normalizes per input rules or rejects; does not create extra permissions | Fix request to proper syntax |
| Granted scope does not match requested audience | AS rejects or limits per resource policy | Do not use token at another API |

Example `invalid_scope` error from the token endpoint:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{"error":"invalid_scope"}
~~~

When a scope error occurs during an **authorization request** via browser, the error delivery method can differ from the token endpoint and must follow OAuth 2.0 redirect/response rules. Never self-add permissions merely to preserve UX.

**Partial grants require a clear contract.** If a business operation requires both `orders.read` and `orders.write`, the client must not try running that operation with read permission alone. The experience may prompt the user to re-request permissions or explain that the feature is currently unavailable.

## 10. Clients must read granted scope, not rely on requested scope

After the token response, the client needs to base its behavior on **actual granted permissions**, applying the exact OAuth rules regarding the presence of the `scope` field.

Pseudocode:

~~~text
response = exchange_grant_for_token(...)
if response is OAuth error:
    handle_token_error(response)
else:
    if "scope" in response:
        granted_scope = parse_space_delimited_scope(response.scope)
    else:
        # Khi AS tuân RFC 6749 và không trả scope vì scope không đổi:
        granted_scope = requested_scope_or_default_per_grant_contract()

    store_access_token_securely(response.access_token)
    enable_feature("view_orders") only if "orders.read" in granted_scope
    enable_feature("edit_orders") only if "orders.write" in granted_scope
~~~

The pseudocode illustrates client handling when **the AS is trusted and operates per RFC**. In real systems, if the default scope or token contract is unclear, the client should use valid metadata or handle missing information safely, never defaulting to the broadest permissions.

A client cannot escalate scope on its own by:

- Modifying the `scope` value stored in memory or the UI.
- Changing an `X-Scope` header when calling the API.
- Asking the RS to “try calling first; if it works, consider it permitted”.
- Sending an access token to another API and hoping matching scope names suffice.

The Resource Server must verify scope from the accepted token, **never trusting feature flags or scope labels sent by the client itself**. Hiding buttons in the UI is user experience, not an API protection mechanism.

## 11. Refresh token: how can granted scope change?

A **refresh token**, if issued, allows the client to request a new access token without repeating all user interactions. When refreshing, the AS remains the party deciding the actual scope.

Per RFC 6749 §6:

- The `scope` parameter of a refresh request is **optional**.
- Scope requested on refresh **must not include permissions not originally granted**; it may be requested **narrower**.
- If the client omits `scope`, the request is processed with the original grant's scope per RFC 6749 rules, yet the AS must still enforce current state and policies.

For example, the original grant had `orders.read orders.write`. The client can request a token having only `orders.read` to run a read operation; it **must not** request adding `admin.manage` via refresh.

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&
refresh_token=<refresh-token-placeholder>&
scope=orders.read
~~~

For public clients, authentication/binding and refresh token protection mechanisms differ from confidential clients; modern security guidelines require anti-replay measures for refresh tokens such as rotation or appropriate sender-constraining.

### When user permissions change

If the `orders.write` permission is revoked from the user while the old access token is still valid, the AS can:

1. Revoke related tokens/grants so fresh introspection reflects inactive state.
2. Apply short-lived token policies and only issue the updated permissions on the next refresh/issuance.
3. Integrate dynamic permission checks into introspection decisions if needed, with corresponding query cost and availability trade-offs.

**Do not assume editing a scope record at the AS updates every cached introspection copy.** An RS holding an `active:true` cache and old scope may still use that result until TTL expires or it is actively invalidated.

## 12. Resource Server turns granted scope into operation permissions

The RS receives the opaque token and queries the AS via introspection. After verifying `active`, issuer, audience, expiration, and token conditions, the RS uses granted scope as the **source of granted permissions** for endpoint checks.

Example:

~~~text
GET  /api/orders/{id}   requires orders.read
POST /api/orders        requires orders.write
GET  /api/billing       requires billing.read + đúng audience Billing API
~~~

Pseudocode:

~~~text
verified = introspect_or_use_valid_cache(bearer_token)

if verified unavailable_or_untrusted:
    return 503
if verified.active != true:
    return 401
if issuer_audience_or_exp_invalid(verified):
    return 401

granted = parse_exact_scope_tokens(verified.scope)
if "orders.read" not in granted:
    return 403
if not owns_order(verified.subject_or_caller, order_id):
    return 403

return 200
~~~

In HTTP Bearer, the RS typically returns **401** when credentials are missing/invalid and **403** when the token is accepted yet lacks sufficient scope; `WWW-Authenticate: Bearer` with `invalid_token` or `insufficient_scope` may be used per RFC 6750. If the AS is unavailable and the RS has no valid cache, that is a **verification infrastructure error**, usually requiring fail closed and potentially returning 503.

### Spring Security Resource Server example

With appropriate opaque token/introspection configuration, Spring Security typically maps scopes to authorities prefixed with `SCOPE_`. Endpoint example:

~~~java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults()));
    return http.build();
}
~~~

The code above illustrates **endpoint scope enforcement**, and does not prove the framework already checks audience, issuer, or order ownership. When deploying, add validation per the **AS–RS contract**, along with data-permission checks in the service. `OpaqueTokenIntrospector`/HTTP client configuration must also use trusted AS endpoints and credentials.

## 13. How do revocation, expiration, and caching affect granted scope?

Granted scope is meaningful **only while the token remains accepted**. A token once granted `orders.write` cannot exercise that permission once expired or revoked, unless the RS is using a non-compliant cache.

~~~mermaid
stateDiagram-v2
    [*] --> Active: AS cấp opaque token với granted scope
    Active --> Expired: Hết hạn
    Active --> Revoked: Bị thu hồi
    Active --> Disabled: Grant hoặc client không còn được phép
    Expired --> [*]
    Revoked --> [*]
    Disabled --> [*]
~~~

The AS may keep the token record and mark it expired/revoked. Introspection for an inactive token returns `active:false`; the AS should not disclose metadata beyond the RS's needs.

For positive caching, the RS can apply an illustrative TTL formula:

~~~text
maximum_positive_cache_ttl = 20 seconds
clock_margin = 2 seconds

if exp provided:
    cache_ttl = max(0, min(20, exp - now - 2))
else:
    cache_ttl = short_ttl_by_contract_or_zero
~~~

If the token has 11 seconds remaining until expiration, under the example above the cache lives at most **9 seconds**. These numbers are purely illustrative, **not limits mandated by RFC 7662**.

| Situation | Safe behavior |
| --- | --- |
| AS returns `active:true`, matching scope and audience | RS may use result within policy TTL and check business permissions |
| AS returns `active:false` | RS rejects; never uses previously granted scope |
| AS revokes token while RS holds `active:true` cache | Acceptable only within agreed TTL limits and revocation lag targets |
| AS times out while RS has an **unexpired** cache | May use cache per policy, not exceeding `exp` |
| AS times out, no valid cache | **Fail closed**; never authorize based on requested scope or prior permissions |
| Introspection scope insufficient/missing required metadata | Do not escalate or guess scope; reject operations requiring permission |

The introspection cache must partition tokens by issuer/RS and metadata context if the AS returns different results per caller. Never use cached results from Orders API to authorize Billing API.

### AS availability is part of the authorization decision

With opaque tokens, the AS and Token Store are critical dependencies for verification. To reduce latency and errors:

- Configure timeouts, bounded retries, connection pooling, rate limits, and introspection latency monitoring.
- Design HA and cross-region data consistency; a token just issued in region A must be introspectable in region B per system commitments.
- Measure lag from when a scope/grant is revoked until RSs stop accepting the permission.
- Do not write Bearer tokens, client secrets, refresh tokens, or sensitive introspection contents to logs.
- Do not extend stale caches infinitely during AS outages.

## 14. Pattern for computing and storing granted scope in the Authorization Server

A design should explicitly store **requested scope** (for auditing) and **granted scope** (for token issuance), while ensuring the response and Token Store match.

~~~text
function issue_access_token(grant_request):
    client = authenticate_or_identify_client(grant_request)
    require client active
    require requested_grant_allowed(client, grant_request)
    require user_or_grant_proof_valid(grant_request)

    requested = parse_and_validate_requested_scopes(grant_request.scope)
    if scope_parameter_missing:
        requested = configured_default_scopes_or_invalid_scope(client)

    resource = validate_requested_resource(grant_request.resource, client)
    permitted = evaluate_policy(
        client=client,
        grant=grant_request,
        resource_owner=grant_request.resource_owner_if_any,
        requested_scopes=requested,
        audience=resource,
        consent=grant_request.consent_if_applicable
    )

    if policy_denies_request:
        return oauth_error("invalid_scope_or_other_relevant_error")

    granted = permitted.granted_scopes
    require granted is valid_for_resource_and_grant
    require no_scope_escalation(requested, granted, grant_request)

    token = generate_unpredictable_opaque_handle()
    save_token_record(
        token_digest=HMAC_SHA256(token_lookup_key, token),
        granted_scopes=granted,
        audience=resource,
        client=client,
        subject=permitted.subject_if_any,
        grant_id=permitted.grant_id,
        expires_at=permitted.expiry,
        status="active"
    )

    response = token_response(token, expires_in=permitted.ttl)
    if granted differs from requested_scope_according_to_OAuth_contract:
        response.scope = serialize_space_delimited_scope(granted)
    return response
~~~

Pseudocode serves to **explain architecture**, not as complete runnable code. Real OAuth errors must use **standard error codes matching each endpoint and grant**; the string `invalid_scope_or_other_relevant_error` above merely represents a categorized error-return decision.

**Do not use simple set intersection as the sole policy mechanism.** Consider interdependent required scopes, audience, consent, tenant, resource, refresh-token binding, and authorization policies. One scope may be permitted at API A yet forbidden at API B.

### Key invariants

1. **No privilege escalation:** granted scope does not exceed what was requested or the original grant's permissions, unless the protocol mechanism/flow has an explicit default-scope contract.
2. **Do not let the client alter the result:** scope in the Token Store must originate from the AS policy engine.
3. **Never return contradictory results:** token response, Token Store, and introspection must agree on the scope granted for the same token per state/policy.
4. **Do not separate scope from audience:** each permission must be valid for the resource/token being issued.
5. **Do not assume scope equals record-level permission:** the RS continues checking business conditions.
6. **Revocability:** critical permission changes must have matching revocation/token TTL/cache policies.

## 15. Case study: Orders Web application and Reports Worker service

Suppose a system includes:

- AS: `https://auth.example.com`, issuing opaque reference tokens.
- Orders API: audience `https://api.example.com/orders`, scopes `orders.read`/`orders.write`.
- Reports API: audience `https://api.example.com/reports`, scope `reports.read`.
- `orders-web`: client using Authorization Code + PKCE for users.
- `reports-worker`: confidential client using Client Credentials.

### Scenario A: User only approves read permission

1. `orders-web` requests `orders.read orders.write`.
2. AS authenticates/authorizes the user and checks policies; user approves only `orders.read`.
3. AS issues token `A` with `scope=orders.read` and Orders API audience, including `scope` in the token response because actual permissions differ from requested.
4. Client enables only read features. When calling `GET /orders/123`, RS introspects token `A` and verifies order ownership.
5. If the client calls `POST /orders`, RS rejects because the token lacks `orders.write`, typically returning HTTP 403.

### Scenario B: Service requests scope beyond permissions

1. `reports-worker` successfully authenticates to the AS, requesting `reports.read orders.write`.
2. AS sees `orders.write` is not in the client/resource policy; AS rejects with `invalid_scope` or grants only `reports.read` if the contract supports partial grants.
3. The client cannot use successful authentication to self-add rejected scopes.

### Scenario C: Using a token with the right scope yet wrong audience

Token `A` carries `orders.read` and the Orders API audience. If another API has an endpoint also requiring the `orders.read` scope string, it still **must not accept the token** if the audience does not match. This is why scope and audience checks must go together.

### Scenario D: Revoking write permission after token issuance

A token `B` was issued with `orders.read orders.write`. An administrator revokes the user's write permission. The AS must apply policies to block token `B` within the committed revocation window (e.g., invalidating the token/grant or relying on short-lived tokens per policy). An RS caching introspection may not see the change immediately, so TTL must be bounded and revocation lag monitored.

### Scope issuance test matrix

| Request / condition | Expected outcome |
| --- | --- |
| Requested scope within policy and consent | AS grants exact scope set and stores consistently |
| Client requests scope beyond permissions, AS allows partial grant | AS grants narrower set and **returns actual `scope`** |
| Client requests scope beyond permissions, AS disallows partial grant | AS rejects with appropriate error code (typically `invalid_scope`) |
| Client omits `scope` | AS uses predefined default or returns `invalid_scope` |
| Client requests scope with different casing | AS treats scope names case-sensitively per standard, does not equate them |
| Client Credentials authenticated yet requests another API's permissions | AS restricts/rejects per client, grant, resource |
| Authorization Code + PKCE reused or wrong verifier | AS does not issue token even if requested scope is valid |
| Refresh token requests scope not granted in original grant | AS rejects; no escalation |
| Opaque token has right scope yet wrong audience at RS | RS rejects token |
| Token `active:true` lacks required scope at endpoint | RS rejects operation, typically HTTP 403 |
| Token expired or revoked | Introspection returns `active:false`, RS rejects |
| AS disconnected, RS has no valid cache | RS fails closed; never relies on requested scope |
| Token response and introspection return different scopes for the same token | Alert integration/state bug; never grant broader permissions |

## 16. Production design checklist

1. **Scope catalog:** Does each scope have a clear name, meaning, target API, allowed operations, and owner?
2. **Client Registry:** Are scopes and grants restricted by client/tenant?
3. **Policy/consent:** Does the AS compute granted scope from user permissions and policy rather than copying the client's request directly?
4. **Default/partial grant:** Are there rules for missing scope and subset approval, plus how the client detects them?
5. **Format:** Are scopes handled case-sensitively, space-delimited, and compared via exact set match?
6. **Resource binding:** Are scopes bound to audience, issuer, and resource indicators if supported?
7. **Storage/response:** Do Token Store, token response, and introspection represent a consistent set of granted scopes?
8. **Refresh:** Is escalating scope beyond the approved grant prohibited and refresh token binding checked?
9. **Resource Server:** Does it verify `active`, audience, expiration, required scope, and business permissions?
10. **Revocation/availability:** Are cache limits, revocation lag, fail closed, and introspection error monitoring in place?
11. **Privacy:** Is putting personal data in scope names or unnecessarily logging tokens/introspection avoided?
12. **Testing:** Are rejected scopes, partial grants, insufficient scopes, wrong audiences, refresh escalation, expiration, and AS outages tested?

When the AS issues an opaque access token, **granted scope is a verified and persisted authorization decision**, not a client suggestion. The RS trusts data from the AS via a valid verification mechanism, then allows an operation only when **the token is valid, has the right audience, holds sufficient required scope, and is permitted on the specific resource**.

## Standard reference documents

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): especially §3.3 (access token scope), §4.1 (authorization code), §4.4 (client credentials), and §6 (refreshing an access token).
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer token verification, `invalid_token`, and `insufficient_scope` at the RS.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): binding authorization codes with PKCE.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): RS verifying token state and receiving granted scope/metadata.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): how the AS revokes tokens/grants per policy.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): identifying target resources of an access token.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth 2.0 security and anti-abuse recommendations.
