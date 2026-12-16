# Sub-Specifications, Modules, and Parameterized Reuse

A specification describes what must hold true for an object, data, request, or state to be considered valid. As a system grows, a single specification can accumulate too many rules: customer conditions, inventory, payment, delivery regions, operational limits, and security policies. Repeating rules in multiple places makes them drift apart and hard to test.

Specification composition solves this problem by breaking rules into small specifications, naming each part, and combining them via logical relationships or contracts. A large specification can reuse sub-specifications, accept parameters to vary thresholds or scopes, and be organized into modules with clear interfaces.

For example, an order eligibility condition can be built from independent specifications:

~~~text
OrderAllowed
    = AccountIsActive
    AND ProductInStock
    AND RegionIsServed
    AND PaymentLimitValid
~~~

Each condition can be tested and reused separately. The overall specification describes the required outcome; the engine or program using the specification decides how to evaluate the conditions.

## 1. What Is a Sub-Specification?

A sub-specification is a small, named, independently meaningful part of a larger specification. It can represent:

- A predicate checking whether an object satisfies a condition.
- A constraint restricting valid values.
- An invariant that must always hold.
- A precondition required before an operation.
- A postcondition that must hold after an operation.
- A selection or classification rule.
- A policy applicable within a specific scope.

For example, for an order, we can define:

~~~text
CustomerIsActive(order)
StockIsAvailable(order)
ShippingRegionIsSupported(order)
PaymentLimitIsSatisfied(order)
~~~

Each sub-specification focuses on one concept. The composite specification does not need to know the details of how accounts or inventory are checked; it only needs the results of the sub-specifications.

### 1.1. Specifications Differ from Execution Procedures

A specification states what condition must hold. A procedure states the steps that must run.

Declarative example:

~~~text
EligibleOrder =
    ActiveCustomer
    AND AvailableStock
    AND SupportedRegion
~~~

Procedural example:

~~~text
1. Read customer status.
2. Query inventory.
3. Check region code.
4. If all three steps pass, allow ordering.
~~~

Both representations can serve the same business rule, but they emphasize different things. The specification states the validity conditions; the engine or program decides how and in what order to evaluate them.

### 1.2. Sub-Specifications Should Have Clear Boundaries

A good sub-specification usually has:

- A name that accurately reflects the rule.
- Clear inputs or object types.
- A specific scope of application.
- Stable and explainable meaning.
- Parameters with valid units and value domains.
- A way to be tested independently.

For example, `MinimumOrderAmount(500000)` is easier to understand than an opaque condition like `Check7`. If a threshold represents money, you must specify its unit, currency, and rounding rules.

## 2. Logical Composition Operators

Logical specifications can be combined using familiar operators. These operators define relationships among conditions, not necessarily execution order.

### 2.1. AND: All Conditions Must Hold

Conjunction combines multiple conditions with AND:

\[
S = A \land B \land C
\]

S is true only when all sub-specifications are true.

Example:

~~~text
CanCheckout(order) =
    CustomerIsActive(order)
    AND StockIsAvailable(order)
    AND AddressIsValid(order)
~~~

AND fits when every constraint is mandatory. If one condition fails, the composite specification fails.

### 2.2. OR: At Least One Condition Must Hold

Disjunction combines alternatives:

\[
S = A \lor B
\]

S is true when at least one of the two sub-specifications is true.

Example:

~~~text
CanUsePromotion(order) =
    IsMember(order.customer)
    OR HasCampaignCode(order)
~~~

OR does not mean picking exactly one branch. If the business requires exactly one condition to hold, express XOR or a separate mutual-exclusion constraint.

### 2.3. NOT: Negating a Condition

Negation inverts true/false values:

\[
S = \neg A
\]

Example:

~~~text
CanShip(order) =
    NOT IsBlockedDestination(order)
~~~

Negation must be used carefully. If data has an unknown, null, or missing state, you cannot always treat it as false and apply two-valued NOT. SQL, for example, uses three-valued logic with UNKNOWN.

### 2.4. Implication: A Condition Entails a Consequence

Implication is written:

\[
A \Rightarrow B
\]

Meaning whenever A is true, B must be true. In classical logic, implication is equivalent to:

\[
\neg A \lor B
\]

Example:

~~~text
IsInternationalOrder(order)
    IMPLIES HasCustomsInformation(order)
~~~

If an order is international, it must have customs information. This specification does not require every order to have customs information.

### 2.5. XOR: Exactly One Choice

When two choices are mutually exclusive:

\[
S = (A \lor B) \land \neg(A \land B)
\]

For example, a request must choose exactly one delivery method: home delivery or pickup point. If both are chosen or neither is chosen, the request is invalid.

### 2.6. Combining Multiple Operators

When an expression contains both AND and OR, group conditions clearly with parentheses:

~~~text
CanApplyDiscount(order) =
    IsMember(order.customer)
    AND (
        HasCampaignCode(order)
        OR OrderAmountAtLeast(order, 1000000)
    )
~~~

The expression means the customer must be a member and must also satisfy at least one of the two promotional conditions. Do not rely on operator precedence when parentheses make the meaning clearer.

## 3. Composing Specifications Does Not Mean Sequential Execution

AND, OR, and NOT describe logical relationships. They do not state that condition A must run before B. The engine may evaluate them in a different order, simplify expressions, or optimize based on cost, as long as it preserves the defined semantics.

Example:

~~~text
Eligible =
    CustomerIsActive
    AND StockIsAvailable
    AND RegionIsSupported
~~~

One engine might check `CustomerIsActive` first because the lookup is fast. Another engine might evaluate `StockIsAvailable` first because it is cached. If checks are pure and side-effect-free, changing order generally does not alter the result.

If a predicate sends an email, deducts money, or updates a database, re-evaluation or reordering can have consequences. Such side effects should not be hidden inside logical conditions that an engine may optimize or invoke multiple times.

### 3.1. Short-Circuiting and Full Evaluation

In many languages, AND and OR can short-circuit:

- For `A && B`, if A is false, B does not need to be evaluated.
- For `A || B`, if A is true, B does not need to be evaluated.

This is useful when B is expensive or only valid after A holds. However, short-circuiting is a property of a specific evaluation mechanism; not every solver or query engine guarantees the same ordering.

If you need all reasons why a specification failed, the system can evaluate each condition independently and collect all errors instead of stopping at the first failure.

## 4. Contract Composition: Preconditions and Postconditions

Beyond predicate logic, specifications can describe operation contracts:

- Precondition: condition that must hold before the operation starts.
- Postcondition: condition that must hold after the operation completes successfully.
- Invariant: condition that must be maintained throughout the lifecycle or at specified states.

Example:

~~~text
Operation: Transfer(source, target, amount)

Preconditions:
    amount > 0
    source.balance >= amount
    source != target

Postconditions:
    source.balance = old(source.balance) - amount
    target.balance = old(target.balance) + amount
    totalBalance = old(totalBalance)
~~~

The specification states what must hold before and after the transfer. It does not describe SQL statements, locking strategies, or logging details.

### 4.1. Sequential Composition

Two contracts can be composed sequentially if the state after the preceding step satisfies the input condition of the next step.

~~~text
Operation A:
    Pre:  P
    Post: Q

Operation B:
    Pre:  R
    Post: S

Compose A then B:
    Q must imply R in the state passed to B
    Final postcondition: S
~~~

The key condition is that A's postcondition Q must be strong enough to guarantee B's precondition R. Otherwise, the operation sequence may be invalid.

### 4.2. AND Differs from Sequential Composition

These two are not the same:

~~~text
Specification composition:
    A AND B

Sequential contract composition:
    Execute A, then B
    with post(A) satisfying pre(B)
~~~

AND combines propositions describing the same state or object. Sequential composition connects contracts across transitioning states. Confusing the two can lead readers to interpret a set of conditions as an execution workflow.

## 5. Refinement: Specializing a General Specification

Refinement is the process of making a specification more specific by adding constraints or details while preserving the guarantees of the original specification.

Example:

~~~text
Base specification:
    OrderAmount > 0

Refined specification:
    OrderAmount >= 100000
    AND OrderAmount <= 50000000
~~~

The refined specification narrows the valid value domain. Every value satisfying the refined specification also satisfies `OrderAmount > 0`.

### 5.1. Contract Refinement

For operation contracts, refinement rules are typically interpreted as:

- The refined precondition must not be stronger to the point of rejecting cases accepted by the original contract.
- The refined postcondition must guarantee at least what the original contract promised.

In other words, a replacement operation must accept at least the previously permitted inputs and produce results meeting the old guarantees. This is an important perspective when swapping implementations or extending modules.

### 5.2. Refinement and Overrides

A subclass or replacement module must preserve the contract relied upon by consumers. If the original specification allowed any positive amount but a new implementation accepts only amounts above 100,000, existing consumers may fail even though the code compiles.

Specification changes should therefore be evaluated for compatibility, not just structure or syntax.

## 6. Specification Modules

A specification module groups related specifications into a unit with a clear name, responsibility, and interface.

Example ordering module:

~~~text
OrderSpecifications
    ├── CustomerSpecifications
    ├── InventorySpecifications
    ├── ShippingSpecifications
    └── PaymentSpecifications
~~~

Each module owns the rules belonging to its domain. A composite module can import public specifications to form order placement conditions.

### 6.1. Module Interface

A module should define:

- Name and purpose.
- Input and output types.
- Which specifications are public for reuse.
- Configuration parameters and default values.
- Assumptions about data or environment.
- Errors or reasons for failure.
- Versioning and compatibility policy.

Example:

~~~text
InventorySpecifications

Public:
    IsAvailable(productId, quantity)
    IsReservable(productId, quantity)

Internal:
    HasWarehouseRecord(productId)
    IsQuantityWithinPhysicalLimit(productId, quantity)
~~~

Consumers only need the two public specifications. Internal details can change without forcing all dependent modules to change.

### 6.2. Cohesion and Coupling

A module with high cohesion focuses on one group of rules sharing a single responsibility. Low coupling means it depends minimally on internal details of other modules.

For example, `ShippingSpecifications` may accept address, weight, and delivery method. It should not directly access internal payment tables owned by `PaymentSpecifications`.

Clear interfaces keep changes in one domain from spilling into others. If two modules must know many internal details of each other, module boundaries may be misplaced.

### 6.3. Namespaces and Specification Names

When multiple modules exist, generic names like `IsValid` or `Allowed` cause confusion. Namespaces clarify origin and scope:

~~~text
Customer.IsActive
Inventory.IsAvailable
Shipping.IsRegionSupported
Payment.IsWithinCreditLimit
~~~

Specification names should reflect business rules and avoid depending on implementation details like `CheckDatabaseFlag`.

## 7. Reusing Specifications with Parameters

Parameterization lets a general specification be used in many situations by passing different values.

For example, instead of creating multiple specifications:

~~~text
OrderAtLeast100000
OrderAtLeast500000
OrderAtLeast1000000
~~~

we create one parameterized specification:

~~~text
OrderAmountAtLeast(order, minimumAmount)
~~~

Call sites:

~~~text
OrderAmountAtLeast(order, 100000)
OrderAmountAtLeast(order, 500000)
OrderAmountAtLeast(order, 1000000)
~~~

The specification is defined once. Parameters decide the concrete threshold at each call site.

### 7.1. Parameters Need Contracts

A parameter should have:

- Name and data type.
- Business meaning.
- Unit of measurement.
- Valid value domain.
- Default value, if any.
- Rules for handling missing or invalid values.

For example, `minimumAmount` needs to specify whether it is in VND or another currency. A threshold of 30 could mean 30 days, 30 kg, or 30 percent; do not leave units to guesswork.

### 7.2. Distinguish Business Parameters from Technical Parameters

Business parameters directly affect rule meaning:

- Credit limit.
- Minimum quantity.
- Served regions.
- Validity period.

Technical parameters affect execution behavior:

- Batch size.
- Thread count.
- Cache size.
- Timeout duration.

Do not mix the two groups in the same interface if they have different lifecycles and owners. Business policies often require versioning, approval, and explanation; technical parameters are usually operated per environment.

### 7.3. Higher-Order Parameterized Specifications

A specification can accept another specification as a parameter:

~~~text
CanApprove(order, customerPolicy) =
    OrderIsValid(order)
    AND customerPolicy(order.customer)
~~~

The same overall rule can then use different customer policies per segment. This is a form of higher-order composition: a specification's input is not only data, but can also be a rule.

## 8. Java Example: The Specification Pattern

In Java, a simple interface can represent a specification that checks an object:

~~~java
@FunctionalInterface
public interface Specification<T> {
    boolean isSatisfiedBy(T candidate);

    default Specification<T> and(Specification<T> other) {
        return candidate ->
            this.isSatisfiedBy(candidate)
                && other.isSatisfiedBy(candidate);
    }

    default Specification<T> or(Specification<T> other) {
        return candidate ->
            this.isSatisfiedBy(candidate)
                || other.isSatisfiedBy(candidate);
    }

    default Specification<T> not() {
        return candidate -> !this.isSatisfiedBy(candidate);
    }
}
~~~

Each `Specification<T>` is a named predicate that can be combined with other predicates.

### 8.1. Defining Sub-Specifications

Suppose the system has `Order`:

~~~java
record Order(
    String customerId,
    boolean customerActive,
    int quantity,
    long amount
) {}
~~~

The example uses `record`, available since Java 16. In this model, `amount` is assumed to be stored in the smallest currency unit of VND; real systems must standardize units and rounding.

We can define:

~~~java
Specification<Order> activeCustomer =
    Order::customerActive;

Specification<Order> positiveQuantity =
    order -> order.quantity() > 0;

Specification<Order> positiveAmount =
    order -> order.amount() > 0;
~~~

Each specification focuses on one condition. They do not need to know where other specifications are being used.

### 8.2. Composing the Aggregate Specification

~~~java
Specification<Order> canCheckout =
    activeCustomer
        .and(positiveQuantity)
        .and(positiveAmount);

boolean accepted = canCheckout.isSatisfiedBy(order);
~~~

`canCheckout` describes the composite condition. It does not impose a business sequence like reserving inventory, collecting payment, or sending email. Steps with side effects should be executed by a separate workflow after the relevant conditions are verified.

### 8.3. Parameterized Reuse

Place factory methods for specifications in a utility class:

~~~java
static Specification<Order> amountAtLeast(long minimum) {
    if (minimum < 0) {
        throw new IllegalArgumentException("minimum must be non-negative");
    }

    return order -> order.amount() >= minimum;
}
~~~

`amountAtLeast` creates a specification based on the passed threshold. Validating parameters at specification creation catches misconfigurations before evaluating objects. It can be used during composition:

~~~java
Specification<Order> premiumOrder =
    positiveQuantity.and(OrderSpecifications.amountAtLeast(1_000_000));
~~~

The example assumes a utility class named `OrderSpecifications` and that `amount` is stored in the unit standardized in the `Order` model.

### 8.4. Specifications with Failure Reasons

A simple boolean only indicates pass or fail. In business systems, we often need to know why:

~~~java
import java.util.List;

record Violation(String code, String message) {}

@FunctionalInterface
interface Rule<T> {
    List<Violation> evaluate(T candidate);
}
~~~

A `Rule` can return a list of violations. The snippet shows illustrative declarations; in a real project, place them in appropriate files and packages. When combining with AND, the system can evaluate all rules and merge violations to return complete feedback.

This differs from short-circuit booleans: short-circuiting prioritizes stopping early, whereas aggregate validation typically needs to collect all reportable errors at once.

### 8.5. Keep Specifications Pure

`isSatisfiedBy` methods should avoid updating databases, sending messages, or calling APIs with side effects. If evaluating a specification mutates state, repeated calls, caching, or reordering evaluation becomes unpredictable.

You can read the required data upfront, construct an immutable snapshot object, and then evaluate pure specifications on that snapshot. State-changing actions are executed in workflow steps with their own contracts.

## 9. Combining Specifications in SQL

SQL allows combining conditions in `WHERE` using AND, OR, and NOT:

~~~sql
SELECT order_id, customer_id, amount
FROM orders
WHERE status = 'READY'
  AND amount >= 500000
  AND (
      customer_type = 'MEMBER'
      OR promotion_code IS NOT NULL
  );
~~~

The query combines predicates to describe the row set to retrieve. The database optimizer can choose index access, join, and condition evaluation order; the query author does not prescribe physical steps.

### 9.1. Reuse via Views

A view can encapsulate a frequently used query:

~~~sql
CREATE VIEW active_customers AS
SELECT customer_id, name, region
FROM customers
WHERE status = 'ACTIVE';
~~~

Other queries can use the view:

~~~sql
SELECT customer_id, name
FROM active_customers
WHERE region = 'NORTH';
~~~

A view creates a name and reuse boundary for a query fragment. Depending on the database, the view may be expanded into the outer query during optimization. Do not assume every view is materialized into stored data.

### 9.2. Reuse via CTEs

A Common Table Expression (CTE) names a sub-query:

~~~sql
WITH eligible_orders AS (
    SELECT order_id, customer_id, amount
    FROM orders
    WHERE status = 'READY'
      AND amount > 0
)
SELECT customer_id, COUNT(*) AS order_count
FROM eligible_orders
GROUP BY customer_id;
~~~

CTEs make queries readable and decompose logic into named parts. How the optimizer handles or materializes a CTE depends on the DBMS and version; CTE syntax does not by itself guarantee it is evaluated exactly once.

### 9.3. Watch Out for NULL and Three-Valued Logic

In SQL, comparing with NULL usually produces UNKNOWN rather than TRUE or FALSE. `WHERE` only retains rows where the expression is TRUE.

Example:

~~~sql
WHERE NOT (discount_code = 'VIP')
~~~

This condition does not automatically select rows where `discount_code` is NULL, because the inner comparison yields UNKNOWN and `NOT UNKNOWN` remains UNKNOWN.

If you want to include NULL, express it explicitly:

~~~sql
WHERE discount_code <> 'VIP'
   OR discount_code IS NULL
~~~

When translating logical specifications from two-valued languages to SQL, define how missing data should be handled.

## 10. Modules and Reuse in DSLs and Configuration

A DSL (Domain-Specific Language) can provide syntax for creating and combining specifications in domain terms.

Illustrative DSL example:

~~~text
specification CheckoutPolicy(order) {
    require Customer.Active(order.customer)
    require Inventory.Available(order.items)
    require Shipping.RegionSupported(order.address.region)
    require Payment.WithinLimit(order.customer, order.total)
}
~~~

The `require` keywords denote mandatory conditions. The DSL can map them into an AND expression or into a specification structure evaluated by an engine.

### 10.1. Imports and Composition

A DSL can allow importing modules:

~~~text
import Customer.Policy
import Inventory.Policy
import Shipping.Policy

specification Checkout(order) =
    Customer.Policy.Active(order.customer)
    AND Inventory.Policy.Available(order.items)
    AND Shipping.Policy.Deliverable(order.address)
~~~

Imports enable reusing rules named and managed in one place. Namespaces avoid name collisions when multiple modules define `IsValid`.

### 10.2. Parameters in Configuration

A configuration can parameterize by environment or segment:

~~~yaml
checkoutPolicy:
  minimumAmount: 100000
  maximumItems: 20
  allowedRegions:
    - NORTH
    - CENTRAL
~~~

Specifications can reference these parameters:

~~~text
OrderAmount >= checkoutPolicy.minimumAmount
AND ItemCount <= checkoutPolicy.maximumItems
AND Region IN checkoutPolicy.allowedRegions
~~~

Configuration only supplies values. Schemas and validation must check types, value ranges, units, and cross-field relationships before the engine uses them.

## 11. Distinguishing Reuse, Inheritance, and Duplication

There are multiple ways to share rules, each with different maintenance costs.

| Approach | Characteristics | Risks or Limitations |
|---|---|---|
| Reuse via composition | Composite specification references sub-specifications | Requires managing dependencies and combination semantics |
| Parameterization | One specification serves multiple thresholds or scopes | Parameters can produce invalid configurations |
| Inheritance | New specification extends or replaces old specification | Can create tight coupling and confusing override rules |
| Duplication | Each place has its own copy of the rule | Logic easily drifts when updated |

Composition usually makes relationships clearer: the larger specification explicitly states which sub-specifications it requires. Inheritance can fit genuine classification hierarchies, but should not be used merely to avoid writing a composition function.

## 12. Conflicts Between Specifications

When combining multiple rules, several issues can occur:

- Two specifications state contradictory conditions.
- One specification requires a value higher than the threshold permitted by another.
- Two modules provide conflicting policies for the same object.
- An invalid parameter makes the solution space empty.
- A general rule and an exception rule have overlapping scopes.

Example:

~~~text
Rule A: amount >= 100
Rule B: amount <= 50
Combined: amount >= 100 AND amount <= 50
~~~

No `amount` value satisfies the composite specification. This is an unsatisfiable specification.

### 12.1. Detecting Contradictions

Depending on the type of specification, contradictions can be detected via:

- Checking value domains and interval intersections.
- Static analysis.
- Constraint solvers.
- Schema and configuration validation.
- Unit tests and property-based tests.
- Unsatisfiable core analysis, if supported by the solver.

Error messages should identify the involved rules or parameters. Simply reporting "invalid" is rarely enough for operators to find the root cause.

### 12.2. Precedence and Overrides

Some systems allow specific rules to override general rules—for example, a default policy for all regions and a specific policy for one country.

If overrides exist, define:

- Which rule has broader scope.
- Which rule takes priority when multiple match.
- Whether multiple rules may apply together.
- What happens when two rules of equal priority conflict.
- Who is allowed to change priority order.

Do not let file order or import order accidentally become business policy unless explicitly declared in the contract.

### 12.3. Fail Closed for Security Policies

For access permissions or safety conditions, missing data or conflicting specifications should result in denial or require verification, rather than automatically allowing access.

For example, if the system cannot determine whether a user has permission to access a resource, it should not treat an UNKNOWN result as TRUE. A fail-closed policy must be explicit in both specifications and tests.

## 13. Versioning and Compatibility of Specification Modules

When multiple modules reuse a specification, changing that specification can affect many consumers.

A specification module should have a versioning policy:

- Adding a new public specification is usually compatible if it does not alter existing results.
- Changing default parameters can change behavior even when the signature does not change.
- Tightening a condition can make previously valid objects invalid.
- Relaxing a condition can allow previously rejected data.
- Changing NULL or missing-value handling can change result sets.
- Removing or renaming a public specification can break consumers.

Treat published specifications like an API. Release notes should describe semantic changes, parameter changes, and expected impacts.

### 13.1. Default Parameters Must Be Managed

Suppose a specification uses `maximumItems = 10`. If a later version changes it to 20, consumers do not change source code yet evaluation results change.

To avoid surprises:

- Place default values in one place with a clear owner.
- Record actual runtime configuration values.
- Validate schemas at startup or configuration load.
- Version policies by tenant or effective time if needed.
- Test when upgrading module versions.

## 14. Testing Sub-Specifications and Composite Specifications

Testing should cover both individual rules and the combined outcome.

### 14.1. Unit Tests for Sub-Specifications

For `OrderAmountAtLeast(500000)`, verify:

- 499,999 fails.
- 500,000 passes.
- Negative or null values are handled per the contract.
- Invalid threshold parameters are rejected.

Boundary cases catch bugs better than testing only a single mid-domain value.

### 14.2. Testing Composition

For `A AND B`:

| A | B | A AND B |
|---|---|---|
| false | false | false |
| false | true | false |
| true | false | false |
| true | true | true |

For `A OR B`:

| A | B | A OR B |
|---|---|---|
| false | false | false |
| false | true | true |
| true | false | true |
| true | true | true |

Truth tables help verify basic logic. With many conditions, use property-based testing to generate data and verify properties.

### 14.3. Testing Refinement

If `Refined` is claimed to be a refinement of `Base`, verify:

~~~text
For every input x:
    Refined(x) = true
    IMPLIES Base(x) = true
~~~

For operation contracts, verify precondition and postcondition relationships according to appropriate substitutability rules.

### 14.4. Module Integration Tests

Beyond unit tests, verify:

- Modules import the right versions.
- Parameters are passed accurately with units.
- Namespaces do not collide.
- Overrides yield results matching the contract.
- No composite specification is unexpectedly unsatisfiable.
- Module updates do not unexpectedly change results for existing consumers.

## 15. Optimizing Evaluation of Composite Specifications

When a specification comprises many predicates, an engine can optimize evaluation.

Strategies may include:

- Short-circuiting once the AND or OR result is known.
- Evaluating cheap conditions before expensive ones.
- Using indexes or caches for suitable predicates.
- Sharing results of sub-expressions when semantics allow.
- Rewriting into logically equivalent expressions.
- Execution planning for constraint solvers.

Example:

~~~text
CanCheckout =
    CustomerIsActive
    AND ExpensiveFraudAnalysis
~~~

If `CustomerIsActive` is false, the engine can skip running the expensive fraud analysis. However, if all rejection reasons must be returned, the system must evaluate both and collect results.

### 15.1. Conditions for Safe Optimization

Reordering or recomputing predicates is safer when the specification is:

- Pure, modifying no external state.
- Deterministic for the same inputs.
- Independent of call order.
- Not reading data that changes between evaluations, or using a consistent snapshot.
- Free of operations with side effects.

If a predicate reads time-varying data, two evaluations of the same specification can return different results. Specify the snapshot or timestamp at which data is read.

## 16. Workflow for Building Reusable Specifications

A practical workflow:

1. Identify the decision or state to be described.
2. List the independent rules that make up the decision.
3. Name sub-specifications after their business meaning.
4. Define input types, output types, and data domains.
5. Choose composition operators: AND, OR, NOT, implication, or contract relationships.
6. Separate logical conditions from operations with side effects.
7. Group related specifications into modules.
8. Publish interfaces, namespaces, and parameters.
9. Check for contradictions, default values, and override rules.
10. Write unit tests for sub-specifications and tests for composite specifications.
11. Verify compatibility when changing modules or parameters.
12. Observe results and failure reasons in production.

## 17. Common Mistakes

**One specification carrying too many responsibilities.** Rules become hard to understand, reuse, and assign ownership to.

**Duplicating the same condition across multiple modules.** When business rules change, copies diverge and yield inconsistent results.

**Using OR instead of XOR.** The system inadvertently allows multiple conditions to hold when the business requires exactly one.

**Confusing AND with execution order.** Logical combination does not guarantee the engine runs conditions in written order.

**Putting side effects inside predicates.** The engine may invoke them repeatedly or reorder evaluation, leading to duplicate messages or data updates.

**Parameters without units or valid domains.** Misconfiguration can silently alter decisions.

**Overrides without clear precedence.** Outcomes depend accidentally on import or configuration order.

**Failing to detect unsatisfiable specifications.** No object can satisfy the combined conditions.

**Changing defaults without checking compatibility.** Consumers do not change code yet behavior shifts.

**Not distinguishing first error from all violations.** Users do not receive all reasons needed to fix issues.

## 18. A Declarative Programming Perspective

Specification composition enables describing a complex decision by combining small, named, reusable rules. Sub-specifications define conditions; modules organize conditions by responsibility; parameterization lets the same rule work across different thresholds or scopes.

An engine can interpret logical expressions, optimize evaluation order, choose checking strategies, or solve constraints. Designers must keep semantics clear: AND and OR are logical relationships, refinement is specialization of a general specification, and sequential composition must ensure the preceding step's postcondition satisfies the next step's precondition.

When specifications are properly named, modularized, and tested, the system can evolve policies without duplicating conditions across locations. To sustain reliability, control parameters, versions, contradictions, side effects, and how the engine evaluates them.

## 19. Conclusion

Sub-specifications break a large rule into small, independently meaningful conditions. Composition combines them using AND, OR, NOT, or implication; contracts can be chained sequentially when the preceding step's postcondition satisfies the next step's precondition. Refinement makes a specification more specific while preserving the original specification's guarantees.

Specification modules establish responsibility boundaries and reusable interfaces. Parameterization allows one rule to serve multiple thresholds, scopes, or policies. In Java, the Specification Pattern can represent composable predicates; in SQL, WHERE, views, and CTEs organize query conditions; DSLs and configuration can import modules and pass parameters. For long-term maintainability, verify contradictions, override rules, compatibility, and evaluation side effects.
