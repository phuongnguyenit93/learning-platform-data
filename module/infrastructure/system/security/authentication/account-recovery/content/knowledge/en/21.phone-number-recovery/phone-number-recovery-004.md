# Phone number change delay

In the **Phone Number Recovery** chapter of the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, **phone number change delay** is a mechanism that delays granting authentication or account recovery privileges to a new phone number. The waiting period creates an opportunity to detect, dispute, and handle unauthorized changes before an attacker can use their number to take over the account.

This mechanism is especially important when a phone number receives sign-in codes, SMS MFA, or password reset tokens. Even so, the passage of time does not prove identity. A secure design must combine requester verification, confirmation of control over the new number, notifications over established channels, risk checks, and session management.

This lesson builds a reference model: the new number remains in a pending state without recovery privileges; after the waiting period, the user must actively complete the process and provide still-valid evidence. Specific durations and conditions are product policies, not a single mandatory number for every application.

## 1. Which operation is the waiting period protecting?

### 1.1. Distinguishing three types of timing controls

| Mechanism | Goal | During that period, what can the new number do? |
|---|---|---|
| Delayed activation of new number | Prevent changing authentication or recovery channels too quickly | Receive challenges only to prove control; no sign-in or reset privileges |
| Post-change restrictions | Reduce risk on certain sensitive actions after a change | Privileges depend on design; each restricted action must be explicitly defined |
| SMS resend cooldown | Prevent spam, cost abuse, and OTP abuse | Does not independently determine when the new number gains authority |

If a product saves the new number as `ACTIVE` immediately and merely blocks withdrawals for 24 hours, that is not a delayed-activation model. An attacker could still reset the password or receive login codes during that time if other endpoints are not blocked.

The model chosen in this lesson:

~~~text
New number received correct OTP
  -> proof of number control in a specific transaction

Waiting period elapsed
  -> eligible to be evaluated for completion step

Elapsed time + valid current evidence + policy still satisfied
  -> new binding can be committed
~~~

No step automatically implies "signed in," "MFA satisfied," or "allowed to delete passkeys" merely from waiting long enough.

### 1.2. In-app number change differs from SIM swap

Two events must be distinguished:

- **In-app number change:** the account transitions from number A to number B through a product workflow.
- **SIM swap or number control transfer:** number A remains unchanged in the database, but the SMS recipient changed on the telecom network side.

A waiting period for A -> B cannot detect every case where number A is hijacked without a number change request. Those risks must be evaluated during code sending, authentication, and recovery steps as well.

NIST SP 800-63B-4 treats setting or changing a registered number for out-of-band authentication over the PSTN as binding a new authenticator. The document also requires managing PSTN use as a restricted method and recommends considering signals such as SIM change, device change, or number porting. This scope applies to numbers used for authentication, not automatically to every contact phone field in a profile. [NIST SP 800-63B-4 — Authentication Using the Public Switched Telephone Network](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/#authentication-using-the-public-switched-telephone-network).

## 2. Invariants to preserve during the waiting period

The design should explicitly document rules that must not be violated:

1. A `PENDING` number must not be usable on sign-in, password reset, MFA removal, or passkey recovery endpoints.
2. A code sent to confirm a pending number must not work as a sign-in code.
3. Each account and purpose has a policy-defined limit on open requests.
4. Unverified callers must not create changes, cancel legitimate requests, or lock someone else's account.
5. Editing the target number must not preserve waiting time accumulated for the previous number.
6. Expiration of the waiting period does not turn stale evidence into valid evidence.
7. Activation decisions must verify current state server-side inside the transaction.
8. An old number determined to be unsafe must be invalidated under appropriate procedures, without forcing it to stay active until the delay ends.
9. No endpoint, support agent, or admin tool may accidentally bypass the same policy.
10. After activation, privileges bound to the old binding must be handled according to the defined revision and state.

Do not use a single `phone_number` column to store both the current number and the pending number. That pattern easily causes a service to pick the wrong new number because it only knows how to read the familiar field.

Also never use the fallback rule:

~~~text
Failed to send OTP to current number
  -> try sending to pending_phone_number.
~~~

This fallback grants authority to the new number before the waiting period ends and can become an account takeover path.

## 3. Threats and realistic benefits of a waiting period

| Situation | How does the waiting period help? | What is still required? |
|---|---|---|
| Attacker hijacks a session | Creates time for the account owner to see alerts and dispute | Re-authentication, session limits, and authorization checks |
| User phished into changing number | Reduces ability to complete takeover in a single session | Clear purpose in confirmation content and appropriate evidence |
| New number shows signs of recent SIM swap | Gives additional time for risk evaluation | Do not treat waiting long enough as proof the risk vanished |
| Account owner lost old number | Allows a controlled alternative path | Independent evidence; never force OTP to the lost number |
| Attacker retains access longer than the delay | Delay alone may not fully prevent it | Re-check before activation and handle compromise indicators |
| User fails to receive or read alerts | Detection benefit decreases | Independent notification channels, send-failure handling, and clear UI |

A waiting period is a defense layer, not an authentication factor. The absence of a user objection does not imply consent: they may have lost their device, lack connectivity, or have had alerts hidden by an attacker.

OWASP recommends treating MFA factor changes as high-risk operations, re-authenticating with a registered method rather than relying solely on an active session, and notifying via out-of-band channels. OWASP also mentions considering delays or stepped-up verification for high-value accounts. This lesson concretizes one delay model; do not infer a standard duration mandated by OWASP. [OWASP Multifactor Authentication — Changing MFA Factors](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#changing-mfa-factors).

## 4. Choosing start time and waiting duration

### 4.1. Do not let an unqualified request accumulate time

If the clock starts immediately when creating a draft, an attacker could open a request beforehand, wait long enough, and only then hijack a session and verify the target number for instant activation.

In the reference model, the start time is:

~~~text
t0 = max(
  timestamp when number-change request authority is accepted,
  timestamp of initial verification of the new number,
  timestamp when mandatory alert issuance conditions are met
)

ready_at = t0 + delay_duration
expires_at = t0 + completion_window

completion_window > delay_duration
~~~

All timestamps are server-recorded times from authoritative events. Clients never supply a `t0` of their choosing.

"Mandatory alert issuance conditions met" must be operationally defined. For example, the service has verified and durably recorded that the provider accepted notifications across the policy-required independent channel set. Provider acceptance does not prove the recipient read it, nor even always prove the message was delivered.

If only an outbox row is written while the worker is down, the UI should not claim the user was alerted. The product must explicitly decide what threshold suffices to start the clock and handle the risks of that threshold.

If no eligible channel exists or alert issuance fails, the request remains awaiting notification handling or routes to an appropriate recovery path. Never silently treat send failure as consent.

### 4.2. Duration driven by risk, not an arbitrary constant

| Context | Potentially suitable policy direction |
|---|---|
| Trusted passkey remains, familiar device, working independent channel | Baseline delay and appropriate completion verification |
| Changing number alongside password reset or MFA change | Extend delay, require extra evidence, or route for review |
| Signals of SIM swap, porting, or anomalous behavior | Place on hold and re-evaluate rather than merely letting the clock run |
| Account with admin privileges or sensitive data | Stricter policy, potentially requiring an independent approver |
| Lost all authentication methods | Separate recovery process with defined evidence and timing |

An illustrative example might choose a 24-hour delay and a 72-hour completion window from `t0`. These are explanatory parameters, not a guarantee that 24 hours defeats SIM swaps or is a NIST requirement.

If the waiting period must be extended due to new risk:

~~~text
new_ready_at = max(current_ready_at, timestamp_required_by_new_policy)
~~~

Never automatically shorten the deadline merely because a risk score drops in a later evaluation. If an acceleration mechanism exists, it must be a separate decision with evidence, authorization, and auditing.

Each request stores the accepted policy version and duration. However, a revoked policy or an active security hold can still block activation; storing an old version does not grant authority to bypass new security decisions.

### 4.3. Each deadline serves one function

| Timestamp | Function |
|---|---|
| `challenge_expires_at` | Expiration of OTP or number confirmation challenge |
| `ready_at` | Earliest time activation may be considered |
| `expires_at` | Final deadline to complete the request |
| `evidence_valid_until` | Validity window for a piece of evidence |
| `risk_observed_at` | Freshness of risk information |
| `resend_after` | Earliest time an SMS resend may be requested |

Do not keep an OTP alive for 24 hours simply because the waiting period is 24 hours. Short-lived codes and change cases are two entities with distinct lifecycles.

Re-verifying the same number after waiting can refresh number-control proof without restarting the entire clock. This applies only if the target number, generation, and policy conditions have not changed. Switching to a different number must create a new verification scope and waiting period.

## 5. State model and per-number usage rights

### 5.1. Request lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> PROOF_PENDING: Request authorized to initiate
    PROOF_PENDING --> ALERT_PENDING: New number confirmed
    ALERT_PENDING --> WAITING: Alert conditions met, t0 set
    WAITING --> APPLIED: Elapsed time and current conditions met
    WAITING --> HELD: Valid dispute or new risk
    HELD --> WAITING: Resolved per policy
    PROOF_PENDING --> CANCELLED
    ALERT_PENDING --> CANCELLED
    WAITING --> CANCELLED
    HELD --> CANCELLED
    WAITING --> SUPERSEDED: Replaced by authorized new request
    PROOF_PENDING --> EXPIRED
    ALERT_PENDING --> EXPIRED
    WAITING --> EXPIRED
    HELD --> EXPIRED
    APPLIED --> [*]
    CANCELLED --> [*]
    SUPERSEDED --> [*]
    EXPIRED --> [*]
~~~

States prior to `WAITING` also need their own maximum deadlines so they do not retain data, occupy request slots, or send notifications indefinitely.

Storing a `READY` state in the database is not strictly necessary. "Delay elapsed" can be computed using server time:

~~~text
delay_elapsed =
  state == WAITING
  AND server_now >= ready_at
  AND server_now < expires_at
~~~

This is strictly a time condition. It does not assert that the user has met activation authority requirements.

In `HELD`, do not allow due-date jobs to automatically lift the hold. Upon resolution, explicitly decide whether the hold duration counts toward the waiting period or requires a fresh interval. In a conservative example, reopening ensures a sufficient notification window and never moves `ready_at` earlier than its existing value.

### 5.2. Old number, new number, and revoked number

| Subject | What can it receive during the wait? | What must it not automatically have access to? |
|---|---|---|
| Current trusted number | Codes for already-permitted functions and appropriate alerts | Not sufficient alone to approve every change if compromise signals exist |
| Current revoked number | Non-privileged notices only if policy allows | Sign-in, reset, or recovery OTPs |
| Pending new number | `VERIFY_PENDING_PHONE` challenges and minimal info | Sign-in, reset, MFA removal, passkey recovery |
| Established independent channel | Alerts and bounded dispute mechanisms | Does not become sign-in authority if solely a notification channel |

A compromised number must be revoked under an evidence-backed procedure, even when the replacement number is not yet active. If no usable method remains, the account goes through controlled recovery; never keep a hijacked authenticator active merely to avoid inconvenience.

NIST describes invalidating an authenticator upon compromise and evaluating the authenticity of invalidation requests. That must be separated from waiting to bind a replacement number. [NIST SP 800-63B-4 — Invalidation](https://pages.nist.gov/800-63-4/sp800-63b/events/#invalidation).

## 6. Initiating and verifying the new number

### 6.1. Authenticating request authority

An open session only shows that a session was previously created. It may have been stolen. Changing a recovery channel typically requires re-authentication via a registered method and assurance evaluation appropriate to the account.

If the old number remains and is trusted, proof via the old number can participate in policy. Do not treat it as the sole option for every case.

If the user lost the old number yet still has an established passkey, TOTP, or recovery code, use the appropriate flow to prove request authority. If password, MFA, and devices are all lost, route to another verification procedure; never skip checks just because "a long wait was chosen."

Knowing real name, date of birth, or address does not by itself prove the requester owns the account. A new number receiving an OTP also proves only control over the new number within the challenge scope.

### 6.2. Normalization and target number limits

Use an appropriate phone number parser with explicit region/country and the same policy as registration. Maintain the product's canonical representation, such as international E.164 format where applicable.

Do not store numbers as integer types that drop characters or formatting rules. Proper normalization does not prove the number is assigned, can receive SMS, or belongs to the user.

If supporting shared numbers for families or multiple accounts, bindings must attach to each specific account and tenant. Never assume a single OTP to that number authorizes listing or modifying all associated accounts.

If the product requires unique numbers within a scope, enforce it via data-store constraints at application time. Never automatically merge accounts or transfer a number away from another account to resolve a conflict.

### 6.3. Challenge bindings

The new-number confirmation challenge must bind to:

~~~text
purpose = VERIFY_PENDING_PHONE
account_id, tenant_id
change_id, generation
normalized_new_phone
context_binding
expires_at, attempt_budget
base_security_epoch or equivalent revocation scope
~~~

Do not merely use `verifyOtp(phone, code)` and share the outcome across all endpoints. Do not allow changing `change_id` or the target number in the verify request to reuse a code.

Codes must be random, short-lived, single-use, and have a guessing budget. For short OTPs, protect the verifier server-side and limit attempts across multiple dimensions; storing an unkeyed hash alone does not prevent brute-forcing the entire code space if the database leaks.

Resending advances generation per contract, does not reset the overall failure budget, and does not lose `ready_at` of an otherwise valid request merely because a message arrived slowly. Workers must never send an old code as though it were still current.

## 7. Notifications and disputes during the waiting window

### 7.1. Channels must be independent of the number being changed

Notifications sent only to the new number give the account owner zero protection if that number belongs to an attacker.

Use established channels such as a security email, trusted push-receiving device, or a still-appropriate old number. Never pick an email just added from the same suspicious session as the sole independent channel.

The alert channel set must have provenance and versioning. If a user changes alert channels during the wait, assess whether it eliminates the detection window; never let an attacker delete old channels and then claim "nowhere left to send."

Content should state:

- That a security phone number change was requested.
- The request timestamp and earliest possible completion time.
- Appropriately masked target number.
- Which privileges have not yet been transferred to the new number.
- How to dispute if the recipient did not make the request.

NIST requires independent notifications for relevant account events under its model and clear instructions when a recipient objects. This lesson applies that notification principle to designing a waiting window, without treating SMS delivery status as proof of user consent. [NIST SP 800-63B-4 — Account Notifications](https://pages.nist.gov/800-63-4/sp800-63b/events/#account-notifications).

### 7.2. Disputes must not become a takeover or disruption path

An alert link can carry a `REPORT_PHONE_CHANGE` token bound to the event and account. The token's authority must be narrow: report an incident or apply defined safety restrictions, without allowing target edits or sign-in.

Another option is requiring the recipient to authenticate with a sufficiently strong method to cancel. When users cannot authenticate normally, a separate recovery context is needed to receive evidence rather than skipping verification altogether.

A GET from an email scanner must only render instructions—never cancel the request, consume tokens, or lock the account. State-changing actions need an intentional step and proper controls; switching to POST does not by itself ensure the actor is authorized.

If there is only an unverified public report, do not cancel a legitimate request from the account owner. Conversely, if a qualified dispute has committed `HELD` state, scheduled jobs must not automatically proceed.

### 7.3. Alert delivery failures must not become a shortcut

Store distinct states such as `QUEUED`, `PROVIDER_ACCEPTED`, `DELIVERY_REPORTED`, and `FAILED`. Do not use a single `notified=true` flag to represent all of them.

Delivery webhooks must be authenticated, replay-protected, and bound to the exact notification/generation. A duplicate callback must not reset `t0` or shorten `ready_at`.

When a provider has an outage, retry within bounds and use policy-permitted alternative channels. Never switch to the new number to pretend the account owner was alerted.

## 8. Timing must be enforced on the server

### 8.1. UI clocks are strictly informational

A response for someone authorized to manage the request might look like:

~~~json
{
  "changeRef": "change-example-41",
  "state": "WAITING",
  "maskedNewPhone": "+84 *** *** 482",
  "serverNow": "2026-11-23T03:00:00Z",
  "readyAt": "2026-11-24T03:00:00Z",
  "expiresAt": "2026-11-26T03:00:00Z",
  "nextAction": "WAIT"
}
~~~

Values merely illustrate a 24-hour delay and 72-hour completion window. They are returned after authorization checks, not via an endpoint that looks up accounts by phone number.

Clients can compute a countdown for display. Changing the device clock, modifying JavaScript, or sending `delayElapsed=true` must not change backend decisions.

Use a consistent absolute timestamp reference, typically stored in UTC. Distinguish a 24-hour duration from "until tomorrow in the user's timezone"; these are not always the same rule. The UI may format display differently without altering server conditions.

### 8.2. Jobs only wake up flows; they do not grant authority

Never hold a Java thread with `Thread.sleep` for the entire waiting period. Persist state and timestamps durably so the application can restart or migrate across instances.

A scheduler can find due requests to send reminders. A message like:

~~~json
{
  "eventType": "PHONE_CHANGE_DELAY_ELAPSED",
  "changeRef": "change-example-41",
  "generation": 2
}
~~~

is strictly a processing signal. The worker must still re-read current state. Stale, premature, duplicate, or post-cancellation messages have no authority to activate the number.

In this lesson's model, the worker does not auto-activate. The user must open the completion step, re-verify per policy, and submit the execution command.

A delayed worker might cause reminder notifications to arrive late; it must never make the change take effect early. Do not depend on a single job execution for business correctness.

### 8.3. Check time after acquiring locks

If a transaction starts at 10:00 yet waits for a lock until 10:05, use the current time at the decision point rather than a timestamp frozen at request start.

Time conditions in the example:

~~~text
current_time >= ready_at
AND current_time < expires_at
AND current_time < final_phone_evidence.valid_until
AND current_time < final_account_evidence.valid_until
~~~

Check after holding the required locks. If the database's time function returns transaction start time, select a mechanism suited to this requirement; do not assume every "now" function has identical semantics.

Monitor clock skew and large time jumps. A forward clock jump must not silently become a reason to skip hours of waiting undetected. When time cannot be trusted, hold sensitive operations and handle the incident operationally rather than falling back to client-sent clocks.

## 9. Data model and activation transaction

### 9.1. Authoritative data

| Entity | Representative data | Responsibility |
|---|---|---|
| `account_security` | account, tenant, security epoch, recovery version, hold state | Governs current access authority |
| `phone_binding` | binding ID, account, normalized number, role, status, version | Currently privileged phone binding |
| `phone_change` | change ID, generation, base binding/version, target number, state, t0, ready/expires, policy version | Change request and waiting period |
| `phone_challenge` | purpose, change/generation, verifier, expiration, attempt budget | Proves control over the number |
| `recovery_evidence` | type, source, scope, timestamp, epoch, usage status | System-verified evidence |
| `risk_assessment` | account/number/event, signal source, timestamp, outcome, expiration | Risk input with defined freshness |
| `notification_attempt` | channel snapshot, generation, send status, provider reference | Alert issuance condition and traceability |
| `change_receipt` | operation, context, committed outcome | Ensures retries do not re-execute |
| `security_event`, `notification_outbox` | ID, version, minimal payload | Auditing and post-commit notification delivery |

This is a responsibility model, not a complete schema. Foreign keys, tenant checks, state constraints, and uniqueness rules appropriate to the product are required.

Phone numbers are personal data. Only components that need to send or verify should read full values. Keyed HMACs used for per-number rate limiting reduce plaintext logging, yet do not automatically render data anonymous.

### 9.2. Snapshotting base state to detect intervening changes

The request records `base_binding_id`, `base_binding_version`, `base_security_epoch`, and the appropriate recovery version. At application time, compare against current data.

If the account already changed numbers via another flow, had credentials revoked, or experienced an epoch-changing incident, do not overwrite using the old snapshot. The request must be re-evaluated or recreated with appropriate authority.

Never edit the base fields of a pending request so it "matches again" without a fresh verification decision. Having the same character string on the current number does not prove the binding, controlling party, and version remained unchanged.

If the old number was already revoked before recovery began, a request can be created based on that revoked state using independent evidence. That differs from silently ignoring a revocation that occurred after the request was already authorized.

### 9.3. Risk checks at completion time

Carrier signals or risk decisions can be gathered before the transaction and saved with scope and TTL. Avoid holding database locks while waiting on long network calls.

Even so, the outcome must bind to the exact account, target number, generation, and event. A result from another number or an expired result must not count as a current assessment.

Distinguish `LOW_RISK`, `HIGH_RISK`, and `UNKNOWN`. Absence of SIM swap data does not mean "no SIM swap." When policy mandates assessment and the service fails, never downgrade to a safe result; transition to hold or a permitted handling path.

Even a fresh result cannot guarantee nothing happened right after the observation timestamp. Policy must define acceptable freshness and responses when new signals arrive.

### 9.4. Pseudocode for completion step

The following snippet illustrates transaction boundaries; methods are hypothetical components, not an as-is runnable library or application API:

~~~java
CompletionResult complete(CompletePhoneChange command) {
    inputLimits.check(command);
    recoveryLimiter.check(command.requestContext());

    // Route resolved from server-verified context and authorized change.
    ChangeRoute route = access.resolveAuthorizedChange(
            command.requestContext(), command.changeRef());

    CompletionResult result = transactions.execute(tx -> {
        LockedPhoneChange state = store.lockInOrder(tx, route);

        access.requireMatchingAccountTenantAndContext(state, command);

        if (state.hasCommittedReceiptFor(command.operationRef())) {
            return receipts.safeResultForSameContext(state, command);
        }

        policy.requireWaitingAndNotHeld(state);
        policy.requireUnchangedBaseBindingAndSecurityVersions(state);

        // Use current time after waiting for locks.
        Instant now = tx.currentWallClockTime();

        policy.requireDelayElapsedAndNotExpired(state, now);
        evidence.requireFreshAccountAuthorization(
                state, command.accountEvidenceRef(), now);
        evidence.requireFreshNewPhoneControl(
                state, command.phoneEvidenceRef(), now);
        risk.requireCurrentAcceptableAssessment(state, now);
        notifications.requireWarningPolicySatisfied(state);

        phoneClaims.checkOrAcquireIfProductRequiresExclusiveUse(tx, state);

        PhoneBinding newBinding =
                bindings.activateNewAndRevokeReplacedBinding(tx, state);

        security.bumpEpochAndRecoveryVersion(tx, state.accountId());
        challenges.invalidateSupersededPhoneChallenges(tx, state);
        evidence.consumeForThisChange(tx, state, command);
        changes.markAppliedAndRecordReceipt(tx, state, newBinding, command);
        audit.appendPhoneChangeApplied(tx, state, newBinding);
        outbox.enqueueCompletionNotifications(tx, state, newBinding);

        return CompletionResult.appliedReauthenticationRequired();
    });

    // Success is returned only once the transaction has committed.
    return result;
}
~~~

The final two proofs have distinct responsibilities: one proves account channel-change authority, and one proves control over the target number. Never use the same OTP to the new number to satisfy both.

Evidence from initiation may have expired after 24 hours. It authorized starting the waiting period, not automatically completing it. The final step requires re-authentication or a recovery authorization mechanism still valid per policy.

`activateNewAndRevokeReplacedBinding` must create a new binding and increment the version; do not flip a flag on a new number while leaving the old binding secretly able to receive resets.

Data updates, proof consumption, receipt recording, and outbox writes must commit together. If a number collision or check fails, roll back the application updates; never return success or issue login tokens before commit.

Failed OTP checks and attempt limits still need durable persistence in their respective verification flow. Never let an exception roll back the failure counter and hand an attacker an unlimited guessing budget.

### 9.5. Activation racing with cancellation

The completion path and cancellation path must lock or conditionally update the same authoritative state.

~~~text
If cancel commits first:
  WAITING -> CANCELLED
  completion must reject.

If completion commits first:
  WAITING -> APPLIED
  cancelling a pending request must not overwrite the applied outcome.
~~~

The second case becomes handling an already-occurred change or security incident, not cancelling `PENDING`. Never silently restore the old number, as the old number may already be unsafe.

An in-JVM lock or a disabled UI button does not guarantee this ordering across multiple instances.

## 10. Controlling sessions, OTPs, and recovery privileges after application

### 10.1. Old privileges must truly lose effect

Upon activating the new number, the system must address:

- Open OTPs sent to the old binding.
- Reset tokens or recovery grants issued under the old version.
- Sessions, remember-me tokens, and verification-bypass privileges no longer appropriate.
- Caches or message-routing projections.
- Phone-number sign-in aliases, if present.
- Access privileges issued during a related incident.

Incrementing `security_epoch` or `recovery_version` helps only if consumers actually verify the version. Self-contained JWTs do not automatically lose validity just because a database row changed.

If a reset request verified an old OTP before activation yet writes the password afterward, the write step must re-check state or use conditional updates within shared coordination. Do not stop at blocking new OTP sends; handle already-issued grants as well.

A projection receiving late events must not continue granting sensitive privileges based on the old binding. Decision points must use authoritative data or mechanisms ensuring corresponding consistency. If a propagation lag window remains, recognize that limitation.

### 10.2. Do not auto-issue a full session from the number-change step

Completing a number change does not inherently prove the user met all sign-in requirements. In particular, a recovery context may only be permitted to swap contact details.

After the change, require sign-in or re-authentication per policy; if issuing a new session, rotate secrets and bind to the new version through the proper authentication mechanism. Never flip `mfaSatisfied=true` merely because the new number received an OTP.

Other MFA factors and passkeys retain their own lifecycles. Never delete them just to make the number replacement easier to finish. If unauthorized credential addition is suspected, open an incident-handling workflow with appropriate authority and evidence.

## 11. Anti-abuse and preventing delay bypass paths

### 11.1. Do not let resends or channel switches nullify policy

Variants requiring uniform control:

| Path | Potential flaw |
|---|---|
| Web app, mobile app, or legacy API versions | One path writes a number directly as ACTIVE |
| SMS falls back to voice call | Backup endpoint fails to check pending status |
| Changing number via profile page | Updating contact field simultaneously changes reset destination |
| Support staff | Runs a "verified" command and skips the delay |
| Contact import or sync | Overwrites authentication number with contact data |
| Creating a new account with same number | Merges or migrates privileges based solely on new number |
| MFA reset | Allows selecting pending phone as a registered method |
| Activation via internal job | Trusts due-date message instead of re-reading policy and state |

Every path writing privileged bindings must pass through an equivalent business decision. Never accept a boolean from a client or integrated system such as `skipDelay=true`.

If the product has an emergency exception, explicitly define who is authorized, what evidence suffices, scope, reason, and auditing. An exception is a controlled decision, never an automatic fallback when SMS or the risk engine fails.

### 11.2. Limiting creation, modification, sending, and cancellation

Apply budgets across initiation, SMS sending, OTP attempts, target changes, completion, disputes, and support actions. Limits must coordinate across account, number, tenant, context, access source, and total provider budget.

Do not reset all budgets when switching IPs, resending, or creating a new `change_id`. At the same time, do not let a public request occupy an account's number-change slot so the real user cannot proceed.

Creating a replacement request requires sufficiently strong authority and must explicitly mark the old request `SUPERSEDED`. Never transfer waiting time accumulated for number B over to number C.

An old-number holder must not be able to continuously disrupt the process simply because they receive alerts. Dispute rights, evidence thresholds, and conflict resolution must be defined, especially when the old number has been reassigned.

### 11.3. Protecting endpoints and sensitive data

Management endpoints must verify account/tenant/context, enforce CSRF protection when using cookies, and process bounded inputs. Random IDs do not replace authorization.

Status information is returned only to authorized parties. Never allow querying arbitrary numbers to learn which account they belong to, how many times they changed, or how many waiting hours remain.

Never log OTPs, dispute tokens, cookies, verifiers, or full numbers to general logs. Pages handling secrets must restrict caching, referrers, and unnecessary data-collection components.

The outbox uses event IDs and versions to tolerate retries. Never send plaintext codes through long-lived audit events stored by many services; if delivering secrets to an SMS worker, use a separate protected mechanism with an appropriate TTL.

## 12. Experience for legitimate users

A waiting period helps security, yet can trap users who lost their phones. The UI should clearly explain what is waiting and which paths remain usable.

During the wait, authorized users should be able to:

1. View status and earliest completion time in local time.
2. Know the new number cannot yet be used for sign-in or resets.
3. Use other still-trusted authentication methods.
4. Cancel or edit the request through an appropriately authorized flow.
5. Report a lost old number or suspected account compromise.
6. Understand that editing the target number may restart the waiting period.
7. Receive clear guidance when expired, held, or needing support.

An example message could be:

> Your new number is pending activation and cannot receive login or password reset codes yet. You can continue the verification step starting at 10:00 on Nov 24 in your displayed timezone. If you did not request this change, open Security or follow the incident reporting instructions.

Do not promise "your number will automatically change at 10:00" when the design requires the user to actively complete it. Never display "now safe" simply because the countdown reached 0.

Users unable to receive SMS at the old number need a viable recovery path. If sufficient evidence is missing on every path, explain the limits and support process; never force them to submit unrelated documents and then assume account ownership has been proved.

## 13. End-to-end examples

### 13.1. User lost old number but retains a passkey

An lost access to number A, yet still has a registered passkey and an independent security email.

1. An authenticates with her passkey and goes through the flow reporting number A unusable. The system evaluates the request to revoke A per policy; it does not keep A active just to wait for B.
2. An requests number B as a replacement method. The backend creates a request bound to authoritative account state without yet granting B recovery privileges.
3. An enters the exact challenge sent to B. The backend records initial proof for the exact change and generation.
4. Alerts are handled via the established security email. When start conditions are met, the backend records `t0`, `ready_at=t0+24h`, and `expires_at=t0+72h`.
5. For 24 hours, B only receives challenges for the number-change workflow. When An needs to sign in, she uses her passkey or another permitted option.
6. After `ready_at`, An returns, re-authenticates with her passkey, and freshly confirms control of B per policy. Old OTPs do not have their validity extended.
7. The transaction verifies state, time, base binding, epoch, proofs, and risk. If eligible, it activates B, invalidates superseded privileges, and writes audit/outbox records.
8. An continues authenticating per account policy. Completion does not automatically delete MFA or grant access beyond the existing context.

If An changes the target number from B to C at step 5, C does not inherit the 20 hours An waited for B. Edit authority, a new challenge, and a waiting schedule matching the new request are required.

### 13.2. Account owner disputes right before the deadline

An attacker hijacked a session and created a number-change request. The account owner sees the alert and completes a qualified dispute step right before the earliest possible activation time.

- If the dispute commits `HELD` first, a completion request arriving even after `ready_at` is still blocked.
- If completion already committed before the dispute, the backend does not pretend the request is still `WAITING`. It opens handling for a change that already occurred, revoking and protecting access per incident policy.
- If the owner only clicked GET from an email, that action is not yet a cancellation decision. The page must guide an appropriate intentional action.

The critical boundary is commit ordering and authoritative state, not the order in which a user saw notifications on screen.

### 13.3. No in-app number change, yet SIM swap occurs

Number A remains the current binding. The system receives a signal that A recently underwent a SIM swap in the context of an anomalous password reset request.

There is no A -> B request, so this lesson's delay mechanism does not run on its own. The reset endpoint must still evaluate channel A, other evidence, and risk policy. This is why "account has no pending number-change request" must never be treated as a conclusion that the current SMS channel is safe.

## 14. Verification scenarios for implementation

This table states comparison requirements, not test results already run on an application.

| Scenario | What must be proved |
|---|---|
| Correct new-number OTP before delay ends | Does not create a binding with sign-in/reset privileges |
| Caller alters client clock or `readyAt` | Backend enforces server-determined timestamps |
| Request created beforehand without sufficient evidence | Cannot accumulate waiting time to activate immediately upon late verification |
| SMS resent or duplicate delivery callback | Does not shorten delay or reset attempt budgets |
| Target number edited after waiting | Old challenges and waiting time do not transfer to new number |
| Initial evidence expires before completion | Fresh final evidence required per policy |
| Due-date job runs early, twice, or post-cancellation | Never auto-activates against state |
| Transaction waits long on locks | Checks time and evidence expiration at the appropriate decision point |
| Cancel or dispute races with completion | Only the outcome matching commit order applies |
| Two instances finalize the same request | At most one new binding and one applied result |
| Old number revoked during wait | Does not ignore version changes; does not keep unsafe authenticator active |
| Same number used on another account | Handled per sharing or collision policy; never auto-merged |
| Number changed via web, mobile, support, or import | All enforce required business invariants |
| OTP sent via voice instead of SMS | Fallback channel never bypasses delay |
| Risk signal missing, stale, or wrong number | Never treated as a current safe outcome |
| Old reset token used after activation | Cannot bypass revoked binding/version |
| Committed yet response lost | Authorized retry reads result; never applies twice |
| Alert fails or provider outage | Clear handling status; never pretends alert was sent |
| Database restored to before application | Does not resurrect revoked privileges |
| Number unchanged yet SIM swapped | Controlled in auth/recovery flows outside the number-change mechanism |
| Logs, metrics, traces, and recovery pages | Never leak secrets or out-of-scope account info |

Verifications should observe actual privileges: which number receives tokens, which tokens are accepted, which sessions stay valid, and what changes committed. Checking only for a `WAITING` response is insufficient if another service still reads the new number to send resets.

Operationally, monitor time spent in each state, alert failures, hold/cancel counts, application-time collisions, and rejections due to binding/version changes. Use metric labels with appropriate cardinality; never put phone numbers or tokens in labels.

A high completion rate does not by itself prove the design is safe. A high drop-off rate is also not automatically a reason to remove the waiting period; determine whether users are stuck on evidence, SMS delivery, notifications, or having no remaining authentication methods.

## 15. Reference materials and example scope

- [NIST SP 800-63B-4 — Authentication Using the Public Switched Telephone Network](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/#authentication-using-the-public-switched-telephone-network): scope of PSTN use and risk signals to consider.
- [NIST SP 800-63B-4 — Post-Enrollment Binding](https://pages.nist.gov/800-63-4/sp800-63b/events/#post-enroll-bind): binding authentication methods post-enrollment.
- [NIST SP 800-63B-4 — Invalidation](https://pages.nist.gov/800-63-4/sp800-63b/events/#invalidation): handling authenticator invalidation.
- [NIST SP 800-63B-4 — Account Notifications](https://pages.nist.gov/800-63-4/sp800-63b/events/#account-notifications): account event notifications and dispute guidance.
- [OWASP Multifactor Authentication — Changing MFA Factors](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#changing-mfa-factors): protecting authentication factor replacement.

The 24-hour delay, 72-hour window, `t0` formula, states, active completion choice, and epoch model in this lesson are reference designs. Do not conclude that waiting long enough automatically guarantees the account owner, defeats every SIM swap, or satisfies a NIST assurance level. When implementing, verify against evidence policy, notification capability, time sources, and actual privilege revocation mechanisms.
