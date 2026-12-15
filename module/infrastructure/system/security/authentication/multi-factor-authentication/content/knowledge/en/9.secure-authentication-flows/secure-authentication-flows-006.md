# Distinguishing Login Authentication from Transaction Content Confirmation

Someone logs in with a passkey, fingerprint, or password plus OTP. The service verifies they have authority to use the account and creates a session. Immediately afterward, a request arrives to transfer **5,000,000 VND** to a new recipient. **Having logged in does not automatically prove the person wants to make that transfer**, much less that they saw and agreed to the exact **amount, recipient, and source account**.

Separating these two forms of evidence is foundational to secure authentication flows:

- **Login authentication:** proves the claimant controls a registered identity or authenticator at a given assurance level and timestamp.
- **Transaction confirmation/authorization:** proves an authorized person **reviewed and agreed to the specific action, on the exact core data**, before execution.

This lesson belongs to the **Secure Authentication Flow Design** chapter of module **SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION**, aiming to **understand the nature of multi-factor authentication and related factors**. Its content is **general information security knowledge**, independent of specific programming languages, frameworks, banking apps, or identity services.

After this lesson, learners will be able to:

1. Separate **identity authentication, execution permissions, session assurance level, and transaction intent**.
2. Recognize why "MFA passed" does not mean "transaction approved by the user."
3. Design confirmation flows bound to **action type, target, value, session, expiration, and data version**.
4. Analyze threats such as **session hijacking, post-confirmation data tampering, OTP relay, blind approval, and UI spoofing**.
5. Understand **limitations of WebAuthn, TOTP, and push** as transaction-content confirmation evidence.
6. Propose tests and audit evidence sufficient for investigation without exposing authentication secrets.

## 1. Authentication, Authorization, and Intent Confirmation Are Three Distinct Tasks

A system handling high-consequence actions must answer **three separate questions**:

| Question | Activity | Evidence or Check |
| --- | --- | --- |
| **Who is accessing?** | Authentication | Authenticator, WebAuthn signature, password/OTP, timestamp, and assurance level |
| **What are they allowed to do?** | Authorization | Roles, resources, limits, permission scope, business rules |
| **What exactly do they intend to execute?** | Transaction confirmation | Displayed and confirmed content, pending request, binding to exact data about to execute |

For example, an administrator logs in successfully with a security key:

- That can **prove session identity**.
- Authorization rules determine whether they **have permission to grant roles**.
- Action confirmation must make clear **which role they are granting, to which account, and with what scope**.

Never use a contextless **"Agree"** button to stand in for all three checks. Conversely, not every trivial action needs separate transaction confirmation: policy must follow **impact and risk**.

### MFA Does Not Inherently Solve Intent

MFA combines evidence across categories such as **knowledge, possession, biometrics**, or a cryptographic authenticator with suitable user verification. That evidence helps answer **who is authenticating**, yet **does not automatically encode the transaction list the person read and approved**.

This is a property of the problem space, not a default bug in MFA.

## 2. Two Flows That Look Similar Yet Serve Different Goals

| Element | Login | Transaction Confirmation |
| --- | --- | --- |
| Goal | Issue or refresh an **access session** | Authorize **one specific action** |
| Subject / Target | Identity, authenticator, service | Action, resource, value, recipient |
| Displayed content | Service and login prompt | **Each decisive detail**: e.g., amount, recipient |
| Evidence to verify | Challenge/credential/OTP and auth policy | Permissions, auth freshness, **approved content**, and request state |
| Outcome | Session/token with appropriate privileges | Data mutation, money transfer, adding recipient, granting privilege |
| Reuse boundary | Per session lifecycle and reauthentication policy | Typically **very narrow**: one transaction or defined scope |

### Flawed Example

A user enters a valid TOTP after clicking "Verify." The server records **mfa_passed = true** and allows arbitrary transactions for an extended period.

Risk: a malicious client can exploit that state to submit a **different command**, with a different recipient or amount, without proof the user ever saw the new content.

### Principled Correct Example

The server creates **a pending transaction** for the exact recipient and amount, displays accurate data, requires confirmation at the appropriate assurance level, and **executes only that exact request** if content, permissions, and evidence remain valid.

**Key takeaway:** proving **authority to use a session** and proving **consent to executed content** must not be conflated.

## 3. Actions That Require Content Confirmation

It is not just money transfers. Any action with major or hard-to-reverse consequences may need a contextual confirmation layer:

| Category | Examples | Essential Content to Make Clear |
| --- | --- | --- |
| **Payments** | Funds transfer, bill payment, asset withdrawal | Amount, currency, source account, recipient, material fees |
| **Recovery channel changes** | Changing recovery email/phone | Old channel, new channel, login impact |
| **Security changes** | Disabling MFA, adding passkey, changing password | Change type, affected authenticator/channel |
| **Privilege grants** | Adding admin, changing roles | Grantee, role, scope, duration |
| **App authorization** | Granting OAuth scopes to another app | App identity, requested permissions, accessible data |
| **Data export or deletion** | Bulk download, permanent deletion | Dataset, scope, consequences/reversibility |
| **Operational config changes** | Disabling monitoring, rotating keys, editing policies | Resource and blast radius |

Exact thresholds and controls depend on business/regulatory needs. **Not every minor transaction needs the same confirmation bar as privileged admin changes**, yet every confirmed transaction must execute the **exact content policy required to be confirmed**.

## 4. Threat Model: Valid Session Yet Wrong Transaction Intent

Assume an attacker can **control an authenticated session**, or trick a user into authenticating an action different from what they expect. That differs from stealing a password and failing to bypass MFA.

Assets to protect:

- Login sessions and tokens.
- Transaction details prior to confirmation.
- Account permissions and limits.
- Step-up authentication results, if any.
- Transaction states: pending, approved, executed, rejected.
- Audit logs and reversibility/incident-response capabilities.

~~~mermaid
flowchart TD
    A[Logged-in user] --> B[Compose specific action]
    B --> C[Server canonicalizes and checks permissions]
    C --> D[Display content to confirm]
    D --> E[Step-up or confirmation per policy]
    E --> F{Evidence matches exact transaction?}
    F -- No --> G[Reject, cancel, or re-verify]
    F -- Yes --> H[Final check on immutable content and permissions]
    H --> I{Still valid?}
    I -- No --> G
    I -- Yes --> J[Execute exactly once]
    J --> K[Log audit and notify]
~~~

### Points an Attacker May Target

1. **Before display:** tampering with request data on the client or via an untrusted component.
2. **During display:** altering messages so the user thinks they are approving a login rather than a transfer.
3. **During verification:** tricking the user into entering an OTP or approving push for an attacker's transaction.
4. **After verification:** changing recipient/amount while reusing old authentication results.
5. **At execution:** reusing one approval twice or exceeding limits via concurrency.
6. **Post-execution:** hiding traces, minting new tokens/privileges, or suppressing notifications.

This model shows that strengthening login alone **does not replace** transaction integrity controls.

## 5. End-to-End Example: Transferring to a New Recipient

Suppose a user wants to transfer **2,500,000 VND** from account **A-001** to **B-002**. These are illustrative values, not real accounts.

### Business Content to Confirm

~~~yaml
transaction:
  id: "tx-EXAMPLE-01"
  kind: "transfer"
  source_account: "A-001"
  beneficiary_account: "B-002"
  amount: "2500000"
  currency: "VND"
  fee: "0"
  state: "pending_confirmation"
~~~

When displaying, the system should present clearly:

> You are transferring **2,500,000 VND** from **A-001** to **B-002**. Confirm only if you initiated this request and all details are accurate.

**Never display B-002 yet execute C-999.** Nor treat "login succeeded" verification as proof the user approved B-002.

### Four Independent Checks

1. **Account:** session belongs to a subject authorized for A-001.
2. **Authorization:** account is allowed to transfer that amount within limits to this recipient.
3. **Confirmation proof:** satisfies authentication/step-up requirements and binds to **tx-EXAMPLE-01**.
4. **Consistency:** executed content **matches the version confirmed by the user**.

If any condition fails, the transaction must not complete.

## 6. Transaction Binding: What Exactly Must Be Bound?

**Transaction binding** ensures a confirmation result is valid only for **a defined set of transaction data**.

Depending on the domain, this dataset may include:

- **Action type:** transfer, change recipient, mint API token, grant privilege.
- **Subject/account:** requesting account and permission scope.
- **Destination:** recipient, modified resource, or privilege grantee.
- **Quantity/value:** amount, currency, limit, units, effective date.
- **Material terms:** fees, duration, data access rights, irreversibility conditions.
- **Transaction ID and data version:** to tie to one specific request.
- **Session/principal and policy:** permitted approver and method.
- **Expiry and state:** pending, approved, executed, canceled, expired.

Non-decisive details (e.g., UI button placement) do not need binding. Conversely, changing **a single character in the recipient account** alters the action's nature and must invalidate prior approval.

### Never Bind Only via the UI

A dialog showing the amount is a **mechanism for human reading**, not proof the server will execute that exact figure. The server must bind displayed/confirmed data to the data used at commit time.

Never place **amount/recipient solely in client-controlled hidden inputs** and assume they cannot be altered.

## 7. Canonicalizing Data Before Confirmation

To check that a transaction was not swapped, the system needs a unified **representation of core data**.

For example, representations:

- **2.500.000 VND**
- **2500000 VND**
- **2,500,000 VND**

may mean the same monetary value, yet comparing un-canonicalized strings can introduce mismatches between what is **viewed**, **confirmed**, and **executed**.

Principles:

1. Use **exact currency units, rounding rules, and numeric types** fit for the domain; avoid amount drift from floating-point math.
2. Canonicalize and verify **real recipient identifiers**, not merely collision-prone display names.
3. Handle currency codes, source accounts, fees, and term versions uniformly.
4. Guard against lookalike characters in recipient names or IDs; display meaningful identifiers.
5. Keep a **canonicalized transaction snapshot** on the server; if hashing, strictly define serialization/canonicalization.
6. Any change to **decision-affecting** data must invalidate prior approvals.

### Does a Transaction Hash Solve Everything?

Hashing helps the server detect modified bytes:

~~~text
digest = SHA-256(canonical_transaction_bytes)
~~~

Yet **a hash does not prove the user saw clear, trustworthy data**. It only checks that two compared byte sequences match. If browser malware alters displayed content while the server uses a different snapshot, a matching hash on the server can still reflect a **transaction the user never intended**.

Both **server-side data binding** and **trustworthy content-confirmation UI** are needed according to risk level.

## 8. Secure Confirmation Flow with Pending Transactions

A common operational pattern is creating a **pending transaction** and transitioning states under strict control.

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as Client
    participant S as Transaction Service
    participant A as Authenticator
    U->>C: Enter transaction
    C->>S: Submit data
    S->>S: Canonicalize, check permissions, create pending transaction
    S-->>C: Core details for user review
    U->>C: Choose confirm
    S->>A: Challenge/step-up bound to pending ID and policy
    A-->>U: Context-specific verification prompt
    U->>A: Verify/approve
    A-->>S: Auth response
    S->>S: Verify proof and unchanged content
    S->>S: Recheck permissions, limits, state
    S->>S: Transition state and execute once
    S-->>U: Result and notification
~~~

Phases:

**Phase 1 – Initiation.** Server canonicalizes data and verifies the user is allowed to propose the action.

**Phase 2 – Display.** UI presents the exact core content to be executed. Do not hide critical details behind a generic "Verify" label.

**Phase 3 – Authentication or Confirmation.** Per policy, user uses an eligible authenticator; result links to **pending ID**, session, and data version.

**Phase 4 – Execution.** Server rechecks conditions and transitions state **atomically**, never letting fresh client-submitted data overwrite the approved transaction.

**Phase 5 – Post-check.** Record outcome, notify, and provide review/reconciliation or reversal mechanisms per business capability.

### States Should Be Explicit

~~~text
draft
  |
  v
pending_confirmation
  |           |             |
  |           |             +--> expired
  |           +-----------------> canceled
  |
  v
confirmed
  |
  v
executing
  |            |
  v            v
completed     failed / requires_reconciliation
~~~

Never treat **pending** as **executed**, nor treat **user entered OTP** as successful execution.

## 9. What Role Does Step-Up Authentication Play?

**Step-up authentication** requires **fresher or stronger** evidence right when a user prepares a sensitive action. It may be required when:

- The session has lived a long time or initial authentication was weak.
- The action has high consequences.
- Device, session, or behavioral risk signals appear.
- The user wants to change MFA, recovery channels, or admin privileges.
- Regulations/industry standards mandate stronger authentication for a specific operation.

Distinguish carefully:

- **Reauthentication:** re-verifying identity; may use the same method tier.
- **Step-up:** raising or refreshing assurance level per action requirement.
- **Transaction confirmation:** binding consent to **exact action content**.

**A successful step-up is still not necessarily transaction confirmation.** If user verification only asks "Do you want to log in?", it does not verify the user agreed to a transfer or app permission grant.

### When Can Authentication Evidence Be Reused?

Policy may allow a **sufficiently strong and fresh** session to perform certain permitted actions within bounds. That does not mean every verification gets a **blanket right to approve every transaction**.

For hard-to-reverse actions, prefer **very narrow scope** and specific content confirmation, even if the login session already achieved strong MFA.

## 10. One-Time OTPs Do Not Inherently Bind Content

A TOTP or SMS OTP helps confirm the user controls a registered factor, yet **a manually entered code carries no information about recipient or amount**.

Example:

- Login page asks for an OTP.
- Money transfer also asks for an OTP.
- The user sees only **"Enter code to continue."**

The user may think they are verifying login while the server applies the code to a transaction. Identical UI prompts cannot convey **intent**.

### Transaction-Bound OTPs

A service can issue a dedicated code for a **pending transaction**, tying the code to its ID, expiration, and server-canonicalized content. That is an improvement because **transaction A's code cannot apply to transaction B**.

Yet two questions remain separate:

1. **Which transaction does the verifier prove the code matches?**
2. **Did the user actually inspect and understand that transaction?**

A spoofed site or social-engineering phone call can still trick the user into **reading out a code meant for an unwanted transaction**. This mechanism reduces cross-flow/replay errors, yet **does not automatically provide phishing-resistant authentication or indisputable intent proof**.

### SMS and Email Carry Specific Risks

SMS is vulnerable to **SIM swap, message forwarding, and number porting**. Email codes depend on **mailbox/email-session security** and may not constitute an independent factor. Protect **enrollment, change, and recovery channels**, not merely code length.

## 11. Push Approval: Login Verification or Transaction Approval?

An **"Approve/Deny"** push prompt is easily confused if a user simultaneously logs in and runs different operations.

| Prompt | What Does the User Learn? | Issue |
| --- | --- | --- |
| **"Do you want to accept?"** | Almost nothing about the action | Too vague |
| **"Log in to service X?"** | Login context only | Does not confirm a transaction |
| **"Transfer 2,500,000 VND to B-002?"** | Core transaction details | Still requires server-side binding to exact content |
| **"Allow app Y to read email and files?"** | Authorization scope | Must verify app/scopes and policy permission |

**Number matching** lowers blind-approval risk in many MFA flows, yet **does not prove website origin or transaction content**. If a user interacts with a phishing site, they can still be lured into confirming the attacker's challenge.

### Countering Push Fatigue

- Cap uncompleted approval requests.
- Allow denying and reporting **"Not me."**
- Show action type, context, time, and critical data.
- Stop sending infinite pushes once a user denies.
- Detect approvals following multiple denials and abnormal login signals.

Never shift all responsibility onto the user; the system must **grant no access** when the challenge is wrong, expired, denied, or mismatched with the transaction.

## 12. WebAuthn/FIDO2: Phishing-Resistant Yet Does Not Automatically Sign Transaction Content

**WebAuthn** uses the authenticator's **private key** to sign a response bound to a **challenge** and service metadata. In principle, an assertion signs:

~~~text
authenticatorData || SHA-256(clientDataJSON)
~~~

Where:

- **clientDataJSON** contains operation type, challenge, and **origin**.
- **authenticatorData** contains **RP ID hash**, user presence/user verification flags, and related data.
- **Signature** is verified against the registered credential's public key.

Because of **challenge – origin – RP ID** binding, WebAuthn defeats many code-relay/phishing attacks from spoofed domains. A passkey with appropriate **user verification** supports high-assurance MFA policies.

However, a **standard WebAuthn assertion does not automatically contain human-read transaction text**, such as recipient B-002 and amount 2,500,000 VND.

### Can a Challenge Be Bound to a Pending Transaction?

You can design **server-side challenge binding**:

1. Server creates a pending transaction with canonicalized content.
2. Generates a unique challenge and links it to **pending transaction ID, session, and content version**.
3. Requests WebAuthn authentication with that challenge.
4. Server checks signature, origin, RP ID, user verification, and challenge state.
5. Before commit, server verifies **transaction content is unchanged** and bindings still hold.

This ensures the **authentication signature cannot be transplanted onto another pending transaction**. However, it **does not mean the authenticator displayed, parsed, or signed human-readable transaction text**.

### Trusted Display and Transaction Signing

For high assurance, systems may require an **independent trusted display channel or protected contextual transaction-signing mechanism**. The aim is proving the user **was genuinely presented with accurate data** prior to approval.

A screen modifiable by malware/XSS lacks the same trust as a dedicated device with a display and protocol built for transactions. Even so, a second device is not automatically trustworthy if tied to a synced account or compromised app.

**Never market "uses WebAuthn" as an automatic guarantee that every transaction was signed per user intent.** Evaluate transaction authorization mechanisms separately.

## 13. Protecting Against Post-Confirmation Data Tampering: TOCTOU

**Time-of-check to time-of-use (TOCTOU)** happens when data is checked at one moment, then changed before execution.

Example:

1. Server creates pending transaction to **B-002**.
2. User reads and approves **B-002**.
3. Before commit, request data changes to **C-999**.
4. If server checks only **"is authenticated"**, the altered command can execute wrongly.

**Mitigations:**

- Store an **immutable snapshot** or canonicalized transaction version on the server.
- Bind confirmation proof to **transaction ID + version/digest**.
- If any decision-affecting field changes, **invalidate the old approval**.
- Recheck permissions, limits, and resource state **right before commit**.
- Execute via an **atomic/transactional** operation or system-appropriate equivalent.
- Distinguish already-executed errors from response-delivery errors to avoid duplicate execution on retry.

A **hash** helps detect byte modifications, but does not replace **verifying displayed content**.

## 14. Preventing Reuse of One Confirmation Across Multiple Transactions

Another issue is **replay** or concurrent handling: a user confirms one transaction, yet the same request is sent multiple times.

### Required Conditions

- **Transaction ID** identifying the transaction.
- **Challenge/approval ID** bound to the exact action.
- **State** updated monotonically per rules.
- **Expiration** on the challenge/approval.
- Verified **account, session, and method bindings**.
- **Idempotency key** or equivalent at execution layer so retries do not duplicate transactions.
- **Atomic check** before transitioning pending → executing/completed.

Illustrative pattern:

~~~text
pending_confirmation
    |
    | valid proof, exact content, unexpired
    v
confirmed
    |
    | authorize execution exactly once
    v
executing -> completed

Repeated request for same action ID:
    -> return known state/outcome
    -> DO NOT execute a new action
~~~

Never use an unscoped **mfa_passed** outcome to approve both transaction A and transaction B. If a product intentionally supports batch confirmation, **batch scope, individual targets, and core data must be explicitly defined and understood by the user**.

## 15. Privilege Boundaries and Separation of Duties

Even with content confirmation, the system must still check **authorization**.

For example, an employee authorized to **propose** a payment may not **approve** payments above a threshold themselves. Strong MFA proves the employee's identity; it **does not alter their role**.

A workflow may require:

- Proposer differs from approver.
- Approver holds an eligible role/scope.
- Approver sees the exact final content and any modifications.
- Confirmation proof binds to the **actual approver**, not the proposer's session.
- Separate approval at **each tier** if organizational policy requires.
- If the approver's permissions change or are revoked before commit, the system rechecks.

### OAuth Consent Is a Related Yet Distinct Case

A prompt **"Allow third-party app to read email"** is an **authorization grant decision**, not login MFA. Users can log in with a passkey and still be tricked into **approving dangerous OAuth scopes**.

Verify **app identity, publisher where appropriate, permission scope, data, and grant validity**, alongside organizational approval policy. Never treat completing login MFA as proof the user consented to all app permissions.

## 16. Selecting Assurance by Risk, Never One Rule for Everything

| Scenario | Primary Risk | Protection Direction |
| --- | --- | --- |
| Viewing routine content | Session hijack, unauthorized read | Protected session, authorization |
| Changing low-sensitivity contact info | Inaccurate profile | Reauthentication/step-up per risk and policy |
| Changing recovery email/phone | Long-term account takeover | Strong step-up, authority proof, old-channel notification |
| Adding or removing MFA | Future login takeover | Reauthentication/step-up with trusted factor, audit, and safe recovery |
| Transferring to a new recipient | Financial loss via destination swap | Display recipient/amount, binding, confirmation, and fraud controls |
| Granting admin privileges | Privilege escalation | Phishing-resistant MFA when appropriate, least privilege, and independent approval |
| Irreversible data deletion | Permanent data loss | Confirm content/scope, safeguard policies, optional waiting period |

**IP, location, and device posture signals aid risk assessment**, yet never become MFA factors themselves. A low risk score is no reason to waive minimum safeguards for high-consequence transactions.

**No single "just stepped up" duration fits every system.** Permitted freshness depends on account, operation, policy, session trust, and industry requirements.

## 17. Confirmation UI Must Tell the Truth

Users cannot accurately confirm what they **cannot see or understand**.

A sound confirmation screen:

1. States clearly **whether this is a login or a sensitive transaction/action**.
2. Displays **recipient/target, amount/privileges, currency, and core details**.
3. Never hides decisive data behind a link or unrelated screen.
4. Distinguishes **Confirm** and **Cancel** buttons, avoiding default auto-accept.
5. Avoids pressuring language like "click now to avoid account lock."
6. Shows that if data changes, confirmation must be **performed again**.
7. Supports accessibility: screen readers, readable formatting, and safe fallback methods.
8. Avoids leaking unnecessary data on **push notification lock screens**.
9. Provides a way to report **"I did not initiate this action."**

### Limits of UI

Data rendered through a compromised client may **differ from server-held data**. Claiming "was displayed" must be weighed against the presentation channel's trustworthiness, not merely assuming browsers are always honest.

Clear UI reduces accidental approvals, yet **does not replace server-side binding checks**.

## 18. Audit Logs: Proving What Happened?

For sensitive transactions, logs should suffice to reconstruct:

- **Who** requested and who approved.
- **Action type** and resource identifier.
- **Session and authentication level** used.
- **Pending transaction ID, version, or digest** of confirmed content.
- **Timestamps** of initiation, verification, expiration, and execution.
- **Final status** and rejection reason if any.
- **Post-approval changes**, if any occurred.
- **User notifications** or independent approvals per policy.

### Never Turn Logs into a Secret Vault

**Never write OTPs, passwords, PINs, TOTP seeds, private keys, recovery codes, or session cookies/tokens into logs.** For recipients, account numbers, and business data, **masking, access controls, and proper retention** may be required.

Storing a **transaction digest** helps match content, yet does not prove the user definitely read that content on a trusted device. Reflect the exact **strength and limitations of evidence** in audit records.

An event logged as **"MFA success"** only states authentication passed policy; it does not replace a record stating **"transaction tx-... was approved with which fields."**

## 19. Test Matrix for Authentication and Transaction Confirmation Flows

Use **authorized** environments and data. Never test scenarios against real transactions or unauthorized user accounts.

| Case | Expected Outcome |
| --- | --- |
| Login succeeds, no transaction requested | Session exists, **no implicit transaction approval** |
| Client submits sensitive transaction bypassing confirmation page | Server enforces policy, refuses auto-execution |
| Transaction A approved, Transaction B unapproved | B cannot use A's proof |
| Amount changed after approval | Old approval invalidated; re-confirmation required |
| Recipient changed after approval | Old approval invalidated; re-confirmation required |
| Approval for account X used on account Y | Rejected |
| Step-up expired | Cannot confirm new requests outside policy |
| Challenge already consumed | Cannot be reused |
| Two concurrent execution requests for same transaction ID | At most one valid business effect |
| Network retry after server already executed | Returns appropriate status/result, does not transfer twice |
| Approver privileges revoked before commit | Recheck authorization and reject |
| Valid OTP code not belonging to pending action | Does not auto-approve another pending action |
| Valid number matching yet wrong action displayed | Do not conclude trustworthy content confirmation occurred |
| Valid login WebAuthn without transaction binding | Do not assume monetary transfer approved |
| Session revoked while pending | Do not continue using invalid approval |
| Action canceled by user | Not executed; canceled state persisted |
| Displayed content omits recipient or amount | Transaction confirmation flow fails design review |
| Risk engine unavailable | Mandatory auth/confirmation policy not waived |
| OAuth scopes/app changed while pending | Require re-confirmation for new scopes |
| Logs contain OTPs/seeds/tokens or prohibited data | Security test FAILS |

**Test both API and UI.** Do not merely verify that clicking "Transfer" opens an MFA modal; the API must still reject requests lacking valid evidence.

## 20. Applied Scenarios

### Scenario A — Strong MFA, Wrong Recipient

A user logs in with a passkey. The confirmation screen shows transfer to **B-002**, yet the server receives a request to **C-999**.

**Analysis:** strong login cannot fix inconsistent transaction data. The system must verify the confirmed snapshot and reject the alteration.

### Scenario B — User Thinks They Are Only Logging In

A phone prompt says "Verify account," whereas it actually relates to adding a new payout recipient.

**Analysis:** missing action semantics; approval-trick risk. Notifications and challenges must bind to the **real purpose**, display core content, and never be reusable like generic login verification.

### Scenario C — One Approval Submitted Twice

After confirming a transfer, the browser hits a network error and retries the request.

**Analysis:** requires idempotency, transaction states, and concurrency control. If already executed, retries must never create a second transfer.

### Scenario D — Admin Properly Authenticated Yet Lacking Permission

An employee with a valid UV passkey tries to grant system privileges beyond their authority.

**Analysis:** strong authentication verifies identity, not new privileges. The server must deny or route to independent approval.

### Scenario E — Dedicated OTP Yet User Still Tricked

An OTP is sent to confirm security settings changes, yet the user is fooled into thinking it is an "error cancellation" code and reads it to a caller impersonating support.

**Analysis:** binding a code to one pending action stops cross-flow misuse, yet does not guarantee **intent**. Clear notification wording, training never to share OTPs, phishing-resistant methods, and support controls are needed.

### Scenario F — Transaction from Suspicious Device

A user completes valid FIDO authentication, yet the endpoint triggers critical compromise alerts.

**Analysis:** auth proof may be valid while the **display or execution channel is no longer trustworthy**. Policy may restrict/deny and demand a more trustworthy confirmation channel.

### Scenario G — OAuth Consent Post-Login

A user passes MFA and then grants a sketchy app permission to read email and files.

**Analysis:** **permission grant approval** differs from login. Verify app, scopes, policy, and grant; never use login success to claim permissions were granted with valid intent.

## 21. When an Unapproved Transaction Is Detected

Response must address both **the account and the specific action**, not merely reset passwords.

1. **Halt or cancel** cancelable pending transactions; assess stopping execution/reconciliation if already started.
2. **Revoke sessions and tokens** suspected compromised per policy, requiring reauthentication.
3. **Inspect authenticators and recovery:** were new factors, recovery channels, or permission changes added?
4. **Reconcile transaction records:** draft content, confirmed snapshot, challenge/approval, commit data, timestamps.
5. **Audit subsequent privileges and actions:** API tokens, OAuth grants, repeated operations, or related transactions.
6. **Preserve minimal evidence** for investigation without placing OTPs, seeds, or tokens into tickets.
7. **Notify the user over a trusted channel** and run approved dispute/recovery procedures.
8. **Fix root cause:** TOCTOU, accepting wrong-session approvals, vague UI, missing server-side checks, or weak fallbacks.

**Never promise every transaction can be reversed.** Reversibility depends on action type, processing state, and business rules.

## 22. Self-Assessment Exercises

**Exercise 1.** Someone logs in with password + TOTP. Why does that not automatically prove they agree to transfer funds to a new recipient?

**Exercise 2.** Compare authentication, authorization, and transaction confirmation when an admin grants privileges to another account.

**Exercise 3.** List the core fields to confirm before transferring **2,500,000 VND**. Which fields must trigger re-confirmation if altered?

**Exercise 4.** A transaction changes recipient after user verification. Analyze the TOCTOU risk and how to use transaction versions or digests.

**Exercise 5.** The server stores only **mfa_passed = true** in the session. State why this design can be inadequate for transaction confirmation.

**Exercise 6.** An OTP is valid only for pending ID A, yet a user is tricked into entering it. What did pending ID binding solve, and what did it fail to solve?

**Exercise 7.** A valid WebAuthn assertion has the right signature, challenge, origin, and RP ID. Does it automatically prove the user saw the monetary amount? Why or why not?

**Exercise 8.** A transfer executes yet the connection drops before the client gets the response. Describe a mechanism preventing double execution on retry.

**Exercise 9.** An employee has strong MFA yet lacks permission to approve over-limit transactions. How should the system handle it?

**Exercise 10.** Propose a test matrix covering: exact content, wrong recipient, wrong amount, expired approval, wrong session, replay, race condition, and revoked permission.

### Suggested Core Conclusions

- **Login MFA** verifies identity/credential for a session; **transaction confirmation** verifies intent for specific content.
- **Step-up** raises assurance yet **does not automatically bind transaction data**.
- **WebAuthn** resists phishing for service/origin, yet standard assertions **do not automatically sign human-read transaction content**.
- **Confirmation proof** must bind to exact account, pending ID, content/version, expiration, and execute once.
- **Authorization** must always be rechecked right before execution, never inferred from MFA success.

## 23. Design and Acceptance Checklist

- [ ] Policy clearly separates **login, authorization, step-up, and transaction confirmation**.
- [ ] Sensitive actions are identified by **server-side policy**, never client-supplied labels.
- [ ] Core transaction content is **canonicalized and stored as a snapshot/version** server-side.
- [ ] Users see the exact **action type, target, amount/privileges, and consequences**.
- [ ] Confirmations carry explicit **transaction/pending ID, expiration, and state**.
- [ ] Confirmation proof binds to the exact **account, session, method, and content**.
- [ ] Content changes after confirmation **mandate re-confirmation**.
- [ ] Never rely solely on a generic **mfa_passed** flag to execute arbitrary actions.
- [ ] WebAuthn is accurately understood as **service-bound authentication**, not automatically a transaction-signing protocol.
- [ ] OTP and push are not marketed as **absolute phishing resistance**.
- [ ] Display channels are assessed for trustworthiness; high risk may require trusted display/independent approval.
- [ ] Server rechecks **authorization, limits, and resource state** before commit.
- [ ] Protects against replay, double-submit, and race conditions; provides idempotency for retries.
- [ ] Revoked sessions or revoked credentials cannot keep approving pending actions.
- [ ] Enrollment, fallback, and recovery create no bypasses weaker than confirmation requirements.
- [ ] Audits distinguish **login evidence** from **specific action approval evidence**.
- [ ] Keep OTPs, passwords, seeds, private keys, and tokens out of logs.
- [ ] UI provides cancellation, suspicious-action reporting, and accessibility support.
- [ ] Tested **API, UI, network failures, data tampering, wrong sessions, expiration, and cancellation**.
- [ ] Incident response includes reviewing transactions, sessions, authenticators, and granted privileges.

## 24. Summary

**Successful login answers "who authenticated?"; transaction confirmation answers "did an authorized person agree to this exact action?".** These are related assurances that do not replace each other.

A secure transaction flow requires:

- Authenticating identity and checking **authorization**.
- Displaying **core transaction content** to the user.
- Requiring **step-up or confirmation methods matching** risk level.
- **Binding evidence** to the exact pending transaction, account, session, and immutable data.
- Rechecking conditions and **executing exactly once**.
- Logging audits, notifying, and maintaining fraud-response workflows.

**Most important takeaway:** *A valid WebAuthn signature, correct OTP, or approved push notification does not automatically prove the user reviewed and agreed to the exact recipient, amount, or privilege scope. Consent must be engineered as contextual, scoped, action-bound evidence.*

### Guidance References

- **NIST Digital Identity Guidelines, SP 800-63B:** authentication methods, reauthentication, assurance, and session management.
- **OWASP Authentication Cheat Sheet:** reauthentication for sensitive operations and session protection.
- **OWASP Multifactor Authentication Cheat Sheet:** MFA, push/OTP, bypass risks, and recovery.
- **W3C WebAuthn / FIDO Alliance:** challenge signatures, origin/RP ID, user verification, and limits of login assertions.
- **Applicable domain transaction standards or regulations:** specific mandates for strong authentication, dynamic content linking, audit trails, and dispute handling.

When building real systems, verify against **current standard versions, legal requirements, and your organization's threat model**. Examples in this lesson are educational models, not mandatory configurations for every service.
