# Ineligible Account Conditions

## 1. Asking the Right Question About Recovery Eligibility

**An ineligible account is an account for which policy does not permit executing a specific recovery operation within the context and time under consideration.** This conclusion must be tied to the flow's purpose, method, and authority, rather than being a single generic flag `canRecover=false`.

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, users may lose a password, MFA, passkey, or authentication device. The goal is to help the right person regain control through a secure process. However, losing an authentication factor does not create a right to recover if the account has ended, is blocked by an authoritative decision, or falls outside the scope of the invoked flow.

For example:

- A deleted account must not be resurrected through a forgot-password form.
- An account that signs in exclusively through an identity provider should not necessarily be allowed to set a local password.
- An account disabled by an organization must not be automatically reopened just because a requester received an OTP.
- An active account that lacks suitable remaining evidence may need a different process rather than being marked permanently banned from recovery.

A meaningful decision must answer:

```text
Which account?
Recovering which privilege?
Via which method and channel?
Under which policy?
At which point in time?
Who or which component has authority to allow proceeding?
```

"Ineligible for the self-service MFA reset flow" and "no handling route exists at all" are two different conclusions. The system must not conflate them.

## 2. Separating Account Eligibility from Evidence and Operational Errors

### 2.1. Result Categories That Must Be Separated

| Illustrative Internal Outcome | Meaning | Handling Direction |
| --- | --- | --- |
| `ELIGIBLE` | The account falls within the scope eligible for consideration in this flow | Continue checking evidence and remaining conditions |
| `INELIGIBLE` | An authoritative rule prohibits the requested operation | Do not issue or use authority to override the rule |
| `DEFERRED` | Cannot be performed right now due to a temporary restriction | Specify re-evaluation conditions within permitted context |
| `ALTERNATE_FLOW_REQUIRED` | The current flow is not permitted or not suitable; another defined flow exists | Route to the appropriate controlled process |
| `EVIDENCE_REQUIRED` | The account can be recovered, but available evidence is insufficient | Request suitable evidence; do not auto-authorize |
| `UNDETERMINED` | Authoritative data is missing or a service error prevents a conclusion | Do not allow sensitive operations through; handle error and re-evaluate |

These names are academic conventions to express distinctions, not mandatory enum definitions.

In particular, `ELIGIBLE` does not mean the right person has been verified. It only indicates that the account and operation are not excluded at the eligibility layer under evaluation. Identity verification, token validity, attempt limits, risk policies, and authorization conditions must still follow.

### 2.2. Cases Commonly Misclassified

| Event | Can the account immediately be deemed ineligible? | Reason |
| --- | --- | --- |
| User enters a wrong OTP | No | This is typically an evidence failure or budget consumption |
| Token has expired | No | The token is no longer usable; the account may still initiate a new request per policy |
| Account-status service times out | No | Current eligibility is unknown; do not misrecord the account as banned |
| An email matches no account | Should not be treated as a real account's state | No matching subject could be resolved |
| Deleted account, standard password-reset flow | May be denied under defined lifecycle rules | The flow's purpose does not include restoring deleted accounts |
| Policy requires a different channel | The current flow may be ineligible | It does not prove all flows are prohibited |

Lumping all of these into "account ineligible" makes guidance difficult for support teams, skews metrics, and can cause automated mechanisms to lock out users mistakenly after an infrastructure incident.

## 3. Exclusion Conditions by Lifecycle and Authority

### 3.1. Terminated Accounts or No Valid Subject

Business-deleted accounts are generally not permitted to use standard recovery flows to regain access. Residual database rows, backups, or old credentials do not alter the lifecycle decision.

If the product supports restoring deleted accounts, that must be a separate operation with explicit scope, deadline, evidence, and authority. Never let a forgot-password token automatically flip an account back to active.

Accounts pending deletion must also be distinguished from deleted accounts. If there is a grace period and cancellation capability, cancellation must follow its defined flow. Signing in, changing a password, or completing recovery must not silently cancel a deletion request.

Re-registering with the same email requires an explicit identity relationship by design. Tokens or recovery decisions from an old account must not carry over to a new account merely because the email string matches.

### 3.2. Disabled or Suspended Accounts

A label such as `DISABLED`, `SUSPENDED`, or `LOCKED` is insufficient to infer every decision. You must know the reason, scope, and who has authority to lift it.

For example:

| Condition | Potentially Appropriate Decision | What Must Not Be Assumed |
| --- | --- | --- |
| Temporary lock from repeated failed logins | May allow recovery as a valid route, depending on policy | Not every locked account is barred from recovery |
| Disabled by organization administration | May block self-service or route to authorized administrators | A valid OTP does not override an organizational decision |
| Restricted due to suspected compromise | May require stronger verification or pause operations | An old session does not prove the restriction should be removed |
| Full suspension of usage rights | May disallow recovery leading to usage grants | Rotating a secret does not automatically reactivate the account |
| Only one suspected-compromised channel blocked | May block that channel while permitting another eligible channel | No need to ban the entire account by default |

These are policy choices to define explicitly, not uniform rules across every service.

A design may allow rotating a compromised secret to reduce risk while the account remains disabled. In that case, authorization must be scoped strictly to secret rotation; no active session may be issued and the disabled status must not be cleared as a side effect.

### 3.3. Conditions Determined by an Organization or Owning System

In organizational environments, recovery rights may be constrained by an administrative unit, tenant, or identity provider. The authoritative source for each condition must be identified.

For example, a person who has left an organization may still hold a phone containing an old passkey. Proof of possession of that factor does not prove they retain authorization to use the organization's account.

Conversely, an application support agent should not have authority to clear every organization-imposed restriction simply via an "MFA reset" action. Incident-handling authority, factor-replacement authority, and account-activation authority must be separated.

## 4. Accounts Outside the Scope of the Invoked Flow

### 4.1. Accounts Using an External Identity Provider

If the application does not manage a local password for an account, a local password-reset endpoint should not create a password to satisfy a request. Doing so can open a new authentication path outside organizational decisions.

Appropriate handling may redirect to an authorized workflow at the identity provider or organization administrator. Redirect targets must be determined by the system from authoritative configuration, never taken arbitrarily from client input.

Not all federated accounts are alike. Some products permit both local and federated sign-in. Eligibility must rely on the actual configuration of the specific account and operation, rather than seeing an external identity link and blocking everything.

### 4.2. Privileged Accounts, Service Accounts, and Non-Human Subjects

Policy may require a dedicated process for privileged administrators or operational accounts. In that case, the account is ineligible for a generic self-service form, though it may still have an approved handling route.

Service accounts or workloads may have no concept of an individual mailbox owner like human users do. Receiving an email by an employee must not serve as sufficient evidence to reissue keys for a high-privilege workload.

Subject types, permitted requesters, and recoverable privileges must be explicitly defined. Never let a "this is my account" checkbox turn every subject type into a personal account.

### 4.3. Accounts With Incomplete Registration

A record awaiting email verification or registration completion may not yet have full account relationships needed for standard recovery flows.

If receiving an email suffices to transition an account from unverified to active, the flow must ensure it does not accidentally retain secrets or factors pre-configured by someone else. This is a matter of onboarding semantics and ownership, not just whether a link can be delivered.

The product must choose clearly: continue registration verification, restart registration cleanly, or use a dedicated flow. Never treat "forgot password" as a way to bypass onboarding requirements.

### 4.4. Lacking a Method Matching the Requested Purpose

A passkey-only account does not necessarily have a password to reset. Likewise, an account without an enrolled MFA method should not be processed as if replacing that factor.

If the product allows adding a new method type after a recovery flow, the permission to add must be explicitly approved. A "reset" endpoint should not silently turn into "add a new way to sign in."

## 5. Temporary Restrictions and Insufficient Evidence

### 5.1. Temporary Holds Do Not Mean Permanent Bans

Situations that may cause deferral include:

- An intentional waiting period after a security change.
- Another in-progress recovery request subject to conflict rules.
- Temporarily exhausted issuance or verification budget.
- A security restriction with a re-evaluation condition.
- An authoritative approval step not yet completed.

The deferred scope and re-evaluation conditions must be recorded explicitly. "Wait longer" is not a complete rule without knowing until what milestone or event to wait.

When the wait expires, remaining state and conditions must be re-evaluated. Do not automatically permit every operation just because the clock ran out; the account may have been deleted, evidence may have expired, or another restriction may still apply.

### 5.2. Losing a Channel Does Not Prove Authority to Choose a New One

Users may no longer have their old email, phone number, backup codes, or device. That indicates the current flow may not be completable; it does not prove that a new address entered by the requester should immediately be trusted.

If an alternative workflow exists, its required evidence and authority must be defined. If no accepted evidence is available or the product does not support a suitable route, the system must deny authorization rather than lowering verification requirements just to close the request.

Nor should a permanent restriction be placed on an account simply because an unauthenticated person claims they lost all methods. Adversaries can use such claims to disrupt victims.

### 5.3. Do Not Let Anti-Abuse Controls Arbitrarily Lock Out Victims

If a handful of failed requests to a public endpoint is enough to permanently strip recovery rights from an account, anyone knowing the email can cause a denial of service against the victim.

Attempt limits need appropriate scope and duration, combining multiple dimensions and safe handling routes for legitimate users. Distinguish exhausting attempts on a single challenge from a decision to disable the account.

Switching flows or creating new requests must also not reset guessing budgets indefinitely. Protecting legitimate recoverability and stopping bots must be solved together.

### 5.4. Risk Signals Are Not Identity Conclusions

An unfamiliar IP, new device, or different location may raise verification requirements. They do not by themselves prove the user is an attacker. Someone who lost their phone typically must use a different device to recover.

Conversely, a familiar device should not override a deletion or disablement decision on the account. Risk signals and authoritative conditions must combine explicitly, never using a favorable score to bypass a prohibition.

## 6. Decision Model and Precedence

### 6.1. Inputs Require Authoritative Sources

An evaluation may require these data groups:

| Data Group | Examples | Untrusted Sources Never to Substitute |
| --- | --- | --- |
| Account identity | Internal ID, tenant, subject type | Arbitrary email or ID asserted by the client |
| Lifecycle | Active, deleting, deleted | Status flags in the browser |
| Restrictions | Reason, scope, issuing authority, revision | A boolean computed by a support page |
| Authentication methods | Local, federated, enrolled factors | Label of the button the user clicked |
| Policy | Purpose, account group, routing rules | Client-selected policy version |
| Current security state | Revocation watermark, recent changes, pending requests | Stale snapshots not checked for freshness |
| Evidence | Type, bindings, verification result and timestamp | "Verified" claims from the client |

If critical data cannot be read or is no longer sufficiently fresh under defined guarantees, do not default the account to eligible. Return an undetermined outcome or follow approved degraded handling.

Missing data must also not turn into permanently marking an account ineligible. Once the service recovers, the request can be re-evaluated from authoritative data.

### 6.2. Combining Multiple Rules Without Overriding Restrictions

An account may simultaneously have a temporary login lock, an administrative restriction, and a deletion request. Resolving one condition does not automatically clear the remaining conditions.

For example:

```text
Valid OTP received
    does not erase an organizational disablement decision

Waiting period elapsed
    does not override deleted status

Switched to a familiar device
    does not restore a revoked channel

Support agent verified one piece of evidence
    does not permit creating a factor type prohibited by policy
```

Authoritative prohibitions must be enforced across the scope they govern. A narrow-scope allow condition must not override a broader prohibition merely because it runs later in code.

Conversely, a restriction on a single channel should not automatically expand into banning every purpose unless policy states so. Scopes must be preserved to avoid both mis-granting privileges and wrongly blocking users.

### 6.3. Illustrative Pseudocode

```text
evaluateEligibility(accountReference, purpose, flow, context):
    account = resolveAuthoritativeAccount(accountReference)

    if no matching account can be resolved:
        return internal outcome subject_not_found
        map to a non-enumerating public response

    policy = selectServerControlledPolicy(account, purpose, flow)
    facts = loadRequiredCurrentFacts(account, policy)

    if mandatory evaluation data is unavailable:
        return UNDETERMINED, grant no authority

    if an authoritative rule prohibits the requested purpose:
        return INELIGIBLE with internal scope and reason

    if a relevant temporary restriction applies:
        return DEFERRED with reevaluation condition

    if the current flow is not permitted:
        if a policy-permitted alternate flow exists:
            return ALTERNATE_FLOW_REQUIRED
        else:
            return INELIGIBLE for the evaluated flow and purpose

    if current evidence is insufficient:
        return EVIDENCE_REQUIRED

    return ELIGIBLE for the evaluated account, purpose, and context
```

This ordering is an example of one policy, not a universal algorithm. A real system must define how multiple simultaneously true conditions are handled and which reason is selected for display to each audience.

An `ELIGIBLE` outcome here is still not access permission. It must be combined with verification and authorization decisions at the point of execution.

### 6.4. Scoped and Timestamped Decisions

Rather than storing only a boolean, an evaluation result can be described by:

```text
decision_id
account_id
tenant_id
recovery_purpose
flow_id
policy_id
account_revision
restriction_revision
evaluated_at
decision
reason_code
permitted_next_step
reevaluation_condition
```

This is a conceptual data model. Not every field must be a separate column, but the corresponding semantics must exist in the design.

This result should not be handed to the client and trusted indefinitely. If a decision needs to be reusable, it must be bound to the right subject, purpose, expiration, integrity, and re-check conditions. A recent evaluation timestamp does not guarantee the account will not change immediately afterward.

## 7. Enforcing Eligibility at Every Authorization Point

### 7.1. Do Not Check Only on the First Form

The following points may require evaluating or re-confirming relevant conditions:

1. Upon intake and selecting usable flows.
2. Before issuing challenges or tokens for an account.
3. When accepting recovery evidence.
4. When authorizing factor enrollment.
5. When applying the final change.
6. When issuing a post-recovery session or usage rights.

The depth of checking at each point depends on architecture and operation impact. What is unacceptable is checking once in the UI and letting all subsequent endpoints trust that snapshot.

If a user arrives via a mobile API, support tooling, or an alternate flow, authoritative decisions must still apply. A rarely used path must not become a bypass around account eligibility rules.

### 7.2. Valid Token When the Account Is No Longer Eligible

Suppose a request is created while the account is active. The token is unexpired, unused, and matches the purpose. Before the token is used, an authorized administrator disables the account.

If current policy forbids that operation for disabled accounts, the token must be rejected or routed to the appropriate process. Token lifetime is only one condition, not a guarantee that all recovery privileges remain intact until expiration.

The same applies when an account is deleted, a factor is revoked, or a new security decision occurs. Tokens must not carry an `eligible=true` copy used to bypass the authoritative current state.

### 7.3. Preventing Check-Then-State-Change Races

A race scenario:

```text
T1: Recovery reads account as active
T2: Administration writes a restriction prohibiting recovery
T3: Recovery replaces MFA based on the T1 snapshot
```

If the requirement is that the restriction at T2 must prevent the change at T3, the final write must verify the corresponding authoritative conditions. State revisions, security watermarks, conditional updates, or suitable coordination mechanisms can be used.

A local transaction does not automatically make data in an external administrative system consistent. With caches, asynchronous messaging, or multiple services, specify propagation delays and practical guarantees. If mandatory conditions cannot be confirmed as still satisfied, do not let sensitive operations proceed.

On conflict, re-evaluate or reject per policy. Never mutate account state back to `ACTIVE` just to make a recovery transaction succeed.

### 7.4. Revoking Issued Authority and Handling Residual State

When an account becomes ineligible, identify affected in-flight tokens, setup grants, and active requests. Invalidation mechanisms may rely on stored state, revocation watermarks, or point-of-use checks.

An issued but unused grant must not continue authorizing changes simply because no background job has purged it yet. Usage points must honor designed revocation mechanisms.

If a change completed before a restriction took effect, handling sessions, factors, and aftermath is a separate decision under current authority. Recording a new denial reason does not automatically roll back prior operations.

## 8. Safe Responses and Next Handling Routes

### 8.1. Separating Internal Reasons from Public Messages

A public endpoint should not immediately reveal that an email belongs to a deleted account, a suspended account, or a specific tenant.

Example intake message:

> If the information matches a supported method, next instructions will be sent through the corresponding channel.

Exact wording should fit the product and actual behavior. Never promise to send instructions if the system has no intention of sending them; a status message must reflect what that status actually means.

Privacy also requires considering HTTP status codes, response structure, processing timing, rate-limiting behavior, and status-query endpoints. Using the same UI text is insufficient if the API returns a distinct reason code per account state.

In the backend, specific reasons are still needed for investigation. Hiding details from unauthorized callers does not mean eliminating decision explainability.

### 8.2. Detailed Guidance Matched to Authorization to Know

Within an appropriately verified context, more specific guidance may be needed:

| Outcome | Content Potentially Appropriate in Authorized Context |
| --- | --- |
| Local flow does not support the account | Direct to the authoritative sign-in or administrative process |
| Additional evidence required | State next step and scope limits of current authority |
| Awaiting time condition | State the milestone or re-evaluation condition enforced by the system |
| Administrative restriction present | Direct to the party authorized to view and handle the restriction |
| No supported route remains | State boundaries clearly without promising recovery by all means |
| Undetermined due to operational error | Notify that processing is temporarily unavailable and provide safe retry guidance |

Even here, full investigation data or all anti-fraud rules do not need to be exposed. The right to receive information must remain separate from the right to modify the account.

### 8.3. Manual Support Is Not Authority to Override Every Condition

A support procedure must specify:

- Which reasons an agent may view.
- Which evidence is collected and accepted.
- Who has authority to lift each restriction type.
- Which decisions require additional approval.
- Which privileges are granted after handling.

If an organization has not reactivated an account, support verifying the right person does not automatically restore membership. If an account is deleted and has no permitted restoration flow, a password-reset button must not be used to reopen a backdoor.

Do not ask users to send passwords, active OTPs, or backup codes to support staff as a default verification method. Verification processes must be purposefully designed, minimize secret collection, and remain auditable.

## 9. Illustrative Scenarios

### 9.1. Lost MFA on an Organization-Disabled Account

Binh lost the phone containing MFA and still controls the email. The organization previously disabled the account because Binh no longer has permission to use the system.

Binh receiving an email code does not alter usage rights. If policy prohibits self-service in that state, the backend does not grant MFA replacement leading to sign-in. Organizational workflows, if any exist, must govern reactivation and granted rights.

Here, the question is not merely "can MFA be reset." Silently restoring membership or sessions through factor reset must be prevented.

### 9.2. Active Account Where Local Password Flow Is Disallowed

Chi signs in through an identity provider managed by the organization. The application does not allow this account to have a local password.

When Chi uses the application's forgot-password form, the result for the local flow is ineligible or alternate-flow-required. The backend does not create a new password just because Chi controls the email.

If routing to the identity provider, the application chooses the destination from trusted configuration. Requesters must not inject a different URL to turn recovery guidance into a phishing redirect.

### 9.3. Valid Token After the Account Was Deleted

Dung was issued a token while the account was active. Afterward, a deletion decision took effect. Dung or a token holder opens the link before token expiration.

The token must not be permitted to reset the password and write the account back to active. If a restoration workflow for deleted accounts exists, the requester must go through that specific workflow with its dedicated conditions and authority.

If a new account is later created with the same email, tokens from the old account must not apply to the new account.

### 9.4. Status-Read Error Is Not a Banned Account

Ha has sufficient evidence, but the restriction-management service is failing. The backend cannot confirm whether the account has an active blocking decision.

Do not auto-allow because the evidence looks good. At the same time, do not record `account_permanently_ineligible=true` merely to close the request. The proper outcome is undetermined, blocking the sensitive operation per policy and re-evaluating once data is available.

### 9.5. Bot Attempting to Exhaust Recovery Capability

A bot knows Mai's email, initiates requests, and continuously submits wrong codes. If the system turns every wrong OTP into a permanent account ban, the bot succeeds without guessing correctly.

The design needs controlled attempt limits, preserving necessary abuse history across new requests while offering safe handling for Mai. Neither allow unlimited guesses nor let unauthenticated public input strip long-term recoverability from a victim.

## 10. Decision Trails and Operational Observability

### 10.1. Structured Reason Recording

Internal reason codes can look like:

```text
ACCOUNT_LIFECYCLE_BLOCKS_PURPOSE
ADMINISTRATIVE_RESTRICTION_ACTIVE
LOCAL_RECOVERY_NOT_SUPPORTED
ACCOUNT_TYPE_REQUIRES_DEDICATED_FLOW
TEMPORARY_RECOVERY_HOLD
REQUIRED_EVIDENCE_NOT_AVAILABLE
AUTHORITATIVE_STATE_UNAVAILABLE
```

These are illustrative names for reason codes in a recovery system. Reason codes should accompany scope and outcome so that not every reason is misread as `INELIGIBLE`.

Audit trails should suffice to identify the internal account, purpose, flow, policy version, relevant state or revision, timestamp, and decision. Do not log OTPs, tokens, passwords, or unnecessary sensitive evidence.

When multiple restrictions exist, retain enough detail to explain why clearing one restriction still does not allow proceeding. Picking one primary display reason should not drop remaining active conditions.

### 10.2. Separating Denials from Undetermined Outcomes

Worthwhile categories to monitor include:

- Excluded by lifecycle or authoritative restriction.
- Routed to an alternate flow.
- Missing evidence.
- Deferred due to budget or time conditions.
- Undetermined due to state or policy read errors.
- Rejected at the final step because conditions changed.

If `UNDETERMINED` spikes after an infrastructure failure, do not report that users suddenly began failing eligibility rules more often. If rejections on an older API are unusually low, investigate whether that path bypasses rules rather than assuming it offers a better experience.

Track metrics by category and flow type within permitted data boundaries. Do not expose account status details on public dashboards or in anonymous responses.

## 11. Properties to Preserve in the Specification

| Situation | Property to Guarantee |
| --- | --- |
| Account is eligible but requester lacks evidence | Do not authorize based solely on eligibility result |
| Account has an authoritative prohibition on the operation | Valid token or familiar device does not bypass the decision |
| Account has only one channel banned | Do not infer all flows are banned, nor allow unapproved channels |
| Federated account without permitted local password route | Do not create a new login method via reset endpoint |
| Account with incomplete onboarding | Do not use recovery to bypass verification and ownership semantics |
| Waiting period expires | Re-evaluate remaining conditions before granting authority |
| Authoritative data is unreadable | Do not default to allow and do not assign a false permanent ban |
| State changes after initial evaluation | Authorization or write step enforces current conditions per defined guarantees |
| Manual support intervenes | Only properly authorized actors can lift the corresponding restriction |
| Bot submits bulk invalid evidence | Public errors cannot easily cause permanent loss of victim recovery rights |
| Old account deleted, email reused | Do not apply old account's tokens or decisions to the new subject |
| Unauthenticated caller probes status | Receives no internal reasons or account details beyond authorized scope |

Ineligible account conditions must be modeled as decisions carrying scope, reason, and authoritative source. Only then can a system accurately deny prohibited operations, direct users to appropriate paths, and prevent a valid token from becoming a bypass around account lifecycle or restrictions.