# Code Resend, Method Switching, and Concurrent Transaction Handling

> **Chapter:** Secure Authentication Flow Design  
> **Module:** `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION` — understanding the nature of Multi-Factor Authentication (MFA), factor categories, and assurance levels of authentication. This lesson covers **general information security**, independent of programming language, OS, or identity provider.

## 1. Scenario: One User, Three OTPs, and Two Browser Windows

A customer logs into a service using SMS MFA. The first code arrives slowly, so the customer clicks **Resend code** twice. Then they open a second tab, select **Use TOTP app instead of SMS**, and enter the code shown on their phone. Simultaneously, the system processes two verification requests on two different servers. In another tab, the customer prepares to change a payout account, which also requires supplemental authentication.

If the design consists only of "compare code → if right, let through," multiple bugs can emerge:

- Old codes stay valid even though the service said "new code sent."
- Clicking resend **clears the wrong-attempt counter**, enabling unlimited code guessing.
- A code from login request A completes request B.
- The same OTP gets **accepted concurrently** by two servers.
- Switching to a weaker method lowers the MFA requirement for a sensitive action.
- Supplemental authentication for transaction X authorizes transaction Y with different content.
- A "message sent successfully" event is mistaken for "user authenticated successfully."

These flaws mainly stem from **state management and trust boundaries**, not OTP code length.

**Core principle:** each authentication attempt needs **server-side context**, policy on permitted methods, failure budgets, expiration, consumed state, and an **atomic final decision**. SMS codes, TOTP codes, and WebAuthn responses are never arbitrarily interchangeable strings.

### Learning Outcomes

After this lesson, learners can:

1. Distinguish **authentication request**, **challenge**, **code**, **session**, **method**, **business operation**, and **successful authentication event**.
2. Choose a resend policy so users understand which code remains valid without increasing guessing risk.
3. Handle switching from SMS to TOTP, push apps, or passkeys **without creating MFA downgrade paths**.
4. Design anti-reuse across single or multiple sessions/tabs, even when multiple servers process concurrently.
5. Explain why TOTP lacks per-transaction codes and a manually entered OTP does not inherently bind transaction content.
6. Specify rules for TTL, rate limits, reauthentication, single completion, and event logging.
7. Write a test matrix for retries, resends, method switching, race conditions, parallel tabs, and high-value requests.
8. Select usability supports without letting "code delivery trouble" become "skip verification."

## 2. Conceptual Model: Do Not Collapse Everything Into One "OTP" Variable

An MFA verification process involves more than a six-digit code. Separate these objects:

| Object | Function | Example |
|---|---|---|
| **Account** | Subject owning linked authenticators | Customer A's account |
| **Authentication attempt / flow** | One attempt to log in or reauthenticate | `auth_attempt_id = A1` |
| **Challenge** | Specific challenge or request bound to a method | `challenge_id = C1`, SMS type |
| **Authenticator** | Linked means to produce evidence | TOTP app, PSTN number, FIDO2 key |
| **Response** | Data submitted by claimant proving control | OTP, push response, WebAuthn assertion |
| **Session** | Access state after successful authentication | Web session with expiration |
| **Business operation** | Action requiring authorization, possibly needing step-up | Change beneficiary of transaction X |
| **Authorization decision** | Decision permitting action per permissions/policy | "Account A is permitted to change beneficiary X" |

**Authentication** answers "is there sufficiently strong evidence that the logging-in party controls the account's authenticator?". **Authorization** answers "does that account have permission to perform the specific operation?". **Transaction authorization** further requires ensuring the user approved the **exact transaction content**, not merely that they recently authenticated.

### 2.1. Identifiers Must Not Be Used Interchangeably

- `account_id`: identifies account owner; used to aggregate attempt limits and detect abuse.
- `auth_attempt_id`: separates login attempts, even across two tabs in the same browser.
- `challenge_id`: separates distinct challenges within one login, e.g., SMS C1 then SMS C2.
- `authenticator_id`: identifies specific registered factor, needed for anti-replay and revocation.
- `session_id`: access state issued or elevated **after authentication**, not independent proof.
- `operation_id` plus version/content digest: identifies the pending business operation awaiting permission.

**Never use OTPs as transaction identifiers.** Two users can collide on a six-digit code; TOTP for one authenticator stays identical across an entire time step. Codes are short-lived secrets, not primary keys for business records.

### 2.2. Two Control Layers Must Coexist

~~~mermaid
flowchart LR
    U["User"] --> F["Authentication flow"]
    F --> C["Method-specific challenge"]
    C --> V["Verifier: proof, expiry, single-use"]
    V --> S["Auth succeeded at actual achieved AAL"]
    S --> P["Session policy and authorization"]
    P --> O["Specific operation, if any"]
    O --> T["Verify transaction approval on exact content"]
~~~

The first layer is **identity/authenticator-control authentication**. The second is **permissions and action integrity**. Changing a phone number may demand reauthentication and special checks even when the user already holds a valid web session.

## 3. Distinguishing Delivered OTPs vs. Self-Generated OTPs

| Criterion | Verifier-Sent Code via SMS/Voice/OOB App | App-Generated TOTP | Counter-Based HOTP |
|---|---|---|---|
| Code source | Verifier generates random code bound to request | Shared secret + time step | Shared secret + counter |
| What does "resend" mean? | May resend/replace code per policy | Cannot "resend code" from verifier in the same sense; user reads current code in authenticator | Can ask authenticator to generate next code |
| Needs delivery channel? | Yes | Not for code generation | Not for code generation |
| Can have per-challenge code? | **Yes** if designed to bind code to challenge | **Not by default**; same code within time step | Counter-based, not inherently transaction-bound |
| Anti-replay mechanism | By accepted code/challenge | By accepted code/time nonce of authenticator | By accepted code/counter |
| Concurrency challenge | Multiple codes sent and arriving out of order | Two flows use the **same current TOTP** | Syncing counter across generate/check |
| Phishing-resistant when typed manually? | No | No | No |

**Never implement a "Resend TOTP" button by generating a server-side random code and calling it TOTP.** If a user loses access to their TOTP generator, they need another linked fallback method or a proper recovery flow, not "send new TOTP via email."

With push apps, states may be **awaiting approval**, **denied**, or **expired**; challenges need similar management, though the proof and checks are not manually typed short codes.

## 4. States of an MFA Flow

Watching only UI state "waiting for code" cannot manage multiple requests. The server must own an explicit **state machine**.

~~~mermaid
stateDiagram-v2
    [*] --> MFA_REQUIRED: Request eligible
    MFA_REQUIRED --> CHALLENGE_ACTIVE: Valid method selected
    CHALLENGE_ACTIVE --> CHALLENGE_ACTIVE: Wrong retry within budget
    CHALLENGE_ACTIVE --> CHALLENGE_ACTIVE: Controlled resend
    CHALLENGE_ACTIVE --> METHOD_SWITCH: Permitted method change
    METHOD_SWITCH --> CHALLENGE_ACTIVE: Invalidate old challenge; create new challenge
    CHALLENGE_ACTIVE --> VERIFIED: Valid, unused proof
    CHALLENGE_ACTIVE --> EXPIRED: Past deadline
    CHALLENGE_ACTIVE --> CANCELLED: User cancels / flow replaced
    CHALLENGE_ACTIVE --> LOCKED: Attempt limit exceeded
    VERIFIED --> COMPLETED: Issue result/session once
    EXPIRED --> [*]
    CANCELLED --> [*]
    LOCKED --> [*]
    COMPLETED --> [*]
~~~

This is an **illustrative model**, not mandatory syntax. Implementations may track separate states for **flow** and **challenge** instead of one combined state; that is often clearer when supporting multiple challenges.

### 4.1. Key Invariants

1. **A flow never completes without policy-compliant MFA evidence.**
2. **Expired, canceled, replaced, or consumed challenges never resurrect** simply because a message arrived late.
3. **Resending or switching methods never clears total failed attempts** per authentication policy.
4. **A response is accepted only in its authorized context**: account, authenticator, flow/challenge, and purpose.
5. **Each flow completes at most once**; retrying the same request must not spawn extra sessions/privileges/business effects.
6. **Passing MFA does not create authorization** for ungranted transactions or roles.
7. **Network errors, timeouts, or missing callbacks** are never interpreted as authentication success.
8. **Switching methods never lowers AAL/phishing-resistance requirements** set by the initial action.

### 4.2. A Challenge Record at Design Level

~~~text
AuthenticationFlow:
  flow_id; account_id; purpose; required_assurance
  created_at; expires_at; state; risk_context
  bound_session_or_client_context
  linked_operation_id_and_version (if applicable)

Challenge:
  challenge_id; flow_id; authenticator_id; method
  created_at; expires_at; state; generation
  delivery_status (if any, not auth status)
  single_use_accepted_at
  response_verification_metadata (never raw OTP)

Budgets:
  failed_verify_count_per_account/authenticator
  resend_count_per_flow/account
  active_flow_count
  risk_throttle_until
~~~

This is a **conceptual data model**, not a requirement to pack every field into a single table. Random identifiers must be unpredictable, tokens/challenges protected, and logs limited to necessary metadata under access control.

## 5. The "Resend Code" Button: UX Benefits and Security Risks

Messages can be delayed or lost. Resend helps users, yet without limits it can create **unlimited valid codes**, drive up costs, and aid guessing.

### 5.1. Two Common Resend Policies

**Option A — Resend the same still-valid code.**

- Can reduce confusion when delivery lags.
- Keeps secret unchanged yet **may** leave multiple copies across channels/logs.
- Requires send-frequency caps and never extending expiration endlessly.
- Previously verified codes **must not** be resent for further use.

**Option B — Issue a new code and invalidate the old one.**

- Limits acceptance to the single latest code per flow when done right.
- Late-arriving old messages stop working, so UI must explain this.
- Must guarantee atomic "invalidate C1 → activate C2" updates so two codes are not unexpectedly valid together.
- Creating a new code **never resets the failure counter**.

There is no universal mandate for A vs. B. What is mandatory for OOB under **NIST SP 800-63B-4** is **single-use acceptance, authentication window at most 10 minutes, and generating a new code never resets failed attempt counters**. Allowing multiple simultaneously valid codes requires careful risk evaluation because guessing probability and complexity increase.

### 5.2. Choose a Policy Explainable to Users

Example of Option B:

~~~mermaid
sequenceDiagram
    participant U as User
    participant R as Auth Service
    participant D as SMS Provider
    U->>R: Start SMS MFA
    R->>R: Create C1, code M1, and expiry
    R->>D: Send M1
    U->>R: Click Resend code
    R->>R: Check cooldown + send budget
    R->>R: Invalidate C1, create C2/M2
    R->>D: Send M2
    D-->>U: M1 arrives late, then M2
    U->>R: Enter M1
    R-->>U: Reject old code (without leaking sensitive details)
    U->>R: Enter M2
    R->>R: Check C2, expiry, failures, single-use
    R-->>U: Complete if proof valid
~~~

**Already-sent SMS messages cannot be "recalled from the telecom network."** Invalidation here means the verifier **rejects the old code**, not deleting an already-delivered SMS.

### 5.3. Cooldown, Resend Limit, and Lifetime Differ

| Parameter | What Does It Limit? | If Misconfigured |
|---|---|---|
| **Cooldown** | Minimum interval between sends | Flooded messages; user harassment |
| **Resend count** | Total sends per flow/account/time window | SMS bombing, cost spikes, or quota exhaustion |
| **Verify attempt budget** | Wrong code entry attempts | Brute force, especially on short codes |
| **Challenge expiry** | Duration code may be accepted | Stale codes stay valid too long |
| **Flow expiry** | Total time login attempt may continue | User leaves screen open for hours then authenticates |
| **Account-level throttling** | Abuse across tabs, devices, IPs, and challenges | Attackers request new codes to reset guesses |

**Never use cooldown as the sole anti-brute-force control.** Limiting *sending* codes and limiting *verifying* codes are two distinct defense layers.

### 5.4. Duplicate Requests from Dropped Connections Must Be Idempotent

Suppose a user clicks resend, the browser disconnects before receiving the response, and automatically retries. If the server generates two codes M2/M3 for **the same intent**, the user gets two SMS messages and does not know which is valid.

Design should apply an **idempotency key** for equivalent requests in context, paired with cooldown and state version. Two requests representing the same intent yield **one issuance decision**. If a genuinely new resend is requested later, the system processes it within limits.

An idempotency key is **not** authentication proof; it only ensures safe retry handling, must bind server-side to account/flow, and needs a short lifetime.

## 6. What Does NIST Require for OTPs and Out-of-Band Authentication?

NIST SP 800-63B-4 (final July 2025) distinguishes **authenticator-generated OTPs** from **verifier-sent random codes over out-of-band channels**.

### 6.1. OOB Codes via SMS/Voice/App

For OOB authentication under applicable rules:

- Verifier-generated random codes must have at least **six decimal digits or equivalent**, using an approved cryptographic random source.
- OOB authentication must complete within **no more than 10 minutes**.
- A code may be accepted **only once within its lifetime**.
- If the secret has fewer than **64 bits**, the verifier must rate-limit failed attempts per account.
- **Generating a new code must not reset recorded failed authentication attempts.**
- For push notifications, limit request count/frequency to curb abuse.
- PSTN (SMS/voice) is a **restricted** method; changing numbers must be handled like binding a new authenticator.

**10 minutes is NIST's upper bound for OOB, not a recommendation for every TOTP.** Systems may set shorter deadlines based on risk and delivery latency.

### 6.2. TOTP/HOTP Codes

- Verifier holds the secret and state needed to **compute/verify OTPs** generated at the authenticator.
- TOTP has a **validity window** defined by clock drift, entry time, and transmission.
- Each OTP is **accepted once while valid**, even across multiple sessions.
- Short codes under 64 bits need appropriate **failed-attempt limits**.
- Services must protect shared secrets; never log seeds/QRs/OTPs.
- There is no "resend TOTP code" action like server-sent codes. If a TOTP device is lost, use another registered authenticator or recovery.

These controls counter guessing and replay, **without turning OTP into phishing-resistant MFA**. Per NIST, manually entered OTP/OOB outputs are not cryptographically bound to the verifier/session like phishing-resistant protocols such as WebAuthn.

## 7. Switching Methods Within One Authentication Flow

Letting users switch **SMS → TOTP**, **push → passkey**, or **SMS → security key** is helpful, provided switching never weakens established policy.

### 7.1. Preconditions Before Offering an Alternative Method

1. Method was **previously validly linked to the account** or belongs to a separate verified enrollment/recovery flow.
2. Required verifier and infrastructure remain **operational and trusted**.
3. Method **satisfies the required AAL**, phishing-resistance rule, and action context.
4. Switching never replenishes brute-force budgets or alters target account.
5. Switch frequency is capped to deter abuse and avoid confusing UI.
6. Stale challenge states and late callbacks are handled consistently.

**Never auto-switch to email OTP or password-only** when a phone fails to receive a code. Email can verify contact info or support recovery, but NIST does not treat it as a login OOB factor; replacing authenticators needs a protected workflow.

### 7.2. Safe Method-Switching Pattern

~~~text
Flow A requires AAL2, permitting SMS OTP or TOTP:
  - Challenge C1: SMS active.
  - User picks "Use TOTP app".
  - Server verifies TOTP is registered and still permitted.
  - Server invalidates C1 or detaches it from Flow A per policy.
  - Server verifies TOTP inside Flow A against linked authenticator.
  - A late SMS response for C1 can no longer complete A.
  - Valid, unused, sufficient-assurance TOTP completes A.
  - Account-level failed attempts do not reset to 0.
~~~

With WebAuthn, switching methods means issuing a **dedicated cryptographic challenge** with RP ID/origin and matching user verification rules. Never treat a WebAuthn assertion like a portable OTP usable across arbitrary flows.

### 7.3. Switching Methods Differs from Adding New Methods

- **Switch method:** pick an **already-registered authenticator** to finish a pending authentication.
- **Enroll method:** bind a **new** authenticator to the account.
- **Recover account:** restore access when no sufficient authenticator remains.

If an attacker knowing only a password could click "Stop using SMS" and **enroll their own phone**, that becomes an account takeover path. Enrollment/recovery flows must maintain separate authentication rules, never mixed into a login switch button.

### 7.4. Never Switch from Phishing-Resistant to Manual OTP When Policy Forbids

An admin operation may demand **phishing-resistant authentication**. If a FIDO2 key breaks, never allow switching to TOTP/SMS simply because they count as "a second MFA." TOTP/SMS suit certain assurance tiers yet **do not resist phishing** against real-time relay attacks.

Fallback methods must meet the **action's policy**, not merely carry an "MFA enabled" label.

## 8. Multiple Tabs, Multiple Devices, and Concurrent Logins

One cannot assume an account has only **one** authentication request at a time. Users may:

- Open logins on both laptop and phone.
- Click Back/Refresh on an OTP page.
- Use two tabs sharing pre-login cookies.
- Experience unauthorized login attempts by someone else while acting.
- Receive SMS messages from different flows on that same account.

### 8.1. Options for Managing Parallel Flows

| Policy | Benefits | Risks and Conditions |
|---|---|---|
| **Only one active flow per account** | Simpler; newer cancels older | Attackers can disrupt legitimate logins by opening new flows; poor multi-device UX |
| **Allow multiple flows with isolated context** | Supports multiple devices/tabs; stops one flow overwriting another | Must bind challenge/flow accurately, share **account-level** attempt budgets, cap active flows, and enforce account-wide anti-replay |

No single policy fits all services. For large systems, allowing **bounded** multiple flows with independent identities/states yet **shared account/authenticator budgets** is often better balanced. Weigh DoS risks if anyone can forcibly cancel another person's flow.

### 8.2. Same Account, Two Different SMS Codes

Example:

~~~text
10:00 Flow A (laptop) -> Challenge A1 -> code 245801
10:01 Flow B (phone)  -> Challenge B1 -> code 739164

User enters 245801 into Flow B UI.
Mandatory outcome: must NOT complete Flow B.

User enters 245801 into Flow A before expiry, unused.
Outcome: may succeed if all conditions remain valid.
~~~

These codes are **illustrative dummy data**.

Verifiers must check codes against the **exact challenge and flow**, rather than checking whether any unexpired OTP for that account matches. This is critical when multiple OOB codes exist concurrently.

### 8.3. Same Account, One Current TOTP Code

Unlike SMS, flows A and B can query **the same TOTP app within the same 30 seconds**, and the user sees **one identical code**. TOTP does not generate separate codes for A and B.

To enforce single-use OTP acceptance while valid:

- Verifier tracks **accepted TOTP codes/nonces** at authenticator/account scope, not merely per flow.
- If Flow A accepts the code first, Flow B **cannot re-accept the same OTP** within its validity period.
- User on B needs a fresh TOTP code on the next time step or another method; display clear messages without leaking account/sensitive info.
- Switching tabs, clicking resend, or changing flows must never wipe OTP usage history.

**Never "fix" this inconvenience by letting one TOTP code complete unlimited flows**, as that creates replay bugs. Nor imply TOTP offers transaction binding that the algorithm does not provide.

### 8.4. Two Servers Receive the Same Valid Code Simultaneously

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant V as Verifier
    participant DB as State store
    A->>V: Verify same challenge, code M
    B->>V: Verify same challenge, code M
    V->>DB: A: Check + claim atomically
    V->>DB: B: Check + claim atomically
    DB-->>V: One request claims successfully
    DB-->>V: Other request sees already consumed
    V-->>A: Succeed or deny per claim outcome
    V-->>B: Additional outcome yields no second success
~~~

In real deployments, each request may hit **two different verifier instances**. If each keeps `used = false` in local memory, both can accept the code. An **atomic compare-and-update** mechanism (compare-and-set/transaction/conditional write with appropriate consistency) on shared state is required.

**"Read used=false → compare OTP → update used=true" without concurrency guards is insufficient.** Both requests can read the stale value before either writes.

## 9. "Once" at Two Levels: Authentication and Business Execution

### 9.1. Preventing Reuse of Authentication Proof

An accepted OTP must never be reused while still valid. Verifiers must track state of **codes and authenticators**, even with concurrent valid flows.

### 9.2. Preventing Double Execution of the Same Action

Suppose a user authenticates to approve **one** profile change request. Immediately afterward, the browser sends the same completion request twice over flaky Wi-Fi.

If the service executes the action **twice**, that is a **business-layer** flaw even though the OTP verified only once. Required:

- Server-side **Operation ID** and state.
- **Idempotency key** bound to user/operation and valid payload.
- Allow **only one transition from approved → executing**.
- When calling external systems, apply idempotency or reconcile **executed outcomes**; never promise absolute "exactly once" across external retryable networks.
- Never reuse proof from operation X to authorize operation Y.

### 9.3. Distinguish Three Kinds of "Once"

| Where "Once" Applies? | Example | If Control Is Missing |
|---|---|---|
| **OTP/challenge** | SMS code M accepted exactly once | Authentication replay |
| **Authentication flow** | Flow A emits one successful decision | Two sessions or two step-ups on retry |
| **Business operation** | Transaction X executes at most once | Duplicate transfer/privilege change/resource creation |

**Never use one global `otp_verified=true` flag for all three layers.** Define what it proves, which flow and AAL it covers, and whether it authorizes the pending action.

## 10. Step-Up and Confirming Multiple Concurrent Sensitive Transactions

An app may demand supplemental authentication when users:

- Change an MFA phone number.
- Add a new security key.
- Approve a high-value transaction.
- Transfer admin privileges.
- Change a payment recipient or alter contract terms.

**User reauthentication** and **approving exact transaction content** are two distinct concepts. Never treat an account's generic TOTP code as a signature over a specific amount/recipient.

### 10.1. Preventing Context Confusion Between Two Operations

~~~text
Operation X: Transfer 2,000,000 VND to recipient A.
Operation Y: Transfer 20,000,000 VND to recipient B.

Wrong:
  - User completes MFA on X.
  - Server writes "mfa_ok" in session.
  - Y immediately uses that flag without checking Y's policy.

Right:
  - Each operation has its own ID, content/version, and policy.
  - Step-up has defined scope and lifetime.
  - Transaction Y is evaluated separately; if content approval is needed,
    Y's evidence must bind to Y's exact content.
  - Server rechecks authorization and Y's data at execution time.
~~~

If policy permits a recent auth event to access a **group of actions** at the same risk tier, specify scope, duration, and AAL explicitly; it still **is not** proof the user approved every individual transaction.

### 10.2. Binding Approval to Real Content

For transactions needing **transaction authorization**:

1. Server locks transaction data so it **cannot silently mutate**: recipient, amount, purpose, version, account.
2. User views and confirms **those meaningful fields**.
3. Server selects approval method per risk policy.
4. Approval evidence is **cryptographically bound or strongly design-bound** to operation ID and transaction details, per target assurance.
5. At execution time, server verifies **exact approved transaction version**, permissions, and expiration.
6. Transaction transitions to executing via duplicate-prevention mechanisms.

**An SMS saying "You are transferring 2,000,000 VND" where the user types a generic OTP does not create cryptographic binding to the amount.** It helps users notice mismatches, yet stronger anti-tampering requires dedicated transaction-approval protocols/designs.

### 10.3. Never Apply One Request's Approval to Another

When two operations await approval concurrently:

| Case | Proper Handling |
|---|---|
| OTP/challenge for X submitted in flow Y | Never accept as approval for Y |
| X approved, Y not yet | Only X proceeds, if all conditions hold |
| X changes amount after approval | Cancel/re-evaluate approval for new version |
| X submitted twice | Never execute twice on retry |
| Approval arrives after X canceled | Never reactivate X |
| Browser shows X yet server returns data Y | Treat as mismatch; never attach approval to wrong operation |
| User logs in on phone yet approves transaction on laptop | Bind right identity, operation, and valid proof across devices |

## 11. Safety When Switching Methods Across Transactions

Switching SMS to passkey during login can **strengthen authentication**. Yet for a pending transaction, if the user switches methods:

- **Operation ID and payload/version must stay identical** if continuing the same transaction.
- If payload changed, require re-approval per policy.
- Old challenges must be properly canceled/locked; late push callbacks **must not** complete a transaction that moved to another mechanism.
- New method must satisfy the **operation's policy**, not merely general login policy.
- Grant no extra permissions on switch; authorization remains an independent check.
- Users must clearly see which method is active and **which action** is being approved.

### 11.1. Example: Switching from Push to WebAuthn

~~~text
Flow S requires phishing-resistant authentication for an admin action:
  - Standard push P1 is awaiting approval.
  - User selects registered WebAuthn security key.
  - Server checks policy and invalidates/terminates P1 for flow S.
  - Server issues WebAuthn challenge W1, bound to RP ID/origin.
  - Server accepts only valid assertion, sufficient UP/UV, and target AAL.
  - If P1 is approved late: old state cannot grant access to S.
~~~

**Not all push notifications are phishing-resistant.** Number matching or "Approve" dialogs reduce user deception, yet do not automatically meet verifier-binding rules of cryptographic phishing-resistant protocols.

## 12. Organizing Attempt Controls and Preventing Abuse

A common bug records counters **only on the current challenge**, clearing them on resend/switch. Attackers can repeatedly request new codes to reset attempts.

### 12.1. Multi-Layer Limits

| Control Layer | Goal | Notes |
|---|---|---|
| **Per account** | Cap total code guesses across flows/methods/devices | Core NIST requirement for short codes |
| **Per authenticator** | Detect repeated abuse against one factor | Important when an account holds multiple factors |
| **Per flow/challenge** | Block hammering a single request | Does not replace account-level layer |
| **Per destination phone/address** | Curb SMS bombing/voice abuse | Never leak full numbers/identifiers |
| **Per IP/device/risk** | Curb distributed bots, detect anomalies | Never use IP as sole key due to NAT and mobile networks |
| **Active flow count** | Prevent spawning infinite challenges | Avoid letting attackers easily lock legitimate flows |
| **Cost/provider quota** | Bound operational damage | Never trade off by skipping MFA |

Throttling can combine cooldowns, backoff, temporary pauses, windowed limits, or approved supplemental checks. Policy must stay balanced so bad actors cannot easily lock out real users.

### 12.2. The "No Reset" Rule Across Three Actions

~~~text
4 wrong entries submitted on OOB codes for account A.

- Resend C1 -> C2: failed_attempt_count still reflects 4 failures.
- Switch SMS -> push: does not erase account failure history.
- Open new tab creating Flow B: no unlimited fresh guessing budget.

Only an authorized policy reset/unlock process alters limit state;
never a UI navigation button.
~~~

Avoid broadcasting "exactly 2 attempts left" in every system; revealing exact remaining bounds helps attackers tune strategies. Use clear messages without exposing exact defensive tuning.

## 13. Handling Asynchronous Events and Data Consistency

SMS gateways, voice providers, push gateways, IdPs, and verifiers can respond late or out of order. **Delivery events** and **authentication events** must maintain separate identities.

### 13.1. Late Messages Must Not Activate Old Codes

Example:

~~~text
10:00:00  Create challenge C1, send code M1
10:00:05  User clicks resend, creates C2, invalidates C1
10:00:08  SMS M2 reaches user
10:00:25  SMS M1 reaches user due to carrier lag
10:00:30  Delivery callback "M1 delivered" hits server

Right:
  - M1 callback updates telemetry for that send attempt (if needed).
  - Never flip C1 from invalidated -> active.
  - Never grant authentication based on "delivered" status.
~~~

### 13.2. Browser Retries and Provider Webhooks

- **Browser retry:** use idempotency keys and flow state to avoid spawning extra codes or completing twice.
- **SMS callback:** authenticate webhook/provider if received; treat as delivery status, never proof of user verification.
- **Push approval callback:** verify source, signature/credential, or channel per protocol; confirm challenge is active, matches account/flow, unused, and unexpired.
- **Duplicate provider events:** handle idempotently; never reopen closed states.
- **Delayed background queues:** background jobs must never auto-extend codes or reopen expired transactions.
- **Failure between OTP consumption and session issuance:** use consistent result-recovery on retries; never waive OTP checks or spawn extra sessions arbitrarily.

### 13.3. Version Update Rules

One design strategy attaches a **generation/version** to flow/challenge. Every resend, switch, or cancel increments the version, and every callback/verify must match the **current valid** version. Stale events may be logged for audit yet never revert state.

**Versions do not replace cryptographic protection and caller authentication.** They are coordination guards against out-of-order state updates.

## 14. User Experience: Clear Messages Without Opening Bypasses

Good UI keeps users from spamming resends or entering codes into the wrong session.

### 14.1. Helpful Content to Display

| Situation | Appropriate Phrasing |
|---|---|
| Sending SMS | "We are sending a code to your registered number. This may take a moment." |
| Cooldown active | "You can request another code after the displayed wait time." |
| Resent under new-code policy | "Only the most recent code is valid for this attempt." |
| Wrong/expired code | "Code is invalid or expired. Check your active verification prompt." |
| Used code or stale flow | "This verification attempt is no longer valid. Please start again if needed." |
| Switched method | "Using your registered [method name]. The previous request was canceled." |
| Two tabs pending | "You have multiple open requests; confirm the prompt matching your current session." |
| Transaction approval | "Verify recipient, amount, and details before confirming." |
| No authenticator left | "Use another registered backup method or the account recovery process." |

Messages must avoid disclosing **whether accounts exist, full phone numbers, OTPs, or limiter configuration**, especially to unauthenticated callers. Support records keep only needed info, never raw codes.

### 14.2. Designing for Accessibility

Users may face slow SMS, no cell signal, inability to hear voice OTPs, lack of smartphones, or need extra time to type codes. Solutions should offer **policy-compliant alternative authenticators**, clear timing displays, assistive-technology compatibility, and proper recovery.

**Never solve accessibility by skipping MFA by default** or extending code lifetimes indefinitely. Secure design balances usability and bounded risk.

## 15. Test Matrix: Resend, Method Switching, Multiple Flows

Run all cases below using **dummy accounts/devices/messages in authorized environments**. Never brute-force or flood SMS to real numbers.

| ID | Scenario | Expected Result |
|---|---|---|
| T01 | Valid OOB code, right flow/challenge, unused | Accepted once, state updated |
| T02 | Resubmit already-accepted code | Old code cannot be reused |
| T03 | Resend under new-code policy | Old code invalidated, new code gets bounded expiry per policy |
| T04 | Old SMS arrives after new SMS | Old code fails verification |
| T05 | Click resend repeatedly faster than cooldown | No unlimited code/SMS issuance |
| T06 | Enter multiple wrong codes then resend | **Does not reset** failed attempts |
| T07 | Retry same resend request on network error | Does not spawn bursts of new challenges |
| T08 | Resend callback delivered twice | Does not reactivate old code or mint two sessions |
| T09 | Switch SMS → registered TOTP | Only allowed flow switches; policy/AAL preserved |
| T10 | Switch then submit SMS from old challenge | Cannot complete switched flow |
| T11 | Switch back and forth repeatedly | Abuse capped; account failure budget does not reset |
| T12 | Switch to unregistered method | Cannot self-enroll inside unauthenticated login flow |
| T13 | Policy demands phishing-resistant, switch to SMS/TOTP | Rejected if policy unsatisfied |
| T14 | Two flows A/B have different OOB codes, enter A's code in B | **Does not** complete B |
| T15 | Two flows A/B use same TOTP within one step | OTP accepted in A cannot be reused in B |
| T16 | Two verify requests with same code hit two verifier instances | At most one OTP consumption succeeds |
| T17 | Flow canceled, late push callback arrives | Callback cannot reopen flow |
| T18 | Challenge expired yet message delivered | Never grants access from delivery status |
| T19 | Flow completed, browser retries verify | Produces no unintended extra MFA decision/session |
| T20 | Two tabs share cookie yet hold two auth attempts | Data/challenges do not overwrite or cross-contaminate |
| T21 | Flow A succeeds, Flow B fails | B is not automatically marked successful |
| T22 | AAL1 succeeds, transaction demands AAL2 | Still requires appropriate step-up |
| T23 | OTP for operation X tried on operation Y | Cannot authorize Y |
| T24 | Operation X content edited after approval | Requires re-evaluation/re-approval |
| T25 | Request completing a transaction sent twice | Does not execute twice on retry |
| T26 | Session expires while challenge pending | Grants no privileges beyond policy timeout |
| T27 | Same account fails across multiple IPs/devices | Account-level limit remains enforced |
| T28 | Delivery channel fails or verifier times out | Never marks authentication successful |
| T29 | Invalid token/assertion post-MFA | RP still rejects; never skips signature/expiry checks |
| T30 | Test logs and tickets | Contain no OTPs, seeds, recovery codes, or raw contact info |

### 15.1. Testing Invariants and Race Conditions

In integration tests, explicitly construct **interleaved execution schedules**:

~~~text
Race R1 — Duplicate verify:
  A reads C=active
  B reads C=active
  A requests consuming C
  B requests consuming C
  Expected: only one request wins consumption.

Race R2 — Resend vs Verify:
  A requests issuing new code C2
  B concurrently verifies old code C1
  Expected: decision serializes per defined rules;
            no "both succeeded" state violating policy.

Race R3 — Switch vs Push approval:
  A switches push to WebAuthn
  B receives push approval for old challenge
  Expected: stale callback cannot complete switched flow.

Race R4 — Transaction approval vs Edit:
  A authenticates to allow operation X version 1
  B edits X to version 2 prior to execution
  Expected: version 1 approval grants no permission for version 2.
~~~

**The goal is not forcing one single execution order**, but ensuring every valid interleaving preserves security invariants, has deterministic outcomes, and is logged.

## 16. Practice Scenarios and Self-Assessment Questions

### Scenario A — Old Code Arrives Late

System sends M1 at 09:00; user clicks resend at 09:01 getting M2. M2 arrives first, M1 arrives later. UI states "use only the latest code," yet the verifier still accepts both M1 and M2.

**Analysis:** **UI diverges from server state**. Policy must define valid codes, invalidate old ones where applicable, and ensure delivery callbacks never reactivate M1.

### Scenario B — Every Resend Opens Six Fresh Guesses

A code has six digits. After three wrong entries, the system lets users resend for a new code and clears the failure counter.

**Analysis:** attackers can repeat resends to expand total guesses. Per NIST, new OOB codes **must not reset failed verification counters**. Aggregate budgets per account alongside per-flow limits.

### Scenario C — Two Tabs Share the Same TOTP Code

Two tabs open separate flows using the same TOTP authenticator. A displayed code is entered into the first tab and succeeds; the second tab tries the same code and fails.

**Analysis:** this can be **correct single-use OTP behavior**. The user needs the next time-step code or another allowed method. Never "fix" it by allowing code reuse across independent flows.

### Scenario D — Mid-Flow Method Switch

User starts SMS login, switches to passkey, and closes the browser. A stale push notification is approved later and the backend creates a login session even though the flow was canceled.

**Analysis:** callback failed to check **flow/challenge state and generation**, or lacked atomic verification at completion. Reject stale events; swapping visible UI buttons is insufficient.

### Scenario E — Passed MFA, Wrong Transaction Approved

User completes MFA for low-value transaction X. A concurrency bug changes the recipient before execution; server sees `mfa_verified` in session and executes the new content.

**Analysis:** identity authentication does not prove transaction content approval. Check **transaction version/details**, reconfirm on payload edits, and bind approvals to operations per risk.

### Design Exercise

A commercial service offers SMS OTP, TOTP, and WebAuthn. Design flows for two-device login, consecutive resends, switching to passkey, and step-up when changing payout accounts.

1. Define `flow_id`, `challenge_id`, `authenticator_id`, `operation_id`, and their states.
2. Pick an OOB resend policy (same code or new code), justify expiry, and handle delayed SMS.
3. Draw a state machine with resend/switch/cancel/verified/expired/locked.
4. Design send limits and attempt limits **that never reset across resend/switch**.
5. Explain why TOTP does not yield per-tab secrets/challenges automatically.
6. Propose atomicity controls when two verifiers see the same valid code simultaneously.
7. Describe handling push callbacks arriving after method switching.
8. Design rules blocking downgrades from WebAuthn to manual OTP when phishing resistance is mandatory.
9. Separate authentication proof, authorization outcome, and **exact-content transaction approval** proof.
10. Write tests for submitting transaction X twice while executing business effects only once.
11. Check accessibility and clear messaging when new codes arrive before old ones.
12. Propose an audit and incident-response plan when OTP reuse or relay indicators appear.

**Passing criteria:** design has no "resend = reset attempts," "switch = drop policy," "TOTP = per-tab reuse," or "MFA for X = approve Y." Learners must demonstrate **single-use**, **proper context**, **atomicity**, **real assurance level**, and **transaction execution authority**.

## 17. Summary and References

**Code resend, method switching, and concurrent requests are trusted state-management problems.** A code can be algorithmically valid yet still cause vulnerabilities if the verifier accepts it in the wrong flow, reuses it, resets guessing limits, or lets stale callbacks complete new transactions.

Four practical rules:

1. **Bounded resends with clear meaning:** valid codes are decided server-side; resending never resets failed attempts.
2. **Method switching never lowers requirements:** use only linked authenticators meeting AAL/policy; cancel or invalidate old challenges.
3. **Prevent races at the right scope:** each OTP accepted once; each flow completes once; each approved business operation executes at most once.
4. **Never conflate authentication with transaction approval:** sensitive transactions must preserve exact recipient, amount, version, expiration, and permissions at execution time.

**Official specifications and expert sources:**

- [NIST SP 800-63B-4 — Authenticator and Verifier Requirements](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): OTP, OOB, single-use, attempt limits, code-reissuance rules, phishing resistance.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): AALs, MFA requirements, and phishing-resistant options.
- [NIST SP 800-63B-4 — Session Management](https://pages.nist.gov/800-63-4/sp800-63b/session/): reauthentication and session limits.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): throttling, reauthentication, authentication state management.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): selecting and changing factors, recovery, MFA policy.
- [OWASP — Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html): transaction data binding, operation-order protection, anti-TOCTOU, and unauthorized execution.
- [RFC 6238 — TOTP](https://www.rfc-editor.org/rfc/rfc6238): TOTP formula, time intervals, and clock-skew compensation.
- [RFC 4226 — HOTP](https://www.rfc-editor.org/rfc/rfc4226): counter-based HOTP mechanism and state synchronization.
