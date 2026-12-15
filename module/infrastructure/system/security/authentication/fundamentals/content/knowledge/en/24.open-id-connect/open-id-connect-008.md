# OIDC Validation — Verifying OpenID Connect Tokens and Authentication Results

> **Chapter:** OpenID Connect  
> **Topic:** OIDC Validation

**OIDC validation** is the set of checks an application performs before trusting an authentication outcome issued by an OpenID Provider (OP). An application cannot simply decode a JWT and read its claims; it must verify the signature against trusted keys, issuer, audience, expiration, `nonce`, and login transaction bindings. Only then does the application map the subject to an internal account, establish a session, and enforce authorization.

OpenID Connect (OIDC) adds an authentication layer on top of OAuth 2.0. The **ID token** carries information about the authentication event and is intended for the client / Relying Party (RP); the **access token** is intended for resource servers to access APIs; the **refresh token** is used to request new tokens. The three token types have distinct purposes and verification rules. Confusing them is one of the most common causes of accepting the wrong token or granting a session to the wrong identity.

This lesson belongs to the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, connecting credentials, MFA, passkeys, tokens, sessions, identity linking, and account recovery. The focus is on validating OIDC against the right configured issuer and client, protecting callbacks, preventing token substitution/replay, handling JWKS/key rotation, and maintaining the boundary between authentication and authorization.

## 1. Learning Outcomes

After this lesson, learners will be able to:

1. Distinguish ID tokens, access tokens, and refresh tokens, identifying which component is responsible for verifying each type.
2. Verify JWT signatures using public keys obtained from the JWKS of a trusted issuer.
3. Validate the ID token's issuer, audience, authorized party, subject, expiration, and `nonce`.
4. Verify access tokens according to token type and resource server contract, never substituting an ID token.
5. Safely handle discovery metadata, JWKS caching, unknown key IDs, and signing-key rotation.
6. Bind callbacks to the exact authorization transaction using `state`, `nonce`, and PKCE.
7. Validate UserInfo responses and correlate their subject with the ID token.
8. Identify token substitution, issuer mix-up, algorithm confusion, replay, open redirects, and claim-mapping errors.
9. Build a test plan for valid tokens, forged tokens, wrong-audience tokens, expired tokens, and key rotation.

## 2. Where Does OIDC Validation Fit in the Login Flow?

OIDC validation takes place after the RP receives the authorization response and exchanges the authorization code for a token response, or when the RP receives an ID token through a protocol-permitted flow. In the Authorization Code flow, the RP typically performs code exchange at the token endpoint on the backend and then verifies the ID token before establishing an application session.

~~~mermaid
sequenceDiagram
    participant U as User / Browser
    participant R as RP
    participant O as OpenID Provider
    participant J as JWKS endpoint
    U->>R: Start login
    R->>R: Generate state, nonce, PKCE verifier
    R-->>U: Redirect authorization request
    U->>O: Authorization request
    O->>U: Authenticate credentials and MFA if needed
    O-->>U: Redirect back to RP with authorization code + state
    U->>R: Callback
    R->>R: Verify state and transaction
    R->>O: Exchange code + PKCE verifier at token endpoint
    O-->>R: ID token, access token, optionally refresh token
    R->>J: Fetch public key if not yet cached
    J-->>R: JWKS
    R->>R: Verify signature and validate ID token claims
    R->>R: Map issuer + subject
    R->>R: Create local session
    R-->>U: Login succeeded
~~~

The diagram depicts the Authorization Code flow. With implicit or hybrid flows, tokens may traverse the front channel and require additional checks such as hash claims; do not choose legacy flows merely to simplify integration. New applications typically prefer Authorization Code + PKCE under current OIDC/OAuth configurations.

### 2.1. Responsibility Boundaries

| Component | Verification Responsibility |
| --- | --- |
| **RP / OIDC client** | Authorization response, `state`, code exchange, ID token, `nonce`, and subject mapping |
| **Authorization server / OP** | Credentials, MFA, client registration, code, PKCE, and token issuance |
| **Resource server** | Access tokens intended for its API: issuer, audience, signature/introspection, expiry, scope |
| **UserInfo endpoint** | Appropriate access token and response subject matching the ID token's subject |
| **Application authorization** | Membership, tenant, action, resource, and current permissions |

Do not offload verification responsibilities to the browser simply because the browser receives the callback. For confidential web clients, code exchange and token verification should happen on the backend. Public clients must enforce PKCE and store tokens according to platform protection capabilities.

## 3. Distinguishing ID Token, Access Token, and Refresh Token

| Token | Primary Consumer | Used For | Not Used For |
| --- | --- | --- | --- |
| **ID token** | OIDC RP/client | Verifying authentication event and subject | Calling APIs in place of an access token |
| **Access token** | Resource server/API | Accessing APIs within granted audience/scope | Automatically creating an RP login session unless a dedicated protocol specifies it |
| **Refresh token** | Client at token endpoint | Requesting new access tokens per policy | Sending to resource servers or browser URLs |

An ID token is normally a signed JWT. An access token may be a JWT or an opaque string; the RP should not assume the access token format unless specified by contract. A refresh token is typically an opaque credential and must be protected as a secret.

### 3.1. Why Not Use an Access Token as an ID Token?

An access token's audience is typically an API/resource server, whereas an ID token's audience is the RP's client ID. The two tokens have different purposes. If an RP accepts an access token as login proof without an appropriate validation profile, a token meant for another API could be used to create a session in the wrong application.

Similarly, a resource server should not accept an ID token merely because it is a validly signed JWT. ID tokens are not issued to authorize API access.

### 3.2. A Token Is Not a Session

An ID token is proof of an authentication event; the RP typically creates its own separate session after verification. A session may outlive the ID token per application policy and be revoked independently of ID token expiration. Access tokens have their own lifetimes and audiences. Logout must handle sessions/tokens per design rather than simply deleting the ID token from the client.

## 4. Source of Trust: Issuer and Discovery Metadata

Before verifying a token, the RP must know exactly **which issuer is trusted**. The issuer is the OP's identifier, usually an HTTPS URL. The RP should retrieve OIDC discovery configuration from a registered and verified issuer, never taking an arbitrary issuer from an unverified token.

### 4.1. Discovery Document

OIDC Discovery provides metadata such as:

- `issuer`;
- `authorization_endpoint`;
- `token_endpoint`;
- `userinfo_endpoint`;
- `jwks_uri`;
- `end_session_endpoint` if supported;
- supported response types and subject types;
- supported signing algorithms;
- token endpoint authentication methods;
- related features and policies.

The RP must verify that the `issuer` field in discovery metadata **matches the configured issuer exactly**. Endpoints must use HTTPS and belong to an accepted trust configuration. Never automatically trust a metadata document merely because it was successfully fetched over the network.

### 4.2. Never Let the Token Control Where Keys Are Fetched

A JWT header may contain fields like `kid`, `alg`, and sometimes key-reference URLs. The RP must not use `jku`/`x5u` or token-declared URLs to fetch arbitrary keys. Verification keys must come from the JWKS endpoint bound to the trusted issuer. This prevents SSRF, key substitution, and issuer confusion.

### 4.3. Multiple Issuers

If the RP supports multiple IdPs, each transaction must bind to a specific issuer/client configuration. Never simply read the `iss` claim from an unverified token and select the matching configuration. The workflow must:

1. Select the IdP from a verified tenant/trust registry;
2. Store issuer, client ID, redirect URI, and transaction ID server-side;
3. Bind the callback to that transaction;
4. Verify the token using keys belonging to the selected issuer;
5. Verify `iss` in the token matches the transaction's issuer.

## 5. ID Token Signature Verification

The RP must verify the signature before trusting claims. Decoding a JWT's header/payload merely reads the data and does not prove the OP issued the token.

### 5.1. Verification Steps

1. Parse the JWT using a safe parser with size and format limits.
2. Verify the signing algorithm is on the allowlist configured for the issuer/client.
3. Read `kid` and select the appropriate key from the trusted JWKS.
4. Check key type, algorithm, `use`/`key_ops`, and required attributes.
5. Verify the signature using a vetted JWT/OIDC library.
6. If no matching key is found, perform a bounded JWKS refresh and re-verify.
7. If the signature is invalid or no trusted key is found, reject the token.

Never implement signature algorithms by hand. Never skip verification when the JWKS endpoint fails. Never accept the `none` algorithm or algorithms outside the allowlist.

### 5.2. Algorithm Allowlist

The RP should configure accepted signing algorithms based on metadata, library capabilities, and organizational policy. Never let the token dictate the algorithm. Verify compatibility between `alg` in the header and the JWK key type/attributes.

For example, never use an RSA public key as an HMAC secret due to confusion between asymmetric and symmetric algorithms. Disallow unsupported or organizationally deprecated algorithms.

### 5.3. Key Selection via `kid`

`kid` is a hint for selecting a key from the JWKS, not proof that the key is trustworthy. The RP must look up `kid` in the configured issuer's JWKS and verify key metadata. If multiple keys share a `kid` or a key lacks clear usage metadata, do not pick one arbitrarily.

If a token omits `kid` and the JWKS has multiple candidate keys, behavior must follow the configured profile/library; never brute-force all keys without limits. Explicit configuration avoids ambiguity and reduces DoS risk.

## 6. Checking Required ID Token Claims

Once the signature is valid, the RP proceeds to validate claims per OIDC Core and transaction context.

| Claim | What to Check | Meaning |
| --- | --- | --- |
| **iss** | Matches configured issuer exactly | Token comes from the trusted OP |
| **sub** | Present, valid subject identifier per profile | Subject key within the issuer's scope |
| **aud** | Contains the RP's client ID | Token is intended for this client |
| **exp** | Current time is before expiration, with small bounded clock skew per policy | Token has not expired |
| **iat** | Issued-at timestamp is reasonable per policy | Detects anomalous/stale tokens |
| **nonce** | Matches stored `nonce` if RP sent one | Binds ID token to authentication transaction |
| **azp** | Checked when multi-valued audience exists and per OIDC requirements | Identifies authorized party |
| **auth_time** | Checked when `max_age`/recent authentication is requested | Time user actually authenticated |
| **acr/amr** | Interpreted per agreement with OP | Authentication context/method |

### 6.1. Issuer

Compare `iss` for exact equality, including scheme, host, path, and trailing slash if defined by the issuer. Never compare domains only or use substring matching. For example, tenant A's issuer must never be treated as tenant B's issuer merely because they share a hostname.

### 6.2. Subject

`sub` is a stable identifier within the issuer's scope. The RP should use the **`iss + sub`** pair as the OIDC linking key rather than email or display name. Subjects may be pairwise; never assume the same person always receives the same `sub` across all clients/sectors.

Never use `sub` from a token before full token verification. Never let the client supply its own `sub` in a request body to overwrite the verified identity.

### 6.3. Audience

`aud` can be a string or an array. The RP must verify its own client ID is in the audience. If the token has multiple audiences, enforce `azp` checks per OIDC and policy. Never accept a token simply because the audience contains another API or application.

### 6.4. Authorized Party

When `aud` contains multiple values, `azp` may identify the authorized client. If `azp` is present, verify it matches the RP's client ID per OIDC rules. Reject if `azp` is missing where required by protocol.

### 6.5. Timestamps

`exp` must remain valid. `iat` must be reasonable; tokens with `iat` in the future beyond clock skew or abnormally old should be rejected per policy. If the RP sent `max_age`, verify `auth_time` and confirm the most recent authentication satisfies the requirement.

Allow a small clock skew to accommodate clock differences, without overly extending token validity. Systems must synchronize clocks via NTP and monitor clock drift.

## 7. Nonce and Binding the Authorization Transaction

`nonce` is a value generated by the RP in the authorization request and stored with the transaction. Upon receiving the ID token, the RP compares `nonce` in the token with the stored value. If they mismatch, the token does not belong to the transaction being processed and must be rejected.

### 7.1. Nonce Lifecycle

- Generate `nonce` randomly using a CSPRNG;
- Bind to the browser session/login transaction, issuer, and client;
- Never let the client pick an untracked `nonce` not stored by the server;
- Include `nonce` in the authorization request;
- Verify the `nonce` claim in the ID token;
- Consume the transaction once and clear `nonce` after processing;
- Expire the transaction if the callback does not arrive within the allowed window.

`nonce` does not replace `state`. `state` protects the callback and correlates the browser transaction; `nonce` binds the ID token to the authentication request. Both should be used for their intended purposes.

### 7.2. State and PKCE

The RP must verify the returned `state` matches the created transaction, is unused, and binds to the appropriate browser context. PKCE binds the authorization code to the code verifier. These checks mitigate login CSRF, code interception, and transaction mix-up.

Never accept a callback simply because `code` is present. Never exchange the code at the token endpoint if `state`/transaction is invalid. Never use a fixed `state` across all logins.

### 7.3. Token Substitution and Replay

An attacker may attempt to inject an ID token from another login into the current callback. Checking `state`, `nonce`, issuer, audience, expiration, and transaction binding ensures out-of-context tokens are rejected. Authorization codes must be single-use and short-lived; completed transactions must never be reused.

## 8. Validating Optional Claims and Authentication Context

Not every optional claim needs checking in every application. The RP must define which claims policy requires and avoid interpreting claims outside the contract.

### 8.1. `auth_time` and `max_age`

If the RP requests recent authentication via `max_age`, the OP should supply `auth_time`. The RP checks that elapsed time since `auth_time` does not exceed `max_age` under its clock policy. Never substitute `iat` for `auth_time`: `iat` is when the token was issued, not necessarily when the user entered credentials or completed MFA.

### 8.2. `acr` and `amr`

`acr` indicates the authentication context class per agreement; `amr` describes the authentication methods used. Values are meaningful only when the RP understands the mapping and trusts the issuing OP. Never assume an `amr` string containing `"mfa"` equates to phishing-resistant MFA or achieves a specific assurance level.

For sensitive actions, the RP may request a specific `acr` or step-up. After receiving the token, the RP must verify the actual outcome; sending `acr_values` does not by itself prove the OP met it.

### 8.3. `at_hash` and `c_hash`

In certain response types/flows where an ID token accompanies an access token or authorization code over the front channel, OIDC defines `at_hash`/`c_hash` to bind those values to the ID token. Validate them when required by the flow and response type, using the hash algorithm matching the signing algorithm and OIDC rules. Never skip these claims when the active profile requires checking them.

### 8.4. Profile Claims

Claims such as `name`, `email`, `picture`, `locale`, or `preferred_username` are profile attributes. They are not durable identity keys and should not automatically become roles/permissions. If using `email`, check `email_verified` per policy and understand that emails can change or be reassigned.

## 9. Verifying Access Tokens at the Resource Server

The RP verifies ID tokens for login; the **resource server** verifies access tokens to decide whether an API request may proceed. The same JWT library can be used, but the validation profile must match the token type and audience.

### 9.1. JWT Access Tokens

If the authorization server issues JWT access tokens under an agreed profile, the resource server must verify:

1. Signature using trusted keys of the issuer;
2. Algorithm and key type on the allowlist;
3. Issuer matching the configured authorization server;
4. Audience intended for this API/resource server;
5. Valid `exp` and `nbf`, with bounded clock skew;
6. Proper token type/profile (for example, an access-token profile requiring an appropriate `typ`);
7. Scope/permissions and client/subject claims per contract;
8. Status/revocation or sender constraint if required by architecture.

Never accept an ID token merely because the issuer and signature are valid; audience and token purpose must match the API.

### 9.2. Opaque Access Tokens

If the access token is opaque, the resource server typically uses an introspection endpoint or verification mechanism provided by the authorization server. Verify:

- the introspection response comes from a trusted endpoint over TLS with proper client authentication;
- the token is active;
- issuer/client/subject/audience/scope and expiration align with policy;
- introspection results are cached with a TTL consistent with revocation requirements;
- raw tokens are never logged.

Never try to decode an opaque token or infer claims from it. Never assume all authorization servers share the same introspection structure.

### 9.3. API Audience

An access token intended for API A must not be accepted by API B simply because the same issuer signed it. The resource server must validate the exact audience per configuration. This prevents token substitution across APIs or microservices.

### 9.4. Scope Does Not Replace Authorization

Scopes represent permissions/delegation expressed by the token under contract. The API must still check tenant, resource ownership, account status, and business policies. A broad scope must never bypass per-resource permission checks.

## 10. UserInfo Endpoint and Subject Consistency

The UserInfo endpoint returns attributes about the user when the client presents a valid access token. The RP must call UserInfo with an appropriate access token and verify the response per TLS/protocol.

**The `sub` claim in UserInfo must match `sub` in the verified ID token.** If they mismatch, the RP must reject the UserInfo data and investigate. Never use email as a substitute for matching the subject.

UserInfo may return additional email, name, groups, or profile claims depending on scope and consent. The RP requests and stores only necessary attributes. Do not trust roles/groups unless they belong to a verified authorization contract.

## 11. JWKS Caching and Signing-Key Rotation

The OP publishes public keys via the JWKS endpoint. The RP needs caching to avoid calling the endpoint on every token, while still supporting updates when keys change.

### 11.1. Managing JWKS

- Obtain `jwks_uri` from verified discovery metadata;
- Fetch over HTTPS and verify the TLS hostname;
- Validate JWKS format and limit size and key count;
- Accept only compatible key types/`use`/`alg`;
- Cache per policy and HTTP cache metadata where appropriate;
- Never refetch JWKS endlessly upon receiving tokens with random `kid` values;
- Refresh on unknown `kid` with rate limiting and request-storm protection.

### 11.2. Handling Unknown `kid`

A token with a `kid` absent from the cache may signal that the IdP just rotated keys, or it could be a crafted request trying to force continuous JWKS fetches.

Reasonable procedure:

1. Check that the token header has valid format and bounded size;
2. If `kid` is missing, perform at most one JWKS refresh for the issuer within a controlled window;
3. Look up the key again after refresh;
4. If no matching key is still found, reject the token;
5. Rate-limit and log unknown-`kid` events to detect abuse.

Never skip signature verification when `kid` is not found. Never fetch key URLs from the token header.

### 11.3. Rotation Overlap

The IdP may publish a new key before signing tokens with it and retain the old key during an overlap window so older tokens can still verify. The RP should refresh JWKS and retain caches per policy, while maintaining a procedure for key compromise. Never hardcode a single static public key with no update mechanism.

If a signing key is compromised, waiting for tokens to expire may be insufficient. Update trust, remove the compromised key, revoke affected sessions/tokens, and assess potentially forged tokens that may have been used.

## 12. Validation in Multi-Tenant and Multi-IdP Environments

An RP may serve multiple organizations, each with its own issuer. Issuer selection must rely on a verified trust registry, never on unverified claims.

### 12.1. Trust Registry

Each tenant/IdP configuration should bind:

- tenant or organization ID;
- exact issuer URL;
- client ID and redirect URI;
- discovery metadata / JWKS trust source;
- accepted signing algorithms;
- subject mapping and account-linking policy;
- authentication assurance mapping;
- active/suspended status and change history.

### 12.2. Do Not Merge Accounts by Email

The OIDC identity-linking key is normally the `issuer + sub` pair. Emails can change, collide across tenants, or be reassigned to another person. Even when `email_verified` is `true`, the RP still needs an explicit account-linking policy and re-authentication when a user wants to connect a new IdP.

### 12.3. Tenant Isolation

A token from tenant/issuer A does not automatically grant access to tenant B. After authentication, the RP maps the subject to an account and checks current membership/role for the resource. Never rely solely on a tenant ID from a query string or request body.

## 13. Sessions, Logout, and Revocation After OIDC Validation

Once the ID token is valid, the RP typically creates its own session. The session may outlive the ID token per policy, yet requires expiration, revocation, account-state checks, and step-up.

### 13.1. An ID Token Is Not a Logout Token

An ID token does not convey logout notifications. If the RP supports OIDC RP-Initiated Logout or Back-Channel Logout, it must verify logout requests/tokens per the corresponding profile. Logout tokens have distinct claims and rules; never process them as login ID tokens.

### 13.2. Token Revocation

Refresh tokens can be revoked at the authorization server. Self-contained JWT access tokens may remain valid until `exp` unless the API checks state or a denylist. The RP/API must define revocation windows clearly and never claim instant logout if the architecture does not enforce it.

### 13.3. Account State

A valid token does not guarantee an account is still active. After verifying the token, the application must verify account status, tenant membership, and current policies before issuing a session or permitting sensitive actions.

## 14. Common Validation Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Only decoding JWT | Trusts forged or modified tokens | Verify signature using trusted keys |
| Accepting `alg` chosen by token | Algorithm confusion or `none` | Algorithm allowlist per issuer/client |
| Trusting issuer from unverified token | Issuer mix-up and wrong key lookup | Issuer registry / transaction binding |
| Skipping audience check | Accepts tokens from other clients/APIs | Check `aud` and `azp` per profile |
| Skipping `nonce` | ID token from another transaction bound to callback | Store and match `nonce` per transaction |
| Skipping `state` check | Login CSRF / callback injection | Random, transaction-bound, one-time `state` |
| Using ID token to call APIs | Confuses token purpose and audience | Resource server accepts only appropriate access tokens |
| Accepting access token as ID token | Creates session from wrong-purpose token | Separate validation profiles |
| Trusting email as account key | Wrong account linking or takeover | `issuer + sub` and authenticated linking |
| Fetching arbitrary `jku`/`x5u` | SSRF / key substitution | Use only configured JWKS |
| Continuous JWKS refresh on unknown `kid` | DoS on JWKS endpoint | Cache, rate limiting, and single-flight refresh |
| Skipping UserInfo `sub` check | Attaches another subject's profile | Match `sub` against ID token |
| Trusting `acr`/`amr` without contract | Misjudges MFA assurance | Explicit mapping with OP and policy |
| Overly wide clock skew | Old tokens accepted too long | Sync clocks, small skew |
| Logout only clears cookies | Old sessions/tokens remain usable | Server-side session/token revocation |

## 15. End-to-End Example: Multi-Tenant Learning Platform

A learning platform lets instructors sign in using their university's IdP. The RP uses OIDC Authorization Code + PKCE. The grading API accepts only access tokens issued specifically for that resource server.

### 15.1. Login

1. The instructor selects University A; the RP queries the trust registry for the approved issuer and client configuration.
2. The RP generates `state`, `nonce`, and a PKCE verifier, storing an expiring transaction.
3. The browser is redirected to issuer A's authorization endpoint.
4. The IdP authenticates password/passkey and MFA per policy.
5. The IdP returns an authorization code to the registered redirect URI.
6. The RP verifies `state` and exchanges the code with the PKCE verifier at the token endpoint.
7. The RP fetches keys from issuer A's JWKS and verifies the ID token signature.
8. The RP checks `iss`, `sub`, `aud`, `azp` when applicable, `exp`, `iat`, `nonce`, and authentication context.
9. The RP maps `issuer + sub` to an account, confirms University A membership, and creates a session.

### 15.2. Calling the Grading API

The browser/app sends the access token to the API. The API validates the token per the agreed profile, checking issuer, audience, expiry, scope, and status. Next, the API checks whether the instructor is authorized to view/edit grades for that specific class. The ID token is never used in place of the access token.

### 15.3. Signing Key Just Rotated

The RP receives an ID token with a new `kid`. If the JWKS cache lacks that key, the RP performs one bounded JWKS refresh. If the new key is published and compatible, the signature is verified; if no trusted key is found, login is rejected and the event is logged. The RP never bypasses signature verification to keep login working.

### 15.4. User Switches Tenants

The instructor signs in to University B. The RP selects issuer B from the trust registry and verifies the token against issuer B. Even if the email matches the University A account, the RP does not automatically merge the two identities; account linking requires a separate authentication and confirmation workflow.

## 16. Reference Validation Pseudocode

### 16.1. ID Token

~~~text
validate_id_token(id_token, transaction, provider_config):
    require transaction exists and is not consumed
    require transaction.issuer == provider_config.issuer

    header = parse_jwt_header_with_size_limits(id_token)
    require header.alg in provider_config.allowed_id_token_algorithms
    key = find_key_in_trusted_jwks(provider_config.jwks, header.kid)
    if key is missing:
        refresh_jwks_once_with_rate_limit(provider_config)
        key = find_key_in_trusted_jwks(provider_config.jwks, header.kid)
    require key is suitable for header.alg
    verify_jwt_signature(id_token, key)

    claims = parse_verified_claims(id_token)
    require claims.iss == provider_config.issuer
    require claims.sub is present and valid
    require provider_config.client_id in claims.aud
    validate_azp_if_required(claims, provider_config.client_id)
    require claims.exp is valid with bounded_clock_skew
    validate_iat_policy(claims.iat)
    validate_nonce_if_sent(claims.nonce, transaction.nonce)
    validate_auth_time_if_max_age_requested(claims, transaction)

    atomically_consume_transaction(transaction.id)
    return verified_identity(issuer=claims.iss, subject=claims.sub)
~~~

This pseudocode explains responsibilities, not ready-to-use library code. Vetted OIDC libraries typically handle additional flow-specific rules, response types, encryption, and hash claims.

### 16.2. Access Token at the Resource Server

~~~text
validate_access_token(token, api_config):
    if token_profile_is_opaque(api_config):
        result = introspect_over_authenticated_tls(token)
        require result.active == true
        claims = validated_introspection_result(result)
    else:
        claims = verify_jwt_using_trusted_issuer_keys(token)
        require claims.iss == api_config.issuer
        require api_config.audience in claims.aud
        require claims.exp is valid
        require claims.nbf is valid if present
        require token_type_matches_access_token_profile(token)

    require required_scope in claims.scope
    require principal_is_active(claims.subject)
    authorize_subject_for_resource(claims.subject, request.resource)
~~~

The resource server must use the agreed access token profile, such as the JWT access token profile if issued by the OP. Never mechanically apply ID token claim checks to access tokens or vice versa.

## 17. Testing OIDC Validation

Test in a staging RP/OP environment using dedicated test issuers, clients, and keys. Never use production tokens in fixtures.

| Category | Scenario | Expected Result |
| --- | --- | --- |
| Signature | ID token has valid signature from trusted JWKS | Proceeds to claim checks |
| Tampering | Modified payload or signature | Reject |
| Algorithm | `alg=none` or algorithm outside allowlist | Reject |
| Key type | JWK incompatible with `alg` | Reject |
| Unknown `kid` | `kid` absent from JWKS after bounded refresh | Reject and log event |
| Issuer | Wrong `iss` or another tenant's issuer | Reject |
| Audience | `aud` lacks RP's client ID | Reject |
| Multiple audiences | Multi-valued `aud`, wrong or missing `azp` when required | Reject |
| Subject | Missing or invalid `sub` | Reject |
| Expiry | `exp` in the past or `nbf` in the future | Reject per clock policy |
| Clock skew | `iat`/`auth_time` exceeds threshold | Reject per policy |
| Nonce | Missing/wrong `nonce` when RP sent one | Reject |
| State | Callback has wrong or already-consumed `state` | Reject |
| PKCE | Wrong code verifier | Token endpoint rejects |
| Replay | Reusing authorization code/transaction | Reject |
| UserInfo | `sub` does not match ID token | Reject profile response |
| Access token | Token audience intended for another API | Resource server rejects |
| Token type | ID token sent to API | Reject |
| Opaque token | Introspection inactive or wrong issuer/audience | Reject |
| JWKS rotation | New key published alongside overlapping old key | Verifies properly during transition |
| JWKS outage | Endpoint unreachable and cache lacks matching key | Fail closed for unverifiable tokens |
| Tenant | Valid subject lacking tenant membership | Authentication may succeed; authorization DENY |
| Logging | Debug/error reporting enabled | No raw tokens, codes, cookies, or secrets logged |

### 17.1. Security Invariants to Verify

- Never create a session from a merely decoded JWT;
- Trust only configured issuers and exact transactions;
- ID tokens must be intended for the exact client;
- Access tokens must be intended for the exact resource server;
- `nonce`/`state`/PKCE are verified for their respective purposes and transactions;
- Unknown `kid` never causes the verifier to skip signatures or fetch arbitrary URLs;
- UserInfo subject matches ID token subject;
- Authentication does not by itself grant tenant/resource permissions;
- Tokens, authorization codes, and session credentials never appear in logs.

## 18. Production Checklist

1. **Issuer trust:** Is the issuer pre-registered, HTTPS, and exactly matching discovery issuer?
2. **Client registration:** Are client ID, redirect URI, token endpoint authentication, and PKCE properly configured?
3. **Transaction:** Are `state`, `nonce`, PKCE verifier, and request context randomly generated, stored securely, expiring, and single-use?
4. **Signature:** Are JWTs verified using a standard library, algorithm allowlist, and the trusted issuer's JWKS?
5. **Key selection:** Are `kid`, `kty`, `use`, `key_ops`, and `alg` verified; does unknown `kid` perform bounded refresh?
6. **ID token claims:** Are `iss`, `sub`, `aud`, `azp`, `exp`, `iat`, `nonce`, and `auth_time` checked where applicable?
7. **Flow-specific claims:** Are `at_hash`/`c_hash` and response-type conditions handled per flow?
8. **Access token:** Does the resource server distinguish JWT/opaque, verifying audience, scope, expiry, and token profile?
9. **UserInfo:** Does `sub` match the ID token; are only needed profile claims fetched?
10. **Identity mapping:** Is `issuer + sub` used, with no automatic merging by email?
11. **Authorization:** Are membership, tenant, resource, and account status checked separately?
12. **Session/logout:** Does the RP session have expiry/revocation; do logout and token revocation have clear semantics?
13. **Key lifecycle:** Do JWKS caching, rotation, compromise response, and metadata changes have owners?
14. **Resilience:** Are clock sync, JWKS outages, introspection outages, and rate limits governed by policy?
15. **Privacy:** Are tokens, codes, assertions, cookies, and sensitive profiles excluded from excessive logging?
16. **Testing:** Are tampering, wrong issuer/audience, replay, `nonce`/`state`, unknown `kid`, and tenant isolation tested?

## 19. Case Study Exercise

A web application uses OIDC. The callback receives an ID token, decodes the payload, reads the email, and establishes a session. The development team checks `exp` but skips verifying signature, issuer, audience, and `nonce`. The grading API accepts the same ID token as a bearer credential. When the IdP rotates keys, the application fetches the `jku` URL from the JWT header to obtain public keys. Users sharing the same email across two universities are automatically merged into one account.

**Tasks:**

1. Identify at least **eight flaws** in token validation, key trust, token purpose, and identity mapping.
2. Redesign ID token validation with issuer, audience, signature, `nonce`, and transaction binding.
3. Propose how the resource server validates access tokens with the right audience.
4. Design JWKS caching and unknown-`kid` refreshes that prevent request storms.
5. Propose account linking for users sharing the same email across two tenants.
6. Write tests proving forged tokens, another API's tokens, and ID tokens cannot grant access to the grading API.

**Reference hints:** Decoding is not verification; JWKS must come from the configured issuer; ID tokens are for the RP; access tokens are for the API; verify issuer/audience/`nonce`/`state`/PKCE; use `issuer + sub`; tenant authorization is a separate step.

## 20. Key Takeaways

- **OIDC validation** verifies authentication results against a trusted issuer, client, and transaction; decoding a JWT is not verification.
- **ID tokens** are for the RP; **access tokens** are for resource servers; **refresh tokens** are for the token endpoint. Never use them interchangeably.
- ID tokens must be verified for signature, algorithm, `iss`, `sub`, `aud`, `azp` when applicable, `exp`, `iat`, `nonce`, and `auth_time` when policy requires.
- JWKS must be retrieved from the configured issuer. `kid` only helps select a key; unknown `kid` requires bounded refresh and must never cause the verifier to bypass signature checks.
- `state`, `nonce`, and PKCE protect different parts of the authorization transaction; they must be verified against the right transaction and consumed once.
- UserInfo `sub` must match ID token `sub`. Identity linking relies on `issuer + subject`, never automatic merging by email.
- Resource servers verify access tokens intended for the API itself; successful authentication must still pass authorization based on tenant, resource, and current state.
- RP sessions, token expiration, logout, and revocation have independent lifecycles; clearly define how revocation works.

OIDC is secure when the RP verifies **who issued the token, which client the token is for, which transaction the token belongs to, which keys are trusted, and how the subject is mapped**. Resource servers continue validating access tokens and permissions on their resources, ensuring federated login never becomes a shortcut bypassing security boundaries.
