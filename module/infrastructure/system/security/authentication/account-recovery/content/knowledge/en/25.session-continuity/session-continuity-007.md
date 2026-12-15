# Cross device recovery

## 1. Cross-device recovery is controlled privilege transfer

A user starts account recovery on a new laptop, yet the remaining evidence resides on their phone. Another person opens a recovery link in an email app and wants to continue in a browser. There are also cases where the primary phone is lost, while a backup security key is used on another machine.

**Cross device recovery** is a recovery flow involving multiple devices or application contexts. The server must determine which account the evidence belongs to, what action is permitted, and which context receives authority to continue.

Within the scope of account recovery when a password, MFA, passkey, or authentication device is lost, the goal is not merely helping two screens “see each other”. The goal is binding the right evidence to the right request while preventing an attacker from sending their own request for the account owner to approve.

A design must answer four questions:

1. Who is providing accepted evidence?
2. Which specific request are they approving?
3. What authority may be granted after approval?
4. Which target context receives and uses that authority?

Continuity should not be implemented by copying cookies, refresh tokens, TOTP seeds, or private keys between devices. Workflow continuity is maintained through server-side transaction state and authorization decisions.

## 2. Distinguishing activities often grouped as recovery

| Activity | Example | Security meaning |
|---|---|---|
| Sign-in using an authenticator on another device | Using a passkey on a phone to sign in to a laptop | May be normal authentication if policy is met |
| Credential synchronization | Passkey available in a new environment via provider | Does not prove the RP just performed recovery |
| Recovering and attaching a replacement method | Using remaining evidence to enroll new MFA | Requires an authorization decision for changing security |
| Transferring case context | Starting on a computer, continuing evidence submission on a phone | Must bind continuation to the right case and authorized person |
| OAuth device authorization | One device uses a browser on another device to request access | An authorization protocol; not an account recovery workflow by default |

FIDO describes cross-device authentication as using a passkey on one device to sign in on another device. Thus, scanning a QR to sign in does not prove the key was copied to the new device. [Source: FIDO Alliance — Passkeys, Cross-Device Authentication](https://fidoalliance.org/passkeys/).

RFC 8628 defines the OAuth Device Authorization Grant for devices with constrained input capabilities or lacking a suitable browser. Ideas around codes and approval can inform design analysis, yet a custom recovery flow does not become RFC 8628 merely by having a QR and polling. [Source: RFC 8628 — Introduction](https://www.rfc-editor.org/rfc/rfc8628.html#section-1).

If a suitable standard sign-in method is already available, use it instead of building an extra session-transfer protocol. If the user no longer has sufficient sign-in evidence, the corresponding recovery policy must apply.

## 3. Role of each device and trust boundaries

In this lesson's reference model:

- **Initiating or target device** is where the user wants to continue recovery or use the account.
- **Evidence-providing device** is where an authenticator, channel, or policy-accepted workflow resides.
- **Recovery service** manages the target account, transaction state, evidence, and privilege scope.
- **Notification channel** helps the user become aware of events, without replacing approval evidence.

```mermaid
flowchart LR
    N[Target device] -->|Initiates and holds target context| R[Recovery service]
    N -->|Displays reference code or QR| U[User]
    U -->|Reviews request| T[Evidence-providing device]
    T -->|Evidence and decision for transaction| R
    R -->|Status and limited recovery authority| N
```

Two axes must be evaluated separately:

| Evaluation axis | Question |
|---|---|
| Approver's evidence | Does this person satisfy policy for the requested action? |
| Target context and environment | Where will authority be issued, and which privileges is that environment fit to receive? |

A phone providing strong evidence does not make a public computer a trusted device. A context-binding cookie proves the caller holds that context, not that the hardware is malware-free or owned by the user.

If the account requires an organization-managed device, check that requirement via a dedicated mechanism. Client-supplied machine names or browser fingerprints should not be treated as proof of a managed device.

## 4. Threat model for multi-device flows

| Scenario | Threat | Required constraint |
|---|---|---|
| Attacker initiates request and sends QR to victim | Victim approves authority into attacker's context | Display purpose, reconcile request, and verify intent |
| Someone photographs a pending code | Transaction enumeration or interfering ahead of owner | Never use the displayed code as the sole secret to claim authority |
| Phone is signed in to account B while request is for A | Accidental approval or binding wrong account | Verify evidence subject against transaction account |
| Only a stolen session remains | Attacker adds their own method | Separate approval criteria, not session alone |
| Right request approved, but privileges change afterward | From password reset to email change or MFA reset | Lock approved content; major changes require re-approval |
| Two requests claim the outcome simultaneously | Issuing multiple grants from one approval | Atomic consumption, retry and state control |
| Client-supplied arbitrary callback | Token or authority routed to another app | Configured return targets and context checks |
| Lost primary device still receives approval pushes | Holder of lost device confirms in place of owner | Choose still-safe evidence; handle affected device |

RFC 8628 notes the risk of remote phishing when a request is initiated on an attacker's device and sent to a user for confirmation. Verification codes and explaining which device is being authorized mitigate risk, rather than guaranteeing defense against all live interactive social engineering. [Source: RFC 8628 — Remote Phishing](https://www.rfc-editor.org/rfc/rfc8628.html#section-5.4).

Therefore, a prompt saying “scan this code to protect your account” is too vague. Users need to know which action they are about to permit on a request initiated by whom.

## 5. Separating public codes, context secrets, and recovery authority

A single string should not serve every role in the flow.

| Reference component | Role | How to treat |
|---|---|---|
| `requestRef` | Transaction lookup | Do not treat it alone as account access authority |
| `displayCode` | Helps user locate and match the request | Expiring, guess-resistant; insufficient to claim target authority |
| Target context secret | Proves the continuing party holds the initiated context | Kept on target device; never put in the approval QR |
| Evidence verification outcome | Records backend accepted evidence for the transaction | Bound to account, purpose, content, and lifetime |
| Recovery grant | Permits executing an accepted step | Narrow scope, context-bound, single-use as designed |

For example, in a web application, the server can issue a context secret inside a protected cookie and store a verification value server-side. The QR leads only to the approval screen with an appropriate reference. Seeing the QR does not give anyone the secret needed to claim authority on the target browser.

This is a reference architectural pattern, not a specification of a new protocol replacing authentication standards. Specific mechanisms must use appropriate libraries and security components and be evaluated within the real architecture.

Short user-entered codes need attempt limits and adequate code space. Machine-held automated secrets need high entropy. The same “short expiry” argument cannot justify omitting anti-guessing protections across all code types.

Do not place recovery tokens, OTPs, seeds, or cookies into QRs merely to save a step. Nor assume data inside a QR is secret: codes can be seen, photographed, or forwarded.

## 6. Reference flow: new laptop and usable authenticator on phone

Suppose a user lost one method yet retains evidence on a phone satisfying policy for the requested recovery step. Having the phone does not automatically qualify every session on it; the server must still check required evidence.

```mermaid
sequenceDiagram
    participant N as New laptop
    participant R as Recovery service
    participant T as Phone with evidence
    N->>R: Initiate request for exact purpose
    R-->>N: Target context and match code
    T->>R: Open approval screen by reference
    R-->>T: Account, purpose, and request details
    T->>R: Valid evidence and explicit confirmation
    R->>R: Record approval bound to transaction
    N->>R: Poll status with target context
    R-->>N: Eligible to claim narrow recovery authority
    N->>R: Claim authority in exact context
    R->>R: Re-check and atomically consume approval
    R-->>N: Authority to execute accepted recovery step
```

### Step 1 — Initiation does not alter account privileges

Create the request, set its lifetime, and record its purpose. If the user enters an email, the public response should not reveal whether the account exists or which authenticators are enrolled.

Do not disable MFA, revoke all sessions, or change email simply because someone initiated a request from a new laptop. Those changes require separate conditions.

### Step 2 — Open confirmation screen at the legitimate service

The user can open the official app or a known address and enter the displayed code. If using QR, verify the genuine destination and still present the content to confirm.

A transaction reference must not allow unauthenticated parties to view full account data. The screen must protect information according to the accessing party's permissions.

### Step 3 — Verify evidence for the right account and purpose

The server determines whether the authenticating user matches the account on the request. If the phone's browser is signed in to another account, handle account switching or reject explicitly rather than silently merging two identities.

Evidence must satisfy policy for the target action. An old signed-in session may assist navigation, but should not be the sole reason to grant authority to replace security methods.

NIST distinguishes authentication, account recovery, and binding new authenticators; the document also requires notification when binding authenticators. A cross-device confirmation step must sit within an appropriate workflow, not be used to skip conditions of later steps. [Source: NIST SP 800-63B-4 — Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/).

### Step 4 — Record approval with immutable content

Approval binds to the account, purpose, target context, and the version of content being confirmed. Changing the purpose from password reset to replacing MFA requires re-evaluating and re-confirming per policy.

### Step 5 — Only the valid target context receives narrow authority

The server checks the target context secret, transaction state, lifetime, and current security state. Someone holding only the QR or displayed code must not receive the grant in place of the initiating laptop.

The outcome here is authority to execute the permitted recovery step. It is not necessarily a full account usage session.

## 7. Approval screen must state consequences accurately

An illustrative screen might present:

```text
Allow continuing authentication method recovery

Account: m***@example.com
Action: Enroll replacement MFA method
Request created: just now
Verification code: DEMO-7KQ2

Continue only if you just initiated this request on the device
in front of you and the code matches in both places.

[Deny]  [Verify and continue]
```

The code above is illustrative data only. Actual length and character set must be designed alongside attempt limits, lifetime, and system scale.

Things to make clear:

- The permitted action and subsequent privilege scope.
- The account being processed, within appropriate privacy bounds.
- How to deny if the user did not initiate the request themselves.
- Whether confirming transfers authority to another device.

Device names and network-derived locations should serve only as supporting info, not guarantees of ownership. If client-supplied, do not display a name as if the server verified it is a “Safe personal laptop”.

OWASP emphasizes that transaction authorization must bind to specific data and be enforced server-side. For recovery, this applies by locking the approved purpose and content, then re-checking at execution time. [Source: OWASP — Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html).

Verification codes help reduce accidental approvals. However, if a user follows a fake support agent and deliberately matches a code supplied by that agent, technical bindings still connect cleanly to the attacker's device. Policy for high-impact operations must account for this risk as well.

## 8. Transaction states and continuation authority

A reference model:

| State | Meaning |
|---|---|
| `PENDING_APPROVAL` | Awaiting evidence and appropriate decision |
| `APPROVED` | Accepted for the exact purpose, not yet claimed into target authority |
| `CLAIMED` | Valid target context received the recovery grant |
| `COMPLETED` | Permitted recovery step completed |
| `DENIED` | Denied by user or policy |
| `EXPIRED` | Validity window elapsed |
| `CANCELLED` | Cancelled under permitted conditions |

```mermaid
stateDiagram-v2
    [*] --> PENDING_APPROVAL
    PENDING_APPROVAL --> APPROVED: Valid evidence and confirmation
    PENDING_APPROVAL --> DENIED: Denied
    PENDING_APPROVAL --> EXPIRED
    APPROVED --> CLAIMED: Right target context claims authority
    APPROVED --> CANCELLED
    APPROVED --> EXPIRED
    CLAIMED --> COMPLETED: Execute permitted step
    CLAIMED --> EXPIRED
    CLAIMED --> CANCELLED
    COMPLETED --> [*]
    DENIED --> [*]
    EXPIRED --> [*]
    CANCELLED --> [*]
```

Child grants must check parent transaction status and related conditions, or have an equivalent invalidation mechanism. If the case was cancelled while the grant still works, displayed status does not reflect actual authority.

Polling returns status only to the authorized context. It must never return full tokens to just anyone knowing a short code. If actually using OAuth Device Authorization Grant, adhere to that protocol's fields, polling intervals, and error handling; do not substitute a custom API contract and still call it a standard implementation.

Page reloads or network drops must not reopen an already-consumed approval. Design idempotent retries and safe continuation when a response carrying secrets is lost.

## 9. Java illustration: claiming a grant in the right target context

The following snippet is pseudocode for the business layer of the model above. It is not an OAuth Device Grant endpoint, WebAuthn API, or off-the-shelf recovery library.

`VerifiedTargetContext` is constructed only by the backend after verifying the context secret. This result does not prove hardware trustworthiness of the device; it only confirms the caller holds the bound context.

```java
@Transactional
public RecoveryGrantDescriptor claimRecoveryStep(
    ClaimCommand command,
    VerifiedTargetContext target
) {
    Instant now = clock.instant();

    CrossDeviceRecovery transaction = transactions.lockByReference(
        command.requestRef()
    );
    transaction.requireTargetContext(target.id());
    transaction.requireState(APPROVED);
    transaction.requireUnexpired(now);

    AccountSecurity account = accounts.lockSecurity(
        transaction.accountId()
    );
    transaction.requireSecurityVersion(account.version());

    VerifiedApproval approval = approvals.lockById(
        transaction.approvalId()
    );
    approval.requireUnusedAndUnexpired(now);
    approval.requireTransaction(transaction.id());
    approval.requireAccount(account.accountId());
    approval.requireContentVersion(transaction.contentVersion());

    recoveryPolicy.requireCurrentApprovalSufficient(
        transaction, approval, account, target, now
    );

    RecoveryGrant grant = grants.createBoundGrant(
        account.accountId(),
        transaction.id(),
        target.id(),
        transaction.approvedPurpose(),
        transaction.allowedGrantExpiry(now)
    );

    approval.consume(now);
    transaction.markClaimed(grant.id(), now);
    outbox.add(recoveryStepClaimedEvent(transaction, grant, now));

    return grantDelivery.describe(grant);
}
```

Conditions that must be guaranteed during implementation:

- Context verification does not merely compare a public ID; it must verify the corresponding secret or proof of possession.
- Checks on subject, purpose, lifetime, evidence level, and account state happen on the backend.
- All concurrent flows use consistent lock ordering or equivalent concurrency control.
- Creating the grant, consuming approval, and updating state must commit or roll back together within the chosen transaction boundary.
- `grantDelivery` must deliver authority via a protected channel for the exact context, never placing secrets into URLs, logs, or outbox events.
- If the response is lost, retries must not issue extra independent grants or arbitrarily reset state to `APPROVED`.
- Security changes after approval may render the prior decision unsuitable; version checks must be enforced at every necessary point.

Production endpoints also need CSRF controls when using cookies, origin verification via appropriate mechanisms, rate limits, and non-leaking error handling. Pseudocode cannot replace all of those layers.

## 10. Establishing authority on the new device

### 10.1. Recovery authority does not equal a full session

If approval permits only enrolling replacement MFA, the grant on the target device should allow only that operation and necessary supporting steps. It does not automatically permit changing email, exporting data, or deleting all old methods.

Only after the new method is enrolled and verified according to its authenticator type does the system decide subsequent authentication steps and account usage privileges. Never set `mfaVerified=true` merely because the other device tapped approve on a request that did not satisfy MFA policy.

### 10.2. Do not copy sessions from the approving device

The target device needs its own context and session. Do not copy the phone's cookies to the laptop and do not replay the phone's refresh tokens for the laptop.

OWASP recommends rotating session IDs on privilege changes and invalidating session authority server-side when ending sessions. This supports separating recovery sessions from usage sessions established after authentication. [Source: OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html).

If the target device is a borrowed machine, policy may allow only a short session and disable remember-me or permanent authenticator enrollment by default. Separately evaluate risk if the user wishes to store a new method in that environment.

### 10.3. Native apps and browsers can be two separate contexts

When an app opens a browser or receives a callback, bind the result to the initiating transaction. Never trust an arbitrary `returnUrl` parameter to forward tokens or authority.

For OAuth in native apps, RFC 8252 guides using external user-agents and appropriate redirect mechanisms. That is guidance for OAuth native apps, not license to pass recovery secrets through arbitrary deep links. [Source: RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252.html).

If the system uses an external IdP, keep track of the exact account and transaction the IdP result authenticates. An existing SSO session does not replace the decision permitting attachment of a new credential at the RP.

## 11. Resuming on another device and handling interruptions

### Changing browsers or losing context cookies

A user opens a recovery link in an email app's embedded browser and then switches to their main browser. The two environments may not share cookies. Knowing the displayed code alone should not suffice to claim the old context's authority.

A verified continuation step with an explicit lifetime can be provided, or the user can be guided to re-initiate per policy. If target transfer is supported, changing targets must be approved or re-verified appropriately; never mutate `targetContextId` solely because the client asked.

### Multiple concurrent requests

A user might open two laptops or multiple tabs. Each request must be distinct, and confirmation must apply to the exact displayed transaction. Never use a “user's latest request” lookup and apply every approval to it by default.

A policy may invalidate old grants once a security change completes. However, merely creating a new public request should not automatically cancel all of the user's legitimate workflows, as attackers could abuse that for disruption.

### Approving device no longer available or suspected compromised

If the phone is lost, pushes sent to that phone cannot be treated as a safe default recovery path. Choose different evidence, such as a backup authenticator or a policy-accepted recovery combination.

If no sufficiently trusted device remains, the flow must route to appropriate recovery rather than lowering requirements until public information alone suffices. Having a new device does not by itself create proof of account ownership.

### No camera or unable to scan QR

An explicit code-entry path and URL should be available where appropriate. Accessibility helps users complete the workflow without sending QR screenshots or secrets to others for assistance.

## 12. Revocation and session control during handoff

A cross-device transaction does not automatically resolve risk from old sessions.

| Event | Behavior to define in policy |
|---|---|
| Only initiating a new request | Do not automatically revoke all sessions or change account configuration |
| Sufficiently verified lost-device report | Restrict or revoke related privileges per incident scope |
| Approving a recovery step transfer | Grant only the accepted scope to the target context |
| Completing method replacement | Handle old credentials, sessions, and tokens per policy |
| Cancelling or expiring transaction | Prevent claiming new authority and invalidate related child grants |

If granted authority relies on a security version, re-check it when claiming the grant and when executing sensitive mutations. A previously valid approval may become unsuitable after the account is locked due to a new incident.

For distributed systems, identify the authoritative state source and propagation latency bounds. Do not let a service keep accepting a cancelled grant simply because a cache has not updated without extra constraints for high-impact operations.

Do not blindly revoke the approving device the moment a new device submits a request. Nor preserve all old privileges merely to make the transition look seamless. Both decisions must rest on evidence and incident scope.

## 13. Three practical scenarios

### Scenario A — User self-initiates on a new laptop

Ha loses one MFA method yet still has a backup authenticator on another device. Ha initiates recovery on her laptop and opens the official app herself to view the request.

After verifying policy-compliant evidence, Ha matches the exact request and authorizes the replacement-method enrollment step. The laptop receives only a grant in the initiated context. Enrolling and verifying the new method still run separately before issuing appropriate usage privileges.

Lesson learned: the second device provides evidence for a transaction; it does not send its session to the laptop.

### Scenario B — Fake support agent sends a QR

An attacker opens recovery on their own machine and sends the QR to Minh, claiming Minh needs to scan it to “cancel an unfamiliar sign-in”. Minh uses his real authenticator to confirm.

Context binding may still work correctly on a technical level: authority goes to the exact machine that created the request, except that machine belongs to the attacker. Therefore, having a verification code or valid signature does not guarantee the user's intent was properly understood.

The screen must clearly state the privilege being granted and remind users to confirm only requests they initiated themselves. High-risk actions may require additional device bindings, independent evidence, or appropriate support processes. One should not claim a confirmation button eliminates all phishing.

### Scenario C — Right person, wrong account on phone

Lan starts recovery for personal account A on her laptop, while her phone is signed in to work account B. If the backend pulls account B from the session and attaches the approval to request A, identities have been mixed.

The flow must check the evidence's account against the request's account, guiding account switching and verification per policy. Never skip subject checks between two accounts just because the same person holds the phone.

Lesson learned: “right approving device” does not substitute for “right account and right transaction”.

## 14. Abuse prevention and operational observability

A policy may combine:

- Multi-dimensional request-creation rate limits to reduce spam and account enumeration.
- Separate rate limits for code entry, evidence verification, and polling.
- Limits on concurrent pending requests and age per state per product policy.
- Clear paths to deny, cancel, and report unrecognized requests.
- Notifications via enrolled channels suited to risk level and potential channel compromise.

Do not send repeated push prompts on every poll. Someone who has lost a method easily experiences fatigue and mistakes a repeated prompt for a mandatory step to regain their account.

Example event when target claims authority:

```json
{
  "eventType": "CROSS_DEVICE_RECOVERY_STEP_CLAIMED",
  "accountRef": "internal-account-reference",
  "transactionRef": "internal-transaction-reference",
  "approvalRef": "internal-approval-reference",
  "targetContextRef": "internal-target-context-reference",
  "purpose": "ENROLL_REPLACEMENT_MFA",
  "fullAccountSessionIssued": false,
  "policyVersion": "example-v1"
}
```

This is an illustrative record containing no tokens, OTPs, cookies, or full URLs that might carry secrets. References must support investigation and be protected by appropriate access controls.

Useful metrics include the rate at which users deny unrecognized requests, account-mismatch errors, lost-context errors, duplicate claim attempts, completion times, and support escalation rates. Read metrics alongside takeover risk; a high completion rate means little good if users are approving attackers' devices.

## 15. Design self-assessment questions

1. Is the flow performing sign-in, resuming a case, or recovering and attaching a new method?
2. Are account, purpose, content, and target context bound on the server side?
3. Can someone who only sees the QR or knows the short code obtain recovery authority?
4. Is an old session on the approving device treated as sufficient evidence for all security changes?
5. Do users understand which device and which action they are granting authority to?
6. Could an attacker send their own QR and persuade a victim to confirm, and what additional defenses does policy provide?
7. Can two concurrent requests or retries after network errors issue multiple grants from one approval?
8. When losing cookies, switching browsers, or changing target devices, is continuation appropriately re-verified?
9. Does cancelling a transaction or changing account state actually block child grants and related sessions?
10. Do users without an approving device or unable to scan QRs have a safe and feasible path?

Cross-device recovery must preserve the exact transaction and privilege scope across multiple contexts. Convenience is valuable only when valid evidence is used for its intended purpose, delivers authority to the right place, and never turns an approval action into an authorization path for someone else.
