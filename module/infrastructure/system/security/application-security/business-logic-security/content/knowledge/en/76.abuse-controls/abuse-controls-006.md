# Permanent account restriction

## Lesson objectives

In the **Abuse Controls** chapter, a permanent account restriction is a decision to maintain a set of restrictions on an account without an automatic expiration time. Depending on product policy, the account may have all business activity halted or be restricted within a defined organizational scope, while retaining access to certain support functions.

In business logic security, this decision must be enforced where permission to create impact is granted. Flipping a flag in the database, hiding a UI button, or blocking the next login is not enough: active sessions, old tokens, alternative APIs, and background jobs can continue issuing promo codes, sending invitations, or performing valuable operations.

This lesson focuses on business invariants, state machines, object-level authorization, transactions, and idempotency to ensure a restriction decision takes effect across the right scope, cannot be bypassed, and can be reviewed in a controlled manner.

After this lesson, you will be able to:

- Distinguish permanent restriction from temporary suspension, session revocation, and account deletion.
- Define evidence, authority, scope, and valid state transitions.
- Design enforcement points for APIs, tokens, background jobs, and in-flight operations.
- Protect decisions applying or lifting restrictions from privilege escalation, concurrency races, and duplicate requests.
- Test actual enforcement of restrictions rather than merely checking a status field value.

## 1. "Permanent" must be clearly defined

In this lesson, **permanent** means the restriction does not auto-expire over time and cannot be lifted through normal self-service flows. If the organization permits correcting mistaken decisions or granting reconsideration requests, lifting the restriction must be a new, authorized, and audited decision.

That differs from a design with zero recovery mechanism. A system that never allows error correction can perpetuate severe harm caused by bad evidence, compromised accounts, or operational mistakes. Policy must specify which restrictions are reviewable, who decides, and which conditions must be met.

| Measure | Core meaning | What does it not guarantee by itself? |
|---|---|---|
| Rate limit | Reduce request volume over a time window | Does not maintain a long-term ban on activity. |
| Temporary suspension | Pause certain capabilities for investigation or recovery conditions | Does not imply abuse is concluded. |
| Permanent restriction | Maintain a set of prohibited capabilities without auto-expiration | Does not automatically invalidate tokens or already-accepted jobs. |
| Credential or session revocation | Stop use of an access mechanism | Does not replace decisions about the account's business permissions. |
| Account deletion or closure | Change account and data lifecycle per product policy | Does not automatically resolve prior impacts, running jobs, or re-registration. |

A restriction applying only to sending invitations is a long-term feature restriction; it should not be presented as if the entire account were banned. Naming and UI should accurately reflect the enforced scope.

## 2. Scenario: an account abusing promo code issuance

Suppose a platform lets authorized employees issue promo codes within their organization. One account repeatedly issues codes to recipients controlled by the same group. The system had employee and recipient thresholds, yet investigation confirms the account continues coordinated policy evasion across multiple campaigns.

Operations decides to permanently restrict the account in organization A. Required outcomes include:

- Accept no new issuance operations from the account in organization A after the decision takes effect.
- Prevent the account from using another admin API or an old login session to issue codes.
- Explicitly handle pending operations and cases where requests were already sent externally.
- Avoid accidentally restricting the account in organization B if the decision is scoped only to A.
- Still provide access to view notices or submit reconsideration requests if policy allows.
- Never corrupt budgets, refund quotas twice, or re-issue due to retries.

This is an authorization and state problem across the full operation lifecycle. An update statement `restricted = true` is only a small part of the solution.

## 3. Define invariants for the restriction mechanism

Before designing admin APIs, write the conditions that must always hold:

1. **Proper authority:** only subjects with appropriate permissions may apply or lift restrictions for the exact object and scope.
2. **No automatic expiration:** a permanent restriction must never be lifted merely by session expiry, password changes, cleanup jobs, or reaching a default timestamp.
3. **No permissions granted from verification:** completing MFA, CAPTCHA, or re-logging in does not automatically restore restricted business permissions.
4. **No new acceptance violating the decision:** within the chosen consistency boundary, new business operations are rejected once the restriction is effective if within the prohibited set.
5. **No duplicate decisions:** retrying the same restriction command does not create additional equivalent administrative effects.
6. **No bypass recovery:** editing profile info, switching roles, linking SSO, or submitting an appeal does not automatically return the account to normal operation.
7. **Do not break other business invariants:** restricting must never permit negative budgets, duplicate issuance, or refunding value without determining actual impact.
8. **Explainable and reconcilable:** every effective change has a corresponding decision, reason, and version.

The fourth condition needs a precise definition of **acceptance**. In this lesson's reference design, it is the moment a transaction durably persists a new operation and authorizes it to proceed. Never use request arrival time at the server or response receipt time at the UI to infer transaction ordering.

## 4. Evidence and decision workflow

### 4.1. Suspicious signals differ from conclusions

Signals like multiple accounts sharing an IP, high risk scores, high report counts, or matching device types can support investigation. They do not by themselves prove the account owner intentionally committed abuse.

For example, a company may have many employees accessing over one network. A credential-compromised account can also generate bad behavior unknown to the legitimate owner. Here, initial measures may involve revoking sessions, pausing sensitive actions, and restoring account control.

Workflows must distinguish at least:

- Verified abuse per product criteria.
- Signs of account takeover requiring incident handling.
- Inconclusive anomaly needing further investigation.
- Legitimate usage differing from normal distributions.

Never let reporters directly control another account's state. If enough reports alone trigger a permanent restriction, attackers can turn abuse controls into a denial-of-service weapon against legitimate users.

### 4.2. Decision record

A case record should link to trusted events: operation ID, organization, target object, timestamp, state, outcome, and policy version. Client-reported information must be separated from server-verified data.

For high-impact admin actions, policy may require different proposer and approver identities. Where applied, the backend must check authenticated identities; never trust client-submitted `requestedBy` or `approvedBy` fields.

Approval must bind to the decision content: account, scope, restricted action set, reason, and relevant evidence version. If an operator changes the target or scope after approval, the prior approval is no longer valid for the new content.

An example flow:

```text
Detection signal
  -> open case and preserve related events
  -> temporarily restrict if immediate risk must be contained
  -> evaluate evidence and possibility of account takeover
  -> propose exact scope and restrictions
  -> approve per policy
  -> apply decision via controlled transaction
  -> notify appropriately, monitor, and handle reconsideration requests
```

Do not equate "case approved" with "restriction effective". The enforcement transaction can fail or hit a version conflict; the system must surface and reconcile that gap.

## 5. Scope and restricted capability set

### 5.1. Restrict whom, and where?

Target identity should be a stable internal account ID. Email, display name, or phone number can change, be reused, or be unverified; they should not be the sole key deciding which account is restricted.

Scopes commonly needing distinction:

- **Platform-wide:** applies to defined activities across the entire product.
- **Single organization:** applies only when the account operates inside that organization.
- **Feature set:** restricts specific capabilities; should accurately be called a feature restriction if not banning all account activity.

The backend must verify the decider has authority over that account and scope. An admin of organization A must not escalate a local restriction into a platform-wide restriction by editing the `scope` field.

If an account has multiple active restrictions, effective outcome must evaluate every restriction applicable to the requested capability. Lifting an organization-level restriction must not drop a platform-level restriction. Picking only a single "highest severity" value while ignoring scope can cause false blocks or false allowances.

### 5.2. Minimal access paths may still be required

The example below shows policy choices for an account with business restrictions in organization A:

| Capability | Desired behavior in example |
|---|---|
| Issue codes, create campaigns, or grant permissions to other members | Reject. |
| Invoke the same operation via API, SDK, or admin UI | Reject identically. |
| View own restriction notice | Allow via an authenticated, restricted path. |
| Submit reconsideration request | Allow per policy, with separate anti-spam controls. |
| Log out or safely manage credentials | Maintain appropriate paths without auto-lifting restrictions. |
| View status of a prior operation | Check current read permission; never re-create impact. |
| Operate in organization B | Evaluate independently if decision applies only to A. |

Never give a support session full API access just because the user needs to view a notice. A purpose-built session with a narrow capability set may be needed. Likewise, do not design session revocation so aggressively that a product-promised appeal path becomes unusable.

## 6. State machine and data model

### 6.1. Explicit state transitions

The following diagram models operational permission within **one defined scope**:

```mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> TEMP_SUSPENDED: Temporary restriction for risk handling
    TEMP_SUSPENDED --> ACTIVE: Authorized restoration
    ACTIVE --> PERMANENTLY_RESTRICTED: Approved decision
    TEMP_SUSPENDED --> PERMANENTLY_RESTRICTED: Confirmed decision
    PERMANENTLY_RESTRICTED --> ACTIVE: Exceptional lift decision
```

There is no transition from `PERMANENTLY_RESTRICTED` to `ACTIVE` due to time expiration. If the product prohibits lifting a restriction class, remove that exceptional transition from the corresponding policy.

Reconsideration requests have their own state machine, such as `SUBMITTED -> REVIEWING -> UPHELD/OVERTURNED`. Simply submitting or accepting an appeal does not alter active restrictions. When the verdict is to lift, the decision still executes through an appropriately authorized flow.

Account closure status, credential status, and case processing status should also remain distinct. Collapsing everything into one `status` field loses the ability to express states like "sessions revoked and appeal under review, restriction still active".

### 6.2. Minimum data for a restriction

| Group | Illustrative fields | Purpose |
|---|---|---|
| Identity | `restrictionId`, `accountId` | Bind decision to stable account. |
| Scope | `scopeType`, `tenantId`, prohibited capability set | Identify where and which actions apply. |
| Effectiveness | `duration = INDEFINITE`, `status = ACTIVE`, `effectiveAt` | Distinguish non-expiring from temporary restrictions. |
| Grounds | `caseId`, `reasonCode`, evidence and policy versions | Explain the decision. |
| Authority | Proposer, approver, and executor identities | Verify accountability and separation of duties. |
| Concurrency | Account control version, restriction version | Prevent stale updates from overwriting new decisions. |
| Command handling | `commandId`, canonical content fingerprint | Make retries idempotent. |
| History | Decisions applying, amending scope, or lifting | Preserve progression, not just final state. |

For non-expiring restrictions, do not assign a fake expiration like "100 years" and share expiration logic. Express non-expiration explicitly and validate corresponding data constraints.

When lifted, queryable status records may update while keeping the lift-decision event and its link to the prior decision. Never erase history to make an account look as though it never had a decision.

## 7. Protecting apply and lift restriction commands

Admin APIs are also a business logic attack surface. Beyond login checks, verify action permission, target object, and scope. Permission to view cases does not imply permission to restrict; permission to apply does not imply permission to lift.

Example payload of an apply command:

```json
{
  "commandId": "cmd_restrict_104",
  "accountId": "acct_42",
  "scope": {
    "type": "TENANT",
    "tenantId": "org_A"
  },
  "action": "APPLY_PERMANENT_RESTRICTION",
  "caseId": "case_208",
  "caseRevision": 7,
  "expectedControlVersion": 12,
  "reasonCode": "CONFIRMED_REPEAT_PROMOTION_ABUSE"
}
```

These values only describe what the client requests. The server must load the case, verify its relationship to the account, verify approvals, and obtain the operator's identity from authentication context. An existing case ID does not prove the caller has authority to enforce that case's decision.

A reference transaction flow:

```text
BEGIN TRANSACTION
  Verify caller's execution authority on target and scope.
  Arbitrate commandId via appropriate uniqueness mechanism.
  If command already completed with identical content: return authorized outcome.
  If same commandId with different content: reject with conflict.

  Lock the account's stable control record.
  Verify expectedControlVersion and current state.
  Verify case, version, and approvals remain valid.
  Verify state transition is permitted.

  Record decision and restriction state.
  Increment account control version.
  Record command result and outbox events to emit.
COMMIT
```

Deduplication must handle the case where no `commandId` record exists yet, e.g., via unique constraints and conflict handling. Reading no row and then inserting in two concurrent transactions does not guarantee uniqueness.

Two distinct commands can compete: one person applying a restriction while another lifts based on stale data. Never use "last write wins" without version checks. Commands using stale versions must receive a conflict to re-evaluate state and grounds rather than silently overwriting.

Normal profile edits, SSO syncs, or role changes must not allow writing internal control fields. Use explicit inputs per action; never bind raw client payloads directly onto account entities containing `restrictionStatus` or admin permissions.

## 8. Enforce across every impact-creating path

### 8.1. Login and tokens are only one layer

An access token can remain valid in signature and expiration after an account is restricted. If an API checks only those two conditions and trusts all claims inside the token, the new decision has not taken effect on old sessions.

Measures commonly needed together:

- Revoke or stop issuing refresh tokens per session policy.
- Check current permission status before sensitive operations.
- Include a control version in tokens and compare against the current authoritative version if choosing that mechanism.
- Update or close long-lived sessions and connections that can keep sending commands.
- Protect API keys, integration accounts, and delegation flows acting on behalf of the restricted subject.

A version inside a token adds no revocation benefit unless the server compares it against an authoritative state source. Shortening token lifetimes only bounds the window of continued usage; it does not provide immediate revocation.

If allowing restricted accounts to log in to view notices, login results must reflect remaining capabilities. Never issue a full-privilege token and hope the UI hides banned features.

### 8.2. Enforcement points belong in the business layer

REST, GraphQL, SDK, admin UI, and background job paths must go through corresponding checks in the business service. Gateways or UIs may check early, yet never replace checks where operations are accepted.

Identify both the actor and the represented party. If an integration uses its own credentials while acting on behalf of a restricted account, checking only the integration's identity creates a bypass. Conversely, do not blindly block every action merely because a restricted account appears as a recipient or related party.

For instance, an internal service completing a prior transaction or refunding value is not necessarily "the user continuing to use the feature". That flow needs its own permissions, invariants, narrow scope, and audit trail; never a blanket bypass flag.

### 8.3. Caches are a common source of false enforcement

If a cache retains an allow decision for 10 minutes, updating the database does not automatically block operations immediately. Define acceptable lag per operation type.

For high-impact operations, the reference design uses consistent state checks in the acceptance transaction. For projections or UI displays, delayed synchronization can be acceptable provided it is never used to authorize impact creation.

Cache keys must match exact account, scope, and capability. Never reuse an allow result from organization B to decide in organization A. Likewise, a stale deny cache can keep an account blocked after a lift decision; that too is a bug to measure and fix.

## 9. Concurrency between restrictions and business operations

### 9.1. Check-then-act flaws

A dangerous sequence:

```text
T1: Request reads account as ACTIVE.
T2: Admin applies restriction and commits.
T3: Request uses stale read to create a new operation and commits.
```

The check at T1 was true when read, yet does not protect the decision at T3. Adding an `if` statement in a controller does not close this gap.

In a single-database design, a stable account control record can serve as the arbitration point. Both the restriction transaction and the operation-acceptance transaction lock this record before deciding, holding the lock until commit. Related restriction updates must also obey that protocol.

If the business operation acquires the lock first, it may be accepted prior to the restriction decision. If the restriction transaction acquires the lock and commits first, the subsequent operation must observe the restriction and be rejected. Guarantees are stated in terms of durable acceptance ordering, not request arrival ordering.

### 9.2. Java pseudocode for the acceptance point

The following illustrates contracts between components, not a standalone runnable program:

```java
OperationResult issuePromotion(Actor actor, IssueCommand command) {
    return transaction.required(() -> {
        // Shared lock point with all commands altering this account's restrictions.
        accountControl.lockByAccountId(actor.accountId());

        // Actor comes from auth; tenant and campaign relationship must be valid.
        authorization.requireCanIssue(actor, command.campaignId());

        restrictions.requireAllowed(
            actor.accountId(),
            actor.tenantId(),
            Capability.ISSUE_PROMOTION
        );

        // Inside the same transaction: check state, budget, quotas,
        // idempotency; write operation and outbox, no external network calls.
        return issuance.acceptOnce(actor, command);
    });
}
```

`lockByAccountId` must not be merely an in-process memory lock. In the reference model, it is a shared database arbitration mechanism obeyed by all relevant flows. Restriction data must be read at corresponding consistency, never from a lagging replica or stale allow cache.

Locking the account does not automatically protect campaign budgets or recipient limits. `acceptOnce` still needs to protect those invariants via transactions, constraints, and proper lock ordering. If the idempotency key already exists, create no new operation; read access to the outcome can be served via a separate query flow per policy.

This model incurs serialization cost across operations for the same account. Alternative designs such as conditional version checks can be used, provided they prove permission updates and operation acceptance cannot both succeed on a stale state.

If authorization and business logic live in separate systems, a local transaction cannot span both. Design matching grant/acceptance protocols, or explicitly document possible enforcement lag. Never describe a remote pre-write check as a cross-system atomic guarantee.

## 10. Pending work and external side effects

Blocking new operations does not automatically resolve operations accepted beforehand. Policies by state are required:

| Operation state | Applicable handling approach |
|---|---|
| Not yet accepted | Reject if within prohibited capability set. |
| Accepted, pending, no impact yet | Hold, cancel, or route to review per policy; transition conditionally and idempotently. |
| Processing internally | Check safe stopping points; never release resources while workers can still create impact. |
| Request sent to provider, outcome unknown | Reconcile and deduplicate; never treat timeout as confirmed failure. |
| Completed | Keep outcome; compensate if business rules allow via a separate authorized action. |

In the promo code example, the system can place unexecuted operations into `HELD_BY_RESTRICTION`. This does not mean automatically releasing reserved budget: first determine the job can no longer issue a code and whether refunding complies with policy.

Workers must verify execution authority at appropriate points and deduplicate by operation ID. However, checking right before calling a provider still leaves a race window: a restriction can be applied after the check yet before the external request takes effect.

Therefore, separate two commitments:

- **No new operations accepted after decision:** enforceable via a consistency boundary at acceptance.
- **No external side effects occur after a timestamp:** requires deeper control over in-flight work and external systems; cannot be inferred solely from one status check.

If the provider does not support cancellation or corresponding arbitration, document that limitation and reconcile. Never promise absolute effectiveness the real system cannot guarantee.

An outbox persists work durably alongside transactions applying restrictions or accepting operations. It does not by itself guarantee once-only execution at receivers. Redelivered events and restarted workers still require idempotent handling.

## 11. Events, versions, and idempotency

### 11.1. Duplicate commands must not create duplicate effects

If the response to applying a restriction is lost after commit, an admin client may resend the same command. With the same `commandId` and content, the server returns the existing result after checking current authorization. Do not send new notifications, bump versions, or create extra cases merely because the client retried.

Same key with a different account, scope, or action must be rejected with conflict. Never reuse an old key as authority to alter a decision. Key uniqueness scope and result retention must be clearly defined.

For a new command when the account already has an equivalent restriction, policy may return the already-applied status or attach an independent ground. Define that choice explicitly rather than accidentally stacking identical restrictions that make lifting unpredictable.

### 11.2. Out-of-order events

Suppose version 13 applies a restriction and version 14 lifts it. If a consumer receives event 14 and then event 13, it must not revert projection data back to the old state.

Yet ignoring every lower-version event does not suffice for all designs. If events carry partial diffs, skipping a version can drop an independent restriction in another scope. Choose a clear contract:

- Events carry full snapshots for the versioned scope; consumers apply only newer snapshots.
- Or events carry incremental diffs; consumers guarantee ordered processing, detect gaps, and reload state when needed.

Consumers also need event-ID deduplication and reconciliation against the source of truth. Cache invalidation, index updates, and closing long-lived connections can happen asynchronously, yet must never be the sole enforcement guarantee for sensitive transactions.

## 12. Lifting restrictions and controlled recovery

Reconsideration requests need a genuinely usable processing path, yet that path must also enforce identity checks, case read authorization, and anti-spam controls. Never let submitters read sensitive evidence of another account by changing `caseId`.

When a lift decision is made:

1. Verify lift authority, scope, and required approvals.
2. Lock control state and verify current version.
3. Identify precisely which restriction is lifted; keep other active independent restrictions intact.
4. Record the new decision, update state, and bump version in the same transaction.
5. Synchronize projections, sessions, and notifications per contract.
6. Separately evaluate held jobs; never auto-run all old jobs.

Lifting a restriction does not mean restoring every previously revoked role, token, or integration. If the incident involved account takeover, credential recovery conditions must be met. Other permissions may also have changed while restricted.

Never issue full-privilege tokens based on stale cached results from before the restriction. Conversely, a stale deny cache must not leave a lift decision existing only on paper without practical effect.

Changing passwords, changing emails, leaving an organization and being re-invited, or linking an SSO provider must not count as a lift decision. Account lifecycle flows must preserve or re-evaluate restrictions per defined policy rather than silently resetting to `ACTIVE`.

## 13. Re-registration and limits of identification

A restriction tied to an old account ID does not automatically block a new account. Moving from restricting one account to preventing a person or organization from re-registering is a different scope decision requiring appropriate identification criteria and evidence.

Never equate accounts solely because they share an IP or device. Those signals can aid investigation, yet also occur in households, offices, and public networks. False linking can cascade restrictions onto many legitimate people.

If a product enforces "one benefit per verified customer per campaign", enforce that invariant on the appropriate business identifier rather than relying on account count. Creating a new email then does not create extra entitlement.

Changing an email must not change the account ID. Provisioning or syncing accounts from SSO must not overwrite control states with default values. Account merges must evaluate active restrictions rather than picking active status merely because one side is `ACTIVE`.

Account deletion and retaining control-enforcement data are decisions requiring separate lifecycle policies. Do not retain all data indefinitely just because restrictions have no auto-expiry. At the same time, do not let a cleanup job accidentally delete the state source on which enforcement points depend. Explicitly specify minimal data, access rights, and handling when identifiers change or are reused.

## 14. Notifications, audits, and operations during failures

### 14.1. User-facing responses

APIs can use a stable business error code such as `ACCOUNT_RESTRICTED` for prohibited actions, along with instructions for viewing notices or submitting reconsideration requests where available. For an authenticated user lacking permission to perform an action, HTTP responses must follow the API's authorization contract; never pretend expired login caused every restriction.

Never return full evidence, risk scores, reporter identities, or details harmful to investigations. Users still need to know the affected scope and possible next steps. Never promise an automatic unlock time if the restriction has no expiration.

Restrictions do not exist only in the UI. Disabling JavaScript, making direct HTTP calls, or using old app versions must yield equivalent backend outcomes.

### 14.2. Decision trail

Audits should capture who requested, who approved, who executed, target account and scope, reason, linked case and version, effective time, before/after versions, and outcome. Log significant rejected admin attempts too, without leaking data to unauthorized callers.

Protect the trail from arbitrary modification or deletion via access controls and suitable storage mechanisms. Never call a regular table immutable merely because the app currently lacks a delete button. Minimize logging personal data or secrets; access-controlled references to evidence usually fit better than copying entire contents.

Useful operational metrics:

- Time from decision commit to updating related projections and sessions.
- Count of operations erroneously accepted post-effective time.
- Count of held jobs, indeterminate outcomes, or unreconciled items.
- Version conflicts, duplicate commands, and event sync errors.
- Reconsideration cases resulting in amended decisions, broken down by verified grounds.
- Cases where an account was unblocked yet continued being blocked due to stale data.

Do not count every post-restriction access as a violation: viewing notices or submitting appeals may be permitted activity. Nor infer anti-abuse effectiveness solely from the count of restricted accounts; compare against prevented loss, verified errors, and remaining bypasses.

### 14.3. When the state source is down

Inability to read restriction state does not mean the account is operating normally. For high-risk value-creating operations, temporarily reject new acceptance or route to pending per policy. Flows for reading notices, logging out, or support may have different fallback behavior.

If using a permissive cache as fallback, explicitly state the duration and potential leakage impact. An eventually synced replica does not provide the same guarantee as consistent checks at acceptance. Monitor and reconcile when the service recovers rather than silently treating every failed check as allowed.

## 15. Testing logic attack scenarios

### 15.1. Authorization, scope, and state transitions

| Scenario | Expected outcome to verify |
|---|---|
| Admin of org A requests restricting an account in B | Rejected, no state change or effective decision created. |
| Case viewer calls apply restriction command | Not implicitly authorized to apply. |
| User with apply permission but no lift permission calls lift | Rejected per authorization rules. |
| Client submits `approvedBy` or alters scope post-approval | Self-declared data not accepted as authority; requires approval on exact content. |
| Restricted account updates profile with `status = ACTIVE` | Control field remains unchanged. |
| Submit appeal, change password, or log in again | Does not auto-lift restriction. |
| Lift org-level restriction while platform-level restriction remains | Capabilities remain blocked by active restriction. |
| Run expiration or cleanup jobs | Never auto-expires permanent restrictions outside policy. |

### 15.2. Tokens, APIs, and acting representatives

Before applying a restriction, establish a web session, access token, refresh token, and integration credentials in the test scope. After the decision commits, try the prohibited action via every path:

- Old unexpired access tokens and newly refreshed tokens.
- Primary API, admin API, SDK, and long-lived connections.
- Different tenants and unauthorized resources.
- Integration flows acting on behalf of the account.
- Sessions permitted only to view notices or submit appeals.

Verify no new business operations are recorded violating policy, rather than merely checking hidden buttons or response codes. Also verify permitted support capabilities remain usable without expanding into full operational permissions.

### 15.3. Coordinated concurrency tests

Create two genuinely competing transactions against the storage mechanism being protected:

1. Promo issuance acceptance holds the control lock; restriction transaction waits. When the operation commits first, it classifies as accepted pre-restriction and follows pending-job policy.
2. Restriction transaction holds the lock and commits; issuance waits. Upon resuming, issuance observes the restriction and creates no new operation.
3. Apply and lift commands both use a stale version. Neither may silently overwrite the other without proper arbitration or conflict.

Use synchronization points in tests to reproduce exact orderings; sending many random requests may miss the race window. Inspect persistent state, versions, budget reservations, and outbox post-transaction.

### 15.4. Retries, events, and unknown failures

- Lose response after commit then retry with same `commandId`: at most one corresponding decision and one set of administrative effects.
- Same key with different account or scope: conflict, old command target unaltered.
- Consumer receives the same event multiple times: creates no extra notifications or unintended effects.
- Receive newer snapshot then older one: projection never regresses state.
- Drop an incremental change event: gap detected and resynchronized per contract.
- Worker stops after calling provider but before saving result: reconciles, never re-issues or refunds budget solely on timeout.
- State source unreachable: fallback matches policy, never auto-permits high-risk operations.
- Lift restriction while held jobs exist: does not auto-run everything, does not consume or refund quota twice.

Tests should state observable invariants, such as "no new operations after decision in commit order" or "each operation has at most one recorded business effect", rather than merely asserting a status-check function ran.

## 16. Design exercise

An account in organization A is permanently restricted at the moment the account-control transaction commits. At that moment three requests exist:

- Operation X was accepted but no worker has picked it up yet.
- Operation Y already sent a code-issuance request to the provider and is timing out.
- Request Z is waiting on the control lock to be accepted.

Describe the policy and state transitions for each case. Your design should answer:

1. Can Z create a new operation, and which boundary guarantees that?
2. Is X held or cancelled; which conditions allow refunding reserved budget?
3. By which identifier is Y reconciled; why is a timeout insufficient to refund budget?
4. Do retries with the same idempotency key create extra codes or jobs?
5. If the decision is lifted later, how are X and Y re-evaluated?
6. Which support paths can the account still access without regaining issuance permissions?
7. If the account also belongs to organization B, which data and control locks prevent mis-scoping?
8. Which durable evidence allows verifying all these outcomes after an incident?
