# Injection of Expressions, Templates, or Rules via Untrusted Data

In declarative programming, an application often receives a description and passes it to an engine for interpretation: a query, a conditional expression, a display template, a business rule, or a configuration. This approach is flexible because users can describe what they want without writing the entire algorithm. However, if untrusted data is concatenated into the syntactic portion and then parsed by the engine as code, the data can alter the program's meaning.

This is the injection vulnerability class. The core problem is not whether data contains special characters; the problem is that the application allows data to cross the boundary from value into executable syntax. A customer name, filter value, or description text can become part of an expression, template, or rule if the application concatenates strings and re-parses them.

This lesson focuses on identifying trust boundaries, keeping execution structure under application control, passing data through safe bindings, and restricting engine privileges. Examples use SQL, Java expression engines, template engines, and rule DSLs to highlight the control points required in a declarative system.

## 1. What Is Injection in a Declarative System?

Injection occurs when untrusted input is interpreted as part of an execution language rather than strictly as data. The engine may be a database, an expression evaluator, a template renderer, a rule engine, or a configuration parser.

A typical risk flow looks like this:

~~~text
Untrusted input
      |
      v
String concatenation / dynamic source generation
      |
      v
Parser or execution engine
      |
      v
Unexpected expression, query, template or rule
      |
      v
Data exposure, unauthorized action or resource exhaustion
~~~

For example, an application lets users filter orders using an expression. If the application concatenates user content into the expression string and sends that string to the evaluator, the user can influence the expression structure. Similarly, if user content is placed into template source, the template engine may treat it as a directive to execute.

### 1.1. Distinguishing Data and Syntax

Suppose a trusted rule has the form:

~~~text
order.total >= minimumAmount
~~~

Where:

- The comparison structure and property names are defined by the application or an authorized rule administrator.
- The `minimumAmount` value may come from a user or configuration.

If `minimumAmount` is passed as a typed value, it remains data. If the application concatenates a user string into the expression source and re-parses it, the user can alter the syntax.

The safety principle is to keep source code, templates, and query structure within the trusted zone, passing dynamic values through parameters, variables, or separate data APIs.

### 1.2. Common Forms of Injection

| Form | Interpreting Engine | Typical Risk |
|---|---|---|
| SQL injection | Database SQL parser | Reading/modifying data beyond intended conditions |
| Expression language injection | SpEL, OGNL, JEXL, or other evaluators | Reading out-of-scope properties, calling functions, or accessing resources |
| Server-side template injection | Template engine | Executing expressions with the application's privileges |
| Rule injection | Rule engine or business DSL | Altering conditions, actions, or precedence |
| Query/filter injection | Query builder, search DSL, NoSQL engine | Expanding datasets or altering filter logic |
| Configuration injection | Configuration parser or binder | Changing endpoints, permissions, beans, or runtime behavior |

Although the names differ, the common thread is data entering a syntactic position without appropriate controls.

## 2. Identifying Trust Boundaries

Before choosing defenses, you must know where data originates and who is authorized to modify it.

Untrusted sources can include:

- Forms, query parameters, headers, and request bodies.
- Uploaded CSV, Excel, JSON, XML, or YAML files.
- Messages from queues or event buses.
- Data synchronized from partners.
- Database records previously created by users.
- Rules or templates edited by users without publishing rights.
- Environment variables or secrets supplied from improper sources.

Data in a database does not automatically become trusted. If users can write that data, it still carries an untrusted origin when fed into an expression or template engine.

### 2.1. Data Flow Model

Data can be categorized by origin:

~~~text
External input
    |
    v
Validation and normalization
    |
    v
Typed application value
    |
    +----> Parameter binding
    |
    +----> Safe template variable
    |
    +----> Domain object / rule fact
~~~

Input validation verifies types, value domains, and formats. It does not replace parameter binding or context-specific escaping. A format-valid string can still be dangerous if interpreted as syntax.

### 2.2. Taint and Provenance

Taint tracking follows data of untrusted origin across processing steps. Provenance records where data came from, who created it, which version it is, and how it was transformed.

An application can attach metadata to rules or templates:

- Creator and approver.
- Input source: admin UI, API, or file.
- Creation and publication timestamps.
- Grammar or engine version.
- Hash of the approved source.
- Allowed tenant or environment scope.

Metadata does not make source safe by itself, but it governs who may feed content into the engine and supports investigation when anomalous behavior occurs.

## 3. SQL Injection and Parameterized Queries

SQL injection happens when an application concatenates data into a SQL string and sends the assembled string to the database parser.

### 3.1. Avoid SQL String Concatenation

Unsafe example:

~~~java
String sql =
    "SELECT id, email FROM users WHERE email = '" + email + "'";

Statement statement = connection.createStatement();
ResultSet result = statement.executeQuery(sql);
~~~

The `email` variable is data, yet it was placed directly into SQL source. Characters inside the value can change how the parser interprets the statement.

### 3.2. Use PreparedStatement

~~~java
String sql =
    "SELECT id, email FROM users WHERE email = ?";

PreparedStatement statement = connection.prepareStatement(sql);
statement.setString(1, email);
ResultSet result = statement.executeQuery();
~~~

The database receives the statement structure and parameter values in two separate roles. The `email` value is not re-parsed as SQL syntax.

With ORMs or repositories, use query parameters similarly:

~~~java
@Query("select u from User u where u.email = :email")
Optional<User> findByEmail(@Param("email") String email);
~~~

Property names and query structure belong to trusted source; `email` is bound as a value.

### 3.3. Parameters Cannot Replace Identifiers

Placeholders generally bind only values; they cannot replace table names, column names, keywords, or sort directions.

For example, requests to sort by a user-chosen column must be mapped through an allowlist:

~~~java
Map<String, String> allowedSortColumns = Map.of(
    "created", "created_at",
    "amount", "total_amount",
    "status", "status"
);

String column = requestedSort == null
    ? null
    : allowedSortColumns.get(requestedSort);
if (column == null) {
    throw new IllegalArgumentException("Unsupported sort field");
}

if (!"asc".equalsIgnoreCase(requestedDirection)
        && !"desc".equalsIgnoreCase(requestedDirection)) {
    throw new IllegalArgumentException("Unsupported sort direction");
}

String direction = "desc".equalsIgnoreCase(requestedDirection)
    ? "DESC"
    : "ASC";

String sql = "SELECT id, total_amount FROM orders ORDER BY "
    + column + " " + direction;
~~~

In this example, the column name and sort direction are chosen from fixed sets defined by the application. Never pass arbitrary identifiers from a request directly into SQL.

### 3.4. Query Builders and NoSQL

Criteria APIs, query DSLs, or typed builders reduce string concatenation, but they do not guarantee safety automatically if users are allowed to pass arbitrary field names, operators, or fragments.

You should:

- Use allowlisted schema fields.
- Map public operators to internal enums.
- Bound depth and condition counts.
- Type-check each operand.
- Reject unsupported operators or functions.
- Bound returned rows and query time.

For NoSQL, do not accept an arbitrary query object and forward it directly to the driver when users only need to filter a few fields. Translate the request into a typed query model with a restricted set of operations.

## 4. Expression Language Injection

Expression languages help express concise conditions or calculations. Example:

~~~text
order.total >= minimumAmount
and customer.active == true
~~~

Depending on configuration, an engine can read properties, call functions, or access objects. If the expression source comes from a user, the engine's capabilities become part of the attack surface.

### 4.1. Risks of Concatenating Expression Strings

Unsafe example:

~~~java
String source =
    "customer.email == '" + inputEmail + "'";

Expression expression = parser.parseExpression(source);
Boolean matches = expression.getValue(context, Boolean.class);
~~~

Input is concatenated into source before parsing. If input contains syntactic constructs, the resulting expression can differ from what the application intended to check.

### 4.2. Keep Expressions Trusted, Bind Values Separately

~~~java
String trustedSource = "email == #requestedEmail";

Expression expression = parser.parseExpression(trustedSource);
EvaluationContext context =
    SimpleEvaluationContext.forReadOnlyDataBinding().build();

context.setVariable("requestedEmail", inputEmail);

Boolean matches = expression.getValue(
    context,
    customer,
    Boolean.class
);
~~~

This example illustrates with Spring Expression Language: the source is application-controlled; `inputEmail` is bound as a typed variable. `SimpleEvaluationContext` exposes a narrower surface than `StandardEvaluationContext`, yet property accessors, functions, and exposed objects still must be checked against exact needs.

If users need to construct conditions themselves, provide a form or typed AST builder instead of accepting general-purpose expression source text.

### 4.3. Restrict Evaluator Privileges

An expression engine should be granted only the capabilities it truly needs:

- Read only published properties.
- Call only allowlisted pure functions.
- No arbitrary class access or reflection.
- No arbitrary object instantiation.
- No access to bean containers or application contexts.
- No reading files, environment variables, or secrets.
- No opening network or database connections directly.
- No mutating domain object state.

Do not pass an entire Spring `ApplicationContext`, service locator, or highly privileged object as the expression root object.

## 5. Sandboxing Is Not the Only Control

Sandboxes limit what source code can execute. However, a restricted evaluator can still exhaust resources or read too much data if the exposed API is overly broad.

A defense-in-depth approach includes:

1. Accept source only from authorized authors.
2. Restrict grammar and source size.
3. Parse into an AST and validate allowed nodes.
4. Restrict property accessors and functions.
5. Limit evaluation time, step count, or cost.
6. Run in a least-privileged process or service if risk is high.
7. Audit and monitor anomalous behavior.

### 5.1. Allowlisting AST Nodes

If the application supports a user-defined DSL, inspect the AST after parsing:

~~~text
Allowed:
    BooleanLiteral
    NumberLiteral
    StringLiteral
    PropertyReference from approved schema
    Comparison
    AND / OR / NOT
    ApprovedPureFunction

Rejected:
    ArbitraryMethodCall
    ConstructorCall
    ClassReference
    Reflection
    Assignment
    FileOrNetworkAccess
~~~

The exact list depends on the DSL. AST inspection must occur before evaluation and must reject unrecognized nodes rather than silently ignoring them.

### 5.2. Restricted Property Accessors

A property path like `customer.address.city` can unintentionally traverse a broad object graph. You should:

- Publish an explicit data schema.
- Expose only needed fields.
- Never expose getters with side effects.
- Limit property path depth.
- Block access to class metadata and internal fields.
- Return read-only projections instead of full domain entities.

### 5.3. Capability Security

Capability security grants a component only the exact permissions it requires. For example, a discount condition evaluator only needs to read customer tier and order total; it does not need permission to write to the database, send email, or call payment APIs.

Separating evaluators from side-effecting services ensures that even if an expression is abused, the consequences remain bounded within the granted capabilities.

## 6. Server-Side Template Injection

Template engines combine presentation templates with data. Trusted templates contain placeholders; data is passed at render time.

Risk arises when user content is treated as template source and parsed as directives.

### 6.1. Distinguishing Template Source and Template Data

Safe model:

~~~text
Trusted template:
    Hello, {{ customerName }}

Untrusted data:
    customerName = value supplied by customer

Renderer:
    parse trusted template
    bind customerName as data
    render with contextual escaping
~~~

Risky model:

~~~text
User input
    |
    v
Concatenate into template source
    |
    v
Parse and render the combined source
~~~

If user content is parsed as a template, expression or directive syntax within that string can be executed by the engine.

### 6.2. Do Not Re-Render Output as a Template

A common bug is:

1. Render a trusted template with data.
2. Take the rendered result.
3. Pass that result back into the template engine for a second render pass.

If the initial data contained template delimiters, the second render pass can turn data into directives. Render only controlled template source; never re-parse rendered output or user content.

### 6.3. Auto-Escaping Must Match Context

HTML escaping mitigates risks when inserting text into HTML text nodes, but it is not a universal encoding for every context:

| Context | Control Required |
|---|---|
| HTML text | HTML escaping |
| HTML attribute | Attribute-safe encoding and quoted attributes |
| JavaScript | Avoid direct interpolation; use a serializer producing safe JS data |
| CSS | Do not insert arbitrary values into CSS; use allowlists/tokens |
| URL | Parse URL, allowlist scheme/host, and encode each component |
| Raw HTML | Allowlist-based sanitizer if HTML support is genuinely required |

Do not concatenate user strings into `<script>`, `<style>`, event handlers, or navigation URLs merely because the template engine enables auto-escaping.

SSTI and XSS are two different issues. SSTI happens server-side when a template engine interprets untrusted source. XSS happens when a browser receives output with unsafe content and interprets it as HTML or script. Context-aware output encoding prevents XSS, but it does not make parsing untrusted template source safe; conversely, template sandboxing does not replace output encoding.

### 6.4. Controlling Template Engine Privileges

Templates only need to render data, so they do not need permission to invoke arbitrary methods on objects. Expose simple view models rather than services, full request contexts, file handles, or application contexts.

If the engine supports sandboxing or restricted mode, configure it explicitly:

- Disallow class access.
- Disallow arbitrary method calls.
- Disallow importing or including from uncontrolled paths.
- Disallow reading files outside the template directory.
- Disallow access to environment variables or secrets.

## 7. Rule Injection in Policy Systems

Rule engines typically accept conditions and actions:

~~~text
when order.total >= VND(500000)
and customer.tier == GOLD
then apply discount 10 percent
~~~

Rules may live in a database, configuration files, or an administrative tool. If an unauthorized person can edit rule source, they can alter business decisions without changing application code.

### 7.1. Distinguishing Data Users and Rule Administrators

Not every application user should be permitted to author rules. Separate roles explicitly:

- Regular users supply only facts such as order amount or customer tier.
- Operators may select already published policies.
- Rule administrators can create drafts.
- Approvers have permission to publish versions.
- Runtime loads only validated and approved versions.

Rule authoring, rule approval, and rule execution should be separated when business impact is high.

### 7.2. Restricted Rule DSLs

A safe rule DSL might support only:

- Typed facts from a published schema.
- Numeric, string, enum, and datetime comparisons.
- `AND`, `OR`, `NOT`.
- An allowlisted set of pure functions.
- Outcomes chosen from a defined set of actions.

For example, instead of letting rules invoke arbitrary methods, actions might be `ApplyDiscount`, `RequireManualReview`, or `RejectOrder`. An application service interprets the validated action.

### 7.3. Validate Before Publishing

Before a rule takes effect:

1. Parse the source.
2. Validate allowed AST nodes.
3. Resolve fields and functions against the schema.
4. Type-check operands and results.
5. Validate business bounds.
6. Check complexity and cycles if the DSL allows rule references.
7. Run sample and regression test suites.
8. Store version, approver, and source hash.
9. Publish through an audited workflow.

Runtime should load validated artifacts instead of parsing arbitrary strings on every request.

### 7.4. Versioning and Rule Rollback

Rules can affect pricing, access rights, or financial decisions. Record:

- Version and status (`draft`/`approved`/`published`/`retired`).
- Author and approver.
- Effective timestamp.
- Compatible schema and engine versions.
- Executed test cases.
- Hashes of source and artifact.

If a new rule causes errors, the system must be able to roll back to a known-good version. Never overwrite a published rule without preserving history.

## 8. Injection via Configuration and Data Files

Declarative configuration can determine which endpoints, beans, permissions, functions, or templates are loaded. Thus, a configuration file supplied by an untrusted source can alter application behavior.

### 8.1. Parse Data into Safe Structures

For JSON or YAML, use safe parsers and bind into typed schemas. Do not use deserialization mechanisms that allow instantiating arbitrary classes from external data.

Check:

- Schema and version.
- Allowed field names.
- Data types and size limits.
- Enum values or allowlisted URIs.
- Absence of duplicate keys that cause divergent interpretations.
- Prohibition of user configuration selecting arbitrary classes or beans.

### 8.2. Configuration Should Not Become Executable Code

A configuration file might specify:

~~~yaml
discount:
  rate: 0.10
  maximum: 100000
~~~

This is typed data. If the system is extended to accept an expression source field and evaluate its contents, the configuration file has become a code deployment channel. That channel requires permissions, checks, sandboxing, and auditing equivalent to a code management system.

### 8.3. Do Not Trust Data Simply Because It Is Stored Internally

Rules or templates in a database may still have been submitted earlier by users. Upon retrieval, never skip checks simply because the data is old or sits in an internal table.

Validation status and compiled artifacts may be cached, but when grammars, engines, or schemas change, compatibility must be re-verified before execution.

## 9. Resource Controls and Denial of Service

An expression does not need file or network access to slow down a system by generating excessive computation.

Common sources of exhaustion:

- Deeply nested expressions.
- Many operations or function calls.
- Recursion or cyclic rule references.
- Regexes with excessive backtracking.
- Unbounded queries without row limits.
- Templates iterating over huge collections.
- Joins or aggregations over overly broad datasets.
- Re-parsing identical source on every request.

### 9.1. Set Explicit Limits

Depending on the engine, bound:

| Resource | Example Control |
|---|---|
| Source size | Maximum bytes or characters |
| AST | Maximum node count and depth |
| Evaluation | Deadline or instruction budget |
| Functions | Call count and allowed function set |
| Collections | Maximum element count |
| Regex | Safe engine, timeout, or pattern limits |
| Queries | Timeout, row limit, and pagination |
| Templates | Loop count, include depth, and output size |
| Memory | Heap/process or worker limits |

Not every engine supports instruction budgets. When reliable internal bounds are unavailable, execution may need to run in a separate worker/process with OS- or platform-level timeouts and resource limits.

### 9.2. Regex and Catastrophic Backtracking

User-supplied regexes can contain constructs that make some engines backtrack exponentially for certain inputs. This can cause a single request to consume CPU for a prolonged period.

If custom regexes are permitted:

- Limit pattern length and input data length.
- Choose an engine with suitable time-complexity guarantees.
- Use timeouts if reliably supported by the library.
- Avoid allowing unnecessary pattern features.
- Measure execution time and flag slow patterns without logging sensitive data.

### 9.3. Parse and Compile Once

For trusted, versioned source, parse/compile once and reuse the artifact. Caches must be keyed by:

- Source hash.
- Grammar or engine version.
- Schema/type environment.
- Function registry and policy version.
- Tenant or security context if the artifact depends on it.

Never key a cache solely on the source string if the same source can be evaluated under different permissions or schemas.

## 10. Tenant Isolation and Execution Privileges

In multi-tenant applications, rules or templates belonging to tenant A must never read data or artifacts private to tenant B.

Controls to consider:

- Attach tenant identity to every query fetching rules and data.
- Disallow expressions from choosing tenants or datasources themselves.
- Scope caches by tenant and version.
- Do not share mutable evaluation contexts across tenants.
- Restrict functions and schemas per tenant if needed.
- Audit who created, read, published, or ran rules.

Never rely on the source containing a tenant name to make access decisions. Tenant scope must be enforced from trusted application context.

### 10.1. Least Privilege at Runtime

Evaluators should run with an identity that only reads necessary data and returns constrained results. Writing data or performing actions must go through a separate service with explicit authorization, validation, and transaction boundaries.

If a rule engine can call any service directly, permission control becomes harder and a buggy rule can cause impacts outside its intended scope.

## 11. Error Handling and Auditing

Error messages from parsers or evaluators can contain source fragments, class names, file paths, or internal details. Never return stack traces or environment details to end users.

Separate:

- Friendly diagnostics for rule authors.
- Stable error codes for clients.
- Technical logs with restricted access.
- Audit events for rule creation, modification, approval, and execution.

Audits can record:

- Rule/template/query version.
- Initiating user or service.
- Tenant and request correlation ID.
- Start/end timestamps.
- Outcome or reason code.
- Resource limit status.
- Artifact hash.

Do not log secrets, tokens, sensitive personal data, or full inputs unnecessarily. Audit logs require retention and access policies.

## 12. Testing Injection Defenses

Tests must verify valid data, anomalous inputs, and permission boundaries.

### 12.1. Parameter Binding Tests

- Values containing quotes are still treated as data.
- Values cannot add SQL conditions.
- Sort fields outside the allowlist are rejected.
- Unsupported query operators are rejected.
- `NULL` and data types are handled properly.

### 12.2. Expression Evaluator Tests

- Expression source comes only from permitted origins.
- Input variables are bound separately.
- Properties outside the schema are inaccessible.
- Method calls or class references are rejected when unsupported.
- Assignments and non-allowlisted functions are rejected.
- Overly deep or large expressions are bounded.
- Timeouts do not hang workers or request threads indefinitely.

### 12.3. Template Engine Tests

- User content renders strictly as data.
- Template source is loaded only from controlled stores.
- Output is escaped for the exact context.
- Raw HTML passes exclusively through an allowlist sanitizer.
- Include/import cannot access arbitrary paths.
- Rendered output is never re-rendered as template source.

### 12.4. Rule Lifecycle Tests

- Unauthorized users cannot publish rules.
- Invalid rules cannot be activated.
- Approved rules are not overwritten without creating a new version.
- Runtime loads only published state.
- Version rollback works.
- Tenants cannot read or run another tenant's rules.
- Audits record actor and version.

### 12.5. Fuzz and Property-Based Testing

Fuzz testing generates many input variations including Unicode, delimiters, long strings, nested structures, and missing data. The goal is to uncover parser crashes, validation bypasses, canonicalization bugs, and abnormal resource consumption.

Property-based tests can verify invariants such as:

- Data passed via parameter binding never alters query structure.
- User values cannot access properties outside the schema.
- ASTs contain no non-allowlisted nodes after validation.
- Template data never increases the number of executed directives.
- Two tenants cannot access each other's artifacts.

Do not only assert that a request is rejected; verify that the system performs no side effects prior to rejection.

## 13. Processing Flow for an Untrusted Expression or Rule

A safe pipeline may include:

~~~text
Receive source or structured request
              |
              v
Authenticate and authorize author
              |
              v
Validate size, format and schema
              |
              v
Parse with restricted grammar
              |
              v
Resolve names against approved schema
              |
              v
Type check and inspect AST
              |
              v
Apply resource and capability limits
              |
              v
Approve, version and store artifact
              |
              v
Evaluate with typed data bindings
              |
              v
Validate result and authorize action
              |
              v
Audit outcome
~~~

Not every system needs every step. Static templates may lack a type-checking step; typed query builders may construct ASTs via APIs rather than source text. Still, the principles of authorization, limits, binding, and side-effect control must be upheld.

### 13.1. Do Not Execute Immediately Upon Successful Parsing

Successful parsing proves only that the source conforms to the grammar. It does not prove that:

- Referenced names exist and are permitted.
- Data types are compatible.
- Functions have no side effects.
- Rules comply with business policies.
- Evaluation cost is within limits.
- The submitter has publishing rights.

Semantic validation, permission checks, and resource limits must complete before runtime execution.

### 13.2. Rule Outcomes Do Not Grant Permissions

A rule may return an action such as `Approve` or `Reject`, yet the application service must still verify authorization and business invariants. Never let a user-editable rule grant privileges that bypass access control.

## 14. Common Design Mistakes

**Concatenating user data into SQL or expression source.** Data can become syntax and alter meaning.

**Letting users enter arbitrary column names or operators.** Parameter binding does not protect identifiers; an allowlist or typed query model is required.

**Letting expressions access the full object graph.** Getters, methods, or privileged objects can expand the evaluator's capabilities.

**Believing a sandbox solves all risks by itself.** Expressions can still read too much data or exhaust CPU/memory.

**Putting user content into template source.** Template engines may interpret that content as directives.

**Turning on HTML auto-escape and then interpolating into JavaScript or URLs.** Encoding must match the exact context.

**Running rules immediately after parsing succeeds.** Semantic validation, authorization, versioning, and approval are required.

**Using a shared cache across all tenants.** Artifacts or contexts can leak schemas, permissions, or data between tenants.

**Omitting depth and time limits.** Valid source can still cause denial of service.

**Logging full source and input.** Logs can expose personal data, secrets, or internal logic.

**Evaluating rules with direct write privileges.** A flawed expression can cause out-of-scope side effects.

## 15. Design Checklist

Before putting expressions, templates, or rules into runtime, verify:

- Who authored or approved the source?
- Is any untrusted data concatenated into the source?
- Are parameter binding APIs or structured ASTs used?
- Which grammar constructs and AST nodes are allowed?
- Which properties, functions, and actions are exposed?
- Does the engine have access to files, network, beans, or secrets?
- Are source size, AST depth, time, memory, and row counts bounded?
- Is output encoded for the exact context?
- Do rules have versioning, approval, and auditing?
- Are tenant scopes and cache keys isolated?
- Are there injection, fuzz, timeout, and side-effect tests?
- Does runtime fail closed when validation or authorization fails?

## 16. Perspective from Declarative Programming

Declarative programming separates description from execution strategy, but that does not mean every description is trustworthy. When a system lets external data become expression, template, or rule source, it allows that source to participate in defining runtime behavior.

The safe boundary is: the application controls structure and execution capabilities; dynamic data is bound as typed values; rules and templates have dedicated editing permissions; and the engine runs with minimal capabilities and explicit resource bounds. If users need to author logic, provide a DSL with a restricted grammar and validated AST rather than a general-purpose evaluator with broad privileges.

## 17. Conclusion

Injection in expressions, templates, and rules arises when untrusted data is interpreted as syntax or executable behavior. Parameterized queries, typed bindings, context-specific escaping, AST allowlists, least-privileged sandboxes, versioning, and resource limits are complementary layers of defense.

A secure design must control who can author source, what the engine can do, what data is exposed, and how much execution costs. Testing must prove that data remains data, rules cannot escalate privileges, templates do not reinterpret user content, and validation failures produce no side effects. In doing so, systems retain the flexibility of declarative programming without turning input data into runtime control.
