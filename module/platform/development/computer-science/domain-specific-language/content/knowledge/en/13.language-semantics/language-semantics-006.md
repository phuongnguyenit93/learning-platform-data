# Side Effects

In the semantics of a DSL (*Domain-Specific Language*), a **side effect** is an effect that an expression or operation produces beyond the value it returns. That effect may mutate state, write data, send external requests, emit events, or affect the execution environment.

For example, the expression `price * quantity` typically only computes and returns a value. Conversely, the operation `saveOrder(order)` may persist the order to a database. The two operations play different roles: one computes a result, while the other also alters state observable by other parts of the system.

Side effects are part of **execution semantics**. A DSL must specify which operations can produce side effects, when those effects occur, in what order, whether they can be repeated, and how errors are handled. These rules govern how users understand programs, how the engine executes them, and which optimizations the compiler is permitted to apply.

## 1. Return Values and Side Effects

An expression can be examined along two dimensions:

- **Result value:** the data the expression computes and returns.
- **Observable effect:** external changes or events the expression causes during computation.

Example:

```text
total = price * quantity
```

If `price` and `quantity` are only read, multiplication returns a value without changing state. This is typically a *pure expression*.

Conversely:

```text
account.balance = account.balance - amount
```

mutates the account's state. The value of the assignment expression itself might be the new value, the old value, or none depending on the DSL, but the side effect of changing the balance must be accounted for.

A function call can both return a value and produce side effects:

```text
result = chargeCard(order.total)
```

The function may return a payment outcome while also sending a request to a payment gateway and creating an external transaction. Looking solely at the return type is not enough to understand the call's full behavior.

### 1.1. Observable Side Effects

Not every internal operation is treated as a side effect in the same way. Allocating a temporary object in memory may not change observable program state, whereas writing a file or updating a shared variable is usually observable elsewhere.

A practical understanding is: an impact is considered a side effect if it changes something observable by another part of the program, a user, or an external system, beyond the expression's result value.

Examples of observable effects:

- Writing or deleting a database record.
- Sending an email, notification, or HTTP request.
- Writing a file or modifying configuration.
- Mutating a shared state variable.
- Publishing an event to a message broker.
- Reading the system clock or a time-varying data source.
- Writing logs or emitting metrics if those operations are part of observable behavior.

The exact definition depends on the DSL's model. For example, a DSL might consider database reads an effect because outcomes depend on external state, even though reads do not modify data.

## 2. Common Types of Side Effects

Side effects take many forms. Categorizing them helps DSL designers define access permissions, execution order, testing strategies, and optimization constraints.

### 2.1. In-Memory State Mutation

Operations that modify variables, object fields, or shared data structures are a common kind of side effect.

```text
counter = counter + 1
items.append(newItem)
user.status = "active"
```

If another expression reads `counter`, `items`, or `user.status` afterward, the result can depend on whether the mutating operation has executed.

### 2.2. Reading and Writing External Data

Reading files, querying databases, or calling APIs makes results depend on the external environment. Writing files, updating databases, or sending requests alters external state.

```text
orders = database.query("SELECT * FROM orders")
database.insert("orders", newOrder)
file.write("report.csv", content)
```

Reading data may not mutate the source, yet it remains an observable effect in semantic models because results depend on current data, permissions, connectivity, and read timing.

### 2.3. Network and External System Communication

Sending HTTP requests, publishing messages, calling payment services, or sending emails interacts with external systems.

```text
response = http.post(paymentEndpoint, paymentRequest)
messageBus.publish("order.created", event)
email.send(customer.email, receipt)
```

These effects often involve latency, can fail, and may already have been processed by the target system even if the caller receives no response. Therefore, retries and error handling must be designed carefully.

### 2.4. I/O and System Resources

Opening or closing files, reading keyboard input, writing to the screen, using sockets, spawning processes, or accessing devices can all create external effects.

Some resources must be released after use. A DSL can provide constructs such as `with`, `using`, or `try/finally` blocks to ensure files, connections, or transactions are properly closed.

### 2.5. Exceptions and Errors

Raising an exception alters control flow: the program may abort the current expression, jump to a handler, or terminate the task. In some effect models, the possibility of failure is also treated as a declared effect.

```text
result = parseInteger(input)
```

If the input is invalid, the operation may raise an error instead of returning an integer. The DSL must specify whether errors are represented via exceptions, a `Result` value, an `error` branch, or another mechanism.

### 2.6. Non-Determinism and Environment Dependence

An expression reading the current time, random numbers, network status, or external data can return different results even when the program text is unchanged.

```text
now = clock.currentTime()
token = random.uuid()
weather = weatherService.current(city)
```

These operations do not necessarily write mutations, yet they make results depend on environment or timing. Some models classify them as read effects, non-deterministic effects, or environment effects.

## 3. Pure Functions and Effectful Functions

A **pure function** has two key characteristics:

1. Given the same inputs, it always produces the same result under the same computational semantics.
2. Calling the function causes no observable effect beyond its return value.

Example:

```text
function calculateTax(amount, rate):
    return amount * rate
```

If the function computes solely from its two parameters without reading or writing external state, it is pure.

An effectful function can read or mutate state, perform I/O, emit events, or fail in ways that affect the environment:

```text
function saveInvoice(invoice):
    database.insert(invoice)
    log("Invoice saved")
```

### 3.1. Comparison Table

| Criterion | Pure Function | Effectful Function |
|---|---|---|
| Result for identical inputs | Stable under the same semantics | May depend on state or environment |
| External state | Does not read/write observable state | May read or mutate state |
| Testing | Typically requires only inputs and expected outputs | May require mocks, fixtures, or integration environments |
| Result reuse | Can be cached under suitable conditions | Cannot be arbitrarily cached or skipped |
| Parallel execution | Easier to reason about without shared dependencies | Must account for contention and ordering |
| Optimization | More transformations are safe | Must preserve observable effects |

### 3.2. Functions That Only Read State May Still Be Impure

A function that does not modify data can still be impure if its outcome depends on time-varying state.

Example:

```text
function currentBalance(accountId):
    return database.readBalance(accountId)
```

Two calls with the same `accountId` may return different balances if a transaction occurs between calls. The function does not write to the database, yet it still has an external read effect.

### 3.3. Purity and Effects at Different Layers

A function can accept data already read from a database and perform pure computation on it:

```text
orders = database.loadOrders(customerId)
total = calculateTotal(orders)
```

`database.loadOrders` has an external read effect. `calculateTotal` can be a pure function. Separating the two makes calculation logic easy to test and independently reusable.

## 4. Side Effects in DSL Semantics

A DSL must specify not only the syntax of operations but also the effects those operations produce. Two statements with the same return type can have very different semantics if one mutates state and the other does not.

For example, in a workflow DSL:

```text
let total = calculateTotal(order)
save(order)
notify(customer)
```

We can distinguish:

- `calculateTotal`: computes a value; can be pure.
- `save`: persists data; produces a write effect.
- `notify`: sends notification; produces an external communication effect.

A declarative DSL may let users describe the desired state while the engine determines the steps producing effects. An imperative DSL may express operation order directly. Either way, effect semantics must be specified.

### 4.1. Expressions and Statements

Some DSLs distinguish *expressions* from *statements*:

- Expressions produce a value and can be nested inside other expressions.
- Statements perform an action and may not return a value.

This is a useful design for clarifying where side effects are allowed. For instance, a DSL may allow only pure expressions inside conditions, while restricting write operations to statement level.

```text
if order.total > 0 {
    save(order)
}
```

Conditions can be required to be pure so evaluating a condition cannot silently mutate state. The body contains effectful statements.

### 4.2. Semantics of Read Operations vs. Write Operations

A data DSL may distinguish queries from commands:

- **Query:** reads data and returns results without intentionally changing business state.
- **Command:** requests a state change or executes an action.

Example:

```text
orders = query Orders where customerId == id
command CancelOrder(orderId)
```

This separation tells readers which operations can alter the system. However, queries can still have technical side effects such as writing audit logs or updating caches; it is necessary to specify which effects count as part of business semantics.

## 5. Execution Order and Side Effects

When multiple effectful expressions execute, ordering can change observable outcomes.

Example:

```text
setBalance(100)
charge(20)
```

If `charge` reads the balance, it must run after `setBalance` to observe the new value. Swapping the two operations alters behavior.

The DSL must define:

- Do statements inside a block execute sequentially in written order?
- In what order are subexpressions inside an expression evaluated?
- Is the engine permitted to run independent operations in parallel?
- Does a failing operation prevent subsequent operations from running?
- Are operations completed prior to a failure rolled back?

### 5.1. Expression Evaluation Order

Consider:

```text
result = updateLeft() + updateRight()
```

If both functions mutate shared state, call order can affect the outcome. Associativity of the `+` operator does not by itself determine the evaluation order of the two calls.

A DSL should avoid letting effectful expressions depend on unspecified ordering. It can mandate left-to-right evaluation or restrict effectful calls inside compound expressions.

### 5.2. Short-Circuit Evaluation

Logical operators can use *short-circuit* evaluation: the right operand is evaluated only when needed.

```text
isAuthenticated and loadSensitiveProfile()
```

If `isAuthenticated` is `false`, the DSL can skip calling `loadSensitiveProfile()`. If the right side has side effects, short-circuit rules determine whether that effect happens.

Thus, specifications must clearly state:

- Does `and` skip the right side when the left side is `false`?
- Does `or` skip the right side when the left side is `true`?
- Is there a fixed evaluation order?
- Are expressions allowed to have effects inside conditions?

### 5.3. Side Effects and Optimizations

Compilers can optimize pure expressions via constant folding, dead-code elimination, or result reuse. For effectful expressions, those transformations can change behavior.

Example:

```text
sendEmail(customer)
sendEmail(customer)
```

The compiler must not merge the two calls into one merely because they share identical arguments. Two emails may be two distinct effects required by the program.

Similarly:

```text
if false and writeAuditRecord():
    doSomething()
```

If `and` short-circuits, `writeAuditRecord()` is never called. A transformation that fails to preserve that rule could generate an unintended audit record.

## 6. Repeatability and Referential Transparency

An expression exhibits **referential transparency** if it can be replaced by its value without altering program behavior.

Example:

```text
subtotal = calculateSubtotal(items)
```

If `calculateSubtotal` is pure, the call can be replaced by its result within the same context with no observable difference.

However, one cannot arbitrarily replace:

```text
id = random.uuid()
```

with a fixed UUID observed from a prior run, because the next call may produce a different value. Nor can one replace a data-writing call with its return value while omitting the write effect.

### 6.1. Caching and Memoization

Memoization stores a function's result to avoid recomputing for identical inputs. This works for pure functions when inputs and semantics remain constant.

For database-reading functions, caching may return stale data. For data-writing functions, caching may prevent the operation from running at all. Therefore, caching an effectful operation requires explicit consistency and invalidation policies.

### 6.2. Re-Execution and Retries

A task may be re-run after a timeout or network error. If the task has side effects, re-running can create duplicate actions.

For instance, if an invoice-creation request was processed by the target system but the response was lost, the client may resend the request. Without duplicate detection, the system could issue two invoices.

Hence, workflow or integration DSLs should distinguish operations that are safe to repeat from operations needing duplicate protection.

## 7. Idempotency and Side Effects

An operation is **idempotent** if executing it multiple times with the same intent and under appropriate conditions yields the same resulting state as executing it once.

Example:

```text
setServiceReplicas("catalog", 3)
```

If the operation sets the replica count to `3`, calling it again keeps the desired state at `3`. This is generally state-idempotent.

Conversely:

```text
incrementCounter("requests")
```

called twice increments the counter by two, so it is not idempotent.

### 7.1. Idempotent Does Not Mean Side-Effect-Free

A state-setting operation may write to a database, emit logs, or call APIs. It still creates side effects even though the final state after multiple calls is identical.

### 7.2. Idempotency Keys

For operations such as creating payments or orders, systems can use idempotency keys to identify repeated requests sharing the same intent.

```text
payment = chargeCard(
    orderId = order.id,
    amount = order.total,
    idempotencyKey = order.paymentRequestId
)
```

If the request is resent with the same key, the system can return the previously recorded result instead of creating a new transaction. Specific implementation depends on the target service and API contract.

## 8. Side Effects and Transactions

When multiple write operations belong to the same business action, the DSL or runtime can provide a **transaction** to group them into a consistent unit.

Example:

```text
transaction {
    debit(sourceAccount, amount)
    credit(destinationAccount, amount)
    recordTransfer(sourceAccount, destinationAccount, amount)
}
```

The business expectation is that if one step fails, all related changes are handled under transaction policy so no half-completed transfer state remains.

### 8.1. Commit and Rollback

- **Commit:** confirms that the transaction's changes succeeded.
- **Rollback:** aborts uncommitted changes within the capabilities of the storage system.

A DSL can expose explicit transaction boundaries or let the runtime manage them. Either way, specify which operations participate in the transaction and which failures trigger rollback.

### 8.2. Not All Side Effects Can Roll Back

Database writes inside a transaction can roll back, whereas sending an email or calling an external service usually cannot be undone automatically.

Example:

```text
transaction {
    saveOrder(order)
    email.send(customer, receipt)
}
```

If the email is sent but the database transaction rolls back, the system may notify the customer about a nonexistent order. Therefore, effect boundaries must be designed carefully.

A common solution is the **transactional outbox**: persist both the order and an outbound event record in the same database transaction; a separate process reads the outbox and sends notifications. This synchronizes saving business state with scheduling event emission, though duplicate delivery and acknowledgment handling remain necessary.

### 8.3. Sagas and Compensating Actions

For processes spanning multiple services, a single database transaction typically cannot cover every system. The Saga pattern breaks the process into steps; each step may have a *compensating action* to run if a subsequent step fails.

Order placement example:

1. Reserve inventory.
2. Capture payment.
3. Create shipment.

If creating the shipment fails after payment was captured, the workflow can refund payment and release inventory per business policy. A compensating action does not always erase the prior effect completely, yet it moves the system to an acceptable business state.

## 9. How DSLs Express and Control Side Effects

A DSL can adopt multiple strategies to make program effects explicit.

### 9.1. Separating Pure Expressions from Effectful Statements

A DSL can require conditions, computation expressions, or configuration values to be pure. Write actions or external calls are placed in separate statements.

```text
let total = calculateTotal(order)

if total > creditLimit {
    reject(order)
} else {
    save(order)
}
```

This organization helps readers see the boundary between calculation and action.

### 9.2. Declaring Effects in Types or Signatures

A DSL can declare an operation's effects so validators and tools know what a call can do.

Hypothetical syntax example:

```text
function calculateTotal(order): Money
    effects: none

function saveOrder(order): OrderId
    effects: [DatabaseWrite]

function sendReceipt(order): Unit
    effects: [Network, Email]
```

Effect metadata can be statically checked, used to generate documentation, restrict execution environments, or guide optimizers away from unsafe transformations.

### 9.3. Effect Systems

An **effect system** extends type information to describe not only the value an expression produces, but also the effects it may perform.

For example, an ordinary type might state:

```text
saveOrder : Order -> OrderId
```

An effect-annotated representation might state:

```text
saveOrder : Order -> OrderId ! DatabaseWrite
```

The `! DatabaseWrite` notation is illustrative only. Each language can adopt its own effect syntax and model.

Validators can use that information to ensure an expression required to be pure does not call a function with a database-write effect.

### 9.4. Capabilities and Access Permissions

A DSL running in a restricted environment can require a program to receive capabilities to perform effects.

Example:

```text
run workflow with capabilities [DatabaseRead, EmailSend]
```

If the program invokes a database-write operation when granted only `DatabaseRead`, the runtime or validator can reject it. This constrains DSL permissions to actual needs.

Capability declarations alone do not guarantee safety. The runtime must still enforce actual permissions at execution points, especially when the DSL calls plugins or external code.

### 9.5. Command/Query Models

A DSL can separate query operations from state-mutating operations into two distinct groups. This separation makes APIs clearer and easier to verify, especially in data or business systems.

## 10. Side Effects in Declarative vs. Imperative DSLs

Imperative DSLs normally express sequences of actions directly:

```text
readFile("input.csv")
parseRows()
writeFile("output.csv")
```

Statement order normally reflects execution order. Readers can clearly see where I/O happens.

Declarative DSLs normally describe desired state or outcomes:

```text
service "catalog" {
    replicas = 3
    region = "asia-southeast1"
}
```

The engine decides which resources to create, update, or delete to reach that state. Side effects happen while the engine applies the plan, even though the DSL text does not spell out individual steps.

### 10.1. Hidden Side Effects in Declarative DSLs

A declarative configuration may look like pure data, yet applying it causes extensive external changes. Therefore, distinguish:

- Parsing or validating configuration.
- Planning changes.
- Applying changes to the environment.

A deployment tool can offer a `plan` mode to preview changes without executing them, and an `apply` mode to perform the side effects.

### 10.2. Plan Determinism

If the same configuration produces different plans due to time, cloud state, or external data, the tool should surface those dependencies. Separating state reading, planning, and applying helps users understand when the system is merely computing versus modifying the environment.

## 11. Side Effects, Concurrency, and Data Contention

When multiple tasks concurrently read or write shared state, outcomes can depend on how they interleave.

For example, two tasks both read a balance of `100`, and then each subtracts `80` and writes `20`. Without concurrency control, both transactions might succeed even though `160` was deducted in total.

This is a *lost update* bug.

### 11.1. Race Conditions

A race condition occurs when the result depends on the relative order or timing of concurrent operations. If a DSL allows parallel execution, specify which effects may run concurrently and which require synchronization.

### 11.2. Synchronization and Isolation

Common techniques include:

- *Locking* to restrict concurrent access.
- Transactions and database isolation levels.
- Compare-and-set or conditional updates.
- Actors or queues serializing operations per entity.
- Sharing immutable state instead of letting multiple tasks mutate it.

A DSL need not expose every low-level mechanism. It can provide constructs such as `transaction`, `parallel`, `lock`, or `serial` with well-defined semantics.

### 11.3. Effects and Parallel Execution

Two independent pure expressions can usually be evaluated in parallel without altering results. Two operations writing to the same resource require synchronization or ordering rules.

Compilers or schedulers can use effect metadata to identify dependencies. For instance, `DatabaseWrite(accountA)` and `DatabaseWrite(accountB)` may be independent if the resources and transactions are unrelated; two writes to `accountA` may need serialization.

## 12. Side Effects and Error Handling

An effectful operation can fail before, during, or after the target system has processed the request. This creates uncertainty about the actual state.

For example, a client sends a payment-creation request. The service processes it, but the response is lost to a timeout. The client does not know whether the transaction succeeded.

The DSL or runtime must specify:

- Which errors are retried automatically.
- Which errors halt the workflow.
- Whether idempotency keys are used on retry.
- Whether rollback is possible or compensation is required.
- How indeterminate states are represented.
- Whether logs and events capture enough information for investigation.

### 12.1. Conditional Retries

Retries suit transient errors such as timeouts or rate limits, but not every error should be retried. Invalid input data usually cannot be fixed by resending the same request.

A workflow DSL might express:

```text
retry 3 times with exponentialBackoff {
    callExternalService(request)
}
```

Semantics must clarify whether the count includes the first attempt, backoff intervals, which errors trigger retry, and whether the action must be idempotent.

### 12.2. Compensation Instead of Rollback

For effects already committed in external systems, technical rollback may not exist. A compensating operation such as refunding, cancelling a reservation, or issuing a correction notice can address business recovery.

## 13. Testing Programs with Side Effects

Pure functions are easy to test by comparing inputs and outputs. Programs with side effects must verify both actions and post-execution state.

### 13.1. Unit Tests with Substituted Dependencies

Databases, email senders, or HTTP clients can be replaced with mocks/fakes to verify:

- Which operations were called.
- Whether passed arguments are correct.
- Whether call order obeys the contract.
- Whether errors are handled as expected.
- Whether unwanted duplicate calls occur.

### 13.2. Integration Tests

Integration tests verify interaction with real systems or test environments, such as databases, message brokers, or simulated HTTP services.

These tests uncover issues with transactions, serialization, timeouts, permissions, and consistency that unit tests can miss.

### 13.3. Testing Idempotency and Retries

For operations that can be re-executed, verify whether repeating the same request creates duplicate state or repeated effects. Also simulate cases where the target system succeeded but the response was lost.

### 13.4. Testing Ordering and Concurrency

If the DSL includes `parallel`, `transaction`, or operations on shared state, test different execution orders and contention scenarios. Never test only a single lucky schedule.

## 14. Designing a DSL to Manage Side Effects

A good DSL should help users recognize and control the effects a program can produce.

### 14.1. Clarify Effect Boundaries

Place effectful operations in explicit statements or blocks. Avoid naming a function like a pure calculation when it silently writes data or sends external requests.

### 14.2. Declare Required Effects or Permissions

If the DSL has an effect system, operation signatures can declare database read/write, network, file, or state capabilities. If the DSL runs in a sandboxed environment, capabilities can specify granted permissions.

### 14.3. Define Execution Order

Specify statement order, operand evaluation order, short-circuiting, and error behavior. If some operations run in parallel, define dependencies and safety conditions.

### 14.4. Separate Planning and Applying

For declarative DSLs that modify infrastructure or data, consider separate analysis, plan, review, and apply phases. Users can preview impacts before the engine executes them.

### 14.5. Provide Appropriate Transactions and Compensation

Related write operations should have consistent boundaries. For systems outside transactions, define retry, idempotency, and compensation strategies.

### 14.6. Record and Observe Effects

Logs, traces, audit events, and metrics help operators know which effects occurred. Records should include task IDs, business entities, outcomes, and correlation IDs without exposing sensitive data.

## 15. Comprehensive Example: Order-Processing DSL

Suppose an order-processing workflow DSL involves computing totals, checking inventory, capturing payment, and sending confirmation:

```text
workflow processOrder(order):
    total = calculateTotal(order.items)

    if inventory.available(order.items):
        payment = payment.charge(
            order.customer,
            total,
            idempotencyKey = order.id
        )

        if payment.success:
            database.save(order.withStatus("paid"))
            events.publish("order.paid", order.id)
        else:
            return PaymentFailed
    else:
        return OutOfStock
```

Operations can be classified as follows:

| Operation | Effect Category | Notes |
|---|---|---|
| `calculateTotal` | Pure if computed solely from inputs | Can be tested independently |
| `inventory.available` | Reads external state | Result may vary over time |
| `payment.charge` | Network and payment state write | Requires timeout, retry, and idempotency handling |
| `database.save` | Database write | Can participate in a database transaction |
| `events.publish` | External event emission | Requires handling publish failures or duplicates |

In real systems, contention can occur between checking inventory and charging payment: items could be claimed by another order after the check. Inventory reservation, stock verification, and payment must be designed per business contracts. Similarly, if the database save succeeds while publishing the event fails, a transactional outbox can ensure the event is eventually delivered.

This example shows how a workflow combines pure computation, state reads, and multiple write effects. The DSL must clarify boundaries and policies for each effect category.

## 16. Common Mistakes

**Assuming every value-returning function is pure.** A function may return a value while still writing to a database, sending network requests, or mutating state.

**Assuming read operations never have effects.** Reading external data makes outcomes depend on state and timing, so it may need to be modeled as a read effect.

**Hiding side effects inside condition expressions.** A condition can be evaluated multiple times or skipped due to short-circuiting. If it mutates data, behavior becomes unpredictable.

**Letting the compiler eliminate effectful calls whose return values are unused.** The call may still be required precisely because its side effect is the main goal.

**Equating associativity with execution order.** Operator grouping does not automatically decide function call or I/O order.

**Retrying all errors.** Retrying non-idempotent operations can create duplicate transactions, emails, or orders.

**Assuming all side effects can roll back.** Systems outside the database usually do not participate in the same transaction; outbox, sagas, or compensating actions are needed.

**Allowing parallel execution without checking effects.** Operations writing the same state can cause race conditions or lost updates.

**Failing to declare required DSL permissions.** A workflow may silently access the network or filesystem if the runtime does not enforce capabilities.

## 17. Key Takeaways

- Side effects are observable impacts beyond the return value, such as state mutation, I/O, network communication, or event emission.
- Pure functions cause no observable effects and produce consistent results for identical inputs under the same semantics.
- Reading external data can also be modeled as an effect because outcomes depend on state and timing.
- Side effects require explicit rules for evaluation order, short-circuiting, optimization, and parallel execution.
- Idempotency makes retries safer, but does not mean an operation has no side effects.
- Transactions support consistency for changes within their scope; external effects may require outboxes or sagas.
- DSLs can manage effects by separating expressions/statements, declaring effects, enforcing capabilities, and establishing command/query boundaries.
- Testing effectful programs must verify outcomes, actions, ordering, errors, and repeatability.

## 18. Self-Check Questions

1. What is a side effect? How does it differ from a return value?
2. Why can a function that only reads a database still be considered effectful?
3. Name three common kinds of side effects in workflow DSLs.
4. Which two properties define a pure function?
5. Why must a compiler not arbitrarily eliminate two identical calls to `sendEmail(customer)`?
6. Distinguish operator associativity from evaluation order in expressions with function calls.
7. How does short-circuiting affect whether a side effect on the right-hand side occurs?
8. What is idempotency? Why can an idempotent operation still produce side effects?
9. Why can sending an email normally not be rolled back along with a database transaction?
10. How do effect systems or capabilities help DSL tooling control operations?
11. State one risk of running two operations in parallel when both update shared state.
12. In the order-processing workflow, classify pure, read, and write operations; propose how to handle retries for the payment step.
