# Distinguishing Application Sessions, IdP Sessions, and Federated Sessions

## 1. Opening Scenario: Does Logging Out of One App Mean Logging Out of All?

Mai signs in to the company identity portal using a passkey with user verification. Then Mai opens the HR app and the Finance app without re-entering a password. At the end of the day, Mai clicks **Log out** in the HR app, yet the Finance app keeps working. Mai reopens HR and signs straight back in without seeing an MFA screen.

This is **not necessarily a bug**: separate sessions may exist with their own owners, cookies, lifetimes, and revocation rules. If designers mistake them for "one single SSO session," the system can easily:

- Assume the user just performed MFA even though the IdP merely reused an old session.
- Assume logging out of one app automatically destroys sessions across every other app.
- Substitute a newly issued token's timestamp for the **actual authentication timestamp**.
- Fail to revoke the right sessions when a device is lost or an account is compromised.

This lesson belongs to the **Authentication Sessions and Identity Federation** chapter in the **Multi-Factor Authentication (MFA)** module. The knowledge applies to general security, independent of programming languages, operating systems, or vendors.

**After this lesson, you should be able to distinguish** application sessions (RP/SP), identity provider (IdP) sessions, and session contexts/relationships in federated systems (*federation*); explain login, SSO, reauthentication, logout, and revocation lifecycles; and identify which MFA information an application can trust.

## 2. Roles: User, RP, IdP, and Federation

- **User** (*subscriber/end user*): the principal wanting to access one or more applications.
- **Relying Party (RP)**: an application relying on another entity's authentication results to establish a session or grant access. In SAML, the roughly corresponding role is typically called **Service Provider (SP)**.
- **Identity Provider (IdP)**: a service that authenticates users and issues results/assertions that RPs are configured to trust.
- **Federation**: the trust relationship and mechanism for transferring identity/authentication results between IdP and RP. Commonly uses **OpenID Connect (OIDC)** or **SAML 2.0**.
- **Authenticator**: the means a user uses to prove one or more factors, such as a passkey, security key, or TOTP. These steps may occur at the IdP without the RP directly seeing passwords/OTPs.

**SSO (Single Sign-On)** is the experience where a user authenticated at one identity system can access multiple RPs without presenting full login evidence from scratch each time, per policy. SSO **does not mean** a single shared cookie across all websites or a global session that automatically terminates simultaneously.

### 2.1. Three "Session" Concepts to Distinguish

| Concept | Where maintained | Meaning | Example |
|---|---|---|---|
| **Application session (RP session)** | HR or Finance app | The user is considered signed in by that specific app, with its own permissions and lifetime | `hr_session` cookie on the HR domain |
| **IdP session (IdP/SSO session)** | Identity Provider | IdP records that the user authenticated and can reuse that state when another RP requests login | SSO cookie sent only to the IdP's domain |
| **Federated session context/relationship** | Information and bindings between IdP and one or more RPs | Link between the IdP auth event and RP sessions created from assertions; may carry an ID used for logout notices | `sid` per OIDC implementation, or `SessionIndex` in SAML |

**Terminology precision:** There is no universal requirement that every federation creates **an independent "third session" with its own cookie and timer**. In many architectures, a "federated session" is the **relationship and metadata linking existing sessions**, sometimes used for logout management. It differs from RP sessions and IdP sessions, yet **is not necessarily a single dedicated session object present in every system**.

### 2.2. Cookies, Tokens, and Sessions Are Not the Same Thing

A **cookie** may hold a session ID or protected session data; a **token** may be a login assertion or an API-calling credential. They can be used to **establish or retrieve a session**, yet do not inherently prove a unified session exists across the IdP and all RPs.

For example: an OIDC ID token confirms a login event to a client; the RP validates the token and then **creates its own session cookie** for the user. Once the cookie is issued, the RP typically does not re-verify the ID token on every request. The ID token expiring **does not automatically expire the application session**, unless policy and implementation link the two.

## 3. One MFA Event at the IdP Can Create Multiple Application Sessions

```mermaid
sequenceDiagram
    actor U as User
    participant HR as HR App (RP A)
    participant IDP as IdP
    participant FIN as Finance App (RP B)
    U->>HR: Open HR page
    HR-->>U: Redirect to IdP
    U->>IDP: Login + MFA per policy
    IDP->>IDP: Create/maintain SSO session
    IDP-->>HR: Valid OIDC/SAML result
    HR->>HR: Verify result, issue RP A session
    U->>FIN: Open Finance page
    FIN-->>U: Redirect to IdP
    IDP->>IDP: Check SSO session and policy
    opt No reauthentication required
        IDP-->>FIN: Auth result based on valid IdP session
    end
    FIN->>FIN: Verify result, issue RP B session
```

The diagram shows only the **logical sequence**, omitting every browser redirect or protocol token exchange. RP A's session is controlled by the HR app, RP B's session by the Finance app, and the IdP session belongs to the IdP. These three lifecycles can change **independently** without explicitly designed sync/revocation mechanisms.

### 3.1. Example Timeline

| Time | Event | Related sessions |
|---|---|---|
| **08:00** | Mai logs into IdP with MFA | IdP creates SSO session, records authentication timestamp |
| **08:05** | Mai opens HR app | RP A verifies assertion and creates HR session |
| **10:00** | Mai opens Finance app | IdP may reuse SSO session; RP B creates its own session |
| **12:00** | IdP session expires per policy | May not immediately affect still-valid RP A/B sessions |
| **13:00** | Mai still uses HR with valid HR cookie | RP A session remains active per HR's policy |
| **13:30** | Mai opens sensitive feature in Finance | RP B may require fresh MFA/step-up if needed |
| **14:00** | Mai logs out of HR | Usually terminates RP A session; IdP and RP B may stay active |

This is a **hypothetical example**, not default lifetimes from a standard. Specific IdP/RP policies, browsers, and actual logout mechanisms govern behavior.

## 4. Comparing Lifecycles and Responsibilities

| Question | Application session (RP) | IdP session | Federated session context |
|---|---|---|---|
| **Who creates it?** | RP after authenticating/verifying assertion | IdP after authenticating the user | Parties per protocol/implementation when establishing SSO |
| **What is it for?** | Letting the user use features of **one application** | Letting IdP recognize prior login and decide if reauth is needed | Linking events/sessions for SSO, logout, or federated session control |
| **Common evidence?** | Session ID/cookie or app session mechanism | SSO cookie/session record at IdP | Assertion, `sid`, `SessionIndex`, and correlation metadata if any |
| **Who manages lifetime?** | RP | IdP | Protocol, policies, and sync capabilities between parties |
| **Has MFA occurred?** | Only known if RP verifies trusted, fresh enough info | IdP knows actual authentication method and time | May convey part of assurance info; does not ensure RP enforces properly |
| **Where to log out?** | RP can terminate its own session | IdP can terminate SSO session | May send notices/coordinate across participating RPs |
| **Affects other apps?** | Not by default | Does not automatically terminate existing RP sessions | Depends on single logout mechanism, RP enforcement, and network state |

**A thought experiment:** If HR can still accept a valid cookie without contacting the IdP, then expiring the IdP's SSO session **cannot magically make the HR cookie vanish**. Cross-application logout/revocation requires **event-propagation protocols and RP enforcement** or a session policy that re-checks appropriately.

## 5. OIDC: How Federated Login Creates an RP Session

In systems using **OpenID Connect (OIDC)**, the IdP usually acts as the **OpenID Provider (OP)**, and the RP is an **OIDC client**. For web apps, a common flow is the **Authorization Code Flow**.

### 5.1. Logical Steps

1. User visits the RP without a valid session. RP initiates a login request to the IdP/OP.
2. RP generates anti-forgery/anti-replay and flow-binding parameters, such as **`state`**, **`nonce`** when used, and **PKCE** per design/applicable standard.
3. IdP checks **existing SSO session**. If missing, stale, or below RP-required assurance, IdP performs authentication/step-up per policy.
4. IdP returns an **authorization code** to the exact registered `redirect_uri`. RP/client checks `state`, exchanges the code at the token endpoint, and performs client/PKCE checks per flow.
5. RP verifies the **ID token** per OIDC: issuer, audience, trusted signature/algorithm, expiry, nonce if applicable, subject, and policy conditions.
6. RP creates its **own application session** with a secure session ID, stores verified info, and decides permissions per RP policy.

```mermaid
flowchart LR
    B[Browser] -->|RP A Cookie| RP[RP A]
    RP -->|OIDC authorization request| OP[IdP / OpenID Provider]
    B -->|IdP Cookie when visiting IdP| OP
    OP -->|Authorization code via browser| RP
    RP -->|Code + client/PKCE checks| OP
    OP -->|ID token / token response| RP
    RP -->|Create local session| S[RP A Session Store]
```

The diagram omits some browser redirects to emphasize **trust boundaries**. RP and IdP are typically on **two different hostnames**: the IdP cookie must never be copied to the RP as a session cookie. The RP must validate the assertion and **issue its own session**.

### 5.2. ID Tokens, Access Tokens, and Session Cookies Differ

| Value | Main purpose | Should not be used as |
|---|---|---|
| **ID token** | Assertion about a user authentication event, issued to a specific OIDC client | Bearer token to access arbitrary APIs |
| **Access token** | Credential to call a **resource server** per granted audience/scope/permissions | Automatic proof the holder just completed MFA |
| **Refresh token** | Request new access tokens per policy without user interaction every time | Proof of a new MFA event |
| **RP session cookie** | Retrieve RP-managed session on the RP's domain | IdP SSO cookie or credential valid across every RP |
| **IdP session cookie** | Maintain sign-in state with the IdP | Direct permission to access RP features without trust binding |

**Important:** A token issued at 11:00 may reflect an authentication event from 08:00. An **unexpired or newly issued ID token** does not guarantee **MFA was just performed**. Likewise, an expired access token does not automatically force the RP to delete the app session if the RP uses its own cookie mechanism; the RP must decide when to refresh tokens, block APIs, or require re-login.

### 5.3. Do Not "Trust a Token Merely Because It Has a Signature"

The RP must trust a **specific issuer**, check the token is meant for the **right client**, and bind results to the initiated flow; a valid ID token for client X must never be accepted as an ID token for client Y. In multi-IdP systems, prevent **mix-ups between issuers and callback results**. When checking access tokens, APIs must verify **audience**, scope, and permissions; never treat every JWT from the same IdP as authorized.

## 6. SAML: Assertions and SessionIndex Are Not Shared Cookies

In **SAML 2.0**, the IdP issues an **assertion** about the user and authentication event to the SP (application). The assertion may include an `AuthnStatement` stating details such as authentication time, authentication context, and when used, **`SessionIndex`** to reference the session in session-management/logout flows.

Illustrative field-meaning example, **not a complete XML assertion deployable in a real system**:

```text
SAML Assertion (descriptive)
  Issuer           = IdP trusted by the SP
  Subject          = user at the IdP
  Audience         = authorized receiving SP
  Conditions       = timing and audience conditions
  AuthnStatement:
    AuthnInstant    = time of authentication at IdP
    SessionIndex    = reference identifier for session management if present
    SessionNotOnOrAfter = bound beyond which session should not be used per SAML semantics if present
    AuthnContext    = authentication context/method per policy
```

The SP must verify **signature and trusted source**, audience, subject, conditions, request/response context, assertion replay protection, and required protocol checks. Afterward, the SP can establish its **own session** for the user.

**Three points never to confuse:**

1. `SessionIndex` is a **session reference value** in SAML, useful when coordinating Single Logout; **not** a cookie for logging straight into the SP.
2. `SessionNotOnOrAfter` in `AuthnStatement`, when present, carries SAML protocol meaning; **not synonymous** with all local sessions terminating immediately if the SP does not enforce/sync policy.
3. A SAML assertion being valid for presentation within a given window **does not mean the created SP session expires at the same instant**. The SP needs its own session and logout policies.

**Compared to OIDC:** Both OIDC and SAML let an IdP transfer authentication results to an RP/SP, yet **how assertions, session links, and logout are represented differs**. Never assume every `SessionIndex` maps directly to OIDC `sid` or that either always exists.

## 7. MFA Performed by the IdP: What Must the RP Check?

In federation, the RP typically **does not directly see** the fingerprint, password, or OTP code the user used at the IdP. The RP depends on **assertions and trust contracts** to know the assurance level of the authentication event.

| Info | Meaning | Common mistake |
|---|---|---|
| **`auth_time` (OIDC)** | Time the user was authenticated per IdP rules | Confusing with `iat` (token issuance time) |
| **`amr` (OIDC, if present)** | Declared authentication methods, per provider semantics/agreement | Assuming the string "mfa" guarantees phishing resistance |
| **`acr` (OIDC, if present)** | Authentication assurance class/context declared by the IdP | Thinking every IdP defines ACR levels identically |
| **SAML AuthnContext** | Authentication context per SAML and trust agreement | Treating every SAML assertion as equal to an MFA level |
| **RP Session ID/cookie** | Lets RP use an already-issued session | Thinking the cookie itself supplies a new authentication factor |

**Example:** A financial RP requires phishing-resistant MFA within a short window before approving a transaction. The IdP may have authenticated using password + TOTP in the morning; that is MFA, yet **not inherently phishing-resistant**, and the timestamp may be too old. The RP must determine whether the requirement is met based on **assurance semantics agreed by both parties**, not merely because the IdP issued a valid token.

### 7.1. Reauthentication and Step-Up

- **Reauthentication:** asking the user to re-present evidence to refresh the authentication conclusion.
- **Step-up:** requiring a stronger assurance level, e.g., from password/TOTP to a passkey or security key with user verification per policy.
- **Session refresh:** renewing or issuing a new token based on an existing session/refresh token; **not inherently** reauthentication.

OIDC provides parameters like `max_age`, `prompt`, and `acr_values` in appropriate scenarios. For instance, `max_age=0` aims to request reauthentication; when `max_age` is requested per OIDC, the RP must check **`auth_time`** in the returned ID token. Requesting `acr_values` **does not guarantee** the IdP will achieve the desired level: actual results and provider behavior must be verified.

In SAML, the SP can send requests regarding reauthentication or authentication classes per protocol/IdP capabilities, yet must also **verify the actual assertion**. Do not treat a redirect through the IdP page as proof the user performed fresh MFA if the IdP only used an existing SSO cookie.

### 7.2. RP Session Assurance Can Decay Over Time

An RP can record trusted assurance level and authentication timestamp, then check **per action**:

- Viewing internal news: valid RP session with appropriate permissions may suffice.
- Viewing sensitive profiles: verify assurance level and session risk.
- Changing recovery email or adding an authenticator: usually requires reauthentication close to operation time.
- Approving payment: may require step-up and confirming **specific transaction contents**.

**Never use a newly refreshed token's `iat` to reset the user's `auth_time`.** Those two clocks measure **two different events**.

## 8. Lifetimes and Termination Points of Independent Sessions

To design properly, examine **at least four clocks**:

1. **IdP session lifetime:** IdP may require re-login after idle/absolute limits per policy.
2. **RP session lifetime:** app independently decides expiry, renewal, or revocation of its session.
3. **Token lifetimes:** `exp` of ID/access tokens, refresh token lifecycles, authorization codes... have separate limits per type.
4. **Authentication event freshness:** `auth_time` or equivalent evidence, used to evaluate whether MFA/step-up is close enough to a sensitive action.

| Event | Typical direct consequence | What does **not** happen automatically |
|---|---|---|
| **IdP session expires** | Next auth at IdP may require re-login | Existing local RP sessions do not inherently become invalid |
| **RP A session expires** | RP A requires establishing a new session | Does not log out IdP or RP B |
| **Access token expires** | API rejects that token; client may need a new one | Does not kill IdP session or RP session |
| **Refresh token revoked** | Cannot use that token to obtain further access tokens | Already-issued access tokens may stay valid until expiry without other controls |
| **MFA too stale per policy** | Sensitive actions may demand reauth/step-up | Need not close sessions used for low-sensitivity tasks |
| **IdP changes privileges/account status** | IdP may stop issuing new tokens, emit events, or lock sessions | RPs holding local sessions may not know immediately without sync |

**Do not pick TTLs based on one source alone.** For example, an RP protecting financial data may set session lifetimes and reauthentication limits **shorter** than the IdP. Low-sensitivity apps can have different limits, yet still need revocation policies when accounts are locked or compromised.

### 8.1. "Remember Me" and "Trusted Device"

Depending on the vendor, device-remembering or MFA-prompt-reduction features may alter **challenge policies at the IdP** without automatically raising the assurance level of an authentication event. The RP must understand trusted claims emitted by the IdP. Never treat a "trusted device" cookie or remembered session as **a new MFA factor**.

### 8.2. Closing the Browser Does Not Always Mean Logout

Some cookies are session cookies, others are stored more persistently; browsers may restore sessions upon reopening. Reliable logout must **invalidate server-side** or apply proper revocation, rather than assuming closing a tab deletes cookies.

## 9. Logout: At RP, at IdP, and Across the Federated System

Three common logout scopes exist, with different guarantees:

### 9.1. Local Logout at One App

Mai clicks Logout at HR. HR invalidates HR's session record/cookie, clears app state, and blocks requests using the old session. **The IdP session may remain**, so if Mai reopens HR, HR redirects to the IdP and the IdP may sign Mai in automatically via its SSO cookie.

Thus, "just logged out and immediately got back in" **does not necessarily** mean HR forgot to revoke the old session. You must determine whether HR issued a **new session** via subsequent SSO or inadvertently kept accepting the old session.

### 9.2. Logout at the IdP

Mai logs out of the identity portal. The IdP terminates its SSO session. **RP A/B do not lose existing sessions by default**, unless RPs receive/process a logout signal, tokens are invalidated by design, or RPs expire/re-check independently.

If the goal is "logout from IdP = no longer able to access any app," the architecture must have a **mechanism propagating logout/revocation to RPs**, or sufficiently short session policies with state checks. Clearing the IdP cookie alone is not enough.

### 9.3. Single Logout (SLO) or Coordinated Federated Logout

Some systems support **logging out across participating RPs**. Examples:

- **SAML Single Logout:** uses protocol messages and session info like `SessionIndex` for one party to ask another to end a session.
- **OIDC Front-Channel Logout:** signals logout via the browser; depends on the browser's ability to receive/process requests and cookie policies.
- **OIDC Back-Channel Logout:** IdP sends a **logout token** over a server-to-server channel to the RP; RP verifies the token and locates related sessions to revoke.

**Important:** These mechanisms require **IdP/RP support, trust configuration, matching session identifiers, and error handling**. Not every system automatically has SLO, nor can it guarantee an offline RP revoked its session the instant the IdP sent the signal.

```mermaid
sequenceDiagram
    actor U as User
    participant A as RP A
    participant OP as IdP
    participant B as RP B
    U->>OP: Request logout at IdP
    OP->>OP: Destroy IdP session
    opt Configured SLO / back-channel mechanism exists
        OP-->>A: Session-related logout notice
        OP-->>B: Session-related logout notice
        A->>A: Verify, match, and revoke RP A session
        B->>B: Verify, match, and revoke RP B session
    end
    Note over A,B: If SLO absent/fails, RP sessions may live until own TTL
```

### 9.4. What Must the RP Do When Receiving a Logout Token?

For OIDC Back-Channel Logout, the RP must verify the **exact logout token per specification**, including issuer, audience, signature, valid timestamp/event markers, and other requirements; then match **`sid` and/or `sub`** per design to revoke the right sessions. Never take an arbitrary `sid` string from an unauthenticated request and arbitrarily wipe user sessions.

**Do not treat `sid` as a bearer access token.** It is a useful reference in federated session context, granting no API access by itself. Even with `sid`, the RP must map it accurately to local sessions (one federated relationship may correspond to multiple local sessions depending on design).

### 9.5. Logout and Revocation Are Not One Action

- **RP logout:** ends session at one application.
- **IdP logout:** ends SSO at the IdP; may trigger SLO depending on support.
- **Revoke refresh token:** blocks obtaining future tokens via that credential.
- **Revoke access token:** requires appropriate mechanism; self-contained tokens may stay valid until expiry if resource servers do not check revocation state.
- **Disable account:** requires policies affecting already-issued sessions and credentials wherever used.

Incident response must **enumerate every credential/session type to block**, rather than merely "clicking Logout" and assuming all SSO vanished.

## 10. Security Risks of Confusing Session Boundaries

| Risk | Core confusion | Mitigation |
|---|---|---|
| **Session fixation** | RP promotes old pre-auth session ID to full session post-SSO | Generate/rotate session ID securely on login or privilege elevation |
| **RP session hijacking** | Assuming IdP MFA protects all RP cookies | Cookie protection, timeouts, revocation, reauth for sensitive ops |
| **SSO session hijacked** | Assuming each RP detects compromised IdP session | Protect IdP, device controls, monitoring, and assertion issuance policy |
| **Stale MFA** | Substituting fresh `iat` for `auth_time` | Check real auth time, step-up when policy demands |
| **IdP/issuer confusion** | Checking JWT signature without verifying exact source/target | Check issuer, audience, flow binding, and issuer mix-up |
| **Token substitution** | Using one client's ID token as an API access token | Separate token types, audience, scope, and purpose |
| **SAML assertion replay** | Re-accepting old response or response meant for another SP | Check conditions, recipient, InResponseTo when applicable, anti-replay |
| **Unpropagated logout** | Thinking deleting IdP cookie logs out all RPs | Design SLO, TTLs, reconciliation, and RP-side revocation |
| **CSRF/login CSRF** | Failing to bind login callback to RP-initiated request | `state`/correlation, PKCE, nonce per flow, origin/CSRF checks |
| **IdP dependency without safe fallback** | On IdP error, RP grants sensitive rights via under-assured token | Fail closed for actions needing fresh MFA; dedicated recovery design |

### 10.1. Phishing-Resistant MFA Still Needs Session Protection

WebAuthn/FIDO2 prevents tricking users into presenting evidence usable on another domain via RP ID/origin binding. Yet afterward, the RP may issue a **session cookie**. That cookie can still be stolen by another path, such as device compromise or app vulnerabilities; when that happens, detection, blocking, and session revocation are essential.

An RP requiring high assurance must protect **both the federation flow and the local session**: verified IdP results, randomly generated session IDs, appropriate cookie attributes (`Secure`, `HttpOnly`, `SameSite` per context), CSRF and timeout controls, and reauthentication/step-up capability.

### 10.2. Multi-IdP or Multi-Tenant Designs

If an application accepts multiple IdPs, explicitly bind the **chosen IdP, actual issuer, client ID, subject, and tenant**. Never use matching display emails to auto-merge two identities from different IdPs. The `sub` subject is typically scoped **within the issuer**; the `(iss, sub)` pair is a more reliable identifier than a mutable email.

Mistakes in merging identities or checking tokens from the wrong tenant can create **cross-account authorization** flaws, even if each IdP enforces MFA properly.

## 11. Four Real-World Scenarios to Choose the Right Action

### Scenario A — Logged Out of HR, Reopened Without MFA

**Context:** Mai logs out of HR, then reopens it; the IdP still holds an SSO session and returns Mai straight to HR.

**Analysis:** If HR actually destroyed the old session and created a **new session after verifying a new assertion**, local logout may be working as designed. The system is simply using the **still-valid IdP session** for federated authentication. If the product goal is **logging out of all apps**, proper UX and IdP/federated logout mechanisms are needed—not just local logout.

**Checkpoints:** HR session ID before and after, old HR session status, new login event via IdP, reauthentication requirements when policy demands.

### Scenario B — IdP Session Expired, Finance Still Allows Dashboard View

**Context:** IdP expired the SSO session at 12:00, yet the Finance session remains valid until 15:00.

**Analysis:** This may be right by design. Finance relies on its previously created **local app session**; it need not call the IdP on every request. Still, Finance needs its own session limits, clear rules on which actions force contacting the IdP for reauthentication, and a way to receive/apply disabled-account signals when policy demands.

**Do not conclude:** once IdP expires, all Finance APIs must reject immediately; or as long as Finance has a cookie, large transactions can be approved without checking freshness.

### Scenario C — Money Transfer Requires Fresh MFA

**Context:** Mai logged into IdP with TOTP at 08:00, opened Finance at 10:00 via SSO; at 16:00 wants to approve a transfer. Finance receives a newly issued ID token, yet `auth_time` still reflects 08:00.

**Analysis:** Finance must check **freshness** and method level per policy. If fresh phishing-resistant MFA is needed near approval time, it must ask the IdP for appropriate **reauthentication/step-up** and inspect the result—never trusting new `iat` as proof. For critical transactions, **confirming transaction details** like beneficiary and amount may also be required.

### Scenario D — Offboarded Employee, SSO Locked Yet App Session Persists

**Context:** An employee account is disabled at the IdP. That person still holds an open, unexpired admin app session.

**Analysis:** The IdP stopping new assertions is insufficient if the app neither checks revocation status nor receives logout/security events. Needs **deprovisioning and session revocation workflows between IdP/RP**, SLO coordination if supported or timeout/state-check policies, plus revoking API/refresh tokens and associated roles.

**Checkpoints:** Scope of RPs that issued sessions, active sessions, unexpired tokens, account lock timestamp, and elapsed time from detection until apps stop granting access.

## 12. Incident Investigation: Where Must Revocation Happen?

**Assumption:** Security suspects the HR session cookie was stolen, with no evidence yet that the IdP or other apps were compromised.

Policy-driven investigation and response sequence:

1. **Confirm scope:** account identifier, safely referenced HR session ID, device, MFA/login timestamps, anomalous requests. Never copy real cookies or bearer tokens into tickets.
2. **Isolate suspected exposed session:** revoke the corresponding HR session or related HR sessions if needed; block sensitive actions until verified.
3. **Investigate root vector:** signs of cookie theft via device, browser/extension, app, or phishing relay? Any reason to suspect the IdP session was also compromised?
4. **Expand on evidence:** if the IdP session was hijacked, end the SSO session, require reauthentication, revoke necessary tokens, and trigger logout notices to supporting RPs.
5. **Check other RPs:** identify which apps hold active sessions, how to revoke them, and actions already taken; do not assume one logout resolves everywhere.
6. **Recover safely:** secure endpoint, update policy, notify account owner; verify new sessions are created at the right assurance level.

**What to avoid:** The moment an HR cookie leak is spotted, don't jump to saying "IdP MFA was broken"; conversely, never treat "IdP MFA succeeded" as a reason to dismiss session theft.

### Revocation Scope Matrix

| Evidence/suspicion | Where to consider action | Notes |
|---|---|---|
| Only HR cookie exposed | HR local session and user endpoint | IdP may still be safe, yet requires investigation |
| IdP SSO cookie exposed | IdP session, new assertion/token issuance, and related RPs | RPs may retain old sessions after IdP logout |
| Client refresh token exposed | Authorization server, refresh token family, and related access tokens | Already-issued tokens may remain unexpired |
| Account disabled | IdP, every RP/resource receiving permissions from the account | Requires deprovisioning and revocation where privileges are actually enforced |
| SAML SessionIndex or OIDC sid appears in logs | Assess necessity and metadata exposure | Reference IDs are not bearer tokens themselves, yet session metadata leakage should be minimized |

## 13. Self-Check Exercises with Solutions

### Exercise 1 — Which Session Ended?

**Prompt:** User logs out at RP A, yet RP B keeps working. IdP still holds an SSO cookie.

**Answer:** RP A's local session ended if implemented right. RP B and IdP have separate lifecycles. Logging out everywhere requires policies/mechanisms propagating events and verifying enforcement at RPs.

### Exercise 2 — Does a New Token Mean New MFA?

**Prompt:** IdP issues an ID token at 15:00 while `auth_time` is 09:00. An app requires MFA within the last 10 minutes.

**Answer:** Cannot rely on 15:00 `iat`. Must verify trusted `auth_time`/assurance and require reauthentication/step-up; a new token does not mean the user just presented factors.

### Exercise 3 — What Is SAML SessionIndex For?

**Prompt:** SP saves `SessionIndex` and uses that string as a cookie to open APIs.

**Answer:** Wrong purpose. `SessionIndex` is a reference aiding SAML session management, especially logout; it is not an access-granting credential. The SP must issue/manage its own session and protect APIs with proper sessions/tokens.

### Exercise 4 — RP Skips Audience Check

**Prompt:** App B accepts an ID token issued by the IdP for App A because the signature is valid.

**Answer:** This is a token validation flaw. B must check issuer, audience targeting **exact client B**, request context, and OIDC conditions; a valid signature does not authorize use across every app.

### Exercise 5 — Does IdP Logout Delete RP Cookies?

**Prompt:** User clicks IdP logout; the browser still holds HR's cookie and HR keeps accepting it.

**Answer:** Likely because HR manages local sessions independently and has not received/processed logout. Must configure SLO or appropriate revocation mechanisms, while evaluating HR's TTL and reauthentication requirements.

### Exercise 6 — One User, Multiple Providers

**Prompt:** Two IdPs both emit email `mai@example.test`. RP merges them into one account with admin rights.

**Answer:** Unsafe. Email is not an immutable identifier across issuers. RP should bind identity to **issuer and subject**, clearly specify account linking, tenant, and permission policies; never auto-merge purely by email.

### Exercise 7 — Fast SSO Yet Sensitive Feature Needs Reauth

**Prompt:** RP wants users not to enter MFA when viewing the dashboard, yet re-verify when adding a security key.

**Answer:** Maintain RP session for routine tasks per policy, while requiring **reauthentication/step-up at the IdP** with right assurance and freshness for sensitive changes. RP verifies results rather than treating an IdP redirect as sufficient.

### Exercise 8 — Back-Channel Logout Executed by Only Some RPs

**Prompt:** IdP sent logout events, yet an offline RP hasn't processed it; an admin claims all sessions were revoked immediately.

**Answer:** Insufficient evidence. Must track receipt/verification/processing status, retries/reconciliation per design, timeouts, and still-valid sessions. Federated logout **can partially fail**.

## 14. Checklist for Reviewing an MFA + SSO/Federation System

- [ ] Distinguishes **application session**, **IdP session**, and **federated session relationship/context**, without assuming a third global cookie/session.
- [ ] Knows which apps issue **their own session ID/cookie**, where stored, and how revoked.
- [ ] RP verifies **issuer, audience, subject, signature, expiration, and request correlation** of assertions/tokens.
- [ ] OIDC flows have appropriate controls like **state, PKCE, nonce**, redirect URI, and authentication policy.
- [ ] SAML flows check signatures, conditions, recipient/audience, request binding, and anti-replay per design.
- [ ] Never uses **ID token as access token**, or `SessionIndex`/`sid` as a bearer token.
- [ ] MFA assurance level comes from a **trusted source** with clear `acr`/`amr` or AuthnContext semantics.
- [ ] Checks **`auth_time`** when freshness is needed; never substitutes refresh/issuance time.
- [ ] Has **reauthentication and step-up** policies for sensitive actions, not relying solely on SSO cookies.
- [ ] RP and IdP have distinct **idle/absolute timeouts** and rules defined, without inferring one side's lifetime from the other.
- [ ] Local logout, IdP logout, Single Logout, and token revocation have clear scopes in UX and operations.
- [ ] If SLO/back-channel is implemented, RP verifies events and maps exact sessions; handles offline RP cases.
- [ ] Protects **RP and IdP session cookies**, rotates session IDs upon auth, defends against session fixation/CSRF.
- [ ] Can revoke sessions upon **lost device, employee offboarding, account lock, or suspected session theft**.
- [ ] Auditing correlates IdP sign-in, RP session issuance, step-up, logout, and revocation **without logging raw bearer tokens**.
- [ ] Tested at least four scenarios: **RP logout while IdP remains**, **IdP logout while RP remains**, **stale MFA**, **RP misses logout event**.

## 15. References and Conclusion

- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID token, `sub`, `auth_time`, `acr`, `amr`, `max_age`, nonce, and OIDC flows.
- [OpenID Connect Back-Channel Logout 1.0](https://openid.net/specs/openid-connect-backchannel-1_0.html): logout token, `sid`, `sub`, and server-to-server IdP-to-RP logout notification mechanism.
- [OpenID Connect Front-Channel Logout 1.0](https://openid.net/specs/openid-connect-frontchannel-1_0.html): logout via browser and client/browser dependency conditions.
- [OASIS — SAML 2.0 Technical Overview](https://docs.oasis-open.org/security/saml/Post2.0/sstc-saml-tech-overview-2.0.html): SAML federation, SP/IdP, assertions, and Single Logout.
- [OASIS — SAML 2.0 Core](https://docs.oasis-open.org/security/saml/v2.0/saml-core-2.0-os.pdf): AuthnStatement, AuthnContext, `SessionIndex`, and assertion conditions.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): assurance, reauthentication, and session lifecycle.
- [NIST SP 800-63C — Federation and Assertions](https://pages.nist.gov/800-63-4/sp800-63c.html): trust relationships, assertions, and identity federation controls.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): cookies, timeouts, session fixation, and revocation.
- [OWASP — OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): state/PKCE, tokens, callbacks, and OAuth trust boundaries.

The descriptions above are foundational knowledge. Real systems may support different SSO/logout styles; verify **IdP, RP, and protocol version capabilities** before promising system-wide logout or a specific MFA assurance level.

**Conclusion:** An **application session** is authority to continue using **one RP**, an **IdP session** is authentication/SSO state managed by the **IdP**, while a **federated session** is typically *the context or relationship* linking sessions and authentication events between both parties. They **do not automatically expire, refresh, or get revoked together**. Designing secure MFA + federation requires the RP to verify assertions, understand MFA level and freshness, manage its own local session, and implement scoped, verifiable logout/revocation.
