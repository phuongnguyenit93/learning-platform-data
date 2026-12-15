# Account Age Restrictions on Recovery

## 1. What Does Account Age Mean in Recovery Eligibility?

**Account age restrictions are rules that use the elapsed time since a trusted account-creation milestone to decide whether a type of recovery request can proceed, must wait, or needs to be handled via another branch.**

In the Eligibility Rules chapter of the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, these rules may apply when recovering a password, MFA, passkey, or authentication device. Specific scope must be defined by policy; no single threshold fits every product and every operation.

Here, "account age" refers to the lifetime of an account entity in the system, not the user's personal age. Nor does an account created long ago mean the person requesting recovery has controlled it for that long.

For example, a policy might restrict a factor-replacement recovery branch for newly created accounts while still permitting password resets if sufficient evidence is provided under an appropriate flow. Those are two separate scope decisions, not a single generic "new accounts unsupported" flag.

Most importantly: **passing an account-age gate only clears one screening condition; it does not prove the requester's authority and does not grant permission to change authentication factors.**

## 2. Why Account Age May Relate to Risk

### 2.1. Limiting Certain Abuse Paths Right After Registration

Registration, factor-setup, and recovery flows may impose different requirements. If a recovery branch is weaker, an adversary might attempt to use it right after creating an account to bypass a setup-stage requirement.

For instance, a system might require confirming an additional factor yet allow support staff to remove that requirement through a lenient support branch. An age restriction can slow some exploitation, though the root problem remains inconsistency across policies.

Abuse patterns may also include bulk account creation to trigger mass recovery requests or using new accounts to overload delivery channels and support teams. Age rules can serve as one control layer in that model.

However, the specific abuse vector the rule mitigates should be identified. If the issue is mass email sending, rate limiting at the initiation point is still necessary. An age check placed at the final step will not prevent costs already incurred in earlier steps.

### 2.2. Limits of a Waiting Period

Adversaries can create accounts and wait out the required duration. They can also compromise long-standing accounts. Therefore, an old-enough account must never be assumed safe by default.

Account age does not replace:

- Proof that the requester has authority over the account.
- Verification of the right to use recovery channels or factors.
- Checking the scope of permitted operations.
- Single-use token, expiration, and replay controls.
- Compromise-signal evaluation and session handling.
- Throttling automated or bulk requests.

A brand-new account may belong to a legitimate user who genuinely lost a device. An old account may be abandoned, hold outdated contact data, or already be compromised. Policy must address these realities rather than using age as a sole measure of identity.

### 2.3. Cost to Legitimate Users

Users may forget their password on registration day, lose their phone after setting up MFA, or create a passkey on a device that soon becomes unusable.

If all recovery routes are blocked by age, new accounts can be stranded without any way to regain control even when users hold appropriate evidence. Designs must weigh restriction scope and permitted handling routes from the start.

Users should not be forced to create another account just to circumvent a condition. Doing so fragments data, permissions, and records without resolving control of the original account.

## 3. Distinguishing Account Age from Other Durations

| Quantity | Starting Milestone | Relevance to Recovery |
| --- | --- | --- |
| Account age | Account-creation milestone recognized by the system | Evaluates conditions tied to the account's existence duration |
| Verified recovery address age | Milestone when channel was verified or accepted under policy | Evaluates stability and validity of the channel used for recovery |
| Authenticator factor age | Milestone when factor was validly attached | Evaluates newly added or recently changed factors |
| Time since last security config change | Event changing email, MFA, passkey, or related configuration | Applies post-change limits if policy requires |
| Case waiting time | Intake, approval, or processing milestone | Manages progress and when continuation is permitted |
| Session age | Session creation or authentication milestone | Evaluates access context and re-authentication requirements |
| Inactivity duration | Most recent valid activity as defined by the product | Evaluates dormant accounts or contexts with sparse recent telemetry |
| Organization membership duration | Milestone attached to an organization or management domain | Evaluates that organization's scope and policies |

A three-year-old account may have had its recovery email changed minutes ago. Using account age to skip conditions meant for new channels can send recovery authority to a channel an adversary just changed.

Similarly, a long-standing global account may have been added to an organization only recently. Global age does not prove organizational governance relationships are established or newly granted administrative rights are legitimate.

These durations need distinct field names and rules. Never use a single `created_at` field to simultaneously represent account creation, data import, and channel verification dates.

## 4. Determining the Creation Milestone and Calculating Age

### 4.1. Choosing an Authoritative Event

A usable definition is the timestamp when the backend records successful account creation. This must be an account lifecycle event, not when the user opened a form or when the browser submitted a request.

The milestone used should possess appropriate properties:

- Recorded by an authoritative component.
- Bound to the exact account entity and governance domain.
- Not editable by ordinary users or regular staff to bypass conditions.
- Clear provenance across data imports, migrations, or restorations.
- Stored and compared using consistent instant semantics.

If the system has provisional, incomplete, or unverified initial states, specify which milestone applies. A provisional record sitting for days does not necessarily carry the same meaning as a validly established account.

Active status and account age remain two distinct conditions. Meeting an age requirement does not make a disabled account eligible for recovery.

### 4.2. Using Server Time and Clear Conventions

A conceptual formula:

```text
account_age = evaluation_time - trusted_account_created_at

eligible_after = trusted_account_created_at + minimum_account_age

Time condition satisfied when:
  evaluation_time >= eligible_after
```

`evaluation_time` must come from a trusted server time source. Browser clocks, user-supplied dates, or device time zones must not dictate the outcome.

Policy should also clarify whether "days" mean fixed elapsed durations or calendar days. For example, 48 hours from an instant differs from "after two calendar days in local time."

In policies using fixed durations, storing and comparing instants under a consistent standard such as UTC avoids confusion. User time zones may aid displaying wait times, yet should not alter the eligibility condition.

### 4.3. Example Right at the Boundary

Suppose one illustrative recovery branch requires the account to exist for at least 48 hours. This is a hypothetical figure to explain the calculation, not a generally recommended duration.

```text
trusted_account_created_at = 2026-06-01T10:00:00Z
minimum_account_age        = 48 hours
eligible_after             = 2026-06-03T10:00:00Z
```

| Evaluation Instant | Outcome of Age Condition Alone |
| --- | --- |
| 2026-06-03T09:59:00Z | Not yet met |
| 2026-06-03T10:00:00Z | Met if policy uses greater-than-or-equal comparison |
| 2026-06-03T10:01:00Z | Age condition met; other conditions must still be evaluated |

Do not round age down or up to whole days and apply a rule inconsistent with the specification. Displaying "2 days" to users does not necessarily match the precision needed for boundary decisions.

### 4.4. Missing Data, Future Dates, and Clock Skew

If the creation milestone is missing, invalid, or in the future beyond acceptable clock tolerances, the system has no basis to assert the account is old enough.

Never substitute missing values with a very old date so calculations always pass. Nor treat a negative difference or conversion failure as zero and proceed without recording the cause.

Provide a state such as "age data uncertain" with an appropriate handling path. This state differs from concluding the user is malicious or permanently barred from recovery.

Time-source failures are also no reason to silently disable rules. When a mandatory condition cannot be evaluated, the system should not grant authority on the assumption the condition passed.

## 5. Scoping Rules by Action and Recovery Route

### 5.1. Do Not Apply a Restriction Broader Than Its Goal

A policy should specify at least:

| Component | Content That Must Be Clear |
| --- | --- |
| Applicability | Which account types, organizations, or governance domains |
| Action | Password reset, MFA replacement, new passkey enrollment, or channel change |
| Recovery route | Self-service, backup method, support, or dedicated branch |
| Timestamp milestone | Which event is used to compute age |
| Threshold | Value, unit, and boundary comparison rule |
| Outcome when unmet | Wait, route to review, or branch unsupported |
| Handling uncertain data | Who has authority to verify data sources and proceed |
| Exceptions | Whether permitted, conditions, and approval authority |
| Versioning | When rule takes effect and how it applies to open requests |

A configuration containing only `minimum_age_days` without naming target actions and routes easily leads to over-blocking or missed alternate paths.

### 5.2. Example of a Hypothetical Policy Set

| Action or Route | Age Condition in Example | Conditions Still Required |
| --- | --- | --- |
| Password reset via accepted method | No separate age restriction | Evidence, reset authority, anti-abuse, and post-change handling |
| Self-service branch to replace lost factor | Minimum 48 hours | Suitable evidence and branch-specific risk conditions |
| Changing a recently updated recovery channel | Do not decide solely by account age | Channel rules, recent-change rules, and authority |
| Support branch with additional checks | Per branch-specific policy | Authority is not inherited merely by reaching an agent |
| Registering passkey after recovery grant | Follow rules of the authorizing branch | Check registration binds to right account, scope, and new factor rules |

This table illustrates scope separation; it does not mandate products have those exact branches or use 48 hours.

If age is mandatory across an entire category of change, the support branch must not bypass it silently. If policy restricts only one self-service path, another path may be evaluated under its own approved conditions. Distinguish these two designs right in the specification.

### 5.3. Clearing the Age Gate Is Not an Allow Decision

A conceptual decision can be expressed as:

```text
Considered for recovery grant
    = correct account and scope
      AND eligible account status
      AND applicable age condition met
      AND evidence satisfies policy
      AND risk and anti-abuse requirements met
      AND required approvals remain valid
```

Account age must never be combined with an "OR" to replace evidence: "sufficient evidence OR account is old enough" would let someone who merely knows a long-standing account's identifier proceed.

Likewise, an unverified recovery method does not become trustworthy simply because the account has existed for a long time. Each condition must preserve its proper meaning.

## 6. Isolated Evaluation Model for Age Conditions

### 6.1. Returning Explicit Results

An age-gate function can return the following internal results:

| Result | Meaning |
| --- | --- |
| `NOT_APPLICABLE` | Policy fully resolved and no age condition applies to this scope |
| `AGE_GATE_PASS` | Applicable age condition met at evaluation time |
| `WAIT_FOR_AGE` | Trusted milestone known, but duration not yet reached |
| `AGE_DATA_UNCERTAIN` | Insufficient data or trustworthiness to compute age |
| `POLICY_UNAVAILABLE` | Applicable policy could not be resolved or configuration is invalid |

Avoid returning the same `false` value for too young, missing data, and configuration read errors. Those cases require different handling.

In particular, failing to find configuration does not mean policy confirmed there is no restriction. Returning `NOT_APPLICABLE` requires affirmative confirmation that the rule does not apply within the evaluated scope.

### 6.2. Illustrative Pseudocode

```text
evaluateAccountAgeGate(account, action, route, policy, evaluationTime):
    require accountWasLoadedFromAuthoritativeScope()

    if not policy.isResolvedFor(account, action, route):
        return POLICY_UNAVAILABLE

    if not policy.ageRuleApplies(account, action, route):
        return NOT_APPLICABLE

    rule = policy.resolvedAgeRule
    if not rule.hasValidNonNegativeDuration():
        return POLICY_UNAVAILABLE

    createdAt = account.trustedLifecycleStart
    if not isTrustedInstant(createdAt):
        return AGE_DATA_UNCERTAIN

    if not isTrustedEvaluationTime(evaluationTime):
        return AGE_DATA_UNCERTAIN

    if evaluationTime < createdAt:
        return AGE_DATA_UNCERTAIN

    ageGateOpensAt = checkedAdd(createdAt, rule.minimumDuration)
    if ageGateOpensAt could not be calculated safely:
        return AGE_DATA_UNCERTAIN

    if evaluationTime < ageGateOpensAt:
        return WAIT_FOR_AGE(ageGateOpensAt, policy.version)

    return AGE_GATE_PASS(policy.version, evaluationTime)
```

This pseudocode evaluates only a single gate. It does not verify the requester, issue tokens, or modify factors. The input account must have been loaded using an authoritative identifier and scope; never feed a client-asserted creation date into the function as trusted data.

Time addition must handle out-of-range values and misconfigurations explicitly. Never allow integer overflow or conversion bugs to turn a large threshold into a negative duration that passes automatically.

### 6.3. Diagram Converging on Remaining Conditions

```mermaid
flowchart TD
    A[Read exact account, action, and route] --> B{Policy resolved?}
    B -->|No| C[Grant no authority; handle policy error]
    B -->|Yes| D{Age condition applies?}
    D -->|No| E[Evaluate remaining conditions]
    D -->|Yes| F{Creation milestone and eval time trusted?}
    F -->|No| G[Handle uncertain data]
    F -->|Yes| H{Age-gate open instant reached?}
    H -->|Not yet| I[Wait or evaluate another permitted route]
    H -->|Reached| E
    E --> J{Evidence, scope, and risk all met?}
    J -->|Not yet| K[Change authority not yet granted]
    J -->|Met| L[Consider scoped recovery grant]
```

Passing through either "not applicable" or "reached" leads to the remaining conditions. No path proceeds directly from account age to deleting MFA or creating a full session.

## 7. Handling Waiting Periods Without Wrongly Locking Accounts

### 7.1. Restrict One Request, Do Not Disable the Account by Default

When a recovery route has not yet met the age condition, the system may store a waiting state on the case or return appropriate guidance. That does not require invalidating the owner's still-valid passwords, passkeys, or sessions.

A public form should not let outsiders lock someone else's new account merely by submitting a recovery request. Access restrictions must have separate grounds and policies.

Resubmitting the same request should also not push the age milestone forward. Age is measured from the account event, not the user's latest button click, unless the product enforces a separate explicitly defined cooldown.

### 7.2. Communicating Clearly What the Re-Evaluation Time Means

For an appropriately authorized viewer, a message might state:

> This recovery branch does not yet meet the timing requirement. The age condition can be re-evaluated starting at the displayed time. Other verification requirements still apply.

The time the age gate opens is not a promise that recovery will succeed immediately at that moment. Evidence may be unmet, account state may change, or applicable policy may need re-checking.

On public surfaces, avoid revealing account creation date, exact age, or whether the account exists simply to explain a restriction. A generic response may be preferable; details should appear only in contexts with matching authorization.

If a countdown is shown, it only helps users understand timing. The server still decides the condition. Changing device clocks or modifying client UI must never bypass limits.

### 7.3. Do Not Extend Tokens to Span Waiting Periods

Account age and token lifetime are two independent quantities. Verification tokens or recovery grants that expire during a wait must not be auto-extended merely because the account will be old enough later.

A design may preserve a waiting case without preserving an indefinitely usable secret. When resuming, the system must collect or verify still-valid evidence per policy.

Passing time should also not trigger automatic password changes, MFA removal, or factor enrollment. Any job waking a case must re-evaluate current conditions and permit only the appropriate next step within scope.

### 7.4. Preserving Anti-Abuse Protections During Waits

Waiting requests can be submitted repeatedly to create load or harass users. Appropriate throttling, coalescing, or duplicate-request detection is needed.

Age rules do not replace notification rate limits, anti-enumeration, or evidence attempt limits. Nor should repeated reminder emails be sent to an unverified account simply because multiple waiting cases exist.

## 8. Exceptions and Alternate Recovery Methods

### 8.1. Exceptions Must Be Defined, Not Inferred from Urgency

Users who lose a device right after registration may need urgent help. Urgency helps determine priority, yet does not by itself constitute proof of identity or authority.

If policy permits exceptions, it must state clearly:

- Which restriction types may be substituted or waived.
- Which additional evidence and reviews are required.
- Who may propose and who may approve.
- Exact operation scope, lifetime, and target subject.
- Decision audit trail and outcome monitoring.

A "VIP customer" note or an override button in support tooling cannot replace this decision framework. If an age condition is mandatory with no exceptions, staff must not edit creation timestamps to make the condition pass.

### 8.2. Enrolled Fallbacks May Lead to Another Route

Suppose a user recently created an account yet still holds an enrolled, policy-accepted backup factor. They may be routed to a branch using that factor if that branch has eligible conditions.

Do not call this "bypassing the age check" when in fact evaluating a different branch not subject to the same restriction. Decisions must record exact branch, evidence, and scope so validity can be audited.

Conversely, simply renaming an endpoint or switching from web to mobile app does not create a branch with a weaker policy. The same action must not accept weaker requirements just because a user found a different client interface.

### 8.3. Recovery While Holding an Active Session

A user still signed in on one device has extra context, though the session may be stale or stolen. Assess whether the session holds sufficient authority for factor changes or requires additional authentication.

If the operation is routine factor management and the user satisfies all conditions, apply that operation's policy. If actually using recovery to replace a lost factor, do not strip restrictions solely because a login cookie remains.

### 8.4. Suspected Compromise Before Reaching Eligible Age

A new account can still be compromised. The system must remain able to accept reports and assess risk even when a factor-replacement branch is under an age restriction.

Policy-permitted protective actions may need to execute based on corresponding evidence and authority. Incident handling should not be stalled across the board simply because an account is too new for one recovery type.

However, an outsider submitting a report does not automatically gain the right to disable all of the owner's methods. Stopping unauthorized access and granting recovery rights to the reporter must be evaluated separately.

## 9. Imported Data, Restoration, and Account Lifecycle

### 9.1. Separating Original Creation Time from Import Time

An account imported from a legacy system may carry multiple milestones:

```text
original_created_at : historical timestamp supplied by legacy source
imported_at         : timestamp imported into current system
local_recorded_at   : timestamp local record was created
```

No single milestone is automatically right for every policy. If using the historical timestamp to compute age, the system must know whether the source is trustworthy and whether the mapping references the exact same account.

A creation-date field self-reported by an import file should not turn brand-new accounts into long-standing ones without provenance checks. Conversely, using import time for all legacy accounts may trigger mass restrictions against legitimate users.

Design must store original milestone, source, and clear selection rules. When uncertain, enter an uncertain-data state rather than picking whichever timestamp favors granting access.

### 9.2. Deletion and Recreation Do Not Inherit Age by Default

If an old email is used to create a new account, that may be a new entity. Do not borrow the deleted account's creation date merely because the email string matches.

Recovery privileges must bind to appropriate identifiers and lifecycles, not solely to reusable contact addresses. A token from an old entity must never become authority to modify a new entity.

If the system genuinely restores the same account from archived state, preserving the original creation milestone must follow lifecycle definitions and data-restoration controls. Neither arbitrarily reset creation date to today nor keep old dates carelessly.

### 9.3. Global Accounts and Organization Membership

In multi-organization systems, define which entity a rule applies to. A global account may be old, while membership, administrative privileges, or identity links within a specific organization were created recently.

If the goal is limiting abuse of newly granted organizational rights, global account age may be the wrong metric. Use a separate rule with its own name and data source rather than silently changing what account age means.

The server must enforce the exact scope. Never allow the client to pick an organization with lighter rules to satisfy age checks for a change belonging to another organization.

## 10. Re-Evaluating Conditions at Critical Points

### 10.1. Early Checks and Pre-Impact Checks

Checks at intake help guide users to the right branch. However, results at that time do not guarantee eligibility at authorization or change-application time.

Milestones commonly needing definition in design:

| Milestone | Purpose of Evaluation |
| --- | --- |
| Request intake | Select branch and guidance; do not alter account |
| Before costly verification steps | Avoid unnecessary collection or processing if policy disallows the branch |
| Before issuing recovery grant | Confirm applicable conditions currently pass |
| Before executing change | Check grant, scope, validity, and mandatory conditions at time of use |
| Resuming waiting case | Re-evaluate data, policy, and evidence instead of trusting old labels |

Under a stable clock model, account age generally increases. Even so, related conditions can change: the account is disabled, data provenance is corrected, a new policy takes effect, or the case switches to another branch.

### 10.2. Policy Version Is Not a Permanent Entitlement

Record the policy version used for each decision. Design must also specify which version applies to open cases and issued grants when policy changes.

Do not automatically pick whichever version has the lowest threshold. If new rules require re-evaluating unexecuted requests, the system must do so. Where valid transition rules exist, transition scope and duration must be clear.

When an applicable policy version cannot be resolved, do not assume the age condition is waived. This is a policy-resolution error to handle, not an allow decision.

### 10.3. Contention Between Requests and Lifecycle Changes

Two cases may be open concurrently for one account. One case becoming old enough must not automatically approve the other, nor permit reusing evidence or tokens beyond allowed limits.

If the account is deleted, restored, or remapped while a case waits, execution rights must be checked against the exact current entity and lifecycle. Never re-lookup by email and apply old grants to a newly matched account.

Consistency mechanisms must protect decision and execution steps. Passing an age check is one input to a decision; it does not replace single-use constraints or concurrent-update controls.

## 11. Examples Combining Conditions

### 11.1. New Account Lost Phone, Still Holds Backup Method

Minh created an account 20 hours ago and lost the phone used for MFA. In this example, self-service branch R for replacing a factor has a 48-hour restriction.

If Minh picks branch R, the age condition alone evaluates as unmet. The system should not delete MFA or lock all sessions simply upon receiving the request.

If Minh still holds a valid backup factor and the product offers branch S permitting it, branch S must be evaluated under its own policy. Never treat 20 hours as satisfying 48 hours; nor pretend branch R was approved.

If no suitable route exists, instructions for waiting or extra handling must be clear. When the age-gate time arrives, evidence and authorization must still be checked.

### 11.2. Long-Standing Account Whose Channel Just Changed

Ha has a three-year-old account, yet the recovery email was just changed during suspicious activity.

The account age condition may pass. That does not make the new email a safe channel. Rules for recent changes, evidence, and compromise signals must still apply.

Sending tokens immediately to the new channel simply because the account is old misuses the age condition. Random, single-use tokens do not fix granting authority to the wrong recipient.

### 11.3. Legacy-Imported Account Missing Trusted Creation Date

An import batch contains only contact addresses and creation dates of unknown provenance. The system does not yet know whether to trust the historical date or the import date.

The proper result is uncertain age data for rules requiring that input. Do not assign an arbitrarily old date just to boost recovery success rates.

An authorized data-handling workflow may reconcile provenance, record decisions, and correct mappings. That must stay separate from user recovery requests; case handlers must not arbitrarily edit creation dates to clear conditions.

## 12. Decision Trails and Specification Criteria

An evaluation record may store the following under appropriate access controls:

```text
recovery_case_reference
target_account_reference
account_lifecycle_reference
action_and_route
policy_version
age_rule_identifier
trusted_creation_source
evaluation_time
minimum_duration
age_gate_result
age_gate_opens_at_if_known
exception_decision_reference_if_any
```

Passwords, OTPs, raw tokens, or full evidence do not need to be logged to prove an age check ran. Controlled references and outcomes are generally more appropriate.

Operational metrics should distinguish under-age, uncertain data, policy errors, and evidence rejections. Lumping everything into "user ineligible" prevents operations teams from noticing a data-import bug blocking users in bulk.

The following situations should be explicitly covered in specifications:

| Situation | Conclusion to Preserve |
| --- | --- |
| Immediately before the time boundary | Condition not met before defined milestone |
| Exactly at the boundary | Follow published comparison rule; no arbitrary rounding |
| Time zone or device clock changed | Does not alter server decision |
| Missing creation date or date in future | Never assume old enough |
| Configuration unreadable | Do not confuse with policy not applicable |
| Account old enough but evidence fails | Do not authorize based on age alone |
| Old account recently changed recovery channel | Still evaluate channel and recent-change rules |
| Token expires during wait | Do not auto-extend or reopen consumed grants |
| Request submitted repeatedly | Do not reset account age or arbitrarily lock access |
| Same email used for a new account | Do not inherit age or privileges of old entity |
| Waiting case transitions to a new policy | Apply authoritative transition rules |
| Staff proposes an exception | Verify proper authority, evidence, scope, and audit trail |

An age rule is meaningful when it specifies which abuse path it mitigates, which entities and actions it applies to, which time data it relies on, and what next step follows. When those boundaries are clear, account age supports recovery decisions while preserving the role of identity verification, single-use tokens, anti-abuse controls, and session management.