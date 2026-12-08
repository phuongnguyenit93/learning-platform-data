# Feature flag safety

## 1. How do feature flags change operational behavior?

A feature flag is a mechanism for selecting application behavior through configuration, often modifiable while the system is running. A flag might determine which tenant uses a new algorithm, whether a shadow evaluation step runs, or whether new refund execution commands are accepted. In the **Deployment Operations** chapter, flag safety means that such changes do not open a path to bypass business rules, cause instances to enforce two different contracts for the same operation, or cause retries to create duplicate effects.

The running example is a refund service with these invariants:

- An actor may only operate on objects and tenants permitted by policy.
- A request creator must not self-approve their own request.
- Only requests approved with the exact matching content may proceed to execution.
- Total refunded and reserved amounts must not exceed the refundable amount.
- Re-sent commands, re-run workers, and duplicate callbacks must not issue a second refund.

Two engines, `V1` and `V2`, may optimize processing differently, but both must preserve these invariants. An enabled flag does not mean the caller is authorized; a disabled flag is likewise no reason to skip data validation or drop a mandatory step.

An execution condition should be understood as:

```text
allow new command execution
    = authorized on the object
      AND valid approval state and content
      AND money invariants and idempotency protected
      AND operational gate allows accepting new commands
      AND selected engine is compatible with current data
```

This is this lesson's model, not a built-in expression from a specific SDK. Examples use Java 17 and pseudocode for application contracts, independent of any particular feature flag library version.

## 2. Classifying flags by what they are allowed to change

| Type | Example in lesson | Scope allowed to change | What must not be inferred |
|---|---|---|---|
| Release/rollout | Choose engine `V1` or `V2` per tenant | Verified implementation selection | Engine may drop guards or alter permissions |
| Shadow | Run new policy for comparison on a snapshot | Trial computation and metrics collection | Allowed to write state, reserve funds, or send money again |
| Operational gate/kill switch | Allow accepting new refund executions | Pause new work at a defined boundary | All requests and external effects stopped instantaneously |
| Entitlement | Show a feature to a tenant per contract | One input to feature access policy | Permission on every object within that feature |
| Dynamic policy parameter | Limit via controlled configuration | Versioned policy change with range checks and edit permissions | Mere UI experiment requiring no controls |

Products may use different names for the same concepts. What matters is identifying business consequences rather than applying one default behavior to every flag.

An entitlement flag may participate in granting feature access by design, but it does not replace object, tenant, or state authorization checks. The [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) emphasizes least privilege, deny by default, and verifying authorization on every request at the appropriate boundary.

### 2.1. Flags that are dangerous from the way the question is framed

Names like `skip-refund-approval`, `disable-tenant-check`, or `ignore-idempotency` usually represent an ability to bypass business controls. If used to patch a production issue, a configuration change can become a workflow bypass.

A safer contract asks: "Which engine executes the same business action safely?" or "Should new commands be accepted?" In code, place mandatory guards at shared boundaries or require each branch to enforce the same contract and undergo equivalent testing. Never leave an old branch missing checks as a fallback considered safe.

## 3. Defining trust boundaries for flag data

### 3.1. Sensitive decisions belong on the server side

Browsers may receive flags to render buttons or corresponding UX. Users can still edit JavaScript, modify local storage, or call APIs directly. The server must evaluate operational conditions and check permissions itself when receiving commands; never accept a body like this as proof:

```json
{
  "refundId": "refund-123",
  "useNewEngine": true,
  "approvalRequired": false,
  "tenantId": "tenant-with-special-rollout"
}
```

Flags sent to the client are not secrets. Never put server tokens, connection details, signing keys, or sensitive data in flag payloads. If user-provided experience choices exist, treat them only as a suggestion within an allowlist; server policy still governs anything with business impact.

### 3.2. Evaluation context must come from trusted sources

Context may include targeting keys, tenants, rollout groups, regions, or account types. Fields related to authorization must be constructed from authenticated server data, not copied raw from user headers or JSON.

For instance, if rolling out by tenant, take the verified tenant from identity and membership relationships. Do not take an unchecked `X-Tenant-Id` and let the client pick its own cohort. Similarly, client-sent `isStaff` or `plan=enterprise` fields must never become conditions to enter privileged branches.

[OpenFeature Evaluation Context](https://openfeature.dev/specification/sections/evaluation-context/) defines targeting keys and context levels with override precedence, where invocation and `before` hooks can override lower-level values. The SDK merging context by rule does not mean merged data is authenticated. Control which hooks and adapters have authority to modify sensitive fields.

Never mutate a global context with per-request tenant values on a shared singleton. When two requests run concurrently, that can cause tenant A to be evaluated with tenant B's context. Use per-invocation context or lifecycle-appropriate propagation supported by your SDK; also check background jobs and async processing.

### 3.3. Keep cohorts sticky at the right business level

If rollout decisions need to remain consistent across a tenant's entire workflow, random per-request selection can cause creation to run `V1`, approval to run `V2`, and retry to return to `V1`. Choose a stable targeting key at the desired scope and persist the selected engine once an impactful command is accepted.

Stickiness in the flag system does not replace persisting business decisions: rules, weights, or keys can change. A long-running workflow may need its own `workflowVersion` or `executionEngine`. Send only minimal context required; do not send emails, payment details, or full principals if rollout only needs a stable pseudonymous tenant identifier.

## 4. Default values, evaluation errors, and stale caches

### 4.1. Safe defaults depend on the operation

| Case | Example handling in this design |
|---|---|
| Missing new-engine rollout flag | Use `V1` if `V1` still satisfies all invariants and data compatibility; if no safe branch exists, pause new commands |
| Missing configuration allowing refund execution | Stop accepting new executions; still allow authorized status reads |
| Missing shadow flag | Do not run shadow; main path continues per its policy |
| Engine value not in catalog | Do not guess an engine; pause new commands and emit configuration error signal |
| Provider not ready or cache too old | Apply operation-specific policy; do not treat a successful boolean return as proof config is fresh |
| Flag contains mistyped, negative, or out-of-bounds limit | Reject that configuration; never coerce or default to "unlimited" |

Fail closed in this lesson means stopping **new commands with sensitive impact when no sufficiently trustworthy operational decision exists**, not shutting down every endpoint and abandoning in-flight effects. Status-read APIs or reconciliation flows may need to continue operating for proper recovery.

### 4.2. A returned boolean does not reveal the result's source

With an SDK, `false` could be a rule evaluation, a default value for a nonexistent flag, or a fallback on provider error. Likewise, `true` could come from an unupdated cache. Logging only `flag=true/false` is insufficient for investigation.

The [OpenFeature Flag Evaluation API](https://openfeature.dev/specification/sections/flag-evaluation/) specifies that evaluation APIs return default values on abnormal execution; detailed evaluation exposes additional information such as reason and error code. Therefore, `try/catch` around a boolean-only call is insufficient to detect all evaluation errors. When using OpenFeature, read evaluation details as supported by the SDK/provider and map them explicitly to operational decisions.

Metadata varies across providers. A provider might supply a reason or status info without providing a configuration revision or per-flag freshness proof. [OpenFeature Providers](https://openfeature.dev/specification/sections/providers/) describe resolution details and reasons such as cached or stale; interpret them per the provider's contract rather than assuming a strong-consistency protocol.

### 4.3. Freshness must be measured from configuration confirmation

When the application evaluates a flag is not when flag data was refreshed. If every cache read updates `lastUpdated=now`, a disconnected configuration from hours ago still looks freshly confirmed.

Distinguish at least:

```text
evaluatedAt  = when the application computes the result for the current command
verifiedAt   = when a trusted source confirmed the configuration snapshot is still valid
revision     = configuration version/identifier if genuinely provided by the source
```

Set configuration age bounds based on risk, propagation latency, and measured recovery capability. If a provider does not supply enough data to verify that requirement, add an appropriate adapter/protocol or choose another mechanism for critical execution gates. Never fabricate an accurate-looking revision from the request timestamp.

## 5. Locking in one consistent snapshot for a single decision

If a handler reads the same flag in multiple places, configuration can change between validation, amount calculation, and persistence. The decision should be normalized at a clear boundary and passed downward in immutable form.

Reading three flags sequentially into a record does not automatically create an atomic snapshot. If three values require the same revision, use a versioned configuration document loaded atomically or a provider-guaranteed snapshot capability. For independent flags, define and test every valid combination; dependencies shown on a dashboard do not prove code reads all values simultaneously.

### 5.1. Java example for the new-execution admission gate

The following code is application policy, not OpenFeature API. The adapter must construct `VerifiedSnapshot` from **a single document that has been authenticated, schema-validated, and consistently loaded**. `verifiedAt` must only be updated upon valid confirmation from the config source, not on every cache read. Never build this object from a user request body.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class RefundExecutionGate {

    public enum Engine { V1, V2 }

    public record VerifiedSnapshot(
            boolean allowNewExecutions,
            Engine engine,
            String revision,
            Instant verifiedAt) {
        public VerifiedSnapshot {
            Objects.requireNonNull(engine);
            Objects.requireNonNull(revision);
            Objects.requireNonNull(verifiedAt);
            if (revision.isBlank()) {
                throw new IllegalArgumentException("MISSING_REVISION");
            }
        }
    }

    public record ExecutionPlan(Engine engine, String flagRevision) {}

    public static final class ExecutionPaused extends RuntimeException {
        public ExecutionPaused(String reason) {
            super(reason);
        }
    }

    private final Duration maxAge;

    public RefundExecutionGate(Duration maxAge) {
        Objects.requireNonNull(maxAge);
        if (maxAge.isNegative() || maxAge.isZero()) {
            throw new IllegalArgumentException("INVALID_MAX_AGE");
        }
        this.maxAge = maxAge;
    }

    public ExecutionPlan chooseForNewExecution(
            VerifiedSnapshot snapshot, Instant now) {
        Objects.requireNonNull(now);
        if (snapshot == null) {
            throw new ExecutionPaused("FLAGS_UNAVAILABLE");
        }
        if (now.isBefore(snapshot.verifiedAt())) {
            throw new ExecutionPaused("CLOCK_OR_METADATA_INVALID");
        }
        Duration age = Duration.between(snapshot.verifiedAt(), now);
        if (age.compareTo(maxAge) > 0) {
            throw new ExecutionPaused("FLAGS_TOO_OLD");
        }
        if (!snapshot.allowNewExecutions()) {
            throw new ExecutionPaused("NEW_EXECUTIONS_DISABLED");
        }
        return new ExecutionPlan(snapshot.engine(), snapshot.revision());
    }
}
```

`maxAge` is a decided and tested operational parameter; there is no universal safe number for all services. The adapter must map wrong types, unrecognized engines, missing revisions, or untrusted sources to an unusable state; never coerce an unknown string into `V1` to let the command proceed.

The example uses `Instant` to express time. Real implementations must manage clock skew and age measurement; measuring elapsed time within a single process may use an appropriate monotonic time source. The record and the name `VerifiedSnapshot` do not by themselves guarantee data authenticity, freshness, or provenance.

Returning an `ExecutionPlan` only means the local gate allowed engine selection at evaluation time. It does not prove the actor is authorized, the refund is approved, the limit suffices, or configuration will not change before commit. Those checks must still occur at business boundaries.

## 6. Keeping transactions and idempotency intact when flags change

A **pseudocode** flow for accepting a new execution could be:

```text
authenticate caller and derive trusted actor/tenant

begin transaction
    load scoped refund and required shared resources with concurrency control
    check object access and access to any stored command result
    inspect or claim idempotency record atomically

    if this command already committed:
        return its stored result under current access policy

    read one usable flag snapshot and choose execution plan
    check authoritative admission gate if strong cutoff is required
    check approval, approved content revision, current state and version
    check money reservation and all mandatory business invariants
    check chosen engine can process this workflow/schema version

    persist executionEngine, executionId and decision metadata
    move refund to PROCESSING using conditional update
    write ExecuteRefund intent to outbox
    store idempotent result
commit
```

Lock acquisition order in implementation must be consistent across all write paths. Pseudocode focuses on required responsibilities without prescribing a specific transaction API or database. Avoid slow remote calls to the flag service inside a lock-holding transaction; prepare a local snapshot and verify age plus any authoritative gate at command intake.

Key principles include:

- **Accepted execution decisions must be persisted.** Retries of the same execution must use the locked-in engine and external identifier; do not re-evaluate rollout and re-run on another engine.
- **Idempotency must be clearly scoped.** Keys should bind to tenant, resource, and command type per contract; the same key with a semantically different payload must be rejected. Never use a flag to bypass uniqueness constraints or deduplication trails.
- **Replaying results differs from accepting a new command.** When the gate is closed, results of already-committed commands may still be returned if the caller remains authorized; that does not create a new execution.
- **Outbox does not provide exactly-once across every system.** It persists intent atomically with the transaction, while workers and providers still need idempotency and duplicate handling. See [AWS Transactional outbox pattern](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html).
- **Dispatched money does not return automatically when a flag is turned off.** Timeouts require reconciliation; never immediately mark `FAILED` and release reservations solely because configuration changed.

For example, the first request chooses `V2`, commits `executionId=E1`, and loses the response. Then rollout reverts to `V1`. A retried request with the same key must resolve to `E1`; workers process or reconcile `E1` under the persisted contract rather than creating `E2` under the new engine.

If external APIs use idempotency keys, keep the key stable for the same execution and understand the provider's retention window and scope. [Stripe Idempotent requests](https://docs.stripe.com/api/idempotent_requests) is one concrete contract example; do not assume every API stores and replays results identically.

## 7. Kill switches with consistency bounds and propagation delay

### 7.1. "Off" must have a specific meaning

For refunds, distinguish:

| Stop scope | Meaning | Work still requiring handling |
|---|---|---|
| Stop accepting new commands | Create no additional executions after the defined intake boundary | Return old results, track already-started effects |
| Stop sending unexecuted intents | Workers start no new external calls within the stopped scope | Classify work as sent, unsent, or unknown |
| Stop all processing | Additionally blocks well-defined steps | Must assess consequences for callbacks, reservation release, and reconciliation |

Using one shared boolean to block both outbound payouts and callback processing can result in refunds sent while internal ledgers are never updated. In this design, closing the gate blocks new executions; callback verification, status reads, and reconciliation flows continue under their own permissions and contracts. If an incident affects those flows directly, apply separate isolation with a recovery plan.

### 7.2. Local caches do not create simultaneous stops across all instances

One instance may have received the off revision while another still holds the on revision in cache. Evaluating once per command provides local consistency, but does not guarantee "no new commands after the operator clicked the button".

[Unleash Feature flag best practices](https://docs.getunleash.io/guides/feature-flag-best-practices) describes using caching and local evaluation to preserve availability during flag-system outages. For operations requiring a strict stop boundary, add an appropriate intake protocol; never treat cache availability as proof every instance received the latest configuration.

If the business tolerates propagation delay, define and measure bounds: update time, cache age, count of instances unconfirmed on the revision, new intents after stop request, and in-flight work volume. Network partitions must be included in policy rather than measuring only in healthy connectivity.

### 7.3. Example authoritative intake gate in the database

When a stronger boundary is required, you can use a `business_execution_gate` row in the same database as the command-intake transaction. PostgreSQL 18 SQL example with driver-bound parameters:

```sql
-- Inside every transaction accepting a new execution:
SELECT enabled, epoch
FROM business_execution_gate
WHERE scope = :scope
FOR SHARE;

-- Only when enabled = true, write execution/outbox in the same transaction.
-- Hold the lock until that transaction commits or rolls back.
```

Closing the gate in a separately authorized administrative transaction:

```sql
UPDATE business_execution_gate
SET enabled = false,
    epoch = epoch + 1
WHERE scope = :scope;
```

Under this protocol, closing waits for transactions holding shared locks on the gate row to finish; intake transactions after the close commits will observe the gate disabled. This property holds only if every intake path reads the exact row from the authoritative source, checks `enabled`, holds the lock, and writes intent in the same transaction. Do not read the gate from a potentially lagging read replica, do not skip on a missing row, and do not allow another path to write intents bypassing the gate. The corresponding locking mechanism is described in [PostgreSQL Explicit Locking](https://www.postgresql.org/docs/18/explicit-locking.html).

Keep lock ordering between the gate and business resources consistent, keep transactions short, and never hold locks across network calls. If scopes include both a global gate and a tenant gate, define a fixed order and clear coordination. A shared gate row also carries contention costs that must be measured before adopting the design.

The boundary protected in the example is **commit of accepting a new intent**, not when the provider processes money. Intents committed prior to closing may still be queued or already sent over the network. Inventory and handle them per the defined stop scope. The `epoch` field only stamps the gate version; it does not block an external HTTP call unless the receiver enforces a matching fencing protocol.

Changing a flag on a dashboard and committing the database gate are also not automatically atomic. Runbooks must specify which mechanism establishes the authoritative stop boundary and verify its commit, rather than relying on dashboard indicator state.

## 8. Rollout and rollback must be compatible with existing data

### 8.1. Gradual expansion backed by business evidence

An illustrative plan for a new refund engine:

| Stage | Action | Evidence before expanding |
|---|---|---|
| Preparation | Deploy code understanding required schema/workflow versions; still select current safe engine | Both branches preserve permissions, state machine, invariants, and idempotency |
| Shadow | Compare `V2`'s pure decision logic on authorized read data | Discrepancies explained; no second business effect produced |
| Canary | Select a controlled tenant set with sufficient observability | Flag decisions match cohort, no money drift or duplicate executions |
| Expansion | Increase scope in stages | Business metrics, errors, cache, and backlog within defined limits |
| Completion | Use target branch, confirm no work still needs the old branch | Flag/code cleanup plan exists, while keeping needed operational gates |

Tenant percentage does not equal traffic or monetary percentage. One large tenant may carry most of the financial risk; cohorts must reflect business scale and characteristics, not just a dashboard number.

Stop conditions should not be limited to HTTP 5xx rates. Observe refunded-plus-reserved amounts, executions per business entity, object-level authorization outcomes, reconciliation latency, and invalid transitions. Security or monetary discrepancies must not be masked inside a system-wide average.

### 8.2. Turning off a flag does not reverse migrations or history

Suppose `V2` creates a state that `V1` does not understand or stores amounts under a different contract. Reverting rollout to `V1` does not revert data to the old format. An old instance encountering an unfamiliar state must never default it to "unapproved" and re-execute.

For rollback to be meaningful, answer:

- Can the old version read data and messages produced by the new version?
- Which engine or policy have in-flight workflows locked in? Can they continue safely, or must they pause and go through a recovery adapter?
- Does an already-sent external execution retain the same execution ID and idempotency key on rollback?
- Which version handles outbox items, queues, and late-arriving callbacks?
- Are backfilled data or schema changes compatible with both branches during transition?

One organization pattern is to expand schema compatibly first, deploy readers that understand both contracts, shift writers gradually, and remove old components only once no dependencies remain. This strategy must be tailored to the real data model; do not assume keeping two code branches automatically solves compatibility.

If `V1` has a known vulnerability, "turning off `V2`" to fall back to `V1` is not a safe option. You may need to close new-command intake, patch a safe build, or deploy a dedicated recovery path. Always describe rollback in terms of processable behavior and data, not solely flag values.

## 9. Shadow and policy trials must not create authorization bypasses

Shadowing means running new processing logic to observe results without using them as the primary decision. For sensitive operations, shadow only what can be evaluated purely on authorized snapshots.

**Pseudocode** example:

```text
primaryDecision = approvedPolicy.evaluate(trustedSnapshot)

if shadowEnabled:
    candidateDecision = candidatePolicy.evaluateReadOnly(trustedSnapshot)
    record bounded comparison metadata

enforce primaryDecision
```

Never call both `v1.executeRefund()` and `v2.executeRefund()` and discard one response. Both may still disburse money, create history, reserve funds, or consume idempotency keys. Likewise, do not rely on a rolled-back transaction to simulate shadow if code calls external systems; database rollback does not revoke network effects.

Shadow snapshots must be retrieved after required access checks and restricted to authorized data. Never let a candidate policy query other tenants' objects or export sensitive data to analytics systems just because it is "only a trial".

If the candidate denies while primary allows, or vice versa, record the discrepancy type and sufficient context for investigation. Never automatically choose the more permissive decision to optimize conversion. When deploying a stricter policy, an explicit controlled release decision covering impact and handling procedures is required; shadow itself is not policy change approval.

Cap CPU, execution time, log volume, and queries for shadow runs. A failure in an observation branch must not silently turn into a primary business failure or exhaust system resources. If audit logging is mandatory, specify it as an independent contract rather than depending on random shadow failures.

## 10. Protecting flag modification permissions and production configuration

Anyone with permission to change flags can affect rollout scope, limits, or command acceptance across many tenants. Therefore, treat the flag control plane as a critical governance boundary.

| Surface | Risk-based controls needed |
|---|---|
| Admin accounts | Appropriate SSO/MFA, least privilege, revocation across personnel lifecycle |
| Permission scopes | Separate environments, projects, config reads, targeting edits, and production expansion |
| SDK tokens | Minimal read permissions only, scoped per environment; never use admin tokens in applications |
| Sensitive changes | Specific diff, accountable owner, impact review, and appropriate approval tier |
| Flag change APIs | Authentication, authorization, audit; never expose override endpoints via production headers or query params |
| Configuration sources | Source authentication and transport/storage protection per architecture; schema, type, and range checks |

Separate secrets and connection settings from flags. [Unleash Feature flag management](https://docs.getunleash.io/guides/best-practices-using-feature-flags-at-scale) discusses change authorization, auditing, and avoiding using feature flags as a sensitive configuration store. Capabilities like approval workflows, history, or token scoping depend on product and deployment tier; verify actual capabilities rather than assuming.

For dynamic limit or permission changes, proposals must state old/new values, tenant scope, effective time, behavior for in-flight commands, and recovery method. Do not merely approve "enable flag" when the flag name hides a policy change.

Incident break-glass access also requires narrow scope, explicit expiration, and audit trails. An appropriate emergency measure may be closing the command-intake gate; never provide a flag that disables tenant checks, state machines, or auditing for a "quick fix".

Each flag should have a short record: purpose, owner, environment, value type, default/fallback, context source, dependencies, risk level, propagation measurement method, rollback plan, and removal criteria. For long-lived kill switches, replace expiration dates with an active review schedule so a still-needed control is not accidentally deleted.

## 11. Testing feature flags under abuse and failure scenarios

### 11.1. Test both flag decisions and business effects

Adapter/gate unit tests help verify fallbacks and type checks; integration tests must prove authorization, transactions, versions, and idempotency remain enforced across every branch. A test mocking an SDK to return `true` and asserting only that the handler ran is insufficient to prove safety.

| Scenario | What must be proven |
|---|---|
| Flag enabled but actor unauthorized | Business action does not execute; no payout intent written |
| Flag enabled for tenant A, request accesses tenant B resource | Object authorization still blocks; rollout context grants no cross-tenant access |
| Client modifies header, cookie, local storage, or body flag | Server uses trusted context and skips no guards |
| Flag off/on across every engine branch | No self-approval, skipped steps, over-refunding, or skipped idempotency |
| Nonexistent or misspelled flag | Purpose-aligned default; missing-config signal emitted, never silently opens sensitive action |
| Provider uninitialized or unbound | Code default is not treated as confirmation from configuration source |
| Provider failure, stale cache, insufficient metadata | Behavior obeys per-operation contract; cache age is not self-refreshed |
| Mistyped boolean/string/object or unknown schema | Not coerced into allowed value; no execution plan created from invalid config |
| Two concurrent requests from two tenants | No context leakage through global/singleton or improperly cleared thread-local |
| Flag changes between steps of the same command | Decision uses one snapshot per contract, not mixed engines and policies |
| Two instances receive different revisions | Invariants remain true; strong stop boundaries rely only on designed authoritative mechanisms |
| Kill switch closes while unsent outbox items exist | Classified and handled per stop scope; do not assume none executed |
| Kill switch closes after network dispatch | Callbacks/reconciliation still update outcomes; funds are not released solely on timeout |
| Retry after rollout flips from `V2` to `V1` | Same command preserves execution ID, locked-in engine, and sends no second payout |
| Shadow enabled | Creates no reservation, transition, execution, or second payment call |
| Code rollback while new workflows/schemas exist | Old version handles per compatibility contract or stops safely, never resets state |
| Flag deleted while old instances or jobs remain | Missing flag does not re-enable faulty path via default |
| Misconfigured flag token or environment | Staging rules never drive production decisions; clear error signal raised |

Beyond individual cases, test valid combinations of rollout, shadow, gate, and workflow versions. With many flags, combinations grow rapidly; reduce dependent flags, standardize config documents, and use invariant-based testing. Pairwise testing can help find common interactions, but does not replace critical combinations identified in the threat model.

### 11.2. Testing stop boundaries with explicit execution schedules

For the database gate in section 7, an integration scenario might be:

```text
T1: command-intake transaction acquires FOR SHARE on enabled gate
T2: request to close gate must wait for T1 to finish
T1: commits intent E1 and releases lock
T2: writes gate disabled, increments epoch, and commits
T3: new command-intake transaction reads disabled gate, creates no E2

Separate check: E1 may still need dispatch or reconciliation per stop scope.
```

Run using separate connections/transactions with barriers or latches to control contention points. Do not use two sequential calls as evidence for concurrent schedules. Include transaction rollback, deadlock/timeout, and missing gate row cases; infrastructure errors must never become a gate bypass.

For cache timing, use a controllable clock in tests to verify right before, at, and after the age limit, plus future verification timestamps. For background pipelines, wait for conditions with timeouts and inspect persistent data; do not treat sleeping a fixed duration as proof of convergence.

Verify effects via state/version, monetary totals, idempotency/outbox record counts, and execution IDs at the simulated provider. Do not assert only HTTP status: error responses can still accompany an unintended disbursement.

## 12. Observability, incident response, and flag lifecycle cleanup

### 12.1. Recording the decision actually applied

An operational decision record may include command ID, execution ID if any, operation code, app version, engine, real configuration revision if available, result source, data age, normalized reason/error code, and correlation ID. Link with business audits to distinguish:

```text
FLAG_EVALUATION_FALLBACK -> had to use default value or lacked a trustworthy snapshot
NEW_EXECUTION_PAUSED    -> operational gate rejected accepting a new execution
BUSINESS_RULE_REJECTED  -> authorization, state, or business invariant unsatisfied
EXECUTION_ADMITTED      -> execution intent was committed
REFUND_CONFIRMED        -> outcome confirmed per business protocol
```

Do not infer refunded amounts from how often a flag evaluated true or SDK evaluation event counts. One request may evaluate many flags, and an admitted intent may still await external confirmation. Use verified business data for financial and outcome metrics.

Useful metrics include fallback rate by flag/error type, snapshot age, config propagation latency, instances not yet confirming target state, new commands after stop request, outbox age, and workflows needing reconciliation. Never use user ID, tenant ID, execution ID, or full targeting context as unbounded metric labels.

Logs and traces should retain only necessary data, normalize provider errors, and bound payload sizes. Do not log SDK tokens, payment bodies, or full contexts. If telemetry is sampled, do not treat sampled counts as true business totals; mandatory audits need their own reliable storage mechanism.

### 12.2. Pause and recovery runbook

A refund incident runbook may include:

1. Identify discrepancy type, tenant/engine scope, and where effects are generated; preserve configuration evidence and app version.
2. Close new-command intake using the chosen authoritative mechanism; if using a shared gate, confirm the close transaction committed. Synchronize display/rollout flags per process rather than just checking button color.
3. Inventory accepted, in-flight, awaiting-result, and unknown-outcome work. Stop new dispatches if incident scope requires it, while keeping reconciliation and evidence-intake paths safe.
4. Inspect revisions and health across instances, tokens/environments, cache age, outbox, and financial data; never bulk-release reservations while external effects remain unknown.
5. Patch the faulty branch or select a safe branch able to read current data. Confirm retries preserve prior identifiers and do not re-execute processed items.
6. Re-open with narrow scope after checking invariants, backlogs, and compatibility; observe business outcomes before widening scope. Record who changed what, scope, and actual effective time.

This is a framework to specialize to your architecture, not a guarantee every incident is resolved by toggling a flag. If effects already left the system, appropriate reconciliation or compensation protocols are required; config rollback does not undo an already-executed transaction.

### 12.3. Removing flags without altering safety contracts

After rollout, short-lived flags become maintenance debt if two untested branches remain. Cleanup should remove the unneeded branch, preserve mandatory guards, check old jobs/consumers and deployments, and then archive/delete configuration per product capabilities. Never reuse an old key for a new meaning because old code may still reference that key.

If rollback to a flag-using version remains possible, know that version's default once the flag is removed. You may need to retain configuration during a compatibility window or execute a multi-step removal plan. For long-lived kill switches, verify they remain tested and owned; do not delete them merely because a general rule requires all flags to expire.

Safe feature flags allow changing deployment paths and work-intake scope while authorization, invariants, state machines, and idempotency remain enforced. Every decision requires a trusted source, clear error behavior, acknowledged consistency bounds, and evidence of actual business impact.
