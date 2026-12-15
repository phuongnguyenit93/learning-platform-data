# Binding Challenges to Authenticator, Account, Session, Purpose, and Transaction

A user just authenticated with a passkey to **view their profile**. Seconds later, the system accepts that same result to **add a new security key** or **transfer money**. Even though the initial authentication signature was completely valid, reusing it for a different purpose is a serious flaw: the system verified the *authentication proof* but failed to verify the *context for which the proof was issued*.

In a secure authentication flow, a **challenge** must be bound to the **authenticator, account, session/request, purpose, and—when approving sensitive operations—the specific transaction**. The **verifier** must verify all of those bindings before recording successful authentication or permitting the action.

This lesson belongs to the **Secure Authentication Flow Design** chapter of general **multi-factor authentication (MFA)** security knowledge. The principles are independent of programming language, framework, UI, or identity provider.

> **Key message:** A valid cryptographic proof is not automatically valid for **everyone, every session, every purpose, and every transaction**. The system must confirm **right proof, right context, right time, and not yet used**.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **challenge/nonce**, **credential**, **login session**, **authentication purpose**, and **transaction to approve**.
- Explain why a challenge must be random, finite-lived, and protected against reuse.
- Identify the verifier-side data needed to bind a challenge to **account, authenticator, session, action, transaction**.
- Understand how WebAuthn checks **challenge, credential, signature, RP ID, origin, UP/UV**.
- Recognize limitations of TOTP/HOTP, SMS OTP, and push regarding **cryptographic transaction binding**.
- Design **step-up authentication** separately from approving transaction content.
- Detect **cross-account, cross-session, cross-purpose, replay, race condition**, and **time-of-check/time-of-use (TOCTOU)** flaws.
- Build workflows for cancellation, expiration, revocation, and changing transaction data without retaining stale approvals.
- Construct a test matrix with acceptance criteria to evaluate an authorized authentication flow.

## 2. Five Objects to Distinguish

| Object | Definition | Example |
| --- | --- | --- |
| **Challenge/nonce** | Fresh, unpredictable value proving the response belongs to one authentication attempt | A random string issued by the verifier for WebAuthn |
| **Authenticator/credential** | Means or secret/key permitted to produce proof | Passkey, FIDO2 key, TOTP app, linked push device |
| **Account/subject** | Identity to which the authentication result is credited | A stable internal account ID |
| **Session/request** | Specific context waiting to complete authentication | A web session logging in or a step-up request |
| **Purpose and transaction** | Why authentication is needed and which data/actions are allowed | Login, add passkey, change email, approve transfer to recipient X |

A **challenge** is not a password, not a session cookie, and must not be used as an access-granting token. It is an **input to a verification ceremony**.

**Account** and **session** also differ: the same person can open multiple tabs, browsers, or devices simultaneously. A valid response for session A must not automatically complete a pending request on session B.

## 3. What Does "Binding a Challenge" Mean?

Two layers must be separated:

**Layer 1 – Cryptographic protocol binding.** A protocol like WebAuthn binds the response to a specific challenge and RP/origin context. The verifier must verify that proof using the registered key.

**Layer 2 – Business-context binding at the verifier.** The server knows which account owns the challenge, which credentials are accepted, which session initiated it, what purpose it serves, and—when needed—which transaction is pending. The server rejects applying a valid result to another context.

Having Layer 1 without Layer 2 can still fail. For instance, a valid WebAuthn signature for a challenge can be misattributed to another account if the system relies only on a client-supplied account field.

Conversely, merely storing `account_id` and `purpose` in the browser and trusting them is insufficient. **Decisive bindings must be managed or integrity-protected on the verifier side**, never trusting client-editable values as the source of truth.

### Conceptual Diagram

```mermaid
flowchart LR
    U["Operation request"] --> V["Verifier creates challenge"]
    V --> B["Pending record:<br/>account, credential, session,<br/>purpose, transaction, expiry"]
    V --> A["Authenticator"]
    A --> R["Proof / response"]
    R --> C{"Verify cryptography<br/>and all bindings"}
    B --> C
    C -->|"Pass"| S["Consume challenge<br/>and grant scoped access"]
    C -->|"Invalid / expired"| X["Deny + log event"]
```

## 4. Creating Challenges Properly: Fresh, Unpredictable, Bounded

For **random challenges** in cryptographic protocols:

1. Generate from a trustworthy **cryptographic random number generator (CSPRNG)**.
2. Use **sufficient entropy**, e.g., 128 bits or more for application-generated random challenges per policy and protocol specs.
3. Generate a **fresh challenge for each independent request**; never use one static value per account.
4. Set a **short, explicit lifetime**, choosing duration by usability and risk rather than one invariant constant across all mechanisms.
5. Bind to the pending record and **consume or invalidate upon completion**.
6. Cancel whenever the account, session, policy, or related transaction content becomes invalid.

**Base64url, hex strings, or QR codes are merely encodings.** They do not create entropy. Values derived from timestamps, sequential request counters, or user emails still look complex when encoded yet remain predictable.

### Distinguishing Lifetimes

- **Challenge lifetime:** how long a challenge may receive a response.
- **Login session lifetime:** how long an authenticated user keeps access.
- **MFA/step-up freshness:** how long an authentication result remains acceptable for a defined operation class.
- **Pending approval transaction lifetime:** how long transaction content remains executable once confirmed.

These are **four distinct policies**. Challenge expiration does not mean the active login session must expire; a valid login session likewise does not guarantee step-up freshness for the current transaction.

## 5. Verifier-Side Challenge Record

A conceptual data model:

```yaml
challenge_id: "req-example-123"
challenge_digest: "sha256-of-opaque-random-challenge"
account_id: "account-42"
session_binding: "opaque-session-reference"
purpose: "ADD_AUTHENTICATOR"
allowed_authenticator_ids:
  - "credential-17"
transaction_id: null
transaction_version: null
transaction_digest: null
required_assurance: "phishing-resistant-with-uv"
created_at: "2030-02-18T08:00:00Z"
expires_at: "2030-02-18T08:03:00Z"
status: "PENDING"
attempt_count: 0
```

**This is an illustrative schema, not a configuration or standard format.** `challenge_digest` merely represents an appropriate storage/lookup pattern; a WebAuthn implementation may store the raw challenge protected in the session store or store a hash for matching. `session_binding` is a safe server-side reference, **not a session token to print into logs**.

| Field | What Flaw Does Binding Prevent? |
| --- | --- |
| `challenge_id` / challenge value | Identifies exact request and blocks stale proofs |
| `account_id` | Prevents authenticating wrong user or cross-account proof transfer |
| `allowed_authenticator_ids` | Accepts only credentials bound and active for that account |
| `session_binding` | Blocks submitting responses from another tab/device/session |
| `purpose` | Prevents using login auth for privilege/MFA changes |
| `transaction_id/version/digest` | Binds approval to immutable transaction content |
| `required_assurance` | Prevents downgrading MFA, UV, or phishing resistance mid-flow |
| `expires_at` | Limits validity of captured responses |
| `status/attempt_count` | Prevents replay, enforces attempt limits, handles concurrency |

**Store values securely and restrict access.** Never put full sessions, private keys, OTPs, seeds, or sensitive transaction data into logs merely for debugging convenience.

## 6. Binding to the Authenticator: Right Credential, Right State

**A valid signature is insufficient if signed by the wrong key.** The verifier must know which account owns the accepted credential, whether it was validly enrolled, and whether it remains active.

For example, with passkeys:

- Credential ID is only a lookup key; verify the **public key and account association**.
- Revoked/suspended authenticators **must not continue authenticating** even if still capable of signing.
- When **User Verification (UV)** is required, verify UV in the validated evidence.
- If policy mandates **organization-managed/device-bound keys**, verify appropriate additional evidence and attributes; never infer from device name.
- When multiple credentials are valid, the verifier can allow a **credential set** rather than one ID, recording and checking the allowed set **per account and policy**.

### The "Mid-Flow Method Switch" Trap

Suppose a transaction demands a passkey with UV, yet the client switches to SMS OTP. If the verifier accepts the SMS result just because it belongs to the same account, that is a **downgrade**. Assurance policy is a server-side decision attached to the pending request; the client may choose only among permitted methods.

**Multiple devices do not equal multiple factors** if they share the same proof type or copied secrets. Real MFA conditions must be checked per policy.

## 7. Binding to the Account: Avoiding Misattributed Identity

A challenge may be initiated when the user enters an email address, yet **a display email is not necessarily a stable internal identifier**.

Good design should:

- Establish the account reference from a **server-resolved identifier**, not solely a client-submitted username field at the final step.
- Bind the challenge to the exact account; reject client-initiated account swaps after challenge issuance.
- For identifierless login (discoverable passkeys), resolve credential → account from trusted records and verify fully, matching against expected context if present.
- Check locked, deleted, status-changed, or de-privileged accounts **before issuing a session**.
- Never pair user A's ID with proof from B's credential to mint A's session.

**Bug example:** browser submits `account_id=A` with a valid WebAuthn assertion from credential B; the system verifies B's signature and creates a session for A. This is a critical **cross-account binding** flaw.

**Right outcome:** issue a session only for the account verified by the credential and exact workflow, or reject on mismatch.

## 8. Binding to the Session: Two Tabs Are Not One Request

One account can simultaneously have:

- Tab A logging in with a passkey.
- Tab B changing a recovery email.
- Phone C confirming a different transaction.

If one challenge or one "MFA passed" state is shared unconditionally, proof from A can inadvertently complete B or C.

### Design Rules

1. Each authentication/step-up attempt gets its **own request ID** correlated to its own challenge.
2. Bind requests to the **pending session** or equivalent mechanism for pre-session login flows.
3. Upon completion, update **only that exact request**; never set a global `user_mfa_ok=true` flag usable across all actions.
4. When rotating session IDs **post-login** to stop session fixation, transfer pending context to the new session via trusted mechanisms rather than matching stale cookies.
5. On logout, session cancellation, suspected hijack, or critical security changes, invalidate related pending requests per policy.

**Note:** in cross-device flows, the authenticator resides on another device; **session binding links the verifier-side initiated request**, not requiring two devices to share the same cookie.

## 9. Binding to Purpose: Login Differs from Key Changes

Purposes that typically must be distinguished:

| Purpose | Action Permitted on Success | What Must Not Be Inferred |
| --- | --- | --- |
| `LOGIN` | Create login session at proven assurance level | Does not grant permission for arbitrary sensitive changes |
| `STEP_UP_PROFILE` | Reauthenticate before defined profile action | Not authority to alter MFA or approve transfers |
| `ADD_AUTHENTICATOR` | Continue binding a new factor | Must not skip verifying new enrollment/credential |
| `REMOVE_AUTHENTICATOR` | Evaluate factor revocation per policy | Never remove last factor or open weak recovery |
| `CHANGE_RECOVERY` | Change recovery channel under conditions | Never reuse for separate password reset |
| `AUTHORIZE_TRANSACTION` | Approve exact specific transaction | Does not approve future transactions |
| `ACCOUNT_RECOVERY` | Execute controlled recovery steps | Does not automatically grant full admin sessions |

These are **illustrative business labels**, not mandatory standard constants.

### The "Right MFA, Wrong Purpose" Bug

A user authenticates to **view data**. The system reuses that same result as proof for **changing a phone number**. Even with valid challenge and signature, shifting the purpose changes what was consented to.

**Principle:** when purpose changes, require a **new request/challenge or explicitly defined elevation mechanism** verified by the verifier; never rely on a client-modifiable `purpose` field.

## 10. Binding to Transaction: User Authentication Differs from Content Approval

**Authentication** proves the person performing a step controls an identity/credential.

**Transaction authorization** requires the user to **inspect and agree to a specific action**, such as transferring 20 million VND to recipient X, granting admin privileges to account Y, or deleting a dataset.

A successful WebAuthn login **does not automatically prove** the user read and approved the **amount, recipient, or privileges** of a subsequent transaction.

### Example Transaction Requiring Protection

Suppose a user initiates:

| Field | Illustrative Value |
| --- | --- |
| Type | Funds transfer |
| Source account | `SOURCE-001` |
| Recipient | `BENEFICIARY-778` |
| Amount | `20.000.000 VND` |
| Note | "Contract payment" |
| Transaction ID | `TX-2048` |

The user must confirm the **critical data** the server uses at execution. If an attacker swaps recipient to `BENEFICIARY-999` after authentication, old approval evidence must not validate the new content.

### Transaction Summaries Must Be Consistent

One design stores an **immutable snapshot** of critical transaction data, version, or digest over a deterministic representation:

```text
Transaction binding (conceptual)

transaction_id: TX-2048
transaction_version: 3
type: TRANSFER
source_id: SOURCE-001
beneficiary_id: BENEFICIARY-778
amount_minor_units: 20000000
currency: VND
policy_version: 7
digest: HASH(canonical_transaction_snapshot)
```

**Never bind only a bare transaction ID if the underlying record can mutate while the challenge stays valid.** Keep snapshots/versions/digests tied to the **exact final execution data**, covering every security-relevant field.

### Canonicalization Matters

Standardize representations prior to hashing or comparison:

- Amounts in **minor units** with explicit currency rules; never compare locale-formatted strings.
- Server-verified **true recipient identifiers**, not merely display names.
- Currency, source account, action type, roles/privileges, and transaction version.
- Handling of empty values, field ordering, Unicode, and arithmetic so two interpretations cannot exist.
- Material business changes must generate a **new version or challenge**.

A matching digest supports **data integrity** when computed and protected properly. It **does not itself prove the user saw or understood the content**.

## 11. Linking User Confirmation to Visible Content

A common attack: UI shows "Transfer 20M to A," while server or malware prepared "Transfer 200M to B."

To reduce risk:

1. Confirmation data must originate from a **trusted server-side transaction source**, not an arbitrary client payload.
2. Users see **critical fields**: target, amount, currency, privileges, or consequences.
3. Confirmation action must reference the **exact pending transaction**, with its own expiry and state.
4. If transaction changes after display or verification, **cancel approval and require repeating**.
5. For high risk, consider an **independent confirmation display/device or assured transaction-signing mechanism**, after verifying the device truly presents trustworthy data.

**WebAuthn limitation:** Standard WebAuthn binds signatures to challenge, RP ID/origin, and protocol data. Storing a **transaction digest** inside a server challenge record binds the **business workflow**, yet **does not turn a WebAuthn signature into a signature over transaction details safely displayed on the authenticator**. Proving "the user confirmed this exact content on a trusted device" requires suitable trusted display/ceremony mechanisms.

See [OWASP – Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html) on preventing content alteration and pre-execution checks.

## 12. WebAuthn: Bindings Built Into the Protocol

When authenticating with FIDO2/WebAuthn:

1. RP issues a **fresh challenge** and records pending context.
2. Browser/client asks the authenticator for a credential matching the **RP ID**.
3. Authenticator generates an **assertion** containing authenticator data and signature.
4. Verifier checks that the response **challenge** matches the original request.
5. Verifier checks **origin**, **RP ID hash**, and corresponding context constraints.
6. Verifier validates the **signature** with the stored public key for an account-owned credential.
7. Verifier checks **User Presence (UP)** and **User Verification (UV)** per policy, plus related metadata.
8. Verifier then checks **session, purpose, transaction** in the server record before deciding acceptance.

```mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant RP as Verifier / RP
    participant K as Passkey / Key
    U->>B: Start step-up for transaction T
    B->>RP: Request transaction authentication
    RP->>RP: Store challenge C + account + session + purpose + version(T)
    RP-->>B: Challenge C, RP ID, UV policy
    B->>K: Request WebAuthn signature
    K->>U: UP / PIN / biometric if needed
    K-->>B: Assertion containing signature
    B->>RP: Submit assertion and request context
    RP->>RP: Verify WebAuthn and record C
    RP->>RP: Match transaction version + permissions
    RP-->>B: Approve / reject exact operation T
```

### Do Not Over-Infer from UV

UV indicates the authenticator reported local user verification. It **does not prove the user agreed to displayed amounts or privileges**. Thus high-value transactions still need **content confirmation** controls alongside UV.

### Why Does WebAuthn Resist Phishing Effectively?

A fake site on a non-matching origin generally cannot obtain a valid signature for the real RP due to RP ID/origin binding. Yet this protection **does not prevent session hijacking, flawed enrollment, UI-manipulating malware, or weak recovery**.

Standard reference: [W3C WebAuthn Level 3](https://www.w3.org/TR/webauthn-3/).

## 13. TOTP/HOTP and SMS OTP Differ from WebAuthn Cryptographic Challenges

This is the most commonly misunderstood point of the lesson.

| Mechanism | Proof Generation Inputs | Inherent Transaction Binding? | What Verifier Must Do |
| --- | --- | --- | --- |
| **TOTP** | Shared secret and time step | **No**; code carries no account/session/purpose/transaction | Bind code entry to pending request, prevent replay, rate-limit |
| **HOTP** | Shared secret and counter | **No**; code depends on counter, signs no business data | Sync counter, prevent replay, rate-limit, bind flow |
| **SMS/email OTP** | Server-issued random code for a specific flow | Can be **server-bound** to request; code is not phishing-resistant | Bind code to account/session/purpose, protect channel, TTL, one-use, rate limit |
| **Push/OOB** | Request sent to registered authenticator | Design-dependent; can bind request/transaction | Verify device/channel, user intent, confirmation data, and request ID |
| **WebAuthn** | Private key signs data containing challenge/RP context | Cryptographically binds **challenge/RP**; transactions need extra app-layer binding | Verify signature plus server, transaction, and purpose bindings |

**You cannot make TOTP "sign a transaction" simply by sending `transaction_id` alongside the code in the request.** TOTP derives from seed and time; it does not depend on transaction ID. Binding account/session/purpose in **verifier state** curbs cross-flow misuse, but does not confer WebAuthn's cryptographic or anti-phishing properties.

### Per-Request OTPs Still Need Anti-Guessing Controls

If the verifier sends dedicated codes via SMS or OOB, codes can be stored with `challenge_id`, `account_id`, `session_binding`, `purpose`, and TTL. Still, short codes remain guessable/phishable without **attempt limits and channel protections**.

**Email OTP must not by default be treated as an OOB authenticator meeting NIST SP 800-63B-4.** Using email for address verification or recovery must be evaluated separately per purpose.

## 14. Push Approval and "Confirming the Wrong Transaction"

Suppose an employee starts logging in on a laptop and gets a push on their phone:

- **Weak flow:** screen only says "Login request, approve?"; the user could approve an attacker's request.
- **Better flow:** registered authenticator gets a distinct request, UI shows context with an appropriate user action; verifier binds result to the pending request ID.
- **For sensitive transactions:** confirmation app must show **trustworthy transaction content**, not just account name or approximate location.

### Principles to Prevent Abuse

- Never treat any **"Approve"** response from the same device as approving **all pending requests**.
- Give each push a **unique identifier** completing only that exact request.
- Reject stale responses, post-cancellation responses, or responses from revoked authenticators.
- Counter **MFA fatigue**: limit sends, offer Deny/Report controls.
- For NIST OOB, evaluate **secret transfer between the two channels** per applicable rules; merely showing matching numbers and tapping "Yes" does not automatically suffice.
- Train users to confirm only operations **they initiated** with matching details.

**Number matching reduces accidental taps**, yet does not turn push into phishing-resistant MFA or strong transaction-content signing.

## 15. Step-Up Flows: When May MFA Results Be Reused?

Successful login does not force MFA on **every click**. Systems can define **authentication freshness** and assurance policies per action.

Still, clarify:

- Which **account/session** owns an MFA result?
- What assurance level was proven (e.g., UV or phishing-resistant)?
- **When** was it performed, and is it fresh enough for this action?
- Was it issued for a **permitted reuse purpose**?
- Is the current action routine access, changing factors, or approving a **specific transaction**?

**Two distinct models:**

1. **Session-scoped step-up:** after MFA, the session is elevated for a policy-defined duration/conditions. Applies only to a permitted action set.
2. **Transaction-scoped approval:** evidence is valid for **one specific transaction**, never reusable for the next transaction.

Where business policy demands transaction content confirmation, **never replace it with a "recent MFA in last 5 minutes" flag** lacking transaction binding.

## 16. State Machine for an Authentication/Transaction Request

A secure model needs explicit states:

```text
CREATED
   |
   | Generate challenge / snapshot / policy
   v
PENDING
   |    \
   |     \--- expired / user cancels / state changed --> INVALIDATED
   |
   | Valid proof, all bindings checked
   v
VERIFIED
   |
   | Final check of transaction snapshot + authorization
   v
AUTHORIZED
   |
   | Execute exactly once
   v
EXECUTED

Any invalid state --> REJECTED / EXPIRED
```

**`VERIFIED` is not `EXECUTED`.** Identity authentication is one step; execution permissions and transaction content must be verified separately **right before execution**.

### When Must Challenges Be Canceled?

- User cancels the request.
- Session/account is locked, logged out, or revoked.
- Required authenticator is removed or changes state.
- Purpose, assurance level, or transaction changes.
- Transaction expires, is edited, or executes elsewhere.
- Verifier detects excessive failed attempts, replay signals, or policy violations.

State must live in an **authoritative source**, not solely in a UI variable.

## 17. Preventing Replay and Concurrency Races

A verified challenge **must never complete two requests** simply because two requests arrive together.

### Race Condition Example

Two requests nearly simultaneously submit one WebAuthn assertion or the same OTP:

1. Request A reads `PENDING`.
2. Request B also reads `PENDING`.
3. Both validate input.
4. Both mark "success" and two transactions execute.

**Fix:** transitioning **pending → consumed/authorized** must be **atomic** at the decision point. Use suitable state-store concurrency control (transactions, compare-and-swap, optimistic concurrency, or equivalent), and ensure business execution is **idempotent** or protected against duplicate runs.

**Never use "sufficiently random challenge" in place of consumed-state checks.** Unpredictable values can still be captured and replayed.

### If the Network Times Out After Execution

A dropped HTTP response can make the client retry. The system must distinguish:

- **Duplicate execution request:** do not run the action a second time.
- **Status query for prior result:** may return state from the completed transaction per policy.
- **Content-modified request:** must reject or require authenticating a new transaction.

This is why approvals should bind to **transaction ID and immutable version**, not merely an OTP code.

## 18. TOCTOU: Transaction Altered After Verification

**Time of Check to Time of Use (TOCTOU)** is the gap between checking conditions and executing the action.

**Example:**

1. User reviews and approves transferring funds to account A.
2. System marks "MFA authenticated."
3. Draft recipient data mutates to B.
4. System executes the transaction, checking only that the MFA flag remains set.

**Outcome:** the right person may have authenticated, yet **never approved transaction B**.

### Controls

- Lock an **immutable transaction snapshot** or integrity-protected version when requesting approval.
- If critical data changes, **invalidate approval** and issue a new challenge.
- Right at the execution gate, verify the transaction remains the approved version.
- Ensure permissions, balance, limits, account status, and business conditions still hold.
- Control concurrency so no interleaved operation breaks preconditions.
- Audit **verified version** and **executed version** without storing auth secrets.

OWASP emphasizes protecting transaction data against modification, preventing step-skipping, and checking authorization at execution time. See [Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html).

## 19. Avoiding Confused Deputy and Cross-Service Context Shifting

An app relying on an Identity Provider (**IdP**) receives logged-in user info, yet **must never infer that a valid assertion for service A authorizes arbitrary actions on service B**.

In SSO, verify:

- **Issuer and audience:** whom was the token/assertion issued for?
- **Account/subject mapping:** which internal account corresponds to the IdP identity?
- **Authentication context:** were the required method/assurance level satisfied?
- **Auth time:** is authentication fresh enough for the sensitive step?
- **Request correlation:** does the response match the login/step-up request the app initiated?
- **Authorization:** does the user have permission inside the app?
- **Transaction binding:** does IdP auth prove approval of a **specific transaction**, or only a session?

OpenID Connect/OAuth parameters like `state`, `nonce`, and `PKCE` have specific purposes (correlating authorization flows, preventing replay/mix-up, protecting authorization codes). **Never confuse them with WebAuthn challenges or transaction-approval proofs.** The server must still validate business context.

## 20. Practical Flow: Adding a New Passkey While Logged In

**Goal:** prevent someone holding a stale session from adding a new credential without proving strong account control.

### Step 1 – Request

User selects "Add passkey." Verifier creates a request with:

- Account ID from verified session.
- Purpose = `ADD_AUTHENTICATOR`.
- Session/request binding.
- Required step-up policy.
- Expiry and `PENDING` status.

### Step 2 – Reauthentication

User authenticates with an eligible factor/flow. Verifier disallows an old `LOGIN` result from completing `ADD_AUTHENTICATOR` if policy requires fresh step-up.

### Step 3 – Registering New Credential

Verifier issues a **separate WebAuthn registration challenge**; checks response challenge, RP/origin, UV per policy, credential, and account linkage.

**Step-up challenge and registration challenge are two distinct ceremonies**: the first proves requester authority, the second proves the new credential was properly created/enrolled. Never use an "MFA passed" flag to skip validating registration responses.

### Step 4 – Activation and Notification

New credential links to the exact account, event is logged, user is notified via a **channel trusted prior to the change**, with a revocation path if uninitiated.

### Test Point

Someone holding a weak-session cookie without step-up capability **cannot** add a new credential. A registration response from another account or stale challenge **must be rejected**.

## 21. Practical Flow: Approving a Funds Transfer

**Assumption:** a transfer is high risk and requires content confirmation.

1. User enters amount, currency, source account, and recipient.
2. Verifier checks basic permissions, creates a **transaction draft with ID/version**.
3. Service displays trustworthy info for user review.
4. Verifier creates an auth/approval request bound to **account, session, purpose = AUTHORIZE_TRANSACTION, transaction ID/version/digest**.
5. User completes the policy-permitted authentication mechanism.
6. Verifier checks proof, anti-replay, and matches exact pending request.
7. Verifier verifies **current transaction content is unchanged** vs. approved snapshot.
8. Authorization, limits, and business preconditions are checked **at execution time**.
9. Transaction executes **only once**.
10. Logs record transaction ID, version, auth type, outcome, and timestamps; no OTPs/seeds/private keys logged.

### What If the Recipient Changes?

**Cancel approval state and create a new request.** Never assume same account and same session keeps old approval valid.

### What If Proving the User Approved Exact Data Is Required?

Use a **sufficiently trustworthy content confirmation mechanism** in the design; normal WebAuthn assertions bind challenges to the RP, not signing detailed user-read transaction text on the authenticator by default. A malware-controlled screen can still show data different from server records.

## 22. Common Design Flaws and Consequences

| Design Flaw | Scenario Leading to Bug | Consequence |
| --- | --- | --- |
| Static challenge across sessions | Convenience to reduce state | Easy replay and loss of freshness |
| Missing account binding | Credential B response sent with ID A | Cross-account authentication |
| Trusting client-sent account/credential | Client swaps ID before verify | Authenticating wrong identity |
| Missing session/request binding | Two tabs have concurrent requests | Cross-session approval |
| Global `mfa_ok` flag only | Logged in, then able to alter MFA | Cross-purpose authorization |
| Not storing required assurance | Client switches from FIDO to SMS | Method downgrade |
| Checking signature only | Skipping challenge/origin/RP ID checks | Accepting out-of-context assertions |
| Accepting response after credential deleted | Skipping live state checks | Revocation ineffective |
| Non-atomic anti-replay | Two concurrent requests use same code | Duplicate approval/execution |
| Transaction mutated post-approval | Mutable snapshot | TOCTOU, approving wrong content |
| Binding `transaction_id` alone | Record under ID mutated | Approval applied to wrong data |
| Treating UV as transaction consent | Requiring touch/PIN only | Does not prove content consent |
| Shared OTP across purposes | Current TOTP entered on multiple forms | No transaction-specific cryptographic binding |
| Relying on IdP auth, skipping authorization | Treating token as blanket authority | App privilege abuse |
| Logging OTPs and tokens for "debugging" | Sensitive secrets enter logs | Factor/session compromise |

## 23. Positive and Negative Tests per Binding Dimension

These cases use only **authorized test accounts, devices, and environments**. Never try capturing others' authentication proofs.

| Test Case | Expectation |
| --- | --- |
| Fresh challenge, right credential, right account/session/purpose | Accepted **if all other policies pass** |
| Expired challenge | Rejected |
| Already-used old challenge | Rejected |
| Two requests submit same proof concurrently | Only one consumption succeeds per policy |
| Credential from account B, request from A | Rejected |
| Client swaps account ID after receiving challenge | Rejected |
| Response from session/tab A sent to session/tab B | Rejected |
| `LOGIN` challenge submitted to complete `ADD_AUTHENTICATOR` | Rejected |
| Stale step-up challenge reused after logout/session revoke | Rejected |
| Verifier requires UV, assertion has UV=0 | Rejected |
| Valid signature yet RP ID/origin mismatch | Rejected |
| Credential revoked while request pending | Rejected |
| Policy requires phishing-resistant, client switches to SMS | Rejected or handled via explicit approved exception |
| Valid TOTP submitted outside pending context | Does not mark arbitrary transaction approved |
| Push for request A used to approve request B | Rejected |
| Recipient/amount altered after challenge issued | Cancel approval and issue new request |
| Same transaction ID yet different version | Rejected |
| Resend execute request after network timeout | No duplicate execution |
| Policy/assurance constraints change mid-flight | Re-evaluate or cancel old request |
| Delete last authenticator when policy forbids | Blocked even after successful reauthentication |
| MFA change alert fails delivery to old channel | Flag error and handle per lifecycle policy |

**Any "rejected" outcome must carry a safe reason and minimal log**, without leaking secrets or aiding mass account enumeration.

## 24. Audit and Privacy Protection

Record what is needed for investigation and reconciliation:

- Account ID, internal credential ID (or appropriate reference), purpose.
- **Non-privileged** request/challenge ID and transaction ID/version.
- Created, expired, consumed, canceled timestamps and outcome.
- Required vs. verified assurance levels, e.g., UV required/met.
- Authenticator state changes, session events, and authorization outcomes.
- Cross-account/session/purpose/transaction failures, replays, and rejected requests.
- Actor and source of policy changes/exception approvals if any.

**Do not store** OTP secrets, PINs, recovery codes, private keys, session tokens, or raw assertions unless specially justified and protected. Random challenges are not passwords, yet logging verbatim challenges/requests can still raise correlation or reuse risks if other flows err.

For financial or sensitive transactions, logs can store **digests/IDs/versions** instead of full personal details; read access and retention must follow policy.

## 25. Self-Assessment Exercises

**Exercise A – Valid signature, wrong account**

User B's passkey signs B's challenge validly. Client also sends `account_id=A` and server creates A's session.

**Answer:** Broken account binding. Must resolve credential → account and verify exact context, never trusting an arbitrary client account ID.

**Exercise B – Two tabs logging in simultaneously**

Tabs A and B open the same account; a WebAuthn result in A completes B.

**Answer:** Missing request/session binding or overly broad MFA state. Require separate challenges and update only the exact request.

**Exercise C – TOTP used to approve a transaction**

User enters TOTP to view account. Website uses the same code to certify transfer approval.

**Answer:** TOTP contains no transaction content; purpose and transaction binding must be controlled at the verifier, never inferring content visibility/consent from that OTP.

**Exercise D – Amount altered post-verification**

Transaction verified for 2 million VND; client mutates payload to 20 million VND before execution.

**Answer:** Violates snapshot/transaction binding and TOCTOU. Cancel approval, check version/digest at execution gate, demand fresh approval.

**Exercise E – Random challenge yet used twice**

System generates 256-bit challenges without recording consumed state. Two requests replaying the same assertion both succeed.

**Answer:** High entropy does not replace **one-use/replay protection**. Need atomic state transition and duplicate-execution prevention.

**Exercise F – UV=1 on a phishing site**

User uses a passkey with UV on a site whose domain differs from the real RP.

**Answer:** WebAuthn-compliant clients/authenticators should not produce valid assertions for unauthorized RP IDs; verifier also checks origin, RP ID, and signature. UV=1 alone never bypasses RP checks.

**Exercise G – User just authenticated to log in**

Service stores account-wide `mfa_ok=true` for 24 hours and uses it to skip all step-up for email changes, adding keys, and transfers.

**Answer:** Freshness, assurance level, and purpose were wrongly collapsed. Design per-session/action policies, bind transactions where needed, never use global flags.

## 26. Secure Authentication Flow Design Checklist

- [ ] Every request gets a **fresh challenge** from a sufficiently strong random source when protocol requires.
- [ ] Challenges have **expiration**, explicit states, and **single-use consumption**.
- [ ] Verifier records bind **account, authenticator, session/request, purpose**.
- [ ] Sensitive transactions carry **transaction ID, version, and snapshot/digest** of critical data.
- [ ] Clients cannot swap account/purpose/policy after challenge issuance to alter privileges.
- [ ] Credentials are checked against the right account and non-revoked status.
- [ ] WebAuthn verifies challenge, signature, RP ID/origin, UP/UV per policy.
- [ ] Never treat UV or key touch as automatic proof of consent to **transaction content**.
- [ ] For OTP, distinguish verifier-side binding from cryptographic transaction binding.
- [ ] Assurance level selected/enforced on server, preventing downgrades to weak methods.
- [ ] Session/tab A's result cannot complete session/tab B's request.
- [ ] Never carry `LOGIN` results into `ADD_AUTHENTICATOR` or `AUTHORIZE_TRANSACTION` outside policy.
- [ ] When transaction data changes, prior challenge/approval is canceled.
- [ ] Transaction version and authorization checked **right before execution**.
- [ ] State transitions and anti-replay are **atomic** across multi-node systems.
- [ ] Transaction execution prevents duplicates on request retries.
- [ ] Session end/logout/authenticator revocation cancels related pending requests per policy.
- [ ] With SSO, verify assertions/tokens, audience, issuer, account mapping, auth time, and assurance level.
- [ ] Controls cover push fatigue, phishing, malicious endpoints, and weak recovery paths.
- [ ] Negative tests cover **cross-account, cross-session, cross-purpose, cross-transaction, replay, TOCTOU**.
- [ ] Audits include request IDs and outcomes without leaking OTPs, private keys, or session tokens.

## Takeaways

- **Challenges prove freshness**; account/session/purpose/transaction binding proves **evidence is used in the right context**.
- **A valid signature is not enough if the key belongs to the wrong account or the response arrives for the wrong request.**
- **WebAuthn cryptographically binds challenge and RP**, yet business transaction binding and user content visibility require dedicated design.
- **TOTP/HOTP do not sign transaction data**; verifiers can only govern code usage context through their own workflow state.
- **Login, step-up, and transaction approval are distinct purposes**; never reuse outcomes arbitrarily.
- **Transaction data changed → prior approval invalidated**; recheck right before execution.
- **Anti-replay requires single-use state and concurrency handling**, not merely random challenges.
- A secure system combines **authentication, authorization, session management, transaction protection, and authenticator lifecycle**.

### References

- [W3C – Web Authentication (WebAuthn) Level 3](https://www.w3.org/TR/webauthn-3/): challenge, RP ID, origin, assertion verification, UP/UV, and replay resistance.
- [NIST SP 800-63B-4 – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): freshness, authentication intent, session binding, authenticators, and assurance levels.
- [NIST – Authenticator Requirements](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): replay resistance, challenge/nonce, and authentication intent.
- [NIST – Session Management](https://pages.nist.gov/800-63-4/sp800-63b/session/): sessions, session secrets, reauthentication, and how assurance is inherited.
- [OWASP – Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html): content binding, anti-TOCTOU, pre-execution checks, and per-transaction uniqueness.
- [OWASP – Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): reauthentication, step-up, attempt limits, and policies.
- [OWASP – Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session fixation, token lifecycle, and session protection.
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): MFA selection, factor enrollment/changes, and recovery.

**Scope of use:** Data models, state names, and scenarios in this lesson are educational references for authorized design/evaluation. In real deployments, rely on current protocol standards and separately verify legal, transactional, trusted-device, and resiliency requirements.
