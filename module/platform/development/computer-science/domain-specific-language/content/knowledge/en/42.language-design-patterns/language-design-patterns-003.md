# Compositional Design

A Domain-Specific Language (DSL) often begins with a few small constructs such as literals, expressions, functions, rules, queries, or actions. When these constructs are combined according to consistent rules, users can describe a large process or policy while keeping programs readable, reusable, and testable. **Compositional design** is a way of building a DSL so that small components can combine into larger ones, and the meaning of the entire program can be understood from the meanings and relationships of its constituent parts.

A DSL with good composability does not force users to rewrite the same logic in multiple places. An expression can be placed inside a function; a function can be used in a rule; rules can be grouped into a policy; a policy can be invoked in a workflow. Each layer has a clear contract regarding inputs, outputs, data types, scope, and side effects.

Composition is not simply allowing arbitrary syntactic nesting. If components have ambiguous semantics, implicit order dependencies, or mutate global state, combining them can produce unpredictable behavior. The design must specify data passing, expression evaluation, error handling, scope management, permission control, and execution order.

This lesson covers composition principles, layered language structure, expression and function composition, modules and namespaces, rules and policies, queries and pipelines, workflows and sub-workflows, grammar and AST, type system, scope, error propagation, side effects, optimization, extensibility, and examples of compositional DSL design.

## 1. What Is Composition?

Composition is the process of creating a larger structure by combining smaller structures according to well-defined rules.

For example, two expressions can be combined with the addition operator:

~~~text
subtotal + tax
~~~

A larger expression can be placed inside a function:

~~~text
function totalPrice(subtotal: Decimal, tax: Decimal): Decimal {
  return subtotal + tax
}
~~~

A function can be used in a rule:

~~~text
rule isHighValueOrder(order) {
  totalPrice(order.subtotal, order.tax) >= 10000000
}
~~~

A rule can be used in a workflow:

~~~text
if isHighValueOrder(order) {
  requestManagerApproval(order)
}
~~~

Each construct is built from smaller constructs. If each construct's contract is clear, readers can understand the entire program by tracing its parts.

### 1.1. Composition vs. Reuse

Reuse means using an existing component again. Composition means combining multiple components to produce new behavior. The two concepts are related but not identical.

A function can be reused many times. Combining `validateCustomer`, `calculatePrice`, and `reserveInventory` into a workflow is composition.

### 1.2. Composition vs. Inheritance

Inheritance establishes an inheritance relationship between types or classes. Composition combines components through interfaces or contracts. In DSLs, composition usually models business logic more flexibly than creating a deep type inheritance hierarchy.

### 1.3. Composition vs. Configuration

Configuration selects or wires available components. Composition can happen at the syntax, AST, runtime, or deployment level. For example, pipeline configuration wires declared tasks into an execution graph.

### 1.4. Locality of Meaning

An important principle is that a component's meaning should be understood from its contract and its passed inputs. If a function changes its result based on undeclared global variables, composition becomes hard to analyze and test.

### 1.5. Closure

A set of constructs satisfies closure if the result of combining them can still be used as an input to the same kind of construct. For example, if every arithmetic expression returns an expression with a defined type, they can be nested inside larger expressions.

## 2. Why Does a DSL Need Compositional Design?

DSLs often serve domains with many interconnected rules and processes. Without composition, programs easily turn into disconnected declarations or large scripts that are hard to maintain.

### 2.1. Reducing Logic Duplication

A predicate such as `isEligibleCustomer` can be used across multiple rules. If logic is duplicated, copies can gradually diverge as policies change.

### 2.2. Improving Readability

A workflow can be described at a business level:

~~~text
validateOrder(order)
reserveStock(order)
collectPayment(order)
arrangeDelivery(order)
~~~

Readers do not need to inspect every detail of each function immediately.

### 2.3. Improving Testability

Each small component can be tested independently. Then composition is tested to verify that components coordinate properly.

### 2.4. Creating Domain Abstractions

A DSL can provide abstractions such as pricing policies, approval flows, or data mappings. Users combine these abstractions without manipulating infrastructure details directly.

### 2.5. Supporting Extensibility

When adding a new rule or action, the system can compose it into existing modules or workflows if contracts are compatible.

### 2.6. Enabling Static Analysis

When components have clear types and dependencies, the compiler can detect type mismatches, dependency cycles, missing capabilities, and invalid configurations before execution.

## 3. Principles of Compositional Design

### 3.1. Small, Single-Responsibility Components

Each component should have a clear purpose. A tax calculation function should not simultaneously send emails, write to the database, and change order status.

### 3.2. Clear Contracts

A component should describe:
- Name and version.
- Input types.
- Output type.
- Preconditions.
- Postconditions.
- Side effects.
- Required capabilities.
- Error behavior.
- Resource constraints.

### 3.3. Composing Through Interfaces

Components should interact through public types or interfaces rather than depending on internal implementations.

### 3.4. Explicit Data Flow

Data should be passed via parameters, context, or named outputs. Avoid relying on global variables or ambient state with unclear origins.

### 3.5. Stable Semantics

The same construct with the same inputs and context must behave deterministically per contract. If declaration order or load order affects results, declare this explicitly.

### 3.6. Composition Does Not Hide Errors

If a component fails, the parent must receive a clear error result or diagnostic. Never convert errors into arbitrary default values.

### 3.7. Bounded Side Effects

Pure expressions should be preferred for computation. Side effects should be declared through actions or capabilities so the runtime can enforce permissions, retries, and auditing.

### 3.8. Observability

Each component can have an identity, trace span, or diagnostic location to trace errors from a composition back to the originating component.

## 4. Composition Layers in a DSL

A DSL can be organized into multiple abstraction layers.

~~~text
Literal and Variable
        |
        v
Expression and Operator
        |
        v
Function and Predicate
        |
        v
Rule and Policy
        |
        v
Query and Pipeline
        |
        v
Workflow and Module
        |
        v
Application Configuration
~~~

This is an illustrative model. A concrete DSL may have fewer or more layers.

### 4.1. Expression Layer

Expressions produce values. Expressions can be combined using operators, function calls, and conditionals.

### 4.2. Function Layer

Functions encapsulate a calculation or behavior with a contract. Functions can call other functions if dependencies are valid.

### 4.3. Rule Layer

Rules name a condition or decision. Rules can use predicates and functions.

### 4.4. Policy Layer

Policies combine multiple rules to reach a higher-level decision. Precedence, deny/allow, and default behavior semantics are required.

### 4.5. Query Layer

Queries combine sources, filters, joins, grouping, projections, and ordering into a data pipeline.

### 4.6. Workflow Layer

Workflows combine steps, events, states, guards, and actions into long-running processes.

### 4.7. Module Layer

Modules group related components, manage namespaces, and expose public interfaces.

## 5. Expression Composition

Expression composition is how larger expressions are constructed from literals, variables, operators, function calls, and other expressions.

### 5.1. Arithmetic Composition

~~~text
let subtotal = unitPrice * quantity
let tax = subtotal * taxRate
let total = subtotal + tax
~~~

Each expression has its own type and result. The compiler can check multiplication, addition, and conversions.

### 5.2. Boolean Composition

~~~text
let isEligible =
  customer.active
  and customer.tier in [SILVER, GOLD]
  and order.total >= minimumOrder
~~~

Small predicates can be named:

~~~text
predicate isActive(customer) {
  customer.active
}

predicate hasEligibleTier(customer) {
  customer.tier in [SILVER, GOLD]
}

predicate meetsMinimum(order) {
  order.total >= minimumOrder
}

predicate isEligible(customer, order) {
  isActive(customer)
    and hasEligibleTier(customer)
    and meetsMinimum(order)
}
~~~

### 5.3. Conditional Composition

A conditional expression can return a value and be nested inside another expression:

~~~text
let shippingFee =
  if order.total >= freeShippingThreshold
  then 0
  else baseFee + distanceFee
~~~

Both branches must have compatible types so the expression has a single definite output type.

### 5.4. Function Composition

Functions can be composed such that the output of the preceding function is the input of the next:

~~~text
function normalizeEmail(value: String): String {
  lower(trim(value))
}

function validateEmail(value: String): Boolean {
  matchesEmailPattern(value)
}

let valid = validateEmail(normalizeEmail(input.email))
~~~

### 5.5. Pipeline Operator

A DSL can support pipeline syntax to make ordering clear:

~~~text
input.email
  |> trim
  |> lower
  |> validateEmail
~~~

Value passing, handling multiple parameters, and error propagation must be clearly defined.

### 5.6. Associativity and Evaluation Order

For arithmetic addition, grouping can be defined by associativity. For functions with side effects, changing call order can alter results. The DSL must distinguish pure expressions from side-effecting actions.

## 6. Function Composition and Higher-Order Functions

Functions are a key abstraction for composition.

### 6.1. Function Contract

~~~text
function calculateTax(
  amount: Decimal,
  rate: Decimal
): Decimal {
  return amount * rate
}
~~~

The contract specifies inputs, output, and logic. If the function is pure, it neither reads nor modifies external state.

### 6.2. Higher-Order Functions

A higher-order function accepts another function as input or returns a function:

~~~text
function applyToItems(
  items: List<Item>,
  transform: Item -> Decimal
): List<Decimal> {
  return items.map(transform)
}
~~~

The illustrative syntax allows function types. A DSL does not need to support higher-order functions if the domain does not require them.

### 6.3. Map, Filter, and Reduce

Collection operations are common composition operations:

~~~text
let activePrices =
  items
    .filter(item => item.active)
    .map(item => item.price)

let total =
  activePrices.reduce(0, (sum, price) => sum + price)
~~~

Each stage receives a collection from the previous stage. The type checker can infer element types across steps.

### 6.4. Function Decorators or Wrappers

Functions can be wrapped to add behavior such as logging, retries, or caching:

~~~text
let reliableLookup = withRetry(customerLookup)
let cachedLookup = withCache(reliableLookup)
~~~

Wrappers must preserve the contract and clearly define behavior on function failure or cancellation.

### 6.5. Partial Application

A multi-parameter function can have some arguments fixed:

~~~text
let calculateVat10 = calculateTax(rate = 0.10)
~~~

Partial application is useful when a policy is reused with a fixed configuration. The DSL needs to specify how named arguments and defaults are resolved.

### 6.6. Limits of Function Composition

Not all functions can be composed arbitrarily. Asynchronous functions, functions returning errors, and functions with side effects require dedicated contracts.

## 7. Composition with Data Types

A type system helps determine which components can compose safely.

### 7.1. Type Compatibility

If function A returns `Decimal` and function B accepts `Decimal`, A's output can be passed to B.

~~~text
function subtotal(order: Order): Decimal
function calculateTax(amount: Decimal): Decimal

let tax = calculateTax(subtotal(order))
~~~

If A returns `String` while B expects `Decimal`, the compiler must report an error or require an explicit conversion.

### 7.2. Generic Types

Generics allow creating components usable across multiple types:

~~~text
function first<T>(items: List<T>): T? {
  if items.isEmpty() {
    return null
  }

  return items[0]
}
~~~

Generics enable composition without creating separate functions for every record type.

### 7.3. Union and Result Types

A function can return success or failure:

~~~text
type Result<T, E> =
  Success(T)
  | Failure(E)
~~~

The next function can map success or propagate failure. This representation makes errors explicit in composition.

### 7.4. Optional Types

If function A returns `T?`, a function B expecting `T` must handle the `null` case. The DSL can provide `map`, `flatMap`, or null-safe operators.

### 7.5. Structural vs. Nominal Typing

Structural typing lets types compose based on fields and shape. Nominal typing requires compatible type identities or declarations. This choice affects reusability and domain boundaries.

### 7.6. Refinement Types

Types with constraints such as `PositiveDecimal` or `EmailAddress` inform the compiler and validators of the valid value domain. Components can require refined types instead of repeating checks.

### 7.7. Type Inference

Type inference reduces annotations, though it must be bounded so diagnostics remain understandable and compile times predictable. In deep compositions, error messages should pinpoint where two contracts are incompatible.

## 8. Module and Namespace Composition

Modules group related components and expose a public interface to the rest of the program.

### 8.1. Module Boundaries

A module can contain:
- Types.
- Functions.
- Predicates.
- Rules.
- Queries.
- Policies.
- Workflows.
- Constants.
- Imports.

For example:

~~~text
module Pricing {
  export type PriceResult
  export function calculatePrice
  export predicate isEligibleForDiscount
}
~~~

### 8.2. Import and Export

Other modules can import public symbols:

~~~text
module Checkout {
  import Pricing.calculatePrice
  import Inventory.reserve
}
~~~

Only exported symbols form the public contract. Implementation details can remain private.

### 8.3. Namespaces

Namespaces avoid name collisions:

~~~text
Pricing.calculate
Tax.calculate
Shipping.calculate
~~~

Qualified names clarify an operation's domain.

### 8.4. Dependency Graph

Module dependencies form a graph. The compiler must detect cycles or define semantics for dependency cycles if permitted. Uncontrolled cycles complicate incremental compilation and initialization order.

### 8.5. Versioned Modules

Modules can carry versions and dependency constraints. A project needs to know which version it uses and what migrations are required when upgrading.

### 8.6. Public API Stability

Changes to private implementations should not force consumers to edit code. Changes to public types or function contracts require a compatibility policy.

### 8.7. Module Composition and Packages

Multiple modules can be bundled into a package. The package manifest records dependencies, versions, exports, capabilities, and target runtime.

## 9. Rule and Policy Composition

Rules express conditions or decisions. Policies combine multiple rules to produce higher-level outcomes.

### 9.1. Predicate Composition

~~~text
predicate isLargeOrder(order) {
  order.total >= 5000000
}

predicate isPriorityCustomer(customer) {
  customer.tier == GOLD
}

predicate needsManualReview(order, customer) {
  isLargeOrder(order)
    and not isPriorityCustomer(customer)
}
~~~

### 9.2. Rule Sets

A rule set can group rules by objective:

~~~text
ruleSet orderValidation {
  rule hasItems
  rule hasValidAddress
  rule supportedCurrency
  rule totalWithinLimit
}
~~~

### 9.3. Policy Composition

~~~text
policy approveOrder(order, actor) {
  require orderValidation(order)

  allow if actor.hasRole("MANAGER")
    and order.total <= actor.approvalLimit

  deny otherwise
}
~~~

### 9.4. Precedence

If multiple rules match simultaneously, a policy needs rules such as:
- First match.
- Highest priority.
- Explicit deny overrides allow.
- Collect all decisions.
- Reject ambiguity.

File load order or iteration order should never determine permissions.

### 9.5. Explainability

The policy engine should return the decision along with the reasons or matched rule IDs. This aids debugging and auditing.

### 9.6. Policy Versioning

A policy used for approvals or data access should be versioned. Audit records must identify which version produced a decision.

## 10. Query Composition

A query DSL often has operators that can be chained into data-processing pipelines.

### 10.1. Source, Filter, and Projection

~~~text
from Order
where status == PAID
select {
  id,
  customerId,
  total
}
~~~

The source specifies the dataset, the filter narrows it, and the projection selects the output shape.

### 10.2. Join Composition

~~~text
from Order as order
join Customer as customer
  on customer.id == order.customerId
where customer.active
select {
  order.id,
  customer.name,
  order.total
}
~~~

### 10.3. Grouping and Aggregation

~~~text
from Order
where status == PAID
group by customerId
select {
  customerId: group.key,
  orderCount: group.count(),
  revenue: group.sum(order.total)
}
~~~

### 10.4. Queries as Values

If a query plan is typed, a query can be passed into functions or composed with other queries. The DSL must specify whether query execution is eager or lazy.

### 10.5. Pipeline Composition

~~~text
let report =
  paidOrders
    .filter(order => order.createdAt >= periodStart)
    .groupBy(order => order.storeId)
    .map(group => summarize(group))
    .sortBy(result => result.revenue, DESC)
~~~

### 10.6. Pushdown Optimization

A query pipeline can have filters or projections pushed down to the database by an optimizer. Perform rewrites only when null semantics, ordering, and error behavior are preserved.

### 10.7. Resource Contracts

Query components need limits on row count, execution time, memory, and data scope. Composing multiple queries can cost more than each individual query.

## 11. Workflow and Pipeline Composition

Workflows combine steps into a process. Each step has inputs/outputs and may have dependencies, retries, or events.

### 11.1. Step Composition

~~~text
workflow processOrder(order) {
  step validate {
    run validateOrder(order)
  }

  step reserve {
    after validate
    run reserveInventory(order)
  }

  step payment {
    after reserve
    run collectPayment(order)
  }

  step shipping {
    after payment
    run arrangeShipping(order)
  }
}
~~~

### 11.2. Sequence Composition

Sequencing ensures a subsequent step starts only after the previous step meets its completion condition.

### 11.3. Parallel Composition

Independent steps can run in parallel:

~~~text
parallel {
  run calculateTax(order)
  run checkFraud(order)
  run prepareInvoice(order)
}
~~~

Join conditions, failure propagation, and cancellation must be defined.

### 11.4. Conditional Composition

~~~text
if order.requiresApproval {
  run approvalWorkflow(order)
} else {
  run autoApprove(order)
}
~~~

### 11.5. Sub-Workflows

A large workflow can invoke sub-workflows:

~~~text
call paymentWorkflow(order)
call fulfillmentWorkflow(order)
~~~

The parent must specify how completion, failure, cancellation, and outputs are received from children.

### 11.6. Compensation

If one step creates side effects and a later step fails, the workflow can run corresponding compensation. Compensation is a distinct business action and can itself fail.

### 11.7. Composition and Transaction Boundaries

Do not assume an entire workflow sits inside a single database transaction. Each step may commit separately and requires idempotency, retries, timeouts, and recovery.

## 12. Grammar and AST Composition

Compositional design needs support at both the grammar and internal structure levels.

### 12.1. Layered Grammar

A grammar can define expressions from smaller productions:

~~~text
Expression
  ::= Literal
   | Identifier
   | UnaryExpression
   | BinaryExpression
   | FunctionCall
   | ConditionalExpression
   | ParenthesizedExpression
~~~

Each production references other productions, forming a nested structure.

### 12.2. Precedence and Associativity

The grammar must specify operator precedence and associativity. Otherwise, expressions like `a + b * c` may be interpreted differently across parsers or runtimes.

### 12.3. AST Node Contract

Each AST node can hold:
- Node kind.
- Source range.
- Child nodes.
- Static type after analysis.
- Symbol bindings.
- Metadata.
- Attached diagnostics.

### 12.4. Reusable Node Interfaces

The compiler can define a common interface for expressions:

~~~text
interface Expression {
  sourceRange: SourceRange
  inferredType: Type?
}
~~~

Literal, call, and binary expression nodes all conform to this contract. Visitors or pattern matching can handle each kind.

### 12.5. AST Transformations

An optimizer can replace a subtree with an equivalent subtree. Transformations must preserve source mappings, type correctness, and semantics.

### 12.6. IR Composition

Intermediate representation can consist of instructions, blocks, functions, and modules. These layers compose into the target program.

### 12.7. Error Recovery

If a child node fails to parse, the parent node needs a representation for missing or invalid children so the parser can continue and emit diagnostics. Never fabricate invalid ASTs without marking them.

## 13. Scope, Name Resolution, and Dependencies

Composition must determine which names are visible where.

### 13.1. Lexical Scope

Variables declared inside a block exist only within their defined scope. This prevents local names from accidentally affecting other components.

### 13.2. Parameter Scope

Functions receive data through parameters. Do not rely on caller variables unless the DSL has explicitly specified closure semantics.

### 13.3. Module Scope

Public symbols are imported via namespaces. Private symbols can only be used within their defining module.

### 13.4. Shadowing

If an inner scope declares a name matching an outer scope, the DSL must specify whether shadowing is allowed and how it resolves. Diagnostics can warn about confusing shadowing.

### 13.5. Dependency Cycles

If function A calls B and B calls A, the DSL must either support bounded recursion or reject cycles. Module cycles also require a dedicated policy.

### 13.6. Initialization Order

If modules have constants or initialized state, dependency order must be deterministic. Prefer pure declarations and deterministic initialization to avoid side effects during loading.

## 14. Error Composition and Results

A component can succeed or fail. Composition needs rules for error propagation and handling.

### 14.1. Fail Fast

Fail fast stops immediately when a component errors. Suitable when subsequent steps cannot run unless the preceding step succeeds.

### 14.2. Accumulating Validation

Validation can collect multiple independent errors instead of stopping at the first error:

~~~text
let result = validateAll([
  validateName(customer),
  validateEmail(customer),
  validateAddress(customer)
])
~~~

### 14.3. Result Types

~~~text
Result<Price, PricingError>
~~~

Function composition can map success or propagate failure. Avoid silently ignoring errors.

### 14.4. Error Context

As errors pass through layers, attach context such as function name, rule ID, workflow step, and source location. Do not replace the root cause with a generic message.

### 14.5. Recovery Boundaries

A workflow can handle errors at a specific step using retries or compensation. Unhandled errors must propagate to the parent or execution supervisor.

### 14.6. Diagnostic Aggregation

Multiple diagnostics can be grouped by severity and source range while preserving original codes and locations for investigation.

## 15. Pure Composition vs. Side Effects

One of the most important decisions is separating pure computation from actions that mutate the system.

### 15.1. Pure Functions

Pure functions neither read nor mutate external state and always return the same output for the same input. They are easy to cache, test, and compose.

### 15.2. Side-Effecting Actions

Actions may:
- Write to a database.
- Send messages.
- Call a payment provider.
- Create files.
- Change workflow state.

Actions require permissions, timeouts, retries, idempotency, and auditing.

### 15.3. Effect Declarations

A DSL can declare function effects:

~~~text
function calculateTotal(order): Decimal
  effects: none

action reserveStock(order): Reservation
  effects: inventory.write
~~~

The compiler or runtime can verify whether the call site holds sufficient capabilities.

### 15.4. Effect Composition

If function A calls action B, A's effect signature must include the necessary effect or declare the corresponding dependency. Do not hide side effects inside seemingly pure functions.

### 15.5. Ordering

Two side-effecting actions cannot necessarily be reordered. Composition must express dependencies and execution order.

### 15.6. Idempotency

When a workflow retries, actions may re-execute. Side effects should carry idempotency keys or deduplication semantics.

### 15.7. Transactions

Composing multiple actions is not automatically atomic. Commit boundaries, compensation, and recovery must be defined.

## 16. Composition and Determinism

Determinism helps users predict outcomes when combining components.

### 16.1. Deterministic Evaluation

Identical inputs, context, and versions must yield identical results if the DSL promises deterministic semantics.

### 16.2. Avoid Implicit Iteration Order

If a collection has no ordering contract, do not rely on element order when producing outputs or making business decisions.

### 16.3. Clock and Randomness

Time and randomness should be passed through execution context or explicit capabilities if reproducibility is required.

### 16.4. External Data

Functions calling APIs may receive varying responses. Record dependency results or snapshots when replay is required.

### 16.5. Parallel Composition

Parallel branches must be independent or have clear synchronization. Race conditions can cause outputs to vary across runs.

### 16.6. Version Pinning

Composition depends on module versions and policy versions. Artifacts should record dependency versions so results remain reproducible.

## 17. Composition in Syntax Design

Syntax should help users see how constructs compose without introducing excessive special cases.

### 17.1. Consistent Nesting

If blocks are used for functions, rules, and workflows, block syntax should be consistent. However, each block's semantics must remain distinct.

### 17.2. Named Composition

Business-meaningful names hide implementation details:

~~~text
let eligible = customerEligibility(order, customer)
~~~

This is better than repeating a long expression in multiple places.

### 17.3. Fluent Syntax

Fluent syntax chains operations sequentially:

~~~text
orders
  .filter(isPaid)
  .filter(isWithinPeriod)
  .groupBy(storeId)
  .map(summarize)
~~~

Ensure each operation returns a type suitable for the next operation.

### 17.4. Declarative Composition

Declarative syntax describes desired outcomes and relationships:

~~~text
report MonthlyRevenue {
  source: paidOrders
  groupBy: storeId
  aggregate: sum(total)
}
~~~

The runtime or compiler decides how to execute it.

### 17.5. Embedded Composition

A DSL can embed expressions inside a host language or vice versa. Parser boundaries, type conversions, errors, and security must be clearly defined.

### 17.6. Do Not Overuse Special Syntax

If every feature has its own nesting style, learners must memorize too many rules. Prefer a few consistent composition mechanisms.

## 18. Composition and Compiler Optimization

The compiler can leverage compositional structure to analyze and optimize programs.

### 18.1. Constant Folding

Pure expressions with constant inputs can be evaluated ahead of time:

~~~text
let taxRate = 0.1 + 0.05
~~~

The compiler can replace this with a constant if numeric semantics permit.

### 18.2. Common Subexpression Elimination

If the same pure expression is evaluated multiple times in the same context, the compiler can compute it once and reuse the result.

### 18.3. Inlining

Small functions can be inlined to reduce call overhead. However, inlining increases code size and can affect debugging or compilation times.

### 18.4. Dead Code Elimination

Components that affect neither outputs nor side effects can be removed if semantics allow. Do not remove expressions with observable effects or exception behavior.

### 18.5. Query Pushdown

Query compositions can be transformed into an execution plan run at the database. The optimizer must preserve null, ordering, collation, and limit semantics.

### 18.6. Parallelization

Independent subtrees can be evaluated in parallel. Analyze dependencies, side effects, and resource budgets before executing concurrently.

### 18.7. Incremental Recomputation

If one input changes, only recompute dependent nodes. An accurate dependency graph avoids recomputing the entire composition.

## 19. Designing APIs to Support Composition

DSLs often require host APIs or extension functions. API contracts determine how safely components compose.

### 19.1. Small Interfaces

APIs should have clear responsibilities, input/output types, and error contracts. Avoid exposing a monolithic general-purpose service container.

### 19.2. Composable Results

APIs can return `Result`, `Optional`, or typed values so subsequent components process them by contract.

### 19.3. Async Contracts

Asynchronous functions should explicitly indicate `Future`, `Task`, or `Async` results. The DSL must specify awaiting, cancellation, and timeouts.

### 19.4. Resource Ownership

If an API returns a stream, file handle, or cursor, define who closes the resource and what its lifetime is.

### 19.5. Capabilities

APIs with side effects require capabilities granted to the execution. Composition must not elevate privileges when invoking child components.

### 19.6. Versioning

Extension APIs are versioned. Modules must declare compatible versions to avoid compiling cleanly only to miss methods at runtime.

## 20. Complete Example: Composition for an Order Placement Process

Suppose a system needs to validate an order, calculate price, reserve inventory, collect payment, and arrange delivery.

### 20.1. Domain Types

~~~text
record Order {
  id: OrderId
  customerId: CustomerId
  items: List<OrderItem>
  address: Address
}

record OrderItem {
  sku: String
  quantity: Integer
  unitPrice: Decimal
}

record PriceResult {
  subtotal: Decimal
  discount: Decimal
  tax: Decimal
  total: Decimal
}
~~~

### 20.2. Pure Functions

~~~text
function calculateSubtotal(order: Order): Decimal {
  return order.items.sum(item => item.quantity * item.unitPrice)
}

function calculateDiscount(order: Order): Decimal {
  let subtotal = calculateSubtotal(order)
  return discountPolicy(order.customerId, subtotal)
}

function calculateTax(amount: Decimal): Decimal {
  return amount * taxRate
}

function calculatePrice(order: Order): PriceResult {
  let subtotal = calculateSubtotal(order)
  let discount = calculateDiscount(order)
  let taxable = subtotal - discount
  let tax = calculateTax(taxable)

  return PriceResult {
    subtotal: subtotal,
    discount: discount,
    tax: tax,
    total: taxable + tax
  }
}
~~~

### 20.3. Validation Composition

~~~text
function validateOrder(order): ValidationResult {
  return validateAll([
    validateItems(order.items),
    validateAddress(order.address),
    validateCustomer(order.customerId)
  ])
}
~~~

### 20.4. Action Components

~~~text
action reserveInventory(order): Reservation
action collectPayment(order, price): PaymentReceipt
action arrangeShipment(order, reservation): Shipment
~~~

Actions are exposed through scoped, idempotent capabilities.

### 20.5. Workflow Composition

~~~text
workflow placeOrder(order) {
  let validation = validateOrder(order)

  if not validation.valid {
    return Rejected(validation.issues)
  }

  let price = calculatePrice(order)
  let reservation = reserveInventory(order)
  let payment = collectPayment(order, price)
  let shipment = arrangeShipment(order, reservation)

  return Confirmed(order.id, payment, shipment)
}
~~~

This is synchronous pseudocode illustrating composition. A real runtime may use an asynchronous state machine and persist checkpoints between actions.

### 20.6. Failure Behavior

- Validation fails: do not invoke actions.
- Inventory unavailable: return a business rejection or retry according to policy.
- Payment timeout: use an idempotency key and reconcile with the provider.
- Shipment fails after payment: run compensation or route to manual handling.
- Duplicate request: use the order request ID to avoid creating duplicate orders.

### 20.7. Separating Composition from Implementation

`calculatePrice` can change internally while the workflow still uses the same `PriceResult` contract. The inventory provider can swap implementations while `reserveInventory` keeps a stable contract.

### 20.8. Testing Composition

Test each function, each action adapter, and the end-to-end workflow. Verify action ordering, that actions are not called when validation fails, and behavior when dependencies error.

## 21. Example: Composition for Access Policies

A large policy can be constructed from small predicates.

### 21.1. Basic Predicates

~~~text
predicate isActive(user) {
  user.status == ACTIVE
}

predicate sameTenant(user, resource) {
  user.tenantId == resource.tenantId
}

predicate hasRole(user, role) {
  role in user.roles
}
~~~

### 21.2. Rules

~~~text
predicate canReadCustomer(user, customer) {
  isActive(user)
    and sameTenant(user, customer)
    and (
      hasRole(user, "CUSTOMER_SUPPORT")
      or hasRole(user, "ACCOUNT_MANAGER")
    )
}
~~~

### 21.3. Policy

~~~text
policy customerAccess(user, customer, action) {
  deny if not isActive(user)
  deny if not sameTenant(user, customer)

  allow if action == READ
    and canReadCustomer(user, customer)

  default deny
}
~~~

### 21.4. Explaining Decisions

A decision result can include:
- Allow or deny.
- Policy ID and version.
- Matched rule ID.
- Reason code.
- Correlation ID.

### 21.5. Testing Composition

Test predicates individually, then test the policy when multiple predicates combine. Ensure default deny still holds when new roles or rules are added.

## 22. Common Compositional Design Mistakes

**Oversized components.** Functions that simultaneously compute, persist data, and send notifications are hard to test and reuse. Separate pure calculations from actions.

**Unclear contracts.** Components that read implicit context or return untyped outputs force consumers to guess. Declare inputs/outputs and error behavior.

**Global state.** Component results depending on global variables modified by other executions. Pass context explicitly and isolate state.

**Overly deep composition.** Too many wrapper layers and function calls obscure traces and diagnostics. Keep only needed abstractions and provide source mappings.

**Hidden side effects.** Functions named like `calculateTotal` that silently write to a database. Declare effects and use actions for state-mutating operations.

**Implicit ordering.** Rules or actions matching together whose outcomes depend on load order. Define precedence or reject ambiguity.

**Overly broad automatic type conversions.** Components receiving semantically wrong data due to coercion. Use explicit conversions at important boundaries.

**Swallowed errors.** A component returning a default on failure tricks the parent into assuming success. Use `Result` types or clear diagnostics.

**Circular module dependencies.** Dependency cycles complicate loading and building. Extract shared contracts or adjust module boundaries.

**Optimizations altering semantics.** Reordering expressions with side effects or floating-point math can change outcomes. Optimize only when equivalence is proven.

**Composition without resource budgets.** Chaining many queries or async calls can create excessive load. Limit concurrency, output size, and execution time.

**Overly broad public APIs.** Consumers depend on internal details. Export minimal interfaces and version contracts.

## 23. Process for Compositional DSL Design

Implementation can follow these steps:

1. **Identify the domain:** list core concepts and behaviors.
2. **Select small units:** literals, expressions, functions, rules, queries, actions, or steps.
3. **Define contracts:** inputs, outputs, types, errors, effects, and resources.
4. **Design composition operators:** function calls, pipelines, blocks, module imports, or workflow dependencies.
5. **Define semantics:** evaluation order, precedence, scope, nulls, and error propagation.
6. **Design the type system:** check whether components can compose.
7. **Build AST and IR:** represent composition clearly and preserve source mappings.
8. **Design module boundaries:** public/private visibility, dependencies, and versioning.
9. **Handle effects:** capabilities, transactions, retries, and idempotency.
10. **Test:** unit, composition, property, integration, and performance tests.
11. **Observe:** traces, diagnostics, dependency graphs, and execution identities.
12. **Evolve:** version contracts and preserve compatibility when adding components.

## 24. Testing Composability

Verifying a component works in isolation does not prove its composition works.

### 24.1. Unit Tests

Test each function, predicate, query operator, or action adapter against its contract.

### 24.2. Composition Tests

Combine two or more components and verify outputs, errors, and effects. Test both type-compatible components and type-mismatch cases.

### 24.3. Property-Based Tests

Verify general invariants:
- Composition of pure functions preserves determinism.
- Filters never invent records absent from inputs.
- Mappings preserve published invariants.
- Policies default to deny.
- Retrying actions produces no duplicate side effects when idempotency is guaranteed.

### 24.4. Order Tests

For side-effecting components, verify execution order and cancellation.

### 24.5. Error Propagation Tests

Verify child errors propagate to parents with the right error types and preserved context.

### 24.6. Module Compatibility Tests

Test consumers against old and new module versions according to the compatibility policy.

### 24.7. Resource Tests

Compositions of multiple queries, functions, or workflows must test memory, concurrency, timeouts, and output limits.

### 24.8. Determinism Tests

Run identical inputs and contexts multiple times and compare outputs if semantics require determinism.

## 25. Conclusion

Compositional design helps a DSL grow from small constructs into large programs that remain readable, verifiable, reusable, and extensible. Expressions, functions, rules, policies, queries, workflows, and modules can all act as units of composition when they have clear contracts and consistent semantics.

A well-composed DSL needs a type system to check compatibility, scopes and module boundaries to control dependencies, an error model to propagate failures, an effect model to distinguish pure computation from side effects, and a resource policy to control costs. The compiler can analyze the AST/IR and optimize compositions, provided every rewrite preserves semantics.

Start from small components with clear responsibilities, pass data through explicit contracts, and combine them with stable rules. When users can understand a large program by understanding its individual parts and how they fit together, the DSL becomes easier to learn, test, and evolve.
