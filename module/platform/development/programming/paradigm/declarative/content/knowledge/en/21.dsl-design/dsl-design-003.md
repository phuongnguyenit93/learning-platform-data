# Internal DSLs, External DSLs, and Their Trade-offs

## Objectives

After this lesson, you will be able to:

- Explain what a DSL (Domain-Specific Language) is and distinguish it from a general-purpose programming language.
- Distinguish an internal DSL embedded in a host language from an external DSL with its own syntax and parser.
- Express the same domain rule using a fluent API, configuration, and a language with its own grammar.
- Analyze the layers of syntax, parsing, AST, semantic validation, and execution.
- Compare an interpreter, a compiler, and translating a DSL into another representation.
- Evaluate trade-offs in type safety, tooling, readability, extensibility, maintainability, and performance.
- Design error messages, versioning, security boundaries, and tests for a DSL.
- Choose an approach suited to DSL authors, domain complexity, and system lifecycle.
- Recognize when an API or configuration schema suffices without building a dedicated language.

## 1. What Is a DSL?

A DSL (Domain-Specific Language) is a language designed to express a set of problems within a specific domain. It provides vocabulary, structures, and rules tailored to the work users need to describe.

Examples:

- SQL describes data to query and filter conditions.
- Regular expressions describe string patterns to match.
- CSS describes how UI elements are styled and presented.
- Terraform configuration describes desired infrastructure.
- Build scripts describe tasks and relationships during a build.
- Rule languages describe business conditions and actions.

A DSL focuses on a single domain, whereas general-purpose languages such as Java, Kotlin, Python, or C# are designed to solve many kinds of problems.

### 1.1. A DSL Expresses Domain Intent

Suppose the business needs to find paid orders with a total greater than 1,000 and sort them by creation time.

A procedural approach might describe every step:

~~~java
List<Order> result = new ArrayList<>();

for (Order order : orders) {
    if (order.status() == Status.PAID
            && order.total().compareTo(limit) > 0) {
        result.add(order);
    }
}

result.sort(
    Comparator.comparing(Order::createdAt).reversed()
);
~~~

A DSL can express something closer to intent:

~~~text
orders
  where status is PAID
  and total > 1000
  order by createdAt descending
~~~

The second description states the desired dataset and selection criteria. The engine can decide whether to use an index, a scan, a query plan, or another execution strategy.

A DSL creates value when it lets users speak in domain concepts rather than forcing them to specify every implementation detail.

### 1.2. A DSL Does Not Automatically Make a System Declarative

A DSL can contain procedural statements:

~~~text
open file
read line
increment counter
write output
~~~

It is still a DSL because it is designed for a domain, yet it is not necessarily declarative.

Declarativeness depends on the language's semantics: users describe results, conditions, or rules; the engine decides how to carry them out. "DSL" describes specialized language scope, whereas "declarative" is a property of expression and control.

## 2. Internal DSL vs. External DSL

Two common organizational approaches:

- **Internal DSL (or embedded DSL):** uses the syntax and capabilities of a host language to create an API that reads like a specialized language.
- **External DSL:** has its own syntax, grammar, and parser, independent of the host language's syntax.

~~~text
Internal DSL
Domain expression
       |
       v
Host language parser/compiler
       |
       v
Typed API / object model
       |
       v
Library or engine

External DSL
Domain text
       |
       v
Lexer / Parser
       |
       v
AST
       |
       v
Semantic validation
       |
       v
Interpreter / Compiler
       |
       v
Execution
~~~

Both can produce the same AST or invoke the same engine. The main differences lie in how users write descriptions and the cost of building tooling.

## 3. Internal DSL: Using the Host Language as Syntax

An internal DSL is typically built using a fluent API, method chaining, lambdas, builders, or extension functions.

Java example:

~~~java
Query<Order> query =
    query(Order.class)
        .where(order -> order.status() == Status.PAID)
        .and(order -> order.total().compareTo(limit) > 0)
        .orderBy(Order::createdAt, DESC)
        .select(Order::id);
~~~

This illustrates a hypothetical API. It shows users combining operations using domain vocabulary while still writing Java syntax.

An internal DSL can execute immediately, or merely construct an object graph describing the query for the engine to process later.

### 3.1. Fluent API

A fluent API uses method chaining to create expressions close to natural sentences:

~~~java
deployment()
    .name("orders-api")
    .replicas(3)
    .expose(port(8080))
    .withHealthCheck(http("/health"))
    .build();
~~~

Advantages:

- Easy to integrate with IDEs.
- Can leverage the compiler for type checking.
- No custom parser needed.
- Easy to reuse host types, generics, and libraries.
- Refactoring and navigation are typically supported by host tooling.

Limitations:

- Syntax is constrained by the host language.
- Can become verbose with many parentheses.
- Method names and overloads can make the API hard to read.
- Users still need to understand at least part of the host language.
- Hard to create syntax close to a completely new business language.

### 3.2. Builder Pattern

Builders work well when describing a configuration object with many optional fields:

~~~java
HttpClientConfig config = HttpClientConfig.builder()
    .connectTimeout(Duration.ofSeconds(2))
    .readTimeout(Duration.ofSeconds(5))
    .maxConnections(100)
    .followRedirects(false)
    .build();
~~~

Builders can provide defaults, validation, and explicit data types.

However, a builder does not automatically make a good DSL. If the API is merely a long list of setters without expressing domain concepts or relationships between choices, users still have to understand too many implementation details.

### 3.3. Lambdas and Higher-Order Functions

Host languages with lambdas allow internal DSLs to accept user-supplied expressions:

~~~kotlin
pipeline {
    source<Order>()
    filter { status == PAID }
    map { customerId to total }
    groupBy { customerId }
}
~~~

This style appears in Kotlin DSLs. Lambda receivers and extension functions enable concise, contextual syntax.

The advantage is that the compiler still checks part of the types and member names. The limitation is that semantics can be affected by host language rules, scope resolution, or overload resolution.

### 3.4. Type Safety of Internal DSLs

If the API is designed with concrete types, the compiler can reject certain invalid expressions:

~~~java
Query<Order> orders = query(Order.class);

orders.where(order -> order.total() > 100);
~~~

This example may require an appropriate numeric type; the main point is that the lambda receives an `Order`, allowing the IDE to suggest valid properties.

However, type safety does not guard every condition:

- Runtime values may be out of range.
- Two fields may violate cross-field invariants.
- Database data may have changed.
- Callers may use raw types or reflection.
- The API may accept free-form strings and only check them at runtime.

The type system assists an internal DSL, but it does not replace domain validation and runtime checks.

## 4. External DSL: Defining Custom Syntax

An external DSL has its own language, not directly constrained by Java, Kotlin, or Python syntax.

Example rule:

~~~text
rule "discount-for-loyal-customer"
when
    customer.memberYears >= 3
    and order.total >= 500
then
    applyDiscount(order, 10 percent)
end
~~~

Users do not need to write host-language parentheses, generics, or lambdas. Syntax can use familiar business vocabulary.

### 4.1. Basic Structure

An external DSL typically consists of:

1. **Lexical syntax:** tokens such as identifiers, numbers, strings, keywords, and operators.
2. **Grammar:** rules combining tokens into expressions and statements.
3. **Parser:** checks whether input conforms to the grammar.
4. **AST:** represents syntactic structure as a tree.
5. **Semantic analysis:** checks whether names, types, permissions, and relationships make sense.
6. **Execution model:** interpreter, compiler, or translator processing the AST.

~~~text
Source text
    |
    v
Lexer
    |
    v
Tokens
    |
    v
Parser
    |
    v
Abstract Syntax Tree
    |
    v
Semantic analysis
    |
    v
Validated representation
    |
    v
Interpreter / compiler
    |
    v
Result
~~~

### 4.2. Grammar

Grammar describes valid expressions.

Simplified grammar example for queries:

~~~text
query       ::= "from" identifier
                "where" expression
                "select" fieldList

expression  ::= comparison
                | expression "and" expression
                | expression "or" expression

comparison  ::= field operator literal

operator    ::= "==" | "!=" | ">" | ">=" | "<" | "<="
fieldList   ::= identifier ("," identifier)*
~~~

This grammar only illustrates a small language. A production grammar must specify precedence, associativity, parentheses, literal types, comments, escaping, and syntax errors.

Without specifying precedence, an expression can have multiple interpretations:

~~~text
a == 1 or b == 2 and c == 3
~~~

The engine must define whether `and` binds tighter than `or` or require users to use parentheses.

### 4.3. AST

The parser transforms source text into an Abstract Syntax Tree (AST).

Example:

~~~text
from orders
where status == PAID and total > 1000
select id, total
~~~

Can produce the tree:

~~~text
Query
├── Source: orders
├── Filter
│   └── And
│       ├── Equal
│       │   ├── Field(status)
│       │   └── Enum(PAID)
│       └── GreaterThan
│           ├── Field(total)
│           └── Number(1000)
└── Projection
    ├── Field(id)
    └── Field(total)
~~~

The AST drops unnecessary surface details and retains meaningful structure for validators or engines to process.

An AST also helps the system:

- Reprint expressions in canonical formatting.
- Detect equivalent expressions.
- Optimize conditions.
- Translate into SQL or query plans.
- Analyze access permissions.
- Generate error messages linked to source locations.

### 4.4. Concrete Syntax Tree and AST

A Concrete Syntax Tree (CST) can retain surface details such as parentheses, commas, comments, or token positions. An AST typically retains only the semantic structure needed for processing.

A formatter or IDE may need a CST to preserve how users wrote the text. An execution engine usually only needs a normalized AST.

Not every parser builds both. The choice depends on tooling and diagnostic requirements.

## 5. One Domain, Two Representations

Suppose you need to describe a discount rule for loyal customers.

### 5.1. Internal DSL

~~~kotlin
discountRule("loyal-customer") {
    whenCustomer {
        memberYears greaterThanOrEqual 3
    }

    whenOrder {
        total greaterThanOrEqual money(500, USD)
    }

    then {
        applyPercentDiscount(10)
    }
}
~~~

### 5.2. External DSL

~~~text
rule "loyal-customer"
when customer.memberYears >= 3
 and order.total >= 500 USD
then discount order by 10 percent
end
~~~

### 5.3. Comparison

| Criterion | Internal DSL | External DSL |
|---|---|---|
| Syntax | Follows host language | Custom syntax |
| Parser | Uses host parser | Requires lexer/parser or parser generator |
| Type checking | Can leverage host compiler | Requires custom semantic/type checker |
| IDE support | Partly available out of the box | Must be built or integrated |
| Non-programmer users | May still need to know host language | Can design domain-aligned vocabulary |
| Syntax control | Constrained by host | More control |
| Initial cost | Typically lower | Typically higher |
| Versioning | Tied to API/library | Must version grammar and semantics |
| Security | Depends on exposed API | Requires sandbox and capability limits |
| Debugging | Relies on host debugger | Requires custom source maps, diagnostics, and traces |

There is no absolute best choice. Internal DSLs fit when users are programmers and the host language provides sufficiently expressive syntax. External DSLs fit when independent syntax is needed, users should not depend on the host language, or allowed expressions must be tightly controlled.

## 6. Semantics Matter More Than Pretty Syntax

Syntax answers "how is it written?" Semantics answers "what does the expression mean?"

Two DSLs can have different syntax yet identical semantics. Conversely, two syntactically identical expressions can carry different meanings if rules are ambiguously defined.

Example:

~~~text
price > 100 and status == ACTIVE
~~~

Must specify:

- Can `price` be null?
- Is `100` an integer, decimal, or `Money`?
- How are different currencies handled in comparisons?
- Is `ACTIVE` an enum, string, or symbol?
- Does `and` short-circuit?
- Is the expression evaluated against a snapshot or mutable data?
- Are missing-field errors reported at parse time, validation time, or runtime?

If semantics are unclear, a DSL becomes pretty syntax hiding unpredictable behavior.

### 6.1. Types and Coercion

A DSL should explicitly define type rules:

- Are strings automatically converted to numbers?
- Can integers be compared with decimals?
- How is `null` handled?
- Is there implicit timezone conversion?
- Are enums case-sensitive?
- Is adding `Money` of different currencies rejected?

Implicit coercion is convenient for writers but can make bugs harder to spot. For DSLs used in business rules or sensitive configurations, explicit type conversion rules are usually easier to control.

### 6.2. Pure Expressions and Effectful Commands

A pure expression only computes a result from inputs:

~~~text
order.total > 1000
~~~

A command can produce side effects:

~~~text
sendEmail(customer.email, "Order approved")
~~~

Mixing both without a boundary makes optimization, caching, and testing harder.

A design can distinguish:

- Expression: reads data and returns a value.
- Rule: evaluates conditions.
- Command: requests an action.
- Effect handler: performs external actions.

If a DSL is solely for queries or policies, restrict data-writing and network-calling capabilities. If the DSL is a workflow language, explicitly model retries, timeouts, compensation, and idempotency.

## 7. Interpreter, Compiler, and Translator

Once an AST and semantic model exist, the DSL needs an execution mechanism.

### 7.1. Interpreter

An interpreter traverses the AST and evaluates it directly.

~~~text
AST
 |
 v
Evaluate node
 |
 +--> Read field
 |
 +--> Evaluate operator
 |
 +--> Combine result
 |
 v
Return value
~~~

Advantages:

- Easy to build for small languages.
- Can provide clear diagnostics.
- No code generation required.
- Can restrict permitted operations.

Limitations:

- Overhead from traversing the AST repeatedly.
- Optimization may require an additional analysis layer.
- Must manage runtime context and type conversions.

### 7.2. Compiler

A compiler translates the DSL into another representation before running:

- Bytecode.
- Java source.
- SQL.
- Query plan.
- Workflow graph.
- An internal IR (Intermediate Representation).

Example:

~~~text
DSL source
    |
    v
AST
    |
    v
Semantic validation
    |
    v
Intermediate representation
    |
    v
SQL query plan
    |
    v
Database execution
~~~

A compiler can optimize before execution, though code generation must carefully handle escaping, type mapping, source mapping, and security.

### 7.3. Translator to SQL

A query DSL can translate expressions into parameterized SQL:

~~~text
from orders
where status == PAID and total > 1000
select id, total
~~~

Conceptually corresponds to:

~~~sql
SELECT id, total
FROM orders
WHERE status = ?
  AND total > ?;
~~~

Values must be bound as parameters, never concatenated directly to build SQL strings. Identifiers and column names must be validated against allowed metadata because parameter binding does not replace identifier validation.

### 7.4. Interpreter or Compiler?

| Criterion | Interpreter | Compiler / Translator |
|---|---|---|
| Execution mode | Evaluates AST directly | Translates to another representation |
| Initial complexity | Often low for small DSLs | Higher |
| Optimization | Can optimize AST/runtime | Can optimize before execution |
| Portability | Depends on interpreter | Depends on target backend |
| Debugging | Easy to link nodes to source | Requires source mapping across layers |
| Performance | Interpretation overhead | Can leverage target runtime |
| Security | Restricts evaluator/capabilities | Controls code generation and target |

A system can combine both: an interpreter for preview or validation, and a compiler for large-scale execution.

## 8. From DSL Text to Safe Execution

An external DSL should never turn source text directly into arbitrary commands. It needs a controlled pipeline.

~~~text
Input text
    |
    v
Lexing and parsing
    |
    v
AST
    |
    v
Name and type resolution
    |
    v
Domain validation
    |
    v
Authorization / capability check
    |
    v
Plan generation
    |
    v
Execution with limits
~~~

Each step has a distinct responsibility:

- Parser verifies syntax.
- Name resolution verifies fields, functions, and symbols exist.
- Type checker verifies operand types.
- Domain validator verifies domain constraints.
- Authorization verifies which capabilities the DSL author is allowed to use.
- Planner selects how to execute.
- Runtime enforces timeouts, quotas, and cancellation.

### 8.1. Do Not Use Arbitrary Eval

Do not execute a DSL by passing user-supplied strings into `eval` or shell commands.

Doing so can turn the DSL into full code execution rights in the host environment.

Instead, parse into an AST with a restricted grammar and allow only defined nodes, operators, and functions. If services must be called, expose a small set of capabilities through clear interfaces.

### 8.2. Resource Limits

A DSL can cause overload even without dangerous commands:

- Deeply recursive expressions.
- Regexes with catastrophic backtracking.
- Overly large joins or graph traversals.
- Queries without row limits.
- Infinite workflow loops.
- CPU-heavy functions or slow network calls.

Limit AST depth, execution time, evaluated node count, returned row count, concurrency, and service invocation permissions.

### 8.3. Sandboxing

A sandbox restricts the environment a DSL can access.

A policy DSL might only be allowed to read published fields and call pure functions. It needs no permission to read the filesystem, environment variables, or open network connections.

Least privilege limits damage when users write faulty expressions or intentionally abuse the language.

## 9. Error Reporting and DSL Author Experience

Good error messages must point to the source location and explain how to fix it.

Poor error example:

~~~text
Invalid expression
~~~

Better example:

~~~text
policy.rules:12:18
Unknown field: customer.membershipYears
Did you mean: customer.memberYears?
~~~

A DSL should classify errors:

- Lexical error: invalid character or token.
- Syntax error: token does not fit grammar.
- Name resolution error: field or function does not exist.
- Type error: incompatible operands.
- Domain error: expression violates domain rules.
- Permission error: author lacks permission to use capability.
- Runtime error: actual data or dependency fails.

### 9.1. Source Location

The parser should retain source spans or line/column positions on the AST. When the semantic checker finds an error on a node, it can point back to the location in the original file.

If the DSL is translated to SQL or Java, source mapping helps link backend errors back to the expression the user wrote.

### 9.2. Actionable Diagnostics

Diagnostics should include:

- File or policy name.
- Line and column.
- Stable error code.
- Understandable message.
- Suggestions if available.
- Error category for IDEs or CI to process.

Never expose internal stack traces or secrets in user-facing messages.

## 10. DSL Versioning and Schema Evolution

A DSL is also a public contract. Once users have written hundreds of policies or build scripts, grammar changes can break existing documents.

You need a strategy:

- Version grammar or language features.
- Deprecation rules.
- Migration tools or formatters.
- Compatibility tests for legacy files.
- Clear errors when encountering unsupported syntax.
- Separate syntax version from runtime version when needed.

### 10.1. Additive vs. Breaking Changes

Typically lower risk:

- Adding new functions without changing the meaning of existing ones.
- Adding optional properties with stable defaults.
- Adding keywords that do not collide with currently valid identifiers.

Potentially breaking changes:

- Changing operator precedence.
- Changing null semantics.
- Changing return types.
- Changing the meaning of existing functions.
- Changing default behavior.
- Removing keywords or fields.
- Changing error handling behavior.

Semantic changes can be more dangerous than syntax changes because the same DSL file can produce different outcomes without reporting any error.

### 10.2. Migration and Compatibility

Two versions can be supported during a transition period:

~~~text
Old DSL file
    |
    v
Version-aware parser
    |
    v
Normalized AST
    |
    v
Current execution engine
~~~

Another option is converting old files to the new format using a migration tool and requiring review before applying.

For DSLs affecting money, access rights, or infrastructure, require validation and preview before deploying a new version.

## 11. Testing a DSL

DSL testing must cover grammar, semantics, and execution.

### 11.1. Parser Tests

Verify:

- Valid source produces the expected AST.
- Invalid syntax returns diagnostics with accurate line/column.
- Operator precedence is correct.
- Parentheses are handled properly.
- String escaping and Unicode.
- Comments and whitespace.
- Empty or oversized input.

### 11.2. Semantic Tests

Verify:

- Fields exist.
- Functions are permitted to be called.
- Operand types are compatible.
- Enum values are valid.
- Domain rules are enforced.
- Forbidden capabilities are rejected.
- Null and missing fields have explicit semantics.

### 11.3. Golden Tests

Golden tests store DSL sources alongside their expected AST, normalized form, or output.

When grammar or formatters change, diffs show the differences for reviewers to evaluate.

### 11.4. Property-Based and Fuzz Testing

Generate random expressions or mutate sources to verify:

- The parser does not crash.
- The AST always satisfies internal invariants.
- Invalid inputs produce errors rather than unhandled failures.
- Interpreter and compiler yield equivalent results.
- Resource limits are respected.

### 11.5. Differential Testing

If the DSL has both an interpreter and a compiler, run the same input suite through both backends and compare outputs.

This detects semantic discrepancies between the two execution paths.

### 11.6. End-to-End Tests

Verify the entire chain:

1. Read the DSL file.
2. Parse.
3. Validate.
4. Check permissions.
5. Generate execution plan.
6. Run against fixtures or a sandbox.
7. Verify outputs and side effects.

For DSLs capable of mutating systems, provide dry-run or preview so users can inspect the plan before applying.

## 12. When Should You Choose an Internal DSL?

An internal DSL is usually suitable when:

- Users are predominantly developers.
- The host language is already widely used in the project.
- Existing syntax can adequately express the domain.
- Type safety and IDE support are important.
- Fast implementation and lower parser cost are desired.
- DSL logic is tightly coupled to application APIs or object models.

Examples:

- Query builders in Java/Kotlin.
- Build logic in Gradle Kotlin DSL.
- Test fixture builders.
- Pipeline configuration APIs inside a library.
- Internal rule composition for a service.

Do not choose an internal DSL simply because it is concise. If method chaining creates confusing overloads, deeply nested lambdas, and unreadable compile errors, the API may be worse than a simple configuration.

## 13. When Should You Choose an External DSL?

An external DSL is suitable when:

- Users should not have to know the host language.
- Syntax close to business language is needed.
- The set of allowed expressions must be restricted.
- DSL files need to be stored, reviewed, and versioned independently.
- Multiple applications or runtimes need to read the same format.
- Dedicated tooling such as an editor, formatter, linter, or language server is required.

Examples:

- Policy languages.
- Rule engines.
- Workflow definitions.
- Specialized query languages.
- Infrastructure or product configuration languages.

Costs to account for:

- Grammar and parser.
- AST and semantic checker.
- Error reporting.
- IDE support.
- Versioning and migration.
- Security review.
- Test matrix.
- Documentation and user training.

An external DSL can provide better syntax, but it requires a team taking long-term product ownership of the language.

## 14. When Should You Not Build a Custom DSL?

Do not create a new DSL if a simpler solution already suffices:

- A schema-validated YAML/JSON configuration.
- A small fluent API.
- A clear set of enums and options.
- An existing SQL query or query builder.
- A battle-tested expression library.
- A pure function with clear parameters.

Signs of overengineering:

- The grammar only covers a few configuration fields.
- Users must learn a new language just to change one value.
- There are multiple ways to write things without adding real capability.
- Error messages are harder to understand than a regular API.
- The DSL must expose nearly the entire host language to be expressive enough.
- Versioning and tooling costs exceed benefits.

A useful rule of thumb: create a dedicated language only when the domain has a vocabulary, structure, and rules stable enough to justify a new abstraction.

## 15. Declarative Configuration, Fluent APIs, and DSLs

These forms can overlap, though each has a different focus.

| Form | Goal | Expression style | Consumer |
|---|---|---|---|
| Configuration | Choose values and options | YAML, JSON, properties | Config loader / framework |
| Fluent API | Chain readable operation calls | Method chaining | Host runtime |
| Internal DSL | Describe domain via host syntax | Lambdas, builders, extensions | Host compiler and library |
| External DSL | Dedicated syntax for a domain | Custom grammar | Parser and engine |
| General-purpose language | Solve many kinds of problems | General-purpose syntax | General compiler/interpreter |

A schema-validated YAML file can be a configuration language without necessarily being a rich expression DSL. Once you start adding conditions, operators, functions, and control flow, the system is moving closer to a DSL and must handle semantics, security, and versioning accordingly.

## 16. Design Example: A Simple Query DSL

Suppose you need a DSL that only allows reading a list of orders. Initial scope:

- Read only from a few registered entities.
- Use only allowlisted fields.
- Support only comparison and logical operators.
- No update/delete commands.
- Limit the number of returned rows.

Source:

~~~text
from Order
where status == PAID and total >= 1000
select id, customerId, total
limit 100
~~~

### 16.1. Simplified Grammar

~~~text
query       ::= "from" entity
                "where" expression
                "select" fields
                ["limit" integer]

expression  ::= term ("and" term)*
term        ::= field operator literal
operator    ::= "==" | "!=" | ">" | ">=" | "<" | "<="
fields      ::= field ("," field)*
~~~

This grammar intentionally limits `and` and does not yet support `or`, parentheses, or functions. Starting with a small subset makes semantics easier to verify and predict.

### 16.2. Semantic Validation

After parsing, the engine checks:

- Is `Order` in the entity allowlist?
- Are `status`, `total`, `id`, and `customerId` permitted fields?
- Is `PAID` a valid enum value of `status`?
- Can `1000` be compared with the type of `total`?
- Is `limit` within the allowed bounds?
- Does the caller have permission to read `Order`?

Syntactically valid source that uses a nonexistent field must still be rejected.

### 16.3. Execution Plan

After validation, the compiler can produce a plan:

~~~text
Scan Order
  |
  v
Filter status = PAID
  AND total >= 1000
  |
  v
Project id, customerId, total
  |
  v
Limit 100
~~~

The plan can be translated into parameterized SQL or run via an internal query engine.

### 16.4. Permission Boundaries

This DSL does not allow authors to call arbitrary Java methods. It only exposes defined entities, fields, operators, and operations.

That forms a security boundary. If functions like `fetchUrl` or `executeScript` are added later, permissions and resource limits must be re-evaluated before deployment.

## 17. Designing the DSL API Like a Product

Whether internal or external, a DSL needs a stable contract.

Design questions:

- Who writes the DSL?
- What skills do they have?
- Which domain is permitted to be described?
- Which concepts need dedicated names?
- Which expressions are prohibited?
- What are the default values?
- Are errors caught at compile time or runtime?
- Is preview/dry-run needed?
- Who owns versioning and migration?
- How will usage and errors be measured?

### 17.1. Vocabulary Must Match the Domain

Names like `customer`, `order`, `quota`, and `retry` are easier to understand than implementation names like `table_17` or `internalFlag2`.

However, do not create too many synonyms. One concept should have a stable name, documentation, and consistent semantics.

### 17.2. Defaults Must Be Explicit

If timeout, retry, or limit is not declared, the DSL must specify defaults.

Defaults can affect behavior and safety. Surface defaults in documentation, diagnostics, or normalized representations so users know what the engine will do.

### 17.3. Do Not Hide Side Effects

If a DSL can write data or call services, users must know:

- What actions can happen?
- What are the ordering and transaction boundaries?
- Are there retries?
- Is there idempotency?
- Is there compensation?
- Does dry-run trigger side effects?

A language describing business behavior should make the effects of expressions explicit instead of making users guess.

## 18. Decision and Implementation Process for a DSL

When considering building a DSL, follow this sequence:

1. **Define the domain:** which problem repeats often enough to warrant a dedicated language?
2. **Identify the users:** developers, operators, analysts, or business users?
3. **Clarify intent:** do they need to describe outcomes, rules, queries, or workflows?
4. **Check existing solutions:** are configuration schemas, fluent APIs, or libraries sufficient?
5. **Choose internal or external:** based on host language, audience, and tooling requirements.
6. **Bound the vocabulary:** expose only necessary entities, fields, operators, and commands.
7. **Define semantics:** types, nulls, precedence, errors, side effects, and defaults.
8. **Build parser or API:** preserve source locations and inspectable structure.
9. **Create an AST or typed representation:** separate syntax from execution.
10. **Semantic validation:** check names, types, invariants, and capabilities.
11. **Choose execution model:** interpreter, compiler, or translator.
12. **Apply resource/security limits:** timeouts, quotas, allowlists, and sandboxes.
13. **Design diagnostics and tooling:** formatter, linter, preview, editor support.
14. **Version the contract:** compatibility, deprecation, and migration.
15. **Test:** parser, semantics, differential, fuzz, and end-to-end tests.
16. **Measure value:** readability, defect rate, performance, and maintenance cost.

## Conclusion

A DSL is a specialized language that helps express domain concepts with fitting vocabulary and structure. An internal DSL leverages the host language's syntax, compiler, and tooling; an external DSL has its own grammar and parser, giving better control over syntax and audience while requiring investment in ASTs, semantic analysis, diagnostics, security, and versioning.

Syntax is only part of the design. Semantics must clearly specify types, nulls, precedence, defaults, permissions, and side effects. External DSLs need bounded parse, validate, and execute pipelines; internal DSLs need clearly typed APIs without letting method chaining hide confusing behavior.

Choose an internal DSL when the host language and a fluent API are sufficient, and choose an external DSL when an independent language is needed for a specific domain and audience. If existing configuration or APIs already solve the problem, there is no need to build a new parser. A good DSL narrows the gap between domain intent and execution while keeping behavior testable, predictable, and evolvable.
