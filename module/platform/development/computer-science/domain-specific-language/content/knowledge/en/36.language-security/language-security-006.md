# Preventing Runtime Injection in a DSL

A Domain-Specific Language (DSL) often allows users to describe queries, rules, expressions, workflows, or output templates. When a DSL program executes, the runtime may read data from requests, databases, message queues, files, plugins, or external services and pass that data to the interpreter and system APIs. If the runtime confuses data with syntax or executable commands, an attacker can inject content to alter the meaning of the program. This is the **injection** vulnerability class.

**Preventing runtime injection** means designing and implementing safe boundaries so untrusted data can never become unintended syntax, queries, OS commands, template directives, or function calls. For a DSL, the most important control is keeping the parsed and type-checked structure separate from runtime data, and executing via parameterized APIs with explicit permissions.

Injection does not occur only when an application concatenates SQL strings. A DSL can generate queries, invoke an expression engine, render templates, call plugins, launch processes, or access data sources. Each execution target has its own syntax and escaping rules. Therefore, a single generic escape function cannot protect every sink. You must trace where data originates, which steps it passes through, and the exact context in which it is finally used.

## 1. What Is Runtime Injection?

### 1.1. Concept

Injection occurs when data controlled by a user or untrusted source is interpreted as part of a control language at an execution point. The result can be an altered query, added conditions, unintended function calls, reading other data, executing commands, or accessing unauthorized resources.

Dangerous example:

~~~java
String query = "SELECT * FROM Customer WHERE name = '" + inputName + "'";
database.execute(query);
~~~

If `inputName` contains a closing quote and subsequent syntax, data content can alter the SQL statement's structure. The root issue is that the application concatenated data into a string that the database re-parses as a program.

A safer approach keeps the query structure fixed and passes values as parameters:

~~~java
database.query(
    "SELECT * FROM Customer WHERE name = ?",
    inputName
);
~~~

The database receives the statement and values through two separate channels. Values are never treated as SQL syntax.

### 1.2. Runtime Injection in a DSL

In a DSL, the boundary between data and syntax can appear in many places:

- DSL source loaded from files or editors.
- Expressions dynamically built from requests.
- Values inserted into queries or filters.
- Rules invoking function providers or plugins.
- Templates generating SQL, HTML, shell commands, or files.
- Runtime evaluating expressions stored in a database.
- Plugins turning data into system calls.
- APIs accepting payloads and passing fields into an interpreter.

A DSL can be safe at compile time yet still suffer from injection at runtime if the runtime reconstructs statements from improperly handled data.

### 1.3. Code vs. Data

The foundational principle is distinguishing:

- **Code:** structure that has been defined, parsed, validated, and authorized for execution.
- **Data:** values passed into the program, without authority to alter program structure.

For example, the following DSL expression is code:

~~~text
customer.age >= 18 and customer.status == ACTIVE
~~~

The value `21` is data. If the runtime takes a user-entered string as an expression and directly parses and executes it, data has been elevated into code. This is only safe when the product intentionally provides a code-authoring feature with appropriate authentication, validation, and sandboxing.

### 1.4. Compile Time vs. Runtime

Compile-time injection can occur when the build pipeline processes untrusted DSL source or compile-time plugins. Runtime injection occurs when the application executes rules, queries, or templates with dynamic data.

The two phases are related but have different control boundaries. Checking source at build time does not replace parameter binding and authorization at runtime, because input data can change after compilation.

### 1.5. Impact

Injection can lead to:

- Reading or modifying out-of-scope data.
- Bypassing business conditions.
- Performing unauthorized actions.
- Accessing local files or internal networks.
- Executing arbitrary code or OS commands.
- Exposing sensitive data.
- Generating resource-exhausting workloads.
- Corrupting decisions and audit trails.

Severity depends on the runtime's privileges, data scope, and which capabilities the DSL is allowed to invoke.

## 2. Threat Model and Trust Boundaries

### 2.1. Identifying Data Sources

Every value entering the runtime must have a clear origin. Common sources:

- HTTP requests or API payloads.
- Query parameters and headers.
- Message queues or events.
- File imports.
- Database records editable by users.
- DSL content authored by tenants or customers.
- Third-party plugins and extensions.
- Responses from external services.
- Environment variables or deployment configurations.

Internal data is not implicitly trustworthy. A database field might store content submitted by a user days earlier; when read back and used to build a query, it remains untrusted data.

### 2.2. Trust Boundaries

A trust boundary is where data moves from one trust zone to another. For example:

~~~text
HTTP Client
    |
    v
API Gateway
    |
    v
Payload Parser
    |
    v
DSL Runtime
    |
    +----> Query Engine
    |
    +----> Function Provider
    |
    +----> Template Renderer
    |
    +----> External Service
~~~

Each arrow must define which data is passed, which types are accepted, and which permissions are used.

### 2.3. Identifying Sinks

A sink is an endpoint where data can influence execution behavior. Examples:

- SQL executors.
- NoSQL query builders.
- Shell or process APIs.
- Expression evaluators.
- Template renderers.
- XPath or LDAP query engines.
- Filesystem APIs.
- URL fetchers or HTTP clients.
- Plugin methods.
- Deserializers capable of instantiating objects or triggering callbacks.

Validating inputs without identifying sinks can leave dangerous paths uncovered.

### 2.4. Data Flow

A typical path:

~~~text
Untrusted Input
    |
    v
Parse / Decode
    |
    v
Validate Type and Domain
    |
    v
Transform / Map
    |
    v
Execution Sink
~~~

At each step, retain source and trust-level metadata. A string that has been trimmed or length-checked is not automatically safe to insert into SQL or a shell.

### 2.5. Threat Modeling

For each DSL feature, ask:

1. Who can supply source or input?
2. Which fields do they control?
3. Which sinks does the data reach?
4. Under what privileges does the runtime execute?
5. Which tenants or resources can be accessed?
6. Is there any way to turn values into syntax?
7. If a plugin or service is compromised, what is the impact?
8. How is anomalous behavior detected and audited?

## 3. Common Types of Injection

### 3.1. SQL Injection

Occurs when data is concatenated directly into SQL text. Attackers can alter filter predicates, inject expressions, or manipulate statements.

### 3.2. NoSQL Injection

Occurs when input data is mapped directly into operators or query structures of a document database. For example, a field expecting a string receives an object containing special operators.

### 3.3. Expression Language Injection

The runtime receives a string from a user and passes it to an expression evaluator. If the evaluator supports object access, method invocation, or reflection, users can craft expressions beyond the intended scope.

### 3.4. Template Injection

Untrusted data is interpreted as template engine directives. Server-side template injection can allow object access, method invocation, or code execution depending on the engine and configuration.

### 3.5. OS Command Injection

Data is concatenated into a command line or shell script. Special characters can alter the command, add pipelines, or execute other programs.

### 3.6. XPath and LDAP Injection

Data concatenated into XPath or LDAP filters can alter search predicates or result scope.

### 3.7. HTML and JavaScript Injection

If data enters HTML, attribute, URL, or JavaScript contexts without context-appropriate encoding, browsers can interpret the data as markup or script.

### 3.8. Path and Filename Injection

Data used as a path can contain directory traversal segments, separators, or special device names. The outcome can be reading, writing, or overwriting files outside allowed regions.

### 3.9. URL and Header Injection

Data concatenated into URLs or HTTP headers can alter host, path, header boundaries, or connection targets. This must be handled with URL builders and safe header APIs.

### 3.10. Deserialization and Object Injection

Payloads deserialized into arbitrary types or objects with special constructor behaviors can trigger unwanted logic. Deserialize only allowlisted types and prefer simple data formats.

## 4. Designing a DSL to Keep Code Separate from Data

### 4.1. Parse into an AST

DSL source should be parsed into an Abstract Syntax Tree (AST) rather than kept as a string with data appended to it. An AST represents program structure using typed nodes.

Example:

~~~text
Filter(
    field = "age",
    operator = GREATER_OR_EQUAL,
    value = Parameter("minimumAge")
)
~~~

The value `minimumAge` is stored as a parameter node. It is never re-parsed into operators or expressions.

### 4.2. Typed AST

A typed AST attaches types to nodes and verifies valid operations before execution. For instance, comparing an `Integer` to a `Date` can be rejected, whereas a `Parameter` typed as `Integer` is bound into the expected slot.

A typed AST reduces the chance of an input string altering query structure, yet does not protect every sink by itself. The backend must still emit safe statements.

### 4.3. Do Not Parse Data as DSL Source

Avoid patterns like:

~~~java
String expression = "customer.name == '" + input + "'";
DslProgram program = parser.parse(expression);
runtime.evaluate(program);
~~~

This turns data into source. Instead, parse the fixed program once and pass input via context:

~~~java
DslProgram program = parser.parse(
    "customer.name == input.targetName"
);

EvaluationContext context = EvaluationContext.builder()
    .put("targetName", input)
    .build();

runtime.evaluate(program, context);
~~~

### 4.4. Parameter Nodes

Parameters should be distinct nodes carrying:
- Stable name or ID.
- Static type or schema.
- Runtime value.
- Nullability.
- Access permissions.
- Conversion rules.

Never substitute parameters with formatted strings.

### 4.5. Structural Allowlists

If users can select fields, operators, or functions, allow only registered choices. For instance, sort fields might be `name`, `createdAt`, or `total`; never accept arbitrary SQL column names from clients.

### 4.6. Immutable ASTs

After validation and compilation, the AST or executable plan should be immutable if the design permits. This prevents another plugin or request from mutating a shared structure.

### 4.7. Avoid Arbitrary `eval`

Do not expose an `eval(string)` function with full host runtime access to every DSL user. If user-authored expressions are required, use a restricted grammar, typed AST, allowlisted function registry, and dedicated sandbox.

## 5. SQL Injection and Query DSLs

### 5.1. Parameterized Queries

The primary defense against SQL injection is prepared statements or parameter binding. SQL structure is fixed; values pass through parameters:

~~~java
String sql =
    "SELECT id, name FROM customer WHERE status = ? AND age >= ?";

PreparedStatement statement = connection.prepareStatement(sql);
statement.setString(1, status);
statement.setInt(2, minimumAge);
~~~

The database treats `status` and `minimumAge` as data, not SQL syntax.

### 5.2. Safe Query Builders

A query DSL should build a query object or AST, after which the backend emits SQL plus a parameter list. Example:

~~~text
query Customer {
    where status == input.status
      and age >= input.minimumAge
    select id, name
}
~~~

The compiler can emit SQL:

~~~sql
SELECT id, name
FROM customer
WHERE status = ?
  AND age >= ?
~~~

Input values are bound separately at execution time.

### 5.3. Identifiers Cannot Be Bound Like Values

Parameter binding applies to values, not directly to table names, column names, or keywords. If dynamic sorting is needed, map selections from an allowlist:

~~~java
Map<String, String> allowedSortColumns = Map.of(
    "name", "customer_name",
    "createdAt", "created_at",
    "total", "order_total"
);

String column = allowedSortColumns.get(request.sortField());
if (column == null) {
    throw new ValidationException("Unsupported sort field");
}
~~~

Then use a query builder that supports identifier quoting. Never concatenate `request.sortField()` directly into SQL.

### 5.4. Dynamic Operators

Operators like `=`, `<`, `>`, `IN`, or `LIKE` must be chosen from an internal enum. Never accept an arbitrary operator string and insert it into query text.

### 5.5. `LIKE` Patterns

Parameter binding stops SQL syntax injection but does not remove `LIKE` wildcard semantics. If a user wants to search for a literal string, escape wildcard characters according to database rules and specify an `ESCAPE` character.

### 5.6. `IN` Lists

For lists of values, use APIs that generate the exact number of placeholders or the database's array parameter mechanism. Never concatenate list elements into SQL strings. Limit item counts to avoid oversized queries.

### 5.7. Stored Procedures

Stored procedures also require parameter binding. Invoking procedures via dynamic strings or letting a procedure concatenate SQL internally remains vulnerable to injection.

### 5.8. Multi-Tenant Queries

Tenant ID must come from the authenticated identity context or server-side policy. Never trust `tenantId` sent by a client in the payload alone. Queries should always enforce tenant scope at the data access layer.

## 6. NoSQL and Document Query Injection

### 6.1. Query Structure Risks

A document query may contain operators such as `$eq`, `$ne`, `$gt`, or `$where`. If the application accepts a raw object from the client and passes it directly into the query engine, the client can supply operators itself.

### 6.2. Bind Values and Construct Structures Under Control

Do not use the payload as a complete query document when the client is only allowed to provide search values. Construct the query object on the server:

~~~javascript
const filter = {
  status: { $eq: validatedStatus },
  age: { $gte: validatedMinimumAge }
};
collection.find(filter);
~~~

Here the operator structure is built by the application, while values are validated and bound into their respective positions.

### 6.3. Strict Schemas

If the `status` field requires a string, reject objects or arrays. Never implicitly coerce arbitrary payload types into query objects.

### 6.4. Disable Unnecessary Operators

Disable operators that allow expression or JavaScript execution if the application does not need them. Use an allowlist for supported operators.

### 6.5. Projections and Updates

Update payloads must explicitly specify modifiable fields. Never apply a client-sent object directly as an update document, as this can modify sensitive fields or inject unwanted operators.

## 7. Expression Injection in DSL Interpreters

### 7.1. Risks from Dynamic Expressions

A rule system may store expressions in a database and evaluate them at runtime. If a user can edit an expression string and the runtime allows calling any method, the expression can escape business boundaries.

### 7.2. Restricted Grammar

Support only necessary nodes:
- Literals.
- Field references.
- Arithmetic.
- Comparisons.
- Boolean operators.
- Conditional expressions.
- Function calls from a registry.
- Defined collection operations.

Do not add reflection, arbitrary class loading, or filesystem access unless required by the use case.

### 7.3. Function Registry

DSL functions must be explicitly registered:
- Function name.
- Signature and types.
- Required capabilities.
- Whether it has side effects.
- Timeout and cancellation.
- Error rules.
- Tenant scope if relevant.

The runtime resolves only functions in the allowlisted registry.

### 7.4. Forbid Arbitrary Method Invocation

Do not let expressions call arbitrary methods on host objects. An object placed into context should not automatically expose all of its public methods to the DSL.

Instead, expose immutable data views or facades with restricted methods.

### 7.5. Reflection and Class Loading

Reflection, dynamic class loading, and native interop can dramatically expand expression privileges. If needed, provide them only in trusted authoring or plugin environments with explicit policies and isolation.

### 7.6. Compile Expressions Once

If expressions are vetted configurations, parse and compile them upfront and cache the executable plan by version. The runtime only binds data. When source changes, create a new revision and validate before activating.

### 7.7. Do Not Cache by Unnormalized Strings

Cache keys must include expression revision, schema version, compiler version, and appropriate capability context. Never allow a high-privilege executable plan to be mistakenly reused in another tenant.

## 8. Template Injection and Output Encoding

### 8.1. Separate Template Code and Data

Templates can contain directives, expressions, and includes. User data must be passed as variables, never concatenated directly into template source.

~~~text
Hello, {{ customerName }}
~~~

The renderer must treat `customerName` as a value, never as template syntax.

### 8.2. Server-Side Template Injection

If a user-controlled field is used as template source, the user can inject directives or expressions. Restrict template authoring to authorized groups and compile templates under sandbox policies.

### 8.3. Contextual Output Encoding

How you encode depends on the output context:

- HTML text context: HTML encode.
- HTML attribute: attribute encode.
- JavaScript string: JavaScript string encode or avoid injecting into scripts.
- URL component: component-level URL encode.
- CSS: use dedicated APIs/allowlists.
- SQL: parameter binding, not HTML escaping.
- Shell: avoid shells; if unavoidable, handle using platform-specific APIs.

One generic escaping function cannot protect every context.

### 8.4. Auto-Escaping

Template engines with auto-escaping reduce mistakes, but you must understand their modes and how disabling them works. Never mark data as safe HTML unless produced by a trusted sanitizer for that exact context.

### 8.5. Includes and Template Paths

Do not let users supply arbitrary template paths. Use a template ID allowlist or a resolver restricted to an approved directory.

### 8.6. Do Not Use Arbitrary Data as Template Names

When choosing a template by business type, map the type code to a registered template. Never concatenate request values into template file paths or URLs.

## 9. OS Command Injection

### 9.1. Root Cause

Command injection commonly arises when an application concatenates input into a command string and passes that string to a shell. Characters such as quotes, semicolons, pipes, or substitutions can alter how the shell parses it.

### 9.2. Avoid Shells When Equivalent APIs Exist

Use process APIs that accept an executable and separate argument list instead of a shell command string:

~~~java
ProcessBuilder builder = new ProcessBuilder(
    "/usr/bin/converter",
    "--format",
    validatedFormat,
    inputFile.toString()
);
builder.start();
~~~

The executable path should be fixed or taken from trusted configuration. Arguments must be validated against the target program's contract.

### 9.3. Argument Allowlists

If a user chooses a format, accept only defined values like `PDF` or `PNG`. Never pass arbitrary options if flags can escalate the process's privileges.

### 9.4. File Paths

Resolve paths under a fixed base directory, canonicalize them, and verify the result remains inside the allowed area. Check symlinks if required by the threat model.

### 9.5. Process Privileges

Run processes with a least-privileged user, minimal environment, restricted working directory, and resource quotas. Never run the DSL runtime with administrative privileges unnecessarily.

### 9.6. Timeouts and Output Limits

External processes need timeouts, stdout/stderr caps, and process-tree termination support. Otherwise, input can trigger long-running commands or infinite output.

### 9.7. Never Let the DSL Generate Arbitrary Shell Scripts

If the DSL offers automation features, expose well-defined actions like `convertFile`, `sendNotification`, or `invokeApprovedTool`. Avoid exposing a general-purpose shell to users.

## 10. Paths, URLs, and Other Interpreters

### 10.1. Path Traversal

Inputs like filenames or paths can attempt to escape a root directory via `..` segments or encoding variants. Use path APIs, normalize, and check containment after resolution.

### 10.2. Symbolic Links

Checking the path string alone is insufficient if the filesystem has symlinks. For sensitive operations, control symlinks and parent directory permissions.

### 10.3. URL Construction

Use a URL builder to set scheme, host, path, and query parameters separately. Never concatenate raw user strings into URLs with internal access privileges.

### 10.4. SSRF Related to URL Sinks

If a DSL provides a `fetchUrl` function, users can trick the server into calling internal addresses or metadata services. This is not pure syntax injection, yet it is a risk at URL/network sinks. Allowlist hosts, block private/link-local addresses per policy, inspect redirects, and restrict ports/protocols.

### 10.5. LDAP and XPath

Use filter builder APIs or parameterization when supported by the library. If literals must be encoded, use dedicated encoders for the exact LDAP/XPath grammar—never SQL or HTML escaping.

### 10.6. HTTP Headers

Never insert CR/LF from input into headers. Use the HTTP client/server's header APIs and reject invalid control characters.

## 11. Validation, Canonicalization, and Escaping

### 11.1. Validation Is Not Escaping

Validation determines whether a value belongs to a valid domain. Escaping transforms a representation to be safe in a specific context. The two controls serve different purposes.

For example, a person's name can legitimately contain an apostrophe. Rejecting all apostrophes is not the fix for SQL injection; queries must bind parameters.

### 11.2. Allowlist Validation

Prefer defining permitted sets of values or structures:
- Enum codes.
- Sort fields.
- Function names.
- Operators.
- Template IDs.
- Output formats.
- Tenant-owned resource IDs.

Allowlists are clearer and stronger than blocklists of dangerous characters.

### 11.3. Type Validation

Convert input into structured types before use. If an `Integer` is needed, parse it into an `Integer` and reject anything else. Do not keep strings and splice them into commands.

### 11.4. Ranges and Lengths

Bound numeric values, string lengths, element counts, and structural depth. These limits reduce both logic bugs and resource exhaustion risks.

### 11.5. Canonicalization

A value can have multiple equivalent representations due to percent encoding, Unicode normalization, or differing separators. Normalize before policy checks, following exact protocol order and avoiding repeated decoding.

### 11.6. Check After Canonicalization

If policy checks paths or URLs, check values parsed and normalized by standard libraries. Never roll your own simple string replacements.

### 11.7. Never Double-Encode or Double-Decode

Double-encoding produces corrupted data; repeated decoding can turn seemingly safe strings into special syntax. Each boundary must specify who is responsible for decoding/encoding.

### 11.8. Sink-Specific Escaping

If a sink does not support parameterization, use a dedicated encoder supplied by a trusted library. Documentation must specify the exact context the encoder supports.

## 12. Taint Tracking and Provenance

### 12.1. What Is Taint?

Taint tracking labels data from untrusted sources and propagates that label across transformations. When tainted data reaches a sensitive sink, the system can warn or reject unless appropriate controls have been applied.

### 12.2. Sources and Sinks

Example sources:
- Request fields.
- File uploads.
- Message bodies.
- User-originated database fields.

Example sinks:
- SQL executors.
- Shell processes.
- Template source.
- Dynamic evaluators.
- File paths.
- HTTP destinations.

### 12.3. Sanitizers and Validators

A validation step can confirm a value is a valid enum. An HTML-encoding step can make data safe in an HTML text context. Taint labels should only be downgraded or changed when the system knows precisely which context the transformation protects.

### 12.4. Typed Provenance

A DSL can maintain provenance metadata in the evaluation context:
- Source identifier.
- Tenant.
- Trust level.
- Schema version.
- Validation state.
- Allowed uses.

This metadata need not be exposed to end users, yet the runtime can use it to enforce access decisions.

### 12.5. Limitations of Taint Tracking

Taint tracking can miss flows through native code, serialization, or uninstrumented plugins. It is an analytical aid, not a substitute for safe APIs and least privilege.

## 13. Capability Security and Runtime Sandboxing

### 13.1. Least Privilege

The runtime should hold only the minimum privileges needed for the task. A pricing rule does not need filesystem reads or outbound network requests.

### 13.2. Capabilities

A capability is a specific permission granted as a handle or interface:
- `Data.Read` on a dataset.
- `Data.Write` on a resource.
- `Notification.Send` to a channel.
- `File.Read` within a directory.
- `Network.Connect` to an allowlisted service.

The DSL can invoke only functionality provided by the evaluation context.

### 13.3. Never Pass Full-Privilege Host Objects

Avoid passing database connections, application contexts, or general service locators into expressions. Provide small, immutable facades with restricted methods.

### 13.4. Sandboxing

A sandbox can restrict:
- Filesystem.
- Network.
- Environment variables.
- Native calls.
- Reflection.
- Memory.
- CPU time.
- Threads or tasks.
- Function invocation counts.

### 13.5. Process Isolation

Running untrusted plugins or expressions in separate processes isolates crashes and privileges. IPC still needs authentication, schema validation, message limits, and timeouts.

### 13.6. WebAssembly or Restricted VMs

Sandbox runtimes like WebAssembly can restrict host imports and memory. Expose only necessary host functions; modules should never automatically access all host resources.

### 13.7. Sandboxing Is Not an Absolute Guarantee

Keep runtimes patched, verify configurations, enforce resource limits, and assess escape risks. Never deem a plugin safe merely because it carries a "sandboxed" label.

## 14. Authorization and Tenant Isolation

### 14.1. Authentication vs. Authorization

Authentication establishes who the caller is. Authorization determines what the caller can do on which resource. A valid payload can still request an unauthorized operation.

### 14.2. Server-Side Permission Checks

Never trust fields like `role`, `isAdmin`, `tenantId`, or `ownerId` sent by the client. Derive the principal from the authentication context and check permissions on every resource.

### 14.3. Tenant Scope

A query DSL should automatically apply tenant scope from the trusted context. Never rely on users remembering to add `tenantId` predicates to every query.

### 14.4. Object-Level Authorization

If a request contains `orderId`, the server must verify the caller has access to that exact order. Knowing an ID does not imply permission to read or modify the resource.

### 14.5. Function Capabilities

Function providers with side effects must check capabilities before execution. Permissions must not be checked solely in the UI or editor.

### 14.6. Time-of-Check to Time-of-Use

Permissions or state can change after a check. For sensitive operations, check permissions and perform mutations within the same transaction or use appropriate consistency controls.

## 15. Plugin and Extension Safety

### 15.1. Plugins Are Executable Code

Plugins can run arbitrary logic within their runtime scope. Install plugins only from trusted sources and verify packages, signatures, and dependencies.

### 15.2. Narrow Plugin APIs

Expose only necessary extension points. A validator plugin does not need permission to spawn processes; a formatter plugin does not need permission to write business data.

### 15.3. Validate Plugin Inputs and Outputs

Validate requests and responses against schemas. Never trust plugin outputs to bypass invariant checks or authorization.

### 15.4. Timeouts and Cancellation

Every potentially long-running extension point requires timeouts and cancellation. Plugins must not hold requests or connections indefinitely.

### 15.5. Versions and Trust Policies

Manifests must declare plugin ID, version, API compatibility, and required capabilities. The host verifies these before activation.

### 15.6. Isolate Untrusted Plugins

Third-party plugins can run in separate processes or sandboxes. Do not share secrets or grant broader permissions than necessary.

## 16. Safe Error Handling and Logging

### 16.1. Clear Errors Without Exposing Internals

When input is rejected, return an error code and field path sufficient for the client to fix it. Never return stack traces, SQL statements, absolute paths, or internal class names.

### 16.2. Do Not Hide Security Errors

Never turn an injection attempt into an empty result or default success. Reject the operation and record an appropriate event.

### 16.3. Selective Logging

Logs may record:
- Request ID.
- Rule or query ID.
- Schema version.
- Sink or capability.
- Error code.
- Actor and tenant per policy.
- Validation outcome.

Avoid logging secrets, tokens, sensitive raw payloads, or unnecessary personal data.

### 16.4. Correlation IDs

Correlation IDs link API requests, runtime evaluations, queries, and plugin calls. They enable investigation without logging entire payloads everywhere.

### 16.5. Audit Trails

For sensitive actions, audits should record actor, action, resource, decision, rule revision, and timestamp. Audit records must be protected against unauthorized modification.

### 16.6. Security Event Classification

Distinguish:
- Input validation failures.
- Forbidden function calls.
- Unauthorized resource access.
- Suspicious query structures.
- Sandbox violations.
- Resource limit exceeded.
- Plugin integrity failures.

Not every validation error is an attack; avoid excessive alerting.

## 17. Resource Limits and Anti-Abuse

### 17.1. Expression Complexity

Limit AST depth, node count, function call count, and expression size. A syntactically valid expression can still consume excessive CPU.

### 17.2. Query Limits

Limit query duration, row count, join depth, subquery count, and result size. Never let DSL users disable all limits themselves.

### 17.3. Regex Complexity

User-supplied regexes can trigger catastrophic backtracking. Use time-bounded engines or safe regex grammars, limit lengths, and avoid dangerous patterns.

### 17.4. Recursion and Loops

Limit recursion depth, loop iterations, rule trigger counts, and evaluation time. The runtime must support cancellation.

### 17.5. Memory and Payload Size

Set caps on payloads, collections, binary data, and intermediate results. Streaming reduces memory usage but still requires quotas.

### 17.6. Rate Limiting

Rate-limit requests or evaluations by user, tenant, and endpoint. Rate limits complement resource quotas; they do not replace per-query cost controls.

## 18. Testing Injection Prevention

### 18.1. Parameter Binding Unit Tests

Verify inputs containing quotes, comment markers, or special characters are bound as data and never alter query structure.

### 18.2. Dynamic Identifier Tests

Submit field names outside the allowlist and confirm rejection. Also test lookalike names, Unicode characters, and case variants if policy is case-sensitive.

### 18.3. Expression Injection Tests

Try passing strings with operators, function calls, or extra syntax into parameters. Verify they remain literal data and are never re-parsed.

### 18.4. Template Context Tests

Verify data rendered in HTML text, attributes, and URL contexts is properly encoded. Do not rely on a single assertion for every context.

### 18.5. Command Invocation Tests

Use fake executables or process harnesses to confirm input becomes a single argument and cannot inject extra flags or commands. Never run test payloads against production hosts.

### 18.6. Path Containment Tests

Test path traversal, alternative separators, percent encoding, Unicode normalization, and symlinks. Verify the final resolved file stays inside the allowed region.

### 18.7. Authorization Tests

Use different users and tenants to test cross-resource access. Include tests where the client alters `tenantId` in the payload.

### 18.8. Fuzzing

Fuzz parsers, serializers, query builders, and deserializers with malformed strings, deeply nested payloads, control characters, and invalid encodings. Monitor for crashes, timeouts, and resource exhaustion.

### 18.9. Property-Based Tests

A useful invariant is that changing parameter values must not change node counts or query plan structure:

~~~text
structure(compile(query, parameter = valueA))
    == structure(compile(query, parameter = valueB))
~~~

Values may differ, but query structure must remain identical when only parameters change.

### 18.10. Regression Tests

Every discovered injection bug needs a reproduction test at the exact sink. When upgrading compilers, runtimes, drivers, or plugins, re-run the security regression suite.

### 18.11. Negative Tests

Confirm unauthorized function calls are rejected, non-allowlisted network hosts are blocked, oversized queries are capped, and sandbox violations are handled properly.

## 19. Static Analysis and Secure Code Review

### 19.1. Finding Source-to-Sink Flows

Static analysis can trace flows from requests, files, or databases to SQL, shells, templates, and evaluators. Flag dangerous APIs as sinks.

### 19.2. Detecting String Concatenation

Locate where queries or commands are built via string concatenation. Not all concatenation is dangerous, yet strings reaching interpreters or processes must be inspected.

### 19.3. Safe API Wrappers

Create wrappers for query execution, process launching, template rendering, and file access. Reviews can focus on a few wrapper APIs rather than every raw dangerous primitive call site.

### 19.4. Per-Sink Code Review Checklist

For each sink, reviewers must confirm:
- Is structure fixed?
- Are values parameterized?
- Are identifiers allowlisted?
- Is context encoding correct?
- Are permissions checked?
- Are resources bounded?
- Are errors and logs safe?

### 19.5. Dependency Scanning

Database drivers, template engines, expression engines, and plugin runtimes can also have vulnerabilities. Track versions, advisories, and security updates.

## 20. Secure Runtime Architecture

A reference architecture:

~~~mermaid
flowchart TD
    A["Untrusted Request / Event"] --> B["Parse and Size Limits"]
    B --> C["Schema and Type Validation"]
    C --> D["Authentication and Authorization Context"]
    D --> E["Typed DSL AST / Compiled Plan"]
    E --> F["Capability-Aware Evaluator"]
    F --> G["Safe Query Builder"]
    F --> H["Allowlisted Function Registry"]
    F --> I["Context-Safe Template Renderer"]
    G --> J["Parameterized Data Access"]
    H --> K["Scoped Service Facades"]
    I --> L["Contextual Output Encoding"]
    J --> M["Structured Result / Audit"]
    K --> M
    L --> M
~~~

### 20.1. Ingress Layer

The ingress layer checks payload size, content type, encoding, and structure before constructing domain objects.

### 20.2. Typed Model

Payloads are converted into explicit data types. Never keep raw strings representing every type.

### 20.3. Authorization Context

The runtime receives verified principal and capabilities from the server. Never take permissions directly from client-controlled fields.

### 20.4. Evaluator

The evaluator executes only valid ASTs or plans using the function registry and resource quotas.

### 20.5. Safe Sink Adapters

Query builders, template renderers, process adapters, and file services provide context-specific APIs. Never expose a generic `execute(string)` method.

### 20.6. Results and Auditing

Results are serialized per schema, while auditing records decisions and execution provenance without leaking sensitive data.

## 21. Example: Safe Query DSL

Suppose an API lets users search customers by status, minimum age, and sort field.

### 21.1. Request Schema

~~~text
type CustomerSearchRequest {
    status: CustomerStatus
    minimumAge: Integer min(0) max(120)
    sortField: CustomerSortField
    descending: Boolean
}
~~~

### 21.2. Fixed DSL Query

~~~text
query searchCustomers(input: CustomerSearchRequest) {
    from Customer
    where status == input.status
      and age >= input.minimumAge
    orderBy input.sortField direction input.descending
    select {
        id: id,
        name: name,
        age: age
    }
}
~~~

In a real DSL, `sortField` must be an enum or symbol mapped by the compiler to a registered identifier. Never treat it as an arbitrary SQL string.

### 21.3. SQL Backend

~~~sql
SELECT id, name, age
FROM customer
WHERE status = ?
  AND age >= ?
ORDER BY customer_name ASC
~~~

`status` and `minimumAge` values are bound. The column name is chosen from a server-side mapping of the `CustomerSortField` enum.

### 21.4. Verification Results

- Invalid `status` enum is rejected during validation.
- Out-of-range `minimumAge` is rejected.
- Unrecognized `sortField` cannot produce arbitrary identifiers.
- Data containing quote characters remains a parameter value.
- Tenant scope is derived from authenticated context.
- Query timeout and row limit are enforced.

## 22. Example: Restricted Expression Runtime

A system lets users configure discount conditions. Instead of arbitrary code, the grammar supports only field references, literals, comparisons, and Boolean operators.

~~~text
rule DiscountEligible {
    when customer.tier == PREMIUM
      and order.total >= input.minimumTotal
    then result = true
}
~~~

### 22.1. Compile and Validate

When saving the rule:
1. Parse source into an AST.
2. Verify fields exist in the schema.
3. Verify types on both sides of comparisons.
4. Verify any functions exist in the registry.
5. Verify required capabilities.
6. Save an immutable rule revision.

### 22.2. Evaluate

At runtime:
1. Load the exact approved revision.
2. Validate the input payload.
3. Construct an evaluation context with typed values.
4. Apply tenant and capabilities.
5. Evaluate the AST.
6. Capture traces and return the result.

### 22.3. Restrictions

The rule cannot invoke reflection, read files, or access the network. If external data is needed, it calls an authorized function provider with a timeout and schema.

## 23. Example: Safely Invoking External Tools

If a DSL needs to convert files, expose an explicitly parameterized action:

~~~text
action convertDocument {
    input: FileReference
    format: OutputFormat
    result: FileReference
}
~~~

The runtime resolves `FileReference` within allowed storage, maps `OutputFormat` to fixed options, and spawns the process using an argument list. Users cannot supply executable paths or raw shell commands.

### 23.1. File Controls

- Verify the file belongs to the current tenant.
- Check MIME type and size.
- Resolve the file inside the storage root.
- Generate a server-managed output path.
- Never trust the original filename.
- Limit duration and output size.

### 23.2. Process Controls

- Fixed executable path.
- Arguments built from enums and typed values.
- No shell.
- Process runs under a least-privileged user.
- Timeouts and output caps enforced.
- Audit the action and outcome.

## 24. Common Mistakes

### 24.1. Filtering Only Dangerous Characters

Character blocklists easily miss encodings and language-specific syntax. Keep structure separate, bind values, and use allowlists.

### 24.2. Assuming Validation Alone Prevents Injection

A string with valid length or format can still alter sink syntax. Validation does not replace parameterization.

### 24.3. Using One Escape Function Everywhere

SQL, HTML, JavaScript, URLs, shells, and LDAP have different grammars. Encoders must match the exact context.

### 24.4. Re-Parsing Parameters as Code

Parameter strings must never be fed back into parsers or evaluators. If the product allows expression authoring, provide a separate authorized, sandboxed flow.

### 24.5. Using a Query Builder While Concatenating Arbitrary Identifiers

Parameter binding protects values only. Column names, tables, sort directions, and operators require allowlists or safe identifier APIs.

### 24.6. Exposing Whole Objects to the DSL

Host objects can carry sensitive methods. Use immutable data views and capability-scoped service facades.

### 24.7. Trusting Data in the Database

Previously stored data does not automatically become trustworthy. When reused at a sink, validate and encode it for that context.

### 24.8. Granting Overly Broad Runtime Privileges

An injection bug causes damage within the scope of permissions held by the runtime. Least privilege limits blast radius.

### 24.9. Ignoring Resource Exhaustion

An expression without injection syntax can still produce massive queries, CPU-heavy regexes, or deep recursion. Enforce quotas, timeouts, and cancellation.

### 24.10. Logging Full Payloads for Debugging

Logging raw inputs can leak secrets and personal data. Use structured events, masking, and correlation IDs.

### 24.11. Skipping Tests Against Real Backends

A safe AST can still be translated into unsafe SQL by a backend adapter. Run integration tests against the actual supported drivers and engines.

### 24.12. Treating a Sandbox as Sufficient

A sandbox requires capability configuration, resource limits, isolation, and updates. It does not replace parameter binding or authorization.

## 25. Injection Prevention Implementation Process

A practical process may include:

1. **Inventory data sources:** requests, events, files, databases, DSL source, and plugins.
2. **Inventory sinks:** SQL, NoSQL, expressions, templates, processes, files, URLs, LDAP, and serializers.
3. **Map data flows:** trace every path from source to sink.
4. **Separate code and data:** parse DSL into ASTs/typed plans; never concatenate input into source.
5. **Use safe APIs:** parameterized queries, process argument lists, template variables, and path APIs.
6. **Enforce allowlists:** fields, operators, functions, templates, and resources.
7. **Validate types and domains:** schemas, ranges, lengths, enums, nullability, and canonical forms.
8. **Enforce authorization:** principals, tenant scope, object-level access, and capabilities.
9. **Bound the runtime:** timeouts, memory, query cost, recursion, output, and rates.
10. **Isolate plugins:** processes or sandboxes when required by trust levels.
11. **Handle errors and logs:** stable error codes, correlation IDs, masking, and auditing.
12. **Write security tests:** injection payloads, boundaries, fuzzing, authorization, and regressions.
13. **Run static analysis:** detect source-to-sink flows and dangerous APIs.
14. **Monitor dependencies:** keep database drivers, interpreters, template engines, and plugin runtimes patched.
15. **Re-evaluate:** when adding sinks, function providers, or capabilities, update the threat model and tests.

## 26. Self-Assessment Questions

1. What is runtime injection and how does it differ from ordinary syntax errors?
2. Distinguish source, transformation, and sink in a data flow.
3. Why are parameterized queries safer than concatenating SQL strings?
4. Why cannot column names be bound like ordinary values?
5. How does a typed AST help prevent expression injection?
6. Why should full-privilege host objects not be placed into DSL context?
7. How does escaping differ from validation and canonicalization?
8. Why cannot one encoder serve SQL, HTML, and shell simultaneously?
9. What controls are required for path traversal and URL injection?
10. How does capability security limit the impact of injection?
11. How does taint tracking help discover source-to-sink flows?
12. Which resource limits should apply to an expression runtime?
13. How do you test dynamic identifiers and parameter binding?
14. Why are integration tests against real backends necessary?
15. What should logs and audits capture for investigation without exposing sensitive payloads?

## Conclusion

Preventing runtime injection in a DSL begins by keeping code separate from data. DSL source should be parsed into a typed AST; runtime values are passed through parameters and evaluation contexts. Query engines need parameterized statements, identifiers must be allowlisted, templates must encode for the exact output context, and process and file access require safe APIs with restricted permissions and paths.

Alongside proper sink handling, the runtime must validate types and value domains, check authorization on the server, grant minimal capabilities, isolate untrusted plugins, and limit CPU, memory, time, and data sizes. Threat modeling, taint analysis, static analysis, fuzzing, security regressions, and integration tests verify these boundaries across the entire data path. When these controls are built into the principles of the DSL and runtime, users retain expressive flexibility while input data cannot turn itself into unintended executable commands.
