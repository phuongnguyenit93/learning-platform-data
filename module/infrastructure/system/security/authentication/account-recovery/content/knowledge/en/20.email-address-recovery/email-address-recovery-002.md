# New email address proof — Proving control of the new email address

## 1. Objectives and scope

In the **Email Address Recovery** chapter of the **SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY** module, confirming a new email address is a step that protects the account recovery path. Users may lose their password, MFA, passkey, authentication device, or access to their old mailbox; the system needs to determine whether the replacement address can genuinely receive a challenge without handing the account over to anyone who can supply a mailbox.

This lesson focuses on **new email address proof**: collecting evidence that the party executing a transaction can receive and present back a secret sent to the new email address. This evidence must bind to the right account, the right recovery case, and the exact version of the proposed address.

After this lesson, readers will be able to:

- Distinguish email format validation, mail deliverability, mailbox control, and account recovery authority.
- Design a time-bounded email challenge lifecycle that resists reuse and address swapping.
- Handle resends, address edits, link scanners, and concurrent confirmations.
- Combine email evidence with risk assessment, requester verification, and session controls.

The states, data structures, endpoints, and time thresholds below are an **illustrative design** for the lesson. During implementation, tailor choices to the product's threat model and assurance level; they are not mandatory configurations for every system.

## 2. What does new email proof actually prove?

Suppose a user proposes `new.contact@example.net`. The system sends a secret solely to that address and receives the valid secret back. The conclusion that can be drawn is that the party presenting the secret had access to the mail-delivery path at the time of the challenge.

This conclusion has limits: the recipient might be using a shared mailbox, receiving forwarded mail, having the code phished, or operating a compromised mailbox. The system does not directly observe who is reading the message.

| Check | What the check supports | What remains unproven |
| --- | --- | --- |
| Syntax check | Address fits the format supported by the product | Mailbox exists or belongs to the requester |
| Mail routing check | Information exists to support mail delivery | Requester received the message |
| Provider reports delivered | Receiving infrastructure accepted the message per provider semantics | The right user read and consented to it |
| Presenting token sent to new email | Access to the challenge secret | Presenter is the old account owner |
| Verifying the recovery requester | Evidence linking the requester to the account per policy | New email has been checked |
| Approving email transition | Conditions for the change have been met | All old sessions or authenticators are safe |

NIST SP 800-63B-4 distinguishes address-confirmation codes from authentication operations: email is not used as an out-of-band authenticator under this standard, whereas address-confirmation codes and recovery codes belong to distinct processes. Thus, confirming a new email does not by itself create an MFA factor or a higher login assurance level. [NIST SP 800-63B-4, Sections 3.1.3 and 4.2](https://pages.nist.gov/800-63-4/sp800-63b.html)

In the system, express the concrete outcome:

```text
email_proof = {
    purpose: NEW_EMAIL_PROOF,
    recovery_case_id: rc_7,
    account_id: acc_42,
    candidate_revision: 3,
    destination: new.contact@example.net,
    verified_at: <server timestamp>
}
```

Do not merely store a `verified = true` flag on the recovery case and apply that flag to whatever email appears later.

## 3. Separate mailbox proof from account takeover authority

### 3.1. The mistake of creating a circular trust loop

A dangerous flow can unfold as follows:

1. An attacker enters the victim's username.
2. The attacker claims they no longer have access to the old email.
3. The system sends a code to a new email chosen by the attacker.
4. The attacker enters the right code.
5. The system switches the email and allows a password reset.

Every step of sending and verifying the code can work accurately, yet the system suffers account takeover. The secret was sent to an address supplied by the requester themselves; presenting that secret back proves no connection to the victim's account.

### 3.2. Two independent conditions

An address-transition decision requires at least two groups of evidence:

```text
Authorized to make changes on the account
    AND
Proved control of the exact new email
```

Authority to make changes can come from a session re-authenticated with a still-trusted authenticator, a previously established recovery code, or a recovery verification workflow accepted by the product. Evidence types and combinations must meet the account's assurance level.

If all authentication means are lost, the requester goes through a dedicated recovery branch. Do not default to using knowledge of a name, date of birth, or public details as a substitute condition. If sufficient independent evidence is unavailable, the case may be rejected or escalated to a controlled support workflow.

This lesson chooses the sequence: the case must meet initial eligibility criteria before a new-email challenge can be sent. An alternative design might verify the email first for communication purposes, yet must still prevent that email from becoming the sole basis for approving recovery.

### 3.3. The old email plays different roles

In a normal email change, the old email may still serve as a confirmation or alert channel. In recovery due to a lost mailbox, requiring a code from the old email would block legitimate users from proceeding.

Therefore, policy must clearly specify:

- Which evidence replaces conditions from the old email.
- Which old channels remain appropriate for sending alerts.
- When waiting or review by an authorized person is required.
- Which actions are prohibited until the case completes.

Do not automatically restore the old address upon dispute: that address may have been compromised or reassigned by its provider to someone else.

## 4. Invariants to preserve in the design

An invariant is a condition that must hold across every execution path, including during errors or concurrent requests.

1. **Pending address is separate from the active address.** Creating a challenge does not alter the email used for login, password resets, or recovery codes.
2. **Challenges are precisely scoped.** A challenge belongs to one tenant (if applicable), one account, one recovery case, one purpose, and one address revision.
3. **Changing the address invalidates prior evidence.** A code sent to A cannot verify B, even within the same case.
4. **Each secret is accepted at most once.** Two concurrent requests must not produce two successful consumptions.
5. **Expiration is checked at processing time.** It does not depend on whether a cleanup job has run.
6. **Recovery session permissions are restricted.** A session continuing the case does not implicitly gain permission to read account data or modify MFA.
7. **Email confirmation does not complete recovery.** The commit step runs separate policy and account-version checks.
8. **Confirmation outcomes do not have infinite validity.** At commit time, the proof must still lie within the validity window allowed by policy.

These invariants must be enforced in server-side data and update conditions. Merely disabling a button in the UI will not protect the corresponding APIs.

## 5. Accepting the new address and comparison policy

OWASP recommends maintaining a consistent canonicalization policy, storing both display and comparison values, normalizing the domain part, and exercising caution with provider-specific transformations. Local-parts have their own compatibility quirks, so transformations must be clearly defined in the identity architecture. [OWASP Email Validation and Verification](https://cheatsheetseries.owasp.org/cheatsheets/Email_Validation_and_Verification_Cheat_Sheet.html)

In the illustrative design, the server performs:

1. Check data type, length, and format using an appropriate library.
2. Strip or reject control characters, CR/LF, and data capable of causing mail header injection.
3. Explicitly decide whether internationalized addresses are supported; IDN domain handling must be consistent.
4. Store the delivery address and comparison key according to the same policy applied at registration, login, and recovery.
5. Display the accepted address for the user to inspect before sending.

Example:

```text
Input:          Linh.Recovery@Example.NET
Delivery addr:  Linh.Recovery@example.net
Comparison key: generated per published local-part policy
```

Do not strip dots or drop `+tag` suffixes for all providers automatically. Two strings that look similar or are treated as equivalent by one provider do not mean they must represent the same account system-wide.

If the product requires unique emails, define the uniqueness scope: global or per-tenant. Checking on input improves UX; a database unique constraint at commit time resolves concurrent races.

Do not automatically merge two accounts just because the requester receives mail at an email matching another account. Identity merging is a separate action with its own conditions.

Nor should an email be reserved indefinitely the moment an anonymous request is created. If a reservation mechanism exists, it needs short expiration, quotas, and revocation conditions to prevent mass address squatting.

## 6. Data model and states

### 6.1. Separate case, candidate address, and challenge

These can be organized into three entities:

| Entity | Core data | Purpose |
| --- | --- | --- |
| `RecoveryCase` | ID, account ID, tenant ID, state, expiration, recovery-authority proof, account version | Manage the entire recovery transaction |
| `EmailCandidate` | Case ID, revision, target address, comparison key, verification timestamp, proof expiration | Store a specific email proposal |
| `EmailChallenge` | ID, case ID, candidate revision, purpose, secret digest, generation, expiry, consumption state | Track a single secret issuance |

Fields typically needed for `EmailChallenge`:

```text
challenge_id
tenant_id
account_id
recovery_case_id
candidate_revision
purpose = NEW_EMAIL_PROOF
generation
secret_digest
issued_at
expires_at
consumed_at
revoked_at
failed_attempts
```

An email address is personal data. Read access controls, encryption at rest per threat model, and data retention limits must also apply to pending addresses. Unguessable IDs reduce enumeration risk, but do not replace case access control checks.

### 6.2. Two distinct lifecycles

Case states can be:

```mermaid
stateDiagram-v2
    [*] --> ELIGIBILITY_REVIEW
    ELIGIBILITY_REVIEW --> EMAIL_PENDING: Meets initial eligibility
    EMAIL_PENDING --> EMAIL_PROVED: Presents valid challenge
    EMAIL_PROVED --> EMAIL_PENDING: Address changed or proof too old
    EMAIL_PROVED --> POLICY_REVIEW: Evaluate transition conditions
    POLICY_REVIEW --> EMAIL_PENDING: Re-confirmation needed
    POLICY_REVIEW --> READY_TO_COMMIT: Evidence sufficient and wait elapsed
    READY_TO_COMMIT --> EMAIL_PENDING: Email proof no longer valid
    READY_TO_COMMIT --> COMPLETED: Commit succeeded
    COMPLETED --> [*]
```

From any non-terminal state, the case may also transition to `CANCELED`, `EXPIRED`, or `REJECTED` based on corresponding events. The diagram shows only the main path for readability.

Challenges have their own lifecycle:

```text
ACTIVE -> CONSUMED
ACTIVE -> REVOKED
ACTIVE -> effectively expired when server_now >= expires_at
```

An `EXPIRED` status field may be updated during cleanup, but validity is always computed against the current time. A new challenge after a resend action is a new record or generation.

## 7. Proposal verification flow

### Step 1: Establish recovery context

The server creates or resumes `RecoveryCase` after appropriate checks. A recovery session is a restricted capability, permitting only granted operations on that case.

A `case_id` string sent in a request is not proof of access rights. The server must validate the corresponding session or continuation credential and its expiration.

### Step 2: Accept candidate email

The user enters the new address. The server validates policy, creates `candidate_revision`, saves it in pending status, and keeps the active email unchanged.

If changing the candidate, the server simultaneously revokes old challenges and invalidates the proof of the prior revision.

### Step 3: Issue challenge

The server generates a random secret, stores its digest with binding scope, and sends mail to the address fetched from the candidate record. Do not accept a recipient address from a job payload or an unverified request.

### Step 4: User presents proof

The user enters the code or opens the confirmation page and actively submits confirmation. The server checks both the secret and the authority to continue the case.

If the user opens the email on another device, they can be instructed to enter the code into the original recovery screen. If cross-device handoff is supported, use a dedicated time-limited, scoped continuation mechanism; knowing `case_id` or receiving the new email must not automatically grant recovery authority on that device.

### Step 5: Consume challenge and record proof

Within one transaction, the server consumes the challenge and records proof for the exact revision. Failure in either step rolls back both consumption and recording.

### Step 6: Evaluate transition conditions

The system checks recovery authority, waiting periods if any, dispute alerts, account status, and age of the email proof. Re-confirmation may be required if review takes too long.

### Step 7: Commit and enforce access controls

Only when eligible does the system update the active email, apply session changes, and invalidate recovery grants that are no longer appropriate. Re-enrolling MFA or passkeys follows separate policies.

```mermaid
sequenceDiagram
    participant U as Requester
    participant R as Recovery Service
    participant D as Database
    participant M as New Mailbox
    U->>R: Propose email via recovery session
    R->>D: Save candidate and scoped challenge
    R->>M: Send confirmation secret
    M-->>U: Receive code or link
    U->>R: POST secret with case context
    R->>D: Verify, consume, and record proof atomically
    R-->>U: New email confirmed
    Note over U,R: Case must still meet recovery conditions
    U->>R: Request completion
    R->>D: Re-check policy and commit
```

## 8. Designing single-use secrets

### 8.1. Sufficiently long random tokens

OWASP specifies foundational properties for recovery tokens: generated with a cryptographic random generator, sufficiently unpredictable, stored securely, time-limited, and single-use. These are also an appropriate baseline when designing new-email proof challenges. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)

The Java example below only illustrates generating a **high-entropy token** and digest, not a full service:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;
import java.util.Base64;

public final class EmailProofSecrets {
    private static final SecureRandom RANDOM = new SecureRandom();

    public record IssuedSecret(String rawToken, byte[] digest) {}

    public static IssuedSecret issue() {
        byte[] randomBytes = new byte[32];
        RANDOM.nextBytes(randomBytes);

        String rawToken = Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(randomBytes);

        return new IssuedSecret(rawToken, digest(rawToken));
    }

    public static byte[] digest(String rawToken) {
        try {
            return MessageDigest.getInstance("SHA-256")
                    .digest(rawToken.getBytes(StandardCharsets.US_ASCII));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 unavailable", e);
        }
    }

    private EmailProofSecrets() {}
}
```

Thirty-two random bytes create a 256-bit secret space; the unpadded Base64URL representation of this byte length is 43 characters. The server validates length and character set before processing, avoiding arbitrary oversized inputs.

In this design:

- Only the digest is stored in the challenge table.
- The raw token is used to compose the email and does not appear in challenge-creation responses or logs.
- The server looks up the record by challenge ID and case context, then compares digests using a suitable secret comparison mechanism, such as `MessageDigest.isEqual`.
- Purpose, address, and revision are read from server-stored data, not taken from client-submitted fields to determine token meaning.

SHA-256 in the example is appropriate for high-entropy random secrets. It is not guidance for storing passwords or short codes.

### 8.2. If using manually entered codes

Short numeric codes are convenient when reading mail on a phone while performing recovery on a computer. They require stricter controls because the search space is much smaller.

With a uniformly random six-digit code, there are `10^6` possibilities. With only five independent guesses, the probability of guessing correctly is approximately:

```text
5 / 1,000,000 = 0.000005 = 0.0005%
```

This figure describes only a single challenge with truly bounded guess attempts. An attacker can increase their odds across multiple cases, multiple issuances, and multiple accounts. Do not treat the calculation above as proof that the system is secure.

To reduce offline guessing risk if the database leaks, short codes can be stored using HMAC with a key managed outside the database:

```text
code_digest = HMAC-SHA-256(
    server_key,
    encode(purpose, challenge_id, recovery_case_id,
           candidate_revision, destination_key, generation, code)
)
```

`encode` must have an unambiguous format, such as explicit length-prefixed fields. Store the key version to support key rotation; do not include the key in the challenge record.

HMAC does not replace online attempt limits. Multi-dimensional quotas are needed across challenge, case, account, target address, and request source. Resending must not reset the entire guessing budget of the case.

### 8.3. Token purposes must remain separate

A new-email confirmation token must not be accepted at endpoints for setting passwords, registering passkeys, removing MFA, or logging in.

If using JWTs, the signature only proves token integrity. A signature does not enforce single-use, does not automatically revoke when the address changes, and does not eliminate the need to store transaction state. For flows requiring revocation and atomic consumption, opaque tokens paired with server-side state usually express invariants more cleanly.

## 9. Atomic verification and concurrency handling

Validating a token in memory and updating data in separate transactions can introduce a reuse vulnerability.

Faulty example:

```text
if token_is_valid:
    set_email_proved()
    mark_token_consumed()
```

Two requests can simultaneously read `consumed_at = null` and both be treated as the first use.

### 9.1. Illustrative workflow with row locking

The pseudocode below outlines the steps within **a single database transaction**:

```text
verifyNewEmail(recoverySession, challengeId, presentedSecret):

    Authenticate recoverySession, verify CSRF if using cookies
    Validate request size/format and source rate limits

    BEGIN

    Lock RecoveryCase belonging to session via SELECT ... FOR UPDATE
    Lock current EmailCandidate
    Lock EmailChallenge by challengeId belonging to the exact case

    Read current time from authoritative time source

    Check:
        tenant/account/case match server context
        case is awaiting email and not expired
        case continuation authority is not revoked
        purpose == NEW_EMAIL_PROOF
        candidate_revision == current revision
        challenge is still the active generation
        consumed_at and revoked_at are both null
        now < expires_at
        challenge and case attempt budgets allow trying

    If secret does not match:
        atomically increment relevant failure counters
        revoke challenge if threshold reached
        record failure event without secrets
        COMMIT failure branch
        return appropriate error

    If secret matches:
        set consumed_at
        record proof for the exact revision and proof expiry
        transition case to EMAIL_PROVED
        revoke remaining challenges for this candidate
        write success/outbox events
        COMMIT

    Return verification result, do not issue login access token
```

A common pitfall is throwing an exception that causes the transaction to roll back the failure counter as well. If exceptions are used for control flow, ensure the branch saving the attempt count is committed as designed. Multi-dimensional budgets must also be enforced so switching challenges does not erase abuse history.

All operations—changing candidates, resending, cancelling a case, and consuming challenges—must use a consistent lock ordering, such as case first, then candidate, then challenge. This both protects consistency and reduces deadlocks.

Optimistic locking or conditional updates can replace pessimistic locks, but affected row counts must be checked. A consumption update affecting zero rows must not proceed to record proof.

### 9.2. Race between confirmation and email change

Suppose token `T1` was sent for revision 1, and then the user switches to revision 2.

- If the address-change operation commits first, `T1` must be rejected.
- If revision 1 confirmation commits first, the subsequent address-change operation must invalidate revision 1's proof.
- In either order, a proof for revision 2 created by `T1` must never exist.

A shared lock on the case or conditional version checks establish a deterministic order between the two operations.

### 9.3. Retries after lost responses

The server may commit successfully while the response is lost. If the client retries, the token must not be consumed a second time.

The system can return the current proof status to an authorized recovery session, or use an idempotency key bound to the same session and operation payload. Returning a stored outcome merely reads the prior processing result, rather than re-accepting the secret to grant new authority.

## 10. Expirations, resending, and changing the address

### 10.1. Different expirations serve different roles

| Expiration | Role |
| --- | --- |
| Challenge expiry | Limits the window to present the secret |
| Recovery session expiry | Limits the active window of the continuation context |
| Whole-case expiry | Limits the lifetime of the recovery transaction |
| Proof validity window | Prevents an overly stale confirmation from being used to commit |
| Pre-commit wait period | Creates a window for detection and risk handling when policy requires |

For example, a product might choose a 15-minute token TTL, a minimum 60-second resend cooldown, and a hard expiration for the entire case. These are illustrative values; verify against mail delivery latency, accessibility needs, and actual risk.

Do not equate waiting periods with token lifetimes. A token may already be consumed while the case awaits review. If the proof grows too old before commit is allowed, issue a new challenge to refresh the evidence rather than extending old tokens indefinitely.

### 10.2. Resending by generation

This lesson adopts the policy that **only the latest generation is valid**:

1. Check resend cooldown and rate limits.
2. Lock the case and verify the candidate has not changed.
3. Revoke the old challenge.
4. Increment the generation and generate a new secret.
5. Send the new message noting that previous codes are no longer usable.

Mail providers can deliver messages out of order. The UI must explain this and instruct users to use the most recent send request.

Resending must not extend the hard expiration of the case. If opening a new case is needed, it must be an explicit decision passing eligibility checks, not a side effect of the resend button.

### 10.3. Changing the address is not resending

Changing from `a@example.net` to `b@example.net` must create a new revision, revoke all challenges tied to A, and clear prior proof. If the case has entered a change-freeze stage, it may need to be cancelled or returned to review per policy.

Do not allow clients to modify the address field directly inside the confirmation request. The confirmation endpoint uses only the candidate address stored and bound on the server.

### 10.4. Mail delivery errors and transactions

Do not hold a database transaction open while calling the mail provider. One option is to save the challenge and delivery job via a transactional outbox.

If the outbox contains raw tokens or message bodies containing tokens, that payload is a secret: encrypt it, restrict permissions, enforce short retention, and exclude it from logs, uncontrolled dead-letter queues, and admin screens. Simply storing digests in the challenge table does not mean the overall system is free of raw token copies.

Mail-sending workers need to verify that the challenge has not been revoked and still has sufficient usable lifetime. Retrying the same job should deliver the same challenge; avoid accidentally creating a new generation on every retry. Expired tokens must not be automatically extended simply because a queue was slow.

## 11. Confirmation links, manual codes, and email scanners

### 11.1. GET must not alter verification state

Email protection infrastructure may visit links ahead of the user. Therefore:

```text
GET /recovery/new-email/confirm
    -> render page or instructions
    -> do not consume challenge
    -> do not switch active email

POST /recovery/new-email/proofs
    -> process proof after intentional user action
    -> require appropriate recovery context
```

The confirmation page should not automatically fire a POST right on page load. Using POST alone is also insufficient if the page triggers the action automatically or lacks session controls; intentional user action and case authorization must be preserved.

If the user has no recovery session on the device where they read mail, the page can instruct them to enter the code on the open recovery screen. Do not create a session with account-modification privileges solely from opening a link.

### 11.2. Limiting token leakage

OWASP notes using HTTPS, building URLs from a trusted domain rather than trusting the Host header directly, and limiting referrer leakage when using tokens in URLs. [OWASP Forgot Password Cheat Sheet, URL Tokens](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#url-tokens)

Applied to this design:

- Use a configured origin, e.g., `https://accounts.example.com`; return paths must be allowlisted or fixed.
- Do not embed analytics, ads, chat widgets, or tracking pixels on pages holding secrets.
- Disable click tracking on emails containing token links if supported by the provider.
- Configure `Referrer-Policy: no-referrer` and `Cache-Control: no-store` on sensitive responses.
- Redact tokens in reverse proxies, APM, error reporting, and request-body logs.
- After ingesting a token into a restricted context, redirect to a clean URL or replace the displayed URL where appropriate.

Tokens in query strings can leak into access logs and browser history. Tokens in URL fragments are not automatically sent to the server in HTTP requests, but JavaScript, extensions, and mail-client handling can still read them. Fragments do not replace page protections.

If both a code and a link are provided, do not accidentally create two independent secrets with two guessing budgets and two uses. They must either point to a single-consumption challenge or follow an explicit cross-revocation policy.

## 12. APIs and user experience

### 12.1. Illustrative API contract

The endpoints below all operate within the scope of a valid recovery session:

| Endpoint | Primary behavior | Controls required |
| --- | --- | --- |
| `PUT /recovery/cases/current/new-email` | Accept or replace candidate | Check authorization, increment revision, clear old proof |
| `POST /recovery/cases/current/new-email/challenges` | Issue or resend challenge | Cooldown, quotas, generation |
| `POST /recovery/cases/current/new-email/proofs` | Submit code or token | CSRF, expiration, atomic consumption |
| `GET /recovery/cases/current/status` | Read allowed progress | Do not leak account data outside session scope |
| `POST /recovery/cases/current/commit` | Complete when eligible | Policy, version, email uniqueness, session |

A proof request can look like:

```json
{
  "challengeId": "ch_opaque_random",
  "secret": "<token-or-code-received-by-email>"
}
```

The request does not need client-asserted `accountId`, `verified`, `purpose`, or `newEmail` to decide what is being verified. Even if routing IDs are passed, the server must still derive authority and scope from trusted data.

A successful response should reflect actual progress:

```json
{
  "emailProofStatus": "VERIFIED",
  "recoveryStatus": "POLICY_REVIEW",
  "nextAction": "WAIT_FOR_REVIEW"
}
```

Do not return a login access token simply because the proof endpoint succeeded.

### 12.2. Clear messaging without leaking accounts

Before possessing authorization to view a case, public responses must avoid revealing whether an account exists or which account owns the target email. Within an appropriately verified recovery context, more specific instructions can be provided while keeping data boundaries intact.

Example messages:

- Upon send: "If the request meets requirements, the system will send instructions to the address you just provided."
- When wrong or expired: "The code is invalid or no longer active. Check your most recent send request."
- When proof succeeds: "The new email address has been confirmed. The recovery request is still being processed."
- When session expires: "The recovery session has expired. Please continue using a supported recovery process."

Do not give outsiders a token-checking endpoint that exposes an account ID, full email, or privileged status of the account. Also avoid letting callers infer data from noticeable differences in response latency or error messages.

### 12.3. Email content should be bounded

Example message with a manual code:

```text
Subject: Confirm email address for recovery request

You are confirming this address for an account recovery request.

Confirmation code: <randomly generated code>
The code is valid for 15 minutes from issuance.

Enter the code on the recovery screen you are using.
Support staff will never ask you to read or send this code to them.

Confirming this address does not complete the recovery process.
If you did not make this request, please ignore this email.
```

The expiration stated in the email must match the actual server-side expiration. Do not put the real code in the subject line or attach personal data from the old account to an untrusted address.

A non-sensitive transaction reference code can be shown so users can distinguish multiple requests. Never use that reference code as a recovery secret.

## 13. Anti-abuse and limits of evidence

| Risk | Mitigation in design | Limitation to remember |
| --- | --- | --- |
| Guessing short codes | Multi-dimensional attempt limits, revoke upon threshold | IP-only rate limiting can be bypassed |
| Spam or email bombing | Cooldown, destination quota, account quota, cost controls | Senders can rotate sources and create multiple cases |
| Candidate email squatting | Short reservation TTL and required authorization | Unlimited anonymous reservation causes denial of service |
| CSRF swapping candidate | Appropriate CSRF and Origin checks when using cookies | POST and SameSite alone do not cover every model |
| Token theft from logs | Redact sensitive data at all layers | Clean challenge tables may still leave tokens in queues |
| Social engineering | Email clearly states purpose, asks not to share code | Users may still be tricked into forwarding secrets |
| Tenant or case swapping | Server-side binding and per-request auth checks | Random IDs are not authorization |
| Shared or compromised mailbox | Combine independent evidence and risk scoring | Receiving mail does not prove a single unique individual |

Do not lock the victim's normal login solely due to numerous anonymous recovery requests. Prioritize throttling the recovery flow or abusive sources while keeping a viable support path for legitimate users.

IP, location, new device, and change history are risk-evaluation signals. Do not treat IP as identity, nor force every step to keep the same IP since users may switch networks or browsers.

Disposable mailboxes, new domains, or shared addresses may need specific policies. Blocklists do not prove remaining addresses are safe and do not replace challenges.

SPF, DKIM, and DMARC help prevent spoofing of mail sent from the service's domain when properly configured and enforced. They do not prove the person submitting the code is the owner of the account being recovered.

## 14. From verified email to controlled transition

At commit time, the server needs to evaluate current conditions rather than trusting an old decision:

```text
can_commit =
    recovery_authorization_is_still_valid
    AND case_is_open_and_not_expired
    AND proof_matches_current_candidate_revision
    AND proof_is_recent_enough
    AND risk_policy_allows_commit
    AND required_wait_has_elapsed
    AND no_active_dispute_or_hold
    AND account_security_version_is_compatible
    AND email_uniqueness_constraint_can_be_satisfied
```

If the account is security-locked or the account owner updates details while the case is pending, `security_version` may change. Stale cases must be re-evaluated or invalidated per policy. Never let an old approval overwrite a newer security state.

Commit must update the email and case status within a single transaction. When external session systems or services exist, use a coordination mechanism with retries and corresponding access controls—such as incrementing `session_epoch` checked upon session issuance or use—and emit revocation events via an outbox.

If access tokens are verified completely offline without checking epoch or revocation, changing the email cannot immediately invalidate all old tokens. The architecture must define acceptable revocation latency and restrict sensitive actions during that window.

At recovery completion, policy must handle:

- The recovery session and continuation credentials of the completed case.
- Competing recovery requests and remaining recovery links.
- Old sessions and refresh tokens, especially when compromise is suspected.
- Password reset authority via the old email after transition.
- Re-enrolling MFA, passkeys, and recovery codes if evidence indicates they were leaked or lost.

Email confirmation does not implicitly permit deleting all authenticators. Replacing authenticators must be an explicitly authorized part of the recovery workflow.

Send alerts to appropriate pre-established notification channels, including the old email where still appropriate, and send outcome notices to the new email after commit. Alerts need a path to report suspicious activity. If a cancel or dispute function exists, it needs its own capability and policy; do not reuse the `NEW_EMAIL_PROOF` token.

## 15. Logging and operability

Events that can be recorded:

```text
NEW_EMAIL_CANDIDATE_SET
NEW_EMAIL_CHALLENGE_ISSUED
NEW_EMAIL_DELIVERY_FAILED
NEW_EMAIL_PROOF_REJECTED
NEW_EMAIL_PROVED
NEW_EMAIL_CHALLENGE_REVOKED
EMAIL_RECOVERY_COMMITTED
EMAIL_RECOVERY_CANCELED
```

Each event can contain correlation ID, case ID, candidate revision, generation, server timestamp, policy version, and internal reason code. Only authorized personnel may view the association with the account.

Do not log raw tokens, codes, cookies, recovery credentials, or full sensitive URLs. Full email addresses must be masked or protected based on specific investigative needs. If statistical correlation by address is needed, keyed HMAC is generally preferable to an unkeyed hash of predictable emails; the output remains linkable data and requires access controls.

Useful operational metrics include mail failure rate, delivery latency, pre-confirmation expiration rate, resend rate, throttling counts, and disputed case counts. Separate mail-provider failures from code-submission errors to avoid misinterpreting every failure as user error.

If the mail service experiences an outage, do not bypass the proof step. Display an appropriate status and offer a supported continuation path; never silently promote an unverified address to a trusted one.

## 16. End-to-end example and scenarios to verify

Linh lost access to her old email but still has a registered passkey. Product policy accepts verification via that passkey to proceed with changing the recovery channel.

1. Linh completes verification and receives a recovery session authorized solely for case `rc_7`.
2. Linh mistakenly enters `linh.recover@example.net`. The server creates revision 1 and challenge `ch_1`.
3. Linh corrects it to `linh.recovery@example.net`. The server creates revision 2 and revokes `ch_1`.
4. Someone at the mistyped address receives the code for `ch_1`. That code is no longer valid and grants no authority on the case.
5. Linh enters revision 2's code into the recovery screen. The server consumes the challenge and records proof for revision 2.
6. Policy evaluates commit conditions. The active email changes only after this step succeeds.
7. The system applies session policies, revokes used recovery grants, and sends notifications.

If Linh also lost her passkey and all established evidence, receiving mail at the new address completes only part of the case. The system must still resolve who has authority to recover the account.

The following scenarios verify invariants during implementation:

| Scenario | Expected outcome |
| --- | --- |
| Only new email present, no recovery-authority proof | Do not switch email or grant account access |
| Submit valid code for current candidate in valid case | Consume once, record proof for exact revision |
| Submit already-used code | Do not create a new consumption or authority |
| Two concurrent requests submit the same code | At most one consumption; the other reads status or is rejected per contract |
| Submit code from previous revision after editing address | Rejected |
| Use email token at password-reset endpoint | Rejected due to mismatched purpose and scope |
| Use challenge from another tenant or case | Rejected even if the secret matches |
| Submit code at or after expiration time | Rejected even if record has not been cleaned up |
| Resend to evade guessing limits | Case budget and related rate limits remain in effect |
| Scanner automatically opens link | Do not confirm or consume challenge via GET |
| Recovery session expired while email token remains valid | Do not auto-grant continuation; require context recovery per policy |
| Email claimed by another account while awaiting commit | Unique constraint prevents overwriting or merging |
| Approval takes longer than proof validity window | Require re-confirmation before commit |
| Proof transaction fails after attempting consumption | Roll back both consumption and proof, avoid partial success state |
| Success response lost | Retry produces no extra authority or side effects |
| Mail system outage | Keep candidate unverified, do not bypass controls |

The exit criterion for the **new email address proof** step is having still-valid evidence for the exact candidate address in the right case, with the challenge consumed in a controlled manner. Authority to switch the email and access the account continues to depend on the full recovery policy.
