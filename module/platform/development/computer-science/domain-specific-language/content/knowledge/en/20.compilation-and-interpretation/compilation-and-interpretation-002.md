# DSL Compilation

A Domain-Specific Language (DSL) is designed to express a specific class of problems using syntax and concepts close to that domain. Users can write business rules, data queries, infrastructure configurations, workflows, or computational models in a DSL instead of programming directly in a general-purpose language.

For a DSL program to run, the system must transform the source text into a representation that a machine can analyze, validate, and execute. This transformation process is called **compilation**. Depending on the design, a compiler can produce machine code, bytecode, source code in another language, configuration for an engine, or an intermediate representation for a runtime to process.

DSL compilation typically consists of multiple stages: lexical analysis, parsing, building an abstract model, name resolution, type and semantic checking, generating an intermediate representation, optimization, and output generation. Some DSLs do not produce standalone code and are instead interpreted directly from an AST or IR. Whichever approach is chosen, the system still needs a clear pipeline to ensure the program is understood consistently.

## 1. What Is DSL Compilation?

### 1.1. From Source Text to an Executable Program

Users write DSL programs as text:

~~~text
rule MemberDiscount {
    when customer.tier is GOLD
         and order.total >= 2000000 VND
    then applyDiscount(order, 0.10)
}
~~~

This text contains keywords, names, literals, expressions, and domain constructs. A machine cannot directly execute character strings the way humans read them. The compiler must identify the components, verify relationships among them, and translate them into an executable form.

A simple pipeline:

~~~mermaid
flowchart LR
    A["DSL source"] --> B["Front end"]
    B --> C["Intermediate representation"]
    C --> D["Optimization"]
    D --> E["Code generation"]
    E --> F["Runtime"]
~~~

Where:

- **Source:** DSL text written by the user.
- **Front end:** analyzes tokens, syntax, names, types, and semantic rules.
- **Intermediate representation (IR):** a normalized intermediate model.
- **Optimization:** improves the representation or execution plan where possible.
- **Code generation:** generates code or output for the target environment.
- **Runtime:** provides the environment, data, and services needed to execute the program.

Not every DSL needs all of these steps. A configuration DSL might only parse into objects and serialize to JSON. A query DSL might generate SQL. A computation DSL might emit bytecode or machine code.

### 1.2. A Compiler Is More Than a Syntax Converter

A syntax converter can transform a construct from one form to another without fully understanding its meaning. A compiler typically does much more:

- Determines which declaration a name refers to.
- Checks whether expressions have valid types.
- Validates whether domain rules hold.
- Detects constructs that cannot be executed.
- Normalizes the program into a unified model.
- Chooses an implementation strategy suited to the target environment.

For example, a compiler can recognize a DSL query, validate data fields against a schema, and then generate parameterized SQL. Schema validation and query parameterization are part of compilation, not merely keyword substitution.

### 1.3. Types of DSL Compiler Outputs

| Output | Description | Use Case |
|---|---|---|
| Machine code | Instructions executed directly on hardware architecture | High-performance DSLs or embedded systems |
| Bytecode | Intermediate code run on a virtual machine | DSLs with a dedicated runtime or existing VM |
| Other source code | Translates DSL into Java, JavaScript, C, SQL, or a target language | Leveraging existing compilers and libraries |
| Checked IR or AST | Model interpreted by a runtime or engine | Rule engines, workflow engines |
| Structured configuration | JSON, YAML, XML, or target configuration formats | Declarative DSLs and infrastructure tools |
| Execution plan | Description of steps to execute | Query planners, data pipelines |

The output should match the DSL's goals. Generating machine code does not automatically make a DSL better if users only need to declare rules and an engine can execute IR safely.

## 2. Compiler Architecture for a DSL

### 2.1. Front End

The front end receives source text and determines the structural meaning of the program. Common components include:

1. Lexer: converts characters into tokens.
2. Parser: constructs the syntactic structure.
3. AST builder: builds the abstract syntax tree.
4. Name resolver: binds names to declarations.
5. Type checker: infers and checks types.
6. Semantic analyzer: checks semantic constraints of the DSL.

Some compilers combine these steps into a single parser or semantic pass. Nevertheless, separating responsibilities keeps the codebase maintainable and diagnostics accurate.

### 2.2. Middle End

The middle end operates on IR rather than source text. It can:

- Normalize expressions.
- Lower high-level constructs into primitive operations.
- Optimize constant expressions.
- Eliminate unnecessary computations.
- Organize queries or workflows into execution plans.
- Verify IR invariants.

Decoupling the middle end from syntax allows multiple DSL variants or multiple front ends to share a common backend.

### 2.3. Back End

The backend translates IR into a concrete output:

- Code for a virtual machine.
- Java or JavaScript source code.
- SQL for a database.
- Bytecode for a custom engine.
- Configuration or deployment models.

The backend must understand the contracts of both the IR and the target environment. If the backend generates SQL, it must properly handle data types, parameters, and rules of the target database management system.

### 2.4. Runtime

The runtime provides the services that the DSL program needs during execution:

- Data and context access.
- Domain function calls.
- Workflow state management.
- Permission checks.
- Error and timeout handling.
- Logging, tracing, and metrics.
- Resource management and execution limits.

The compiler and runtime can be released together or independently. If independent, there must be a compatibility contract between the version of IR, bytecode, or metadata produced by the compiler and read by the runtime.

## 3. Lexical Analysis

### 3.1. What Is a Token?

The lexer reads source text and groups characters into tokens. A token can be:

- Keywords such as `rule`, `when`, `then`.
- Identifiers such as `customer` or `applyDiscount`.
- Numeric, string, date, and Boolean literals.
- Operators such as `+`, `>=`, `and`.
- Delimiters such as parentheses, commas, and dots.
- Comments or whitespace, depending on how the lexer handles them.

Example source:

~~~text
let total = order.amount + 10
~~~

A conceptual token stream:

~~~text
LET
IDENTIFIER("total")
EQUALS
IDENTIFIER("order")
DOT
IDENTIFIER("amount")
PLUS
NUMBER(10)
~~~

Tokens typically store their kind, value, and source location. This location helps the compiler point precisely to the offending segment.

### 3.2. Tokens Are Not Syntax

A lexer can identify `order` as an identifier and `+` as an operator. It does not yet need to know whether that addition is valid between the two types.

Lexical analysis focuses on recognizing symbol units. Combining tokens into expressions is the parser's responsibility.

### 3.3. Handling Literals

The lexer or an associated component can read:

~~~text
name = "Weekend offer"
rate = 0.10
active = true
date = 2026-11-15
~~~

The DSL must define number formats, decimal separators, thousands separators, string escapes, timezones, and how units are represented.

If the same numeric text could be interpreted differently depending on locale, the compiler must enforce an explicit locale policy or use locale-independent syntax to prevent programs from changing meaning across environments.

### 3.4. Lexer Diagnostics

The lexer can detect:

- Unterminated strings.
- Unsupported characters.
- Malformed numeric literals.
- Invalid escape sequences.
- Identifiers violating character rules.

Messages should attach to the exact source region. If recovery is possible, the lexer can emit an error token so the parser can continue and find additional independent issues.

## 4. Parsing

### 4.1. Grammar Describes Valid Structure

The parser uses a grammar to specify how tokens combine into statements and expressions. A simplified grammar might describe a variable declaration:

~~~text
variableDeclaration =
    "let", identifier, [":", typeName], "=", expression ;
~~~

The grammar specifies the placement of the `let` keyword, variable name, optional type, and initializer expression.

### 4.2. The Parser Builds a Syntax Tree

For:

~~~text
let total = order.amount + 10
~~~

the AST might look like:

~~~text
VariableDeclaration
  name: total
  initializer:
    BinaryExpression
      operator: +
      left:
        MemberAccess
          object: order
          member: amount
      right:
        NumberLiteral: 10
~~~

The AST omits many details unnecessary for semantic processing such as whitespace and comments, though it typically retains source spans for diagnostics and developer tooling.

### 4.3. AST and Parse Tree

A parse tree reflects the grammar rules that were applied and may contain many intermediate nodes. An AST keeps only the structure meaningful to subsequent stages.

For example, parentheses used to group expressions might not need to be retained as separate nodes if the AST already encodes associativity and precedence. However, the source positions of parentheses can still be preserved if a formatter or diagnostics require them.

### 4.4. Syntax Errors

An expression:

~~~text
when order.total > 1000000
then applyDiscount(order, 0.10
~~~

is missing a closing parenthesis. The parser needs to indicate where the closing parenthesis was expected and may synchronize at the start of the next statement.

### 4.5. Parsers and Error Recovery

A compiler used inside an IDE often needs to continue parsing when the source is incomplete. It can:

- Insert synthetic tokens to continue.
- Skip unexpected tokens.
- Synchronize at delimiters or the start of the next declaration.
- Produce error nodes in the AST.

Recovery must be done carefully so that one syntax error does not cascade into many spurious errors on subsequent lines.

## 5. Building the AST and Source Model

### 5.1. The AST Represents Meaningful Structure

The AST is the foundation for name resolution, type checking, optimization, and code generation. A node typically has:

- Node kind.
- Child nodes or attributes.
- Data type if already inferred.
- Reference to a symbol if already resolved.
- Source span.
- Metadata for the compiler or runtime.

### 5.2. Typed AST

After semantic analysis, nodes can carry result types:

~~~text
BinaryExpression
  operator: +
  left: Expression<Money>
  right: Expression<Money>
  resultType: Money
~~~

If the two operands are incompatible, the compiler should not treat the node as a valid expression. An `ErrorType` can be attached to allow checking other parts to continue.

### 5.3. The AST Is Not Necessarily a Storage Format

The internal AST can change across compiler versions. If programs need long-term storage or exchange between services, consider a separate stable document schema.

Stored documents can be parsed and converted into the current AST when read. This decouples the storage format lifecycle from the compiler's internal structures.

### 5.4. Preserving Links to Source

Source spans help:

- Underline errors in the editor.
- Show the source of an IR node.
- Build source maps for generated code.
- Support debugging.
- Navigate from execution results back to DSL lines.

If the compiler discards all position information too early, diagnosing errors after optimization or when runtime fails becomes much harder.

## 6. Name Resolution and Symbol Construction

### 6.1. What Is a Symbol?

A symbol represents a declaration that can be referenced. It can describe a variable, function, type, property, module, or rule.

A symbol typically stores its name, declaration kind, type, scope, access permissions, and declaration location.

### 6.2. Scope

Scope defines where a declaration is visible. A DSL can have:

- Global scope.
- Module scope.
- Rule or function scope.
- Block scope.
- Lambda expression scope.
- Scope dedicated to a type or namespace.

The resolver looks up names according to defined scoping and import rules.

### 6.3. Resolving References

For:

~~~text
customer.address.city
~~~

the resolver can:

1. Find the symbol `customer` in the current scope.
2. Determine the type of `customer`.
3. Look up the `address` property on that type.
4. Determine the type of `address`.
5. Look up the `city` property on the `address` type.

If one step fails, the diagnostic should attach to that specific component and avoid cascading errors for dependent parts.

### 6.4. Functions and Overloads

A function name can map to multiple signatures. The compiler must analyze argument types, parameter counts, and conversion rules to select an overload.

If no signature matches, the compiler reports an error. If multiple signatures match equally without a deterministic precedence rule, the call is ambiguous.

### 6.5. Imports and Modules

Imports bring symbols from another module into the current scope. The compiler must determine:

- Does the module exist?
- Is the symbol exported?
- Are there conflicting aliases?
- Are there cyclic dependencies between modules?
- Are module versions compatible?

For plugin-based DSLs, module loading may depend on configuration or a registry. The compiler should control module sources and not arbitrarily execute plugins merely to resolve names.

## 7. Type Checking

### 7.1. Expression Types

The type checker determines the types of literals, variables, property accesses, function calls, and composite expressions.

For example:

~~~text
order.total + shippingFee
~~~

If both have type `Money` and the same currency unit, the result can be `Money`. If one side is `Customer`, addition is invalid.

### 7.2. Assignment Checking

~~~text
let total: Money = order.total
~~~

The actual type of the right-hand expression must be assignable to the declared type. The type system may support subtypes or safe conversions, but these rules must be explicitly defined.

### 7.3. Type Inference

A DSL may allow inferring types from initializer expressions:

~~~text
let retryCount = 3
let customerName = customer.name
~~~

The compiler infers `retryCount` as `Integer` and `customerName` as `String` if the domain schema provides those types.

When information is insufficient, the compiler can require an explicit type annotation.

### 7.4. Generics

Types such as `List<T>`, `Optional<T>`, or `Result<T, E>` preserve type relationships in generic structures. The type checker must solve type parameters and verify bounds if the DSL supports generics.

### 7.5. Nullable Types

If an expression may have no value, the type checker needs to require users to handle the absent case or use a safe access operator according to the DSL's rules.

### 7.6. Units and Domain Types

Two values sharing the same numeric type are not necessarily combinable. `Money`, `Distance`, `Duration`, and `Percentage` may need distinct types or unit metadata so the compiler catches inappropriate operations.

### 7.7. Function Signature Checking

The compiler checks argument count, types, required parameters, optional parameters, and return types. If the DSL supports generic functions, it must also infer and solve type constraints.

## 8. Domain Semantic Checking

### 8.1. Semantics Beyond the Type System

An expression can be well-typed yet violate business rules. For example, `discountRate` is a `Decimal`, but its value must lie between `0` and `1`.

The compiler can check constant values at compile time and generate runtime validation for dynamic values.

### 8.2. Invariants

A model might require:

~~~text
type DateRange {
    start: Date
    end: Date
    invariant end >= start
}
~~~

Invariants can be checked when creating an object, before saving, or before executing an action.

### 8.3. States and Transitions

A workflow DSL can model states and transitions. The compiler can check that target states exist, transitions are valid, and certain states are not unreachable.

### 8.4. Permissions and Execution Conditions

A rule requiring the `MANAGER` role may need an authentication context at runtime. The compiler can verify that the role name is defined, but the runtime must verify that the user actually holds that role.

### 8.5. Data-Dependent Constraints

If a rule depends on balances, inventory, or state from external services, the compiler cannot always prove the condition statically. The runtime needs to validate at execution time and handle changing state.

## 9. Intermediate Representation (IR)

### 9.1. Why Do We Need an IR?

An IR is a program representation sitting between the DSL source and the final output. It helps decouple the front end from the backend.

If multiple DSL syntaxes express the same meaning, each syntax can be lowered to a common IR. Multiple backends can also consume the same IR to generate code for different environments.

### 9.2. Example of Lowering an AST to IR

Source AST:

~~~text
order.total > 1000000 and customer.tier == GOLD
~~~

Conceptual IR:

~~~text
AND
  GREATER_THAN
    LOAD_FIELD order.total
    CONSTANT Money(1000000, VND)
  EQUALS
    LOAD_FIELD customer.tier
    CONSTANT CustomerTier.GOLD
~~~

An IR can use operations that are less syntax-dependent and explicitly represent types, units, references, and evaluation order.

### 9.3. High-Level and Low-Level IR

High-level IR preserves domain-close concepts such as `ApplyDiscount`, `ValidateCustomer`, or `QueryOrders`.

Low-level IR uses general operations such as `LOAD_FIELD`, `COMPARE`, `CALL`, and `BRANCH`.

A compiler can use multiple IR tiers:

~~~text
DSL AST
  -> Domain IR
  -> Generic IR
  -> Target IR
  -> Bytecode or source code
~~~

### 9.4. IR Needs a Clear Contract

An IR should define:

- Node kinds and operands.
- Data types of each operation.
- Evaluation rules and execution order.
- Error rules and absent-value handling.
- How constants and metadata are represented.
- Versioning and compatibility if persisted.

If an IR lacks a stable contract, the backend and runtime may interpret the same program differently.

### 9.5. IR and Source Mapping

An IR node should retain its origin from the AST or DSL whenever possible. When the runtime reports an error at an IR instruction, the system can trace back to the corresponding DSL line to display to the user.

## 10. Optimizing DSL Programs

### 10.1. Optimization Goals

Optimization aims to improve one or more properties:

- Execution time.
- Memory usage.
- Number of data accesses.
- Code or plan size.
- Number of service calls.
- Backend utilization.

Optimizations must preserve the observable semantics of the program under the DSL contract.

### 10.2. Constant Folding

Expressions consisting only of constants can be precomputed:

~~~text
let maxAttempts = 2 + 3 * 4
~~~

The compiler can replace this with `14` once operator precedence and numeric types are established.

### 10.3. Constant Propagation

If the compiler knows a value does not change:

~~~text
let threshold = 100
if order.count > threshold {
    ...
}
~~~

It can replace references to `threshold` with the constant `100` in the IR provided the substitution does not alter behavior.

### 10.4. Unreachable Code Elimination

If a condition is proven to be always false:

~~~text
if false {
    applyDiscount(order, 0.10)
}
~~~

the compiler can eliminate the unexecutable branch. However, if the condition expression has side effects, semantics must be considered before removing it.

### 10.5. Common Subexpression Elimination

If the same pure expression is computed multiple times:

~~~text
let a = order.total * rate
let b = order.total * rate + shippingFee
~~~

the compiler can reuse the result of `order.total * rate` if the input values do not change and the expression has no side effects.

### 10.6. Query Optimization

For query DSLs, the compiler can:

- Push filters closer to the data source.
- Select only required fields.
- Combine predicates.
- Choose join order.
- Use appropriate indexes.
- Avoid reading redundant data.

Some optimizations depend on the database and data statistics, so they may occur at runtime or in the query planner.

### 10.7. Side Effects and Evaluation Order

Calls with side effects must not be reordered or removed if doing so alters behavior.

For example, two functions that both write logs or update state cannot be arbitrarily reordered. The compiler needs to know which expressions are pure, which have side effects, or which carry specific effect contracts.

### 10.8. Optimization Does Not Fix Invalid Programs

The compiler should only optimize programs that already satisfy required semantic conditions. Optimization must not mask type errors, domain errors, or access errors.

## 11. Code Generation

### 11.1. Goals of Code Generation

Code generation translates IR into an output format understood by the target environment. The backend must map IR operations to target capabilities.

For example, an IR with a comparison operation can be generated as:

- Bytecode instructions.
- Java statements.
- SQL expressions.
- Engine API calls.
- Declarative configurations.

### 11.2. Generating Another Source Language

A DSL can be compiled to Java:

~~~text
DSL:
let eligible = order.total >= 1000000 VND
~~~

Illustrative Java code:

~~~java
boolean eligible =
    order.getTotal().compareTo(Money.of(1_000_000, "VND")) >= 0;
~~~

The backend must produce syntactically valid, well-typed code that preserves currency comparison semantics. It should not simply swap operator names or concatenate strings without considering target rules.

### 11.3. Generating SQL

A query DSL:

~~~text
select customer.name
from Customer
where customer.tier == GOLD
~~~

can be translated into parameterized SQL:

~~~sql
SELECT customer_name
FROM customers
WHERE tier = ?
~~~

The value `GOLD` is passed as a parameter instead of being concatenated directly into the SQL string. The backend must map table names, columns, types, and functions according to the target database.

### 11.4. Generating Bytecode

Bytecode is an intermediate instruction set executed by a virtual machine. The compiler can emit custom bytecode for a DSL to control the environment, limits, and data types.

A bytecode instruction typically has an opcode and operands. Conceptual example:

~~~text
LOAD_FIELD 0
PUSH_CONST 1000000
GREATER_OR_EQUAL
JUMP_IF_FALSE 12
CALL_ACTION 3
~~~

This is purely illustrative. Production bytecode must define a stack or register model, operand types, bounds checks, and format versioning.

### 11.5. Generating Machine Code

If a DSL requires very high performance or targets specific hardware, the backend can emit machine code or use an underlying compiler framework. This requires managing ABIs, architecture, memory, calling conventions, and many platform details.

Machine code should not be chosen simply because it is the lowest-level form of compilation. Weigh practical benefits against development and maintenance costs.

### 11.6. Checking Target Capabilities

An IR may contain features that the target does not support. The backend must detect this and clearly report:

- Which feature is unsupported.
- What the current target is.
- Whether a fallback or lowering alternative exists.
- Whether another backend can satisfy it.

Unsupported operations must not be silently ignored, as that can cause the program to run incorrectly.

## 12. Compiling a DSL to Java: Step-by-Step Example

### 12.1. DSL Source

~~~text
rule FreeShipping {
    when order.total >= 500000 VND
    then setShippingFee(order, Money.zero("VND"))
}
~~~

### 12.2. Tokens

The lexer can produce the following tokens:

~~~text
RULE
IDENTIFIER("FreeShipping")
LBRACE
WHEN
IDENTIFIER("order")
DOT
IDENTIFIER("total")
GREATER_EQUAL
MONEY_LITERAL(500000, "VND")
THEN
IDENTIFIER("setShippingFee")
LPAREN
IDENTIFIER("order")
COMMA
IDENTIFIER("Money")
DOT
IDENTIFIER("zero")
LPAREN
STRING("VND")
RPAREN
RPAREN
RBRACE
~~~

### 12.3. AST

~~~text
RuleDeclaration
  name: FreeShipping
  condition:
    GreaterOrEqual
      MemberAccess(order, total)
      MoneyLiteral(500000, VND)
  action:
    Call(setShippingFee)
      Argument(order)
      Argument(Call(Money.zero, "VND"))
~~~

### 12.4. Resolution and Type Checking

The compiler determines:

- `FreeShipping` is a unique rule name in the module.
- `order` is an input of type `Order`.
- `total` is a `Money` property.
- The literal has type `Money` and currency `VND`.
- Both sides of the comparison are compatible.
- `setShippingFee` is a function callable with `Order` and `Money`.
- `Money.zero` accepts a valid currency code.

If `total` has a currency other than `VND` without a conversion, the compiler must report a unit error.

### 12.5. IR

~~~text
RULE FreeShipping
  CONDITION:
    GE
      LOAD_FIELD order.total
      CONST_MONEY 500000 VND
  ACTION:
    CALL setShippingFee
      LOAD order
      CALL Money.zero
        CONST_STRING "VND"
~~~

### 12.6. Illustrative Java Code

~~~java
if (order.getTotal().compareTo(
        Money.of(500_000, Currency.getInstance("VND"))) >= 0) {
    setShippingFee(order, Money.zero(Currency.getInstance("VND")));
}
~~~

The generated code merely illustrates how a rule is lowered. A real backend must generate safe variable names, manage imports, handle exceptions, preserve source locations, and avoid emitting code vulnerable to syntax injection from user names or literals.

## 13. Compilation, Interpretation, and Hybrid Models

### 13.1. Direct AST Interpretation

An interpreter can traverse the AST and execute each node:

~~~text
evaluate(BinaryExpression):
    left = evaluate(node.left)
    right = evaluate(node.right)
    return apply(node.operator, left, right)
~~~

Its advantage is ease of implementation and suitability for small DSLs or environments needing rapid iteration. Its disadvantage is that the runtime may repeatedly process high-level structures and struggle to optimize the program globally.

### 13.2. Compile to IR, Then Interpret

A common model is parsing and checking the DSL once, generating IR, and having an interpreter run the IR:

~~~text
Source -> AST -> Semantic checks -> IR -> IR Interpreter
~~~

This decouples syntax from the runtime and allows optimizing the IR before running. The interpreter does not need to understand every detail of the source syntax.

### 13.3. Ahead-of-Time Compilation (AOT)

Ahead-of-time compilation generates output before the program runs. For example, the DSL is compiled into bytecode or source code during the build phase.

Advantages:

- Detects many errors before deployment.
- Reduces parsing work at runtime.
- Can optimize across the whole program.
- Easy to inspect artifacts before release.

Disadvantages:

- Requires a separate build or compile step.
- May require rebuilding when schemas or modules change.
- Artifacts must be compatible with the target runtime.

### 13.4. Just-in-Time Compilation (JIT)

Just-in-time compilation compiles parts of a program when the runtime needs them. It can start with an interpreter and then compile frequently executed segments.

JIT can improve performance for long-running programs, though it must manage code caches, compilation time, memory safety, and behavior when the environment changes.

### 13.5. Hybrid Model

A system can:

1. Parse and check the DSL upon loading.
2. Produce normalized IR.
3. Interpret infrequently used nodes.
4. Compile hot branches or expressions.
5. Cache artifacts for subsequent runs.

A hybrid model balances startup time, performance, and flexibility.

## 14. Error Management During Compilation

### 14.1. Diagnostics by Stage

Each pass can emit its own errors:

| Stage | Typical Errors |
|---|---|
| Lexer | Invalid tokens or literals |
| Parser | Missing syntactic elements |
| Name resolution | Undeclared or ambiguous names |
| Type checking | Incompatible types |
| Semantic validation | Domain constraint violations |
| Optimization | IR invariants violated or invalid transformations |
| Code generation | Target does not support a feature |
| Runtime | Data, service, or environment errors |

### 14.2. Structured Diagnostics

A diagnostic should contain:

- A stable error code.
- Severity.
- User-facing message.
- Source location.
- Related locations.
- Expected and actual types or constraints.
- Suggested fixes when justified.

For example:

~~~text
Diagnostic {
    code: "TYPE_MISMATCH"
    severity: Error
    message: "Cannot add Money and String"
    primarySpan: source:8:20-8:21
    expectedType: Money
    actualType: String
}
~~~

### 14.3. Avoiding Cascading Errors

If a name fails to resolve, checks depending on that name's type should use `ErrorType` or `ErrorSymbol` to avoid reporting many false-positive errors.

The compiler should still continue checking independent expressions so users receive as much useful feedback as possible in one pass.

### 14.4. Do Not Emit Artifacts When Critical Errors Remain

If a program has errors that alter meaning or prevent safe execution, the compiler should generally stop before code generation or mark the artifact as unrunnable.

Some tools can emit partial output for IDE support, but such output must be marked incomplete and must not be fed into the runtime as a valid artifact.

## 15. Source Maps and Debugging Generated Code

### 15.1. The Problem with Generated Code

When a DSL is compiled to Java or SQL, runtime errors may point to lines in the generated code. DSL users usually do not work directly with those files.

The compiler needs a way to link target instructions back to source locations.

### 15.2. Source Maps

A source map maps locations in the output back to locations in the DSL source. It can record:

- Original DSL file.
- Line and column of the source node.
- Corresponding generated code region.
- Relationships between one source node and multiple target segments.

### 15.3. Many-to-One and One-to-Many Mappings

A single DSL expression can generate multiple Java statements. Conversely, multiple DSL expressions can be optimized into a single IR operation or a single SQL statement.

Source maps must support these relationships rather than assuming every source line maps one-to-one to a target line.

### 15.4. Runtime Diagnostics Pointing Back to DSL Source

If a generated instruction fails, the runtime can use the source map to report:

~~~text
Cannot apply promotion to the order.
DSL source: discounts.dsl, line 18, column 9.
Cause: order status has changed.
~~~

This helps operators locate the exact rule without reading generated code.

### 15.5. Debug Symbols and Metadata

The compiler can store symbol names, types, source variables, and scope info to aid debugging. Metadata must be version-managed and should not expose sensitive data beyond permitted boundaries.

## 16. Incremental Compilation and Caching

### 16.1. Why Is Incremental Compilation Needed?

In large DSL projects, a small change should not force the compiler to re-analyze and regenerate code for every module if the rest are unaffected.

Incremental compilation processes only changed components and those that depend on them.

### 16.2. Dependency Graph

The compiler can build a graph:

~~~text
discounts.dsl -> customer-schema
discounts.dsl -> pricing-functions
shipping.dsl  -> order-schema
shipping.dsl  -> shipping-functions
~~~

If `pricing-functions` changes, the compiler can mark `discounts.dsl` for rechecking. `shipping.dsl` may remain unaffected if it does not depend on that module.

### 16.3. Caching Results

Caches can store:

- Tokens or parse results.
- ASTs.
- Symbol tables or module metadata.
- Type checking results.
- IR.
- Generated artifacts.

Each cache entry must be keyed on source content and any inputs affecting the output such as compiler version, schema, modules, and target configuration.

### 16.4. Cache Invalidation

It is not only source files that invalidate old results. Changes to schemas, libraries, compiler version, locale, feature flags, or target configuration may also require recompilation.

If a cache key omits an input, the system may reuse a stale artifact for a new program and cause hard-to-reproduce bugs.

### 16.5. Deterministic Builds

Given the same source, dependencies, and configuration, the compiler should produce identical results if determinism is required by the contract.

Filesystem traversal order, current time, or undeclared environment data must not implicitly affect generated code.

## 17. Compiling Modules and Dependencies

### 17.1. Independent Modules

A DSL can split programs into modules for reuse and permission management:

~~~text
module pricing
module customer
module shipping
~~~

The compiler must determine analysis order and which declarations are exported.

### 17.2. Dependency Graphs and Cycles

If module A imports B and B imports A, the compiler must specify whether cyclic dependencies are allowed.

Some systems support cycles by separating declaration collection from body checking. Other systems require the module graph to be acyclic.

### 17.3. Dependency Versioning

A module can be compiled against specific library or schema versions. The artifact must record dependencies so the runtime knows which components are required.

### 17.4. Untrusted Dependencies

If the DSL loads external plugins or modules, the compiler must verify source, signatures, permissions, and versions. Dependency resolution should not automatically execute untrusted code.

### 17.5. Reusing Artifacts

Compiled modules can be stored as artifacts. Artifacts need metadata about IR version, compiler, target, and dependencies. When these conditions are incompatible, recompile or reject loading.

## 18. Safety in Compiling and Executing DSLs

### 18.1. Do Not Trust Source Text

DSLs may be entered by users through UIs, uploaded files, or external systems. The compiler must validate inputs instead of assuming every program is trustworthy.

### 18.2. Resource Limits

A program might construct an overly deep AST, overly long literals, recursive expressions, or trigger expensive optimization passes. The compiler should enforce limits on:

- Source size.
- Nesting depth.
- Node count.
- Compilation time.
- Memory.
- Optimization iterations or inference bounds.

### 18.3. Runtime Sandbox

If the DSL allows executing actions, the runtime may need a sandbox:

- Time and memory limits.
- Limits on service call counts.
- File and network access controls.
- Allowlist of permitted functions.
- Runtime permission checks.
- Task cancellation or timeouts.

### 18.4. Avoid Unchecked String Concatenation in Code Generation

When emitting Java, SQL, or shell commands, do not concatenate user names and values directly into code strings. Validate identifiers, escape contextually, or use parameterized APIs and AST builders.

### 18.5. Distinguish Compile-Time and Runtime Authority

The compiler can verify that an action is declared in the API, but the runtime still needs to verify the executor's permissions and actual resource state.

### 18.6. Do Not Execute Arbitrary Functions During Constant Evaluation

If the compiler evaluates constant expressions, only specified pure and safe operations should be permitted. Do not arbitrarily run plugins, access the network, or write data during the build phase.

## 19. Testing a DSL Compiler

### 19.1. Lexer Testing

Test tokens for:

- Keywords and identifiers.
- Numbers, strings, dates, and units.
- Escape sequences.
- Comments and whitespace.
- Unicode characters.
- Error tokens and source positions.

### 19.2. Parser Testing

Test:

- Valid constructs.
- Operator precedence.
- Left/right associativity.
- Nested blocks.
- Expressions missing tokens.
- Error recovery.

### 19.3. Semantic Analyzer Testing

Test:

- Valid and invalid names.
- Compatible and incompatible types.
- Overloads.
- Generics and type inference.
- Domain constraints.
- Control flow.
- Units and invariants.

### 19.4. IR Testing

Verify that input ASTs lower to expected IR. Structural comparisons or normalized printed forms can be checked.

### 19.5. Backend Testing

Check generated code:

- Syntactically valid.
- Preserves values and evaluation order.
- Handles literals and names properly.
- Compatible with target.
- Preserves source maps.

### 19.6. End-to-End Testing

Run DSL programs through the entire pipeline and compare results against expected behavior. For rule DSLs, check decisions and actions. For query DSLs, compare query results on fixtures.

### 19.7. Differential Testing

If both an interpreter and a compiler backend exist, run the same program on both execution paths and compare results. Differences can reveal bugs in the optimizer, code generator, or runtime.

### 19.8. Regression Testing

Every fixed compiler bug should have a reproducible test case to ensure future changes do not reintroduce the bug.

## 20. Performance and Pipeline Observability

### 20.1. Measure by Stage

Do not measure only total compile time. Record:

- Lexer time.
- Parser time.
- Name resolution time.
- Type checking time.
- Optimization time.
- Code generation time.
- AST and IR node counts.
- Artifact size.

This information identifies which stage is the bottleneck.

### 20.2. Avoid Premature Optimization

Before adding caches or complex algorithms, measure real workloads. For a small DSL, parse time may be negligible; larger costs may lie in schema queries or SQL generation.

### 20.3. Compiler Telemetry

Telemetry can record aggregate metrics on timings and errors, but should not send full DSL source or sensitive business data without proper justification and policies.

### 20.4. Track Runtime Separately

Compile time and execution time are two distinct quantities. A program that compiles quickly might run slowly; a program that takes longer to compile might run very fast due to optimizations.

## 21. Compiler, IR, and Compatibility Versioning

### 21.1. Language Version

A DSL may change its grammar or semantics across versions. Source files can declare a language version or receive it from project configuration.

### 21.2. Compiler Version

The compiler version identifies the implementation that produced an artifact. Two compilers supporting the same DSL version can still produce different IR due to backend or optimizer changes.

### 21.3. IR Version

If IR is stored or exchanged, it needs a version. The runtime must know how to read that version and reject or migrate when incompatible.

### 21.4. Target Version

A backend may emit code for multiple targets. Artifacts need to record the target and required capabilities.

### 21.5. Recompilation

When the compiler or schema changes, the system must decide whether old artifacts remain valid. Do not blindly load an artifact simply because the file still exists.

## 22. Common Architectural Choices

### 22.1. AST Interpreter

Suitable when the DSL is small, changes rapidly, and needs simple implementation. The runtime traverses the AST directly.

### 22.2. AST to IR, Then Interpreter

Suitable when you want to decouple syntax and execution, normalize multiple source forms, or apply basic optimizations.

### 22.3. IR to Bytecode

Suitable when you need a dedicated runtime, execution control, artifact caching, and instruction-level optimization.

### 22.4. Transpiler

Suitable when you can leverage the compiler, libraries, and tooling of a target language. Requires managing source maps, target compatibility, and safe code generation.

### 22.5. Query Compiler

Suitable for query or data-analytics DSLs. The backend typically produces a query plan or SQL, while the database performs most of the execution work.

### 22.6. Choosing Architecture by Goal

| Need | Typically Suitable Direction |
|---|---|
| Simple configuration DSL | Parse into objects or configuration |
| Rules requiring flexible updates | AST or IR interpreter |
| Long-running programs needing performance | IR, bytecode, or JIT |
| Leveraging existing platforms | Transpiler |
| Data querying | Query planner or SQL backend |
| Running untrusted code | Sandboxed IR/bytecode with strict limits |

No single architecture fits every DSL. Decisions should be based on language complexity, performance, flexibility, debuggability, and safety requirements.

## 23. Common Design Mistakes

### 23.1. Merging All Steps into One Large Function

A single function that parses, resolves names, checks types, and generates code is hard to test and hard to debug. Separating passes by responsibility makes the compiler easier to extend.

### 23.2. Generating Code Before Semantic Checking

If the backend receives an unchecked AST, it may have to deal with unknown names, wrong types, or invalid structures itself. Define clear input contracts for the backend.

### 23.3. Using String Substitution for Code Generation

Replacing keywords with other strings is insufficient for compiling structured DSLs. It easily gets names, literals, comments, precedence, and escaping wrong. Generate code from an AST or IR.

### 23.4. Dropping Source Spans

If source locations are discarded, diagnostics and debugging become hard to connect back to user-written programs.

### 23.5. Optimizations That Alter Semantics

Reordering operations can change results when floating-point numbers, overflows, or side effects are involved. Every optimization needs explicit conditions of applicability.

### 23.6. Not Versioning Artifacts

Old IR or bytecode can be misinterpreted by a newer runtime. Version metadata and compatibility policies are required.

### 23.7. Trusting Input During Code Generation

User-supplied names or literals can create invalid target syntax or injection if concatenated without checks. The backend must use builders, contextual escaping, and validation.

### 23.8. Not Distinguishing Compile Errors from Runtime Errors

Compile errors indicate a program violates its static contract. Runtime errors indicate an action failed to complete under actual conditions. Mixing the two makes it hard for users to know where to fix issues.

## 24. Process for Building a DSL Compiler

A development process can follow these steps:

1. **Define the language contract:** grammar, types, semantics, and limits.
2. **Define the target:** interpreter, IR, bytecode, SQL, other source code, or configuration.
3. **Design the AST:** clear nodes, preserving source spans and needed metadata.
4. **Build the lexer and parser:** produce tokens, parse trees, and ASTs.
5. **Build the symbol model:** scopes, imports, declarations, and name resolution.
6. **Build the type checker:** type inference, operator, function, and generic checking.
7. **Build semantic validation:** check invariants and domain rules.
8. **Design the IR:** define IR operations, types, and semantics.
9. **Build the optimizer:** apply only semantics-preserving transformations.
10. **Build the backend:** generate target output and preserve source mappings.
11. **Build the runtime:** provide context, APIs, permissions, and error handling.
12. **Test the pipeline:** unit test individual passes, end-to-end, differential, and regression.
13. **Manage versions and caching:** bind artifacts to compiler, schema, and target.
14. **Observe and operate:** measure performance, diagnostics, and resource limits.

## 25. End-to-End Example: Compiler for a Shipping Fee Calculation DSL

Suppose a DSL allows describing rules:

~~~text
rule FreeShippingForGold {
    when customer.tier == GOLD
         and order.total >= 1000000 VND
    then shippingFee = Money.zero("VND")
}
~~~

### 25.1. Lexer

The lexer recognizes keywords `rule`, `when`, `and`, `then`; names `FreeShippingForGold`, `customer`, `tier`, `order`, `total`, `shippingFee`; comparison operators; money literals and the string `VND`.

### 25.2. Parser

The parser builds a `RuleDeclaration` with an `AND` condition and an assignment in the action block.

### 25.3. Name Resolution

The resolver looks up `customer` and `order` in the rule context, resolves the `tier` and `total` properties, and determines whether `shippingFee` can be assigned in the current context.

### 25.4. Type Checking

The compiler verifies:

- `customer.tier` has type `CustomerTier`.
- `GOLD` is a `CustomerTier` value.
- `order.total` has type `Money`.
- The literal `1000000 VND` has type `Money`.
- The `AND` operation takes two Booleans.
- Assigning `shippingFee` expects `Money`.

### 25.5. Domain Validation

The compiler or runtime checks whether the free-shipping rule is permitted for the corresponding customer category and order. If the condition depends on runtime data, that check takes place at runtime.

### 25.6. IR

~~~text
RULE FreeShippingForGold
  CONDITION:
    AND
      EQUALS
        LOAD customer.tier
        CONST CustomerTier.GOLD
      GREATER_OR_EQUAL
        LOAD order.total
        CONST Money(1000000, VND)
  ACTION:
    STORE shippingFee
      CALL Money.zero(VND)
~~~

### 25.7. Execution

The runtime receives a context containing `customer` and `order`, evaluates the condition, and performs the action if the condition holds. The runtime must check context, permissions, and resource state according to the contract.

### 25.8. Errors and Source Mapping

If the runtime cannot update the shipping fee, it can report an error attached to the `shippingFee` assignment action in the DSL file. If the compiler detects that `total` has type `String`, the diagnostic appears before producing an executable artifact.

This example illustrates the boundary between compile-time validation and runtime validation, and shows why AST, IR, and source mapping must work together.

## 26. Self-Assessment Questions

1. How does DSL compilation differ from text substitution?
2. What responsibilities do the front end, middle end, and backend handle?
3. What kinds of data do the lexer and parser produce?
4. How does an AST differ from a parse tree?
5. Why does a compiler need name resolution and type checking before code generation?
6. How does IR help decouple the front end from the backend?
7. What are constant folding and common subexpression elimination?
8. When should you interpret an AST, interpret IR, or generate bytecode?
9. How do source maps help debug generated code?
10. Why must a compiler cache depend on schema, compiler version, and target?
11. What limits are needed when compiling and executing untrusted DSLs?
12. How do you verify that an interpreter and a compiler backend produce equivalent results?

## Conclusion

DSL compilation is the process of transforming domain-specification text into a representation that can be executed or consumed by another system. A compiler typically analyzes tokens and syntax, constructs an AST, resolves names, checks types and semantics, produces IR, optimizes, and then generates code or artifacts. The runtime provides data, APIs, permissions, and the execution environment.

Architectures can use an interpreter, IR interpreter, bytecode, transpiler, AOT, or JIT. The choice depends on the DSL's goals regarding performance, flexibility, debuggability, security, and maintenance cost. A good pipeline keeps clear responsibilities across passes, preserves links to source, produces helpful diagnostics, versions artifacts, and applies optimizations only when semantics are preserved. As a result, a DSL can grow into a reliable specialized language rather than merely a set of text-replacement rules.
