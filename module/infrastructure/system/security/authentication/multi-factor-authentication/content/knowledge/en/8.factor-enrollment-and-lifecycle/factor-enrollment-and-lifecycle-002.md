# Binding Factor Enrollment to Valid Accounts and Sessions

A signed-in user wants to add a passkey, security key, authenticator app, or OTP phone number to their account. If the system only asks "can the new authenticator generate a valid code?", it has only checked **the authenticator**—not **who is authorized to enroll that authenticator for which account**.

This is the crux of the MFA lifecycle: **factor enrollment** is not merely generating a secret or recording a device. It is a decision to grant future sign-in capability. If an attacker manages to bind their own authenticator to a victim's account, subsequent sign-ins can pass the authentication protocol technically while still constituting account takeover.

This lesson belongs to the **Factor Enrollment and Lifecycle** chapter of the Multi-Factor Authentication (MFA) module. It focuses on binding an enrollment request to **the exact account identity, a valid session, an authorized operation, and a verified authenticator**. These are general security principles, independent of any specific programming language or platform.

**Learning objectives:**

- Understand the difference between authenticating an account, proving control of a new authenticator, and granting authority to use that authenticator.
- Define minimum requirements for a session permitted to add, replace, or remove factors.
- Design an enrollment challenge bound to account, session, purpose, and expiration.
- Analyze flaws involving misbound factors, request forgery, session hijacking, replay, and concurrency races.
- Compare how new authenticators are verified for WebAuthn/passkeys, TOTP, and phone numbers.
- Validate workflows for enrollment, alerts, auditing, revocation, and recovery through practical scenarios.

## 1. Factor Enrollment Is a Sensitive Operation

Consider two activities:

1. A user accesses a document using an authenticated session.
2. A user adds a new authenticator that can be used to sign into that account in the future.

The second activity typically has a **longer-lasting impact**. It alters the set of authenticators the system trusts. Therefore, a session sufficient to view documents is **not necessarily** eligible to manage authenticators.

| Action | Impact | Primary Security Question |
| --- | --- | --- |
| Reading data under existing permissions | Accesses a resource | Are the session and access permissions valid? |
| Adding an MFA factor | Grants a new authentication path | Did the account holder genuinely authorize binding this authenticator? |
| Replacing an MFA factor | Grants a new path, possibly revoking the old | Is access maintained for the real owner without letting someone else seize it? |
| Removing a factor | Reduces or changes account protection layers | Is removal permitted without sufficiently strong authentication? |
| Resetting MFA when all factors are lost | Re-grants access via an exception path | Who is authorized to approve recovery and based on what evidence? |

**Principle:** authenticator enrollment succeeds only when the system proves both **the authority to request enrollment** and **control of the new authenticator**. These are two separate conditions.

## 2. Five Objects That Must Be Distinguished

An enrollment flow may involve five distinct objects:

| Object | Function | Common Mistake |
| --- | --- | --- |
| **Account** | The identity to which the factor will be bound | Trusting a client-submitted `account_id` without checking authorization |
| **Authenticated session** | Proves the subject currently holds a valid authenticated state | Treating any session with a cookie as eligible to manage MFA |
| **Enrollment request/challenge** | Represents a specific enrollment intent with expiration and state | Reusing one generic challenge across multiple accounts/sessions |
| **New authenticator** | Produces evidence for enrollment and future use | Marking ACTIVE before verifying the user controls it |
| **Enrollment policy** | Defines conditions for add/replace/remove actions | Checking only in the UI without server-side enforcement |

Ask questions in the proper order:

- **Who?** Which account or subject is authenticated?
- **In which session?** Is that session still valid, when was it created, and what assurance level did it achieve?
- **Doing what?** Initial enrollment, adding a factor, replacing a factor, or recovery?
- **Enrolling what?** Is the new credential/secret/channel under the enrollee's control?
- **Who decides?** Which service component verifies and stores that association?

Do not treat a user ID or email alone as sufficient to skip the remaining questions.

## 3. What Conditions Does "Binding" Entail?

A well-bound enrollment flow must simultaneously guarantee:

1. **Account binding:** the authenticator is bound only to an account the subject is authorized to manage.
2. **Session binding:** the enrollment challenge is created and completed within an authenticated session context valid under policy.
3. **Purpose binding:** evidence used for factor enrollment cannot be repurposed for sign-in, password reset, or approving other transactions.
4. **Authenticator binding:** the service verifies that the specific authenticator being enrolled genuinely satisfies the requirements for that authenticator type.
5. **Lifecycle binding:** states from pending verification to active, revoked, and audited remain consistent, leaving no bypass to activate unverified factors.

```mermaid
flowchart TD
    A["Authenticated session"] --> B{"Session still valid and meets assurance level?"}
    B -- "No" --> X["Require reauthentication / reject"]
    B -- "Yes" --> C["Create enrollment challenge"]
    C --> D["Bind account + session + purpose + expiry"]
    D --> E["Request proof from new authenticator"]
    E --> F{"Valid challenge and authenticator proof?"}
    F -- "No" --> Y["Reject / keep inactive state"]
    F -- "Yes" --> G["Re-check session, policy, state"]
    G --> H["Activate credential via atomic update"]
    H --> I["Notify and record audit"]
```

This diagram is a **logical model**. Depending on the method, a cryptographic challenge may differ from an OTP sent to a new channel. The common requirement is that the outcome is bound to **a service-verified enrollment context**, not merely client-supplied data.

## 4. Two Scenarios That Must Not Be Conflated

### 4.1. Enrolling the First Factor

When the user has no existing authenticator for reauthentication, the system must rely on a protected **account bootstrap flow**: who created the account, how the subject was verified, whether the invitation/bootstrap channel is trustworthy, and whether the bootstrap token is bound and single-use.

For example, an organization provisions an account for a new employee:

1. The organization creates an internal account.
2. The employee completes account onboarding/identity checks per policy.
3. The service issues a **scoped activation context** for that specific account.
4. The employee enrolls the first authenticator and proves control of it.
5. The service activates the credential and terminates the initial activation entitlement.

**Never treat username, employee ID, or date of birth as secrets sufficient for initial MFA enrollment.** An attacker knowing those details could race to enroll their own authenticator before the rightful owner.

### 4.2. Adding a Factor to an Active Account

Once an account already has a trusted authenticator, adding a new factor usually requires **reauthentication (step-up)** using a previously accepted authenticator, commensurate with risk.

For instance, a user already has a FIDO2 security key and wants to add another passkey. A web session signed in hours ago may suffice to read a profile page, yet **be insufficient to add a credential** if policy requires recent authentication.

Do not repurpose the initial bootstrap mechanism or an old invite code as an unlimited path for adding factors in the future.

### 4.3. Losing All Authenticators

When no existing factor can be used, you cannot simply ask the user to reauthenticate with the lost factor. This is **account recovery**, requiring evidence and procedures proportional to risk.

A "recovery" flow that accepts only an email or easily known personal details before enrolling a new factor can turn recovery into **the weakest link of the entire MFA system**.

## 5. What Properties Make a Session "Valid"?

An existing cookie/session token does not automatically qualify for enrolling authenticators. Evaluate at minimum:

| Condition | Verification Question |
| --- | --- |
| **Authenticated** | Does the session genuinely belong to a subject who completed an accepted authentication mechanism? |
| **Still valid** | Has it expired, logged out, been revoked, or been locked by policy? |
| **Right account** | Which account does the session represent? Does it differ from the account about to add a factor? |
| **Authentication recency** | How long ago did the most recent authentication occur? |
| **Assurance level** | Does the method just used meet requirements for factor management operations? |
| **Risk status** | Are there anomalous events, lost devices, credential changes, or suspected account takeover? |
| **Operation privilege** | Does this person have self-service factor rights, or must they go through an authorized workflow? |

A session can be valid for **reading data** yet **fail sensitive-operation policy**. In that case, prompt for step-up rather than automatically deleting the user's session or treating the account as fraudulent.

### When Should Reauthentication Be Required?

Common signals include:

- The session was created long ago without evidence of sufficiently recent authentication.
- The user recently changed their password or recovered the account.
- The device or access environment shows anomalous signs.
- About to add an authenticator capable of signing in without current factors.
- The user requests removal of **the last strong authenticator**.
- The account holds elevated privileges or is performing sensitive financial actions.

**No single "5-minute" or "15-minute" threshold fits all systems.** Thresholds and step-up methods should be selected according to risk and desired assurance.

## 6. Reauthentication Must Be Truly Independent of the New Authenticator

Suppose a user enters a new phone number to receive OTPs:

- Sending a code to the **new** number verifies that the requester **receives messages on the new number**.
- It **does not prove** the requester is authorized to bind that number to the existing account.

If the service simply sends an OTP to the new number and treats a matching code as sufficient to replace the recovery number, an adversary can attach their own number to a hijacked session.

Separate the two steps:

1. **Authority to modify the account:** reauthenticate/prove management authority via a previously trusted source.
2. **Control of the new channel:** verify the new number or authenticator through its corresponding mechanism.

Similarly, scanning a new TOTP QR code and entering a valid code proves someone holds the new secret. **It does not prove that person is the account owner** if the QR generation step was served to the wrong person.

### Step-Up Also Has Limits

Requiring an extra OTP may not stop an adversary who has already compromised the password, OTP, or device. Policies for high-risk accounts should consider **phishing-resistant** methods and device/session protection, alongside monitoring and alerts.

The key point is that **the assurance level of adding an authenticator must not be lower than the level the account must maintain without proper checks**.

## 7. Designing an Enrollment Challenge with Immutable Context

Each enrollment request should have an unpredictable identifier/challenge generated by a suitable cryptographic random source. The service manages **server-side state**, rather than merely sending details to the UI.

Example logical record:

```yaml
# Illustrative internal data, NOT a standard product schema.
enrollment_ref: "enr-example-2048"
account_ref: "acct-042"
session_ref: "sess-017"
purpose: "ADD_AUTHENTICATOR"
factor_type: "webauthn"
status: "PENDING"
created_at: "2026-01-01T10:00:00Z"
expires_at: "2026-01-01T10:05:00Z"
reauthentication_satisfied: true
proof_verified: false
```

References in this example **only illustrate relationships**. In real systems, the secret/random challenge must be securely generated; a public `enrollment_ref` should not be treated as sufficient to complete enrollment.

An enrollment request must be verified simultaneously against:

- **account_ref:** determined by the service from a trusted authentication context, never defaulted from a user-submitted field.
- **session_ref:** tied to a valid session or specific reauthentication proof.
- **purpose:** used solely for the authorized factor-addition action; never reused for other actions.
- **factor_type:** intended authenticator type to select the right verification protocol.
- **created_at/expires_at:** time-bounded, independent of browser clocks.
- **status:** unused, completed, cancelled, or expired state.
- **policy context:** service-verified authentication level and permissions.
- **proof state:** whether the new authenticator has properly proven control.

If the UI permits switching from account A to B mid-enrollment, the service must **cancel or re-verify** the context; never take a challenge from A and complete it for B.

### Do Not Rely Only on Having a CSRF Token

Cross-Site Request Forgery (CSRF) tokens are valuable, yet **they do not replace account/session binding, reauthentication, or proof-of-possession**. A request carrying a valid CSRF token can still be abused if the session is hijacked or the backend trusts an arbitrary `account_id`.

Conversely, a valid cryptographic challenge alone does not solve all CSRF risks if the UI allows initiating/altering account state via unintended requests. Both layers of defense must work together.

## 8. Step-by-Step Secure Enrollment Flow

This can be divided into **initiate -> verify -> activate**, never marking a factor active the moment the user clicks "Add."

```mermaid
sequenceDiagram
    participant U as Account Owner
    participant C as Browser / App
    participant S as Account Service
    participant A as New Authenticator
    U->>C: Select add authenticator
    C->>S: Request to start enrollment
    S->>S: Check session, account, permissions, and recency
    alt Reauthentication needed
        S-->>C: Prompt for reauthentication
        U->>C: Complete with currently trusted authenticator
        C->>S: Reauthentication proof
        S->>S: Verify and update context
    end
    S->>S: Create challenge bound to account/session/purpose
    S-->>C: Registration parameters for exact context
    C->>A: Request proof creation on new authenticator
    A-->>C: Registration proof
    C->>S: Complete enrollment for challenge
    S->>S: Verify proof + policy + state
    S->>S: Atomically activate credential
    S-->>C: Confirm success
    S-->>U: Notify via pre-registered trusted channel
```

### Step 1 — Start in a Trusted Session

The service identifies the account from **an authenticated session**. If the application supports account switching, every request must explicitly specify the current context in a server-verified manner.

If support staff are authorized to enroll on behalf of others, that is a **delegated administrative workflow** with distinct permissions, approvals, and auditing; never mix it with "user self-adding a factor."

### Step 2 — Perform Step-Up If Policy Requires

Check the timestamp and strength of the latest authentication; if insufficient, require reauthentication using a previously trusted method instead of inflating assurance solely because the user has a session.

### Step 3 — Create a Time-Limited Request

The service issues a fresh, unpredictable, time-bounded challenge linked to the account/session/purpose. Upon session termination, account switch, or expiration, the request must become invalid.

### Step 4 — Prove Control of the New Authenticator

This step varies by type: signature/attestation registration data in WebAuthn, a TOTP code generated from the new secret, or a confirmation code sent to the declared phone number.

### Step 5 — Verify and Write State

The service **re-checks** session, challenge, permissions, account state, and proof; only then does it transition the authenticator to `ACTIVE`.

### Step 6 — Alert and Lifecycle Management

Record an audit event, notify on a pre-trusted channel, and provide the ability to view/revoke authenticators. If unauthorized enrollment is detected, existing sessions must also be evaluated.

## 9. Verification Mechanisms by Authenticator Type

There is no single generic "check OTP" step for all authenticators. Each type requires its corresponding protocol and proof.

### 9.1. WebAuthn / Passkey / Security Key

In WebAuthn registration, the service generates registration options for **the exact relying party (RP) and account**. The authenticator creates a new credential and returns registration data; the service validates properties per protocol and policy requirements.

Important checks may include:

- `clientDataJSON.type` matches the expected registration ceremony (e.g., `webauthn.create`).
- Returned challenge matches the challenge issued by the service for the **pending context**.
- Origin and RP ID match the relying party configuration; related hashes/attributes are properly checked.
- Authenticator/credential data and public key are valid, using an accepted algorithm.
- User presence/user verification satisfies policy **when required**.
- Attestation/metadata is handled per policy, **not assumed mandatory or proof of enterprise device ownership**.
- Credential ID is not misbound, duplicated outside policy, or owned by another account without an explicitly designed workflow.

**Note:** the `user.id` and display name supplied in registration options cannot by themselves serve as proof of account management authority. **The account receiving the credential must be decided by the server from a valid enrollment context.**

A cryptographically/protocol-valid WebAuthn message does not necessarily prove the account holder **intended** to add the authenticator if a session was hijacked. Hence WebAuthn registration still needs reauthentication and lifecycle governance.

### 9.2. TOTP Apps

Typically, the service generates a new secret and delivers it to the authenticator via a protected provisioning flow (possibly as a QR code). After the user enters a valid code from the app:

1. The service verifies the code against the **pending secret**.
2. Cross-checks challenge and session; never uses another account's pending secret.
3. Ensures confirmation is valid only for an unexpired request.
4. Transitions the credential from `PENDING` to `ACTIVE`; never activates immediately upon QR generation.
5. Disallows reuse of the same proof per single-use policy while enforcing attempt limits.
6. Deletes/revokes incomplete secrets upon expiration or cancellation.

**A TOTP QR code contains a provisioning secret**, not a harmless instructional graphic. Never save QR images/secrets in logs, support tickets, or telemetry, and never assign the same secret to multiple users.

### 9.3. Phone Numbers Receiving Codes

The user enters a new number; the service sends a code to it. When the code is right, the service has proof that the enrollee **received a message via the declared number at the time of check**, within the channel's limitations.

It **does not prove**:

- The current account owner is the one who requested adding the number.
- The number has not been SIM swapped or forwarded.
- The recipient has the same legal identity as the account owner.
- SMS has become a phishing-resistant method.

Therefore, account management authority must be checked **before and independently of** confirming the new number. Enforce expiration, attempt limits, resend limits, and protect recovery number changes.

### 9.4. Push Methods

Push app enrollment typically must create **a link between an account and a specific app/device**, using a protected credential or response mechanism. Merely knowing a push token or receiving a notification is not necessarily strong proof of device control.

Verify that **the responding device is the exact device being enrolled**, protect the pairing flow, prevent replay, and control risks when a device is lost.

## 10. Enrollment Request State vs. Credential State

Separate **the state of an enrollment request** from **the state of a credential**.

### Enrollment Request States

| State | Meaning | Usable for Sign-In? |
| --- | --- | --- |
| `PENDING` | Started, awaiting proof | Not yet |
| `PROOF_VERIFIED` | Proof from new authenticator passed; other conditions not yet complete | Not yet |
| `COMPLETED` | Policy checked and binding finalized | Only once credential is ACTIVE |
| `EXPIRED` | Past time limit | No |
| `CANCELLED` | Cancelled by user/service | No |
| `REJECTED` | Failed conditions | No |

### Credential States

| State | Meaning |
| --- | --- |
| `PENDING` | Not yet allowed to serve as a sign-in authenticator |
| `ACTIVE` | Accepted by the service under current policy |
| `SUSPENDED` | Paused pending verification or investigation |
| `REVOKED` | No longer accepted by the verifier |
| `REPLACED` | Replaced via workflow; no longer retains implicit rights |

Separating these two state sets avoids the mistake "registration response received = authenticator active." A request might verify the authenticator yet **fail when re-checking session or permissions**; in that case, the credential must not be activated.

### Why Are Atomic Updates Necessary?

Two concurrent completion requests might target the same challenge, or a revocation request might run right during an activation request. The system must ensure:

- A challenge can be completed **only once**.
- A credential cannot be bound to two accounts outside an explicitly supported model.
- Revocation/lock actions cannot be accidentally overwritten by a stale enrollment request.
- The UI reports success only after critical state is durably persisted.

These controls typically require server-side transactions, compare-and-swap, or equivalent conditional data updates—not just a frontend flag.

## 11. An Illustrative Policy That Can Be Read and Tested

Example policy model for **self-adding a factor to an existing account**:

```yaml
# Illustrative data; NOT standard vendor configuration syntax.
operation: add_authenticator
requester:
  authenticated_session_required: true
  account_must_match_session: true
  recent_reauthentication_required: true
  accepted_assurance: "per-account-risk-policy"
enrollment:
  challenge_bound_to:
    - account
    - session
    - operation
    - factor_type
  challenge_lifetime_seconds: 300
  proof_of_new_authenticator_required: true
  single_use_completion: true
  atomic_activation: true
controls:
  verify_session_again_at_completion: true
  throttle_start_and_verify_attempts: true
  invalidate_on_logout_or_account_switch: true
  notify_preexisting_trusted_channel: true
  audit_enrollment_outcome: true
```

**`challenge_lifetime_seconds: 300` is purely a design example**, not a standard-mandated TTL for all authenticators. Real systems must select lifetimes and reauthentication methods based on risk, protocol, accessibility, and internal policy.

This table also **cannot replace protocol verification code**: WebAuthn, TOTP, and phone numbers must each be verified by their own dedicated mechanisms.

## 12. Pseudocode for an Enrollment Management Service

This pseudocode clarifies the order of security conditions, rather than providing a production implementation:

```text
START_ENROLLMENT(session, requested_factor_type):
    context = VERIFY_SESSION_ON_SERVER(session)
    REQUIRE context.authenticated
    REQUIRE context.account.active
    REQUIRE POLICY_ALLOWS(context.account, "ADD_AUTHENTICATOR")
    REQUIRE RECENT_ASSURANCE_SATISFIED(context, requested_factor_type)

    enrollment = CREATE_PENDING_ENROLLMENT(
        account_id = context.account.id,
        session_binding = context.session_id,
        purpose = "ADD_AUTHENTICATOR",
        factor_type = requested_factor_type,
        expiry = SERVER_DEFINED_DEADLINE,
        challenge = SECURE_RANDOM_CHALLENGE
    )

    RETURN ONLY_THE_REGISTRATION_OPTIONS_NEEDED(enrollment)


COMPLETE_ENROLLMENT(session, enrollment_ref, proof):
    context = VERIFY_SESSION_ON_SERVER(session)
    REQUIRE context.authenticated

    ATOMICALLY:
        enrollment = LOAD_AND_LOCK(enrollment_ref)
        REQUIRE enrollment.status == PENDING
        REQUIRE SERVER_NOW < enrollment.expiry
        REQUIRE enrollment.account_id == context.account.id
        REQUIRE enrollment.session_binding IS VALID_FOR(context)
        REQUIRE enrollment.purpose == "ADD_AUTHENTICATOR"
        REQUIRE POLICY_AND_RECENT_ASSURANCE_STILL_SATISFIED(context)
        REQUIRE VERIFY_NEW_AUTHENTICATOR_PROOF(enrollment, proof)
        REQUIRE CREDENTIAL_NOT_CONFLICTING_WITH_POLICY(proof)

        ACTIVATE_CREDENTIAL_FOR(enrollment.account_id)
        MARK_ENROLLMENT_COMPLETED(enrollment)

    RECORD_AUDIT_WITHOUT_SECRETS()
    NOTIFY_PREVIOUSLY_TRUSTED_CHANNEL()
    RETURN RESULT
```

**Never use an `account_id` from the request body to override `context.account.id`.** If an API allows administrators to enroll on someone else's behalf, it must have **a separate authorization branch** verifying both the operator and the target account.

In real implementations, proof verification may occur before the database transaction, provided **relevant state conditions are re-checked at commit time** to prevent races. Avoid holding long network calls inside database transactions arbitrarily; design to fit the data store and protocol.

## 13. Attack Vectors to Control

### 13.1. Account Mix-Up

Scenario:

1. The user is signed into account A and starts enrollment.
2. The browser switches to account B, or two tabs hold two accounts.
3. The client completes A's challenge but submits `account_id=B`.
4. If the server trusts field B instead of the enrollment context, the credential can be bound to the wrong account.

**Controls:** establish account binding server-side, disallow cross-account challenges, re-verify the session on completion, and invalidate requests when account context changes.

### 13.2. Session Hijacking

A stolen session cookie/token can give an attacker access to the MFA management UI. Requiring only "signed in" is insufficient if adding factors should be protected at a higher bar.

**Controls:** reauthentication/step-up, session cookie/token protection, session risk limits, independent alerts, and revocation upon anomaly detection.

**Limitation:** step-up does not completely solve cases where the adversary also controls the authenticator or device; defense in depth is required.

### 13.3. Session Fixation / Binding Failure

If a session identifier is not rotated, protected, or managed properly upon login/authentication elevation, an attacker may exploit a pre-known session or misbound step-up state.

**Controls:** secure session lifecycle management (including rotating session IDs at sensitive boundaries when appropriate), binding reauthentication state to the exact session, and preventing old challenges from applying to new sessions.

### 13.4. CSRF and Unintended Initiation

Another website might attempt to make a logged-in user's browser send requests altering account settings.

**Controls:** appropriate CSRF defenses, cookie attributes, architectural origin checks, and **step-up for factor addition**. A CSRF token alone is insufficient once the session or app is compromised.

### 13.5. Challenge or Response Replay

A previously valid enrollment response is re-submitted after the challenge has already completed, expired, or been cancelled.

**Controls:** fresh, sufficiently random, expiring, session/purpose-bound, **single-use** challenges with consistent state updates. For WebAuthn, validate challenge/origin/RP strictly per protocol.

### 13.6. Activating a Factor Without Proving Control

The system stores a TOTP secret or phone number as `ACTIVE` as soon as the user clicks "Add," before receiving a valid verification code.

**Controls:** separate `PENDING` from `ACTIVE`, enforce proof of the new authenticator, and automatically clean up expired pending records.

### 13.7. Recovery Paths Bypassing Valid Session Requirements

A support caller provides only a name and date of birth and asks to remove all MFA and add a new device.

**Controls:** authorized account recovery workflow, risk-appropriate identity verification, staff separation of duties, additional approval when needed, notifications, and auditing; never use public information as sole proof.

## 14. Handling Multiple Tabs, Multiple Devices, or Multiple Submissions

Real-world edge cases:

- Tab 1 starts passkey enrollment on account A.
- Tab 2 starts enrollment of another method.
- Tab 1 expires or is cancelled after the user switches accounts.
- A notification or authenticator response arrives late.
- The user clicks complete multiple times due to slow networking.

Policy should explicitly define:

1. How many pending enrollment requests can one account have?
2. Are concurrent requests independent, or does a new request cancel the older one?
3. When does switching accounts in a session invalidate challenges?
4. Are retries of the same request **idempotent** (returning a safe consistent response) or rejected?
5. At completion time, are permissions and account state re-checked?
6. If the same credential ID appears in two requests, how does policy resolve it?

No single "maximum one challenge system-wide" limit fits every product. However, **context must never be ambiguous**: results from request A must never accidentally activate a factor for request B.

### Protecting Against Misbinding via QR Codes

TOTP QR codes can be screenshotted and viewed on multiple devices. Anyone holding the secret can generate codes, so the service must ensure **the exact pending request** is confirmed. After enrollment finishes, seed-bearing QR codes must not linger in access history or logs.

For WebAuthn, credentials are created via the RP registration ceremony; still verify **the challenge of the right enrollment** and account state when receiving the result.

## 15. Federated Login and Multiple Account Systems

An enterprise application may rely on an **Identity Provider (IdP)** for authentication while storing factor settings in a dedicated service. In that case, clarify:

- **Who owns authenticator enrollment?** The IdP, the application service, or a centralized IAM platform?
- **What is the stable identity?** Use verified account references such as subject ID combined with the appropriate issuer, never arbitrarily relying on display email.
- **Does the application have sufficient data on recent authentication?** An active application session does not mean the IdP just reauthenticated.
- **Where are factor-addition requests initiated and completed?** Never forward an unverified assertion into credential write rights.
- **When an account is disabled at the IdP**, does the factor management service stop accepting changes?
- Could an **admin of tenant A** accidentally write credentials into tenant B if scoping is missing?

For example, the same email `user@example.test` might appear in two tenants or two identity providers. **Email cannot substitute for a verified account identifier in federated contexts.**

When using OIDC or another federated protocol, the service must properly validate tokens/assertions per protocol: issuer, audience, expiration, integrity, and applicable conditions. Even then, **enrollment policy must still be evaluated**—never assume "IdP signed in" grants factor-addition rights.

## 16. Notifications, Auditing, and Revocability

Once a new credential is activated, the user should have a way to review **which authenticators are bound to the account** and act when unexpected changes occur.

### Alerts via Pre-Existing Channels

Notifications may include:

- Event type: passkey added, TOTP enrolled, recovery number changed.
- Timestamp and enough context to recognize the action.
- How to check via the official app/channel if the user **did not perform it**.
- Quick steps to lock the account or report an unfamiliar authenticator.

**Never send alerts solely to the newly added channel**: if that channel belongs to an adversary, the real owner might never find out. Pre-trusted channels can also be compromised, so alerts are a **detection layer**, not sole authentication proof.

### Minimum Audit Logging

| Event | Minimum Required Data |
| --- | --- |
| Enrollment started | Account reference, session/challenge reference, authenticator type, timestamp |
| Reauthentication | Outcome, recency/assurance level as appropriate, no secrets stored |
| New authenticator verification | Proof type checked, outcome, safe rejection reason |
| Credential activation | Credential reference, target account, timestamp, operation source |
| Expiration/cancellation | Status reason and challenge reference |
| Revocation/replacement | Credential reference, actor/flow, and approval if applicable |
| Recovery | Channel/procedure, decision, approving subject, and related events |

**Never store** live OTPs, TOTP seeds, secret-bearing URIs/QRs, private keys, raw session cookies, recovery codes, or raw biometric data in logs.

For WebAuthn, credential IDs/public keys may need storage for verification; they are not private keys. Still, such metadata ties to the account and requires appropriate access controls.

## 17. Functional and Security Test Matrix

Test cases apply only to **authorized accounts and environments** using test authenticators; never collect other people's OTPs or recovery codes.

| Case | Scenario | Expected Result |
| --- | --- | --- |
| T01 | Valid session, freshly reauthenticated, valid new authenticator | Enrolled successfully for the right account |
| T02 | No active sign-in session | Cannot initiate or complete self-enrollment |
| T03 | Expired or revoked session | Credential cannot be activated |
| T04 | Valid session but insufficient auth recency | Prompts for reauthentication/step-up |
| T05 | Client tampers with `account_id` to target another account | Factor not bound to the other account |
| T06 | Completing account A's challenge inside session B | Rejected |
| T07 | Challenge for adding a factor submitted to another operation | Rejected for wrong purpose |
| T08 | Expired challenge | Can no longer activate |
| T09 | Enrollment response replayed after completion | Does not create a second credential or re-activate |
| T10 | Two concurrent completion requests | At most one valid commit; consistent state |
| T11 | TOTP enrolled without entering verification code | Secret remains pending; cannot sign in |
| T12 | Multiple wrong TOTP codes | Attempt-limited; does not auto-enable ACTIVE |
| T13 | New phone receives valid OTP but session lacks authority | Number not bound to account |
| T14 | WebAuthn response has mismatched challenge | Rejected per protocol |
| T15 | WebAuthn response has wrong RP/origin | Rejected per protocol |
| T16 | Policy requires UV but response lacks it | Enrollment rejected per policy |
| T17 | User switches accounts mid-enrollment | Old challenge does not apply to new account |
| T18 | User signs out and browser submits late response | Credential not activated |
| T19 | Authenticator added successfully | Audited and notified to existing trusted channel |
| T20 | Lost authenticator revoked | Verifier stops accepting that credential |
| T21 | Helpdesk attempts reset without sufficient authority/approval | Rejected and audit trail recorded |
| T22 | Account locked during enrollment | Commit/activation disallowed |
| T23 | Two tenants share the same display email | Credential bound to the right identity/tenant |
| T24 | Valid recovery when all factors are lost | Routed through dedicated procedure; no ad-hoc policy bypass |

**How to verify:** inspect credential state and verification service outcomes after the operation, rather than just looking at an "Added" banner in the UI. Test late arrivals, duplicates, context switches, and incomplete proof-of-possession cases.

## 18. Real-World Scenario: Detecting an Unauthorized Bound Factor

An employee receives a "New passkey added" notification, yet never enrolled any device.

**Preliminary analysis:**

1. Is a new credential actually `ACTIVE`, or is it only a `PENDING` request?
2. Which session initiated the request and what is that session's current state?
3. How and when was the reauthentication step performed?
4. Was the challenge bound to the exact account and authenticator type?
5. Were there concurrent changes to email, phone number, password, or recovery channels?
6. Are there other sessions/tokens or unusual business actions after the factor was added?

**Principled response:**

- Use official contact channels; never ask the user to send OTPs or secret-bearing QR codes.
- Restrict access or high-risk operations when warranted.
- Revoke the **unfamiliar credential at the verifier**, not just hide its display label.
- Evaluate revoking suspected compromised sessions/tokens.
- Inspect recovery channels and any privileges/resources exercised.
- Restore access to the rightful account owner via an appropriate verification workflow.
- Preserve audit evidence per policy and fix the exploited enrollment flaw.

**Changing the password alone may be insufficient** if the unfamiliar credential continues to be accepted by the verification system.

## 19. Pre-Implementation Design Checklist

- [ ] Clearly define who can **self-enroll** and who can **enroll on behalf of others** under delegated authority.
- [ ] Clearly distinguish **initial enrollment, adding an authenticator, and account recovery**.
- [ ] Service determines the account from trusted context, not a client-chosen account ID.
- [ ] Verify session validity and assurance/recency matching the action.
- [ ] Enforce risk-based reauthentication/step-up before adding or replacing factors.
- [ ] Fresh, expiring, single-use challenges bound to **account, session, purpose, and factor type**.
- [ ] Account switching, logout, cancellation, or expiration invalidates the corresponding context.
- [ ] New authenticator must prove control via **its own protocol**.
- [ ] Credentials stay `PENDING` until both proof and policy requirements pass.
- [ ] Credential activation and challenge consumption have concurrency/atomic controls.
- [ ] Include CSRF defenses, session lifecycle management, attempt throttling, and replay protection.
- [ ] WebAuthn verifies challenge, RP/origin, credential, and UV per policy.
- [ ] TOTP seeds/QRs are protected, never activated before confirmation, and never logged.
- [ ] New phone numbers are verified separately, yet **never use the code sent to the new number as account management authority**.
- [ ] Notify pre-trusted channels, maintain audit logs, and enable rapid revocation upon anomaly.
- [ ] Recovery/helpdesk paths cannot bypass self-enrollment controls.
- [ ] Test cross-account, cross-session, race, expiration, replay, logout, and tenant-switch scenarios.
- [ ] When an account is disabled, a credential is revoked, or a session is locked, stale requests cannot revive themselves.

## 20. Applied Exercises

**Exercise 1 — Draw the trust boundary.** Draw a diagram with user, web session, account management service, new authenticator, and credential store. Mark where the client could spoof data and where the server must decide the target account.

**Exercise 2 — Account mix-up.** Tab A is signed into a personal account, Tab B into a work account. An enrollment response from Tab A is sent within Tab B's context. State the data the server must bind and the expected outcome.

**Exercise 3 — Stale session.** A session signed in long ago can still read documents. The user wants to add a passkey. Describe criteria to decide whether step-up is needed and why a document-reading session does not grant factor-addition rights.

**Exercise 4 — TOTP.** Suppose a system generates a TOTP QR code and immediately marks the factor ACTIVE before the user scans it. Fix the state model and design the step proving control of the authenticator.

**Exercise 5 — Changing phone numbers.** Someone holding a stolen session wants to attach their own number to the account. The code sent to the new number validates. Explain why it must still be rejected and propose how to verify account management authority.

**Exercise 6 — WebAuthn.** List key properties the service checks upon receiving a registration response; explain why `user.id` inside options cannot substitute for account binding authority.

**Exercise 7 — Recovery.** A user loses all security keys. Design a flow re-granting enrollment capability with approval, time limits, auditing, and notifications—without demanding the user present the lost key.

**Exercise 8 — Race condition.** Two requests completing the same challenge hit two different nodes. State how the system ensures only one valid activation and prevents state overwrites.

**Exercise 9 — Incident response.** An unfamiliar authenticator became ACTIVE. Write an investigation checklist covering credentials, sessions, recovery channels, auditing, and business actions occurring after enrollment time.

**Exercise 10 — Testing.** Pick at least eight cases from Section 17, document preconditions, test actions, expected server state, and non-sensitive evidence to retain.

### Self-Assessment Questions

1. Why is adding an MFA factor an operation granting future access?
2. How does proving control of a new authenticator differ from authority to manage an account?
3. Does an existing session cookie automatically qualify for enrolling authenticators?
4. How does initial enrollment differ from additional enrollment and recovery?
5. Why must account ID be determined from trusted server-side context?
6. What attributes must be bound to an enrollment challenge?
7. Why should challenges be time-limited and single-use?
8. What risk arises from reauthenticating solely via a code sent to the new phone number itself?
9. When does a TOTP credential transition from PENDING to ACTIVE?
10. Should a WebAuthn response with the right challenge but wrong RP/origin be accepted?
11. Why does user verification on a new authenticator not prove the account holder authorized enrollment?
12. Are CSRF tokens and account/session binding interchangeable?
13. If a session is revoked mid-enrollment, how should a late response be handled?
14. Why must credential activation updates be atomic?
15. When an unfamiliar credential is found, is changing the password alone sufficient?
16. Why can display email cause misbinding in a multi-tenant system?

## 21. Key Takeaways

- **Factor enrollment is not just checking a device:** it binds a new sign-in capability to a properly identified account.
- **Two proofs must stay separate:** authority to manage the account and control of the new authenticator.
- **A session valid for routine work is not necessarily eligible to add MFA;** check recency, assurance level, permissions, and risk.
- **Challenges must be bound to account, session, purpose, and authenticator type;** expiration, context changes, or reuse must be rejected.
- **Credentials become ACTIVE only after both proof-of-possession and policy pass**, using durable, race-safe state updates.
- **WebAuthn, TOTP, and code-delivery channels have distinct verification steps**; never substitute a code from the new authenticator for authority over the existing account.
- **Notifications, auditing, revocation, and secure recovery** are indispensable parts of the MFA lifecycle, no matter how strong the authentication algorithm.
