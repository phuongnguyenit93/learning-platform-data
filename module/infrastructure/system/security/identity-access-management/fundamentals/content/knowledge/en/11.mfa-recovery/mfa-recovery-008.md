# MFA fatigue

**MFA fatigue** is a condition where users become annoyed, distracted, or conditioned to approve requests due to receiving too many multi-factor authentication prompts. In a **push bombing** attack, an attacker deliberately triggers consecutive MFA prompts, hoping the user approves a request they did not initiate.

The exploited weakness lies in how the system requests and interprets approval. Attackers may not need to break cryptographic algorithms or extract device keys; they try to get the device owner to confirm someone else's transaction. Consequently, simply having MFA enabled is insufficient to conclude all authentication flows resist this attack style.

In IAM, defense requires coordinating challenge design, prompt rate controls, authentication methods, monitoring, and account recovery. After this lesson, learners will be able to recognize MFA fatigue, explain the role and limits of number matching, and describe how to handle an unwanted approval prompt.

## 1. Mechanism targeting user approval

A common case is when an attacker already possesses the user's password and submits it into a login flow using push MFA. Each time the flow continues, the account owner's device receives another prompt.

Users may approve because they:

- Assume the prompt comes from an app auto-reauthenticating.
- Tap accidentally while busy with something else.
- Want the repeated notifications to stop.
- Are persuaded by someone impersonating support that confirmation is needed to fix an error.

OWASP describes MFA fatigue as sending repeated push prompts, potentially combined with social engineering, to wear users into eventually approving. Recommended controls include challenge-response such as number matching, push rate limits, and anomaly monitoring. [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#mfa-fatigue-push-notification-bombing)

Not every system requires a password before sending a push. Some passwordless or authentication-initiation flows start differently. Thus, unexpected prompts are an investigation signal, but not by themselves conclusive proof that a password was leaked across every architecture.

Nor is every burst of prompts an attack. Buggy apps, SSO loops, or uncontrolled retry logic can produce a similar experience. Systems must distinguish root causes while protecting users from unverified requests.

## 2. Event chain and impact scope

```mermaid
flowchart TD
    A[Another party initiates auth transaction] --> B[System sends push to account owner]
    B --> C{Did user initiate this transaction?}
    C -->|No| D[Deny or report suspicious prompt]
    C -->|No, yet approved| E[Other party's transaction passes MFA]
    D --> F[System applies controls and investigates]
    E --> G[May issue session or elevate assurance]
    G --> H[Access per account's existing permissions]
```

One approval can create a login session, complete step-up, or authorize a sensitive action depending on challenge purpose. Risk lies not only in how many notifications were sent, but also in the outcomes granted once the user approves.

Successful MFA does not create new roles. However, if the account already holds broad administrative rights, a hijacked session can exercise those exact permissions. Least privilege and privilege management reduce blast radius when an authentication step is bypassed.

If an attacker already holds a valid session, changing the password may not invalidate that session. Incident response must examine sessions, refresh tokens, remembered devices, and post-login changes rather than updating only a password column.

## 3. Distinguishing from other MFA issues

| Issue | Primary mechanism | Relationship to MFA fatigue |
|---|---|---|
| Push bombing | Triggers many prompts to induce unwanted approval | Typical exploitation method |
| Real-time phishing | Leads user through a fake flow and relays credentials | Can bypass some methods without sending multiple pushes |
| OTP theft | Obtains code and uses it while valid | Does not require user to tap push approval |
| SIM swap | Hijacks code/call delivery via phone number | Targets communication channel |
| Session hijacking | Steals post-authentication session artifact | May not need to trigger a new challenge |
| Login loop from app bug | Repeats requests due to integration or retry bugs | Causes fatigue without proving an attacker exists |

TOTP usually has no push approval button per login, so it lacks that exact blind-approval trigger. Yet users can still be tricked into handing over codes. Replacing a method with TOTP requires evaluating overall policy rather than calling it immune to all MFA attacks.

Conversely, a screen showing an "Approve" button does not prove the design shares the same risk as unbound remote push. Examine how requests are initiated, bound to devices, and verified per transaction.

## 4. How number matching reduces blind approvals

In a typical number-matching flow:

1. The user actively starts signing in on an interface.
2. That interface displays a matching value for that transaction.
3. The authenticator app requires the user to enter or select the matching value per the provider's mechanism.
4. The server verifies the response against the exact transaction, device, and expiration.

If receiving an unsolicited push, the user has no login interface they initiated to match against. This adds an explicit condition for approval rather than a habitual button tap.

CISA recommends number matching to reduce MFA fatigue where organizations cannot yet deploy phishing-resistant MFA. The document explains that matching forces user interaction with context on the login interface rather than merely tapping approve. [CISA — Implementing Number Matching in MFA Applications](https://www.cisa.gov/sites/default/files/publications/fact-sheet-implement-number-matching-in-mfa-applications-508c.pdf)

The matching value is not a new password, backup code, or independent factor just because an input box was added. It belongs to the authentication transaction and must be checked under the designed mechanism. Do not build a custom few-digit comparison and claim equivalence to a complete MFA solution.

### Limits to understand

Number matching does not cryptographically bind authentication to the legitimate origin the way WebAuthn does. Users can still be tricked into interacting with a transaction controlled or relayed by an attacker. Therefore, do not equate "has number matching" with "phishing-resistant."

Exact UX also depends on device and integration. For instance, Microsoft documentation notes some same-device flows may use Yes/No with flow-specific bindings, whereas browser flows require entering numbers. When auditing implementations, inspect actual behavior and vendor docs rather than just button names. [Microsoft Learn — Number matching in Authenticator](https://learn.microsoft.com/en-us/entra/identity/authentication/how-to-mfa-number-match)

## 5. Defense where challenges are created and sent

Controls must begin **before** notifications reach devices. Limiting only wrong code attempts does not stop the system from continuously dispatching new pushes.

### Multi-scope limits

| Scope | Purpose |
|---|---|
| Single transaction or login intent | Do not resend merely because the client retried the same request |
| Single account | Stop rotating sessions or IPs to keep harassing the same user |
| Single authenticator or target device | Prevent flooding one device with notifications |
| Single request source | Curb automation and abnormal request volume |
| Single application or integration | Detect buggy apps generating continuous challenges |
| Whole service or provider | Protect resources, queues, and delivery costs |

NIST states that out-of-band verifiers sending pushes should reasonably limit rate or total notifications since the last successful authentication. Generating new secrets must also not reset failure counters in the associated mechanism. [NIST SP 800-63B-4 — Out-of-Band Authenticators](https://pages.nist.gov/800-63-4/sp800-63b.html#oob)

No single threshold fits every product. Select thresholds based on legitimate usage patterns, account tiers, risk, and recoverability. IP-only limits easily miss distributed traffic and can impact many users sharing one network.

### Cooldowns and pending-challenge caps

A cooldown is a waiting period before another prompt may be sent per policy. Pending-challenge caps prevent multiple concurrent prompts from leaving users unsure which one they are approving.

Both mechanisms need well-defined scopes. Applying a single overly broad account lockout lets outsiders keep legitimate users locked out. The system needs ways to proceed via permitted methods or verified support without lowering authentication requirements.

Do not let creating a new `challengeId`, switching clients, or clicking "resend" reset the entire sending budget. Counters must live long enough and be scoped appropriately to catch sustained behavior.

### Atomicity and retries

If multiple servers concurrently read "one send remaining" and all dispatch pushes, limits can be exceeded. Checking and reserving budget must execute atomically in a shared state mechanism.

A retry of the same intent should not always generate a new notification. An idempotency key bound to subject, context, and purpose can return the state of the already created transaction. Do not merge challenges from two distinct sessions merely because they belong to the same account.

## 6. Service-side push dispatch model

The pseudocode below illustrates orchestration responsibilities, not a specific vendor API:

```text
requestMfaPush(trustedAuthenticationContext, requestIntent):
    verify context and initiation conditions per policy
    determine account, tenant, device, and purpose server-side
    verify push method is permitted

    if a transaction already exists for the same valid intent:
        return that transaction's status without sending a new push

    evaluate denial signals, fraud reports, and current risk
    if not permitted to continue:
        do not send push; return policy-defined handling

    reserve send budget and create challenge via coordinated operation
    bind challenge to subject, context, purpose, and expiration
    dispatch via configured integration with retry controls
    record delivery outcome or indeterminate status
    return pending status; do not issue full session yet
```

A provider accepting the request does not prove the user received or approved it. Distinguish at least these events: challenge created, delivery attempted, provider accepted, user responded, and transaction finalized.

Provider timeouts can leave an indeterminate outcome: the notification might have been delivered even though the caller timed out. Do not retry indefinitely. Use idempotency per provider contract when supported; otherwise design for potential duplicates and bound delivery attempts.

Even with queues or outboxes, duplicate deliveries can occur. Durable event storage does not guarantee a physical notification appears exactly once. Coordinate delivery states, integration deduplication, and external dispatch budgets.

Approval responses must be verified from the device or provider's trusted channel, never from an `approved: true` body sent by the browser. Challenges that expired, were denied, or were cancelled must not revive from late callbacks.

## 7. Designing UX so users can distinguish requests

A prompt should help answer: **Am I actively initiating this right now?** Depending on method capabilities, the UI may display:

- Name of the application or service requesting authentication.
- Operation type, such as login vs. changing authentication methods.
- Timestamp and helpful device context for comparison.
- How to deny or report when the user did not initiate it.

IP-based location is only an approximate signal. VPNs, cellular networks, or corporate gateways can make displayed locations differ from where the user stands. Never treat "location looks familiar" as cryptographic proof that a request is legitimate.

Prompts should be short and clear, for example:

```text
Are you signing into the account management portal?
Proceed only with requests you actively started.
If this was not you, deny and use the report option.
```

Never instruct users to approve to stop notifications or to "verify that a request is fake." A phone call claiming to be support also does not prove the caller has authority to request approval.

Denying a request and reporting fraud should carry distinct semantics. A user might deny because they signed into the wrong account or changed their mind; reporting "I did not initiate this" is a stronger risk signal. Explain what action the system will take so users do not fear reporting out of worry their account will be permanently locked.

When anomalous prompt bursts are detected, do not flood the user with endless alert emails or pushes for the same event. Batch and rate-limit alerts as well so they do not become another source of fatigue.

## 8. Prioritizing phishing-resistant methods and managing fallbacks

Number matching and push limits reduce accidental approvals, yet organizations also need a roadmap to appropriate phishing-resistant methods, such as properly deployed FIDO2/WebAuthn.

WebAuthn provides RP and origin binding rather than relying on generic push approvals. Meeting specific assurance levels still depends on protocol verification, user verification requirements, and credential registration. Do not merely relabel UI text to "passkey" while skipping those conditions.

Fallbacks and recovery must be evaluated alongside primary methods. An account requiring strong methods that easily falls back to a weak approval call or a support check asking only public details still has a downgrade path.

When the primary method fails, options can include another registered policy-compliant authenticator, protected backup codes, or a verified recovery workflow. Never turn off MFA for a harassed user just to quiet notification volume.

Administrative accounts may need stricter requirements and tighter support workflows. Prepare valid backup methods in advance so device incidents do not become excuses for arbitrary exceptions.

For workloads, use machine identities and credentials per appropriate architecture. Never create service accounts requiring humans to tap push prompts regularly and then treat disabling MFA as a long-term operational fix.

## 9. Detect via event sequences, not push totals alone

Rising push counts are a signal, but alone they do not show whether requests come from the user or an attacker. Correlate events across challenges, sessions, accounts, and applications.

Examples of sequences worth investigating:

| Observed sequence | Investigation question |
|---|---|
| Many pushes with no user-confirmed login attempt | Unwanted dispatch or initiation bug? |
| Multiple denials followed by one approval | User harassed or social-engineered? |
| User reports fraud yet system keeps sending | Response control not taking effect? |
| Approval immediately followed by MFA or recovery change | Persistence action after account takeover? |
| One app regularly recreates challenges after callback errors | Integration or retry bug? |
| Low volume from many sources targeting one account | Single-IP limit missing the aggregate activity? |

These sequences are investigation hypotheses, not automatic proof in every case. For example, a user might deny the first prompt while picking the right app and then log in validly next.

Operational metrics can include:

```text
challenge_created
push_delivery_attempted
push_rate_limited
user_denied
user_reported_fraud
challenge_expired
approval_received
authentication_completed
approval_after_prior_denials
provider_delivery_error
```

Separating `approval_received` from `authentication_completed` reveals cases where a response arrived yet the transaction was rejected due to expiration, binding mismatch, or changed security state.

Do not optimize solely for approval rate. A higher rate might stem from a UI too easy to tap by mistake. Monitor unintended-prompt reports, account takeover incidents, and legitimate users' ability to finish login without undue friction.

## 10. Handling unwanted prompts

### When not yet approved

Users should deny uninitiated requests and use the report option if available. If seeking help, they should open known official channels instead of following callers or unfamiliar links tied to the notification burst.

Operations teams should cross-check the transaction, prior authentication steps, request sources, and security events. If signs show the password is known, handle the credential per procedure. If an app login loop caused it, fix the trigger rather than telling users to be more patient.

Never ask users to send passwords, OTPs, number-matching values, or recovery codes to support staff to "confirm the bug." Those artifacts can directly complete someone else's transaction.

### When accidentally approved

Treat this as potential unauthorized access granted, not merely a mis-tapped alert. A response procedure may include:

1. Verify the account owner through appropriate channels and evidence.
2. Identify which session or step-up outcome the transaction produced.
3. Revoke related sessions, refresh tokens, or access grants per incident scope.
4. Change the password if exposure is indicated and inspect newly added credentials.
5. Audit MFA methods, devices, recovery details, and sensitive post-login actions.
6. Verify controls took effect across related applications.

Actual order and scope follow risk levels. Some actions can run in parallel during response, yet verifying the account owner before letting them alter sensitive details again must never be skipped.

Self-contained tokens may still be accepted by an API until expiration if the API only checks signature and expiry. Therefore, operators must understand revocation mechanisms and latency for each artifact type rather than trusting a UI logout indicator.

If recovery info was altered, do not rely solely on the newly added channel. Investigate the change and use trusted evidence per account recovery procedures.

## 11. Three classic design scenarios

### Scenario A: every retry sends a new push

The client times out and repeats MFA creation requests. The backend treats each repeat as a new transaction, while the notification worker also retries when provider status is unknown. One legitimate action produces many prompts.

Coordinate retries at both layers, bind idempotency to context, and control dispatch tasks. Bug-driven loops also condition users to approve without looking, creating favorable conditions for later malicious requests.

### Scenario B: IP rate limits exist, yet the same user is still harassed

Each source makes few requests, yet many sources target one account. Total prompts to the account owner rise while no individual source crosses its threshold.

Enforce controls per subject and receiving device combined with context and risk signals. At the same time, prevent outsiders from locking out a legitimate account simply by sending continuous requests.

### Scenario C: number matching exists, yet support lets callers bypass it

A harassed user contacts support. The support flow checks only name, email, and request text, then removes MFA. Strong login-screen controls were neutralized by a weak recovery path.

The fix lies in full authenticator lifecycle management: verify before changing methods, scope support permissions, log reasons and audits, and prepare valid recovery paths. Never evaluate the login screen in isolation.

## 12. Auditing, authorization, and verification criteria

An audit event can hold fields such as:

```text
eventType: MFA_PUSH_REJECTED_BY_POLICY
subjectId: internal account identifier
challengeReference: technical correlation ID
clientApplication: identified application
reason: PUSH_BUDGET_EXCEEDED
policyVersion: policy version
occurredAt: processing timestamp
```

Never log OTPs, seeds, cookies, full tokens, or number-matching values for fatigue analysis. Audit data must connect events while remaining access-controlled by job need.

Authority to pause notifications, revoke sessions, change authenticators, and remove MFA requirements are distinct capabilities. A support agent allowed to view challenge history is not automatically permitted to disable MFA on an admin account.

The following scenarios help validate the design:

1. Retrying the same intent does not spawn extra notifications beyond defined rules.
2. Changing `challengeId`, client app, or request source does not reset the account's budget.
3. Multiple concurrent servers dispatching do not exceed limits due to counter races.
4. User denials or fraud reports are handled per policy rather than prompting indefinitely.
5. Callbacks arriving after challenge cancellation do not create new sessions.
6. Matching UI helps identify the exact transaction instead of offering only a blind approve button.
7. Alternative paths do not automatically downgrade requirements when the primary method fails or is abused.
8. Support handles accidental approvals without asking users for authentication secrets.
9. Linked SSO apps and APIs receive revocation effects within designed capability and latency.
10. Alert counts, disruption levels, and actual incidents are tracked together when evaluating defense effectiveness.

Defending against MFA fatigue requires intentional approval bound to the right transaction within a flow that disallows infinite notification pressure. Method quality, dispatch policy, and recoverability all shape keeping identity control in the user's hands.
