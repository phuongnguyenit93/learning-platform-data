# Transaction confirmation — Confirming sensitive transactions by exact content

> **Chapter:** Step-up  
> **Topic:** Transaction confirmation  
> **Scope:** This lesson belongs to the SECURITY_AUTHENTICATION_FUNDAMENTALS module, exploring identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity federation, and account recovery. This article focuses on post-login sensitive transaction confirmation: how to bind authentication evidence to exact transaction contents, help users understand what they are approving, prevent post-confirmation data alteration, and protect the workflow from challenge creation through execution.

## 1. What is transaction confirmation?

**Transaction confirmation** is the step of requiring a user to review and approve a specific action with defined critical attributes, such as recipient, amount, currency, source account, or modification details. The system collects confirmation evidence per policy and executes only the exact transaction approved by the user.

For example, Mai has logged into her banking app. She initiates a transfer of 5,000,000 VND to An's account. Before transferring, the app displays the recipient's name, partially masked account number, destination bank, amount, and fee. Mai confirms using a passkey or a policy-accepted step-up method. The server binds the confirmation evidence to the exact transfer contents. If the amount or recipient changes afterward, the old confirmation is no longer valid.

Transaction confirmation is commonly used for payments, funds transfers, adding beneficiaries, changing recovery details, granting admin privileges, signing contracts, or irreversible actions.

**Core principle:** authentication evidence must bind to the exact transaction the user viewed and approved. A successful login or a generic valid OTP does not by itself prove the user approved a specific amount, recipient, or change.

### Learning Objectives

After this lesson, learners can:

1. Distinguish login, step-up authentication, transaction confirmation, and authorization.
2. Identify which transaction attributes must be displayed and bound to confirmation.
3. Design immutable transaction snapshots and transaction-bound challenges.
4. Explain dynamic linking between amount, recipient, and confirmation evidence.
5. Select appropriate confirmation methods and understand limitations of OTPs, push approvals, passkeys, and transaction signing.
6. Prevent replays, transaction tampering, race conditions, TOCTOU, and duplicate execution.
7. Design transaction states, expiry, cancellation, idempotency, auditing, and recovery.
8. Test end-to-end to guarantee only approved transactions execute.

## 2. How does transaction confirmation differ from login and step-up?

These mechanisms are related but do not replace one another:

| Mechanism | Question answered | Example |
| --- | --- | --- |
| **Authentication** | Who is proving control of a credential? | User logs in with a passkey. |
| **Step-up authentication** | Does the current session need stronger or fresher evidence? | Requiring MFA before changing recovery info. |
| **Transaction confirmation** | Did the user approve the exact action and specific transaction attributes? | Confirming transfer of 5,000,000 VND to the displayed recipient. |
| **Authorization** | Does the principal have permission to perform the action on this resource? | Is the account permitted to transfer from that source account? |
| **Execution** | Does the system execute the inspected and approved transaction? | Debiting, crediting, and saving the transaction result. |

A session may already be strongly authenticated yet still require transaction confirmation per action. Conversely, clicking an "Agree" button does not mean the user is authenticated or authorized to perform the action.

For instance, an administrator holds a passkey and a valid session. That does not mean every privilege grant command was approved by them. Every privileged operation requires authorization checks; some also require step-up and confirmation of specific details.

## 3. Threat model: what does the user need to confirm?

Transaction confirmation mitigates risks such as:

- **Session hijacking:** attacker steals a valid session and attempts to perform a transaction.
- **Phishing/relay:** attacker tricks the user into entering an OTP or approving a different request.
- **Push fatigue:** sending repeated push requests until the user accidentally taps approve.
- **Transaction substitution:** displayed content differs from what the server executes.
- **Parameter tampering:** changing amount, recipient, source account, or currency after the user views it.
- **Replay:** resubmitting previously used confirmation evidence.
- **Race conditions:** transaction changes between verification and execution.
- **Compromised client:** malware or scripts altering on-screen contents or modifying requests.
- **Insider/API abuse:** intermediary service or staff altering data post-confirmation.
- **Confused deputy:** a service using evidence from one transaction to execute another.

Determine to what extent an attacker might control the browser/app, network, session, API requests, secondary device, or downstream services. Protections are meaningful only when trust boundaries and assumptions are explicitly stated.

## 4. Identifying transaction data requiring confirmation

Do not ask users to confirm vague labels like "Continue?" when actions carry substantial consequences. Displayed content must state the attributes that help users understand what they are approving.

For a funds transfer, attributes may include:

- source account or source account holder name;
- beneficiary name;
- partially masked recipient account number or identifier;
- destination bank/institution;
- amount and currency code;
- fees and total debited amount if any;
- execution timing or payment schedule;
- transfer memo if it affects the decision;
- transaction ID or easy-to-cross-check reference.

For other actions, choose corresponding attributes:

| Action | Critical attributes to confirm |
| --- | --- |
| Adding a beneficiary | Name, account identifier, bank, and usage scope. |
| Changing recovery email | Partially masked new email, affected account, and security implications. |
| Granting admin permissions | Grantee, role, tenant, resource, and duration. |
| Signing a contract | Document name, version/hash, involved parties, and meaning of acceptance. |
| Issuing an API key | Key name, scope, audience, expiry, and services allowed to use the key. |
| Deleting data | Target object, scope, count, and recoverability. |

Not every technical field needs to be shown. Display the attributes critical to the user's decision and guarantee they match the data the server will execute.

## 5. Transaction snapshot: freezing confirmed content

When a user initiates confirmation, the server must create a **transaction snapshot** or canonical representation of the transaction contents. The snapshot captures critical attributes at the time confirmation begins.

Conceptual structure example:

~~~json
{
  "transactionId": "txn-2026-00042",
  "transactionType": "TRANSFER",
  "sourceAccount": "account-•••2184",
  "beneficiaryId": "beneficiary-991",
  "beneficiaryName": "An Nguyen",
  "destinationAccount": "••••••4821",
  "destinationBank": "Example Bank",
  "amountMinor": 500000000,
  "currency": "VND",
  "feeMinor": 0,
  "executionDate": "2026-11-22",
  "version": 3,
  "status": "PENDING_CONFIRMATION"
}
~~~

The example uses the smallest currency unit (minor unit) to avoid floating-point errors; representation must follow each currency's rules. This is illustrative data, not a mandatory schema.

Snapshots should:
- be created server-side from validated and checked data;
- carry a transaction ID and version;
- contain all fields affecting the decision;
- disallow arbitrary client overwrites once the challenge is issued;
- have explicit expiry and state;
- be durably stored or protected with appropriate integrity mechanisms;
- serve as the single source of truth at execution.

If the user edits the amount or recipient, the server creates a new version/snapshot and requires fresh confirmation. Never keep old confirmation evidence and apply it to new content.

## 6. Dynamic linking: binding confirmation to the exact transaction

**Dynamic linking** is the principle of tying confirmation evidence to specific transaction attributes, such as amount and recipient. The objective is that if those attributes change, old evidence can no longer confirm the new transaction.

One way to model this is creating a canonical transaction payload and computing a digest:

~~~text
canonicalTransaction =
  version
  + transactionId
  + transactionType
  + sourceAccountId
  + beneficiaryId
  + amountMinor
  + currency
  + feeMinor
  + executionDate
  + relevantTerms

transactionDigest = SHA-256(canonicalTransaction)
~~~

The confirmation challenge can bind to transaction ID, version, digest, account, purpose, nonce, and expiry. When the server receives proof, it verifies the proof was produced for the exact stored digest.

Notes:
- Canonicalization must be byte-level specified, not reliant on arbitrary JSON serialization formatting.
- Field order, encoding, currency units, and null values must be deterministic.
- Do not sign only the transaction ID if contents can change while ID stays unchanged.
- Do not sign only the amount if recipient or source account also matter.
- If fees, exchange rates, execution schedules, or terms alter the user's decision, they must also be bound.
- Any modification to snapshot fields must invalidate prior proof.

~~~mermaid
flowchart TD
    A["Create transaction"] --> B["Server validates and checks data"]
    B --> C["Create snapshot + version"]
    C --> D["Compute transaction digest"]
    D --> E["Display details to user"]
    E --> F["Create challenge bound to digest and expiry"]
    F --> G["User confirms via permitted method"]
    G --> H["Server verifies proof + transaction state"]
    H --> I{"Snapshot/version still matches?"}
    I -- "No" --> X["Cancel proof, require re-confirmation"]
    I -- "Yes" --> J["Atomic transition to APPROVED"]
    J --> K["Execute exact approved snapshot"]
~~~

## 7. Confirmation UX must display exact contents

The confirmation interface is part of the security boundary. Users can only make meaningful decisions if they see critical information prior to approving.

A transfer screen should present clearly:

~~~text
You are confirming a transaction

From:      Checking Account ••••2184
To:        An Nguyen
Bank:      Example Bank
Account:   ••••4821
Amount:    5,000,000 VND
Fee:       0 VND
Execution: Immediately upon confirmation

[Back to edit]             [Confirm transfer]
~~~

UX principles:
- Use explicit labels; avoid "OK" or "Continue" buttons for sensitive actions.
- Show recipient name and enough account digits for user distinction.
- Format amounts and currencies unambiguously.
- Show fees/totals if applicable.
- Highlight changes compared to previous attempts.
- Allow going back to edit; editing must generate a new snapshot/challenge.
- Never place critical content outside the visible viewport or solely inside tooltips.
- Support accessibility and small-screen devices.
- Avoid pressuring users with fake countdowns or threatening messages.

**A browser screen is not automatically a trusted display.** If malware controls the browser or OS, content can be altered before rendering. For high-risk transactions, consider an independent confirmation device/app capable of rendering cryptographically bound details.

## 8. Transaction confirmation methods

Method selection depends on risk level, device, accessibility, and assurance requirements.

| Method | Strengths | Limitations |
| --- | --- | --- |
| Password/PIN step-up | Easy to deploy and familiar | Vulnerable to phishing, keylogging, or reuse; not inherently transaction-bound. |
| TOTP/SMS OTP | Can add possession factor per model | Codes can be relayed/phished; generic codes do not automatically bind amount/payee. |
| Push approval | Convenient UX, can use secondary device | Push fatigue, accidental approval, notifications may lack full details. |
| Number matching | Reduces some blind approvals by requiring code matching | Does not automatically guarantee the code is bound to all transaction attributes. |
| Passkey/WebAuthn | Phishing-resistant by RP ID/origin and uses public-key credentials | Default assertions do not guarantee the authenticator displays amount/payee to the user. |
| Private-key transaction signing | Can sign a specific transaction digest | Requires key protection, canonicalization, and trustworthy display UI. |
| Device certificate/mTLS | Can prove workload/device key control | Does not prove the user read and approved the transaction. |

No single method is automatically safe for all scenarios. Evaluate whether the method is independent of the active session, phishing-resistant, content-bound, and whether users understand what they are signing.

## 9. Does Passkey/WebAuthn confirm transaction contents?

Passkey/WebAuthn is a strong phishing-resistant authentication method when implemented properly. The RP generates a challenge and verifies the assertion against RP ID/origin. However, standard WebAuthn verifies credential control and user verification on the authenticator; it **does not by default display amount, recipient, or transaction details on a trusted authenticator screen**.

The RP can bind the challenge to a transaction digest and store the challenge → transaction relationship on the server. Thus, the assertion can only complete the matching pending transaction if the server checks binding properly. Yet that alone does not prove the user saw or understood transaction details if the browser screen was tampered with.

For transactions needing strong transaction signing:
- use a confirmation device/app with a trusted display or suitable independent channel;
- display exact amount/payee/terms on the confirmation device;
- sign the challenge/digest generated from the snapshot;
- verify signature and transaction state on the server;
- prevent the client from altering data after proof creation.

Do not describe an ordinary WebAuthn assertion as "the user digitally signed the amount and recipient" if the protocol only proves an assertion over a challenge without corresponding trusted display/transaction semantics.

## 10. OTP and push approvals: anti-phishing and blind approval

### OTP

OTPs normally prove a user can access a channel or code-generating authenticator. If an OTP is merely typed into a web page, an attacker can relay the code in real time. OTPs are not inherently bound to a specific transaction unless the protocol explicitly designs that binding.

If using OTP for transaction confirmation:
- require short-lived, single-use, rate-limited codes;
- bind challenge to transaction ID/version/digest;
- reject reusing the same code for another transaction;
- never log OTPs;
- display transaction contents before input;
- weigh phishing risks and prefer stronger phishing-resistant methods for high-value transactions.

### Push approval

Push notifications should display sufficient info for users to recognize the request. Never send repeated pushes hoping the user taps correctly. Enforce rate limits, cooldowns, display login source, amount/payee, number matching, or explicit challenges where appropriate. Reject unrecognized requests and alert on unsolicited pushes.

Number matching reduces blind approvals yet still requires server-side binding to the exact transaction snapshot. Matching a number only helps select the right request on screen; if the transaction payload can change afterward, transaction substitution remains possible.

## 11. Challenges must be random, short-lived, and single-use

Challenges are part of confirmation evidence. The server must generate a fresh challenge per transaction or confirmation attempt, sufficiently random and bound to the transaction snapshot.

Challenge records can store:
- opaque challenge ID;
- transaction ID and version;
- transaction digest;
- account/principal;
- specific purpose such as `CONFIRM_TRANSFER`;
- accepted confirmation methods;
- creation timestamp and expiry;
- status: pending/consumed/revoked.

Challenges must not:
- be shared across multiple transactions;
- be predictable from timestamps or transaction IDs;
- live indefinitely;
- remain accepted after the transaction changes;
- be reusable after confirmation or rejection;
- bind solely to the account without the transaction digest.

If a challenge expires, the transaction requires a new challenge and the user must review current contents again. Never silently extend an old challenge if content or state may have changed.

## 12. Transaction states and atomic state transitions

Transaction confirmation needs an explicit state machine. Example:

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_CONFIRMATION: submit
    PENDING_CONFIRMATION --> APPROVED: valid proof + atomic check
    PENDING_CONFIRMATION --> REJECTED: user declines
    PENDING_CONFIRMATION --> EXPIRED: deadline passed
    PENDING_CONFIRMATION --> CANCELLED: user/system cancels
    PENDING_CONFIRMATION --> SUPERSEDED: transaction edited
    APPROVED --> EXECUTING: execution worker claims
    EXECUTING --> SUCCEEDED: commit
    EXECUTING --> FAILED: execution error
    APPROVED --> CANCELLED: allowed only before execution claim
    SUCCEEDED --> [*]
    FAILED --> [*]
    REJECTED --> [*]
    EXPIRED --> [*]
    CANCELLED --> [*]
    SUPERSEDED --> [*]
~~~

Valid proof must never transition a cancelled, expired, superseded, or executed transaction into approved. The server must check and transition state via atomic operations, such as compare-and-set or database transactions.

Key rules:
- Only one request may transition PENDING_CONFIRMATION → APPROVED.
- Challenges may only be consumed once.
- Transaction version/digest must still match.
- If the transaction is edited, old challenges and proofs become invalid.
- If two confirmations arrive concurrently, only one wins.
- Execution workers only pick up transactions in valid states.
- Execution results must be saved so retries do not cause duplicate side effects.

## 13. Preventing TOCTOU and transaction substitution

**Time-of-check to time-of-use (TOCTOU)** occurs when data is checked at one moment yet changes before use. In transaction confirmation, this bug can let a user confirm one set of contents while the server executes another.

Bug example:
1. Server displays 5,000,000 VND to An.
2. User confirms.
3. Another request swaps beneficiary to Binh or amount to 50,000,000 VND.
4. Execution service reads the latest mutable data instead of the confirmed snapshot.
5. The new transaction executes using the old proof.

Defenses:
- Snapshots and versions are created server-side.
- Challenges bind the digest of all critical attributes.
- Upon confirmation, server checks version/digest still match.
- Approval records the approved digest/version.
- Execution reads only the approved snapshot or re-checks digest/version before commit.
- Never allow downstream services to reconstruct transactions from mutable requests.
- Changing any critical field must create a new transaction version and require fresh confirmation.

## 14. Idempotency and retry handling

Clients may lose connectivity after the server has received confirmation or executed the transaction. When the client retries, the system must not create a second transaction or side effect.

Distinguish:
- **Single-use challenge:** prevents reusing confirmation evidence.
- **Idempotency key:** identifies the same business request when a client retries.
- **Transaction ID:** identifies the transaction.
- **Transaction version:** identifies the confirmed content version.

Example:
- First attempt: transaction T, version 3, proof C1 is verified; server transitions to APPROVED and executes.
- Response is lost.
- Client retries with the same idempotency key or transaction reference.
- Server returns the stored status/result without transferring funds a second time.

Never reopen a consumed challenge just for a retry. If the user must re-confirm due to challenge expiry or changed contents, create a new challenge bound to the new snapshot/version. Handle ambiguous execution outcomes from downstream timeouts via reconciliation states, never sending blind retries of side effects.

## 15. API and client-server boundary

Illustrative API:

~~~http
POST /transactions
Authorization: Bearer <authenticated-session>
Idempotency-Key: order-2026-0042
Content-Type: application/json

{
  "beneficiaryId": "beneficiary-991",
  "amountMinor": 500000000,
  "currency": "VND"
}
~~~

Server verifies permissions and data, then returns transaction ID and canonicalized contents:

~~~json
{
  "transactionId": "txn-2026-00042",
  "version": 3,
  "status": "PENDING_CONFIRMATION",
  "display": {
    "beneficiaryName": "An Nguyen",
    "destinationAccountMasked": "••••4821",
    "amount": "5,000,000 VND",
    "fee": "0 VND"
  },
  "confirmationRequired": true
}
~~~

Client then requests a challenge:

~~~http
POST /transactions/txn-2026-00042/confirmation-challenge
Authorization: Bearer <authenticated-session>
Content-Type: application/json

{
  "version": 3,
  "method": "WEBAUTHN"
}
~~~

Server loads snapshot version 3 from the database itself, creates a challenge, and stores the digest. The client must never submit an arbitrary digest for the server to sign or trust.

After user confirmation:

~~~http
POST /transactions/txn-2026-00042/confirm
Authorization: Bearer <authenticated-session>
Content-Type: application/json

{
  "challengeId": "challenge-opaque-81",
  "proof": "<verified-authenticator-response>"
}
~~~

Server checks:
- session/principal remains active;
- account owns the transaction;
- transaction is pending and version matches;
- challenge matches transaction, purpose, digest, method, and expiry;
- proof is valid per protocol;
- challenge is unconsumed;
- authorization remains valid;
- transition to approved is performed atomically.

Clients must never submit `approved=true`, `mfaPassed=true`, or self-computed transaction digests asking the server to execute.

## 16. Confirmation and execution pseudocode

Illustrative Java example:

~~~java
ConfirmationResult confirm(
        String transactionId,
        String challengeId,
        AuthenticatedPrincipal principal,
        ConfirmationProof proof) {

    PendingChallenge challenge =
        challengeStore.requireActive(challengeId);

    TransactionSnapshot snapshot =
        transactionStore.loadCurrentSnapshot(transactionId);

    policy.requireOwner(principal, snapshot);
    policy.requirePurpose(challenge, "TRANSACTION_CONFIRMATION");
    policy.requireSameTransaction(challenge, snapshot.id());
    policy.requireSameVersion(challenge, snapshot.version());
    policy.requireSameDigest(challenge, digest(snapshot));
    policy.requireNotExpired(challenge, clock.instant());

    proofVerifier.verify(
        proof,
        challenge,
        principal,
        snapshot);

    // Atomic compare-and-set: only one request can approve.
    boolean approved = transactionStore.approveAtomically(
        snapshot.id(),
        snapshot.version(),
        challenge.id(),
        challenge.digest(),
        principal.accountId());

    if (!approved) {
        throw transactionNoLongerConfirmable();
    }

    challengeStore.consumeAtomically(challenge.id());

    return ConfirmationResult.approved(snapshot.id(), snapshot.version());
}
~~~

This pseudocode illustrates responsibilities. In production, consuming the challenge and updating transaction state must occur in a single transaction or a workflow with clear consistency guarantees. If using two separate stores, design failure recovery so there is no un-reconcilable state where "challenge is consumed yet transaction is not approved" or vice versa.

Execution worker:

~~~java
ExecutionResult executeApproved(String transactionId) {
    return transactionStore.withLock(transactionId, tx -> {
        if (tx.status() == Status.SUCCEEDED) {
            return tx.savedResult(); // idempotent retry
        }
        if (tx.status() != Status.APPROVED) {
            throw notExecutable();
        }

        tx.requireApprovedVersionAndDigest();
        tx.markExecuting();

        ExecutionResult result =
            paymentRail.executeOnce(tx.immutableApprovedSnapshot());

        tx.storeResultAndMarkFinal(result);
        return result;
    });
}
~~~

Pseudocode does not replace transaction boundaries, outboxes, reconciliation, or the payment rail's idempotency contracts. For distributed systems, explicitly design what happens when downstream has executed but the response times out.

## 17. Transaction changes after confirmation

A transaction may change because the user edits it, fees change, exchange rates fluctuate, the recipient is updated, or policy requests additional info.

Rules:
- If confirmed attributes change, increment version.
- Mark the old snapshot as superseded.
- Revoke pending challenges of the old version.
- Re-display all relevant attributes.
- Require the user to re-confirm.
- Never carry old proof forward to a new version.

For transactions with fluctuating fees/exchange rates, clearly specify:
- whether fee/rate is locked at creation or may change;
- what change threshold triggers re-confirmation;
- how the final total amount is displayed;
- quote expiration time;
- how expired quotes are handled.

If the system cannot guarantee confirmed contents remain accurate at execution time, cancel or require re-confirmation.

## 18. Cancellation, decline, timeout, and recovery

Users must have a clear option to decline or cancel. Never treat non-response as approval.

- **Decline:** user actively refuses; transaction moves to REJECTED.
- **Cancel:** user or system cancels prior to execution; transaction moves to CANCELLED if status permits.
- **Expire:** deadline passed; pending challenge and transaction are no longer accepted.
- **Supersede:** content changed; old version can no longer be confirmed.
- **Recovery:** user lost authenticator; requires an identity/credential recovery workflow at appropriate assurance before confirming a new transaction.

Never allow support staff to mark a transaction approved just because a user called or emailed. Recovery workflows must verify the account and reissue credentials; they must never become a shortcut bypassing transaction confirmation.

For transactions in EXECUTING state, cancellation may no longer be feasible. UI must distinguish "submitted for processing", "reconciling", and "completed", avoiding promising cancellation when side effects are irreversible.

## 19. Auditing and confirmation evidence

Audit records should answer:
- Who initiated the transaction?
- Which account/principal confirmed it?
- Which snapshot/version was displayed to the user?
- Which critical attributes and digest were confirmed?
- What were the confirmation method and assurance context?
- When was the challenge created, expired, and consumed?
- Who or which service executed it?
- What were the final outcome and downstream reference ID?

Can store:
- transaction ID/version;
- verified account ID and tenant;
- snapshot reference or canonical digest;
- display/confirm timestamps to a trustworthy degree;
- method and verifier result;
- opaque challenge ID and status;
- approval actor and execution service;
- idempotency key reference;
- reason codes, request/correlation ID, and outcome.

Never log passwords, OTPs, private keys, raw session cookies, raw access tokens, or unnecessary full sensitive payloads. A digest does not replace protecting the snapshot; retain snapshots or sufficient data for investigation per retention policy.

## 20. Common implementation mistakes

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Requiring only re-login without displaying transaction | User does not know what they are approving | Display transaction details clearly. |
| Generic OTP across all actions | OTP can be relayed to another transaction | Bind challenge to transaction ID/version/digest. |
| Signing only transaction ID | Content can change while ID stays fixed | Sign/bind digest of critical fields. |
| Displaying one recipient while executing another | Transaction substitution | Immutable snapshot and execution uses exact snapshot. |
| Altering amount post-confirmation | Old proof applies to new data | Version/digest check; require re-confirmation. |
| Trusting `approved=true` from client | Client forges approval state | Server verifies proof and transaction state. |
| Describing WebAuthn as trusted transaction display | User might not see signed contents | Distinguish challenge binding from trusted display. |
| Contextless push approve | Push fatigue and blind approvals | Display details, number matching, rate limits. |
| Non-expiring or reusable challenges | Replay | Random nonce, expiry, and one-time consume. |
| Two concurrent approve requests | Transaction processed twice | Atomic state transition and idempotency. |
| Execution reads mutable request | TOCTOU | Execute only immutable approved snapshot. |
| Retry creates new side effect | Duplicate payment/transaction | Idempotency keys and durable result storage. |
| Fee/rate changes without re-confirmation | User approved a different total | Quote snapshot, version, and change policy. |
| Weak recovery | Attacker bypasses transaction confirmation | Commensurate recovery assurance and auditing. |
| Logs contain OTP/proof/token | Confirmation evidence leaked | Redaction, secret handling, and retention. |

## 21. Testing transaction confirmation

| Test case | Expected result |
| --- | --- |
| User confirms current snapshot with valid proof | Transitions to APPROVED exactly once. |
| Proof has valid signature but different transaction ID | Reject. |
| Proof bound to old version | Reject and require re-confirmation. |
| Amount modified after challenge creation | Digest/version mismatch; reject. |
| Beneficiary modified after user viewed | Old proof invalidated. |
| Currency or source account modified | Require fresh confirmation. |
| Fee/rate changes beyond policy | Supersede snapshot and re-confirm. |
| Expired challenge | Reject. |
| Consumed challenge resubmitted | Reject replay. |
| Two confirm requests arrive concurrently | Only one request approves successfully. |
| User declines | Transaction becomes REJECTED; no execution. |
| Cancelled transaction | Cannot approve with old proof. |
| Already succeeded transaction | Retry returns saved result; no second execution. |
| Client sends `approved=true` | Ignored; server requires valid proof. |
| WebAuthn assertion valid for another challenge | Reject due to challenge/transaction binding. |
| Push approval mismatches transaction | Reject. |
| Correct OTP belonging to another transaction | Reject. |
| User session revoked | Reject confirmation. |
| Account or beneficiary locked prior to commit | Apply updated policy; do not execute if invalid. |
| Authorization revoked between confirm and execution | Execution re-checks mandatory conditions per policy. |
| Downstream timeout after possible execution | Reconcile by idempotency reference; do not send blind side effects. |
| Replay from another tenant | Reject due to principal/tenant binding. |
| Audit missing snapshot/version/digest | Operational test fails; insufficient forensic evidence. |

### Race and TOCTOU testing

Run concurrently:
- two requests confirming the same challenge;
- one confirm request and one transaction edit request;
- one confirm request and one cancel request;
- logout/session revocation while confirmation is pending;
- execution worker running concurrently with retries;
- updating beneficiary while transaction is pending.

Inspect database and downstream side effects, not just HTTP status codes. Each transaction must execute at most once and strictly against the approved snapshot.

## 22. Case study exercise

An application lets users transfer money. The UI shows 2,000,000 VND to An's account. The user enters an SMS OTP. The backend merely verifies the OTP and then fetches the latest transaction data from the database to execute. Another request can swap the beneficiary before the worker processes it. When the user receives no response, the client retries the confirm request.

**Analysis requirements:**

1. Why does a valid OTP not prove the user approved the exact recipient and amount?
2. Which fields must reside in the transaction snapshot?
3. How do you bind the challenge to amount, currency, source, and beneficiary?
4. If the beneficiary changes after display, what must happen?
5. How do you prevent two concurrent confirm requests?
6. How must retries after timeout use idempotency?
7. Which data must the worker read to execute?

**Analysis guide:** OTP must bind to the transaction challenge and still carries phishing/relay limits. Server creates an immutable snapshot, version, and digest of critical fields; challenge binds digest and expiry. Changing beneficiary creates a new version and invalidates old proof. Atomic compare-and-set allows only one request to approve. Retries use transaction/idempotency reference and return the stored outcome. Worker executes the immutable approved snapshot, never reading the latest mutable request.

## 23. Review checklist

- [ ] Distinguish authentication, step-up, transaction confirmation, authorization, and execution.
- [ ] User is shown complete critical attributes before confirming.
- [ ] Transaction snapshot is server-created with explicit ID/version and state.
- [ ] Challenge binds to transaction ID, version, digest, principal, purpose, and expiry.
- [ ] Canonicalization and currency units are precisely defined.
- [ ] Changing critical attributes invalidates prior proof.
- [ ] Proof is verified according to configured method and policy.
- [ ] Never trust client-asserted booleans or digests.
- [ ] WebAuthn challenge binding is not mischaracterized as trusted transaction display.
- [ ] OTP/push includes anti-replay, rate limits, and blind-approval/phishing mitigations.
- [ ] Challenge is consumed only once.
- [ ] Transaction state transitions are atomic.
- [ ] Execution uses only the approved snapshot/version/digest.
- [ ] Idempotency prevents duplicate side effects on retry.
- [ ] Cancel, decline, expiry, and supersede have clear semantics.
- [ ] Authorization and account/beneficiary status are checked per policy.
- [ ] Audits retain sufficient evidence of confirmed contents and execution results.
- [ ] Logs contain no OTPs, secrets, tokens, or raw proofs.
- [ ] Tests cover races, TOCTOU, replay, parameter tampering, and downstream timeouts.

## 24. Takeaways

**Transaction confirmation must prove the user approved the exact transaction contents the system will execute.** To achieve this, the server creates an immutable snapshot, displays critical attributes, binds challenges/proofs to version and digest, checks state atomically, and executes the exact approved snapshot. Strong login or a valid OTP alone does not guarantee transaction contents were not altered.

When reviewing, ask: **What exactly did the user see? Which amount, payee, and terms is the evidence bound to? If data changes post-confirmation, is old proof invalidated? Can two concurrent requests approve or execute twice? Are retries after timeouts safe? Does audit evidence show which exact transaction was actually approved?**
