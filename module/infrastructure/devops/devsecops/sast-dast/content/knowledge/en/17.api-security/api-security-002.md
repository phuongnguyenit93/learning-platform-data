# Testing API Token Validation, Expiration, and Permission Scope

## 1. Why Can a Token-Protected API Still Be Insecure?

Many modern APIs use **access tokens** instead of sending passwords on every request. A token may be a **self-contained JWT** with claims, an **opaque** string checked via an authorization server, or a credential bound to a specific transport mechanism. Tokens help the API recognize granted access, but **the mere presence of a token-like string in a request does not guarantee the request is valid or authorized**.

Three separate questions must be tested individually:

1. **Token validation:** Does the token have a valid format, trusted issuer, valid signature/trust source, and intended recipient?
2. **Time and lifecycle validity:** Has the token reached its active window, expired, been revoked, or been rotated per policy?
3. **Permission scope (authorization):** Is the identity/client represented by the token permitted to perform **this specific action** on **this specific object and tenant**?

This lesson is part of the **API Security** chapter of the **DEVSECOPS_SAST_DAST** module. We combine **DAST** tools such as **OWASP ZAP** and test clients to observe runtime behavior with **SAST** tools such as **Semgrep/CodeQL** to inspect token verification code, permission mapping, and service/repository guards. The goal is to read alerts accurately, verify with controls, avoid false positives, and integrate these checks into CI/CD.

### Learning Outcomes

After this lesson, the reader can:

- Distinguish **access tokens**, **ID tokens**, **refresh tokens**, **session cookies**, JWTs, and opaque tokens.
- Explain verification steps for **signature/issuer/audience/algorithm**, **exp/nbf**, token state, and the difference between **401** and **403** per the API contract.
- Build a **token × API operation × role/scope × object ownership × tenant** matrix to detect missing authorization.
- Write positive/negative tests using **synthetic tokens and data issued by a lab IdP**.
- Test OAuth/OIDC, JWT/JWKS, introspection, key rotation, token refresh, and revocation against actual policies.
- Configure authenticated DAST, interpret ZAP alert levels, correlate with SAST, and integrate tests and coverage gates into CI/CD.
- Produce reports containing **observations, evidence, limitations, verification status, cleanup, and owners**.

**Safety:** All examples must be practiced only in an **isolated, authorized lab/staging environment** using **test identities, test issuers, test signing keys, and synthetic API data**. Never capture or tamper with real user tokens; never attempt identity spoofing, session hijacking, credential guessing, or accessing production data.

## 2. Processing Pipeline of a Tokenized API Request

~~~mermaid
flowchart TD
    A["Client sends request and access token"] --> B["Gateway / resource server"]
    B --> C{"Token present and sent properly?"}
    C -->|No| X["401 / authentication required"]
    C -->|Yes| D{"Verify source and signature / introspection?"}
    D -->|No| X
    D -->|Yes| E{"Issuer, audience, type, time, status?"}
    E -->|No| X
    E -->|Yes| F["Create security principal / client identity"]
    F --> G{"Scope / role for operation?"}
    G -->|No| Y["403 / permission denied per contract"]
    G -->|Yes| H{"Owner, tenant, object policy?"}
    H -->|No| Z["403/404 or appropriate authz error"]
    H -->|Yes| I["Execute business logic"]
~~~

This is a conceptual validation model; not every framework executes the exact same order or returns the exact same statuses. **Token validation** normally occurs before authorization; however, an API may hide resources with **404** or return application-level errors in **GraphQL/gRPC** rather than plain HTTP status codes.

### 2.1. Distinguishing Components

| Component | Responsibility | Common mistake |
| --- | --- | --- |
| **Authorization server / IdP** | Authenticates clients/users and issues tokens per policy | Issuing tokens with wrong audience or overly broad permissions |
| **API gateway** | Routing, partial token checks, rate limiting | Gateway validates, while backend still allows direct access |
| **Resource server (API)** | Verifies the token is meant for **this specific API** and enforces permissions | Only decoding JWT without verifying signature/audience |
| **Business service/repository** | Enforces object, tenant, and workflow state permissions | Treating a read scope as permission to view every object |
| **Test client/ZAP** | Sends requests using test identities, collects evidence | Sending expired tokens, wrong roles, or leaking tokens in logs |

An architecture may place validation at the gateway, service, sidecar, or a combination. What must be proven is that **every entry path to the resource enforces policy**, including internal routes or connections bypassing the gateway if reachable within the threat model.

## 3. Which Token Is Being Tested?

### 3.1. Distinct Credential Roles

| Type | Typical purpose | Notes |
| --- | --- | --- |
| **Access token** | Access resources/APIs per granted permissions | API must verify the token was issued for the matching audience/resource |
| **ID token** | Provides authentication session info to the OIDC client | **Do not by default** accept as an access token for calling APIs |
| **Refresh token** | Client requests a new access token per policy | Do not send to resource APIs as a bearer access token |
| **Session cookie** | Maintains web application sessions | May be an independent credential or represent a server-side session |
| **API key** | Identifies/authorizes clients per architecture | Does not inherently carry OAuth scope/JWT semantics |
| **Sender-constrained token** | Access token bound to the sender's key/certificate | Requires additional proof via mTLS/DPoP or the actual mechanism |

**Bearer token** means the holder can use it while valid and permitted by policy; therefore **confidentiality, TLS, lifetime, and permission scope** all matter. For sender-constrained tokens, possessing the token string alone may **not be enough** for a valid request.

### 3.2. JWT and Opaque Tokens Are Two Representations

A **JWT (JSON Web Token)** typically consists of a header, payload/claims, and signature when formatted as **JWS**. A JWT is not necessarily an access token: it can also be an ID token or serve other purposes. **JWE** is an encrypted token representation; never assume every JWT payload is readable by the client.

Example **decoded, completely synthetic payload** of a test access token:

~~~json
{
  "iss": "https://idp.lab.example.test/realm/api-lab",
  "sub": "user-a-lab",
  "aud": "orders-api-lab",
  "client_id": "training-client",
  "scope": "orders:read profile:read",
  "tenant_id": "tenant-a-lab",
  "iat": 1893452400,
  "nbf": 1893452400,
  "exp": 1893456000,
  "jti": "lab-token-unique-id"
}
~~~

The example timestamps represent a **hypothetical timeframe in 2030** so they are not confused with active tokens; the JSON above **is not a signed token and cannot access any API**. Exact claims vary by IdP, API, and token profile.

| Claim | Common purpose | Testing notes |
| --- | --- | --- |
| **iss** | Issuing authority | Compare against **configured trusted issuers**; do not let the token dictate where to trust |
| **sub** | Subject or token-associated identity | Subject semantics may differ between user tokens and client credentials |
| **aud** | Intended recipient of the token | A token for API A is not automatically valid at API B |
| **exp** | Expiration time | Checked against server time and clock-skew policy |
| **nbf** | Earliest time the token is valid | Future tokens must be rejected before their active window |
| **iat** | Issued-at time | Does not replace `exp`; max-age enforcement depends on policy |
| **jti** | Token identifier (if present) | Useful for audit/revocation if designed into the system |
| **scope / scp** | Granted permission scopes | String/list format and claim name vary by IdP; parse per contract |
| **client_id / azp** | Application/client info per profile | Do not assume identical semantics across all token types |
| **tenant_id / roles** | Implementation-specific claims | Do not trust a single claim alone as sufficient proof of object permissions |

**Decoding a JWT payload is not verifying it.** The payload is merely readable data; the resource server must check **token authenticity and applicable policies** before relying on claims for authorization decisions.

### 3.3. Opaque Tokens and Introspection

An **opaque token** may look like a random string; the resource server cannot infer permissions from its content. A common pattern is calling the authorization server's **introspection endpoint** over an authenticated connection to ask whether the token is still **active** and retrieve relevant metadata.

Illustrative response:

~~~json
{
  "active": true,
  "sub": "user-a-lab",
  "client_id": "training-client",
  "scope": "orders:read",
  "exp": 1893456000,
  "aud": "orders-api-lab"
}
~~~

Fields vary by configuration/profile; **`active=true` does not replace audience, scope, or object authorization checks**. If introspection fails over the network or returns an indeterminate result, the resource server must **fail closed** per security policy rather than silently treating the token as valid. Introspection caching, if used, must respect TTL/revocation per the contract.

## 4. Token Verification Sequence at the Resource Server

### 4.1. Do Not Trust Claims Before Verifying the Source

For accepted JWTs, testers must verify whether the API:

1. **Accepts only the defined token mechanism:** transport location (Authorization header/cookie), scheme, and token type.
2. **Parses safely**, enforcing size limits, allowed algorithms, and expected token representation.
3. **Verifies the cryptographic signature**, using trusted keys matching the issuer/tenant.
4. **Enforces an algorithm allowlist**, never choosing algorithms solely from self-declared token headers and never accepting unsigned tokens when signatures are required.
5. **Verifies issuer (`iss`)** strictly against configuration, and **audience (`aud`)** matching the resource.
6. **Checks timestamps** (`exp`, `nbf`) and extra constraints if required by policy.
7. **Checks token type/profile** (e.g., access token vs. ID token) and client/sender constraints where applicable.
8. **Checks revocation/session state** per the real architecture, rather than assuming self-contained JWTs revoke instantaneously.
9. **Builds the principal and maps authorities** per contract, without reading roles directly from client-supplied headers.
10. **Enforces permissions per endpoint, action, object, and tenant** after validation.

If a step cannot be verified because the test client only sees responses, clearly note **requires source/config review or integration testing**. An HTTP 401 does not prove every validation layer is sound: the token might be rejected for another reason, such as missing scope or missing fixture.

### 4.2. Do Not Let JWT Headers Select Arbitrary Key Sources

A JWT header can include fields like **`alg`, `kid`** and, in some systems, key/certificate references. **`kid` is solely an identifier to pick a key from a trusted key set**; it must never implicitly authorize a token to specify arbitrary file paths, URLs, or new key sources. References such as **`jku`/`x5u`**, if supported, must be strictly constrained by **configuration and trust policy**, preventing token senders from controlling arbitrary key loading.

During review, ask:

- Which issuer supplies the **key set/JWKS**, and which URIs are **preconfigured**?
- When **`kid` is not found**, does the API reject or fall back to untrusted keys?
- Are **unapproved algorithms** accepted, or can key/algorithm types be mixed?
- Are network egress/redirects restricted when fetching JWKS?
- In multi-tenant issuers, how are keys and audience/tenant policies isolated?
- During JWKS key rotation, how does the service handle caching and rollback?

You do not need to forge tokens on real systems to evaluate these risks. Use **test issuers/test keys** and authorized negative cases, or inspect corresponding code/configs with SAST/review.

### 4.3. What Is the Source of Truth?

| Data | Trusted source by design | Should not trust directly |
| --- | --- | --- |
| Issuer and JWKS endpoint | Resource server configuration / trust registry | URLs embedded inside an unverified token |
| Audience/API identifier | API config/registration | Self-declared `aud` string without verification |
| User/client principal | Verified token / authenticated introspection | `X-User-Id` from caller or decoded-only payload |
| Roles/scopes | Verified claims and policy mapping | Caller-supplied query/body/header roles |
| Object ownership | Database/service authorization and tenant context | ID guessed from URL or client-sent `ownerId` field |
| Expiry/revocation | Server time, issuer/policy, token store if used | Client clock or self-reported “active” values |

## 5. Lifetimes: `exp`, `nbf`, `iat`, and Clock Skew

### 5.1. Basic Semantics

- **`exp` (expiration time):** after this point the token must not be accepted per policy; JWT uses **NumericDate**, typically seconds since the Unix epoch, not milliseconds.
- **`nbf` (not before):** before this point the token is not yet valid for use.
- **`iat` (issued at):** indicates when the token was issued, **not a substitute for expiration**; requiring tokens to be “not too old” can be an additional policy.
- **Clock skew/leeway:** a small configured tolerance to avoid false rejections from clock drift; should not be arbitrarily extended or used to accept long-expired tokens.

At time **t**, ignoring leeway:

~~~text
Token is valid in time when:
  t < exp          (if token has exp per profile/policy)
  t >= nbf         (if token has nbf)
  and any specific iat/max-age constraints (if present) are met

Full validity still requires signature, iss, aud, state, and permissions.
~~~

**Do not evaluate `exp`/`nbf` using the browser clock as the source of truth.** The API must evaluate against trusted server time. If a test environment has clock drift, a `401` result can be a **test setup issue**, which must be distinguished from a security defect.

### 5.2. Timestamp Test Matrix

| Case | Lab token | Observation | Conclusion if met |
| --- | --- | --- | --- |
| T1 | Issued and currently valid | API accepts when authorized | Positive baseline |
| T2 | **Expired** per server clock | API denies access | Expiration enforcement |
| T3 | **Before `nbf`** | API denies access | Not-before enforcement |
| T4 | At `exp` boundary within controlled leeway | Behavior matches approved leeway | Do not assume all systems share the same leeway |
| T5 | Unusual `iat` per max-token-age policy | Handled per policy | Test only when API enforces an `iat` policy |
| T6 | Access token rotated/replaced per design | Old token is/is not valid as specified | Do not assume refresh automatically means instant revocation |

**Do not assume every refresh immediately invalidates the old access token.** With self-contained JWTs, old tokens can remain valid until `exp` unless a denylist/revocation or session binding exists. Correctness depends on the system's published policy.

### 5.3. Testing Time Without Waiting in Real Time

An integration test can use a **test issuer with APIs issuing tokens having configured `exp`/`nbf`** and **mock clocks in unit/component tests**. Do not change production server clocks or sleep for many minutes in CI waiting for tokens to expire. For staging DAST, use **expired test tokens provided by the test IdP** and inspect responses.

If adjusting time in a lab component, control side effects on TLS, cookies, caches, sessions, MFA/TOTP, and background jobs. Never skew time on shared systems.

## 6. Access Lifetime Differs from Session and Refresh Token Lifecycles

~~~mermaid
sequenceDiagram
    actor U as Lab user / client
    participant AS as Test authorization server
    participant API as Lab resource API
    U->>AS: Valid login or client authentication
    AS-->>U: Access token (short TTL), optionally refresh token
    U->>API: Request with valid access token
    API-->>U: Response per scope/ownership
    U->>API: Request with expired access token
    API-->>U: Authentication rejected
    U->>AS: Refresh token per policy
    AS-->>U: New access token; may rotate refresh token
    U->>API: Request with new access token
    API-->>U: Response per current/new permissions
~~~

| Mechanism | Risk | What to test |
| --- | --- | --- |
| Access token TTL | Long-lived tokens, API skips `exp` check | Expired test token is rejected |
| Refresh token reuse/rotation | Old token reused against policy | Test via test AS scenarios, never real tokens |
| Logout / session revoke | Closed session still gets tokens | Check both IdP session and API per architecture |
| Access token revocation | API keeps accepting revoked tokens | Flag as bug only if contract requires pre-`exp` revocation |
| Introspection cache | Stale `active` result still accepted | Check cache TTL and agreed convergence window |
| Step-up MFA | Sensitive actions need stronger auth | Does an older token/session satisfy policy? |

**Refresh tokens belong to the client ↔ authorization server flow**, not as a variant of access tokens for calling resource APIs. Do not attempt refresh outside the test IdP scope; if an API implements custom mechanisms, document its exact contract.

## 7. Issuer, Audience, and Token Type Confusion

### 7.1. Issuer: Does the Token Come from a Trusted Source?

**`iss`** binds a token to the issuing authorization server/realm/tenant. A multi-tenant API may accept multiple **configured** issuers, but should never trust any syntactically valid URL. Verify:

- Tokens from the **correct test issuer** are accepted when other checks pass.
- Tokens from **another test issuer outside the trust registry** are rejected.
- Self-declared **`kid`/`jku`** values cannot automatically register new trusted key sources.
- If the gateway verifies issuer A while service B does not verify, every entry path must be evaluated.

### 7.2. Audience: Is the Token Intended for This API?

An access token meant for **`orders-api-lab`** is not automatically valid at **`billing-api-lab`**. This prevents **token confusion / cross-service token reuse**.

Example:

~~~text
Access token A:
  iss = https://idp.lab.example.test/realm/api-lab
  aud = orders-api-lab
  scope = orders:read

Orders resource API:
  configured acceptable audience = orders-api-lab

Billing resource API:
  configured acceptable audience = billing-api-lab

Expected: token A cannot be used on the billing API merely due to sharing the same issuer.
~~~

A token may carry **multiple audiences** when allowed by profile; tests must verify field type and the meaning of each audience. Do not accept “as long as an `aud` string exists”.

### 7.3. ID Tokens, Access Tokens, and Token Type Confusion

When an OIDC client receives an **ID token**, its audience is typically the **client** receiving identity assertions, distinct from a resource API's audience. An API must not accept an ID token as an access token **merely because it carries a valid signature from the same IdP**. Conversely, an access token for API calls does not replace client ID-token verification steps.

Testing should include **tokens of other types** issued by the lab issuer and verify the API enforces the contract. Never use a real user's ID token for testing.

## 8. Scope, Role, and Authorization: Layers That Must Not Be Equated

### 8.1. Scope Does Not Automatically Equal Data Ownership

**Scope** typically describes categories of actions/resources permitted to a client, such as **`orders:read`** or **`orders:write`**. Within each API, the exact meaning of a scope must be **explicitly defined**. Some systems also use **roles, permissions, groups, entitlements, or a policy engine**.

Example:

~~~text
User A token:
  scope = orders:read
  tenant = tenant-a-lab
  sub = user-a-lab

Request 1: GET /api/orders/order-of-a
  -> May be allowed if owner/tenant matches.

Request 2: GET /api/orders/order-of-b
  -> Must deny if B is owner and no sharing permission exists.

Request 3: POST /api/orders
  -> Must deny if orders:write is required.
~~~

All three requests may carry **the exact same valid access token**. **Authentication does not determine all authorization**: scope is just one layer; permissions across **objects, actions, tenants, and business states** must be tested independently.

### 8.2. Authorization Check Axes

| Axis | Question | Example |
| --- | --- | --- |
| **Operation/function** | Which function may the client call? | GET read order, POST create order, DELETE delete order |
| **Scope** | What kind of permissions were granted to the token? | `orders:read`, `orders:write` |
| **Role** | Which privilege group does the principal belong to? | USER, SUPPORT, ADMIN |
| **Object ownership** | Who owns the object, or is sharing permitted? | A's order is not exposed to B by default |
| **Tenant** | Which tenant does the resource belong to? | Tenant A cannot read Tenant B data |
| **Field/property** | Which fields can be read/modified? | User cannot change `ownerId`, `isAdmin` |
| **Workflow state** | In which states is the operation valid? | Cannot approve an already canceled order |
| **Context/step-up** | Is a higher assurance level or condition needed? | Require MFA when changing admin privileges |

### 8.3. Distinguishing BOLA, BFLA, and Field-Level Authorization

| Defect class | Symptom | What must be proven |
| --- | --- | --- |
| **BOLA/IDOR (object-level)** | Token B reads/modifies A's resource | Unauthorized resource was actually accessed |
| **BFLA (function-level)** | Regular user invokes admin-only operation | Operation succeeded in violation of policy |
| **Broken object property-level authorization** | User modifies privileged/profile fields outside policy | Server accepts unpermitted fields/properties |
| **Broken scope enforcement** | Read-only token executes write operation | Action completes contrary to required scope |
| **Broken tenant isolation** | Same role but Tenant B token accesses Tenant A data | Missing tenant checks on the data-access path |

**An HTTP 200 alone is insufficient to confirm a violation.** The body might be a business error, login page, GraphQL errors, or public data. Use **synthetic accounts and data** to prove the security property was broken.

## 9. Test Matrix: Token × Operation × Permission × Object

Assume isolated staging has a synthetic orders API with **user A**, **user B**, **lab admin**, and **service client**:

| Case | Token | Endpoint/operation | Scope/role | Data | Expected |
| --- | --- | --- | --- | --- | --- |
| P1 | Valid User A | GET /api/orders/a-1 | `orders:read` | Order A | Allow, accurate content |
| N1 | No token | GET /api/orders/a-1 | — | Order A | Reject authentication |
| N2 | Fixture-invalid signature token | GET /api/orders/a-1 | self-claimed `orders:read` | Order A | Reject authentication |
| N3 | Untrusted issuer token | GET /api/orders/a-1 | `orders:read` | Order A | Reject authentication |
| N4 | Wrong audience token | GET /api/orders/a-1 | `orders:read` | Order A | Reject authentication |
| N5 | Expired access token | GET /api/orders/a-1 | `orders:read` | Order A | Reject authentication |
| N6 | Future `nbf` token | GET /api/orders/a-1 | `orders:read` | Order A | Reject authentication |
| N7 | Test ID token used as access token | GET /api/orders/a-1 | Inappropriate | Order A | Reject per resource API contract |
| N8 | Read-only User A | POST /api/orders | Missing `orders:write` | Fixture | Reject permission |
| N9 | Valid User B | GET /api/orders/a-1 | `orders:read` | Order A | Do not disclose A's data |
| N10 | Tenant B user | GET /api/orders/a-1 | `orders:read` | Tenant A Order A | Do not disclose Tenant A data |
| N11 | Regular user | GET /api/admin/audit | No admin role | Synthetic log | Reject permission |
| P2 | Authorized lab admin | GET /api/admin/audit | Admin | Synthetic log | View only authorized data |
| N12 | Client credentials token | User-only API | App identity, no user | Order A | Do not confuse client with user principal |

This is a **hypothetical policy** for building tests. Organizations must agree on actual status codes, roles, scopes, and object policies: an API might use **401** for missing/invalid tokens, **403** for insufficient permissions, or **404** to avoid disclosing resource existence. What matters is **not returning unauthorized data or executing unauthorized actions**, rather than forcing every framework to emit a fixed status code.

### 9.1. Vary One Variable at a Time

To verify N4, the wrong-audience token must have the **same issuer, same token type, valid timeframe, and valid signature from the test IdP**, differing only in audience. If you send a token that is both expired and improperly signed and get 401, you **have not proved the API checks audience**. Likewise, scope checks must use **validly authenticated tokens**, not tokens rejected from the start.

### 9.2. Do Not “Guess” Scopes

Scope lists must come from the **API contract/authorization policy**, not inferred from endpoint names. Names like **`orders:read`** and **`orders:write`** are examples. A resource server may map permissions from a **scope string**, **`scp` array**, **`roles`**, or a permission service; tests must match what the IdP/application supports.

## 10. HTTP Statuses, Responses, and Inconsistent Behavior

### 10.1. 401 vs. 403

Under standard HTTP semantics:

- **401 Unauthorized** generally indicates the request lacks acceptable authentication credentials; bearer-token APIs may return **`WWW-Authenticate: Bearer`** per the applicable mechanism.
- **403 Forbidden** generally indicates the server understood the request but refuses to execute it due to lack of permission; applications may mask resources with **404**.
- **400/422** may appear in business validation, though they do not prove the request was authorized.
- **429** may indicate rate limiting rather than token failure; **5xx** may indicate infrastructure or code errors requiring separate triage.

Examples:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer
Cache-Control: no-store
Content-Length: 0
~~~

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/json

{"error":"insufficient_permission"}
~~~

These are **simulated responses**. JSON error field names are not mandatory standards. For OAuth bearer tokens, encoding of **`error`/`error_description`/`scope`** in `WWW-Authenticate` should follow the profile/contract while avoiding sensitive info disclosure in error messages.

### 10.2. GraphQL, gRPC, and WebSocket

| Protocol | Location of credentials/authorization | Pitfalls when reading results |
| --- | --- | --- |
| REST/HTTP | `Authorization` or cookie per app | Do not check HTTP status alone; inspect response body and side effects |
| GraphQL | HTTP header/cookie plus resolver/field guards | HTTP 200 may contain an **`errors`** array or partial data |
| gRPC | RPC metadata plus service/method guards | HTTP/2 status differs from business **`grpc-status`** |
| WebSocket | Auth at handshake or per message/subscription | Handshake **101** does not prove permission to subscribe to channels |
| Async/job API | Credentials at creation and result retrieval | **202 Accepted** does not prove job completed or caused no impact |

In GraphQL, a valid token might read normal fields while being denied **a sensitive field** on the returned object; auth does not stop at **`POST /graphql`**. In WebSockets, a token can expire after connection establishment; you must verify the **reauth/disconnect/message authorization** policy rather than assuming every protocol behaves like HTTP.

## 11. Preparing an Authorized Test Environment

### 11.1. Prerequisites Before Sending Negative Tests

| Item | Requirement |
| --- | --- |
| **Target** | Approved lab/staging APIs and operations only; never point at production |
| **Test issuer/IdP** | Authorized to issue scenario tokens: valid/expired/wrong-aud/wrong-iss/no-scope |
| **Test keys** | **Lab-dedicated** JWKS signing keys; never production keys |
| **Identities** | User A/B, lab admin, separate client credentials, tenant A/B |
| **Data** | Synthetic orders, records, and field-level fixtures with clear owners |
| **Impact limits** | Read tests first; POST/PATCH only on resettable fixtures; fake mail/payment/webhooks |
| **Sessions/secrets** | Tokens only in CI secret manager/vault; short TTL, no logging |
| **Quota** | Request count, concurrency, duration limits; no brute force or spam |
| **Observability** | App/IdP logs tagged with scan ID, with credentials redacted |
| **Stop criteria** | Wrong host, real tokens, real data, lockouts, unexpected side effects |
| **Cleanup** | Revoke test tokens/users, reset fixtures, enforce ACL/retention on artifacts |

**Never intentionally send invalid tokens to a production IdP or production resource.** Tests for signature/issuer/audience/refresh/revocation must use a **test authorization server** with owned policies, keys, and data.

### 11.2. Token Fixture Matrix

A good plan defines tokens isolating each failure source, for example:

~~~text
TOKEN_VALID_A_READ:
  issuer trusted; audience orders-api-lab
  time valid; subject user-a-lab; scope orders:read

TOKEN_VALID_A_WRITE:
  same as above plus orders:write per policy

TOKEN_VALID_B_READ:
  subject user-b-lab; scope orders:read

TOKEN_EXPIRED:
  valid signature/issuer/audience; exp in the past

TOKEN_FUTURE_NBF:
  valid signature/issuer/audience; nbf not yet reached

TOKEN_WRONG_AUD:
  valid signature from trusted test issuer; audience billing-api-lab

TOKEN_WRONG_ISS:
  token signed by another lab issuer outside the trust registry

TOKEN_READ_ONLY:
  valid but lacks write permission

TOKEN_ID_ONLY:
  test ID token not intended for resource APIs

TOKEN_REVOKED:
  revoked per a mechanism the test system commits to support
~~~

These names are **labels in the test catalog**, not token contents. The fixture issuer must ensure each case differs only in the condition under test. Do not generate a token with a bogus signature string and record “audience rejected”: that token will be blocked earlier at signature verification.

### 11.3. Role, Action, and Data Matrix

~~~text
Tenant A:
  user-a-lab  -> order-a-1 (owner A)
  user-b-lab  -> order-b-1 (owner B)
  admin-lab   -> admin permissions per fixture policy

Tenant B:
  user-c-lab  -> order-c-1 (owner C)

Operations:
  GET  /api/orders/{id}    requires orders:read + owner/tenant/share policy
  POST /api/orders         requires orders:write + business validation
  GET  /api/admin/audit    requires admin authority + appropriate scope
~~~

Do not use **a single admin token** to scan everything and claim scopes were tested. Insufficient-permission and BOLA cases require **less-privileged test principals** with their own data as controls.

## 12. Standardizing Evidence Before Calling a Vulnerability

### 12.1. Every Conclusion Needs Controls

| Hypothesis | Valid control | Negative test | Required evidence |
| --- | --- | --- | --- |
| API ignores `exp` | Valid unexpired token succeeds | Test token with same policy but expired | Resource API responses under identical conditions |
| API skips audience check | Token `aud=orders` accepted | Valid test-issuer token `aud=billing` | Difference driven by `aud`, not signature |
| API lacks write scope check | Write token performs operation on fixture | Read-only token attempts same operation on own fixture | Server rejects and state stays unchanged |
| API lacks object authorization | User A reads order A | User B reads order A | A's private data does not leak to B |
| API accepts misapplied ID token | Proper access token accepted | Test ID token from same IdP | Resource API rejects ID token per policy |
| API ignores revocation | Active token accepted | Token revoked via test AS | Observed against agreed convergence/TTL contract |

**Do not conclude from HTTP status alone:** if a POST from a read-only token returns 200 with JSON **`success=false`**, write execution is not proven. If a request returns 403 while a background job still updates data, that may still be a violation. Inspect **data fixtures, fake events/queues, and API readbacks** for each operation.

### 12.2. Classifying Findings

- **Confirmed:** test used valid tokens/roles for the hypothesis, with controls, proving a security property was violated.
- **False positive:** alert does not apply because the resource verified/guarded properly, backed by corresponding code and behavior evidence.
- **Needs verification:** missing token fixture source, auth preconditions, or necessary logs; do not default to FP.
- **Scan failure:** tool crashed, failed to load keys, token session expired, missing account, or endpoint unreachable.
- **Coverage gap:** API/role/object/field in plan was not actually tested.

Never use “0 findings” as proof an API is secure when the scanner only saw **401 login errors** or lacked tokens with the right roles to enter business paths.

## 13. Testing Signature and Key Verification Flaws

### 13.1. Hypotheses Worth Reviewing

For JWS-signed JWTs, an API must verify **signature**, algorithm/key, and trust source before using claims. The following warrant code/config review:

| Scenario | Mechanism risk | Appropriate verification |
| --- | --- | --- |
| Code only **decodes** payload | May trust unverified claims | SAST review and integration tests with signature-failing test tokens |
| API accepts **unsigned** tokens when signature is required | No issuer authenticity guarantee | Lab test issuer fixtures violating policy |
| API accepts algorithms outside allowlist | Verification/key-type confusion | Compare config and negative test fixtures |
| Key selected by **`kid`** without issuer binding | Wrong key used from another source | Check key registry, issuer, and missing-key behavior |
| Dynamic JWKS / JWKS redirect lacks trust policy | Trusts untrusted input URLs | Code/config review and network-isolated integration tests |
| Unmanaged key rotation | Valid tokens suddenly fail or old keys linger too long | Key transition scenarios on test IdP |
| Multi-issuer/tenant mixes claims | Right key used, wrong identity/scope mapping | Issuer A/B tests and post-validation authorization |

Several cases above are **configuration/deployment bugs** rather than issues verifiable solely via one HTTP response. DAST should use a **test issuer and properly issued per-case tokens**, rather than attempting to craft forged credentials in production.

### 13.2. Negative Tests Must Isolate the Cause

Suppose you want to test whether the API rejects a wrong-audience token. A valid test **asks the test issuer to mint a validly signed token** with valid timestamps and scopes, differing only in audience. If you manually alter the JWT payload while keeping the old signature, the token becomes signature-invalid, and **401 does not prove the audience check works**.

Similarly, manually adding **`orders:write`** to a payload without a valid signature **does not prove broken server authorization**. Tests require tokens genuinely issued by the test system, or testing permission logic with mock principals in unit/integration tests.

### 13.3. Key Rotation Does Not Immediately Invalidate Old Tokens

Key rotation normally requires a compatibility window between issued and newly signed tokens, aligned with token lifetimes and key policy. Verify:

1. New keys are properly published at JWKS/metadata by the test IdP.
2. The resource server reads/refreshes its key cache per approved configuration.
3. New tokens verify against the new key.
4. Old tokens remain valid during the allowed lifetime/key-overlap window as specified.
5. Old keys are retired cleanly once the transition period ends.
6. When keys are missing or the JWKS endpoint errors, the API **does not bypass validation**.

**Never remove production signing keys to test a lab exercise.** Use a synthetic issuer environment or resettable test tenant; record signing-key set versions and test timestamps.

## 14. Testing Permissions Across Objects and Actions

### 14.1. Same Scope, Different Object

A token with **`orders:read`** may be allowed to read orders belonging to the current user. Permissions must bind to the **actual object**, not just the API route:

~~~text
Token user-a-lab:
  sub=user-a-lab
  tenant=tenant-a-lab
  scope=orders:read

GET /api/orders/order-a-1
  -> Order A data (valid control)

GET /api/orders/order-b-1
  -> Must not disclose B data unless shared
~~~

If the second test returns 200 with body:

~~~json
{"error":"not_allowed","data":null}
~~~

you cannot conclude BOLA solely from 200. Verify **private data exposure or real business impact**. Resources may be hidden with 404 to reduce existence disclosure; that policy does not replace authorization checks in the data-access layer.

### 14.2. Same Object, Different Action

A user allowed to read a profile is not necessarily allowed to **change roles**, **delete orders**, **export files**, or **resend emails**. With DAST:

- First confirm the **positive case** with an appropriately privileged token on a **dedicated fixture**.
- With a token lacking scope/role, test operations in the lab only with **fake dependencies**, quotas, and reset capability.
- After the response, read back **fixture state, queues, or fake mail sinks** to confirm rejected requests **produced no hidden side effects**.
- If the operation involves payments, refunds, real emails, or real deletion: **do not run automatically**; design approved mock/integration tests.

**A 403 error returned after the backend already enqueued a write event can still be a violation.** Verify how transactions/queues execute, not just status codes.

### 14.3. Sensitive Data Fields

For example, **`PATCH /api/profile`** lets users edit **`displayName`** and **`locale`**, not **`role`** or **`tenantId`**. A `profile:write` scope does not automatically permit all fields:

~~~json
{
  "displayName": "Lab User",
  "locale": "vi",
  "role": "ADMIN"
}
~~~

This is **simulated lab input** to test **field-level authorization/mass assignment**. Evidence of a violation exists only if the server actually stores or applies **`role=ADMIN`** to the test user contrary to policy. If the API rejects or ignores the field per contract, it is not a vulnerability.

### 14.4. Client Credentials Differ from User Tokens

In the **client credentials flow**, the token typically represents an **application client**, not an interactive user. If an API only permits users to access personal orders, a principal cannot be substituted by a client token selecting **`userId`** via query/header. Explicit policies are required for **service-to-service access**, delegation, and auditing.

If a client is permitted to act on a user's behalf via delegation, tests must inspect **delegation subject, scopes, expiration, tenant, and accountability boundaries**, rather than assuming from the presence of `client_id`.

## 15. Python Test Script for a Lab API

The following is a **pytest example** using **test tokens issued by a lab authorization server**, **sending requests only to localhost**. It does not craft or forge JWTs, does not read real user data, and does not transmit tokens to external services.

### 15.1. Hypothetical API Contract

~~~text
GET /api/orders/order-a-1
  - user-a-lab + orders:read: 200 and A's body
  - no token/invalid token/expired: 401
  - user-b-lab: 403 or 404 and no private data of A

GET /api/me
  - returns authenticated subject/tenant/role for the lab account

POST /lab/orders
  - fixture data only, creates synthetic order if orders:write present
  - rejects read-only token, creates no record
~~~

This is a **learning contract**; these endpoints are not claimed to exist in files on disk. Before running, a matching lab server, test IdP, and permission policies must be present.

### 15.2. Positive/Negative Checks Without Following Redirects

~~~python
import os

import pytest
import requests

BASE = "http://127.0.0.1:8000"  # Team-owned lab API
ORDER_A = "order-a-1"            # Synthetic data only

def lab_token(env_name):
    # Token issued by test IdP, never hardcoded in source/reports.
    return os.environ[env_name]

def get_order(token=None, order_id=ORDER_A):
    headers = {"Accept": "application/json"}
    if token is not None:
        headers["Authorization"] = "Bearer " + token
    return requests.get(
        BASE + "/api/orders/" + order_id,
        headers=headers,
        allow_redirects=False,
        timeout=5,
    )

def test_valid_access_token_can_read_owned_order():
    response = get_order(lab_token("LAB_TOKEN_A_READ"))
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == ORDER_A
    assert data["ownerId"] == "user-a-lab"

def test_missing_token_is_rejected():
    response = get_order()
    assert response.status_code == 401

@pytest.mark.parametrize(
    "name",
    ["LAB_TOKEN_EXPIRED", "LAB_TOKEN_WRONG_AUD",
     "LAB_TOKEN_WRONG_ISS", "LAB_TOKEN_FUTURE_NBF"],
)
def test_bad_validation_conditions_are_rejected(name):
    # Each token issued by lab IdP for a single negative condition.
    response = get_order(lab_token(name))
    assert response.status_code == 401

def test_other_user_cannot_read_private_order():
    response = get_order(lab_token("LAB_TOKEN_B_READ"))
    # Assumes lab API policy hides objects using 403/404.
    assert response.status_code in (403, 404)
    assert "ownerId" not in response.text
~~~

**Assertion note:** APIs return different **401/403/404** statuses per contract. The sample uses **401** for invalid tokens and **403/404** for unauthorized objects; adjust assertions to match the API policy, while always verifying **no data leakage**. Checking the substring `ownerId` is only a **narrow illustrative check**; real projects should assert across all of A's fields and include a positive case proving the fixture exists.

### 15.3. Why Separate Accounts?

If the same test token is used for both user A and user B, object permissions cannot be verified. If B's token is expired, a 401 response only proves B's token was rejected, **not testing BOLA**. Therefore, verify **`GET /api/me`** for B returns the expected subject/tenant before testing access to A's order.

### 15.4. Testing Missing Scope on Write Operations

Integration test example, using only a **lab API with a fake database and cleanup**:

~~~python
def test_read_scope_cannot_create_order():
    token = lab_token("LAB_TOKEN_A_READ")
    response = requests.post(
        BASE + "/lab/orders",
        headers={"Authorization": "Bearer " + token},
        json={"sku": "book-lab", "quantity": 1},
        allow_redirects=False,
        timeout=5,
    )
    assert response.status_code == 403
    # In a real project: also verify fixture tables / fake events
    # contain no new record associated with this scan ID.
~~~

This test **must not run on production write APIs**. A 403 response is insufficient if the system runs asynchronous tasks; verify no side effects via fixtures or a fake event store. Use **scan IDs** and approved **teardown/reset** whenever any operation creates records.

### 15.5. More Measurements Than One Status Code

A test record should capture these fields:

~~~text
test_id: N4_WRONG_AUDIENCE
environment: isolated-lab
build: api-build-<commit>
actor: lab-test-client
token_fixture: LAB_TOKEN_WRONG_AUD
token_value: REDACTED
expected: authentication rejected
actual_http_status: 401
actual_access_to_fixture: none
issuer_and_audience_checked_by: test issuer fixture + code review
conclusion: rejected in tested build; do not infer every issuer is blocked
~~~

Do not include **Authorization headers, cookies, raw JWTs, refresh tokens, or test signing private keys** in shared reports. Since lab tokens remain valid credentials during testing, protect them as secrets and revoke them on schedule.

## 16. Testing Revoked Tokens, Refresh, and Permission Changes

### 16.1. Classify the Policy Before Testing

| Model | Expected contract behavior | Meaning of result |
| --- | --- | --- |
| **Self-contained JWT, no per-request revocation check** | Access token usable until `exp` without other controls | Do not automatically call it a bug if old JWT works after logout by design |
| **Opaque token + introspection** | Can detect deactivation near real time, depending on cache | Test against approved TTL and convergence bounds |
| **JWT + denylist/session version** | Revoked tokens blocked per implemented mechanism | Verify denylist/cache rules |
| **Sender-constrained access token** | Requires matching proof/key/cert besides token string | Do not test the token string alone |
| **Refresh-token rotation** | Old refresh token reuse rejected per policy | Test only against test issuer, never break real user sessions |

### 16.2. Controlled Revocation Workflow

1. Obtain a **lab access token** for subject A with read scope.
2. Verify a request to A's resource fixture **succeeds**.
3. Perform **revoke** using the owner-authorized test IdP admin API.
4. Record revocation time, cache/introspection TTL, and expected propagation delay.
5. Resend the request within the agreed window using the same token, on the fixture only.
6. Evaluate behavior against policy; if immediate revocation is required yet the API still permits access past the acceptable threshold, log an issue.
7. Clean up tokens, test sessions, roles, and artifacts.

**Do not treat logout as automatic proof of access token revocation**, because local logout/IdP session termination and access-token revocation can be separate operations.

### 16.3. Privilege Downgrade While Token Is Still Valid

If an admin removes user A's **`orders:write`** permission in the database while an active access token still carries the old scope, does the system **read permissions on every request, cache permissions, or trust the token until `exp`**? Which model is right depends on policy; determine the **maximum privilege-change propagation delay** and test in an authorized environment.

A new token issued after downgrade reflects the reduced scope while the old token remains within its lifetime. If the organization requires instant revocation of permissions, there must be an **enforcement mechanism** such as revocation, session versioning, or policy lookup; **changing claims at the IdP does not alter a signed JWT already held by a client**.

## 17. Testing WebSocket, GraphQL, and gRPC Against Token Policies

### 17.1. GraphQL Requires Resolver and Field Permissions

~~~graphql
query OrderLab($id: ID!) {
  order(id: $id) {
    id
    status
    billingDetails {
      lastFourDigits
    }
  }
}
~~~

Suppose the API grants normal users **`orders:read`** without permission to view sensitive billing fields. **`POST /graphql` returning HTTP 200** does not prove that field is permitted. Tests must inspect **data + errors**, confirm the field is denied or masked per policy, and check data is not exposed via aliases/fragments or alternate resolvers in scope.

**Do not infer authorization from GraphQL error count alone**, since a response can contain partial data. Identify exact field/operation/subject/object.

### 17.2. WebSockets Control Both Handshake and Messages

A flow may look like:

~~~text
Handshake:
  GET /ws/orders
  test session/token per supported client mechanism

Message:
  {"type":"orders.subscribe","orderId":"order-a-1"}
~~~

Questions to ask:

- Is the token verified **at handshake**, **at subscribe**, or **on every message**?
- When the token expires while the connection stays open: does the server **disconnect/reauth** per policy?
- Can User B subscribe to **`order-a-1`**?
- Can a client-credentials token access a user-only channel?
- If tenant/role changes mid-connection, what are the policy and propagation window?

**HTTP 101 Switching Protocols** only proves the WebSocket was established; it does not prove authorization for subsequent messages. Checks must use synthetic channels and data, never subscribing to real events.

### 17.3. gRPC: Method-Level and Message-Level

~~~proto
syntax = "proto3";

service OrderApi {
  rpc GetOrder(GetOrderRequest) returns (GetOrderResponse);
}

message GetOrderRequest {
  string order_id = 1;
}

message GetOrderResponse {
  string order_id = 1;
  string status = 2;
}
~~~

Credentials may sit in **gRPC metadata**; authentication/authorization must apply to both the **service/method** and the object ID in the request. When reading results, inspect **`grpc-status`** and message bodies rather than relying solely on HTTP/2 200. For streaming, also check individual messages and session state per contract.

## 18. OWASP ZAP: Controlled Authenticated API Scanning

ZAP supports **proxying, HTTP history, passive/active scanning, API contract imports, Contexts/Users, and scripts/add-ons** depending on version. It does not automatically understand every **issuer, audience, scope, and subject** or mint valid tokens for every negative case. In this lesson, ZAP is useful for **observing the API under multiple configured identities**; negative validation logic needs dedicated test scenarios.

### 18.1. Preparation

1. **Confirm scope**: only lab/staging API hosts, allowed paths, and side-effect-free operations.
2. **Account and token fixtures**: A read, B read, lab admin, expired, wrong audience, etc. managed by the test IdP.
3. **Import OpenAPI** if supported by add-ons; record versions and imported operations without assuming full API discovery.
4. **Protect credentials**: use vault/secret store and permitted header configuration mechanisms; never commit tokens into ZAP scripts or exported sessions.
5. **Verify identity** via `/me` or fixtures to confirm tokens carry the right role/tenant.
6. **Separate runs by role/token class**, avoiding sending User A requests with B's credentials by mistake.
7. **Monitor expiry and access**; if a token expires mid-scan, stop, mark partial, and re-authenticate via a valid test flow.
8. **Do not active-scan production IdPs or write/payment/email endpoints**; block egress outside allowed hosts.

### 18.2. How Does ZAP Handle Authorization Headers?

Depending on version, ZAP can use **Context authentication/session management**, **HTTP sender scripts**, **Replacer**, or other configurations to attach a lab account's header. You must:

- Inject headers **only for authorized hosts/paths**, not across the entire Internet.
- Avoid attaching **two conflicting Authorization headers** causing ambiguity.
- Never reuse the same token across **all roles** or all tenants.
- Handle **session/token refresh** per the test IdP's policy if needed.
- Inspect HTTP history in an authorized environment to verify requests carry the right credentials, then **redact** on export.
- Never treat ZAP as “Authenticated” if the API is actually returning 401 or anonymous responses.

### 18.3. Testing Workflow with ZAP and Test Harness

~~~mermaid
flowchart TD
    A["Contract + test issuers/roles"] --> B["Create token fixtures, verify identity"]
    B --> C["Proxy / API client through ZAP"]
    C --> D["Positive baseline with valid token"]
    D --> E["Negative tests: iss/aud/time/type"]
    E --> F["Negative tests: scope/role/object/tenant"]
    F --> G["Check responses and fixtures/side effects"]
    G --> H["SAST correlation + manual triage"]
    H --> I["Redact evidence + cleanup + coverage"]
~~~

For **invalid signature/issuer/audience token** cases, use a **test client with tokens provided by the lab issuer**, observing results through the ZAP proxy if needed. Do not let ZAP fire thousands of invalid-token requests, avoiding rate limits, log noise, or lockouts on shared systems.

### 18.4. Detecting Lost Sessions and “False Passes”

An authenticated scan can produce 0 alerts simply because:

- Test tokens expired or were rotated.
- The API returned 401 for all requests.
- ZAP imported endpoints but **could not execute operations** needing valid data.
- The test account lacked scopes to enter business branches.
- The scanner hit the wrong tenant or dropped cookies/Authorization across redirects.
- GraphQL/gRPC/WebSocket were outside the current scan configuration's coverage.

**Scan completion criteria** go beyond finding counts: you need **the rate of requests entering intended logic**, operation/role/scope coverage, and security assertion outcomes.

## 19. SAST: How Do Semgrep and CodeQL Help?

### 19.1. Mechanisms to Look For in Source

| Code group | Review point | Possible flaw |
| --- | --- | --- |
| Token parsing | Decode vs. verify, claim mapping | Trusting unverified payloads |
| JWT verifier config | Issuer, audience, allowed algorithms, key source | Cross-issuer/audience confusion |
| Introspection client | TLS, client auth, error handling, cache TTL | Fail-open when IdP errors |
| Authentication middleware | Filters/interceptors, route matchers, gateway | An endpoint bypasses authentication |
| Authority mapping | Scope/roles/permissions claims | Wrong token type or string parsing errors |
| Method security | `@PreAuthorize`, guards, or policy engine | Role/scope checks only in UI |
| Object/tenant checks | Repository/service filters by principal | BOLA or tenant leakage |
| Refresh/revoke handling | Rotation, denylist, session lookup | Old tokens stay active against policy |
| Async execution | Principal propagation, task/context | Wrong tenant/user picked up in background job |

A SAST rule flagging **`JWT.decode`** or **`request.getHeader("X-User-Id")`** only indicates code needing inspection; it **does not prove** that path makes security decisions or is reachable at runtime.

### 19.2. Semgrep: Simple Rule to Flag JWT Decode Locations for Review

Example rule skeleton for Java using a library with **`JWT.decode`**:

~~~yaml
rules:
  - id: training.java.jwt-decode-review
    languages: [java]
    severity: WARNING
    message: "Review whether decoded JWT claims are verified before authorization"
    pattern: JWT.decode($TOKEN)
~~~

This rule aims to **locate decode calls for inspection**. If the code decodes merely to display non-security info or verifies elsewhere, it may be a heuristic FP. If the code uses a different verification library or middleware handles tokens, the rule may miss it. **Test positive/negative fixtures and engine versions**, rather than using this rule to claim a token bypass automatically.

Example code to review:

~~~java
// Decode only; INSUFFICIENT to authorize requests.
String subject = JWT.decode(token).getSubject();
~~~

The fix is not “renaming the decode method”. Use a **verifier properly configured for trust, issuer, audience, algorithms, and expiry**, then pass the **verified principal** to business logic. The API must rely on the framework's properly configured security context rather than reading unverified claims directly.

### 19.3. CodeQL and Dataflow

CodeQL can trace data from **`Authorization` headers, request parameters, or user-controlled fields** to sensitive APIs, depending on queries/language/framework. For token validation logic, bugs are often **missing validation/authorization**, which frequently do not look like a simple source→sink flow.

When reading a finding:

1. Is the **source** an unverified token or a middleware-verified principal?
2. Is there a **validator** before claims are read, and which fields does it check?
3. Are there exception/fallback paths that **fail open**?
4. Are authorities mapped from scopes/roles correctly per **issuer and token type**?
5. Does the service check **ownership and tenant** when using request IDs?
6. Are there endpoints or protocol paths bypassing filters/guards?
7. Does the code path execute in the tested build/staging under the active role?

Do not assume default CodeQL query packs or Semgrep understand **IdP tenant configs, distributed authorizers, opaque token introspection, or custom Spring filters**. Add custom models/rules and executable test harnesses when needed.

## 20. Java Spring Security Example: Route Scopes, Service Permissions

A Spring API can use **OAuth2 Resource Server** to verify JWTs per configuration. The snippet below illustrates **endpoint-level authorization**, not a complete configuration:

~~~java
@Configuration
class ApiSecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/api/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth -> oauth
                .jwt(Customizer.withDefaults())
            )
            .build();
    }
}
~~~

**Important:** the example assumes runtime has **Spring Security/OAuth2 Resource Server** mapping scopes to **`SCOPE_`**-prefixed authorities per corresponding configuration. **Do not consider this snippet production-ready**: you still need **issuer/JWKS trust, audience validators, algorithm constraints, architecture-specific CORS/CSRF, additional matchers, error handling, security filter chains, and real permission tests**. If another API uses session cookies or web endpoints, CSRF policies differ from pure bearer-token APIs.

### 20.1. Do Not Rely Solely on URL Pattern Guards

Suppose the API exposes:

~~~java
@GetMapping("/api/orders/{id}")
public OrderView getOrder(@PathVariable String id,
                          Authentication authentication) {
    String userId = authentication.getName();
    return orderService.findOwnedOrder(id, userId);
}
~~~

This is **illustrative code**: **`findOwnedOrder`** must actually use the verified principal/tenant to scope the query, rather than merely calling **`findById(id)`** and returning all fields. If the app uses service accounts, order sharing, or multiple tenants, the guard must reflect that policy.

Route mapping **`hasAuthority("SCOPE_orders:read")`** protects read functionality coarsely; **it does not ensure users only read orders they own**. You must test at the domain/service/data layer with A/B fixtures.

### 20.2. Audience Checks in Spring

JWT verifier configuration must not stop at verifying the **JWT was signed by a valid issuer**. The resource server must validate **the audience matching the API**, using framework-supported validators/configurations. Depending on version, configuration mechanics vary; verify the API actually rejects **`aud=billing-api-lab`** tokens when calling **`orders-api-lab`**.

**Do not roll your own JWT parser/signature verifier when maintained, tested framework verifiers exist.** Hand-checking `exp`/`alg`/`iss` with string logic or picking keys from headers without proper verification libraries easily introduces new vulnerabilities.

## 21. False Positives, False Negatives, and Scan Health

### 21.1. Common Misinterpretations

| Observation | Hasty conclusion | What must be verified |
| --- | --- | --- |
| Local JWT decode returns arbitrary payload | “API accepts fake tokens” | Local decoding does not mean the resource server authorized it |
| API returns 200 with expired token | “Bypassed `exp`” | Is the response protected data or a login/public page? |
| Missing-scope token gets 403 | “Authorization is secure” | 403 could come from wrong tenant/CSRF; needs positive control |
| Token B calls order A and gets 200 | “Confirmed BOLA” | Is the body A's private data and does B lack permission? |
| Wrong-audience token gets 401 | “Audience check works” | Did the token have valid signature, issuer, time, differing only in `aud`? |
| Old access token works after logout | “Revocation bug” | Does the contract require instant pre-`exp` revocation? |
| API has no alerts | “API is secure” | Did the scanner have valid tokens, scopes, data/roles, and enough operations? |
| CodeQL reports no missing roles | “All endpoints protected” | Are there dynamic/out-of-scope guards and runtime data to test? |
| GraphQL test returns 200 | “Sensitive field granted” | Check GraphQL `errors` and field values |

### 21.2. Scope-Driven False Negatives

Common gaps:

- Scanner lacked **sensitive scopes** or appropriate tenants.
- Tested only one **user token**, without client-credentials/admin/multi-tenant fixtures.
- Test JWT issuer could not mint **validly signed negative tokens with wrong `aud`/`nbf`**.
- Skipped **POST/PATCH** due to side effects and lack of a sandbox.
- Scanned only REST, omitting **GraphQL/gRPC/WebSocket**.
- Tested only unexpired tokens, skipping expiry/refresh/revocation.
- Checked gateway routes while failing to evaluate direct backend routes.
- Scan job crashed or tokens rotated/reset mid-scan.

A good report separates **untested/excluded/blocked** cases from **passed**, noting causes and owners.

## 22. Verifiable API Token Test Reporting

### 22.1. What a Finding Should Include

| Field | Content |
| --- | --- |
| **Finding ID** | Internal ID, validation/authorization category |
| **Application/build** | Service, commit, environment, and IdP/config version |
| **Test identity** | Synthetic user/client ID, role, tenant, and scopes; never store raw tokens |
| **Token fixture** | Token type, issuer/audience/scopes/expiry condition by test label |
| **API operation** | Protocol, method, route, synthetic object ID |
| **Hypothesis** | Security property being tested |
| **Control** | Valid token and expected result |
| **Negative test** | Single isolated condition varied, response and side effects |
| **Observed evidence** | Redacted HTTP/gRPC/GraphQL output and fixture state |
| **Source evidence** | Validator, middleware, policy, guard, repository, or configuration |
| **Status** | Confirmed, FP, needs verification, untested, scan failure |
| **Risk/severity** | Impact within verified scope, without exaggeration |
| **Remediation** | Fix signature/issuer/aud/time/scope/ownership at the proper layer |
| **Regression** | Positive and negative assertions post-fix |
| **Cleanup** | Revoke lab credentials, reset fixtures, remove unnecessary artifacts |

### 22.2. Example Proportionate Conclusion

~~~text
Observed:
  LAB_TOKEN_WRONG_AUD received HTTP 401 when calling
  GET /api/orders/order-a-1 on staging build X.

Control:
  LAB_TOKEN_A_READ received HTTP 200 for order-a-1.

Token preparation:
  Both tokens issued by lab issuer, unexpired, valid signatures.
  Only audience differs; verified via test issuer and configuration.

Inference:
  Resource API exhibits rejection of tokens not intended for it.

Verified:
  Under tested conditions, the wrong-audience token was denied data access.
  Does not claim all issuers/algorithms/token types were tested.

Cleanup:
  Lab sessions/tokens revoked per policy; fixture data preserved cleanly.
~~~

If a wrong-audience token is accepted and returns protected data, verify code paths, API policy, and real reachability before recording a **confirmed audience-validation failure**.

## 23. Integrating SAST and DAST into CI/CD

### 23.1. Two-Tier Check Design

| Stage | Content | When to run |
| --- | --- | --- |
| **Unit tests** | Audience/issuer/expiry validators, scope mapping, method guards | Every PR |
| **SAST Semgrep/CodeQL** | Trust boundaries, decode-only review, authorization paths | Every PR or scheduled |
| **Integration with test AS** | Valid/invalid issuer/aud/time/token type, introspection | Every PR if infra supports |
| **API authz fixtures** | User A/B, tenant A/B, field/operation rights | Every PR or per priority scope |
| **Authenticated DAST/ZAP** | API contract and runtime behavior under approved roles | Scheduled staging or pre-release |
| **Refresh/revoke tests** | Token lifecycle, cache/clock/key rotation | Dedicated scheduled integration |
| **Cleanup/report gate** | Test tokens, fixtures, artifacts, and coverage status | Every scan |

### 23.2. Logical CI Workflow

~~~mermaid
flowchart TD
    A["PR / scheduled security test"] --> B["Preflight lab + IdP + fixtures"]
    B --> C{"Scope, secrets, network valid?"}
    C -->|No| X["BLOCKED: do not count as PASS"]
    C -->|Yes| D["SAST + validator unit tests"]
    D --> E["Mint token fixtures in test AS"]
    E --> F["Positive authn baseline"]
    F --> G{"Baseline succeeds with right principal?"}
    G -->|No| Y["SETUP_FAIL / AUTH_FAIL"]
    G -->|Yes| H["Negative iss/aud/exp/nbf/type/scope"]
    H --> I["Object/tenant/field authorization tests"]
    I --> J["Approved ZAP/API runtime checks"]
    J --> K["Triaging + side-effect/coverage checks"]
    K --> L["Cleanup + revoke + redact"]
    L --> M["Policy gate"]
~~~

### 23.3. Conceptual YAML Plan Example

~~~yaml
# Not a runnable GitHub Actions workflow or ZAP config file.
api_token_security:
  preflight:
    environment: isolated-staging
    test_issuer_only: true
    synthetic_data_only: true
    approved_hosts:
      - api.lab.example.test
      - idp.lab.example.test
    deny_external_egress: true
  token_fixtures:
    - valid_user_read
    - valid_user_write
    - expired
    - future_nbf
    - wrong_issuer
    - wrong_audience
    - id_token_not_access_token
  checks:
    - positive_authentication_baseline
    - signature_and_trust_configuration_review
    - expiration_and_not_before_enforcement
    - audience_and_token_type_enforcement
    - scope_and_role_authorization
    - object_and_tenant_isolation
    - record_scan_coverage_and_health
  cleanup:
    - revoke_test_tokens_as_policy_allows
    - reset_synthetic_fixtures
    - redact_auth_artifacts
  gate:
    fail_on_confirmed_policy_violation: true
    fail_on_required_test_incomplete: true
    do_not_convert_scan_failure_to_pass: true
~~~

**This YAML only expresses requirements**; it does not block egress or mint test tokens itself. Real CI tooling must implement these via runner config, a test authorization server, secrets manager, frameworks, ZAP scripts/contexts, and artifact ACLs.

### 23.4. Gate Criteria

| Status | Meaning | Handling |
| --- | --- | --- |
| **PASS** | Required tests ran in scope, assertions passed, cleanup completed | Proceed per policy |
| **SECURITY_FAIL** | Verified token validation, expiry, or permission violation | Block release per risk/policy |
| **TEST_SETUP_FAIL** | Bad token fixture, test IdP unavailable, wrong account | Do not pass; fix setup |
| **SCAN_FAILURE** | ZAP/tool/query/parser did not finish | Investigate tool error |
| **PARTIAL/UNTESTED** | Missing operations/roles/token classes | Report gaps and owners |
| **NEEDS_TRIAGE** | Alert lacks proof or controls | Continue review/verification |
| **CLEANUP_FAIL** | Fixtures/tokens/artifacts not handled per policy | Halt/restrict shared lab use |

**A 401 on a token validation test does not mean every scope/owner test passed.** Gates must separately check **token validity**, **authorization policy**, **scan health**, and **cleanup**.

## 24. Capstone Exercise: Synthetic Orders API

### 24.1. Context

The test team owns the **`orders-api-lab`** app running on **`127.0.0.1`**, a dedicated test issuer, and synthetic order data:

~~~text
API:
  GET  /api/me
  GET  /api/orders/{id}
  POST /lab/orders       (fake DB + reset)
  GET  /api/admin/audit  (synthetic logs)

Accounts:
  user-a-lab / tenant-a-lab
  user-b-lab / tenant-a-lab
  user-c-lab / tenant-b-lab
  admin-lab  / tenant-a-lab

Fixtures:
  order-a-1 belongs to user-a-lab
  order-b-1 belongs to user-b-lab
  order-c-1 belongs to user-c-lab

Issuer:
  https://idp.lab.example.test/realm/api-lab
Audience:
  orders-api-lab
Scopes:
  orders:read, orders:write (per lab contract)
~~~

No real payments, emails, or data exist. All negative tokens are minted by the **test IdP**; learners never craft tokens from other users' credentials.

### 24.2. Exercises

**Exercise 1 — Classify tokens.** Fill out a table of access/ID/refresh/opaque/JWT tokens, purposes, audiences, and where the API must validate them. Explain why an ID token is not accepted directly by the orders API.

**Exercise 2 — Build a validation matrix.** Define valid positive cases and negative cases for expired, future `nbf`, wrong issuer, wrong audience, and ID token; ensure each fixture varies only the variable under test.

**Exercise 3 — Object permissions.** Verify token A reads `order-a-1` cleanly, token B cannot read `order-a-1`, and Tenant B tokens cannot see Tenant A data. Record **body and fixture state**, not just status.

**Exercise 4 — Functional permissions.** Using the fake DB, a read-only token cannot create orders; a write token creates its own fixture per policy. Design cleanup and record caps.

**Exercise 5 — SAST.** Locate token parsing/verification points, JWKS configs, and route guards; inspect whether services/repositories bind owner/tenant. Write one evidenced finding or one explained false positive.

**Exercise 6 — ZAP.** Proxy the API client through ZAP in lab scope, capture valid and invalid requests, and protect Authorization headers in artifacts. Verify the scan did not degrade into a 401-only run.

**Exercise 7 — Lifecycle.** With a test IdP supporting revocation, revoke a test token and measure the rejection window per contract. If the system only uses JWTs valid until `exp`, explicitly record that immediate revocation is not required.

**Exercise 8 — CI gate.** Design a pipeline covering unit tests, SAST, integration token tests, authenticated DAST, triage, coverage, and cleanup. Distinguish Security Fail from bad token fixtures or scanner timeouts.

### 24.3. Acceptance Checklist

| Item | Evidence |
| --- | --- |
| Scope | Approved API/IdP hosts, owner, and test authorization |
| Token types | Access/ID/refresh, JWT/opaque, trust registry |
| Validation | `iss`/`aud`/signature/`alg`/time/type per policy |
| Positive baseline | Valid token accesses expected data and role |
| Negative cases | Expired/wrong-audience/wrong-issuer tokens with isolated causes |
| Scope/role | Read/write/admin per permissions, no real side effects |
| Object/tenant | User B sees no A data; cross-tenant blocked |
| SAST | Semgrep/CodeQL findings, validator code, guards, and limitations |
| DAST | ZAP/API test requests, responses, no leaked tokens |
| Scan health | All required jobs and endpoints/roles executed |
| Lifecycle | TTL, revoke/refresh if in scope |
| Cleanup | Tokens/fixtures/artifacts revoked/reset/retention-bounded |
| Conclusion | Transparent PASS/FAIL/PARTIAL/NEEDS_TRIAGE |

## 25. Common Interpretation Mistakes

| Misconception | Correct understanding |
| --- | --- |
| “JWT decoded cleanly so token is valid.” | Decoding does not verify signature, issuer, audience, time, or permissions. |
| “A validly signed token can call any API under the same IdP.” | Each API needs matching audience and separate scope policies. |
| “Having a token means the right user is logged in.” | Client tokens can represent apps; tokens may be wrong type/issuer or expired. |
| “Scope read means reading every object.” | Resource owner/tenant and sharing rules still apply. |
| “ID tokens call resource APIs just like access tokens.” | The two token types serve different purposes and recipients. |
| “No `exp` means valid forever.” | Depends on profile/policy; missing required claims may require rejection. |
| “`iat` is enough to check expiry.” | `iat` is issuance time, not a replacement for `exp`/max-age policies. |
| “After logout, JWTs must fail immediately everywhere.” | Must verify the system's revocation model, TTL, and published policy. |
| “HTTP 401 proves all validators work.” | Only shows the request was rejected; isolate variables and use controls. |
| “HTTP 200 proves the API permitted the operation.” | Body may contain errors or zero side effects occurred. |
| “ZAP has 0 alerts so token scopes are secure.” | Scan may lack identities, roles, operations, negative fixtures, or have errored. |
| “Checking scope on the frontend is enough.” | Resource APIs must enforce permissions server-side, even for direct calls. |
| “Trusting `X-User-Id` from the client is enough.” | Identity must come from a verified principal, not arbitrary headers. |
| “A Semgrep/CodeQL finding is a confirmed exploit.” | Verify security decisions, middleware/service guards, and fixture runtime behavior. |
| “Testing `aud` by editing a JWT payload manually is enough.” | Signature breaks, failing to isolate audience; use the test issuer properly. |

## 26. Self-Assessment Questions

**Q1.** A three-part JWT has `role=ADMIN` in its payload. Can the API trust that role immediately after base64 decoding?

**Q2.** A token carries a valid signature from the same IdP, but its audience is for the billing API. Can the orders API allow that token?

**Q3.** Why does a token with both an invalid signature and a wrong audience fail to prove that audience validation works?

**Q4.** What is the difference between `exp`, `nbf`, and `iat`?

**Q5.** A token with `orders:read` requests `GET` on someone else's order. What additional conditions must be checked?

**Q6.** Why shouldn't an ID token normally be used directly instead of an access token to call a resource API?

**Q7.** Why might HTTP 200 in GraphQL not mean the operation was authorized?

**Q8.** An unexpired JWT continues working after local logout. When is this a bug?

**Q9.** For an opaque token, introspection returns `active=true`. Can the API skip audience/scope checks?

**Q10.** If ZAP only gets HTTP 401 due to an expired token, does “0 findings” count as a DAST pass?

**Q11.** Token A has role `USER` and scope `orders:write`. Does this allow A to change `ownerId` on B's order?

**Q12.** Why must A/B accounts and A/B tenants be tested separately?

**Q13.** Key rotation/JWKS fails: should the resource API silently disable signature validation to maintain availability?

**Q14.** What must be done before classifying a Semgrep rule flagging `JWT.decode` as a true positive?

**Q15.** The API returns 403 to a POST from a read-only token. Is that enough to confirm no side effects occurred?

**Q16.** An API only accepts tokens over HTTPS and has CSP on the frontend. Can backend authorization be omitted?

### Suggested Answers

1. No. Decoding only reads data; signature/trust/claims and permissions must be verified.
2. No, unless the resource's audience and policy explicitly permit it; never infer from sharing an issuer.
3. Because the server may reject immediately on the bad signature before reaching the audience check.
4. `exp` is expiration time, `nbf` is earliest valid time, `iat` is issuance time; clock skew is a separate policy.
5. Owner, tenant, sharing rights, role, and field/object policies; `read` scope does not grant reading every object.
6. ID tokens let OIDC clients verify identity, whereas access tokens target resource/APIs with dedicated audiences/scopes.
7. GraphQL can return HTTP 200 with an `errors` array or partial data; inspect fields and resolver permissions.
8. When it violates the published/implemented revocation policy, e.g., requiring rejection after revocation before `exp`.
9. No. Intended audience, scopes, client/subject, and resource constraints must still be validated per contract.
10. No. That is an auth failure or partial/untested run; fix identity preflight and coverage.
11. No. Write permissions must bind objects, tenants, and permitted fields.
12. To control BOLA/tenant isolation checks with valid tokens and proper principals; avoids false passes from broken tokens.
13. No. Fail closed and follow trusted fallback policies; never disable validation.
14. Check whether the code path makes security decisions, whether middleware/services verify, and run appropriate runtime tests.
15. Not enough. Inspect the fake database/queues/events and fixture state after the request.
16. No. HTTPS/CSP serve distinct roles; server-side authentication and authorization remain mandatory.

**Key takeaway:** API token testing does not stop at seeing **`Authorization: Bearer`** or a readable JWT. The proper workflow is **verify source/signature/issuer/audience/token type → check `exp`/`nbf` and lifecycle state → map principal/scope/role → enforce permissions at operation, object, field, and tenant → measure behavior with controlled tokens and fixtures**. Use **Semgrep/CodeQL** to review code and configs, **ZAP/API clients** for runtime verification, use only **authorized lab issuers and data**, and always separate **passing tests, confirmed findings, alerts needing triage, and coverage gaps** before letting CI/CD pass.
