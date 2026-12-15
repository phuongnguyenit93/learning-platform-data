# Email address change reversal — Reversing an email address change

In the **Email Address Recovery** chapter of the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, **email address change reversal** is the process of handling an email change that has already occurred but is disputed by the account owner or needs to be undone. The goal is to return the contact channel to an authorized state while preventing the party who made the unauthorized change from retaining control of the account.

An email can serve as a notification address, login identifier, and channel for receiving password recovery tokens. Therefore, reversing an email is not merely editing a string in a profile. If sessions, reset tokens, or authentication factors created by the attacker remain usable, the system has not safely restored control.

This lesson constructs a reference design for an application managing an account's primary email within a tenant. Time windows, evidence levels, and account restriction rules are product policy decisions; they are not mandatory configurations for every system. For accounts managed by an IdP or organizational directory, changes must be performed at the authoritative source.

## 1. Distinguish cancelling a request, reversing a change, and remediating compromise

Suppose an account has primary email `an@example.com`, and later requests a switch to `new@example.net`.

| Operation | Input state | Direct outcome |
|---|---|---|
| Cancel email change request | New email still awaiting confirmation or application | Close the request; primary email has not changed |
| Reverse email change | New email has already become primary email | Create a controlled compensating change to return primary email to an authorized historical address |
| Remediate compromised account | Signs that sessions or credentials were compromised | Isolate access, handle credentials, and review related changes |
| Fix mistyped email | Legitimate user actively corrects information | Execute appropriate email-change workflow, do not implicitly use incident-response powers |

Cancelling a pending request does not need to "restore" the old email because it is still the primary email. Conversely, once a change has applied, reset emails, sessions, and authorization decisions may already rely on the new email.

Do not implement an endpoint such as:

~~~http
POST /account/restore-email

{
  "accountId": "any account",
  "oldEmail": "address chosen by caller"
}
~~~

The server must derive the account and target email from trusted change history. Callers must never choose a new address and ask to treat it as the "old email."

A successful reversal creates a **new revision**, rather than rolling revision numbers back into the past:

~~~text
revision 17: an@example.com
revision 18: new@example.net        -- disputed change
revision 19: an@example.com         -- compensating change after verification
~~~

History at revision 18 is retained per data retention policy. Tokens bound to revision 17 or 18 do not automatically come back to life merely because the email string at revision 19 matches revision 17.

## 2. Threat model and what cannot be inferred from the old email

### 2.1. Scenarios to anticipate

- An attacker captures a session and switches the email to their mailbox.
- An attacker resets the password via the new email before the account owner reads the alert.
- A user legitimately changed their email because their old mailbox was compromised; the person holding the old mailbox clicks the reversal link.
- A former company address or expired domain is reassigned to someone else.
- An incident-report link is forwarded, appears in logs, or is opened by email inspection software.
- An attacker performs consecutive email changes so the first alert link no longer points to the current change.
- A support agent is social-engineered into changing an email without verifying sufficient authority.
- Two confirmation, reversal, or password-reset requests run concurrently on different instances.

Receiving mail at the old email proves mailbox access at that moment within limited scope. It does not prove the recipient is the account owner, nor does it prove the mailbox has not been compromised.

### 2.2. Separate objection authority from recovery authority

Define separate business permissions:

~~~text
REPORT_EMAIL_CHANGE:
  Report a specific change as suspicious.

CANCEL_PENDING_EMAIL_CHANGE:
  Cancel an unapplied request per policy.

REVERSE_EMAIL_CHANGE:
  Return primary email to the exact re-verified historical address.

SECURE_COMPROMISED_ACCOUNT:
  Handle sessions, password, MFA, passkeys, and related access rights.
~~~

An incident-report token does not inherently carry all four permissions. In the reference design, the link sent to the old email allows opening a bounded objection workflow; reversing the email requires additional evidence commensurate with risk.

Products may allow a verified incident-report token to trigger a safe restriction, such as temporarily blocking recovery-factor changes. That remains an authority susceptible to abuse for disruption. Scope limits, deduplication, and a resolution path with strong evidence are needed.

Do not lock an account simply because someone entered an email into a "my email was changed" form. An unverified public report must never create the power to disable someone else's account.

## 3. Design the email-change flow before needing reversal

Reversibility depends on data recorded during the initial change. If a system stores only the current email, knowing exactly which event needs reversing becomes much harder.

An email-change flow should clearly define:

1. Who may request a change, whether re-authentication is required, and with which factors.
2. Storing the new email in a pending state, not automatically making it a recovery channel.
3. How control of the new email is confirmed.
4. Notifications to the current email and established independent channels, if any.
5. Application conditions, waiting periods, and policies for high-risk accounts.
6. Historical data, versioning, and authority to report anomalous changes.

OWASP presents the email-change workflow with re-authentication, pending new address, and notifications or confirmations depending on MFA presence. This forms the basis for designing unauthorized-change handling, not a rule that every alert email must carry automatic email-reversal authority. [OWASP Authentication — Changing a User’s Registered Email Address](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#changing-a-users-registered-email-address).

The old email may be retained as historical data or an alert destination for a finite period. This **does not mean** it remains a login email or password-reset destination. Roles must be represented separately.

If email is also a username, synchronize login-identifier changes per policy. Do not leave a login alias or reset alias on the old email simply because the backend keeps it for investigation.

## 4. Change states and incident-handling states

### 4.1. Lifecycle of an email change

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: Change requested
    PENDING --> CANCELLED: Cancelled before applying
    PENDING --> EXPIRED: Confirmation expired
    PENDING --> APPLIED: Eligible and committed
    APPLIED --> REVERSED: Compensating change committed
    APPLIED --> SUPERSEDED: Subsequent change occurred
    APPLIED --> CLOSED: Automatic reversal window closed
    CANCELLED --> [*]
    EXPIRED --> [*]
    REVERSED --> [*]
    SUPERSEDED --> [*]
    CLOSED --> [*]
~~~

`CLOSED` only means self-service reversal no longer applies to that event. It does not assert the original change was legitimate and does not block accepting incident reports.

Do not move a `REVERSED` record back to `APPLIED` to "retry." If changing the email again is needed, create a new event with fresh authorization and verification.

### 4.2. An incident case is a separate entity

A case can have states:

~~~text
REPORTED -> AWAITING_EVIDENCE -> READY_FOR_REVERSAL
READY_FOR_REVERSAL -> REVERSED_ACCESS_RESTRICTED -> RESOLVED

REPORTED or AWAITING_EVIDENCE -> REJECTED / MANUAL_REVIEW
~~~

A change already superseded by another change may no longer qualify for direct reversal, yet reports about it still hold investigative value.

Example:

~~~text
A -> B -> C

The alert link for A -> B must not silently revert C back to A.
Yet B -> C must also not erase anomaly signals from A -> B.
~~~

In a simple design, only the current event is eligible for automatic reversal. Evidence-backed reports on earlier events enter the case to examine the chain of changes and consider safe restrictions. If reversing an entire chain is desired, explicitly define the restore point, authority, and compensable changes; do not infer them from an old token.

## 5. Data to retain and invariants

### 5.1. Reference data model

| Entity | Core data | Meaning |
|---|---|---|
| `account_security` | `account_id`, `tenant_id`, `security_epoch`, `recovery_version`, `recovery_state` | Authoritative source for access rights and recovery state |
| `primary_email` | `account_id`, `binding_id`, email, `revision`, verification status | Current primary email |
| `email_change` | `change_id`, account, tenant, before/after binding, before/after email, before/after revision, timestamp, state | Exact history of a change |
| `email_change_report_token` | token digest, `change_id`, purpose, audience, expiry, status | Authority to object to a specific event |
| `email_reversal_grant` | digest, change, account, tenant, expected revision/epoch, context, expiry, usage | Restricted, eligibility-checked reversal authority |
| `recovery_evidence` | evidence type, scope, timestamp, policy version, usage status | Server-side verification outcome |
| `security_incident` | account, root event, state, active restrictions | Coordinates incident handling |
| `security_event`, `notification_outbox` | event ID, version, minimal payload | Audit and post-commit notification delivery |

Tables describe only data responsibilities, not a complete SQL schema. Foreign keys, tenant checks, unique constraints, and corresponding access policies are needed.

Historical emails are personal data. Retain them only for a purposeful duration, restrict viewer access, and encrypt as appropriate to the threat model. Audit logs use internal references rather than copying every address into logs.

### 5.2. Critical invariants

- Tokens and grants always bind to an immutable `account_id`, tenant, event, and purpose.
- The address to restore is drawn from authoritative history.
- Each change has at most one committed reversal outcome.
- Compensating changes increment revisions and security versions.
- Never issue a full login session solely from a valid objection link.
- Revoked emails or credentials must not regain authority merely by reading history.
- A token's effect takes place only after checking current state inside a transaction.
- The system does not report account protection complete while access paths remain unhandled per policy.

If the product requires unique emails within a tenant, an enforceable constraint is required at the data store. Checking "email available" before a transaction is insufficient to prevent another account from claiming that address immediately after the check.

Email normalization rules must align with registration and login. Do not strip `+tag` or dots based on an assumption that all providers treat them identically.

## 6. Report tokens, reversal grants, and confirmation pages

### 6.1. Bindings and expirations

An opaque token can be generated from 32 cryptographically random bytes. This is an illustrative choice with a large enough search space; never use `change_id`, timestamps, or Base64-encoded emails as secrets.

For high-entropy tokens, a domain-separated digest can be stored:

~~~text
digest = SHA-256(encode_with_lengths(
  "email-change-report/v1",
  token_secret
))
~~~

Short tokens like OTPs have a different guessing threat model and verifier storage; do not mechanically apply long-token storage to multi-digit codes.

The server record defines:

~~~text
purpose = REPORT_EMAIL_CHANGE
audience = account-recovery
account_id, tenant_id, change_id
issued_at, expires_at
consumed_at or revoked_at
policy_version
~~~

The `REVERSE_EMAIL_CHANGE` grant is a separate secret, issued after eligible verification steps and additionally bound to revision, epoch, evidence, and workflow context. Never reuse a new-email confirmation nonce as a reversal grant.

OWASP recommends recovery tokens be cryptographically random, sufficiently long, securely stored, time-limited, and invalidated after use. This lesson applies those properties to tokens handling email changes; business authorities for each token are defined by the design here. [OWASP Forgot Password — General Security Practices](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#general-security-practices).

The report window, grant lifetime, and email-change delay are three distinct concepts. For example, a product might allow incident reporting for 24 hours while an execution grant lives only 5 minutes after verification. These numbers are examples, not standards.

Resends must not extend the incident-report window indefinitely. When replacing tokens, manage generations and invalidate old ones per the published contract.

### 6.2. Do not modify account state via GET

Email scanners, previewers, and anti-phishing engines can open links. Therefore:

~~~http
GET /recovery/email-change?token=<secret>
~~~

serves only a minimal instruction page. It does not automatically reverse the email, revoke sessions, consume the token, or record a "not me" decision.

Users must perform an intentional action on the page and, when required by policy, complete independent verification. When using context cookies, enforce CSRF protection, appropriate origin validation, and framing protections. Switching to POST alone does not prove the operator is the account owner.

An incident-report token can be atomically exchanged for a restricted case/context after a valid POST. The token is consumed only when its authorized effect commits. If that effect is opening a case, it must not be interpreted as sufficient proof to reverse the email.

This context only permits continuing recovery; it must not read the entire profile, perform transactions, or bypass MFA.

### 6.3. Protect secrets in links

Use HTTPS and a trusted configured origin to build links. Never pull directly from a client-controlled `Host` header or arbitrary `returnUrl` to host tokens. OWASP details risks of building reset URLs from Host headers and recommends restricting trusted destinations. [OWASP Forgot Password — URL Tokens](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#url-tokens).

Pages receiving secrets should set:

~~~http
Cache-Control: no-store
Referrer-Policy: no-referrer
~~~

Avoid analytics, session replay, and third-party scripts on recovery pages. Redact tokens from access logs, reverse proxies, APM, and traces right at ingress; page headers cannot erase a token already written to logs earlier.

Redirect to a clean URL after an appropriate processing step. Changing the URL does not replace single-use enforcement, context binding, or log controls.

## 7. Selecting evidence to reverse an email

### 7.1. Evidence must fit the disputed event

| Evidence or signal | What it can support | Limitations |
|---|---|---|
| Alert token sent to old email | Notification access tied to a change | Mailbox may be compromised or reassigned |
| Fresh challenge sent to exact historical email | Current control of the address to restore | Does not prove account ownership on its own |
| Passkey or MFA registered before the event | Independent evidence if factor remains trustworthy | Must verify provenance, revocation status, and policy |
| Current password | Partial verification where appropriate | May have been newly reset by or known to attacker |
| Familiar device or IP | Risk assessment signal | Does not replace authentication factors |
| Support verification via approved workflow | Path when factors are lost | Requires evidence, scope, and audit; not verbal claims alone |

The illustrative design for self-service reversal requires both current control of the historical email and strong independent evidence established prior to the disputed event. This is a conservative choice for the example; products must define concrete combinations per risk tier.

A passkey added from a suspicious session after the email change does not automatically qualify as trusted evidence to resolve that very incident. Timestamp, registration source, and surrounding event sequence are needed—not just asking "does the account currently have a passkey?"

Re-authentication evidence must bind to account, tenant, reversal purpose, event, and context. Never reuse a generic `verified=true` flag from an unrelated operation.

### 7.2. Do not create a loop forcing use of the new email

If an attacker changed both email and password, forcing the account owner to log in via the new email to report the incident can completely block recovery.

A separate recovery context is needed, allowing pre-established evidence to be checked without granting regular login privileges. If the user also lost MFA, passkeys, or devices, route to a recovery workflow with matching assurance; email-reversal links must never waive those requirements.

Do not replace verification requirements with questions about real names, birth dates, or public details. That info can help support locate a case, but never grants authority to change recovery channels.

### 7.3. Old email is no longer safe

When the user states the old mailbox was compromised, do not send a reversal grant or reset token there merely because it appears in history.

Abandoning reversal to the old email, handling the incident with independent evidence, and performing a newly verified email change may be necessary. Record this explicitly as a different decision from self-service reversal; do not alter historical data to turn a caller-supplied new address into a "prior email."

## 8. Execute the compensating change inside one transaction

### 8.1. Checks that must be re-run at commit time

Verifying once at the start of a flow is insufficient for an operation executing minutes later. At execution time, the backend must re-check:

1. Grant matches purpose, audience, tenant, account, and event.
2. Grant is unexpired, unused, unrevoked, and matches context.
3. Evidence was issued by an authoritative system, remains valid, and matches scope.
4. Account policy currently allows reversal via this path.
5. The target change was applied and remains directly reversible.
6. Current email, binding, and revision match that event's outcome.
7. Historical email remains usable and is not claimed by another account.
8. Epoch or recovery version has not shifted in a way that invalidates the grant.

Checks must read authoritative data. A cached replica that has not received the email-change event is insufficient basis for authorization.

If state has diverged, never rewrite the command to "revert whatever current email exists back to the token's email." Return an appropriate outcome and escalate to reviewing the event chain when needed.

### 8.2. Lock ordering and constraints

An illustrative ordering for one account's data:

~~~text
account_security
  -> primary_email
  -> email_change
  -> reversal_grant
  -> recovery_evidence
~~~

Email changes, password resets, credential changes, and recovery revocations must coordinate via locks or compatible version checks. Locking only the grant row does not protect the account against a concurrent email update.

If reclaiming or reserving a unique email, operations on the address-ownership table also require consistent lock ordering, such as by normalized address key. Unique constraints remain the final barrier; handle deadlocks or conflicts with bounded retries and never return success before commit.

Java's `synchronized` protects only threads within the same JVM. It does not replace database transactions and constraints across multiple instances.

### 8.3. Service-layer pseudocode

The example below illustrates transaction boundaries. Repositories and policies are hypothetical components, not library APIs or runnable code as-is:

~~~java
ReversalResult reverse(ReversalCommand command) {
    inputLimits.check(command);
    recoveryLimiter.check(command.publicContext());

    // Fetch routing key only from server record.
    // Do not treat this snapshot as an authorization decision.
    GrantRoute route = grants.findRouteBySecret(command.grantSecret());

    ReversalResult result = transactions.execute(tx -> {
        LockedReversalState state = store.lockInOrder(tx, route);

        // Re-check secret, purpose, audience, and context under locks.
        grantPolicy.requireMatchingRequest(state, command);

        // Post-commit retry only reads safe receipt, does not reverse again.
        if (state.hasCommittedReceipt()) {
            return receipts.safeResultForSameContext(state, command);
        }

        // Read time after waiting for locks.
        Instant now = tx.currentWallClockTime();

        grantPolicy.requireUnusedAndUnexpired(state, now);
        evidencePolicy.requireEligibleEvidence(state, now);
        reversalPolicy.requireCurrentChangeAndRevisions(state);
        reversalPolicy.requireAllowedHistoricalAddress(state);

        // Address conflict must roll back all changes below.
        emailClaims.acquireForAccount(
                tx, state.accountId(), state.historicalEmail());

        PrimaryEmailBinding restored = emailBindings.restoreAsNewBinding(
                tx, state.accountId(), state.historicalEmail(),
                state.freshAddressControlEvidence());

        security.bumpEpochAndRecoveryVersion(tx, state.accountId());
        changes.markReversedAndAppendCompensation(tx, state, restored);
        credentials.applyIncidentRestrictions(tx, state);
        incidents.keepAccessRestrictedUntilSecured(tx, state.accountId());

        grants.markUsed(tx, state.grantId(), now);
        evidence.consumeForOperation(tx, state.evidenceIds());
        receipts.recordCommittedOutcome(tx, state, restored);
        audit.appendEmailReversal(tx, state, restored);
        outbox.enqueueSecurityNotifications(tx, state, restored);

        return ReversalResult.reversedAccessRestricted();
    });

    // execute returns success only once commit succeeded.
    return result;
}
~~~

`grantPolicy.requireMatchingRequest` must not check merely a random ID; it must also verify the secret and all bindings. The route-not-found path must apply input limits and respond without leaking accounts.

The receipt branch must not skip caller verification. Receipts contain no new tokens and do not revive consumed grants. If context expired or was revoked, idempotency must not be used to access results against policy.

`restoreAsNewBinding` creates a new binding and revision. In this example, address verification status relies on freshly gathered address-control evidence rather than copying `verified_at` from years earlier.

`applyIncidentRestrictions` needs concrete effects on product credentials and access paths. A function name in pseudocode does not prove API keys, sessions, or IdP links were actually handled.

If any step fails, roll back email, grant, versions, and events inside the transaction. Never send emails, call external providers, or return a login session before knowing commit succeeded.

A safety restriction set earlier by the objection workflow must not vanish merely because a reversal transaction hit a conflict. That is a separate committed state to resolve through the incident case.

## 9. Email reversal must pair with access controls

### 9.1. Epoch works only when receivers enforce it

Suppose a session was issued with `security_epoch=41`. Upon email reversal, the backend increments the account epoch to 42:

~~~text
session.epoch = 41
account.security_epoch = 42

=> old session is no longer eligible for acceptance.
~~~

This holds only if gateways or services actually compare the epoch with the required consistency. Adding a database column and emitting async revocation events does not automatically invalidate already-issued JWTs.

Define clearly for every access path:

| Access path | Handling decision needed |
|---|---|
| Server-side session | Revoke or check version at request acceptance point |
| Self-contained access token | Introspection, epoch/denylist check, or equivalent bounding mechanism |
| Refresh token | Revoke related token family; block minting new sessions from old grant |
| Remember-me or trusted-device token | Revoke verification-bypass privileges that are no longer trusted |
| API keys and personal access tokens | Check if created or leaked during incident; apply separate revocation if not using epoch |
| WebSocket or long-lived connections | Re-check permissions or close connections per system mechanism |
| Sessions at IdP or external services | Coordinate with managing party; local email edits do not revoke external sessions |

For sensitive operations, block at the authoritative source until downstream components enforce the new state. If a propagation lag window exists, document that limitation; do not claim "all sessions logged out instantly" just because an event entered a queue.

OWASP treats email changes and recovery as events that may require re-authentication. The epoch check in this lesson is an architectural choice to enforce revocation, not a mechanism automatically provided by every framework. [OWASP Session Management — Reauthentication After Risk Events](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#reauthentication-after-risk-events).

### 9.2. Invalidate issued recovery tokens

Password reset tokens, magic links, new-email confirmations, or MFA-change grants may have been issued during the compromise window.

They must become invalid within the incident's scope, such as via a monotonically increasing `recovery_version` paired with per-token state. Do not merely stop sending future mail to the new email; tokens already sitting in that mailbox remain active authorities.

Example:

~~~text
T1: Reset token R is issued with recovery_version=8.
T2: Email reversal commits, recovery_version increments to 9.
T3: R is submitted to the password-setting endpoint.

Endpoint must compare current version before writing password.
R must not work merely because its signature is valid and unexpired.
~~~

If a request using R checked the version before T2 but waited until after T2 to write, the stale check is insufficient. The credential write point must lock or conditionally update alongside security state so it cannot bypass the committed revocation.

### 9.3. Passwords, MFA, and passkeys must not be "rolled back" like profile data

Returning the email to an old value does not prove the current password is safe. Conversely, copying back an old password hash could resurrect a leaked secret and create other synchronization problems.

When compromise is indicated:

- Require setting a new password via a verified context if the current password is no longer trusted.
- Review and invalidate authenticators, recovery codes, or devices added during the incident window.
- Keep ownership-proof requirements before enrolling replacement factors.
- Never restore old MFA secrets or old sessions from data backups.
- Check IdP links, authorized OAuth apps, and related security changes.

A trustworthy credential event ledger is needed to tell what was added or changed. If exact separation is impossible, apply a restricted state and appropriate remediation workflow instead of guessing which credential "looks like the owner's."

Do not automatically wipe all passkeys or MFA merely because a user clicked an incident-report link. Doing so could turn a weak objection privilege into a tool for stripping stronger defenses.

## 10. Old email belongs to another account or is unusable

### 10.1. Do not forcibly transfer address ownership

After the old email is released, it may have been registered to another account per product policy. During reversal:

- Do not delete the other account's link.
- Do not merge accounts based on sharing the same address.
- Do not bypass the unique constraint via a "special recovery" flag.
- Do not allow login or resets to operate in an ambiguous dual-owner state.

Route the case into conflict handling. The requester does not need to know who currently holds the address. The message can be:

> Unable to complete recovery of this address right now. Please continue the verification workflow or follow support instructions.

Products can design a hold/reservation period for the old email during the reversal window to reduce conflicts. Holding is a bounded, time-limited state, not an active login alias or valid reset destination.

### 10.2. Historical address can no longer be proved

If the mailbox is closed, reassigned, or control cannot be verified, do not mark the restored email `VERIFIED` based on history alone.

Options include manual handling with independent evidence, choosing a new channel through an appropriate workflow, or maintaining restrictions on sensitive permissions until conditions are met. Not every request can finish via self-service reversal.

### 10.3. Organization-managed emails

With SSO, SCIM, or enterprise directories, the local email may be merely a replicated attribute. Editing the local copy will be overwritten by the next sync and can create identity mismatches.

Identify where account binding is decided. Do not link IdP accounts solely by matching email strings after reversal. Keep stable provider identifiers and a separate account-linking workflow.

Restoring a contact in the application also does not recreate access to a revoked corporate mailbox.

## 11. Notifications, outbox, and audit data

### 11.1. Send notifications for the right purpose

Upon changes or reversals, notices should state the event, timestamp, how to report anomalies, and next actions. Send only to destinations allowed by policy.

The new email suspected of belonging to an attacker may receive a minimal notice that the change was revoked, if policy requires. Never send the account owner's full address, recovery continuation tokens, evidence, or new password-reset links there.

The old email is also not always a safe target. Check channel status before sending secrets. If no trusted independent channel remains, prioritize verification workflows over trying to send a notification carrying strong authority.

Alert emails themselves should never ask recipients to reply with passwords, OTPs, or recovery codes. If users suspect a spoofed email, they must be able to open the workflow by visiting the app via a trusted address.

### 11.2. Outbox keeps delivery consistent with commit

Write notification events in the same transaction as the compensating change, and have workers send after the transaction commits.

An event can include:

~~~json
{
  "eventId": "evt-email-reversed-example",
  "eventType": "EMAIL_CHANGE_REVERSED",
  "accountRef": "acct-internal-17",
  "tenantRef": "tenant-internal-03",
  "changeRef": "change-internal-81",
  "primaryEmailRevision": 19,
  "securityEpoch": 42,
  "incidentState": "REVERSED_ACCESS_RESTRICTED"
}
~~~

Values are illustrative. Never include tokens, OTPs, or full addresses in shared audit events.

If a worker must send a plaintext token, a database digest cannot recover that token. A separate secret-delivery mechanism is needed, such as an encrypted payload, narrow access permissions, and short TTL. Do not turn the audit event bus into a token warehouse.

Workers must tolerate retries and duplicate events. Use event IDs to curb duplicate sends; use revisions so a stale event cannot revert a newer projection to an earlier email. Sent emails cannot be reliably recalled, so even delayed messages must never carry an authority still accepted by the server after revocation.

### 11.3. Record what actually happened

Distinguish events:

~~~text
EMAIL_CHANGE_REPORTED
EMAIL_REVERSAL_EVIDENCE_ACCEPTED
EMAIL_CHANGE_REVERSED
ACCOUNT_ACCESS_RESTRICTED
ACCOUNT_RESECURED
~~~

"Email reversed" does not mean "account is secure" and does not mean "user received the response."

Audit logs should contain actor or evidence type, event reference, timestamp, outcome, and necessary internal reason codes. Do not log tokens, cookies, verifiers, document images, or full request bodies into general logs.

If a transaction rolls back, do not emit an event claiming reversal succeeded. A separate failure event with minimal data can be logged so investigators distinguish intent from committed results.

## 12. Retries, failures, and service outages

| Scenario | Required handling |
|---|---|
| Wrong, expired, or revoked grant | Do not modify data; respond without leaking account details |
| Two requests use the same grant | At most one compensating change; the other reads restricted result or is rejected per contract |
| Committed but response lost | Retry via receipt/context; do not reverse again or issue new strong grants |
| Email ownership conflict | Roll back compensating change; preserve valid case and established restrictions |
| Evidence store or security state unavailable | Do not skip verification; allow continuing once restored or escalate to support |
| Alert email delayed | Do not auto-extend tokens or skip version checks |
| Outbox delivers duplicates | Do not duplicate changes; handle notifications in a controlled way |
| Projection has not received new epoch | Restrict operations via authoritative mechanism; do not rely solely on stale cache |
| Database restored from old backup | Re-evaluate lost tokens, versions, and revocations before reopening the flow |

An idempotency key only identifies one operation within a verified scope. It is not a secret replacing a grant or context, and must not allow swapping the body to reverse a different event.

Do not let a receipt contain "current email" and accidentally disclose a newer change made after the reversal. Receipts describe the committed outcome of that specific operation, returning only minimal data permitted at retry time.

Lost revocation history cannot be solved merely by restarting the application. If a restore rolls back epochs or token states, a reliable recovery barrier is needed, such as invalidating affected grant groups and requiring re-verification.

## 13. End-to-end example: email changed and password reset

An has email `an@example.com`, a pre-registered passkey, and email revision 17.

1. An attacker captures a session and changes the email to `intruder@example.net`. The change commits at revision 18; the system logs the event and sends alerts per policy.
2. The attacker obtains a reset token via the new email and may have set a different password. An reads the alert at her old email.
3. An opens the link. GET renders only the instruction page without switching emails or locking sessions.
4. An intentionally reports "I did not make this change." The valid report token opens a case and may trigger defined safety restrictions.
5. An verifies control of the historical email and uses her passkey registered before the event. The backend issues a short-lived reversal grant bound to the change, revision 18, and current context.
6. Inside a transaction, the backend re-verifies evidence, email status, and grant. If the old email remains valid and conflict-free, it creates a new binding for `an@example.com` at revision 19.
7. In the same transaction, the backend increments security versions, marks the grant used, creates the compensating event, and keeps the account in a restricted state until incident remediation completes.
8. Old reset tokens and access rights are rejected at designed enforcement points. If the password was changed by the attacker or is untrusted, An sets a new password through an adequately authorized recovery context.
9. An reviews authenticators and access permissions added during the incident window. Only when conditions are met does the system lift restrictions and issue a new session via an appropriate authentication flow.

If Step 6 discovers the current email is already revision 19 due to another change, do not use revision 18's grant to overwrite it. Escalate the case to review the event chain.

If the passkey An used had actually been added by the attacker after the event, that evidence does not satisfy this example's policy. If An lost both passkey and MFA, a separate recovery path is required; do not lower requirements simply to finish the flow faster.

## 14. Scenarios to verify during implementation

The table below lists design verification requirements, not test results run against an application.

| Scenario | What must be demonstrated |
|---|---|
| Cancel a `PENDING` request | No compensating change created for an email that never applied |
| Link opened by email scanner | GET does not change permissions, revoke sessions, or consume tokens |
| Report token sent to reversal endpoint | Cannot be used in place of a `REVERSE_EMAIL_CHANGE` grant |
| New-email confirmation nonce used for reversal | Rejected due to wrong purpose and scope |
| Client modifies account ID, tenant, or target email | Cannot alter the target derived from server data |
| Old email compromised or reassigned | Controlling the mailbox alone is insufficient to take over the account |
| Evidence from credential newly added during incident | Not automatically treated as trusted independent factor |
| Two instances use the same grant | At most one committed reversal outcome |
| Subsequent email change races with reversal | Revision checks and locks prevent overwriting the wrong event |
| Reset token checked before but writes after reversal | Cannot bypass the incremented recovery version |
| Token already issued to new email | Loses practical authority after revocation, even though mail was delivered |
| Old email belongs to another account | No account merging or forced link transfer |
| Sessions, refresh tokens, API keys, and long connections | Concrete revocation or restriction result for each type |
| Commit succeeds but response lost | Retry does not increment revision further or reopen the grant |
| Delayed or duplicate notifications | Do not revert projections to older versions or resurrect old authority |
| Consecutive changes A -> B -> C | Old token does not auto-revert C to A; original report still handled per policy |
| Insufficient evidence or service outage | Does not fall back to waiving MFA or knowledge questions |
| Backup prior to token usage restored | Does not re-accept used tokens without passing recovery barriers |
| Logs, traces, and analytics | Contain no secrets or historical data beyond need |
| SSO accounts | Do not directly edit IdP links or issue local passwords to bypass workflow |

Verify actual access rights and data outcomes, not just HTTP statuses. For example, a response could return an error while the email had already been changed by an update outside the transaction.

Distinguish at least three operational milestones: the email was restored, dangerous access paths were blocked, and the account owner completed security re-establishment. UI and audit logs must reflect the exact milestone reached.

## 15. References and design scope

- [OWASP Authentication — Changing a User’s Registered Email Address](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#changing-a-users-registered-email-address): email change, confirmation, and notification workflow.
- [OWASP Forgot Password — General Security Practices](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#general-security-practices): protection properties for recovery tokens.
- [OWASP Forgot Password — URL Tokens](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#url-tokens): trusted URLs and limiting token leakage.
- [OWASP Session Management — Reauthentication After Risk Events](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#reauthentication-after-risk-events): re-authentication after critical info changes and recovery.

Separating incident-report tokens from reversal grants, the revision/epoch model, lock ordering, receipts, and the `REVERSED_ACCESS_RESTRICTED` state constitute this lesson's reference design. When applying it, define evidence policies, email source-of-truth, session types, and actual revocation capabilities. These examples do not by themselves certify that an implementation meets a given assurance level or standard compliance.
