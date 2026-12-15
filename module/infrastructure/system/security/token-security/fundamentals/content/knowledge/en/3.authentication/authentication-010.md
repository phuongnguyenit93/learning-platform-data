# Step-Up Authentication

A user logging in successfully **does not mean every subsequent operation is allowed with the same authentication assurance level**. Viewing transaction history may require only a valid login session, whereas changing a payout bank account, deleting an API key, or bulk-exporting personal data may demand that the user **re-authenticate close to the time of the operation** and/or use a **stronger authentication method**. Raising authentication requirements dynamically based on context is called **step-up authentication**.

In the token security module, step-up is the link connecting **risk policy**, **user authentication**, **OAuth 2.0/OpenID Connect (OIDC)**, and **token validation at resource servers/APIs**. You must understand who demands the elevated authentication, what the identity system actually verified, and what evidence lets the API trust that the requirement was satisfied.

## 1. What Is Step-Up Authentication?

**Step-up authentication** is a process requiring a **user authentication event** that meets higher or fresher conditions than the current evidence before permitting a sensitive operation. Conditions may be:

1. **Authentication strength/context:** for example, policy requires the user to authenticate in a phishing-resistant context, whereas the current session relies only on a password.
2. **Authentication recency (freshness):** for example, the user logged in with a passkey, yet the most recent active authentication was hours ago; the sensitive operation demands authentication within 5 minutes.
3. **Combined:** for example, a high-value transfer requires both an organization-approved method **and** a fresh authentication within 5 minutes.

Step-up usually **does not replace the initial login**. Users can keep their regular session for low-sensitivity reads, while having to pass an additional check before performing a high-risk action.

### 1.1. Running example: changing a payout bank account

Suppose user Linh logs in at 08:00 with password + OTP and browses the app:

- At 10:00, Linh views the transaction list: the app checks the access token, scope, and account permissions. If valid, the action is allowed.
- At 10:05, Linh changes the payout bank account: the API requires an authentication context with suitable assurance and active authentication **within 300 seconds**.
- The client redirects Linh to the identity system to perform the requested authentication step; the system issues a new token carrying/referencing details about the just-completed authentication event.
- The API checks the **new token**, authentication level, authentication timestamp, and account-modification permissions; only when all conditions pass does it persist the change.

Key point: **merely displaying an OTP input screen does not prove the API must allow the action**. The API must receive and verify **trustworthy evidence from the authenticating party**, bound to the user, client, token, and exact policy.

### 1.2. Comparing closely related concepts

| Concept | Goal | Is it always step-up? |
| --- | --- | --- |
| **Login / user authentication** | Identify who is logging in | No; this may be the initial authentication level |
| **Reauthentication** | Require the user to actively authenticate again | Possibly: commonly used when **freshness** is needed |
| **Multi-factor authentication (MFA)** | Combine independent authentication factors per policy | Possibly: serves as step-up if raising assurance over prior evidence |
| **Step-up authentication** | Meet higher/fresher requirements for a specific action | Can be achieved via MFA, passkey, reauth, or policy-accepted mechanisms |
| **Authorization** | Decide if the user may operate on a resource | No; must still be checked separately after step-up |
| **Consent** | User approves sharing permissions/data in a given context | No; granting permissions does not prove recent strong authentication |
| **Transaction confirmation** | Confirm intent for the exact transaction and parameters | Can complement step-up, yet step-up does not bind itself to transaction contents |

For example: a user who logged in with a strong passkey 30 seconds ago may **not need extra MFA** if current evidence satisfies every condition. Conversely, re-entering a password satisfies "fresh authentication" yet **still fails** a "phishing-resistant" requirement if policy demands a stronger method.

## 2. Deciding When Step-Up Is Required

Do not impose the same heavy MFA friction on every request. Systems select policy based on **action sensitivity**, **asset value**, **risk context**, and **current assurance level**.

| Action | Risks to consider | Illustrative policy example |
| --- | --- | --- |
| Reading a public info page | Low | No login needed |
| Viewing one's own orders | Medium | Valid session/access token, order ownership |
| Changing login email or recovery method | High | Recent re-authentication; elevate level if needed |
| Creating/exporting API keys, changing admin roles | High | Strong and fresh authentication; verify admin privileges |
| High-value fund transfer | Very high | Strong, fresh authentication; confirm transaction parameters and fraud controls |
| Bulk exporting sensitive data | High | Step-up and limit export scope |

These are **design examples**, not default thresholds from a standard. Organizations must define policies for their domain; values such as "5 minutes," "AAL2," or "passkey required" are meaningful only when defined consistently across the identity provider, client, and API.

Beyond operation type, systems may evaluate new devices, anomalous IP shifts, session hijacking indicators, unusual geolocation, or automated behavior. These signals **must not turn into identity proof on their own**; they inform whether to demand step-up, block, or investigate further. Severe incidents should **deny the operation** rather than merely asking for another OTP.

## 3. Who Does What in the OAuth 2.0/OIDC Model?

An architecture separates four roles clearly:

- **End user:** person who must prove identity when prompted.
- **Client:** website, BFF, SPA, or mobile app receiving challenges and guiding the user through the authentication flow.
- **Authorization Server/OpenID Provider (AS/OP):** party that actually authenticates the user per policy, then issues or updates authentication evidence/tokens.
- **Resource Server (RS/API):** resource owner evaluating operation risk and checking whether the access token satisfies required strength/freshness.

~~~mermaid
flowchart LR
    U["User"] -->|"Perform sensitive action"| C["Client / BFF"]
    C -->|"Current access token"| RS["Resource Server / API"]
    RS -->|"Require ACR and/or freshness"| C
    C -->|"Authorization request + acr_values/max_age"| OP["Authorization Server / OP"]
    OP -->|"Prompt user for suitable auth"| U
    U -->|"Actively authenticate"| OP
    OP -->|"New token with auth evidence"| C
    C -->|"Retry with suitable access token"| RS
    RS -->|"Check policy + permissions"| RS
~~~

**The API has the right to set requirements for its resources**, yet typically **does not verify user MFA factors directly**. The OP is responsible for running the authentication ceremony and producing trustworthy assertions about the outcome. The API must **verify** that information before deciding authorization; the client merely transports requests and credentials.

Step-up **is not client authentication**. A backend proving `client_id` and `client_secret` at the token endpoint only tells the AS which client is calling; it **does not prove the user just completed MFA**. Likewise, an OAuth client using PKCE protects the authorization code, yet **PKCE does not alter the user's login assurance level**.

## 4. Authentication Evidence: `acr`, `amr`, and `auth_time`

The fields below appear in OIDC and can be included in **JWT access tokens** or **introspection metadata** per the profile/agreement between AS and RS.

| Field | Meaning | How is it used in step-up? |
| --- | --- | --- |
| **`acr`** (Authentication Context Class Reference) | Identifies the authentication event's context/assurance class | API compares against policy-approved values/groups |
| **`amr`** (Authentication Methods References) | List of methods used, such as password, OTP, hardware method… per issuer definition | Supporting data or granular policy; never infer assurance level solely from one string |
| **`auth_time`** | Timestamp when the user **was authenticated**, usually Unix time (UTC seconds) | Compare with current time to check freshness |
| **`iat`** | Timestamp when **the token was issued** | Used in token validation/lifecycle; **never substitutes for `auth_time`** |
| **`exp`** | Timestamp when the token **expires** | Used to validate token lifetime; **does not prove the user just authenticated** |
| **`scope`** | Permission scopes granted to the token | Needed for authorization, yet **does not imply step-up occurred** |
| **`aud`** | Valid token recipient | Prevents presenting another API's token to this API |

### 4.1. Separating strength and freshness

These two quantities are often independent:

~~~text
Token A:
  acr       = urn:example:acr:phishing-resistant
  auth_time = 08:00

Token B:
  acr       = urn:example:acr:password
  auth_time = 10:02

Operation at 10:05 requires:
  acr in {urn:example:acr:phishing-resistant}
  auth_time within 300 seconds

=> Token A: right strength, but authentication too old.
=> Token B: fresh enough, but wrong authentication context.
=> Neither satisfies policy yet.
~~~

The `urn:example:acr:...` values here are **purely illustrative names**. `acr` has no universal numeric scale for every system to compare "greater than" or "less than." The AS and RS must agree precisely on **which value represents which context, and which is permitted for which operation**.

### 4.2. `auth_time` is not `iat`

The user actively logs in at 08:00, then the client uses a refresh token to request a new access token at 10:00:

~~~json
{
  "auth_time": 1795395600,
  "iat": 1795402800,
  "exp": 1795403700
}
~~~

In this illustrative example, `iat - auth_time = 7200` seconds: a newly issued token **does not mean the user just re-authenticated**. If the API requires authentication no older than 300 seconds, that token **fails**, even with `exp` far in the future.

Timestamps in the example only simulate relationships and are not meant to reflect current wall-clock time. In implementation, compare Unix time values from trusted sources, check token expiration, and bound clock skew tolerance reasonably.

### 4.3. `amr` does not automatically prove MFA meets desired standards

If a token carries `amr: ["pwd", "otp"]`, that generally suggests a password and an OTP factor were used. However, real assurance depends on factor enrollment, phishing resistance, OTP theft resistance, account recovery, key management, and OP policy. The API **should not blindly map every `pwd` + `otp` combination to a fixed ACR** without a clear contract/definition from the OP.

For high-sensitivity tasks, consider phishing-resistant methods such as appropriate WebAuthn/passkeys. Also review how accounts recover when a user loses a device; weak recovery paths can bypass step-up.

## 5. Requesting Step-Up From the OIDC Client

In OIDC, the client can ask for stronger/fresher authentication in the **authorization request**. Relevant parameters are:

- **`acr_values`**: space-separated list of desired ACR values, in priority order. The OP chooses how to satisfy them per support and policy.
- **`max_age`**: maximum allowable seconds since the most recent **active** authentication. If exceeded, the OP must attempt to re-authenticate the user per OIDC.
- **`prompt=login`**: instructs the OP to prompt for re-login. When **timestamp proof** is needed, `max_age` is more suitable because using it requires the returned ID token **to include `auth_time`**.
- **`claims`**: in compatible OIDC configs, can request the `acr` claim as an *essential claim* with specific accepted values; how the OP satisfies or errors follows the agreed profile.

Example URL-encoded authorization request (`state`, `nonce`, and PKCE values are placeholders):

~~~http
GET /authorize?response_type=code&client_id=payments-web&redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&scope=openid%20payments.write&state=<random-state>&nonce=<random-nonce>&code_challenge=<challenge>&code_challenge_method=S256&acr_values=urn%3Aexample%3Aacr%3Aphishing-resistant&max_age=300 HTTP/1.1
Host: auth.example.com
~~~

When processing the response, the client must:

1. Validate `state`, binding the authorization code to the initiating session; exchange the code using the original `code_verifier` and client authentication if a confidential client.
2. Validate the **ID token** per OIDC rules: issuer, audience (exact client), appropriate signature/algorithm, expiration, `nonce` if used, and other bindings.
3. Verify `auth_time` is present in the ID token when `max_age` was requested, along with actual freshness and `acr` per client policy where needed.
4. Obtain an **access token intended for the API** and ensure the API receives the corresponding auth info per the agreed profile. Never send the ID token instead of an access token to call resource APIs.

**Merely sending `acr_values` does not guarantee step-up succeeded.** In OIDC Core, `acr_values` is a preference request; the OP may return a context level not matching expectations depending on spec/policy. Parties protecting resources **must verify the actual outcome** and reject if unsatisfied. In RFC 9470-compliant deployments, recommended behavior is for the AS to reject the request if it cannot meet the required ACR, preventing retry loops.

## 6. API Proactively Demanding Step-Up: RFC 9470

When current authentication is insufficient, the **OAuth 2.0 Step Up Authentication Challenge Protocol (RFC 9470)** lets a resource server state its requirement clearly to the client via the `WWW-Authenticate` header.

Example where an API receives a **valid** access token that is not strong enough or not fresh enough:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="insufficient_user_authentication",
  acr_values="urn:example:acr:phishing-resistant",
  max_age="300"
Content-Type: application/json

{"error":"step_up_required"}
~~~

Meaning:

- **`401` + `insufficient_user_authentication`**: this request needs a user authentication event meeting higher/fresher conditions, even though the access token may not have expired.
- **`acr_values`**: one or more ACRs required by the API; values must be configured consistently between AS and RS.
- **`max_age`**: maximum active authentication age in seconds. `"0"` indicates immediate fresh authentication is needed.
- The client receives the challenge, initiates an **interactive authorization request with the user**, obtains a new token, and retries the API.

Clearly distinguish from other errors:

| Status | Typical response/challenge | What should the client do? |
| --- | --- | --- |
| Token missing, invalid, expired | `401` / `invalid_token` per protocol | Recover session / refresh token per policy |
| Token valid, yet **user authentication** insufficient | `401` / `insufficient_user_authentication` per RFC 9470 | Start step-up flow with `acr_values`/`max_age` |
| Token has insufficient scope | Typically `403` / `insufficient_scope` for Bearer per RFC 6750 | Request appropriate permissions if allowed; step-up alone does not grant scopes |
| Principal lacks permission on resource | Typically `403 Forbidden` | Report denial; never retry automatically to bypass authorization |
| API detects severe high risk | Per policy: deny, temporarily lock, or investigate | Do not treat MFA as a cure-all for every threat |

The `insufficient_user_authentication` code belongs to **authentication challenges**. It does not mean the access token lacks scope. RFC 9470 supports expressing scope requirements too when needed, yet systems must keep **authentication strength** separate from **granted permissions**.

### 6.1. Complete interaction flow

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant C as Client / BFF
    participant API as Payments API
    participant OP as Authorization Server / OP
    U->>C: Confirm changing payout bank account
    C->>API: POST /beneficiary + current access token
    API->>API: Validate token, scope, ownership, step-up policy
    API-->>C: 401 insufficient_user_authentication + acr_values/max_age
    C->>OP: Authorization request: state, PKCE, acr_values, max_age
    OP->>U: Require suitable method/reauth
    U-->>OP: Complete authentication
    OP-->>C: Authorization code
    C->>OP: Exchange code for tokens per OAuth/OIDC flow
    OP-->>C: New access token, ID token (if OIDC)
    C->>API: POST /beneficiary + new access token
    API->>API: Re-check token, ACR, auth_time, scope, resource, risk
    API-->>C: Accept or deny
    C-->>U: Display transaction result
~~~

In practice, the client should bind the challenge to the session and pending action to avoid acting on the wrong operation. Once the callback completes, the server must **re-verify state and transaction conditions** before execution: e.g., source account, beneficiary, amount, user permissions, and fraud signals may have changed.

### 6.2. Where does the API obtain `acr` and `auth_time`?

The API must rely on **verified evidence** from the AS. Two common approaches:

**Approach A — JWT access token per agreed profile.** The API validates signature, `iss`, `aud`, `exp`, `nbf` if present, token type, and scope, then reads `acr`/`auth_time` if the issuer embeds them in access tokens. Illustrative payload example:

~~~json
{
  "iss": "https://auth.example.com",
  "sub": "user-42",
  "aud": "https://api.example.com/payments",
  "client_id": "payments-web",
  "scope": "beneficiary.write",
  "iat": 1795402800,
  "exp": 1795403400,
  "acr": "urn:example:acr:phishing-resistant",
  "auth_time": 1795402740
}
~~~

This is **only an illustrative payload**, not a signed JWT. The `acr` value is a system-defined example. The API **must never simply decode JSON and trust claims**; it must verify the full token under trusted configuration.

**Approach B — Opaque access token + introspection (RFC 7662).** The API verifies active status and token metadata over a secure channel with the AS; RFC 9470 defines how `acr` and `auth_time` appear in the introspection response:

~~~json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": "https://api.example.com/payments",
  "sub": "user-42",
  "client_id": "payments-web",
  "scope": "beneficiary.write",
  "exp": 1795403400,
  "acr": "urn:example:acr:phishing-resistant",
  "auth_time": 1795402740
}
~~~

If the access token lacks `acr`/`auth_time` and introspection does not provide them either, the API **cannot infer** user authentication level from `iat`, client name, cookies, or email. Agree on propagating/passing attributes with the AS or choose another trusted status-checking mechanism; for sensitive operations, **never guess success**.

## 7. Enforcing Policy at the API: Java Example

Suppose the API allows `beneficiary.write` by the account owner only when the token meets both conditions:

- `acr` is in the accepted contexts list, e.g., `urn:example:acr:phishing-resistant`.
- `auth_time` is at most 300 seconds before processing time.

The following snippet **illustrates policy logic only**; `VerifiedToken` must come from a security layer that already checked signature/introspection, issuer, audience, expiry, and token type—never constructed directly from requests or unverified JSON:

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.Set;

enum Decision { ALLOW, FORBIDDEN, STEP_UP }

record VerifiedToken(
    String subject,
    Set<String> scopes,
    String acr,
    Instant authTime
) {}

final class BeneficiaryPolicy {
    private static final String REQUIRED_SCOPE = "beneficiary.write";
    private static final Set<String> ACCEPTED_ACR =
        Set.of("urn:example:acr:phishing-resistant");
    private static final Duration MAX_AUTH_AGE = Duration.ofMinutes(5);

    static Decision evaluate(
        VerifiedToken token,
        String accountOwnerId,
        Instant now
    ) {
        // Token signature/issuer/audience/expiry have already been verified
        // by authentication middleware before calling this function.
        if (!token.scopes().contains(REQUIRED_SCOPE)) {
            return Decision.FORBIDDEN;
        }
        if (!token.subject().equals(accountOwnerId)) {
            return Decision.FORBIDDEN;
        }

        if (!ACCEPTED_ACR.contains(token.acr())) {
            return Decision.STEP_UP;
        }
        Instant authTime = token.authTime();
        if (authTime == null || authTime.isAfter(now)) {
            return Decision.STEP_UP;
        }
        if (Duration.between(authTime, now).compareTo(MAX_AUTH_AGE) > 0) {
            return Decision.STEP_UP;
        }
        return Decision.ALLOW;
    }
}
~~~

If the system permits clock skew, define a small consistent bound and never arbitrarily accept future `auth_time`. At execution time, also check tenant, account status, beneficiary update rights, duplicate transaction defense, and field validity. Sensitive operations should protect **both reading and modifying** information as practically required.

Key implementation points:

1. **Validate the token before extracting the principal:** the same `acr` claim can appear in a forged token or a token from another issuer.
2. **Lock policy on the server:** clients never decide `requiresStepUp=false` and never self-assert `mfaVerified=true` to be trusted.
3. **Do not "elevate" all tokens:** when issuing a high-assurance token, constrain scope, audience, and lifetime, and protect it like a sensitive credential.
4. **Avoid infinite retries:** if the AS does not support the ACR or the user cannot satisfy it, report a clear error rather than redirecting continuously.
5. **Never skip authorization checks:** even after step-up succeeds, ownership or policy may still deny access.

## 8. Sessions, Cookies, Access Tokens, and Refresh Tokens in Step-Up

### 8.1. Application sessions do not self-elevate just from showing an MFA screen

For web apps using **server-side sessions**, the app can record re-authentication proof in the **session store**, such as `lastStrongAuthAt` and `assuranceContext`, updating only after confirming the result from the OP/IdP over a trusted channel. On each request, the server checks timestamp, user, policy, and session state.

Example session store:

~~~text
session_id       = <random-id>
user_id          = user-42
assurance_context= urn:example:acr:phishing-resistant
strong_auth_time = 10:05:00 UTC
session_expiry   = ...
~~~

**An `HttpOnly` cookie carries no automatic "authentication strength."** Cookies merely let the browser transmit a session ID or token. Storing `stepUpDone=true` in `localStorage`, an unsigned cookie, or the request body lets an attacker modify the flag to bypass the UI. **Final decisions must reside on the server**, backed by trusted evidence and proper expiration.

After elevating session privileges, consider **rotating the session ID** to mitigate session fixation, protecting cookies with `Secure`, `HttpOnly`, `SameSite`, and defending against XSS/CSRF per architecture. Session termination or logout must invalidate associated evidence/sessions per policy.

### 8.2. Old and new access tokens can coexist

Step-up may cause the AS to issue a **new access token** carrying stronger/fresher auth info. The old token may still remain valid for low-sensitivity APIs, depending on policy. Never assume the old token is immediately revoked when the user steps up.

To limit lingering "elevated" privileges, systems can issue tokens with restricted audience/scope and short lifetimes, or add API-side policies. **A 5-minute `exp` does not replace a 5-minute `auth_time` requirement**: a newly refreshed token issued today may still belong to an authentication session from hours ago.

### 8.3. Refresh tokens do not refresh the user authentication event

A client sending a refresh token to get a new access token **does not mean the user actively authenticated again**. Under RFC 9470's authentication-context propagation model, `acr` and `auth_time` describe the authentication event and do not automatically update merely because a token was refreshed.

Therefore, upon receiving `insufficient_user_authentication`, the client must not enter this loop:

~~~text
API reports step-up needed
  -> refresh access token
  -> API still reports step-up needed
  -> refresh infinitely  (WRONG)
~~~

The right approach is routing through an **authorization/user authentication flow** with appropriate `acr_values`/`max_age`, then verifying the new token and retrying in a controlled manner.

### 8.4. ID tokens and access tokens retain distinct roles

- **OIDC clients** use **ID tokens** to verify user authentication results for the application, with `aud` targeting the client; if `max_age` was sent, validate `auth_time`.
- **Resource servers** use **access tokens** targeting that API to check permissions and step-up evidence propagated per profile. Never send an ID token to an API and treat it as an access token.
- **Authorization servers** receive refresh tokens or authorization codes in the appropriate flows; refresh tokens are never used directly to call APIs.

## 9. Specific Risks and Mitigations

### 9.1. Step-up fatigue and social engineering

If an app prompts too frequently, users develop a habit of approving every MFA prompt or lose vigilance against anomalous prompts. Policies must balance risk and duration; avoid unlimited push approvals where unnecessary. For dangerous actions, phishing-resistant auth and **explicitly displaying what is being confirmed** are preferable to generic "Approve?" prompts.

### 9.2. Phishing/MFA relay and token theft

An OTP phished from a user can be relayed in real time. **Step-up with OTP does not guarantee phishing resistance.** WebAuthn/passkeys with origin binding and relying-party verification strengthen anti-spoofing when implemented correctly.

Even an access token issued after step-up may still be a **bearer token**, vulnerable to theft and replay until expiration or revocation. Enforce HTTPS, constrain token permissions/lifetimes, never log tokens, secure token storage, detect anomalies, and consider sender-constrained tokens via DPoP or mTLS where suitable.

### 9.3. Modifying transaction parameters after step-up

Suppose a user steps up to transfer 2 million VND to beneficiary A, yet the post-callback request is altered to 200 million to B. If the API only checks `acr` and `auth_time`, the authentication event does not prove the user **agreed to the new transaction details**.

To prevent unintended modifications:

- Store **transaction intent** server-side (user, recipient, amount, currency, expiry), keyed by an unpredictable ID, and re-verify on execution.
- Bind the callback flow to the initial request via `state`/nonce/PKCE; never accept transaction IDs from unauthenticated inputs.
- For high-value transactions, consider **transaction confirmation/transaction signing** explicitly binding transaction attributes, with anti-tampering and replay controls.
- Use idempotency keys, single execution for sensitive operations, and proper audit trails.

**Step-up verifies who is acting** per policy; **transaction binding** protects confirming **the exact specific action**. These two layers reinforce each other.

### 9.4. Risk detail disclosure and challenge abuse

A challenge may reveal the ACR required for a resource, indirectly exposing account or endpoint sensitivity. APIs should limit returned details when callers are not fully authenticated and avoid exposing sensitive user classifications. Challenge recipients must also validate issuers, cap retries, and stop malicious parties from forcing continuous auth prompts.

### 9.5. Weak recovery paths and compromised sessions

Step-up can be bypassed if an attacker simply selects "lost authentication device" and walks through a weak recovery flow, or already holds a compromised OP session plus a way around prompts. Design account recovery with commensurate assurance, audit factor enrollments/changes, lock suspicious sessions/tokens, and plan safe handling when users cannot meet policy.

## 10. Operational Observability and Testing

Record security events **without credentials**: user/client ID per data policy, action type, reason step-up was required, requested and satisfied ACR values, outcome, authentication timestamp, request/transaction ID, and normalized risk signals. Avoid logging OTPs, raw passkey assertions, access/refresh tokens, session IDs, or unnecessary identifiers.

Minimum test cases:

| Test case | Expectation |
| --- | --- |
| Valid access token, sufficient scope, qualifying ACR and `auth_time` | API proceeds to ownership/policy checks and allows |
| Sufficient scope yet ACR too low | `401 insufficient_user_authentication` with required ACR |
| Qualifying ACR yet stale `auth_time` | `401` requiring fresh auth, e.g., `max_age` |
| Newly refreshed token with stale `auth_time` | Still requires step-up |
| JWT tampered with edited `acr` or `auth_time` claims | Invalid signature, rejected |
| Access token wrong `aud`/issuer or ID token sent as access token | Rejected before evaluating step-up |
| Missing `auth_time` on freshness-requiring operation | Fail closed: require valid evidence |
| Client lacks scope or user does not own resource | Authorization denied; never treat step-up as permission escalation |
| AS returns token failing required ACR | Client/API denies; controlled termination of retries |
| User cancels step-up or MFA fails | Resource unchanged; no elevated evidence created |
| Callback with altered `state`, bad PKCE, or replayed code | Reject callback/token exchange |
| Step-up completed yet amount/beneficiary changed | Reject or demand re-confirmation per transaction policy |
| Two concurrent requests, one without step-up | Only request with valid credential/evidence executes |
| Logout/revoked session or refresh token | Attempts using old credentials handled per designed revocation mechanism |

In observability, high step-up failure rates may indicate unavailable auth factors, mismatched ACR configs between AS and API, clock drift, or refresh/redirect loops. Monitor both **protection effectiveness** and **user journey reliability**.

## 11. Common Mistakes

| Statement | Why is it wrong? |
| --- | --- |
| "MFA at login means every action is always strong enough." | Auth level may not fit the operation; `auth_time` may be too old. |
| "A token with 5 minutes left on `exp` means the user just authenticated." | `exp` reflects token expiry, not active user authentication. |
| "Fresh `iat` after refresh proves step-up." | Refresh tokens can mint new access tokens without user interaction. |
| "Just passing `prompt=login` is enough; no need to check the response." | Must validate the ID token and auth evidence; `max_age` ensures `auth_time`. |
| "The API can trust `mfaVerified=true` in the request." | Clients can fabricate values; must rely on verified evidence. |
| "Just increase scope to raise assurance." | Scope grants **permissions**; ACR/`auth_time` describe **authentication context and freshness**. |
| "OIDC ID tokens can call step-up APIs directly." | APIs require access tokens with the right audience and profile. |
| "Successful step-up means any resource can be modified." | Must still check ownership, roles, tenants, limits, and transaction intent. |
| "Step-up always stops stolen tokens." | Elevated bearer tokens can still be replayed if unprotected. |
| "Step-up and transaction confirmation are identical." | Authenticating the person and confirming exact transaction parameters are two distinct requirements. |

## 12. Pre-Deployment Design Checklist

1. **Classify actions:** which actions need login only, which need higher ACR, which need fresh reauthentication, and which must be blocked outright?
2. **Define ACRs unambiguously:** align OP, client, and API; never treat arbitrary `amr` strings as equivalent assurance levels.
3. **Define freshness:** pick risk-aligned `max_age`, check `auth_time`; establish rules for clock skew, missing claims, and expired sessions.
4. **Choose flows:** use Authorization Code + PKCE for appropriate interactive requests; add client auth for confidential clients; never substitute refresh for reauthentication.
5. **Define API challenges:** use `401 insufficient_user_authentication` with `acr_values`/`max_age` per RFC 9470 where appropriate; separate from scope/permission errors.
6. **Propagate trusted evidence:** fully verified JWT access tokens or protected opaque token introspection; never forward client ID tokens directly to APIs.
7. **Minimize abuse surface:** short-lived/narrow-audience/least-scope tokens, secure cookies/sessions, XSS/CSRF defenses, replay limits, and rate limiting.
8. **Bind sensitive actions:** re-verify user, resource, amount/recipient, idempotency, and transaction intent after callback.
9. **Design safe fallbacks:** if the OP lacks ACR support, the user cannot satisfy it, or the token lacks evidence, deny clearly instead of loosening policy.
10. **Test failure modes and operations:** unmet ACR, stale `auth_time`, wrong-audience tokens, challenge loops, concurrent requests, revoked sessions, and recovery factors.

## 13. References

- [RFC 9470 — OAuth 2.0 Step Up Authentication Challenge Protocol](https://www.rfc-editor.org/rfc/rfc9470): standard `insufficient_user_authentication` challenge, `acr_values`, `max_age`, and propagating auth info to APIs.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): `acr`, `amr`, `auth_time`, `max_age`, `acr_values`, `prompt`, ID tokens, and token verification.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile, identity info, and validation.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): checking status and metadata of opaque tokens.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): `Authorization` header, `WWW-Authenticate`, `invalid_token`, and `insufficient_scope`.

**Remember:** Step-up imposes additional conditions on **the strength and/or freshness of user authentication**; it never creates new permissions on its own. Resource servers must validate access tokens and trusted evidence such as `acr` and `auth_time` in context; authorization servers perform authentication; clients orchestrate the flow; resource permissions must still be checked separately right before executing sensitive operations.
