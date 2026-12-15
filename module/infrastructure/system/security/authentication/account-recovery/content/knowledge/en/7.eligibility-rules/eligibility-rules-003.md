# Verified Contact Requirement

In the **Eligibility Rules** chapter of the **SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY** module, the **Verified contact requirement** determines when an email address or phone number is permitted to participate in an account recovery flow.

An address with valid syntax, that can receive messages, or that just received an OTP is not necessarily a valid recovery channel for the account under consideration. The system needs to know how that channel was linked to the account, which exact value was verified, whether it is still permitted for use, and what it proves.

The key is separating three conclusions:

1. **Linkage is established:** this channel belongs to the contact configuration of the right account under an authorized process.
2. **Access has been tested:** someone presented proof of receiving a message at that channel at a specific point in time.
3. **Sufficient authority to execute recovery:** the set of evidence and policy permit a specific action such as changing a password, replacing MFA, or re-registering a passkey.

The second conclusion does not automatically establish the first or the third.

This lesson focuses on the conditions for using contact channels in recovery when a password, MFA, passkey, or authentication device is lost. It does not mandate that every account must have an email or phone number to recover; a service may have alternative methods, such as enrolled authenticators or backup codes, if policy allows.

After this lesson, learners will be able to:

- Distinguish a declared channel, a verified channel, and a recovery-eligible channel.
- Design linkage among account, channel, value version, and verification evidence.
- Prevent adding an adversary's address mid-recovery and using it to take over the account.
- Handle change, revocation, re-verification, and loss of access to a contact channel.
- Re-check conditions when issuing evidence, accepting evidence, and completing recovery.

## 1. Why an "Existing Email" Field Is Not Enough

Suppose An registers an account with an email address but never confirms the message sent to that address. The service still stores the address for display on the profile.

Later, An selects "Forgot password." If the system sends recovery tokens to whatever value happens to be in the email field, it treats user-entered data as an established verified linkage.

That can lead to:

- Sending secrets to a mistyped address.
- Granting recovery through a phone number that no longer belongs to the user.
- Allowing someone else to enter a victim's email and create ambiguous account relationships.
- Using a notification-only channel as if it held recovery authority.
- Accepting a new address entered by a requester before proving authority over the old account.

The issue is not merely whether the system can deliver a message. The issue is **what grounds authorize a message on that channel to affect account privileges**.

### Three Attributes That Should Be Stored and Evaluated Separately

| Attribute | Meaning | Does Not By Itself Prove |
|---|---|---|
| Declared | The system holds an email or phone value | That the declarer controls that value |
| Verified | Evidence of access to the exact value exists under a process | That the person will always control the channel or holds full recovery rights |
| Permitted for recovery | Policy allows the channel to participate in the evaluated action | That this channel alone suffices to bypass MFA or passkeys |

A billing-notification email may be verified yet ineligible for recovery. A support contact phone number does not automatically become an authentication factor.

## 2. What Does "Verified" Actually Mean?

A useful definition is:

> The system accepted evidence demonstrating access to a specific contact value, in the proper context, at a point in time.

This meaning must be accompanied by metadata about the process and evidence source.

| Signal | Can Conclude | Should Not Conclude |
|---|---|---|
| Email has valid syntax | String matches active formatting rules | Mailbox exists or belongs to the user |
| Receiving email domain is reachable | Mail routing capability exists per corresponding check | Requester controls the specific mailbox |
| Provider reports email or SMS delivered | Delivery system succeeded at that transport level | Legitimate recipient read and confirmed it |
| Browser opens link via GET | URL was fetched | User intentionally consented; could be a link scanner |
| Token or OTP presented correctly | Presenter obtained the secret sent within the token's scope | Presenter is the legitimate owner in all situations |
| Another identity source reports channel verified | An assertion came from that source | Source is allowed for recovery without checking trust boundaries |

For evidence from an identity provider, define which sources are trusted, which identifier maps to the local account, and the semantics and freshness of the assertion. Never accept an arbitrary `verified` flag sent by the browser as truth.

### Channel Verification Is Not Legal Identity Verification

Someone controlling a mailbox may not be the person suggested by the display name on that mailbox. A phone number can be shared or reassigned.

Therefore, the verified contact requirement solves one part of eligibility: whether the channel has sufficient grounds to be used in the flow. It does not solve the entire problem of identifying the account owner.

## 3. Historical Linkage and Current Access

A channel worth considering for recovery requires both linkage provenance and current validity.

### Trustworthy Historical Linkage

For example, a user holding an appropriately authenticated session proactively adds a recovery email, confirms the address, and completes the channel-change conditions required by policy.

This is a linkage-establishment process. The system knows why that email is attached to the account.

During new-account registration, the flow may differ because no prior account exists to authenticate. However, confirming registration must not silently transfer ownership of an existing account or retain untrusted sessions from an earlier registration attempt. Conflicts with existing accounts must be handled separately.

### Current Access

During recovery, the system may send a challenge to an eligible channel. Success proves the requester currently has access to that message.

This does not eliminate risks such as:

- Mailbox controlled by an adversary.
- Phone number reassigned or ported unexpectedly.
- Work mailbox reassigned to another employee.
- Shared channel or forwarding configured to another party.
- Two apparently distinct channels relying on the same underlying account.

A past verification timestamp does not prove current access. Likewise, a current OTP does not prove historical linkage to the old account.

### The Reverse-Verification Trap

The following flow fails to establish trustworthy linkage to the target account:

1. An unauthenticated person selects the account to recover.
2. They enter a new email.
3. The system sends a code to the new email.
4. They receive and enter the correct code.
5. The system grants recovery access for the selected account.

This process only proves they can read the new email. An adversary can perform every step using their own mailbox.

Recovery challenge channels must come from an existing eligible linkage. If a user lost their old channel and needs to change it, permission to change must rely on another approved verification route, not solely on reading the new address.

## 4. Data Model Must Bind to the Verified Value

An `emailVerified = true` flag sitting next to an email field can become misleading once the email value changes.

For example:

~~~text
Before change:
email = old-address
emailVerified = true

After a flawed update:
email = new-address
emailVerified = true
~~~

The new address is inheriting the verification result of the old address.

### Binding Verification to Record and Version

An illustrative model may include:

~~~text
contact_id
account_id
tenant_id if the system is organization-scoped
type
destination_reference
value_version
state
verified_for_version
verified_at
verification_method
verification_source
recovery_allowed
recovery_not_before
revoked_at
last_revalidated_at if policy requires
~~~

Fields may be structured differently. The essential properties are:

- The channel binds to the exact account and organization scope.
- Verification results apply only to the exact value or version.
- Revocation state and permitted usage purposes are tracked.
- Provenance, timestamp, and verification method are recorded when explainability is needed.
- Additional validity conditions are enforced if policy requires.

Actual contact values should be protected according to the service's storage design. Full addresses should not be written into every log merely because the data is used for sending messages.

### Using Versions to Prevent Reinstating Stale Results

When switching from A to B and then back to A, the old verification result must not be automatically accepted again just because the string matches. Control over the channel or linkage context may have changed.

A challenge should bind to `contact_id` and `value_version`. Challenges issued for an old version must not verify a new version, even when display values match.

### Role of Normalization and Uniqueness

Normalization must be consistent across registration, verification, login, and recovery. Do not strip dots, suffixes, or transform the local part using one provider's rules and apply that across all emails; doing so can merge two distinct addresses.

Phone numbers must also be parsed with country-code context and clear rules rather than arbitrary display-string comparisons.

Whether a single channel may be linked to multiple accounts is a product decision. If permitted, recovery flows must resolve the exact target account and authorization scope; if disallowed, enforce data constraints and handle contention. In either case, confirming an address must never silently transfer linkage away from another account.

## 5. Contact Channel Lifecycle

~~~mermaid
flowchart TD
    A["Declare or propose channel"] --> B["PENDING"]
    B --> C["Verify exact value and context"]
    C --> D["VERIFIED"]
    D --> E{"Meets policy for recovery use?"}
    E -->|Yes| F["RECOVERY_ELIGIBLE"]
    E -->|Not yet| G["Not selected for recovery"]
    F --> H["Re-check when issuing and consuming challenge"]
    D --> I["Change, revoke, or invalidate"]
    F --> I
    I --> J["Do not use stale result for new grants"]
~~~

State names in the diagram are illustrative. Implementation may combine status with attributes without needing an enum per box.

### Adding a Channel

The user must have authority to add a channel to the right account. Verifying the new channel is a separate condition and does not replace that authority.

If policy requires re-authentication, a waiting period, or notification to an existing channel, the new channel becomes eligible for corresponding recovery only after those conditions are met.

### Changing a Channel

Keep the new address in a pending state instead of overwriting the active recovery channel while leaving the verified flag intact. At transition time, check authority to change and version consistency.

Notifying the old channel helps detect changes when available. However, if the old channel is lost or compromised, requiring confirmation through it in every case will deadlock recovery or give an adversary veto power. An approved alternative workflow is needed.

### Revocation or Suspected Compromise

A revoked channel must not issue new recovery challenges. Existing challenges must be rejected or handled under corresponding invalidation rules.

If a channel is merely flagged for review, policy must specify clearly whether it may be used for notifications, verification, or no actions at all. An ambiguous state such as "problematic" easily leads to inconsistent interpretations across endpoints.

### Re-Verification

Re-checking may be required upon value changes, incidents, signs of channel reassignment, or workflows requiring freshness.

There is no single re-verification interval suitable for every product. A user not opening emails for a long time does not prove loss of channel control; nor should a very old verification be treated as a guarantee of permanent control.

Re-verifying current access does not automatically legitimize a previously revoked link or an unauthorized new channel.

## 6. Channel Selection Conditions for a Recovery Action

Channel selection eligibility can be expressed as a conjunction:

~~~text
canUseContactForRecovery =
    linkedToTargetAccount
    AND verifiedForCurrentValueVersion
    AND activeAndNotRevoked
    AND allowedForRequestedRecoveryAction
    AND withinPolicyActivationConditions
    AND notInvalidatedByCurrentSecurityState
~~~

This is a decision model, not six flags submitted by the user.

| Condition | Question to Answer |
|---|---|
| Proper linkage | Does the channel belong to the target account and correct organization scope? |
| Verified current version | Does verification evidence apply to the current value? |
| Still active | Has the channel been revoked, replaced, or suspended? |
| Proper purpose | Is the channel permitted for this action or only for notifications? |
| Activation conditions met | Are there incomplete waiting periods or extra conditions? |
| Consistent with current state | Has a compromise event or security change invalidated prior decisions? |

This result only answers **whether the channel can be used in the evaluated recovery branch**. Afterward, policy still decides what set of evidence is required to grant authority.

### Distinguishing Channel Eligibility from Action Authorization

An email may be eligible to receive a password-reset token, yet an email token must not be allowed to delete a passkey.

A phone number may be used to send alerts, yet not be allowed to change a recovery email.

An account with a valid passkey or backup code may have a recovery path that does not require email contact, if policy is designed that way. Do not turn one branch's "verified contact requirement" into a new condition blocking all other branches.

### Missing Data Does Not Mean Eligible

If a legacy record holds only an email and a flag of unknown origin, do not assume the email is verified. Data migration rules or appropriate verification paths are needed, while accounting for legitimate users who may be affected.

When the eligibility-checking service fails, do not default to sending secrets to whatever value is present. Defer, retry, or route to an approved fallback while maintaining security requirements.

## 7. Properly Scoped Challenge Issuance and Acceptance Flow

A flow using a verified channel can be organized as follows:

1. Accept an account identifier or lookup input.
2. Resolve the target account according to service rules.
3. Select the channel from server-side eligible configuration.
4. Create a recovery record and challenge bound to the exact account, channel, version, and purpose.
5. Send the message to the selected value, never taking an arbitrary destination from the form.
6. Upon receiving evidence, re-check both the challenge and channel eligibility.
7. Record proof of channel access on the recovery record.
8. Grant further authority only when the full recovery policy is satisfied.

Before the requester holds sufficient privilege to view account information, responses should avoid casually leaking whether an account exists, how many factors it has, or which channels are used.

### What Should a Challenge Bind To?

~~~text
challenge_id
token_digest
account_id
recovery_attempt_id
contact_id
contact_value_version
purpose
issued_security_version
issued_at
expires_at
used_at
~~~

Tokens should be generated from a cryptographic random source with sufficient unpredictability for their usage. Store a digest or HMAC instead of raw tokens where appropriate for the design.

For short OTPs, enforce clear attempt limits, short lifetimes, and narrow scope; hashing does not by itself make a guessable code hard to brute-force.

### Separating Verification Purposes

The following purposes must not be interchangeable:

- Confirming a new channel while adding contact details.
- Proving access to an existing channel during recovery.
- Approving a recovery channel change.
- Applying a credential change or issuing a session.

A token used to confirm a registration email must not automatically gain permission to reset the password of another account sharing the same display address.

Similarly, a recovery token should not automatically restore a revoked channel back to active state. That is a security configuration change requiring separate authority.

### Do Not Check Only at Send Time

Between challenge issuance and usage, the channel can be changed or revoked. Therefore, eligibility at send time is insufficient to accept every token later.

If messages pass through a send queue, workers should also respect current versions and active status before sending as designed. Even if sent or if an old email arrives late, the token-acceptance endpoint must reject invalidated challenges.

You cannot unsend an email already delivered to a mailbox, but you can and must invalidate the authority of the token inside that email.

## 8. Pseudocode for Verifying Channel Access Proof

The following snippet illustrates the recovery branch using an eligible channel. It is not for verifying a new channel in a pending registration state.

~~~text
function acceptRecoveryContactProof(rawToken, recoveryContext):
    digest = digestToken(rawToken)

    transaction:
        records = lockRelatedRecordsInConsistentOrder(digest)
        challenge = records.challenge
        attempt = records.attempt
        account = records.account
        contact = records.contact

        require challenge exists
        require challenge.purpose == "RECOVERY_CONTACT_PROOF"
        require challenge.usedAt is null
        require now < challenge.expiresAt

        require recoveryContext is authorized for attempt
        require attempt is active
        require attempt.accountId == account.id
        require challenge.accountId == account.id
        require challenge.recoveryAttemptId == attempt.id

        require contact.accountId == account.id
        require contact.id == challenge.contactId
        require contact.valueVersion == challenge.contactValueVersion
        require contact.verifiedForVersion == contact.valueVersion
        require account.securityVersion == challenge.issuedSecurityVersion

        require contactIsEligible(
            account,
            contact,
            attempt.requestedActions,
            currentPolicy
        )

        challenge.usedAt = now
        recordContactPossessionProof(
            attempt,
            contact.id,
            contact.valueVersion,
            now,
            challenge.id
        )

    return limitedRecoveryContext(attempt.id)
~~~

Points to maintain:

- Checking and consuming single-use tokens must be concurrency-safe.
- Account, attempt, and version bindings must be checked server-side.
- A successful proof attaches only to the intended recovery attempt.
- The outcome is not by itself a full account session.
- Final checks before credential changes must still evaluate all current conditions.

If the system records the proof and then loses connection before returning a response, resume using appropriate checkpoints and context. Do not re-enable a consumed token to fix UI errors.

If a security version is used to invalidate challenges, define which changes increment the version and handle affected attempts. Do not add a version field that channel-change or credential-change paths forget to update.

## 9. Cases Where the Verified Label Is Commonly Misapplied

### Verified Address Is Edited Directly

A profile-update endpoint changes the email without clearing or scoping verification. As a result, the new address inherits the old address's flag.

Avoid this by holding new channels in a pending state, binding verification to a version, and activating only after the proper flow.

### Confirming One Address Across Multiple Uncontrolled Accounts

A token is created for account A, yet the endpoint searches by email and marks every account with that email as verified.

Evidence must bind to a specific account-channel relationship. Having the same contact value appear in multiple places does not let one token affect all of them.

### Re-Entering a Previously Revoked Number

A phone number was removed due to suspected compromise. An unauthenticated person re-enters that number, receives an OTP, and the system immediately restores recovery eligibility.

This confuses current access with authority to modify configuration. Re-linkage requires permitted grounds, not just an OTP.

### Syncing Flags from Untrusted Sources

A data-import tool, admin API, or external integration sends a verified flag without a trust contract or corresponding evidence.

Control sources, write permissions, and flag semantics. Editing administrative metadata must not silently grant a new recovery channel.

### Work Addresses or Shared Mailboxes

An address may be reassigned to another person after staff changes. A department mailbox may be read by multiple people.

If the service permits using them, define the ownership model: whether the account belongs to an individual or organization, who is delegated, and what happens when channel access changes. Controlling an email domain does not prove personal authority over every account using that domain.

### Reassigned Phone Numbers

A previously verified number may belong to someone else later. A current OTP proves access to the current number, not that the recipient is the historical account owner.

Evaluate based on risk, additional evidence, and mechanisms to replace or retire channels. Not every case can be resolved simply by sending another SMS.

### New Channel Added After a Stolen Session

Even if the person adding a channel held a technically valid session, that session may lack sufficient assurance for sensitive changes. Policy must define when re-authentication or alternate evidence is required before adding a recovery channel.

Confirming the new channel only proves control of the new channel; it does not cure insufficient authority to add the channel.

## 10. When the User No Longer Has a Verified Channel

A legitimate user may lose their email, phone number, or code-receiving device. The verified contact requirement should not become a catch-22 loop: "to change your email, receive a code at the email you lost."

Instead, examine routes established by policy:

| Remaining Asset or Right | How It May Help | Conditions |
|---|---|---|
| Registered passkey | Authenticate to perform a channel-change or recovery branch | Verify exact requirements and action scope |
| Valid backup code kept separately | Provide proof of possession per policy | Single-use; do not assume safe if exposed alongside email |
| Another independent eligible channel | Receive challenge on permitted branch | Assess independence and assurance level |
| Existing session | May assist transition or re-authentication | Session must be eligible; do not rely solely on cookies |
| Established organization admin authority | Handle under organization-owned account model | Verify proper authority and record basis of grant |
| Appropriate enhanced verification process | Review when service holds reliable data and linkage capability | Do not collect useless documents or guarantee recovery |

If no sufficiently trustworthy route exists, access may have to remain ungranted. This is a practical boundary, not an issue to fix by letting the requester pick a new email arbitrarily.

Not every service already knows a user's legal identity. A newly submitted document may not be reliably linkable to an old account. Simply collecting more documents does not automatically make evidence stronger.

### After Eligibility to Change Channel Is Met

The process may include:

1. Verify authority to make the change via an appropriate route.
2. Place the new channel in a pending state.
3. Verify access to the exact new value.
4. Apply a waiting period or restrictions if policy requires.
5. Activate permitted recovery scope.
6. Handle old challenges, sessions, and alerts as planned.
7. Record the basis of the new linkage without storing raw secrets.

The step of verifying the new channel must never replace the first step.

## 11. Verified Contact Does Not Mean Independent or Strong Evidence

Suppose an account uses email for recovery and also sends an OTP to the same mailbox when a user loses a passkey. Both the email link and OTP are valid, yet both rely on a single control domain.

If the mailbox is compromised, an adversary can complete both.

Similarly:

- Two aliases forwarding to one mailbox do not create two independent channels.
- Backup codes stored inside an email inbox are not independent of an email compromise.
- A second channel recovered via the first channel may fall within the same compromise scope.
- A new passkey registered inside a weak recovery context does not prove prior ownership.

Policy must examine the assurance of the entire evidence set, not merely count channels labeled verified.

### When Products Accept Email as a Trust Root

Some services intentionally allow recovery solely through a linked, verified email. In that model, mailbox compromise can lead to account compromise.

Good token design remains necessary to prevent guessing, replay, and accidental token leakage. Yet it cannot eliminate the risk of delivering the right secret into an adversary's mailbox.

Documentation and user experience must accurately reflect this assurance level. Never claim an email-only flow protects against all cases of mailbox compromise.

## 12. Abuse Prevention and Contact Information Protection

### Sending and Attempting Codes

Rate-limit request creation, resends, OTP attempts, and channel selection. Combine dimensions such as account, channel, recovery attempt, and request origin.

Account-only limits can be abused to block victims from recovering. IP-only limits can affect users sharing networks or be bypassed. Evaluate denial-of-service impact and provide safe paths for legitimate users.

Never let unauthenticated callers cycle through sending codes to an arbitrary list of addresses on behalf of a target account.

### Displayed Information

A full list of recovery emails or phone numbers can leak personal data. Before appropriate authorization, responses should stay minimal and consistent with anti-enumeration design.

Partially masking values can also leak information when combined with other data. Display hints only when genuinely needed and appropriate for the viewer's verification state.

Notices such as "sent if the information is eligible" can reduce disclosure at the initiation point. However, generic notices do not replace server-side eligibility checks.

### Tokens, URLs, and Logs

Never write tokens, OTPs, backup codes, or URLs containing secrets to logs. Token-handling pages should avoid third-party resources and control exposure via referrers or analytics tools.

Do not use a GET request to complete recovery or modify credentials. Email scanners may fetch URLs automatically; proof acceptance and state changes should be designed with an appropriate confirmation action, including contextual request-forgery protections.

Logs should include account ID, channel ID, version, purpose, and reason code. Full contact values should appear only where necessary with matching access controls.

## 13. Design Review Test Scenarios

The following table lists review scenarios for this lesson, not test results of a specific system.

| Scenario | Expected Result |
|---|---|
| Email exists on profile but is unverified | Not automatically eligible for a branch requiring verified contact |
| Provider reports message delivered | Do not mark verified solely from delivery status |
| Requester enters new email when starting recovery of old account | Do not treat receiving a code at the new email as grounds to transfer control |
| Email is edited while old verified flag remains | Versioning and update flow prevent erroneous verification inheritance |
| Token for an old channel version is presented after change | Rejected via version binding or invalidation mechanism |
| Change A to B and then back to A | Do not automatically resurrect old challenges or verification results |
| Same address appears on two accounts | Token affects only the exact account-channel relationship |
| Registration verification token sent to recovery endpoint | Rejected for wrong purpose or scope |
| Channel revoked after token issuance | Token does not continue granting privileges against current state |
| Queued email arrives after channel changed | Endpoint still rejects invalidated token |
| Two requests present the same token | Only one consumption succeeds |
| Link scanner opens URL | Does not complete recovery or change credentials via GET |
| User lost channel but holds permitted independent proof | Suitable recovery or channel-change branch exists without forcing codes to lost channel |
| Only a suspected-compromised email remains | Do not treat multiple codes to the same email as independent evidence |
| Account lacks verified contact but has another permitted recovery route | Do not enforce email requirement outside that branch's policy scope |
| API or import tool sets verified directly | Only properly scoped authoritative sources and actors may produce that state |

## 14. End-to-End Example: Adding a New Channel and Recovering Later

Binh uses an account with a passkey. He wants to add a new recovery email.

An appropriate sequence could be:

1. Binh proves authority to make the change per account policy.
2. The service creates a new contact record in a pending state with a specific version.
3. The verification challenge binds to the account, record, and exact version.
4. Binh presents proof of receiving the message; the service records the verification result.
5. After required activation conditions, the channel is permitted for defined recovery actions.
6. When Binh loses his device, the system selects the channel from this configuration, never taking an arbitrary new address from the form.
7. Proof of email access is recorded on the attempt, while replacing the passkey and issuing a session still require satisfying all corresponding recovery conditions.
8. If the email is revoked or changed while the attempt is in progress, relevant decisions are re-checked before granting authority.

If someone else merely knows Binh's account name and enters their own email, receiving a code at that email does not allow them to carry out the sequence above.

The verified contact requirement is meaningful only when **linkage provenance, exact verified value, and current privilege scope** are preserved together. A standalone verified flag cannot replace those three properties.