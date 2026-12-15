# Least Privilege for Tokens

A system can verify JWT signatures completely accurately and still leak data. For example, `reporting-service` only needs to read aggregated reports, yet it is issued an access token that can delete orders, access employee records, and call every API. When that token is stolen, the attacker inherits all those unnecessary permissions. This is an **overprivilege** flaw, not a signing algorithm bug.

The principle of **least privilege** requires that every user, application, service, and token receive only **the permissions actually needed to complete a task, on the right resources, for the necessary duration**. For tokens, this principle affects grant scopes, where tokens can be used, how APIs enforce permissions, and revocation mechanisms when risk changes.

This lesson belongs to the **Authorization** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. Its content connects trust models, token lifecycles, JWT/opaque tokens, access/refresh tokens, OAuth 2.0/OIDC, issuer, scope, audience, claims, storage, revocation, and preventing token theft or replay.

After this lesson, you will be able to:

- Design access tokens with scope, audience, subject, and lifetime tailored to each API and task.
- Distinguish **token permissions**, **user/service permissions**, and **record-level permissions**.
- Apply least privilege to web, mobile, and service-to-service (S2S) architectures, including when an API calls downstream on behalf of a user.
- Explain why a valid signature, an `admin` role, or a broad scope cannot by itself authorize every operation.
- Design permission checks, downscoping when forwarding, lifecycle management, monitoring, and anti-privilege-escalation tests.

## 1. At Which Boundaries Does Least Privilege Apply?

Suppose a sales employee signs in successfully and wants to view an order. Effective permissions must be evaluated from multiple angles:

1. **Identity:** who is requesting? Is the issuer that minted the credential trusted?
2. **Token capability:** at which API can the access token be used, and what scopes/permissions does it hold?
3. **Subject permissions:** what roles, relationships, or business permissions does the user/service hold under current policy?
4. **Target data object:** does the order belong to the exact tenant/store/user permitted access?
5. **Transaction context:** does the operation require recent MFA, additional approval, thresholds, or a suitable business state?

**One satisfied condition does not compensate for a failed one.** An access token with `orders.read` does not automatically permit viewing every order. An employee with a `manager` role cannot use a token intended for another API. Strong MFA does not automatically grant `payments.refund`.

```mermaid
flowchart TD
    REQ[Request to API] --> AUTHN[Valid access token and matching audience?]
    AUTHN -->|No| X401[401 Unauthorized]
    AUTHN -->|Yes| SCOPE[Sufficient scope for operation?]
    SCOPE -->|No| X403[403 Forbidden]
    SCOPE -->|Yes| ACTOR[Subject authorized by policy?]
    ACTOR -->|No| X403
    ACTOR -->|Yes| OBJECT[Right owner, tenant, object, and context?]
    OBJECT -->|No| X403
    OBJECT -->|Yes| PASS[Allow action]
```

The permission check model is the **intersection of allowed conditions**, not the union of permissions. If a token only has `orders.read` while the user is allowed to write, an order modification request is still denied using that token. If a token has `orders.write` while the user does not belong to the tenant containing the order, the API must still deny it.

## 2. Dimensions Along Which an Access Token Must Be Constrained

| Constraint Dimension | Design Question | Example |
| --- | --- | --- |
| **Subject and client** | Which user, service, or application is the token bound to? | `sub=user-42`, `client_id=backoffice-web` |
| **Audience / resource** | At which API alone may the token be used? | `aud=https://api.example.com/orders` |
| **Operation** | Allowed to read, create, edit, delete, or refund? | `scope=orders.read` |
| **Specific data** | Does the subject have rights to this record/tenant? | Only orders of `tenant-a` |
| **Time and session** | How long do privileges last; how are they renewed/revoked? | Access token expires after a short duration |
| **Context and delegation** | Are approval, fresh authentication, or tracking the service acting on behalf of a user needed? | Refunds require a sufficiently trusted context |

Access tokens are typically **bearer tokens**: any party holding the token string can attempt to exercise the privileges it represents. Restricting permissions and lifetimes reduces damage upon token exposure; HTTPS, device protection, XSS prevention, monitoring, and sender-constrained tokens reduce the likelihood of theft and replay.

### Scope, Role, and Object Policy Are Distinct Layers

| Concept | Example | Primary Decision Point |
| --- | --- | --- |
| **Access token scope** | `orders.read`, `orders.create` | Authorization server issues per policy; resource server verifies |
| **Business role/permission** | `seller`, `store-manager` | Authorization system and trusted data |
| **Object-level policy** | Seller can only view orders belonging to their store | Resource server enforces against business data |
| **Context policy** | Large refunds require recent MFA and approval | Business service/IdP/risk policy |

OAuth 2.0 `scope` describes the authorized access boundary. It **has no universal naming set** across all APIs: `orders.read` and `refund.execute` are system-defined names. Roles in a JWT likewise do not carry identical semantics across systems without an explicit contract. The `tenant_id` claim, if present, is trustworthy only after verifying the issuer; it does not implicitly replace checking tenant permissions against current data.

## 3. Division of Responsibilities Between Authorization Server and Resource Server

The **Authorization Server (AS)** identifies the client, the subject, grantable privileges, policies, and target APIs before minting an access token. The AS must **constrain client requests**: a client requesting `admin:*` does not mean the AS grants `admin:*`. User consent cannot exceed the user's own current permissions or the permissions the client is allowed to receive.

The **Resource Server (RS)** is the API holding the resources. The RS verifies the token **and** decides for itself whether the request may proceed. One cannot infer from a scope present in the token that a specific order belongs to the user. Checks must be enforced consistently across endpoints and business logic, including internal call paths.

```mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization server
    participant API as Orders API
    participant DB as Data/Policy
    C->>AS: Request access token for Orders API + orders.read
    AS->>AS: Check client, subject, policy, and scopes
    AS-->>C: Token with matching audience/scope/expiry
    C->>API: GET /orders/42 + bearer token
    API->>API: Signature/introspection, iss, aud, exp, scope
    API->>DB: Check owner, tenant, state of order 42
    DB-->>API: Current policy decision
    API-->>C: 200 if all checks PASS; otherwise deny
```

**Claims are assertions from the issuer, not directives forcing the API to allow access.** A request that injects `X-Role: admin` or `tenant_id=other-company` must not escalate privileges when those values come solely from the client.

## 4. Designing Appropriately Granular Scopes

### 4.1. Naming Scopes After Business Capabilities

For the Orders API, a scope contract could look like:

| Scope | Intended Effect | Who Typically Needs It? |
| --- | --- | --- |
| `orders.read` | Read orders the subject is allowed to view | Sales web app, reporting |
| `orders.create` | Create new orders within valid boundaries | Checkout service |
| `orders.update` | Modify fields allowed by policy | Order processing staff |
| `orders.cancel` | Cancel orders subject to status rules | Cancellation handling service |
| `orders.refund` | Initiate refunds under a separate policy | Refund service / authorized staff |

Do not grant `orders.manage` to every client when `report-dashboard` only needs to read and `checkout-service` only needs to create. However, **you do not necessarily need one scope per endpoint or per record**: overly fine-grained splitting can make policies hard to manage, hard to audit, and leave unused privileges behind.

A reasonable boundary is **meaningful business capabilities**. Reads are usually separated from writes; sensitive cancel/refund operations should be separated from routine updates. Scope names must be documented, mapped to clear actions, and accompanied by an evolution strategy as the API grows.

### 4.2. Why `orders.read` Still Requires Owner Checks

Suppose an access token has the following illustrative JWT payload (claims cannot be trusted before signature verification):

```json
{
  "iss": "https://auth.example.com",
  "sub": "user-42",
  "aud": "https://api.example.com/orders",
  "scope": "orders.read",
  "iat": 1795000000,
  "exp": 1795000900
}
```

This token only indicates that a read request to Orders API **may be considered**. It does not confirm that `user-42` owns every order. When the client calls `GET /orders/9001`, the API must still query data and check owner, tenant, and business relationship/role before returning a result. Relying solely on scope causes **Broken Object Level Authorization (BOLA/IDOR)**.

Implementation principles:

- **Deny by default:** if no explicit allow policy applies, deny.
- Verify principal and entitlements from trusted sources; cross-check against current data.
- Check permissions at both **record (row/object)** and **field/property** levels when needed.
- Never use a client-supplied tenant ID as proof of permission to access that tenant.
- Apply the same policy across REST, GraphQL, jobs, bulk/export endpoints, and internal call flows.

## 5. Audience: Tokens Must Be Used at the Right API

**Audience** is typically the next critical boundary right after scope. A token issued for the Billing API must not be accepted by the Inventory API simply because both share the same issuer and valid signature. If an API ignores `aud`, an attacker can reuse a valid token elsewhere.

Illustrative JWT access token example (decoded payload):

```json
{
  "iss": "https://auth.example.com",
  "sub": "inventory-service",
  "aud": "https://api.example.com/pricing",
  "client_id": "inventory-service",
  "scope": "prices.read",
  "iat": 1795000000,
  "nbf": 1795000000,
  "exp": 1795000600,
  "jti": "pricing-token-001"
}
```

`pricing-api` may evaluate the token if issuer, signature, profile, audience, and conditions are valid; `payroll-api` must reject it because the token **is not intended for it**. The `aud` value is an agreed-upon identifier, not necessarily a reachable URL. A token with multiple audiences may be issued under specific architectures, but unnecessarily broad audiences should be avoided because they increase the number of services accepting the token.

OAuth 2.0 provides **Resource Indicators** (RFC 8707): the client can specify the target resource, such as `resource=https://api.example.com/pricing`. The AS still decides whether the request is valid and how resources map to audiences. **Do not assume** merely sending `resource` guarantees receiving the corresponding `aud`; client and API must follow the exact deployment contract.

### Scope Does Not Replace Audience

| Token | Audience | Scope | Allowed Usage |
| --- | --- | --- | --- |
| A | Orders API | `orders.read` | Orders API only, per subject policy |
| B | Pricing API | `prices.read` | Pricing API only, per policy |
| C | Orders API | `orders.cancel` | Cancel only orders belonging to the subject's permissions |
| D | Billing API | `payments.refund` | Billing API only, per refund workflow |

Two APIs can define the exact same scope name with different meanings. Combining the **right audience** with the **right scope** prevents tokens from being used against the wrong resource.

## 6. Do Not Confuse Token Type With Privilege Level

| Component | Purpose | Least Privilege Rule |
| --- | --- | --- |
| **Access token** | Client presents to resource server to request access | Constrain audience, scope, subject, lifetime, and context |
| **Refresh token** | Client presents to AS to obtain new access tokens | Constrain client, session/granted rights, protect storage, rotation/revocation |
| **ID token (OIDC)** | Convey identity authentication result to OIDC client | Do not use as an access token to call APIs |
| **Session cookie** | Bind browser to application/IdP session | Constrain cookie scope, lifetime, backend session privileges |

**JWT or opaque is a format/representation, not a privilege level.** A JWT can contain excessive scopes; an opaque token can equally be overprivileged even though its contents are unreadable to clients. Standard signed JWTs (JWS) protect integrity and signing origin, **they do not encrypt** the payload. Opaque access tokens are usually verified by APIs via token introspection or a trusted state store.

OIDC ID tokens usually have `aud` set to the **OIDC client**, not the resource server. APIs must not accept ID tokens as bearer access tokens merely because the signature is valid. To prevent confusion among JWT types, verify issuer, audience, purpose/token profile, and required attributes (e.g., `typ` when applicable).

## 7. Issuing Minimal Scopes in OAuth 2.0

### 7.1. User-Facing Applications: Authorization Code + PKCE

Public web/mobile clients commonly use the Authorization Code Flow with PKCE. The user authenticates at the AS; the client only requests scopes needed for the feature currently being performed. Example authorization request (line breaks added for readability; real implementations must URL-encode properly):

```http
GET /authorize?response_type=code&client_id=orders-mobile
    &redirect_uri=https%3A%2F%2Fapp.example.com%2Foauth%2Fcallback
    &scope=openid%20orders.read
    &resource=https%3A%2F%2Fapi.example.com%2Forders
    &state=unpredictable-state
    &code_challenge=derived-challenge
    &code_challenge_method=S256 HTTP/1.1
Host: auth.example.com
```

This is a pedagogical example and omits full client/redirect registration checks and error handling. `openid` requests the OIDC layer; `orders.read` is a business scope. When order creation is needed, the client can request `orders.create` as permitted by policy. **Requesting additional scopes does not grant permission by itself:** the AS must verify policy/consent, and the API still enforces object policy.

**Incremental authorization** means requesting expanded permissions only when the corresponding feature is actually needed, if supported by the AS and app UX. An app that only views orders initially need not request `orders.refund` upfront. Also avoid repetitive consent prompts that annoy users without commensurate security benefit.

### 7.2. Service-to-Service: Client Credentials

Workloads without an interactive user can use `grant_type=client_credentials`. The AS authenticates the service via mTLS, private-key JWT, workload identity, or policy-protected secrets.

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=prices.read&resource=https%3A%2F%2Fapi.example.com%2Fpricing
```

The example intentionally omits client credentials: **sending only `grant_type` and `scope` is not enough to obtain a token**. If `inventory-service` only reads prices, the AS should issue `prices.read` for the Pricing API. Do not use a single `super-service-account` capable of calling all services for all workloads; never store credentials in repos, images, CI logs, or public configs.

With Client Credentials, services typically request a fresh access token instead of using refresh tokens. When caching tokens, partition by **audience, scope, client identity**, and expiration—never reuse an API A token for API B.

### 7.3. The AS Must Constrain Privileges Instead of Trusting Client Requests

Conceptual model example:

```text
requested_scopes = {"orders.read", "orders.refund"}
client_allowed_scopes = {"orders.read"}
subject_allowed_scopes = {"orders.read", "orders.create"}
resource_allowed_scopes = {"orders.read", "orders.create"}

issued_scopes = requested_scopes
                INTERSECT client_allowed_scopes
                INTERSECT subject_allowed_scopes
                INTERSECT resource_allowed_scopes
# Result: {"orders.read"}
```

This is an explanatory model, **not a mandatory OAuth algorithm**. Real AS implementations also check grant type, tenant, consent, organizational policies, assurance levels, and other conditions; some systems reject the entire request rather than downscoping. Clients must inspect the **actually granted scopes**, never assuming every requested scope was approved.

## 8. Downscoping Across Multiple Service Calls

Backends frequently face scenarios where a user calls **Orders API (A)**, and then A must call **Billing API (B)**. The user's token has `aud=A`. A must not forward the raw token to B simply because both APIs sit on the same internal network; B must verify audience.

```mermaid
sequenceDiagram
    participant U as User client
    participant A as Orders API
    participant AS as Authorization server
    participant B as Billing API
    U->>A: Token aud=Orders, scope=orders.read
    A->>A: Check incoming permissions
    A->>AS: Token exchange/delegation per policy
    AS->>AS: Verify source token, client A, target B, permissions
    AS-->>A: New token aud=Billing, scope=billing.summary.read
    A->>B: Call using new token intended for Billing API
    B->>B: Verify aud, scope, subject, tenant
    B-->>A: Permitted data
    A-->>U: Result
```

OAuth 2.0 Token Exchange (RFC 8693) describes how to request a new token based on an input token/credential if supported by the AS. Policy must constrain the output token's audience, actions, and privileges while recording the identity of the acting service. **Token exchange does not automatically guarantee downscoping**; permission issuance and actor/delegation binding depend on AS configuration.

In some cases, A only needs its **service identity** via Client Credentials rather than acting on behalf of a user, such as syncing a price catalog. But if B needs to identify which user created an order or enforce permissions on personal data, a pure service token may lack sufficient context. Design explicit on-behalf-of/delegation flows that establish user, actor, tenant, and perform final checks at B.

### Avoiding Confused Deputy

A **confused deputy** occurs when a highly privileged service is tricked into acting on behalf of a less-privileged client/user. For instance, an API receives `GET /export?tenant=other-company` and uses an all-powerful service token to export data from any tenant. Even if the downstream token holds technical permissions, the service must still check whether **the requester is authorized for that object and purpose**.

Internal networks or service meshes do not eliminate authorization requirements. mTLS authenticates workloads and encrypts transport, yet APIs still need to decide which service may invoke which operations and process which data.

## 9. Resource Server Enforcing Least Privilege

### 9.1. Verify the Token Before Interpreting Claims

For a JWT access token:

1. Accept the token only from an allowed protocol source, usually the `Authorization: Bearer ...` header over HTTPS; do not pass tokens in query strings.
2. Verify the signature using preconfigured trusted issuer keys; manage JWKS and key rotation, allowlist algorithms, and never trust `alg=none` or a key URL specified by the token itself.
3. Validate `iss`, `aud`, `exp`, `nbf`, profile/token type; check `iat` per policy, allowing only a small explicit clock skew.
4. Read scopes/permissions per the issuer's contract; do not assume `scope`, `scp`, and `roles` share identical semantics.
5. Check principal, tenant, and **per-object policy**, including business state and current entitlement changes.
6. If the token uses DPoP or mTLS, verify the proof or key/certificate binding against the exact request/token.

For opaque access tokens, the API uses **trusted** introspection/state stores, checking `active`, audience, scope, validity period, and data permissions. Caching can extend the time before revocations take effect.

### 9.2. Pseudocode: Reading an Order Without Crossing Tenants

```text
token = readBearerToken(request.headers.Authorization)
claims = verifyOAuthAccessToken(
    token,
    trustedIssuer="https://auth.example.com",
    expectedAudience="https://api.example.com/orders",
    allowedAlgorithms=["RS256"]
)
if claims INVALID:
    return 401 Unauthorized

if "orders.read" not in parseScopes(claims.scope):
    return 403 Forbidden

actor = resolveTrustedActor(claims)
order = loadOrderById(request.path.orderId)
if order NOT_FOUND:
    return 404 Not Found

if !policy.canReadOrder(
    actor=actor,
    order=order,
    membership=loadCurrentMembership(actor),
    state=order.status
):
    return 403 Forbidden   # or 404 to hide existence

return 200 OK with onlyAllowedFields(order, actor)
```

This is **pseudocode**, not production implementation code. Use vetted token verification libraries and policy engines or authorization mechanisms rather than writing cryptographic algorithms yourself.

`401 Unauthorized` typically denotes missing or invalid authentication credentials; `403 Forbidden` is used when authenticated but lacking permission. With OAuth bearer tokens, the API may send `WWW-Authenticate: Bearer error="insufficient_scope"` per protocol. When needing to avoid disclosing object existence, `404` may be returned per policy.

### 9.3. Field-Level Authorization

An endpoint may return both public and sensitive data. For example, `GET /customers/42` includes display name, purchase history, and national ID numbers. APIs should use a **response DTO/filter** containing only permitted fields, avoiding serializing entire entities and hoping the frontend hides sensitive fields.

Similarly, `customers.update` must not let clients modify `role=admin`, `creditLimit`, or `tenantId`. Allowlist updatable fields and protect administrative operations with dedicated permissions/approvals. This also mitigates **mass assignment** risks.

## 10. Least Privilege in Web, Mobile, and S2S

| Architecture | Credential | Ways to Reduce Privileges and Risk |
| --- | --- | --- |
| **Web with BFF** | Browser holds session cookie; backend holds OAuth tokens | BFF requests function-matched scopes/audience, protects session, prevents CSRF/XSS |
| **SPA calling API directly** | Public client receives access token | Code + PKCE, minimal scopes, short-lived tokens, XSS prevention; never use ID token for APIs |
| **Mobile** | Public client receives tokens via sign-in flow | PKCE, protected redirects, Keychain/Keystore for long-lived credentials, no embedded shared secrets |
| **Backend/S2S** | Workload authenticated by AS and issued access token | Separate service identities, Client Credentials, workload identity, task-scoped rights, protect secrets/cache |
| **Service calling on behalf of user** | Token exchange/delegation or other trusted mechanism | Check incoming user permissions, downscope downstream, preserve actor and tenant context |

With a **BFF**, the browser usually holds a `Secure`, `HttpOnly`, `SameSite` session cookie while the backend retains OAuth tokens. Yet if the backend holds an all-powerful token used for every request, risk remains high. `HttpOnly` prevents JavaScript from reading cookies directly, but does not stop malicious scripts from sending requests within the session; XSS/CSRF protections and logic controls remain necessary.

With an **SPA**, `localStorage`/`sessionStorage` can be read by malicious JavaScript if XSS occurs. Keeping access tokens in memory reduces persistence, though it does not eliminate XSS exposure. PKCE protects the authorization code, **it does not fully protect issued access tokens**.

With **mobile**, Keychain/Keystore protects long-lived credentials at rest, yet a compromised device can still abuse active sessions. Least privilege limits the blast radius, while rotation and revocation constrain the attack window.

With **S2S**, never treat a `client_credentials` token as proof of a signed-in user. `sub` may denote the client/service depending on profile. If an operation originates from a user, the service must establish clear authorization context before executing.

## 11. TTL, Refresh Tokens, and Reducing Privileges Over Time

Least privilege also covers **permitted duration**:

- **Access tokens** have lifetimes commensurate with risk; high-privilege or easily exposed bearer tokens typically need short lifetimes and revocation controls.
- **Refresh tokens** are bounded by the granted client, session, privileges, and duration; a client must never be able to escalate into admin rights simply because it still holds a refresh token.
- **Refresh token rotation/reuse detection** helps detect copied refresh tokens; upon reuse, the AS can revoke the token family/session per policy.
- **Role/tenant membership changes** can render claims in issued JWTs stale; sensitive APIs need current policy checks or sufficiently short TTLs.
- **Logout/account lockout** requires plans to terminate sessions, revoke refresh tokens, and handle still-unexpired access tokens.

There is no single TTL for every system. A 5–15 minute window is merely an **example**, which must be chosen based on risk, UX, performance, and revocation capabilities. For self-contained JWTs verified offline by APIs, AS-side logout or revocation **does not automatically** invalidate old tokens before `exp`. If rapid blocking is needed, design denylists, session/policy state checks, short TTLs, or another central mechanism. For opaque tokens, introspection can reflect changes immediately at the AS, though API-side caching introduces latency.

### Can Scopes Be Downscoped on Renewal?

Some authorization servers allow clients to request fewer scopes when using a refresh token. However, **never assume every provider supports this with identical semantics**. Clients must check the actually granted scopes. Renewal flows must not expand privileges beyond the existing grant/policy; genuine privilege elevation may require consent, approval, re-authentication, or a new authorization flow.

## 12. Token Theft, Replay, and Consequences of Overly Broad Permissions

| Risk | How Overbroad Privileges Worsen Impact | Mitigation |
| --- | --- | --- |
| **XSS steals SPA access token** | Read/write across multiple APIs | Minimal scopes/audience, short-lived tokens, BFF when suitable, XSS prevention |
| **S2S credential leak** | Mint tokens for many services | Workload identity, separate credentials, scope/resource policy, secret rotation |
| **Bearer token replay** | Reuse copies while token remains valid | TLS, short TTL, DPoP/mTLS when appropriate, detection/revocation |
| **Token substitution** | Token issued for API A accepted at API B | Validate `iss`, `aud`, and token type |
| **ID tampering to view other data** | Read other users'/tenants' data despite read scope | Object-level authorization and tenant isolation |
| **Role removed** | Old token still carries outdated permissions | TTL, policy/state checks, revocation |
| **Refresh token leak** | Maintain long-term access | Rotation, reuse detection, session limits, revocation |

**Sender-constrained tokens** use DPoP or mTLS to bind tokens to a key/certificate, making copied tokens hard to use without the matching key. Proof/handshake verification and replay protection must follow the profile accurately. These mechanisms **do not replace** scope, audience, or resource permission checks.

Never write bearer tokens, refresh tokens, OTPs, or credentials into logs, traces, crash reports, analytics, or URLs/query strings. When monitoring is needed, log minimal event/identifier data and protect audit data appropriately.

## 13. Case Study: Three Clients Touching Orders

An e-commerce platform has `seller-web`, `delivery-mobile`, and `reporting-service`. All three touch order data but have distinct tasks:

| Client | Task | Audience | Appropriate Scopes | Additional API Policy Required |
| --- | --- | --- | --- | --- |
| `seller-web` | View/edit store orders | Orders API | `orders.read`, `orders.update` as needed | Only orders of authorized tenant/store, cannot modify admin fields |
| `delivery-mobile` | View/update delivery trips | Delivery API | `deliveries.read-assigned`, `deliveries.update-status` | Only assigned trips, only necessary fields |
| `reporting-service` | Read aggregated data | Reporting API | `reports.read` | Only permitted datasets, tenants, and reporting periods |

**Flawed design:** all three clients receive long-lived tokens with `aud=*`, `scope=orders.admin reports.admin deliveries.admin`. If a token on a driver's phone is compromised, the attacker can abuse unrelated rights to access financial reports or delete orders.

**Sounder design:** separate client/service identities and audiences, issue only task-required scopes; APIs verify tenant, assignment, state, and data fields; refunds require separate permissions/approvals. When a service calls another API, obtain a target-specific token instead of forwarding an all-powerful token.

### A Small Test Table for Orders API

User `user-7` belongs to `store-A`; access token has `aud=orders-api` and `scope=orders.read`:

| Request | Valid Token? | Expected Result |
| --- | --- | --- |
| `GET /orders/101`, order belongs to `store-A` | Yes | 200 if policy allows |
| `GET /orders/202`, order belongs to `store-B` | Yes | 403 or 404, not relying solely on scope |
| `DELETE /orders/101` | Yes | 403 due to missing delete permission |
| `GET /finance` on Reporting API using Orders API token | Wrong audience | Reject |
| `PATCH /orders/101` with `tenantId=store-B` | Yes | Disallow changing tenant via client-asserted data |

These cases separate three questions: **is the token valid? is the operation granted in the token? does the subject have permission on the object?**

## 14. Testing and Auditing Least-Privilege Policies

Maintain a test matrix for each endpoint and client type:

1. **Missing token, invalid signature, expired:** no access permitted.
2. **Wrong issuer, audience, or token type:** tokens from other APIs/systems are rejected.
3. **Missing scope or reduced scope:** high-privilege endpoints are denied, even if the user holds a senior role.
4. **Right scope but wrong owner/tenant:** never return cross-tenant data, including list, bulk, search, and export APIs.
5. **Changed permissions or revoked credentials:** behavior conforms to TTL policy and revocation targets.
6. **Forwarding A to B:** reject wrong-audience tokens; check actor and delegation context.
7. **Mass assignment:** sensitive fields cannot be modified via JSON/GraphQL mutations.
8. **Token theft/replay:** detection, sender binding, blocking, and incident response function as designed.

Audit necessary fields such as **client/service, principal, audience, requested/granted scopes, action, permitted-level object reference, allow/deny outcome, policy reason, and correlation ID**. Do not log raw tokens or excessive personal data. Audits help spot rarely used scopes, clients persistently requesting excessive rights, and spikes in `403`s after policy changes.

Periodically review scopes, granted client permissions, obsolete entitlements, and APIs missing object/tenant checks. Least privilege is an ongoing process because application needs and user roles evolve over time.

## 15. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Validly signed JWT means any API can accept it." | APIs must verify issuer, audience, token type, lifetime, scopes, and policies. |
| "The user is admin so the token needs no scope." | Token privileges and subject privileges are two distinct bounds to verify. |
| "Having `orders.read` means viewing every order." | Scope does not replace owner, tenant, and business relationship checks. |
| "ID tokens and access tokens are interchangeable." | ID tokens are for OIDC clients; APIs require audience-matched access tokens. |
| "Opaque tokens are always safer than JWTs." | Both can be overprivileged; policy design, verification, and lifecycle determine safety. |
| "Internal APIs need no authorization." | Internal networks/mTLS do not inherently guarantee action- and data-level rights. |
| "Logout immediately invalidates all old JWTs." | Offline JWTs can remain valid until `exp` without additional revocation checks. |
| "PKCE prevents token theft after sign-in." | PKCE protects the authorization code; issued tokens still need protection and privilege limits. |

## 16. Token Design Checklist for Least Privilege

Before deploying or reviewing:

1. **Who uses the token?** Which client and principal receive it? User or workload?
2. **Where is it used?** Does the token have an explicit audience/resource, and does every API validate it?
3. **What is it used for?** Are scopes restricted to business needs?
4. **Which data?** Does the API check each object, tenant, field, state, and action?
5. **Who can grant it?** Does the AS block scopes exceeding policy, grant, and subject permissions?
6. **How is it forwarded?** Do downstream tokens have the right audience, right task scope, and no escalation beyond caller rights?
7. **How long is it valid?** Are TTL, refresh rotation, role changes, account lockouts, and revocation handled?
8. **What if exposed?** How is blast radius bounded; are replay protection and monitoring in place?
9. **Testing?** Are there negative tests for wrong audience, missing scope, cross-tenant access, mass assignment, and revoked tokens?

A "least-privilege" token is not merely a token with fewer scopes. It is a credential issued **to the right client/subject, for the right API, with the right capabilities, for the right lifetime, and in the right context**, and accepted by the resource server only after checking permissions on the **specific resource**. This design limits the impact of stolen, misused, or misissued tokens.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth scopes, grants, and roles.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer token usage and `insufficient_scope` error.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): specifying target resources.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): token exchange/delegation.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access tokens.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): querying token state.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): binding tokens to keys.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth security practices.
- [OWASP API Security Top 10](https://owasp.org/API-Security/): object/function-level authorization risks.
