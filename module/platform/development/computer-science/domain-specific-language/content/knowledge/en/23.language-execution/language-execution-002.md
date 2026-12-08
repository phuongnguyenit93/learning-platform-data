# Evaluation Context

When executing a Domain-Specific Language (DSL), an expression or statement cannot be understood from its text alone. The system also needs to know which values names refer to, the data types of those values, which object is currently being processed, which functions or services are allowed to be called, and what the current execution state is. The collection of information used by the evaluator at a given point is called the **evaluation context**.

For example, suppose a DSL has the expression:

~~~text
order.total * taxRate
~~~

To compute this expression, the runtime needs to look up the value of `order`, read the `total` property from that object, and look up `taxRate` in the current environment. If `order.total` is 1,000,000 and `taxRate` is 0.1, the result may be 100,000 according to the DSL's arithmetic rules.

If the same expression is evaluated in a different workflow, `taxRate` may have a different value. The expression structure stays the same, but the result changes because the evaluation context is different.

The evaluation context enables the runtime to determine the meaning of an expression at execution time. It typically contains the variable environment, parameters, functions, types, current object, granted services, and required control information. Designing the evaluation context properly allows the DSL to support nested scopes, functions, closures, workflows, context-dependent expressions, and safe execution.

## 1. What is an Evaluation Context?

An evaluation context is the collection of data and services that the evaluator needs access to in order to compute the value of an expression or execute a statement.

A general model:

~~~text
EvaluationContext
  variableEnvironment
  functionEnvironment
  typeEnvironment
  currentObject
  runtimeServices
  executionMetadata
~~~

Components may include:

- **Variable environment:** maps variable names and parameters to their current values.
- **Function environment:** the set of callable functions, actions, or operations.
- **Type environment:** type information and conversion rules.
- **Current object:** the object or entity currently being processed, if the DSL has this concept.
- **Runtime services:** clock, data accessors, domain services, or capabilities granted to the program.
- **Execution metadata:** source location, workflow identifier, trace info, execution limits, and control data.

Not every DSL needs all components. An arithmetic expression DSL might only need a variable environment and math functions. A workflow DSL might need variables, actions, the current object, transactions, and execution info.

### 1.1. Context Depends on Evaluation Time

The same expression can yield different results in two contexts:

~~~text
Expression:
  price * quantity

Context A:
  price = 100
  quantity = 2

Context B:
  price = 150
  quantity = 3
~~~

Results:

| Context | price | quantity | Result |
| --- | ---: | ---: | ---: |
| A | 100 | 2 | 200 |
| B | 150 | 3 | 450 |

The context does not have to be a copy of the entire application state. It only needs to expose what the expression is permitted to observe and use.

### 1.2. Context Is Not the Expression Itself

The expression describes the computation; the context supplies the values and services so that the computation can happen.

~~~text
Expression + Evaluation Context
              |
              v
           Evaluator
              |
              v
          Result / Error
~~~

Separating these two concepts allows the same AST to be evaluated multiple times with different data without reparsing the expression.

### 1.3. Mutable or Immutable Context

A DSL may use an immutable context, creating child contexts when entering a new scope, or use an environment that can be updated when assignment statements run.

- An immutable context makes evaluation predictable and safe under concurrency.
- A mutable environment suits languages with mutable variables.
- A hybrid context can keep metadata immutable while allowing a variable storage area to be updated.

The choice depends on DSL semantics. What matters is clearly defining which operations create a new context and which mutate state.

## 2. Evaluation Context in the DSL Execution Pipeline

The evaluation context is typically created after the program has been parsed and checked at the appropriate level.

~~~text
DSL text
    |
    v
Lexer and Parser
    |
    v
AST
    |
    v
Name resolution and type checking
    |
    v
Linked program
    |
    v
Create Evaluation Context
    |
    v
Evaluator / Interpreter
    |
    v
Result or runtime error
~~~

For example, the parser builds an AST for the expression:

~~~text
customer.address.city
~~~

The name resolver determines that `customer` is a valid variable or parameter, `address` is a property of type `Customer`, and `city` is a property of type `Address`. At runtime, the evaluator uses the current context to retrieve the value of `customer` and then accesses each property in turn.

If `customer` has no value yet, the evaluator must apply the DSL's policy: report an error, return null, use safe navigation, or abort the expression. This is a semantic decision and should not be left for each AST node to choose differently.

### 2.1. Where Is Context Created?

A runtime can create contexts at multiple levels:

- When starting a DSL program.
- When starting a workflow.
- When invoking an operation.
- When entering a block or conditional branch.
- When calling a function.
- When evaluating a subexpression.
- When processing an event or a data record.

Higher-level contexts typically provide shared configuration and services. Lower-level contexts add local variables, parameters, or the current object.

### 2.2. Context and AST

The AST typically does not store runtime variable values. A name reference node may hold a link to the resolved symbol, while the evaluator looks up the symbol's value in the environment at runtime.

For example, the AST may contain a `NameReference` pointing to the symbol for `taxRate`. The context for the first run maps that symbol to 0.1; the second run maps it to 0.08.

This keeps the AST independent of individual runs and supports reusing compiled programs.

## 3. Distinguishing Evaluation Context, Environment, and Execution Context

Different literature may use these terms differently. When designing a DSL, the scope of each concept should be defined clearly.

### 3.1. Environment

The environment is typically the structure storing bindings: names or symbols associated with values.

~~~text
Environment
  taxRate -> 0.1
  currency -> "VND"
  order -> OrderObject(...)
~~~

The environment focuses on name resolution and retrieving values.

### 3.2. Evaluation Context

The evaluation context is a broader object that may include the environment along with other components needed for evaluation:

~~~text
EvaluationContext
  environment
  currentObject
  functions
  runtimeServices
  typeSystem
~~~

An evaluator can accept a context rather than receiving separate maps and services individually.

### 3.3. Execution Context

The execution context typically describes the run or control flow:

~~~text
ExecutionContext
  executionId
  workflowId
  cancellationToken
  deadline
  transaction
  trace
~~~

It may contain tracking info, time limits, cancellation state, and transactions. This information does not necessarily participate in variable resolution.

### 3.4. Organizing Them in a Runtime

A design can combine these concepts:

~~~text
ExecutionSession
  |
  +-- ExecutionContext
  |
  +-- EvaluationContext
        |
        +-- Environment
        +-- FunctionRegistry
        +-- RuntimeCapabilities
        +-- CurrentObject
~~~

There is no need to create three separate classes if the DSL is small. However, conceptually separating responsibilities prevents a single context object from becoming a dumping ground for all system state.

## 4. Bindings and Variable Environment

A **binding** is the association between a name or symbol and its value in an environment.

Example:

~~~text
variable customerName = "An"
variable orderTotal = 250000
~~~

The environment may contain:

| Symbol | Value |
| --- | --- |
| customerName | "An" |
| orderTotal | 250000 |

In a simple interpreter, a map from string to value may suffice. In a DSL with name resolution, overloading, or shadowing, symbol identity should be used as the key to avoid confusing same-named declarations in different scopes.

### 4.1. Name-Based vs. Symbol-Based Binding

Name-based binding:

~~~text
Map<String, Value>
~~~

This is easy to implement but can run into issues when two scopes both have a variable named `status`.

Symbol-based binding:

~~~text
Map<SymbolId, Value>
~~~

Each declaration has a distinct identifier. The resolved AST holds the `SymbolId`, so the evaluator accesses the right binding even if the display names are identical.

A small runtime can start with names; a larger runtime should consider symbol identity to support scopes and closures accurately.

### 4.2. Values and Uninitialized State

A variable can be in several states:

- Undeclared.
- Declared but uninitialized.
- Initialized with a value.
- Assigned null if the DSL supports null.
- Destroyed or no longer valid if the DSL has a lifecycle.

A single null value should not represent all of these states. If null is a valid value, the runtime needs a sentinel or a separate binding type for the uninitialized state.

### 4.3. Value Assignment

When a DSL has an assignment statement:

~~~text
set total = price * quantity
~~~

The evaluator performs:

1. Evaluate the right-hand side expression.
2. Check types and assignability.
3. Locate the target binding.
4. Update the binding according to DSL semantics.
5. Return a result or statement status by convention.

It must be defined whether assignment can create a new variable or only update a declared variable. Many DSLs require prior declaration so typos do not accidentally create new variables.

## 5. Scopes and Nested Environment Chains

DSLs often have nested scopes. A block can create local variables without altering a same-named variable in the parent scope.

Example:

~~~text
variable rate = 0.05

workflow calculate {
  variable rate = 0.1
  evaluate price * rate
}
~~~

If the DSL permits shadowing, the expression inside the workflow uses the local `rate` with value 0.1. The outer binding still exists.

### 5.1. Environment Chain

A common implementation is for each environment to hold a reference to its parent environment:

~~~text
Global Environment
  rate = 0.05
       |
       v
Workflow Environment
  rate = 0.1
       |
       v
Step Environment
  order = currentOrder
~~~

When looking up a name, the runtime searches the current environment first and walks up to parent environments in turn.

~~~text
lookup(name):
  if current environment contains name:
    return local binding
  if parent exists:
    return parent.lookup(name)
  return unresolved
~~~

This is lexical lookup if the environment chain reflects the declaration structure in the program.

### 5.2. Creating a New Scope on Block Entry

When entering a block, the evaluator can create a child environment:

~~~text
parent = currentEnvironment
currentEnvironment = Environment(parent)

evaluate block statements

currentEnvironment = parent
~~~

In a real implementation, scope restoration should be guaranteed even if an expression raises an error or executes a return statement. A `try/finally` block or scope guard mechanism can be used.

### 5.3. Exiting Scope

When leaving a block, local bindings are no longer resolvable from the outer environment. If a closure holds a reference to that environment, the required data may continue to live according to closure rules.

This shows that logical scope and memory lifetime are two related but distinct concerns.

### 5.4. Shadowing and Duplicate Declarations

Shadowing is declaring the same name in a child scope, hiding the parent scope's declaration. A duplicate declaration is two declarations of the same name within the same scope when the DSL forbids it.

The evaluation context must follow the rules established by the name resolver. The runtime should not re-decide them differently from semantic analysis.

## 6. Lexical Scope and Dynamic Scope

How the parent environment is determined affects the meaning of a program.

### 6.1. Lexical Scope

Lexical scope determines scope based on declaration structure in the DSL text. A function typically sees bindings from where the function was defined, along with its own local bindings and parameters.

Example:

~~~text
variable rate = 0.05

function calculate(price) {
  return price * rate
}

workflow run {
  variable rate = 0.2
  return calculate(100)
}
~~~

With lexical scope, `calculate` was defined where the outer `rate` has value 0.05. Calling it from the workflow does not automatically alter the bindings the function sees. The result is 5 if the function closes over its declaration environment.

### 6.2. Dynamic Scope

Dynamic scope looks up variables along the active call chain. In the example above, the function might see the caller's `rate` of 0.2, depending on dynamic scoping rules.

Dynamic scope is occasionally convenient for temporary contexts, but it makes results depend on call paths and harder to reason about.

### 6.3. Choosing for a DSL

Most DSLs with functions and local variables should prefer lexical scope because:

- Results depend less on the caller.
- Static analysis is easier.
- Functions are easier to reuse.
- Closures are clearly supported.
- Navigating from references to declarations is straightforward.

If dynamic context such as the current user or current transaction is needed, it should be provided through an explicit runtime service rather than silently changing name resolution rules for all variables.

## 7. Function Parameters and Stack Frames

When calling a function, the runtime needs to create an environment holding that call's parameters and local variables. Conceptually, this environment is often called an activation record or stack frame.

Example:

~~~text
function addTax(amount, rate) {
  variable tax = amount * rate
  return amount + tax
}

addTax(1000, 0.1)
~~~

When calling the function, the runtime creates a frame:

| Binding | Value |
| --- | ---: |
| amount | 1000 |
| rate | 0.1 |
| tax | Uninitialized |

After evaluating the expression, `tax` has value 100 and the function returns 1100.

### 7.1. Creating a Frame on Call

General process:

1. Evaluate arguments in the order specified by the DSL.
2. Check argument count and types.
3. Create an environment for the invocation.
4. Bind argument values to parameters.
5. Link the environment to the lexical parent or closure environment.
6. Evaluate the function body.
7. Handle return or error.
8. Tear down the frame and return the result.

### 7.2. Recursion

Each recursive call needs its own frame so parameters and local variables do not overwrite each other.

Factorial example:

~~~text
function factorial(n) {
  if n <= 1 {
    return 1
  }
  return n * factorial(n - 1)
}
~~~

Calls `factorial(3)`, `factorial(2)`, and `factorial(1)` each have their own environment with `n` equal to 3, 2, and 1 respectively.

The runtime needs to limit call depth if the DSL can receive untrusted input, to prevent stack overflow or uncontrolled resource consumption.

### 7.3. Return and Exceptions

Function outcomes can be represented with control signals:

~~~text
Normal(value)
Return(value)
Break
Continue
Throw(error)
~~~

The evaluator must distinguish return values from errors and control signals. When a function returns, the current frame terminates and the result passes back to the caller. When an exception occurs, the runtime applies error-catching rules and releases defined resources.

## 8. Closures and Retained Environments

A **closure** is a function combined with the lexical environment in which it was created. Thanks to closures, a function can continue accessing outer variables even after the declaring block has finished.

Example:

~~~text
function makeCounter() {
  variable count = 0

  return function() {
    count = count + 1
    return count
  }
}

variable next = makeCounter()
next()
next()
~~~

Two calls to `next` can return 1 and then 2 because the closure retains the environment containing `count`.

### 8.1. What Does a Closure Need to Store?

A closure typically consists of:

~~~text
Closure
  functionCode
  capturedEnvironment
~~~

Function code is the AST or compiled code of the function body. The captured environment holds the bindings the function needs to access according to DSL semantics.

It is not strictly necessary to copy the entire environment. The runtime can hold a reference to the environment or capture only the variables that are used.

### 8.2. Capture by Value and by Reference

If the DSL permits mutable variables, it must define whether a closure retains the value at creation time or retains a cell that observes subsequent updates.

- **Capture by value:** the closure holds a copy of the value.
- **Capture by reference/cell:** the closure and original scope share a mutable binding.

Example:

~~~text
variable rate = 0.1
variable calculate = function(price) {
  return price * rate
}
rate = 0.2
calculate(100)
~~~

Whether the result is 10 or 20 depends on capture semantics. The DSL must specify this clearly and the runtime must implement it consistently.

### 8.3. Lifetime and Memory

Closures can keep environments alive longer than the block that created them. If an environment holds large objects or services, a closure can extend the lifetime of those objects.

The runtime should avoid holding unnecessary references and account for reference cycles if the memory management mechanism cannot handle them automatically.

## 9. Current Object and Context Receiver

Domain-modeling DSLs often have the concept of a current object, such as `this`, `self`, or `current`.

Example:

~~~text
entity Order {
  property total: Decimal

  operation isLarge {
    return this.total > 1000000
  }
}
~~~

Inside the operation, `this` refers to the `Order` instance being processed.

### 9.1. Current Object

The context can hold:

~~~text
currentObject = currentOrder
~~~

When the evaluator encounters `this.total`, it reads the `total` property of `currentObject` according to property access rules.

If there is no current object, an expression using `this` must report a semantic or evaluation error per the DSL design.

### 9.2. Context Receiver in a Block

A DSL can allow a block to be evaluated in the context of an object:

~~~text
with order {
  total = total + shippingFee
}
~~~

Inside the block, property names can be resolved relative to `order`. The runtime needs to define precedence between properties of the context receiver and same-named variables in the environment.

A clear rule could be:
1. Resolved local references.
2. Members of the context receiver if syntax permits implicit member access.
3. Parent environment.

However, the actual rule must be specified by the language; avoid ambiguous lookup between variables and properties.

### 9.3. Multiple Context Receivers

If an expression has multiple context objects, the same property name may appear in multiple places. The DSL needs to require qualifiers, specify clear precedence, or report an ambiguity error.

The first object should not be chosen based on map ordering or incidental runtime order.

## 10. Functions, Actions, and Services in Context

Beyond variables, the evaluator may need to call built-in functions, user-defined functions, or actions provided by the application.

Example:

~~~text
if order.total > 0 {
  call paymentService.charge(order)
}
~~~

The context may contain a registry:

~~~text
FunctionEnvironment
  abs -> math.abs
  round -> math.round
  paymentService.charge -> approved action
~~~

### 10.1. Function Registry

The registry maps names or symbols to implementations with signatures:

~~~text
FunctionDefinition
  symbol
  parameterTypes
  returnType
  implementation
  effects
~~~

The evaluator must confirm the call has the right number and types of arguments. The return value must match the declared type.

### 10.2. Pure Functions and Functions with Side Effects

A pure function depends only on its arguments and does not alter external state. The same arguments always produce the same result.

A function with side effects can read a clock, access data, write state, or call an external service.

This distinction matters for:

- Expression optimization.
- Memoization.
- Testing.
- Reproducibility.
- Authorization.
- Parallel execution.

A function with side effects must not be memoized as if it were a pure function.

### 10.3. Runtime Services and Dependency Injection

Instead of giving the evaluator access to global singletons, services can be passed through the context:

~~~text
RuntimeServices
  clock
  repository
  logger
  eventPublisher
~~~

This approach facilitates testing with mock services, restricting permissions, and using different configurations per run.

### 10.4. Capability-Based Context

For DSLs that execute actions, the context may expose only the capabilities the program is permitted to use.

For example, a workflow is only allowed to read customer data and emit events; it does not have permission to delete accounts or submit payment requests. The evaluator registers only authorized actions.

This is a critical boundary when running user- or tenant-authored DSLs. The mere existence of a function in the runtime is no reason for every DSL program to be allowed to call it.

## 11. Context and Data Types

The context does not only store values; it also needs to provide enough type information for the evaluator to perform valid operations.

Example:

~~~text
price: Decimal = 120.50
quantity: Integer = 2
~~~

When evaluating `price * quantity`, the evaluator needs to know whether multiplying `Decimal` by `Integer` is supported or requires conversion.

### 11.1. Typed Values

A runtime can represent values using:

~~~text
Value
  type
  payload
  nullState
~~~

Or use dedicated value classes:

~~~text
IntegerValue
DecimalValue
StringValue
BooleanValue
ObjectValue
ListValue
NullValue
~~~

The exact structure depends on the implementation. What matters is not relying entirely on host-language types if the DSL has its own type system.

### 11.2. Type Environment

The type environment may store:

- Type declarations.
- Subtype relationships.
- Property types.
- Function signatures.
- Conversion rules.
- Generic or collection types.

Some type information can be resolved statically before running. The runtime still needs to retain type metadata to check dynamic values or execute expressions whose types depend on data.

### 11.3. Coercion and Conversion

If the DSL permits implicit type conversion, the evaluator needs explicit rules:

~~~text
Decimal + Integer
String + Integer
Date + Duration
~~~

JavaScript or Java conversions should not be invoked implicitly because host-language semantics may differ from the DSL.

A conversion registry can be defined to allow only specified conversions. Lossy conversions should be handled separately or require explicit syntax.

## 12. Null, Absent Values, and Access Errors

The evaluation context needs to distinguish a nonexistent variable from an existing variable holding null.

Example:

~~~text
customer = null
~~~

If the evaluator looks up `customer` and finds a binding whose value is null, that differs from there being no binding for `customer`.

A lookup result model:

~~~text
LookupResult
  Found(value)
  Uninitialized
  NotFound
~~~

Where `value` may be `NullValue` if the DSL supports null.

### 12.1. Property Access

For the expression `customer.address.city`, the following may occur:

- `customer` is not declared.
- `customer` is uninitialized.
- `customer` is null.
- `customer` has no `address` property.
- `address` is null.
- `address` has no `city` property.

Each case has a distinct cause and should produce an appropriate diagnostic.

### 12.2. Safe Navigation

A DSL may support a safe navigation operator:

~~~text
customer?.address?.city
~~~

If an intermediate element is null, the expression can return null instead of throwing an error. It must be specified whether the operator also handles absent values or only null, and how the result type is inferred.

### 12.3. Defaulting Operator

A defaulting operator can provide a fallback value:

~~~text
customer.nickname ?? "Guest"
~~~

The evaluator needs to specify whether the operator treats null, absent, or both as cases to use the right-hand value. This must align with variable and property semantics.

## 13. Evaluation Order and Determinism

The context can change while an expression is being evaluated if the DSL permits side effects. Therefore, evaluation order must be specified.

Example:

~~~text
charge(account) + updateBalance(account)
~~~

If both calls have side effects, changing the order can alter the result or cause unwanted behavior.

### 13.1. Argument Order

For a call:

~~~text
calculate(nextValue(), currentValue())
~~~

The DSL needs to specify whether arguments are evaluated left-to-right, right-to-left, or by another rule. A runtime should not depend on list iteration order provided incidentally by a data structure.

### 13.2. Short-Circuiting

Logical operators typically short-circuit:

~~~text
isAuthorized && chargePayment()
~~~

If the left-hand side is false, the right-hand side may not be evaluated. This is both a performance rule and affects side effects and security.

Similarly, for OR, if the left-hand side is true, the right-hand side may be skipped.

### 13.3. Result Reproducibility

If an expression depends on `currentTime`, randomness, or external data, the same AST and variables may produce different results across runs.

`Clock`, `RandomSource`, or `DataAccess` can be passed through the context so tests can control them and the runtime can record data sources.

### 13.4. Snapshot Context

Some evaluations need to observe a consistent state throughout an expression or transaction. The runtime can create a snapshot context or transaction-bound context to avoid reading different data versions between steps.

## 14. Context in Workflows and Execution Steps

Workflow DSLs typically have a context spanning multiple steps. Each step can receive inputs, produce outputs, and share some data with subsequent steps.

Example:

~~~text
workflow placeOrder(orderId) {
  step load {
    output order = repository.findOrder(orderId)
  }

  step calculate {
    output total = order.items.sum(item.price)
  }

  step charge {
    paymentService.charge(order, total)
  }
}
~~~

The workflow context may contain:

~~~text
WorkflowContext
  inputs
  sharedVariables
  stepResults
  currentStep
  executionMetadata
~~~

### 14.1. Step Inputs and Outputs

A step can receive bindings from workflow inputs and outputs of prior steps. It is necessary to determine:

- Are outputs added to the shared scope?
- Can an output name collide with an input?
- Can a step read outputs of a step that has not run yet?
- When a step fails, do old outputs remain?
- Is overwriting an existing binding allowed?

A workflow with a dependency graph should only let a step read outputs from completed steps or declared dependencies.

### 14.2. Per-Step Context

A child context can be created for each step:

~~~text
Workflow Context
    |
    +-- Load Step Context
    |
    +-- Calculate Step Context
    |
    +-- Charge Step Context
~~~

Each step can have its own local variables, while the workflow context holds shared data. When a step finishes, only published outputs are promoted back to the workflow context.

### 14.3. Retries

When retrying a step, how the context is restored must be defined:

- Use initial inputs.
- Use a snapshot from before the first attempt.
- Retain some already-produced outputs.
- Create an entirely new context.

If a step has side effects, retries also need an idempotency key or a mechanism ensuring the same action is not unintentionally performed twice.

## 15. Context in Query Expressions and Dataset Processing

A query DSL typically evaluates expressions per record. The context can swap `current row` while keeping outer bindings intact.

Example:

~~~text
from Order as order
where order.total > minimumTotal
select order.id
~~~

The context may contain:

- `minimumTotal`: a variable outside the query.
- `order`: the current record.
- Permitted query functions.
- Schema or type metadata of the data source.

### 15.1. Row Context

When processing each record, the evaluator creates or updates a row context:

~~~text
QueryContext
  outerEnvironment
  currentRow
  aliasBindings
  queryFunctions
~~~

If a query runs over many records, each predicate evaluation must use the right row. `currentRow` should not be stored in a global variable shared across threads.

### 15.2. Correlated Subqueries

A subquery can reference bindings from an outer query:

~~~text
from Customer as customer
where exists (
  from Order as order
  where order.customerId == customer.id
)
~~~

The subquery has its own environment linked to the outer environment. The resolver must define whether the name `customer` inside the subquery is allowed to reference the outer scope.

### 15.3. Aggregate Context

Functions such as `sum`, `count`, `min`, and `max` may require a dataset or accumulator. They can be treated as function invocations with their own aggregate state rather than placing all intermediate values into the shared environment.

This avoids name collisions and manages accumulator lifetimes cleanly.

## 16. Context in Asynchronous and Parallel Execution

Some DSLs support async actions, parallel workflows, or event handling. In these cases, sharing context must be designed carefully.

### 16.1. Context Propagation

When a step invokes an asynchronous task, the runtime may need to propagate:

- Execution ID and trace.
- User or tenant identity.
- Deadline and cancellation.
- Locale or formatting settings if needed.
- Transaction or correlation metadata.
- Bindings permitted to be shared.

The entire context should not be propagated blindly by default. Some parts such as mutable environments or transactions may not be safe to share across threads or processes.

### 16.2. Immutable Context

An immutable context can be shared more safely across parallel branches:

~~~text
baseContext
   |
   +-- branch A context
   |
   +-- branch B context
~~~

Each branch creates its own child environment and publishes results only upon completion.

### 16.3. Avoiding Race Conditions

If two branches write to a `total` variable in a shared environment, the outcome can depend on completion order. Options include:

- Forbidding writes to shared bindings from parallel branches.
- Using separate outputs per branch.
- Using an explicit reducer or merge function.
- Using synchronization primitives if the DSL truly needs shared state.

Behavior should not depend on thread timing.

### 16.4. Cancellation and Deadlines

The execution context can hold a cancellation token and deadline. The evaluator must check them at safe points, such as between steps or before service calls.

A very short pure expression might not need checks at every node; a long loop or large query needs a checking mechanism so the runtime can stop promptly.

## 17. Context, Transactions, and Data Consistency

If the DSL performs data read/write operations, the context may be tied to the current transaction.

Example:

~~~text
transaction {
  account.balance = account.balance - amount
  ledger.record(account.id, amount)
}
~~~

The runtime needs to know which operations belong to the same transaction, when to commit or roll back, and how to handle errors.

### 17.1. Transaction Context

May contain:

~~~text
TransactionContext
  transactionId
  dataSession
  isolationLevel
  commitPolicy
~~~

The evaluator or action adapter receives the transaction from the context instead of opening a new transaction for every operation.

### 17.2. Nested Contexts

A workflow may open a transaction in which an operation calls another function. It must be defined whether the function uses the current transaction, creates a child transaction, or is prohibited from managing transactions.

Different choices carry different semantics. If nested transactions are created, savepoints or propagation modes must be specified.

### 17.3. Errors and Rollback

When a step raises an error, the runtime needs to know:

- Should the transaction roll back?
- Should compensation actions run?
- Should the context be preserved for workflow recovery?
- Should it retry?
- Which outputs are considered committed?

The context carries the necessary state, but transaction policies must be defined in the execution semantics.

## 18. Security Boundaries and Permissions in Evaluation Context

The evaluation context is where the runtime grants the program access to variables, functions, and services. Consequently, it is also a security boundary.

### 18.1. Do Not Expose Every Service in Context

If the DSL only needs to calculate order values, it should not be granted permissions to read the entire database or invoke all internal APIs.

Register only the capabilities needed for the program or tenant.

### 18.2. Separating User Data and System Data

A binding such as `currentUser` can be trusted system data. Variables declared by the DSL are program data. The program should not be allowed to overwrite `currentUser` if it is an authentication source.

Separate namespaces can be used:

~~~text
user variables
system context
approved services
~~~

Or symbol kinds and write permissions can prevent assignments to system bindings.

### 18.3. Tenant Isolation

In multi-tenant systems, the context needs to carry the tenant identity, and every data access service must enforce tenant scoping. One should not rely solely on a `tenantId` variable that the DSL could alter.

Tenant identity should be supplied via capabilities or context metadata that cannot be written by the program.

### 18.4. Resource Limits

The context can hold limits:

- Execution duration.
- Step count.
- Recursion depth.
- Action invocation count.
- Memory or data size.
- Query count.

The evaluator needs to check these limits at appropriate points. Placing a timeout only on the entire process may be insufficient if a DSL runs inside a shared service.

## 19. Error Handling and Diagnostics from Evaluation Context

Errors during evaluation often depend on context values or bindings.

Examples:

- Variable not found.
- Variable uninitialized.
- Property access on null.
- Calling a function absent from context.
- Wrong parameter count or types.
- Function denied due to missing capability.
- Deadline expired.
- Transaction no longer valid.

### 19.1. Evaluation Result

An evaluator can return a typed result:

~~~text
EvaluationResult
  Success(value)
  Failure(diagnostic)
  ControlSignal(signal)
~~~

Null should not be used to represent valid results, errors, and returns alike. States must be clearly distinguished.

### 19.2. Diagnostics with Source Location

Each AST node should keep a source span. When lookup fails, the evaluator can emit a diagnostic at the exact `NameReference` rather than only reporting generically that the program failed to run.

Example:

~~~text
Unknown variable taxRtae.
Did you mean taxRate?
Source: pricing.dsl, line 12, column 18.
~~~

Suggestions can be generated from the symbol table, while messages can be localized at the presentation layer.

### 19.3. Preserving the Root Cause

If an action calling an external service fails, the runtime should retain the cause or an appropriate technical error code. A user-facing message might say "Unable to complete payment operation", while internal logs retain the correlation ID and adapter error.

Do not include stack traces or sensitive data in user-facing messages when inappropriate.

## 20. Designing an EvaluationContext API

A simple API can use a parent-child environment and a set of runtime services.

Java example:

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

final class Environment {
    private final Environment parent;
    private final Map<String, Object> values = new HashMap<>();

    Environment(Environment parent) {
        this.parent = parent;
    }

    void define(String name, Object value) {
        if (values.containsKey(name)) {
            throw new IllegalArgumentException(
                "Duplicate binding: " + name
            );
        }
        values.put(name, value);
    }

    Optional<Object> lookup(String name) {
        if (values.containsKey(name)) {
            return Optional.ofNullable(values.get(name));
        }
        return parent == null
            ? Optional.empty()
            : parent.lookup(name);
    }
}
~~~

Context class:

~~~java
record EvaluationContext(
    Environment environment,
    Object currentObject,
    RuntimeServices services
) {}
~~~

Evaluator:

~~~java
interface Expression {
    Object evaluate(EvaluationContext context);
}
~~~

Name reference node:

~~~java
record NameExpression(String name) implements Expression {
    @Override
    public Object evaluate(EvaluationContext context) {
        return context.environment()
            .lookup(name)
            .orElseThrow(() ->
                new IllegalStateException(
                    "Unknown variable: " + name
                )
            );
    }
}
~~~

This is a minimal illustration. Note one caveat: `Optional` cannot distinguish a nonexistent binding from an existing binding whose value is null. A full implementation should use a dedicated `LookupResult` and the DSL's `Value` type instead of `Object`.

### 20.1. Explicit Lookup Results

This can be modeled as:

~~~java
sealed interface LookupResult {
    record Found(Value value) implements LookupResult {}
    record Uninitialized() implements LookupResult {}
    record NotFound() implements LookupResult {}
}
~~~

Then the evaluator can produce distinct diagnostics for undeclared variables and uninitialized variables.

### 20.2. Immutable Context with Child Environments

Another approach is creating a new environment instead of mutating the active map:

~~~java
EvaluationContext child =
    context.withEnvironment(
        context.environment().child()
    );
~~~

An immutable API makes sharing contexts and parallel execution safer. However, if the DSL has mutable variables, a separate cell or store must be represented to preserve assignment semantics.

### 20.3. Do Not Use Global Mutable State

Do not store the current user, current order, or workflow variables in a shared static map. Two DSL runs could overwrite each other's data.

The context should be created per execution or per evaluation session, with clear lifetimes and access permissions.

## 21. Evaluating Expressions with Context

An evaluator can implement each AST node type as a function accepting `EvaluationContext`.

For example, an addition expression:

~~~java
record AddExpression(
    Expression left,
    Expression right
) implements Expression {
    @Override
    public Object evaluate(EvaluationContext context) {
        Object leftValue = left.evaluate(context);
        Object rightValue = right.evaluate(context);

        return numericAdd(leftValue, rightValue);
    }
}
~~~

In a DSL with a type system, `numericAdd` needs to use `Value` and the DSL's arithmetic rules rather than relying on host-language operators or casts.

### 21.1. Property Access

A `PropertyAccess` node can:

1. Evaluate the receiver.
2. Check null and receiver type.
3. Look up property metadata.
4. Read the value from the object or adapter.
5. Return a `Value` per the type system.

If the receiver is a proxy object or external data source, reading a property may require a capability and may produce an access error.

### 21.2. Function Calls

A `FunctionCall` node can:

1. Resolve the function symbol.
2. Evaluate arguments in the specified order.
3. Check types.
4. Check capabilities or permissions.
5. Invoke the implementation.
6. Normalize the result into a `Value`.
7. Translate errors into diagnostics or runtime failures.

### 21.3. Passing Context Throughout

Child nodes typically receive the same current context. Nodes that create scopes or invoke functions create child contexts according to their rules.

A brand-new context should not be created for every node unnecessarily, as that incurs overhead and can accidentally drop parent bindings.

## 22. Testing Evaluation Context

The context underpins runtime semantics, so resolution and lifecycle cases must be tested.

### 22.1. Lookup Tests

- Find binding in current scope.
- Find binding in parent scope.
- Child binding shadows parent binding.
- Name not found.
- Distinguish null from nonexistent.
- Distinguish uninitialized from initialized.

### 22.2. Function and Frame Tests

- Pass correct parameters.
- Missing or excess parameters.
- Invalid argument types.
- Two calls have independent frames.
- Recursion retains separate bindings.
- Returns and exceptions clean up frames properly.

### 22.3. Closure Tests

- Closure accesses bindings in declaring scope.
- Capture by value or by reference per specification.
- Closure outlives exiting its block.
- Multiple closures have independent environments.
- Resources are not held beyond required lifetimes.

### 22.4. Current Object and Workflow Tests

- `this` points to the correct instance.
- Context receiver has proper precedence.
- Steps can only read valid outputs.
- Retries restore context accurately.
- Two concurrent workflows do not unintentionally share bindings.

### 22.5. Security and Resource Tests

- Ungranted capabilities cannot be invoked.
- A tenant cannot read another tenant's data.
- Deadlines and cancellations are respected.
- Recursion and step limits are enforced.
- Diagnostics do not leak secrets.

### 22.6. Determinism Tests

Use mock clocks, random sources, and fake services so test results are repeatable. Given the same AST and equivalent contexts, pure functions must produce identical results.

## 23. Common Design Pitfalls

**Using a single global map for all runs.** Workflows can overwrite each other's bindings. Create contexts per execution and scope.

**Equating context with environment.** The environment stores bindings; the evaluation context may also need the current object, function registry, and runtime services. Separating responsibilities keeps the API clear.

**Not specifying lexical vs. dynamic scope.** The same function can produce different results depending on the caller. Choose and document lookup rules.

**Using null to represent every missing-data state.** Nonexistent bindings, uninitialized bindings, and bindings with a null value are distinct cases.

**Not creating separate frames for function calls.** Parameters and local variables of calls can overwrite one another, especially in recursion.

**Unclear closure capture semantics.** Users do not know whether the function retains old values or observes new updates. Define capture by value or by reference.

**Allowing every function and service in the context.** Programs may perform unintended actions. Grant minimal capabilities.

**Sharing mutable context across parallel branches.** Results can depend on timing. Use immutable contexts, separate outputs, or explicit merge rules.

**Letting the host language dictate semantics.** Null rules, operators, and type conversions in Java or JavaScript may differ from the DSL. Implement custom type/value semantics.

**Not retaining source locations.** Runtime errors become hard to link back to source expressions. Keep source spans on AST nodes and pass them into diagnostics.

## 24. Evaluation Context Design Process

When building a DSL runtime, you can follow this sequence:

### Step 1: List Data Needed During Evaluation

Identify which variables, parameters, functions, types, current objects, services, and metadata are actually required.

### Step 2: Define Binding Semantics

Specify how variables are declared and assigned; distinguish absent, uninitialized, null, and value; determine which variables can mutate.

### Step 3: Define Scope and Lookup

Choose lexical or dynamic scope, shadowing rules, how child scopes are created, and how scopes end.

### Step 4: Define Function Calls

Specify argument evaluation order, frame creation, returns, exceptions, recursion, and closures.

### Step 5: Define Current Object and Context Receiver

Specify `this`/`self`, implicit property access, and handling when multiple context objects exist.

### Step 6: Separate Runtime Services and Capabilities

Place clocks, repositories, actions, or services into the context per granted permissions. Determine which services are pure and which have side effects.

### Step 7: Design Lifecycle and Concurrency

Define how long the context lives and how it is passed across steps, async tasks, retries, and transactions. Avoid unintended sharing of mutable state.

### Step 8: Design Errors and Limits

Specify diagnostics for lookups, nulls, types, permissions, and timeouts. Define limits on depth, step count, time, and resources.

### Step 9: Test Semantics

Test lookups, shadowing, frames, closures, current objects, workflows, concurrency, security, and reproducibility.

## 25. Comprehensive Example: Evaluating an Expression in an Order DSL

Suppose a DSL declares:

~~~text
entity Order {
  property subtotal: Decimal
  property taxRate: Decimal
}

workflow calculateOrder(order) {
  variable shippingFee = 30000

  evaluate order.subtotal * (1 + order.taxRate) + shippingFee
}
~~~

When the workflow runs with an `order` having `subtotal` of 500000 and `taxRate` of 0.1, the runtime constructs the context:

~~~text
EvaluationContext
  environment:
    order -> Order(subtotal=500000, taxRate=0.1)
    shippingFee -> 30000

  currentObject:
    workflow instance

  functions:
    decimal arithmetic functions

  services:
    approved runtime services
~~~

The evaluator processes the expression following the AST structure:

1. Look up `order` in the environment.
2. Read `order.subtotal` and get 500000.
3. Read `order.taxRate` and get 0.1.
4. Evaluate `1 + 0.1` to 1.1 per `Decimal` rules.
5. Multiply 500000 by 1.1, yielding 550000.
6. Look up `shippingFee` and get 30000.
7. Add both results, yielding 580000.

If another workflow uses `shippingFee` of 50000, the same AST yields 600000 because the context differs.

If `order` is null, the evaluator emits a property access error or applies safe navigation per semantics. If `shippingFee` was not declared, a lookup error is emitted at the `NameReference`. If the expression runs inside a tenant, services in the context are only allowed to read data belonging to that tenant.

This example shows how the evaluation context determines the data and capabilities an expression can observe, while the AST describes the structure of the computation.

## 26. Conclusion

The evaluation context is the collection of environments, bindings, and services an evaluator uses to determine the value of an expression or execute a DSL statement. It may contain the variable environment, parameters, functions, types, current object, runtime services, and execution metadata.

A well-designed runtime must clearly specify how bindings are created and looked up, nested scopes, lexical vs. dynamic scope, stack frames, closures, current objects, nulls, evaluation order, and context propagation. For workflows or asynchronous systems, outputs, retries, transactions, concurrency, and context lifecycles must be managed. When running untrusted DSLs, the context also acts as the boundary for granting capabilities and enforcing resource limits.

Keep the AST independent of per-run data, create contexts per execution, use consistent lookup rules, and clearly distinguish data states. When the context is well-structured, the same DSL program can be evaluated in many different environments while preserving predictable, testable, and safe semantics.
