# Username

## 1. What is username in opaque token metadata?

In OAuth 2.0, an **access token** is a credential that a client uses to access a **Resource Server (RS)**. When the token has an **opaque** format, the Resource Server cannot directly read information inside the token string; instead, it typically calls **token introspection** at the **Authorization Server (AS)** to verify validity and receive the metadata permitted for disclosure.

One metadata field that may appear in that response is **`username`**.

According to **RFC 7662 — OAuth 2.0 Token Introspection**, `username` is an **optional** field carrying a **human-readable identifier for the resource owner who authorized this token**.

For example, user `lan.nguyen` signs in to a sales application and authorizes the application to view her orders. The AS issues an opaque access token; when Orders API introspects it, the AS may return:

~~~json
{
  "active": true,
  "username": "lan.nguyen",
  "sub": "user-42",
  "client_id": "shop-web",
  "scope": "orders.read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893456000
}
~~~

In this example:

- `username` is the user identification name chosen by the system for display or contract-defined handling.
- `sub` is a machine-usable subject identifier for linking to an identity record; it is usually better suited as a durable identity key **if the AS guarantees stability and uniqueness scope**.
- `client_id` identifies the application receiving the token, **not** the user's username.
- `scope` and `aud` express granted permissions and target API; username **does not grant access on its own**.

**Key point:** `username` is **supplementary metadata**, neither a required attribute of an opaque access token nor a standalone basis for the RS to conclude that the token is valid or the user is permitted to access data.

This lesson belongs to the **Token metadata** chapter of the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module. Its focus is the meaning, issuance, and usage of `username` in OAuth 2.0 opaque tokens, connecting it to introspection, distinguishing JWTs, managing scope/audience, lifetime, revocation, caching, and fault tolerance.

## 2. Where does username appear in the OAuth 2.0 flow?

A typical Authorization Code + PKCE flow with a user:

~~~mermaid
sequenceDiagram
    autonumber
    participant U as Người dùng
    participant C as OAuth Client
    participant AS as Authorization Server / IdP
    participant ST as Token Store
    participant RS as Orders API

    C->>AS: Authorization request + scope + PKCE
    AS->>U: Xác thực và yêu cầu ủy quyền khi cần
    U-->>AS: Xác thực/đồng ý theo chính sách
    AS->>AS: Ràng buộc grant với chủ thể đã xác thực
    AS->>ST: Lưu opaque token + subject + scope + audience + exp
    AS-->>C: access_token (opaque) + token_type
    C->>RS: Authorization: Bearer opaque-token
    RS->>AS: Introspection qua HTTPS + xác thực RS
    AS->>ST: Kiểm tra trạng thái token và grant
    AS-->>RS: active + metadata, có thể gồm username
    RS->>RS: Kiểm tra issuer/audience/scope/ACL
    RS-->>C: Kết quả hoặc từ chối
~~~

In this flow, the **AS/IdP** can learn the user's account name from the authentication process. The AS may include that name in the **token record**, look it up from the identity store upon introspection, or **omit `username`** if the Resource Server does not need it.

There is no OAuth 2.0 requirement forcing an opaque token string to contain the letters of the username. A reference token can simply be a random string:

~~~text
access_token = "ot_n8gE2Q4...illustrative-random-handle"
~~~

The Client and RS **must not** attempt to split the token to infer a username. Metadata becomes trustworthy only when it comes from a **verified validation source** and is interpreted under the AS–RS contract.

## 3. Distinguishing username from sub, client_id, scope, aud, and iss

These fields serve different roles, even though they can appear together in one response:

| Field | Meaning | Should it be used as a long-term account ID? | Can it be used directly to grant permissions? |
| --- | --- | --- | --- |
| **`username`** | Human-readable identifier of the resource owner | **Not by default**; can change or collide | No, unless backed by a dedicated binding mechanism and policy |
| **`sub`** | Subject identifier of the token | **Possibly**, when scoped by issuer/tenant and a stable identity contract | Used as input for ownership/ACL checks, does not replace scope |
| **`client_id`** | Identifier of the OAuth client issued the token | Only for identifying the application | Does not prove on its own that a user has permission |
| **`scope`** | Operation permissions granted by the AS to the token | Not a user ID | RS matches against permissions required by the endpoint |
| **`aud`** | Resource Server the token was issued for | Not a user ID | RS checks that the token matches the target API |
| **`iss`** | Authorization Server issuing the token | Not a user ID | RS verifies the trust domain of the token source |
| **`active`** | Token status per introspection | Not a user ID | Important input condition, yet insufficient on its own to grant access |

For example, two tenants can both have a username `admin`:

~~~text
Tenant A:
  issuer = https://auth-a.example.com
  sub    = user-a42
  username = admin

Tenant B:
  issuer = https://auth-b.example.com
  sub    = user-b11
  username = admin
~~~

If the system stores ACLs keyed solely by `"admin"`, permissions of tenant A can be confused with tenant B. A safer linkage key can be **(verified issuer, identity-scoped subject, verified tenant)**, or a reliably mapped internal user ID. Depending on architecture, `sub` may be pairwise or differently scoped; **do not assume every `sub` from every issuer is globally unique**.

**Username is not standalone authentication proof.** A self-asserted HTTP header `X-Username: admin` does not carry the same value as `username` returned by the AS over a trusted channel, and even a trusted username does not replace audience, scope, and business permission checks.

## 4. Does RFC 7662 require returning username?

**No.** RFC 7662 specifies the `active` field as the central Boolean of a successful introspection response. `username` along with `sub`, `scope`, `client_id`, `aud`, `iss`, and `exp` are **optional metadata** under the standard.

| Response | Valid under RFC 7662 principles? | How the RS interprets it |
| --- | --- | --- |
| `{"active": true, "username": "lan.nguyen"}` | Possibly | Token is active; username can be used per contract, **insufficient to determine audience/scope if RS requires them** |
| `{"active": true, "sub": "user-42"}` | Possibly | Token is active; missing username is not automatically an error |
| `{"active": true, "client_id": "service-a"}` | Possibly | May be a service token; do not automatically assign a user |
| `{"active": false}` | Yes | Token is not accepted per trusted response |
| `{"active": "true", "username": "lan"}` | **Wrong type for `active`** | Reject, do not coerce string to Boolean true |
| `{"username": "lan"}` | Missing required `active` | Do not accept |

If an API needs a name for display, `username` may still be absent. The RS can:

- Use another display field agreed upon with the AS or an authorized identity service.
- Display a neutral label when no username is present.
- Return an appropriate business error if the feature **truly requires** this field, yet **never** fabricate a username from the access token text.

If an authorization feature relies solely on `username`, redesign it to use a stable subject identifier and verified permissions rather than forcing display-oriented metadata to become a security condition.

### How the AS returns inactive results

When a token is expired, revoked, nonexistent, or not permitted to have its status disclosed to the caller, the AS typically returns a minimal response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

**HTTP 200 does not mean the token is valid.** A `username` field, if present in a response, must never be used to override `active:false`.

## 5. Data type and semantics of username

In RFC 7662, `username` is a **JSON string**. The standard **does not mandate** an algorithm establishing uniqueness, canonicalization, stability, letter case, or usability as a login name for this field.

Some application policies may choose:

- A login name like `lan.nguyen`.
- A friendly display name like `Lan Nguyen`.
- A tenant-scoped alias.
- A display identifier that avoids disclosing email, matching RS needs.

However, those choices are **not equivalent**. A username may:

1. **Be renamed** after the token was issued.
2. **Collide** across tenants, realms, or identity systems.
3. **Contain Unicode** or account-store-specific matching rules.
4. **Contain personal information**, such as when email is used as username.
5. **Be absent** in tokens issued under grants not tied to a human resource owner.

**Do not arbitrarily normalize username with `toLowerCase()`, trimming whitespace, or stripping diacritics** and then use it for authorization. Normalization, if needed for sign-in or identity matching, must be a controlled rule at the identity store/AS and tied to a verified stable ID.

For example, two display names `Hòa` and `Hoa` can be merged if the system strips diacritics; an authorization check on the transformed string could grant access to the wrong subject.

### 5.1. Username may differ from the current name

Suppose the AS issues a token when the user holds username `lan.nguyen`. The user later renames to `lan.tran`.

- If the AS **stores a username snapshot in the token record**, introspection may continue returning `lan.nguyen` until the token expires or the record is updated.
- If the AS **looks up the current user profile** during introspection, it may return `lan.tran` with the same `sub`.
- If the RS **caches introspection results**, it may temporarily see the old value even after the AS updated it.

OAuth 2.0 does not force the AS to pick one of those two models. Therefore, **username should not be the sole key for matching data ownership**. AS and RS teams must agree on whether username is a snapshot or live value if any functionality truly depends on the freshness of the field.

## 6. At what stage does the Authorization Server establish username?

In a system with users, the AS may receive authentication results from an internal mechanism or an **Identity Provider (IdP)**. The AS must still determine the **grant**, **scope**, **audience**, and bind the token per policy.

~~~mermaid
flowchart TD
    U[Người dùng đăng nhập] --> ID[IdP / Hệ thống danh tính]
    ID --> V[AS xác minh thông tin danh tính tin cậy]
    V --> P[Policy và consent nếu cần]
    P --> T[Phát hành opaque access token]
    T --> ST[(Token / Grant Store)]
    ST --> I[Introspection endpoint]
    I --> R[Resource Server được phép]
    R --> A[Kiểm tra scope/audience/ACL]
~~~

Questions the AS should decide before putting `username` into metadata:

- Is the username source **authenticated** and linked to the right subject?
- Does the display name need to be **stored with the token** or can it be fetched when the RS needs it via an identity service?
- Which Resource Servers genuinely need the `username` field?
- Does the metadata expose email, tenant, department, or sensitive details?
- If the user renames, locks the account, or revokes consent, within what latency must RSs see the change?

The AS can **omit username** for an RS if the RS only needs `sub`, `scope`, and `aud` to verify the token. Doing so reduces duplication of personally identifiable information.

### Example Token Store model

~~~text
token = BASE64URL(CSPRNG(32 bytes))
index = HMAC_SHA256(as_lookup_secret, token)

TokenStore[index] = {
    client_id: "shop-web",
    subject_id: "user-42",
    username_snapshot: "lan.nguyen",    # tùy thiết kế
    granted_scopes: ["orders.read"],
    audience: ["https://api.example.com/orders"],
    issued_at: now,
    expires_at: now + 900 seconds,
    revoked_at: null
}
~~~

This is **internal storage pseudocode**, not an OAuth standard schema. Using a CSPRNG to generate an unpredictable reference token and HMAC as the lookup index is one viable design choice. The AS must protect the HMAC key, Token Store, and metadata query permissions.

Another design avoids storing `username_snapshot`, storing only `subject_id` and querying username from the Identity Store on introspection. That updates names faster, but adds a dependency on the identity service and requires a policy when that service fails.

## 7. Introspection response: disclose username only to an RS that needs it

Example Orders API receiving a Bearer token:

~~~http
GET /api/orders/123 HTTP/1.1
Host: api.example.com
Authorization: Bearer ot_5hJ3...random-example
~~~

The RS sends the token to the AS over **HTTPS** and authenticates with its own credentials:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
~~~

`token_type_hint` is an optional hint; it does not make the token valid or prove the subject. The AS must **authenticate and authorize the introspection caller**, never letting any arbitrary client read user metadata simply by presenting a found token.

A minimal response matching Orders API needs:

~~~json
{
  "active": true,
  "sub": "user-42",
  "scope": "orders.read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893456000
}
~~~

This response **does not include `username`**. If Orders API only needs the subject ID to check order ownership, omitting username reduces personal data copied to the RS and logs.

If a display feature needs username, the AS–RS contract may allow returning it additionally:

~~~json
{
  "active": true,
  "sub": "user-42",
  "username": "lan.nguyen",
  "scope": "orders.read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893456000
}
~~~

**Do not include username in an inactive response** or return excessive metadata to an unauthorized caller. Under RFC 7662, an AS may reject unauthorized queries or return `active:false` when not allowed to disclose state; handling must follow endpoint policy and avoid leaking information about account/token existence.

## 8. How should a Resource Server use username properly?

The RS should use `username` as a **supplementary attribute of the principal** if the AS confirmed and permitted supplying it. Typical purposes:

- Displaying the account name on an authorized admin screen.
- Adding a friendly label to an internal audit event, if purpose and retention are defined.
- Assisting user request investigations when paired with a **stable subject ID**, request ID, and appropriate log access controls.

Things **not to do**:

- Checking `username == "admin"` and automatically granting `ROLE_ADMIN`.
- Treating a username equal to an email as proof that the email was verified.
- Inferring tenant from an `@` sign or a prefix of the username.
- Using username as the authorization key on orders if it can change or collide.
- Trusting HTTP header `X-Username` or client-sent payloads instead of verified metadata.

### 8.1. Separating authentication from authorization

Suppose introspection returns:

~~~json
{
  "active": true,
  "username": "lan.nguyen",
  "sub": "user-42",
  "scope": "orders.read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com"
}
~~~

Steps at the RS:

1. **Verify validity:** `active` is Boolean `true` and the response comes from a trusted AS.
2. **Verify context:** issuer and audience match, token is unexpired, and required constraints hold.
3. **Create principal:** map a trusted subject identifier, such as `(iss, sub)`, plus optional display attribute `username` if needed.
4. **Check scope:** was `orders.read` granted by the AS?
5. **Check business permissions:** is this user permitted to read **order 123**?

Pseudocode:

~~~text
result = introspect_from_trusted_as_or_valid_cache(token)

if result is verification_unavailable:
    return 503
if result.active is not Boolean true:
    return 401
if not expected_issuer_and_audience(result):
    return 401
if not valid_expiry_and_sender_constraints(result):
    return 401

caller_id = trusted_issuer_subject_key(result.iss, result.sub)
display_name = optional_string(result.username)
principal = UserPrincipal(id=caller_id, displayName=display_name)

if "orders.read" not in exact_scope_set(result.scope):
    return 403
if not order_acl_allows_read(principal.id, order_id):
    return 403

return 200
~~~

This is pseudocode for a **user principal**. If `sub` or stable identity metadata is required by the API yet the AS omits it, the RS must not invent an ID from username. An API supporting both services and users needs a separate contract for a **service principal**.

### 8.2. Username cannot replace audience and scope

For example, a token with the right username `lan.nguyen` yet audience Payments API. Orders API **must reject it**. A token with the right username and Orders audience yet only `orders.read` **must not** call the `orders.write` endpoint.

Similarly, username does not prove the subject has permission on each record; order ownership or ACL must be verified by the RS using trusted identity and business data.

## 9. Username in Spring Security Resource Server

Spring Security supports accepting opaque tokens and using **`OpaqueTokenIntrospector`** to obtain a principal and authorities from the AS. It can be configured for a Servlet/Spring Boot application:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: ${ORDERS_RS_INTROSPECTION_ID}
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}
~~~

Introspection credentials belong solely to the **RS backend**, and must come from secure configuration/secret manager; never embed them in SPA/mobile or commit them to a repository. The example assumes the AS supports Basic; if mTLS or another method is required, configure the HTTP client and introspector accordingly.

An illustrative configuration:

~~~java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults()));
    return http.build();
}
~~~

Typically, Spring Security maps scopes from introspection into authorities of the form `SCOPE_orders.read`. **However, the configuration above does not automatically prove that application-contract audience/issuer checks were performed**. Developers must ensure required token acceptance conditions are enforced in the introspector or corresponding verification layer before authentication succeeds.

### 9.1. Reading username as an optional attribute

Example controller:

~~~java
@GetMapping("/api/orders/me")
public OrderSummary currentOrders(
        @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {
    String username = principal.getAttribute("username");
    String subject = principal.getAttribute("sub");

    // Không dùng username làm khóa phân quyền nếu nó có thể đổi/trùng.
    return orderService.getSummaryForTrustedSubject(subject);
}
~~~

This example assumes the token represents a **user**, the AS commits to returning a trusted `sub`, and `orderService` checks tenant/issuer, scope, and data access permissions. In real applications, use a **UserPrincipal** carrying verified internal user ID/tenant scope rather than passing bare `sub` without context.

`principal.getAttribute("username")` **can return null** if the AS does not provide it. Never let the application assume this name always exists. `getName()` on the principal/framework can be mapped differently depending on introspector or version/configuration; if the application needs a display name, **read the contracted field** instead of assuming `getName()` always equals `username`.

### 9.2. When custom principal mapping is needed

Pseudocode:

~~~text
function introspect_and_map(raw_token):
    verified = trusted_introspector.introspect(raw_token)
    require verified satisfies issuer, audience and time policy

    if caller_is_user(verified):
        stable_id = map_trusted_subject_to_internal_id(
            issuer=verified["iss"],
            subject=verified["sub"]
        )
        display_name = optional_nonempty_string(verified["username"])
        return UserPrincipal(stableId=stable_id,
                             displayName=display_name,
                             authorities=scopes_to_authorities(verified["scope"]))

    if caller_is_service(verified):
        return ServicePrincipal(clientId=verified["client_id"],
                                authorities=scopes_to_authorities(verified["scope"]))

    reject("unsupported_principal_contract")
~~~

This is **pseudocode**, not compilable Java. `caller_is_user` or `caller_is_service` must rely on a trusted metadata contract, not guess from whether the username string is empty.

If the AS omits `sub` yet the RS needs an internal user ID, **fix the contract to return subject** or use an authorized identity service; do not use `username` as a shortcut merely because the framework lets `getName()` return a name.

## 10. Client credentials case: no user username

An opaque access token does not always represent a signed-in user. With the `client_credentials` grant, a backend can request a token for itself:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-backend-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=reports.read
~~~

The AS can introspect the service's token and return:

~~~json
{
  "active": true,
  "client_id": "report-worker",
  "scope": "reports.read",
  "aud": ["https://api.example.com/reports"],
  "iss": "https://auth.example.com",
  "exp": 1893456000
}
~~~

**There is no `username`**, because there is no end-user resource owner to represent. The RS should not invent `username="report-worker"` and treat it as a user account. If the system wants to display "calling service," it can obtain the **client name** from a Client Registry or verified service metadata, while keeping the boundary between *service identity* and *user identity*.

**Do not use `client_id` in place of `sub`** if business data requires the subject to be a user. A service token may be allowed to read aggregate reports yet have no right to claim to be a user to view personal profiles.

## 11. Username can be leaked as personal data

Opaque tokens generally prevent anyone holding the token string from reading claims as in a JWT JWS, yet **introspection responses can expose username** to RSs and operational systems.

| Where data appears | Risk | Mitigation |
| --- | --- | --- |
| **AS/Identity Store** | Stores identities, links tokens to subjects | Strict access control, encryption, and appropriate auditing |
| **Introspection response** | Returns user names to RSs that do not need them | Caller authentication/authorization, metadata minimization |
| **RS cache** | Names can be copied and retained after renaming | Bounded TTL, cache read permissions, and refresh policy |
| **Application logs / APM** | Username or even the Bearer token can leak in traces | Do not log tokens; restrict or replace display IDs with event codes |
| **Error responses** | Leaks "account X exists" | Standard errors, do not expose username/subject to unauthorized parties |
| **Multi-tenant analytics** | Stable names can help correlate activity across tenants | Data partitioning, appropriately scoped IDs, clear retention |

If username is an **email address**, it often directly identifies a person. Even an alias username can be correlated with other events. Apply the **data minimization principle**: an RS that does not need username should not receive or store it.

Example of what not to do:

~~~text
log("Authorization: Bearer " + token)
log("introspection_response=" + all_claims)
log("username=" + username + ", email=" + email + ", token=" + token)
~~~

Alternative example:

~~~text
log({
    event: "orders_read_denied",
    request_id: "req-123",
    reason_code: "NOT_RESOURCE_OWNER",
    resource_server: "orders-api",
    timestamp: now
})
~~~

If auditing needs to tie events to a subject, use a **permission-scoped internal ID**, restrict viewers, avoid raw Bearer tokens, and set appropriate retention periods. Do not treat username as a secret, yet do not assume it is public data either.

## 12. Username, token lifetime, and user information changes

Username metadata has a lifecycle distinct from the token:

~~~mermaid
flowchart LR
    A[AS phát token cho user-42] --> T[(Opaque token còn hạn)]
    U[Người dùng đổi username] --> I[(Identity Store)]
    T --> R[Resource Server introspection]
    I --> Q{AS dùng snapshot hay tra tên hiện tại?}
    Q --> R
    R --> C[(RS cache metadata)]
    C --> V[Hiển thị tên theo dữ liệu đã được kiểm tra]
~~~

The system needs to answer:

- Is `username` in introspection a **snapshot at issuance time** or the **current** name?
- When renamed, how quickly must RSs update?
- When a token is revoked, can an RS still use a cached result containing username?
- If the IdP temporarily fails, does it keep returning `active:true` without username, or must the endpoint error per contract?

**Token TTL is not a guarantee that username stays fresh.** A 15-minute valid access token can carry a username that changed at minute 2. Conversely, a 30-second cache may keep returning the old name after the AS updated it.

If a feature requires the exact current name (for example displaying a user profile), fetch that data from a **dedicated profile service** with authentication and authorization. Do not turn introspection into a user profile API returning all personal info to every RS.

## 13. Caching introspection when responses contain username

To reduce AS load, an RS can cache positive introspection responses. However, the cache simultaneously holds a **token validity decision** and **personally identifiable metadata**.

TTL pseudocode:

~~~text
max_positive_cache_ttl = 30 seconds
clock_safety_margin = 2 seconds

if exp is provided:
    ttl = max(0, min(max_positive_cache_ttl, exp - now - clock_safety_margin))
else:
    ttl = explicitly_configured_short_ttl_or_zero

cache_key = (
    trusted_issuer,
    resource_server_id,
    expected_audience,
    HMAC_SHA256(local_cache_key, bearer_token)
)
cache_value = validated_introspection_metadata
~~~

If the token has 12 seconds left before `exp`, the maximum TTL by this formula is **10 seconds**. This is an example, not a TTL required by RFC 7662.

Requirements:

1. **Do not cache beyond token expiration** or policy-allowed duration.
2. **Do not share cached results across RS/issuer/audience**, especially when the AS filters metadata per caller.
3. **Do not put username/token in cache keys likely to appear in logs or dashboards**. If a fingerprint is needed, use a keyed design with a clear lifecycle.
4. **Do not cache timeout/5xx errors as `active:false`**; those are infrastructure failures, not negative verification results.
5. **Do not extend expired caches** to allow access when the AS loses connectivity.
6. **Do not treat cached metadata as an always-fresh username**; updating names requires a separate contract.

When a token is revoked at the AS, an `active:true` cache at the RS may remain valid for its TTL and cause a **revocation delay window**. If near-instant revocation is required, use shorter TTLs, an invalidation mechanism, or an appropriate verification architecture; changing `username` does not deactivate a token on its own.

## 14. When the AS or Identity Store is unavailable

An RS must not rely on a stale username to produce successful authentication when **valid token evidence is no longer present**.

| Case | Is there a trusted verification result? | Appropriate behavior |
| --- | --- | --- |
| `active:true` and metadata meets policy conditions | Yes | Create authentication; username optional |
| `active:true` without username | Possibly | If username is not required, proceed using verified subject/client identity |
| `active:false`, even if username exists in old data | Negative result | Reject token, typically HTTP 401 |
| `active:true` with wrong `aud`/`iss` | Token does not match RS context | Reject token |
| AS timeout, RS has valid cache within TTL | Yes, per cache policy | May use cache; still verify lifetime/scope/ACL |
| AS timeout, RS has no valid cache | No | **Fail closed**, may return HTTP 503 |
| Identity Store fails while token state can still be queried | Depends on AS contract | May omit username if optional and verification is not weakened; if trusted info is insufficient, reject |
| RS introspection credentials at AS are wrong | RS is not authenticated to AS | Do not conclude the token is invalid; fix configuration and return appropriate infrastructure error |

Distinguish **authentication errors** from **authorization errors**:

- **401:** no valid Bearer token or token rejected (bad lifetime, audience, issuer, etc.).
- **403:** valid token, insufficient scope/business permissions.
- **503** (or appropriately mapped infrastructure error): unable to verify due to AS failure, with no valid cache.

In public error responses, **do not include the subject's username in error descriptions** merely to aid debugging. Use a request ID so operations teams can look up role-restricted logs.

## 15. Opaque tokens vs. JWTs: where is username exposed?

With an **opaque reference token**, a client normally cannot read username metadata just by inspecting the token string. The RS can receive username via introspection if the AS permits it.

With a **signed but unencrypted JWT access token** (JWS), if the AS puts username into the payload, **anyone holding the JWT can generally read the payload after Base64url decoding**, even without a signing key. Signatures ensure integrity, **not content confidentiality**.

| Aspect | Opaque reference token | JWT JWS access token |
| --- | --- | --- |
| Is username readable from the token string? | Usually no; metadata resides at AS/Token Store | Yes if payload contains an unencrypted username claim |
| Where does the RS get username? | From authorized introspection response or trusted identity service | From claims **after verifying signature/issuer/audience** |
| When the user renames | Depends on whether AS returns snapshot or current data, and RS cache | Issued JWT keeps old claim until replaced |
| Early revocation | AS updates status; RS observes via introspection/TTL cache | Offline-verifying RS needs extra mechanisms to know token was revoked |
| Privacy risk | Introspection/Token Store/logs hold username | Any party with the JWT string can view username if embedded |

**Do not put username into JWTs or introspection if the RS does not use it.** If a JWT needs payload confidentiality, consider JWE with proper key management and decryption parties; yet even with encryption, an RS that decrypts it must still protect username and its copies.

A JWT access token and an OpenID Connect **ID token** serve different purposes. Do not use an access token as a user profile API or treat a username claim as login proof instead of an appropriate identity authentication protocol.

## 16. Case study: username changes in a multi-tenant system

Suppose:

- AS: `https://auth.example.com`.
- Orders API: audience `https://api.example.com/orders`, scope `orders.read`.
- User A belongs to tenant `north` with `sub=north-42`, username `lan.nguyen`.
- User B belongs to tenant `south` with `sub=south-21`, also with username `lan.nguyen`.
- AS issues an opaque token per user; RS introspects and checks permissions.

### Scenario A — Two users share the same username

Orders API receives two different tokens both having `username=lan.nguyen`. If the RS uses username as the ACL key, it could return User A's orders to User B.

The right design binds data permissions using a **stable identifier within the verified tenant/issuer scope**, such as an internal user ID looked up from the pair `(issuer, sub)` and tenant. Username is only for display when needed.

### Scenario B — User renames

User A changes from `lan.nguyen` to `lan.tran`. The old token may still be unexpired, and introspection may return the snapshot name or current name depending on the AS. Orders API keeps determining permissions via the stable user ID; the display name can refresh per a separate contract without changing order ownership.

### Scenario C — Service without username

Backend `batch-reporting` uses `client_credentials` with Reports API audience. The AS returns `client_id`, scope, and status, **without username**. The RS creates a *service principal* instead of fabricating a `batch-reporting` user account.

### Scenario D — Token revoked

The AS revokes User A's opaque token; a fresh introspection returns `active:false`. Even if the AS or cache once knew `username=lan.nguyen`, the RS must not use that username to continue accepting the revoked token. With a cache still within TTL, comply with the committed revocation latency bound.

## 17. Test matrix for username metadata

| Scenario | Introspection / input | Expected result |
| --- | --- | --- |
| Valid user token, with username | `active:true`, valid issuer/aud/scope, string username | RS may use username for display; authorize using stable ID |
| Valid user token, missing username | `active:true`, trusted `sub` and sufficient metadata | Do not fail solely for missing username if field is optional per contract |
| Valid service token, no username | `active:true`, `client_id=report-worker` | Create service principal, do not fabricate user principal |
| HTTP 200 but `active:false` | With/without username | Do not create successful authentication |
| Colliding username across two tenants | Same name, different issuer/sub/tenant | Do not grant cross-tenant access |
| Username changed after token issuance | `sub` stays same, display name changes | Data permissions do not mistakenly change |
| Username with Unicode/special characters | Valid string | Safe display; do not auto-normalize as ACL |
| Username contains email | Email string containing PII | Apply minimization, metadata authorization, and log protection |
| Wrongly typed username field | Number, object, array, or null | Do not use as trusted string; ignore or reject per contract |
| Client sends `X-Username: admin` | Untrusted header | Do not produce admin authority |
| `username=admin`, missing admin scope | Metadata has that name, scope does not allow | No admin privilege |
| Token with right username, wrong audience | `active:true`, `aud=Payments` | Orders API rejects |
| Token with right username, wrong issuer | `iss` does not match AS/tenant | Reject |
| Token with right username and scope, someone else's order | ACL does not allow | Reject by business rules |
| Introspection unauthorized for caller | HTTP 401/403 or `active:false` per policy | Do not disclose username/token metadata |
| Token just revoked | Fresh introspection `active:false` | Do not accept |
| RS caches old username while token result within TTL | Cached metadata | Use only within TTL/policy, do not treat name as always fresh |
| RS cache TTL expired, AS timeout | No still-valid verification | Fail closed, possibly 503 |
| Identity Store temporarily fails while token state valid | Username metadata missing/stale | Per contract; do not impersonate or widen permissions |
| JWT JWS containing username | Unencrypted payload | Verify claim is readable; minimize sensitive data |
| System logs entire introspection response | Username/subject/token may leak | Log safely, redact credentials and unnecessary metadata |

## 18. Production deployment checklist

1. **Definition:** Is it clearly documented that `username` is optional per RFC 7662 and represents the *resource owner* when present?
2. **Trusted source:** Does username come from an AS-verified identity system rather than client parameters/headers?
3. **No identity confusion:** Are username, `sub`, `client_id`, `iss`, and `aud` distinguished?
4. **Authorization key:** Does the API use a stable subject/internal ID within the right issuer/tenant as ACL key, avoiding mutable/colliding usernames?
5. **Non-user grants:** Is Client Credentials mapped to a service principal when appropriate?
6. **Data minimization:** Can RSs that do not need username receive responses without username?
7. **Data types:** Does the parser safely handle string username, absent field, and wrong types per contract?
8. **Name changes:** Does the contract clarify whether username is a snapshot or live value and possible cache staleness?
9. **Token acceptance:** Before using metadata, does the RS verify `active`, AS source, audience, lifetime, and token bindings?
10. **Scope/ACL:** Does username never automatically become a role/scope or record-level permission?
11. **Introspection caller:** Does the AS authenticate/authorize RSs and avoid disclosing username to inappropriate callers?
12. **Privacy:** Do logs, metrics, traces, and caches enforce read restrictions, retention, and exclude raw tokens?
13. **Caching:** Is TTL bounded by exp/policy, key partitioned by issuer/RS/audience, without extending expired caches?
14. **Revocation:** Does the RS stop accepting tokens per policy after revocation, never using old username as basis to allow?
15. **Availability:** Are AS/IdP errors properly classified; does the RS fail closed when valid token evidence is missing?
16. **Testing:** Are there tests for missing/colliding/changed/wrong-type username, service tokens, wrong audience/issuer, revocation, and AS outages?

**Conclusion:** In an opaque token architecture, `username` is **human-readable metadata of the resource owner**, **optional** under RFC 7662, and **should not be used as an immutable identifier or sole authorization condition**. The Resource Server must verify the token and issuer/audience/scope boundaries first, use a trusted subject or internal identity for ACLs, and use username solely as a display attribute when genuinely needed. That design reduces information leakage, prevents account mix-ups, and preserves the revocation/caching control of opaque tokens.

## Standard reference documents

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): defines `username` and response metadata, `active`, and introspection protection requirements.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): client, resource owner, grant, AS/RS, and scope.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): presenting Bearer tokens, distinguishing token errors and insufficient scope.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): meaning of subject/issuer/audience in JWT for comparison.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): early token revocation.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): binding tokens to a target Resource Server.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth 2.0 security practices.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): handling introspection, principal, and authorities.
