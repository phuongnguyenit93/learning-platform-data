# Push Notification Approval and Device Binding

**Push approval** is an authentication method in which a sign-in or sensitive-action request is sent to an **authenticator app on a registered device**. The user reviews the request and chooses to approve or deny it. This reduces manual code entry, yet a simple "Approve" notification **does not automatically prove** the user controls the right device or truly understands what they are approving.

For authentication to be meaningful, the system must link **account – device/authenticator – specific request – response proof – sign-in session**. This is the problem of **device binding** and **transaction binding**.

This lesson belongs to the **Communication Channel Authentication** chapter of the multi-factor authentication (MFA) module. It covers push mechanisms, device enrollment, approval flows, defending against **MFA fatigue/push bombing**, device replacement or revocation, and security limitations. This is programming-language-independent security knowledge.

After this lesson, you will be able to explain why **successfully sending a push is not successful authentication**, distinguish push tokens from device-bound keys, describe conditions for a verifier to accept a response, and design safe test cases.

## 1. Push approval differs from OTP and ordinary notifications

Some services authenticate by sending codes via SMS/email. With **push approval**, the user usually acts inside an **authenticator app** on a device instead of reading a code and typing it into a website.

| Mechanism | What the user does | Evidence the verifier must check |
|---|---|---|
| **SMS/email OTP** | Reads a code and enters it into the sign-in session. | Valid code, right transaction, unexpired, unused; channel quality must be evaluated. |
| **TOTP** | Opens the code-generating app and enters the code. | Code derived from registered seed and accepted time step. |
| **Simple push approval** | Taps "Approve" in the app. | Response must come from an authenticated channel/app, matching account, device, and request; do not trust a client click alone. |
| **Push + number matching** | Enters/selects the number shown on the sign-in screen in the authenticator app. | Valid response from registered device, number matches pending request, policy met. |
| **Push with cryptographic device proof** | Opens app, performs local verification if needed, approves. | Signature/MAC or equivalent proof from registered credential bound to challenge/transaction. |
| **WebAuthn/FIDO2** | Confirms on authenticator per protocol flow. | Signature, challenge, RP ID/origin, user presence/verification, and WebAuthn conditions. |

**Push approval is not inherently phishing-resistant MFA.** Number matching, displaying location/device, or requiring app unlock can reduce accidental approvals, but they are not the same as WebAuthn's **origin/RP ID** binding. If an attacker tricks a user into approving the attacker's own sign-in transaction, an ordinary push flow can still be bypassed.

### When is push an MFA factor?

Push typically represents **possession proof** of a registered device/authenticator. If the system previously verified an independent factor—such as a password—and the verifier cryptographically or securely verifies the possession proof, this **can** be an MFA workflow.

However, a notification sent to a phone **is not automatically a factor**. A click on "Agree" in a spoofed UI or a client-asserted JSON request saying `approved=true` has no value if the server does not authenticate the device and transaction. If the action merely resumes an existing session without checking a new independent factor, it must not be called "freshly performed MFA."

## 2. Components and trust boundaries

| Component | Role | What to avoid |
|---|---|---|
| **User** | Initiates sign-in or reviews actions on the device. | Assuming the user saw the request just because a push was sent. |
| **Application / Relying Party (RP)** | Requests authentication, decides access after a trusted result. | Trusting an "MFA passed" flag sent by the browser. |
| **Identity Provider (IdP) / Authentication Server** | Manages accounts, sign-in requests, policies, and auth sessions. | Issuing a full session while approval is still pending. |
| **MFA Verifier** | Manages challenges, credentials, and verifies responses. | Checking only the request ID while skipping device authentication. |
| **Authenticator app on device** | Receives request, displays context, collects confirmation, generates verifiable response. | Silently auto-approving simply because a notification arrived. |
| **Push delivery system** | E.g., Apple Push Notification service or Firebase Cloud Messaging: delivers signals to the app. | Treating a delivery token or "delivered" callback as proof of user consent. |
| **Credential / Device Registry** | Stores account–authenticator bindings, public keys/metadata, active/revoked state. | Using only a phone number or device name as the sole basis. |
| **Session & Audit Services** | Completes the right session, logs events, and supports revocation. | Logging secret contents or allowing approval replay. |

```mermaid
flowchart LR
    B["Browser / Sign-in Client"] --> RP["RP Application"]
    RP --> IDP["IdP / Authentication Service"]
    IDP --> V["MFA Verifier + Policy"]
    V <--> R["Credential & Device Registry"]
    V --> P["Push Delivery Service"]
    P --> A["Registered Authenticator<br/>on Device"]
    A -. "Approval proof<br/>over protected channel" .-> V
    V --> IDP
    IDP -. "Verifiable result" .-> RP
    RP --> S["Application Session"]
```

The diagram shows **functional roles**: the IdP, verifier, and registry may be a single service; responses from the authenticator can go to the IdP/verifier API over TLS rather than back through the push delivery system.

### Three paths to distinguish

1. **Notification delivery path:** verifier → push service → device app. This is the **path signaling pending work**; it can be delayed, duplicated, dropped, or hidden.
2. **Proof generation path:** user → authenticator app → registered key/credential. This is where user presence/intent is confirmed per policy.
3. **Result return path:** authenticator → verifier → IdP/RP. Only results verified by the verifier, matching the session and request, may change authentication state.

Do not conflate these three paths.

## 3. What does "device binding" actually bind?

The phrase "trusted device" can refer to many different mechanisms. They **do not have equivalent protective strength**.

| Data or mechanism | What can it prove? | What can it NOT prove? |
|---|---|---|
| **Push delivery token** | The push system has an address to deliver a notification to an app installation. | Who tapped Approve, whether the device holds an auth key, or whether the request is valid. |
| **Device ID/installation ID** | Helps identify or manage an app install/device in the registry. | Can be copied/spoofed depending on generation and storage; not proof of possession on its own. |
| **"Remember this device" cookie** | The client previously had a recorded session/state. | Does not prove the user currently controls an independent authenticator. |
| **Device-protected private key + verifier-stored public key** | The device holding the key can sign the challenge under key-protection policy. | Does not automatically prove the user understood the request; compromised device remains a risk. |
| **Local user verification** | PIN, biometrics, or device unlock was enforced before credential use. | Does not send biometric evidence to the server or bind the result to a website. |
| **Attestation/device integrity assessment** | Provides signals about hardware, environment, or credential provenance depending on platform. | Does not guarantee the device is malware-free and does not replace transaction verification. |

**Preferred design:** issue a **unique credential per authenticator**, with the private key protected by platform capabilities and the public key stored in the registry. Upon approval, the authenticator produces proof bound to the challenge and transaction details. This is a stronger cryptographic binding pattern than trusting a delivery token alone.

Systems may support other binding styles, but must **explicitly state their assurance level and risks**. Do not call a push token or device fingerprint a "cryptographic key" if it cannot prove possession of a secret/key.

## 4. Device enrollment flow (*enrollment/binding*)

A device must be **securely enrolled first** before being used for approvals. If someone who knows only the password can add their own phone unchecked, the system has created an **MFA bypass path**.

### Recommended enrollment steps

1. The user enters authentication-factor management from a **sufficiently trusted session**.
2. The service requires **re-authentication or step-up** proportional to the risk of adding a new authenticator.
3. The server creates an **enrollment transaction** bound to the account, expiration, and nonce/challenge.
4. The authenticator app installed on the device generates or activates a **unique credential**, such as a key pair protected in the platform's secure keystore when available.
5. The device sends enrollment data such as the **public key**, credential ID, and required proof over an authenticated channel.
6. The verifier checks the challenge, enrollment authority, credential origin, and proof per policy; if applicable, it evaluates attestation or key-protection status.
7. The registry binds the credential to the **exact account**, **active** status, device metadata, and usage policy.
8. The system tests a device verification step if needed, **notifies about the device addition** over a trusted channel, and writes an audit log.
9. The user is guided to set up appropriate **backup/recovery methods**.

```mermaid
sequenceDiagram
    actor U as User
    participant C as Account Management Session
    participant IDP as IdP / MFA Policy
    participant A as Authenticator App on Device
    participant V as MFA Verifier / Registry
    U->>C: Request to add device
    C->>IDP: Enrollment request
    IDP->>IDP: Re-auth / step-up and permission check
    IDP->>V: Create time-limited enrollment challenge
    V-->>C: Enrollment challenge
    U->>A: Confirm device enrollment
    A->>A: Generate/protect unique credential
    A->>V: Public key + enrollment proof
    V->>V: Verify challenge, account binding, policy
    V-->>IDP: Credential bound
    IDP-->>U: Notification of newly added device
```

The diagram is a **flow model**, not a complete protocol. When a device enrolls via QR or pairing code, that code must be **random, time-limited, single-use, and bound to the right transaction/account**; a static QR or guessable code must never attach a device to an account.

### Questions to answer during enrollment

- Who has permission to add a device? Is someone who only knows the password enough?
- Where is the key generated and protected? Is it backed up/synced to other devices, and does the assurance level change?
- Does the registry have a distinct credential ID for **each device**?
- When the delivery token changes on app reinstall or OS rotation, how is it updated **without re-granting enrollment privileges**?
- When replacing a phone, what method proves account ownership if the old device is lost?
- Does the user receive a secure notification when a device is added/removed?

**Ideally, private keys never leave the device** when policy requires a device-bound credential. If a mechanism allows key syncing or backup, explicitly document that this no longer guarantees "one key resides on only one physical device"; policy must rest on **actual credential properties**, not just device labels.

## 5. Push sign-in approval flow

Consider an example: the user enters the correct password in the browser and the IdP requests second-factor authentication on the registered phone.

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant IDP as IdP / Login Service
    participant V as MFA Verifier
    participant P as Push Gateway
    participant A as Registered Device
    U->>B: Sign in with primary factor
    B->>IDP: Submit primary evidence
    IDP->>IDP: Primary verified, full session not yet issued
    IDP->>V: Create MFA request for account + session
    V->>V: Generate request ID, nonce, TTL, matching number (if used)
    V->>P: Send push signal to registered device
    P-->>A: Notify pending request
    V-->>B: Display waiting screen / number to match
    U->>A: Open app, review details, approve or deny
    A->>A: Local user verification per policy
    A->>V: Response with proof and transaction binding
    V->>V: Verify key, challenge, state, TTL, anti-replay
    V-->>IDP: Result for exact authentication transaction
    IDP->>IDP: Complete required authentication level
    IDP-->>B: Continue valid sign-in flow
```

**Conditions that must hold before issuing a session:**

- **Primary factor** succeeded, if policy requires password plus push.
- Authenticator is registered to the **exact account**, active, and not revoked.
- Approval result matches the **request ID/challenge**, is unexpired, and has not been consumed.
- Proof is verified against the credential of the **authorized device**.
- If policy requires user presence/verification, the authenticator provides corresponding proof or assurance.
- **One request is completed only once**, not approved multiple times via retries or parallel connections.
- IdP/RP only issues a session after receiving a **trusted result** from the verifier, never because the browser self-reports `approved=true`.

### In-app approval differs from tapping a notification button

A lock-screen notification may be seen or acted upon while the device is still locked; this carries risks depending on platform and policy. For sensitive accounts, direct users **into the authenticator app**, display request details, and perform appropriate local verification before generating proof. Do not place secrets, session tokens, or unnecessary personal data directly in the push payload.

## 6. Number matching and contextual information

**Number matching** forces the user to match a short number on the sign-in screen with the authenticator app. For example:

1. The browser for the legitimate transaction displays **42**.
2. The authenticator app asks "Enter or select the number shown where you are signing in."
3. The verifier accepts only if the response from the registered device matches the **number of the active transaction**.

The number **42** here is merely illustrative, not a code reusable across multiple transactions.

### What does number matching help with?

- Forces the user to **associate** the push request with an active sign-in screen.
- Reduces reflexive "Approve" taps on unexpected pushes.
- Provides an extra signal to detect requests not belonging to current activity.

### What can number matching NOT do?

- Does not verify that **the open website is the legitimate website**.
- Does not stop an attacker from **relaying the number to the victim via phone/chat/phishing page** to trick them into approving the attacker's session.
- Does not replace device signatures/proofs, anti-replay, or attempt limits.
- Does not protect session tokens stolen after MFA.

**Distinction:** *transaction ID/nonce* provides cryptographic and state binding **on the server**, whereas the **displayed number** mainly helps the user recognize the transaction. Short displayed numbers **should not be used as the sole authentication secret**.

### What context should be shown?

The authenticator app should display enough details for the user to evaluate:

| Data on approval screen | Benefit | Limitation |
|---|---|---|
| Name of service/app requesting sign-in | Spot unwanted services. | Display name must come from a trusted source, not blindly trusted from client input. |
| Action: "Sign in," "Add device," or "Confirm transaction" | Distinguish risk levels. | Overly generic labels lead to accidental approvals. |
| Device/browser and approximate location | Hint to detect abnormal behavior. | IP geolocation is imprecise; VPNs/proxies skew it. |
| Timestamp and matching number | Helps verify the right request. | Requires expiration and protection against delayed requests. |
| Critical transaction details (if any) | User knows **what they are about to approve**. | Data must be integrity-bound to the transaction by the server. |

Never ask users to **reveal the matching number to support staff or strangers**. The safety rule for users is: **if you did not actively initiate sign-in or do not recognize the transaction, deny and report**.

## 7. Binding responses to device and transaction

An approval response should contain these fields or equivalent properties:

| Field/property | Purpose |
|---|---|
| **Account ID / subject** | Identifies which account has permission to sign in. |
| **Credential/device ID** | Selects the registered credential and active/revoked status. |
| **Authentication transaction ID** | Ties to the specific pending sign-in request. |
| **Challenge/nonce** | Prevents reusing a response from another request. |
| **Expires at / issued at** | Limits the approval window. |
| **Action/context digest** | Ties to "sign in" or server-canonicalized sensitive action details. |
| **User verification/presence evidence** | Tells the verifier whether local user-verification policy at the authenticator was met. |
| **Cryptographic proof** | Proves the device/credential holds the key and confirms protected content. |
| **State transition** | Ensures the challenge is consumed only once. |

### Conceptual verification pseudocode

```text
verify_push_approval(transaction_id, device_id, proof):
    txn = load_pending_authentication_transaction(transaction_id)
    if txn is missing or expired or already_consumed:
        return DENIED

    if rate_limit_exceeded(txn.account, txn.device_id):
        return DENIED

    credential = load_active_credential(txn.account, device_id)
    if credential is missing or not_allowed_by_policy:
        return DENIED

    if not verify_cryptographic_proof(
        credential.public_key,
        txn.challenge,
        txn.account_id,
        txn.action_digest,
        proof
    ):
        return DENIED

    if not verify_user_intent_and_local_verification(txn.policy, proof):
        return DENIED

    if not atomically_consume_challenge_and_mark_transaction_verified(txn):
        return DENIED

    record_audit_without_secrets(txn)
    return VERIFIED_FOR_THIS_TRANSACTION_ONLY
```

This is a **logic sketch**, not production-ready code. In real systems, proof format, algorithms, signature checks, device handling, and state transitions must follow an evaluated protocol and maintained libraries. If a push product does not use asymmetric keys, document **how proof is equivalently authenticated**; never treat a sent push notification or a `device_id` string as sufficient.

### Transaction binding for step-up

Suppose a user wants to **change a payout bank account**, **change a recovery phone number**, or **add a security key**. A push prompt saying only "Confirm" is hard to evaluate.

Proper design binds the response to **server-canonicalized action details**—such as the operation, target of change, and transaction ID. If transaction data changes after approval, the system must **require re-authentication** or reject, never reusing a prior approval for a new transaction.

Do not send unnecessary sensitive details through push infrastructure; send a minimal notification so the authenticator app **fetches transaction details from the backend over a protected channel**.

## 8. Request states and asynchronous handling

Push does not guarantee immediate, in-order, or exactly-once delivery. The verifier must manage **state on the server**, not decide based on UI state.

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> APPROVED: Valid proof, transaction unexpired
    PENDING --> DENIED: User denied
    PENDING --> EXPIRED: Timed out
    PENDING --> CANCELLED: Sign-in session cancelled
    PENDING --> LOCKED: Abuse / too many attempts
    APPROVED --> CONSUMED: Completed right session and policy
    DENIED --> [*]
    EXPIRED --> [*]
    CANCELLED --> [*]
    LOCKED --> [*]
    CONSUMED --> [*]
```

The states are illustrative. In implementation:

- **Approved** must be a verified result from the verifier, not the push gateway reporting "delivered."
- **Late arrival:** valid response but expired transaction → **reject**; never automatically open a new session.
- **Duplicate arrival:** same proof submitted twice → at most **one successful consumption**.
- **Out of order:** "Deny" from an old request does not alter a new transaction.
- **Concurrency:** two authorized devices approve the same transaction → policy must decide who can complete it, transitioning state atomically to avoid issuing unintended extra sessions.
- **Cancelled login:** user closes or cancels the sign-in screen → cancel the pending transaction so late responses cannot reopen access.
- **Push not received:** provide bounded retries or a mechanism to open the app and check pending requests; never skip MFA to "preserve UX."

If running multiple verifier instances, store challenge state in a system with **appropriate consistency**. Do not let each instance hold unsynchronized local `PENDING/APPROVED` state and simultaneously accept the same request.

## 9. Primary threat: MFA fatigue / push bombing

**MFA fatigue** occurs when an attacker repeatedly triggers approval requests, hoping the victim grows tired, distracted, or assumes it is legitimate and approves. Sometimes attackers also impersonate support staff to tell the user to approve.

```mermaid
flowchart TD
    A["Attacker knows first factor<br/>or exploits push-trigger path"] --> B["Generates many MFA requests"]
    B --> C["Phone continuously shows notifications"]
    C --> D{"Does user recognize<br/>requests they did not initiate?"}
    D -->|Yes| E["Deny, report, raise alert"]
    D -->|No| F["Risk of accidental Approve tap"]
    F --> G["Verifier accepts response if protections are weak"]
    G --> H["Session takeover risk"]
    I["Rate limit + number matching + context display<br/>+ device proof + abuse detection"] -.-> B
```

### Defensive measures

1. **Limit push request rates** per account, credential, transaction, and source signals. Prevent an unwanted party from harassing a user indefinitely.
2. **Number matching** or mechanisms requiring deliberate interaction rather than blind one-tap approval.
3. Display clear **service, action, and context** inside the authenticator.
4. Provide a prominent **Deny / "This wasn't me"** button, treating it as a suspicious event when appropriate.
5. Require **opening the app and local verification** for high-risk accounts/operations.
6. Use **time-limited, single-use challenges**, rejecting any improperly bound response.
7. Do not allow weaker **fallbacks** to be triggered easily when push is denied or times out.
8. Alert when an account repeatedly **passes the password step but fails MFA**; investigate potential first-factor compromise.

**Note:** rate limits must account for **denial-of-service (DoS)** risk. A policy that hard-locks an account after a few externally triggered requests could block the legitimate user from signing in. Balance spam reduction, anti-guessing, and legitimate recovery.

## 10. Attacks that push does not stop on its own

| Threat | Scenario | Additional protection layers needed |
|---|---|---|
| **Phishing/social engineering** | Victim is persuaded to approve an attacker's session. | Phishing-resistant methods like WebAuthn/FIDO2; guidance, transaction context, and risk evaluation. |
| **Push fatigue** | Requests arrive nonstop until victim mis-taps. | Rate limiting, number matching, context display, deny/report. |
| **Stolen device** | Phone is lost and app remains unlocked/weakly locked. | App/device lock, local verification, credential revocation. |
| **Malware or compromised app** | Device/app can be controlled or transaction details altered. | Key protection, integrity signals where appropriate, alerts, revocation, and transaction checks. |
| **Recovery channel takeover** | Attacker adds their own device via weak reset procedure. | Step-up, identity verification, approved support workflow, audit. |
| **Post-MFA session theft** | Authenticated cookie/token is stolen. | Session protection, token rotation/revocation, re-authentication for sensitive actions. |
| **Replay/race** | One response used to complete multiple requests. | Nonce, expiration, atomic state transitions, transaction binding. |
| **Push token exposure or change** | Delivery system flawed or token copied. | Do not use push tokens as proof; cryptographic credentials and secure token updates. |
| **API/legacy auth flaws** | Another sign-in path bypasses MFA requirements. | Enforce MFA policy consistently at the IdP and all session-issuing paths. |

### Push approval and phishing resistance

Number matching makes accidental taps harder, but an attacker can still **use a fake site or scam call to ask the user to read and enter the matching number**. A device signature proves a credential approved the data it was given; if the user is tricked into approving the wrong context, the signature **does not automatically prove legitimate user intent**.

For admin accounts or high-risk transactions, consider **WebAuthn/FIDO2** meeting standard phishing-resistance requirements, combined with session security and proportional recovery workflows.

## 11. Changing phones, lost devices, and revocation

**Device binding** only matters if the system manages the authenticator's entire lifecycle.

### When the user changes phones

A secure workflow might be:

1. Use the **old device or a sufficiently strong backup factor** to verify the request to add a new device.
2. Perform a fresh enrollment with a distinct credential for the new phone.
3. Verify a test check, then decide whether to keep both devices or revoke the old one per policy.
4. Log an audit event, notify via a registered channel, and allow the user to view active devices.

Do not **directly copy push tokens** or assume reinstalling the app means the old credential is still held. Keys may be wiped upon reinstall or follow separate backup/sync policies; verify credential status instead of relying on device names.

### When a device is lost or suspected compromised

- Let the user **report it lost**, locking/revoking that device's credential through an identity-verified path.
- Reject any new proof from a revoked credential.
- Review **pending transactions and sessions**, cancel old push requests, and assess whether sessions must be revoked.
- Notify about device removal/addition via a trusted channel; record administrative audit trails.
- Guide re-enrollment via backup methods or an appropriate recovery process.

### Recovery is a high-risk path

If a user only needs a password to click "Don't have my phone" and add a new authenticator, an attacker who knows the password can **bypass MFA**.

Separate **authority to use an authenticated session**, **authority to change authenticators**, and **authority to perform recovery**. High-risk actions require re-authentication/step-up or policy-based identity verification, attempt limits, auditing, and notifications.

Do not treat **phone numbers, SMS, or email** as sufficient identity proof for every scenario. These channels are subject to forwarding, mailbox takeover, or SIM swap.

## 12. Push approval in systems using IdP and SSO

An RP application might not issue pushes itself. Often an **IdP** manages sign-in, the MFA verifier, and the credential registry, then issues an **assertion/token** over protocols like OpenID Connect (OIDC) or SAML.

Chain of responsibility:

1. RP initiates a valid authentication request with the IdP.
2. IdP verifies the first factor and requests push per policy.
3. Verifier receives and validates proof from the registered authenticator.
4. IdP completes the transaction and issues the authentication result.
5. RP validates the signature, issuer, audience, expiration, and corresponding protocol bindings before creating an app session.
6. RP enforces **authorization** for resources; MFA does not automatically grant administrative privileges.

If the IdP issues `acr`, `amr`, or `auth_time`, the RP can use these claims per the **designed trust contract** to determine authentication level/method and time. Do not assume all IdPs use the same `amr` values or that a string like "push" automatically guarantees sufficient protection.

### Do not confuse sign-in approval with transaction approval

A "Are you signing in?" push does not automatically authorize later changing a payout account, adding a credential, or exporting sensitive data. High-risk actions require **step-up/freshness** and possibly **transaction-specific approval** bound to the action details. Stale authentication results should not remain valid indefinitely for new operations.

## 13. Monitoring, alerting, and data protection

Useful logs for MFA investigations include:

- **Request ID**, minimized account/credential ID, state transitions: created – sent – pending – approve – deny – expired – consumed.
- Timestamps, method, device active/revoked status, retry counts, and generic failure reasons.
- Push frequency per account over time, **deny** or "not me" events.
- Device add/remove/change and recovery events, with associated actor/approvals.
- Delivery failure rates, verifier errors, requests approved after transaction expiration.
- Unauthorized sign-in attempts passing the primary factor.

**Do not log:** private keys, session tokens, recovery codes, OTP seeds, raw biometrics, sensitive challenge contents, or push payloads with unnecessary personal data. Push delivery tokens must also be protected as sensitive app/device identifiers, even though they are **not authentication factors**.

### Some quality metrics

| Metric | Question to answer |
|---|---|
| Valid approval rate / requests | Are users able to complete the flow? |
| Sudden spike in Deny / "not me" | Signs of push fatigue, primary credential compromise, or product bug? |
| Pushes per account over a time window | Request bombing or unintended notification loops? |
| Time from request to verification | Push delivery issues or confusing UX? |
| Approvals for wrong/expired transactions | State bugs or replay/race issues? |
| Authenticator change/reset counts | Is recovery becoming a weak exploitation path? |
| Accounts using WebAuthn/FIDO2 | Coverage of phishing-resistant methods for risk groups? |

Do not optimize solely for "highest Approve rate possible" at the expense of ignoring suspicious requests; a **correct Deny** is also a successful security outcome.

## 14. Example analysis of a denied sign-in attempt

Suppose a user is working on their computer, has not requested any new sign-in, yet their phone receives a push:

```text
Service: Organization Admin Portal
Action: Sign-in from new browser
Time: 14:32
Request: Please confirm
```

**The user should:** not approve, select **Deny / Not me**, and report through official security support channels. Never read number-matching digits to callers claiming to be support.

**The system should:**

1. Close the corresponding sign-in request without creating a session.
2. Log the denial event and investigate whether the primary factor was exposed.
3. Rate-limit further push requests if spam is indicated.
4. Alert the user about related activity and assist in credential rotation if warranted.
5. Check whether other sign-in paths or existing sessions are being abused.

**Do not jump immediately to:** "an unexpected push definitely means the password leaked." Some systems allow triggering push requests in various states or have integration bugs. Still, it is a **signal worth investigating**, never to be dismissed as normal.

## 15. Functional and security test matrix

| Scenario | Test condition | Expectation |
|---|---|---|
| **Valid flow** | Primary passed, registered device receives push, user approves right request. | Verifier validates proof and issues result for **exact transaction**. |
| **Push only sent** | Gateway reports delivered but no device response yet. | Transaction stays **PENDING**, no session issued. |
| **Wrong device** | Response uses credential not belonging to account. | Rejected. |
| **Revoked device** | Signature from a revoked credential. | Rejected even if proof verifies cryptographically. |
| **Wrong number matching** | Matching number does not belong to transaction. | Not approved; handled per attempt-limit policy. |
| **Replay** | Resubmits already accepted proof. | Rejected on retry; no extra session created. |
| **Expired request** | Approval arrives after TTL. | Rejected; old request not revived. |
| **Cancelled login** | User cancels in browser before approving. | Late response must not complete login. |
| **Two concurrent responses** | Two devices/instances process one transaction. | At most one state transition succeeds. |
| **Duplicate push delivery** | Gateway delivers the same notification multiple times. | Single transaction, no multiple opportunities to issue sessions. |
| **User selects Deny** | Valid denial response received. | Transaction cannot be re-approved using old response. |
| **Push bombing** | Many requests in a short span. | Rate-limited/alerted; user not harassed indefinitely. |
| **App replaced/reinstalled** | Delivery token changes or credential is gone. | Do not assume it is the bound device; require appropriate re-verification/re-enrollment. |
| **Push delivery token leaked** | Can send notifications but lacks authenticator key. | Must not forge valid approval using token alone. |
| **Insufficient recovery privilege** | Someone knowing only password tries adding a new authenticator. | Blocked by step-up/recovery policy. |
| **Cross-session response** | Response from transaction A sent for B. | Rejected due to challenge/transaction binding mismatch. |
| **Sensitive action altered after approval** | Transaction target changes between request and execution. | Prior approval invalid for new data. |
| **Push channel offline** | Device does not receive notifications. | Controlled retry/fallback available without bypassing MFA. |

**How to test:** use **staging** accounts, devices, and systems within authorized testing scope. Do not use others' real credentials or spam push notifications to unauthorized user accounts.

## 16. Design and operations checklist

- [ ] Clearly distinguish **push delivery** from **authenticator approval proof**.
- [ ] Do not use push tokens, device IDs, or trusted-device cookies as sole proof of possession.
- [ ] Enrollment binds a **distinct credential per authenticator** to the account after appropriate re-auth/step-up.
- [ ] Credentials and keys are protected throughout their lifecycle; registry supports active/revoked states.
- [ ] Challenges/transactions include ID, nonce, expiration, account binding, and action to confirm.
- [ ] Verifier accepts only responses verified against the device, exact transaction, and policy.
- [ ] Use number matching or clear user-intent mechanisms while understanding their **phishing-resistance limits**.
- [ ] Display trusted service name, action, timestamp, and context to the user.
- [ ] Do not silently approve merely because a push arrived; consider local user verification for sensitive operations.
- [ ] Every request is consumed only once, with atomic state transitions under retries/concurrency.
- [ ] Cancellation, expiration, and denial never leave unintended sign-in access.
- [ ] Enforce rate limits against push bombing, Deny/Not me workflows, and anomaly alerts.
- [ ] Have processes for device change/loss/revocation, with recovery no weaker than account security requirements.
- [ ] MFA results to the RP travel over trusted protocols bound to the right session; RP checks authorization separately.
- [ ] Sensitive transactions use step-up and transaction binding rather than reusing stale authentication pushes.
- [ ] Logs contain no secrets, raw biometrics, or session tokens; restrict viewer access and retention.
- [ ] Test replay, race conditions, wrong device, wrong transaction, late pushes, recovery bypass, and revoked devices.
- [ ] Evaluate high-risk groups for **phishing-resistant MFA** such as WebAuthn/FIDO2.

**Conclusion:** Push approval is only secure when a **time-bounded authentication request** is tied to a **registered device/authenticator**, and the verifier validates **response proof for the right account, right transaction, and right time**. A push delivery token only transports notifications; it is not an authentication factor. Number matching and context help reduce accidental approvals, but do not eliminate phishing or session hijacking. Systems must combine secure device enrollment, credential possession proof, user-intent controls, anti-replay, abuse limits, and strict recovery.

### References

- [NIST SP 800-63B — Authentication and Authenticator Management (out-of-band authentication)](https://pages.nist.gov/800-63-4/sp800-63b.html)
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html)
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
- [OWASP — Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html)
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [W3C — Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-3/)
- [OpenID Connect Core — Authentication and ID Tokens](https://openid.net/specs/openid-connect-core-1_0.html)
