# Automated Tasks

## 1. What is an automated task in a process DSL?

In a Domain-Specific Language (DSL) used to describe processes, an **automated task** is a unit of work executed by the system according to declared definitions and triggering conditions. A task can run when the process reaches a step, when an event occurs, on a schedule, when data changes, or when a dependent task completes.

For example, an order processing workflow:

~~~text
process "Order fulfillment"
  task ValidateOrder
  task ReserveInventory
  task ChargePayment
  task SendConfirmation
~~~

The designer describes the work to be done; the runtime is responsible for scheduling, supplying data, executing, tracking state, and handling errors.

An automated task can validate or transform data, call services/APIs, generate documents, send notifications, update business state, run an authorized program, enqueue a message, or launch a subprocess.

Automated tasks differ from manual user actions. An approval-waiting step may require a user to act, while a task sending an email after approval can run automatically.

A good process DSL needs to clearly specify what a task does, when it runs, what data it receives, what output it produces, what it depends on, and how to handle success, failure, or cancellation.

## 2. Distinguishing task, process, workflow, and job

These terms are often used closely together, yet have different scopes.

| Concept | Meaning | Example |
|---|---|---|
| Task | A unit of work | Validate shipping address |
| Process | A business process consisting of multiple steps | Order fulfillment |
| Workflow | Description of flow and control relationships | Validate → Reserve → Charge |
| Job | A specific run or execution request | Run revenue report on the 15th |
| Worker | Component that executes tasks/jobs | Worker processing messages in a queue |
| Scheduler | Component that decides when work runs | Sync data every hour |

A single task definition can be used many times. Each execution creates a task instance or job instance with its own input, state, timestamp, and result.

~~~text
Task definition: GenerateInvoice

Instance A:
  orderId = ORD-100
  status = COMPLETED

Instance B:
  orderId = ORD-101
  status = RUNNING
~~~

Do not conflate a task definition with a specific execution run. Separating the two concepts enables history tracking, retries, and parallel execution.

## 3. General model of an automated task

A task definition can include:

~~~text
task "GenerateInvoice" {
  input:
    orderId: OrderId

  trigger:
    on process.step("PaymentConfirmed").completed

  execute:
    invoiceService.generate(orderId)

  output:
    invoiceId: InvoiceId

  timeout: 30 seconds
  retry:
    maximumAttempts: 3
}
~~~

This is illustrative syntax. Key concepts include:

- **Identity:** stable ID and name.
- **Input:** data the task needs.
- **Trigger:** event or condition that starts it.
- **Execution:** handler or action invoked.
- **Output:** result produced by the task.
- **Dependencies:** tasks that must finish beforehand.
- **Policy:** timeout, retry, concurrency, and failure behavior.
- **Lifecycle:** state and start/end timestamps.
- **Observability:** logs, metrics, traces, and audits.

A task definition should declare enough information for the runtime to execute without guessing critical business rules.

## 4. Task identification and description

### 4.1 Task ID

A task ID is a stable identifier used in dependencies, logs, history, and administration.

~~~text
task id: order.generate-invoice
name: "Generate invoice"
~~~

The ID should be unique within its defined scope, such as a process package or namespace. Do not use display labels as keys if labels can change or be localized.

### 4.2 Description, owner, and version

Description explains the purpose, business conditions, and expected outcome. Metadata can include business group, owning team, effective date, version, management source, and audit tags.

### 4.3 Task type

Tasks can be categorized as:

- Automated task: runs automatically.
- User task: waits for a user to act.
- Service task: invokes a service.
- Script task: runs a controlled script.
- Timer task: waits until a point in time or duration.
- Event task: reacts to an event.
- Subprocess task: launches a child process.

Type names depend on the DSL and engine. Semantics must be defined rather than relying solely on labels.

## 5. Triggers and launch conditions

A trigger specifies when a task becomes eligible to start.

### 5.1 By process flow

~~~text
step "PaymentConfirmed"
  on complete:
    run GenerateInvoice
~~~

This is common when a task is part of a sequential flow.

### 5.2 By event

~~~text
task "UpdateCustomerProfile"
  trigger:
    on event CustomerAddressChanged
~~~

Events can come from the process, a message broker, or an external system. Event identity, schema, and duplicate-event handling must be specified.

### 5.3 By schedule

~~~text
task "DailyReconciliation"
  trigger:
    every day at 02:00
    timezone: "Asia/Ho_Chi_Minh"
~~~

Schedules need to specify timezones, daylight saving time if applicable, how missed or repeated occurrences are handled, and behavior when the scheduler was down.

### 5.4 By data condition

~~~text
task "EscalateOverdueInvoice"
  trigger:
    when invoice.status == OVERDUE
      and invoice.daysPastDue >= 7
~~~

Conditions can be checked when data changes, on a polling schedule, or by a rule engine. Evaluation timing must be specified to avoid infinite re-triggering.

### 5.5 By completion of another task

~~~text
task "PublishReport"
  trigger:
    after GenerateReport.completed
~~~

This trigger creates a direct dependency. If the preceding task fails or is canceled, the subsequent task needs a clear policy.

### 5.6 Combined triggers

~~~text
trigger:
  on event OrderSubmitted
  when order.total > 0
~~~

The DSL must specify whether the condition is evaluated on the event payload or current state, and whether the event is buffered if the condition is not yet true.

## 6. Task input and output

Tasks need clear data contracts to avoid relying on global variables or implicit state.

### 6.1 Input declaration

~~~text
task "SendReceipt"
  input:
    orderId: OrderId required
    locale: Locale optional default "vi-VN"
~~~

Input declarations should specify name, type, required/optional, defaults, domain constraints, data source, and null/missing rules.

### 6.2 Typed input

Use domain types such as `OrderId`, `Money`, `CustomerId`, or `Date` instead of passing everything as strings. Typed input enables early checking and prevents mixing up values with the same raw representation.

### 6.3 Output declaration

~~~text
task "GenerateInvoice"
  output:
    invoiceId: InvoiceId
    artifactPath: Path
~~~

Outputs must specify type, requiredness, and storage method. Avoid returning large objects if downstream tasks only need an ID or reference.

### 6.4 Output mapping

~~~text
on success:
  process.invoiceId = result.invoiceId
~~~

Mappings should be explicit and type-checked. Avoid overwriting critical fields with invalid outputs.

### 6.5 Immutable input snapshot

A task should receive a consistent input snapshot. If source data changes while the task reads multiple fields, results could mix different versions. Versioning, transactions, or snapshot models can be used to fix input state.

### 6.6 Sensitive input

Passwords, tokens, or personal data must be marked sensitive. Never log them verbatim in logs, traces, or task history.

## 7. Dependencies between tasks

One task may need results from another task.

~~~text
ValidateOrder
      |
      v
ReserveInventory
      |
      v
ChargePayment
      |
      v
GenerateInvoice
      |
      v
SendReceipt
~~~

Dependencies define completion prerequisites before the next task starts.

### 7.1 Sequential dependency

~~~text
task ChargePayment
  dependsOn: ReserveInventory
~~~

Task B runs only when Task A reaches a state accepted by the dependency policy, typically success.

### 7.2 Parallel dependency

~~~text
ValidateOrder
    |
    +----> CheckFraud
    |
    +----> CalculateShipping
~~~

After validating the order, two independent tasks can run in parallel.

### 7.3 Join

~~~text
task ConfirmOrder
  dependsOn:
    - CheckFraud
    - CalculateShipping
~~~

The engine needs to define the join condition: all must succeed, only one result is needed, or quorum.

### 7.4 Dependency graph

~~~text
      A
     / \
    B   C
     \ /
      D
~~~

Tasks can be represented as a directed acyclic graph (DAG) if cycles are disallowed. A DAG helps the runtime find tasks that can run concurrently and detect dependency cycles.

### 7.5 Dependency cycle

If A depends on B and B depends on A, neither task can start. The compiler or workflow validator should detect cycles before deployment unless the DSL explicitly declares loop semantics.

### 7.6 Outcome-based dependency

~~~text
after CheckFraud:
  if result == CLEAR:
    run ChargePayment
  else:
    run ManualReview
~~~

Use typed outcomes or enums instead of arbitrary string comparisons.

## 8. Scheduling and execution queues

The scheduler decides which eligible tasks are dispatched to workers and when.

### 8.1 Immediate and delayed execution

A task can be enqueued immediately when its trigger is satisfied, or scheduled after a delay:

~~~text
run Reminder after 24 hours
~~~

### 8.2 Cron-like schedule

Tasks run on a recurring schedule. Timezones, holiday calendars, missed executions, and overlapping runs must be managed.

### 8.3 Queue

~~~text
Trigger
  |
  v
Create task instance
  |
  v
Queue
  |
  v
Worker
  |
  v
Result
~~~

Queues decouple work-creating producers from executing workers. They support buffering and load distribution, but require size limits, visibility timeouts, dead-letter policies, and backpressure.

### 8.4 Priority and fairness

Tasks can have priorities to process critical work first. Stable tie-breakers and mechanisms to prevent low-priority task starvation are needed.

### 8.5 Concurrency limit

Concurrent instances can be capped system-wide, per process definition, per tenant, per task type, or per resource key. For example, only one data-sync task for the same customer runs at a time.

### 8.6 Worker pool

A worker pool caps the number of executing threads or processes. Never spawn unbounded threads proportional to the number of enqueued tasks.

## 9. Task state and lifecycle

A task instance has its own lifecycle:

~~~text
CREATED
   |
   v
QUEUED
   |
   v
RUNNING
   |
   +------> SUCCEEDED
   |
   +------> FAILED
   |
   +------> CANCELLED
   |
   +------> TIMED_OUT
~~~

Some engines also include states like `RETRY_WAIT`, `PAUSED`, `SKIPPED`, or `COMPENSATING`.

| State | Meaning |
|---|---|
| CREATED | Instance has been created |
| QUEUED | Waiting for a worker |
| RUNNING | Worker is executing |
| RETRY_WAIT | Waiting for the next attempt |
| SUCCEEDED | Finished and output accepted |
| FAILED | Failed after applying retry policy |
| CANCELLED | Requested to stop |
| TIMED_OUT | Exceeded time limit |
| COMPENSATING | Running compensating action |

Terminal states must be clearly defined. A `SUCCEEDED` task should not revert to `RUNNING` again without creating a new attempt or instance according to semantics.

## 10. Retry and backoff

Automated tasks can fail due to networks, temporary service unavailability, rate limits, or infrastructure errors.

~~~text
retry:
  maximumAttempts: 4
  initialDelay: 2 seconds
  backoff: exponential
  maximumDelay: 1 minute
~~~

### 10.1 Retryable and non-retryable errors

Transient timeouts, HTTP 503, brief connection drops, or rate limits with an appropriate `Retry-After` can be retried.

Schema validation errors, missing permissions, permanently missing resources, or business-rule rejections generally should not be retried automatically. Error classification should follow service contracts.

### 10.2 Exponential backoff

Wait times can grow with the number of attempts:

\[
d_n = \min(d_{\max}, d_0 \times 2^n)
\]

Where `d0` is initial delay, `n` is the number of retries performed, and `dmax` is the cap.

### 10.3 Jitter

Adding controlled randomness to backoff keeps multiple workers from retrying at the exact same instant, preventing traffic spikes.

### 10.4 Maximum attempts and retry budget

Define whether `maximumAttempts` includes the initial run or only retries. A system can also cap total retries within a time window or per service to prevent retry storms.

### 10.5 Retry and state

Each attempt should record an attempt number, timestamp, error, and duration. A task instance moves to terminal `FAILED` only when the policy exhausts retries or hits a non-retryable error.

## 11. Idempotency and duplicate execution handling

A task can be executed multiple times due to retries, message redelivery, worker crashes, or operator reruns.

**Idempotency** is the property where re-executing the same operation produces no extra effect beyond the intended outcome.

Examples:

- Setting `order.status = PAID` can be idempotent if state and version are checked.
- Adding 100 to a balance is generally not idempotent if re-executed.
- Sending an email can produce multiple emails without deduplication.

### 11.1 Idempotency key

~~~text
key = processInstanceId + taskId + orderId
~~~

The receiving service uses the key to recognize duplicate requests.

### 11.2 Exactly-once and distributed reality

In distributed systems, guaranteeing end-to-end exactly-once is usually difficult. Many systems combine at-least-once delivery with idempotent handlers and deduplication.

### 11.3 Deduplication store

Idempotency keys can be stored alongside processing state and results. Storing the key and applying side effects must be transactionally coordinated to avoid gaps between the two operations.

### 11.4 Payload conflict

If the same key arrives with a different payload, the service should detect the conflict rather than silently returning the old result.

## 12. Timeout and cancellation

Timeouts cap how long a task is allowed to run:

~~~text
task "FetchExchangeRate"
  timeout: 5 seconds
~~~

When the time limit is exceeded, the engine marks the attempt as timed out and can request the worker to stop. Tasks should accept a cancellation token or signal and check it at appropriate points. For I/O, use APIs with real timeouts or cancellation.

A client-side timeout does not prove the external service did not process the request. If the worker already sent the request, retries still require idempotency.

If a process is canceled, child tasks can receive cancellation signals per policy. Some tasks may be allowed to finish or run compensation before terminating the process.

Timeouts, user cancellations, and business errors are distinct outcomes. Their original cause must be preserved in task history.

## 13. Error handling and failure policy

A task can fail when a handler cannot be initialized, input is invalid, dependencies are unready, external services return errors, workers lose connectivity, output violates schema, or saving results fails.

### 13.1 Fail fast

Stop the process immediately when a critical task fails. Suitable when subsequent steps are meaningless without its result.

### 13.2 Continue on error

Some independent tasks can fail while the process continues. For example, failing to send a secondary notification need not cancel the main report.

### 13.3 Error route

~~~text
task "GenerateInvoice"
  on failure:
    run NotifyOperations
    route to InvoiceFailed
~~~

### 13.4 Dead-letter queue

Tasks or messages that have exhausted retries can be moved to a dead-letter queue for investigation and manual handling.

### 13.5 Error classification

Classify transient infrastructure errors, permanent infrastructure errors, validation errors, business rejections, authorization errors, timeouts, cancellations, and internal defects.

Classification informs retry, alerting, and compensation decisions.

### 13.6 Error context

Task history should retain error codes, safe messages, attempt numbers, timestamps, correlation IDs, and error sources. Avoid recording secrets or unnecessary sensitive payloads.

## 14. Compensation and sagas

A multi-step process may have already produced side effects before a later step fails.

~~~text
ReserveInventory
       |
       v
ChargePayment
       |
       v
CreateShipment
~~~

If CreateShipment fails after ChargePayment succeeded, the system may need to refund payment and release inventory.

### 14.1 Compensation task

~~~text
task "ChargePayment"
  compensate:
    run RefundPayment
~~~

Compensation is a compensating business action, not necessarily an exact restoration of the prior state. Refunds may involve fees, processing time, or separate states.

### 14.2 Saga

A saga is a pattern coordinating a distributed process composed of multiple local transactions and corresponding compensating actions.

~~~text
ReserveInventory
       |
       v
ChargePayment
       |
       v
CreateShipment
       |
       +---- failure
                |
                v
          RefundPayment
                |
                v
          ReleaseInventory
~~~

Typically, compensation executes in reverse order of succeeded steps, though specific rules depend on business semantics.

Compensation can also fail. It needs retries, pending states, alerts, and manual intervention procedures.

Rolling back a local transaction can undo uncommitted changes. Compensation in a saga is a new task that can have its own effects and does not guarantee restoring the world to an exact prior state.

## 15. Concurrency and resource synchronization

Tasks can run concurrently if there are no dependencies or resource conflicts.

~~~text
Start process
    |
    +----> CheckCredit
    |
    +----> ValidateAddress
    |
    +----> CalculateShipping
              |
              v
           Join all
              |
              v
          ConfirmOrder
~~~

Parallel execution reduces overall elapsed time when tasks are independent.

### 15.1 Race condition

Two tasks updating the same field can overwrite each other's results. Ownership, ordering, or synchronization mechanisms must be defined.

### 15.2 Locks and resource keys

~~~text
concurrency:
  key: order.id
  maximum: 1
~~~

Locks need timeouts, leases, or fencing mechanisms so locks are not held forever if a worker dies.

### 15.3 Optimistic concurrency

~~~sql
UPDATE orders
SET status = 'PAID', version = version + 1
WHERE id = :id AND version = :expectedVersion
~~~

If zero rows are updated, data has changed and the task must re-read or handle the conflict.

### 15.4 Parallelism and result ordering

If outputs are aggregated from multiple tasks, ordering or merge rules must be specified so outcomes are deterministic. Never depend on the timing of worker completion.

### 15.5 Concurrency limits

Concurrency limits per tenant or per service prevent one tenant from monopolizing workers or overloading external dependencies.

## 16. Recurring scheduling and time handling

~~~text
task "DailySummary"
  schedule:
    cron: "0 0 2 * * *"
    timezone: "Asia/Ho_Chi_Minh"
~~~

### 16.1 Timezone and daylight saving time

Never rely on the machine's default timezone as implicit semantics. In regions with daylight saving time, a local wall time may be skipped or occur twice. The scheduler must specify whether to run, skip, or pick one occurrence.

### 16.2 Missed execution

If the scheduler was down, upon restart it can backfill all missed runs, run only the latest one, skip old runs, or create a single catch-up summary task.

### 16.3 Overlapping runs

If the previous run has not finished when the next scheduled time arrives, the policy can be:

- Allow overlap.
- Skip new run.
- Queue new run.
- Cancel previous run.
- Replace with latest.

The policy depends on task characteristics and idempotency.

### 16.4 Clock source

For critical timeouts and schedules, use an appropriate clock and avoid assuming machine clocks are always accurate. Time synchronization and storing UTC timestamps alongside business timezones may be needed.

## 17. Event-driven tasks and message handling

~~~text
on event PaymentSettled
  run GenerateReceipt
~~~

### 17.1 Event schema

Events should include event ID, event type, timestamp, correlation ID, schema version, and payload.

### 17.2 At-least-once delivery

Message brokers can redeliver events when consumers fail to acknowledge successfully. Handlers require idempotency or deduplication.

### 17.3 Ordering

Events can arrive out of order or late. If order matters, sequence numbers, aggregate versions, or partition keys are needed.

### 17.4 Poison messages

An event that always causes an error could retry infinitely. Retry limits and dead-letter handling are required.

### 17.5 Outbox pattern

When updating a database and emitting an event, the outbox pattern writes business changes and the event into the same local transaction, after which a publisher sends the event. This reduces the risk of committed data without a published event.

### 17.6 Event replay

Replaying events can reconstruct state or rerun tasks. Versioning, idempotency, and distinguishing replays from live events are required.

## 18. Subtasks and subprocesses

~~~text
task "OnboardCustomer"
  execute:
    start process CustomerOnboarding
      input customerId = current.customerId
~~~

### 18.1 Input and output mapping

Child processes must receive explicit inputs. Do not rely on the parent process's entire context without a contract. Child process results can be returned to the parent task via an output schema.

### 18.2 Lifecycle relationship

Define whether the parent process waits for the child process, whether it can continue while the child is running, and whether the child is canceled when the parent stops.

### 18.3 Correlation and fan-out/fan-in

Store parent process ID, child process ID, and correlation ID to trace the entire chain. A task can spawn multiple child tasks per item and aggregate results; cap the child count and define behavior when some children fail.

## 19. Tasks in DSLs and runtime handlers

DSLs typically describe tasks by a name or capability; the runtime maps them to implementations.

~~~text
task "GenerateInvoice"
  handler: invoice.generate
  input:
    orderId: OrderId
~~~

A registry can map `invoice.generate` to `InvoiceGenerationHandler`.

### 19.1 Separating definition and implementation

The DSL describes the business contract. Handlers implement details in Java, services, or adapters.

### 19.2 Handler contract

~~~java
public interface TaskHandler<I, O> {
    TaskDescriptor descriptor();

    O execute(I input, TaskContext context)
        throws TaskExecutionException;
}
~~~

`TaskContext` can provide a cancellation token, logger and correlation ID, configuration snapshot, resource resolver, deadline, progress reporter, and granted capabilities.

### 19.3 Handler registration

Handlers can be registered explicitly or discovered via plugins/providers. Verify task ID, version, and capabilities before executing.

### 19.4 Do not allow DSLs to invoke arbitrary classes

Do not allow process files to specify an arbitrary class name to reflectively instantiate and run. Use a registry or allowlist to control which implementations can be invoked.

### 19.5 Handler version

A long-running process instance may have been created with an older handler version. The runtime needs a policy to retain versions, migrate instances, or manage compatibility when deploying new versions.

## 20. Task configuration

~~~text
task "SyncCustomer"
  handler: customer.sync
  timeout: 20 seconds
  retry:
    maximumAttempts: 3
  concurrency:
    maximum: 5
  input:
    source: customer
~~~

### 20.1 Static and dynamic settings

Handler name, schema, or resource type are typically deployment-time configurations. Timeouts or retries may allow dynamic overrides if the runtime supports it.

### 20.2 Configuration validation

The compiler or deployer should check that the handler exists, input schemas match, retry counts are non-negative, timeouts are valid, dependencies are valid, capabilities are granted, and output mappings are well-typed.

### 20.3 Secret references

Credentials should be referenced via a secret provider rather than embedded directly in task definitions.

### 20.4 Effective configuration

Task history should record key policies applied—such as timeout, retry policy, and handler version—so a given run can be explained.

## 21. Security and execution permissions

Automated tasks can run without an interactive user present. Therefore, task permissions must be tightly controlled.

### 21.1 Least privilege and service identity

Each handler should only have the permissions it needs. An email-sending task does not need read access to the entire database. Tasks can run under a service account or dedicated identity; distinguish the process initiator from the identity used to execute the task.

### 21.2 Per-action authorization

Checking permissions at process registration is insufficient if the task runs hours later or permissions changed. For sensitive operations, permissions may need to be re-checked at execution time.

### 21.3 Input validation

Do not blindly trust event payloads, files, or data from preceding tasks. Validate schemas and business constraints before performing side effects.

### 21.4 Script tasks

If the DSL allows scripts, sandboxing or isolated runtimes with limits on files, networks, processes, reflection, and resources are required. Running scripts in a separate class loader does not automatically create a security sandbox.

### 21.5 Auditing

Record process and task instance IDs, handler and version, initiator and service identity, timestamps and outcomes, affected resources at the required granularity, and correlation IDs. Do not log credentials or unnecessary sensitive data.

## 22. Observability: logs, metrics, and traces

Automated tasks usually run in the background without a user watching directly. Systems must provide observability.

### 22.1 Structured logging

Logs should include fields:

~~~text
processInstanceId
taskInstanceId
taskDefinitionId
attempt
tenantId
correlationId
status
duration
errorCode
~~~

Do not log full inputs/outputs if they contain sensitive data.

### 22.2 Metrics

Useful metrics include tasks by status, queue depth, task duration, success/failure rates, retry counts, timeout counts, cancellation counts, worker utilization, dead-letter counts, and age of waiting tasks.

### 22.3 Distributed tracing

~~~text
Process: OrderFulfillment
   |
   +-- Task: ReserveInventory
   |      +-- HTTP: Inventory API
   |
   +-- Task: ChargePayment
          +-- HTTP: Payment API
~~~

### 22.4 Correlation ID and progress

Correlation IDs connect logs and traces belonging to the same process or business transaction. When spawning child processes or emitting events, propagate correlation per contract.

Long tasks can report progress by phase or item count. Progress does not replace terminal states; a task reporting 90% and then timing out must still be recorded as timed out.

## 23. Versioning and task definition changes

Task definitions can change after process instances have already started.

### 23.1 Definition version

Each process/task version should have an explicit identity or version. Task instances store the version used when they were created.

### 23.2 Existing instances

When deploying a new process definition, running instances can continue under the old definition, be migrated to the new definition, migrate only at safe checkpoints, or be stopped per policy.

### 23.3 Handler compatibility

New handlers need to read old instance inputs if the runtime lets old instances continue. Otherwise, retain old handler versions or migrate data.

### 23.4 Schema evolution and migration

Input/output schemas can add optional fields, while removing or changing field types can break compatibility. Migrations should specify applicability conditions, source/target versions, state conversion rules, how RUNNING tasks are handled, rollback/compensation plans, and audit records.

## 24. Testing automated tasks

Tasks must be tested at both the handler level and the process level.

### 24.1 Unit tests

Test handlers with mocked inputs and dependencies: valid input, missing or mistyped input, success outcomes, service errors, timeouts, cancellations, and idempotency.

### 24.2 Contract tests

Verify handlers register the right ID, declare input/output schemas, obey timeout and cancellation contracts, do not mutate immutable inputs, return valid outputs, and handle errors by convention.

### 24.3 Workflow integration tests

Run processes with multiple tasks and confirm dependencies/joins work, parallel tasks do not conflict, output mappings are accurate, error routes are chosen properly, and compensation runs when needed.

### 24.4 Retry tests

Simulate transient errors on initial attempts and success on a later attempt. Verify invocation count, backoff, and idempotency.

### 24.5 Crash recovery tests

Stop a worker after picking up a task and restart it. Verify leases, queues, and task states recover without unintended duplicate side effects.

### 24.6 Scheduler tests

Test timezones, missed executions, overlapping runs, and daylight saving policies using a fake clock instead of waiting in real time.

### 24.7 Load tests

Test queues, worker pools, concurrency limits, backpressure, and behavior when external dependencies slow down.

## 25. Common mistakes

### Tasks without input/output contracts

Handlers depend on global variables or implicit data, making testing and changes hard.

**Fix:** declare typed inputs/outputs and explicit mappings.

### Retrying all errors

Validation or authorization errors rarely resolve themselves on retry.

**Fix:** classify errors and retry only transient errors.

### Missing idempotency

Message redelivery or worker crashes can send emails, charge money, or create records multiple times.

**Fix:** idempotency keys, deduplication, and appropriate transactions.

### Timeout while the worker keeps running

Marking a task timed out does not automatically stop running code or I/O calls.

**Fix:** propagate cancellation signals and use APIs that support timeouts/cancellation.

### Parallel runs ignoring shared state

Tasks may overwrite data or read inconsistent snapshots.

**Fix:** analyze dependencies, resource keys, and concurrency policies.

### Not defining failure routes

Processes hang or halt in unknown states when a task fails.

**Fix:** specify retry, continue, fail, compensate, and manual intervention behaviors.

### Treating compensation as rollback

Compensating actions can fail or create new effects.

**Fix:** model compensation as dedicated tasks with state, retries, and audits.

### Not storing handler/definition versions

Hard to reproduce outcomes of old process instances after deployments.

**Fix:** store versions and corresponding schemas on each instance.

### Lack of observability

Background tasks fail without correlation IDs or easily queryable states.

**Fix:** structured logs, metrics, traces, and task history.

## 26. Process for designing automated tasks

When adding a task to a process DSL, follow these steps:

1. **Identify the goal:** what business work does the task solve?
2. **Choose the trigger:** step-based, event, schedule, or data condition?
3. **Define identity:** stable ID, name, and version.
4. **Declare input/output:** types, requiredness, defaults, and mappings.
5. **Define dependencies:** sequential, parallel, join, or subprocess.
6. **Select handler:** registered and authorized capability.
7. **Define policies:** timeout, retry, backoff, and concurrency.
8. **Design idempotency:** handle duplicate runs and message redelivery.
9. **Design failure paths:** fail, continue, error route, or compensation.
10. **Manage state:** lifecycle, attempts, and terminal outcomes.
11. **Enforce permissions:** identity, capabilities, and secrets.
12. **Design observability:** logs, metrics, traces, and progress.
13. **Define versioning:** definitions, handlers, and schemas.
14. **Write tests:** unit, contract, integration, crash recovery, and load.

## 27. Comprehensive example: automated order fulfillment

Suppose a DSL describes a process:

~~~text
process "OrderFulfillment" {
  input:
    orderId: OrderId

  task "ValidateOrder" {
    handler: order.validate
    input:
      orderId: process.orderId
    timeout: 10 seconds
  }

  parallel {
    task "CheckFraud" {
      handler: risk.check-order
      input:
        orderId: process.orderId
      timeout: 5 seconds
      retry:
        maximumAttempts: 2
    }

    task "CalculateShipping" {
      handler: shipping.quote
      input:
        orderId: process.orderId
    }
  }

  task "ReserveInventory" {
    handler: inventory.reserve
    dependsOn:
      - ValidateOrder
      - CheckFraud
      - CalculateShipping
    idempotencyKey: process.id + ":reserve"
    timeout: 20 seconds
    retry:
      maximumAttempts: 3
      backoff: exponential
    compensate:
      handler: inventory.release
  }

  task "ChargePayment" {
    handler: payment.charge
    dependsOn: ReserveInventory
    idempotencyKey: process.id + ":payment"
    timeout: 15 seconds
    retry:
      maximumAttempts: 2
    compensate:
      handler: payment.refund
  }

  task "GenerateInvoice" {
    handler: invoice.generate
    dependsOn: ChargePayment
  }

  task "SendReceipt" {
    handler: notification.send-receipt
    dependsOn: GenerateInvoice
    on failure:
      route to NotificationPending
  }
}
~~~

This is conceptual syntax, not the grammar of a specific engine.

### 27.1 Starting the process

An `OrderSubmitted` event creates a process instance with a specific `orderId` and definition version.

### 27.2 Validation and parallel execution

`ValidateOrder` must finish before steps needing validated data. Then `CheckFraud` and `CalculateShipping` can run in parallel because they read data and produce separate outputs.

### 27.3 Join and reserve

`ReserveInventory` runs only when required dependencies complete. The idempotency key prevents duplicate reservations if a worker retries.

### 27.4 Charge payment

The payment handler uses its own idempotency key. If a timeout occurs after the provider already processed the charge, retries will not create a second transaction.

### 27.5 Compensation

If a step after charging fails critically, the process can refund payment and release inventory under saga policy. Compensations maintain their own state and history.

### 27.6 Notification

If sending the receipt fails, the process can stay in `NotificationPending` for retries or manual intervention, depending on business requirements.

### 27.7 Tracking

Task history records process ID, task ID, attempt, handler version, status, timestamps, and correlation ID. Operators can find failing steps and reasons.

## 28. Self-check questions

1. How does an automated task differ from a process, workflow, job, and worker?
2. What components must a task definition describe?
3. How do step-based, event, schedule, and data-condition triggers differ?
4. Why do inputs/outputs need explicit types and schemas?
5. How do dependency graphs and joins coordinate tasks?
6. What roles do the scheduler, queue, and worker pool play?
7. What are the primary states in a task lifecycle?
8. When should you retry and when should you not retry?
9. How do exponential backoff and jitter mitigate retry storms?
10. How do idempotency keys handle message redelivery?
11. Do timeouts and cancellations guarantee external side effects have stopped?
12. Distinguish fail-fast, continue-on-error, error route, and dead-letter queue.
13. How do compensation and sagas differ from database rollback?
14. How do concurrency limits and resource keys prevent race conditions?
15. How must a scheduler handle timezones and missed executions?
16. How must event-driven tasks manage duplicates, ordering, and schema versions?
17. Why should a DSL map tasks via a handler registry instead of arbitrary class names?
18. What information should appear in task history and traces?
19. How does versioning affect running process instances?
20. What kinds of bugs should crash recovery and retry tests detect?

Automated tasks turn process descriptions into executable and trackable work. When triggers, inputs/outputs, dependencies, scheduling, retries, idempotency, failure policies, and execution permissions are clearly defined, a process DSL can orchestrate background work reliably, explainably, and operably.
