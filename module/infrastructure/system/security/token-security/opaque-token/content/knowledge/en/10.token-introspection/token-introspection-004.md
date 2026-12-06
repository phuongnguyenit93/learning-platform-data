# Authenticating Introspection Requests

> **Chapter:** Token introspection  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Goal:** Understand how the **Authorization Server (AS)** authenticates and authorizes callers of the **token introspection endpoint**; know how to protect requests from the **Resource Server (RS)** when needing to verify an **opaque access token** in OAuth 2.0, distinguish caller authentication errors from token status, and apply security measures regarding scope, audience, expiration, revocation, caching, and resilience.

## 1. The problem: who is allowed to ask if a token is valid?

In OAuth 2.0, a Client receives an access token from the AS and sends the token to an RS to call an API. With an **opaque access token**, the RS cannot read the token structure itself to verify whether it is still valid or has sufficient permissions. A common solution is **OAuth 2.0 Token Introspection** per [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662):

1. The RS receives an access token from the Client.
2. The RS sends the token to the AS's introspection endpoint.
3. The AS verifies **whether the introspection caller is permitted to use the endpoint**.
4. The AS determines the token status in the appropriate context.
5. The AS returns the result, containing at minimum the **active** field.
6. The RS checks audience, scope, expiration, and business permissions before allowing access to the resource.

**Core focus of this lesson:** There are two subjects to verify, which must not be conflated:

- **The introspection caller:** usually the RS or a security component acting on the RS's behalf, which must be authenticated/authorized by the AS according to policy.
- **The queried token:** a value in the request body; the AS will check whether this token is currently active.

If the AS only checks the token without controlling who is asking, an attacker can use the introspection endpoint as a **token scanning tool**, harvesting metadata about subjects, scopes, or Clients. Therefore, [RFC 7662, section 2.1](https://www.rfc-editor.org/rfc/rfc7662#section-2.1) requires that the introspection endpoint **must have some form of authorization for endpoint access** to limit token scanning attacks.

**Authentication** answers "who is the caller?". **Authorization** answers "which tokens, for which Resource Server, tenant, and context, is that caller allowed to introspect?". An implementation can use **client authentication**, mTLS, or an endpoint access mechanism configured and protected by the AS. Not every introspection deployment is required to use a single Client authentication method.

## 2. Trust boundaries between Client, RS, and AS

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant R as Resource Server orders-api
    participant A as Authorization Server
    participant S as Kho trạng thái token

    C->>R: GET /orders + Authorization Bearer access_token
    R->>R: Xác định issuer và introspection endpoint tin cậy
    R->>A: POST /introspect + chứng thực RS + token cần hỏi
    A->>A: Xác thực bên gọi introspection
    A->>A: Phân quyền RS theo resource, tenant và policy
    alt Bên gọi không được phép truy cập endpoint
        A-->>R: Lỗi xác thực/phân quyền HTTP
        R-->>C: Không cấp quyền truy cập (fail closed)
    else Bên gọi được phép
        A->>S: Tra trạng thái và ràng buộc của token
        S-->>A: active/revoked/expired + metadata
        A-->>R: 200 + active và metadata được phép
        R->>R: Kiểm tra active, exp, aud, scope, quyền dữ liệu
        R-->>C: 2xx hoặc lỗi API thích hợp
    end
~~~

In the diagram:

- **The Client's access token** sits in the header when calling the RS, and is then put into the **token** parameter of the introspection request by the RS. It **does not by itself prove the RS has permission to call introspection**.
- **The RS's credential** (such as Client secret, assertion signing key, mTLS certificate, or an access token dedicated to accessing introspection) is the **proof of endpoint access**. This is a separate security context.
- **The AS** must determine which information the caller is allowed to receive before returning metadata.
- **The RS** must verify the token meets API policy; receiving HTTP 200 from introspection is not synonymous with the token being valid.

### 2.1. Why isn't private-network protection enough?

Some systems place the introspection endpoint inside a private network and allow every internal service to send requests. This approach is error-prone because a compromised service, misconfigured firewall, SSRF, or leaked operational account can turn the internal network into a source of unauthorized token queries.

Private networks, TLS, and infrastructure ACLs are **additional defense layers**. They do not replace the requirement to identify and authorize entities allowed to access introspection under AS policy.

### 2.2. Benefits of fine-grained authorization

Suppose an AS serves **orders-api** and **payments-api**:

| Caller | Token to introspect | Reasonable policy |
|---|---|---|
| orders-api | Token with audience orders-api | Can return active and needed metadata |
| orders-api | Token meant only for payments-api | Do not disclose payment metadata; apply inactive/unauthorized policy |
| payments-api | Token intended for payments-api | Can return metadata appropriate for payments-api |
| Unregistered service | Any token | Deny endpoint call permission |
| Tenant A | Token belonging only to tenant B | Do not disclose tenant B's metadata |
| Admin monitoring granted limited access | Specific token per task | Return only minimal data within allowed scope |

The AS can **return active = false** for a token not considered active in the caller's context, to reduce information leakage, or deny the request in a manner defined by the endpoint access policy. Be consistent and do not disclose sensitive metadata to unauthorized parties.

## 3. Structure of a proper introspection request

Per RFC 7662, the RS sends an **HTTP POST** with a body using **application/x-www-form-urlencoded**. Example:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <BASE64_OF_RS_CLIENT_ID_AND_SECRET>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opaque_token_value_here&token_type_hint=access_token
~~~

Meaning:

| Component | Purpose | Notes |
|---|---|---|
| **POST /oauth2/introspect** | Call the token status inspection endpoint | URL must be configured from a trusted source, not taken from arbitrary input |
| **Authorization: Basic ...** | Illustrates RS Client authentication | Base64 of Basic **is not secret encryption**; always use TLS |
| **Content-Type** | Signals the body is encoded using form encoding | Do not assume JSON body unless specified by the AS |
| **token** | Token value to introspect | **Required**; not the caller authentication credential |
| **token_type_hint** | Hints the token type to the AS | **Optional**; does not replace state checks and grants no permissions |
| **Accept: application/json** | Requests JSON content | Optional example, depends on implementation |

The actual body uses proper form-encoding rules, even when the token value contains special characters. Do not put the token into the URL query because it can be recorded in access logs or access history.

In particular, **Authorization** in this request is for **authenticating the introspection caller** in the example. Do not simply put the **opaque access token to be inspected** into this header and treat it as proof the RS is allowed to introspect, unless the AS has designed a dedicated endpoint authorization mechanism and clearly distinguishes the token used for endpoint authentication from the token in the **token** parameter.

### 3.1. Must all RSs share a single endpoint?

No. An AS can provide a shared endpoint or different endpoints/access methods depending on product and policy. In all cases, the RS must know the **trusted issuer** and **appropriate introspection endpoint** from configuration or trusted metadata. Do not infer the introspection URL from the opaque token string or from HTTP fields arbitrarily set by the Client.

## 4. Methods for authenticating introspection callers

RFC 7662 allows endpoint protection to be implemented in several ways; the RFC itself does not mandate a single algorithm or a single Client credential type. The AS and RS must agree on a supported method and configure it securely.

### 4.1. HTTP Basic with Client ID and Client secret

A familiar option is **client_secret_basic**: the AS registers the RS or the introspection-calling component as a confidential Client, issuing an appropriate identity and secret. When requesting introspection, the RS sends Client credentials via HTTP Basic over an HTTPS connection.

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <BASE64_OF_REGISTERED_CREDENTIALS>
Content-Type: application/x-www-form-urlencoded

token=opaque_token_value_here
~~~

**Pros:** simple, supported by many OAuth libraries, quick to deploy in server-to-server environments.

**Risks and controls:**

- Secrets can leak via config, logs, or runtime environments; must be protected in a **secret manager** with least-privilege access.
- Base64 is only encoding; provides no secrecy without TLS.
- Do not share one secret across all RSs if separate identities can be managed.
- Need a **secret rotation** mechanism that does not disrupt introspection.
- Do not store secrets in source code, Docker images, URLs, or request logs.
- Client authentication should use standard/form-encoding handling provided by OAuth libraries; avoid manually assembling Basic headers incorrectly with special characters.

**Do not confuse the RS's Client secret with the order-web application's Client secret**: the application requesting tokens and the RS verifying tokens are two different roles; their credentials and permissions must be separated.

### 4.2. Client secret in the request body

Some ASs support **client_secret_post**, meaning sending client_id and client_secret in the body. This is not the preferred choice if the system supports Basic or stronger authentication methods, because bodies are easily logged at some layers.

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Content-Type: application/x-www-form-urlencoded

token=opaque_token_value_here&client_id=orders-api&client_secret=<RS_SECRET>
~~~

If supported, ensure HTTPS, body redaction, and disallow using multiple Client authentication methods simultaneously in the same request in violation of policy. **Do not assume passing only client_id is enough**: self-asserted identity is not proof of authentication.

### 4.3. Authentication using signed assertions / private_key_jwt

An AS may support **JWT client authentication** for introspection callers, such as the method registered under **private_key_jwt** in OAuth/OIDC ecosystems.

Instead of sharing a symmetric Client secret, the RS uses a private key to sign an assertion; the AS verifies it with the RS's registered public key. The JWT bearer client authentication mechanism relates to [RFC 7523](https://www.rfc-editor.org/rfc/rfc7523).

Conceptual assertion payload example:

~~~json
{
  "iss": "orders-api-introspection-client",
  "sub": "orders-api-introspection-client",
  "aud": "https://auth.example.vn/oauth2/introspect",
  "iat": 1893455100,
  "exp": 1893455160,
  "jti": "unique-request-id-8a4c"
}
~~~

**Important note on aud:** The client assertion's audience value must match **the value required by the AS per profile/contract**, which may be the AS identifier or a specific endpoint; the introspection URL example above **does not apply to every provider**.

Illustrative request:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Content-Type: application/x-www-form-urlencoded

token=opaque_token_value_here&client_id=orders-api-introspection-client&client_assertion_type=urn%3Aietf%3Aparams%3Aoauth%3Aclient-assertion-type%3Ajwt-bearer&client_assertion=<SIGNED_JWT_ASSERTION>
~~~

The AS must check **signature, allowed algorithms, issuer/subject, audience, expiration, key binding, and replay protection** per policy. **Do not** trust those claims merely from Base64url decoding; also do not let the client assertion specify a new trusted key on its own.

**Pros:** no need to distribute symmetric secrets to both RS and AS; private keys can be managed and public keys rotated. **Costs:** key lifecycle management, clock synchronization, replay stores, configuration complexity, and troubleshooting.

### 4.4. Mutual TLS (mTLS) Client authentication

**mTLS** requires both TLS sides to participate in certificate authentication when configured for Client authentication. The AS can map the RS's certificate to a registered Client/identity and enforce introspection authorization policies. See [RFC 8705](https://www.rfc-editor.org/rfc/rfc8705).

Conceptual flow:

~~~text
RS orders-api
  ├─ Xác minh chứng thư TLS của AS
  ├─ Trình chứng thư Client + chứng minh sở hữu private key
  ▼
AS / reverse proxy mTLS
  ├─ Xác minh chuỗi chứng thư, thời hạn, trust anchors, ràng buộc định danh
  ├─ Ánh xạ cert với RS đã đăng ký
  └─ Áp policy được introspect token nào
~~~

To operate safely:

- Do not just check "has a certificate"; check the **certificate chain**, permitted identity, and lifecycle policy.
- Protect the private key with suitable key storage; do not pass Client certificates arbitrarily through untrusted headers.
- If TLS terminates at a Gateway, the AS must only trust **identity context from an authenticated Gateway**, and the Gateway must strip Client-spoofed headers.
- Plan certificate renewal and rotation, detect expired certificates, and handle outage windows.

**Distinguish two mTLS scenarios:**

1. **mTLS for the RS to authenticate to the introspection endpoint**: proves who is calling the AS.
2. **mTLS certificate-bound access token**: a token issued to a Client and bound to the certificate **the Client presents when calling the Resource API**; the RS verifies this binding.

Both purposes can appear in the same system, yet **they are not the same**; one cannot use the RS's certificate for calling introspection to infer that the Client calling the Resource API has proven token possession.

### 4.5. Dedicated Bearer token for accessing introspection

RFC 7662 allows the introspection endpoint to be protected as an OAuth resource; in this model, the RS can use **a separate access token** to call the endpoint instead of a Client secret or client assertion.

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Authorization: Bearer <INTROSPECTION_ENDPOINT_ACCESS_TOKEN>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN_TO_CHECK>
~~~

The two tokens have **different purposes**:

- **INTROSPECTION_ENDPOINT_ACCESS_TOKEN:** the RS's credential to be allowed access to the introspection endpoint.
- **OPAQUE_ACCESS_TOKEN_TO_CHECK:** the token the Client presented at the Resource API that needs validity inspection.

The AS must verify the access token used to protect introspection **independently** per its mechanism, avoiding infinite verification loops. A scope for introspection (e.g., **introspection:read**) and an audience for the AS are **policy conventions**, not fixed scopes mandated by RFC 7662.

### 4.6. Comparing the options

| Mechanism | Caller authentication proof | Benefits | Points to protect |
|---|---|---|---|
| **client_secret_basic** | Secret registered with the AS | Easy to integrate | Secret storage, TLS, rotation |
| **client_secret_post** | Secret in form body | Supports legacy environments | Body logging risk, secret storage; avoid if better options exist |
| **private_key_jwt** | Assertion signed with RS's private key | No shared symmetric secret key | Signature, aud, exp, jti, key rotation |
| **mTLS Client authentication** | RS's certificate and private key | Strong identity at connection layer | Trust chain, cert binding, termination, rotation |
| **OAuth Bearer for introspection** | Access token trusted by the AS | Flexible policy/scope for endpoint | Token lifetime, audience, transport safety, loop-free verification |

**Choose a method based on threat model and AS capabilities**, never automatically assuming a method name alone guarantees safety. All methods must bind caller identity to **authorized introspection permissions**.

## 5. Authorizing the request after authenticating the caller

Suppose the AS successfully authenticates an RS with identity **orders-api**. That **is not enough** to let the RS query every token in the system.

A policy should examine:

1. **Is the RS allowed to use the introspection endpoint?**
2. **Which issuers, tenants, and resources is the RS authorized for?**
3. **Does the queried token fall within the RS's audience?**
4. **Which metadata does the RS need to make decisions?**
5. **Are there legal/internal restrictions on sub, username, or client_id?**
6. **If the RS is not allowed to view the token, how does the AS respond to avoid disclosure?**

An illustrative policy matrix:

~~~yaml
introspection_policy:
  callers:
    orders-api:
      allowed_audiences: ["orders-api"]
      allowed_tenants: ["tenant-a"]
      allowed_metadata: ["active", "scope", "aud", "iss", "exp", "sub", "client_id"]
    payments-api:
      allowed_audiences: ["payments-api"]
      allowed_tenants: ["tenant-a", "tenant-b"]
      allowed_metadata: ["active", "scope", "aud", "iss", "exp", "client_id"]
~~~

This is an illustrative model, **not a mandatory configuration or schema of RFC 7662**. A token issued with audience orders-api should not leak information to payments-api merely because caller payments-api holds valid Client credentials.

### 5.1. Minimal metadata on a need-to-know basis

Introspection can return:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "client_id": "order-web",
  "sub": "user-42",
  "aud": ["orders-api"],
  "iss": "https://auth.example.vn",
  "exp": 1893456000
}
~~~

Per RFC 7662:

- **active** is a required property of the response.
- **scope, client_id, sub, aud, iss, exp** are metadata fields that may appear, not always mandatory.
- The AS can restrict returned information according to caller permissions and purpose.

Do not return email, phone number, raw token, refresh token, or sensitive profile data merely because the introspection caller was authenticated. The RS should receive only data **actually needed to protect the API**.

### 5.2. Do not let callers self-declare authoritative audience/tenant

A request can contain extension parameters regarding resource or tenant under a private contract. Those values are only **inputs to be checked**; the AS must cross-check against the **authenticated caller identity** and a trusted registry. Do not let an RS use a self-declared body parameter to obtain token metadata of another tenant or an unauthorized audience.

If the AS supports multiple issuers/tenants, bind the introspection endpoint, client credentials, token store, and policy to the right scope, preventing **confused deputy** and cross-tenant leaks.

## 6. Secure processing order at the Authorization Server

A clearly designed pipeline helps avoid situations where the AS leaks token status to an unauthorized party.

~~~mermaid
flowchart TD
    A["Nhận HTTPS POST /introspect"] --> B{"TLS và HTTP request hợp lệ?"}
    B -->|"Không"| X["Từ chối / ghi nhận lỗi phù hợp"]
    B -->|"Có"| C["Xác thực caller bằng phương thức đăng ký"]
    C --> D{"Danh tính caller được xác minh?"}
    D -->|"Không"| E["Từ chối xác thực; không tra cứu token để tiết lộ"]
    D -->|"Có"| F["Phân quyền caller truy cập introspection"]
    F --> G{"Caller có quyền?"}
    G -->|"Không"| H["Từ chối hoặc ẩn trạng thái theo policy"]
    G -->|"Có"| I["Kiểm tra form token và token_type_hint nếu có"]
    I --> J["Tra cứu token và xác định active trong ngữ cảnh"]
    J --> K{"Token active và caller được phép xem?"}
    K -->|"Không"| L["200 + active:false khi phù hợp"]
    K -->|"Có"| M["200 + active:true và metadata tối thiểu"]
~~~

The actual sequence may vary because frameworks process auth before body parsing or split steps, yet the principle stays unchanged: **never return token metadata to an entity with insufficient permissions**.

### 6.1. Distinguishing types of checks

| Step | What is being verified | Handling on failure |
|---|---|---|
| HTTP/TLS | Did the request arrive over a suitable channel and format? | Reject request, do not run token policy |
| Caller authentication | Did the RS/service prove a valid identity? | 401 or appropriate authentication error |
| Caller authorization | Is the caller allowed to use this endpoint/token scope? | Reject or hide info per policy |
| Request validation | Is required token parameter present with right encoding/size? | 400 or appropriate request error |
| Token validation | Does token exist, not expired, not revoked, and valid in context? | When caller is permitted: respond active false per RFC 7662 |
| Metadata filtering | Which fields is the caller allowed to know? | Return only minimal data |

**Do not** return the same list of metadata to every caller. Also do not use token_type_hint as an access-decision factor; it is only a hint for the AS to optimize lookup.

## 7. Distinguishing request authentication errors from inactive token results

This is the easiest part to confuse when implementing introspection.

### 7.1. Valid caller, inactive token

An **authenticated and authorized** RS sends a token that is expired, revoked, non-existent, or not considered active. The AS can return HTTP 200 with content:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": false
}
~~~

Per [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662), **active = false** does not necessarily disclose the cause; the RS should not assume the token definitely expired rather than being revoked or invalid for another reason.

### 7.2. Unauthenticated caller

A request without a valid credential to access introspection:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Content-Type: application/x-www-form-urlencoded

token=opaque_token_value_here
~~~

The AS must **deny endpoint access**, e.g., **401 Unauthorized** with an HTTP authentication challenge matching the supported method. **Do not** return active or subject metadata that helps the caller distinguish valid tokens.

### 7.3. Authenticated caller without authorization

A service has a valid credential but **is not permitted to introspect a specific token**. The AS can apply one of these policies:

- Deny permission with **403 Forbidden** when needed and consistent with endpoint design.
- Return **active = false** in contexts where the token is not permitted to be viewed as active by the caller, to reduce state-probing channels, if consistent with RFC 7662 contract and product policy.

The key point is **not disclosing token metadata to unauthorized callers**, while not causing the RS to misread an infrastructure error as a valid verification result.

### 7.4. Result differentiation table

| Situation | Typical response | How RS interprets it |
|---|---|---|
| Wrong/expired introspection credential | **401** or appropriate authentication error | Cannot verify token; error in credential/permission calling AS |
| Caller not permitted to use endpoint | **403** or appropriate denial policy | Cannot verify in this context |
| Valid caller, request missing token | **400** / invalid_request | Introspection request structure error |
| Valid caller, token no longer active | **200 + {"active":false}** | Token is not accepted |
| Valid caller, active token within allowed scope | **200 + {"active":true,...}** | Basis to continue checking audience, scope, exp |
| AS timeout, 5xx, or network failure | **Infrastructure error** | No evidence whether token is valid/expired |
| AS rate limit | **429** if deployment uses it | Handle backoff, do not fail open |

**Do not confuse 401 from the introspection endpoint with 401 returned by the Resource API to the Client**. Introspection 401 can mean **the RS's secret/certificate/assertion is wrong**, not that the user's access token expired. If the RS turns every 401 from the AS into **invalid_token**, the Client may loop refreshing tokens without fixing the outage.

### 7.5. Active is not the entire authorization decision at the RS

Even when the response is:

~~~json
{
  "active": true,
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893456000,
  "sub": "user-42"
}
~~~

The RS must verify:

1. The introspection result came from a **trusted AS** and matches context/token.
2. **active** is Boolean true.
3. **exp**, if present, has not passed; if a policy-required field is missing, handle per trust contract.
4. **aud** allows **orders-api** or an equivalent audience constraint guaranteed by the AS exists.
5. **scope** contains the permission needed for the operation, e.g., orders:read.
6. **user-42** is allowed to read the specific order per domain policy.

A token with active true but audience payments-api must be rejected by orders-api. Successful introspection caller authentication **does not replace** these checks.

## 8. Authorization Server pseudocode protecting introspection

The example below illustrates authentication/authorization steps. This is **not complete OAuth library code**; implementation requires a trusted framework, standard TLS/Client validation, a consistent state store, and tested policies.

~~~python
def introspection_endpoint(request, now):
    if request.method != "POST":
        return error_response(405, "method_not_allowed")

    if not secure_transport_is_enforced(request):
        return error_response(400, "invalid_request")

    # Xác thực caller bằng phương thức đã được đăng ký:
    # Basic, private_key_jwt, mTLS hoặc token dành riêng cho endpoint.
    caller = authenticate_introspection_caller(request, now)
    if caller is None:
        return authentication_error(401)

    if not caller_is_allowed_to_introspect(caller):
        return authorization_error(403)

    form = parse_bounded_form_body(request)
    if not form.valid or not form.token:
        return oauth_error(400, "invalid_request")

    # token_type_hint chỉ là gợi ý; không cấp quyền và không thay thế validation.
    raw_token = form.token
    token_record = lookup_token_safely(raw_token, hint=form.token_type_hint)

    if token_record is None:
        return json_response(200, {"active": False}, no_store=True)

    # Không trả trạng thái/metadata nếu caller không được biết token.
    if not token_visible_to_caller(caller, token_record):
        return json_response(200, {"active": False}, no_store=True)

    active = (
        token_record.status == "active"
        and now < token_record.expires_at
        and grant_is_still_authorized(token_record)
        and token_context_is_valid(caller, token_record)
    )
    if not active:
        return json_response(200, {"active": False}, no_store=True)

    metadata = minimal_authorized_metadata(caller, token_record)
    return json_response(
        200, {"active": True, **metadata}, no_store=True
    )
~~~

**Points requiring additional implementation:**

- **authenticate_introspection_caller** verifies assertion signature, mTLS cert, or secret by type, rather than only looking up client_id.
- **token_visible_to_caller** must examine audience, tenant, and metadata visibility rights.
- **lookup_token_safely** guards against token scanning, bounds size, avoids leaking raw tokens to logs; can use HMAC/lookup digest in the state store.
- **grant_is_still_authorized** must reflect AS policy if permissions/grants change; do not apply non-contract conditions that unintentionally render valid tokens inactive.
- Do not add detailed inactive-reason fields to responses meant for RSs not permitted to know.
- Error response format and HTTP status must follow the authorization mechanism supported by the AS; pseudocode is illustrative only.

## 9. Resource Server configuring credentials and calling introspection

### 9.1. Sample configuration

~~~yaml
resource_server:
  name: "orders-api"
  expected_issuer: "https://auth.example.vn"
  expected_audience: "orders-api"
  access_token_format: "opaque"

  introspection:
    endpoint: "https://auth.example.vn/oauth2/introspect"
    client_id: "orders-api-introspection-client"
    client_auth_method: "client_secret_basic"
    client_secret_ref: "secret-manager://orders-api/introspection-client"
    tls_verify_server_identity: true
    timeout_ms: 300

  authorization:
    required_scope_get_orders: "orders:read"
    audience_required: true

  cache:
    max_positive_ttl_seconds: 20
    max_negative_ttl_seconds: 3
~~~

This is an **illustrative schema**, not standard configuration of Spring Security or a specific framework. Real secrets must be fetched securely from a secret manager; the secret path name is an example and contains no credentials.

### 9.2. Do not let the Client control the endpoint

A dangerous design:

~~~text
POST /orders
Authorization: Bearer <opaque-token>
X-Introspection-URL: https://attacker.example/collect
~~~

If the RS reads **X-Introspection-URL** and sends the token/Client credentials to that URL, an attacker can steal both user tokens and RS credentials. This is an **SSRF and credential exfiltration** issue.

The RS must select issuer/endpoint from **trusted configuration** or metadata verified against a trusted issuer; do not take the AS address from untrusted Client headers/bodies. If the AS publishes dynamic metadata, verify the issuer and restrict redirects, DNS/rebinding, and destination addresses per policy.

### 9.3. Resource Server pseudocode

~~~python
def validate_opaque_access_token(raw_token, now):
    if not valid_bearer_input_size(raw_token):
        return api_error(401, "invalid_token")

    context = {
        "issuer": "https://auth.example.vn",
        "audience": "orders-api",
        "policy_version": "orders-v3"
    }
    key = hmac_cache_key(raw_token, context)

    info = verified_introspection_cache.get_valid(key, now)
    if info is None:
        try:
            info = configured_as.introspect(
                token=raw_token,
                caller_auth_method="client_secret_basic",
                caller_credentials=load_secure_credentials(),
                use_tls=True,
                timeout_ms=300
            )
        except (CallerAuthenticationError, CallerAuthorizationError):
            # Credential/quyền của RS gặp vấn đề; không quy thành token user hết hạn.
            return api_error(503, "token_validation_unavailable")
        except (NetworkError, TimeoutError, UpstreamServerError):
            return api_error(503, "token_validation_unavailable")

        if not trusted_response_schema(info):
            return api_error(503, "token_validation_unavailable")

        verified_introspection_cache.put_if_safe(
            key=key,
            info=info,
            now=now,
            max_positive_ttl=20,
            max_negative_ttl=3
        )

    if info.get("active") is not True:
        return api_error(401, "invalid_token")

    exp = info.get("exp")
    if exp is not None and now >= exp:
        return api_error(401, "invalid_token")

    if "orders-api" not in normalize_audience(info.get("aud")):
        return api_error(401, "invalid_token")

    scopes = set(info.get("scope", "").split())
    if "orders:read" not in scopes:
        return api_error(403, "insufficient_scope")

    return continue_with_resource_level_authorization(info)
~~~

In production, caching must ensure **TTL does not exceed exp**, responses must be verified from the right source, errors have appropriate HTTP codes/WWW-Authenticate, and policies when required metadata is absent must be defined. Numbers like **300 ms**, **20 seconds**, **3 seconds** are examples, not standard requirements.

**Important:** A 401 error from the AS due to wrong introspection credentials is an **RS verification error**, not proof the Client's access token is invalid. The RS fails closed and reports an appropriate temporary error, while alerting operations about expired or misconfigured credentials.

## 10. Rate limiting, anti-token-scanning, and metadata leakage

Endpoint protection does not lie only in caller authentication. An RS with valid credentials can still be compromised or abused to probe millions of token values.

### 10.1. Limiting measures

- **Rate limit/quota** by authenticated caller identity, tenant, and resource.
- **Limit token parameter size** and overall form body size.
- **Limit concurrency** and timeouts at the introspection endpoint.
- **Detect abnormal active=false rates**, many non-existent tokens, and continuous scanning behavior.
- **Audit** caller identity, resource/tenant, authentication/authorization outcomes, and request ID.
- **Avoid leaking information through error responses or overly obvious timing differences** between existing and non-existing tokens when the caller is not allowed to know.
- **Manage RS credential lifecycle**: issue, rotate, revoke immediately upon suspected exposure.

Long random tokens do not replace these controls; brute-forcing is hard, yet **metadata probing or leaked tokens** remain real threats.

### 10.2. Logging policy

**Do not log**:

- Access token value in the **token** parameter.
- **Authorization** header containing Client secret or introspection-access bearer token.
- Signed **client_assertion**, private keys, refresh tokens, unnecessary sensitive DPoP proofs.
- Full response metadata containing subject or scope without clear need and access permissions.

**Can log on a minimal basis**: request ID, authenticated caller ID, verified tenant/issuer, error type, processing duration, HTTP status, aggregate statistics, and safe derived token identifier (context-bound HMAC) for correlation.

### 10.3. Network access control and WAF as additional layers

The introspection endpoint can be restricted with private connectivity, IP allowlists, mTLS, firewalls, WAF, and API gateways. Those measures do not replace application authentication/authorization; they must work together to prevent **Gateway bypass**, spoofed identity headers, and sending credentials to the wrong endpoint.

## 11. Rotating credentials and handling introspection incidents

### 11.1. Rotating Client secrets

When an RS uses Basic, a rotation plan is needed:

1. The AS allows updating or temporarily maintaining two secret versions during transition if supported.
2. New secret is stored in the secret manager; RS deploys new configuration without printing the secret to logs.
3. Test introspection with the new secret, ensuring all RS instances and regions have updated.
4. Revoke the old secret on schedule; monitor the count of 401 errors from introspection.
5. When a leak is detected, revoke urgently and control blast radius; each RS should have its own credential.

Do not deploy a new secret in one region and immediately block the old secret if valid nodes have not yet updated, unless security emergencies require immediate blocking.

### 11.2. Rotating private_key_jwt keys

Manage **kid**, public keys registered at the AS, RS-side private keys, assertion lifetimes, and replay prevention. Ensure RS and AS accept new keys on time, without automatically trusting JWKS or key URLs supplied by unauthenticated requests.

### 11.3. Renewing mTLS certificates

Track soon-to-expire certificates, root/intermediate CAs, registered identity names, private key replacement procedures, and TLS termination points. If TLS passes through a Gateway, verify the right context and trust only identity headers generated by an authenticated Gateway.

### 11.4. AS outage and fail-closed policy

If the AS does not respond or caller authentication fails, the RS lacks fresh verification info. The system should **fail closed**: do not grant access based on unverified tokens.

**Valid verified introspection results still within TTL in the cache**, matching issuer/audience/policy and not exceeding exp, can be used if policy permits. **Do not** use expired caches to keep access alive indefinitely just because the AS is failing.

Distinguish clearly:

- **401 introspection:** usually RS credential/permission error; alert operations.
- **200 active=false:** AS returned conclusion that token is inactive in context.
- **Timeout/5xx:** AS dependency error; do not infer token expired.
- **200 active=true:** only one condition; RS still enforces audience, scope, lifetime, and object permissions.

### 11.5. Caching affects revocation lag

Suppose RS caches active true for 30 seconds. AS revokes the opaque token after 5 seconds. RS can still use stale metadata until the cache expires, unless invalidation exists.

~~~text
10:00:00  RS introspect: active=true, exp=10:10:00
10:00:00  Cache TTL 30 giây
10:00:05  AS thu hồi token
10:00:10  RS vẫn có cache active=true
10:00:30  Cache hết hạn; introspection mới trả active=false
~~~

**Introspection request authentication strength** and **token revocation lag** are two separate issues: RS authentication stops unauthorized parties from using the endpoint; TTL determines when the RS refreshes state. Both must be designed.

## 12. Example configuration for a multi-Resource-Server model

Suppose an AS serves two APIs:

- **orders-api** only needs scopes orders:read/orders:write and tokens with audience orders-api.
- **payments-api** only needs scope payments:execute and tokens with audience payments-api.

An AS permission configuration could be described as:

~~~yaml
authorization_server:
  introspection_endpoint:
    path: "/oauth2/introspect"
    require_tls: true
    require_caller_authorization: true

  introspection_callers:
    orders-api-introspection-client:
      authentication_method: "private_key_jwt"
      allowed_audiences: ["orders-api"]
      allowed_metadata: ["active", "scope", "aud", "iss", "exp", "sub"]
      quota_per_minute: 6000

    payments-api-introspection-client:
      authentication_method: "mtls"
      allowed_audiences: ["payments-api"]
      allowed_metadata: ["active", "scope", "aud", "iss", "exp", "client_id"]
      quota_per_minute: 3000

  metadata_policy:
    unauthorized_token_visibility: "active_false"
    redact_sensitive_fields: true
~~~

**This configuration is illustrative only**, not standard syntax or fields of a specific AS product. Method names, how keys/certificates are registered, audience identities, and invalid-response policies must be verified with the AS product in use.

### 12.1. Why not share a single credential?

If both orders-api and payments-api share one Client ID/secret, the AS may struggle to tell which API is introspecting a token and struggle to prevent one API from reading metadata of another API's token. Splitting credentials by **RS identity or security boundary** helps:

- Limit blast radius when one credential leaks.
- Define separate introspection permissions per audience/tenant.
- Apply quotas and auditing per service.
- Revoke one API's credential without halting every other API.
- Rotate credentials per deployment group.

Dedicated credentials do not exempt **audience checking at the RS**; this remains a necessary step to prevent cross-API token misuse.

## 13. Introspection request authentication test matrix

| Scenario | Expected outcome |
|---|---|
| No credential to access introspection | Endpoint denies; does not disclose token active/metadata |
| Wrong Client secret | Appropriate caller authentication error; does not behave like a plain active=false result |
| Locked caller | Denied even if credential was previously valid |
| Valid credential but lacking endpoint permission | Denied per policy, no metadata returned |
| orders-api introspects payments-api token | Does not leak metadata; applies active=false/appropriate denial policy |
| Tenant A introspects tenant B token | Does not disclose tenant B's status or data |
| Request missing token parameter | Appropriate invalid_request error |
| Wrong or missing token_type_hint | Does not become proof of permission; AS handles per RFC and policy |
| Valid caller, non-existent token | HTTP 200 with active=false per RFC 7662 contract |
| Valid caller, expired token | HTTP 200 with active=false per contract |
| Valid caller, revoked token | HTTP 200 with active=false per contract |
| Valid caller, active token, right audience | HTTP 200 active=true with minimal permitted metadata |
| Response active=true missing metadata required by RS | RS denies or applies designed alternative trust constraint |
| Basic over HTTP without TLS | Blocked; never transmit secrets over unprotected channel |
| private_key_jwt with invalid signature | Reject caller |
| private_key_jwt with wrong aud or expired exp | Reject caller |
| private_key_jwt with replayed jti | Detected/rejected per anti-replay policy |
| Untrusted mTLS cert | Do not authenticate caller |
| mTLS cert mismatching registered RS identity | Reject or deny authorization |
| Gateway forwards spoofed Client identity header | Spoofed header is stripped, not trusted |
| RS reads introspection URL from Client header | Must deny/prevent SSRF or credential exfiltration |
| Token exceeding safe length limit | Reject input before consuming excessive resources |
| Caller sends flood of fake tokens | Quota/rate limit, audit, and alert |
| AS timeout, RS has no unexpired cache | RS fails closed, does not mistake for token expired |
| RS credential rotated but not yet updated | Clear operational alert, do not force Client to refresh user tokens |
| Active token revoked while RS caches | Detection lag stays within designed target |

Test across **multiple tenants, multiple APIs, multiple AS nodes, and gateway/secret-rotation failures**, rather than only unit-testing a Client secret comparison function. Ensure the system responds safely in both unauthorized-caller and invalid-token situations.

## 14. Real-world scenarios

### 14.1. Incident: all APIs return 401 even though access tokens are active

A system using opaque tokens suddenly sees waves of rejected requests. Engineers see the introspection endpoint returning **401** and assume users' access tokens expired, so they enable continuous Client token refreshing.

Reality: **orders-api's Client secret used to call introspection was rotated at the AS**, but the RS had not received the new secret.

**Analysis:**

- The introspection request failed to authenticate the **caller**.
- The AS could not yet render a verdict that user tokens were inactive.
- Having Clients continuously refresh access tokens cannot fix RS credentials and overloads the token endpoint.
- The RS needs to fail closed, return an appropriate temporary verification error, and alert operations about bad introspection credentials.

**Prevention:** rotation overlap window, synchronized secret manager updates, separate error classification for introspection vs API errors, clear metrics and alerting.

### 14.2. Incident: Resource Server A reads token info of Resource Server B

An AS lets every RS share the same introspection Client secret. **orders-api** can query the status of a token meant for **payments-api** and receive the payment subject/scope.

**Vulnerability:** caller authentication existed, yet **audience-based metadata authorization was not implemented**.

**Remediation:** issue per-RS identities/credentials, bind audience and tenant, return only needed metadata, test cross-audience queries. Each RS must still verify audience before granting request access.

### 14.3. Incident: Gateway lets Client self-declare identity

The Gateway terminates mTLS, then sends header **X-Verified-Client: orders-api** to the AS. However, the Gateway failed to strip headers supplied by external Clients, and the AS backend trusts that header.

**Vulnerability:** an attacker sends the header themselves to spoof an RS permitted to introspect.

**Remediation:** Gateway strips/overwrites untrusted headers, secures the Gateway–AS connection, accepts identity context only from authenticated hops, and has anti-Gateway-bypass controls.

## 15. Implementation checklist

- [ ] Introspection endpoint accepts HTTPS only and is obtained by the RS from trusted configuration/issuer metadata.
- [ ] Introspection caller authentication/authorization matches AS contract; never open publicly.
- [ ] Each RS or critical security boundary has its own identity and permissions where appropriate.
- [ ] Basic secrets are protected and rotated; consider private_key_jwt/mTLS per requirements.
- [ ] If using private_key_jwt, verify signature, key, aud, exp, jti, and anti-replay.
- [ ] If using mTLS, verify certificate chain, RS identity, and identity source after TLS termination.
- [ ] If using Bearer to protect introspection, endpoint-credential tokens serve a different purpose from the queried token.
- [ ] AS authorizes RS by audience/tenant and restricts returned metadata.
- [ ] Do not trust Client-supplied resource/tenant/caller IDs to widen permissions.
- [ ] Request uses POST form encoding, has `token` parameter, and `token_type_hint` is a hint only.
- [ ] Distinguish **caller 401/403**, **token 200 active=false**, and **AS timeout/5xx**.
- [ ] RS does not grant access merely because introspection returned HTTP 200; checks active, exp, aud, scope, and resource permissions.
- [ ] Rate limits, quotas, request body size limits, and token scanning detection are in place.
- [ ] Do not log queried tokens, RS credentials, client assertions, or full sensitive metadata.
- [ ] Introspection cache keys properly by token/issuer/audience/tenant, TTL never exceeds exp, and revocation lag is bounded.
- [ ] When AS fails and no valid metadata exists, RS fails closed; never bypass verification for "valid-looking" tokens.
- [ ] Monitor introspection 401 separately from Resource API 401 to avoid unnecessary refresh loops.
- [ ] Test credential rotation, multi-tenant, cross-audience, Gateway bypass, SSRF, and multi-region failures.

## 16. Review questions

1. Why can the **token** in the form body not serve by itself as authentication that the Resource Server is permitted to call introspection?
2. What does RFC 7662 require regarding access control on the introspection endpoint?
3. How are **caller authentication** and **access token status verification** two different tasks?
4. When the AS returns **401** for an introspection request, can the RS assert the user's access token expired?
5. When the AS returns **200 + active=false**, how does that differ from a TLS error or wrong Client secret?
6. What risks does the client_secret_basic method carry, and does Base64 keep the Client secret confidential?
7. What constraints beyond the signature must private_key_jwt verify?
8. How does mTLS for RS introspection authentication differ from mTLS certificate-bound access tokens?
9. Why is an RS that has successfully authenticated still disallowed from introspecting tokens of every audience/tenant?
10. When a Gateway forwards identity context to the AS, what controls are needed to prevent header spoofing?
11. When an introspection error occurs, how should the RS combine caching and fail-closed behavior?
12. If a token is active and has the right scope, yet its audience is not orders-api, what should the Resource API do?

**Takeaway:** A secure introspection endpoint must enforce **two separate control layers**: (1) **authenticating and authorizing the caller of the introspection request**, and (2) **verifying the queried token and returning only appropriate metadata**. With opaque access tokens, the RS uses that result to check **active, audience, scope, lifetime, revocation, and resource permissions**. Do not confuse **401 of RS credentials** with **active=false of the token**; when unable to verify, apply the **fail closed** principle.

## Reference standards

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): request/response, caller authorization, active, and metadata.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Client authentication, endpoint access, and credential protection requirements.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): when the introspection endpoint is protected with a Bearer token.
- [RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523): signed JWT assertions for Client authentication.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS Client authentication and distinguishing certificate-bound tokens.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): introspection endpoint metadata and issuer configuration.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): pre-expiration revoked token state.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): safe practices when designing and operating OAuth 2.0.
