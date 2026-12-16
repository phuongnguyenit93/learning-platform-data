# Choosing Expressiveness Bounds to Support Verification and Optimization

A DSL (Domain-Specific Language) is typically created so users can describe a specific class of problems: querying data, defining policies, checking conditions, building pipelines, or declaring desired states. When designing a DSL, the crucial question is not only "what can users write?" but also "what can the engine reliably understand, verify, bound, and optimize?"

The broader a language's expressiveness, the more algorithms and edge cases it can describe. Yet if a DSL allows arbitrary code execution, file reading, network access, global state mutation, or unbounded loops, the engine struggles to predict runtime, prove transformations safe, and isolate side effects.

Conversely, a DSL with clearly bounded syntax and semantics enables the engine to:

- Analyze syntax and types before running.
- Detect nonexistent fields, functions, or resources.
- Detect certain contradictions and circular dependencies.
- Estimate or cap execution costs.
- Normalize expressions and build execution plans.
- Push conditions down to databases or parallelize work.
- Produce diagnostics tied to source locations.
- Execute within a controlled set of capabilities.

Limiting expressiveness is not about making a DSL arbitrarily weak. It is how you establish a clear contract the engine can guarantee. A good DSL lets users express what the domain genuinely needs while keeping everything else verifiable and safe to run.

## 1. What Is Expressiveness?

Expressiveness describes the ideas, computations, and behaviors a language allows its authors to describe.

A general-purpose language such as Java or Python can express:

- Algorithms with loops and recursion.
- Arbitrary data structures.
- Side effects and state mutation.
- Arbitrary library or service calls.
- Flexible control flow.
- Environment-dependent operations.

A query DSL might allow only:

~~~text
select fields
from source
where predicate
order by key
limit count
~~~

This DSL does not need to support every algorithm. It focuses on querying and exposes operational structure so the engine can analyze and optimize it.

### 1.1. Expressiveness Is Not Simply Keyword Count

A DSL with many keywords is not necessarily expressive in the right way. What matters is whether users can describe domain concepts accurately using clear structures.

For example, in a pricing DSL, the expression:

~~~text
price = unitPrice * quantity - discount
~~~

can be far more suitable than asking users to write a long general-purpose script with temporary variables, loops, and mutation statements.

Conversely, if pricing policies have complex rules for tax brackets, currencies, rounding, and effective dates, an overly simplistic DSL may fail to express required semantics. In that case, expand thoughtfully or delegate complex logic to registered domain functions.

### 1.2. Three Questions When Choosing Expressiveness Level

1. **What do users need to describe?** Queries, conditions, workflows, policies, or general actions?
2. **What must the engine guarantee?** Valid types, zero side effects, bounded runtime, optimizability, or reproducibility?
3. **What must stay outside the DSL?** Network calls, file access, transactions, authentication, secret management, or specialized algorithms?

Answering these three questions before designing the grammar reduces the risk of accidentally creating a general-purpose language lacking a clear execution contract.

## 2. A Design Spectrum from Configuration to General-Purpose Code

DSLs can be viewed along a spectrum of increasing expressiveness:

~~~text
Fixed schema configuration
          |
          v
Expressions and predicates
          |
          v
Rules and constraints
          |
          v
Pipelines and workflows
          |
          v
General-purpose embedded code
~~~

Each step increases descriptive power, while also increasing the number of questions the engine must resolve.

| Level | Example capabilities | Verifiability | Descriptive power |
|---|---|---|---|
| Fixed schema configuration | Choose replicas, timeouts, feature flags | High | Narrow |
| Expression DSL | Arithmetic, comparisons, Boolean logic | High if pure | Medium |
| Rule/constraint DSL | Facts, conditions, constraints | Depends on solver | Broad within domain |
| Pipeline DSL | Chain processing steps | Depends on stage semantics | Broader |
| Workflow DSL | Branching, retries, waits, compensation | More complex | Very broad |
| Embedded general-purpose code | Arbitrary calls, loops, I/O | Hard to bound | Very broad |

No level suits every situation. Fixed schema configuration fits when users only pick values. Expression DSLs fit when analyzable expressions are needed. Workflow DSLs represent time, state, and side effects, requiring a clearer runtime model.

### 2.1. Use a Narrow DSL When the Problem Has Stable Structure

For example, an authorization policy can be described with:

~~~text
allow when
    subject.department == resource.department
    and subject.clearance >= resource.requiredClearance
~~~

Users do not need loops, thread creation, or sockets. The engine simply reads properties, compares values, and combines Booleans.

### 2.2. Use a General-Purpose Language for Custom Algorithms

If users need custom optimization algorithms, complex data structures, or multi-system integration, a narrow DSL often spawns hard-to-control escape hatches.

Keep such algorithms inside plugins or services developed in a general-purpose language, while letting the DSL reference that capability through a typed, strictly bounded contract.

## 3. What Benefits Come from Limiting Expressiveness?

A bounded DSL can offer guarantees that general-purpose languages struggle to provide.

### 3.1. Easier Static Verification

If the DSL only allows expressions over a known schema, the compiler can check:

- Whether fields exist.
- Whether operand types are compatible.
- Whether functions are permitted to be called.
- Whether the result type fits the usage site.
- Whether expressions reference undeclared variables.

Example:

~~~text
order.total > 0
and order.status == "PAID"
~~~

If the `Order` schema lacks `status` or `total` is not a monetary type, errors can be reported before the query executes.

### 3.2. Easier Semantic Reasoning

If a DSL has no mutation, arbitrary loops, or hidden I/O, the same expression with the same input produces the same outcome.

This allows the engine to treat expressions as analyzable values rather than black-box code that might do anything.

### 3.3. Easier Optimization

The engine can recognize:

~~~text
status == "PAID" and total > 0
~~~

as a data predicate, then translate it into a SQL `WHERE` clause or an index lookup.

If an expression could call any arbitrary method, the engine would not know whether the method is pure, reads external state, or can safely be skipped.

### 3.4. Easier Resource Bounding

A DSL can enforce:

- AST depth limits.
- Node count limits per expression.
- Function invocation count limits.
- Row or byte read limits.
- Time and memory budgets.
- Output size limits.

These limits are difficult to enforce accurately if a DSL allows arbitrary loops, recursion, or native code.

### 3.5. Better Diagnostics

A structured AST enables error messages like:

~~~text
Field customer.tier not found.
Path: policy.rules[2].condition
Hint: valid fields are customer.level, customer.segment.
~~~

Evaluated general-purpose code often reports runtime errors deep inside a call stack with no link to domain concepts.

## 4. Small Grammars Make Parsers and Tooling Easier to Understand

Grammar specifies which text structures are accepted. An expression DSL can begin with a small grammar:

~~~ebnf
expression  = orExpr ;
orExpr      = andExpr, { "or", andExpr } ;
andExpr     = compareExpr, { "and", compareExpr } ;
compareExpr = additiveExpr, [ comparator, additiveExpr ] ;
additiveExpr = primary, { ("+" | "-"), primary } ;
primary     = literal
            | fieldPath
            | "(", expression, ")" ;
comparator  = "==" | "!=" | ">" | ">=" | "<" | "<=" ;
~~~

This grammar intentionally omits:

- Arbitrary class or function declarations.
- Loops.
- Recursion.
- Arbitrary method calls.
- File or network access.
- Global variable mutation.

The parser can build an AST with nodes such as `And`, `Or`, `Compare`, `Add`, `Literal`, and `FieldAccess`.

### 4.1. AST Instead of Direct Text Execution

Example:

~~~text
order.total > 0 and order.status == "PAID"
~~~

can become the tree:

~~~text
             AND
            /   \
          GT     EQ
         / \    /  \
      FIELD  0 FIELD "PAID"
      total       status
~~~

An AST lets the compiler:

- Inspect each node.
- Assign types to expressions.
- Normalize expressions.
- Analyze field dependencies.
- Build execution plans.
- Emit diagnostics with source locations.

Avoid passing DSL strings straight to `eval` as if they were host-language code. A dedicated parser and evaluator restrict syntax and capabilities.

### 4.2. Source Locations Must Be Preserved

Every AST node should carry a source position or span: file, line, column, or offset. When the type checker or optimizer detects an error, it can point directly to the offending expression.

If the compiler transforms the AST repeatedly, maintain mappings back to original nodes so diagnostics do not point to cryptic internal expressions.

## 5. Designing a Type System Suited to the Domain

A DSL should include types capable of expressing domain concepts and blocking nonsensical operations.

| DSL type | Meaning | Typically permitted operations |
|---|---|---|
| `Boolean` | True/false | `and`, `or`, `not` |
| `Integer` | Whole number | `+`, `-`, `*`, comparisons |
| `Decimal` | Exact decimal per policy semantics | `+`, `-`, `*`, `/` with rules |
| `String` | Text | comparisons, `contains`, `prefix` |
| `Date`/`Time` | Instant or calendar date | comparisons, ranges |
| `Money` | Amount with currency | add/subtract same currency, comparisons |
| `Identifier` | Domain identifier | equality, membership |
| `Enum` | Finite set of values | equality, membership |
| `List<T>` | List of `T` elements | `contains`, `count` if supported |
| `Optional<T>` | Potentially missing value | `exists`, `coalesce` per semantics |

Do not treat every value as a `String` or `Number`. `Money` should carry currency; `Duration` differs from `DateTime`; `CustomerId` differs from `OrderId` even if both are stored as strings.

### 5.1. Domain Types Prevent Meaningful Bugs

Example:

~~~text
invoice.amount + invoice.tax
~~~

If both `amount` and `tax` are `Money` in the same currency, addition can be valid. If `tax` is a `Rate` or a different currency, the type checker should require an explicit conversion.

A DSL using generic `Number` types might permit the addition while missing the unit mismatch.

### 5.2. Null and Missing Need Explicit Semantics

The DSL must decide:

- Is a nonexistent field a compile error or a `missing` value?
- Does `null` differ from `missing`?
- Does comparing with `null` return `false`, `unknown`, or an error?
- Do `AND`/`OR` use two-valued or three-valued logic?
- How are `coalesce` or default values written?

Without clear semantics, users misunderstand conditions and optimizers struggle to prove rewrites safe.

### 5.3. Type Inference Should Be Bounded

Inference reduces syntax clutter, yet it must not make result types unpredictable. In business-oriented DSLs, inferring literals and field accesses works well while requiring explicit types at complex boundaries.

Diagnostics should explain expected type, actual type, and error location.

## 6. Restricting Functions and Capabilities

A major source of risk is allowing a DSL to invoke any runtime function.

Instead, the engine can expose an allowlisted function registry:

~~~text
functions:
  - lower(string) -> string
  - startsWith(string, string) -> boolean
  - abs(decimal) -> decimal
  - daysBetween(date, date) -> integer
~~~

Each function carries a contract:

- Name and version.
- Parameter types and return type.
- Purity.
- Determinism.
- Relative cost.
- Possible thrown errors.
- Whether it accesses external resources.
- Whether it is permitted in predicates, projections, or policies.

### 6.1. Pure Functions Are Easier to Analyze

Pure functions have two key traits:

1. Same inputs yield the same output under the same semantics.
2. No observable side effects.

Examples:

~~~text
lower(customer.email)
abs(invoice.balance)
daysBetween(order.createdAt, evaluationDate)
~~~

The first two can be pure if they do not depend on hidden locales or configuration. The third takes `evaluationDate` as an explicit input rather than letting the function read the clock.

### 6.2. Side-Effecting Functions Must Stay Outside Expression DSLs

Functions such as:

~~~text
sendEmail(customer.email)
chargeCard(order.total)
deleteFile(path)
httpGet(url)
~~~

must never appear arbitrarily inside expressions that the engine might reorder, evaluate multiple times, or skip.

If the domain needs side-effecting workflows, model actions as distinct steps with contracts for retries, timeouts, idempotency, and errors. The expression DSL can decide whether conditions are met to trigger an action; the workflow runtime handles executing it.

### 6.3. Never Expose Full Runtime Objects

Avoid granting the DSL access to:

- `ApplicationContext`.
- `ClassLoader`.
- Reflection APIs.
- Arbitrary process environments.
- Arbitrary filesystems.
- Threads or executors.
- Native runtime objects.
- Database connections or transaction managers.

Instead, expose selected data through immutable contexts and a permission-bounded function registry.

## 7. Loops, Recursion, and Termination

Loops and recursion increase expressive power while making analysis substantially harder.

An expression DSL without loops can generally be evaluated in work bounded by AST and input sizes. Allowing arbitrary conditional loops or unbounded recursion makes guaranteeing termination difficult for the engine.

### 7.1. Turing Completeness and Verification Limits

A language powerful enough to simulate a general Turing machine cannot have a universally sound algorithm deciding whether any arbitrary program will halt. That is a fundamental theoretical limit, not a flaw of a particular compiler.

Therefore, if a DSL must guarantee termination or predictable cost, restrict it by:

- Disallowing recursion.
- Disallowing arbitrary loops.
- Allowing `fold`/`map`/`filter` only over bounded collections.
- Limiting input element counts.
- Limiting expression depth.
- Enforcing explicit iteration bounds.
- Limiting function invocation counts.
- Using timeouts and cancellation as runtime safeguards.

### 7.2. Bounded Iteration

Instead of:

~~~text
while condition:
    perform action
~~~

permit:

~~~text
for each item in input.items:
    evaluate item.price > 0
~~~

where `input.items` is a size-bounded collection and the body cannot mutate the collection or spawn new loops.

Or the DSL can provide:

~~~text
take(100, input.items)
~~~

to cap processed elements. Limits must be enforced by the engine, not merely promised in documentation.

### 7.3. Domain Constructs Can Replace General Recursion

If a problem requires tree traversal, the DSL can provide dedicated operators such as `descendants` or depth-limited traversal instead of allowing recursive user functions.

The engine understands traversal structure and can enforce depth limits, visited-node counts, or cycle detection.

### 7.4. Static Bounds Do Not Replace Runtime Budgets

Even a finite AST can scan massive datasets or call expensive functions. Both static analysis and runtime resource budgets are needed.

## 8. How Limiting Expressiveness Enables Optimization

Optimizers must know expression semantics to transform ASTs without changing observable outcomes.

A pure expression DSL can allow:

- Constant folding.
- Dead branch elimination.
- Predicate normalization.
- Common subexpression elimination.
- Predicate pushdown.
- Index selection.
- Query plan reordering.
- Bounded parallel evaluation.

These optimizations are safe only when the contract permits them.

### 8.1. Constant Folding

The expression:

~~~text
2 * 60 + 5
~~~

can be folded to `125` before runtime if numeric types and overflow/rounding semantics are defined.

If an expression depends on a clock or randomness, it cannot be replaced with a compile-time constant.

### 8.2. Dead Branch Elimination

The expression:

~~~text
false and expensiveCheck(order)
~~~

can simplify to `false` if the DSL uses short-circuit semantics and `expensiveCheck` has no side effects that must run.

If a function has side effects, dropping a branch alters behavior. A pure DSL tells the optimizer that elimination is valid.

### 8.3. Common Subexpression Elimination

The expression:

~~~text
customer.riskScore > 80
and customer.riskScore > 50
~~~

can reuse the result of reading `riskScore` if the value is stable within the evaluation context.

If `riskScore` calls an external service whose output could change between calls, calling it once changes semantics. The solution is snapshotting inputs into the context or declaring functions stable within one evaluation.

### 8.4. Predicate Pushdown

A query DSL can describe:

~~~text
from orders
where status == "PAID"
and total > 0
select orderId, total
~~~

If fields and predicates map cleanly to the database, the engine can emit SQL reading only needed rows and columns.

If the DSL allows arbitrary host functions inside predicates, the engine may be unable to push them to the database. It must fetch rows first and evaluate in application memory, costing substantial I/O and memory.

### 8.5. Parallel Evaluation

Pure, independent branches with bounded cost can execute in parallel. However, if expressions read mutable state, write ordered logs, call rate-limited APIs, or depend on encounter order, parallelization can alter semantics.

## 9. Distinguishing Value Semantics from Execution Semantics

A DSL must define what counts as an observable outcome.

For instance, two expressions returning the same Boolean—one calling an external service twice and the other once—have identical logical values yet differ in side effects, cost, and audit trails.

Semantics can be specified across several dimensions:

| Dimension | What is preserved |
|---|---|
| Value semantics | Final return value matches |
| Error semantics | Same error kinds and trigger conditions |
| Ordering semantics | Same order of results or actions |
| Effect semantics | Same observable side effects |
| Resource semantics | Cost stays within contract bounds |
| Temporal semantics | Time relationships and deadlines are preserved |

A query DSL may guarantee ordering only when `ORDER BY` is present. A rule DSL may not guarantee rule evaluation order if semantics treat rules as an unordered set. A workflow DSL must explicitly define action order.

### 9.1. Short-Circuiting Must Be Part of the Contract

If a DSL supports `and` and `or`, clarify:

- Does it short-circuit?
- Is evaluation left-to-right?
- Are side-effecting functions allowed?
- How do `UNKNOWN`/`null` affect outcomes?
- May the engine reorder predicates?

You cannot both allow arbitrary side effects and promise the optimizer free reordering.

### 9.2. Exceptions and Error Handling

A DSL should distinguish:

- Parse errors.
- Type errors.
- Validation errors.
- Evaluation errors.
- Resource limit exceeded.
- External capability unavailable.
- Cancellation or timeout.

Never turn every error into `false`, as policies could accidentally fail open. For security or access control decisions, evaluation errors typically must fail closed per contract.

## 10. Example: Designing an Order Policy DSL

Suppose the system lets business users declare discount eligibility rules.

DSL:

~~~text
policy "gold-customer-discount"
when
    customer.tier == GOLD
    and order.total >= money("100.00", "VND")
then
    discount = percent("5")
~~~

### 10.1. Schema and Types

Context contains only:

- `customer.tier`: `Enum<CustomerTier>`.
- `order.total`: `Money`.
- `discount`: `Percent`.

Function registry contains only:

- `money(decimalText, currencyCode) -> Money`.
- `percent(decimalText) -> Percent`.

Direct database, filesystem, or network access is disallowed.

### 10.2. Static Validation

The compiler verifies:

- `policy` has a valid name.
- `customer.tier` exists in the context schema.
- `GOLD` is a member of the enum.
- `order.total` has type `Money`.
- `Money` comparisons require matching currencies.
- `percent` returns `Percent`.
- `discount` has a supported policy result type.

Invalid example:

~~~text
order.total >= "100"
~~~

The type checker reports that `Money` cannot be compared with `String`.

### 10.3. Evaluation

The application loads `customer` and `order` from authoritative sources, builds an immutable evaluation context, and passes it to the engine.

The engine evaluates pure expressions and returns the `discount` outcome. The application decides how to apply that outcome to the order and persist changes.

### 10.4. Optimization

The engine can:

- Normalize expressions.
- Precompute literal `money` values.
- Validate enums and types once during policy compilation.
- Use a context snapshot to avoid reading the same data repeatedly.
- Cache compiled policies by version.

The engine must never invoke payments or send emails while evaluating predicates.

## 11. Example: Data Query DSL

A query DSL might permit:

~~~text
from customers
where country == "VN"
and status == ACTIVE
select id, displayName
order by displayName
limit 100
~~~

Structured grammar lets the compiler determine:

- Source `customers`.
- Fields `country`/`status`.
- Literal and enum types.
- Projection `id`/`displayName`.
- Sort key `displayName`.
- Row limit.

### 11.1. Limits to Consider

- Permit only sources from an authorized catalog.
- Expose only readable fields.
- Limit join depth or join count.
- Cap row count and execution time.
- Disallow arbitrary raw SQL.
- Parameterize literals rather than concatenating SQL strings.
- Enforce mandatory tenant predicates at an authoritative layer.
- Produce a query plan or cost estimate before executing.

### 11.2. Optimizers Need Schemas and Statistics

To choose indexes or join orders, the engine needs metadata on types, cardinality, and statistics. If schemas are unclear or functions lack defined semantics, the optimizer must stay conservative and may not push predicates down to the database.

### 11.3. Bounded Expressiveness Can Improve Security

When a DSL disallows raw SQL, arbitrary identifiers, and arbitrary function calls, the injection surface shrinks. Still, the engine needs parameter binding, authorization, and allowlists. A buggy DSL parser or unsafe SQL translator can still introduce vulnerabilities.

## 12. Example: Desired-State DSL for Deployment Configuration

A deployment DSL may describe only state:

~~~yaml
service:
  name: catalog-api
  replicas: 3
  image: registry.example/catalog-api:2.4.1
  resources:
    cpu: "500m"
    memory: "512Mi"
~~~

Schema validation can check:

- `replicas` is an integer within range.
- `image` matches an accepted format.
- `cpu` and `memory` use valid units.
- `name` is a valid identifier.

Policy validation can check:

- Images must come from trusted registries.
- Production requires resource limits.
- Replicas do not exceed quotas.
- Services must have an owner.

The controller handles reconciliation. The DSL does not need to let users write arbitrary scripts to create deployments, invoke shells, or access cluster credentials.

### 12.1. Schema Validation Differs from Policy Validation

Schemas check shape and types. Policies check organizational or security rules. Runtime admission checks permissions and cluster state. Reconciliation observes convergence toward desired state.

Each step should emit distinct diagnostics so users know whether a manifest is malformed, violates policy, or cannot deploy due to environment state.

## 13. When Should You Allow an Escape Hatch?

A narrow DSL may not cover every edge case. An escape hatch is a mechanism allowing calls to capabilities outside the core DSL.

Example:

~~~text
where customer.isEligibleForCampaign()
~~~

If `isEligibleForCampaign` is a registered function with an explicit schema and contract, the escape hatch remains controlled.

Conversely:

~~~text
where eval(userProvidedCode)
~~~

allows arbitrary code execution and undermines most guarantees of the DSL.

### 13.1. Designing Contracted Escape Hatches

An exposed capability should declare:

- Stable name.
- Type signature.
- Version.
- Required permissions.
- Side effects.
- Determinism.
- Timeout.
- Retry semantics.
- Call count limits.
- Error reporting behavior.

If a function has side effects, invoke it at a workflow action or command boundary—never let the optimizer treat it as a pure expression.

### 13.2. Separate Policy Decision from Policy Enforcement

A DSL can answer "is this permitted?" based on a data snapshot. Executing the action must still be re-verified by the application at the right moment if state can change.

For instance, a policy decides a customer qualifies for a discount; the checkout transaction must still confirm current price, currency, and order status.

### 13.3. Plugins Must Not Exceed Their Contract

Plugins may be implemented in Java or a general-purpose language, yet the DSL should expose only a narrow interface. Never pass full runtime contexts or credentials when a plugin only needs one small capability.

## 14. Execution Safety: Sandboxing and Resource Budgets

DSLs often receive inputs from users or configurations updated independently of application releases. Therefore, the engine should treat specifications as untrusted data until parsed, validated, and authorized.

### 14.1. Avoid Eval and Arbitrary Dynamic Code Loading

Never execute DSL source by forwarding it directly to `eval`, shell commands, or reflection. That can open paths to:

- Reading out-of-scope files.
- Leaking environment variables or secrets.
- Making internal network calls.
- Spawning processes.
- CPU-exhausting loops.
- Reading or mutating mutable state.
- Bypassing authorization.

### 14.2. Allowlist Capabilities

The engine should expose only permitted functions and data sources. Authorization must check both the user and the resources referenced by the DSL.

A policy must never grant itself permissions merely by naming a capability in its source.

### 14.3. Resource Limits

Limits can include:

- Maximum source size.
- Maximum AST node count.
- Maximum nesting depth.
- Maximum collection size.
- Maximum query rows/bytes.
- Maximum function invocations.
- CPU time budget.
- Wall-clock timeout.
- Memory budget.
- Cancellation token.

Limits must be enforced at runtime. Static estimates are forecasts, not substitutes for hard limits.

### 14.4. Denial-of-Service Protection

A small expression can trigger an expensive query or severe regex backtracking. Control:

- Pattern complexity.
- Query cost.
- Join cardinality.
- Recursion/traversal depth.
- Input sizes.
- Capability invocation counts.
- Concurrent evaluations.

For regexes, consider linear-time engines or input/time bounds rather than permitting unrestricted patterns in multi-user environments.

## 15. DSL Versioning and Compatibility

When DSLs are stored in repositories, databases, or managed by users, their semantics can outlive a single application version.

Manage:

- Grammar version.
- Type/schema version.
- Function registry version.
- Runtime semantics version.
- Deprecation policy.
- Migration tools.
- Compatibility tests.

### 15.1. Adding Syntax Can Break Legacy Parsing

A new token might collide with a former identifier. A new precedence rule might alter how old expressions parse.

For example, if `in` used to be a valid field name and a new version turns it into a keyword, old and new parsers may yield different ASTs.

### 15.2. Changing Semantics Is More Dangerous Than Adding Syntax

If `null == value` changes from `UNKNOWN` to `false`, legacy policies can flip decisions even though source text did not change.

Version semantics or provide migration/validation reports prior to upgrading.

### 15.3. Cache Compiled Expressions by Version

Compiled ASTs or execution plans should be keyed by:

- DSL version.
- Schema version.
- Function registry version.
- Compiler/engine version.
- Compile options affecting semantics.

If a cache key omits any component, the engine may execute a stale plan under a new contract.

## 16. Diagnostics and DSL Author Experience

Expressiveness limits are only helpful when users understand why an expression was rejected.

Diagnostics should report:

- Which file or policy.
- Line/column or node path.
- Expected type and actual type.
- Invalid field/function name.
- Which capability is disallowed.
- Which limit was exceeded.
- Concrete fix suggestions.
- Where applicable, links to schema versions or documentation.

Example:

~~~text
E-TYPE-014: Cannot compare Money with String
Location: pricing.policy:8:21
Expression: order.total >= "100"
Expected type: Money
Actual type: String
Hint: use money("100.00", "VND") to construct a value with currency.
~~~

Never return just "Invalid expression." A DSL aimed at business users needs clear, actionable diagnostics.

### 16.1. Diagnostics Must Not Leak Sensitive Data

If an expression references data the author lacks permission to view, error messages must not print actual values of that data. Show field names and types while redacting sensitive values.

### 16.2. Preserve Source Maps Across Compiler Transformations

When the optimizer merges or transforms the AST, retain mappings from transformed nodes back to original source. If runtime errors occur, the engine can point to the original expression rather than an internal node.

## 17. Testing the DSL and Optimizer

A DSL needs multi-layer testing because valid grammar does not prove semantics or optimizations are sound.

### 17.1. Grammar Tests

Verify:

- Valid expressions.
- Invalid tokens.
- Precedence and associativity.
- Parentheses.
- String escaping.
- Comments and whitespace.
- Reserved names.
- Oversized or deeply nested inputs.

Include negative tests confirming unsupported syntax fails cleanly.

### 17.2. Type-Checking Tests

Create fixtures for:

- Existing and nonexistent fields.
- Valid and invalid types.
- Function signatures.
- Generic/collection element types.
- Nullability.
- Currency/unit mismatches.
- Unknown enum members.
- Incompatible function versions.

### 17.3. Semantic Tests

For each operator, check:

- Normal values.
- Boundary values.
- Empty/missing/`null`.
- Exceptions.
- Short-circuiting.
- Determinism.
- Disallowed side effects.
- Timezone/precision where applicable.

### 17.4. Differential Tests for the Optimizer

Run identical expressions through:

1. An unoptimized reference interpreter.
2. The optimized plan.

Compare results and error semantics across diverse inputs. If the DSL allows side effects, compare effect traces as well or disable optimizations that do not preserve effects.

### 17.5. Property-Based Tests

Check operator laws:

- Associativity.
- Commutativity.
- Identity.
- Idempotence.
- Constant folding matches evaluation.
- Predicate pushdown preserves results.
- Serializing and re-parsing preserves AST semantics.

Apply each law only on the domains and conditions where it holds.

### 17.6. Fuzzing and Resource Tests

Fuzz the parser, type checker, and evaluator with random or malformed inputs. Verify the engine never crashes, hangs indefinitely, or exceeds budgets.

Test edge cases:

- Very deep ASTs.
- Very large collections.
- Pathological regexes.
- Slow functions.
- High-cardinality queries.
- Mid-evaluation cancellation.
- High concurrency.

### 17.7. Compatibility Tests

Keep a corpus of legacy DSL programs and run it against newer engine versions. Check parse trees, type-check outputs, evaluation results, diagnostics, and policy decisions.

## 18. Matching Expressiveness Level to Needs

| Need | Suitable DSL level | Target guarantees |
|---|---|---|
| Value configuration only | Fixed schema | Types/ranges, explicit defaults |
| Filter conditions | Expression/predicate DSL | Parse/type check, purity, query optimization |
| Business policies | Rule/constraint DSL | Static validation, conflict analysis, explainability |
| Combining data | Query/transform DSL | Schema-aware planning, bounded operators |
| Deployment descriptions | Desired-state DSL | Schema/policy validation, reconciliation |
| Multi-step workflows | Workflow DSL | Explicit state, retries, timeouts, compensation |
| Highly custom algorithms | Plugins or general-purpose code | Contracts, sandboxing/capabilities, isolated tests |

You do not need the most powerful language. Choose the smallest language that expresses real needs without forcing users to embed arbitrary code everywhere.

## 19. Process for Designing Expressiveness Bounds

1. **Define the domain.** List concepts, users, and decisions the DSL must express.
2. **List real use cases.** Gather valid, invalid, boundary, and hard cases.
3. **Choose semantics before syntax.** Define types, nulls, ordering, errors, side effects, and evaluation timing.
4. **Pick expressiveness level.** Configuration, expression, rule, pipeline, or workflow.
5. **Define a minimal grammar.** Add only syntax needed for confirmed use cases.
6. **Build AST and source locations.** Preserve structure for type checking, optimization, and diagnostics.
7. **Design the type system.** Use explicit domain types, units, enums, and nullability.
8. **Allowlist functions/capabilities.** Give each function a signature, effect, determinism, and cost contract.
9. **Bound control flow and resources.** Avoid arbitrary loops/recursion; enforce bounds, timeouts, and cancellation.
10. **Define valid optimizations.** Reorder, fold, push down, or parallelize only when semantics are preserved.
11. **Establish security boundaries.** Never expose runtime objects, secrets, or arbitrary I/O.
12. **Manage versions.** Keep grammar, schema, function registry, and semantics deliberately compatible.
13. **Test across layers.** Parser, type checker, semantics, optimizer, fuzz, resource, and compatibility tests.
14. **Monitor in production.** Collect errors, costs, query plans, and emerging needs for controlled growth.

## 20. Common Mistakes

### 20.1. Allowing General-Purpose Code Too Early

Starting with `eval`, shell commands, or arbitrary method calls strips the DSL of analyzability. Start with an AST and function registry.

### 20.2. Restricting Syntax Without Defining Semantics

A tiny grammar can still be ambiguous on `null`, overflow, ordering, or exceptions. Short syntax does not mean simple semantics.

### 20.3. Putting Side-Effecting Functions in Predicates

Optimizers may skip, re-invoke, or reorder predicates. Separate decision expressions from action execution.

### 20.4. Assuming Static Validation Guarantees Runtime Safety

Type checkers do not know current quotas, runtime permissions, or database state. Authorization, consistency checks, and resource budgets remain necessary.

### 20.5. Optimizing Without Purity Contracts

Constant folding or common-subexpression elimination can change how often clocks are read, APIs are called, or logs are written. Mark a function pure only when its contract genuinely holds.

### 20.6. Omitting Cost Bounds

Even a finite AST can generate huge queries or expensive regexes. Enforce budgets at both compile time and runtime.

### 20.7. Failing to Version Semantics

A small change in precedence, null behavior, or function implementation can alter stored policy outcomes. Maintain versions and compatibility tests.

### 20.8. Writing Diagnostics Only for Compiler Authors

If errors only surface stack traces or internal nodes, users have no idea how to fix their DSL. Diagnostics must speak in domain concepts and source locations.

## 21. Key Takeaways

Bounding expressiveness gives a DSL an explicit contract covering syntax, types, functions, side effects, and resources. That contract lets the engine run static analysis, catch defects early, plan, and optimize within safe limits.

Overly general DSLs struggle to prove termination, control side effects, and optimize safely. Overly narrow DSLs force users into awkward workarounds or external code snippets. Good design finds the right expressive level for the domain and provides clearly contracted escape hatches when genuinely needed.

**Choose expressiveness bounds based on what the engine must verify and guarantee.** Keep expressions pure when optimization is needed; isolate side-effecting actions; define clear types and semantics; bound resources; preserve source mapping and versions; and test both original programs and optimized plans.
