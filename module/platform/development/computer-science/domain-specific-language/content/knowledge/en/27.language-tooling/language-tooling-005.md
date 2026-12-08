# Debugger

When a program written in a Domain-Specific Language (DSL) produces unexpected results, developers need to know which steps the program executed, how variable values changed, and which conditions caused a particular branch to be taken. Reading source code or adding log statements can help locate the cause, but it is often slow and hard to follow when programs have many steps, nested scopes, or external service calls. A **debugger** is a tool that allows systematically observing and controlling program execution.

For a DSL, the debugger must understand the language's structure and semantics. It needs to map positions in DSL code to AST nodes or compiled instructions, display variables by scope, explain execution steps, manage breakpoints, and report errors at the right source locations. If the DSL describes workflows, queries, business rules, or data models, the debugger also needs to surface domain concepts such as entities, steps, actions, events, and transactions.

A debugger is not solely for interpreter authors. It is part of the DSL development toolkit, working together with the parser, runtime, source maps, symbol tables, editor, and debug protocol. A good debugger helps users understand why a program behaves as it does, reproduce bugs, and verify fixes.

This lesson covers the role and architecture of a DSL debugger, breakpoints, stepping, call stacks, inspection, watch expressions, source mapping, debug adapters, error handling, workflow execution, security, performance, and how to test the tool.

## 1. What is a Debugger?

A debugger is a tool that supports observing program state at runtime and controlling execution progress to find the root cause of bugs or unexpected behavior.

Core capabilities typically include:

- Setting and removing breakpoints.
- Running, pausing, and resuming the program.
- Stepping through execution.
- Inspecting the call stack or execution stack.
- Viewing variable and expression values.
- Tracking state changes.
- Inspecting errors, exceptions, and runtime diagnostics.
- Navigating from runtime state back to source code.
- Resuming execution after inspection.

For a DSL, these capabilities should reflect its specific execution model. For instance, a workflow may have running steps, waiting steps, completed steps, and failed steps. A debugger for a workflow DSL should display these statuses instead of only presenting generic stack frames.

### 1.1. Debugging vs. Logging

Logging records events or values while a program runs. A debugger lets users pause at a point, inspect current state, and control the next step.

| Tool | How It Works | When Appropriate |
|---|---|---|
| Logging | Writes events and data to logs | Monitoring production, execution history |
| Tracing | Records timing and flow relationships across components | Analyzing workflows or distributed systems |
| Debugger | Pauses, inspects, and controls execution | Investigating reproducible bugs, understanding logic |
| Profiler | Measures time, CPU, memory, and resources | Finding performance bottlenecks |

These tools complement each other. Logs show what happened previously; traces reveal relationships between steps; debuggers allow pausing and inspecting state at a specific moment.

### 1.2. DSL Debuggers vs. Host-Language Debuggers

A DSL typically runs inside an interpreter, runtime, or engine written in Java, Kotlin, JavaScript, or another host language. Using only the host-language debugger exposes interpreter stack frames while obscuring which DSL line is being evaluated.

For example, a Java debugger might pause inside a method named `evaluateBinaryExpression`. The DSL user needs to know that the program is evaluating the expression:

~~~text
order.total * taxRate
~~~

and that the current value of `order.total` is `250000` and `taxRate` is `0.1`.

A DSL debugger must provide an abstraction tailored to DSL authors, while optionally retaining the ability to drill down into the host runtime when needed by tool developers.

### 1.3. Debugging and Program Correctness

Debugging aids observation and investigation, but it does not by itself prove a program is correct. A program that passes a breakpoint without throwing an exception can still violate business rules. Combine debugging with validation, tests, assertions, and data checks.

## 2. DSL Debugger Architecture

A debugger architecture typically comprises an editor or debug client, a debug adapter, an instrumented runtime, and metadata mapping execution back to the DSL.

~~~text
User
    |
    v
DSL Editor / Debug UI
    |
    v
Debug Client
    |
    | Debug Protocol
    v
Debug Adapter
    |
    +--> Breakpoint Manager
    +--> Stack / Scope Inspector
    +--> Variable Evaluator
    +--> Source Mapper
    |
    v
DSL Runtime / Interpreter
    |
    +--> Execution Controller
    +--> Runtime Frames
    +--> Event and Error Hooks
    +--> Source Locations
    |
    v
DSL Program
~~~

The editor displays the UI. The debug client sends requests such as launch, set breakpoints, step, and inspect. The debug adapter translates those requests into runtime operations. The runtime emits events when reaching pause points, creating frames, or raising errors.

### 2.1. System Components

**Debug client:** the user interface, usually an IDE or editor. It displays breakpoints, call stacks, variables, watch expressions, and execution status.

**Debug adapter:** the translation layer between the debug protocol and the runtime's specific API. It manages debug sessions, client requests, and runtime events.

**Execution controller:** the component capable of pausing, resuming, or stepping execution. It must coordinate with schedulers if the DSL includes workflows or async execution.

**Breakpoint manager:** tracks breakpoints by source location, conditions, hit counts, and verified status.

**Frame and scope inspector:** provides stack frames, local variables, parameters, environment variables, and current objects.

**Source mapper:** maps executing instructions, AST nodes, or generated code back to DSL files and ranges.

**Variable evaluator:** retrieves and formats variable values or evaluates expressions within the selected frame's context.

### 2.2. Interpreter and Debugger

An interpreter typically traverses the AST and evaluates nodes. This is a natural point to emit debug events:

~~~text
evaluate(node, context):
  notifyBeforeNode(node, context)
  result = evaluateNode(node, context)
  notifyAfterNode(node, context, result)
  return result
~~~

Events need not be emitted on every node. The debugger may pause only at statements, actions, or executable positions. Emitting events too densely can noticeably slow down the runtime.

### 2.3. Debugging Compiled Code

If the DSL compiles to bytecode or host code, the debugger needs source maps or debug metadata to link instructions back to DSL code. If generated code omits source information, breakpoints may land on Java or JavaScript lines invisible to DSL users.

### 2.4. Debug Sessions

A debug session can move through these states:

~~~text
Created
  |
  v
Initialized
  |
  v
Running <------+
  |            |
  v            |
Paused         |
  |            |
  +-- Resume --+
  |
  v
Terminated
~~~

The session must manage the process or runtime instance, breakpoints, threads/tasks, frames, source maps, and termination state. When the session ends, associated resources must be released.

## 3. Preparing the Runtime for Debugging

A debugger works well only if the runtime exposes sufficient observation and control points.

### 3.1. Execution Events

The runtime can emit events such as:

- `StatementStarted`.
- `StatementCompleted`.
- `ExpressionEvaluated`.
- `FunctionEntered`.
- `FunctionExited`.
- `StepStarted`.
- `StepCompleted`.
- `BreakpointReached`.
- `ExceptionRaised`.
- `WorkflowSuspended`.
- `WorkflowResumed`.
- `ExecutionTerminated`.

Not every event must be sent to the client. The adapter can filter and aggregate events to avoid flooding messages.

### 3.2. Source Locations on Nodes

The parser should retain source spans on AST nodes:

~~~text
SourceSpan
  documentUri
  startLine
  startColumn
  endLine
  endColumn
~~~

The runtime carries source spans along with nodes or instructions. When paused, the debugger uses this information to highlight the corresponding DSL segment.

Line numbering, column indexing, encoding, and range conventions must align with the editor or debug protocol. Some protocols use 0-based indices and UTF-16 code units; never assume conventions without verifying.

### 3.3. Execution Frames

A frame can store:

~~~text
ExecutionFrame
  frameId
  functionOrStep
  sourceLocation
  localEnvironment
  parentFrame
  currentObject
  instructionPosition
~~~

A frame represents a single call to a function, operation, or equivalent execution unit. It enables the debugger to display variables and the current position.

### 3.4. Debug Hooks

An interface can decouple the runtime from direct UI dependencies:

~~~java
interface DebugHooks {
    void beforeStatement(
        RuntimeFrame frame,
        SourceLocation location
    );

    void afterStatement(
        RuntimeFrame frame,
        SourceLocation location
    );

    void onException(
        RuntimeFrame frame,
        Throwable error,
        SourceLocation location
    );
}
~~~

When no debugger is attached, the implementation can be a no-op. When debug mode is enabled, the runtime attaches the appropriate adapter or listener.

### 3.5. Enable Only Necessary Instrumentation

A runtime can run in normal mode or debug mode. Debug mode may retain extra metadata, capture frame snapshots, or emit detailed events. Avoid paying this cost on every run when debugging is not needed.

## 4. Breakpoints

A breakpoint is a point where the runtime pauses when execution reaches the specified location and the breakpoint condition is satisfied.

Users typically set breakpoints by clicking the editor gutter next to an executable line.

DSL example:

~~~text
workflow processOrder(order) {
  validate(order)
  reserveInventory(order)
  chargePayment(order)
  publishConfirmation(order)
}
~~~

Setting a breakpoint at `chargePayment` pauses the debugger before or when this action begins, according to defined semantics.

### 4.1. Line Breakpoints vs. Node Breakpoints

Line breakpoints attach to a line number. However, a single line may contain multiple statements or none at all.

For example:

~~~text
if order.total > 0 { chargePayment(order) }
~~~

One line holds both a condition and an action. The debugger must map the breakpoint to a specific executable node or pick the nearest valid pause point.

Node or source-range breakpoints are more accurate because they bind to an AST node or instruction. Editors can still display the icon in the line gutter.

### 4.2. Verified Breakpoints

When a user sets a breakpoint, the adapter must verify whether that location can pause.

A breakpoint can be in several states:

- Verified: the runtime successfully bound the breakpoint.
- Pending: the document or source map is not ready yet.
- Unverified: the location is non-executable or unmappable.
- Disabled: the user disabled the breakpoint.

The editor should indicate unverified breakpoints rather than showing them as active.

### 4.3. Conditional Breakpoints

A conditional breakpoint pauses only when a condition expression evaluates to true.

For example, pause only when an order total exceeds 1,000,000:

~~~text
order.total > 1000000
~~~

The condition evaluates within the frame's context at the breakpoint. It should be a pure expression or strictly limit side effects. If a condition invokes actions or mutates state, the debugger itself alters the program being observed.

### 4.4. Hit Counts

Hit counts pause execution after a location has been executed a given number of times.

For example:

- Pause on the 10th hit.
- Pause when hit count exceeds 100.
- Pause every 50 hits.

Hit counts are useful when a bug occurs only after many loop iterations or multiple processed records.

### 4.5. Logpoints

A logpoint emits a message when execution passes a location without pausing. It combines the convenience of logging with precise source-mapped placement.

For example:

~~~text
Order {order.id} total={order.total}
~~~

Logpoints should support controlled placeholders and avoid executing expressions with unintended side effects.

### 4.6. Exception or Diagnostic Breakpoints

The debugger can pause when an exception is thrown, a runtime diagnostic occurs, or a workflow step fails.

Options may include:

- Pause on all thrown exceptions.
- Pause only on uncaught exceptions.
- Pause on a specific domain error category.
- Pause on constraint violations.
- Pause when an action returns a failure status.

Distinguish exceptions caught within the program from exceptions escaping outward.

### 4.7. Breakpoints in Generated Code

If the DSL generates code, breakpoints should bind to the DSL source. Generated code may span multiple lines for one source node, or one source line may generate multiple instructions. The source map must define valid pause points and how to highlight them.

## 5. Execution Control: Continue and Step

Debuggers provide control commands to move through a program.

### 5.1. Continue

Continue resumes execution until the next breakpoint, configured exception, or program termination.

If the runtime has multiple tasks, continue can resume all tasks or only the selected task depending on the execution model.

### 5.2. Step Over

Step Over executes the current statement. If the statement calls a function, the debugger does not enter each statement inside that function; it pauses at the next position in the caller.

For example:

~~~text
calculateTotal(order)
publishResult()
~~~

Stepping over `calculateTotal` executes the function and pauses at `publishResult`, provided no breakpoints or exceptions trigger inside it.

### 5.3. Step Into

Step Into enters the function or operation invoked at the current position.

When positioned at:

~~~text
calculateTotal(order)
~~~

Step Into can open the `calculateTotal` frame so the user can inspect internal calculations.

If the call enters a native library or action without DSL source, the debugger must decide how to handle it: show a native frame, skip the implementation, or pause at the call boundary.

### 5.4. Step Out

Step Out continues until the current frame finishes and returns to its caller.

It is useful when a user has stepped deep into a function and wants to return to the main flow.

### 5.5. Step Back

Step Back returns to an earlier execution state. This is harder than forward stepping because the runtime must retain snapshots or event histories sufficient for restoration.

Not every runtime supports reverse debugging. If state restoration is unavailable, the UI should not present Step Back as an active command.

### 5.6. Stepping by DSL Concepts

A workflow DSL can offer domain-level stepping:

- Step Into Action.
- Step Over Workflow Step.
- Step Out of Sub-workflow.
- Continue to Next Event.
- Pause Before Commit.

This abstraction is more helpful than stepping through individual AST nodes when users care about business progress.

## 6. Call Stack and Execution Stack

The call stack displays the active chain of calls at the moment of pause.

For example:

~~~text
processOrder(order)
  -> calculateTotal(order)
      -> calculateTax(total, rate)
~~~

The top frame is typically the currently executing position. Users can select other frames to inspect variables within those frames' scopes.

### 6.1. Frame Contents

A frame can display:

- Function, operation, or workflow step name.
- Source file and line.
- Parameters.
- Local variables.
- Current object.
- Caller frame.
- Async or suspended status.
- Return value if retained by the runtime.

### 6.2. Interpreter Frames

If a DSL runs in an interpreter, the host stack may consist of just a few repeating methods:

~~~text
Interpreter.evaluate
Interpreter.evaluate
Interpreter.invoke
Interpreter.evaluate
~~~

This stack is unhelpful to DSL authors. The runtime should maintain separate logical frames reflecting DSL functions and workflows.

### 6.3. Workflow Frames

Workflows may not correspond directly to a traditional call stack. A step may be scheduled, pause waiting for an event, and resume later.

The debugger can display an execution tree:

~~~text
processOrder
  |
  +-- validateOrder       Completed
  |
  +-- reserveInventory    Completed
  |
  +-- chargePayment      Paused
  |
  +-- publishReceipt      Pending
~~~

An execution tree helps users follow progress even without a linear call stack.

### 6.4. Stack Frames and Async Tasks

A workflow may spawn parallel tasks. Each task has its own logical stack and may have parent-child relationships.

The debugger must allow selecting which task to inspect, display statuses of other tasks, and avoid mixing frames between tasks.

### 6.5. Stack Depth

Recursion or deep nesting can create large stacks. The UI can cap initially displayed frames and expand on demand. The runtime must enforce depth limits or runaway recursion detection if the DSL executes untrusted programs.

## 7. Variable and Scope Inspection

Variable inspection lets users inspect current values of variables, parameters, and properties in the selected frame.

For example:

~~~text
Locals
  orderId: "ORD-1024"
  subtotal: 250000
  taxRate: 0.1
  total: 275000

Current object
  Order
    status: "PENDING"
    items: 3
~~~

### 7.1. Local Variables

Local variables exist only within the current scope or frame. Selecting a different frame must update the locals list accordingly.

### 7.2. Closures and Captured Variables

A function can use variables from its enclosing declaration scope. The debugger should separate local variables from captured variables if the DSL supports closures.

For example:

~~~text
function makeThreshold(limit) {
  return function(order) {
    return order.total >= limit
  }
}
~~~

In the closure, `limit` is not local to the inner function, yet it remains preserved in the captured environment.

### 7.3. Global and Module Variables

Variables in module scope or the runtime environment can be displayed separately. Do not mix all bindings into an undifferentiated list, as users need to see where variables are declared.

### 7.4. Current Object

For DSLs with `this` or a context receiver, the debugger should show the current object. Users need to know which object supplies a property when multiple contexts are nested.

### 7.5. Lazy Values and Computed Properties

Some values are computed only upon access. When a debugger expands a variable, invoking a getter may trigger computation or I/O. The runtime should distinguish:

- Already materialized values.
- Purely computed values.
- Unevaluated lazy values.
- Properties requiring service calls or data access.

The debugger should avoid triggering side effects merely because a user expands a variable tree.

### 7.6. Large Object Graphs

A variable may reference a large object or a collection of thousands of items. The UI should support lazy expansion, pagination, and element limits. Do not serialize an entire object graph in a single response.

### 7.7. Sensitive Values

Debuggers may expose emails, tokens, personal information, or payment data. The runtime and adapter must apply masking or reject inspection based on user permissions.

## 8. Watch Expressions and Evaluate

Watch expressions allow users to monitor an expression while the program runs or is paused.

For example:

~~~text
order.total
order.items.size()
order.total + shippingFee
~~~

When the debugger pauses, expressions evaluate in the context of the selected frame.

### 8.1. Watch Expressions

A watch list retains user-added expressions. On each pause, the debugger can refresh results.

A watch can have statuses:

- Evaluated: value computed.
- Error: expression invalid or threw an error.
- Unavailable: no valid context available.
- Pending: waiting for result.
- Disabled: temporarily turned off by the user.

### 8.2. Evaluating in the Console

The debug console allows entering expressions or statements to evaluate in the current context.

Distinguish between:

- Evaluate expression: computes a value only.
- Execute statement: may mutate state.
- REPL command: debugger-specific control command.

Do not assume every console entry is a pure expression. An assignment or action can alter the program being debugged.

### 8.3. Side Effects in Evaluate

For example:

~~~text
order.total = 0
sendPayment(order)
~~~

If the debugger permits executing such statements, program state changes. Some debuggers offer a read-only evaluation mode; others allow mutation with warnings or confirmation.

Policies must be clear and consistent. Watch expressions should favor pure expressions; the console can offer state-mutation capabilities separately.

### 8.4. Evaluation Context

Expressions must evaluate within the frame and scope selected by the user. If the frame has exited or the task was cancelled, the debugger must report that the context is no longer available.

### 8.5. Timeouts and Limits

A watch expression might invoke an expensive function or scan a huge collection. The debugger should bound evaluation time, depth, and resources. Do not let one watch hang the entire debug session.

## 9. Source Mapping and Debug Metadata

Source mapping links execution positions back to DSL locations. This component is especially important when the DSL is compiled or transpiled into host code.

### 9.1. AST Interpreter

In an AST-walking interpreter, each node carries a source span. When a node begins evaluation, the runtime can report that location directly.

### 9.2. Generated Code

Suppose the DSL:

~~~text
workflow processOrder(order) {
  chargePayment(order)
}
~~~

compiles to Java:

~~~java
public void processOrder(Order order) {
    paymentService.charge(order);
}
~~~

An error on the `paymentService` call line should be displayed on the `chargePayment` line in the DSL. Debug metadata can map Java ranges or instructions back to DSL source spans.

### 9.3. Source Maps

A mapping record can take the form:

~~~text
GeneratedLocation
  generatedFile
  generatedRange
  sourceFile
  sourceRange
  sourceNodeId
~~~

One source node may generate multiple code fragments; multiple source nodes may contribute to a single generated code segment. Mappings can therefore be one-to-many or many-to-one.

### 9.4. Breakpoint Resolution

When a client sends a breakpoint on a DSL line, the adapter must:

1. Identify executable nodes on that line.
2. Find the corresponding instruction or runtime location.
3. Attach the breakpoint.
4. Return the verified status and actual location if adjusted from the request.

If a line contains only a comment or a declaration producing no instructions, the adapter can shift the breakpoint to the next statement according to documented rules, or mark it invalid.

### 9.5. Source Maps and Versions

Source maps must match the exact code being executed. If a DSL file changes after compilation while the runtime executes an old artifact, breakpoints can pause on the wrong lines.

You can attach a source hash or build ID to debug metadata to detect mismatches.

### 9.6. Macros and Expansions

If the DSL supports macros or template expansion, one source snippet can expand into many nodes. The debugger may need to show both the call site and the macro definition site.

Users may want to step into an expansion or treat the macro as a single unit. This is a UI decision and requires preserving traceability to both locations.

## 10. Debugging in Editors and Language Servers

Editors need UI and protocols to control debug sessions. While the Language Server Protocol mainly handles language features like completion and diagnostics, debugging typically uses the Debug Adapter Protocol (DAP) or custom integration.

### 10.1. Debug Adapter Protocol

DAP is a JSON-based protocol allowing editors and debug adapters to exchange requests such as:

- Initialize.
- Launch or Attach.
- SetBreakpoints.
- ConfigurationDone.
- Continue.
- Next.
- StepIn.
- StepOut.
- Pause.
- StackTrace.
- Scopes.
- Variables.
- Evaluate.
- Disconnect.

Exact request names and capabilities depend on the protocol version and client.

### 10.2. Debug Adapter

The adapter translates DAP requests into DSL runtime API calls:

~~~text
DAP Continue
    |
    v
Adapter
    |
    v
runtime.resume()

DAP StackTrace
    |
    v
Adapter
    |
    v
runtime.getLogicalFrames()
~~~

The adapter also translates runtime events into stopped, continued, output, breakpoint, or terminated events for the editor.

### 10.3. Launch and Attach

Launch instructs the adapter to start a DSL program in debug mode.

Attach connects to an already-running runtime or process configured to permit debugging.

For a DSL embedded in a server application, attach can be helpful for investigating a specific execution. Authentication and authorization are required because a debugger can inspect sensitive data and control execution.

### 10.4. Debug Configuration

An editor can use a configuration such as:

~~~json
{
  "type": "dsl",
  "request": "launch",
  "name": "Debug order workflow",
  "program": "workflows/process-order.dsl",
  "arguments": {
    "orderId": "ORD-1024"
  },
  "stopOnEntry": true
}
~~~

This is an illustrative configuration. The adapter must define a configuration schema, validate paths and parameters, and construct an appropriate execution context.

### 10.5. Debug Console and Variables View

Editors typically provide panels for:

- Breakpoints.
- Call Stack.
- Variables.
- Watch.
- Debug Console.
- Output.
- Threads or Tasks.

A DSL debugger should supply domain-appropriate names and structures, such as Workflow Steps or Current Entity, rather than relying solely on host-runtime terminology.

### 10.6. Differences Between a Language Server and a Debug Adapter

A Language Server answers questions about source code: what symbol is this, what type is it, what diagnostics apply, what completions fit.

A Debug Adapter answers questions about a run: where is it paused, which frames are active, what values do variables hold, what is the next step.

Both components can share the parser, symbol index, and source maps, but they have distinct lifecycles and protocols.

## 11. Debugging Expression and Query DSLs

An expression or query DSL may lack deep call stacks. The debugger should offer visibility into evaluation steps and intermediate values.

For example:

~~~text
query expensiveOrders {
  from Order
  where status == PAID
    and total >= minimumAmount
  select {
    id,
    totalWithTax: total * (1 + taxRate)
  }
}
~~~

### 11.1. Stepping Through a Query Pipeline

The debugger can display the pipeline:

~~~text
Source: Order
   |
   v
Filter: status == PAID
   |
   v
Filter: total >= minimumAmount
   |
   v
Projection: id, totalWithTax
   |
   v
Result rows
~~~

Users can inspect record counts before and after each step, predicate values, and sample rows.

### 11.2. Inspecting Predicates

When a predicate returns false, the debugger can explain which subcondition failed:

~~~text
status == PAID       true
total >= minimum     false
overall predicate    false
~~~

This is far more informative than merely pausing on a query line without explaining why a record was filtered out.

### 11.3. Large Data and Lazy Evaluation

Queries may process large datasets or streams. The debugger should not materialize the entire result set just for display. Limit sample rows, use pagination, and provide summary statistics.

### 11.4. Data Privacy

Sample rows may contain personal data. The debugger must obey data access policies and mask sensitive fields before sending them to the UI.

## 12. Debugging Workflows and Actions

Workflow DSLs often have multiple steps, conditional branches, retries, waits, and service calls.

For example:

~~~text
workflow processOrder(order) {
  step validate {
    validateOrder(order)
  }

  step reserve {
    reserveInventory(order)
  }

  step charge {
    chargePayment(order)
  }

  step notify {
    publishConfirmation(order)
  }
}
~~~

### 12.1. Workflow Timeline

The debugger can show a timeline:

| Step | Status | Time |
|---|---|---|
| validate | Completed | 10:00:01 |
| reserve | Completed | 10:00:02 |
| charge | Paused | 10:00:03 |
| notify | Pending | — |

Timestamps are illustrative. A real UI needs to distinguish start time, end time, and duration.

### 12.2. Breakpoints Before and After Actions

An action can have breakpoints before invocation, after returning a result, or on failure.

- Before action: inspect inputs and permissions.
- After action: inspect outputs.
- On failure: inspect error and retry state.
- Before commit: inspect data about to be persisted.

Not every action can safely pause mid-flight. An action holding a transaction or lock may require a bounded pause duration.

### 12.3. Async Waits and External Events

If a workflow is waiting for a message or timer, the debugger can display a `Waiting` status along with the wait reason. Users need to distinguish a hung program from a program validly awaiting an event.

### 12.4. Retries and Compensation

The debugger should show attempt numbers, previous errors, delays, and compensation status if the workflow supports retries or saga-like behavior.

When resuming, clarify whether the same attempt is continuing or a new attempt is starting. Stepping operations must not replay a side-effecting action without warning or safeguards.

### 12.5. Breakpoints in Parallel Workflows

If two branches run concurrently, a breakpoint in one branch can pause only that task or the entire workflow. Policy must be explicit so users know whether sibling branches continue executing.

## 13. Exceptions, Runtime Errors, and Stop Handling

A debugger can pause when the runtime detects an error. Categorizing exceptions helps users pinpoint root causes.

### 13.1. Exception Breakpoints

Stopping can be configured when:

- An exception is thrown.
- An exception goes uncaught.
- A domain error belongs to a specific category.
- An assertion fails.
- A constraint violation occurs.
- An action returns a failure.

### 13.2. Handled Exceptions

If the DSL supports `try/catch`, users may want to pause where an exception is thrown even if it will be caught, or pause only when an exception escapes all handlers.

The debugger should offer choices matching runtime semantics.

### 13.3. Runtime Diagnostics

Some errors are not host exceptions. For example, a DSL may return `Result.Error`, mark a workflow step `Failed`, or emit a domain diagnostic from a validator.

The runtime should provide a unified abstraction for failure events while preserving specific error types and causes for accurate UI presentation.

### 13.4. Error Source Locations

When a host action throws an exception, the host stack trace may point into an adapter or library. The debugger should preserve the DSL call site's source location while also making native details available for deep investigation.

### 13.5. Error Details and Sensitive Data

User-facing messages can be concise, while internal diagnostics retain causes, correlation IDs, and stack traces. Never send secrets, credentials, or full sensitive payloads to unprotected UIs or logs.

## 14. Coordinating Logging, Tracing, and Debugging

In a DSL system spanning multiple services, a single debug session cannot reveal the entire history. Logging and tracing provide context beyond the paused process.

### 14.1. Correlation IDs

Each execution can carry an execution ID or correlation ID. When a workflow calls an external service, the ID propagates through requests to link logs and traces.

### 14.2. Distributed Traces

Traces can display spans for:

- The DSL workflow.
- Workflow steps.
- Action invocations.
- Database queries.
- HTTP requests.
- Message publishing or consumption.

The debugger can display a trace link or correlation ID so users can jump into an observability tool.

### 14.3. Logpoints and Structured Logging

Logpoints should produce structured events when possible:

~~~json
{
  "executionId": "exec-42",
  "step": "charge",
  "orderId": "ORD-1024",
  "total": 275000
}
~~~

This format is easier to filter and aggregate than unstructured text. Sensitive data must still be masked.

### 14.4. Production Debugging

Pausing a production execution can impact users and hold transactions or resources. Consequently, production environments usually favor tracing, snapshots, or bounded diagnostics. If live debugging is allowed, strict authorization, auditing, timeouts, and isolation are required.

## 15. Reverse Debugging and Execution History

Reverse debugging enables viewing previous states and stepping backward through executed steps.

### 15.1. Record and Replay

One approach records necessary events and inputs:

~~~text
Execution History
  1. WorkflowStarted
  2. OrderLoaded
  3. ValidationPassed
  4. InventoryReserved
  5. PaymentRequested
~~~

During replay, the runtime reconstructs state from history. However, if an action called an external service, replay must not trigger the side effect again. Use recorded results or mock adapters instead.

### 15.2. Snapshots

The runtime can store snapshots of the environment, stack, and workflow state at checkpoints. When stepping backward, it restores the nearest prior snapshot and replays subsequent events.

### 15.3. Deterministic Replay

For replay to match accurately, record or control:

- Inputs.
- Timestamps.
- Random values.
- Service call results.
- Externally received events.
- Scheduling order.
- Transaction boundaries.
- DSL and runtime versions.

If any factor influencing execution is missing, replay may diverge from the original run.

### 15.4. Costs and Limitations

Execution histories can grow large and contain sensitive data. Bound retention periods, storage limits, access permissions, and masking rules. Reverse debugging fits development environments or workflows explicitly designed for replayability.

## 16. Debuggers for Compiled DSLs and Generated Runtimes

Some DSLs compile into Java, JavaScript, bytecode, or an IR before execution.

### 16.1. Preserving Debug Metadata

The compiler can emit metadata containing:

- Source files and source ranges.
- Node IDs.
- Generated instruction ranges.
- Logical function names.
- Parameter and local variable mappings.
- Type metadata.
- Inline or macro expansion mappings.

This metadata can be bundled with the artifact or stored in a sidecar file.

### 16.2. Logical Variable Mapping

Compilers may optimize or rename variables. The debugger must map DSL variables to their storage locations in the generated runtime.

A DSL variable might reside in a register, stack slot, closure cell, or field. The debug adapter should present the DSL name and value rather than exposing compiler-generated names.

### 16.3. Inlining and Optimization

Compilers may inline functions or eliminate unused variables. The debugger must decide whether original logical frames can still be displayed.

Debug builds may disable certain optimizations to keep stepping and variable inspection accurate. However, behavioral differences between debug builds and production builds must be controlled to prevent surprises.

### 16.4. Generated Code View

Opening generated code can be permitted for tooling developers, while DSL authors should see DSL source by default. The UI can offer toggling between source view and generated view when metadata is available.

## 17. Debugging in Concurrent Environments

A DSL may run multiple threads, tasks, or workflow executions simultaneously.

### 17.1. Thread and Task Views

The debugger should show active execution threads or logical tasks. A task can be running, waiting, paused, or terminated.

Task names should carry domain context, such as `order-1024/charge`, instead of generic labels like `thread-17`.

### 17.2. Pause All vs. Pause Selected Task

When hitting a breakpoint, the debugger can:

- Pause only the task that hit the breakpoint.
- Pause all executions.
- Pause tasks related to the current task.

The choice depends on the runtime. Pausing one task may let other tasks keep mutating data the user is inspecting.

### 17.3. Race Conditions

A bug may appear only when two tasks update the same state concurrently. Pausing one task alters timing and may cause the bug to vanish.

The debugger can provide event traces, task histories, and synchronization views to help investigate. Never treat a bug disappearing under the debugger as proof that it is fixed.

### 17.4. Deadlocks and Wait States

In runtimes with locks or transactions, the debugger can show which resource a task is waiting on. If the runtime tracks a lock graph, the UI can help identify wait cycles.

### 17.5. Pause Safety

Not every point is safe to pause. The runtime must identify safe points, especially during data structure updates or lock acquisition. Breakpoints may take effect only at the next safe point.

## 18. Security and Permissions in Debugging

Debuggers typically possess broad authority to observe data and control execution. This is a sensitive capability.

### 18.1. Authentication and Authorization

Define who is permitted to:

- Launch debug sessions.
- Attach to running executions.
- View variables and payloads.
- Evaluate expressions.
- Modify values.
- Resume or cancel executions.
- View stack traces and sensitive logs.

Debugging permissions do not necessarily equal source-read or workflow-execution permissions.

### 18.2. Tenant Isolation

In multi-tenant environments, a user may attach only to executions belonging to their authorized tenant and scope. Never trust a client-supplied execution ID without verifying ownership.

### 18.3. Data Masking

Variables or fields can be marked as secrets, personal data, or restricted:

~~~text
property accessToken: Secret
property customerEmail: PersonalData
~~~

The debugger can show masked values or merely indicate whether a value is set. Masking policies must apply uniformly across Variables, Watch, Evaluate, logpoints, and exports.

### 18.4. Expression Evaluation

Allowing arbitrary expression entry can open pathways to invoke actions, access files, or run host code if the evaluator is unconstrained.

A read-only mode should allow only pure expressions. Mutation or command modes need dedicated permissions and auditing.

### 18.5. Debug Ports and Remote Attach

Debug endpoints should not be exposed publicly. Require authentication, TLS or equivalent secure channels, network restrictions, session timeouts, and audit logging.

### 18.6. Resource Limits

Watch expressions, object expansion, or stepping can consume significant CPU and memory. Cap concurrent requests, evaluation duration, displayed elements, and payload sizes.

## 19. Performance and User Experience

A debugger alters program timing characteristics. Some runtimes slow down noticeably with instrumentation enabled.

### 19.1. Debug Event Overhead

Emitting events on every AST node creates overhead. You can instrument only statements, function boundaries, actions, and breakpoint candidates. When users need finer-grained stepping, the runtime can enable higher-detail modes.

### 19.2. Lazy Inspection

Do not load all variables and entire object graphs immediately on pause. Fetch top-level lists first, then expand on demand.

### 19.3. Batching

If the UI needs multiple values, the adapter can batch requests per frame or scope to cut round trips, while still respecting response size limits.

### 19.4. Fast Responsiveness

Breakpoints and pauses should respond within reasonable latency. Expensive object graph fetches or complex evaluations can run asynchronously with progress indicators.

### 19.5. Clear Status Reporting

The UI should clearly distinguish:

- Running.
- Paused at breakpoint.
- Paused by user.
- Waiting for external event.
- Evaluating watch.
- Terminated.
- Disconnected.
- Failed to attach.

This keeps users from confusing a waiting execution with a frozen one.

## 20. Testing a Debugger

A debugger is a complex tool requiring tests across protocol, runtime, source mapping, and UX.

### 20.1. Breakpoint Tests

Test:

- Breakpoints on valid statements.
- Breakpoints on non-executable lines.
- Conditional breakpoints (true and false).
- Hit counts.
- Breakpoints inside functions.
- Breakpoints inside nested workflows.
- Breakpoints in generated code via source maps.

### 20.2. Stepping Tests

Test Continue, Step Over, Step Into, and Step Out with:

- Function calls.
- Nested blocks.
- Loops.
- Exceptions.
- Async tasks.
- Workflow steps.
- Native actions.

Verify stop locations and active frames.

### 20.3. Variable Inspection Tests

Test:

- Local variables.
- Parameters.
- Closure captures.
- Global/module variables.
- Current object.
- Null and uninitialized values.
- Large collections.
- Cyclic object graphs.
- Masked sensitive values.

### 20.4. Source Mapping Tests

For each source node, verify generated locations or instruction mappings. Cover one-to-many generation, many-to-one instruction generation, and macro expansions.

### 20.5. Protocol Tests

Verify request/response handling, event ordering, cancellation, reconnection, and client capabilities. The adapter must handle malformed requests without crashing the runtime.

### 20.6. Security Tests

Verify unauthorized users cannot attach, inspect other tenants, evaluate side-effecting expressions, or read secrets. Test timeouts and payload limits.

### 20.7. Performance Tests

Compare execution times with debugging off, instrumentation on, and paused at breakpoints. Verify expanding large objects or evaluating many watch expressions does not hang the UI or runtime.

### 20.8. End-to-End Tests

Create a DSL fixture, launch via the editor or debug adapter, set breakpoints, inspect variables, step, and terminate the session. Verify both UI-facing outputs and runtime states.

## 21. Example: Investigating an Order Total Calculation Bug

Consider the workflow DSL:

~~~text
workflow calculateOrder(order) {
  let subtotal = order.items.sum(item.price)
  let tax = subtotal * taxRate
  let total = subtotal + tax + shippingFee

  if total > creditLimit {
    rejectOrder(order)
  } else {
    approveOrder(order)
  }
}
~~~

Users notice an order was rejected even though the expected total was below `creditLimit`.

### 21.1. Setting a Breakpoint

Set a breakpoint on the `total` calculation line or the `if` condition. Run the workflow with a specific order.

When paused, the debugger displays:

~~~text
Frame: calculateOrder
Locals:
  subtotal = 500000
  tax = 50000
  shippingFee = 30000
  total = 580000
  creditLimit = 550000
~~~

The values show that `total > creditLimit` is true. The bug may lie not in the `if` branch itself, but in the source of `creditLimit` or the business rules.

### 21.2. Inspecting Expressions

Add watches:

~~~text
order.customer.creditLimit
subtotal + tax
subtotal + tax + shippingFee
~~~

If `creditLimit` on the object differs from what the user expected, investigate the data loading or mapping step.

### 21.3. Step Into

Step Into the call that loads the order or computes `subtotal` to inspect each item. The debugger can display:

~~~text
items:
  [0] price = 200000
  [1] price = 300000
sum = 500000
~~~

If one item was priced incorrectly, step further into the function or query responsible for reading prices.

### 21.4. Checking Source and Runtime

If values in the DSL differ from database records, source maps locate the DSL call site and runtime traces follow the service that returned the data. The debugger does not fix data on its own; it provides evidence pinpointing the faulty layer.

### 21.5. Verifying After the Fix

After fixing the mapping or formula, re-run with the same input. Retain the breakpoints and watches to compare. Then add a regression test so the bug does not reappear.

This example illustrates how a debugger guides you from symptoms to concrete state and traces back to data sources rather than merely examining final outputs.

## 22. Common Design Pitfalls

**Relying solely on the host-language debugger.** DSL authors are forced to read interpreter frames and struggle to locate source lines. Provide DSL-level logical frames and source mapping.

**Omitting source locations.** Breakpoints and runtime errors cannot navigate accurately back to source code. Retain source spans on AST nodes or debug metadata.

**Assuming every breakpoint is valid.** Comment lines or non-instruction declarations cannot pause. Verify breakpoints and report their status.

**Ambiguous Step Over and Step Into semantics.** Users cannot tell whether they are stepping over a function or a workflow step. Define DSL stepping granularity explicitly.

**Watch expressions causing side effects.** Inspecting variables can mutate program state. Prefer pure evaluation and isolate mutation modes.

**Loading entire object graphs.** Large collections slow the runtime or flood responses. Use lazy expansion, pagination, and caps.

**Failing to distinguish logical frames from host frames.** DSL users see repeating interpreter methods. Present frames using DSL functions, operations, and steps.

**Source maps out of sync with artifacts.** Breakpoints hit wrong lines when source changes after compilation. Attach source hashes or build IDs.

**Pausing at unsafe points.** Stopping mid-transaction or while holding locks can stall the system. Define safe points and timeouts.

**Uncontrolled remote debugging.** Users could read secrets or hijack executions. Enforce authentication, authorization, masking, and auditing.

**Ignoring async tasks.** Debuggers may show a linear stack that misrepresents concurrent workflows. Provide task views and logical execution trees.

**Skipping protocol and lifecycle tests.** Debug sessions can leak processes or resources. Test launch, attach, disconnect, terminate, and cancellation.

## 23. Process for Building a DSL Debugger

Implementation can proceed through the following stages:

### Step 1: Define the Execution Model

Clarify statements, expressions, functions, actions, workflow steps, async tasks, and transactions. Identify where execution can pause safely.

### Step 2: Retain Source Metadata

The parser or compiler must preserve source spans, node IDs, and instruction mappings. For macros or generated code, define mapping rules back to source.

### Step 3: Design Logical Frames

Define frames, scopes, local variables, parameters, captured variables, and current objects. Decouple DSL logical frames from host stacks.

### Step 4: Add Execution Hooks

Have the runtime emit events at statements, function boundaries, actions, exceptions, and workflow transitions. Allow toggling instrumentation detail via debug config.

### Step 5: Build the Breakpoint Manager

Support line or node breakpoints, conditions, hit counts, and verified states. Define behavior when source or artifacts change.

### Step 6: Build the Execution Controller

Implement continue, pause, step over, step into, and step out. If supporting reverse debugging, design event histories or snapshots from the start.

### Step 7: Build the Inspection API

Provide stack traces, scopes, variables, and evaluate. Apply lazy loading, payload limits, and read-only policies.

### Step 8: Integrate Editors and Debug Protocols

Use DAP or an appropriate protocol. Handle client capabilities, document versions, launch/attach, and session lifecycles.

### Step 9: Address Security and Concurrency

Authenticate attaches, enforce tenant isolation, mask data, limit resources, and define pause behavior for parallel tasks.

### Step 10: Test End-to-End

Test breakpoints, stepping, source mapping, variables, exceptions, workflows, protocol handling, security, and performance using representative DSL programs.

## 24. Conclusion

A debugger is a tool for observing and controlling DSL execution. It enables setting breakpoints, stepping through execution, viewing stacks, inspecting variables, evaluating expressions, and investigating exceptions. To deliver a language-native experience, a debugger must understand ASTs, scopes, symbols, types, workflows, and runtime semantics rather than merely exposing the host language's stack.

A reliable architecture requires source mapping, logical execution frames, a breakpoint manager, an execution controller, an inspection API, and a debug adapter. For compiled DSLs, debug metadata must match artifacts; for async workflows, the debugger must display tasks and wait states; for programs handling sensitive data, inspection and remote attach must be authorized and bounded.

Start with breakpoints and stepping on statements that have clear source locations, then add variable inspection, watches, workflow views, and advanced features. When the runtime exposes structured state and the editor presents genuine DSL concepts, a debugger helps users pinpoint bugs faster and understand more deeply how their programs actually execute.
