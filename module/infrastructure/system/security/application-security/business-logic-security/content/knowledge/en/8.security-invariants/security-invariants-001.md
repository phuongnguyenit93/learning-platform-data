# Invariant definition

## 1. What is an invariant?

An **invariant** is a predicate that holds true in every reachable state of a defined system model. When designing an application, we typically start with a **desired invariant**: a condition that must always remain true to protect data, assets, or authority. Writing down the predicate does not yet prove that the actual implementation preserves it.

Examples:

- Available inventory quantity is non-negative.
- The creator of a request is not the approver of that decision.
- Total refunded amount plus the amount currently reserved for refunds does not exceed the allowed budget.
- A reward entitlement with a specific business identity must not be granted twice.

"Invariant" does not mean values never change. Available inventory can decrease from 10 to 6; what stays constant is the relationship or bound, such as `available >= 0`.

In the **Security Invariants** chapter, the goal is to turn business protection requirements into predicates clear enough to enforce and verify. This lesson ties that concept to object-level authorization, state machines, transactions, idempotency, and business logic attack scenarios.

After this lesson, you will be able to:

- Define an invariant with specific objects, value domains, scope, and observation points.
- Distinguish invariants from input validation, preconditions, and postconditions.
- Find counterexamples for a predicate that is too weak or an implementation that fails to preserve the predicate.
- Explain why every state transition path must preserve the invariant.
- Choose representations and testing approaches without mistaking a single check for system-wide guarantees.

The definition in terms of reachable states aligns with Leslie Lamport's presentation in the TLA+/PlusCal documentation. This lesson applies that idea to analyze business applications without requiring formal tool installation. [Source: PlusCal Tutorial — Invariants](https://lamport.azurewebsites.net/tla/tutorial/session6.html#invariants).

## 2. You must define the model before saying "always true"

An invariant is meaningful only when you know what the system consists of and which changes are allowed to occur.

### 2.1. Three minimal components

```text
State S:
  The data meaningful for deciding correctness.

Init(S):
  The states that can serve as starting points.

Next(S, command, S'):
  The transitions from a previous state to a next state.
```

The notation `S'` reads as "next state", not a derivative. If `I` is the predicate to preserve, the goal is:

```text
For every reachable state S:
  I(S) = true
```

"Reachable" is determined from the initial states and the steps of the model. You must not define it as "states that already satisfy I" and then use that definition to conclude I is always true; doing so hides the bugs you need to find.

### 2.2. Observation scope is part of the specification

In a database-backed application, you can choose the business state after each committed transaction as the observation boundary. An internal operation may consist of multiple statements, but related changes must appear as a consistent unit to the designated observer.

This does not permit producing external side effects while data is still invalid and expecting a rollback to fix them. An emitted email, shipping order, or external refund may be part of the observable state that a local transaction cannot revoke.

You must specify:

- Does the invariant apply to a single object, a tenant, a set of objects, or the entire system?
- Is it required after every method, every transaction, or every step of a distributed protocol?
- Is cached data or a read replica a source of truth or only a potentially stale projection?
- Which actors, jobs, data imports, migrations, and administrative operations can modify state?

### 2.3. State can include evidence or history

The predicate "every accepted approval decision is performed by someone other than the requester" requires data about both the requester and the approver of that decision. Looking only at the current status field of the request may not be sufficient.

A requirement about operation history can be checked by storing the necessary evidence in the state model. You must not infer valid history merely because the final record has a valid shape.

## 3. Distinguishing invariants from closely related concepts

| Concept | When must it hold? | Inventory reservation example |
| --- | --- | --- |
| Input validation | When accepting a command under the contract | `quantity` is a positive integer within bounds |
| Precondition | Before a specific operation | At least `quantity` units remain available to reserve |
| Postcondition | After a successful operation | Available decreases and reserved increases by the same amount |
| Invariant | Every observable state in the model | Quantities are non-negative and the sum is conserved |
| Progress requirement | Over an execution trace, under defined conditions | Accepted work is eventually processed or resolved |

These categories are not strictly mutually exclusive. `quantity > 0` is a condition on a request; if the model requires every stored reservation to have a positive quantity, then positive quantity across all reservations is also a state invariant.

### 3.1. An operation can succeed correctly while the whole system becomes invalid

A reserve function has the postcondition "create a reservation with the requested quantity." Without a condition on the total, two calls can both create reservations exceeding available stock. The postcondition of a single call does not express enough to protect the system.

Conversely, checking an invariant after an operation does not tell you whether the operation served its intended purpose. A no-op function can preserve `available >= 0`, yet fail to satisfy valid reservation requests.

### 3.2. Safety and liveness complement each other

Security invariants in this lesson primarily express **safety**: bad states never occur, such as not overselling inventory or not self-approving.

**Liveness** concerns progress, such as pending work eventually being resolved when required operational conditions are met. Holding resources forever may not break a sum formula, but it prevents others from using the system.

A workflow that rejects every command can preserve many invariants while failing to serve the business. You must also test that authorized operations actually succeed; do not turn invariant definitions into an excuse to block the entire system.

### 3.3. An invariant is not Java object immutability

A record or an object that disallows mutating attributes can prevent partial updates in memory. It can still represent an invalid state if its constructor accepts invalid data.

Conversely, an aggregate with mutable state still preserves an invariant if every valid transition preserves the condition. "Immutable object" and "business invariant" solve related but distinct problems.

## 4. How to write a sufficiently clear invariant

A well-formed statement must specify at least the subject/object, condition, unit, scope, and enforcement boundary.

### 4.1. Turning vague sentences into verifiable predicates

| Vague statement | Concrete formulation under an assumed policy |
| --- | --- |
| Must not over-refund | For each payment and currency, total refunded plus currently reserved does not exceed the defined refund budget |
| Must not self-approve | For each accepted approval decision, the approving human differs from the requesting human under trusted identities |
| Promo code is single-use | For each eligible promo entitlement–principal pair, successful redemption count does not exceed 1 |
| Order must be valid before shipping | Each accepted fulfillment intent must have an authorization basis, matching content, and not exceed remaining allowed quantity |

For example, "once" needs an identity unit: one account, one human, one order, or one campaign? If the policy only limits per account, do not describe it as though it proves a per-human limit.

### 4.2. State activation conditions explicitly

A `DRAFT` request does not yet need an approver. A conditional invariant can be written as:

```text
For every request r:
  if r is in a state requiring active approval
  then valid approval evidence exists bound to the exact content version.
```

If no request ever reaches that state, the predicate holds vacuously without proving the approval flow can run. That is why you must test both permitted conditions and progress requirements.

### 4.3. Use the right source and timing of truth

Price, owner, tenant, actor identity, and permissions must not be taken from client-supplied data if they serve as protection grounds. A predicate comparing two fields both arbitrarily controlled by the caller can always evaluate to true without protecting anything.

For historical decisions, distinguish permissions at decision time from current permissions. A user's later role change does not retroactively prove an old approval was invalid. If policy requires freezing unexecuted decisions upon permission revocation, model that condition separately.

OWASP Business Logic Security recommends explicitly documenting invariants and identifying where they are enforced. Invariants must be paired with authoritative data sources and protections at the operation boundary, not left only in documentation. [Source: OWASP Business Logic Security](https://cheatsheetseries.owasp.org/cheatsheets/Business_Logic_Security_Cheat_Sheet.html).

## 5. Running example: inventory budget of a single SKU

### 5.1. Choosing model assumptions

Suppose a SKU within a tenant starts with 10 units. Within the example scope, there is no restocking, shrinkage, adjustment, or return. Each reservation is either confirmed or canceled in full; partial handling requires extending the model.

Let:

- `C`: initial quantity, equal to 10 and constant in this example.
- `A`: available quantity.
- `R`: quantity currently held by reservations not yet definitively finalized.
- `F`: quantity recorded as consumed at the defined fulfillment commitment point.

All quantities share the same product unit, SKU, and tenant. Do not add quantities across different item types or scopes.

### 5.2. A set of invariants instead of a single formula

```text
I1 — Value domain:
  C, A, R, F are non-negative integers.

I2 — Budget conservation:
  A + R + F = C.

I3 — Detail reconciliation:
  R = sum of quantity of reservations currently holding budget
      for the matching tenant and SKU.

I4 — Binding:
  each reservation is linked to the proper authorized budget;
  its quantity is positive and cannot be arbitrarily reassigned to another tenant.
```

States that can still execute or have unknown outcomes must remain in the "currently holding budget" set under the model. Summing only `ACTIVE` while omitting in-flight execution states makes remaining stock appear larger than reality.

This invariant set may also need conditions on confirmed quantity, intent identity, and external effects. The four conditions above suffice to analyze the example, though they are not a complete guarantee for a distributed warehouse system.

### 5.3. Values change while relationships are preserved

| Step | A | R | F | A + R + F |
| --- | --- | --- | --- | --- |
| Initialize | 10 | 0 | 0 | 10 |
| Reserve 4 | 6 | 4 | 0 | 10 |
| Confirm full reservation of 4 | 6 | 0 | 4 | 10 |
| Reserve another 2 | 4 | 2 | 4 | 10 |
| Safely cancel reservation of 2 | 6 | 0 | 4 | 10 |

Each step must also update reservation details so `I3` holds at the observation boundary. Maintaining the total on one record while forgetting to update detail rows still violates the invariant set.

If restocking or returns are introduced, do not keep assuming "constant C" implicitly. You must add inflow/outflow sources or adjustment ledgers, authorization for those operations, and the corresponding conservation formula.

### 5.4. Counterexample for an overly weak set of conditions

Suppose two requests concurrently read `A = 10`, each wanting to reserve 7. A flawed implementation computes on a stale copy and writes absolute values:

```text
Request X reads A=10, R=0 and creates reservation 7.
Request Y also reads A=10, R=0 and creates reservation 7.

X writes A=3, R=7.
Y overwrites A=3, R=7 based on its stale copy.
```

The final counters remain non-negative and `A + R + F = 10`. Yet two reservations were accepted totaling 14 while `R = 7`; `I3` is broken.

The takeaway is not that the conservation formula is wrong. It is right, but insufficient to express the entire goal. You also need linkage to detail commitments and concurrency control protecting writes.

## 6. Why must every transition preserve the invariant?

### 6.1. Two foundational questions

A sufficient way to prove predicate `I` is preserved is:

```text
Base case:
  Init(S) => I(S)

Preservation across transitions:
  I(S) AND Next(S, command, S') => I(S')
```

Starting from a valid initial state, if every step preserves the predicate, then every state reachable through those steps is valid. However, not every desired invariant is strong enough on its own for an inductive proof; you may need a stronger predicate `J` that is preserved and implies `I`. [Source: Leslie Lamport — Inductive Invariance](https://lamport.azurewebsites.net/tla/inductive-invariant.pdf).

In everyday engineering, this way of thinking leads to two concrete tasks: verifying initial data and enumerating all write paths capable of altering the condition.

### 6.2. Illustrating the reserve operation

For quantity `q`, choose preconditions `q > 0` and `A >= q`. Post-state of a successful reservation:

```text
A' = A - q
R' = R + q
F' = F
C' = C
```

Then:

```text
A' + R' + F'
  = (A - q) + (R + q) + F
  = A + R + F
  = C
```

The precondition keeps `A'` non-negative. To match details, the same step must create exactly one reservation of quantity `q` in the corresponding scope. Algebraic manipulation on paper does not yet prove concurrency safety, caller authorization, or external effects.

### 6.3. Errors and admin paths are also part of the model

Transitions to inspect include create, update, cancel, confirm, retry, worker, import, migration, and operational tools. If a direct write path bypasses controls, it can still drive the system into an invalid state.

For commands rejected before mutation, the expectation is usually that business state remains unchanged. Rejection audit records may grow, so "unchanged" should specify which slice of state; do not write a formula spanning the audit log and treat writing an audit log as a violation.

If existing data is already corrupted, a new function that preserves invariants on valid inputs will not heal the initial state. You need a plan to inspect, reconcile, and repair data with evidence before declaring the entire state compliant.

## 7. Java example: protecting local invariants with a value type

The following snippet represents the arithmetic portion `I1` and `I2`. It does not manage detail reservations, actor identity, or database synchronization.

```java
public record InventoryBudget(
        long initial,
        long available,
        long reserved,
        long fulfilled) {

    public InventoryBudget {
        if (initial < 0 || available < 0
                || reserved < 0 || fulfilled < 0) {
            throw new IllegalArgumentException("NEGATIVE_QUANTITY");
        }

        long accounted = Math.addExact(
                Math.addExact(available, reserved), fulfilled);

        if (accounted != initial) {
            throw new IllegalArgumentException("UNBALANCED_INVENTORY");
        }
    }

    public InventoryBudget reserve(long quantity) {
        if (quantity <= 0 || quantity > available) {
            throw new IllegalArgumentException("INSUFFICIENT_INVENTORY");
        }

        return new InventoryBudget(
                initial,
                available - quantity,
                Math.addExact(reserved, quantity),
                fulfilled);
    }
}
```

`new InventoryBudget(10, 10, 0, 0).reserve(4)` produces a value with `available = 6`, `reserved = 4`. Reserving another 7 from that value is rejected. `new InventoryBudget(10, 3, 6, 0)` is also rejected because the sum is only 9.

The constructor validates state and the method expresses a transition with explicit preconditions. `Math.addExact` detects overflow instead of letting addition wrap around `long`; the application layer must handle the error before persisting or emitting side effects.

Do not bind client requests directly to the domain type so clients can supply initial or fulfilled quantities. That data must come from trusted internal sources.

Two Java instances can both pass local checks on stale data. Therefore, this snippet does not prove `I3` or safety across two concurrent processes. It should not be described as the complete reservation control.

## 8. Data constraints and atomicity

### 8.1. Invariants expressible on a single row

PostgreSQL schema example for the budget under consideration:

```sql
CREATE TABLE inventory_budget (
    tenant_id UUID NOT NULL,
    sku_id UUID NOT NULL,
    initial_quantity BIGINT NOT NULL,
    available_quantity BIGINT NOT NULL,
    reserved_quantity BIGINT NOT NULL,
    fulfilled_quantity BIGINT NOT NULL,
    PRIMARY KEY (tenant_id, sku_id),
    CONSTRAINT ck_non_negative CHECK (
        initial_quantity >= 0
        AND available_quantity >= 0
        AND reserved_quantity >= 0
        AND fulfilled_quantity >= 0
    ),
    CONSTRAINT ck_inventory_conservation CHECK (
        initial_quantity = available_quantity
                         + reserved_quantity
                         + fulfilled_quantity
    )
);
```

`NOT NULL` is part of the specification, not decorative detail. In PostgreSQL, `CHECK` does not automatically reject null values merely because an expression contains comparisons. Moreover, ordinary `CHECK` constraints do not protect sum conditions referencing other rows; choose appropriate mechanisms for each kind of relation. [Source: PostgreSQL Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html).

The schema above does not guarantee counters match reservations. Foreign keys can protect existence and tenant alignment when designed properly; they do not automatically prove the sum of reservations equals `reserved_quantity`.

### 8.2. Check and write must jointly guard a decision

A conditional update for the budget portion:

```sql
UPDATE inventory_budget
SET available_quantity = available_quantity - :quantity,
    reserved_quantity = reserved_quantity + :quantity
WHERE tenant_id = :trusted_tenant_id
  AND sku_id = :verified_sku_id
  AND :quantity > 0
  AND available_quantity >= :quantity;
```

Proceed only if `affectedRows = 1`. Insert the reservation and write required data within the same transaction; if a later step fails, roll back the budget shift.

Locking, conditional updates, optimistic locking, or appropriate isolation levels must be chosen according to the invariant being preserved. Merely adding a transaction annotation does not eliminate all invalid interleavings.

### 8.3. Distinguish business boundaries from constraint check timing

An invariant linking multiple rows may be required at commit time, whereas implementation spans multiple statements. You must control how those statements are grouped and how other observers see them.

Do not assume every constraint is deferred until commit. Constraint type and database configuration determine when checks run. In the example, updating both counters in one statement preserves the row-level formula; matching reservations requires additional consistency mechanisms.

Reconciliation also needs a consistent snapshot. Reading counters at one time and reading detail sums at another can report discrepancies even when every committed state is valid. Conversely, reading from a stale cache is insufficient to conclude the primary data source violated the invariant.

## 9. Security invariants also involve actors, state, and operation identity

### 9.1. Call authorization is a step condition; valid history requires evidence

The rule "the actor must be authorized to approve this object" is evaluated when accepting or executing a step. To express the corresponding goal as a state predicate, accepted decisions and their evidence can be included in the model:

```text
For every accepted approval decision:
  an authorization basis exists for the exact actor, action,
  tenant, and object under the policy at decision time;
  the approver is not the requester if policy requires;
  the executed content matches the approved content.
```

Do not merely check `approvedBy IS NOT NULL`. A non-null value does not prove that person had permission or that the workflow did not skip steps.

Evidence must also be generated and protected by trusted mechanisms. If the client can supply all "approved" fields itself, a fully populated record provides no security guarantee.

### 9.2. Final state does not prove the order of steps was valid

A `PAID` or `APPROVED` record can have every field populated yet have been created by an unauthorized transition. An enum restricts state names, not the state transition graph.

You need conditional transition models, such as allowing approval only from `SUBMITTED`, and evidence to verify the decision's provenance. When editing content after approval is permitted, model invalidation or replacement of the decision according to policy.

### 9.3. At-most-once does not mean every request is sent only once

An invariant can be:

```text
For every identified business intent:
  the number of accepted business effects does not exceed 1.
```

A client can retry multiple times and receive the result back without violating the invariant. Intent identity, key scope, and effect must be defined; do not treat every request with a new key as a newly granted entitlement.

"At-most-once" is a safety bound. Achieving "eventually executed once" also requires liveness and recovery. A provider accepting multiple deliveries while deduplicating effects differs from claiming the network delivers each message only once.

### 9.4. Unchanged data does not prove read operations are safe

An endpoint can return another tenant's data without writing to the database. If the model includes only database tables and counter sum checks, it will miss confidentiality violations.

To analyze that goal, include observed outputs, recipients, and permitted relationships in the behavioral or extended state model. Tests must inspect response contents and read permissions, not merely assert data was not modified.

## 10. Time and distributed systems change what must be modeled

### 10.1. Time does not enforce conditions on its own

An `expiresAt` column does not cause a reservation to cease existing or return stock to inventory by itself. If policy allows expiration, there must be a transition step and an actor executing it.

"Expired reservations are eventually resolved" is a liveness requirement, needing assumptions such as workers having an opportunity to run and required dependencies being recoverable. If strict timing bounds exist, model the clock, thresholds, and observation boundaries accordingly; do not just add a timestamp and assume protection.

For time-bounded permissions, check validity at the contract's decision time. To prevent operations after a revocation, define when revocation takes effect and how it coordinates with in-flight work.

### 10.2. Unknown external outcomes must be an intentional state

Suppose the system sent a fulfillment command and lost the response. The external system may have processed it. If internally you automatically cancel the reservation and return stock to available, someone else may reuse already committed resources.

Therefore, the model must keep in-flight/unknown portions in the appropriate budget bucket, linked to a durable intent and equipped with a query or reconciliation path. Release only with proper evidence that the effect can no longer happen, or proceed through a defined compensation workflow.

A single database transaction does not encompass external side effects. Deduplication guarantees at the receiver, stable identifiers, and recoverability must be explicitly placed into assumptions or design.

### 10.3. Distinguish source state from stale projections

A reporting screen may lag in updating reserved quantities. That can be acceptable if it is not the authority granting reservations and the lag fits the contract.

Conversely, do not invoke "eventual consistency" to let two places allocate from the same inventory beyond a hard limit with a promise to reconcile later. If allocation must be distributed, design budget partitioning or a coordination protocol that preserves the chosen safety goal.

A relationship that only converges back after an incident is not an invariant throughout the divergence window of that model. You can specify eventual convergence separately while enforcing a stronger invariant on the authoritative source of truth.

## 11. Verification via counterexamples and testing layers

### 11.1. One counterexample suffices to refute an "always true" claim

If a reachable state makes `I` false, find a short trace leading to it:

```text
Initial state
  → command or step 1
  → step 2
  → ...
  → state where I(S) = false
```

That trace can reveal buggy code, invalid environment assumptions, or an invariant statement misaligned with policy. Never modify a test to discard an inconvenient state without explaining why that state genuinely cannot occur.

### 11.2. Test matrix for the inventory model

| Scenario | What to verify |
| --- | --- |
| Initialize 10 available, others 0 | Value domain and sum are valid |
| Initialize component sum differing from initial quantity | Rejected or detected before being used as valid state |
| Reserve a valid quantity | Counters and detail reservations update together properly |
| Reserve exact remaining quantity | Valid boundary succeeds, not rejected by off-by-one comparison |
| Reserve exceeding remaining quantity | Budget unchanged and no reservation created |
| Reserve 0, negative, or type-overflow quantity | Blocked per contract; do not rely on sum formula alone to catch all errors |
| Two requests competing for final stock | Total reservations do not exceed budget |
| Detail insert fails after counter update | All related changes roll back |
| Confirm or cancel retried | Does not consume or return the same quantity twice |
| Cancel racing with confirm | Only one valid outcome wins; quantities match details |
| Substitute tenant/SKU with unauthorized object | Other sources untouched; no out-of-scope data leaked |
| External effect occurred but response lost | Reserved amount is not arbitrarily released |
| Import, migration, or ops tool writing data | Same specification enforced or explicit transition workflow applied |
| Every request blocked to preserve numbers | Missing functionality caught via valid-operation and liveness tests |

### 11.3. Different methods prove different things

**Unit tests** fit constructors, arithmetic transitions, actor conditions, and state machines on controlled data.

**Integration tests** verify constraints, transactions, rollbacks, and contention on a real database. Independent connections/transactions and synchronization points are required; a mock that executes sequentially does not prove concurrent schedules are safe.

**Property-based or operation-sequence tests** can generate varied orders of reserve, cancel, confirm, and retry while checking invariants after each observation step. On failure, shrink the sequence to a minimal counterexample to understand the root cause.

**Model checking or formal proofs** can analyze a model under defined assumptions. Results on a finite model do not by themselves prove every Java implementation, database configuration, or external system matches the model.

Passing some tests does not prove the predicate holds for all states and all schedules. However, any counterexample found is concrete evidence that must be addressed. The test examples in this lesson are learning specifications, not test reports from an actual implementation.

## 12. Invariant specification template and common pitfalls

### 12.1. Template for a new invariant

```text
ID and goal:
  INV-... protects which asset, permission, or decision?

Model and scope:
  Which object, tenant, unit, currency, or quantity unit?
  Which variables, relationships, and evidence belong to the state?

Predicate:
  Natural-language statement and verifiable expression.
  If there is an activation condition, state it explicitly.

Observation boundary:
  After which method, transaction, or protocol step?
  How are the source of truth and lagged projections distinguished?

Initialization and assumptions:
  How is initial data verified?
  Which environment or external system capabilities are assumed?

Transitions that must preserve it:
  Create, update, cancel, confirm, retry, worker, import, and admin.

Enforcement mechanisms:
  Decision points, object-level authorization, transactions,
  constraints, locks/versions, and relevant idempotency.

Counterexamples and testing:
  Which sequences could falsify the predicate?
  How are valid, boundary, contention, and failure cases tested?

Observation and violation handling:
  Which data detects drift?
  Who reconciles/remediates and what evidence must be retained?
```

### 12.2. Misleading statements to avoid

| Statement | Issue to correct |
| --- | --- |
| "Request is validated so invariant is preserved" | Valid request does not prove data relationships, ordering, or concurrency are valid |
| "CHECK constraint protects all rules" | Must consider scope, nulls, multi-row relations, and check timing |
| "Using a transaction is enough" | Must choose synchronization and constraints suited to each invariant |
| "Final state looks clean so workflow was valid" | Steps may have been skipped or unauthorized effects triggered earlier |
| "Fixing it afterward means it was always true" | An observed violation does not disappear from history because compensation ran |
| "Balance/inventory is always non-negative in every product" | Products with overdraft or backorder need different models and limits |
| "Tests pass means every case is proven" | Must state data scope, schedules, model, and assumptions tested |

If business rules change, you may need to update the specification and migrate data under the new policy. That differs from silently dropping a condition when errors occur. Exceptions must also be modeled explicitly rather than becoming unguarded write paths.

A clear invariant definition creates a shared criterion for design, implementation, and testing: **what must hold, over which scope, at which observable states, and through which preserving transitions**. Only when that criterion is backed by corresponding data and evidence can a team evaluate how well a change preserves business safety.
