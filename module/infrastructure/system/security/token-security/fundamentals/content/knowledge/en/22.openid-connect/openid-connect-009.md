# Claims in ID tokens

## 1. Opening scenario: login succeeded, yet the token must still be verified

A web application `orders-web` lets employees sign in with OpenID Connect (OIDC). After the user authenticates at the OpenID Provider (OP), the app receives an **ID token**, usually a signed JSON Web Token (JWT), with a payload similar to:

```json
{
  "iss": "https://login.example.com",
  "sub": "usr-9e7d3b",
  "aud": "orders-web",
  "exp": 1900000600,
  "iat": 1900000000,
  "auth_time": 1899999970,
  "nonce": "n-4a9b7c...",
  "email": "employee@example.com",
  "email_verified": true
}
```

The timestamps and identifiers above **are illustrative only**, not a real signed ID token. The application **cannot** simply Base64url-decode the payload, read `email`, and grant system access. It must verify the signature or profile-specific protection rules, check issuer, audience, expiry, nonce/transaction, and other critical claims.

Even when the ID token is completely valid, these two questions **differ**:

1. **Authentication:** "Which principal did the OpenID Provider authenticate, when, and under what context?"
2. **Authorization:** "Is that principal currently permitted to edit order 42 of tenant Alpha?"

**An ID token serves identity authentication at the OIDC client**; it does not automatically become an access token to call Orders API and does not grant business permissions. Claims like `email`, `name`, or `groups` can also change after issuance.

> **Core principle:** An ID token is an **assertion about an authentication event** issued by an OP for a **specific OIDC client**. The client must verify the token before creating a session, use the **`(`iss`, `sub`)`** pair as the stable principal identifier within the issuer's scope, and separate profile/claim data from resource access permissions.

The lesson **"Claims in ID tokens"** belongs to the **OpenID Connect** chapter of module `SECURITY_TOKEN_SECURITY_FUNDAMENTALS`. It connects trust models and security token lifecycles with JWT/opaque tokens, access/refresh tokens, scopes, audiences, issuance, validation, storage, revocation, and preventing token theft/replay in OAuth 2.0/OIDC.

## 2. Learning objectives

After this lesson, you will:

1. Explain what an ID token is and how it differs from an **access token**, refresh token, and authorization code.
2. Know the **five mandatory claims** in an OIDC Core ID token: `iss`, `sub`, `aud`, `exp`, `iat`.
3. Analyze presence conditions and verification of `auth_time`, `nonce`, `azp`, `acr`, `amr`, `at_hash`, `c_hash`.
4. Distinguish **authentication claims** from standard user profile claims such as `name`, `email`, `phone_number`, and `address`.
5. Understand **pairwise subjects**, limitations of email/username as identity keys, and cross-issuer user confusion risks.
6. Execute the **OIDC Authorization Code + PKCE** flow and validate the ID token after the token response.
7. Understand validation of JWS/JWE, algorithm allowlists, JWKS, issuer, audience, nonce, timestamps, and hash-binding.
8. Know when to call the UserInfo endpoint and why `sub` in the UserInfo response must match the ID token.
9. Apply privacy, claim minimization, stale-claim handling, and current-permission enforcement in applications.
10. Design a test matrix defeating token substitution, replay, cross-client confusion, and authentication bypass.

## 3. Where does OIDC fit inside OAuth 2.0?

OAuth 2.0 primarily describes **resource access authorization**. OIDC is an **identity authentication** layer atop OAuth 2.0: when a client sends a valid OIDC request, the OP can issue an ID token containing claims about the authentication event.

Relevant roles:

| Role | In this lesson | Responsibility |
| --- | --- | --- |
| **End-user** | Signing-in employee | Authenticates with OP via browser/user agent |
| **Relying Party (RP)/OIDC client** | `orders-web` | Initiates request, receives and verifies ID token, manages session |
| **OpenID Provider (OP)** | `https://login.example.com` | Authenticates user, manages claims, and issues ID tokens |
| **Resource server (RS)** | Orders API | Verifies **access tokens** and order access permissions |
| **UserInfo endpoint** | An OP endpoint if deployed | Returns user claims when client presents a suitable access token |

In OIDC, the **OP** simultaneously acts as the OAuth 2.0 authorization server. The RP is an OAuth client registered with the OP.

### 3.1. Scope `openid` signals an OIDC request

An OIDC Code flow authorization request typically contains:

```http
GET /authorize?response_type=code&client_id=orders-web&redirect_uri=https%3A%2F%2Forders.example.com%2Foidc%2Fcallback&scope=openid%20profile%20email&state=<state>&nonce=<nonce>&code_challenge=<challenge>&code_challenge_method=S256 HTTP/1.1
Host: login.example.com
```

- `openid` makes the request an **OIDC authentication request** per profile.
- `profile` and `email` request groups of claims, **without guaranteeing** every claim in those groups appears in the ID token.
- `state` binds the authorization response to the client's transaction.
- `nonce` binds the ID token to the authentication request when used/required.
- `code_challenge` and `code_challenge_method=S256` support PKCE during token exchange.
- `redirect_uri` must be verified by the OP against client registration.

**OIDC does not equal `orders:write` permission.** To call Orders API, the client still needs an access token with the right audience/scope, and the RS must check permissions independently.

### 3.2. Is an OIDC ID token always a JWT?

**An ID token is represented as a JWT**, typically as a **signed JWS**; in supporting OIDC configs, ID tokens can also be **encrypted with JWE**, or nested JWTs per signing/encryption contracts.

JWT is a **representation**, not an automatic guarantee of security. A three-segment string or JSON with properly named claims **is not a trustworthy ID token** until provenance and protocol checks succeed.

Never assume "ID tokens are JWTs, while access tokens are always opaque": OAuth access tokens **can also be JWTs** or opaque. The crucial distinction is **purpose, audience, and validation profile**, not simply having dots in the token.

## 4. Four commonly confused credentials

| Credential | Intended recipient | Purpose | Mistake to avoid |
| --- | --- | --- | --- |
| **Authorization code** | Client sends to OP token endpoint | Exchange code + PKCE verifier for tokens | Sending code to Orders API |
| **ID token** | **OIDC client (RP)** | Verify login event and principal | Sending ID token as Bearer to APIs |
| **Access token** | **Resource server** matching audience | Access protected resources per scope/permissions | Using it to infer OIDC user login |
| **Refresh token** | **OP/AS token endpoint** | Request new tokens when grant permits | Sending refresh token to APIs or storing carelessly in browser |

Example response from an OP token endpoint in OIDC Code flow:

```json
{
  "access_token": "<access_token_for_resource>",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "openid profile email orders:read",
  "id_token": "<signed_id_token>",
  "refresh_token": "<only_if_granted>"
}
```

This response is **illustrative**; a refresh token is **not guaranteed** to be issued. An access token for a resource server may have a different audience than the RP's `client_id`.

### 4.1. Trusted data from an ID token emerges after validation

Mental sequence:

```text
Receive id_token string
  -> Parse with size/structure limits
  -> Decrypt JWE if profile requires and right key matches
  -> Verify JWS signature or valid profile mechanism
  -> Validate issuer + audience + timestamps + transaction binding
  -> Validate conditional claims
  -> Establish application principal
  -> Load/check current business permissions when needed
```

**Never** create a session from `sub`/`email` taken out of an unverified JWT payload.

## 5. ID token structure: header, payload, and signature

A standard compact JWS has the structure:

```text
BASE64URL(UTF8(protected_header_json))
.
BASE64URL(UTF8(id_token_claims_json))
.
BASE64URL(signature_bytes)
```

Example **JOSE protected header**:

```json
{
  "alg": "RS256",
  "typ": "JWT",
  "kid": "op-signing-key-2026-01"
}
```

Example **claims payload**:

```json
{
  "iss": "https://login.example.com",
  "sub": "usr-9e7d3b",
  "aud": "orders-web",
  "exp": 1900000600,
  "iat": 1900000000
}
```

The third part is the signature. Header and claims must not be trusted before the signature and full protocol validation succeed.

### 5.1. `alg` and `kid` reside in the header, not ID token claims

- `alg` indicates the declared/used cryptographic algorithm; the RP **must bind to algorithms allowed in client registration/OP metadata/profile**, rather than letting this value dictate policy.
- `kid` locates the matching key inside the **trusted OP's JWKS**, never proving the key is trustworthy just by name.
- `typ` may appear in the JOSE header; for ID tokens, there is no universal rule that `typ` must equal an arbitrary app-chosen string. Check per actual OIDC/JWT profile.

**Never fetch `jku`/`x5u` or public keys from URLs self-declared by an unverified token.** The JWKS endpoint must come from trusted issuer configuration/discovery, with caching/key-rotation policies and SSRF defenses.

### 5.2. A signed JWT is not encrypted by default

A JWS payload can generally be Base64url-decoded and read. A signature proves integrity and origin from the verified key, **without hiding email, name, phone number, or personal data**.

If the application does not need PII inside the ID token, **do not embed PII** just because "JWTs are convenient to read"; use UserInfo or a controlled backend profile service when needed.

## 6. Five mandatory claims per OIDC Core

Mandatory claims of a standard ID token:

| Claim | JSON Type | Meaning | Core check |
| --- | --- | --- | --- |
| **`iss`** | String | OP issuer identifier | Must match trusted issuer |
| **`sub`** | String | End-user subject identifier at that issuer | Must exist and be non-empty; pair with `iss` |
| **`aud`** | String or array of strings | Audience containing client ID(s) intended to receive ID token | Must include RP's `client_id` |
| **`exp`** | Number | Expiration time (NumericDate, Unix seconds) | Unexpired per clock-skew policy |
| **`iat`** | Number | Issuance time (NumericDate) | Valid type/value, not excessively in the future |

These five claims are **necessary** for standard ID tokens; signature/crypto verification, nonce when present, authorized party when needed, and response-type rules remain required.

### 6.1. Strict data-type validation

Invalid examples:

```json
{"exp":"1900000600"}
```

```json
{"aud":12345}
```

```json
{"sub":null}
```

- `exp` must be a NumericDate, rejecting numeric-looking strings unless profile permits.
- `aud` is a string or array of strings, never an integer or JSON object.
- `sub` is a string (not null or an object).
- Avoid parsers allowing **duplicate claim names** where the signing layer and business layer read different values; enforce consistent JWT library/JSON parsing policies.

**Note:** NumericDate is seconds since Unix epoch, not Java milliseconds. If a library already converts to `Date`/`Instant`, never multiply or divide again.

## 7. `iss`: who authenticated and issued the ID token?

`iss` (issuer) identifies the OP that issued the ID token:

```json
{"iss":"https://login.example.com"}
```

The RP must know in advance **which issuer it trusts** via configuration or properly bound discovery. The RP must verify `iss` **matches exactly the issuer identifier** of the OP selected for that transaction.

### 7.1. Never trust an issuer taken directly from the token

Anti-pattern:

```text
id_token.iss = https://attacker.example
  -> client downloads attacker.example discovery/JWKS
  -> client checks signature with attacker's key
  -> client allows login because signature is "valid"
```

A valid signature **under a key controlled by an attacker** proves nothing about whether the token belongs to an OP trusted by your application.

Proper workflow:

```text
Trusted configuration:
  issuer = https://login.example.com
  jwks_uri = (verified from metadata belonging to that issuer)

Received ID token:
  require iss == trusted issuer
  verify signature with trusted OP keys
```

### 7.2. Multi-issuer and mix-up risk

An RP might support both an enterprise OP and a customer OP. Bind the authentication transaction to the **selected issuer before redirecting**, then verify the ID token belongs to that exact issuer.

Two OPs can both emit `sub="123"` for completely different people. **Never use `sub` alone globally across the system.**

## 8. `sub`: subject identifier, not an email

`sub` (subject) identifies the end-user within one issuer's scope. Example:

```json
{"sub":"u-7f98c5"}
```

OIDC Core specifies `sub` is locally unique within the issuer, case-sensitive, and never reassigned by the OP to another end-user. Values are typically opaque, and apps should not interpret internal structure.

### 8.1. Proper identity-linking key

Recommended application model:

```text
external_identity_key = (issuer, subject)

Examples:
  ("https://login.example.com", "u-7f98c5")
  ("https://other-idp.example.org", "u-7f98c5")

The two identity records above are NOT automatically the same person.
```

The database can enforce a unique constraint on `issuer` + `subject`, mapping to a **local internal user ID**.

### 8.2. Never use email as the primary key

Emails:

- Can change after token issuance.
- Can be transferred to another owner over time or across domains.
- May be absent due to missing consent/scope/profile.
- Might be unverified.
- Are not guaranteed unique across issuers, especially in federated environments.
- Risk account takeover if the system **auto-links two accounts solely because emails match**.

Therefore, **never** replace the `(iss, sub)` pair with `email` when identifying OIDC accounts.

### 8.3. Public subjects and pairwise subjects

An OP may support two types of subject identifiers:

| Type | Characteristic | Impact |
| --- | --- | --- |
| **Public subject** | A user usually receives the same `sub` across RPs of that OP per config | Easier cross-client user correlation; requires privacy review |
| **Pairwise subject** | OP generates distinct `sub` for the same user across **sector identifiers** | Reduces ability of RPs in different sectors to correlate users |

In the pairwise model, the same user may have:

```text
RP A / sector A: sub = p-8c2a
RP B / sector B: sub = p-37f1
```

Both refer to the **same user at the OP**, yet RP A and RP B must not assume the two values map directly. Sector identifier computation depends on OIDC client registration, `sector_identifier_uri`, and profile rules.

**Never treat `sub` as a global human identifier** for joining every system. When cross-issuer/RP account linking is required, use an explicit verification/linking workflow with user consent and dedicated security policies.

## 9. `aud`: which client was the ID token issued for?

`aud` (audience) in an ID token must contain the **`client_id` of the RP** intended to receive it:

```json
{"aud":"orders-web"}
```

Or an array when profile permits:

```json
{"aud":["orders-web","other-client-id"]}
```

RP `orders-web` must verify `aud` **contains its own client ID**. A token meant only for `billing-web` must never sign into `orders-web`, even from the same OP with a valid signature.

### 9.1. ID token audience is not resource-server audience

Distinguish clearly:

```text
ID token:
  aud = "orders-web"                      <- OIDC client ID

Access token:
  aud = "https://orders-api.example.com"  <- Orders API
```

Orders API must **reject ID tokens** presented instead of access tokens. Clients must also not treat a JWT access token with `aud=Orders API` as an ID token authenticating a user.

### 9.2. `azp`: authorized party

`azp` is an **optional** claim in an ID token identifying the authorized party to whom the ID token was issued (typically client ID). Example:

```json
{
  "aud": ["orders-web", "another-audience"],
  "azp": "orders-web"
}
```

Under OIDC Core, when `aud` holds multiple values, the RP **SHOULD** verify `azp` is present; if `azp` is present, the RP **SHOULD** verify it equals its own `client_id`. Stricter security policies may **require `azp` whenever multiple audiences exist** and reject mismatches.

Never let `azp` replace checking `aud`:

```text
Wrong:
  azp == orders-web so skip checking aud.

Right:
  require aud contains orders-web;
  check azp per conditions/profile and client policy.
```

## 10. `exp` and `iat`: issuance and expiration timestamps

### 10.1. `exp`

`exp` is a Unix timestamp (seconds) after which the token **is no longer accepted** per time policy.

Example:

```json
{
  "iat": 1900000000,
  "exp": 1900000600
}
```

This example illustrates a 600-second lifetime. **Never use these fixed timestamps for real logins.**

Clients must verify `exp` has not passed, allowing **small, bounded clock skew** if needed. Never accept an expired ID token just because its signature is valid.

### 10.2. `iat`

`iat` records when the ID token was issued. It lets clients enforce policies against overly stale tokens, implausible times, or transaction mismatches.

However:

- **`iat` is not when the user just typed their password.**
- Never use `iat` instead of `auth_time` when checking the last authentication event.
- A recent `iat` does not mean the OP forced re-entry of credentials; the OP may have reused a valid prior SSO session.

### 10.3. Clock skew

Example policy:

```text
now = trusted system time
skew = bounded small allowance (e.g., 60 seconds, system-defined)

require exp > now - skew
require iat <= now + skew
require iat/exp types and values sensible
```

The 60-second figure is **illustrative only**, not an OIDC mandate. Excessive skew widens the window for stale tokens; monitor NTP/host clock sync and pick tolerance based on risk.

## 11. `auth_time`: when did the user last authenticate?

`auth_time` is the time **End-User authentication** actually occurred at the OP, distinct from when the ID token was generated.

Example:

```json
{
  "iat": 1900000000,
  "auth_time": 1899996400
}
```

Here the ID token was issued at `iat`, while user authentication took place **roughly an hour earlier**. This is normal if the OP reused an SSO session and profile permits.

### 11.1. When is `auth_time` mandatory?

Under OIDC Core, when the RP sends `max_age` in the authentication request, **the returned ID token must include `auth_time`** so the client can verify authentication freshness. The claim can also appear due to claims requests or other policies.

Example:

```http
GET /authorize?response_type=code&client_id=orders-web&scope=openid&max_age=300&state=<state>&nonce=<nonce>&code_challenge=<challenge>&code_challenge_method=S256&redirect_uri=https%3A%2F%2Forders.example.com%2Fcallback HTTP/1.1
Host: login.example.com
```

Meaning:

- RP requires elapsed time since the user's authentication **not exceed 300 seconds**, per OIDC semantics.
- If existing authentication is older, the OP must re-authenticate per request or return an appropriate error.
- RP must **verify `auth_time` itself** on the verified ID token; never blindly trust the OP complied just because `max_age` was sent.

### 11.2. Why checking `auth_time` differs from `iat`

Suppose:

```text
09:00 user logs into OP with MFA
13:00 OP reuses SSO session, mints new ID token
13:01 user wants to edit payment details

recent iat (~13:00)
old auth_time (~09:00)
```

If editing payment details requires authentication within the last 5 minutes, **a fresh ID token is not enough** when `auth_time` is old. The RP must initiate an authentication request with an appropriate `max_age` or step-up per profile/policy.

**Never use `exp` or `iat` to prove the user just completed MFA.** Token lifetime and authentication freshness are two distinct concepts.

### 11.3. `max_age=0`

Per OIDC, `max_age=0` requests active authentication/re-authentication. Upon receiving the ID token, the RP inspects `auth_time` per policy and bounded clock skew.

Never treat `prompt=login` or `max_age=0` as **guaranteed** proof the user completed a particular MFA method; assurance requirements must rest on the OP contract and appropriate `acr`/`amr`.

## 12. `nonce`: binding the ID token to the authentication request

`nonce` is an RP-generated string associating an ID token with a specific authentication transaction and mitigating replay/substitution risks.

Example:

```text
RP generates random nonce: N-8ad4e...

Authorization request:
  nonce=N-8ad4e...

ID token received after authentication:
  "nonce": "N-8ad4e..."

RP:
  require token.nonce == storedTransaction.nonce
```

### 12.1. When is nonce mandatory?

- **OIDC implicit and hybrid**: `nonce` is a mandatory parameter in those flows.
- **OIDC Authorization Code flow**: `nonce` is optional per OIDC Core, yet if the client sends a nonce then the ID token **must carry the matching nonce claim and the client must check it**.
- High-security profiles/ASs may mandate nonce in code flow as well.

**Do not say "OIDC nonce is always mandatory for every code flow"**, yet never skip verification once your client actually sent a nonce.

### 12.2. Protecting nonce

1. Generate a high-entropy random value, unique per transaction.
2. Store nonce alongside `state`, PKCE verifier, issuer, client ID, and expiry.
3. Send nonce in the OIDC authentication request.
4. Once the ID token passes signature/issuer/audience checks, match nonce against the transaction.
5. Consume once and delete the transaction upon completion.
6. Missing/wrong nonce when expected → **reject login**.

Never use a fixed `nonce=123` or derive nonce from `sub`/email. Never carry one session's nonce into another session.

### 12.3. Nonce does not replace state or PKCE

| Mechanism | Primary objective | Checking party |
| --- | --- | --- |
| `state` | Callback/authorization response belongs to RP's transaction; prevents CSRF | RP at callback |
| PKCE `code_verifier` | Party exchanging authorization code holds verifier bound to code | OP/AS at token endpoint |
| `nonce` | Returned ID token belongs to the intended authentication request | RP when validating ID token |
| `iss` | Token originated from a trusted OP | RP |
| `aud` | ID token is intended for the right RP | RP |

A system checking only nonce while **skipping `state`/issuer/PKCE** still leaves attack paths open. Nor should an arbitrary callback be allowed just because the ID token contains a matching nonce.

## 13. `acr` and `amr`: authentication level and methods

These two claims are frequently misinterpreted in authorization systems.

### 13.1. `acr` — Authentication Context Class Reference

`acr` is a **string** representing an authentication context class defined by the OP and agreeing parties.

Illustrative example:

```json
{"acr":"urn:example:assurance:high"}
```

This claim **has no global meaning on its own** just because it contains the word `high`. The RP must have a contract/metadata stating exactly which `acr` corresponds to which assurance level and authentication conditions.

### 13.2. `amr` — Authentication Methods References

`amr` is typically an **array of strings** describing the authentication methods used as reported by the OP.

Illustrative example:

```json
{"amr":["pwd","otp"]}
```

Never naively assume `["pwd","otp"]` proves compliant assurance for every financial transaction. Values/meanings depend on the profile and **trust contract** between RP and OP.

### 13.3. Are `acr`/`amr` mandatory?

In standard OIDC Core ID tokens, **`acr` and `amr` are optional claims**. Presence and values depend on the OP, scopes, `claims` parameter, policy, and profile.

Applications requiring strong authentication should:

1. Define a concrete assurance policy (e.g., exact accepted `acr` values).
2. Request the OP to satisfy that authentication context.
3. Check `auth_time` and authentication age if step-up is needed.
4. Validate `acr`/`amr` against the agreed contract and handle absences safely.
5. Never "elevate privileges" by rewriting claims client-side.

### 13.4. `acr_values` is a request, not evidence

An authorization request may include:

```text
acr_values=urn:example:assurance:high
```

This is a preference sent to the OP. **The RP must check that the ID token returns an `acr` meeting policy** if the operation demands assurance. Never conclude the user authenticated at that level solely because the request contained `acr_values`.

## 14. `azp`, `at_hash`, and `c_hash`: advanced bindings

### 14.1. `azp` checks the authorized party

For ID tokens with multiple `aud` values or when required by profile, `azp` helps the RP identify the authorized party. Evaluate it alongside `aud` and the trust contract.

Never use `azp` as a shortcut to skip validating the client ID in audience.

### 14.2. `at_hash`: binding the access token

`at_hash` is a hash claim of the **access token**, computed per OIDC rules using the ID token's signing algorithm. In principle:

```text
digest = HASH(ASCII(access_token))
left_half = left-most half of digest bytes
at_hash = BASE64URL(left_half), no padding
```

For example, when ID token signing uses SHA-256 (like RS256/ES256 in common profiles), hash with SHA-256 and take the left-most 128 bits before Base64url encoding.

**Never compare `at_hash` against the raw access token string** or plain Base64url-encoded AT. Compute the proper hash using the algorithm dictated by the JOSE header `alg` per the OIDC specification.

### 14.3. `c_hash`: binding the authorization code

Similarly, `c_hash` binds an **authorization code** returned in the authorization response to the ID token per OIDC hash rules.

```text
digest = HASH(ASCII(authorization_code))
left_half = left-most half of digest bytes
c_hash = BASE64URL(left_half), no padding
```

This mechanism specifically applies to **OIDC hybrid response types** where both an authorization code and an ID token return from the authorization endpoint.

### 14.4. When are `at_hash`/`c_hash` mandatory?

Do not claim they must appear in every ID token.

| Flow/ID token source | Situation | Guidance per OIDC Core |
| --- | --- | --- |
| **Code flow** at token endpoint | ID token in token response | `at_hash` may appear; check if present per profile; `c_hash` is not mandatory simply for being code flow |
| **Implicit**: access token returned from authorization endpoint | ID token accompanies access token on front channel | `at_hash` is required and verified per flow |
| **Hybrid**: authorization code returned with ID token at authorization endpoint | Code + ID token on front channel | `c_hash` is required and must be verified per flow |
| **Hybrid**: access token accompanies ID token at authorization endpoint | Access token on front channel | `at_hash` is required and must be verified per flow |

Note that specific OIDC response types have additional rules. Use a library supporting **exact OIDC flows**, never adding a blanket `c_hash` requirement to all Code flows that rejects valid ID tokens.

### 14.5. A valid ID token does not validate every access token

If an RP receives a valid ID token alongside a swapped access token (e.g., substituted in a response or mixed in cache), the RP must handle it via **token response binding, hash claims when applicable, and AS profiles**. The RS continues verifying the access token independently; an ID token never replaces checking the access token's audience, scope, and signature/introspection.

## 15. Standard user profile claims

Beyond authentication claims, OIDC defines many **Standard Claims** for user profiles.

| Claim | Typical type | Meaning | Usage notes |
| --- | --- | --- | --- |
| `name` | String | Full display name | Mutable; do not use as account key |
| `given_name` | String | First/given name | May be absent |
| `family_name` | String | Last/family name | Do not infer legal identity status |
| `middle_name` | String | Middle name | Region/culture dependent |
| `nickname` | String | Casual name | Not unique |
| `preferred_username` | String | User's preferred username | Not guaranteed unique/immutable |
| `profile` | URL string | Profile page | Do not blindly fetch untrusted URLs from backend |
| `picture` | URL string | Avatar image | Watch for SSRF/tracking/malicious content |
| `website` | URL string | Personal website | Do not use as identity proof |
| `email` | String | User email | Mutable/unverified |
| `email_verified` | Boolean | OP confirms it performed email verification | Not permanent proof of ownership |
| `gender` | String | Gender info if provided | Sensitive; minimize |
| `birthdate` | String | Birthdate per OIDC format | Sensitive data; restrict processing |
| `zoneinfo` | String | User time zone | May be absent |
| `locale` | String | Preferred language/locale | Not proof of physical location |
| `phone_number` | String | Phone number | Mutable |
| `phone_number_verified` | Boolean | OP verified control of phone per process | Does not prove user holds number forever |
| `address` | JSON object | Address with OIDC-defined components | Not an arbitrary string |
| `updated_at` | Number | Last time end-user info updated per OP | Not proof all data is currently fresh |

**Not all** claims above are required in an ID token. OIDC often serves them via the **UserInfo endpoint** or OP claim requests per profile. RPs should request only truly needed data.

### 15.1. `email_verified` is not authorization evidence

An ID token containing:

```json
{
  "email": "employee@example.com",
  "email_verified": true
}
```

states that the OP reports the email was verified under the OP's process. Yet it:

- Does not prove the user holds `orders:delete` permission.
- Does not guarantee the email address has not changed owners.
- Does not prove the employee still works at the company.
- Is not a safe reason to **auto-link accounts across different issuers** just because emails match.
- Does not make email an immutable identifier.

If using email for contact/notifications, the RP needs update flows and privacy policies. If using email domain as an onboarding hint, an authoritative IdP/tenant/assignment policy and current status check are still mandatory.

### 15.2. `email_verified` must be Boolean

Wrong:

```json
{"email_verified":"true"}
```

Right JSON type:

```json
{"email_verified":true}
```

A loose parser may treat the string `"false"` as truthy in some languages, causing wrong decisions. If an app genuinely relies on this claim, it must **check the data type** and use it only after the ID token/UserInfo has been validly verified.

### 15.3. `address` is an object

Example:

```json
{
  "address": {
    "formatted": "123 Example Street, Example City",
    "street_address": "123 Example Street",
    "locality": "Example City",
    "country": "VN"
  }
}
```

Do not embed detailed addresses in the ID token if the app only needs a greeting. PII increases JWT leakage risk via logs/browsers and creates retention/privacy obligations.

## 16. Do `scope=profile email phone address` guarantee claims?

No. These OIDC scopes express **requests to access Standard Claim groups** per OIDC rules; the OP must still apply registration, consent, privacy, data availability, and policies.

For example:

```text
scope=openid profile email
```

can yield:

- An ID token with all mandatory authentication claims yet **containing neither email nor name**.
- A UserInfo endpoint returning `name`, `email`, `email_verified` when the client is authorized.
- Fewer claims if the user lacks data, declines consent, or policy withholds them.

**Never treat an absent claim as proof the user lacks that attribute.** It may simply be withheld, unrequested, or governed by privacy policy.

### 16.1. `claims` request parameter

OIDC supports a `claims` request parameter allowing requests for specific claims inside `id_token` or `userinfo`.

Illustrative JSON inside an authorization request:

```json
{
  "id_token": {
    "auth_time": {"essential": true},
    "acr": {
      "essential": true,
      "values": ["urn:example:assurance:high"]
    }
  },
  "userinfo": {
    "email": {"essential": true},
    "email_verified": null
  }
}
```

- `essential` signals a request per OIDC, **not a client right to force the OP to disclose data**.
- The OP may return an error if unable to satisfy essential requirements per profile/policy, or act per the relevant spec.
- The request must be URL-encoded, or use request objects/PAR when supported by the AS to shorten URLs and protect integrity.
- The client must still **inspect actual claims** in the response and handle omissions/mismatches safely.

Never place user secrets or unnecessary sensitive data into the authorization URL just to request a claim.

## 17. UserInfo endpoint: retrieving profile claims when needed

**UserInfo** is an OIDC endpoint exposed by the OP per profile to return info about the end-user. The RP calls it with a **UserInfo-appropriate access token**, not an ID token or refresh token.

Flow:

```mermaid
sequenceDiagram
    participant RP as OIDC Client
    participant OP as OpenID Provider
    participant UI as UserInfo Endpoint
    RP->>OP: OIDC code flow + PKCE
    OP-->>RP: id_token + access_token
    RP->>RP: Verify ID token (iss/sub/aud/exp/nonce...)
    RP->>UI: GET /userinfo; Authorization: Bearer access_token
    UI-->>RP: JSON claims (sub, name, email...)
    RP->>RP: Require UserInfo.sub == verified ID token.sub
    RP->>RP: Use only policy-approved profile claims
```

Illustrative UserInfo response:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sub": "usr-9e7d3b",
  "name": "Nguyễn Minh An",
  "email": "employee@example.com",
  "email_verified": true
}
```

### 17.1. Checking `sub` at UserInfo

**OIDC Core requires** the RP to verify that `sub` in the UserInfo response **matches exactly** `sub` in the verified ID token. If they differ, **do not use values from UserInfo**.

Why? A client could accidentally use another user's access token due to cache/session confusion. Skipping the `sub` check leads to attaching user A's profile to user B's session.

```text
Verified ID token:
  iss = https://login.example.com
  sub = user-A

UserInfo response:
  sub = user-B

=> REJECT; do not mix B's profile into A's session.
```

### 17.2. An access token calling UserInfo is not a token for every API

The OP may issue an access token usable at UserInfo, while an access token for Orders API has a different audience. **Never blindly send a bearer token to every endpoint** just because they share an issuer or account.

Whichever resource server receives a token must verify audience/scope per contract. The UserInfo endpoint must also protect transport, claims, and access tokens per OIDC.

### 17.3. Aggregated/distributed claims

OIDC Core defines **Aggregated Claims** and **Distributed Claims**, where some claims originate from another source. Handling them depends on the OP and trusted claim sources, including verifying signatures/issuers and preventing SSRF when dereferencing URIs.

If the app has no need for this structure, **never follow external URLs inside an ID token** and treat them as verified. Enable only when both client and OP fully support the profile/trust model.

## 18. Complete ID token verification workflow

This is the most critical step turning knowledge of claims into an executable client policy.

### 18.1. Step 1 — obtain the token from a trusted source

The RP must know:

- The selected trusted OP issuer.
- Token endpoint and JWKS from trusted OP metadata/registration.
- Client ID, permitted signing algorithm(s), and key material.
- Response type/flow (code, or legacy implicit/hybrid).
- Transaction state, nonce, PKCE verifier, and expected max_age/acr.

**Never take a JWKS URL or issuer from an unverified token's claim** and establish new trust from that claim.

### 18.2. Step 2 — check token format and JOSE defenses

- Cap token size, JSON nesting, and field counts to prevent DoS.
- Validate JWS/JWE structure per profile.
- If JWE: decrypt using the RP's configured key and verify inner signature/token per profile requirements.
- Never accept `alg=none` or unregistered algorithms just because the library can parse them.
- If asymmetric signing, verify with the public key of the **right OP and right key type/alg**.
- If profile uses symmetric algorithms, enforce OIDC key derivation/client secret handling; never let an attacker use a public key as an HMAC key (*algorithm confusion*).
- Accept keys only from the **trusted JWKS URI**; handle key rotation safely.

### 18.3. Step 3 — validate mandatory claims

```text
require iss == configured trusted issuer
require sub is nonempty string
require aud contains this client's client_id
require exp is numeric and not expired
require iat is numeric and plausible
```

Ensure the parser enforces proper types. An ID token with `aud=SomeOtherClient` must never enter the current session.

### 18.4. Step 4 — validate conditional claims

```text
if aud contains multiple values:
    enforce azp according to OIDC/profile policy

if azp exists:
    require azp == expected client_id (per client policy)

if nonce was sent or required:
    require nonce exists and equals expected transaction nonce

if max_age was requested:
    require auth_time exists and freshness <= max_age + bounded skew

if acr assurance was required:
    require returned acr satisfies agreed assurance policy

if front-channel code was returned with ID token:
    validate c_hash according to hybrid-flow rules

if front-channel access token was returned with ID token:
    validate at_hash according to flow rules

if UserInfo called:
    require userinfo.sub == validated_id_token.sub
```

**Never treat profile claims at this step as overriding permissions.** All business permissions still require dedicated policies.

### 18.5. Step 5 — establish a session for the right subject

Once the ID token is valid:

1. Look up or create the mapping from **`(iss, sub)`** to internal principal.
2. Never auto-link by email without a secure workflow.
3. Resolve current account/tenant/roles from authoritative sources.
4. Create a session cookie or server-side session with appropriate expiry/re-auth policies.
5. Mark the transaction's authorization code/state/nonce as consumed.
6. Never put raw ID tokens/refresh tokens in browser URLs or logs.

### 18.6. Validation diagram

```mermaid
flowchart TD
    A["Receive ID token at OIDC client"] --> B{"Valid OP/transaction and JOSE profile?"}
    B -- "No" --> X["Reject authentication"]
    B -- "Yes" --> C{"Signature/decryption via trusted keys valid?"}
    C -- "No" --> X
    C -- "Yes" --> D{"iss, sub, aud, exp, iat valid?"}
    D -- "No" --> X
    D -- "Yes" --> E{"azp, nonce, auth_time/max_age, acr per policy?"}
    E -- "No" --> X
    E -- "Yes" --> F{"at_hash/c_hash valid per flow?"}
    F -- "No" --> X
    F -- "Yes" --> G["Map (iss,sub) to internal user"]
    G --> H["Check current policies/roles"]
    H --> I["Create secure application session"]
```

## 19. Java 17 example: validating claims after signature verification

The snippet below covers only **claim validation after cryptographic validation**. Input is a `JWTClaimsSet` from Nimbus JOSE + JWT (available in many Java stacks), **whose signature/issuer trust has already been verified by a properly configured JWT processor**.

**Crucially: never call this snippet directly on an unverified JWT.** It does not pick JWKS URLs, decrypt JWEs, verify JWS signatures, or handle all OIDC hybrid/front-channel hash rules.

```java
import com.nimbusds.jwt.JWTClaimsSet;
import java.text.ParseException;
import java.time.Duration;
import java.time.Instant;
import java.util.Date;
import java.util.List;

public final class OidcIdTokenClaimsValidator {
    private OidcIdTokenClaimsValidator() {}

    public static void validate(
            JWTClaimsSet claims,          // Signature ALREADY verified with trusted OP keys
            String expectedIssuer,
            String expectedClientId,
            String expectedNonce,         // null if request did not use nonce
            Duration maxAge,              // null if not requested
            Instant now,
            Duration clockSkew) throws ParseException {

        if (!expectedIssuer.equals(claims.getIssuer())) {
            throw new SecurityException("Untrusted ID token issuer");
        }

        String subject = claims.getSubject();
        if (subject == null || subject.isBlank()) {
            throw new SecurityException("Missing ID token subject");
        }

        List<String> audience = claims.getAudience();
        if (audience == null || !audience.contains(expectedClientId)) {
            throw new SecurityException("Wrong ID token audience");
        }

        Date expiration = claims.getExpirationTime();
        Date issuedAt = claims.getIssueTime();
        if (expiration == null || issuedAt == null) {
            throw new SecurityException("Missing exp or iat");
        }
        if (!expiration.toInstant().isAfter(now.minus(clockSkew))) {
            throw new SecurityException("Expired ID token");
        }
        if (issuedAt.toInstant().isAfter(now.plus(clockSkew))) {
            throw new SecurityException("ID token issued in future");
        }

        String authorizedParty = claims.getStringClaim("azp");
        if (audience.size() > 1 && authorizedParty == null) {
            // Strict local policy; OIDC Core uses SHOULD for this check.
            throw new SecurityException("Missing azp with multiple aud");
        }
        if (authorizedParty != null
                && !expectedClientId.equals(authorizedParty)) {
            throw new SecurityException("Wrong authorized party");
        }

        if (expectedNonce != null) {
            String nonce = claims.getStringClaim("nonce");
            if (!expectedNonce.equals(nonce)) {
                throw new SecurityException("Nonce mismatch");
            }
        }

        if (maxAge != null) {
            Object rawAuthTime = claims.getClaim("auth_time");
            if (!(rawAuthTime instanceof Number)) {
                throw new SecurityException("Missing numeric auth_time");
            }

            long seconds = ((Number) rawAuthTime).longValue();
            Instant authenticationTime = Instant.ofEpochSecond(seconds);
            if (authenticationTime.isAfter(now.plus(clockSkew))) {
                throw new SecurityException("auth_time in future");
            }

            Duration age = Duration.between(authenticationTime, now);
            if (age.compareTo(maxAge.plus(clockSkew)) > 0) {
                throw new SecurityException("Authentication too old");
            }
        }

        // Continue with profile conditions:
        // acr/amr, c_hash/at_hash, JOSE/JWE, state/PKCE binding.
        // Never authenticate accounts by email or preferred_username.
    }
}
```

### 19.1. Exactly what does this example do?

- Verifies `iss` equals the **configured** expected issuer.
- Verifies `sub` is non-blank.
- Verifies `aud` contains the client ID.
- Verifies `exp`/`iat` and clock skew.
- Per example policy, requires `azp` when multiple audiences exist and checks it equals client ID.
- Verifies `nonce` if RP sent a nonce.
- Verifies `auth_time` when `max_age` is set.

### 19.2. What this example does **not** do

1. **Does not verify signatures**: a trusted JWT processor must verify JWS/JWE beforehand.
2. Does not specify whether `JWTClaimsSet` was parsed **strictly** to reject duplicate claims.
3. Does not check raw types of `exp/iat` if the parser coerced types before building `Date`; profile validation may need strict JSON typing at the parser layer.
4. Does not check `nonce` is an unused transaction bound to the right browser session; that belongs in the transaction store.
5. Does not verify `state`/PKCE verifier/callback issuer before/outside the ID token.
6. Does not validate `acr` against an assurance policy.
7. Does not compute `at_hash/c_hash` per OIDC flow.
8. Does not check total token lifetime/risk beyond `exp`; profile policy is needed.
9. Does not guard against `Instant.ofEpochSecond` overflow or extreme numeric values; production needs safe input/type bounds.
10. Does not handle session/logout management or stale claims.
11. Does not prove an access token has the right audience/scope to call Orders API.
12. Does not replace an OIDC-certified client library.

**Prefer a vetted OIDC client library** so validation handles flows, profiles, JOSE key rotation, and edge cases. Hand-written code should only serve educational purposes or act as an additive adapter for app-specific policies.

## 20. Authentication freshness: design by operation

Suppose an RP has three operation types:

| Action | Example authentication requirement | Data to check |
| --- | --- | --- |
| View dashboard | Valid OIDC session | Issuer/sub/session lifecycle |
| Change contact email | Recent authentication per policy | `max_age` → `auth_time` |
| Approve fund transfer | High assurance/step-up, re-auth when needed | `auth_time`, `acr`/`amr` per contract, transaction policy |

**Never use one shared `max_age` threshold across all operations** if risks differ. Also, a re-issued ID token can carry a fresh `iat` yet a stale `auth_time`.

### 20.1. Never use an undefined `acr`

If an OP issues:

```json
{"acr":"high"}
```

without a trust contract defining what `high` means, the RP must not assume "phishing-resistant MFA succeeded". High-risk operations need an explicit assurance policy binding authentication methods, lifetimes, and proof from an audited OP/IdP.

### 20.2. `login_required`, `interaction_required`, and step-up errors

When an RP requests fresh authentication yet the OP cannot complete non-interactively (e.g., `prompt=none`), the OP may return OIDC errors such as `login_required` or `interaction_required`.

The RP must handle errors per flow; never forge an ID token, never treat an old token as satisfying a fresh step-up, and never loop silent auth infinitely.

## 21. Stale claims: information in an ID token does not auto-update

Suppose at 09:00 the OP issues an ID token:

```json
{
  "iss": "https://login.example.com",
  "sub": "usr-9e7d3b",
  "aud": "orders-web",
  "iat": 1900000000,
  "exp": 1900000600,
  "email": "employee@old-domain.example",
  "email_verified": true,
  "department": "Sales"
}
```

At 09:05 the user transfers to Finance or loses access. The already-issued ID token **does not mutate** when the source profile/role changes.

### 21.1. Classifying by required freshness

| Data | Can it come from the ID token? | Typical freshness needed |
| --- | --- | --- |
| `iss`, `sub` | Yes, after validation | Identifier bound to transaction |
| `auth_time` | Yes when OP issues per policy | Checked against max_age/step-up |
| Display name | Yes if OP issues, not mandatory | Updated when needed for UI |
| Email/phone | Yes if granted, though mutable | Re-fetch/verify when critical |
| Employee status | Should not rely solely on long-lived snapshot | Current organizational policy |
| Admin role/grant | No universal OIDC Core standard for all apps | Authoritative authorization store |
| Tenant membership | Custom claims may exist, yet insufficient alone | Check live mapping/ACL |
| Record-level permissions | Should not embed full ACLs in ID token | Enforced at resource server |

### 21.2. `updated_at` is helpful yet does not make tokens real-time data

`updated_at` can indicate when the OP reports profile info was last updated. It **is not an instant cross-system sync mechanism** and does not prove external role/permission databases remain current.

If the app needs immediate permission changes, consider:

- Server-side authorization lookups.
- UserInfo/profile refreshes per policy.
- Short cache TTLs with controlled invalidation.
- Event-driven session updates/revocations if supported.
- Introspection or token state checks with suitable freshness.
- Short token TTLs; refresh/reissue per policy.

Never lengthen ID token lifetimes to "reduce login prompts" and turn snapshot claims into the sole authorization source.

## 22. ID token and access token: preventing cross-token confusion

A system may receive JWT ID tokens and JWT access tokens from the **same OP/AS**. If an API verifies only signature and `sub` while ignoring `aud`/token profile, an attacker can misuse an ID token:

```text
ID token:
  iss = https://login.example.com
  aud = orders-web
  sub = user-123

Orders API expects:
  access token aud = https://orders-api.example.com
  scope = orders:read

Wrong:
  API verifies signature => 200

Right:
  API rejects ID token because aud/profile does not belong to Orders API.
```

### 22.1. Two separate validation pipelines are needed

**OIDC client (RP):**

```text
ID token -> verify OP/JWS/JWE + iss/sub/aud(client ID) + exp/iat
         -> nonce/auth_time/azp/acr/hash per flow
         -> establish authentication principal
```

**Orders API (RS):**

```text
Access token -> verify AS signature or introspection
             -> token type/profile + iss/aud(Orders API) + exp/nbf
             -> scope, client/workload/user, and resource authorization
```

Never merge both pipelines into `verifyJwtSignatureAndReadSub()` and let every JWT pass.

### 22.2. RFC 9068 is an access-token profile, not an ID-token profile

RFC 9068 specifies the **JWT Profile for OAuth 2.0 Access Tokens**, with its corresponding claims/JOSE rules. **Never apply RFC 9068 rules mandating `client_id`/`jti`/`typ=at+jwt` to OIDC ID tokens**, nor substitute ID-token claim lists for access tokens.

A resource server must distinguish token types when one issuer signs multiple JWT kinds. Having `email` or `sub` does not identify whether a token is an ID token or an access token.

## 23. Refresh tokens and receiving a new ID token

If the RP is granted a refresh token per grant/policy, it can request fresh tokens at the token endpoint. In OIDC, a token response from a refresh grant can include a **new ID token** per OIDC rules.

### 23.1. A new ID token does not mean the user just re-logged in

When an OP uses a refresh token to issue a new ID token:

- `iat` reflects the new issuance time.
- The grant-bound user `sub` must retain identical OIDC semantics.
- `auth_time`, if present, can remain the **older authentication timestamp**.
- Profile claims may or may not change, depending on the OP.
- The RP must still validate the new ID token for issuer, audience, timestamps, and relevant conditions.

**Never conclude "getting a new ID token means the user just completed MFA".** If a sensitive action requires re-auth, initiate a proper OIDC authentication request with `max_age`/assurance.

### 23.2. Do not blindly enforce old request nonces on refresh responses

Nonce belongs to the authentication transaction. Rules for nonce in ID tokens returned from refresh/token responses must follow OIDC Core and the specific profile; never mechanically enforce **an old authorization request's nonce** on subsequent reissued ID tokens unless required by protocol.

Use an OIDC library distinguishing **authentication transactions** from **refresh token grants**. Never establish a fresh login session just because a refresh response includes something shaped like an ID token.

### 23.3. Rotation and replay

For public clients issued refresh tokens, OAuth Security BCP mandates suitable replay defenses like rotation or sender-constraining. However:

- Rotation protects the **refresh token lifecycle**.
- Nonce/state protect the **authentication transaction**.
- Signatures/claims protect **ID token acceptance**.
- Resource servers protect **API access tokens**.

These layers cannot substitute for one another.

## 24. Logout, sessions, and ID token lifetime

### 24.1. ID token expiry is not always app logout time

RPs usually create their own session after verifying an ID token. **ID token expiration** and **application session lifetime** do not have to match; each has its own threat model and controls.

An expired ID token does not automatically wipe the RP's server-side cookie session; conversely, a revoked session must never be revived just because a user holds an unexpired ID token.

### 24.2. Logout needs dedicated design

Several OIDC/OAuth mechanisms apply:

- RP-initiated logout at the OP if supported.
- Front-channel/back-channel logout per profile.
- Session cookie invalidation at the RP.
- Token revocation at the AS when supported/applicable.
- Clearing tokens from local/browser storage and revoking refresh grants as needed.

Some OIDC logout profiles place a `sid` (session ID) claim in the ID token or logout token. **`sid` is not one of the five mandatory OIDC Core ID token claims**, and must never be treated as a bearer/access token.

A **Logout Token** is a logout-profile token type, not a normal login ID token; clients must validate its exact type/message and prevent cross-token confusion.

### 24.3. Do not store raw ID tokens carelessly

Avoid placing them in:

- Browser localStorage/sessionStorage when the XSS threat model disallows it.
- HTTP access logs/analytics.
- URL queries/fragments, clipboards, or issue trackers.
- Error stack traces, debug dumps, or CI logs.
- Systems other than the RP to which the ID token was issued.

A BFF/server-side OIDC client can send only an appropriate **`HttpOnly`/`Secure`/`SameSite` session cookie** to the browser while keeping ID/refresh tokens server-side per policy. Browser cookie sessions still require CSRF and XSS protections; a BFF is not a silver bullet.

## 25. Privacy and minimization in ID tokens

Because an ID token is typically a readable JWS payload, PII claims can leak if tokens are stored, logged, or shared improperly.

### 25.1. Include only information needed for authentication

A minimal ID token may carry only the mandatory claims and conditional claims like nonce/auth_time as needed:

```json
{
  "iss": "https://login.example.com",
  "sub": "usr-9e7d3b",
  "aud": "orders-web",
  "iat": 1900000000,
  "exp": 1900000600,
  "nonce": "n-4a9b7c..."
}
```

Avoid embedding by default:

```text
full employee directory
all group memberships
raw permissions/ACL per resource
home address, phone, birthdate
all tenant memberships
payment/customer sensitive data
```

Even if the AS is allowed by policy to release that data, evaluate **purpose, audience, retention, and logging footprint**.

### 25.2. Custom claims need clear namespacing and contracts

Many OPs offer custom claims such as `roles`, `groups`, or `tenant_id`. These **are not OIDC Core Standard Claims guaranteed universally across all OPs**.

A system can use namespaced claims:

```json
{
  "https://claims.example.com/tenant_id": "tenant-alpha",
  "https://claims.example.com/department": "sales"
}
```

This is a **custom profile**; semantics, types, freshness, and trust must be documented. Never blindly trust a custom claim inside an ID token as proof the user has write permissions.

### 25.3. Never blindly fetch URLs inside claims

Claims like `picture`, `profile`, or custom URLs may point to external sites. Backends must not fetch URLs from tokens/UserInfo without SSRF controls, scheme/host allowlists, and safe data handling.

**A verified token does not turn a URL inside it into a trusted endpoint for the backend to call.**

## 26. Real-world scenario: two IdPs sharing an email

An app supports:

- Corporate OP: `https://login.corp.example`.
- Customer OP: `https://login.partner.example`.

Both valid ID tokens may contain:

```json
{"email":"alex@example.com","email_verified":true}
```

Yet `iss` and `sub` differ.

### 26.1. Flawed design

```text
onLogin(idToken):
    verifySignature(idToken)
    user = database.findByEmail(idToken.email)
    createSession(user)
```

If another issuer mints a token with a matching email, the app could link the wrong account by email. This is especially hazardous when OPs enforce unequal email verification standards or users change addresses.

### 26.2. Proper design

```text
verified = validateIdTokenForTrustedIssuerAndClient(idToken)

externalKey = (verified.iss, verified.sub)
user = database.findByExternalIdentity(externalKey)

if not found:
    use trusted onboarding/account-linking flow
    do not silently link by email alone

createAppSession(user, verifiedAuthContext)
```

Users can be allowed to **link two identities** via a workflow proving control of both accounts, requiring MFA/step-up when needed, audited and hardened against account takeover.

**Takeaway:** `email_verified` describes an email attribute at the OP; it does not replace the OIDC **`(iss, sub)`** identifier.

## 27. Real-world scenario: changing MFA policy yet misreading `iat`

An internal bank requires employees to reauthenticate before approving a payment. The OP just issued an ID token at 10:00, yet the user logged in via SSO at 08:00.

### 27.1. Common bug

The application checks:

```text
now - id_token.iat <= 5 minutes
=> allow payment approval
```

Problem: a recent `iat` does not prove the user just completed authentication/step-up.

### 27.2. Right approach

1. Before the sensitive action, the RP initiates OIDC authentication with policy-appropriate `max_age` or `acr_values` assurance.
2. The OP performs authentication/step-up if needed.
3. The RP receives the ID token and checks `auth_time` and `acr`/`amr` per the agreed profile.
4. The RP **still checks transaction approval permissions** in the business system, amounts/limits, and current state.
5. Never trust an uncontracted custom `"mfa=true"` claim as strong evidence.

**Takeaway:** the ID token supplies authentication context, while business decisions must combine live authoritative permission sources.

## 28. Real-world scenario: UserInfo belongs to the wrong account

An SPA/BFF uses an access token mistakenly cached by client rather than user session. User A finishes logging in, yet the UserInfo request uses User B's token.

### 28.1. If the `sub` check is skipped

The RP may receive UserInfo `email=B@example.com` and display B inside A's session, or worse, create a wrong account mapping.

### 28.2. When checked properly

```text
Verified ID token:
  iss = https://login.example.com
  sub = user-A

UserInfo:
  sub = user-B

Outcome:
  reject UserInfo response
  invalidate wrong token cache entry
  audit session/token association
```

Checking `sub` is an **OIDC protocol invariant**, not merely UI advice.

## 29. Common misconceptions

| Misconception | Why is it false? | Accurate understanding |
| --- | --- | --- |
| "ID token is an API access token" | `aud` is usually client ID; purpose is authentication | API accepts only profile/audience-compliant access tokens |
| "Validly signed JWT means every claim is usable" | May have wrong issuer, audience, nonce, exp, or token type | Full OIDC validation |
| "Base64url-decoding counts as verification" | Decoding proves neither signature nor origin | JOSE crypto + claims validation |
| "`sub` is an email or username" | Subject is opaque, optionally pairwise | Use `(iss, sub)` |
| "Two issuers with same `sub` means same person" | Sub is issuer-unique, not global | Pair issuer and sub |
| "`email_verified=true` guarantees admin rights" | Only indicates OP email verification status | Separate authorization |
| "ID token `aud` is the API URL" | ID token audience is RP/client | Separate ID/AT |
| "If `azp` is present, skip `aud`" | `azp` does not replace audience | Verify both per profile |
| "Unexpired `exp` means user just logged in" | `exp` is only token lifetime | `auth_time` with `max_age` |
| "Fresh `iat` means fresh MFA" | New token may come from SSO/refresh | `auth_time`, `acr`/`amr` |
| "Nonce is mandatory in every Code flow" | Code flow nonce is optional per OIDC Core | If used, must verify |
| "With PKCE, nonce/state are unnecessary" | PKCE protects code exchange | Independent transaction binding |
| "`at_hash` is mandatory in every ID token" | Depends on flow and where AT is returned | Check per OIDC response type |
| "`c_hash` must always appear in Code flow" | Required specifically when code travels front-channel with ID token | Follow hybrid/flow rules |
| "`acr=high` always means phishing-resistant MFA" | Custom strings lack global semantics | Trust contract/assurance policy |
| "`amr` is always a mandatory array" | Optional claim | Validate when needed per profile |
| "`profile` scope guarantees email/name in ID token" | OP may serve via UserInfo or withhold | Handle missing claims |
| "UserInfo does not need `sub` comparison" | Risks mixing sessions/users | Require exact `sub` match |
| "JWT claims are always up-to-date" | Tokens are issued snapshots | Fresh policy lookup/cache controls |
| "OP logout immediately invalidates all RP sessions/ATs" | Depends on logout/revocation propagation | Design separate session lifecycle |
| "Public key from token's `jku` is trustworthy" | Attacker can point to own JWKS | Trusted OP metadata/JWKS |
| "Changing `alg=none` keeps ID token valid if payload looks right" | Breaks crypto policy and profile | Accept only registered/trusted algorithms |
| "Role claim in ID token allows editing any tenant" | Lacks resource/tenant policy | Live authorization at RS |

## 30. Test matrix for ID token claims and anti-forgery

Assumptions:

- Trusted OP: `https://login.example.com`.
- RP client ID: `orders-web`.
- OIDC Authorization Code + PKCE flow, with `state` and `nonce`.
- RP creates a session **only after** ID-token validation.
- Orders API accepts API-dedicated access tokens.

| # | Test case | Expected result |
| --- | --- | --- |
| 1 | JWS ID token with valid issuer/audience/signature/exp/iat/nonce | RP may create principal after remaining checks |
| 2 | Missing `iss` | Reject |
| 3 | `iss` from another OP even if token signature parses | Reject |
| 4 | `iss` differs in case/path from registered issuer | Reject per exact identifier |
| 5 | Missing `sub` | Reject |
| 6 | `sub=""` | Reject |
| 7 | `sub` is object/null | Reject |
| 8 | Same `sub` from two distinct issuers | Never auto-merge into same user |
| 9 | Pairwise subjects for same user across 2 sector identifiers | Never infer/merge |
| 10 | Missing `aud` | Reject |
| 11 | `aud` lacks `orders-web` | Reject |
| 12 | `aud` array contains `orders-web` and another audience | Check `azp` per policy |
| 13 | Multiple `aud` yet missing `azp` under strict local policy | Reject |
| 14 | `azp` present yet differs from client ID | Reject |
| 15 | Valid `azp` yet wrong `aud` | Reject |
| 16 | Missing `exp` | Reject |
| 17 | Expired `exp` | Reject |
| 18 | `exp` as string | Reject via strict typing |
| 19 | Missing `iat` | Reject |
| 20 | `iat` in future beyond skew policy | Reject |
| 21 | ID token `alg=none` outside trusted profile | Reject |
| 22 | ID token signed with wrong OP signing key | Reject |
| 23 | `kid` absent from trusted JWKS | Reject/refresh keys per policy; never fetch attacker URL |
| 24 | JWT contains attacker-injected `jku` | Never fetch untrusted JWKS |
| 25 | HS/RS algorithm confusion attempt | Reject |
| 26 | JWKS key rotation during rollout | Accept only trusted rotated keys per policy |
| 27 | ID token `email` payload tampered after signing | Signature validation fails |
| 28 | ID token JWE wrong key/alg | Reject per encryption profile |
| 29 | Nonce matches transaction | Accept if remaining checks pass |
| 30 | Nonce missing when client sent nonce | Reject |
| 31 | Wrong nonce | Reject |
| 32 | Nonce from another session/browser | Reject |
| 33 | Wrong callback `state` despite valid ID token signature | Reject callback |
| 34 | Wrong PKCE verifier during code exchange | OP rejects token request |
| 35 | Reused authorization code | OP rejects reuse |
| 36 | Multi-AS transaction issuer differs from ID token `iss` | Reject mix-up |
| 37 | Requested `max_age` yet ID token lacks `auth_time` | Reject |
| 38 | `auth_time` exceeds freshness bound | Reject/initiate re-auth |
| 39 | Implausibly future `auth_time` | Reject |
| 40 | Fresh `iat` yet stale `auth_time` | Do not equate token issuance with authentication |
| 41 | Requested strong assurance yet `acr` fails policy | Deny sensitive operation |
| 42 | `amr=["pwd"]` when policy demands MFA | Do not auto-accept |
| 43 | `acr` string `"high"` undefined by OP contract | Do not auto-elevate assurance |
| 44 | Hybrid ID token + code yet wrong `c_hash` | Reject |
| 45 | Hybrid ID token + AT yet wrong `at_hash` | Reject |
| 46 | Code flow token endpoint ID token lacking `c_hash` | Do not reject solely for missing optional claim |
| 47 | Code flow receives `at_hash` and profile requires checking | Compute/match hash accurately |
| 48 | UserInfo `sub` matches verified ID token | May consume claims per policy |
| 49 | UserInfo `sub` mismatches | Reject all UserInfo values |
| 50 | UserInfo missing `sub` | Do not use UserInfo as profile proof |
| 51 | `email_verified` is string `"true"` | Reject when relying on Boolean claim |
| 52 | Email changed after token issuance | Account ID remains based on `iss/sub` |
| 53 | Two OPs emit matching verified email | Do not auto-link accounts |
| 54 | Role/tenant claim changed after login | Live permissions checked at authoritative store |
| 55 | ID token sent to Orders API | RS rejects token-type/audience |
| 56 | Access token `aud=Orders API` used as ID token | RP rejects |
| 57 | Refresh token sent to Orders API | RS rejects |
| 58 | ID token has duplicate claim names `aud` or `exp` | Parser/policy rejects or handles safely and consistently |
| 59 | Oversized/deeply nested ID token | Blocked by parser/DoS limits |
| 60 | ID token/UserInfo has `picture` URL pointing to internal address | Never SSRF-fetch untrusted URLs |
| 61 | Raw ID token logged in callback/error | Test fails; must redact |
| 62 | Session revoked while ID token remains unexpired | Do not revive session against policy |
| 63 | RP logout leaves refresh token active | Verify deletion/revocation per session contract |
| 64 | New ID token via refresh grant with stale `auth_time` | Do not treat as re-auth |
| 65 | Token omits profile claims despite requesting `profile email` | Client handles missing claims cleanly |
| 66 | ID token profile carries unnecessary PII | Privacy review flags and minimizes claims |
| 67 | Client uses `email` claim as admin role | Security review flags authorization flaw |
| 68 | JWKS endpoint errors during key rotation | Fail closed/cached keys per trust policy; never trust attacker keys |
| 69 | Replay authorization transaction with consumed state/nonce | RP rejects |
| 70 | Token from another issuer shares `sub`/email | Do not log into same user without trusted account linking |

### 30.1. Separating test layers

To pinpoint bugs clearly, organize tests by layer:

```text
1. JOSE unit tests:
   JWS/JWE, alg/kid/key rotation, parser limits

2. OIDC claims tests:
   iss/sub/aud/exp/iat, nonce, auth_time, azp, hashes

3. OAuth transaction tests:
   state, PKCE, redirect URI, issuer binding, one-time code

4. UserInfo/profile tests:
   sub exact match, PII, email_verified typing, stale claims

5. Session and authorization tests:
   account linking, MFA freshness, tenant permissions, logout/revoke

6. Resource server tests:
   reject ID token, validate access token audience/scope/type
```

Never test only `JWT.decode()` returning JSON payload and conclude login is valid.

## 31. Pre-production review checklist for using ID tokens

1. **Issuer:** Is the OP issuer selected from trusted config/discovery, never from arbitrary tokens/URLs?
2. **Token format:** Are JWS/JWE checked per OIDC/JOSE profile and parser limits?
3. **Algorithm/key:** Only permitted algorithms accepted, trusted OP JWKS, and safe rotation?
4. **Mandatory claims:** Are types/values of `iss`, `sub`, `aud`, `exp`, `iat` verified?
5. **Subject ID:** Using `(iss, sub)` to map users, never auto-linking by email?
6. **Audience:** Does `aud` contain the exact RP client ID? Is `azp` checked when needed?
7. **Expiration:** `exp`, `iat`, and bounded skew enforced per policy?
8. **Nonce:** If client sent/required nonce, is nonce verified once per transaction/session?
9. **State/PKCE:** Are callback state, PKCE verifier, and anti-mix-up issuer properly bound?
10. **Freshness:** With `max_age`, is actual `auth_time` verified?
11. **Assurance:** Are `acr`/`amr` interpreted per OP contract rather than arbitrary strings?
12. **Hash binding:** Are `at_hash`/`c_hash` checked per flow when needed, without misapplying to all tokens?
13. **UserInfo:** Does client send only the right access token and match `sub` against verified ID token?
14. **Profile claims:** Is `email_verified` parsed as Boolean; missing claims handled without assuming presence?
15. **Privacy:** Are unnecessary PII/groups/ACLs stripped from ID tokens and telemetry?
16. **Fresh authorization:** Are roles, tenants, employee status, and resource permissions checked against live authoritative sources?
17. **Cross-token:** Does Orders API reject ID tokens, refresh tokens, and authorization codes as ATs?
18. **Session:** Does RP decouple session lifetime/logout from ID token `exp` per policy?
19. **Refresh:** Are new ID tokens from refresh grants prevented from masquerading as fresh MFA?
20. **Logs:** Are raw ID tokens, access tokens, session cookies, nonces/verifiers kept out of logs/errors?
21. **Multi-issuer:** Are issuer binding and account-collision/mix-up defenses in place?
22. **Robust parsing:** Are duplicate claims, wrong types, oversized tokens, and JWE/alg confusion tested?
23. **Operational:** Do JWKS cache/rotation, clock skew, OP outages, and session revocation have defined SLOs?
24. **Testing:** Has the full matrix across signatures, claims, transactions, UserInfo, sessions, and RS run in a production-equivalent environment?

## 32. Summary

**An ID token is an OIDC authentication assertion**, intended for the **OIDC client/Relying Party**. Its five mandatory claims are **`iss`, `sub`, `aud`, `exp`, `iat`**; issuer must be trusted, subject interpreted within the issuer, audience must include client ID, and timestamps must be valid.

Claims **`nonce`, `auth_time`, `azp`, `acr`, `amr`, `at_hash`, `c_hash`** guard additional boundaries **conditionally and by OIDC flow**: transaction binding, authentication freshness, authorized party, assurance, and code/access token binding. Not all of them are mandatory in every ID token. **Standard Claims** such as `name`, `email`, `email_verified`, `phone_number`, and `address` are profile attributes that can be absent, mutable, and require privacy protection.

**A valid JWT signature alone is not enough.** The client must verify all OIDC claims/profile rules and bind the transaction before creating a session; **UserInfo `sub` must match ID token `sub`**. Thereafter, access to Orders API still depends on an **access token with the right audience/scope** and live data authorization, not the ID token or a stale email/role claim.

## Standards for further reading

- **OpenID Connect Core 1.0:** ID Token, ID Token Claims, ID Token Validation, Authentication Request, Standard Claims, UserInfo, response types, and nonce/auth_time.
- **OpenID Connect Discovery 1.0:** OP Configuration, issuer, JWKS URI, supported claims/response types.
- **OpenID Connect Dynamic Client Registration 1.0:** client ID, token signing/encryption registration, and subject identifier settings.
- **RFC 7519 — JSON Web Token (JWT):** claims, NumericDate, `iss`/`sub`/`aud`/`exp`/`iat`.
- **RFC 7515 — JSON Web Signature (JWS):** JOSE signatures and JWS Compact Serialization.
- **RFC 7516 — JSON Web Encryption (JWE):** token encryption and nested token handling.
- **RFC 7517 — JSON Web Key (JWK):** key representation and JWK Sets.
- **RFC 7518 — JSON Web Algorithms (JWA):** JOSE algorithms and cryptographic constraints.
- **RFC 8725 — JSON Web Token Best Current Practices:** defeating algorithm confusion, key confusion, cross-JWT confusion, and input parsing risks.
- **RFC 6749 — OAuth 2.0 Authorization Framework:** authorization codes, access/refresh tokens, and token endpoint.
- **RFC 7636 — Proof Key for Code Exchange (PKCE):** code verifier/challenge binding for Authorization Code flow.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** OAuth/OIDC defenses, CSRF, replay, and token handling.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** distinguishing access-token profiles from ID tokens.
- **RFC 7662 — OAuth 2.0 Token Introspection:** checking opaque access token state at resource servers.
- **OpenID Connect RP-Initiated Logout / Front-Channel Logout / Back-Channel Logout:** session/logout semantics and `sid` claims per profile.
- **OWASP OAuth2 Cheat Sheet / Authentication Cheat Sheet:** session protection, token validation, and application authorization.
