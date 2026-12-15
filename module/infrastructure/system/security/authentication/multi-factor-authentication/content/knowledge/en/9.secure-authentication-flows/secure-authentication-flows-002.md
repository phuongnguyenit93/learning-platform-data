# Binding Challenges to Account, Session, and Authentication Purpose

A user enters a valid OTP code, yet the application must still reject it if that code belongs to a different login request. An administrator who just confirmed MFA to view an information page does not thereby automatically gain permission to change recovery keys or create a new admin account. Likewise, a WebAuthn response with a valid signature can be **invalid for the current transaction** if the challenge, account, or service does not match.

The common thread is **authentication challenge binding**: the verifier must know *who* is being authenticated, *for which interaction*, *for what purpose*, *by which method*, *within what validity window*, and *whether the result can be reused*. Merely checking "valid code" or "valid signature" is not enough.

This lesson belongs to the **Secure Authentication Flow Design** chapter of the `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION` module. Its goal is to understand the essence of MFA and related factors from a general security perspective, **independent of programming language, framework, or vendor**.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish between **challenge**, **response proof**, **authentication request**, and **authenticated session**.
2. Build a binding contract tying a challenge to account, pending session, operation type, assurance level, and expiration.
3. Identify challenge-mixing flaws across accounts, sessions, devices, tabs, or login/enrollment/recovery flows.
4. Evaluate differences in challenges across **OTP, push, WebAuthn, federated login, and step-up**.
5. Design rules for anti-replay, expiration, attempt limits, canceling stale requests, and atomic state updates.
6. Verify whether reauthentication is genuinely bound to the sensitive action rather than merely verifying the user generically.

## 1. A Challenge Is More Than a Displayed Code

In security, a **challenge** is a request sent or initiated by the verifier so the claimant can provide **appropriate proof**. A challenge can be a random byte sequence to sign, an OTP entry prompt, or an approval request on a registered authenticator.

| Component | Example | Role |
| --- | --- | --- |
| **Authentication request** | "Authenticate account A to log into session P" | Holds the context the system must preserve |
| **Challenge** | Random WebAuthn nonce, issued OTP code, or push request | Initiates proof of factor control |
| **Response/proof** | WebAuthn signature, user-entered OTP, valid push approval | Evidence to verify per protocol |
| **Verification result** | Success or failure, factor type, and timestamp | Valid only within the permitted scope |
| **Authenticated session** | Session cookie, token, or login state | Privileges established after all policies pass |

**Not every challenge is a directly signed cryptographic nonce.** In WebAuthn, the challenge is part of the data signed per protocol. In TOTP, the code is computed from time and the registered secret, **not signing a nonce issued by the login page**. Therefore, the system must bind **code verification** to the right server-side request/session; phishing resistance does not automatically rise to WebAuthn just by adding a challenge ID.

### Three Distinct Questions

- **Is the proof valid?** Valid signature, valid OTP, response from a registered authenticator?
- **Does the proof belong to the right request?** Right account, challenge, session, purpose, and validity window?
- **Is the result sufficient to grant access?** Have required factor types, authentication freshness, phishing-resistance policy, and authorization been met?

A "yes" to the first question **does not automatically answer** the remaining two.

## 2. Objects That Must Be Bound Together

An MFA request can be represented as a logical record:

| Context Field | What Must Be Bound | Risk If Omitted |
| --- | --- | --- |
| `challenge_id` / nonce | Random, unpredictable identifier for one exact request | Difficult to distinguish old vs. new responses |
| `subject_account_id` | **Target** account being authenticated, established by server | Account A's code applied to account B |
| `pre_auth_session_id` | Pending login session or transaction | Response from another tab/device completes the wrong session |
| `purpose` / `operation` | `login`, `enroll_factor`, `change_recovery`, `step_up`, ... | Login proof reused for a different sensitive action |
| `target_resource` / `action_digest` | Target object, privilege, or critical transaction parameters | Authenticate one request yet execute a different action |
| `authenticator_id` / allowed methods | Registered authenticator and permitted methods | Accepting responses from unregistered or insufficiently strong factors |
| `issued_at` / `expires_at` | Verifier-side validity window | Old requests can be used later |
| `attempts` / `status` | Attempt count, pending/consumed/expired/cancelled | Unlimited code guessing, request reuse |
| `required_assurance` | Level/properties required, e.g., phishing-resistant | Privileged action approved with a weak factor |

Not every system needs all of these fields in **one** database row. What matters is that the verifier can **recover and check these relationships from trusted state**, rather than letting the client re-select them at the final step.

### Illustrative Record

```yaml
# Illustrative data model, NOT a standard vendor schema
challenge_id: "req-demo-742"
subject_account_id: "account-A"
pre_auth_session_id: "pending-session-P"
purpose: "login"
target_resource: "customer-portal"
allowed_authenticators:
  - "registered-key-01"
required_assurance:
  phishing_resistant: true
issued_at: "example-timestamp"
expires_at: "example-expiry"
status: "PENDING"
attempts: 0
```

The values above merely illustrate data relationships: **they are not real tokens or challenges**, and `req-demo-742` must never be used as a production nonce. IDs/challenges must be generated from a cryptographic random source when unpredictability is required; timestamps must be recorded and checked by the server.

## 3. Trust Boundary: Who Chooses the Account and Purpose?

Suppose a page displays a code input box for account A, yet the verification request contains parameters:

```text
challenge_id = X
account_id   = B
purpose      = change_password
otp          = ...
```

If the server uses **client-declared** `account_id` and `purpose` to decide whom the code belongs to and what it authorizes, an **authentication context confusion** flaw can occur. The client is allowed to display and submit input, but **has no authority to unilaterally alter** the account/purpose bound to the challenge.

```mermaid
flowchart LR
    A["User initiates action"] --> B["Server selects account + purpose + policy"]
    B --> C["Create request/challenge and store context"]
    C --> D["Client forwards response"]
    D --> E["Server looks up context by trusted ID"]
    E --> F{"Account, session, purpose, proof all match?"}
    F -->|Yes| G["Consume challenge, proceed with exact action"]
    F -->|No| H["Deny, log appropriate event"]
```

Foundational principles:

1. **Select the account on the trusted side:** the account ID must be linked to the prior identification step or verified via credential; never accept it verbatim from a modifiable parameter.
2. **Select the purpose from the permitted action:** a page-open request must not become an MFA-factor-change request simply because the client swaps the `purpose` string.
3. **Keep pending sessions separate from full login sessions:** incomplete MFA must not grant privileges equivalent to an authenticated session.
4. **Complete only initiated requests:** never accept a "floating" proof outside a valid request when protocol/policy requires binding.
5. **Enforce policy at the point of privilege issuance:** passing MFA verification does not replace authorization checks for the operation.

## 4. Fully Bound Login Flow

Example: account A logs in via password and a registered MFA method.

```mermaid
sequenceDiagram
    participant U as User
    participant C as Client/Browser
    participant V as Verification Service
    participant R as Request State Store
    U->>C: Start login
    C->>V: Initial step proof
    V->>V: Identify account A and MFA requirement
    V->>R: Store request X, account A, session P, purpose login
    V-->>C: Challenge X / eligible method instructions
    U->>C: Perform MFA
    C->>V: Response + reference X in session P
    V->>R: Look up request and check status/expiration
    V->>V: Verify proof against A's exact authenticator
    V->>R: Atomically consume X
    V-->>C: Create new login session when all conditions pass
```

### Postconditions That Must Hold

- The response is processed for **A**, not an account the client swapped in a later request.
- Pending session `P` must match the session or transaction accepted by policy; **never** let a challenge from another tab complete arbitrary sessions.
- `X` is valid and neither used nor canceled.
- The method/response is verified using the record of **A's registered authenticator**.
- The login assurance level is actually met; if phishing-resistant is required, a valid TOTP **does not substitute** for WebAuthn per policy.
- The server creates or upgrades a **new session** per secure session management, avoiding reuse of a session ID with fixation risk.

**Do not accept an MFA code merely because an account ID and valid code are present**, if the system's policy requires a prior challenge/session. Conversely, a cryptographic method with its own protocol still requires verification per specification, not just a ceremonial transaction ID attached.

## 5. Preventing Cross-Account and Cross-Session Mixing

### 5.1. Account Mixing

A user has authority to log into account A, while the system is awaiting MFA for account B. If the backend finds a valid code for A yet completes B's session, that is a **subject mapping error**, not a guessed OTP.

To prevent this:

- Bind the request to an **immutable server-side account ID**.
- Look up the authenticator list belonging exclusively to that account.
- Do not share a secret or credential across accounts when policy requires separation.
- Verify the **exact subject** result before issuing a session/privileges.

### 5.2. Session Mixing Between Two Tabs or Two Devices

A person opens tab A to log into account A and tab B to log into account B. If both share a global `current_pending_challenge` variable or an overwriting state that does not distinguish requests, responses can be misattributed.

Good design binds each authentication attempt to a **separate transaction** with its own state and expiration. If policy allows only one pending request per session, a new request must **deterministically cancel the old request**, never leaving two ambiguously active records.

### 5.3. Session Fixation and Login CSRF

Pre-authentication and post-authentication sessions carry different privilege levels. Upon MFA completion, **create/rotate the session ID** architecturally to prevent fixing an ID another party might already know.

Some federated login flows also carry **login CSRF** risk: the browser gets inadvertently bound to an identity the user did not intend to log into. Bind the response to the **client-initiated login transaction** via an appropriate mechanism (e.g., `state` in OAuth/OIDC), rather than merely validating an identity token.

## 6. Purpose Binding: Login Differs from Enrollment, Reset, and Step-Up

A proof valid for **one** purpose is not implicitly valid for **all** purposes.

| Purpose | Context Inputs | Permitted Postcondition | What Must Be Prevented |
| --- | --- | --- | --- |
| `login` | Account, pre-auth transaction, permitted methods | Create login session for exact account | Using proof to delete MFA or change email |
| `enroll_factor` | Reauthenticated account, factor to add, new credential | Add exact authenticator after registration verification | Attacker with stale session adding their own key |
| `remove_factor` | Specific authenticator ID, fallback policy | Revoke exact approved credential | Removing all factors using out-of-operation proof |
| `reset_password` | Account, verified recovery request | Change password per policy | Using link/code to swap MFA factors or create long-lived login out of scope |
| `change_recovery` | Identified new address/channel, sufficiently fresh auth level | Change exact recovery channel | Using approval for channel X to set channel Y |
| `step_up` | Target action, current session, required level/freshness | Allow continuing the bound action | Using "reauthenticated" as an indefinite blank check |
| `transaction_approval` | Transaction type, critical displayed data | Approve exact transaction | Changing amount/recipient after approval |

**Bug example:** a user completes MFA to add a security key, and the backend returns an `mfa_passed=true` flag usable to delete all old keys for 30 minutes. The proof has been **scope-widened** beyond its original request.

### Distinguishing User Authentication from Transaction Intent Confirmation

MFA indicates valid authentication evidence. For high-risk transactions, the service may also need confirmation that **the user is approving the exact specific action**.

Example financial transaction:

```text
Account:           A
Action:            approve_transfer
Recipient:         beneficiary-17
Amount:            8 000 000 VND
Currency:          VND
Transfer request:  T-904
Expires:           short service-defined lifetime
```

Critical details must be **frozen or represented as canonicalized data bound to the confirmation request**. If the amount or recipient changes, **a new approval request must be created**.

**Note:** displaying the amount/recipient on a web page does not itself prove the authenticator signed/verified that data. If the system requires **cryptographic transaction binding**, the confirmation protocol must genuinely sign or protect transaction details per contract, and the display/consent path must be trustworthy. A WebAuthn assertion signing a generic challenge does not automatically mean "the user approved this amount" unless the RP designs and verifies appropriate additional binding.

## 7. Freshness and Anti-Replay

A secure challenge needs **freshness**, **expiration**, **consumption state**, and **anti-reuse enforcement** per protocol requirements.

### 7.1. Creating a Challenge

- Use a cryptographic random number generator when unpredictable nonces are needed.
- Never reuse nonces across requests where the protocol requires uniqueness.
- Never construct challenges solely from timestamps or predictable account IDs.
- Bind the challenge to the request before handing it to the client.
- Do not put authentication secrets or unnecessary sensitive info in challenges/client payloads.

### 7.2. Expiration and Cancellation

A request may expire or be canceled when:

- The acceptance time window has elapsed.
- The user has completed the request.
- The user creates a new request invalidating the old one per policy.
- The pending session is closed, logged out, or experiences a risk change.
- The account/authenticator is locked, revoked, or no longer eligible.

**An unexpired challenge does not automatically mean it is permitted.** If the account or method is revoked mid-flight, the old request must be re-evaluated.

### 7.3. Atomic State Transitions

For example, two concurrent requests submit the same proof; if both read `PENDING` and return success before updating, the system can allow a challenge to be used **twice**.

A state rule:

```text
Create request:
    status = PENDING

On receiving proof:
    check account + session + purpose + expiry + status
    verify proof and policy
    if valid, transition PENDING -> CONSUMED via atomic update
    only the party whose state transition succeeded completes the action

If CONSUMED / EXPIRED / CANCELLED:
    reject continuing the request
```

In distributed systems, ensure appropriate consistency when consuming requests, avoiding caches or stale replicas that let an already-used challenge be accepted. If cryptographic verification is expensive, the design may use locks or conditional updates, but **two parties must never both consume successfully**.

### 7.4. "One-Time" OTP Codes Do Not Automatically Prevent Replay

With TOTP, the same code can be computed within a time step. The service needs a rule **not to re-accept a value/time step already consumed for that authenticator per policy**, especially under concurrent processing. With HOTP, the accepted counter must be updated atomically so old codes become invalid.

Do not confuse **short-lived code** with **single-use consumed code**: enforce both when the method/policy requires it.

## 8. Binding Across Each MFA Method Type

### 8.1. Service-Issued OTP Codes via SMS/Email

If the service generates a random code and sends it via a registered channel, a verification record should bind:

```text
request_id, account_id, pre_auth_session,
purpose, delivery_channel, issued_at, expires_at,
attempts, consumed_state, verifier_secret_reference
```

Upon receiving a code, the verifier locates the **trusted pending request** and checks it against that request's context; never accept a code merely because it matches any live code for the same user.

Basic controls:

- Generate codes with a suitable random source; never derive from predictable IDs/timestamps.
- Enforce attempt limits, resend limits, and lifetimes aligned with risk level.
- Never store or print raw codes in logs, analytics, or tickets; use protected derived storage per design.
- Indicate **which purpose** the code was requested for, avoiding confusing users with other actions.
- On resend, clearly define **whether old codes are invalidated or retained within a bounded scope**; never leave arbitrarily many codes simultaneously valid.

**Independence warning:** an email code only proves access to the mailbox/email channel; it **does not inherently prove an independent possession factor** separate from the account's password. SMS faces SIM swap risks and codes remain phishable. Server-side request binding **does not turn** these channels into phishing-resistant methods.

### 8.2. TOTP and HOTP from Apps/Tokens

TOTP/HOTP is not inherently generated from the login page's nonce. The proof is computed from **registered seed + time or counter**.

Thus the verifier must:

1. Identify the request's account from trusted state.
2. Look up only **authenticators/seeds registered to that account**.
3. Check the code against permitted algorithm/window, attempt limits, and anti-replay.
4. Bind the **verification result** to the exact login/step-up request.
5. Update the OTP counter/step and request state consistently before granting access.

Never use account A's TOTP code to complete a request for account B just because the client submitted the same `otp` field. Nor allow a valid `login` code to automatically complete `remove_factor` merely by changing the purpose in a later request.

**Limitation:** a valid TOTP code can still be relayed in real-time phishing. Server-side binding prevents request mixing and replay, but does not replace WebAuthn's origin binding.

### 8.3. Push MFA

With push, the verifier creates a request for the **account and registered push authenticator**, bound to the pending request and purpose. Approval responses must be verified from the exact device/authenticator record, not merely a client sending `approved=true`.

Supporting controls:

- Display **service/purpose**, non-sensitive context, and indicators so users confirm requests they initiated themselves.
- Use number matching or suitable correlation mechanisms to reduce accidental approvals; displayed numbers **should not be treated as long-term authentication secrets**.
- Accept only one valid decision for an active request; prevent old approvals from being reused.
- Counter **push fatigue** with rate limits and rejections/anomaly alerts.
- When a request is canceled, never allow a late approval action to complete a different session.

**Number matching does not automatically mean transaction signing.** It helps users associate a notification with the visible session, but if amounts/recipients must be bound, those details must also be handled via trusted mechanisms.

### 8.4. WebAuthn/FIDO2 and Passkeys

WebAuthn produces cryptographic evidence bound to a challenge and service origin. A typical authentication flow:

1. RP generates a **fresh challenge** for the exact account/flow or a discoverable flow needing account binding after credential verification.
2. Client/browser enforces origin/RP ID context per WebAuthn.
3. Authenticator uses its registered private key to sign authentication data containing spec-defined components.
4. RP checks `clientDataJSON.type`, `challenge`, `origin`, `rpIdHash`, signature, credential state, and **UP/UV** flags per policy.
5. RP maps credential ID/user handle to the right account and **consumes the request**.

**A valid signature under some public key is not enough.** It must match a credential of an **account permitted for that request**, along with challenge/origin/RP ID and authentication policy.

Discoverable passkeys allow users to select an account without typing a username up front. In this case, the RP determines the account from the **verified credential and trusted account mapping**, rather than accepting an arbitrary client account ID after the signature is produced.

WebAuthn helps resist phishing via origin/RP ID binding when properly implemented, but **does not itself manage login sessions, access permissions, or confirm all transaction details** after authentication.

## 9. Federated Authentication and Easily Confused Values

In OAuth 2.0/OpenID Connect (OIDC), multiple values correlate transaction sessions but **serve different roles**; not all of them are "MFA challenges."

| Value | Primary Purpose | Common Mistake |
| --- | --- | --- |
| **`state`** in authorization request | Binds authorization response to client-initiated transaction, helping prevent CSRF/login confusion per design | Accepting responses with mismatched state or leaving state unbound to session |
| **OIDC `nonce`** | Binds ID token to initiated authentication request; helps prevent replay/token substitution in its model | Failing to validate ID token nonce when flow/policy requires it |
| **PKCE `code_verifier` / `code_challenge`** | Binds authorization code exchange to the initiating client holding the verifier; prevents code interception/theft in its model | Skipping PKCE verification or using low-entropy verifiers |
| **WebAuthn challenge** | Fresh data included in WebAuthn signature evidence | Reusing challenges, skipping origin/RP ID/credential mapping |
| **App MFA request ID** | Binds MFA result to account, pre-auth session, and purpose | Sharing one ID across requests or trusting client-modified parameters |

**`state`, `nonce`, and PKCE do not substitute for one another.** An authorization code flow may require state and PKCE; OIDC nonce carries its own semantics depending on flow and policy. Protocols must be applied per specifications and vendor guidance.

### Federated Login Example

```mermaid
sequenceDiagram
    participant B as Browser
    participant RP as Application (RP/OIDC client)
    participant IDP as Identity Provider
    B->>RP: Start login
    RP->>RP: Generate transaction, state, PKCE, and nonce if needed
    RP-->>B: Redirect to IdP
    B->>IDP: Forwarded authentication request
    IDP->>IDP: MFA per policy
    IDP-->>B: Authorization response
    B->>RP: Callback with state and code
    RP->>RP: Verify state belongs to exact transaction
    RP->>IDP: Exchange code with PKCE verifier
    IDP-->>RP: Token response
    RP->>RP: Verify token, issuer, audience, nonce if applicable
    RP->>RP: Map subject and create app session
```

MFA performed by an IdP **does not automatically prove the RP protected its callback flow**. The RP must still verify the transaction, tokens, and account mapping. Never use client-fabricated claims like `amr`, `acr`, or `auth_time` to claim step-up succeeded; verify the issuer and agreed semantics.

## 10. Step-Up: Binding Reauthentication to Privileges and Actions

A logged-in user may request changing a recovery email or creating a privileged API key. The system may require **reauthentication** or **step-up** when the session's level/freshness is insufficient.

Good practice creates a request containing:

```text
subject:        account-A
session:        authenticated-session-S
purpose:        step_up
action:         create_privileged_api_key
target:         application-X
required_level: phishing_resistant
expires_at:     limited-window
request_state:  PENDING
```

After authentication, the result only permits **completing the bound action** if the session remains valid and the account still holds permission. If the user switches to another action, another target, or other critical values, **conditions must be re-evaluated and fresh authentication may be required**.

### Distinguishing "Fresh MFA" and "Action-Bound Authorization"

A system may choose a policy allowing any sensitive operation within a time window after reauthentication. This is a **fresh authentication window**; it reduces user friction but grants a broader scope than a single-use approval.

| Design Approach | Suitable When | Trade-off |
| --- | --- | --- |
| **Fresh MFA window** | Multiple operations of similar risk needing continuous UX | One authentication opens access to multiple actions within the window |
| **Action-bound request** | Privilege changes, MFA removal, credential issuance, high-risk transactions | Requires precisely identifying action, target, and single-use state |
| **Transaction confirmation** | Need to show user approved specific transaction data | Must protect displayed data, confirmed data, and cryptographic/policy binding |

Do not collapse all three into "MFA done" and grant identical access. **Assurance level is a property of the decision and context**, not merely a global boolean variable.

## 11. Resend, Retry, Multi-Tab, and State Changes

Common operational situations easily break designs without consistent rules.

### 11.1. User Requests Resending a Code

Clarify explicitly:

- Does the new request create a **new challenge/request ID**?
- Is the old code invalidated immediately, or are a few codes kept within a defined scope?
- What are resend/attempt limits per account and channel?
- If an old code arrives late, does the system reject it or misattribute it to the new request?

The simpler choice is usually **invalidating the old request/code and issuing a new request**; if delayed SMS/email must be supported, document clear acceptance bounds and maintain anti-replay. Never leave two requests valid indefinitely just because "the user clicked resend."

### 11.2. User Logs In Across Two Tabs

Each transaction can have its own `request_id`; tab A's result must not complete tab B. If only one transaction per session is supported, the backend must **cancel the old transaction** by clear rules. If multiple transactions are supported, each response must map accurately.

### 11.3. Late Authenticator Approval

A push approval sent from a phone after the user cancels login **must not** create a new session. Verification must check that the request is still `PENDING`, matches the session, has not expired, and was not canceled.

### 11.4. Account or Factor Revoked Mid-Wait

A challenge was created while the device was valid, but then the device is reported lost. The verifier must check the **current state** of the account/authenticator before issuing a session, not merely trust a snapshot from request creation time.

### 11.5. Account-Lockout Denial-of-Service Attacks

Attempt limits protect short codes, yet locking an entire account too easily can enable **denial of service** by outsiders intentionally submitting wrong guesses. Coordinate limits across account, request, authenticator, device/context, and sufficiently secure recovery paths. No single fixed threshold fits all systems.

## 12. Challenge Data: How to Store Without Creating Leaks?

A server-side record may hold `request_id`, account, purpose, timestamps, attempt count, and state. For server-generated OTPs, protect code verification data per the risk model; **never log plaintext codes** in logs, traces, or tickets.

### Data That Should Not Enter Logs

- Raw OTPs, TOTP/HOTP seeds, or enrollment QRs.
- Private keys, recovery codes, cookies, access/refresh tokens.
- Sensitive transaction content unless required for auditing.
- Full URLs containing credentials, recovery parameters, or secrets.

Retain **non-secret event IDs**, privacy-appropriate account identifiers, purpose, method, timestamps, outcome, sanitized denial reasons, and consumption state.

### Stateful vs. Stateless Challenges

| Management Style | Benefits | Challenges |
| --- | --- | --- |
| **Stateful**: store request context on server | Easy to check `PENDING`, consume, cancel, and handle account/credential changes | Requires consistent, available state store and race protection |
| **Stateless**: context protected by signature/MAC or equivalent | Can reduce dependency on storing partial context | Valid signature does not inherently guarantee **not reused**; still needs anti-replay, expiry, and revocation |

A signed request token permitted to be submitted repeatedly can still suffer replay bugs. For important actions, **single-use and cancellability** typically require verifiable state or an equivalent mechanism. Never equate stateless with "needs no security state."

## 13. Threat and Mitigation Matrix

| Threat | Bug Symptom | Key Control |
| --- | --- | --- |
| Mixing accounts A and B | A's OTP/credential completes B's session | Server-side account binding, credential mapping |
| Mixing tabs or devices | Response X completes request Y | Distinct request IDs and pre-auth transaction binding |
| Mixing purposes | Login MFA used to remove MFA | Purpose/action binding and post-auth privileges |
| Proof replay | Old response re-accepted | Fresh nonce, expiry, atomic consumption state |
| Uncontrolled resend | Old and new codes stay valid indefinitely | Request replacement rules, rate limiting |
| Late push approval | Canceled request still gets approved | Check current state before issuing session |
| Revoked credential | Old challenge still grants login | Check account/authenticator state at completion time |
| Session fixation | Pre-auth session ID retained after MFA | Rotate session per policy and control pre-auth sessions |
| OTP phishing relay | Attacker relays valid code | Phishing-resistant MFA for high-risk contexts |
| Unbound step-up | One fresh auth opens all privileges | Restrict action/target/TTL, verify on backend |
| Altering transaction content | Confirm X yet execute Y | Freeze/bind critical data, reconfirm on change |
| Login CSRF/OIDC mix-up | Callback applied to wrong transaction | `state`, PKCE, nonce, and protocol-compliant token validation |
| Secret leakage via logs | OTPs/tokens appear in telemetry | Redact sensitive data, restrict access and retention |

**No single control covers every row.** For example, `SameSite` can reduce some cross-site risks but does not replace request binding; a WebAuthn signature does not replace protecting the subsequent login session.

## 14. Defensive Testing with Test Accounts

The checks below should be run on **authorized environments or accounts**, using test challenges and credentials. Never harvest other people's codes or sessions.

| Test Scenario | Expected Outcome |
| --- | --- |
| Create challenge for A, swap `account_id` to B on submit | Does not authenticate B |
| Create two parallel A/B transactions and cross-submit responses | Does not complete the wrong transaction |
| Use `login` code/response for `remove_factor` | Rejected due to purpose/action mismatch |
| Submit same proof twice nearly concurrently | At most one request consumption succeeds |
| Submit response after expiry/cancel | Rejected, never auto-extended |
| Resend OTP then submit old code/request | Follows cancellation/replacement policy strictly, never accepted out of scope |
| Revoke authenticator while challenge is pending | New response from revoked factor rejected |
| Complete login MFA without step-up | Cannot add/remove factors if action requires reauthentication |
| Step-up for target X then switch to Y | Approval X cannot execute Y |
| Use WebAuthn assertion with valid challenge but wrong origin/RP ID | Rejected |
| WebAuthn requires UV but result lacks UV | Rejected |
| OIDC callback has `state` mismatched with transaction | Rejected |
| IdP returns ID token with wrong issuer/audience/nonce when nonce applies | Does not create app session |
| User cancels push but taps approval late | Does not create or elevate session |
| Authentication succeeds while old session not rotated per requirement | Identify and fix session fixation |
| Submit multiple wrong codes | Attempt-limited without creating easily abusable account lockout |

### Correctness Checks in Distributed Systems

If the service has multiple nodes, caches, or queues, also check:

1. Two nodes receiving a response for one request cannot both return success.
2. Challenge/account/credential revocation propagates to verification points per consistency requirements.
3. Callbacks or push messages arriving late after restart do not resurrect canceled requests.
4. Network errors or timeouts do not leave the client thinking "failed" while the backend executes the action **twice** on retry.
5. Audit logs correlate requests, authentication decisions, and actions without storing raw proofs.

For state-changing actions, add separate **idempotency/transaction control** to handle task retries rather than assuming single-use challenge consumption suffices for all business logic.

## 15. Investigation Runbook for Out-of-Context MFA Success

Suppose logs show a challenge completed, yet the user reports never approving the corresponding operation.

1. **Preserve minimal evidence:** request ID, account, purpose, session reference, timestamps, authenticator type, and policy decision; do not print OTPs/seeds/tokens.
2. **Assess scope:** were accounts, tabs, sessions, or purposes mixed, or was a response replayed?
3. **Identify actual action:** new login, added credential, changed recovery channel, or data export?
4. **Mitigate per risk:** cancel pending requests, revoke related sessions/tokens or unauthorized newly added credentials; do not wipe all factors without cause.
5. **Investigate root cause:** session bug, cache state, reused OTP, accidental push approval, delayed webhook/callback, or flawed protocol validation.
6. **Fix controls:** account/session/purpose binding, atomic consume, rate-limiting, exact-operation re-verification.
7. **Regression test:** run the cross-use, replay, resend, and concurrent-attempt scenarios above; record actual results.
8. **Notify and close:** review impact, remaining active privileges/sessions, and user support procedures.

Do not rush to conclude "MFA was broken" upon seeing a single succeeded challenge: determine whether **the proof was genuinely invalid, or valid proof was applied to the wrong context**.

## 16. Common Misconceptions and Design Errors

| Claim or Flaw | Accurate Understanding |
| --- | --- |
| "A valid OTP code is enough to log in" | Must match account, request, method, and policy state |
| "Challenge ID can be the account ID" | Requests need separate unpredictable identifiers when anti-guessing and transaction distinction are needed |
| "Client sent `purpose=reset` so backend trusts it" | Purpose is established on the trusted side and bound to the request |
| "TOTP signs the browser's challenge" | TOTP uses seed and time step; request binding is enforced server-side during verification |
| "If the code is still within its window it can be reused" | Requires anti-replay and appropriate consumption policy |
| "Signing a JSON request eliminates the need for state" | Still requires anti-replay, cancellation, expiration, and current-permission checks |
| "Two tabs can share one global pending request" | Must distinguish transactions and define clear cancel/switch behavior |
| "If push is approved, any session for the account completes" | Decision must bind to the exact session and request |
| "WebAuthn with a valid signature needs no origin check" | RP must verify challenge/origin/RP ID/flags/credential mapping |
| "Discoverable passkey lets client pick any account" | Account must map from the verified credential |
| "Passed login MFA means removing MFA needs no further checks" | Sensitive actions have separate level/freshness requirements |
| "Displaying the amount in UI means the signature bound the amount" | Transaction binding requires mechanisms confirming specific trusted data |
| "State, nonce, and PKCE are the same thing" | Each value protects a different aspect of the federated flow |
| "Changing password cancels all issued challenges/sessions" | Must explicitly identify and revoke related requests/tokens |

## 17. Scenario Exercises

**Question 1 — Valid code, wrong account.** Challenge created for A, but final request sends `account_id=B` and a valid TOTP code of A. May the system log into B?

**Hint:** No. Must look up the account bound to the transaction and authenticators belonging to that account.

**Question 2 — Two login tabs.** Tab 1 logs into A, tab 2 logs into B; A's push is approved while tab 2 is waiting. May tab 2 complete?

**Hint:** No. Approval must match the corresponding challenge/request and pre-auth session.

**Question 3 — Resent OTP codes.** A user clicks resend three times. If all three codes remain valid, what is the risk?

**Hint:** Increases candidate codes and causes request confusion. Clear replacement/expiration/attempt-limit policies are needed.

**Question 4 — Reusing TOTP.** Two nearly concurrent requests submit the same valid code within one time step; both are accepted.

**Hint:** Requires anti-replay control and atomic state consumption at the verifier.

**Question 5 — Log in then remove key.** A user completes MFA to enter the profile page, then calls the security-key removal API using the same `mfa_passed=true` flag.

**Hint:** This is a scope/purpose flaw. Factor removal requires authorization and reauthentication/step-up per policy.

**Question 6 — WebAuthn with signature but wrong challenge.** RP finds the right public key, yet `clientDataJSON.challenge` is not the pending challenge.

**Hint:** Reject. A valid signature is insufficient if the response does not belong to the request.

**Question 7 — Approval for another transaction.** User confirms transferring money to X, but backend transfers to Y.

**Hint:** Must bind action details and recheck upon change; displaying info in the UI alone is insufficient.

**Question 8 — Push arrives after cancel.** User closes the login page and later taps Approve from an old notification.

**Hint:** A canceled/expired request must never create a new session.

**Question 9 — Federated callback.** App receives a valid ID token from another request without checking `state` or nonce per protocol.

**Hint:** Risk of session/login mix-up or replay. Must bind response to initiated transaction, validate token and corresponding parameters.

**Question 10 — Revoked while pending.** A security key is revoked after the challenge was issued but before the assertion arrives.

**Hint:** Reject when the credential is revoked; do not trust a stale state snapshot.

**Question 11 — Stateless challenge.** Backend signs a request with an expiry without recording consumed state. Client resends the same request and the action runs twice.

**Hint:** Signatures do not inherently prevent replay. Single-use consumption or appropriate idempotency/transaction control is required.

**Question 12 — Reauthentication at the wrong level.** Policy for creating a privileged API key requires phishing-resistant MFA; system lets it complete using an emailed code.

**Hint:** Must verify properties/assurance level of the method, not merely the presence of an extra verification step.

## 18. Design and Implementation Checklist

| Check | Acceptance Criterion |
| --- | --- |
| **Account** | Account is established and mapped from trusted context/credential; never accept arbitrary account at final step |
| **Transaction/session** | Each request has its own ID bound to a valid pre-auth session/flow |
| **Purpose** | Login, enrollment, reset, step-up, and transaction approval do not share proofs across purposes |
| **Challenge** | Random, fresh, time-limited, and reuse-protected per protocol |
| **Authenticator** | Only registered, active, policy-compliant factors are accepted |
| **OTP** | Verified against right account/seed and request, attempt-limited, anti-replay |
| **Push** | Approval bound to live request, protects against accidental approval and push fatigue |
| **WebAuthn** | Verifies challenge, origin, RP ID, signature, UP/UV, credential/account mapping |
| **SSO** | Verifies `state`, PKCE, OIDC nonce when applicable, and full token validation |
| **Sensitive actions** | Enforces freshness/level and target/action binding when required |
| **Resend/multi-tab** | Clear replace, cancel, expiration behavior; no request mixing |
| **Atomicity** | Same challenge/proof cannot complete twice due to race conditions |
| **Revocation** | Old requests cannot bypass revoked account/credential state |
| **Session** | Privileges/sessions created at the right time, manages session fixation and TTL |
| **Logs** | Minimal audit trail without logging OTPs, seeds, or session tokens |
| **Testing** | Covers cross-account, cross-session, cross-purpose, replay, concurrency, and invalid callbacks |

## 19. Takeaways

1. **Authentication is not just "right code."** Proof must match **account, request, session, purpose, and policy**.
2. **Context is chosen on the trusted side**, never altered arbitrarily via client parameters.
3. **WebAuthn cryptographically binds challenge and service origin**; app OTPs typically require binding **verification results** to server transactions and remain phishable.
4. **Challenges have a lifecycle:** issued, pending, expired/canceled, consumed once; concurrency handling must be consistent.
5. **Login, adding/removing MFA, recovery, and step-up are different purposes**, never sharing an unbounded "MFA passed" result.
6. **Approving sensitive actions requires exact action/target matching**, not merely generic identity authentication.
7. **In OAuth/OIDC, state, nonce, and PKCE protect distinct aspects** and must not be substituted for one another.
8. **Revocation, resend, and multiple tabs** can all alter context; the verifier must check current state before granting access.

### References

- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): authenticator validation, reauthentication, replay resistance, and session lifecycle.
- [W3C Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-3/): challenge, origin, RP ID, and user verification requirements and checks.
- [RFC 4226 — HOTP](https://www.rfc-editor.org/rfc/rfc4226): counter-based OTP, state, and attempt limits.
- [RFC 6238 — TOTP](https://www.rfc-editor.org/rfc/rfc6238): time-based OTP, windows, and single-use verification.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): protecting authorization flows and tokens.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID tokens, nonce, authentication claims, and validation.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): reauthentication, sensitive flows, and abuse prevention.
- [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html): transaction intent confirmation, approved data, and common design flaws.

When implementing, cross-check against the **actual protocol, authenticator type, standard version, and risk level**. A valid nonce, signature, or OTP is only one part of the security decision; **granted privileges must always match the context of the verified request**.
