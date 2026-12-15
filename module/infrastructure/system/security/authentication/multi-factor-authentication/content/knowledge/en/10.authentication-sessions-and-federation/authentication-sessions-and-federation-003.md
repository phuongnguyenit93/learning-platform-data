# Recording Authentication Time, Method, and Assurance Level in a Session

## 1. Problem Statement: "Signed In" Is Not Enough to Authorize an Operation

A user successfully signed in to a management system using a password at 08:00. At 10:00, the user wants to change a security key or export sensitive data. The application sees a **valid session cookie** and an `mfa_enabled = true` field in the account profile. However, those two facts cannot answer:

- Did the user **actually complete MFA in this session**, or have they merely enrolled an MFA method previously?
- Which method was verified: password, TOTP, a FIDO2 key with User Verification (UV), or a recovery process?
- **When** did that sufficiently strong authentication occur? Is it still fresh enough for the current action?
- Which **authentication assurance level** does the result meet? Who evaluated and confirmed that level?
- If the application receives sign-ins via **Single Sign-On (SSO)**, what information from the Identity Provider can it trust?

To answer accurately, the system must record the **session authentication context**: the authentication event that occurred, timestamp, verified evidence/methods, substantiated assurance level, and validity of the session state. Thereafter, each high-privilege action can evaluate that context against **access policy**.

This lesson belongs to the **Authentication Sessions and Identity Federation** chapter in the `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION` module, aimed at **understanding the nature of multi-factor authentication and related factors**. The scope is **general authentication security**, unattached to any specific programming language, platform, or vendor.

After this lesson, you will be able to:

1. Distinguish between an **authentication event**, **IdP session**, **application session**, **token**, and **access permissions**.
2. Accurately record the **time**, **method**, **assurance level**, and **trust source** of an authentication.
3. Distinguish `auth_time`, `iat`, `exp`, last activity time, and reauthentication time.
4. Understand the roles and limitations of `amr`, `acr`, and `auth_time` in **OpenID Connect (OIDC)** and their counterparts in **SAML**.
5. Design **reauthentication/step-up** when assurance is insufficient or authentication is stale.
6. Prevent **assurance downgrades**, cross-account/cross-session state confusion, and post-MFA session abuse.
7. Produce verification checklists, test cases, and audit logs sufficient for auditing without leaking secrets.

> **Principle:** "The session is active," "the account has MFA enabled," and "the session authenticated at the appropriate, sufficiently fresh assurance level" are **three different statements**. Only the third directly addresses the assurance requirement of a sensitive action.

## 2. Entities That Must Be Separated

| Entity | Function | Example | What must not be inferred |
| --- | --- | --- | --- |
| **Authentication event** | One instance of a verifier actually checking evidence | Password and FIDO2 verified at 09:00 | Automatically having a non-expiring session |
| **Authenticator/credential** | Medium/secret generating evidence | Security key, TOTP authenticator, passkey | That it was used merely because it is in the profile |
| **Authentication context** | Properties of an accepted authentication | Time, method, assurance, RP/IdP | Automatically interpreted identically by every other app |
| **IdP session** | Login state at the Identity Provider | SSO session at the Identity Provider | That every RP app has the same session age |
| **RP/application session** | App state based on an authentication result | Session cookie of the management app | That the IdP is still active or MFA just ran |
| **ID token / SAML assertion** | Transfers identity/auth claims to RP per protocol | Verified OIDC ID token | Itself serving as the RP's session cookie |
| **Access token / refresh token** | Permits API calls or requesting new tokens per granted mechanism | OAuth access token | Having MFA at a specific level if the token lacks trusted evidence |
| **Authorization** | Decides what actions are permitted | Permission to view profiles, change MFA, grant admin | That having permissions removes the need to check assurance |

The **Identity Provider (IdP)** authenticates the user and may pass results to a **Relying Party (RP)**—the application relying on those results. The **Verifier** is the party performing evidence validation. In a standalone app, the verifier and RP may be the same system; in SSO, they often belong to different components.

### 2.1. "How Many Steps?" Is Not a Sufficient Question

MFA requires evidence from **at least two factor categories** under an appropriate mechanism:

- **Knowledge:** password, activation PIN checked in the proper context.
- **Possession/control:** control over a registered authenticator, such as signing a challenge with a private key.
- **Biometric:** fingerprint/facial verification within an appropriate authenticator architecture.

Asking for a password and a static PIN twice are both knowledge factors. IP address or browser fingerprint are merely **risk signals**, not independently created possession factors. A FIDO2 authenticator with local UV can supply multiple factors through one login experience, provided protocol results are verified.

Recording the "authentication method" must reflect **verified evidence**, not the number of UI screens or an "MFA enabled" label.

## 3. Three Mandatory Attribute Groups of an Authentication Context

The model should separate:

1. **Time:** when the authentication occurred, and whether it remains fresh enough per policy.
2. **Methods and evidence:** which authenticators/factors the verifier accepted.
3. **Assurance level:** which assurance conditions the process was evaluated to satisfy, under which policy and confirming source.

An **illustrative** data model, not a mandatory schema:

```yaml
authentication_event:
  event_id: "opaque-event-reference"
  subject_id: "stable-subject-id"
  issuer: "trusted-identity-provider"
  authenticated_at: "2026-04-10T09:00:00Z"
  verified_methods: ["pwd", "fido2-uv"]
  assurance_context: "org:aal2-phishing-resistant"
  assurance_policy_version: "policy-v4"
  phishing_resistant: true
  authenticator_binding_checked: true

application_session:
  session_id: "opaque-session-reference"
  subject_id: "stable-subject-id"
  auth_event_id: "opaque-event-reference"
  established_at: "2026-04-10T09:00:05Z"
  last_activity_at: "2026-04-10T09:12:00Z"
  expires_at: "2026-04-10T17:00:05Z"
  revoked: false
```

Names like `fido2-uv` and `org:aal2-phishing-resistant` in the example are **internal labels defined by the organization**, not standard values universally understood across all IdPs. A real system must map them to verified claims and auditable policies. Timestamps are illustrative only.

### 3.1. Fields to Keep, Why, and Who Supplies Them

| Logical field | Meaning | Trusted source |
| --- | --- | --- |
| `subject_id` | Stable identifier of the subject | Verifier/IdP after authenticating and mapping account |
| `issuer` | System responsible for the authentication claim | IdP/verifier trusted by the RP |
| `auth_event_id` | Reference to the accepted authentication event | Event record on the trusted system |
| `authenticated_at` | Timestamp of the corresponding authentication event | Verifier/IdP clock and evidence |
| `verified_methods` | Methods that **actually completed** | Verifier output, never client-asserted |
| `assurance_context` | Assurance level/context after policy check | Authoritative assurance evaluation process |
| `assurance_policy_version` | Which policy produced the conclusion | Controlled configuration and audit records |
| `session_id` | Identifier of the current session | Session management service |
| `established_at`, `last_activity_at`, `expires_at` | Session lifecycle | Trusted session store |
| `revoked` | Revocation status | Authoritative session system |

Never store **passwords, OTP seeds, PINs, private keys, recovery codes, or biometric templates** in session context or logs. For method indicators, store only verified attributes, not input secrets.

### 3.2. Authentication Events Are Immutable; Session State Can Change

A login that happened at 09:00 remains a **historical event at 09:00**. When the user performs an action at 11:00, updating `last_activity_at` must not make `authenticated_at` jump to 11:00. If the user **reauthenticates** at 11:05, the system creates a new authentication event or an explicitly linked assurance-elevation result, rather than rewriting old history to pretend the strong method was used from the start.

## 4. Correctly Distinguishing Timestamp Types

| Timestamp | Question it answers | Example | Common mistake |
| --- | --- | --- | --- |
| **Authentication time / `auth_time`** | When did the user authenticate? | 09:00 | Substituting token issuance time |
| **Token issued at / `iat`** | When was this token issued? | 10:30 | Treating a new token = fresh MFA |
| **Token expiry / `exp`** | When does the token expire? | 10:45 | Treating unexpired token = fresh enough to change MFA |
| **Session established at** | When was the RP session created? | 10:30 | Treating a new SSO session = fresh auth at IdP |
| **Last activity** | Most recent session interaction? | 10:40 | Extending authentication age on every request |
| **Reauthentication/step-up time** | Most recent time the user re-proved the required level? | 10:42 | Changing only the assurance label without evidence |
| **Revocation time** | Since when has the session/credential been invalid? | 10:50 | Thinking clearing cookies on the client suffices |

### 4.1. Example: A New ID Token Does Not "Rejuvenate" MFA

1. The user authenticates with MFA at the IdP at **09:00**.
2. At **11:00**, the RP application opens an SSO flow and the IdP reuses the still-valid SSO session without prompting MFA again.
3. The IdP issues a **new ID token at 11:00**.
4. The new token may have `iat` corresponding to 11:00, yet **`auth_time` still reflects the prior relevant authentication**, per the semantics the IdP must provide.
5. If an action at the RP requires MFA performed **more recently**, the RP must not use `iat` in place of `auth_time`. It must require appropriate reauthentication.

**Verify the specific IdP's semantics:** if the IdP supports multi-step authentication or step-up, determine precisely which event `auth_time`/supplementary evidence represents; never infer strong MFA time from token issuance time.

### 4.2. Freshness Has Two Layers

- **Active session:** cookie/token is unexpired, unrevoked, and passes integrity checks.
- **Fresh enough authentication:** time from the **qualifying authentication event** to the current action lies within the policy window.

A session can remain valid yet **not be fresh enough** to change recovery info or grant admin rights. Conversely, a just-occurred authentication event cannot rescue a **revoked** session or a token meant for another application.

## 5. Recording Methods: Registered, Requested, or Verified?

| Situation | What may be recorded | What must not be recorded |
| --- | --- | --- |
| Account has TOTP, yet this login only used password | `pwd` verified | MFA completed in session |
| User enters valid password and TOTP | Two verified factors, linked to the same login | Automatically satisfies every AAL |
| UI requests WebAuthn UV, yet assertion lacks UV | Only attributes actually checked | UV succeeded merely because client sent `required` |
| FIDO authenticator signs valid challenge with UV per policy | Verified key-control and user verification evidence | Absolute legal identity |
| Familiar device/IP, no new factor | Risk assessment signal | Additional possession factor |
| Recovery code used to bind a new authenticator | Specific recovery and binding outcome | Automatically equivalent to normal strong MFA login |

### 5.1. Methods Are a List of Evidence with Source and Context

A sound record needs to know:

- **What** was verified: password, registered OTP authenticator, cryptographic key signature, local UV, etc.
- **By whom**: which verifier and which account owns the public key/secret binding.
- **When**: whether factors were verified within the **same authentication flow** or within a combination window accepted by policy.
- **Where**: which service/RP, which challenge or purpose, which session/subject.
- **With what protection**: phishing resistance, replay resistance, UV requirement, key storage conditions, and policy.

Do not stitch a password authentication from **account A** together with an assertion from **account B**, or combine factors from events too far apart into "newly completed" MFA when policy forbids it.

### 5.2. "Knowing the Method" Does Not Replace Verifiable Evidence

Strings like `password`, `otp`, `mfa`, or `webauthn` if **sent by the browser itself** are not trustworthy conclusions. They must come from **verifier-side validation outcomes** or **IdP claims whose signature, issuer, audience, and policy have been verified**.

## 6. Evaluating Assurance Level: AAL Is a Conditional Conclusion

**Authentication Assurance Level (AAL)** in NIST SP 800-63B-4 evaluates the trustworthiness of the **authentication process**, not a decorative label on a token.

| Level | Summary meaning | Questions still needing verification |
| --- | --- | --- |
| **AAL1** | Baseline level; single factor may be used under applicable conditions | Do the authenticator/verifier and session meet applicable requirements? |
| **AAL2** | Requires evidence from two different factor categories with appropriate protections | Are there truly two factor categories? Are replay protection, secret protection, and session management right? |
| **AAL3** | Higher level, demanding cryptographic, phishing-resistant, and strict key-protection requirements | Does the authenticator have non-exportable key properties and meet other conditions? |

**A method does not automatically equal an AAL.** Password + OTP can supply two factor categories in a suitable design, yet all applicable AAL requirements must still be checked. A passkey with UV can provide multi-factor evidence; however, synced passkeys do not inherently satisfy AAL3's non-exportable key requirements.

### 6.1. Session Assurance Must Be Based on Actual Evidence

A clear evaluation flow:

```text
Verifier checks method / authenticator
    -> records result, time, binding, and policy
    -> evaluates independent factor categories + protocol protections
    -> determines achieved assurance
    -> binds result to exact subject, session, and authentication event
    -> RP checks this level before actions requiring high assurance
```

Do not automatically mark `AAL2` just because:

- The account has `mfa_enabled=true`.
- There were two UI steps.
- IP address and device look familiar.
- The IdP just issued a new token.
- An earlier session, at an unknown time, once used MFA.

### 6.2. AAL and Operation Sensitivity Are Two Separate Inputs

Resource policy defines the **required level**; the authentication event defines the **actually achieved level**. The achieved level must be compared against that requirement **and freshness**, along with session/permission state.

For example, viewing public info may not require step-up. Changing MFA methods or exporting sensitive data may require a higher assurance level, **fresher reauthentication**, or both. Thresholds must rely on risk assessment and applicable standards, not a generic example.

## 7. Passing Context via OpenID Connect: `auth_time`, `amr`, and `acr`

In **OpenID Connect (OIDC)**, an IdP/`OpenID Provider` can issue an **ID token** containing claims helping an RP understand an authentication. Specifically relevant fields:

| Claim | General meaning | Limitations |
| --- | --- | --- |
| `auth_time` | Time End-User authentication occurred, in **Unix time** | Not token issuance time; need semantics in multi-step flows |
| `amr` | List of **Authentication Method References** — methods used in authentication | No universal AAL inference from an `amr` string alone |
| `acr` | **Authentication Context Class Reference** — identifier of authentication context/class | Values must have **meaning and assurance level agreed by IdP and RP** |
| `iat` | Time the ID token was issued | Does not prove the user just re-entered MFA |
| `exp` | Time the ID token expires | Does not define RP session validity or authentication age |
| `iss`, `aud`, `sub` | Issuer, audience, and subject identifier | Must be verified and mapped to the right RP/account |

Illustrative **decoded ID token payload** example:

```json
{
  "iss": "https://idp.example.org",
  "sub": "user-stable-id",
  "aud": "rp-client-id",
  "auth_time": 1775808000,
  "iat": 1775811600,
  "exp": 1775815200,
  "amr": ["pwd", "otp"],
  "acr": "urn:example:assurance:strong"
}
```

This is purely an **illustrative payload**, not a real token, unsigned, and not a certification of any AAL. Values for `amr` and `acr` must be interpreted according to specifications, deployment profiles, and **trust agreements** between parties. Never invent a custom mapping table and assume every IdP follows it.

### 7.1. `amr` Indicates Methods, Not Assurance Conclusions on Its Own

`amr` may contain standardized registry values or vendor-defined values. For example, `pwd` represents password authentication in an appropriate context; `otp` relates to one-time codes; `mfa` may appear when the provider asserts multi-factor authentication.

However:

- It is uncertain **which authenticator produced the OTP** from a generic string alone.
- Do not assume two `amr` values correspond to **two independent factor categories** unless the IdP substantiates it.
- Do not infer `acr=AAL2` solely from `amr=["pwd","otp"]` without a **verified mapping rule**.
- Do not trust `amr` if the token/sender has not been verified.

`amr` is useful for **auditing, explanation, and supporting policy**, yet final assurance requires an authoritative source and agreed semantics.

### 7.2. `acr` Is a Context Label, Not a Self-Comparable Number

`acr` is the identifier of an **authentication context class**. Providers may support classes such as standard MFA requirements, phishing-resistant authentication, or specific enterprise profiles. The RP must clearly know:

1. Which **authenticators and factors** that class requires.
2. What freshness, UV, key protection, and protocol requirements apply.
3. Which IdPs are authorized to emit that claim.
4. Whether there is an approved mapping to a target AAL.
5. Whether policies differ across apps, tenants, regions, or versions.

Never compare `acr` strings alphabetically or by numbers inside the name and infer "larger = stronger." Relationships between classes must be **explicitly defined**.

### 7.3. The RP Must Verify the ID Token Before Reading Claims

Depending on the OIDC flow and configuration, the RP must check at least:

- **Signature/issuer**, permitted algorithms, and trusted verification keys; reject forged tokens or disallowed algorithms.
- `iss` matches the expected IdP; `aud` matches the RP client; `azp` when required by spec/circumstance.
- `exp`, `iat`, and valid time bounds.
- `nonce` when used in flows requiring binding the ID token to the login request.
- **Login request binding** via state and appropriate authorization-flow controls; protect callbacks from login CSRF/misbinding.
- For **authorization code flow**, verify the code flow, redirect URI, and protections like PKCE per applicable config.
- `sub` maps to the right RP user/account; **issuer + subject** typically serves as the stable identity basis in identity federation.

Only after the token and login context are verified should the RP use `auth_time`, `amr`, and `acr` to determine **trusted assurance level**.

## 8. Requesting Fresh or Higher-Level Authentication via OIDC

The RP can issue requests for the IdP to perform appropriate authentication rather than relabeling assurance locally.

| Parameter/mechanism | Purpose | What RP must check on return |
| --- | --- | --- |
| `max_age` | Requests a limit on time elapsed since user authentication | `auth_time` is returned and **fresh enough** per policy |
| `prompt=login` | Requests the IdP to actively perform re-login | Returned evidence proves a **qualifying authentication**; do not rely solely on the redirect |
| `acr_values` | States authentication context classes the RP wants the IdP to use | Whether actual `acr` in the ID token meets the mandatory class |
| `claims` requesting specific `acr` | Expresses claim requirements and acceptable values | IdP complies per protocol; RP still verifies actual result |
| **Step-up / reauthentication** | Requests stronger or fresher evidence | Timestamp, methods, assurance, and subject/session binding |

**Sending a request does not mean the result was achieved.** `acr_values` is a **context-selection request**; the RP must check the final `acr` and handle cases where the IdP does not comply. Likewise, redirecting to a login screen does not mean the user passed the required factor.

### 8.1. Step-Up Flow Example

```mermaid
sequenceDiagram
    participant U as User
    participant RP as RP App
    participant IDP as IdP / Verifier
    U->>RP: Request to change MFA method
    RP->>RP: Read session: auth is stale or assurance too low
    RP-->>U: Redirect to IdP requesting fresher/stronger auth
    U->>IDP: Use qualifying authenticator
    IDP->>IDP: Verify evidence; record new auth event
    IDP-->>RP: OIDC result with matching auth_time, acr, amr
    RP->>RP: Verify token, issuer, audience, subject, state
    RP->>RP: Check actual assurance level and timestamp
    RP->>RP: Elevate context of exact session, enforce privilege limits
    RP-->>U: Allow MFA change if other conditions pass
```

### 8.2. Post-Step-Up Update Principles

- **Do not elevate assurance merely because the user clicked a "Confirm" button.**
- **Do not use `iat` as evidence of reauthentication** when the IdP reused an old session.
- **Do not apply new assurance to the wrong account or another session**; check `iss`, `sub`, and transaction state.
- Record the **new event** and trusted evidence; update the context of the exact session.
- Consider **session identifier rotation** upon reauthentication/elevation; do not let an unauthenticated session carry over a potentially fixated ID.
- If an operation is only permitted once after step-up, manage the **scope, purpose, and lifetime** of that grant.

## 9. SAML: Similar Information, Not Identical to OIDC

In **SAML 2.0**, an Identity Provider can transfer an **Assertion** to a Service Provider (SP). An `AuthnStatement` contains relevant attributes:

| SAML attribute | Meaning | Notes |
| --- | --- | --- |
| `AuthnInstant` | Time of the authentication event stated in the assertion | Not when the SP creates a new cookie |
| `AuthnContext` / `AuthnContextClassRef` | Authentication method class/context information | No automatic mapping to OIDC `acr` or NIST AAL |
| `SessionIndex` | Session reference for management/logout per implementation | Not two-factor evidence |
| `SessionNotOnOrAfter` | Session time limit per SAML semantics if provided | Does not replace internal SP session management |
| `Conditions`, `AudienceRestriction` | Validity conditions and target application | Must be thoroughly checked along with signature and request binding |

**The SP must verify assertions to standard**: signature from trusted IdP, issuer, audience/recipient, validity windows, `InResponseTo` or required bindings, replay protection, and appropriate subject mapping. An `AuthnContextClassRef` value is only useful when the SP knows the **exact agreed meaning** with the IdP.

**Do not convert `AuthnContextClassRef` directly into `acr` or AAL merely because names look similar.** For systems with both OIDC and SAML, maintain a **tested, formal assurance mapping table** rather than relying on client-sent strings.

## 10. IdP Sessions and Application Sessions Have Different Lifecycles

```mermaid
flowchart LR
    A["User authenticates at IdP"] --> B["IdP authentication event"]
    B --> C["IdP session"]
    B --> D["OIDC ID token / SAML assertion"]
    D --> E["RP verifies and maps context"]
    E --> F["RP session"]
    F --> G["Access app/API"]
    C -. "Logout or revocation per supported mechanism" .-> H["Signal to apps"]
    H -. "Not synced immediately by default" .-> F
```

Example:

1. User authenticates at the IdP at 09:00.
2. At 10:00, App A receives an SSO result and creates **Session A**.
3. At 11:00, App B also receives an SSO result and creates **Session B**.
4. The three timestamps **09:00, 10:00, and 11:00 do not substitute for one another**; A and B need to know the IdP authentication event when assessing freshness.
5. When the IdP revokes its session at 11:30, sessions A/B may **not automatically expire right away** without linking/logout/revocation mechanisms.

### 10.1. Mandatory Policies at the RP

- RP sessions have their own **idle timeout**, **overall lifetime**, and revocation mechanisms as required.
- The RP stores or references the **verified authentication context**, never using cookie creation time to fake MFA time.
- If the IdP supports **back-channel/front-channel logout**, the RP must integrate appropriately and understand trust limits and delivery reliability.
- Password changes, lost authenticators, or detected session hijacking may require **revoking RP sessions, tokens, and related IdP sessions** per policy.
- APIs must check authorization/scope on **every request**, rather than skipping permission checks due to "previously logged in with MFA."

### 10.2. API Tokens Do Not Automatically Carry Full MFA Context

An **OAuth access token** represents delegated access to an API; it is not itself an **ID token**. If an API requires per-user assurance, a trusted source must convey protected information (such as token claims with agreed semantics or looking up an authoritative session). APIs must check issuer, audience, expiry, scope, and relevant assurance; **never take `amr/acr` from a request body or arbitrary client-added header**.

**Refresh tokens** can issue new access tokens without requiring user interaction. Thus, issuing a new access token **does not mean MFA was just reauthenticated**. Token age and authentication event age must be separated, enforcing reauthentication policy at the right point.

## 11. Lifetimes, Freshness, and Policies for Sensitive Operations

An application can define an **illustrative policy**:

| Action | Required assurance | Freshness requirement | Action when unmet |
| --- | --- | --- | --- |
| View ordinary info page | Product minimum level | Session unexpired, unrevoked | Require re-login when session expires |
| View sensitive data | AAL2 per internal policy | Qualifying auth within org-defined threshold | Step-up or reauthentication |
| Change security key/recovery | AAL2 or higher per policy | **Recent authentication** matching risk | Require reauthentication before change |
| Grant admin privileges | High level per org assessment, potentially phishing-resistant | Close to grant time, optionally purpose-bound | Step-up, additional approval, or deny |
| Revoked/under-investigation account | Not evaluated as status forbids | Not applicable | Deny, revoke sessions |

This table is an **illustrative example**, not a NIST time-threshold table. Specific reauthentication/session limits per AAL must be checked against the applicable standard version, industry requirements, and organizational risk assessment.

### 11.1. Freshness Check

Conceptually:

\[
\text{fresh} = 0 \leq (\text{server\_now} - \text{auth\_time}) \leq \text{max\_auth\_age}
\]

Where `auth_time` must be the **trusted timestamp** of an event **meeting the required assurance level**; `max_auth_age` is set by the action's policy. Use the **server-side clock** with controlled skew tolerance, and verify token/session validity independently.

**Never use `last_activity_at` to "refresh" `auth_time`**: doing so allows someone hijacking an actively polled session to keep a "fresh MFA" status indefinitely.

### 11.2. Checking Assurance and Time Simultaneously

```text
require session is valid and not revoked
require session belongs to right subject and application
require authentication_context comes from a verified source
require achieved_assurance satisfies required_assurance
require relevant_auth_time is not too old per policy
require authenticator/session not invalidated by recent incident
require subject has authorization for action/resource

if insufficient assurance or too old:
    require appropriate step-up / reauthentication
if revoked or disallowed by policy:
    deny
```

Do not combine claims from multiple unlinked events to manufacture higher assurance. If an operation requires both **AAL2** and **phishing resistance**, both conditions must be evaluated explicitly from authoritative info.

## 12. Where to Store Context and How to Keep Consistency?

| Approach | Benefits | Risks/controls needed |
| --- | --- | --- |
| **Server-side session store** | Easy to update, revoke, and check state per request | Needs multi-server consistency and access protection |
| **Cookie holding opaque session ID** | Client does not see auth context details | Session ID remains a bearer credential; needs proper `Secure`, `HttpOnly`, `SameSite` |
| **Signed self-contained token** | API can verify without querying store on every request | Claims can become **stale** until token expires; needs revocation/TTL strategy |
| **Authoritative IdP/RP context lookup** | Helps synchronize current state when needed | Latency, availability, authorization, and consistency |

### 12.1. What Changes During Step-Up?

A sound flow:

1. Verify the step-up event and bind it to the **exact user, session, and request**.
2. Store **auth_event_id, timestamp, assurance, and actual methods**.
3. Update the context of the **exact session** in a consistent operation checking current status.
4. Where needed, **rotate session ID** or reissue tokens with verified attributes.
5. Do not automatically elevate other sessions on other devices unless policy specifies.
6. Never reuse strong context after **revocation, logout, subject change**, or when a security event renders it untrusted.

### 12.2. Concurrency and Multiple Instances

Two requests can execute concurrently:

- Request A completes step-up and updates context.
- Request B uses stale context trying to change MFA.
- Request C revokes the session upon detecting suspected account takeover.

Allow/deny decisions must rely on **authoritative state at execution time**, not merely an earlier cached copy. Versioning, conditional updates, transactions, or appropriate consistency policies can be used. **Revocation** must never be overwritten back to "active" by a late-arriving step-up request.

### 12.3. Clock Skew and Time Bounds

- Use timestamps with explicit timezones (UTC) and synchronized server clocks.
- Reject claims with future timestamps or outside permitted skew; never silently accept arbitrary times.
- Distinguish **small leeway for clock skew** from **extending authentication age**.
- If no qualifying event can be identified or data is missing, **do not default to high assurance**; require additional authentication or deny per policy.

## 13. Threat Model for Authentication Context

| Threat | Failure mode | Defensive control |
| --- | --- | --- |
| **Replacing `auth_time` with `iat`** | New token makes stale MFA look brand new | Separate timestamp semantics, check freshness from auth event |
| **Trusting client-asserted `amr/acr`** | Client sets `acr=high` itself | Only use data from verified tokens/sources and trusted mappings |
| **Account/session mix-up** | Account A's step-up applied to session B | Bind issuer/subject/session/request and state |
| **Forged or replayed OIDC/SAML token** | RP accepts untrusted claims | Signature, issuer, audience, nonce/state/InResponseTo, expiration |
| **SSO downgrade** | RP grants AAL2 access with AAL1 context | Mandatory assurance mapping, require step-up or deny |
| **Stale session** | Session unexpired, but MFA from hours ago | Check age of qualifying event per action |
| **Session hijacking** | Cookie/token stolen after MFA | Cookie protection, timeouts, revocation, step-up, and endpoint security |
| **Session fixation** | Pre-auth session ID elevated in place | Rotate ID on login/step-up, isolate old privileges |
| **IdP logout while RP session remains** | SSO and app states out of sync | Proper logout/revocation, RP session limits, monitoring |
| **Recovery bypass** | Changing authenticator via weak channel gets "MFA" context | Protect enrollment/recovery, do not auto-elevate assurance |
| **Stale token / cache** | API keeps accepting old privileges post-revocation | TTL, revocation, policy checks, and state synchronization |
| **Log abuse** | Tokens, IDs, or behavioral data exposed | Data minimization, access control, secret masking, retention limits |

**Successful MFA does not prove every subsequent request comes from the legitimate account owner.** Session tokens can be stolen after login. Recording assurance accurately helps make decisions, yet **post-authentication access** must still be protected.

## 14. Auditing, Privacy, and Accountability

### 14.1. Events Worth Logging

- **Authentication succeeded/failed** with timestamp, IdP/verifier, and method category (no secrets).
- **MFA step-up/reauthentication**: requested level, verified level, policy/version, and outcome.
- **Session established/rotated/revoked**: session reference, reason, and time.
- **OIDC/SAML federation**: issuer, audience/client, verified context claims, assurance mapping result.
- **Sensitive action allowed/denied**: minimum requirement, authentication age used in decision, rule applied.
- **Enrollment/recovery/credential revoked**: events capable of altering trust in prior contexts.

### 14.2. Fields That Should Not Be Stored

Never log **passwords, active OTPs, TOTP seeds, recovery codes, private keys, PINs, biometric templates, session cookies, or raw access/refresh tokens**. User, device, and location identifiers should be limited per audit needs and data protection policies. **Protected request IDs/session references** can link events without exposing bearer credentials.

A good audit record must answer:

> "Who, in which session, authenticated by which method and when; which IdP/verifier confirmed it; which policy concluded the assurance level; and on what evidence was the sensitive operation permitted?"

Logging full personal data or behavioral traces is unnecessary to answer those questions.

## 15. Session Context and Identity Federation Testing Matrix

Only test with **authorized lab/staging accounts**. Generate test evidence; never use other people's tokens or secrets.

| ID | Test case | Expected result |
| --- | --- | --- |
| **T1** | Password login, account has enrolled MFA | Session is not labeled MFA/AAL2 merely due to enrollment |
| **T2** | Valid MFA, auth event matches account | Stores verified methods, timestamp, source, and assurance |
| **T3** | New token created without reauthenticating at IdP | New `iat` does not update `auth_time` |
| **T4** | RP session unexpired, auth event too old for sensitive op | Requires reauthentication/step-up |
| **T5** | RP requests strong `acr_values`, IdP returns weaker `acr` | RP does not grant privileges requiring strong level |
| **T6** | ID token lacks `auth_time` when policy needs freshness proof | Does not treat `iat` as auth time; step-up/deny |
| **T7** | `amr` contains `mfa` without trusted assurance mapping | Does not automatically infer AAL2/AAL3 |
| **T8** | ID token has invalid signature/issuer/audience | Completely rejects authentication claims |
| **T9** | OIDC callback has wrong state/nonce or replayed token | Rejects, does not create/modify session |
| **T10** | Step-up for subject A applied to session belonging to B | Does not elevate B's privileges/assurance |
| **T11** | Successful step-up, same account and session | Creates new auth event, updates right context and age |
| **T12** | Reauthentication succeeds, yet target's phishing resistance unmet | Denies or requires qualifying method |
| **F1** | SAML `AuthnInstant` old while assertion just issued | Does not treat assertion issuance time as MFA time |
| **F2** | SAML `AuthnContextClassRef` unfamiliar/unmapped | Does not automatically convert to high AAL |
| **S1** | IdP logs out while RP session persists per config | Enforces proper logout/revocation, TTL, and RP policy |
| **S2** | Session revoked while cached context remains strong | Revocation wins; never allow continuation from stale cache |
| **S3** | Session ID unchanged after privilege elevation | Test flags fixation risk; implement proper rotation |
| **S4** | Refresh token issues new access token without new MFA | Does not refresh authentication age |
| **S5** | Admin op called via API/mobile instead of web UI | Assurance/freshness policy enforced uniformly |
| **S6** | Concurrent step-up and revoke requests race | Late step-up request cannot restore a revoked session |
| **L1** | Inspect logs of authenticated session | No tokens, OTPs, secrets, or excess sensitive data |
| **L2** | IdP omits needed claim or is unavailable | Fallback/deny per policy, never defaults to high AAL |

### 15.1. Criteria for Passing

Verify **all** of the following:

1. **Responses and actual actions:** which sessions/tokens were issued, which actions were blocked.
2. **Authoritative data:** auth event, policy version, actual assurance, timestamps, and session state.
3. **Federation flow:** whether tokens/assertions checked signature, issuer, audience, expiration, and request binding.
4. **Consistency:** whether step-up, logout, and revocation take effect across multiple instances/APIs.
5. **Audit:** sufficient decision reasons without leaking secrets.

Simply seeing "MFA verified" in the UI **is insufficient** to prove the backend recorded and enforced context accurately.

## 16. Common Mistakes and How to Fix Them

| Misconception | Correct understanding |
| --- | --- |
| "`mfa_enabled=true` means the current session has MFA." | That is an account configuration attribute, not session evidence history. |
| "A new ID token means the user just logged in again." | `iat` and `auth_time` are different. |
| "Token is unexpired so MFA can be changed." | **Assurance and freshness** must be checked separately per action. |
| "`amr=["pwd","otp"]` always equals NIST AAL2." | Requires mapping and assurance of trusted methods, protocol, and policy. |
| "`acr` is a comparable number." | `acr` is a context identifier; meaning is set by the trust profile. |
| "Strong `acr_values` sent, so IdP definitely enforced it." | RP must inspect the returned result and act when unmet. |
| "SSO login success means every SP/RP meets the same AAL." | Each RP must evaluate source, mapping, and its own requirements. |
| "`last_activity_at` freshens auth time." | Session activity is not reauthentication. |
| "Low risk or familiar IP counts as a factor." | Risk signals do not replace authenticators. |
| "IdP logout means every app session is wiped immediately." | Requires logout/revocation mechanisms and RP session governance. |
| "Having AAL2 means no permission check is needed." | Assurance is **authentication**; permissions are **authorization**. |
| "Every API request with a token automatically knows MFA." | APIs need an authoritative context source and policy-based token/session validation. |

## 17. Scenario Exercises

### Exercise 1 — New Token, Old Authentication

A user authenticates with MFA at 08:00. The IdP issues a new ID token at 11:00 because the user opens another SSO app, with no reauthentication step. The RP requires strong authentication within a recent interval defined by internal policy. Identify which timestamp must be used and why `iat` cannot substitute.

### Exercise 2 — Account Has MFA, Session Lacks MFA

An employee has three registered authenticators, yet their login to the app used only a password. The API sees `mfa_enabled=true` and allows issuing a privileged API key. Identify the bug and an alternative context model.

### Exercise 3 — OIDC `amr` and `acr` Do Not Share Meaning

An IdP returns `amr=["pwd","otp"]` and `acr="urn:example:basic"`. The RP requires a strong context agreed upon by both parties. List the questions to ask before granting access, and the outcome when actual claims fall short.

### Exercise 4 — Step-Up for the Wrong Subject

A user has two accounts logged in on the same browser. A step-up flow completes for Account A, yet the callback attaches to Account B's session. Design the binding conditions that must be verified.

### Exercise 5 — App Session Outlives IdP Session

The IdP revoked a session due to a lost security key, yet the RP app still has a 12-hour session. Explain why this can happen and propose sensible logout/revocation, session lifetime, and step-up governance.

### Exercise 6 — SAML and AAL

A SAML assertion has `AuthnInstant` and `AuthnContextClassRef`, yet the SP maps an unfamiliar string straight to AAL3. Point out the mistake and how to build a responsible mapping table.

### Exercise 7 — MFA Change Operation

An account has an AAL2 session created early in the morning, but now requests changing the recovery email. Design an evaluation flow checking **freshness**, **assurance level**, **phishing-resistant method** (if policy requires), **permissions, and session state**.

### Exercise 8 — Logs and Secret Protection

Create an audit event template for a step-up step: timestamp, subject reference, issuer, achieved context, policy, decision, and session reference. List data **that must not be logged**, and how to correlate events during investigation.

### Self-Assessment Questions

1. How does an authentication event differ from an active session?
2. How do `auth_time`, `iat`, `exp`, and `last_activity_at` differ?
3. Why does "MFA enrolled" not prove a session achieved MFA?
4. What is `amr`'s role, and why does it not determine AAL by itself?
5. How does an RP interpret `acr` properly?
6. Which components of an ID token must an RP validate before using claims?
7. What do `max_age` and `acr_values` request; what must the RP verify on return?
8. Which functions do SAML `AuthnInstant` and `AuthnContextClassRef` correspond to?
9. Why does a new access token from refresh not mean fresh MFA?
10. When is step-up required even though the session cookie is still unexpired?
11. Why must step-up bind to the exact account, session, and request?
12. Does revoking a credential or IdP session automatically revoke all RP sessions?

## 18. Suggested Answers and Evaluation Criteria

**Exercise 1:** Use the **actual authentication timestamp meeting the assurance level** (`auth_time` or IdP-confirmed context); `iat` is only when the new token was issued. If not fresh enough, require reauthentication/step-up.

**Exercise 2:** "MFA enabled" is an account attribute. The API needs the **session-specific authentication context**, including verifier-accepted methods, assurance, and auth time; grant access only after meeting policy.

**Exercise 3:** `amr` describes methods, `acr` identifies the agreed context class. The RP must have a trusted mapping from the IdP and verify actual context; if only `urn:example:basic` is present and insufficient, require step-up or deny.

**Exercise 4:** Check `issuer + subject`, client/redirect URI, `state`/`nonce`, login attempt, session, and pending action. Never update B's context using evidence meant for A.

**Exercise 5:** IdP sessions and RP sessions are managed separately. Revoking at the IdP does not invalidate RP sessions without logout/revocation protocols or re-evaluation mechanisms. Manage sessions, TTLs, permission bindings, and step-up for sensitive tasks.

**Exercise 6:** `AuthnContextClassRef` is not automatically equivalent to AAL3. The SP must agree on semantics with the IdP, validate the assertion, and verify that the class truly meets the assurance level's requirements.

**Exercise 7:** Check unrevoked session, matching subject, verified auth event, sufficient assurance level, freshness, and requirements like phishing resistance. If unmet, require reauthentication, create a new event, and only then allow changing recovery.

**Exercise 8:** Record event ID, timestamp, secure subject/session references, issuer, policy version, methods/assurance, and decision. Do not log OTPs, private keys, cookies, tokens, or biometric templates. Link audits using protected request IDs/event IDs.

**A passing answer** must identify **trusted authentication source**, **accurate timestamp**, **verified methods**, **substantiated assurance mapping**, **subject/session binding**, and **how policy is enforced at the RP/API**. Saying only "token is valid" or "MFA exists" is not enough.

## 19. Summary

To make sound post-MFA access decisions, a service must know **when the user authenticated, by which methods, and at what assurance level**. **Token issuance time** does not replace **authentication time**; assurance level is not inferred from having MFA enrolled; and an active session does not prove strong authentication remains **fresh enough** for every action.

In federated identity systems, OIDC can pass `auth_time`, `amr`, `acr`; SAML has `AuthnInstant` and `AuthnContext`. However, RPs should only rely on claims whose **source, signature, subject, and agreed assurance semantics have been verified**. For sensitive operations, the RP must check session state, assurance level, freshness, phishing-resistance requirements if any, and user permissions **simultaneously**; if insufficient, require **step-up or deny**.

A durable design connects **authentication event → session context → authorization decision → revocation and audit**. Only this chain of evidence gives the statement "MFA-authenticated session" verifiable meaning.

### References

- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): AALs, reauthentication, authentication, authenticators, and sessions.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): assurance level definitions and per-level conditions.
- [NIST SP 800-63B-4 — Session Management](https://pages.nist.gov/800-63-4/sp800-63b/session/): sessions, timeouts, and authentication re-evaluation.
- [NIST SP 800-63C-4 — Federation and Assertions](https://pages.nist.gov/800-63-4/sp800-63c.html): identity federation, assertions, and IdP/RP boundaries.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): `auth_time`, `amr`, `acr`, `max_age`, `prompt`, ID tokens, and validation checks.
- [RFC 8176 — Authentication Method Reference Values](https://www.rfc-editor.org/rfc/rfc8176): registry and authentication method semantics for `amr`.
- [OASIS SAML 2.0 Core](https://docs.oasis-open.org/security/saml/v2.0/saml-core-2.0-os.pdf): `AuthnStatement`, `AuthnInstant`, `AuthnContext`, and assertion conditions.
- [RFC 9470 — OAuth 2.0 Step Up Authentication Challenge Protocol](https://www.rfc-editor.org/rfc/rfc9470): API mechanism for signaling required authentication elevation.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): reauthentication and login controls.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session lifecycle, rotation, timeouts, and revocation.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): MFA, step-up, factors, and recovery.
