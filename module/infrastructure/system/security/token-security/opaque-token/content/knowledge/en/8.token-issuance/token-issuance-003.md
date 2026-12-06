# Client Credentials Grant

## Lesson objectives

After studying the **Client credentials grant** topic in the **Token issuance** chapter, you will be able to:

- Explain why OAuth 2.0 allows a **Client** to prove its own identity to request an access token when there is no interactive user.
- Distinguish the **client credentials grant** from authorization code + PKCE, refresh tokens, and user authentication mechanisms.
- Execute the **opaque access token** issuance flow between a confidential client and the **Authorization Server (AS)**; understand required request data, responses, and common errors.
- Design **scope**, **audience**, lifetime, and workload permissions following the principle of least privilege.
- Describe how the **Resource Server (RS)** receives a Bearer token and verifies it via **introspection**; distinguish token status from business authorization.
- Apply credential protection, token caching, revocation, key rotation, error handling, and load control for machine-to-machine flows.

## 1. What problem does the client credentials grant solve?

Suppose an **inventory-sync** service runs nightly and needs to read product catalog information from **catalog-api**. This is an automated job: no user opens a browser, enters a password, or confirms consent at the time the job runs.

OAuth 2.0 provides the **client credentials grant** so a **Client capable of securely authenticating to the AS** can use its own authentication credentials to request an access token. This grant is defined in [RFC 6749, section 4.4](https://www.rfc-editor.org/rfc/rfc6749#section-4.4).

In the typical case, the Client accesses resources **under the application's own identity**, without representing a newly signed-in user. The RFC also permits use for resources to which the Client was previously authorized under an agreement with the AS. Specific authorization enforcement remains executed by the AS and RS.

Example roles:

| Role | Component in scenario | Responsibility |
|---|---|---|
| **Client** | inventory-sync, scheduled backend | Authenticates with AS, requests token, then calls catalog-api. |
| **Authorization Server** | auth.example.test | Authenticates Client; decides granted scope/audience; issues token and manages state. |
| **Resource Server** | catalog-api | Receives Bearer token, verifies validity and permissions, protects catalog data. |
| **Resource Owner** | Non-interactive in this flow | If an authorizing subject exists, permissions must be pre-established per policy. |

**The client credentials grant is only for confidential clients per RFC 6749**, meaning applications capable of protecting credentials or using strong authentication methods accepted by the AS. JavaScript applications running in a browser and mobile applications distributed to users **do not become confidential clients** merely by embedding a client secret in code.

### When is it appropriate?

- Backend jobs synchronizing catalogs, configuration data, or authorized system tasks.
- Service A calling Service B inside an internal backend system or across organizations.
- Daemons or queue-processing workers needing to call APIs under the workload's permissions.
- Automation of a registered partner with restricted permissions and target APIs.

**Do not use this grant to impersonate a user** when business logic requires the permissions or identity of a specific user. A token carrying an application identity does not by itself prove “user A consented to action B”.

## 2. How does client credentials differ from other OAuth flows?

| Criterion | Client credentials | Authorization code + PKCE | Refresh token grant |
|---|---|---|---|
| Needs browser/user redirection? | No. | Has browser authorization flow in common cases. | Not at refresh time, because a session/token was already issued previously. |
| Who is authenticated at the token endpoint? | **Client**; usually backend. | Client when applicable; PKCE binds authorization code to initial request. | Client when applicable, and refresh token is verified. |
| Main inputs | grant_type=client_credentials, Client authentication, scope/resource if any. | authorization code, code_verifier, redirect_uri, and Client authentication if needed. | grant_type=refresh_token and previously issued refresh token. |
| Access token represents | Typically the Client/workload itself. | Permissions granted in a user's or other subject's authorization context. | Permissions corresponding to the previously issued grant. |
| Refresh token? | Per RFC 6749, response **SHOULD NOT** contain a refresh token. | May be issued depending on policy. | May be rotated/reissued per policy. |
| Main risk | Leaked Client credentials leading to new token issuance. | Code interception, misconfigured redirect, token leakage at Client. | Refresh token leakage or replay. |

Client credentials is **not** an interactive login method and **does not generate an ID token by default**. If user authentication for a UI is needed, the right flow and protocol must be chosen, typically including **OpenID Connect** when user identification is required.

## 3. Prerequisites before issuing a token

The AS needs a registration record of the workload or an equivalent Client management mechanism. Important settings:

| Attribute | Example | Purpose |
|---|---|---|
| **client_id** | inventory-sync | Client identifier. This is not secret information. |
| **Client authentication method** | client_secret_basic, private_key_jwt, or mTLS per AS capability | So the AS knows the token request genuinely comes from the registered Client. |
| **Permitted grant** | client_credentials | AS allows using only approved grants. |
| **Maximum scope** | catalog:read | Limits actions the Client can request. |
| **Resource/audience** | https://api.example.test/catalog | Restricts token to target API; mapping depends on AS. |
| **Access token lifetime** | 600 seconds | Limits how long the access token remains valid. |
| **Revocation/audit policy** | Per workload, Client, or token | Enables monitoring and halting token issuance/use when needed. |

**client_id is an identifier name, not proof of authentication.** In a client-secret model, credentials can only be protected on the backend: dedicated secret vaults, controlled environment variables, and application execution permissions. In large systems, **mTLS** or **JWT client assertions** can be used to reduce static secret risk. Every method must be supported and properly configured by the AS.

If a service has multiple workloads or environments, separate identifiers/credentials should be registered as needed to isolate permissions, auditing, re-issuance, and revocation. Do not share one broad-permission secret across all systems if separation is possible.

## 4. Step-by-step opaque access token issuance flow

### 4.1. Sequence diagram

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Confidential Client (inventory-sync)
    participant AS as Authorization Server
    participant RS as Resource Server (catalog-api)

    C->>AS: POST /token với client_credentials<br/>và xác thực Client
    AS->>AS: Xác thực Client, kiểm tra grant<br/>scope, resource và chính sách
    AS->>AS: Tạo opaque access token<br/>và lưu metadata/trạng thái
    AS-->>C: access_token, token_type,<br/>expires_in, scope nếu có
    C->>RS: GET /catalog/items<br/>Authorization: Bearer <token>
    RS->>AS: POST /introspect<br/>với credential riêng của RS
    AS-->>RS: active, client_id,<br/>scope, aud, exp...
    RS->>RS: Kiểm tra token + quyền API + chính sách tài nguyên
    RS-->>C: Dữ liệu catalog hoặc lỗi phù hợp
~~~

**Two separate authentications:** The Client authenticates **at the token endpoint to request a token**, whereas the RS authenticates **at the introspection endpoint to query token state**. Do not give the RS's introspection credentials to the Client, and do not conflate the two credential types.

### 4.2. Step 1 — Client authenticates and sends token request

Example request using **client_secret_basic** and scope **catalog:read**. The **resource** parameter illustrates [RFC 8707](https://www.rfc-editor.org/rfc/rfc8707), used only if supported by the AS:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <base64-of-encoded-client-id-and-secret>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=catalog%3Aread&resource=https%3A%2F%2Fapi.example.test%2Fcatalog
~~~

Basic credentials are illustrated with a placeholder. In real implementations, **client_id and client_secret must be encoded according to the form-encoding rules for Basic client authentication in RFC 6749**, joined by a colon, and then Base64-encoded. **Base64 is not security encryption**; TLS and protecting the secret at the Client are mandatory.

Parameters:

- **grant_type=client_credentials:** mandatory for this grant.
- **scope:** optional per protocol, though usually it should specify the minimum permissions the Client needs; the AS may apply a default scope if the request omits scope.
- **resource:** optional per RFC 8707 to specify the target resource. Some products have their own audience parameter; do not treat it as a mandatory standard parameter in every AS.
- **Authorization:** represents Client authentication. May be replaced by an AS-supported method such as **private_key_jwt** or **mTLS**; when changed, body and authentication details change accordingly.

**Do not send client_secret in URLs**, public source code, logs, shared clipboards, or observability tools capturing raw request data.

### 4.3. Step 2 — Authorization Server evaluates the request

The AS should not issue a token merely because the request contains a valid client_id. Typical checks:

1. Properly authenticate the **Client** per the registered method; ensure the credential is neither expired nor revoked and belongs to that Client.
2. Verify the Client is allowed to use **client_credentials**.
3. Verify **requested scope** falls within the maximum permissions granted to the Client. The final permission set may be smaller than requested per policy.
4. Verify **resource/audience** is a valid target API and the Client is permitted to request a token for that API.
5. Enforce lifetime limits, anti-abuse policies, workload constraints, and sender constraints if configured.
6. Issue the token and record metadata/state for verification, revocation, and auditing according to the AS storage model.

In the **opaque token** model, the AS typically creates a **high-randomness, unpredictable value meaningless to Client/RS**, and links that value to server-side state and metadata. Storing the token value in hashed form to reduce data store leakage risk is a design choice, requiring appropriate lookup, protection, and lifecycle implementation.

A logical record might look like:

~~~text
token_handle_hash = HMAC(serverKey, accessToken)
client_id         = inventory-sync
grant_type        = client_credentials
scope             = catalog:read
audience          = https://api.example.test/catalog
issued_at         = 10:00:00
expires_at        = 10:10:00
status            = active
~~~

This is an **illustrative data model**, not a mandatory OAuth or RFC 7662 schema. Do not use example values as real tokens and do not claim every AS stores tokens this way.

### 4.4. Step 3 — AS returns access token to the Client

A successful response typically takes the form:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_4M8vP2nR7sX1qL9hF6",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "catalog:read"
}
~~~

**access_token** is a dummy opaque token; **token_type** is Bearer; **expires_in** is the lifetime in seconds. Scope may be returned if different from requested or per the AS implementation. The AS may include additional fields per product contract.

According to **RFC 6749 section 4.4.3**, **a refresh token SHOULD NOT be included in a client credentials response**. When the access token expires, a confidential client normally **repeats the client credentials grant to request a new access token**. Do not implement a refresh_token flow if the AS does not issue a refresh token.

Do not attempt to infer the user subject or expiration date by decoding the opaque token string. The Client tracks **expires_in** from the response and lets the RS verify token state upon use.

### 4.5. Step 4 — Client uses token to call Resource Server

~~~http
GET /catalog/items HTTP/1.1
Host: api.example.test
Authorization: Bearer opq_4M8vP2nR7sX1qL9hF6
Accept: application/json
~~~

The token must only be sent to a **trusted target API** over TLS. Do not send the same token to another API or use a query string like **?access_token=...**. A Bearer token grants authority to **anyone holding** the valid value within the token's scope, so token exposure must be prevented at every hop.

The Client may reuse the access token for multiple requests within its permitted lifetime, but must scope reuse by **Client, AS, audience/resource, scope, and security context**.

## 5. Resource Server verifies a token issued by client credentials

Unlike the token request step, the **Resource Server does not need to know the client secret** to accept a Bearer token. With an opaque access token, the RS typically sends the token to the AS's **introspection endpoint** per [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662):

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credentials-rieng-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_4M8vP2nR7sX1qL9hF6&token_type_hint=access_token
~~~

The RS uses a TLS connection and a trusted configured AS endpoint. Introspection credentials for the RS **differ from the credentials the Client uses to obtain a token**; actual authentication method depends on the AS.

Example **active** response:

~~~json
{
  "active": true,
  "client_id": "inventory-sync",
  "scope": "catalog:read",
  "aud": ["https://api.example.test/catalog"],
  "iss": "https://auth.example.test",
  "exp": 1893456000,
  "token_type": "Bearer"
}
~~~

**active** is the required field per RFC 7662; other metadata fields like **client_id**, **scope**, **aud**, **iss**, **exp** are optional. The example omits **sub** to emphasize that client credentials are usually not bound to a user. Some ASs may return **sub** as the Client identifier or a technical subject; the RS must interpret it per the AS contract and **never assume sub is a user ID**.

If the token is inactive, nonexistent, expired, revoked, or the AS does not disclose details to the RS, the response may simply be:

~~~json
{"active": false}
~~~

Do not confuse **HTTP 200 from the introspection endpoint** with the token being valid. The RS must verify **active === true** and enforce all remaining policies.

### Scope, audience, and resource authorization

| Constraint | Example | What the RS needs to do |
|---|---|---|
| **Token status** | active=true | Proceed only when the AS confirms valid status within a trusted context. |
| **Audience** | https://api.example.test/catalog | Accept only tokens intended for the exact API being called. |
| **Scope** | catalog:read | Allow only operations matching granted scopes; do not escalate from Client input. |
| **Token expiration** | exp | Do not accept expired tokens and do not cache beyond expiration. |
| **Workload identity** | client_id=inventory-sync | Map Client to service permissions; do not equate with a user. |
| **Object policy** | Only allowed to read tenant-A catalog | Verify whether the Client is allowed to access data belonging to that tenant. |

**Example:** A token with **active: true**, **catalog:read**, and the right audience may still be rejected at **GET /tenant-B/catalog** if workload **inventory-sync** is only permitted to read tenant-A.

If the AS does not return metadata that RS policy mandates, the RS may only use **pre-designed trusted bindings** or must reject. Do not treat missing scope or audience as “unrestricted”.

### Processing pseudocode at the RS

~~~text
authorizeCatalogRequest(request):
    token = extractBearerFromAuthorizationHeader(request)
    if token missing:
        return 401 with Bearer challenge

    try:
        metadata = introspectOrReadApprovedLiveCache(token, "catalog-api")
    catch AS_timeout or malformed_response or dependency_unavailable:
        return 503 Service Unavailable  // không tự cho qua

    if metadata.active is not exactly true:
        return 401 invalid_token

    if metadata.exp exists and now >= metadata.exp:
        return 401 invalid_token

    if not audienceMatchesTrustedBinding(metadata, "catalog-api"):
        return 401 invalid_token

    if not hasScope(metadata, "catalog:read"):
        return 403 insufficient_scope

    principal = resolveWorkloadIdentity(metadata.client_id, metadata)
    if not workloadMayReadTenant(principal, request.tenantId):
        return 403 Forbidden

    return processRequest()
~~~

The example uses **catalog-api** as the RS's logical audience name, which can be mapped to URI **https://api.example.test/catalog** in the AS/RS contract. This mapping must come from trusted configuration, not Client self-assertion.

## 6. Managing access token lifecycle at the Client

With client credentials, **re-requesting an access token via Client authentication** typically replaces a refresh token. Two credential types must be distinguished:

- **Client credential:** secret, private key, or certificate used by the AS to authenticate the Client; may live longer and must be stored securely and rotated/revoked per rules.
- **Access token:** shorter-lived authorization credential sent by the Client to the RS; may be revoked prior to expiration.

**Do not send client credentials to the RS in place of an access token.** Nor send an access token to the token endpoint to impersonate Client authentication.

### 6.1. Requesting a new token before expiration

Suppose the AS returns **expires_in = 600 seconds**. The Client can store the receipt timestamp and use a suitable margin, such as requesting a new token 30 seconds before expiration to avoid in-flight requests hitting expiry. The margin is an **operational configuration**, not a fixed RFC value.

~~~text
10:00:00  Xin token thành công, expires_in=600
10:00:10  Gọi catalog-api bằng token còn hạn
10:09:30  Bắt đầu xin token mới bằng client_credentials
10:09:31  AS cấp opaque token mới
10:09:31  Dùng token mới cho các request tiếp theo
10:10:00  Token cũ hết hạn tự nhiên nếu chưa bị thu hồi
~~~

If the Client receives a new token while the old token still has remaining lifetime, that **does not automatically revoke** the old token. Issued tokens may remain active simultaneously if the AS has no replacement/revocation policy.

### 6.2. Where and by what key to cache tokens?

A high-request-volume Client should **reuse valid tokens** to avoid sending a token request to the AS on every API call. A sound cache needs to:

- Cache only in a **trusted environment**; protect tokens in memory or an appropriate secret store.
- Partition by **AS, client_id, resource/audience, scope set, authentication policy, and tenant** if any; avoid using a token issued for API A at API B.
- Calculate expiration using **expires_in** and a reliable elapsed clock, with a margin for network latency and clock skew.
- **Coalesce concurrent token requests** for the same cache key so hundreds of workers do not hit the token endpoint simultaneously when a token expires.
- Never return an expired token from cache and never continue using a token rejected by the RS as **invalid_token**.
- Restrict logs, metrics, tracing, and crash dumps from containing access tokens or Client credentials.

**Client-side token caching** is a different concern from **RS-side introspection result caching**. An RS caching **active: true** for too long may accept tokens already revoked by the AS; TTL must be bounded per security requirements.

### 6.3. Token management pseudocode at the Client

~~~text
getAccessToken(resource, scopes):
    key = (trustedAS, clientIdentity, resource, canonicalScopes(scopes))

    existing = tokenCache.get(key)
    if existing exists and now < existing.renewBefore:
        return existing.token

    with singleFlightLock(key):
        existing = tokenCache.get(key)
        if existing exists and now < existing.renewBefore:
            return existing.token

        response = requestTokenFromTrustedAS(
            grant_type = "client_credentials",
            client_authentication = configuredServerSideMethod,
            resource = resource,
            scope = scopes
        )

        validateTokenResponse(response)
        tokenCache.replace(key, token = response.access_token,
                           expires = now + response.expires_in,
                           renewBefore = expires - safeMargin)
        return response.access_token
~~~

The pseudocode assumes the AS returns **expires_in** and uses an appropriate clock. A real Client must handle response receipt/completion timing, clocks, contention in shared caches, timeouts, and issuance failures. Do not invent an infinite lifetime if the AS does not return a TTL.

## 7. Token issuance errors and how to handle them

Not every token endpoint request always issues a token. Errors at the **AS** differ from errors when the **RS processes an access token**.

### 7.1. Token endpoint errors

| Situation | Common error/HTTP | Handling |
|---|---|---|
| Wrong client secret, invalid key/certificate | **invalid_client**; HTTP 401 is commonly used when matching the auth method. | Check configuration, rotate credentials, or troubleshoot authentication; do not retry infinitely with wrong secret. |
| Client not permitted to use grant | **unauthorized_client**; typically HTTP 400. | Update AS registration/permissions; do not blindly switch grants on the Client. |
| Wrong/missing grant_type parameter | **invalid_request** or **unsupported_grant_type**; typically HTTP 400. | Fix request per protocol and AS configuration. |
| Requesting invalid or unauthorized scope | **invalid_scope**; typically HTTP 400. | Adjust to approved scope; do not attempt to “self-escalate”. |
| Invalid target resource when using RFC 8707 | **invalid_target** when AS supports this mechanism. | Verify resource URI and granted permissions. |
| AS overloaded, 429, 5xx, or timeout | Dependency/transient error, depending on AS. | Timeout, backoff, and bounded retries; monitor AS health. |

Example token endpoint response when requested scope is not granted:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{"error":"invalid_scope"}
~~~

Exact codes and content depend on the situation; do not treat every AS error as **invalid_client** or ask operators to repeatedly create new secrets.

### 7.2. Errors at the Resource Server

| Case encountered by RS | Typically appropriate response | What Client should do |
|---|---|---|
| Bearer token missing or invalid | **401 Unauthorized**, possibly with **invalid_token**. | Inspect request; re-request token if allowed, retry with limits. |
| Token active but insufficient scope | **403 Forbidden**, possibly with **insufficient_scope**. | Do not repeat with a token holding the same permissions; change authorization per process. |
| Token active but Client not permitted to access resource | **403** or **404** per API policy. | Respect authorization; do not escalate scope on your own. |
| RS cannot verify due to introspection timeout/AS error | Possibly **503 Service Unavailable**. | Retry with backoff and ensure request safety. |

**Expired client credentials token**: the Client can request another access token using the **client_credentials** grant and then retry the appropriate request. However, an unbounded **401 → request new token → 401** loop both wastes resources and can mask a wrong audience/scope or AS configuration error.

**403 insufficient scope:** the Client must request a change to registered permissions or fix the API request through proper procedures. Re-requesting with the same grant and same scope **does not fix missing permissions**.

**503 from RS:** that may be an introspection outage. The Client should not assume its own credentials are wrong, nor automatically switch to another untrusted AS/RS URL.

## 8. Token revocation and Client credential rotation

### 8.1. Revoking an access token

The AS can stop recognizing an access token before expiration, for example when a workload is compromised. If the AS supports **OAuth 2.0 Token Revocation** ([RFC 7009](https://www.rfc-editor.org/rfc/rfc7009)), an authorized Client can request token revocation via the configured mechanism.

~~~http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <client-authentication>
Content-Type: application/x-www-form-urlencoded

token=opq_4M8vP2nR7sX1qL9hF6&token_type_hint=access_token
~~~

The AS authenticates the Client and processes the request per policy. **HTTP 200 from the revocation endpoint does not guarantee every RS immediately recognizes the revocation.** If an RS is caching **active: true** introspection results, the old token may continue to be accepted until cache expiry or until cache invalidation through a trusted mechanism.

### 8.2. Disabling a Client secret does not automatically invalidate access tokens

If a Client secret is leaked, the AS can block **requesting new tokens** with the old credential. Yet previously issued access tokens may remain valid if they have not been revoked or expired.

Therefore, when responding to credential exposure, address all of the following:

1. **Stop new issuance:** disable exposed credentials, issue/rotate credentials securely, and update the Client.
2. **Already-issued access tokens:** revoke tokens/sessions or establish mechanisms for RSs to reject early when needed.
3. **Permissions and audience:** re-verify maximum scopes, APIs the Client can access, and unusual changes.
4. **State synchronization:** ensure AS replicas and RSs know the new state within the committed timeframe.
5. **Audit:** trace token issuance and API usage events using safe data, without storing raw secrets/tokens.

In particular, **a Bearer token does not prove which Client holds it**. Anyone stealing a Bearer access token can use it until expiration or RS rejection. If stronger assurance is required, consider **mTLS-bound access tokens** ([RFC 8705](https://www.rfc-editor.org/rfc/rfc8705)) or **DPoP** ([RFC 9449](https://www.rfc-editor.org/rfc/rfc9449)) when supported and properly implemented by AS/RS/Client, to bind the token to proof of key possession.

## 9. Introspection cache limits and fault tolerance

Opaque tokens make the RS typically rely on the AS to know validity. If the RS calls introspection on every request, load and latency can rise; caching results reduces load, yet creates a **window accepting revoked tokens**.

Suppose the RS introspects at **10:00:00**, receives **active: true**, and caches for **30 seconds**. The AS revokes the token at **10:00:05**. In a design that checks only upon cache expiry, the RS can keep accepting the old token until **10:00:30**, nearly **25 seconds** after revocation, provided other checks pass.

When the AS returns **exp**, cache TTL must be finite and not exceed the token's remaining valid time:

~~~text
remaining = max(0, exp - now)
introspectionCacheTTL = min(configuredMaximumTTL, remaining)
~~~

If exp is absent, use a short, finite TTL per AS/RS contract; do not treat the token as infinitely valid. Caches should be partitioned by AS, RS, tenant, and introspection authorization context when the AS can return different metadata to different callers.

**When the AS does not respond and no valid introspection result remains**, the RS must follow a **fail closed** policy: do not authorize an unverifiable request; it may return 503. Allowing stale cache during an outage is a separate risk decision that must be explicitly bounded, especially for sensitive APIs.

Meanwhile, the **Client** can continue using its own access token that **remains within its communicated lifetime** during a temporary AS token endpoint outage; however, the RS remains the party deciding whether to accept the token. Once the Client has no valid token left, it cannot obtain a new one until the AS recovers or an approved fallback mechanism takes over.

### Operating multi-instance services

- Cache at the Client by exact resource/scope, using **single-flight** or request coalescing when multiple workers request tokens simultaneously.
- Bound **timeouts, retries, backoff, circuit breakers** for token endpoint and introspection.
- Ensure every RS enforces the same audience/scope policy and revocation cache limits.
- Monitor token issuance success/error, token endpoint latency, 401/403/503 rates, cache hits, and revocation detection lag.
- Use request ID, client ID, and endpoint as log context; **never log access tokens, client secrets, or verbatim Authorization headers**.

## 10. Choosing client credentials for the right context

### Scenario A — Catalog synchronization job

**inventory-sync** needs to read catalog-api. Register a confidential client having only **catalog:read** and the catalog audience; the AS issues a 10-minute opaque token. The job caches and reuses the token while unexpired. The RS introspects, verifying **active**, audience, scope, and tenant permissions.

If the job is compromised, the AS disables the Client credential to block new issuance and revokes active access tokens if required by business needs. The system measures the time until all RSs reject the old token.

### Scenario B — Invoice sending service

**billing-worker** needs to send invoices via billing-api with scope **invoice:send**. It **should not reuse the catalog:read token** or the catalog audience token. Each workload has its own registered identity and permissions, ensuring misconfiguration in one service does not automatically grant permissions to another.

### Scenario C — SPA wanting to call API on behalf of a user

A frontend app wants to fetch personal account data. An SPA is a public client; embedding a secret to call client_credentials both leaks Client credentials and makes the token represent the application rather than the user. If the use case requires user permissions, choose **authorization code + PKCE** (and OpenID Connect if user identification is needed) or an appropriate backend architecture. This **is not a case for applying client credentials directly in an SPA**.

### Scenario D — API requiring per-tenant permissions

A workload holding a token with audience catalog-api and scope catalog:read must still be checked by the RS for permissions on the specific tenant. Client credentials do not replace ACLs, policy engines, or data access controls. If tenant permissions change, AS/RS must design update and revocation mechanisms taking effect within required timeframes.

## 11. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| “Client credentials is a way to log users in without passwords.” | It is a grant for a **confidential client** to request tokens under workload permissions, not user login. |
| “Having client_id is enough to request an access token.” | The AS must **authenticate the Client**, check the grant, and enforce permission policies. |
| “An SPA with client_secret in code is a confidential client.” | Secrets in public apps can be extracted; this is insecure. |
| “A token issued by client_credentials always has sub as a user ID.” | There is no interactive user; sub, if returned, follows the AS contract and may be a technical identity. |
| “Client credentials always returns a refresh token.” | RFC 6749 specifies that a refresh token **SHOULD NOT** be included in the response. |
| “Opaque tokens must be decoded locally to know expiration.” | The Client relies on the token response; the RS uses introspection/a trusted state source. |
| “Client secret and access token are the same kind of secret.” | Client secret authenticates when **requesting a token**; access token is **presented to an API**. |
| “If the AS returns a token, the RS must allow all APIs.” | The RS still checks **active, audience, scope, and resource authorization**. |
| “Changing the client secret immediately invalidates old tokens.” | Separate policies are needed for already-issued access tokens. |
| “HTTP 200 from introspection means access is allowed.” | **active: false** can also accompany HTTP 200; the RS must read the status. |
| “Client credentials uses the same token for every service.” | Tokens must be restricted and separated by **audience/resource, scope, and granted permissions**. |
| “If the AS errors, the RS can skip verification.” | Without a valid trusted result, the RS must fail safely and not grant access. |

## 12. Self-check questions

1. What conditions make **client credentials** more suitable than **authorization code + PKCE**? Give an unsuitable example.
2. Why is **client_id** insufficient to authenticate a Client at the token endpoint? Which authentication methods can replace client_secret_basic?
3. When requesting a token, how do **scope=catalog:read** and **resource=https://api.example.test/catalog** address two different security questions?
4. The AS returns an access token with **expires_in=600** and no refresh token. What should the Client do as expiration approaches?
5. Why must a token with **active: true** but an audience for another API still be rejected by catalog-api?
6. If a token issued by client_credentials has no sub, which information should the RS use to identify the workload? What should it avoid assuming?
7. The AS revokes an access token right after the RS caches **active: true** for 60 seconds. How can post-revocation token acceptance time be affected?
8. A client secret was leaked and rotated. Why do already-issued access tokens still need checking?
9. When a Client receives **401 invalid_token** versus **403 insufficient_scope**, how should its reactions differ?
10. An API requires token revocation across all RSs within at most 5 seconds. Which components need latency bounds and testing?
11. Describe the difference between **Client credentials at the token endpoint** and **RS credentials at the introspection endpoint**.
12. Why does the **client credentials grant** not replace permission checks for specific tenants or resources?

**Remember:** The client credentials grant is for **confidential clients** needing to self-authenticate to obtain access tokens for non-interactive operations without an end user. With **opaque tokens**, the AS issues and manages state, the Client protects/reuses the token within its lifetime, and the RS verifies via introspection while enforcing **scope, audience, and data permissions**. Design quality further depends on **least privilege, Client credential protection, lifecycle/revocation, caching, and error handling**.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework, section 4.4 Client Credentials Grant](https://www.rfc-editor.org/rfc/rfc6749#section-4.4)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
