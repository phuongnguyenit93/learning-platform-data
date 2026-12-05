# Checking Permission Scopes

In OAuth 2.0, **scope** describes the permission range granted to a client to access resources, such as reading orders or updating inventory information. An **opaque access token** is usually just an unpredictable secret string; the Resource Server cannot read scopes from the string's format. To decide whether a request may be executed, the Resource Server must verify the token via the Authorization Server's **introspection** or an equivalent trusted state mechanism, and then enforce **each API/endpoint's scope policy**.

**Checking permission scopes is not merely searching for a substring in the token.** A request must pass multiple layers: active token, right issuer and audience, right token usage method, sufficient required scope, and sufficient permissions on **the specific business object**. A token with `scope=orders:read` does not automatically permit reading all orders across all tenants; a token with `scope=orders:write` does not automatically permit transferring funds or editing customer details if those permissions are not defined.

This lesson focuses on the **checking permission scopes** workflow in the *Scopes* chapter of the token security system: scope semantics under OAuth 2.0, how the Authorization Server grants scopes, how the Resource Server checks via RFC 7662, the `insufficient_scope` error, distinguishing scope from audience and business permissions, along with caching, revocation, and fail-closed strategies.

## 1. What is scope and what is it not?

Under OAuth 2.0 (RFC 6749, Section 3.3), scope is a list of **permission strings (scope tokens) separated by ASCII spaces**. Each string is a permission identifier whose meaning is agreed upon between the Authorization Server and Resource Server.

For example:

```text
orders:read
orders:write
inventory:read
customers:export
```

A client may request multiple scopes:

```text
scope = "orders:read inventory:read"
```

However, **the scopes a client requests are not automatically the scopes the client is granted**. The AS must evaluate the authorization grant, client, consent, identity, resource, and policy to decide actual permissions.

### 1.1. What OAuth 2.0 specifies

- Scope is represented as a **string of scope tokens**, separated by spaces (space-delimited).
- **Scope tokens are case-sensitive.** `orders:read` and `Orders:Read` are two distinct values unless the contract defines a custom mapping.
- **Order inside the scope string does not matter** for the permission set; `orders:read orders:write` and `orders:write orders:read` contain the exact same two scope names.
- **The meaning of each scope token is defined by the Authorization Server/Resource Server.** OAuth 2.0 assigns no default permissions to `read`, `write`, or scope names containing `:`.
- The AS may reject or grant a **narrower scope** than requested according to standard rules and policy; the client must read the permissions actually granted.

In RFC 6749, a scope token is defined by allowed ASCII characters; tokens may contain `:`, `/`, `.`, and certain other characters, but never spaces *inside* a single scope token. Characters such as colons carry no automatic hierarchical semantics.

### 1.2. What scope does not decide on its own

| Concept | Question it answers | Example |
|---|---|---|
| **Scope** | Which **type of action** is the access token allowed to perform? | `orders:read`, `orders:write` |
| **Audience/resource** | Which **API is the token intended for**? | `orders-api` |
| **Subject** | Which subject is the token associated with per grant? | `sub=user-123` or service client |
| **Client ID** | Which client received the token? | `client_id=orders-portal` |
| **Tenant/organization** | Which organizational domain does the data belong to? | `tenant=company-A` |
| **Internal roles / permissions** | What business permissions does the subject hold? | Warehouse staff only edits assigned warehouse |
| **Token status** | Can the token still be used? | `active=true`, not revoked/expired |

A secure API usually needs a combination of several columns above. **Scope is a token-level permission grant, not the entire business authorization model.**

## 2. How are scopes decided at the Authorization Server?

Suppose client `orders-portal` requests scopes `orders:read orders:write` for `Orders API`. The issuance process should not copy the raw request string directly into the token, and instead must evaluate constraints:

1. **Valid registered client:** which scopes is the client allowed to request?
2. **Valid authorization grant:** is the request based on an authorization code, refresh token, client credentials, or another grant?
3. **Permissions and consent:** has the user consented or does organizational policy allow that scope?
4. **Audience/resource:** is the granted scope meaningful and permitted at the target API?
5. **Risk policy:** do the client, tenant, session, and operation meet security conditions?
6. **Effective range:** if not all requested scopes can be granted, the AS must restrict or reject per contract.

One mental model is:

```text
effective_scopes =
    requested_scopes
    ∩ scopes_allowed_for_client
    ∩ scopes_authorized_by_grant_or_consent
    ∩ scopes_allowed_for_resource
    ∩ current_security_policy
```

This is a **set-intersection model for understanding the design**, not a mandatory algorithm for every Authorization Server. An implementation may reject the whole request if it exceeds allowed scopes, rather than silently trimming it. What must be ensured: **never issue permissions exceeding the permitted grant and policy**.

### 2.1. Example: requested scope differs from granted scope

Client sends an authorization request:

```http
GET /authorize?response_type=code&client_id=orders-portal&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&scope=orders%3Aread%20orders%3Awrite&state=<random-state>&code_challenge=<pkce-challenge>&code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
```

The user or policy approves only `orders:read`. After the client exchanges the authorization code using valid PKCE, the AS may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "AT-opaque-orders-read",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
```

The client **must not continue assuming** that `orders:write` was granted merely because it was originally requested. When granted scope differs from requested scope, OAuth 2.0 rules require the AS to reflect the actual range via the `scope` field in the token response. If the `scope` field is absent, the client may only interpret it according to standard token response semantics and AS-supported contract; never assume an arbitrary scope.

### 2.2. Issuing an opaque token with scope metadata

An **illustrative** record model at the Authorization Server:

```json
{
  "token_fingerprint": "<server-side-hmac>",
  "token_kind": "access_token",
  "client_id": "orders-portal",
  "grant_id": "grant-456",
  "subject_id": "user-123",
  "audience": ["orders-api"],
  "scopes": ["orders:read"],
  "status": "ACTIVE",
  "expires_at": 1796461800
}
```

This is not a mandatory OAuth 2.0 schema. The AS can store scopes as a set, string, or suitable structure, yet when exporting metadata per RFC 7662, `scope` uses a space-delimited string. A random opaque token **does not need to carry the raw scope list inside itself** for the Resource Server to verify permissions via introspection.

## 3. Flow where the Resource Server checks scopes via introspection

Suppose `Orders API` protects endpoint `GET /orders/123`, requiring `orders:read`. A client sends an opaque access token to the API.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Orders API / Resource Server
    participant A as Authorization Server
    participant S as Token State Store
    C->>R: GET /orders/123 + Bearer AT1
    R->>R: Xác định scope cần có: orders:read
    R->>A: POST /introspect token=AT1 (RS xác thực riêng)
    A->>S: Kiểm tra AT1, grant, TTL, revoke và metadata
    S-->>A: active, scope, aud, sub...
    A-->>R: active=true, scope="orders:read", aud="orders-api"
    R->>R: Kiểm tra active và audience trước scope
    R->>R: So scope được cấp với scope yêu cầu
    R->>R: Kiểm tra quyền user/tenant trên order 123
    R-->>C: 200 nếu đủ mọi điều kiện; không thì 401/403
```

### 3.1. Client calls API using Bearer access token

```http
GET /orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer AT1-opaque-value
```

Token shape or length alone **does not** tell the API whether the token was granted `orders:read`. Nor may the API trust `scope` from query strings, request bodies, or headers attached by the client as permission proof.

### 3.2. Resource Server calls introspection

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=AT1-opaque-value&token_type_hint=access_token
```

This is a **Resource Server → Authorization Server** request under RFC 7662. The `token` field is the access token to verify; `token_type_hint` is only a lookup hint. The Basic header in the example is **the Resource Server's credential**, not the credential of the client calling the business API. The AS must authenticate and authorize introspection callers; never expose metadata for arbitrary tokens to just anyone.

### 3.3. Response with granted scopes

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "client_id": "orders-portal",
  "sub": "user-123",
  "token_type": "Bearer",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1796461800
}
```

The Resource Server must verify:

1. The response comes from a trusted AS over a TLS connection and matches the contract.
2. `active` is **boolean `true`**, not string `"true"`.
3. `aud` contains `orders-api`; the token was not issued for another API.
4. `scope` contains the exact `orders:read`.
5. The token is still within its lifetime and does not violate sender constraints if applicable.
6. The subject and tenant are permitted to read **order 123** in the business system.

**HTTP 200 from introspection does not mean the access token is valid.** An HTTP 200 response can be `{"active":false}`. Even `active:true` does not mean the token has sufficient scope or the right audience.

## 4. Reading and matching scopes according to standard

The scope string in OAuth 2.0 is a **space-delimited list of scope tokens**, not a prose paragraph to search for substrings.

### 4.1. Check using a token set, do not use `contains()`

Wrong:

```javascript
const granted = "orders:read-all";
const allowed = granted.includes("orders:read"); // true: cấp quyền sai!
```

Right: **split scope tokens and check exact membership**:

```javascript
function hasScope(grantedScopeString, requiredScope) {
  if (typeof grantedScopeString !== "string") return false;
  if (typeof requiredScope !== "string") return false;
  const granted = new Set(grantedScopeString.split(" "));
  return granted.has(requiredScope);
}

hasScope("orders:read orders:write", "orders:read"); // true
hasScope("orders:read-all", "orders:read");           // false
hasScope("Orders:Read", "orders:read");               // false
```

The snippet above illustrates **exact scope name matching**; it does not yet handle token authentication, RFC syntax checks, empty strings/extra spaces, or audience verification. In production, **validate the scope list** before inserting into a `Set`.

### 4.2. Case-sensitivity is a critical requirement

```text
orders:read  != Orders:Read
orders:read  != orders:Read
orders:read  != orders:read-all
orders:read  != orders:read:own
```

OAuth 2.0 defines scope tokens as **case-sensitive**. Do not call `toLowerCase()` to normalize token permissions unless both AS/Resource Server have an explicit custom scope contract; in standard OAuth, changing letter case can allow unintended tokens through.

### 4.3. Colons do not create automatic hierarchy

The following names are **independent scopes** unless the contract defines relationships:

```text
orders:read
orders:write
orders:read:own
orders:read:any
orders:*
```

Do not infer automatically that:

- `orders:write` inherently includes `orders:read`.
- `orders:*` is a wildcard covering every scope starting with `orders:`.
- `orders:read:any` always allows accessing every tenant.

A system may **deliberately define** scope inheritance or wildcard rules, but must implement them as **explicit policy, security-reviewed and thoroughly tested**. Without such rules, match exact tokens.

### 4.4. Ordering, duplicates, and invalid syntax

Because scope is a set of permissions, the following two strings have the same semantics when scope names are identical:

```text
scope = "orders:read orders:write"
scope = "orders:write orders:read"
```

**Do not compare the entire raw scope string literally** to decide sufficiency. You can turn the list into a set to ignore ordering. However, distinguish:

- **Delimiter:** ASCII space `U+0020`, not commas, semicolons, or arbitrary Unicode whitespace by default.
- **Empty scope tokens:** detect strings with consecutive spaces, leading/trailing spaces, or disallowed characters; handle per parser/contract.
- **Duplicate scope names:** can be normalized into a single set element; log anomalies when needed, never multiply permissions because a token appears twice.
- **Unknown scope names:** do not guess similar names; accept only names in endpoint policy.

Note: RFC 6749's scope-token syntax is restricted to allowed ASCII character ranges; space is strictly the delimiter. The API and AS must agree on the parser, especially when proxies or libraries auto-normalize.

## 5. ANY-of, ALL-of rules and compound conditions

An endpoint may require one scope, multiple scopes **simultaneously**, or one of several scopes. This is an **API policy**, not a behavior automatically generated by OAuth 2.0.

### 5.1. ALL-of: must have every required scope

For example, `POST /orders/123/approve` requires:

```text
required_scopes = {"orders:write", "orders:approve"}
```

If the token only has `orders:write`, the API **must deny** because `orders:approve` is missing.

```text
ALLOW_BY_SCOPE = all(required_scope in granted_scopes
                     for required_scope in required_scopes)
```

### 5.2. ANY-of: has at least one matching scope

For example, an API supports two permission types:

```text
required_any = {"reports:read:own", "reports:read:all"}
```

A token carrying `reports:read:own` may pass the **scope step**, yet the API must still restrict reports to **the requesting subject itself**. A token carrying `reports:read:all` may be evaluated under a broader data policy, yet does not automatically bypass tenant/organization boundaries.

```text
ALLOW_BY_SCOPE = any(required_scope in granted_scopes
                     for required_scope in required_any)
```

### 5.3. Combining scopes with ABAC/RBAC

A realistic authorization expression may be:

```text
allow =
    token.active
    AND correct_issuer_and_audience(token)
    AND has_scope(token, "orders:write")
    AND subject.belongs_to_tenant(order.tenant_id)
    AND subject.can_edit_order(order.id)
    AND order.status in allowed_edit_states
```

**Scope is a necessary condition in APIs requiring scopes**, yet not necessarily a sufficient condition. Checking scope does not replace **object-level authorization** and attribute-based (**ABAC**) or role-based (**RBAC**) permissions.

## 6. Scope and audience: two separate checkpoints

A common risk in microservices is **a token issued for API A being accepted by API B** just because both use a scope name like `read`.

### 6.1. Orders API and Payments API example

The AS issues an opaque token:

```json
{
  "active": true,
  "aud": "orders-api",
  "scope": "orders:read",
  "client_id": "orders-portal",
  "exp": 1796461800
}
```

The client sends this token to `Payments API`. Even if that API has an endpoint also requiring read permission, **Payments API must reject it because the audience does not match**. Do not replace `aud` with scope, and never assign all tokens with scope `read` to every Resource Server.

### 6.2. Why design scopes per resource?

Naming like `orders:read` and `payments:read` reduces confusion compared to plain `read` or `write`. However, **good naming does not replace audience verification**. Different API resources may intentionally share certain scopes; even then, the system must verify which resource the token was issued for.

RFC 8707 provides the `resource` parameter to specify the Resource Server in authorization/token requests where supported by the AS. The AS must evaluate scopes within the **permitted resource/audience context** and issue tokens only for appropriate targets.

### 6.3. Multi-tenant authorization

If a token has `scope=orders:read` and `aud=orders-api`, the question remains: **which tenant does the order belong to?**

- The AS can attach tenant to trusted metadata and restrict scopes/grants per tenant.
- The API can query subject/tenant permissions in the business system.
- The endpoint must verify that the resource belongs to a tenant the subject/client is allowed to access.

Never trust `tenant_id` from the client's query/body instead of a verified binding. Never use a tenant-like scope name as sole proof of access to all of a tenant's data.

## 7. Scope info in RFC 7662: optional field and `active:false`

In an introspection response, **`active` is a required field**. The **`scope` field is optional**, describing the token's permission range if disclosed by the AS.

### 7.1. Active token with scope

```json
{
  "active": true,
  "token_type": "Bearer",
  "scope": "orders:read",
  "aud": "orders-api",
  "exp": 1796461800
}
```

An API requiring `orders:read` can continue checking other conditions.

### 7.2. Active token without scope

```json
{
  "active": true,
  "aud": "orders-api",
  "exp": 1796461800
}
```

This response **does not itself violate RFC 7662**, yet for an endpoint requiring `orders:read`, the API **has no proof the token contains that scope**. The safe choice is to **deny**, unless there is another trusted permission source or a specific AS/API contract designed to replace scope info.

Never assume a missing `scope` means “everything allowed”. Nor assume it is an admin user's token or an unrestricted token.

### 7.3. Inactive token

```json
{
  "active": false
}
```

This is a standard response. The Resource Server **rejects the token before inspecting scope**; the AS is not required to disclose scopes for inactive tokens. Never retain `scope` from a stale cache and use it to override a newly received `active:false`.

### 7.4. Wrong scope type or malformed values

```json
{"active": true, "scope": ["orders:read"]}
```

```json
{"active": true, "scope": null}
```

```json
{"active": true, "scope": "orders:read,orders:write"}
```

In the RFC 7662 context, `scope` is represented as a **space-delimited string**, not a JSON array. Other formats are used only when there is a **custom extension profile/contract**. If a parser accepts arrays/CSVs uncontrollably, two services may interpret permissions differently and grant wrong access.

**Never arbitrarily coerce types** from object/array/null to string and check substrings. For security-critical token metadata, schema errors must lead to safe denial and monitoring.

## 8. Handling HTTP 401 and 403: `invalid_token` vs. `insufficient_scope`

The Resource Server must distinguish an **invalid token** from a **valid token lacking permission**. RFC 6750 specifies the Bearer mechanism and defines the `insufficient_scope` error.

| Case | Meaning | Typical HTTP response from API |
|---|---|---|
| No bearer token on endpoint requiring token | Missing authentication credentials | `401 Unauthorized` |
| Introspection returns `active:false` | Token is inactive | `401` with `invalid_token` when appropriate |
| Token expired, wrong issuer/audience, or wrong usage mechanism | Token is not accepted by this API | Usually `401` |
| Token `active:true`, right audience, but missing scope | Token is valid for auth, yet **insufficient permission** | **`403 Forbidden`**, possibly `insufficient_scope` |
| Token has sufficient scope, yet subject cannot view object | Insufficient business permission | `403` or `404` per information-protection policy |
| Introspection timeout/5xx, no valid cache | Cannot verify status | Service error, e.g., `503`, **never** default to `401` |
| Introspection HTTP 401 because Resource Server misauthenticated to AS | API internal credential error | Integration/infrastructure error; do not conclude user token was revoked |

### 8.1. Missing token example

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
```

### 8.2. Invalid token example

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

### 8.3. Valid token with insufficient scope example

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:write"
```

The `scope` parameter in the header is a **hint about the required scope** when appropriate. RFC 6750 allows the Resource Server to indicate the required scope; it need not expose the full internal authorization structure to every caller. If an endpoint has complex policy branches, limit returned details so roles, resources, or user states are not leaked.

**Never let the client modify the token or add `scope=orders:write` to an API request to bypass `insufficient_scope`.** The client must run an appropriate authorization flow if it needs new permissions; a plain refresh grant must not expand beyond granted permissions.

## 9. Scope and refresh tokens: never escalate permissions on refresh

In OAuth 2.0, a refresh token lets a client obtain a new access token without making the user re-authorize every time a token expires. However, **a refresh token does not allow the client to expand its permission range**.

### 9.1. Refresh grant illustration

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<opaque-refresh-token>&scope=orders%3Aread
```

The AS checks the client, RT status, grant, lifetime, rotation/sender constraints per policy, and **granted scope range**. Under RFC 6749, scopes requested in a refresh grant **must not exceed the originally granted range**; if the client omits scope, the default semantics rely on the originally granted range, though the AS can still apply current policy to reject or restrict permissions.

For example:

```text
Grant ban đầu:          orders:read
Refresh xin:            orders:read
Kết quả được phép:      cấp AT mới với orders:read nếu grant còn hợp lệ

Grant ban đầu:          orders:read
Refresh xin:            orders:read orders:write
Kết quả:                TỪ CHỐI yêu cầu nâng quyền
```

If the user needs `orders:write`, the application must obtain a **new authorization grant or valid grant update** per the AS's model, never silently widening scopes with an old RT.

### 9.2. Permissions narrowed after a grant was issued

Suppose an administrator revokes an employee's write permission. Even if the old refresh token is still unexpired, the AS can check current policy and:

- Issue a new access token with narrower scopes, if the contract allows.
- Deny refreshing or require re-authorization.
- Revoke related grants/RTs/ATs if policy requires locking permissions.

**Access tokens issued before scope reduction do not automatically lose permissions just because a new token was downscoped.** To restrict already-accepted permissions, use revocation/introspection state or appropriate dynamic business permission checks; API caches can still introduce latency.

## 10. Pseudocode for checking scopes at the Resource Server

The following is **architectural pseudocode**. In real products, introspection calls, TLS, client authentication, sender proofs, scope parsing, and business permissions must be implemented using trusted libraries and policies.

```text
authorize_request(http_request, required_scope, object_id):
    token = extract_single_bearer_token(http_request)
    if token missing_or_malformed:
        return HTTP_401

    result = introspect_or_reuse_current_verified_cache(
        token,
        configured_authorization_server,
        resource_server_credentials
    )

    if result.network_error or result.http_5xx or result.http_429:
        return HTTP_503
    if result.introspection_client_auth_failed:
        audit_internal_credential_failure()
        return HTTP_503
    if result.http_status != 200 or malformed_json(result.body):
        return HTTP_503

    meta = result.body
    if type(meta.active) != BOOLEAN:
        return HTTP_503
    if meta.active == false:
        return HTTP_401

    if not trusted_issuer_and_expected_audience(meta, "orders-api"):
        return HTTP_401
    if not valid_expiry_and_token_type(meta):
        return HTTP_401
    if sender_binding_required(meta) and not verify_current_proof(http_request, meta):
        return HTTP_401

    if type(meta.scope) != STRING:
        return DENY_MISSING_OR_INVALID_SCOPE
    granted = parse_and_validate_oauth_scope_tokens(meta.scope)
    if granted malformed:
        return DENY_INVALID_SCOPE_METADATA

    if not granted.contains_exact(required_scope):
        return HTTP_403_INSUFFICIENT_SCOPE

    if not principal_can_access_object(meta.subject, object_id):
        return HTTP_403_OR_404_BY_POLICY

    return ALLOW
```

Here, `active:true` is a **necessary condition**, yet the API must also check audience and scope. The pseudocode requires scope because this endpoint has `required_scope`; another endpoint without required scope may have a different verification contract. Do not treat `DENY_MISSING_OR_INVALID_SCOPE` as a single RFC-mandated error code: the API can distinguish token/contract errors by situation.

### 10.1. Java example: parsing scopes into a permission set

The following example focuses on **syntax and exact matching**, excluding token authentication. It permits only ASCII characters valid for RFC 6749 scope-tokens, without Unicode normalization or using commas as delimiters.

```java
import java.util.Arrays;
import java.util.Collections;
import java.util.HashSet;
import java.util.Set;

public final class OAuthScopes {
    private OAuthScopes() {}

    public static Set<String> parse(String input) {
        if (input == null) {
            throw new IllegalArgumentException("Missing scope");
        }
        if (input.isEmpty()) {
            return Collections.emptySet();
        }
        String[] tokens = input.split(" ", -1);
        Set<String> result = new HashSet<>();
        for (String value : tokens) {
            if (value.isEmpty() || !isValidScopeToken(value)) {
                throw new IllegalArgumentException("Malformed scope string");
            }
            result.add(value); // exact case-sensitive equality
        }
        return Collections.unmodifiableSet(result);
    }

    private static boolean isValidScopeToken(String token) {
        for (int i = 0; i < token.length(); i++) {
            char c = token.charAt(i);
            boolean valid = c == '!' ||
                    (c >= '#' && c <= '[') ||
                    (c >= ']' && c <= '~');
            if (!valid) return false;
        }
        return true;
    }

    public static boolean hasAll(Set<String> granted, Set<String> needed) {
        return granted.containsAll(needed);
    }

    public static boolean hasAny(Set<String> granted, Set<String> alternatives) {
        return alternatives.stream().anyMatch(granted::contains);
    }

    public static void main(String[] args) {
        Set<String> granted = parse("orders:read inventory:read");
        System.out.println(granted.contains("orders:read")); // true
        System.out.println(granted.contains("orders:write")); // false
        System.out.println(granted.contains("Orders:Read"));  // false
        System.out.println(hasAll(granted, Set.of("orders:read"))); // true
    }
}
```

**Notes:**

- `Set.contains` checks exact scope names, not substrings.
- `String.split(" ", -1)` detects empty parts from extra spaces; the example deliberately **rejects** malformed data rather than silently fixing it.
- Character rules follow the ASCII ranges in the `scope-token` definition; systems may have **stricter** naming rules.
- `Set.of(...)` requires Java 9 or later; on Java 8, replace with an equivalent set constructor.
- The example does not yet verify `active`, audience, expiry, client/grant state, or business permissions—all remain mandatory per API policy.

## 11. Caching introspection results containing scopes: benefits and risks

With opaque tokens, calling the AS to introspect on every API request adds a network round-trip. The Resource Server can cache `active:true` results along with `scope` and `aud` to reduce load, yet **a scope cache is a time-bounded permission decision cache**, not permanent storage of permission lists.

### 11.1. Positive caching

Suppose the AS returns:

```json
{
  "active": true,
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1796461800
}
```

Positive TTL can be bounded:

```text
cache_ttl = min(policy_cache_ttl, max(0, token_exp - now))
```

Suppose the cache policy is **15 seconds** and the token only has **4 seconds** left: do not cache the positive result past 4 seconds. If `exp` is absent, use a separate bounded TTL or reject under a contract requiring known expiration.

Cache keys should bind **token + trusted AS issuer + Resource Server/appropriate policy context**. Use a fingerprint/HMAC to avoid storing raw bearer tokens in easily observable keys. Do not carelessly share a Payments API introspection result with Orders API if caller/audience info is scoped by the AS per Resource Server.

### 11.2. Stale cache after permission changes

For example:

```text
09:00:00  AS introspect AT1: active=true, scope="orders:read orders:write"
09:00:01  Orders API cache kết quả trong 30 giây
09:00:05  Quản trị viên thu hồi quyền ghi
09:00:06  API vẫn còn cache active=true với orders:write
09:00:31  Cache hết hạn, introspection mới phản ánh policy/revoke
```

If the system must invalidate `orders:write` within at most **5 seconds**, a 30-second cache as in the example is **unsuitable** unless there is reliable invalidation or the API re-checks at the time of sensitive operations.

To reduce revocation lag, shorten TTL, emit cache-eviction events, or check dynamic permissions. The AS revoking a grant **does not automatically alter every `active:true` result cached by the API**.

### 11.3. Introspection errors: never allow access using expired cached scopes

If the AS times out, returns `5xx`, or cannot verify the token:

- Only use **unexpired** positive cache if policy permits.
- Never extend TTL just to preserve availability.
- Do not treat AS errors as confirmed `active:false`; that is a **verification error**, which must be handled separately.
- If no unexpired result exists, **fail closed** and return an appropriate service error, e.g., `503`.

This rule is especially critical for sensitive scopes such as `payments:create` or `admin:manage`. A token whose scope was cached long ago is not eternal proof.

## 12. Revocation, client disabling, and granted scopes

### 12.1. Revoking access tokens

The AS can mark an opaque access token `REVOKED` and subsequent introspection returns:

```json
{"active": false}
```

The Resource Server must reject **before checking scopes**. The fact that the token previously had `scope=orders:read` does not let it bypass `active:false`.

### 12.2. Revoking refresh tokens or grants

Revoking a refresh token prevents the client from using that RT to get new ATs. However, **already-issued access tokens may remain valid** if AS policy does not link RT revocation to existing ATs. If rapid permission lockouts are required, use AT revocation, grant-state gating, or appropriate invalidation policies.

### 12.3. Client disabled

If `client_id=orders-portal` is disabled, the AS should block new token issuance per policy. Whether already-issued access tokens immediately become `active:false` depends on the **token-state mechanism** the product chooses: direct revocation, client-state gating, or blocking issuance only. The Resource Server should not infer client status from `client_id` alone.

### 12.4. Do not rely on client scopes in place of token scopes

A client may be configured **allowed to request** `orders:read` and `orders:write`, while a specific token was only granted `orders:read`. The Resource Server must check the **scopes attached to that specific token**, not take the client's maximum `allowed_scopes` list and treat all of them as token permissions.

## 13. Scope across opaque vs. JWT token models

| Aspect | Opaque access token | Signed JWT access token |
|---|---|---|
| Where scope metadata lives | Usually stored at AS/token store | May reside in JWT claims |
| How the API retrieves scopes | Introspection/trusted state source | Read only after verifying signature, algorithm, issuer, audience, expiry, and profile |
| Permission range | Must be granted per grant and policy | Same |
| Needs audience check? | Yes | Yes |
| Needs object-level permission check? | Yes | Yes |
| Scope changes after issuance | AS can revoke/change state; API affected by cache | Usually needs short TTL or extra state/revocation mechanism |

Do not mistake a **three-part dot-separated token** for proof of valid scopes: a JWT must be fully verified before trusting claims. Conversely, an opaque token may have valid `scope` in AS metadata, yet the API must still introspect to know whether the token is active.

**Do not use an OIDC ID token to call APIs** just because the ID token contains a scope-like attribute. An ID token represents authentication results for the client, whereas APIs require an access token per the OAuth contract.

## 14. Practical scenario: multi-permission, multi-tenant API

A platform has `Orders API`, `Payments API`, and three user groups:

- **Sales representatives:** allowed to read orders in their own tenant.
- **Team leads:** allowed to approve orders within their assigned scope.
- **Finance:** permitted to process payments via Payments API when policies are met.

Assumed contract:

```text
GET  /orders/{id}          -> scope orders:read
POST /orders/{id}/approve  -> scope orders:approve
POST /payments             -> scope payments:create

Mỗi request còn phải đúng audience, tenant và object-level policy.
```

AS issues an opaque token to `sales-portal`:

```json
{
  "active": true,
  "sub": "employee-100",
  "client_id": "sales-portal",
  "aud": "orders-api",
  "scope": "orders:read orders:approve",
  "exp": 1796461800
}
```

| Request | Scope check | Additional check | Result |
|---|---|---|---|
| `GET /orders/123` in subject's tenant | Has `orders:read` | Right audience, tenant, read permission | Allow |
| `GET /orders/999` in another tenant | Has `orders:read` | **Wrong tenant** | Deny despite sufficient scope |
| `POST /orders/123/approve` within limit | Has `orders:approve` | Is subject allowed to approve this order? | Allow if conditions met |
| `POST /orders/555/approve` outside assigned scope | Has `orders:approve` | **Insufficient business permission** | Deny |
| `POST /orders/123` needing `orders:write` | **Missing scope** | No write permission granted | 403 / `insufficient_scope` |
| `POST /payments` using Orders token | Scope lacks `payments:create` | **Wrong audience** | Deny at Payments API |
| Calling Orders API after AT revoked | No need to check scope | `active:false` | 401 / `invalid_token` |
| AS outage and cache TTL expired | No trusted fresh scope | Cannot verify token | Fail closed / service error |

This scenario shows that **scope is a token-level authorization barrier**, yet insufficient to decide a multi-tenant request or an action with approval rules.

## 15. Scope-checking test matrix

A test suite should cover both the **AS token issuance** path and the **Resource Server token consumption** path:

| Test case | Input | Expectation |
|---|---|---|
| Valid scope | `scope="orders:read"`, request needs `orders:read` | Passes scope step |
| Missing scope | `scope="orders:read"`, needs `orders:write` | Deny, usually `403 insufficient_scope` |
| Fake substring | `scope="orders:read-all"`, needs `orders:read` | Deny |
| Different case | `scope="Orders:Read"`, needs `orders:read` | Deny |
| Reversed order | `scope="orders:write orders:read"` | Does not alter the scope set |
| Duplicate scope | `scope="orders:read orders:read"` | Normalize or handle per parser, never multiply permissions |
| Extra space/Unicode whitespace | `scope="orders:read  orders:write"` or tab | Parser handles strictly per contract, never infers permissions |
| Comma-separated scope string | `scope="orders:read,orders:write"` | Do not treat as two scopes by default |
| Wildcard scope | `scope="orders:*"` | Does not cover `orders:write` by default |
| API requiring two scopes | Granted has only one of the two | Deny under ALL-of policy |
| API allowing two options | Granted has one name in ANY-of | Passes scope step, still checks business permissions |
| Wrong audience | Token has right scope but `aud=payments-api` | Orders API denies |
| Wrong tenant | Right scope, object in another tenant | Deny |
| Introspection `active:false` | Response has no scope | Reject token |
| Introspection missing `scope` | Active yet endpoint requires scope | Deny without trusted alternative contract |
| `scope` array/null | Wrong RFC 7662 type | Reject/schema error |
| Introspection timeout | No unexpired positive cache | Fail closed, return service error |
| Cache holds revoked scope | AS revokes/downscopes | Measure delay; past cache TTL or invalidation must deny |
| Client only asks read yet AS grants write too | Exceeds grant | Must be prevented at Authorization Server |
| Refresh asks for broader scope than grant | RT grant only has `orders:read` | AS rejects elevation |

Tests should run against **multiple AS instances and multiple Resource Servers**; also test gateway/sidecar layers to avoid inconsistent scope policies across access paths. When changing scope names, use a clear migration so one API does not interpret an old name under new permissions.

## 16. Common implementation pitfalls

**“`active:true` is enough to enter the API.”** False. An active token may have the wrong audience, lack scope, or lack permissions on the specific object.

**“Using `String.contains("orders:read")` is how to check scope.”** False. Scope `orders:read-all` contains that substring yet is not the same scope name.

**“`orders:write` inherently contains `orders:read`.”** False unless the AS/API explicitly defined and tested this relationship. OAuth 2.0 does not apply name-based hierarchy automatically.

**“`orders:*` is a standard OAuth wildcard.”** False. It is just a scope name; wildcards exist only when explicitly defined by the implementation.

**“`scope` is the user's role.”** False. Scope is a permission granted to the token/client within a grant context; the subject's roles and business permissions may differ.

**“A token with `orders:read` can read every tenant's orders.”** False. The API must check tenant and object-level permissions.

**“Scopes declared in client registration are the scopes granted to the token.”** False. A client may be allowed to request many maximum permissions, yet a specific token holds only its granted scope set.

**“A refresh token can request any new scope.”** False. A refresh grant must not elevate permissions beyond the original authorization grant.

**“When the API receives no `scope` from introspection, treat it as full access.”** False. Endpoints with required scopes need trusted proof of permission; a missing field does not mean wildcard.

**“Revoking a scope at the AS updates every API cache immediately.”** False. Positive introspection caches can retain metadata until TTL expires or invalidation arrives.

**“A long, hard-to-guess Bearer token is secure enough to skip scope.”** False. Entropy prevents token guessing, not unauthorized operations.

**“Introspection timeout means empty scope, so return 403 to the client.”** False. A timeout means **unable to verify**, distinct from an active token lacking permission. Without unexpired trusted cache, fail closed and return an appropriate service error.

## 17. Implementation checklist

1. **Define a scope catalog** per Resource Server/endpoint and grant range; scope naming rules are clearly documented.
2. **Authorization Server restricts scopes** by client, grant, consent, resource/audience, and current policy.
3. **Token response reflects actual scopes** when differing from client request; client never assumes everything was granted.
4. **Opaque tokens have trusted scope metadata** at the AS/token store, managed alongside TTL, audience, client, and revocation status.
5. **Resource Server accepts only proper access tokens**, never using refresh tokens or ID tokens as API credentials.
6. **Trusted introspection endpoint**, with TLS, caller authentication/authorization, and no raw token logging.
7. **Check `active` before scope**, then verify right issuer, audience, lifetime, and token type/sender proof if applicable.
8. **Parse scopes in proper format**, matching exact and case-sensitive; never use substrings or infer wildcards/hierarchy.
9. **Define ALL-of/ANY-of explicitly** per endpoint; never invent default permissions from scope names.
10. **Check business and tenant/object permissions** after the scope step; avoid BOLA/IDOR.
11. **Handle missing scopes per contract**: reject endpoints needing scopes when trusted permission data is absent.
12. **Distinguish 401 and 403**, using `insufficient_scope` when appropriate without exposing sensitive metadata.
13. **Refresh never increases scopes beyond the grant**; revoked permissions must be reflected via AS/token policy.
14. **Introspection cache has bounded TTL**, never exceeding `exp` or revocation targets; support invalidation when needed.
15. **AS failures never result in default permissions**; fail closed when no unexpired verification result exists.
16. **Negative tests** for fake scopes, different casing, wildcards, wrong audience, missing data permissions, and revoked tokens.

## 18. Conclusion

**Checking permission scopes** in OAuth 2.0 is the process of comparing **the set of scopes actually granted to an access token** against **the permissions required by the Resource Server at each endpoint**. With opaque tokens, this permission set is usually managed by the Authorization Server and disclosed via introspection; the Resource Server must match scopes **exactly and case-sensitively**, without substrings or inferred hierarchies from token names.

A secure access decision must combine **an `active` token, matching audience, sufficient scope, valid lifetime, sender binding if any, tenant, and business permissions on the specific object**. When permissions or state change, the system must also handle **revocation, introspection caching, and AS outages** by failing closed. Scope helps enforce **least privilege**, yet it is only one layer in the overall authorization mechanism.

**Reference standards:** RFC 6749 (OAuth 2.0, Section 3.3 on scope, Section 5.1 on token response, and Section 6 on refresh tokens), RFC 6750 (Bearer Token Usage, `insufficient_scope`), RFC 7009 (Token Revocation), RFC 7662 (OAuth 2.0 Token Introspection), RFC 8707 (Resource Indicators), RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens), RFC 9449 (DPoP), RFC 9700 (OAuth 2.0 Security Best Current Practice).
