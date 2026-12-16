# Distinguishing Order-Independent Rules from Order-Dependent Rules

A declarative system often applies many rules to the same object: an order must have a valid customer, every line item must have a positive quantity, the total amount must fall within limits, and the buyer must be authorized to use the payment method. These conditions can be written as small specifications and combined with AND, OR, or NOT. When conditions are independent checks, declaration order generally does not alter the logical outcome.

However, not every rule is independent. Some rules transform data, some produce information needed by later rules, and some have side effects such as writing to a database, sending notifications, or updating state. Normalizing codes before lookup, applying discounts before calculating tax, or verifying signatures before processing payloads are examples where order matters. Swapping these steps can yield wrong results or cause the system to act prematurely.

To compose specifications safely, first determine whether a rule describes a condition to satisfy or an action that changes state. Then determine each rule's purity, input/output data, and dependency relationships. This article uses examples from Java, SQL, Streams, rule engines, and pipelines to show when rules can compose independently, when order must be preserved, and how to express dependencies explicitly.

## 1. Two Different Questions: What Must Be True vs. What Must Happen First?

Suppose the system receives an order. We have these conditions:

- customer ID is present and valid in the draft;
- the order has at least one line item;
- the quantity of each line item is greater than 0;
- the shipping address matches a served region already present in the evaluation context;
- total amount does not exceed the limit.

These are propositions about the same order. If they merely read data and return true/false, we can treat them as independent predicates and require all of them to hold.

In the same flow, there may also be steps:

1. normalize product codes;
2. look up products;
3. retrieve current prices;
4. apply discounts;
5. calculate tax;
6. generate invoice.

These steps transform or enrich data. A later step may need the output of an earlier step. For example, calculating tax needs the post-discount price. Swapping the order of discounts and taxes can alter the monetary total.

| Rule Type | Question It Answers | Typical Form |
|---|---|---|
| Condition / predicate | Does the current data satisfy the condition? | `P(x) -> boolean` |
| Constraint | Which states are permitted? | `C(x)` must hold |
| Transformation | Given this data, what new data is produced? | `f(x) -> y` |
| Action / effect | What impact must be made on external systems? | write, send, update |

The boundary between categories is not always absolute. A business rule might both evaluate a condition and emit a decision. What matters is separating pure checks from state-mutating actions so we know how far reordering is permissible.

## 2. What Are Independent Rules?

Two predicates P and Q are considered order-independent when evaluating either on the same input does not mutate data read by the other, produces no observable side effects, and yields results independent of whether the other has already run.

Example:

~~~java
Predicate<Order> hasCustomer =
        order -> order.customerId() != null;

Predicate<Order> hasItems =
        order -> !order.items().isEmpty();

Predicate<Order> hasPositiveQuantities =
        order -> order.items().stream()
                .allMatch(item -> item.quantity() > 0);
~~~

If `Order` and its `items` list remain immutable during checking, these three predicates read only the same state. They can be evaluated in any order and the final logical outcome stays identical.

### 2.1. Conditions for Treating Two Rules as Independent

Check the following properties:

1. **Same input snapshot:** both rules observe the same version of the data.
2. **No data writes:** evaluating predicates does not mutate objects or shared state.
3. **No side effects:** no sending requests, writing business logs, updating counters, or writing to databases where order could expose differences.
4. **Deterministic results:** same input and same context yield the same result.
5. **No order dependency:** neither rule reads a value produced by the other.
6. **No hidden control-flow dependency:** one rule does not need to run first to initialize data for the other.

These conditions are stricter than two code snippets merely looking unrelated. For example, two predicates reading a mutable object can still fail to be independent if another thread mutates that object between evaluations.

### 2.2. Data Independence and Side-Effect Independence

Two rules may read disjoint fields yet still fail to be independent if both write to logs, counters, or external services. Conversely, two predicates reading the same field can be independent if they only read an immutable snapshot.

Therefore, inspect both data access and observable effects, not just field names.

## 3. Logical Composition of Independent Predicates

When each rule returns a Boolean value, we can combine them using logical operators.

For two predicates P and Q:

- `P AND Q`: both must be true;
- `P OR Q`: at least one condition is true;
- `NOT P`: condition P is false.

Example:

~~~java
Predicate<Order> validOrder =
        hasCustomer
                .and(hasItems)
                .and(hasPositiveQuantities);
~~~

This expression describes the order contract. It does not say to check customer before scanning line items; every predicate inspects the existing state.

### 3.1. Commutativity

In Boolean logic:

\[
P \land Q \equiv Q \land P
\]

and:

\[
P \lor Q \equiv Q \lor P
\]

Swapping two predicates does not change the final logical value provided they are pure and total functions over the input domain.

### 3.2. Associativity

We have:

\[
(P \land Q) \land R \equiv P \land (Q \land R)
\]

and similarly for OR. Thus, conditions can be grouped into sub-specifications along domain lines:

~~~java
Predicate<Order> structurallyValid =
        hasCustomer.and(hasItems).and(hasPositiveQuantities);

Predicate<Order> commerciallyAllowed =
        withinCreditLimit.or(isPrepaid);

Predicate<Order> accepted =
        structurallyValid.and(commerciallyAllowed);
~~~

Groups can be reused across use cases if they genuinely share semantics.

### 3.3. De Morgan's Laws

NOT operations can be pushed inward:

\[
\neg(P \land Q) \equiv (\neg P) \lor (\neg Q)
\]

\[
\neg(P \lor Q) \equiv (\neg P) \land (\neg Q)
\]

For instance, "the order is invalid because it lacks a customer or lacks line items" is equivalent to "no customer or no line items". Choose the phrasing that helps readers understand the business rule best.

### 3.4. Constraint Solvers: Declaration Order vs. Search Order

In constraint solving, we declare the set of conditions a solution must satisfy:

~~~text
x + y = 10
x >= 0
y >= 0
~~~

The valid solution set does not change whether non-negativity is written before or after the sum equation. A solver may choose different constraint propagation orders or search heuristics to prune the search space; that is an execution decision of the engine.

If multiple solutions exist without an objective or tie-breaker, the solver may return a different solution when heuristics change. That does not mean the constraint set changed. If the business requires an optimal solution, declare an objective function and tie-breaking rules rather than relying on constraint line order.

## 4. Purity Is a Crucial Condition

A pure function depends solely on its parameters and causes no observable side effects. For the same inputs, it returns the same result; calling it leaves external state unchanged.

Pure example:

~~~java
boolean hasPositiveQuantity(Order order) {
    return order.items().stream()
            .allMatch(item -> item.quantity() > 0);
}
~~~

Impure example:

~~~java
boolean hasPositiveQuantity(Order order) {
    auditService.recordCheck(order.id());
    return order.items().stream()
            .allMatch(item -> item.quantity() > 0);
}
~~~

The second function may return the same Boolean yet also records an audit entry. Calling it twice records two audit entries. If an optimizer or pipeline reorders evaluation, when and how many times it writes can change.

### 4.1. Purity Enables Optimization Freedom

When predicates are pure, the engine or caller can:

- evaluate in a different order;
- merge conditions;
- cache results by input;
- run in parallel;
- eliminate duplicate checks;
- stop early once the overall outcome is decided.

These optimizations are safe only if they do not change observable outcomes. If a predicate has side effects or reads time-varying state, optimization freedom is restricted.

### 4.2. Reading Clocks and Random Data

A predicate like "order is still within deadline" might call `Instant.now()` internally. Two evaluations at two points in time can return different answers. To achieve deterministic behavior, pass the evaluation timestamp in as an input:

~~~java
Predicate<Order> notExpiredAt(Instant evaluatedAt) {
    return order -> order.expiresAt().isAfter(evaluatedAt);
}
~~~

Similarly, pass random seeds, exchange rates, or feature snapshots as inputs rather than reading arbitrary mutable sources inside predicates.

## 5. Logical Equivalence Does Not Mean Identical Execution Order

A common misconception is that commutativity of AND/OR applies to execution order, not just truth value. It does not guarantee two expressions execute in the same order or the same number of times.

In Java, `Predicate.and` and `Predicate.or` short-circuit:

~~~java
Predicate<Order> accepted =
        hasCustomer.and(hasItems);
~~~

If `hasCustomer` returns false, `hasItems` is not called. Swapping positions can cause the other predicate to run first. If both are pure and always return a Boolean, the final result is identical. If one logs, throws errors, or reads mutable data, observable behavior can differ.

### 5.1. Short-Circuiting Is a Conditional Optimization

For AND, once one side is false, the result is definitely false. For OR, once one side is true, the result is definitely true. Thus, the engine can stop early.

Never put a mandatory side effect on a branch that short-circuiting might skip.

### 5.2. Errors and Exceptions Are Also Observable Results

A predicate might throw an exception instead of returning false. Reordering predicates can change which exception surfaces first. If the requirement is to collect all validation errors, do not rely solely on a short-circuiting AND chain; evaluate each rule and gather errors into a list.

## 6. SQL: The Optimizer Can Reorder Conditions

In SQL, a query such as:

~~~sql
SELECT order_id
FROM orders
WHERE customer_id IS NOT NULL
  AND total_amount > 0
  AND status = 'READY';
~~~

describes the set of rows to retrieve. It is not an instruction that the database must check `customer_id` first, then `total_amount`, and finally `status`.

The query optimizer may choose filter ordering and execution plans based on indexes, statistics, cardinality, I/O costs, and other factors. A highly selective predicate may be applied earlier if that plan is more efficient.

### 6.1. Do Not Rely on Written Order in WHERE

Do not write queries assuming an earlier condition protects a later condition from failing. For instance, casting a string to a number in one predicate can fail on invalid data; you cannot rely on another predicate written earlier to guarantee invalid rows are filtered out before the cast runs.

Use proper data types, data constraints, safe conversion functions, or `CASE` when expressing conditional branches per database-supported semantics. Also verify the specific database's behavior; do not treat `CASE` as guaranteed to shield every failing expression in every DBMS.

### 6.2. SQL Has Three-Valued Logic

SQL uses TRUE, FALSE, and UNKNOWN because expressions can involve NULL. Therefore, logical laws cannot always be applied mechanically like two-valued Booleans.

Example:

~~~sql
NULL = 5
~~~

produces UNKNOWN. In a `WHERE` clause, only rows where the condition is TRUE are retained; both FALSE and UNKNOWN are discarded.

Logical transformations still have counterparts in three-valued logic, yet designers must understand NULL semantics. `NOT UNKNOWN` remains `UNKNOWN`.

### 6.3. Volatile or Non-Deterministic Predicates

Expressions depending on random values, current time, sequences, or side-effecting functions should not be treated as pure predicates. Databases handle them specially, and optimizers restrict transformations on volatile functions. Never rely on clause ordering to orchestrate side effects.

## 7. Java Stream: Some Steps Can Be Reordered, Not All

The Stream API lets you describe a chain of operations over data. Some pure filters can be reordered without changing results; other operations change semantics.

Example:

~~~java
orders.stream()
        .filter(order -> order.total().isPositive())
        .filter(order -> order.status() == Status.READY)
        .toList();
~~~

If both predicates are pure, inspect the same immutable object, and impose no constraint on evaluation count, the two filters can be swapped without changing the output element set.

### 7.1. Not Every Intermediate Operation Commutes

| Operation | Can Arbitrarily Reorder? | Reason |
|---|---|---|
| Two pure `filter`s | Usually yes | Both retain or discard elements by condition |
| `map` then `filter` | Not by default | `filter` after `map` reads the transformed value |
| `sorted` then `limit` | No | Taking the N smallest elements differs from the first N elements |
| `limit` then `sorted` | No | Sorts only the subset already taken |
| `distinct` and `limit` | Not by default | Ordering and duplicates affect which elements remain |
| `peek` with side effects | Should not orchestrate | Invocation counts may not match expectations |
| Non-associative `reduce` | No | Parallel reduction may group operations differently |

### 7.2. Parallel Streams Expose Ordering Assumptions

With parallel streams, elements can be processed across multiple threads. Do not mutate a shared `ArrayList` or counter from a predicate. For `reduce`, accumulator and combiner must satisfy associativity and identity requirements so results do not depend on chunking.

If output order matters, use operations and collectors that preserve encounter order, or sort results explicitly. Do not infer task completion order from input element order.

## 8. What Are Order-Dependent Rules?

A rule is order-dependent when the output, applicability condition, or effect of one step depends on state produced by another step, or when the business requires actions to occur in a specific sequence.

Example:

~~~text
Raw product code
  -> trim and normalize
  -> resolve product
  -> load price
  -> apply discount
  -> calculate tax
  -> create invoice
~~~

Looking up a product before normalizing its code may fail to find the record. Computing tax before applying a discount can yield a total violating policy. Generating an invoice before confirming payment can produce an invalid state.

### 8.1. Modeling via Transformation Functions

Suppose `f` normalizes data and `g` looks up data:

\[
f : A \rightarrow B,\quad g : B \rightarrow C
\]

The valid pipeline is:

\[
g \circ f : A \rightarrow C
\]

In other words, apply `f` first and then apply `g`. Reversing to `f(g(x))` may not even make sense because `g` expects type `B` while initial data has type `A`.

### 8.2. Transformations Usually Do Not Commute

Two transformations `f` and `g` usually do not satisfy:

\[
g(f(x)) = f(g(x))
\]

Example:

- discount first, then calculate tax;
- calculate tax first, then discount.

If tax is assessed on the post-discount price, the two orders yield different amounts. Order must derive from business policy and be stated explicitly.

### 8.3. Order Can Be Conditional

A step may need to run only if a prior step produced a certain state. For instance, send an email only when the order is accepted. This is a conditional dependency, not mere linear sequencing.

## 9. Expressing Dependencies Explicitly Instead of Relying on Accidental Order

When steps have dependencies, declare dependencies explicitly. You can use a Directed Acyclic Graph (DAG) when relationships have no cycles.

~~~mermaid
flowchart TD
    A["Parse request"] --> B["Normalize product codes"]
    B --> C["Resolve products"]
    C --> D["Load prices"]
    D --> E["Apply discount"]
    E --> F["Calculate tax"]
    F --> G["Build invoice"]
    C --> H["Check product availability"]
    H --> G
~~~

In the diagram, `Build invoice` requires both the tax calculation result and the availability check result. The two branches after resolving products can run in parallel if they do not mutate shared data and have no hidden dependencies.

### 9.1. Precedence Edges

If A must finish before B, draw an edge `A -> B`. If B and C do not depend on each other, do not impose an artificial order between them.

This defines a partial order: some steps have mandatory precedence relationships, while remaining steps can be scheduled or parallelized.

### 9.2. Topological Ordering

For a DAG, topological sorting produces a linear execution order respecting every dependency edge. Multiple valid orders may exist. If two tasks have no dependency path between them, the engine can pick another order or execute them concurrently.

### 9.3. Cycle Detection

If A depends on B, B depends on C, and C depends back on A, no linear execution order satisfies all relationships. This usually indicates a flawed dependency model or the need for an explicit iterative/fixed-point algorithm.

## 10. Transformation Chains and Pipelines

For sequential transformation steps, pipelines can be expressed by connecting the output of the preceding step to the input of the next.

~~~java
Function<RawOrder, NormalizedOrder> normalize = this::normalize;
Function<NormalizedOrder, ResolvedOrder> resolve = this::resolve;
Function<ResolvedOrder, PricedOrder> price = this::price;
Function<PricedOrder, TaxedOrder> calculateTax = this::calculateTax;

Function<RawOrder, TaxedOrder> prepareInvoice =
        normalize
                .andThen(resolve)
                .andThen(price)
                .andThen(calculateTax);
~~~

`andThen` expresses order explicitly: the left function runs first, passing its output to the right function. Reversing order can break input/output type matching; even when types match, semantics can still change.

The code snippet illustrates ordering for synchronous functions. If `resolve` or loading prices accesses a database or network, represent results with an appropriate effect type such as `Result`, `CompletionStage`, or an `IO` type from your library, and let an application service orchestrate execution. Do not treat an I/O call as a pure function merely because it sits inside a `Function`.

### 10.1. Keep Transformations Pure

Whenever possible, keep calculation steps pure and return new objects. This makes it easier to:

- test each step;
- compare results;
- retry safely;
- cache by input;
- run independent branches in parallel;
- avoid half-baked states from partially mutated objects.

### 10.2. Isolate Effects at Boundaries

Querying databases, publishing messages, or calling payment providers are effects. Clarify which steps need external data and which perform irreversible actions. Never hide an effect inside a predicate named `isValid`.

## 11. Independent Validation vs. Ordered Validation

Validation is a classic place to distinguish both rule types.

### 11.1. Independent Checks

Conditions such as valid email format, non-empty name, and non-future birth date can be evaluated against the same input snapshot.

If you want to return all errors, evaluate each rule and collect results:

~~~java
List<ValidationError> errors = new ArrayList<>();

if (!hasValidEmail(request.email())) {
    errors.add(error("email", "invalid"));
}
if (request.name() == null || request.name().isBlank()) {
    errors.add(error("name", "required"));
}
if (request.birthDate() != null
        && request.birthDate().isAfter(evaluatedToday)) {
    errors.add(error("birthDate", "must_not_be_future"));
}
~~~

These checks can run in any order provided they are side-effect-free and share `evaluatedToday`.

### 11.2. Validation Depending on Parsed Data

Before checking whether a date is in range, the date string must be parsed into `LocalDate`. If parsing fails, the range check has no valid input to run on.

~~~text
Raw date string
  -> parse date
  -> validate date range
~~~

This is a dependency between two steps, not two independent predicates over the same data.

### 11.3. Validation Depending on External State

Checking whether a customer is active requires querying customer status. Checking that an order has not been cancelled requires reading order status. These steps depend on snapshots and transactions; if state changes between validation and write, the validation result may be stale.

For conditions that must hold at update time, enforce constraints at the storage or transaction layer (such as optimistic locking, conditional updates, or unique constraints), rather than checking upfront and assuming state will not change.

## 12. Rule Engines and Priority Order

Rule engines typically accept a rule set and select which rules activate against current facts. Multiple rules can match simultaneously, so the engine needs conflict resolution strategies.

Common strategies, depending on the rule engine:

- **Priority/salience:** higher-priority rules fire first.
- **Specificity:** more specific rules take precedence over general rules.
- **Agenda group:** divide rules into groups activated in phases.
- **Activation group:** pick one rule from a mutually exclusive group.
- **Explicit workflow:** explicitly prescribe business steps by state.

### 12.1. Priority Does Not Make Rules Independent

If two rules only assert two independent predicates, prioritizing one before the other is unnecessary for logical outcomes. If a rule updates facts, subsequent rules see different state, so priority affects the outcome.

Example:

~~~text
Rule A: if total > 10 million then set tier = GOLD
Rule B: if tier = GOLD then grant new credit limit
~~~

Rule B depends on Rule A's outcome. Express the dependency or phase explicitly. Relying on incidental agenda activation order can make the system non-deterministic.

### 12.2. Avoid Uncontrolled Activation Loops

A rule modifying facts can re-trigger itself or other rules. Rule engines provide activation controls, yet designers still need to ensure rules converge to a stable state or have iteration bounds.

### 12.3. Precedence Rules and Mutual Exclusion

If two rules write different values to the same field, establish a policy: priority, merge, reject conflict, or record decisions. Never let incidental order decide business outcomes.

## 13. When Multiple Rules Write the Same State

Some rules do not merely return true/false; they propose changes:

~~~text
Rule A: if customer is VIP then shippingFee = 0
Rule B: if order is above threshold then shippingFee = 0
Rule C: if special delivery zone then shippingFee = 50000
~~~

When multiple rules match, clarify whether they are:

- independent conditions arriving at the same conclusion;
- proposals that can be merged;
- mutually exclusive prioritized rules;
- actions that must run in sequence.

A good design has each rule return an immutable `Decision`, followed by a separate step that aggregates decisions under an explicit policy. This avoids rules mutating a shared object in an order-dependent way.

Example:

~~~java
record ShippingDecision(
        String ruleId,
        int priority,
        Money fee) {
}
~~~

After collecting decisions, a resolver can select the highest priority or report an error if two equal-priority rules propose different values.

## 14. OR Can Express Choice, Not Order

A condition:

~~~text
eligible = isPremiumCustomer OR hasValidCoupon
~~~

means at least one branch suffices. It does not state that the system must try premium first and only then try the coupon.

If the goal is picking the first matching branch, that is different semantics:

~~~text
if premium:
    apply premium benefit
else if coupon valid:
    apply coupon
else:
    no benefit
~~~

Here order matters because if both branches match, the premium branch wins. You cannot replace an `if/else` chain with OR and expect to preserve priority selection policy.

### 14.1. Acceptance Conditions vs. Selection Strategy

Separate two questions:

- Are any options valid? Usually OR.
- Which option is chosen if multiple options are valid? Requires an explicit strategy.

Selection strategies can be based on priority, cost, specificity, or a deterministic tie-breaker.

## 15. Rules That Can Execute in Parallel

Independent predicates and independent transformation branches can execute in parallel if they satisfy these conditions:

- no writes to shared mutable state;
- no violated resource limits;
- errors aggregated under a deterministic policy;
- no observable ordering requirement;
- input data is a stable snapshot.

For example, after resolving the customer, the system can check credit and availability in parallel. Both read the same snapshot and return separate results.

~~~mermaid
flowchart TD
    A["Resolve customer"] --> B["Check credit"]
    A --> C["Check availability"]
    B --> D["Combine decisions"]
    C --> D
    D --> E["Continue or reject"]
~~~

### 15.1. Parallel Does Not Mean Dependency-Free

Two steps can depend on the same preceding step while remaining independent of each other. This is why DAGs are useful: they let branches with no dependency path between them execute concurrently.

### 15.2. Limits and Resources

Two HTTP calls may be logically independent yet share a quota or connection pool. In that case, run in bounded parallelism or batches. Result independence does not imply infinite execution resources.

### 15.3. Aggregating Parallel Errors

When multiple validations run concurrently, completion order can vary. For deterministic error output, sort collected errors by field path or rule ID after collection rather than preserving thread completion order.

## 16. Declarative Configuration and Override Order

Configuration systems also exhibit both composition styles:

- merging independent properties;
- applying override layers in order.

For example, configuration might include `timeout`, `retryCount`, and `region`. If sources only supply distinct keys, merge order does not affect results.

However, if multiple files define `timeout`, a "later file overrides earlier file" policy makes source order part of semantics.

| Combination Method | Does Order Matter? | Example |
|---|---|---|
| Merge disjoint keys | Usually no | File A sets `region`, File B sets `retry` |
| Override overlapping keys | Yes | Production environment overrides `timeout` |
| Merge lists by concatenation | Potentially yes | Order of plugins or middleware |
| Merge sets | Usually no for pure sets | Unordered feature flags |
| Pick value by priority | Yes per priority policy | command line > environment > file |

Document precedence explicitly across command line, environment, config files, and defaults. Never let file loading order become an undocumented rule.

## 17. Middleware and Interceptors Are Ordered Chains

Middleware typically wraps the next call. Order can affect both requests and responses:

~~~text
Request
  -> Authentication
  -> Authorization
  -> Rate limiting
  -> Handler
  -> Response
~~~

Authentication usually runs before authorization because authorization needs the authenticated principal. Rate limiting may need to run before or after authentication depending on whether limits key on IP, API key, or user identity.

This is a pipeline with explicit dependencies and semantics. Never sort middleware alphabetically when components have business relationships.

## 18. Testing Independence and Ordering

Testing should not merely confirm one valid example. Test the properties underpinning composition.

### 18.1. Checking Invariance Under Predicate Reordering

For pure predicates, check:

~~~java
assertEquals(
        p.test(input) && q.test(input),
        q.test(input) && p.test(input)
);
~~~

This is a useful property test across many inputs. In real code, use the same snapshot and avoid calling predicates whose data sources change between the two sides.

### 18.2. Checking Ordered Transformations

For two transformations, create fixtures where swapping order produces a different outcome. Tests should verify the pipeline executes in the defined dependency order.

For instance, discount-then-tax must assert against the expected total under post-discount tax policy.

### 18.3. Checking DAGs

Useful checks:

- every dependency points to an existing node;
- no cycles exist if the workflow requires a DAG;
- each step has its required inputs supplied;
- consumer steps run only after dependencies complete;
- independent branches can execute in parallel;
- aggregated outcomes do not depend on completion order.

### 18.4. Checking Side Effects

Use fake repositories or spy services to confirm validation predicates write no data. For side-effecting actions, assert invocation counts, ordering, and triggering conditions.

### 18.5. Checking Determinism

Run the same input repeatedly with the same context and compare outputs. If outputs vary, check clocks, randomness, shared state, collection ordering, and external data sources.

## 19. Diagnosing Unexpected Order Dependence

When swapping two rules changes the outcome, investigate systematically:

1. Does one rule mutate the input or a shared object?
2. Does one rule read a clock, random source, or external state?
3. Did short-circuiting prevent one rule from running?
4. Did one rule throw an exception before the other?
5. Does the later rule read a value produced by the earlier rule?
6. Do multiple rules write the same field or trigger the same action?
7. Does a collection or engine fail to preserve encounter order?
8. Is there a race condition or differing transaction snapshots?

Logging rule IDs, input snapshots, outputs, dependencies, and effects helps reproduce bugs. Avoid logging merely "rule A ran before rule B" without recording the data state each observed.

## 20. Comprehensive Example: Order Acceptance Decision

We split the process into two groups.

### Group A: Independent Conditions

- `hasCustomer`: has a customer ID;
- `hasItems`: has at least one item;
- `quantitiesArePositive`: every quantity is greater than 0;
- `addressIsServed`: address is inside a served region;
- `withinOrderLimit`: total quantity is within limits.

These predicates read the same immutable `OrderDraft` and return Booleans or structured errors. They can be combined into a specification:

~~~java
Predicate<OrderDraft> structurallyValid =
        hasCustomer
                .and(hasItems)
                .and(quantitiesArePositive);

Predicate<OrderDraft> serviceable =
        addressIsServed.and(withinOrderLimit);

Predicate<OrderDraft> canProceed =
        structurallyValid.and(serviceable);
~~~

If all errors must be reported, run each rule and gather `ValidationError` instances, then decide acceptance or rejection.

### Group B: Dependent Steps

~~~text
Normalize product codes
  -> Resolve product records
  -> Load current prices
  -> Apply promotion policy
  -> Calculate tax
  -> Persist order
  -> Publish OrderCreated
~~~

These steps have clear dependencies:

- resolve requires normalized codes;
- load prices requires resolved products;
- promotion requires prices and customer context;
- tax requires taxable amount after promotion;
- persist requires the fully computed order;
- publish happens only after persistence succeeds under the chosen transactional mechanism.

### 20.1. Separating Decision from Action

Create an immutable decision:

~~~java
record OrderDecision(
        boolean accepted,
        List<ValidationError> errors) {
}
~~~

Once decided `accepted`, an application service performs persistence and publishing. Thus, checking conditions can be re-run or tested without emitting events or writing data.

### 20.2. Note on Transactions and Publishing

Persisting and then directly publishing risks database commit succeeding while publish fails. If consistency guarantees are needed, use an outbox or appropriate transactional mechanism. This is a system-level dependency; it cannot be solved merely by placing two predicates inside an AND.

## 21. Common Design Pitfalls

- **Treating every rule as a predicate:** some rules actually mutate state or call services.
- **Putting side effects inside validation:** calling `isValid` can send requests or write data.
- **Relying on written order in AND/OR:** short-circuiting and engines can change evaluation order.
- **Relying on written order in WHERE:** SQL optimizers pick their own execution plans.
- **Using OR instead of priority:** OR only states that a branch suffices, not which branch wins.
- **Swapping transformation order:** changes semantics such as discounts vs. taxes.
- **Sharing mutable objects:** later rules see mutations made by earlier rules.
- **Letting rules overwrite the same field:** outcomes depend on agenda or registration order.
- **Omitting dependency declarations:** workflows run in accidental order.
- **Using `must-run-after` instead of data dependencies:** ordering alone does not ensure outputs are passed properly.
- **Assuming parallel streams preserve completion order:** threads can finish in any order.
- **Unstable error ordering:** validation output shifts across runs.
- **Ignoring NULL in SQL:** UNKNOWN is not FALSE.
- **Reading clocks or random values in predicates:** identical data can yield different results.

## 22. Composition Design Workflow

When adding a new rule, follow this sequence:

1. Determine whether it is a predicate, constraint, transformation, or effect.
2. Specify input and output types clearly.
3. Determine whether the rule is pure and deterministic.
4. List data the rule reads and state the rule writes.
5. If it is an independent predicate, combine using AND/OR/NOT and decide between short-circuiting or collecting all errors.
6. If it is a transformation, declare which step requires which step's output.
7. If multiple steps are independent, represent them as parallel branches in a DAG.
8. If multiple rules emit decisions, define a resolver and conflict policy.
9. Place side effects in a separate execution step with explicit conditions.
10. Test commutativity for predicates and ordering for transformations.

~~~mermaid
flowchart TD
    A["New rule"] --> B{"Rule type?"}
    B -->|"Predicate / constraint"| C{"Pure and same input snapshot?"}
    C -->|"Yes"| D["Compose with AND / OR / NOT"]
    C -->|"No"| E["Make context and effects explicit"]
    B -->|"Transformation / effect"| F["Declare input-output dependency"]
    F --> G["Build dependency DAG"]
    D --> H["Test logical properties"]
    E --> H
    G --> I["Test ordering and effects"]
~~~

## 23. Self-Check Exercises

### Exercise 1: Independent Predicates

A request requires checking valid email, non-empty name, and age greater than or equal to 18. Write three pure predicates and combine them with AND. What conditions permit reordering them?

### Exercise 2: Short-Circuiting

Two predicates `hasPermission` and `loadProfileAndCheck` are combined with `and`. If the second predicate queries the database, what happens when the first returns false? Redesign to separate querying from pure conditions.

### Exercise 3: SQL Optimizer

A query has multiple `WHERE` conditions. Explain why you cannot rely on the written order of conditions to ensure a type cast runs only after bad rows are filtered out.

### Exercise 4: Stream Ordering

Compare the results of `sorted().limit(10)` and `limit(10).sorted()`. State the conditions for swapping two `filter` operations without changing the outcome.

### Exercise 5: Non-Commutative Transformations

A system applies a 10% discount and an 8% tax. Compute both orders on the same base price and explain which order is right under each tax policy.

### Exercise 6: DAG

A process needs to parse, normalize, resolve customer, resolve product, and calculate price. Draw a dependency graph, indicate which steps can run in parallel, and state the conditions for doing so.

### Exercise 7: Rule Conflicts

Two rules propose different shipping fees. Define a priority scheme or conflict resolver so the outcome does not depend on activation order.

### Exercise 8: Testing

Design a property test verifying commutativity of two pure predicates and a test verifying ordering of a transformation pipeline.

## 24. Key Takeaways

Rules that can compose independently are usually pure predicates: they read the same snapshot, mutate no data, produce no side effects, and do not depend on each other's outputs. They can be combined with AND, OR, and NOT; logically, composition is commutative and associative. However, short-circuiting, exceptions, SQL NULL, and impure functions can make evaluation order observable.

Rules that depend on order are usually transformations or effects: a later step needs data or state produced by an earlier step. Express precedence relationships as pipelines or DAGs, explicitly identify independent branches, priority policies, and conflict handling. Separating predicates from actions, clarifying inputs/outputs, and testing both logical properties and dependencies make composition easy to optimize while preserving business semantics.
