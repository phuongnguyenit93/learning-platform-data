# Email link recovery flow

## 1. The role of email links in account recovery

**Email link recovery** is a flow that sends a link containing a secret token to the email address associated with an account. The recipient opens the link, proves access to the message, and performs the recovery step permitted by policy, such as resetting a password.

For example, An forgets their password but can still read their registered email. The system sends a time-limited link. After An confirms use of the link, the server verifies the token and allows setting a new password within a restricted recovery session.

The link is a **bearer credential**: anyone holding the token can exercise the permissions bound to that token, unless the system requires additional proof. Clicking the link demonstrates access to the token; it does not guarantee that the actor is the original account owner. The token may be forwarded, exposed, or located inside a compromised mailbox.

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, email is a channel that assists users who have lost a password, MFA, passkey, or authentication device. The level of privilege granted after verification must correspond to the action and risk. A password reset flow must not silently become a path to remove MFA or replace all passkeys.

After this lesson, learners should be able to describe a complete flow, determine when a token is consumed, handle resends and repeated link opens, and control data and sessions before completing recovery.

### Distinguishing from similar flows

| Flow | Input proof | Expected outcome |
|---|---|---|
| Email link recovery | Token received via associated email | Permission to perform a specific recovery action |
| Magic link sign-in | Sign-in token received via email | Sign-in session according to sign-in policy |
| Registration email verification | Token sent to the address to be verified | Record control of the address at the time of verification |
| Email OTP recovery | Code entered into an active flow | Proof for a designated recovery step |

Flows may share an email-sending component, but they must separate purpose and permissions. A registration email verification token must not be accepted at the password reset endpoint.

## 2. Components and trust boundaries

A typical design includes the following components:

- **Initiation interface:** receives the email or identifier entered by the user.
- **Recovery API:** validates the request, enforces policy, and manages recovery state.
- **Account and challenge store:** stores account relationships, contact channels, and token state.
- **Queue or outbox:** orchestrates email delivery, retries, and delivery failures.
- **Email delivery service:** transmits the message outside the system.
- **Link landing page:** receives the token and guides the user to confirm.
- **Change execution component:** sets the password or executes the authorized action.
- **Session and audit store:** revokes relevant permissions and records necessary events.

Email traverses infrastructure outside the application's direct control. Links may be pre-opened by anti-malware systems, previewed by mail clients, or rewritten by URL inspection services. You must not assume every HTTP request to the link is actively sent by the user themselves.

Three boundaries must be kept clear:

1. Knowing an email is only enough to request starting the process.
2. Possessing a valid token only grants permission for the exact purpose bound to the challenge.
3. Completing a sensitive action still requires satisfying account state, policy, and additional proof if required.

## 3. Flow overview from request to completion

```mermaid
sequenceDiagram
    participant U as User
    participant R as Recovery API
    participant D as State store
    participant E as Email service
    U->>R: Request recovery via email
    R->>R: Validate input and abuse limits
    R->>D: Create challenge if eligible
    R-->>U: Generic acceptance response
    R->>E: Send link to associated channel
    E-->>U: Instruction email
    U->>R: GET link landing page
    R-->>U: Confirmation page, no account changes yet
    U->>R: POST confirm token usage
    R->>D: Atomically consume token, create scoped grant
    R-->>U: Permitted recovery screen
    U->>R: POST recovery action
    R->>D: Re-verify, update, and consume grant
    R-->>U: Completion notice
    R->>E: Send security change notification
```

The diagram shows the logical steps. Email sending should be orchestrated asynchronously; the public response does not need to wait for the email to reach the inbox. Creating the challenge and recording the send job must have a consistency mechanism to avoid reporting acceptance while losing the job due to process termination.

The design in this lesson uses two different permission-bearing artifacts:

- **Email token:** single-use credential exchanged for a restricted recovery state.
- **Recovery grant:** temporary server-side permission to complete the exact recovery action.

This separation removes the token from the URL before the user enters a new password. It also forces the system to explicitly define the privileges of the recovery session rather than treating link opening as a full sign-in.

## 4. Step 1 — Accepting the request without disclosing the account

### 4.1. Generic response for valid input

```http
POST /recovery/email/requests
Content-Type: application/json

{"email":"an@example.test"}
```

```http
HTTP/1.1 202 Accepted
Cache-Control: no-store
Content-Type: application/json

{"message":"If the information matches, you will receive an email with recovery instructions."}
```

The response must not disclose whether an account exists, is locked, has MFA enabled, or whether an email was successfully sent. These branches need a similar response surface, including status codes, data fields, cookies, redirects, and resend endpoint behavior.

Format or length-limit errors based purely on the input itself may be reported. Do not return an "Email not registered" error after lookup. Timing differences must also be controlled; merely changing the message text is not enough to prevent account enumeration.

### 4.2. Server-side lookup and channel selection

Identifiers must be normalized under the same policy as registration and sign-in. Do not automatically strip dots or `+tag` parts from every email address, because these rules do not apply uniformly across all providers and can cause mis-mapping.

The server determines the eligible account and channel from stored data. Do not accept an `accountId` and send the link to an arbitrary `sendTo` provided by the requester. Anyone knowing an account identifier must not be allowed to choose where that account's token is sent.

Send instructions only when there is an account relationship and a channel satisfying policy. Do not send emails to every entered email address just to make two branches "look the same"; doing so creates spam and can mislead recipients.

Abuse limits should combine request source, submitted identifier, identified account once resolved, delivery channel, and service-wide budgets. Per-account limits must avoid becoming a way to lock real users out of recovery simply by repeatedly submitting requests.

## 5. Step 2 — Issuing the token and sending the link

### 5.1. Token properties

An email token must be unpredictable, time-limited, single-use, and bound to the right account, tenant if applicable, purpose, and challenge. Do not use an email, current timestamp, sequential number, or a UUID whose randomness source has not been evaluated as a recovery secret.

Example of generating an opaque token in Java:

```java
SecureRandom random = new SecureRandom();
byte[] tokenBytes = new byte[32];
random.nextBytes(tokenBytes);
String token = Base64.getUrlEncoder()
        .withoutPadding()
        .encodeToString(tokenBytes);
```

The code snippet illustrates using `java.security.SecureRandom` and `java.util.Base64`. With 32 random bytes, the token has 256 bits of random data; representation length does not equate to security if the generation source is predictable. The snippet illustrates only the generation step and does not include storage, authorization, or lifecycle control.

The challenge store typically stores a digest of the token for verification rather than storing the plaintext token. For a high-entropy random token like the example, a cryptographic hash can be used for matching; do not generalize this approach to short OTP codes or guessable emails. HMAC is an option when key management and risk models require it.

A conceptual record:

```text
EmailRecoveryChallenge
  challengeId
  accountId
  tenantId
  purpose                 // e.g. PASSWORD_RESET
  tokenDigest
  contactId
  contactVersion
  recoverySecurityVersion
  createdAt
  expiresAt
  state                   // ACTIVE, CONSUMED, REVOKED
  consumedAt
```

`contactVersion` and `recoverySecurityVersion` illustrate binding the challenge to the contact and security state at issuance. When the email is changed or an event requires invalidating prior privileges, the system updates the version or revokes the corresponding challenge.

Expiration is a decision based on risk and deliverability. For instance, a design might choose 15 minutes for an email token; this is an illustrative value, not the right lifetime for every system. Check expiration against server time at the moment of use.

### 5.2. Building the URL from trusted configuration

```text
https://accounts.example.test/recovery/email/continue?token=<opaque-token>
```

The link's origin must come from trusted environment configuration or a validated tenant mapping. Do not concatenate URLs directly from `Host`, `X-Forwarded-Host`, or parameters sent by the requester; misconfiguration can route the token to an attacker-controlled domain.

Use HTTPS only. Do not include email, password, or unnecessary account IDs in the URL. The post-recovery redirect destination must be a server-approved path; an arbitrary `returnUrl` can create an open redirect and send users to a phishing site.

### 5.3. Sending email and queue handling

The email should clearly state the service name, purpose, expiration time, instructions if recovery was not requested, and official support links. It must not contain the current password, recovery codes, or unrelated profile information.

Do not enable marketing click tracking on links carrying tokens. URL wrapping can pass the secret through additional services. Nor should a tracking pixel be used as verification that the user themselves read the message.

If using an outbox, the send job and the challenge must be recorded consistently. The sending component still needs access to the token to build the link; storing a digest in the challenge table does not eliminate this need. An encrypted outbox payload with restricted decryption privileges and very short retention can be used, followed by deleting the secret portion after processing. Do not copy plaintext tokens into logs, traces, or unprotected dead-letter queues.

Delivery retries should continue the same job in a controlled manner rather than creating unlimited new tokens each time the provider times out. The email service may receive the message even if the send response is lost, so duplicate delivery must be anticipated and idempotent handling designed at the appropriate level.

## 6. Step 3 — Opening the link without altering the account

### 6.1. GET only loads a safe page

A GET to the link must not set a password, remove MFA, open a full sign-in session, or consume the single-use token. Security scanners and preview features can execute GET before the user does.

The landing page may perform preliminary token checks to display instructions, but must not treat loading the page as sufficient proof to execute the action. The page needs an explicit confirmation step, such as a "Continue recovery" button, that sends a POST to the server.

Separating GET and POST prevents normal link loads from accidentally consuming the token. This is not a guarantee that no scanner can ever send a POST. If higher assurance is needed, additional proof or appropriate interaction bindings must be required; a simple button click does not replace authentication.

### 6.2. Reducing token leakage on the landing page

A token in the query string can enter browser history, reverse proxy logs, observability systems, and referrers. Layered protections must work together:

- Do not log query strings containing tokens at the gateway, application, APM, or error alerts.
- Apply `Cache-Control: no-store` and an appropriate referrer policy, such as `Referrer-Policy: no-referrer`.
- Restrict third-party resources, analytics, and session replay on the recovery page.
- Do not display the token in error messages or the browser console.
- After exchanging the token for a restricted grant, redirect to a clean URL without the token.

If choosing to pass the token via URL fragment and submit it with JavaScript, the token is absent from the initial HTTP request but can still leak through browser-side code, history, or observability tools. That option requires dedicated design and does not automatically solve all risks.

## 7. Step 4 — Exchanging the token for a restricted recovery grant

The user actively submits the confirmation POST. The server checks the token, challenge state, purpose, expiration, account, tenant, contact version, and security version. The account must still be eligible for that recovery type.

Confirmation must protect against CSRF and prevent unintended flows via appropriate design, such as server-side transaction state, anti-CSRF tokens, and request origin checks. If the user is signed in to another account, the interface must avoid implicitly applying the recovery result to the current session's account.

Do not simply read `state=ACTIVE` and then update in an unconditional statement. Two concurrent requests could both pass the read step. **Consuming the email token and creating the recovery grant must be atomic.**

Pseudocode for the transaction:

```text
BEGIN TRANSACTION
  account = lockAccountForRecovery(challenge.accountId)
  challenge = lockChallengeByDigest(digest(submittedToken))

  require challenge exists
  require challenge.state == ACTIVE
  require serverNow < challenge.expiresAt
  require challenge.purpose == requestedPurpose
  require challenge belongs to expected tenant
  require contact and security versions are still valid
  require account policy permits this recovery step

  mark challenge CONSUMED
  create one short-lived recovery grant bound to:
      accountId, tenantId, purpose, challengeId, securityVersion
COMMIT
```

This pseudocode describes the conditions to enforce. Actual implementation must define a consistent lock ordering; an initial lookup to find the account must not substitute for re-checking the challenge inside the transaction. Conditional updates or equivalent concurrency mechanisms can be used to ensure only one state transition succeeds.

In this design, once the token is consumed, reopening the same link does not create another grant. If the success response is lost, a continuation policy based on a grant securely bound to the browser or guidance to request a new link is needed. Do not create multiple grants simply because the client retried.

The recovery grant can be referenced by a `Secure`, `HttpOnly` cookie with an appropriate `SameSite` policy and narrow path. The server must still enforce authorization and CSRF protection for the final action; cookie attributes alone do not solve every attack scenario.

The grant must not grant permission to read the entire profile, change email, remove all factors, or call regular APIs. For example, `purpose=PASSWORD_RESET` only opens the ability to reset the password under policy. If An has also lost MFA, the flow must evaluate conditions to remove or replace MFA separately.

Hard binding to IP or requiring the email to always be opened on the same device can break legitimate experiences, as users often request on a computer and read email on a phone. Device-switching policy, risk level, and additional proof must be clearly defined; do not treat an IP address as the user's identity.

## 8. Step 5 — Performing the action and closing the recovery grant

When the user submits a new password, the server re-checks the grant: unused, unexpired, right account, right purpose, and still valid against current security state. Do not trust an account identifier sent by the browser instead of the account bound inside the grant.

For password reset, the logical flow includes:

1. Validate the input against password policy and compute the password hash using an appropriate mechanism.
2. Inside a concurrency-protected transaction, re-verify the grant and account state, update the password, consume the grant, invalidate related recovery permissions per policy, and write a durable security event.
3. Orchestrate revocation of related sessions and send a change notification via a reliable mechanism.
4. Return the completion result, clear browser-side recovery state, and direct the user to the sign-in step per policy.

If the session store and account data reside in separate systems, do not assume a single database transaction can update everything atomically. A security version checked when issuing or using sessions can be combined with events/outbox and retries for revocation operations. The design must specify the latency window and how old sessions are prevented from continuing to pass checks.

Revoking refresh tokens does not necessarily invalidate already-issued access tokens immediately if verifiers only check signature and expiration. The revocation policy must account for how access tokens are verified, their lifetime, and version data or revocation lists if used.

Do not automatically grant a full sign-in just because the password change succeeded. If the product permits an alternative continuation path, it must be a deliberate decision matching the achieved verification level and active MFA requirements.

Password reset must not by default delete MFA, passkeys, or all access keys. Those operations have their own purposes and conditions. After success, the notification email must not contain the new password or a reusable token; it provides instructions on what to do if the recipient did not perform the change.

Post-update notification delivery failures should be retried and monitored. Do not roll back the changed password merely because the email provider temporarily errored, nor allow reusing a consumed grant to retry the update.

## 9. Lifecycle, resends, and race cases

### 9.1. Distinguishing tokens and grants

| Object | Usable state | Privilege-ending event |
|---|---|---|
| Email challenge | `ACTIVE` and unexpired, related state still valid | Successfully exchanged for grant, revoked, or expired |
| Recovery grant | `ACTIVE` and unexpired, matching purpose and security version | Action completed, revoked, or expired |
| Recovery request | Can track internal progress | Completed, canceled, or allowed time elapsed |

Expiration can be inferred from `expiresAt` even if the cleanup job has not run yet. Do not wait for a background job to flip the state to `EXPIRED` before rejecting an old token.

### 9.2. Resending is not just sending another email

It must be clearly decided whether a resend redelivers the same still-valid challenge or issues a new challenge. Both require rate limits and caps on still-usable challenges. Do not let a resend action indefinitely extend the lifetime of an old token.

If choosing a new link to replace the old link, the UI should instruct the user to use the latest email and account for out-of-order email delivery. If multiple challenges are allowed within limits, upon successful recovery all related challenges and grants must be invalidated per policy.

Do not let an arbitrary unverified request invalidate all grants that a real user is actively using. An attacker could repeatedly request resends to disrupt recovery. Issuance, replacement, and revocation policies must distinguish unverified new requests from confirmed security changes.

### 9.3. Cases requiring explicit handling

| Scenario | Appropriate behavior |
|---|---|
| Invalid, expired, used, or revoked token | Grant no privileges; message contains no account data and provides instructions to start over |
| Two concurrent POSTs exchanging the same token | Only one consumption and one grant created |
| Two POSTs completing with the same grant | Only one change accepted; retry creates no new privilege |
| Email changed after issuance | Old challenge rejected per channel relationship or bound version |
| Account blocked from recovery while user is entering password | Re-check before updating, do not rely on stale decision |
| Scanner opens GET before user | Do not alter account and do not consume token |
| Email arrives after token expiration | Explain how to request a new link; do not silently skip expiration check |
| User no longer has access to email | Switch to an alternative verification method; do not allow entering a new email to receive a token for the old account |

## 10. Key risks and controls

| Risk | Why it can occur | Control in the flow |
|---|---|---|
| Account enumeration | Differing responses or latency | Generic messages, checking side channels, abuse limits |
| Mailbox compromise | Attacker receives valid link | Scoped privileges, risk assessment, and additional proof for high-assurance actions |
| Token guessing | Short or predictably generated secrets | CSPRNG, adequate entropy, expiration, and attempt limits |
| Token leakage | URL, referrer, logs, tracking, or email forwarding | Data minimization, landing page controls, log filtering, and managing data recipients |
| URL pointing to fake domain | Using untrusted headers or parameters to build link | Trusted configured origin, controlled tenant mapping |
| Token reuse | Checking without atomic consumption | Conditional state transition and grant issuance in the same transaction |
| Purpose or account confusion | Endpoint accepts wrong token type or trusts client `accountId` | Bind purpose, tenant, account, and verify server-side |
| Disrupting experience via resends | Unlimited issuance or invalidating active privileges | Send budgets, clear replacement policy, and limiting impact of unverified requests |
| Old sessions remain active after recovery | Revocation does not cover how session tokens are checked | Design refresh/access token revocation and security versions per actual architecture |

Transport encryption, mailbox protection, and email delivery configuration reduce risk but do not replace application authorization controls. A delivered message also does not prove that the user themselves read it or performed the action.

## 11. Example evaluation of an insecure design

Suppose a system exhibits the following behavior:

```text
POST /forgot-password
  return 404 if email does not exist
  create token = currentTimeMillis + accountId
  build URL from request Host

GET /reset?token=...
  mark token used
  create full sign-in session
  allow changing password and disabling MFA
```

This design has multiple independent attack paths. The `404` response enables account enumeration; the token has a predictable structure; the URL from the header can be misdirected; GET has security side effects so scanners can consume the token; and a full session plus MFA-disabling privilege exceeds the available proof.

A sound fix uses a generic acceptance response, a random token bound to challenge and purpose, a URL with a trusted origin, GET only loading the page, POST atomically exchanging the token for a restricted grant, and completion POST re-checking privileges. The MFA-disabling workflow requires separate evaluation. Completion outcomes must include managing related sessions and change notifications.

Design test cases should include invalid/expired/used tokens, two concurrent requests, email changed mid-flow, mail provider timeout, duplicate mail delivery, opening on another device, CSRF, and verifying that queries containing tokens do not appear in observability systems.

## 12. Applied exercise

An has an MFA-enabled account, forgot their password, and lost their phone. An still has access to their mailbox, submits the request on a computer, and opens the link on a borrowed phone. An email scanner already opened GET beforehand; another older email is still sitting in the mailbox.

Describe how the system handles each step and answer:

1. May the scanner's GET consume the token or grant a full session?
2. What constraints must the confirmation POST check, and how should it behave if two requests arrive simultaneously?
3. Does a password reset grant allow removing MFA? If An lost MFA, what policy must the next step rely on?
4. How does resending affect the old email and the grant the user is currently operating with?
5. After the password is updated, what does the system do with the grant, other recovery tokens, sign-in sessions, and security notifications?

A complete approach must keep request intake, proving token usability, and granting permission to execute the action separate. The security of email link recovery lies in the entire chain of state transitions and authorization checks, from receiving the identifier to closing all temporary recovery privileges.
