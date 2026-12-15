# Recovery Notifications, Old Factor Revocation, and Related Session Invalidation

A person loses their phone containing a TOTP authenticator app. After verifying their identity through the account recovery process, they enroll a new authenticator. The UI displays **“Recovery successful.”** However, if the app still accepts codes from the old seed, or login sessions on the lost phone remain valid, recovery has not truly severed the old device's access. Conversely, if the person requesting recovery is an attacker, replacing factors and terminating all the victim's sessions can become a way to **take over the account and lock out the rightful owner**.

Therefore, **account recovery** does not end with issuing a new sign-in method. A trustworthy process must coordinate three control groups:

1. **Recovery notifications** to sufficiently trusted channels so the account owner becomes aware and can react if they did not initiate it.
2. **Old factor revocation** for factors that are lost, suspected copied, replaced, or no longer trusted.
3. **Invalidation of related sessions and authorization artifacts** so old methods or hijacked sessions cannot maintain ongoing access.

This lesson belongs to the **Access Recovery** chapter of module **SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION**, aiming to **understand the nature of multi-factor authentication and related factors**. This is **general security knowledge**, independent of specific programming languages, applications, or identity providers.

**Learning objectives:** after this lesson, learners can design a safe recovery sequence; distinguish notifications from identity proofing; scope revocation accurately across authenticators, recovery codes, sessions, and tokens; handle distributed sessions and SSO federation; and test revocation outcomes rather than merely trusting success messages.

## 1. Three Concepts Easily Confused During Recovery

| Concept | Primary effect | What does it NOT do automatically? |
| --- | --- | --- |
| **Account recovery** | Verifies ownership and re-establishes valid access | Does not inherently revoke all old seeds, passkeys, sessions, or tokens |
| **Factor revocation** | Stops accepting a specific authenticator/secret for future auth | Does not automatically terminate sessions already signed in with that factor |
| **Session invalidation** | Causes related cookies/sessions/tokens to lose access per policy | Does not automatically stop an old authenticator from creating new logins if still active |
| **Security notification** | Helps the account owner detect changes and request support | Neither proves recipient consent nor serves as a revocation action |

Example: someone removes their old phone's TOTP. The server rejects any new OTPs computed from that seed, yet a previously issued session cookie may **still be accepted**. That is a state of **factor revoked, session unrevoked**.

Conversely, signing out all devices may block active sessions yet **fail to invalidate the old seed**. Anyone holding the seed and satisfying other login conditions can create new sessions.

**Core lesson:** verify **both future authentication capability and already-granted access rights**.

## 2. Threat Model: Device Loss Differs from Loss of Account Control

Before deciding revocation scope, assess the actual situation. Do not assign the same risk level to every “forgot MFA” request.

| Scenario | Risk assumption | Assessment direction |
| --- | --- | --- |
| **Phone broken, inaccessible** | May only be a loss of authenticator availability | Verify recovery, replace factor; evaluate sessions per policy |
| **Phone misplaced, holder unknown** | Device and sessions on device could be accessed | Revoke lost authenticator and device-linked sessions; consider broader scope |
| **Suspected copied TOTP seed or recovery code** | Others could generate OTPs or use backup codes | Revoke old secrets/codes, inspect sessions and post-login changes |
| **Recovery email compromised** | Notification and recovery channels readable/controlled by attacker | Never rely solely on that email to verify or notify |
| **Attacker signed in, added rogue passkey** | Persistence exists via new authenticator and sessions | Investigate all new factors, sessions, tokens, and security changes |
| **User intentionally swapping methods** | Usually shows no signs of intrusion | Execute with controls, protect old factor during appropriate transition window |
| **Manual support-assisted recovery** | Risk of social engineering and bypassing MFA policy | Independent identity checks, support RBAC, approvals, and audit |

Assets to protect extend beyond the login screen: **registered authenticators, TOTP/HOTP seeds, verification phone numbers/emails, recovery codes, session cookies, access/refresh tokens, OAuth grants, trusted devices, and admin permissions**.

Specifically, an attacker might **initiate fake recovery requests** to trigger notifications, deceive support, or pressure the victim into handing over codes. Thus notifications must clearly state request status and safe guidance, while **never replacing verification of authority to perform recovery**.

## 3. Secure Recovery State Flow

A sound workflow maintains dedicated state for the **recovery request**, rather than jumping straight from “form submitted” to “MFA replaced.”

~~~mermaid
flowchart TD
    A[Recovery request] --> B[Evaluate policy, identity, and risk]
    B --> C{Sufficient evidence and permitted?}
    C -- No --> D[Deny / extra verification / support]
    C -- Yes --> E[Recovery pending, notify trusted channels]
    E --> F{Anti-fraud or waiting period needed?}
    F -- Yes --> G[Review / restrict privileges per policy]
    F -- No --> H[Approve change]
    G --> H
    H --> I[Revoke affected old factors]
    I --> J[Invalidate related sessions/tokens]
    J --> K[Enroll and verify new factor]
    K --> L[New session with appropriate privileges]
    L --> M[Notify outcome, audit, monitor]
~~~

The diagram depicts **logical control ordering**, not a mandatory order for every technical transaction. Some systems enroll the new factor in a restricted state and then **commit the replacement and old revocation** through a controlled flow. What is unacceptable is **granting full privileges to the new factor while a suspected compromised old factor retains uncontrolled power**, or issuing success alerts when revocation has not actually taken effect.

### Critical Conditions

- **Pending requests** have an ID, account, purpose, expiration, and state; never arbitrarily reusable.
- **Recovery evidence** is verified per policy, not merely checking control of a new email/number entered by the requester.
- **Only authorized components** transition pending → approved/committed.
- **Pre- and post-notifications** have appropriate content, channels, and timing.
- **Revocation and re-issuance** handle errors/partial completion explicitly.
- **Restricted recovery sessions** must never turn into full-privilege sessions just by creating a new authenticator.

## 4. Recovery Notifications: Detection, Not Authorization

Notifications are a **detection and response** layer. They help owners recognize unauthorized requests or changes, even without access to their primary authenticator.

Distinguish at least three event stages:

| Timing | Notification purpose | Notes |
| --- | --- | --- |
| **When recovery request opens** | Warn that someone is attempting recovery | Do not claim factors changed before execution |
| **When change is approved or takes effect** | Indicate which factors/sessions will be affected | Clearly state safe reaction steps |
| **When completed or cancelled** | Enable reconciliation of final state | Never include seeds, OTPs, recovery codes, or tokens |

Not every system needs all three alerts across every channel. Frequency and content should weigh **action sensitivity, anti-spam, reachability, and privacy**.

### Notifications Cannot Prove Ownership by Themselves

If an attacker controls the recovery email, they can **read, delete, or reply to alerts**. Thus:

- Successful email delivery **does not prove the account owner received it**.
- Someone clicking a link in an email **does not inherently prove identity**, especially if the channel is suspected compromised.
- Silence over a period **does not turn a high-risk request into a valid one**.
- Notifying **solely the newly changed address** does not replace alerting via **still-trusted old channels**.
- High-risk recovery may require **independent verification, waiting periods, or enhanced approval**.

**Separate two questions:** *Who is authorized to execute recovery?* and *Who needs to know recovery happened?*

## 5. Choosing Appropriate Notification Channels and Content

Channels may include pre-verified old emails, registered apps/devices, internal security notices, contact phone numbers, or verified enterprise support contacts. Each carries its own risks.

| Channel | Benefits | Limitations |
| --- | --- | --- |
| **Old email** | Owner can spot recovery channel changes | Email may be hijacked or inaccessible |
| **In-session / in-app alerts** | Displays context and security history | Current session could be hijacked or about to be revoked |
| **Remaining trusted authenticator device** | Can reach an independent channel | Device lost or alerts could be spoofed |
| **SMS to old number** | Accessible to some user groups | SIM swap, porting, and lock-screen exposure |
| **Support / organizational contact** | Supports escalation and verification | Staff vulnerable to social engineering if process is weak |

**Priority rule:** use channels **established prior to the recovery request** with reasonable trust; never rely solely on a new channel provided by the requester.

### What Should Notifications Say?

- **Event type:** recovery requested, authenticator removed, email changed, sessions signed out, or recovery finished.
- **Timestamp** and affected app/account, appropriately minimizing personal data.
- **Actual status:** pending, approved, completed, or denied.
- **Impact:** which factor was replaced (non-sensitive description), which devices/sessions might require re-login.
- **If not you:** instruct users to open the official app/site themselves or contact verified support channels.
- **Never request:** reading OTPs, sending QRs/seeds, recovery codes, passwords, or approving push prompts initiated by others.

Avoid putting **links containing sensitive tokens** or takeover-capable data inside notifications. Status-page links should require appropriate authentication before security changes; guide users to **open known apps/sites directly** rather than trusting links in unexpected messages.

## 6. Avoiding Information Leaks and Harassment via Recovery

Recovery alerts can be abused if unauthenticated parties can trigger them in bulk.

### Three Risks

1. **Account enumeration:** overly distinct responses reveal whether an account exists.
2. **Notification bombing:** flooding SMS/email/push fatigues owners, numbs vigilance, or obscures genuine alerts.
3. **Social engineering:** attackers impersonate support and cite the recovery alert itself as proof that “the system is malfunctioning.”

### Controls

- On unauthenticated interfaces, use **responses that do not disclose account existence** where appropriate.
- Rate limit requests by account/source/behavior with anti-automation and monitoring.
- Coalesce or throttle identical notices without **suppressing critical alerts for active changes**.
- Provide a way to **reject/report unauthorized requests**, ensuring that button cannot itself become an account-takeover vector.
- Omit OTPs, overly privileged reset links, or excess PII from emails/SMS.
- Do not let support accept an “incident code” from an email as ownership proof if that code was not designed for verification.

**Curbing spam does not mean disabling alerts for critical security changes.** Design prioritization and responsible delivery throttling.

## 7. Factor Revocation: Know Exactly What You Are Revoking

An account can hold **multiple independent authenticators**. When revoking, identify the exact factor and its underlying secret/mechanism.

| Method | Object to revoke | Post-revocation verification |
| --- | --- | --- |
| **TOTP/HOTP** | Shared secret/seed and factor state | New OTPs computed with old seed are rejected |
| **FIDO/WebAuthn/passkey** | Credential ID/public key registration at RP | Assertions signed with revoked credential are rejected |
| **Push MFA** | Registered device/app and binding key or channel | Old device cannot approve new challenges |
| **SMS OTP** | Registered phone number/channel for MFA | Codes no longer delivered/accepted via old number |
| **Email OTP/recovery** | Email channel or recovery/verification authority | Old email ceases acting as recovery path if revoked |
| **Recovery codes** | Unused backup code batch or individual codes | Old codes unusable; new batch issued safely |
| **Backup authenticators** | Individual devices/credentials in enrollment list | Only targeted factors invalidated |

**Revoking a passkey at the RP** deletes/disables **the service's credential registration**—it does not automatically wipe synced passkey entries across user devices. Users may still see the passkey entry in their manager, yet **the RP must reject signatures from revoked credentials**.

**Revoking a TOTP seed** does not mean waiting for the current OTP window to expire. The old seed keeps generating future codes until the verifier stops accepting it.

### Do Not Accidentally Wipe Good Methods

If a user merely lost one security key while retaining a backup key, policy may revoke **only the lost key's credential** without forcing replacement of trusted keys. Conversely, if signs show an attacker added rogue credentials or compromised the entire account, consider revoking **all factors whose trusted origin cannot be verified** and requiring controlled re-enrollment.

## 8. Revocation Must Take Effect at the Verifier

A UI banner saying **“MFA method removed”** does not prove real revocation.

Required properties:

1. Each factor has a distinct **identifier and state**: pending, active, revoked, replaced, or equivalent.
2. Verifiers check **current state** before accepting OTPs, assertions, or push responses.
3. **Pending challenges** tied to a revoked factor are also cancelled or rejected.
4. Revocation propagates **consistently** across nodes, caches, and satellite systems.
5. **Restoring a database from an old backup** must never resurrect revoked factors.
6. Enrolling new factors requires proper **verification and binding**, never reusing suspected exposed seeds.
7. Revocation events are audited without logging seeds, OTPs, private keys, or recovery codes.

~~~text
factor_id: factor-EXAMPLE-04
type: totp
account_id: account-EXAMPLE
state: active
revoked_at: null

After revocation decision:
state: revoked
revoked_at: <timestamp>
reason: recovery_lost_device

Any subsequent verification:
  require state == active
  if not active -> reject
~~~

This example illustrates **business state** only, not a mandatory storage schema or system syntax.

### Concurrency Considerations

If an OTP check begins right as a factor revocation commits, the system must define the **effective cutoff point** and handle contention. Sensitive actions must **re-check assurance/permissions prior to execution** so a partially verified challenge never grants privileges violating policy.

## 9. Revoking Old Factors Does Not Automatically Close Active Sessions

After MFA login, services typically issue **session cookies or tokens**. Those artifacts often remain valid without re-prompting OTP on every request.

Suppose a lost phone holds:

- A TOTP app.
- A logged-in service app.
- One or more valid **refresh tokens**.

If only the TOTP seed is revoked, someone holding the phone **needs no new OTP** to keep using the existing session. Therefore, recovery workflows must separately decide **which sessions and tokens to invalidate**.

### Layers to Distinguish

| Object | Example | Meaning of revocation |
| --- | --- | --- |
| **Server-side session ID** | Opaque cookie pointing to session store | Session marked revoked or purged server-side |
| **Browser cookie** | Cookie carrying session ID | Clearing cookies in the current browser helps UX, **does not replace server-side revocation** |
| **Access token** | Short-lived API token or JWT | Needs corresponding expiration/revocation/session check |
| **Refresh token** | Token used to mint new access tokens | Must invalidate related refresh tokens, potentially entire token families |
| **Device sessions** | Mobile, desktop apps, other browsers | Locate sessions linked to the device or incident |
| **OAuth grants** | Third-party app authorizations | Do not auto-expire on TOTP change; evaluate separate revocation |
| **Remembered/trusted devices** | Device memory or MFA suppression grants | Clear trust if device is lost or suspected compromised |

**Do not confuse clearing a cookie in one tab with revoking all sessions system-wide.** Revocation authority lies with the service or authorization/session server governing token validity.

## 10. Scoping “Related Sessions”

Not every incident demands wiping every session, yet **never scope too narrowly** when real takeover indicators exist.

| Case | Minimum scope to evaluate | When to expand? |
| --- | --- | --- |
| **Lost phone holding only authenticator** | Credentials on phone, device sessions if any | When unsure if device holds other sessions/secrets |
| **Lost phone with logged-in apps** | Sessions/tokens on device and lost authenticator | Signs of unfamiliar logins, copied tokens, or security changes |
| **Suspected TOTP seed leak** | Seed, pending challenges, suspiciously sourced/active sessions | When unable to separate valid from rogue sessions |
| **Owner-requested recovery, no intrusion signs** | Sessions/methods replaced per policy | If industry policy or privilege tier demands full reauth |
| **Evidence of account takeover** | All user sessions, refresh tokens, rogue credentials, and grants | Expand to federated apps and other affected accounts |
| **Privileged policy change or admin revocation** | Privileged sessions/tokens revoked | If broad grants, extra tokens, or related service identities found |

**Risk-evidence-driven scoping:** for severe takeover suspicions, **signing out all sessions and revoking related tokens** is usually warranted. For controlled swaps lacking intrusion signs, trusted sessions may remain per policy.

Crucially, specify **which sessions stay, which close, and why**, rather than treating every “MFA change” identically.

## 11. Designing Session and Token Invalidation

### Server-Side Sessions

With cookies holding random IDs pointing to a session store, services can:

1. Identify sessions belonging to the target account/device or event.
2. Mark session IDs **revoked** or delete validity.
3. Ensure every subsequent request **checks current state**, not trusting cookies alone.
4. Close step-up/assurance elevations bound to revoked sessions.
5. Issue fresh post-recovery sessions with a **new session ID**, proper assurance level, and lifetime.

### Self-Contained Access Tokens

If APIs accept JWTs **without server-side state lookup**, old tokens remain valid until expiration even after recovery.

Options to assess:

- **Short-lived access tokens**; understand remaining exposure windows.
- **Introspection** or state checks when near-real-time revocation is mandated.
- **Denylists** by token ID or **session/account version** verified by resource servers.
- Revoking **refresh tokens/token families** to halt minting new access tokens.
- Blocking or throttling sensitive APIs based on incident/recovery state.

**Never promise “instant revocation” while resource servers accept unexpired offline JWTs without checking revocation state.** Designs must state acceptable revocation latency and mechanisms achieving it.

### Other Tokens and Sessions

Beyond login cookies, systems may hold:

- Third-party OAuth access/refresh tokens.
- Long-lived mobile or desktop tokens.
- Sessions in sister applications within the organization.
- Broadly scoped user-generated API tokens.
- Remembered-device grants and step-up permissions.

You need not revoke **every organizational service account** just because one user lost a phone. Yet inspect **grants issued under the affected identity or session**. For high-privilege incidents, investigation scope may widen beyond the initial account.

## 12. Recovery in SSO/Federation: IdP Differs from RP

In centralized sign-in, the **Identity Provider (IdP)** authenticates users while each **Relying Party/Service Provider (RP/SP)** may maintain **its own app session**.

~~~mermaid
flowchart LR
    U[User] --> I[IdP: account and MFA]
    I --> A[App A / session A]
    I --> B[App B / session B]
    I --> C[App C / session C]
    I --> R[Recovery: factor revocation]
    R -.->|Coordination needed| A
    R -.->|Coordination needed| B
    R -.->|Coordination needed| C
~~~

When revoking an authenticator at the IdP:

- The IdP stops accepting the old authenticator for **new sign-ins**.
- Current IdP sessions can be revoked per policy.
- RPs may **still retain local session cookies** or previously issued access tokens.
- Never assume changing MFA at the IdP **automatically** signs users out of every app.

### Appropriate Federated Controls

- Identify which apps must learn of **recovery, credential revoked, session revoked, or account compromised** events.
- Use supported, verified federation/logout/event mechanisms.
- With **OpenID Connect**, evaluate mechanisms like **back-channel logout** or compatible session/event methods.
- With **SAML**, evaluate **Single Logout** and SP session state; do not assume all SPs implement it fully.
- With OAuth, control token lifetimes and **token revocation** matching architecture.
- Each RP must still **revoke or re-verify its own sessions**, especially for sensitive resources.

**Do not confuse “user must redo MFA at IdP” with “all old RP sessions are invalidated.”** Test both outcomes independently.

## 13. Recovery Sessions Must Be Scope-Restricted

To let a user missing authenticators reconfigure factors, systems often need a **temporary recovery session**. This session passed some checks, yet **must not equate to a full login session**.

| Capability | Inside recovery session |
| --- | --- |
| View own recovery request status | Permitted after appropriate verification |
| Register replacement authenticator in approved flow | Permitted within controlled scope |
| View sensitive full-account data | Not by default |
| Export data, transfer funds, grant roles | Disallowed solely on recovery session |
| Mint broad API tokens | Not by default |
| View or export old seeds/QRs | No |
| Disable monitoring and alerts | No |

Upon successful recovery:

1. Verify **the new authenticator is genuinely enrolled and tested**, not merely requested.
2. Cut privileges of old authenticators/secrets slated for revocation.
3. Invalidate related sessions/tokens.
4. Issue a **new session ID** matching actual assurance; require full reauth before high-risk actions if needed.
5. Invalidate consumed temporary **challenges, links, and recovery sessions**.
6. Send completion notices and record audits.

If recovery used only email to create a new factor, **never infer** the new session equals phishing-resistant MFA. Enforce actual assurance policy matching the method used.

## 14. Preventing Concurrency Bugs and Inconsistent Revocation State

In distributed systems, recovery touches multiple stores and services. Subtle bugs occur:

- TOTP factor revoked in primary DB while another verifier caches **active**.
- OTP/push challenge issued pre-revocation, then accepted post-revocation.
- Session ID revoked while an API node caches privileged session state.
- Refresh token revoked while access token works by design.
- Two concurrent recovery requests add two new authenticators.
- Network retry duplicates factor creation or sends multiple “completed” alerts.
- Restoring an old backup **resurrects** revoked factors/sessions.

### Necessary Properties

**Clear effective cutoff:** know exactly when factors or sessions must be rejected. Systems need state synchronization or authoritative lookups matching allowable revocation latency.

**Atomic state transitions where possible:** approvals and revocations in the same store must avoid races. Across multiple services lacking shared transactions, build **stepped workflows, monitoring, safe retries, and partial-failure handling**.

**Idempotency:** repeating the same recovery request must never repeatedly add authenticators or re-run dangerous actions.

**Pre-sensitive-action recheck:** if auth passed prior to revocation, re-verify session/factor state per policy before committing transactions.

**Safe restores:** data restores must never accidentally reverse revocations; reconcile security events or consult an authoritative state log.

### Partial Revocation Failures

Do not send **“completely secure”** notices if critical session/token invalidation failed. Display **in-progress state**, retry safely, restrict sensitive features, and escalate to ops when needed.

## 15. Ordering Factor Replacement and Session Termination by Risk

There is a major operational distinction:

- **Device lost, no intrusion signs:** avoid locking the user out of their last path; enroll the replacement in a **controlled recovery session**, then revoke old factors and related sessions before granting full access.
- **Suspected takeover or exposed seed/session:** **restrict/revoke dangerous access early**, then allow enrolling new authenticators through a sufficiently strong recovery workflow.

No single ordering fits all systems, yet every workflow needs **non-negotiable invariants**:

1. Attackers cannot use the **revoked old factor** to sign back in.
2. Risk-identified sessions/tokens cease granting access per policy.
3. New factors activate only after **enrollment authority verification**.
4. No window exists where **untrusted old factors** and **attacker sessions** stay valid merely due to transition mechanics.
5. On interruption, the system lands in a safe recoverable state without **dropping MFA to finish**.

### Avoid Uncontrolled “Parallel Windows”

Some systems allow old and new factors to coexist to prevent lockouts. Reasonable during **planned replacement of a trusted old factor**, inappropriate when **the old factor is lost or suspected copied**. Specify explicitly **when only new is accepted and when old becomes invalid**.

## 16. Support Staff and Manual Recovery Workflows

When users have no authenticators left, manual support may be unavoidable—and a prime **social engineering** target.

### What Support Should and Should Not Do

| Activity | Policy direction |
| --- | --- |
| View metadata: active/revoked factors, timestamps | Permitted roles and need-to-know only |
| Guide user to self-initiate recovery | Permitted via official workflows |
| Ask user to read OTPs, send recovery codes/QR seeds | **No** |
| View/export TOTP seeds or private keys | **No** |
| Disable MFA after public-info questions | **No** |
| Recommend temporary lock on takeover signs | Allowed within policy/audit bounds |
| Approve high-risk recovery | Independent verification, RBAC, potential **dual control** |
| Revoke sessions/tokens upon confirmed incident | Via controlled tools/rights, audited |

### When a Requester Claims Ownership

Never treat **birth date, school name, public profile facts, or caller-supplied OTPs** as strong proof. Apply organization-vetted, risk-matched verification while avoiding leaking account states to unverified callers.

Support staff must lack an unverified **“full recovery button”** bypassing vetting/approvals, lest it become an MFA bypass.

## 17. Monitoring and Auditing: Proving Actual Revocation

A recovery log should not read merely **“request processed.”** Operations must know **which changes took effect**, on which resources, and what remains pending.

| Audit field group | Purpose |
| --- | --- |
| **recovery_request_id** | Correlate steps of the same request |
| **account/principal** | Identify affected account |
| **initiator and approval role** | Distinguish self-recovery from support-assisted |
| **risk/reason category** | Lost device, suspected seed leak, account incident |
| **factor IDs and states** | Track which factors were revoked/replaced |
| **Session/token scope** | Know affected devices, sessions, token families, or grants |
| **effective timestamp** | Check propagation lag or concurrent races |
| **notification channel/result** | Prove which channels the system attempted to alert |
| **recovery outcome** | Pending, rejected, partial, completed |
| **follow-up action** | Extra revocation, investigation, or manual support |

**Never log OTPs, passwords, TOTP seeds, provisioning QRs, recovery codes, session cookies, raw access/refresh tokens, or private keys.** Correlation fields like factor ID, token family ID, and request ID must be safeguarded so **they do not themselves become credentials**.

### Notable Alert Signals

- Recovery initiated right after login from unusual device/location.
- Changing recovery email/phone then immediately removing old MFA.
- Adding a new authenticator and minting high-privilege API tokens within a short span.
- Authentication attempts using a **revoked factor**.
- Refresh tokens from a **reported-lost device** continuing to be used.
- An RP still honoring sessions after the IdP emitted corresponding revocation events.
- Spikes in recovery requests/messages.
- One support agent handling multiple accounts in an anomalous pattern.
- Audit status saying **completed** while secondary systems still show **active**.

Alerts require **contextual evaluation**, not automatic fraud verdicts. However, a revoked factor succeeding at authentication is a severe bug requiring priority remediation.

## 18. Real-World Scenarios

### Scenario A — Lost Phone, Backup Security Key Remains

User loses TOTP phone yet holds a registered backup FIDO key. No signs of takeover.

**Handling:** use backup key per policy to verify recovery, revoke old phone's TOTP seed, review lost device's sessions, enroll new method, and notify trusted channels. No need to automatically wipe the still-safe backup key.

### Scenario B — TOTP Seed Sent in Support Ticket

User screenshots active TOTP setup QR and submits it into a ticket system readable by many staff.

**Handling:** seed risks long-term copying. Restrict exposure, **revoke old seed**, generate new seed securely, and audit sessions/account for abuse. Waiting for the current six-digit code to expire is insufficient.

### Scenario C — Recovery via Attacker-Controlled Email

Attacker owns recovery email and requests MFA replacement.

**Handling:** email is at risk of compromise, not strong independent proof. Require appropriate alternative checks and notify trusted channels, never assuming email link clickers are owners.

### Scenario D — TOTP Deleted Yet Phone Session Stays Alive

Server rejects OTPs from lost phone, yet mobile app holds valid refresh tokens.

**Handling:** revoke **device-linked tokens/sessions**, not just the factor. If self-contained access tokens exist, manage remaining validity windows per policy and resource-server state checking.

### Scenario E — Revoked at IdP Yet App Remains Accessible

IdP deletes authenticator and kills IdP session, yet finance RP app retains its own cookie.

**Handling:** implement coordinated RP session revocation and test each app. Never infer IdP actions immediately log out every linked app.

### Scenario F — Attacker Registered Rogue Passkey Prior to Recovery

Owner recovers access yet sees an unfamiliar passkey registered earlier.

**Handling:** do not just add the owner's new passkey. Audit/revoke rogue credentials, sessions/tokens, and recovery/delegation changes made by the attacker; consider full account investigation.

### Scenario G — Two Concurrent Recovery Requests

User opens two tabs: one creates a new factor, the other cancels the request. Both hit the server nearly simultaneously.

**Handling:** enforce state/version checks and atomic updates. Never allow a cancelled factor to become active or two full recovery sessions from one challenge.

### Scenario H — Lost Phone and No Old Channels Remain

User lost access to old email, phone number, and authenticator, needing support recovery.

**Handling:** apply defined manual recovery with commensurate verification, restricted rights, audit, and potential cooling-off/dual approval. Never strip MFA or treat control of a **new email** as strong proof.

## 19. Test Matrix for Notifications, Revocation, and Sessions

Use only **authorized test accounts, authenticators, and environments**. The goal is proving **revocation effectiveness**, not harvesting user secrets.

| Test scenario | Expected result |
| --- | --- |
| Valid recovery start | Pending request created with exact account, purpose, and TTL |
| Unverified user recovery request | Cannot arbitrarily change MFA or grant full session |
| Pre-recovery alert | States **pending** status, does not claim completion |
| Post-completion alert | States actual changes, leaks no codes/seeds/tokens |
| Recovery email changed | Alerts still-trusted old channel per policy, not solely new channel |
| Suspected compromised email channel | Email click not treated as strong sufficient proof |
| OTP generated from revoked TOTP seed | Rejected by verifier |
| Assertion from revoked passkey | RP rejects credential |
| Push response from revoked device | Rejected, even for previously issued challenges |
| Used/revoked recovery code | Cannot be reused |
| Pending MFA challenge of old factor | Cancelled or rejected past revocation point |
| Session cookie from lost device | No longer grants access within revocation scope |
| Revoked refresh token | Cannot mint new access tokens |
| Unexpired old JWT | Handled per expiry/revocation-state policy; never promise instant revocation without mechanism |
| Risky third-party app grant | Revoked per policy and effectiveness verified |
| Low-assurance recovery session | Blocked from exporting data, transferring funds, or creating privileged tokens |
| Two concurrent recovery requests | Cannot trigger conflicting stateful requests |
| Network-error retry | Idempotent; does not enroll unexpected extra factors |
| Restore pre-revocation backup | Does not resurrect revoked factors/sessions |
| RP retains separate session post-IdP revoke | Detected and handled per federation/logout contract |
| Log contains OTP, recovery code, cookie, or secret | Security test FAILS |
| Alert delivery fails while change took effect | Clear status/alert/retry handling, never falsely reports clean success |
| Revoked session has in-flight sensitive request | Rechecks permission/state; blocks policy bypass |

### Outcomes Tests Must Prove

**It is insufficient** if the UI says **“Factor removed”** or **“Signed out all devices.”** Prove that:

1. Verifiers **reject the old factor**.
2. Protected endpoints **reject related sessions/tokens**.
3. No recovery/fallback path grants access via revoked factors.
4. Affected subsystems and RPs **enforce revocation policy**.
5. Notifications reflect **actual state** without secrets.
6. Error handling, retries, backups, and concurrent requests **never undo revocation**.

## 20. Self-Assessment Exercises

**Exercise 1.** Distinguish the impact of **revoking a TOTP seed** from **revoking session cookies** on a lost phone. Why address both?

**Exercise 2.** A user receives “MFA changed” without initiating it. Describe safe actions to take and why **not to reply to the email with an OTP**.

**Exercise 3.** A recovery was verified solely via a new email supplied by the requester. Where lies the trust flaw?

**Exercise 4.** A passkey was removed from the RP's registry yet still appears in the device's passkey store. Should the RP still accept it? Why?

**Exercise 5.** An old JWT access token is checked completely offline by APIs and remains unexpired. What technical conditions are needed if the system promises instant post-recovery revocation?

**Exercise 6.** The IdP revoked MFA and the IdP session, yet an RP retains its own web session. Who manages the RP session and what coordination mechanisms might be needed?

**Exercise 7.** Choose appropriate revocation scopes for two scenarios: (a) planned phone replacement; (b) evidence an attacker added a rogue passkey and exported data.

**Exercise 8.** Why avoid marking **completed** while session revocation fails on a critical system? What is the right status reporting?

**Exercise 9.** Draft a recovery alert stating event type, timestamp, and how to report “Not me,” without OTPs, tokens, or auto-granting links.

**Exercise 10.** Support staff can inspect factor metadata, and a caller asks them to send the TOTP seed “to verify.” How should support respond and act?

**Exercise 11.** When two recovery requests use the same challenge, what state checks and atomic conditions are needed?

**Exercise 12.** Build a test matrix covering **revoked factor, lost device session, refresh token, pending challenge, recovery code, old email alert, and RP SSO session**.

### Key Conclusions to Reach

- Notifications **aid detection**, never proving the recipient is the account owner.
- Revoked factors cannot authenticate further; **already-issued sessions require separate handling**.
- IdP revocation **does not automatically guarantee** every RP closed its own sessions.
- Revocation scope must **match risk evidence**, ranging from a single device to the whole account.
- **Recovery sessions** are restricted privileges, not full-access sessions.
- Testing must prove **verifiers/APIs actually reject**, not just inspect UI state.

## 21. Recovery Acceptance Checklist

- [ ] Distinguishes **lost device, lost seed, compromised email, compromised account, and voluntary swap**.
- [ ] Recovery requires risk-matched identity evidence; never relies solely on public info.
- [ ] Recovery requests carry IDs, TTLs, states, and anti-reuse mechanisms.
- [ ] Notification channels are chosen by **pre-recovery** trust, not solely new channels.
- [ ] Notifications reflect actual pending/completed states and how to react if unauthorized.
- [ ] Never treats notification links/clicks as ownership proof overriding policy.
- [ ] Rate limiting and monitoring prevent notification bombing/account enumeration.
- [ ] Old authenticators have clear IDs and **revoked** state enforced by verifiers.
- [ ] Old TOTP seeds, passkey credentials, push devices, MFA numbers/emails, and recovery codes are properly scoped for revocation.
- [ ] Pending MFA challenges for revoked factors cannot continue to be used.
- [ ] Session IDs, access/refresh tokens, remembered devices, and OAuth grants are evaluated separately.
- [ ] For self-contained JWTs, revocation latency and how resource servers learn revocation status are explicit.
- [ ] Scope policy exists: specific device, session group, or whole account by risk.
- [ ] SSO RP/SP sessions handled via supported coordination mechanisms, never assuming IdP closes everything.
- [ ] Recovery sessions are scope-limited and consumed before issuing full sessions.
- [ ] New factors activate only after authorized enrollment and successful verification.
- [ ] Protections cover concurrent requests, idempotency, cache propagation, and partial-failure recovery.
- [ ] Restoring from backups never resurrects revoked factors/sessions.
- [ ] Manual support enforces RBAC, audits, anti-social-engineering, and appropriate approvals.
- [ ] Never logs OTPs, seeds, QRs, recovery codes, session cookies, or bearer tokens in logs/tickets.
- [ ] Audits show which factors, sessions, and systems were revoked and as of when.
- [ ] Tests confirmed old-factor logins **fail** and old-session requests **are rejected**.
- [ ] **Completed** notifications fire only when actual completion criteria are satisfied.
- [ ] Workflows exist to detect unauthorized recovery requests, restore owner access, and respond to incidents.

## 22. Summary

**Secure access recovery is more than just “enrolling new MFA.”** It requires managing three outcomes simultaneously:

- **Notifications:** owners learn of requests/changes with a response path if unauthorized, without treating alerts as identity proofing.
- **Old factor revocation:** verifiers stop accepting untrusted authenticators, seeds, or methods, including unfinished challenges.
- **Related session invalidation:** cookies, tokens, devices, and app sessions able to sustain unauthorized access expire or revoke per policy.

For isolated device loss, target specific factors/sessions. For takeover signs, be ready to **expand revocation scope**, inspect rogue credentials, OAuth grants, and federated sessions. Workflows must also handle **distributed failures, retries, backups, manual recovery, and notification states** to avoid inadvertently restoring attacker access.

**Core message:** *Recovery success is measured by old access properly severed within scope and the rightful owner holding secure methods again—not simply by a “Recover” button finishing.*

### Guiding References

- **NIST Digital Identity Guidelines (SP 800-63B):** authenticator lifecycle, recovery, session management, and assurance levels.
- **OWASP Multifactor Authentication Cheat Sheet:** recovery, factor changes, and preventing MFA bypass.
- **OWASP Authentication Cheat Sheet and Session Management Cheat Sheet:** reauthentication, sessions, revocation, and incident response.
- **OAuth 2.0 Token Revocation (RFC 7009):** token revocation mechanisms at authorization servers.
- **OpenID Connect Back-Channel Logout / supported logout mechanisms:** coordinated session closure in identity federation.
- **W3C WebAuthn and FIDO Alliance:** credential lifecycle management, enrollment protection, and authenticator verification.

In concrete implementations, check **current standard editions, organizational policy, IdP/RP capabilities, and legal obligations**. These diagrams, policy tables, and scenarios are training content, not rigid boilerplate to copy blindly to every service.
