# Verifying the Freshness of Federated Authentication Results Delivered by an IdP

## 1. Opening Scenario: Fresh Token, Yet the User Authenticated This Morning

At **08:00**, employee A authenticates at the **Identity Provider (IdP)** using a password and an MFA factor. At **17:00**, A opens the Finance application via SSO. The IdP still holds a login session, so it can issue a new federated result without asking A to reauthenticate. The application sees a token issued at 17:00, with a valid signature and not yet expired.

Does the application have enough grounds to let A **change the payout bank account**?

**Not necessarily.** A token issued at 17:00 does not prove the user just authenticated at 17:00. If policy demands reauthentication **within 5 minutes before a sensitive action**, evidence from 08:00 is too stale, even though the SSO result was freshly issued.

This is the issue of **authentication freshness/recency** in identity federation. It differs from checking signatures, token expiration, and whether MFA is enrolled.

This lesson belongs to the **Authentication Sessions and Identity Federation** chapter of module `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION`, with the goal of **understanding the nature of multi-factor authentication and related factors**. The content applies to **general system security**, independent of programming languages, IdP products, or application platforms.

> **Core Principle:** A **Relying Party (RP)** application may use a federated result only if it is **trustworthy, matches the request, is currently valid, and has strong enough / fresh enough authentication for the intended action**. **A current `iat` does not mean a current `auth_time`**.

## 2. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **actual authentication time**, **token issuance time**, **token expiry**, **IdP session lifetime**, and **application session**.
2. Understand why **SSO** does not guarantee the user just entered MFA or just verified their identity.
3. Properly use **OIDC** signals such as `auth_time`, `max_age`, `acr`, `amr`, `nonce`, `iat`, and `exp`.
4. Read corresponding **SAML 2.0** signals such as `AuthnInstant`, `ForceAuthn`, `AuthnContext`, and assertion validity conditions.
5. Design **freshness checks at the RP**, instead of blindly trusting a "login succeeded" response.
6. Prevent **replay**, **login CSRF/session mix-up**, and misuse of wrong responses, tokens, or expired assertions.
7. Request **reauthentication/step-up** before sensitive tasks without equating reauthentication with re-typing a password.
8. Handle clock skew, long-lived sessions, account/role changes, and IdPs that omit required signals.
9. Build tests and logs for a federated flow requiring fresh authentication.

## 3. Five "Clocks" Easily Confused in SSO

| Timestamp | Who creates/manages it? | Which question does it answer? | What does it **not** prove? |
|---|---|---|---|
| **Authentication time (`auth_time` / `AuthnInstant`)** | IdP | When was the user actually authenticated by the IdP? | Does not itself indicate which AAL/phishing resistance the method met |
| **Token issuance time (`iat` / IssueInstant)** | Issuer | When was this federated evidence issued? | Does not mean the user reauthenticated at issuance time |
| **Token/assertion expiry (`exp` / `NotOnOrAfter`)** | Issuer | Until when is the evidence permitted for use? | Does not prove authentication is fresh enough for a transaction |
| **IdP session** | IdP | Can the IdP recognize the user when an RP redirects? | Does not ensure the IdP will re-prompt MFA for each RP |
| **RP/application session** | Each app | Does the user hold an active application session? | Does not reflect whether the IdP just logged out, locked the account, or stepped up |

From the opening scenario:

~~~text
08:00  auth_time: A completes login/MFA at IdP
17:00  iat: IdP issues a new ID token due to SSO session
17:05  exp: ID token expires
19:00  Example where RP session may still remain valid per its own policy

Action to change beneficiary at 17:01
RP policy: sufficiently strong auth within the last 5 minutes
=> Token unexpired yet auth_time is 9 hours old => FAILS.
~~~

Timestamps and thresholds in the example **merely illustrate policy**, not mandatory lifetimes from OIDC, SAML, or NIST.

**Quick rule of thumb:** `exp` answers "is the token still valid for use?"; `auth_time` answers "how recent was the actual authentication?"; `acr/amr` and trust agreements answer "at which level/method did authentication occur?"; application policy decides "is that enough for this action?"

## 4. Roles of IdP, RP, and Trusted Channels

The **IdP** authenticates users and issues federated information. The **RP** is the application consuming that result, verifying validity, and deciding whether to establish a session or permit an action.

~~~mermaid
sequenceDiagram
    participant U as User
    participant RP as Application (RP)
    participant IDP as Identity Provider (IdP)
    U->>RP: Wants to execute sensitive task
    RP->>RP: Policy: assurance level + freshness needed
    RP-->>U: Redirect to IdP, request matching auth
    U->>IDP: Perform auth/step-up when needed
    IDP-->>U: Protocol federated result
    U->>RP: Deliver result to RP
    RP->>RP: Verify protocol, freshness, assurance level
    alt All conditions met
        RP-->>U: Allow exact session/action
    else Evidence missing or unmet
        RP-->>U: Deny or request reauthentication
    end
~~~

This diagram is a **conceptual model**. OIDC may use an authorization code exchanged over a server-to-server channel; SAML may pass a response via the browser; detailed steps depend on configuration.

### Responsibility Boundaries

- **IdP** is responsible for accurately recording authentication events, assurance levels, sessions, and issuing protocol-compliant assertions/tokens.
- **RP** is responsible for verifying trusted issuer, intended audience, validity bounds, binding to the pending request, and **fresh enough authentication policy** for its task.
- **Business application** is responsible for authorization; fresh enough MFA **never grants** money transfer or role-change permissions if the user lacks authority.
- **Federation administrator** must specify meanings of `acr`/`AuthnContext` values and IdP trust levels; never guess from claim names or login UI.

## 5. Four Questions to Answer Before Using an IdP Result

Do not merge "valid token" and "fresh enough authentication" into one boolean.

| Check | Question | Failure example |
|---|---|---|
| **Authenticity – Source and integrity** | Was the result truly issued by a trusted IdP with valid signature/channel? | RP accepts a self-signed token |
| **Audience/request binding – Right target and request** | Is the result meant for this app and initiated session, not another app? | Using RP B's response at RP A |
| **Validity/replay – Active, unused** | Is the token/assertion within validity window, matching nonce/state/InResponseTo, un-replayed? | Logging in with an already-consumed assertion |
| **Freshness/assurance – Fresh enough and strong enough** | Did the actual auth fall within the allowed window, meeting method/assurance requirements? | New token but MFA from hours earlier |

**All four must PASS** before the application uses the result for a protected action. A fresh enough result with a bad signature must be rejected; a validly signed result that is too stale must likewise not bypass reauthentication policy.

## 6. OIDC: Understanding Timing and Assurance Fields

**OpenID Connect (OIDC)** adds an authentication layer atop OAuth 2.0. In OIDC flows, the **ID token** conveys claims about user authentication to the client/RP; the **access token** serves resource/API access and must not automatically be treated as identity proof just because it is a token.

| Field/input | Where it appears | Meaning and proper usage |
|---|---|---|
| `auth_time` | ID token claim | Time user actually authenticated at IdP; primary basis to verify **freshness** |
| `iat` | ID token claim | **ID token issuance** timestamp; not `auth_time` |
| `exp` | ID token claim | Token expiration timestamp; necessary check yet **insufficient** to conclude authentication recency |
| `nbf` (if present) | Token validity claim | Token must not be accepted before this timestamp per token rules |
| `max_age` | Auth request parameter | Requested maximum age of authentication; **0** means requiring reauthentication |
| `prompt=login` | Auth request parameter | Asks IdP to prompt user to reauthenticate; **does not guarantee strong MFA** |
| `acr` | Auth context claim | Auth level/context per **inter-party convention**, with no universal values |
| `amr` | Methods used claim | Reported methods; must be understood per contract and IdP evidence |
| `nonce` | RP-issued value echoed in ID token | Binds token to RP request, preventing replay/mix-up within protocol scope |
| `state` | RP-managed OAuth/OIDC parameter | Binds auth response to RP session/request and prevents CSRF; **not** an auth-age claim |
| `iss` / `aud` | ID token claims | Issuer and intended audience; must match trust configuration |
| `azp` (when applicable) | ID token claim | Authorized party; must be verified in specified circumstances |

**OIDC Core 1.0** specifies: when the RP requests `max_age`, the returned ID token must include `auth_time`. The RP must **independently verify** this timestamp against policy, rather than relying solely on having sent `max_age`.

### The Most Common Mistake: `iat` Does Not Replace `auth_time`

~~~text
Example ID token:

{
  "iss": "https://idp.example",
  "aud": "finance-app",
  "sub": "user-A",
  "iat": 1796144400,      // issued at 17:00 (illustrative)
  "exp": 1796144700,      // token expires at 17:05
  "auth_time": 1796112000 // authenticated at 08:00
}
~~~

Timestamps illustrate structure rather than serving as evidence of a real event; exact calendar dates need not be checked to grasp **relative age**.

If an application checks only `exp > now` before letting payout details change, it checked **token expiry**, yet **ignored authentication freshness**.

## 7. Designing Fresh Authentication Requests in OIDC

An RP wanting **just-performed** authentication evidence can request it through OIDC in the proper context.

### Conceptual Flow Example

~~~text
RP: User wants to change beneficiary.
Policy: requires authentication age <= 300 seconds
        and assurance level sufficient for sensitive op.

RP -> IdP:
  authorization request with state, nonce (when applicable),
  max_age=300, appropriate context/assurance request.

IdP:
  Uses existing session only if requirements are met,
  or reauthenticates/steps up per policy.

RP receives result:
  1. Verify response, ID token, issuer, audience, signature...
  2. Bind response to issued request (state/nonce, PKCE...).
  3. Extract IdP-provided auth_time and verify age.
  4. Verify acr/amr per trust contract.
  5. Allow action to proceed only if all pass.
~~~

**`max_age=300`** in the example means the RP asks the IdP not to rely on an authentication older than **300 seconds**. This is not a universal setting for every app. To require **immediate reauthentication**, the RP can use `max_age=0`, while still **verifying `auth_time` and assurance level after receiving the result**.

### `prompt=login` Does Not Replace Result Verification

`prompt=login` asks the IdP to prompt the user to reauthenticate, yet the RP must still rely on **issued and verified evidence**. A password prompt does not prove the user just used a FIDO2 key or achieved phishing resistance. If the app needs strong MFA, policy must govern **authentication context/assurance**, not merely request "show a login screen."

### `acr_values` and OIDC Claims Requests

RPs can request authentication levels/contexts via `acr_values` or `claims` depending on IdP support. However:

- `acr_values` is a **preference/context request**, not proof the IdP executed the right level.
- `acr` values require **meaning agreed by both parties**; an arbitrary string like `"strong"` is not a universal assurance standard.
- `amr` helps explain reported methods, yet you **cannot infer** an entire phishing-resistance or AAL policy from an abbreviation.
- If the IdP returns unclear evidence or falls short of RP requirements, **never silently accept a weaker level** just to preserve SSO convenience.

**Avoid forcing unnecessary reauthentication** if the IdP already has a **fresh enough and strong enough** authentication event proven reliably. The aim is controlling risk, not multiplying popups.

## 8. Formula for Freshness Check at the RP

Once the IdP result passes signature/source/request verification, the RP can compute:

\[
\mathrm{age} = \mathrm{now}_{RP} - \mathrm{auth\_time}_{IdP}.
\]

Illustrative condition for an operation:

\[
0 \leq \mathrm{age} \leq \mathrm{max\_allowed\_age},
\]

with **a policy-defined small clock-skew allowance**, rather than using absolute values that would accept anomalous timestamps.

Examples:

| Current time | `auth_time` | Max policy | Outcome |
|---|---|---|---|
| 10:04 | 10:00 | 5 minutes | **Passes freshness** (other checks still required) |
| 10:06 | 10:00 | 5 minutes | **Fails** |
| 10:04 | **10:10 in the future** | 5 minutes | **Anomalous**; never treat as "super fresh" |
| 10:04 | **Claim missing** despite `max_age` request | 5 minutes | **Missing evidence**; deny or restart proper flow |
| 10:04 | 10:03 yet `acr` fails requirement | 5 minutes | **Fresh enough, not strong enough** |

**Authentication timestamps can vary inside a step-up flow** depending on how the IdP defines them. Thus the RP must use **data and semantics agreed** with the IdP, never substituting push notification arrival time or token refresh time for `auth_time`.

### Clock Skew

- Synchronize trusted clocks across IdP, RP, and token-verifying servers.
- Accept only a **bounded skew tolerance** (*clock skew/leeway*) per policy, e.g., tens of seconds or a minute if risk permits.
- Never configure leeway so wide that it nullifies a "within 5 minutes" rule.
- Ensure the RP uses **server time**, never timestamps supplied by JavaScript/browsers.
- Distinguish clock skew from an IdP emitting `auth_time` with wrong semantics; widening skew cannot fix an inaccurate event.

## 9. Protocol Protection Before Checking Freshness

Even if `auth_time` looks pristine, it is **only trustworthy after the entire federated result is verified**.

### Core Checklist for OIDC

1. **Trusted IdP:** `iss` matches configured issuer; signing keys/algorithms accepted per metadata and policy.
2. **Token meant for exact RP:** `aud`, `azp` where applicable, and client ID match; never accept an ID token issued for another app.
3. **Signature and validity:** verify signature, `exp`, `iat`, and `nbf` if present; reject unexpected self-declared token algorithms.
4. **Request binding:** verify `state` against browser session, `nonce` against ID token when used, and PKCE in matching authorization code flows.
5. **Right token type:** ID tokens are authentication evidence for RPs; never treat arbitrary API access tokens as ID tokens.
6. **Prevent response reuse:** completed requests must be consumed; authorization codes are single-use with client/PKCE checks per design.
7. **Only afterward** evaluate `auth_time` and `acr/amr` against action policy.

**Order of reasoning:** "Is this valid evidence from the trusted IdP matching my request?" first; "Is this evidence fresh enough?" second. Never parse `auth_time` from an unverified JWT as truth.

### Why `state`, `nonce`, and `auth_time` Cannot Substitute for Each Other

- `state`: matches the **authorization response to the RP's initiated request/session**, preventing login CSRF/mix-up.
- `nonce`: value generated by RP and echoed in the **ID token** to bind the token to the authentication session per protocol.
- `auth_time`: when the IdP **authenticated the user**.
- `iat`: when the **ID token was issued**.

A result with a fresh `auth_time` whose `state` mismatches **must still be rejected**. A result matching `state/nonce` whose `auth_time` is too old **fails reauthentication policy**.

## 10. SAML 2.0: Same Goals, Different Data Fields

In SAML, the IdP issues an **assertion** containing authentication claims. The RP is commonly called a **Service Provider (SP)**.

| SAML element | Meaning | Must not be confused with |
|---|---|---|
| `AuthnStatement/AuthnInstant` | Timestamp of the user authentication event | `Response IssueInstant` or when SP received response |
| `AuthnContextClassRef` | Authentication class/context used per agreement | Automatic proof every class is strong MFA |
| `ForceAuthn="true"` | Asks IdP to reauthenticate user rather than relying solely on old SSO session | Proof the SP already checked `AuthnInstant` |
| `RequestedAuthnContext` | Requests auth level/class in AuthnRequest | Policy satisfied if assertion returns another level |
| `Conditions/NotBefore`, `NotOnOrAfter` | **Assertion** validity window | Time user authenticated |
| `SubjectConfirmationData/NotOnOrAfter` | Deadline for subject confirmation per config | Application session limit |
| `InResponseTo` | Ties response/subject confirmation to SP's **AuthnRequest** | Merely seeing matching username |
| `AudienceRestriction` | Restricts which SP/RP may use the assertion | Proof user has business permissions in app |
| `SessionNotOnOrAfter` | Bound related to **IdP session** when present in AuthnStatement | Automatically ending all sessions at SP |

### SAML Flow Requesting Fresh Authentication

~~~mermaid
sequenceDiagram
    participant U as User
    participant SP as Application (SP)
    participant IDP as IdP
    U->>SP: Action needing reauthentication
    SP->>SP: Generate AuthnRequest R1
    SP-->>U: Redirect with ForceAuthn/RequestedAuthnContext
    U->>IDP: Reauthenticate per request and policy
    IDP-->>U: SAML Response containing assertion
    U->>SP: Submit SAML Response
    SP->>SP: Verify signature, issuer, audience,<br/>InResponseTo, expiry, replay
    SP->>SP: Verify AuthnInstant + AuthnContext
    SP-->>U: Allow only if policy satisfied
~~~

**`ForceAuthn` is not a "guarantee MFA" switch.** It asks the IdP to perform a fresh authentication; method strength must be evaluated separately via **AuthnContext** and policy. The SP still needs to **read actual `AuthnInstant`** and verify request bindings.

### Anti-Replay and Preventing Session Confusion in SAML

- Verify **signature** on the proper element per secure configuration and pinpoint exactly which assertion is signed; prevent **XML signature wrapping**.
- Verify **Issuer**, Destination, Recipient, AudienceRestriction, SubjectConfirmation, and validity intervals.
- For **SP-initiated** flows, verify `InResponseTo` against an **unused, pending AuthnRequest**.
- Store **consumed assertion IDs/response IDs** for an appropriate validity window to prevent replay.
- Never allow an assertion intended for SP B to open a session at SP A.
- For **IdP-initiated unsolicited SSO**, no corresponding `InResponseTo` inherently exists. Apps demanding high freshness should restrict/avoid this flow for sensitive actions or add commensurate controls.

**Note:** `Conditions.NotOnOrAfter` and `AuthnInstant` answer two distinct questions. An assertion freshly issued from an old SSO session **can be unexpired for delivery** yet **not fresh enough for authentication**.

## 11. Action-Based Freshness Policies

Freshness should depend on **action and risk level**, not merely app type. The table below is a **policy discussion example**, not universal baseline thresholds:

| Action | Suggested requirement | Reason |
|---|---|---|
| Reading routine internal docs | Valid session, general auth policy level | Avoid unnecessary reauthentication |
| Viewing sensitive data | Verify session and assurance level; reauth if age exceeds org-chosen threshold | Reduce stale-session risk |
| Changing password or adding MFA | Fresh enough reauthentication with trusted factor; verify binding | Prevent stolen cookie from adding factors |
| Changing beneficiary/large transfer | Fresh enough/strong enough auth, confirm **exact transaction details** | Action has hard-to-reverse impact |
| Granting admin privileges | Risk-appropriate step-up method, very short window, audit | Limit privileged session abuse |
| Post-incident account lockout | Block suspicious access and execute trusted recovery/reauth | Prevent new tokens from hijacked IdP session bypassing policy |

No single number fits every row. An app can store **last_strong_auth_at** in its session upon receiving verified IdP evidence, yet must update it **from `auth_time`/`AuthnInstant` and true assurance**, **not from when the RP received a new token**.

### When Freshness Passes Yet Assurance Fails

A **just-occurred password authentication** can be **very fresh** yet fail a **phishing-resistant MFA** requirement for admin access. Conversely, a FIDO2 key authentication from the morning may be **strong** yet **too stale** for changing MFA factors in the evening.

**Two axes must be evaluated independently:** *freshness* and *assurance*. Add *authorization* (what the user is allowed to do) to complete the decision.

## 12. Step-Up/Reauthentication: Never Auto-Accept Weaker Results

**Step-up** means upgrading authentication evidence relative to the current session when risk increases: this may require a stronger method, a fresher timestamp, or both.

A sound flow:

1. RP determines the **specific action** and policy: e.g., requires phishing-resistant auth, at most 5 minutes old.
2. RP checks evidence stored from the existing session: method, IdP, `auth_time`, and trustworthiness.
3. If evidence is fresh enough and strong enough, **avoid pointless re-prompting**.
4. Otherwise, RP generates a **new auth request with dedicated state/nonce or AuthnRequest**, asking the IdP to enforce the conditions.
5. RP receives the result and **re-verifies from scratch**: signature/audience/request/expiry/anti-replay.
6. RP checks **actual timestamp and assurance**; if the IdP merely returned the old session or a weaker level than required, **disallow the action**.
7. If the IdP lacks support for supplying needed evidence, return a helpful error or use an **approved alternative authentication method**.

An application must not spin in infinite redirect loops when the IdP cannot comply. Implement **loop limits**, inform the user, and handle unsupported capabilities without silently lowering security requirements.

## 13. Fresh IdP Session, Stale RP Session: Two Separate Lifecycles

Suppose a user signs into the IdP at 09:00; App A creates a session at 09:05; App B creates a session at 10:00. At 15:00, the user logs out of the IdP or the IdP locks the account.

**You cannot assume** sessions A and B expire immediately. Depending on platforms and logout/revocation mechanisms, applications may continue accepting their own session cookies.

| Component | When must it be re-evaluated? | Points to note |
|---|---|---|
| **SSO session at IdP** | When RP redirects, when IdP risk engine triggers, or per IdP policy | Active IdP session can avoid new interactive MFA |
| **ID token/SAML assertion** | When RP receives and consumes it to create/rotate a session | Token has its own expiry; does not end RP session |
| **RP application session** | Per session limit, risk event, step-up, role change, or logout | Needs appropriate separate timeout/revocation |
| **Refresh/access token** | Upon issuance, refresh, revocation, privilege change, or incident | Refresh tokens **do not prove user just authenticated** |
| **Remembered device/trusted browser** | On device change, suspected takeover, or MFA change | "Trusted device" is not a fresh authentication event |

**Refresh is not reauthenticate.** A token issued from a refresh token may carry an `iat` seconds away from now yet **generates no new user authentication event**. If an RP needs a fresh `auth_time`, it must use an appropriate auth flow rather than inferring from refresh cycles.

## 14. Three Attack Patterns Related to Freshness

### 14.1. Replaying a Previously Accepted Assertion/Token

An attacker copies a SAML assertion or authorization response and replays it. If the RP lacks an anti-replay cache or fails to bind requests to pending sessions, it may create a **second session** using the same evidence.

**Defense:** verify signature, issuer, audience, expiration, `InResponseTo` or `state/nonce`, and single-use state. An unexpired ID token **never authorizes** reusing it as a "reusable login ticket" outside the protocol flow.

### 14.2. Silent SSO Login Extending Sensitive Access

The user authenticated in the morning, yet the IdP keeps issuing new tokens based on the old session. The RP checks only `iat/exp`, thus always believing authentication "just happened."

**Defense:** compare `auth_time` against server time and policy; demand `max_age`/reauth when needed; check assurance rather than trusting token issuance timestamps alone.

### 14.3. Post-MFA Session Hijacking

A user authenticates strongly with FIDO2, then malware steals the RP session cookie. The attacker uses the cookie **without creating any new IdP result**.

**Defense:** protect cookies/endpoints, bound and revoke sessions/tokens, step-up for sensitive tasks, enforce permissions, monitor actions. **Login-time freshness checks** never remove the need to protect **post-login sessions**.

## 15. Clock Skew, Timezones, and Missing Data

Authentication timestamps used for security decisions should be interpreted in the **protocol-defined standard time representation**, not the user's local machine display clock.

### Principles

- In OIDC, `auth_time` and `iat` are Unix timestamps in seconds; never add/subtract timezone offsets again.
- In SAML, `AuthnInstant` uses protocol-formatted timestamps; parsers must handle timezones accurately.
- RP and IdP clocks should be synchronized, while keeping **bounded leeway** for minor skew.
- An `auth_time` **in the future beyond leeway** is anomalous data; never treat negative age as "fresher."
- If freshness is required yet the IdP **fails to supply an appropriate timestamp**, **never substitute `iat`**.
- If an IdP emits `AuthnInstant` inconsistent with `ForceAuthn`, investigate the protocol agreement and deny high-assurance actions until valid evidence arrives.
- When the system loses the ability to check request state or clocks drift severely, **do not fail open** just to avoid UX errors.

### Decision Table for Missing Data

| Situation | Appropriate conclusion |
|---|---|
| Missing `auth_time` despite RP requesting `max_age` | Insufficient evidence; deny/start alternate auth flow |
| `auth_time` present but malformed | Reject result for freshness policy |
| `auth_time` further in the past than threshold | Require reauthentication per policy |
| `auth_time` anomalously in the future | Reject and inspect clock/IdP |
| `acr` missing or unclearly agreed when strong level needed | Must not infer compliant MFA was met |
| `AuthnInstant` passes yet `InResponseTo` mismatches | Reject due to failed request binding |
| Token unexpired yet RP session revoked | Never reuse as evidence to auto-restore session |

## 16. Real-World Example A — Finance App and Freshly Issued ID Token

**Context:** A authenticated at IdP at 08:00. At 17:00, IdP issues an ID token with fresh `iat` and stale `auth_time`. RP requires evidence **at most 5 minutes old** to change payout bank accounts.

**Proper handling:** validate the entire ID token first; compare `auth_time` against server time and detect threshold breach. RP requests reauthentication/step-up with appropriate `max_age`. When IdP returns the result, RP **re-reads `auth_time` and `acr/amr`**, allowing the change only if criteria and user permissions hold.

**Mistake to avoid:** updating `last_mfa_at = iat` solely because a new token was issued.

## 17. Real-World Example B — IdP Ignores `ForceAuthn` or Returns Weak Context

**Context:** An admin app uses SAML. The SP requests `ForceAuthn="true"` and a strong auth class, yet the returned assertion carries an `AuthnInstant` from hours ago or an `AuthnContext` indicating an insufficient level.

**Proper handling:** the SP does not treat "validly signed SAML Response" as enough. It must check `AuthnInstant` against freshness policy, verify `AuthnContext` per trust agreement, and deny or require another flow if unmet.

**Mistake to avoid:** inferring from `ForceAuthn`'s presence in the **request** that the IdP definitely executed fresh MFA, regardless of what the response assertion says.

## 18. Real-World Example C — Two Concurrent Authentication Requests

**Context:** A user opens two tabs: Tab A needs reauthentication to change MFA; Tab B is normal sign-in. Both OIDC flows have distinct `state` and `nonce`.

**Proper handling:** RP must bind each response to the **exact request/session**. Tab B's token, even if fresh with a current `auth_time`, **does not automatically** fulfill Tab A's pending response without verifying Tab A's context and request. Flow A must also satisfy factor-change policy and account permissions.

**Mistake to avoid:** a shared `recent_mfa=true` flag across all user sessions ignoring evidence origin and scope, causing **session mix-up**.

## 19. Real-World Example D — User Strongly Authenticated Yet Session Was Stolen

**Context:** A uses a phishing-resistant security key at 10:00, after which the RP session cookie is hijacked. At 10:02, the system relies solely on how recently auth occurred to permit changing recovery email.

**Analysis:** a very recent `auth_time` **does not prove** the sender of the current request is the legitimate session owner if the session cookie was stolen. Changing recovery info may require **reauthentication bound to the exact session/transaction**, device/risk checks, independent alerts, and protection of MFA-change paths.

**Lesson:** authentication recency **does not replace** session security. Each layer addresses a distinct threat class.

## 20. Technical Acceptance Checklist

| Check | Expected outcome |
|---|---|
| OIDC token with invalid signature | **Reject** before reading `auth_time` as evidence |
| `iss`/`aud` mismatches trust configuration | **Reject** |
| ID token for client B submitted to client A | **Reject** |
| Expired `exp` | **Reject**, even if `auth_time` is recent |
| Fresh `iat` while `auth_time` older than policy | **Reject/step-up** |
| `max_age` sent yet ID token lacks `auth_time` | **Missing evidence**; do not bypass policy |
| `auth_time` too far in future | **Reject/investigate clock** |
| `auth_time` fresh enough yet `acr` fails | **Reject/step-up** |
| `state`/`nonce` mismatches pending request | **Reject** |
| Authorization response/code replayed | **Reject** or cause no new effect |
| Refresh token issues new access token without user auth event | **Must not** update latest MFA timestamp |
| SAML `AuthnInstant` stale while `Conditions` unexpired | **Fails** policy requiring authentication freshness |
| SAML `InResponseTo` wrong or assertion ID replayed | **Reject** |
| SAML `ForceAuthn` requested yet result fails to prove fresh auth | **Do not** assume met; reject or handle per protocol |
| RP session revoked while IdP session persists | Do not auto-revive RP session without valid flow |
| User's roles/permissions change after token issuance | Check **current authorization**, never rely permanently on old claims |
| Two tabs have different requests | Each response completes only its matching request/session |
| RP clock skewed beyond policy | Do not widen leeway unboundedly to permit |
| Logs/audit | Contain timestamps, request IDs, assurance, decisions; **never** log raw secrets/tokens |

**Acceptance criterion:** no **valid yet too-stale, misbound, out-of-context, or under-assured** token/assertion may ever complete a task requiring reauthentication.

## 21. Operational Logs and Metrics

To audit a freshness decision post-incident, maintain a trail of **what information the RP trusted and why**.

| Event data | Include | Exclude |
|---|---|---|
| Step-up request created | Account reference, RP/client, request ID, purpose, policy age/assurance | Raw session cookie, MFA codes |
| Federated result received | IdP issuer, receipt timestamp, protected token/assertion reference | Verbatim ID token/SAML assertion if containing sensitive data |
| Protocol verification | Signature/issuer/audience/state/nonce outcome, generic error code | Secrets or private keys |
| Freshness evaluation | Verified `auth_time`/`AuthnInstant`, computed age, threshold, and decision | Full tokens or biometric info |
| Assurance evaluation | Context/method per agreement, pass/fail status | Unsourced guesses like "MFA passed" |
| Denial or step-up | Generic cause, loop count, and outcome | Details helping attackers probe configs |
| Action completed | Transaction ID, RP session, timestamp, and accountable party | Unnecessary sensitive payloads |

Useful metrics:

- Percentage of sensitive tasks with **valid `auth_time` evidence**.
- Count of **unexpired tokens with stale authentication**.
- Rate at which IdPs omit promised `auth_time` or `acr`.
- Count of responses with invalid `state`, `nonce`, `InResponseTo`, or assertion replay.
- Step-up flows unable to finish because IdP lacks required level support.
- Revocation propagation latency for sessions/tokens post-account lock or incident.
- Rate of **unnecessary** reauthentication prompts, reducing friction without weakening policy.

**Protect logs:** auth claims and user data can be sensitive; log only fields needed for auditing, with access restrictions and retention limits.

## 22. Common Misconceptions

| Statement | True/False | Reason |
|---|---|---|
| "A new ID token means the user just did MFA." | **False** | `iat` is not `auth_time` |
| "Unexpired token means auth is still fresh enough." | **False** | `exp` and auth age are separate conditions |
| "Sending `max_age` suffices; no need to check result." | **False** | RP must verify actual `auth_time` |
| "`prompt=login` guarantees a FIDO2 key was used." | **False** | Level/methods must be verified independently |
| "`acr` always carries one universal assurance standard." | **False** | Meaning depends on trust agreement |
| "`amr` containing mfa suffices for any task." | **False** | Does not prove level or phishing resistance |
| "`nonce` and `state` are MFA timestamps." | **False** | They bind responses to requests |
| "Unexpired SAML assertion means fresh `AuthnInstant`." | **False** | Assertion validity differs from auth timestamp |
| "`ForceAuthn` in request proves IdP re-ran MFA." | **False** | Must check response and context |
| "IdP session ending kills all RP sessions instantly." | **Not by default** | Separate lifecycles and logout/revocation |
| "A new refresh token means reauthentication." | **False** | Can issue tokens without user interaction |
| "Fresh enough MFA means user can do anything." | **False** | Authorization is a separate decision |
| "Phishing-resistant MFA protects stolen cookies." | **Not completely** | Session hijacking requires separate defenses |

## 23. Practice Exercises

### Exercise 1 — Separating Five Timestamps

An IdP session starts at 07:00; the user completes MFA at 07:05. An ID token is issued at 14:00, expiring at 14:10; the RP session remains active until 18:00.

**Task:** identify which timestamp calculates freshness before changing MFA at 14:02; why not use token issuance or expiry?

### Exercise 2 — Designing OIDC Policy

An RP requires evidence at most 3 minutes old and a phishing-resistant method for granting admin rights.

**Task:** write out the checks needed on the ID token, request binding, `auth_time`, and authentication context; handle the case where the IdP only returns a just-used password.

### Exercise 3 — SAML Has `ForceAuthn` Yet Stale Result

An SP issues AuthnRequest with `ForceAuthn="true"`. The assertion has a valid signature and unexpired `Conditions`, yet `AuthnInstant` is 2 hours old.

**Task:** accept or reject an action needing authentication within 5 minutes? Why are signature/expiry insufficient?

### Exercise 4 — Hijacked SSO Session

The IdP just strongly authenticated Account A, yet the RP session cookie was stolen. A sensitive task runs 1 minute after authentication.

**Task:** what does a freshness check help with and what does it **not** help with? Design session controls and action-bound step-up to mitigate risk.

### Exercise 5 — Two Concurrent Responses

Two OIDC requests R1 and R2 have distinct state/nonce values. R2's token arrives first with fresh enough `auth_time`.

**Task:** why can't R2's response fulfill R1? Propose a structure for storing requests and consumption state.

### Exercise 6 — Clocks and Missing Data

An IdP returns `auth_time` 4 minutes in the future relative to the RP's clock. The RP enforces a 5-minute policy with 30 seconds leeway.

**Task:** how should the system behave? Why not use `abs(now-auth_time)` or widen leeway to 5 minutes so it always passes?

### Exercise 7 — Permissions Changed Post-Login

An account had financial approval permissions revoked, yet still holds an old token with prior role claims and a very recent `auth_time`.

**Task:** why doesn't freshness replace authorization? What extra checks are needed at the RP/resource?

## 24. Knowledge Self-Check

1. How do `auth_time` and `iat` differ?
2. What does `exp` prove and what does it not prove?
3. Can a token freshly issued from SSO rely on authentication from hours ago?
4. Why must both freshness and assurance be checked?
5. What is `max_age=0` used for?
6. When requesting `max_age`, which time claim must the RP look for in the ID token?
7. Does `prompt=login` guarantee phishing-resistant MFA?
8. Can `acr` and `amr` be used without a semantic agreement with the IdP?
9. What is the role of `state` in OIDC?
10. How does `nonce` differ from `auth_time`?
11. Which OIDC claim corresponds in meaning to SAML `AuthnInstant`?
12. How does `ForceAuthn` differ from `RequestedAuthnContext`?
13. Is `Conditions.NotOnOrAfter` the user authentication timestamp?
14. What issue does `InResponseTo` help prevent?
15. Why does SAML unsolicited SSO need tighter evaluation when demanding high freshness?
16. What bug occurs if an RP treats a new refresh token as a fresh MFA event?
17. Why should clock skew not be widened indefinitely?
18. Can a hijacked RP session be abused even if the user used a passkey?
19. When a result is fresh enough yet targets the wrong audience, what must the RP do?
20. When mandatory freshness evidence is missing, how should the RP decide?

**Suggested answers:** (1) actual auth vs. token issuance; (2) token validity, not MFA age; (3) yes; (4) fresh does not guarantee strong; (5) request IdP to reauthenticate; (6) `auth_time`; (7) no; (8) trust conventions are needed; (9) binds response to session/request; (10) nonce is a request challenge, not a timestamp; (11) `auth_time`; (12) requesting reauth vs. requesting level/context; (13) no; (14) response mix-up/replay; (15) lacks an AuthnRequest to bind against in many cases; (16) granting sensitive rights from stale auth; (17) destroys meaning of freshness threshold; (18) yes; (19) reject; (20) deny/reauth via appropriate workflow.

## 25. Conclusion

**Freshness of an authentication result** is not determined by when an application received a token. RPs must separate **when the IdP authenticated the user** from **when the token/assertion was issued**, using a federated result only after verifying all of:

1. **Right IdP, right RP, right request:** source, signature, issuer/audience, state/nonce or InResponseTo, anti-replay.
2. **Valid per protocol:** exp/Conditions/SubjectConfirmation and single-use status.
3. **Fresh enough authentication:** `auth_time` in OIDC or `AuthnInstant` in SAML falls within the policy window.
4. **Sufficient assurance level:** `acr/amr` or `AuthnContext` interpreted per trust agreement, meeting MFA/step-up needs.
5. **Valid permissions and context:** account remains authorized for the action, and session/transaction are neither swapped nor revoked.

**A freshly issued ID token does not mean the user just reauthenticated.** Conversely, a fresh enough authentication cannot rescue a token with a bad signature, wrong audience, wrong session, or unauthorized user. MFA security in federation requires **verifying the entire trust chain**, not just a single timestamp field.

## Official References

- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): `auth_time`, `max_age`, `prompt`, `acr`, `amr`, `nonce`, ID Token Validation, and authentication requests.
- [OASIS – SAML 2.0 Core](https://docs.oasis-open.org/security/saml/v2.0/saml-core-2.0-os.pdf): AuthnStatement/AuthnInstant, AuthnContext, Conditions, SubjectConfirmation, and assertion validation.
- [OASIS – SAML 2.0 Protocols](https://docs.oasis-open.org/security/saml/v2.0/saml-protocol-2.0-os.pdf): AuthnRequest, ForceAuthn, RequestedAuthnContext, and InResponseTo.
- [NIST SP 800-63C-4 – Federation and Assertions](https://pages.nist.gov/800-63-4/sp800-63c.html): IdP–RP responsibilities, federation assurance, result binding, and assertion controls.
- [NIST SP 800-63B-4 – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): authentication assurance requirements, reauthentication, session limits, and MFA.
- [OWASP – Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): reauthentication before risky actions and session management.
- [OWASP – Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session lifecycles, cookies, termination, and preventing session hijacking.
