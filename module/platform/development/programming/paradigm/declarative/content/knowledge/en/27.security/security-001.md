# Distinguishing Input Data from Executable Code or Specification Structures

Declarative programming allows users to describe desired results, conditions, or states. SQL describes the set of rows to query; Java Stream describes transformations over data; logic/constraints describe rules; DSLs represent domain-specific languages; desired-state configuration describes the target system state to achieve.

This descriptive capability creates an important security boundary: **untrusted input must be treated as data, unless the application explicitly allows it to become a specification structure with controlled grammar, types, permissions, and execution scope.**

A character string might only be a customer name value, but if concatenated into SQL, a shell command, or a script expression, that same string can be interpreted as syntax. A YAML file might look like mere configuration, but if a configuration field allows selecting an arbitrary class, plugin, path, or hook, it can drive privileged actions.

Safety does not come from calling input “declarative”, “configuration”, or “query”. Safety comes from how the application parses, validates, authorizes, and executes that structure.

## 1. Three Categories of Input to Distinguish

In a declarative system, at least three categories should be distinguished:

| Category | Examples | Trust Level and Handling |
|---|---|---|
| Data value | Customer name, amount, creation date, search string | Treat as data; validate type/domain and bind/encode by context |
| Specification structure | Field, operator, grouping, sort direction in a DSL | Accept only allow-listed grammar and vocabulary |
| Executable capability | Function, plugin, script, action, class, or backend operation | Allow only registered and authorized capabilities |

A single request can contain all three categories. For example, an order filter has:

- Value: the status to filter is PAID.
- Structure: the status field, equality operator, and AND operation.
- Capability: the function allowed to be called or the action allowed to be performed.

Do not assume everything sent in the same JSON object is a data value. A field named operation, function, or target can alter system behavior and must be controlled as structure or capability.

## 2. Trust Boundaries in a Declarative Pipeline

A secure pipeline typically has the following stages:

~~~text
Untrusted input
      |
      v
Parse / Decode
      |
      v
Typed AST / Config object
      |
      v
Structural validation
      |
      v
Semantic validation
      |
      v
Authorization + tenant scope
      |
      v
Validated specification
      |
      v
Plan / Compile
      |
      v
Execution boundary
      |
      v
External systems / Side effects
~~~

Each stage must have its own responsibility:

- Parse/decode determines whether the input conforms to the format and grammar.
- Structural validation restricts allowed nodes, fields, and structures.
- Semantic validation checks types, references, and meaning.
- Authorization determines what the current principal may do on which resources.
- Planning/compilation translates the validated specification into a backend plan.
- The executor performs I/O or side effects at a clear boundary.

Do not let the parser call the database directly, the validator send messages, or a pretty printer execute functions. Separating stages makes testing and auditing easier while reducing the risk that input triggers actions before being validated.

## 3. Why “Input Is Data” Matters

Computers do not inherently know whether a string is a customer name or part of a command. Meaning depends on where the string is placed:

~~~text
Data value:
  customer_name = "An"

Structural string:
  WHERE customer_name = ?
~~~

If the application binds the value, the database treats it as a literal. If the application concatenates the string into the SQL statement, characters inside the value can alter the statement structure.

General principles:

1. Keep code/syntax fixed in the program or in a controlled grammar.
2. Pass user values through parameter binding or typed data APIs.
3. If users need to choose structure, map the choice to an enum, AST node, or allow-list.
4. Do not turn arbitrary strings into source code via eval, a script engine, or reflection.
5. Verify permissions on resources and actions after the structure has been parsed.

## 4. SQL Injection: Data Interpreted as Syntax

Unsafe example:

~~~java
String sql =
    "SELECT id, total FROM orders WHERE customer_name = '"
    + customerName
    + "'";

Statement statement = connection.createStatement();
ResultSet result = statement.executeQuery(sql);
~~~

Here `customerName` is concatenated directly into SQL syntax. If the input contains quotes or SQL operators, it can alter the meaning of the query.

Safer example:

~~~java
String sql =
    "SELECT id, total FROM orders WHERE customer_name = ?";

try (PreparedStatement statement =
         connection.prepareStatement(sql)) {
    statement.setString(1, customerName);
    try (ResultSet result = statement.executeQuery()) {
        // Read results
    }
}
~~~

Placeholders separate values from the statement. The database receives the SQL structure and parameter values separately. A value containing special characters is still processed as data.

Prepared statements are an important measure, but they do not solve every problem by themselves:

- Identifiers such as table/column names usually cannot be bound as placeholder values.
- Sort directions or operators cannot be taken arbitrarily from input.
- Queries still require authorization, tenant scoping, and resource limits.
- Dynamic SQL inside stored procedures can still suffer from injection if strings are concatenated unsafely.

## 5. Identifiers and Dynamic Structures Require an Allow-List

Suppose the UI allows users to sort orders by a field:

~~~java
String orderBy = request.orderBy();
String sql = "SELECT id, total FROM orders ORDER BY " + orderBy;
~~~

A column name cannot be replaced with a placeholder like an ordinary value. The right approach is to map the user's choice to a set of identifiers allowed by the application:

~~~java
enum OrderSort {
    CREATED_AT("created_at"),
    TOTAL("total"),
    CUSTOMER_NAME("customer_name");

    final String sqlColumn;

    OrderSort(String sqlColumn) {
        this.sqlColumn = sqlColumn;
    }
}
~~~

Then parse the choice into the enum and only interpolate identifiers taken from the enum:

~~~java
OrderSort sort = parseAllowedSort(request.orderBy());
String direction = request.descending() ? "DESC" : "ASC";

String sql = """
    SELECT id, total
    FROM orders
    ORDER BY %s %s
    """.formatted(sort.sqlColumn, direction);
~~~

Here both sort and direction are constrained to valid choices. Filter values must still be bound with `PreparedStatement`.

An allow-list must be applied to:

- Table, column, and schema names.
- Sort directions and operators.
- Callable functions.
- Join targets or relations.
- Backends or execution modes.
- Actions and resource types.

Do not rely on a deny-list like “strip semicolons” as the primary defense. SQL/DSL grammars have many ways to express structure; an allow-list grounded in a controlled data model is easier to evaluate.

## 6. Parameter Binding Is Not Manual Escaping

Escaping tries to turn a string into a safe literal in a specific context. Parameter binding keeps values separate from query syntax, so it is usually the better choice.

Escaping is error-prone because each context has its own rules:

- SQL string literal.
- LIKE pattern.
- JSON string.
- HTML text or attribute.
- Shell argument.
- Regular expression.
- URL component.

A string escaped for a SQL string literal is not automatically safe when placed into a shell or HTML. Use typed APIs and encoders suited to the exact context; do not build a single generic sanitize function for all input types.

With SQL `LIKE`, parameter binding prevents the value from breaking out into SQL syntax, but `%` and `_` still carry `LIKE` wildcard semantics. If literal string matching is required, escape wildcards according to the DBMS rules and specify an appropriate `ESCAPE` character.

## 7. DSL: Allowing Users to Describe Structure Within a Restricted Grammar

A query DSL might allow:

~~~text
status == "PAID" AND total > 1000
~~~

Users may choose:

- Fields within the public schema.
- Operators within the allowed operator set.
- Type-compatible literal values.
- AND/OR/NOT grouping within the grammar.

Users must not arbitrarily supply:

- Arbitrary Java classes or methods.
- Verbatim SQL fragments.
- Shell commands.
- Reflection targets.
- Arbitrary file paths or network endpoints.
- Actions exceeding the principal's permissions.

The parser should produce a typed AST:

~~~text
And
├── EqualTo
│   ├── FieldRef("status")
│   └── StringLiteral("PAID")
└── GreaterThan
    ├── FieldRef("total")
    └── NumberLiteral(1000)
~~~

The engine handles each defined node. There is no need—and it is unsafe—to use `eval` to run raw DSL strings as Java or JavaScript code.

## 8. The Parser Must Consume All Input

A secure parser must reject trailing input after a valid expression. If the parser only processes a prefix and ignores remaining tokens, the caller may believe the entire request was checked while the tail was never understood.

A top-level parser should:

1. Parse the expression according to the grammar.
2. Verify the next token is EOF.
3. Reject trailing tokens with a source location.
4. Bound source length, token count, and nesting depth.

For example:

~~~text
status == "PAID" unexpectedToken
~~~

Must be rejected instead of silently returning an AST for the status equality part.

The parser must handle escapes, Unicode, parentheses, and precedence accurately. A buggy parser can produce an AST different from the author's intent, leading to incorrect security decisions.

## 9. Typed AST: Do Not Let Free-Form Strings Drive the Engine

A well-designed AST represents fields and operators with concrete nodes/types:

~~~java
sealed interface Expr
    permits EqualTo, GreaterThan, And, Or, FieldRef, Literal {
}

record FieldRef(FieldDescriptor<?> field) implements Expr {}
record Literal<T>(T value, ValueType<T> type) implements Expr {}
record EqualTo(Expr left, Expr right) implements Expr {}
record GreaterThan(Expr left, Expr right) implements Expr {}
record And(List<Expr> terms) implements Expr {}
record Or(List<Expr> terms) implements Expr {}
~~~

`FieldDescriptor` is retrieved from the application's schema registry. It can carry backend names, data types, read permissions, and metadata; the caller does not specify class names or SQL column names directly.

A typed AST helps:

- Detect type mismatches before execution.
- Block unsupported operators on a type.
- Separate literals from structure.
- Verify fields belong to the allowed schema.
- Compile to a backend using parameter binding.
- Restrict which nodes can appear.

Sealed types or records do not guarantee safety by themselves. If the AST is constructed from JSON or an untrusted source, node types, values, depth, and permissions must still be validated.

## 10. Semantic Validation Before Execution

A grammatically valid expression can still be semantically invalid:

~~~text
total > "very high"
unknownField == "X"
internalRiskScore > 90
~~~

The validator needs to check:

- The field exists in the schema granted to the request.
- The field is allowed in the current context and tenant.
- Types on both sides are compatible.
- The operator is supported on that type.
- Functions are registered and match their signatures.
- The root expression has an appropriate result type, such as BOOLEAN.
- Null/missing semantics are defined.
- Node count, depth, and estimated cost are within limits.

The validator should return diagnostics with code/path/source span. It should not execute queries or invoke functions with side effects.

## 11. Function Registry Instead of Arbitrary Method Calls

A DSL should not invoke Java methods by user-supplied names:

~~~java
Class<?> type = Class.forName(userInput);
Method method = type.getMethod(methodName, arguments);
method.invoke(target, arguments);
~~~

This capability is far too broad: input can pick classes and methods the application never intended to allow.

Instead, use a function registry:

~~~java
FunctionRegistry registry = FunctionRegistry.builder()
    .register("lower", LowerFunction.INSTANCE)
    .register("contains", ContainsFunction.INSTANCE)
    .register("dateAdd", DateAddFunction.INSTANCE)
    .build();
~~~

Each function declares:

- Public name.
- Argument types and arity.
- Result type.
- Required permission or scope.
- Purity/determinism.
- Cost or resource budget if needed.
- Which backends it can compile to.

Do not register a function merely because it exists on the classpath. Expose only the minimum capabilities required for the DSL.

## 12. Configuration Data Does Not Equal Harmless Configuration

YAML, JSON, TOML, and XML are often viewed as data. Yet a configuration file can control:

- Classes or plugins loaded.
- Commands executed.
- Files read/written.
- Endpoints called.
- Permissions or roles granted.
- Worker counts, concurrency, and memory limits.
- Secrets or credentials passed to components.
- Resources created, modified, or deleted by controllers.

Therefore, the impact of every field must be evaluated, not just the file format. A configuration may be data at the serialization layer yet become a capability request when interpreted by a controller.

Safer configuration example:

~~~yaml
report:
  source: orders
  fields:
    - order_id
    - total
  filter:
    field: status
    operator: equals
    value: PAID
~~~

The application must verify `source`, `field`, and `operator` against a registry; `value` is parsed according to the field's type. Do not allow arbitrary fields like `className`, `script`, `shell`, or `constructor` to be added and executed.

## 13. Schema Validation and Strict Configuration

When reading configuration, an explicit schema should define:

- Required and optional fields.
- Types and domains/ranges.
- Allowed enum values.
- Default values.
- Unknown-field policy.
- Maximum lengths/sizes.
- Schema version.
- Relationships between fields.

For security-sensitive configuration, consider rejecting unknown fields instead of silently ignoring them. A typo in `requireApproval` could cause the system to fall back to a weaker default without the operator noticing.

Schema validation does not replace authorization. A schema-valid configuration can still request a resource or action the sender is not permitted to perform.

## 14. Deserialization and Polymorphic Types

Do not deserialize untrusted data into arbitrary object graphs. Polymorphic deserialization mechanisms can let callers choose runtime types or trigger unexpected constructors/callbacks.

Principles:

- Use simple DTOs or data records.
- Restrict allowed deserialization types with an allow-list.
- Do not enable broad default typing for untrusted data.
- Do not accept arbitrary class names from `$type`, `@class`, or equivalent fields.
- Check size, depth, and element counts before constructing large object graphs.
- Separate input DTOs from domain objects that carry methods or capabilities.

Even after deserialization, semantic validation and authorization are still required. Constructing an object does not mean the request is valid.

## 15. Java Stream: Data Can Flow Through Trusted Code

Java Stream describes a processing pipeline:

~~~java
List<Order> paidOrders = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .filter(order -> order.total().compareTo(limit) > 0)
    .toList();
~~~

Here the lambdas are executable code written by the application. `orders` and `limit` are data values. Users can supply `limit` via a request, but should not submit arbitrary Java lambdas or expressions for the server to run.

A Java `Predicate` is executable code, even though it looks like a declarative condition. If users need to define conditions, parse a DSL into an AST and let an evaluator execute only allowed nodes.

Do not use `peek`, reflection, or a script engine as a security boundary. The Stream API is not a sandbox; a lambda can read files, make network calls, or mutate state if the code has permission to do so.

## 16. Logic Rules and Constraints: Rules Can Also Contain Capabilities

A declarative rule:

~~~text
IF order.total > 1000000
THEN require_approval("manager")
~~~

The condition part may be a data expression. The action part is a capability with business impact.

The engine should separate:

1. Parsing the rule.
2. Validating fields, types, and rule dependencies.
3. Checking whether the principal is allowed to register or trigger the rule.
4. Evaluating the pure condition.
5. Producing a decision/action request.
6. Performing a final permission check in the executor and running the action.

Do not let rules call arbitrary methods. Actions must belong to a registry with parameter schemas, authorization, and auditing.

Constraint solvers also need resource limits: number of variables, number of constraints, search time, and memory. A valid specification can create an overly expensive problem; this is an availability risk.

## 17. Desired-State Configuration and Reconciliation

A desired-state system describes the target state; then a controller compares desired state against observed state and performs actions to bring the system to the target state.

~~~text
User configuration
       |
       v
Schema + policy validation
       |
       v
Desired state
       |
       v
Controller / Reconciler <--- Observed state
       |
       v
Authorized action plan
       |
       v
External resources
~~~

A configuration might request creating a database, opening a network port, granting a role, or deleting a resource. Therefore:

- Accept only registered resource types and fields.
- Check namespace/tenant ownership.
- Check permissions on each action.
- Enforce policies for create/update/delete.
- Restrict controller permissions according to least privilege.
- Audit desired state, observed state, and action plans.
- Handle drift and retries idempotently.

Do not let configuration submitters arbitrarily choose the controller's service account, credentials, or execution identity.

## 18. Authorization Must Be Bound to Principal and Resource

Authentication answers who the caller is; authorization answers what the caller is allowed to do on which resource.

A query DSL must verify:

- Current principal.
- Tenant/organization scope.
- Dataset/table being accessed.
- Fields being read.
- Allowed operations.
- Row-level policy.
- Row and cost limits.

Do not trust `tenantId`, `role`, or `userId` sent by the client inside the AST if those values determine permissions. Obtain the principal from the authenticated security context and enforce tenant scope on the server.

For example, a user may be authorized to read orders in tenant A, but must not be able to select tenant B by editing JSON. Tenant filters must be applied from trusted context rather than relying on arbitrary client predicates.

## 19. Authorization and the Optimizer

Authorization must be preserved across normalization and optimization:

- Tenant isolation predicates must not be eliminated.
- Row-level security must remain effective during AST rewrites.
- The optimizer must not turn an unreadable field into an observable one.
- Plan caches must be keyed by the appropriate principal/role/policy context.
- A plan compiled for one tenant or schema must not be misreused for another tenant.

One design pattern is to separate server-injected policy predicates from user-supplied filters and combine them with a node the caller cannot remove. Even so, the backend must still enforce the actual policy rather than relying solely on the UI or client.

Tests must verify that rewrites preserve security predicates and that the plan cache does not leak data across tenants.

## 20. Least Privilege and Capability-Based Design

Least privilege means each component has only the minimum permissions needed for its task.

Capability-based design restricts actions via explicitly granted capability objects or interfaces. For example, an evaluator receives only:

~~~java
interface ReadOnlyDataView {
    Optional<Object> get(FieldDescriptor<?> field);
}
~~~

It does not receive the entire application service, database connection, or filesystem handle.

An executor grants a specific action:

~~~java
interface ApprovalGateway {
    ApprovalResult requestApproval(OrderId orderId, Role role);
}
~~~

Do not pass a general service locator into DSL functions. If a function has the capability to send email, it should only receive an email-sending interface with appropriate recipient/template limits.

## 21. Separating Pure Evaluation from Side Effects

Declarative conditions and expressions should be evaluated as purely as possible:

~~~text
Validated AST + trusted context
             |
             v
       Pure evaluation
             |
             v
       Decision / Plan
             |
             v
       Authorization
             |
             v
       Effectful executor
             |
             v
       External system
~~~

Benefits:

- The evaluator can be tested without a database or network.
- Plans can be dry-run and explained.
- Decisions can be audited before taking action.
- Retries/idempotency can be applied in the executor.
- Timeouts and resource quotas can be controlled.

If a function inside a predicate sends messages or writes data directly, the optimizer can alter invocation counts via reordering, short-circuiting, or caching. Therefore, functions with side effects must be modeled as explicit actions, not hidden inside Boolean expressions.

## 22. Command Injection and Process Execution

The data/code principle also applies when an application invokes external processes. Do not concatenate user strings into shell commands:

~~~java
String command = "report-tool --name " + userName;
new ProcessBuilder("sh", "-c", command).start();
~~~

Here the application deliberately passes the string to a shell via `-c`. Shells have their own grammar; spaces, quotes, and metacharacters can change how the command is parsed. `Runtime.exec(String)` does not automatically invoke a shell on every platform, but it can still cause argument-splitting bugs or option injection; shell injection risk arises explicitly when the application invokes `sh -c`, `cmd /c`, or an equivalent shell.

If a program must be run, use an API that passes the executable and arguments separately, avoiding an intermediate shell:

~~~java
// TRUSTED_REPORT_TOOL is an executable path configured and allow-listed by the application.
ProcessBuilder builder = new ProcessBuilder(
    TRUSTED_REPORT_TOOL.toString(),
    "--name",
    validatedName
);
Process process = builder.start();
~~~

The executable path should be fixed or taken from an allow-list. Separating arguments prevents the shell from interpreting metacharacters, yet the target program may still interpret a value starting with a hyphen as a new option. If the CLI supports it, use an end-of-options delimiter such as `--` before positional values; otherwise, validate against the program's grammar/domain. Separating arguments does not replace authorization. Do not let users arbitrarily choose the executable, working directory, environment variables, or out-of-scope file paths.

If a shell is strictly required for a special task, a dedicated design with grammar/argument validation and least privilege is needed; manual escaping is not a safe substitute.

## 23. Path Traversal and Resource References

A DSL or configuration might allow file references:

~~~yaml
source:
  type: file
  path: reports/daily.csv
~~~

If a user path is concatenated onto a root directory without validation, path components can escape the permitted area.

Measures:

- Prefer server-managed resource IDs over arbitrary paths.
- Canonicalize/normalize paths and verify they remain within the allowed root.
- Handle symbolic links according to an explicit policy.
- Avoid check-then-open patterns if an attacker can swap a symlink between check and open; prefer APIs that open files safely relative to a trusted directory handle/root.
- Disallow arbitrary `file` schemes or URI schemes.
- Bound file sizes and file types.
- Check read/write permissions at the time of use.

Do not merely check whether the string contains `..`; path normalization, platform separators, and symbolic links can bypass naive checks.

## 24. Resource Exhaustion from Valid Specifications

An expression free of injection can still cause denial of service:

- An AST with millions of nodes.
- Deep nesting causing stack overflow.
- Regex with catastrophic backtracking.
- Joins or cross products producing huge intermediate results.
- Constraint solvers searching too long.
- Functions calling remote services repeatedly.
- Queries without row/time limits.
- Reconciliation continuously creating and deleting resources.

Limits must be enforced across multiple layers:

| Resource | Example Limits |
|---|---|
| Source text | Maximum bytes/chars |
| Parser | Token count, nesting depth, parse time |
| AST | Node count, fan-out, literal size |
| Semantic validation | Symbol/function count and time |
| Query plan | Cost budget, row limit, join count |
| Execution | Timeout, concurrency, memory, network |
| Rule/solver | Constraint count, search time, memory |
| Reconciliation | Rate limit, retry budget, action count |

Limits must be sized for the workload and enforced on the server. Client-side validation only aids UX and is not a security barrier.

## 25. Regular Expressions and High-Complexity Functions

Regex is an example of a data structure that can control the amount of work performed. User-supplied patterns can trigger catastrophic backtracking on certain inputs.

If regex is allowed:

- Support only a safe subset if possible.
- Limit pattern length and input length.
- Use an engine with timeouts or appropriate complexity bounds.
- Do not run untrusted regex on request-serving threads without limits.
- Enforce per-user/tenant quotas.

Functions such as sort, recursive traversal, graph reachability, and solvers also need cost models or execution budgets. A small AST does not necessarily have a low execution cost.

## 26. Serialization, Caching, and Plan Reuse

ASTs or execution plans may be serialized for caching or transmission between services. Controls are needed for:

- Schema version and DSL version.
- Allowed node types.
- Type/value validation upon deserialization.
- Principal and tenant context.
- Policy version.
- Function registry version.
- Backend/dialect version.
- Expiration and invalidation.

Do not cache a plan solely by source text if authorization or schema depends on the user/tenant. Two callers can submit the same string while holding different permissions.

Plan cache keys may need to include schema version, policy context, or capability sets. Never place secrets or raw credentials in serialized ASTs.

## 27. Error Messages and Logging Must Not Leak Data

Diagnostics are helpful but can inadvertently contain:

- PII values or secrets.
- SQL with sensitive literals bound.
- Internal field names.
- Tokens/credentials in configuration.
- Absolute paths or internal endpoints.
- Payload contents.

Log error codes, source spans, query/plan IDs, and redacted metadata. Do not log full requests by default.

If storing DSL source is necessary to reproduce errors:

- Define the purpose and retention period.
- Redact sensitive literals.
- Restrict log read access.
- Do not put secrets into metric labels.
- Use correlation IDs that contain no personal information.

Client messages should suffice to fix errors without revealing schemas, policies, or resources the caller is not authorized to know about.

## 28. Security Testing for the Data/Code Boundary

Tests should cover both positive and negative cases:

### Parser and AST

- Trailing tokens after an expression are rejected.
- Node types outside the allow-list are rejected.
- Overly long/deep inputs return controlled diagnostics.
- Escapes and Unicode do not alter grouping.
- Literals cannot become SQL/operator syntax.

### SQL Compiler

- Values are always bound via parameters.
- Identifiers come only from the schema registry.
- Sorts/operators are mapped via enums.
- `LIKE` wildcards have correct semantics.
- Tenant predicates cannot be removed by the client.

### Semantic Validation and Authorization

- Unknown fields are rejected.
- Out-of-scope/cross-tenant fields are rejected.
- Unregistered functions cannot be invoked.
- Callers lacking permissions cannot trigger actions.
- When validation fails, the executor is never called.

### Execution and Availability

- Timeouts and concurrency limits take effect.
- Solvers/queries exceeding budgets are stopped.
- Retries do not create duplicates outside the contract.
- Cancellation releases resources.
- Queue/action counts are bounded.

## 29. Test Example: Data Cannot Alter SQL Structure

A test for a SQL compiler can verify that query structure and parameters stay separate:

~~~java
@Test
void bindsUserValueInsteadOfEmbeddingItInSql() {
    String userValue = "PAID' OR 'x'='x";

    CompiledQuery query = compiler.compile(
        equalTo(field("status"), literal(userValue))
    );

    assertEquals("status = ?", query.sql());
    assertEquals(List.of(userValue), query.parameters());
}
~~~

The test value contains characters that could carry meaning in SQL, yet the compiler must preserve it verbatim in the parameter list. The test does not need to execute an attack payload; what must be proven is that input does not alter query syntax.

## 30. Test Example: Dynamic Structure Comes Only from an Allow-List

~~~java
@Test
void rejectsUnknownSortField() {
    assertThrows(
        InvalidSortException.class,
        () -> sortResolver.resolve("total desc, (select 1)")
    );
}
~~~

A positive test is also required:

~~~java
@Test
void mapsAllowedSortFieldToKnownIdentifier() {
    SortSpec sort = sortResolver.resolve("TOTAL_DESC");

    assertEquals("total", sort.column());
    assertEquals(Direction.DESC, sort.direction());
}
~~~

The resolver does not return the raw request string. It returns a controlled structure for the compiler to use.

## 31. Test Example: Authorization Is Checked Before Side Effects

~~~java
@Test
void doesNotExecuteActionWhenCallerLacksPermission() {
    Principal viewer = principalWithRole("VIEWER");
    ActionSpec action = requestApproval(orderId, "manager");

    assertThrows(
        AccessDeniedException.class,
        () -> actionService.execute(viewer, action)
    );

    verifyNoInteractions(approvalGateway);
}
~~~

The test proves that an insufficiently privileged caller cannot cause the gateway to perform an action. In real systems, authorization must check resource ownership and tenant scope as well, not just role names.

## 32. Testing Desired-State Configuration

For controllers/reconcilers, test:

- Unknown resource types are rejected.
- Sensitive fields cannot be written by callers.
- Service accounts are chosen from policy, not arbitrary input.
- Delete actions require appropriate permissions.
- Action plans stay within quotas.
- Reconcile is idempotent when re-run.
- Drift does not cause the controller to loop actions indefinitely.
- Dry-run produces no side effects.
- The controller uses only granted capabilities.

Desired-state tests must distinguish validated desired state from observed state fetched from external systems. Observed state must also be treated as potentially faulty or stale input; external data must never be trusted unconditionally.

## 33. Common Anti-Patterns

| Anti-pattern | Risk | Alternative |
|---|---|---|
| Concatenating input into SQL | SQL injection | Prepared statements/parameter binding |
| Letting clients send arbitrary column names | Identifier injection and field exposure | Schema registry/allow-list |
| Using eval for a DSL | Arbitrary code execution | Parser + typed AST + restricted interpreter |
| Invoking reflection from class/method input | Arbitrary capability invocation | Function/action registry |
| Broad polymorphic type deserialization | Unexpected object/callback instantiation | DTOs and type allow-list |
| Treating YAML/JSON as harmless | Config triggers privileged actions | Schema, policy, authorization |
| Checking roles only in the UI | Authorization bypass | Server-side authorization |
| Caching plans without policy binding | Cross-tenant/data leak | Security-context-keyed cache |
| Predicate functions with side effects | Optimizer/retries change behavior | Separate pure evaluation and actions |
| Unbounded AST/query/solver | Resource exhaustion | Depth, node, cost, and timeout budgets |
| Logging raw requests | PII/secret exposure | Redaction and access control |

## 34. Secure Design Process

When adding a new capability to a DSL or configuration API:

1. Identify which inputs are data values, structures, and executable capabilities.
2. Write a restricted grammar/schema.
3. Parse into a typed AST or DTO without executing immediately.
4. Reject trailing tokens, unknown fields, and unsupported node types.
5. Validate types, domains, function signatures, and resource limits.
6. Obtain principal/tenant from a trusted security context.
7. Authorize resources, fields, and actions.
8. Compile using parameter binding and allow-listed identifiers.
9. Separate pure evaluation from effectful executors.
10. Enforce timeouts, quotas, concurrency limits, and cancellation.
11. Redact logs and protect plan/config caches.
12. Test injection, authorization bypass, tenant isolation, and resource exhaustion.

## 35. Review Checklist

Before release:

- Input values are never concatenated into syntactic positions.
- Identifiers/operators/functions/actions all use allow-lists.
- The parser consumes all input and enforces resource limits.
- The AST uses explicit types/nodes and does not accept arbitrary classes.
- Semantic validation checks schema, types, scope, and null semantics.
- Authorization is enforced server-side by principal and resource.
- Tenant predicates do not depend on client input.
- Plans/caches are bound to appropriate schemas and security contexts.
- Config/deserialization does not allow selecting arbitrary types or capabilities.
- Evaluators lack unintended I/O permissions.
- Executors form the side-effect boundary and include auditing.
- Queries, solvers, regexes, and reconciliation have timeouts/quotas.
- Errors/logs do not leak secrets or sensitive data.
- Security tests prove invalid input produces no side effects.

## Key Takeaways

In declarative systems, input data, specification structure, and executable capability are three distinct categories. SQL values must be bound; identifiers and operators must come from allow-lists. DSLs require parsers that consume all input, typed ASTs, semantic validation, and restricted function registries. Java Stream lambdas are executable code rather than data; YAML/JSON can also request privileged actions and must pass through schemas and authorization. Obtain principals/tenants from trusted contexts, keep evaluators pure, place side effects in executors, and bound resources. A specification should execute only when its structure, semantics, permissions, and resource budget are all valid.
