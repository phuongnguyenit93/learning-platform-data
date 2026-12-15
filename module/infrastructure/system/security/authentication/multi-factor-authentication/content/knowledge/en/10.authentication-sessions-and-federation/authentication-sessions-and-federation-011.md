# Distinguishing Logout, Session Revocation, and Authenticator Disablement

> **Chapter:** Authentication Sessions and Identity Federation  
> **Scope:** `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION` — understanding the nature of multi-factor authentication (MFA), related factors, and how to maintain assurance levels during access. This is **general information security** knowledge, independent of programming languages, operating systems, or service providers.

## 1. Three Operations That Look Similar Yet Yield Very Different Outcomes

An employee signs in with a password and FIDO2 security key to access two applications via Single Sign-On (SSO). At the end of work, they click **Log out** in the first application. Later they discover they lost the security key and ask support to **disable the key**. Finally, an administrator spots an unfamiliar sign-in session and selects **Revoke all sessions**.

These three actions **are not equivalent**:

- **Logout/sign-out** aims to terminate an active session, usually initiated by the user, and may affect only one application or one browser.
- **Session revocation/termination** is a system decision rendering **one or more issued sessions no longer acceptable**, even if the session holder never clicked logout.
- **Authenticator disablement/revocation** renders **a bound authenticator/credential unusable for future authentications**. This action **does not inherently terminate previously created sessions**.

In federated identity systems (federation), additional layers exist: sessions at the **Identity Provider (IdP/OpenID Provider)**, sessions at each **Relying Party (RP/app)**, and **OAuth tokens** issued for API resources. Clicking Logout in one app does not guarantee all of these layers are revoked.

**Design principle:** every operation must state clearly the **affected target**, **scope**, **effective time**, **verifiable evidence**, and **what remains valid**.

### Learning Objectives

After this lesson, learners will be able to:

1. Describe the lifecycles of authenticators, authentication events, sessions, and tokens without conflating them.
2. Distinguish logging out of one session, logging out on all devices, admin session revocation, and disabling an MFA factor.
3. Explain why **clearing browser cookies** is not always sufficient to invalidate server-side access.
4. Distinguish **IdP** sessions, **RP** sessions, refresh tokens, and access tokens in SSO/OIDC/OAuth.
5. Evaluate the effectiveness and limits of **OIDC front-channel/back-channel logout**, **OAuth token revocation**, and **token introspection**.
6. Formulate policies for lost devices, leaked TOTP seeds, SIM swaps, or suspected session hijacking.
7. Explain why session AAL must reflect the **actual authentication event and its freshness**, not merely enrolled method names.
8. Write checklists and tests proving logout/revocation/disablement leave no security gaps.

## 2. Separate Security Entities Before Acting

| Entity | Who creates/maintains it? | What does it prove/handle? |
|---|---|---|
| **Account** | CSP/IdP or service | Subject, status, and bound authenticators |
| **Authenticator** | Device/token/app and CSP/verifier | Control of factor: TOTP seed, FIDO2 key, registered OOB number… |
| **Authentication event** | Verifier and IdP/RP | One check of evidence reaching a specific assurance level at a specific time |
| **IdP session** | Identity Provider | Continued interaction with IdP; can create SSO logins for other apps |
| **RP session** | Individual application | Lets user keep accessing the app without reauthenticating on every request |
| **Session cookie / session secret** | Session host issued to client | Proof of session possession, **not the original authenticator** |
| **ID token** (OIDC) | IdP/OP issued to client | Identity message of an auth event; not an API access key by default |
| **Access token** (OAuth) | Authorization Server | Authority to call API resources per audience/scope/expiry |
| **Refresh token** | Authorization Server | Authority to request new tokens per grant/policy; usually outlives access tokens |
| **Authorization** | Application and policy system | Permits specific actions; independent of whether the user authenticated |

A revoked authenticator **does not make an earlier access token vanish**. An expired access token **does not strip the user's security key**. An RP logout **does not necessarily delete the IdP session or other RPs**.

### 2.1. Trust Boundary Diagram

~~~mermaid
flowchart TB
    U["User and MFA authenticator"] -->|"Initial authentication"| IDP["IdP / CSP / verifier"]
    IDP -->|"IdP session"| IS["IdP session"]
    IDP -->|"OIDC assertion / token"| RP1["RP App A"]
    IDP -->|"OIDC assertion / token"| RP2["RP App B"]
    RP1 --> SA["RP A session/cookie"]
    RP2 --> SB["RP B session/cookie"]
    IDP --> AS["OAuth Authorization Server"]
    AS --> RT["Refresh token / grant"]
    AS --> AT["Access token"]
    AT --> API["Resource server / API"]

    X["Disable authenticator"] -.->|"Affects future auth"| U
    Y["Revoke RP A session"] -.-> SA
    Z["Revoke tokens"] -.-> RT
~~~

Dashed arrows mark **target entities**, not automatic propagation across all other entities. The IdP and Authorization Server may be the same system or separate components; ultimate behavior depends on architecture and federation contracts.

### 2.2. Distinguishing "Login Device" from "Authenticator"

A single phone can simultaneously hold:

- A **passkey** used for signing in.
- A **TOTP app** generating codes.
- A browser **session cookie**.
- A **refresh token** inside a mobile app.
- An unexpired **access token** calling APIs.

Losing a phone can therefore require **multiple actions**, not just "remove device from MFA list." Each entity has its own lifecycle.

## 3. Logout: Ending an Active Session

**Logout** is usually an event where the user or client software asks to end the current session. For web apps using session cookies, a typical safe flow:

1. User clicks **Log out** on the genuine application.
2. App identifies the session to terminate from the verified cookie/session secret.
3. **Server marks the session invalid**, or deletes the session record/key per design.
4. App clears browser cookies with matching attributes; reduces chance of reuse on that client.
5. Subsequent requests using the old session must be **rejected** on the backend.
6. If using SSO/OAuth, the system performs **additional logout/revocation steps required by policy**, without assuming they happen automatically.

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant RP as App / RP
    participant DB as Session store
    U->>B: Click Log out
    B->>RP: Logout with session cookie
    RP->>DB: Destroy active session
    DB-->>RP: Session no longer valid
    RP-->>B: Clear cookie and return logged-out page
    B->>RP: Another request carrying old session (if replayed)
    RP->>DB: Check status
    DB-->>RP: Revoked / inactive
    RP-->>B: Reject, require reauthentication
~~~

### 3.1. Clearing Cookies ≠ Server-Side Revocation

If an app merely issues a "delete cookie" instruction while **the session ID stays active in the server store**, a stolen copy of the cookie **can still be used**. Similarly, clearing app data or browser cache does not necessarily invalidate tokens on other systems.

OWASP recommends logout must **invalidate the session at least server-side**, while cleaning up client cookies/tokens. Depending on session storage, implementation may delete records, add to a denylist, or bump a state version—the acceptance criterion is **the backend rejects the old session secret**.

### 3.2. Closing a Tab/Browser ≠ Logout

You cannot rely on **closing a tab, quitting an app, or losing connectivity** to notify the server to cancel a session. Browser callbacks may fail to run when an app crashes, loses network, or is force-closed.

Needed controls:

- Easily discoverable **explicit logout**.
- **Inactivity timeout** and **overall/absolute timeout** enforced server-side.
- Protecting session secrets/cookies via secure channels, proper cookie flags, and anti-CSRF.
- Multi-session/device management policies and lost-device reporting mechanisms.

### 3.3. Logging Out of One Tab Can Affect Other Tabs

Multiple tabs on the same domain typically share cookies. When the server revokes the session bound to that cookie, other tabs using the same session **must also lose access** on their next requests. Yet the app must handle updating UI already open in other tabs; a tab showing previously loaded data cannot be "wiped from the user's screen" solely by a server revocation command.

**Never claim "all data wiped from every device"** merely because logout succeeded. Downloaded data, screenshots, and backups require dedicated data-governance policies.

## 4. Session Revocation: Actively Invalidating Existing Access

**Session revocation** transitions one or more valid sessions into an **unacceptable** state. It can be triggered by the user, an administrator, or a risk engine—not necessarily from the browser holding the session.

### 4.1. Common Scopes

| Scope | Example | What to verify |
|---|---|---|
| **Current session** | Log out of app on this machine | Current session ID is rejected |
| **Specific session/device** | "Log out unknown device" | Target session revoked; other valid sessions follow policy |
| **All account sessions at RP** | User clicks "Log out of all devices" in app | All RP sessions for the account are genuinely unusable |
| **All sessions at IdP** | Admin revokes SSO sessions | IdP rejects old IdP sessions; RPs must be handled separately |
| **Cross-application sessions** | Org-wide incident response | Mechanisms propagate logout to each RP/resource and track results |
| **Tokens/grants** | Revoke refresh token or grant | Cannot use that grant to get new tokens; check unexpired access tokens |

Revoking at **RP A** does not by default revoke at **RP B**. Revoking at **IdP** blocks new SSO logins, yet **RP A/B still hold valid local sessions** unless they receive/act on logout signals or check state.

### 4.2. Designing with a Stateful Session Store

A common model:

~~~text
Session record:
  session_id
  account_id
  created_at
  authenticated_at
  aal_achieved
  last_activity_at
  expires_at
  revoked_at
  identity_provider_session_reference  (if any)

When handling a request:
  - Validate session secret / session ID.
  - Check signature/format if format requires.
  - Check session exists and is not revoked.
  - Check expiry and inactivity/reauthentication policy.
  - Check permissions and account status for the action.
  - Reject if any mandatory check fails.
~~~

This is a logical model, **not literal code or a drop-in recipe**. Stateless-session systems still need revocation controls if "log out all devices" must take effect before token expiration.

### 4.3. Account-Wide Revocation and Concurrency

When concurrent requests run, define rules for **when revocation takes effect**:

- After recording `revoked_at` or bumping `session_version`, requests **starting checks past that point** must reject old sessions.
- In-flight sensitive requests should re-verify permissions/state before committing changes, rather than relying solely on initial check passage at request start.
- Nodes/regions must observe revocation status within an **acceptable, monitored latency**.
- If session caches live too long, "instant revocation" in the UI may **not immediately halt access** across every node.

**Do not promise instantaneous mid-flight interruption of actions already committed prior to revocation.** Goals must be framed around consistency models, latency bounds, and transactional checks.

## 5. Authenticator Disablement: Blocking Future Authentications

**Disabling/unbinding/revoking an authenticator** changes the state of a **factor bound to the account**. The CSP/verifier will no longer accept it to establish a **new authentication event**.

Examples:

- Disabling a leaked or untrusted **TOTP seed**.
- Removing a phone number used for **SMS/voice OOB** after an unauthorized SIM swap.
- Revoking a **push device** registration or old push credential.
- Removing a **WebAuthn passkey/security key** from valid credentials.
- Revoking leaked or misused **recovery codes**.

### 5.1. What Disabling an Authenticator Does Not Solve by Itself

| Action | Direct impact | What may still persist |
|---|---|---|
| Revoke TOTP seed | Codes from that seed can no longer create new MFA events | Already-issued session cookies, refresh tokens, access tokens |
| Remove WebAuthn key | Assertions from that credential rejected on new logins | Sessions created before removing the key |
| Remove SMS number | Number is no longer an OOB channel for account | Other device sessions; messages already sent via SMS |
| Disable push app | Old device can no longer approve MFA | Prior tokens/sessions and other MFA methods |
| Disable entire account | Restricts access depending on system, broader than one factor | Unexpired self-contained tokens if RP/API skips account-status checks |

**Disabling an authenticator is not "log out everywhere it was ever used."** During account compromise, you typically must combine **revoking sessions/tokens, securing remaining factors, account recovery, and reviewing unauthorized changes**.

### 5.2. Binding, Revocation, and Backup Methods

Per **NIST SP 800-63B-4**, the CSP must manage authenticator records bound to accounts and lifecycle events including addition, loss, theft, compromise, and revocation. Binding a new authenticator post-creation requires authentication at an appropriate level and notification independent of the binding transaction.

When a device is lost:

1. Assess which devices/secrets are affected and the likelihood of misuse.
2. Revoke that authenticator **at the service/verifier**, not merely by uninstalling an app on the phone.
3. Inspect issued sessions/tokens and revoke per risk assessment.
4. Enroll a new method using a qualifying backup authenticator or official **account recovery**.
5. Notify of changes, write audit logs, and check for anomalous events.

**Never let someone who only knows the password add a new phone number/key** for "quick recovery" if policy demands additional evidence. That can become an account-takeover backdoor.

### 5.3. Difference Between "Disable MFA" and "Disable One Authenticator"

- **Disable MFA requirement:** removes the multi-factor requirement from login policy. Without approved compensating controls, this lowers protection for many **future** sessions.
- **Disable one authenticator:** stops accepting a specific device or credential while still requiring **another qualifying MFA method**.
- **Disable account:** suspends or disables the account per policy, requiring management of existing sessions/tokens alongside it.

When a key is lost, the right choice is usually **revoking that exact key**, preserving the account's MFA requirement, and using a backup/recovery method. Never treat "deleting a lost factor" as a reason to drop the entire account to password-only.

## 6. SSO/Federation: One Person Can Hold Multiple Simultaneous Sessions

In federated identity, an **OpenID Provider (OP)/IdP** authenticates users, while **Relying Parties (RPs)** rely on that outcome to create separate sessions. There may exist:

1. **IdP session** — browser remains signed into the IdP.
2. **RP A session** — App A accepts its own cookie.
3. **RP B session** — App B accepts another cookie.
4. **Access tokens/refresh tokens** — used for APIs or minting further tokens.
5. **Bound authenticators** — still usable for future MFA.

### 6.1. Why Does Logging Out of App A Sometimes Let You Back In Without MFA?

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as RP A
    participant I as IdP / OP
    participant B as RP B
    U->>I: MFA auth succeeds
    I-->>U: Active IdP session
    U->>A: Visit A
    A->>I: Request auth via OIDC
    I-->>A: Login result/ID token
    A-->>U: RP A session
    U->>B: Visit B
    B->>I: Request auth via OIDC
    I-->>B: Result from active IdP session
    B-->>U: RP B session
    U->>A: Log out of A
    A-->>U: RP A session invalidated
    U->>A: Revisit A
    A->>I: Sign in via IdP
    I-->>A: May SSO back in if IdP session remains valid
~~~

**There is no automatic security flaw merely because the IdP allows SSO again.** That can be normal designed behavior. What matters is **what the application promises**: "Log out of App A" differs from "Log out of all services on all devices."

For shared machines or account-takeover incidents, policy may mandate **IdP logout and propagating logout to RPs**, plus token revocation. Actual protocols must be implemented, not merely relabeling UI text.

### 6.2. Local Logout, SSO Logout, and Global Revocation

| User-visible action | Typically affects | Does not guarantee by default |
|---|---|---|
| **Log out of A** | Local RP A session | IdP session, RP B, OAuth tokens |
| **Log out of IdP** | Session at IdP | Existing RP sessions without coordinated logout |
| **SSO logout in one browser** | RPs supporting logout protocol and receiving signal | Sessions on other devices or offline apps |
| **Log out of all devices** | Admin-implemented in-scope sessions/tokens | Unexpired self-contained access tokens if APIs skip revocation checks |
| **Disable MFA key** | Future evidence from that key | Previously created RP/IdP sessions |
| **Disable account** | Access per policy across checking systems | Unsynced tokens/cached permissions |

**Global logout is a distributed goal and process**, not a guaranteed single switch without cooperation from RPs, resource servers, and device platforms.

## 7. OIDC Logout: Protocols and State-Propagation Limits

OpenID Connect provides multiple logout mechanisms; components coordinate only if **IdP/OP and RPs both support, configure, and test them**.

### 7.1. RP-Initiated Logout

An RP can initiate logout at the OP via **RP-Initiated Logout** so the user intentionally exits the SSO session. This is not a blanket API to wipe every session on every device. The RP must still **destroy its local session** and determine which tokens/grants to revoke per policy.

### 7.2. Front-Channel Logout

The IdP/OP sends logout signals **through the browser (user agent)** to participating RPs. This can help close sessions across related apps, yet depends on browser state, tabs, cookies, cross-site policies, and connectivity.

If the browser fails to load the logout call for RP B, **RP B may retain its local session**. Never rely solely on browser redirects and declare "logged out everywhere."

### 7.3. Back-Channel Logout

In **OpenID Connect Back-Channel Logout 1.0**, the OP sends direct server-to-server requests to an RP's registered `backchannel_logout_uri`. The request carries a signed **Logout Token**, helping the RP identify which sessions to end. This depends less on the browser, yet still faces network failures, RP processing reliability, and retries.

~~~mermaid
sequenceDiagram
    participant U as User / admin
    participant OP as OpenID Provider
    participant RA as RP A
    participant RB as RP B
    U->>OP: Request end of SSO session
    OP->>OP: Mark IdP session inactive
    OP->>RA: Back-channel Logout Token
    OP->>RB: Back-channel Logout Token
    RA->>RA: Verify token, locate and destroy RP session
    RB->>RB: Verify token, locate and destroy RP session
    RA-->>OP: Processing result
    RB-->>OP: Processing result
~~~

### 7.4. Logout Tokens Must Be Verified Like Security Messages

Per the OIDC back-channel spec, RPs must check appropriate conditions, including:

- Signature, issuer (`iss`), audience (`aud`), issuance time (`iat`), logout event type in `events`, and specification requirements.
- Session ID `sid` and/or subject ID `sub` as supported by OP and RP; **never mix `sub` across two different issuers**.
- Preventing misprocessing or abuse of stale messages, e.g., idempotent repeat handling and replay policy per spec.
- Revoking only the **relevant RP sessions**, without arbitrarily wiping others' sessions.
- Rejecting invalid Logout Tokens rather than acting on arbitrary JSON posted to the endpoint.

**`sid`** helps pinpoint a specific session when provided/supported; **`sub`** can pinpoint all sessions for the same user at the RP under the `iss` context. Never treat matching `sid` strings across two IdPs as the same session.

**Never assume instant global logout.** If RP B is temporarily disconnected, callbacks may miss or retry; monitor delivery success rates, propagation lag, and policies for unresponsive RPs.

## 8. OAuth Tokens: Revocation Differs from Clearing App Sessions

OAuth commonly appears alongside OIDC yet carries distinct semantics. Separate token types clearly:

| Type | Role | Impact when terminating access |
|---|---|---|
| **ID token** | Reports authentication result to OIDC client | Not used as access token; deleting it does not destroy RP session |
| **Access token** | Authorizes resource server API access per scope/audience and expiry | Must determine if resource server rejects early or accepts until expiry |
| **Refresh token** | Mints new tokens without prompting user login immediately | Revocation stops minting new tokens from that grant/token per policy |
| **RP session cookie** | Lets RP app continue session | RP must terminate its own session |
| **IdP session cookie** | Lets OP recognize SSO session | Needs logout/termination at OP; does not revoke API tokens |

### 8.1. Token Revocation per RFC 7009

**RFC 7009 — OAuth 2.0 Token Revocation** defines an endpoint where clients ask the Authorization Server to invalidate unneeded tokens. Depending on token type and server policy, the call may affect tokens and their grant.

Specifically:

- **Revoking a refresh token** usually aims to stop issuing **new access tokens**.
- **Existing access tokens** may remain accepted by resource servers until `exp` if they validate tokens offline without checking revocation status.
- **Revoking an access token** takes effect when infrastructure supports token state, introspection, or propagation/denylist mechanisms.
- Never infer from "revocation request accepted" that every API in the ecosystem immediately stopped accepting prior tokens at that instant.

**Do not confuse stopping future token issuance with immediately blocking every request carrying an already-issued token.**

### 8.2. Self-Contained JWT Access Tokens and Revocation Lag

A **self-contained JWT access token** can be validated by an API using signature, `iss`, `aud`, `exp`, and scope **without calling the Authorization Server**. The advantage is performance and availability; the drawback is the API **does not automatically know** an account or refresh token was locked after the access token was issued.

Design options include:

- Short-lived access tokens paired with managed/rotated/revoked refresh tokens.
- Using **token introspection** or session/grant lookups at APIs for sensitive resources.
- Enforcing **denylists**, token versions, or session versions consistently updated/distributed.
- Using security/revocation event notifications to downstream services.
- Bounding cache TTLs and accurately stating the real architectural guarantee (e.g., "revocation takes effect within N seconds/minutes").

**Every option trades off** revocation latency, availability, performance, and data protection; deleting a record in one place never alters bits inside an already-issued JWT.

### 8.3. Introspection per RFC 7662

**RFC 7662** specifies a mechanism for resource servers to ask the Authorization Server about the **active status** of an OAuth token and related metadata. This lets APIs reject revoked tokens when infrastructure and access to the introspection endpoint exist.

Considerations:

- How long are introspection results cached? Caching `active` too long slows revocation.
- When the endpoint fails, how does the API handle **unverifiable** tokens? Sensitive resources must not assume active by default.
- Is metadata applied accurately for audience/scope/issuer?
- Is the introspection endpoint protected from unauthorized callers to avoid leaking token metadata?

**Do not treat `active = true` as proof the user just completed MFA.** Token validity and **authentication AAL/freshness** are different properties.

### 8.4. Offline Access and Revocation Scope

Some OAuth/OIDC deployments issue refresh tokens for **offline access**, letting apps keep running after the browser IdP session ends. OIDC Back-Channel Logout distinguishes refresh tokens with and without `offline_access` in its guidance.

Therefore, policy must clarify **when offline grants stay valid and when security incidents require revoking offline grants too**. Never assume logging out of a web session deletes all offline access; nor leave offline grants intact contrary to account-compromise runbooks.

## 9. NIST: Session Secrets, Lifetimes, and Reauthentication

Per **NIST SP 800-63B-4** (finalized July 2025), after an authentication event, a system may establish a **session** to avoid repeating MFA on every operation. Session continuity relies on a **session secret issued by the session host**, not re-submitting OTPs or FIDO2 keys on every request.

NIST explicitly states **a session must not be regarded as having a higher AAL than the authentication event that established it**. A live cookie does not automatically carry AAL3 merely because the account enrolled an AAL3 key.

### 9.1. Session Limits to Distinguish

| Concept | Meaning | What must not be inferred |
|---|---|---|
| **Overall timeout** | Time limit following successful authentication/reauthentication | Continuous activity grants infinite usage |
| **Inactivity timeout** | Maximum acceptable period without activity | Client-side clock alone guarantees enforcement |
| **Reauthentication** | Re-authenticating to confirm user presence/sufficient level | Refreshing the page counts as fresh MFA |
| **Authentication freshness** | Actual auth timestamp is close enough to the action | Newly issued session cookie means UV just ran |
| **Session termination** | Session secret is no longer accepted | Original authenticator was deleted from account |

**Limits in NIST SP 800-63B-4:**

| Level | Overall timeout | Inactivity timeout |
|---|---|---|
| **AAL1** | **SHOULD** not exceed 30 days | No separate mandatory cap equivalent to higher AALs |
| **AAL2** | **SHOULD** not exceed 24 hours | **SHOULD** not exceed 1 hour |
| **AAL3** | **SHALL** not exceed 12 hours | **SHOULD** not exceed 15 minutes |

`SHALL` and `SHOULD` carry distinct normative weight. Organizations referencing NIST must weigh legal mandates, risks, accessibility, and internal policies; summary tables do not replace full standard clauses.

When an effective timeout expires, the application must **stop accepting the session** per policy. Sensitive operations may demand **step-up** or stricter reauthentication than ordinary session limits.

### 9.2. Reauthentication Does Not Replace Revocation

Requiring users to reauthenticate on sensitive actions is a **freshness** control. It does not invalidate a stolen session on another device if that session remains valid.

Likewise, tightening MFA requirements for future logins is good, yet **does not automatically fix sessions/tokens issued during a takeover window**. Evaluate revoking sessions, tokens, and account state independently.

## 10. Decision Matrix: Which Action Is Needed in Each Situation?

| Situation | Log out current session | Revoke sessions/tokens | Disable/rebind authenticator | Additional measures |
|---|---|---|---|---|
| **User finishes work on shared machine** | **Yes** | Per SSO/RP policy, at least shared session | Unnecessary unless factor exposure suspected | Clear saved sensitive data per rules |
| **User clicks "Log out unknown device"** | Not necessarily | **Revoke unknown device's session** | If evidence shows authenticator on device exposed | Review audit and notify |
| **Session cookie theft suspected** | Logging out current session **is not enough** | **Prioritize revoking related sessions**, check tokens | Only if evidence shows factors affected | Investigate leak vector, secure endpoint |
| **Lost FIDO2 key, no sign of hijacked session** | Not necessarily | Assess based on device risk and related sessions | **Revoke exact lost key credential** | Register replacement key/valid recovery |
| **TOTP seed photographed/copied** | Useful yet **not enough** | Evaluate revoking suspect sessions/tokens | **Mandatory rotate/revoke leaked seed** | Audit login history |
| **SIM swap, OTP phone number hijacked** | Not enough | Evaluate revoking sessions/tokens and throttling transactions | **Stop trusting hijacked number**, rebind safely | Engage carrier, independent recovery |
| **Employee leaves organization** | Not enough | Revoke sessions, grants, tokens across scope | Revoke org-owned authenticators/credentials | Disable account, strip RP permissions |
| **IdP compromise discovered** | Not enough | Revoke IdP/RP sessions and tokens per incident plan | Assess impact on keys/bindings; avoid reckless wipes | Investigate, rotate signing keys if needed, verify trust |
| **Password change** | Policy-dependent | Consider revoking other sessions, especially if compromise suspected | Do not wipe all passkeys/TOTP by default | Notify, check for takeover signs |
| **User simply wants to exit App A** | **Yes, at A** | Revoke RP A session; IdP/other RPs per logout choice | No | Communicate logout scope clearly |

This is an **illustrative design matrix**, not an immutable rule for every industry. Privileged governance, laws, and specific platforms may dictate broader revocation scopes.

### 10.1. Do Not Substitute "Log Out Everywhere" for Incident Response

A "log out all devices" button may only clear **an application's session cookies**; it does not necessarily:

- Revoke a mobile app's refresh tokens.
- Invalidate unexpired API access tokens.
- Remove passkeys/TOTP added by an attacker.
- Terminate the SSO session at the IdP.
- Close sessions at other RPs lacking global logout support.
- Revoke access granted to third-party connected apps.

Emergency actions must follow the **actual token/session/authenticator map**, never button labels.

## 11. Runbook When Account Compromise Is Suspected

Signs of successful attacker login require handling multiple entities in risk-management order. Example workflow:

### Phase 1 — Isolate At-Risk Access

1. Confirm abuse indicators from reliable sources: unfamiliar IP/device, MFA changes, transactions, login alerts.
2. Place account/sensitive operations in appropriate restricted state **without destroying evidence**.
3. Revoke related **sessions and refresh tokens/grants** across identified scope; block unauthorized new sessions.
4. Identify access tokens that may persist due to expiry/cache; apply API controls like denylists/introspection if supported.
5. If federated, emit **IdP + RP logout** requests and track per-app outcomes.
6. Monitor ongoing anomalous actions; block incomplete sensitive transactions per procedure.

### Phase 2 — Protect Authentication Factors

1. Identify which authenticators were lost, copied, or bound without authorization.
2. Revoke **exact untrusted authenticators**, keeping sufficiently safe ones if policy permits.
3. If a TOTP seed leaked, issue a new seed via **secure binding**; simply deleting the phone app is insufficient.
4. If an SMS number suffered a SIM swap, stop sending recovery codes to it; use an independent channel.
5. If no qualifying factors remain, run formal **account recovery** per policy—no password-only bypass.
6. Notify of credential changes and revocations via appropriate channels.

### Phase 3 — Recover and Verify

1. Reauthenticate the legitimate owner with a sufficient method.
2. Audit session/device lists, grants, RP sessions, authenticator bindings, and recovery contacts.
3. Review changes to permissions, notification addresses, beneficiaries, transactions, and other sensitive data.
4. Verify old sessions/tokens/credentials **are genuinely rejected** on the backend.
5. Preserve evidence, complete incident report, and run root-cause analysis.

**Do not blindly disable all authenticators before having a recovery plan.** Sometimes doing so leaves the real user with zero recovery factors; other times severe risk demands stopping every factor immediately. Decisions must follow evidence, blast radius, and controlled recovery options.

## 12. Policies and Technical Mechanisms to Avoid "Paper-Only Revocation"

### 12.1. Identifying Events and Entities

To act precisely, the system needs at minimum the ability to locate:

~~~text
account_id              User / account
authenticator_id        Bound authentication factor
authentication_event_id Auth event, AAL, and timestamp
idp_session_id          Session at Identity Provider
rp_session_id           Session at individual application
token_id / grant_id     Issued OAuth token or grant
device_id               Device identifier if reliable and needed
revoked_at              Corresponding invalidation timestamp
reason / initiated_by   Reason and initiating actor
~~~

**Do not reuse the same `session_id` across every layer** unless the system has a unified mapping definition. OIDC `sid` is issuer-opaque; an RP's internal session ID may look entirely different.

### 12.2. Session and Cookie Controls

- Generate unguessable session secrets via cryptographic randomness.
- Use HTTPS/TLS; for cookies choose `Secure`, `HttpOnly`, `SameSite`, and proper `Path/Domain` scope.
- Enforce CSRF protection on state-changing, logout, and session-management actions.
- Rotate session IDs post-authentication/elevation where appropriate to mitigate session fixation.
- Enforce inactivity and overall timeouts **on the server**.
- Upon revocation, stop accepting all related sessions/session-ID versions, including IDs in transition windows.
- Never place OTPs, seeds, PINs, or real tokens in URLs, logs, support screenshots, or analytics.

### 12.3. Terminating Sessions and Tokens Must Account for Distribution

~~~mermaid
flowchart TD
    A["Account/session revocation request"] --> B["Identify scope: RP, IdP, tokens, device"]
    B --> C["Record revocation state in authoritative source"]
    C --> D["Distribute to RPs / resource servers"]
    D --> E{"Has each component stopped accepting?"}
    E -->|Yes| F["Log verification and effective timestamp"]
    E -->|No / unknown| G["Retry, restrict sensitive access, alert"]
    G --> E
~~~

If an RP or API temporarily loses connectivity, you cannot merely write `revoked_at` at the IdP and assume every system processed it. You need delivery models, retries, cache invalidation, and **evidence of propagation latency**. Particularly sensitive resources may require near-real-time status checks or suspending/restricting additional privileges.

### 12.4. Logout Policies Must Avoid Ambiguity

An interface should distinguish:

- **Log out of this application.**
- **Log out of SSO on this browser** (if supported).
- **Log out of all devices for this application.**
- **Revoke system-wide managed sessions and tokens** (conditional security function).
- **Remove/disable an authentication method** (sensitive action requiring reauthentication or recovery).

If a feature cannot guarantee the described scope, **never label it "log out everywhere"** when it actually clears only the current cookie.

## 13. Common Mistakes and Fixes

| Mistake | Consequence | Remediation |
|---|---|---|
| Clearing browser cookie without invalidating server session | Stolen cookies still work | Server-side revocation, replay tests |
| Closing tab treated as guaranteed logout | Session persists on server | Server-side timeouts and explicit logout |
| RP A logout advertised as full SSO logout | IdP/RP B retain sessions, can re-SSO | Separate scopes, implement OIDC logout where needed |
| IdP logout only, no signal to RPs | RP local sessions stay active | Appropriate back-channel/front-channel, monitor outcomes |
| Revoking refresh token only and claiming all APIs locked | Unexpired access tokens still work | Short TTLs, introspection/denylist, monitor propagation |
| API checks JWT signature only, skipping `exp`/`aud` | Out-of-scope or expired tokens accepted | Validate all claims and policy |
| Receiving OIDC Logout Token without checking signature/issuer | Vulnerable to forged messages | Verify Logout Token per spec before destroying |
| Removing FIDO2 key and assuming all sessions closed | Holder of session cookie keeps access | Combine session/token revocation when risky |
| Revoking sessions only while keeping leaked TOTP seed | Attacker uses seed to log back in | Revoke/rotate seed and valid recovery |
| Disabling account-wide MFA to replace one lost key | Weakens security for future logins | Revoke exact lost authenticator and bind replacement |
| Missing audits for MFA changes and revocations | Hard to investigate, cannot prove scope | Minimal audit with RBAC/retention |
| "Log out everywhere" while token cache stays active for hours | Violates security expectations | Define actual SLA/latency and test |
| Keeping all sessions on compromise-suspected password change | Signed-in attacker can continue | Policy revoking related sessions/tokens |
| Allowing unprivileged logout/revoke admin actions | Attacker disrupts users | Authorization, CSRF protection, and audit |

## 14. Acceptance Testing Matrix

### 14.1. Mandatory Test Cases

| ID | Scenario | Expected outcome |
|---|---|---|
| T01 | User logs out of current session at RP A | RP A backend rejects old session |
| T02 | Browser cookie cleared only while backend keeps session | Test reports **fail** if stolen cookie still accepted |
| T03 | Tab closed without logging out | Session not assumed revoked; timeouts match policy |
| T04 | Two tabs share session; Tab A logs out | New requests from Tab B are disallowed |
| T05 | RP A logs out while IdP session stays | Docs/UI accurately reflect re-SSO possibility |
| T06 | RP A logs out while RP B keeps session | Does not claim system-wide logout |
| T07 | User requests log out all devices at RP | All RP sessions within chosen scope are rejected |
| T08 | Admin revokes one session from unknown device | Only target session is revoked per policy |
| T09 | Account-wide revocation across caching nodes | Verify propagation latency and unreachable-node behavior |
| T10 | OP sends valid Back-Channel Logout Token to RP | RP locates and destroys exact session |
| T11 | Logout Token has invalid signature/issuer/audience | RP rejects without wiping anyone's sessions |
| T12 | Duplicate/retried Logout Token | Idempotent handling with no unintended side effects |
| T13 | Front-channel RP B misses logout | Monitoring/logging records incomplete scope |
| T14 | Refresh token revoked | Cannot mint new access tokens from revoked token/grant |
| T15 | Old JWT access token still within `exp` | Test verifies whether blocked early or lives until expiry |
| T16 | API uses introspection and token is revoked | Returns inactive or rejected per policy |
| T17 | Introspection unavailable | API never assumes unverified tokens active for sensitive resources |
| T18 | TOTP seed disabled | OTPs from old seed cannot create new authentications |
| T19 | FIDO2 key disabled | New assertions from removed credential are rejected |
| T20 | Factor disabled while old RP session persists | System recognizes **two separate layers**; compromise policy may demand revocation |
| T21 | Lost device holding sessions and refresh tokens | Revokes exact sessions/tokens, not just deleting passkey |
| T22 | SIM swap, OOB number hijacked | Stop accepting that authenticator, safe recovery, check related sessions |
| T23 | User holds AAL1 session while action needs AAL2 | Appropriate step-up; never auto-elevates AAL |
| T24 | Session hits overall or inactivity timeout | Backend rejects per applicable rules |
| T25 | Account disabled at IdP while API caches access token | Test measures remaining window and compensating controls |
| T26 | Sensitive requests run concurrently with revocation | No post-revocation policy-violating commits succeed |
| T27 | User adds new authenticator then revokes old one | Sufficient binding auth, verification, notification, and audit |
| T28 | Helpdesk asked to strip MFA knowing only PII | Refuses bypass request, routes to official recovery |
| T29 | "Log out everywhere" while offline app holds refresh grant | Scope clearly recorded and revoked per policy |
| T30 | Inspect logs | No OTPs, private keys, refresh tokens, or raw session cookies stored |

**Testing boundaries:** use only authorized accounts/test credentials; never try hijacking someone else's session. Synthetic cookies/tokens can be used in lab environments to prove backend rejection post-revocation.

### 14.2. Three Race Conditions to Test

~~~text
R1 — Logout vs. concurrent request:
  A submits logout.
  B prepares to edit account info.
  Expected: defined ordering/state rules;
            sensitive request must not commit illegally after revocation.

R2 — Revoke refresh token vs. concurrent refresh:
  A requests revoking token/grant.
  B uses that token to mint a new access token.
  Expected: atomic/consistent rules;
            no new tokens minted once revocation takes effect.

R3 — Disable authenticator vs. pending MFA challenge:
  A revokes credential/seed.
  B submits OTP/assertion from that credential.
  Expected: verifier rejects evidence once authenticator is revoked,
            following consistent decision ordering.
~~~

You do not have to halt every request the microsecond a revocation begins. Define commit points, latency bounds, in-flight request rules, and execution evidence to test accurately.

## 15. Practical Thinking Exercises

**Context:** a company has an IdP using passkey and TOTP MFA; three web RPs (A, B, C), a mobile app with a refresh token, and an API using short-lived JWT access tokens. An employee reports losing their phone, which held the TOTP app, an RP B session, and a refresh token.

### Tasks

1. Diagram all **authenticators, IdP/RP sessions, and tokens** that may reside on the phone or link to the account.
2. Distinguish the consequences of clicking **logout at RP B** vs. **revoking all sessions at the IdP**.
3. Distinguish the consequences of disabling the **TOTP seed** vs. revoking the **mobile refresh token**.
4. Explain why an unexpired JWT access token can persist after revoking the refresh token.
5. Choose the response order if the phone was merely misplaced with no sign of unauthorized access; then revise the decision if session hijacking is detected.
6. Design a new-authenticator binding path that avoids using a single password to strip MFA when multi-factor policy applies.
7. Identify when OIDC back-channel/front-channel logout should be used and how to detect if RP C missed processing.
8. Propose a policy for managing `offline_access` grants if the mobile app uses offline access.
9. Describe how an API can check revocation earlier than `exp`, noting the impact of caching.
10. Write acceptance criteria for **"log out of all devices"** with clear scopes and limitations.
11. Create three race-condition tests for logout, refresh token revocation, and TOTP disablement.
12. Build a notification and audit table per changed entity **without storing tokens/seeds**.
13. Explain why a session's AAL must rest on the authentication event and why freshness matters during step-up.
14. Propose a fallback method so the legitimate user can recover after losing their phone.
15. Analyze why **"Logout succeeded button"** is not proof the entire system stopped all privileges.

### Self-Check Questions

- How do logging out one session and revoking all sessions differ in target entity?
- If cookies are cleared on the device, can a stolen cookie copy still be used?
- Does disabling a FIDO2 key automatically destroy sessions previously logged in with that key?
- Can the IdP session continue after RP A logs out?
- Why might RP B still hold a session after IdP logout?
- Over which channel do front-channel and back-channel logout differ?
- Which info in an OIDC Logout Token must be verified before acting?
- Does revoking a refresh token guarantee already-issued access tokens become invalid immediately?
- Does an API using offline JWT verification know whether a token was revoked?
- Why does account recovery differ from disabling an authenticator?
- Can a session's AAL exceed the authentication event that created it?
- For a compromised account, why must **sessions, tokens, MFA factors, and permissions** all be reviewed?

**Passing criteria:** learners accurately pinpoint the **target, scope, and limits** of logout, session/token revocation, and authenticator revocation; understand RP/IdP SSO logout, JWT/offline access, and propagation risks; and propose response workflows alongside test cases.

## 16. Summary and Official Sources

**Three concepts must always stay separate:**

- **Logout** is a request to end the active session, usually initiated by the user with a defined local or SSO scope.
- **Session/token revocation** invalidates previously granted access per implemented mechanisms and latency.
- **Authenticator revocation** prevents a lost or compromised method/credential from being used in **future authentication events**.

For an account compromise incident, **multiple actions are usually needed together**. An RP logout does not inherently destroy an IdP session, a revoked refresh token does not inherently block already-issued JWT access tokens, and a removed MFA key does not inherently invalidate previously logged-in user session cookies.

**Official standards and guidelines:**

- [NIST SP 800-63B-4 — Session Management](https://pages.nist.gov/800-63-4/sp800-63b/session/): session secrets, logout, reauthentication, and session lifetimes.
- [NIST SP 800-63B-4 — Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/): managing authenticator binding, loss, compromise, and revocation.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): AAL1–AAL3 and actual assurance levels.
- [NIST SP 800-63C-4 — Federation and Assertions](https://pages.nist.gov/800-63-4/sp800-63c.html): IdP/RP federated assurance and federation session management.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): server-side logout, timeouts, cookies, and session fixation.
- [OpenID Connect RP-Initiated Logout 1.0](https://openid.net/specs/openid-connect-rpinitiated-1_0.html): RP-initiated logout.
- [OpenID Connect Front-Channel Logout 1.0](https://openid.net/specs/openid-connect-frontchannel-1_0.html): browser-based logout notifications.
- [OpenID Connect Back-Channel Logout 1.0](https://openid.net/specs/openid-connect-backchannel-1_0.html): Logout Tokens and server-to-server RP session destruction.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): mechanisms for revoking access/refresh tokens and related grants.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): checking active status of tokens at resource servers.
