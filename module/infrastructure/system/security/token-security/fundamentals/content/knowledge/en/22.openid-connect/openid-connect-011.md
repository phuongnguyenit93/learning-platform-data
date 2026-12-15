# Discovery metadata

**Discovery metadata** in **OpenID Connect (OIDC)** is a JSON document published by an **OpenID Provider (OP)** so a **Relying Party (RP)/OIDC Client** learns the **issuer**, protocol endpoints, location of the **JWKS** public key set, and which response types, subject types, and ID token signing algorithms the OP supports. Instead of manually hardcoding URLs for the authorization endpoint, token endpoint, UserInfo endpoint, and JWKS, clients can retrieve standard configuration via **OpenID Connect Discovery 1.0**.

This lesson belongs to the **OpenID Connect** chapter of module **SECURITY_TOKEN_SECURITY_FUNDAMENTALS**. Its contents connect trust models, token lifecycles, JWT and opaque tokens, access/refresh/ID tokens, OAuth 2.0/OIDC authentication–authorization, claims like `iss`/`aud`/`exp`, scopes, audiences, storage, and revocation. The lesson focuses on **Discovery metadata**, without turning configuration documents into an authentication or permission-granting mechanism.

**Critical principle:** **discovery tells you what an OP declares about itself**, yet **does not by itself make that OP trustworthy**. The client must determine **trusted issuers from initial configuration/policy**, fetch metadata safely, **match `issuer` exactly**, constrain endpoints/algorithms, and only then use keys from `jwks_uri` to verify tokens. Configuration containing many "valid-looking" URLs pointing to an attacker's OP **must never become a trust anchor merely because it returns HTTP 200**.

## 1. What problem does discovery metadata solve?

Consider the Java application `orders-web` needing to sign users in via OIDC and call Orders API with an OAuth access token. The application must know at least:

- **The OP's issuer** expected to handle logins: the exact identifier of the party issuing ID tokens.
- **Authorization endpoint**: the URL the browser is directed to for user login/consent.
- **Token endpoint**: the URL where the client exchanges authorization codes for tokens.
- **JWKS URI**: where to fetch OP-published public keys to verify ID token signatures.
- **Protocol capabilities**: whether `response_type=code` is supported, whether PKCE S256 is supported, which algorithms ID tokens use, and which client authentication methods fit.
- **UserInfo endpoint**, if user claims need to be fetched via an access token.

Entering these URLs manually in multiple places invites pointing at the wrong issuer, breaking after config changes, or missing key rotations. **Discovery** standardizes the metadata document for these details.

~~~mermaid
flowchart LR
    RP["OIDC Client / Relying Party"]
    CFG["Trusted issuer from config"]
    OP["OIDC Provider"]
    MD[("OIDC configuration JSON")]
    JWKS[("Public JWK Set")]
    API["Resource Server"]

    CFG -->|"Pre-selected issuer identifier"| RP
    RP -->|"GET /.well-known/openid-configuration over HTTPS"| OP
    OP --> MD
    MD -->|"issuer, endpoints, algorithms, jwks_uri"| RP
    RP -->|"GET jwks_uri over HTTPS"| JWKS
    JWKS -->|"Public keys"| RP
    RP -->|"Authorization Code + PKCE"| OP
    OP -->|"ID token + access token"| RP
    RP -->|"Verify ID token using metadata + JWKS"| RP
    RP -->|"Access token for right audience"| API
~~~

**Discovery does not issue tokens**, does not authenticate users, does not create authorization grants, and does not grant API access permissions to clients. It merely helps clients configure **other steps** properly.

### Common terms

| Term | Meaning |
|---|---|
| **OP (OpenID Provider)** | OIDC-capable Authorization Server issuing ID tokens |
| **RP (Relying Party)** | Application trusting an OP to authenticate users via OIDC |
| **Issuer Identifier** | HTTPS value identifying the OP, also the expected `iss` claim in ID tokens |
| **Provider Configuration Document** | JSON at the well-known URL used for OIDC Discovery |
| **JWKS (JSON Web Key Set)** | Set of public keys published by the OP, typically for verifying JWT/JWS |
| **Metadata field** | Standardized key–value pair such as `authorization_endpoint`, `jwks_uri` |
| **Discovery bootstrap** | Step of fetching config from a trusted issuer or via policy-governed dynamic discovery |

## 2. From issuer to `/.well-known/openid-configuration`

For a simple issuer:

~~~text
Issuer:
    https://login.example.test

OIDC Provider Configuration URL:
    https://login.example.test/.well-known/openid-configuration
~~~

For an issuer with a path, **under OIDC Discovery 1.0 rules**, append `/.well-known/openid-configuration` **after the issuer's path**:

~~~text
Issuer:
    https://login.example.test/realms/shop

OIDC Provider Configuration URL:
    https://login.example.test/realms/shop/.well-known/openid-configuration
~~~

These are **dummy addresses for learning**, not a real provider.

**Requirements for an OIDC Issuer Identifier:**

- Must be an HTTPS URL with a host; may include a path.
- Must contain no **query** or **fragment**.
- Distinguished strictly by exact identifier: `https://login.example.test/realms/shop` differs from `https://login.example.test/realms/admin`.
- Clients must not strip paths, append slashes, swap tenants, rewrite schemes, or swap hosts just because another URL "looks close".
- During implementation, follow **OIDC Discovery** URL placement rules; **OAuth 2.0 Authorization Server Metadata (RFC 8414)** places well-known segments **differently from OIDC** for issuers with paths.

Invalid example:

~~~text
Trusted issuer config:
    https://login.example.test/realms/shop

Returned metadata:
    "issuer": "https://login.example.test/realms/admin"

Result:
    REJECT — issuer mismatch, despite same host and HTTPS.
~~~

**Never use metadata to silently change the trusted issuer:** if metadata returns a different issuer, the client must **reject discovery or fail configuration**, never silently overwriting `expectedIssuer` with the response value.

## 3. Sequence from bootstrap to ID token verification

~~~mermaid
sequenceDiagram
    autonumber
    participant APP as Java OIDC Client
    participant CFG as Trusted configuration
    participant OP as OpenID Provider
    participant JWKS as Public JWK Set endpoint
    participant B as User Browser

    APP->>CFG: Read expected issuer, client registration, allowed algorithms
    CFG-->>APP: https://login.example.test/realms/shop
    APP->>OP: GET issuer/.well-known/openid-configuration
    OP-->>APP: JSON issuer/endpoints/jwks_uri/capabilities
    APP->>APP: Validate HTTPS, exact issuer, endpoint policy
    APP->>JWKS: GET jwks_uri (TLS, bounded fetch)
    JWKS-->>APP: Public signing keys
    APP->>APP: Cache metadata/keys per issuer, expiry, and policy
    APP->>B: Redirect to trusted authorization_endpoint
    B->>OP: Authorization Code + PKCE
    OP-->>B: Redirect code + state
    B-->>APP: OAuth callback
    APP->>OP: POST code + PKCE verifier at token_endpoint
    OP-->>APP: ID token (+ access/refresh tokens per grant)
    APP->>APP: Verify signature + iss + aud + exp/iat + nonce if used
    APP-->>B: Create application session per policy
~~~

Each step has a distinct job:

1. **Bootstrap trust**: choose registered issuer and client from trusted configuration.
2. **Discovery**: fetch metadata from the issuer over HTTPS, verifying `issuer` and capabilities.
3. **Key discovery**: fetch public keys from the policy-approved `jwks_uri`.
4. **Authorization Code + PKCE**: run login/consent and code exchange.
5. **ID token validation**: verify signature and claims. Only after this step may the authentication result be used.
6. **API authorization**: Resource Server independently checks access tokens, audience, scope, and object permissions.

**No step permits an RP to trust a JWT solely because its payload has the right `iss` without verifying the signature using trusted keys.**

## 4. Complete OIDC Discovery JSON example

Example request to:

~~~http
GET /realms/shop/.well-known/openid-configuration HTTP/1.1
Host: login.example.test
Accept: application/json
~~~

Illustrative HTTP response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=300
ETag: "metadata-v3"
~~~

Illustrative JSON for an OP supporting **Authorization Code + PKCE**:

~~~json
{
  "issuer": "https://login.example.test/realms/shop",
  "authorization_endpoint": "https://login.example.test/realms/shop/oauth2/authorize",
  "token_endpoint": "https://login.example.test/realms/shop/oauth2/token",
  "userinfo_endpoint": "https://login.example.test/realms/shop/oidc/userinfo",
  "jwks_uri": "https://login.example.test/realms/shop/keys",
  "response_types_supported": [
    "code"
  ],
  "response_modes_supported": [
    "query",
    "form_post"
  ],
  "grant_types_supported": [
    "authorization_code",
    "refresh_token"
  ],
  "subject_types_supported": [
    "public",
    "pairwise"
  ],
  "id_token_signing_alg_values_supported": [
    "RS256",
    "ES256"
  ],
  "scopes_supported": [
    "openid",
    "profile",
    "email",
    "orders:read"
  ],
  "claims_supported": [
    "sub",
    "iss",
    "aud",
    "exp",
    "iat",
    "auth_time",
    "nonce",
    "email",
    "email_verified"
  ],
  "token_endpoint_auth_methods_supported": [
    "none",
    "client_secret_basic",
    "private_key_jwt"
  ],
  "code_challenge_methods_supported": [
    "S256"
  ],
  "revocation_endpoint": "https://login.example.test/realms/shop/oauth2/revoke",
  "end_session_endpoint": "https://login.example.test/realms/shop/oidc/logout",
  "authorization_response_iss_parameter_supported": true
}
~~~

**This is a dummy learning document**, not a real OP endpoint or metadata. A real OP may publish a different set of fields, include extensions, or omit several **optional** fields.

**Distinguish "advertised" from "permitted":** `scopes_supported` indicates scopes the OP understands; it does **not** prove client `orders-web` has been granted all those scopes. `grant_types_supported` describes OP capabilities, not automatic grant permission for every client.

## 5. Key fields and OIDC Discovery requirements

Mandatory fields in OpenID Connect Discovery 1.0:

| Field | Requirement/note | Purpose |
|---|---|---|
| **`issuer`** | **REQUIRED** | OP identifier; must match configured issuer and ID token `iss` claim |
| **`authorization_endpoint`** | **REQUIRED** | Entry point for browser authorization requests |
| **`token_endpoint`** | **REQUIRED**, unless the OP supports only Implicit Flow per OIDC Discovery | Endpoint to exchange codes and execute corresponding token grants |
| **`jwks_uri`** | **REQUIRED** | Public keys URL for verifying JWT/JWS signatures |
| **`response_types_supported`** | **REQUIRED** | Supported OP response types, e.g., `code` |
| **`subject_types_supported`** | **REQUIRED** | `public`, `pairwise` subject identifiers, or both |
| **`id_token_signing_alg_values_supported`** | **REQUIRED** | JWS algorithms supported by OP for signing ID tokens; `RS256` must be listed per OIDC Discovery |

Common optional/recommended fields:

| Field | Purpose | Risk of misinterpretation |
|---|---|---|
| `userinfo_endpoint` | UserInfo API; recommended in Discovery | Not every client needs to call it |
| `registration_endpoint` | Dynamic Client Registration when supported by OP | Never auto-register clients at arbitrary unfamiliar OPs |
| `scopes_supported` | OP-published scopes | Does not guarantee user consent or client entitlement |
| `claims_supported` | Claims the OP may provide | Does not guarantee tokens/UserInfo always contain all claims |
| `response_modes_supported` | Ways authorization responses are packaged | Client must support them; do not infer from response type |
| `grant_types_supported` | OAuth grants supported by OP | Client remains constrained by registration/policy |
| `token_endpoint_auth_methods_supported` | Supported client auth methods | `none` fits only registered public clients; `client_id` is not a secret |
| `code_challenge_methods_supported` | PKCE methods advertised via metadata extension | Does not replace AS enforcement of PKCE verification |
| `id_token_encryption_alg_values_supported` and `...enc...` | JWE ID token algorithms if deployed | Distinguish **encryption** from **signing** |
| `end_session_endpoint` | OIDC logout/profile extension | Not a mandatory OIDC Core endpoint |
| `revocation_endpoint` | OAuth Token Revocation (RFC 7009) | Does not guarantee offline-verified JWTs at APIs are blocked immediately |
| `introspection_endpoint` | OAuth Token Introspection (RFC 7662) if present | Does not mean every API must introspect JWTs |
| `device_authorization_endpoint` | Device Grant RFC 8628 if supported | Not part of standard Authorization Code flow |
| `authorization_response_iss_parameter_supported` | AS supports `iss` in authorization responses per RFC 9207 | Must handle mix-up properly, not just read boolean |

Default values are defined by certain profiles/specs when **optional fields are absent**. Never assume "missing metadata means endpoint/feature does not exist" or "missing means enabled". OIDC/OAuth libraries must apply **standard defaults and exact client policies**; for sensitive algorithms and grants, prefer explicit allowlist configuration.

## 6. `issuer` is the most critical trust boundary

**`issuer` is the OP's logical identifier**, not just a "similar" hostname. In an OIDC ID token, the `iss` claim must equal the expected issuer value.

An RP configured with:

~~~text
EXPECTED_ISSUER:
https://login.example.test/realms/shop
~~~

may encounter metadata:

| Metadata `issuer` | Result | Why |
|---|---|---|
| `https://login.example.test/realms/shop` | Acceptable pending remaining checks | Exact match |
| `https://login.example.test/realms/admin` | **Reject** | Wrong tenant/path |
| `https://login.example.test/realms/shop/` | **Reject** if expected has no trailing slash | Issuer string differs |
| `http://login.example.test/realms/shop` | **Reject** | Not an HTTPS issuer |
| `https://attacker.example.test` | **Reject** | Not the configured issuer |
| `https://login.example.test/realms/shop?x=1` | **Reject** | OIDC issuers have no query |
| URL with `#fragment` | **Reject** | OIDC issuers have no fragment |

**Never auto-normalize to "fix" an issuer mismatch** by adding/removing slashes or switching tenants, as that could turn an unselected OP into a trusted one. The issuer matching rule in OIDC is **exact string match** against the Issuer Identifier.

### Tenants and caching

In multi-tenant/multi-issuer environments, **cache metadata and JWKS keyed by exact issuer**, not solely by hostname or `kid`. Two tenants on the same host can maintain separate policies and key sets. Mis-keyed caching could let tenant A's tokens validate against tenant B's configuration.

## 7. Fetching metadata over HTTPS is insufficient if bootstrap is flawed

HTTPS/TLS secures communication with the OP's host, yet **if the client takes the host from attacker-supplied data and trusts everything inside**, TLS merely authenticates the attacker's server.

Safe design:

1. **Trust pre-selected (pinned) issuers** from admin/configuration, or use dynamic discovery governed by a clear trust policy.
2. Enforce **HTTPS**, validating certificates, hostnames, and TLS; never disable certificate verification on errors.
3. Fetch the issuer's well-known URL; never switch to a URL inside the response as a new issuer.
4. Restrict HTTP client **redirects** when fetching metadata/JWKS; if redirects are allowed, validate every hop against the same policy.
5. Enforce response size limits, timeouts, content types, JSON parser depth, and resource caps to prevent DoS.
6. Verify **exact issuer**, required fields, enum values, and endpoint schemes/hosts per policy.
7. Pin an **allowlist of algorithms, client authentication methods, and grants** permitted by the application.
8. Cache with bounded TTLs/controls, log configuration events without secrets, and alert on unexpected changes.

**Never fetch arbitrary URLs from user input/email to find a "user's issuer" without SSRF controls and tenant allowlists.** Discovery is a network HTTP fetch by the client; without URL restrictions, it carries full **SSRF**, DNS rebinding, and internal metadata service risks.

## 8. What does `jwks_uri` contain and not contain?

`jwks_uri` points to the **JSON Web Key Set (JWKS)** published by the OP. The public keys inside are typically used by RPs to verify **JWS signatures on ID tokens**.

Illustrative JWKS structure (keys have **no real cryptographic value**):

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "sig-key-2026-11",
      "use": "sig",
      "alg": "RS256",
      "n": "PUBLIC_MODULUS_BASE64URL_PLACEHOLDER",
      "e": "AQAB"
    }
  ]
}
~~~

- `kty=RSA` is the key family. For EC, JWKs carry fields like `crv`, `x`, `y`.
- `kid` is a **key identifier used to select candidate keys**, not a secret or proof a key is trusted.
- `use=sig` declares signing usage (when published).
- `alg=RS256` describes the intended algorithm (when present), **without letting the client drop its own algorithm allowlist**.
- `n`/`e` carry **RSA public key** components; the placeholder string above is **not** a valid modulus.
- Public JWKS **must never contain private key material** such as `d`, `p`, `q`.

**`jwks_uri` does not have to share the exact origin with the issuer in every deployment.** What matters is that the URL came from **trusted issuer metadata**, is fetched securely, and is **approved by policy**. Single-host deployments can enforce same-host; OPs hosting keys elsewhere require explicit allowlists/approvals rather than opening arbitrary host access.

### Never trust URLs inside JWT headers

A JWT may carry header:

~~~json
{
  "alg": "RS256",
  "kid": "sig-key-2026-11",
  "typ": "JWT"
}
~~~

The client uses `kid` only to select a key from the **JWKS already bound to the trusted issuer**. Never fetch URLs embedded by an attacker in `jku`, `x5u`, or arbitrary token fields and treat them as a new key source.

**`kid` does not prove a valid signature.** Perform cryptographic verification with permitted algorithms/key types; never just match key names or Base64url-decode payloads.

## 9. Verifying ID tokens with metadata and JWKS

An ID token is a **JWT** issued by the OP to an **OIDC Client** representing an authentication result. RPs should use a maintained JOSE/OIDC library rather than implementing RSA/ECDSA/JWS math manually.

Illustrative **unsigned ID token payload**:

~~~json
{
  "iss": "https://login.example.test/realms/shop",
  "sub": "user-pseudonym-8f2",
  "aud": "orders-web",
  "exp": 1800003600,
  "iat": 1800000000,
  "nonce": "nonce-from-request-if-used",
  "email_verified": true
}
~~~

**This is a learning JSON payload only**, not a JWT that can be trusted or used to log in. `exp`/`iat` are illustrative numbers; real validation checks current clock time and policy lifetimes.

### Checks to perform

| Check | How to perform? | If skipped |
|---|---|---|
| **Signature** | Use only fetched public keys bound to trusted issuer/allowed alg | Accepts forged tokens |
| **`iss`** | **Exact match** to configured/discovered issuer | Confuses OP/tenant |
| **`aud`** | Contains RP's client ID; check `azp` when profile requires | Accepts tokens meant for another app |
| **`exp`** | Token unexpired per clock/skew policy | Accepts stale tokens |
| **`iat`** | Valid timestamp per profile/policy | Accepts tokens with anomalous times |
| **`nonce`** | If nonce was sent, verify matching claim per OIDC profile | Increases token replay/mix-up risk |
| **`auth_time`/ACR/AMR** | Check when client needs reauthentication/assurance policy | Misjudges authentication level |
| **`sub`** | Valid subject, identified alongside `iss` and subject type | Confuses users across OPs/tenants |
| **`at_hash`/`c_hash`** | Verify when applicable to flow/profile | Loses binding to access token/code in those flows |

**An access token is not an ID token.** A JWT access token may also carry `iss`/`aud`/`sub`, yet its `aud` is usually a **Resource Server**, not the RP's client ID. The RP **must not use an access token as an ID token**; the Resource Server **must not accept an ID token as an API credential**.

### Verification pseudocode

~~~text
verifyOidcIdToken(jwt, transaction, trustedProvider):
    reject malformed token / unsupported typ or alg per profile
    header = parseUntrustedHeader(jwt)
    require header.alg in clientAllowedIdTokenAlgorithms
    jwks = cachedKeysFor(trustedProvider.issuer)

    candidateKey = selectKeyByKidAndKeyType(jwks, header.kid, header.alg)
    require candidateKey is from trusted JWKS for expected issuer
    verifyJwsSignature(jwt, candidateKey, header.alg)

    claims = parseVerifiedPayload(jwt)
    require claims.iss == trustedProvider.issuer
    require claims.aud contains registered client_id
    validate azp if required by OIDC Core
    require claims.exp valid and claims.iat valid under policy
    if transaction.usedNonce:
        require claims.nonce == transaction.expectedNonce
    validate auth_time/acr/amr and at_hash/c_hash when applicable
    establish authentication for (issuer, subject) only after PASS
~~~

**Pseudocode, not ready-made library APIs.** Claim checks must follow the OIDC profile, crypto library, and authorization response context; never copy these steps as a "homemade JWT parser".

## 10. Algorithms and handling `alg=none`

`id_token_signing_alg_values_supported` states what ID token signing algorithms the OP advertises. Yet **clients must accept only algorithms allowed by registration/security policy**.

Example client policy:

~~~text
OP metadata advertises:
    ["RS256", "ES256"]

Client allowed ID token algorithms:
    ["RS256"]

Negotiated/use-allowed:
    ["RS256"]
~~~

Never:

- Let the JWT header `alg` decide which algorithm is trusted.
- Accept `alg=none` just because a parser yields a readable payload.
- Use symmetric HS256 to "verify" an RS256 signature with public key bytes (algorithm confusion).
- Auto-downgrade to weak algorithms if metadata lacks a client-supported algorithm.
- Fetch public keys from a token-supplied `jku`.
- Use a client secret as an RSA public key or swap key purposes.

**OIDC permits a few specialized profiles/configs involving `none`**, yet it must never be treated as a safe default. For apps using asymmetrically signed ID tokens, configure an **explicit allowlist** like RS256/ES256 per registration, require signatures, and reject mismatched headers/metadata.

**Discovery does not mean "permit every advertised algorithm".** Client policy **must restrict the permitted set**, and the OP must still enforce algorithms per registration/config.

## 11. JWKS rotation, caching, and unknown `kid`

OPs rotate signing keys periodically or during incidents. RPs should not pin one public key forever, yet must also never **refresh JWKS unboundedly for any attacker-chosen `kid`**.

~~~mermaid
sequenceDiagram
    autonumber
    participant OP as OpenID Provider
    participant CACHE as RP JWKS cache
    participant RP as RP Token Verifier

    OP->>OP: Currently signing with K1
    CACHE->>OP: GET jwks_uri
    OP-->>CACHE: JWKS public K1 (cache headers)
    OP->>OP: Publish K2 before using it
    CACHE->>OP: Refresh per cache policy
    OP-->>CACHE: JWKS containing K1 and K2
    OP->>RP: ID token signed with K2
    RP->>CACHE: Look up kid K2 from trusted issuer
    CACHE-->>RP: Public K2
    RP->>RP: Verify signature + iss/aud/exp/nonce
    OP->>OP: Wait for K1 tokens to expire then remove K1 per policy
~~~

### Rotation principles

1. **Cache per issuer/JWKS URI and algorithm policy**; never pool keys from two tenants sharing a `kid`.
2. Respect HTTP caching hints (`Cache-Control`, `ETag`) where appropriate, bounded by security-policy min/max TTLs.
3. Upon encountering an **unknown `kid`**, trigger **at most a rate-limited single refresh** with stampede protection. Never fire a new fetch for every attacker token/header.
4. Never keep stale JWKS indefinitely if a key was revoked; simultaneously weigh availability during temporary OP outages.
5. OPs should **publish the new key before signing with it**, and retain the old public key until valid tokens signed by it expire, barring emergency revocation.
6. If metadata `jwks_uri` changes unexpectedly, alert and review rather than silently trusting arbitrary URLs.
7. Emergency revocation needs its own policy: **caches do not automatically know a key was compromised** until refreshed/purged.

**JWKS rotation is not refresh token rotation.** JWKS holds ID token/JWT signing keys; refresh-token rotation limits replay of **credentials used to mint new tokens**.

## 12. Endpoint discovery does not replace client registration

An OP may advertise:

~~~json
{
  "response_types_supported": ["code"],
  "grant_types_supported": [
    "authorization_code",
    "refresh_token"
  ],
  "token_endpoint_auth_methods_supported": [
    "none",
    "client_secret_basic",
    "private_key_jwt"
  ],
  "code_challenge_methods_supported": ["S256"]
}
~~~

Yet `orders-web` still needs registration:

~~~text
client_id                 = orders-web
redirect_uri              = https://app.example.test/auth/callback
grant_type                = authorization_code
response_type             = code
token_endpoint_auth       = private_key_jwt (if registered)
PKCE                      = S256
allowed_scopes            = openid profile orders:read (per policy)
~~~

**Distinctions:**

- **Provider metadata:** **general** capabilities of the OP.
- **Client registration:** what a **specific client is allowed** and required to do.
- **Authorization request:** permissions/grants the client asks for in a **specific transaction**.
- **Consent/policy:** what the OP actually approves.
- **Token claims:** permissions/audience the AS **actually issued**.

If metadata lists `private_key_jwt` yet the client is registered only for `client_secret_basic`, the client cannot switch auth methods solely because the OP advertises it. For **public SPA/native clients**, never send hardcoded client secrets; if `none` is permitted by registration, PKCE and client/redirect bindings remain required per policy.

## 13. Discovery and Authorization Code + PKCE

OIDC Authorization Code Flow typically begins as:

~~~http
GET /realms/shop/oauth2/authorize?response_type=code&client_id=orders-web&redirect_uri=https%3A%2F%2Fapp.example.test%2Fauth%2Fcallback&scope=openid%20profile&state=<STATE>&code_challenge=<S256_CHALLENGE>&code_challenge_method=S256&nonce=<NONCE> HTTP/1.1
Host: login.example.test
~~~

- `authorization_endpoint` must come from **verified metadata**.
- `response_type=code` must be supported by the OP and allowed by client registration.
- `openid` in `scope` signals an OIDC request; without OIDC, an OAuth token response will not inherently include an ID token.
- `state` binds the callback to the transaction; `nonce` is verified if sent and per OIDC profile.
- `code_challenge_method=S256` must be supported by OP and verified by AS during code exchange.
- `redirect_uri` must match registration; metadata **does not** grant freedom to pick arbitrary redirects.

After the authorization callback, the client posts the authorization code + `code_verifier` to the verified **`token_endpoint`** over HTTPS, using registered client authentication. The OP returns an access token and **ID token** in a successful OIDC Code Flow; a refresh token may accompany them if grant/policy allows.

**Never use metadata to switch token endpoints based on per-user callback responses.** Every authorization transaction must bind its expected issuer, redirect URI, client ID, and trusted token endpoint before receiving the code; this also defends against **authorization server mix-up**.

## 14. Discovery and UserInfo, scopes, claims

Metadata `userinfo_endpoint` tells the RP where to call the **UserInfo API** with an appropriately granted access token. It **does not** permit sending an ID token or refresh token to the UserInfo endpoint.

Example request:

~~~http
GET /realms/shop/oidc/userinfo HTTP/1.1
Host: login.example.test
Authorization: Bearer <ACCESS_TOKEN_FOR_USERINFO>
Accept: application/json
~~~

Example UserInfo JSON response:

~~~json
{
  "sub": "user-pseudonym-8f2",
  "name": "Alex Example",
  "email": "alex@example.test",
  "email_verified": true
}
~~~

**UserInfo `sub` must be matched against `sub` in the verified ID token** per OIDC Core. If they do not match, the client **MUST NOT** consume those UserInfo claims; session/token/subject mix-up may have occurred.

### Difference between supported scopes and granted scopes

| Property | What does it tell you? | What does it NOT prove? |
|---|---|---|
| `scopes_supported` | OP can understand certain scopes | Client was granted all those scopes |
| `claims_supported` | OP can supply certain claims | Every request will contain all those claims |
| `scope=openid profile email` request | Client asks for OIDC + scoped claims | AS will grant all of them |
| Token response `scope` | Scopes actually granted per contract | Client has permissions beyond scope or object-level policy |
| Access token `aud`/`scope` | Resource Server must verify and authorize | RP logged in simply because a token exists |
| ID token `sub` | OP authentication subject for RP | Email is a globally stable identity key |

**`sub` identifies the user within the issuer's context.** Use the (`iss`, `sub`) pair as the stable identity key per policy; never use email as the primary security identity, since emails can change, be unverified, or collide across issuers.

## 15. Subject types: public and pairwise

`subject_types_supported` in OIDC metadata advertises the `sub` types the OP can issue:

- **`public`:** the same user usually shares a common subject identifier across clients of that OP under public mode.
- **`pairwise`:** the OP can compute different subject identifiers per sector identifier/client relationship to hinder cross-RP user correlation via `sub`.
- Client registration and OP policy dictate which type is used; merely seeing `pairwise` in metadata does not mean your client is configured for it.

### Impact on the user database

If `orders-web` keys identity by `email` and a user changes email or signs in through another issuer, accounts can be confused. Use **`issuer + subject`** as the identity key along with a verified account-linking policy. If an OP switches subject type (public→pairwise) or sector configuration, **never auto-merge users** on unverified email.

**Discovery reports subject type capabilities**, without letting clients treat `sub` as a global identifier arbitrarily.

## 16. OIDC Discovery differs from OAuth 2.0 Authorization Server Metadata

Both specifications share many fields, yet **must not be treated as completely interchangeable**.

| Aspect | OpenID Connect Discovery 1.0 | RFC 8414 OAuth AS Metadata |
|---|---|---|
| Goal | Discover **OpenID Provider**, ID token/UserInfo, and OAuth endpoints | Discover **OAuth Authorization Server** and OAuth capabilities |
| Common well-known | `/.well-known/openid-configuration` | `/.well-known/oauth-authorization-server` |
| Issuer with path | OIDC appends well-known **after the issuer path** | RFC 8414 inserts well-known using a **different placement rule** for path issuers |
| OIDC-specific fields | `subject_types_supported`, `id_token_signing_alg_values_supported`, claims/UserInfo | Does not require these OIDC fields by default |
| JWKS | Public signing keys for OP/ID tokens and related profiles | May publish JWKS for OAuth/JWT access token profiles |
| Validation | OIDC exact issuer match + ID token validation | OAuth AS trust/issuer endpoint + OAuth token/profile validation |
| Compatibility | Many OPs support both | An AS exposing RFC 8414 does not automatically support OIDC |

**Path warning:** never construct an RFC 8414 URL by habit and apply it to an OIDC issuer with a path, or vice versa. In libraries, specify the exact discovery profile needed and **verify `issuer` in the JSON matches the chosen issuer**.

OAuth metadata with only `token_endpoint`/`jwks_uri` **does not automatically make an AS an OIDC OP**. OIDC requires proper registration/profile, `openid` scope, ID tokens, and OIDC Core rules.

## 17. WebFinger: when to discover issuers dynamically?

OIDC Discovery 1.0 also describes using **WebFinger (RFC 7033)** to discover an issuer from a user's identifier in products supporting **dynamic OP discovery**. This is a **separate step** from fetching the Provider Configuration JSON of a known issuer.

Illustrative example:

~~~http
GET /.well-known/webfinger?resource=acct%3Aalice%40example.test&rel=http%3A%2F%2Fopenid.net%2Fspecs%2Fconnect%2F1.0%2Fissuer HTTP/1.1
Host: example.test
Accept: application/jrd+json
~~~

Example WebFinger response:

~~~json
{
  "subject": "acct:alice@example.test",
  "links": [
    {
      "rel": "http://openid.net/specs/connect/1.0/issuer",
      "href": "https://login.example.test/realms/shop"
    }
  ]
}
~~~

The app may subsequently fetch OIDC metadata from the discovered issuer **only if that issuer passes trust policy**.

**Major risk:** dynamic WebFinger can turn user input into arbitrary URL fetches or let an attacker advertise an issuer the RP trusts. Therefore:

- For single-OP enterprise systems, **pinning the issuer** is simpler and easier to audit than WebFinger.
- If deploying dynamic discovery, enforce a **tenant/domain allowlist**, SSRF defenses, identity↔issuer mapping rules, OP/client registration verification, and onboarding governance.
- Never allow users to enter `https://127.0.0.1`, cloud metadata IPs, or internal URLs for the server to fetch unchecked.
- Never treat a WebFinger response as consent, client registration, or proof an issuer is safe.
- After selecting a valid issuer, still **fetch and verify OIDC metadata** and ID tokens against that exact issuer.

## 18. Security risks: metadata poisoning, mix-up, and SSRF

~~~mermaid
flowchart TD
    A["Client needs OP config"] --> B{"Issuer from trusted configuration?"}
    B -->|"No / arbitrary user input"| X["STOP: SSRF/rogue OP risk"]
    B -->|"Yes"| C["Fetch OIDC metadata over HTTPS + limits"]
    C --> D{"JSON issuer exact match?"}
    D -->|"No"| Y["Reject: issuer substitution"]
    D -->|"Yes"| E{"Endpoints/JWKS URLs within policy?"}
    E -->|"No"| Z["Reject: endpoint SSRF/substitution"]
    E -->|"Yes"| F{"Required fields/capabilities/alg allowlist OK?"}
    F -->|"No"| W["Reject: invalid/unsafe provider metadata"]
    F -->|"Yes"| G["Cache config per issuer; fetch JWKS safely"]
    G --> H["OIDC flow + token validation"]
~~~

### Attack vectors

| Attack | Mechanism | Defense |
|---|---|---|
| **Rogue OP / metadata poisoning** | RP trusts self-declared issuer supplied by attacker | Bootstrap trust, exact issuer, allowlist, reviewed onboarding |
| **SSRF via issuer** | Server fetches user-supplied URL targeting loopback/private IP/cloud metadata | Never fetch arbitrary URLs; host/IP allowlists, DNS rebinding checks, outbound restrictions |
| **SSRF via `jwks_uri`** | Metadata points to internal address or attacker endpoint | URL policy, TLS, no redirects, controlled egress |
| **Authorization server mix-up** | Code/verifier from issuer A sent to token endpoint B | Bind issuer/client/redirect/token endpoint to transaction; RFC 9207 `iss` when applicable |
| **Cross-tenant key confusion** | JWKS cached by `kid` without issuer | Partition cache by issuer + key policy |
| **JWT `jku` injection** | JWT header steers verifier to attacker key URL | Fetch keys only from trusted metadata's JWKS |
| **Algorithm downgrade/confusion** | Client accepts unregistered `alg` | Algorithm allowlist, matching key type, reject unsupported |
| **Malicious redirect** | Metadata/JWKS GET auto-follows to unfamiliar host | No redirects or validate every hop destination |
| **Metadata cache poisoning** | Bad config cached/rolled out across tenants | Pin issuer, signature/TLS trust, per-tenant cache, drift monitoring |
| **Unknown kid DoS** | Flood JWTs with random `kid` forcing repeated JWKS fetches | Bounded refresh, rate limit, single-flight cache, circuit breaker |
| **Stale/revoked key** | RP trusts OP-removed key for too long | Cache TTL, urgent refresh/revoke mechanism, tested rotation |

**Merely having `https` on every URL is never enough:** HTTPS can connect completely securely to an attacker-owned server. The trust anchor must exist **before** discovery.

## 19. Java 17 + Jackson: bounded metadata fetching and validation

The Java snippet below illustrates **only the OIDC metadata bootstrap step**, without implementing code exchange or JWT cryptography. It uses **JDK 17 HttpClient** and **Jackson Databind** (requires Jackson in project dependencies), caps JSON size, and **never follows HTTP redirects**.

Example assuming a trusted OP with a fixed issuer:

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Locale;
import java.util.Set;

public final class TrustedOidcDiscovery {
    private static final String EXPECTED_ISSUER =
            "https://login.example.test/realms/shop";

    // OIDC Discovery: suffix appended after issuer path.
    private static final URI METADATA_URI = URI.create(
            EXPECTED_ISSUER + "/.well-known/openid-configuration"
    );

    // Illustrative policy for this deployment only;
    // a real OP may require additional approved hosts.
    private static final Set<String> ALLOWED_HOSTS =
            Set.of("login.example.test");
    private static final int MAX_METADATA_BYTES = 256 * 1024;

    private static final ObjectMapper JSON = new ObjectMapper();

    public record Provider(
            String issuer,
            URI authorizationEndpoint,
            URI tokenEndpoint,
            URI jwksUri
    ) {}

    private static String requiredText(JsonNode root, String name) {
        JsonNode value = root.path(name);
        if (!value.isTextual() || value.asText().isBlank()) {
            throw new IllegalArgumentException(
                    "Missing or invalid metadata field: " + name
            );
        }
        return value.asText();
    }

    private static boolean containsText(
            JsonNode root, String name, String expected
    ) {
        JsonNode values = root.path(name);
        if (!values.isArray()) {
            return false;
        }
        for (JsonNode value : values) {
            if (value.isTextual()
                    && expected.equals(value.asText())) {
                return true;
            }
        }
        return false;
    }

    private static URI trustedEndpoint(
            JsonNode root, String field
    ) {
        URI uri = URI.create(requiredText(root, field));
        if (!uri.isAbsolute()
                || !"https".equalsIgnoreCase(uri.getScheme())
                || uri.getHost() == null
                || uri.getUserInfo() != null
                || uri.getRawFragment() != null
                || !ALLOWED_HOSTS.contains(
                        uri.getHost().toLowerCase(Locale.ROOT))) {
            throw new IllegalArgumentException(
                    "Untrusted endpoint in metadata: " + field
            );
        }
        return uri;
    }

    public static Provider fetch()
            throws IOException, InterruptedException {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(4))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder(METADATA_URI)
                .timeout(Duration.ofSeconds(8))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<InputStream> response = client.send(
                request, HttpResponse.BodyHandlers.ofInputStream()
        );
        try (InputStream body = response.body()) {
            if (response.statusCode() != 200) {
                throw new IOException(
                        "OIDC metadata retrieval failed"
                );
            }
            String type = response.headers()
                    .firstValue("Content-Type")
                    .orElse("")
                    .toLowerCase(Locale.ROOT);
            if (!type.split(";", 2)[0].trim()
                    .equals("application/json")) {
                throw new IOException(
                        "Unexpected metadata content type"
                );
            }

            byte[] bytes = body.readNBytes(MAX_METADATA_BYTES + 1);
            if (bytes.length > MAX_METADATA_BYTES) {
                throw new IOException("OIDC metadata too large");
            }

            JsonNode root = JSON.readTree(bytes);
            if (root == null || !root.isObject()) {
                throw new IOException("Malformed OIDC metadata");
            }

            String issuer = requiredText(root, "issuer");
            if (!EXPECTED_ISSUER.equals(issuer)) {
                throw new SecurityException(
                        "OIDC issuer does not match trusted issuer"
                );
            }

            if (!containsText(
                    root, "response_types_supported", "code")
                    || !containsText(
                    root, "subject_types_supported", "public")
                    || !containsText(
                    root, "id_token_signing_alg_values_supported",
                    "RS256")) {
                throw new SecurityException(
                        "Unsupported OIDC provider capabilities"
                );
            }

            return new Provider(
                    issuer,
                    trustedEndpoint(root, "authorization_endpoint"),
                    trustedEndpoint(root, "token_endpoint"),
                    trustedEndpoint(root, "jwks_uri")
            );
        }
    }

    private TrustedOidcDiscovery() {}
}
~~~

### Boundaries and omissions in this snippet

1. **`ALLOWED_HOSTS` is an illustrative policy** for this deployment, **not a standard rule requiring all OIDC endpoints on one host**. Allow exact valid hosts per deployment.
2. `METADATA_URI` is constructed from a **fixed issuer**, never taken from user/email/HTTP request inputs.
3. Redirects are blocked and body size capped, yet production still needs **egress filtering**, DNS rebinding/private IP protection, retry policies, TTL/ETag caching, parser limits, and proxy handling.
4. Checks `code`/`public`/`RS256` for a hypothetical client, while real clients also need **PKCE S256**, grant/method/client registration, scopes, and other profile checks.
5. **`Provider` holds configuration data only**; it does not prove user authentication or token validity.
6. Does not fetch or verify **JWKS**, parse/verify ID tokens, or handle `state`/`nonce`/`aud`/`exp`. Use a maintained OIDC/JOSE library for those steps.
7. Source code logs no credentials or raw metadata bodies; in production, keep telemetry safe and measure discovery failure rates.
8. **Pin a safe Jackson version and test malformed JSON/duplicate keys** per application parser policy; never use ad-hoc JSON parsers.

## 20. Spring Security OIDC client: configuring `issuer-uri` on the right trust boundary

In Spring Security applications, configuring the provider via a **trusted issuer URI** typically enables the framework to fetch discovery metadata when client settings are fully declared. Example **illustrative YAML structure** (exact details depend on Spring Boot/Spring Security version and real registration):

~~~yaml
spring:
  security:
    oauth2:
      client:
        registration:
          orders-web:
            provider: corporate-op
            client-id: orders-web
            authorization-grant-type: authorization_code
            redirect-uri: "{baseUrl}/login/oauth2/code/{registrationId}"
            scope:
              - openid
              - profile
        provider:
          corporate-op:
            issuer-uri: https://login.example.test/realms/shop
~~~

Points to understand:

- `issuer-uri` **is chosen and governed by a trusted system**, never copied from user-supplied requests.
- The name `corporate-op` is only an internal config key; it does **not** replace the `iss` claim.
- If the client is confidential, configure **client authentication credentials** via an appropriate secret manager/hardware key; **never commit plaintext secrets to the repository**.
- `redirect-uri` must match the registered URI; OAuth callbacks still enforce `state`/PKCE, CSRF/mix-up defense, and secure session creation.
- If the provider fails discovery or returns invalid metadata, **fail closed**, never disabling issuer validation or TLS just to "make login work".
- Libraries may cache metadata/JWKS and handle key rotation; verify your deployed version's actual behavior instead of assuming infinite safe caching.

**Not every metadata field automatically dictates client behavior.** For instance, if the OP advertises `none` token auth yet the backend client is registered with `private_key_jwt`, the framework must honor registration/secret policies.

## 21. Failure modes and remediation

| Symptom | Possible cause | Safe resolution |
|---|---|---|
| HTTP 404 at well-known URL | Wrong path/issuer placement; OP lacks Discovery support | Verify issuer/profile; never guess other hosts |
| Metadata `issuer` differs from config | Wrong tenant, reverse proxy, config drift, or tampered response | **Reject**, fix configuration |
| HTTP 200 yet missing `jwks_uri` | Invalid OIDC metadata or misconfigured OP | Never verify JWTs from arbitrary key sources |
| Missing `response_types_supported: code` | OP/profile does not support expected code flow | Never silently fall back to implicit |
| OP advertises only algs outside allowlist | Crypto policy mismatch | Halt/fail closed or fix registration/provider |
| `jwks_uri` returns new key and unknown `kid` | OP rotated keys or forged token | Bounded JWKS refresh, verify carefully; never fetch arbitrary URLs |
| JWKS cached too long | Old key removed/compromised | Respect cache policy, rotation/revocation plan |
| `userinfo_endpoint` absent | OP does not advertise or support UserInfo | Never guess endpoints; use appropriate ID token claims |
| `userinfo.sub` differs from ID token `sub` | Wrong token/session or altered response | **Reject UserInfo claims** |
| Token has `iss` from another tenant | Mix-up or token from wrong provider | Reject, inspect state/issuer binding |
| Token `aud` is API instead of RP client | Access token misused as ID token | Reject authentication from wrong-purpose token |
| Continuous discovery calls during OP outage | No cache/backoff, causing OP-dependent DoS | Bounded retry, cache/circuit breaker, observability |
| Metadata fetched from user-supplied URL | SSRF / rogue provider | Pin issuer / approved tenant list / outbound restrictions |
| Client receives `id_token` without verifying signature | Parser-only or alg downgrade | Fix library/config, fail closed |
| Discovery valid yet API returns 403 | Insufficient scope/role/object ACL | Check granted scopes and API policy; do not blame metadata |

**Diagnostics must restrict logging:** record approved issuer identifier, event code, status, and key reference/correlation ID; **never log** raw ID/access/refresh tokens, codes/verifiers, Authorization headers, or unnecessary user PII.

## 22. Caching, change observability, and operational lifecycle

Metadata and JWKS are **configuration/key material** with lifecycles distinct from access tokens:

| Data | Lifecycle/control | Common mistake |
|---|---|---|
| OIDC provider metadata | Cached per issuer, HTTP TTL/ETag + app policy | Shared cache across all tenants or auto-trusting new endpoints |
| JWKS public signing keys | Cached per issuer/JWKS URI; bounded refresh/rotation | Trusting `kid` from another issuer, unbounded fetches |
| ID token | Verified at RP, `exp`/`iat`/`nonce` per profile | Decoding JWT only, skipping signature or issuer |
| Access token | RS validates JWT/introspection, audience/scope | RP confusing access token with ID token |
| Refresh token | Only AS token endpoint; rotation/revocation policy | Confusing JWKS rotation with refresh token rotation |
| Client registration | Managed/configured by OP and client | Treating supported metadata = client granted permission |
| User session | Cookie/session policy, logout/reauthentication | Assuming metadata refresh logs users out |

### Telemetry recommendations

Monitor **metadata retrieval success**, issuer mismatches, missing required fields, endpoint/algorithm policy mismatches, JWKS refresh success, unknown `kid` rates, signature failures, stale key usage, and per-issuer latency. When an OP changes endpoints or signing algorithms:

- Alert and require security review for anomalous changes.
- Never unconditionally apply new metadata across every tenant.
- Verify compatibility and safe rollback conditions.
- Ensure key rotation never lets the RP accept tokens from another issuer.

Avoid logging full sensitive JWTs/HTTP responses solely for debugging; use allowlisted metadata fields and credential-free correlation IDs.

## 23. Case study: two tenants sharing a hostname with distinct issuers and keys

Suppose a company operates two OP tenants:

~~~text
Issuer A:
  https://login.example.test/realms/retail
OIDC config A:
  https://login.example.test/realms/retail/.well-known/openid-configuration

Issuer B:
  https://login.example.test/realms/admin
OIDC config B:
  https://login.example.test/realms/admin/.well-known/openid-configuration
~~~

The `orders-web` app trusts only the **retail** issuer. Both may share the **same hostname**, overlapping `kid` names, and very similar endpoint paths.

### Failure path

1. RP configures retail issuer yet retrieves admin issuer metadata due to a shared cache.
2. RP skips exact issuer matching and pulls admin's JWKS.
3. RP receives an ID token validly signed with admin's key, carrying admin `iss` and a colliding client `aud` from another registration.
4. If the RP checks only signature and `aud` while ignoring `iss`, a **wrong-tenant token** could be accepted as a retail identity.

### Correct path

1. `expectedIssuer` is pinned to `https://login.example.test/realms/retail`.
2. Metadata must return an **exact matching `issuer`**; if admin returns, fail.
3. JWKS are cached **per issuer**, not just hostname/kid.
4. Only permitted JWS algorithms are accepted; verify ID token `iss`/`aud`/`exp`/`nonce` where applicable.
5. RP maps user identity by **issuer + sub**; never auto-merges accounts because emails match.
6. Resource Server uses an **access token with the right audience** for Orders API, never an ID token as a bearer access token.

**Case takeaway:** discovery metadata belongs to **one specific issuer**, not a shared endpoint pool across all tenants. Exact issuer matching blocks multiple mix-up classes right at bootstrap.

## 24. Discovery metadata test matrix

| Test | Scenario | Expected outcome |
|---|---|---|
| **T1 — Root issuer** | Issuer without path | Resolves `/.well-known/openid-configuration` |
| **T2 — Path issuer** | Issuer `/realms/shop` | Resolves OIDC metadata URL after path, not RFC 8414 placement |
| **T3 — Exact match** | Matching metadata issuer | Accepted pending remaining checks |
| **T4 — Trailing slash drift** | Metadata issuer adds `/` | Reject if differing from configured string |
| **T5 — Cross-tenant** | Metadata issuer has different path, same host | Reject |
| **T6 — HTTP issuer** | Issuer starts with `http://` | Reject |
| **T7 — Query/fragment issuer** | Issuer contains `?` or `#` | Reject |
| **T8 — TLS failure** | Invalid OP certificate | Fail closed, never disable TLS verification |
| **T9 — Metadata redirect** | HTTP 302 to another host | Reject per no-redirect policy |
| **T10 — Oversized JSON** | Response exceeds size cap | Reject safely without exhausting memory |
| **T11 — Bad content type/JSON** | HTML or malformed JSON | Reject |
| **T12 — Missing issuer** | JSON lacks `issuer` | Reject |
| **T13 — Missing jwks_uri** | JSON lacks `jwks_uri` | Reject |
| **T14 — Missing code support** | Lacks `code` in response types | Do not run code flow per policy |
| **T15 — Unsupported alg** | OP lacks client-permitted ID token signing alg | Reject |
| **T16 — Client auth mismatch** | OP advertises `private_key_jwt`, client registered Basic | Do not switch client auth method automatically |
| **T17 — JWKS private key** | JWK unexpectedly contains private fields | Reject/alert metadata security violation |
| **T18 — JWT jku injection** | JWT header `jku` points to attacker | Never fetch; use trusted jwks_uri |
| **T19 — Unknown kid** | Flood JWTs with random `kid` | Rate-limited JWKS refresh, no DoS |
| **T20 — JWKS rotation** | New key published by OP before signing | Client verifies new key per cache/refresh policy |
| **T21 — Expired token** | Valid signature, past `exp` | Reject |
| **T22 — Wrong audience** | ID token for another client | Reject |
| **T23 — Wrong issuer** | ID token from another tenant | Reject |
| **T24 — UserInfo subject mismatch** | UserInfo `sub` differs from ID token `sub` | Discard response claims |
| **T25 — Access as ID token** | JWT access token submitted to RP login | Reject |
| **T26 — WebFinger rogue issuer** | User input returns non-allowlisted OP | Do not connect / do not trust OP |
| **T27 — SSRF** | `issuer`/`jwks_uri` points to loopback/private network | Blocked by egress/trust policy |
| **T28 — Metadata cache mix-up** | Two issuers share host and kid | Cache separates issuer/key policy without mixing |
| **T29 — Offline metadata outage** | OP unreachable and cache expired | Follow availability/security policy; never skip verification |
| **T30 — Scope vs grant** | Metadata lists scope yet client lacks grant | AS/RS deny ungranted permission |

Test with **mock/staging issuers, test JWTs, and fake canaries**, never putting real production ID/access/refresh tokens in HARs, logs, CI, URLs, or bug reports.

## 25. Discovery metadata deployment checklist

1. **Pre-select trusted issuers**, from reviewed configuration/tenant onboarding; never trust arbitrary user-supplied URLs.
2. **Build OIDC well-known URLs accurately**, especially when the issuer has a path; never confuse RFC 8414 rules.
3. **Enforce HTTPS/TLS certificate verification**, controlling redirects, timeouts, and egress.
4. **Fetch JSON with bounds**: size cap, content type, parser limits, avoiding logging full responses unnecessarily.
5. **Exact-match `issuer`** against the chosen issuer; never rewrite slashes/paths/tenants to "make it match".
6. **Validate required OIDC fields**: issuer, authorization endpoint, JWKS URI, response types, subject types, ID token algs, and token endpoint when code flow needs it.
7. **Evaluate capabilities per client registration**, never treating metadata-listed scopes/grants as granted permissions.
8. **Allowlist ID token algorithms**; never rely on JWT header `alg` or auto-downgrade to `none`/HS256.
9. **Fetch JWKS from trusted `jwks_uri`**, using only public keys with matching key type/algorithm; never fetch token-supplied `jku`/`x5u`.
10. **Partition cache by issuer**, honoring TTL/ETag, bounded refresh on unknown `kid`, and rotation plans.
11. **Enforce PKCE S256, state, and issuer binding** in Authorization Code flow; never confuse discovery with user authentication.
12. **Verify ID tokens cryptographically**: signature, exact `iss`, client `aud`, timestamps, and `nonce`/`azp`/other claims per profile.
13. **Never use ID tokens to call Resource Servers**; access tokens require right audience/scope, and opaque tokens use introspection when needed.
14. **Do not blindly trust UserInfo endpoints**: use the right access token and match `sub` against the verified ID token.
15. **Separate OAuth AS metadata from OIDC Discovery**, including well-known path rules and ID token field requirements.
16. **Use WebFinger only when dynamic OP discovery is genuinely needed**, with SSRF allowlists and onboarding policies.
17. **Monitor drift**: issuer, JWKS URI, endpoints, algs, and token/key validation failures; fail closed on unapproved changes.
18. **Never log credentials**: authorization codes, verifiers, ID/access/refresh tokens, client secrets, and raw Authorization headers.
19. **Run negative security tests**: issuer mismatch, cross-tenant, attacker JWKS, unknown `kid` flood, malformed JSON, SSRF, wrong `aud`/`iss`, and UserInfo mismatch.
20. **Document responsibilities**: discovery handles OP config; AS issues permissions/tokens; RP verifies authentication; RS verifies access tokens and object-level authorization.

**Conclusion:** **OIDC Discovery metadata** lets RPs locate the right endpoints and public keys to run OpenID Connect, **yet cannot manufacture trust on its own**. A secure foundation requires a **pre-selected issuer**, **metadata over HTTPS matching exact issuer**, **policy-compliant endpoints/JWKS/algorithms**, **controlled caching/key rotation**, and **comprehensive ID token validation**. After login, access/refresh tokens retain independent lifecycles and audience, scope, storage, and revocation constraints; Resource Servers are never exempt from checks just because clients used Discovery.

### Standards and references

- [OpenID Connect Discovery 1.0](https://openid.net/specs/openid-connect-discovery-1_0.html): Provider Configuration, WebFinger, issuer matching, and metadata fields.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID token validation, Authorization Code Flow, UserInfo, and subject.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): OAuth AS metadata and well-known placement differing from OIDC Discovery.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JWK and JWKS format.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): JOSE signature verification.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): `iss`, `aud`, `exp`, `iat`, `sub` claims.
- [RFC 7033 — WebFinger](https://www.rfc-editor.org/rfc/rfc7033): dynamic issuer discovery from resource identifiers.
- [RFC 9207 — OAuth Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207): preventing AS mix-up via `iss`.
- [RFC 7636 — PKCE](https://www.rfc-editor.org/rfc/rfc7636): `code_challenge`/`code_verifier` in Authorization Code Flow.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): OAuth trust, redirects, tokens, and client security.
- [RFC 8707 — Resource Indicators](https://www.rfc-editor.org/rfc/rfc8707): targeting specific Resource Server/audience.
- [RFC 7662 — Token Introspection](https://www.rfc-editor.org/rfc/rfc7662) and [RFC 7009 — Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): OAuth token lifecycle.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access tokens distinct from ID tokens.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): OAuth/OIDC client defenses.
- [OWASP Server Side Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html): SSRF hardening when fetching metadata/JWKS.
