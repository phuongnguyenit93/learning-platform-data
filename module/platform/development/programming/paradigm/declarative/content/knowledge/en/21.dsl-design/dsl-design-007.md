# Parameters, Variables, References, and Scoping Rules

A DSL (Domain-Specific Language) is only usable when authors know where a value comes from and which rules resolve a name. In the expression:

~~~text
total >= minimumAmount
AND customer.region IN allowedRegions
~~~

readers need to know whether `total` is computed inside the expression, whether `minimumAmount` is a parameter passed by the caller or a configuration value, which attribute `customer.region` points to, and which module owns `allowedRegions`. If the DSL does not specify these rules clearly, the same expression can be interpreted differently depending on call site or execution environment.

DSL design must therefore define four concepts:

- **Parameter:** an input declared on a specification, function, rule, or module.
- **Variable:** a name bound to a value or quantity within an evaluation scope.
- **Reference:** a way to point to a variable, attribute, configuration entry, or named component defined elsewhere.
- **Scope:** the region where a declaration is visible and the name-lookup rules applied during expression evaluation.

This lesson uses an order policy DSL as a running example. Illustrative syntax does not belong to any specific language; it highlights decisions a DSL designer must publish.

## 1. Distinguishing Parameters, Variables, and References

These concepts are related yet not interchangeable.

| Concept | Where declared? | Role | Example |
|---|---|---|---|
| Parameter | Signature of a policy, function, or module | Receives data from the caller | `minimumAmount: Money` |
| Local variable | Inside a policy body or block | Names a value for reuse | `let total = order.total` |
| Reference | Inside an expression | Points to a declared name or property | `order.customer.region` |
| Scope | Defined by DSL structure | Bounds where a name is visible | Block of policy `Checkout` |

Example:

~~~text
policy Checkout(
    order: Order,
    minimumAmount: Money
) {
    let total = order.total
    require total >= minimumAmount
}
~~~

`order` and `minimumAmount` are parameters. `total` is a local variable. The expressions `order.total` and `minimumAmount` contain references to bound data.

Parameters are typically bound when invoking a policy. Local variables are typically created while evaluating the policy body. References are how expressions consume those bindings.

## 2. Designing Parameters

Parameters define the inputs a specification requires to evaluate. Parameter signatures are part of the DSL's interface, so names, types, ordering, default values, and validation rules all affect reusability.

### 2.1. Required Parameters

Required parameters must be supplied by the caller:

~~~text
policy IsEligible(
    customer: Customer,
    order: Order
) {
    require customer.isActive
    require order.total > VND(0)
}
~~~

If the caller omits `order`, the DSL should report a binding error when validating or compiling the policy. Do not silently substitute `null`, an empty object, or an undocumented global value.

Required parameters catch missing data early and clarify what a policy needs to produce an outcome.

### 2.2. Named Parameters and Positional Parameters

A DSL can support positional calls:

~~~text
IsEligible(currentCustomer, currentOrder)
~~~

or named calls:

~~~text
IsEligible(
    customer = currentCustomer,
    order = currentOrder
)
~~~

Positional calls are concise yet error-prone when multiple parameters share the same type. Named calls are easier to read, friendly to adding optional parameters, and less dependent on declaration order.

A DSL can support both, provided it specifies:

- Can positional and named arguments be mixed?
- Must positional arguments precede or follow named arguments?
- Can the same parameter be passed twice?
- Are parameter names case-sensitive?
- Does an unrecognized parameter name error immediately?

Common best practice is rejecting duplicate arguments, unknown parameters, and missing required parameters.

### 2.3. Default Values

Optional parameters can declare default values:

~~~text
policy Checkout(
    order: Order,
    minimumAmount: Money = VND(100000)
) {
    require order.total >= minimumAmount
}
~~~

Callers can omit `minimumAmount` to use the default or supply an explicit value:

~~~text
Checkout(order = currentOrder)

Checkout(
    order = currentOrder,
    minimumAmount = VND(500000)
)
~~~

The DSL must specify when defaults are evaluated. A predictable choice is evaluating defaults when creating the call's bindings within the published context. If a default depends on time-varying configuration or environment state, establish a single snapshot for the entire evaluation.

Default values should be stable, typed, and free of side effects. Never send network requests or mutate data simply because an optional parameter was omitted. If defaults are allowed to reference other parameters, the DSL must define dependency ordering and detect cycles; a simpler design restricts defaults to constants and pure built-ins.

Binding precedence should be predictable: values passed explicitly by the caller take precedence; if omitted, defaults apply. Configuration values should only participate when expressions reference a `config` namespace or when the signature explicitly declares that source—never silently override arguments.

### 2.4. Typed Parameters

Types allow the DSL to check passed values before execution:

~~~text
policy ShippingFee(
    weight: Decimal,
    region: Region,
    express: Boolean = false
)
~~~

Types do more than catch a string accidentally passed to a numeric parameter. Domain types also prevent unit mismatches:

- `Money` differs from `Decimal`.
- `Duration` differs from `Integer`.
- `Region` differs from `String`.
- `Percentage` differs from `Money`.

For example, `VND(100000)` conveys the unit far more clearly than a bare `100000` without context. DSLs should prefer domain types for values with business meaning.

### 2.5. Constrained Parameters

Parameters can carry validity constraints:

~~~text
policy BulkDiscount(
    quantity: Integer where quantity > 0,
    rate: Percentage where rate >= 0 and rate <= 30
)
~~~

Parameter constraints should be checked at the binding boundary. If `rate` falls outside the allowed range, the error should report the parameter name, received value, and violated condition.

Do not wait until a deeply nested expression fails to catch an invalid parameter, because tracing the error back becomes harder.

### 2.6. Collection and Variadic Parameters

Some specifications accept sets of values:

~~~text
policy RegionPolicy(
    allowedRegions: Set<Region>
)
~~~

Callers can pass a set:

~~~text
RegionPolicy(
    allowedRegions = {NORTH, CENTRAL, SOUTH}
)
~~~

If the DSL supports variadic parameters, distinguish a list passed as a single value from multiple individual arguments. Also define ordering, element count limits, and empty-list handling.

## 3. Variables and Bindings

A variable is a name bound to a value within an evaluation environment. A DSL can use keywords like `let`, `var`, or `const` to indicate binding semantics.

### 3.1. Immutable Bindings

With `let`, a name is typically bound once:

~~~text
policy Price(order: Order, taxRate: Percentage) {
    let subtotal = order.items.subtotal
    let tax = subtotal * taxRate
    let total = subtotal + tax
}
~~~

Once bound, `subtotal`, `tax`, and `total` cannot be reassigned. Immutable bindings make expressions easier to reason about and let the engine reuse results when semantics and inputs guarantee safety.

In declarative DSLs, immutable bindings are usually the right default. They prevent hidden state mutations during evaluation.

### 3.2. Mutable Bindings

A DSL may support mutable variables:

~~~text
var retryCount = 0
retryCount = retryCount + 1
~~~

However, mutable variables introduce state and execution order into the language. If the DSL primarily describes conditions or desired state, restrict mutable variables or confine them to a dedicated procedural section.

If mutable bindings are supported, specify:

- Who is permitted to reassign variables?
- How long do variables live?
- Are they shared across evaluations?
- Can they be read and written concurrently?
- Is the engine allowed to optimize or re-evaluate expressions?

### 3.3. Derived Variables

A derived variable names an expression computed from other data:

~~~text
policy Price(order: Order, taxRate: Percentage) {
    let itemCount = count(order.items)
    let subtotal = sum(order.items, item => item.price * item.quantity)
    let tax = subtotal * taxRate
    let total = subtotal + tax
    let isLargeOrder = itemCount >= 10
}
~~~

In this example, `count` and `sum` are assumed built-ins of the DSL; `taxRate` is a parameter of type `Percentage`. Variables keep subsequent expressions short and meaningful. They do not necessarily represent separately stored data; the engine can compute them on demand or cache temporary results within an evaluation.

The DSL must publish whether evaluation is eager (computed at binding time) or lazy (computed when referenced). Eager surfaces errors early; lazy can avoid computing unused expressions. Lazy evaluation must detect reference cycles and specify memoization behavior.

### 3.4. Logic Variables in Declarative DSLs

Not every DSL uses variables to mean pre-bound values. In logic programming or constraint DSLs, variables can represent unknowns that a solver must find.

Illustrative example:

~~~text
variables:
    x: Integer
    y: Integer

constraints:
    x + y = 10
    x > 0
    y > 0
~~~

Here `x` and `y` are not pre-assigned. The solver finds values satisfying the constraints. One solution may be `x = 4, y = 6`; other solutions may also be valid.

This differs from runtime variables:

~~~text
let x = 4
let y = 6
~~~

In the first case, variables are unknowns to solve for. In the second case, variables are already bound to values. The DSL must clearly distinguish the two models so users do not confuse declaring a variable with assigning it a value.

## 4. References and Property Paths

References allow expressions to use values declared or supplied by input data.

### 4.1. Simple Name References

A simple name points to a binding in the current scope:

~~~text
let total = order.total
require total >= minimumAmount
~~~

`total` references a local variable; `minimumAmount` references a parameter.

### 4.2. Property References

Property paths navigate nested components:

~~~text
order.customer.address.region
~~~

The DSL must specify:

- Each path segment resolves according to the type of the preceding object.
- Does a nonexistent property cause an error or return a missing value?
- If an intermediate segment is `null`, how is it handled?
- Are getters allowed to perform I/O or side effects?
- Is indexing such as `order.items[0]` supported?

Property paths should access data under an explicit contract. Never allow automatically invoking arbitrary methods by name, as that can expose unintended behavior.

### 4.3. Namespaced References

Namespaces distinguish identifiers originating from different modules:

~~~text
Customer.Policy.isActive(order.customer)
Inventory.Policy.isAvailable(order.items)
Shipping.Policy.isSupported(order.address.region)
~~~

If multiple modules export `isValid`, namespaces prevent ambiguity. A DSL can support aliases:

~~~text
import Inventory.Policy as Stock

require Stock.isAvailable(order.items)
~~~

Alias names must be declared within a defined scope and must not collide with parameters, variables, or other aliases.

### 4.4. Configuration References

Configuration values should have a dedicated namespace:

~~~text
config.checkout.minimumAmount
config.shipping.allowedRegions
config.payment.maxAttempts
~~~

The `config` namespace signals to readers that this is a configuration value, not a local variable or an order attribute. The DSL should define the schema and types of each configuration path.

### 4.5. Environment References

If a DSL needs to read environment variables, use an explicit function or namespace:

~~~text
env("DEPLOYMENT_REGION")
~~~

Never let unresolved names automatically fall back to environment variables or system properties. Implicit fallback makes results machine-dependent and creates hard-to-reproduce bugs.

Secrets such as tokens or passwords must go through a controlled secret provider. Never print secret values into diagnostics, logs, or binding error messages.

## 5. Scope: Visibility Boundaries of Names

Scope determines where a declaration is visible and usable. Without clear scoping rules, variable names easily collide, leak across modules, or depend on call context.

### 5.1. Block Scope

Variables declared inside a block exist only within that block:

~~~text
policy Checkout(order: Order) {
    let total = order.total

    if total > VND(1000000) {
        let reviewRequired = true
        require reviewRequired
    }

    require total > VND(0)
}
~~~

`reviewRequired` only has meaning inside the `if` block. After the block, that name can no longer be resolved. `total` is declared in the outer block, so it can be used inside nested blocks and the remainder of the policy.

Scope and lifetime are related yet distinct concepts. Scope determines where source code can reference a name. Lifetime determines how long a binding or value stays in memory. For example, a closure can capture a binding from a scope whose control flow has ended; the name is no longer visible outside, yet the value persists because the closure still uses it. DSLs without closures can choose short invocation-scoped lifetimes to simplify resource management.

### 5.2. Lexical Scope

Lexical scope is determined by the textual structure of the program. An expression looks up a name in the current block, then successively searches enclosing blocks according to defined rules.

Example:

~~~text
let threshold = VND(100000)

policy Check(order) {
    let amount = order.total

    if amount > threshold {
        require amount <= VND(1000000)
    }
}
~~~

`threshold` is declared outside the policy yet in an enclosing scope. Under lexical scope, resolution is fixed by declaration location regardless of who calls the policy.

Lexical scope makes code easier to read, statically validate, and reproduce.

### 5.3. Module Scope

Module-level declarations can be used by components belonging to that module:

~~~text
module CheckoutPolicies {
    const DEFAULT_MINIMUM = VND(100000)

    export policy BasicOrder(order: Order) {
        require order.total >= DEFAULT_MINIMUM
    }
}
~~~

`DEFAULT_MINIMUM` belongs to module scope. `BasicOrder` is exported so other modules can import it. If unexported, that name is internal per module rules.

DSLs should require explicit `export`/`import` declarations rather than automatically exposing every name.

### 5.4. Function or Policy Scope

Parameters and local variables of a function or policy exist only during the corresponding evaluation:

~~~text
function isLargeOrder(order: Order, limit: Money) {
    let total = order.total
    return total >= limit
}
~~~

`order`, `limit`, and `total` must not be shared across concurrent calls. Each invocation needs its own binding environment.

### 5.5. Lexical Scope vs. Dynamic Scope

Dynamic scope resolves names along the runtime call chain. Two calls to the same policy could see different values solely because the callers differ.

Hypothetical example:

~~~text
let region = NORTH

function outer() {
    let region = SOUTH
    return inner()
}

function inner() {
    return region
}
~~~

With lexical scope, `inner` references `region` based on where `inner` was defined. With dynamic scope, it could read `region` from the active caller. The two models yield different results.

Policy DSLs should generally use lexical scope so results depend far less on call stacks. If dynamic context like `tenant` or `request` is needed, pass it explicitly as a parameter or context object.

## 6. Shadowing and Name Collision Rules

Shadowing occurs when an inner scope declares a name matching one in an outer scope:

~~~text
let limit = VND(100000)

policy Checkout(order: Order) {
    let limit = VND(500000)
    require order.total >= limit
}
~~~

Inside the policy block, `limit` refers to the local variable with value 500,000. The outer binding is shadowed within that scope.

Shadowing can be useful yet easily causes confusion. A DSL should pick one consistent policy:

- Prohibit redeclaring existing names in nested scopes.
- Allow shadowing with a warning when a name is hidden.
- Allow intentional shadowing only with explicit syntax or annotation.

Never let shadowing happen silently without documented rules.

### 6.1. Duplicate Names in the Same Scope

Two declarations with the same name in the same scope should generally be rejected:

~~~text
let amount = order.total
let amount = order.discountedTotal
~~~

If the DSL allows redeclaration, clarify whether it creates a new binding, performs reassignment, or errors. With immutable bindings, rejecting duplicate names in the same scope catches bugs early.

### 6.2. Declaration Order

The DSL must state whether a name can be referenced before it is declared.

A simple policy permits referencing only names already declared earlier in the same block:

~~~text
policy Price(order: Order, taxRate: Percentage) {
    let subtotal = order.subtotal
    let tax = subtotal * taxRate
}
~~~

If the DSL supports forward references, the engine must build a symbol table before evaluation and detect cycles:

~~~text
let a = b + 1
let b = a + 1
~~~

These two bindings form a dependency cycle and cannot be computed with standard eager evaluation.

### 6.3. Resolution Stages

An engine can split name resolution into stages:

1. Parser builds the AST and records identifiers alongside source locations.
2. Declaration collector builds symbol tables for blocks, policies, and modules.
3. Name resolver links identifiers to concrete symbols according to scope and imports.
4. Binder receives arguments, applies defaults, and binds parameters to resolved values.
5. Type checker verifies binding types and every property path segment.
6. Evaluator creates an invocation environment and computes expressions.

Nonexistent or ambiguous names should be caught before evaluation whenever possible. Failures that depend strictly on runtime data—such as a nullable field holding `null`—are handled during evaluation per the DSL contract.

## 7. Name Resolution Rules

Name resolution is the process of turning an identifier inside an expression into a specific binding. The DSL must define lookup order so results never rely on guesswork.

A sample lexical resolution order might be:

1. Bindings in the current block.
2. Parameters and bindings of the current function or policy.
3. Enclosing scopes from nearest to farthest.
4. Public names in imported modules.
5. Published DSL built-ins.
6. Configuration or environment namespaces only when the expression uses an explicit prefix.

This is a sample design policy. A DSL may choose a different order, provided it is documented and consistent.

### 7.1. Unresolved Names

If an identifier has no binding:

~~~text
require order.total >= minimunAmount
~~~

`minimunAmount` may be a typo for `minimumAmount`. The DSL should report an unresolved identifier along with source location, similar candidate names if any, and the searched scope.

Never auto-create a new variable initialized to `null` upon encountering an unknown name. That hides typos and makes policy outcomes unpredictable.

### 7.2. Ambiguous Names

If two imported modules export the same name:

~~~text
import Customer.Policy
import LegacyCustomer.Policy

require isActive(customer)
~~~

The DSL should report `isActive` as ambiguous or require qualification:

~~~text
require Customer.Policy.isActive(customer)
~~~

Never pick a module by import order unless that is an explicitly published precedence rule.

### 7.3. Path References and Type Checking

For `order.customer.address.region`, the resolver should validate each segment:

1. `order` is bound and has type `Order`.
2. `Order` has property `customer`.
3. `customer`'s type has property `address`.
4. `address`'s type has property `region`.
5. The final type is compatible with the comparison or membership operator used.

Static checking catches misspelled properties and type mismatches before running the policy.

## 8. Evaluation Environment and Context Passing

When a policy executes, the engine needs an environment holding active bindings:

~~~text
EvaluationEnvironment
    parameters
    localBindings
    enclosingScopes
    importedModules
    builtins
    explicitConfig
~~~

The environment must not be an arbitrarily mutable bag of globals. It needs clear boundaries and lifecycle rules.

### 8.1. Each Invocation Has Its Own Environment

If two requests evaluate the same policy against two different orders, `order` bindings and derived variables must remain isolated:

~~~text
Invocation A:
    order = orderA
    minimumAmount = VND(100000)

Invocation B:
    order = orderB
    minimumAmount = VND(500000)
~~~

Local variables from A must never overwrite or leak into B. If the DSL caches results, cache keys must incorporate every input and configuration version affecting the outcome.

### 8.2. Configuration Snapshots

Suppose `config.checkout.minimumAmount` changes mid-evaluation of a policy. If one expression reads the old value and another reads the new value, outcomes can become inconsistent.

One design approach takes a configuration snapshot at the start of an invocation. The entire policy evaluates against that snapshot. To observe updated configuration, the next evaluation receives a fresh snapshot.

### 8.3. Context Should Not Be an Implicit Variable

Tenant, user, locale, timestamp, and environment can all affect outcomes. Pass them via explicit parameters or declared context objects:

~~~text
policy CanAccess(
    resource: Resource,
    principal: Principal,
    context: EvaluationContext
)
~~~

Declaring context shows readers which external inputs a policy depends on. It also makes unit tests easy to construct and avoids hidden dependencies on thread-locals or globals.

## 9. Evaluation Order, Lazy Bindings, and Circular References

The DSL must define when expressions are computed.

### 9.1. Eager Bindings

With eager bindings, expressions are computed upon declaration:

~~~text
let total = order.items.total
let tax = calculateTax(total, taxRate)
~~~

If `order.items` is missing or `calculateTax` fails, the error surfaces at binding time. This is easy to trace, though it may compute values that go unused.

### 9.2. Lazy Bindings

With lazy bindings, expressions are computed only when referenced:

~~~text
lazy let fraudScore = FraudModel.score(order)
~~~

Lazy bindings can save work when an expression sits inside an unused branch. However, if `FraudModel.score` performs I/O or varies over time, deferred and potentially repeated evaluation must be tightly controlled.

A declarative DSL should prefer lazy evaluation only for pure expressions and explicitly state whether results are memoized within the same invocation.

### 9.3. Dependency Cycles

Example:

~~~text
let a = b + 1
let b = c + 1
let c = a + 1
~~~

If variables are defined as eager expressions, cycles cannot initialize in standard sequential order. If the DSL supports logic variables or recursive definitions, it needs dedicated semantics such as fixed-point evaluation or a solver. Otherwise, the engine should detect dependency cycles and report an error listing the involved names.

## 10. Parameterizing Modules and Imports

Modules can declare configuration parameters alongside exported specifications:

~~~text
module ShippingPolicy(
    allowedRegions: Set<Region>,
    freeShippingThreshold: Money
) {
    export policy IsSupported(address: Address) {
        require address.region IN allowedRegions
    }

    export policy IsFree(order: Order) {
        require order.total >= freeShippingThreshold
    }
}
~~~

Callers instantiate or import the module with parameters:

~~~text
import ShippingPolicy(
    allowedRegions = {NORTH, CENTRAL},
    freeShippingThreshold = VND(500000)
) as Shipping
~~~

And then reference exported specifications:

~~~text
require Shipping.IsSupported(order.address)
require Shipping.IsFree(order)
~~~

Module parameters can be bound once when instantiating the module instance. Specify whether two imports of the same module with different parameters create two independent instances or share one. Never let the answer depend on internal engine caching details.

## 11. Data Types and Missing Value Design

Scope and name resolution determine what a name points to; the type system determines how that value may be used.

### 11.1. Type Checking

Example:

~~~text
let amount: Money = order.total
let region: Region = order.address.region
require amount >= VND(100000)
require region IN allowedRegions
~~~

If `allowedRegions` has type `Set<Region>`, membership is valid. If it is `Set<Money>`, the DSL should report a type error rather than waiting until runtime.

### 11.2. Null, Missing, and Unknown

A DSL should distinguish:

- `Null`: bound, yet holding an empty/null value per a nullable type.
- `Missing`: absent value or unprovided field.
- `Unknown`: value or logical outcome cannot be determined yet.

These three states may require different handling. For example, `order.customer.phone` might validly be `null`, whereas a missing `minimumAmount` parameter is a binding error.

For DSLs used in policies or access control, explicitly specify how `unknown` is handled. A safe choice prevents `unknown` from automatically satisfying an allow condition.

### 11.3. Coercion and Type Conversion

Implicitly converting the string `"100000"` to a number can be convenient yet causes ambiguity across units, locales, or formats. A DSL should:

- Prefer explicit types.
- Support coercion only under explicit rules.
- Reject lossy conversions.
- Provide named conversion functions with error checking.

For example, `VND("100000")` states intent more clearly than silently coercing an arbitrary string into `Money`.

## 12. Reference Syntax and Security

A DSL may allow users to write expressions from configuration or external sources. In that case, references and name resolution form a security boundary.

### 12.1. Never Evaluate Arbitrary Code

If a configuration contains:

~~~text
order.total >= config.checkout.minimumAmount
~~~

the engine should parse the expression under a supported grammar, inspect the AST, and permit only published operations, functions, and properties.

Never use `eval` or execute arbitrary Java code from configuration strings. Doing so can expose the filesystem, network, reflection, or data outside the policy's scope.

### 12.2. Allowlist Functions and Properties

A DSL should maintain a list of allowed functions:

~~~text
Money.min(a, b)
Date.isBefore(a, b)
String.startsWith(value, prefix)
~~~

Functions should have explicit type signatures, cost bounds, and purity contracts. Avoid allowing arbitrary method invocations on input objects.

### 12.3. Evaluation Resource Limits

A user-supplied policy can contain overly deep or computationally expensive expressions. The engine should enforce limits on:

- AST depth.
- Number of nodes or evaluation steps.
- Collection sizes.
- Execution time.
- Function invocation counts.
- Recursion or loops, if supported by the DSL.

These limits prevent syntactically valid expressions from exhausting service resources.

## 13. Diagnosing Binding and Reference Errors

Error messages should pinpoint the source and scope:

| Error | Example | Helpful diagnostic |
|---|---|---|
| Missing parameter | `order` omitted | Missing parameter name and call site |
| Type mismatch | Passing `String` to `Money` | Expected type and received type |
| Undeclared name | `minimunAmount` | Identifier, location, and close match suggestions |
| Ambiguous name | Two modules export `isActive` | List of conflicting sources |
| Nonexistent property | `order.customer.regoin` | Path and type at the failing segment |
| Circular reference | `a -> b -> c -> a` | Binding cycle chain |
| Missing value | Absent `config.checkout.minimumAmount` | Configuration path and config source |

Errors should be detected as early as possible: parse time for syntax, validation or compile time for names and types, binding time for parameters and configuration, and runtime for data errors only discoverable during evaluation.

## 14. Testing Parameters, Variables, and Scope

DSL tests must verify not just final values, but also how names resolve.

### 14.1. Parameter Binding Tests

- Missing required parameters.
- Optional parameters applying proper defaults.
- Caller-supplied values overriding defaults per the contract.
- Duplicate or nonexistent parameters rejected.
- Types and value domains validated.
- Named and positional calls producing equivalent results for identical bindings.

### 14.2. Scope Tests

- Block-scoped variables invisible outside the block.
- Parent-scope variables accessible from inner blocks per lexical rules.
- Shadowing works or fails per policy.
- Import aliases do not collide.
- Concurrent invocations do not share local bindings.
- Configuration changes do not cause an active invocation to observe an inconsistent snapshot.

### 14.3. Reference Tests

- Simple names resolve accurately.
- Valid property paths pass type checks.
- Nonexistent names produce clear diagnostics.
- Ambiguous names are not picked randomly.
- Configuration references have schemas and types.
- Dependency cycles are detected.

### 14.4. Property-Based Testing

For a policy like `amount >= minimumAmount`, generate diverse value pairs to check properties:

~~~text
For all amount and minimumAmount:
    if amount >= minimumAmount
    then policy must accept the amount condition
~~~

Property-based testing helps when there are many types, value ranges, or parameter combinations that manual unit tests struggle to cover completely.

## 15. Process for Designing a DSL with Clear Bindings

A practical process:

1. List the data inputs a policy requires.
2. Declare required parameters, optional parameters, and defaults.
3. Choose primitive and domain types for parameters.
4. Decide on immutable bindings, mutable bindings, or solver logic variables.
5. Define syntax for simple name references and property paths.
6. Choose lexical scope and shadowing rules.
7. Define module exports, imports, and namespaces.
8. Specify name resolution order, missing-name errors, and ambiguity errors.
9. Define `null`, `missing`, `unknown`, and coercion rules.
10. Choose eager/lazy evaluation and cycle detection.
11. Create isolated environments per invocation and snapshot configuration.
12. Restrict permitted functions, properties, and evaluation resources.
13. Test bindings, scope, types, and diagnostics.
14. Version interfaces and behavior-changing default updates.

## 16. Common Design Mistakes

**Substituting implicit values for missing parameters.** Policies run on data the caller never intended, making failures hard to trace.

**Blurring parameters and local variables.** Readers cannot tell whether a value comes from the caller or was computed inside the policy.

**Confusing runtime variables with logic variables.** Users expect a solver to find values when the DSL actually requires pre-bound values.

**Undocumented dynamic scoping.** Outcomes depend on the caller and are hard to reproduce.

**Unrestricted shadowing.** Local names silently hide parameters or configuration without readers noticing.

**Falling back unresolved names to environment variables.** Typos turn into unintended environment dependencies.

**Allowing arbitrary getters in property paths.** Policy evaluation can accidentally trigger I/O or side effects.

**Sharing mutable variables across invocations.** Concurrent requests corrupt each other's bindings.

**Failing to detect circular references.** Lazy bindings or forward references can recurse infinitely.

**Evaluating configuration strings as executable code.** The DSL silently grants permissions beyond allowed expressions.

## 17. A Declarative Programming Perspective

Parameters describe the data a specification requires. Variables name values or quantities during evaluation. References link expressions to declared bindings. Scope defines visibility boundaries and name-lookup order.

When a DSL publishes these rules clearly, users can write policies independently of call sites, while the engine can parse, build an AST, type-check, construct isolated environments, and evaluate expressions under stable semantics.

Lexical scope, immutable bindings, typed parameters, explicit namespaces, and explicitly passed contexts make policies easier to test and reproduce. If a DSL supports mutable variables, dynamic scoping, lazy references, or logic variables, each mechanism needs its own explicit contract for lifecycle, evaluation order, and error handling.

## 18. Conclusion

Designing parameters, variables, references, and scope establishes the foundation for clear DSL semantics. Parameters form the input interface; variables create bindings during evaluation; references point to bindings or properties; and scope determines which names are visible and how they resolve.

A predictable DSL typically uses typed and constrained parameters, immutable bindings, lexical scoping, explicit namespaces, and isolated per-invocation environments. The engine must catch undeclared names, ambiguous names, type mismatches, and circular references while controlling configuration access, allowed functions, and evaluation resources. When these rules are set from the start, a DSL can reuse policies across modules while keeping results consistent, testable, and safe.
