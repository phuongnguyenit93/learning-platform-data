# ACR and AMR

A user logged into a financial app with a password in the morning. In the afternoon, they click **Approve large transfer**. The app knows the user is logged in, yet does the current authentication session carry a **sufficient level of assurance** for this transaction? Which method did the user use, and **when** did that authentication take place?

In **OpenID Connect (OIDC)**, three pieces of information often need to be analyzed together:

- **`acr` — Authentication Context Class Reference:** the authentication context class that was satisfied, per semantics **agreed between the OpenID Provider (OP) and Relying Party (RP)**.
- **`amr` — Authentication Methods References:** the authentication methods actually used, such as password (`pwd`), OTP code (`otp`), or proof involving a hardware key (`hwk`).
- **`auth_time`:** the timestamp when End User authentication occurred, critical when the RP requires recent reauthentication.

**ACR answers "which assurance context was met?", AMR answers "which methods were used?", and `auth_time` answers "when did authentication happen?"**. Never compute ACR by counting AMR elements, never substitute the ID token's `iat` for `auth_time`, and never treat a validly signed ID token as sufficient proof of **business approval authority**.

The lesson **"ACR and AMR"** belongs to the **OpenID Connect** chapter of module **Security Token Security Fundamentals**. Its goal is mastering the OIDC/OAuth 2.0 trust model, ID tokens, step-up requests, mitigating token theft and replay, validating issuer/audience, scope, and authorization at the Resource Server. The lesson includes request/response examples, diagrams, illustrative Java code, scenarios, and negative tests.

## 1. Why are ACR and AMR needed?

"Successful login" does not establish a single assurance level sufficient for every action. For example:

| Action | Illustrative RP policy | Risk to control |
|---|---|---|
| View public page | No step-up needed | No private info |
| View own invoice | Valid session + `invoice:read` and ownership | Cross-tenant/wrong-owner access |
| Change recovery email | Sufficiently fresh session, appropriate assurance | Account takeover via recovery change |
| Approve large transfer | Trusted ACR, sufficiently fresh `auth_time`, transaction authority, and fraud checks | Financial impact |

Assurance levels and durations in the table **are illustrative examples**, not OIDC-mandated thresholds. The application must:

1. Verify identity from a **trusted OP**.
2. Verify **assurance** for sensitive actions.
3. Verify **freshness** of the authentication event.
4. Verify **authorization** for the transaction/tenant/resource.
5. Prevent **session mix-up, replay, subject switching**, and stale error state reuse.

### Distinguishing roles and token types

| Component | Role |
|---|---|
| **OpenID Provider / Authorization Server** | Authenticates users, defines ACR/AMR, issues ID/access tokens |
| **Relying Party (OIDC Client)** | Verifies ID tokens, creates sessions, evaluates assurance |
| **Resource Server** | Accepts **access tokens** for APIs, verifies audience/scope/object permissions |
| **End User** | Authenticates and completes additional interaction if requested |

**ID tokens** describe the authentication event and target the RP; **access tokens** are used at Resource Servers. An API must not accept an ID token whose `aud` points to the RP in place of an API-dedicated access token.

## 2. `acr`: Authentication Context Class Reference

Under **OpenID Connect Core**, `acr` is a **string** identifying the Authentication Context Class that the authentication process satisfied. Example OP and RP **private agreement**:

~~~text
urn:example:assurance:basic
urn:example:assurance:strong-transaction
~~~

A signed ID token might contain payload:

~~~json
{
  "iss": "https://login.example.test",
  "sub": "user:an",
  "aud": "finance-web",
  "iat": 1800000000,
  "exp": 1800000900,
  "auth_time": 1799999970,
  "acr": "urn:example:assurance:strong-transaction"
}
~~~

This is an **illustrative payload only**. Values like `urn:example:...` are not globally standardized levels: they carry meaning only when the **contract between issuer and RP** specifies the exact conditions the OP verifies to issue that claim.

### ACR is not an arbitrary score

An OP's ACR semantics may consider method strength, factor independence, phishing resistance, identity proofing level, recency, or other rules. **You cannot look at an ACR name and assert it satisfies NIST AAL2/AAL3, eIDAS, or a legal assurance standard**, unless a profile/contract genuinely defines that equivalence.

**Document explicitly** which issuers are trusted, which ACR vocabulary is accepted, what each value means, how policy changes are audited, and when reauthentication is required.

~~~text
UNSAFE:
  if acr >= "2": allowTransfer()
  if acr.contains("high"): allowTransfer()
  if issuer1.acr == issuer2.acr: assumeSameMeaning()

SAFER:
  trustedAcrs = configuredExactValuesForThisIssuerAndAction
  require verified acr is member of trustedAcrs
~~~

An RP can maintain an assurance-level mapping **configured and controlled by itself**, yet must never compare ACR strings lexicographically or assume identical rankings across different issuers.

### Is ACR mandatory?

In OIDC Core, `acr` is an **optional claim** in an ID token. It may be absent if the OP does not issue it per profile. **Missing `acr` must never imply high assurance**: for actions requiring a specific ACR, the RP must **block execution** until valid proof is present.

## 3. `amr`: Authentication Methods References

`amr` is a **JSON array of strings** describing the authentication methods actually used. **RFC 8176** maintains a registry for several AMR values; OP/RP must still agree on how specific methods are represented.

~~~json
{
  "iss": "https://login.example.test",
  "sub": "user:an",
  "aud": "finance-web",
  "iat": 1800000000,
  "exp": 1800000900,
  "auth_time": 1799999970,
  "amr": ["pwd", "otp"]
}
~~~

`pwd` indicates a password-based method; `otp` indicates a one-time password. **This array does not by itself prove the two factors are independent, that OTP resists phishing, or that the OP satisfied a specific ACR.**

### Common AMR values

| AMR | Common interpretation per registry/profile | What must not be assumed |
|---|---|---|
| `pwd` | Password-based authentication | Password is strong or uncompromised |
| `otp` | One-time password | OTP is fully independent of password or phishing-resistant |
| `sms` | Authentication using SMS | Safe from SIM swap, or high assurance |
| `mfa` | Multiple factors as defined by OP | Specific factors or RP's required ACR were met |
| `hwk` | Hardware-secured key per profile | Attestation, user verification, or all hardware policies passed |
| `swk` | Software-secured key per profile | Key is non-extractable |
| `fpt` | Fingerprint biometric | Equivalent to an independent remote factor on every system |
| `pin` | PIN-based method | Definitely backed by hardware |
| `user` | User presence test | Definitely included user verification |
| `wia` | Windows Integrated Authentication | Network/device setup meets RP policy |

**There is no universal `"passkey"` AMR string interpreted identically by every OP.** With WebAuthn/FIDO2, establish a contract covering AMR mapping, user presence, user verification, origin binding, keys/devices, and the actual ACR issued by the OP.

### AMR is not a factor-counting exercise

~~~text
amr = ["pwd", "otp"]
  -> Password and OTP indicators present.
  -> Does not automatically prove phishing-resistance standards or ACR X.

amr = ["mfa"]
  -> OP describes MFA per its own vocabulary.
  -> Does not automatically satisfy RP's assurance requirement.

amr = ["hwk", "user"]
  -> Hardware key and user presence indicators present.
  -> Does not automatically prove user verification if profile doesn't say so.
~~~

`amr` is an **optional claim** and values are **case-sensitive**. Match values per registry/profile rather than substrings; never rely on array ordering unless the OP explicitly defines order semantics. Handle missing AMR per policy, never guessing whether the user used password, OTP, or WebAuthn.

## 4. `auth_time`, `iat`, and authentication age

Many step-up bugs occur because the RP thinks "the ID token was just issued" equals "the user just reauthenticated". Those are two different things.

| Claim | Meaning | Cannot substitute for |
|---|---|---|
| `auth_time` | Time End User authentication occurred per OIDC, Unix time | Token's `iat` |
| `iat` | Time ID token was issued | Time user re-entered credentials |
| `exp` | ID token expiration per JWT/OIDC | Session lifetime or step-up timestamp |
| `acr` | Satisfied Authentication Context Class | Event timestamp |
| `amr` | Methods used | Freshness or permission level |

~~~json
{
  "iss": "https://login.example.test",
  "sub": "user:an",
  "aud": "finance-web",
  "iat": 1800003600,
  "exp": 1800004500,
  "auth_time": 1799996400,
  "acr": "urn:example:assurance:basic",
  "amr": ["pwd"]
}
~~~

The ID token in this example was issued well after the authentication event; the OP may have reused an SSO session. **Never use `iat` to conclude authentication is fresh enough**, especially with silent sign-in, token renewal, or SSO cookies.

### Illustrative freshness policy

~~~text
requiredAcr = "urn:example:assurance:strong-transaction"
maxAuthenticationAge = 300 seconds (illustrative internal policy)

ALLOW only when:
  verified OP == trusted issuer
  verified ID token aud includes finance-web
  ID token is valid, not expired
  sub matches expected active subject
  acr is exactly in allowed ACR set
  auth_time exists, is plausible, and not too far in future
  now - auth_time <= maxAuthenticationAge
  transaction-specific authorization also succeeds
~~~

**300 seconds is a training example only, not an OIDC mandate.** Real policies must specify SLAs, clock skew, and UX, without letting skew stretch assurance past its intended deadline.

### `max_age` differs from `prompt=login`

In an OIDC authentication request:

- `max_age` asks the OP to check the **age of the authentication event** in seconds. If too old, reauthentication is required before completion per standard semantics. **When `max_age` is present, the ID token must contain `auth_time`.**
- `max_age=0` is commonly used to require reauthentication.
- `prompt=login` asks the OP to prompt the user to log in again, yet **does not automatically confirm** a strong ACR was met.
- `acr_values` requests/suggests the desired context, **not a verified outcome**.

**The RP must still check the outcome inside the verified ID token.** Never rely solely on having sent `max_age=0` or `prompt=login` to allow a payment.

## 5. Requesting ACR from the OpenID Provider

The RP can pass authentication context requests when starting OIDC Authorization Code Flow.

### 5.1. `acr_values` in the authorization request

~~~http
GET /authorize?response_type=code&client_id=finance-web&redirect_uri=https%3A%2F%2Fapp.example.test%2Foidc%2Fcallback&scope=openid&state=<random-state>&nonce=<random-nonce>&code_challenge=<challenge>&code_challenge_method=S256&acr_values=urn%3Aexample%3Aassurance%3Astrong-transaction%20urn%3Aexample%3Aassurance%3Abasic HTTP/1.1
Host: login.example.test
~~~

`acr_values` is a **space-separated string of ACR values in order of preference**. The OP processes it per policy and profile; this parameter **does not guarantee the OP actually satisfied the first value**. If the app **only** accepts strong transaction assurance, never fall back to basic just because the OP returned an ID token.

### 5.2. Requesting essential ACR via `claims`

OIDC supports specifying ID token claim requirements via the `claims` parameter (JSON must be URL-encoded inside the HTTP request):

~~~json
{
  "id_token": {
    "acr": {
      "essential": true,
      "values": [
        "urn:example:assurance:strong-transaction"
      ]
    },
    "auth_time": {
      "essential": true
    }
  }
}
~~~

`essential: true` signals the RP considers this claim important for the transaction. How much the OP supports `claims`, enforces `acr`, and handles failure to satisfy must follow OIDC Core, profile, and OP contract. **Never assume the OP definitely issued the right ACR just because the RP sent the request.** The RP must inspect the returned claim and **fail closed** on sensitive actions when ACR is missing/wrong.

### 5.3. Can the RP force the OP to use a specific AMR?

`amr` is a claim **describing methods actually used**, not a universal API for any RP to dictate arbitrary authentication sequences. Some OPs offer proprietary ways to request methods or policies, yet **never invent an `amr_values` parameter and assume the OP understands it**.

If policy requires **phishing-resistant authentication**, use an **OP/RP-agreed ACR carrying explicit guarantees**, then verify the result. Requesting/reading `amr=["mfa"]` or `["otp"]` alone is insufficient to prove phishing resistance.

### 5.4. `prompt=none` when step-up is needed

`prompt=none` instructs the OP to display no interactive UI. If context/freshness is unmet, the OP may return errors like `login_required` or `interaction_required` depending on context. The RP must transition to an **interactive authorization flow** if the user proceeds, never lowering assurance requirements just to make silent login pass.

## 6. Step-up authentication: from a normal session to a sensitive transaction

**Step-up** means requiring higher assurance or reauthentication when the user performs an action carrying higher risk than usual.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant RP as Finance Web (Relying Party)
    participant OP as OpenID Provider
    participant API as Payment API
    U->>RP: Select approve transfer
    RP->>RP: Evaluate session ACR/auth_time and policy
    alt ACR or freshness unmet
        RP-->>U: Initiate step-up
        RP->>OP: /authorize with state/nonce/PKCE, acr_values, max_age
        OP->>OP: Check session and require matching authentication
        OP->>U: Show authentication prompt if needed
        U-->>OP: Complete or decline
        OP-->>RP: Callback authorization code/state
        RP->>OP: POST /token: code + verifier + client authentication
        OP-->>RP: ID token with actual acr/amr/auth_time
        RP->>RP: Check signature, iss/aud, sub, nonce, ACR, freshness
    end
    RP->>API: Call API with Payment API access token
    API->>API: Check token, scope, account/transaction permissions
    API-->>RP: Allow or deny per policy
~~~

This is a simplified OIDC Authorization Code + PKCE diagram. **Successful step-up is not permission to transfer funds**: the API must still check account ownership, limits, beneficiary, transaction status, and fraud controls; depending on threat model, **transaction-bound verification** binding confirmation to the specific amount/destination may be required.

### Bindings to protect

1. **RP transaction:** store state, nonce, PKCE verifier, expected issuer, and pending action's ACR/freshness requirements.
2. **Issuer/client:** accept callbacks and ID tokens only from trusted OPs matching client registration and redirect URI.
3. **Subject continuity:** after step-up, `sub` must match the current session's **expected subject**; user B must never elevate assurance for user A's transaction.
4. **Claim validation:** verify ID token with a trusted SDK; `acr` must be in the allowed set; `auth_time` must be fresh enough and `amr` (if checked) must match agreed semantics.
5. **Action continuity:** bind the pending transaction and re-verify permissions before executing; never allow the frontend to alter amount or beneficiary after step-up without re-checking.
6. **Errors/denial:** if OP returns lower context, user cancels, or transaction expires, **do not execute the sensitive action**. Less sensitive viewing state may remain per policy.

### Illustrative state machine

~~~mermaid
stateDiagram-v2
    [*] --> NORMAL_SESSION
    NORMAL_SESSION --> CHECK_ASSURANCE: User selects action
    CHECK_ASSURANCE --> CHECK_AUTHORIZATION: ACR/freshness met
    CHECK_ASSURANCE --> STEP_UP_REQUIRED: Missing ACR or stale auth_time
    STEP_UP_REQUIRED --> STEP_UP_PENDING: Start OIDC flow
    STEP_UP_PENDING --> CHECK_AUTHORIZATION: New claims verified and meet policy
    STEP_UP_PENDING --> DENY_ACTION: Denial, timeout, or lower context
    CHECK_AUTHORIZATION --> ALLOW_ACTION: Business permissions still valid
    CHECK_AUTHORIZATION --> DENY_ACTION: Permissions or transaction changed
    ALLOW_ACTION --> [*]
    DENY_ACTION --> [*]
~~~

This is an **application state machine**, not a mandatory OIDC state set. It prevents a common mistake: after the user reauthenticates, the app forgets to re-verify conditions for the **specific action**.

## 7. ACR, AMR, and phishing-resistance requirements

A specific AMR **does not automatically prove** a session is phishing-resistant; the same label can be implemented under different profiles across OPs.

| Described method | Illustrative AMR | What the RP must still verify |
|---|---|---|
| Password + SMS OTP | `["pwd","sms"]` | SMS is vulnerable to SIM swap/phishing; does not automatically meet strong ACR |
| Password + TOTP | `["pwd","otp"]` | OTP can be relayed via a phishing proxy |
| WebAuthn/FIDO2 with user verification | OP-dependent mapping, may include key and user-verification indicators | Needs contract on origin binding, authenticator, UV/UP, and OP policy |
| OP indicates MFA was used | `["mfa"]` | Only a method claim, does not confirm RP's needed ACR |
| SSO session reuse | AMR may reflect old event or be absent | Needs `auth_time`/freshness, never use `iat` |

Never check MFA assurance by counting AMR array elements. One factor can emit multiple AMRs, and strong methods possess properties unmeasurable by label counts.

### Concrete policy instead of "AMR has more than one element"

~~~text
POLICY EXAMPLE:

Read public report:
  authenticated session not required

Read own invoice:
  require authenticated session
  require scope invoice:read and ownership

Approve sensitive transfer:
  require verified ACR:
    urn:example:assurance:strong-transaction
  require auth_time within last 300 seconds
  require transfer authority, limits, beneficiary checks
  optionally require transaction-bound approval
~~~

Values and durations are **illustrative policies**, not a shared ACR registry. To mandate phishing resistance, the OP must genuinely enforce those criteria and the RP must hold a verifiable contract for the claim.

## 8. Verify the ID token before trusting ACR/AMR

**Never Base64URL-decode an ID token and trust its payload.** Security decisions must rely on an **already-verified ID token** processed by a suitable OIDC client library, bound to the exact authorization transaction.

~~~json
{
  "iss": "https://login.example.test",
  "sub": "user:an",
  "aud": "finance-web",
  "exp": 1800000900,
  "iat": 1800000000,
  "auth_time": 1799999970,
  "acr": "urn:example:assurance:strong-transaction",
  "amr": ["pwd", "otp"],
  "nonce": "n-transaction-123"
}
~~~

| Control | Question to answer |
|---|---|
| **Signature and algorithm** | Was the ID token signed/verified per registered OP alg, key, and trust contract? |
| **Issuer `iss`** | Does it match the transaction's issuer and trusted OP discovery/JWKS? |
| **Audience `aud` and `azp`** | Was ID token issued for this client; with multiple audiences, was authorized party checked per OIDC? |
| **`exp`/`iat`** | Is ID token unexpired, timestamps plausible, and clock skew bounded? |
| **Subject `sub`** | Does it match the subject expected by the pending session/transaction? |
| **`state`/`nonce`** | Is callback bound to transaction; is nonce verified per flow/profile? |
| **`acr`** | Present when policy needs it and in the trusted set **for that issuer**? |
| **`amr`** | If policy requires it, valid string array matching OP-agreed semantics? |
| **`auth_time`** | Present when `max_age`/policy requires; fresh enough and not anomalous? |

Claims in request queries, local storage, or frontend-set headers **cannot outrank a verified ID token**. Never accept `acr=strong` from JavaScript to authorize a payment.

### ID tokens and access tokens cannot replace each other

An ID token with `aud=finance-web` belongs to the RP, **not as a bearer access token for Payment API**. The Resource Server needs an access token with valid issuer/audience/scope, expiry, and business permissions. When an API requires assurance, architectures include:

- **Access token** carrying assurance claims per AS–RS profile; RS validates signature/introspection, claims, freshness, and audience.
- **BFF** with a verified OIDC session passing context over a trusted server-to-server channel bound to the exact request/subject; never trust assurance headers declared by internet callers.
- Resource Server returning a **step-up** error/challenge per **RFC 9470**, if AS/client/RS implement that profile.

**Never forward raw ID tokens to APIs** just as a shortcut to read `acr`; this invites token purpose/audience confusion and leaks unnecessary authentication claims.

## 9. Java 17: evaluating policy on a verified identity

The snippet below illustrates the **authorization decision step at the RP**, running **after** the OIDC library verifies the ID token's cryptography and semantics. It does **not** parse JWTs, fetch JWKS, or authenticate ID tokens itself.

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Objects;
import java.util.Set;

record VerifiedOidcIdentity(
    String issuer,
    String subject,
    Set<String> audiences,
    Instant authenticationTime,
    String acr,
    List<String> amr
) {}

record AssurancePolicy(
    String expectedIssuer,
    String expectedAudience,
    Set<String> acceptableAcrs,
    Duration maximumAuthenticationAge,
    Duration allowedClockSkew
) {}

final class AssuranceEvaluator {

    static boolean permitsSensitiveOperation(
            VerifiedOidcIdentity id,
            AssurancePolicy policy,
            String expectedSubject,
            Clock clock) {

        Objects.requireNonNull(id);
        Objects.requireNonNull(policy);
        Instant now = clock.instant();

        if (!policy.expectedIssuer().equals(id.issuer())) {
            return false;
        }
        if (id.audiences() == null ||
            !id.audiences().contains(policy.expectedAudience())) {
            return false;
        }
        if (!expectedSubject.equals(id.subject())) {
            return false;
        }
        if (id.acr() == null ||
            !policy.acceptableAcrs().contains(id.acr())) {
            return false;
        }
        if (id.authenticationTime() == null) {
            return false;
        }

        Duration age = Duration.between(
            id.authenticationTime(), now);
        if (age.compareTo(policy.allowedClockSkew().negated()) < 0) {
            // Authentication time is too far in the future.
            return false;
        }
        if (age.compareTo(policy.maximumAuthenticationAge()) > 0) {
            return false;
        }

        // AMR is supplementary info. Check it only when RP/OP
        // have an explicit policy/contract for AMR values.
        // Transaction/tenant/limit permissions are checked in a SEPARATE step.
        return true;
    }

    private AssuranceEvaluator() {}
}
~~~

**Boundaries of this example:**

- `VerifiedOidcIdentity` must be constructed **only by a trusted adapter** reading from an **OIDC-SDK-verified ID token**. Any unverified browser input or unsigned JWT decode is **ineligible** to instantiate this object.
- Code assumes policy has non-empty `expectedIssuer`, `expectedAudience`, `acceptableAcrs`, non-negative durations, and valid `expectedSubject`. **Production must validate policy configuration** before calling.
- The audience check illustrates **one piece** of ID token validation; `azp`, nonce, alg, signature, `exp`, `iat`, token substitution, and other OIDC checks must be handled by the OIDC library.
- If `auth_time` is slightly in the future within skew, the code permits it per config. Skew must have a **small, reviewed bound**.
- This method **does not replace** API authorization. Even after returning true, the transaction must still check permissions, principal, limits, beneficiary, status, and anti-fraud.

### Using the policy

~~~java
AssurancePolicy transferPolicy = new AssurancePolicy(
    "https://login.example.test",
    "finance-web",
    Set.of("urn:example:assurance:strong-transaction"),
    Duration.ofMinutes(5),
    Duration.ofSeconds(30)
);

// verifiedIdentity must come from the OIDC SDK, never self-asserted JSON.
boolean assuranceOk = AssuranceEvaluator.permitsSensitiveOperation(
    verifiedIdentity,
    transferPolicy,
    expectedSessionSubject,
    Clock.systemUTC()
);

if (!assuranceOk) {
    // Initiate step-up flow or deny action per policy.
}
~~~

Variables `verifiedIdentity` and `expectedSessionSubject` are pre-existing app data; the snippet is **not a standalone compilable and runnable Java file**.

### If you want to check AMR in policy

Do not do:

~~~java
// WRONG: an array of 2 elements does not prove MFA.
boolean mfa = verifiedIdentity.amr().size() >= 2;

// WRONG: pwd+otp does not automatically equal ACR strong-transaction.
boolean strong = verifiedIdentity.amr().contains("otp");
~~~

If the OP-RP contract requires a specific AMR set, add **conditional checks** while **never dropping ACR/freshness checks** and weighing each method's threat model.

## 10. With multiple issuers, tenants, or Identity Providers

An enterprise may allow login through two OpenID Providers. Both might return an ACR named `high`, yet not necessarily mean the **same assurance level**.

~~~text
OP A:
  issuer = https://idp-a.example.test
  acr    = high
  definition: password + TOTP per policy A

OP B:
  issuer = https://idp-b.example.test
  acr    = high
  definition: hardware-backed phishing-resistant authentication per policy B

UNSAFE:
  if acr == "high": grant sensitive access

SAFER:
  lookup policy by verified issuer + client/tenant + action
  check actual ACR value against trusted mapping for that issuer
~~~

Identical strings **do not mean identical semantics**. A multi-tenant RP must determine:

- Which tenant may use which OP, by **registered issuer**.
- Which ACR that OP truly guarantees, backed by contract/profile and change control.
- Identity mapping between OP's `sub` and internal subject; never mix identical `sub` values across two issuers.
- If a user switches OP or tenant mid-step-up, whether the app permits principal switching; default should **never transfer assurance across sessions**.
- Scope/role/resource policies always enforced by the API after identity verification.

### What does OIDC Discovery metadata help with?

Some OPs publish OIDC discovery metadata such as `issuer`, `authorization_endpoint`, `token_endpoint`, `jwks_uri`, `claims_supported`, and `acr_values_supported` when supported. However:

1. `acr_values_supported` (if present) only states what the OP **advertises it may support**, not that the current user satisfied any value.
2. `claims_supported` (if present) does not prove every flow and client will receive every claim in all scenarios.
3. Metadata must come from a **trusted issuer**; never let end-user input choose hostnames/JWKS/token endpoints.
4. The RP must still validate the **actual received ID token**, not just rely on metadata lists.

**Never use discovery metadata to skip checking signatures, issuer, audience, or PKCE.**

### ACR policies change over time

If the OP changes the definition of `urn:example:assurance:strong-transaction` without the RP knowing, policy may silently weaken. Maintain contract versioning/negotiation, trust re-evaluation, audit checks, and appropriate session expiry. Never treat an ACR string as an immutable guarantee if the provider can alter its underlying enforcement.

## 11. API needs step-up: OAuth challenge per RFC 9470

Sometimes a **Resource Server** finds that the current access token corresponds to an overly stale authentication event or insufficient assurance. **RFC 9470** extends OAuth 2.0 so Resource Servers can return a challenge requesting **step-up authentication**.

Illustrative HTTP example:

~~~http
POST /api/transfers/TX-42/approve HTTP/1.1
Host: payments.example.test
Authorization: Bearer <redacted-access-token>
Content-Type: application/json

{"decision":"approve"}
~~~

If the token is valid for the resource yet authentication context falls short of policy, the Resource Server may respond:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="insufficient_user_authentication", acr_values="urn:example:assurance:strong-transaction", max_age="300"
Cache-Control: no-store
~~~

This is an **illustrative challenge**: the Resource Server is requesting the appropriate ACR level and authentication age to proceed. The client must still restrict trusted challenge sources and validate authentication outcomes after step-up.

### After a challenge, what should the client do?

1. Verify the response came from the **intended Resource Server**, not an attacker page or untrusted proxy.
2. Check challenge requirements against RP policy and OP-supported ACRs; **never blindly obey arbitrary strings suggested by unfamiliar servers**.
3. Start OIDC Authorization Code + PKCE with matching `state`, `nonce`, and `acr_values`/`max_age`.
4. Verify the fresh ID token, `acr`, `auth_time`, and `sub` continuity.
5. Obtain a **fresh access token with the right audience/resource** so the RS can verify assurance per profile.
6. Retry the request only when **idempotency and transaction state are safe**. For fund transfers, require an idempotency key or check whether the request already ran rather than blindly re-sending.

### Why not just add `acr` to a request header?

~~~http
X-Authentication-Level: high
~~~

If any browser/client can set that header itself, it **is not proof**. The RS must verify assurance from a trusted source, typically claims in a verified/introspected access token or a server-to-server session assertion bound to principal and issuer.

### `401` for assurance differs from `403` for missing permissions

| Situation | Handling |
|---|---|
| Access token invalid/expired | `401` per OAuth Bearer challenge; may need fresh token |
| Valid token yet insufficient authentication context | `insufficient_user_authentication` per RFC 9470 if implemented; request step-up |
| Valid token lacking `transfer:approve` scope | Authorization/scope denial, e.g., `403 insufficient_scope`; step-up does not create scopes |
| Token has scope yet user is unauthorized for account | `403`/`404` per data policy; stronger authentication does not grant ownership |
| User declines or OP cannot satisfy ACR | Do not execute action; never fall back to a weaker level |

**Challenges must be designed system-wide:** not every OAuth/OIDC server supports RFC 9470 or propagates ACR into access tokens. Without that profile, the RP/BFF and API need a separate trust contract or enforcement at a protected application layer.

## 12. Sessions, caching, and refresh tokens: assurance can grow "stale"

A common mistake is caching `acr=strong` from one step-up and **keeping the "strong=true" flag indefinitely**. This is a state-lifecycle bug.

### Example timeline

~~~text
09:00  User authenticates with password; acr=basic, auth_time=09:00.
09:20  User performs MFA/step-up; acr=strong, auth_time=09:20.
09:22  RP allows a sensitive operation (meets 5-minute policy).
10:15  SSO session and refresh token may still exist.
10:15  RP receives new ID token with iat=10:15.

Must NOT infer:
  fresh iat -> user re-did step-up at 10:15.

Must check:
  What is the actual auth_time?
  Which event did the OP issue acr for?
  How long does RP policy allow a high-assurance session to live?
~~~

**Refresh token rotation does not refresh the authentication event's freshness.** Rotation defends against copied/replayed refresh tokens, yet does not change when the user authenticated. If an OP issues a new ID token via a refresh token, the RP must still evaluate `auth_time`/ACR per current OIDC/profile semantics.

### How should session assurance be cached?

An RP can store:

~~~text
SessionAssurance {
  issuer = verified OP
  subject = verified subject
  acr = verified ACR at authentication event
  amr = verified AMR if supplied
  authTime = verified authentication timestamp
  assuranceExpiresAt = local policy deadline
  transaction = optional step-up request binding
}
~~~

This is an **application model**, not a mandatory OIDC session schema. You must:

- Bind the cache to the **exact session, issuer, and subject**.
- Never let the browser set `assuranceExpiresAt` or modify `acr`.
- Compute assurance expiry independently of access token `exp`, refresh token lifetime, and cookie lifetime.
- Invalidate or re-evaluate on user logout, account switch, session revocation, OP trust changes, or stricter step-up policy.
- Never share an assurance flag across tenants, browsers, devices, or clients outside the same trust context.

### Does step-up require minting a new access token?

**Depends on AS/RS model and profile.** An RP reauthenticating to get a high-ACR ID token does not update old access tokens with fresh assurance. If an API enforces step-up using access token claims, the client needs a **new access token carrying the updated context** (or a valid token exchange/claims per design). Never keep an old JWT access token and tack on a local "MFA done" header to bypass the RS.

## 13. Mistakes that easily create vulnerabilities

| Mistake | Consequence | Mitigation |
|---|---|---|
| Trusting `acr` from frontend-sent query/body | Attacker self-declares high context | Use only verified claims from trusted OP/AS |
| Reading JWT payload without signature check | Forged token alters `acr/amr/sub` | OIDC SDK verifies JWS/issuer/audience/time/nonce |
| Comparing `acr >= "2"` | Strings have no universal ordering | Per-issuer exact allowlist/policy mapping |
| Treating `["pwd","otp"]` as automatically phishing-resistant | Accepts relay-vulnerable methods | Assurance-aligned ACR contract; review OTP/WebAuthn policy |
| Counting AMR items to infer MFA | AMR is not a factor counter | Check OP semantics, prefer appropriate ACR |
| Using fresh `iat` instead of `auth_time` | Old SSO user treated as freshly authenticated | Verify `auth_time` and freshness |
| Sending `acr_values` and immediately permitting action | OP might not satisfy request | Check `acr` inside actual received ID token |
| Missing ACR defaulting to `strong` | Assurance policy bypassed | Fail closed, require step-up if appropriate |
| Treating `prompt=login` as MFA proof | Re-login does not necessarily raise ACR | Check ACR and AMR per contract |
| Sending ID token to Resource Server | Wrong token purpose/audience | RS accepts appropriate access tokens |
| Step-up switches to another user | Session A elevated by B's authentication | Check `iss`+`sub` continuity |
| `mfa=true` flag without expiry | Permanent assurance elevation | Bind `auth_time` and policy deadline |
| Accepting `high` ACR from any issuer | Two OPs define it differently | Map per verified issuer/client |
| Altering amount/beneficiary after step-up | User approves wrong transaction | Transaction binding, re-check permissions and data |
| 401 step-up triggers infinite retry loop | Endless login loop or OP spam | Cap retries, inspect result, fail closed |
| Resending payment POST without idempotency | Transaction may process twice | Idempotency keys and state checks |
| Untrusted OP metadata | Token/JWKS injection or mix-up | Pin trusted issuer, validate discovery and tokens |
| Logging ID token/ACR sessions with PII | User claims leak, privacy issue | Redact tokens, minimize audits and retention |

## 14. Test matrix for ACR, AMR, and step-up

Assumptions:

~~~text
Trusted OP issuer: https://login.example.test
RP client_id: finance-web
Payment API audience: payments-api
Strong ACR: urn:example:assurance:strong-transaction
Required authentication freshness: 300 seconds (example)
Required API scope: transfer:approve
~~~

| Test case | Input/state | Expected outcome |
|---|---|---|
| **Valid ACR** | Verified ID token has strong ACR, fresh auth_time | Assurance passes; **still must** check transaction permissions |
| **Basic ACR** | RP requires strong yet token has `acr=basic` | Step-up or reject operation |
| **Missing ACR** | ID token lacks `acr` claim | Must not default to strong |
| **ACR from another issuer** | OP B returns ACR string matching OP A's name | Reject if issuer is untrusted by policy |
| **Numeric ACR** | OP returns number instead of string, violating profile | Token/claim invalid per schema |
| **Password-only AMR** | `["pwd"]` | Never infer MFA/strong from password |
| **Password+OTP AMR** | `["pwd","otp"]` | Describes methods only, never infers phishing resistance |
| **Single-element mfa AMR** | `["mfa"]` | Accept only per OP contract, never replace ACR |
| **Missing AMR** | ID token lacks AMR | Policy never relies on absent AMR; reject if required |
| **Malformed AMR type** | `"pwd,otp"` instead of JSON array | Reject/do not treat as method proof |
| **Wrong AMR casing** | `"PWD"` instead of `"pwd"` | Do not match registry value without explicit mapping |
| **Fresh `auth_time`** | 300s limit, event 2 minutes ago | Freshness passes if all other checks pass |
| **Stale `auth_time`** | Event 1 hour ago, ID token just issued | Reject step-up despite fresh `iat` |
| **Missing `auth_time`** | RP requires freshness/`max_age` | Block sensitive action |
| **Future `auth_time`** | Timestamp exceeds allowed skew | Reject |
| **`max_age=0`** | RP requests reauth, OP returns stale event | RP checks `auth_time` and rejects if unmet |
| **`prompt=login`** | OP prompts password re-entry yet ACR stays basic | Do not treat as strong |
| **Requested `acr_values`** | Asked strong, OP returns basic | RP denies action; never trust request input |
| **Essential claim** | `claims.id_token.acr.essential=true` yet claim missing | Block action; handle OP non-fulfillment |
| **Silent auth unmet** | `prompt=none` and OP returns `interaction_required` | Switch to interactive step-up if user accepts |
| **Forged ID token** | Payload `acr=strong` yet bad signature | OIDC SDK rejects before policy |
| **Wrong issuer** | `iss` is unfamiliar OP | Reject |
| **Wrong audience** | ID token `aud=other-client` | RP rejects |
| **Wrong nonce/state** | Callback belongs to another transaction | RP rejects without elevating session |
| **Subject changed** | User B completes step-up in user A's session | Refuse to elevate session A |
| **Multi-tenant** | OP A's ACR applied to tenant B under different policy | Reject or re-evaluate per tenant |
| **Access token wrong audience** | Token `aud=profile-api` sent to Payment API | RS rejects even if ID token ACR is strong |
| **Missing scope** | Sufficient assurance yet lacks `transfer:approve` | RS rejects; step-up does not create scopes |
| **Wrong account owner** | Valid scope and assurance yet account belongs to another user | RS rejects per object-level auth |
| **Step-up canceled** | User cancels/OP errors | Do not execute action, never auto-downgrade |
| **Refresh token reuse** | Receives new token yet `auth_time` stays old | Do not reset freshness on new issuance |
| **Transaction modified** | User alters beneficiary after step-up | Require transaction binding/re-check before approval |
| **401 challenge loop** | RS repeatedly returns insufficient_user_authentication | Client stops within retry bound, never loops infinitely |
| **Multiple concurrent sessions** | Two tabs/user sessions step up | Never apply one tab/subject's assurance to another |
| **ID token/claims logging** | Inspect APM, proxy, audits | Never log raw ID/access tokens or unnecessary PII |

## 15. Case exercise: transfer with SSO and TOTP

Suppose Finance Web holds An's session. The OP issues an ID token:

~~~json
{
  "iss": "https://login.example.test",
  "sub": "user:an",
  "aud": "finance-web",
  "iat": 1800003600,
  "exp": 1800004500,
  "auth_time": 1799996400,
  "acr": "urn:example:assurance:basic",
  "amr": ["pwd"]
}
~~~

The app requires approving transfer `TX-42` only with `urn:example:assurance:strong-transaction`, authentication within the last 5 minutes, `transfer:approve` permission, and matching limits. The user already opened the page via SSO earlier.

**Question 1. Does the newly issued ID token prove "just authenticated"?**

**No.** `iat` is token issuance time. Here `auth_time` is much older; the RP must evaluate freshness from `auth_time`.

**Question 2. Once the RP sends `acr_values=urn:example:assurance:strong-transaction`, does the user have approval rights?**

**Not yet.** That is a request, not an outcome. The RP must verify the new ID token, matching issuer/audience/subject, ACR, and `auth_time`.

**Question 3. After step-up, OP returns `amr=["pwd","otp"]` while `acr` stays basic. Should it be allowed?**

**No** per the exercise policy. The RP requires strong ACR, so it must not self-promote just because AMR includes OTP. The OP must satisfy the agreed ACR value.

**Question 4. What if OP returns strong ACR and fresh auth_time, yet `sub=user:binh` instead of `user:an`?**

The RP must refuse using Binh's step-up to approve a transaction in An's session. Account switching must go through an explicit flow if permitted.

**Question 5. What if strong ACR passes yet An lacks approval rights on the source account?**

Payment API must still reject, because **authentication assurance is not authorization**.

**Question 6. An attacker submits a self-crafted ID token with `acr=strong` lacking a valid OP signature. Can it be used?**

No. The OIDC client SDK must reject invalid signature/issuer/audience before evaluating ACR.

**Question 7. The user holds an access token `aud=payments-api` issued prior to step-up. Can they attach `acr=strong` in an HTTP header to call the API?**

No. The API trusts claims/assurance only from an AS/RS-agreed and verified mechanism; frontend-supplied headers are untrusted. A new access token with updated context or a trusted server-to-server proof may be required.

**Question 8. The user raises the transfer amount from one million to one hundred million after step-up. May the old approval be reused?**

Not automatically. Re-verify transaction binding, limits, and permissions, and require fresh confirmation if policy dictates. Session-level step-up does not sign off on an arbitrary **amount/beneficiary**.

**Question 9. If the RP integrates a second OP and that OP also emits `acr=strong`, is it accepted?**

Only if **the issuer is trusted** and the RP has an **assurance mapping/contract** for that issuer's values. Matching strings do not prove equivalence.

## 16. Production checklist for ACR, AMR, and step-up

1. **Contractually define ACR:** which contexts does the OP guarantee, under which issuer/profile, who verifies, and how are changes governed?
2. **Accurate AMR semantics:** interpret AMR arrays per RFC 8176/OP contract; never infer ACR by counting elements?
3. **Accurate freshness:** use `auth_time` to check authentication age; never use `iat` or refresh token timestamps?
4. **Explicit OIDC requests:** send `acr_values`, `max_age`, and essential `claims` per profile when needed, never mistaking requests for satisfied outcomes?
5. **Step-up fails closed:** OP fails to return required ACR, stale auth_time, or user cancels → never execute sensitive actions?
6. **Verified ID tokens:** verify signature/alg/key, `iss`, `aud`/`azp`, `exp`, `iat`, and nonce/transaction via OIDC SDK?
7. **Preserve subject continuity:** post-step-up `sub` matches the expected session/transaction, never elevating another account's session?
8. **Issuer mapping:** multi-OP/tenant setups have per-issuer ACR allowlists; never trust `"high"` from unfamiliar issuers?
9. **Separate ID and access tokens:** Resource Server receives access token with right `aud`, type/profile, and scope; rejects ID tokens as API bearer tokens?
10. **Resource Server genuinely verifies assurance:** if API needs context, AS embeds claims in access token/introspection or uses a verified server-to-server trust boundary?
11. **Independent authorization:** roles/scopes, ownership/tenant, limits, anti-fraud, and transaction binding still checked after authentication?
12. **Do not treat AMR as phishing resistance:** operations needing phishing resistance rely on a clear assurance contract for methods and OP?
13. **Bounded cache:** ACR/`auth_time` bound to session, issuer, sub, and deadline; never keep `mfa=true` indefinitely or share across users/tenants?
14. **Separate refresh/revocation:** refresh token rotation never refreshes `auth_time`; logout/token/grant revocation enforced by AS/RS per policy?
15. **Safe challenge/retry:** if using RFC 9470, client caps step-up loops, ignores rogue headers, and enforces idempotency on POST retries?
16. **Protect claims from leakage:** never log raw ID/access tokens, nonces, or personal data; enforce TLS, session cookies, and CSP/CSRF/XSS controls?
17. **Negative testing:** missing/wrong ACR, wrong AMR type, stale auth_time, subject mismatch, issuer mix-up, wrong-audience token, insufficient scope, and modified transaction?

**Remember:** **`acr` is the assurance context attested by the OP by contract, `amr` lists authentication methods used, and `auth_time` is the authentication timestamp**. All three must come from a **verified ID token/OIDC session**, never browser-supplied input. For high-risk actions, the RP requests and validates step-up; APIs still need **access tokens with right audience/scope and independent business permissions**. **Strong authentication never replaces authorization, and a fresh ID token does not automatically prove fresh authentication.**

### Standards and references

- **OpenID Connect Core 1.0:** ID token claims `acr`, `amr`, `auth_time`; `acr_values`, `claims` parameter, `max_age`, `prompt`, nonce, and validation.
- **RFC 8176 — Authentication Method Reference Values:** registry of AMR identifiers such as `pwd`, `otp`, `mfa`, `hwk`, `user`.
- **OpenID Connect Discovery 1.0:** issuer and metadata such as `acr_values_supported`, `claims_supported` when provided by OP.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** authorization codes, client authentication, token endpoint, and grants.
- **RFC 7636 — Proof Key for Code Exchange (PKCE):** protects code exchange, does not replace multi-factor authentication.
- **RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification:** issuer identification preventing mix-up.
- **RFC 9470 — OAuth 2.0 Step Up Authentication Challenge Protocol:** `insufficient_user_authentication`, challenges with `acr_values`/`max_age` from Resource Servers.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** protecting OAuth/OIDC, redirects, replay, tokens, and refresh.
- **RFC 7519 — JSON Web Token (JWT):** `iss`, `aud`, `iat`, `exp`, `sub`, and JWT claim validation.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** token profile and validation at Resource Servers.
- **RFC 7662 — OAuth 2.0 Token Introspection:** status and context of opaque/reference access tokens.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revoking tokens/grants, distinct from authentication assurance expiring in freshness.
- **OWASP Authentication Cheat Sheet and OAuth 2.0 Cheat Sheet:** reauthentication, step-up, session security, MFA, CSRF, and token handling.
