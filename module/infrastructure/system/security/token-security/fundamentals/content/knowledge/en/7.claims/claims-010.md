# Authentication Time and Authentication Method

When an application receives an ID token after an OpenID Connect (OIDC) login flow, knowing **who the user is** is not enough for every security decision. Operations like changing a password, approving a payment, or issuing an API key may require two additional forms of proof: **how recently the user was authenticated** and **which authentication method was used**.

In the **Claims** section of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, this information is primarily expressed via `auth_time` (*authentication time*) and `amr` (*Authentication Methods References*). The `acr` (*Authentication Context Class Reference*) claim often accompanies them to indicate the authentication assurance class. This lesson analyzes the exact meaning, limitations, and validation of these claims in OAuth 2.0/OIDC, while connecting them to JWT lifecycles, opaque tokens, access tokens, refresh tokens, and the risks of stolen or replayed tokens.

**Overarching principle:** authentication time and method are only security-meaningful when issued by an authoritative source, present in a verified token/context, and evaluated alongside the application's authorization policy.

## 1. What Problem Do Authentication Time and Authentication Method Solve?

Suppose a user logs into an admin portal at 08:00 with a password. By 11:00, the browser still maintains an SSO session and the application is issued a fresh ID token. The user wants to delete the organization's API key.

The application must answer at least four independent questions:

1. **Identity:** is this the right logged-in account?
2. **Freshness:** was the most recent authentication recent enough for deleting a key?
3. **Method/assurance:** does the login evidence meet the assurance class required by policy?
4. **Authorization:** is the account permitted to delete **that specific API key belonging to that tenant**?

An ID token with a valid signature and unexpired timestamp can answer the identity question within OIDC scope, yet it **does not automatically prove** freshness, assurance level, or permission to delete keys. That is why each claim must be understood individually.

| Claim / Attribute | Question Answered | Example | Limitation |
|---|---|---|---|
| `sub` | Which subject was authenticated? | `user-123` | Does not express what the user is allowed to do |
| `auth_time` | When did the OP authenticate the user? | `1893456000` | Does not state method or access rights |
| `amr` | Which authentication methods did the OP record? | `["pwd", "otp"]` | Does not guarantee strength, freshness, or permissions |
| `acr` | Which authentication context class did the OP assert? | `urn:example:assurance:strong` | Meaning depends on definitions/contract with the OP |
| `iat` | When was the token issued? | `1893459000` | Not when the user just logged in |
| `exp` | Until when is the token valid? | `1893462600` | An unexpired token does not prove fresh authentication |
| Access token `scope` | Which API access scope was granted to the token? | `keys:delete` | Does not replace resource/tenant authorization |

In this table, `auth_time`, `amr`, and `acr` are understood in the **OIDC authentication context**, typically via an **ID token** intended for the client/Relying Party (RP). Systems may convey assurance metadata to a resource server via an **access token/introspection** under a dedicated contract, yet you must never assume every access token contains these three claims.

## 2. The `auth_time` Claim: **Authentication** Time, Not Token Issuance Time

OIDC defines `auth_time` as the time when the End-User authentication occurred. Its value is a **NumericDate**, i.e., seconds since the Unix Epoch `1970-01-01T00:00:00Z`, not milliseconds.

Example of an **illustrative** ID token payload, not a signed token:

```json
{
  "iss": "https://login.example.test",
  "sub": "user-123",
  "aud": "admin-web",
  "iat": 1893459000,
  "exp": 1893462600,
  "auth_time": 1893456000,
  "amr": ["pwd"],
  "acr": "urn:example:assurance:basic",
  "nonce": "request-bound-random-value"
}
```

Three key timestamps here:

- `auth_time = 1893456000`: the OP authenticated the user at this time.
- `iat = 1893459000`: the OP issued the ID token **3,000 seconds after authentication**.
- `exp = 1893462600`: the ID token expires 3,600 seconds after issuance.

At `now = 1893459300`, the ID token was issued only **300 seconds ago**, yet the user was authenticated **3,300 seconds ago** (55 minutes). If the application requires authentication within 5 minutes, this token **does not qualify** even though `exp` is still far away.

### 2.1. Distinguishing from `iat`, `nbf`, `exp`

| Claim | Which Lifecycle Does It Belong To? | Security Meaning |
|---|---|---|
| `auth_time` | Authentication event at the OP | Evaluates authentication freshness, when the OP commits to those semantics |
| `iat` | JWT issuance | Checks reasonable issuance time or token age policy |
| `nbf` | JWT validity | Token must not be accepted before this time |
| `exp` | JWT validity | Token must not be accepted on or after expiration |

**Never use `iat` as a stand-in for `auth_time` when the claim is missing.** An OP can mint multiple new ID tokens from an old login session. Likewise, using `exp - iat` to infer "login session duration" is wrong because that is merely the issued token's lifetime.

`auth_time` is also **not** when the user clicked the login button, when the RP session cookie was created, or when the resource server received the request. Those timestamps serve different processes.

### 2.2. Units, Format, and Clock Skew

A common bug in JavaScript/Java is confusing seconds with milliseconds:

```java
// auth_time in OIDC is Unix seconds, not milliseconds.
long authenticationTimeSeconds = 1893456000L;
Instant authenticatedAt = Instant.ofEpochSecond(authenticationTimeSeconds);

// WRONG if using ofEpochMilli(authenticationTimeSeconds).
Instant wrong = Instant.ofEpochMilli(authenticationTimeSeconds);
```

Validators should verify the value is a valid NumericDate, rejecting arbitrary strings, `null`, negative/nonsensical values per policy, and timestamps too far in the future. Distributed systems must synchronize server clocks and allow only **bounded clock skew**. Clock skew must never be used to legitimize a stale authentication session.

## 3. The `amr` Claim: Authentication Methods Recorded by the OP

`amr` (*Authentication Methods References*) is an array of strings describing the authentication methods used by the OP during the user authentication event. Several values are registered in **RFC 8176**:

| Value | General Meaning | What **Cannot** Be Inferred from the Code Alone |
|---|---|---|
| `pwd` | Password-based authentication | Whether the password is phishing-resistant, leaked, or combined with another factor |
| `otp` | One-time password usage | Whether it is TOTP, HOTP, hardware OTP, or which delivery channel was used |
| `sms` | SMS-related method | Whether SMS provides sufficient protection against SIM swap/phishing |
| `pin` | PIN usage | Whether PIN was local device unlock or a factor remotely verified by the OP |
| `hwk` | Hardware-protected cryptographic key | Whether the deployment truly meets the organization's assurance level |
| `swk` | Software-protected cryptographic key | Whether the key enjoys hardware-equivalent protection |
| `mfa` | OP confirms a multi-factor authentication flow | Whether those factors are independent, strong, phishing-resistant, or sufficiently recent |

For example, `"amr": ["pwd", "otp"]` asserts that the OP recorded password and OTP. **Do not count elements in `amr` to conclude two independent factors were used.** Values carry exact meaning only under the issuer's definition and implementation.

Method categories can change or be extended by agreement. If an RP relies on an extended AMR value like `"urn:example:method:passkey"`, the RP needs a contract with the OP on how it is issued and checked. A custom string carries no global standardized assurance level.

### 3.1. Which Methods Were Used vs. Which Methods Are Enrolled?

`amr` describes **methods the OP recorded for the authentication event**, not the list of factors registered in the user's profile.

Suppose an account has registered:

- A password.
- A TOTP app.
- A passkey.

If the user just logged in using only the passkey, you cannot conclude `amr` must include `pwd` or `otp` simply because the account owns them. Conversely, an OP may rely on prior SSO layers or combined methods per its policy. The RP must understand the OP's **reporting semantics** instead of trying to reconstruct authentication history from AMR.

### 3.2. Why `amr` Alone Does Not Prove "Strong MFA"

Assurance level depends on several properties:

1. **Factor independence:** a password plus a code derived from the same secret are not necessarily two independent factors.
2. **Phishing resistance:** an OTP entered on a fake website can be relayed; origin-bound key-based authentication methods can provide stronger protection.
3. **Enrollment/recovery quality:** strong methods can be undermined by weak account recovery workflows.
4. **Usage timing:** MFA from hours ago may not suffice for an action requiring fresh authentication.
5. **Device and session model:** the OP may rely on an existing SSO session or risk evaluation per policy.

Therefore, if you require "achieving assurance class X," check **`acr` under the OP–RP contract** alongside `auth_time`, rather than relying solely on the `amr` array. AMR can assist explanations, auditing, or organization-defined custom policies.

## 4. How Does `acr` Support Interpreting `amr`?

`acr` (*Authentication Context Class Reference*) is an identifier for an **authentication context class**. A class can specify combined requirements across methods, enrollment processes, key protection, recovery procedures, and committed assurance levels.

Organization-defined **illustrative** example:

| Claim | Illustrative Value | Explanation |
|---|---|---|
| `acr` | `urn:example:assurance:basic` | Basic authentication class defined by the organization |
| `acr` | `urn:example:assurance:strong` | Stronger authentication class per OP–RP contract |
| `amr` | `["pwd", "otp"]` | Methods recorded by the OP in the event |
| `auth_time` | `1893456000` | Authentication timestamp recorded by the OP |

**`urn:example:assurance:strong` is only an example value**, not a default OIDC assurance level. Applications must not conclude a token is "phishing-resistant" merely because `acr` contains words like `strong`, `mfa`, or `high`. You must know how the OP defines that class and which conditions it enforces.

Crucial distinction:

- `auth_time`: **when** was the user authenticated?
- `amr`: **which methods** participated?
- `acr`: **which context class** does the OP confirm the event satisfied?

A sufficiently strong `acr` with a stale `auth_time` may still require step-up. A fresh `auth_time` with an insufficient `acr` also requires step-up or denial. Neither replaces **resource authorization**.

## 5. Context Where Claims Are Issued: OIDC Differs from OAuth 2.0

**OAuth 2.0** primarily specifies authorization flows and how clients obtain permission to call resource servers. **OIDC** adds an identity authentication layer and an **ID token** intended for the client/Relying Party (RP).

```mermaid
sequenceDiagram
    actor U as User
    participant RP as Relying Party / Client
    participant OP as OpenID Provider / Authorization Server
    participant RS as Resource Server
    U->>RP: Sign in
    RP->>OP: /authorize (openid, state, nonce, PKCE, max_age, acr_values)
    OP->>U: Authenticate per policy
    U-->>OP: Complete
    OP-->>RP: Authorization code
    RP->>OP: POST /token (code, code_verifier)
    OP-->>RP: ID token (auth_time, acr, amr if issued) + access token
    RP->>RP: Verify ID token and freshness/assurance
    RP->>RS: Call API with access token of proper audience
    RS->>RS: Verify token, scope, and resource permissions
    RS-->>RP: Result
```

An **ID token** is typically a signed JWT containing `iss` (issuer), `sub` (subject), `aud` (client_id), `iat`, and `exp`. The RP validates the ID token for user authentication purposes.

An **access token** may be a JWT or an opaque token. The resource server must accept access tokens intended for **that exact API**, with appropriate issuer, audience, scope, and token bindings. **Never send an ID token to a resource server as a bearer access token**, even if the ID token carries very useful `auth_time` or `amr` data.

If an API needs freshness/MFA info, the architecture must supply **evidence from a trusted source** to the API—for instance, via:

- Assurance claims issued by the AS in an **access token intended for the RS**, under an explicit profile/contract;
- Metadata provided by the AS via **token introspection** for opaque tokens, with the RS authenticating to the introspection endpoint;
- Decisions from a trusted backend/PDP bound to the right session/subject and request per internal architecture.

Never accept `auth_time`, `amr`, or `acr` from `localStorage`, a JSON body, or a client-supplied header as authentication results.

## 6. How to Request Fresh Authentication Using `max_age`

OIDC allows the client to pass the **`max_age`** parameter in the authorization request to set an upper limit on the elapsed time since the user's authentication at the OP.

Example of an application requesting authentication **no more than 300 seconds ago**:

```http
GET /authorize?response_type=code
  &client_id=admin-web
  &redirect_uri=https%3A%2F%2Fadmin.example.test%2Foidc%2Fcallback
  &scope=openid
  &state=<random-state>
  &nonce=<random-nonce>
  &code_challenge=<pkce-challenge>
  &code_challenge_method=S256
  &max_age=300 HTTP/1.1
Host: login.example.test
```

The snippet above only illustrates parameters; actual calls must format the URL cleanly, encode values, and generate `state`, `nonce`, and `code_verifier` securely. In the authorization code flow with PKCE, the client validates `state` and supplies `code_verifier` when exchanging the code; the RP validates the ID token and `nonce` if sent.

When `max_age` is requested, the OP must include **`auth_time`** in the issued ID token so the RP can check freshness. If the OP finds the existing authentication session too old, it must re-authenticate the user per OIDC rules rather than silently treating token issuance time as authentication time.

`max_age=0` requests re-authentication, yet **does not imply mandatory MFA**: the user might only be prompted to re-enter a password if OP policy dictates that. To require a specific assurance class, specify an explicit assurance policy and verify the corresponding `acr`.

### 6.1. Does `prompt=login` Replace `max_age`?

`prompt=login` hints/requests that the OP perform a fresh login step; merely seeing a login screen **is not claim-verifiable proof** that the user authenticated within the application's required window. For actions with explicit freshness requirements, use `max_age`, verify `auth_time`, and define policy if the OP fails to satisfy it.

The RP may use `prompt` for login UX, yet **security decisions rest on verified claims and the contract with the OP**, not on UI screens the browser happened to display.

## 7. Requesting Methods or Assurance Classes via `acr_values` and `claims`

For assurance levels, the client can pass `acr_values` with a prioritized list of ACR classes:

```text
acr_values=urn:example:assurance:strong
```

This is a **client request**, not certification that the OP definitely satisfied it. The RP must inspect the actual `acr` claim in the ID token and compare it against policy, based on the class semantics agreed upon with the OP.

OIDC also permits requesting specific claims via the `claims` parameter (if supported by the OP), such as:

```json
{
  "id_token": {
    "auth_time": { "essential": true },
    "acr": {
      "essential": true,
      "values": ["urn:example:assurance:strong"]
    },
    "amr": { "essential": true }
  }
}
```

Notes:

1. The JSON above is the **content of the `claims` parameter**, which must be URL-encoded in the authorization request and depends on OP support.
2. `essential` indicates the client's need for the claim; **the RP must still validate the received claim**. If missing or failing mandatory business conditions, the RP rejects or initiates a new flow per design.
3. `acr` and `amr` are optional claims in OIDC Core. `auth_time` is required when `max_age` is used; never assume all three are always emitted on every login.
4. If the app needs a **specific method** (e.g., proving the user used an authenticator meeting a phishing-resistant policy), the `amr` vocabulary and how the OP maps `acr` must be clearly agreed upon. Merely sending `acr_values` cannot turn an unsupported OP into a high-assurance OP.

## 8. Safely Computing Freshness from `auth_time`

Policy example: **allow changing recovery email when the user authenticated no more than 5 minutes ago**, with a trusted OP.

Illustrative predicate:

```text
fresh(now, auth_time, maxAge)
  = auth_time is present and valid
    AND auth_time <= now + allowedClockSkew
    AND now - auth_time <= maxAge + allowedClockSkew
```

For sensitive systems, explicitly define whether `clock skew` may be added to the business time threshold. In all cases, reject future timestamps beyond allowed drift, never substitute `iat` for a missing value, and never take `now` from the frontend.

### 8.1. Java Example Checking Claims After ID Token Verification

The snippet is **Java-like pseudocode**, not representing a specific library API. `oidcVerifier.verifyIdToken` must be a genuine OIDC validator configured with trusted issuer, keys/JWKS, algorithms, audience, lifetime, `nonce` rules, and protocol conditions.

```java
VerifiedIdToken idToken = oidcVerifier.verifyIdToken(
    rawIdToken,
    "https://login.example.test", // Trusted OP/issuer
    "admin-web",                  // Expected client_id / audience
    expectedNonce
);

Instant now = clock.instant(); // Backend clock
Instant authenticatedAt = idToken.authTime(); // May be null
Duration maxAge = Duration.ofMinutes(5);
Duration clockSkew = Duration.ofSeconds(30);

if (authenticatedAt == null) {
    return stepUpOrDeny("Missing auth_time");
}
if (authenticatedAt.isAfter(now.plus(clockSkew))) {
    return deny("auth_time is too far in the future");
}
if (authenticatedAt.isBefore(now.minus(maxAge).minus(clockSkew))) {
    return stepUpOrDeny("Authentication is too old");
}

// If business logic mandates a strong assurance class,
// accept only the class agreed upon with the OP.
if (!"urn:example:assurance:strong".equals(idToken.acr())) {
    return stepUpOrDeny("Required authentication class not met");
}

// Still must bind to the exact subject/session and check business permissions.
if (!pendingAction.subject().equals(idToken.subject())
        || !pendingAction.matchesCurrentSession()) {
    return deny("Subject or pending session mismatch");
}
if (!authorization.canChangeRecoveryEmail(
        idToken.subject(), pendingAction.accountId())) {
    return forbidden();
}
return changeRecoveryEmail(pendingAction);
```

**Crucial requirement:** `auth_time` only answers *how recent*, `acr` answers *what level*, and `authorization` answers *whether permission exists to make this change*. All three must pass.

In production deployments, bind pending operations to a **transaction ID/challenge**, verify business details have not changed, and prevent reusing step-up evidence for unrelated new actions outside policy scope.

### 8.2. When Should Freshness Be Checked?

If the RP checks freshness when rendering a form, yet the user leaves the form open for 20 minutes before clicking Save, `auth_time` may have become stale. Therefore, **re-evaluate freshness on the backend at the moment the sensitive action executes**. In asynchronous flows, define when authorization takes effect and re-check before the job actually runs.

Never let the frontend send a `recentlyAuthenticated=true` flag or `lastLogin` timestamp as evidence. Browser data can be modified, whereas server-side session flags must originate from verified OIDC results and carry bounded lifetimes.

## 9. Step-Up Authentication Combining Method and Time

**Step-up authentication** requires the user to meet fresher or stronger authentication conditions for a high-risk action, even when the current SSO session remains valid.

Suppose an admin application defines:

| Action | Login Requirement | Authorization Requirement |
|---|---|---|
| View dashboard | Valid session per policy | Has dashboard view permission |
| View invoice details | Valid session; may require basic assurance | Right tenant and invoice read permission |
| Change password | Authenticated within 5 minutes; assurance class per policy | Exact user/owner |
| Issue write-privileged API key | Authenticated within 2 minutes and strong ACR | Admin role, right tenant, policy allows |

```mermaid
flowchart TD
    A["User requests sensitive operation"] --> B{"Initial session and permissions valid?"}
    B -->|No| D["Deny"]
    B -->|Yes| C{"Sufficient auth_time and acr evidence?"}
    C -->|Yes| E["Re-verify permissions and resource data"]
    C -->|No| F["Initiate OIDC step-up: max_age + acr_values"]
    F --> G["OP authenticates per policy"]
    G --> H["RP verifies ID token and binds callback to session"]
    H --> I{"auth_time, acr, subject, nonce valid?"}
    I -->|No| D
    I -->|Yes| E
    E --> J{"Resource policy satisfied?"}
    J -->|No| D
    J -->|Yes| K["Execute operation with transaction binding"]
```

Every OIDC callback must bind to its originating request via `state`, `nonce` per flow, and session binding. Never accept user A's step-up result to elevate user B's session. Simply setting `mfa` in a client session or URL does not constitute trusted authentication.

When the OP reports it cannot satisfy the requested ACR, the application must treat it as **insufficient assurance**. Avoid infinite redirect loops; return guidance on supported authentication methods or deny the operation per policy.

## 10. Authentication Methods in Access Tokens and Resource Servers

A common mistake is seeing `amr`/`auth_time` in an ID token and **sending the ID token directly to an API**. The ID token's `aud` is the client, not the API. A resource server must only accept **access tokens** intended for it (JWT or opaque) and verify issuer, audience, scope, expiration, token type, and sender binding if applicable.

### 10.1. Passing Assurance into Access Tokens Properly

If `payments-api` needs to know authentication is sufficiently fresh and strong, the authorization server can issue a **JWT access token under an agreed contract** carrying application assurance claims:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": "payments-api",
  "client_id": "payments-web",
  "scope": "payments:approve",
  "auth_time": 1893456000,
  "acr": "urn:example:assurance:strong",
  "amr": ["pwd", "otp"],
  "iat": 1893456060,
  "exp": 1893456660
}
```

This is an **illustrative payload**, not a complete JWT. Authentication claims inside access tokens are **not guaranteed by default in every OAuth access token**; only rely on them if the issuer/RS agree on semantics. With JWT access tokens under RFC 9068, the issuer must also follow profile requirements, including header/token type.

The RS may trust claims only after verifying the issuing authority and confirming the token is meant for that exact RS. Even when `acr` and `auth_time` pass, the API must still check **scope, tenant, permissions on the specific transaction, state, and limits**. Someone strongly authenticated still has no right to approve payments for another organization.

For opaque tokens, the RS can use **introspection** at the AS to learn whether the token is active along with contracted metadata. Data freshness depends on cache TTLs and how token revocation is reflected. Never assume opaque tokens automatically carry `amr` or JWTs automatically carry `auth_time`.

### 10.2. Client Credentials Tokens

Access tokens issued via `client_credentials` typically represent a **client/service**, not a user login event. Therefore, you cannot assume `sub` is a human user ID or apply user `auth_time` rules to service tokens. If a service calls an API on behalf of a user, use a **delegation/token exchange mechanism** and a contract carrying user context in an AS-verified manner.

## 11. Security Risks When Using Authentication Claims

| Mistake | Why Is It Dangerous? | Mitigation |
|---|---|---|
| Decoding JWT to read `auth_time` or `amr` directly | Attacker can craft unsigned/modified JSON | Verify signature, keys, issuer, audience, expiration, token type before trusting |
| Treating `iat` as last login time | New tokens can be minted from an old SSO session | Rely on `auth_time`; request `max_age` when needed |
| Relying on `exp` alone to infer recent login | Token may stay valid long after authentication | Enforce explicit freshness thresholds |
| Ignoring missing `auth_time` after requesting `max_age` | Unknown whether OP satisfied freshness | Reject/restart flow if missing or invalid |
| Counting `amr` entries to conclude strong MFA | Values may not represent two independent factors | Use `acr` and agreed assurance policies |
| Treating `acr=strong` as a universal guarantee | ACR names have no global standardized strength | Clarify OP/IdP contract and enforcement procedures |
| Trusting `mfa=true` or `lastLogin` from frontend | Client fabricates privileges or timestamps | Accept data only from trusted tokens/sessions/PDPs |
| Using ID token as access token for an RS | Audience and token-purpose confusion | Separate validators and token types; validate `aud` |
| Trusting `amr` from an identity broker without knowing mapping | Broker may mis-translate upstream methods | Agree on and test mapping/assurance rules |
| Failing to bind step-up results to session/transaction | Reusing another session's/user's authentication result | Verify `state`, `nonce`, subject, and pending request |
| Logging ID tokens or putting them in URLs | Leaks identity info, login metadata, and bearer credentials | Minimize logging, mask tokens, protect transport and storage |
| Allowing sensitive actions based on stale claims | Resource permissions or state may have changed | Check live authorization at execution time |

A signed ID token is usually a **JWS**, meaning its payload is readable after Base64URL decoding; a signature **does not encrypt** content. If claims must stay confidential from unauthorized parties, design proper data protection, potentially including JWE and storage/transport policies. Avoid embedding authentication history or unnecessary personal details into client-facing tokens.

**Stolen bearer tokens** can be replayed while still valid; adding `amr` or `auth_time` does not prevent replay. Corresponding controls include HTTPS, short token lifetimes, secure storage, revocation, anomaly detection, and considering **DPoP/mTLS** to bind tokens to senders when needed. For refresh tokens, protection/rotation and reuse detection are separate lifecycle concerns that cannot be replaced by merely checking login claims.

## 12. Scenario Example: Approving a Bank Transaction

An application requires:

- User has `payments:approve` permission, belongs to the right tenant, and transaction is `PENDING`.
- Transactions above a threshold require an `acr` matching the strong authentication class agreed upon between the bank and the OP.
- Authentication must have occurred within **300 seconds** before approval.

Suppose the system verified the token and encounters the following cases:

| Scenario | `auth_time` | `acr` / `amr` | Decision |
|---|---|---|---|
| User entered password 1 minute ago | Fresh | `acr=basic`, `amr=["pwd"]` | Insufficient assurance; step-up required |
| User completed strong MFA 20 minutes ago | Too old | `acr=strong`, `amr=["pwd","otp"]` | Fresh authentication required |
| User achieved strong class 30 seconds ago | Fresh | `acr=strong` | Proceed to permission/resource checks |
| User just achieved strong class, but transaction belongs to another tenant | Fresh | `acr=strong` | Deny authorization |
| Token lacks `auth_time` when policy requires it | Missing | May have AMR | Insufficient evidence; deny/step-up |
| `auth_time` is far in the future | Invalid | Any | Reject evidence |
| `amr` shows OTP, yet OP did not emit the contracted ACR | Varies | Insufficient contracted assurance | Do not assume strong class was satisfied |

Here **authentication** and **authorization** are two distinct layers. A step-up flow may succeed while the transaction is still denied due to wrong tenant or exceeding limits.

## 13. Essential Test Suite

| Test Case | Expected Outcome |
|---|---|
| `auth_time` is exactly 300 seconds before `now`, max threshold 300s | Passes freshness if policy uses an inclusive boundary |
| `auth_time` is 301 seconds before `now`, zero clock skew or compensation | Fails freshness |
| `auth_time` supplied in milliseconds instead of seconds | Detected as invalid per policy |
| `auth_time` is a string or missing when required | Never falls back to `iat`; reject/step-up |
| `auth_time` in the future beyond clock skew limit | Reject |
| Token has fresh `iat` but stale `auth_time` | Not mistaken for a recent login |
| `max_age` sent, yet ID token omits `auth_time` | RP rejects non-compliant response |
| `acr_values` requests strong, yet ID token returns basic | RP blocks action requiring strong assurance |
| `amr=["pwd","otp"]`, yet policy requires a specific ACR class | Not treated as sufficient assurance |
| JWT without valid signature or wrong `iss`/`aud` | Rejected before reading claims for decisions |
| Client A's ID token handed to Client B | Rejected due to audience/nonce/session mismatch |
| ID token sent to resource server in place of access token | Resource server rejects |
| User A's callback attached to User B's session | Rejected due to subject/transaction mismatch |
| Form rendered while auth was fresh, submitted after threshold | Backend requires fresh proof |
| Claim contains unknown AMR or wrong type | Handled per contract; never inferred as strong assurance |
| Claims from upstream IdP mapped through a broker OP | Verified per trust policy and broker configuration |
| Authorized user data in wrong tenant despite strong auth | Still denied |

For time tests, inject a fixed `Clock` and test exact boundary cases rather than relying on wall-clock time and `sleep`. For OIDC tests, include both **validly signed test tokens** and forged/wrong-audience tokens, alongside callback `state`, `nonce`, and PKCE tests where required by the flow.

## 14. Implementation Checklist

Before relying on `auth_time` or `amr` in a critical decision:

1. **Right token type:** are you using an ID token to authenticate at the client/RP or an access token to call an RS? Are issuer/audience/type verified?
2. **Issuing source:** are JWT signature or introspection and keys/issuer trusted? Are algorithms/metadata restricted, avoiding fetching keys from token-declared URLs?
3. **Freshness:** how recent must authentication be per policy? Are `max_age` and `auth_time` verification used where required?
4. **Time units:** are NumericDates handled in seconds, clock skew bounded, and `iat` never substituted for `auth_time`?
5. **Methods:** are `amr` semantics understood per OP and RFC 8176, without counting codes to infer independent/phishing-resistant MFA?
6. **Assurance:** are `acr` classes defined with the OP and actual issued values checked if business rules require it?
7. **Step-up:** do OIDC callbacks validate `state`/`nonce`/PKCE and bind to the exact subject, session, and transaction?
8. **Authorization:** after authentication context passes, are scope, owner, tenant, state, and transaction limits checked?
9. **Storage/lifecycle:** are raw tokens kept out of logs, access/refresh/ID tokens protected per recipient, with proper TTL, revocation, and replay protection?
10. **Testing:** have missing claims, wrong types, boundaries, wrong issuer/audience, unmet ACR, and late form submissions been tested?

## Summary

**`auth_time`** tells you **when** user authentication occurred; **`amr`** tells you **which methods** the OP recorded; and **`acr`** describes the **authentication context/assurance class** under the parties' contract. These claims help enforce "sufficiently recent and sufficiently strong authentication" policies, yet **do not replace** ID token verification, access token verification, or resource authorization. To use them safely, applications must validate trusted sources, compare timestamps using a backend clock, understand OP semantics, and bind step-up decisions to the right user, session, and action.

**References:** OpenID Connect Core 1.0 (ID Token, `auth_time`, `acr`, `amr`, `max_age`, and `claims`); RFC 8176 (Authentication Method Reference Values); RFC 7519 (JSON Web Token); RFC 7636 (Proof Key for Code Exchange); RFC 8725 (JWT Best Current Practices); RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens); RFC 7662 (Token Introspection); RFC 9700 (OAuth 2.0 Security Best Current Practice); RFC 9470 (OAuth 2.0 Step Up Authentication Challenge Protocol).
