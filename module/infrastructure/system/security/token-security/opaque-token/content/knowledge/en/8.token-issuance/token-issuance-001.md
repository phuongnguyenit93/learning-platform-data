# Issuance Prerequisites

In OAuth 2.0, **token issuance** is the process by which the **Authorization Server (AS)** evaluates a valid request, checks the client, the authorization grant, and authorization policies, and then decides **whether to issue an access token, for which resource, with what permissions, and for how long**. Issuing a token is not simply generating a random string: it is a security control point before an application is allowed to call a Resource Server.

With an **opaque access token**, the token string itself does not publicly expose information about the user, scope, or expiration. The Authorization Server typically stores the associated state/metadata and provides **token introspection** (RFC 7662) so the Resource Server knows whether the token is still active. Therefore, **issuance prerequisites** must be designed alongside **verification conditions**, revocation, caching, and fault tolerance. A token issued with the wrong audience or scope cannot become safe merely because an introspection endpoint exists.

This lesson clearly explains the conditions that must be evaluated before an Authorization Server issues an opaque access token, the differences across authorization grant types, how to issue and persist state, and the errors that must be rejected right at issuance time.

## 1. What does “being issued” mean?

Consider the `Orders Portal` application wanting to call `Orders API` on behalf of an employee. A valid token issuance request must answer at least the following questions:

1. **Who is sending the request?** Which client, and has it been registered and appropriately authenticated/identified?
2. **What is the basis for authorization?** An authorization code, refresh token, client credentials, or another supported grant?
3. **Which subject is being represented?** A user, a service account, or another subject according to the grant's semantics?
4. **Which permissions are actually allowed?** Which scopes fall within the grant's permissions and current policies?
5. **Who is the token intended for?** Which audience/resource is permitted to receive the token, such as `orders-api` exclusively?
6. **How long is the token valid and under what constraints?** TTL, session, organization, tenant, client, and sender constraint if any?
7. **Are there any denial conditions?** Is the grant revoked, the account locked, the client disabled, the risk high, or the data unverifiable?

Only when the necessary conditions are met does the AS issue the token with its metadata and state stored consistently. The Resource Server must still re-verify the token and access permissions on every request; **successful issuance is not permanent access permission or permission to access every API**.

### 1.1. Distinguishing authentication, authorization, and verification

| Activity | Primary component | Question to resolve |
|---|---|---|
| User authentication | Identity Provider or AS authentication function | Who is the user, and how did they prove their identity? |
| Client authentication/identification | Authorization Server | Which client is calling, and can it prove its identity according to its client type? |
| Issuing an authorization grant | Authorization Server | Which resources is the client allowed to request according to consent and policy? |
| **Issuing an access token** | **Authorization Server** | Are the grant and client still valid; what permissions, audience, and TTL should the token have? |
| Verifying an opaque access token | Resource Server with AS introspection | Does the token have `active=true`, and the right audience, scope, and lifetime? |
| Authorization on business data | Resource Server | Does the subject have permission to read this specific order or modify this specific transaction? |

In OpenID Connect (OIDC), an **ID token** typically serves to inform the client of the sign-in result; do not use an ID token in place of an access token to call APIs. A **refresh token** serves to request a new access token via the token endpoint, not as a long-lived access token.

## 2. The set of issuance prerequisites: layered checks

The order below is a **control design model**, not a single algorithm mandated by an RFC. The goal is to prevent a request from being approved despite missing information or violating an important constraint.

### Prerequisite 1. Protocol-compliant request and correct endpoint

The AS needs to verify that the request arrives at the right endpoint, with the right HTTP method and required format. For an OAuth 2.0 token endpoint, the request is typically `POST` with an `application/x-www-form-urlencoded` body and a supported `grant_type`. Parse parameters strictly, guard against duplicate parameters causing ambiguity, limit request size, and reject invalid values.

Do not issue an access token just because a request contains `client_id` or a string resembling an authorization code. There must be a **valid authorization grant** according to the mechanism the server has configured.

### Prerequisite 2. Client is registered and permitted to use the grant

The AS identifies `client_id` and the client configuration:

- Does the client exist, is it active, and is it allowed to use the requested `grant_type`?
- Is the client **confidential** or **public**? For a confidential client, does the authentication method match the configuration (for example `client_secret_basic`, private_key_jwt, or mTLS)?
- Is the client blocked, are its credentials revoked, or has it exceeded the token endpoint rate-limit policy?
- For a public client, is the client bound to the authorization code/refresh token properly identified? **`client_id` itself is not a secret**, so it does not replace proof of token possession or the grant's security conditions.

Do not allow a client to switch on its own to a prohibited grant simply because the token endpoint technically implements it.

### Prerequisite 3. Authorization grant is genuinely valid

The grant is the basis for the AS to issue a token, not data merely self-asserted by the client. The AS must verify **the exact conditions of each grant**:

- **Authorization Code:** the code is unexpired/unused, belongs to the right client and redirect URI, and PKCE is valid; the grant, session, and consent remain permitted under policy.
- **Refresh Token:** the refresh token belongs to the client, is still valid, has not been revoked/consumed, meets rotation or sender-constraint policy conditions, and the associated grant remains valid.
- **Client Credentials:** a confidential client authenticates properly, is allowed to act under its own identity, and requests the exact scopes/resources granted to the client. Do not automatically assign a user just because the client has a name similar to an account.
- **Extension grants:** such as token exchange or JWT bearer assertion only work if the AS supports them and checks all constraints of the chosen protocol. Do not treat an assertion with a valid signature as sufficient if the issuer, audience, subject, or exchange permission is inappropriate.

In new designs, **do not use the Resource Owner Password Credentials grant (password grant)**; OAuth 2.0 Security Best Current Practice (RFC 9700) requires not using this grant because it forces the client to handle the user's password and weakens modern authentication controls.

### Prerequisite 4. Issued authorization remains effective

Even when the grant is structurally valid, the AS may have to reject the request when **the client is disabled, consent is revoked, the grant is terminated, the account or organization is locked**, or risk rules forbid it. Policy must clearly define which account/session states affect token issuance.

For example, an authorization code was issued before an administrator locked the account. If policy requires account lock to block issuing new tokens, the token endpoint must check current state; do not rely solely on data stored when the code was issued.

### Prerequisite 5. Scope and audience do not exceed granted permissions

- **Scope** describes granted permissions such as `orders:read`, `orders:write`.
- **Audience/resource** identifies which Resource Server may use the access token, such as `orders-api`.
- **Business/tenant policy** defines deeper restrictions, for example the client may only access data within the authorized tenant.

An issuance request must be bounded by **the intersection of grant permissions, client configuration, user policy, and resource policy**. A scope sent by the client does not automatically become an approved permission. If an API requires an audience and the AS cannot determine the exact resource, it must reject or require valid information instead of issuing a token usable for “every API”.

RFC 8707 defines the `resource` parameter for the client to specify the target Resource Server; syntax, support, and rejection rules such as `invalid_target` depend on the implementation. The AS should issue tokens with a single audience or a limited set of audiences matching actual requirements.

### Prerequisite 6. Lifetime and security constraints

The AS needs to choose an **access token lifetime** suitable for the client type, API sensitivity, revocation capability, and caching strategy. For example, 5–15 minutes may fit one system, but **OAuth 2.0 does not mandate a universal TTL value**.

If policy requires a sender-constrained access token such as an **mTLS-bound** or **DPoP-bound token**, the AS must identify the bound key/certificate, record the binding metadata, and ensure the Resource Server knows how to verify proof of possession. Merely adding a `cnf` field while the Resource Server skips proof verification does not create an effective sender constraint.

### Prerequisite 7. Successful issuance and state persistence

The AS only returns a token once it has generated an **unpredictable value**, established the proper state/metadata, persisted the required data, and committed critical updates. Do not return a “successful” token when the token store cannot yet guarantee the token is lookable, or when consumption of the authorization code/refresh token is inconsistent.

This is especially critical for opaque tokens: Resource Servers will rely on introspection to know state, audience, scope, and expiration. A token returned to the client before being properly persisted/replicated may be anomalously rejected by the API.

## 3. Prerequisite matrix by OAuth 2.0 grant type

| Grant type | Basis for token issuance | Key mandatory checks | Subject of the access token |
|---|---|---|---|
| Authorization Code + PKCE | Code generated after a valid authorization request | Client/redirect URI/PKCE, single-use code, grant, scope/resource | Usually the authorizing user |
| Refresh Token | RT from a previous grant | Client binding, RT/grant state, expiry, rotation/sender constraint, remaining permissions | Per grant semantics, usually continuing the authorized permissions |
| Client Credentials | Client authenticates itself | Eligible confidential client only, permitted grant, service permissions | Client/service identity, not implicitly a user |
| Token Exchange (RFC 8693) | Existing token and exchange permission of the caller | Subject token, client, actor/delegation, target resource, permissions within policy | Per delegation/impersonation semantics approved by the AS |
| JWT Bearer Assertion (RFC 7523) if supported | Signed assertion from a trusted party | Issuer, token endpoint audience, signature, `exp`, replay, subject | Per trust configuration and grant |

**Note:** not every Authorization Server supports all grants. An unsupported grant must be rejected; the presence of a parameter with the right name does not make a grant valid.

## 4. Issuance decision diagram

The following flow illustrates how a token endpoint can enforce the prerequisites:

```mermaid
flowchart TD
    A[Nhận POST token request] --> B{Cú pháp và grant_type hợp lệ?}
    B -->|Không| X[Từ chối theo lỗi OAuth phù hợp]
    B -->|Có| C{Client đã được nhận diện / xác thực phù hợp?}
    C -->|Không| X
    C -->|Có| D{Client được phép dùng grant này?}
    D -->|Không| X
    D -->|Có| E{Grant hợp lệ, chưa dùng, chưa bị thu hồi?}
    E -->|Không| X
    E -->|Có| F{Scope, audience và chính sách cho phép?}
    F -->|Không| X
    F -->|Có| G{Thời hạn và ràng buộc token xác định được?}
    G -->|Không| X
    G -->|Có| H[Tạo opaque token ngẫu nhiên và metadata]
    H --> I{Lưu / commit trạng thái thành công?}
    I -->|Không| Y[Lỗi dịch vụ; không phát hành token]
    I -->|Có| J[Trả access_token, token_type, expires_in, scope nếu có]
```

Distinguish **invalid request/grant errors** from **database or AS unavailability errors**. Do not lump every case into `invalid_grant`, because the client will treat the session as expired and force the user to log in again when the real issue is a temporary outage.

## 5. Example: issuing an opaque token with Authorization Code + PKCE

Suppose a user logs into `Orders Portal`. The client is registered with the AS and is permitted to request `orders:read` for `Orders API`. The AS issues an authorization code after the user completes authentication/consent per policy.

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant C as Orders Portal (Client)
    participant A as Authorization Server
    participant S as Token/Grant Store
    participant R as Orders API
    C->>A: /authorize + client_id, scope, resource, PKCE, state
    A->>U: Xác thực người dùng và consent nếu cần
    U-->>A: Hoàn tất
    A-->>C: Authorization code + state
    C->>A: POST /token, code + code_verifier
    A->>A: Kiểm tra client, code một lần, PKCE, grant, quyền
    A->>S: Tạo opaque token AT1 + metadata và commit
    S-->>A: Thành công
    A-->>C: AT1, token_type=Bearer, expires_in=600
    C->>R: GET /orders + Bearer AT1
    R->>A: POST /introspect (xác thực Orders API)
    A-->>R: active=true, aud, scope, exp, sub...
    R->>R: Kiểm tra audience, scope, quyền dữ liệu
    R-->>C: Phản hồi API theo quyền
```

In the following code exchange request, values in `<...>` are only placeholders:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&client_id=orders-web&code=<single-use-authorization-code>&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&code_verifier=<original-pkce-verifier>
```

This is a **public client** example using PKCE. If the client is **confidential**, it must also authenticate to the AS via its registered method; it must not rely solely on `client_id`.

The AS may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "AT-opaque-unpredictable-value",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
```

**Why was the request accepted?** The code was issued to the right client, PKCE matched, the grant was not revoked, the `orders:read` scope was allowed, the audience matched Orders API, and the AS successfully created/persisted the token state.

**Why is there no `refresh_token`?** Issuing a refresh token is a separate decision; not every client or grant is eligible. If the AS issues a refresh token, the client must satisfy the corresponding token protection and anti-replay policies.

### 5.1. How might issuance data be stored?

An **illustrative** internal record (not a JSON structure mandated by OAuth 2.0):

```json
{
  "token_fingerprint": "<server-side-HMAC-or-hash>",
  "token_type": "access_token",
  "issuer": "https://auth.example.test",
  "client_id": "orders-web",
  "subject_id": "user-123",
  "grant_id": "grant-456",
  "audience": ["https://api.example.test/orders"],
  "scope": ["orders:read"],
  "issued_at": 1796400000,
  "expires_at": 1796400600,
  "status": "ACTIVE"
}
```

The AS needs to generate opaque tokens using a **high-entropy CSPRNG**, such as 256 random bits as a design choice; do not construct tokens from user IDs, timestamps, or incrementing numbers. If the token has sufficiently high entropy, storing an appropriate HMAC/hash for lookup can reduce impact if server data is leaked. The raw token remains a **bearer credential** that must be protected on the client and in transit.

### 5.2. Why check audience right at issuance?

If the AS issues an `orders:read` token without binding an audience, another API might accidentally accept that token if it also sees a `read` scope. This is the risk of **cross-resource token reuse**. Issuing a token with the proper `audience` enables the Resource Server to prevent the token from being used at an unintended API.

For example, the AS issues a token for `Orders API`, and then the client tries to use it at `Payments API`. Even if the token is unexpired and has a valid signature/is `active`, **Payments API must reject it** because the audience does not match, regardless of whether the client logged in legitimately.

## 6. Example: issuing a token with Client Credentials

A batch processing service `warehouse-sync` needs to read inventory information, with no interactive user. The AS can use the **client credentials grant** to issue an access token for the service identity.

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <warehouse-sync-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory%3Aread&resource=https%3A%2F%2Fapi.example.test%2Finventory
```

The Authorization Server only issues the token when:

1. The client is a confidential client with valid credentials and is currently permitted to operate.
2. `client_credentials` is in the list of grants authorized for the client.
3. The `inventory:read` scope and the `Inventory API` resource are permitted by the client's configuration.
4. No blocking policy applies, credentials are not revoked, and binding conditions are satisfied.
5. The AS successfully persists the opaque access token state; the token is issued with an appropriate lifetime.

An illustrative result:

```json
{
  "access_token": "AT-opaque-service-credential",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "inventory:read"
}
```

Do not automatically attach `sub=user-123` or user roles to this token. The token subject under **client credentials semantics** is the client/service identity; mapping it to `sub` or other metadata depends on the AS profile. Under OAuth 2.0, a client credentials grant response normally **does not include a refresh token**; the client can authenticate itself to request a new access token.

## 7. Example: issuing a new access token from a refresh token

The client received a valid refresh token from an earlier grant. When the access token is about to expire, the client calls the token endpoint:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<RT1>&scope=orders%3Aread
```

The AS needs to verify that the RT belongs to the right client, the grant is still valid, it does not exceed the original scope/resource, and it is neither expired nor revoked. If **rotation** applies, the AS must also ensure the RT has not already been consumed. If a **sender constraint** applies, the AS verifies the appropriate key/certificate proof of possession.

If valid, the AS may issue a new access token and a new RT:

```json
{
  "access_token": "AT2-opaque-unpredictable-value",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read",
  "refresh_token": "RT2-opaque-unpredictable-value"
}
```

**A new access token must not be issued** when the RT is revoked, expired, or the grant is terminated. Every new access token must continue to comply with the audience, scope, lifetime, and policies at issuance time. Holding a valid RT does not allow switching to an audience or scope outside the approved permissions.

RFC 9700 requires **public clients** to use refresh token rotation or sender-constrained refresh tokens to detect replay. With rotation, the AS must transition the old RT to consumed state and persist the new RT **atomically** to prevent two concurrent requests from both succeeding from the same old RT.

## 8. Conditions on TTL, revocation, and when permissions take effect

**Issuance at time T** does not guarantee the token will remain valid at T+1. The AS may revoke the token, the user may be locked, the grant may expire, or the token may reach its time limit.

### 8.1. Choosing controlled lifetimes

Example internal policy for `Orders API`:

| Context | Illustrative TTL | Reason to consider |
|---|---:|---|
| Opaque access token for regular order reads | 10 minutes | Limits token age without causing overly frequent refreshes |
| Opaque access token for high-risk operations | 2 minutes | Narrows the window of using an exposed token |
| Service token for a short batch job | 5 minutes | Limits credential lifespan when the job finishes |
| User session refresh token | Per session absolute/idle limit, e.g. 7 days/24 hours | Maintains UX but must have rotation/revocation |

The values above **are not mandatory standard TTLs**. Shorter lifetimes increase token endpoint call volume and demand better concurrent error/refresh management. Longer lifetimes extend risk when a credential is exposed.

### 8.2. Revoking a token after issuance

OAuth 2.0 Token Revocation (RFC 7009) supports clients requesting token revocation. The Authorization Server can also invalidate tokens due to internal policy, security events, or grant state changes.

With an opaque access token, the Resource Server can introspect and receive `active:false` when the token is revoked. However, if the Resource Server **caches** an `active:true` result for 30 seconds, the newly revoked token may still be accepted during the remaining cache TTL. Issuance prerequisites must be paired with **measurable revocation targets**, rather than relying solely on the AS supporting revoke.

### 8.3. Resource Server verification boundaries

Example introspection request from Orders API:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
```

Illustrative response:

```json
{
  "active": true,
  "client_id": "orders-web",
  "sub": "user-123",
  "aud": "https://api.example.test/orders",
  "scope": "orders:read",
  "exp": 1796400600
}
```

The AS is responsible for protecting the introspection endpoint, authenticating/authorizing the caller, and returning only appropriate metadata. The API is responsible for checking `active`, audience, scope, expiration, and permissions on the specific order. A successfully issued token is still **insufficient** for the API to return `200 OK` if the user lacks permission on the requested order.

## 9. Issuance verification pseudocode at the Authorization Server

The following illustrates the verification layers. This is **conceptual pseudocode**, not a production implementation; each grant needs additional protocol, storage, and error-handling steps.

```text
issue_access_token(request):
    validate_token_endpoint_request_format(request)

    client = authenticate_or_identify_client(request)
    if client is invalid:
        return invalid_client_or_invalid_request_as_applicable

    if not client.active or not client.allows(request.grant_type):
        return unauthorized_client

    grant = validate_grant_for_client(request, client)
    if not grant.valid:
        return invalid_grant_or_specific_grant_error

    if grant.revoked or policy_denies_current_context(grant, client):
        return invalid_grant_or_authorization_denial

    requested = parse_scope_and_resource(request)
    effective = intersect_authorized_permissions(
        grant.permissions,
        client.allowed_permissions,
        resource_policy(requested.resource),
        current_subject_policy(grant.subject)
    )
    if not target_and_scopes_allowed(requested, effective):
        return invalid_scope_or_invalid_target

    restrictions = decide_ttl_and_sender_constraints(
        client, grant, requested.resource, current_risk_context
    )
    if restrictions cannot be enforced:
        return authorization_denial

    BEGIN TRANSACTION
        atomically_consume_grant_material_if_required(grant)
        secret = cryptographically_secure_random_token()
        persist_token_state_and_metadata(
            hash(secret), client, grant, effective, restrictions
        )
    COMMIT

    return no_store_token_response(
        access_token=secret,
        token_type="Bearer",
        expires_in=restrictions.access_token_ttl,
        scope=effective.scope
    )
```

**Important invariants:**

- The AS does not issue tokens exceeding permitted scopes/resources.
- A token is valid only within the defined lifetime and constraints.
- An authorization code is consumed only once; reuse of a rotated refresh token must be detected per policy.
- If the issuance transaction has not succeeded, the AS does not return a token that the Resource Server cannot verify.
- Token metadata accurately links issuer, client, subject/grant, and state so revocation/introspection is meaningful.

In distributed deployments, transactions, compare-and-swap, or equivalent mechanisms are needed so multiple AS instances do not process the same authorization code/refresh token into multiple unauthorized issuances.

## 10. Cases where issuance must be rejected

| Request/incident | Why reject? | Appropriate OAuth error or handling |
|---|---|---|
| Missing `grant_type` or malformed body | Invalid request | `invalid_request` |
| `grant_type` not supported by the server | Server does not implement the grant type | `unsupported_grant_type` |
| Client not permitted to use this grant | Violates client configuration | `unauthorized_client` |
| Confidential client provides wrong credentials | Cannot authenticate client | `invalid_client` |
| Authorization code expired, wrong client, or already used | Invalid grant | `invalid_grant` |
| `code_verifier` does not match code's challenge | Fails PKCE check | Reject code exchange with corresponding error, typically `invalid_grant` |
| Refresh token expired/revoked/consumed | No remaining basis for issuance | `invalid_grant`; handle replay if needed |
| Scope outside grant permissions | Cannot self-escalate permissions | `invalid_scope` or reject per contract |
| Resource/audience unsupported or disallowed | Token would target wrong destination | Possibly `invalid_target` per RFC 8707 |
| Account or grant locked per policy | No remaining permission to issue | Reject per grant/policy, do not create token |
| Token store unreachable | Cannot safely verify or commit | Temporary service error; do **not** issue token anyway |

Some OAuth errors have specific HTTP codes/bodies depending on endpoint and protocol. Do not force one single code for every type of rejection. **An AS/DB error does not mean the authorization grant is wrong**: returning `invalid_grant` for a timeout may cause the client to clear a valid session and abruptly force the user to log in again.

## 11. Safe issuance in distributed systems

Issuance prerequisites do not stop at `if` logic inside a single AS instance. Tokens are issued accurately when state storage and monitoring components can uphold the committed security properties.

### 11.1. Consistency and commits

A multi-instance Authorization Server must ensure:

- All instances observe consumed authorization codes, rotated refresh tokens, or revoked grants consistently.
- Checking `ACTIVE` and then marking `CONSUMED` happens atomically, avoiding issuing two new access tokens/RTs from one old RT due to a race condition.
- Token records and metadata are committed before returning a success response.
- Introspection reads do not return stale state beyond the consistency bound accepted by policy.

Implementation approaches may include database transactions, atomic compare-and-swap, properly managed distributed locks, or a token store layer supporting atomic operations. Choose according to the actual system, rather than implicitly assuming all caches are consistent.

### 11.2. Protecting the token endpoint

The token endpoint needs TLS, proper client authentication, rate limiting, brute-force protection, request size limits, error observability, and **no logging of raw credentials**. Responses containing bearer access tokens must be marked against unintended caching, such as `Cache-Control: no-store` and `Pragma: no-cache`.

If using **DPoP/mTLS-bound tokens**, the token endpoint must verify the proof or certificate according to the supported mechanism and the Resource Server must verify the corresponding sender constraint; some clients will be unable to use this mechanism if they cannot store keys securely.

### 11.3. Fault tolerance

When the token store is unavailable or the AS cannot verify the grant, the system should **fail closed** at the issuance point: do not issue an unverified token. Clients may do bounded retries with backoff/jitter per policy, but must note that a single-use authorization code or rotated RT may have already been consumed before the connection dropped.

On the Resource Server side, if introspection fails, only use an **unexpired** positive cache result if policy allows; never turn a timeout into `active:true`, and never extend TTL on its own. If unable to verify, reject safely and return an appropriate service error, such as `503 Service Unavailable` per contract.

## 12. Real-world scenario: order read permission and payment permission

A commerce platform has `Orders API` and `Payments API`, plus an Authorization Server issuing **opaque access tokens**. Client `operations-web` has consent for `orders:read`, and does not yet have `payments:create`.

| Step | Request/condition | AS/API decision |
|---|---|---|
| 1 | User logs in, client requests `orders:read` for `orders-api` | AS issues code when client, auth, and consent are valid |
| 2 | Client exchanges code with valid PKCE, unused code | AS issues opaque AT1 with `aud=orders-api`, `scope=orders:read` |
| 3 | Client uses AT1 to call `GET /orders` | Orders API introspects, checks audience, scope, and order permissions; allows when authorized |
| 4 | Client uses AT1 to call `POST /payments` | Payments API rejects due to invalid audience/scope |
| 5 | Client requests new token for `payments-api` with `payments:create` without a grant | AS rejects or requires an appropriate new authorization flow |
| 6 | Administrator revokes `orders:read` grant | AS blocks issuing new tokens from the grant; invalidates related ATs per policy |
| 7 | Orders API still has a 15-second positive introspection cache | May continue accepting the old token for the remaining cache TTL |
| 8 | Token store encounters an error during token issuance | AS does not issue a token; returns a temporary error instead of skipping checks |

This scenario clarifies two control points: **the AS controls permission scope right at issuance**, while **the Resource Server controls validity and actual permissions at access time**. Both points must align on policy, yet neither can replace the other.

## 13. Opaque token issuance prerequisite design checklist

Before deploying or testing an Authorization Server, verify:

1. **Client:** every client has its own `client_id`, clear status, valid authentication method, and list of permitted grants.
2. **Grant:** single-use code, matching redirect URI and PKCE; refresh token checked for state/constraints; client credentials grant restricted to eligible clients.
3. **Consent and state:** grant, account, tenant, and policy permissions must be checked before issuing a new token.
4. **Scope:** the access token must not carry permissions exceeding the grant, client configuration, and resource policy.
5. **Audience:** the token must be issued for a specific Resource Server; the target API checks the audience.
6. **Lifetime:** access token TTL matches the risk profile; do not confuse access token and refresh token lifetimes.
7. **Randomness and secrets:** use a CSPRNG, protect bearer tokens, avoid storing raw tokens, and do not write them to logs/URLs.
8. **State persistence:** issue and commit token/grant data consistently before returning success.
9. **Revocation:** have a revoke policy, block issuance after a grant is revoked, and handle impact on already-issued access tokens.
10. **Introspection:** Resource Server verifies `active`, `aud`, `scope`, expiration, and business permissions; introspection endpoint is protected.
11. **Caching:** bound positive status cache TTL per revocation requirements, and do not accept expired data.
12. **Fault tolerance:** distinguish OAuth errors from timeouts/5xx; fail closed when unable to verify/commit; monitor latency, issuance failures, and revocation lag.
13. **Replay:** if issuing refresh tokens to public clients, enforce rotation or sender constraint; operate reuse detection for already-used tokens.
14. **Auditing:** record token issuance events tied to client, grant, policy decision, issuer/resource, and safe metadata, avoiding leaking access/refresh tokens.

## 14. Misconceptions to avoid

**“Once a client logs in successfully, the AS must issue tokens for all APIs.”** False. Identity authentication is only one condition; the AS must evaluate the grant, consent, scope, audience, and resource policies.

**“Having an authorization code means it can be exchanged for tokens as many times as desired.”** False. Authorization codes are short-lived, bound to client/redirect URI, and single-use; PKCE helps protect the code exchange process.

**“If a client sends `scope=admin`, the new token automatically gets admin permission.”** False. The AS may only grant permissions within the actual grant and policies.

**“An opaque token is a random string so it needs no metadata.”** False. The AS needs state, client/grant, scope, audience, and expiration for introspection and revocation to be meaningful.

**“An `active:true` token can be used for any Resource Server.”** False. Audience restricts the token's target; each API must check its own permissions and data policy.

**“A refresh token is always issued alongside an access token.”** False. Issuing an RT is optional and requires its own credential protection policy.

**“Token expiration is determined by the client's clock.”** False. The Authorization Server/Resource Server verifies expiration based on trusted data; the client only estimates when to refresh.

**“Once the AS has revoked a token, every API blocks it immediately.”** False. Introspection caches and distributed data can create lag; the design must measure and bound revocation lag.

**“On a database error, temporary tokens can be issued to keep the system running.”** False. Without proof of a valid grant/state or ability to commit the record, no token may be issued.

## 15. Conclusion

**Issuance prerequisites** are the Authorization Server's policy decision point: a token is only issued when **the client is valid, the authorization grant is right, permissions and audience are allowed, lifetime/constraints are determined, and state is persisted consistently**. With opaque access tokens, issuance also establishes the data enabling Resource Servers to verify validity via introspection and enabling the system to revoke tokens when needed.

A secure design requires connecting the **issuance point** to the **usage point**: scope and audience are bounded from the start, the Resource Server checks permissions on every request, lifetimes/caching align with revocation requirements, and the AS refuses issuance when unable to verify or commit. As a result, tokens are issued for the right purpose and remain controllable throughout their lifecycle.

**Standard references:** RFC 6749 (OAuth 2.0 Authorization Framework), RFC 6750 (Bearer Token Usage), RFC 7009 (Token Revocation), RFC 7523 (JWT Authorization Grants), RFC 7636 (PKCE), RFC 7662 (Token Introspection), RFC 8693 (Token Exchange), RFC 8707 (Resource Indicators), RFC 9449 (DPoP), and RFC 9700 (OAuth 2.0 Security Best Current Practice).
