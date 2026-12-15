# Never Decode a Token and Trust Its Contents

An API receives an access token in the `Authorization` header. A developer splits the JWT string by dots, Base64url-decodes the payload, sees **sub=user-42** and **role=ADMIN**, and permits the request. This implementation suffers from a critical flaw: **being able to read content does not mean that content has been verified**. An attacker can craft a JWT-looking string and fill in whatever claims they want.

**Decoding** converts data from an encoding into a readable representation. **Validating/verifying** confirms origin, integrity, expiration, intended usage, and policy before making decisions. With security tokens, confusing these two operations turns user-supplied strings into authentication and authorization proof.

This lesson belongs to the **Token validation** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module. It focuses on trust models and lifecycles of JWTs, opaque access tokens, and refresh tokens in OAuth 2.0/OIDC: issuance, claims verification, scope, audience, storage, revocation, and limiting stolen or replayed tokens.

After this lesson, you will:

- Explain why **Base64url decoding does not verify signatures**.
- Know the step-by-step verification of a **JWT access token** before using any claim for security.
- Distinguish **signature validation**, **claims validation**, **token type validation**, **policy evaluation**, and **revocation**.
- Understand why **opaque tokens** must be verified via a trusted source rather than self-decoded.
- Spot flaws like trusting token-declared **alg**, **kid**, or **jku**, accepting wrong **issuer/audience**, or using an **ID token** to call APIs.
- Design negative tests and **fail closed** error handling.

## 1. Decoding, parsing, verifying, and authorizing are different operations

An access token processing pipeline should separate distinct responsibilities:

| Step | What does it do? | Enough to trust the token? |
|---|---|---|
| **Extract** | Retrieves Bearer token from request per protocol | No. The request is untrusted input. |
| **Parse/Decode** | Splits structure, reads header/payload or metadata | No. Read values could have been placed by an attacker. |
| **Cryptographic verification** | Verifies signature/MAC against a trusted key and allowed algorithm | Not sufficient alone. Signature might be valid yet wrong issuer, audience, or expired. |
| **Token validation** | Checks issuer, audience, timestamps, profile, token type, revocation status when applicable | Can establish a **valid principal/credential for the API**, does not auto-permit all operations. |
| **Authorization policy evaluation** | Checks scope, roles, resource relationships, tenant, and live permissions | Permits a specific action only when all conditions pass. |

**Decoding** is representation handling; **verifying** is checking evidence; **authorizing** is making access decisions. No step may substitute for the next.

Consider two tokens:

- Token A contains **sub=user-42**, **scope=orders:read**, valid signature from a trusted issuer, matching audience, and unexpired.
- Token B contains the exact same strings crafted by an attacker, with an invalid or missing signature.

After Base64url decoding, the payloads of both tokens **can look identical**. Only trusted verification separates them. If an API looks only at decoded claims, it grants Token B the exact same access as Token A.

## 2. What is actually inside a JWT?

In common **JWT using JWS compact serialization**, the string has three parts:

~~~text
BASE64URL(protected-header).BASE64URL(payload).BASE64URL(signature)
~~~

Example header and payload **before Base64url encoding**:

~~~json
{
  "alg": "RS256",
  "typ": "at+jwt",
  "kid": "key-2026-01"
}
~~~

~~~json
{
  "iss": "https://auth.example.org",
  "sub": "user-42",
  "aud": "orders-api",
  "client_id": "shop-web",
  "scope": "orders:read",
  "iat": 1899999000,
  "exp": 1900000800,
  "jti": "sample-jti-701"
}
~~~

This is **illustrative dummy data**, not a signed token. **Anyone holding an unencrypted JWS-style JWT can Base64url-decode the header and payload**, without knowing the private key. That is why passwords, refresh tokens, API secrets, or unnecessary personal data must never be embedded into readable JWTs.

A **JWS signature** protects integrity and proves signing origin against a **trusted key**. It does not conceal payload contents. If someone changes **role=USER** to **role=ADMIN**, the old signature becomes invalid **if the verifier actually checks the signature**.

Several formats to distinguish:

| Format | Characteristics | Verification method |
|---|---|---|
| **Signed JWS/JWT** | Payload usually readable; has signature/MAC | Verify algorithm, key, signature, then check claims/profile |
| **JWE** | Payload encrypted for holder of decryption key; compact JWE typically has five parts | Decrypt and cryptographically verify per profile, then check claims/token type |
| **Opaque access token** | Recipient has no contract to self-interpret the token string | Introspection or trusted status store; still check audience/scope/policy |
| **Refresh token** | Credential to obtain new access tokens at Authorization Server | AS checks per flow, client binding, and status; never sent to business APIs |

**Not every dot-separated three-part string is a valid JWT access token.** And a **structurally valid JWT is not necessarily valid for the Resource Server** receiving it.

## 3. Vulnerability example: decoding and using claims directly

The Java snippet below is an **intentional anti-pattern** illustrating the design flaw—never use it for authentication:

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Base64;

public final class UnsafeJwtExample {
    public static String decodePayloadOnly(String compactJws) {
        String[] parts = compactJws.split("\\.", -1);
        if (parts.length != 3) {
            throw new IllegalArgumentException("Invalid compact JWS shape");
        }
        byte[] payloadBytes = Base64.getUrlDecoder().decode(parts[1]);
        return new String(payloadBytes, StandardCharsets.UTF_8);
    }
}
~~~

The method **decodePayloadOnly** merely converts bytes into a JSON string. It fails to check:

1. Whether the signature is valid or if the token uses a forbidden algorithm.
2. Whether the public key genuinely belongs to an API-trusted issuer.
3. Which **iss** issued it or whether **aud** includes the receiving API.
4. Whether **exp** has passed or **nbf** lies in the future.
5. Whether the token is an **access token**, **ID token**, or something else.
6. Whether the subject/client holds permission for the specific resource.

An ensuing **wrong** authorization decision:

~~~text
claims = JSON.parse(decodePayloadOnly(request.bearerToken))
if claims.role == "ADMIN":
    allowDeleteOrder()
~~~

An attacker can craft a payload containing **role=ADMIN**, format it like a JWT, and send it to the API. Because the code does not verify origin and signature, **the `role` value is purely self-asserted data**.

**Do not "fix" this by checking `exp` after decoding.** An attacker can set `exp` in the future too. **Do not "fix" this by checking `iss` after decoding**: they can write the issuer string as well. You must verify the **signature with a trusted key and the entire profile/claims** before feeding data into security decisions.

## 4. Start from trust configuration, not from unverified claims

A sound verifier does not ask the token: "Which issuer should I trust and where should I download keys?" The verifier must know those from **server-managed configuration** or an authenticated issuer-selection flow.

In an Orders API, the contract may include:

| Property | Illustrative value | Meaning |
|---|---|---|
| **Trusted issuer** | https://auth.example.org/realms/shop | Permitted issuing source |
| **Expected audience** | orders-api | Accept only tokens meant for Orders API |
| **Accepted token profile** | OAuth 2.0 JWT access token | Reject ID tokens used as access tokens |
| **Allowed algorithms** | Configured algorithm set per capability and policy | Do not accept arbitrary `alg` announced by tokens |
| **Trusted keys/JWKS** | Authenticated key source bound to this issuer | Never fetch keys arbitrarily from JWTs |
| **Endpoint scope** | orders:read, orders:write per route | Bounds granted permissions |
| **Resource policy** | Live membership/owner/tenant/role | Blocks unauthorized resource access |

When an API receives a token claiming **iss=https://attacker.example**, it must not fetch metadata or JWKS from that address and treat it as a newly allowed issuer. If a system supports multiple issuers, the **issuer allowlist** plus keys and policies must be pre-managed; an unverified `iss` may be used only as a **hint to pick from the trusted list**, and must be re-checked after cryptographic verification.

### Issuer and key must be bound together

A public key answers "does the signature match this key?", whereas **issuer** answers "which source is authorized to mint credentials for this API?" Using a key from another issuer can make the verifier accept the wrong origin. Two issuers can share the same **kid**; `kid` is only a lookup label **within an issuer-bound key set**, not global trust proof.

With symmetric algorithms like HS256, the verification secret also creates MACs, so sharing secrets across multiple Resource Servers widens impact if one leaks. With asymmetric signatures, APIs usually hold only public keys while the private signing key stays protected at the Authorization Server.

## 5. JOSE headers are also untrusted data

A JSON Web Signature can contain **alg**, **kid**, **typ**, and sometimes **jku**, **x5u**, or other parameters. **A header being present before verification does not make it trustworthy.**

| Field | Meaning | Security rule |
|---|---|---|
| **alg** | Declared algorithm | Accept only server-permitted algorithms matching the key; never accept `none` or switch key types out of policy |
| **kid** | Key identifier | Select only from trusted issuer's key set; confirm key is not revoked |
| **typ** | JWT/JWS object type per profile | Check to distinguish access tokens from ID tokens when profile defines; never treat `typ` alone as validity proof |
| **jku** | URL to a JWK Set per JOSE | Never fetch and trust URLs proposed by unverified tokens; blocks SSRF/key substitution |
| **x5u** | URL to certificates per JOSE | Never turn arbitrary token-specified certificate URLs into trust anchors |
| **crit** | List of critical header parameters to understand | Verifier must properly process critical parameters or reject; never ignore blindly |

### Algorithm confusion errors

Insecure implementations let the **alg** header freely pick the signature verification algorithm. This can lead to accepting **none** or confusing asymmetric and symmetric keys. Instead of "using whichever algorithm the token asks for," the server must **pin the allowed algorithm set**, check compatible key types, and use a maintained JOSE/JWT library.

Never implement cryptography via string comparison, plain hashes instead of signatures, or swallowing verify exceptions to keep processing. **Verification failure must be Deny**, never an excuse to fall back to decode-only.

### Self-selected key source flaws

Anti-pattern:

~~~text
header = decodeJwtHeader(token)
keySet = httpGet(header.jku)          # untrusted URL
key = keySet.find(header.kid)
if signatureMatches(token, key):
    accept()
~~~

If a verifier trusts any key set pointed to by the token, attackers can serve their own public keys to make the verifier accept their forged tokens. **JWKS sources must be tied to the issuer allowlist**, fetched from validated config/metadata and constrained by policy. An unverified header must never expand where trusted keys are loaded from.

## 6. After checking the signature, still verify claims and context

A valid signature does not mean the token is being used in the right place, at the right time, or with sufficient rights.

| Claim/condition | How to check | What happens if skipped? |
|---|---|---|
| **iss** | Matches configured issuer for API/tenant | Tokens from other issuers accepted mistakenly |
| **aud** | Contains Resource Server's exact audience as string or allowed array | Tokens for other APIs replayed |
| **exp** | Unexpired per NumericDate, with small policy clock skew | Stale tokens continue working |
| **nbf** | If present, not used prior to effective time | Future tokens used prematurely |
| **iat** | If present/per profile, valid type and plausible; optional max age | Anomalous token timestamps go undetected |
| **sub** | Properly typed subject with issuer/flow semantics | User/service identities mixed up |
| **client_id** | Per profile and policy, identifies issued OAuth client | Client rights confused with subject rights |
| **scope** | Exact match for action's required scope | Tokens with unrelated scopes allowed to act |
| **Token type/profile** | Accepts proper API access token only | ID tokens or out-of-context tokens substituted |
| **Revocation/trust state** | Token/key/issuer not invalidated per deployed mechanism | Revoked credentials remain trusted |

JWT time values **exp**, **nbf**, and **iat** use **NumericDate** (Unix epoch seconds, not milliseconds by default). A library or profile may allow small clock drift, yet must never stretch clock skew indefinitely to mask broken time config.

**Optional does not mean skippable when present.** Foundational JWT (RFC 7519) defines many registered claims without requiring all JWTs to carry them. Yet **RFC 9068 JWT access tokens** mandate specific claims: **iss, sub, aud, exp, iat, jti, client_id**. If your app uses that profile, enforce the full profile—not just base JWT. Scopes are validated against authorization and endpoint policies, never defaulting to permitted when absent.

### Audience matching must be exact

Audience **orders-api** is never automatically equivalent to **orders-api-staging**, **my-orders-api**, or **ORDERS-API**. Use exact type-checked and case-sensitive matching per profile, avoiding substrings, suffixes, or loose wildcards. If policy permits only one audience, reject multi-audience tokens; if multiple are permitted, each API still independently checks scopes and permissions.

### Issuer is not an arbitrary URL in the token to fetch

The **iss** value is treated as an **identity**, matched per profile rules. Never strip trailing slashes, alter paths/realms, or take the request host to force an issuer match. Across multiple issuers/tenants, the **(iss, sub)** pair distinguishes two subjects sharing the same `sub` from different sources.

## 7. Verify the right token type: access, ID, and refresh are not interchangeable

In OAuth 2.0/OIDC, two JWTs can have **different purposes and audiences**:

| Token | Intended recipient | What must be checked |
|---|---|---|
| **OAuth access token** | Resource Server/API | Token meant for API, valid issuer, audience, lifetime, scope, profile, and resource permissions |
| **OIDC ID token** | Client/Relying Party | Identity authentication proof; issuer and client ID audience, plus OIDC conditions |
| **Refresh token** | Authorization Server/token endpoint | Client binding, validity, revocation status, rotation/replay; never sent to business APIs |

An ID token with valid **iss**, **sub**, and even a valid signature **is not an access token**. If an API accepts ID tokens merely for sharing the same issuer, **token substitution** occurs. Under RFC 9068 JWT access tokens, header **typ** typically distinguishes access tokens (e.g., **at+jwt**). Still, the API must verify **both profile and audience**, not just `typ`.

Example ID token payload meant for a client:

~~~json
{
  "iss": "https://auth.example.org",
  "sub": "user-42",
  "aud": "shop-web",
  "iat": 1899999000,
  "exp": 1900000800
}
~~~

If Orders API expects **aud=orders-api**, this token **targets the wrong recipient** even if the client validly verified the ID token. The Resource Server needs an access token issued for its own API.

Conversely, when a client validates an OIDC ID token, it must apply flow-specific OIDC rules including **nonce**, **auth_time**, **azp**, and other applicable conditions. Never apply one simple access-token validator to all ID tokens.

## 8. For opaque tokens, decoding is also not verification

An **opaque access token** may be an unpredictable random string. The Resource Server has no contract to deduce subject, scope, or expiration by inspecting the token string. Instead, it typically queries **OAuth 2.0 Token Introspection (RFC 7662)** or a trusted state store.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant RS as Orders API
    participant AS as Authorization Server
    C->>RS: Bearer opaque access token
    RS->>AS: Introspection over TLS + RS auth
    AS-->>RS: active, aud, scope, sub, exp...
    alt active=false or checks fail
        RS-->>C: Reject
    else active=true and valid for API
        RS->>RS: Check scope and order permissions
        RS-->>C: Permit or deny per policy
    end
~~~

Illustrative response:

~~~json
{
  "active": true,
  "iss": "https://auth.example.org",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1900000800
}
~~~

In RFC 7662, **active** is the core field of an introspection response. Other metadata fields may be absent depending on implementation. The Resource Server must have a **trust contract** sufficient to know which API and token type the token is for; never treat missing `aud` as allowing every audience.

**HTTP 200 from introspection does not mean the token is valid**. The following is also commonly an HTTP 200 response:

~~~json
{
  "active": false
}
~~~

If **active=false**, the API must reject. If the endpoint is unreachable, the response is malformed, or the introspection source cannot be authenticated, the API must **fail closed** or return a suitable system error; **never default to active=true** just because verification failed to complete.

Caching introspection results reduces load yet introduces revocation delay. A token invalidated at the Authorization Server may still be accepted at the Resource Server until the cache expires or is invalidated. That delay must match your risk tolerance—never assume opaque tokens always revoke instantaneously.

## 9. Complete validation model at the Resource Server

~~~mermaid
flowchart TD
    A["Receive Bearer token"] --> B{"Valid token format/profile?"}
    B -->|No| X["Reject"]
    B -->|Yes| C{"JWT or opaque per config?"}
    C -->|JWT| D["Trusted verifier: issuer, key, alg, signature"]
    C -->|Opaque| E["Trusted introspection: active, metadata"]
    D --> F{"Source and evidence valid?"}
    E --> F
    F -->|No| X
    F -->|Yes| G{"aud, time, token type, revocation pass?"}
    G -->|No| X
    G -->|Yes| H{"scope and resource policy pass?"}
    H -->|No| Y["Deny authorization"]
    H -->|Yes| I["Permit specific action"]
~~~

Sample Orders API flow in pseudocode:

~~~text
authorizeOrderRead(request):
    token = requireBearerToken(request)
    if token missing:
        return 401

    # These constraints come from server config, not from the token.
    expectedIssuer = "https://auth.example.org"
    expectedAudience = "orders-api"

    validation = trustedAccessTokenValidator.validate(
        token,
        issuer = expectedIssuer,
        audience = expectedAudience,
        allowedAlgorithms = configuredAllowlist,
        expectedProfile = configuredAccessTokenProfile
    )
    if validation invalid:
        return 401

    principal = validation.verifiedPrincipal
    if not principal.hasExactScope("orders:read"):
        return 403

    order = repository.findWithinTenant(
        request.orderId, validatedTenantContext(request)
    )
    if order missing:
        return 404
    if not currentPolicy.canRead(principal, order):
        return 403

    return 200 with allowedOrderFields(order)
~~~

**Pseudocode is not a drop-in security library.** A maintained OAuth/JWT library must perform size-bounded parsing, cryptographic verification, trust configuration, and claims/profile checks. Configure **expected issuer/audience** independently of client-supplied claims. When tokens are malformed, keys missing, verifiers error, or critical data cannot be verified, **reject** rather than falling back to a decode-only branch.

### Where to enforce checks

- **API Gateway** can verify signatures/issuer/audience and reject invalid requests early.
- **Resource Server** or trusted enforcement point must guarantee controls at the **data access boundary**, including internal requests bypassing the gateway.
- **Policy Decision Point** may be centralized or local, yet decisions must bind subject, action, tenant, resource, and current permissions.
- Never protect only **HTTP controllers** while leaving background jobs, message consumers, or service-to-service paths unguarded.

A token passing cryptographic verification can still face **Deny authorization** if tenant membership is missing, roles were revoked, or the order belongs to someone else.

## 10. Difference between claims verification and resource authorization

Suppose a valid access token has:

~~~json
{
  "iss": "https://auth.example.org",
  "sub": "user-42",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1900000800
}
~~~

With a real token, the Resource Server must verify signature and profile before trusting JSON like this. Even then, two questions remain:

1. The token has **scope orders:read**, but is user-42 permitted to view **order-900** in tenant **T17**?
2. Could user-42's membership or roles have been removed **after the token was issued**?

Scope typically bounds the permission set granted to the token; it **never proves access to every record**. The API must check tenant, ownership, relationships, roles, business state, and additional policy conditions.

This is also why you should not stuff all permissions into JWTs and treat them as perpetually current. Claims inside a JWT reflect issuance time; **a valid signature does not mean permissions are still current**. For sensitive operations, look up live permissions, check versions/epochs, inspect revocation status, or explicitly accept the lag window of short-lived access tokens.

### Examples of right decisions

| Verified token | Current permissions | Action | Decision |
|---|---|---|---|
| Valid issuer/audience, scope `orders:read` | User is member of T17 and allowed to read `order-900` | GET order-900 | Permit |
| Valid issuer/audience, scope `orders:read` | User not in tenant T17 | GET order-900 | Deny |
| Valid issuer/audience, lacks `orders:write` | User still owns the order | UPDATE order-900 | Deny |
| Valid issuer, `aud=reports-api` | User holds role in T17 | GET order-900 | Reject token before authorization |
| Token with `role=ADMIN` in unverified JSON | Unverified source | DELETE order-900 | Reject token |

**Never allow basing access on roles/scopes read from unverified payloads**, even over HTTPS. HTTPS protects transport; it does not prove the token's contents were signed by a trusted issuer.

## 11. Valid signatures can still be untrustworthy when keys or issuers are compromised

Cryptographic verification rests on a critical assumption: **the signing key and issuing source remain trustworthy**.

- **Only a single bearer token is stolen:** an attacker can replay that token while unexpired; they do not gain the ability to mint new tokens.
- **Private signing key leaks:** an attacker can forge arbitrary JWTs with valid signatures, choosing `sub`, `scope`, and `exp`. Signature checks with the old public key may still "pass" even though the tokens are forged.
- **Issuer or JWKS is compromised:** the entire key-issuance, metadata, and claims pipeline can be corrupted. Rotating keys without restoring the trust foundation is insufficient.

When a key is compromised, Resource Servers must **stop trusting that key across all instances**, even if the public key sits in JWKS caches. When an entire issuer is compromised or impact cannot be isolated, **temporarily disabling the issuer** may be necessary until restored and independently verified.

**Removing a key from JWKS does not immediately evict it from every verifier's cache.** An emergency key/issuer revocation distribution policy and negative tests are needed. Similarly, **revoking a refresh token does not automatically invalidate older JWT access tokens** if APIs skip revocation checks and rely only on signature/`exp`.

In self-contained JWT designs, short lifetimes limit damage when **one token** leaks, yet cannot stop an **attacker holding the private signing key** from minting new tokens as long as that key remains trusted.

## 12. Protecting the credential itself after validation

Even when tokens are properly issued and validated, **bearer token theft and replay** risks remain. Whoever possesses the token string can call matching APIs within its scope unless further constrained.

Complementary measures:

1. **HTTPS/TLS** for token issuance, Resource Server calls, introspection, and revocation. Never place tokens in query strings or over insecure channels.
2. **Appropriate access token lifetimes**, minimal audience/scope, and timely revocation on suspected compromise.
3. **Storage protection**: keep long-lived tokens out of untrusted JavaScript or `localStorage` where XSS risks exist; consider BFFs and `HttpOnly`/`Secure`/`SameSite` cookies with CSRF defenses when appropriate.
4. **Never log raw credentials into logs, traces, APM, crash reports, support tickets, or public decode tools**.
5. **Refresh token rotation, reuse detection, or sender constraining** per client type and OAuth policy.
6. **DPoP or mTLS sender-constrained access tokens** when AS/RS/clients support them; the Resource Server must verify proof of possession per protocol, never relying on a self-declared claim.
7. **Anomaly monitoring**: unusual call rates, abnormal access scopes, revocations, and token-reuse events.

Opaque tokens do not inherently stop replay; JWEs do not inherently stop replay; validly signed JWSs also do not inherently stop replay. **Validation establishes credential acceptability**, while anti-replay requires possession/session controls or dedicated mechanisms.

## 13. HTTP responses, exception handling, and safe logging

A Resource Server should behave consistently:

| Case | Typical response | Reason |
|---|---|---|
| Missing access token | **401 Unauthorized** | No valid credential |
| JWT invalid signature, issuer, audience, time, or token type | **401 Unauthorized** | Token invalid for API |
| Opaque introspection `active=false` | **401 Unauthorized** | Token inactive |
| Valid token lacking required scope | **403 Forbidden** | Insufficient granted permissions |
| Sufficient scope, denied by tenant/ownership | **403 Forbidden** or 404 per hiding policy | Insufficient resource permissions |
| JWKS or introspection fails with no safe verification path | **Deny/fail closed**, optionally 5xx/503 | Never turn system errors into Permit |

Challenge example for an invalid token:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
~~~

For Bearer tokens, **WWW-Authenticate** usage and error codes should comply with RFC 6750 as applicable. Never return full claims or raw tokens in error messages; avoid internal details helping outsiders probe policy.

Server logs can record **request ID**, error category (`INVALID_SIGNATURE`, `INVALID_ISSUER`, `INVALID_AUDIENCE`, `EXPIRED_TOKEN`), policy name, and config version, while **never recording raw access tokens, refresh tokens, authorization codes, client secrets, or private keys**. If cross-request correlation is needed, use an identifier/safe fingerprint designed never to be reusable as a credential.

### Fail closed does not always mean returning 401

If an API cannot fetch required JWKS or the introspection service fails, it can return **503** to signal a temporary dependency outage, or reject per operational policy; yet it must never permit sensitive requests merely because validation failed. Distinguish **definitely invalid tokens** from **temporarily unverifiable system states** without exposing security internals.

## 14. Testing: tokens that decode can still require rejection

Build both **positive tests** and **negative tests**. The goal is not merely verifying a parser emits JSON, but proving the Resource Server **returns no data and causes no side effects** when tokens are invalid.

| Scenario | Can decoder read JSON? | Correct outcome |
|---|---|---|
| Validly signed JWT, right issuer/audience, unexpired, sufficient scope/permissions | Yes | Permit specific operation |
| Self-crafted payload with `role=ADMIN` and invalid signature | Yes | Reject token |
| JWT with `alg` outside allowlist | Maybe | Reject token |
| JWT whose `kid` header points to another issuer's key | Yes | Reject token |
| JWT with `jku`/`x5u` pointing outside allowlist | Maybe | Never fetch/trust arbitrary sources; reject if unverifiable |
| Validly signed JWT with staging `iss` | Yes | Reject in production |
| Right issuer, `aud=payments-api` sent to Orders API | Yes | Reject token |
| Right issuer/aud, expired `exp` | Yes | Reject token |
| JWT with `nbf` in future | Yes | Reject token |
| JWT missing profile-mandatory claim | Yes | Reject token |
| JWT with mistyped `exp` or `aud` | Maybe | Reject token per profile |
| Valid ID token for `shop-web` sent to Orders API | Yes | Reject for wrong type/audience |
| Valid JWT lacking `orders:read` scope | Yes | Deny authorization |
| Valid JWT, sufficient scope, user outside tenant | Yes | Deny authorization |
| Opaque token introspection HTTP 200, `active=false` | No decode needed | Reject token |
| Introspection timeout/unauthenticated | Not applicable | Never fail open |
| Revoked key still in JWKS cache | Yes | Reject across all instances |
| Stolen token with valid signature and unexpired | Yes | Vulnerable to replay without blocks/binding; needs extra controls |

### An illustrative test case

**Given:** Orders API trusts issuer **https://auth.example.org** and expects audience **orders-api**.

**When:** a request carries a test-crafted JWS string with payload:

~~~json
{
  "iss": "https://auth.example.org",
  "sub": "user-42",
  "aud": "orders-api",
  "scope": "orders:write",
  "exp": 1900000800,
  "role": "ADMIN"
}
~~~

yet an **invalid signature**.

**Then:** the API must reject before executing operations; no order updates, no protected data returned. If a test only asserts **decodePayloadOnly** returns JSON, it **proves nothing** about whether the system validates tokens properly.

Run negative tests using **test tokens/keys in permitted environments**. Avoid pasting real bearer tokens into external web tools just to inspect payloads.

## 15. Secure validation implementation checklist

1. **Right context:** Does the API accept access tokens only, never confusing ID/refresh tokens?
2. **Trust anchor:** Are issuer, audience, and key/introspection sources taken from trusted configuration, never from unverified tokens?
3. **JOSE:** Are algorithms, key types, `kid`, `typ`, and critical headers checked per profile/allowlist?
4. **Signature:** Are JWTs verified with the right issuer's keys, with zero decode-only fallbacks on error?
5. **Claims:** Do `iss`, `aud`, `exp`, `nbf`, `iat`, and mandatory claims match profile types and values?
6. **Audience:** Does the API check itself as audience, without substrings or accepting every audience?
7. **Token type:** Are OAuth access tokens and OIDC ID tokens clearly separated?
8. **Opaque:** Does introspection use TLS, Resource Server authentication, `active=true`, audience, and sufficient metadata to decide?
9. **Authorization:** Are exact scopes, tenant/owner/role permissions, and live status enforced where resources are protected?
10. **Revocation:** Are revoked tokens, signing keys, and issuers handled even with caching verifiers?
11. **Storage/replay:** Are bearer tokens kept out of URLs/logs, with TTL, sender constraining, and refresh rotation policies as needed?
12. **Error behavior:** Do unverifiable tokens never default to Permit, and do error responses expose no secrets?
13. **Tests:** Have bad signatures, wrong issuers/audiences, wrong token types, expired tokens, missing scopes, stale key caches, and resource policies been tested?

## 16. Self-assessment questions

**1. Does decoding a JWT payload prove the issuer issued the token?** No. Base64url is just encoding. Proof of issuing origin comes from cryptographic verification with the issuer's right key and claim validation.

**2. Is a JWT with a valid signature enough to permit calling any API?** Not yet. The token must also match issuer, audience, expiration, token type, revocation status, and hold sufficient permissions for the action/resource.

**3. Why must you not automatically fetch keys from a token's `jku`?** Because URLs in unverified headers can be attacker-controlled; trusting them enables key substitution or unintended outbound requests.

**4. Can an ID token with a valid `sub` substitute for an access token?** No. ID tokens are meant for OIDC clients and have different audiences/purposes from Resource Server access tokens.

**5. Is HTTP 200 from introspection enough to trust an opaque token?** No. You must verify `active=true`, a trusted introspection source, and audience/scope/policy bindings.

**6. If `role=ADMIN` is in a validly signed JWT yet that role was removed from the database, must the API still permit access?** No. If policy requires live permissions, the API must check current entitlements or equivalent revocation controls.

**7. When a private signing key leaks, why can forged tokens still verify cleanly?** Because the attacker holds the signing key and the Resource Server still trusts the matching public key. Affected keys/issuers must be blocked.

**8. Do opaque tokens and signed JWTs inherently block bearer token replay?** No. Both can be replayed by anyone holding the token while valid; storage protections, revocation, and sender constraining are needed where appropriate.

**Remember:** **Decode to read; verify to establish origin and integrity; validate to prove context suitability; authorize to decide permissions.** Never grant access from any claim inside an unverified token. A secure Resource Server always starts from a **trusted issuer/key/introspection source**, verifies **signature or status, audience, expiration, and token type**, and only then evaluates **scope and resource permissions**. When lacking trustworthy proof, the safe decision is **deny**, never trusting freshly decoded bytes.
