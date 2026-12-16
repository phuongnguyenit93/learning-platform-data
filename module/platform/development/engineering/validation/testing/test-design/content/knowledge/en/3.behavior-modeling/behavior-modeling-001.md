# Choosing the Right Model for the Rule or Interaction Under Test

Effective test design begins with understanding **what behavior needs to be verified**. Some requirements focus on input value domains, some depend on multiple conditions, some describe a state lifecycle, and some are only correct when multiple components coordinate in a specific sequence. Each form of behavior requires an appropriate modeling approach so that testers can identify the cases to test and determine expected results.

Within the scope of `VALIDATION_TESTING_TEST_DESIGN`, behavior modeling helps transform requirements and business rules into test cases with clear data, expectations, and traceability links. Commonly used models include equivalence partitioning, boundary value analysis, decision tables, state transition models, business flows, and interaction diagrams. No single model fits every requirement. The choice depends on the shape of the rule, the object to be observed, and the risk if the behavior is wrong.

## 1. Modeling to Clarify the Behavior Under Test

A test model is a structured representation of part of a system's behavior. A model may use tables, diagrams, sets of data classes, or sequences of events. It helps to:

- Clarify conditions, data, states, and interactions related to the requirement.
- Identify branches, boundary cases, valid transitions, and error situations.
- Explain why a test case needs to exist and which rule it verifies.
- Reduce missed cases caused by only reading text-based business descriptions.
- Create a basis for discussion with business owners, developers, and integration stakeholders.

A model always has a defined scope and level of abstraction. An order lifecycle diagram can describe business states without needing to describe every API call. A sequence diagram can describe messages between services without necessarily listing every valid value of a data field. A good model is one that captures enough information to derive and evaluate the test cases within scope.

Before drawing a diagram or building a table, identify four things:

1. **Object under test:** a data field, a business rule, an entity with a lifecycle, or a flow spanning multiple components?
2. **Triggering actor or event:** a user entering data, a command being called, a time expiration, or a service sending an event?
3. **Governing conditions:** input values, condition combinations, current state, access permissions, or interaction order?
4. **Observable outcomes:** response, persisted data, new state, outgoing messages, or effects on resources?

If these questions cannot yet be answered, the requirement must be clarified before building the model. A model cannot compensate for ambiguous business rules.

## 2. Choosing a Model by the Shape of Behavior

The table below serves as a starting point for selecting the primary model. A complex requirement may need multiple supporting models.

| Question to answer | Appropriate model | Test cases that can be derived |
|---|---|---|
| Into which valid and invalid groups are inputs divided? | Equivalence partitioning | Representatives from each partition that is handled differently |
| At which transitions between value domains can errors occur? | Boundary value analysis | Values just below, at, and just above the boundary |
| On which combinations of multiple conditions does the result depend? | Decision table | Each rule or combination of conditions producing a different action |
| On which current state and event does the behavior depend? | State transition model | Valid states, valid transitions, and forbidden transitions |
| Which branches and business paths does the process have? | Flowchart or activity model | Main path, alternative branches, error branches, and merge points |
| In what order do actors or components exchange messages? | Sequence diagram or interaction model | Call order, responses, timeouts, retries, and late-arriving events |

### Inputs and value domains: equivalence partitioning, boundary values

Choose equivalence partitioning (*equivalence partitioning*) when multiple values are expected to be processed by the same rule. Each partition is a group of values with the same handling within the scope under consideration. Choose boundary value analysis (*boundary value analysis*) when defects are likely to cluster at the boundaries between partitions, such as quantity thresholds, string lengths, limits, or effective timestamps.

For example, the product quantity in an order must be an integer from 1 to 20. It can be divided into the valid partition `1..20`, the partition lower than 1, the partition higher than 20, and the invalid-type partition. Then test the boundary values `0`, `1`, `2`, `19`, `20`, `21`. Partitioning helps select representatives for each domain; boundary analysis focuses on points prone to comparison or limit-checking errors.

These two techniques are suitable when the main question is "which values are accepted?". They are not sufficient to describe a decision that simultaneously depends on user permissions, account state, and product conditions. When multiple conditions jointly govern the outcome, add a decision table.

### Condition combinations: decision table

Choose a decision table (*decision table*) when an action depends on multiple combinable conditions. Each rule column represents a combination of conditions and the corresponding outcome. This model is especially useful for discount policies, authorization, approval conditions, shipping fees, and transaction acceptance rules.

A decision table makes visible:

- Which combinations of conditions produce different actions.
- Which conditions do not affect a specific rule (denoted `–`, commonly called *don't care*).
- Which combinations are undocumented or which rules conflict.
- Which cases require confirming precedence when multiple conditions fail simultaneously.

If a requirement only has a single quantity threshold, a decision table may be overly heavy; boundary value analysis is simpler. Conversely, if the outcome depends on multiple independent conditions, a list of a few scattered examples is more likely to miss combinations than a decision table.

### Lifecycle and events: state transition model

Choose a state transition model (*state transition model*) when the same event can produce different outcomes depending on the current state, or when the system must enforce the order of steps in an object's lifecycle. Examples: orders, refund requests, accounts, course enrollments, support tickets, or approval workflows.

The model needs to identify states, triggering events, guard conditions (*guard*), next states, and accompanying actions. From there, both states and transitions can be tested. This model is especially important when there are repeated operations, late events, forbidden transitions, or concurrent processing.

If the main question is "which user or service calls which component first?", a sequence diagram will show this more clearly. A state model describes an object's lifecycle; a sequence diagram describes the exchange among parties in a scenario.

### Business paths: flowchart or activity model

Choose a flowchart or activity model (*activity model*) when you need to describe steps, decision branches, branching conditions, and merge points of a process. This model helps identify end-to-end scenarios such as order creation, information confirmation, payment, failure handling, and sending notifications.

An activity model is suitable for testing the main path, alternative paths, error branches, and points that might be skipped. It does not replace a decision table when exact combinations of conditions need to be listed, nor does it replace a state model when events arriving at various points in the lifecycle need to be tested.

### Interactions between components: sequence diagram

Choose a sequence diagram (*sequence diagram*) when behavior depends on the order of messages among users, UI, APIs, internal services, external systems, or event queues. The model helps identify who initiates an action, who responds, which steps are synchronous, which are asynchronous, and what happens if one party does not respond.

Sequence diagrams are particularly useful for designing tests for timeouts, retries, duplicate messages, out-of-order responses, unavailable dependent services, and partial failures. If only the final result on the UI is checked, ordering defects or side-effect errors between components may go undetected.

## 3. Example: Choosing a Model for a Coupon Application Rule

Suppose an online store has a rule: a discount coupon is only applied when the coupon is active, the current time is within the validity period, the item subtotal meets the minimum threshold, and the cart contains at least one product in an eligible category. When all conditions are true, the system calculates the discount according to the coupon configuration. If any condition is not met, the system rejects applying the coupon and leaves the subtotal unchanged.

This is a rule with multiple combined conditions, so a decision table is the primary model. If the validity period has specific start and end points, boundary value analysis is a supporting model. If the coupon has states such as `ACTIVE`, `EXHAUSTED`, or `EXPIRED`, a state transition model may be needed to test the coupon lifecycle.

### Illustrative decision table

| Condition / Rule | R1 | R2 | R3 | R4 | R5 |
|---|:---:|:---:|:---:|:---:|:---:|
| Coupon is active | Yes | No | Yes | Yes | Yes |
| Current time is within validity period | Yes | – | No | Yes | Yes |
| Subtotal meets minimum threshold | Yes | – | – | No | Yes |
| Cart contains eligible product | Yes | – | – | – | No |
| **Action** | Apply coupon | Reject | Reject | Reject | Reject |

Rules R2 through R5 isolate one failing condition at a time to identify the rejection reason. The `–` symbol indicates that the condition does not need to be evaluated in the rule being described. If the system must display a specific message for each reason, each reason needs its own expected result. If multiple conditions fail at the same time, message precedence must be specified beforehand; it should not be guessed from the table.

### Adding boundary tests for validity period and order value

Suppose the coupon is valid in the interval `[2026-12-01 00:00, 2026-12-31 00:00)` in the specified time zone, and requires a minimum subtotal of 500,000 VND. The following cases can be designed:

| ID | Data or timestamp | Expected result |
|---|---|---|
| COUPON-01 | Exact validity start time; subtotal 500,000 VND; eligible product present | Accept coupon application |
| COUPON-02 | Immediately before validity start time | Reject because validity period has not started |
| COUPON-03 | Exact validity end time | Reject because end time is excluded from the validity interval |
| COUPON-04 | Subtotal 499,999 VND; other conditions valid | Reject because minimum threshold is not met |
| COUPON-05 | Subtotal 500,000 VND; other conditions valid | Accept coupon application |

During execution, fix the time zone and timestamp precision. If the system rounds the subtotal before comparing against the threshold, the rounding rule must be confirmed and tested separately. Boundary values are only meaningful when the designer knows the exact unit and comparison rule.

## 4. Example: Choosing a Model for an Order Lifecycle

An order can go through the states `DRAFT`, `PENDING_PAYMENT`, `PAID`, `PACKING`, `SHIPPED`, `DELIVERED`, `CANCELLED`, and `REFUNDED`. Behavior depends on the current state and events such as payment succeeded, payment failed, payment expired, packing confirmed, delivery completed, or refund approved. Therefore, a state transition model is the primary model.

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_PAYMENT: Confirm order
    PENDING_PAYMENT --> PAID: Payment succeeded
    PENDING_PAYMENT --> CANCELLED: Payment failed or expired
    PAID --> PACKING: Start preparing items
    PACKING --> SHIPPED: Hand over to carrier
    SHIPPED --> DELIVERED: Confirm successful delivery
    PAID --> REFUNDED: Refund approved
    CANCELLED --> [*]
    DELIVERED --> [*]
    REFUNDED --> [*]
```

The diagram is a simplified example. Actual rules may allow cancellation in some states prior to delivery, or require adding a `RETURN_REQUESTED` state. Those transitions must be taken from confirmed business rules.

### Deriving state transition test cases

| ID | Prior state | Event | Expected result |
|---|---|---|---|
| ORDER-01 | `PENDING_PAYMENT` | Receive valid payment success confirmation | Transition to `PAID`; record the corresponding payment transaction |
| ORDER-02 | `PENDING_PAYMENT` | Payment deadline expires | Transition to `CANCELLED`; release reserved inventory according to rules |
| ORDER-03 | `CANCELLED` | Receive a late payment success event | Handle according to late-event policy; do not automatically transition state if that transition is not allowed |
| ORDER-04 | `SHIPPED` | Receive successful delivery confirmation | Transition to `DELIVERED`; store delivery timestamp |
| ORDER-05 | `DELIVERED` | Receive request to revert to `PACKING` | Reject or handle via approved adjustment workflow; do not silently roll back state |
| ORDER-06 | `PAID` | Receive the same payment confirmation message twice | Record only one logical transaction; do not double the amount or order side effects |

When designing test cases, distinguish three levels of coverage:

- **State coverage:** each important state has been reached at least once.
- **Transition coverage:** each valid transition and important invalid transitions have been tested.
- **Transition-sequence coverage:** test consecutive pairs or sequences of events to detect defects that only appear when certain steps occur in a specific order.

State coverage does not guarantee transition coverage. For example, a test suite may pass through both `PAID` and `CANCELLED` yet never test an expiration event arriving after payment succeeded. For high-risk business logic, define the desired coverage level clearly before execution.

## 5. Example: Choosing a Model for Payment Interaction

A payment transaction typically passes through multiple components: buyer, UI, order service, inventory service, and payment gateway. A sequence diagram helps identify the exchange order and potential failure points.

```mermaid
sequenceDiagram
    actor Buyer as Buyer
    participant Web as UI
    participant Order as Order Service
    participant Stock as Inventory Service
    participant Pay as Payment Gateway
    Buyer->>Web: Confirm order
    Web->>Order: Create order request
    Order->>Stock: Reserve items
    Stock-->>Order: Reservation result
    Order->>Pay: Initiate payment
    Pay-->>Order: Payment session info
    Order-->>Web: Return payment info
    Buyer->>Pay: Complete payment
    Pay-->>Order: Payment event
    Order->>Order: Verify transaction and update order
    Order-->>Web: Order status
```

The diagram above describes the happy path. From here, the test team can add error and asynchronous branches:

- Inventory service cannot reserve items: the order must not proceed to the payment step according to confirmed rules.
- Payment gateway does not respond: test timeout, order state, and retry behavior.
- Payment succeeds but callback message is delayed: test intermediate state and reconciliation capability.
- Same message is sent multiple times: test idempotency, meaning repeated processing does not create additional business effects.
- Failure response arrives after success response: test transaction validation rules and event ordering.
- Order service updates successfully but sending notification fails: test notification retry capability without creating a duplicate order.

A sequence diagram helps identify **the order and responsibilities between components**. A state model complements it with answers about **allowed order states after each event**. Combining these two models yields tighter test cases than checking only a single final response.

## 6. Combining Models for a Requirement

A real-world requirement often contains multiple forms of behavior. For example, "a buyer can pay for an order within the deadline, for the exact amount, and only once" has at least four aspects:

| Aspect to test | Primary model | Supporting model |
|---|---|---|
| Payment amount must match amount due | Equivalence partitioning and boundary values | Decision table if fee or discount conditions also apply |
| Order can only be paid when in an allowed state | Decision table or state transition model | Partitioning for input states |
| Order transitions state according to payment result | State transition model | Sequence diagram for messages from the payment gateway |
| Payment is not recorded twice | State transition model and sequence diagram | Risk-based tests for duplicate, delayed, and concurrent messages |

Do not try to cram every detail into one diagram. Use a primary model to answer the core question, then link supporting models using the same requirement ID, event, or test condition. This keeps each model readable while ensuring the perspectives align.

One consistency check is to cross-check the same scenario across models. If the sequence diagram shows the payment gateway can send a success event after the order has expired, the state model must specify how the system handles that transition. If the decision table allows payment when the order is cancelled while the state model forbids transitioning from `CANCELLED` to `PAID`, the two models conflict and must be clarified.

## 7. Choosing Model Depth Based on Risk

Not every rule needs the same level of model detail. Risk-based testing helps determine which parts need deep modeling, which need more combinations, and which need end-to-end interaction testing.

Risk assessment may consider:

- **Impact:** could a defect cause financial loss, corrupted data, information exposure, limit bypass, or operational disruption?
- **Likelihood:** does the logic have many branches, change frequently, depend on external services, or have a history of defects?
- **Detectability:** could a defect go unnoticed for a long time or only appear in reconciliation data?

For example, with payments, the team should prioritize testing duplicate events, late events, wrong amounts, and partial failures because they can create financial discrepancies. For a low-impact descriptive label, testing the main path and basic input values may suffice within the agreed scope.

Risk does not change the meaning of a model; it determines **how detailed the model needs to be and at what level coverage should be tested**. A simplified decision table may be used for low-risk features, while important combinations should be thoroughly tested for rules affecting permissions, money, or unrecoverable data.

## 8. Process for Selecting and Building Models

Apply the following process to a requirement or group of rules:

1. **Separate the behaviors to be verified.** Identify inputs, conditions, states, paths, and participating components. Do not merge multiple independent behaviors into one generic test statement.
2. **Identify the core question.** Does the behavior depend primarily on values, condition combinations, state, business flow, or interaction order?
3. **Select the primary model.** Use partitioning and boundary values for data domains; decision tables for condition combinations; state models for lifecycles; flowcharts for paths; sequence diagrams for messages.
4. **Select supporting models when needed.** Add a model if a single perspective does not show important conditions, states, or side effects.
5. **Document rules and assumptions explicitly.** Describe the meaning of each state, condition, branch, event, unit, and boundary point. Escalate unclear points to the business owner for confirmation.
6. **Define coverage targets.** Select partitions, boundaries, rules, states, transitions, paths, or messages to test based on scope and risk.
7. **Derive test conditions and test cases.** Each case needs preconditions, data, actions, expected results, and traceability sources.
8. **Cross-check consistency.** Check whether models conflict or omit intersecting cases; review success, rejection, and error paths alike.
9. **Update when rules change.** Identify which models, test cases, and evidence are affected; maintain links so appropriate tests can be re-run.

### Template for recording model selection decisions

| Field | Content to record |
|---|---|
| Requirement ID | Unique ID or link to the source requirement |
| Behavior under test | Short description of the behavior and scope |
| Dependency type | Values, condition combinations, state, flow, or interaction |
| Primary model | Model name and rationale for selection |
| Supporting model | Additional model and the perspective it clarifies |
| Coverage target | Partitions, boundaries, rules, states, transitions, or messages to test |
| Oracle | Source used to verify expected results |
| Risks and assumptions | Impact, likelihood, and unconfirmed points |
| Test case links | IDs of derived test conditions and test cases |

## 9. Common Mistakes When Choosing Models

- **Using one model for every type of requirement.** A decision table cannot fully express message order; nor does a sequence diagram replace value domain analysis.
- **Choosing a model out of habit instead of by test question.** Identify what the behavior depends on before picking a representation tool.
- **Drawing too many irrelevant details.** An unreadable model obscures important branches and makes review time-consuming.
- **Modeling only the happy path.** Consider rejection, error, timeout, retry, duplicate event, and invalid transition branches when they are in scope.
- **Ignoring guard conditions and side effects.** A state transition may have the right label yet be wrong in data, resources, or permissions.
- **Inconsistent terminology and state names.** Having different names for the same state across models corrupts test cases and traceability.
- **Treating every combination as valid.** Mark impossible combinations, inapplicable conditions, and unclear rules; do not invent behavior for unconfirmed cases.
- **Failing to update models when requirements change.** Test cases may keep testing outdated behavior if traceability links are not maintained.

## 10. Self-Review Before Moving to Test Case Design

Before using a model to create test cases, confirm that:

- The model answers the exact question to be verified and has a clear scope.
- Relevant inputs, conditions, states, events, and components have been identified.
- The model captures important branches, boundary cases, and error scenarios within scope.
- Impossible or unconfirmed combinations have been explicitly noted.
- States and transitions have consistent meanings across models.
- Expected results are observable and have a verified oracle source.
- Coverage targets reflect the risk level of the behavior.
- Each test case can be traced back to the model and the source requirement.

Once the model has been reviewed, testers can use it to consistently produce data, execution steps, and expected results. Choosing the right model helps focus on meaningful branches, detect rule ambiguities early, and maintain traceability as the system changes.
