# Building Oracles from Model States and Invariants

In *model-based testing*, a model describes the states, events, conditions, and transitions that a system is expected to follow. However, generating action sequences from the model is still insufficient to conclude the system works properly. After executing each action, the team needs a way to decide whether the actual outcome conforms to the rules. That mechanism is the **test oracle**.

An oracle can compare actual state against the state predicted by the model, check invariants that must always hold, or verify properties over event sequences across time. A good oracle does not inspect only a `status` field; it checks business conditions that must be preserved, such as non-negative balances, no two reservations assigned to the same seat, or a cancelled order never continuing along the normal delivery flow.

Within `VALIDATION_TESTING_TEST_DESIGN`, building oracles from states and invariants turns business rules into test cases with clear inputs, expected results, and traceability. This lesson covers selecting observable states, defining invariants, constructing independent expectations, checking after each transition, and handling asynchronous scenarios.

## 1. Test Oracles in Model-Based Testing

A **test oracle** is the mechanism or source of truth used to judge whether a test result is correct or incorrect. The oracle answers the question: "Given this initial state and sequence of actions, which outcomes are acceptable according to requirements?"

In model-based testing, there are typically two sides:

- **Reference model:** an abstract representation of required behavior, including states, events, conditions, transitions, and invariant rules.
- **System Under Test (SUT):** the actual software receiving operations and producing responses, states, data, or events.

After an action, the model can predict the next state or properties that must hold. The oracle compares those predictions with what is observed from the SUT.

```mermaid
flowchart TD
    A["Current model state"] --> B["Select valid action"]
    B --> C["Model predicts state and invariants"]
    B --> D["Execute action on SUT"]
    D --> E["Observe response, state, and effects"]
    C --> F["Test oracle"]
    E --> F
    F --> G{"Result matches?"}
    G -- "Yes" --> H["Continue test sequence"]
    G -- "No" --> I["Record discrepancy and evidence"]
```

An oracle can be built from:

- Expected state after each transition.
- Invariants that must hold in every state or at defined checkpoints.
- Guard conditions and rules for allowing or rejecting actions.
- Cross-object relationships such as balances, inventory, or seat counts.
- Event-sequence properties, such as no delivery before payment is confirmed.
- API contracts, acceptance criteria, decision tables, or approved reference outputs.

An oracle can draw from multiple sources. For example, an API confirms order state, a ledger confirms transactions, and an event log confirms outbound events. Document which source is authoritative for each attribute.

## 2. Model State and Observed System State

Models usually maintain a simpler representation than the real system. A model might track only `PENDING`, `CONFIRMED`, or `CANCELLED`, whereas the SUT spans multiple tables, services, queues, and internal processing flags.

Therefore, distinguish:

- **Model state:** the abstract state described by business rules.
- **SUT state:** the actual data and state inside the system.
- **Observed state:** the portion of information tests can read via APIs, UI, events, logs, or permitted data sources.
- **Derived state:** a conclusion computed from multiple observed values, e.g., an account is considered eligible to transact when its status is active and it is not locked.

The oracle must map observed SUT state to the model's abstract state. Comparing every internal field is unnecessary. For instance, the model may care only whether an order is paid; the system may store multiple transaction records, yet the oracle must verify that the order's payment obligation was satisfied exactly once.

### Identifying the Source of Truth

Before writing assertions, identify which component owns the business state. UI may render cached data; read APIs may lag; event logs may show a published message without proving downstream processing succeeded.

| Attribute to Verify | Potentially Suitable Observation Source | Question to Clarify |
|---|---|---|
| Order state | Order API or designated data source | Which state is the authoritative source? |
| Account balance | Ledger or balance service | Which transactions determine balance and as of when? |
| Remaining seats | Reservation service or inventory ledger | Are held seats and confirmed seats tracked separately? |
| Emitted events | Event log or test probe | Does emitting an event imply processing completed? |
| Allowed actions | Business API or UI behavior | Are actions blocked according to state and permissions? |

Do not pick an observation source merely because it is easy to access. If the source does not reflect the business contract, tests may give false verdicts or miss defects.

### State Mapping Instead of Comparing Internal Structure

Suppose a registration model has three states:

- `PENDING_PAYMENT`: awaiting payment.
- `CONFIRMED`: confirmed.
- `CANCELLED`: cancelled.

The SUT may represent this via `registration.status`, `payment.status`, `cancelled_at`, and history records. The oracle can map:

| Model State | Observable Condition in the SUT |
|---|---|
| `PENDING_PAYMENT` | Active registration awaiting payment; no confirmed transaction yet |
| `CONFIRMED` | Registration confirmed with valid payment evidence if rules require it |
| `CANCELLED` | Registration cancelled; no active seat reservation per policy |

Mapping rules must be confirmed against the actual system. If `CONFIRMED` does not require payment, do not include a payment check in the oracle merely because another example has that rule.

## 3. What Is an Invariant?

An **invariant** is a condition that must always hold within the scope and timing specified by the model. Invariants typically do not describe a single action; they constrain which states or outcomes the system is allowed to reach.

Examples:

- Account balance must not be negative if the product forbids overdrafts.
- A seat may be assigned to at most one person per session.
- Available inventory quantity must not be negative.
- Sum of amounts allocated across payment lines must match the recorded obligation total.
- A processed transaction must not create a second financial effect upon receiving the same event again.
- A cancelled order must not have a new delivery order under normal flow.

Invariants can apply to:

- A single object, such as account balance or status.
- A group of objects, such as allocated seats not exceeding capacity.
- Relationships across multiple objects, such as invoice line totals equaling invoice total.
- A sequence of events, such as no `DeliveryConfirmed` before `ShipmentCreated`.
- A time window or eventual condition, such as every valid request processed within a stated deadline.

### State Invariants and Transition Invariants

A **state invariant** must hold whenever an object is in a given state or across the entire state space. For example, `available_seats >= 0`.

A **transition invariant** constrains the relationship between before and after states. For example, each successful seat confirmation decreases available seats by exactly one; if the request is rejected, available seats remain unchanged.

A transition invariant can be written:

\[
S_{after} = f(S_{before}, event)
\]

Here function `f` expresses the allowed change per rules. If an event is invalid, rules may require business state to stay unchanged even if audit logs or operational counters are allowed to update.

### Global Invariants and State-Specific Invariants

Some conditions must always hold regardless of state. For instance, transaction identifiers are unique. Others apply only in certain states. For example, when an order is `SHIPPED`, a tracking number must exist; when an order is `CANCELLED`, no unreleased reservation may remain.

Explicitly document each invariant's scope. If saying "seat count is non-negative," specify whether that means available seats, held seats, or total capacity. If saying "cancelled orders have no waybill," specify whether rules allow retaining an old waybill for audit.

## 4. Writing Invariants Precisely Enough to Test

A good invariant needs:

1. **Subject:** object or group of objects to which the condition applies.
2. **Property:** value or relationship being checked.
3. **Scope:** all states, specific states, or a particular point in time.
4. **Exception conditions:** allowed violations if any.
5. **Observation source:** where data is read for evaluation.
6. **Evaluation timing:** immediately after transition, after convergence, or at sequence end.

Too vague: "Inventory must be accurate." Make it concrete:

```text
Subject: target SKU and warehouse
Scope: after each completed stock-reservation or stock-release transaction
Invariant:
  available_quantity >= 0
  available_quantity + reserved_quantity = sellable_quantity
Exceptions: damaged or quarantined stock excluded from sellable_quantity
Observation source: committed inventory ledger
Timing: after warehouse transaction commits
```

This is an illustrative example. Relationships among `available_quantity`, `reserved_quantity`, and `sellable_quantity` must match the product's data definitions; do not apply the formula if the system includes in-transit stock, inspection-pending stock, or a different calculation.

### Avoiding Vague or Unobservable Invariants

Statements like "data is always consistent," "errors never happen," or "all transactions are safe" cannot be tested directly. Convert them into measurable conditions: no two bookings hold the same slot, ledger totals match transaction totals, or each event ID produces at most one logical effect.

If an invariant holds only after asynchronous processing finishes, define the convergence window and completion signal. Neither check too early and misjudge, nor wait indefinitely.

## 5. Building Oracles from Predicted States

A common approach uses the model as a *finite-state machine*. Each test case sets up an initial state, executes an event, and compares the observed state with the model's predicted state.

Basic flow:

1. Initialize model state and corresponding SUT state.
2. Choose a model-permitted event.
3. Compute the model's next state and allowed effects.
4. Send the event to the SUT.
5. Observe the SUT at an authoritative source.
6. Map SUT state to abstract state.
7. Compare against predictions and verify related invariants.
8. If matched, advance model state to continue the sequence; on mismatch, save the action sequence and evidence.

Example for course registration:

| Step | Prior Model State | Event | Predicted Next State |
|---|---|---|---|
| 1 | `NOT_REGISTERED` | `Register` when seats available and eligible | `PENDING_PAYMENT` |
| 2 | `PENDING_PAYMENT` | Valid `PaymentSucceeded` | `CONFIRMED` |
| 3 | `CONFIRMED` | `CompleteCourse` when criteria met | `COMPLETED` |

After each step, the oracle checks actual state. You can also check the seat-count invariant: upon registration creation, a seat is held once; upon confirmation or cancellation, reservation state obeys defined rules.

### State Comparison May Need Partial Comparison

An abstract model may be unaware of every field in the SUT. The oracle should compare only properties meaningful to the model and contract. For instance, comparing `updated_at` down to the millisecond is unnecessary if timing is not in scope. Conversely, if payment deadlines depend on timestamps, precision and timezone may be mandatory.

Partial comparison does not mean arbitrary omission. Record the list of verified properties and why other fields lie outside the current oracle.

## 6. Building Oracles from Invariants

Invariant-based oracles verify conditions that must hold across one or more transitions. This is especially helpful when computing full detailed state ahead of time is hard, yet what must never occur is well known.

Example for a digital wallet forbidding overdrafts:

- Available balance is non-negative.
- Each transaction code is recorded at most once.
- Debit and credit totals for an internal transfer must balance per ledger rules.
- Rejected transactions do not reduce balance.

After every top-up, transfer, payment, or refund, the oracle checks these conditions. Tests can generate diverse action sequences; invariants remain the shared evaluation baseline.

### Pre-Operation and Post-Operation Invariants

Some invariants must hold before an operation; others can only be evaluated after completion. Example:

| Timing | Condition |
|---|---|
| Before transfer | Source account exists, is active, and has sufficient balance per rules |
| After successful transfer | Source balance decreases by exact amount; target balance increases by exact amount; one transaction recorded |
| After rejected transfer | Both account balances unchanged; no successful transaction recorded |
| After every processing | No negative balances if overdrafts are forbidden; no duplicate transaction IDs |

One test case can verify multiple invariants simultaneously. However, when an invariant fails, log which exact condition was violated so root cause can be diagnosed.

### Cross-Object Relational Invariants

Many rules cannot be checked on a single object. Examples:

- Total confirmed and held seats do not exceed capacity.
- Invoice line totals equal invoice total after discounts and taxes.
- Total refunded amount does not exceed captured amount minus prior refunds.
- Each booking references exactly one valid user and one valid slot.

The oracle must query or compute over the related dataset. Specify snapshot or read timing to avoid reading transiently inconsistent state mid-transaction.

## 7. Distinguishing Safety Invariants and Liveness Properties

An invariant usually describes what must never happen. In model verification, two properties can be separated:

- **Safety property:** something bad must never happen. E.g., two people never confirmed for the same seat; balance never negative; unpaid order never delivered.
- **Liveness property:** something good must eventually happen when prerequisites hold. E.g., a valid request is eventually processed; a retried message finishes or reaches a terminal error state within a stated bound.

These two property types require different oracles. Safety can usually be checked after every step or across every observed state. Liveness needs a time bound or termination condition to determine when to declare failure.

Example:

```text
Safety:
  No two CONFIRMED bookings occupy the same seat_id within the same session.

Liveness:
  Every accepted valid booking must reach CONFIRMED or a final error state
  within the published processing SLA.
```

Checking only safety allows a system to avoid duplicate bookings by leaving valid requests hanging forever. Checking only liveness allows fast processing while double-booking two users into one seat. Both are needed when business rules require them.

## 8. Complete Example: Capacity-Bounded Seat Reservation

Suppose a class session has maximum capacity \(C\) seats. Learners can request a seat hold, confirm after payment, or cancel. Assumed rules:

- Only eligible accounts may hold seats.
- Available seats must not be negative.
- A learner has at most one active booking for the same session.
- Sum of held and confirmed bookings does not exceed capacity.
- Cancelling a booking releases exactly one seat.
- Resending the same request with the same idempotency key does not create a second booking.

These rules are hypothetical for illustration. Real systems may have waitlists, hold expirations, session caps, or payment-pending states; add those conditions to the model when in scope.

### States and Events

Booking states:

- `NONE`: no booking yet.
- `HELD`: seat held, awaiting confirmation.
- `CONFIRMED`: confirmed.
- `CANCELLED`: cancelled.

Events:

- `Reserve`: request seat hold.
- `Confirm`: confirm booking.
- `Cancel`: cancel booking.
- `Expire`: hold expires if policy defines expiration.

### Invariants

With capacity `C`, held bookings `H`, and confirmed bookings `F`:

\[
H \geq 0, \qquad F \geq 0, \qquad H + F \leq C
\]

Additionally:

- Each `learner_id` has at most one `HELD` or `CONFIRMED` booking per session.
- A `CANCELLED` booking must not occupy a seat.
- A duplicate request sharing an idempotency key does not increase `H + F`.

### Oracle Across Transitions

| Prior State | Event | Condition | Predicted State | Invariant to Check |
|---|---|---|---|---|
| `NONE` | `Reserve` | Seats available, learner eligible | `HELD` | `H + F` increases by 1 and does not exceed `C` |
| `HELD` | `Confirm` | Valid payment or confirmation criteria | `CONFIRMED` | Total occupied seats unchanged |
| `HELD` | `Cancel` | Booking active | `CANCELLED` | `H` decreases by 1 |
| `CONFIRMED` | `Cancel` | Policy allows cancellation | `CANCELLED` | `F` decreases by 1 |
| `NONE` | `Reserve` | Capacity full | `NONE` or contract rejection state | `H + F` unchanged and does not exceed `C` |
| `CANCELLED` | Duplicate `Reserve` with old idempotency key | Same request already processed | No new booking created | Occupied seats do not increase |

The final state for a rejected request may be no booking created or a rejected-request record, depending on the data model. The oracle must verify business invariants rather than assuming storage structure.

### Concrete Test Cases

Suppose session capacity `C = 2`, initially `H = 0`, `F = 0`.

| ID | Action Sequence | State Expectation | Invariant After Sequence |
|---|---|---|---|
| SEAT-01 | Learner A `Reserve` | A is `HELD` | `H=1`, `F=0`, sum equals 1 |
| SEAT-02 | A `Confirm` | A is `CONFIRMED` | `H=0`, `F=1`, sum equals 1 |
| SEAT-03 | Learner B `Reserve` | B is `HELD` | `H=1`, `F=1`, sum equals 2 |
| SEAT-04 | Learner C `Reserve` | Request rejected | `H=1`, `F=1`, sum still equals 2 |
| SEAT-05 | B `Cancel` | B is `CANCELLED` | `H=0`, `F=1`, sum equals 1 |
| SEAT-06 | C resends same request with a new key | May become `HELD` if seat free and eligible | Sum increases by 1, not exceeding 2 |

This example demonstrates that the oracle compares more than individual booking states. It also checks relationships across bookings and overall session capacity.

## 9. Combining Predicted States and Invariants

State oracles and invariant oracles complement each other.

- State oracles catch wrong transitions: the model predicts `CONFIRMED`, while the SUT stays in `HELD` or mistakenly moves to `CANCELLED`.
- Invariant oracles catch cumulative or interaction bugs: each booking has a valid state individually, yet total seats exceed capacity.
- Event-sequence oracles catch ordering bugs: final state looks valid, yet `DeliveryConfirmed` occurred before `ShipmentCreated`.

One test case can apply all three. Avoid relying only on final state because intermediate bugs are often masked as the system keeps processing.

### Checking After Each Step and at Sequence End

Per-step checks identify the exact transition that violated an invariant. End-of-sequence checks confirm cumulative conditions or global relationships.

For example, in a top-up, transfer, refund sequence:

1. After each transaction, check balance is non-negative.
2. After each transfer, check net balance change per ledger rules.
3. After resending the same event, check logical transaction count does not rise.
4. At sequence end, reconcile total deposits, spends, refunds, and balance.

If only the final step is checked, a temporary defect might be offset by a subsequent transaction and vanish from view. Hence, check critical invariants at every relevant transition point.

## 10. Avoiding Self-Validating Oracles

A major risk in model-based testing is sharing the same flawed logic in both model and oracle. Then the SUT can share the model's bug and tests still pass.

For example, if both model and test code use `fee = weight * rate` while actual requirements mandate rounding per line item before summing, both sides produce the same wrong answer. Comparing the SUT to the model does not guarantee the model is right.

To reduce this risk:

- Build models from approved requirements or rules, never copying implementation logic verbatim.
- Use independent oracle sources for critical calculations, such as business-approved golden tables.
- Verify calculation examples manually or via an independent implementation.
- Pair predicted states with general invariants.
- Review the model with domain experts and other testers.
- Version rules and reference data to know which oracle was used.

Models do not need to be written in a different language or library than the SUT, but avoid reusing the very code logic at risk of bugs. Independence of rule sources and calculation methods matters more than using a different programming language.

### Golden-Example Oracles

For complex rules, prepare an approved set of input/output examples. The model uses general rules while selected test cases cross-check against the independent golden table. This detects misunderstandings in model logic.

### Relational Oracles

When a single exact output is hard to predict, verify relationships across multiple runs. Examples:

- Increasing order quantity does not reduce pre-tax total if unit price is fixed and no discount tiers exist.
- Resending an identical idempotent request creates no extra effect.
- Cancelling a held booking frees exactly one seat.

These are relational oracles (*metamorphic oracles* or relational properties) when absolute outputs are hard to specify for every input. Relationships must come from business rules; do not apply monotonicity if discounts, caps, or rounding rules can falsify it.

## 11. Oracles for Asynchronous Events

In event-driven systems, the model can predict eventual state while the SUT needs time to process. The oracle must distinguish:

1. Event has been sent.
2. Event has been accepted.
3. Event has been validated and processed.
4. Primary state has been updated.
5. Dependent systems have converged.

A `202 Accepted` response usually confirms only that the request was accepted per contract; it does not prove the final transition finished. The oracle must wait on an observable condition with a defined timeout.

### Using Conditional Waits

Instead of a fixed `sleep` before reading state, poll on a bounded condition. For example, wait up to 5 seconds for `booking.status = CONFIRMED`, saving final state, event ID, and logs on timeout.

The 5-second limit is only an example. Actual values must reflect agreed SLAs or test criteria. If intermediate states like `PROCESSING` exist, the oracle may permit them during the wait window while still enforcing a bound before concluding.

### Invariants During Convergence

Some invariants must hold immediately, e.g., never assigning one seat to two bookings. Other properties may hold only after services synchronize, e.g., a reporting replica updating total bookings.

Classify them:

- **Immediate invariant:** must hold after transaction or at commit point.
- **Eventual invariant:** must hold within a published window.
- **Liveness property:** system must eventually reach success or a terminal error state.

Do not defer checking a safety invariant simply because the system is asynchronous. If double-booking is forbidden, verify it on the authoritative source right after commit rather than waiting for summary reports to refresh.

## 12. Checking Invariants Under Duplicate Events and Partial Failures

Events can be delivered multiple times, processed partway, or retried after a component fails. Oracles must verify that invariants survive such conditions.

For example, with a payment transaction:

- The same event ID creates only one logical transaction.
- Captured amount does not increase on message redelivery.
- Order does not oscillate between `PAID` and `PENDING_PAYMENT` due to stale events.
- If payment updates succeed while notification sending fails, retrying notification does not charge again.
- If a transaction fails midway, the system rolls back or compensates per policy without leaving hybrid states.

Tests should inject failures at risky points: pre-commit, post-commit before event emission, post-emission before ACK, or during external calls. For each point, define observable state and invariants that must hold.

### No-Duplicate-Effect Invariant

An idempotency rule can be expressed as:

```text
For the same aggregate_id and idempotency_key:
  committed business effects <= 1
  reprocessing result creates no additional logical transaction
```

If the same key arrives with a different payload, the contract may require conflict rejection. That is a separate test condition; do not treat every key reuse as a valid retry.

## 13. Generating Action Sequences from the Model

When a model has many states and events, action sequences can be generated to explore paths. Each step must be checked by the oracle before proceeding.

Typical workflow:

1. Create the model and initial state.
2. Select a valid action from current state.
3. Compute predicted state and relevant invariants.
4. Execute the action on the SUT.
5. Observe and evaluate the result.
6. If passed, update the model and continue.
7. If failed, save the shortest reproducible failing sequence.

Action generation can be random or coverage-driven. Either way, data must be controlled and every step must carry IDs for reproduction.

### Selecting Actions by Coverage

- State coverage: prefer actions moving the model to unvisited states.
- Transition coverage: prefer unexecuted transitions.
- Transition-pair coverage: pick untested consecutive transition pairs.
- Risk-based coverage: prioritize transitions involving money, permissions, data, or resources.

Generating all possible sequences is unnecessary. Sequences explode with loops or many events. Bound length, loop iterations, and select appropriate coverage criteria.

### Keeping Model State Synchronized with the SUT

If an action is rejected or handled asynchronously by the SUT, do not update the model as though the transition succeeded. Synchronize the model only after the oracle confirms the outcome per contract.

When SUT state cannot map back to the model, halt the sequence or enter discrepancy handling. Do not pick an approximate state to keep going, as doing so hides the initial defect and invalidates subsequent results.

## 14. Designing Expected Results from States and Invariants

Expected results should include the expectation layers needed for the test goal:

- **State:** predicted abstract state after the action.
- **Response:** result code, message, or payload per contract.
- **Data:** created or updated business attributes.
- **Invariants:** conditions that must remain true after the transition.
- **Side effects:** events, notifications, transactions, or resource changes.
- **Timing:** processing deadlines, validity timestamps, or convergence conditions.

Example for funds transfer:

```text
Preconditions:
  Account A has balance 1,000,000 VND.
  Account B has balance 200,000 VND.
  Both accounts are active.

Action:
  Transfer 300,000 VND from A to B.

Expected state / data:
  A has balance 700,000 VND.
  B has balance 500,000 VND.
  Transaction is in recorded state.

Invariants:
  Sum of A and B balances unchanged if there are no fees.
  No duplicate logical transactions.
  No negative balances.
```

If fees, taxes, or intermediary accounts exist, adjust the total-balance invariant to reflect accounting rules. Do not enforce "constant sum" when a fee is booked into a separate account.

### Expected Results for Rejected Actions

When an action is invalid, expected outcomes may include:

- Rejection response per contract.
- Business state unchanged.
- Invariants continue to hold.
- No forbidden side effects.
- Rejection audit or log if required.

Avoid writing "nothing changes" if audit logs or retry counters are allowed to update. Explicitly name which business attributes stay invariant and which operational traces may be recorded.

## 15. Managing Oracles, Data, and Independence

Oracles must be stable, explainable, and reproducible. Useful practices:

- Version models alongside business-rule versions.
- Link invariant IDs to source requirements.
- Store input data, initial states, and action sequences.
- Document observation sources and read timestamps.
- Use fixtures or controllable clocks for time-dependent states.
- Avoid using sensitive production data unnecessarily.
- Separate oracle logic from implementation code prone to the same defects.
- Record all assumptions and approved exceptions.

If an oracle relies on a golden results table, that table needs a source and approver. If it relies on a computational model, test the model itself and compare against independent reference examples.

### Handling Discrepancies Between Model and SUT

When the oracle detects a discrepancy, do not immediately blame the SUT. Possibilities include:

1. SUT violates requirements.
2. Model misinterprets requirements.
3. Precondition data is incorrect.
4. Observation point is not authoritative or has not converged yet.
5. Environment or external dependency returned unexpected results.
6. Oracle has a mapping or calculation defect.

Preserve evidence, verify initial state, check source requirements, and verify the oracle independently. If the model is wrong, update it per an approved decision and rerun affected tests; never tweak expected results merely to make a test pass.

## 16. Common Mistakes

- **Comparing only status fields:** misses invariants on money, resources, or cross-object relationships.
- **Overly generic invariant definitions:** cannot be turned into testable checks.
- **Unscoped invariants:** evaluated before commit or on stale replicas.
- **Model and oracle sharing the same defect:** tests pass even though the model is wrong.
- **Comparing entire internal structures:** tests break on implementation refactors that do not alter behavior.
- **Skipping per-transition checks:** intermediate defects are masked by later actions.
- **Confusing safety with liveness:** verifies nothing bad happens without ensuring the system progresses to required outcomes.
- **Unbounded asynchronous waits:** tests hang or miss SLA breaches.
- **Evaluating invariants on inconsistent reads:** false failures from reading mid-transaction.
- **Ignoring duplicate events and partial failures:** permits duplicate effects or hybrid states.
- **Not logging action sequences:** model-based failures become hard to reproduce.
- **Editing the oracle when tests fail:** masks discrepancies instead of investigating root cause.

## 17. Process for Building Oracles from States and Invariants

1. **Identify objectives and source requirements.** Clarify behaviors or risks to verify.
2. **Build the state model.** List states, events, guards, and permitted transitions.
3. **Define observable states.** Pick authoritative sources and map SUT data to model states.
4. **List invariants.** Record safety conditions, data relationships, and relevant liveness properties.
5. **Clarify scope and timing.** Define whether invariants hold immediately after commit or after convergence; set timeouts if asynchronous.
6. **Construct expected results.** Combine predicted states, responses, data, side effects, and invariants.
7. **Check oracle independence.** Compare the model against requirements, golden examples, or independent calculations.
8. **Create test cases and action sequences.** Set up initial state, trigger events, and verify after each step.
9. **Add negative and failure cases.** Test false guards, duplicate events, retries, partial failures, and invalid states.
10. **Save evidence.** Record object IDs, event/correlation IDs, before/after states, data, and observation sources.
11. **Evaluate discrepancies.** Distinguish SUT bugs, model bugs, data issues, oracle bugs, and environment failures.
12. **Maintain traceability.** Update models, invariants, and tests when rules or contracts change.

### Invariant Specification Template

| Field | Content to Record |
|---|---|
| Invariant ID | Stable invariant identifier |
| Source requirement | Rule or acceptance criterion |
| Subject / scope | Object, group of objects, or event sequence |
| Condition | Testable expression |
| Type | State, transition, safety, or liveness |
| Exceptions | Permitted conditions or applicability limits |
| Observation source | API, ledger, event log, or authoritative source |
| Timing | Before, after commit, after convergence, or sequence end |
| Test cases | IDs verifying the invariant |
| Evidence | Data and outcomes to retain |

### Transition Oracle Template

| Field | Content to Record |
|---|---|
| Prior model state | Abstract state before action |
| Prior SUT observation | Actual values confirming preconditions |
| Event / command | Action and payload |
| Guard | Condition permitting transition |
| Next model state | Predicted state |
| Expected response | Response per contract |
| Invariants | List of invariants that must hold |
| Side effects | Events, data, and resource changes |
| Observation deadline | Time limit for state appearance |
| Evidence | Snapshots, IDs, logs, and assertion results |

## 18. Self-Review Before Accepting an Oracle

Before using an oracle to judge the SUT, confirm:

- The model is built from confirmed requirements or rules.
- Model states map clearly to observable states.
- Sources of truth are identified per attribute.
- Invariants have concrete scopes, conditions, and evaluation timing.
- Cross-object relationships are checked when needed.
- Safety and liveness are distinguished.
- Expected results include appropriate states, data, responses, and side effects.
- The oracle has independent sources or golden examples to avoid validating a flawed model.
- Asynchronous handling has clear convergence conditions and timeouts.
- Tests verify critical invariants after each relevant transition.
- Action sequences, data, and evidence suffice to reproduce failures.
- Discrepancies are investigated rather than altering expectations to make tests pass.

State-based oracles show where the system sits after an action; invariants show which conditions must never be violated throughout the process. Combining both with event-sequence oracles and liveness properties enables model-based testing to evaluate individual transitions as well as end-to-end journey consistency. When models, observation sources, and invariants are clearly defined, test cases uncover deeper bugs and provide reliable, traceable evidence.
