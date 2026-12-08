# Defining Coverage Criteria by Feature, Flow, and State

Coverage criteria indicate how thoroughly the team has verified the critical parts of a product. When designing tests, merely counting executed cases or code coverage percentage is not enough. The team must clearly define which features have been checked, which business journeys have been executed, and which states and transitions have been verified.

These three perspectives complement one another:

- **Feature coverage** shows how thoroughly the product's capabilities and business rules have been tested.
- **Flow coverage** shows how the journeys and sequences of coordinated activities across users, services, or systems have been verified.
- **State coverage** shows how thoroughly the possible states of an object and the transitions between them have been tested.

A feature can be tested in isolation yet remain untested in a real journey. A journey can complete successfully yet fail to test error, cancellation, or recovery states. A state can be created yet lack verification for how it is entered and exited. Therefore, the testing strategy needs to define criteria for all three perspectives, link them to risks, and clearly state the limits of the evidence.

## 1. What Does Coverage Mean?

Coverage is the degree to which a set of tests has exercised the objects, behaviors, conditions, or risks defined within scope. The coverage target must be defined beforehand. Without a reference list or model, a coverage percentage lacks a clear denominator and is hard to interpret.

For example, the statement "90% of features are covered" is only meaningful when the team knows:

- What is the total number of features counted?
- At what granularity are features decomposed?
- Is a feature considered covered when it has at least one test, or must its critical rules and branches be verified?
- Are out-of-scope features excluded from the denominator?
- From which tests and which version was the evidence collected?

A useful coverage criterion needs:

1. **Coverage target:** features, flows, states, transitions, conditions, or risks.
2. **Scope:** relevant product areas, versions, roles, and configurations.
3. **Criteria for being counted as covered:** minimum required evidence.
4. **Weighting or priority level:** if items do not share equal importance.
5. **Evidence source:** test cases, run results, reports, or confirmations.
6. **Limitations:** parts not tested or only tested at a representative level.

Coverage is not synonymous with quality. A test suite can achieve 100% of a feature list while having weak assertions, testing only happy paths, or overlooking critical risks. The goal is to generate meaningful evidence about behavior and risk, not to maximize a number.

## 2. Building a Basis to Define Coverage Criteria

Before setting goals, the team needs to understand the product, users, requirements, business rules, architecture, and risks. This is the basis for selecting coverage targets.

Common information sources:

- Requirement lists, acceptance criteria, and business rules.
- Feature maps and user journeys.
- State diagrams or object lifecycle models.
- APIs, service contracts, and event flows.
- Architecture, dependencies, and integration boundaries.
- Defect history, incidents, and user feedback.
- Quality attributes such as performance, security, reliability, and data integrity.
- Changes in the release and areas at risk of regression.

### Decomposing the Product into Testable Objects

Do not start with a list that is overly detailed or overly coarse. Decompose at a level sufficient to attach behavior and evidence.

Example for an e-commerce application:

| Level | Example |
|---|---|
| Feature group | Order management |
| Feature | Create order, edit order, cancel order, view order |
| Rule | Can only cancel before the order moves to shipping |
| Business flow | Customer places an order and pays |
| State | Draft, pending payment, paid, shipping, completed, cancelled |
| Transition | Pending payment → Paid |
| Risk | Payment succeeds but order remains in pending state |

Decomposition helps the team see different types of evidence. A feature test can verify the cancellation rule; a flow test verifies the journey from order creation to confirmation; a state test verifies that an order cannot transition from shipped back to pending payment.

### Determining Criticality

Not every feature, flow, and state carries the same risk. Prioritize based on:

- Impact if behavior is wrong.
- Likelihood of defects occurring.
- Number of affected users or transactions.
- Complexity and number of dependencies.
- Defect history and change frequency.
- Detectability and recoverability.
- Legal, contractual, or security requirements.

Coverage criteria should clearly indicate which parts require deep testing, which can use representative testing, and which are accepted as untested in the current scope.

## 3. Defining Feature Coverage Criteria

Feature coverage measures the extent to which capabilities, rules, and business conditions have been tested. This is often the starting point because features are described in requirements and can be linked to test cases.

However, a feature should not be considered covered simply because a test case bears a matching name. The team must identify the feature's critical behaviors and the conditions requiring testing.

### Aspects to Cover for a Feature

Depending on risk level, consider:

- **Normal flow:** valid inputs produce expected results.
- **Input conditions:** required fields, format, data types, and limits.
- **Business rules:** conditions, formulas, policies, and permissions.
- **Boundary values:** just below, at, and just above limits.
- **Invalid inputs:** system rejects or handles them in a controlled manner.
- **Inappropriate state:** operations rejected when the object does not meet conditions.
- **Permissions and roles:** users can only perform authorized actions.
- **Dependency failures:** services, databases, or networks unavailable.
- **Retries and concurrency:** system avoids creating duplicate data or conflicting states.
- **Data integrity:** results are stored and exchanged accurately.
- **Notifications and feedback:** users receive appropriate information upon success or failure.

Not every feature needs every aspect. The team should choose based on the feature's rules and risks.

### Example: Applying a Discount Code Feature

Suppose the discount code feature has the following rules:

- Code must exist and still be valid.
- Order must meet the minimum value.
- Code applies only to certain product groups.
- Each account has a usage limit.
- Discount amount must not exceed the maximum cap.

A feature coverage criterion might require checking:

| Rule group | Scenarios to verify |
|---|---|
| Code and validity period | Valid code, non-existent, expired, not yet active |
| Order value | Below, equal to, and above the minimum threshold |
| Product scope | Eligible and ineligible products |
| Usage limit | Unused, uses remaining, limit reached, and two concurrent requests |
| Discount amount | Normal value, equal to maximum cap, and exceeding maximum cap |
| Data outcomes | Total amount, discount breakdown, and usage history recorded accurately |

If only testing a valid code with a standard order, the feature is only partially tested. Criteria must state critical rules and corresponding evidence.

### Measuring Feature Coverage

A simple formula can be used:

\[
\text{Feature coverage} =
\frac{\text{Number of features meeting coverage criteria}}
{\text{Total number of features in scope}}
\times 100\%
\]

The team must define what "meeting criteria" means. For example, a feature is only counted as covered when critical rules, normal paths, and high-risk error conditions have passing evidence.

If features vary in importance, weights can be used:

\[
\text{Weighted coverage} =
\frac{\sum \text{weights of passing features}}
{\sum \text{weights of features in scope}}
\times 100\%
\]

Weights must be agreed upon and explained. Do not use a score to obscure an important untested feature. Alongside the overall percentage, display a list of high-risk items lacking evidence.

## 4. Defining Business Flow Coverage Criteria

Flow coverage measures the extent to which journeys and sequences of activities have been verified. A flow can span multiple features, roles, services, and external systems.

Testing individual features in isolation does not guarantee steps coordinate properly. Defects can appear when data passes from one step to another, state updates asynchronously, or a step fails mid-process.

### Classifying Flows to Cover

Flows can be divided into:

- **Main flow:** common journey to achieve a business goal.
- **Alternative flow:** ways to complete the goal using different choices.
- **Exception flow:** rejected due to business or data conditions.
- **Error flow:** a component or dependency encounters a failure.
- **Cancellation or rollback flow:** user stops the process or system reverts actions.
- **Recovery flow:** resuming or reconciling after a failure is resolved.
- **Concurrent flow:** multiple users or processes acting on the same data.

For each flow, identify the starting point, preconditions, steps, branches, integration points, end state, and results to verify.

### Example: Order Placement Flow

A main flow may consist of:

1. Customer logs in.
2. Selects products and adds them to the cart.
3. Enters shipping address.
4. Confirms the order.
5. System reserves inventory.
6. Payment succeeds.
7. Order is confirmed and notification is sent.

Alternative and exception flows may include:

- Product goes out of stock before confirmation.
- Invalid discount code.
- Payment declined.
- Payment provider times out.
- User cancels before payment.
- Two customers buy the last item simultaneously.
- Payment notification resent.
- Notification service unavailable after order confirmation.

### Flow Coverage Criteria

A flow can be considered covered when:

- Critical steps have been executed in a valid sequence.
- High-risk branches have been checked.
- Data is passed accurately between steps.
- Critical integration points have evidence.
- Final states and business invariants are verified.
- Behavior during failure, cancellation, or recovery is checked according to risk level.
- Results can be traced back to requirements or business objectives.

Do not count a flow as fully covered just because the happy path passes. Separate coverage statuses can be recorded for the main flow and critical branches.

### Measuring Flow Coverage

\[
\text{Flow coverage} =
\frac{\text{Number of flows meeting defined criteria}}
{\text{Total number of flows in scope}}
\times 100\%
\]

For flows with many branches, the number of critical branches tested can be measured separately. The denominator must be determined from a flow model or agreed-upon branch list, not every theoretical combination if they are meaningless.

## 5. Defining State Coverage Criteria

State coverage evaluates how thoroughly an object's states and transitions between them have been tested. This approach is particularly useful for processes with lifecycles, transactions, approval requests, user sessions, devices, or asynchronous workflows.

An object typically has:

- A set of valid states.
- Events or conditions triggering state changes.
- Permitted transitions.
- Prohibited transitions.
- Entry conditions and data impacts.
- Timing or timeout rules.
- Behavior during errors or duplicate processing.

### Distinguishing State Coverage and Transition Coverage

**State coverage** indicates whether each state of interest has been included in testing. For example, an order has been tested in pending payment, paid, shipping, completed, and cancelled states.

**Transition coverage** indicates whether the transition paths between states have been tested. For example, an order transitions from pending payment to paid, or from pending payment to cancelled.

State coverage alone is insufficient. A state can be created directly in test data without verifying the conditions to transition into it. Conversely, testing one transition does not prove all states and exit paths from that state are correct.

### Order Lifecycle Example

| Current state | Event or condition | Next state | Rules to verify |
|---|---|---|---|
| Draft | Customer confirms | Pending payment | Order has valid data and total is locked |
| Pending payment | Payment succeeds | Paid | Transaction recorded accurately without duplication |
| Pending payment | Customer validly cancels | Cancelled | Inventory reservation is released |
| Paid | Order handed to carrier | Shipping | Shipping information linked accurately |
| Shipping | Delivery succeeds | Completed | Delivery timestamp and result recorded |
| Paid | Refund request approved | Refunding | Refund amount and reason valid |
| Refunding | Provider confirms completion | Refunded | Refund status and transaction consistent |

The table must be tailored to product rules. Additional states such as failed, pending reconciliation, or partially refunded may exist.

### Checking Valid and Invalid Transitions

In addition to permitted transitions, prohibited transitions must be tested. For example:

- A cancelled order cannot transition directly to shipping.
- A completed order cannot revert to pending payment.
- An unauthorized user cannot approve a request.
- A completed payment must not be recorded as successful a second time.
- An expired request cannot be approved if policy forbids it.

Testing prohibited transitions helps catch authorization bugs, out-of-order state updates, and duplicate processing.

### Measuring State and Transition Coverage

State coverage:

\[
\text{State coverage} =
\frac{\text{Number of states tested}}
{\text{Total number of states in scope}}
\times 100\%
\]

Transition coverage:

\[
\text{Transition coverage} =
\frac{\text{Number of transitions tested}}
{\text{Total number of transitions in scope}}
\times 100\%
\]

Track both metrics separately. A system can achieve 100% state coverage while testing only a fraction of the transitions between them.

## 6. Modeling States Before Designing Tests

To measure state coverage meaningfully, the team needs to model the object lifecycle. State transition tables or state diagrams can be used.

A simple diagram for an order:

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> PendingPayment: Confirm
    PendingPayment --> Paid: PaymentSuccess
    PendingPayment --> Cancelled: Cancel
    PendingPayment --> PaymentReview: Timeout
    PaymentReview --> Paid: ReconcileSuccess
    PaymentReview --> Cancelled: ReconcileFailure
    Paid --> Shipping: Dispatch
    Shipping --> Completed: DeliveryConfirmed
    Paid --> Refunding: RefundApproved
    Refunding --> Refunded: RefundConfirmed
    Cancelled --> [*]
    Completed --> [*]
    Refunded --> [*]
~~~

The diagram helps identify:

- Initial and terminal states.
- Valid transitions.
- Transitions dependent on external outcomes.
- Intermediate states requiring handling.
- States that could become stuck if events do not arrive.

After modeling, determine which states need testing, which events trigger transitions, and which conditions cause transitions to be rejected. For each transition, check the prior state, condition, result, and data impact.

### States Not Directly Reachable

Some states only appear after a sequence of operations or special conditions. For instance, a refunding state might only be created after a request is approved. One should not always seed data directly into that state and consider the workflow tested.

Seeded data can be used to test a state at the unit or component level, but an integration or system test is needed to verify the actual path that produces that state.

### Intermediate States and Timeouts

States such as processing, pending confirmation, or pending reconciliation are often overlooked. They can persist longer than expected when external services are slow or messages are lost.

Determine:

- How long does an intermediate state remain valid?
- What happens when the timeout expires?
- Is there retry or reconciliation?
- Can the user cancel or resend the request?
- Does the state recover after a service restart?
- Are alerts triggered when objects get stuck?

## 7. Combining All Three Coverage Types in One Matrix

Each perspective answers a different question. They can be linked in a matrix to spot areas tested from one angle but missing from another.

| Feature | Business flow | State or transition | Required evidence |
|---|---|---|---|
| Create order | Place order successfully | Draft → Pending payment | Order creation rule tests and representative E2E |
| Payment | Complete payment | Pending payment → Paid | Contract, integration, and transaction state tests |
| Cancel order | Cancel before payment | Pending payment → Cancelled | Cancellation condition and inventory release tests |
| Refund | Process refund request | Paid → Refunding → Refunded | Authorization, amount limits, and reconciliation tests |
| Shipping | Complete delivery | Shipping → Completed | Shipping update and delivery confirmation tests |

The matrix can be expanded with columns for risk, priority, test layer, owner, test ID, and run results. The key is traceability from requirements to evidence.

### Reading the Matrix to Find Gaps

A feature might have unit tests yet appear in no business flow. That can be reasonable for internal utilities, or it could indicate no one verified how users reach it.

A flow might pass successfully while error states remain untested. In that case, the team needs to add transition or error-branch tests.

A state might be tested without tests for its entry or exit paths. Rules creating the state and operations allowed from that state must be verified.

Do not require every cell in the matrix to have a dedicated test. One test can provide evidence for multiple objects, provided it specifies which assertions verify each criterion.

## 8. Setting Risk-Based Coverage Targets

A single blanket coverage target for the entire product rarely reflects the importance of individual parts. Instead, the team should set targets by risk group and evidence type.

For example:

| Risk level | Suggested coverage criteria |
|---|---|
| High | All critical rules, main flows, severe error branches, and key state transitions have evidence |
| Medium | Main flows and likely boundary or exception cases are tested |
| Low | Basic feature checks and appropriate representative cases |

Goals can be expressed using concrete conditions:

- Every payment-related feature must have tests for amount rules, states, and permissions.
- Every core business flow must have at least one success test and high-consequence error branches.
- Every critical transaction state must be tested upon entering and exiting the state.
- Every prohibited transition with risk of data loss or erroneous transactions must have rejection tests.
- Every critical integration point must have contract or integration evidence.

Avoid targets like "100% coverage of all flows" without defining scope and cost. When using percentages, accompany them with a list of missing high-risk items so critical gaps are not hidden.

## 9. Handling Large Numbers of Combinations

A feature may have many conditions; a flow has many branches; an object has many states and roles. Testing every combination causes test counts to grow rapidly.

For example, with 4 roles, 5 states, 3 payment methods, and 4 data types, the theoretical number of combinations is already:

\[
4 \times 5 \times 3 \times 4 = 240
\]

Adding devices, browsers, languages, and dependency states increases the count further. Not all combinations are valid or valuable to test.

Ways to reduce volume while maintaining focus:

- **Equivalence partitioning:** choose representatives for data groups behaving similarly.
- **Boundary value analysis:** focus on limits with high defect risk.
- **Decision tables:** identify condition combinations affecting results.
- **Pairwise testing:** ensure important pairs of values are combined at least once.
- **Risk-based prioritization:** deeply test combinations with major consequences or defect history.
- **Property-based testing:** verify invariants across many generated inputs.
- **Exploratory testing:** uncover unexpected scenarios not predicted by the model.

When reducing combinations, record the sampling strategy and rationale. Do not claim all combinations are covered when using only a representative subset.

## 10. Defining Conditions to Count an Item as Covered

One reason coverage percentages mislead is that each team defines "covered" differently. Criteria must be clear enough for consistent evaluation.

For example:

| Target | Condition to count as covered |
|---|---|
| Feature | Tests exist for main behaviors, critical rules, and high-risk cases; assertions verify exact outcomes |
| Flow | Main steps, integration points, and end states are verified; high-risk branches have dedicated evidence |
| State | State is reached via a valid path or justified direct setup; data and behavior within the state are verified |
| Transition | Trigger condition, prior state, next state, and data impacts are checked |
| Prohibited transition | System properly rejects the operation and makes no unintended data changes |
| Risk | Appropriate verification, owner, and latest valid evidence exist |

An item can remain in a "partially covered" status if only the happy path is tested without error branches. Keep this status rather than forcing every item into pass or fail.

### Coverage Tracking Statuses

The following statuses can be used:

- **Not analyzed:** conditions and risks to test have not been identified.
- **No test:** object identified, but no verification exists.
- **Designed:** test cases exist, but have not been executed.
- **Run, not passed:** failed results or insufficient evidence.
- **Partially covered:** some conditions passed, but gaps remain.
- **Covered:** meets defined criteria and has evidence.
- **Out of scope:** excluded with rationale and acceptance.
- **Needs review:** changes in requirements, architecture, or behavior may invalidate old evidence.

Statuses help distinguish having a test case from having passing evidence. Transition to "covered" only after tests run and verify the right conditions.

## 11. Linking Coverage Criteria to Test Layers

Not every criterion needs testing at the same layer. Choosing the right layer keeps tests fast, easy to isolate, and less costly.

| Evidence type | Typically suitable layer | Example |
|---|---|---|
| Small functional rules | Unit | Discount formulas, cancellation conditions |
| Single component behavior | Component | Order state handling within one service |
| Compatibility between two sides | Contract | API schemas, status codes, events |
| Real data and communication | Integration | Order persistence, inventory reservation, webhook receipt |
| Complete journey | System or E2E | Order placement and payment |
| User needs | Acceptance | Users completing real-world workflows |
| Performance, security, recovery | Specialized testing | Load, authorization, recovery |

A coverage criterion can be verified across multiple layers. For example, order cancellation might have unit tests for condition rules, integration tests for inventory release, and E2E tests for the user journey. The matrix should indicate which evidence contributes to which part.

## 12. Comprehensive Example: Designing Coverage Criteria for a Booking System

Suppose a system allows customers to book service appointments. Staff manage schedules, and administrators configure services, locations, durations, and time slots.

### Feature Coverage

Core features:

- Search services and locations.
- View available time slots.
- Create booking.
- Modify booking.
- Cancel booking.
- Send notifications.
- Manage permissions for customers, staff, and administrators.

Each feature has rules and cases to check. For instance, creating a booking must verify valid time, active service, staff availability, and open time slots.

### Flow Coverage

Critical flows:

- Customer searches for a service and books successfully.
- Customer reschedules according to policy.
- Customer cancels a booking.
- Staff confirms or modifies a booking.
- Two customers select the same time slot simultaneously.
- Notification service temporarily unavailable.
- User retries after timeout.

### State Coverage

A booking may have the following states:

| State | Entry transitions | Exit transitions |
|---|---|---|
| Draft | Customer starts booking | Pending confirmation or cancelled |
| Pending confirmation | Valid request submitted | Confirmed, rejected, or expired |
| Confirmed | Staff or system approves | Completed, cancelled, or needs rescheduling |
| Cancelled | Customer or staff validly cancels | Ends per policy |
| Completed | Service has been delivered | Ends |
| Expired | Not confirmed within time limit | Ends or creates new request |

The team needs to test both states and transitions. For instance, a cancelled booking cannot be re-confirmed by an old request if policy prohibits it.

### Illustrative Coverage Criteria Matrix

| Target | Criteria | Evidence |
|---|---|---|
| Create booking | Check data, time, service, and slot | Unit, integration |
| Cancel booking | Check conditions and time limits | Unit, E2E |
| Book successfully | Complete journey from search to confirmation | E2E |
| Double booking | Two concurrent requests do not occupy the same slot | Integration, concurrency testing |
| Pending confirmation → Confirmed | Only authorized roles perform transition | API, integration |
| Confirmed → Cancelled | Enforce cancellation policy and update notifications | Integration, E2E |
| Expired | System transitions state properly when time elapses | Time testing, integration |
| Notification failure | Booking remains consistent when notification service is down | Integration, operational |

After running tests, the team updates evidence status per row. If the booking journey passes but double booking is untested, the flow is only partially covered according to defined criteria.

## 13. Reporting Coverage and Metric Limitations

Reports should provide both overall percentages and gap lists. A summary table may include:

| Perspective | Total items | Covered | Partially covered | No evidence |
|---|---:|---:|---:|---:|
| Feature | 20 | 15 | 3 | 2 |
| Flow | 8 | 5 | 2 | 1 |
| State | 10 | 8 | 1 | 1 |
| Transition | 18 | 12 | 4 | 2 |

The figures above merely illustrate presentation. When calculating percentages, specify denominators and classification rules. "Covered" percentages can be calculated separately, or partially covered items can be included with a different weight, but do not mix them without explanation.

### Additional Useful Metrics

- Coverage rate of high-risk features.
- Percentage of main flows and critical error branches tested.
- Percentage of critical states and transitions with evidence.
- Number of high risks lacking verification.
- Number of tests with flaky status.
- Time from gap discovery to adding evidence.
- Percentage of tests outdated after requirement or architecture changes.

Coverage percentages should not be interpreted as the probability of zero defects. High coverage does not guarantee strong assertions, representative data, or sufficient testing depth. A low percentage in a low-risk group may be acceptable, whereas an untested critical transition could be a release blocker.

## 14. Maintaining Coverage Criteria When the Product Changes

Coverage criteria are not static documents. When features, flows, or object lifecycles change, models and evidence can become outdated.

Review and update when:

- Adding or removing features.
- Changing business rules or acceptance criteria.
- Adding new states or transitions.
- Changing APIs, events, or service boundaries.
- Changing roles and permissions.
- Defects or incidents reveal a criterion was insufficient.
- Changing configurations, platforms, or providers.
- A test is disabled, deleted, or no longer runs in the pipeline.

When changes occur, the team must assess impact on the coverage matrix, update denominators if scope changes, and determine which tests need re-running. Do not keep old percentages if the list of features or states has changed.

### Assigning Ownership for Criteria and Evidence

Each object group should have a person responsible for maintenance:

- Feature and rule owner.
- Business journey owner.
- State model owner.
- Test and data maintainer.
- Evidence aggregator and reporter.

In small products, one person may hold multiple roles. In multi-team systems, a coordination point is needed to prevent gaps at boundaries.

## 15. Common Mistakes When Defining Coverage Criteria

- **Measuring only code coverage:** executed code does not mean business behavior is verified.
- **Treating test case existence as covered:** assertions, conditions, and actual results must be checked.
- **Counting only features:** ignoring cross-component journeys and intermediate states.
- **Testing only states without transitions:** states may be seeded directly while entry paths are broken.
- **Testing only happy paths:** rejection, cancellation, timeout, and recovery branches may be missed.
- **Using unclear denominators:** coverage rates cannot be compared if decomposition and exclusions differ.
- **Treating all items with equal weight:** severe risks may be hidden behind many minor items.
- **Chasing 100% at all costs:** combinations can be massive and many lack practical value.
- **Omitting out-of-scope notes:** readers may mistakenly assume untested areas passed.
- **Failing to update after changes:** old evidence no longer represents new behavior.

## 16. Coverage Criteria Design Template

The following structure can be used to design and track criteria:

~~~text
PRODUCT / RELEASE SCOPE:
QUALITY GOALS:
REQUIREMENT SOURCES:

A. FEATURE COVERAGE
- Feature:
- Critical rules:
- Normal conditions:
- Boundary / error conditions:
- Criteria to count as covered:
- Tests and evidence:
- Status:

B. FLOW COVERAGE
- Business flow:
- Start and end points:
- Main steps:
- Critical branches:
- Integration points:
- Final state and invariants:
- Criteria to count as covered:
- Tests and evidence:
- Status:

C. STATE COVERAGE
- Object:
- State list:
- Valid transitions:
- Prohibited transitions:
- Conditions and events:
- Data impacts:
- State / transition criteria:
- Tests and evidence:
- Status:

D. PRIORITIES AND LIMITATIONS
- Uncovered high risks:
- Partially covered items:
- Out-of-scope parts and rationale:
- Compensating controls:
- Owner:
- Review date:
~~~

The template can be managed in requirements tools, test tools, or team documentation. There is no need to create a separate table for every feature if traceability can be maintained in existing systems.

## Conclusion

Coverage criteria should be designed from three complementary perspectives: features, business flows, and states with transitions. Feature coverage verifies capabilities and rules; flow coverage verifies coordination across multiple steps and components; state coverage verifies lifecycles and permitted or prohibited transitions.

By clearly defining targets, denominators, conditions for being counted as covered, evidence, and limitations, teams can evaluate test quality more substantively. Targets should be prioritized by risk, linked to appropriate test layers, and updated as the product changes. Coverage rates then become decision-support tools, helping identify gaps and explain what has been verified rather than serving as just a number to hit.
