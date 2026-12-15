# Do not send ID tokens to resource APIs instead of access tokens

A web application uses **OpenID Connect (OIDC)** for login. After exchanging the authorization code, the backend receives both `id_token` and `access_token`. Because `id_token` is a digitally signed JWT containing `sub`, `email`, and login details, the developer decides to send it to Orders API:

```http
GET /v1/orders/42 HTTP/1.1
Host: api.example.com
Authorization: Bearer <id-token-from-oidc-login>
```

This request **violates the credential's intended purpose**, even if the ID token has a valid signature and is unexpired. **An ID token is meant for the OIDC client/Relying Party to verify the user's authentication result; an OAuth access token is meant for the resource server to enforce API access control.** Orders API must reject using an ID token in place of an access token, rather than verifying the signature and blindly allowing access upon seeing a valid `sub`.

This lesson belongs to the **OpenID Connect** chapter of module **SECURITY_TOKEN_SECURITY_FUNDAMENTALS**. The module's goal is understanding trust models and secure token lifecycles, distinguishing JWTs, opaque tokens, access tokens, and refresh tokens in authentication, authorization, and OAuth 2.0/OIDC; validating issuer, audience, scope, and claims; protecting storage, revocation, and preventing token theft/replay. This lesson focuses **exclusively on the rule against sending ID tokens to resource APIs in place of access tokens**, along with designing and testing that boundary.

**After this lesson, you will be able to:**

- Explain the differences between an **OIDC ID token** and an **OAuth access token**, even when both are JWTs from the same issuer.
- Identify **intended recipient/audience**, semantics of `sub`, `scope`, `client_id`, and authentication details across both token types.
- Present Authorization Code + PKCE + OIDC properly, including the roles of `state`, `nonce`, ID token, access token, and resource server.
- Build APIs that accept only **profile-compliant access tokens**, verifying JWT or opaque tokens, issuer, audience, expiry, and data permissions.
- Design BFFs, SPAs, native apps, and microservices **that never use ID tokens as Bearer credentials for OAuth APIs**.
- Distinguish `401 invalid_token`, `403 insufficient_scope`, wrong audience, and object-level authorization failures.
- Spot cross-JWT confusion, token substitution, identity-claim exposure, replay, and logout/revocation mistakes.
- Plan remediation for a system currently accepting ID tokens improperly without accidentally relaxing permissions.

## 1. The four OAuth roles and OIDC's Relying Party

OAuth 2.0 defines four foundational roles:

| Role | Responsibility | Example |
| --- | --- | --- |
| **Resource owner** | Entity authorized to grant access to resources per policy | Account/order owner |
| **OAuth client** | Initiates flow, obtains access tokens, calls resource server | Web app, BFF, mobile app |
| **Authorization server (AS)** | Evaluates grants, issues authorization codes/access tokens, enforces issuance policies | `https://login.example.com` |
| **Resource server (RS)** | Protects resources, accepts access tokens, enforces permission checks | `https://api.example.com/orders` |

**OIDC** adds an identity authentication layer:

- **OpenID Provider (OP):** an authorization server supporting OIDC and issuing **ID tokens** per the protocol.
- **Relying Party (RP):** an OIDC client relying on authentication results from the OP, validating the ID token and optionally establishing an app session.

In a deployment, the OP and AS may be the **same service**, and the RP and OAuth client may be the **same backend**. However, the **logical role of each token remains distinct**.

```mermaid
flowchart LR
    USER[User / resource owner] --> BROWSER[Browser]
    BROWSER <-->|Login and consent| OP[OP / Authorization server]
    RP[OIDC Relying Party / OAuth client] <-->|Authorization Code + PKCE| OP
    OP -->|ID token for RP; access token for API| RP
    BROWSER <-->|Application session cookie| RP
    RP -->|Access token, not ID token| API[Orders resource server]
    API -->|Owner / tenant / business policy| DATA[(Orders data)]
```

In the diagram, the OP → RP arrow depicts the **token response at the token endpoint**, not the OP sending ID tokens straight to the API. The browser may hold an application session while the backend keeps OAuth tokens server-side.

**Never confuse "OAuth roles" with business roles** such as `admin`, `order_viewer`, or `finance_manager`. An RP may act as an API client; a resource server must still enforce business permissions even after the OP successfully authenticates the user.

## 2. One-sentence summary of each token

| Credential | Intended for whom? | Used for what? | Sent as OAuth Bearer credential to resource API? |
| --- | --- | --- | --- |
| **OIDC ID token** | **OIDC client/RP**; `aud` must include client ID per OIDC | Verify identity authentication info/result from OP | **No** |
| **OAuth access token** | **Resource server** authorized by AS | Call API per audience, scope, and policy | **Yes**, per `token_type` and token profile |
| **OAuth refresh token** | **AS/token endpoint** | Obtain new access tokens per grant/policy | **No** |
| **Authorization code** | **OAuth client at token endpoint** | Exchange once for tokens, with PKCE/client authentication | **No** |
| **Application session cookie** | **Web app/BFF** that created the session | Maintain browser ↔ application session | **Never treat automatically as an OAuth access token** |

Remember:

- **ID token answers:** "Which **principal** did the OP authenticate for **which OIDC client**, in what context?"
- **Access token answers:** "What **resource access capability** did the AS grant for **which resource server** under the grant?"
- **Resource authorization answers:** "Is the current request allowed **on this specific data**?"

**Even holding a valid access token is not enough to read every order.** The resource server must still check scope, tenant, owner, and business rules.

## 3. What is an ID token and who must verify it?

Under **OpenID Connect Core 1.0**, an ID token is a security token holding claims about the **authentication event** and user, typically represented as a **JWT**. It is issued by the OP to the **OIDC client/Relying Party**, not to every HTTP API in the architecture.

An **illustrative payload** of an ID token:

```json
{
  "iss": "https://login.example.com",
  "sub": "user-42",
  "aud": "orders-web-client",
  "exp": 1795000900,
  "iat": 1795000000,
  "auth_time": 1794999700,
  "nonce": "n-0S6_WzA2Mj"
}
```

This is **only a decoded payload for learning**, not a verified JWT or usable credential. Timestamps are examples, not current time.

### 3.1. Meaning of typical claims

| Claim | Semantics in ID token | What must **not** be inferred |
| --- | --- | --- |
| `iss` | OP that issued the ID token | Every API under that issuer accepts this token |
| `sub` | Subject of the authentication session per OP | User has all permissions at Orders API |
| **`aud`** | OIDC client/RP meant to receive token, containing **client ID** | That this is the resource API's audience |
| `exp` | ID token acceptance expiry per OIDC | OAuth access token expires at the same instant |
| `iat` | Time ID token was issued | User just completed MFA at that exact time |
| `auth_time` | Time user authenticated when claim is supplied | An API scope was granted |
| `nonce` | Value binding ID token to authentication request when used | OAuth API is authorized because nonce matches |
| `acr`, `amr` | Authentication context/methods when supplied by OP | Automatically authorizes refunds or cross-tenant reads |

An ID token may also contain `name`, `email`, `email_verified`, `picture`, or custom claims per scope/profile and OP policy. **These identifying attributes do not turn the token into an access token** or grant API access permissions.

### 3.2. The RP checks the ID token, not Orders API

The OIDC client must validate the ID token per its flow/profile: issuer, audience containing client ID, signature/keys or equivalent protection, expiry, timestamps, `nonce` if sent, `azp` where applicable, and remaining OIDC requirements.

The RP can use the verified `sub` to link the user to a **local account** or establish an **application session**. When calling APIs afterward, it uses an **access token** or a purpose-built authorization mechanism, **never substituting the ID token for an access token**.

### 3.3. Why can an ID token exist without API scopes?

An ID token is issued for an **OIDC authentication result**; `scope=openid` marks the request as OIDC. A logged-in user does not imply the client was granted `orders.read` or `payments.refund`. Even if an ID token includes custom `roles`, claim semantics depend on the **OP/RP contract** and do not automatically become OAuth scopes at resource APIs.

## 4. What is an access token and who must verify it?

An **OAuth access token** is a credential issued by the AS so the client can **access protected resources** at the RS within grant boundaries. An access token may be:

- An **opaque string** unreadable by the RS, requiring **introspection** or trusted state from the AS.
- A **signed JWT access token (JWS)** whose signature and claims the RS verifies per an **access-token profile**.
- Another format agreed between AS and RS; clients **must never assume** every access token is a JWT.

An **illustrative JWT access token** payload:

```json
{
  "iss": "https://login.example.com",
  "sub": "user-42",
  "aud": "https://api.example.com/orders",
  "client_id": "orders-web-client",
  "scope": "orders.read",
  "iat": 1795000000,
  "nbf": 1795000000,
  "exp": 1795000600,
  "jti": "access-token-example-42"
}
```

**Decisive difference from an ID token:** the access token's `aud` targets the **Orders resource server**; scope `orders.read` is granted for the API to evaluate, and the RS must verify all conditions before allowing access.

### 4.1. Bearer is a presentation scheme, not a format

```http
GET /v1/orders/42 HTTP/1.1
Host: api.example.com
Authorization: Bearer <orders-access-token>
```

`Bearer` (RFC 6750) is a common HTTP authentication scheme for OAuth access tokens, **not synonymous with JWT**. Both JWT access tokens and opaque access tokens can use Bearer when the AS issues `token_type=Bearer`. **Not every JWT can be placed after `Bearer` to call an API.**

### 4.2. An access token is not final permission on every object

An access token with `scope=orders.read` issued for Orders API **does not automatically allow reading every order**. The API must verify:

- Token matches **issuer, type/profile, audience, lifetime, scope, and status**.
- Subject/actor actually holds permissions for the specific **tenant, account, and order ID**.
- Execution-time constraints, order state, limits, or business restrictions.
- Sender binding and revocation/session state if required by the threat model.

**OIDC is the authentication layer; OAuth access tokens are the authorization input; the resource server enforces authorization on the specific request.**

## 5. ID tokens and access tokens can look nearly identical

This is the root cause of **cross-JWT confusion** or **token substitution**.

Both tokens can simultaneously:

- Be issued by the **same OP/AS**.
- Share identical `iss` and `sub`.
- Share close `iat` and `exp`.
- Carry **valid JWS signatures under the same JWKS/public key**.
- Have `header.payload.signature` format and identical `alg=RS256`.

Yet they still have **different recipients and purposes**:

| Property | Web login ID token | Access token to call Orders |
| --- | --- | --- |
| Intended for | OIDC client `orders-web-client` | RS `https://api.example.com/orders` |
| Purpose | Verify authentication event | Permission to access Orders API |
| Typical `aud` | `orders-web-client` | `https://api.example.com/orders` |
| Scope/API permissions | Not the purpose of an ID token | AS-issued/RS-checked `orders.read` |
| Validation profile | OIDC Core (RP) | OAuth access token profile (RS) |
| HTTP `Authorization: Bearer` to Orders | **Wrong** | **Right** if Bearer token and valid |

If Orders API asks only "Does this JWT have a valid signature?" and reads `sub` to serve data, the API **confused credential types**. A signature guarantees origin and integrity within a **defined profile**, never widening the intended recipient.

## 6. Authorization Code + PKCE + OIDC: where do the tokens go?

Example web app/BFF requests:

```text
response_type = code
client_id = orders-web-client
scope = openid profile orders.read
redirect_uri = https://shop.example.com/oauth/callback
state = random-browser-transaction
nonce = random-oidc-nonce
code_challenge_method = S256
code_challenge = base64url-sha256(code_verifier)
resource = https://api.example.com/orders   # When AS supports RFC 8707
```

The client directs the user via browser to the OP/AS. Upon user authentication/consent, the AS returns an **authorization code** via callback; the client verifies `state` and issuer/redirect context, then exchanges the code using PKCE `code_verifier` plus client authentication if confidential.

```mermaid
sequenceDiagram
    participant U as User / browser
    participant RP as OIDC client / BFF
    participant OP as OP / Authorization server
    participant API as Orders resource API
    RP->>RP: Generate state + PKCE verifier + OIDC nonce
    RP-->>U: Redirect authorization request
    U->>OP: Authorization Code + openid + orders.read
    OP->>U: Authenticate user, process consent/policy
    OP-->>U: Redirect code + state
    U->>RP: OAuth callback
    RP->>RP: Check state, issuer, and transaction
    RP->>OP: POST /token with code + PKCE verifier + client auth if needed
    OP-->>RP: ID token for RP, access token for Orders (+ refresh token if granted)
    RP->>RP: Verify ID token (iss, aud=client_id, signature, nonce, exp)
    RP->>RP: Create app session, store access token securely
    U->>RP: Send session cookie when viewing Orders
    RP->>API: Authorization Bearer access_token (never id_token)
    API->>API: Verify access token, aud=Orders, scope, owner/tenant
    API-->>RP: Authorized data
```

**Key point:** The token endpoint can return **both the ID token and access token in the same JSON response**. Appearing in the same response **does not make them interchangeable**.

### 6.1. Illustrative token response

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<opaque-or-jwt-access-token-for-orders-api>",
  "id_token": "<signed-oidc-id-token-for-orders-web-client>",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "openid profile orders.read",
  "refresh_token": "<optional-refresh-token>"
}
```

**Pick the right credential**:

- `id_token` → **OIDC client** checks authentication and establishes/maintains login context.
- `access_token` → **Orders API** per audience, scope, and token usage scheme.
- `refresh_token` if present → **AS/token endpoint** to obtain new access tokens; never sent to APIs.

The example scopes include `openid` for OIDC. Business scopes like `orders.read` are illustrative names; AS and RS must define them consistently.

### 6.2. Authorization Code flow must not become "API login via ID token"

Being able to create a local session from an ID token **does not allow a backend to skip access-token issuance** and forward the ID token to APIs. Even if a frontend uses only a web app session and the backend calls APIs, the backend still needs a **valid API authorization credential** (typically an OAuth access token meant for that API).

## 7. Wrong request vs right request: at the HTTP level

### 7.1. Wrong: sending the ID token after Bearer

```http
GET /v1/orders/42 HTTP/1.1
Host: api.example.com
Authorization: Bearer <id-token-aud-orders-web-client>
```

The ID token belongs to the **OIDC client audience**, not Orders API. The OAuth resource server **must reject it**. Never extract `sub` from an ID token and open access just because its signature is valid for **another purpose**.

### 7.2. Right: sending an access token intended for the API

```http
GET /v1/orders/42 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token-aud-orders-api>
```

The RS then checks `issuer`, token type, signature/`active`, `audience`, `expiry`, `scope=orders.read`, and owner/tenant of Order 42.

### 7.3. Wrong: sending an ID token in JSON body to "replace auth"

```http
POST /v1/orders/query HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"idToken":"<oidc-id-token>","orderId":"42"}
```

Moving an ID token from `Authorization` into the body **does not change its purpose**. Bodies can be logged or traverse multiple services; if the API accepts ID tokens as OAuth credentials, the token substitution vulnerability remains.

### 7.4. Wrong: calling APIs with `refresh_token` or `code`

Refresh tokens belong at the AS/token endpoint. Authorization codes are exchanged once for tokens at the AS/token endpoint under flow rules. **Neither is an access token** for resource APIs.

## 8. Why must ID tokens still be rejected even with a valid signature?

A system accepting JWTs properly must check **three distinct layers**:

1. **Cryptographic validity:** signature/JWE uses trusted algorithms/keys; token is untampered.
2. **Protocol validity:** token has the **right issuer, intended recipient, token type/profile, timestamps, and claims** for the protocol/purpose.
3. **Resource authorization:** client/subject is authorized to execute the specific action on the resource?

Checking only layer 1 is **insufficient**.

```mermaid
flowchart TD
    T[JWT arrives at Orders API] --> S{Trusted signature/key?}
    S -->|No| DENY[Reject]
    S -->|Yes| P{Right access-token type and issuer?}
    P -->|No - e.g. ID token| DENY
    P -->|Yes| A{Audience is Orders API and unexpired?}
    A -->|No| DENY
    A -->|Yes| SC{Scope and claims valid?}
    SC -->|No| DENY
    SC -->|Yes| OBJ{Authorized for this order/tenant?}
    OBJ -->|No| DENY
    OBJ -->|Yes| OK[Allow request]
```

### 8.1. Token substitution and cross-JWT confusion

If an API accepts **any JWT from issuer X** and derives user identity from `sub`, an attacker can:

- Take an **ID token meant for an OAuth client** and present it to the API as an access token.
- Use a JWT meant for another API if audience checks are missing.
- Abuse custom JWTs signed by the same issuer for password resets, email verification, or internal sessions.

RFC 8725 (JWT Best Current Practices) recommends **separate validation rules for distinct JWT types**, including token type, audience, issuer, and profile-specific claims/keys. There is no rule saying "signed by the OP ⇒ any JWT is an OAuth access token".

### 8.2. `typ` and the access-token JWT profile

**RFC 9068** standardizes a JWT profile for OAuth access tokens and uses the JOSE `typ` header like `at+jwt` (or `application/at+jwt` per spec) to distinguish them from other JWTs. RSs adhering to this profile must validate token type and mandatory claims.

Example **JWT access token header**:

```json
{
  "alg": "RS256",
  "kid": "signing-key-2026",
  "typ": "at+jwt"
}
```

Meanwhile, an **ID token** may carry `typ=JWT` or omit `typ`, depending on profile. **Lacking `at+jwt` does not automatically prove a token is an ID token**, because many ecosystems use access-token profiles other than RFC 9068. What matters is **configuring the RS to accept only the exact access-token profile your AS actually issues**, with an explicit validation policy.

**`typ` never replaces `aud`, signature, or scope.** A string claiming `typ=at+jwt` in an unverified header **is insufficient for authorization**.

## 9. Audience: the boundary separating ID tokens from access tokens

In OIDC, **`aud` of an ID token must contain the Relying Party's `client_id`**. In RFC 9068 JWT access tokens, **`aud` identifies the intended resource server**. The same issuer can mint two tokens with different audiences:

```text
ID token:
    iss = https://login.example.com
    aud = orders-web-client
    sub = user-42

Access token:
    iss = https://login.example.com
    aud = https://api.example.com/orders
    sub = user-42
    scope = orders.read
```

**Orders API must not treat a client ID as a resource audience** just because client and API belong to the same organization. It must know its own **resource identifier** from AS/RS configuration.

### 9.1. What if the two audiences share the same name?

A misconfigured system might set **client_id equal to the resource server identifier** or share one audience across RP and API. Then **audience checking alone will not stop token confusion**.

To mitigate this risk:

- Keep **client IDs and resource/API identifiers distinct**.
- Enforce an **explicit access-token profile**, such as RFC 9068 with `typ=at+jwt` when supported by the ecosystem.
- Check mandatory access-token profile claims, issuer, and token use/type per trust contract.
- Never use a single generic JWT verifier skipping token classification.
- When an issuer serves multiple token purposes, consider **separating keys or validation key sets per purpose** if architecture permits.

**Right audience is necessary, not automatically sufficient.**

### 9.2. An ID token may have multiple audiences

Under OIDC, `aud` can contain multiple values and `azp` (*authorized party*) may require checking per OIDC rules. The **OIDC RP** must run matching profile validation. A resource server **must never reason "the API's name is in this ID token's `aud` array so I can treat it as an access token"**. The token must still satisfy the **access-token type/profile and grant**.

### 9.3. Resource Indicators to limit token misuse

When the AS supports RFC 8707, clients can specify `resource` to request an access token scoped to a particular API:

```text
resource = https://api.example.com/orders
scope = orders.read
```

The AS checks registration and scopes/resources, issuing tokens per policy. **A resource indicator is not another name for ID token audience**; the RP still needs `aud=client_id` to validate its ID token separately.

## 10. Scope: OAuth permissions must not be guessed from ID tokens

An API requiring `orders.read` must check **granted scopes in the OAuth access token** or trusted AS metadata. Never take a custom `roles`, `groups`, `email`, or `scope` claim inside an ID token and treat it as an **OAuth permission** for Orders API.

| Data | Proper usage source | Additional conditions |
| --- | --- | --- |
| `scope=orders.read` in verified access token | Orders RS uses for operation-level authorization | Right audience and owner/tenant |
| `roles=manager` in ID token | RP may use per contract for UX/local session | Not an OAuth API permission by itself |
| `sub=user-42` in ID token | RP links identity from OP | Does not prove permission on order 9001 |
| `email`, `email_verified` | RP processes identity/verification info per OIDC | Not an authorization grant by itself |
| `client_id` in verified access token | RS knows which client received token per profile | Does not replace user/workload permissions |

### 10.1. Distinguish requested vs granted scopes

Client requests `openid profile orders.read orders.cancel`. AS grants only `openid profile orders.read`. Under RFC 6749 §5.1, when granted scopes differ from requested scopes, the token response must list the granted scopes. **Never keep the requested list in the frontend and fool the API into thinking `orders.cancel` was granted.**

### 10.2. OIDC scopes do not equal API scopes

`openid` requests OIDC; `profile` and `email` relate to OIDC standard claims/UserInfo. They **do not equal** `orders.read`, `billing.refunds.create`, or `inventory.write`. Nor does a UserInfo-endpoint access token automatically carry audience/permissions to call Orders API.

### 10.3. Object-level authorization remains mandatory

A valid token with `scope=orders.read` requesting `GET /orders/9001` belonging to another tenant must still be blocked. This defends against **Broken Object Level Authorization (BOLA/IDOR)**, which can never be outsourced entirely to an ID token or login screen.

## 11. How does the Relying Party validate an ID token?

Because an RS rejects ID tokens as OAuth credentials does not mean **the RP trusts ID tokens blindly**. The OIDC client must perform protocol- and flow-specific validation.

Abbreviated checklist:

1. **`iss`** matches the selected/trusted OP and token arrived via a valid flow.
2. **`aud`** includes the **`client_id` of this OIDC client**; if multi-audience, handle `azp` per rules.
3. **Signature/algorithm/JWKS** verified via configured keys/algs, barring valid profile-specific protection rules. Never trust `alg`/`jku` from unverified JWTs.
4. **`exp`, `iat`**, and timestamps/clock skew per OIDC rules.
5. **`nonce`** matches authentication transaction if client sent nonce.
6. **`auth_time`**, `acr`, `amr`, and `max_age`/`acr_values` handled when policy requires.
7. **Account linking** relies on OP issuer and stable subject semantics, never self-asserted email alone.
8. Avoid turning login success into blanket API permissions.

### 11.1. Distinguishing `nonce`, `state`, and PKCE

| Mechanism | Where checked | Goal |
| --- | --- | --- |
| OAuth `state` | Client upon receiving authorization callback | Binds browser/authorization transaction, prevents CSRF |
| PKCE `code_verifier` | AS/token endpoint | Binds code to initiating client, mitigates code interception/injection |
| OIDC `nonce` | RP when verifying ID token | Binds ID token to authentication request |
| ID token `aud` | RP | Confirms OP issued ID token for the **OIDC client** |
| Access token `aud` | Resource server | Confirms AS issued access token for the **target API** |

**Never use a valid `nonce` to justify Orders API accepting an ID token.** Each mechanism guards **a different boundary**.

### 11.2. An ID token's `auth_time` does not mean a fresh AT proves fresh MFA

The ID token reports the OP's authentication event; if the client needs step-up, it must verify assurance/`auth_time` per the **OIDC contract and policy**. `iat` on a fresh access token is not when the user last completed MFA, and the RP must never pass an unverified MFA claim in an access-control header for the RS to trust.

## 12. How does a resource server validate a JWT access token?

The RS must maintain a **dedicated access-token validator** per registered issuer and profile. For signed JWT access tokens:

1. **Accept only configured access-token profiles** — e.g., RFC 9068 header `typ=at+jwt` or `application/at+jwt`; reject ID tokens.
2. **Verify signature** with issuer-trusted keys, algorithm allowlist, and matching key type; disallow `alg=none` when signing is required.
3. **Verify `iss`** matches AS/trust config exactly; never take an unfamiliar issuer from the payload and download its JWKS.
4. **Verify `aud`** includes the identifier of **this specific API**, not just any client ID/hostname.
5. **Verify timestamps** `exp`, `nbf`, `iat` per profile; JWT NumericDates are seconds with bounded clock skew.
6. **Verify claims/types** per token profile: `sub`, `client_id`, scope/permissions, and profile-mandated fields.
7. **Verify scope** for the exact operation, matching exact scope-tokens rather than substrings.
8. **Verify owner, tenant, object, and live policy**; a valid token never grants access to every record.
9. **Verify extra state** such as denylists, session/account status, and DPoP/mTLS bindings if required by the threat model.

### 12.1. Safe public key selection

When an AS publishes JWKS:

- `kid` only filters keys inside **that trusted issuer's JWKS set**.
- Never fetch `jku`/`x5u` or file paths taken from unverified tokens.
- Never share symmetric secrets or trust configs across unrelated issuers.
- Maintain JWKS caching/key rotation and signing-key compromise procedures.

**No step in this list permits falling back to "validate as an ID token" if access-token validation fails.**

### 12.2. A JWT with `scope` can still be the wrong token

An OP-issued ID token might carry **custom `scope` or `roles`** in a provider-specific setup. The API may read `scope` only **after confirming the right token type/issuer/audience/profile**, never checking permissions first and reasoning backward "it has scope so it must be an access token".

## 13. How does a resource server validate an opaque access token?

Some systems issue **opaque tokens** rather than JWT access tokens for APIs. An RS cannot "decode claims" from an opaque string; it uses **OAuth 2.0 Token Introspection (RFC 7662)** or a trusted lookup at the AS.

```mermaid
sequenceDiagram
    participant C as OAuth client / BFF
    participant RS as Orders API
    participant AS as Authorization server
    C->>RS: Authorization Bearer opaque_access_token
    RS->>AS: Introspection over HTTPS with RS authentication
    AS-->>RS: active, client_id, sub, scope, aud if provided
    RS->>RS: Check active + resource binding + scope + business policy
    RS-->>C: 200 if allowed; else 401/403/404
```

**Illustrative response under a specific AS contract**:

```json
{
  "active": true,
  "iss": "https://login.example.com",
  "sub": "user-42",
  "client_id": "orders-web-client",
  "aud": "https://api.example.com/orders",
  "scope": "orders.read",
  "exp": 1795000600
}
```

The RS must verify `active` is actually **boolean true**, the introspection response came from the trusted AS, client/RS authorization holds, scope suffices, and **the token targets Orders**. **RFC 7662 does not mandate `aud` in every response**; if the AS omits audience, there must be **reliable AS-guaranteed resource binding**. Never assume `active=true` ⇒ any API accepts it.

### 13.1. Opaque tokens do not make ID tokens usable instead

Signed JWT ID tokens and opaque access tokens look different; an API must never "relax policy" such that **JWTs use ID-token auth while opaque tokens use introspection** just because both came from the login system. The RS accepts only **configured-profile access tokens**.

### 13.2. Introspection timeouts and failing closed

If the AS times out, the RS lacks proof the token remains active per policy. **Fail closed**: deny access to sensitive data; respond **503/5xx** for infrastructure errors, or use a **policy-bounded unexpired introspection cache**. Never substitute an ID token for an opaque access token during an AS outage.

## 14. Java-style pseudocode: configuring an API to accept access tokens only

The sample below stresses **check order** rather than binding to a specific framework version:

```java
// PSEUDOCODE: not built-in Spring Security APIs.
HttpResponse getOrder(HttpRequest request, String orderId) {
    RawBearerCredential raw = bearerParser.parseStrictly(request);
    if (!raw.isPresentAndWellFormed()) {
        return unauthorizedBearerChallenge();
    }

    // Accept ONLY ACCESS TOKENS matching RS configuration.
    VerifiedAccessToken access = accessTokenVerifier.verify(
        raw.value(),
        TrustedIssuer.of("https://login.example.com"),
        ExpectedAudience.of("https://api.example.com/orders"),
        AccessTokenProfile.configuredBySecurityTeam()
    );

    if (!access.isAccepted()) {
        // ID token, wrong aud/type, expired, bad signature...
        return unauthorizedInvalidToken();
    }

    if (!access.scopeTokens().contains("orders.read")) {
        return forbiddenInsufficientScope("orders.read");
    }

    Order order = orderRepository.findById(orderId);
    if (order == null) {
        return notFound();
    }

    // Valid token is insufficient: RS enforces live owner/tenant policy.
    if (!orderPolicy.canRead(
            access.verifiedIssuer(),
            access.verifiedSubject(),
            access.verifiedClientId(),
            order.tenantId(),
            order)) {
        return forbiddenOrNotFoundAccordingToDisclosurePolicy();
    }

    return ok(orderPolicy.allowedView(order, access));
}
```

**This is pseudocode**; the classes above are illustrative only. With Spring Security or other frameworks, configure **resource-server OAuth2 JWT/opaque validation** enforcing **issuer, expected audience, token type/profile, signature/introspection**, and endpoint/data policies. **Never use a generic JWT decoder that ignores intended use and treats all claims as permissions.**

### 14.1. Error classification must be clear

| Error | How to handle? |
| --- | --- |
| Client sends ID token to Orders API | **401 invalid_token** per Bearer error policy |
| Client sends expired/bad-signature access token | **401 invalid_token** |
| Client sends access token meant for Billing | **401 invalid_token** due to wrong audience |
| Valid access token lacking `orders.read` | **403 insufficient_scope** where appropriate |
| Valid token/scope yet order belongs to another tenant | **403 or 404**, without leaking data |
| AS introspection unavailable | Fail closed, e.g., **503** rather than falsely authenticating |

Never return token claim details, signing keys, or confidential internals in HTTP error responses.

## 15. Browser + BFF: keeping ID tokens and access tokens on the right side

**Backend for Frontend (BFF)** is a common pattern when a web app has a trusted backend receiving the OIDC token response:

1. Browser initiates login through the BFF.
2. BFF runs Authorization Code + PKCE, storing transaction `state`/`nonce`.
3. BFF exchanges code with the AS and **validates the ID token for the BFF/RP itself**.
4. BFF creates an application session and sets a protected session cookie.
5. BFF stores access/refresh tokens in a server-side store per threat model.
6. Browser calls BFF endpoints using the session cookie.
7. BFF calls resource APIs using an **access token with the right audience**.

```mermaid
flowchart LR
    BR[Browser] -->|Session cookie| BFF[BFF / OIDC client]
    BFF -->|ID token: verify locally for login| AUTHN[RP session establishment]
    BFF -->|Access token: Bearer| ORDERS[Orders resource API]
    ORDERS -->|Check scope/tenant| DB[(Orders data)]
```

**Never send `id_token` in `Authorization` from the BFF to Orders API.** Do not push the ID token to the browser just for the browser to forward it back to the backend; that increases token exposure unnecessarily.

### 15.1. Session cookies are not access tokens

Browser ↔ BFF communication can authenticate via `HttpOnly`/`Secure`/`SameSite` cookies per design. Because cookies are ambient credentials, the BFF must defend against CSRF, XSS, session fixation, session expiry, and handle logout.

**`HttpOnly` does not stop XSS from triggering requests on the user's behalf**; it only prevents scripts from reading the raw cookie value. The BFF must still enforce user/session authorization on endpoints and downstream APIs.

### 15.2. Internal APIs behind a BFF

If BFF and Orders are deployed within one service, an internal call may use **separate session authorization** rather than OAuth Bearer. That is an **explicitly designed alternative security mechanism**. Never stick an ID token behind `Bearer` and pretend it is an access token simply because both pieces live in one app.

## 16. SPAs or native apps: obtaining the right access token for APIs

An **SPA** or **mobile native app** using Authorization Code + PKCE may receive both an ID token and an access token, subject to OIDC client/OP support. Proper division of labor:

- **ID token:** verifies login result and manages client user identity/session per OIDC.
- **Access token:** calls APIs per granted scopes, audience, and token type.
- **Refresh token:** if issued by AS, stored per policy, rotation/sender constraints, and sent only to the token endpoint.

**CORS and redirects do not authorize APIs.** A browser may permit cross-origin `fetch` via CORS, yet the RS still validates the access token. A native app may receive the right deep-link callback, yet if it grabs `id_token` to call an API, the request is still wrong.

### 16.1. Never use `id_token` as an API token fallback

A real-world bug:

```javascript
// WRONG: id_token is not an OAuth access token for Orders API.
const idToken = oidcSession.id_token;
await fetch("https://api.example.com/orders", {
  headers: { Authorization: "Bearer " + idToken }
});
```

Instead:

```javascript
// CONCEPTUALLY RIGHT; SDK/API names are hypothetical, not complete code.
const accessToken = await oauthClient.getAccessTokenFor({
  resource: "https://api.example.com/orders",
  scopes: ["orders.read"]
});

await fetch("https://api.example.com/orders", {
  headers: { Authorization: "Bearer " + accessToken }
});
```

The second snippet illustrates **picking the credential for the right purpose**. The SDK must target a trusted AS, handle granted scopes, expiry, token endpoint, and exact token usage scheme; `resource` parameters depend on provider support. Never hardcode hypothetical SDK method names into production.

### 16.2. Token storage depends on threat model

| Client type | ID token | Access token | Refresh token if issued |
| --- | --- | --- | --- |
| SPA | Kept per session/SDK, minimizing PII exposure | Memory/BFF or XSS-evaluated storage | Rotation/sender-constraining per policy, avoid long-lived plaintext |
| Native mobile | App session/secure runtime | Memory or platform-protected storage | Keychain/Keystore-backed storage where available |
| BFF confidential client | Verified by RP, context kept server-side | Server-side token store, client-specific | Server-side encrypted store/KMS/secret manager |
| Personal CLI | Session info if using OIDC | Memory/OS credential context | OS credential manager/secure store |

**No storage mechanism saves an API accepting the wrong token type.** Equally, enforcing the right token type does not save a stolen, unexpired access token.

## 17. The UserInfo endpoint also uses an access token

In OIDC, a client can call the **UserInfo endpoint** to fetch user claims per granted scopes and OP contract. The protocol uses an **access token** issued for UserInfo, **never treating the ID token as the default Bearer credential**.

```http
GET /userinfo HTTP/1.1
Host: login.example.com
Authorization: Bearer <access-token-accepted-by-userinfo>
```

This highlights a commonly blurred boundary:

- The ID token **asserts the authentication result for the RP**.
- The UserInfo endpoint is a **protected resource** accepting OIDC access tokens.
- Orders API is a **different resource server**, needing an access token intended for Orders.

**An access token valid at UserInfo is not automatically valid for Orders API.** If tokens are audience-restricted, the RS must enforce exact intended audience or trusted resource binding.

## 18. API gateways, service meshes, and identity headers

Many architectures validate JWTs at an **API gateway** before forwarding to microservices. If the gateway checks only "issuer X signed this token", it can mistakenly accept a web client's ID token and forward that identity to APIs.

```mermaid
flowchart LR
    B[Browser / mobile] -->|Valid access token| G[API gateway]
    G -->|Verified identity context| O[Orders service]
    G -->|Verified identity context| P[Payments service]
    O -->|Object/tenant policy| OD[(Orders data)]
    P -->|Object/tenant policy| PD[(Payments data)]
```

**A gateway does not absolve the resource server of responsibility.** An RS can be split across gateway + backend policies, yet the full chain must guarantee:

1. Gateway **accepts only configured access-token profiles**, never accepting ID tokens just for valid signatures.
2. Gateway validates **issuer, target API audience, expiry, and scopes** as appropriate.
3. Backend enforces **tenant/owner/object policies** not derivable from the token alone.
4. Gateway strips/overwrites any **trusted identity headers sent by external clients**.
5. Backend cannot be reached directly from untrusted networks, or authenticates the gateway/upstream via mTLS/workload identity/equivalent.
6. Validation results for API A are never reused as proof of permission for API B.

### 18.1. Risk of `X-Verified-Subject`

A gateway implementation might forward:

```http
X-Verified-Issuer: https://login.example.com
X-Verified-Subject: user-42
X-Verified-Client: orders-web-client
X-Verified-Scope: orders.read
```

These **are not standardized OAuth headers**; they are an **illustrative internal contract**. If Orders service can be called directly with `X-Verified-Subject: admin`, or the gateway **fails to strip forged incoming headers** before injecting verified values, attackers bypass the security layer.

Gateways should propagate **verified access-token context**, not unverified ID token claims. Internal infrastructure must also protect identity context integrity across every hop.

### 18.2. Shared JWKS is not shared permission

Orders, Billing, and UserInfo may all trust one OP/AS and load the same JWKS. That only lets them **verify signatures on tokens issued by that issuer**; it does not permit:

- Orders accepting the RP's ID token.
- Billing accepting Orders' access token.
- Any API skipping scope/tenant checks because the gateway inspected `sub`.

Each RS needs its own **accepted audience/token profile/permission policy**.

## 19. Microservice calling another API: never forward ID tokens or wrong-audience access tokens

Suppose the BFF receives access token `aud=orders-api`, and then Orders API needs data from Billing API.

**Wrong:** Orders takes the incoming token or the web app's ID token and forwards it straight to Billing, ignoring audience.

**Right:** for downstream calls, pick a mechanism supported by the AS/architecture:

- **Token Exchange / on-behalf-of (RFC 8693)** when user/delegation context must be preserved and AS supports it.
- **Client Credentials** if the task belongs solely to the workload's own authority, not impersonating a user.
- **Dedicated service-to-service contracts** with equivalent authentication/authorization thoroughly evaluated.

```mermaid
sequenceDiagram
    participant RP as Web BFF
    participant O as Orders API
    participant AS as Authorization server
    participant B as Billing API
    RP->>O: AT aud=Orders, scope=orders.read
    O->>O: Verify access token + order policy
    O->>AS: Token exchange or workload grant per policy
    AS-->>O: New AT aud=Billing, narrow scope
    O->>B: Bearer AT intended for Billing
    B->>B: Verify token type, aud, scope, actor/tenant
    B-->>O: Authorized data/action
```

**Token exchange does not automatically narrow permissions on the new token**; the AS must verify source token, actor, target resource, and policy. A highly privileged backend can become a **confused deputy** if it uses its own authority to serve unauthorized callers.

### 19.1. `sub` in an access token is not always a user

An access token from a Client Credentials grant may carry a `sub` representing the **OAuth client/workload** per token profile. Never assume every `sub` is an ID token subject or a recently logged-in user.

To protect resources properly, the RS must understand the verified token's **grant/profile/actor semantics** before applying user-level or service-level authorization.

## 20. Does an API ever use an ID token?

What must specifically be avoided is **using an OIDC ID token in place of an OAuth access token to access a resource API**. In other protocols, a component might accept a **JWT assertion** as a dedicated authentication input, or an OP might accept `id_token_hint` in a standardized OIDC flow. Yet that is **not the same mechanism** as `Authorization: Bearer <oauth-access-token>` on an OAuth resource server.

Illustrative comparison:

| Context | What role does the ID token play? | Equivalent to an API access token? |
| --- | --- | --- |
| OIDC Relying Party handling authentication response | RP validates and creates local session | **No** |
| RP displaying name/avatar from verified claims | Uses identity info per policy | **No** |
| OIDC logout with `id_token_hint` where supported/required | Hints session/identity to OP at a specialized endpoint | **No** |
| API accepting a JWT assertion under a **custom designed protocol** | Needs a distinct security contract and proper validation | **Not an OAuth access token by default** |
| Orders API OAuth receiving `Authorization: Bearer <id_token>` | Must reject | **No** |

**Never carve out an exception "accept ID tokens if from the same issuer".** If a service genuinely needs to accept another assertion type, isolate its endpoint, trust model, issuer/audience, token type, replay defenses, and auditing into an **explicit protocol**, rather than quietly loosening OAuth API policies.

## 21. ID token exposure: why is it still a security incident?

Not being an access token **does not make an ID token safe to publish**. It can carry identity details, login timestamps, and user claims. If stolen, an attacker can:

- Read **PII** such as email/name from issued claims.
- Trigger **token substitution** on misconfigured APIs accepting ID tokens.
- Use login/claim data for identity correlation, phishing, or privacy violations.
- Abuse apps creating sessions from ID tokens without state/nonce/audience/replay protection.

Consequently, clients and backends must never:

- Put ID tokens in URL queries, analytics, or browser logs.
- Send ID tokens to other APIs "just to conveniently know who the user is".
- Write raw `Authorization` headers/token responses to logs or traces.
- Treat ID tokens as indefinitely reusable proofs merely because their signatures remain valid.

### 21.1. Token theft/replay on misconfigured APIs

Suppose an attacker steals a user's ID token via XSS, a browser extension, or logs. If an API uses a rule `anyJwtSignedByOP ⇒ allow`, the attacker can call the API using the ID token. **Enforcing token types** closes that path, yet **does not eliminate XSS/credential theft** and does not protect stolen access tokens.

### 21.2. Do not use the ID token as a "user profile API payload"

When a backend needs the current user, it should use a **verified session context** or access-token claims the backend is contractually authorized to read. Passing raw ID tokens across microservices unnecessarily exposes extra claims—violating **data minimization**.

If an API needs additional user info, design a **minimal identity context**, look up users by authenticated subject, or use user-delegated access to the right profile source, rather than broadcasting the RP's JWT everywhere.

## 22. Bearer theft, DPoP, and mTLS do not fix wrong token types

With a **Bearer access token**, anyone holding the token string can present it absent sender constraints. DPoP (RFC 9449) or mTLS certificate-bound access tokens (RFC 8705) curb attackers replaying stolen token copies from other environments.

| Mechanism | Extra checks at RS | Permits ID token instead of access token? |
| --- | --- | --- |
| Bearer access token | Issuer, audience, token type, lifetime, scope, and object policy | **No** |
| DPoP-bound access token | DPoP proof signature, `htm`, `htu`, `iat`, `jti`, `ath`, key binding, and nonce/replay per profile | **No** |
| mTLS certificate-bound access token | Certificate/TLS channel verification and token binding | **No** |

When tokens are issued sender-constrained, the RS must validate the **exact proof/certificate binding**, never downgrading to plain Bearer when proof is missing. Still, **proving key possession** never turns a wrong-purpose token into API access permission.

### 22.1. Limits of sender-constraining

If an attacker achieves RCE on the legitimate client, they can ask the runtime to sign DPoP proofs or use the active mTLS channel. **Minimal scopes, narrow audiences, data policies, runtime isolation, and token revocation** remain vital.

### 22.2. `jti` does not stop replay by itself

The `jti` claim identifies a JWT, yet having `jti` on an access token does not automatically block multiple valid requests sharing one bearer token. If sender constraining or strict replay protection is needed in a specific scenario, the RS must enforce proof/state checks accordingly; for multi-use bearer access tokens, you cannot simply reject every second occurrence of a `jti`.

## 23. Lifecycles: ID token expiry, access token expiry, and refresh tokens

**The three token types do not necessarily live and expire together.**

| Event | ID token | Access token | Refresh token (if issued) |
| --- | --- | --- | --- |
| OP just authenticated user | Issued per OIDC flow | Issued by AS per grant/policy | May or may not be issued |
| ID token hits `exp` | RP stops re-validating old token as currently valid | May still remain valid independently | May still remain valid independently |
| Access token expires | Never use ID token to "substitute" | Client needs a new token or reauthorization | Usable at token endpoint if grant permits |
| User logs out of app | Clear/close local session per policy | Already-issued tokens may stay valid until `exp` at offline RSs | Should revoke/unlink per policy |
| AS revokes refresh token | Does not alter past ID token outcomes | Self-contained JWT AT may remain valid until `exp` | Cannot mint new ATs |
| User loses tenant access | Old ID token may hold stale claims | RS must enforce live permissions per business needs | Grant/policy may be updated/revoked |

### 23.1. Never use ID token as an access-token fallback

A common anti-pattern:

```text
if access_token expired:
    call Orders API using id_token     # WRONG
```

Instead, the OAuth client uses the refresh grant if issued and valid, or triggers a fresh authorization flow. Absent valid credentials, **return an unauthorized/expired-session state**, never switching to a token built for another purpose.

### 23.2. Logout does not automatically revoke offline JWT access tokens

An RS verifying JWTs offline can keep accepting tokens until `exp` even after the RP clears its session, unless state checks/denylists exist. Design appropriate TTLs, revocation latency budgets, live policies, and security incident plans.

### 23.3. Refresh tokens are not for RSs

Refresh tokens belong to the AS/token endpoint and often maintain longer-lived access. Clients must secure storage, enforce rotation/sender constraints per client type and OAuth Security BCP, and never put refresh tokens in API `Authorization` headers.

## 24. HTTP errors: 401, 403, and client-side handling

When a client sends an **ID token instead of an access token**, Orders API should treat the credential as **invalid for the API**, typically returning:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Avoid telling clients "this is user X's ID token" in external errors, as that leaks details. Audit logs can safely record an **internal reason code** like `wrong_token_type` after safe handling.

If the token **has the right type/audience/issuer** yet lacks scope `orders.cancel`:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.cancel"
Cache-Control: no-store
```

With a valid token and sufficient scope yet **no permission on order 42**, return **403** or **404** per policy avoiding resource existence disclosure.

### 24.1. How should the client fix a 401?

1. Identify **which field from the token response is being sent**: `id_token` or `access_token`?
2. If sending the ID token, **fix token selection logic**, never asking the RP to "re-sign the ID token".
3. If sending the access token, confirm **right resource/audience** was requested, token is unexpired, and token type/usage scheme and issuer match.
4. Refresh/re-authorize only when grant permits; bound retries to avoid infinite loops.
5. Never paste raw tokens, refresh tokens, or ID tokens into issue trackers/logs.

### 24.2. How should the client fix a 403?

For `insufficient_scope`, verify requested vs granted scopes, client registration, consent/step-up requirements, and required scopes. For object-policy denials, check **current tenant/owner/role**, never assuming requesting a broader scope solves it.

**Never enable "skip audience validation" or "allow id_token" just to make 401 errors disappear.**

## 25. Troubleshooting: why does an API reject a validly verified JWT?

A JWT with a valid signature can still serve the wrong purpose. Verify step-by-step **without printing credentials to logs**:

1. **Which source token?** `access_token` or `id_token` from the token response? Did you read the right property on the OAuth client SDK?
2. **Which token profile?** RFC 9068 JWT access token, provider-specific JWT access token, or opaque access token?
3. **Which issuer?** Does the API trust that issuer for **OAuth resource access**, or only the RP trusts it as an OP for authentication?
4. **Which audience?** Does the AT have Orders API's `aud`? Does the ID token have `aud=client_id`?
5. **Which type header/claims?** Does the RS enforce `at+jwt` if required by profile, or a contracted vendor token-use claim?
6. **Which signature/key?** Are trusted JWKS and algorithm allowlists aligned? Never fetch keys from token-supplied URLs.
7. **Expiry/status?** `exp`, `nbf`, clock skew, introspection `active`, revocation policy?
8. **Which scopes were actually granted?** Is `orders.read` present in verified AT metadata?
9. **Does the user/workload have data permissions?** Tenant, owner, business state, field-level restrictions?
10. **Did a gateway alter credentials?** Authorization header forwarding, token relay, spoofed identity headers, and service-to-service audiences?

### 25.1. Safe logging to distinguish `wrong-token-type`

Log: request correlation ID, resolved trusted issuer identifier, token **profile validation result**, expected audience (never raw tokens), endpoint, policy outcome, error category, and latency. **Never log raw JWTs, unnecessary ID token PII claims, access/refresh tokens, `Authorization` headers, or token response bodies.**

When debugging, use **synthetic test tokens** in authorized integration environments; never paste production tokens into public online JWT decoder websites.

### 25.2. OAuth client SDK mapping bugs

An SDK may return an object like:

```json
{
  "access_token": "<opaque-access-token>",
  "id_token": "<signed-id-token>",
  "expires_in": 600,
  "token_type": "Bearer"
}
```

If code reads `credentials.id_token` in an HTTP interceptor instead of `credentials.access_token`, the fix is using the **right property/SDK API** and right resource/scope acquisition. Never edit JWT payloads or mint access tokens from ID token claims.

## 26. Five case studies on confusing ID tokens and access tokens

### 26.1. Case A — SPA sends ID token because "the JWT decodes nicely"

**Context:** An SPA completes OIDC Authorization Code + PKCE. Seeing `email` and `sub` inside the ID token, the developer uses it for every `fetch("/api/orders")`.

**Flaw:** Orders API uses generic JWT validation without access-token type/audience checks. It reads `sub` and returns orders. An attacker grabbing an ID token from browser storage can exploit the endpoint too.

**Proper design:**

1. SPA selects the **`access_token`** issued for Orders API.
2. RS checks type/profile, issuer, audience, expiry, scope, and object policy.
3. ID token stays strictly at the OIDC client for login context.
4. Review XSS/storage and keep raw tokens out of logs.

**Lesson:** "Valid JWT" does not equal "valid OAuth resource credential".

### 26.2. Case B — API shares the same client ID and resource ID

**Context:** RP uses client ID `shop-api`, and the resource server also accepts audience `shop-api`. An ID token has `aud=shop-api`, valid signature, and is unexpired.

**Flaw:** The API checks only `aud` and lets it through. **Audience name collision** causes the ID token to be misaccepted.

**Proper design:** separate resource identifiers from client IDs, enforce **access-token type/profile**, check access-token claims/permissions, and never fall back to generic JWTs. If using RFC 9068, enforce `typ=at+jwt` alongside other checks.

**Lesson:** Audience checks are necessary yet **insufficient when both token types share an identifier**.

### 26.3. Case C — BFF forwards ID token to Billing because it needs email

**Context:** A backend BFF wants Billing API to know the user's email, so it forwards the raw ID token after `Bearer`.

**Flaw:** Billing receives unnecessary claims; if it skips type/audience checks, the token can masquerade as an access token. The RP's ID token may also contain PII and sensitive authentication context.

**Proper design:** BFF uses an **access token with `aud=Billing`** when authorized; Billing obtains minimal identity from verified claims/introspection/policy or a trusted user lookup. Never broadcast ID tokens across microservices.

**Lesson:** Passing identity does not require forwarding **raw ID tokens**.

### 26.4. Case D — AT expires, app uses ID token to keep features working

**Context:** A mobile app has an AT TTL of 10 minutes while the ID token remains unexpired. When the SDK hits 401 calling the API, the developer sends the ID token instead as a "fallback".

**Flaw:** Violates intended use and masks refresh/grant failures; tempts teams into letting the API accept wrong tokens.

**Proper design:** refresh the access token via the refresh grant when issued/valid or reauthorize. Absent valid tokens, UI handles session expiry; the API stays 401.

**Lesson:** Both tokens have independent lifetimes; **an ID token is never a backup access token**.

### 26.5. Case E — Gateway accepts ID token and injects admin privileges

**Context:** A gateway trusts the same OP/AS, verifies signatures, reads `roles=admin` from an ID token, and injects `X-Verified-Role: admin` to a resource API.

**Flaw:** Gateway turns an RP authentication result into API authorization without an access-token grant/audience/scope. If the backend trusts spoofable headers, risk escalates further.

**Proper design:** gateway validates **access token profiles only**, strips forged headers, and secures upstream hops; backend checks endpoint/tenant/object policies. If business roles are needed, pull them from verified AT claims or a contracted policy service.

**Lesson:** Checking signatures at the gateway is not enough; verify **token purpose before propagating identity**.

## 27. Anti-patterns to eliminate

| Anti-pattern | Consequence | Proper design |
| --- | --- | --- |
| Sending `id_token` with `Authorization: Bearer` to Orders | Cross-token confusion | Send access token intended for Orders |
| API accepts "any validly signed JWT" | ID/password-reset JWTs impersonate resource credentials | Separate validation profiles, token type + aud |
| Checking only `iss` and `sub` | Valid origin yet wrong purpose | Verify type, aud, expiry, scopes, policy |
| Accepting ID token `roles=admin` | Privilege escalation | Policy from verified access-token context/RS |
| Treating `email` in ID token as owner of all orders | BOLA and bad account linking | Stable subject + owner/tenant policy |
| Using `aud=client_id` as API audience | Token substitution | Dedicated resource identifier |
| ID token `aud` includes API ⇒ auto-allow | Treats audience as complete check | Still verify access-token type/profile |
| Only Base64URL-decoding JWT payloads | Attacker-forged claims get trusted | Verify signature/trust first |
| Confusing `token_type=Bearer` with JWT format | Wrong verifier or wrong token | Parse token profile matching AS |
| Calling UserInfo with an ID token | Wrong credential for protected resource | Access token suitable for UserInfo |
| Forwarding ID tokens across microservices | PII leakage/token confusion | Downstream access tokens with right audience |
| Sending ID token to replace expired AT | Bypasses access-token lifetime | Refresh/re-authorize via right grant |
| Treating `openid` like `orders.read` | Authentication scope mistaken for API permission | Separate scope contracts |
| API skips owner/tenant because `sub` is valid | BOLA/IDOR | Object-level authorization |
| Gateway trusts client-supplied `X-Verified-User` | Header spoofing | Strip incoming headers, secure hops |
| Introspection `active=true` ⇒ allow all | Loses resource + audience binding | Check resource + scope + policy |
| Fetching arbitrary JWKS/`jku` from token | Key injection/SSRF/trust confusion | Trusted issuer/JWKS allowlist |
| Accepting `alg=none` on signed-token profiles | Bypasses signature checks | Algorithm allowlist |
| Clearing session while assuming old AT is revoked | Old token stays valid until `exp` | TTLs, revocation-aware checks |
| Logging `id_token` thinking "it's not an access token" | PII/credential leakage | Redact ID, AT, and refresh tokens alike |
| Public browser app holds long-lived AT/RT without policy | XSS/theft/replay | Storage/threat model, TTL, rotation/binding |

## 28. Migrating from a design that misuses ID tokens

Many legacy systems accidentally adopted `id_token` as an "API login token". Remediation must be planned **without creating a prolonged bypass window**.

### 28.1. Step 1 — Inventory all callers and endpoints

Locate where:

- Frontends/BFFs/mobile/CLIs extract `id_token` instead of `access_token`.
- API gateways or backends use generic JWT validators.
- Token acceptance policies lack expected audience/access-token type checks.
- ID tokens are forwarded across services or used to derive permissions from `roles` or `email`.
- Logs/traces contain raw ID tokens.

Collect **authorized metadata only**; never copy production tokens into inventory spreadsheets.

### 28.2. Step 2 — Define an access-token contract per API

For Orders API, clarify:

```text
trusted_issuer = https://login.example.com
resource_identifier = https://api.example.com/orders
accepted_credential = OAuth access token
token_profile = RFC9068 JWT at+jwt OR configured opaque introspection
required_scope_for_GET_orders = orders.read
required_scope_for_POST_orders = orders.create
object_authorization = tenant + owner + business policy
```

This is an **illustrative contract**, not a runnable framework config. Align with the AS on `aud`, `scope`, token profile, TTL, introspection/resource binding, and revocation.

### 28.3. Step 3 — Configure the AS to issue right-audience access tokens

Client registrations, resource indicators/profiles, and scopes must permit issuing access tokens for Orders. If the AS currently issues tokens only for UserInfo or another API, **never keep ID tokens as a temporary workaround**; fix grant/resource configuration.

### 28.4. Step 4 — Fix OAuth clients to select the right credential

In interceptors/BFFs:

```text
wrong:
    authorizationHeader = "Bearer " + tokenResponse.id_token

correct:
    authorizationHeader = "Bearer " + tokenResponse.access_token
    require token audience/resource and granted scopes match API contract
```

If the provider issues opaque access tokens, the client **must not try to decode a JWT** to use them; the RS introspects/validates per profile.

### 28.5. Step 5 — Remove ID-token acceptance logic from APIs

The resource server must:

- Make access-token type/profile/audience checks **mandatory**.
- Reject legacy ID tokens, even with valid issuer/signature/subject.
- Enforce scopes and object policies independently.
- Harden gateway headers, downstream token relay, and error handling.

A governed migration may coordinate versioned client and RS rollouts. **Never solve compatibility by letting the API accept both ID tokens and access tokens indefinitely**; if a brief transition window is unavoidable in an existing system, require formal risk acceptance, strict bounds, monitoring, and a hard sunset date.

### 28.6. Step 6 — End-to-end testing and observability

Verify:

1. OIDC login still succeeds and the RP validates the ID token.
2. Clients call APIs successfully using right-audience/scope ATs with valid permissions.
3. Sending the same ID token to the API returns 401.
4. ATs with wrong audience, scope, or owner/tenant are rejected.
5. Refresh/logout/revocation/AS outages follow policy.
6. No raw tokens leak into logs, metrics, or errors.

### 28.7. Step 7 — Revoke and retire legacy token paths

Delete configs/feature flags allowing ID tokens at APIs, delete fallback code paths, review signing keys/policies if tokens were misused, and tighten access-token TTLs/revocation on exposure indicators. Update docs/API SDKs so new developers do not reintroduce the flaw.

### 28.8. Step 8 — Continuous monitoring

Alert on `wrong_token_type`, `invalid_audience`, `insufficient_scope`, anomalous issuers, replay signals, gateway bypasses, and PII/token redaction failures. Never prioritize "zero 401s" over **APIs accepting only right-purpose credentials**.

## 29. 44-case test matrix

Test the **RP/identity layer**, **OAuth client/token acquisition**, **gateway**, and **resource server**. Never test only one happy-path login.

| # | Scenario | Expected outcome |
| --- | --- | --- |
| 1 | OIDC client receives valid ID token with `aud=client_id` | RP validates per OIDC and establishes login context |
| 2 | RP receives ID token with wrong `iss` | RP rejects |
| 3 | RP receives ID token with wrong `aud` | RP rejects |
| 4 | RP receives expired ID token (`exp`) | RP rejects per OIDC validation |
| 5 | RP sent `nonce`, ID token nonce mismatches | RP rejects |
| 6 | RP has multi-audience ID token with wrong `azp` per profile | RP rejects |
| 7 | OAuth callback `state` belongs to another browser session | Client rejects callback |
| 8 | Token exchange PKCE verifier wrong | AS rejects authorization code exchange |
| 9 | Orders-targeted AT presented via valid Bearer scheme | RS proceeds if token/profile valid |
| 10 | **ID token** sent via `Authorization: Bearer` to Orders | **401 invalid_token**, no data returned |
| 11 | ID token passed in JSON body `idToken` instead of AT | API refuses as OAuth access token |
| 12 | ID token with right issuer, signature, subject, yet `aud=client_id` | RS rejects |
| 13 | ID token carrying custom `scope=orders.read` | RS still rejects due to wrong token type |
| 14 | ID token carrying `roles=admin` | RS does not self-grant admin permission |
| 15 | Resource ID accidentally equals client ID | RS still blocks ID token via type/profile |
| 16 | ID token lists multiple audiences including API name | RS still mandates access-token profile |
| 17 | Valid RFC 9068 JWT access token `typ=at+jwt` and claims | RS proceeds to scope/object policy |
| 18 | RFC 9068 JWT access token with wrong `typ` | RS rejects per profile |
| 19 | JWT with `alg=none` under signed profile | RS rejects |
| 20 | JWT with bad signature or `kid` missing from trusted JWKS | RS rejects, never fetches rogue key URLs |
| 21 | Validly signed JWT yet untrusted `iss` | RS rejects |
| 22 | JWT access token wrong `aud`, same issuer/JWKS | RS rejects |
| 23 | Expired JWT access token / future `nbf` | RS rejects |
| 24 | JWT is email-verification/password-reset token profile | RS rejects wrong token type |
| 25 | Opaque access token, introspection `active=true` for right resource | RS proceeds to scope/object policy |
| 26 | Opaque introspection HTTP 200 yet `active=false` | RS rejects |
| 27 | Opaque `active=true` lacking trusted resource binding | RS does not auto-allow |
| 28 | Introspection endpoint times out without valid cache | Fail closed, e.g. 503 |
| 29 | Token has `orders.read` yet lacks `orders.cancel` | Cancel endpoint returns appropriate 403 |
| 30 | Similar scope `orders.read.all` | Never substring-match into `orders.read` |
| 31 | Valid scope yet order belongs to another tenant | RS rejects 403/404 |
| 32 | UserInfo AT sent to Orders API with wrong audience | Orders API rejects |
| 33 | Orders AT forwarded to Billing API | Billing rejects wrong audience |
| 34 | Backend uses token exchange for Billing per policy | Billing evaluates new AT + actor/tenant |
| 35 | Gateway accepts ID token due to signature-only validator | Test flags flaw; gateway must block |
| 36 | Client injects forged `X-Verified-Subject` | Gateway strips header; backend untrusting |
| 37 | Backend called directly bypassing gateway | Network/auth policy blocks or backend verifies independently |
| 38 | Access token expires, client tries ID token fallback | Client never sends ID token; refreshes/re-auths |
| 39 | Refresh token sent to Orders `Authorization: Bearer` | RS rejects |
| 40 | Logout clears local session while JWT AT stays unexpired | RS behaves per revocation latency contract |
| 41 | DPoP-bound token missing proof or wrong `ath` | RS rejects |
| 42 | mTLS-bound AT missing certificate binding | RS rejects |
| 43 | ID token/access token appears in logs/traces | Redaction/retention tests detect and block |
| 44 | OIDC login succeeds yet client wasn't granted `orders.read` | API denies; never treat login as permission |

**Test organization:**

- **Unit tests:** token type routing, audience/scope comparison, role/tenant policies.
- **Integration tests:** OP ID-token validation, access-token JWT/JWKS/introspection, OAuth grants.
- **E2E tests:** browser login/PKCE, BFF session, API calls, and refresh/logout.
- **Negative security tests:** ID token substitution, wrong audience, XSS token exposure, gateway spoofing, cross-tenant data.
- **Fault injection:** AS outages, JWKS rotation, stale introspection caches, duplicate requests.

Never put production tokens into test reports, CI logs, or online JWT decoders.

## 30. Production checklist to prevent ID token misuse

1. **Document token types in docs/SDKs?** Do developers know `id_token` is for RP and `access_token` is for API?
2. **Client selects right credential?** Does interceptor send `access_token`, never `id_token` or `refresh_token`?
3. **Trusted OP/AS issuer?** Are authorization/token endpoints and JWKS loaded from verified config/discovery?
4. **Full OIDC RP validation?** Signature/iss/aud/exp/nonce/azp per flow; never JWT decode only?
5. **Separated RP/RS identifiers?** Are client IDs distinct from API resource identifiers?
6. **AS issues right-audience ATs?** Do Resource Indicators/registration/policies target exact APIs?
7. **RS enforces access-token profile?** JWT `typ` per RFC 9068 if used, or equivalent token-use/profile?
8. **Strict JWT verifier?** Issuer, algorithm/key, signature, `aud`, expiry, claims/types per profile?
9. **Proper opaque introspection?** `active`, AS trust, and resource binding; never guessing scope/expiry?
10. **RS strictly blocks ID tokens per OAuth API contract?** No generic JWT fallback or secret exceptions?
11. **Enforces granted scopes?** Never trusting frontend-requested scopes or ID token roles as permissions?
12. **Complete object authorization?** Tenant, owner, record, business state, and field-level restrictions?
13. **UserInfo uses access tokens?** Never swapping ID tokens into Bearer at UserInfo or other APIs?
14. **Gateway anti-spoofing?** Strips identity headers, blocks bypass, protects trusted upstream context?
15. **Downstream tokens carry right audience?** Never relaying ID tokens or API A's AT to API B?
16. **Secure BFF sessions?** `HttpOnly`/`Secure`/`SameSite` cookies, CSRF/XSS defenses, session expiry, and login state?
17. **Proper SPA/mobile storage?** Memory/platform secure storage, no raw JWT logging, mitigated XSS/malware?
18. **Proper refresh/revocation?** RT only at token endpoint, rotation/sender constraints, and clear revocation goals?
19. **Sender constraints enforced?** If AS issues DPoP/mTLS-bound ATs, RS validates proof/certificate without downgrading?
20. **Clear HTTP errors?** ID token/wrong audience → 401; missing scope → 403; object policy → 403/404?
21. **Safe migration?** Legacy ID-token acceptance paths deleted, no permanent compatibility flags left behind?
22. **Negative tests and safe audits?** Token confusion, wrong audience, gateway, revocation, and PII exposure verified?

## 31. Frequently asked questions

**Q1. The ID token has a valid signature, so why not use it as a Bearer token?**  
Because a signature confirms provenance and integrity for **one specific token type and recipient**. An OIDC ID token is meant for the RP, not issued under an OAuth resource access grant for the API.

**Q2. If both ID token and access token are JWTs, can we just swap property names?**  
No. JWT is only a serialization format; **token type, audience, profile, and grant semantics** differ. An access token may also be opaque.

**Q3. Both RP and Orders API share the same issuer; isn't that enough?**  
No. The RS still needs **access-token type/profile, this API's own audience, expiry, scopes, and object policies**.

**Q4. If an ID token contains `roles=admin`, can Orders API trust it?**  
It should not be used as an **OAuth credential or OAuth authorization scope**. Roles in an ID token may inform the RP per contract, yet APIs must enforce permissions from **verified access-token context and business policy**.

**Q5. I need the user's `sub` in my API; must I send the ID token to get the subject?**  
No. For user-delegated access, the resource server can obtain `sub` or relevant identity metadata from the **verified access token/introspection** per AS profile. Never forward the entire ID token just to read a user ID.

**Q6. Does `scope=openid` allow calling both UserInfo and Orders?**  
`openid` marks an OIDC authentication request. UserInfo needs an **access token appropriate for that endpoint**, whereas Orders needs a token issued for the right resource/scope like `orders.read`. Never infer arbitrary API permissions from `openid`.

**Q7. Access token expired while ID token is unexpired—what should happen?**  
Refresh/re-authorize to get a fresh access token per grant. Never fall back to the ID token.

**Q8. If a backend uses session cookies, do APIs still need OAuth access tokens?**  
If the backend calls an **OAuth resource server**, usually yes—an access token for that API is needed. If the entire backend belongs to **one custom-designed session system**, it can use dedicated session authorization; that **does not turn an ID token into an OAuth access token**.

**Q9. I already checked `aud=api`, so why also check token type?**  
Because client ID and resource ID might collide or the issuer might sign multiple JWT kinds. Valid audience **does not by itself prove access-token purpose**; token-type validation rules are still required.

**Q10. Can an ID token tell whether the user logged in for UI display purposes?**  
Yes, the **OIDC client** can validate the ID token and use claims per policy for login/session/UX. What this lesson forbids is **presenting it instead of an access token to OAuth resource APIs**.

**Q11. If the API returns 403 for an access token with right issuer and audience, is it an OIDC bug?**  
Not necessarily. The token may lack a scope or the principal may lack permission on that data/tenant. Resolve via **OAuth authorization/resource policy**, never by switching to an ID token.

**Q12. Do DPoP/mTLS change this rule?**  
No. Sender constraints curb replay of copied tokens, yet **tokens still must have the right type, audience, and scope**.

## 32. Summary: who receives which token?

```mermaid
flowchart TD
    R[OIDC/OAuth token response] --> ID[ID token]
    R --> AT[Access token]
    R --> RT[Refresh token if issued]
    ID --> RP[OIDC client / RP: verify identity]
    AT --> RS[Resource server: validate access token and permissions]
    RT --> AS[Authorization server / token endpoint]
    RP -->|Create local session per policy| SESSION[Application / browser]
    RS -->|Allow or deny per scope + data policy| RESOURCE[(Resources)]
```

**Conclusion:** **Do not send ID tokens to resource APIs in place of access tokens.** An ID token is an assertion of an **authentication event intended for an OIDC client**; an access token is a credential issued by an **authorization server to a resource server** to control access. Both may be JWTs with the same issuer, same signature, and same `sub`, yet **never share the same purpose or audience**. Resource servers must **accept only profile-compliant access tokens**, verifying issuer, signature/opaque status, audience, timestamps, scope, and specific data permissions. Beyond that, the entire system must protect token storage, revocation, TTL limits, sender constraints, and replay defenses. Properly separating OIDC authentication from OAuth API authorization prevents **cross-JWT confusion, token substitution, and privilege escalation** without compromising login UX.

## References

- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID token, Relying Party validation, authentication request, UserInfo, `aud`, `nonce`, `auth_time`, and `azp`.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth roles, authorization grants, access/refresh tokens, scopes, and token endpoint.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): presenting access tokens over HTTP, `WWW-Authenticate`, `invalid_token`/`insufficient_scope` errors, and bearer token security.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): `iss`, `sub`, `aud`, `exp`, `nbf`, `iat`, `jti`, and NumericDate.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): signatures and JOSE protected headers.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JWK/JWKS and key representations.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): cross-JWT confusion, token type separation, issuer/audience/algorithm/key validation.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token `typ=at+jwt`, audience/resource binding, and resource server validation.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): opaque token `active` and metadata for RSs.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): `resource` parameter, restricting intended audiences.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): `code_verifier`/`code_challenge` and protecting Authorization Codes.
- [RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207): issuer in authorization responses, defending against mix-up.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): protecting OAuth clients, token theft, PKCE, and access/refresh token restrictions.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking tokens/grants.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained access tokens and proof validation.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS and token certificate binding.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): token exchange/downstream resource access.
- [OWASP API Security Top 10 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): owner/tenant authorization in APIs.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): OAuth token handling, client security, validation, and trust boundaries.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): application sessions, cookies, logout, and session controls.
