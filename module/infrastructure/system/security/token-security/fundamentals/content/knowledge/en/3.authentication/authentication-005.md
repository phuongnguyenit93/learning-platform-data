# Multi-Factor Authentication and Token Assurance

A user successfully logs in with a password and an OTP code, then receives an access token to call a money transfer API. The critical question is: **can the API conclude this token is safe enough to transfer money simply because the account has used MFA before?** Not necessarily. The API needs to know how the authentication occurred, since when, and whether it meets policy for the current action; at the same time, the token must be valid, intended for the right API, and protected against theft or replay.

**Multi-factor authentication (MFA)** increases confidence that the authenticating user controls the required factors. **Token assurance** in this lesson refers to how we evaluate **the trustworthiness of authentication evidence and tokens used in an access decision**: issuer, integrity, purpose alignment, authentication timestamp, authentication method, and post-issuance risks. "Token assurance" is not the name of a standard JWT claim or a single uniform assurance level automatically understood identically by every system.

This lesson belongs to the **Authentication** section of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module: focusing on MFA, how authentication assurance is expressed in OAuth 2.0/OpenID Connect (OIDC), its relationship to JWT or opaque access/refresh tokens, and the conditions under which an API trusts and authorizes a specific request.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish authentication factor categories and recognize cases that have two steps yet are not MFA.
- Compare password + TOTP, SMS OTP, push MFA, and passkeys/WebAuthn by phishing resistance and method limitations.
- Explain the difference between **login session authentication assurance**, **token validity**, and **resource authorization**.
- Understand the role of OIDC claims `acr`, `amr`, and `auth_time`; distinguish them from `iat`, `iss`, `aud`, `exp`, and `scope`.
- Build a **step-up authentication** flow when sensitive operations require strong MFA or a fresher authentication event.
- Avoid confusing "MFA enabled" with "tokens cannot be stolen or replayed."

## 2. What Is MFA and Why Are Multiple Factors Needed?

Authentication answers "which identity is the requester proving control over?". MFA combines **at least two factors from independent categories**.

| Factor category | Meaning | Examples |
|---|---|---|
| **Something you know** | A secret the user memorizes | Password, user-memorized PIN |
| **Something you have** | A device or authenticator proving possession | FIDO2 security key, OTP generator device, private key inside an authenticator |
| **Something you are** | Physical characteristics used in the authentication workflow | Fingerprint, face, when bound to a suitable authenticator |

For example, **password + TOTP from an authenticator app** can provide two factors: password knowledge and control of the enrolled TOTP device/secret. However, **password + security questions** are essentially two pieces of evidence from the same "knowledge" category; two input screens do not make MFA.

**Not every code sent via email or SMS provides the same assurance level.** Email may be accessible right inside the same session on a compromised device; SMS is vulnerable to SIM swapping, infrastructure interception, or tricking users into sharing codes. Factor independence, device enrollment, transaction confirmation, and account recovery paths all affect real-world assurance.

### 2.1. 2FA, MFA, and multi-step verification

- **2FA (two-factor authentication)**: strictly two independent factor categories.
- **MFA**: two or more factor categories; in many products, "2FA" and "MFA" are used almost interchangeably, yet one must verify true independence.
- **Two-step verification**: two verification steps; does not guarantee two distinct factor categories.
- **Passwordless authentication**: does not use traditional passwords; **can** achieve multi-factor assurance when a cryptographic authenticator combines key possession with **user verification** via PIN or biometrics, though not every passwordless login automatically equals MFA.

A fingerprint used **for local unlocking** on a phone does not mean biometric data is sent to the Authorization Server. For instance, WebAuthn typically uses a user-verification signal on the device to authorize signing a challenge with the private key; the server verifies using the public key without ever receiving fingerprint data.

### 2.2. Security goals of MFA

When a password is leaked through phishing or a database breach, an attacker still has to defeat the remaining factor. However, MFA does not automatically prevent every threat:

- An OTP entered on a fake website can be relayed immediately to the real website.
- Users may accidentally approve repeated push prompts (*MFA fatigue*).
- A login session or bearer token stolen **after MFA completes** can be reused.
- Weak account recovery can allow an attacker to disable or replace MFA.

Therefore, assurance must consider both **authentication method strength and subsequent session/token protection**.

## 3. Strength of MFA Methods

| Method | Characteristics | Notable risks | Suitable usage guidance |
|---|---|---|---|
| **Password + SMS OTP** | Easy to deploy, works on many phone types | SIM swap, code relay/phishing, telecom dependency | Fallback option or when policy accepts this protection level |
| **Password + TOTP** | Codes derived from a secret, rotating over time; needs no cellular signal | Susceptible to real-time phishing relay; secret can be copied or stored insecurely | Common for general applications if implemented properly |
| **Password + push MFA** | User confirms request on a registered app/device | Push fatigue, accidental approval; push designs lacking proper context binding | Should include number matching, request details, and rate limits |
| **FIDO2/WebAuthn with user verification** | Authenticator uses cryptographic keys bound to website origin | Device handling, syncing, and recovery workflows need strict policies | Preferred for sensitive access and phishing-resistance needs |
| **Dedicated security key** | Can protect keys in hardware and perform user verification per device capability | Key loss, weak fallback mechanisms, misconfigured UV requirements | Suitable for privileged accounts and high-assurance requirements |

**Phishing-resistant MFA** is a property that must be verified from the **protocol and implementation**, not from an "MFA" label. FIDO2/WebAuthn binds authentication to the service's origin; TOTP or SMS codes typically lack equivalent binding and can still be relayed.

WebAuthn has two easily confused concepts:

- **User presence (UP)**: user interaction occurred, e.g., touching a security key.
- **User verification (UV)**: the authenticator verified the user via PIN, biometrics, or equivalent mechanism.

If policy requires combining possession with a second factor, the server must verify the **exact UV property** and authenticator type policy. Simply seeing a "key touch" is insufficient to infer multi-factor verification.

## 4. Three Trust Layers to Keep Separate

Suppose the AS has just issued a valid JWT access token. There are three distinct questions:

| Layer | Question | Example conditions |
|---|---|---|
| **Authentication assurance** | By what mechanism, at what assurance level, and when was the user/subject authenticated? | Was MFA completed? Is the method phishing-resistant? How long ago was the last authentication? |
| **Token validity / trust** | Was the token issued by a trusted issuer, intended for this API, unexpired, and untampered? | Signature or introspection, `iss`, `aud`, `exp`, token type, revocation status |
| **Authorization** | Given the subject and evidence presented, is this request allowed on the specific resource? | Scope, role, tenant, ownership, business risk level |

**Satisfying one layer does not imply the other two are satisfied.**

- A user logs in with strong FIDO2, yet an access token whose `aud` is `payments-api` is invalid for use at `orders-api`.
- An access token with a valid signature and `scope: transfer:write` may still lack the authentication level or freshness required by the money transfer API.
- A user with policy-compliant MFA who lacks permission to view another person's account must still be denied.

The **Authorization Server / OpenID Provider (AS/OP)** decides token issuance based on authentication results and its policy. The **Resource Server (API)** validates tokens and enforces API access conditions. The **OIDC Client** validates ID tokens issued by the OP for that client itself. Never use "logged in with MFA" as an excuse to skip token validation or authorization checks.

### 4.1. There is no universal standard JWT claim named “mfa=true”

Systems may define custom claims, but applications must agree on **who sets the value, what it means, how long it remains valid, and acceptance rules**. Avoid arbitrary interpretations of claims:

- `mfa_enabled: true` may only indicate **the account has MFA enrolled**, not that the current login passed MFA.
- `mfa_verified: true` does not tell which method, since when, or whether it is phishing-resistant without a data contract.
- `iat` indicates **when the token was issued**, not that the user just performed MFA at that moment.
- `scope` indicates granted authorization scope, **not** identity assurance level.
- `jti` identifies a token; having `jti` alone **does not prevent replay**.

In OAuth 2.0, access tokens may be self-contained JWTs or opaque tokens requiring introspection. Both can convey **assurance context** if the AS and API have a clear contract; assurance cannot be judged merely from the token format.

## 5. Representing Assurance in OpenID Connect

OIDC defines several claims to express authentication context in an **ID token**. This is evidence intended for the **OIDC Client**; ID tokens never replace API access tokens.

| Claim | Interpretation | What cannot be inferred automatically |
|---|---|---|
| `acr` — Authentication Context Class Reference | Identifies the **authentication class/context** per issuer and relying system policy | Has no inherent "high/low" ordering; values are meaningful only by contract |
| `amr` — Authentication Methods References | List of references to methods involved in authentication | Does not by itself prove phishing resistance or a given AAL |
| `auth_time` | Timestamp when the user was authenticated at the OP (NumericDate, seconds since Unix epoch) | Not equivalent to `iat`; does not guarantee every token issuance involved re-authentication |
| `iat` | Token issuance time | Not MFA time |
| `iss` | Token issuing source | Not user identity |
| `aud` | Designated token recipient | ID tokens usually target the client; access tokens need the API's audience |

Example **illustrative ID token payload** issued by the OP for OIDC client `bank-web`:

~~~json
{
  "iss": "https://login.example.com",
  "sub": "user-742",
  "aud": "bank-web",
  "iat": 1893452500,
  "exp": 1893453100,
  "auth_time": 1893452400,
  "acr": "urn:example:authn:strong",
  "amr": ["pwd", "otp"]
}
~~~

The value `urn:example:authn:strong` is defined by the example system; it is **not** a standard assurance level name understood identically by all identity providers. `amr` containing `pwd` and `otp` may reflect password plus an OTP method, yet is insufficient to assert phishing-resistant authentication. Examine the issuer's policy, actual methods, and agreed semantics.

### 5.1. `acr`, `amr`, and `auth_time` complement each other

- `acr` expresses **the assurance context/level achieved under OP policy**.
- `amr` helps explain **which methods were used**; a single method may incorporate multiple internal factors.
- `auth_time` helps verify **freshness** of the authentication event.

For example, an API requires "a method evaluated as strong by the issuer **and** authenticated no more than 5 minutes ago." A token with a qualifying `acr` whose `auth_time` is stale is still insufficient. A token with a fresh `auth_time` using only a weak method is also insufficient.

Note that these three claims describe an **authentication event**; they do not replace session status checks, risk detection, authorization checks, or bearer token protection.

### 5.2. NIST AAL and `acr` are two different concepts

The **Authenticator Assurance Level (AAL)** framework of NIST SP 800-63B defines sets of requirements on processes and authenticators. AAL levels specify requirements on authentication evidence, mechanism strength, attack resistance, and operations. **You cannot turn a token into "high AAL" simply by adding a claim.**

`acr` in OIDC is **a context value**. Only when the OP documents/commits to mapping an `acr` value to a specific authentication policy can the client or Resource Server use that mapping to request the appropriate assurance level. Never assume `acr = "2"` means AAL2, or `acr = "3"` means AAL3 across all systems.

## 6. MFA Login Flow, Token Issuance, and API Validation

Diagram depicting a banking app with Authorization Code + PKCE, OP also acting as AS, and Resource Server as the banking API.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant C as OIDC Client (bank-web)
    participant AS as OP / Authorization Server
    participant API as Banking Resource Server
    U->>C: Start login
    C->>AS: Authorization Code + PKCE (state, nonce if needed)
    AS->>U: Authenticate with first factor
    AS->>U: Perform MFA per policy
    U-->>AS: Complete MFA challenge
    AS->>AS: Record method context and auth_time
    AS-->>C: Authorization code
    C->>AS: Exchange code with code_verifier
    AS-->>C: Access token + ID token (+ refresh token if issued)
    C->>C: Validate ID token per OIDC
    C->>API: Bearer access token
    API->>API: Validate token, audience, scope, and assurance policy
    API-->>C: Authorize or deny result
~~~

Notable steps:

1. The AS/OP **enforces and evaluates MFA** according to its authentication methods and policy; the client must never arbitrarily self-assert that the user satisfied MFA.
2. In OIDC, the client receives an **ID token intended for itself** and validates ID token conditions (issuer, audience, signature, timestamps, nonce/azp when applicable).
3. The API receives an **access token intended for the API** and verifies independently: issuer, audience, signature if JWT or introspection if opaque, expiration, scope, and permissions.
4. If the API needs assurance information, the AS must supply **verified information with clearly defined semantics to the Resource Server**; never forward the raw ID token to the API and treat it as an access token.

### 6.1. How to convey assurance information to the API?

Several valid patterns exist, depending on architecture:

| Pattern | How the Resource Server receives the info | Trust conditions |
|---|---|---|
| **JWT access token with assurance claims** | AS embeds agreed claims into the access JWT | API validates signature, issuer, audience, and token profile before reading claims |
| **Opaque access token + introspection** | AS returns assurance info via the introspection endpoint | API authenticates the right AS, uses a secure channel, checks `active` and metadata semantics |
| **Trusted gateway / session service** | Upstream verifying component forwards context downstream | Internal connection is authenticated; external client headers cannot spoof it; service still checks business permissions |

Example **access token payload** agreed upon between AS and API:

~~~json
{
  "iss": "https://login.example.com",
  "sub": "user-742",
  "aud": ["banking-api"],
  "scope": "accounts:read transfer:create",
  "client_id": "bank-web",
  "iat": 1893452500,
  "exp": 1893453100,
  "auth_time": 1893452400,
  "acr": "urn:example:authn:strong",
  "amr": ["pwd", "otp"]
}
~~~

This is an **example of a system claim contract**; it does not mean every OAuth JWT access token necessarily contains `acr`, `amr`, and `auth_time`. Nor does knowing an access token is a JWT make it safe to expose to JavaScript or untrusted clients.

If an API has no trusted assurance evidence, it should treat the request as **not satisfying the assurance requirement**, rather than guessing from `iat`, `scope`, or the fact that MFA is enabled on the account.

## 7. Step-Up Authentication: Requiring Stronger Auth When Needed

Not every action needs the same authentication level. For example:

- Viewing a transaction list: valid access token, appropriate read scope.
- Transferring a large sum: requires a strong authentication class and **recent authentication event**, in addition to transfer scope and source-account permissions.
- Changing MFA methods, resetting passwords, or exporting API keys: requires additional verification policy, potentially re-authentication with a phishing-resistant method.
- Logging in from a high-risk context: requires stricter conditions per risk evaluation.

**Step-up** is the process of requesting additional or fresh authentication to meet a specific action's policy.

### 7.1. Step-up flow for a money transfer operation

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant C as Client
    participant API as Transfer API
    participant AS as Authorization Server / OP
    C->>API: POST /transfers + current access token
    API->>API: Check token and permissions; assurance insufficient
    API-->>C: 401: insufficient_user_authentication (require ACR/freshness)
    C->>AS: Initiate authorization request with suitable acr_values/max_age
    AS->>U: Additional authentication or re-auth per policy
    U-->>AS: Complete challenge
    AS-->>C: Authorization code via redirect
    C->>AS: Exchange code (PKCE, client auth if required)
    AS-->>C: New access token with matching assurance context
    C->>API: Retry POST /transfers with new token
    API->>API: Validate token, assurance, scope, ownership, and transaction
    API-->>C: Succeed or deny per policy
~~~

Per **RFC 9470** (OAuth 2.0 Step Up Authentication Challenge Protocol), a Resource Server may use HTTP `401` with a `WWW-Authenticate` Bearer challenge to state that user authentication is insufficient. Illustrative example:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="insufficient_user_authentication", acr_values="urn:example:authn:strong", max_age="300"
Cache-Control: no-store
~~~

The client can then request authentication at the AS/OP via the authorization endpoint:

~~~http
GET /authorize?
  response_type=code&
  client_id=bank-web&
  redirect_uri=https%3A%2F%2Fbank.example.com%2Fcallback&
  scope=openid%20transfer%3Acreate&
  state=opaque-state&
  code_challenge=encoded-challenge&
  code_challenge_method=S256&
  acr_values=urn%3Aexample%3Aauthn%3Astrong&
  max_age=300
~~~

This is an **illustrative snippet wrapped across lines for readability**, not a directly usable URL. The client must generate and validate `state`/PKCE per standard; `nonce` is required depending on flow type and OIDC policy. `acr_values` is a **request/preference for authentication context**; it does not guarantee the OP satisfied it. Both client and API must **verify the actual result** in the returned evidence. `max_age=300` expresses the authentication age limit per OIDC; the API must also check freshness using trusted data.

**Distinguishing error codes:** missing/broken tokens usually yield `401` (e.g., `invalid_token`); when step-up is needed per RFC 9470, use `401` with `insufficient_user_authentication`; if the token is valid yet lacks permission/scope, the Resource Server may return `403` with `insufficient_scope` per OAuth Bearer. Implementations must align client behavior to avoid infinite authentication loops.

### 7.2. How to check freshness

Suppose policy requires strong authentication within 5 minutes. Then:

~~~text
request_time = trusted_server_clock.now()
access = verifyAccessToken(request.bearer, trustedIssuer, audience="banking-api")

if access.invalid:
    return 401 invalid_token

if not access.hasScope("transfer:create"):
    return 403 insufficient_scope

if not trustedAssurancePolicy.meetsRequiredClass(access.acr, "strong"):
    return 401 insufficient_user_authentication

if access.auth_time is missing:
    return 401 insufficient_user_authentication

if request_time - access.auth_time > 300 seconds:
    return 401 insufficient_user_authentication

if not businessPolicy.canTransfer(access.subject, request.sourceAccount):
    return 403 forbidden

if not riskPolicy.allowsTransfer(request, access):
    return reject_or_additional_verification

return executeTransferIdempotently(request)
~~~

This is **pseudocode**, not a directly runnable security library. Production systems must also handle anomalous future `auth_time`, reasonable clock skew, transaction replay defense, limits, account status checks, and transaction-specific conditions.

**Common mistake:** a newly refreshed token has an `iat` of 5 seconds ago, while the login's `auth_time` was 8 hours ago. Comparing only `iat` leads the API to falsely conclude MFA just occurred. **The refresh token grant does not by itself prove the user just re-authenticated.** The AS must accurately reflect the authentication timestamp in the token issuance context.

### 7.3. When must assurance be bound to the transaction?

"Just passed MFA" may still be insufficient for large transfers or changing a beneficiary. A system may require the user to review and confirm the **destination, amount, or specific action**, binding confirmation evidence to that exact transaction. This is **transaction authorization/confirmation**, which does not automatically arise from a general session `acr` claim.

If a transaction is retried after step-up, the API must prevent duplicate execution. Use idempotency keys, single-use transaction states, and signed/confirmed data checks where architecture requires. Never treat an access token's `jti` as a deduplication key for individual transfer orders.

## 8. Tokens Can Still Be Stolen After MFA

MFA makes **unauthorized login** harder, yet issued tokens have their own lifecycle. Risk diagram:

~~~mermaid
flowchart LR
    A[User authenticates with MFA] --> B[Authorization Server issues access token]
    B --> C[Client holds access token]
    C --> D[Client sends token to API]
    C -. XSS or log leak .-> E[Attacker obtains bearer token]
    E --> F[Attacker replays token]
    F --> D
    D --> G{Token valid and sufficient permissions?}
    G -->|Yes, no sender constraint| H[Request may be accepted]
    G -->|No| I[Rejected]
~~~

This happens because a **bearer token** can essentially be used by whoever holds it. A JWT signature confirms token contents have not been altered and came from a trusted issuer; the signature **does not prove the current request sender is the person who just completed MFA**.

Complementary controls:

| Control | What risk does it reduce? | Limitations |
|---|---|---|
| **Short access token TTL** | Limits how long a leaked token remains usable | Still leaves an abuse window before `exp` |
| **Minimal audience and scope** | Limits which APIs and operations the token can invoke | Does not replace object-level permission checks |
| **Refresh token rotation** | Detects/limits reuse of stolen refresh tokens | Does not stop an access token from being used before expiry |
| **Revocation/introspection/denylist** | Can invalidate tokens or sessions early | Self-verified JWTs do not automatically know revocation; caches introduce lag |
| **DPoP or mTLS sender-constrained tokens** | Binds tokens to proof of possession of the sender's key | Requires verifying proofs/keys, limiting replay, and protecting keys per protocol |
| **Phishing-resistant MFA methods** | Reduces theft of login credentials | Does not guarantee post-login tokens/sessions will not be stolen |
| **Step-up / transaction policies** | Restricts sensitive actions from stale or weak sessions | Requires binding assurance to the specific event and evaluated context |
| **TLS, secure storage, CSP, and XSS defense** | Reduces token leaks over network/browser | Requires consistent configuration and end-to-end enforcement |

With DPoP, the client generates a cryptographic proof tied to the request; the Resource Server validates the proof signature, key binding, HTTP method/URL, timestamp, `jti`, and conditions like nonce where applicable. Merely adding `cnf` to a token without the API verifying proof-of-possession provides no real binding.

With mTLS, the Resource Server verifies the token's binding to the client certificate per the corresponding profile. Neither mechanism should be seen as an automatic result of MFA: **they address risks during token usage**, distinct from user authentication.

## 9. Designing the Assurance Lifecycle: Issuance, Refresh, Revocation, and Recovery

### 9.1. At token issuance

The Authorization Server should have a trustworthy source for:

1. Which user or client authenticated, and via which grant.
2. Actual authentication methods and accompanying evidence, plus policy mapping to an assurance class.
3. Timestamp of qualifying authentication and how long it counts as fresh.
4. Audience, granted scopes, TTL, session state, and token bindings if any.

The Resource Server must never construct assurance from client-supplied request body/headers (such as `mfa=true` or `x-auth-level: strong`).

### 9.2. At token refresh

A refresh token can live longer than an access token. When exchanging a refresh token, the AS must verify the token is valid, presented by the right client, unrevoked, and compliant with rotation/sender binding. **Never upgrade assurance solely because refresh succeeded**; only grant or preserve assurance based on policy and verified authentication events.

For instance, if an API requires "MFA within the last 5 minutes," then 30 minutes after MFA, the client must **step up** for that operation even if it just received a fresh access token from a refresh grant.

### 9.3. At revocation, logout, and account lock

- **Logout** terminates the application session or OP session via supported mechanisms; never assume every issued JWT is immediately invalidated.
- **Revoking a refresh token** stops obtaining subsequent access tokens, yet does not guarantee previously issued access tokens are rejected immediately.
- **Permission and risk state changes** (user lock, lost MFA device, privilege elevation/demotion, suspected account takeover) may require introspection, revocation lists, short TTLs, or additional state checks.
- **Changing MFA factors** must require sufficiently strong verification, security notifications, and monitoring; never let someone holding a weak session silently remove a strong factor.

### 9.4. Lost-device and account recovery workflows

An attacker may not break WebAuthn yet take over an account via the "I lost my device" flow. Thus, overall system assurance depends on **new authenticator enrollment, MFA reset, recovery codes, and user support workflows**:

- Recovery codes should be single-use, generated with sufficient randomness, stored securely, and invalidated after use.
- Registering a new key/device should require sufficiently strong verification and emit clear audit events.
- For privileged accounts or sensitive actions, perform stricter risk evaluation and consider delays/manual review when changing MFA.
- Never allow weak recovery paths to undermine strong MFA requirements at login.

## 10. Policy Example for a Banking System

Illustrative decision matrix. Labels `normal`, `strong`, and `phishing-resistant` are **internal policy labels** that must be mapped to concrete authentication events and authenticators at the AS; they are not universal standards.

| Action | Token and permissions | Required assurance | Additional conditions |
|---|---|---|---|
| `GET /accounts` | Access token with `aud=banking-api`, `accounts:read` | `normal` | View only authorized accounts |
| `POST /transfers` low amount | Access token `transfer:create` | `strong` | `auth_time` within 10 minutes, limits, account ownership check |
| `POST /transfers` high amount | Access token `transfer:create` | `phishing-resistant` | Fresh auth and transaction confirmation per policy |
| `POST /mfa/reset` | Access token for right API and scope | `phishing-resistant` or dedicated recovery flow | Risk check and factor-change protections |
| `GET /admin/audit` | Access token `audit:read` | `strong` | Admin role, tenant, and appropriate access source |

To enforce this, the API needs **AS-originated assurance context**. *Illustrative* policy config, not the syntax of a specific framework:

~~~yaml
resourceServer:
  issuer: https://login.example.com
  audience: banking-api
  acceptedTokenPurpose: access_token

assuranceMapping:
  normal:
    issuerAcrValues: ["urn:example:authn:normal"]
  strong:
    issuerAcrValues: ["urn:example:authn:strong"]
  phishingResistant:
    issuerAcrValues: ["urn:example:authn:phishing-resistant"]

routes:
  "GET /accounts":
    scope: accounts:read
    requiredAssurance: normal
  "POST /transfers":
    scope: transfer:create
    requiredAssurance: strong
    maxAuthAgeSeconds: 300
    additionalChecks: [accountOwnership, transactionRisk, idempotency]
~~~

**Warning when interpreting mappings:** Do not use string comparison to infer `phishing-resistant > strong > normal`. There must be a policy understood by both AS and API with explicit rules about relationships between authentication classes. Systems may have **incomparable classes**: for example, a phishing-resistant method that is too old still fails a "recent authentication" policy.

## 11. True/False Assessment Scenarios

Assume `banking-api` requires issuer `https://login.example.com`. The transfer endpoint requires `transfer:create`, class `strong`, and `auth_time` within 5 minutes.

| Scenario | How the API should handle it | Reason |
|---|---|---|
| JWT has valid issuer, audience, signature; has scope; `acr=strong` and `auth_time` 2 minutes ago | **May proceed to permission and transaction checks** | Meets preliminary token and assurance conditions; must still check source account permissions |
| JWT from same issuer but `aud=orders-api` | **Reject** | Token was not issued for the banking API |
| Only an ID token with `amr=["pwd","otp"]` is sent | **Reject** | ID tokens are for OIDC Clients; the API requires an access token |
| Access token has valid scope but lacks trusted assurance evidence | **Require step-up/reject** | Cannot infer MFA from scope |
| `acr=strong`, `auth_time` 2 hours ago; `iat` 30 seconds ago due to refresh | **Require step-up** | Token issuance time is not authentication time |
| `amr=["pwd","otp"]`, yet API requires phishing-resistant authentication | **Do not assume satisfied** | OTP can be phished; requires policy mapping of actual methods |
| Account has MFA enrolled, yet logged in with password only | **Do not treat as MFA satisfied** | Enrolling a factor does not prove it was used in this authentication event |
| Token valid and MFA fresh, yet lacks permission on source account | **Reject** | Authorization/ownership is a separate check |
| Access token stolen immediately after MFA | **Can be replayed if bearer token** | MFA does not bind the token to the request sender |
| DPoP-bound token yet API skips checking DPoP proof | **Broken policy enforcement** | Skipping proof verification defeats sender binding |

### Exercise 1 — Factor classification

For each pair below, evaluate whether it qualifies as true MFA:

1. Password + security question "First pet's name?".
2. Password + TOTP app enrolled on an independent device.
3. Passkey login with user verification, private key inside an authenticator.
4. Tapping "Approve" when the phone receives dozens of unexpected push prompts.

**Hints:** (1) insufficient two factor categories; (2) typically satisfies two factor categories if properly implemented and enrolled; (3) can achieve multi-factor cryptographic authentication depending on mechanism and policy—verify UV; (4) risks MFA fatigue and accidental approval, so tapping cannot be treated as trustworthy assurance in all contexts.

### Exercise 2 — Designing negative tests

Write test cases for the money transfer API:

- Wrong signature, wrong issuer, wrong audience, expired, wrong token purpose.
- Has scope yet lacks permission on source account.
- Missing `acr`, unrecognized `acr`, missing/stale `auth_time`.
- Newly refreshed access token without re-performing MFA.
- Expired/revoked session; freshly leaked token; transfer request retried after step-up.
- Replacing MFA factor via weak recovery workflow.

For each case, distinguish **token invalid**, **insufficient scope**, **insufficient user authentication**, and **business authorization denied**, then check whether the client handles the response properly.

## 12. Secure Implementation Checklist

- [ ] Identified token issuer and where MFA is enforced; never trust client-supplied MFA flags.
- [ ] Policy covers authenticator selection, phishing resistance, UV requirements, and account recovery cases.
- [ ] Precisely defined `acr`/`amr` values, `auth_time` units and source, and mappings between issuer and API.
- [ ] API validates access tokens for `iss`, `aud`, `exp`, signature/JWKS or introspection, status, and token type.
- [ ] Never substitute ID tokens for access tokens; never confuse refreshed token `iat` with MFA time.
- [ ] Rules exist for step-up on sensitive operations, authentication freshness, and redirect-loop prevention.
- [ ] Scope, role, tenant, resource ownership, and risk checks still run after assurance passes.
- [ ] Tokens are stored and transmitted securely; defended against XSS, log leaks, phishing, and token replay.
- [ ] Refresh token rotation/sender binding, TTL, revocation, and logout mechanisms are designed according to risk.
- [ ] Tested missing/invalid tokens, missing/stale assurance, weak recovery, and replayed tokens.
- [ ] Authentication/step-up event logs suffice for investigation without logging passwords, OTPs, access/refresh tokens, or sensitive data.

**Remember:** MFA increases confidence in the **authentication event**; token assurance helps the API judge **whether issuer-confirmed evidence remains appropriate for the current request**. An access token must still be checked for issuer, audience, expiration, scope, and permissions; for sensitive actions, the API needs appropriate assurance and freshness. **Strong MFA does not automatically make a bearer token immune to theft or replay.**

### Standards for Deeper Reading

- **OpenID Connect Core 1.0** — `acr`, `amr`, `auth_time`, `max_age`, and ID token verification.
- **RFC 8176** — Authentication Method Reference Values (`amr`).
- **RFC 9470** — OAuth 2.0 Step Up Authentication Challenge Protocol.
- **RFC 6749** — The OAuth 2.0 Authorization Framework.
- **RFC 6750** — OAuth 2.0 Bearer Token Usage.
- **RFC 9068** — JWT Profile for OAuth 2.0 Access Tokens.
- **RFC 7662** — OAuth 2.0 Token Introspection.
- **RFC 9449** — OAuth 2.0 Demonstrating Proof of Possession (DPoP).
- **RFC 9700** — Best Current Practice for OAuth 2.0 Security.
- **NIST SP 800-63B** — Digital Identity Guidelines: Authentication and Authenticator Management.
- **W3C Web Authentication (WebAuthn)** — public-key credential authentication, origin binding, user presence, and user verification.
