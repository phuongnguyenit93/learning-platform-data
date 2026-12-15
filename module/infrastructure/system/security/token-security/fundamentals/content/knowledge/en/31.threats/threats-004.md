# Token Substitution

## 1. What Is Token Substitution and Where Is the Danger?

In the **Threats** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module, **token substitution** is a class of attacks in which an actor presents a **technically valid token issued for a different purpose, recipient, client, issuer, principal, or context** where a different token is expected. If the verifier checks only a handful of properties—such as signature, expiration, or `active=true`—it may **conflate two tokens that do not carry the same authority**.

Suppose an organization operates:

~~~text
Authorization Server (AS): https://auth.example.test
OAuth Client:              employee-portal
Resource Server A:         hr-api
Resource Server B:         payroll-api
~~~

The AS issues a token:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "alice",
  "aud": ["hr-api"],
  "client_id": "employee-portal",
  "scope": "hr.profile.read",
  "exp": 1893456000
}
~~~

This is an **illustrative JWT payload**, not a complete signed JWT. When sent to `payroll-api`, API B **must reject it** because `aud` targets `hr-api`, even though the token has a valid signature and shares the same issuer. If payroll merely runs "signature valid, expiry valid → allow," it turns an HR credential into a payroll credential: **cross-resource token substitution**.

Another example: a Relying Party (RP) receives an **OIDC ID token** with `aud=web-client` for login, then sends that ID token to an API as an **OAuth access token**. If the API accepts it, it suffers from **cross-token-type confusion**. Systems can also confuse **Alice's token with Bob's**, tenant A with tenant B, client A with client B, or a token from an unauthorized issuer with a trusted one.

> **Core principle:** A token must not merely be *valid*; it must be **valid for the exact recipient, purpose, principal, and requested operation**. **Signature valid** or **introspection `active=true`** is a necessary condition in those respective mechanisms, but **never sufficient** to authorize an API call or login.

### Lesson Objectives

After this lesson, you will be able to:

1. Distinguish **token substitution**, **token replay**, **token theft**, **authorization code injection**, and **confused deputy**.
2. Identify the boundaries of **issuer (`iss`), recipient (`aud`), token type/profile (`typ`), client (`client_id`/`azp`), subject (`sub`), scope, and tenant/resource**.
3. Explain why **ID tokens, access tokens, refresh tokens, client assertions, and DPoP proofs cannot substitute for one another**.
4. Design OAuth/OIDC validation for signed JWTs, opaque introspection, and multi-issuer/multi-resource systems.
5. Understand how **RFC 8707 Resource Indicators, RFC 8693 Token Exchange, and sender-constrained ATs (DPoP/mTLS)** assist—without replacing—audience and authorization checks.
6. Configure Java/Spring Security Resource Servers and OIDC clients, and write negative tests against substitution.

The `example.test` domains, JWT claims, IDs, and tokens in these examples are **synthetic data**, not production systems or credentials.

## 2. Distinguishing Token Substitution from Replay and Related Attacks

| Concept | Attacker Action | System Flaw Exploited | Example |
| --- | --- | --- | --- |
| **Token substitution** | Uses token A in place of token B expected by the recipient | Fails to bind **purpose/recipient/context** properly | AT `aud=hr-api` accepted by payroll |
| **Bearer token replay** | Resends the **same token** previously accepted | Copied bearer credential, not sender-bound or not revoked | Alice's AT stolen and replayed to HR API |
| **Authorization code replay** | Exchanges the **same authorization code** again | AS fails to enforce **single-use** codes | Code C1 exchanged for two AT/RT pairs |
| **Authorization code injection / login CSRF** | Injects a code from another transaction into the victim's callback | RP lacks `state`/PKCE/issuer binding | Alice is logged into the attacker's account |
| **Token theft** | Steals AT/RT/ID token or proof key | Credential leaks via logs/XSS/proxy/storage | RT stolen from browser local storage |
| **Confused deputy** | Tricks a privileged component into acting against policy intent | Service exercises authority for the wrong user/recipient | API gateway uses service-admin AT for an action Alice isn't allowed |
| **Cross-JWT confusion** | Presents a validly signed JWT of the wrong JWT type | Shared validator skips type/purpose checks | ID token accepted as an OAuth AT |

Attack types **can happen simultaneously**. An attacker may steal an AT intended for `hr-api` and **replay** it at `payroll-api`; **replay** is resending the credential, while **substitution** is presenting a wrong-audience credential to the receiving system.

### 2.1. A "Validly Signed" Token Can Still Have the Wrong Context

Suppose two JSON Web Tokens are both signed by AS `https://auth.example.test`:

~~~text
JWT A:
  typ = at+jwt
  aud = orders-api
  scope = orders.read

JWT B:
  typ = JWT
  aud = sales-dashboard
  purpose = OIDC ID token
~~~

If `orders-api` checks only `iss` + signature, it may accept JWT B, even though B is meant for **RP login**, not a resource server.

### 2.2. "Having a Scope" Does Not Mean "Right Place"

Two APIs may share scope names like `read` or `profile.read`:

~~~text
AT1: aud=inventory-api, scope=read
AT2: aud=finance-api,   scope=read
~~~

Scopes do not identify resources by themselves. Resource servers must check **audience and scope together**, followed by data/tenant permissions. Never let `finance-api` accept AT1 just because the string `read` matches.

### 2.3. "A Token from the Company OP" Is Not a Universal Pass

An authorization server/OpenID Provider can issue many JWT types for many consumers: ID tokens, OAuth ATs, client assertions, logout tokens, JWT-based security events, etc. **Sharing an issuer or signing key does not merge these purposes.** RFC 8725 calls this **cross-JWT confusion** and recommends mutually exclusive validation rules.

## 3. Trust Model: Who Issues, Who Receives, Who May Act?

~~~mermaid
flowchart LR
    U["Alice / Resource Owner"] -->|"Login, consent/policy"| AS["Authorization Server / OP"]
    CL["employee-portal / OAuth Client"] -->|"Authorization Code + PKCE"| AS
    AS -->|"ID token: aud=employee-portal"| CL
    AS -->|"Access token: aud=hr-api"| CL
    CL -->|"Bearer AT"| HR["hr-api / Resource Server"]
    CL -.->|"WRONG: same AT"| PAY["payroll-api / Resource Server"]
    HR -->|"iss, aud, scope, typ, ACL"| HROK["HR action authorized"]
    PAY -->|"aud mismatch: reject"| NOPAY["No payroll access"]
~~~

A **token trust decision** spans multiple layers:

| Layer | Mandatory Question | Who Answers |
| --- | --- | --- |
| **Issuer trust** | Which **AS** issued the token, and is it in the app's allowlist? | RP or RS |
| **Cryptographic/state validity** | Is the JWT signed with the right key/alg, or is the opaque token `active=true` from a trusted AS? | RP/RS, JWKS, or introspection |
| **Token purpose** | Is this an **API access token**, or an ID token/RT/client assertion/logout token? | RP/RS per profile |
| **Recipient binding** | Is the token intended for **this exact RP/client or RS**? | RP/RS via `aud`/resource contract |
| **Client/actor binding** | Which client received the token, and is actor/delegation valid? | AS + RP/RS policy |
| **Principal binding** | Which user/service does the token represent, and does it match login/session/request? | RP/RS, app authz |
| **Permission binding** | Do granted scopes/roles and tenant/object ACLs permit the specific action? | RS/domain authorization |
| **Freshness/revocation** | Is the token unexpired, unrevoked per policy, and paired with sender proof if required? | RS/AS/status service |

**Never stop at signature or `active`** and declare authorization complete.

### 3.1. Components Must Not Trust Each Other Implicitly

An API gateway may terminate TLS and verify tokens, yet downstream services still need architecture-appropriate trust policies: whether audience targets the **gateway or individual APIs**, whether identity headers are signed/protected, service-to-service transport, issuer allowlists, and object ACLs. **"Same VPC" or "same company" does not replace verification.**

### 3.2. The "Right-Direction Binding" Rule

A token is issued by the AS **for an audience**. The recipient must verify:

\[
\text{expectedRecipient} \in \text{token.aud}
\]

when the profile uses `aud`. The right direction is that **the RS knows its expected audience beforehand**, then checks the verified claim against it. Never read `aud` out of the token as configuration to decide which API the expected recipient is.

Similarly, the RS knows its **trusted issuers** from configuration; never trust an unverified `iss` to fetch arbitrary JWKS/introspection URLs.

### 3.3. Subject in the Token Differs from Per-Record Permissions

An AT might contain:

~~~json
{
  "sub": "alice",
  "aud": ["orders-api"],
  "scope": "orders.read",
  "tenant_id": "company-a"
}
~~~

Even after signature/`active`, `orders-api` must still check whether Alice is allowed to read **order 1299**, which tenant the order belongs to, and whether access was revoked/changed. Token substitution sometimes occurs at the **principal/object context** level rather than only across APIs.

## 4. Cross-Resource Access Token Substitution: Root of Confused Deputy

### 4.1. Classic Attack Trace

~~~mermaid
sequenceDiagram
    autonumber
    participant CL as Malicious/compromised Client
    participant AS as Trusted AS
    participant HR as hr-api
    participant PAY as payroll-api
    CL->>AS: Valid OAuth grant for resource hr-api
    AS-->>CL: AT-HR: aud=hr-api, scope=hr.profile.read
    CL->>HR: GET /me with AT-HR
    HR-->>CL: Authorized HR data
    CL->>PAY: GET /payroll with AT-HR (substitution)
    PAY->>PAY: BAD: verify JWS signature + expiry only
    PAY-->>CL: Unauthorized payroll data
~~~

**Flaw:** payroll trusts the **issuer key** without binding the **recipient**. Whenever a client holds a valid token from somewhere, it can carry that token across APIs sharing the issuer and probe permissions.

**Proper defense:**

~~~text
payroll-api expected issuer  = https://auth.example.test
payroll-api expected audience = payroll-api
payroll-api required scope    = payroll.read
payroll-api domain ACL        = verified HR/payroll entitlement
~~~

A token with `aud=hr-api` must receive `401 invalid_token` or an equivalent rejection at the token validation layer. If an AT has the right audience yet lacks `payroll.read`, the RS typically returns `403 insufficient_scope` per RFC 6750; if scope matches yet owner/tenant fails, the RS still denies per domain policy.

### 4.2. Audience Separates *Resources*, Not Marketing Names

Systems may have API aliases or logical audiences:

~~~text
Inventory API expected audience = https://api.example.test/inventory
Payroll API expected audience   = https://api.example.test/payroll
~~~

A specific `aud` can be a URI or identifier per the AS/RS contract; **do not assume every `aud` is a real hostname**. Check **exact equality/membership per profile**; never use `startsWith("https://api.example.test")`, domain suffixes, overly broad regexes, or scope in place of audience.

### 4.3. Multi-Audience Tokens

An AT can contain:

~~~json
{"aud":["hr-api","employee-profile-api"]}
~~~

If the AS intentionally issues a multi-audience token and both APIs are permitted, each RS can verify it is in the list. However, issuing tokens for **too many audiences** increases blast radius upon exposure and weakens audience restriction. Security BCP recommends **recipient restriction**; whenever possible, request **narrow-audience** tokens per resource.

An attacker must never be able to inject extra `aud` values into a token request to gain access to additional resources; the AS must enforce **client registration, grant, user/domain policy**, and allowed resources.

### 4.4. RFC 8707 Resource Indicators

In OAuth, clients can specify the target resource when the AS supports **RFC 8707**:

~~~http
GET /oauth2/authorize?response_type=code&client_id=employee-portal&scope=orders.read&resource=https%3A%2F%2Fapi.example.test%2Forders&state=<random-state>&code_challenge=<s256-challenge>&code_challenge_method=S256&redirect_uri=https%3A%2F%2Fclient.example.test%2Fcallback HTTP/1.1
Host: auth.example.test
~~~

The AS evaluates the requested resource against client/user policy, then issues an AT with appropriate audience/resource binding. `resource` is a **client request**, not a right to self-grant arbitrary audiences. The RS still compares the actual `aud` against its expected audience, **never** trusting that the client requested the right resource.

### 4.5. The "One Token for All Microservices" Trap

A gateway receives an AT with `aud=api-gateway` and forwards the raw token to `payments-service`, `hr-service`, and `inventory-service`. If downstream services trust only the gateway network, clarify whether API services are **allowed to treat the gateway as their recipient/authorization enforcement point**. Risks include:

- Downstream services exposed directly without authentication.
- Gateway forwarding a token meant for one API to another API.
- Clients sending forged `X-User`/`X-Scope` headers to impersonate the gateway.
- A single leaked broad token granting access across many services.

The remedy is an **explicit trust model**: the gateway validates expected audience and route policy; downstream services receive **internal service-bound tokens or signed/trusted identity contexts** over mTLS/network controls; when delegation is needed, the AS issues the **right token for downstream** via token exchange. Never solve this by dropping all audience checks.

## 5. Cross-Token-Type Substitution: ID Token, Access Token, Refresh Token, and Assertion

### 5.1. OIDC ID Tokens Are Not API Access Tokens

An OIDC login can issue an ID token:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "alice",
  "aud": "employee-portal",
  "exp": 1893456000,
  "iat": 1893455700,
  "nonce": "login-nonce-73"
}
~~~

**RP `employee-portal`** uses the **verified** ID token to identify Alice in the login session. **`orders-api`** must never accept the ID token as an AT, even if:

- The OP signature is valid.
- `sub` is Alice.
- The token has not reached `exp`.
- The RP and RS share the OP's JWKS.

An ID token's `aud` is the **OAuth client/RP**, whereas an OAuth AT must target a **resource API**. Accepting an ID token as an AT can expose authentication assertions, bypass scope/resource grants, and create privilege escalation paths.

### 5.2. Refresh Tokens Must Never Be Used at an RS

A refresh token is a credential for clients to request new ATs at the **AS token endpoint**. It can be opaque or JWT depending on the AS; format does not alter purpose. Resource servers must reject RTs in `Authorization: Bearer <refresh-token>`.

If an RS calls introspection and the AS returns `active=true` for an RT, **the RS still must not treat the RT as an access token**. True token **purpose** must be enforced via the AS introspection contract and RS validation.

### 5.3. Client Assertions (`private_key_jwt`) Are Not ATs

A confidential client may authenticate at the token endpoint using a JWT assertion:

~~~json
{
  "iss": "client-service-1",
  "sub": "client-service-1",
  "aud": "https://auth.example.test/oauth2/token",
  "exp": 1893456000,
  "jti": "client-auth-assertion-1"
}
~~~

This assertion proves **client authentication** to the AS under the relevant profile; it **does not** grant permission to call `orders-api`. If an RS trusts some of the same signing keys and checks only the signature, it could accept a client assertion as an OAuth AT. Enforce **issuer profile, token type, audience, scope, and principal semantics**; a valid JWT signature does not substitute for AT authorization.

### 5.4. Logout Tokens and DPoP Proofs Are Also Not ATs

- **OIDC Back-Channel Logout Token:** a JWT event notifying the RP to terminate a session, carrying dedicated event claims; never use as a bearer AT.
- **DPoP proof:** a JWT proving the caller holds a key and binding HTTP method/URI per the DPoP profile; it is **not** an access token granting scopes.
- **An access token with `cnf`:** indicates a sender constraint requiring verification alongside a proof/certificate—a standalone DPoP proof is not sufficient on its own.

A shared parser may decode all four, but **validation profiles must be kept separate**: keys, issuers, `typ`, `aud`, required claims, and endpoints all differ.

### 5.5. RFC 8725 and `typ`: Explicit Typing Mitigates Cross-JWT Confusion

JWT Best Current Practices (RFC 8725) recommends **explicit typing** and distinct validation rules for different JWT application contexts. The OAuth JWT access-token profile **RFC 9068** uses the header:

~~~json
{
  "typ": "at+jwt",
  "alg": "RS256",
  "kid": "as-key-2026"
}
~~~

For profiles using `at+jwt`, the RS must verify the type per profile—**not merely check for three Base64url segments**. However, `typ=at+jwt` placed by an attacker in an **unverified** header means nothing; verify JWS + trusted issuer/key before trusting the token. Never treat `typ` alone as a replacement for audience/scope validation.

**Compatibility caution:** Not every AS issues JWT ATs per RFC 9068 or sets `typ=at+jwt`. If contracts for legacy JWT ATs specify another type, write a dedicated profile validator with **rules that reliably exclude ID tokens and client assertions**; never drop type checks or implicitly accept any JWT signed by the OP.

## 6. Token Substitution in OIDC Login: Right Person, Right Session

When a Relying Party (RP) executes the OIDC Authorization Code Flow, token substitution does not only target APIs; it can also cause the RP to **bind one user's session to another user's authentication result** or confuse OP issuers.

### 6.1. ID Token Swapped Between Two Authorization Transactions

Suppose Alice and Bob log in concurrently:

~~~text
Transaction T-A:
  state=S-A; nonce=N-A; expected issuer=OP-A
  ID token I-A: sub=alice, nonce=N-A, aud=client-X

Transaction T-B:
  state=S-B; nonce=N-B; expected issuer=OP-A
  ID token I-B: sub=bob, nonce=N-B, aud=client-X
~~~

If the RP receives T-A's callback yet creates a login session using I-B just because the signature is valid and `aud=client-X`, it has suffered **ID-token substitution/session mix-up**. The RP must:

- Bind the callback to the browser authorization transaction using `state`, and verify issuer per flow/mix-up protections.
- Protect `code_verifier` per transaction; the AS enforces PKCE and code binding.
- Verify **ID token signature, `iss`, `aud`, `exp`, `iat`, and `nonce` when sent/required**, along with relevant OIDC conditions (`azp`, `auth_time`, etc.).
- Establish sessions by verified **`(iss, sub)`**, never by email from an external response.

Note: `nonce` in the OIDC Authorization Code Flow may be optional in certain Core cases, yet if the RP **sent `nonce`**, it must verify it strictly when the ID token returns. A policy may require `nonce` for every login; never disable `nonce` verification merely because the flow uses code+PKCE.

### 6.2. `state`, PKCE, and `nonce` Solve Three Different Problems

| Mechanism | Primarily Prevents | Does Not Replace |
| --- | --- | --- |
| OAuth `state` | Callback/login CSRF, RP transaction mix-up | Cryptographic ID token validation |
| PKCE `S256` | Code interception/redemption without verifier | ID token issuer/audience/nonce checks |
| OIDC `nonce` | Token replay/substitution into an auth transaction | AS single-use authorization code enforcement |
| OIDC `iss` validation | Ensures token came from the right OP | Right user session/tenant/role |
| `aud`/`azp` as applicable | Ensures token targets the right RP/client | Whether token is still session-bound or user holds roles |

An implementation comparing only `nonce` while skipping `iss` may accept a structurally identical token from an unknown issuer. An implementation checking only `state` without verifying the ID token signature is also unsafe. **The full verification chain is required.**

### 6.3. `azp` and Multiple Audiences in ID Tokens

An OIDC ID token can carry `aud` as an array. With multiple audiences, OIDC Core defines rules around **`azp` (authorized party)**. An RP must never do:

~~~text
if (aud contains "some-client-in-company") allow login;
~~~

Instead, match **its own `client_id`** and verify `azp` when required by the OIDC profile, alongside issuer/signature/timestamps/nonce. `azp` is **not a scope** and does not let an RP accept client B's ID token at client A.

### 6.4. UserInfo `sub` Substitution

An RP verifies an ID token:

~~~json
{"iss":"https://auth.example.test","sub":"alice","aud":"employee-portal"}
~~~

Then calls UserInfo with the OAuth AT, but due to a cache key missing user/AT, receives:

~~~json
{"sub":"bob","email":"alice@example.test"}
~~~

**OIDC RPs must verify that UserInfo `sub` exactly matches the ID token `sub`** and **never use the UserInfo response** if they differ. Matching email is insufficient; emails can change, be reused, or lack verification as identity keys. Key UserInfo caches by issuer/subject/token/session and apply data-minimization policies.

### 6.5. Account Linking by Email Is Identity Substitution

An RP allows "Sign in with company" from multiple issuers, using email as the key to link accounts:

~~~text
OP-A: iss=A, sub=alice-123, email=manager@example.test
OP-B: iss=B, sub=unknown-999, email=manager@example.test
→ RP merges them into the same local admin account.
~~~

If OP-B is not trusted to vouch for account ownership at OP-A, an attacker can **substitute identity** using superficially matching claims. External identity keys should use verified **`(issuer, subject)`**; account linking requires independent proof/approval rather than auto-inferring from `email` or `email_verified`. Roles/tenants must also come from approved sources, never arbitrary text claims.

### 6.6. Authorization Response Mix-Up

An RP supports OP-A and OP-B, yet its callback fails to bind expected issuer and client registration to `state`. An attacker tricks the RP into sending a code/PKCE verifier meant for OP-A to **OP-B's token endpoint**; OP-B can harvest credentials or return unintended tokens.

Defense:

1. Map `state → expected issuer, client registration, redirect, verifier, nonce`.
2. Match the authorization response `iss` when RFC 9207/profile requires or supports it.
3. Call **only the trusted token endpoint** of the original registration.
4. Verify ID token `iss`, `aud`, and `nonce` per transaction.
5. Never retry across multiple OP endpoints sequentially when token exchange fails.

This is a **mix-up/token-substitution related threat**, not solved by claiming "both OPs are company-approved" when policies distinguish tenants, clients, or identities.

## 7. Multi-Issuer, JWKS, and Algorithm Confusion

### 7.1. Scenario: Same `kid` Across Two Issuers

~~~text
Issuer A: https://auth-a.example.test  → JWKS { kid: "key-1", key: A }
Issuer B: https://auth-b.example.test  → JWKS { kid: "key-1", key: B }
JWT B:    iss = B, kid = "key-1", aud = orders-api
~~~

If a validator merges all keys into a global `Map<kid, PublicKey>`, a `kid` collision can pick the wrong key or blur issuer/trust boundaries. **Key ID is not a global identifier**; it has meaning only within a **trusted issuer/key set** alongside configured algorithm policies.

### 7.2. Never Fetch JWKS URIs from Unverified Tokens

An attacker sends a JWT header:

~~~json
{
  "alg": "RS256",
  "kid": "attacker-key",
  "jku": "https://attacker.example.test/jwks"
}
~~~

If the API fetches `jku` and trusts the attacker's public key, the attacker can forge arbitrary `iss`/`aud`/`scope` JWTs that pass signature checks. This is a **key trust/SSRF flaw** that enables token substitution by accepting an attacker-signed token as an AS token.

The RS must maintain:

- A list of **expected issuers** and **pre-configured/approved JWKS endpoints**.
- Properly certificate- and hostname-verified HTTPS connections for JWKS.
- An **algorithm allowlist** rather than obeying arbitrary `alg`; reject `none` for signed JWT ATs.
- Key lookup strictly within the **issuer-specific trust set**; never let `kid` override issuer.
- Profile validation for `typ`, `aud`, and claims, even after signature success.

### 7.3. Multiple Trusted Issuers Does Not Mean Every Issuer Grants Every Resource

An API may accept ATs from an internal AS and a partner AS:

~~~text
Issuer internal:
  allowed audiences = [orders-api]
  allowed scopes    = [orders.read, orders.write]

Issuer partner:
  allowed audiences = [orders-api]
  allowed scopes    = [orders.read]
  authorized client types = partner integrations
~~~

If the validator checks only that the issuer is in `{internal, partner}` and permits any `orders.write`, a partner can issue a token with matching claims to escalate privileges. Enforce an **issuer × audience × scope × client × tenant** policy; never merge claim semantics across issuers without an explicit mapping contract.

### 7.4. Algorithm Confusion and Type Confusion Differ Yet Compound

- **Algorithm confusion:** the parser uses the wrong algorithm/key, letting forged signatures pass.
- **Token-type confusion:** the parser verifies the right signature, yet uses the JWT for the wrong purpose.
- **Issuer confusion:** a token validly signed by issuer B is accepted where issuer A is required.

A secure validator must block **all three**; enforcing `typ` while still following untrusted `jku` is insufficient, and using the right key while skipping `aud` is also insufficient.

### 7.5. Rotation/Compromise Must Never Fail Open

When an AS rotates signing keys, the RS fetches the updated trusted JWKS in a controlled way. A token carrying an unknown `kid` during a JWKS outage must **be rejected if it cannot be verified with trusted keys**—never fall back to "trust any token from internal IPs."

When a key is compromised, token substitution/forgery risk escalates; maintain an incident plan to pull the key, revoke/denylist tokens per policy, and verify audience/type/issuer post-rotation. **Key rotation does not replace account, tenant, or object authorization.**

## 8. Token Substitution Across Subject, Client, Tenant, and Business Permissions

### 8.1. Subject Mismatch: Bob's Token Used in Alice's Session

A BFF has a broken server-side token cache:

~~~text
cacheKey = "orders-api"
cacheValue = access token for Bob
~~~

When Alice makes a request, the BFF retrieves Bob's token and calls orders. The RS validates the token and returns Bob's data; the app may display the wrong user's data. This is **cross-user token substitution** caused by missing cache/session binding. Do not focus solely on attackers submitting tokens directly: **internal systems can swap tokens themselves**.

Cache keys should include **issuer, client/authorized-client registration, subject/actor, session/tenant, resource/audience, scopes, and grant/version**, as appropriate for the token type. Protect token caches and never emit raw bearer tokens in metric labels.

### 8.2. Tenant Substitution

~~~text
AT:
  iss = trusted AS
  sub = alice
  aud = orders-api
  scope = orders.read
  tenant_id = company-a

Request:
  GET /tenants/company-b/orders
~~~

If the RS checks only `scope=orders.read` without enforcing the token/principal's tenant against **actual order records**, Alice can read tenant B. A token cannot be "switched to another tenant" via a query or header:

~~~http
X-Tenant-Id: company-b
~~~

just because the client sent it. Tenant context must come from the verified token, trusted session, or domain mapping, and the RS must verify object owner/tenant in the data store. **A valid token in tenant A never grants tenant B access.**

### 8.3. Client Substitution and Machine Identity

An AS issues an AT:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "service-inventory-worker",
  "client_id": "inventory-sync",
  "aud": ["inventory-api"],
  "scope": "inventory.write"
}
~~~

This may be a **Client Credentials** service token, representing no end-user Alice. If a backend treats this token as a **user-delegated token** and permits actions "on Alice's behalf," that is a confused deputy. The RS must understand the **token grant/principal model** per the AS contract and domain authorization.

Never assume `client_id` is a user, `sub` is always a human, or a service AT is universal admin authority.

### 8.4. Same Subject Does Not Mean Same Authority

One person, Alice, can receive:

~~~text
AT1: client=employee-portal, scope=profile.read, aud=hr-api
AT2: client=finance-console, scope=invoice.approve, aud=finance-api
~~~

Having the same `sub` does not give AT1 `invoice.approve` permission. AuthZ depends on **token grant context, resource, scopes, client type/role/actor, and domain policy**.

### 8.5. Token Exchange Must Preserve Actor/Subject Boundaries

In microservices, service A receives a user AT `aud=service-a` and needs to call service B. **Never** forward that raw AT as if `aud=service-b`. When delegation/actor tracking must be preserved, consider **OAuth 2.0 Token Exchange (RFC 8693)**:

~~~text
Incoming:
  Alice AT -> service-a, aud=service-a

Token exchange request by service-a to trusted AS:
  subject_token = Alice's token
  requested resource/audience = service-b
  actor/client context = service-a (when profile supports)

Outgoing:
  New AT -> service-b
  aud=service-b
  scope constrained by policy
  subject/actor preserved and validated as agreed
~~~

Token exchange **does not automatically grant permissions**: the AS must validate the client actor, subject token, target resource, allowed scopes, and anti-escalation rules. Service B still checks token type, issuer, audience, scope, and ACL/actor semantics.

### 8.6. Identity Mapping and Pairwise Subjects

OIDC may use **pairwise `sub`** values, giving the same user different `sub` values across sectors/RPs. Never auto-merge identities across issuers/sectors based solely on email or similar `sub` strings. Incorrect mapping can cause token substitution across users or accounts that previously shared an email.

## 9. Opaque Tokens and RFC 7662 Introspection: `active=true` Is Not Enough

### 9.1. Introspection Can Return Different Metadata Per Caller

An RS can send an opaque AT to the AS per **RFC 7662**:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <authorized-resource-server-credential>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
~~~

Illustrative response:

~~~json
{
  "active": true,
  "iss": "https://auth.example.test",
  "client_id": "employee-portal",
  "sub": "alice",
  "token_type": "Bearer",
  "aud": ["hr-api"],
  "scope": "hr.profile.read",
  "exp": 1893456000
}
~~~

`active` is the **required** field in an RFC 7662 response; `iss`, `aud`, `scope`, `sub`, and other metadata are **optional per the AS/token/caller contract**. `active=true` means the AS considers the token active in the introspection context; it **does not prove** the token is meant for the querying RS or that the client has object permissions.

### 9.2. Introspection Substitution

~~~text
Token T1:
  AS knows aud=hr-api, scope=hr.profile.read.

payments-api:
  Introspects T1 with overprivileged RS credentials.
  AS returns {"active":true, "aud":["hr-api"], ...}.

BAD payments-api:
  if active then allow /payments.
~~~

Because payments skipped `aud`, it accepts a wrong-resource token even without local JWT validation. **The opaque format does not inherently prevent cross-resource token substitution.**

### 9.3. What If `aud` Is Absent from the Introspection Response?

Under RFC 7662, the AS is not required to return `aud`. Two secure approaches exist **when the contract genuinely supports them**:

1. **The AS returns `aud`/resource metadata**, and the RS checks the expected recipient.
2. **The AS binds the introspection caller to its resource**: returning `active=true` to the RS only when the token belongs to the resource that caller is authorized to query, with protected RS credentials and tested behavior.

If the AS returns `active=true` for any token from the same issuer without `aud` or trustworthy caller-to-resource binding, the RS **has no proof** the token is intended for it; fail closed or fix the AS contract. Never use a matching `scope` name as an audience substitute.

### 9.4. `token_type_hint` Is a Hint, Not Proof of Purpose

`token_type_hint=access_token` in an introspection request only helps the AS optimize lookup. An attacker can send an RT with hint `access_token`. The AS/RS must determine the actual token type; an RS must never accept an RT just because introspection returned `active=true` without a purpose contract.

### 9.5. Introspection Caches Can Also Cause Substitution

If a shared cache uses a key like:

~~~text
cache[token_fingerprint] → active=true, principal=alice
~~~

without distinguishing **issuer, authorized RS caller, expected audience, token purpose, and policy version**, an introspection result at HR can be reused at payroll. Partition caches by trust context, protect token fingerprints/raw responses, and cap positive status TTL by expiry and revocation freshness budgets.

### 9.6. Fail Closed When the AS Is Unreachable

If TLS handshake/certificate validation, client authentication, timeouts, or introspection response schema validation fail:

- Never assume `active=true` or skip audience checks.
- Use a previously approved cache **only while within freshness/expiry/security budgets**, never stale indefinitely.
- For high-risk routes requiring live validation, return a service error/deny data when verification is impossible.
- Never fall back to introspecting across unfamiliar ASs with the same raw token and RS secret.

## 10. Sender-Constrained Tokens Mitigate Replay Without Fixing Substitution Alone

### 10.1. DPoP (RFC 9449)

DPoP binds an access token to a public key; the client sends a DPoP proof JWT proving possession and binding HTTP method/URI/token per profile. The resource server checks:

- The AT was issued by the AS with `cnf.jkt` (or matching binding metadata) for the holder's public key.
- The DPoP proof signature/key matches the token binding.
- `htm`, `htu`, `iat`, `jti`, and nonce when required; `ath` when the proof accompanies an AT per profile.
- Replay cache/time window for the proof, plus the AT's audience/scope/token purpose.

**Never infer** "DPoP proof valid → AT works for every API." A proof targeting `payments-api` does not make an AT with `aud=hr-api` valid at payments; the RS must still validate `aud`, issuer, scope, and ACLs.

### 10.2. Mutual TLS Certificate-Bound ATs (RFC 8705)

With mTLS, the AS can bind a token to a client certificate (`cnf.x5t#S256` for JWT ATs or introspection metadata). The RS must verify the actual TLS client certificate and binding:

~~~text
AT.cnf["x5t#S256"] == BASE64URL(SHA256(DER(client certificate)))
~~~

Successful TLS client authentication **does not prove audience or scope**. A token issued for payroll still cannot be used at HR even by the same certificate holder. When TLS terminates at a gateway/mesh, protect the chain of trust forwarding the certificate to the RS; never trust a client-supplied `X-Client-Cert` header.

### 10.3. Sender Constraints Differ from User/Tenant Ownership

DPoP/mTLS proves **the caller holds the key/certificate** bound to the token, not that the caller owns Bob's record or another tenant. The RS still enforces domain ACLs. If an attacker steals both the token and the private key, proof-of-possession can also be impersonated; storage, rotation, and revocation controls remain necessary.

### 10.4. PKCE Is Also Not Audience Restriction

PKCE `S256` protects **authorization code exchange** at the AS. Once an AT is issued, sending it to the **wrong RS** is not stopped by PKCE. You still need **audience/resource binding**, token type checks, and API authorization. Never write "our system uses PKCE, so token substitution is impossible."

## 11. Java/Spring Security: JWT Resource Server Against Token Substitution

For `orders-api` receiving **JWS-signed JWT access tokens**, enforce at minimum:

1. Fixed/allowlisted **trusted issuer**.
2. Trusted JWKS/algorithm policy and valid **signature**.
3. Exact resource **`aud`**.
4. **Token purpose/profile**, e.g., `typ=at+jwt` if the AS follows RFC 9068.
5. `exp`, `nbf`, and `iat` as required by profile with reasonable clock skew.
6. API **granted scopes** and independent domain ACLs.

### 11.1. Basic Issuer Configuration

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://auth.example.test
~~~

In supported Spring Security versions, configuring `issuer-uri` lets the Resource Server discover JWKS from the trusted issuer and enforce corresponding default checks. **Never assume `issuer-uri` alone checks audience or distinguishes JWT ATs from OIDC ID tokens**; add explicit validators/profile policies.

### 11.2. `iss` + `aud` and Token Purpose Validator

Java/Spring Security 6.x example under a contract where **the AS issues RFC 9068 JWT ATs**:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

@Configuration
class OrdersTokenValidation {
    private static final String ISSUER =
            "https://auth.example.test";
    private static final String AUDIENCE = "orders-api";

    @Bean
    JwtDecoder ordersJwtDecoder() {
        NimbusJwtDecoder decoder = NimbusJwtDecoder
                .withJwkSetUri(
                        "https://auth.example.test/oauth2/jwks")
                // Spring versions supporting this flag:
                // let custom validator enforce the AT "typ".
                .validateType(false)
                .build();

        OAuth2TokenValidator<Jwt> issuerAndTime =
                JwtValidators.createDefaultWithIssuer(ISSUER);

        OAuth2TokenValidator<Jwt> audience = jwt ->
                jwt.getAudience().contains(AUDIENCE)
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(
                        new OAuth2Error(
                                "invalid_token",
                                "Wrong audience for orders-api",
                                null));

        OAuth2TokenValidator<Jwt> accessTokenType = jwt -> {
            Object typ = jwt.getHeaders().get("typ");
            boolean isAtJwt =
                    "at+jwt".equals(typ)
                    || "application/at+jwt".equals(typ);
            return isAtJwt
                    ? OAuth2TokenValidatorResult.success()
                    : OAuth2TokenValidatorResult.failure(
                            new OAuth2Error(
                                    "invalid_token",
                                    "Wrong JWT token type",
                                    null));
        };

        decoder.setJwtValidator(
                new DelegatingOAuth2TokenValidator<>(
                        issuerAndTime, audience, accessTokenType));
        return decoder;
    }
}
~~~

**Key points in this example:**

- `JwtValidators.createDefaultWithIssuer` handles standard claims per Spring's implementation/version, **not** audience or token-purpose policies.
- `getAudience().contains("orders-api")` checks **exact recipient membership**, not substrings or hostname prefixes.
- `typ` is trusted **only after the JWT is signature-verified** by the decoder. When the library includes built-in type verification, configure it so the type check accepts **only valid RFC 9068 AT types** and runs the custom validator.
- `validateType(false)` is a **Spring Security/Nimbus version-dependent API**; some versions lack it or handle `typ` differently. Check documentation for your exact version, adjust the builder/type verifier, and write integration tests rejecting ID tokens. **Never disable type validation and omit the custom check.**
- This illustrates policy, not a complete RFC 9068 validator. For RFC 9068 ATs, also validate **required claims/format/alg/`client_id`/lifetime** per profile and trust agreement, and restrict allowed JWS algorithms appropriately.

If the AS issues **legacy JWT ATs without `typ=at+jwt`**, build a **dedicated validator for that token type** with criteria mutually exclusive from ID tokens and other JWTs. Never lump all tokens under one weak validator.

### 11.3. Grant Permissions Only from Verified Token Scopes

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Bean
SecurityFilterChain ordersSecurityFilterChain(HttpSecurity http)
        throws Exception {
    http.authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/v1/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/v1/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll());

    http.oauth2ResourceServer(oauth ->
            oauth.jwt(Customizer.withDefaults()));
    return http.build();
}
~~~

This is an API skeleton: adapt CSRF/session/error handling for your architecture and Spring version. When a verified access token has `scope="orders.read"`, standard Spring JWT authorities mapping creates `SCOPE_orders.read`. Verify the **schema/claim-to-authorities mapping** per issuer/profile; never read permissions from query `?scope=orders.write`, raw unverified JWT payloads, or client-sent `X-Roles`.

### 11.4. Object-Level Authorization Against Cross-User/Tenant Access

~~~java
import org.springframework.security.access.prepost.PreAuthorize;

@PreAuthorize(
        "hasAuthority('SCOPE_orders.read') " +
        "and @orderPolicy.canRead(authentication, #orderId)")
public OrderView getOrder(String orderId) {
    Order order = orderRepository.findById(orderId)
            .orElseThrow();
    return OrderView.from(order);
}
~~~

`orderPolicy`, `orderRepository`, and `OrderView` are custom domain abstractions. Enable `@EnableMethodSecurity`, ensure Spring resolves the `orderId` parameter name, and have the policy read the **verified principal/tenant/client/actor** alongside the **order's tenant from the database**.

Never write:

~~~java
// Anti-pattern: scope alone is not object authorization.
if (jwt.getClaimAsString("scope").contains("orders.read")) {
    return orderRepository.findById(orderId).orElseThrow();
}
~~~

Because `contains` substring-matches `myorders.read` and skips owner/tenant checks. Parse scopes into an **exact permission set**, then enforce domain ACLs separately.

### 11.5. Multi-Issuer Token Validation

If `orders-api` supports multiple ASs, maintain a **trusted issuer registry**:

~~~text
orders-api trusted issuers:
  internal-as:
    issuer=https://auth.example.test
    allowed audience=orders-api
    allowed scopes=[orders.read, orders.write]
    allowed algorithms=[RS256]  (example)

  partner-as:
    issuer=https://partner-id.example.test
    allowed audience=orders-api
    allowed scopes=[orders.read]
    allowed client policy=[approved-partner-clients]
~~~

This is **pseudoconfiguration**, not a directly loadable Spring file. When using Spring `JwtIssuerAuthenticationManagerResolver` or multi-decoder setups, **allow only** issuers in the registry; **never** take an arbitrary issuer from an unverified JWT to auto-discover endpoints and trust it. After selecting the matching decoder from the allowlist, verify the signature, `iss`, and that issuer's audience/type/permission policy.

### 11.6. Essential Negative Tests for the Decoder

Include a **positive control**:

~~~text
JWT AT valid:
  signed by trusted AS,
  iss=expected,
  aud=orders-api,
  typ=at+jwt,
  exp valid,
  scope=orders.read
  → token layer ACCEPT, then object ACL.
~~~

Then mutate **one** property at a time:

~~~text
Same signer, aud=hr-api       → reject audience mismatch.
Same signer, typ=JWT ID token → reject token type/purpose.
Same claims, attacker key     → reject signature/trust.
Same issuer/aud, exp past     → reject expiry.
Same token, other tenant obj  → reject ACL.
~~~

If both positive and negative cases return 401 because JWKS is unreachable, the test **has not proven** audience/type validation works.

## 12. Java/Spring Security: Opaque Introspection Against Substitution

### 12.1. Configuring Trusted Endpoint / RS Credentials

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-api-resource-server
          client-secret: INJECTED_RS_INTROSPECTION_SECRET
~~~

`INJECTED_RS_INTROSPECTION_SECRET` is a placeholder; RS credentials must come from a secret manager, never committed to repos or logs. The AS restricts **which callers may introspect tokens**, and the RS trusts only the configured HTTPS endpoint—never client-supplied `iss` or URLs.

### 12.2. Enabling Opaque Token Introspection

~~~java
@Bean
SecurityFilterChain ordersOpaqueFilterChain(HttpSecurity http)
        throws Exception {
    http.authorizeHttpRequests(auth -> auth
            .requestMatchers("/v1/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .anyRequest().denyAll());
    http.oauth2ResourceServer(oauth ->
            oauth.opaqueToken(Customizer.withDefaults()));
    return http.build();
}
~~~

This configuration **replaces** the JWT `ordersSecurityFilterChain` in Section 11—**never** register both on the same matcher to compete. An opaque token has no JWT signature for the resource server to verify locally; the Spring introspector queries the AS and builds the principal/authorities per the response/profile.

### 12.3. Enforcing Audience Under the Introspection Contract

This **decorator** example assumes the AS returns `iss` and `aud` in active introspection responses:

~~~java
import java.util.Collection;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticationException;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

final class ResourceBoundIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;

    ResourceBoundIntrospector(OpaqueTokenIntrospector delegate) {
        this.delegate = delegate;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal p =
                delegate.introspect(token); // Delegate validates active.

        Object issuer = p.getAttribute("iss");
        Object audience = p.getAttribute("aud");

        if (!"https://auth.example.test".equals(issuer)
                || !audienceContains(audience, "orders-api")) {
            throw new OAuth2AuthenticationException(
                    new OAuth2Error(
                            "invalid_token",
                            "Introspection token resource mismatch",
                            null));
        }
        return p;
    }

    private boolean audienceContains(
            Object raw, String expected) {
        if (raw instanceof String s) {
            return expected.equals(s);
        }
        if (raw instanceof Collection<?> list) {
            return list.contains(expected);
        }
        return false;
    }
}
~~~

Wire it with `NimbusOpaqueTokenIntrospector` or a delegate matching your Spring version:

~~~java
@Bean
OpaqueTokenIntrospector resourceBoundIntrospector(
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
        String uri,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
        String rsId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
        String rsSecret) {

    OpaqueTokenIntrospector delegate =
            new NimbusOpaqueTokenIntrospector(uri, rsId, rsSecret);
    return new ResourceBoundIntrospector(delegate);
}
~~~

This is **illustrative Java/Spring 6.x** code requiring `@Bean`, `@Value`, and introspector imports matching your dependencies/version. Introspector builders/APIs vary across Spring releases; verify runtime docs. You must also validate **token purpose, `scope`, `exp`/`nbf` per contract**, and identity/tenant domain ACLs; this decorator illustrates **only** `iss`/`aud`.

**RFC 7662 note:** `iss` and `aud` are **optional metadata**; requiring them here is a **security contract specific to `orders-api`**. If the AS omits them yet guarantees `active=true` only for the matching RS resource (RS-specific caller restriction), you may implement an alternative **tested** policy. If neither metadata nor caller binding exists, never drop audience restriction just to make errors go away.

### 12.4. Never Use `active=true` to Synthesize Fake Permissions

Wrong:

~~~java
// Vulnerable design; do not deploy.
if (response.active()) {
    return principalWithAllScopes();
}
~~~

Instead: map only **granted scopes** from the AS-verified response; verify `aud`/resource/purpose, then enforce route permissions and ACLs. If the AS returns `scope="orders.read"`, the API must never add `orders.write` via a default "trusted internal client" role.

### 12.5. Stale Caches and Trust Context

An introspection cache entry `active=true` for token A queried by `orders-api` **must never** be reused by `payroll-api`. Cache keys/values must bind:

~~~text
AS issuer and introspection endpoint identity
authenticated RS caller identity
expected resource/audience
token fingerprint (protected; not raw log key)
token purpose and relevant profile/version
positive status TTL <= token exp and revocation budget
~~~

Partition caches by trust context, protect token fingerprints from leakage, and fail closed on AS outages—never query another AS looking for `active=true`.

## 13. Java/Spring OIDC Client: Avoiding ID Token and Principal Swapping

### 13.1. Registering the Right OIDC Provider/Client

~~~yaml
spring:
  security:
    oauth2:
      client:
        provider:
          company-op:
            issuer-uri: https://auth.example.test
        registration:
          employee-portal:
            provider: company-op
            client-id: employee-portal
            client-secret: INJECT_FROM_SECRET_MANAGER
            client-authentication-method: client_secret_basic
            authorization-grant-type: authorization_code
            redirect-uri: "{baseUrl}/login/oauth2/code/{registrationId}"
            scope:
              - openid
              - profile
~~~

Spring Security `oauth2Login` handles OIDC login and ID-token validation per configuration/version. Use only **expected issuers** from trusted registrations; never dynamically construct issuers/redirects from user emails or browser queries.

### 13.2. RP Session Key from Verified `iss` + `sub`

~~~java
import org.springframework.security.oauth2.core.oidc.user.OidcUser;

record ExternalIdentity(String issuer, String subject) {}

ExternalIdentity externalIdentity(OidcUser user) {
    String issuer = user.getIdToken()
            .getIssuer().toString();
    String subject = user.getIdToken().getSubject();
    return new ExternalIdentity(issuer, subject);
}
~~~

`OidcUser` must originate from Spring's OIDC authentication pipeline **after verifying the ID token**; never construct it manually from unverified requests. `(iss, sub)` prevents ID collisions across OPs; if account linking is supported, enforce dedicated verification/approval rather than auto-merging by `email`.

### 13.3. Checking UserInfo `sub` in Custom Integrations

If an RP uses a custom UserInfo HTTP client/cache outside Spring's provider, always check:

~~~java
String expectedSub = verifiedIdToken.getSubject();
String userInfoSub = userInfoClaims.get("sub");

if (!expectedSub.equals(userInfoSub)) {
    throw new SecurityException(
            "UserInfo subject does not match ID token");
}
~~~

Variables represent **domain data parsed from trusted sources**. This snippet illustrates only the `sub` check; the client must also protect the UserInfo endpoint/AT, TLS, issuer/session binding, consent, and cache keys. Never treat a matching email as an exception to accept a mismatched `sub`.

### 13.4. Never Put an ID Token in API `Authorization` Headers

A BFF may hold both an ID token and an OAuth AT. When calling `orders-api`:

~~~text
GOOD:
  Authorization: Bearer <access-token-for-orders-api>

BAD:
  Authorization: Bearer <OIDC-ID-token-for-employee-portal>
~~~

The application must partition its **token store by purpose/audience**, rather than keeping one global `jwt` field for all outbound calls. HTTP clients should fetch tokens through a **resource-specific authorized-client manager**/mapping instead of grabbing `idToken.getTokenValue()`.

### 13.5. Different Routes Need Different Tokens

~~~text
GET /orders:
  outgoing aud = orders-api, scope=orders.read

GET /payments:
  outgoing aud = payments-api, scope=payments.read

GET /userinfo:
  outgoing access token bound to UserInfo endpoint/OP contract
~~~

Never reuse an ID token or UserInfo AT across all APIs just because they share an OP. Where the AS supports resource indicators or token exchange, request the exact resource and let the AS enforce grants/consent policy.

## 14. Preventing Substitution When the AS Issues Tokens

Resource Servers are the final gate that must reject wrong-recipient tokens, yet the **Authorization Server** can sharply reduce misuse by issuing tokens with **exact purpose, narrow audience, and explicit grants**.

### 14.1. One Authorization Grant Does Not Authorize Every Resource

The AS receives an authorization request:

~~~text
client_id = employee-portal
requested_scope = orders.read
requested_resource = https://api.example.test/orders
authenticated_user = alice
tenant = company-a
~~~

The AS must evaluate:

- Is the client registration permitted to request `orders.read` for `orders-api`?
- Does Alice (or the service principal) hold permission to request that delegated scope?
- Do consent, admin approval, and tenant policies permit this purpose?
- Is the resource indicator on the AS's trusted list and allowed audiences?
- Are sender constraints, MFA/step-up, tight TTLs, or token exchange required?

Example output:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "alice",
  "aud": ["orders-api"],
  "client_id": "employee-portal",
  "scope": "orders.read",
  "tenant_id": "company-a",
  "exp": 1893456000
}
~~~

The AS must not issue:

~~~json
{"aud":["orders-api","payments-api","admin-api"],"scope":"*"}
~~~

merely because all APIs belong to one organization. If business requirements genuinely demand multi-audience/broad scopes, document an explicit threat model and policy—never use it as the default.

### 14.2. Define Mutually Exclusive Token Profiles

AS design should include a matrix:

| Token Profile | Intended Recipient | Required Binding | Must Never Be Used At |
| --- | --- | --- | --- |
| OIDC **ID token** | RP with registered `client_id` | `iss`, `sub`, `aud=client_id`, timestamps, `nonce` when used | OAuth resource APIs |
| OAuth **JWT AT** | One or a few AS-permitted RSs | `iss`, `aud=resource`, `typ=at+jwt` per RFC 9068, scope, expiry | RP as ID token; AS client auth |
| OAuth **opaque AT** | RS verifying via trusted introspection | `active` + issuer/aud/purpose/scopes per contract | Endpoints lacking resource binding |
| OAuth **RT** | AS token endpoint | Client/grant/session/token-family binding, rotation/revocation | RS or browser logout URL |
| **Client assertion JWT** | AS token endpoint | Client identity + token endpoint audience + lifetime/`jti` | Resource APIs |
| **Logout Token** | RP back-channel logout endpoint | OP issuer + RP audience + logout event + replay controls | Business API endpoints |

Profile separation can use **explicit JWT typing, distinct keys/keysets where appropriate, distinct endpoints, required claims, and separate validators**. Sharing a signing key across token types makes **purpose checks** even more critical; never replace them with one generic `verifySignature()`.

### 14.3. Spring Authorization Server Example for Audience Issuance

In Spring Authorization Server, an `OAuth2TokenCustomizer<JwtEncodingContext>` can populate claims for **JWT access tokens**. This conceptual example uses an organization-implemented domain policy to select the audience:

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.core.OAuth2TokenType;
import org.springframework.security.oauth2.server.authorization.token.JwtEncodingContext;
import org.springframework.security.oauth2.server.authorization.token.OAuth2TokenCustomizer;

@Bean
OAuth2TokenCustomizer<JwtEncodingContext> tokenAudienceCustomizer(
        ApprovedResourcePolicy policy) {

    return context -> {
        if (!OAuth2TokenType.ACCESS_TOKEN.equals(
                context.getTokenType())) {
            return; // Do not rewrite ID tokens as access tokens.
        }

        String resourceAudience = policy.resolveApprovedAudience(
                context.getRegisteredClient(),
                context.getPrincipal(),
                context.getAuthorizedScopes(),
                context.getAuthorizationGrantType());

        context.getClaims().audience(
                List.of(resourceAudience));
        context.getJwsHeader().type("at+jwt");
    };
}
~~~

`ApprovedResourcePolicy` is an **illustrative business component you must implement yourself**, not a built-in Spring API. It **must never** echo an audience straight from an unchecked caller-supplied field. It must enforce client registration, AS-verified requested resources, tenant/subject/actor, and approved scope mappings. The code also depends on your **Spring Authorization Server version** and `JwtGenerator`; check framework type/header builders, token-specific customizers, and write integration tests.

**Never** use the same customizer to write `typ=at+jwt` onto ID tokens: ID tokens have their own profile and recipients. An issuer emitting wrong `typ` or `aud` creates a token substitution vulnerability at the source.

### 14.4. Opaque ATs Also Need Resource Binding at the AS

If an AS issues an opaque AT for `orders-api`, server-side metadata must still track `client_id`, granted scopes, subject, resource/audience, expiry, revocation state, and token purpose. Introspection by caller `orders-resource-server` must return **sufficient proof** (metadata or AS-authorized RS context) so the RS never accepts a token issued for `payments-api`.

Opaque tokens hide claims from the token holder; they **do not eliminate audience design requirements**.

### 14.5. Token Exchange Must Prevent Delegation Escalation

In RFC 8693 Token Exchange, the AS receives `subject_token` and optionally `actor_token`/requested target resource per profile. Just because service A presents a valid input token does not mean the AS should issue `aud=admin-api`/`scope=admin.write`. The AS must:

~~~text
require subject token verified, correct issuer/type/audience semantics
require requesting client/service identity authorized for exchange
require actor/subject delegation contract (if applicable)
require target audience/resource is allowed for that client and subject
require output scope cannot exceed approved delegation policy
issue token with correct purpose, audience, actor/subject claims
record audit of who acted for whom, to which resource
~~~

Without user delegation/actor proof, use an app-only token under a **separate policy** and never claim Alice consented. A privileged service account is never a "token substitution fallback" when a user token is denied by an RS.

### 14.6. Separate Keysets vs. `typ`?

**Distinct keys/keysets** make cross-profile substitution harder, though not every AS mandates separate keys per token purpose. Regardless of key layout, **recipient validators must still check type/audience/issuer/scope**. Changing keysets while dropping `aud` still leaves cross-resource substitution open among APIs sharing a keyset.

### 14.7. Token TTL and Revocation Do Not Replace Audience

An AT with a 2-minute `exp` still must not work at the wrong API. An opaque AT returning `active=true` from introspection also must not work at the wrong API. TTL/revocation govern **when a credential remains valid**, while audience/type govern **where and why it may be used**; both are required.

## 15. Gateways, Service Meshes, and Caches: Where Systems Accidentally Swap Tokens

### 15.1. Anti-Pattern: Gateway Checks Signature, Then Forwards Raw Token Unchanged

~~~text
Browser/client → API Gateway → hr-service
                         └──→ payroll-service

Gateway receives AT with aud=hr-api.
Gateway checks only iss/signature.
Gateway forwards AT to payroll-service.
Payroll trusts gateway and ignores aud/scope.
~~~

This risk persists even when the gateway and services communicate over TLS. TLS secures the transport hop; it **does not** alter the AT's authority.

### 15.2. Two Safer Architectures

**Option A — Each RS validates the final AT:**

~~~text
Gateway verifies/filters request as needed.
Service-A verifies AT intended for Service-A.
Service-B verifies AT intended for Service-B.
AS issues audience-restricted ATs.
~~~

**Option B — Gateway as security enforcement point with dedicated authentication:**

~~~text
Gateway verifies external AT audience, scope and route policy.
Gateway invokes downstream using authenticated service identity
or a new internal audience-bound delegated token.
Downstream verifies gateway identity/claims over protected trust link.
Downstream applies object/tenant ACL.
~~~

Option B is safe only with a **clear threat model**, protected gateway-to-service trust/headers, policy propagation, service isolation, and zero direct gateway bypass paths. Browser-sent `X-User-Id` headers must never be trusted.

### 15.3. HTTP Headers and Certificate Forwarding

When mTLS terminates at a gateway, downstream services may receive principal/cert fingerprints via metadata/headers. If a request contains:

~~~http
X-Client-Cert: <attacker-selected-cert>
X-Authenticated-User: admin
X-Tenant: company-b
~~~

and downstream trusts client-supplied headers, an attacker can perform **identity/token-binding substitution**. The gateway must **strip/overwrite untrusted headers**, passing verified identity over an authenticated/integrity-protected channel or internal signed assertion per contract; downstream must trust headers only from controlled network/identity boundaries.

### 15.4. Flawed Token Cache Keys Can Swap Users

Wrong:

~~~java
// Anti-pattern: all users share one token for orders-api.
Map<String, String> tokenCache = new HashMap<>();
tokenCache.put("orders-api", aliceAccessToken);
// Later Bob's session gets Alice's token.
~~~

Right in principle: authorized-client/token stores must include **tenant, user/service subject, issuer, client registration, resource/audience, granted scopes, and grant/session identity** in partition keys as needed. Never use a global `lastToken` singleton across the app or a Redis key keyed solely by `scope`.

### 15.5. Retry/Job Queues and Token Swapping

A job queue message contains:

~~~json
{
  "job_id": "job-1009",
  "tenant_id": "company-a",
  "user_ref": "alice",
  "target_api": "orders-api"
}
~~~

The worker must not grab **the process's latest AT** to call the API. It must resolve the job's **approved authorization context**, matching the right actor/tenant/resource/scopes and isolated token store. If a job executes after user logout or grant revocation, evaluate policy/RT lifecycle rather than borrowing another user's token to keep the job running.

### 15.6. Service Mesh Identity Does Not Replace OAuth Token Audience

SPIFFE/mTLS workload identity proves which Pod/service is calling, not that Alice consented to viewing orders or that the AT targets the right resource. Mesh authorization adds a valuable trust layer; OAuth token purpose/audience and domain ACLs remain necessary whenever APIs execute user-delegated operations.

### 15.7. Protecting Tokens When Exchanging or Proxying

- Send ATs only to approved HTTPS hosts/resources; never auto-follow redirects carrying `Authorization` to another host.
- Never write ATs/ID tokens/RTs into request logs, HTTP traces, crash dumps, URLs, or analytics.
- Prevent shared/CDN/proxy caching of raw token responses.
- Separate outbound HTTP clients by resource/registration or verify the **selected AT audience** before sending.
- When a token is revoked or an account switches, invalidate caches for the exact user/grant/tenant so old tokens never bleed into a new session.

## 16. Six Concrete Exploitation Scenarios and Diagnosis

### Scenario A: Confusing an ID Token for an OAuth Access Token

**Context:** Alice logs into `employee-portal` via OIDC. The RP holds an ID token (`aud=employee-portal`) and an AT (`aud=orders-api`). A developer calls:

~~~http
GET /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <OIDC-ID-token>
~~~

`orders-api` checks only OP signature/expiry and allows it.

**Root cause:** Cross-token-type substitution: a JWT authentication assertion was accepted as an API authorization credential.

**Fix:** The RS must enforce the **OAuth AT profile**, expected audience, and scope; the RP outbound client must select the AT matching the resource. Add a test: "valid ID token rejected at API," even when ID token and AT share issuer and signing key.

### Scenario B: HR AT Accepted at Payroll

**Context:** A client holds `hr.profile.read` and an AT with `aud=hr-api`. It sends that token to `payroll-api`. Payroll checks the signature, sees `sub=alice`, infers Alice is authenticated, and serves salary records.

**Root cause:** Cross-resource token substitution/confused deputy; `sub` and signature do not prove recipient or authorization.

**Fix:** Payroll must check `aud=payroll-api`, `scope=payroll.read`, and payroll-specific role/tenant/object policies. The AS issues narrow-audience tokens, and the client obtains a fresh token via an approved grant/resource.

### Scenario C: OIDC UserInfo Returns Bob for Alice's Session

**Context:** An RP keys its UserInfo cache off a global access token pool. Alice's ID token has `sub=alice`, yet the UserInfo response returns `sub=bob`. Because the emails match, the RP merges Bob's profile into Alice's session.

**Root cause:** Subject substitution from a flawed session cache and skipped OIDC UserInfo `sub` matching.

**Fix:** Compare UserInfo `sub` for **exact equality** against the ID token `sub`, rejecting mismatches; key caches by issuer/subject/grant/session, never email. Check privacy controls since Bob's PII may have been exposed.

### Scenario D: Opaque Introspection Returns `active` for the Wrong Audience

**Context:** `payments-api` sends opaque token T1 to the AS. The AS returns:

~~~json
{"active":true,"aud":["inventory-api"],"scope":"read"}
~~~

Payments checks `active` and permits `GET /payments`.

**Root cause:** The RS lacks an audience/resource contract. Opaque format does not prevent token substitution.

**Fix:** The RS must validate `aud`/scope/type strictly, or AS introspection must bind RS callers to their resources. Add negative tests with wrong audience and `active=true`.

### Scenario E: Gateway Converts a User AT into Service-Admin Permission

**Context:** Alice requests an invoice update, though her user token lacks `invoice.approve`. The gateway uses its own `client_credentials` token (`finance.admin`) to call downstream, reasoning "the gateway is trusted first-party."

**Root cause:** Confused deputy and actor/principal substitution. Service authority replaced delegated user permission.

**Fix:** Never fall back to app-only admin credentials when a user lacks permission. When delegation is required, use RFC 8693 Token Exchange or a policy-approved on-behalf-of model with explicit actor/subject, audience/service restrictions, and domain authorization.

### Scenario F: Trusted Partner Issuer Allowed to Grant Any Scope

**Context:** An API trusts AS-Internal and AS-Partner. A partner token is validly signed with `iss=partner` and `aud=orders-api`, yet the partner is permitted only `orders.read`. A JWT carrying `scope=orders.write` from the partner is accepted because the validator trusts "the scope looks valid."

**Root cause:** Issuer trust was mistaken for blank-check scope authority; policy failed to bind **issuer × client × scope/resource**.

**Fix:** Enforce issuer-specific scope/actor/tenant policies, AS integration contracts, and tests. If a partner is unauthorized to grant write scopes, reject even when validly signed by the partner's key.

## 17. Token Substitution Test Matrix (75 Cases)

Test environment setup:

- **Two Authorization Servers / OpenID Providers:** AS-Internal and AS-Partner, distinct keys/JWKS; one deliberate `kid` collision case.
- **Two OAuth Resource Servers:** `orders-api` and `payments-api` sharing an AS trust context, plus `hr-api` or an equivalent logical resource.
- **Two OIDC clients/RPs:** `employee-portal` and `partner-portal`, with two independent browser authorization transactions (`state`/`nonce`).
- **Test-only** RFC 9068 JWT ATs, OIDC ID tokens, opaque ATs, RTs, client assertions, logout tokens, DPoP proofs, and mTLS-bound tokens.
- Users Alice/Bob, tenants `company-a`/`company-b`, service principal, token exchange/gateway paths.
- Test signers/key stores, fake clock, programmable AS introspection, cache store, and controllable network failures.

Track **token validation results** separately from **domain authorization results**. Testing a wrong audience requires a **properly signed, unexpired** token; if a test gets 401 simply because the signer is wrong or JWKS is unreachable, it **does not prove audience validation works**.

| ID | Test Scenario | Expected Outcome |
| --- | --- | --- |
| S01 | Validly signed JWT AT, `iss=trusted`, `aud=orders-api`, `typ=at+jwt`, scope `orders.read` | Token layer **accepts**, then object ACL runs |
| S02 | Exact same valid AT from S01 sent to `payments-api` | Payments **rejects wrong audience** |
| S03 | AT `aud=payments-api`, scope `orders.read`, sent to orders | Orders rejects; scope does not replace audience |
| S04 | Validly signed AT missing `aud` when required by profile | RS rejects |
| S05 | AT `aud=["orders-api","payments-api"]` intentionally permitted by AS | Each RS confirms itself in array; never auto-accepts a third API |
| S06 | AT `aud=["orders-api"]` sent to similarly prefixed `order-service-evil` | Reject; exact match, no substring/prefix |
| S07 | AT `aud=https://api.example.test/orders` sent to `/payments` | Reject if expected recipient differs |
| S08 | API uses `startsWith("api.example.test")` instead of exact match | Test detects faulty audience acceptance |
| S09 | AT with right issuer/audience but `scope=orders.read` calls write | `403`/`insufficient_scope` per policy |
| S10 | AT `scope=myorders.read` on route requiring `orders.read` | No substring scope matching |
| S11 | AT with right aud/scope, user does not own order | Object ACL denies |
| S12 | AT with right aud/scope, order belongs to tenant B, token tenant A | Tenant ACL denies |
| S13 | Caller sends `X-Tenant: company-b` to override token tenant A | Never overrides trusted tenant policy |
| S14 | Alice's AT accidentally cached in Bob's session | Test catches cross-user token substitution |
| S15 | Two different clients for same subject Alice with distinct audiences/scopes | Never merge permissions solely by `sub` |
| S16 | Service Client Credentials AT sent to user-only route | Reject when domain requires delegated user identity |
| S17 | OIDC ID token with valid issuer/signature, `aud=employee-portal`, sent to orders | RS rejects wrong token type/purpose |
| S18 | Unexpired ID token with `typ=JWT` signed by same AS as JWT AT | RFC 9068 RS validator rejects |
| S19 | Active opaque refresh token sent as bearer to API | RS rejects wrong token purpose |
| S20 | Validly signed JWT refresh token sent to RS | RS never accepts as OAuth AT |
| S21 | JWT client assertion with `aud=AS token endpoint` sent to orders | RS rejects despite valid signature |
| S22 | OIDC Back-Channel Logout Token sent to business API | RS rejects event/purpose token |
| S23 | DPoP proof JWT sent as Bearer AT | RS never treats proof as access token |
| S24 | Attacker-crafted `typ=at+jwt` JWT with invalid signature | Reject at cryptographic validation |
| S25 | Validly signed JWT AT with `typ=JWT` when profile requires RFC 9068 | Reject token type/profile |
| S26 | Validly signed JWT AT with `typ=application/at+jwt` per profile | Accept type if remaining checks pass |
| S27 | JWT `alg=none` | Reject in signed AT profile |
| S28 | JWT `alg` switched to non-allowlisted algorithm | Reject; prevent algorithm confusion |
| S29 | JWT signed by attacker with key outside trusted JWKS | Reject |
| S30 | JWT header `jku=https://attacker.example.test/jwks` | RS never fetches attacker key |
| S31 | JWT `kid` matches trusted key ID yet key belongs to another issuer | No cross-issuer key reuse |
| S32 | JWT signed by AS-Partner claiming `iss=AS-Internal` | Reject key/issuer mismatch |
| S33 | JWT validly signed by AS-Partner with `aud=orders-api`, unauthorized `scope=orders.write` | Reject per issuer-specific scope policy |
| S34 | AS-Partner JWT with `scope=orders.read` and permitted client/tenant | Positive control passes per partner policy |
| S35 | Unknown `iss` in JWT and untrusted discovery URL | Never auto-discover and trust; fail closed |
| S36 | Token with new `kid` while trusted JWKS temporarily out | Reject if unverifiable with trusted keys |
| S37 | JWT `exp` in the past | Reject expiry despite valid issuer/aud |
| S38 | JWT `nbf` in the future | Reject not-before violation |
| S39 | Highly anomalous JWT `iat` per AS profile policy | Reject if violating configured lifetime/`iat` controls |
| S40 | OIDC RP login receives ID token with matching `iss`, `aud=client-X`, transaction X nonce | RP establishes session after all checks |
| S41 | Bob/transaction B's ID token substituted into Alice/transaction A's callback | Reject token/session/nonce/state mismatch |
| S42 | RP sent nonce N-A, ID token returns nonce N-B | Reject |
| S43 | Multi-issuer callback from OP-B hits transaction expecting OP-A | Reject issuer/mix-up |
| S44 | ID token `aud` omits RP's client ID | Reject |
| S45 | ID token with multiple `aud` and wrong `azp` per OIDC rule | Reject per OIDC profile |
| S46 | ID token validly signed by OP with expired `exp` | Reject login |
| S47 | UserInfo `sub=bob` in session with ID token `sub=alice` | RP rejects UserInfo response |
| S48 | UserInfo `sub` matches, email claim missing | RP handles missing claim without inferring permissions |
| S49 | OP-B email matches OP-A, different `(iss, sub)` | Never auto-link/take over local account |
| S50 | Pairwise `sub` differs across sectors/clients | Never merge identities by guessing email/sub |
| S51 | Opaque AT `active=true`, `aud=orders-api`, valid scope | Orders accepts token layer, then ACL |
| S52 | Opaque AT `active=true`, `aud=payments-api`, sent to orders | Orders rejects wrong audience |
| S53 | Introspection `active=true` missing `aud` under mandatory contract | RS rejects for lack of recipient proof |
| S54 | AS enforces RS-specific introspection binding without returning `aud` | RS accepts **only when** contract and positive/negative tests prove caller-to-resource restriction |
| S55 | Introspection HTTP 200 `active=false` | RS rejects |
| S56 | Introspection returns `active` as string `"true"` or malformed JSON | RS rejects malformed schema |
| S57 | Wrong RS introspection credentials, AS returns 401 | Fail closed; never auto-assume `active=true` |
| S58 | AS introspection timeout / bad TLS certificate | Fail closed per cache freshness policy |
| S59 | RT introspected with `token_type_hint=access_token` | Never treat RT as AT |
| S60 | Shared cache reuses `active=true` introspection from HR at payments | Test detects trust-context cache poisoning |
| S61 | User/client grant revoked while stale positive cache exists | Blocked once TTL/freshness budget expires; measure SLA |
| S62 | Client requests `resource=payments-api` when registered only for orders | AS rejects resource escalation |
| S63 | AS issues AT `aud=orders-api`, right scope from approved resource request | Positive grant/token issuance |
| S64 | AS accidentally issues `aud=*`/all-APIs from arbitrary client request | Policy test fails; block blanket audiences |
| S65 | Service A forwards raw AT `aud=service-a` to service B | Service B rejects; no trusted network bypass |
| S66 | Token Exchange issues new AT `aud=service-b` per actor/subject policy | Service B accepts if scope/ACL/issuer valid |
| S67 | Token Exchange requests `admin.write` exceeding subject/client grant | AS rejects privilege escalation |
| S68 | Gateway receives spoofed `X-Authenticated-User: admin` from browser | Gateway strips/overwrites; downstream ignores untrusted headers |
| S69 | DPoP-bound AT + valid `htm`/`htu`/key proof, yet wrong AT audience | RS rejects |
| S70 | DPoP AT `cnf.jkt` mismatches proof key | RS rejects sender binding |
| S71 | DPoP proof `jti` replayed within window | RS blocks proof replay per policy |
| S72 | mTLS-bound AT with right `aud` yet wrong certificate fingerprint | RS rejects sender binding |
| S73 | mTLS certificate matches fingerprint yet AT `aud=other-api` | RS rejects audience |
| S74 | Valid PKCE S256, yet client sends issued AT to wrong resource | Wrong-resource RS rejects; PKCE does not replace `aud` |
| S75 | API logs/metrics contain raw ID token/AT/RT/Authorization or UserInfo PII | Security test detects and remediates |

### 17.1. Positive/Negative Pairs to Prove Expected Audience

~~~text
Test setup:
  Trusted issuer = AS-A.
  Signing key = trusted K-A.
  Token purpose = JWT AT (typ=at+jwt).
  Clock = fixed, token not expired.
  Scope = orders.read.

Positive:
  aud=orders-api -> accepted at token validation layer.

Negative:
  Same claims and signer; change ONLY aud=payments-api.
  -> orders-api must reject.
~~~

If both cases fail due to misconfigured issuer, the test does not prove audience validation. If both pass, the API has a **token substitution vulnerability**.

### 17.2. Positive/Negative Pairs to Prove Token Purpose

~~~text
Positive:
  JWT AT signed by trusted AS, typ=at+jwt,
  aud=orders-api, scope=orders.read.
  → token layer ACCEPT.

Negative:
  OIDC ID token signed by the SAME AS/key,
  aud=employee-portal, purpose=authentication.
  → orders-api REJECT.

Negative:
  JWT client assertion signed by an allowed client key,
  aud=AS token endpoint.
  → orders-api REJECT.
~~~

Checking only signatures against the same JWKS while omitting audience/type is flawed. Different JWTs may use distinct trust/key stores, yet tests must prove **intended profile validation** rather than simple parse errors.

### 17.3. Positive/Negative Opaque Introspection

~~~text
AT-O:
  active=true, aud=orders-api, scope=orders.read
  → accepted at orders token layer.

AT-P:
  active=true, aud=payments-api, scope=payments.read
  → rejected at orders token layer.

AT-R:
  active=false
  → rejected everywhere.
~~~

**Testing an AS with missing `aud`:** If the AS contract guarantees RS-specific `active`, introspecting a payments token using **orders RS credentials** must return inactive/insufficient metadata. If the AS returns active to payments while omitting audience metadata for orders, the contract is weak and must be fixed.

### 17.4. Testing OIDC Session Mix-Up Across Two Browser Transactions

~~~text
Start T-A for Alice:
  state=S-A, nonce=N-A, issuer=AS-A, client=portal
Start T-B for Bob:
  state=S-B, nonce=N-B, issuer=AS-A, client=portal

Positive:
  Callback A + verified ID token A with nonce N-A
  → authenticate Alice.

Negative:
  Callback A + verified ID token B with nonce N-B
  → reject token/session mismatch.

Negative:
  Callback A + ID token from AS-B
  → reject wrong issuer.
~~~

Never treat matching `sub` alone as proof an ID token belongs to the right login transaction. Test `state`/PKCE/`nonce` at each layer to confirm exactly which validator rejected it.

### 17.5. Testing Gateways and Delegation

~~~text
Service A receives: AT aud=service-a, scope=read.
Service A tries:    forward original AT to service-b.
Expected:           Service B rejects wrong audience.

Service A exchanges token with trusted AS for service-b.
AS checks subject/actor/target/scope policy.
New AT aud=service-b, scope constrained.
Expected:           Service B accepts token layer,
                    then evaluates its own ACL.
~~~

Also verify service A **cannot borrow a service-admin token** to bypass user denials, and that browser-spoofed identity headers are never trusted. API gateways, mTLS, and service meshes do not widen token audience.

### 17.6. Test Matrix Must Also Verify Fail-Closed Behavior

During JWKS timeouts, introspection outages, or unavailable policy stores:

- Never accept unverified JWT/opaque tokens.
- Never randomly switch to another issuer.
- Never drop `aud` or `typ` checks to reduce 401 rates.
- Never serve cached user B's token to user A.
- Never return sensitive data; HTTP status may be 401 or 503 depending on failure source and API contract.

Never equate "unverifiable due to infrastructure failure" with "token verified by AS as invalid"—yet **neither permits executing the action**.

## 18. Operations: Detecting Substitution and Controlling Trust-Boundary Changes

Token substitution does not always look like an obvious attack. It may stem from a **token cache bug**, a gateway deployment shifting audience mappings, or a new AS integration bug. Therefore, emit telemetry **granular enough to distinguish rejection reasons** without logging secrets.

### 18.1. Recommended Metrics

| Illustrative Metric | Meaning | Actionable Signal |
| --- | --- | --- |
| `token_validation_invalid_audience_total` | AT hit wrong recipient API | Cross-resource forwarding, client config drift, or attack |
| `token_validation_wrong_type_total` | ID token/RT/assertion used as AT | Cross-JWT confusion, client bug |
| `token_validation_wrong_issuer_total` | Token from unfamiliar or unapproved issuer | AS mix-up, misconfigured trust registry |
| `token_validation_signature_error_total` | Invalid signature/algorithm/key | Forgery, key rotation issue, parser config |
| `token_validation_expired_total` | Expired AT | Clock skew, stale token cache, or user behavior |
| `token_introspection_active_false_total` | Inactive opaque token | Revocation, expiry, token theft/replay |
| `token_introspection_wrong_resource_total` | Introspection active yet wrong resource metadata | AS contract or caller binding flaw |
| `oidc_nonce_mismatch_total` | ID token outside login transaction | Session mix-up, token injection |
| `oidc_userinfo_sub_mismatch_total` | UserInfo subject mismatches verified ID token | Cache/session leak, OP integration bug |
| `cross_tenant_access_denied_total` | User/token attempted cross-tenant access | Tenant isolation working; inspect patterns |
| `service_token_in_user_route_denied_total` | App-only authority hit route requiring delegated user | Confused-deputy regression |
| `dpop_proof_binding_error_total` | Proof key/HTM/HTU/ATH mismatches AT | Stolen token/proof misuse |
| `mtls_token_binding_error_total` | Client cert fingerprint mismatches token `cnf` | Proxy header/cert substitution |
| `jwks_unknown_kid_total` | Key ID absent from trusted issuer set | New rotation or forged token |
| `token_cache_subject_mismatch_total` | Outbound token mismatches principal session/job | Severe cache isolation/privacy incident |

These metric names are **illustrative**, not standardized framework metric names. Avoid labels containing raw ATs/RTs/ID tokens, emails, personal `sub` values, arbitrary long scopes, or ultra-high-cardinality `jti` values. Use **issuer registration ID, API route, reason code, policy version, and opaque correlation ID**; protect data retention and audit access.

### 18.2. Distinguishing Attacks from Integration Bugs

| Signal | Potential Integration Bug | Potential Attack |
| --- | --- | --- |
| Spike in wrong-audience requests after a BFF deploy | BFF picking wrong authorized client/token | Attacker probing tokens from another API |
| ID tokens hitting API endpoints | Developer mistook ID token for AT | Deliberate credential substitution |
| Unknown `kid` spike during key rotation | Stale JWKS cache | Attacker probing unfamiliar keys/`jku` |
| UserInfo `sub` mismatch | Cache key missing subject or response mix-up | Token/session hijacking |
| Partner issuer granting unexpected write scopes | AS mapping contract drift | Partner client attempting privilege escalation |
| Persistent DPoP proof key mismatches | Client key lifecycle bug | Token/key theft or replay |
| Rising cross-tenant denials | Broken tenant routing post-deploy | Enumeration/exfiltration attempt |

**Do not infer intent from a single HTTP 401.** Whether bug or attack, token validation must **fail closed**; only alerting, customer support, and incident escalation differ.

### 18.3. Auditing a Rejection Decision Safely

~~~json
{
  "event": "resource_token_validation",
  "decision": "DENY",
  "reason": "AUDIENCE_MISMATCH",
  "resource": "orders-api",
  "trusted_issuer_ref": "internal-as",
  "claimed_issuer_ref": "internal-as",
  "token_profile": "jwt-at",
  "expected_audience": "orders-api",
  "policy_version": "2026.11",
  "correlation_id": "<opaque-request-correlation>"
}
~~~

This JSON is a **sample application audit event**, not a standardized OAuth response. Never log `Authorization`, full decoded JWT payloads, ID tokens, opaque tokens, RTs, session cookies, DPoP private keys, or UserInfo PII.

For unverified tokens, **never treat `iss`/`aud` claims as ground truth in audits**; if recording signals, clearly label them as *untrusted claimed values* or use safe normalized/hashed labels. Never put attacker-controlled URLs straight into metric labels.

### 18.4. Incident Response When Token Substitution Is Discovered

1. **Block continued abuse** at affected RSs: fix validation/route policies, fail closed, disable insecure fallbacks.
2. Classify what was wrongly accepted: wrong-audience AT, ID token as AT, active opaque token for wrong resource, cross-user/tenant token, or unknown issuer.
3. Scope the affected timeframe, clients, issuers, audiences, token profiles, and records/tenants using **protected audit metadata**.
4. Check if raw ATs/RTs/ID tokens leaked into logs/caches/gateways; purge or restrict access per incident policy.
5. Revoke grants/tokens and rotate keys/RS credentials **when warranted by evidence/need**, without blindly rotating every key without blast-radius analysis.
6. For unexpired access tokens, apply denylists, status checks, introspection, or TTL enforcement per revocation SLA.
7. Audit downstream services, gateways, trusted headers, cache entries, and permissions for secondary bypasses.
8. Add positive/negative regression tests **using the same token with only one trust property altered**.
9. Perform a canary rollout monitoring wrong-audience/wrong-type rejections, authorization denies, and latency.
10. Execute privacy/incident/notification obligations if sensitive data may have been accessed improperly.

### 18.5. Changing Issuers or Audiences Carries ACL-Level Risk

When adding a new AS, such as a partner AS:

~~~text
BEFORE:
  orders-api trusts AS-A, scope orders.read.

AFTER (risky):
  orders-api trusts AS-A + AS-B,
  accepts any scope the two issuers put in JWT.
~~~

Adding an issuer **is not merely adding a JWKS URL**. Approve **which audiences, tenants/clients, roles/scopes, and session/principal models AS-B is trusted for**, alongside corresponding revocation and incident processes.

When migrating audience from `orders-api` to `api.example.test/orders`, **coordinate AS issuance, client requests, RS expected audience, gateway routing, opaque introspection contracts, and cache invalidation**. Never temporarily disable audience checks during migration without a documented migration policy and risk sign-off.

### 18.6. Load/Availability Is Never an Excuse to Drop Purpose Checks

During JWKS outages or slow introspection, mitigate latency via cached trusted keys, bounded caches, single-flight coalescing, backoff, and circuit breakers. **Never**:

~~~text
if (isInternalIP) acceptAnySignedJwt();
if (introspectionDown) acceptAllOpaqueTokens();
if (audMismatch) fallbackToDefaultScope("read");
if (oidcNonceMismatch) trustEmailAnyway();
~~~

Such fallbacks turn infrastructure glitches into **substitution vulnerabilities**. Return appropriate service errors when verification is impossible, and hold policy invariants firm for sensitive operations.

## 19. Production Checklist: Token Substitution Defense-in-Depth

### 19.1. Token Trust and Cryptography

1. **Trusted issuers:** Fixed/allowlisted registry per RP/RS/tenant? No dynamic trust from token input?
2. **Signing keys:** JWKS fetched from issuer/TLS-verified metadata/endpoints? Never following untrusted `jku`/`x5u`?
3. **Algorithms:** Allowlist enforcing exact key types, no `alg=none` or algorithm confusion?
4. **Issuer-specific keys:** `kid` resolved strictly within the right issuer keyset, no global `kid`-only key cache?
5. **Expiry:** `exp`/`nbf`/`iat` validated per profile with bounded clock skew?
6. **Rotation:** Fail-closed/incident procedures for JWKS refreshes, unknown `kid`s, and compromised keys?
7. **Token format:** JWT JWS, JWE, opaque, and proprietary tokens handled with exact profiles?

### 19.2. Token Purpose and Recipient

8. **Type:** RS accepts only OAuth ATs, rejecting ID tokens/RTs/client assertions/logout tokens/DPoP proofs?
9. **Explicit typing:** Under RFC 9068, `typ=at+jwt`/`application/at+jwt` validated accurately for your framework version?
10. **Audience:** RS expected `aud` configured independently of the token and matched strictly?
11. **Resource indicators:** AS validates `resource` per client/user/tenant policy rather than granting arbitrary client-requested audiences?
12. **Scope:** Granted scopes in tokens/introspection parsed into sets and matched exactly, never substrings?
13. **Token purpose contract:** Legacy JWT ATs lacking `typ` have validators reliably excluding ID tokens/client assertions?
14. **Opaque introspection:** `active=true` paired with `aud`/purpose metadata or tested RS-specific caller binding?
15. **Multi-audience:** Evaluated blast radius of multi-API ATs and least-privilege alternatives?
16. **Issuer-by-scope:** Restricted which issuers/clients may grant which scopes/resources without merging role semantics carelessly?

### 19.3. OAuth/OIDC Clients and Subjects

17. **Authorization transaction:** `state`/PKCE/expected issuer/registered redirects enforced by the RP?
18. **OIDC ID token:** RP checks signature/issuer/audience/expiry/nonce and `azp` where applicable?
19. **UserInfo:** UserInfo `sub` must equal ID token `sub`, never overridden by matching email?
20. **External identity:** Keyed by verified `(iss, sub)`, never using email as an immutable account key?
21. **Account linking:** Dedicated proof/approval/tenant policy when linking identities across OPs?
22. **Token storage:** ATs/RTs/ID tokens partitioned by client/user/session/tenant/resource/purpose?
23. **Outbound calls:** BFF retrieves the **resource-matched** token rather than a global `lastToken` or `idToken`?
24. **Public clients:** SPAs/native apps use Code+PKCE rather than embedded static secrets for client auth?

### 19.4. Downstream Delegation and Sender Constraints

25. **Gateway audience:** Gateway/RS enforces explicit route-to-resource policies rather than "one token for all"?
26. **Trusted headers:** Gateway strips/overwrites user-supplied identity/cert/tenant headers?
27. **Downstream APIs:** Services accept internal tokens/identities over protected authenticated channels and still check ACLs?
28. **Token exchange:** AS checks subject/actor/client/target/scopes before issuing downstream ATs?
29. **App-only vs. delegated:** Client Credentials service tokens never act as user-delegated admins?
30. **DPoP:** `cnf`/proof key, `ath`/`htm`/`htu`/`jti`/timestamps/nonce validated when required by profile?
31. **mTLS:** `cnf.x5t#S256` matched against the actual authenticated client cert; never trusting spoofed headers?
32. **Recipient after PoP:** Even with valid sender proof, RS still verifies `aud`, scope, and tenant/object ACLs?

### 19.5. Availability, Caches, and Monitoring

33. **RS credentials:** Proper introspection auth/authz, TLS, and token/PII privacy?
34. **Cache partitioning:** Token/JWKS/introspection/authorization caches separate issuer, RS, user/actor, tenant, and resource?
35. **Cache TTL:** Positive introspection caches stay within `exp`/revocation budgets; never stale indefinitely?
36. **Fail closed:** JWKS outages, introspection timeouts, and malformed tokens never bypass validators?
37. **Negative tests:** Cover wrong `aud`, wrong `typ`, wrong issuer, wrong `kid`/`jku`, wrong nonce/azp/sub, and cross-tenant cases?
38. **Positive controls:** Positive tests sharing key/issuer/profile prove the decoder genuinely operates?
39. **Auditing:** Never log raw bearer/ID tokens/RTs, client secrets, DPoP private keys, or UserInfo PII?
40. **Change reviews:** Changes to AS, audience, token profiles, scopes, gateways, and client registrations undergo security regression?
41. **Incidents:** Plans exist for revocation/rotation/cache invalidation and reporting if tokens are accepted for the wrong resource?
42. **Data authorization:** Domain object/tenant/role checks execute after token validation regardless of JWT/opaque format?

## 20. Self-Check Questions and References

### 20.1. Twenty Self-Check Questions

**Q1. How does token substitution differ from bearer token replay?**

Token substitution is using a **technically valid token with the wrong recipient/purpose/principal/context** where another token is expected. Replay is reusing **the same previously accepted credential**, typically after copying it. Both can happen together.

**Q2. Should a JWT AT with a valid signature and unexpired timestamp be accepted by every API sharing the same issuer?**

No. Each API must verify **its own expected audience**, token purpose/profile, granted scopes, and domain ACLs. A signature does not prove authorization for another resource.

**Q3. If a token has `scope=orders.read` yet `aud=payments-api`, can orders permit it?**

No. Scope does not replace audience. Orders must reject tokens intended for payments, even when signature and expiry are valid.

**Q4. Why must an OIDC ID token never be used as a bearer AT at a Resource Server?**

An ID token is an authentication assertion sent to the **RP/client** (`aud=client_id`), not an OAuth API authorization. The RS requires an access token with the right purpose, recipient, scope, and ACLs.

**Q5. Is `typ=at+jwt` sufficient proof to accept a token?**

No. `typ` helps separate token profiles per RFC 9068/RFC 8725, yet you must still verify JWS with a trusted issuer/key and validate `iss`, `aud`, `exp`, scopes, and subject/client/tenant policies.

**Q6. If a system uses legacy JWT ATs without `typ=at+jwt`, can all type checks be dropped?**

No. You need a **dedicated profile validator** that reliably excludes ID tokens, client assertions, and logout tokens, with clear audience/issuer/required claims and anti-cross-JWT-confusion tests.

**Q7. If an introspected opaque AT returns `active=true`, is that enough to authorize an API call?**

Not yet. You also need proof the token targets the right RS (`aud` metadata or an RS-specific introspection contract), scope, and domain ACLs. `active` reflects only token status in the AS/caller context.

**Q8. Does RFC 7662 require an active introspection response to include `aud`?**

No. `active` is required, whereas `aud` and other metadata are optional. When an API requires resource binding, AS and RS must agree on and verify metadata or caller-specific behavior.

**Q9. Can an RT be sent to a resource API if the RT happens to be a validly signed JWT?**

No. Refresh tokens are for the **AS token endpoint**, not API authorization. Token format does not change purpose.

**Q10. Does `kid` identify a trusted issuer/JWKS?**

No. `kid` is a key selector inside a **trusted issuer keyset**. Never use key IDs or untrusted `jku` values to extend trust to attacker-controlled JWKS.

**Q11. Why doesn't matching email with different `(iss, sub)` guarantee the same user?**

Emails can change or be reused, OP policies vary, and `email_verified` does not grant account-linking authority. Use verified identity keys and an independent linking process.

**Q12. A UserInfo response returns `sub=bob` while the session ID token has `sub=alice`. Can matching emails override this?**

No. OIDC requires RPs **never to use** a UserInfo response whose `sub` does not exactly match the ID token `sub`.

**Q13. Does PKCE `S256` stop an HR AT from being sent to payroll?**

No. PKCE protects **authorization code exchange** at the AS; audience/resource validation at the RS stops cross-resource AT substitution.

**Q14. Do DPoP or mTLS-bound tokens allow skipping `aud`?**

No. Sender constraints prove the holder's key/certificate, **not** that the token was issued for this resource or that the user owns the object.

**Q15. Why must a service's Client Credentials token not act with Alice's permissions?**

Client Credentials create **app-only authority**; they do not represent Alice or user consent. Using a service-admin token to bypass user authorization is confused deputy / privilege escalation.

**Q16. When service A calls service B on behalf of a user, should it forward A's raw AT?**

No, unless `aud` explicitly covers B per contract. Design a separate delegated token via AS Token Exchange/OBO with actor/subject/target/scope policies, and have B validate audience and ACLs.

**Q17. Is a multi-issuer Resource Server secure if it checks only that `iss` is on the trusted list?**

No. Each issuer needs **policies for audiences, scopes, clients/actors, and tenants**. A partner issuer does not automatically have authority to issue `orders.write` just because the API trusts its signature.

**Q18. What is the risk of caching ATs solely under key `"orders-api"`?**

It can serve Alice's token to Bob or tenant A's token to tenant B. Caches must bind user/service subject, issuer, registration, session/grant, tenant, resource/audience, and scopes per contract.

**Q19. During a JWKS endpoint outage, can signature/audience validation be skipped to preserve availability?**

No. Use cached trusted keys per policy while still valid; if verification is impossible, fail closed. A network outage is not proof a token is valid.

**Q20. Is a single test checking "wrong-audience token returns 401" enough to prove the API is safe?**

No. You need a **positive control** with matching issuer/signature/type/timestamps/scope and right audience, paired with a negative test altering only `aud`. If both return 401 due to broken JWKS, the audience validator was never truly tested.

### 20.2. Standards and Implementation Guides

- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): **Cross-JWT confusion**, explicit typing, issuer/audience validation, algorithm/key trust.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): `typ=at+jwt`/`application/at+jwt`, token profile, `iss`, `aud`, `client_id`, scopes, and RS validation.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth AT audience restriction, token replay/substitution risks, PKCE, RT protection.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Client/AS/RS roles, grants, access vs. refresh tokens, and scope semantics.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer token transport, `401 invalid_token`, `403 insufficient_scope`, and replay considerations.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): requesting ATs for specific resources to mitigate cross-resource token substitution.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): token exchange by target resource, subject/actor, and authorized delegation.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, optional `aud`/`iss`/scope metadata, RS caller authorization.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): registered JWT claims `iss`, `sub`, `aud`, `exp`, `iat`, and `nbf`.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): JWS protected headers, algorithms, and signature verification.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): trusted JWK/JWKS, `kid`, and key types.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): token encryption distinct from signature validation; does not alter token purpose.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): authorization code interception protection; distinct from audience restriction.
- [RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207): issuer identification in authorization responses to stop AS mix-up.
- [RFC 8705 — OAuth 2.0 Mutual TLS](https://www.rfc-editor.org/rfc/rfc8705): mTLS certificate-bound ATs and `cnf.x5t#S256`.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained ATs, proof binding, and replay controls.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID tokens, `nonce`/`azp`, `iss`/`aud` validation, UserInfo `sub` matching, login transactions.
- [OpenID Connect Discovery 1.0](https://openid.net/specs/openid-connect-discovery-1_0.html): trusted issuer/OP metadata and JWKS discovery.
- [OpenID Connect Back-Channel Logout 1.0](https://openid.net/specs/openid-connect-backchannel-1_0.html): Logout Token profile — never use as an API AT.
- [Spring Security — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): `JwtDecoder`, issuer/JWKS, validators, and scope authorization.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `OpaqueTokenIntrospector`, active/claims validation.
- [Spring Security — OAuth 2.0 Login](https://docs.spring.io/spring-security/reference/servlet/oauth2/login/index.html): OIDC login, ID-token validation, and authorized client context.
- [Spring Authorization Server — Core Model Components](https://docs.spring.io/spring-authorization-server/reference/core-model-components.html): registered clients, `OAuth2Authorization`, token generators, and customization.
- [Spring Authorization Server — Protocol Endpoints](https://docs.spring.io/spring-authorization-server/reference/protocol-endpoints.html): authorization/token/introspection endpoints, grants, policy extension points.

**Key takeaways:** **Token substitution is using a token for the wrong recipient, wrong credential type, wrong issuer, wrong user/client/tenant, or wrong authorization context**, even when its signature and timestamps remain valid. **JWT signature valid** or **opaque introspection `active=true` is insufficient** to authorize APIs. Resource Servers must verify **token purpose, expected `iss`, `aud`, `exp`, granted scopes, sender constraints where applicable, and object/tenant authorization**. OIDC Relying Parties must bind **`state`/PKCE/`nonce`/issuer/`aud`/`azp`** to login transactions and reject UserInfo `sub` mismatches against the ID token. The AS must issue narrow-audience tokens per approved client/user/resource policy; gateways/downstream services must never swap tokens or identity headers; token exchange must adhere to authorized actor/subject/resource policies. **The strongest tests** pair a valid control token with mutations of a single audience/type/issuer/subject property to prove each trust boundary.
