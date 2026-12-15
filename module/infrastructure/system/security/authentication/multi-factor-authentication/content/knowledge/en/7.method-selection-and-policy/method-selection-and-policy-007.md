# Step-Up Authentication When Changing Info or Executing Sensitive Transactions

Someone who has successfully signed into an account can continue reading routine information without constantly re-verifying their identity. However, when they want to **change a recovery email, disable MFA, add a new login key, elevate admin privileges, change a payout account, or transfer a large sum of money**, relying solely on the initial login session may be insufficient. The session might have existed for hours, the device may currently be used by someone else, or the session cookie could have been stolen.

**Step-up authentication** is how a system **demands a higher or fresher level of identity proof** before allowing a risky action. The goal is not to make every action tedious, but to place a strong control **precisely when the consequences of the action increase**.

This lesson belongs to the **Method Selection and Policy** chapter of module **SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION**, aimed at **understanding the nature of multi-factor authentication and related factors**. The content covers **general security knowledge**, independent of any specific programming language, banking product, identity system, or application technology.

After this lesson, you will be able to:

1. Distinguish **step-up**, **reauthentication**, **MFA**, **action authorization**, and **transaction confirmation**.
2. Identify which operations require heightened authentication assurance based on impact, permissions, and risk signals.
3. Design a step-up flow with **explicit purpose, expiration, scope, policy re-verification, and replay prevention**.
4. Select appropriate methods, prioritizing **phishing-resistant MFA** for high-consequence operations.
5. Protect **changing emails, phone numbers, authenticators, account recovery, access rights, and transactions** from abuse of a hijacked session.
6. Test scenarios such as **mid-flight payload tampering, approval reuse, session hijacking, weak fallbacks, and lost authenticators**.

## 1. Distinguishing Concepts Before Writing Policy

| Concept | Question It Solves | Examples |
| --- | --- | --- |
| **Authentication** | How does the requester prove identity? | Password, security key, passkey |
| **MFA** | Are there at least two suitable categories of authentication proof? | Password + possession authenticator; cryptographic key with proper user verification |
| **Reauthentication** | Is current evidence too old or no longer trustworthy enough? | Requiring re-verification after a period of time |
| **Step-up authentication** | Does this action require a **higher or fresher assurance level**? | Requiring a FIDO key before changing security factors |
| **Authorization** | Does the user have permission to do that action? | Only administrators can grant admin roles |
| **Transaction authorization** | Did the user genuinely consent to the **exact action and specific details**? | Confirming recipient, amount, and transfer type |

**Reauthentication is not always step-up.** For example, asking to re-enter a password only refreshes knowledge evidence; if the action mandates a **phishing-resistant method**, re-entering a password is insufficient.

**Step-up does not mean always adding another OTP box.** The system can require a **stronger authenticator** or a **fresh verification** using a method that already meets the needed assurance level. What matters are the evidence type, assurance level, timing, and action scope.

**Authorization remains mandatory.** Someone authenticated with a FIDO key does not automatically gain the right to appoint themselves administrator. Step-up confirms who is acting, while authorization determines what they are **permitted** to do.

### A Scenario to Distinguish

A user signed in with a passkey this morning. In the afternoon, they want to change their recovery phone number:

- **Morning login:** provides initial authentication evidence.
- **Number-change policy:** classifies this as a sensitive action.
- **Step-up:** may require re-verifying with a registered authenticator.
- **Authorization:** confirms the user is allowed to change the number of **that exact account**, not someone else's.
- **Change confirmation:** clearly displays the new number and verifies control of the new number via an appropriate mechanism.
- **Post-action checks:** notifies the still-trusted old channel, logs the event, and evaluates the current session.

Each layer answers a different question; do not lump everything into "entered a valid code."

## 2. Why Can a Valid Login Session Still Be Dangerous?

After login, services typically issue a **session cookie or token** so users do not have to reauthenticate on every request. This is necessary for normal usability, yet it creates an important boundary: **active permissions at the current moment may not reflect the account owner's actual presence and intent**.

Scenarios to consider:

- The user logged in on a shared device and walked away.
- The session cookie was stolen via a vulnerability or compromised endpoint.
- A malicious tab or script running inside a legitimate page tries to trigger an operation.
- The user was tricked into confirming an action they did not truly intend.
- The session was created via a weak method and then accessed high-consequence features.
- The account is partially compromised; the attacker tries to change recovery channels or add an authenticator to **maintain persistent access**.

### Assets and Consequences

| Asset | Actions Needing Protection | Consequence if Abused |
| --- | --- | --- |
| **Account identity** | Changing recovery email/phone, password, MFA | Loss of account control |
| **Authenticators** | Adding, removing, disabling, or replacing authentication factors | Creates persistent backdoor for attackers |
| **Funds and assets** | Transferring money, adding recipients, changing payout accounts | Financial loss |
| **System privileges** | Elevating roles, creating tokens, granting access permissions | Privilege escalation or lateral expansion |
| **Sensitive data** | Bulk exporting, public sharing, permanent deletion | Data breach or loss |
| **Security policies** | Disabling logging, editing access rules, weakening defenses | Degrades defense/detection capability |

The common thread is that **the action's consequence can exceed the consequence of merely viewing a dashboard**. Hence, one strong authentication in the past does not necessarily suffice for every operation forever.

## 3. Threat Model for Step-Up Authentication

A model must identify who can bypass what and how. Central example: **an attacker holds an active session yet lacks the account owner's independent authenticator**.

~~~mermaid
flowchart TD
    A[Active session] --> B[Sensitive action requested]
    B --> C[Check permissions, action type, and risk]
    C --> D{Current auth fresh and strong enough?}
    D -- No --> E[Require appropriate step-up]
    E --> F{Proof valid and bound to request?}
    F -- No --> G[Deny / investigate / safe recovery]
    F -- Yes --> H[Re-check current action and data]
    D -- Yes --> H
    H --> I{Permissions and payload still valid?}
    I -- No --> G
    I -- Yes --> J[Execute exactly one action]
    J --> K[Log, notify, and monitor]
~~~

**Critical boundaries:**

1. **Session → request:** a valid session may exist without the account owner actively interacting.
2. **Request → policy:** clients must never self-declare an action as "low sensitivity."
3. **Policy → authenticator:** the required method must meet assurance requirements, not just any code.
4. **Approval → execution:** newly obtained proof must bind to the exact action and never be reused.
5. **Execution → account state:** must be logged, notified, and revocable when abuse is detected.

Never rely solely on JavaScript or UI dialogs to block actions. **The server executing the operation must verify policy before committing changes**, even when a client sends requests directly outside the normal UI.

## 4. Classifying Actions by Consequence and Assurance Level

A good policy usually starts with an **action catalog**, rather than a blanket rule like "ask for an OTP on every login."

| Category | Examples | Reference Policy |
| --- | --- | --- |
| **Routine** | Viewing lists, changing UI settings, reading non-sensitive content | Valid session and authorization; usually no need to re-prompt each time |
| **Low-risk profile edits** | Changing avatar, display preferences | May require reauthentication if session is anomalous or very stale |
| **Security info changes** | Changing email, recovery phone, password, MFA | Mandatory step-up with trusted registered authenticator; verify new channel |
| **Sensitive transactions** | Transferring funds, adding recipients, changing payout accounts | Step-up and explicit confirmation of **transaction contents**; bound to specific request |
| **Privileges and bulk data** | Granting admin roles, exporting sensitive data, creating access keys | Phishing-resistant method, least privilege, extra approval/monitoring by impact |
| **Irreversible operations** | Permanent deletion, rotating root keys, closing account | Step-up auth, explicit impact confirmation, possibly waiting period or independent approval |

This table provides **policy-building guidance**, not mandatory rules across all services. For example, changing a profile avatar could still be sensitive in a specialized identity system.

### Classifying via Concrete Questions

- Can the action cause **financial loss, data exposure, privilege grant, or account takeover**?
- Can it be **reverted** easily and promptly?
- Could an attacker use this action to **bypass MFA in the future**?
- Could a hijacked session execute requests in bulk?
- Are there legal, industry, or contractual obligations regarding transaction verification?
- Can the user **see and understand what they are approving** at decision time?

Policies should specify the **protection objective and accepted proof**, not simply say "enable MFA."

## 5. Step-Up Triggers: Critical Actions First, Risk Signals Second

There are two classes of reasons to require step-up:

**A. Mandatory by action nature.** For example, adding an authenticator or making a large transfer requires proper verification **regardless of whether the IP is familiar or unfamiliar**.

**B. Triggered by risk context.** For example, a session suddenly switches devices, shows signs of session hijacking, or performs anomalous bursts of operations, prompting reauthentication even for ordinary actions.

Signals may include:

- Long-lived session lacking recent reauthentication.
- Unusual IP address, network, or geographic region shifts.
- Unmanaged device or non-compliant posture report.
- Anomalous login behavior, MFA retry counts, or transaction activity.
- Account recently changed recovery methods or triggered a compromise alert.
- Unusual amounts, recipients, permissions, or data volumes.

**IP, GPS, and "familiar device" are risk signals, not MFA factors.** A clean IP does not raise assurance level, and a strange IP does not automatically prove fraud.

### Two Foundational Rules

1. **Never lower the minimum floor for sensitive actions just because risk score is low.** For instance, if privileged admin actions mandate FIDO/WebAuthn, being on the corporate network is no reason to waive it.
2. **High risk may require more than step-up.** When signs indicate device compromise, denial, privilege restriction, delays, independent verification, or investigation may be needed. One valid OTP does not erase all risk.

## 6. Evaluating Assurance Level and Authentication Freshness

Before a sensitive action, the system must know **what authenticated the user, when, for what purpose, and in what state**.

Attributes that typically matter:

| Attribute | Question |
| --- | --- |
| **Method** | Single password, OTP, FIDO key, passkey with UV, or something else? |
| **Factor categories** | Does it satisfy independent factor requirements per policy? |
| **Phishing resistance** | Is proof bound to the exact service/origin? |
| **Freshness** | How long ago did strong authentication take place? |
| **Session and account** | Which exact session/principal does the proof belong to? |
| **Authenticator status** | Is the credential still active, revoked, or suspected compromised? |
| **Context** | Have major risk shifts occurred since authentication? |
| **Purpose** | Is the proof valid for this specific category of action? |

Guidelines like **NIST SP 800-63B** describe authenticator requirements and **Authenticator Assurance Levels (AAL)**. AAL **is not an IP score** and cannot be synthesized by summing risk signals. Each service must decide which assurance level fits its policy/industry, then pick methods meeting those requirements.

**Step-up validity windows** also have no one-size-fits-all number. High-privilege actions may demand very fresh proof; lower-sensitivity profile edits may allow a longer window. Balance risk, accessibility, and verification friction.

### Example

A user authenticated via passkey with user verification when opening the app 2 minutes ago. They want to view a sensitive report. Depending on policy, the session may **already be strong and fresh enough**, avoiding redundant prompts.

However, if they intend to **replace all recovery methods** or **wire money to a new recipient**, the system may demand a confirmation **bound to the specific action**, rather than trusting a login from minutes earlier.

## 7. Choosing Step-Up Methods by Threat Model

| Method | Benefit | Caveats |
| --- | --- | --- |
| **Re-entering password** | Refreshes knowledge proof, may fit low risk | Adds no independent factor; vulnerable to phishing |
| **TOTP** | Adds authenticator possession over password alone | Manually typed codes can still be relayed via fake sites |
| **SMS OTP** | Widespread, accessible to many users | SIM swap, number porting, real-time code relay |
| **Email OTP** | Can assist certain flows | Mailbox may lack independence; risky if email is the channel being changed |
| **Push approval** | Convenient, can display context | Push fatigue; number matching curbs mis-taps but is not inherently phishing-resistant |
| **FIDO2/WebAuthn, passkey, or qualified security key** | Service-bound signature, resists many phishing/relay types | Must verify origin/RP ID/challenge/UV, protect enrollment and recovery |
| **Content-bound transaction approval** | Helps verify exact action, recipient, amount | Depends on trustworthy display design and server-side binding |

**Risk-based recommendation:** admin accounts, core security factor changes, and high-consequence actions should prefer **phishing-resistant methods** whenever possible. TOTP/SMS can still improve over password-only in some contexts, yet should not be marketed as equivalent to WebAuthn in phishing resistance.

### Do Not Treat "Has Passkey" as Always Sufficient

Passkeys use public-key cryptography and may require local user verification via PIN or biometrics. However, exact assurance depends on **user verification (UV)**, key protection, synced vs. device-bound model, enrollment provenance, and RP policy.

An authenticator proving only **user presence (UP)** does not necessarily satisfy two-factor requirements; the system must check the UV flag when policy demands it, rather than trusting client options alone.

## 8. Secure Step-Up Flow from Request to Execution

A robust design does not merely place an MFA popup in front of a "Save" button. It manages a **stateful action request** on the server.

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as Application
    participant S as Policy Server
    participant A as Authenticator
    U->>C: Request change or transaction
    C->>S: Send action payload
    S->>S: Check permissions, classify risk, create pending action
    S-->>C: Display contents to confirm
    S->>A: Issue challenge per required method
    A-->>U: Prompt verification
    U->>A: Complete valid verification
    A-->>S: Proof for challenge
    S->>S: Verify proof, expiry, and binding
    S->>S: Re-verify authorization and immutable payload
    S->>S: Execute once, log event
    S-->>U: Notify result
~~~

### Core Steps

1. **Receive request:** app submits action type and payload; server rejects any client-chosen "low risk" labels.
2. **Preliminary checks:** validate session, account, authorization, and applicable policy.
3. **Create pending action:** with unique ID, canonicalized payload, expiration, and owner.
4. **Display contents:** user must see what they are about to change before verifying.
5. **Execute step-up:** using an authenticator permitted for that assurance level.
6. **Server-side verification:** verify proof against the exact account, session, challenge, method, freshness, and policy.
7. **Re-check before commit:** payload unchanged, permissions still valid, limits and resource state unchanged unexpectedly.
8. **Execute exactly once:** prevent reusing approval across multiple operations.
9. **Record and notify:** preserve an investigable trail without logging secrets.

**A successful step-up is not an unlimited pass.** The granted scope must specify **which action**, **which payload**, **how long**, and **which account/session**.

## 9. Binding Approval to the Exact Action

**Transaction binding** links approval proof to an action with defined contents. For a money transfer, for example:

- Source account.
- Recipient account or identifier.
- Amount and currency.
- Fees or core fields if they affect the decision.
- Transaction type, expiration, and request ID.

An illustrative pending-action model:

~~~yaml
pending_action:
  id: "transfer-EXAMPLE-01"
  account: "user-EXAMPLE"
  session: "session-EXAMPLE"
  kind: "transfer_money"
  details:
    from_account: "A-001"
    recipient: "B-002"
    amount: "2500000"
    currency: "VND"
  required_assurance: "phishing-resistant step-up"
  status: "awaiting_verification"
  expires_at: "<expiration timestamp>"
~~~

This is **not a standard API or policy format**; field names and values merely illustrate the mindset. Production systems must protect integrity, handle concurrency, keep data confidential, and execute per vetted designs.

### Three Decisive Conditions

- **Right user / right authenticator:** authentication response is valid per policy.
- **Right request:** response belongs to an unexpired, uncancelled, unconsumed pending action.
- **Right contents:** data to be executed matches what the user saw and approved.

If recipient or amount changes **after the user verifies**, the old result must not execute the modified transaction. The system must create a new request or demand fresh confirmation.

### Does WebAuthn Automatically Sign Every Transaction Field?

**Not by default.** A standard WebAuthn assertion signs **authenticatorData and the hash of clientDataJSON**, containing challenge and origin; it **does not inherently sign a human-readable transaction description**.

The server can **bind the challenge to a transaction snapshot** in the pending-action record and execute only if the snapshot has not changed. Still, ensuring the **user actually saw the exact recipient/amount on a trustworthy display surface** requires proper UI design and confirmation. In environments needing high transaction assurance, confirmation mechanisms with **trusted display / transaction signing** meeting sector standards may be required.

**Phishing resistance for login differs from proving intent for a specific transaction.**

## 10. Preventing Post-Approval Tampering and Result Reuse

Two bugs deserve special attention.

### Time-of-Check to Time-of-Use (TOCTOU)

A request is validated at time A, yet its payload or permissions change before time B when execution occurs.

Example: the user confirms a transfer to account **B-002**, but another request alters the recipient to **C-999** before the system commits.

**Mitigations:**

- Store an immutable or authenticated-version action snapshot.
- Bind challenge/step-up to **ID + payload/version** of the request.
- Re-check permissions, limits, balance, and resource state immediately before execution.
- Execute and transition pending-action state via appropriate **atomic/transactional** mechanisms.
- If payload changes, **restart confirmation** rather than inheriting old approval.

### Replay or Sharing a Single Step-Up

Proof just used to change an email should not be reused to **disable MFA** or **create an API key**, unless policy intentionally designs a very narrow, controlled scope.

Constrain via:

- **Purpose/action ID**.
- **Account and session binding**.
- **Freshness and expiration**.
- **Exact method and assurance level**.
- **One-time consumption** or strictly defined reuse scope.
- **Revocation** on session hijack, logout, or major security changes.

Never trust a `step_up_passed=true` field sent by the client; that is not independent proof.

## 11. Changing Recovery Email or Phone Number

This often leads to **long-term account takeover**, since the new email/number can receive reset codes or security alerts.

An appropriate workflow:

1. Distinguish changing a **general contact email** from a **channel with recovery/authentication authority**. Do not assign the same risk to every field.
2. Require **step-up via a previously registered authenticator** meeting the assurance level. Do not merely send an OTP to the new email/number being attached.
3. Clearly show old and new values, masking appropriately for privacy.
4. **Verify control of the new channel** (e.g., confirmation link/code), yet **never mistake this step for strong proof that the account owner authorized the change**.
5. Send an independent notification to the still-trusted old channel, when feasible and safe.
6. For high risk, consider **waiting periods, restricting sensitive features, or review workflows**.
7. Log the change and allow recovery/suspension if anomalies appear per policy.

**Never allow replacing all recovery factors solely by proving control of the new channel.** An attacker can easily control a phone number or email they typed in themselves.

### When the Old Channel Is No Longer Accessible

Do not force users to use a lost method. A **separate, trustworthy recovery process** with limits, monitoring, and auditing is required; never silently "relax to new email + familiar IP" to skip requirements.

## 12. Changing Passwords, Toggling MFA, and Adding Authenticators

These operations directly govern **how the account will be authenticated in the future**, thus typically needing stronger protection than ordinary profile edits.

| Operation | Risk | Key Controls |
| --- | --- | --- |
| **Change password** | Session hijacker locks out the owner | Require proper reauth/step-up, alert, handle old sessions |
| **Add passkey / security key** | Attacker registers their own key | Step-up via already trusted method, verify enrollment authority, notify |
| **Disable MFA** | Removes an authentication layer | Commensurate assurance method, restrict fallbacks, treat as high risk |
| **Remove authenticator** | Could eliminate the method owner still uses | Prevent losing all access, verify request |
| **Change OTP phone/email** | Redirects auth codes to attacker | Step-up with old authenticator or strong recovery |
| **Rotate recovery codes** | Invalidates/steals backup tool | Proper verification, revoke old codes, guide safe storage |
| **Change trusted devices** | Opens access on another machine | Verify enrollment, limit sessions, and notify |

**Adding a new key** does not become safe just because the new key's WebAuthn assertion succeeds. That proves **someone controls the new key**, not that **the account owner wants to add it**. Protect **enrollment authority** using existing proof.

**Disabling MFA** must not live behind a "forgot device?" branch easier than every other policy. Account recovery and method changes must be treated as **sensitive security actions**.

## 13. Financial Transactions and Payment Info Changes

Financially risky actions require separate consideration of **identity authentication**, **approval contents**, **fraud limits**, and **reversibility**.

Examples:

- Transfers to a **new recipient**.
- Changing the **payout bank account** in a vendor profile.
- High-value withdrawals or transfers.
- Increasing transaction limits.
- Updating recurring billing or third-party authorizations.
- Changing account owners or beneficiaries.

### Amount Is Not the Only Indicator

A small amount **repeated many times** can also cause severe loss. Adding a new recipient can be riskier than a large payment to an established verified recipient, depending on context. Policy should combine:

- Recipient novelty and trust.
- Transaction value and frequency.
- Periodic and per-account limits.
- Anomalous changes in device, session, or recovery channels.
- Irreversible impact.
- Security/regulatory requirements of the domain.

### Confirmation Flow Example

> You are transferring **2,500,000 VND** from account **A-001** to **B-002**. Confirm only if you initiated this order and all details are accurate.

This only **illustrates content presentation**. To count as transaction binding, the system must **bind approval to the exact server-side data**, not merely display text and then let any OTP authorize a different transaction.

If the UI prompts verification "to sign in" while the server actually **changes the payout account**, that is a severe **approval-context** flaw.

## 14. Granting Privileges, Creating Technical Credentials, and Bulk Data Access

In enterprises, sensitive actions extend beyond money. Examples:

- Granting or activating administrative roles.
- Creating API tokens with broad write/delete permissions.
- Adding administrators to permission groups.
- Disabling monitoring logs or altering security policies.
- Bulk-exporting customer data.
- Rotating system cryptographic keys.
- Altering login rules or disabling MFA policies.

These cases may require **multiple independent layers**:

1. **Authorization:** the user has permission to initiate the action.
2. **Step-up via strong method:** e.g., FIDO/WebAuthn where appropriate.
3. **Independent approval or separation of duties** for high-impact operations.
4. **Just-in-time access** or time-bounded privileges.
5. **Least-privilege scope**, auditing, and revocation capability.
6. **Current risk evaluation** of session/device, able to deny even if MFA passed.

An administrator who completed step-up **should not receive unrestricted blanket rights** if policy only authorizes approving one specific change.

## 15. Freshness, Scope, and Session Rights After Step-Up

Step-up can grant a **temporary elevated authentication state** or directly complete a single pending action. Regardless of model, the server must manage at least:

- **Identity:** verified principal/account.
- **Session:** specific session, never leaking across other sessions.
- **Method / assurance:** which method was used and which policy it satisfies.
- **Authentication time:** when authentication took place.
- **Purpose / scope:** which specific action or action group is allowed.
- **Expiry:** validity window.
- **Revocation:** invalidated on logout, security info changes, suspected compromise, or policy change.

### Freshness Does Not Mean Constant Re-Prompting

If a user just authenticated strongly for a lower-risk action, the system may reuse **still-fresh evidence** per policy. However, do not automatically extend verification for **an email edit** into permission to **transfer funds and disable MFA**.

Consider UX and accessibility, avoiding redundant prompts that add no security value. **Tight scope and reasonable windows** beat a rule that "asks for a code after every click."

### Familiar Devices and Trusted IPs

"Remember this device" cookies, office IPs, or device posture help assess risk, yet **are not authentication factors**. Never use them as the sole basis to waive mandatory step-up for high-consequence accounts.

## 16. Social Engineering: Approving the Wrong Action Despite a Valid Authenticator

A step-up step can be completed by the genuine account owner yet still cause harm if they are tricked into **approving the wrong purpose**.

Examples:

- Fake support messages asking to "verify to fix a bug" while the actual action adds a new authenticator.
- Push notifications showing only **Approve/Deny** without stating the operation.
- Attackers pressuring users to read an incoming OTP to "cancel a transaction."
- Users on a fake site guided into authenticating a request originating from the real service.

### Mitigations

- Display the **exact action type, account name, recipient/scope, and impact**.
- Use **phishing-resistant methods** for high-risk verification steps.
- Rate-limit push bombing, using **number matching** or contextual verification when appropriate.
- Reject ambiguous approvals as proof for multiple actions.
- Give users a **Deny / Not Me** button and an independent support channel.
- Never train support staff to ask users to read OTPs or approve on their behalf.
- Where needed, use a **trusted display** or independent approval mechanism to prove what the user viewed.

**Number matching** reduces accidental push taps, yet does not turn into protocol-level **phishing-resistant authentication**. Attackers can trick users into matching the number from the fraudulent flow. Strong methods and intent confirmation must be evaluated separately.

## 17. When Users Lose Authenticators: Recovery Must Not Be an Easy Bypass

Step-up becomes painful if a user loses their phone or security key. Secure systems need **pre-designed recovery paths**, without simply dropping verification because the user ran into trouble.

Options organized by assurance level:

- **Pre-registered backup authenticator**.
- Protected, scope-limited **single-use recovery codes**.
- **Recovery workflow with appropriate identity verification**, logged/approved for high impact.
- **Waiting periods and notifications to old channels** for sensitive changes, when policy requires.
- **Audited manual support**, not relying solely on publicly findable personal info.

### Mistakes to Avoid

- An admin account requires a FIDO key to log in yet can **disable FIDO via SMS** without limits.
- "Forgot password/MFA" asks only for **school name or date of birth**.
- Sending recovery codes to the **very email currently compromised**.
- Allowing recovery email changes by proving control of only the **new email**.
- Adding a new authenticator using only an old session cookie without proper verification.

**Recovery is not a new MFA factor.** It is a process to restore account control and must be protected commensurately with consequences. Otherwise, attackers will take the **weaker path**, bypassing the primary step-up.

## 18. Monitoring, Auditing, and Notifications After Sensitive Actions

A step-up policy must know **what was requested, what was approved, and what actually executed**.

| Event Field | Purpose |
| --- | --- |
| **event_id and action_id** | Correlate exact verification step with the change |
| **Account / identity** | Identify who initiated the request |
| **Action type** | Change email, add MFA, wire money, grant role... |
| **Normalized scope or payload** | Reconcile against confirmed action |
| **Session / challenge correlation** | Detect cross-session misuse or replay |
| **Assurance level / method** | Verify policy compliance |
| **Timestamps and expiration** | Confirm proof freshness |
| **Outcome** | Denied, expired, completed, cancelled |
| **Risk indicators** | Support investigation within privacy boundaries |
| **Notifications and post-checks** | Confirm user was alerted and final state |

**Never log passwords, PINs, OTPs, TOTP seeds, recovery codes, private keys, or biometric templates.** Account numbers, recipient details, and email addresses also need **minimization, masking, or access control** per purpose and regulation.

### Anomaly Patterns Worth Alerting

- Multiple step-up failures on one action.
- Approval following a burst of denied or expired pushes.
- MFA/recovery changes immediately after login from an unfamiliar device.
- Adding an authenticator followed immediately by password change or token creation.
- Attempts to execute a single pending action multiple times.
- Step-up completed on account A while targeting account B.
- Transaction recipient or amount modified after verification.
- High privilege granted without corresponding approval evidence.

**An alert does not automatically prove fraud**; correlate logs, permissions, sessions, sources, and legitimate contexts, while avoiding turning alerting into arbitrary user lockouts.

## 19. Illustrative Decision Policy Template

An organization can represent rules in tables or structured configuration. The sample below is a **conceptual policy framework**, not syntax for any specific deployment tool:

~~~yaml
policy:
  actions:
    view_regular_profile:
      minimum_authentication: valid_session
      step_up: when_risk_requires

    change_recovery_email:
      minimum_authentication: valid_session
      step_up: required
      accepted_method: reviewed_strong_authenticator
      require_verification_of_new_channel: true
      notify_old_channel: true
      approval_scope: this_change_only

    register_new_authenticator:
      minimum_authentication: valid_session
      step_up: required
      accepted_method: phishing_resistant_when_available
      approval_scope: this_enrollment_only
      notify_existing_channels: true

    transfer_to_new_recipient:
      minimum_authentication: valid_session
      step_up: required
      accepted_method: strong_method_for_transaction
      bind_to_transaction_details: true
      approval_scope: this_transfer_only

    grant_privileged_role:
      minimum_authentication: valid_session
      step_up: required
      accepted_method: phishing_resistant
      require_authorization_check: true
      require_independent_approval: according_to_risk
      approval_scope: this_role_change_only
~~~

**Do not use this sample verbatim in production**: value names are descriptive, not an execution standard. In practice, define **assurance checks, exact timeouts, authorization, error handling, retries, backup/recovery, and evaluation order**, then implement and test on your platform.

### Principles for Consistent Application

- Policy should be **server-managed**, independent of client-chosen labels.
- Actions with equivalent consequences should have **equivalent protection** across all apps/channels.
- Fallback methods must meet **assurance objectives**, not merely carry an "MFA" label.
- High-consequence resources may require **denial or additional approval**, not just one step-up.
- UX completion rates and false positives should be monitored to refine policy without weakening protection.

## 20. Step-Up Authentication Test Matrix

| Test Case | Outcome to Verify |
| --- | --- |
| Valid session, viewing normal content only | Does not prompt unnecessary step-up |
| Changing recovery email without step-up | Change not executed |
| Reauthenticating with password only for action requiring phishing-resistant MFA | Fails requirement |
| Step-up with authenticator belonging to another account | Denied |
| Valid proof, expired challenge | Denied |
| Reusing an already consumed step-up for another transaction | Denied |
| Applying session A's step-up to session B | Denied when session binding is required |
| Recipient/amount altered after user confirmation | Requires fresh confirmation; old result unused |
| Account loses permissions prior to commit | Re-check authorization and deny |
| Two concurrent requests with the same approval | Does not execute twice due to race condition |
| Adding new authenticator with old, insufficiently verified session | Enrollment blocked |
| Verifying new email/phone without proof of authority to change | Sensitive change not completed |
| Familiar IP, admin account lacking sufficient MFA | Does not waive minimum policy |
| Valid FIDO/WebAuthn, yet device flagged compromised | Apply device/risk policy, possibly deny |
| User denies or reports "Not me" | Not executed, assist investigation |
| Recovery using public personal information | Not accepted as sufficiently strong proof |
| Risk engine unavailable | Does not auto-skip mandatory steps |
| Committed transaction resent with same action ID | Does not create a second transaction |
| Operation cancelled before verification | Challenge/pending action invalidated |
| Audit log contains OTP or PIN | Security test FAILS; purge secrets from logs |

### Two-Way Testing

Do not only test whether the UI renders a step-up prompt. Test **server-side** with requests bypassing normal screens to confirm APIs do not let clients skip controls.

Also test **accessibility and recoverability**: users without smartphones, with lost authenticators, unstable networks, or assistive technologies must have valid paths without being pushed into weak security routes.

## 21. Self-Assessment Exercises

**Exercise 1 — Distinguishing Goals.** A website asks to re-enter the password before a transfer. Is that reauthentication or guaranteed to be step-up meeting all policies? Why?

**Exercise 2 — Classifying Actions.** Classify what protection layers should be required for profile page viewing, changing recovery email, adding a passkey, raising limits, bulk data export, and granting admin roles.

**Exercise 3 — Controlling Hijacked Sessions.** An attacker holds a session cookie yet lacks the owner's FIDO key. Which actions should be blocked prior to step-up?

**Exercise 4 — Email Change.** Why is an OTP sent to the **new** email address insufficient proof that the account owner consented to change the recovery address?

**Exercise 5 — Transaction Binding.** A user confirms transferring **2,500,000 VND** to **B-002**, then the request is altered to **C-999**. What must the server do, and why?

**Exercise 6 — WebAuthn.** Does a WebAuthn assertion with valid RP ID and origin inherently prove the user saw the exact amount or permissions being granted? What else is needed?

**Exercise 7 — Fallback.** An admin account has a FIDO key yet offers a "Use SMS to turn off MFA" button. What risk is this and what is a better policy?

**Exercise 8 — Policy and IP.** An admin signs in from an office IP and familiar device using only a password. Should step-up be waived when granting high privileges?

**Exercise 9 — Duplicate Approval.** Two requests simultaneously use one step-up proof for an approved pending action. What must state design and atomicity guarantee?

**Exercise 10 — Investigation.** After a recovery email change notification, the user confirms they did not do it. What data should be reviewed and what urgent steps may be needed?

### Answer Hints

- **Reauthentication** refreshes proof; **step-up** demands assurance matching the action; **transaction authorization** verifies specific contents.
- **Changing email/MFA/recovery and granting high privileges** must be treated as actions with long-term consequences.
- **IPs and familiar devices** do not generate authentication factors.
- **Login WebAuthn** protects authentication proof bound to the service, **not automatically signing individual transaction payloads**.
- **Pending actions** must have state, expiration, scope, immutable or version-checked payload, and single-execution enforcement.
- **Recovery and fallbacks** must never become an easier path to disable MFA for high privileges.

## 22. Pre-Production Policy Checklist

- [ ] Action catalog defined by **consequence and reversibility**.
- [ ] Policies define **minimum authentication level** and freshness per action category.
- [ ] Clearly separated **MFA, reauthentication, step-up, authorization, and transaction confirmation**.
- [ ] Phishing-resistant MFA prioritized for high-consequence groups where appropriate.
- [ ] Server decides and verifies policy; never trusts client-asserted step-up flags.
- [ ] Step-up proof is bound to **account, session, purpose, expiration, and request**.
- [ ] Pending actions use snapshots/versions and cannot have payloads altered post-approval.
- [ ] Defenses exist against replay, double submit, race conditions, and duplicate execution.
- [ ] Authorization and limits **re-checked immediately before commit**.
- [ ] Changing email, recovery phone, password, and authenticators has appropriate verification.
- [ ] Enrollment/recovery/fallback protected commensurately with target assurance level.
- [ ] Transaction approvals display **exact recipient, amount, action type**, and critical details.
- [ ] WebAuthn is not misinterpreted as a general transaction signature without dedicated binding.
- [ ] Mechanisms exist to deny, report suspicious prompts, and handle lost authenticators.
- [ ] IP/GPS/device posture treated solely as risk signals, never counted as MFA factors.
- [ ] Sensitive changes audited and notified without leaking OTPs/PINs/tokens in logs.
- [ ] Tested APIs, mid-flight payload modifications, concurrent actions, and service failures.
- [ ] Monitoring false-block rates and impact across users with diverse accessibility needs.
- [ ] Capability to revoke sessions, authenticators, and granted rights when fraud is detected.

## 23. Summary

**Step-up authentication places appropriate identity proof right where risk rises.** Changing recovery info, altering authenticators, elevating privileges, and sensitive transactions must not be allowed simply because the user holds a valid session cookie.

A strong policy combines:

- **Action evaluation** by consequences and assurance requirements.
- **Strong, sufficiently fresh authentication methods**, never assuming every OTP is phishing-resistant.
- **Binding verification to the exact account, session, action, and payload**.
- **Re-checking authorization/conditions before execution**, preventing mid-flight tampering and proof reuse.
- **Protecting enrollment, recovery, sessions, auditing, and user experience**.

**Core message:** *Being logged in does not mean being permitted to change everything; having reauthenticated does not mean approving the exact transaction. Step-up delivers real value only when proving the right person, at the right time, at the right assurance level, for the right action.*

### Guiding References

- **NIST Digital Identity Guidelines (SP 800-63B):** authenticator assurance levels, reauthentication periods, phishing resistance, and session management.
- **OWASP Authentication Cheat Sheet:** reauthentication on risk events, session protection, and sensitive changes.
- **OWASP Multifactor Authentication Cheat Sheet:** MFA method selection, factor changes, and recovery.
- **W3C WebAuthn / FIDO Alliance:** service-bound authentication, user presence, and user verification.
- **Applicable security policies and industry regulations:** transaction controls, separation of duties, auditing, and user data protection.

When deploying into production systems, verify against **current versions of standards, authentication technologies, and legal obligations**, and validate with controlled testing. Policy samples in this lesson are teaching material, **not default deployment configurations for every service**.
