# Meaning of Constructs

In a Domain-Specific Language (DSL), every syntactic construct must have a well-defined meaning. A keyword, declaration, expression, statement, or block is not merely a valid sequence of characters; it must express a concept, a value, a decision, or an action in the domain the DSL serves. The part of the language definition that specifies those meanings is called **semantics**.

Understanding the meaning of constructs helps DSL designers avoid situations where syntax looks clear on the surface yet produces unpredictable results at runtime. It also helps authors know which data a construct affects, in what scope, in what order, and under what constraints.

## 1. Syntactic Structure and Its Meaning

Syntactic structure describes how DSL elements combine into a valid program. Semantics answers the question: **what does that valid structure mean?**

For example, a DSL may allow the declaration:

```text
entity Customer {
    name: String
    email: EmailAddress
}
```

The syntax tells us there is an `entity` declaration named `Customer` with two properties inside the block. Yet for the program to understand this declaration, the language must also define:

- What concept does `entity` create in the domain model?
- Does `Customer` become a data type that can be referenced elsewhere?
- Are `name` and `email` required or optional properties?
- Where is the `EmailAddress` type defined and which values are valid?
- Must property names be unique within the entity?
- Does this declaration solely describe a data structure or also generate a storage table?

These answers belong to the DSL's semantics and static rules. They must be explicitly specified rather than left for each tool to infer on its own.

### 1.1. Valid Syntax Does Not Guarantee Valid Meaning

Consider the expression:

```text
order.total >= 1_000_000
```

The parser can verify that the expression has the form of a comparison between a property access and a numeric literal. However, the expression is meaningful only if `order` is defined, `total` exists on the type of `order`, and the type of `total` is comparable with the right-hand value under DSL rules.

Conversely, the expression:

```text
order.deliveryDate >= 1_000_000
```

may be syntactically valid yet semantically invalid if `deliveryDate` is a date and the DSL does not define comparing a date with an integer.

Therefore, at least two questions must be distinguished:

1. **Is it parseable?** Do the tokens form a structure permitted by the grammar?
2. **Is it meaningfully valid?** Do names, types, scopes, and domain rules allow that construct?

## 2. What Does Semantics Describe?

The semantics of a construct can specify several distinct aspects:

- **Subject described:** which entity, property, event, rule, query, or process the construct addresses.
- **Produced value:** whether an expression returns a Boolean, monetary amount, date-time, string, or another domain value.
- **Effects:** whether a statement mutates state, creates records, sends notifications, or invokes a service.
- **Scope:** which names and variables can be used inside the construct.
- **Order:** in what order subparts are evaluated; whether there is branching, looping, or short-circuiting.
- **Validity conditions:** which types, value domains, permissions, and constraints must be satisfied.
- **Errors:** what happens when data is missing, references do not exist, or operations fail.
- **Lifecycle:** whether the construct takes effect at compile time, at runtime, within a transaction, or over a specific time window.

Not every construct needs all of these aspects. However, any aspect that influences outcomes must be defined clearly enough for users and tools to share the same understanding.

## 3. Meaning of Common Construct Categories

Different DSLs may use different keywords, yet many languages share similar construct categories.

### 3.1. Declarations

A declaration introduces a new name or element into the DSL's model. Example:

```text
entity Order {
    orderId: OrderId
    total: Money
}
```

The semantics of an `entity` declaration might specify that:

- `Order` is a domain type or concept.
- Properties `orderId` and `total` belong to that type.
- Property names must be unique within the entity scope.
- Property types must be defined or resolvable.
- An entity can be referenced from rules, queries, or workflows.

Declarations typically populate a symbol table, schema, or domain model. They do not necessarily create a data record the moment the program is parsed.

### 3.2. Expressions

An expression is a construct evaluated to produce a value or result. Examples:

```text
order.total * 0.1
order.status == PAID
customer.region in ["north", "central"]
```

Semantics must specify the result type, operator evaluation rules, computation order, and missing-data handling. For example, `order.status == PAID` may return a Boolean; if `status` has no value, the DSL must specify whether the result is `false`, `unknown`, or an error.

### 3.3. Statements or Actions

A statement typically describes an action or state change:

```text
shipping.fee = 0
notifyCustomer(order)
reserveInventory(order.lines)
```

Semantics must define which object the action affects, whether it is allowed in the current context, whether it produces side effects, and how errors are handled. An assignment might mutate in-memory state, persist to storage, or merely construct an action descriptor for deferred execution; those approaches carry very different meanings.

### 3.4. Blocks

A block groups multiple constructs into a single unit:

```text
if order.isPaid {
    reserveInventory(order)
    createShipment(order)
}
```

A block can define name scoping, execution order, transaction boundaries, or a unit of processing. The DSL must clarify whether statements inside the block execute sequentially or may run in parallel, and what happens if one statement fails.

### 3.5. Rules

A rule typically pairs a condition with an action:

```text
rule freeShipping {
    when order.total >= 1_000_000
    then shipping.fee = 0
}
```

Semantics must define when the rule is evaluated, which state the condition reads, whether the action executes immediately, whether the rule can fire multiple times, and how multiple matching rules are handled.

### 3.6. Queries

A query describes data to retrieve or transform:

```text
query highValueOrders {
    from Order
    where total >= 1_000_000
    select orderId, total
}
```

Semantics must specify data sources, filtering, ordering, projection, missing-value handling, and whether queries have side effects. A query may declare the desired outcome while letting the engine choose an execution plan.

### 3.7. Workflows or Processes

A workflow describes steps and transition relationships:

```text
workflow fulfillOrder {
    step validateOrder
    step checkPayment
    step prepareShipment
    step dispatchShipment
}
```

Semantics must clarify whether steps run sequentially or conditionally, how state is persisted between steps, and behavior for retries, timeouts, compensation, and recovery when a step fails.

## 4. Static Semantics and Dynamic Semantics

A construct can be validated before execution and also carry meaning at execution time. These two aspects are commonly called static semantics and dynamic semantics.

### 4.1. Static Semantics

Static semantics prescribes the conditions a program must satisfy before being accepted or executed. For example:

- Names must be declared before being referenced according to scoping rules.
- Properties must exist on the object's type.
- The condition of `when` must have type `Boolean`.
- Monetary addition is valid only with compatible types and units.
- An action must be permitted within the current rule kind.
- Literal values must fall within valid domains.

Example:

```text
when order.total >= "one million"
```

The expression may be syntactically valid, yet statically invalid if `total` is `Money`, the right-hand side is `String`, and the DSL has no corresponding comparison operator.

### 4.2. Dynamic Semantics

Dynamic semantics describes what happens when a construct is evaluated or executed. For example, given:

```text
if order.isPaid {
    createShipment(order)
}
```

Dynamic semantics may specify:

1. Evaluate `order.isPaid` in the current state.
2. If the result is `true`, execute `createShipment(order)`.
3. If the result is `false`, skip the block.
4. If the value is indeterminate or data access fails, handle per the defined policy.

Static and dynamic semantics complement each other. Static checks catch bugs before execution; dynamic semantics governs actual runtime behavior.

## 5. Context and Environment When Interpreting Constructs

The meaning of a construct often depends on context. The same identifier `status` can mean order status, payment status, or shipping status depending on the object and scope.

### 5.1. Scope and Name Resolution

Scope determines which names can be referenced at a given location. Example:

```text
entity Order {
    status: OrderStatus
}

entity Payment {
    status: PaymentStatus
}
```

In `order.status`, the name `status` is interpreted relative to `Order`; in `payment.status`, it is interpreted relative to `Payment`. Member-access semantics must depend on the receiver's type, not just the final identifier name.

If the DSL supports local variables, parameters, aliases, or imports, name resolution and conflict-handling rules must be defined. Whether a name declared in an inner scope shadows an outer-scope name must also be specified.

### 5.2. Environment and Runtime State

When evaluating expressions, an interpreter typically needs an environment mapping names to values or symbols. When executing actions, it also needs the domain state at runtime.

We can distinguish:

- **Environment:** maps variable names or symbols to the values, types, or objects they represent.
- **Store/state:** data that can change during execution, such as order status, inventory counts, or shipping fees.
- **Context:** supplemental information such as current user, timestamp, tenant, permissions, or transaction.

The meaning of `order.total` depends on the `order` object in the environment; the value it returns depends on the order's state; whether the property can be read or modified may depend on context and permissions.

### 5.3. Scope Is Not Data Lifecycle

A variable may be in a rule's scope while the value it references is fetched from system state at a different moment. The DSL must clarify whether data is snapshotted at declaration time, evaluation time, or action-execution time.

This is especially important for deferred rules, long-running workflows, or callbacks stored for later execution. If values can change between declaration and execution, outcomes depend on snapshot semantics versus live-state semantics.

## 6. Ways to Specify the Meaning of Constructs

There are multiple methods for describing semantics. A DSL project may combine them depending on complexity and verification needs.

### 6.1. Structured Natural-Language Descriptions

For a small DSL, each construct can be documented using a uniform template:

| Field | Content to Define |
|---|---|
| Construct | Name and syntactic form |
| Purpose | Domain concept or task the construct expresses |
| Validity conditions | Types, names, scope, and constraints to satisfy |
| Inputs | Data or context used |
| Result | Value, state, or structure produced |
| Side effects | Data mutations, service calls, or logging if any |
| Order | How subparts evaluate and interact with other constructs |
| Errors | Error conditions and handling |

For instance, the `when` specification might state: "The expression after `when` must have type `Boolean`. When the rule is evaluated, the condition is computed in the context of the target object. If the result is `true`, the action part is selected for execution according to the rule engine's policy."

### 6.2. Operational Semantics

Operational semantics describes meaning via execution steps or state transitions. It works well when evaluation sequence needs to be expressed explicitly.

Example with a conditional construct:

```text
if condition {
    actionA
} else {
    actionB
}
```

Can be described as:

1. Evaluate `condition` in the current environment.
2. If the result is `true`, proceed to execute `actionA`.
3. If the result is `false`, proceed to execute `actionB`.
4. If the condition does not yield a valid `Boolean`, raise an error per runtime rules.

For workflows or rule engines, semantics can be described using a state transition system: each step takes the current state and produces the next state.

### 6.3. Denotational Semantics

Denotational semantics assigns each construct a mathematical meaning or a function from inputs to outputs. For instance, a Boolean expression can be understood as a function from an environment to a Boolean value:

\[
\llbracket e \rrbracket : Environment \rightarrow Boolean
\]

For numeric expressions:

\[
\llbracket e \rrbracket : Environment \rightarrow Number
\]

The notation `⟦e⟧` reads as "the meaning of expression `e`". This representation separates syntactic text from the value the construct denotes. For constructs with side effects, the result domain can include new states or effects.

### 6.4. Axiomatic Semantics

Axiomatic semantics describes preconditions and postconditions before and after a construct runs, usually using logic and inference rules. One notation is the Hoare triple:

\[
\{P\}\ C\ \{Q\}
\]

Where `P` is the precondition, `C` is the statement or program, and `Q` is the postcondition. Example:

```text
{ balance >= 100 }
withdraw(100)
{ balance_after = balance_before - 100 }
```

This specification style is useful when a DSL describes actions with critical constraints, such as transactions, authorization, or data processing. It clarifies what must hold beforehand and what is guaranteed afterward.

## 7. Example: Defining the Meaning of a Rule

Suppose a DSL describes a free-shipping policy:

```text
rule freeShipping {
    when order.total >= 1_000_000
         and order.status == PAID
    then shipping.fee = 0
}
```

For this construct to have complete meaning, the specification must explain its parts.

| Component | Meaning |
|---|---|
| `rule freeShipping` | Declares a rule named `freeShipping` within the module or rule-set scope |
| `when` | Begins the condition expression; the expression must return `Boolean` |
| `order.total >= 1_000_000` | Compares the order total against a one-million threshold in the defined currency unit |
| `and` | Both conditions must hold; operand evaluation order and short-circuiting follow DSL rules |
| `order.status == PAID` | Checks whether the order status equals the enum value `PAID` |
| `then` | Begins the action executed when the condition is satisfied |
| `shipping.fee = 0` | Sets shipping fee to `0` in the order's shipping object/context |

Semantic decisions still requiring explicit specification:

- Is `order.total` pre-tax, post-tax, or post-discount?
- Is `1_000_000` interpreted as VND or taken from the order's currency?
- Is the rule evaluated once when the order is created or whenever status changes?
- If shipping fees have already been calculated or paid, is setting `0` allowed?
- If multiple rules modify `shipping.fee`, which rule takes priority?
- Is the action persisted in the same transaction as the order status change?

These questions show that semantics is more than explaining keywords. It also determines a construct's impact within the domain model and lifecycle.

## 8. Meaning of Evaluation Order

When a construct contains multiple subparts, the DSL must define which part evaluates first and which parts may be skipped.

### 8.1. Operator Order

The expression:

```text
A or B and C
```

may mean `A or (B and C)` if `and` has higher precedence than `or`. If the DSL does not specify precedence, users may interpret it differently. One can require parentheses or publish a precedence table.

### 8.2. Short-Circuiting

For `A and B`, the DSL can specify skipping `B` when `A` is already `false`. For `A or B`, it can skip `B` when `A` is already `true`.

Short-circuiting affects side effects and errors. If `B` calls a service or accesses data that can fail, whether `B` is evaluated creates an observable difference.

### 8.3. Statement Order Within a Block

In a sequential block, a later statement typically observes mutations made by earlier statements. If the DSL allows parallel execution, dependency relationships and conflict resolution must be defined.

### 8.4. Rule Declaration Order

If multiple rules match, one can use declaration order, explicit priority, rule groups, or a conflict-resolution mechanism. Any approach works provided it is defined and does not depend on the unstable iteration order of an internal data structure.

## 9. Meaning of Data Types and Values

Data types do not merely restrict storage formats; they determine which operations and constructs are meaningful.

### 9.1. Types Determine Valid Operations

Examples:

| Expression | Possible Meaning |
|---|---|
| `Money + Money` | Adds two monetary amounts with compatible currencies |
| `Date + Integer` | Adds days if the DSL defines this operation |
| `String + String` | Concatenates strings if the DSL permits it |
| `OrderStatus == PAID` | Compares enum values |
| `Money > Date` | Invalid because the two types have no meaningful ordering relation |

Semantics must state which type conversions are allowed, which require explicit conversion, and which cases raise errors.

### 9.2. Missing Values and Null

A missing value can carry multiple meanings: unknown, unprovided, not applicable, or explicitly empty. The DSL must decide how expressions handle those states.

For example, if `customer.email` has not been provided, `customer.email == "a@example.com"` might:

- Return `false` under two-valued logic with specific `null` rules.
- Return `unknown` under three-valued logic.
- Raise an error if `email` is a required property.

No single option suits every DSL. What matters is that logical operators and conditions consistently apply the same missing-value model.

### 9.3. Units and Value Domains

The value `100` might mean 100 VND, 100 kilograms, or 100 percent. If the DSL does not represent units, comparisons or arithmetic can yield wrong results even though the underlying storage type is numeric.

Domain types like `Money`, `Duration`, `Distance`, or unit metadata help define valid operations. Semantics must define conversions, rounding, and out-of-range handling.

## 10. Meaning of Errors and Failure Behavior

A complete semantic specification must also clarify what happens when a construct cannot produce a normal outcome.

Common error categories:

- **Parse errors:** construct does not conform to the grammar.
- **Name resolution errors:** name or property does not exist in scope.
- **Type errors:** operator or function does not apply to the received types.
- **Domain constraint errors:** value or state violates business rules.
- **Permission errors:** current actor is unauthorized to execute the action.
- **Runtime errors:** data source unavailable, timeout, division by zero, or external service failure.

The DSL must specify which errors are caught statically and which can only be discovered at runtime. If an error occurs inside a multi-action block, does the system roll back, continue, skip, or transfer to an error-handling branch?

Transaction example:

```text
transaction {
    reserveInventory(order)
    chargePayment(order)
    createShipment(order)
}
```

The semantics of `transaction` must clarify atomicity scope, which operations can roll back, how to handle external effects already created by the payment service, and compensation mechanisms if full undo is impossible.

## 11. Meaning of Constructs Across DSL Categories

### 11.1. Data Query DSLs

In query DSLs, `select`, `from`, `where`, `join`, and `groupBy` require consistent semantics regarding datasets, result counts, duplicates, ordering, and `null`.

For instance, `where condition` may retain only rows where the condition evaluates to `true`. If a condition returns `unknown`, the DSL must specify whether the row is excluded. Without `orderBy`, whether result ordering is deterministic must also be stated.

### 11.2. Configuration DSLs

In configuration DSLs, declarations normally describe desired state. Example:

```text
service api {
    replicas = 3
    region = "ap-southeast-1"
}
```

Semantics may state that the system must maintain three service replicas in the chosen region. However, desired configuration must be distinguished from actual execution: declarations may be used to generate a deployment plan rather than immediately launching services when the parser reads the file.

### 11.3. Workflow DSLs

In workflow DSLs, `step`, `dependsOn`, `retry`, `timeout`, and `onFailure` require exact meanings. For example, does `retry 3` mean three total attempts or three retries after the initial attempt? Is `timeout 30s` measured from queuing or from step start? Such distinctions directly impact behavior.

### 11.4. Policy and Rule DSLs

In policy DSLs, `permit`, `deny`, `priority`, `when`, or `unless` must define how multiple rules combine, defaults when no rule matches, and precedence when rules conflict. In particular, access-control policies require safe, auditable default behavior.

## 12. Modeling Semantics in ASTs and Semantic Models

A parser typically produces an AST describing syntactic structure. Afterward, a semantic analyzer can attach information representing resolved meaning.

For example, the node:

```text
MemberAccess(Identifier("order"), "total")
```

can be enriched with:

- The symbol `order` refers to.
- The type of `order` (`Order`).
- The property `total` resolved to a concrete symbol.
- The result type (`Money`).
- Property read-access rules if the DSL enforces access control.

This information can be stored as annotations on the AST or in a separate semantic model. Separating it prevents the syntactic AST from being tightly coupled to a single analysis pass, while supporting multiple backends or contexts.

### 12.1. The AST Describes Form; the Semantic Model Describes Resolved Bindings

The AST can preserve names exactly as written by the user. The semantic model links those names to their corresponding declarations and types. An interpreter or code generator then uses the resolved bindings instead of re-searching names.

### 12.2. A Construct May Have Context-Dependent Semantics

The same property-access node can carry different meaning depending on context. `currentUser.role` in an authorization rule is authentication/authorization data; `order.status` in a shipping rule is business state. The semantic analyzer must know valid contexts and restrict operations for each data category.

## 13. How to Write a Semantic Specification for a DSL

To prevent differing interpretations, the design team can build a semantics table for each construct.

Example for the `when` construct:

| Property | Illustrative Specification |
|---|---|
| Syntax | `when <BooleanExpression>` |
| Valid positions | Inside a `rule` declaration |
| Required type | Expression must have type `Boolean` |
| Context | Access to variables and properties in the rule's context |
| Evaluation timing | When the rule engine evaluates the rule on an object |
| `true` outcome | Selects the rule's action part |
| `false` outcome | Does not execute the rule's action |
| `unknown` outcome | Follows the published null/unknown policy |
| Runtime error | Converts to a diagnostic or error state per execution contract |

For each construct, document:

1. Syntactic form and examples.
2. Permitted positions or contexts.
3. Static conditions on names, types, and constraints.
4. Meaning of the result or effect.
5. Evaluation order and interaction with other constructs.
6. Behavior on missing data, errors, and exceptions.
7. Limits on permissions, resources, and side effects.

Specifications should include both valid and invalid examples. A general sentence is usually insufficient to clarify edge cases.

## 14. Determinism and Predictability

A good DSL should produce predictable results given the same inputs and context, unless the language intentionally supports time, randomness, or external state.

Questions to clarify:

- Does execution order depend on declaration order?
- Are two actions permitted to mutate the same property?
- If two rules conflict, how does the system resolve it?
- Does a query without `orderBy` guarantee result ordering?
- Are functions allowed to read clocks, random numbers, or global state?
- Can the same rule be evaluated multiple times with different outcomes?

If semantics depends on external factors, state those factors clearly and specify how to control them in tests or audits. For instance, a rule using the current time should accept an injected clock or timestamp in its context so outcomes are reproducible.

## 15. Mistakes When Defining Construct Meaning

| Mistake | Consequence | Remedy |
|---|---|---|
| Describing only the grammar | Constructs are syntactically valid yet behavior is unclear | Write both static and dynamic semantics |
| Using the same keyword for unrelated meanings | Users struggle to predict outcomes | Split constructs or define context clearly |
| Not specifying scope | Names can be interpreted inconsistently | Specify name resolution and shadowing |
| Not defining evaluation order | Outcomes depend on implementation | Specify precedence, evaluation order, and short-circuiting |
| Ignoring `null` or missing values | Rules yield inconsistent results | Define a missing-value model and corresponding logic |
| Not describing side effects | Users do not know if a construct mutates data | Specify reads/writes, transactions, and side effects |
| Not defining errors | Tools handle failures differently | Categorize errors and specify detection timing |
| Keeping semantics only in code | Documentation and implementation drift apart | Maintain specifications and conformance tests |

## 16. Testing Semantics

Semantics must be verified with test cases demonstrating both valid results and edge behaviors.

### 16.1. Testing Valid and Invalid Constructs

Verify that the parser and semantic analyzer accept valid constructs and reject type mismatches, nonexistent names, or invalid context usages.

### 16.2. Testing Execution Outcomes

For each expression or rule, prepare input contexts and specify expected outcomes. For example, a free-shipping rule must be tested with orders below, equal to, and above the threshold; paid and unpaid statuses; and fees already applied versus unapplied.

### 16.3. Testing Order and Side Effects

Verify short-circuiting, action ordering, retries, rollbacks, and cases where multiple rules match. Mocks or event logs can observe invocation order.

### 16.4. Testing Equivalence Across Implementations

If a DSL has both an interpreter and a code generator, the same program should produce equivalent results across supported backends. A shared semantic test suite helps uncover discrepancies between execution engines.

### 16.5. Property-Based Testing

For expression constructs, generate many valid ASTs and check defined invariants. For example, evaluating an expression after serializing and re-parsing should preserve semantics if the serialization format is designed to be semantics-preserving.

## 17. Conclusion

The meaning of constructs is the semantic layer specifying what a declaration, expression, statement, block, rule, query, or workflow actually expresses and affects. Syntax determines which constructs are validly written; semantics determines what those constructs reference, what values they produce, what state they mutate, and under which conditions they are processed.

For a DSL to be easy to learn and reliable, every construct needs clear rules on types, scope, context, evaluation order, side effects, missing values, and errors. These rules can be described via structured natural language, operational semantics, denotational semantics, or axiomatic semantics, and verified with a shared test suite.

A DSL construct is truly useful only when authors, parsers, semantic analyzers, interpreters, compilers, and tooling all interpret it with the exact same defined meaning.
