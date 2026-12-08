# Variables and Runtime Scope

When a DSL is executed, expressions and statements need a place to read, store, and update values. Variables provide names for programs to reference values; runtime scope determines which names are visible at a given location and how long those values exist. These two concepts form the foundation of how an interpreter or generated target code manages state during DSL execution.

For example, a rule might use the variable `order`, a local variable `discount`, and a configuration value `minimumTotal`. `order` may come from the rule engine's context, `discount` exists only during the current evaluation, and `minimumTotal` may be declared at the module level. Without clearly defining the origin, scope, and lifetime of values, the same name can be interpreted differently across runs or across parts of a program.

## 1. What is a Variable in a DSL?

A variable is a binding between a name and a value or a storage location that can hold a value. When an expression references a variable name, the runtime looks up the corresponding binding in the current environment and retrieves the value according to the DSL's rules.

Example:

```text
let quantity = 3
let unitPrice = Money(120_000, VND)
let total = quantity * unitPrice
```

In this example, `quantity`, `unitPrice`, and `total` are names bound to values. The runtime needs to know the type and value of each binding to evaluate subsequent expressions.

Variables in a DSL can represent:

- Temporary values computed inside an expression or block.
- Parameters passed into a function, rule, or workflow.
- Data of domain objects such as `order` or `customer`.
- Module-level configuration or constants.
- The result of a previous step in a process.
- State persisted across multiple executions if the DSL supports persistence.

### 1.1. Variable Names and Bindings

A name is how a program refers to a binding. A binding can also hold type information, read/write permissions, scope, declaration location, and initialization status.

This can be modeled simply:

```text
Binding
├── name: "quantity"
├── value: 3
├── type: Integer
├── mutable: false
└── declaration: source span
```

This is a conceptual model. An actual runtime may store bindings in a map, stack frame slot, object, register, or another structure.

### 1.2. Variables Differ from Properties

A local variable like `discount` is typically declared inside a block or function. A property like `order.total` belongs to a domain object. Reading and writing properties may follow permissions, validation, lazy loading, or side effects different from local variables.

Example:

```text
let discount = Money(0, VND)
order.discount = discount
```

`discount` is a local binding; `order.discount` is a property of the `order` object. The two locations can hold values of the same type yet have different lifetimes and update rules.

## 2. What is Runtime Scope?

Scope is the region of a program in which a name can be referenced and resolved to a specific binding. Runtime scope is how the runtime enforces those rules during program evaluation.

Example:

```text
let threshold = 100

rule checkOrder {
    let eligible = order.total >= threshold
    if eligible {
        let message = "Approved"
        notify(message)
    }
}
```

`threshold` is declared outside the rule, so it can be used inside the rule if the DSL allows rules to see that scope. `eligible` belongs to the rule's scope. `message` exists only inside the `if` block and cannot be referenced after the block ends.

Scope helps:

- Restrict where a name can be used.
- Avoid collisions between identical names in different regions.
- Determine how variables are looked up when multiple declarations share a name.
- Manage lifetimes and when data is released.
- Isolate data between calls to functions, rules, or workflows.
- Support type checking and semantic analysis.

### 2.1. Scope Is Not Merely Textual Position

In many languages, scope is determined from source code structure (lexical scope). The runtime builds the corresponding environment during execution. Some other languages have dynamic scope, where name lookup depends on the active call chain. The DSL must explicitly state which model is used.

### 2.2. Scope and Lifetime Are Related but Distinct Concepts

Scope decides where a name can be seen. Lifetime decides how long a value or binding exists. A closure can retain a binding after the declaring function has returned; in that case, visibility in program structure and physical existence duration do not coincide.

## 3. Environment and Store at Runtime

Interpreters often use two concepts to describe state:

- **Environment:** maps names or symbols to bindings.
- **Store:** maps storage locations to current values.

For example, the environment might state that `quantity` points to location `L1`; the store holds the value `3` at `L1`.

```text
Environment E
├── quantity -> L1
└── total    -> L2

Store S
├── L1 -> 3
└── L2 -> Money(360000, VND)
```

Separating environment and store helps describe mutable variables: the binding still points to the same location, while the value in the store can change when an assignment is executed.

### 3.1. Nested Environments

An environment can point to a parent environment:

```text
Block Environment
├── message -> L3
└── parent -> Rule Environment
                  ├── eligible -> L2
                  ├── order    -> L1
                  └── parent -> Module Environment
```

When looking up `order` inside the block, the runtime checks the current block first. If not found, it walks up to parent environments until it finds the binding or reaches the end of the environment chain.

### 3.2. Environment and Symbol Table

A symbol table is typically a compiler structure used to store declaration info and resolve names. The runtime environment stores actual bindings during a run. The two structures can be linked by symbol ID, though they are not necessarily the same object.

The compiler can assign each variable a symbol ID and slot index. The runtime uses the slot index for fast access instead of looking up string names in a map every time.

## 4. Common Scope Kinds

A DSL may have multiple scope levels. Exact names and boundaries depend on the design, but common levels include:

| Scope Kind | Example | Usage Scope |
|---|---|---|
| Global/project | Project-wide constants or declarations | Multiple modules per access policy |
| Module | Declarations within a module | Files or components belonging to the module |
| Rule/workflow | Context and variables of a rule/workflow | Within that construct's evaluation or execution |
| Function | Parameters and local variables | Within a function invocation |
| Block | Variables declared inside `{ ... }` | Within the block and nested child blocks |
| Expression/local binding | Temporary variable or binding inside an expression | Within the expression region where defined |

### 4.1. Global Scope

Global scope contains names shared at the program or runtime level. For instance, a DSL might provide the constant `VND`, the function `now()`, or the `logger` service globally.

Global scope must be controlled because global bindings can create hidden dependencies and complicate testing. Environment-dependent values such as current time or configuration should be passed via the execution context if reproducibility is required.

### 4.2. Module Scope

Module scope contains declarations belonging to a module, such as entities, functions, constants, or exported rules. Import/export rules decide which names other modules can access.

Example:

```text
module sales

const minimumOrder: Money = Money(100_000, VND)
export function calculateTotal(order: Order): Money {
    return order.total
}
```

`minimumOrder` may be module-internal; `calculateTotal` is exported. Module scope and access permissions must be distinguished: a name can exist in a module without being visible to other modules.

### 4.3. Function Scope

Each function call typically creates an activation record or stack frame holding parameters, local variables, return address, and needed execution data.

```text
function calculateDiscount(order: Order): Money {
    let rate = 0.1
    let discount = order.total * rate
    return discount
}
```

`order`, `rate`, and `discount` belong to the scope of that function call. If the function is called multiple times, each invocation has its own local bindings, unless the DSL specifies static variables or shared state.

### 4.4. Block Scope

Block scope restricts variables to a block of statements:

```text
if order.isPaid {
    let statusMessage = "Paid"
    notify(statusMessage)
}

// statusMessage is no longer visible here
```

When the block exits, local bindings are no longer resolvable from subsequent code. If no closures or retained references exist, the runtime can reclaim the corresponding data.

### 4.5. Rule and Workflow Scope

For business DSLs, a rule or workflow can create its own scope holding the current object, result variables, step state, and execution info.

Example:

```text
rule highValueOrder {
    let order = context.currentOrder
    let isHighValue = order.total >= context.minimumTotal
    when isHighValue
    then markForReview(order)
}
```

`context` may be provided by the rule engine; `order` and `isHighValue` are variables of the rule evaluation. It must be defined whether they are retained across evaluations or created fresh each time.

## 5. Lexical Scope and Dynamic Scope

There are two important name-lookup models.

### 5.1. Lexical (Static) Scope

Lexical scope determines bindings based on declaration position in source code. A function sees variables in the enclosing scope where the function was defined, regardless of where the function is called from.

Example:

```text
let rate = 0.1

function calculate(amount) {
    return amount * rate
}

function processOrder() {
    let rate = 0.2
    return calculate(100)
}
```

With lexical scope, `calculate` uses `rate` from where it was defined, so the result is `10`, not `20`. The local variable `rate` inside `processOrder` does not alter the binding `calculate` references.

The advantages of lexical scope are predictable behavior, easier static analysis, and compatibility with closures.

### 5.2. Dynamic Scope

Dynamic scope looks up names along the active call chain. In the example above, when `calculate` is called from `processOrder`, it could see the caller's `rate` and return `20` if dynamic scoping rules apply.

Dynamic scope can be convenient for some temporary contexts, but makes behavior depend on the call path. The same function can return different results when called from different places even though its definition did not change.

### 5.3. Which Model Should a DSL Declare?

For most modern DSLs, lexical scope is easier to understand and verify. Dynamic scope is sometimes simulated intentionally via context objects or execution contexts instead of changing name resolution rules for the entire language.

For example, instead of dynamically resolving `currentUser` from the caller, the DSL can pass `context.currentUser` explicitly. This makes dependencies visible and supports testing.

## 6. Name Lookup Rules

With lexical scope, a common rule is searching from the innermost scope outward:

1. Scope of the current expression or block.
2. Scope of the enclosing block or function.
3. Scope of the rule/workflow.
4. Module scope.
5. Global scope or published default bindings.

This is an example; the DSL needs to specify the exact order, especially when imports, aliases, or multiple namespaces exist.

### 6.1. Lookup Through an Environment Chain

Pseudocode:

```text
lookup(name, environment):
    current = environment
    while current is not null:
        if current contains name:
            return current.binding(name)
        current = current.parent
    raise UnknownName(name)
```

In a compiler that resolves names before execution, the runtime may not need to look up strings. AST nodes can store symbol IDs or slot indices. Nonetheless, the nested environment model remains useful for understanding semantics.

### 6.2. Undeclared Names

If a name is not found in any valid scope, the compiler can report a static error. For dynamically constructed names or runtime data, errors may surface during execution. The DSL needs to define which names can be statically resolved and which are allowed dynamic lookup.

### 6.3. Imports and Module Scope

Imports can bring names into the current module scope or allow access via qualified names. If two modules export the same name, the DSL needs alias rules or must report ambiguity. The runtime should not pick a binding based on module load order.

## 7. Shadowing: Hiding Names

Shadowing occurs when a binding in an inner scope has the same name as a binding in an outer scope. In that case, lookup rules typically select the nearest binding.

Example:

```text
let status = "new"

if order.isPaid {
    let status = "paid"
    log(status)
}

log(status)
```

Inside the `if` block, `status` refers to the local variable with value `"paid"`. After the block, `status` refers to the outer binding with value `"new"`.

### 7.1. Is Shadowing Always Allowed?

Some DSLs allow shadowing for concise local names; other DSLs forbid duplicate declarations in nested scopes to reduce confusion.

If allowed, the compiler and IDE should show which binding each reference points to. If forbidden, diagnostics should point to both the shadowed declaration and the new declaration.

### 7.2. Shadowing Differs from Assignment

A new declaration in a child scope creates a distinct binding. Assignment updates an already resolved binding.

```text
let count = 1

if enabled {
    let count = 10  // new binding, shadows outer binding
    count = count + 1
}

count = count + 1   // updates outer binding
```

`let count = 10` should not be confused with `count = 10`; one creates a binding, while the other updates an existing binding according to DSL rules.

## 8. Declaration, Initialization, and Assignment

A variable's lifecycle typically begins with declaration, followed by initialization, and optionally new assignments.

### 8.1. Declaration

Declaration creates a name and binding in a scope:

```text
let quantity: Integer
```

### 8.2. Initialization

Initialization assigns the initial value:

```text
let quantity: Integer = 3
```

The DSL must specify whether uninitialized variables are allowed. If allowed, reading a variable before initialization must be rejected or return an explicit state; it should not return garbage values.

### 8.3. Assignment

Assignment updates the value of a mutable binding:

```text
var quantity = 3
quantity = quantity + 1
```

The compiler must confirm the variable is writable and the new value is type-compatible. If the DSL uses immutable variables, assignment after initialization is an error.

### 8.4. Initialize Once vs. Reassign Multiple Times

One can distinguish `let` (non-reassignable binding) from `var` (reassignable binding). This is a common convention, though a DSL may use different keywords or policies.

```text
let currency = VND
var total = Money(0, currency)
total = total + order.total
```

`currency` does not change its binding; `total` is updated multiple times. Whether values inside an object are mutable is a separate question from whether a variable can be reassigned.

## 9. Mutable and Immutable Bindings

Mutable variables allow changing the value stored at the binding; immutable variables disallow reassignment after initialization.

| Characteristic | Immutable | Mutable |
|---|---|---|
| Reassign binding | No | Yes |
| Data-flow reasoning | Generally easier | Requires tracking updates |
| Use in closures | Value easily determined | Requires capture and synchronization rules |
| Use in parallel processing | Low risk of reassignment races | Requires sharing controls |
| Example | `let threshold = 100` | `var attempts = 0` |

### 9.1. An Immutable Binding Does Not Mean an Immutable Object

Example:

```text
let order = loadOrder()
order.status = PAID
```

`order` cannot be reassigned to another object, yet the object it references may still have its properties mutated. The DSL must distinguish an immutable reference from an immutable value.

### 9.2. Benefits of Immutability

Immutable bindings reduce possible states, making code easier to read, optimize, and parallelize. For rule engines, using immutable temporary variables helps each rule evaluation produce more consistent results.

### 9.3. Controlling Mutation

If the DSL permits mutation, it must define whether changes immediately affect shared objects or create a new version. For domain data, assignments can be translated into commands or events rather than mutating objects directly.

## 10. Variable Lifetime and Storage

Lifetime is the duration for which a binding or value remains in existence. Lifetime can be shorter than, equal to, or longer than the scope where the name is visible.

### 10.1. Local Variables During a Call

Ordinary local variables are created when a function or block starts and expire when the corresponding scope ends.

```text
function calculate(order) {
    let total = order.total
    return total
}
```

When the function returns, the binding `total` can no longer be used by calling code. The runtime can reclaim the stack frame slot if no closures or retained references exist.

### 10.2. Stack Frames

Each function call can create a stack frame holding parameters and local variables:

```text
Call stack
┌─────────────────────────────┐
│ frame: processOrder         │
│ order -> slot 0             │
│ result -> slot 1            │
├─────────────────────────────┤
│ frame: calculateDiscount    │
│ order -> slot 0             │
│ rate -> slot 1              │
│ discount -> slot 2          │
└─────────────────────────────┘
```

When `calculateDiscount` finishes, its frame is removed from the call stack. A stack is a common implementation strategy, not a requirement of DSL semantics.

### 10.3. Heap and Shared Objects

Objects can be allocated on the heap and referenced by multiple bindings. An object's lifetime depends on remaining references or memory management mechanisms, not merely the scope of a single variable.

### 10.4. Module-Level and Global Lifetimes

Module-level or global bindings can live for the lifetime of the program or runtime. If they are mutable, state can leak across rule runs or requests. It must be defined clearly whether they reset and who is allowed to update them.

### 10.5. Persistent State

A long-running workflow may need to preserve variables across multiple activations or restarts. In that case, variables are no longer ordinary local runtime variables but persistent state, requiring schemas, versioning, serialization, and migration rules.

## 11. Closures and Captured Variables

A closure is a function or expression that can use variables from the scope where it was defined, even after that scope has ended.

Example:

```text
function makeThresholdChecker(minimum) {
    return function(order) {
        return order.total >= minimum
    }
}

let isLargeOrder = makeThresholdChecker(Money(500_000, VND))
```

The inner function uses `minimum`, even though `makeThresholdChecker` has already returned. The runtime must keep the captured binding alive long enough for the closure to continue functioning.

### 11.1. Capture by Value vs. by Reference

Two common conceptual approaches exist:

- **Capture by value:** the closure holds a copy or the value at closure creation time.
- **Capture by reference:** the closure holds a link to the original binding, so it can observe subsequent changes.

Example:

```text
var rate = 0.1
let calculate = () => amount * rate
rate = 0.2
```

If captured by reference, a subsequent call can use `0.2`. If captured by value at creation time, it can use `0.1`. The DSL must specify this behavior.

### 11.2. Capture and Lifetime

When a closure retains a binding from an outer scope, the runtime cannot free that binding just because the closure-creating function has finished. It may need to heap-allocate the environment or use a closure object holding captured values.

### 11.3. Mutable Capture and Concurrency

If multiple closures or threads access a mutable binding simultaneously, race conditions can occur. The DSL must specify synchronization, isolation, or restrict mutable capture in concurrent environments.

## 12. Variables in Rule Engines

Rule engines often evaluate the same rule over many objects or multiple times when data changes. Variable scope needs to be defined per evaluation.

Example:

```text
rule reviewLargeOrder {
    let currentOrder = context.order
    let limit = context.reviewLimit
    let shouldReview = currentOrder.total >= limit

    when shouldReview
    then createReviewTask(currentOrder)
}
```

Semantic questions:

- Is `currentOrder` created fresh for each evaluation or retained?
- Is `limit` a snapshot of the context at the start or re-read upon use?
- Is `shouldReview` cached?
- If the same rule runs concurrently on two orders, are bindings shared?
- Can an action update local bindings or only domain state?

A predictable design typically creates a dedicated environment per rule evaluation containing the context and local variables. Shared global or module bindings require an explicit policy.

### 12.1. Facts and Context

In a rule engine, input data may be called facts, context, or variables. Engine-supplied data must be distinguished from DSL-declared variables. Context data may be read-only; local variables may be assigned according to different rules.

### 12.2. Multiple Rules and Shared State

If multiple rules access the same object, execution order can affect observed values. The engine needs to define whether rules run sequentially, by priority, or in parallel; whether mutations commit immediately or are batched; and how conflicts are resolved.

## 13. Variables in Workflows and Long-Running Executions

Workflows often have multiple steps, can suspend waiting for events, and resume later. Therefore, variable scope and lifetime must be tied to the workflow lifecycle.

Example:

```text
workflow fulfillOrder(orderId) {
    let order = loadOrder(orderId)
    let payment = charge(order)
    waitForConfirmation(payment.id)
    let shipment = createShipment(order)
    return shipment
}
```

If the workflow suspends at `waitForConfirmation`, values needed in later steps may have to be saved. The runtime can serialize workflow state rather than keeping raw stack frames in memory.

### 13.1. Local Variables and Workflow State

Local variables exist only during normal synchronous execution. Workflow state is durably persisted over time, potentially across multiple workers or runtime restarts.

Not every local variable needs serialization. The compiler or workflow engine can analyze which variables remain used after suspension points and persist only those variables.

### 13.2. State Versioning

When a workflow definition changes while an old workflow is running, saved data may no longer match the new structure. State versioning, migration, or a policy to continue under the original definition version is required.

### 13.3. Isolation Between Workflow Instances

Each instance typically needs its own environment. If one instance's variables are shared with another instance, customer data or processing state can leak. This is both a semantic and a security constraint.

## 14. Execution Context and Pre-Supplied Variables

The runtime can provide an execution context containing environment information:

```text
ExecutionContext
├── currentUser
├── tenant
├── clock
├── locale
├── permissions
├── transaction
├── services
└── input data
```

The DSL can access these components via defined names or via a `context` object. It must be defined which components are available, whether they are writable, and whether they are accessible across all scope kinds.

### 14.1. Passing Context Explicitly

Passing context as a parameter makes dependencies visible:

```text
function evaluateOrder(context: ExecutionContext, order: Order) {
    return order.total >= context.minimumTotal
}
```

This is convenient for unit testing because a fake context can be constructed with a specific clock, user, and data.

### 14.2. Context Should Not Become a Global Mutable Bag

If every component arbitrarily reads and writes to a global context, dependencies become hard to trace and executions can interfere with each other. Read-only data, side-effecting services, and local state should be separated.

### 14.3. Clock and Reproducibility

If the DSL provides `now()`, the same program can yield different results at different times. The clock can be placed into the context so tests can fix time and workflows can determine the evaluation timestamp.

## 15. Scope and Concurrency

When a DSL allows rules, tasks, or expressions to run in parallel, mutable variables become an important issue.

### 15.1. Race Conditions

Two threads can simultaneously read and update a variable:

```text
var counter = 0

parallel {
    counter = counter + 1
    counter = counter + 1
}
```

If the two read/writes are not synchronized, the result may not be `2`. The DSL must specify which variables are shared, whether updates are atomic, and what synchronization mechanisms are supported.

### 15.2. Thread-Local or Task-Local Scope

Some runtimes create a dedicated context per thread, task, or workflow instance. This avoids sharing local bindings, but does not automatically guarantee that referenced objects are immutable or unshared.

### 15.3. Isolation Models

Design choices can include:

- Allowing only immutable local variables in parallel branches.
- Copying input data for each task.
- Using message passing instead of shared mutable state.
- Using locks or atomic operations for shared bindings.
- Combining task results via a defined merge operation.

Results should not depend on scheduler timing unless the DSL declares nondeterministic semantics.

## 16. Scope and Security

Scope does more than organize names; it also helps control data and access rights.

### 16.1. Least Privilege

A rule should only see the data and services needed for its task. Not all global variables, secrets, or sensitive services should be exposed in every environment.

### 16.2. Secrets and Credentials

Credentials can be provided via a secret store or dedicated capabilities rather than global variables that might be printed in logs. Diagnostics and debug views must avoid displaying secret values.

### 16.3. Tenant Isolation

In multi-tenant systems, the context and store must ensure one tenant's bindings cannot be accessed by another tenant. Separate scopes are part of the design, but must be paired with runtime permission checks.

### 16.4. Shadowing Sensitive Names

Allowing local variables to shadow names like `currentUser` or `permissions` can cause confusion. The DSL can forbid shadowing certain special context names or require qualified access to keep provenance clear.

## 17. Simple Environment Implementation Example

A small interpreter can model the environment as a map from names to bindings with a pointer to a parent:

```text
Environment:
    values: Map<Name, Value>
    parent: Environment?

define(name, value):
    values[name] = value

lookup(name):
    if name in values:
        return values[name]
    if parent exists:
        return parent.lookup(name)
    raise UnknownVariable(name)

assign(name, value):
    if name in values:
        values[name] = value
        return
    if parent exists:
        parent.assign(name, value)
        return
    raise UnknownVariable(name)
```

`define` creates a binding in the current environment. `lookup` searches from inside out. `assign` updates the nearest existing binding. A DSL may choose different semantics, such as forbidding cross-scope assignment or requiring explicit mutable declarations.

### 17.1. Creating a Child Scope

When entering a block:

```text
blockEnvironment = Environment(parent = currentEnvironment)
execute(block.statements, blockEnvironment)
```

When the block finishes, the runtime restores the previous environment. If a closure retains the block environment, it can continue existing after the block ends.

### 17.2. Activation Record for Functions

When calling a function, the runtime can create a new environment holding parameters and local variables, whose parent is the lexical environment captured when the function was defined.

```text
callEnvironment = Environment(parent = function.closureEnvironment)
bind parameters into callEnvironment
execute function body in callEnvironment
```

This models lexical scope and closures. An optimized runtime may use slot indices or frame layouts instead of maps.

## 18. Variables in Generated Code

If the DSL compiles to a target language, the backend must map DSL variables and scopes to corresponding target mechanisms.

### 18.1. Name Mangling

DSL names may collide with keywords or compiler-generated temporary names. The backend needs to rename them to avoid conflicts while preserving mappings back to source symbols.

DSL example:

```text
let class = "priority"
```

If `class` is a Java keyword, the backend can emit `class_` or a unique internal name. Source maps/debug metadata must preserve the link to the DSL name `class`.

### 18.2. Scope Mapping

DSL blocks can map to target `{}` blocks, function locals, or environment objects. If the target lacks identical semantics, the backend must generate wrappers or helpers to emulate them.

### 18.3. Closure Conversion

If the target does not support closures with the exact semantics the DSL needs, the compiler can convert closures into objects holding code and captured values. Capture by value vs. capture by reference must preserve source semantics.

### 18.4. Persistent Workflow Variables

Variables that must survive suspension points can be transformed into fields on a state object instead of local variables on the stack. The backend must serialize only necessary values and ensure type/version compatibility.

## 19. Diagnostics Related to Variables and Scope

Common errors must be reported at the exact location:

- Undeclared variable name.
- Variable used before initialization.
- Assignment to an immutable binding.
- Disallowed name shadowing.
- Variable out of scope.
- Closure capturing an invalid variable.
- Value shared beyond allowed scope.
- Non-serializable workflow variable.
- Unauthorized context variable access.

Example:

```text
Unknown variable "discount".
The variable is declared inside the previous if-block and is not visible here.
```

Or:

```text
Cannot assign to immutable binding "currency".
Declared with "let" at rules/pricing.dsl:4:5.
```

Diagnostics should provide the relevant declaration site, current scope, and suggestions for declaring or passing the value appropriately.

## 20. Common Design Pitfalls

| Mistake | Consequence | Fix |
|---|---|---|
| Not defining name lookup order | Same name may point to different bindings | Publish scope chain and resolution rules |
| Confusing declaration with assignment | Variables unintentionally created or updated | Use distinct syntax and semantics for define/assign |
| Not separating scope per call | Calls share local variables | Create separate activation environments |
| Allowing uncontrolled global mutables | State leaks across requests or rules | Restrict global state and use explicit contexts |
| Not specifying shadowing | Local names hide critical data | Allow conditionally or forbid shadowing |
| Not defining closure capture | Unpredictable changes after outer function exits | Specify capture by value/reference |
| Treating scope and lifetime as identical | Closures or workflows lose needed data | Define visibility and lifetime separately |
| Sharing mutable state in parallel blocks | Race conditions and nondeterministic results | Isolation, immutability, or synchronization |
| Using context as a global bag | Hidden dependencies and hard testing | Pass structured contexts with clear permissions |
| Not versioning persistent state | Old workflows incompatible with new definitions | Schema versioning and migration |

## 21. Testing Variables and Runtime Scope

Testing must verify both static name resolution and runtime behavior:

1. Variables in the same block are read accurately.
2. Child block variables are not visible after the block ends.
3. Nested scopes resolve the nearest binding.
4. Shadowing creates a distinct binding without modifying outer bindings.
5. Assignment updates the exact resolved binding.
6. Immutable bindings reject assignment.
7. Each function call has its own local environment.
8. Closures retain bindings per defined capture semantics.
9. Rules running in parallel do not leak data across evaluations.
10. Workflows save/restore variables accurately across suspension points.
11. Contexts disallow accessing unauthorized data.
12. Diagnostics point to exact declaration and reference locations.

For DSLs with both an interpreter and a compiler backend, the same scope test suite should run against both execution modes to confirm consistent semantics.

## 22. Design Principles for Variables and Scope in DSLs

When designing a runtime, the following principles can be applied:

1. **Define bindings clearly.** Distinguish name, value, storage location, type, and mutability.
2. **Publish the scope chain.** State lookup order from blocks to modules and globals.
3. **Choose lexical or dynamic scope intentionally.** Do not let name lookup depend on implementation accidents.
4. **Separate scope and lifetime.** Specify name visibility duration separately from data existence duration.
5. **Distinguish declaration and assignment.** Specify `let`, `var`, or equivalent syntax.
6. **Control shadowing.** State which names can be shadowed and how to access outer bindings.
7. **Define closure capture.** Choose capture by value/reference and handle lifetimes.
8. **Isolate each execution.** Rules, functions, and workflow instances need appropriate environments.
9. **Limit mutable shared state.** Specify isolation and concurrency semantics.
10. **Pass context explicitly.** Clarify data, clock, permissions, and runtime services.
11. **Protect sensitive data.** Apply least privilege and tenant isolation.
12. **Test both interpreter and generated targets.** The same program must share equivalent scope semantics.

## 23. Conclusion

A variable is a binding between a name and a value or storage location; runtime scope defines where a name can be resolved during execution. Runtimes typically use an environment to look up bindings and a store to manage values, with nested scopes for blocks, functions, rules, modules, and globals.

DSL design must clearly define lexical vs. dynamic scope, name lookup order, shadowing, declaration and assignment, mutability, lifetime, and closure capture. For rule engines and workflows, additional rules are needed for isolating each evaluation, persisting state across suspension, handling concurrency, and protecting data in the context.

When these rules are consistently specified, interpreters and code generators can manage variables with identical semantics. DSL authors can also readily predict which name is in use, how long values live, and whether a change in one scope affects the rest of the program.
