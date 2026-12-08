# Backends and Targets

## 1. Backends and Targets in DSL Architecture

A Domain-Specific Language (DSL) needs a component that turns user-written descriptions into behavior or output that a system can use. The component responsible for this task is commonly called the **backend**. The backend receives a parsed and validated representation, then interprets, executes, transforms, or generates an artifact suitable for the target environment.

A **target** is the environment or format toward which the DSL is directed. Depending on the problem, a target can be:

- A program execution platform, such as the JVM, a browser, or a dedicated runtime.
- A programming language, such as Java, Kotlin, JavaScript, or SQL.
- An execution system, such as a workflow engine, rule engine, or orchestration platform.
- A data or configuration format, such as JSON, YAML, XML, or a schema.
- An external protocol or service for which the DSL needs to construct requests.

The two terms are closely related but not synonymous. The backend is the processing component or strategy; the target is the destination or form the output aims for. For example, a Java code-generation backend can target the JVM; another backend can interpret the same domain model directly inside an application. In some architectures, backend and target are paired together; in others, a single backend can support multiple targets.

When designing a DSL, two separate questions must be answered:

1. **What does the DSL need to produce or accomplish?** This is a decision about behavior and output artifacts.
2. **Where and how will that behavior be processed?** This is a decision about the backend and target.

Without clarifying these two questions, a team might design an attractive syntax without knowing how descriptions will be executed, translated, or integrated into a system.

## 2. Position of the Backend in the DSL Pipeline

A DSL architecture typically has stages from source text to output. Naming and module boundaries may vary, but the processing flow usually consists of:

1. **DSL source:** text or configuration authored by users.
2. **Lexer and parser:** recognize tokens and syntactic structure.
3. **AST:** tree representation of syntactic structure.
4. **Semantic analysis:** checks names, types, scopes, rules, and domain validity.
5. **IR:** normalized intermediate representation ready for backend processing.
6. **Backend:** interprets the IR, executes it, or converts it into another output.
7. **Target/runtime:** where the output is executed, loaded, stored, or sent.

Conceptual flow:

~~~text
DSL source
   |
   v
Lexer / Parser
   |
   v
AST
   |
   v
Semantic analysis
   |
   v
Validated IR
   |
   +--------------------+
   |          |         |
   v          v         v
Backend A  Backend B  Backend C
   |          |         |
   v          v         v
Java/JVM    SQL       JSON config
   |          |         |
   v          v         v
Application Database  Target system
~~~

The backend usually begins after the structure and meaning of the DSL have been determined. This allows multiple backends to share the same parser, domain model, and validation rules. If each backend parsed source text on its own, different targets might interpret the same DSL differently.

Not every architecture requires a separate IR. For a small DSL, the validated AST can be used directly by the backend. For a large DSL or multiple targets, a separate IR usually helps reduce coupling to syntax details and clarifies the semantics backends must preserve.

## 3. Common Backend Types

A backend is chosen based on how the DSL needs to be used. Several common types can be combined.

### 3.1 Interpreter — Interpretive Backend

An interpreter reads an AST or IR and directly executes the corresponding operations. It does not necessarily generate source code or another program file.

For example, a DSL describing routing conditions can be traversed rule by rule by an interpreter, evaluating conditions against request data and returning a target handler.

Advantages:

- Can be implemented quickly for small or medium-scoped DSLs.
- Easy to bind to objects and services of the current application.
- Can provide error messages tied to individual DSL expressions.
- Requires no compilation pipeline to another language.

Limitations:

- Each execution may have to traverse and re-evaluate the representation.
- Performance depends on the interpreter and how it is optimized.
- Direct implementation may tightly couple DSL semantics to the application runtime.

An interpreter is suitable when descriptions are loaded and run inside an application controlled by the team, especially when rules must change without recompiling the entire application.

### 3.2 Code Generator — Code-Generating Backend

A code generator translates an AST or IR into source code of another language. The generated code can then be compiled or run by the corresponding tools.

For example, a DSL describing invoice validation rules can generate a Java class containing checks. The Java application then invokes the generated class as part of invoice processing.

Advantages:

- Can leverage the compiler, libraries, debugging tools, and ecosystem of the target.
- Part of the interpretation overhead is shifted to the generation and compilation phases.
- Output can be stored, inspected, or deployed independently.

Limitations:

- Must manage generated source code, compilation errors, and differences between target versions.
- Debugging can be difficult if target code lines cannot be mapped back to DSL locations.
- Generated code should avoid unnecessary dependencies on internal generator structures.

### 3.3 Transpiler — Language-to-Language Backend

A transpiler translates a source language or intermediate representation into another language at an equivalent abstraction level. In practice, the boundary between a transpiler and a code generator is not always rigid.

For example, an expression DSL can be translated into JavaScript to run in a browser or into Java to run on a server.

A transpiler must preserve program meaning. If the target language handles numbers, null, time, or errors differently from the DSL, the backend must emulate the DSL behavior or reject constructs that cannot be safely converted.

### 3.4 Compiler Backend — Backend Compiling to Machine Code or Bytecode

A compiler backend can translate an IR into bytecode, machine code, or a lower-level representation. This approach typically appears when a DSL requires high performance, optimizations, or needs to run on an existing low-level runtime.

A compiler backend typically must handle:

- Type representation and conversion rules.
- Register or memory allocation depending on the target.
- Calling conventions and data layout.
- Expression and control-flow optimizations.
- Metadata, debug information, and runtime library linking.

This option has a higher implementation cost. Do not build a complex compiler backend if an interpreter or code generator already meets the DSL's requirements.

### 3.5 Configuration or Data-Generating Backend

Not every DSL needs to generate executable programs. Some DSLs only describe configurations, schemas, plans, or structured documents.

Examples:

- A form DSL can generate JSON Schema.
- A workflow DSL can generate configuration for a workflow engine.
- An infrastructure DSL can generate manifests for a deployment platform.
- A reporting DSL can generate query configurations or metadata for a reporting tool.

This type of backend must ensure the output conforms to the schema, preserves field meanings, and can be loaded by the target without requiring further arbitrary code interpretation.

### 3.6 Query-Generating Backend

A DSL can express search, filtering, or aggregation conditions. The backend translates that description into SQL or another query language.

For example, the business expression "invoices with total amount of one million VND or more and status open" can be translated into a database query condition.

A query backend must pay particular attention to:

- Parameterizing values to prevent SQL injection.
- Mapping domain names to tables, columns, and relationships.
- Null semantics and comparison operations.
- Pagination, sorting, and data limits.
- Expressive capabilities of the target database.
- Access permissions and data scope the user is permitted to view.

Never concatenate strings directly from DSL text into SQL. Build a typed expression tree, validate it, and then generate queries with bound parameters.

## 4. What Can a Target Be?

A target is not only a programming language. It should be identified based on practical usage.

| Target group | Examples | Output produced by the backend |
|---|---|---|
| Application runtime | JVM, JavaScript runtime | Bytecode, source code, or execution structures |
| Programming language | Java, Kotlin, JavaScript | Compilable or runnable source code |
| Database | PostgreSQL, Oracle, MySQL | SQL matching the DBMS dialect |
| Rule engine | Policy evaluation engine | Rule sets or corresponding configuration |
| Workflow engine | Process orchestration platform | Workflow model or configuration file |
| Data format | JSON, YAML, XML | Structured documents |
| Schema/validation | JSON Schema or custom schema | Structural definitions and constraints |
| External service | Integration API or protocol | Requests, payloads, or service calls |

A target must be specified more concretely than a technology name. For instance, "SQL" is not specific enough because PostgreSQL, Oracle, and MySQL differ in syntax, data types, functions, and behavior. Similarly, "Java" requires specifying the language version, runtime version, and libraries the generated code is permitted to use.

When choosing a target, know:

- Version and deployment environment.
- Available type system and data types.
- How errors and exceptions are represented.
- How data or resources are accessed.
- Synchronous, asynchronous, or distributed capabilities.
- Security restrictions and execution permissions.
- Build, deploy, and operational workflows.

## 5. How Does an IR Decouple the Language from the Backend?

An IR (Intermediate Representation) is a structured model used to express the analyzed meaning of a DSL program. An IR usually depends less on how the user wrote the syntax and less on a specific target.

For example, a user writes:

~~~text
hoa_don tong_tien >= 1000000
va trang_thai == "MO"
~~~

The parser can produce an AST reflecting the operators and property names. After semantic analysis, the system can build a conceptual IR:

~~~text
AND
  GREATER_OR_EQUAL
    PROPERTY: invoice.total
    DECIMAL: 1000000
  EQUAL
    PROPERTY: invoice.status
    STRING: "MO"
~~~

This IR does not dictate generating Java or SQL. A Java backend can generate Java expressions; an SQL backend can generate query conditions. Both must understand `invoice.total`, `invoice.status`, and the comparison operations under the same semantic contract.

### 5.1 Where Do AST and IR Differ?

An AST typically reflects the syntactic structure received by the parser. An IR can strip away unnecessary syntactic details, normalize expressions, and add types and analysis metadata.

| Aspect | AST | IR |
|---|---|---|
| Purpose | Represent source structure | Represent meaning for downstream processing |
| Syntax dependence | Usually higher | Usually lower |
| Type information | May be incomplete | Usually enriched after semantic analysis |
| Optimization | Can be performed | Usually a convenient place for normalization and optimization |
| Multiple backends | Usable directly for small DSLs | Useful when multiple targets are needed |

Not every project needs two separate structures. If the AST is already stable and contains complete semantic information, it can serve as the IR. What matters is that the backend receives a clear contract and does not have to guess meaning from syntax.

### 5.2 What Information Should the IR Retain?

Depending on the DSL, the IR may contain:

- Node types and operators.
- Expression data types.
- Resolved names and identifiers.
- Variable scopes and references.
- Source location information for error reporting.
- Business rules or metadata.
- Validated type conversions.
- DSL semantic version.

Do not put every target-specific detail into the shared IR. If the IR contains too many details specific to SQL or the JVM, other backends become coupled to one platform. When a target genuinely needs dedicated information, clearly scoped metadata can be attached or a target-specific IR can be used after the shared IR stage.

## 6. Designing the Contract Between IR and Backend

A backend must accept inputs and return results via a stable interface. This contract should specify:

1. Which node kinds the backend supports.
2. Which data types are supported and how conversions work.
3. How unsupported nodes are handled.
4. How error messages and warnings are produced.
5. Which runtime dependencies the output requires.
6. How DSL positions map to output positions.
7. Target-specific configuration options.

A conceptual interface might look like:

~~~java
interface DslBackend {
    TargetDescriptor target();

    BackendResult generate(
        ValidatedIr program,
        BackendOptions options
    );
}
~~~

This is an architectural example, not a mandatory Java or library API. `ValidatedIr` represents a validated program; `BackendResult` can contain source code, configuration, metadata, warnings, and the list of required dependencies.

Errors should be distinguished by stage:

- **Syntax error:** DSL source does not follow the grammar.
- **Semantic error:** invalid name, type, or domain rule.
- **Backend error:** valid IR, but the backend does not support a construct or option.
- **Target/build error:** output was generated, but the compiler, database, or runtime rejects it.
- **Runtime error:** valid program, but runtime data or environment causes an error.

Error messages should identify the relevant stage and location. Avoid collapsing everything into "invalid DSL", because users and developers need to know whether the issue lies in syntax, domain rules, or target capabilities.

## 7. Example: An Invoice Validation DSL with Multiple Targets

Suppose an organization wants to describe invoice validation conditions with a DSL. An illustrative policy:

~~~text
invoice_policy "Hoa don hop le"
  require total >= 1000000
  require currency in ["VND", "USD"]
  require customer.status == "ACTIVE"
~~~

This is hypothetical syntax to illustrate the architecture. In a real project, the team must define the currency unit, when customer status is checked, the meaning of total amount, and the authoritative data source.

After the parser and semantic analyzer verify that:

- `total` is a monetary value.
- `currency` is a currency code.
- `customer.status` is an accessible property in the invoice context.
- Operators are applied to compatible data types.

The system produces an IR containing three conditions. From this IR, different backends can be built.

### 7.1 Java Target

The Java backend can generate a validation class:

~~~java
public final class HoaDonHopLe {
    public boolean test(Invoice invoice) {
        return invoice.total().compareTo(
                   new BigDecimal("1000000")
               ) >= 0
            && Set.of("VND", "USD")
                   .contains(invoice.currency())
            && "ACTIVE".equals(
                   invoice.customer().status()
               );
    }
}
~~~

The illustrative code uses `BigDecimal` to avoid binary floating-point rounding errors when handling money. A real generator must decide how to handle null values, missing customers, imports, class names, packages, Java version, and how to produce failure reasons for each condition.

### 7.2 JSON Schema Target

The JSON Schema backend can generate a schema describing part of the structure and conditions:

~~~json
{
  "type": "object",
  "properties": {
    "total": {
      "type": "number",
      "minimum": 1000000
    },
    "currency": {
      "enum": ["VND", "USD"]
    },
    "customer": {
      "type": "object",
      "properties": {
        "status": {
          "const": "ACTIVE"
        }
      },
      "required": ["status"]
    }
  },
  "required": ["total", "currency", "customer"]
}
~~~

The schema can validate JSON structure and some conditions. However, whether this schema is fully equivalent to the business rule depends on how money, decimals, missing values, and cross-field constraints are represented. The backend must publish the supported subset of semantics and reject or warn on constructs that cannot be equivalently represented.

### 7.3 SQL Target

The SQL backend can generate a filtering condition:

~~~sql
SELECT invoice_id, total, currency, customer_id
FROM invoice
WHERE total >= ?
  AND currency IN (?, ?)
  AND customer_status = ?;
~~~

The question marks are parameters bound separately, not text concatenated from the DSL. In a real system, `customer_status` might reside in a `customer` table and require a JOIN. The backend needs to know the mapping from domain model to data schema, access permissions, column types, and SQL dialect.

### 7.4 Why Are the Three Outputs Not Automatically Equivalent?

Java may access an in-memory customer object; JSON Schema validates a document; SQL evaluates data in a database. The three environments differ in null handling, missing data, numeric types, relationships, and the time when data is read.

For example, if `customer` does not exist:

- Java may throw a `NullPointerException` if generated code does not check.
- JSON Schema may reject it for missing the `customer` field.
- An SQL JOIN may filter out the row or return results depending on the JOIN type.

If the DSL specifies "without a customer, the invoice is invalid", each backend must produce equivalent behavior. If unable to do so, the backend must clearly report the limitation rather than silently generating output with a different meaning.

## 8. Supporting Multiple Targets

A DSL may need to run across multiple platforms because server applications, browsers, databases, or operational tools have different requirements.

A multi-target architecture typically has:

- A shared frontend for parsing syntax.
- A shared semantic analyzer for determining meaning.
- A shared IR describing target-independent semantics.
- Multiple separate backends for each target type.
- Capability checks to detect non-convertible constructs.

Benefits:

- Users learn only one language.
- Targets share domain definitions.
- Targets can be added without rewriting the entire parser.
- Consistency can be tested across execution strategies.

Costs and challenges:

- Each backend must maintain semantic equivalence.
- Targets have different capabilities; not every construct can be translated.
- Must test against each runtime or platform version.
- Documentation must state which features are supported on which target.

### 8.1 Choosing a Common vs. Target-Specific Strategy

There are two design directions:

**First approach: shared IR with specialized backends.** This is suitable when targets can express the same semantic subset. Each backend translates the same IR into its own format.

**Second approach: target-specific models or extensions.** This is needed when a target has special capabilities or requires dedicated metadata. However, extensions must be clearly marked so they do not give the impression that every target supports them.

Avoid making the shared IR overly broad just to accommodate every isolated feature. A clear semantic subset with capability checking is usually easier to maintain than a common model full of inconsistent optional flags.

### 8.2 Feature Support Matrix

A matrix can be published for users and developers:

| DSL Feature | Java backend | JSON Schema backend | SQL backend |
|---|---|---|---|
| Numeric comparison | Yes | Yes, per schema type | Yes, depends on column type |
| Value-set check | Yes | Yes | Yes |
| Nested property access | Yes, if model supports | Yes, per JSON structure | Requires JOIN or JSON mapping |
| Arbitrary function calls | Requires whitelist/runtime | Usually unsupported | Arbitrary calls unsupported |
| External service access | Requires runtime | Not a goal of schema | Usually unsuitable |
| Current-time conditions | Must define clock | Requires extension or input value | Must define function and timezone |

The table is illustrative only. Actual capabilities depend on the DSL, backend, target version, and semantic contract. A "Yes" cell must not be treated as a guarantee of equivalence without tests.

## 9. Semantics Must Remain Consistent Across Targets

The biggest challenge of a multi-backend architecture is preserving meaning. The same DSL expression must produce equivalent results within the scope that backends claim to support.

Areas prone to divergence include:

### 9.1 Numeric Types and Operations

Java has multiple numeric types; JavaScript uses Number for most ordinary calculations; SQL depends on column types and DBMS. Integers, decimals, precision, and rounding can differ.

For currency, clearly define:

- Value representation type.
- Precision and scale.
- Rounding rules.
- Currency units and conversion.
- Comparisons across different units.

Do not let backends choose default numeric types without a contract from the DSL.

### 9.2 Null, Missing, and Unknown Values

A field with no value can carry different meanings: not provided, not applicable, nonexistent, or unknown. If a DSL collapses all cases into a single `null` value, comparisons and conditions can produce surprises.

SQL uses three-valued logic in many comparisons; JSON distinguishes an absent property from a property with value `null`; Java can use `null` or `Optional`.

The DSL must clearly define:

- Is a missing property an error?
- Can `null` be compared?
- Is an unknown condition treated as false, an error, or a distinct state?
- How do `AND`, `OR`, and `NOT` operators handle unknown states?

Backends must implement those exact rules or report unsupported.

### 9.3 Time and Timezones

Targets may have different default timezones, timestamp precision, or daylight-saving transition behavior.

If the DSL has temporal conditions, specify:

- Instant vs. local date-time.
- Timezone used for evaluation.
- Inclusive vs. exclusive start and end bounds.
- Precision and rounding rules.
- Where the clock comes from and whether it can be fixed in tests.

### 9.4 Evaluation Order and Side Effects

An expression may call functions, access data, or cause side effects. If a target changes evaluation order, results or effects can differ.

A declarative DSL should generally restrict side effects in conditional expressions. If allowed, evaluation order, invocation counts, and error handling must be explicitly specified.

### 9.5 Errors and Results

One target may throw an exception while another returns an error code or empty result. The DSL should define a business-level error model and require backends to map it in a traceable way.

For example, "not eligible" is a business outcome; "unable to connect to database" is an infrastructure error. Do not collapse both into the same `false` value.

## 10. Choosing the Right Backend and Target

There is no single best backend for every DSL. Choices must reflect how users use descriptions, operational requirements, and the development team's capabilities.

| Criterion | Questions to answer |
|---|---|
| Purpose | Does the DSL compute, control, configure, or query? |
| Users | Who writes and who operates the descriptions? |
| Change frequency | Are rules updated frequently or only on software releases? |
| Performance | Are there specific latency, throughput, or startup time requirements? |
| Environment | Does it run in an application, browser, database, or external platform? |
| Integration | Does the target have suitable libraries, APIs, or runtimes? |
| Security | Can descriptions access files, network, databases, or call arbitrary code? |
| Testability | Can results be compared and equivalence verified? |
| Maintainability | Can the team upgrade targets and maintain generators? |
| Observability | Can results be traced back to DSL lines and source rules? |

Some guidelines:

- Choose an interpreter when rules must be loaded and executed dynamically in a runtime controlled by the team.
- Choose a code generator when you want to leverage existing languages and tools, or need packaged output.
- Choose an SQL backend when the problem is genuinely data querying and needs to leverage the database.
- Choose a configuration-generating backend when the target already has a suitable execution engine.
- Build a deep compiler backend only when performance or lower-level code control is a proven requirement.

Start with one target that delivers clear value, verify the DSL solves real work, and then expand. Supporting multiple targets from the start significantly increases testing and maintenance costs.

## 11. Organizing Backends in Source Code

A common organization separates shared parts from target-specific parts:

~~~text
dsl/
  frontend/
    lexer/
    parser/
    ast/
    semantic/
  ir/
    model/
    validation/
  backend-api/
    DslBackend
    TargetDescriptor
    BackendResult
  backend-java/
    JavaBackend
    JavaEmitter
  backend-sql/
    SqlBackend
    SqlDialect
  backend-json-schema/
    JsonSchemaBackend
  runtime/
    diagnostics/
    source-mapping/
~~~

This is a conceptual breakdown; each directory does not have to be a separate Gradle or Maven module. For a small project, they can live in one module while keeping packages and responsibilities separated.

Several principles:

- Frontend does not depend on specific backends.
- IR does not import target classes unless necessary.
- Backends do not re-parse source text on their own.
- Each backend explicitly declares its version and supported capabilities.
- Runtime dependencies are published alongside outputs.
- Errors and warnings use a common model, with source locations when possible.
- Never let one backend alter shared semantics to fit its own limitations.

If a backend registration mechanism exists, backend selection should be based on explicit target identifiers and configuration. Avoid auto-selecting backends by class-loading order or file names because results can vary across environments.

## 12. Testing Backends and Targets

Parser tests passing do not prove the backend is correct. Output and behavior on the target must be verified.

### 12.1 Code or Configuration Generation Tests

Given a fixed IR input, compare the output against expected results (golden files or snapshots). Check:

- Output syntax is valid.
- Names, types, and parameters are generated accurately.
- No unintended data or code is emitted.
- Source location information is preserved if supported.
- Output is deterministic given the same input and options.

Snapshots are useful for catching unintended changes, but are insufficient to prove semantics. Code may change formatting while remaining equivalent, or match a snapshot while still running incorrectly.

### 12.2 Testing on Real Targets

Compile Java code with the committed JDK version; load JSON Schema with a supported validator; run SQL against the corresponding database. Test both valid and invalid cases.

### 12.3 Equivalence Testing Across Backends

With the same dataset and the same DSL program, run the backends and compare results within the shared feature set.

Example:

| Test case | Expected business outcome |
|---|---|
| Total below threshold | Invalid |
| Total equal to threshold | Valid if using greater-than-or-equal |
| Unsupported currency | Invalid |
| Inactive customer status | Invalid |
| Missing customer | Per defined policy |

If a target cannot express a test case, clearly mark the support limitation. Do not skip that case and claim two backends are fully equivalent.

### 12.4 Error and Diagnostics Testing

Test cases where a backend encounters an unsupported node, invalid type, misconfigured target, or failing build tool. Messages should state:

- Error type and stage where it occurred.
- Relevant DSL location if available.
- Target and version in use.
- Workaround or alternative feature if identifiable.

### 12.5 Security Testing

Especially for backends generating SQL, source code, or workflows:

- Do not execute arbitrary code just because DSL text contains a function name.
- Use whitelists for permitted functions, properties, and operations.
- Bind parameters instead of concatenating query strings.
- Limit resources, execution time, and invocation counts.
- Control runtime access permissions.
- Do not let backend errors expose secrets or out-of-scope data.

## 13. Source Mapping, Debugging, and Operations

When a backend generates code, target errors often occur on lines of generated code rather than lines of DSL the user wrote. Source mapping helps link positions in the output back to source locations.

For example, if line 12 of Java was generated from the 3rd condition in a DSL file, the error message can show both the DSL location and the Java code location. This helps users fix the description instead of having to understand all the generated code.

Backend output should also include metadata:

- DSL version and backend version.
- Target and target version.
- Input source hash or identifier.
- Generation timestamp.
- Required runtime dependencies and libraries.
- Feature or limitation warnings.

For directly executed backends, logs or traces are needed to see which rules were evaluated, which version input data belonged to, and why a result was returned. Only log permitted information; avoid storing unnecessary sensitive data.

## 14. DSL, Backend, and Target Versioning

The three components can evolve independently:

- **DSL version:** changes language grammar or semantics.
- **Backend version:** changes how IR is translated or output is generated.
- **Target version:** changes the runtime, compiler, database, or target format.

A new backend may support one DSL version but not an older one. A new database version may change capabilities or syntax used by the backend.

Maintain a clear compatibility matrix:

| DSL | Backend | Target | Status |
|---|---|---|---|
| 1.x | Java backend 1.x | Published JDK version | Supported |
| 1.x | SQL backend 1.x | Published PostgreSQL version | Supported |
| 2.x | Java backend 1.x | Published JDK version | Needs verification |

The table above only illustrates how compatibility is documented. A project must fill in actual versions, support policies, and end-of-support dates.

When DSL semantics change, consider migration, deprecation warnings, and the ability to re-run verified examples. Never silently alter how a deployed policy is interpreted.

## 15. Common Pitfalls

### Conflating Backend with Target

The backend is the processing component; the target is the destination environment or format. Mixing the two concepts blurs responsibilities across code generation, execution, and configuration.

**Solution:** document the backend, target, and output contract separately.

### Designing the DSL for One Technology Too Early

If syntax directly embeds target table names, classes, or APIs, the language can become a thin wrapper over that technology and become hard to port across environments.

**Solution:** keep business concepts in the frontend and IR; place technical mappings in the backend whenever possible.

### Assuming Identical Syntax Always Has Identical Behavior

Targets may handle null, numbers, time, and errors differently.

**Solution:** define semantics at the DSL level, write equivalence tests, and publish limitations.

### Trying to Support Every Target

Some constructs cannot be expressed on another target while preserving the same meaning.

**Solution:** define a common feature set, check capabilities before generating output, and explicitly reject incompatible constructs.

### Letting Backends Handle Syntax and Domain Rules Independently

Each backend may interpret things differently, creating hard-to-find bugs.

**Solution:** use a shared frontend and semantic analyzer; backends receive a validated AST or IR.

### Checking Only the Output File

A syntactically valid Java or JSON file can still execute the wrong business rule.

**Solution:** run the output on the real target and verify results with confirmed business examples.

## 16. Design Decisions to Document

Before implementing a backend, write a decision record covering:

| Decision | Details to clarify |
|---|---|
| Backend purpose | Codegen, interpretation, transpilation, query generation, or configuration |
| Target | Technology name, version, and deployment environment |
| Input | AST or IR, validation state, and required metadata |
| Feature set | Supported nodes, types, and operators |
| Semantics | Null, numbers, time, errors, evaluation order |
| Output | Files, bytecode, configuration, queries, or execution results |
| Runtime | Libraries and services required at runtime |
| Limitations | Unsupported constructs and how errors are reported |
| Security | Permissions, sandbox, resource limits, and data handling |
| Testing | Golden tests, target integration, and equivalence tests |
| Versioning | Compatibility across DSL, backend, and target |
| Operations | Logging, source mapping, deployment, and rollback |

These decisions help the team assess maintenance costs before committing to additional targets. They also tell users where a DSL description can run and which features apply in that environment.

## 17. Self-Check Questions

1. Distinguish between backend and target in DSL architecture.
2. At which stage does the backend sit in the pipeline from DSL source to executable program?
3. State the differences among an interpreter, a code generator, and a transpiler.
4. Why does a multi-target DSL usually need an IR?
5. What risks and differences must an SQL backend handle?
6. Why can the same expression produce different results on Java, JSON Schema, and SQL?
7. What should be done when a backend does not support a node in the IR?
8. What types of tests are needed to validate a backend?
9. How do DSL, backend, and target versions affect each other?
10. When should you start with an interpreter or a single target rather than building a multi-target compiler?

When designing a specific DSL, start from how users need to use descriptions, identify the execution environment, and choose an appropriate backend. Then write a clear semantic contract and verify outputs on real targets. A good backend must turn DSL descriptions into predictable, testable, and operable results.
