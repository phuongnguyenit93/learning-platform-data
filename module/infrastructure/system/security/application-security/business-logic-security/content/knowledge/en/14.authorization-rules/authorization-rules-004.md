# Contextual authorization — Authorizing by business context

## 1. Why having a role is still not enough

Suppose an employee has the refund-processing role. That role does not mean they can refund any transaction, for any amount, at any time.

A refund request depends on many additional conditions:

- Does the transaction belong to the tenant and unit the employee is assigned to manage?
- Has the payment already been recorded as successfully captured?
- Does the proposed amount exceed the remaining refundable balance and the operator's limit?
- Is the operator trying to handle a transaction where policy requires review by an independent person?
- Is step-up authentication evidence still sufficiently fresh?
- Is the risk signal trustworthy and bound to the exact request content?
- While waiting for processing, did permissions or transaction state change?

**Contextual authorization** is evaluating permission to perform an action using trusted context at the authorization point, rather than relying only on a role or a precomputed decision.

In business logic security, this approach helps prevent using a valid permission on the wrong object, wrong state, wrong scope, wrong time, or wrong execution conditions.

## 2. Decision model: subject, action, object, and environment

A practical model is:

```text
decision = authorize(subject, action, resource, environment, policy)
```

| Component | Question to answer | Example |
| --- | --- | --- |
| Subject | Who is requesting and on whose behalf? | Employee, calling service, delegation relationship |
| Action | What is the exact business intent? | `REFUND_REQUEST`, `REFUND_APPROVE`, `REFUND_EXECUTE` |
| Object | Which data does the action affect? | Payment, account, case, or order |
| Environment | What are the trusted conditions at check time? | Server time, authentication level, risk signal, access channel |
| Policy | Which conditions and obligations apply? | Unit scope, limits, separation of duties, mandatory audit |

Not every attribute is needed for every action. The goal is choosing sufficient business-meaningful conditions and clearly identifying their sources, rather than collecting excessive inputs and writing an unmaintainable expression.

### 2.1. Relationship with RBAC, ABAC, and relationship-based access

Modeling approaches complement each other:

- RBAC indicates which capability groups a subject holds, such as refund staff.
- Attributes constrain by amount, unit, time, or transaction state.
- Relationships determine whether the subject is assigned to handle this object.
- Business rules decide whether the action is valid in the current situation.

Contextual authorization typically combines those sources. Renaming a role to `ADMIN` does not resolve object-level permissions or state conditions.

### 2.2. Permissions and business invariants must be protected together

“This person is allowed to request a refund” and “this transaction still has enough refundable balance” are two distinct conditions. Both must hold when the system accepts a refund obligation.

They can be separated into code components for clarity, but never separated into a stale check and a data write unprotected against concurrent changes.

## 3. Running example: accepting a manual refund request

Consider refunding a payment that has been successfully captured. Per the example contract, the server always refunds to the original payment method; the client cannot specify an arbitrary recipient account.

Illustrative policy:

1. Subject must be active and hold permission to request refunds in the unit owning the payment.
2. Payment's tenant must lie within the verified scope.
3. Payment must be in the successfully captured state, called `SETTLED` in the example.
4. Amount must be positive, match currency, and not exceed the subject's per-command limit.
5. Total already refunded plus pending accepted refunds must not exceed the refundable balance.
6. If independence is required, the subject must have no conflict of duties.
7. Step-up authentication evidence meeting policy must exist and be sufficiently fresh.
8. Mandatory risk evidence must match the content, match the object, be unexpired, and come from a valid source.
9. Accepting the request must reserve the refund amount, write audit, and create a durable command in the same transaction.

Specific time thresholds or monetary limits belong to system policy configuration. Do not treat numbers in examples as universal standards for every service.

A general expression:

```text
refund_accepted =
    valid_identity
    AND permitted_on_payment
    AND valid_tenant_and_unit_scope
    AND permitted_state
    AND valid_amount_and_currency
    AND sufficient_refund_budget
    AND satisfies_separation_of_duties
    AND strong_and_fresh_authentication
    AND usable_risk_evidence
```

This is the example's policy, not an expression to copy verbatim into every refund workflow.

## 4. The provenance of context matters more than attribute names

A request might send `trusted=true`, `role=finance`, or `risk=low`. Those fields do not become trusted context merely because they share names with security data.

| Attribute | Appropriate source | Source not trustworthy enough to self-authorize |
| --- | --- | --- |
| Identity and tenant | Server-verified authentication result | Arbitrary `actorId`, `tenantId` in body |
| Effective permissions | Trusted authority and relationship store | Self-declared role list from client |
| Unit owning payment | Authoritative business data | Accompanying `departmentId` attempting to select a looser policy |
| State and refundable balance | Current data read under transaction protocol | Browser snapshot |
| Check timestamp | Clearly chosen authoritative server clock | Client-sent clock or timestamp |
| Authentication level and time | Semantically verified authentication evidence | Client-set `X-MFA: true` header |
| Risk outcome | Trusted evaluation service bound to exact inputs | A `riskScore` value in the request |
| Access channel | Authenticated connection or routing context | Arbitrary header like `X-Trusted-Channel` |

For each critical attribute, identify:

```text
value
issuing_source
applicable_scope
evaluation_time
expiration_time
data_or_policy_version
integrity_verification_mechanism
```

If a required attribute is missing or its source cannot be verified, never infer a favorable value to continue permitting.

### 4.1. Proxies and network headers

IP addresses or connection details are meaningful only when the server understands the proxy path. Distinguish metadata supplied by a trusted proxy from headers the client can set itself.

A system may require access from a protected admin channel as an additional condition. That condition does not replace user authentication, payment permissions, and monetary invariants.

### 4.2. Never reuse context verified for one object on another object

A risk result for payment A does not grant permission for payment B. Authentication or approval evidence for a small amount also does not implicitly permit a larger amount.

Narrowly scoped evidence must bind to the data determining its meaning: action, tenant, object, subject, amount, currency, and content version per policy.

## 5. Outcome model: permit, deny, and indeterminate

An evaluator should distinguish at least:

| Outcome | Meaning | Execution path behavior |
| --- | --- | --- |
| `PERMIT` | Required authorization conditions satisfied | Execute only if mandatory obligations are also guaranteed |
| `DENY` | Explicit condition failed | Produce no business effect |
| `INDETERMINATE` | Cannot fully evaluate due to missing data, error, or unusable evidence | Do not execute actions requiring that condition; return appropriate error |

A missing risk outcome does not equal low risk. A timeout fetching permissions does not equal still having permission. An action type without rules must not fall into an allow branch.

With multiple rules, define combining behavior explicitly. For instance, require all mandatory conditions to pass and no prohibition condition to trigger. Do not assume every policy library behaves the same when one rule permits while another denies.

### 5.1. Obligations attached to a decision

A decision may require:

- Reserving the refund amount in the same transaction.
- Writing mandatory audit with the evidence used.
- Returning only fields permitted for reading.
- Going through independent approval before execution.

These requirements must be understood and executed by the enforcement path. If a mandatory obligation is unsupported, `PERMIT` cannot be treated as permission to skip that obligation.

For step-up authentication requirements, gather additional evidence and re-evaluate. Never return `PERMIT` merely because an authentication prompt was sent while the user has not completed it.

## 6. Fresh authentication differs from a newly issued token

A recently refreshed access token does not prove the user recently performed step-up authentication. Decisions must rely on evidence and semantics from the authentication system, not solely token issuance time.

For example, policy requires a sufficiently strong authentication method completed recently. The condition might look like:

```text
auth_method_meets_policy
AND authn_time <= checked_at
AND checked_at - authn_time <= max_authn_age
```

The server must verify the source and interpretation of the evidence. A method name or assurance level in a claim has meaning only under the contract with a trusted configured issuer.

If the authentication timestamp lies in the future beyond allowed clock skew, never treat a negative authentication age as very fresh evidence. Handle it as invalid or indeterminate data per policy.

Freshness must also be checked at the exact point of accepting the action. A user may complete authentication and leave the screen open for hours; an authenticated badge still visible in the UI does not preserve permission forever.

## 7. Decision timing and consistency

### 7.1. Do not check one context and write against another

A simple race:

```text
T1 reads payment with 1 million refundable remaining.
T2 accepts another refund, reserving the full 1 million.
T1 uses stale result to accept another 1 million.
```

The user holds valid permission on both requests, yet the financial invariant breaks. Contextual authorization does not solve concurrency if data and permissions are unprotected when effects are accepted.

Another race:

```text
T1 checks employee belongs to unit A.
T2 moves payment to unit B or revokes scope.
T1 still writes change based on stale result.
```

Identify which parts of context are stabilized via transactions, locks, versions, or re-verification protocols.

### 7.2. The authorization point must be defined

In this lesson's example, permissions are evaluated at a local gate: after locking authorization state and the payment, the service acquires a fresh check timestamp, evaluates policy, and accepts the request within the same transaction.

If the transaction commits, a durable refund command is created. If the transaction fails, no accepted refund exists.

This does not guarantee every attribute remains true forever afterward. Define under what conditions an accepted command may continue, whether it has a separate deadline, or whether it must be re-evaluated before dispatch.

### 7.3. Context from external systems has consistency limits

A transaction annotation does not unify the business database, IAM, and risk service into one shared transaction.

For each external source, decide explicitly:

- Which verified snapshot is acceptable and for how long.
- Which fields must match current data.
- What maximum delay applies to changes or revocations under the contract.
- When limits cannot be met, whether to reject or route to another verification step.

If policy requires permission revocation to take effect immediately at every execution point, an outdated role inside a self-contained token cannot meet that requirement on its own. Provisioning and revocation mechanisms matching the desired assurance are required.

## 8. Preparing context without holding transactions across network calls

A practical workflow can split into two stages:

```text
Before transaction:
  fetch or prepare risk evidence from trusted source
  verify issuer and store immutable evidence if needed

Inside transaction:
  lock permission data and object in consistent order
  read current data
  verify evidence still matches inputs and remains valid
  evaluate policy
  accept effect, write audit and outbox
```

If the payment changes after risk assessment, stale evidence may no longer be usable. The server must require re-evaluation rather than keeping a “low risk” outcome for different content.

An illustrative risk evidence record:

```text
RiskEvidence = {
    evidence_id,
    issuer,
    tenant_id,
    subject_id,
    action,
    payment_id,
    input_digest,
    evaluated_at,
    not_after,
    assessment,
    assessment_revision
}
```

`input_digest` is computed by the server from canonical protected data. If evidence expiration or data age no longer satisfies the gate, the evidence must be rejected even if its signature is still valid.

A risk result is one decision input, never a blanket permission able to replace tenant, object relationship, or limits.

## 9. Java example: accepting a refund with trusted context

### 9.1. Assumptions

The example uses Spring transactions and a shared database for local authorization state, payment, refund commands, audit, and outbox.

- All changes to a subject's local permissions follow the corresponding locking protocol.
- All operations accepting or altering a payment's refund amount lock the same payment record.
- Consistent lock order is subject authorization first, payment second; related paths must obey this to reduce deadlock risk.
- Risk evidence was fetched and verified beforehand; inside the transaction only immutable records and current suitability are checked.
- The example has per-command limits and a payment refund budget; aggregate daily limits are not yet implemented.
- Monetary amounts use minor units with matching currency codes, never binary floating-point numbers for limit comparisons.

### 9.2. Processing sequence

```text
BEGIN
  1. Lock subject's local authorization state.
  2. Lock payment within tenant.
  3. Check permission to re-read this request's outcome within scope.
  4. If completed idempotency exists with same content: return old receipt.
  5. Check version and build context from current data.
  6. Capture gate timestamp and evaluate policy.
  7. If permitted and all obligations are supported:
       reserve refund amount
       create refund command
       write audit, outbox, and idempotency receipt
COMMIT
```

### 9.3. Illustrative service

Repositories, policies, and types in the example need implementation for a specific system. Constructor injection is omitted; this is not a standalone runnable application.

```java
@Service
public class ContextualRefundService {
    private final SubjectAuthorizationRepository authorizations;
    private final PaymentRepository payments;
    private final RiskEvidenceRepository riskEvidence;
    private final RefundRepository refunds;
    private final IdempotencyRepository idempotency;
    private final DatabaseTimeSource databaseTime;
    private final RefundContextFactory contexts;
    private final RefundAuthorizationPolicy policy;
    private final RefundObligationSupport obligations;
    private final WorkflowAuditRepository audits;
    private final OutboxRepository outbox;
    private final CommandFingerprint fingerprints;

    @Transactional(rollbackFor = Exception.class)
    public RefundReceipt requestRefund(
            VerifiedActor actor,
            RequestRefundCommand command) {

        actor.requireAuthenticated();
        command.validateSyntaxAndLimits();

        SubjectAuthorization authorization =
                authorizations.lockForUpdate(
                        actor.tenantId(), actor.canonicalSubjectId());

        Payment payment = payments.lockForUpdate(
                actor.tenantId(), command.paymentId())
            .orElseThrow(PaymentNotFoundException::new);

        // Permission to read current receipt differs from permission
        // to accept a new refund. Both are checked per object.
        policy.requireReceiptAccess(actor, authorization, payment);

        CommandScope scope = new CommandScope(
                actor.tenantId(), payment.id(),
                actor.canonicalSubjectId(),
                "REQUEST_REFUND", command.idempotencyKey());
        String fingerprint = fingerprints.forRefund(command);

        var previous = idempotency.find(scope);
        if (previous.isPresent()) {
            if (!previous.get().fingerprint().equals(fingerprint)) {
                throw new IdempotencyConflictException();
            }
            return previous.get().receipt();
        }

        if (payment.version() != command.expectedVersion()) {
            throw new StalePaymentVersionException();
        }

        RiskEvidence evidence = riskEvidence.loadImmutable(
                command.riskEvidenceId());

        // Capture timestamp after passing required lock waits.
        Instant checkedAt = databaseTime.currentInstant();

        RefundContext context = contexts.fromTrustedSources(
                actor, authorization, payment,
                command, evidence, checkedAt);

        AuthorizationDecision decision = policy.evaluate(context);
        if (decision.outcome() != DecisionOutcome.PERMIT) {
            throw new RefundAuthorizationException(
                    decision.safeReasonCode());
        }

        obligations.requireAllSupported(decision.obligations());

        UUID refundId = UUID.randomUUID();
        int changed = payments.reserveRefundAmount(
                actor.tenantId(), payment.id(), payment.version(),
                command.amountMinor(), command.currency(), checkedAt);
        if (changed != 1) {
            throw new RefundBudgetConflictException();
        }

        refunds.insertAccepted(
                refundId, payment, command, decision, checkedAt);
        audits.appendRefundAccepted(
                actor, refundId, payment, context, decision);
        outbox.appendExecuteRefund(
                UUID.randomUUID(), refundId,
                actor.tenantId(), payment.id());

        RefundReceipt receipt = new RefundReceipt(
                refundId, payment.id(),
                payment.version() + 1, checkedAt);
        idempotency.insert(scope, fingerprint, receipt);
        return receipt;
    }
}
```

`final` dependencies must be initialized via constructor in real code. With standard proxy-based Spring transactions, calls must pass through a managed bean for the annotation to take effect. All repositories must participate in the assumed transaction manager.

`fromTrustedSources()` does not mean every field in the command is trusted. The command supplies intents like the proposed amount; the factory must verify evidence scope, fetch ownership data from the payment, and prevent clients from overriding server-managed properties.

`requireAllSupported()` only checks capability to fulfill obligations. The service must still actually execute them. In this pattern, reserving balance, writing audit, and creating outbox entries are mandatory steps in the same transaction; if one fails, the entire refund acceptance must roll back.

### 9.4. Conditional refund budget update

Illustrative SQL example:

```sql
UPDATE payment
SET refund_reserved_minor = refund_reserved_minor + :amountMinor,
    version = version + 1,
    updated_at = :checkedAt
WHERE tenant_id = :tenantId
  AND id = :paymentId
  AND state = 'SETTLED'
  AND currency = :currency
  AND version = :expectedVersion
  AND :amountMinor > 0
  AND :amountMinor <=
      captured_minor - refunded_minor - refund_reserved_minor;
```

Colons `:` represent bound parameters in the data access layer. Affected rows must equal 1. Schema and related write paths must keep amounts non-negative, within valid representation bounds, and consistent with captured amounts.

This SQL condition protects the payment's budget. It does not replace unit-permission checks, authentication freshness, separation of duties, or risk evidence. Conversely, a `PERMIT` outcome does not replace the budget condition at update time.

### 9.5. Limitations of the example

Two refund commands with different keys can still both succeed if sufficient budget remains. If business rules specify only one refund per support ticket or refund intent, add a stable business identifier, relationship check, and corresponding uniqueness constraint.

Never infer “no duplicate refunds in every business sense” solely from the API idempotency key. Idempotency prevents retries of one command; case-level uniqueness is a separate invariant.

## 10. Limits, currencies, and shared contexts

### 10.1. Subject limits must carry scope and units

A value `limit=1000000` lacking a currency code or action type can be misapplied. You must know which action the limit applies to, in which unit, in which currency, and under which policy version.

If the system supports currency conversion, specify the exchange-rate source and rounding rules per policy. Never take exchange rates from the client for sensitive limit comparisons.

### 10.2. Aggregate limits are not just a read-only attribute

Suppose an operator has 5 million remaining daily refund capacity. Two concurrent requests both seeing 5 million remaining could accept 10 million total if capacity is not reserved.

When enforcing aggregate limits, accepting a command must reserve usage within the same concurrency protocol across requests. Releasing quota after failure must also be conditional and protected against duplicate processing.

### 10.3. Limit period boundaries must be defined

“Daily” requires a specific time zone or accounting period. If a transaction waits on a lock across midnight, know which bucket it belongs to at the gate, and re-verify when the bucket or policy no longer matches.

Do not pick a bucket using client-supplied time and authorize against a different server timestamp without checking consistency.

## 11. Service permissions and delegated permissions

When a service calls on a user's behalf, there are at least two questions:

- Is the service allowed to make this kind of call?
- Does the user or delegator have permission on the specific object and action?

In an act-on-behalf model, effective permissions typically must be bounded by both scopes, rather than taking the union of user permissions and the service account's full privileges.

For example, a worker holding technical permission to call the refund provider must not use that privilege to arbitrarily accept a refund request from someone lacking permissions on the payment.

A durable message should reference an accepted refund command and its bound data. Never let an arbitrary queue payload change amount, currency, or payment ID and rely on the worker's broad authority to execute it.

If issuing an internal decision token or permit, explicitly constrain:

```text
subject and act-on-behalf chain
permitted calling services
action
tenant and object
content digest or version
expiration
policy revision
related command or intent
mandatory obligations
```

A valid signature only protects what is signed under the contract; it does not turn a permit into authority for any object or any time.

## 12. Asynchronous work: evaluate at acceptance or execution?

A refund command may be accepted while the user still has permission and then processed by a worker later. Policy must answer how revoking permission in that interval affects it.

### 12.1. Permission established at command acceptance

Under this choice, a validly accepted command becomes a system obligation. The worker processes the exact command within granted scope even after the user's login session ends.

Protect command contents, effect identifier, any separate deadline, and cancellation conditions. A user token expiring does not automatically justify dropping an accepted refund.

### 12.2. Mandatory re-evaluation before sensitive steps

Some workflows require permissions, limits, or risk signals to remain valid before dispatch. The worker must then fetch fresh context per protocol, handle missing permissions, and safely track reservation release.

Never create a new command simply because re-evaluation was required. If a prior instruction was already sent with an unknown outcome, reconcile before opening a path to another effect.

### 12.3. Re-evaluation also has boundaries

Checking state and then making an HTTP call still has a race window against permission changes or cancellation. If the contract requires control up to the point the external party accepts, protocols supporting that boundary are needed, not just an extra check inside the worker.

Never claim a single `authorize()` call freezes context across all connected systems until processing finishes.

## 13. Caching, policy versions, and enforcement points

### 13.1. Do not cache decisions too broadly

Caching by `userId + role` can reuse a decision for a different tenant, payment, amount, or action. Caching by user and object while ignoring version can also preserve stale permissions.

If caching partial decisions, define complete keys, expiration, and handling of changes to permissions, content, risk evidence, or policy revisions. Reducing TTL alone does not guarantee immediate revocation.

Paths accepting sensitive effects generally need to read data sources at an appropriate consistency level. Caches used to display UI buttons must never become final proof for execution.

### 13.2. Policies are also managed data

Changing rules can widen or narrow effective permissions. Versioning, pre-rollout testing, change authorization, and auditing are required.

A decision should record the policy revision used. When deploying multiple service versions, define which policy version is authoritative at the gate; do not let two paths executing the same action apply conflicting defaults.

If a new attribute or obligation is not yet understood by an older version, design safe compatibility behavior. Never ignore unrecognized data and treat the condition as satisfied.

### 13.3. Decision enforcement points must cover every entry path

HTTP controllers are not the only entry point. Admin APIs, queue consumers, batch jobs, imports, and support tools capable of producing the same business effect must all be protected.

Never let an “internal” path skip checks merely because the request arrives from a broadly privileged service account. Scope and delegation context must still be verified per that path's contract.

## 14. Batch, lists, and output data

### 14.1. Do not authorize an entire batch using one representative item

A batch may contain payments across different tenants, units, states, or amounts. Permission on the first payment does not cover the rest.

Define whether the batch succeeds atomically or produces per-item results. Each item must still pass object and context checks; with aggregate limits, total accepted amounts must be protected via an appropriate concurrency mechanism.

Do not validate an entire batch at one time and then persist items piecemeal much later without re-checking necessary conditions.

### 14.2. Read permissions may depend on returned data type

A subject may be permitted to view refund status without viewing full payment details. Model distinct actions like `READ_REFUND_SUMMARY` and `READ_PAYMENT_DETAILS`, or server-enforced field-filtering obligations.

Never load all sensitive data to the client and hide it only with CSS. Counts, exports, and search endpoints must also honor scope; otherwise users can infer or extract unauthorized data via alternative paths.

### 14.3. Denial responses must not leak sensitive context

The backend needs sufficient reason codes for investigation, yet it should not return full rules, risk scores, or another user's object info to the client.

Next valid actions may be returned to authorized users, such as requesting re-authentication. For out-of-scope object access, responses must follow the system's non-disclosure policy.

## 15. Auditing contextual decisions

A useful trail should link:

- Canonical subject, account, acting service, and relevant delegation evidence.
- Action, tenant, object, and evaluated data version.
- Amount and currency to the level needed for audit, avoiding unnecessary copies of sensitive data.
- Policy revision, gate timestamp, and decision ID.
- References to risk evidence and authentication evidence, never raw tokens.
- Outcome, reason code, and executed obligations.
- Accepted refund command or business intent if any.

Never log only `allowed=true`. When investigating a wrongful refund, you must explain why permission was granted based on which data at that moment.

Mandatory success audits must commit in the same transaction accepting the effect. Denied attempts or authentication errors may need a separate write path, because rolled-back business transactions discard records within them.

Useful operational signals include:

| Signal | What to inspect |
| --- | --- |
| Repeated requests with wrong tenant or unit | ID probing, broken client, or wrong scope source |
| Risk evidence repeatedly failing digest match | User altering content after evaluation or trying to reuse evidence |
| Frequent use of stale authentication | UX holding sessions too long or replay attempts |
| High rate of `INDETERMINATE` | Attribute source failing, timing out, or missing policy config |
| Frequent budget conflicts after `PERMIT` | Competing write path or missing locking protocol |
| Service account accessing many objects outside delegation chain | Overly broad privileges or abuse of act-on-behalf service |
| Decision divergence across service versions | Inconsistent policy rollout or enforcement points |

## 16. Testing logic attack scenarios

### 16.1. Testing attribute provenance and scope

| Scenario | What must be proven |
| --- | --- |
| Valid role, payment in different tenant | Cannot read or accept refund outside scope |
| Same tenant, different assigned unit | Generic role does not grant access to all payments |
| Client injects `risk=low`, `mfa=true`, or `trusted=true` | Does not alter trusted context |
| Risk evidence from payment A used for B | Does not grant permission |
| Evidence for small amount used for large amount | Rejected due to input mismatch or policy |
| Evidence with valid signature but expired | Does not grant permission solely on integrity |
| Action lacking policy or having unsupported obligation | Never auto-permits |
| IAM or mandatory attribute source lacks data | Never defaults to sufficient permission |
| Service account acting for unauthorized user | Cannot use technical privileges to bypass delegator scope |

### 16.2. Testing authentication and time

Test immediately before, at, and after boundaries according to system precision. For pure Java logic, use a controllable `Clock` or time abstraction; avoid real wall clocks and `sleep`.

Critical cases:

1. Access token refreshed, yet step-up authentication is too old.
2. Authentication or risk evaluation timestamp lies in the future beyond allowed skew.
3. Request starts while evidence is valid, but waits on locks past expiration.
4. Client clock shifts or client sends backdated timestamps.
5. Transaction crosses limit period boundaries or business hours.

When using PostgreSQL, note that `now()` and `CURRENT_TIMESTAMP` reflect transaction start time. A gate requiring real time after acquiring locks must pick an appropriate time source, such as taking a fresh timestamp from `clock_timestamp()` after holding needed locks. Integration tests must verify actual database time semantics, not merely mock `Clock` in Java.

### 16.3. Testing concurrency

Use two independent transactions and barriers or latches to control scheduling:

```text
A. Two requests concurrently try to claim remaining refund budget.
   Outcome: total refunded and reserved never exceeds allowed balance.

B. Local permission revoked concurrently with refund acceptance.
   Outcome: follows a valid serialization order of the locking protocol;
   never uses a stale snapshot outside the defined contract.

C. Payment changes state or unit while request waits.
   Outcome: gate evaluates current data after acquiring locks.

D. Risk evidence expires while waiting on locks.
   Outcome: never uses a timestamp captured before waiting to grant permission.
```

Check not just final balances; verify refund commands, reservations, audits, outbox entries, and related denial or conflict reasons.

### 16.4. Testing retries and commit boundaries

| Scenario | What must be proven |
| --- | --- |
| Same key and content replayed | Returns old command, creates no extra reservation |
| Same key, different amount or payment within key scope | Conflict per idempotency contract, not treated as new intent |
| New key, same business intent limited to one refund | Intent constraint prevents duplicate effects |
| Mandatory audit or outbox write fails | Remaining refund acceptance does not commit |
| Response lost after commit | Retry retrieves saved receipt |
| Provider timeout during refund | Never releases and creates a new instruction while old outcome is unknown |
| Execution permission lost, receipt-read permission remains | Replay only reads old outcome per policy, grants no new permission |
| Receipt-read permission also lost | Key does not become an unauthorized access path |

In the example, keys are scoped by payment. Using the same key string on another payment is a different scope. If an API chooses a broader scope, constraints and tests must reflect that choice accurately.

### 16.5. Testing by varying a single factor at a time

Starting from a permitted context, alter one mandatory condition at a time:

- Switch to an unassigned tenant or unit.
- Increase amount above limit while keeping other factors constant.
- Make authentication or risk evidence expired.
- Change the object's content version.
- Omit a mandatory obligation or cause it to fail.

Outcomes must shift per expected policy. This test strategy catches forgotten rules or `OR` branches accidentally letting one weak condition override other mandatory ones.

Not every policy is monotonic across every attribute; for example, tiered permissions may exist by amount. What must be proven is behavior matching published rules, without assuming universal properties contradicting policy.

## 17. Design mistakes to avoid

| Practice | Why it creates a logic flaw | Alternative |
| --- | --- | --- |
| Check only role | Does not constrain object, state, or conditions | Evaluate subject, action, resource, and environment |
| Trust client-declared attributes | Caller fabricates allow conditions | Authoritative attribute sources and scope checks |
| Check auth freshness via token issuance time | Fresh token does not prove recent step-up auth | Semantically verified authentication evidence |
| Proceed when policy fetch fails | Missing data turns into full permission | Indeterminate outcome never executes dependent actions |
| Check once before waiting on locks | Context may change by write time | Gate with current data and time |
| `PERMIT` then skip obligations | Decision decoupled from safety guarantees | Mandatory execution or rejection |
| Cache by user and role | Reuses permissions across objects or amounts | Properly scoped cache keys, versions, and expiration |
| Service account overrides all user permissions | Service becomes a privilege-escalation path | Constrain act-on-behalf chain and target object |
| Use risk evidence from old inputs | Favorable outcome applied to new content | Match digest, version, and validity window |
| Check only completed refunds | Concurrent commands exceed budget | Account for pending accepted reservations |
| Assume idempotency covers all deduplication | New keys create equivalent duplicate intents | Business constraints by intent or case |
| Protect controller while skipping consumer or batch | Same effect enters via weaker path | Same policy and protocol at every enforcement point |

## 18. Design exercise

Design a manual refund API for a multi-tenant system. Staff handle payments only in assigned units, with per-command limits and periodic aggregate limits. Sensitive amounts require recent step-up authentication and a risk assessment bound to refund contents.

Describe:

1. Which attributes are used for authorization, and which source is authoritative for each?
2. How do request, approve, and execute refund actions differ?
3. Where is the gate placed, and what data must stay consistent at the gate?
4. How is risk evidence bound to payment, amount, and data version?
5. How are aggregate limits safely reserved and released under concurrency or timeouts?
6. Should workers execute accepted commands using acceptance-time permissions or re-evaluate? What is the policy for permission revocation?
7. Under what conditions may a retry read a receipt, and what prevents it from creating a new refund?
8. Which tests prove that switching tenants, altering amounts, or using expired evidence cannot slip through an alternate entry path like batch or queue?

A sound design must explain why the right subject is permitted to perform the right action on the right object under the right conditions, while keeping required conditions consistent when the system actually accepts the business effect.
