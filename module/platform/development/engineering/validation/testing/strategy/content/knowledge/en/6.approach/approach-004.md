# Testing Based on State, Rule, or Business Flow Models

When software has many states, branching conditions, and coordination steps across components, a flat list of standalone test cases easily misses critical behaviors. A team might test individual screens or APIs yet overlook an invalid state transition, an unexamined condition combination, or a faulty branch in a business workflow.

Model-based testing represents the behavior to verify using an analyzable structure. A model can describe states and events, decision rules, or the sequence of activities in a workflow. From the model, the team derives test scenarios, data, expected results, and coverage criteria. This approach is especially useful for flows with extensive branching, complex conditional logic, asynchronous systems, and features requiring consistent rule adherence.

## 1. What Is Model-Based Testing?

**Model-based testing** is a way of designing and executing tests based on an abstract representation of the behavior, rules, or flows a system must follow. The model retains characteristics relevant to testing objectives while omitting unnecessary details.

A test model can describe:

- States an object or workflow can pass through.
- Events or actions that cause state changes.
- Conditions required for an action to be permitted.
- Rules determining outcomes from a set of input conditions.
- Task sequences, branches, loops, and exception-handling steps.
- Invariants or properties that must always hold true throughout the process.

A model does not have to be a complex diagram or auto-generated. It can be a state transition table, decision table, flowchart, statechart, sequence diagram, data model, or a structured rule set.

What matters is that the model is clear enough for the team to determine **inputs, permitted behaviors, expected outcomes, and how to evaluate coverage**. Models must be verified with domain experts and technical owners before serving as a basis for testing.

### 1.1. Models and Model-Based Testing

A model describes expected behavior or properties to preserve. Model-based testing uses that description to:

1. Identify scenarios to verify.
2. Generate or design sequences of events, data, and conditions.
3. Determine expected results at each step.
4. Measure model coverage.
5. Compare actual system behavior against the model.

Models can be used manually to design test cases, or consumed by tools to generate test sequences and check outcomes. Automation is not a prerequisite for applying this approach.

An important caveat: a model itself can be wrong or incomplete. If a model is constructed from the software's own buggy behavior and then reused as the oracle, testing may validate an existing defect. Therefore, authoritative requirement sources, business rules, contracts, or authorized owners must confirm the model.

## 2. Three Commonly Used Representations

| Approach | Focuses On | Primary Question | Suitable Examples |
|---|---|---|---|
| State-model-based | States, events, and state transitions | What state is the object in, and which events are allowed next? | Orders, payments, accounts, login sessions |
| Rule-model-based | Conditions, condition combinations, and actions/outcomes | Given these conditions, what must the system decide? | Pricing, discounts, authorization, fee calculation |
| Business-flow-model-based | Activity sequence, branches, loops, and handoffs | What steps does the process traverse and how are exceptions handled? | Checkout, refunds, approvals, service registration |

The three representations can be combined in one problem. An ordering process can be modeled as a business flow; each order has its own state machine; rules determining shipping fees or refund eligibility are represented via decision tables.

## 3. State-Model-Based Testing

### 3.1. Components of a State Model

A state model describes how an object changes over time when receiving events or actions. Common elements include:

- **State:** the object's current condition, e.g., PENDING_PAYMENT or SHIPPED.
- **Event:** an occurrence that can trigger a change, e.g., PaymentSucceeded or CancelRequested.
- **Transition:** change from one state to another when event and conditions align.
- **Guard condition:** a condition that must be true for a transition to occur.
- **Action:** side effects triggered during transition, e.g., recording payment timestamp or emitting an event.
- **Initial and terminal states:** starting point and completion states of the modeled lifecycle.
- **Invariant:** a property that must always hold, regardless of the object's current state.

For example, an order in PENDING_PAYMENT may transition to CONFIRMED only upon receiving a valid payment outcome. If payment fails, the order may transition to PAYMENT_FAILED; if it expires, the workflow may cancel the order per policy.

### 3.2. Order Lifecycle Model Example

Suppose an e-commerce system has a simplified order lifecycle:

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_PAYMENT: Submit / valid order
    DRAFT --> REJECTED: Submit / invalid data
    PENDING_PAYMENT --> CONFIRMED: PaymentSucceeded
    PENDING_PAYMENT --> PAYMENT_FAILED: PaymentFailed
    PENDING_PAYMENT --> CANCELLED: Timeout or CancelAccepted
    PAYMENT_FAILED --> PENDING_PAYMENT: RetryAllowed
    PAYMENT_FAILED --> CANCELLED: RetryExpired
    CONFIRMED --> FULFILLING: StartFulfillment
    FULFILLING --> SHIPPED: ShipmentCreated
    SHIPPED --> COMPLETED: DeliveryConfirmed
    CONFIRMED --> CANCELLED: CancelAllowed
    COMPLETED --> [*]
    CANCELLED --> [*]
    REJECTED --> [*]
~~~

The diagram is an illustrative model. A real product needs to specify exact conditions, deadlines, permissions, and policies for each transition. For instance, cancelling an order after payment confirmation may require a separate refund workflow.

Do not merge all states of an order and payment into a single state variable if the two entities have independent lifecycles. Order and Payment can be modeled as two state machines linked through events. This helps uncover situations such as a confirmed order whose transaction has not been reconciled.

### 3.3. State Transition Table

A state transition table helps verify a model in greater detail than a diagram:

| Current State | Event | Condition | Next State | Action or Outcome |
|---|---|---|---|---|
| DRAFT | Submit | Valid data, inventory reserved | PENDING_PAYMENT | Create payment request |
| DRAFT | Submit | Missing required data | REJECTED | Return validation error |
| PENDING_PAYMENT | PaymentSucceeded | Valid signature and transaction ID | CONFIRMED | Record transaction and confirm order |
| PENDING_PAYMENT | PaymentFailed | Valid failure response | PAYMENT_FAILED | Store failure reason |
| PENDING_PAYMENT | Timeout | Waiting period exceeded | CANCELLED | Release reservation per policy |
| PAYMENT_FAILED | Retry | Within deadline and retries allowed | PENDING_PAYMENT | Create linked new attempt |
| CONFIRMED | StartFulfillment | Order eligible for processing | FULFILLING | Send fulfillment preparation request |
| FULFILLING | ShipmentCreated | Valid tracking number exists | SHIPPED | Store shipping details |
| SHIPPED | DeliveryConfirmed | Delivery confirmation present | COMPLETED | Close order lifecycle |

This table is a source for designing test cases. Each row can become one or more scenarios depending on data, permissions, boundary conditions, and possible errors.

### 3.4. What to Verify

**State coverage:** every important state is reached at least once. This helps spot unreachable or untested states.

**Transition coverage:** every valid transition in the model is executed at least once. This is usually a more useful target than state coverage alone because faults may reside in transition actions or conditions.

**Transition-pair coverage:** verify consecutive valid transition pairs. For example, PENDING_PAYMENT → PAYMENT_FAILED → PENDING_PAYMENT to verify retrying after failure.

**Path coverage:** verify longer transition sequences. Path counts can grow rapidly when models contain loops, so paths are usually chosen by risk or bounded length.

**Invalid transitions:** try sending an event disallowed in the current state, such as requesting shipment when the order is not yet confirmed. The system must reject or handle per policy without corrupting state.

**Guard conditions:** test both true and false guards, especially around time, permission, quantity, and monetary boundaries.

**Invariants:** verify properties that must hold in all states, e.g., an order cannot be both CANCELLED and COMPLETED; a transaction cannot be recorded as successful twice.

Not every system needs full path coverage. Choose criteria based on risk level, number of states, complexity, and execution cost.

### 3.5. Designing Test Sequences

A state-based test case typically needs to:

1. Initialize the object in a known starting state.
2. Send one or more events in a defined sequence.
3. Configure guard conditions and related data.
4. Observe the new state after each event.
5. Check side actions, persisted data, and emitted events.
6. Verify that invalid transitions do not cause unintended data modifications.

Example:

| Step | Action | Expected Result |
|---|---|---|
| 1 | Create order with valid data | Order is in DRAFT |
| 2 | Submit payment request | Order transitions to PENDING_PAYMENT |
| 3 | Receive payment failed callback | Order transitions to PAYMENT_FAILED |
| 4 | Retry within allowed window | Order returns to PENDING_PAYMENT, new attempt is linked |
| 5 | Receive valid success callback | Order transitions to CONFIRMED, transaction recorded only once |
| 6 | Resend the same success callback | No duplicate transaction or notification created |

## 4. Rule-Model-Based Testing

### 4.1. When to Use It?

Rule models fit when outcomes depend on multiple interacting conditions. If written as prose test cases individually, teams easily miss combinations or duplicate similar cases.

For example, rules may depend on:

- Customer type and account status.
- Order value and product category.
- Delivery region and shipping method.
- Timing, limits, and campaign status.
- User role and operation permissions.

### 4.2. Decision Tables

A decision table lists conditions and corresponding actions for combinations. Each rule column represents a meaningful condition combination.

For example, a discount code applies only when the code is valid, the order meets the minimum amount, and the customer belongs to an eligible group:

| Condition / Rule | R1 | R2 | R3 | R4 |
|---|---:|---:|---:|---:|
| Code valid? | Yes | No | Yes | Yes |
| Order meets minimum value? | Yes | Yes | No | Yes |
| Customer in eligible group? | Yes | Yes | Yes | No |
| Apply discount? | Yes | No | No | No |
| Rejection reason | — | Expired | Below minimum amount | Not eligible |

Test cases can be created from the table for each rule. With many conditions, combinations can grow exponentially. Teams should use risk analysis, equivalence partitioning, pairwise, or suitable combinatorial reduction techniques while keeping mandatory business combinations.

### 4.3. Rule Testing Techniques

- **Rule coverage:** every important rule column or decision branch is verified.
- **Condition coverage:** each condition is tested with true and false values.
- **Condition combination coverage:** test combinations capable of changing the outcome.
- **Boundary values:** test just below, exactly at, and just above thresholds, e.g., minimum order of 500,000 VND.
- **Equivalence partitioning:** choose representatives for data groups handled identically.
- **MC/DC:** for critical logic, verify that each condition can independently affect the decision outcome when required by standards or risk level.

For instance, if the minimum threshold is 500,000 VND, specify exact handling for 499,999, 500,000, and 500,001 VND, as well as currency units and rounding rules prior to comparison.

### 4.4. Rules Must Have Authoritative Confirmation

Do not infer rules from a few observed outputs. Confirm formulas, precedence orders, exceptions, and data sources with the business owner. For example, when an order has multiple discount codes, policy may dictate applying only the most beneficial one, the first entered, or disallowing stacking. Each policy yields different outcomes.

If rules change over time or by segment, the model must record versions and effective dates so test cases do not mistakenly use outdated policies.

## 5. Business-Flow-Model-Based Testing

### 5.1. What Is a Flow Model?

A business flow model represents the sequence of activities, decision points, parallel branches, loops, and exception-handling paths. It helps the team see the complete journey and handoffs across users, services, or departments.

A flow typically contains:

- Start point and triggering conditions.
- Activities performed by users or systems.
- Decision points based on data or rules.
- Success and failure branches.
- Loops, retries, or waiting for responses.
- Parallel activities and synchronization points.
- Compensation steps, rollbacks, or manual handling.
- End points and business outcomes.

### 5.2. Ordering Flow Example

~~~mermaid
flowchart TD
    A["Customer confirms cart"] --> B["Check pricing and inventory"]
    B --> C{"Order valid?"}
    C -->|No| D["Show error and prompt edit"]
    D --> A
    C -->|Yes| E["Create pending-payment order"]
    E --> F["Send payment request"]
    F --> G{"Payment succeeded?"}
    G -->|Yes| H["Confirm order"]
    G -->|Failed| I["Display error or allow retry"]
    I --> J{"Retry still allowed?"}
    J -->|Yes| F
    J -->|No| K["Cancel order and release reservation"]
    H --> L["Prepare and ship order"]
    L --> M["Confirm delivery"]
    M --> N["Complete"]
~~~

This diagram shows the branches to verify: invalid order, payment failure, retries, expiration, releasing reservations, and delivery. The team also needs to determine what happens if payment succeeds yet the system receives no response, or if the order was cancelled before the callback arrives.

### 5.3. Flow Coverage Criteria

- **Activity coverage:** every key activity is executed at least once.
- **Branch coverage:** every important decision branch is traversed.
- **Path coverage:** sequences of activities chosen by risk and reasonable length.
- **Exception coverage:** timeout, service failure, rejection, retry, and compensation flows are tested.
- **Handoff coverage:** data and state are verified at transitions between roles or services.
- **Loop coverage:** exit conditions, iteration limits, and behavior during repeated retries are checked.

A workflow with many branches and loops can have an enormous number of paths. There is no need to enumerate every path if cost is unreasonable. Select important paths by risk, add interacting branch pairs, and test high-consequence failure scenarios.

## 6. Combining State, Rule, and Flow Models

In real products, the three models complement one another:

- Flow models show which steps users or services pass through.
- State models define which states an object can occupy and how transitions occur.
- Rule models determine which branch or action is chosen in a situation.

For example, the ordering flow invokes discount validation rules; if valid, it creates an order in PENDING_PAYMENT; upon receiving a payment event, the state machine moves the order to CONFIRMED or PAYMENT_FAILED. A good test suite verifies decisions, states, and cross-workflow side effects alike.

~~~mermaid
flowchart LR
    A["Business flow<br/>Steps and handoffs"] --> B["Decision rules<br/>Conditions and actions"]
    B --> C["State model<br/>States and transitions"]
    C --> D["Test cases, data, and oracle"]
    D --> E["Results and coverage"]
~~~

Do not create three disconnected models and allow them to contradict each other. Use consistent terminology, identifiers, rules, and versions. When a rule changes, identify affected state transitions and flow branches.

## 7. Process for Applying Model-Based Testing

### Step 1: Select Target and Risks

Pick a feature, entity, or workflow whose behavior is sufficiently complex or carries notable risk. Define quality goals, scope, and consequences of faulty behavior.

### Step 2: Gather Basis and Confirm Authority

Collect requirements, acceptance criteria, business rules, contracts, and reference data. Identify who explains and who approves the model. Document unconfirmed assumptions.

### Step 3: Choose Model Type

- Choose a state machine when behavior depends on current state and events.
- Choose a decision table when outcomes depend on combinations of conditions.
- Choose a flowchart when checking activity sequence, branches, loops, and handoffs.
- Combine types when the problem spans multiple dimensions.

### Step 4: Build and Review the Model

List states, events, conditions, actions, rules, branches, and endpoints. Check for unreachable states, transitions lacking clear conditions, missing branches, or loops lacking exit conditions. Have domain and technical stakeholders confirm it.

### Step 5: Define Oracles and Coverage Criteria

For each state, transition, rule, or branch, define expected outcomes and observable evidence. Select coverage criteria suited to risk: state, transition, rule, condition, branch, or path coverage.

### Step 6: Design Data and Test Sequences

Prepare data to reach desired states or conditions. For long flows, create fixtures or helper APIs to bring the system to a controlled initial state. Do not skip testing real event sequences if ordering and latency are part of the risk.

### Step 7: Execute and Compare

Run test cases; observe states, data, events, logs, and side effects. Compare against agreed oracles. When failures occur, log the event sequence, data, environment, and before/after states for reproduction.

### Step 8: Update the Model

When requirements or policies change, update the model, test cases, data, and coverage criteria. When unmodeled behavior is encountered, clarify whether it is a new requirement, valid exception, or system defect.

## 8. Integrated Example: Testing Payment and Refund

A payment system must coordinate multiple states, rules, and flows. The model can be divided as follows:

| Model | Content to Represent | Representative Test Scenarios |
|---|---|---|
| Payment state | INITIATED, AUTHORIZED, CAPTURED, FAILED, VOIDED, REFUND_PENDING, REFUNDED | Do not capture twice; do not refund before transaction is eligible |
| Refund rules | Deadlines, transaction type, refundable balance, requester permissions | Just before, at, and after deadline; partial refund; exceeding refundable balance |
| Business flow | Create transaction, authenticate, capture, reconcile, request refund, receive callback, and update order | Timeout, duplicate callback, provider rejection, mid-step system outage |

Invariants to consider:

- Total successfully refunded amount never exceeds the captured amount, per applicable policy.
- A duplicate request or callback creates no duplicate financial impact.
- REFUNDED status is recorded only when contractual confirmation evidence exists.
- Every significant state change carries a transaction trail and timestamp.
- When a workflow fails mid-way, state must permit reconciliation or continuation without creating erroneous transactions.

These invariants must be confirmed with business and integration owners. They can serve as oracles across unit, API, integration, and end-to-end test cases.

## 9. Choosing the Level of Automation

Models can support automation at several levels:

- **Manual design from models:** suited when models are small, change rarely, or require specialist assessment of each scenario.
- **Test case generation from models:** tools generate transition sequences, condition combinations, or paths per coverage criteria.
- **Data generation and system driving:** tools generate data, invoke APIs, or trigger events to bring the system to target states.
- **Automated outcome checking:** assertions compare states, events, data, and invariants against oracles.
- **Model-and-system checking:** use the same model to generate event sequences and compare system responses against model-permitted behaviors.

When automating, attend to reproducibility, runtime, environment stability, and failure diagnostics. Auto-generated test cases that are hard to understand or reproduce can reduce a suite's value.

Do not use the same business implementation function as both production code and test oracle without independent verification. If both share a bug, comparisons will fail to spot the discrepancy. For critical logic, maintain reference examples, independent formulas, or expert confirmation.

## 10. Common Pitfalls

- **Overly detailed models:** describing every technical operation makes models hard to read and maintain. Retain only details needed for testing goals.
- **Overly simplistic models:** omitting error states, guard conditions, timing, or access permissions leaves tests lacking value.
- **Confusing state with event:** PAID is a state; PaymentSucceeded is an event that can cause a state change. Clear distinction enables accurate test case design.
- **Checking only final state:** a workflow may end in the right state while emitting duplicate events or faulty intermediate states. Check key steps and side effects.
- **Testing only valid transitions:** also verify disallowed events, invalid permissions, and wrong event orders.
- **Not testing guards on both sides:** testing true conditions while ignoring false or near-threshold conditions misses decision bugs.
- **Ignoring loops and timeouts:** infinite retries, duplicate callbacks, or unbounded waits can cause severe failures.
- **Trusting the model without verification:** a flawed model generates flawed expected results. Require confirmation from authoritative owners and requirement sources.
- **Chasing absolute path coverage:** paths can grow unboundedly with loops. Choose targets based on risk and measurable criteria.
- **Failing to update models:** stale models cause test cases to verify expired behavior. Tie model updates to change management.

## 11. Checklist Before Using Models

- [ ] Objectives, target, and testing boundaries are clear.
- [ ] The model rests on requirements or rules with defined sources and versions.
- [ ] States, events, guards, actions, and endpoints are clearly defined when using state machines.
- [ ] Conditions and outcomes in decision tables are unambiguous.
- [ ] Flows include error branches, loops, timeouts, and compensation steps suited to risk.
- [ ] Unreachable states or branches have been examined.
- [ ] Expected result confirmation sources and approving owners exist.
- [ ] Coverage criteria align with risk and are measurable.
- [ ] Data and environments allow reproducing test sequences.
- [ ] Invariants, side effects, and duplicate events are checked where appropriate.
- [ ] Models, test cases, and oracles are updated when requirements change.

## 12. Relationship Between Models and Test Evidence

The workflow can be summarized as follows:

~~~mermaid
flowchart TD
    A["Confirmed requirements, risks, and rules"]
    B["Select model<br/>State, rule, or flow"]
    C["Review model and confirmation sources"]
    D["Choose coverage criteria"]
    E["Design test sequences and data"]
    F["Execute against system"]
    G["Compare results with oracle"]
    H{"Passed with sufficient evidence?"}
    I["Log defect or model gap"]
    J["Update model, test cases, and scope"]
    B --> C --> D --> E --> F --> G --> H
    A --> B
    H -->|Yes| J
    H -->|No| I --> J
    J -. "Subsequent change" .-> B
~~~

Model-based testing helps teams convert complex business descriptions into testable, measurable conditions. When a model is accurate, clearly validated, and maintained alongside the product, the team easily spots missed states, faulty rule combinations, and unverified workflow branches. Test results then reflect both local behavior and how parts coordinate across the entire flow.
