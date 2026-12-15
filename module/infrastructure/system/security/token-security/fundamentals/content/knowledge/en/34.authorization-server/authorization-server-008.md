# Token Generator

## 1. What Is the Token Generator in an Authorization Server?

In the **Authorization server** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module, the **token generator** is the **Authorization Server (AS)** component responsible for **generating token values and corresponding metadata** based on client authentication outcomes, grant validation, authorization policy, and the token type to issue. A token generator can produce unpredictable **opaque** strings, assemble **JWT claims**, sign JWTs with a trusted key, set expiration times, and link tokens to authorizations/grants in the system.

Example:

~~~text
Resource owner:       Alice
OAuth client:         sales-dashboard
Authorization server: https://auth.example.test
Resource server:      orders-api
Requested scope:      orders.read
Target resource:      orders-api
~~~

After authenticating Alice and verifying client, redirect URI, PKCE, consent, and resource policy, the AS can generate a **JWT access token (AT)**:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "alice",
  "aud": ["orders-api"],
  "client_id": "sales-dashboard",
  "scope": "orders.read",
  "iat": 1893455700,
  "exp": 1893456000,
  "jti": "at-unique-id-example"
}
~~~

This is an **illustrative payload**, not a complete JWT or valid token. Real tokens require profile-compliant headers/payloads/signatures, key/algorithm trust, and **current real timestamps**—never run production using timestamps from examples.

> **Principle:** **The token generator must never make authorization decisions itself by trusting parameters sent by the client.** Prior to generation, you must have an **authenticated client, validated grant, granted scopes, permitted resource/audience, subject/actor/tenant context, and AS policy**. After generation, ensure **proper signing/randomization, persistence of required state, prevention of duplicate issuance or unauthorized reuse, secret protection, and delivery over an appropriate channel**.

The token generator is one **link** in the token issuance chain, not the entire Authorization Server. A properly signed JWT with client-chosen `aud=admin-api` is **cryptographically valid yet unauthorized**.

### 1.1. Learning Objectives

After this lesson, you will be able to:

1. Draw boundaries between **token endpoint/grant authentication**, **authorization policy**, **token generator**, **authorization persistence**, **key management**, and **Resource Server validation**.
2. Distinguish **JWT access tokens, opaque access tokens, refresh tokens, OIDC ID tokens, authorization codes**, and related credentials.
3. Design token values with **cryptographic randomness, uniqueness, signing algorithms, `kid`, issuer/audience binding, claims minimization, TTL, and token purpose**.
4. Understand how the AS issues tokens for **Authorization Code + PKCE, Client Credentials, Refresh Token, and Token Exchange** without conflating user and service identities.
5. Implement and customize Spring Authorization Server using **`OAuth2TokenGenerator`, `DelegatingOAuth2TokenGenerator`, `JwtGenerator`, `OAuth2AccessTokenGenerator`, `OAuth2RefreshTokenGenerator`, and token customizers**.
6. Analyze bugs involving **claim injection, weak randomness, key rotation, duplicate issuance, refresh-token races, resource confusion, token exfiltration, and revocation**.
7. Write positive/negative tests, fault-injection tests, and pre-production operational checks.

All `example.test` URLs, token claims, client IDs, timestamps, codes, and secrets in this lesson are **educational assumptions**. In real systems, token profiles and security parameters must be verified against the framework version, AS/RS contract, and security policy.

## 2. Where Does the Token Generator Sit in OAuth 2.0/OIDC?

### 2.1. Four Roles and Responsibility Boundaries

| Component | Primary Responsibility | What It Must Not Do |
| --- | --- | --- |
| **Resource Owner / End-User** | Authenticates and approves permissions when required by the flow | Never "mint" API permission claims themselves |
| **OAuth Client / OIDC RP** | Requests grants, performs PKCE/client auth, stores tokens by type | Never alter `aud`/`scope` and re-sign tokens like an AS |
| **Authorization Server / OP** | Checks clients/grants, enforces policy, generates and manages tokens, keys, revocation/introspection | Never grant permissions beyond approved scopes/resources |
| **Resource Server** | Validates API-appropriate tokens: issuer, signature/`active`, audience, purpose, scope, expiry, ACL | Never accept a JWT merely because it has three Base64url segments |

The token generator is an **internal AS component**. Business APIs should not invoke the token generator to "grab a token representing Alice" whenever privileges are lacking. Doing so bypasses delegation/actor/policy models and easily causes **confused deputy** vulnerabilities.

### 2.2. From Token Request to a Valid Token

~~~mermaid
flowchart LR
    CL["OAuth Client"] -->|"POST /token"| EP["Token endpoint"]
    EP --> AUTH["Client authentication + grant validation"]
    AUTH --> POL["AS authorization policy: subject, scopes, resource"]
    POL --> GEN["Token generator: value, claims, type, TTL"]
    GEN --> CRY["CSPRNG / JWT signer / KMS"]
    CRY --> DB["Authorization and token-state persistence"]
    DB --> RESP["Token response via protected channel"]
    RESP --> CL
    CL -->|"Access token"| RS["Resource Server"]
    RS -->|"JWT verification or introspection"| VAL["Issuer, audience, time, type, scope, ACL"]
~~~

The diagram illustrates **logical flow**; generation, signing, and persistence can execute within one transaction/pipeline depending on implementation. Do **not** assume the physical ordering "persist always after sign" is mandatory. The key invariant is **never returning a successful token response if grant/authorization state did not commit consistently per contract**.

### 2.3. Authenticator, Policy, Generator, and Token Validator Differ

Example token endpoint request:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <registered-confidential-client-credential>

grant_type=authorization_code&code=<one-time-code>&redirect_uri=https%3A%2F%2Fclient.example.test%2Fcallback&code_verifier=<pkce-verifier>
~~~

A secure implementation resolves in order:

1. **Client authentication:** caller is genuinely the registered confidential client, or valid public client type.
2. **Grant validation:** code is unexpired, matches client/redirect, PKCE `S256` matches, unused.
3. **Policy:** subject Alice, approved scopes/resources, tenant, consent, restrictions, and risk controls.
4. **Generation:** generate AT and other tokens if permitted by flow; attach accurate claims/type/expiry using keys/CSPRNG.
5. **Commit/state:** code is atomically consumed; grant/token records, refresh family, and revocation metadata remain consistent.
6. **Response:** return tokens in HTTPS body, `Cache-Control: no-store`; never place AT/RT in redirect URLs.

**The token generator directly handles only step 4**, yet requires **trusted inputs from steps 1–3** and coordination with steps 5 and 6. Never assign "authorize whether the user can view order 123" to a class whose job is building JWTs.

### 2.4. Not Every Grant Has a User

With `grant_type=client_credentials`, the AS issues an AT for a **machine client/service principal**. Never fabricate `sub=alice` or `roles=user-admin` from client request parameters. If the system uses `sub` for service identities, that is a specific profile/issuer policy; the Resource Server must distinguish user-delegated from app-only authorities.

With OAuth Token Exchange (RFC 8693), subject/actor can be preserved or changed according to **AS delegation policy**, not client-chosen `subject_token`/`requested_subject` strings. The token generator receives an **approved decision**, never turning token exchange into arbitrary identity minting.

## 3. Token Types: The Generator Must Know Which Credential It Is Building

### 3.1. Comparison Table

| Credential Type | Creator / Consumer | Typical Representation | Purpose / Lifecycle |
| --- | --- | --- | --- |
| **OAuth access token (JWT)** | AS issues, RS consumes | JWS JWT with `iss`/`aud`/`scope`/`exp` and proper profile | For API matching resource; short TTL, offline JWT validation/revocation trade-offs |
| **OAuth access token (opaque)** | AS issues, RS queries AS | Random string referencing server-side token state | AS governs metadata/revocation; RS introspects (`active`/audience/scope) |
| **Refresh token** | AS issues, **client** holds/sends to AS | Typically random opaque; format may vary by AS | Obtains new ATs per approved grant; rotation/family/reuse detection/revocation |
| **OIDC ID token** | OP issues, OIDC RP verifies | JWT authentication assertion | Confirms login event/subject, `aud=client_id`, `nonce` when used; **never call business APIs** |
| **Authorization code** | AS issues, client exchanges at token endpoint | Random opaque, short TTL | **Single-use**; client/redirect/PKCE binding; not a bearer AT |
| **Device/user code** | AS issues in Device Authorization Grant | Random code formatted per UX policy | Binds device authorization transaction; polling interval/expiry and single grant issuance |
| **Client assertion JWT** | Client creates, AS verifies | Signed JWT with `iss/sub=client_id`, `aud=token_endpoint` | Authenticates client at AS; **not an AT issued by AS for RS** |
| **DPoP proof JWT** | Client creates, AS/RS verifies | Per-request signed proof, `jti`/`iat`/`htm`/`htu` | Proves sender key possession; **not an AT** |

Narrowly speaking, the token generator in Spring Authorization Server mainly handles AS-issued OAuth tokens (authorization code/AT/RT/ID token depending on flow, generator implementation, and version). **Client assertions and DPoP proofs are not generated by the AS for the client**; they appear in the table to prevent confusing JWTs that look structurally similar.

### 3.2. Opaque Does Not Mean Weak; JWT Does Not Mean Superior

**Opaque AT:**

- Value can be a high-entropy random reference, revealing no claims to the holder.
- AS stores metadata and revocation state; RS relies on trusted introspection or an AS-mediated contract.
- Supports near-real-time revocation bounded by **cache freshness and AS availability**; does not guarantee instant revocation across all RSs by magic.

**JWT AT:**

- RS can verify signatures/expiration offline via trusted JWKS.
- Reduces network introspection, yet **claims can become stale** until `exp` without denylists/session checks.
- JWT payload **Base64url encoding is not encryption**; any holder can decode claims unless JWE is used.
- Must verify signature/issuer/audience/type/expiry/scope/ACL; a valid signature alone does not grant permissions.

Choose based on **latency, AS availability, privacy, key distribution, token size, revocation SLA, partner integrations, and threat model**—never slogans like "JWT is always faster" or "opaque is always safer."

### 3.3. OIDC ID Tokens Do Not Replace OAuth Access Tokens

An OIDC login may return both:

~~~json
{
  "access_token": "<AT-for-orders-api>",
  "id_token": "<ID-token-for-sales-dashboard>",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "openid orders.read"
}
~~~

The token generator must **build two tokens under two distinct profiles**:

~~~text
ID token audience = client_id / RP.
Access token audience = intended resource server.
~~~

An OIDC ID token may include `auth_time`, `nonce`, `amr`/`acr` where applicable; never attach API `orders.write` to an ID token for Resource Server consumption. Resource APIs must reject ID tokens sent in `Authorization: Bearer`.

### 3.4. JWT Access Token Profile and Explicit Typing

Per **RFC 9068 JWT Profile for OAuth 2.0 Access Tokens**, a JWT AT uses the `typ` header carrying `at+jwt` or an equivalent standard media type:

~~~json
{
  "alg": "RS256",
  "kid": "as-signing-key-2026",
  "typ": "at+jwt"
}
~~~

JWT header/payload must be signed with the exact AS private key and verified at the RS using the trusted issuer keyset. **`typ` mitigates cross-JWT confusion** (RFC 8725), yet does not replace `aud`, `iss`, and scope checks. Not all legacy JWT ATs implement RFC 9068; **protecting token purpose requires dedicated validators/profiles with clear contracts**, not accepting every JWT signed with the same key.

## 4. Security Invariants the Token Generator Must Uphold

### 4.1. Invariant Checklist

A valid AS-issued token must guarantee:

~~~text
The trusted AS authenticated the client (when required).
The grant type was permitted for that registered client.
The supplied grant/credential was valid and not reused illegally.
The subject/actor identity was derived from verified context.
Granted scopes subset of approved policy for client, user/service, target.
Audience/resource binding was approved, not client-invented.
Token purpose/profile is explicit and mutually non-confusable.
Issuer, audience, timestamps, lifetime, token ID and holder binding
  meet the chosen JWT/opaque/RT/ID-token profile.
Cryptographic signing / random generation is secure.
Issued state is persisted or intrinsically verifiable as required.
No duplicate redemption or refresh-token family resurrection occurs.
Token values are returned only to authorized client over secure channel.
~~~

**Subset relation:** granted scopes must never exceed approved policy. If the user approved only `orders.read`, the AS must not mint `orders.admin` from a `scope` parameter sent at the token endpoint.

### 4.2. Checks Live at Different Layers

| Condition | Primary Enforcement Point | Why Not Put Everything Inside the Token Generator? |
| --- | --- | --- |
| Client secret/`private_key_jwt`/mTLS | Token endpoint/client authentication | Generator does not directly verify browser/client credentials to trust them |
| Single-use code, redirect URI, PKCE | Authorization-code grant provider + state store | Requires transactional/atomic consumption, not just claim construction |
| User consent/admin policy/tenant rights | AS authorization policy | Prevent customizers from inventing `scope=admin` |
| Token type, `aud`/`iss`/expiry/claims | Generator + profile policy | Generator receives approved context and builds compliant tokens |
| Key operations/randomness | Crypto provider/JWK/KMS/HSM | Never embed private keys inside business controllers |
| Refresh-token rotation/replay | Grant provider + durable token-family store | New generation must tie into atomic lifecycle |
| Audience/scope/object ACL | Resource Server | A valid AT does not itself prove the user may read a specific record |
| Revocation/introspection | AS token-state service + RS cache policy | Signing a JWT does not update permissions that change afterward |

### 4.3. Fail Closed When Trusted Context Is Missing

If the AS cannot determine an approved target audience, tenant binding, signing key, authorization record, client authentication, or grant state, it **must never** issue a token with:

~~~json
{
  "aud": ["*"],
  "scope": "admin",
  "exp": 9999999999
}
~~~

to "avoid downtime." A generator lacking trusted context must **refuse issuance / throw a controlled error** or apply an explicitly approved, documented policy—never broad permissive defaults.

## 5. Permitted Inputs: Token Generation Context

### 5.1. Context Is Not a "Copy of the HTTP Request"

A trusted **generation context** should be assembled only after the AS has **authenticated and authorized**. Example model:

~~~json
{
  "issuer": "https://auth.example.test",
  "registered_client": "sales-dashboard",
  "validated_grant_type": "authorization_code",
  "authenticated_subject": "alice",
  "authorized_scopes": ["openid", "orders.read"],
  "approved_audience": ["orders-api"],
  "tenant": "company-a",
  "consent_reference": "consent-record-ref",
  "authorization_reference": "grant-record-ref",
  "token_type_requested": "access_token",
  "authentication_context": "verified-by-AS",
  "policy_version": "v8"
}
~~~

This is an **application-specific pseudomodel**, not a mandatory OAuth/Spring schema. Every field's value must come from **trusted grant state/registration/server policy**. Never do this:

~~~java
// Anti-pattern: client input is not an authorization decision.
String audience = request.getParameter("audience");
String scopes = request.getParameter("scope");
return signJwt(audience, scopes, request.getParameter("sub"));
~~~

The caller may request scopes/resources, yet **the AS decides granted scopes and allowed audiences**. Likewise, user `sub` must come from validated user authentication/grant, not `?sub=admin`.

### 5.2. Distinguishing Request, Approved Grant, and Issued Token

| Information | Client Can Request | AS Must Approve | Generator Reads From |
| --- | --- | --- | --- |
| `scope` | `orders.read orders.write` | Only `orders.read` allowed by user/client | Authorized scope set |
| `resource` / audience | `payments-api` | Client allowed only `orders-api` → reject | Approved resource target |
| `sub` | Cannot arbitrarily specify for delegated user | Authenticated user/session or token exchange policy | Verified subject/actor |
| `client_id` | Registered identifier | Valid client auth/binding | Registered/authenticated client |
| `tenant` | May be a routing hint | Policy checks grant and subject tenant membership | Trusted tenant identity |
| `expires_in` | Has no right to request infinite lifetime | AS/token policy sets TTL | `TokenSettings`/policy |
| `cnf` key binding | DPoP key/mTLS certificate per profile | AS verifies proof and binding | Verified holder public key/fingerprint |

If a client asks for `orders.write` while permitted only `orders.read`, the AS may **narrow** scopes when allowed by contract or reject per policy, never granting write scope. If a client requests an unpermitted resource, normally reject or apply explicit resource policy; never silently emit `aud=*`.

### 5.3. Claims Must Be Namespaced and Semantically Verified

The AS may include custom claims such as `tenant_id`, `department`, `roles`. Such claims require:

- **Clear ownership:** which system is the authoritative source, and when claims update or get revoked.
- **Schema and cardinality:** string, list, URI, enum; never let users inject arbitrary JSON.
- **Audience scoping:** include claims only when the target resource needs them; avoid leaking PII to every API.
- **Lifetime:** fast-changing attributes (roles, groups, subscriptions) can go stale until `exp`.
- **Authorization contract:** is the RS permitted to treat the claim as authority or merely UI display?

For instance, `roles=["admin"]` in a token is invalid if copied from a client request. Role policies must originate from the AS/domain authority, and the RS must still check object/tenant ACLs against live records.

### 5.4. Generation Context Is Not Unconditional Privilege

Even if the AS grants `scope=orders.read`, the RS must still check whether Alice is allowed to view **order 123**. The token generator does not replace order-management business logic; it constrains **where the token can be presented**, not which specific records belong to whom.

## 6. Generating Opaque Tokens and Secret Codes: Entropy, Uniqueness, Lookup

### 6.1. An Opaque Token Is a **Bearer Secret**

Suppose an opaque AT is:

~~~text
AT-EXAMPLE-MAuN8b99xJ42t-opaque-reference
~~~

The AS may map it to:

~~~text
token fingerprint:  <protected-token-lookup-key>
client:             sales-dashboard
subject:            alice
audience:           orders-api
scope:              orders.read
issued at:          10:00:00
expires at:         10:05:00
revoked:            false
purpose:            ACCESS_TOKEN
~~~

**Never use token values as public database IDs or log correlation keys.** Anyone holding an active opaque token can present it to the RS; **an unreadable format does not stop it from being a bearer credential**.

### 6.2. Use a CSPRNG, Never Predictable UUIDs or Weak PRNGs

Opaque bearer references need enough entropy to defeat guessing/brute force. Java 17 example:

~~~java
import java.security.SecureRandom;
import java.util.Base64;

public final class OpaqueTokenValueFactory {
    private static final SecureRandom RANDOM =
            new SecureRandom();

    public static String nextValue() {
        byte[] bytes = new byte[32]; // 256 bits of random material
        RANDOM.nextBytes(bytes);
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(bytes);
    }
}
~~~

This is an **illustrative random bearer secret factory**, not a full `OAuth2TokenGenerator` implementation. 32 bytes from `SecureRandom` yield roughly 256 bits of entropy when backed by a proper entropy source; **no single 32-byte length is mandated across all OAuth tokens**. Framework token generators should use vetted CSPRNGs with strength matching the threat model/profile.

**Avoid:**

~~~java
// Predictable, unsafe examples. Do not use:
String tokenA = Long.toString(System.currentTimeMillis());
String tokenB = Integer.toString(new java.util.Random().nextInt());
String tokenC = "token-" + userId + "-" + sequence.incrementAndGet();
~~~

Timestamps, counters, usernames, or non-cryptographic PRNGs make tokens predictable and enumerable. **UUIDv4** uses randomness for uniqueness yet does not automatically guarantee sufficient entropy for every secret lifecycle; verify exact implementations and random bit counts.

### 6.3. Entropy Differs From Uniqueness and Collision Handling

Two independent requirements:

1. **Unpredictability:** attackers cannot guess the next token.
2. **Uniqueness:** no two valid records accidentally share a token value/lookup key.

A strong CSPRNG makes collisions exceedingly rare, yet never replaces **unique database constraints** and safe collision handling. If code reuses or collides on a token value and overwrites Alice's record with Bob's metadata, **cross-user token substitution** can result.

### 6.4. Storing Token References Safely

A design may store:

~~~text
token_lookup_key = HMAC-SHA256(server_secret, raw_token)
authorization_ref = grant-record-384
purpose = ACCESS_TOKEN
expires_at = server-controlled timestamp
status = ACTIVE
~~~

HMAC lookup is a **design choice**, not an RFC requirement. When storing hashes/HMACs:

- Match only the **exact full token**, never substring/prefix lookups.
- Protect the HMAC secret and lookup store against side channels/probing.
- Define how to rotate the lookup secret without breaking active tokens, or maintain a migration/dual-key policy.
- Never replace JWT signature verification by HMAC-ing a token value and pretending JWT verification occurred; this is strictly **state lookup for opaque bearers**.
- Never log raw tokens, HMAC keys, or full lookup values.

### 6.5. Device/User Codes Have Different Constraints Than Opaque ATs

**Device codes** and **user codes** in RFC 8628 both tie to a device authorization transaction, yet user codes are **typed by humans** and have UX/length constraints. Because user-code entropy may be lower than opaque ATs, the AS must enforce **expiry, rate limiting, polling intervals, binding, verification UI, and abuse detection**. Never treat an easy-to-type user code like a long-lived bearer AT.

### 6.6. Token Values Must Not Leak in Logs or URLs

Once issued, the client receives tokens in the token endpoint response body over TLS:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<opaque-reference>",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "orders.read"
}
~~~

This is an **illustrative response body**. Never put AT/RTs in `Location: /home?token=...`, app URL fragments, or media download query strings; token endpoint responses must also be scrubbed in proxies/APM. `Cache-Control: no-store` is essential yet does not replace TLS, storage isolation, and client authentication.

## 7. Generating JWTs: JWS, Key Material, `kid`, and KMS/HSM

### 7.1. A JWT Has Three Parts, Yet **Signatures Must Be Verified**

JWT JWS Compact Serialization:

~~~text
BASE64URL(protected_header) . BASE64URL(payload) . BASE64URL(signature)
~~~

The token generator constructs header/payload and signs with a **private signing key** or symmetric secret per algorithm/key profile. The Resource Server must pick the **trusted issuer keyset**, verify the JWS signature, token type/purpose, and audience/timestamps/scope. Never simply `Base64.decode(jwt)` and trust `sub` or `roles`.

### 7.2. JWS Does Not Encrypt Claims

Example payload:

~~~json
{
  "sub": "alice",
  "department": "payroll",
  "salary": 80000,
  "aud": "orders-api"
}
~~~

Any holder of a JWT can decode the Base64url payload. Therefore, **never embed salaries, addresses, national IDs, health data, secrets, or unnecessary internal roles inside a JWT AT**. A **signed** JWT guarantees integrity/authenticity, not payload confidentiality. When confidentiality is truly required, evaluate **JWE** or opaque references per AS/RS contract, without assuming JWE solves audience/authorization by itself.

### 7.3. Choosing Algorithms and Keys Per Trust Contract

The AS may use approved JWS algorithms such as RSA-PSS, RS256, ES256, or EdDSA depending on library/RS compatibility. Example:

~~~json
{
  "alg": "RS256",
  "kid": "2026-rotated-key-01",
  "typ": "at+jwt"
}
~~~

**Never:**

- Trust `alg=none` or switch JWS algorithms based on client parameters.
- Use an RSA public key as an HMAC secret in a verifier mixing algorithm families.
- Follow `jku`/`x5u` from an unverified JWT header to fetch an attacker's JWKS/SSRF target.
- Assume `kid` is a URL or globally unique identity; `kid` only selects a key within a **trusted issuer-specific keyset**.
- Hardcode the same static HMAC secret across source repos/CI/browser apps.

### 7.4. JWK/JWKS and Private/Public Keys

Common model:

~~~text
AS:
  private signing key (restricted / KMS or HSM)
  public verification key(s) published in trusted JWKS

RS:
  expected issuer configured
  JWKS endpoint trusted via issuer metadata/configuration
  verify signature with public key(s)
  check aud/type/scope/expiry and domain ACL
~~~

Public JWKS **must never** contain private RSA `d/p/q` or symmetric secret `k`. The AS may publish multiple keys during rotation windows; each token carries a `kid` pointing to the active signing key. **Not every AS is required to use KMS/HSM**, yet production demands key governance, restricted access, backups, rotation, audits, and incident response.

### 7.5. Signing Key Rotation Requires Overlap

Example:

~~~text
T0: AS signs AT with K-old, kid=old.
T1: AS publishes K-new public key in JWKS.
T2: AS begins signing new AT with K-new, kid=new.
T3: RS caches refresh trusted JWKS and verifies both old/new tokens.
T4: Once no valid old tokens depend on K-old (plus cache/skew),
    AS can retire public old key according to policy.
~~~

Do not delete K-old too early and break valid AT verification at RSs, yet do not retain compromised keys indefinitely. Cache TTL, token lifetime, and clock skew form the **rotation overlap budget**; on key compromise, prioritize the incident plan, revocation/denylisting, and emergency key replacement rather than always waiting for tokens to expire.

### 7.6. KMS/HSM Latency and Failure Modes

When signing JWTs via remote KMS/HSM:

- Pin or allowlist key IDs/algorithms/permissions.
- Never fall back to "signing with a test key" on KMS timeouts.
- Never log raw JWTs/signing inputs containing PII or confidential private key references.
- Bound signing concurrency/timeouts and retry safely per token issuance state.
- Never mint two sets of tokens merely because a signing response dropped and the request retried.
- Monitor signing errors/latency/key rotation and RS JWKS readiness.

Systems must separate **signing succeeded** from **grant/authorization commit succeeded**. Signing a JWT when token state fails to persist can leak unauthorized tokens if emitted prior to transaction commit; define clear consistency rules per token type.

### 7.7. Self-Contained JWTs Do Not Guarantee Instant Revocation

An RS verifying JWTs offline may continue accepting ATs until `exp` even after the AS revokes the grant/RT, unless the RS uses denylists/session-state checks or other mechanisms. The token generator cannot "alter the signature of an already-issued JWT" after logout. Design **AT TTL and revocation SLAs** jointly across AS/RS; opaque introspection carries different latency/caching trade-offs.

## 8. Meaningful JWT Claims: Issuer, Audience, Scope, Type, Subject

### 8.1. Claims Cannot Be Picked Arbitrarily

An OAuth JWT AT per profile:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "alice",
  "aud": ["orders-api"],
  "client_id": "sales-dashboard",
  "scope": "orders.read",
  "iat": 1893455700,
  "nbf": 1893455700,
  "exp": 1893456000,
  "jti": "at-unique-8fd3"
}
~~~

| Claim | Meaning | Required Trusted Source | What Must the RS Do? |
| --- | --- | --- | --- |
| `iss` | AS that issued the token | Configured AS issuer | Exact expected issuer allowlist |
| `sub` | Token subject per AS profile | Verified user/service identity/grant | Never confuse user with client; map to domain principal |
| `aud` | Intended resource(s) | Approved resource policy | **Expected audience of this specific RS** |
| `client_id` | OAuth client receiving token | Registered/authenticated client | Enforce client/partner policies if needed |
| `scope` | Granted OAuth capabilities | AS approval/consent/scope policy | Exact scope matching + domain ACL |
| `iat` | Issuance timestamp | AS trusted clock | Sanity/age checks per profile |
| `nbf` | Not-before timestamp | AS trusted clock | Reject tokens before valid window |
| `exp` | Expiry timestamp | AS token lifetime policy | Reject expired; bounded skew |
| `jti` | Token identifier | AS unique generator | Correlation/replay-denylist if designed; not a secret |
| `cnf` | Sender-constrained key/cert binding | AS validated DPoP/mTLS context | Verify holder proof/cert when token is bound |
| `tenant_id` (custom) | Tenant domain | Trusted AS/tenant service | Match against resource/record tenant; never trust client headers |

Under RFC 9068, certain claims are **required** for the JWT AT profile. The table above is general; **not** every token type contains all of them or always requires `scope`/`nbf` across all profiles. AS and RS must agree on the **exact profile and required claims**, particularly when migrating from legacy JWTs to RFC 9068.

### 8.2. `iss` Must Be Consistent and Stable

The issuer must have a canonical value matching metadata and RS trust configuration. Never issue JWTs with:

~~~text
iss = http://localhost:9000   (in production)
~~~

merely because the AS container saw `Host: localhost` behind a reverse proxy. Configure/route the issuer reliably rather than reading untrusted `Host`/`X-Forwarded-Host` headers. The RS must validate the exact issuer (per parser/profile) and fetch JWKS belonging to that issuer.

### 8.3. `aud` Is Recipient Binding, Not an Arbitrary Hostname

If the AS issues an AT for `orders-api`, a token intended for `payments-api` **must not** be accepted at orders. If the AS intentionally issues multi-audience tokens, participating RSs must verify exact membership and assess blast radius. A client sending `resource=admin-api` does not allow the generator to emit `aud=admin-api`; it must pass resource policy.

### 8.4. `scope` Is Not Object Permission and Does Not Replace `aud`

~~~text
AT-1: aud=orders-api, scope=orders.read
AT-2: aud=payments-api, scope=orders.read
~~~

Orders accepts AT-1 only when all other checks pass. If Alice reads Bob's order in the same tenant, **`orders.read` alone does not prove ownership/entitlement**; the RS must still check ACLs. Never use substring matching (`scope.contains("read")`); parse scopes into a **set** with exact names.

### 8.5. `sub` in App-Only vs. User-Delegated Access

Never assume `sub` is always a user's email:

~~~text
Authorization Code:
  user-delegated subject = alice
  client_id = sales-dashboard

Client Credentials:
  app/service subject = sync-worker (profile-dependent)
  client_id = inventory-sync
  no resource owner Alice
~~~

RS/AS need clear models for `grant_type`/client identity/actor claims. A machine token may authorize machine-only operations without holding user entitlements or impersonation rights.

### 8.6. Claim Injection and Tenant Escalation

Attack:

~~~http
POST /oauth2/token HTTP/1.1
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders.read&tenant_id=company-b&sub=admin
~~~

If a customizer reads `request.getParameter("tenant_id")` and `sub` into the JWT, the attacker gets a validly signed token impersonating another tenant/admin.

**Defense:** the token generator sources `tenant_id`, service subject, and granted scopes from **trusted registration/authorization policy**; client request parameters serve strictly as **reviewed proposals**, never claim sources.

### 8.7. `jti` and Token Replay

A random/unique `jti` helps track JWTs or build denylists in some systems. However:

- `jti` **does not prevent bearer token replay** unless the RS enforces sender constraints or replay tracking.
- A copied JWT AT carrying a `jti` can still be replayed repeatedly within its TTL under bearer semantics.
- If defending replay with a denylist, ensure store freshness/expiry and avoid cross-issuer `jti` collisions.
- Never use `jti` as a refresh-token rotation identifier without an explicit family/grant design.

## 9. Lifetimes: Token TTL and Clock Safety

### 9.1. Timestamps

The token generator typically computes:

\[
\text{expiresAt} = \text{issuedAt} + \text{configuredLifetime}
\]

For JWTs:

\[
\texttt{exp} > \texttt{iat}
\]

This is the **baseline model**; not every token type uses `iat` identically; expiration/grant policy must align with the token profile and AS/RS clocks. Use a **trusted server clock** and overflow-safe duration arithmetic; never accept arbitrary `expires_in=999999999` from clients.

### 9.2. TTLs of Different Token Types

| Token | Typical TTL Choice | Notes |
| --- | --- | --- |
| Authorization code | Very short; RFC 6749 recommends max **10 minutes** | **Single-use** even before expiry |
| OAuth access token | Short per risk/AS/client/resource policy | Balances API latency vs. exposure/revocation window |
| Refresh token | Longer than AT when issued | Rotation/reuse detection, absolute/inactivity lifetime, and revocation |
| OIDC ID token | Per OP/RP authentication policy | Not automatically equal to AT TTL; check `nonce`/`auth_time` per flow |
| Device code | Per device grant policy/`expires_in` | Polling interval, approval deadline, no grant replay |
| User code | Per device transaction | Human-entered; online guessing rate limits |

**No single TTL fits all applications.** The 5-minute AT / 8-hour RT in the Java examples are illustrative only. High-risk financial APIs may need fast step-up/revocation; low-risk internal tools have different profiles.

### 9.3. Clock Skew Must Be Bounded

AS and RS clocks can drift by a few seconds. An RS typically permits bounded clock skew when verifying `exp`/`nbf`, yet must never widen skew so far that long-expired tokens remain accepted.

Tests to include:

~~~text
AT issued at 10:00:00
AT expires at 10:05:00

10:04:59 → time-valid if all other checks pass
10:05:00 → expired by strict exp semantics, subject to bounded skew
10:07:00 → reject under short skew budget
~~~

If the AS clock jumps backward or `exp ≤ iat`, the generator must fail/protect the profile rather than issuing infinite tokens. Check timezones, epoch units (seconds vs. milliseconds), integer overflow, and maximum duration caps.

### 9.4. Absolute/Inactivity TTLs on Refresh Tokens

Refresh rotation does not mean a grant lives forever. A policy may enforce:

~~~text
Refresh token family created: 2026-11-23 00:00 UTC.
Absolute grant expiry:        2026-11-30 00:00 UTC.
Inactivity timeout:           24 hours.
AT lifetime:                  5 minutes.
RT rotation:                  enabled.
~~~

Each newly rotated RT must not extend absolute expiry indefinitely if policy forbids it. The AS must track server-side family/grant expiration alongside individual token `exp`. When users log out or withdraw consent, revocation policy must apply to the related family/grant; clients cannot "renew an RT" by reusing an old token.

### 9.5. TTL and Key Rotation

A JWT AT signed with K-old needs key verification until expiration under overlap policy. When increasing AT TTL from 5 minutes to 2 hours, the team must re-evaluate:

- JWKS rotation overlap.
- RS/cache refresh timings.
- Blast radius if an AT leaks.
- Revocation SLA and logout semantics.
- Stale roles/tenant claims.

**Changing generator TTLs changes the security contract**, not just performance tuning.

## 10. Issuing Tokens by Grant: Code, Client Credentials, Refresh, and Token Exchange

### 10.1. Authorization Code + PKCE

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Alice / Browser
    participant RP as sales-dashboard / OAuth Client
    participant AS as Authorization Server
    participant DB as Grant and token store
    RP->>RP: Generate state, PKCE verifier/challenge
    RP-->>U: 302 to /authorize
    U->>AS: Authorize request + S256 challenge
    AS->>AS: Authenticate Alice, consent, resource policy
    AS->>DB: Store authorization code binding client/redirect/PKCE
    AS-->>U: Callback with code C1
    U->>RP: code=C1 and state
    RP->>AS: POST /token C1, verifier, client auth
    AS->>DB: Check C1 and atomic single-use redemption
    AS->>AS: Generate AT (+ ID token/RT when allowed)
    AS->>DB: Commit authorization/token state consistently
    AS-->>RP: Token response once
~~~

**Security invariants:**

- `code` has short TTL and single use; AS binds client/redirect/PKCE `S256`.
- User subject and scopes come from the original authorization grant, **never** modified at the token endpoint.
- AT is issued for the exact resource/audience; ID token if OIDC `openid` and conditions pass.
- RT depends on client/grant/policy, not mandatory on every code exchange.
- Two concurrent requests redeeming the same code: **at most one successful redemption**; no double minting.

### 10.2. Client Credentials (Machine-to-Machine)

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <registered-service-client-auth>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory.read
~~~

The AS authenticates the service client, applies client registration/scopes/resource policy, and issues an AT for the machine identity. **Do not issue an RT in the Client Credentials Grant per RFC 6749 §4.4.3: "A refresh token SHOULD NOT be included."** If a vendor extension defines a different lifecycle, understand that explicit contract rather than treating RTs as default. Never set Alice as `sub` on a machine grant.

### 10.3. Refresh Token Grant

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <registered-client-auth>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<current-rt>
~~~

The AS must:

1. Authenticate/bind client and RT/grant per policy.
2. Verify RT is active and not expired/revoked/reused against family policy.
3. Re-enforce scope/resource/consent/policy; never grant new permissions beyond the approved grant.
4. Issue a new AT; if rotation is enabled, issue a new RT and **atomically invalidate the old RT**.
5. Persist updated grant/family state, preventing the old RT from being reused.

Never invoke the generator to "mint a new RT" while skipping **reuse detection**. If an RT is stolen/replayed, revoke/quarantine the token family per Security BCP and AS policy.

### 10.4. OAuth Token Exchange (RFC 8693)

A service needing an audience-bound token for a downstream call may use token exchange when supported by the AS:

~~~text
Caller service-a holds AT aud=service-a, subject=alice.
Service-a requests token exchange for resource service-b.
AS validates subject token, caller/actor, target, scopes/policy.
Generator issues NEW AT aud=service-b with constrained authority.
~~~

If the caller sends `requested_token_type=...`/`resource=admin-api`/`scope=admin.write`, the AS issues strictly per **approved token exchange policy**, never copying subject token claims blindly or escalating privileges via service trust. Subject/actor semantics must remain clear without arbitrary impersonation.

### 10.5. Device Authorization Grant and the Generator

Per RFC 8628, the AS can generate a **device code** and **user code** so users complete authentication on another device. Device codes bind to the client/device transaction, expiry, and polling rate; user codes need human-friendly formatting and online guessing defenses.

After user approval, valid device polling leads to **one authorization grant/token issuance**, never issuing unlimited ATs if multiple polling requests race. `authorization_pending`/`slow_down`/`expired_token` and `access_denied` are **device grant protocol outcomes**; the generator only creates tokens once the grant is authorized.

### 10.6. Do Not Confuse Refresh With Replaying Authorization Codes

After a successful Code Flow:

~~~text
Code C1 → consumed permanently.
RT R1   → may refresh AT later according to policy.
~~~

The client **must never** reuse C1 when the AT expires. If the token endpoint times out after the AS commits issuance, replaying C1 is not an "idempotent retry returning identical tokens"; the AS must reject reused codes. The client may have to initiate a **new authorization transaction** if tokens did not arrive and no approved safe recovery contract exists.

## 11. Spring Authorization Server: `OAuth2TokenGenerator` and Related Components

Spring Authorization Server (SAS) models token creation with **`OAuth2TokenGenerator<T extends OAuth2Token>`** driven by `OAuth2TokenContext`. In SAS versions providing these APIs, common implementations include:

| Spring Authorization Server Component | Function | Notes |
| --- | --- | --- |
| `OAuth2TokenGenerator` | Contract for generating tokens from generation context | Not a token endpoint or grant validator |
| `DelegatingOAuth2TokenGenerator` | Tries generators sequentially for the matching token type/context | Order/format governs which generator produces the token |
| `JwtGenerator` | Generates JWTs via `JwtEncoder`, typically for self-contained ATs and OIDC ID tokens | Signs JWS with right key/`typ`/profile using approved claims only |
| `OAuth2AccessTokenGenerator` | Generates OAuth access tokens, typically for reference/opaque ATs | Supports claims customizer for access token metadata |
| `OAuth2RefreshTokenGenerator` | Generates refresh tokens | Rotation/grant lifecycle remains coordinated by provider/authorization service |
| `OAuth2AuthorizationCodeGenerator` | Generates authorization codes if supported by SAS version | Single-use/PKCE/expiry span the full authorization flow |
| `JwtEncodingContext` | Context for `JwtGenerator` and `OAuth2TokenCustomizer<JwtEncodingContext>` | Customizes JWS headers/claims by token type |
| `OAuth2TokenClaimsContext` | Context for `OAuth2AccessTokenGenerator` customizers | Customizes reference AT claims metadata per contract |
| `OAuth2AuthorizationService` | Saves/retrieves authorization and token state | Crucial for replay/revocation/refresh lifecycles |
| `RegisteredClientRepository` | Client registrations, grants, redirect URIs, scopes, token settings | Never allow browsers to supply registration metadata |

**Version note:** API class names, builder methods, and default token generator chains vary across SAS versions. Check documentation for your running version and run integration tests rather than assuming a compiling snippet secures the entire flow.

### 11.1. Logical Flow of `DelegatingOAuth2TokenGenerator`

~~~mermaid
flowchart TD
    C["Validated OAuth2TokenContext"] --> D["DelegatingOAuth2TokenGenerator"]
    D --> J["JwtGenerator"]
    J -->|"Can generate JWT for context"| JW["Signed JWT AT / OIDC ID token"]
    J -->|"Not applicable"| A["OAuth2AccessTokenGenerator"]
    A -->|"Reference AT context"| OPQ["Opaque AT"]
    A -->|"Not applicable"| R["OAuth2RefreshTokenGenerator"]
    R -->|"Refresh context"| RT["Refresh token"]
    R -->|"No supported generator"| ERR["Generation fails; no token issuance"]
~~~

This diagram illustrates **delegation** capability; do not assume every request runs through JWT, then opaque, then refresh in that exact sequence across all SAS versions/configs. Each generator returns a **token** or `null` if the context/token type does not apply; if no generator supports it, the flow must fail rather than emitting generic untyped credentials.

### 11.2. `RegisteredClient` Governs Grants and Token Formats

Java/Spring Authorization Server sample:

~~~java
import java.time.Duration;
import java.util.UUID;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.oauth2.core.AuthorizationGrantType;
import org.springframework.security.oauth2.core.ClientAuthenticationMethod;
import org.springframework.security.oauth2.server.authorization.settings.OAuth2TokenFormat;
import org.springframework.security.oauth2.server.authorization.client.RegisteredClient;
import org.springframework.security.oauth2.server.authorization.settings.ClientSettings;
import org.springframework.security.oauth2.server.authorization.settings.TokenSettings;

final class SalesDashboardRegistration {
    static RegisteredClient create(
            PasswordEncoder encoder, String secretFromVault) {

        return RegisteredClient.withId(UUID.randomUUID().toString())
                .clientId("sales-dashboard")
                .clientSecret(encoder.encode(secretFromVault))
                .clientAuthenticationMethod(
                        ClientAuthenticationMethod.CLIENT_SECRET_BASIC)
                .authorizationGrantType(
                        AuthorizationGrantType.AUTHORIZATION_CODE)
                .authorizationGrantType(
                        AuthorizationGrantType.REFRESH_TOKEN)
                .redirectUri("https://client.example.test/callback")
                .scope("openid")
                .scope("orders.read")
                .clientSettings(ClientSettings.builder()
                        .requireProofKey(true)
                        .requireAuthorizationConsent(true)
                        .build())
                .tokenSettings(TokenSettings.builder()
                        .authorizationCodeTimeToLive(
                                Duration.ofMinutes(2))
                        .accessTokenTimeToLive(
                                Duration.ofMinutes(5))
                        .refreshTokenTimeToLive(
                                Duration.ofHours(8))
                        .reuseRefreshTokens(false)
                        .accessTokenFormat(
                                OAuth2TokenFormat.SELF_CONTAINED)
                        .build())
                .build();
    }
}
~~~

**Explanation:**

- `client_secret_basic` is **client authentication** for a confidential client; real secrets must come from a secret manager, never hardcoded or logged.
- `requireProofKey(true)` requires PKCE per client config; AS/client must actually support `S256` and verify authorization requests/token exchanges.
- `authorizationCodeTimeToLive` sets code TTL per API/version; codes remain **single-use**.
- `accessTokenFormat(SELF_CONTAINED)` sets the AT **format**, without itself configuring JWKS signers, audiences/claims, or revocation.
- `reuseRefreshTokens(false)` relates to rotation behavior, **not replacing** transactionally safe RT family reuse detection.
- `requireAuthorizationConsent(true)` enables user consent, **never letting customizers inject extra scopes**.

**You also need** `RegisteredClientRepository`, password encoder, `JWKSource`, authorization service, and version-appropriate server security filters; this snippet builds registration only. If the client is a public SPA/native app, do not embed static secrets in JS/apps—use `NONE` client authentication, Code+PKCE, and an appropriate redirect URI profile.

### 11.3. Choosing Opaque Access Tokens

For clients/resources needing introspection, the AS can register:

~~~java
.tokenSettings(TokenSettings.builder()
        .accessTokenFormat(OAuth2TokenFormat.REFERENCE)
        .accessTokenTimeToLive(Duration.ofMinutes(5))
        .refreshTokenTimeToLive(Duration.ofHours(8))
        .reuseRefreshTokens(false)
        .build())
~~~

This is a **method chain inside a `RegisteredClient` builder**, not a standalone class/file. `REFERENCE` typically triggers the reference/opaque AT generator when the chain is wired properly; verify that the AS persists/serves introspection metadata and that the RS authenticates to the endpoint and validates `active`/audience/scope/token purpose.

### 11.4. `JwtEncoder` and Key Material

Conceptual wiring:

~~~java
import com.nimbusds.jose.proc.SecurityContext;
import com.nimbusds.jose.jwk.source.JWKSource;
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.jwt.JwtEncoder;
import org.springframework.security.oauth2.jwt.NimbusJwtEncoder;

@Bean
JwtEncoder jwtEncoder(
        JWKSource<SecurityContext> trustedSigningJwkSource) {
    return new NimbusJwtEncoder(trustedSigningJwkSource);
}
~~~

**Never build `JWKSource` with hardcoded keys in production.** The source must hold signing authority, key lifecycles, and proper JWKS publication. KMS/HSM integration may require a custom `JwtEncoder` and remote signing policy; Nimbus `JWKSource` is not strictly mandatory if using another architecture, yet AS/RS still require compatible signature algorithms, `kid`, and trusted verification keys.

### 11.5. Custom `DelegatingOAuth2TokenGenerator`

When replacing the default chain is genuinely required:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.jwt.JwtEncoder;
import org.springframework.security.oauth2.server.authorization.token.DelegatingOAuth2TokenGenerator;
import org.springframework.security.oauth2.server.authorization.token.JwtGenerator;
import org.springframework.security.oauth2.server.authorization.token.OAuth2AccessTokenGenerator;
import org.springframework.security.oauth2.server.authorization.token.OAuth2RefreshTokenGenerator;
import org.springframework.security.oauth2.server.authorization.token.OAuth2TokenGenerator;
import org.springframework.security.oauth2.server.authorization.token.JwtEncodingContext;
import org.springframework.security.oauth2.server.authorization.token.OAuth2TokenClaimsContext;
import org.springframework.security.oauth2.server.authorization.token.OAuth2TokenCustomizer;

@Bean
OAuth2TokenGenerator<?> tokenGenerator(
        JwtEncoder encoder,
        OAuth2TokenCustomizer<JwtEncodingContext> jwtCustomizer,
        OAuth2TokenCustomizer<OAuth2TokenClaimsContext>
                referenceCustomizer) {

    JwtGenerator jwt = new JwtGenerator(encoder);
    jwt.setJwtCustomizer(jwtCustomizer);

    OAuth2AccessTokenGenerator opaque =
            new OAuth2AccessTokenGenerator();
    opaque.setAccessTokenCustomizer(referenceCustomizer);

    OAuth2RefreshTokenGenerator refresh =
            new OAuth2RefreshTokenGenerator();

    return new DelegatingOAuth2TokenGenerator(
            jwt, opaque, refresh);
}
~~~

**Do not copy this chain blindly into every deployment**: SAS by default can auto-configure generators from `JwtEncoder`, `JWKSource`, and token-format settings; a custom bean can override default wiring or break other issuances (OIDC ID tokens, authorization codes/device/custom grants). When overriding the chain, **you must** test Authorization Code + PKCE, Refresh Token, Client Credentials, OIDC ID tokens, and any enabled extensions. If your framework version uses dedicated generators for authorization code/device grants, preserve proper chain/endpoint integration—never assume the three generators above suffice for all grant types.

### 11.6. Testing After Registering a Generator

A bean instantiating cleanly **does not prove** token issuance is secure. Verify:

~~~text
Registered client has SELF_CONTAINED AT.
AS issues JWT AT with trusted iss, aud, typ, scope and exp.
RS verifies using trusted JWKS and rejects wrong aud/type/scope.

Registered client has REFERENCE AT.
AS issues opaque AT, stores authorized grant metadata.
RS introspects and rejects active token for a different resource.

OpenID login requests openid.
AS generates valid OIDC ID token for client_id and verified subject.
RS rejects ID token as OAuth AT.
~~~

Never treat "the token starts with `eyJ`" as proof that the token has the right type or will be accepted by an RS.

## 12. Spring JWT Customizer: Conditional Claims by Token Purpose

### 12.1. `OAuth2TokenCustomizer<JwtEncodingContext>`

A JWT customizer can adjust JWS headers and JWT claims **before signing**. First rule: **modify access-token claims only when token type is access token**; never inject business API audiences into ID tokens.

Example using an application-defined policy component:

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.core.OAuth2TokenType;
import org.springframework.security.oauth2.server.authorization.token.JwtEncodingContext;
import org.springframework.security.oauth2.server.authorization.token.OAuth2TokenCustomizer;

@Bean
OAuth2TokenCustomizer<JwtEncodingContext> jwtCustomizer(
        ApprovedTokenPolicy approvedTokenPolicy) {
    return context -> {
        if (!OAuth2TokenType.ACCESS_TOKEN.equals(
                context.getTokenType())) {
            return; // Keep OIDC ID token profile separate.
        }

        ApprovedTokenAttributes attributes =
                approvedTokenPolicy.resolve(
                        context.getRegisteredClient(),
                        context.getAuthorizationGrantType(),
                        context.getPrincipal(),
                        context.getAuthorizedScopes());

        context.getJwsHeader().type("at+jwt");
        context.getClaims().audience(
                List.of(attributes.audience()));
        context.getClaims().claim(
                "tenant_id", attributes.tenant());
    };
}
~~~

`ApprovedTokenPolicy` and `ApprovedTokenAttributes` are **domain abstractions you must implement yourself**, not Spring-provided classes. `resolve(...)` must only return audience/tenant after validating **trusted registration, actual subject/actor, grant, scopes, resource request, and tenant authority**. Never take audience from browser-controlled HTTP headers or queries. For non-tenant-scoped ATs, policy may **omit the tenant claim** rather than emitting `tenant_id="*"`.

### 12.2. Policy Components Should Enforce a Verifiable Allowlist

Example logical contract:

~~~text
Registered client: sales-dashboard
Allowed grant types: authorization_code, refresh_token
Authorized scope: orders.read
Allowed audience: orders-api
Subject: validated Alice
Tenant: verified company-a membership

Any other resource or arbitrary tenant requested:
  DENY issuance or apply explicitly documented narrowing.
~~~

**This policy belongs to the AS**, not inside the JWT builder. Across multiple clients/resources, use a registry/policy engine/bounded ABAC; never hardcode a global `aud=orders-api` for all clients and let every token hit the same API.

### 12.3. Why Never Read `request.getParameter("roles")`?

~~~java
// VULNERABLE CUSTOMIZER IDEA: never use client-supplied role.
context.getClaims().claim(
        "roles", request.getParameter("roles"));
~~~

An attacker can submit `roles=admin`; the AS signs the forged claim, and the RS may trust it. **A signature proves only that the AS signed it**, not that the claim came from a valid authority. Custom claims must originate from trusted directories/entitlement services, verified principals, and scoped AS policy.

### 12.4. Never Invent a New `sub` From a Username String

In user-delegated code flows, the subject comes from the original authenticated authorization. In `client_credentials`, subject/identity is a machine principal per profile. **Never assign the same `sub` to two users merely because emails match**; OIDC uses `(iss, sub)` as identity binding, and customizers must never turn a service principal into Alice.

### 12.5. ID Token Customization Is a Separate Branch

OIDC ID tokens carry claims serving authentication:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "alice",
  "aud": "sales-dashboard",
  "exp": 1893456000,
  "iat": 1893455700,
  "auth_time": 1893455600,
  "nonce": "login-nonce"
}
~~~

The AS/OP must follow OIDC Core rules (claim presence per flow/request, `nonce` when applicable, `auth_time` when requested/required, audience/`azp` semantics). Never attach `aud=orders-api` to an ID token merely because the same `JwtGenerator` builds both JWTs; branch explicitly by **token type/context**.

In certain Spring Authorization Server versions, ID token customization inside `JwtEncodingContext` checks `context.getTokenType()` against the `id_token`/OIDC constant; use the exact API/constant of your version and test token output against a real OIDC RP. **Customizing OIDC claims does not replace ID token signature/issuer/nonce validation at the RP.**

### 12.6. Claims Minimization and JWT Size

Do not pack full role/group lists, addresses, personal profiles, or session state into JWTs merely because a customizer can. Oversized JWTs can:

- Be rejected by reverse proxies due to HTTP header size limits.
- Leak PII because payloads are Base64url-decodable.
- Cause stale entitlements when group memberships change.
- Widen token substitution exposure if the same token reaches multiple RSs.

Better: include only **minimal audience-specific claims**, calling domain APIs/entitlement services or opaque introspection when dynamic data is needed; define schema/size caps and test worst-case group counts.

## 13. Spring Opaque Token Customizer: Metadata for Introspection

### 13.1. `OAuth2TokenCustomizer<OAuth2TokenClaimsContext>`

For reference/opaque ATs, the token value itself may be just a random secret; metadata is persisted by the AS. SAS's `OAuth2AccessTokenGenerator` supports a customizer for access-token claims where appropriate.

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.core.OAuth2TokenType;
import org.springframework.security.oauth2.server.authorization.token.OAuth2TokenClaimsContext;
import org.springframework.security.oauth2.server.authorization.token.OAuth2TokenCustomizer;

@Bean
OAuth2TokenCustomizer<OAuth2TokenClaimsContext>
referenceTokenCustomizer(ApprovedTokenPolicy policy) {

    return context -> {
        if (!OAuth2TokenType.ACCESS_TOKEN.equals(
                context.getTokenType())) {
            return;
        }

        ApprovedTokenAttributes approved = policy.resolve(
                context.getRegisteredClient(),
                context.getAuthorizationGrantType(),
                context.getPrincipal(),
                context.getAuthorizedScopes());

        context.getClaims().claim(
                "aud", List.of(approved.audience()));
        context.getClaims().claim(
                "tenant_id", approved.tenant());
    };
}
~~~

This example requires imports/bean wiring matching your SAS version. Do **not** mistake `OAuth2TokenClaimsContext` for the HTTP introspection response itself: the AS must **persist metadata** in the authorization service and configure the introspection endpoint for authorized RSs with client authentication and profile scope/audience semantics.

### 13.2. `active=true` Does Not Prove the Right Resource

Illustrative response:

~~~json
{
  "active": true,
  "iss": "https://auth.example.test",
  "client_id": "sales-dashboard",
  "sub": "alice",
  "aud": ["orders-api"],
  "scope": "orders.read",
  "exp": 1893456000
}
~~~

Resource Server `payments-api` must **reject** because the audience is `orders-api`. Under RFC 7662, fields besides `active` can be **optional**; if the AS omits `aud`, establish a verified **caller-specific/resource-bound introspection contract** or update the AS to supply full bindings rather than trusting a generic `active=true` across all tokens.

### 13.3. Introspection Caching and Revocation Freshness

An RS can cache positive introspection responses to reduce latency. Ensure:

~~~text
cache key includes trusted AS / RS caller / token fingerprint
expected audience and token purpose cannot be confused
positive cache TTL <= token expiry and revocation freshness budget
revoked token must become rejected within promised SLA
cache failure never turns "unknown" into active=true
~~~

If the AS revokes an RT/grant yet the RS holds cached `active=true` too long, revoked tokens remain accepted. **The generator alone does not control RS caches**; AS and RS must share an agreed token-state contract.

### 13.4. An Opaque AT Is Not Interchangeable With an RT

An opaque string could be an AT, RT, authorization code, or device code. **AS token purpose metadata** must prevent clients from presenting an RT to an RS and seeing introspection return `active` as an AT; `token_type_hint=access_token` from the caller is strictly a hint, not proof of token type. The RS must verify the contract and accept only access-token purpose.

## 14. Generation, Persistence, and Atomicity: Minting a Token Is Not Successful Issuance

### 14.1. Three Distinct Milestones

A token request passes through:

~~~text
GENERATED:
  Memory contains AT/RT values or signed JWT bytes.

COMMITTED:
  AS durable state records validated grant/token issuance,
  code redemption and/or RT rotation.

DELIVERED:
  Authorized OAuth client actually receives token endpoint response.
~~~

These three milestones **are not identical**. A JWT signed in memory is not guaranteed to be persisted or received by the client. A grant committed whose HTTP response drops leaves the client with an **unknown outcome**. The token generator must never turn a network error into an excuse to issue **another set of tokens** without checking the grant lifecycle.

### 14.2. Authorization Codes Redeem Successfully Only Once

Suppose `C1` is a valid code. Two requests arrive concurrently:

~~~mermaid
sequenceDiagram
    participant A as AS Node A
    participant B as AS Node B
    participant DB as Authoritative Grant Store
    A->>DB: Check C1 / prepare atomic redeem
    B->>DB: Check C1 / prepare atomic redeem
    A->>DB: CAS C1 ISSUED -> REDEEMED + grant commit
    DB-->>A: winner
    B->>DB: CAS same C1
    DB-->>B: loser / 0 rows
    A-->>A: May return one issued token response
    B-->>B: Reject reused code; no token generation success
~~~

An anti-pattern:

~~~java
// VULNERABLE: two AS replicas may both mint token families.
CodeRecord code = repo.findCode(rawCode);
if (code.isActive()) {
    var at = generator.generate(accessTokenContext);
    var rt = generator.generate(refreshTokenContext);
    repo.markUsed(rawCode);
    return new TokenResponse(at, rt);
}
~~~

**Correct:** enforce **atomic one-winner consumption/issuance** via DB transactions, conditional updates, unique grant-issuance keys, or equivalent consistency controls. Reading status and updating in two steps fails across multiple AS nodes. In-JVM `synchronized` does not protect across Pods.

### 14.3. Illustrative SQL CAS

~~~sql
BEGIN;

UPDATE oauth_authorization_code
SET status = 'REDEEMED',
    redeemed_at = CURRENT_TIMESTAMP
WHERE code_fingerprint = :fingerprint
  AND status = 'ISSUED'
  AND expires_at > CURRENT_TIMESTAMP
  AND client_id = :authenticated_client
RETURNING authorization_id;

-- If zero rows: invalid_grant; do not mint/commit tokens.
-- Verify redirect URI, PKCE and all grant properties in
-- trusted application logic or guarded transaction.
-- Commit associated grant/token state consistently.

COMMIT;
~~~

This is **SQL/persistence pseudocode**, not a production Spring SAS schema/DDL. PKCE verifier must be checked against the stored challenge; `redirect_uri` must match the original request; subject/scopes/audience must come from the authorization record. A conditional update **alone does not** protect if the service mints JWT/RTs in another database or sends responses **before commit**.

### 14.4. Response Lost After Commit

~~~text
T0 Client sends POST /token code=C1, PKCE verifier V1.
T1 AS validates and commits redemption + grant G1.
T2 AS constructs HTTP 200 with AT1/RT1.
T3 Network drops response.
T4 Client sees timeout and retries C1.
T5 AS rejects C1 as already redeemed.
~~~

The AS must not "help" by doing:

~~~text
if (usedCode && sameVerifier)
    return previouslyIssuedRefreshTokenAndAccessToken;
~~~

Doing so lets **an attacker holding a captured copy of the request** retrieve credentials again from the token endpoint, breaking single-use semantics. **Internal idempotency** preventing duplicate grants is right; **external repeat redemption** re-returning AT/RTs for an already-used code is what must be avoided in standard Authorization Code Flows. The client should start a **new** authorization flow if tokens never arrived and no dedicated approved recovery contract exists.

### 14.5. Refresh-Token Rotation and Concurrent Redemption

Suppose R1 is the current RT and two workers use it concurrently:

~~~text
Worker A: refresh R1 -> wants AT2 + RT2.
Worker B: refresh R1 -> wants AT3 + RT3.
~~~

Without **atomic rotation**, R1 can spawn two RT descendants, breaking token-family replay detection. A rotation policy should:

1. Verify R1 is active and bound to the right client/grant.
2. Permit **at most one successful rotation** for the current family/version.
3. Invalidate R1 upon committing R2/AT2.
4. Record parent/child/grant/family state sufficient to detect reuse.
5. When R1 is replayed, revoke/quarantine the family per Security BCP/policy.
6. Prevent a worker retrying after timeout from resurrecting R1 or saving R2 after logout.

**The token generator can generate R2**, while the **grant provider/persistence** ensures R2 never becomes an unintended parallel branch from concurrent requests.

### 14.6. Logout Race With Background Refresh

~~~text
T0 Background worker starts refresh with R1.
T1 User logs out, BFF deletes session and asks AS to revoke grant.
T2 AS refresh R1 succeeds before revocation propagates.
T3 Worker stores R2 again into token cache after logout.
~~~

A BFF can use **session/grant generation fencing** with compare-and-set:

~~~text
load grant generation = 7
on logout: mark LOGGING_OUT and bump generation = 8
worker completes refresh with R2
worker save only if generation is still 7 and ACTIVE
CAS fails → discard R2; reconcile grant/revocation safely
~~~

This requires **client and AS lifecycle coordination**, not just generator cryptography. Never use a singleton refresh token store; partition caches by issuer/client/user/tenant/grant/resource and honor logout/revocation scopes.

### 14.7. Token Signing Succeeds Yet DB Commit Fails

If the AS signs a JWT AT yet the database transaction fails:

- **Never return the JWT** as a validly issued token if the contract requires server-side grant state.
- If a JWT was returned before commit, an offline RS may keep accepting it despite the AS lacking an authorization record: treat this as an issuance-consistency failure.
- For opaque ATs, RS introspection typically sees inactive/unknown if unpersisted, yet never rely on that in place of transaction correctness.
- For RTs, missing or inconsistent records make refresh/revocation unpredictable.

Enforce **response-after-commit** where needed and use outboxes/unique issuance keys or transactional persistence. Never assume a short-TTL distributed mutex replaces unique/atomic durable constraints.

### 14.8. Multi-Region, Caches, and Failover

In active-active AS deployments:

~~~text
Region A sees code C1 unused.
Region B sees code C1 unused because replication lags.
A issues grant G1.
B issues grant G2.
Later both replicate "REDEEMED".
~~~

Solutions require a **single authoritative write path**, strongly consistent CAS/quorum, or region/partition affinity with fencing and durable issuance constraints. When one-winner cannot be guaranteed, **fail closed**; never fall back to a local in-memory generator/cache and keep minting tokens for availability.

### 14.9. The Authorization Service in Spring Is a Security Dependency

Spring `OAuth2AuthorizationService` persists/accesses authorization state and associated tokens. For a production cluster, evaluate your persistence adapter for:

- Atomicity on grants/redemption/rotation, not just Java object serialization.
- Unique token-state lookups and expiration/revocation mappings.
- Concurrent requests targeting the **same grant/code/refresh family** across nodes.
- Crashes/restarts/DB rollbacks/replica lag.
- Credential encryption at rest, access controls, log redaction, and retention.

Never assume "we configured `JdbcOAuth2AuthorizationService` so all races are automatically solved" without integration/fault-injection testing against your **exact datastore and isolation level**.

## 15. Threat Model of the Token Generator

### 15.1. Claim Injection

Attacker sends:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=payments.admin&aud=admin-api&sub=alice&tenant_id=company-b
~~~

If the AS reads and signs raw parameters into claims, tokens carry valid signatures with forged privileges/subjects/tenants. **Defense:** authenticated client, allowed grant, validated scope/resource policy, trusted subject/actor source, customizers never reading untrusted request claims.

### 15.2. Weak Randomness / Predictable Opaque Bearers

If the AS derives token values from epoch timestamps + user IDs, attackers can predict active ATs. **Defense:** CSPRNG, token-type-appropriate entropy, exact-match lookup, collision-resistant durable constraints, rate limiting, and revocation on compromise.

### 15.3. Key Trust / Algorithm Confusion

If the AS picks `alg` from client params or the RS fetches untrusted `jku`, token forgery/acceptance can occur. **Defense:** trusted AS key policy, approved algorithms, protected signer private keys, public-only JWKS, issuer-scoped `kid`, RS verifying exact issuer/audience/type.

### 15.4. Overbroad Audience/Scope

Client requests `orders.read` yet generator emits `aud=["*"]`, `scope="admin"`, letting the token work across multiple APIs. **Defense:** pre-generation approval policy, RFC 8707 resource indicators, least-privilege audiences/scopes, RS domain ACLs.

### 15.5. Cross-JWT Confusion

AS signs ID tokens and JWT ATs with the same key; RS checks only the signature and accepts an ID token. **Defense:** explicit token typing (RFC 8725/RFC 9068), per-purpose validators, accurate `aud` and scopes. A JWT ID token is an **authentication assertion for the RP**, not a bearer AT for APIs.

### 15.6. Token Exfiltration From Responses/Logs

Proxies/APM log `Authorization`, token endpoint bodies, or redirects `?access_token=...`. **Defense:** TLS/certificate validation, HTTPS token endpoint, `Cache-Control: no-store`, no bearer tokens in URLs, log redaction/retention, and protected client storage.

### 15.7. Authorization Code Replay

Two AS nodes exchange the same code into two grants because `USED` checks are non-atomic. **Defense:** atomic code consumption and grant issuance, one-winner assertion, deny used codes, and consider revoking previously issued tokens per RFC 6749.

### 15.8. Refresh-Token Theft/Replay

Attacker steals an RT and rotates to RT2 while the legitimate client still holds RT1. **Defense:** rotation with reuse detection/token families, client binding, DPoP/mTLS sender constraints when applicable, revocation/consent/session policies, and replay audits.

### 15.9. Bearer AT Theft and Replay at the Resource Server

Code+PKCE/generator may work properly yet ATs leak from logs and are replayed. **Defense:** AT audience/scope/expiry, short TTL, sender-constrained access tokens (RFC 9449 DPoP/RFC 8705 mTLS) when applicable, RS revocation/status/ACL checks. **DPoP proofs are client-generated credentials**; the AS merely binds the AT to the verified key/proof.

### 15.10. Consent/Role Freshness

User loses payroll privileges, yet a JWT AT still carries `roles=["payroll-admin"]` until `exp`. **Defense:** short TTLs/denylists/online policy checks for high-risk actions; never treat JWT claims as a live authorization database.

### 15.11. Side Channels and Oracles

The token issuance endpoint may leak user existence/grant status via error details, timing, or logs. **Defense:** standard OAuth error codes, bounded error detail, rate limiting, consistent client authentication, audits without raw tokens. Never let lookup fingerprints act as an endpoint letting arbitrary clients check "did Alice log in?"

### 15.12. Test Signing Key in Production

AS falls back from an HSM timeout to a static dev private key. Attackers knowing the dev key forge arbitrary JWTs. **Defense:** deployment config guards, key custody, separate test/prod issuers, fail closed when signers are unavailable, block test keys from promotion, and scan build artifacts.

### 15.13. Subject/Actor Confusion in Token Exchange

Service A holds strong privileges and asks for a `sub=alice` token targeting an admin API even though Alice never consented. **Defense:** RFC 8693 actor/subject/target delegation policy, no arbitrary impersonation, audience-constrained downstream ATs, and accurate auditing.

### 15.14. Introspection Cache Mix-Up

AS returns `active=true` for an opaque token used at HR, and `payments-api` reads that cached entry and grants access. **Defense:** AS introspection response / RS caller contract with **audience/purpose binding**, cache partitioned by AS/RS/expected resource, RS verifying scopes and ACLs independently.

## 16. Operations: Keys, Metrics, Rollback, and Incident Response

### 16.1. Metrics to Monitor

| Illustrative Metric | Measures | Security Significance |
| --- | --- | --- |
| `as_token_issued_total` by token type/client/policy | Successful issuance | Anomalies when token volume or scopes spike |
| `as_token_generation_failure_total` by cause | Generator/crypto/policy errors | Key outages, missing `aud`, unsafe fallback triggers |
| `as_jwt_sign_latency_seconds` | Signing KMS/HSM latency | Can impact retries/concurrency |
| `as_signing_key_unknown_total` | RS key lookup issues | Rotation/JWKS drift or attacker JWTs |
| `as_opaque_collision_total` | Lookup uniqueness conflicts | CSPRNG/persistence bug; requires alert |
| `as_code_redeem_conflict_total` | Reused/concurrent authorization codes | One-winner enforcement/replay signal |
| `as_refresh_reuse_detected_total` | Old RT reused post-rotation | Theft or race/client bug |
| `as_invalid_audience_request_total` | Out-of-policy resource requests | Client misconfiguration/privilege probing |
| `as_token_claims_policy_denied_total` | Insufficient trusted claims/tenant | Fail-closed policy auditing |
| `as_token_revocation_total` by outcome | RT/AT/grant revocations | SLA/logout monitoring |
| `as_introspection_active_false_total` | Inactive/expired/revoked tokens | Resource server behavior |
| `as_token_response_unknown_total` | Lost/timed-out token endpoint responses | Idempotency/retry analysis |
| `as_token_family_duplicate_descendant_total` | Rotation branch/unique constraint conflicts | **Security alert**; check multi-node issuance |

Names are **examples**, not standard Spring metrics. Never put raw AT/RT/ID tokens, `jti`, email/`sub`, client secrets, or full JWT payloads into labels/logs. Use registered client IDs, issuer refs, token purposes, policy versions, reason codes, and protected correlation IDs.

### 16.2. Secret-Safe Audit Event

~~~json
{
  "event": "oauth_token_issuance",
  "decision": "GRANTED",
  "grant_type": "authorization_code",
  "client_registration_ref": "sales-dashboard",
  "token_profile": "jwt-at",
  "resource_ref": "orders-api",
  "approved_scope_set_ref": "orders-read-only",
  "issuer_ref": "company-as",
  "grant_ref": "<protected-correlation-ref>",
  "policy_version": "v8"
}
~~~

Never log raw token values, refresh family secrets, signing keys, client assertions, PKCE verifiers, or full HTTP bodies. If token tracing is needed, use protected non-reversible fingerprints or grant references with access controls and retention.

### 16.3. Key Rotation Runbook

1. Create/import K-new in the protected key store; verify algorithm and permissions.
2. Publish **public K-new** via trusted JWKS without exposing private material.
3. Verify RS trust/JWKS refreshes pick up K-new; test JWTs signed with K-new.
4. Switch active signer to K-new, emitting `kid=new`.
5. Keep K-old verification active across the overlap budget for valid tokens.
6. Monitor unknown-`kid`/reject metrics, canary, and controlled rollback.
7. After expiry/cache/skew policy elapses, retire K-old; if compromised, execute the emergency revocation/incident plan instead of normal overlap.

Never treat rotation as successful merely because the AS mints new JWTs; **the RS must successfully verify new tokens** without trusting uncontrolled `jku` headers. Key compromise may force revocation/denylisting and emergency procedures.

### 16.4. AS Outages and Fail-Closed Behavior

If the datastore or token signer is unavailable:

- Return appropriate token endpoint errors; **never** emit unsigned JWTs or unpersisted opaque tokens.
- Never bypass client authentication, grant validation, PKCE, or audience checks.
- Never swap `aud`/`scope` to wildcards.
- Never re-serve AT/RTs from an unprotected retry cache.
- Monitor unknown outcomes and provide client recovery semantics.

This is the **availability vs. authorization integrity** trade-off. An unvalidated token issued during an outage can persist after recovery and cause widespread damage.

### 16.5. Incident When the Token Generator Issues Excessive Privileges

If the generator emits `aud=payments-api` for a client allowed only `orders-api`:

1. Halt/canary-roll back the policy change causing bad issuance, ensuring rollback does not restore weaker keys/permissions.
2. Identify **token purpose, client, issuer, audience, scopes, subject/tenant, and grant refs** via audit metadata, not raw tokens.
3. Check which RSs accepted the bad tokens; scope exposed object/tenant data.
4. Revoke RTs/grants/tokens where AS supports it; for offline JWT RSs, apply denylist/session-state/TTL strategies.
5. Verify whether key compromise/credential leakage occurred or strictly a claim-mapping bug.
6. Add tests ensuring role/resource/tenant claims never come from untrusted requests.
7. Assess privacy/compliance response matching unauthorized access scope.
8. Update runbooks and policy/registration change controls.

**Never report "fully remediated" merely because the new generator emits correct claims**: previously issued bad ATs may still hold valid `exp` and remain trusted by RSs unless revoked/denylisted.

## 17. Token Generator Test Matrix (85 Cases)

Configure a **test AS/OP** with clients:

- `sales-dashboard` confidential Authorization Code + PKCE, OAuth/OIDC scopes.
- `inventory-sync` confidential Client Credentials, machine identity.
- `mobile-app` public client Code + PKCE.
- `partner-client` restricted to narrow audience/scopes.
- `orders-api`/`payments-api` as two Resource Servers with separate trusts/audiences.
- Test JWT signer/JWKS, opaque reference token store, refresh families, fake clock, and shared DB/AS nodes.

Assert **all three outcomes**: token output/profile, AS durable state/grant, and RS **accept/reject** per recipient. Never conclude a generator is secure merely because `POST /token` returns HTTP 200. Tokens and keys in tests must all be **harmless fixtures**, never production credentials.

| ID | Scenario | Expected Outcome |
| --- | --- | --- |
| G01 | Valid confidential client Code+PKCE, approved `orders.read` | AS issues AT with exact audience/scope and commits grant |
| G02 | OIDC Code Flow with `openid`, valid subject/nonce/issuer | AS issues ID token with RP audience; RP verifies it |
| G03 | Valid service Client Credentials | AS issues app-only AT without faking an end-user |
| G04 | Opaque AT generated for valid resource | Random reference, full metadata/introspection, accepted by right RS |
| G05 | JWT AT per RFC 9068 | Valid JWS signature, `typ=at+jwt`, required profile claims match |
| G06 | Client requests permitted AT `aud=orders-api` and `scope=orders.read` | AS issues audience/scope for approved resource |
| G07 | Client sends `scope=orders.admin` exceeding registration/consent | AS never auto-grants admin scope |
| G08 | Client sends unpermitted `resource=payments-api` | AS rejects or applies documented policy narrowing, never wildcard |
| G09 | Client sends `sub=admin` in token request | AS ignores client input as verified subject |
| G10 | Client sends `tenant_id=company-b` for tenant A user | AS refuses emitting tenant B claim against policy |
| G11 | `client_id` belongs to a different client than authenticated caller | Token endpoint rejects/enforces binding |
| G12 | Invalid confidential client secret/`private_key_jwt` | Never reaches successful token issuance |
| G13 | Public client without secret yet valid PKCE `S256` | Exchanges valid code once per public registration |
| G14 | Public client missing/wrong PKCE verifier | Rejects, issues no AT/RT |
| G15 | Expired authorization code | `invalid_grant`, mints no token |
| G16 | Already-redeemed authorization code | `invalid_grant`, mints no extra token |
| G17 | Code issued to client A presented by client B | Rejects cross-client binding |
| G18 | Code exchanged with `redirect_uri` differing from original request | Rejects redirect mismatch |
| G19 | Code with valid PKCE under issuer/AS mix-up | Never sends code/verifier to wrong AS; flow rejected |
| G20 | AT with valid `iss`, `aud=orders-api`, sufficient scope, valid time | Orders RS accepts token layer |
| G21 | Same JWT AT with `aud=payments-api` sent to orders | Orders rejects wrong audience |
| G22 | Valid ID token presented as bearer at orders | RS rejects wrong token type/purpose |
| G23 | Active opaque RT presented as bearer at orders | RS does not accept RT as AT |
| G24 | Client assertion JWT sent to business API | RS rejects |
| G25 | DPoP proof JWT presented as bearer AT | RS rejects wrong token purpose |
| G26 | JWT AT missing `exp` when required by profile | AS refuses to issue or RS rejects |
| G27 | JWT AT with `exp ≤ iat` | Generator/profile guard rejects |
| G28 | JWT `nbf` in future beyond bounded skew | RS rejects |
| G29 | JWT `exp` in past beyond bounded skew | RS rejects |
| G30 | `iat` in milliseconds instead of NumericDate seconds | Test catches wrong epoch units/profile |
| G31 | Client attempts to raise AT lifetime to 1 year | AS enforces configured TTL/policy cap |
| G32 | RT rotation attempts to extend absolute grant expiry past policy | AS enforces family lifecycle cap |
| G33 | Code TTL 2 minutes, already consumed, replayed after 10 seconds | Never redeemed twice even while unexpired |
| G34 | AS CSPRNG produces many opaque tokens | High entropy/unpredictability tests pass; unpredictable |
| G35 | Mock generator using timestamp + sequence for opaque tokens | Security tests/static checks catch it |
| G36 | Deliberately injected opaque token collision | DB uniqueness/handling never overwrites another user's token record |
| G37 | Opaque token fingerprint lookup partial/prefix match | Rejects truncated tokens or arbitrary suffixes |
| G38 | Opaque AT revoked, introspection returns `active=false` | RS rejects per cache freshness contract |
| G39 | Opaque AT `active=true` with `aud=payments-api` queried at orders | Orders rejects |
| G40 | Introspection omits `aud` while no caller-bound contract exists | Fails closed; never trusts `active=true` alone |
| G41 | Introspection request sends `token_type_hint=access_token` for an RT | Never re-purposes an RT as an AT |
| G42 | RS shares positive introspection cache across audiences | Test catches cache trust-context substitution |
| G43 | JWT signed with active trusted signing key | RS verifies signature/`kid`/issuer |
| G44 | JWT has `alg=none` or non-allowlisted algorithm | RS rejects |
| G45 | JWT header `jku` points to attacker JWKS | RS never auto-trusts keys from header |
| G46 | JWT uses `kid` matching string of key from another issuer | RS avoids cross-issuer trust |
| G47 | AS public JWKS response accidentally leaks private JWK params | Security test catches critical bug |
| G48 | AS signs tokens with published K-new, RS refreshes JWKS | RS verifies new JWTs |
| G49 | K-old retired before K-old tokens expire | Canary catches valid-token rejection/regression |
| G50 | Signing KMS/HSM outage | AS fails closed; never signs with dev key |
| G51 | JWT AT missing `aud` due to customizer bug | Resource validator rejects |
| G52 | JWT AT `typ=JWT` instead of `at+jwt` when profile requires it | RS rejects cross-JWT confusion |
| G53 | OIDC ID token `aud=sales-dashboard` | RP accepts validly; orders RS rejects |
| G54 | OIDC ID token `nonce` mismatches original request when nonce used | RP rejects login |
| G55 | OIDC ID token `iss` mismatches trusted issuer | RP rejects |
| G56 | OIDC `aud` lists multiple clients with invalid `azp` per profile | RP rejects per OIDC rules |
| G57 | JWT customizer runs on ID token and injects `typ=at+jwt` | Test catches token-purpose contamination |
| G58 | Opaque customizer fails to persist `aud` per contract | AS/RS integration test fails rather than dropping audience |
| G59 | Machine AT from client credentials presented on user-only route | RS/domain authorization rejects |
| G60 | AT `scope=orders.read` yet order belongs to another tenant | RS domain ACL rejects |
| G61 | Service A requests token exchange for `service-b` within policy | AS issues new audience-bound delegated AT |
| G62 | Service A requests token exchange `admin.write` outside delegation | AS rejects privilege escalation |
| G63 | Service A forwards raw AT `aud=service-a` to `service-b` | B rejects wrong audience |
| G64 | DPoP-bound AT with valid proof/key/`ath`/`htu` | RS accepts sender layer when AT/policy pass |
| G65 | DPoP proof wrong key/`jti` replay | RS rejects |
| G66 | mTLS-bound AT with wrong cert fingerprint | RS rejects sender binding |
| G67 | Sender proof valid yet AT has wrong audience | RS still rejects |
| G68 | Two requests with same code C1 across two AS nodes | **At most one** successful redemption/grant commit |
| G69 | 100 concurrent token requests for same code C1 | One-winner, no duplicate RT families |
| G70 | CAS loser returns 0 rows | Loser issues no tokens |
| G71 | AS signs JWT yet DB transaction rolls back | No externally successful out-of-policy issuance |
| G72 | Grant G1 commits, HTTP 200 response drops | Client outcome unknown; C1 cannot redeem twice |
| G73 | Token endpoint retries C1 after response loss | Rejects reuse; never resends cached AT/RT |
| G74 | Redis/DB failover makes code C1 appear unused | Durable CAS/unique issuance blocks replay |
| G75 | Multi-region eventual-consistency race | Fails closed or one-winner; never two grants |
| G76 | RT R1 refreshes once, rotates to R2 | R1 invalidated, R2 active, new AT matches policy |
| G77 | RT R1 reused after rotation | AS detects reuse, revokes/quarantines family per policy |
| G78 | Two concurrent refresh requests with same R1 | At most one successful rotation; never two RT descendants |
| G79 | Refresh worker writes R2 after logout/session generation changed | CAS/fencing blocks resurrection |
| G80 | Consent/role revoked after JWT AT issued | RS revocation/TTL/domain checks per SLA; never assume JWT auto-updates |
| G81 | Token response returned in HTTP `Location` query | Regression test detects and bans AT/RT URL leakage |
| G82 | Token endpoint proxy/APM logs raw code, RT, client secret, or AT | Redaction/security tests catch leak |
| G83 | Spring `SELF_CONTAINED` registration missing JWT signer/config | AS fails safely; never emits opaque/unsigned token breaking contract |
| G84 | Spring `REFERENCE` AT introspection and JS customizer claims | Output/metadata match contract; never confused with OIDC ID token |
| G85 | Custom `OAuth2TokenGenerator` bean tested across Code, RT, OIDC, client credentials, device flow | Every supported flow works without policy bypass |

### 17.1. Positive Controls Are Mandatory

To validate AT audience checks properly, test:

~~~text
Positive:
  trusted AS signs JWT AT with iss=expected,
  aud=orders-api, typ=at+jwt, exp future,
  scope=orders.read.
  → Orders resource server accepts token layer.

Negative:
  Same issuer/key/subject/scope/time/type,
  change only aud=payments-api.
  → Orders resource server rejects.
~~~

If both tokens fail because the RS could not fetch the trusted JWKS, the test **has not proved** the audience validator works. If the `aud=orders-api` token is rejected in domain ACL because the order belongs to Bob, separate **token validation** from **object authorization** to test the right layer.

### 17.2. Token Generator Claim Policy Tests

~~~text
Setup:
  client=sales-dashboard
  approved scopes=[orders.read]
  approved aud=[orders-api]
  verified tenant=company-a

Test A: request scope orders.read
  → generated AT scope=orders.read.

Test B: request scope orders.admin
  → no admin scope granted.

Test C: request tenant_id=company-b
  → generated token must not contain company-b as trusted tenant.

Test D: request sub=admin
  → generated token subject must remain trusted principal.
~~~

When the AS rejects a request prior to the generator, that is the right **AS policy** behavior; do not feed malicious requests straight into a customizer and merely assert it ignores a param while client authentication was skipped.

### 17.3. Atomic Code Grant Test With Concurrency Barriers

~~~text
Setup:
  C1 status=ISSUED, expires in 2 minutes.
  Two valid requests have same C1, correct PKCE and client.

Worker A: validate and wait just before atomic consume.
Worker B: validate and wait just before atomic consume.
Release both workers.

Require:
  successful redemption count == 1
  grant commit count == 1
  new refresh token family count <= 1
  loser receives no token
  replay status remains denied after crash/restart.
~~~

A `synchronized` test inside one JVM does not simulate two AS Pods. Run against a **real shared authorization store**, realistic DB isolation config, two-node deployment, replication/failover scenarios, and verify actually minted/committed tokens.

### 17.4. Refresh Rotation and Logout Race

~~~text
Worker Refresh reads R1, generation=7, waits at barrier.
Worker Logout marks session/grant LOGGED_OUT, generation=8.
AS revocation/cleanup runs according to policy.
Release Refresh; even if AS returns R2,
  client store CAS generation==7 fails.
R2 must not restore authenticated session.
~~~

Test server-side **RT family state** separately from client token caches. Do not check only that the UI logged out; try refreshing R1/R2 against AS policy, verify revoked grants, and check the RS's ability to reject old ATs within the expiry/revocation SLA.

### 17.5. Fault Injection Across KMS, Store, and HTTP

| Injected Fault | Safe Outcome |
| --- | --- |
| KMS signing timeout | Never falls back to unsigned/test signing key; never commits out-of-policy issuance |
| DB commit failure after JWT signing | Never returns token as success before durable commit |
| HTTP 200 dropped after commit | Client outcome unknown; AS still denies code replay |
| JWKS publish fails when activating new key | Roll back signing switch or ensure RS verification path; never emit unverifiable tokens |
| Opaque introspection endpoint temporarily down | RS fails closed or uses valid in-budget cache; never auto-returns `active=true` |
| Redis failover/replication lag | Durable one-winner code/refresh issuance state remains intact |
| Clock jump / `exp` overflow | Generator never emits expired/infinite tokens |

### 17.6. Tests Must Verify Privacy/Transport

End-to-end tests should assert:

~~~text
NO access_token / refresh_token / id_token in:
  - URL query, path, fragment and HTTP Location redirects
  - public client HTML bootstrap and analytics payloads
  - reverse proxy / WAF / ingress / APM logs
  - exception messages and support tickets

YES:
  - HTTPS token response to authenticated/approved client
  - Cache-Control: no-store
  - protected client storage
  - RS audience/scope/expiry/type/ACL checks
~~~

PKCE verifiers, authorization codes, and client credentials are also secrets requiring redaction. Use synthetic values in tests; never harvest raw production tokens to "check randomness."

## 18. Seven Real-World Scenarios: Symptoms, Root Causes, and Proper Fixes

### Scenario A: AS Signs Valid JWT Yet Emits Admin Audience by Mistake

**Context:** `sales-dashboard` is allowed only `orders-api`. A developer adds a customizer:

~~~java
// ANTI-PATTERN: client-controlled audience, do not deploy.
context.getClaims().audience(
        List.of(request.getParameter("audience")));
~~~

An attacker sends `audience=admin-api`. The JWT is validly signed by the AS and unexpired, while **`admin-api`** verifies only signature/issuer and accepts the token.

**Root cause:** Claim injection in the AS generator combined with missing recipient policy at the RS. **A valid signature does not guarantee the AS approved the privilege.**

**Fix:** AS approved-resource policy must source from client registration/grant/subject, never raw client input; RS checks expected `aud=admin-api`, scope, and ACLs. Audit misissued tokens, revoke/denylist per SLA, and add negative tests for unauthorized resources. Never merely change `aud` in one UI without server-side validation.

### Scenario B: Predictable Opaque Tokens Built From Timestamps

**Context:** A system builds custom opaque AT values:

~~~text
opaque_token = "at-" + epochMillis + "-" + clientId
~~~

Attackers infer issuance windows, guess token values, and probe introspection/APIs. Some guessed tokens are still valid.

**Root cause:** Bearer token values lack entropy; prefixes/timestamps/client IDs do not make them secure.

**Fix:** Sufficient CSPRNG entropy, token collision constraints, exact lookup, rate limiting/replay monitoring, revoke exposed tokens, and delete weak generator code. Never merely Base64-encode timestamps or predictable UUIDs to "make tokens look random."

### Scenario C: Valid JWT Signer Yet Missing Token Purpose

**Context:** AS issues OIDC ID tokens and OAuth ATs with the same JWS signing key. `orders-api` checks signature/expiry and accepts any JWT from the issuer, allowing clients to send an ID token as Bearer and call the API successfully.

**Root cause:** Cross-JWT token confusion (RFC 8725), missing token type/purpose and audience validation.

**Fix:** RFC 9068 JWT AT profile if supported by AS/RS: `typ=at+jwt`, `aud=orders-api`, scopes; OIDC ID tokens carry `aud=client_id` with dedicated RP validation. RS verifies issuer/signature/`typ`/aud/expiry/scope/ACL; never use a generic decoder where "any JWT with the same key is valid."

### Scenario D: KMS Timeout Causes AS Fallback to Test Key

**Context:** The token endpoint experiences KMS latency; the team adds a fallback private key in config to "prevent login downtime." A test key appeared in a development artifact; attackers forge arbitrary JWT claims and the RS trusts an old JWKS.

**Root cause:** **Crypto fail-open**, poor key custody, and unseparated test/prod environments. Successful JWT signing does not mean the token came from a trusted production security process.

**Fix:** Fail closed when KMS keys/signers are unavailable, harden permissions/key IDs, publish accurate trusted JWKS, rotate, and execute incident response. Never put private signing keys in source or logs; enforce RS key trust and token purpose/audience even when the signer is legitimate.

### Scenario E: Double-Minted Refresh Tokens Across Two AS Nodes

**Context:** Two Refresh Token Grant requests submit RT R1 simultaneously. Node A generates RT R2, Node B generates RT R3, and both save despite R1 being single-use under rotation policy.

**Root cause:** The generator created valid values, yet **authorization persistence was non-atomic**, lacking a one-winner family transition. R1 ends up revoked while leaving two active descendants.

**Fix:** Durable RT family, compare-and-set generation/version, unique descendant constraint, reused-old-RT detection/revocation, and fail-closed behavior if the store is unavailable. Test across two nodes/barriers against a real datastore, not just `OAuth2RefreshTokenGenerator` unit tests.

### Scenario F: Opaque Introspection Returns Active for the Wrong Resource Server

**Context:** AS issues an opaque AT with metadata `aud=hr-api`. `payroll-api` calls introspection, sees `active=true`, and grants access because the RS code checks only the `active` flag.

**Root cause:** Introspection status was mistaken for full authorization. The AS generator may have emitted the right audience, yet the RS **omitted resource binding**.

**Fix:** AS supplies `aud`/purpose metadata or a tested RS-specific introspection contract; RS matches audience/scopes/object ACLs. Introspection caches must partition by AS/RS/expected resource with bounded freshness. Never "fix" this by putting `aud=["hr-api","payroll-api"]` on every AT.

### Scenario G: Already-Issued JWT AT Remains Accepted by RS After Logout

**Context:** Alice receives a JWT AT with `exp=10:15` and RT R1. At `10:02` Alice logs out, the RP clears the session, and the AS revokes the RT. An attacker who stole the JWT AT still calls `orders-api` at `10:04`; the RS checks only JWS/exp.

**Root cause:** Token generator and RS rely on **offline self-contained JWT validation**, whereas revocation acts primarily on RT/grants. JWT signatures and `exp` do not automatically change on logout.

**Fix:** Design logout/AT revocation SLAs upfront: short AT TTLs, denylists/session-state checks, opaque introspection where fitting, and sender-constrained ATs for the threat model. Never claim "logout invalidated every token" if RSs still accept old JWTs; measure actual RS freshness.

## 19. Production Checklist for Token Generator and Token Issuance

### 19.1. Pre-Generation Grants and Policy

1. **Registered clients:** Are client ID, authentication method, allowed grants, redirect URIs, and scopes/resources explicit and governed?
2. **Client authentication:** Are confidential client secrets/private-key JWTs/mTLS checked per registration, and public clients free of fake static secrets?
3. **PKCE:** Does Code Flow enforce `S256` when required by policy, with `code_verifier` bound to the exact authorization transaction?
4. **Single-use authorization codes:** Are codes short-lived and atomically one-winner across all AS nodes?
5. **Subject:** Do verified user/service/actor identities never pull raw `sub` from token requests?
6. **Scope:** Are granted scopes derived from consent/admin/AS policy, never expanded from requested scopes?
7. **Resource/audience:** Are issuer/resource indicators approved by the AS without wildcards or broad defaults?
8. **Tenant/actor:** Do multi-tenant/delegation claims originate from trusted sources bound by policy?
9. **Token exchange:** Are client/subject/actor/target/scopes authorized before minting downstream ATs?
10. **Fail closed:** Does missing authorization context/consent/registration/entitlement halt token issuance?

### 19.2. Format, Entropy, and Token Purpose

11. **Token profiles:** Do JWT AT, opaque AT, RT, OIDC ID token, and code/device codes each have dedicated purposes and validators?
12. **Entropy:** Are opaque AT/RT/codes generated via strong CSPRNG, never timestamps or counters?
13. **Uniqueness:** Do token fingerprints/IDs enforce unique constraints and safe collision handling?
14. **JWT AT typing:** Is RFC 9068 `typ=at+jwt`/profile enforced when required by contract, without contaminating ID tokens?
15. **Issuer:** Is `iss` stable/trusted, never taken from untrusted `Host`/`Forwarded` headers?
16. **Audience:** Are AT audiences scoped to RSs and ID token audiences scoped to RPs/clients without cross-use?
17. **Subject/client:** Are `sub`/`client_id`/`azp`/actor semantics clearly defined per grant/profile?
18. **Scope:** Do claims hold exact authorized scopes, never substrings or client-injected roles?
19. **Custom claims:** Is PII minimized with clear schema/size/retention limits, keeping arbitrary business objects out of JWTs?
20. **Sender binding:** Is DPoP/mTLS `cnf` attached only after proof/certificate verification per profile?

### 19.3. Cryptography, Keys, and Time

21. **JWS algorithms:** Are algorithms and key types allowlisted without `alg=none`/algorithm confusion?
22. **Private keys:** Do KMS/HSM/keystores protect signing keys without hardcoding or leaking in JWKS?
23. **JWKS:** Are public keys sourced strictly from trusted issuer metadata/config, with scoped `kid`, never following attacker `jku`?
24. **Rotation:** Are overlap validity windows, RS JWKS refresh/caches, and emergency key-compromise procedures in place?
25. **KMS outage:** Does the AS fail closed rather than falling back to dev signers or skipping signatures?
26. **TTL:** Are AT/RT/ID/code/device lifetimes governed by policy rather than client parameters?
27. **Timestamps:** Are `iat`, `nbf`, `exp`, epoch units, overflow, and bounded skew validated?
28. **Revocation SLA:** Are offline JWT vs. opaque introspection and RS cache freshness quantified?
29. **Claims freshness:** Are role/tenant claims in JWTs prevented from acting as perpetual live ACLs?
30. **Token sizes:** Are JWT header sizes, claim cardinality, privacy, and gateway limits tested?

### 19.4. State/Persistence and Concurrency

31. **Authorization service:** Is persistent grant/token state protected with encryption, access controls, and retention?
32. **Code CAS:** Do concurrent redemptions of the same code commit at most one grant/token family?
33. **RT rotation:** Are old RTs atomically invalidated with reuse detection/family revocation per policy?
34. **No double-mint:** Do DB retries, queue redeliveries, and KMS timeouts avoid minting two RT descendants?
35. **Lost response:** Does a dropped HTTP 200 avoid re-serving tokens from an insecure code-replay cache?
36. **Commit-before-response:** Is grant/token-state consistency guaranteed before reporting request success?
37. **Multi-node:** Are 2+ AS nodes, DB isolation, Redis failover, replication lag, and region partitions tested?
38. **Logout race:** Are background refreshes prevented from writing new RTs into invalidated sessions?
39. **Opaque introspection:** Are `active`/audience/token purpose/scope mappings accurate with RS-specific caller authentication?
40. **Error handling:** When policy/crypto/stores are unavailable, are "temporary" bearer tokens never issued?

### 19.5. Spring Integration, Operations, and Testing

41. **SAS versions:** Are `OAuth2TokenGenerator`, `JwtGenerator`, customizers, and `TokenSettings` verified against the deployed version?
42. **Generator chain:** Does overriding `DelegatingOAuth2TokenGenerator` preserve ID tokens, codes, RT/device/custom grants?
43. **`SELF_CONTAINED` vs. `REFERENCE`:** Do registrations use the intended format paired with matching RS validators/introspection?
44. **JWT customizer:** Does it touch AT claims solely for `ACCESS_TOKEN`, avoiding contaminating OIDC ID token profiles?
45. **Opaque customizer:** Is claims metadata persisted and delivered cleanly over the RS introspection contract?
46. **Resource server tests:** Do tests verify issuer, signature/`active`, audience, purpose, timestamps, scopes, and object/tenant ACLs?
47. **Negative tests:** Are wrong scope/aud/tenant/subject, code replay, RT reuse, key errors, and token-type confusion tested?
48. **Positive tests:** Are valid issued tokens/flows verified as accepted before testing wrong-audience or expiration rejections?
49. **Log/privacy:** Are raw AT/RT/ID/code/verifier/client secrets absent from body logs, URLs/redirects, APM, and support tools?
50. **Operations:** Do metrics, signer rotation runbooks, token revocation/incident response, and issuance policy change controls have clear owners?

## 20. Self-Check Questions, References, and Conclusion

### 20.1. Twenty-Two Self-Check Questions

**Question 1. How does the token generator differ from the token endpoint?**

The **token endpoint** handles OAuth requests/grants/client authentication; the **token generator** builds token values and metadata/claims from a context **already authenticated and approved by the AS**. Authorization persistence and RS validation are separate layers.

**Question 2. Can the token generator read `scope=admin` directly from the HTTP request?**

No. Clients can **request** scopes, yet the AS must verify grants/clients/subjects/consent/policy; the generator receives only **authorized scopes**. If a customizer copies raw `scope` into a JWT, the AS signs unapproved privileges.

**Question 3. Can an opaque AT be a random string whose claims the RS cannot read directly?**

Yes. An opaque AT is typically a reference secret mapped by the AS to metadata; the RS uses trusted introspection and must still verify `active`/audience/purpose/scope/ACLs per contract.

**Question 4. Does signing a JWT keep its claims confidential?**

No. JWS JWTs protect authenticity/integrity; payloads are Base64url-decodable. Never put PII/secrets in JWTs. If confidentiality is needed, evaluate JWE or opaque formats with appropriate policies/software.

**Question 5. Does a validly signed JWT automatically grant permission to call every API in an organization?**

No. Resource Servers check **expected issuer, audience, token type, expiration, scope, and domain ACLs**; a valid signature does not prove the AT was meant for that RS.

**Question 6. Is a refresh token just a second access token with a longer TTL?**

No. RTs go to the **AS token endpoint** to obtain new ATs per grant/client policy; they have distinct rotation/reuse/revocation rules and must not be accepted by an RS as ATs.

**Question 7. Can an OIDC ID token be used as a Bearer AT?**

No. ID tokens are authentication assertions for the RP/client, `aud` is typically the client ID, and they carry OIDC validations (`nonce`/`auth_time`/`azp`). APIs need OAuth access token profiles targeting the right recipient/scope.

**Question 8. Why do opaque tokens require a CSPRNG?**

They are **bearer secrets**. If predictable via timestamps/counters/weak `Random`, attackers can guess active tokens and call RSs. High entropy, uniqueness constraints, and online abuse controls are all essential.

**Question 9. Does a unique `jti` on a token prevent bearer replay automatically?**

No. `jti` is merely an identifier; unless the RS tracks replay state, requires sender proof, or enforces revocation, the same bearer AT can be replayed repeatedly within its TTL.

**Question 10. Can `kid` in a JWT header be used as a URL to fetch signing keys freely?**

No. `kid` is a selector within a **trusted issuer-specific JWKS**. Never let unverified tokens specify attacker `jku`/`x5u` URLs or force verifiers to switch algorithms.

**Question 11. During key rotation, why is overlap between K-old and K-new needed?**

ATs issued under K-old may remain valid until `exp`. RSs need the corresponding verification key during the transition window; K-new must be published and cached before the AS starts signing with it. Key compromise may require emergency revocation instead of normal overlap.

**Question 12. If KMS signing is unavailable, should the AS sign with a test key?**

No. That is a fail-open security flaw. The AS should return a controlled error and refuse to issue untrusted tokens, restoring the signer/KMS via operational runbooks.

**Question 13. How do `OAuth2TokenFormat.SELF_CONTAINED` and `REFERENCE` differ?**

In Spring Authorization Server, `SELF_CONTAINED` typically yields offline-verifiable JWT ATs, whereas `REFERENCE` typically generates opaque ATs backed by metadata/introspection. **`TokenSettings` alone does not guarantee** audience/type/claims or revocation; configure generators, AS state, and RSs properly.

**Question 14. What does `DelegatingOAuth2TokenGenerator` do?**

It coordinates multiple `OAuth2TokenGenerator` instances based on token context/type/format, such as combining `JwtGenerator`, `OAuth2AccessTokenGenerator`, and `OAuth2RefreshTokenGenerator`. When replacing the default chain, test OIDC ID tokens/codes/device/custom grants for your version.

**Question 15. Why must `JwtEncodingContext` check token type before adding claims?**

Because the same JWT generator can create both **OAuth ATs** and **OIDC ID tokens**. Adding `typ=at+jwt` and `aud=orders-api` to an ID token causes cross-token-type confusion and breaks OIDC RP validation.

**Question 16. Can `exp` be set from a client-sent `expires_in` to improve availability?**

No. Clients do not override AS/token TTL policies; the generator computes lifetimes from a **trusted server clock** and registered client settings/risk policy, with maximum caps and overflow/skew checks.

**Question 17. Why can two AS nodes still mint two RTs from the same code even when the generator works properly?**

Because the flaw can reside in **grant consumption/persistence atomicity**, not the cryptographic generator. Cross-node one-winner CAS/transactions/unique issuance state are required—not single-JVM `synchronized`.

**Question 18. If the AS commits a grant yet the HTTP 200 drops, may the client reuse the code to receive AT/RTs?**

Not in standard Authorization Code Flow. Codes are single-use; the AS must reject reuse. The client treats the outcome as unknown and initiates a fresh authorization if needed rather than asking the AS to replay tokens from an already-consumed code like an insecure idempotency cache.

**Question 19. Does refresh-token rotation automatically detect attackers?**

Not merely by creating R2. The AS requires **durable family lineage, atomic invalidation of R1, detection when R1 is reused, revoke/quarantine policies**, and sender binding where applicable. Concurrent refresh requests must be tested.

**Question 20. Why is `active=true` from introspection insufficient for every Resource Server?**

Because an active token may have **`aud` targeting another API**, or be an RT/different purpose. The RS must verify resource/purpose/scope per the AS introspection contract, with caller-specific binding if metadata is absent plus domain ACLs.

**Question 21. Are already-issued, unexpired JWT ATs automatically rejected immediately after logout?**

No if the RS verifies JWTs offline without status/denylist checks. Evaluate AT TTL, revoke/grant state, RS introspection/session checks, sender constraints, and revocation freshness SLAs.

**Question 22. What is the most important test when replacing a custom token generator?**

A suite of **positive/negative integration tests** from valid grant through RS acceptance, plus concurrency/fault injection: accurate scopes/`aud`/type/issuer/keys, single-use codes, one-winner RT rotation, isolated OIDC ID tokens, opaque introspection, wrong-audience rejection, and fail-closed KMS/DB outages.

### 20.2. Standards and Implementation Guides

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): token endpoint, authorization grants, access/refresh tokens, single-use authorization codes, and client binding.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): PKCE, bearer/refresh token protection, resource isolation, reuse detection, and security practices for AS/RS.
- [RFC 7636 — Proof Key for Code Exchange](https://www.rfc-editor.org/rfc/rfc7636): `code_verifier`, `code_challenge`/`S256`, authorization code interception protection.
- [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519): `iss`/`sub`/`aud`/`iat`/`nbf`/`exp`/`jti` and JWT NumericDate semantics.
- [RFC 7515 — JSON Web Signature](https://www.rfc-editor.org/rfc/rfc7515): JWS, protected headers, signature algorithms, and key usage.
- [RFC 7517 — JSON Web Key](https://www.rfc-editor.org/rfc/rfc7517): JWK/JWKS, key types/`kid`, public verification keys.
- [RFC 7516 — JSON Web Encryption](https://www.rfc-editor.org/rfc/rfc7516): JWE confidentiality, distinct from JWS signatures.
- [RFC 8725 — JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): algorithm confusion, key trust, cross-JWT confusion, explicit typing, and issuer/audience checks.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): `typ=at+jwt`, OAuth JWT AT required claims/profile, and resource server validation.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): opaque/active token metadata, RS caller authorization, optional claims, and cache/security concerns.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): AT/RT revocation endpoint and contract.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource-bound access token requests, audience restriction.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): actor/subject/target token semantics and downstream delegation.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained access tokens and proof key binding.
- [RFC 8705 — OAuth 2.0 Mutual TLS](https://www.rfc-editor.org/rfc/rfc8705): mTLS client authentication and certificate-bound access tokens.
- [RFC 8628 — OAuth 2.0 Device Authorization Grant](https://www.rfc-editor.org/rfc/rfc8628): device code/user code generation, verification, and polling lifecycle.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID token profile, `iss`, `aud`, `nonce`/`auth_time`, RP/OP responsibilities.
- [OpenID Connect Discovery 1.0](https://openid.net/specs/openid-connect-discovery-1_0.html): issuer/OP metadata/JWKS trust.
- [Spring Authorization Server — Core Model Components](https://docs.spring.io/spring-authorization-server/reference/core-model-components.html): `RegisteredClient`/`TokenSettings`, `OAuth2AuthorizationService`, `OAuth2TokenGenerator`/customizers.
- [Spring Authorization Server — Protocol Endpoints](https://docs.spring.io/spring-authorization-server/reference/protocol-endpoints.html): authorization/token/introspection/revocation endpoints and grant policies.
- [Spring Authorization Server — Configuration Model](https://docs.spring.io/spring-authorization-server/reference/configuration-model.html): AS filters/beans/generator wiring and customization.
- [Spring Security — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): trusted `JwtDecoder`, issuer/audience/expiry validation, and scope mapping.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `OpaqueTokenIntrospector`, active/metadata validation.
- [Spring Security — OAuth2 Login and Client](https://docs.spring.io/spring-security/reference/servlet/oauth2/login/index.html): client registration, authorization code flow, and protected token usage.

**Key takeaway:** **The token generator in an Authorization Server constructs token values and claims from a context already authenticated and authorized by the AS**, never arbitrarily granting permissions from client requests. It can generate **opaque ATs with CSPRNG and server-side metadata**, **JWT ATs with a JWS signer/JWKS, `iss`/`aud`/`typ`/`scope`/`exp`**, **refresh tokens** under grant rotation policies, and **OIDC ID tokens** for RPs—each with its own purpose and validation rules. Spring Authorization Server provides **`OAuth2TokenGenerator`, `DelegatingOAuth2TokenGenerator`, `JwtGenerator`, `OAuth2AccessTokenGenerator`, `OAuth2RefreshTokenGenerator`, and customizers** to configure the pipeline per version. **Valid cryptography alone is not enough:** enforce client/grant/policy checks, sign/randomize securely, scope tokens to the exact resource/subject, commit authorization state **atomically** when required, block code replay/refresh-token reuse, protect keys/tokens/logs, monitor revocation, and rely on Resource Servers to verify issuer/audience/type/time/scope/object ACLs. **Even a validly signed JWT is a security bug if the AS issued excess privileges or the RS accepted the wrong token purpose.**
