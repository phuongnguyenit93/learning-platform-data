# Factor change notification

## 1. Why notify when an authentication method changes?

Changing authentication methods can change who is able to sign in. An attacker holding a stolen session might try to attach their own passkey, replace the MFA app, or remove the account owner's method. If the change occurs silently, the account owner might discover it only after losing access.

A factor change notification is a notice about a change that occurred to an authentication method bound to the account. It helps recipients notice changes and react when they did not perform them.

In this article, “method” can mean a TOTP app, security key, passkey, or phone number used to receive verification codes. Do not equate device count with factor-type count: two TOTP apps do not automatically become two independent factor types.

A factor change notification differs from a recovery completion notification. A recovery workflow can involve multiple factor changes, while a normally signed-in user can also add a security key without performing account recovery.

The [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#changing-mfa-factors) treats changing MFA factors as a high-risk action, recommending not relying solely on an active session and notifying via an out-of-band channel when factors are changed.

Notification is an additional detection layer. It does not replace re-authentication, risk checks, or a proper identity recovery process when old methods are lost.

## 2. Accurately describing the type of change

A generic sentence like “security settings updated” is usually not enough for the recipient to recognize what happened.

| Event type | What changed | Helpful phrasing |
| --- | --- | --- |
| Method added | A new method was bound and met usage eligibility | “A new security key was added” |
| Method replaced | A new method was put into service and the old method was handled under replacement policy | “Authenticator app was replaced; the previous app has been disabled” if factually true |
| Method revoked | A method is no longer accepted for the account | “Passkey labeled … was removed from your account” |
| Temporary suspension | Method temporarily paused, not permanently revoked | “Security key has been temporarily suspended” |
| MFA requirement disabled | Account sign-in policy was relaxed or changed | “MFA requirement has been turned off” if the product allows it and the action was valid |
| Authentication phone number changed | Binding for receiving verification codes changed | State the change type and mask numbers; avoid sending full old and new numbers |

Renaming a passkey's display label may only be a metadata change; do not notify that a cryptographic key was replaced. Conversely, a newly bound credential must not be disguised as a label rename.

For phone numbers, distinguish the OTP-receiving number, support contact number, and notification number. The same number may serve multiple roles, but changing one role does not prove the others were updated too.

For passkeys, state the exact server-controlled scope: removing a credential binding at the service is not a promise that every copy on devices or sync services has been deleted. Do not use notifications to assert data deletion beyond confirmed scope.

## 3. When does the event occur?

A screen showing “QR scanned” or “received request to add passkey” does not mean the method is in service yet. Proof-of-possession steps, approvals, or waiting periods may still remain.

An illustrative model:

```text
Factor change request
  -> re-authenticate or satisfy recovery conditions
  -> prepare and verify new method
  -> apply policy and update binding
  -> commit effective change
  -> emit notification about the committed outcome
```

If still pending, the notification must use pending language. Do not send “MFA has been replaced” before the new binding reaches an active usable state.

A replacement operation can have two effects: activating the new method and revoking the old method. When both effects have not completed together, reflect the actual state. For example, the system can notify “new key added; revocation of old key is pending” if that is a product-permitted state, instead of calling the entire operation a completed replacement.

A method suspected of compromise may need prompt revocation under policy, even before a new method can be added. Do not delay mitigating risk just to produce a cleaner “replacement” notification.

[NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b/events/) requires notification via a transaction-independent mechanism when binding an additional authenticator; for authenticator deactivation, the document uses a SHOULD recommendation. Section 4.6 specifies account notifications and instructing recipients how to make contact when repudiating the event. Mandatory levels for each event must be distinguished when applying the standard.

States and event names in this article are illustrative designs, not schemas prescribed by NIST.

## 4. Receiving channels must help the account owner learn of the event

Showing a notification only in the session that just changed MFA may fail to help the account owner detect a hijacked session. Sending only to the newly added method has the same problem: the person controlling the new method may be the attacker.

A recipient selection policy must answer:

1. Which channels were previously established and verified?
2. Which channels are independent of the ongoing change?
3. Which channels have been reported lost, compromised, or no longer valid?
4. Which alternate channels are permitted when the primary channel cannot receive?
5. If the account has no remaining suitable channels, who handles the exception and where does the user get guidance?

Recipient addresses must be resolved from authoritative account data. Do not accept an arbitrary `notifyTo` field in the request to replace all recipients of security alerts.

For example, when changing the OTP number from one ending in 0142 to 7780, sending an SMS solely to the new number does not ensure the account owner knows. A verified notification email or another independent channel may be needed under policy. Sending to the old number is also not automatically safe: that number may have been lost, recycled, or hijacked.

If contact addresses are also changed simultaneously, handle address-change authorization and alert routing separately. Do not automatically trust a new address merely because it appeared in an accepted transaction.

Storing the recipient selection decision or a versioned reference helps explain why an alert went to a channel. Before delivery, if evidence shows the channel became unsafe, apply exception policy and log an audit trail instead of silently switching to an address just added by the actor.

## 5. Content to state before and after changes

A good notification lets the recipient answer three questions: what changed, when it happened, and what to do if they do not recognize it.

| Information | Presentation |
| --- | --- |
| Account and service | Use clear service name; mask account identifier if needed |
| Action type | Add, replace, revoke, or suspend method |
| Method type | Authenticator app, passkey, security key, or OTP phone number |
| Previous method status | Still active, revoked, or pending; state only confirmed facts |
| Event timestamp | Clear date, time, and time zone |
| Initiation source | Self-service, recovery flow, or support, if confirmed by authoritative data |
| Next action | Check Security section or contact official support channel |
| Reference code | For looking up the event; carries no login privilege |

Method labels may be user-defined. An attacker could choose a label identical to an old method or containing misleading text. Do not use labels as unique identifiers and do not inject raw labels into HTML, email subjects, or action instructions. Enforce length limits, context-appropriate escaping, and server-controlled descriptions when needed.

Never send TOTP seeds, setup QR codes, OTPs, backup codes, passwords, recovery tokens, or private keys in factor change alerts. Alerts are not a channel for delivering secrets of the new method.

For push or SMS, consider data displayed on the lock screen. Send a brief notice and direct the recipient to open the official app directly to view details after meeting access requirements.

IP addresses and approximate locations, if used, are only recognition context. Do not present IP-inferred location as definitive proof of who acted.

## 6. Two notification templates with different scopes

### Replacing an MFA app after losing a device

The following template assumes the new method is already active and the old method has actually been disabled:

```text
Subject: Your account authenticator app has been replaced

At 15:10 on 2026-11-24 (UTC+07:00), the authenticator app
for the account identified as a*** was replaced
via the account recovery process.

The previous authenticator app is no longer accepted
to authenticate into this account.

If you made this change:
Open the official app or website and go to Security
to review your active methods.

If you did not make this change:
Use the Security Help section on the official website.
If you cannot sign in, use the public support channel
published there and provide the reference code below.

Reference code: FACTOR-EXAMPLE-310

Do not send passwords, OTPs, or recovery codes when replying to this message.
```

The notification does not claim all old sessions have ended. Factor revocation and session revocation are two distinct effects.

### Adding a passkey while keeping existing methods

```text
Subject: A new passkey was added to your account

A new passkey was added to your account
at 15:25 on 2026-11-24 (UTC+07:00).

Existing methods were not removed by this addition.

If you do not recognize this change, open the official app or
website directly, check the Security section, and contact support
via the published channel if you cannot access your account.

Reference code: FACTOR-EXAMPLE-311
```

The sentence about existing methods should be used only when the write outcome confirms it. Do not use a “replacement” template for every add or delete operation.

## 7. “I did not do this” must lead to controlled handling

Notification recipients may need to react immediately, yet possessing an email or opening a link does not by itself prove authority to manage the account.

A report link can lead to a suspicion-intake and guidance page. It should not directly create a login session, attach a new method, or restore an old method.

Email scanning software may open links before the user does. Therefore, an informational GET request must never silently disable the account or undo changes.

If there is an action to suspend a method suspected of unauthorized attachment, the system must define appropriate verification conditions and impact levels. Verification requirements cannot be so difficult that a completely compromised account owner has no way to report, yet anyone holding a copy of the email should not be able to lock the entire account.

Responsibilities can be separated:

- Intake suspicion reports with minimal data and abuse controls.
- Reconcile the event against the account, method, and authoritative context.
- Apply protective measures commensurate with confidence and risk.
- Verify sufficiently before issuing new methods or access.

If the old method was revoked due to device loss or compromise, do not automatically re-activate it to “undo” after the recipient repudiates the event. It may be necessary to revoke the new method and run another secure recovery flow.

If only temporarily suspended, the reactivation flow needs its own conditions. Reversible policy suspension must be distinguished from finalized binding revocation.

## 8. Event recording and reliable delivery

Notification intent must be tied to committed changes. A design can write the factor-change record and outbox event in the same transaction, then have a sender process committed events.

The pseudocode below illustrates boundaries, not a complete implementation:

```text
BEGIN
  verify permission to change factor and current state
  apply new binding or revocation per policy
  verify expected number of modified records
  record summary of before and after states
  write FactorChanged along with notification intent
COMMIT

Sender:
  read only committed events
  retrieve pre-determined recipient plan
  build content matching the actual change type
  deliver and track per recipient, per channel
```

Do not hold the transaction open waiting for email delivery or user reading. Conversely, do not mark “notification reached account owner” merely because the transaction containing the outbox committed.

An illustrative event:

```yaml
eventId: evt_factor_example_42
eventType: FactorChanged
accountRef: acct_example_18
changeRef: change_example_71
operation: REPLACE
factorKind: TOTP
previousFactorRef: factor_example_old
previousStateAfterChange: REVOKED
newFactorRef: factor_example_new
newStateAfterChange: ACTIVE
initiatedVia: ACCOUNT_RECOVERY
occurredAt: "2026-11-24T08:10:00Z"
accountSecurityRevision: 23
recipientPlanRef: recipients_example_v4
```

The payload contains only references and minimal information. Those references remain data requiring authorization; do not expose them publicly as authentication evidence.

If binding changes and revocations reside in different systems, states must reflect each actual effect. Do not emit `previousStateAfterChange: REVOKED` from a command merely sitting in a queue.

One `changeRef` can link add and revoke events belonging to the same intent. Merge them into a replacement notification only when the data suffices to accurately describe both, not merely because two events occurred close in time.

## 9. Retries, ordering, and alert fatigue

One change should not generate dozens of identical alerts due to retried requests. However, deduplication must not drop notifications for a different change.

Deduplication keys may consist of `eventId + recipientRef + channel`. Do not use `accountId` alone, because the same account could add a new key and then revoke another shortly afterward.

With multiple events, a security revision or sequence number can assist reconciliation. For example:

```text
15:25 passkey A added
15:30 passkey A revoked
15:40 email about the addition is delivered
```

The email arriving at 15:40 must keep the 15:25 timestamp and describe it as the event at that time. When the user opens the Security page, the latest state must show passkey A is revoked. Never let a stale alert cause the server to re-instate an `ACTIVE` status.

Track stages separately: intent created, provider accepted, delivery signal, transient failure, and permanent failure. A delivery signal does not prove the recipient read it; an email open is also not consent.

Retries must be bounded with per-channel error handling. Do not roll back a completed security change or make a recovery token reusable just because the email service failed.

To curb alert fatigue:

- Distinguish unverified requests from committed factor changes.
- Deduplicate the same event while preserving audit trails of genuinely distinct changes.
- Rate-limit user-triggered resend functions.
- Do not let the actor suppress mandatory alerts within the factor-change operation itself.
- Monitor backlogs and alert operations when sensitive notifications are delayed.

Coalescing notifications, if permitted, must still list the exact change types and must not erase timestamps or the ability to repudiate individual events.

## 10. Applying to recovery scenarios

### Account owner loses a security key

The recovery workflow verifies eligibility and revokes the lost key's binding. The notification clearly states that the key is no longer accepted. If adding a replacement key is not yet finished, do not say the account already has a usable new key.

### Attacker holds an old session

The factor-change path still needs proper authorization checks and verification; sending an email afterward does not compensate for allowing MFA changes solely via a session. If an unauthorized change occurs, alerts over independent channels help the account owner detect and report it.

### Support agent changes a method

The operation may be initiated through a support channel, but the alert must still come from the recorded authoritative change. Do not let agents arbitrarily omit alert recipients or rewrite content into a different event. Internal logs must suffice to audit authorized actions without putting sensitive internal data into the email.

### User adds and then deletes a method in a short time

Both changes are meaningful. The system can send them separately or group them under policy, but must clearly describe that one was added and then deleted. Do not treat the method's current inactivity as a reason to erase the record of the earlier binding.

Factor change notifications are useful when recipients recognize the exact impact on login capability and have a clear response path. Event accuracy, independent channels, and authority limits of follow-up actions must be designed together.
