# Token Type and Usage Validation

In OAuth 2.0/OpenID Connect (OIDC) systems, a string with a valid signature **is not enough to be accepted at just any endpoint**. The system must also verify **what kind of token it is, what purpose it was issued for, who is allowed to receive it, and whether it is being used according to protocol**. For instance, an **ID token** may be signed with the exact same key system as an access token, yet **must not be used as an access token to call APIs**. A refresh token may still be valid at the Authorization Server (AS), yet **is not a credential for calling a Resource Server**.

This lesson belongs to the **Token validation** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, focusing on **"Token type and usage validation."** It connects the trust model and token lifecycles: JWTs, opaque tokens, access tokens, refresh tokens, issuance and claims validation, scope, audience, OAuth 2.0/OIDC, storage, revocation, and preventing stolen or replayed tokens.

**Core principle:** before accepting a credential, the receiving component must be able to answer **"Am I the intended recipient, is this the exact token type I expect, and is the current request using it in an allowed manner?"** Only when those conditions and cryptographic/status checks succeed together does the system evaluate business permissions.

## 1. "Token type" and "usage" have more than one meaning

In OAuth/JOSE specifications and APIs, the phrase *token type* can refer to several layers of information. Keep them distinct to avoid confusion:

| Concept | Example | Question to answer |
|---|---|---|
| **Purpose/artifact kind** | Access token, refresh token, ID token, authorization code, client assertion, DPoP proof | What is this token/artifact **permitted to do**? |
| **OAuth `token_type` in token response** | `"token_type": "Bearer"` or `"DPoP"` | By **which mechanism** must the client present the access token? |
| **Token format** | JWS-signed JWT, JWE-encrypted JWT, opaque string | By **which technique** does the recipient verify it? |
| **JOSE protected header `typ`** | `"at+jwt"`, `"JWT"`, `"dpop+jwt"` | What object type does the JWT profile **self-declare**? |
| **Usage-binding claims/metadata** | `iss`, `aud`, `scope`, `client_id`, `cnf`, `exp` | Which **issuer, audience, permissions, timeframe, and subject** is the token bound to? |
| **Usage location/protocol** | `Authorization: Bearer`, token endpoint `grant_type=refresh_token`, OIDC client validation | **Which endpoint** is authorized to accept this artifact? |

Three easily confused examples:

- `token_type: Bearer` in an OAuth token response **does not state** whether the access token is a JWT or opaque. It describes how to present the bearer token.
- `typ: at+jwt` in a JWS header indicates a **JWT access token under the appropriate profile**; it does not mean the client sends OAuth `token_type=at+jwt`.
- `grant_type=refresh_token` is a **grant type** sent to the token endpoint, **not** a JOSE `typ` and not the format of the refresh token.

**All layers relevant to the receiving point must be checked together**, rather than matching a single field named `type` and accepting everything.

## 2. Map of artifacts and where they belong

| Artifact | Issuer/creator | Proper recipient | Primary usage | Misuse to block |
|---|---|---|---|---|
| **Access token** | Authorization Server | Resource Server with matching audience | Client presents via granted scheme (Bearer or sender-constrained) | Using API A's token at API B; substituting an ID token |
| **Refresh token** | Authorization Server | AS token endpoint | Client requests new access tokens under an active grant | Sending to business APIs; using from another client |
| **ID token (OIDC)** | OpenID Provider | OIDC Client/Relying Party | Client verifies user authentication event | API treating ID token as access token |
| **Authorization code** | AS | Token endpoint via client | Single-use exchange bound to client/redirect/PKCE | Calling API directly with code or exchanging multiple times |
| **Client assertion JWT** | Confidential client | AS token endpoint | Authenticates client, e.g., `private_key_jwt` | API accepting assertion as access token |
| **DPoP proof JWT** | Holder of DPoP key | AS/RS for a specific request | Proves key possession bound to request and token | Using standalone proof as an access token |
| **AS/application session cookie** | Session-managing server | Corresponding session domain/server | Maintains session per policy | Treating session cookie as an API bearer access token |

**Not every row in the table is a "token" under the same specification.** Authorization codes and cookies are protocol/session artifacts; the table compares *usage*, not claiming they share JWT structure.

**Note:** the same access token may be sent across multiple valid requests to the **designated API**, whereas authorization codes are typically single-use, refresh tokens follow rotation rules, and DPoP proofs have dedicated replay protections. Never infer one artifact's lifecycle from another.

## 3. Trust model: every party validates tokens according to its purpose

~~~mermaid
flowchart LR
    U["User / Resource owner"]
    C["Client / Relying Party"]
    AS["Authorization Server / OpenID Provider"]
    RS["Resource Server: Orders API"]
    DB[("Orders + ACL / tenant policy")]

    U -->|"Authentication / consent when needed"| AS
    C -->|"Authorization request + code exchange"| AS
    AS -->|"Access token for Orders API"| C
    AS -->|"ID token for client when OIDC"| C
    AS -->|"Refresh token if permitted"| C
    C -->|"Access token with proper usage"| RS
    C -->|"Refresh token only to token endpoint"| AS
    RS -->|"Check claims, scope, and object permissions"| DB
~~~

Boundaries to keep separate:

1. **AS issuing or managing tokens:** responsible for checking grant, client, user/policy, token type, audience, scope, and expiry.
2. **OIDC Client verifying ID tokens:** verifies issuer, audience as client ID, signature, timestamps, `nonce` if sent, and related OIDC rules **before establishing an application session**.
3. **Resource Server verifying access tokens:** verifies issuer, right type/usage, API audience, timestamps, permissions, and applicable status **before returning data**.
4. **Token endpoint verifying refresh tokens:** checks grant type, client binding, status, rotation/replay, and scope; never issues new tokens just because a refresh token looks like a valid JWT.
5. **Sender-constrained requests:** the Resource Server must also verify proof of key possession if the access token is bound via DPoP/mTLS.

If a Resource Server accepts any JWT with a valid signature from the issuer, it skips **intended usage** and enables *token confusion* or *cross-JWT confusion*.

## 4. A "token acceptance policy" is needed for each receiving point

An explicit token acceptance policy should specify:

| Attribute | Example at Orders API | Why it matters |
|---|---|---|
| **Acceptance channel** | `Authorization` header under supported Bearer/DPoP scheme | Prevents credentials arriving through unexpected paths |
| **Trusted issuer** | `https://auth.example.test` | Blocks tokens from other issuers |
| **Token purpose** | **Access token**, no ID/refresh/client assertions | Prevents token confusion |
| **JOSE/profile** | RFC 9068 JWT access token with `typ=at+jwt`, or configured opaque introspection | Governs parsing and verification |
| **Audience** | `https://orders-api.example.test` | Rejects tokens intended for Billing API or login client |
| **Algorithms/keys** | Allowlisted algorithms and configured issuer JWKS | Prevents untrusted headers choosing arbitrary sources/algorithms |
| **Timestamps** | `exp`, `nbf`, clock skew policy | Rejects expired or not-yet-valid tokens |
| **Permissions** | Scope `orders:read` or `orders:write` per endpoint | A valid token can still lack permissions |
| **Object permissions** | ACL/tenant/order owner | Scope never replaces record-level authorization |
| **Status/binding** | Revocation when needed; DPoP/mTLS proof if `cnf` requires | Prevents replay or abuse of revoked tokens |

An organization can accept multiple issuers or formats, provided it configures **dedicated policies per issuer/audience/profile**, avoiding "try every decoder until one succeeds" without knowing which trust domain the token belongs to.

### Difference between parse, validate, and authorize

~~~text
parse      -> Recognize structure; no trust yet
validate   -> Verify signature/status, issuer, audience, purpose,
              timestamps, and protocol constraints
authorize  -> Check scope, client/user, ACL, tenant, and specific object
~~~

**Base64url decoding is not validation.** A JWS JWT has a readable payload without needing a key, yet claims are trustworthy **only after** verification and applying the right profile.

## 5. JWT header `typ`: `"at+jwt"` is not every JWT

A JOSE header can carry `typ` to declare the object type. Under **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens**, JWT access tokens issued under this profile must carry an appropriate `typ` protected header such as `at+jwt` (or the `application/at+jwt` media-type form per profile).

Illustrative access token header:

~~~json
{
  "alg": "RS256",
  "typ": "at+jwt",
  "kid": "as-signing-key-2026-11"
}
~~~

Illustrative payload:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": "https://orders-api.example.test",
  "client_id": "orders-web",
  "scope": "orders:read",
  "iat": 1800000000,
  "nbf": 1800000000,
  "exp": 1800000600,
  "jti": "access-2026-1001"
}
~~~

These two blocks are **study JSON headers and payloads**, not a signed token. Timestamps are illustrative Unix seconds.

**A Resource Server enforcing RFC 9068** must perform **explicit typing**: accept only the header type specified for JWT access tokens, while validating issuer, audience, signature, timestamps, and mandatory claims. If a token has generic `typ: JWT` or lacks `typ`, do not assume it satisfies RFC 9068.

### Is the `typ` header "truth" right upon decoding?

No. Before signature and configuration are verified, both protected header and payload are **data supplied by the token sender**. `typ` helps the parser pick a **configured verification policy**, but **never authenticates the issuer by itself**. Allowing arbitrary algorithms or JWKS URLs from headers lets an attacker bypass verification even with `typ=at+jwt`.

### What if the system uses JWT access tokens not following RFC 9068?

Not every AS issues RFC 9068 JWT access tokens. Legacy systems may use `typ: JWT` or omit `typ`. In that case, an **explicitly configured token contract** is needed, with strong boundaries via issuer, audience, keys, mandatory claims, and target recipient; isolating keys/profiles or migrating gradually to explicit typing may be necessary.

**Do not "fix" this by disabling type checks system-wide.** If API A enforces the new policy while API B is legacy, scope exceptions narrowly to the specific issuer/API and test against ID-token confusion. New systems should prefer token types with explicit purpose indicators.

## 6. OAuth `token_type`: Bearer vs. DPoP defines how access tokens are presented

An OAuth token response may look like:

~~~json
{
  "access_token": "<ACCESS_TOKEN>",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
~~~

Here `token_type=Bearer` defines the **presentation mechanism** for the access token: the client sends the token value per RFC 6750, typically via header:

~~~http
GET /orders/123 HTTP/1.1
Host: orders-api.example.test
Authorization: Bearer <ACCESS_TOKEN>
~~~

When sender-constrained DPoP is supported, the response may use:

~~~json
{
  "access_token": "<DPOP_BOUND_ACCESS_TOKEN>",
  "token_type": "DPoP",
  "expires_in": 600,
  "scope": "orders:read"
}
~~~

The client must present the token under the corresponding DPoP scheme, including a valid proof. Neither Bearer nor DPoP **tells whether the underlying token is JWT or opaque**. Conversely, a JWT with `typ: at+jwt` does not prove it is presented as Bearer rather than DPoP; AS/RS must agree on and verify the binding.

**Do not confuse:**

- `token_type` in a token response: *how the access token is presented*.
- `typ` in a JOSE protected header: *JWT object type* per profile.
- `token_type_hint` in introspection/revocation: *a hint for the AS to locate the token*, not proof of permissions/token type.
- `grant_type`: *how the client requests a token*, not its usage at an API.

## 7. APIs must verify JWT access tokens for the right purpose

A Resource Server verifying signed JWTs (JWS) must use a maintained verification library and a verification policy **dedicated to access tokens**.

Recommended pipeline:

1. **Receive token via supported path:** extract from `Authorization` under configured scheme, enforce size limits, and reject conflicting credentials.
2. **Select trusted profile from endpoint config:** know expected issuer, audience, JOSE algorithm allowlist, and token purpose; never let an attacker pick an uncontrolled verifier.
3. **Verify JOSE structure and token type:** if enforcing RFC 9068, `typ` header must be valid for JWT access tokens; never take an ID token with `typ=JWT` and "try anyway" as an access token.
4. **Verify cryptography:** JWS signature and registered keys from issuer; validate `alg`, `kid`, and JWKS source. Reject `alg=none`, key confusion, arbitrary `jku`/`x5u` URLs, and algorithm downgrades.
5. **Verify binding claims:** right `iss`, `aud` containing expected resource/API, valid `exp` and `nbf`, mandatory profile claims. Clock skew must be small and bounded.
6. **Verify purpose independently:** never accept JWT client assertions, ID tokens, DPoP proofs, or other JWTs in place of access tokens, even from the same issuer and algorithm.
7. **Verify status/binding:** revocation/denylist if needed; if DPoP/mTLS-bound, require proof of key possession on the request.
8. **Verify scope and object permissions:** a token with `orders:read` does not necessarily allow reading someone else's order; check ACL/tenant and business policy.
9. **Fail closed:** on error, return an appropriate response and never read user ID or role from an unverified payload.

### Claim verification matrix

| Field | Meaning | Must reject when |
|---|---|---|
| `iss` | Token issuer | Does not match configured/trusted issuer |
| `aud` | Intended Resource Server | Token is for another API or client |
| `exp` | Expiration deadline | Already expired per trusted clock |
| `nbf` | Effective start time if present | Not yet valid |
| `iat` | Issuance time | Anomalous/invalid per policy and profile |
| `scope` | Granted permission scope | Lacks scope required by endpoint |
| `client_id` | Client issued the token per profile | Client restricted by policy or token not bound to right client when required |
| `sub` | Subject per issuer profile | Subject unauthorized for object; never assume it is an email |
| `cnf` | Bound key proof when sender-constrained | Request fails to prove possession of matching key |

Revocation status may **not** appear immediately inside a signed JWT. If user permissions are removed or a grant is revoked, the API needs a supplementary mechanism (denylist/introspection/policy lookup/short-lived tokens) matching how urgently blocks must take effect.

## 8. ID tokens are for OIDC clients, not for calling APIs

In OIDC, an **ID token** informs the client of a user authentication event. It is normally signed as a JWT; however, `typ` in an ID token may be `JWT` or omitted depending on profile, so **never rely solely on a `typ` value to identify and accept an ID token**.

Illustrative ID token payload:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": "orders-web",
  "iat": 1800000000,
  "exp": 1800000600,
  "nonce": "oidc-nonce-example-15",
  "auth_time": 1800000000
}
~~~

Compare with the access token in section 5:

| Question | Access token for Orders API | OIDC ID token |
|---|---|---|
| **Intended recipient** | Resource Server / Orders API | Relying Party / `orders-web` |
| **Typical audience** | `https://orders-api.example.test` | Client ID `orders-web` |
| **Purpose** | Authorize API access | Convey user authentication info to client |
| **Typical checks** | Token profile, signature/status, `iss`, `aud`, `exp`, scope, object policy | Signature, `iss`, `aud` client ID, `exp`, `nonce` if sent, `azp`/`auth_time` when required |
| **Sent to business APIs?** | Yes, if matching audience and usage | **No**, unless a distinct protocol is explicitly defined; never treat as access token |
| **Sufficient to start session?** | Does not automatically prove login | Client can create session after OIDC checks succeed |

**An OIDC client must verify** trusted issuer signature, client's own audience, timestamps, `nonce` if used in the request, `azp` if applicable, and `auth_time` when recent authentication is required, alongside other profile and flow checks.

A **validly signed ID token** with `aud=orders-web` must still be **rejected by the Orders API** because the API is not its audience and the token is not a Resource Server access token.

### Dangerous scenario: same issuer, same signing key

An AS may use one key group to sign multiple JWT types. If an API checks only **valid signature against AS JWKS and existence of `sub`**, an ID token supplied in `Authorization: Bearer` can be mistakenly accepted.

Defenses:

- Explicit typing when profile supports it, e.g., `typ=at+jwt` with RFC 9068.
- **Separate audiences**: ID tokens target client ID; access tokens target API.
- **Distinct claims and validation rules** per token type.
- Separate keys/issuers/validation endpoints where architecturally feasible to prevent one JWT type substituting for another.
- Negative testing: a validly signed ID token still cannot call the API.

This is **cross-JWT confusion**: a valid signature is a necessary condition, **not sufficient to determine token usage**.

## 9. Refresh tokens are used only at the token endpoint

A **refresh token** represents the capability to request new access tokens under an existing grant. It is typically a **confidential opaque string**; even if a system chooses another format, it still never becomes an access token.

A client may send:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <AUTHENTICATED_CONFIDENTIAL_CLIENT>

grant_type=refresh_token&refresh_token=<REFRESH_TOKEN>&scope=orders%3Aread
~~~

The token endpoint must verify:

1. Was the refresh token issued by this AS and of the right **refresh token type**; is it unexpired, unrevoked, and unrotated?
2. Is the client the exact client issued the refresh token; has a confidential client authenticated via its registered method?
3. Is the refresh token/grant still authorized, matching tenant/resource/user context?
4. Is the requested scope within the granted scope (no privilege escalation)?
5. If using rotation/sender constraints, have token family, reuse detection, and key proofs been checked?
6. When issuing a new access token, are scope, audience, TTL, and current policies accurate?

**A business API must never accept a refresh token as an access token** simply because the string parses as a JWT or introspection returns some fields. Tokens used outside their intended purpose must be rejected.

### Reuse and replay

With refresh token rotation, `RT1` is exchanged for `RT2`; the AS invalidates `RT1`. If a subsequent request tries `RT1`, it can signal replay and the AS must react per policy (e.g., revoke the token family). Valid concurrent refresh requests must also be handled carefully to avoid false positives.

Client authentication via secret/private key **does not replace checking refresh-token-to-client binding**. An authenticated client A still must not use a refresh token issued to client B.

## 10. Authorization codes and client assertions are not access tokens

Several other artifacts may also resemble JWTs or random strings:

| Artifact | Mechanism and usage site | Do business APIs accept it? |
|---|---|---|
| **Authorization code** | Single-use at AS token endpoint bound to client, redirect URI, PKCE | No |
| **Client assertion JWT** | Confidential client signs assertion and sends to token endpoint for client auth | No |
| **JWT bearer authorization grant** (when RFC 7523 profile used) | Client sends assertion to AS under a configured grant; AS checks audience and specific claims | Not an API access token |
| **DPoP proof JWT** | Proves sender possesses key bound to request and token | Does not replace access token |
| **OIDC logout token** (with OpenID Connect Back-Channel Logout) | Notifies client endpoint of logout event per profile | No |

Example `private_key_jwt` client assertion might contain:

~~~json
{
  "iss": "orders-bff",
  "sub": "orders-bff",
  "aud": "https://auth.example.test/oauth2/token",
  "iat": 1800000000,
  "exp": 1800000060,
  "jti": "client-assertion-42"
}
~~~

This assertion **is intended for the AS**. The Resource Server must not treat it as an access token even with a valid signature, because the audience is the token endpoint and claims describe **client identity**, not an API access grant.

Likewise, the AS must not accept an **ID token** as a client assertion merely because both are signed JWTs, nor accept another client's authorization code simply because the request carries valid client credentials. Each type has its own **issuer, audience, client binding, lifetime, and replay-protection rules**.

## 11. Opaque tokens: never judge purpose by appearance

Opaque access tokens usually carry no claims the API can decode itself. The API must use **introspection or a trusted status-lookup mechanism** agreed upon between AS and Resource Server.

Example Resource Server introspection request:

~~~http
POST /introspect HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <RESOURCE_SERVER_AUTHENTICATION>

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

The AS may respond:

~~~json
{
  "active": true,
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "client_id": "orders-web",
  "aud": "https://orders-api.example.test",
  "scope": "orders:read",
  "token_type": "Bearer",
  "exp": 1800000600
}
~~~

**Important note on `token_type_hint`:** `access_token` in the introspection request is a **hint** helping the AS locate the token efficiently, not proof that the received string is actually an access token. The AS must inspect the token in its own store, and the API may trust **only results from an authenticated, contract-compliant introspection source**.

Similarly, `token_type: Bearer` in introspection reflects the bearer scheme, **not independent proof that the token has purpose "access token"**. Ensure the AS/introspection endpoint exposes data appropriately only to the authenticating Resource Server, and that the API cannot be tricked into accepting refresh tokens or other artifacts as access tokens.

### How to use introspection results

1. Call the endpoint over TLS, **authenticating the Resource Server** per AS rules.
2. Trust responses only from the configured AS; never let the client pick the introspection URL.
3. Reject if `active` is not `true` or mandatory info is missing.
4. Check issuer/resource/audience, scope, expiry, and token purpose per the AS/RS contract.
5. Check sender constraints if introspection returns token-bound metadata.
6. Check user/client permissions and data objects.
7. Bound caching by `exp` and revocation needs; caching can delay revocation enforcement.

**There is no rule saying "a three-segment Compact JWT is an access token while a dotless string is a refresh token."** Shape never guarantees purpose, especially when an AS uses multiple token formats or nested/JWE tokens.

## 12. DPoP and mTLS: token usage may require proof of key possession

A **sender-constrained** access token requires not only valid signing/verification, but also **the caller proving possession of the corresponding key**. This reduces abuse of a stolen token copy alone.

### DPoP

In OAuth 2.0 DPoP (RFC 9449), an access token can be issued with `token_type: DPoP`. A typical request:

~~~http
GET /orders/123 HTTP/1.1
Host: orders-api.example.test
Authorization: DPoP <DPOP_BOUND_ACCESS_TOKEN>
DPoP: <SIGNED_DPOP_PROOF_JWT>
~~~

The Resource Server must verify at least the appropriate constraints:

- Access token is valid, matching issuer, audience, scope, and time.
- Proof JWT has JOSE type `dpop+jwt`, valid signature with the properly specified public key; acceptable algorithm, never `none`.
- `htm` and `htu` in the proof match the HTTP method and target URI per DPoP normalization rules.
- `iat` falls within the accepted window; `jti` has not been replayed under anti-replay policy.
- `ath` in the proof binds to the **actual presented access token**, hashed per RFC 9449.
- JWK thumbprint of the proof key matches the binding in the token, typically `cnf.jkt`.
- `nonce` when required by AS/RS, along with additional profile checks.

Illustrative proof claims (payload only, **not a signed proof JWT**):

~~~json
{
  "htm": "GET",
  "htu": "https://orders-api.example.test/orders/123",
  "iat": 1800000010,
  "jti": "proof-request-cc1",
  "ath": "<BASE64URL_SHA256_OF_ACCESS_TOKEN>"
}
~~~

**Never accept a DPoP proof in place of an access token.** The proof proves key possession tied to the **request and access token**; it carries no `scope` or API grant replacing the access token. A DPoP proof is also **not client authentication** for a registered client identity.

### mTLS certificate-bound access tokens

Per RFC 8705, an AS can issue access tokens bound to a client certificate; token metadata may carry `cnf` with a certificate thumbprint such as `x5t#S256`. The Resource Server must compare the actual mTLS client certificate on the API request. Checking only the token signature while **ignoring certificate binding** defeats sender constraining.

**mTLS client authentication at the token endpoint** and **mTLS-bound access tokens at the API** are related yet independent: authenticating the client when obtaining a token does not automatically prove every subsequent API call via certificate.

## 13. JWE, nested JWTs, and format-specific validation

A JWT can be formatted as **JWS** (typically three Compact Serialization segments) or **JWE** (typically five segments). That specifies **how contents are protected**, not whether the token is an access or ID token.

With JWE, the encrypted payload cannot simply be Base64url-decoded into JSON claims. The Resource Server/Client must **decrypt with the right key, verify authenticated encryption, and then validate token purpose and claims**. If a JWE wraps a JWS (nested JWT), execute the profile's processing/verification steps in order rather than stopping at "decryption succeeded."

A system might encounter:

- JWS JWT access tokens: signature and claims verified by the API.
- JWE JWT access tokens: designated API or component decrypts/verifies per profile.
- Signed/encrypted OIDC ID tokens: handled solely by the designated OIDC client to confirm authentication.
- Opaque access tokens: API uses introspection.
- Opaque or internal-format refresh tokens: handled solely by the AS token endpoint.

**Never build heuristics guessing usage from dot counts, string lengths, Base64url characters, or the presence of `sub`.** Token purpose is a contract between issuer and recipient, enforced through profiles/metadata, audience, and security checks.

## 14. Java: separating verifiers by token purpose

In Java/Spring Security applications, configure **a dedicated access token verifier for the Resource Server**, **a dedicated ID token validator at the OIDC Client**, and **dedicated refresh token logic at the AS**. Never write a shared `decodeJwt()` returning claims to every endpoint.

The Java 17 pseudo-interface below shows how to **separate responsibilities**, not a real library API; real implementations must use tested JWT/OAuth libraries:

~~~java
import java.time.Instant;
import java.util.Set;

public final class TokenPurposeExample {
    private TokenPurposeExample() {}

    // Constructed ONLY after a trusted verifier checks
    // format/profile, signature or introspection, type,
    // issuer, audience, expiry, and sender constraint if any.
    public record VerifiedApiAccess(
            String issuer,
            Set<String> audiences,
            String subject,
            Set<String> scopes,
            Instant expiresAt
    ) {}

    public interface AccessTokenVerifier {
        VerifiedApiAccess verifyForOrdersApi(
                String rawAccessToken,
                String requestMethod,
                String requestUri,
                String dpopProofOrNull
        ) throws TokenValidationException;
    }

    public static class TokenValidationException
            extends Exception {
        public TokenValidationException(String message) {
            super(message);
        }
    }

    public interface OrderPolicy {
        boolean mayRead(String subject, String orderId);
    }

    public static int decideReadOrder(
            VerifiedApiAccess access,
            String orderId,
            OrderPolicy policy
    ) {
        // Defense-in-depth layer. The verifier must still
        // reject tokens with wrong type, issuer, audience, or time.
        if (!access.audiences().contains(
                "https://orders-api.example.test")) {
            return 401;
        }

        if (!access.expiresAt().isAfter(Instant.now())) {
            return 401;
        }

        if (!access.scopes().contains("orders:read")) {
            return 403;
        }

        return policy.mayRead(access.subject(), orderId) ? 200 : 403;
    }
}
~~~

**Security limitations of this example:**

- `VerifiedApiAccess` represents **verified** data, not Base64url-decoded bytes or client-sent JSON. This Java record does not by itself prevent a developer from instantiating a fake record, so real implementations must structure APIs/middleware so only the verifier constructs trusted security principals.
- `verifyForOrdersApi` must enforce **proper token purpose (access)**, issuer, audience, JOSE type/profile, signature/introspection, TTL, and DPoP/mTLS proof (if required); the interface does not enforce those by itself.
- Scope and `OrderPolicy` are evaluated **only after the verifier succeeds**. Never build `VerifiedApiAccess` from an OIDC ID token or refresh token.
- 401/403 codes illustrate classification only. Application code must craft protocol-compliant HTTP responses and `WWW-Authenticate` headers without leaking object info; real data access also depends on controllers/databases.

### Resource Server pseudocode for token type/usage

~~~text
function authenticateApiRequest(request):
    scheme, rawToken = parseConfiguredAuthorizationHeader(request)

    if scheme not supported or rawToken absent:
        reject(401)

    policy = ordersApiTokenAcceptancePolicy
    // E.g.: trusted issuer, accepted token formats and profiles,
    // purpose=ACCESS, audience=Orders API, allowed auth schemes.

    if scheme == "Bearer":
        reject if policy requires sender-constrained access
        access = policy.accessTokenVerifier.validateBearer(rawToken)

    else if scheme == "DPoP":
        proof = request.header("DPoP")
        access = policy.accessTokenVerifier.validateDpopBound(
            rawToken, proof, request.method, request.targetUri
        )

    // Do not parse ID/refresh/client_assertion in an API verifier.
    reject if access invalid or wrong token purpose

    require scope for endpoint
    require resource ownership, tenant, and application policy
    continue request
~~~

`validateBearer`/`validateDpopBound` may use a JWS verifier or opaque introspection per contract. Never use the trick "try the ID-token verifier if the access-token verifier fails," as that opens the door to token confusion.

## 15. Error responses and auditing by cause, not just signature

When a token is used for the wrong purpose, the API must respond safely without exposing raw tokens or sensitive configuration.

| Situation | Appropriate handling | Internal audit category |
|---|---|---|
| Missing access token | Typically `401` and Bearer challenge if using Bearer | `TOKEN_MISSING` |
| ID token presented as access token | Reject `401`/`invalid_token` per profile | `WRONG_TOKEN_PURPOSE` |
| JWT access token missing `typ=at+jwt` when RFC 9068 policy requires it | Reject | `INVALID_TOKEN_TYPE` |
| Access token right purpose but wrong `aud` | Reject `401` | `INVALID_AUDIENCE` |
| Expired access token | Reject `401` | `EXPIRED_TOKEN` |
| Valid token lacking `orders:read` | Typically `403`, optionally `insufficient_scope` | `INSUFFICIENT_SCOPE` |
| Valid token, sufficient scope, user lacks permission on order | `403` or `404` per policy | `OBJECT_POLICY_DENIED` |
| DPoP-bound token missing proof or invalid proof | Reject per DPoP profile | `DPOP_PROOF_INVALID` |
| Refresh token sent directly to API | Reject; do not forward to token endpoint on client's behalf | `WRONG_TOKEN_PURPOSE` |
| Refresh token wrong client or rotated | AS rejects grant; use appropriate error such as `invalid_grant` | `REFRESH_BINDING_OR_REUSE` |

Example Bearer challenge for invalid access token:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
~~~

When a token is valid but lacks scope, the Resource Server can return:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:read"
~~~

DPoP errors can follow distinct challenge and nonce rules per RFC 9449; never blindly apply every Bearer error code to DPoP.

**Never log raw access/refresh/ID tokens, DPoP proofs, client assertions, authorization codes, PKCE verifiers, secrets, or session cookies.** Logs should record event codes, validated issuer/client IDs, audience, route templates, reason codes, pseudonymized token references, correlation IDs, and timestamps. If a token failed verification, never log `sub` from an untrusted payload as a verified subject.

## 16. Case study: four tokens from one AS, only one valid for the API

Suppose `auth.example.test` is a trusted issuer. App `orders-web` logs in user `user-42` and receives:

1. **Access token A**: RFC 9068 JWT, `typ=at+jwt`, `aud=https://orders-api.example.test`, `scope=orders:read`, unexpired.
2. **ID token I**: OIDC JWT, `aud=orders-web`, `nonce` matching login request, valid signature.
3. **Refresh token R**: opaque, used only at `/oauth2/token` to obtain new tokens and bound to `orders-web`.
4. **Client assertion C**: JWT signed by `orders-bff`, `aud=https://auth.example.test/oauth2/token`, used for client auth.

Orders API has a policy **accepting only access tokens intended for itself**. Outcomes:

| Credential client presents to Orders API | Result | Reason |
|---|---|---|
| Token A, proper Bearer, matching scope and order permission | **May permit** | Right type, issuer, audience, time, and policy |
| Token I, valid signature | **Reject** | ID token meant for OIDC client, wrong `aud` for API |
| Token R (opaque) | **Reject** | Refresh token meant for AS token endpoint |
| Assertion C (JWT) | **Reject** | Used for client auth at AS, audience is token endpoint |
| Token A sent to Billing API | **Rejected at Billing API** | Wrong audience |
| Token A with scope altered to `orders:write` and re-encoded Base64url | **Reject** | JWS signature no longer valid |
| Valid Token A, but user lacks permission for order `999` | **Reject** | Missing resource permission despite valid token |
| Token A past `exp` | **Reject** | Expired; client must obtain a new token via grant |
| DPoP-bound access token sent as Bearer without proof | **Reject** | Missing key proof matching usage |
| Token A revoked, API does not check revocation status | **Risks still being accepted until `exp`** | Needs revoke/denylist/introspection or short TTL per policy |

**Key takeaway:** Token I and assertion C **can carry valid digital signatures**; that is not a signing flaw. Using them at Orders API is still wrong because of **purpose and audience**. Conversely, right-type access token A does not grant access to every order.

### Decisions at the AS

When `orders-web` sends R to request a new token, the AS must verify the refresh token is valid, not reused outside rotation policy, matches client/grant, and grants permitted scope and audience. The AS **never** uses contents from ID token I to issue a new access token A simply because both share `sub=user-42`.

When `orders-bff` sends assertion C, the AS verifies `private_key_jwt` client authentication against registration; the assertion authenticates the client per profile, **not replacing** authorization code or refresh grant checks.

## 17. Negative test matrix against token confusion

A thorough test suite must **deliberately feed valid tokens into the wrong places**, not just test happy paths.

| Test | Input | Expected result |
|---|---|---|
| **T1 — Correct access token** | `at+jwt` JWT, valid issuer/aud/scope/expiry | Passes token validation; still evaluates resource permissions |
| **T2 — ID token substitution** | Validly signed ID token from same issuer with `aud=client_id` | Resource Server rejects |
| **T3 — Refresh token substitution** | Opaque refresh token sent in API `Authorization` header | API rejects |
| **T4 — Client assertion substitution** | Assertion JWT with `aud=token endpoint` | API rejects |
| **T5 — DPoP proof substitution** | DPoP proof JWT alone without an access token | API rejects |
| **T6 — Wrong audience** | Orders access token sent to Billing API | Billing rejects |
| **T7 — Wrong type** | JWT with `typ=JWT` or missing `typ` when API requires RFC 9068 | API rejects; no arbitrary fallback |
| **T8 — Forged type** | Tampered `typ` or `scope` keeping old signature | Signature verification fails |
| **T9 — Unknown issuer/key** | JWT with `jku` pointing to attacker endpoint | Does not fetch/trust arbitrary key; rejects |
| **T10 — Expired/not-yet-valid** | Past `exp` or future `nbf` | Rejects |
| **T11 — Missing scope** | Valid access token lacking scope | Usually `403 insufficient_scope` |
| **T12 — BOLA/tenant** | Sufficient scope, unauthorized on object | Denies per object policy |
| **T13 — DPoP mismatch** | DPoP access token + proof with wrong `ath`/`htm`/`htu`/`jkt` | Rejects |
| **T14 — DPoP replay** | Proof `jti` reused within replay-protection window | Rejects per policy |
| **T15 — Refresh token cross-client** | Client B presents A's refresh token | AS rejects `invalid_grant`/appropriate policy |
| **T16 — Revocation** | Token/grant revoked, subsequent request sent | Outcome matches blocking strategy and revocation SLA; never assume instant revoke for offline JWTs |

When running tests, configure the **same issuer and same signing key** for several tokens of different purposes to ensure the API is not relying on signature alone. Also test with two issuers or legacy profiles to guard against "cross-issuer confusion."

Note on **test T16**: if policy requires immediate rejection after revocation, the system must have a matching stateful mechanism. If natural expiration is accepted, tests must verify bounded lifetimes and no further refreshes; never promise immediate guarantees the architecture does not provide.

## 18. Implementation checklist for type and usage validation

1. **Define acceptance policy per endpoint:** token types, issuers, audiences, algorithms, formats, mandatory claims, and presentation methods.
2. **Isolate artifacts:** access tokens for Resource Servers, ID tokens for OIDC clients, refresh tokens for token endpoints, authorization codes for code exchange, client assertions for AS.
3. **Never confuse similarly named fields:** `token_type` (Bearer/DPoP), JWT `typ` (`at+jwt`/`dpop+jwt`), `token_type_hint`, and `grant_type`.
4. **Enforce explicit typing when supported:** with RFC 9068, enforce `typ=at+jwt` per rules; never assume every JWT is an access token.
5. **Verify signatures or introspection before trusting claims:** never rely on Base64url decoding, self-declared `kid`/`jku`, or arbitrary algorithms.
6. **Always verify `iss` and `aud`:** API A tokens cannot be used at API B; client ID tokens cannot call APIs.
7. **Check time and status:** `exp`, `nbf`, reasonable clock skew, revocation/denylist when needed.
8. **Check sender constraints:** DPoP `ath`, `htm`, `htu`, `jti`, `cnf.jkt`; mTLS-bound certificate thumbprint if applicable.
9. **Authorize properly:** granted scope, client/user/tenant, and object permissions; type validation never replaces object policy.
10. **Protect refresh tokens at the AS:** right client/grant, rotation/reuse detection, never granting scopes beyond the grant.
11. **Never mix verifiers:** Resource Server must never "try" the OIDC ID token decoder after the access token validator rejects.
12. **Never guess by appearance:** JWT/opaque/JWE and dot counts are not criteria for determining purpose.
13. **Safe audit logging:** token purpose, failure reason, appropriate issuer/audience, and correlation; never log raw tokens or secrets.
14. **Test invalid usage cases:** ID/refresh/assertion/proof at API, wrong-audience access token, forged `typ`, replay, and post-revocation tokens.
15. **Review specs/profiles on upgrades:** multiple issuers, legacy tokens, token exchange, and downstream APIs need dedicated purpose policies.

**Remember:** a token is accepted only when **at the right receiving point, for the right purpose, presented properly, verified from a trusted source, unexpired, and compliant with scope and resource policy**. Verifying a signature, decoding a JWT, or seeing `active: true` is only **part** of that process. Separating *token type* and *usage* cleanly is an essential defense against **token substitution, cross-JWT confusion, and replay**.

### Standard references

- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): authorization grants, access tokens, refresh tokens, `token_type`, and token endpoint.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): presenting bearer tokens and error handling.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): claims and `typ` in JWTs.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515) and [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): cryptographic protection and JOSE formats.
- [RFC 8725 — JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): explicit typing, algorithm validation, and cross-JWT confusion.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): token profile and `typ=at+jwt`.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID token validation and client-targeted audience.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, `token_type`, and opaque token status.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation endpoint and `token_type_hint`.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449): DPoP proof, thumbprint binding, and replay protection.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate binding and token usage.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): token management, refresh handling, and modern OAuth security requirements.
