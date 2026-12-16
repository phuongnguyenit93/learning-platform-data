# Fluent APIs, Builders, and Conditions for Truly Declarative Models

An API can be written as a very readable chain of calls yet still execute each operation immediately when called. Conversely, an API can look like ordinary Java code while producing a data specification for an engine to validate, optimize, and execute later. Therefore, fluent syntax or the Builder pattern does not by itself make an API declarative.

In DSL design, the key question is: **does the API describe what the user wants, or does it force the user to direct every step of execution?** A declarative API typically represents intent as structured data or expressions; separates constructing the specification from evaluation and side effects; and allows validating correctness, composing conditions, and explaining results before execution.

This lesson focuses on fluent APIs, Builders, and conditions in Java. These are common tools for building internal DSLs, but they only deliver value when backed by consistent vocabulary, grammar, and semantics.

The examples use records and sealed interfaces, requiring Java 17 or later. Imports and some DSL factories/helpers are omitted to focus on structure; they are understood as supporting APIs already defined in the sample library.

## 1. Fluent API, Builder, and DSL Are Three Different Concepts

**Fluent API** is an API design style that allows chaining multiple calls to express an operation or a specification:

~~~java
query.select("id", "total")
     .where(statusIs("PAID"))
     .orderBy("createdAt");
~~~

The goal is to make calls read like a descriptive sentence. Methods typically return the current object or an object representing the next step.

**Builder pattern** is a design pattern for constructing an object with many attributes or configuration steps. A Builder typically lets you configure parts incrementally and then call `build()` to obtain the complete object:

~~~java
HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("https://api.example.test/orders"))
    .timeout(Duration.ofSeconds(3))
    .header("Accept", "application/json")
    .GET()
    .build();
~~~

**DSL (Domain-Specific Language)** is a specialized language for a domain. A DSL defines vocabulary, statement structure, and the meaning of each construct. Fluent APIs and Builders can be used to implement an internal DSL in Java.

| Concept | Answers the question | Example |
|---|---|---|
| Fluent API | How do users chain calls together? | `where(...).and(...).orderBy(...)` |
| Builder | How is a complex object constructed? | `builder().timeout(...).build()` |
| DSL | What are the statements and semantics of the domain? | Describing a query, policy, or pipeline |

A Builder does not have to be fluent; a fluent API can perform side effects immediately; a DSL can be written using annotations, YAML configuration, expressions, or Java APIs. Do not equate chaining syntax with declarativeness.

## 2. Fluent Syntax Does Not Automatically Create Declarative Semantics

Compare two APIs:

~~~java
// API that directly orchestrates each step
client.connect();
client.authenticate(token);
client.loadOrders();
client.filterPaidOrders();
client.sortByDate();
client.print();
~~~

~~~java
// API that describes a query
QuerySpec spec = query("orders")
    .where(eq("status", "PAID"))
    .orderBy(desc("createdAt"))
    .limit(20)
    .build();

List<Order> result = queryEngine.execute(spec);
~~~

The first API dictates the order of operations. Each call may mutate state or trigger side effects immediately. The second API constructs a `QuerySpec` representing intent; the engine receives that specification and decides how to execute it.

A fluent API can still be imperative:

~~~java
account.debit(100)
       .sendReceipt()
       .writeAuditLog();
~~~

This call chain reads easily, yet it may perform three side effects in sequence. It does not describe a plan that can be inspected beforehand.

Conversely, a declarative API does not require chaining:

~~~java
QuerySpec spec = new QuerySpec(
    "orders",
    List.of("id", "total"),
    new EqualTo("status", "PAID"),
    List.of(new Sort("createdAt", Direction.DESC)),
    20
);
~~~

The core point is the data structure and its semantics—not the number of dots in the statement.

## 3. Architectural Model for a Declarative API

A DSL can be organized into stages:

~~~text
Fluent API / Builder
        |
        v
Specification / AST
        |
        v
Static validation
        |
        v
Normalization / Optimization
        |
        v
Execution plan
        |
        v
Engine / Interpreter
        |
        v
Side effects at execution boundary
        |
        v
Result / Diagnostic
~~~

- Fluent APIs and Builders help users construct specifications.
- Specifications or ASTs store intent in an inspectable structure.
- Validation checks types, fields, operators, required conditions, and permissions.
- Normalization canonicalizes equivalent structures.
- The engine chooses an execution strategy suited to the backend.
- Side effects occur only at a defined execution step.

Separating these stages allows the system to print specifications, explain plans, test without accessing live systems, and swap backends without changing the public DSL.

## 4. Builders Producing Immutable Specifications

A Builder is typically a mutable object during the configuration phase. The resulting object should be immutable, or at least no longer modifiable by the Builder after `build()`.

Example specification:

~~~java
public record QuerySpec(
    String source,
    List<String> fields,
    Optional<Condition> condition,
    List<Sort> ordering,
    int limit
) {
    public QuerySpec {
        Objects.requireNonNull(source);
        Objects.requireNonNull(condition);
        fields = List.copyOf(fields);
        ordering = List.copyOf(ordering);
        if (fields.isEmpty()) {
            throw new IllegalArgumentException("Select at least one field");
        }
        if (limit < 1 || limit > 1000) {
            throw new IllegalArgumentException("Invalid limit");
        }
    }
}
~~~

Builder:

~~~java
public final class QueryBuilder {
    private final String source;
    private final List<String> fields = new ArrayList<>();
    private final List<Sort> ordering = new ArrayList<>();
    private Condition condition;
    private int limit = 100;

    private QueryBuilder(String source) {
        this.source = Objects.requireNonNull(source);
    }

    public static QueryBuilder from(String source) {
        return new QueryBuilder(source);
    }

    public QueryBuilder select(String... names) {
        fields.addAll(List.of(names));
        return this;
    }

    public QueryBuilder where(Condition next) {
        Objects.requireNonNull(next);
        condition = condition == null
            ? next
            : condition.and(next);
        return this;
    }

    public QueryBuilder orderBy(Sort sort) {
        ordering.add(Objects.requireNonNull(sort));
        return this;
    }

    public QueryBuilder limit(int value) {
        limit = value;
        return this;
    }

    public QuerySpec build() {
        return new QuerySpec(
            source, fields, Optional.ofNullable(condition), ordering, limit
        );
    }
}
~~~

Usage:

~~~java
QuerySpec spec = QueryBuilder.from("orders")
    .select("id", "total")
    .where(eq("status", "PAID"))
    .where(gt("total", 1000))
    .orderBy(new Sort("createdAt", Direction.DESC))
    .limit(20)
    .build();
~~~

In this example, the two `where` conditions are combined with `AND`. The Builder only collects information; `build()` creates a `QuerySpec`. It does not connect to the database, execute a query, or write business logs.

`QuerySpec` uses `Optional` to explicitly represent the absence of a filter condition. The engine must define whether this means reading the entire source or is forbidden by policy; for large or sensitive datasets, a mandatory predicate or a dedicated permission for full scans may be required.

This simplified example assumes types `Condition`, `Sort`, `Direction`, and functions `eq`/`gt` are already defined. In a real library, field names and value types must be validated against data source metadata.

## 5. Mutable Builders and Immutable Specifications Serve Different Roles

Builders are usually mutable because users need to incrementally add fields, conditions, and ordering. Specifications should be immutable so they can be:

- Shared across threads more safely.
- Cached or compared.
- Logged or serialized into diagnostics.
- Validated multiple times without being mutated.
- Executed by multiple backends.

Do not return the Builder's internal mutable collections directly. In `build()`, copy collections and validate data. If a specification contains nested mutable objects, `List.copyOf` alone is not enough to guarantee deep immutability; child nodes must also be immutable or copied.

A Builder should not retain references to external objects that could silently change after the specification is constructed. For example, if a condition references a `Map` managed by the caller, query contents could change after `build()`. Snapshot the data or use immutable value object types.

## 6. Method Chaining Should Express Meaningful Relationships

A good fluent API uses method names that express clear semantics:

~~~java
policy
    .when(eq("region", "VN"))
    .requireRole("operator")
    .and()
    .allowAction("read");
~~~

However, in the API above, it is unclear whether `and()` joins conditions, joins rules, or opens a new builder. Fluent syntax needs predictable grammar.

Design rules:

- Use consistent method names for the same meaning.
- Avoid overloads that give the same call multiple hard-to-distinguish semantics.
- Use return types that represent valid next steps.
- Avoid methods that cause side effects if their names look like configuration.
- Use value objects for structured concepts instead of free-form strings.
- Keep composable operations independent of execution operations.

For instance, `where()` should add a predicate to a specification. `execute()` or `submit()` is the execution point. If `where()` accesses the database on its own, users cannot tell when side effects occur.

## 7. Staged Builders and Return Types to Enforce Valid Ordering

A regular Builder allows calling `build()` before required fields are provided; errors are only caught at runtime. A Staged Builder uses multiple interfaces to restrict which methods are available at each stage.

Example API for creating an endpoint requiring both `path` and `method`:

~~~java
interface EndpointStart {
    EndpointMethod path(String path);
}

interface EndpointMethod {
    EndpointReady method(HttpMethod method);
}

interface EndpointReady {
    EndpointReady authenticated(boolean required);
    EndpointSpec build();
}
~~~

Usage:

~~~java
EndpointSpec endpoint = endpoint()
    .path("/orders")
    .method(HttpMethod.POST)
    .authenticated(true)
    .build();
~~~

Users cannot call `method()` before `path()`, or `build()` before supplying `method`, if the API only returns the corresponding interfaces. The compiler helps prevent certain invalid states.

Staged Builders work well when:

- There is a mandatory configuration order.
- Missing a value renders the specification uninterpretable.
- The API has a small number of clear states and manageable branching.

Do not create excessive stages for every option. A Builder with dozens of interfaces becomes hard to read and maintain. Use runtime validation for complex constraints or dependencies on external data.

## 8. Conditions Should Be Represented as Data

In a DSL, conditions typically describe when a rule or configuration section applies:

~~~java
Condition eligible =
    eq("country", "VN")
        .and(gte("age", 18))
        .and(not(eq("accountStatus", "BLOCKED")));
~~~

If `Condition` is an expression tree, the engine can inspect every node, validate fields, translate to SQL, optimize, or explain why the condition evaluated to true or false.

Another approach is using a Java `Predicate`:

~~~java
Predicate<User> eligible =
    user -> user.country().equals("VN")
        && user.age() >= 18
        && !user.blocked();
~~~

`Predicate` is convenient and type-safe at the Java level, but the engine cannot easily inspect what operations the lambda contains. A lambda might make HTTP calls, read the clock, mutate variables, or access the database. It is difficult to serialize, optimize, translate to SQL, or explain in detail.

If the DSL needs introspection, persistence, query translation, or optimization, represent conditions as an AST or structured specification rather than storing arbitrary lambdas alone.

## 9. AST for Composable Conditions

A simple condition model:

~~~java
public sealed interface Condition
    permits EqualTo, GreaterThan, IsNull, AllOf, AnyOf, Negated {

    default Condition and(Condition other) {
        return new AllOf(List.of(this, Objects.requireNonNull(other)));
    }

    default Condition or(Condition other) {
        return new AnyOf(List.of(this, Objects.requireNonNull(other)));
    }

    default Condition not() {
        return new Negated(this);
    }
}

public record EqualTo(String field, Object value)
    implements Condition {
    public EqualTo {
        Objects.requireNonNull(field);
        Objects.requireNonNull(value);
        if (field.isBlank()) {
            throw new IllegalArgumentException("Field is blank");
        }
    }
}

public record GreaterThan(String field, Number value)
    implements Condition {
    public GreaterThan {
        Objects.requireNonNull(field);
        Objects.requireNonNull(value);
        if (field.isBlank()) {
            throw new IllegalArgumentException("Field is blank");
        }
    }
}

public record IsNull(String field) implements Condition {
    public IsNull {
        Objects.requireNonNull(field);
        if (field.isBlank()) {
            throw new IllegalArgumentException("Field is blank");
        }
    }
}

public record AllOf(List<Condition> terms)
    implements Condition {
    public AllOf {
        Objects.requireNonNull(terms);
        if (terms.isEmpty()) {
            throw new IllegalArgumentException("Empty AND");
        }
        terms = List.copyOf(terms);
    }
}

public record AnyOf(List<Condition> terms)
    implements Condition {
    public AnyOf {
        Objects.requireNonNull(terms);
        if (terms.isEmpty()) {
            throw new IllegalArgumentException("Empty OR");
        }
        terms = List.copyOf(terms);
    }
}

public record Negated(Condition condition)
    implements Condition {
    public Negated {
        Objects.requireNonNull(condition);
    }
}
~~~

Factory methods can create nodes:

~~~java
static Condition eq(String field, Object value) {
    return new EqualTo(field, value);
}

static Condition gt(String field, Number value) {
    return new GreaterThan(field, value);
}

static Condition isNull(String field) {
    return new IsNull(field);
}
~~~

When called:

~~~java
Condition condition =
    eq("status", "PAID")
        .and(gt("total", 1000))
        .or(eq("priority", "URGENT"));
~~~

The result is an expression tree. It can be printed, validated, normalized, or translated into another query language. `AND`/`OR` precedence must be defined; with a method-chain API as above, expressions are grouped in call order. To state intent explicitly, use `allOf()`/`anyOf()` or group via intermediate variables.

`EqualTo` rejects a `null` value in this model. To check for null values, construct `IsNull` rather than `EqualTo(field, null)`; when compiled to SQL, `IsNull` translates to `IS NULL`. This avoids generating equality comparisons with `NULL` that have incorrect semantics in SQL. In a real library, nodes must also verify non-blank field names and ensure value types match metadata.

## 10. Boolean Conditions, Precedence, and Grouping

Conditions are commonly combined using `AND`, `OR`, and `NOT`. Precedence must be clear:

\[
A \land B \lor C
\]

Can be interpreted as:

\[
(A \land B) \lor C
\]

or:

\[
A \land (B \lor C)
\]

The two groupings are not equivalent. The DSL should provide explicit grouping:

~~~java
Condition condition =
    allOf(
        eq("tenant", tenantId),
        anyOf(
            eq("role", "ADMIN"),
            eq("role", "AUDITOR")
        ),
        not(eq("status", "DISABLED"))
    );
~~~

`allOf` and `anyOf` express structure directly without relying on implicit precedence. When printing or serializing the AST, preserve grouping so round-trips do not alter semantics.

## 11. Pure Predicates and Short-Circuiting

Conditions should be pure checks: given the same input data and context, they return the same result without mutating external state.

Pure predicate example:

~~~java
user -> user.age() >= 18
~~~

Impure predicate example:

~~~java
user -> {
    auditLog.write("checked user");
    return remoteRiskService.isAllowed(user.id());
}
~~~

The second condition has side effects and depends on an external system. If the engine reorders, re-evaluates, or skips branches via short-circuiting, the number of log entries or service calls can change.

For Boolean expressions:

- `AND` can short-circuit when the left side is false.
- `OR` can short-circuit when the left side is true.
- The optimizer may reorder predicates if semantics permit.

These transformations are only safe when predicates have no observable side effects and do not depend on evaluation order. If a condition must call an external service, model it as a separate evaluation step with timeouts, caching, and an error policy rather than hiding it inside a predicate.

## 12. Three-Valued Conditions and Null Values

Not every condition yields only `TRUE` or `FALSE`. When data contains `null` or missing fields, a predicate may evaluate to `UNKNOWN`.

SQL is an example: the expression `column = NULL` does not yield `TRUE`; comparisons with `NULL` typically produce `UNKNOWN`. You must use `IS NULL` or `IS NOT NULL`.

This should also be reflected in the DSL: do not let an `EqualTo` node with a `null` value compile into `=` with a bound null. Use dedicated nodes like `IsNull`/`IsNotNull` or define explicit null-safe semantics.

A DSL can choose:

- Two-valued Booleans with explicit definitions for missing/null.
- Three-valued `TRUE`/`FALSE`/`UNKNOWN` similar to SQL logic.
- A dedicated error result when data is insufficient to evaluate.

Example enum:

~~~java
enum TruthValue {
    TRUE, FALSE, UNKNOWN
}
~~~

If three-valued logic is chosen, define truth tables for `AND`, `OR`, `NOT`, and how `UNKNOWN` affects rules. Do not automatically treat `UNKNOWN` as `FALSE` everywhere; for security policies, default deny may be the safe choice, but it must be documented as policy evaluation rather than a general logical operator rule.

## 13. when/then: Conditions for Rules

A rule DSL can express applicability conditions and described actions:

~~~java
RuleSpec rule = rule()
    .when(
        eq("region", "VN")
            .and(gte("orderTotal", 1_000_000))
    )
    .then(requireApproval("manager"))
    .build();
~~~

Here `when()` accepts `Condition` data and `then()` accepts an `ActionSpec` that is also data. If `then()` accepted an arbitrary `Consumer` and ran it immediately, the API could turn imperative again.

These can be separated:

~~~java
RuleSpec spec = rule()
    .when(condition)
    .then(actionSpec)
    .build();

RuleResult result = ruleEngine.evaluate(spec, context);
~~~

The engine evaluates the condition and returns the action to perform or a decision. A separate executor carries out the side effects.

Separating evaluation from execution enables:

- Testing decisions without calling external systems.
- Explaining which rule matched.
- Auditing decisions.
- Running dry-runs.
- Checking permissions and limits before execution.
- Swapping executors without changing the DSL.

## 14. Separating Action Description from Action Execution

A pipeline DSL can describe:

~~~java
PipelineSpec pipeline = pipeline()
    .readFrom("orders")
    .filter(eq("status", "PAID"))
    .map(select("id", "total"))
    .writeTo("paid-order-report")
    .build();
~~~

`PipelineSpec` describes steps and data relationships. The engine can validate sources/targets, data types, permissions, and optimization opportunities before running.

If every method immediately opened a connection, read data, wrote files, or sent messages, the API would no longer be a pipeline description—it would be a sequence of operations.

Two separate API styles can be provided:

~~~java
PipelineSpec spec = pipelineBuilder.build();
ValidationReport report = validator.validate(spec);
ExecutionPlan plan = planner.plan(spec);
ExecutionResult result = executor.run(plan);
~~~

Not every application needs four separate classes. However, the responsibility boundaries must remain clear: building the specification, validating, planning, and executing.

## 15. Type-Safe DSLs and Early Error Detection

A DSL can validate certain conditions at compile time using Java types:

~~~java
Condition condition = eq("age", 18)
    .and(gt("total", 100));
~~~

However, if fields are passed as `String`, the compiler does not know whether `age` is a field of `User` or whether `total` is numeric. A more type-safe API can use field descriptors:

~~~java
record Field<T>(String name, Class<T> type) {}

final class UserFields {
    static final Field<String> STATUS =
        new Field<>("status", String.class);

    static final Field<Integer> AGE =
        new Field<>("age", Integer.class);
}
~~~

Generic factory:

~~~java
static <T> Condition eq(Field<T> field, T value) {
    return new EqualTo(field.name(), value);
}
~~~

Usage:

~~~java
Condition condition = eq(UserFields.STATUS, "ACTIVE")
    .and(eq(UserFields.AGE, 18));
~~~

Types help reduce field-and-value mismatch errors. For dynamic fields or schemas known only at runtime, runtime validation against metadata is still required.

## 16. Static Validation and Semantic Validation

Not every error can be caught at compile time. Validation should be divided into layers:

| Validation layer | Example | Timing |
|---|---|---|
| Syntax/type | Method exists, arguments have valid types. | Compile time or DSL parse time. |
| Structural | No missing source, no empty nodes. | When building the specification. |
| Semantic | Field exists, operator compatible with type. | Validation before execution. |
| Authorization | Caller has permission for source/field/action? | Before execution. |
| Runtime | Resource exists, backend available. | During execution. |

For example, `gt("status", 10)` may be syntactically valid Java if the API accepts `Object`, yet semantically invalid if `status` is a string. The validator needs metadata to catch this before generating SQL.

Validation errors should specify:

- The node or path in the specification.
- The field and operator involved.
- The expected type and received type.
- The metadata source used for checking.
- Possible remediation steps.

Do not wait for the database to return a cryptic error if the DSL already has enough information to fail early.

## 17. Preventing the DSL from Becoming SQL or Script Injection

A query DSL must never concatenate input strings into SQL:

~~~java
String sql =
    "SELECT * FROM users WHERE name = '" + userInput + "'";
~~~

This easily creates SQL injection vulnerabilities. Instead, the AST should preserve values as parameters:

~~~text
Condition:
  EqualTo(field = "name", value = userInput)

Compiled SQL:
  SELECT id, name FROM users WHERE name = ?

Parameters:
  [userInput]
~~~

Table names, column names, and operators cannot be bound like ordinary values. They must be selected from metadata or an allowlist, never taken directly from arbitrary input.

A safe engine must:

- Parameterize all literal values.
- Allowlist sources, fields, and operators.
- Check permissions by tenant and principal.
- Limit node count, AST depth, join count, and condition count.
- Enforce timeouts and resource limits.
- Disallow arbitrary callbacks accessing the database during validation.
- Never leak secrets in diagnostics or rendered queries.

A DSL does not guarantee security merely by having a fluent API. Security comes from grammar, type checking, authorization, and how the compiler generates backend commands.

## 18. Normalizing and Optimizing Specifications

When a specification is represented as an AST, the engine can apply controlled transformations:

- Flatten nested `AND` nodes.
- Deduplicate identical condition nodes if semantics allow.
- Normalize field names or literal types.
- Push predicates closer to the data source.
- Convert expressions into backend-executable forms.
- Detect conditions that are always false or always true.

Example:

~~~text
AND(
  EqualTo(status, "PAID"),
  AND(
    GreaterThan(total, 100),
    EqualTo(status, "PAID")
  )
)
~~~

Can be normalized to:

~~~text
AND(
  EqualTo(status, "PAID"),
  GreaterThan(total, 100)
)
~~~

Eliminating duplicate predicates is only safe if predicates are pure, evaluated in the same context, and have no side effects. If an AST contains callbacks or uncontrolled functions, the optimizer cannot arbitrarily reorder or eliminate them.

Every optimization must preserve semantics, including null handling, short-circuiting, error behavior, and meaningful ordering.

## 19. Error Model and Builder State

A Builder should distinguish between:

- Errors from calling API methods out of order or missing required fields.
- Structural errors in the specification.
- Semantic errors from incompatible metadata.
- Access permission errors.
- Runtime errors during engine execution.

Do not turn every failure into a generic `IllegalStateException`. Use specific exceptions or `ValidationIssue` entries with stable codes so callers can handle them.

A Builder must also specify whether it can still be used after `build()`:

- Can `build()` be called multiple times, producing a fresh snapshot each time?
- Does it transition to a frozen state and reject further edits?
- Is a builder factory provided to create a new builder from an existing specification?

Choose one semantics and test it. If `build()` returns an object sharing mutable lists with the Builder, subsequent edits can mutate previously built specifications.

## 20. Conditions Compose, but Not All Rules Are Additive

Predicates can usually be combined with `AND`/`OR`. However, business rules can conflict:

~~~text
Rule A: if region = VN then allow export
Rule B: if account = SUSPENDED then deny export
~~~

If both match, the outcome cannot be determined solely by `AND` or `OR`. The DSL needs policy-combining semantics:

- Deny overrides.
- Permit overrides.
- First applicable.
- Priority order.
- Conflict error.

Do not default to "last added rule wins" unless order is explicitly part of the contract. If order matters, express priority explicitly and provide an explain result.

## 21. When to Use Lambdas vs. When to Use an AST

| Need | Lambda/Predicate | AST/Specification |
|---|---|---|
| Local logic executed in Java | Suitable | May be too heavy |
| Ergonomic with domain objects | Very good | Requires field descriptors |
| Inspect or reprint specifications | Limited | Good |
| Serialize/persist specifications | Hard if lambdas are non-serializable | Straightforward if nodes are data |
| Translate to SQL or other backends | Hard | Suitable |
| Optimize/reorder | Unsafe without knowing lambda purity | Possible with explicit semantics |
| Check permissions/fields before execution | Hard | Favorable |
| Allow external user configuration | Limited | Better suited |

Both can be supported, provided they are clearly separated. Lambdas should only be accepted at extension points where the engine does not need introspection or optimization; if allowed, specify purity, timeouts, and access controls.

## 22. Testing Fluent APIs and Semantics

A DSL API needs testing for both syntax ergonomics and outcomes:

### API Ergonomics

- Are method names predictable?
- Does chaining read like a specification?
- Do return types guide users to valid next steps?
- Are there ambiguous overloads?
- Is it easy to construct invalid states accidentally?

### Builder Contract

- Required values are validated.
- Defaults are applied properly.
- Collections are copied.
- `build()` performs no I/O.
- Specifications are unaffected if the Builder continues to be used.
- Repeated `build()` calls have deterministic semantics.

### Condition Semantics

- `AND`, `OR`, `NOT`, and grouping are accurate.
- `Null`/`UNKNOWN` are handled properly.
- Predicates have no side effects.
- Rule conflicts follow the combining policy.
- Optimizations preserve semantics.

### Engine Integration

- Specifications are validated before execution.
- The compiler uses parameter binding.
- Fields and operators are allowlisted.
- Backends receive the proper query/plan.
- Execution timeouts and error mapping work accurately.
- Dry-runs produce no side effects.

Snapshot tests can help verify the AST or execution plan generated from a fluent call sequence. However, snapshots do not replace semantic outcome tests and security tests.

## 23. Common Design Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Assuming method chaining equals declarative | Side effects can happen immediately during calls. | Separate specification from execution. |
| Builder calling database in `build()` | Hard to test and impossible to dry-run. | `build()` should only construct value objects. |
| Storing only `Predicate` lambdas | Cannot inspect, serialize, or optimize. | Use an AST when the engine needs to understand conditions. |
| Allowing arbitrary callbacks in conditions | Side effects and evaluation order become hard to control. | Keep predicates pure or isolate extension points. |
| Using strings for all fields/operators | Type errors surface only at runtime; injection risks. | Use field descriptors and allowlists. |
| Not defining `AND`/`OR` precedence | Identical expressions can be interpreted differently. | Explicit AST grouping and `allOf`/`anyOf` methods. |
| Not defining null semantics | Inconsistent filtering or policy results. | Choose clear Boolean or three-valued logic. |
| Builder retaining mutable collections | Specifications can mutate after `build()`. | Deep copy or use immutable structures. |
| Optimizing predicates with side effects | Results change when reordered or short-circuited. | Only optimize pure expressions. |
| Merging evaluation and execution | Hard to dry-run, audit, and check permissions before side effects. | Separate decision/plan from executor. |

## 24. Process for Designing a Fluent DSL

1. **Identify the domain:** are users describing queries, policies, pipelines, workflows, or configurations?
2. **Choose vocabulary:** use field, operator, action, and relationship names familiar in the domain.
3. **Define grammar:** specify which calls are valid and which ordering is mandatory.
4. **Choose data model:** does the Builder construct an immutable specification or an AST?
5. **Design conditions:** represent `AND`/`OR`/`NOT`, grouping, `null`, and `unknown`.
6. **Separate stages:** build, validate, normalize, plan, and execute.
7. **Check types and permissions:** fields, operators, sources, actions, and tenant scope.
8. **Define side-effect boundaries:** only the executor performs externally visible actions.
9. **Specify semantics:** defaults, precedence, conflicts, errors, and evaluation order.
10. **Test:** API ergonomics, AST, validation, optimization, backend integration, and failure cases.
11. **Document:** provide examples, diagnostics, and specification explainability.
12. **Monitor in production:** measure build/validation/execution times and safely log plans.

## Key Takeaways

Fluent API is a chaining style; Builder is an object-creation pattern; DSL is the vocabulary, grammar, and semantics of a domain. These three elements can work together to build a declarative API, but pretty chaining is not enough. An API is truly declarative when it constructs a structured specification or AST, enables inspecting and composing conditions, separates building from execution, keeps predicates pure, and explicitly defines precedence, nulls, conflicts, and side-effect boundaries. Builders should produce immutable value objects; the engine evaluates and executes them. As a result, specifications can be validated, explained, optimized, tested, and portable across backends without forcing users to dictate every processing step.
