# Push Authentication in MFA and IAM Identity Lifecycle

> **Chapter: MFA.** **Push authentication** is an out-of-band authentication method in which the system sends an approval request to an authenticator app enrolled on the user's device. The user reviews the login context and actively approves or denies it. In Identity and Access Management (IAM), push authentication is secure only when the device is bound to the right identity, the authentication request is bound to the exact session, anti-abuse measures are in place, and it is managed across **Joiner–Mover–Leaver**.

## Learning objectives

After this lesson, you will be able to:

1. Describe the **push MFA** flow from the login application through the IdP to the authenticator app on the device and back to the login session.
2. Distinguish **push notification**, **authentication request**, **proof of authenticator control**, and **access authorization decision**.
3. Explain the risks of **MFA fatigue / push bombing**, phishing, session theft, unauthorized device enrollment, context spoofing, and accidental approval.
4. Apply controls such as number matching, login context display, short-lived challenges, anti-replay, request rate limiting, and session binding.
5. Govern push MFA device lifecycles when employees join, change roles, lose phones, or leave; connect IdP, SSO, SCIM, and RBAC/ABAC policies.
6. Build deployment checklists, test scenarios, audit evidence, and secure recovery plans.

## 1. What is push authentication?

When a user enters a password to access an enterprise application, the IdP may send a **push challenge** to an enrolled phone. The authenticator app displays request details; the user approves if they are genuinely signing in. This method is often used as a **second factor** alongside a password, or as part of a stronger authentication mechanism depending on architecture and authenticator protection.

Points to distinguish:

- **Push notification** is an alert signal on the device: "Login request pending." It may be transported via the OS notification service, yet **the notification itself is not authentication evidence**.
- **Push challenge** is a request created by the IdP with a unique identifier, expiration, and binding to a login transaction.
- **Authenticator app** is an app enrolled to a specific identity capable of proving control of the device or credential per product design.
- **Approval/denial** is the user's decision on a specific authentication transaction. The IdP must verify the validity of the response before issuing a session.
- **Authentication result** indicates whether the authentication process completed; it **does not automatically determine** which business actions the user is permitted to perform after login.

### Comparison with common methods

| Method | Experience | Important risks/characteristics |
|---|---|---|
| Password only | Enter memorized secret. | Subject to guessing, exposure, reuse, or phishing; insufficient for many sensitive resources. |
| TOTP in authenticator | Read time-varying code and enter it. | Can be phished and relayed; requires seed protection and brute-force resistance. |
| SMS OTP | Receive code via phone number. | Depends on telecom channels; carries number-porting, SMS-interception, and phishing risks. |
| **Push approve/deny** | Receive notification and tap confirm. | Convenient, yet prone to accidental taps or **push fatigue** without controls. |
| **Push + number matching** | Match a code shown in the login session with the authenticator app. | Reduces accidental approvals; **not automatically phishing-resistant** against real-time relay attacks. |
| **Passkey/WebAuthn/FIDO2** | Authenticate via public-key credential bound to relying party; may require local user verification. | When properly implemented and verified for RP ID/origin, provides stronger phishing resistance than standard push approval. |

**Do not equate all products containing the word "push" to the same assurance level.** One product may only send an Approve/Deny button; another signs the challenge with an on-device private key, verifies app integrity, enforces number matching, and checks local user verification. Policies must evaluate **actual mechanisms**, not just marketing names.

## 2. What components make up push MFA?

### Conceptual architecture

~~~mermaid
flowchart LR
    U["User"] --> APP["Application / Browser"]
    APP --> IDP["Identity Provider (IdP)"]
    IDP --> POLICY["Authentication policy<br/>MFA, User state, risk"]
    POLICY --> CH["Push challenge<br/>ID, session, TTL"]
    CH --> PUSH["Mobile platform<br/>notification transport"]
    PUSH --> AUTH["Authenticator app<br/>on enrolled device"]
    U --> AUTH
    AUTH --> IDP
    IDP --> APP
    HR["HR/JML Source"] --> IAM["IAM/IGA<br/>lifecycle & enrollment"]
    IAM --> IDP
    IAM --> AUD["Audit / monitoring"]
    IDP --> AUD
~~~

The **IdP** generates the challenge and verifies the response. The **OS push service** typically only alerts the app that a request is waiting; **it should not be treated as the access approver**. Secure design does not depend on displayed notification payloads staying secret or unspoofable.

### Data in a request

A push challenge typically requires the following field groups:

| Group | Examples | Purpose |
|---|---|---|
| Transaction identifier | challengeId, authTransactionId | Bind the response to **one** specific authentication request. |
| Principal | identityId, IdP User ID | Ensure the challenge belongs to the right identity. |
| Enrolled device | authenticatorId, deviceBindingId | Accept responses only from a still-valid authenticator. |
| Login context | clientId, app, timestamp, session details | Help the user and IdP verify the exact transaction. |
| Requirement level | MFA, step-up, risk status | Decide whether extra factors, local biometrics, or denial are needed. |
| Expiration | createdAt, expiresAt | Prevent reusing expired requests. |
| Outcome | pending, approved, denied, expired, cancelled | Avoid race conditions and double session issuance. |
| Audit linkage | eventId, correlationId | End-to-end traceability without logging secrets. |

This is a **conceptual model**. Different IdP/authenticator vendors may use different field names, protocols, and binding styles.

## 3. End-to-end push authentication flow

For example, user **Lan** logs into CRM via SSO:

1. Lan opens CRM; the application redirects to the IdP or initiates a login flow per the appropriate protocol.
2. The IdP identifies the identity, checks User status, current session, and policy requiring MFA.
3. After the first factor or conditional check per design, the IdP creates a **push challenge** for the current login transaction.
4. The IdP sends a signal to Lan's authenticator app on the enrolled device.
5. The authenticator app fetches or displays request details over a protected channel; Lan checks whether she is logging in, whether the service matches, and whether verification info matches.
6. Lan approves or denies; the app sends a response using a mechanism supported by the IdP, bound to the device and challenge.
7. The IdP verifies the response, expiration, challenge state, device, identity, lifecycle status, and policy.
8. If all conditions pass, the IdP completes the authentication transaction and continues the SSO flow; the application must still check **authorization** via RBAC/ABAC.

~~~mermaid
sequenceDiagram
    actor User as Lan
    participant Web as CRM / Browser
    participant IdP as IdP
    participant Push as Push transport
    participant Auth as Authenticator app
    User->>Web: Open CRM and start login
    Web->>IdP: Authorization/authentication request
    IdP->>IdP: Check User, lifecycle, MFA policy
    IdP->>IdP: Create session-bound challenge
    IdP->>Push: Send signal that request is pending
    Push->>Auth: Device notification
    Auth->>IdP: Fetch challenge details over secure channel
    Auth->>User: Display context / number matching
    User->>Auth: Approve or deny
    Auth->>IdP: Challenge-bound response
    IdP->>IdP: Validate device, state, TTL, policy
    IdP-->>Web: Complete or deny authentication
    Web-->>User: Access per permissions or report error
~~~

*This is a logical diagram, not a packet specification of any single product. In some solutions, the authenticator app uses public-key cryptography or proprietary services; in others, proof of device control differs. Evaluate the actual protocol contract and controls.*

### What response is considered valid?

To resist forged or replayed responses, systems typically must ensure:

- The challenge was **created by the IdP for the exact User and login session**, not an unbound floating request.
- The response originates from a **validly bound authenticator**, verified by the solution's mechanism.
- Only one final outcome is applied; an approved/denied/expired challenge cannot be reused.
- The challenge is unexpired and uncancelled due to logout, flow closure, or risk events.
- The login transaction remains valid: account is not locked, Leaver has not taken effect, and no policy change invalidated the old state.
- The IdP issues the authentication result only for **the matching pending transaction**, never for an arbitrary session that happens to log in with the same username.

A push notification arriving on a phone **does not prove** those conditions were met.

## 4. Enrolling push MFA devices: the trust-defining step

Push MFA is trustworthy only if **the device receiving requests is enrolled for the right User**. Enrollment flaws let attackers add their own device and then approve logins, even when the subsequent approve/deny flow operates correctly.

### Secure enrollment workflow

1. Check **identity source**, Joiner status, and identity proofing results commensurate with risk.
2. Require the user to authenticate with an existing strong method; accounts without any authenticator yet need a dedicated controlled initialization process.
3. Start an **enrollment transaction** bound to the right identity, session, device, and expiration.
4. Bind the authenticator per the IdP's mechanism; when supported by the product, generate a private key on the device and store public key details and needed metadata server-side.
5. Verify the user controls the device being enrolled; do not merely trust matching phone numbers or emails.
6. Record the device in inventory: authenticatorId, identityId, enrollment timestamp, status, method type, and approval source.
7. Notify about the new device enrollment via an appropriate channel so the account owner detects unauthorized enrollments.
8. Enforce privileges, device count limits, and replacement rules per policy; test a challenge on the newly enrolled device before marking it active.

### Especially critical controls

| Risk | Scenario | Control |
|---|---|---|
| **Unauthorized enrollment** | Someone uses a stolen session to add a phone. | Step-up, proof of ownership, and independent notification; restrict enrollment from risky sessions. |
| **Wrong identity binding** | User A's phone gets bound to User B. | Use stable identityId and transaction IDs; never match solely by email. |
| **Device reuse** | Phone handed to a new employee still retains old credentials. | Revoke old binding, securely wipe configuration, then re-enroll. |
| **Lost/stolen device** | Stranger controls an enrolled phone. | Rapidly revoke authenticator, review sessions, and use controlled recovery. |
| **Untrusted enrollment link** | Link or QR is distributed or reused. | Short TTL, single-use, transaction binding, avoid leaking tokens in logs/URLs. |
| **Orphan authenticator** | Employee leaves while device stays bound to IdP User. | Revoke during Leaver; inventory and reconcile bindings. |

**A phone number is not synonymous with a verified device.** SIM swaps or number recycling must never automatically grant authority to add a new authenticator to an account.

## 5. Push bombing and MFA fatigue

**MFA fatigue** occurs when a user receives so many push prompts that they risk **approving out of habit, frustration, or pressure**. **Push bombing** is when an attacker intentionally fires repeated requests, typically after learning the password or reaching the first authentication step.

### Scenario

1. The attacker obtains Lan's password from a breach.
2. They repeatedly attempt logins, triggering MFA prompts.
3. Lan sees numerous pushes while not logging in.
4. A call impersonating the support desk asks her to "tap Approve so the alerts stop."
5. If Lan approves, the attacker's attempt can complete authentication.

The risk here is **social engineering combined with overly easy approval UX**, not merely a noisy phone.

### Risk-reduction measures

- **Rate limiting:** Enforce limits per User, device, request source, and risk signal; prevent attackers from flooding requests.
- **Cooldown and investigation thresholds:** Upon streaks of denials/expirations or anomalous bursts, increase controls, pause risky channels, and alert.
- **Number matching:** Require the user to match a number/code shown on the login screen with the authenticator app, instead of unconditionally tapping Approve.
- **Display context:** Service name, timestamp, device, or location info where permitted and sufficiently reliable; helps spot unexpected requests.
- **Clear denial option:** Easy-to-find Deny / Report suspicious activity options and incident reporting mechanisms.
- **Short-lived, single-use challenges:** Shrink the window for accidental approval or replay.
- **Risk response:** Assess whether the password may be exposed, evaluate existing sessions, and elevate authentication or require stronger credentials.

**Number matching reduces accidental approvals but does not create absolute phishing protection.** A fake page can relay the challenge or number in real time, and users may still be persuaded to enter it. For privileged access or sensitive transactions, properly designed **phishing-resistant** methods like WebAuthn/FIDO2 or additional controls may be required per policy.

### Guiding users when unexpected pushes appear

If **not logging in**, users must **never approve**, use Deny / Report suspicious if available, and notify through **known trusted** internal security/support channels. Receiving repeated requests can indicate first-factor credential exposure; the organization must investigate and handle sessions/accounts per process.

Never instruct users to tap Approve to "test the system" or "silence alerts." Legitimate support desks should never ask a user to confirm a push they did not actively initiate.

## 6. Number matching, context, and phishing resistance

### How does number matching work?

In a common implementation, the login screen displays a short number. The authenticator app requires the user to choose or enter **that exact number** before approving. The IdP must verify the selected number belongs to **the current session's pending challenge**.

Example:

~~~text
Browser:
  Sign-in request: CRM
  Match this number: 47

Authenticator app:
  Did you start a sign-in to CRM?
  Choose the number shown in your browser: [12] [47] [81]

IdP:
  Verify device + challengeId + selected number + expiry + policy
~~~

This is an illustrative UX flow. One must never rely solely on a short number as a **secret** or cryptographic proof; device authentication and transaction binding must still be enforced by the IdP.

### Context details to display

| Information | Benefit | Limitation |
|---|---|---|
| Target app name | Helps spot requests for a different app than being used. | Must come from registered client info, not arbitrary external labels. |
| Timestamp | Helps spot unexpected timing. | Clock and timezone must be interpreted properly. |
| Device/browser | Provides additional clue. | User-Agent can be inaccurate or spoofed. |
| Approximate location/IP | Can help spot unfamiliar login contexts. | VPNs, mobile networks, proxies skew geolocation; never use as sole decisive proof. |
| Number matching | Forces comparison between two screens. | Can still be relayed/phished in real time. |
| Action type | Distinguishes regular login, enrollment, MFA reset, step-up. | Never accept unverified action metadata from the client. |

### Transaction binding differs from generic login approval

For sensitive actions like payments or admin grants, a generic push MFA may prove **the user is present**, yet fail to prove they approved **the exact transaction details**. If policy requires transaction confirmation, critical details must be bound into the challenge/approval and clearly shown to the user.

For instance, "Approve login" does not mean "Approve 100 million VND wire transfer." Transaction signing, out-of-band confirmation with protected details, or resource-specific step-up must be independently designed and tested.

## 7. State machine of a push challenge

A secure implementation must model authentication requests with explicit states, preventing two devices or two callbacks from approving the same challenge multiple times.

| State | Meaning | Valid transitions |
|---|---|---|
| **CREATED** | IdP created request bound to transaction. | SENT or CANCELLED. |
| **SENT/PENDING** | Signal sent or waiting for user. | APPROVED, DENIED, EXPIRED, CANCELLED. |
| **APPROVED** | Response verified per policy. | Completes the **corresponding** login transaction once. |
| **DENIED** | User denied or reported suspicious. | Never creates a session from this challenge; audit/alert. |
| **EXPIRED** | Validity window elapsed. | Cannot approve late. |
| **CANCELLED** | Transaction cancelled, User locked, or session invalid. | Challenge cannot be reused, even if push arrives late. |

These states are an **illustrative internal model**, not standard state names across all vendors.

### Server-side IdP verification logic

~~~text
handlePushResponse(response):
    challenge = loadChallenge(response.challengeId)
    if challenge is absent:
        return DENY
    if challenge.state != PENDING:
        return DENY
    if now() >= challenge.expiresAt:
        markExpiredAtomically(challenge)
        return DENY

    identity = loadIdentity(challenge.identityId)
    if identity.lifecycleState disallows access:
        cancelChallengeAtomically(challenge)
        return DENY

    if not registeredAuthenticatorValid(
        identity,
        response.authenticatorId,
        response.deviceProof
    ):
        return DENY

    if not responseBoundToTransaction(
        response,
        challenge.authTransactionId,
        challenge.context,
        challenge.numberMatchingRule
    ):
        return DENY

    if not currentPolicyAllowsAuthentication(identity, challenge.context):
        cancelChallengeAtomically(challenge)
        return DENY

    if not compareAndSet(challenge.state, PENDING, APPROVED):
        return DENY

    completeOnlyBoundAuthTransaction(challenge.authTransactionId)
    auditWithoutSecrets(challenge, APPROVED)
    return APPROVED
~~~

This is illustrative pseudocode, not complete secure code. Production implementations require vendor-appropriate response verification, transport protection, replay/race controls, policy versioning, timeout handling, and secure token issuance.

### Logic errors to avoid

- Approving a challenge by **username + approved flag** without a transaction ID.
- Marking APPROVED before checking device, expiration, or User status.
- Accepting approval after the User reached Leaver or the account was disabled.
- Letting approval for request A complete login B because both share the same User.
- Allowing expired challenges to be reused after retries.
- Sending multiple pushes and accepting responses from a device whose enrollment was removed.
- Logging full tokens, recovery codes, device keys, or sensitive data purely for debugging.

## 8. Push authentication in Joiner–Mover–Leaver

Lifecycle management impacts not only IdP accounts, but also **authenticators bound to accounts** and active challenges/sessions.

### Joiner: activation and device enrollment

Suppose employee Lan starts on 01/12:

1. HR or authoritative source emits Joiner with employee ID and effective date.
2. IAM verifies source, creates/links identity, and checks proofing per policy.
3. The IdP User may be **pre-provisioned** before start date without automatically permitting login to business resources.
4. Lan completes push authenticator enrollment via a controlled flow. If allowed prior to start date, it must be restricted onboarding access, not access to corporate data.
5. Upon activation date, IAM/IdP rechecks state and MFA requirements; the account is usable only within effective scope.
6. Reconcile identityId, IdP User, enrolled authenticator, and target applications; save evidence.

A severe risk is **sending enrollment links/QRs to the wrong person**. Flows must be time-limited, bound to the exact source identity, and verify ownership rather than inferring from email alone.

### Mover: role or assurance changes

Lan transfers from support to systems administration. Identity usually remains the same person, yet access policies and authentication levels need re-evaluation:

- Does the new role require **phishing-resistant MFA**, PAM, or step-up?
- Is current push MFA still sufficient for new privileges, or must a stronger method be enrolled?
- Were old roles and department-based ABAC permissions properly revoked?
- Can pre-Mover login sessions exercise new admin rights without completing step-up?
- Does the current push MFA device still comply with device management and risk policies?

**Mover does not automatically require re-enrolling push MFA** if identity, device, and policy remain valid. However, Mover can trigger **access reviews and authentication assurance reviews** when shifting to more sensitive resources.

### Leaver: disabling authenticators and blocking access

When Lan departs:

1. HR source emits Leaver with **effectiveAt** and trusted event version.
2. IAM/IdP blocks new logins and handles the account per policy.
3. **Pending push challenges** for the account must be cancelled or invalidated to prevent late approvals.
4. Device authenticator bindings are revoked from the account or no longer accepted.
5. Logged-in sessions, refresh tokens, access tokens, SaaS local sessions, and dedicated credentials are handled per each system's real capabilities.
6. Re-check status at IdP and applications; record paths that cannot be revoked immediately as residual risks with an owner.
7. Retries of stale Joiner/Mover jobs must never reactivate the User or restore MFA bindings contrary to current lifecycle state.

**SCIM User with `active=false` does not prove all push enrollments, sessions/tokens, and local permissions were revoked.** Each mechanism may require separate actions and evidence.

### Lifecycle impact matrix

| Event | Desired push authenticator state | What must be verified |
|---|---|---|
| Pre-activation Joiner | Enrollment per onboarding policy only; not usable to unlock business rights early. | IdP/app blocks premature access. |
| Active Joiner | Valid device belonging to the right User. | MFA succeeds only for exact session's challenge. |
| Routine Mover | Valid authenticator can be kept. | Roles/ABAC updated; stale sessions do not retain out-of-policy permissions. |
| Mover to privileged access | May require stronger method or step-up. | Plain push cannot bypass phishing-resistant MFA/PAM requirements. |
| Suspend | No authentication permitted outside policy. | Pending challenges and sessions handled per suspension scope. |
| Leaver | Binding unusable for login; old challenges invalid. | No new sessions created; target sessions/credentials reconciled. |
| Rehire | Do not automatically restore old bindings/devices. | Verify right person and enroll under current policy. |

## 9. Integrating IdP, SSO, SCIM, RBAC/ABAC, and PAM

Push authentication is **one method inside the authentication layer**. It works with identity management components without replacing other responsibilities.

| Component | Related role | What push MFA does not solve itself |
|---|---|---|
| **HR/identity source** | Defines engagement, activation date, Mover, Leaver. | Push approval does not mean contract is still valid. |
| **IAM/IGA** | Links identity, owner, enrollment, policy, and evidence. | An enrolled device does not prove all target accounts have right permissions. |
| **IdP** | Generates/verifies push challenges; enforces authN policy. | Does not automatically control all local sessions and roles inside SaaS. |
| **SSO OIDC/SAML** | Transmits authentication results to trusted apps. | Valid assertion/token does not grant access to read all resources. |
| **SCIM/connector** | Creates, updates, disables Users and groups in apps. | Does not implement push MFA or guarantee revoking all tokens/sessions. |
| **RBAC/ABAC** | Authorizes actions by role, attributes, tenant, and context. | Passing MFA does not guarantee right functional/scoped permissions. |
| **PAM/JIT** | Manages time-bound privileged access and session control. | Push approval may fail phishing-resistance or transaction-signing requirements. |
| **Audit/monitoring** | Detects push spam, enrollment anomalies, and Leaver drift. | Must never log secrets or rely solely on "delivered" notifications. |

### Push MFA and OIDC/SAML

Federated applications usually **do not directly inspect the Approve button**. The IdP authenticates the user and completes the SSO protocol. Applications should verify issuer, audience, signature/expiration, and relevant assurance claims per agreed contract; they can evaluate **authentication context/assurance** when supported and required by policy.

Do not infer from a claim name or an **mfa=true** flag that authentication was phishing-resistant: that still depends on the method, device, enrollment process, claim verification, and actual context.

### Push MFA and RBAC/ABAC

Pseudo-policy example:

~~~text
ALLOW report.read WHEN
    identity.lifecycleState = ACTIVE
    AND identity.tenantId = report.tenantId
    AND roleAllows(identity, "report.read")
    AND session.authenticationAssurance >= requiredAssurance(report)
    AND session.isWithinAllowedTime
ELSE DENY
~~~

In this policy, push MFA can serve as **an input to session assurance**, yet **never replaces** conditions on tenant, role, resource, and lifecycle state.

### Step-up for sensitive operations

Someone logged into a dashboard with push MFA wants to access production administration. The system can require step-up authentication. If policy specifies a **phishing-resistant authenticator**, standard push approval must not be treated as sufficient.

Choosing suitable MFA must align with the risk of each action rather than a single blanket flag for the whole account.

## 10. Lost devices, device replacement, and account recovery

Phones can be lost, broken, out of battery, change numbers, or lose access to the authenticator app. This is a recovery design challenge and should not be solved by **uncontrolled temporary MFA disabling**.

### Device replacement workflow

1. User reports lost/changed device via designated support channel; verify identity and required risk level.
2. Check for suspicious sessions, denied push requests, or signs of account takeover.
3. Revoke lost or retired authenticator bindings; manage related sessions/tokens per policy.
4. Enroll the new device using a **recovery/enrollment workflow** of sufficient trust, with step-up or re-proofing when needed.
5. Challenge the new device; confirm exact identityId, never misbind solely from recycled phone numbers.
6. Notify change, log audit, consider temporary limits on sensitive privileges.

### Recovery options

| Option | When suitable | Conditions |
|---|---|---|
| Enrolled backup authenticator | User still has another valid device. | Follow multi-device policy; protect adding/removing devices. |
| Pre-issued recovery codes | User has securely stored backup codes. | Single-use codes, stored safely server-side, never reused; alert on use. |
| Other strong method (e.g., passkey) | IdP supports multiple methods. | Ensure the method meets the assurance required for recovery. |
| Manual support / identity re-proofing | No valid authenticator left or fraud suspected. | Authorized verification, evidence, approval, and privilege restrictions. |

**Recovery is part of authentication security.** Attackers who cannot beat push MFA directly may try resetting the authenticator via the helpdesk. Therefore, device replacement, re-enrollment, and device removal paths must all be tested.

### Offline mode, network loss, and delayed notifications

- If the phone is offline, the push may not arrive. The IdP should handle **timeout/expired**, never defaulting to approved.
- If a push arrives late after the challenge expired, tapping Approve must never establish a valid session.
- Another enrolled, policy-accepted authentication method may be supported, without automatically downgrading to a weaker channel merely because push delivery failed.
- If the device receives multiple concurrent requests, the app must display and respond to **the exact challenge**; never apply outcome A to transaction B.
- Push transport delivery status is insufficient proof that the authenticator performed authentication.

## 11. Testing push authentication

Testing must cover **normal flows, denied flows, distributed failures, and JML events**. Use authorized test accounts and devices in isolated environments; never flood real users' devices with pushes.

### Test matrix

| ID | Scenario | Expected outcome |
|---|---|---|
| PUSH-01 | ACTIVE User, valid password, valid push, user approves matching challenge. | Completes **the exact session** per MFA policy. |
| PUSH-02 | User taps Deny. | No session issued; denial recorded and suspicious-report path works if supported. |
| PUSH-03 | User does not respond until timeout. | Challenge expires; late callback is not approved. |
| PUSH-04 | Challenge approved twice or duplicate callback. | Only one transition takes effect; no extra unintended sessions issued. |
| PUSH-05 | Unenrolled device sends response. | Denied; never mis-mapped to identity. |
| PUSH-06 | Wrong number matching. | Does not complete MFA for transaction. |
| PUSH-07 | Push sent to wrong User/tenant or wrong authTransactionId. | Denied, alert logged, and binding investigated. |
| PUSH-08 | User receives unexpected burst of pushes. | Rate limiting / risk evaluation applied; never auto-unlocked or bypassed. |
| PUSH-09 | Device revoked after challenge sent. | Response from revoked binding is no longer valid. |
| PUSH-10 | Pre-activation Joiner tries using enrolled push. | Cannot enter business resources before allowed time. |
| PUSH-11 | Mover elevates privilege where policy needs stronger method. | Standard push does not pass required step-up. |
| PUSH-12 | Leaver occurs while challenge is pending. | Pending challenge invalidated; no new session created. |
| PUSH-13 | Post-Leaver stale Joiner job retries. | Does not re-enroll/re-enable authenticator against current source. |
| PUSH-14 | Push transport offline or service error. | Bounded timeout/pending; controlled fallback. |
| PUSH-15 | Two tabs log in concurrently and send two pushes. | Approval unlocks only the corresponding tab/transaction. |
| PUSH-16 | New device enrollment from risky session. | Step-up/identity verification per policy; no unauthorized device added. |
| PUSH-17 | Used recovery code resubmitted. | Denied; no new binding created. |
| PUSH-18 | SSO succeeds without resource role. | App still denies business operation per RBAC/ABAC. |

### A decisive Leaver test

~~~text
test("Leaver cancels pending push"):
    user = createSyntheticActiveIdentity()
    device = enrollSyntheticAuthenticator(user)
    challenge = startLoginAndTriggerPush(user, device)
    assert challenge.state == PENDING

    event = emitAuthoritativeLeaver(
        user.sourceKey,
        effectiveAt = controlledClock.now,
        sourceVersion = 18
    )

    awaitLifecycleConvergenceWithDeadline(event)
    attempt = approveChallengeFromTestDevice(challenge, device)
    assert attempt.denied
    assert noNewSessionWasCreatedFor(challenge.authTransactionId)

    retryStaleJoinerJob(sourceVersion = 16)
    assert user.lifecycleState == TERMINATED
    assert newLoginIsDenied(user)
    assert auditShowsChallengeCancelled(challenge.id)
~~~

Pseudocode illustrates the test contract only. Real systems must explicitly define revocation latency per policy; a test must **fail** when exceeding acceptable bounds rather than assuming every vendor processes instantaneously.

### What to measure beyond PASS/FAIL

- Time from challenge creation to notification receipt and IdP verification of response.
- Rate of denied, expired, duplicate, or risk-flagged challenges.
- Number of unexpected pushes a User receives in a defined window.
- Time to revoke authenticators after lock request or Leaver.
- Accounts without valid recovery methods and bindings lacking owners.
- Drift between IdP state and actual usable permissions in applications.

## 12. Auditing, privacy, and monitoring

A push authentication log should support investigations without becoming a secret store.

| Log attribute | Meaning |
|---|---|
| identityId / IdP User ID | Identify exact principal and namespace. |
| challengeId, authTransactionId, correlationId | Trace response to the exact transaction. |
| authenticatorId or protected device reference | Know which device participated without exposing secrets. |
| method, policy version, assurance context | Prove which policy the method satisfied. |
| createdAt, respondedAt, expiresAt | Measure latency and detect late callbacks. |
| result: APPROVED/DENIED/EXPIRED/CANCELLED | Distinguish behavior and spot anomalies. |
| reason/risk flags | Detect push fatigue, anomalous enrollment, Leaver, or revoked device. |
| JML event/version/effectiveAt | Tie login to point-in-time lifecycle state. |
| target application/clientId | Assess authentication context and impact. |

### Sample internal record

~~~json
{
  "eventType": "PUSH_MFA_CHALLENGE",
  "identityId": "ID-LAN-2041",
  "authTransactionId": "auth-tx-518",
  "challengeId": "push-993",
  "authenticatorRef": "device-binding-17",
  "clientId": "crm-web",
  "method": "PUSH_NUMBER_MATCHING",
  "policyVersion": "auth-policy-v8",
  "createdAt": "2026-12-01T09:10:00+07:00",
  "respondedAt": "2026-12-01T09:10:12+07:00",
  "result": "DENIED",
  "reason": "USER_REPORTED_UNEXPECTED_REQUEST",
  "correlationId": "corr-7211"
}
~~~

This is illustrative data, not a standard OIDC, SAML, SCIM, or push service schema. **Never log passwords, OTP seeds, private keys, recovery codes, cookies, or raw access/refresh tokens.** Location and device details may be privacy-sensitive; collect only for defined security purposes with restricted read access and retention limits.

### Operationally valuable alerts

- Multiple pushes generated for a User within a short period while the User repeatedly fails to approve.
- Repeated Deny/Report followed by an Approve in an unusual context.
- New device enrollment following a streak of failed logins or recovery.
- Revoked authenticator still producing callbacks or usage attempts.
- Challenges generated after Leaver or account suspension.
- Sudden spikes in late callbacks, delivery errors, or mismatched states.
- Privileged Users holding only standard push methods when policy mandates phishing-resistant MFA.

Do not automatically conclude user fraud solely from an unfamiliar IP location, denied push, or offline phone. Combine evidence, risk triage, and response workflows with accountable owners.

## 13. Practical scenarios

### Scenario A — User repeatedly receives pushes from unknown source

**Context:** Lan is at lunch, not logging into any system, yet her phone receives 20 CRM Approve prompts. A caller claiming to be IT tells Lan to tap Approve to "sync the account."

**Question:** What type of risk is this and what is the proper response?

**Hint:** Signs of **MFA fatigue / push bombing combined with social engineering**. Do not approve. Deny/report suspicious, contact support via a known channel; IAM/Security inspect login attempts, credentials, existing sessions, and apply risk restrictions. Use rate limits, number matching, and strong authentication policies matching sensitivity.

### Scenario B — Number matching matches, yet login page is fake

**Context:** Lan enters her password on a page resembling the real IdP. That site relays the authentication transaction to the IdP and displays the number matching the push in the authenticator app.

**Question:** Why is number matching insufficient to guarantee phishing resistance?

**Hint:** Attackers can relay challenges in real time. Number matching reduces accidental taps but does not bind credentials to **origin/RP** like WebAuthn/FIDO2. For high-risk apps, consider phishing-resistant MFA and login-flow controls.

### Scenario C — Push approval for old session arrives after Leaver

**Context:** HR emits an immediate-effective Leaver while a user still has a pending push. After the IdP receives the Leaver event, the user taps Approve.

**Question:** How should the IdP handle this?

**Hint:** Never allow the approval to create a new session. Check current lifecycle state, cancel or reject the pending challenge, revoke bindings/sessions appropriately, and audit. Also verify target apps have no out-of-policy access paths left.

### Scenario D — Changing phones while keeping the same phone number

**Context:** An employee buys a new phone with the same SIM number. Helpdesk self-enrolls the new device based solely on the caller reading the phone number accurately.

**Question:** Where is the vulnerability?

**Hint:** A phone number does not prove the caller owns the identity or possessed the old authenticator. A recovery workflow, risk-based step-up/re-proofing, revocation of the old binding, and audit are needed; never enroll solely due to matching SIM numbers.

### Scenario E — Mover to administrative account

**Context:** Lan is moved to a cloud admin role. Lan already has approve/deny push MFA, yet policy requires phishing-resistant MFA for admin access.

**Question:** Should standard push MFA remain the sole condition to enter the admin console?

**Hint:** No, if the current method does not satisfy policy. An accepted phishing-resistant method must be enrolled, step-up/PAM/JIT enforced as needed, and old role revocations verified during Mover.

### Scenario F — Push reaches right device yet completes wrong session

**Context:** Lan opens two login tabs simultaneously. The push for tab A is approved, yet tab B also reports MFA completed.

**Question:** Which layer failed?

**Hint:** The IdP or client lacked **transaction binding**. Approval must be bound to a specific `challengeId` and `authTransactionId`; result A must never unlock B. Inspect state machine, compare-and-set, callbacks, and SSO state/nonce if present.

## 14. Self-check questions

**1. Why is a successfully delivered push notification insufficient to prove a user authenticated?**

Because delivery only proves the signal reached the notification channel, not that the User approved via a valid authenticator or that the challenge was bound to the exact session.

**2. Does number matching turn every push method into phishing-resistant MFA?**

No. It reduces accidental approvals, yet can still be relayed in real time; phishing resistance depends on cryptographic mechanisms, origin, RP binding, and implementation.

**3. If a user loses their phone while keeping the SIM number, should push MFA be re-issued automatically?**

No. The principal must be verified via recovery/enrollment workflows, never using a phone number as sole proof.

**4. Does MFA success via the IdP prove the User can access all CRM data?**

No. The application must enforce RBAC/ABAC authorization, tenant, role, resource, and current status checks.

**5. During Leaver, does setting SCIM `active=false` guarantee all pending pushes cannot complete?**

Not by default. The IdP must cancel/reject challenges; check sessions, authenticator bindings, and access paths in applications.

**6. Does Mover necessarily require deleting all MFA devices and re-enrolling?**

No. Changes in assurance level, risk, and permissions must be evaluated; if bindings remain trustworthy, they can stay. More sensitive privileges may require stronger methods.

**7. Can full access tokens or device secrets be logged to debug push failures?**

No. Log minimally with correlation IDs and statuses, mask/strip secrets, and protect read permissions.

**8. When a push does not arrive because the phone is offline, what should the system do?**

Let the challenge expire or handle the error per policy; use only approved, protected fallbacks, never treating timeouts as approved.

## Key takeaway

- **Push authentication** uses an authenticator app on an enrolled device to approve a **challenge bound to the exact session**, commonly as an additional factor in MFA. A push notification is **not** authentication evidence.
- **Secure enrollment**, identity–device–challenge binding, and IdP-side response verification are foundational; never bind accounts solely by email or phone number.
- **MFA fatigue / push bombing**, phishing, late callbacks, device loss, and weak recovery are central risks. Number matching and context display reduce risk yet **are not inherently phishing-resistant**.
- **Joiner** enrolls authenticators for the right person and activates on time; **Mover** re-evaluates assurance and permissions; **Leaver** blocks logins, cancels pending challenges, and revokes related bindings/access paths.
- **IdP/SSO** handles federated authentication, **SCIM** assists provisioning, and **RBAC/ABAC/PAM** enforce authorization. Push approval does not grant all actions and does not guarantee sessions/tokens across all apps have been revoked.
- Design **rate limits, single-use challenges, transaction binding, negative testing, readback, auditing, and secure recovery** to resist abuse and reduce residual access throughout the entire identity lifecycle.
