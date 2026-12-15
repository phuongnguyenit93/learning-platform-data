# High-value action — Protecting high-value or high-risk actions

> **Chapter:** Step-up  
> **Topic:** High-value action  
> **Scope:** Security Authentication Fundamentals — sensitive action classification, timely step-up authentication, transaction content confirmation, independent authorization, and auditing.

## Learning Objectives

After this lesson, you can:

1. Identify high-value actions based on impact, privilege, sensitivity, and reversibility.
2. Distinguish step-up authentication, transaction confirmation, authorization, and approval.
3. Design policies based on freshness, assurance, action type, and risk context.
4. Select appropriate step-up methods, prioritizing phishing-resistant authentication for critical actions.
5. Bind proof to the exact subject, tenant, action, and transaction data.
6. Prevent replay, substitution, TOCTOU, and duplicate execution.
7. Design maker-checker workflows, recovery, auditing, and test suites for sensitive actions.

## 1. What is a high-value action?

A **high-value action** is an action whose unauthorized, mistaken, or altered execution can cause significant consequences for users, the organization, or third parties. Value is not just monetary; it also encompasses administrative privileges, sensitive data, identities, access rights, and irreversible changes.

Examples:

- Transferring funds, issuing refunds, changing payout accounts or beneficiaries;
- Approving invoices, disbursing funds, modifying limits;
- Adding/removing administrators, granting privileged permissions, or changing security policies;
- Changing recovery email/phone, disabling MFA, or deleting the last passkey;
- Exporting large-scale HR, customer, or financial data;
- Linking/unlinking identities or changing federation trust;
- Rotating signing keys, CAs, issuers, or authentication configurations;
- Permanently deleting resources or closing accounts.

Viewing a single profile may be low-risk; downloading full profiles of thousands of employees can be a high-value action. The same endpoint can carry different risk levels depending on volume, value, tenant, and affected principals.

### Evaluation dimensions

| Dimension | Question | Example |
| --- | --- | --- |
| Impact | How severe are the consequences if abused? | Large funds transfer |
| Privilege | Does it elevate permissions or alter trust boundaries? | Creating a global administrator |
| Reversibility | Can it be fully restored? | Permanent data deletion |
| Scope | How many people/tenants/resources are affected? | Organization-wide export |
| Sensitivity | How sensitive is the data or credential? | Replacing a recovery factor |
| Financial/legal exposure | Does it incur financial/legal obligations? | Approving a payment |
| Context | Is the action anomalous for the user/session/device? | Adding a recipient right after login from a new device |

Actions can be classified as low, elevated, high, and critical. Particularly sensitive actions may always require independent approval, regardless of risk score.

## 2. What problem does step-up authentication solve?

A user may have logged in earlier, yet that authentication may be too stale or not strong enough for the upcoming action. For example, a session created in the morning via password remains valid in the afternoon when the user wants to change a payout account. A valid session does not prove the party requesting the operation just re-authenticated using an appropriate method.

**Step-up authentication** requires the user to perform an additional authentication or use a higher-assurance method before continuing a specific action.

Common triggers:

- Action is on the sensitive actions list;
- Most recent authentication is too old;
- Session has not achieved required assurance;
- User recently changed device, credential, or recovery settings;
- Anomalous signals around device, network, location, or behavior;
- Transaction exceeds a value threshold or changes a beneficiary;
- Policy requires fresh authentication before modifying permissions.

Step-up should not appear before every minor operation. Overly frequent prompts create a habit of clicking approve without reading. Triggers and reuse scope must be clearly defined.

## 3. Four decisions that must be separated

| Decision | Question | Evidence/policy |
| --- | --- | --- |
| Authentication | Who is acting and what did they just prove? | Credential, passkey, MFA, `auth_time`, assurance |
| Transaction confirmation | Which exact action contents did the user confirm? | Transaction details and transaction-bound challenge |
| Authorization | Is the principal permitted to do this on this resource? | Role, scope, tenant, ownership, policy |
| Approval | Is approval from another person/independent workflow needed? | Maker-checker, quorum, separation of duties |

Do not collapse these decisions into a single `authenticated=true` flag. Successful step-up does not automatically prove the user has permission, saw the exact transaction contents, or obtained independent approval.

`````````mermaid
flowchart TD
    A["Action request"] --> B["Load transaction data from server"]
    B --> C["Evaluate risk and classify action"]
    C --> D{"Authorization permits?"}
    D -- "No" --> X["Deny and audit"]
    D -- "Yes" --> E{"Step-up required?"}
    E -- "Yes" --> F["Fresh auth per assurance policy"]
    E -- "No" --> G["Confirmation and approval per policy"]
    F --> H{"Step-up valid and fresh?"}
    H -- "No" --> X
    H -- "Yes" --> G
    G --> I{"Transaction and approval valid?"}
    I -- "No" --> X
    I -- "Yes" --> J["Execute once and audit"]
`````````

## 4. Policies for high-value actions

Policies must specify which actions require step-up, which methods are accepted, how long freshness lasts, and what conditions invalidate prior authentication.

| Action | Illustrative risk | Step-up | Additional controls |
| --- | --- | --- | --- |
| Viewing personal profile | Low | May not be needed with valid session | Per-account authorization |
| Exporting limited report | Medium | When session is stale or risk increases | Data limits, export audit |
| Adding a beneficiary | High | Strong method, prefer phishing-resistant | Notification, waiting period/limits |
| Large funds transfer | High/critical | Phishing-resistant authentication | Transaction confirmation, risk checks, potentially dual approval |
| Disabling MFA/deleting last passkey | High | Strong reauthentication | Recovery plan and notification |
| Creating global administrator | Critical | Strong step-up | Independent approval, least privilege |
| Changing CA/issuer/JWKS trust | Critical | Strong step-up for admin | Maker-checker and change control |
| Irreversible data deletion | Critical | Strong step-up | Delay, dual control, backup validation |

These are design examples, not universal thresholds. Each organization must define policies according to its threat model, legal obligations, transaction values, and recoverability.

Each rule should define action type, resource scope, subject/role, assurance, freshness, user verification, approval, fallback, context invalidation, and audit reason codes. Never write vague rules like "MFA if risky" without defining signals, sources, freshness, and behavior when the risk service is unavailable.

## 5. Freshness and assurance

Two key properties of step-up:

- **Freshness:** how long ago was the most recent authentication?
- **Assurance:** what confidence level did the authentication method and ceremony achieve per policy?

A fresh login using a weak password does not necessarily satisfy a critical action. A freshly verified phishing-resistant passkey may satisfy strong authentication requirements, yet still does not replace transaction confirmation or authorization.

Illustrative policy examples:

- Moderately sensitive action: strong authentication within 10 minutes;
- Changing a recovery factor: re-authentication immediately prior to the operation;
- Critical administrative action: fresh strong authentication and independent approval.

Timeframes must be determined by risk rather than using a single hardcoded value for all systems.

### Reusing step-up context

If reusing a step-up event is permitted, constrain duration, action class, resource/tenant, assurance, session, and usage count. Do not use an indefinite `step_up=true` flag for all operations. Authenticating to view billing details must not automatically grant permission to change a recovery email or create an administrator.

Metadata example:

`````````yaml
authentication_context:
  subject_id: user-1042
  authenticated_at: "2026-11-22T06:15:00Z"
  method: webauthn_passkey
  phishing_resistant: true
  user_verified: true
  assurance_policy: high_value_action_v2
  step_up_at: "2026-11-22T06:15:00Z"
  action_scope: payment.transfer
  transaction_id: txn-7d21
  expires_at: "2026-11-22T06:20:00Z"
`````````

This is illustrative metadata. Attributes `phishing_resistant`, `user_verified`, and `assurance_policy` must only be set after the verifier checks protocol evidence; never take client-asserted values.

## 6. Choosing a step-up method

| Method | Strengths | Limitations |
| --- | --- | --- |
| Passkey/WebAuthn | Can resist phishing via origin/RP ID binding; private key never leaves authenticator | Must verify user verification and credential policy |
| Security key | Phishing-resistant when FIDO is used properly | Requires key-loss management and backup credentials |
| Smart card/client certificate | Strong cryptographic authentication and PKI integration | Requires managing cards, PINs, certificates, and revocation |
| TOTP | Widely supported, works offline | Codes vulnerable to phishing/relay during validity window |
| Push approval | Convenient | Simple push risks fatigue and is not inherently phishing-resistant |
| Push number matching | Reduces accidental approval | Does not cryptographically bind to the transaction |
| SMS/voice OTP | Usable as a limited fallback | SIM swap and telecom attacks; unsuitable as primary strong choice for critical actions |
| Password re-entry | Easy to implement | Not a new independent factor; still vulnerable to phishing |

For high-value actions, prefer passkeys/WebAuthn or security keys with user verification per policy. TOTP, SMS, and push raise the bar yet remain susceptible to phishing, relay, or social engineering. Number matching improves push approvals but does not replace cryptographic proof bound to the website and transaction.

MFA is not just factor count. Consider factor independence, phishing resistance, user verification, relay exposure, device compromise, and revocation/recovery capabilities.

## 7. Transaction confirmation

Step-up proves the user just performed an authentication action. To protect transactions, the application must display critical contents and require separate confirmation.

For funds transfers, the screen must display:

- Source account;
- Recipient and identifying information;
- Amount, currency, fees, and total debited;
- Memo/description and execution timing;
- Limits or special conditions.

For permission changes, the screen must state the grantee account, role, tenant, resource, duration, and approver.

Never display just "Are you sure you want to continue?" for high-impact actions. Users must understand the target and consequences.

### What you see is what you sign

What the user sees must correspond to the data the server will execute. A compromised web page could display recipient X while submitting recipient Y. If the authenticator only signs a generic challenge without showing the transaction on a trusted display, do not claim the user signed the exact contents they saw.

For very high-risk transactions, consider an independent confirmation device or out-of-band workflow capable of reliably displaying transaction details.

## 8. Binding step-up to the transaction

Never reuse proof from action A to confirm action B. The server must create a transaction ID and an authoritative data snapshot. Challenges should bind:

- Transaction ID;
- Subject/account and tenant;
- Action type and resource;
- Recipient/target principal;
- Amount/currency or granted permissions;
- Data version and creation timestamp;
- Random nonce, expiry, and receiving audience/service.

A digest can be computed over a canonical representation of the data to confirm. Canonicalization must specify field order, encoding, Unicode normalization, currency units, and number formatting. Do not hash arbitrary JSON strings with unstable formatting.

Data example:

`````````json
{
  "transaction_id": "txn-7d21",
  "subject": "user-1042",
  "tenant": "tenant-42",
  "action": "payment.transfer",
  "recipient_id": "beneficiary-82",
  "amount_minor": 12500000,
  "currency": "VND",
  "nonce": "server-generated-random-value",
  "expires_at": "2026-11-22T06:20:00Z"
}
`````````

`amount_minor` is an integer in the currency's smallest unit; never use floating-point numbers for money.

Workflow:

1. Server creates transaction snapshot and digest.
2. Server issues challenge bound to digest, transaction ID, subject, audience, and expiry.
3. User reviews details and completes step-up/confirmation.
4. Client submits proof and transaction reference.
5. Server verifies proof, freshness, subject, tenant, and challenge.
6. Server reloads authoritative state, verifying data has not changed.
7. Server runs authorization and approval policies one final time.
8. Server consumes confirmation atomically and executes idempotently.

If recipient, amount, role, or resource changes after confirmation, the old transaction must be invalidated and re-confirmation required.

`````````
confirmHighValueAction(transactionId, userProof):
    txn = loadTransactionFromServer(transactionId)
    require(txn.status == PENDING_CONFIRMATION)
    require(txn.subjectId == authenticatedUser.id)
    require(txn.tenantId == authenticatedUser.tenantId)
    require(not txn.expired)

    currentData = reloadAuthoritativeActionData(txn.resourceId)
    require(canonicalDigest(currentData) == txn.confirmedDigest)
    require(verifyStepUpProof(userProof, txn.challenge, txn.confirmedDigest))
    require(stepUpIsFreshAndMeetsPolicy(userProof, txn.actionType))
    require(authorizationAllows(authenticatedUser, currentData))
    require(requiredApprovalsAreComplete(txn))

    atomicallyConsumeConfirmationAndMarkExecuting(txn)
    return executeIdempotently(txn)
`````````

This is conceptual pseudocode. Consumption and state transition must be atomic via transactions/locking or equivalent mechanisms. Do not trust transaction data re-submitted by the browser without cross-checking the server snapshot.

## 9. Preventing replay, substitution, and TOCTOU

**Replay:** Attacker records valid proof and replays it to execute the same action multiple times. Use high-entropy challenges, unique transaction IDs, short expiries, server-side consumed state, atomic compare-and-set, and idempotency keys.

**Substitution:** Attacker takes proof for transaction A and uses it for B. Proof must bind to transaction digest, subject, tenant, action, and audience. Never accept a generic assertion like "user passed MFA" for any arbitrary transaction.

**TOCTOU:** Data changes after the user confirms but before execution. For example, recipient switches from X to Y due to a race condition. Mitigations:

1. Create an immutable snapshot or version for critical fields;
2. Bind proof to digest/version;
3. Verify version/digest right before execution;
4. If changed, cancel confirmation and require fresh confirmation;
5. Execute within a consistent transaction;
6. Use idempotency to prevent double-submit.

## 10. State machine for high-value actions

`````````mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_CONFIRMATION: Snapshot and challenge
    PENDING_CONFIRMATION --> CONFIRMED: Valid step-up and confirmation
    PENDING_CONFIRMATION --> EXPIRED: Expired
    PENDING_CONFIRMATION --> CANCELLED: Cancelled or data changed
    CONFIRMED --> PENDING_APPROVAL: Maker-checker required
    CONFIRMED --> READY: No further approval needed
    PENDING_APPROVAL --> READY: Sufficient approvals
    PENDING_APPROVAL --> REJECTED: Rejected
    READY --> EXECUTING: Atomic claim
    EXECUTING --> COMPLETED: Succeeded
    EXECUTING --> FAILED: Error
    FAILED --> READY: Safe retry per policy
    COMPLETED --> [*]
    EXPIRED --> [*]
    CANCELLED --> [*]
    REJECTED --> [*]
`````````

| State | Meaning |
| --- | --- |
| DRAFT | Preparing, no confirmation yet |
| PENDING_CONFIRMATION | Snapshot created, awaiting step-up and confirmation |
| CONFIRMED | User confirmed exact transaction |
| PENDING_APPROVAL | Awaiting independent checker |
| READY | All preconditions met before execution |
| EXECUTING | A single worker/request claimed exclusive execution rights |
| COMPLETED | Side effects completed |
| FAILED | Execution failed; retry per idempotency policy |
| EXPIRED/CANCELLED/REJECTED | No longer executable |

Clients must never send `status=confirmed` to transition state. Only the authoritative service updates state after verifying all conditions.

## 11. Risk-based step-up

Policies can combine action risk with session, user, and device signals:

- Most recent authentication timestamp and method;
- Session age and most recent step-up;
- New device, new credential, or compliance posture;
- IP/ASN, unusual location, and network changes;
- Velocity/sequence of actions;
- Newly added beneficiary;
- Monetary amount, resource count, or data scope;
- Recent recovery/MFA changes;
- Indicators of credential stuffing, session theft, or account takeover.

A familiar IP or managed device does not prove a legitimate user. Legitimate users also switch networks or travel. Risk signals inform policy; they do not replace credential verification.

`````````
evaluateAction(user, session, device, action):
    require(user.status == ACTIVE)
    require(baseAuthorizationAllows(user, action))

    risk = assessRisk(user, session, device, action)
    assurance = requiredAssurance(action, risk)

    if not session.authenticationIsFresh(assurance.maxAge):
        require(stepUp(assurance.methods, action))

    if action.isCritical:
        require(transactionConfirmationBoundTo(action.transaction))

    if action.requiresDualControl:
        require(independentApprovalFromDifferentPrincipal(action))

    return ALLOW
`````````

This is illustrative pseudocode. Criticality and dual control must be decided by the policy server. Never let the client submit a risk score or assert that step-up passed.

## 12. Dual control and separation of duties

Some actions are too sensitive for one person to both initiate and self-approve. Maker-checker separates:

- Maker prepares the transaction;
- Another checker verifies data and approves;
- System verifies two independent principals and appropriate permissions;
- One person cannot fulfill both roles if policy forbids it;
- Any modification after approval invalidates the approval.

The checker must view the exact same snapshot or digest that the system will execute. Never approve a transaction ID and then allow the maker to alter amount, recipient, or role.

Multiple checkers may be required via quorum. Each approval needs actor, timestamp, policy version, transaction digest, and authentication context. Maker step-up does not substitute for checker approval; checker approval also does not prove the maker was authorized to create the transaction.

## 13. Session and step-up validity scope

Step-up context must bind to subject, session, and transaction/action. Store method, assurance, `auth_time`, `step_up_at`, and evaluated policy version. Limit freshness windows and only reuse within permitted action classes.

Never elevate an entire session's assurance indefinitely. Invalidate context when the session is revoked, the account is disabled, or the relevant credential is revoked. Require re-authentication after password, MFA, passkey, or recovery setting changes if mandated by policy.

Some systems may establish an elevated session. In that case, the elevated state must have a short lifetime, unlock only a defined set of actions, be audited, and never be extended indefinitely via token refreshes. APIs still enforce authorization and transaction binding.

Never use a boolean in browser storage to prove step-up. Evidence must be held and verified server-side or inside a protected session/token.

## 14. Fallback and recovery

Users may lose a security key, phone, or access to an authenticator. Fallbacks must be secure enough for the risk level:

- Prefer a pre-enrolled and pre-verified backup credential;
- If using helpdesk, verify identity through an independent, audited workflow;
- Apply dual control for privileged accounts;
- Enforce waiting periods and notifications for recovery changes;
- Restrict high-value actions during recovery if required by risk policy;
- Never automatically downgrade all actions to SMS/email OTP just because a passkey was lost;
- Revoke old credentials upon evidence of loss or compromise.

Recovery must not be a weaker bypass. If an action mandates phishing-resistant authentication, email-only recovery can become the weakest link. Commensurate assurance or deferring the action until trust is restored is required.

## 15. User experience and notifications

UI must state the specific action, display critical data, explain why step-up is needed at an appropriate level, and allow cancellation before confirming. If a transaction expires or data changes, report clearly and initiate a fresh confirmation.

To reduce approval fatigue:

- Never send repeated pushes hoping the user eventually taps approve;
- Cap pending challenges;
- Use number matching or context display when push is used;
- Name the service and requested action;
- Allow reporting requests not initiated by the user;
- Auto-expire unhandled challenges.

After sensitive changes, notify via previously registered channels. Do not notify only the email/phone that was just altered in that very transaction.

## 16. Threat model

| Risk | How it occurs | Mitigation |
| --- | --- | --- |
| Session hijacking | Attacker steals an active session | Fresh step-up, risk checks, revocation |
| Phishing relay | OTP intercepted and relayed | Passkey/WebAuthn or security key |
| Push fatigue | User approves due to spam | Number matching, rate limit, context |
| Transaction substitution | Proof for A used on B | Digest binding, audience, nonce |
| Replay | Resubmitting confirmed proof | Single-use challenge, atomic consume, idempotency |
| TOCTOU | Data changes post-confirmation | Snapshot, version check, atomic execution |
| CSRF | Browser tricked into confirming action | CSRF, origin checks, transaction binding |
| Authorization bypass | Step-up mistaken for permission | Separate server-side authorization |
| Self approval | Maker acts as own checker | Principal independence and separation of duties |
| Recovery downgrade | Weak recovery used to bypass step-up | Commensurate assurance, dual control, delay |
| Double execution | Retry/race triggers side effects twice | State machine, idempotency, atomic transition |
| Stale step-up | Old context reused for new action | Freshness, action scope, session binding |
| Insider misuse | Authorized user abuses operation | Least privilege, dual control, immutable audit |

## 17. Scenario: changing a beneficiary and transferring funds

A financial application lets users add beneficiaries and transfer money. If only an active session is checked, an attacker who hijacks the session can add a recipient and drain funds.

Flawed initial design:

1. Adding a beneficiary only requires a logged-in session.
2. Transferring funds only requires re-entering password.
3. Screen displays recipient X while server reads recipient ID from another request.
4. MFA challenge is not bound to amount or recipient.
5. Challenge is not marked consumed; retries can transfer funds again.
6. If passkey is lost, support can disable MFA via email alone.

Redesigned:

1. Adding a beneficiary requires phishing-resistant step-up and notification per policy.
2. Server loads beneficiary, source account, amount, and currency from authoritative sources.
3. Server creates transaction snapshot, ID, digest, nonce, and expiry.
4. UI displays recipient, source account, amount, fee, and total.
5. User performs passkey step-up and confirms transaction; proof binds to digest.
6. Server verifies freshness, subject, beneficiary, amount, account status, limits, and authorization.
7. Transfers above threshold require an independent checker approving the same digest.
8. Server atomically transitions to EXECUTING and executes idempotently.
9. If data changes, transaction is cancelled and requires new confirmation.
10. Send notification to previously registered channel and write audit log.
11. Passkey recovery uses a separate verification workflow, disallowing email alone to bypass critical step-up.

Expected result: a hijacked session alone cannot transfer funds; old proof cannot apply to a new recipient/amount; retries do not duplicate transfers; unauthorized users remain denied; dual control prevents self-approval.

## 18. Acceptance test suite

| Case | Test method | Expected result |
| --- | --- | --- |
| Valid session but stale step-up | Call endpoint past freshness window | Require new step-up |
| Valid step-up | Use policy-compliant authenticator | Proceed to transaction and authorization checks |
| Weak method | Use SMS/TOTP when critical mandates phishing-resistant | Reject or require compliant method |
| Missing user verification | WebAuthn assertion fails UV policy | Reject |
| Wrong subject | Proof belongs to another user | Reject |
| Wrong action scope | Step-up for profile settings used on payment | Reject |
| Wrong transaction | Proof for A submitted for B | Reject |
| Wrong digest | Alter amount/recipient post-confirmation | Cancel confirmation |
| Wrong tenant/resource | Use proof in another tenant | Reject |
| Challenge replay | Resubmit consumed proof | Reject |
| Challenge expired | Submit proof after expiry | Reject |
| Concurrent submit | Two requests consume confirmation simultaneously | Only one executes |
| Idempotent retry | Retry after timeout when side effect finished | Return prior result, no repeat side effect |
| TOCTOU | Alter data between confirm and execute | Version/digest mismatch, do not execute |
| Authorization denied | Step-up succeeds but lacks role | Reject |
| Dual approval missing | Critical action lacks checker | Do not transition to READY/EXECUTING |
| Self approval | Maker attempts to act as checker | Reject |
| Approval invalidated | Edit transaction after checker approves | Approval invalidated |
| Recovery downgrade | Email-only recovery for critical action | Disallow |
| Account disabled | Disable account after step-up | Do not execute |
| Credential revoked | Passkey/security key revoked | New proof rejected |
| Push fatigue | Send multiple pushes without transaction context | Rate limit and alert |
| CSRF | Confirmation missing CSRF/transaction binding | Reject |
| Audit redaction | Inspect logs/tracing | No raw passwords, OTPs, keys, tokens, or secrets |
| Notification | Change beneficiary | Sent to previously registered channel |

Test at the authentication verifier, transaction service, authorization engine, and side-effect executor. Testing only whether the UI renders a prompt does not prove the transaction is securely bound.

## 19. Auditing and operational metrics

| Event | Suggested fields |
| --- | --- |
| `high_value_action.started` | Transaction ID, actor reference, tenant, action type |
| `high_value_action.risk_evaluated` | Risk policy version, risk band, reason codes |
| `step_up.requested` | Subject/session reference, assurance, freshness, action scope |
| `step_up.succeeded/failed` | Method reference, assurance result, reason code, timestamp |
| `transaction.displayed` | Transaction ID, digest/version, UI confirmation version |
| `transaction.confirmed/rejected` | Actor, digest, challenge reference, timestamp |
| `approval.requested/approved/rejected` | Maker/checker, policy, transaction digest |
| `high_value_action.executing` | Idempotency reference, execution attempt |
| `high_value_action.completed/failed` | Result reference, side-effect ID, reason |
| `step_up.context.revoked` | Subject/session, action scope, reason |
| `recovery.completed` | Recovery method, approval, and affected credentials |

Never log passwords, OTPs, raw authenticator assertions, private keys, access/refresh tokens, session cookies, or secret challenges. Record credential references and transaction digests per retention policy.

Metrics to track:

- Step-up challenge rate by action type;
- Step-up success/failure by method and reason code;
- Freshness rejection rate;
- Phishing-resistant coverage for high-value actions;
- Transaction mismatch and replay rejection counts;
- TOCTOU cancellation count;
- Dual-control compliance;
- Recovery downgrade attempts;
- Duplicate execution prevention;
- Post-revocation acceptance;
- User abandonment rate to detect confusing UX or excessive prompts.

Never optimize success rate by lowering assurance. High failure rates may stem from phishing, credential issues, poor UX, or misconfigured policy; classify root causes before adjusting thresholds.

## 20. Implementation checklist

- **Action inventory:** Are actions cataloged by impact, privilege, sensitivity, and reversibility?
- **Policy:** Does every action specify risk band, assurance, freshness, and fallback?
- **Step-up method:** Does the method match the threat model and phishing-resistance level?
- **Freshness:** Does the context have expiry and action scope?
- **Confirmation:** Does the user see exact recipient, amount, resource, or role?
- **Transaction binding:** Does proof bind subject, tenant, action, digest, audience, and expiry?
- **Authorization:** Are permissions checked independently after step-up and right before execution?
- **Dual control:** Do critical actions have maker-checker/quorum when needed?
- **Replay:** Are challenges single-use, atomically consumed, and idempotent?
- **TOCTOU:** Is data verified via version/digest prior to execution?
- **State machine:** Do pending, confirmed, approved, executing, completed, and cancelled have controlled transitions?
- **Session:** Is step-up context prevented from indefinite or cross-action reuse?
- **Recovery:** Are fallbacks prevented from being weaker than required assurance?
- **Notification:** Are users notified via previously registered channels?
- **Audit:** Are reason codes, transaction references, and approval histories logged without secrets?
- **Testing:** Have substitution, replay, concurrency, authorization denial, recovery downgrade, and duplicate execution been tested?

### Self-check questions

1. By which dimensions besides monetary value are high-value actions identified?
2. How does step-up differ from transaction confirmation and authorization?
3. Why does successful MFA not automatically approve a transaction?
4. How do freshness and assurance differ?
5. Why are passkeys/WebAuthn better suited to sensitive actions than phishable OTPs?
6. Which data must a transaction digest bind?
7. How do you prevent data from changing between confirmation and execution?
8. Why might critical actions require maker-checker even if both parties stepped up?
9. How can weak recovery break a step-up policy?
10. What tests are needed to ensure a confirmation cannot execute twice?

## Conclusion

**High-value actions require a chain of independent decisions: sufficiently strong and fresh authentication, confirmation of exact transaction contents, permission checks, and additional approval when needed.** Step-up proves the user just met authentication requirements; transaction binding proves confirmation applies to the exact action; authorization determines whether the principal holds permission; maker-checker separates creator and approver when impact is large enough. Challenges must be time-limited, single-use, and bound to subject, tenant, action, and authoritative transaction data. The server must re-verify data right before execution, transition states atomically, and use idempotency to prevent replay/double execution. A secure system guarantees the right person, right permissions, right transaction, and right timing.
