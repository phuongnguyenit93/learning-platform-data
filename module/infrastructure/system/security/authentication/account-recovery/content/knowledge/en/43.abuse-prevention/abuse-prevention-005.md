# Referral abuse: Exploiting referral mechanisms through account recovery flows

Referral abuse is exploiting user referral mechanisms to obtain ineligible benefits: self-referring across multiple accounts, re-claiming one-time bonuses, reassigning referral attribution, or taking over accounts holding referral value.

In the account recovery module, the concern is that **regaining access must not erase identity history, recreate reward eligibility, or turn referral information into proof of account ownership**. A recovery flow may verify an OTP properly yet still introduce a vulnerability if downstream systems treat the recovered user as a new user.

Here, referral means a product's referral relationship or referral code. It is distinct from HTTP `Referer`, ad campaign tracking, and registered recovery contacts. If a product has no referral program, there is no need to add reward logic into recovery; the remaining principle is still that referral metadata never establishes account ownership.

## 1. Why does referral relate to account recovery?

A product may maintain three groups of state:

1. **Account identity:** which account exists and which login methods are bound to which account.
2. **Security and recovery:** who is proving control, which steps have completed, and which sessions remain valid.
3. **Referrals and rewards:** who referred whom, which qualifying conditions were met, and which rewards were granted.

Bugs arise when changes in the second group inadvertently overwrite or reinitialize the first and third groups.

For example:

~~~text
Account A already received a referee bonus.
A loses their phone and completes recovery.
The system updates the new email by creating profile B.
The referral service sees B as a brand-new user.
B enters a referral code and claims a first-time-only reward again.
~~~

Users might repeat this intentionally, or a legitimate user might trigger the bug accidentally. Recovery mechanisms should not require users to understand how internal services link identifiers.

OWASP lists self-referral, multi-account creation, and value-granting features like referrals as abuse-prone surfaces. This is a business logic issue, not merely checking whether input strings are well-formed. [OWASP Business Logic Security](https://cheatsheetseries.owasp.org/cheatsheets/Business_Logic_Security_Cheat_Sheet.html#protect-abuse-friendly-features).

## 2. Abuse paths to distinguish

| Abuse path | Weakness in the recovery flow | Potential consequence |
| --- | --- | --- |
| Recovering into a new profile | Using a new email or phone number as a new account identifier | Repeating new-user benefits |
| Rebinding referral codes | Allowing referrer edits inside a password-reset form | Diverting beneficiaries or misattributing origin |
| Replaying completion events | Consumers treat every recovery callback as a registration event | Granting rewards multiple times |
| Self-referral across multiple profiles | Each separate profile is treated as an independent person | One person controls both sides of the relationship |
| Taking over a referrer's account | Weak recovery flow or manipulated support | Changing payout destinations or seizing valuable accounts |
| Using referral codes for priority support | Staff treat the referrer as someone able to vouch for account ownership | Lowering verification requirements or leaking data |
| Using invitations to spread phishing | Mixing referral links with recovery messages | Recipients are steered into credential-harvesting flows |

Not every account that recovers repeatedly is fraudulent. Not every pair of users sharing a device or network is controlled by the same person. **Strictly enforceable invariants** must be distinguished from **signals requiring further evaluation**.

For example, two requests must never grant the same benefit twice—that is an invariant enforceable in data. Two accounts sharing Wi-Fi is only a weak signal of relatedness.

## 3. Invariants between recovery and referral

For an illustrative program that rewards an eligible new user once, the following can be specified:

- Successful recovery preserves the business account identity.
- Changing a password, replacing MFA, or re-registering a passkey does not turn an account into a new user.
- Changing an email or phone number does not erase prior reward history.
- Referral codes carry no authority to alter the target account of a recovery flow.
- Recovery does not automatically modify an already finalized referrer attribution.
- A policy-defined reward is recorded only once, even if requests or events are replayed.
- Successful recovery does not automatically clear all reward-restriction flags or deem all prior activity legitimate.
- A referral suspicion flag must not automatically deny a legitimate owner the ability to recover their account permanently.

Rules on when attribution locks, reward counts, and eligibility conditions depend on each product. They must be modeled explicitly; do not assume every campaign shares the same policy.

The common thread is that a recovery endpoint must never silently alter those rules.

## 4. Keep identity stable when changing authentication methods

Separate the following models:

~~~text
Account
  accountId                  business account identifier
  createdAt                  account creation timestamp
  securityVersion            security state version

Authenticator / LoginIdentity
  authenticatorId
  accountId
  type
  providerSubject
  status

RecoveryFlow
  recoveryFlowId
  accountId
  purpose
  state
  proofReferences

ReferralAttribution
  attributionId
  campaignId
  referrerAccountId
  refereeAccountId
  policyVersion
  state
~~~

Email addresses, phone numbers, and passkeys provide access to an account, but should not be treated as the entire business account identity. For example, Firebase uses `uid` to identify users and provides dedicated operations to update user attributes. [Firebase Authentication: Manage Users](https://firebase.google.com/docs/auth/admin/manage-users).

Accordingly, an application design can keep `accountId` as the stable anchor for referral history when login attributes change. This is a domain modeling decision, not a guarantee that any identity provider automatically manages the application's referral program.

### Do not automatically merge profiles to resolve duplicates

Two profiles sharing an email, device, or referral relationship are not enough to conclude they belong to the same individual. Erroneous merging can become account takeover.

Auth0 warns that insecure account linking can create unauthorized access and requires authenticating both accounts during linking flows. [Auth0: User Account Linking Precautions](https://auth0.com/docs/manage-users/user-accounts/user-account-linking#precautions).

If the product allows merging accounts:

- Use a dedicated workflow to prove authority over each involved account.
- Maintain a mapping from old identifiers to the canonical identifier to resolve history.
- Reconcile duplicate rewards before creating new benefits.
- Preserve audit trails; do not delete old ledger entries to make data look unused.
- Never use "same referrer" as evidence to auto-merge accounts.

A stable identifier prevents certain state-reset bugs. It does not prove a real-world person holds only one account.

## 5. Referral codes are not recovery evidence

Referral codes are often shared publicly or reused by design. Anyone who received an invitation may know the code.

Therefore, do not use the following as independent proof of ownership:

- A referral code entered by the account.
- The referrer's name or account.
- The count of referred users.
- Campaign metadata or attribution cookies.
- The `Referer` header or previous page URL.
- Vouching from someone claiming to be the referrer.

A validly signed code only proves the data satisfies the corresponding signature check. It does not prove the presenter is the account owner, that the accounts belong to distinct individuals, or that the reward transaction is legitimate.

Tokens must be cleanly separated:

| Data | Purpose | Authority that must not be inferred |
| --- | --- | --- |
| Referral code | Identify referral origin by campaign | Authority to reset password or replace MFA |
| Recovery token | Authorize a defined recovery step | Authority to change referrer or payout destination |
| Support case ID | Look up a case within permitted scope | Authority to receive secret account information |
| Recovery contact confirmation | A pre-registered workflow component, if supported | Arbitrary vouching authority merely from referring a user |

If a product supports recovery contacts, that authority must be configured and governed by a separate recovery policy. Never automatically promote a referral relationship into a recovery contact relationship.

## 6. Write boundaries of the recovery completion operation

Suppose a user loses MFA and satisfies the service's verification requirements. The completion operation might take the form:

~~~text
BEGIN

lock recovery flow and target account
check flow purpose, required evidence, expiry and security version
check the completion operation has not already been applied

replace or disable the authenticator according to the approved recovery action
advance the account security version
complete the recovery flow
record a stable ACCOUNT_RECOVERED event in the outbox

COMMIT
~~~

In this design, input payloads have no authority to write `referrerAccountId`, `newUserEligible`, `rewardAmount`, or `payoutDestination`.

Those fields should be rejected or stripped per an explicit API contract. Do not merely hide them in the UI while letting the backend accept and apply them.

The `ACCOUNT_RECOVERED` event is distinct from `ACCOUNT_CREATED`. Consumers must interpret the event's exact semantics and schema version rather than inferring from a generic flag such as `active=true` or `emailVerified=true`.

If changing an email is a permitted part of recovery, the business account and its history remain intact. Verifying a new email is not a new registration event.

### When recovery affects rewards

Recovery following suspected account compromise may warrant reviewing subsequent sensitive transactions. For instance, requesting a payout destination change immediately after replacing MFA may require additional verification.

Do not equate that with freezing every newly recovered account. Context such as purpose, reward type, account security state, and published policy must be considered.

If the system enforces a waiting period for sensitive changes, the wait state must be stored server-side. Never use the browser clock as an enforcement mechanism.

## 7. Record benefits using stable business keys

Processing a callback once by `requestId` is not enough. The same business event can arrive across different requests.

For an illustrative policy of "one attribution per referee in a campaign; one award per role", the model can use:

~~~text
ReferralAttribution
  attributionId
  campaignId
  referrerAccountId
  refereeAccountId
  state
  policyVersion

ReferralAward
  awardId
  attributionId
  beneficiaryRole            REFERRER or REFEREE
  beneficiaryAccountId
  rewardType
  amount
  state                      PENDING, APPROVED, GRANTED, REJECTED
  qualifyingEventId
~~~

Illustrative constraints:

~~~sql
ALTER TABLE referral_attribution
ADD CONSTRAINT uq_campaign_referee
UNIQUE (campaign_id, referee_account_id);

ALTER TABLE referral_attribution
ADD CONSTRAINT ck_distinct_accounts
CHECK (referrer_account_id <> referee_account_id);

ALTER TABLE referral_award
ADD CONSTRAINT uq_attribution_role_reward
UNIQUE (attribution_id, beneficiary_role, reward_type);
~~~

Columns in business keys must enforce appropriate non-null constraints. The example above assumes each reward type is granted only once per attribution role. If a campaign allows milestone-based rewards, the key must include a stable milestone identifier.

Do not add a new `recoveryFlowId` or per-callback UUID into the unique key and treat it as deduplication. Doing so allows every recovery to generate another reward.

The constraint `referrer_account_id <> referee_account_id` only stops an account from pointing to itself. It does not stop one person from controlling two accounts.

### Granting benefits and retries

A processing outline:

~~~text
BEGIN

lock the attribution and relevant campaign/award state
resolve the beneficiary from trusted attribution data
check the actual qualifying event and applicable policy
check eligibility, review state and campaign limits

create or load the award using the stable business key
if already granted:
    return the existing result only to an authorized caller

transition the existing award to the allowed next state
record the ledger entry and any outbound work atomically

COMMIT
~~~

Do not grant a reward solely because an event says "recovery completed." Reward eligibility must rest on actual campaign qualifying conditions, such as a qualifying action recorded by an authoritative system.

Unique keys prevent duplicating a single reward, but they do not automatically protect total campaign budgets or multi-row limits. Those limits require atomic update points or dedicated synchronization mechanisms.

If an external system must be called to disburse benefits, use stable task identifiers and recipient idempotency. A local transaction does not make a network call and persistence atomic together.

When external outcomes are unknown, reconcile before issuing a new instruction. Do not generate a different `awardId` just because one call timed out.

## 8. Detect self-referral without treating signals as proof

A new account might be created by someone else or controlled by the same person behind the referrer account. Different email addresses are not enough to distinguish the two cases.

In relation to recovery, the following signal groups can be examined:

| Signal group | Example | Interpretation limits |
| --- | --- | --- |
| Timing | Multiple accounts recover and complete reward conditions within a short window | Widespread outages can also trigger legitimate recovery waves |
| Account relationships | Multiple profiles switch to the same contact channel after recovery | Channels may be shared legitimately; context must be checked |
| Reward flows | Many attributions funnel to one beneficiary | An active legitimate referrer can also bring high volumes of real users |
| Device and network | Repeated device patterns or network origins | Families, enterprises, and schools can share these |
| Security changes | Recovery, authenticator changes, and payout destination edits in rapid succession | Could be a legitimate user who just lost their device |
| Support behavior | Repeated ticket templates or requests for staff to skip steps | Insufficient alone to conclude accounts share the same owner |

Signals are only valuable within the scope collected and used appropriately for the product. Do not default to collecting identity documents or broader device tracking merely to protect a small promotion.

Do not normalize emails by stripping dots or everything after a plus sign across all domains. Provider rules differ; erroneous merging can corrupt attribution or disrupt recovery.

Phone numbers are also not immutable personal identifiers. Designs must account for number changes, carrier reassignment, and individuals holding multiple numbers.

A useful system records decision reasons and supports review. A "fraud" label should not stem solely from sharing an IP address.

## 9. Separate abuse controls from the right to recover

Four situations can arise:

| Account control status | Referral status | Handling approach |
| --- | --- | --- |
| Appropriately verified | Legitimate benefit | Complete recovery; continue reward processing per policy |
| Appropriately verified | Suspected benefit abuse | Complete or proceed with recovery per security requirements; place reward portion into appropriate review state |
| Insufficient evidence | Benefit appears legitimate | Never use referral value to substitute for proof of ownership |
| Signs of account takeover | With or without anomalous benefits | Handle account security incident and restrict sensitive operations per risk |

Reward decisions and authentication decisions may be related, but they are not a single decision.

If every report claiming "this account commits referral fraud" locks the reported user's recovery, attackers can abuse anti-fraud features to deny service to victims. Unverified inputs must not wield overly broad authority.

Likewise, accounts with many referrals should not be exempted from recovery evidence because they are "VIP customers." Referrers also have no right to inspect the recovery progress or authentication methods of their referees.

### Feature-specific limits

Separate budgets are needed for initiating recovery requests, resending notifications, guessing codes, sending invitations, and claiming rewards. A single coarse IP limit struggles to govern each behavior accurately and easily impacts users sharing networks.

For recovery endpoints, OWASP recommends consistent responses to curb enumeration and controls against excessive requests. [OWASP Forgot Password](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#forgot-password-request).

An implementation can use server-side counter keys scoped by account, flow, source, and action with matching enforcement boundaries. Do not reset all budgets just because a user changed email or started a new flow.

For invitations, limit the ability to use the service for spam; never embed a recipient's recovery token inside a referral notification. For recovery, never require users to refer more friends as a condition for regaining access.

## 10. Support workflows and attribution adjustments

Support staff may encounter requests like:

~~~text
"I lost my phone. Please create another account for me,
move all my referrals over to the new account,
and let me claim the bonus again because this is a new email."
~~~

These are multiple operations with different permissions. Do not handle them as a single generic "profile edit."

Separate:

- Verifying and completing access recovery.
- Correcting a misrecorded attribution, if policy permits.
- Linking or migrating account identifiers.
- Adjusting recorded rewards.
- Changing payout destination or how rewards are redeemed.

Each operation type requires appropriate permissions, justification, before/after state, and case reference. For high-value changes or high conflicts of interest, approval from another authorized person may be required.

Staff should not self-approve reward adjustments tied to their own referral accounts. Valid exceptions must be recorded transparently; never delete history to fabricate a "never claimed" state.

If confirmed over-issuance is detected, use an adjustment mechanism linked to the original ledger entry per policy. Do not automatically claw back benefits based solely on an unreviewed signal.

## 11. End-to-end example: recovery does not create a new referral

Suppose campaign C has the rule: each eligible new user belongs to at most one attribution in C; both sides receive a one-time benefit after qualifying activity Q.

Initial state:

~~~text
Account A: referrer
Account B: referee
Attribution R: C, A -> B
Award W1: R, REFERRER, GRANTED
Award W2: R, REFEREE, GRANTED
~~~

B loses their MFA phone. Following appropriate verification, B replaces their MFA method and updates their email.

Expected outcome in this design:

~~~text
Account B remains B.
Attribution R remains R.
W1 and W2 remain recorded rewards.
RecoveryFlow F completes.
Event ACCOUNT_RECOVERED references B and F.
No ACCOUNT_CREATED event is emitted for B.
No W3 is created just because B recovered.
~~~

If F's completion callback arrives twice, the second delivery creates no extra rewards. If B enters a new referral code inside a self-service update request, the recovery endpoint has no authority to apply that code.

If a profile B2 exists that the user asks to link, that passes through a separate workflow. Do not assume B2 is a new user eligible for bonuses, nor automatically merge B2 into B merely because both profiles share a device.

If whoever performed F is an account hijacker, preserving attribution alone does not solve the takeover risk. Recovery evidence, single-use tokens, factor-replacement authority, and related sessions still must be protected.

## 12. Investigate incidents without erasing history

When a post-recovery reward spike is detected, reconstruct the event chain:

~~~text
accountId
recoveryFlowId
securityVersion before and after
attributionId
qualifyingEventId
awardId / business key
recording and state transition timestamps
acting principal or service
review / approval / rejection reasons
~~~

Do not log OTPs, recovery tokens, MFA seeds, or links containing secrets. Investigating referrals provides no justification to share recovery data with the referrer.

Trackable metrics include rewards blocked by duplicate keys, rate of confirmed problematic rewards post-recovery, review latency, and legitimate users impacted. Every rate requires a clear time window and denominator; rising recovery volume alone does not prove referral abuse.

Remediation should target the actual failure surface: fix consumers confusing recovery with registration, block out-of-scope attribution writes, reconcile duplicate awards, or handle confirmed account takeovers. Do not reset all referral profiles or lock every related user merely to bring counters back to desired levels.

A secure recovery flow restores access to the rightful owner, preserves account continuity, and does not reopen already consumed benefits. Referral mechanisms can continue enforcing their own policies without becoming a shortcut past identity verification.
