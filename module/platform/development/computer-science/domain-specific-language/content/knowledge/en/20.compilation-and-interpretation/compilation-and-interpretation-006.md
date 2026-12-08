# Target Generation

When building a Domain-Specific Language (DSL), users typically write declarations, expressions, and rules in syntax close to their business domain. To run that program on a specific platform, the system can translate DSL constructs into code of another language, an intermediate instruction form, or a format understood by the target runtime. The process of producing this target representation is called **target code generation**.

Target generation is a critical step in a DSL compiler. It turns an analyzed and validated model into output that can be executed or processed by another tool. The target can be Java, Kotlin, JavaScript, SQL, bytecode, deployment configuration, a workflow representation, or a specialized IR. Choosing a target depends on the DSL's goals, runtime environment, performance requirements, integration capabilities, and the level of control the compiler needs.

A good target generator must preserve DSL semantics, map types and operations accurately, emit safe code, support diagnostics traceable back to source, and produce deterministic output. It does not merely concatenate text strings; it transforms a structured model into a target model according to well-defined rules.

## 1. What Is Target Generation?

Target generation is the process of translating a DSL's AST or intermediate representation into a target output format. The output can be compiled further, interpreted, loaded into an engine, or deployed on another system.

For example, a DSL describing a free-shipping rule:

```text
rule freeShipping {
    when order.total >= 1_000_000 and order.status == PAID
    then shipping.fee = 0
}
```

The compiler can translate this rule into Java code, a SQL expression, rule-engine configuration, or bytecode. Each target has its own execution model, yet must preserve the exact meaning defined for the rule.

### 1.1. A Target Need Not Be a Programming Language

The word "target" refers to the output form the compiler aims to produce. Some examples:

| Target | Purpose |
|---|---|
| Java/Kotlin/C# | Integrating into JVM or .NET applications |
| JavaScript/TypeScript | Running in browsers or Node.js |
| SQL | Translating a query DSL into database queries |
| Bytecode | Running on a custom VM or runtime |
| JSON/YAML | Generating configuration for other systems |
| Workflow definition | Converting a process model into a workflow engine format |
| Custom IR | Normalizing programs before optimizing or running across multiple backends |

A target must have clear specifications for syntax, types, semantics, and limitations. For example, generating SQL must handle `null`, ordering, numeric types, collation, and transactions compatibly with the DSL.

### 1.2. Code Generation vs. Direct Execution

Two common approaches exist:

- **Compilation:** the DSL is translated into the target before execution. The target may be compiled further by another compiler or loaded directly.
- **Interpretation:** the runtime reads the AST or IR and executes nodes without necessarily generating target source code.

A system can combine both: interpreting in development mode for fast feedback, and generating target output in production to optimize performance or integration.

## 2. Position of Target Generation in the Pipeline

A typical DSL compiler pipeline:

```text
DSL Source Files
      |
      v
Lexer and Parser
      |
      v
AST
      |
      v
Name Resolution and Semantic Checking
      |
      v
Type Checking and Domain Constraints
      |
      v
Normalization / Lowering to IR
      |
      v
IR Optimization
      |
      v
Target Code Generator
      |
      v
Source code / bytecode / SQL / configuration
      |
      v
Target Compiler or Runtime
```

Not every compiler needs all of these steps. A small DSL can generate target output directly from the AST. Larger systems or multi-target compilers typically use an intermediate IR to decouple the frontend from the backend.

### 2.1. Why Is Semantic Analysis Needed Before Target Generation?

The parser knows only syntactic structure. Before generating code, the compiler needs to know which symbol each name references, what type each expression has, and whether operations are valid.

For example, `order.total + adjustment` may be syntactically valid yet lack enough information for code generation until we know whether `total` is `Money` and `adjustment` is `Percentage` or `Decimal`. If the compiler generates code before resolving types, it may pick the wrong operation or produce a target that fails to compile.

### 2.2. AST and IR

An AST usually reflects the syntactic structure and concepts of the DSL. An IR (Intermediate Representation) is an intermediate form designed to facilitate optimization or code generation.

| Characteristic | AST | IR |
|---|---|---|
| Purpose | Preserves program structure per source language | Represents operations in a form convenient for compiler/backend |
| Abstraction level | Close to DSL syntax and concepts | Can be lower-level, with clearer control flow and types |
| Source info | Usually carries source spans and source names | Can retain source mappings or origins |
| Target dependence | Usually minimally target-dependent | Can be target-independent or tailored to backends |
| Example nodes | `Rule`, `When`, `Assignment` | `LoadField`, `Compare`, `Branch`, `Store` |

An IR allows multiple backends to share a common frontend. The compiler converts AST to IR once; each backend then lowers IR to Java, SQL, or bytecode.

## 3. Defining the Target and Output Contract

Before writing a code generator, define precisely what the target is and how its output will be consumed.

Important questions:

- Is the target a source language, bytecode, query, or configuration format?
- Which target version is supported?
- Does the output require further compilation?
- Which libraries or APIs does the target runtime provide?
- What limits exist on types, precision, `null`, concurrency, or transactions?
- Is code emitted as a single file, multiple files, or a package?
- Must accompanying metadata, manifests, source maps, or schemas be generated?
- Do users need to read and edit the generated code?

For example, if the target is Java 21, the compiler can use records, sealed classes, or pattern matching supported by that version. If the target is Java 8, those constructs must be lowered into compatible forms.

### 3.1. Target Profile

A compiler can define a target profile containing:

| Property | Example |
|---|---|
| Target language | Java |
| Version | Java 21 |
| Runtime library | Compatible `dsl-runtime` version |
| Output encoding | UTF-8 |
| Package convention | Derived from DSL module |
| Null model | `Optional` or explicit null checks |
| Numeric model | `Decimal` with defined precision |
| Error model | Exceptions or `Result` type |
| Build integration | Gradle/Maven or another build system |

Defining a profile prevents the code generator from accidentally emitting features unsupported by the target runtime.

## 4. Architecture of a Target Generator

A code generator can be structured into the following components:

```text
Compiler Frontend
       |
       v
Typed AST / IR
       |
       v
Target-independent lowering
       |
       v
Target Backend
       |
       +--> Type mapper
       +--> Expression emitter
       +--> Statement emitter
       +--> Runtime API mapper
       +--> Name mangler
       +--> Source map builder
       |
       v
Output files + metadata
```

### 4.1. Target-Independent Lowering

Lowering translates high-level DSL concepts into more basic operations that multiple backends can understand.

For example, `unless condition { action }` can be lowered to `if not condition { action }`. A `Rule` can be lowered into a function accepting a context and returning an evaluation result.

### 4.2. Target-Specific Backends

The backend is responsible for lowering IR into target-specific syntax and runtime calls. `JavaBackend`, `SqlBackend`, and `BytecodeBackend` can all consume the same IR.

The backend should focus on target differences such as type representation, function calls, control flow, and runtime APIs. DSL business rules should be resolved in the frontend or IR whenever possible.

### 4.3. Runtime Support Library

Some DSL semantics are difficult or unwise to emit as raw inline code. The compiler can emit calls to a runtime library to handle:

- `Money` comparisons and unit conversions.
- Three-valued logic with `true`, `false`, and `unknown`.
- Permission and context checks.
- Data or schema access.
- Retries, transactions, and workflow state.
- Runtime diagnostics and telemetry.

The runtime library is part of the target contract. Compiler and runtime versions must be compatible.

## 5. Mapping Source Types to Target Types

Type mapping translates DSL types into corresponding target types or structures. Mappings are not always one-to-one.

Example of a simple mapping table to Java:

| DSL Type | Possible Java Type | Notes |
|---|---|---|
| `Boolean` | `boolean` or `Boolean` | Primitives cannot hold `null` |
| `Integer` | `long` or `BigInteger` | Choose based on value range and overflow |
| `Decimal` | `BigDecimal` | Specify precision and rounding |
| `String` | `String` | Specify encoding at I/O boundaries |
| `Date` | `LocalDate` | Calendar date without timezone |
| `Instant` | `Instant` | Absolute point in time |
| `Money` | Runtime `Money` class | Requires currency and domain operations |
| `List<T>` | `List<Target(T)>` | Control mutability if needed |
| `Optional<T>` | `Optional<Target(T)>` or nullable wrapper | Choose consistent null semantics |
| Enum | `enum` or value object | Preserve name and value mapping |

### 5.1. Numeric Types and Overflow

Do not map every DSL numeric type to `double`. If the DSL requires exact integers or currency, `double` introduces precision errors. The compiler must choose appropriate target types and preserve overflow, division, and rounding rules.

For example, if the DSL defines `Decimal` with fixed precision, the target can use `BigDecimal` paired with a runtime helper to apply a consistent rounding mode.

### 5.2. Nullability

Nullable types in a DSL must be mapped intentionally. If `Customer?` maps to a nullable Java reference, the backend must emit null checks or helper calls. If `Optional<Customer>` is used, all accesses and assignments must be translated accordingly.

Do not erase nullability information during lowering if DSL semantics require distinguishing absent values from normal values.

### 5.3. Domain Types

Types such as `CustomerId`, `OrderId`, `Money`, and `Percentage` might all be represented underneath as strings or numbers, yet they should not be conflated if the DSL relies on them to prevent business mistakes.

The backend can generate dedicated wrapper types or use runtime classes. The choice should weigh compatibility, overhead, serialization, and type safety guarantees.

### 5.4. Generics and Variance

If the DSL supports generics, the backend must map type parameters and their constraints. Some targets have type erasure or a different generic model than the DSL, so the compiler may need to emit runtime checks or metadata to preserve semantics.

## 6. Generating Expressions

The expression emitter translates expression nodes into target expressions. It must ensure target precedence and associativity do not alter the grouping of the DSL.

Example AST:

```text
Add(
    Number(2),
    Multiply(Number(3), Number(4))
)
```

Target Java can be:

```java
2 + (3 * 4)
```

Other targets may require different parentheses or helper functions. The code generator should rely on AST/IR structure to emit necessary parentheses rather than ad-hoc string concatenation.

### 6.1. Precedence and Associativity

DSL example:

```text
a - (b - c)
```

If the backend drops parentheses and emits `a - b - c`, semantics change to `(a - b) - c`. Therefore, the emitter must know parent and child precedences, or always parenthesize safely.

A simple approach is parenthesizing every subexpression. This is usually correct though verbose. A cleaner approach uses a target precedence table and adds parentheses only when needed.

### 6.2. Literals

Literals must be escaped and represented accurately for the target type:

- Strings must escape quotes, backslashes, and control characters.
- Numbers must preserve precision and valid syntax.
- Dates/times must convert to the chosen target API.
- Enums must reference the right constant or constructor.
- Null/None must be represented according to the nullability model.

Never insert raw literal text into the target without passing through an appropriate encoder. For instance, a user string containing `"` or a newline can break generated source code if unescaped.

### 6.3. Property Access

A `MemberAccess(order, total)` node might become `order.getTotal()`, `order.total`, or `readField(order, TOTAL_ID)` depending on target and runtime. Mapping must rely on the resolved symbol, not just textual names.

### 6.4. Function Calls

A function-call node must translate the callee and arguments according to the resolved signature. If the DSL supports named arguments, default arguments, or overloading, the backend must lower them into positional calls or matching helpers while preserving semantics.

### 6.5. Overloaded or Special-Semantics Operators

A DSL `+` operator might mean adding `Money`, concatenating strings, or adding numbers. The backend should not always emit the `+` symbol; it must inspect resolved types to pick the right helper or method.

## 7. Generating Statements and Control Flow

The statement emitter translates declaration, assignment, conditional, loop, and block nodes into corresponding target structures.

### 7.1. Assignments

DSL:

```text
shipping.fee = 0
```

Target might be:

```java
shipping.setFee(Money.zero(shipping.currency()));
```

Mapping must consider whether the property has a setter, the value's type, and assignment semantics. If an assignment in the DSL emits an event or command rather than mutating directly, the backend must emit the corresponding API call.

### 7.2. Conditionals

DSL:

```text
if order.isPaid {
    createShipment(order)
} else {
    holdOrder(order)
}
```

Java target:

```java
if (order.isPaid()) {
    createShipment(order);
} else {
    holdOrder(order);
}
```

If the DSL uses three-valued logic, `if` cannot always map directly to Java's `if`. The compiler must call a helper or emit a branch handling `UNKNOWN` per semantics.

### 7.3. Loops

A DSL may have `for each item in items`. The target can use an enhanced `for`, an iterator, or a runtime helper. Preserve semantics for ordering, mutation, lazy collections, and error handling.

### 7.4. Return and Break

Control-exit constructs must map to the right scope. If the DSL permits `break` inside nested workflows or lambdas, the target must accurately identify the target loop or block.

### 7.5. Blocks and Scope

Blocks in a DSL can introduce local variable scopes. The backend must emit target blocks or equivalent environment management. If two DSL variables share a name across different scopes, the name mangler must produce non-conflicting target names.

## 8. Lowering DSL Concepts to Target Primitives

DSLs often provide high-level constructs so users can express domain intent. Targets may lack direct equivalents, in which case the compiler performs lowering.

For example, a `rule` can be lowered to an evaluation function:

```text
RuleDeclaration
├── condition
└── action
       |
       v
Generated function:
    evaluate(context)
        if condition(context):
            execute action(context)
```

### 8.1. Desugaring

Desugaring converts syntactic conveniences into core constructs before target generation. For example, `unless C { A }` can be lowered into `if not C { A }` if both constructs share equivalent semantics.

### 8.2. Lowering Business Constructs

An `entity` declaration can be lowered to a class, record, schema, or descriptor. A `workflow` can be lowered to a state machine. A `query` can be lowered to relational algebra and then to SQL.

### 8.3. Separating Semantics from Target Representation

If each backend decides the semantics of `Money`, `null`, or `and` independently, different backends can produce divergent results. Define semantics in the shared frontend/IR or runtime, and let backends merely express them using target mechanisms.

## 9. Generating SQL from a Query DSL

SQL generation is a clear example of a target that is not a general-purpose programming language. Suppose the DSL is:

```text
query activeCustomers {
    from Customer
    where status == ACTIVE and age >= 18
    select id, name
    orderBy name ascending
}
```

The compiler can generate SQL:

```sql
SELECT id, name
FROM Customer
WHERE status = ? AND age >= ?
ORDER BY name ASC
```

The values `ACTIVE` and `18` are passed as bind parameters rather than concatenated directly into the SQL string.

### 9.1. SQL Dialects

Database management systems differ in syntax, types, functions, pagination, JSON, and date/time handling. The backend must know the target dialect such as PostgreSQL, SQLite, or SQL Server.

### 9.2. Null Semantics

SQL uses three-valued logic in conditions involving `NULL`. If the DSL uses two-valued Boolean logic or different null rules, the backend must translate accordingly to preserve semantics or reject expressions that cannot be mapped safely.

### 9.3. Identifiers and Parameterization

Data values should be bind parameters. Table names, columns, and identifiers cannot be passed via bind parameters in the same way; they must come from validated symbols/schemas and be quoted according to the dialect.

Never insert raw identifiers or arbitrary user input into SQL. The code generator must use resolved metadata and safe quoting rules.

### 9.4. Expressions That Cannot Be Pushed to the Database

Not every DSL function has a SQL counterpart. The compiler can:

- Translate to SQL if semantics match.
- Use a registered user-defined function.
- Perform partial filtering at runtime after fetching data.
- Report a compile error if it cannot be represented accurately.

Do not silently replace an unsupported function with a roughly similar expression that alters semantics.

## 10. Safe Target Generation

Code generation is a critical security boundary. If the compiler concatenates raw input text directly into target code, users can perform code injection or break target syntax.

### 10.1. Escaping Literals

String literals must be encoded according to target rules. Escaping for Java strings differs from SQL strings, JSON, or JavaScript. Do not share a single generic escape function across all targets.

### 10.2. Never Concatenate Raw Code from Data

User-provided values must be represented as literals or parameters. Only validated nodes with clear semantics may be emitted as code structures.

### 10.3. Identifier Mangling

Names in a DSL might be reserved keywords in the target, contain disallowed characters, or collide with compiler-generated names. A name mangler must turn names into valid, unique target identifiers.

For example, a DSL has a variable `class`, but `class` is a Java keyword. The backend can emit `class_` or an internal name mapped via the symbol table. Preserve the mapping so diagnostics and debugging still show original source names.

### 10.4. Do Not Generate Code from Unchecked Expressions

The backend should accept only validated typed AST or IR. If it encounters an error node or unresolved symbol, it must fail with a clear internal diagnostic rather than emitting undefined target code.

### 10.5. SQL Injection and Command Injection

When targeting SQL, shell commands, or deployment templates, parameterization and allowlists are mandatory. Never assume simple string quoting is sufficient across all contexts.

## 11. Source Mapping and Debugging Generated Code

Target code often differs significantly from the original DSL. When runtime reports an error on a target line, users need to know which DSL construct caused it.

Source mapping links target code segments back to source spans of AST/IR nodes.

For example:

```text
DSL source:
shipping.dsl:12
    shipping.fee = 0

Generated Java:
ShippingRules.java:48
    context.shipping().setFee(Money.zero());
```

Mapping allows IDEs or the runtime to display the error at `shipping.dsl:12` instead of only showing line 48 of the Java file.

### 11.1. Source Metadata

Each IR node can store a source span and origin. When the emitter writes a target segment, it records the output range corresponding to the source range.

### 11.2. Standard-Format Source Maps

Some targets have established source map formats, such as JavaScript source maps. For other targets, the compiler can emit a sidecar mapping file or comment metadata.

### 11.3. Synthetic Nodes

The compiler may generate multiple target lines from one DSL node or emit target nodes with no direct source line. These segments should be marked synthetic or linked to the closest enclosing origin node so diagnostics remain meaningful.

### 11.4. Debug Symbols and Variable Names

For easier debugging, the compiler can preserve DSL variable names in metadata, emit debug symbols, or map DSL symbols to target variables. This is especially useful when names have been mangled.

## 12. Determinism and Reproducibility

The same DSL program, compiler version, and target profile should produce identical output content, or at least equivalent output under deterministic rules.

Factors that can make output unstable:

- Non-deterministic map or collection iteration order.
- Timestamps or local machine paths embedded into generated code.
- Random identifiers without a fixed seed.
- Module ordering depending on filesystem listing order.
- Changing target runtime or library versions.
- Locales affecting number, date, or name formatting.

To produce reproducible output, the compiler should use deterministic ordering, locale-independent formatting, explicit target profile versions, and avoid unnecessary metadata.

### 12.1. Stable Output and Caching

A hash of inputs along with dependencies and configuration can serve as a cache key. If the code generator is deterministic, the compiler can reuse output whenever no dependent input has changed.

### 12.2. Stable Temporary Names

The compiler may need to generate temporary variables such as `tmp1`, `tmp2`. Generate them using deterministic traversal or stable symbol IDs so unrelated edits do not rename the entire output.

## 13. Output File Format and Organization

The compiler must decide which files make up the output and how directories are structured.

For example:

```text
generated/
├── src/
│   └── main/
│       └── java/
│           └── generated/
│               ├── Order.java
│               └── ShippingRules.java
├── resources/
│   └── dsl-metadata.json
└── source-maps/
    └── ShippingRules.map
```

### 13.1. Single File vs. Multiple Files

You can generate one file per module, per entity, or group multiple rules into one class. The choice depends on program size, incremental build support, target conventions, and debugging needs.

### 13.2. Packages and Namespaces

DSL namespaces can map to target packages. Normalize package names, avoid collisions, and ensure file paths conform to target expectations.

### 13.3. Encoding and Newlines

Output needs deterministic encoding and newline conventions. UTF-8 is standard for modern source code. A formatter can normalize indentation and newlines for stable diffs.

### 13.4. Atomic Output

When emitting multiple files, avoid leaving the project in a half-old, half-new state if generation fails partway through. Write to a temporary directory and swap into output upon completion, or use a manifest to identify the set of files belonging to a build.

## 14. Generating Targets for Multiple Backends

A DSL may need to run across multiple platforms. For example, the same query DSL might generate SQL for PostgreSQL and in-memory filtering code for test environments.

An architecture might look like:

```text
                DSL Source
                    |
                    v
              Frontend + IR
                /   |   \\
               v    v    v
          Java BE  SQL BE  Bytecode BE
             |       |        |
             v       v        v
          JVM App  Database  Custom VM
```

### 14.1. Shared Semantics

All backends must adhere to the same semantics. For example, if the DSL defines short-circuiting `and`, both SQL and Java backends must behave equivalently within target capabilities.

### 14.2. Expressiveness of Targets

Not every target can express every DSL feature. The compiler needs a capability model or pre-check to know which nodes a backend supports.

For example, a SQL backend may not support arbitrary side-effecting function calls. Rather than generating wrong code, the compiler should report an unsupported feature or require a registered UDF.

### 14.3. Backend-Specific Lowering

Some transformations apply only to a particular target. Keep a shared high-level IR, then run backend-specific lowering passes. However, do not let backends redefine DSL semantics independently.

## 15. Target Generation for Workflows and State Machines

For a workflow DSL, the target may be a state machine definition or configuration for an orchestration engine.

DSL example:

```text
workflow fulfillOrder {
    step validateOrder
    step chargePayment
    step prepareShipment
    step dispatchShipment
}
```

The compiler can generate a graph:

```text
START
  |
  v
validateOrder
  |
  v
chargePayment
  |
  v
prepareShipment
  |
  v
dispatchShipment
  |
  v
END
```

The backend must map retries, timeouts, transitions, compensation, and persistence to the workflow engine's capabilities. If the DSL specifies transaction semantics not directly supported by the target, the compiler needs a runtime adapter or must report the limitation.

## 16. Target Generation and Optimization

The code generator typically receives optimized IR, though some optimizations occur inside the backend because they depend on target characteristics.

Techniques you may encounter:

- Constant folding: precomputing constant expressions.
- Dead code elimination: removing unreachable branches.
- Common subexpression elimination: reusing repeated calculations safely.
- Inlining: replacing calls with function bodies when appropriate.
- Query optimization: choosing representations or operation ordering suited to the backend.
- Register allocation or instruction selection when emitting bytecode/machine code.

### 16.1. Preserving Semantics

Every optimization must preserve observable behavior under DSL semantics. Never reorder side-effecting expressions or remove checks that could throw errors merely because an expression looks redundant.

### 16.2. Target-Specific Optimization

A SQL backend can push filters to the database; a JVM backend can leverage direct method calls or primitives; a bytecode backend can choose specialized instructions. These optimizations should be tested separately for each target.

## 17. Error Management During Target Generation

Code generation can fail if IR is invalid, the target does not support a construct, or backend configuration lacks required details.

Common error types:

- AST/IR node not lowered to a form supported by the backend.
- Unresolved symbol or undetermined type.
- Missing mapping for a domain type.
- Target version does not support a required feature.
- DSL function lacks an implementation or runtime binding.
- Conflicting or invalid target names.
- Expression cannot be translated to the target while preserving semantics.
- Invalid output path or write permissions.

### 17.1. Distinguishing Compiler Bugs from User Errors

If a user writes a construct unsupported by the backend, that is a target-capability diagnostic. If the compiler encounters an internal node that should be impossible after semantic analysis, that indicates an internal compiler bug.

Messages should distinguish the two cases so users know whether to revise the DSL, change the target profile, or report a compiler bug.

### 17.2. Do Not Leave Partial Output Looking Like a Successful Build

If the backend fails midway through emitting multiple files, mark the output incomplete or keep it in a temporary directory. Build tools must not silently reuse a mix of old and new files without warning.

## 18. Testing a Code Generator

Testing target generation is more than string comparison. Verify that generated code is syntactically valid for the target and preserves DSL semantics.

Useful test layers:

1. **Golden tests:** for a DSL input, compare target output against a saved reference file.
2. **Compile tests:** compile generated code with the real target compiler.
3. **Execution tests:** execute the output and compare results against expected semantics.
4. **Differential tests:** compare the DSL interpreter against target code generated from the same program.
5. **Source map tests:** errors in the target must map back to the DSL source.
6. **Security tests:** malicious strings, identifiers, and data must not break target structure.
7. **Determinism tests:** identical inputs and configuration must yield stable output.
8. **Backend conformance tests:** multiple backends must behave equivalently across shared features.

### 18.1. Golden Tests

Golden tests are useful for catching unintended formatting or mapping changes. However, an output change does not always mean a semantic change; combine with compile and execution tests to assess meaning.

### 18.2. Differential Testing

If a reference interpreter exists, run the same inputs through both the interpreter and the generated target. Results must match under the DSL's observation model. This is especially valuable when many rules govern types, `null`, arithmetic, or evaluation order.

## 19. End-to-End Example: Generating Java from a DSL Rule

Source DSL:

```text
module shipping

rule freeShipping {
    when order.total >= Money(1_000_000, VND)
         and order.status == PAID
    then order.shippingFee = Money.zero(VND)
}
```

Suppose semantic analysis has confirmed:

- `order` has type `Order`.
- `total` and `shippingFee` have type `Money`.
- `status` has type `OrderStatus`.
- `VND` is a valid currency.
- The condition has type `Boolean`.
- The rule is permitted to update `shippingFee`.

Illustrative Java target:

```java
package generated.shipping;

public final class ShippingRules {
    private ShippingRules() {}

    public static void applyFreeShipping(Order order) {
        boolean eligible =
            order.total().compareTo(Money.of(1_000_000, Currency.VND)) >= 0
            && order.status() == OrderStatus.PAID;

        if (eligible) {
            order.setShippingFee(Money.zero(Currency.VND));
        }
    }
}
```

This is illustrative; actual APIs depend on the target runtime. A code generator needs to establish:

1. Package mapped from module `shipping`.
2. Rule name converted into a valid method name.
3. `Money` mapped to a runtime class.
4. Money comparison using `compareTo` rather than comparing objects with `>=`.
5. `and` mapped to `&&` if two-valued semantics match.
6. `PAID` mapped to an enum constant.
7. Assignment translated into a setter or appropriate update API.
8. Source map linking the method and generated lines to DSL locations.

If the DSL uses three-valued logic, the conditional expression cannot map directly to `boolean`; the backend needs a helper or a branch handling `UNKNOWN`.

## 20. Design Principles for a Target Generator

When building a backend for a DSL, apply these principles:

1. **Generate from validated AST/IR.** Do not use raw text as the sole source for code generation.
2. **Define a target profile.** Document target version, runtime, types, and limits.
3. **Decouple frontend and backend.** Keep DSL semantics in one place; isolate target differences in the backend.
4. **Map types intentionally.** Preserve precision, nullability, units, and domain types.
5. **Preserve precedence and evaluation order.** Emit parentheses, branches, and calls accurately per semantics.
6. **Use target-appropriate encoders.** Escape strings, identifiers, and parameters by context.
7. **Never emit unsupported constructs.** Report a diagnostic when the target cannot represent the semantics.
8. **Preserve source mappings.** Enable tracing target errors back to the DSL.
9. **Produce deterministic output.** Maintain stable ordering and generated names to support caching and review.
10. **Manage runtime compatibility.** Compiler and runtime library need a versioning contract.
11. **Control multi-file output.** Prevent failed builds from leaving half-old, half-new code.
12. **Test behavior.** Compile and run the output, not just string-check generated text.

## 21. Conclusion

Target generation is the process of transforming a DSL's AST or IR into source code, bytecode, SQL, configuration, or another output format that a target system can handle. It bridges a domain-close source language and a concrete execution environment.

A reliable target generator must map types, expressions, statements, and control flow according to semantics; handle `null`, arithmetic, and domain types intentionally; use safe encoding; preserve source mappings; and produce deterministic output. When supporting multiple targets, a shared IR and runtime support library reduce duplication and keep behavior consistent.

Good design starts by specifying the target's contract, then building lowering and backends with clear responsibilities. Generated code has value only when it is not merely syntactically valid for the target, but faithfully executes the meaning expressed by the DSL author.
