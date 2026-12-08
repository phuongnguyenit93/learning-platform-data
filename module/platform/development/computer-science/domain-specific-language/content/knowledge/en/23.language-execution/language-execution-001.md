# Execution Engine

In a Domain-Specific Language (DSL), programs are written in a syntax close to the target domain, such as business rules, workflows, data queries, infrastructure configuration, or process models. After the text is parsed and validated, the system needs a component that can carry out those instructions. This component is called an **execution engine**.

The execution engine receives a parsed DSL program, determines how to interpret its constructs, manages runtime state, invokes permitted operations, and returns results or errors. It serves as the bridge between the declarative model of the DSL and the actual services, data, resources, or actions of the system.

For example, a workflow DSL might describe:

~~~text
workflow ProcessOrder(order: Order) {
    validateOrder(order);

    if order.paymentStatus == ACCEPTED {
        reserveInventory(order);
        createShipment(order);
    } else {
        requestPayment(order);
    }
}
~~~

The execution engine must understand the workflow structure, evaluate conditions, invoke the appropriate actions, pass the right data, handle errors, and determine when the workflow completes. If `reserveInventory` fails, the engine needs to apply the defined error policy; if two steps are declared in parallel, the engine needs to manage their execution schedule and completion state.

An engine is not just a loop reading one statement at a time. In a complete DSL system, it typically consists of a program loader, verifier, interpreter or virtual machine, execution environment, task scheduler, service integration layer, state management mechanism, error handling, security, and observability tools. Its organization depends on the type of DSL: an expression evaluation engine can be very small, whereas a long-running workflow engine needs durable state persistence, retries, and crash recovery.

## 1. What is an Execution Engine?

An execution engine is the runtime responsible for turning an accepted DSL representation into concrete behavior. The engine's input is typically an AST, IR, bytecode, or a compiled model; its output can be a value, a new state, events, artifacts, or the result of a workflow.

An engine may perform the following tasks:

- Load and verify the program version, schema, and dependencies.
- Create an execution context for a single run.
- Evaluate expressions and conditions.
- Control flow using sequence, branch, loop, call, and return.
- Invoke functions, actions, connectors, or external services.
- Manage variables, scopes, values, and workflow state.
- Orchestrate synchronous, asynchronous, or parallel tasks.
- Apply transactions, retries, timeouts, and compensation according to the contract.
- Emit diagnostics, execution traces, events, and final results.
- Enforce access permissions, resource limits, and safety policies.

### Distinguishing Engine, Interpreter, and Compiler

These concepts are related but not synonymous:

| Component | Primary Role | Example |
|---|---|---|
| Compiler | Translates DSL to AST/IR/bytecode/target code and performs static checks. | Compiles a workflow into IR. |
| Interpreter | Reads a program representation and evaluates it directly. | Traverses an AST to execute each node. |
| Virtual machine (VM) | Executes an intermediate instruction set with defined machine rules and state. | Runs DSL bytecode. |
| Execution engine | Orchestrates the entire execution process and runtime services. | Manages context, interpreter, actions, scheduler, and state. |
| Runtime library | Provides data types, functions, and services used by the program at runtime. | `Money`, `Date`, `OrderRepository`. |

An engine may contain an interpreter, a VM, or invoke compiler-generated code. Therefore, when referring to an execution engine, one must look at the entire runtime rather than just the expression evaluation algorithm.

## 2. Position of the Engine in DSL Architecture

A general architecture can be divided into two phases: program preparation and program execution.

~~~mermaid
flowchart TD
    A[DSL source] --> B[Lexer and parser]
    B --> C[AST]
    C --> D[Name and type analysis]
    D --> E[Validation and lowering]
    E --> F[Executable IR / bytecode]
    F --> G[Execution engine]
    G --> H[Runtime context]
    G --> I[Scheduler]
    G --> J[Action and service adapters]
    H --> K[Result / state / events]
    I --> K
    J --> K
~~~

The engine typically receives an already validated program. However, for interactive DSLs or DSLs with dynamic data, some checks may still take place at runtime. For example, the compiler can confirm that `order` has type `Order`, while the engine must check whether the actual `Order#O100` object exists and whether the caller has permission to operate on it.

### Preparation Phase

Before running, the system may:

1. Read the source and dependencies.
2. Parse syntax into an AST.
3. Resolve names and check types.
4. Check domain constraints and required permissions.
5. Lower the AST into IR or bytecode.
6. Produce an executable artifact bound to compiler and dependency versions.

### Execution Phase

The engine typically:

1. Loads the executable artifact.
2. Validates inputs and creates an execution context.
3. Initializes state and frames.
4. Evaluates instructions or nodes according to DSL semantics.
5. Dispatches actions and asynchronous tasks.
6. Records results, errors, and events.
7. Completes, suspends, or persists state to resume later.

Separating these two phases allows the compiler and runtime to evolve independently. A program can be compiled once and executed many times with different contexts, provided the artifact does not depend on run-specific data.

## 3. Engine Construction Models

No single execution model fits every DSL. The choice depends on language complexity, performance requirements, extensibility, safety, and debugging needs.

### AST Interpreter

The interpreter traverses the AST directly and handles each node type. For example, when encountering an `AddExpr`, the interpreter evaluates both operands and performs addition.

~~~text
evaluate(node, context):
    match node:
        Number(value): return value
        Name(name): return context.lookup(name)
        Add(left, right):
            a = evaluate(left, context)
            b = evaluate(right, context)
            return add(a, b)
~~~

Advantages:

- Easy to implement and suitable for small DSLs.
- The AST can retain source spans for direct diagnostics.
- Easy to extend when adding new node types.
- No separate bytecode generation step required.

Limitations:

- Repeated node dispatching can incur overhead.
- ASTs often contain metadata unnecessary for runtime.
- Hard to deeply optimize if the interpreter operates directly on high-level structures.
- Requires careful design to avoid excessive recursion depth.

### IR Interpreter

The compiler lowers the AST into an IR with a simpler structure. The interpreter only needs to understand the IR instruction set, such as `LOAD`, `CALL`, `JUMP_IF_FALSE`, `STORE`, and `RETURN`.

IR helps normalize diverse DSL syntax into a core set of operations. It also creates a clear boundary between the source language and the engine.

### Virtual Machine

A VM executes bytecode or an instruction stream on an abstract machine. The VM typically manages a program counter, operand stack, call stack, local variables, and a heap or value store.

Conceptual bytecode example:

~~~text
LOAD_LOCAL 0
GET_PROPERTY "total"
PUSH_NUMBER 1000
GREATER_THAN
JUMP_IF_FALSE 12
CALL_ACTION "approveOrder", 1
RETURN
~~~

A VM is suitable when the DSL has many programs, requires a unified runtime, or needs fine-grained control over instructions and resources. In return, it requires designing a bytecode format, verifier, debugger, and version compatibility.

### Code Generation to a Host Language

The compiler can generate Java, JavaScript, SQL, or another language. The engine can then manage compilation, class/module loading, providing the runtime library, and collecting results.

The advantage is leveraging the target platform's compiler and runtime. Limitations include DSL semantics being affected by host language differences, stack traces being harder to map, and the need to carefully sandbox generated code.

### Hybrid Model

A system can use an interpreter for development, compile to bytecode for production, or evaluate expressions with an interpreter while delegating actions to a service runtime. A hybrid model balances development speed and performance.

## 4. Internal Architecture of an Execution Engine

A real-world engine is typically divided into components with distinct contracts.

~~~mermaid
flowchart TB
    A[Execution request] --> B[Program loader]
    B --> C[Verifier]
    C --> D[Execution session]
    D --> E[Evaluator / VM]
    E --> F[Value and scope manager]
    E --> G[Control-flow manager]
    E --> H[Action dispatcher]
    H --> I[Connectors and host services]
    G --> J[Scheduler]
    E --> K[Error and cancellation manager]
    D --> L[State store]
    D --> M[Tracing and metrics]
~~~

### Program Loader

Loads the executable artifact, checks format version, dependencies, and runtime configuration. The loader may read artifacts from files, an in-memory cache, or a remote repository.

### Verifier

Checks that the artifact is valid before execution: instructions have supported opcodes, jump targets are within bounds, stack usage is valid, type metadata is compatible, and referenced actions can be resolved.

### Execution Session

Represents a single run. It manages the execution ID, inputs, context, status, cancellation token, deadline, trace, and result.

### Evaluator or VM

Implements the semantics of expressions and instructions. This is the component responsible for determining how nodes or opcodes transition machine state.

### Value and Scope Manager

Manages runtime values, local variables, bindings, closures, object references, and dynamic types if applicable.

### Control-Flow Manager

Manages branches, loops, function calls, returns, exceptions, workflow transitions, and control states.

### Action Dispatcher

Translates DSL calls into operations on the host runtime or connectors. The dispatcher checks signatures, permissions, timeouts, and data marshaling.

### Scheduler

Manages asynchronous tasks, timers, queues, retries, and parallel execution branches.

### State Store

Holds execution state. For short tasks, state may live in memory; for long-running workflows, state usually needs durable persistence.

### Error, Cancellation, and Observability

Manages exceptions, timeouts, run cancellation, diagnostics, traces, logs, and metrics. These components allow the engine to be operated and debugged in real environments.

## 5. Lifecycle of an Execution

The engine needs a clear lifecycle to distinguish between preparation, running, suspension, and termination.

A general lifecycle:

~~~mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Validating
    Validating --> Ready: input and program valid
    Validating --> Failed: validation error
    Ready --> Running
    Running --> Suspended: wait / checkpoint
    Suspended --> Running: resume
    Running --> Completed: normal return
    Running --> Failed: unhandled error
    Running --> Cancelled: cancellation
    Completed --> [*]
    Failed --> [*]
    Cancelled --> [*]
~~~

Actual states may be more numerous, but ambiguous states such as being both `Completed` and `Running` must be avoided.

### Created

The execution request has been received and assigned an ID. No business actions have been performed yet.

### Validating

The engine validates the executable, inputs, permissions, and initial runtime conditions.

### Ready

The context and initial state have been created. The engine can begin execution.

### Running

The interpreter or VM is processing instructions, invoking actions, or waiting for the scheduler to dispatch work.

### Suspended

The execution is waiting for an event, timer, callback, approval, or resource. For long-running workflows, state needs to be checkpointed so it can resume after a process restart.

### Completed, Failed, and Cancelled

- `Completed`: the program finished via a normal path.
- `Failed`: an unhandled error occurred or an error policy decided to stop execution.
- `Cancelled`: the execution was cancelled by request or deadline.

Terminal states should be immutable, unless the system has a compensation model or separate post-processing states.

## 6. Execution Context

The **execution context** is the set of information a program can read during a run. It establishes the boundary between the DSL program and the host environment.

The context may include:

- Input parameters.
- Runtime variables and scopes.
- Principal or caller identity.
- Tenant and security claims.
- Clock, timezone, and locale.
- Correlation ID and execution ID.
- Dependency versions or snapshot IDs.
- Cancellation token and deadline.
- Service registry and granted capabilities.
- Trace context and audit metadata.

Conceptual model example:

~~~java
record ExecutionContext(
    String executionId,
    String tenantId,
    String principalId,
    java.time.Instant startedAt,
    java.time.ZoneId zoneId,
    Map<String, Object> inputs,
    Map<String, Object> services
) {}
~~~

This is only a conceptual model. Real systems should avoid an untyped map for everything if strict checking is needed. `ExecutionIdentity`, `RuntimeEnvironment`, `InputBindings`, `ServiceCapabilities`, and `ExecutionControl` can be separated into distinct types.

### Do Not Use Global Mutable State for Context

If multiple executions share a global mutable variable, data from one execution can affect another. The context should be created per run or shared only through immutable, controlled components.

### Context Propagation

When the engine invokes asynchronous tasks or switches threads, the execution ID, tenant, principal, trace context, and cancellation token must be propagated properly. One should not rely on thread-locals if a task can migrate to another thread without a propagation mechanism.

## 7. Values and Variable Environment

The interpreter or VM needs a consistent runtime value model. A DSL may support numbers, strings, booleans, date-times, collections, entity references, functions, and null values.

A conceptual type set:

~~~text
Value =
    Null
  | Boolean
  | Integer
  | Decimal
  | Text
  | DateTime
  | List<Value>
  | Map<Key, Value>
  | EntityReference
  | FunctionValue
  | DomainValue
~~~

### Value Semantics

The specification must define equality, conversion, arithmetic, null handling, and numeric representation. For example, `Money` may contain an amount and currency; adding two values with different currencies may be rejected instead of automatically converted.

### Environment and Scope Frames

Each block or function call can create a frame holding local bindings. The frame links to its parent frame to look up variables via lexical scope.

~~~text
Environment
  currentFrame
    local bindings
    parentFrame
~~~

When exiting a block, the frame is popped or becomes no longer visible. Closures may retain the frame or captured bindings according to DSL semantics.

### Distinguishing Variables and Entity References

A variable `order` may hold an object reference to an entity stored in a repository. Reading `order.total` may simply access an object already in memory or trigger lazy loading. The engine needs to define what happens when the entity does not exist, access is denied, or data is stale.

## 8. Expression Evaluation

The engine evaluates expressions according to the semantic rules of the DSL. With an AST, the evaluator typically has a handler branch for each expression kind; with a VM, operations correspond to opcodes.

### Literals and Names

Literals produce values directly. Name expressions look up bindings in the environment or resolved symbols.

~~~text
evaluate(NumberLiteral(42)) -> Decimal(42)
evaluate(Name("threshold")) -> environment.lookup("threshold")
~~~

If a name has not been statically resolved, the engine may raise a runtime error. However, for DSLs with static analysis, most name errors should be caught before running.

### Operations

For the expression `a + b`, the evaluator:

1. Evaluates `a` in the specified order.
2. Evaluates `b`.
3. Checks types or dispatches the appropriate addition operation.
4. Returns a value or raises an error.

This order matters if an expression has side effects. A DSL can forbid side effects in expressions or specify left-to-right evaluation order.

### Short-Circuit Logic

For `A and B`, a DSL may specify that if `A` is false, `B` is not evaluated. This affects both performance and side effects or errors. The engine must implement the exact semantics; it must not optimize by evaluating both sides if that changes behavior.

### Property Access

`order.customer.name` may require multiple property accesses. The engine needs to define:

- How `null` at an intermediate step is handled.
- Whether properties can lazy-load.
- Whether each access can invoke a service.
- Whether permissions are checked per property.
- Whether getters are allowed to have side effects.

### Function Calls

Function calls must verify argument count and types, create a frame or invocation context, execute the function body, and return the result. The engine must manage recursion depth, the call stack, and time limits if programs can recurse.

## 9. Control Flow

The engine needs to execute the control-flow constructs supported by the DSL.

### Sequence

Statements in a sequence typically execute in declared order. If one statement fails, the engine must apply its policy to stop, catch the error, or continue.

~~~text
validateOrder(order);
reserveInventory(order);
createShipment(order);
~~~

### Conditional Branch

~~~text
if order.total >= approvalThreshold {
    requestManagerApproval(order);
} else {
    approveAutomatically(order);
}
~~~

The engine evaluates the condition once according to the specified semantics and then executes the corresponding branch. For conditions involving mutable state, it is necessary to define whether the value is recomputed when revisiting a node.

### Loop

~~~text
for each item in order.items {
    validateItem(item);
}
~~~

The engine needs to manage the iterator, loop variable, iteration limits, and behavior if the collection is mutated during traversal. For loops without static bounds, an instruction budget or timeout may be needed.

### Function Call and Return

When calling a function, the engine creates an invocation frame, binds parameters, runs the function body, and restores the caller frame. Return terminates the current invocation and passes the return value to the caller.

### Exceptions and Control Transfer

Constructs such as `try/catch`, `throw`, `break`, `continue`, or `cancel` need to be clearly represented in the control-flow model. The engine must define the frame unwinding order, resource release, and cleanup execution.

## 10. Action Dispatcher and Host System Integration

DSLs often provide business-oriented syntax while relying on the host application to perform real actions. The **action dispatcher** maps DSL calls to registered implementations.

DSL example:

~~~text
reserveInventory(order);
~~~

The runtime can map `reserveInventory` to a service adapter that calls the inventory system.

### Action Descriptor

An action can be registered with metadata:

~~~text
ActionDescriptor
  name
  parameterTypes
  returnType
  requiredCapabilities
  timeoutPolicy
  retryPolicy
  effectCategory
~~~

Metadata helps the compiler or engine check signatures, permissions, and execution policies before invoking the implementation.

### Action Binding

Actions can be bound by name, symbol ID, or registry key. Stable identities should be used rather than only looking up string names at runtime, especially when namespaces, versions, or overloads exist.

### Argument Checking

Before dispatching, the engine needs to confirm argument count and types. If an action expects `Order` but an expression yields `Customer`, the engine should emit an error with the call's source span and expected signature information.

### Host Functions and Capabilities

A DSL should not be allowed to arbitrarily call any method on the host process. The engine should expose only an allowed set of functions/actions, attach capabilities, and check permissions before execution.

## 11. Synchronous and Asynchronous Execution

Some actions complete immediately; others wait on network calls, timers, users, or external systems. The engine needs to model both types clearly.

### Synchronous Action

A synchronous call returns its result before the engine proceeds to the next statement.

~~~text
customer = loadCustomer(customerId);
validateCustomer(customer);
~~~

### Asynchronous Action

An asynchronous action can return a future, promise, or task handle. The engine can wait for the result without occupying a thread for the entire wait duration.

~~~text
payment = await authorizePayment(order);
if payment.accepted {
    continueWorkflow(order);
}
~~~

The DSL needs to specify where `await` may appear, how exceptions propagate, and how cancellation is handled.

### Callbacks and Events

A workflow can suspend to wait for an event:

~~~text
wait for event ManagerApproved(order.id)
    timeout 2 days;
~~~

The engine needs to persist the waiting state, subscription or correlation key, deadline, and how to resume when the event arrives. If the process restarts, this state must be recovered.

### Avoiding Unnecessary Thread Blocking

If a workflow waits on multiple external services, holding one thread per execution can consume excessive resources. An asynchronous scheduler allows the engine to manage many executions with fewer threads, while ensuring context propagation and proper state ordering.

## 12. Parallel Execution

A DSL can describe independent branches running concurrently:

~~~text
parallel {
    verifyAddress(order);
    checkInventory(order);
    authorizePayment(order);
}

join all;
createShipment(order);
~~~

The engine needs to define the semantics of `parallel` and `join`.

Common policies include:

- **Join all:** wait for all branches to finish.
- **First completed:** proceed when the first branch finishes.
- **First successful:** proceed when the first branch succeeds.
- **Quorum:** wait for a minimum number of branches to succeed.
- **Fail fast:** cancel remaining branches when one branch fails.
- **Collect all errors:** wait for all branches and aggregate errors.

### Race Conditions

If branches mutate the same object or collection, interleaving order can produce different results. The engine needs transactions, locks, immutable data, or merge rules to control conflicts.

### Concurrency Limits

An unlimited number of threads or tasks should not be spawned from a DSL program. The engine needs to cap concurrent branches, queue depth, wait time, and memory usage.

### Branch Cancellation

When one branch fails or the workflow is cancelled, remaining branches may need cancellation. Cancellation is a cooperative signal; a host action that does not support cancellation may keep running. The engine must record actual state and handle side effects that may have already occurred.

## 13. Workflow State Management

For workflow DSLs, the engine typically maintains state across multiple steps and potentially across multiple process restarts.

### Execution State

An execution record may contain:

~~~text
ExecutionState
  executionId
  programId
  programVersion
  status
  currentNode
  variableState
  pendingTasks
  eventSubscriptions
  retryCounters
  createdAt
  updatedAt
~~~

Specific fields depend on the engine. What matters is that state is sufficient to resume with exact semantics after a pause or restart.

### In-Memory and Durable Execution

**In-memory execution** keeps state in process memory. It suits short tasks that can be rerun if the process dies or do not require recovery.

**Durable execution** persists checkpoints and state reliably. It suits workflows spanning hours or days, waiting for approvals or external events.

### Checkpoint

A checkpoint records state at a safe point. On resume, the engine loads the checkpoint, verifies the program version and dependencies, and continues from the next node or instruction.

Checkpoints should not serialize arbitrary Java objects without a schema/version. A serializable state model with explicit types and version compatibility should be used.

### Program Version on Resume

If a workflow started on version `v3` but the current version is `v4` upon resume, the engine needs a policy:

- Continue using the pinned `v3` executable.
- Migrate state to `v4` using explicit rules.
- Reject resume and require manual handling.

Remaining workflow steps should not automatically execute under new code if the state was created under old semantics.

## 14. Transactions and Side-Effect Management

The engine may orchestrate actions that mutate state or interact with external systems. Transaction boundaries and failure behavior must be defined.

### Local Transactions

~~~text
transaction {
    updateOrderStatus(order, APPROVED);
    recordApproval(order, reviewer);
}
~~~

If operations share a single database transaction, the engine can commit them all or roll back on error.

### Distributed Transactions and Sagas

A workflow may call multiple independent services:

1. Reserve inventory.
2. Capture payment.
3. Create shipment.

Not all systems support atomic distributed transactions. The engine can use a saga: each action has a corresponding compensation to run when a later step fails.

~~~text
saga {
    reserveInventory(order)
        compensate releaseInventory(order);

    capturePayment(order)
        compensate refundPayment(order);

    createShipment(order);
}
~~~

Compensation is a new business action, not necessarily an exact undo of every side effect that occurred. The DSL needs to specify compensation ordering, handling when compensation fails, and subsequent operational steps.

### Idempotency

An action may be called again due to retries or crash recovery. The engine should pass an execution ID or idempotency key so the service adapter can recognize duplicate requests if the action contract supports it.

Not every action should be assumed idempotent. Sending emails, charging payments, or creating shipments can cause duplicate side effects if retries are not properly designed.

## 15. Error Handling and Exceptions

The engine needs a unified error model for DSL errors, data errors, action errors, and infrastructure errors.

### Error Categories

| Category | Example | Typical Handling |
|---|---|---|
| Program error | Invalid opcode, runtime invariant failure | Halt execution and log system error. |
| Input error | Missing parameter or wrong type | Reject before running or emit validation error. |
| DSL evaluation error | Division by zero, null dereference | Catch per DSL semantics or halt. |
| Action failure | Inventory service refuses reservation | Retry, error branch, or compensation per policy. |
| Timeout | Service or workflow exceeds deadline | Cancel, retry, or transition to timeout state. |
| Authorization error | Principal lacks capability | Reject action and record audit. |
| Infrastructure error | Database or message broker unavailable | Bounded retry or mark failed. |
| Cancellation | User or system requests cancellation | Stop safely and handle in-flight side effects. |

### Error Propagation

If a function throws an exception, the engine must determine whether it propagates to the caller, is caught at a `try/catch`, turns into a workflow failure, or routes to a global error handler.

### Error Boundary

A workflow can define boundaries:

~~~text
try {
    reserveInventory(order);
    createShipment(order);
} catch InventoryUnavailable as error {
    notifyCustomer(order);
} catch error {
    escalateToOperations(error);
}
~~~

The engine must determine which error types match, handler ordering, and behavior if a handler itself fails.

### Retry Policy

A retry policy can specify attempt counts, wait intervals, backoff, retryable error types, and deadlines. Only retry appropriate errors; validation or authorization errors should not be retried as if they were transient network failures.

### Error Source Location

Execution errors should retain the source span of the offending action or expression, along with the DSL call stack. If an action invokes an external service, the service error code and correlation ID can be recorded separately.

## 16. Timeouts, Cancellation, and Resource Limits

A DSL may permit infinite loops, deep recursion, or spawning many tasks. The engine must protect the process and host services.

### Deadlines and Timeouts

A deadline can apply to the entire execution; timeouts can apply individually to each action. When the global deadline expires, the engine can send cancellations to running tasks and mark the execution as timed out.

### Instruction Budget

A VM can count executed instructions. When the limit is exceeded, the engine stops the program with a resource limit error. This is useful for preventing runaway scripts.

### Other Limits

- Maximum recursion depth.
- Maximum loop iterations.
- Maximum parallel tasks.
- Maximum memory or collection size.
- Maximum output/event count.
- Maximum external calls.
- Maximum execution duration.
- Maximum serialized state size.

### Cooperative Cancellation

The engine can check the cancellation token at safe points such as between instructions, before actions, or within the scheduler. Long-running host actions need their own cancellation support to truly stop.

### Limits Do Not Replace Sandboxing

Instruction budgets and timeouts help control resources but are insufficient to isolate untrusted code. The engine still needs to restrict file, network, process, reflection, class loading, and host API access.

## 17. Security and Sandboxing

DSLs may be written by business users, customers, or external plugins. The engine must assume programs can contain unwanted behavior and restrict what they are permitted to do.

### Capability-Based Execution

Instead of granting full host process permissions, the engine provides a specific set of capabilities:

~~~text
ExecutionCapabilities
  readOrder
  updateOrderStatus
  reserveInventory
  emitAuditEvent
~~~

An execution can only invoke granted actions. The dispatcher checks capabilities before calling host services.

### Principle of Least Privilege

Each program should receive only the minimum permissions needed. A read-only policy does not need permissions to send emails or write to databases. Permissions should be tied to principal, tenant, environment, and action target.

### No Arbitrary Code Execution

A DSL should not be implemented by interpolating user text into `eval`, shell commands, or source code and running it directly without strong sandboxing and full controls. An interpreter or VM with a restricted instruction set is typically easier to govern.

### Resource Isolation

The engine can limit CPU, memory, threads, I/O, network calls, and execution duration. In multi-tenant environments, quotas should be enforced per execution or per tenant so one program cannot exhaust system resources.

### Data Access Control

Permissions need to be checked when the action or data access executes, not just at compile time. Permissions may change between workflow creation and execution time.

### Audit

Sensitive operations need to record who ran them, which program/version was used, which actions were called, which resources were affected, and what the outcome was. Audit records must adhere to data protection policies.

## 18. Scheduler and Task Management

The scheduler decides when an execution or task resumes. It is particularly important for asynchronous workflows and engines handling many concurrent executions.

### Queue

An execution can be placed into a queue before running. Queues help limit concurrency, apply priorities, and distribute work across multiple workers.

### Timer

A DSL may require waiting until a point in time or for a duration. The scheduler must manage durable timers if workflows must survive process restarts.

### Event Subscription

A workflow may wait for an event by correlation key. The scheduler or event router must ensure events are delivered to the right execution and handle duplicates according to chosen semantics.

### Fairness and Priority

If executions have priorities, the engine needs rules for handling multiple tasks at the same level. Otherwise, a task could suffer starvation. Fair scheduling or per-tenant quotas can keep the system equitable.

### Worker Pool

A worker pool caps concurrent tasks. Pool sizing should reflect the nature of the work: CPU-bound and I/O-bound workloads have different characteristics. A new thread should not be spawned unboundedly for every DSL execution.

## 19. Execution Engines for Different Types of DSLs

Engine architecture depends on the DSL kind and the semantics the language provides.

| DSL Type | Engine Focus | Example Capabilities |
|---|---|---|
| Expression DSL | Expression and value-type evaluation | Arithmetic, booleans, function calls. |
| Rule DSL | Condition matching and rule selection | Agenda, priority, conflict resolution. |
| Workflow DSL | Multi-step state orchestration | Wait, retry, timer, event, compensation. |
| Query DSL | Query planning and execution | Query plan, parameter binding, result streaming. |
| Configuration DSL | Translating configuration into resources or actions | Validation, dependency ordering, apply/rollback. |
| Model transformation DSL | Traversing and transforming models | Transformation passes, traceability, transactions. |
| Infrastructure DSL | Provisioning and managing resources | Plan, apply, drift detection, state backend. |
| Simulation DSL | Running models over time or events | Clock, random seed, event queue, reproducibility. |

### Rule Engine

A rule engine typically needs fact matching, an agenda, priorities, activations, and conflict resolution. The engine must define whether a rule fires once or multiple times when facts change.

### Workflow Engine

A workflow engine requires state persistence, a scheduler, event correlation, timeouts, retries, versioning, and recovery. It typically manages long-running executions rather than returning a single value.

### Query Engine

A query engine requires a parser, logical plan, optimizer, physical plan, connectors, and result streaming. A query may run against a database or multiple data sources.

### Configuration/Infrastructure Engine

The engine can build an execution plan from desired state, compare it against actual state, and apply changes. It needs dependency ordering, rollback or reconciliation, and resource permission management.

## 20. Program Versioning and Runtime Compatibility

An executable artifact must be bound to compatible language, compiler, and runtime versions.

### Program Identity

A program can be identified by:

- Program ID.
- Program version or content hash.
- DSL language version.
- Compiler/IR version.
- Dependency fingerprint.
- Runtime capability requirements.

### Runtime Compatibility Check

Before running, the engine must check whether the artifact requires opcodes, types, or runtime capabilities unsupported by the current engine. It should not attempt to run a mismatched artifact and fail mid-workflow.

### In-Flight Workflows When a Program Updates

A workflow may already be running under an old version when a new version is published. The engine needs a policy for version pinning, migration, or termination. Already-started executions should generally retain an explicit version so they can be explained and replayed.

### Migration

If state needs to move to a new version, migration must define how variables are renamed, current nodes are mapped, states are translated, and completed actions are handled. Not every workflow can be safely migrated.

## 21. Persistence and Crash Recovery

Long-running workflow engines must recover from process crashes, connection drops, or new version deployments.

### Durable State

Persisted state must be sufficient to resume:

- Execution status and current node.
- Necessary variables and data.
- Completed actions and their results.
- Pending tasks or timers.
- Retry counters and deadlines.
- Program version and dependency snapshot.
- Correlation IDs and audit metadata.

### Checkpoint Frequency

Checkpointing after every step enables accurate recovery but increases I/O. Infrequent checkpoints reduce overhead but may require re-running more work after a crash. A balance is needed based on workflow length and side-effect severity.

### At-Least-Once and Exactly-Once

A worker may execute an action and crash before recording completion. On recovery, the engine does not know whether the action succeeded and may invoke it again. Many practical systems provide at-least-once delivery; end-to-end exactly-once is very difficult if external actions do not support idempotency or shared transactions.

The engine should state its actual guarantees and design action adapters to handle duplicates. Exactly-once should not be claimed simply because the state store uses transactions.

### Recovery Procedure

When a worker restarts, the engine can:

1. Read active executions.
2. Verify program versions and state schemas.
3. Determine which actions have committed and which remain pending.
4. Restore timers/event subscriptions.
5. Resume from a safe checkpoint.
6. Detect unrecoverable executions and transition them to a state requiring intervention.

## 22. Outputs, Events, and Execution Traces

An engine can produce several kinds of outputs:

- Program return value.
- Final workflow state.
- Business events.
- Individual action results.
- Diagnostics or runtime errors.
- Execution traces and audit records.

### Return Value

For an expression DSL or function DSL, the result may be a typed value.

### Event Output

A workflow may emit `OrderApproved` or `ShipmentCreated`. The engine needs to specify when events are emitted, whether they participate in transactions, and how publish failures are handled.

### Execution Trace

A trace can record:

~~~text
Execution E-100
  1. Enter workflow ProcessOrder
  2. Call validateOrder -> success
  3. Evaluate paymentStatus == ACCEPTED -> true
  4. Call reserveInventory -> success
  5. Call createShipment -> success
  6. Complete workflow
~~~

Traces help explain the actual path taken by a program. In multi-tenant environments, directly logging sensitive data into traces should be avoided unless necessary.

### Correlation and Causation

The Execution ID links logs and state for a single run. A Correlation ID can link multiple executions belonging to the same business process. A Causation ID helps identify which event or action triggered the next step.

## 23. Observability: Logs, Metrics, and Tracing

An engine must be observable when running in production. Logging only "execution failed" is rarely enough to diagnose the root cause.

### Logging

Logs should include execution ID, program/version, node or action, status, duration, and error code. Full inputs or secrets should not be logged by default.

### Metrics

Useful metrics include:

- Counts of running, waiting, succeeded, and failed executions.
- Total execution time and per-action duration.
- Queue wait time and scheduler delay.
- Retry, timeout, and cancellation counts.
- Number of instructions or nodes processed.
- Memory and CPU usage.
- Action calls and errors by connector.
- Checkpoint and persistence latency.

### Distributed Tracing

If actions invoke multiple services, tracing can create spans for each step and propagate trace context across connectors. This separates engine processing time from external service wait time.

### DSL-Level Trace

Traces should use DSL rule, workflow, and action names along with source locations. Host runtime or Java stack traces remain useful for implementation bugs, but do not replace the DSL author's perspective.

## 24. Debugger for an Execution Engine

A debugger helps users inspect and control execution at the DSL's conceptual level.

Common capabilities include:

- Breakpoints at rules, actions, statements, or workflow nodes.
- Step over, step into, and step out.
- Pause, resume, and cancel.
- Inspecting variable values and current scopes.
- Viewing the next node or instruction.
- Viewing the DSL call stack.
- Viewing evaluated condition branches and matched rules.
- Inspecting action requests/responses subject to permissions.
- Navigating from runtime errors back to source spans.

### Breakpoints via Source Mapping

If the engine runs IR or bytecode, breakpoints need to map source locations to instruction ranges. One DSL statement may compile into multiple instructions; breakpoints should stop at appropriate boundaries and show the original source statement.

### Debugging Asynchronous Execution

For workflows waiting on events, the debugger needs to display the `Suspended` status, wait reason, deadline, and subscriptions. When an event arrives, the debugger resumes tracing from the resumption point.

### Controlled Debugging

Pausing or stepping can alter system timing. Production debugging requires strict access controls and policies, especially when executions have side effects.

## 25. Execution Engine API Design

The engine API should separate program preparation operations from execution creation operations.

Conceptual API example:

~~~java
interface ExecutionEngine {
    ExecutableProgram load(ProgramId programId, ProgramVersion version);

    ExecutionHandle start(
        ExecutableProgram program,
        ExecutionInput input,
        ExecutionOptions options
    );

    ExecutionStatus getStatus(ExecutionId id);

    ExecutionResult getResult(ExecutionId id);

    void cancel(ExecutionId id);
}
~~~

`ExecutionHandle` can provide a future, event stream, or ID to query status. For durable workflow engines, `start` can return an execution ID immediately rather than waiting for the whole workflow to complete.

### Execution Options

Options may include deadline, priority, locale, timezone, resource budget, trace level, and policy version. Options that affect semantics must be explicitly defined and recorded.

### Action Registry API

The host application can register action descriptors and implementations. The engine must verify that the registry matches the program artifact before running, especially when action versions change.

### Separating Administrative APIs

Operations to view traces, retry, resume, terminate, or edit state should have separate administrative APIs with strict access controls. A DSL program should not be able to grant permissions to itself.

## 26. Java Expression Interpreter Example

Suppose a DSL supports numeric literals, variables, and addition. The AST can be modeled as:

~~~java
sealed interface Expr
    permits NumberExpr, NameExpr, AddExpr {}

record NumberExpr(java.math.BigDecimal value) implements Expr {}

record NameExpr(String name) implements Expr {}

record AddExpr(Expr left, Expr right) implements Expr {}
~~~

A simple evaluator:

~~~java
final class ExpressionEvaluator {
    private final Map<String, java.math.BigDecimal> variables;

    ExpressionEvaluator(Map<String, java.math.BigDecimal> variables) {
        this.variables = Map.copyOf(variables);
    }

    java.math.BigDecimal evaluate(Expr expr) {
        return switch (expr) {
            case NumberExpr number -> number.value();
            case NameExpr name -> {
                java.math.BigDecimal value = variables.get(name.name());
                if (value == null) {
                    throw new IllegalArgumentException(
                        "Unknown variable: " + name.name()
                    );
                }
                yield value;
            }
            case AddExpr add -> evaluate(add.left())
                .add(evaluate(add.right()));
        };
    }
}
~~~

This is a minimal illustrative interpreter. A real engine needs to handle richer value types, nested scopes, source spans, structured diagnostics, recursion limits, and cancellation. If the DSL has multiple numeric types, addition also needs to dispatch according to the type system rather than assuming every value is `BigDecimal`.

### Extending to an Execution Context

Instead of passing a variable map directly, an `Environment` can manage parent-child frames, function bindings, and runtime values. This supports block scopes, function calls, and closures without tying the evaluator to a simple map structure.

## 27. Workflow Execution Engine Example

Suppose a workflow:

~~~text
workflow OrderFulfillment(order: Order) {
    validateOrder(order);

    reserveInventory(order) retry 3 times;

    try {
        capturePayment(order);
    } catch PaymentDeclined {
        releaseInventory(order);
        rejectOrder(order);
        return;
    }

    createShipment(order);
    emit OrderFulfilled(order.id);
}
~~~

The engine can execute it in sequence:

1. Verify `OrderFulfillment` is compiled and version-compatible.
2. Validate the `order` input and execution permissions.
3. Create the execution ID, context, and initial state.
4. Dispatch `validateOrder`.
5. Dispatch `reserveInventory` with a retry policy of up to three attempts.
6. Record the inventory reservation result.
7. Dispatch `capturePayment` within the error boundary.
8. If payment is declined, run the catch branch, release inventory, and reject the order.
9. If payment succeeds, create the shipment.
10. Emit the `OrderFulfilled` event according to defined publish semantics.
11. Mark the execution completed and store the result.

In real workflows, each action may be an external service. The engine needs to handle timeouts, retries, duplicates, process crashes, and compensation capabilities. One DSL line does not necessarily correspond to a single transaction.

## 28. Engine Performance

Performance depends on dispatch overhead, value representation, allocations, host service calls, scheduling, and persistence.

### Reducing Dispatch Overhead

A VM can use compact opcodes or dispatch tables. An AST interpreter can use visitors, pattern matching, or node-specific evaluators. Actual workloads should be measured before choosing a technique.

### Ahead-of-Time Compilation

If the same program runs many times, compiling the AST to IR/bytecode once and reusing it reduces preparation cost. Artifacts must be versioned and verified.

### Caching Runtime Metadata

The engine can cache action descriptors, resolved symbols, or property accessors if dependencies and permissions are properly managed. Results depending on dynamic data should not be cached simply because metadata lookups are cacheable.

### Streaming and Backpressure

For DSLs processing many records or events, the engine should support streaming and backpressure rather than loading all data into memory. Slow consumers should slow down producers or apply bounded buffering.

### Batching

Multiple actions of the same kind can be grouped into batches if semantics allow. Batching reduces network round trips, but ordering, per-item errors, and retry behavior must be defined.

### Profiling

Profilers should separate evaluator time, scheduler time, persistence time, and service call time. If 95% of time is spent waiting on the database, optimizing AST dispatch will not meaningfully improve overall latency.

## 29. Determinism and Reproducibility

The engine should clarify the conditions under which the same program and same inputs produce the same behavior. Results can depend on clocks, random seeds, collection ordering, external data, or parallel scheduling.

To improve reproducibility:

- Record program version and dependency fingerprints.
- Pass clock and random seed through the execution context when needed.
- Specify evaluation order and conflict resolution.
- Use data snapshots or record read versions.
- Record execution traces and necessary action results.
- Do not rely on the ordering of unordered collections.
- Define concurrency and event ordering semantics.

Not every DSL requires fully deterministic execution. Simulation DSLs may need randomness; distributed workflows may have multiple valid schedules. In such cases, the engine needs to store enough information to explain or reproduce a specific run.

## 30. Interaction with Caches and Artifacts

Engines typically use an artifact cache to avoid reloading/recompiling programs. Runtime result caches or memoization can be used separately for pure computations.

### Executable Artifact Cache

Keys can include source fingerprint, compiler version, language version, target, and dependency fingerprint. The engine only loads an artifact if the verifier confirms compatibility.

### Do Not Arbitrarily Cache Whole Executions

Executions have side effects, read dynamic data, or depend on permissions. Returning a previous run's result could skip required actions. Only cache computation results that have explicit contracts for purity, dependencies, and freshness.

### Caching and Program Versions

An execution should bind to a specific executable version. If a program is updated while an execution is running, the engine should not silently swap remaining instructions to the new version unless an explicit migration mechanism is designed.

## 31. Testing an Execution Engine

An engine needs testing at multiple levels: expression semantics, control flow, action integration, persistence, concurrency, and recoverability.

### Evaluator Unit Tests

Test literals, variable lookups, arithmetic, comparisons, short-circuiting, null handling, and type errors.

### Control-Flow Tests

Test branches, loops, function calls, recursion, returns, exceptions, and cancellation.

### Action Dispatch Tests

Verify that the right action is called with the right parameters, capabilities are checked, and timeouts/retries are applied.

### Workflow Integration Tests

Run a complete workflow with fake services or a test environment. Verify state transitions, event outputs, and final results.

### Persistence and Recovery Tests

Checkpoint an execution, simulate a process stop, restart the engine, and verify the workflow resumes at the right node without repeating side effects outside the contract.

### Concurrency Tests

Run multiple executions and parallel branches simultaneously; check for race conditions, quotas, isolation, and state consistency.

### Security Tests

Attempt to call actions without capabilities, access another tenant's data, exceed resource budgets, and invoke unauthorized host APIs. The engine must reject them at the runtime boundary.

### Differential Tests

If both an AST interpreter and a bytecode VM exist, run the same program on both engines and compare observable results. This detects semantic discrepancies between backends.

## 32. Example Test Suite for a Workflow

For `OrderFulfillment`, the following scenarios can be constructed:

| Scenario | Expected Outcome |
|---|---|
| Valid order, payment succeeds | Reserve inventory, capture payment, create shipment, emit event, and complete. |
| Validation fails | Stop before calling subsequent actions. |
| Inventory reservation fails transiently | Retry according to limits and backoff. |
| Inventory reservation fails permanently | Transition execution to failed or error branch. |
| Payment is declined | Run compensation/rejection branch per specification. |
| Shipment service times out | Apply timeout/retry policy; do not emit false completion event. |
| Execution is cancelled | Halt subsequent steps and handle in-flight actions per contract. |
| Process crashes after action | Recovery does not repeat side effects if action has idempotency guarantees. |
| Principal lacks permissions | Reject before sensitive action and record audit. |
| Program version changes | Execution continues under pinned version or approved migration. |

Tests must verify final state, action call counts, event traces, and diagnostics—not just a single return value.

## 33. Common Design Pitfalls

**Equating the engine with the interpreter.** The engine also manages context, actions, scheduling, persistence, security, and lifecycle. An evaluator alone is insufficient for production workflows.

**Letting semantics implicitly depend on the host runtime.** Evaluation order, arithmetic, nulls, exceptions, and concurrency must be defined by the DSL.

**Allowing the DSL to call arbitrary host APIs.** This breaks security boundaries and makes programs hard to govern. Use an action registry and capabilities instead.

**Using global mutable state across executions.** Data can leak across users or tenants. Context and state require clear ownership.

**Failing to limit resources.** Infinite loops, deep recursion, or task fan-out can exhaust CPU, memory, and threads.

**Retrying every error.** Validation or authorization errors typically cannot be resolved by retrying; retrying actions with side effects can cause duplicate operations.

**Assuming distributed transactions are atomic.** Multiple services do not share a single database transaction. Sagas, compensation, or clear failure semantics are required.

**Not storing the program version in the execution.** An in-flight workflow might continue under different semantics after a new version is published.

**Not managing waiting state durably.** Long-running workflows can lose timers, subscriptions, or the current node after a restart.

**Not propagating context across async boundaries.** Principal, tenant, trace, and cancellation can be lost when tasks switch threads.

**Not mapping errors back to DSL source.** Users only see internal stack traces without knowing which rule or action caused the error.

**Making unsubstantiated exactly-once claims.** External actions may have succeeded before a worker crashed; idempotency and recovery protocols are required.

**Optimizing before measuring.** Reducing AST dispatch overhead does not help if the bottleneck is networking or persistence.

## 34. Execution Engine Design Process

A practical process may include:

1. **Identify the DSL type:** expression, rule, workflow, query, configuration, or model transformation.
2. **Specify semantics:** values, evaluation order, control flow, errors, side effects, and concurrency.
3. **Choose the execution model:** AST interpreter, IR interpreter, VM, generated code, or hybrid.
4. **Define runtime values:** data types, equality, null, conversions, and entity references.
5. **Design execution context:** inputs, principal, tenant, clock, services, deadline, and trace.
6. **Design control-flow model:** sequence, branch, loop, call, return, exception, and suspension.
7. **Design action registry:** signatures, capabilities, timeout, retry, and effect categories.
8. **Design scheduler:** queues, worker pools, timers, events, and concurrency limits.
9. **Manage state:** frames, execution state, checkpoints, persistence, and version pinning.
10. **Handle transactions:** commit, rollback, sagas, compensation, and idempotency.
11. **Enforce security:** sandboxing, least privilege, resource budgets, and tenant isolation.
12. **Add observability:** logs, metrics, traces, source mapping, and debugger.
13. **Test:** evaluator, workflow, failures, recovery, concurrency, and security.
14. **Measure performance:** profile evaluator, scheduler, connectors, and persistence on realistic workloads.

## 35. Checklist for a New Engine

Before putting an engine into use, answer:

- Does the engine consume an AST, IR, bytecode, or another artifact?
- How are artifacts versioned and verified before running?
- Are expression and control-flow semantics fully defined?
- What inputs and capabilities does the execution context contain?
- How are variables, scopes, closures, and runtime values managed?
- By what identity are actions resolved and dispatched?
- At what point are permissions checked?
- How are async, parallel, timers, and events orchestrated?
- Are there limits on CPU, memory, recursion, tasks, and duration?
- How do errors, retries, timeouts, cancellation, and compensation work?
- Does execution state require durable persistence?
- Which program version does a workflow resume on?
- Do actions have idempotency contracts?
- Do diagnostics map back to DSL source?
- Are logs, traces, and audits sufficient for investigation without exposing sensitive data?
- How is the engine tested across different backends or interpreters?

## 36. Expected Deliverables After Designing an Execution Engine

A complete execution engine design typically produces:

- **Execution model:** AST interpreter, IR interpreter, VM, generated code, or hybrid architecture.
- **Runtime architecture:** loader, verifier, evaluator, value manager, dispatcher, scheduler, and state store.
- **Execution lifecycle:** created, validating, ready, running, suspended, completed, failed, and cancelled.
- **Execution context:** inputs, scopes, principal, tenant, clock, service capabilities, deadline, and trace context.
- **Runtime semantics:** expression evaluation, control flow, function calls, exceptions, and concurrency.
- **Action contract:** signatures, permissions, timeouts, retries, side effects, and idempotency.
- **State/persistence model:** checkpoints, durable execution, version pinning, and recovery.
- **Failure model:** error propagation, cancellation, compensation, and operational recovery.
- **Security model:** sandboxing, least privilege, resource quotas, and isolation.
- **Observability model:** logs, metrics, distributed traces, DSL traces, and debugger.
- **Test strategy:** evaluator, integration, recovery, concurrency, security, and differential testing.
- **Performance strategy:** profiling, batching, streaming, caching, and resource limits.

The execution engine is the component that turns DSL semantics into actual behavior. A reliable engine must clearly define how to evaluate expressions, control flow, manage context, invoke actions, handle asynchrony, and maintain state. For long-running workflows or distributed systems, it must also address persistence, retries, compensation, versioning, and crash recovery. Only when the runtime has security boundaries, resource limits, diagnostics tied to DSL source, and full observability can DSL programs be executed safely, predictably, and reliably in production applications.
