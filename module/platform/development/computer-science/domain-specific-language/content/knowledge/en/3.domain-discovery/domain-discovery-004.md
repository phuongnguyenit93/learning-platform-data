# Workflows in Domain-Specific Languages (DSL)

In a business or technical domain, work typically proceeds through an ordered sequence of steps with conditions and outcomes. For example, order processing may move from intake, payment check, and fulfillment preparation to delivery; support ticket handling may include intake, triage, assignment, resolution, and ticket closure. Such a connected chain of activities is called a **workflow**.

In Domain-Specific Language (DSL) design, workflows provide a way to describe domain processes using concepts that users understand. A DSL can allow declaring steps, transition conditions, responsible people or systems, input data, events, and actions to execute. As a result, processes can be read, validated, modified, and executed by an appropriate processor.

A workflow is not merely a sequential list of commands. It also describes object states, conditions deciding paths, events that advance the process, and how the system handles errors or exception cases.

## 1. What Is a Workflow?

A **workflow** is a model describing how a piece of work is carried out from a starting point to one or more outcomes. A workflow typically consists of activities, ordering or dependencies among them, branching conditions, participating roles, and data passed between steps.

For example, a leave request approval workflow might include:

1. Employee submits a request.
2. System checks remaining leave balance.
3. Manager reviews the request.
4. If approved, the system records the leave schedule.
5. If rejected, the system saves the reason and notifies the employee.
6. The workflow ends.

A workflow describes both the approved and rejected branches. Recording only a list of activities without showing the rejection branch is an incomplete description.

A workflow can be:

- **Sequential:** the next step begins once the previous step completes.
- **Conditional:** selects a branch depending on data or outcomes.
- **Parallel:** multiple independent steps execute concurrently.
- **Event-waiting:** the process pauses until receiving a signal such as payment confirmation.
- **Iterative:** loops back to a step when revisions or retries are needed.
- **Time-bounded:** a step must complete within a specified time window.

Workflows can be executed by humans, software, devices, or a coordination of multiple actors.

## 2. Distinguishing Workflow, Process, and Task

These terms are often used closely together but emphasize different aspects.

- **Process:** a collection of activities and rules that produce an outcome within a domain. Process generally refers to the overall way a type of work is operated.
- **Workflow:** the way activities are arranged, triggered, and connected during the execution of a process.
- **Task:** a concrete unit of work that needs to be completed, such as verifying an address or calculating shipping fees.
- **Activity:** a meaningful action or group of work in a process model. One activity may comprise multiple smaller tasks.
- **Case:** a single application of the process to a specific object, such as one order or one refund request.
- **Instance:** a specific execution run of a workflow according to its configured definition.

For example, "online order processing" is a process. The workflow describes the path from order receipt to delivery or cancellation. The task "confirm inventory" is a concrete piece of work within the workflow. Order A102 is a case; the process run handling order A102 is a workflow instance.

Distinguishing these concepts helps determine whether the DSL needs to describe a process definition, an individual step, or the data of a single execution run.

## 3. Core Components of a Workflow

### 3.1. Trigger

A **trigger** is a condition or event that causes a workflow to start, or causes part of a workflow to activate.

Examples:

- Customer submits an order.
- A payment is confirmed.
- System clock reaches the scheduled report run time.
- Employee clicks the submit request button.
- A service emits an event that inventory dropped below threshold.

Triggers determine when the process needs to react. A DSL should specify whether a trigger is an external event, a schedule, a user action, or a data condition.

### 3.2. Step

A **step** is a unit with a position and purpose in a workflow. A step can perform an action, wait for a user, invoke a service, or check a condition.

Examples in an order workflow:

- `ValidateOrder`: check order data.
- `ReserveInventory`: hold stock in the warehouse.
- `ChargePayment`: collect payment.
- `ArrangeDelivery`: create a delivery request.

Step names should clearly describe the outcome or action. Generic names like `Step1` or `Step2` make workflows hard to read and difficult to troubleshoot during operations.

### 3.3. Transition

A **transition** is a relationship indicating that the workflow moves from one step or state to another when appropriate conditions are met.

Examples:

- After order validation succeeds, transition to holding inventory.
- If stock is insufficient, transition to awaiting replenishment or reject the order.
- After payment succeeds, transition to preparing delivery.

A transition typically has a source, a target, and optionally a condition or triggering event.

### 3.4. State

A **state** describes the current condition of an object or process at a given point in time.

For example, an order can be in states such as:

- `Draft`: draft version.
- `Submitted`: submitted.
- `AwaitingPayment`: awaiting payment.
- `Paid`: paid.
- `Processing`: in progress.
- `Shipped`: dispatched.
- `Delivered`: delivered.
- `Cancelled`: cancelled.

State answers the question "what condition is the object currently in?" Step answers "what work is currently being performed?" The two concepts are related but not identical. A step can move an object from one state to another.

### 3.5. Actor

An **actor** is a person, role, system, or component responsible for executing a step or participating in a workflow.

Examples:

- `Customer`: customer.
- `SalesAgent`: sales staff.
- `Manager`: approving manager.
- `PaymentService`: payment service.
- `WarehouseSystem`: warehouse system.

Actors clarify responsibilities and permissions. For steps requiring human approval, a DSL can specify an authorized role rather than tying it to a specific individual.

### 3.6. Workflow Data

Workflows typically receive input data, produce intermediate data, and yield outputs. Data may include order details, requester, amount, payment status, approval decisions, and timestamps.

The DSL should clarify:

- What data is supplied when the workflow starts?
- Which steps read or update data?
- Which values are passed to subsequent steps?
- Which data is required, optional, or present only in one branch?
- Who is allowed to read or modify the data?

Explicit data modeling helps prevent a step from referencing a field not yet created or relying on an invalid value.

## 4. Conditions, Events, and Actions

### Condition

A **condition** is a Boolean expression or rule determining whether a path is chosen.

Example:

```text
order.total >= 500000
```

If the condition is true, the workflow may require manager approval. If false, the order may follow the standard flow.

A condition needs clear semantics regarding data types, null values, time zones, units of measurement, and how multiple expressions combine. For instance, comparing money requires consistent currency units; comparing datetimes requires specifying time zones.

### Event

An **event** is information indicating that something occurred at a point in time, such as `PaymentConfirmed`, `OrderCancelled`, or `InventoryRestocked`.

Events often trigger the next step or cause a state change. Unlike a condition, which is an expression evaluated over data, an event signifies a fact that has occurred. An event can carry payload data such as order ID, amount, and occurrence timestamp.

### Action

An **action** is an operation executed when a step runs or when a condition is satisfied. Examples:

- Send a confirmation email.
- Reserve an amount of stock in inventory.
- Generate an invoice.
- Update order status.
- Call a payment service.

Actions can mutate external systems. Therefore, when designing a DSL, specify how many times an action can be invoked, how results are recorded, and how failures are handled.

### Guard

A **guard** is a condition that must hold true for a transition to be permitted. Guards are typically attached directly to transition edges in a workflow model.

For example, the transition from `AwaitingPayment` to `Paid` is permitted only when a `PaymentConfirmed` event is valid and the received amount matches the required payment amount.

Guards control path validity. They help prevent workflows from transitioning into unauthorized states.

## 5. Representing Workflows as Graphs

A workflow can be represented as a directed graph:

- **Node:** represents a step, state, event, or decision point.
- **Edge:** represents a transition or dependency relationship between nodes.
- **Start node:** entry point.
- **End node:** termination point.
- **Decision node:** branch selection point.
- **Join node:** synchronization point for parallel branches.

Graphs make paths, branches, loops, and dependencies visible. A simple linear workflow can be a chain of nodes; a complex workflow may have many branches and multiple synchronization points.

Example order processing workflow:

```mermaid
flowchart TD
    A["Receive order"] --> B["Validate data"]
    B --> C{"Order valid?"}
    C -- "No" --> D["Reject order"]
    C -- "Yes" --> E["Check inventory"]
    E --> F{"Enough stock?"}
    F -- "No" --> G["Notify out of stock"]
    F -- "Yes" --> H["Request payment"]
    H --> I{"Payment successful?"}
    I -- "No" --> J["Await payment or cancel"]
    I -- "Yes" --> K["Prepare delivery"]
    K --> L["Hand off to carrier"]
    D --> M["End"]
    G --> M
    J --> M
    L --> M
```

This diagram is only a conceptual example. In a real system, the "await payment" branch can pause to wait for an event, have a timeout, and resume later.

## 6. Control-Flow Patterns

### 6.1. Sequence

Steps are executed in order. The next step starts only after the previous step completes.

```text
ReceiveOrder -> ValidateOrder -> ReserveStock -> ConfirmOrder
```

Sequence fits when steps depend on outputs of prior steps. Without dependencies, forcing all steps to run sequentially can increase processing time.

### 6.2. Branching

The workflow chooses one of several paths based on a condition or outcome.

```text
if payment.status == "SUCCESS":
    continue_to_fulfillment
else:
    wait_for_payment_or_cancel
```

The DSL must specify branch evaluation order, behavior when no branch matches, and handling when multiple conditions hold simultaneously. A default branch can ensure every case has a path.

### 6.3. Parallel Execution

Multiple independent branches can run concurrently. For example, after an order is confirmed, the system can simultaneously send a customer email and record analytics data.

Note that branches may finish at different times. If a subsequent step needs results from all branches, the workflow needs a synchronization point (**join**).

### 6.4. Join

A **join** is a point that merges or synchronizes branches. Join rules may require:

- Waiting for all branches to finish.
- Requiring only one branch to finish.
- Waiting for a specific count or percentage of branches.
- Proceeding once a result meets a condition.

Join rules directly affect correctness. If a workflow waits for all branches but one branch cannot finish, the process can hang without timeouts or error handling.

### 6.5. Loop

A workflow can repeat a step or group of steps. For example, the system sends payment reminders up to three times, or asks the user to revise a record until valid.

Continuation conditions, stopping conditions, and iteration limits must be defined. A loop without a termination condition can cause the workflow to run indefinitely.

### 6.6. Wait

A wait step pauses the workflow until an event, timestamp, or condition appears.

For example, after sending a payment request, the system waits for the `PaymentConfirmed` event. The workflow can persist its state and resume when the event arrives, rather than holding an active execution thread continuously.

## 7. State Models and Workflow Lifecycle

A workflow typically has its own lifecycle, such as:

- **Created:** instance has been created.
- **Running:** currently executing.
- **Waiting:** paused waiting for an event, time, or human handler.
- **Completed:** finished successfully.
- **Failed:** terminated due to an unrecoverable error.
- **Cancelled:** cancelled per request or rule.
- **TimedOut:** exceeded allowed duration.

Distinguish the state of the workflow instance from the business state of the domain object. For instance, an order processing workflow may be `Completed` while the order has state `Delivered`. A workflow being `Failed` does not necessarily mean the business object must have state `Failed`; the system might keep the order in `Processing` for staff to handle further.

A good state model specifies:

1. Allowed states.
2. Start state and end states.
3. Valid transitions.
4. Guards or events required for each transition.
5. Actions associated with entering or leaving a state.
6. How unexpected states are handled.

## 8. Orchestration and Choreography

These are two ways to organize coordination across multiple components in a process.

### Orchestration

A central **orchestrator** decides the next step, invokes services or actors, tracks results, and controls the overall flow.

For example, `OrderWorkflow` calls `InventoryService` to reserve stock, then calls `PaymentService` to collect payment, and finally calls `DeliveryService` to create a shipment.

The advantage of orchestration is centralized control flow, making ordering and overall status easy to observe. In return, the orchestrator becomes a critical component that must be designed for fault tolerance and scalability.

### Choreography

Components coordinate by publishing and receiving events. Each component reacts to relevant events and performs its own part of the work.

For example:

1. `OrderService` emits `OrderCreated`.
2. `InventoryService` receives the event and reserves stock.
3. When reservation succeeds, `InventoryService` emits `InventoryReserved`.
4. `PaymentService` receives the event and processes payment.
5. When payment succeeds, `PaymentService` emits `PaymentConfirmed`.

Choreography reduces dependence on a central coordinator, but the overall flow can be harder to see because logic is distributed across many components. The system needs event correlation tracking, duplicate-event handling, and detection of stalled processes.

| Criterion | Orchestration | Choreography |
|---|---|---|
| Control | Central orchestrator | Components reacting to events |
| Flow observability | Usually more centralized | Requires stitching info across components |
| Coupling | Components depend on orchestrator | Components depend on event contracts |
| Best suited for | Processes needing strict order and global state control | Event-driven systems, loosely coupled services |
| Challenges | Orchestrator reliability and scalability | Distributed event tracing, correlation, and handling |

Both approaches can be combined within the same system.

## 9. Error Handling, Retries, and Compensation

Real-world workflows must account for network failures, external service errors, invalid data, unresponsive users, or unavailable resources.

### Error Handling

The DSL should distinguish recoverable errors from non-recoverable errors. For example, temporary connection errors can be retried; malformed order data may require correction; a declined payment may lead to an alternative branch.

A step can declare:

- Types of errors that may occur.
- Handling branch when an error arises.
- Whether to retry.
- Information to log.
- Termination conditions or escalation to a human handler.

### Retry

**Retry** means re-executing a step after failure. Attempt counts and wait intervals must be bounded.

Common strategies include:

- **Fixed delay:** wait a constant interval between attempts.
- **Exponential backoff:** progressively increase wait time after each failure.
- **Retry with jitter:** add randomness to wait times to avoid many clients retrying simultaneously.

Not every error should be retried. Retrying an unsafe operation can create duplicate transactions or send duplicate notifications.

### Idempotency

An operation is **idempotent** when executing it multiple times with the same request produces the same business effect as executing it once.

For example, setting an order status to `Delivered` can be designed to be idempotent. By contrast, adding 100,000 VND to an account balance is typically not idempotent without duplicate-prevention mechanisms.

For steps that may be resent due to timeouts or duplicate events, the DSL or runtime should support idempotency keys, unique request IDs, or pre-execution state checks.

### Timeout

A **timeout** defines the maximum duration a step or entire workflow is allowed to wait. When exceeded, the runtime triggers a timeout branch, retries, or cancels per policy.

For example, if a customer does not complete payment within 30 minutes, the workflow can move the order to `PaymentExpired`.

### Compensation

In a multi-step workflow, previously completed actions may need to be compensated if a subsequent step fails. **Compensation** is a business operation intended to bring the system back to a consistent state per policy.

For example, an ordering process reserved inventory, but payment cannot be completed. The system can invoke `ReleaseInventory` to free the held stock.

Compensation does not necessarily restore the exact previous physical state. For instance, a sent email cannot be unsent; the system can only send a correction notice or record a cancellation event.

## 10. Workflow DSL: Describing Processes in Domain Language

A **Workflow DSL** is a DSL with constructs and vocabulary tailored to describing workflows. Depending on its purpose, the language may declare:

- Workflow name and start event.
- Input and output data.
- Steps and executing actors.
- Conditions and transitions.
- Parallel branches, joins, loops, and waits.
- Retry, timeout, and error-handling policies.
- States, logs, and tracking metadata.

A workflow DSL can be an external DSL with its own syntax, or an embedded DSL built on a host language like Kotlin, Java, or Python. What matters is that constructs are organized around the domain's workflow concepts.

Hypothetical example:

```text
workflow OrderFulfillment {
    input order

    start when OrderSubmitted

    step validate:
        action ValidateOrder(order)
        on success -> check_stock
        on failure -> reject

    step check_stock:
        action ReserveInventory(order.items)
        on success -> charge_payment
        on out_of_stock -> wait_for_restock

    step charge_payment:
        action ChargePayment(order.payment)
        retry 3 times with exponential_backoff
        on success -> prepare_delivery
        on failure -> release_inventory

    step prepare_delivery:
        action CreateShipment(order)
        on success -> completed

    step release_inventory:
        action ReleaseInventory(order.items)
        then -> payment_failed

    end completed
    end rejected
    end payment_failed
}
```

This is illustrative syntax to explain the idea, not the syntax of a specific product or framework. A real DSL needs grammar and semantics clearly defining the meaning of every construct.

In the example:

- `workflow` declares a process.
- `input` specifies input data.
- `start when` indicates the trigger.
- `step` declares a step.
- `action` specifies the operation.
- `on success` and `on failure` describe transition paths.
- `retry` describes the retry policy.
- `end` declares terminal outcomes.

## 11. From Workflow DSL to Execution

A system supporting a workflow DSL typically includes the following processing components:

1. **Source definition:** workflow text or configuration written by users.
2. **Lexical analysis and parsing:** recognize tokens, check grammar, and build an AST or workflow model.
3. **Semantic validation:** check step names, triggers, actors, data, types, transitions, and terminal states.
4. **Workflow planning:** construct a dependency graph or execution plan.
5. **Runtime engine:** create instances, track states, trigger steps, and handle events.
6. **Integration layer:** connect to services, databases, queues, or user interfaces.
7. **Observability:** store histories, logs, metrics, and traces so operators understand where a process went.

High-level flow:

```mermaid
flowchart TD
    A["Workflow DSL source"] --> B["Lexer / Parser"]
    B --> C["AST or Workflow Model"]
    C --> D["Semantic Validation"]
    D --> E{"Definition valid?"}
    E -- "No" --> F["Report design errors"]
    E -- "Yes" --> G["Workflow Runtime"]
    G --> H["Create Workflow Instance"]
    H --> I["Trigger Step / Wait for Event"]
    I --> J["Invoke Actor or Service"]
    J --> K["Update State and History"]
    K --> L{"Finished?"}
    L -- "No" --> I
    L -- "Yes" --> M["Result and reports"]
```

A workflow definition and a workflow instance are two different things. The definition describes a reusable process; the instance stores the progress of a single run, including data, state, history, and outcome.

## 12. Analysis Example: Leave Request Approval Workflow

Suppose an organization wants to describe its leave request process in a DSL. A user submits the number of leave days and date range. The system checks leave balance, then routes the request to a manager if valid.

### Identifying Domain and Roles

- **Domain:** leave request management.
- **Main objects:** `LeaveRequest`, `Employee`, `Manager`, `LeaveBalance`.
- **Actors:** `Employee`, `LeaveService`, `Manager`.
- **Data:** start date, end date, requested days, leave balance, reason.
- **Trigger:** `LeaveRequestSubmitted`.

### Identifying Steps and States

Steps:

1. `ReceiveRequest`: receive the request.
2. `ValidateDates`: check the date range.
3. `CheckBalance`: check leave balance.
4. `ManagerApproval`: wait for manager decision.
5. `RecordLeave`: record leave days.
6. `NotifyEmployee`: notify outcome.

Request states:

- `Submitted`.
- `Invalid`.
- `AwaitingApproval`.
- `Approved`.
- `Rejected`.
- `Recorded`.

### Identifying Transitions

- `Submitted` → `Invalid` if leave dates are invalid.
- `Submitted` → `AwaitingApproval` if data and balance are valid.
- `AwaitingApproval` → `Approved` if manager approves.
- `AwaitingApproval` → `Rejected` if manager rejects.
- `Approved` → `Recorded` after the system records the leave schedule.

### Hypothetical DSL Description

```text
workflow LeaveApproval {
    input request

    start when LeaveRequestSubmitted

    step validate:
        action ValidateDates(request)
        on valid -> check_balance
        on invalid -> rejected

    step check_balance:
        action CheckLeaveBalance(request.employee, request.days)
        on sufficient -> manager_approval
        on insufficient -> rejected

    step manager_approval:
        actor Manager
        wait for ApprovalDecision
        on approved -> record_leave
        on rejected -> rejected
        timeout 5 days -> escalate

    step record_leave:
        action RecordLeave(request)
        then -> approved

    end approved
    end rejected
}
```

The description above clarifies conditions and responsibilities at each step. It also shows how a workflow can wait for user response and include a timeout to avoid requests hanging indefinitely. In real implementation, escalation rules, approval authority, work calendars, public holidays, and handling leave balance changes while waiting would also need to be defined.

## 13. Checking Workflow Correctness

Before putting a workflow into production, check both structure and business rules. This is design verification and testing, not merely syntax checking.

### Structural Checks

- Is there a valid start point?
- Do referenced steps and transitions exist?
- Is there a path to a terminal state?
- Are any steps unreachable or unable to complete?
- Are there loops without exit conditions?
- Do parallel branches have valid synchronization points?

### Semantic Checks

- Does the actor have permission to execute the step?
- Is input data complete and well-typed?
- Can guards be evaluated in all cases?
- Do transitions violate business state rules?
- Are actions safe when re-executed?
- Are there policies for timeouts, errors, and duplicate events?

### Scenario-Based Testing

Important paths should be tested:

- Normal happy path.
- Invalid input data.
- A condition selecting a different branch.
- External service failure.
- Late or duplicate events.
- Handler unresponsive before timeout.
- Workflow cancelled mid-way.
- One step completed while the next step fails.

A workflow can be syntactically valid yet wrong in business logic. For instance, a process allowing delivery before payment is confirmed might violate system policy. Therefore, domain experts must confirm both paths and outcomes.

## 14. Monitoring and Operating Workflows

When workflows run in a real environment, operators need to know where an instance is, which steps are slow, what errors occur, and who is responsible for handling them.

Important concepts:

- **Workflow history:** history of events and steps that occurred.
- **Execution log:** technical log of runtime and service operations.
- **Correlation ID:** identifier used to link logs, events, and requests belonging to the same workflow instance.
- **Trace:** trace showing which services and processing steps a request traversed.
- **Metric:** aggregated figures such as completion time, waiting instance count, and failure rate.
- **Audit trail:** auditable history of actions, performers, and significant changes.

This information supports root-cause analysis when a workflow hangs or takes the wrong branch. For workflows involving business decisions, an audit trail also helps explain why a request was approved, rejected, or escalated.

## 15. Design Principles for Workflow DSLs

A useful workflow DSL balances expressiveness and comprehensibility.

**Use domain vocabulary.** Step, state, and event names should reflect how people in the domain refer to the work. For example, `ApproveLeaveRequest` is clearer than `ExecuteStep4`.

**Separate definition from execution data.** A workflow definition describes the process; an instance holds data and progress for one run. This distinction lets one definition serve many cases.

**Declare transitions explicitly.** Every path should have a defined condition, event, or outcome. Avoid implicit transitions that make it hard for readers to predict the next step.

**Clarify terminal states.** A workflow should define terminal outcomes such as `completed`, `rejected`, `cancelled`, or `failed`. These states carry distinct business and operational meanings.

**Design for errors upfront.** Every step that can fail needs an appropriate policy: retry, timeout, compensation, escalation to human handling, or controlled termination.

**Keep actions observable.** Action names, inputs, outputs, and errors should be recorded so operators understand what occurred.

**Specify parallelism and loop semantics.** The DSL must clearly define join conditions, loop limits, and how failures in one branch are handled.

**Enforce permissions.** Approval steps, sensitive data changes, or transaction execution must specify actors and permitted authority.

**Manage versions.** When a workflow definition changes, running instances need a compatibility policy—continuing on the old version, migrating, or stopping cleanly.

## 16. Common Misconceptions

**Treating a workflow as just a task list.** A task list does not fully express conditional branches, events, loops, states, synchronization, and errors. A workflow describes control relationships among pieces of work.

**Equating step with state.** A step is a unit of work; a state is the condition of an object or process. A step can change a state, but the two concepts answer different questions.

**Assuming all steps run sequentially.** A workflow can have parallel branches, event-waiting steps, loops, and synchronization points. Represent actual dependencies rather than assuming everything is sequential.

**Assuming events and conditions are the same.** An event notifies that something happened; a condition is an expression evaluated to choose a path. An event can alter data such that a condition becomes true.

**Assuming retries are always safe.** If an action is not idempotent, retrying can create duplicate transactions or side effects. Duplicate-prevention or compensation mechanisms are needed.

**Assuming error termination means the system is restored.** A workflow may halt while prior actions remain in effect. Compensation policies or manual handling are needed if required by the business.

**Confusing workflow definition with instance.** A definition is a reusable specification; an instance is a specific run with its own state and data.

## 17. Process for Analyzing a Workflow in a Domain

When surveying a process to design a DSL, you can follow these steps:

1. **Identify goal:** what outcome does the process produce and what condition counts as complete?
2. **Define boundaries:** what event starts the workflow and where does it end?
3. **Identify objects:** which entities, data, and states participate?
4. **Identify actors:** who or which system executes each activity?
5. **List steps:** break the process into units with clear purposes.
6. **Connect transitions:** describe order, conditions, events, and choice branches.
7. **Identify waits and parallelism:** find dependent, independent, or synchronization steps.
8. **Describe exceptions:** record errors, timeouts, retries, cancellations, and compensation.
9. **Choose representation:** decide whether the DSL needs sequential syntax, graph declarations, decision tables, or a hybrid structure.
10. **Confirm with domain experts:** verify that normal and exception paths accurately reflect business logic.
11. **Test:** use real cases to validate the workflow definition and runtime behavior.

Do not start by picking syntax before understanding the process. Syntax should reflect concepts and relationships that genuinely exist in the domain.

## 18. Self-Check Questions

1. What is a workflow and how does it differ from a process?
2. Distinguish step, task, activity, and state using an order processing example.
3. What roles do trigger, event, condition, and guard play?
4. What does a transition describe in a workflow?
5. Why might a workflow need a decision node and a join node?
6. When should steps execute in parallel? When is synchronization needed?
7. How do orchestration and choreography differ?
8. What situations do retry, timeout, and compensation address?
9. Why is idempotency important when a workflow can resend an action?
10. How does a workflow definition differ from a workflow instance?
11. What components should a workflow DSL declare to describe an approval process?
12. Model a real-world process using triggers, steps, states, transitions, actors, and error branches.

Being able to answer these questions equips the learner to read a workflow, recognize its components, and analyze how work moves across steps. This forms the basis for designing a DSL that expresses domain processes clearly, verifiably, and executably.
