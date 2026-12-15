# ID tokens differ from access tokens

## Learning objectives

After completing this lesson, you will be able to:

- Distinguish an OpenID Connect (OIDC) **ID token** from an OAuth 2.0 **access token** by purpose, intended recipient, and validation rules.
- Explain why a **Relying Party (RP)** validates the ID token for authentication, whereas a **Resource Server (RS)** validates the access token for authorization.
- Understand the claims **iss, sub, aud, exp, iat, nonce, auth_time, azp** in an ID token and **aud, scope, client_id, token type** in an access token.
- Describe Authorization Code + PKCE and responses containing both token types, along with proper UserInfo usage.
- Identify token substitution, cross-JWT confusion, wrong audience, issuer mix-up, misauthorizing via custom roles, and misusing refresh tokens for APIs.
- Implement using trusted OIDC/OAuth libraries, design negative tests, and apply a security checklist.

## 1. Two distinct questions: logging in and accessing an API

A Dashboard application lets users log in via an OpenID Provider and then read from the Orders API. The system faces **two independent questions**:

**Authentication question:** Which End-User was authenticated by the OP for Dashboard, and what assurances accompany that authentication event?

OIDC defines the **ID token** intended for **Dashboard/Relying Party**, enabling the RP to verify the authentication result and create a session per application policy.

**Authorization question:** Is the client allowed to call the **Orders API**, and with what scopes and permissions on specific resources?

OAuth 2.0 uses an **access token** as the credential for the client to request access at a Resource Server. Orders API must verify the token's audience and resource permissions.

~~~text
OpenID Provider / Authorization Server:
    https://identity.example.test

Relying Party:
    dashboard-web

Resource Server:
    orders-api

ID token:
    aud = dashboard-web
    sub = user-42
    Meaning: authentication assertion intended for the RP

Access token:
    aud = orders-api
    scope = orders:read
    Meaning: credential to access Orders API
~~~

**Both may share the same issuer, the same sub, and the same JWT format, yet must never be used interchangeably.**

## 2. Comparison table: ID token vs access token

| Criterion | ID token (OIDC) | Access token (OAuth 2.0) |
| --- | --- | --- |
| **Purpose** | End-User authentication assertion for the client. | Credential for the Resource Server. |
| **Intended recipient** | Relying Party/client. | Designated API/Resource Server. |
| **audience (aud)** | Usually the RP's **client_id**. | API identifier, e.g. orders-api. |
| **Format** | JWT per OIDC, optionally signed and encrypted per configuration. | JWT, opaque/reference token, or other profile. |
| **Contents** | iss, sub, aud, exp, iat; nonce, auth_time, acr/amr, azp where applicable. | iss, aud, exp, scope, client_id, sub, and bindings per profile. |
| **Verifying party** | RP per OIDC Core rules. | RS per access-token profile/introspection. |
| **Sent as Bearer token to an API?** | **No**, unless an API defines a separate protocol; do not treat ID token as OAuth AT. | **Yes**, if matching audience, token type, and policy. |
| **Proof of OIDC login?** | **Yes**, after full validation by the RP. | **Not automatically**; a token for a resource is not an ID token. |
| **Sufficient permission on a resource?** | No. | Only allows **requesting**; RS still checks scope, permission, tenant. |
| **Lifetime** | Assertion expiry independent of app session. | Credential expiry/status at the RS. |
| **Used to request new tokens?** | Not a refresh token. | A normal access token is not a refresh token either. |

**JWT is a format; ID token/access token are protocol purposes.** A string with three Base64URL parts and a signature does not by itself prove which token type it belongs to.

## 3. What does OpenID Connect add to OAuth 2.0?

OAuth 2.0 is an **authorization framework**. OIDC adds an **End-User identity authentication layer** on top of OAuth mechanisms.

Relevant roles:

- **End-User:** the person being authenticated.
- **OpenID Provider (OP):** the entity providing OIDC authentication services, also acting as the OAuth Authorization Server in the flow.
- **Relying Party (RP):** the client using OIDC to verify authentication results.
- **Resource Server (RS):** the API protecting resources and processing access tokens, potentially including the UserInfo endpoint.

An OP may expose the authorization endpoint, token endpoint, UserInfo, and other APIs, yet **they have distinct security contracts**.

### The openid scope and API scopes

An OIDC authentication request typically has:

~~~text
scope = openid profile email orders:read
~~~

| Scope | Purpose |
| --- | --- |
| **openid** | Requests OIDC authentication service. |
| **profile** | Requests standard profile claims when policy allows. |
| **email** | Requests email claims per OIDC. |
| **orders:read** | Business scope intended for Orders API under separate policy. |

**openid is not an admin role and does not grant orders:approve permissions.** OIDC scopes request authentication/profile details, distinct from authorization scopes for an RS.

Without the **openid** scope/appropriate OIDC protocol, an ordinary OAuth access token **is not automatically an ID token**.

## 4. ID token structure

An ID token is a JWT with standard OIDC claims. Simulated payload example:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "pairwise-user-72a9",
  "aud": "dashboard-web",
  "iat": 1730000000,
  "exp": 1730000600,
  "auth_time": 1729999950,
  "nonce": "EXAMPLE_NONCE_FROM_LOGIN_REQUEST",
  "amr": ["pwd", "otp"],
  "acr": "urn:example:assurance:level2"
}
~~~

This is **illustrative JSON, not a complete JWT**, and the NumericDate values are dummy past data.

| Claim | Meaning | What the RP needs to know |
| --- | --- | --- |
| **iss** | Issuer of the OP. | Must match the trusted issuer selected for the transaction. |
| **sub** | End-User subject at the OP. | Scoped to the issuer, not assumed to be an email/global ID. |
| **aud** | Intended recipient of the ID token. | Must contain the **RP's client_id**. |
| **exp** | Assertion expiration. | Must verify the token has not expired. |
| **iat** | Token issuance timestamp. | May apply freshness/reasonableness checks. |
| **auth_time** | Time the OP authenticated the End-User. | Required when max_age is requested or policy demands it. |
| **nonce** | Binds the ID token to the authentication request. | If sent, must match the transaction's nonce. |
| **acr** | Authentication Context Class Reference. | Interpreted per authentication assurance profile. |
| **amr** | Authentication Methods References. | Not an API permission by itself. |
| **azp** | Authorized Party per OIDC scenarios. | Check against client_id per OIDC rules when present/needed. |
| **at_hash/c_hash** | Hashes binding access token/code in relevant flows. | Check per response type/profile, do not assume always present. |

An ID token **is not required to contain email, display name, picture, roles, or full group memberships**. If more claims are needed, the RP can call **UserInfo** when authorized.

### Subject is not a global identifier across issuers

Two different OPs can issue **sub=user-42** while referring to two different people. Principals should be mapped by:

~~~text
principalKey = (validatedIssuer, validatedSubject)
~~~

OIDC also permits **pairwise subjects**, so an End-User can have different subs across different RPs/sectors. Do not auto-merge accounts solely due to matching emails without a trustworthy identity-linking policy.

## 5. What does an access token contain?

Access tokens serve **OAuth authorization** and do not have to be JWTs.

A JWT access token modeled after RFC 9068 may have payload:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "pairwise-user-72a9",
  "aud": "https://orders.example.test/api",
  "client_id": "dashboard-web",
  "scope": "orders:read",
  "iat": 1730000000,
  "nbf": 1730000000,
  "exp": 1730000900,
  "jti": "example-access-token-id"
}
~~~

Illustrative header:

~~~json
{
  "typ": "at+jwt",
  "alg": "RS256",
  "kid": "example-key-id"
}
~~~

This **is not a real access token**. The RS must not merely decode JSON and trust claims without verifying signature/issuer/profile.

### Opaque access tokens

An AS may issue an opaque value not self-readable like a JWT:

~~~text
access_token = "EXAMPLE_OPAQUE_BEARER_TOKEN"
~~~

The RS can query a trusted **introspection endpoint** for active status, audience, scope, client_id, and related state. A client must not rely on whether a token looks like JWT or opaque to assign user identity.

### Access tokens can represent workloads

With **client_credentials**, an access token typically represents a client/service principal without necessarily having an End-User. A service token's sub claim must never be interpreted by an RP as a user login just because it is a valid string.

### Both audience and scope must be checked

**aud** determines **which RS may accept the token**; **scope** limits granted actions. The RS must also enforce permissions on specific records and the current tenant.

If a token has scope **orders:read** but aud=reports-api, **Orders must reject it**. If aud=orders-api but scope is only orders:read, the **orders:approve** endpoint must still reject it.

## 6. Diagram of the two trust boundaries

~~~mermaid
flowchart LR
    U["Browser / End-User"] -->|"OIDC authorization"| OP["OpenID Provider / AS"]
    OP -->|"ID token + access token"| RP["Relying Party"]
    RP -->|"Validate ID token: aud=client_id, iss, exp, nonce"| S["Login/session"]
    RP -->|"Bearer access token"| RS["Orders API"]
    RS -->|"Validate AT: aud=Orders, iss, type, scope, exp"| P["API permission"]
    P -->|"Tenant/ownership"| D[("Orders DB")]
~~~

**The RP is trusted to handle sessions after ID token validation. The RS is trusted to enforce resource authorization after access token validation.** Success at one step does not substitute for the other.

## 7. Authorization Code + PKCE: receiving both tokens together

~~~mermaid
sequenceDiagram
    participant U as Browser
    participant RP as Relying Party
    participant OP as OpenID Provider / AS
    participant RS as Orders API

    RP->>RP: Generate state, PKCE verifier/challenge, and nonce if used
    RP->>U: Redirect to /authorize
    U->>OP: Authorization request scope=openid
    OP->>OP: Authenticate user and check grant/consent/policy
    OP-->>U: Redirect code and state
    U->>RP: Callback code + state
    RP->>RP: Check state, issuer, and pending transaction
    RP->>OP: HTTPS POST /token code + verifier and client auth if needed
    OP->>OP: Check single-use code, PKCE, client/redirect/grant
    OP-->>RP: ID token + access token (RT if policy grants)
    RP->>RP: Verify ID token, create session per policy
    RP->>RS: HTTPS request + access token
    RS->>RS: Validate token, scope, permission
    RS-->>RP: Data or denial
~~~

- **state** binds the authorization response to the browser/client transaction.
- **PKCE** binds the code to the verifier, checked at the token endpoint.
- **nonce** links the ID token to the OIDC authentication request when used.
- **iss/issuer** identifies the right OP; multiple AS setups require mix-up protection.

PKCE does not replace ID token validation; nonce does not replace state; ID token does not replace access token.

## 8. HTTP Authorization Code + PKCE example

All token/code/nonce values here are placeholders.

### 8.1 Authorization request

~~~http
GET /authorize?response_type=code&client_id=dashboard-web&redirect_uri=https%3A%2F%2Fapp.example.test%2Foauth2%2Fcallback&scope=openid%20profile%20orders%3Aread&state=EXAMPLE_STATE&nonce=EXAMPLE_NONCE&code_challenge=EXAMPLE_S256_CHALLENGE&code_challenge_method=S256 HTTP/1.1
Host: identity.example.test
~~~

Real requests travel over HTTPS, redirect URIs must match registration, and challenges/verifiers must be generated per PKCE.

### 8.2 Authorization response

~~~http
HTTP/1.1 302 Found
Location: https://app.example.test/oauth2/callback?code=EXAMPLE_CODE&state=EXAMPLE_STATE
~~~

The RP checks state/issuer before token exchange.

### 8.3 Token request

~~~http
POST /token HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&client_id=dashboard-web&code=EXAMPLE_CODE&redirect_uri=https%3A%2F%2Fapp.example.test%2Foauth2%2Fcallback&code_verifier=EXAMPLE_PKCE_VERIFIER
~~~

This example omits client authentication to depict a public client; **confidential backends must authenticate using their registered method**.

### 8.4 Token response

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "id_token": "EXAMPLE_OIDC_ID_TOKEN",
  "access_token": "EXAMPLE_ORDERS_ACCESS_TOKEN",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "openid profile orders:read",
  "refresh_token": "EXAMPLE_OPTIONAL_REFRESH_TOKEN"
}
~~~

ID token and access token appear in the same JSON **yet have distinct destinations and checks**. A refresh token appears only when grant/policy allows; the 900-second TTL is also illustrative.

### 8.5 Calling the Resource Server

Correct:

~~~http
GET /api/orders HTTP/1.1
Host: orders.example.test
Authorization: Bearer EXAMPLE_ORDERS_ACCESS_TOKEN
~~~

Wrong:

~~~http
GET /api/orders HTTP/1.1
Host: orders.example.test
Authorization: Bearer EXAMPLE_OIDC_ID_TOKEN
~~~

Orders API **must not accept an ID token in place of an OAuth access token**.

## 9. How the RP validates an ID token per OIDC

An ID token is not valid merely because it **has three Base64URL segments** or contains a sub claim.

Core steps of ID token validation:

1. **Issuer:** iss matches the configured/selected OP for the transaction.
2. **Signature and algorithm:** verify using trusted keys/algorithms per OP metadata, not a rogue host self-designated in the JWT header.
3. **Audience:** aud contains the RP's client_id; apply OIDC rules for **azp** and multi-aud when present.
4. **Time:** exp has not passed; iat is checked per freshness policy.
5. **Nonce:** if the RP sent a nonce, verify the token's nonce matches the stored transaction value.
6. **auth_time:** when requesting **max_age**, require and check auth_time per OIDC rules.
7. **Flow-specific claims:** check at_hash/c_hash in flows/profiles that require them.
8. **Principal mapping:** map (issuer, sub) to an account only per trusted policy.

### Issuer must not be selected from a self-asserted callback

~~~text
Expected OP:
    https://identity.example.test

Received iss:
    https://unexpected.example.test

Result:
    DENY
~~~

Never fetch **jwks_uri**, token endpoints, or keys from a URL suggested by an untrusted callback/ID token and replace your trust configuration.

### Audience is the client ID, not an API

~~~text
RP client_id:
    dashboard-web

ID token aud:
    dashboard-web

Result:
    Matches RP audience (other checks still needed)
~~~

If the ID token has aud=mobile-app, Dashboard rejects it even if iss/sub/signature are valid.

If aud has multiple elements, the client processes azp per OIDC; do not treat an ID token from another client under the same issuer as usable across all clients.

### auth_time is not iat

iat is token issuance time, whereas auth_time is End-User authentication time. A freshly issued ID token **does not prove the user just completed MFA** if auth_time is old. With **max_age** or policy step-up, check the proper semantics.

### Do not enable alg=none arbitrarily

Some OIDC profiles/negotiations have very narrow exceptions; normal production RPs should require signatures and properly configured algorithms. **Decoding into JSON is not verification.**

## 10. Pseudocode to create a session after validating the ID token

~~~text
function onOidcCallback(browserSession, response):
    state = strictParseState(response)
    tx = browserSession.pending.removeAtomically(state)

    if tx missing or expired:
        DENY("unexpected_callback")

    verifyIssuerResponseAgainstExpectedOp(response, tx.issuer)

    if response.error is present:
        STOP_WITH_SAFE_ERROR()

    code = strictParseAuthorizationCode(response)

    tokens = exchangeAtTrustedTokenEndpoint(
        issuer = tx.issuer,
        code = code,
        redirectUri = tx.redirectUri,
        pkceVerifier = tx.verifier,
        clientAuthentication = registeredMethod
    )

    idToken = trustedOidcLibrary.validateIdToken(
        tokens.id_token,
        expectedIssuer = tx.issuer,
        expectedClientId = tx.clientId,
        expectedNonce = tx.nonce if one was sent,
        requiredAuthTime = tx.maxAge if requested,
        trustedKeysAndAlgorithms = configuredOpMetadata
    )

    if idToken invalid:
        DENY("invalid_id_token")

    principal = trustedAccountMapping(
        idToken.issuer,
        idToken.subject
    )

    if principal disabled or sessionPolicyDenies(principal):
        DENY("account_not_allowed")

    rotateOrCreateSession(browserSession, principal)

    // Access token belongs to the token manager, not the ID token.
    // Do not send the ID token as a Bearer AT to a Resource Server.
~~~

This is responsibility pseudocode; **do not hand-roll JOSE/OIDC cryptography**. Additional steps must follow the OIDC flow, browser session policy, and application profile.

## 11. Resource Server validates access tokens under a different contract

Orders API receives an **access token**, and does not re-run OIDC browser login.

For a JWT AT per RFC 9068:

~~~text
1. Extract Bearer credential from a supported transport.
2. Verify issuer, signature, algorithm, and trusted keys.
3. Check token type/profile matches access token.
4. Check audience targets Orders API.
5. Check exp/nbf and required claims.
6. Check endpoint scope.
7. Check client/principal, tenant, permission, and resource state.
8. Process request only if all pass.
~~~

For an opaque AT, the RS can introspect:

~~~http
POST /introspect HTTP/1.1
Host: identity.example.test
Authorization: Basic EXAMPLE_RS_AUTH
Content-Type: application/x-www-form-urlencoded

token=EXAMPLE_OPAQUE_ACCESS_TOKEN
~~~

Illustrative verified metadata:

~~~json
{
  "active": true,
  "sub": "pairwise-user-72a9",
  "client_id": "dashboard-web",
  "aud": "https://orders.example.test/api",
  "scope": "orders:read",
  "exp": 1730000900
}
~~~

**active=true is not enough**. Orders still checks audience, token type, scope, and permissions. Introspection must have TLS/client authorization and bounded caching aligned with revocation policy.

**Do not use an ID token with aud=dashboard-web at an API expecting aud=orders-api** even if both are signed by the same issuer.

## 12. UserInfo: fetching profile claims with an access token

OIDC defines the **UserInfo endpoint**, where the RP can retrieve authorized End-User claims. The RP calls UserInfo using an **appropriate access token**, not the ID token.

~~~mermaid
sequenceDiagram
    participant RP as Relying Party
    participant OP as OpenID Provider
    participant UI as UserInfo Endpoint

    RP->>OP: Authorization Code + PKCE
    OP-->>RP: ID token and access token
    RP->>RP: Validate ID token
    RP->>UI: GET /userinfo with Bearer access token
    UI->>UI: Validate token and claims policy
    UI-->>RP: Claims including sub
    RP->>RP: Verify UserInfo sub matches ID token sub
~~~

~~~http
GET /userinfo HTTP/1.1
Host: identity.example.test
Authorization: Bearer EXAMPLE_USERINFO_ACCESS_TOKEN
~~~

~~~json
{
  "sub": "pairwise-user-72a9",
  "name": "Example User",
  "email": "user@example.test",
  "email_verified": true
}
~~~

**The RP must verify that sub in the UserInfo Response matches sub in the ID token exactly**. If they differ, UserInfo claims must not be used to update the logged-in user's session.

Do not assume an access token meant for UserInfo will also be accepted by Orders API. An AT's audience/resource must fit the target RS; if a profile permits multiple audiences, the AS/RS must have a strict contract.

UserInfo is **not mandatory** for every login; the ID token may suffice for basic authentication per policy.

## 13. Custom roles in an ID token do not become API permissions

An OP can include claims such as **roles**, **groups**, **department**, or **tenant** in an ID token under a custom contract. Those claims are not proof that the ID token is permitted at a Resource Server.

Suppose Dashboard receives an ID token for client_id dashboard-web with a custom claim **roles = [order_manager]**. Dashboard may use verified info to adjust the UI per policy. However, when the user asks to approve Order #123, Orders API must still:

1. Receive an **access token** matching the token profile and Orders audience.
2. Verify issuer, signature or introspection, expiration, and scope orders:approve.
3. Identify the principal from verified data; distinguish users from service identities.
4. Read tenant/owner/status of Order #123 from trustworthy data.
5. Enforce current permissions and separation-of-duties rules.
6. Execute the change inside a controlled transaction.

A browser can modify request bodies, headers, or localStorage. Never trust a **role=admin** field submitted by the frontend. Even roles inside a signed JWT can be **stale** or lack tenant scoping.

### Role claim vs scope

| Component | Source/purpose | Enforcing party |
| --- | --- | --- |
| **roles in ID token** | Custom claim sent by OP to client under authentication/identity contract. | RP may use per policy, does not replace API authorization. |
| **scope in access token** | OAuth permission requested and granted by AS per client/grant/resource. | RS checks scope for endpoint. |
| **permission on resource** | Specific rights by role, tenant, ownership, business state. | RS/policy engine enforces per request. |

An End-User holding role order_manager in tenant-blue does not implicitly have permissions in tenant-green.

## 14. ID token expiry is not login session expiry

For instance, a user logs in at 10:00. The RP checks the ID token, sets a session cookie, and manages the session using the application's own idle/absolute timeout. The ID token expires at 10:05, yet the session may still be accepted at 10:10 if **session policy** allows.

This is not inherently a bug, because an ID token is an assertion verified at a point in time; the RP session has a separate lifecycle.

Conversely, an End-User may be disabled after the ID token is issued. **A signed JWT does not automatically update** account status. The RP needs session invalidation strategies, logout where applicable, account status checks, or reauthentication requirements.

| Milestone | Meaning | Checking party |
| --- | --- | --- |
| **ID token iat** | When the token was issued. | RP. |
| **auth_time** | When the user authenticated at the OP. | RP when freshness/max_age is needed. |
| **ID token exp** | When the assertion expires. | RP. |
| **Access token exp** | When the API credential expires. | Resource Server. |
| **Refresh token lifetime** | Whether new tokens can still be requested at the AS. | Authorization Server. |
| **App session timeout** | Whether the app cookie/session is still valid. | RP/backend. |

### auth_time differs from iat

An ID token newly issued by the OP from an existing logged-in session may have a **recent iat but an old auth_time**. If a sensitive action requires the user to have reauthenticated or completed MFA recently, the RP must use **max_age, auth_time, and acr/amr** per profile/policy. Checking only that a token was newly issued is insufficient.

### Access tokens have independent lifecycles

An access token can expire before or after the ID token. Orders API must validate the request's AT rather than relying on the ID token in the RP session still being valid. Successful RP login also does not prove the client was granted scope for Payments API.

## 15. Refresh token is a third credential

OIDC Code flow can yield a **refresh token** if the AS/OP and policy allow it.

| Token | Proper recipient | Purpose |
| --- | --- | --- |
| **ID token** | Relying Party/client. | Verify the End-User authentication event. |
| **Access token** | Resource Server/API. | Request access per grant. |
| **Refresh token** | AS token endpoint. | Exchange for new tokens while grant/RT remains valid. |

Do not send refresh tokens to Orders API; nor treat an ID token as a refresh token.

With a refresh_token grant, the OP **may** issue a new ID token alongside a new access token per OIDC profile. If so, the RP must still verify the new ID token under appropriate rules. **Refreshing does not mean the user just logged in again or completed fresh MFA.**

Refresh tokens require secure storage, client binding, rotation or sender-constraining per client type, revocation, and lifetime bounds. Never write RTs into logs or URLs.

## 16. Client credentials does not mean an End-User logged in

A workload like nightly-report-worker can use **client_credentials** to request an access token with aud=reports-api and scope=reports:generate.

The AS authenticates the confidential client, enforces client/resource/scope policy, and issues an AT for the workload. **This grant does not inherently involve an End-User**, nor issue an OIDC ID token representing a logged-in person.

Even if an access token carries a sub claim, the RS must interpret sub per the grant/token profile. A service principal ID matching a user's account name is not a reason to grant that user's permissions.

If workload identity is needed, use appropriate machine-to-machine client authentication/authorization and token profiles. If End-User login is needed, use the right OIDC flow.

## 17. Preventing cross-JWT confusion and token substitution

Suppose the same OP signs both ID tokens and JWT access tokens with the same key set. An API that checks only **signature and exp** and accepts any JWT risks mistakenly accepting Dashboard's ID token.

This is **cross-JWT confusion**: a token valid in one context is used in another context.

Checks must remain clearly separated:

| Condition | RP validating ID token | Orders API validating access token |
| --- | --- | --- |
| **Issuer** | OP of the authentication transaction. | AS configured as trusted by the RS. |
| **Audience** | client_id of the RP. | Resource identifier of Orders API. |
| **Token profile** | OIDC ID token. | JWT AT per RFC 9068 or opaque per contract. |
| **Signature** | Algorithms/keys per OP config. | Algorithms/keys per RS config. |
| **Nonce** | Verified if RP sent it in auth request. | Never use OIDC nonce as API permission. |
| **Scope** | ID token is not an API grant. | RS checks endpoint scope. |
| **Principal** | End-User mapping per issuer/sub. | User/service identity per grant/profile. |
| **Policy** | Create and manage application session. | Decide operations on records/tenants. |

A **token type marker** like typ=at+jwt is a helpful part of the RFC 9068 JWT access-token profile, but does not replace checking signature, issuer, audience, and scope.

Some OPs do not put a uniform typ=ID_TOKEN label on every ID token. RPs should use a **dedicated OIDC verifier**, rather than guessing from a custom header alone.

### What if aud happens to collide?

A poorly isolated configuration could cause an RP's client_id to match an API's audience identifier. In that case, **checking aud alone is insufficient** to prevent misaccepting an ID token.

The RS must also validate **token type/profile, claim set, trusted issuer, and contractual bindings**. Identifiers and validation rules should be separated to curb cross-JWT confusion per RFC 8725.

## 18. Java/Spring Security: separating login and API

An application with both a browser UI and a REST API can use **two distinct SecurityFilterChains**: one for OAuth2 Login/OIDC, and one for the JWT OAuth Resource Server.

Java/Spring Security 6 example:

    import org.springframework.context.annotation.Bean;
    import org.springframework.context.annotation.Configuration;
    import org.springframework.core.annotation.Order;
    import org.springframework.security.config.Customizer;
    import org.springframework.security.config.annotation.web.builders.HttpSecurity;
    import org.springframework.security.web.SecurityFilterChain;

    @Configuration
    public class OidcAndApiSecurity {
        @Bean
        @Order(1)
        SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
            http
                .securityMatcher("/api/**")
                .authorizeHttpRequests(auth ->
                    auth.anyRequest().authenticated()
                )
                .oauth2ResourceServer(oauth ->
                    oauth.jwt(Customizer.withDefaults())
                );
            return http.build();
        }

        @Bean
        @Order(2)
        SecurityFilterChain webChain(HttpSecurity http) throws Exception {
            http
                .authorizeHttpRequests(auth -> auth
                    .requestMatchers("/", "/login/**", "/oauth2/**")
                        .permitAll()
                    .anyRequest().authenticated()
                )
                .oauth2Login(Customizer.withDefaults());
            return http.build();
        }
    }

**This is an example of organizing security boundaries, not a complete production configuration.** You must add client registration, issuer metadata, PKCE/state, cookie/session/CSRF, audience validator, JWT type/profile, endpoint permissions, and security error handling.

Specifically, merely enabling **oauth2ResourceServer().jwt()** does not prove the app has fully configured RFC 9068 **typ=at+jwt** or **aud=orders-api**. Appropriate validators must be wired into JwtDecoder and authorization rules.

### Audience validator for Orders API

    import java.util.List;
    import org.springframework.security.oauth2.core.OAuth2Error;
    import org.springframework.security.oauth2.core.OAuth2TokenValidator;
    import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
    import org.springframework.security.oauth2.jwt.Jwt;

    public final class OrdersAudienceValidator
            implements OAuth2TokenValidator<Jwt> {

        private static final String EXPECTED =
                "https://orders.example.test/api";

        @Override
        public OAuth2TokenValidatorResult validate(Jwt token) {
            List<String> audiences = token.getAudience();
            boolean valid = audiences != null
                    && audiences.size() == 1
                    && EXPECTED.equals(audiences.get(0));

            if (valid) {
                return OAuth2TokenValidatorResult.success();
            }
            return OAuth2TokenValidatorResult.failure(
                new OAuth2Error(
                    "invalid_token",
                    "Access token audience mismatch",
                    null
                )
            );
        }
    }

This illustrative validator **only checks audience**, enforcing a single-recipient policy. It must be combined with issuer, signature, algorithm, time, token type, and scope checks. **Do not use it for ID tokens**, since ID tokens carry the RP/client audience.

### Do not hand-roll JOSE validation in controllers

Do not merely Base64URL-decode header/payload and trust the JSON, or fetch a JWKS URL from a JWT header pointing to an arbitrary host. Use vetted OIDC/OAuth/JOSE libraries configured with trusted OPs/issuers/keys.

## 19. Backend-for-Frontend, cookie sessions, and access tokens

In the **BFF pattern**, the browser can hold only an application session cookie. The backend receives the code, exchanges it at the token endpoint, validates the ID token, and stores OAuth tokens per server-side policy.

Responsibility flow:

1. Browser initiates login through the BFF.
2. BFF executes Authorization Code + PKCE and checks state/issuer.
3. BFF validates the **ID token** to identify the End-User and create a session.
4. BFF stores **access token/refresh token** in a protected token manager.
5. BFF calls Orders API using an **access token intended for Orders**, not the ID token.
6. Orders API checks the AT and data permissions.

BFF reduces the need for browser JavaScript to hold long-lived tokens, but **does not replace Resource Server validation**.

If an API instead uses browser cookies rather than a Bearer AT, dedicated **session authentication and CSRF protection** must be designed. Never adopt a rule like "having a session cookie or any JWT from the same issuer lets all APIs pass".

## 20. Scenario: Alice logs into Dashboard then reads Orders

System setup:

- OP/AS: https://identity.example.test.
- RP: dashboard-web at https://app.example.test.
- RS: Orders API at https://orders.example.test/api.
- Alice: order_manager in tenant-blue, only order_viewer in tenant-green.

### A. Login

RP starts OIDC Authorization Code + PKCE and receives an ID token after token exchange.

RP verifies **iss=https://identity.example.test**, **aud=dashboard-web**, signature, exp, and transaction nonce when present. RP then maps issuer+sub to Alice's account and creates a session if account policy permits.

### B. API request

RP/BFF sends an **access token** to Orders with **aud=https://orders.example.test/api** and scope **orders:read**.

Orders API checks token and permissions. Alice does not automatically gain permission to edit tenant-green orders simply because she authenticated at the OP or holds a role in tenant-blue.

### C. Misused token

If the BFF sends the ID token in Orders' Authorization header, the API must reject it for **wrong purpose/type/audience**, even though RP login succeeded.

### D. Permission changes

If Alice's manager role is revoked after tokens are issued, unexpired ID tokens/AT JWTs may still carry a stale snapshot. The RS must follow **permission freshness/revocation** policies and check current resource state.

## 21. Common mistakes

| Mistake | Why is it dangerous? | Remediation |
| --- | --- | --- |
| Sending ID token to API as Bearer. | Token is not intended for the RS. | Use an AT with the right audience/type. |
| Using AT as ID token to log in. | Violates OIDC RP contract. | Validate an OIDC ID token. |
| Decoding JWT payload only. | Does not verify source/integrity. | Verify signature, issuer, aud, time, profile. |
| Checking only signature and exp. | Tokens from another client/API could be accepted. | Check audience and token type. |
| RP accepting ID token with another client's aud. | Client substitution. | OIDC aud/azp validation. |
| Not checking a sent nonce. | ID token replay/injection. | Match nonce to authentication transaction. |
| Skipping state/PKCE checks. | Login CSRF or code interception. | Authorization Code + PKCE and state binding. |
| Picking token endpoint from self-declared callback. | Leaks code/verifier/secret to wrong issuer. | Trusted metadata and mix-up defense. |
| Using email as the sole identity key. | Confuses users across issuers. | Issuer+sub and account linking policy. |
| Not checking UserInfo sub. | Mixes another user's claims. | Exact sub match against ID token. |
| Trusting ID token roles for API permissions. | Stale roles, wrong audience/tenant. | RS checks AT and resource policy. |
| Using ID token exp as AT lifetime. | Different lifecycles. | Enforce each token/session separately. |
| Sending RT to an API. | Exposes long-lived credential, wrong purpose. | RT only at AS token endpoint. |
| Treating client credentials as user login. | Confuses service principal with End-User. | Separate grant/principal types. |
| Enabling JWT alg=none arbitrarily. | Unverified assertions. | Trusted algorithms/keys per profile. |
| Writing raw ID/AT/RT to logs. | Leaks claims, tokens, and session context. | Redaction, least privilege, and retention. |

## 22. Negative tests

| Test | Scenario | Result |
| --- | --- | --- |
| Valid ID token. | RP receives ID token with valid issuer/aud/nonce/exp. | Proceed to session policy. |
| Wrong ID token issuer. | Same sub but different OP. | RP rejects. |
| Wrong ID token audience. | aud=mobile-app instead of dashboard-web. | RP rejects. |
| Wrong multi-aud azp. | azp differs from client_id. | RP rejects per OIDC. |
| Expired ID token. | exp has passed. | RP rejects. |
| Invalid ID token signature. | Payload altered. | RP rejects. |
| Algorithm outside policy. | Unsigned or unaccepted alg. | RP rejects. |
| Missing nonce. | Nonce was sent but missing in ID token. | RP rejects. |
| Different nonce. | Token from another transaction. | RP rejects. |
| Missing auth_time with max_age. | max_age requested but claim missing. | RP rejects per OIDC. |
| Stale auth_time. | Fails freshness. | Require reauth or reject. |
| ID token at API. | Send ID token as Bearer to Orders. | RS rejects. |
| AT used for login. | RP uses access token instead of ID token. | RP rejects. |
| Wrong AT audience. | aud=reports-api sent to Orders. | RS rejects. |
| Insufficient AT scope. | orders:read for approve endpoint. | RS rejects. |
| Expired AT. | exp has passed. | RS rejects. |
| Active opaque AT with wrong aud. | Introspection active=true for another RS. | RS rejects. |
| UserInfo sub mismatch. | ID token Alice, UserInfo Bob. | RP rejects claims. |
| Two issuers same sub. | OP-A/OP-B both user-42. | Do not auto-merge accounts. |
| Client credentials faking End-User. | Service AT sent to RP login. | Do not create user session. |
| Revoked role. | ID token unexpired, permissions changed. | RS enforces freshness policy. |
| Callback wrong state. | Transaction from another session. | RP rejects. |
| PKCE wrong verifier. | Code-A with verifier-B. | AS rejects. |
| Issuer mix-up. | OP-B response for OP-A transaction. | RP rejects. |
| RT used as API AT. | Refresh token sent to Orders. | RS rejects. |
| Spoofed JWT typ. | typ=at+jwt but bad signature. | RS rejects. |
| Introspection outage. | RS cannot verify opaque token. | Fail safe. |
| Colliding audience identifier. | ID token aud collides with RS due to config. | RS enforces separate type/profile check. |
| Cross-tenant. | AT right aud but order in another tenant. | RS rejects per policy. |

### Minimum matrix

**For a system with RP client_id=dashboard-web and RS audience=orders-api:**

1. ID token aud=dashboard-web at RP: check OIDC authentication, without skipping account policy.
2. ID token aud=dashboard-web at Orders API: **DENY**.
3. Access token aud=orders-api at Orders API: check scope/permissions next.
4. Access token aud=orders-api at RP ID-token validator: **DENY**.
5. Access token aud=payments-api at Orders API: **DENY**.

## 23. Pre-production checklist

1. **Boundaries:** Are OP/AS, RP, and RS clearly separated?
2. **OIDC request:** Are scope openid, client registration, and redirect URI accurate?
3. **Flow:** Authorization Code + PKCE, state, and issuer correlation?
4. **ID token signature:** Does the RP verify alg/keys from a trusted issuer?
5. **Issuer:** Does ID token iss match the transaction's OP?
6. **Audience:** Does ID token aud contain client_id, with azp handled per OIDC?
7. **Timestamps:** exp/iat, and auth_time when max_age is requested?
8. **Nonce:** If sent, does the RP verify ID token nonce?
9. **Mapping:** Identity key issuer+sub, with a linking policy?
10. **UserInfo:** Using the right access token, with sub matching ID token?
11. **AT profile:** Does RS accept only profile-compliant JWT access tokens or introspected opaque tokens?
12. **AT audience:** Does RS enforce the exact resource identifier, rejecting ID tokens?
13. **AT scope:** Does RS enforce endpoint scope; openid/profile/email do not replace permissions?
14. **Resource policy:** Does RS check tenant, ownership, and record state?
15. **Service identity:** Are client credentials prevented from being treated as End-User logins?
16. **Refresh:** Is RT used only at the token endpoint, with storage/rotation/revocation policies?
17. **Session:** Does the RP manage session TTL/logout/account status independently?
18. **Freshness:** Do sensitive actions enforce appropriate max_age/auth_time/step-up?
19. **Cross-token:** Are ID token and AT validators distinct to prevent JWT confusion?
20. **TLS:** Are all hops carrying codes/tokens over HTTPS with hostname validation?
21. **Logs:** Are raw ID tokens, ATs, RTs, codes, verifiers, and client secrets kept out of logs?
22. **Negative tests:** Are there tests for ID-token-at-API, AT-as-ID-token, wrong aud/issuer/type/nonce/azp/UserInfo sub?

## Conclusion

**ID tokens and access tokens cannot be used interchangeably**, even when the same OpenID Provider issues both during the same Authorization Code + PKCE flow.

- An **ID token** is an **authentication assertion intended for the Relying Party/client**. The RP must verify issuer, signature/algorithm, audience=client_id, expiration, and nonce/auth_time/azp per OIDC.
- An **access token** is a **credential intended for a Resource Server**. The RS verifies audience, token type/profile, scope, status, and resource permissions. Access tokens may be JWT or opaque.
- A **refresh token**, if issued, is used at the AS token endpoint to request new tokens, never as proof of login or an API credential.

Separating **authentication at the RP** from **authorization at the RS** prevents token substitution, cross-JWT confusion, and the misconception that **successful login automatically grants all API permissions**.

### References

- [OpenID Connect Core 1.0 — ID Token](https://openid.net/specs/openid-connect-core-1_0.html#IDToken)
- [OpenID Connect Core 1.0 — ID Token Validation](https://openid.net/specs/openid-connect-core-1_0.html#IDTokenValidation)
- [OpenID Connect Core 1.0 — Code Flow](https://openid.net/specs/openid-connect-core-1_0.html#CodeFlowAuth)
- [OpenID Connect Core 1.0 — UserInfo](https://openid.net/specs/openid-connect-core-1_0.html#UserInfo)
- [OpenID Connect Core 1.0 — UserInfo Validation](https://openid.net/specs/openid-connect-core-1_0.html#UserInfoResponseValidation)
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 7636 — Proof Key for Code Exchange](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8414 — Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html)
