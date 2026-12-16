# Choosing State, Flow, or Data Relationship Models

In **VALIDATION_TESTING_TEST_DESIGN**, models help turn requirements and business rules into analyzable structures, from which test cases with clear scope and expected results can be designed. Not every behavior fits the same kind of model. Some requirements focus on current state and events that change state; others describe workflow order, processing branches, and termination points; still others center on data entities, relationships, and integrity constraints.

Three commonly used modeling approaches are **state models**, **flow models**, and **data relationship models**. Choosing the right model clarifies the kinds of defects to look for and the appropriate coverage criteria. An ordering process might need a flow model to check sequence, a state model to check the order lifecycle, and a data relationship model to check links among orders, customers, products, and transactions.

After this lesson, learners can:

- Explain the purpose of model-based testing (MBT).
- Distinguish state models, flow models, and data relationship models.
- Choose a model based on test questions, rule types, and risk.
- Identify the components, rules, and abstraction level needed in each model.
- Translate a model into test cases and suitable coverage criteria.
- Combine multiple models when a behavior involves sequence, state, and data relationships.
- Recognize incomplete, overly detailed, or assumption-laden models.

## 1. What Is Model-Based Testing?

Model-based testing (MBT) uses a structured representation of system behavior or data to design, select, or generate tests. A model is an intentional description of the part of the system to be tested. It can be drawn as a diagram, written as a table, expression, state machine, or data structure.

A model does not need to describe the entire product. It must be accurate enough to answer the test questions being asked:

- Which states are allowed and which events change them?
- Which steps must take place, which branches are taken, and what happens when a step fails?
- Which entities link together and which data constraints must always hold?

From the model, the team can:

- Identify scenarios to test.
- Spot uncovered paths, transitions, or relationships.
- Create negative tests for disallowed behavior.
- Assess impact when requirements change.
- Generate controlled data or event sequences when tooling supports it.

### Models Do Not Replace Requirements

A model is an interpretation of requirements, not an independent source of truth. Every state, branch, relationship, and constraint must trace back to an approved requirement, business rule, or confirmed decision.

If a model contains an unclear branch, the designer must record a question. Do not invent behavior simply because it seems technically reasonable.

### Models Need an Appropriate Level of Abstraction

An overly general model can omit important conditions. An overly detailed model can produce a hard-to-manage number of states, paths, or relationships.

For example, if the goal is to test whether customers can cancel an order before warehouse dispatch, the business model may only need states such as Pending, Reserved, Dispatched, and Cancelled. It is unnecessary to put every technical flag, retry count, or internal function name into the diagram.

## 2. Choosing a Model Based on the Test Question

The best starting point is identifying the type of question to answer. Then select the model that directly expresses what governs the behavior.

| Question to Answer | Suitable Model | Testing Focus |
|---|---|---|
| What state is the object in? Which event is allowed next? | State | States, transitions, guards, invalid states |
| In what sequence does work proceed? Which branch is chosen? | Flow | Step order, branching conditions, loops, error handling |
| Which data links to which data? Are relationships valid? | Data relationship | Keys, references, cardinality, uniqueness, integrity |
| How does a decision depend on multiple conditions? | Decision table | Combinations of conditions and actions |
| Which inputs can be combined? | Data and constraint model | Valid domains, dependencies, forbidden combinations |

The three primary models can be used together. Decision tables can also supplement state or flow models when a transition or branch depends on multiple conditions.

### Choose a State Model When

- The object has a lifecycle with defined states.
- An event is valid only in certain states.
- The same operation produces different outcomes depending on current state.
- Forbidden transitions, terminal states, or behavior after duplicate events must be checked.
- State changes via asynchronous events or over time.

Example: a transaction can be in Pending Payment, Authorizing, Captured, Failed, or Refunded. A refund request may only be accepted when the transaction is Captured and still within the allowed window.

### Choose a Flow Model When

- Behavior is described as a sequence of activities.
- Execution order affects the outcome.
- There are conditional branches, loops, parallel steps, or merge points.
- Skipped steps, out-of-order steps, or steps blocked when conditions fail must be tested.
- Multiple roles or services participate in one workflow.

Example: ordering includes selecting products, confirming the cart, paying, reserving stock, handing over, and sending notifications. The goal is to verify sequence and branching when payment fails.

### Choose a Data Relationship Model When

- Requirements discuss links among entities or records.
- One record must reference another record.
- There are one-to-one, one-to-many, or many-to-many relationships.
- Orphan data, duplicates, missing links, or cascading deletes must be checked.
- Validity depends on multiple fields or multiple entities.

Example: each order line item must reference a valid product; an order belongs to one customer; a payment transaction ties to an order; the sum of line items must match the total amount according to rules.

## 3. State Models

A state model represents the lifecycle of an object. It focuses on the current state, events, conditions allowing transitions, and the state after an event.

### Key Components

| Component | Meaning | Design Question |
|---|---|---|
| State | Current condition of the object | What state is the object in? |
| Event | Something that occurs and can trigger a transition | What happened? |
| Transition | Change from source state to target state | What is the next state? |
| Guard | Condition that must be true to allow the transition | When is the event accepted? |
| Action | Effect produced upon transition | What does the system update or emit? |
| Initial / final state | Start or end point of the lifecycle | Where does the lifecycle start and end? |

### Example: Payment Lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Processing: Submit payment
    Processing --> Captured: Provider success
    Processing --> Failed: Provider decline
    Failed --> Processing: Retry allowed
    Captured --> Refunded: Refund approved
    Captured --> [*]: No refund required
    Refunded --> [*]
~~~

This diagram is a simplified example. In a real system, include timeouts, duplicate callbacks, reconciliation states, and retry rules if they are in scope.

### Valid and Invalid Transitions

For each event, determine allowed source states:

| Current State | Event | Target State | Result |
|---|---|---|---|
| Pending | Submit payment | Processing | Allowed |
| Processing | Provider success | Captured | Allowed |
| Processing | Provider decline | Failed | Allowed |
| Failed | Retry allowed | Processing | Allowed if attempts remain |
| Pending | Refund approved | Undefined in this flow | Reject or handle per contract |
| Captured | Refund approved | Refunded | Allowed if refund conditions hold |

Tests do not check only valid transitions. Events arriving in the wrong state must be tested to verify the system rejects or handles them safely per contract.

### Guards and Transition Conditions

An event may be valid by type yet invalid under current conditions. For instance, Retry is allowed only when:

- the transaction is in Failed;
- the attempt count has not exceeded the limit;
- the retry window has not expired;
- the payment method is still supported.

Tests need to vary each condition to verify the guard. When multiple conditions fail together, create separate tests for precedence or error aggregation where needed.

### When Is a State Model Insufficient?

A state model for only the transaction does not fully describe the sequence of the entire ordering process or the relationships among transaction, order, and customer. When the objective goes beyond a single object's lifecycle, supplement with a flow or data relationship model.

## 4. Flow Models

A flow model represents the sequence of activities and processing branches. It fits when outcomes depend on the order in which steps execute, which conditions are checked, and how the system handles exceptions.

### Key Components

| Component | Meaning |
|---|---|
| Start / end point | Process boundaries |
| Activity | Processing step or action |
| Decision branch | Point selecting a path based on conditions |
| Merge | Point where branches rejoin a common flow |
| Fork / Join | Splitting and synchronizing parallel activities |
| Loop | Group of steps repeated under a condition |
| Swimlane | Partitioning responsibility by role or system |
| Error flow | Branch handled when a step fails or times out |

### Example: Ordering Process

~~~mermaid
flowchart TD
    A([Start]) --> B[Select products]
    B --> C[Check inventory]
    C --> D{In stock?}
    D -- No --> E[Notify out of stock]
    E --> Z([End])
    D -- Yes --> F[Create order pending payment]
    F --> G[Execute payment]
    G --> H{Payment succeeded?}
    H -- No --> I[Keep order pending or failed per policy]
    I --> Z
    H -- Yes --> J[Request stock reservation]
    J --> K{Reservation succeeded?}
    K -- No --> L[Run error handling or compensation branch]
    L --> Z
    K -- Yes --> M[Hand over to delivery process]
    M --> N([End])
~~~

The diagram highlights main branches, though detailed rules are still needed for payment deadlines, inventory changing between check and reservation, and how to compensate when reservation fails after money has been captured.

### Sequence Testing

For each flow, check:

- Are mandatory steps executed?
- Can a step occur before its enabling condition?
- Can any step be skipped along a valid branch?
- Does a failure lead to the proper handling branch?
- After an error branch, does the process continue or terminate according to rules?

For example, the system must not hand over an order for delivery before confirming stock reservation. A test sending an early handover request must check rejection behavior and resulting data state.

### Branch and Loop Testing

For a decision branch, at least one test is needed per significant outcome. For a retry loop, check:

- No retry when the first attempt succeeds.
- Retry on transient failure when attempts remain.
- Stop when max attempts are exhausted.
- Do not retry non-recoverable failures if policy dictates.
- Do not create duplicate side effects when resending the same request.

Do not run infinite loops in tests. Specify limits, stop conditions, and final outcomes.

### Parallel Flows

If two activities can run in parallel, the model must specify synchronization conditions. For example, after payment, sending notifications and requesting warehouse reservation may run in parallel. Process state may advance only once required conditions are met.

Tests must verify:

- Both branches succeed.
- One branch is slower than the other.
- One branch fails.
- The two branches complete in different orders.
- An event is redelivered.

## 5. Data Relationship Models

A data relationship model describes entities, attributes, identifiers, and links between entities. It fits verifying integrity, uniqueness, relationship cardinality, and data rules spanning multiple records.

### Key Components

| Component | Meaning | Example |
|---|---|---|
| Entity | Data object with identity | Customer, Order, Product |
| Attribute | Data describing an entity | customerId, orderDate |
| Primary key | Unique identifier of a record | orderId |
| Foreign key | Reference to another entity | Order.customerId |
| Relationship | Link between entities | Customer has many Orders |
| Cardinality | Allowed count of links | 1:N, 1:1, N:M |
| Constraint | Integrity rule | No Order referencing a nonexistent Customer |

### Example: Order Relationships

~~~mermaid
erDiagram
    CUSTOMER ||--o{ ORDER : places
    ORDER ||--|{ ORDER_ITEM : contains
    PRODUCT ||--o{ ORDER_ITEM : referenced_by
    ORDER ||--o{ PAYMENT : has
    ORDER ||--o{ SHIPMENT : may_have
~~~

The diagram illustrates:

- A customer can place multiple orders.
- An order has at least one line item.
- A product can appear in multiple line items.
- An order can have one or more payment records depending on transaction design.
- An order can have a shipment when the delivery workflow is initiated.

Exact cardinality must come from the real data model and business rules. For example, if each order may have only one primary payment transaction, the Order–Payment relationship must be adjusted accordingly.

### Relationship Testing Questions

- Can a child record be created when the parent record does not yet exist?
- Can two records be created with the same unique key?
- Must an entity necessarily have a related record?
- Can a parent record be deleted while child records still reference it?
- When a parent record is deleted or deactivated, is child data kept, deleted, or transitioned in state?
- Can a relationship change after a transaction completes?
- Must totals or states across records remain consistent?

### Relationships Are Not Only Foreign Keys

A data relationship may be enforced by database foreign keys, application checks, or asynchronous workflows. Tests must identify verification boundaries:

- At the API: reject invalid references.
- At the service layer: check entities and business state.
- At the database: enforce integrity constraints.
- Across integrations: handle referenced data arriving late or missing.

Do not assume that protection in one layer removes the need to test another. API and database layers may require different tests.

## 6. Comparing State, Flow, and Data Relationship Models

| Criterion | State | Flow | Data Relationship |
|---|---|---|---|
| Primary unit | Object with a lifecycle | Process or activity | Entities and links |
| Focuses on | Current state and transitions | Sequence, branches, loops, parallelism | Keys, cardinality, integrity |
| Key question | Is this event valid in the current state? | Does this step happen in the right order and branch? | Are records linked correctly and consistently? |
| Common defects found | Forbidden transitions, wrong states, duplicate events | Skipped steps, wrong order, missing branches, recovery flaws | Orphans, duplicates, missing links, constraint violations |
| Suitable coverage | States, transitions, transition pairs | Nodes, edges, branches, paths | Entities, relationships, cardinality, constraints |
| Example | Transaction Pending → Captured | Place order → Pay → Reserve stock | Order references Customer and OrderItem |

### A Rule May Need More Than One Model

The requirement "only deliver orders that are paid and dispatched from the warehouse" can be viewed in three ways:

- State model: condition to transition the order to Delivering.
- Flow model: payment and warehouse dispatch steps must complete before handover.
- Data model: the delivery record must reference an order with valid state and dispatch record.

Models complement one another's perspectives. They should not create three conflicting definitions of the same rule.

## 7. Decision Tree for Selecting a Model

You can follow this sequence when reading requirements:

1. Does the requirement talk about a lifecycle, current state, or events changing state? If yes, start with a state model.
2. Does the requirement describe multiple steps, ordering, branches, or loops? If yes, use a flow model.
3. Does the requirement talk about entities, records, keys, links, or relationship counts? If yes, use a data relationship model.
4. If a rule involves several of the above, pick the primary model by the test question to verify and add secondary models for remaining aspects.
5. If an outcome depends on multiple conditions at a decision point, add a decision table.

### Examples of Selecting Models from Requirements

| Requirement | Primary Model | Supplementary Model |
|---|---|---|
| A transaction can only be refunded after capture | State | Decision table for permissions and deadlines |
| An order must pass payment before handover | Flow | Payment and order state |
| Every OrderItem must reference an existing Product | Data relationship | Data constraints and API checks |
| A user can edit a profile only with permission and while draft | Decision table or state depending on focus | User–profile relationship |
| After cancelling an order, stock must be released and no new shipment created | State | Compensation flow and data relationship |

## 8. Combining Models for a Realistic Process

Suppose a sales system has these requirements:

- A customer creates an order with at least one line item.
- An order is confirmed only after successful payment.
- Stock must be reserved before warehouse dispatch.
- A cancelled order must not be handed over for delivery.
- Each line item must reference an existing product.

Do not cram all requirements into a single diagram. You can split them as follows:

### Flow Model for the Process

~~~mermaid
flowchart TD
    A([Start]) --> B[Select products]
    B --> C[Check line items and inventory]
    C --> D[Create order pending payment]
    D --> E[Pay]
    E --> F{Succeeded?}
    F -- No --> G[Handle payment failure]
    F -- Yes --> H[Request stock reservation]
    H --> I{Reservation succeeded?}
    I -- No --> J[Error handling or compensation branch]
    I -- Yes --> K[Dispatch and hand over]
    K --> L([End])
    G --> L
    J --> L
~~~

### State Model for the Order

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> PendingPayment: Submit order
    PendingPayment --> Confirmed: Payment captured and stock reserved
    PendingPayment --> PaymentFailed: Payment declined
    Confirmed --> ReadyForDelivery: Stock dispatched
    Draft --> Cancelled: Cancel
    PendingPayment --> Cancelled: Cancel allowed
    Confirmed --> Cancelled: Cancel policy permits
    ReadyForDelivery --> [*]
    Cancelled --> [*]
~~~

This diagram assumes the order is confirmed only when both payment and stock reservation have succeeded. If the system confirms the order immediately after payment and reserves stock asynchronously, intermediate states and recovery rules must be added.

### Data Relationship Model

~~~mermaid
erDiagram
    CUSTOMER ||--o{ ORDER : places
    ORDER ||--|{ ORDER_ITEM : contains
    PRODUCT ||--o{ ORDER_ITEM : referenced_by
    ORDER ||--o{ PAYMENT : records
    ORDER ||--o| SHIPMENT : creates
~~~

The data model helps define checks such as OrderItem referencing a valid Product, Order belonging to a valid Customer, and Shipment being created only when workflow conditions are met.

### Objective Allocation Matrix Across Models

| Objective | Model | Test Question |
|---|---|---|
| Order not confirmed before payment and reservation | State | Is the transition blocked when one condition is unmet? |
| Failed payment takes the right branch | Flow | Does the workflow skip reservation and handover? |
| Line item references an existing product | Data relationship | Can an OrderItem be created with a nonexistent productId? |
| Cancelled order creates no shipment | State + data | Does Cancelled block transitions and Shipment link creation? |

## 9. Turning Models into Test Cases

A model is only useful when its elements are translated into executable and evaluable tests.

### For State Models

Each test should record:

- Initial state.
- Event.
- Guard or conditions.
- Expected state.
- Side actions and invariants to maintain.

Example:

~~~text
Test ID: TC-MBT-STATE-01
Objective: Disallow refund when transaction has not been captured
Initial state: Payment = Pending
Event: RefundRequested
Expected:
- Refund request is rejected per contract.
- Payment remains in Pending.
- No successful Refund record is created.
~~~

### For Flow Models

Each test should record:

- Starting point.
- Activity sequence or path.
- Outcome of each decision branch.
- Ending point.
- Steps or effects that must not occur.

Example:

~~~text
Test ID: TC-MBT-FLOW-01
Objective: Do not hand over order when payment is declined
Path:
1. Create a valid order.
2. Submit payment request.
3. Provider returns decline result.
Expected:
- Process enters the payment-failure branch.
- No warehouse dispatch is requested.
- No shipment is created.
~~~

### For Data Relationship Models

Each test should record:

- Initial entities and records.
- Relationship to verify.
- Create, update, or delete operation.
- Cardinality and constraints.
- Data state after the operation.

Example:

~~~text
Test ID: TC-MBT-DATA-01
Objective: Reject line item referencing a nonexistent product
Data:
- Order ORD-100 exists.
- Product SKU-404 does not exist.
Operation:
- Create an OrderItem referencing ORD-100 and SKU-404.
Expected:
- Request is rejected per contract.
- No orphan OrderItem is created.
- Existing Order data is not unexpectedly altered.
~~~

## 10. Choosing Appropriate Coverage Criteria

Do not apply one coverage criterion to all three model types. Each model has distinct coverage units.

| Model | Coverage Criterion | Meaning |
|---|---|---|
| State | State coverage | Each important state is reached |
| State | Transition coverage | Each important transition is executed |
| State | Transition-pair coverage | Important consecutive transition pairs are tested |
| Flow | Node / activity coverage | Each important activity is executed |
| Flow | Edge / branch coverage | Each edge or decision outcome is traversed |
| Flow | Path coverage | Paths are checked within defined bounds |
| Data relationship | Entity / relationship coverage | Entities and relationship types are checked |
| Data relationship | Cardinality coverage | Link-count cases are checked |
| Data relationship | Constraint coverage | Integrity constraints are verified for both valid and invalid cases |

### State and Transition Coverage

State coverage does not guarantee transition coverage. A state may be reached via one path while other incoming transitions remain buggy.

Transition coverage also does not guarantee transition pairs. A bug may appear only when one event follows a specific preceding event. For high risk, add transition pairs or representative event sequences.

### Branch and Path Coverage

Branch coverage ensures every decision outcome is executed. Path coverage can grow test counts rapidly when many branches and loops exist. Full path coverage is usually infeasible for large workflows or unbounded loops.

Limit loop depth, select key paths, and prioritize high-consequence error branches. State path coverage bounds explicitly instead of claiming all paths were tested when unprovable.

### Relationship and Data Constraint Coverage

For data models, verify:

- At least one valid case per relationship type.
- Minimum and maximum cardinality.
- Nonexistent references.
- Duplicate relationships when uniqueness is required.
- Missing mandatory relationships.
- Behavior on parent record update or deletion.
- Consistency across related records.

One test creating a valid parent–child record does not prove the system prevents orphan records. Negative tests for constraints are required.

## 11. Risks of Choosing or Using the Wrong Model

| Mistake | Consequence | Improvement |
|---|---|---|
| Using a state model for an entire multi-step process | Hard to see activity sequence and branching | Supplement with a flow model |
| Using a flow model for every object lifecycle | Hard to express out-of-flow events or long-lived states | Supplement with a state model |
| Using only a data model to infer behavior | Misses state-transition conditions and processing order | Combine with state or flow |
| Merging multiple model types into one diagram | Hard to read and hard to define coverage criteria | Separate by viewpoint, link via shared IDs |
| Model does not trace to requirements | May test unconfirmed behavior | Attach Requirement ID and Rule ID |
| Overly detailed model | States, branches, and paths explode | Choose abstraction level per objective |
| Overly general model | Misses guards, exceptions, and relationships | Add detail at high-risk points |
| Testing only happy paths | Misses rejection and recovery branches | Cover error branches, timeouts, and invalid states |
| Checking only that data exists | Misses cardinality, uniqueness, and integrity | Test relationships and constraints too |
| Treating model coverage as proof of zero bugs | Coverage only reflects what was modeled | Review model correctness and completeness |

## 12. Checking Model Quality Before Generating Tests

Before using a model, review these questions:

1. Does the model accurately reflect requirements and the active version?
2. Are the scope and modeled objects clear?
3. Does every state, activity, or entity have meaning and a definition?
4. Are any transitions, branches, or relationships missing conditions?
5. Are any paths or combinations marked invalid without justification?
6. Are start, end, error, and recovery states represented?
7. Does the model describe asynchronous handling or out-of-order data when needed?
8. Do IDs in the model link to requirements, rules, and test cases?
9. Can expected results be determined from the model without guessing?
10. Is the abstraction level suited to risk and executability?

### Models Must Be Testable

A neat diagram that fails to specify inputs, conditions, or outcomes is insufficient for test generation. For each key element, the designer must indicate:

- How to bring the system to that element.
- Triggering action or data.
- Evidence to confirm the outcome.
- Supporting requirement or rule.

If an internal state cannot be observed directly, APIs, events, logs, records, or external behavior can serve as the oracle, provided the observation method is reliable and predefined.

## 13. Practical Process for Model Selection

### Step 1: Read and Decompose Requirements

Split requirements into statements about lifecycles, sequences, decisions, data, and relationships. Flag unclear sources and conditions.

### Step 2: Define Test Questions

Write specific questions: do we need to check state transitions, activity order, or data-link integrity? If there are multiple questions, multiple models may be needed.

### Step 3: Select the Primary Model

Choose state, flow, or data relationship based on the central behavior. Avoid creating a model merely because a tool is available.

### Step 4: Identify Supplementary Models

If a rule spans multiple perspectives, add secondary models. Use shared IDs to link the same requirement across diagrams.

### Step 5: Choose the Level of Detail

Keep elements affecting decisions, risks, or observability. Keep unnecessary implementation details out of the business model.

### Step 6: Define Coverage Criteria

Select state/transition, node/edge/branch, or entity/relationship/constraint coverage. For high risk, add transition sequences, error paths, and data intersections.

### Step 7: Create Test Cases

Translate model elements into initial state, input data, operations, expected results, and postconditions. Attach Model Element ID and Requirement ID.

### Step 8: Review the Model and Test Suite

Review correctness, completeness, reachability, and observability. Ensure negative tests verify forbidden behavior without causing unintended data side effects.

### Step 9: Update When Requirements Change

When adding a new state, branch, or relationship, identify affected elements and tests. Do not update only the diagram; update the traceability matrix and coverage criteria as well.

## 14. Model Documentation and Traceability Templates

### Model Selection Template

| Field | Content |
|---|---|
| Requirement ID | Source requirement code |
| Test question | What needs to be proved |
| Object / scope | Process, object, or data |
| Primary model | State, flow, or data relationship |
| Supplementary model | Decision table or related model |
| Selection rationale | Why this model expresses the behavior well |
| Assumptions | Unconfirmed items |
| Risk | Consequence if behavior is wrong |
| Coverage criterion | Coverage units to achieve |

### Model Element Template

| Model Element ID | Element Type | Description | Condition | Requirement / Rule ID |
|---|---|---|---|---|
| ST-PAY-01 | State | Pending payment | Order has no successful capture yet | REQ-PAY-01 |
| ST-PAY-02 | Transition | Pending payment → Captured | Provider confirms success | RULE-PAY-02 |
| FL-ORD-03 | Activity | Request stock reservation | Payment meets conditions | REQ-ORD-04 |
| DATA-REL-01 | Relationship | Order references Customer | Customer must exist | RULE-DATA-01 |

### Model-Based Test Case Template

~~~text
Test ID:
Name:
Objective:
Requirement ID:
Model Element ID:
Risk ID:

Model:
- Type: State / Flow / Data relationship
- State, path, or relationship:

Preconditions:
Input data:
Operations:
1.
2.

Expected result:
- Next state or step:
- Relationship / data after operation:
- Error code or rejection action:
- Effects that must not occur:

Evidence:
Postconditions:
~~~

### Traceability Matrix

| Requirement ID | Model Element ID | Test ID | Coverage Criterion |
|---|---|---|---|
| REQ-PAY-01 | ST-PAY-01 | TC-MBT-STATE-01 | State coverage |
| RULE-PAY-02 | ST-PAY-02 | TC-MBT-STATE-02 | Transition coverage |
| REQ-ORD-04 | FL-ORD-03 | TC-MBT-FLOW-01 | Activity / branch coverage |
| RULE-DATA-01 | DATA-REL-01 | TC-MBT-DATA-01 | Relationship / constraint coverage |

The matrix must be updated whenever the model or requirements change. One test can cover multiple elements, and one element may need multiple tests to cover valid branches, error branches, and boundary values.

## 15. Checklist Before Completing Model-Based Design

- [ ] Test questions and scope are clearly defined.
- [ ] Models are chosen by behavioral nature: state, flow, or data relationship.
- [ ] Supplementary models are used when requirements involve multiple perspectives.
- [ ] Every key element traces back to a requirement or rule.
- [ ] States have clear events, guards, and transitions.
- [ ] Flows have appropriate start/end points, branches, loops, and error handling.
- [ ] Data models include entities, keys, cardinality, and constraints.
- [ ] Assumptions and undefined combinations are documented.
- [ ] Coverage criteria match the model type.
- [ ] Tests exist for both valid and forbidden behavior.
- [ ] Expected results are observable with a reliable oracle.
- [ ] Models are neither overly detailed nor overly general relative to objectives.
- [ ] Traceability matrix links Requirement ID, Model Element ID, and Test ID.
- [ ] Impact of model changes is evaluated on related test suites.

## Conclusion

State models fit checking lifecycles and transitions; flow models fit checking sequences, branches, and activities; data relationship models fit checking links and integrity across entities. When choosing models according to test questions, adding necessary viewpoints, and applying model-specific coverage criteria, teams can turn requirements into clear, observable, and traceable test cases.
