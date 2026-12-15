# Issuer Confusion

## 1. What Is Issuer Confusion and Why Is It Dangerous?

In the **OAuth 2.0/OpenID Connect (OIDC)** model, a system typically coordinates multiple roles: an **authorization server (AS)** issues tokens, a **client** receives and uses tokens, a **resource server (RS)** protects APIs, and an **OpenID Provider (OP)** supplies identity via OIDC. When there are multiple identity providers, tenants, or environments, the system must know **precisely which issuer is trusted for each transaction**.

**Issuer confusion** occurs when an application fails to accurately identify or verify the origin of a token or authorization response. The system may accept a token from an unauthorized AS, bind an identity to the wrong issuer, or send an authorization code and sensitive parameters to another AS's token endpoint.

Two representative scenarios:

1. **Token issuer confusion:** An API or application accepts a JWT/ID token from an issuer other than the allowed issuer, or fetches verification keys from a source specified by an unvalidated token.
2. **Authorization server mix-up:** An OAuth client integrating with multiple ASs misidentifies which AS an authorization response belongs to, resulting in exchanging the code at the wrong token endpoint or associating a login result with the wrong issuer.

Not all issuer confusion bugs involve JWTs. **Opaque tokens**, introspection results, OAuth callbacks, and multi-tenant routing mechanisms can produce similar confusion.

**Lesson goal:** establish an issuer-based trust chain, understand the role of the **iss** claim, know how to verify response issuers in OAuth/OIDC, and implement token verification on clients/resource servers without letting untrusted data choose who verifies it.

## 2. Issuer, Audience, Subject, and Token Origin

### 2.1. What Does the `iss` Claim Mean?

In a JWT, the **iss** (issuer) claim identifies the entity that issued the token. In OIDC systems, the issuer value is typically an HTTPS URL identifier published by the OpenID Provider. Example:

~~~json
{
  "iss": "https://login.example.test/tenant-a",
  "sub": "user-724",
  "aud": "orders-api",
  "scope": "orders:read",
  "iat": 1795400000,
  "exp": 1795400300
}
~~~

In this example:

- **iss = https://login.example.test/tenant-a:** the token claims to be issued by tenant A's issuer.
- **sub = user-724:** the subject identifier **within the scope of that issuer**.
- **aud = orders-api:** the intended recipient of the token.
- **scope = orders:read:** the granted permission scope.
- **iat, exp:** issued-at and expiration timestamps; must be validated per policy.

**Being able to read `iss` does not mean you can trust `iss`.** A JWT payload can be decoded before verifying the signature. An attacker can craft a JWT with any `iss` they want. An API's acceptance of a token must rest on a configured trust chain and signature verification using **keys belonging to an allowed issuer**, followed by validating the remaining claims.

### 2.2. Distinguishing Commonly Conflated Concepts

| Information | Question It Answers | Corresponding Security Check |
|---|---|---|
| **iss** | Who claims to have issued the token? | Is it an allowed issuer; does the value match the configured issuer? |
| **aud** | Who was the token issued for? | Is the current API/client in the valid audience? |
| **sub** | Who is the identified principal? | Interpret subject within the issuer's scope; map to the right account/tenant |
| **azp/client_id** | Which client is authorized or involved? | Validate per token type and policy |
| **scope/roles/permissions** | Which actions does the token permit? | Evaluate permissions per API or resource |
| **jti** | What is the unique token identifier? | Supports auditing, denylists, or reuse detection when stateful |
| **kid** in JWT header | Which key in the candidate key set should be used? | Look up keys **only within the issuer being verified**; `kid` is not an issuer identity |

Checking `iss` **does not replace** checking `aud`. For example, two issuers might both issue tokens with `aud = orders-api`, while the API only allows the production issuer. Tokens issued by a staging issuer must still be rejected despite matching the audience.

Token formats must be distinguished:

- **JWT access token:** the resource server validates the signature and claims. In the **JWT access token profile RFC 9068**, `iss` is a required claim; the RS must also validate audience and other conditions.
- **OIDC ID token:** the client verifies user identity per OIDC; it must check `iss` and `aud` matching **`client_id`**, along with related conditions like `nonce` when applicable. An ID token is **not automatically an access token** for calling APIs.
- **Opaque access token:** a token that need not carry directly readable claims. The RS typically uses introspection or trusted state from the AS, and must bind the result to an **authorized AS** for that API/tenant.
- **Refresh token:** only exchanged at the appropriate token endpoint within the issuing client/session/issuer scope; not used as an authentication credential at resource servers.

In the general JWT standard (RFC 7519), not every JWT application requires `iss`. However, when a protocol or policy mandates issuer validation—such as OIDC ID tokens or RFC 9068 JWT access tokens—a missing `iss` is an error to reject, never something to fill in with a default issuer.

## 3. Two Primary Attack Vectors

### 3.1. Accepting Tokens from an Untrusted Issuer

Suppose the Orders API accepts JWTs. An attacker operates their own AS with signing key **K_attacker** and issues a token:

~~~json
{
  "iss": "https://attacker-idp.example.test",
  "sub": "admin",
  "aud": "orders-api",
  "scope": "orders:read orders:write",
  "exp": 1795403600
}
~~~

The token may have a valid signature **under the attacker's key**. The API must still reject it because the issuer is not in the allowed set. This bug occurs if the API:

1. Only checks that the JWT has a **valid signature under some key** without binding the key to a trusted issuer.
2. Dynamically fetches JWKS from a URL derived from the `iss` claim or `jku`/`x5u` headers in an unverified token.
3. Trusts any issuer discoverable over the Internet, or dynamically adds new issuers to the trust list based on incoming requests.
4. Shares one key pool across multiple issuers without verifying `iss` after signature validation.

A subtler variant: the attacker sets **iss = https://login.example.test/tenant-a** in a self-signed JWT, then supplies a `jku` header pointing to their own JWKS. If the API fetches and accepts that key, it has allowed the token to choose its own signature verification source. The signature is **valid under the wrong key**, not under the trusted issuer's key.

~~~mermaid
flowchart TD
    A[Attacker crafts JWT with arbitrary iss] --> B[API reads unverified iss or jku]
    B --> C{Does API have trusted issuer and JWKS allowlist?}
    C -- No --> D[Fetch key from token-supplied data]
    D --> E[Signature matches attacker key]
    E --> F[Risk of accepting forged token]
    C -- Yes --> G[Select only allowed issuer]
    G --> H[Use only that issuer's keys]
    H --> I{Valid signature and claims?}
    I -- No --> J[Reject]
    I -- Yes --> K[Proceed to audience and permission checks]
~~~

### 3.2. Authorization Server Mix-Up in Login Flows

An OAuth client may integrate with **multiple ASs**—for instance, `AS_A` as an internal provider and `AS_B` as an external IdP. If the client shares one callback across both without binding each transaction to its expected issuer, an attacker can trick the client into misidentifying which AS produced the authorization response.

A conceptual scenario:

1. The client works with **trusted AS_A** and **attacker-controlled AS_B**.
2. The attacker induces the user/application to start a session recorded by the client as targeting `AS_B`, while the browser receives an authorization code from `AS_A` via a manipulated redirect path.
3. The callback receives a **code issued by AS_A**, yet the client still assumes the session belongs to `AS_B`.
4. If the client picks the token endpoint from its initial selection or unverified parameters, it may send **`AS_A`'s code to `AS_B`'s token endpoint**, potentially exposing related parameters such as `code_verifier` depending on implementation.
5. The attacker can abuse the exposed data; exact exploitability depends on code-to-client binding, redirect URI, PKCE, client authentication, and AS behavior.

This is a **mix-up attack**, documented in OAuth security guidance. The root issue is that the client **failed to prove the authorization response came from the exact AS selected for the current transaction**.

~~~mermaid
sequenceDiagram
    participant U as Browser
    participant C as OAuth Client
    participant A as Legitimate AS_A
    participant B as Malicious AS_B
    C->>C: Create state, store expected_issuer = AS_B
    U->>A: Authorization flow redirected to AS_A
    A-->>U: Redirect to callback with code_A and issuer_A
    U->>C: code_A, state, iss=issuer_A
    C->>C: Compare iss with expected_issuer
    alt Proper issuer verification
        C-->>U: Reject, do not send code_A to AS_B
    else Missing issuer verification
        C->>B: Send code_A to wrong token endpoint
        B-->>C: Arbitrary response or harvest data
    end
~~~

**`state`**, **PKCE**, and redirect URI validation remain essential, but solve different problems. Having `state` or PKCE is not an excuse to omit issuer binding. To prevent mix-up, multi-AS clients must verify the **issuer of the authorization response**—for example, via RFC 9207—or use another standard-approved AS-distinguishing measure such as **per-AS distinct redirect URIs**.

## 4. Establishing Trust Boundaries for Issuers

### 4.1. The Allowed Issuer List Must Come from a Trusted Source

A resource server or OAuth client should have a pre-managed configuration:

~~~yaml
trustedIssuers:
  - issuer: "https://login.example.test/tenant-a"
    jwksUri: "https://login.example.test/tenant-a/.well-known/jwks.json"
    allowedAudiences:
      - "orders-api"
    environment: "production"
  - issuer: "https://partners.example.test"
    jwksUri: "https://partners.example.test/keys"
    allowedAudiences:
      - "partners-api"
    environment: "production"
~~~

This example is an illustrative structure, **not the standard YAML format of any specific library**. In production systems, URLs and audiences must come from verified configuration/metadata managed as a trusted list.

Principles:

- Build an issuer **allowlist** tailored to the API, application, tenant, and deployment environment.
- For each issuer, pin its **issuer identifier**, metadata/discovery endpoint, and corresponding **JWKS** source.
- When using OIDC Discovery or OAuth Authorization Server Metadata, validate that the **issuer** field inside the metadata matches the expected issuer identifier; do not trust metadata returning a different issuer merely because HTTPS succeeded.
- **Never** derive a JWKS fetch address by concatenating paths directly from unverified `iss`/`jku`/`x5u` supplied by a token.
- Never accept an arbitrary issuer from query parameters, HTTP headers, or client-asserted tenant data and immediately treat it as **trusted**.
- When multiple issuers are permitted, explicitly restrict which issuer may issue tokens for **specific audiences, functions, and tenants**. Allowing an issuer system-wide does not grant it access to every resource.

**Dynamic discovery** can be used in production systems, but the process deciding **whether a new issuer is trusted** must be independent of unverified tokens/requests and governed by approvals, tenant bindings, or trusted onboarding workflows.

### 4.2. Exact Issuer Comparison

In OIDC and OAuth metadata, the issuer identifier is a protocol value that must match according to protocol rules. Use **exact comparison against the configured issuer value**; do not use:

- String prefix checks, e.g., starts with `https://login.example.test`.
- Lookalike subdomain matching or partial hostname checks.
- Treating any URL with the same host as the same issuer while ignoring path/tenant.
- Arbitrarily stripping trailing `/`, altering path casing, changing URL encoding, or rewriting issuers so two distinct values become equal without protocol-sanctioned rules.
- Treating an undeclared alias as an issuer with equivalent authority.

Examples:

| Issuer from Token/Response | Expected Issuer | Conclusion |
|---|---|---|
| `https://login.example.test/tenant-a` | `https://login.example.test/tenant-a` | Issuer matches; still must validate signature, audience, permissions |
| `https://login.example.test/tenant-b` | `https://login.example.test/tenant-a` | **Reject:** different tenant/path |
| `https://login.example.test/tenant-a/` | `https://login.example.test/tenant-a` | **Reject** if declared canonical identifier differs |
| `https://login.example.test.attacker.test/tenant-a` | `https://login.example.test/tenant-a` | **Reject:** different host |
| `https://evil.example.test` | `https://login.example.test/tenant-a` | **Reject:** unauthorized issuer |
| Missing issuer | Required issuer | **Reject:** missing required validation data |

When changing domains, tenant paths, or issuer configurations, execute a **controlled migration**. Broadly adding aliases to work around configuration errors can open the door to tokens from other environments or issuers.

### 4.3. Signing Keys Must Be Scoped to an Issuer Context

A JWT header may contain **`kid`** to identify a key within a key set. `kid` is **not a globally unique value**. Two different issuers can both use `kid = key-1` while holding completely different cryptographic keys.

Cached keys should be selected from the **allowed issuer's JWKS**, effectively keyed by **(issuer, kid)** alongside key/algorithm constraints. Never search `kid` in a "global pool" and pick the first matching name.

Enforce appropriate algorithm, key type, and key use policies; reject `alg = none` in flows requiring signed JWTs, and prevent symmetric/asymmetric algorithm confusion. Token **`jku`** or **`x5u`** headers must never arbitrarily become key-fetch URLs for the current request; risks include key substitution and **SSRF**.

**Key rotation** within the same issuer is normal: older tokens may remain valid under an older key during transition windows. However, an issuer updating its JWKS **never justifies** skipping issuer matching or accepting new keys from a client-supplied address.

## 5. JWT Access Token Verification Workflow at the Resource Server

### 5.1. Safe Verification Order

For an API accepting JWT access tokens from multiple ASs:

1. **Determine the allowed issuer set** from the resource server's trusted configuration and endpoint/tenant context.
2. **Parse the token in untrusted mode** if needed to read `iss` for selecting verification config. Enforce token size and structure limits; execute no business logic from unverified claims.
3. **Reject issuers outside the allowlist**; never make outbound HTTP calls to a URL taken from the token's `iss`.
4. **Verify the signature** using a key retrieved from the trusted JWKS of that exact issuer, validating algorithm and headers.
5. **Read verified claims**, match `iss` against the expected issuer, and validate timestamps (`exp`/`nbf`; `iat` per policy).
6. **Validate `aud`, token type, scopes/permissions, client, or related bindings**, then apply business authorization and tenant isolation.
7. For **sender-constrained tokens**, verify `cnf` and proof of key/certificate possession; if required, check proof `nonce` and `jti` against replay.
8. Account for **revocation**: self-contained JWTs do not automatically become invalid upon user logout; use lifetimes, denylists, introspection, or dedicated policies when required.

~~~mermaid
flowchart TD
    A[Receive JWT access token] --> B[Read iss for routing, untrusted data]
    B --> C{Is iss in appropriate allowlist?}
    C -- No --> X[Reject]
    C -- Yes --> D[Select config and JWKS for that issuer]
    D --> E{Valid signature, algorithm, and timestamps?}
    E -- No --> X
    E -- Yes --> F{Verified iss matches exactly?}
    F -- No --> X
    F -- Yes --> G{Appropriate aud and token type?}
    G -- No --> X
    G -- Yes --> H{Valid scope, tenant, binding, and status?}
    H -- No --> X
    H -- Yes --> I[Allow corresponding business operation]
~~~

Routing based on an unverified `iss` is **only safe when key selection is restricted to a closed allowlist**. A client can submit a forged `iss` to pick any configuration on the list, but if the signature fails verification against that issuer's keys, it will be rejected.

### 5.2. Java-Style Pseudocode

~~~java
// Pseudocode: exception handling, HTTP, and library configuration details omitted.
final Map<String, TrustedIssuer> trusted = loadTrustedIssuersFromConfiguration();

AccessPrincipal verifyAccessToken(String rawJwt, ApiContext api) {
    String candidateIss = parseUnverifiedIssuerWithLimits(rawJwt);
    TrustedIssuer issuer = trusted.get(candidateIss);

    if (issuer == null || !api.allowsIssuer(issuer.identifier())) {
        throw unauthorized();
    }

    // Decoder has issuer-pinned JWKS, allowed algorithms,
    // and issuer/time validators. Never fetches keys from jku in JWT.
    VerifiedJwt jwt = issuer.decoder().verify(rawJwt);

    if (!issuer.identifier().equals(jwt.issuer())) {
        throw unauthorized();
    }
    if (!jwt.audience().contains(api.requiredAudience())) {
        throw unauthorized();
    }
    if (!api.acceptsAccessTokenType(jwt.tokenType())) {
        throw unauthorized();
    }
    if (!api.permissionsSatisfied(jwt.scopes())) {
        throw forbidden();
    }
    if (!api.tenantAllowsIssuerAndSubject(jwt.issuer(), jwt.subject())) {
        throw forbidden();
    }

    return new AccessPrincipal(jwt.issuer(), jwt.subject(), jwt.scopes());
}
~~~

Types like **TrustedIssuer**, **VerifiedJwt**, and helper functions in this example are illustrative, not built-in Java/Spring Security APIs. In Spring Security, you can configure **JwtDecoder** instances from a list of trusted issuers and route to the appropriate decoder; each decoder still requires validators for **iss, aud, timestamps, and token type** per API policy. Verify the exact default validators of the library version you run, especially for **audience** and **token type**.

A configuration checking only "signature valid" or only "trusted issuer" is insufficient. The system must simultaneously answer: **who issued it, which key signed it, who it was issued for, whether it is still valid, and what it is permitted to do**.

### 5.3. Opaque Tokens and Token Introspection

Opaque tokens have no JWT payload from which to read `iss`. Therefore, the RS must determine the **trusted AS/introspection endpoint** from configuration, API route, or authorization context, and call that endpoint over a protected channel with protected credentials.

For introspection responses (RFC 7662), **`active = true` only indicates the validity assessment of the queried AS**. The RS must still confirm it queried the right AS permitted for the API, then validate audience/resource, scope, client/subject, expiry, and other bindings from available metadata. Do not assume every AS returns an `iss` claim in introspection responses; the **authenticated identity of the endpoint** is itself part of the trust boundary.

When multiple ASs exist:

- Never let an opaque token dictate the introspection address via unverified substrings.
- Never send every received token to arbitrary ASs in turn until one returns `active = true`.
- Enforce an **explicit policy** mapping which AS can issue tokens for which API/tenant, ensuring endpoint selection cannot create an authorization bypass.
- Isolate cached introspection results by **AS, token identifier/digest, and context**; avoid reusing an `active` result from one AS for another issuer.

## 6. Verifying OIDC ID Tokens to Prevent Identity Provider Confusion

In OIDC, an **ID token** is a JWT carrying login session authentication information. The OIDC client (relying party) must verify:

1. **iss** matches the expected **issuer identifier** for the login session.
2. Signature matches the **trusted keys of that exact OP/issuer**, using configured client algorithms.
3. **aud** contains the **application's own `client_id`**. If multiple audiences exist, check **azp** rules per OIDC.
4. **exp, iat**, and timestamp constraints per protocol/policy.
5. **nonce** when sent in the request and required by profile/flow; match `nonce` against the stored login session.
6. Other flow-specific requirements, such as `at_hash`/`c_hash` when applicable, as well as binding the result to the original transaction.

Example: a client allows logins via **OP_Corp** or **OP_Partner**. Both might issue ID tokens with **sub = 12345**. If the system stores only `sub` as the account key, Partner users could be mapped mistakenly to Corp accounts.

External identities should be keyed by the pair:

~~~text
external_identity_key = (issuer, subject)

("https://corp-login.example.test", "12345")
    !=
("https://partner-login.example.test", "12345")
~~~

**Email** is not a reliable substitute for `(iss, sub)`. Two OPs can assert the same email, emails can change, and email verification rigor varies. **Account linking** across issuers should require dedicated authentication and explicit consent rather than auto-merging accounts on matching email strings.

Never use an **ID token** to call a resource server as an access token just because it has `iss`, a valid signature, and a `sub` claim. An ID token's audience is typically the OIDC client; resource servers must require a valid API access token. This is also a form of **token substitution/cross-JWT confusion**, distinct from yet often co-occurring with issuer confusion.

## 7. Preventing Authorization Server Mix-Up in Multi-AS OAuth Clients

### 7.1. Binding the Authorization Transaction to the Expected Issuer

When initiating login, the client should persist a transaction record in an integrity-verifiable store bound to **`state`** and the appropriate browser session:

~~~json
{
  "state": "<RANDOM_OPAQUE_STATE>",
  "expected_issuer": "https://login.example.test/tenant-a",
  "authorization_endpoint": "https://login.example.test/tenant-a/authorize",
  "token_endpoint": "https://login.example.test/tenant-a/token",
  "redirect_uri": "https://app.example.test/oauth/callback/tenant-a",
  "code_verifier": "<PKCE_SECRET>",
  "nonce": "<OIDC_NONCE_IF_USED>",
  "expires_at": "<SHORT_LIVED_TRANSACTION_EXPIRY>"
}
~~~

This record illustrates **client-side data structure**. Never send secret `code_verifier` or `nonce` values out to the browser in ways that expose them. `state` must be sufficiently random, unpredictable, session-bound, and short-lived; a valid `state` must never allow arbitrarily swapping the previously recorded issuer.

When the callback arrives:

1. Match **`state`** against the pending transaction and current session; reject if missing, expired, or already used.
2. Retrieve **`expected_issuer`** from the stored transaction—**never** from an arbitrary request-supplied issuer parameter.
3. If the AS supports **OAuth 2.0 Authorization Server Issuer Identification (RFC 9207)**, read the **`iss`** parameter from the authorization response, decode per protocol parameter rules, and compare it strictly against `expected_issuer`.
4. If `iss` is missing or mismatched in a flow requiring RFC 9207 support, **reject before exchanging the code**.
5. Exchange the authorization code **only with the token endpoint bound to the expected issuer** from trusted configuration. Send the exact stored `redirect_uri` and PKCE `code_verifier`.
6. Upon receiving the token response, validate the token/ID token for issuer, audience, nonce, timestamps, and applicable OAuth/OIDC rules.
7. Complete the transaction once, clean up sensitive state, and never log authorization codes/tokens.

~~~mermaid
flowchart TD
    A[Client initiates login] --> B[Store state and expected_issuer]
    B --> C[Browser receives authorization response]
    C --> D{Does state match transaction?}
    D -- No --> X[Reject, abort flow]
    D -- Yes --> E{Does response iss match expected_issuer?}
    E -- No --> X
    E -- Yes --> F[Send code to stored issuer's token endpoint]
    F --> G[Validate token/ID token from expected issuer]
    G --> H{Valid claims and bindings?}
    H -- No --> X
    H -- Yes --> I[Complete login]
~~~

**RFC 9207** addresses ASs that support the `iss` parameter in authorization responses. In a multi-AS system where some ASs do not support it, apply another standard-approved mix-up defense, such as **distinct redirect URIs per AS**, mapping each callback to its configured issuer. Relying on a single shared callback and skipping issuer checks because "this AS doesn't return `iss`" leaves an unmitigated vulnerability.

If the authorization response is protected by **JARM** or an OIDC flow delivering the issuer in another format, verify the issuer per that mechanism's specification. Do not confuse **`iss` inside the JWT ID token received later from the token endpoint** with proof of issuer in the **authorization response before sending the code**: if the code was already sent to the wrong endpoint, checking the ID token afterward may be too late.

### 7.2. Why Must `state`, PKCE, and Issuer Identification Work Together?

| Mechanism | Primary Problem Solved | What It Does Not Solve Alone |
|---|---|---|
| Session-bound **`state`** | CSRF and binding the authorization response to a transaction | Does not prove which AS actually issued the authorization response |
| **PKCE** | Mitigates use of an intercepted authorization code without `code_verifier` | Does not replace issuer binding; sending code and verifier to the wrong endpoint remains a risk |
| **`iss` in authorization response** (RFC 9207) | Identifies the AS that issued the authorization response to stop mix-up | Does not replace ID token, access token, or permission checks |
| **Per-AS distinct redirect URI** | Helps identify which AS the flow belongs to when properly configured and validated | Does not replace token checks and transaction bindings |
| **`nonce` in OIDC** | Binds the ID token to the authentication request containing that nonce | Does not replace checking the issuer before exchanging the code |

These are layered checks across distinct trust boundaries, not interchangeable "pick one and skip the rest" options.

## 8. Issuer Confusion in Multi-Tenant and Multi-Environment Systems

### 8.1. Tenant A and Tenant B Sharing an API

Suppose a system has two tenants:

~~~text
Issuer A: https://identity.example.test/tenant-a
Issuer B: https://identity.example.test/tenant-b

Both can issue JWTs with:
  sub = "u-100"
  aud = "billing-api"
~~~

If the API looks up records using only `sub = u-100`, a user in tenant B could be mapped to tenant A's account. **The JWT signature may be valid**, `iss` may be in the system-wide allowlist, and `aud` may match, yet **tenant authorization is still broken**.

Identity and authorization checks should be structured as:

~~~text
principal = (iss, sub)
tenant_mapping = resolveAuthorizedTenant(iss, sub, trustedClaims)
resource_access = policyCheck(principal, tenant_mapping, resource.tenant)
~~~

Never trust a client-sent `tenantId` parameter to override or determine issuer identity when it conflicts with the verified token. Multi-tenant APIs must bind issuer, client, audience, tenant, and resource permissions according to the business model.

### 8.2. Mixing Staging and Production Issuers

Staging environments may use real keys, identical audience names, or test accounts with elevated privileges. If a production API allows a staging issuer because they "share the company domain," staging tokens can work unintentionally in production.

Recommendations:

- Maintain separate issuer allowlists for **dev/staging/production**; enforce distinct audiences where possible.
- Never reuse private keys or secrets across environments.
- Never fall back to a staging issuer if production discovery/JWKS fails.
- Audit deployed configurations and live metadata, especially after domain, tenant, or identity provider changes.

### 8.3. Applications with Multiple Clients/OPs

An application may register a **different `client_id` for each OP**, each with its own redirect URI, scopes, and signing algorithms. Do not use a single "generic client" config assuming an ID token from any OP works everywhere in the app. Login flows must keep **(issuer, client_id, redirect_uri, transaction)** consistent, and accounts must be mapped from verified `(issuer, subject)`.

## 9. Common Implementation Mistakes and Fixes

| Mistake | Why It Is Exploitable | Fix |
|---|---|---|
| Verifying JWT signatures with keys fetched from unverified `iss`/`jku` URLs | Token selects its own verifier | Use only pre-configured/discovered JWKS from allowed issuers |
| Accepting any validly signed JWT from any IdP | An untrusted IdP's key can sign self-granted tokens | Scope issuer allowlists by API/client/tenant |
| Matching `iss` with `startsWith` or shared host | Permits lookalike domains or different tenant paths | Exact comparison of issuer identifier |
| Skipping `aud` validation | Tokens issued for another client/API get accepted cross-resource | Validate target audience per token type |
| Using `kid` as a global cache key | Two issuers can collide on the same `kid` | Scope keys and caches by issuer |
| Ignoring token `typ`/`token_use` | Confuses ID tokens or refresh tokens with access tokens | Verify token type per profile/validation contract |
| Mapping accounts by `sub` or `email` alone | Identifiers can collide across issuers | Key identities by `(iss, sub)`; use controlled account linking |
| Multi-AS OAuth client checks only `state` | Cannot prove which AS emitted the callback | Enforce RFC 9207 `iss` or appropriate mix-up defenses |
| Picking token endpoint from callback parameters | Can send authorization codes to attacker-controlled endpoints | Use endpoint bound to the trusted transaction |
| Checking only `active = true` on opaque token introspection | Misses verifying the right AS/audience/tenant | Bind trusted endpoints and check permissions/resources |
| Skipping issuer checks "to ease migration" | Uncontrolled expansion of trusted issuers | Execute a scoped, time-bounded, monitored migration plan |
| Handling errors by accepting tokens "temporarily" | Downgrades security controls during AS/JWKS outages | Fail closed, cache valid keys per policy, and alert |

## 10. Testing to Detect Issuer Confusion

Test cases where **the token signature is valid** yet the issuer or usage context is wrong. Testing only "tampered JWT payload fails signature" misses the entire class of issuer bugs.

### 10.1. Resource Server Test Cases

1. **Positive:** JWT from issuer A, signed by key A, valid `aud`, unexpired, valid scope, permitted tenant → allow access.
2. **Untrusted issuer:** JWT from non-allowlisted issuer B, even if validly signed by B with matching `aud` → reject.
3. **Spoofed `iss`:** token claims `iss = A` but is signed by key B → reject.
4. **Malicious `jku`/`x5u`:** token declares an attacker-controlled JWKS URL → do not fetch URL; reject unless validly signed by A.
5. **`kid` collision:** issuers A and B share the same `kid` with different keys; decoder must not use B's key for a token claiming A.
6. **Wrong audience:** token validly signed by A with `aud` for `inventory-api` rather than `orders-api` → reject.
7. **Wrong token type:** OIDC ID token issued for a client must not be accepted as an API access token.
8. **Missing issuer:** token missing `iss` in a profile requiring issuer → reject.
9. **Issuer lookalike:** issuer with a different tenant path, trailing `/`, or spoofing domain → reject.
10. **Cross-tenant subject:** `(A, u-100)` and `(B, u-100)` are kept distinct and never share permissions/resources.
11. **Environment isolation:** staging token cannot access production resource servers.
12. **JWKS rotation:** A's rotated keys are still selected strictly from A's JWKS without loosening the issuer allowlist.
13. **Opaque token:** introspection via the right AS checks `active` and audience/scope info; never accept because a different AS reports `active`.

### 10.2. OAuth/OIDC Client Test Cases

1. Login flow with `AS_A` where `state` and response issuer match → proceeds to token endpoint A.
2. Callback with **`state` A** but **`iss` B** → reject **before calling the token endpoint**.
3. Callback missing `iss` under an RFC 9207-required configuration → reject.
4. Callback with nonexistent, expired, reused, or non-session-bound `state` → reject.
5. Client never sends A's code to token endpoint B even if query parameters attempt to override `issuer`/`token_endpoint`.
6. For ASs lacking response `iss`, verify **per-AS distinct redirect URIs** work and callbacks cannot be swapped across ASs.
7. ID token from issuer B in a transaction expecting A → reject despite B's valid signature.
8. ID token with valid issuer but `aud` != `client_id` or mismatched `nonce` → reject.
9. Two OPs issuing identical `sub` values → do not log into the wrong account.
10. Error callbacks and token exchange failures never write `code`, `code_verifier`, ID tokens, or access tokens to logs.

**Integration testing tip:** stand up two mock ASs with separate issuers and JWKS, generate two JWTs sharing the same `kid` or `sub`, and observe whether requests from the unauthorized issuer are rejected prior to authorization checks. For OAuth callbacks, assert the invocation count on token endpoints to prove an **`iss` mismatch** never leaks the authorization code.

## 11. Monitoring, Incident Response, and Log Design

Useful audit events:

- **`token_issuer_untrusted`:** token claims an issuer outside the allowed list.
- **`token_issuer_mismatch`:** `iss` in the verified token does not match the selected issuer.
- **`jwt_signature_invalid`:** signature failed against the expected issuer's keys.
- **`token_audience_mismatch`** or **`token_type_mismatch`:** token issued for the wrong recipient/usage type.
- **`oauth_authorization_issuer_mismatch`:** authorization response `iss` differs from the transaction issuer.
- **`oidc_id_token_issuer_mismatch`:** ID token is not from the expected OP.
- **`cross_tenant_access_denied`:** issuer/subject is not authorized for the target tenant.
- **`trusted_issuer_configuration_changed`:** controlled modification to allowlist/metadata/JWKS.

Logs should include event code, timestamp, request/transaction ID, **permitted issuer or safely sanitized issuer value**, API/audience, internal tenant identifier, and denial reason. Bound length and strip unsafe characters when logging an unverified `iss` to prevent log injection. **Never log raw tokens, authorization codes, `code_verifier`, private keys, or full JWT contents.**

If you discover an API trusted an unknown issuer, determine the duration of the misconfiguration, assess which tokens were accepted, lock down affected access or sessions, fix the trust configuration, revoke where possible, and audit data access. For mix-up, check whether authorization codes or PKCE verifiers were sent to the wrong endpoint; subsequently issued tokens may require revocation per policy. Systems verifying JWTs solely locally cannot immediately revoke issued access tokens without denylists/introspection; account for remaining token lifetimes.

## 12. Misconceptions to Avoid

**"If a JWT has a valid signature, its issuer is automatically trustworthy."** False. A signature only means something when verified with **keys belonging to an allowed issuer**; a token signed by an unknown IdP still carries a valid signature under its own key.

**"Because `iss` is an HTTPS URL, we can trust that issuer."** False. HTTPS only secures the connection to a server; it does not grant any arbitrary website membership in the trusted AS set.

**"Checking `aud` alone is enough."** False. `aud` states who the token is for, while `iss` identifies who issued it. Both must be right.

**"Two issuers sharing the same `sub` or email represent the same person."** False. `sub` is scoped per issuer; cross-OP account linking requires its own trusted process.

**"Having `state` and PKCE makes AS mix-up impossible."** False. `state` and PKCE are vital controls, but do not replace identifying the AS that issued the **authorization response** in multi-AS clients.

**"Checking the ID token `iss` after exchanging the authorization code stops all mix-up."** False. Once the code has already been sent to the wrong token endpoint, checking afterward may not prevent leakage.

**"A system-wide JWKS cache only needs `kid`."** False. `kid` is not unique across issuers; keys must be scoped by issuer.

**"Opaque tokens have no `iss`, so issuer confusion doesn't apply."** False. The introspection endpoint, responding AS identity, and audience/tenant policies must still be verified.

## 13. Knowledge Self-Check

1. Why must a JWT with a valid `iss` claim and a **valid signature under an attacker's key** still be rejected?
2. How does checking `iss` differ from checking `aud` and `scope`?
3. In a multi-tenant API, why should subjects only be mapped by **(issuer, subject)**?
4. What risk arises from fetching a JWKS URL out of an unverified `jku` header?
5. How can a multi-AS OAuth client leak an authorization code during a mix-up attack?
6. At what point does the RFC 9207 **`iss` parameter in the authorization response** stop the error?
7. Why might checking the ID token after calling the token endpoint be too late to prevent mix-up?
8. With opaque tokens, how does the RS know the introspection response came from a trusted AS?
9. What test should be designed to detect two issuers using the same `kid`?
10. Why shouldn't a staging issuer with valid signatures be accepted by a production API?

**Remember:** A token or authorization response is valid only within **the issuer context established from a trusted source**. Bind the issuer to the transaction before exchanging codes, verify JWTs with keys belonging to the exact issuer, match `iss` and `aud`, validate token type/scopes, and enforce tenant isolation and per-resource authorization. Whenever multiple ASs or OPs exist, these contextual bindings determine whether the system withstands issuer confusion.

## References

- **RFC 7519 — JSON Web Token (JWT):** defines `iss`, `sub`, `aud`, and JWT claims.
- **RFC 8414 — OAuth 2.0 Authorization Server Metadata:** authorization server metadata and issuer identifiers.
- **RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification:** identifies the AS issuing authorization responses to prevent mix-up.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** OAuth security guidance, especially protecting multi-AS clients from mix-up.
- **RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens:** structure and validation of JWT access tokens.
- **RFC 7662 — OAuth 2.0 Token Introspection:** validating status and metadata of opaque tokens.
- **OpenID Connect Core 1.0 and OpenID Connect Discovery 1.0:** ID token verification, issuers, and OpenID Provider metadata.
