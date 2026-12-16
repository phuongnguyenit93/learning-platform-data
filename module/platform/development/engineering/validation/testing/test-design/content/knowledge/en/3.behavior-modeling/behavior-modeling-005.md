# Modeling Business Flows, Alternative Branches, and Exceptions

In **VALIDATION_TESTING_TEST_DESIGN**, behavior modeling turns requirements and business rules into flows that can be observed, analyzed, and tested. A business flow describes who performs what, under which conditions an action occurs, how the system branches, and in what state it ends. When a model captures the main flow, alternative branches, and exceptions alike, the test designer can identify the paths that need testing rather than testing only a single happy scenario.

The objective of this lesson is to help learners:

- Build business flow models from requirements, rules, and acceptance criteria.
- Distinguish main flows, alternative branches, and exception flows.
- Represent branching conditions, merge points, loops, parallel processing, and recovery.
- Turn paths in a model into test cases with preconditions, data, actions, and expected results.
- Assess behavior coverage and maintain links across models, rules, and test cases.

## 1. What Is a Business Flow Model?

A business flow model is a structured representation of activities and decisions in a process. The model shows the starting point, processing steps, transition conditions, participating roles, and possible outcomes. It can be presented as a flowchart, UML activity diagram, BPMN, or a structured flow table.

The model answers practical questions:

- By which event or condition does the process start?
- Who is responsible for each activity?
- Which activity must finish before another?
- Which condition determines the next path?
- What valid options exist outside the normal flow?
- When data, permissions, services, or operations fail to meet requirements, how does the process respond?
- In what state or outcome does each path end?

The model needs to be clear enough for others to trace a path and determine expected behavior. It does not need to describe individual code statements or UI details. Include technical details only when they change testable behavior, such as request retries, timeouts, or duplicate-transaction handling.

### Distinguishing process models and state models

The two types of models often complement each other:

| Model | Primary focus | Example question |
|---|---|---|
| Business flow or activity flow | Sequence of activities, decisions, roles, and paths of a process | After submitting an order, which step occurs and which condition leads to the next step? |
| State model | Valid states of an object and events causing the object to change state | Can an order in Confirmed state move directly to Refunded? |

An order placement process can be described with an activity flow, while the order object has its own state model such as Draft, Awaiting Payment, Confirmed, Cancelled, and Refunded. When a step in the flow alters order state, verify consistency between the two models.

## 2. Components of a Behavior Model

### Start and end points

The start point identifies the event initiating the process, such as a user submitting an order, an agent receiving a file, or a scheduled job coming due. End points show the outcome of a path. One process can have multiple endpoints: completed successfully, rejected, cancelled, or awaiting further processing.

Endpoint names should express the business outcome. A generic "End" does not tell whether the order was created, rejected, or left pending. Where needed, record the final state and accompanying data effects.

### Activities

An activity is work performed by a user, business role, or system. Use specific verbs and objects, such as "Check inventory", "Approve request", or "Send payment notification". If one box contains multiple tasks that can fail independently or are performed by different roles, consider splitting them into separate activities.

### Decision nodes and guard conditions

A decision node splits the flow based on a condition. Each outgoing branch needs an explicit guard condition, such as `[sufficient stock]` and `[insufficient stock]`. Conditions must be based on determinable data or events.

For mutually exclusive decisions, branches should cover all valid possibilities without overlap. If conditions are "eligible" and "ineligible", define the eligibility criteria precisely. Avoid letting a value fall into both branches or into neither branch.

If there are multiple conditions, define the evaluation order explicitly or express condition combinations using a decision table. Do not rely on branch placement in a diagram to imply branch priority.

### Merge points

A merge point brings alternative branches back into a shared flow when they can continue with a common step. Merge only when branches have met the conditions required to execute the next activity. For example, a customer can choose home delivery or store pickup; once a valid selection is recorded, both branches can continue to the order confirmation step.

Do not merge branches carrying different states or obligations if the next step cannot handle those differences. A rejected branch should not rejoin the successful processing flow as though the request were valid.

### Loops and repeated operations

A loop represents returning to an earlier step, such as correcting data after a failed check or retrying payment. The model must indicate:

- The condition allowing repetition.
- The step to be repeated.
- The loop exit condition.
- Maximum count or time limit, if any.
- States and effects created during prior iterations.

If requirements do not specify a retry limit, record it as a point to clarify. Do not invent a maximum count inside test cases. For operations that can produce financial or data effects, identify the deduplication mechanism before allowing resubmission.

### Parallel processing

Some processes perform multiple tasks concurrently, such as checking credit limits and checking watchlists. The model must indicate which activities can run in parallel, the condition to continue once activities finish, and how to handle when only one branch fails.

If the process requires all branches to succeed, the model must show a synchronization point. If only one branch needs to succeed or branches are independent, describe the corresponding rule. Do not infer synchronization behavior merely from boxes drawn next to each other.

### Roles and swimlanes

Swimlanes group activities by responsible role, department, or system. They help uncover unowned steps, unclear handoffs, or unspecified execution permissions.

For example, the customer submits a request, the system validates data, a staff member approves, and the payment service processes the transaction. Each activity needs an executing actor and appropriate permissions. An automated system operation should not be described as a staff action if responsibilities differ.

## 3. Distinguishing Main Flows, Alternative Branches, and Exceptions

All three path types are important, but they carry different meanings.

| Path type | Meaning | Example |
|---|---|---|
| Main flow (happy path) | Common sequence of activities leading to success when normal conditions hold | Cart is valid, stock available, payment succeeds, and order is confirmed. |
| Alternative branch (alternative flow) | Another valid choice that still satisfies the business goal | Customer selects store pickup instead of home delivery. |
| Exception flow | Handling when conditions fail, operations fail, or incidents interrupt the process | Insufficient stock, payment declined, or payment service unresponsive. |

Not every branch outside the main flow is an error. Choosing a different delivery method is a valid alternative branch. Conversely, lacking approval authority or invalid required data usually leads to an exception or rejection branch.

A good exception branch must describe the outcome and post-incident handling. Drawing an "error" arrow and stopping is not enough to test. You need to know whether the system holds or releases resources, reverses prior effects, what the final state is, what information the user receives, and who must follow up.

### Exception categories to look for

- **Data:** missing required fields, wrong format, out of range, non-existent, or no longer valid.
- **Permissions and policies:** unauthorized user, ineligible record, or business rule violation.
- **Resources:** out of stock, over limit, locked, or resource already consumed.
- **Integrations:** external service rejects, does not respond, returns invalid data, or connection drops.
- **State and timing:** operation invalid for current state, request arriving past deadline, or data modified mid-processing.
- **Integrity:** duplicate submission, concurrent execution, partial recording, or update failure after another effect already completed.

For each exception, determine whether the system rejects immediately, asks the user to fix it, allows retry, routes to manual handling, or performs compensation. Handling must be grounded in confirmed requirements.

## 4. Process for Building a Model from Requirements

### Step 1: Define process scope and objective

Record the starting event, desired outcome, participating objects, and responsibility boundaries. Identify which processes are in scope and which external systems act only as dependencies.

For example, if the scope is "place an order", clarify whether the process ends when the order is saved, when payment succeeds, or when the order is handed over to the carrier. This difference directly affects final states and test cases.

### Step 2: Extract activities and rules

From requirements, user stories, acceptance criteria, and existing processes, list activities, roles, data, events, and rules. Assign identifiers to key rules. Each activity should have inputs and observable outcomes.

### Step 3: Arrange sequence and decision points

Connect activities by before/after relationships. At each decision point, record the condition for every branch. Check whether conditions are complete, mutually exclusive, and determinable from available data.

If a decision has too many combinations, analyze it first with a decision table and then put the main outcomes into the diagram. This keeps the diagram readable while preserving test logic.

### Step 4: Add alternative branches and exceptions

Walk through each activity and ask: what condition prevents the activity from completing? Are there other valid choices? Can it be retried? If it fails after an effect has occurred, how must it be rolled back or compensated?

Inspect integration points, data write points, payment collection points, state change points, and approval steps closely. These are typically where consequences are severe if a flow breaks midway.

### Step 5: Define merge points, loops, and final states

Ensure every branch knows where it continues or ends. For loops, describe entry and exit conditions. For parallel processing, define synchronization conditions. For each endpoint, specify the business state and side effects that occurred.

### Step 6: Review the model with stakeholders

Walk through the model from start to finish along every path. Cross-check with business owners, operations staff, and developers to confirm roles, conditions, order, exceptions, and outcomes. Mark unsubstantiated parts as open questions or assumptions needing confirmation.

### Step 7: Convert paths into test cases

Select paths based on coverage criteria and risk. Each test case must point to the path or rule verified, preconditions, data, actions, expected results, and final state. If a path cannot yet be tested because requirements are ambiguous, document the blocker clearly.

## 5. Example: Online Ordering Process Model

Suppose a store has the following illustrative process:

- The customer submits a cart to place an order.
- The system validates cart data and inventory.
- If the cart is valid and stock is sufficient, the system reserves inventory and requests payment.
- Successful payment leads to order confirmation.
- Declined payment leads to releasing reserved inventory and letting the customer choose how to proceed.
- If the payment service does not respond, the system must query transaction status before resending to avoid double charging.
- If stock is insufficient, the customer can edit the cart or leave the process.

This is an illustrative model for educational purposes. Rules for reservation duration, payment attempt limits, and timeouts must be confirmed in an actual project.

### Flow diagram

~~~mermaid
flowchart TD
    A([Start]) --> B[Customer submits cart]
    B --> C{Cart valid?}
    C -- No --> D[Display error and request fix]
    D --> E{Edit cart?}
    E -- Yes --> B
    E -- No --> Z1([End: customer leaves flow])
    C -- Yes --> F[Check inventory]
    F --> G{Sufficient stock?}
    G -- No --> H[Notify insufficient items]
    H --> I{Edit cart?}
    I -- Yes --> B
    I -- No --> Z1
    G -- Yes --> J[Reserve inventory]
    J --> K[Request payment]
    K --> L{Payment result?}
    L -- Success --> M[Create confirmed order]
    M --> N[Send confirmation to customer]
    N --> Z2([End: order confirmed])
    L -- Declined --> O[Release reserved inventory]
    O --> P{Customer wants another method?}
    P -- Yes --> Q[Select payment method]
    Q --> F
    P -- No --> R[Close failed payment flow]
    R --> Z3([End: no confirmed order])
    L -- Unknown or timed out --> S[Query transaction status]
    S --> T{Payment recorded?}
    T -- Yes --> M
    T -- Not paid --> U{Safe to resend?}
    U -- Yes --> K
    U -- No --> V[Route to reconciliation]
    V --> Z4([End: awaiting reconciliation])
~~~

The diagram has a main flow from a valid cart to order confirmation. Options to edit the cart and pick another payment method are alternative branches. Invalid cart, insufficient stock, and declined payment are exception handling branches. Unknown payment outcome has its own path because the system cannot yet conclude the transaction failed.

A crucial point in the example is not resending a payment request immediately after a timeout. The service may have already processed the transaction while the response was lost. The system needs to check status or reconcile before deciding to resend. Otherwise, a single operation could cause two charges.

### Branch description table

| Branch | Condition | Behavior to test | Final outcome or next step |
|---|---|---|---|
| FL-01: Success | Cart valid, sufficient stock, payment succeeds | Reserve stock, record payment, create order, and send confirmation | Order confirmed |
| FL-02: Fix data | Cart invalid and customer chooses to edit | Show appropriate error, allow edit, and re-validate | Return to submit cart step |
| FL-03: Out of stock | Insufficient inventory | Notify missing items and allow edit or exit | Return or end |
| FL-04: Payment declined | Service returns explicit decline | Release reserved stock, allow choosing another method or stopping | Retry per choice or end |
| FL-05: Unknown result | Timeout or no response received | Query transaction before deciding to retry | Confirm, safely retry, or reconcile |

### From branches to test cases

| Test ID | Path | Data and actions | Expected result |
|---|---|---|---|
| TC-FL-01 | FL-01 | Valid cart, sufficient stock, payment succeeds | One order confirmed; state and payment info consistent; customer receives notification. |
| TC-FL-02 | FL-02 | Missing required field, customer fixes to valid data and resubmits | Error clearly indicated; corrected data accepted; process continues validation. |
| TC-FL-03 | FL-03 | Requested quantity exceeds inventory | System does not confirm order; notifies missing items; does not reserve beyond available stock. |
| TC-FL-04 | FL-04 | Payment service returns declined result | Reserved stock is released per rules; no successful payment recorded; customer has next choice. |
| TC-FL-05 | FL-05 | Payment request times out while transaction was recorded at the service | System looks up transaction and confirms order once; does not send duplicate charge request. |
| TC-FL-06 | FL-05 | Timeout and lookup confirms no payment yet | Resend only when safety conditions hold; if uncertain, route to reconciliation and keep appropriate state. |
| TC-FL-07 | FL-04 | Payment declined, customer chooses another method | System re-checks inventory and successfully reserves stock before sending the new payment request. |

These test cases can only be executed consistently when the project specifies how transaction lookup works, criteria for "safe to resend", inventory reservation policy, and order state during reconciliation. If those details are absent from requirements, record clarification questions rather than inventing expected results.

## 6. From Model to Test Coverage Criteria

No single coverage level fits every model. Choose criteria based on flow complexity, failure consequences, and testing resources.

### Activity node coverage

Every activity in scope is executed at least once. This criterion helps spot untested activities, though it does not guarantee all decision branches are traversed.

### Branch or edge coverage

Every transition edge in the model is traversed at least once. For a decision with two outcomes, test cases are needed for both outcomes. Branch coverage generally catches condition bugs better than activity coverage.

### Decision outcome coverage

Every outcome of each decision condition is tested. For compound decisions like A and B, consider testing each condition that can change the outcome, rather than testing only one all-true combination and one all-false combination. Decision tables or independent-condition criteria can help.

### Path coverage

A path is a sequence of activities and branches from a start point to an end point. Full path coverage is feasible only for small models without loops or with a bounded number of combinations. When loops exist, cap iterations per requirements or pick representative cases such as zero iterations, one iteration, and at the specified limit.

### Exception and recovery coverage

Test every significant exception type, final outcome, and compensating effect. Do not test error messages alone. For example, when payment is declined, verify that reserved inventory is released, order state is not confirmed, and no unintended successful charge occurred.

### Risk-based prioritization

When a model has many paths, prioritize paths with high likelihood and severe failure consequences: charging money, authorization, sensitive data, irreversible state changes, concurrency, or external integrations. Document clearly if a low-risk branch is tested at a lower level.

| Criterion | Evaluation question | Limitation to remember |
|---|---|---|
| Node coverage | Is every activity executed? | May miss decision outcomes. |
| Branch coverage | Is every transition outcome traversed? | May not cover all condition combinations. |
| Condition coverage | Is every condition able to alter the decision tested? | Requires clearly defined conditions and logical relationships. |
| Path coverage | Are critical activity sequences tested? | Number of paths grows rapidly with many branches and loops. |
| Exception coverage | Are failures, recovery, and final states tested? | Requires identifying side effects and compensation methods. |

## 7. Checking Model Quality

A useful model must align with requirements, be clear enough to test, and remain maintainable as business logic evolves. Before using a model to create test cases, verify the following:

- **Scope:** start point, endpoints, and system boundaries are clear.
- **Roles:** every activity has an owner or responsible system.
- **Sequence:** before/after dependencies and synchronization points do not conflict.
- **Decisions:** every branch has explicit, testable conditions without omitting valid outcomes.
- **Merges:** branches rejoin only when continuation conditions have been satisfied.
- **Loops:** loop conditions, exit conditions, and limits (if specified) are present.
- **Exceptions:** data, permission, resource, integration, and state errors have been considered.
- **Recovery:** rules exist for retries, rollbacks, compensation, or manual handling when needed.
- **Endpoints:** each path has a clear final outcome or state.
- **Traceability:** important activities and branches link to requirements, rules, and test cases.

### Signs of a weak model

| Sign | Consequence | How to improve |
|---|---|---|
| Branches labeled only "Yes/No" without stating the condition | Readers do not know which data determines the branch | Write the specific condition on each branch. |
| A path fails to reach an endpoint or next step | Scenario outcome cannot be determined | Add a continuation, endpoint, or explicit waiting state. |
| Exception branches only show a message | Data and resource effects are missed | Describe state, rollback, retry, and notification. |
| Loop has no exit condition | Risk of infinite loops or indeterminate tests | Define exit conditions and limits per requirements. |
| One activity bundles multiple responsibilities | Hard to pinpoint which step failed and who owns it | Split activities by responsibility or verifiable outcome. |
| Diagram has too many UI details | Hard to see business logic | Keep appropriate abstraction and move secondary details to notes. |
| Rule sources are not recorded | Hard to verify or update the model | Attach requirement IDs, versions, and owners. |

## 8. Maintaining Models and Traceability

Models are part of requirement and test design documentation, so they must be updated whenever policies, roles, integrations, or business states change. A change to one branch can affect multiple paths, test cases, test data, and expected results.

Maintain bidirectional links:

| Artifact | Required link |
|---|---|
| Requirement or rule | Activity, decision, or branch ID in the model |
| Activity or branch | Source requirement and test cases checking the path |
| Test case | Path, conditions, and final outcome verified |
| Discovered defect | Affected test cases, branches, and rules |

When updating a model:

1. Record the requirement and change version.
2. Identify affected activities, decisions, branches, and endpoints.
3. Find directly linked test cases and dependent paths.
4. Re-evaluate data, preconditions, expected results, and priorities.
5. Update test statuses and preserve the decision trail.

Do not delete old branches or test cases without preserving history per project governance. Historical trails help explain why behavior changed and support investigating defects in earlier releases.

## 9. Checklist Before Test Case Design

- [ ] Start point, scope, and end outcomes are defined.
- [ ] Activities have clear names and responsible owners.
- [ ] Every decision node has specific guard conditions.
- [ ] Valid alternative branches are distinguished from exception branches.
- [ ] Important branches all have continuation paths or end outcomes.
- [ ] Loops have entry conditions, exit conditions, and limits where specified.
- [ ] Integrations, concurrency, timeouts, and retries are considered.
- [ ] Exceptions have clear recovery, compensation, or routing handling.
- [ ] Final state and data effects of each path are clear.
- [ ] Coverage criteria aligned with risk are selected.
- [ ] Each test case traces back to the relevant branch and requirement.
- [ ] Ambiguities are logged for confirmation before finalizing expected results.

## Conclusion

Business flow models clarify how a process operates across activities, decisions, and outcomes. When a model includes main flows, alternative branches, exceptions, and recovery, the test team can select paths on solid grounds, verify final states, and evaluate coverage by risk. Linking models to requirements and test cases keeps change impact under control when processes evolve.
